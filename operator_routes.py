"""
Operator iPad POS — manual phone-in orders (/api/operator/*).

Customers who can't use the mini app call the office; the operator punches the
order into the POS mini-app (operator/index.html). The order enters the SAME
pipeline as app orders — operator bot cards, owner notifications, finance,
stats — but is customer-less:

  • customer_id = 0 (int, key present!) — every customer-send in the operator
    bot is guarded on falsy cid, and 0 survives the int(cid) parses baked into
    callback_data. NEVER store None/missing here.
  • source = "manual", created_by/created_by_name — the audit trail + the 📞
    badge everywhere.
  • status = "approved" at creation, NO eta/deliver_by — the operator taking
    the call IS the acceptor; timing stays verbal.

Auth is self-contained: initData validated against OPERATOR_BOT_TOKEN (the POS
launches from the operator bot), allow-list = OPERATOR_IDS. owner_auth's
installed validator belongs to the OWNER bot and must not be touched.

Mounted from api_server.main() like broadcast_routes. Heavy helpers
(_recompute_order_total_aed, tg_send/tg_edit, notify_new_order) are
lazy-imported inside handlers to avoid circular imports at module load.
"""
import os, json, time, hmac, hashlib, logging, urllib.parse
import os as _os        # исторически часть кода зовёт его так
from pathlib import Path
from datetime import datetime, timezone, timedelta
from functools import wraps

from aiohttp import web

import db
from owner_auth import CORS_HEADERS
from config_offices import DEFAULT_OPERATORS

log = logging.getLogger("operator_pos")

OPERATOR_BOT_TOKEN = os.getenv("OPERATOR_BOT_TOKEN", "")
OPERATOR_IDS = [int(x.strip()) for x in os.getenv("OPERATOR_IDS", "").split(",") if x.strip().isdigit()]
# Тест-режим (config.py): тест-оператор входит в панель, видит и трогает только
# тест-заказы; тест-водитель — единственный, кому их можно назначить.
from config import TEST_OPERATOR_IDS, TEST_PERSON

from config_offices import OFFICE_NAMES, OFFICE_CODES   # офис ≡ район, единый источник правды

# Dispatch structure: район → who takes the calls → who drives it.
# The POS flow is operator → район (his own) → driver (that район's).
# The roster itself lives in config_staff — ambar star reads the same table to
# work out whose orders, tips and delivery times these are.
from config_staff import DISTRICT_STAFF
import config_staff as _staff_mod
import close_req
import bizday as _bizday        # день заказа = смена, в которой его приняли


def _districts() -> list:
    """Районы с их людьми — как в расписании, но с учётом перестановки.

    Считаем каждый раз, а не один раз при запуске: владелец меняет, кто на
    каком районе, из своего приложения, и POS обязан узнать об этом сразу, а
    не при следующем перезапуске службы."""
    return [
        {"id": s["district"], "name": OFFICE_NAMES.get(s["district"], s["district"]),
         # Код района отдаём с сервера. Панель считала его по месту в списке, и
         # у оператора с двумя районами Тиком становился B2 вместо B5.
         "code": OFFICE_CODES.get(s["district"], ""),
         # Уехавших оператору не показываем: заказ ему не отдать, а имя в
         # списке путает (владелец, 29 сен 2026).
         "operator": s["operator"], "drivers": _staff_mod.here(s["drivers"])}
        for s in DISTRICT_STAFF
    ]


async def _fresh_districts() -> list:
    try:
        await _staff_mod.sync()
    except Exception as e:
        log.warning(f"[pos] перестановка районов не прочитана: {e}")
    return _districts()


# Оставлено для тех мест, где список нужен без ожидания: состав людей в нём
# может отставать до первого обращения к _fresh_districts().
DISTRICTS = _districts()


def _district(did: str) -> dict | None:
    return next((d for d in _districts() if d["id"] == did), None)


def _people(districts: list) -> list:
    """Кого можно выбрать за планшетом и что каждый видит.

    Районный оператор видит свои районы, старший — все: он принимает откуда
    угодно, и подменять любого из троих — его работа."""
    out, seen = [], set()
    for d in districts:
        n = d["operator"]
        if n not in seen:
            seen.add(n)
            out.append({"name": n, "senior": False, "districts": []})
        next(x for x in out if x["name"] == n)["districts"].append(d["id"])
    for sr in _staff_mod.SENIOR_OPERATORS:
        if sr["name"] in seen:
            next(x for x in out if x["name"] == sr["name"])["senior"] = True
        else:
            out.append({"name": sr["name"], "senior": True,
                        "districts": [d["id"] for d in districts]})
    return out


def _scope(people: list, who: str, districts: list) -> set:
    """Районы, которые видит выбранный за планшетом человек."""
    p = next((x for x in people if x["name"] == who), None)
    if not p:
        return set()
    return {d["id"] for d in districts} if p["senior"] else set(p["districts"])


# ── тест-режим ───────────────────────────────────────────────────────────────
def _tflag(request) -> bool:
    """Запрос от тест-оператора: выборки заказов берутся с test=True."""
    return bool(request.get("op_test"))


def _people_for(request, districts: list) -> list:
    """Кого можно выбрать за планшетом. У тест-оператора выбора нет: один
    человек «Тест» со всеми районами — тест-заказ может прийти из любого."""
    if _tflag(request):
        return [{"name": TEST_PERSON, "senior": True,
                 "districts": [d["id"] for d in districts]}]
    return _people(districts)


def _districts_for(request, districts: list) -> list:
    """Районы для панели: тест-оператору в каждом только тест-водитель."""
    if _tflag(request):
        return [{**d, "drivers": sorted(_staff_mod.test_driver_names())} for d in districts]
    return districts


def no_test_mode(handler):
    """Смены районов и скрытый режим — боевые рубильники: из тест-режима они
    не нажимаются, тест — про ход заказа, а не про чужую смену."""
    @wraps(handler)
    async def wrapped(request):
        if _tflag(request):
            return web.json_response({"error": "test_mode"}, status=403, headers=CORS_HEADERS)
        return await handler(request)
    return wrapped


async def _released_now(name: str) -> bool:
    """Отпустил ли оператор этого водителя сегодня раньше конца смены. Такому
    новый заказ не назначаем: он уже едет домой, и заказ повис бы на нём."""
    try:
        day = _biz_date(datetime.now(DUBAI_TZ)).isoformat()
        return (name or "").strip() in close_req.released_names(await close_req.day_rows(day))
    except Exception as e:
        log.warning(f"[pos] отпущенные не прочитаны: {e}")
        return False


def _drivers_of(order_or_test, dist: dict | None = None, districts: list | None = None) -> set:
    """Кому можно отдать заказ: тестовый — только тест-водителю, настоящий —
    водителям района (или всех районов, если район не задан)."""
    test = order_or_test if isinstance(order_or_test, bool) else bool((order_or_test or {}).get("test"))
    if test:
        return set(_staff_mod.test_driver_names())
    if dist is not None:
        return set(dist.get("drivers") or [])
    return {n for d in (districts or []) for n in d["drivers"]}

DUBAI_TZ = timezone(timedelta(hours=4))

# Смена идёт с 12:00 до 06:00, поэтому рабочие сутки считаем от полудня до
# полудня — см. owner_routes._biz_day_start, правило общее для всей системы.
from bizday import SHIFT_START_HOUR      # граница суток одна на всю систему (bizday)


# Пока смена не открыта, заказы не обрабатываются. Смотреть можно всё: запрет
# на чтение никого не дисциплинирует, а мешает всем.
_OPENS = {"day": "", "at": 0.0, "set": set()}


def _opens_drop():
    _OPENS["at"] = 0.0


async def _is_open(district: str) -> bool:
    import time as _t
    day = _biz_date(datetime.now(DUBAI_TZ)).isoformat()
    # День, в который запрет появился, не считается: люди уже работают, и
    # запирать их посреди смены за то, что утром такой кнопки не было, нельзя.
    try:
        if day <= await db.shift_gate_since(day):
            return True
    except Exception as e:
        log.warning(f"[pos] начало запрета не прочитано: {e}")
    if _OPENS["day"] != day or _t.monotonic() - _OPENS["at"] > 20:
        _OPENS.update(day=day, at=_t.monotonic(),
                      set=set((await db.shift_opens_for_day(day)).keys()))
    return district in _OPENS["set"]


def needs_open(handler):
    """Не пускать к действию, пока смена района не открыта."""
    @wraps(handler)
    async def wrapped(request):
        if request.get("op_test"):
            # Тест-заказы не привязаны к смене района: владелец проверяет
            # приложение и днём, когда смены закрыты.
            return await handler(request)
        try:
            district = await _district_of(request)
        except Exception as e:
            log.warning(f"[pos] район для проверки смены не определён: {e}")
            district = ""
        if district and not await _is_open(district):
            return web.json_response({"error": "shift_not_open", "district": district},
                                     status=409, headers=CORS_HEADERS)
        return await handler(request)
    return wrapped


async def _district_of(request) -> str:
    """Район действия: у заказа — свой, у создания — из тела, иначе по человеку."""
    oid = (request.match_info.get("oid") or "").strip()
    if oid:
        o = await db.get_order(oid)
        return (o or {}).get("office_id") or ""
    body = {}
    try:
        body = await request.json()
    except Exception:
        pass
    d = str(body.get("district") or body.get("district_id")
            or body.get("office_id") or "").strip()
    if d:
        return d
    districts = await _fresh_districts()
    scope = _scope(_people_for(request, districts), str(body.get("as") or "").strip(), districts)
    return next(iter(scope)) if len(scope) == 1 else ""


_RU_MONTHS = ("января", "февраля", "марта", "апреля", "мая", "июня",
              "июля", "августа", "сентября", "октября", "ноября", "декабря")


def _day_ru(iso: str) -> str:
    """«2026-08-11» → «11 августа». Пустое — «прошлую смену»."""
    try:
        d = datetime.strptime(iso, "%Y-%m-%d").date()
        return f"{d.day} {_RU_MONTHS[d.month - 1]}"
    except (ValueError, TypeError, IndexError):
        return "прошлую смену"


def _biz_date(dt):
    """Дата смены, которой принадлежит момент dt (Дубай)."""
    anchor = dt.replace(hour=SHIFT_START_HOUR, minute=0, second=0, microsecond=0)
    return (anchor if dt >= anchor else anchor - timedelta(days=1)).date()

_CATALOG_FILE = Path(__file__).parent / "catalog.json"
_cat_cache = {"mtime": 0.0, "items": []}


# ── auth ─────────────────────────────────────────────────────────────────────
INIT_DATA_MAX_AGE = int(os.getenv("INIT_DATA_MAX_AGE", "86400"))


def _validate_operator_init_data(init_data: str) -> dict | None:
    """HMAC-validate Telegram WebApp initData against the OPERATOR bot token.

    Also enforces auth_date freshness — a signature never expires on its own, so
    without this a captured initData is a permanent POS credential."""
    if not OPERATOR_BOT_TOKEN:
        return None
    try:
        params = dict(urllib.parse.parse_qsl(init_data, keep_blank_values=True))
        hash_val = params.pop("hash", "")
        data_check = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
        secret_key = hmac.new(b"WebAppData", OPERATOR_BOT_TOKEN.encode(), hashlib.sha256).digest()
        calc_hash = hmac.new(secret_key, data_check.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(calc_hash, hash_val):
            return None
        if INIT_DATA_MAX_AGE > 0:
            try:
                age = time.time() - int(params.get("auth_date", "0"))
            except (TypeError, ValueError):
                return None
            if age > INIT_DATA_MAX_AGE or age < -300:
                log.warning(f"[pos] expired initData rejected (age {int(age)}s)")
                return None
        return json.loads(params.get("user", "{}"))
    except Exception as e:
        log.debug(f"[pos] initData parse error: {e}")
        return None


def require_operator(handler):
    @wraps(handler)                     # без этого обёртка съедает имя и docstring
    async def wrapped(request):
        if request.method == "OPTIONS":
            return web.Response(status=200, headers=CORS_HEADERS)
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("tma "):
            return web.json_response({"error": "missing auth"}, status=401, headers=CORS_HEADERS)
        user = _validate_operator_init_data(auth[4:])
        if not user:
            return web.json_response({"error": "invalid initData"}, status=401, headers=CORS_HEADERS)
        uid = user.get("id")
        op_test = False
        if uid in OPERATOR_IDS:
            # Настоящий оператор. Если он же в списке тестеров, тест-режим
            # включает переключатель панели (заголовок X-Ambar-Test), а не сам
            # факт входа: боевая работа важнее, и по умолчанию панель боевая.
            op_test = uid in TEST_OPERATOR_IDS and request.headers.get("X-Ambar-Test", "") == "1"
        elif uid in TEST_OPERATOR_IDS:
            # Только тестер: панель та же, но заказы — только тестовые.
            op_test = True
        else:
            # Кого не пустили — в журнал. Доступ выдаётся вписыванием id в
            # настройки сервера, а взять этот id было неоткуда: человек видел
            # отказ, а на сервере не оставалось даже следа, что он приходил.
            имя = (f"{user.get('first_name','')} {user.get('last_name','')}".strip()
                   or "без имени")
            log.warning(f"[pos] не пустили: {uid} · {имя}"
                        + (f" · @{user['username']}" if user.get("username") else ""))
            return web.json_response({"error": "not_operator"}, status=403, headers=CORS_HEADERS)
        # Тест и бой не смешиваются: тест-оператор не откроет живой заказ, а
        # настоящий — тестовый. Проверка одна, здесь, для всех ручек с {oid}.
        oid = (request.match_info.get("oid") or "").strip()
        if oid:
            try:
                o = await db.get_order(oid)
            except Exception as e:                           # noqa: BLE001
                log.warning(f"[pos] заказ {oid} для проверки теста не прочитан: {e}")
                o = None
            if o and bool(o.get("test")) != op_test:
                return web.json_response({"error": "test_mismatch"}, status=403, headers=CORS_HEADERS)
        request["op_id"] = uid
        request["op_user"] = user
        request["op_test"] = op_test
        return await handler(request)
    return wrapped


def _op_name(user: dict) -> str:
    if user.get("username"):
        return "@" + user["username"]
    return (f"{user.get('first_name','')} {user.get('last_name','')}".strip()
            or str(user.get("id", "")))


# (привязки офис→оператор нет: офис ручного заказа = выбранный район)


# ── catalog ──────────────────────────────────────────────────────────────────
# ── цены телефонного заказа ─────────────────────────────────────────────────
# В каталоге две цены. `price` — онлайновая, она на 5% ниже: скидка положена
# только за заказ через приложение. Телефонный заказ идёт по полной цене
# `price_full`, поэтому POS считает ТОЛЬКО по ней и никогда по `price`.
# Пачки пива заданы в каталоге поштучно (price_12_full / price_24_full) —
# формулой они не выводятся, у части позиций свои цены.
def _full_price(p: dict, pcs=None) -> int:
    """Цена одной единицы для телефонного заказа: бутылка или пачка."""
    try:
        pcs = int(pcs)
    except (TypeError, ValueError):
        pcs = 0
    if pcs == 24:
        return int(p.get("price_24_full") or 0)
    if pcs == 12:
        return int(p.get("price_12_full") or p.get("price_full") or 0)
    return int(p.get("price_full") or 0)


def _unit_price_for(source: str, p: dict, pcs=None) -> float:
    """Цена единицы по источнику заказа. Телефонный — полная (`_full_price`),
    из приложения — та, что видел клиент, со скидкой (api_server): правка
    состава водителем не должна менять цену, по которой заказ приняли."""
    if (source or "app") == "manual":
        return float(_full_price(p, pcs))
    from api_server import _catalog_unit_price
    return float(_catalog_unit_price(p, pcs))


async def _order_total_for(o: dict, items: list) -> float:
    """Итог заказа по его источнику: телефонный — полные цены без чаевых,
    из приложения — цены приложения плюс чаевые, как при приёме."""
    if (o.get("source") or "app") == "manual":
        return await _pos_total(items)
    from api_server import _recompute_order_total_aed
    return await _recompute_order_total_aed(items, o.get("tip") or 0)


async def _pos_total(items: list) -> int:
    """Итог телефонного заказа по полным ценам каталога. Свой пересчёт, а не
    api_server._recompute_order_total_aed: тот считает по онлайновым ценам и
    занижал каждый ручной заказ."""
    cat = _catalog_by_id()
    total = 0
    for it in (items or []):
        if it.get("gift"):          # подарок бесплатен
            continue
        try:
            qty = int(it.get("qty", 0) or 0)
        except (TypeError, ValueError):
            qty = 0
        if qty <= 0:
            continue
        if it.get("own"):
            # личный ценник клиента (clients.apply_prices): цена строки — его
            total += float(it.get("price") or 0) * qty
            continue
        p = cat.get(it.get("id"))
        if p:
            total += _full_price(p, it.get("pcs")) * qty
        else:
            # Позиции нет в каталоге — доверяем строке заказа, иначе потеряем сумму.
            try:
                total += int(float(it.get("line_total", 0) or 0))
            except (TypeError, ValueError):
                pass
    return total


def _load_catalog() -> list:
    try:
        mtime = _CATALOG_FILE.stat().st_mtime
        if mtime != _cat_cache["mtime"]:
            _cat_cache["items"] = json.loads(_CATALOG_FILE.read_text())
            _cat_cache["mtime"] = mtime
    except Exception as e:
        log.error(f"[pos] catalog load failed: {e}")
    return _cat_cache["items"]


def _catalog_by_id() -> dict:
    return {p.get("id"): p for p in _load_catalog()}


# ── manual-order helpers ─────────────────────────────────────────────────────
def _esc(s) -> str:
    import html as _h
    return _h.escape(str(s or ""))


def _new_oid() -> str:
    return "AMB" + str(int(time.time() * 1000))[-7:]


def _build_items(raw_items: list, source: str = "manual") -> tuple[list, str]:
    """Normalize POS ticket lines into order items enriched from the catalog.
    Returns (items, error). Beer lines carry pcs (12/24) and pack pricing.
    source — чей заказ правим: у заказа из приложения цены приложения."""
    by_id = _catalog_by_id()
    items = []
    for line in raw_items or []:
        pid = str(line.get("id", ""))
        if line.get("offer") or pid == "offer":
            # Скидка спецпредложения — не товар; её вернёт offers.keep_lines.
            continue
        p = by_id.get(pid)
        if not p:
            return [], f"unknown product: {pid}"
        try:
            qty = int(line.get("qty", 0))
        except (TypeError, ValueError):
            qty = 0
        if qty <= 0 or qty > 99:
            return [], f"bad qty for {pid}"
        if not p.get("stock", True):
            return [], f"out of stock: {p.get('name', pid)}"
        is_beer = p.get("cat") == "Пиво"
        pcs = None
        if is_beer:
            pcs = 24 if str(line.get("pcs", "")) == "24" else 12
            unit = _unit_price_for(source, p, pcs)
            name = f"{p.get('name','')} ×{pcs}"
        else:
            unit = _unit_price_for(source, p)
            name = p.get("name", "")
        unit = int(unit) if float(unit).is_integer() else round(unit, 2)
        item = {"id": pid, "name": name, "price": unit, "qty": qty,
                "line_total": unit * qty}
        if pcs:
            item["pcs"] = pcs
        items.append(item)
    if not items:
        return [], "empty order"
    return items, ""


async def _zero_stock(items: list, driver: str, office_id: str) -> tuple[str, list]:
    """Позиции заказа, которых на полке водителя числится ноль.

    Владелец, 8 ноя 2026: «если на районе числится 0 товара, они не могли его
    продать… алерт операторам, когда вручную заказ составляют, что товар
    закончился». Полка — район водителя (config_staff.stock_office), тот же,
    с которого заказ спишется при «доставлен». Остаток — живая цифра склада
    (stock_routes._district_base), та же, что в STAR и в «Остатках» оператора.
    Ноль — считали, и нет; позиция, которую в район ни разу не вносили, — не
    ноль, а неизвестность (см. stock_value.build), её не держим. Склад не
    прочитался — заказ не держим тоже: продажа дороже проверки."""
    import stock_routes
    shelf = _staff_mod.stock_office(driver, office_id)
    try:
        base = await stock_routes._district_base(stock_routes._biz_day())
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[pos] остаток для проверки заказа не прочитан: {e}")
        return shelf, []
    b = base.get(shelf) or {}
    have = b.get("have_exact") or b.get("have") or {}
    пусто, seen = [], set()
    for it in items or []:
        pid = str(it.get("id") or "")
        if pid in seen or pid not in have:
            continue
        seen.add(pid)
        if float(have.get(pid) or 0) <= 0:
            # у пива имя строки с упаковкой («… ×24») — позиция без неё
            пусто.append({"id": pid, "name": str(it.get("name") or "").split(" ×")[0]})
    return shelf, пусто


def _out_of_stock(shelf: str, пусто: list):
    return web.json_response({"error": "out_of_stock", "district": shelf,
                              "district_code": OFFICE_CODES.get(shelf, ""),
                              "district_name": OFFICE_NAMES.get(shelf, shelf),
                              "items": пусто}, status=409, headers=CORS_HEADERS)


def _grown_lines(old_items: list, new_items: list) -> list:
    """Строки, которых в заказе не было или которых стало больше: по ним
    правку проверяют остатком, как новый заказ. Что уже лежало в заказе,
    не трогаем — иначе смену адреса держал бы ноль по соседней продаже."""
    def по(items):
        out: dict = {}
        for i in items or []:
            pid = str(i.get("id") or "")
            out[pid] = out.get(pid, 0) + int(i.get("qty") or 0)
        return out
    было, стало = по(old_items), по(new_items)
    seen, out = set(), []
    for i in new_items or []:
        pid = str(i.get("id") or "")
        if стало.get(pid, 0) > было.get(pid, 0) and pid not in seen:
            seen.add(pid); out.append(i)
    return out


def _keep_gift(old_items: list, new_items: list) -> list:
    """Подарок приложения переживает правку заказа.

    Панель о подарке не знает: она присылает состав целиком, и подарочная
    строка возвращается обычной — с ценой. До 30 сен 2026 любая правка (даже
    смена водителя) превращала подарок в платную бутылку: у заказа на 1150 AED
    итог становился 1250. Подарок кладёт сервер и снимает тоже только сервер —
    из присланного состава вычитаем его эхо и возвращаем строку как была."""
    gifts = [dict(i) for i in (old_items or []) if i.get("gift")]
    if not gifts:
        return list(new_items or [])
    out = [dict(i) for i in (new_items or []) if not i.get("gift")]
    for g in gifts:
        надо = int(g.get("qty") or 1)
        for it in out:
            if надо <= 0:
                break
            if it.get("id") != g.get("id") or it.get("pcs"):
                continue
            снять = min(надо, int(it.get("qty") or 0))
            it["qty"] = int(it.get("qty") or 0) - снять
            it["line_total"] = (it.get("price") or 0) * it["qty"]
            надо -= снять
    out = [i for i in out if int(i.get("qty") or 0) > 0]
    return out + gifts


def _norm_parts(raw, total: int):
    """Раскладка оплаты из тела запроса → (parts | None, payment_method, paid,
    ошибка). Части — целые дирхамы без минуса, сумма равна итогу заказа. Одна
    часть — это не раскладка: обычный заказ этим способом."""
    if not isinstance(raw, dict):
        return None, "", False, "bad_parts"
    parts = {}
    for k in ("cash", "crypto", "transfer"):
        v = raw.get(k, 0)
        try:
            v = int(round(float(v or 0)))
        except (TypeError, ValueError):
            return None, "", False, "bad_parts"
        if v < 0:
            return None, "", False, "bad_parts"
        parts[k] = v
    if sum(parts.values()) != int(total):
        return None, "", False, "parts_sum"
    nonzero = [k for k, v in parts.items() if v > 0]
    if len(nonzero) < 2:
        m = nonzero[0] if nonzero else "cash"
        return None, m, m in ("crypto", "transfer"), ""
    m = "cash" if parts["cash"] > 0 else ("crypto" if parts["crypto"] > 0 else "transfer")
    return parts, m, parts["cash"] == 0, ""


def _fit_parts(parts: dict | None, total: int) -> dict | None:
    """Итог заказа поменялся (правка состава), а раскладка осталась: разницу
    берёт на себя наличная часть; не хватает — ужимаем остальные."""
    if not parts:
        return None
    p = {k: int(parts.get(k) or 0) for k in ("cash", "crypto", "transfer")}
    p["cash"] = int(total) - p["crypto"] - p["transfer"]
    if p["cash"] < 0:
        over = -p["cash"]; p["cash"] = 0
        for k in ("transfer", "crypto"):
            cut = min(over, p[k]); p[k] -= cut; over -= cut
    if sum(1 for v in p.values() if v > 0) >= 2:
        return p
    # схлопнулось в один способ — он и остаётся
    return {"_only": next((k for k in ("cash", "crypto", "transfer") if p[k] > 0), "cash")}


def _pay_fields(parts: dict | None, method: str) -> dict:
    """Поля заказа по раскладке: сама раскладка (или её снятие), способ, «оплачено»."""
    if parts:
        m = "cash" if parts["cash"] > 0 else ("crypto" if parts["crypto"] > 0 else "transfer")
        return {"pay_parts": parts, "payment_method": m, "paid": parts["cash"] == 0}
    return {"pay_parts": None, "payment_method": method, "paid": method in ("crypto", "transfer")}


def _pay_text(o: dict) -> str:
    """Оплата заказа словами: «150 нал · 100 крипта» или способ целиком."""
    import cash_math
    lbl = cash_math.parts_label(o)
    if lbl:
        return lbl
    return {"cash": "наличными", "crypto": "криптой", "transfer": "переводом",
            "debt": "в долг", "free": "без оплаты"}.get(str(o.get("payment_method") or "cash"), "наличными")


def _item_lines(items: list) -> str:
    return "\n".join(
        f"  • {i['name']} ×{i['qty']} = {i.get('line_total', i['price'] * i['qty'])} AED"
        for i in items
    )


def _card_html(order: dict) -> str:
    """Operator-bot card for a manual order (HTML). Status-aware header."""
    st = order.get("status", "approved")
    head = {"approved":  "🚗 <b>В ПУТИ</b>",
            "delivered": "✅ <b>ДОСТАВЛЕН</b>",
            "cancelled": "🚫 <b>ОТМЕНЁН</b>"}.get(st, st)
    lines = [
        f"<blockquote>📞 <b>РУЧНОЙ ЗАКАЗ — принят по телефону</b>\n"
        f"Оператор: {_esc(order.get('created_by_name','—'))}</blockquote>",
        "",
        f"{head} · <b>#{order['order_id']}</b>",
        "",
        f"🏢 Офис: <b>{_esc(order.get('office_name','—'))}</b>",
        (f"📍 Район: <b>{_esc(order.get('district','—'))}</b> · Оператор: {_esc(order.get('dispatch_operator','—'))}\n"
         f"🚗 Водитель: <b>{_esc(order.get('driver','—'))}</b>" if order.get("district") else ""),
        f"👤 {_esc(order.get('customer_name') or '—')}"
        + (f" · 📱 {_esc(order.get('phone'))}" if order.get("phone") else ""),
        f"🏠 Адрес: {_esc(order.get('address') or '—')}",
        "",
        f"🛒 <b>Позиции:</b>\n{_esc_lines(order.get('items', []))}",
        f"\n💰 <b>Итого: {order.get('total', 0)} AED</b>",
    ]
    if order.get("comment"):
        lines.append(f"\n💬 <b>Комментарий:</b> {_esc(order.get('comment'))}")
    return "\n".join(lines)


def _esc_lines(items: list) -> str:
    return "\n".join(
        f"  • {_esc(i.get('name',''))} ×{i.get('qty',1)} = {i.get('line_total', 0)} AED"
        for i in items
    )


def _card_kb(order: dict) -> dict | None:
    """Approved manual orders keep the live buttons (cid=0 is parse-safe);
    terminal states get «✅ Просмотрено» — the operator bot's existing delmsg
    handler deletes the card to keep the chat clean."""
    if order.get("status") != "approved":
        return {"inline_keyboard": [
            [{"text": "✅ Просмотрено", "callback_data": "delmsg"}],
        ]}
    oid = order["order_id"]
    return {"inline_keyboard": [
        [{"text": "✅ Доставлен", "callback_data": f"done_{oid}_0"},
         {"text": "🚫 Отменить",  "callback_data": f"opcancel_{oid}_0"}],
        [{"text": "✏️ Редактировать", "callback_data": f"edit_{oid}"},
         {"text": "👤 Клиент",        "callback_data": f"client_{oid}_0"}],
    ]}


async def _fanout_new(order: dict) -> dict:
    """Send the manual-order card to every operator; returns op_msg_ids."""
    from api_server import tg_send   # lazy: avoid circular import at load
    test = bool(order.get("test"))
    text = ("🧪 <b>ТЕСТ-ЗАКАЗ</b> — в деньги и склад не идёт\n\n" if test else "") + _card_html(order)
    kb = _card_kb(order)
    op_msg_ids = {}
    for op_id in (sorted(TEST_OPERATOR_IDS) if test else OPERATOR_IDS):
        try:
            resp = await tg_send(OPERATOR_BOT_TOKEN, op_id, text,
                                 parse_mode="HTML", reply_markup=kb)
            if resp and resp.get("ok") and resp.get("result"):
                op_msg_ids[str(op_id)] = resp["result"]["message_id"]
            else:
                log.error(f"[pos] op notify {op_id} REJECTED for #{order['order_id']}: {resp}")
        except Exception as e:
            log.error(f"[pos] op notify {op_id}: {e}")
    return op_msg_ids


async def notify_driver(order: dict, kind: str = "new"):
    """Заказ водителю — текстом в его бот.

    Приложение показывает список, но водитель за рулём и в приложение не смотрит:
    заказ должен прийти сам, как сообщение, со всем нужным — адресом, составом и
    суммой.

    Телефона клиента здесь нет и быть не должно: сообщение пересылается, лежит в
    чате и переживает смену водителя. Нужно позвонить — звонит оператор.

    Если водителя нет в списке доступа, молча выходим: заказ не должен падать
    из-за того, что человеку ещё не выдали приложение."""
    import os as _os
    import html as _h
    from api_server import tg_send, tg_edit   # lazy: circular import at load
    import config_staff as _staff

    name = (order.get("driver") or "").strip()
    tid = (_staff.driver_chats(name) or [0])[0]     # тест-водителю — его тест-аккаунт
    token = _os.getenv("DRIVER_BOT_TOKEN", "")
    if not (tid and token):
        return

    # Пока заказ не принят, водителю ехать некуда. Оператор может выбрать его
    # заранее, правя состав, — но это ещё не назначение: назначением заказ
    # становится в момент принятия. Отмену шлём только тому, кому уже говорили
    # везти: остальным сообщать не о чем.
    st = (order.get("status") or "").strip()
    told = bool(order.get("driver_msg_id")) and \
           (order.get("driver_msg_to") or "").strip() == name
    if kind == "cancel":
        if not told:
            return
    elif st != "approved":
        log.debug(f"[driver-bot] #{order.get('order_id')} ещё не принят — водителю молчим")
        return

    lines = "\n".join(
        f"• {_h.escape(str(i.get('name','')))} × {i.get('qty',0)}"
        + (f" ({i.get('pcs')} шт)" if i.get("pcs") else "")
        for i in (order.get("items") or []))
    head = {"new": "🚗 <b>НОВЫЙ ЗАКАЗ</b>",
            "edit": "✏️ <b>ЗАКАЗ ИЗМЕНЁН</b>",
            "cancel": "🚫 <b>ЗАКАЗ ОТМЕНЁН</b>"}.get(kind, "🚗 <b>ЗАКАЗ</b>")
    txt = (f"{head} #{_h.escape(order.get('order_id',''))}\n"
           f"{_h.escape(order.get('district') or order.get('office_name',''))}\n\n"
           f"📍 {_h.escape(order.get('address','') or 'адрес не указан')}\n\n"
           f"{lines}\n\n"
           f"💰 <b>{order.get('total',0)} AED</b>")
    if order.get("payment_method") == "debt":
        txt += "\n☑️ В ДОЛГ — наличные не брать"
    if order.get("payment_method") == "free":
        txt += "\n🎁 БЕЗ ОПЛАТЫ — денег не брать"
    if order.get("comment"):
        txt += f"\n\n💬 {_h.escape(order['comment'])}"
    if order.get("test"):
        txt = "🧪 <b>ТЕСТ-ЗАКАЗ</b>\n" + txt

    # Правим то же сообщение, а не шлём новое. Иначе после трёх правок у
    # водителя в чате три версии одного заказа, и какая из них верная — видно
    # только по времени. Новое отправляем, если заказ передали другому: у него
    # этого сообщения ещё нет.
    oid = order.get("order_id", "")
    prev_id = order.get("driver_msg_id")
    prev_to = (order.get("driver_msg_to") or "").strip()
    if prev_id and prev_to == name:
        try:
            r = await tg_edit(token, tid, prev_id, txt, parse_mode="HTML")
            if r and r.get("ok"):
                log.info(f"[driver-bot] #{oid} → {name}: сообщение обновлено")
                return
            # «message is not modified» — тоже успех: у водителя уже то же самое.
            if "not modified" in str((r or {}).get("description", "")).lower():
                return
        except Exception as e:
            log.debug(f"[driver-bot] правка #{oid}: {e}")
    try:
        r = await tg_send(token, tid, txt, parse_mode="HTML")
        if r and r.get("ok") and r.get("result"):
            await db.update_order(oid, driver_msg_id=r["result"]["message_id"],
                                  driver_msg_to=name)
        log.info(f"[driver-bot] #{oid} → {name}")
    except Exception as e:
        log.warning(f"[driver-bot] #{oid} → {name}: {e}")


async def _refresh_cards(order: dict):
    """Re-render the op cards after edit/cancel/delivered."""
    from api_server import tg_edit   # lazy
    text = _card_html(order)
    kb = _card_kb(order)
    for op_id_str, msg_id in (order.get("op_msg_ids") or {}).items():
        try:
            await tg_edit(OPERATOR_BOT_TOKEN, int(op_id_str), msg_id, text,
                          parse_mode="HTML", reply_markup=kb)
        except Exception as e:
            log.debug(f"[pos] card refresh {op_id_str}: {e}")


def _items_sig(items: list) -> str:
    return "|".join(
        f"{i.get('id')}:{int(i.get('qty', 0) or 0)}:{i.get('price', 0)}"
        for i in sorted(items or [], key=lambda x: str(x.get("id")))
    )


def _summary(o: dict) -> dict:
    return {
        "order_id": o.get("order_id"),
        "status": o.get("status"),
        "customer_name": o.get("customer_name", "—"),
        "phone": o.get("phone", "—"),
        "address": o.get("address", ""),
        "comment": o.get("comment", ""),
        "office_id": o.get("office_id", ""),
        "office_name": o.get("office_name", ""),
        "district_id": o.get("district_id", ""),
        "district": o.get("district", ""),
        "dispatch_operator": o.get("dispatch_operator", ""),
        "driver": o.get("driver", ""),
        "total": o.get("total", 0),
        "items": [{"id": i.get("id"), "name": i.get("name"), "qty": i.get("qty", 1),
                   "price": i.get("price", 0), "pcs": i.get("pcs"),
                   **({"reg": i.get("reg"), "own": True} if i.get("own") else {})}
                  for i in (o.get("items") or [])],
        # книжка клиентов: кто это и по какому ценнику посчитан заказ
        "client_id": o.get("client_id") or "",
        "wholesale": bool(o.get("own_prices")),
        "own_prices": o.get("own_prices") or {},
        "created_by_name": o.get("created_by_name", ""),
        "customer_id": o.get("customer_id", 0),
        "username": o.get("username", ""),
        "phone_shared": o.get("phone_shared", ""),
        "phone_extra": o.get("phone_extra", ""),
        "gmap_link": o.get("gmap_link", ""),
        "is_gps": bool(o.get("is_gps")),
        "tip": o.get("tip", 0),
        "review_score": o.get("review_score", 0),
        "operator_name": o.get("operator_name", ""),
        # Источник помечаем явно. У старых онлайн-заказов поля нет вовсе, и
        # «онлайн» до сих пор означало «не помечен телефонным» — так работать
        # можно ровно пока каналов два.
        "source": o.get("source") or "app",
        "deliver_by": o.get("deliver_by", ""),
        "eta": o.get("eta", 0),
        "payment_method": o.get("payment_method", ""),
        # Раздельная оплата: раскладка и наличная часть (владелец, 9 окт 2026).
        "pay_parts": __import__("cash_math").pay_parts(o),
        "cash_due": int(round(__import__("cash_math").cash_due(o))),
        # Оплачено онлайн: у криптового заказа в базе стоит paid и
        # payment_method, а поля prepaid нет вовсе — читаем все три.
        "prepaid": bool(o.get("prepaid") or o.get("paid")
                        or o.get("payment_method") == "crypto"),
        "lang": o.get("lang", "ru"),
        "timestamp": o.get("timestamp", ""),
        # Смена, в которую заказ приняли. Панель ставит по нему пометку, если
        # это не сегодня: заказ из вчерашней смены в ленте «в работе» — редкий
        # случай, и время без даты о нём не говорит ничего.
        "day": _bizday.order_day(o) or "",
        # Просьба водителя едет вместе с заказом: она меняет то, что оператор
        # должен с ним сделать, и прятать её за отдельным запросом нельзя.
        "driver_req": o.get("driver_req") or o.get("edit_request") or None,
        "delivered_by_driver": o.get("delivered_by_driver", ""),
        # Заведён задним числом: такой правится прямо в закрытых, а не через
        # возврат в доставку — в доставке он никогда не был.
        "backfilled": bool(o.get("backfilled")),
        "backfill_day": o.get("backfill_day", ""),
        # Водитель отметил, что увидел заказ и выехал. Координат тут нет и не
        # будет: где он едет — не хранится нигде, чтобы историю перемещений
        # нельзя было ни украсть, ни собрать.
        "driver_ack_at": o.get("driver_ack_at", ""),
        # Клиент платит валютой: код, курс на момент выбора, сумма в валюте.
        "pay_fx": _fx_view(o),
        # Расчёт наличными: сколько реально взяли (водитель).
        "settle": o.get("settle") or None,
    }


FX_SYM = {"USD": "$", "EUR": "€", "GBP": "£", "RUB": "₽", "TRY": "₺", "CNY": "¥",
          "KZT": "₸", "UAH": "₴", "INR": "₹", "JPY": "¥", "KRW": "₩", "GEL": "₾",
          "PLN": "zł", "CHF": "₣", "AED": "AED"}


def _fx_view(o: dict) -> dict | None:
    """Оплата в валюте глазами экрана: сумма считается из итога и курса на
    момент выбора — поправили состав, пересчиталась и она."""
    fx = o.get("pay_fx") or None
    if not fx or not fx.get("code") or not fx.get("rate"):
        return None
    try:
        rate = float(fx["rate"])
        total = float(o.get("total") or 0)
    except (TypeError, ValueError):
        return None
    if rate <= 0:
        return None
    return {"code": fx["code"], "name": fx.get("name") or fx["code"],
            "sym": FX_SYM.get(fx["code"], fx["code"]), "rate": rate,
            "amount": round(total / rate, 2), "at": fx.get("at", ""), "by": fx.get("by", "")}


# ── handlers ─────────────────────────────────────────────────────────────────
@require_operator
async def handle_ping(request):
    return web.json_response({
        "ok": True,
        "operator": _op_name(request["op_user"]),
        # Офис ≡ район, отдельного переключателя офиса в POS больше нет —
        # пустой список прячет его в интерфейсе.
        "offices": [],
        "districts": (_d := _districts_for(request, await _fresh_districts())),
        # Кто может встать за планшет. Список решает и то, что человек увидит:
        # выбрал себя — видишь свои районы, выбрал старшего — все.
        "people": _people_for(request, _d),
        # А если устройство принадлежит конкретному оператору — выбирать нечего:
        # телефон у человека один и всегда его. Список остаётся для планшета,
        # за который садятся по очереди.
        "pinned": TEST_PERSON if _tflag(request) else _staff_mod.operator_by_tg(request["op_user"].get("id")),
        # Тест-оператор: панель показывает пометку, заказы только тестовые.
        "test": _tflag(request),
        # Тестер, который заодно настоящий оператор, переключает режим сам.
        "test_allowed": request["op_user"].get("id") in TEST_OPERATOR_IDS,
        "server_time": datetime.now(timezone.utc).isoformat(),
    }, headers=CORS_HEADERS)


@require_operator
async def handle_catalog(request):
    items = []
    for p in _load_catalog():
        base = _full_price(p)          # полная цена, без онлайн-скидки
        is_beer = p.get("cat") == "Пиво"
        row = {
            "id": p.get("id"), "cat": p.get("cat", ""), "name": p.get("name", ""),
            "price": base, "stock": bool(p.get("stock", True)), "isBeer": is_beer,
            "img": p.get("img", ""),   # same hosted images the customer app shows
        }
        if is_beer:
            row["pack12"] = _full_price(p, 12)
            row["pack24"] = _full_price(p, 24)
        items.append(row)
    cats = {}
    for r in items:
        cats[r["cat"]] = cats.get(r["cat"], 0) + 1
    return web.json_response({
        "items": items,
        "categories": [{"cat": c, "count": n} for c, n in cats.items()],
    }, headers=CORS_HEADERS)


@require_operator
@needs_open
async def handle_create(request):
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid json"}, status=400, headers=CORS_HEADERS)

    # Client details are OPTIONAL — the operator may not have them on the call.
    name = str(body.get("customer_name", "")).strip()
    phone = str(body.get("phone", "")).strip()
    addr = str(body.get("address", "")).strip()
    if phone:
        phone = "+" + phone.lstrip("+")

    # Dispatch is required — район (carries its оператор) + which of its drivers takes it.
    dist = _district(str(body.get("district_id", "")).strip())
    driver = str(body.get("driver", "")).strip()
    if not dist:
        return web.json_response({"error": "district_required"}, status=400, headers=CORS_HEADERS)
    if driver not in _drivers_of(_tflag(request), dist):
        return web.json_response({"error": "driver_required"}, status=400, headers=CORS_HEADERS)
    if await _released_now(driver):
        return web.json_response({"error": "driver_released", "driver": driver},
                                 status=409, headers=CORS_HEADERS)

    items, err = _build_items(body.get("items"))
    if err:
        return web.json_response({"error": err}, status=400, headers=CORS_HEADERS)
    # Книжка клиентов (clients.py, владелец, 13 окт 2026): клиент, выбранный
    # из книжки, или знакомый по номеру. У оптовика личный ценник ложится в
    # цены строк, снимок цен — в заказ: правка ценника потом его не тронет.
    import clients as _clients
    client = await _clients.resolve(body.get("client_id"), phone)
    own_prices: dict = {}
    if client:
        # выбрали из книжки, а поля не трогали — имя и номер берём из неё
        if not phone and client.get("phones"):
            phone = client["phones"][0]["pretty"]
        if not name:
            name = client.get("name") or ""
        if _clients.wholesale_active(client):
            items, own_prices = _clients.apply_prices(items, client["wholesale"]["prices"])

    # Способ оплаты (владелец, 27 сен 2026). До этого крипту вбивали обычным
    # заказом с комментарием «крипта»: в выручке она была, а система считала
    # её наличными в кармане водителя — отсюда и расхождение со сданным.
    #
    # Крипта и перевод — деньги мимо водителя: в выручку идут, в его наличные
    # и в сбор выручки не попадают. Отдельной арифметики не заводим: обе
    # узнаёт cash_math.is_prepaid, и водитель, и «Обзор», и «Сбор выручки»
    # уже считают по ней.
    pay = str(body.get("payment_method", "")).strip().lower() or "cash"
    if pay not in ("cash", "crypto", "transfer"):
        return web.json_response({"error": "bad_payment", "need": "cash|crypto|transfer"},
                                 status=400, headers=CORS_HEADERS)
    # Раздельная оплата (владелец, 9 окт 2026): «175 криптой, 25 наличными» —
    # раскладка в pay_parts, сумма частей равна итогу; наличная часть идёт
    # через руки водителя, остальное мимо (cash_math.pay_parts).
    parts = None
    if body.get("pay_parts") is not None:
        parts, pay_, paid_, perr = _norm_parts(body.get("pay_parts"), await _pos_total(items))
        if perr:
            return web.json_response({"error": perr}, status=400, headers=CORS_HEADERS)
        pay = pay_

    uid = request["op_id"]
    # Офис ≡ район: ручной заказ приписывается тому району, который выбрал
    # оператор. Отдельного выбора офиса больше нет.
    office_id = dist["id"]

    # Authoritative total from the catalog (never trust the iPad's math).
    total = await _pos_total(items)
    # Подарка по телефону НЕТ: акция существует ради перехода в приложение, и
    # если она достаётся и голосом, переходить незачем. Оператор кладёт вино
    # только руками — и тогда это его решение, а не автоматика.

    # Заказ задним числом: смену не заполнили вовремя (приложение лежало, было
    # некогда), и выручка за тот день должна встать на своё место, а не на
    # сегодня. Такой заказ рождается сразу доставленным: он уже случился,
    # принимать и назначать по нему нечего.
    back = str(body.get("back_date", "")).strip()
    back_dt = None
    if back:
        try:
            d = datetime.strptime(back, "%Y-%m-%d").date()
        except ValueError:
            return web.json_response({"error": "bad_date"}, status=400, headers=CORS_HEADERS)
        today = _biz_date(datetime.now(DUBAI_TZ))
        if d > today:
            return web.json_response({"error": "future_date"}, status=400, headers=CORS_HEADERS)
        # Текущая смена ещё идёт — «задним числом» её не заполняют. Такой заказ
        # проходит обычным путём, и закрывает его кнопка «Доставлен».
        if d == today:
            back = ""
            d = None
        if (today - d).days > 30:
            return web.json_response({"error": "too_old"}, status=400, headers=CORS_HEADERS)
        if d:
            # Ставим вечернее время той смены: минуты берём с текущих часов, чтобы
            # несколько заказов подряд не слиплись в одну секунду, а час — 20:00,
            # он гарантированно внутри той же смены (она начинается в 12:00).
            n = datetime.now(DUBAI_TZ)
            back_dt = datetime(d.year, d.month, d.day, 20, n.minute, n.second,
                               tzinfo=DUBAI_TZ).astimezone(timezone.utc)

    # Чего на полке водителя числится ноль, продать нельзя (владелец, 8 ноя
    # 2026). Заказ задним числом — уже случившаяся продажа: сегодняшний
    # остаток о ней ничего не говорит, его не держим.
    if not back:
        shelf, пусто = await _zero_stock(items, driver, office_id)
        if пусто:
            return _out_of_stock(shelf, пусто)

    # Смену района за текущие учётные сутки уже закрыли (владелец, 9 окт
    # 2026: два ночных заказа, вписанные в 06:13 после закрытия в 05:57,
    # уехали в новый день). Запоздалая запись закрытой смены или настоящий
    # новый заказ — знает только оператор: без ответа отказываем 409
    # day_closed, ответ приходит в day_pick. «closed» — заказ той, закрытой
    # смены: он уже случился, идёт тем же путём, что заказ задним числом
    # (сразу доставлен, помечен backfilled), только временем — настоящим.
    # «next» — новый: как и раньше, следующим днём (db.order_day_now).
    if not back:
        today_s = _biz_date(datetime.now(DUBAI_TZ)).isoformat()
        closed = await db.shift_day_get(today_s, office_id)
        if closed:
            pick = str(body.get("day_pick") or "").strip()
            if pick not in ("closed", "next"):
                at = closed.get("closed_at")
                try:
                    hm = datetime.fromisoformat(str(at).replace("Z", "+00:00")).astimezone(DUBAI_TZ).strftime("%H:%M")
                except (ValueError, TypeError):
                    hm = ""
                return web.json_response({"error": "day_closed", "day": today_s,
                                          "next_day": _bizday.next_day(today_s), "closed_hm": hm,
                                          "district": dist["name"]}, status=409, headers=CORS_HEADERS)
            if pick == "closed":
                back = today_s
                back_dt = datetime.now(timezone.utc)

    now = (back_dt or datetime.now(timezone.utc)).isoformat()
    entered_at = datetime.now(timezone.utc).isoformat()
    op_display = _op_name(request["op_user"])
    order = {
        "order_id": _new_oid(),
        "customer_id": 0,                       # int + present — see module docstring
        "customer_name": name or "—",
        "username": "—",
        "phone": phone,
        "address": addr,
        "location": {}, "gmap_link": "", "is_gps": False,
        "items": items,
        "item_lines": _item_lines(items),
        "tip": 0, "total": total, "lang": "ru",
        "office_id": office_id,
        "office_name": OFFICE_NAMES.get(office_id, office_id),
        "comment": str(body.get("comment", "")).strip(),
        "payment_method": pay,
        # Оплачено мимо водителя — тем же признаком, что у криптозаказов из
        # бота: водитель не должен ехать забирать деньги второй раз. С
        # раскладкой — только если наличной части нет.
        **({"paid": True} if (pay in ("crypto", "transfer") and not parts) or (parts and parts["cash"] == 0) else {}),
        **({"pay_parts": parts} if parts else {}),
        # dispatch
        "district_id": dist["id"],
        "district": dist["name"],
        "dispatch_operator": dist["operator"],
        "driver": driver,
        # Accepted at creation — the operator on the phone IS the acceptor.
        # Deliberately NO eta / deliver_by: timing stays verbal (owner's call).
        # Задним числом — сразу доставлен: заказ уже состоялся.
        "status": "delivered" if back_dt else "approved",
        # С чьей полки уехал товар — район водителя (stock_routes._stock_office).
        **({"stock_office": _staff_mod.stock_office(driver, office_id)} if back_dt else {}),
        "confirmed_at": now,
        # День заказа: задним числом — тот день; иначе текущие сутки, а если
        # смену района за них уже закрыли — следующие (bizday.py).
        "day": back or await db.order_day_now(office_id),
        "operator_id": uid,
        "source": "manual",
        "created_by": uid,
        "created_by_name": op_display,
        "timestamp": now,
        # книжка клиентов: кто это и по какому ценнику посчитано
        **({"client_id": client["_id"], "client_name": client.get("name") or ""} if client else {}),
        **({"own_prices": own_prices, "wholesale": True} if own_prices else {}),
        **({"address_id": str(body.get("address_id") or "")[:16]} if body.get("address_id") else {}),
        # Тест-оператор заводит только тест-заказы (db.py прячет их от всех).
        **({"test": True} if _tflag(request) else {}),
        **({"delivered_at": now, "delivered_by": op_display,
            # След того, что заказ внесён позже: деньги, попавшие в отчёт задним
            # числом, обязаны быть отличимы от обычных.
            "backfilled": True, "backfill_day": back, "backfill_at": entered_at}
           if back_dt else {}),
    }
    await db.save_order(order["order_id"], order)
    try:
        await _clients.remember(order, by=op_display)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[pos] книжка клиентов: {e}")

    if back_dt:
        # Ни карточек операторам, ни сообщения водителю: решать по этому заказу
        # нечего, везти — тем более. Владельцу — отдельным событием.
        try:
            from owner_routes import notify_owners_force
            d_h, d_m = back[8:10], back[5:7]
            _it = "\n".join(f"• {i.get('name','')} ×{i.get('qty',1)}" for i in items) or "—"
            await notify_owners_force(
                "orders.backfilled",
                f"📅 *Заказ внесён задним числом*\n"
                f"За {d_h}.{d_m} · #{order['order_id']}\n"
                f"Внёс: {op_display} · район {dist['name']} · водитель {driver}\n"
                f"💰 *{total} AED* — уже числится доставленным\n"
                f"🛒 Позиции:\n{_it}", test=_tflag(request))
        except Exception as e:
            log.error(f"[pos] backfill notify failed: {e}")
        log.info(f"[pos] заказ задним числом #{order['order_id']} за {back} "
                 f"({op_display}, {total} AED)")
        return web.json_response({"order_id": order["order_id"], "total": total,
                                  "back_date": back}, headers=CORS_HEADERS)

    op_msg_ids = await _fanout_new(order)
    await notify_driver(order, "new")
    if op_msg_ids:
        await db.update_order(order["order_id"], op_msg_ids=op_msg_ids)
        order["op_msg_ids"] = op_msg_ids

    # Owner notification — same tier pipeline as app orders, 📞 header.
    try:
        from owner_routes import notify_new_order
        from api_server import _FOUNDER_ID, _PREMIUM_IDS, _WORLDWIDE_IDS
        await notify_new_order(order["order_id"], total, order["customer_name"],
                               phone, order["address"] or "—", order["office_name"],
                               0, _FOUNDER_ID, _PREMIUM_IDS, _WORLDWIDE_IDS,
                               items=items,
                               manual={"operator": op_display,
                                       "district": dist["name"],
                                       "dispatch_operator": dist["operator"],
                                       "driver": driver},
                               test=_tflag(request))
    except Exception as e:
        log.error(f"[pos] owner notify failed: {e}")

    log.info(f"[pos] manual order #{order['order_id']} by {uid} "
             f"office={office_id} total={total}")
    return web.json_response({"order_id": order["order_id"], "total": total},
                             headers=CORS_HEADERS)


async def _needs_verify(order: dict) -> bool:
    """Ждёт ли этот заказ решения по верификации.

    Правило одно на всю систему и живёт в api_server: человек проверен, если
    верифицирован формально ЛИБО уже получал заказ — курьер видел его в лицо.
    Пока решения нет, заказ принимать нельзя, и панель обязана вести себя так
    же, как бот: там на непроверенном клиенте вместо «Принять» стоят
    «Верифицировать» и «Не верифицировать».
    """
    cid = int(order.get("customer_id") or 0)
    if not cid:
        return False                      # телефонный заказ — верифицировать некого
    from api_server import _is_vetted
    return not _is_vetted(await db.get_user(cid))


async def _get_pos_order(oid: str):
    """Заказ, которым панель вправе управлять.

    Раньше это были только телефонные. Теперь и онлайн: после принятия разницы
    между ними нет — тот же адрес, тот же водитель, то же время."""
    order = await db.get_order(oid)
    return order or None


@require_operator
async def handle_list(request):
    """Today's (Dubai) manual orders. Привязки офис→оператор пока нет —
    оператор видит все ручные заказы за сегодня."""
    uid = request["op_id"]
    # «Сегодня» для оператора — его смена (12:00→12:00), а не календарные сутки:
    # заказ, принятый в 02:00, всё ещё относится к текущей смене.
    today = _biz_date(datetime.now(DUBAI_TZ))
    out = []
    all_orders = await db.get_all_orders(test=_tflag(request))
    for o in all_orders.values():
        if o.get("source") != "manual":
            continue
        if _biz_date_of(o) != today:
            continue
        out.append(_summary(o))
    out.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
    return web.json_response({"orders": out}, headers=CORS_HEADERS)


async def _customer_card(oid: str):
    """Перерисовать карточку заказа у клиента.

    Тем же текстом, что рисует бот: карточка живёт в customer_card.py как раз
    затем, чтобы два процесса не рассказывали клиенту разное."""
    from api_server import tg_edit, tg_send, BOT_TOKEN
    from customer_card import render_customer_card
    order = await db.get_order(oid)
    cid = (order or {}).get("customer_id")
    if not order or not cid:
        return                                  # телефонный заказ — некому
    if order.get("customer_widget"):            # карточка-виджет: только данные
        import widget_card as _widget
        await _widget.refresh(order)
        return
    text = render_customer_card(order, order.get("lang", "ru"))
    mid = order.get("customer_msg_id") or (order.get("customer_msg_ids") or [None])[0]
    if mid:
        try:
            r = await tg_edit(BOT_TOKEN, cid, mid, text, parse_mode="Markdown")
            if r and r.get("ok"):
                return
        except Exception as e:
            log.debug(f"[pos] карточка клиента {cid}/{mid}: {e}")
    try:
        r = await tg_send(BOT_TOKEN, cid, text, parse_mode="Markdown")
        if r and r.get("ok"):
            await db.update_order(oid, customer_msg_id=r["result"]["message_id"])
    except Exception as e:
        log.warning(f"[pos] клиенту {cid}: {e}")


def _lane(o: dict) -> str:
    """В какую ленту попадает заказ.

    Делим по стадии, а не по источнику: онлайн приходит требующим решения,
    телефонный рождается принятым. Источник — пометка на строке, не отдельный
    экран: после принятия вопрос уже не «откуда», а «что едет и куда»."""
    st = o.get("status", "")
    if st == "pending":
        return "new"
    if st == "approved":
        return "work"
    if st in ("delivered", "cancelled", "declined"):
        return "done"
    return ""


@require_operator
async def handle_queue(request):
    """Очередь панели: новые, в работе и закрытые за смену.

    Кто спрашивает — тот и определяет, что видно: имя выбранного за планшетом
    оператора приходит в запросе. Планшет общий, аккаунт у него один, и по
    аккаунту отличить Умара от Джанабиля нельзя."""
    districts = await _fresh_districts()
    people = _people_for(request, districts)
    who = (request.query.get("as") or "").strip()
    scope = _scope(people, who, districts)
    if not scope:
        return web.json_response({"error": "unknown_operator", "people": people},
                                 status=400, headers=CORS_HEADERS)

    today = _biz_date(datetime.now(DUBAI_TZ))
    # Оператор может стоять на прошлой смене — тогда «за день» показывает её,
    # а не сегодняшнюю. Новые и в работе остаются живыми в любом случае:
    # заказ, требующий ответа сейчас, не должен исчезать оттого, что человек
    # заполняет позавчерашний день.
    day = today
    ask = (request.query.get("day") or "").strip()
    if ask:
        try:
            day = datetime.strptime(ask, "%Y-%m-%d").date()
        except ValueError:
            day = today
    lanes = {"new": [], "work": [], "done": []}
    counts = {"app": 0, "manual": 0}
    route_by, wait_by = {}, {}          # для просьб закрыть смену: у кого в пути, где новые
    for o in (await db.get_all_orders(test=_tflag(request))).values():
        lane = _lane(o)
        if not lane:
            continue
        if lane == "work" and (o.get("driver") or "").strip() and _biz_date_of(o) == today:
            route_by[o["driver"].strip()] = route_by.get(o["driver"].strip(), 0) + 1
        if lane == "new":
            wait_by[o.get("office_id") or ""] = wait_by.get(o.get("office_id") or "", 0) + 1
        # Район заказа определяется адресом ещё при создании; заказы без
        # района видит только старший — иначе они не видны вообще никому.
        oid_dist = o.get("office_id") or ""
        if oid_dist not in scope and not (oid_dist == "" and len(scope) == len(districts)):
            continue
        od = _biz_date_of(o)
        if od is None:
            continue
        # Новые и в работе показываем любого возраста: незакрытый заказ — это
        # работа, которую кто-то должен доделать, и спрятать её нельзя.
        #
        # Раньше «в работе» отсекались чужим днём — и заказ мог исчезнуть с
        # панели совсем (#AMB1590679, 25 сен 2026: оператор вернул доставленный
        # заказ, чтобы поправить состав). День у такого заказа — та смена, в
        # которую его приняли, а вернули его в следующую: в «в работе» он не
        # проходил по дню, в «закрытые» — больше не подходил по статусу. Ни в
        # одной ленте, при живом статусе и назначенном водителе.
        #
        # Закрытые — за выбранный день: там как раз листают историю.
        if lane == "done" and od != day:
            continue
        row = _summary(o)
        if lane == "new":
            row["needs_verify"] = await _needs_verify(o)
        lanes[lane].append(row)
        if lane == "work":
            counts["manual" if o.get("source") == "manual" else "app"] += 1
    lanes["new"].sort(key=lambda x: x.get("timestamp", ""))          # старые сверху
    lanes["work"].sort(key=lambda x: x.get("deliver_by", "") or "~")
    lanes["done"].sort(key=lambda x: x.get("timestamp", ""), reverse=True)
    # Просьбы водителей закрыть смену раньше (18 сен 2026): едут с каждым опросом
    # очереди, чтобы панель звенела на них сразу, как на новый заказ. И кого уже
    # отпустили — их панель не даёт выбрать для нового заказа.
    creqs, rel = [], set()
    if not _tflag(request):
        try:
            rows_c = await close_req.day_rows(today.isoformat())
            rel = close_req.released_names(rows_c)
            creqs = await close_req.open_for(today.isoformat(), set(scope), rows=rows_c,
                                             route_by_driver=route_by, waiting_by_district=wait_by)
        except Exception as e:
            log.warning(f"[pos] просьбы закрыть смену не прочитаны: {e}")
    # Сверка смены: районы, где горит несовпадение, — панель мигает ими и
    # «Итогами», пока оператор не ответил (владелец, 9 окт 2026).
    recon_alert = []
    if not _tflag(request):
        try:
            import shift_recon
            recon_alert = await shift_recon.alerts_for(
                today.isoformat(), set(scope), list((await db.get_all_orders()).values()))
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[pos] сверка в очереди: {e}")
    return web.json_response({
        "recon_alert": recon_alert,
        "as": who, "senior": next(x["senior"] for x in people if x["name"] == who),
        # Панель берёт водителей для назначения отсюда: тест-оператору — только
        # тест-водитель, иначе лист назначения показывает настоящих, а сервер
        # их для тест-заказа не принимает.
        "districts": [{**d, "released": sorted(n for n in (d.get("drivers") or []) if n in rel)}
                      for d in _districts_for(request, districts) if d["id"] in scope],
        "close_reqs": creqs,
        "new": lanes["new"], "work": lanes["work"], "done": lanes["done"],
        "counts": counts, "day": day.isoformat(), "today": today.isoformat(),
        "now": datetime.now(timezone.utc).isoformat(),
    }, headers=CORS_HEADERS)


@require_operator
@needs_open
async def handle_accept(request):
    """Принять онлайн-заказ: водитель и время одним действием.

    Отдельного «принять сейчас, назначить потом» нет намеренно — это лишний
    повод забыть, а заказ без водителя не виден никому."""
    oid = request.match_info["oid"]
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)

    districts = await _fresh_districts()
    people = _people_for(request, districts)
    who = (body.get("as") or "").strip()
    if not _scope(people, who, districts):
        return web.json_response({"error": "unknown_operator"}, status=400, headers=CORS_HEADERS)

    order = await db.get_order(oid)
    if not order:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    # Сервер держит те же ворота, что и экран: кнопку можно не показать, но
    # запрос всё равно придёт — со старой вкладки, с чужого устройства, откуда
    # угодно.
    if await _needs_verify(order):
        return web.json_response({"error": "needs_verify"}, status=409, headers=CORS_HEADERS)
    if order.get("status") != "pending":
        return web.json_response({"error": "already_taken",
                                  "status": order.get("status"),
                                  "by": order.get("operator_name") or "",
                                  "driver": order.get("driver") or ""},
                                 status=409, headers=CORS_HEADERS)

    driver = str(body.get("driver", "")).strip()
    if driver not in _drivers_of(order, districts=districts):
        return web.json_response({"error": "driver_required"}, status=400, headers=CORS_HEADERS)
    if await _released_now(driver):
        return web.json_response({"error": "driver_released", "driver": driver},
                                 status=409, headers=CORS_HEADERS)
    try:
        eta = int(body.get("eta") or 0)
    except (TypeError, ValueError):
        eta = 0
    if eta not in (20, 25, 30, 35, 40, 50, 60):
        return web.json_response({"error": "eta_required"}, status=400, headers=CORS_HEADERS)

    now = datetime.now(timezone.utc)
    deliver_by = (datetime.now(DUBAI_TZ) + timedelta(minutes=eta)).strftime("%H:%M")
    got = await db.claim_order(oid, {
        "status": "approved", "eta": eta, "deliver_by": deliver_by,
        "confirmed_at": now.isoformat(), "updated_at": now.isoformat(),
        # Заказ относится к смене, в которой его приняли: пришёл утром, принят
        # после открытия — это уже сегодняшняя смена, а не вчерашняя.
        "day": await db.order_day_now(order.get("office_id") or ""),
        # Устройство одно на всех, поэтому в заказе живут оба: чей аккаунт
        # принял и кто за ним сидел. Без имени вся статистика троих схлопнется
        # в «Планшет операторов».
        "operator_id": request["op_id"], "operator_name": who,
        "accepted_via": "pos",
        "driver": driver, "driver_assigned_at": now.isoformat(), "assigned_by": who,
    })
    if not got:
        fresh = await db.get_order(oid) or {}
        return web.json_response({"error": "already_taken",
                                  "status": fresh.get("status"),
                                  "by": fresh.get("operator_name") or "",
                                  "driver": fresh.get("driver") or ""},
                                 status=409, headers=CORS_HEADERS)

    await _customer_card(oid)          # клиенту — подтверждение со временем
    await _refresh_cards(got)          # операторам — карточки без «Принять»
    await notify_driver(got, "new")    # водителю — заказ
    log.info(f"[pos] #{oid} принял {who} · водитель {driver} · ETA {eta}")
    return web.json_response({"ok": True, "order": _summary(got)}, headers=CORS_HEADERS)


@require_operator
async def handle_customer(request):
    """Карточка клиента — то же, что «Клиент» в боте.

    Оператор решает не по одной строке адреса: сколько раз человек заказывал,
    сколько отменил, верифицирован ли и нет ли на нём заметки. Без этого
    принять заказ можно только вслепую."""
    try:
        cid = int(request.match_info["cid"])
    except (TypeError, ValueError):
        return web.json_response({"error": "bad_id"}, status=400, headers=CORS_HEADERS)
    u = await db.get_user(cid) or {}
    orders = [o for o in (await db.get_all_orders(test=_tflag(request))).values()
              if int(o.get("customer_id") or 0) == cid]
    orders.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
    return web.json_response({
        "customer_id": cid,
        "name": u.get("full_name") or u.get("name") or "—",
        "note": u.get("custom_name", ""),
        "username": u.get("username", ""),
        "phone_verified": u.get("phone_verified", ""),
        "verified": bool(u.get("verified")),
        "verify_source": u.get("verify_source", ""),
        "verify_recommender_name": u.get("verify_recommender_name", ""),
        "banned": bool(u.get("banned")),
        "ban_reason": u.get("ban_reason", ""),
        "first_seen": str(u.get("first_seen") or ""),
        "orders_total": u.get("orders_total", 0),
        # Доставлено и потрачено — по самим заказам: счётчики на клиенте
        # отставали у всех, кому доставку закрывали из приложения.
        "orders_done": sum(1 for o in orders if o.get("status") == "delivered" and not o.get("test")),
        "orders_declined": u.get("orders_declined", 0),
        # заказы «без оплаты» в потраченное не идут — денег по ним не было
        "total_spent": sum(int(o.get("total") or 0) for o in orders
                           if o.get("status") == "delivered" and not o.get("test")
                           and o.get("payment_method") != "free"),
        "invited_via": u.get("invited_via", ""),
        "last": [{"order_id": o.get("order_id"), "status": o.get("status"),
                  "total": o.get("total", 0), "timestamp": o.get("timestamp", ""),
                  "address": o.get("address", "")} for o in orders[:8]],
    }, headers=CORS_HEADERS)


@require_operator
async def handle_customer_act(request):
    """Действия по клиенту: верификация, заметка, блокировка.

    Те же три, что в боте. Разблокировка тоже здесь: заблокировать по ошибке
    легко, а искать потом, где это отменить, — отдельное мучение."""
    try:
        cid = int(request.match_info["cid"])
    except (TypeError, ValueError):
        return web.json_response({"error": "bad_id"}, status=400, headers=CORS_HEADERS)
    try:
        body = await request.json()
    except Exception:
        body = {}
    act = (body.get("act") or "").strip()
    me = request["op_id"]
    if act == "verify":
        await db.verify_user(cid)
        try:
            await db.undecline_verification(cid)
        except Exception:
            pass
    elif act == "note":
        await db.set_user_field(cid, custom_name=str(body.get("note", "")).strip())
    elif act == "ban":
        await db.ban_user(cid, str(body.get("reason", "")).strip() or "без причины", me)
    elif act == "decline_verify":
        # Как в боте: отказ по человеку закрывает и его неотвеченные заказы —
        # иначе они остались бы висеть в очереди навсегда.
        await db.decline_verification(cid)
        if body.get("reason"):
            await db.set_user_field(cid, verify_decline_reason=str(body["reason"]).strip())
        now = datetime.now(timezone.utc).isoformat()
        for po in await db.get_pending_orders_for_user(cid):
            poid = po.get("order_id")
            if not poid:
                continue
            await db.update_order(poid, status="declined", updated_at=now,
                                  declined_at=now, decline_reason="верификация не пройдена")
            try:
                await db._increment_user(cid, orders_declined=1)
            except Exception:
                pass
            await _customer_card(poid)
            await _refresh_cards(await db.get_order(poid) or {})
    elif act == "unban":
        await db.set_user_field(cid, banned=False, ban_reason="")
    else:
        return web.json_response({"error": "unknown_act"}, status=400, headers=CORS_HEADERS)
    log.info(f"[pos] клиент {cid}: {act} (оператор {me})")
    request.match_info["cid"] = str(cid)
    return await handle_customer(request)


@require_operator
@needs_open
async def handle_decline(request):
    """Отклонить новый заказ — то же, что «Отклонить» в боте."""
    oid = request.match_info["oid"]
    order = await db.get_order(oid)
    if not order:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    if order.get("status") != "pending":
        return web.json_response({"error": "already_taken", "status": order.get("status"),
                                  "by": order.get("operator_name") or ""},
                                 status=409, headers=CORS_HEADERS)
    try:
        body = await request.json()
    except Exception:
        body = {}
    now = datetime.now(timezone.utc).isoformat()
    got = await db.claim_order(oid, {
        "status": "declined", "updated_at": now, "declined_at": now,
        "operator_id": request["op_id"], "operator_name": (body.get("as") or "").strip(),
        "decline_reason": str(body.get("reason", "")).strip(),
    })
    if not got:
        fresh = await db.get_order(oid) or {}
        return web.json_response({"error": "already_taken", "status": fresh.get("status"),
                                  "by": fresh.get("operator_name") or ""},
                                 status=409, headers=CORS_HEADERS)
    await _customer_card(oid)
    await _refresh_cards(got)
    return web.json_response({"ok": True}, headers=CORS_HEADERS)


@require_operator
async def handle_one(request):
    """Один заказ целиком — для карточки в панели."""
    order = await db.get_order(request.match_info["oid"])
    if not order:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    row = _summary(order)
    row["needs_verify"] = await _needs_verify(order)
    # Разговор кладём только в открытый заказ: в списке он не нужен, а весит
    # больше всей остальной карточки.
    row["chat"] = [{"by": m.get("by", ""), "name": m.get("name", ""),
                    "text": m.get("text", ""), "at": str(m.get("at") or ""),
                    "kind": m.get("kind", "")} for m in (order.get("chat") or [])]
    # Открыли карточку — значит прочитали.
    if _chat_new(order, "operator"):
        await db.order_chat_seen(row["order_id"], "operator",
                                 datetime.now(timezone.utc).isoformat())
    return web.json_response({"order": row}, headers=CORS_HEADERS)


def _chat_new(o: dict, side: str) -> int:
    seen = str(o.get(f"chat_seen_{side}") or "")
    return sum(1 for m in (o.get("chat") or [])
               if m.get("by") != side and str(m.get("at") or "") > seen)


@require_operator
async def handle_driver_chats(request):
    """Разговоры с водителями — второй лист в «Поддержке».

    Клиенты и водители лежат рядом не случайно: и там и там оператор отвечает
    на вопрос, и вопрос ждёт. Разница в том, что клиент ждёт у телефона, а
    водитель — у чужой двери, поэтому его непрочитанное всегда сверху."""
    districts = await _fresh_districts()
    people = _people_for(request, districts)
    who = (request.query.get("as") or "").strip()
    scope = _scope(people, who, districts)
    rows = []
    for o in (await db.get_all_orders(test=_tflag(request))).values():
        chat = o.get("chat") or []
        if not chat:
            continue
        dist = o.get("office_id") or ""
        if scope and dist not in scope and not (dist == "" and len(scope) == len(districts)):
            continue
        last = chat[-1]
        rows.append({
            "order_id": o.get("order_id", ""), "driver": o.get("driver", ""),
            "address": o.get("address", ""), "status": o.get("status", ""),
            "district": _code_of(dist, districts),
            "n": len(chat), "unread": _chat_new(o, "operator"),
            "last": last.get("text", ""), "last_by": last.get("by", ""),
            "last_at": str(last.get("at") or ""),
            "kind": next((m.get("kind") for m in reversed(chat) if m.get("kind")), ""),
            "live": o.get("status") == "approved",
        })
    # Сверху непрочитанное, потом живые заказы, потом по свежести.
    rows.sort(key=lambda r: (not r["unread"], not r["live"], r["last_at"]), reverse=False)
    rows.sort(key=lambda r: (bool(r["unread"]), r["live"], r["last_at"]), reverse=True)
    return web.json_response({"chats": rows[:60],
                              "unread": sum(1 for r in rows if r["unread"])},
                             headers=CORS_HEADERS)


@require_operator
async def handle_chat_send(request):
    """Ответ водителю по заказу.

    Оператор до сих пор мог только решить по просьбе — «принять» или
    «отклонить». Половина ситуаций на адресе так не решается: сначала надо
    спросить. Ответ уходит водителю в бот и остаётся на заказе."""
    oid = request.match_info["oid"]
    order = await db.get_order(oid)
    if not order:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    try:
        body = await request.json()
    except Exception:
        body = {}
    text = str(body.get("text") or "").strip()[:600]
    if not text:
        return web.json_response({"error": "empty"}, status=400, headers=CORS_HEADERS)
    who = (body.get("as") or "").strip() or _op_name(request["op_user"])
    now = datetime.now(timezone.utc).isoformat()
    doc = await db.order_chat_add(oid, {"by": "operator", "name": who,
                                        "text": text, "at": now, "kind": ""})
    log.info(f"[pos] {who} отвечает по #{oid}: {text[:50]}")
    drv = (order.get("driver") or "").strip()
    if drv:
        await tell_driver(drv, f"💬 <b>Оператор по заказу #{oid}</b>\n{_esc_html(text)}")
    return web.json_response({"ok": True, "chat": [
        {"by": m.get("by", ""), "name": m.get("name", ""), "text": m.get("text", ""),
         "at": str(m.get("at") or ""), "kind": m.get("kind", "")}
        for m in ((doc or order).get("chat") or [])]}, headers=CORS_HEADERS)


def _esc_html(x) -> str:
    return (str(x or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


@require_operator
async def handle_patch(request):
    oid = request.match_info["oid"]
    order = await _get_pos_order(oid)
    if not order:
        return web.json_response({"error": "not found"}, status=404, headers=CORS_HEADERS)
    # Править можно и непринятый заказ: состав чаще всего и правят до принятия —
    # человек позвонил и попросил добавить бутылку. Проверка на «в пути»
    # осталась с тех пор, когда панель знала только телефонные заказы, а те
    # рождаются принятыми.
    # Заказ, заведённый задним числом, рождается доставленным — вернуть его в
    # доставку нельзя, он там никогда и не был. Значит правится как есть, а
    # AMBAR STAR узнаёт о каждой такой правке: это деньги закрытого дня.
    back = bool(order.get("backfilled"))
    if not back and order.get("status") not in ("pending", "approved"):
        return web.json_response({"error": "order is closed",
                                  "status": order.get("status")},
                                 status=409, headers=CORS_HEADERS)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid json"}, status=400, headers=CORS_HEADERS)

    upd = {}
    items_changed = False
    was_total = order.get("total", 0)
    if "items" in body:
        items, err = _build_items(body.get("items"), order.get("source") or "app")
        if err:
            return web.json_response({"error": err}, status=400, headers=CORS_HEADERS)
        items = _keep_gift(order.get("items"), items)
        import offers as _of
        items = _of.keep_lines(order.get("items"), items)
        # Добавленное в заказ держит тот же ноль на полке, что и новый заказ
        # (владелец, 8 ноя 2026): только строки, которых не было или которых
        # стало больше. Заказ закрытого дня — уже случившаяся продажа.
        if not back:
            drv = str(body.get("driver", order.get("driver") or "")).strip()
            off = str(body.get("district_id", order.get("district_id") or order.get("office_id") or "")).strip()
            shelf, пусто = await _zero_stock(_grown_lines(order.get("items"), items), drv, off)
            if пусто:
                return _out_of_stock(shelf, пусто)
        # личный ценник клиента: снимок заказа главнее, текущий ценник — для
        # строк, которых в снимке не было (clients.py)
        import clients as _clients
        prices = dict(order.get("own_prices") or {})
        cl = await _clients.get(str(order.get("client_id") or "")) if order.get("client_id") else None
        if cl and _clients.wholesale_active(cl):
            prices = {**cl["wholesale"]["prices"], **prices}
        if prices:
            items, used = _clients.apply_prices(items, prices)
            upd["own_prices"] = used
            upd["wholesale"] = bool(used)
        total = await _order_total_for(order, items)
        items_changed = _items_sig(items) != _items_sig(order.get("items"))
        upd.update(items=items, item_lines=_item_lines(items),
                   subtotal=total, total=total)
    # dispatch changes (район carries its operator; driver must belong to it)
    if "district_id" in body or "driver" in body:
        dist = _district(str(body.get("district_id", order.get("district_id", ""))).strip())
        driver = str(body.get("driver", order.get("driver", ""))).strip()
        if not dist:
            return web.json_response({"error": "district_required"}, status=400, headers=CORS_HEADERS)
        if driver not in _drivers_of(order, dist):
            return web.json_response({"error": "driver_required"}, status=400, headers=CORS_HEADERS)
        # Переназначить на отпущенного нельзя; править заказ, который уже на нём, — можно.
        if driver != (order.get("driver") or "").strip() and await _released_now(driver):
            return web.json_response({"error": "driver_released", "driver": driver},
                                     status=409, headers=CORS_HEADERS)
        upd.update(district_id=dist["id"], district=dist["name"],
                   dispatch_operator=dist["operator"], driver=driver)
    for f in ("customer_name", "phone", "address", "comment"):
        if f in body:
            v = str(body.get(f, "")).strip()
            if f == "phone" and v:
                v = "+" + v.lstrip("+")
            if f == "customer_name" and not v:
                v = "—"
            upd[f] = v
    # Способ оплаты правится вместе с остальным: оператор мог поставить
    # наличные, а клиент перевёл. Заодно снимаем/ставим «оплачено», иначе
    # водитель поедет забирать деньги по заказу, который уже оплачен.
    pay_changed = False
    if "payment_method" in body or body.get("pay_parts") is not None:
        pay = str(body.get("payment_method", "")).strip().lower() or "cash"
        if pay not in ("cash", "crypto", "transfer"):
            return web.json_response({"error": "bad_payment", "need": "cash|crypto|transfer"},
                                     status=400, headers=CORS_HEADERS)
        # Долг и «без оплаты» через эту ручку не трогаем: их ставят отдельно,
        # и «наличные» из панели стёрли бы решение владельца.
        if str(order.get("payment_method") or "") not in ("debt", "free"):
            new_total = int(upd.get("total", order.get("total") or 0))
            parts = None
            if body.get("pay_parts") is not None:
                parts, pay, _paid, perr = _norm_parts(body.get("pay_parts"), new_total)
                if perr:
                    return web.json_response({"error": perr}, status=400, headers=CORS_HEADERS)
            fields = _pay_fields(parts, pay)
            import cash_math as _cm
            if fields["payment_method"] != order.get("payment_method") or fields["pay_parts"] != _cm.pay_parts(order):
                pay_changed = True
            upd.update(fields)
    elif items_changed and order.get("pay_parts"):
        # Состав поправили, а раскладку нет: наличная часть берёт разницу.
        import cash_math as _cm
        fitted = _fit_parts(_cm.pay_parts(order), int(upd.get("total", order.get("total") or 0)))
        if fitted and "_only" in fitted:
            upd.update(_pay_fields(None, fitted["_only"]))
        else:
            upd.update(_pay_fields(fitted, "cash"))
        pay_changed = True
    if not upd:
        return web.json_response({"error": "nothing to update"}, status=400, headers=CORS_HEADERS)

    await db.update_order(oid, **upd)
    order.update(upd)
    if any(k in upd for k in ("phone", "address", "customer_name")):
        try:
            import clients as _clients
            await _clients.remember(order, by=_op_name(request["op_user"]), count=False)
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[pos] книжка клиентов при правке: {e}")
    await _refresh_cards(order)
    await notify_driver(order, "edit")     # у водителя на руках прошлая версия
    if pay_changed:
        await _pay_told(order, _op_name(request["op_user"]))

    # О правке заказа задним числом сообщаем всегда, даже если поменяли один
    # адрес: день уже закрыт, и владелец должен знать, что в нём что-то трогали.
    if items_changed or back:
        try:
            from owner_routes import notify_owners_force
            _items_txt = "\n".join(f"• {i.get('name','')} ×{i.get('qty',1)}"
                                   for i in order.get("items", [])) or "—"
            who = _op_name(request["op_user"])
            if back:
                day = order.get("backfill_day") or ""
                head = f"✏️ *Заказ за {_day_ru(day)} изменён #{oid}* — оператором {who}"
                money = (f"💰 Итог: *{order.get('total', 0)} AED* (было {was_total})"
                         if order.get("total", 0) != was_total
                         else f"💰 Итог: *{order.get('total', 0)} AED* — без изменений")
                what = ", ".join(k for k in upd if k in
                                 ("items", "address", "comment", "customer_name",
                                  "phone", "district_id", "driver")) or "—"
                await notify_owners_force(
                    "orders.edited",
                    f"{head}\n{money}\n📝 Поправили: {what}\n🛒 Позиции:\n{_items_txt}",
                    test=bool(order.get("test")))
            else:
                await notify_owners_force(
                    "orders.edited",
                    f"✏️ *Заказ изменён #{oid}* — оператором {who} (📞 ручной)\n"
                    f"💰 Новый итог: *{order.get('total', 0)} AED*\n"
                    f"🛒 Позиции:\n{_items_txt}", test=bool(order.get("test")))
        except Exception as e:
            log.error(f"[pos] edited notify failed: {e}")
    return web.json_response({"ok": True, "order": _summary(order)}, headers=CORS_HEADERS)


async def _pay_told(order: dict, who: str):
    """Оплата заказа изменилась: водителю — сколько брать наличными, владельцу
    — что и кто поменял (деньги меняются в его отчётах)."""
    import cash_math as _cm
    oid = order.get("order_id") or ""
    due = int(round(_cm.cash_due(order)))
    try:
        if (order.get("driver") or "").strip() and order.get("status") in ("approved", "delivered"):
            await tell_driver(order["driver"],
                              f"💳 <b>Оплата заказа #{oid}</b>: {_pay_text(order)}\n"
                              + (f"Наличными взять <b>{due} AED</b>" if due else "Наличных не брать"))
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[pos] оплата #{oid}: водителю не сказали: {e}")
    try:
        from owner_routes import notify_owners_force
        await notify_owners_force(
            "orders.edited",
            f"💳 *Оплата заказа #{oid} изменена* — оператором {who}\n"
            f"Теперь: *{_pay_text(order)}* · итог {order.get('total', 0)} AED"
            + (f"\nЗаказ уже доставлен ({order.get('driver') or '—'})" if order.get("status") == "delivered" else ""),
            test=bool(order.get("test")))
    except Exception as e:                                   # noqa: BLE001
        log.error(f"[pos] pay notify failed: {e}")


@require_operator
async def handle_pay(request):
    """POST /api/operator/orders/{oid}/pay {as, payment_method | pay_parts} —
    поменять, чем платили: целиком одним способом или раскладкой «150 наличными ·
    100 криптой» (владелец, 9 окт 2026: клиент заказал за наличные, а у двери
    часть отдал криптой). Можно у заказа в работе и у доставленного; долг и
    «без оплаты» не трогаем. Водителю — сколько брать наличными, владельцу —
    событие."""
    oid = request.match_info["oid"]
    order = await _get_pos_order(oid)
    if not order:
        return web.json_response({"error": "not found"}, status=404, headers=CORS_HEADERS)
    if order.get("status") not in ("pending", "approved", "delivered"):
        return web.json_response({"error": "order is closed"}, status=409, headers=CORS_HEADERS)
    if str(order.get("payment_method") or "") in ("debt", "free"):
        return web.json_response({"error": "fixed_payment"}, status=409, headers=CORS_HEADERS)
    try:
        body = await request.json()
    except Exception:
        body = {}
    pay = str(body.get("payment_method", "")).strip().lower() or "cash"
    if pay not in ("cash", "crypto", "transfer"):
        return web.json_response({"error": "bad_payment", "need": "cash|crypto|transfer"},
                                 status=400, headers=CORS_HEADERS)
    parts = None
    if body.get("pay_parts") is not None:
        parts, pay, _paid, perr = _norm_parts(body.get("pay_parts"), int(order.get("total") or 0))
        if perr:
            return web.json_response({"error": perr}, status=400, headers=CORS_HEADERS)
    fields = _pay_fields(parts, pay)
    import cash_math as _cm
    if fields["payment_method"] == order.get("payment_method") and fields["pay_parts"] == _cm.pay_parts(order):
        return web.json_response({"ok": True, "order": _summary(order)}, headers=CORS_HEADERS)
    who = _op_name(request["op_user"])
    hist = list(order.get("pay_log") or [])
    hist.append({"at": datetime.now(timezone.utc).isoformat(), "by": who,
                 "from": _pay_text(order), "to": _pay_text({**order, **fields})})
    fields["pay_log"] = hist[-20:]
    await db.update_order(oid, **fields)
    order.update(fields)
    try:
        await _refresh_cards(order)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[pos] оплата #{oid}: карточки не обновлены: {e}")
    await _pay_told(order, who)
    log.info(f"[pos] оплата #{oid}: {hist[-1]['from']} → {hist[-1]['to']} ({who})")
    return web.json_response({"ok": True, "order": _summary(order)}, headers=CORS_HEADERS)


@require_operator
@needs_open
async def handle_cancel(request):
    oid = request.match_info["oid"]
    order = await _get_pos_order(oid)
    if not order:
        return web.json_response({"error": "not found"}, status=404, headers=CORS_HEADERS)
    if order.get("status") != "approved":
        return web.json_response({"error": "order is closed"}, status=409, headers=CORS_HEADERS)
    try:
        body = await request.json()
    except Exception:
        body = {}
    who = (body.get("as") or "").strip() or _op_name(request["op_user"])
    req = order.get("driver_req") or {}
    if req.get("kind") == "cancel" and req.get("status") == "open":
        await db.update_order(oid, driver_req={**req, "status": "applied", "decided_by": who,
                                               "decided_at": datetime.now(timezone.utc).isoformat()})
        await tell_driver(req.get("by", ""), f"🚫 Оператор отменил заказ #{oid} по вашей просьбе")
    await _do_cancel(oid, order, who, str(body.get("reason") or "").strip()[:200])
    return web.json_response({"ok": True}, headers=CORS_HEADERS)


async def tell_driver(name: str, text: str):
    """Короткое сообщение водителю в его бот. Решение оператора должно до него
    доехать: молчание он прочитает как «не заметили».

    Кроме одного случая. Если водитель включил скрытый режим, значит в его
    телефон смотрит кто-то ещё — и всплывший баннер от «AMBAR Водитель» выдаст
    маскировку вернее, чем что угодно на экране. Пока режим не снят, мы молчим:
    оператору об этом сказано в самой тревоге, связываться нужно звонком."""
    import os as _os
    from api_server import tg_send
    import config_staff as _staff
    tid = (_staff.driver_chats((name or "").strip()) or [0])[0]
    token = _os.getenv("DRIVER_BOT_TOKEN", "")
    if not (tid and token):
        return
    try:
        if await db.panic_get((name or "").strip()):
            log.warning(f"[pos] {name} в скрытом режиме — сообщение не отправлено")
            return
    except Exception as e:
        log.warning(f"[pos] проверка скрытого режима: {e}")
    try:
        await tg_send(token, tid, text, parse_mode="HTML")
    except Exception as e:
        log.warning(f"[pos] сообщение водителю {name}: {e}")


async def _close_delivered(oid: str, order: dict, who: str, by_driver: str = ""):
    """Закрыть заказ доставкой. Единственная дверь: и кнопка оператора, и
    подтверждение отметки водителя идут сюда, иначе выручка считалась бы
    по-разному в зависимости от того, кто нажал."""
    now = datetime.now(timezone.utc).isoformat()
    fields = {"status": "delivered", "updated_at": now, "delivered_at": now,
              "delivered_by": who,
              # С чьей полки уехал товар — район водителя, а не адреса: склад
              # списывает по нему (stock_routes._stock_office).
              "stock_office": _staff_mod.stock_office(order.get("driver"), order.get("office_id"))}
    if by_driver:
        fields["delivered_by_driver"] = by_driver
    await db.update_order(oid, **fields)
    order.update(status="delivered")
    await _count_delivered(oid, order)
    await _refresh_cards(order)
    await _customer_card(oid)
    try:
        from owner_routes import notify_owners
        sent = await notify_owners(
            "orders.delivered",
            f"✅ *Заказ доставлен #{oid}*\n"
            f"💰 {order.get('total', 0)} AED · {order.get('customer_name','—')}"
            + (f"\nПривёз {by_driver}, подтвердил {who}" if by_driver else ""),
            test=bool(order.get("test")))
        # Сохраняем id уведомлений: возврат из доставленных их снимает.
        if sent:
            await db.update_order(oid, _delivered_notif_msgs=sent)
    except Exception as e:
        log.error(f"[pos] delivered notify failed: {e}")


async def _count_delivered(oid: str, order: dict):
    """Доставка — в счёт клиента: +1 заказ, +сумма, а «В долг» ещё и на долг.

    Раньше это делал только бот оператора, и заказы, закрытые из приложения,
    в счёт не попадали: клиент с двумя доставленными заказами видел у себя
    «потрачено 0», карточка не давала ему статус, долг по заказу «В долг» не
    рос, а стена верификации считала его так и не заказавшим. Отметка на
    заказе делает счёт ровно одним — какой бы путь ни нажали и сколько раз."""
    try:
        cid = int(order.get("customer_id") or 0)
    except (TypeError, ValueError):
        cid = 0
    total = int(order.get("total") or 0)
    try:
        from api_server import _TEST_ACCOUNTS
    except Exception:                                   # noqa: BLE001
        _TEST_ACCOUNTS = set()
    if not cid or cid in _TEST_ACCOUNTS or order.get("test"):
        return
    # «Без оплаты» — клиент ничего не потратил: заказ в счётчике есть, денег нет
    spent = 0 if order.get("payment_method") == "free" else total
    try:
        if await db.claim_order_flag(oid, "stats_counted"):
            await db._increment_user(cid, orders_done=1, total_spent=spent)
    except Exception as e:                              # noqa: BLE001
        log.error(f"[pos] delivered counters failed for #{oid}: {e}")
    if order.get("payment_method") == "debt" and total:
        try:
            if await db.claim_debt_delivery(oid):
                await db.add_debt(cid, total, order_id=oid, note="delivered")
                log.info(f"[debt] +{total} AED to uid={cid} for #{oid}")
                # И водителю в расходы дня — «Нам должны» на сумму заказа,
                # старшему на решение (владелец, 20 сен 2026).
                import expense_routes as _exp
                await _exp.note_debt_order(order)
        except Exception as e:                          # noqa: BLE001
            log.error(f"[debt] increment failed for #{oid}: {e}")


async def _do_cancel(oid: str, order: dict, who: str, reason: str = ""):
    now = datetime.now(timezone.utc).isoformat()
    await db.update_order(oid, status="cancelled", cancelled_by=who,
                          cancelled_at=now, updated_at=now,
                          **({"cancel_reason": reason} if reason else {}))
    order.update(status="cancelled")
    # Бонус за допродажу по отменённому заказу не полагается: снимаем запись из
    # расходов дня водителя (сама допродажа на заказе остаётся историей).
    if (order.get("upsell") or {}).get("bonus") and (order.get("driver") or "").strip():
        try:
            await db.driver_expense_pull_order(_bizday.order_day(order) or _bizday.biz_day(),
                                               (order.get("driver") or "").strip(), oid, "upsell")
        except Exception as e:                                   # noqa: BLE001
            log.warning(f"[pos] бонус за допродажу по #{oid} не снят: {e}")
    # Отменённый заказ в долг никто не должен: снимаем и «Нам должны».
    if order.get("payment_method") == "debt":
        try:
            import expense_routes as _exp
            await _exp.drop_debt_order(order)
        except Exception as e:                                   # noqa: BLE001
            log.warning(f"[debt] «Нам должны» по #{oid} не снято: {e}")
    await notify_driver(order, "cancel")   # иначе водитель повезёт отменённый заказ
    await _refresh_cards(order)
    await _customer_card(oid)              # у телефонного заказа некому — молча выйдет
    try:
        from owner_routes import notify_owners
        await notify_owners(
            "orders.cancelled",
            f"🚫 *Заказ отменён #{oid}*\n"
            f"Оператор: {who}\n"
            + (f"Причина: {reason}\n" if reason else "")
            + f"💰 {order.get('total', 0)} AED · {order.get('customer_name','—')}",
            test=bool(order.get("test")))
    except Exception as e:
        log.error(f"[pos] cancel notify failed: {e}")
    try:
        await _cancel_after_arrival(oid, order, who)
    except Exception as e:                                   # noqa: BLE001
        log.error(f"[pos] отмена #{oid} после «На месте»: списания не заведены: {e}")


async def _cancel_after_arrival(oid: str, order: dict, who: str) -> list:
    """Заказ отменили после «На месте»: водитель стоял у клиента с товаром, и
    куда делись бутылки, отмена не знает. 8 окт 2026 заказ AMB8348160A
    (Baileys + Jose Cuervo Silver) отменили утром и тут же завели новый на один
    Jose Cuervo; Baileys ни продан, ни на полке — ревизия JVC 31 окт нашла его
    недостачей, и объяснить её было нечем (владелец, 3 ноя 2026).

    Поэтому по каждой строке такого заказа заводится списание вида «отмена»,
    ждущее решения владельца: «вернулась на полку» — запись в остаток не идёт;
    «не вернулась» — списание, с кого удержать — там же. До решения бутылка
    числится на полке, как и любое несогласованное списание.
    Возвращает id заведённых записей."""
    if not order.get("driver_arrived_at") or order.get("test"):
        return []
    driver = str(order.get("driver") or "").strip()
    if not driver:
        return []
    import stock_routes as _sr
    cat = _sr._catalog()
    district = _staff_mod.stock_office(driver, order.get("office_id") or "")
    now = datetime.now(timezone.utc)
    day = _bizday.biz_day()
    out = []
    for it in (order.get("items") or []):
        pid, q = _sr.sale_item(it, cat)
        q = _sr._num(q)
        if not pid or q <= 0:
            continue
        cid = f"cancel-{oid}-{pid}"
        if await db.writeoff_by_cid(cid):
            continue                                  # отмену уже заводили
        doc = {
            "at": now, "day": day, "item": pid, "thumb": "", "cid": cid,
            "name": cat.get(pid, {}).get("name", "") or str(it.get("name") or ""),
            "qty": q, "kind": "отмена",
            "note": f"заказ {oid} · отменил {who}",
            "district": district, "district_code": OFFICE_CODES.get(district, ""),
            "by": driver, "by_id": int(_staff_mod.DRIVER_IDS.get(driver) or 0),
            "src": "cancel", "order_id": oid,
            "arrived_at": order.get("driver_arrived_at") or "",
        }
        wid = await db.writeoff_add(doc)
        if not wid:
            continue
        out.append(wid)
        doc["_id"] = wid
        try:
            import writeoff_msg as wm
            from owner_routes import notify_owners
            sent = await notify_owners("stock.writeoff", wm.cancel_text(doc),
                                       parse_mode="HTML",
                                       reply_markup=wm.keyboard(wid, "отмена"))
            if sent:
                await db.writeoff_note_msg(wid, sent)
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[pos] отмена #{oid}: вопрос владельцу не ушёл: {e}")
    if out:
        try:
            import stock_routes as _sr2
            _sr2.base_drop()
        except Exception:                                    # noqa: BLE001
            pass
        log.info(f"[pos] отмена #{oid} после «На месте» ({driver}, {district}): "
                 f"{len(out)} записей ждут решения")
    return out


@require_operator
@needs_open
async def handle_delivered(request):
    oid = request.match_info["oid"]
    order = await _get_pos_order(oid)
    if not order:
        return web.json_response({"error": "not found"}, status=404, headers=CORS_HEADERS)
    if order.get("status") != "approved":
        return web.json_response({"error": "order is closed"}, status=409, headers=CORS_HEADERS)
    try:
        body = await request.json()
    except Exception:
        body = {}
    who = (body.get("as") or "").strip() or _op_name(request["op_user"])
    req = order.get("driver_req") or {}
    # Водитель уже отмечал доставку — закрываем его же просьбу, чтобы она не
    # висела в «требует внимания» после того, как вопрос решён.
    if req.get("kind") == "delivered" and req.get("status") == "open":
        await db.update_order(oid, driver_req={**req, "status": "applied",
                                               "decided_by": who,
                                               "decided_at": datetime.now(timezone.utc).isoformat()})
        await tell_driver(req.get("by", ""), f"✅ Оператор подтвердил доставку заказа #{oid}")
    await _close_delivered(oid, order, who, req.get("by", "") if req.get("kind") == "delivered" else "")
    return web.json_response({"ok": True}, headers=CORS_HEADERS)


@require_operator
@needs_open
async def handle_undeliver(request):
    """Вернуть закрытый заказ обратно в доставку — то же, что кнопка
    «🔄 Вернуть в доставку» в боте оператора (operator_bot: undone_*).

    Возвращаем и «доставлен» (нажали по ошибке — заказ уже попал в выручку), и
    «отменён»: отмену жмут и по звонку водителя, и промахом, а восстановить
    заказ было нечем — оставалось заводить его заново другим номером."""
    oid = request.match_info["oid"]
    order = await _get_pos_order(oid)
    if not order:
        return web.json_response({"error": "not found"}, status=404, headers=CORS_HEADERS)
    was = order.get("status")
    if was not in ("delivered", "cancelled"):
        return web.json_response({"error": "not_closed"}, status=409, headers=CORS_HEADERS)

    total = order.get("total", 0)
    cid = order.get("customer_id") or 0
    if was == "cancelled":
        # Отмена ничего не начисляла — откатывать нечего, только вернуть статус
        # и позвать водителя обратно.
        now = datetime.now(timezone.utc).isoformat()
        await db.update_order(oid, status="approved", cancelled_by="", cancelled_at="",
                              updated_at=now)
        order.update(status="approved")
        # Вопрос «вернулись ли бутылки» снимается вместе с отменой: заказ снова
        # едет. Уже решённые записи остаются — это решение владельца.
        try:
            dropped, left = await db.writeoff_cancel_drop(oid)
            if dropped or left:
                log.info(f"[pos] #{oid} вернули в доставку: списаний по отмене снято {dropped}"
                         + (f", решённых осталось {left}" if left else ""))
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[pos] #{oid}: списания по отмене не сняты: {e}")
        await notify_driver(order, "new")
        await _refresh_cards(order)
        await _customer_card(oid)
        try:
            from owner_routes import notify_owners_force
            await notify_owners_force(
                "orders.reverted",
                f"🔄 *Отменённый заказ вернули в доставку #{oid}*\n"
                f"Оператор: {_op_name(request['op_user'])}\n"
                f"💰 {total} AED · {order.get('customer_name','—')}",
                test=bool(order.get("test")))
        except Exception as e:
            log.error(f"[pos] uncancel notify failed for #{oid}: {e}")
        return web.json_response({"ok": True, "status": "approved"}, headers=CORS_HEADERS)
    # У ручного заказа customer_id = 0 и оба вызова ниже безвредно ничего не
    # делают, но заказ мог быть заведён и на реального клиента — тогда счётчики
    # и долг надо откатить ровно так же, как это делает бот.
    try:
        # Вычитаем только то, что прибавляли: у заказа, закрытого до этой
        # отметки, счётчики не трогаем — иначе минус без плюса.
        if await db.unclaim_order_flag(oid, "stats_counted"):
            await db._increment_user(cid, orders_done=-1,
                                     total_spent=-(0 if order.get("payment_method") == "free" else total))
    except Exception as e:
        log.error(f"[pos] undeliver counters failed for #{oid}: {e}")
    if order.get("payment_method") == "debt" and total and cid:
        try:
            if await db.unclaim_debt_delivery(oid):
                await db.add_debt(cid, -total, order_id=oid, note="delivery undone")
                import expense_routes as _exp
                await _exp.drop_debt_order(order)
        except Exception as e:
            log.error(f"[pos] debt rollback failed for #{oid}: {e}")

    # Снимаем у владельца уведомление «доставлен» — иначе оно противоречит факту.
    try:
        from api_server import tg_delete
        from owner_routes import OWNER_BOT_TOKEN
        for m in order.get("_delivered_notif_msgs", []) or []:
            await tg_delete(OWNER_BOT_TOKEN, m["chat_id"], m["message_id"])
    except Exception as e:
        log.error(f"[pos] delete delivered msgs failed for #{oid}: {e}")

    # Отметку о доставке снимаем вместе со статусом: иначе заказ, снова едущий
    # к клиенту, стоит у оператора в ленте строкой «доставлен» за сегодня, а в
    # приложении водителя показывает время доставки. Доставят — проставится
    # заново, одной дверью (_close_delivered).
    now = datetime.now(timezone.utc).isoformat()
    await db.update_order(oid, status="approved", _delivered_notif_msgs=[],
                          delivered_at="", delivered_by="", delivered_by_driver="",
                          updated_at=now)
    order.update(status="approved", _delivered_notif_msgs=[], delivered_at="",
                 delivered_by="", delivered_by_driver="")
    await _refresh_cards(order)

    try:
        from owner_routes import notify_owners_force
        op = _op_name(request["op_user"])
        await notify_owners_force(
            "orders.reverted",
            f"🔄 *Заказ возвращён в доставку #{oid}*\n"
            f"Был «доставлен» — оператор {op} вернул его в активные.\n"
            f"💰 {total} AED · {order.get('customer_name','—')}")
    except Exception as e:
        log.error(f"[pos] reverted notify failed for #{oid}: {e}")
    return web.json_response({"ok": True, "status": "approved"}, headers=CORS_HEADERS)


# ── лента: что требует внимания и что уже произошло ──────────────────────────
# Смена оператора — это не только очередь. Заказ может висеть непринятым, пока
# все смотрят в другую вкладку; водитель может отметить доставку и ждать
# подтверждения; клиент — задать вопрос. Всё это в одном месте, отсортированное
# по тому, насколько долго ждёт, чтобы ни один заказ не остался без внимания.

def _code_of(dist_id: str, districts: list) -> str:
    return next((d.get("code", "") for d in districts if d["id"] == dist_id), "")


def _mins_since(ts: str) -> int:
    try:
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return max(0, int((datetime.now(timezone.utc) - d).total_seconds() // 60))
    except Exception:
        return 0


def _late_by(o: dict) -> int:
    """На сколько минут просрочено обещанное время. 0 — не просрочено."""
    hhmm = (o.get("deliver_by") or "").strip()
    if not hhmm or ":" not in hhmm:
        return 0
    try:
        h, m = (int(x) for x in hhmm.split(":", 1))
    except ValueError:
        return 0
    now = datetime.now(DUBAI_TZ)
    due = now.replace(hour=h, minute=m, second=0, microsecond=0)
    # Смена переходит за полночь: обещанные 00:30 при текущих 23:50 — завтра.
    if (due - now).total_seconds() < -12 * 3600:
        due += timedelta(days=1)
    elif (due - now).total_seconds() > 12 * 3600:
        due -= timedelta(days=1)
    late = int((now - due).total_seconds() // 60)
    return late if late > 0 else 0


DRV_REQ_TITLE = {
    "delivered": "водитель привёз заказ",
    "cancel":    "водитель просит отменить",
    "edit":      "водитель просит правку",
    "note":      "сообщение от водителя",
    "reassign":  "водитель не может взять заказ",
    "chat":      "водитель ждёт ответа",
}


@require_operator
async def handle_feed(request):
    districts = await _fresh_districts()
    people = _people_for(request, districts)
    who = (request.query.get("as") or "").strip()
    scope = _scope(people, who, districts)
    if not scope:
        return web.json_response({"error": "unknown_operator", "people": people},
                                 status=400, headers=CORS_HEADERS)
    today = _biz_date(datetime.now(DUBAI_TZ))
    need, recent = [], []

    for o in (await db.get_all_orders(test=_tflag(request))).values():
        oid = o.get("order_id") or ""
        dist = o.get("office_id") or ""
        if dist not in scope and not (dist == "" and len(scope) == len(districts)):
            continue
        st = o.get("status", "")
        req = _req_of(o)
        base = {"order_id": oid, "total": o.get("total", 0),
                "address": o.get("address", ""), "driver": o.get("driver", ""),
                "district": _code_of(dist, districts)}

        # Непрочитанное сообщение водителя — такой же повод вмешаться, как и
        # просьба: он стоит на адресе и ждёт ответа.
        n_new = _chat_new(o, "operator")
        if n_new and st == "approved":
            last = (o.get("chat") or [])[-1]
            need.append({**base, "type": "chat", "kind": "chat",
                         "title": DRV_REQ_TITLE.get("chat", "водитель пишет"),
                         "sub": last.get("name", ""), "text": last.get("text", ""),
                         "at": last.get("at", ""), "mins": _mins_since(last.get("at", "")),
                         "unread": n_new, "weight": 0})
        if req and req.get("status") == "open":
            need.append({**base, "type": "driver_req", "kind": req.get("kind") or "edit",
                         "title": DRV_REQ_TITLE.get(req.get("kind") or "edit", "просьба водителя"),
                         "sub": req.get("by", ""), "text": req.get("text", ""),
                         "at": req.get("at", ""), "mins": _mins_since(req.get("at", "")),
                         "weight": 0})
        if st == "pending":
            mins = _mins_since(o.get("timestamp", ""))
            need.append({**base, "type": "pending", "kind": "pending",
                         "title": "заказ не принят", "sub": o.get("customer_name", ""),
                         "at": o.get("timestamp", ""), "mins": mins,
                         "weight": 1 if mins >= 5 else 3})
        elif st == "approved":
            # Назначили и молчит: либо не видит приложение, либо не заметил.
            # Дальше это превращается в опоздание, поэтому спрашиваем раньше.
            if o.get("driver") and not o.get("driver_ack_at"):
                mins = _mins_since(o.get("confirmed_at") or o.get("timestamp", ""))
                if mins >= 3:
                    need.append({**base, "type": "no_ack", "kind": "no_ack",
                                 "title": "водитель не отозвался",
                                 "sub": o.get("driver", ""),
                                 "at": o.get("confirmed_at") or o.get("timestamp", ""),
                                 "mins": mins, "weight": 2})
            late = _late_by(o)
            if late >= 5:
                need.append({**base, "type": "late", "kind": "late",
                             "title": "просрочено обещанное время",
                             "sub": f"обещали к {o.get('deliver_by','')}",
                             "at": o.get("confirmed_at") or o.get("timestamp", ""),
                             "mins": late, "weight": 2})

        # Недавнее — только за смену: лента про «что было сегодня», а не архив.
        for fld, kind, title in (("delivered_at", "delivered", "доставлен"),
                                 ("cancelled_at", "cancelled", "отменён"),
                                 ("declined_at", "declined", "отклонён"),
                                 ("confirmed_at", "accepted", "принят")):
            ts = o.get(fld)
            if not ts:
                continue
            try:
                d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
                if d.tzinfo is None:
                    d = d.replace(tzinfo=timezone.utc)
            except Exception:
                continue
            if _biz_date(d.astimezone(DUBAI_TZ)) != today:
                continue
            # «Принят» показываем только пока заказ едет: закрытый заказ
            # интереснее строкой о том, чем он закончился.
            if kind == "accepted" and st != "approved":
                continue
            recent.append({**base, "type": "event", "kind": kind, "title": title,
                           "sub": (o.get("delivered_by") or o.get("cancelled_by")
                                   or o.get("operator_name") or ""),
                           "at": d.isoformat(), "mins": _mins_since(d.isoformat())})

    # Водитель просит закрыть смену раньше (18 сен 2026) — решение оператора
    # района, как и просьба по заказу; пока ждёт — стоит первым.
    if not _tflag(request):
        try:
            for c in await close_req.open_for(today.isoformat(), set(scope)):
                need.append({"type": "close_req", "kind": "close_req", "order_id": "",
                             "title": f"{c['driver']} просит закрыть смену",
                             "sub": " ".join(x for x in (c["code"], c["district_name"]) if x),
                             "text": c["reason_t"], "key": c["driver"],
                             "at": c["at"], "mins": c["mins"], "total": 0, "address": "",
                             "driver": c["driver"], "district": c["code"], "weight": 0})
        except Exception as e:
            log.error(f"[pos] лента: просьбы закрыть смену не собрались: {e}")

    # Геопозиция водителей своих районов — включил / выключил (владелец, 19 сен
    # 2026: «операторы тоже получали такие сообщения, но не в чат телеграма, а
    # внутрь миниаппа, в уведомления»). Только это: стоянка — не событие.
    geo = []
    if not _tflag(request):
        try:
            since = _bizday.day_start(today.isoformat()).astimezone(timezone.utc).isoformat()
            for n in await db.geo_events_since(since):
                m = n.get("meta") or {}
                if not m.get("driver") or (m.get("district") or "") not in scope:
                    continue
                on = bool(m.get("on"))
                geo.append({"type": "geo", "kind": "geo_on" if on else "geo_off", "on": on,
                            "driver": m["driver"], "district": _code_of(m.get("district") or "", districts),
                            "title": f"{m['driver']} " + ("включил геопозицию" if on
                                     else "выключил геопозицию" if m.get("self", True)
                                     else "— геопозиция выключена"),
                            "at": n.get("created_at") or "", "mins": _mins_since(n.get("created_at") or "")})
        except Exception as e:
            log.error(f"[pos] лента: геопозиция не собралась: {e}")

    # Поддержка: вопрос без ответа — та же незакрытая задача, что и заказ.
    try:
        for t in await _support_rows():
            if not t.get("wait"):
                continue
            need.append({"type": "support", "kind": "support", "order_id": t.get("order_id", ""),
                         "title": "вопрос в поддержку без ответа",
                         "sub": (t.get("client") or {}).get("name", ""),
                         "text": t.get("last_text", ""), "key": t.get("key", ""),
                         "at": t.get("last_ts", ""), "mins": _mins_since(t.get("last_ts", "")),
                         "total": 0, "address": "", "driver": "", "district": "",
                         "weight": 1})
    except Exception as e:
        log.error(f"[pos] лента: поддержка не собралась: {e}")

    need.sort(key=lambda x: (x["weight"], -x["mins"]))
    recent.sort(key=lambda x: x["at"], reverse=True)
    return web.json_response({
        "need": need[:60],
        "recent": recent[:40],
        "geo": geo[:40],
        "count": sum(1 for x in need if x["weight"] <= 2),
    }, headers=CORS_HEADERS)


# ── перемещение между районами: заявка от оператора (18 сен 2026) ──────────────
# Та же заявка, что собирает STAR, и те же водители её видят; оператор собирает
# её в свой район. Логика — в move_routes (board / create_by_operator / live_for /
# cancel_by_operator), здесь только кто за планшетом и какие у него районы.
async def _op_scope(request, who: str) -> tuple:
    districts = await _fresh_districts()
    people = _people_for(request, districts)
    scope = _scope(people, who, districts)
    order = [d["id"] for d in districts if d["id"] in scope]
    return scope, order


def _mv_json(obj, status=200):
    return web.json_response(obj, status=status, headers=CORS_HEADERS,
                             dumps=lambda o: json.dumps(o, default=str, ensure_ascii=False))


# ── заявка магазину: только правка ──────────────────────────────────────────
# Владелец, 21 сен 2026: «могут ли операторы увидеть эту заявку и
# отредактировать её, а старший утром откроет STAR и увидит уже
# отредактированную. Им нужен только этот функционал — сугубо редактирование,
# без контроля статуса и без загрузки ответа магазина».
#
# Ходим в те же обработчики склада, что и STAR, сняв с них охрану владельца:
# правило правки одно на оба приложения, и расходиться им нельзя. Правка
# ложится в ту же клетку «день × позиция × район», поэтому у старшего она
# появляется сама, как только он откроет экран.
#
# С 12 дек 2026 это полный инструмент (владелец: «мне надо чтобы у них в руках
# теперь был полноценный инструмент … добавлять/отбавлять товар, редактировать
# их количество, иметь возможность предложить не везти на определенные
# районы»): клетка правится у любой позиции каталога, район снимается с заявки
# и возвращается — тем же решением, что «Не везём сюда» в STAR. Правится только
# заявка, по которой закупают сегодня (_op_order_gate): вчерашняя отработана.
#
# Тем же днём (владелец, 12 дек 2026: «один район закрыл кто-то … открывай
# тогда заявку хотя бы частично на теком, чтобы оператор с текома уже мог
# редактировать свою часть … чтобы не ждать, пока последний район закроет
# смену … чтобы каждый оператор мог свой район отдельно редактировать, когда
# его закроют. То есть, чтобы каждый отвечал за свой район»): заявка открывается
# по районам — район закрыл смену, и его часть уже правят, не дожидаясь
# остальных (stock_routes.order_asm); общая заявка собирается, как и раньше,
# когда закрылся последний. И правит район тот, чей он: районный оператор —
# свои районы, старший оператор — любой, по тому же правилу, по которому
# закрывают смену района (_scope). Чужой район виден, но не правится.
def _без_охраны(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def _op_by(request) -> str:
    """Кто из операторов правит заявку: имя из запроса (as), как у недовоза и
    перемещений. Обработчик склада по этой отметке на запросе подписывает
    правку оператором и оставляет след у заявки дня — старший видит в STAR
    «Отредактирована оператором», а чек-лист знает, что её не трогали
    (владелец, 10 дек 2026). Старая страница имени не шлёт — тогда «оператор»."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    return str((body or {}).get("as") or "").strip()[:60] or "оператор"


async def _op_order_gate(request, район: bool = True):
    """Правка заявки из операторской — только той заявки, которую сейчас правят,
    и только в своём районе, чья часть уже открыта.

    → (тело запроса, None) или (None, отказ). Отказы: тест-режим (заявка
    боевая, как нормы); заявка, по которой закупали вчера, или день не тот,
    что у заявки, которую сейчас правят, — 409 order_closed: страница
    перечитывает заявку и показывает, что править нечего. Так вчерашняя заявка
    не правится ни с оставшейся открытой страницы, ни до закрытия смены
    (11 дек 2026 в неё ушло 38 правок операторов — см. stock_routes.order_now).

    Район (поле district тела): не свой — 403 not_yours; свой, но его смена
    ещё идёт (заявка собирается по районам, и его часть не открыта) — 409
    shift_open. район=False — действие без района (сброс правок): идёт по своим
    открытым районам; своих нет — 403 not_yours, ни один ещё не закрылся — 409
    shift_open. Свои — по имени за планшетом (as), как при закрытии смены:
    районный оператор — свои районы, старший — все. Неизвестный район отдаём
    обработчику: он скажет 400, как и раньше. На запросе остаётся op_districts
    — свои районы с открытой частью: сброс правок идёт только по ним."""
    import stock_routes
    if _tflag(request):
        return None, _mv_json({"error": "test_mode"}, 403)
    try:
        body = await request.json()
    except Exception:
        body = None
    if not isinstance(body, dict):
        return None, _mv_json({"error": "invalid_json"}, 400)
    now = await stock_routes.order_now()
    if not now["live"] or str(body.get("day") or "").strip() != now["day"]:
        return None, _mv_json({"error": "order_closed"}, 409)
    try:
        свои, _ = await _op_scope(request, str(body.get("as") or "").strip())
    except Exception as e:                               # noqa: BLE001
        log.warning(f"[pos] районы оператора для заявки не прочитаны: {e}")
        свои = set()
    открыты = set(now["ready"])
    request["op_districts"] = set(свои) & открыты
    d = str(body.get("district") or "").strip()
    if район and d in stock_routes.OFFICE_IDS:
        if d not in свои:
            return None, _mv_json({"error": "not_yours"}, 403)
        if d not in открыты:
            return None, _mv_json({"error": "shift_open"}, 409)
    elif not район and not request["op_districts"]:
        # Действие без района (сброс правок) — по своим открытым районам: их
        # нет вовсе — не твоё; есть, но смены ещё идут — рано.
        return None, _mv_json({"error": "not_yours"}, 403) if not свои \
            else _mv_json({"error": "shift_open"}, 409)
    return body, None


@require_operator
async def handle_op_order(request):
    """GET ?as= — заявка магазину, которую сейчас правят: та же, что у старшего.

    Собирается по районам — она: закрытые районы с числами, остальные ждут
    (district.wait). Иначе последняя собранная, пока день закупки по ней не
    прошёл. Ни той, ни другой — wait: вчерашняя отработана, а в новой ещё ни
    один район не закрылся.
    can_edit — можно ли править с этой панели вообще (в тест-режиме только
    смотреть), mine — районы выбранного за планшетом человека, can — районы,
    которые он может править сейчас: свои, чья часть заявки открыта; у каждого
    района operator — кто за него отвечает."""
    import stock_routes
    who = (request.query.get("as") or "").strip()
    try:
        _, mine = await _op_scope(request, who)
    except Exception:                                    # noqa: BLE001
        mine = []
    now = await stock_routes.order_now()
    if not now["live"]:
        # Пустые списки — для страницы, оставшейся в телефоне с прежним кодом:
        # она покажет пустую заявку, а не упадёт.
        return _mv_json({"wait": True, "can_edit": False, "mine": mine, "can": [], "day": "", "buy_day": "",
                         "rows": [], "all_rows": [], "districts": [], "off": [],
                         "total_qty": 0, "edited_count": 0})
    data = await stock_routes.order_rows(now["day"])
    # Критические остатки — красным, как у старшего.
    try:
        import copy, stock_alerts
        data = await stock_alerts.mark_order(copy.deepcopy(data))
    except Exception as e:                               # noqa: BLE001
        log.warning(f"[pos] критические остатки в заявке не помечены: {e}")
    можно = [] if _tflag(request) else [o for o in mine if o in set(now["ready"])]
    # Чей район: у чужого района окно называет оператора, который за него отвечает.
    try:
        чьи = {d["id"]: str(d.get("operator") or "") for d in await _fresh_districts()}
    except Exception as e:                               # noqa: BLE001
        log.warning(f"[pos] операторы районов для заявки не прочитаны: {e}")
        чьи = {}
    районы = [{**x, "operator": чьи.get(x.get("id"), "")} for x in data.get("districts") or []]
    return _mv_json({**data, "districts": районы, "wait": False, "can_edit": not _tflag(request),
                     "mine": mine, "can": можно})


@require_operator
async def handle_op_order_edit(request):
    """POST {day, id, district, qty, as} — поправить одну клетку заявки. Клетка
    любой позиции каталога: так же добавляют то, чего расчёт не просил."""
    import stock_routes
    _, отказ = await _op_order_gate(request)
    if отказ is not None:
        return отказ
    request["by_operator"] = await _op_by(request)
    return await _без_охраны(stock_routes.handle_order_edit)(request)


@require_operator
async def handle_op_order_reset(request):
    """POST {day, id, as} — вернуть расчёт по позиции (или по всей заявке) в
    своих районах: правки чужих районов остаются."""
    import stock_routes
    _, отказ = await _op_order_gate(request, район=False)
    if отказ is not None:
        return отказ
    request["by_operator"] = await _op_by(request)
    return await _без_охраны(stock_routes.handle_order_reset)(request)


@require_operator
async def handle_op_order_district(request):
    """POST {day, district, off, as} — снять район с заявки или вернуть.

    Владелец, 12 дек 2026: «иметь возможность предложить не везти на
    определенные районы … нажал оператор, что везти на тиком не надо, тогда в
    стар заявка редактируется уже с этим условием, хотя старший может и
    вернуть любой район обратно». Решение то же, что «Не везём сюда» в STAR,
    и лежит там же — у старшего район стоит выключенным с подписью, что
    выключил оператор. Снять можно и последний район — тогда заявки магазину
    нет (владелец, 16 дек 2026: «сделай так чтобы операторы могли ве районы
    отключить в заявке»; до того 409 last_district)."""
    import stock_routes
    _, отказ = await _op_order_gate(request)
    if отказ is not None:
        return отказ
    request["by_operator"] = await _op_by(request)
    return await _без_охраны(stock_routes.handle_order_district)(request)


@require_operator
async def handle_op_order_agree(request):
    """POST {day, district, on, as} — согласовать часть заявки своего района
    или снять согласование.

    Владелец, 12 дек 2026: в STAR на каждом районе должно стоять, «согласовали
    ли они эту заявку или редактировали — согласовали значит оставили ровно в
    том виде как она была сформирована ботом … если еще не редактировали или
    не согласовывали тоже должно показывать». Правку видно по числам, а
    «посмотрел и оставил как есть» — только по слову оператора: это оно.
    on — само состояние («да» или «нет»), а не «переключи»: два планшета не
    съедают нажатия друг друга. Проверка — та же, что у правки клетки (свой
    район, его смена закрыта, заявка этих суток, не тест-режим); часть с
    правкой оператора согласовать нельзя — 409 edited, снятый район — 409
    district_off (stock_routes.order_agree)."""
    import stock_routes
    body, отказ = await _op_order_gate(request)
    if отказ is not None:
        return отказ
    on = body.get("on")
    if not isinstance(on, bool):
        return _mv_json({"error": "bad_request"}, 400)
    res, code = await stock_routes.order_agree(
        str(body.get("day") or "").strip(), str(body.get("district") or "").strip(),
        on, await _op_by(request))
    return _mv_json(res, code)


# ── недовоз от оператора ─────────────────────────────────────────────────────
# Владелец, 21 сен 2026: «операторы тоже забирают — добавь им возможность
# отправлять репорт о том, что чего-то нет; конечное решение принимаю я через
# AMBAR STAR». Оператор видит открытые задачи всех районов и пишет, чего
# сколько не дали. Задачу это не трогает — решает старший.
@require_operator
async def handle_op_supply_open(request):
    import supply_routes
    return web.json_response({"tasks": await supply_routes.open_tasks_all()},
                             headers=CORS_HEADERS,
                             dumps=lambda o: json.dumps(o, default=str))


@require_operator
async def handle_op_supply_short(request):
    """POST {district, lines:[{id, qty}], note, as} — отчёт о недовозе."""
    import supply_routes
    try:
        body = await request.json()
    except Exception:
        body = {}
    who = str(body.get("as") or "").strip()[:60] or "оператор"
    res = await supply_routes.short_report(request.match_info.get("sid") or "",
                                           str(body.get("district") or "").strip(),
                                           who, "operator", body.get("lines") or [],
                                           str(body.get("note") or ""))
    return web.json_response(res, headers=CORS_HEADERS,
                             dumps=lambda o: json.dumps(o, default=str))


# ── доп. заявки: смотреть и править ──────────────────────────────────────────
# Владелец, 30 сен 2026, сначала: операторам «и править, и в целом иметь доступ
# ко всем доп. заявкам». Тем же днём уточнил: «чтобы операторы только
# редактировали, но отправлять водителям они не могут доп. заявку — и тем
# более заявку». Поэтому у оператора: список, заявка целиком, состав по
# районам и цены. Собрать новую (она сразу уходит водителям), отправить
# черновик и отменить — только старший в STAR; ручек на это у оператора НЕТ
# вовсе, а не просто спрятаны кнопки.
#
# Основной заявки это не касается: каждая ручка сперва проверяет, что поставка
# — именно на другую базу, и с основной отвечает отказом.
async def _extra_only(request):
    """Поставка из адреса — доп. заявка? (поставка | None, ответ-отказ | None)."""
    import supply_routes
    sup = await db.supply_get(request.match_info.get("sid") or "")
    if not sup:
        return None, web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    # Свободная заявка Барракуде — не доп. база: цен у неё нет, состав — как
    # у основной, оператору она не отдаётся.
    if (sup.get("kind") or "main") != "extra" or sup.get("free_order"):
        return None, web.json_response({"error": "not_extra"}, status=403, headers=CORS_HEADERS)
    return sup, None


@require_operator
async def handle_extra_list(request):
    """GET — доп. заявки: черновики, открытые и недавние закрытые."""
    import supply_routes
    rows = [r for r in await db.supply_list(limit=80)
            if (r.get("kind") or "main") == "extra" and not r.get("free_order")]
    return _mv_json({"supplies": [supply_routes._sup_brief(r) for r in rows[:40]],
                     "districts": [{"id": d["id"], "code": d.get("code", ""), "name": d.get("name", "")}
                                   for d in await _fresh_districts()]})


@require_operator
async def handle_extra_one(request):
    import supply_routes
    sup, no = await _extra_only(request)
    if no:
        return no
    return _mv_json(await supply_routes._supply_view(sup))


def _extra_do(name: str):
    """Ручка оператора поверх обработчика старшего — только для доп. заявок."""
    @require_operator
    async def h(request):
        import supply_routes
        _, no = await _extra_only(request)
        if no:
            return no
        return await _без_охраны(getattr(supply_routes, name))(request)
    h.__name__ = "handle_extra_" + name
    return h


handle_extra_lines = _extra_do("handle_own_lines")        # состав района
handle_extra_buy = _extra_do("handle_buy")                # цена позиции


# ── день по районам и водителям: только смотреть ────────────────────────────
# Владелец, 30 сен 2026: «операторы заполняют заказы, но не видят, сколько
# сегодня на районах было заказов и сколько это в деньгах… и сколько какой
# водитель наработал». Считаем тем же правилом, что смена: день заказа — смена,
# где его приняли (bizday.order_day), доставленное — выручка. Заказ «без
# оплаты» в штуках есть, в деньгах нет — как везде.
def _day_money(o: dict) -> float:
    if o.get("payment_method") == "free":
        return 0.0
    try:
        return float(o.get("total") or 0)
    except (TypeError, ValueError):
        return 0.0


@require_operator
async def handle_day_board(request):
    """GET ?as=&day=today|yesterday — смена по районам и по водителям: штуки и
    деньги. Вчера — потому что смена кончается под утро, и вопрос «сколько
    вышло» задают уже после неё, когда сегодняшний день ещё пуст."""
    who = (request.query.get("as") or "").strip()
    districts = await _fresh_districts()
    try:
        _, mine = await _op_scope(request, who)
    except Exception:                                    # noqa: BLE001
        mine = []
    today = _biz_date(datetime.now(DUBAI_TZ))
    вчера = (request.query.get("day") or "") == "yesterday"
    day = today - timedelta(days=1) if вчера else today
    orders = list((await db.orders_from(_bizday.since_utc(day.isoformat()))).values())
    пусто = lambda: {"done": 0, "aed": 0.0, "work": 0, "work_aed": 0.0, "new": 0, "cancelled": 0}
    по_району = {d["id"]: пусто() for d in districts}
    по_водителю: dict = {}
    for o in orders:
        oid = o.get("office_id") or ""
        if oid not in по_району:
            continue
        lane, st = _lane(o), o.get("status")
        # Незакрытые — любого возраста: висящий со вчера заказ всё ещё в работе.
        # На вчерашнем дне их нет: «в работе» бывает только сейчас.
        if (lane == "done" and _biz_date_of(o) != day) or (вчера and lane != "done"):
            continue
        r = по_району[oid]
        имя = (o.get("driver") or "").strip()
        v = по_водителю.setdefault((oid, имя), пусто()) if имя else None
        if st == "delivered":
            for x in (r, v):
                if x is not None:
                    x["done"] += 1; x["aed"] += _day_money(o)
        elif lane == "work":
            for x in (r, v):
                if x is not None:
                    x["work"] += 1; x["work_aed"] += _day_money(o)
        elif lane == "new":
            r["new"] += 1
        elif st in ("cancelled", "declined"):
            r["cancelled"] += 1
    fix = lambda x: {**x, "aed": round(x["aed"]), "work_aed": round(x["work_aed"])}
    rows = []
    for d in districts:
        drv = [{"name": n, **fix(x)} for (oid, n), x in по_водителю.items() if oid == d["id"]]
        # Кто стоит на районе, но сегодня ещё ничего не возил, — тоже строка:
        # ноль — это ответ, а отсутствие имени читается как «забыли».
        for n in d.get("drivers") or []:
            if not any(x["name"] == n for x in drv):
                drv.append({"name": n, **fix(пусто())})
        drv.sort(key=lambda x: (-x["aed"], -x["done"], x["name"]))
        rows.append({"id": d["id"], "code": d.get("code", ""), "name": d.get("name", ""),
                     "operator": d.get("operator", ""), **fix(по_району[d["id"]]), "drivers": drv})
    # Сверка смены (shift_recon): под водителем — наличных на руках против
    # приложения, правки товара, ответы оператора.
    try:
        import shift_recon
        rviews = await shift_recon.day_views(day.isoformat(), orders)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[pos] сверка в итогах: {e}")
        rviews = {}
    for r in rows:
        for v in r["drivers"]:
            rv = rviews.get(v["name"])
            if rv and (rv.get("district") or r["id"]) == r["id"]:
                v["recon"] = rv
        r["recon_alert"] = any((v.get("recon") or {}).get("alert") for v in r["drivers"])
    rows.sort(key=lambda r: r["code"])
    итог = пусто()
    for r in rows:
        for k in итог:
            итог[k] += r[k]
    return _mv_json({"day": day.isoformat(), "today": not вчера,
                     "at": datetime.now(timezone.utc).isoformat(),
                     "mine": mine, "total": итог, "districts": rows})


# ── сверка смены: ответы оператора ──────────────────────────────────────────
# Владелец, 9 окт 2026: правки бутылок водителем «не сразу одобряются, а лишь
# высвечиваются у оператора на сверку»; подтверждённый факт наличных уходит
# старшему в «Сбор выручки» и в книгу дня (shift_recon.py).
async def _recon_ctx(request):
    """Общее для ручек сверки: тело, водитель в зоне оператора, день, заказы,
    «по приложению» сейчас. (ctx, None) или (None, ответ-отказ)."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    districts = await _fresh_districts()
    people = _people_for(request, districts)
    who = str(body.get("as") or "").strip()
    scope = _scope(people, who, districts)
    name = str(body.get("driver") or "").strip()
    today = _biz_date(datetime.now(DUBAI_TZ))
    day = str(body.get("day") or "").strip() or today.isoformat()
    try:
        dd = datetime.strptime(day, "%Y-%m-%d").date()
    except ValueError:
        return None, web.json_response({"error": "bad_day"}, status=400, headers=CORS_HEADERS)
    # Сверяют смену под утро, а разбираются иногда днём, уже следующими
    # сутками; дальше трёх дней — не трогать.
    if dd > today or (today - dd).days > 3:
        return None, web.json_response({"error": "bad_day"}, status=400, headers=CORS_HEADERS)
    doc = await db.recon_get(day, name)
    if not doc:
        return None, web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    oid = doc.get("district") or _staff_mod.base_district(name) or ""
    if oid not in scope:
        return None, web.json_response({"error": "not_yours"}, status=403, headers=CORS_HEADERS)
    import shift_recon
    orders = list((await db.orders_from(_bizday.since_utc(day))).values())
    dday = await db.get_driver_day(day, name) or {}
    return {"body": body, "who": who, "name": name, "day": day, "oid": oid, "doc": doc,
            "orders": orders, "cash_now": shift_recon.cash_app(orders, dday, name, day),
            "op_name": _op_name(request["op_user"]), "uid": request["op_id"],
            "districts": districts}, None


async def _recon_cash_now(ctx: dict) -> int:
    import shift_recon
    orders = list((await db.orders_from(_bizday.since_utc(ctx["day"]))).values())
    return shift_recon.cash_app(orders, await db.get_driver_day(ctx["day"], ctx["name"]) or {},
                                ctx["name"], ctx["day"])


async def _recon_order(ctx: dict, pid: str, qty: int, pcs: int) -> str:
    """Заказ по принятой правке «+N»: та же смена, тот же водитель, наличные,
    сразу доставлен и помечен backfilled — как заказ задним числом."""
    items, err = _build_items([{"id": pid, "qty": qty, **({"pcs": pcs} if pcs else {})}])
    if err:
        raise ValueError(err)
    total = await _pos_total(items)
    oid = ctx["oid"]
    dist = next((d for d in ctx["districts"] if d["id"] == oid), None) or {
        "id": oid, "name": OFFICE_NAMES.get(oid, oid), "operator": ""}
    now = datetime.now(timezone.utc).isoformat()
    order = {
        "order_id": _new_oid(), "customer_id": 0, "customer_name": "—", "username": "—",
        "phone": "", "address": "", "location": {}, "gmap_link": "", "is_gps": False,
        "items": items, "item_lines": _item_lines(items), "tip": 0, "total": total, "lang": "ru",
        "office_id": oid, "office_name": OFFICE_NAMES.get(oid, oid),
        "comment": "по сверке смены", "payment_method": "cash",
        "district_id": oid, "district": dist.get("name") or "", "dispatch_operator": dist.get("operator") or "",
        "driver": ctx["name"], "status": "delivered",
        "stock_office": _staff_mod.stock_office(ctx["name"], oid),
        "confirmed_at": now, "day": ctx["day"], "operator_id": ctx["uid"], "source": "manual",
        "created_by": ctx["uid"], "created_by_name": ctx["op_name"], "timestamp": now,
        "delivered_at": now, "delivered_by": ctx["op_name"],
        "backfilled": True, "backfill_day": ctx["day"], "backfill_at": now, "recon": True,
    }
    await db.save_order(order["order_id"], order)
    try:
        from owner_routes import notify_owners_force
        await notify_owners_force(
            "orders.backfilled",
            f"📅 *Заказ по сверке смены*\n"
            f"За {ctx['day'][8:10]}.{ctx['day'][5:7]} · #{order['order_id']}\n"
            f"Внёс: {ctx['op_name']} · район {dist.get('name') or oid} · водитель {ctx['name']}\n"
            f"💰 *{total} AED* — уже числится доставленным\n"
            f"🛒 " + ", ".join(f"{i.get('name', '')} ×{i.get('qty', 1)}" for i in items))
    except Exception as e:                                   # noqa: BLE001
        log.error(f"[pos] recon order notify failed: {e}")
    log.info(f"[pos] заказ по сверке #{order['order_id']} за {ctx['day']} "
             f"({ctx['op_name']}, {total} AED, {ctx['name']})")
    return order["order_id"]


@require_operator
@no_test_mode
async def handle_recon_fact(request):
    """POST {as, driver, day?, ok} — «Так и есть»: наличных у водителя столько,
    сколько он насчитал; разница с приложением — факт за ним. ok:false —
    снять. Недостача уходит на решение старшему (fines_auto cash_short)."""
    ctx, err = await _recon_ctx(request)
    if err:
        return err
    import shift_recon
    if ctx["body"].get("ok") is False:
        doc = await shift_recon.op_fact_undo(ctx["day"], ctx["name"])
        log.info(f"[pos] сверка {ctx['name']} {ctx['day']}: подтверждение наличных снято ({ctx['who']})")
    else:
        doc = await shift_recon.op_fact(ctx["day"], ctx["name"], ctx["who"], ctx["cash_now"])
        if not doc:
            return web.json_response({"error": "no_cash"}, status=409, headers=CORS_HEADERS)
        gap = int(doc.get("op_gap") or 0)
        f = shift_recon._fmt
        await tell_driver(ctx["name"], f"✅ Оператор подтвердил наличные: <b>{f(doc['op_fact'])} AED</b>"
                          + (f" · по приложению {f(doc.get('op_cash_app'))}, разница "
                             f"<b>{'+' if gap > 0 else '−'}{f(abs(gap))}</b>" if gap else ""))
        if gap < 0:
            try:
                import fines_auto
                await fines_auto.propose(
                    "cash_short", ctx["name"], ctx["oid"], ctx["day"],
                    note=f"сверка {ctx['day'][8:10]}.{ctx['day'][5:7]}: на руках {f(doc['op_fact'])}, "
                         f"по приложению {f(doc.get('op_cash_app'))}",
                    key="recon", amount=-gap)
            except Exception as e:                           # noqa: BLE001
                log.warning(f"[pos] недостача по сверке в штрафы не ушла: {e}")
    return web.json_response({"ok": True, "recon": shift_recon.view(doc, ctx["cash_now"])},
                             headers=CORS_HEADERS)


@require_operator
@no_test_mode
async def handle_recon_fix(request):
    """POST {as, driver, day?, pid, delta, pcs?, ok} — ответ на правку товара.
    Принятая «+N» — заказ той же смены этим водителем; «−N» оператор правит в
    заказе руками и отвечает «Готово» (ok:true). Отклонил — ok:false."""
    ctx, err = await _recon_ctx(request)
    if err:
        return err
    import shift_recon
    b = ctx["body"]
    pid = str(b.get("pid") or "")
    try:
        delta, pcs = int(float(b.get("delta") or 0)), int(float(b.get("pcs") or 0))
    except (TypeError, ValueError):
        return web.json_response({"error": "bad_fix"}, status=400, headers=CORS_HEADERS)
    ok = bool(b.get("ok"))
    fix = next((x for x in ctx["doc"].get("fixes") or []
                if x.get("pid") == pid and int(x.get("delta") or 0) == delta
                and int(x.get("pcs") or 0) == pcs), None)
    if not fix:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    if fix.get("ok") is not None:
        return web.json_response({"error": "answered"}, status=409, headers=CORS_HEADERS)
    order_id = ""
    if ok and delta > 0:
        try:
            order_id = await _recon_order(ctx, pid, delta, pcs)
        except ValueError as e:
            return web.json_response({"error": str(e)}, status=400, headers=CORS_HEADERS)
    doc = await shift_recon.op_fix(ctx["day"], ctx["name"], pid, delta, pcs, ok, ctx["who"], order_id)
    what = f"{'+' if delta > 0 else '−'}{abs(delta)} {fix.get('name') or pid}" + (f" ×{pcs}" if pcs else "")
    await tell_driver(ctx["name"], (f"✅ Оператор принял правку: {what}" + (f" — заказ #{order_id}" if order_id else ""))
                      if ok else f"❌ Оператор отклонил правку: {what}")
    log.info(f"[pos] сверка {ctx['name']} {ctx['day']}: правка {what} — {'принята' if ok else 'отклонена'} ({ctx['who']})")
    return web.json_response({"ok": True, "order_id": order_id,
                              "recon": shift_recon.view(doc, await _recon_cash_now(ctx))},
                             headers=CORS_HEADERS)


# ── остатки по районам: только смотреть ─────────────────────────────────────
# Владелец, 30 сен 2026: «чтобы операторы смогли смотреть остатки склада в
# конкретный текущий момент, не редактировать, а просто видеть склад каждого
# района по категориям, количеству… так же, как у нас в AMBAR STAR остатки по
# районам». Тот же расчёт, что у карточки «Склад» (stock_value.build), но без
# денег: закупка и стоимость полки — не операторские числа. Районы видны все:
# оператор отвечает на «есть ли это в соседнем районе» чаще, чем на «сколько у
# меня».
@require_operator
async def handle_stock_board(request):
    """GET ?as= — остаток каждой позиции по районам, в учётных единицах."""
    import stock_value
    who = (request.query.get("as") or "").strip()
    try:
        _, mine = await _op_scope(request, who)
    except Exception:                                    # noqa: BLE001
        mine = []
    v = await stock_value.build("")
    return _mv_json({
        "day": v.get("day"), "at": datetime.now(timezone.utc).isoformat(),
        "districts": v.get("districts") or [],
        "mine": mine,
        "by_district": {o: {"bottles": (c or {}).get("bottles", 0)}
                        for o, c in (v.get("by_district") or {}).items()},
        "total": (v.get("totals") or {}).get("bottles", 0),
        "items_with_stock": v.get("items_with_stock", 0),
        "critical": v.get("critical") or {},
        "items": [{"id": r["id"], "no": r["no"], "name": r["name"], "cat": r["cat"],
                   "unit": r["unit"], "have": r["have"], "bottles": r["bottles"],
                   "known": r["known"]}
                  for r in v.get("items") or []],
    })


# ── нормы по районам: смотреть и править ────────────────────────────────────
# Владелец, 11 дек 2026: «добавь в операторский миниапп нормы, чтобы они могли
# их видеть на каждом районе, и могли их редактировать». Нормы те же, что на
# экране «Нормы» в STAR и от которых считается заявка: запись идёт тем же
# путём (stock_routes.norm_set) и ложится в ту же историю норм — с именем
# оператора и отметкой how="op". Денег нет, как в «Остатках»: ни цен, ни
# стоимости полки. Районы видны и правятся все — так же, как клетки заявки
# магазину; «вернуть расчёт» остаётся у старшего. Из тест-режима нормы не
# меняются: они боевые.
@require_operator
async def handle_op_norms(request):
    """GET ?as= — норма каждой позиции по районам и что сейчас на полке."""
    import stock_routes
    who = (request.query.get("as") or "").strip()
    try:
        _, mine = await _op_scope(request, who)
    except Exception:                                    # noqa: BLE001
        mine = []
    v = await stock_routes.norms_board()
    return _mv_json({**v, "at": datetime.now(timezone.utc).isoformat(),
                     "mine": mine, "can_edit": not _tflag(request)})


@require_operator
async def handle_op_norm_set(request):
    """POST {as, district, product_id, norm, was} — норма одной клетки."""
    import stock_routes
    if _tflag(request):
        return _mv_json({"error": "test_mode"}, 403)
    try:
        body = await request.json()
    except Exception:
        return _mv_json({"error": "invalid_json"}, 400)
    if not isinstance(body, dict):
        return _mv_json({"error": "invalid_json"}, 400)
    # Имя — из списка тех, кого можно выбрать за планшетом: оно встаёт в
    # историю норм, и выдуманному там не место.
    who = str(body.get("as") or "").strip()
    scope, _ = await _op_scope(request, who)
    if not scope:
        return _mv_json({"error": "not_yours"}, 403)
    res = await stock_routes.norm_set(
        str(body.get("district") or ""), str(body.get("product_id") or ""),
        body.get("norm"), body.get("was"), who[:60], request["op_id"], how="op")
    if not res:
        return _mv_json({"error": "bad_args"}, 400)
    log.info(f"[pos] норма {res['district']} {res['product_id']} = {res['norm']} ({who})")
    return _mv_json(res)


@require_operator
async def handle_move_board(request):
    """GET ?as= — что где лежит: остатки и коды по районам."""
    import move_routes
    who = (request.query.get("as") or "").strip()
    scope, order = await _op_scope(request, who)
    if not scope:
        return _mv_json({"error": "not_yours"}, 403)
    res = await move_routes.board(scope)
    res["mine"] = order
    return _mv_json(res)


@require_operator
async def handle_move_create(request):
    """POST {as, to, lines:[{from, id, qty}], note} — заявка в свой район."""
    import move_routes
    if _tflag(request):
        return _mv_json({"error": "test_mode"}, 403)
    try:
        body = await request.json()
    except Exception:
        body = {}
    who = str(body.get("as") or "").strip()
    scope, _ = await _op_scope(request, who)
    if not scope:
        return _mv_json({"error": "not_yours"}, 403)
    r = await move_routes.create_by_operator(who, str(body.get("to") or "").strip(),
                                             body.get("lines") or [], str(body.get("note") or ""), scope)
    return _mv_json(r, 200 if r.get("ok") else (403 if r.get("error") == "not_yours" else 400))


@require_operator
async def handle_move_live(request):
    """GET ?as= — перемещения к районам оператора и от них: кто взял, сколько довёз."""
    import move_routes
    who = (request.query.get("as") or "").strip()
    scope, _ = await _op_scope(request, who)
    if not scope:
        return _mv_json({"error": "not_yours"}, 403)
    return _mv_json(await move_routes.live_for(scope))


@require_operator
async def handle_move_cancel(request):
    """POST {as, move_id, district} — снять неначатую задачу своего района."""
    import move_routes
    if _tflag(request):
        return _mv_json({"error": "test_mode"}, 403)
    try:
        body = await request.json()
    except Exception:
        body = {}
    who = str(body.get("as") or "").strip()
    scope, _ = await _op_scope(request, who)
    if not scope:
        return _mv_json({"error": "not_yours"}, 403)
    r = await move_routes.cancel_by_operator(str(body.get("move_id") or ""),
                                             str(body.get("district") or ""), scope)
    return _mv_json(r, 200 if r.get("ok") else 409)


# ── просьба закрыть смену раньше (18 сен 2026) ────────────────────────────────
@require_operator
async def handle_close_decide(request):
    """POST {as, driver, id, ok, meal, no_reason, note} — решение оператора
    района по просьбе водителя закрыть смену раньше. Отпуская, оператор решает,
    питание за день 80 или 40; отказывая — говорит почему."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    districts = await _fresh_districts()
    people = _people_for(request, districts)
    who = str(body.get("as") or "").strip()
    scope = _scope(people, who, districts)
    if not scope:
        return web.json_response({"error": "not_yours"}, status=403, headers=CORS_HEADERS)
    day = _biz_date(datetime.now(DUBAI_TZ)).isoformat()
    code, res = await close_req.decide(
        day, str(body.get("driver") or "").strip(), str(body.get("id") or "").strip(),
        bool(body.get("ok")), body.get("meal"), str(body.get("no_reason") or "").strip(),
        str(body.get("note") or ""), who, set(scope))
    return web.json_response(res, status=code, headers=CORS_HEADERS)


@require_operator
async def handle_close_undo(request):
    """POST {as, driver} — вернуть отпущенного водителя в смену.

    Отпустили, а он ещё работает (владелец, 24 сен 2026: «смена-то не
    закончилась, а оператор его не может выбрать»). Возвращаем — и заказы ему
    снова назначаются."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    districts = await _fresh_districts()
    people = _people_for(request, districts)
    who = str(body.get("as") or "").strip()
    scope = _scope(people, who, districts)
    if not scope:
        return web.json_response({"error": "not_yours"}, status=403, headers=CORS_HEADERS)
    day = _biz_date(datetime.now(DUBAI_TZ)).isoformat()
    code, res = await close_req.undo(day, str(body.get("driver") or "").strip(), who, set(scope))
    return web.json_response(res, status=code, headers=CORS_HEADERS)


# ── просьбы водителя ─────────────────────────────────────────────────────────
# Водитель ничего не решает сам: «доставил», «поменять состав», «отменить» —
# это просьбы. Оператор соглашается в одно нажатие, отклоняет, либо правит
# состав по-своему и соглашается уже со своим. Решение всегда за оператором,
# потому что на нём деньги, клиент и спор, если что-то пойдёт не так.

def _req_of(order: dict) -> dict:
    return order.get("driver_req") or order.get("edit_request") or {}


UPSELL_RATE = 0.05          # доля от цены добавленного — бонус водителю
UPSELL_STEP = 5             # бонус округляем вверх до пяти дирхамов


def _added_lines(old_items: list, new_items: list) -> list:
    """Что водитель добавил, по позициям: прирост стоимости строки (цена ×
    количество) — это и есть база для чая; подарки не в счёт. Смена пачки
    пива с 12 на 24 — прирост на разницу, с 24 на 12 — не допродажа."""
    def fold(items):
        out = {}
        for i in items:
            if i.get("gift") or not i.get("id"):
                continue
            try:
                price, qty = float(i.get("price") or 0), int(i.get("qty") or 0)
            except (TypeError, ValueError):
                continue
            r = out.setdefault(str(i["id"]), {"name": i.get("name", ""), "qty": 0, "aed": 0.0, "pcs": i.get("pcs")})
            r["qty"] += qty; r["aed"] += price * qty
            if i.get("pcs"): r["pcs"] = int(i["pcs"])
        return out
    was, now = fold(old_items), fold(new_items)
    out = []
    for pid, r in now.items():
        w = was.get(pid) or {"qty": 0, "aed": 0.0}
        aed = round(r["aed"] - w["aed"], 2)
        if aed <= 0:
            continue
        qty = max(1, r["qty"] - w["qty"])
        out.append({"id": pid, "name": r["name"], "qty": qty,
                    **({"pcs": int(r["pcs"])} if r.get("pcs") else {}),
                    "price": round(aed / qty, 2), "aed": aed})
    return out


async def _upsell_credit(oid: str, order: dict, old_items: list, new_items: list,
                         drv: str, who: str, now: str) -> dict | None:
    """Начислить водителю бонус за добавленное к заказу: 5% от цены, вверх до
    пяти дирхамов (владелец, 17 сен 2026: «округляй; если 3 дирхама —
    водителю 5»). На заказе копится `upsell` (что и когда добавили, сколько
    бонуса), а сама сумма ложится расходом дня водителя вида «Бонус за
    допродажу» — он остаётся у водителя из наличных, и учёт дня это видит сам.
    Отмена заказа снимает эти строки (см. _do_cancel)."""
    lines = _added_lines(old_items, new_items)
    if not lines or not drv:
        return None
    import math, secrets
    aed = round(sum(l["aed"] for l in lines), 2)
    # Вверх до пяти: копейки водителю не отдашь, а «три дирхама» звучит как
    # обида. Ноль остаётся нулём — но сюда без добавленных позиций не заходят.
    bonus = int(math.ceil(aed * UPSELL_RATE / UPSELL_STEP) * UPSELL_STEP)
    prev = order.get("upsell") or {}
    up = {"by": drv, "lines": list(prev.get("lines") or []) + lines,
          "aed": round(float(prev.get("aed") or 0) + aed, 2),
          "bonus": int(prev.get("bonus") or 0) + bonus,
          "events": list(prev.get("events") or []) + [{"at": now, "aed": aed, "bonus": bonus, "by": who}]}
    await db.update_order(oid, upsell=up)
    order["upsell"] = up
    if bonus > 0:
        day = _bizday.order_day(order) or _bizday.biz_day()
        n = sum(l["qty"] for l in lines)
        await db.add_driver_expense(day, drv, {
            "id": secrets.token_hex(6), "amount": bonus,
            "comment": f"#{oid} · добавил {n} {'позицию' if n == 1 else 'позиции' if n < 5 else 'позиций'} на {aed:g} AED",
            "kind": "upsell", "kind_t": "Бонус за допродажу", "plus": False, "auto": True,
            "order": oid, "by": 0, "by_name": who, "status": "approved", "at": now})
    log.info(f"[pos] допродажа #{oid} водителем {drv}: {aed} AED → бонус {bonus} AED")
    return {"aed": aed, "bonus": bonus, "n": sum(l["qty"] for l in lines), "lines": lines}


@require_operator
@needs_open
async def handle_driver_req(request):
    oid = request.match_info["oid"]
    order = await db.get_order(oid)
    if not order:
        return web.json_response({"error": "not found"}, status=404, headers=CORS_HEADERS)
    try:
        body = await request.json()
    except Exception:
        body = {}
    act = (body.get("act") or "").strip()
    who = (body.get("as") or "").strip() or _op_name(request["op_user"])
    req = _req_of(order)
    if not req or req.get("status") != "open":
        return web.json_response({"error": "no_open_request",
                                  "status": req.get("status", "")},
                                 status=409, headers=CORS_HEADERS)
    kind = req.get("kind") or "edit"
    now = datetime.now(timezone.utc).isoformat()
    drv = req.get("by", "")

    if act == "reject":
        await db.update_order(oid, driver_req={**req, "status": "rejected",
                                               "decided_by": who, "decided_at": now})
        await tell_driver(drv, {
            "delivered": f"❌ Оператор не подтвердил доставку #{oid} — свяжитесь с ним",
            "cancel":    f"❌ Отмена заказа #{oid} отклонена — заказ везём",
            "edit":      f"❌ Правка по заказу #{oid} отклонена",
            "note":      f"❌ Сообщение по заказу #{oid} отклонено",
        }[kind])
        await _refresh_cards(await db.get_order(oid) or order)
        log.info(f"[pos] просьба «{kind}» по #{oid} отклонена ({who})")
        return web.json_response({"ok": True, "status": "rejected"}, headers=CORS_HEADERS)

    if act != "approve":
        return web.json_response({"error": "bad_act"}, status=400, headers=CORS_HEADERS)

    # Оператор мог поправить состав по-своему — тогда применяем его, а не
    # водительский: последнее слово и цена остаются здесь.
    if kind == "edit":
        raw = body.get("items")
        items = None
        if isinstance(raw, list) and raw:
            items, _ = _build_items(raw, order.get("source") or "app")
            items = _keep_gift(order.get("items"), items) if items else items
        items = items or req.get("items")
        if not items:
            return web.json_response({"error": "empty_items"}, status=400, headers=CORS_HEADERS)
        total = await _order_total_for(order, items)
        old_items = list(order.get("items") or [])
        await db.update_order(oid, items=items, total=total, updated_at=now,
                              driver_req={**req, "status": "applied", "decided_by": who,
                                          "decided_at": now, "applied_total": total})
        order = await db.get_order(oid) or order
        # Допродажа: водитель уже вёз заказ и добавил позиции — 5% от их цены
        # ему бонусом, вверх до пяти дирхамов (владелец, 17 сен 2026).
        # Считается от одобренного состава.
        bonus = await _upsell_credit(oid, order, old_items, items, drv, who, now)
        await _refresh_cards(order)
        await _customer_card(oid)
        await notify_driver(order, "edit")
        await tell_driver(drv, f"✅ Заказ #{oid} изменён оператором · итог {total} AED"
                          + (f"\n🍾 Ваш бонус за допродажу: +{bonus['bonus']} AED "
                             f"(добавили {bonus['n']} "
                             f"{'позицию' if bonus['n'] == 1 else 'позиции' if bonus['n'] < 5 else 'позиций'} "
                             f"на {bonus['aed']:g} AED)"
                             if bonus else ""))
        try:
            from owner_routes import notify_owners_force
            _it = "\n".join(f"• {i.get('name','')} ×{i.get('qty',1)}"
                             for i in order.get("items", [])) or "—"
            await notify_owners_force(
                "orders.edited",
                f"✏️ *Заказ изменён #{oid}* — по просьбе водителя {drv}\n"
                f"Одобрил: {who}\n💰 Новый итог: *{total} AED*\n🛒 Позиции:\n{_it}"
                + (f"\n🍾 Бонус водителю за допродажу: *{bonus['bonus']} AED* "
                   f"(добавил на {bonus['aed']:g} AED)" if bonus else ""),
                test=bool(order.get("test")))
        except Exception as e:
            log.error(f"[pos] edited notify failed: {e}")
        log.info(f"[pos] правка по #{oid} применена ({who})")
        return web.json_response({"ok": True, "status": "applied", "total": total},
                                 headers=CORS_HEADERS)

    if kind == "delivered":
        if order.get("status") != "approved":
            return web.json_response({"error": "order is closed"}, status=409, headers=CORS_HEADERS)
        await db.update_order(oid, driver_req={**req, "status": "applied",
                                               "decided_by": who, "decided_at": now})
        await _close_delivered(oid, order, who, drv)
        await tell_driver(drv, f"✅ Оператор подтвердил доставку заказа #{oid}")
        log.info(f"[pos] доставка #{oid} подтверждена ({who})")
        return web.json_response({"ok": True, "status": "applied"}, headers=CORS_HEADERS)

    if kind == "cancel":
        if order.get("status") != "approved":
            return web.json_response({"error": "order is closed"}, status=409, headers=CORS_HEADERS)
        await db.update_order(oid, driver_req={**req, "status": "applied",
                                               "decided_by": who, "decided_at": now})
        await _do_cancel(oid, order, who, req.get("text", ""))
        await tell_driver(drv, f"🚫 Заказ #{oid} отменён оператором по вашей просьбе")
        log.info(f"[pos] отмена #{oid} по просьбе водителя ({who})")
        return web.json_response({"ok": True, "status": "applied"}, headers=CORS_HEADERS)

    # note — просто «принято»: водителю важно знать, что прочитали.
    await db.update_order(oid, driver_req={**req, "status": "applied",
                                           "decided_by": who, "decided_at": now})
    await tell_driver(drv, f"👌 Оператор принял ваше сообщение по заказу #{oid}")
    await _refresh_cards(await db.get_order(oid) or order)
    return web.json_response({"ok": True, "status": "applied"}, headers=CORS_HEADERS)


# ── поддержка: переписки с клиентами ─────────────────────────────────────────
# Клиент пишет из своего приложения (api_server /api/support/send), оператор до
# сих пор отвечал только реплаем в телеграме бота поддержки. Здесь та же
# переписка, но в панели: список тикетов + чат, из которого можно и ответить, и
# написать первым. Формат сообщений общий с приложением клиента:
#   {role: "user"|"operator", type, text|url+caption, ts, by?}
# conv_key: "{uid}" или "{uid}_{order_id}"; общий вопрос — "{uid}_general".

def _conv_parts(key: str) -> tuple[int, str]:
    head, _, tail = (key or "").partition("_")
    uid = int(head) if head.isdigit() else 0
    return uid, ("" if tail in ("", "general") else tail)


def _msg_preview(m: dict) -> str:
    return (m.get("text") or m.get("caption")
            or ("Фото" if m.get("type") == "photo" else ""))[:90]


def _uname(v) -> str:
    """Ник клиента, годный для ссылки.

    У клиента без ника в базе лежит прочерк — так его кладут карточки заказа.
    Панель считала прочерк ником, писала в шапке «@—» и вела кнопку «Телеграм»
    на t.me/—, то есть в никуда."""
    s = str(v or "").strip().lstrip("@")
    return "" if s in ("", "—", "-", "None") else s


def _client_brief(uid: int, u: dict) -> dict:
    return {
        "id": uid,
        "name": (u.get("first_name") or u.get("name") or u.get("full_name")
                 or (str(uid) if uid else "—")),
        "username": _uname(u.get("username")),
        # Ника нет почти у половины клиентов, а подтверждённый номер есть:
        # телеграм открывает чат и по номеру, и оператору больше незачем
        # искать человека руками.
        "phone": str(u.get("phone_verified") or ""),
        "verified": bool(u.get("verified")),
        "banned": bool(u.get("banned") or u.get("is_banned")),
        # Чаще всего пишет тот, кто застрял на верификации: оператор должен
        # видеть это в списке, а не выяснять по ходу разговора.
        "verify_wait": bool(u.get("verify_requested") and not u.get("verified")
                            and not u.get("verify_declined")),
        "verify_declined": bool(u.get("verify_declined")),
    }


async def _support_rows() -> list:
    """Тикеты, отсортированные по тому, кому оператор нужен прямо сейчас.

    Первым — вопрос по непринятому заказу: человек ждёт и решения, и ответа.
    Дальше — по заказу в работе, дальше остальные без ответа, и только потом
    отвеченное. Хронология здесь врёт: свежий «спасибо» не важнее вчерашнего
    вопроса, на который никто не ответил."""
    docs = await db.support_threads_brief(400)
    orders = await db.get_all_orders()
    uids = set()
    pre = []
    for d in docs:
        key = (d.get("conv_key") or "").strip()
        msgs = d.get("messages") or []
        if not key or not msgs:
            continue
        uid, oid = _conv_parts(key)
        if not uid:
            continue
        uids.add(uid)
        pre.append((key, uid, oid, msgs[-1], d.get("channel") or "",
                    str(d.get("seen_operator") or "")))
    users = await db.users_by_ids(list(uids))

    now = datetime.now(timezone.utc)

    def _hours(ts) -> float:
        try:
            d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
            if d.tzinfo is None:
                d = d.replace(tzinfo=timezone.utc)
            return (now - d).total_seconds() / 3600
        except Exception:
            return 1e9

    rows = []
    for key, uid, oid, last, channel, seen in pre:
        o = orders.get(oid) if oid else None
        lane = _lane(o) if o else ""
        # «Ждёт ответа» — это сегодняшний вопрос или вопрос по живому заказу.
        # Мартовское «где курьер?» ответа уже не ждёт, и если считать его
        # ждущим, счётчик показывает 31 и не значит ничего.
        #
        # И только пока оператор его не открывал. Раньше значок горел до
        # ответа, а отвечать нужно не всегда: «спасибо, всё приехало» закрывать
        # нечем, и счётчик висел вечно. Прочитанное без ответа не пропадает —
        # оно помечено в списке жёлтым, но больше не зовёт.
        fresh = (last.get("role") == "user") and str(last.get("ts") or "") > seen
        wait = fresh and (lane in ("new", "work") or _hours(last.get("ts")) <= 24)
        if wait:
            prio = 0 if lane == "new" else (1 if lane == "work" else 2)
        else:
            prio = 3 if lane in ("new", "work") else 4
        rows.append({
            "key": key,
            "order_id": oid,
            "order_status": (o or {}).get("status", ""),
            "order_lane": lane,
            "order_total": (o or {}).get("total", 0),
            "client": _client_brief(uid, users.get(uid) or {}),
            "wait": wait,
            "prio": prio,
            "last_ts": last.get("ts", ""),
            "last_role": last.get("role", ""),
            "last_text": _msg_preview(last),
            "channel": channel,
            "seen": not fresh,
        })
    rows.sort(key=lambda r: (r["prio"], _neg_ts(r["last_ts"])))
    return rows


def _neg_ts(ts: str):
    """Ключ сортировки «новее — выше» для строковых ISO-дат."""
    return tuple(-ord(c) for c in (ts or ""))


@require_operator
async def handle_support_list(request):
    rows = await _support_rows()
    return web.json_response({
        "threads": rows[:200],
        "waiting": sum(1 for r in rows if r["wait"]),
    }, headers=CORS_HEADERS)


@require_operator
async def handle_support_thread(request):
    """Переписка целиком + все обращения этого же клиента.

    История нужна рядом: тот же человек мог спрашивать про прошлый заказ, и
    без этого оператор отвечает вслепую."""
    key = (request.query.get("key") or "").strip()
    uid, oid = _conv_parts(key)
    if not uid:
        return web.json_response({"error": "bad_key"}, status=400, headers=CORS_HEADERS)
    msgs = await db.get_support_conv(key)
    # Открыл — значит прочитал. Иначе значок поддержки горит до ответа, а
    # отвечать нужно не всегда.
    if msgs:
        try:
            await db.support_mark_seen(key, str(msgs[-1].get("ts") or ""))
        except Exception as e:
            log.warning(f"[pos] support seen {key}: {e}")
    u = await db.get_user(uid) or {}
    order = (await db.get_order(oid)) if oid else None
    others = [r for r in await _support_rows() if r["client"]["id"] == uid and r["key"] != key]
    return web.json_response({
        "key": key,
        "order_id": oid,
        "channel": await db.support_channel(key),
        "order": {"order_id": oid, "status": (order or {}).get("status", ""),
                  "total": (order or {}).get("total", 0),
                  "address": (order or {}).get("address", ""),
                  "lane": _lane(order) if order else ""} if order else None,
        "client": {**_client_brief(uid, u),
                   "phone": u.get("phone_verified", ""),
                   "orders_total": u.get("orders_total", 0),
                   "note": u.get("custom_name", "")},
        "messages": msgs,
        "others": others,
    }, headers=CORS_HEADERS)


@require_operator
async def handle_support_send(request):
    """Ответ оператора из панели.

    Пишем в ту же переписку, что и бот поддержки, и точно так же пинаем клиента
    в телеграм: приложение у него закрыто, и иначе ответ никто не увидит."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    key = (body.get("key") or "").strip()
    text = (body.get("text") or "").strip()
    uid, oid = _conv_parts(key)
    if not uid or not text:
        return web.json_response({"error": "bad_request"}, status=400, headers=CORS_HEADERS)
    if len(text) > 3000:
        text = text[:3000]

    who = (body.get("as") or "").strip() or _op_name(request["op_user"])
    ts = datetime.now(timezone.utc).isoformat()

    try:
        channel = await db.support_channel(key)
    except Exception:
        channel = ""

    # Отправляем до записи, чтобы записать вместе с судьбой отправки. Ответ
    # ложится в переписку в любом случае, но «ушло» и «дошло» — разные вещи:
    # клиент мог не открывать бот или заблокировать его, и тогда оператор
    # закрывает вопрос, которого никто не услышал.
    via_bot = channel in ("bot", "mainbot")
    sent_ok = False
    try:
        import support_inbox
        from api_server import tg_send, BOT_TOKEN
        if channel in (support_inbox.CHANNEL_SUPPORT, support_inbox.CHANNEL_MAIN):
            # Клиент писал в телеграм-бот — туда же кладём и сам ответ, целиком:
            # приложение он может вообще не открывать, а половина этих людей
            # висит на верификации и внутрь просто не попадает.
            if channel == support_inbox.CHANNEL_SUPPORT:
                r = await support_inbox.send_as_support(uid, f"💬 {text}")
            else:
                r = await support_inbox.send_as_main(uid, f"💬 {text}")
        else:
            r = await tg_send(BOT_TOKEN, uid,
                              "💬 *Новое сообщение от поддержки*"
                              + (f" по заказу #{oid}" if oid else "")
                              + "\n\nОткройте приложение, чтобы прочитать ответ.",
                              parse_mode="Markdown")
        sent_ok = bool((r or {}).get("ok"))
        if not sent_ok:
            log.warning(f"[pos] support nudge to {uid} rejected: {r}")
    except Exception as e:
        log.error(f"[pos] support nudge to {uid} failed: {e}")

    # Из приложения ответ виден и без телеграма — там не дошёл лишь звонок в
    # дверь. А из бота сам ответ и есть сообщение: не ушло — значит не дошло.
    delivered = sent_ok or not via_bot

    msg = {"role": "operator", "type": "text", "text": text, "ts": ts, "by": who}
    if not delivered:
        msg["delivered"] = False
    await db.append_support_msg(key, msg)

    try:
        from owner_routes import notify_owners
        u = await db.get_user(uid) or {}
        cname = u.get("first_name") or u.get("name") or str(uid)
        await notify_owners(
            "support.replied",
            f"🎧 *Оператор ответил в поддержке*\n"
            f"Клиент: {cname} (@{u.get('username') or '—'})\n"
            f"Контекст: {'заказ #' + oid if oid else 'общий вопрос'}\n"
            f"Оператор: {who}\n"
            f"_«{text[:150]}»_",
            meta={"conv_key": key, "order_id": oid})
    except Exception as e:
        log.error(f"[pos] support.replied notify failed: {e}")

    log.info(f"[pos] поддержка → {uid} ({who}, доставлено={delivered})")
    return web.json_response({"ok": True, "msg": msg, "delivered": delivered},
                             headers=CORS_HEADERS)


@require_operator
async def handle_support_customers(request):
    """Поиск клиента, чтобы написать первым.

    Ищем по имени, нику, телефону и id — оператор помнит человека по-разному, а
    список из двух тысяч имён листать бесполезно."""
    q = (request.query.get("q") or "").strip().lower().lstrip("@")
    users = await db.get_all_customers()
    digits = "".join(c for c in q if c.isdigit())
    hits = []
    for u in users:
        uid = int(u.get("telegram_id") or 0)
        if not uid:
            continue
        name = (u.get("first_name") or u.get("name") or u.get("full_name") or "")
        uname = _uname(u.get("username"))
        phone = str(u.get("phone_verified") or "")
        if q:
            hit = (q in name.lower() or q in uname.lower() or q in str(uid)
                   or (digits and digits in phone))
            if not hit:
                continue
        hits.append((str(u.get("last_seen") or u.get("first_seen") or ""), uid, u, phone))
    # Сначала те, кто был здесь недавно. Раньше список обрывался на первых
    # сорока в порядке базы — с пустым поиском это были самые старые клиенты,
    # и «Написать клиенту» открывалось архивом двухлетней давности.
    hits.sort(key=lambda h: h[0], reverse=True)
    out = [{**_client_brief(uid, u), "phone": phone,
            "orders_total": u.get("orders_total", 0), "last_seen": seen}
           for seen, uid, u, phone in hits[:40]]
    return web.json_response({"customers": out}, headers=CORS_HEADERS)


# ── mounting ─────────────────────────────────────────────────────────────────
def _opt(request):
    return web.Response(status=200, headers=CORS_HEADERS)


# ── Конец смены ─────────────────────────────────────────────────────────────
# Операторы работают до утра и уходят спать примерно тогда, когда встаёт
# старший. «Смена закрыта» — это заявление человека, а не срабатывание часов:
# программа не знает, будет ли ещё один звонок, а оператор знает.
#
# Из этого заявления следует всё остальное: продажи дня окончательны, значит
# по ним можно считать, чего не хватает, и собирать заявку в магазин. Поэтому
# закрытие смены — не запись в журнал, а спусковой крючок.
#
# Закрывается по району, а не «вообще»: районы работают независимо, и один
# оператор не может отвечать за чужую точку.
async def _shift_state(day, districts: list, scope: set) -> dict:
    closed = await db.shifts_for_day(day.isoformat())
    opens = await db.shift_opens_for_day(day.isoformat())
    # Читаем окно смены, а не всю историю. Полный список — это мегабайт, и на
    # нашем тарифе Atlas он идёт восемь секунд: скорость там режется по объёму.
    # Именно из-за него окно закрытия смены висело — и на открытии, и на каждом
    # нажатии «Закрыть». Незакрытые заказы orders_from отдаёт любого возраста,
    # так что заказ, висящий со вчера, из подсчёта не выпадет.
    orders = list((await db.orders_from(_bizday.since_utc(day.isoformat()))).values())
    # Кто из водителей не ответил по обязательным расходам. Оператору это видно
    # здесь, а не только в напоминании от бота: напоминание приходит ему, а
    # сделать он ничего не может, если не знает, кого подтолкнуть.
    silent = {}
    # Смена каждого водителя — открыл ли он её и не закрыл ли уже. Оператор
    # отмечает бригаду, но заказ увидит только тот, у кого смена открыта, и
    # без этого поля назначение уходило в пустоту.
    crew_shift = {}
    try:
        from driver_routes import MUST_ANSWER, _kind_of
        for d in await db.get_driver_days(day.isoformat()):
            crew_shift[d.get("driver") or ""] = {
                "open": bool(d.get("shift_open_at")) and not d.get("shift_close_at"),
                "closed": bool(d.get("shift_close_at")),
                "opened_at": str(d.get("shift_open_at") or ""),
                "closed_at": str(d.get("shift_close_at") or "")}
            if d.get("working") is not True:
                continue
            no = d.get("no_expense") or {}
            extras = d.get("extras") or []
            if any(not no.get(k) and not any(_kind_of(x) == k for x in extras)
                   for k in MUST_ANSWER):
                silent[d.get("driver") or ""] = True
    except Exception as e:
        log.warning(f"[pos] расходы водителей не прочитаны: {e}")
    out = []
    for d in districts:
        if d["id"] not in scope:
            continue
        mine = [o for o in orders if (o.get("office_id") or "") == d["id"]]
        # Незакрытые заказы — единственное, что мешает считать день посчитанным:
        # заказ в работе ещё может стать выручкой, а может отмениться.
        open_now = [o for o in mine if _lane(o) in ("new", "work")]
        done = [o for o in mine if o.get("status") == "delivered"
                and _biz_date_of(o) == day]
        c = closed.get(d["id"])
        op = opens.get(d["id"])
        out.append({
            "district": d["id"], "code": d.get("code", ""), "name": d.get("name", ""),
            "operator": d.get("operator", ""),
            "opened": bool(op), "opened_at": str((op or {}).get("opened_at") or ""),
            "opened_by": (op or {}).get("by_name") or "",
            "crew": (op or {}).get("drivers") or {},
            # Улетевших не предлагаем вовсе; уже отмеченный остаётся видимым,
            # даже если его период работы закончился сегодня.
            "drivers": await _crew_names(d["id"], day.isoformat(),
                                         keep=set((op or {}).get("drivers") or {})),
            "closed": bool(c), "closed_at": str((c or {}).get("closed_at") or ""),
            "closed_by": (c or {}).get("by_name") or "",
            "open": len(open_now),
            "open_ids": [o.get("order_id") for o in open_now][:12],
            # Заказ в пути — не то же самое, что незакрытый. Висящий с вечера
            # непринятый заказ закрыть смену не мешает, а тот, что человек
            # сейчас везёт, — мешает: смена закрыта, а бутылка едет.
            "in_route": len([o for o in mine if _lane(o) == "work"]),
            "in_route_ids": [o.get("order_id") for o in mine if _lane(o) == "work"][:12],
            "in_route_drivers": sorted({(o.get("driver") or "").strip()
                                        for o in mine if _lane(o) == "work"} - {""}),
            "orders": len(done),
            "revenue": sum(int(o.get("total") or 0) for o in done),
            "silent": [n for n in _staff_mod.here(_staff_mod.DISTRICT_DRIVERS.get(d["id"], []))
                       if silent.get(n)],
            "crew_shift": {n: crew_shift.get(n) or {"open": False, "closed": False}
                           for n in _staff_mod.DISTRICT_DRIVERS.get(d["id"], [])},
        })
    # Сверка смены (shift_recon, владелец, 9 окт 2026): у кого несовпадение
    # без ответа оператора — район мигает в панели.
    try:
        import shift_recon
        rc = await shift_recon.alerts_for(day.isoformat(), None, orders)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[pos] сверка смены: {e}")
        rc = []
    by_rc = {r["district"]: r["drivers"] for r in rc}
    for x in out:
        x["recon"] = by_rc.get(x["district"]) or []
    return {"day": day.isoformat(), "districts": out,
            "all_closed": bool(out) and all(x["closed"] for x in out),
            "all_open": bool(out) and all(x["opened"] for x in out)}


def _biz_date_of(o: dict):
    """День заказа как date — смена, в которой его приняли (bizday.order_day)."""
    d = _bizday.order_day(o)
    return datetime.strptime(d, "%Y-%m-%d").date() if d else None


# ── где водители ───────────────────────────────────────────────────────────
# Оператор видит своих, владелец — всех. Клиенту и другим водителям координаты
# не отдаются нигде и никогда.
# Сколько точка считается свежей. Две минуты: дольше — и закрытое приложение
# выглядит как живая связь, короче — метка мигает у того, кто просто идёт к
# машине с телефоном в кармане.
FRESH_SEC = 120


async def _orders_by_driver(day) -> dict:
    """{водитель: {в пути, доставлено за смену}}.

    Список водителей без этого отвечает только на «где он», а спрашивают
    обычно «кому отдать следующий» — и тут решает не расстояние само по себе,
    а расстояние вместе с тем, сколько у человека уже на руках."""
    orders = (await db.orders_from(_bizday.since_utc(day.isoformat()))).values()
    out = {}
    for o in orders:
        name = (o.get("driver") or "").strip()
        if not name:
            continue
        st = (o.get("status") or "").strip()
        if st not in ("approved", "delivered"):
            continue
        if st == "delivered" and _biz_date_of(o) != day:
            continue
        r = out.setdefault(name, {"live": 0, "done": 0})
        if st == "approved":
            r["live"] += 1
        elif _biz_date_of(o) == day:
            r["done"] += 1
    return out


async def drivers_live(names: list, day, want_track: str = "") -> dict:
    if not isinstance(day, str):
        day_obj, day = day, day.isoformat()
    else:
        day_obj = datetime.strptime(day, "%Y-%m-%d").date()
    rows = {r["driver"]: r for r in await db.driver_pos_all(names)}
    try:
        work = await _orders_by_driver(day_obj)
    except Exception as e:
        log.warning(f"[where] заказы водителей не прочитаны: {e}")
        work = {}
    now = datetime.now(timezone.utc)
    day_start = datetime(day_obj.year, day_obj.month, day_obj.day, SHIFT_START_HOUR,
                         tzinfo=DUBAI_TZ).astimezone(timezone.utc)
    # Кто сейчас в скрытом режиме. Локатор — единственное место, где это видно
    # старшему: у водителя приложение притворяется игрой, и написать ему нельзя.
    скрыты = set()
    try:
        for d in await db.panic_all():
            if d.get("on"):
                скрыты.add(str(d.get("_id") or d.get("driver") or ""))
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[where] скрытый режим не прочитан: {e}")
    out = []
    for name in names:
        w = work.get(name) or {}
        r = rows.get(name)
        if not r:
            out.append({"driver": name, "has": False, "online": False, "panic": name in скрыты,
                        "orders": w.get("live", 0), "done": w.get("done", 0)})
            continue
        at = _dt_utc(r.get("at"))
        age = int((now - at).total_seconds()) if at else None
        until = _dt_utc(r.get("until"))
        # Сколько стоит на месте (якорь из db.driver_pos_set) и не пропал ли:
        # при живой трансляции человек на связи, пока двигался меньше двух
        # часов назад; точка из кармана раз в несколько минут — стоянка.
        mv_at = _dt_utc(r.get("mv_at")) or at
        # Стояние считаем с полудня: вчерашний якорь не делает человека
        # «без движения 16 ч» в первую минуту новых суток.
        if mv_at and mv_at < day_start:
            mv_at = day_start
        still = int((now - mv_at).total_seconds()) if mv_at else None
        streaming = bool(until and until > now)
        stopped = _dt_utc(r.get("stopped_at"))
        out.append({
            "driver": name, "has": True,
            "lat": r.get("lat"), "lon": r.get("lon"),
            "at": r.get("at"), "age": age, "acc": r.get("acc"),
            "still": still,
            "lost": bool(streaming and still is not None and still >= db.GEO_LOST_SEC),
            # «На связи» — это про свежесть точки, а не про способ, которым
            # она пришла. Точка из приложения приходит без срока трансляции, и
            # раньше такой водитель показывался серым, будто молчит, хотя он
            # только что открыл приложение.
            "live": bool(age is not None and age < FRESH_SEC),
            # А идёт ли трансляция — отдельно: от неё зависит, будет ли видно
            # водителя, когда он уберёт телефон в карман.
            "stream": bool(until and until > now),
            # Состояние одно из двух (владелец, 19 сен 2026): геопозиция
            # включена — «в сети», как бы давно ни пришла точка и сколько бы
            # он ни стоял (айфон на месте точек не шлёт, но геопозицию он не
            # выключал); иначе — выключена: выключил сам или не включал.
            "online": streaming,
            # Когда выключил — по сигналу телеграма; только сегодняшнее.
            "off_at": stopped.isoformat() if (stopped and not streaming and stopped >= day_start) else "",
            # И чем кончилась: «self» — выключил руками, «expired» — вышел
            # срок трансляции, который он выбрал при включении. Второе — не
            # его вина, и говорить о нём надо другими словами (владелец,
            # 24 сен 2026: «мы же с айпада не выключали геопозицию»).
            "off_why": (r.get("stopped_why") or "self")
                       if (stopped and not streaming and stopped >= day_start) else "",
            # Сколько минут трансляции осталось: у неё потолок в восемь часов,
            # и знать, что она кончится через двадцать минут, полезнее, чем
            # узнать это по погасшей метке. Считаем здесь — на телефоне часы
            # свои, и разбор чужого времени в браузере уже подводил.
            "left": int((until - now).total_seconds() // 60)
                    if (until and until > now) else 0,
            "day": r.get("day") or "",
            "orders": w.get("live", 0), "done": w.get("done", 0),
            "panic": name in скрыты,
        })
    res = {"drivers": out, "day": day}
    if want_track:
        res["track"] = await db.driver_track(want_track, day)
        res["track_of"] = want_track
    return res


def _dt_utc(v):
    if not v:
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    try:
        d = datetime.fromisoformat(str(v).replace("Z", ""))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


@require_operator
async def handle_where(request):
    """Где водители — все, по всем районам, любому оператору. Раньше каждый
    видел только своих, а вопрос «кто ближе к адресу на границе районов»
    задают именно чужому водителю."""
    districts = await _fresh_districts()
    names = []
    for d in districts:
        names += _staff_mod.here(_staff_mod.DISTRICT_DRIVERS.get(d["id"]) or [])
    data = await drivers_live(names, _biz_date(datetime.now(DUBAI_TZ)),
                              (request.query.get("track") or "").strip())
    # К каждому — район и оператор: на карте пять точек, и без подписи они
    # одинаковые.
    who = {}
    for d in districts:
        for n in (_staff_mod.DISTRICT_DRIVERS.get(d["id"]) or []):
            who[n] = {"district": d["id"], "code": d.get("code", ""),
                      "name": d.get("name", ""), "operator": d.get("operator", "")}
    for r in data["drivers"]:
        r.update(who.get(r["driver"]) or {})
    return web.json_response(data, headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_operator
async def handle_shift(request):
    districts = await _fresh_districts()
    people = _people_for(request, districts)
    who = (request.query.get("as") or "").strip()
    scope = _scope(people, who, districts)
    if not scope:
        return web.json_response({"error": "unknown_operator"}, status=400,
                                 headers=CORS_HEADERS)
    return web.json_response(
        await _shift_state(_biz_date(datetime.now(DUBAI_TZ)), districts, scope),
        headers=CORS_HEADERS)


# ── кто сегодня в Дубае ──────────────────────────────────────────────────────
# Водителя, который улетел и пока не вернулся, оператору предлагать нельзя
# (владелец, 24 сен 2026: «этот водитель должен быть в Дубае; у нас есть те,
# кто улетел, но так пока и не вернулся — их не надо даже предлагать»). Кто где
# — знают периоды работы из «Зарплат» (finance_pay.work_now). Периодов нет —
# человек на месте: выдумывать отъезд по молчанию нельзя.
_HERE: dict = {"at": 0.0, "by_name": {}}


def _here_drop():
    _HERE["at"] = 0.0


async def _here_names(day: str) -> dict:
    """{имя: на работе ли} — один ответ на всю систему (config_staff.AWAY)."""
    import time as _t
    if _t.time() - _HERE["at"] < 60 and _HERE["by_name"]:
        return _HERE["by_name"]
    try:
        await _staff_mod.sync_away(day)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[pos] кто уехал — не прочитано: {e}")
        return {}
    out = {n: False for n in _staff_mod.AWAY}
    _HERE.update(at=_t.time(), by_name=out)
    return out


async def _crew_names(oid: str, day: str, keep: set = ()) -> list:
    """Водители района, которых сегодня можно отмечать: кто в Дубае, плюс те,
    кого уже отметили или кто уже открыл смену (их не прячем посреди дня)."""
    здесь = await _here_names(day)
    # Полный состав района: рабочий список уехавших уже не содержит, а здесь
    # решает свой счёт по дню (_here_names) и правило «отмеченного не прячем».
    names = _staff_mod.district_drivers_all(oid)
    return [n for n in names if здесь.get(n, True) or n in (keep or ())]


# Смена открывается явно, и это не формальность.
#
# До сих пор рабочий день начинался сам собой: заказ приходил — оператор его
# брал. Из-за этого никто не знал двух вещей, которые нужны каждый день: кто
# сегодня за пультом и кто из водителей вышел. Второе стоит денег буквально —
# питание платят по факту выхода, и отмечал его старший, глядя в потолок.
#
# Теперь день начинается с одного экрана: оператор отмечает свою бригаду и
# открывает смену. Пока она не открыта, заказы обрабатывать нельзя — смотреть
# можно всё.
@require_operator
@no_test_mode
async def handle_shift_open(request):
    """Открыть смену района и отметить, кто из водителей сегодня работает."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    districts = await _fresh_districts()
    who = str(body.get("as") or "").strip()
    scope = _scope(_people_for(request, districts), who, districts)
    oid = str(body.get("district") or "").strip()
    if oid not in scope:
        return web.json_response({"error": "not_yours"}, status=403, headers=CORS_HEADERS)

    crew = body.get("drivers") or {}
    day = _biz_date(datetime.now(DUBAI_TZ)).isoformat()
    # Отмечаем только тех, кто в Дубае: улетевшего и не вернувшегося в списке
    # нет вовсе, и отметить его нельзя даже прямым запросом.
    names = await _crew_names(oid, day)
    marked = [n for n in names if isinstance(crew.get(n), bool)]
    # Смену открывают с бригадой (владелец, 24 сен 2026: «открывать смену
    # оператор должен обязательно указав хотя бы одного водителя»). Иначе
    # выходило так: район открыт, в нём никого, и водители отмечали себя сами.
    if not any(crew.get(n) is True for n in marked):
        return web.json_response({"error": "no_crew", "drivers": names},
                                 status=400, headers=CORS_HEADERS)

    ok = await db.shift_open(day, oid, {
        "opened_at": datetime.now(timezone.utc), "by": request.get("op_id") or 0,
        "by_name": who, "operator": next((d.get("operator", "") for d in districts
                                          if d["id"] == oid), ""),
        "drivers": {n: crew[n] for n in marked}})
    if not ok:
        return web.json_response({"error": "already_open"}, status=409, headers=CORS_HEADERS)
    _opens_drop()

    # Питание считается по этой отметке — она же и есть факт выхода.
    for n in marked:
        try:
            await db.save_driver_day(day, n, {"working": crew[n]})
        except Exception as e:
            log.warning(f"[pos] выход {n} не сохранён: {e}")
    log.info(f"[pos] смена открыта: {oid} · {who} · "
             f"вышли {sum(1 for n in marked if crew[n])} из {len(names)}"
             f"{f', не отмечены {len(names) - len(marked)}' if len(marked) < len(names) else ''}")
    await _tell_crew(oid, marked, crew, who)
    return web.json_response({"ok": True, "day": day, "district": oid,
                              "drivers": {n: crew[n] for n in marked},
                              "unmarked": [n for n in names if n not in marked]},
                             headers=CORS_HEADERS)


async def _tell_crew(district: str, names: list, crew: dict, who: str):
    """Сказать водителям, что их отметили.

    Питание считается по этой отметке, а узнавать о своих деньгах из чужого
    отчёта человек не должен. Заодно это проверка оператора: отметил не того —
    тот сразу напишет."""
    import os as _os
    token = _os.getenv("DRIVER_BOT_TOKEN", "")
    if not token:
        return
    try:
        from api_server import tg_send
        import config_staff as st
        for n in names:
            cid = st.DRIVER_IDS.get(n)
            if not cid:
                continue
            work = bool(crew.get(n))
            txt = (f"🚗 Смена открыта. {who} отметил, что вы сегодня работаете.\n"
                   f"Питание за сегодня — {st.MEAL_WORKING} AED."
                   if work else
                   f"🏠 Смена открыта. {who} отметил, что сегодня вы не работаете.\n"
                   f"Питание за сегодня — {st.MEAL_OFF} AED.\n\n"
                   f"Если это ошибка — напишите оператору.")
            await tg_send(token, cid, txt)
    except Exception as e:
        log.warning(f"[pos] бригаде не сообщили ({district}): {e}")


@require_operator
async def handle_shift_log(request):
    """История смен — та же, что видит владелец.

    По всем районам, а не только по своему: оператор каждый день спрашивает,
    закрылись ли соседи, и до сих пор спрашивал голосом."""
    try:
        days = max(1, min(31, int(request.query.get("days", "7") or 7)))
    except ValueError:
        days = 7
    today = _biz_date(datetime.now(DUBAI_TZ)).isoformat()
    d0 = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    import stock_routes
    # Открытия смен самими водителями — те же, что видит владелец.
    try:
        dd = {(x.get("day"), x.get("driver")): x
              for x in await db.get_driver_days_range(d0, today)}
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[shifts] дни водителей не прочитаны: {e}")
        dd = {}
    rows = stock_routes.shift_log_rows(await db.shift_journal(d0, today), dd)
    by_day = {}
    for r in rows:
        by_day.setdefault(r["day"], []).append(r)
    return web.json_response({"from": d0, "to": today, "list": [
        {"day": k, "rows": by_day[k]} for k in sorted(by_day, reverse=True)]},
        headers=CORS_HEADERS)


# Раньше этого срока после начала дня район не закрывают. Замер по 214
# закрытиям на 29 сен 2026: 196 из них между 05:00 и 07:00 по Дубаю, остальные
# до 10:44 — то есть через 19–25 часов после начала суток. Двенадцать часов
# отделяют их все с большим запасом.
SHIFT_MIN_H = 12


def _hours_in(day) -> float:
    """Сколько часов прошло с начала учётных суток района."""
    старт = datetime(day.year, day.month, day.day, SHIFT_START_HOUR, tzinfo=DUBAI_TZ)
    return (datetime.now(DUBAI_TZ) - старт).total_seconds() / 3600


async def _on_shift(day: str, oid: str) -> list:
    """Водители района, у кого смена открыта и не закрыта."""
    out = []
    for имя in (_staff_mod.DISTRICT_DRIVERS.get(oid) or []):
        try:
            d = await db.get_driver_day(day, имя) or {}
        except Exception:                                    # noqa: BLE001
            continue
        if d.get("shift_open_at") and not d.get("shift_close_at"):
            out.append(имя)
    return out


@require_operator
@no_test_mode
async def handle_shift_close(request):
    """Закрыть смену района.

    Незакрытые заказы не мешают: бывает, что заказ висит с вечера и уже никуда
    не поедет. Но их число уезжает старшему вместе с итогом — молча потерянный
    заказ хуже некрасивой цифры."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    districts = await _fresh_districts()
    people = _people_for(request, districts)
    who = str(body.get("as") or "").strip()
    scope = _scope(people, who, districts)
    oid = str(body.get("district") or "").strip()
    if oid not in scope:
        return web.json_response({"error": "not_yours"}, status=403, headers=CORS_HEADERS)

    day = _biz_date(datetime.now(DUBAI_TZ))
    # Состояние считаем один раз на все районы: свой район берём из него же, а
    # «все ли закрылись» — после того, как отметим себя. Раньше здесь было два
    # полных подсчёта подряд, и закрытие смены ждало обоих.
    full = await _shift_state(day, districts, {d["id"] for d in districts})
    mine = next((x for x in full["districts"] if x["district"] == oid), None)
    if not mine:
        return web.json_response({"error": "unknown_district"}, status=400,
                                 headers=CORS_HEADERS)
    # Пока по району что-то едет, смену не закрываем. Это не формальность:
    # после закрытия по заказу нельзя отметить доставку, и он повисает между
    # выручкой и потерей.
    if mine.get("in_route"):
        return web.json_response(
            {"error": "orders_in_route", "count": mine["in_route"],
             "ids": mine.get("in_route_ids") or [],
             "drivers": mine.get("in_route_drivers") or []},
            status=409, headers=CORS_HEADERS)
    # Смену района закрывают под утро, когда день отработан. 28 сен 2026
    # Алгусес закрыли в 14:13 — через четыре часа после начала суток. Работа
    # шла ещё шестнадцать часов, и КАЖДЫЙ заказ после этого система подписала
    # следующим днём (db.order_day_now): за 28-е у района осталось ноль
    # заказов, три заказа на 3400 AED уехали в 29-е, и никто об этом не узнал.
    #
    # Считаем возраст дня, а не «есть ли водители на смене»: на нормальном
    # закрытии они тоже на смене — оператор закрывает район первым, водитель
    # свою смену после него. Водителей называем в отказе, чтобы было видно,
    # кого это оставит без дня.
    часов = _hours_in(day)
    if часов < SHIFT_MIN_H and not body.get("force"):
        return web.json_response(
            {"error": "too_early", "hours": round(часов, 1),
             "drivers": await _on_shift(day.isoformat(), oid)},
            status=409, headers=CORS_HEADERS)
    # Сверка смены (владелец, 9 окт 2026): район с висящей сверкой — кто
    # итоги не подтвердил, у кого наличных не столько, чьи правки без ответа —
    # закрывают только осознанно. Вопрос, не запрет: панель спрашивает
    # «Вернуться к сверке» / «Закрыть всё равно» и повторяет с force_recon.
    if not body.get("force_recon"):
        try:
            import shift_recon
            probs = await shift_recon.district_problems(
                day.isoformat(), oid, await _on_shift(day.isoformat(), oid),
                list((await db.orders_from(_bizday.since_utc(day.isoformat()))).values()))
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[pos] сверка перед закрытием {oid}: {e}")
            probs = []
        if probs:
            return web.json_response({"error": "recon_open", "problems": probs,
                                      "text": shift_recon.problems_text(probs)},
                                     status=409, headers=CORS_HEADERS)
    ok = await db.shift_close(day.isoformat(), oid, {
        "closed_at": datetime.now(timezone.utc), "by": request.get("op_id") or 0,
        "by_name": who, "operator": mine["operator"],
        "orders": mine["orders"], "revenue": mine["revenue"],
        "open": mine["open"], "open_ids": mine["open_ids"]})
    if not ok:
        return web.json_response({"error": "already_closed"}, status=409,
                                 headers=CORS_HEADERS)
    log.info(f"[pos] смена закрыта: {oid} · {who} · {mine['orders']} заказов · "
             f"{mine['revenue']} AED · висит {mine['open']}")

    # Смена закрыта — маршрут за неё больше никому не нужен. Точка «сейчас»
    # остаётся: по ней видно, что водитель ещё в сети.
    try:
        names = list(_staff_mod.DISTRICT_DRIVERS.get(oid) or [])
        if names:
            n = await db.driver_track_clear(names)
            if n:
                log.info(f"[pos] треки за смену стёрты: {oid} · {n}")
    except Exception as e:
        log.warning(f"[pos] треки не стёрты ({oid}): {e}")

    mine["closed"] = True
    mine["closed_by"] = who
    mine["closed_at"] = str(datetime.now(timezone.utc))
    full["all_closed"] = all(x["closed"] for x in full["districts"])
    if full["all_closed"]:
        # Заявку собирает тот, кто закрылся последним, — и ровно один раз:
        # пометка дня ставится атомарно, второму вернётся False.
        try:
            import shift_end
            await shift_end.on_all_closed(day.isoformat(), full)
        except Exception as e:
            log.error(f"[pos] конец смены: {e}")
    return web.json_response({"ok": True, "all_closed": full["all_closed"],
                              **{k: mine[k] for k in ("orders", "revenue", "open")}},
                             headers=CORS_HEADERS)


@require_operator
@no_test_mode
async def handle_shift_crew(request):
    """Поправить бригаду уже открытой смены. body: {district, drivers:{имя:bool}, as}

    Владелец, 24 сен 2026: «во время уже самой смены оператор должен иметь
    возможность добавлять и убавлять сколько раз ему угодно этих водителей».
    До сих пор бригаду можно было назвать только в момент открытия — новый
    оператор открыл смену без водителей и, чтобы их добавить, закрывал и
    открывал район заново; водители тем временем отмечали себя сами.

    Двух вещей ручка не делает: не оставляет смену совсем без водителей и не
    отправляет домой того, кто уже открыл свою смену, — такой уходит через
    «Закрыть смену раньше», где решают питание."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    districts = await _fresh_districts()
    who = str(body.get("as") or "").strip()
    scope = _scope(_people_for(request, districts), who, districts)
    oid = str(body.get("district") or "").strip()
    if oid not in scope:
        return web.json_response({"error": "not_yours"}, status=403, headers=CORS_HEADERS)
    day = _biz_date(datetime.now(DUBAI_TZ)).isoformat()
    opens = await db.shift_opens_for_day(day)
    op = opens.get(oid)
    if not op:
        return web.json_response({"error": "not_open"}, status=409, headers=CORS_HEADERS)
    было = {k: bool(v) for k, v in (op.get("drivers") or {}).items()}
    names = await _crew_names(oid, day, keep=set(было))
    правки = {n: bool(v) for n, v in (body.get("drivers") or {}).items()
              if n in names and isinstance(v, bool) and было.get(n) != bool(v)}
    if not правки:
        return web.json_response({"ok": True, "drivers": было, "changed": []},
                                 headers=CORS_HEADERS)
    # Снять с смены того, кто её уже открыл, нельзя: его день уже идёт.
    ушли = [n for n, v in правки.items() if not v]
    if ушли:
        дни = {d.get("driver"): d for d in await db.get_driver_days(day)}
        занят = [n for n in ушли if (дни.get(n) or {}).get("shift_open_at")
                 and not (дни.get(n) or {}).get("shift_close_at")]
        if занят:
            return web.json_response({"error": "shift_open", "drivers": занят},
                                     status=409, headers=CORS_HEADERS)
    стало = {**было, **правки}
    if not any(стало.values()):
        return web.json_response({"error": "last_driver"}, status=409, headers=CORS_HEADERS)
    await db.shift_crew_set(day, oid, стало)
    _opens_drop()
    for n, v in правки.items():
        try:
            await db.save_driver_day(day, n, {"working": v})
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[pos] выход {n} не сохранён: {e}")
    log.info(f"[pos] бригада изменена: {oid} · {who} · "
             + ", ".join(f"{n} {'на смене' if v else 'дома'}" for n, v in правки.items()))
    await _tell_crew(oid, list(правки), правки, who)
    return web.json_response({"ok": True, "drivers": стало, "changed": sorted(правки)},
                             headers=CORS_HEADERS)


@require_operator
@no_test_mode
async def handle_shift_reopen(request):
    """Открыть смену обратно: закрыли, а телефон зазвонил."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    districts = await _fresh_districts()
    scope = _scope(_people_for(request, districts), str(body.get("as") or "").strip(), districts)
    oid = str(body.get("district") or "").strip()
    if oid not in scope:
        return web.json_response({"error": "not_yours"}, status=403, headers=CORS_HEADERS)
    day = _biz_date(datetime.now(DUBAI_TZ)).isoformat()
    ok = await db.shift_reopen(day, oid)
    if ok:
        log.info(f"[pos] смена открыта заново: {oid}")
        # Заявку по этому дню могли уже собрать и отправить. Владелец должен
        # узнать об этом сразу, а не обнаружить расхождение в магазине: файл
        # у него на руках уже неполный.
        try:
            snap = await db.shift_day_snapshot(day)
            if snap:
                from owner_routes import notify_owners
                d = next((x for x in districts if x["id"] == oid), {})
                await notify_owners(
                    "shift.closed",
                    f"↩️ *Район открыт заново — {day}*\n"
                    f"{d.get('code','')} {d.get('name', oid)}. Заявка по этому дню "
                    f"уже собрана и отправлена: файл на руках неполный.\n\n"
                    f"Когда район закроют снова, пришлю уточнённую заявку.")
        except Exception as e:
            log.error(f"[pos] предупреждение о переоткрытии не ушло: {e}")
    return web.json_response({"ok": ok}, headers=CORS_HEADERS)


# ── скрытый режим оператора ────────────────────────────────────────────────
# Оператор прячет приложение чаще всего не от беды: идёт между зданиями, едет в
# лифте, стоит у стойки — и не хочет, чтобы с экрана читали адреса и суммы.
# Поэтому здесь нет ни тревоги, ни сирены: это рабочий жест, а не ЧП.
#
# Пока он спрятан, ему не пишут вовсе — всплывшее уведомление выдало бы
# маскировку, — а заказы его районов уходят оператору ближайшего (см. op_route).
# Вышел — получает свои активные заказы одним списком: пока его не было, они
# приходили не ему, и открывать панель, чтобы понять, что случилось, он не
# должен.
COVER_TEXT_OP = (
    "\U0001F3AE *BLOCK OPER — классический тетрис*\n\n"
    "Тот самый: фигуры падают, ряды исчезают, скорость растёт. "
    "Без регистрации, без интернета, без рекламы.\n\n"
    "Управление одной рукой, партия занимает пару минут — "
    "как раз чтобы скоротать ожидание.\n\n"
    "Рекорд сохраняется. Побейте свой."
)


def _op_person(user: dict) -> str:
    """Кто спрятался: районный оператор по id, иначе — как он подписан."""
    return _staff_mod.operator_by_tg(user.get("id")) or _op_name(user)


async def _op_wipe(chat_id: int) -> int:
    """Убрать переписку бота с этим чатом.

    Стираются только те сообщения, что бот записал при отправке: чужого и
    отправленного руками он не помнит, а читать историю чата боту нельзя. Всё,
    что старше двух суток, телеграм удалить уже не даст."""
    from api_server import tg_delete, OPERATOR_BOT_TOKEN
    if not OPERATOR_BOT_TOKEN:
        return 0
    gone = 0
    for mid in await db.drv_msgs_take(int(chat_id)):
        try:
            res = await tg_delete(OPERATOR_BOT_TOKEN, chat_id, mid)
            if (res or {}).get("ok"):
                gone += 1
        except Exception:
            pass
    return gone


async def _op_cover(chat_id: int) -> int:
    """Положить в опустевший чат приглашение в игру. Возвращает id сообщения:
    по нему прикрытие снимается, когда человек выходит."""
    from api_server import OPERATOR_BOT_TOKEN, tg_send
    from owner_routes import tg_send_photo_bytes
    from pathlib import Path
    if not OPERATOR_BOT_TOKEN:
        return 0
    kb = {"inline_keyboard": [[{
        "text": "\u25B6\uFE0F Играть",
        "web_app": {"url": _os.getenv("OPERATOR_WEBAPP_URL",
                                      "https://operator.ambar-delivery.com/")},
    }]]}
    img = Path(__file__).parent / "cover_game_oper.jpg"

    async def _try(markup):
        if img.exists():
            return await tg_send_photo_bytes(OPERATOR_BOT_TOKEN, chat_id,
                                             img.read_bytes(), COVER_TEXT_OP,
                                             parse_mode="Markdown", reply_markup=markup)
        return await tg_send(OPERATOR_BOT_TOKEN, chat_id, COVER_TEXT_OP,
                             parse_mode="Markdown", reply_markup=markup)
    try:
        res = await _try(kb)
        if not (res or {}).get("ok"):
            res = await _try(None)
    except Exception as e:                       # noqa: BLE001
        log.error(f"[pos] прикрытие не отправлено: {e}")
        return 0
    mid = int(((res or {}).get("result") or {}).get("message_id") or 0)
    # Из реестра убираем: прикрытие живёт по своим правилам — его снимает выход
    # из режима, а не штора и не почасовой чистильщик. Записанное, оно исчезло
    # бы через восемь часов, и вместо маскировки остался бы пустой чат — то
    # есть ровно то, от чего прикрытие и защищает.
    if mid:
        try:
            await db.drv_msg_drop(int(chat_id), mid)
        except Exception:
            pass
    return mid


async def _op_return(chat_id: int, orders: list) -> None:
    """Вернуть человеку его активные заказы одним списком, а не карточками по
    одной: их может накопиться десяток, и десять уведомлений подряд — это не
    «вернулись заказы», это шум."""
    from api_server import OPERATOR_BOT_TOKEN, tg_send
    if not (OPERATOR_BOT_TOKEN and orders):
        return
    строки = ["\U0001F4CB <b>Ваши заказы</b>", ""]
    for o in orders[:20]:
        где = OFFICE_CODES.get(o.get("office_id") or "", "")
        строки.append(f"#{o.get('order_id','')} · {где} · {o.get('total', 0)} AED"
                      + (f" · {o.get('driver')}" if o.get("driver") else ""))
    if len(orders) > 20:
        строки.append(f"…и ещё {len(orders) - 20}")
    res = await tg_send(OPERATOR_BOT_TOKEN, chat_id, "\n".join(строки), parse_mode="HTML")
    mid = ((res or {}).get("result") or {}).get("message_id")
    if mid:
        try:
            await db.drv_msg_add(int(chat_id), int(mid), datetime.now(timezone.utc))
        except Exception:
            pass


async def _op_panic_note(name: str, on: bool, districts: list, back: list = None) -> None:
    """Сказать владельцу. Спокойно: это рутина, а не тревога."""
    from owner_routes import notify_owners_force, _md
    где = ", ".join(f"{OFFICE_CODES.get(d, '')} {OFFICE_NAMES.get(d, d)}".strip()
                    for d in districts) or "—"
    ч = datetime.now(DUBAI_TZ).strftime("%H:%M")
    if on:
        строки = ["\U0001FAE5 *Оператор скрыл приложение*",
                  f"{_md(name)} · {_md(где)} · {ч}", "",
                  "Заказы его районов пока уходят оператору ближайшего района.",
                  "_Не пишите ему в бот: уведомление всплывёт у него на экране._"]
    else:
        строки = ["\U0001FAE5 *Оператор снова на связи*",
                  f"{_md(name)} · {_md(где)} · {ч}"]
        if back:
            строки += ["", f"Вернули ему заказов: {len(back)}"]
    await notify_owners_force("operator.hidden", "\n".join(строки))


@require_operator
@no_test_mode
async def handle_op_panic(request):
    """Спрятать приложение или вернуть его.

    Ответ пустой и мгновенный: человек нажимает это, когда экран могут увидеть,
    и никаких «готово» на нём появиться не должно."""
    import op_route
    user = request["op_user"]
    chat = int(user.get("id") or 0)
    name = _op_person(user)
    try:
        body = await request.json()
    except Exception:
        body = {}
    on = bool(body.get("on"))
    now = datetime.now(timezone.utc)
    районы = [s["district"] for s in _staff_mod.DISTRICT_STAFF if s["operator"] == name]
    мета = {"chat_id": chat, "districts": районы, "kind": "operator"}

    await db.panic_set(op_route.panic_key(name), on, now.isoformat(), мета)
    log.warning(f"[pos] {name}: скрытый режим {'ВКЛЮЧЁН' if on else 'снят'}")

    вернули = []
    if on:
        try:
            n = await _op_wipe(chat)
            mid = await _op_cover(chat)
            if mid:
                await db.panic_set(op_route.panic_key(name), True, now.isoformat(),
                                   {**мета, "cover_msg": mid})
            log.warning(f"[pos] {name}: убрано сообщений {n}, прикрытие {mid or '—'}")
        except Exception as e:                   # noqa: BLE001
            log.error(f"[pos] штора: {e}")
    else:
        try:
            doc = await db.panic_doc(op_route.panic_key(name)) or {}
            from api_server import tg_delete, OPERATOR_BOT_TOKEN
            if doc.get("cover_msg") and OPERATOR_BOT_TOKEN:
                await tg_delete(OPERATOR_BOT_TOKEN, chat, int(doc["cover_msg"]))
        except Exception as e:                   # noqa: BLE001
            log.debug(f"[pos] прикрытие не снято: {e}")
        try:
            вернули = await op_route.missed(name)
            await _op_return(chat, вернули)
        except Exception as e:                   # noqa: BLE001
            log.error(f"[pos] заказы не вернулись: {e}")

    try:
        await _op_panic_note(name, on, районы, вернули)
    except Exception as e:                       # noqa: BLE001
        log.error(f"[pos] владельцу не сказали: {e}")
    return web.json_response({"ok": True}, headers=CORS_HEADERS)


# ── скрытый режим водителю — с планшета ────────────────────────────────────
# Водитель не всегда может нажать сам: телефон в чужих руках, или он вовсе не
# успел. Старший видит это по локатору и включает штору за него — с тем же
# следствием, что и у самого водителя: приложение притворяется игрой, переписка
# бота исчезает, а в опустевшем чате остаётся приглашение в тетрис.
#
# Снимает её тоже старший. Сам водитель этого сделать не сможет — у него на
# экране игра, и выход из неё есть, но раз режим включили снаружи, то и решение
# «опасность прошла» принимает тот, кто видел причину.
async def _drv_wipe(name: str) -> int:
    from api_server import tg_delete
    tid = _staff_mod.DRIVER_IDS.get((name or "").strip())
    token = _os.getenv("DRIVER_BOT_TOKEN", "")
    if not (tid and token):
        return 0
    gone = 0
    for mid in await db.drv_msgs_take(int(tid)):
        try:
            res = await tg_delete(token, tid, mid)
            if (res or {}).get("ok"):
                gone += 1
        except Exception:
            pass
    return gone


async def _drv_cover(name: str, on: bool) -> None:
    """Прикрытие в чате водителя: положить, когда прячем, и снять, когда вернули."""
    from api_server import tg_send, tg_delete
    from owner_routes import tg_send_photo_bytes
    from pathlib import Path
    tid = _staff_mod.DRIVER_IDS.get((name or "").strip())
    token = _os.getenv("DRIVER_BOT_TOKEN", "")
    if not (tid and token):
        return
    ключ = f"drv:{name}"
    if not on:
        doc = await db.panic_doc(ключ) or {}
        if doc.get("cover_msg"):
            try:
                await tg_delete(token, tid, int(doc["cover_msg"]))
            except Exception as e:               # noqa: BLE001
                log.debug(f"[where] прикрытие не снято: {e}")
        return
    kb = {"inline_keyboard": [[{
        "text": "\u25B6\uFE0F Играть",
        "web_app": {"url": _os.getenv("DRIVER_WEBAPP_URL",
                                      "https://driver.ambar-delivery.com/")},
    }]]}
    текст = ("\U0001F3AE *BLOCK DRIVE — классический тетрис*\n\n"
             "Тот самый: фигуры падают, ряды исчезают, скорость растёт. "
             "Без регистрации, без интернета, без рекламы.\n\n"
             "Управление одной рукой, партия занимает пару минут — "
             "как раз чтобы скоротать ожидание.\n\n"
             "Рекорд сохраняется. Побейте свой.")
    img = Path(__file__).parent / "cover_game_drive.jpg"
    try:
        if img.exists():
            res = await tg_send_photo_bytes(token, tid, img.read_bytes(), текст,
                                            parse_mode="Markdown", reply_markup=kb)
        else:
            res = await tg_send(token, tid, текст, parse_mode="Markdown", reply_markup=kb)
        mid = ((res or {}).get("result") or {}).get("message_id")
        if mid:
            # Та же причина, что у операторского прикрытия: снимается выходом
            # из режима, а не шторой и не чистильщиком.
            try:
                await db.drv_msg_drop(int(tid), int(mid))
            except Exception:
                pass
            await db.panic_set(ключ, True, datetime.now(timezone.utc).isoformat(),
                               {"cover_msg": int(mid), "driver": name})
    except Exception as e:                       # noqa: BLE001
        log.error(f"[where] прикрытие водителю не отправлено: {e}")


async def drv_panic(name: str, on: bool, кто: str, откуда: str = "планшета") -> None:
    """Скрытый режим водителя, включённый за него другим человеком.

    Одна механика на всю систему: её зовут и планшет оператора, и локатор
    владельца. Вторая копия разошлась бы молча — а расходятся такие вещи в
    сторону «у водителя экран не спрятался, хотя нажали»."""
    now = datetime.now(timezone.utc)
    d = _staff_mod.driver_by_tg(_staff_mod.DRIVER_IDS.get(name)) or {}
    await db.panic_set(name, on, now.isoformat(),
                       {"district": d.get("district", ""), "by": кто, "remote": True})
    log.warning(f"[where] {кто}: скрытый режим {'ВКЛЮЧЁН' if on else 'снят'} у {name}")
    if on:
        try:
            n = await _drv_wipe(name)
            log.warning(f"[where] {name}: убрано сообщений {n}")
        except Exception as e:                   # noqa: BLE001
            log.error(f"[where] чат водителя не почищен: {e}")
    try:
        await _drv_cover(name, on)
    except Exception as e:                       # noqa: BLE001
        log.error(f"[where] прикрытие: {e}")
    # Владельцу — как о тревоге: это не «отошёл», это за водителя решил другой
    # человек, увидев причину.
    try:
        from owner_routes import notify_owners_force, _md
        ч = datetime.now(DUBAI_TZ).strftime("%H:%M")
        строки = ([f"\U0001F198 *Скрытый режим включён с {_md(откуда)}*",
                   f"{_md(name)} · включил {_md(кто)} · {ч}", "",
                   "*Не пишите водителю в приложение и в бот* — уведомление "
                   "всплывёт у него на экране. Позвоните."]
                  if on else
                  [f"\U0001F7E2 *Скрытый режим снят*",
                   f"{_md(name)} · снял {_md(кто)} · {ч}"])
        await notify_owners_force("driver.panic", "\n".join(строки))
    except Exception as e:                       # noqa: BLE001
        log.error(f"[where] владельцу не сказали: {e}")


@require_operator
@no_test_mode
async def handle_drv_panic(request):
    """Включить или снять скрытый режим водителя с планшета."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    name = str(body.get("driver") or "").strip()
    if name not in set(_staff_mod.driver_names()):
        return web.json_response({"error": "unknown_driver"}, status=400,
                                 headers=CORS_HEADERS)
    on = bool(body.get("on"))
    await drv_panic(name, on, _op_name(request["op_user"]))
    return web.json_response({"ok": True, "driver": name, "panic": on},
                             headers=CORS_HEADERS)


# ── чай оператора ────────────────────────────────────────────────────────────
# Владелец, 22 сен 2026: «чтобы операторы у себя в приложении видели свой чай,
# который они заработали». Как считается и кому засчитывается — op_tea.py.
@require_operator
async def handle_tea(request):
    """GET ?as=&month=YYYY-MM[&op=][&brief=1] — чай: сегодня, по дням месяца и
    по заказам. Телефон, закреплённый за человеком, видит только его чай, за
    планшетом — выбранного; старший — всех районных операторов строками и
    любого из них по op. brief=1 — одна сегодняшняя сумма, для кнопки в шапке."""
    import op_tea
    districts = await _fresh_districts()
    people = _people_for(request, districts)
    test = _tflag(request)
    pinned = TEST_PERSON if test else _staff_mod.operator_by_tg(request["op_user"].get("id"))
    who = pinned or str(request.query.get("as") or "").strip()
    me = next((p for p in people if p["name"] == who), None)
    if not me:
        return web.json_response({"error": "not_yours"}, status=403, headers=CORS_HEADERS)
    today = _bizday.biz_day()
    month = str(request.query.get("month") or "")
    if not (len(month) == 7 and month[4] == "-" and (month[:4] + month[5:]).isdigit()
            and "2026-01" <= month <= today[:7] and 1 <= int(month[5:]) <= 12):
        month = today[:7]
    data = await op_tea.month(month, test=test)
    ops = [p for p in people if not p["senior"]]
    target = me
    if me["senior"]:
        # Тест-оператор один за всех: его чай — со всех тест-заказов.
        target = (None if test else
                  next((p for p in ops if p["name"] == str(request.query.get("op") or "").strip()), None))
        if target is None and not test:
            v = op_tea.summary(data, ops)
            if request.query.get("brief") == "1":
                return web.json_response({"who": who, "senior": True, "day": v["day"]},
                                         headers=CORS_HEADERS)
            return web.json_response({"who": who, "senior": True, **v}, headers=CORS_HEADERS)
    v = op_tea.person(data, target["name"] if target else None)
    if request.query.get("brief") == "1":
        return web.json_response({"who": who, "senior": me["senior"], "day": v["day"]},
                                 headers=CORS_HEADERS)
    of = target or me
    return web.json_response({
        "who": who, "senior": me["senior"], "of": of["name"],
        "codes": sorted(OFFICE_CODES.get(d, "") for d in of.get("districts") or []), **v},
        headers=CORS_HEADERS)


def setup(app):
    """Mount operator POS routes. Called from api_server.main()."""
    r = app.router
    r.add_route("OPTIONS", "/api/operator/driver-panic", _opt)
    r.add_post("/api/operator/driver-panic", handle_drv_panic)
    r.add_route("OPTIONS", "/api/operator/panic", _opt)
    r.add_post("/api/operator/panic", handle_op_panic)
    r.add_route("OPTIONS", "/api/operator/where", _opt)
    r.add_get("/api/operator/where", handle_where)
    r.add_route("OPTIONS", "/api/operator/shift", _opt)
    r.add_get("/api/operator/shift", handle_shift)
    r.add_route("OPTIONS", "/api/operator/shift/log", _opt)
    r.add_get("/api/operator/shift/log", handle_shift_log)
    r.add_route("OPTIONS", "/api/operator/tea", _opt)
    r.add_get("/api/operator/tea", handle_tea)
    r.add_route("OPTIONS", "/api/operator/shift/open", _opt)
    r.add_post("/api/operator/shift/open", handle_shift_open)
    r.add_route("OPTIONS", "/api/operator/shift/close", _opt)
    r.add_post("/api/operator/shift/close", handle_shift_close)
    r.add_route("OPTIONS", "/api/operator/shift/crew", _opt)
    r.add_post("/api/operator/shift/crew", handle_shift_crew)
    r.add_route("OPTIONS", "/api/operator/shift/reopen", _opt)
    r.add_post("/api/operator/shift/reopen", handle_shift_reopen)
    r.add_route("OPTIONS", "/api/operator/ping", _opt)
    r.add_get("/api/operator/ping", handle_ping)
    r.add_route("OPTIONS", "/api/operator/catalog", _opt)
    r.add_get("/api/operator/catalog", handle_catalog)
    r.add_route("OPTIONS", "/api/operator/queue", _opt)
    r.add_get("/api/operator/queue", handle_queue)
    r.add_route("OPTIONS", "/api/operator/orders/{oid}/accept", _opt)
    r.add_post("/api/operator/orders/{oid}/accept", handle_accept)
    r.add_route("OPTIONS", "/api/operator/orders/{oid}/decline", _opt)
    r.add_post("/api/operator/orders/{oid}/decline", handle_decline)
    r.add_route("OPTIONS", "/api/operator/orders/{oid}/one", _opt)
    r.add_get("/api/operator/orders/{oid}/one", handle_one)
    r.add_route("OPTIONS", "/api/operator/customer/{cid}", _opt)
    r.add_get("/api/operator/customer/{cid}", handle_customer)
    r.add_route("OPTIONS", "/api/operator/customer/{cid}/act", _opt)
    r.add_post("/api/operator/customer/{cid}/act", handle_customer_act)
    r.add_route("OPTIONS", "/api/operator/orders", _opt)
    r.add_get("/api/operator/orders", handle_list)
    for _p in ("/api/operator/close-request", "/api/operator/close-request/undo"):
        r.add_route("OPTIONS", _p, _opt)
    r.add_post("/api/operator/close-request", handle_close_decide)
    r.add_post("/api/operator/close-request/undo", handle_close_undo)
    for _p in ("/api/operator/stock/order", "/api/operator/stock/order/edit",
               "/api/operator/stock/order/reset", "/api/operator/stock/order/district",
               "/api/operator/stock/order/agree"):
        r.add_route("OPTIONS", _p, _opt)
    r.add_get("/api/operator/stock/order", handle_op_order)
    r.add_post("/api/operator/stock/order/edit", handle_op_order_edit)
    r.add_post("/api/operator/stock/order/reset", handle_op_order_reset)
    r.add_post("/api/operator/stock/order/district", handle_op_order_district)
    r.add_post("/api/operator/stock/order/agree", handle_op_order_agree)
    r.add_route("OPTIONS", "/api/operator/supply/open", _opt)
    r.add_get("/api/operator/supply/open", handle_op_supply_open)
    r.add_route("OPTIONS", "/api/operator/supply/{sid}/short", _opt)
    r.add_post("/api/operator/supply/{sid}/short", handle_op_supply_short)
    for _p in ("/api/operator/move/board", "/api/operator/move/live",
               "/api/operator/move/create", "/api/operator/move/cancel"):
        r.add_route("OPTIONS", _p, _opt)
    for _p, _h, _m in (("/api/operator/extra", handle_extra_list, "GET"),
                       ("/api/operator/extra/{sid}", handle_extra_one, "GET"),
                       ("/api/operator/extra/{sid}/lines", handle_extra_lines, "POST"),
                       ("/api/operator/extra/{sid}/buy", handle_extra_buy, "POST")):
        r.add_route("OPTIONS", _p, _opt)
        r.add_route(_m, _p, _h)
    r.add_route("OPTIONS", "/api/operator/day/board", _opt)
    r.add_get("/api/operator/day/board", handle_day_board)
    r.add_route("OPTIONS", "/api/operator/recon/fact", _opt)
    r.add_post("/api/operator/recon/fact", handle_recon_fact)
    r.add_route("OPTIONS", "/api/operator/recon/fix", _opt)
    r.add_post("/api/operator/recon/fix", handle_recon_fix)
    r.add_route("OPTIONS", "/api/operator/stock/board", _opt)
    r.add_get("/api/operator/stock/board", handle_stock_board)
    for _p in ("/api/operator/stock/norms", "/api/operator/stock/norm"):
        r.add_route("OPTIONS", _p, _opt)
    r.add_get("/api/operator/stock/norms", handle_op_norms)
    r.add_post("/api/operator/stock/norm", handle_op_norm_set)
    r.add_get("/api/operator/move/board", handle_move_board)
    r.add_get("/api/operator/move/live", handle_move_live)
    r.add_post("/api/operator/move/create", handle_move_create)
    r.add_post("/api/operator/move/cancel", handle_move_cancel)
    r.add_post("/api/operator/orders", handle_create)
    r.add_route("OPTIONS", "/api/operator/orders/{oid}", _opt)
    r.add_patch("/api/operator/orders/{oid}", handle_patch)
    r.add_route("OPTIONS", "/api/operator/orders/{oid}/cancel", _opt)
    r.add_post("/api/operator/orders/{oid}/cancel", handle_cancel)
    r.add_route("OPTIONS", "/api/operator/orders/{oid}/pay", _opt)
    r.add_post("/api/operator/orders/{oid}/pay", handle_pay)
    r.add_route("OPTIONS", "/api/operator/orders/{oid}/delivered", _opt)
    r.add_post("/api/operator/orders/{oid}/delivered", handle_delivered)
    r.add_route("OPTIONS", "/api/operator/orders/{oid}/undeliver", _opt)
    r.add_post("/api/operator/orders/{oid}/undeliver", handle_undeliver)
    r.add_route("OPTIONS", "/api/operator/feed", _opt)
    r.add_get("/api/operator/feed", handle_feed)
    r.add_route("OPTIONS", "/api/operator/orders/{oid}/driver-req", _opt)
    r.add_post("/api/operator/orders/{oid}/driver-req", handle_driver_req)
    r.add_route("OPTIONS", "/api/operator/orders/{oid}/chat", _opt)
    r.add_post("/api/operator/orders/{oid}/chat", handle_chat_send)
    r.add_route("OPTIONS", "/api/operator/driver-chats", _opt)
    r.add_get("/api/operator/driver-chats", handle_driver_chats)
    r.add_route("OPTIONS", "/api/operator/support", _opt)
    r.add_get("/api/operator/support", handle_support_list)
    r.add_route("OPTIONS", "/api/operator/support/thread", _opt)
    r.add_get("/api/operator/support/thread", handle_support_thread)
    r.add_route("OPTIONS", "/api/operator/support/send", _opt)
    r.add_post("/api/operator/support/send", handle_support_send)
    r.add_route("OPTIONS", "/api/operator/support/customers", _opt)
    r.add_get("/api/operator/support/customers", handle_support_customers)
    # Сколько устройств закреплено за операторами. Без этой строки «почему на
    # телефоне всё ещё спрашивают, кто я» проверяется только чужими руками.
    n = len(_staff_mod.OPERATOR_BY_ID)
    log.info(f"[pos] operator routes mounted · закреплённых устройств: {n}"
             + (" · " + ", ".join(sorted(set(_staff_mod.OPERATOR_BY_ID.values()))) if n else ""))
