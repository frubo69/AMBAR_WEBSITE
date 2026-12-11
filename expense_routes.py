"""
AMBAR — расходы по водителям.

Что считаем
-----------
Питание. Платят каждый день и всем, но по разным ставкам: вышел на смену — 80,
не вышел — 40. Ставка зависит от факта выхода, а факт выхода знает только
старший оператор, поэтому утро начинается с отметки «кто сегодня работает».

Пока водитель не отмечен, расход по нему НЕ начисляется. Это принципиально:
80 и 40 — разные деньги, и подставить любое из них «по умолчанию» значит
показать владельцу сумму, которой никто не подтверждал.

Плюс разовые траты — бензин, мойка, штраф — с обязательным комментарием: расход
без объяснения через неделю не отличить от ошибки ввода.

Чего здесь нет
--------------
Долгов. В бумажной таблице они лежали рядом с питанием, но долг — это не
расход: деньги не потрачены, они у клиента. Смешивать их в одной сумме значило
бы каждый день получать цифру, которая не отвечает ни на один вопрос.

Весь модуль под require_owner: доступ только владельцу и менеджерам.
"""
import calendar
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone

from aiohttp import web

import db
import backdate
import photos
import config_staff as staff
from owner_auth import require_owner, CORS_HEADERS

log = logging.getLogger("expenses")

DUBAI_TZ = timezone(timedelta(hours=4))
from bizday import SHIFT_START_HOUR      # граница суток одна на всю систему (bizday)


def _biz_day(ref: datetime = None) -> str:
    """Дата рабочих суток. Смена идёт с полудня, поэтому расход, записанный
    ночью, относится к уходящему дню и не расходится с выручкой."""
    ref = ref or datetime.now(DUBAI_TZ)
    anchor = ref.replace(hour=SHIFT_START_HOUR, minute=0, second=0, microsecond=0)
    return (ref if ref >= anchor else ref - timedelta(days=1)).strftime("%Y-%m-%d")


def _amount(v) -> int:
    """Сумма расхода в дирхамах. Копейки здесь не встречаются, а мусор из тела
    запроса не должен ронять сохранение."""
    try:
        return max(0, int(round(float(v))))
    except (TypeError, ValueError):
        return 0


def _status(e: dict) -> str:
    """Статус траты. Записи без поля — те, что вносил менеджер сам, до появления
    согласования: он их и вносил, значит они утверждены по факту."""
    return e.get("status") or "approved"


# ── за что именно ──────────────────────────────────────────────────────────
# «Доп. расход» одной строкой не отвечал ни на один вопрос, который задают
# через неделю: заправка это или чей-то долг, вернули мы или нам. Поэтому у
# траты есть вид, и каждый вид знает про себя две вещи.
#
# Чек. Заправку, мойку и парковку без снимка чека записать нельзя: это деньги,
# отданные на стороне, и единственное их доказательство — бумажка в руках.
# Остальные виды доказываются самим фактом: премию назначает владелец, охрану
# видно на въезде.
#
# Знак. «Нам вернули» — деньги, пришедшие обратно, и в расходе дня они стоят
# минусом. Иначе возврат увеличивал бы расход ровно так же, как трата.
EXTRA_KINDS = {
    "fuel":    {"t": "Заправка",     "receipt": True},
    "wash":    {"t": "Мойка",        "receipt": True},
    "parking": {"t": "Парковка",     "receipt": True},
    # Охране платят бутылкой или наличными — одно из двух (владелец, 14 сен
    # 2026), поэтому «как платили» у неё не спрашиваем: nopay.
    "guard":   {"t": "Охрана", "nopay": True},
    "kfc":     {"t": "KFC · премия"},
    # Порядок в конце списка — как просили: мы вернули, нам должны, и два со
    # знаком плюс — нам вернули и мы должны: это деньги, пришедшие к нам.
    # Возвраты и долги — всегда наличными из рук в руки, «как платили» у них не
    # спрашиваем (владелец, 20 сен 2026: «отсюда убери способы оплаты»).
    "we_gave": {"t": "Мы вернули", "nopay": True},
    # «Нам должны» — денег никто не платил, это недостача: nopay.
    "owed_us": {"t": "Нам должны", "nopay": True},
    "we_got":  {"t": "Нам вернули",  "plus": True, "nopay": True},
    "we_owe":  {"t": "Мы должны",    "plus": True, "nopay": True},
    # Бонус водителя за допродажу: 5% от цены позиций, которые он добавил к
    # заказу уже после того, как взял его (владелец, 17 сен 2026). Пишется
    # само при одобрении правки оператором и остаётся у водителя из наличных —
    # поэтому это расход дня, а не отдельная книга. Руками не заводится.
    "upsell":  {"t": "Бонус за допродажу", "auto": True, "nopay": True},
    # Аванс зарплаты (владелец, 20 сен 2026: «аванс зарплаты он сможет заполнять
    # сам в расходах, потому что берёт из тех денег, что у него на руках; ушло
    # на согласование старшему; если одобрил — у водителя правильно пишет,
    # сколько он отдаёт, а в зарплате пишется, что в следующем месяце он
    # получает меньше на сумму аванса»). Способ оплаты не спрашиваем: это всегда
    # наличные из выручки смены. Согласование ставит запись в ведомость.
    "advance": {"t": "Аванс зарплаты", "nopay": True},
    # И премию водитель тоже может взять наперёд (владелец, 20 сен 2026: «аванс
    # премия тоже — не тот, что KFC премия, просто премия»). Считается так же:
    # деньги вперёд, в ведомости удержание, в следующем месяце получит меньше;
    # отдельным видом — чтобы и водитель, и старший видели, за что брали.
    "advance_bonus": {"t": "Аванс премии", "nopay": True},
    # «Всё остальное» — последним: сначала то, что называется словом.
    # Раздел уже зовётся «Доп. расходы», и карточка «Доп. расход» внутри него
    # ничего не добавляла — владелец: «не доп расход, а что-то ещё».
    #
    # Чек тут по желанию, а не обязателен (владелец, 25 сен 2026: «чтобы сюда
    # можно было загружать чеки тоже»). Обязательным его делать нельзя: под
    # «что-то ещё» пишут и возвраты, и долги, где чека нет в природе, — а вот
    # у запчасти или у KFC он есть, и старшему его надо видеть. Поэтому
    # receipt_opt, а не receipt: плитка для снимка есть, но без него запись
    # всё равно уходит. MUST_RECEIPT в driver_routes смотрит только receipt.
    "other":   {"t": "Что-то ещё", "receipt_opt": True},
}


def _kind(e: dict) -> dict:
    return EXTRA_KINDS.get(str((e or {}).get("kind") or "other")) or EXTRA_KINDS["other"]


# Как платили (владелец, 18 сен 2026: «когда водитель заполняет расход,
# заставь его где-то выбрать, он заплатил наличными или безналичная оплата
# была»). Безналом — наличные водителя не тронуты: из «на руках», «к сдаче»
# и выручки дня такая трата не вычитается, а расходом дня остаётся. Записи
# без ответа (до 19 сен и из старого приложения) — наличные, как и были.
PAY_T = {"cash": "наличными", "card": "безналом"}


def is_card(e: dict) -> bool:
    return str((e or {}).get("pay") or "") == "card"


def asks_pay(kind: str) -> bool:
    return kind in EXTRA_KINDS and not EXTRA_KINDS[kind].get("nopay")


# Что водитель берёт вперёд из наличных смены: и зарплату, и премию. Считается
# одинаково — в ведомости удержание, в следующем месяце он получает меньше.
ADVANCE_KINDS = {"advance": "Аванс зарплаты", "advance_bonus": "В счёт премии"}


def is_bottle(e: dict) -> bool:
    """Охране отдали бутылку, а не деньги: у записи код с крышки. Со склада
    бутылка списана, а наличных водителя она не касалась — из того, что он
    сдаёт, её себестоимость не вычитается нигде (владелец, 3 окт 2026: за
    29.09 на Алгусесе приложение ждало на 86 меньше, чем должно)."""
    e = e or {}
    return str(e.get("kind") or "") == "guard" and bool(e.get("code") or e.get("bottle_id"))


def touches_cash(e: dict) -> bool:
    """Двигает ли запись наличные водителя. Безнал — нет. Авто-запись по
    заказу в долг — нет (nocash): денег по такому заказу никто не брал, он и
    так посчитан в выручке дня, а «сдать» от него не меняется. Бутылка охране —
    тоже нет: это товар, а не деньги."""
    return not is_card(e) and not bool((e or {}).get("nocash")) and not is_bottle(e)


async def note_debt_order(order: dict, who: str = "") -> bool:
    """Заказ в долг доставлен — пишем водителю «Нам должны» на сумму заказа и
    отправляем старшему (владелец, 20 сен 2026: «когда такой клиент заказывает,
    пусть автоматически заполняется „нам должны“ за этот заказ и отправляется
    старшему»). Запись ждёт решения старшего, как любой расход водителя, но
    наличных не трогает — nocash. Заказ «без оплаты» сюда не заходит вовсе:
    «эти деньги вообще никуда учитывать не надо»."""
    import bizday as _bizday
    oid = str((order or {}).get("order_id") or (order or {}).get("_id") or "")
    drv = str((order or {}).get("driver") or "").strip()
    total = _amount((order or {}).get("total"))
    # Только «в долг». «Без оплаты» — мимо учёта вовсе, тест-заказ — тем более.
    if str((order or {}).get("payment_method") or "").lower() != "debt":
        return False
    if (order or {}).get("test") or not (oid and drv and total > 0):
        return False
    day = _bizday.order_day(order) or _bizday.biz_day()
    имя = str((order or {}).get("customer_name") or "").strip()
    await db.add_driver_expense(day, drv, {
        "id": secrets.token_hex(6), "amount": total,
        "comment": f"#{oid}" + (f" · {имя}" if имя else "") + " · заказ в долг",
        "kind": "owed_us", "kind_t": EXTRA_KINDS["owed_us"]["t"], "plus": False,
        "auto": True, "nocash": True, "order": oid,
        "by": 0, "by_name": str(who or "").strip(), "status": "pending",
        "at": datetime.now(timezone.utc).isoformat()})
    log.info(f"[debt] «Нам должны» {total} AED водителю {drv} по заказу #{oid}")
    return True


async def drop_debt_order(order: dict) -> int:
    """Заказ отменили или отметили недоставленным — снимаем авто-запись."""
    import bizday as _bizday
    oid = str((order or {}).get("order_id") or (order or {}).get("_id") or "")
    drv = str((order or {}).get("driver") or "").strip()
    if not (oid and drv):
        return 0
    day = _bizday.order_day(order) or _bizday.biz_day()
    return await db.driver_expense_pull_order(day, drv, oid, "owed_us")


def _signed(e: dict) -> int:
    """Сумма траты со знаком: возврат уменьшает расход дня, а не увеличивает."""
    a = _amount((e or {}).get("amount"))
    return -a if _kind(e).get("plus") else a


def _day_row(d: dict, saved: dict) -> dict:
    """Строка водителя за день: отметка, питание и разовые траты.

    В сумму дня идёт только утверждённое. Трата, которую водитель прислал сам,
    ждёт менеджера: иначе водитель назначал бы себе деньги, а владелец видел бы
    расход, которого никто не одобрял."""
    working = (saved or {}).get("working")
    extras = list((saved or {}).get("extras") or [])
    meal = staff.meal_of(saved)
    # бутылка охране — не деньги: в сумму дня не идёт, в списке остаётся
    extra_sum = sum(_signed(e) for e in extras if _status(e) == "approved" and not is_bottle(e))
    # безналом (владелец, 21 окт 2026: «добавь общую сумму расходов по карте»)
    card_sum = sum(_signed(e) for e in extras if _status(e) == "approved" and not is_bottle(e) and is_card(e))
    # Ждёт решения — всё, что ждёт, бутылка в том числе: это сумма записей, по
    # которым старший ещё не ответил, а не деньги дня. Без бутылки карточка
    # писала «1 расход ждёт решения · 0 AED», хотя у записи ниже стояла её
    # закупочная цена (владелец, 10 ноя 2026: «почему пишет 0, хотя по факту 71»).
    pending = sum(_signed(e) for e in extras if _status(e) == "pending")
    return {
        **d,
        "working": working,                 # None — ещё не отмечали
        # День ученика (trainee.py): питание 40, выключается на странице ученика.
        "trainee": bool((saved or {}).get("trainee")),
        "mentor": str((saved or {}).get("mentor") or "") if (saved or {}).get("trainee") else "",
        "meal_off": bool((saved or {}).get("trainee") and (saved or {}).get("meal_off")),
        "meal": meal,
        "extras": extras,
        "extra_sum": extra_sum,
        "card_sum": card_sum,
        "pending_sum": pending,
        "pending_count": sum(1 for e in extras if _status(e) == "pending"),
        "total": meal + extra_sum,
    }


def _totals(rows: list) -> dict:
    """Итоги дня. Деньги — по всем строкам, вместе с питанием учеников; счёт
    «на смене / дома / отмечено» — только по водителям: день ученика
    (trainee.py) не «дома» и не «на смене», и отмечать его не надо."""
    out = _totals_of(rows)
    водители = [r for r in rows if not r.get("trainee")]
    out.update(working=sum(1 for r in водители if r["working"] is True),
               off=sum(1 for r in водители if r["working"] is False),
               marked=sum(1 for r in водители if r["working"] is not None),
               total_drivers=len(водители),
               trainees=sum(1 for r in rows if r.get("trainee") and r["meal"]))
    return out


def _totals_of(rows: list) -> dict:
    marked = [r for r in rows if r["working"] is not None]
    return {
        "meal":     sum(r["meal"] for r in rows),
        "extra":    sum(r["extra_sum"] for r in rows),
        "card":     sum(r.get("card_sum") or 0 for r in rows),
        "all":      sum(r["total"] for r in rows),
        "pending":  sum(r["pending_sum"] for r in rows),
        "pending_count": sum(r["pending_count"] for r in rows),
        "working":  sum(1 for r in rows if r["working"] is True),
        "off":      sum(1 for r in rows if r["working"] is False),
        "marked":   len(marked),
        "total_drivers": len(rows),
    }


async def _held(day_from: str, day_to: str = "") -> list:
    """Удержания за период: с кого, сколько и за что.

    Удержание — это не расход компании, а его противоположность: деньги
    вернутся из зарплаты. Поэтому в сумму расходов оно не идёт и стоит
    отдельной строкой — иначе один и тот же бой уменьшал бы расход, которого
    он не уменьшал, а просто перекладывал с компании на человека.

    Днём считаем день самого списания, а не день решения: разбили в среду,
    решили в пятницу — это среда, и в отчёте за среду оно и должно стоять."""
    rows = await db.writeoff_list(limit=1000)
    out = {}
    for r in rows:
        c = r.get("comp") or {}
        if not int(c.get("amount") or 0) or (r.get("state") or "ok") != "ok":
            continue
        d = str(r.get("day") or "")
        if d < day_from or (day_to and d > day_to):
            continue
        # Раскладка по людям, если виноватых несколько: каждому — его доля.
        for part in (c.get("split") or [{"who": c.get("who") or "", "amount": c.get("amount")}]):
            who = part.get("who") or ""
            amount = int(part.get("amount") or 0)
            if not amount:
                continue
            h = out.setdefault(who, {"who": who, "amount": 0, "n": 0, "items": []})
            h["amount"] += amount
            h["n"] += 1
            if len(h["items"]) < 12:
                h["items"].append({
                    "id": r.get("_id"), "day": d, "amount": amount,
                    "name": r.get("name", "") or r.get("item", ""),
                    # У пива бывает полкоробки: int() показывал её нулём.
                    "qty": db._qn(r.get("qty") or 0), "kind": r.get("kind", ""),
                    "note": c.get("note", ""), "by": r.get("by", "")})
    return sorted(out.values(), key=lambda x: -x["amount"])


def _office_code(oid: str) -> str:
    from config_offices import OFFICE_CODES
    return OFFICE_CODES.get(oid, "")


def _trainee_rows(saved: dict) -> list:
    """Ученики дня — строками «Расходов» (trainee.py): у кого на этот день есть
    запись ученика. Район — из самой записи; водитель, который в тот день ещё
    был учеником, стоит здесь, а не среди водителей."""
    from config_offices import OFFICE_CODES, OFFICE_NAMES
    out = []
    for name in sorted(str(n or "") for n, r in saved.items() if r.get("trainee")):
        oid = str(saved[name].get("district") or "")
        out.append(_day_row({"id": "tr-" + name, "name": name, "district": oid,
                             "district_code": OFFICE_CODES.get(oid, ""),
                             "district_name": OFFICE_NAMES.get(oid, oid), "operator": ""}, saved[name]))
    return out


@require_owner
async def handle_day(request):
    """GET /api/owner/expenses?day= — расходы за день по каждому водителю."""
    day = (request.query.get("day") or "").strip() or _biz_day()
    saved = {r.get("driver"): r for r in await db.get_driver_days(day)}
    # Улетевших в расходах смены нет вовсе (владелец, 24 сен 2026: «в расходы
    # смены его даже включать не надо»): питания за день у него нет, а строка
    # с нулями только путает — «кто на месте, кто нет».
    rows = [_day_row(d, saved.get(d["name"])) for d in staff.drivers()
            if not (saved.get(d["name"]) or {}).get("trainee")]
    rows += _trainee_rows(saved)
    held = await _held(day, day)
    return web.json_response({
        "day": day,
        "today": _biz_day(),
        "rates": {"working": staff.MEAL_WORKING, "off": staff.MEAL_OFF},
        "drivers": rows,
        "totals": _totals(rows),
        "held": held,
        "held_total": sum(h["amount"] for h in held),
    }, headers=CORS_HEADERS)


@require_owner
async def handle_working(request):
    """POST /api/owner/expenses/working — отметить выход. body: {day?, driver, working}

    working: true — вышел, false — не вышел, null — снять отметку (ошиблись)."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    driver = str(body.get("driver") or "").strip()
    if driver not in {d["name"] for d in staff.all_drivers()}:
        return web.json_response({"error": "unknown_driver"}, status=400, headers=CORS_HEADERS)
    day = str(body.get("day") or "").strip() or _biz_day()
    w = body.get("working")
    working = None if w is None else bool(w)
    # В этот день человек был учеником (trainee.py): «на смене / дома» ему не
    # ставят — его питание выключают и возвращают на странице ученика.
    if ((await db.get_driver_day(day, driver)) or {}).get("trainee"):
        return web.json_response({"error": "trainee_day"}, status=409, headers=CORS_HEADERS)

    await db.save_driver_day(day, driver, {
        "working": working,
        "marked_by": request["owner_id"],
        "marked_at": datetime.now(timezone.utc).isoformat(),
    })
    log.info(f"[expenses] {day} {driver}: работает={working}")
    await backdate.notify(day, str(body.get("as") or ""), "отметка водителя",
                          f"{driver} — " + ("вышел" if working is True
                                            else "дома" if working is False else "отметка снята"))
    saved = await db.get_driver_day(day, driver)
    base = next(d for d in staff.all_drivers() if d["name"] == driver)
    return web.json_response({"ok": True, "driver": _day_row(base, saved)},
                             headers=CORS_HEADERS)


@require_owner
async def handle_extra_add(request):
    """POST /api/owner/expenses/extra — разовая трата.
    body: {day?, driver, amount, comment, kind?, photo?}"""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    driver = str(body.get("driver") or "").strip()
    if driver not in {d["name"] for d in staff.all_drivers()}:
        return web.json_response({"error": "unknown_driver"}, status=400, headers=CORS_HEADERS)
    amount = _amount(body.get("amount"))
    comment = str(body.get("comment") or "").strip()[:200]
    day = str(body.get("day") or "").strip() or _biz_day()

    kid = str(body.get("kind") or "other").strip()
    if kid not in EXTRA_KINDS:
        kid = "other"
    вид = EXTRA_KINDS[kid]
    if вид.get("auto"):
        return web.json_response({"error": "auto_only", "kind": kid}, status=400, headers=CORS_HEADERS)
    # Охрана — единственный расход, где платят не деньгами, а бутылкой. Сумму
    # тут не спрашиваем ни у кого: код с крышки знает, что это за бутылка и
    # сколько за неё отдали при закупке — тот же путь, что у водителя.
    бутылка = None
    if kid == "guard":
        # Либо бутылка по коду, либо наличные суммой — как у водителя.
        from driver_routes import _guard_bottle
        code = str(body.get("code") or "").strip()
        if code:
            бутылка, беда = await _guard_bottle(code)
            if беда:
                return web.json_response({"error": беда}, status=400, headers=CORS_HEADERS)
            amount = бутылка["cost"]
    # Без суммы записывать нечего, без комментария — незачем: через неделю такой
    # расход не отличить от опечатки.
    if (amount <= 0 and бутылка is None) or not comment:
        return web.json_response({"error": "amount_and_comment_required"},
                                 status=400, headers=CORS_HEADERS)
    # Чек — не формальность: заправку, мойку и парковку оплачивают на стороне,
    # и снимок бумажки — единственное, чем такая трата подтверждается. Без него
    # запись не принимаем вовсе, а не «принимаем и помечаем».
    # Чек — не формальность, но и не повод потерять запись: сначала разбираем
    # кадр, и если он битый или тяжёлый — говорим об этом отдельно от «нет чека
    # вовсе». Две разные беды с одним словом лечат по-разному.
    photo, беда = photos.decode(body.get("photo"))
    if беда:
        return web.json_response({"error": беда, "kind": kid},
                                 status=400, headers=CORS_HEADERS)
    # Старший может записать трату без чека — осознанно, ответив в окне
    # (force). Запись помечается «без чека», чтобы в истории это было видно.
    # У водителя такого пути нет: его маршрут (driver_routes) без снимка не
    # принимает.
    force = bool(body.get("force"))
    if вид.get("receipt") and not photo and not force:
        return web.json_response({"error": "no_photo", "kind": kid},
                                 status=400, headers=CORS_HEADERS)

    item = {"id": secrets.token_hex(6), "amount": amount, "comment": comment,
            "kind": kid, "kind_t": вид["t"], "plus": bool(вид.get("plus")),
            "by": request["owner_id"], "status": "approved",
            "at": datetime.now(timezone.utc).isoformat()}
    if вид.get("receipt") and not photo:
        item["no_receipt"] = True
    if бутылка:
        item.update(бутылка["item"])
    if photo:
        # Сам снимок лежит отдельно: строку расхода читают часто, а картинку
        # смотрят раз, и таскать по сети мегабайт ради строки незачем.
        thumb = photos.thumb(body.get("thumb"))
        try:
            await db.expense_photo_set(item["id"], photo, thumb)
            item["photo"] = True
            item["thumb"] = thumb
        except Exception as e:                   # noqa: BLE001
            log.warning(f"[expenses] снимок чека не сохранён: {e}")
    await db.add_driver_expense(day, driver, item)
    # Записал старший — расход уже согласован, и бутылка уходит со склада
    # сразу, тем же списанием, что и при решении по заявке водителя.
    if бутылка:
        await _guard_bottle_gone(item, day, driver, request["owner_id"])
    знак = "−" if вид.get("plus") else "+"
    log.info(f"[expenses] {day} {driver}: {знак}{amount} AED — {вид['t']}: {comment}")
    await backdate.notify(day, str(body.get("as") or ""), "доп. расход добавлен",
                          f"{driver} — {amount} AED, {вид['t']}: {comment}")
    saved = await db.get_driver_day(day, driver)
    base = next(d for d in staff.all_drivers() if d["name"] == driver)
    return web.json_response({"ok": True, "item": item, "driver": _day_row(base, saved)},
                             headers=CORS_HEADERS)


# ── финансы: долги и удержания по людям ──────────────────────────────────
# Кто кому должен — считается, а не ведётся: из согласованных записей
# «нам должны / нам вернули / мы должны / мы вернули» по водителям и из
# удержаний по списаниям, где виновным может быть и оператор. Роль человека
# — из штатного расписания.
@require_owner
async def handle_debts(request):
    people: dict = {}

    def P(name: str) -> dict:
        return people.setdefault(name, {"name": name, "they": 0, "we": 0, "items": []})

    try:
        days = await db.get_driver_days_range("2000-01-01", "2999-12-31")
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[finance] дни водителей не прочитались: {e}")
        days = []
    for d in days:
        drv = str(d.get("driver") or "").strip()
        if not drv:
            continue
        for e in d.get("extras") or []:
            if _status(e) != "approved":
                continue
            k = str(e.get("kind") or "")
            a = _amount(e.get("amount"))
            if not a or k not in ("owed_us", "we_got", "we_owe", "we_gave"):
                continue
            row = P(drv)
            if k == "owed_us":   row["they"] += a
            elif k == "we_got":  row["they"] -= a
            elif k == "we_owe":  row["we"] += a
            else:                row["we"] -= a
            row["items"].append({"day": d.get("day") or "", "kind": k,
                                 "t": EXTRA_KINDS[k]["t"], "amount": a,
                                 "comment": str(e.get("comment") or "")[:120]})
    try:
        wos = await db.writeoff_list(state="ok", limit=3000)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[finance] списания не прочитались: {e}")
        wos = []
    for w in wos:
        c = w.get("comp") or {}
        if not c.get("amount"):
            continue
        # Виноватых несколько — долг у каждого свой, а не общий на всех.
        for part in (c.get("split") or [{"who": c.get("who"), "amount": c.get("amount")}]):
            who = str(part.get("who") or "").strip()
            a = _amount(part.get("amount"))
            if not who or not a:
                continue
            row = P(who)
            row["they"] += a
            row["items"].append({"day": w.get("day") or "", "kind": "comp", "t": "Удержание",
                                 "amount": a,
                                 "comment": f"{w.get('name') or ''} × {w.get('qty') or 1}"
                                            + (f" · {c.get('note')}" if c.get("note") else "")})

    seniors = {x["name"] for x in (staff.SENIOR_OPERATORS or [])}
    operators = {(d.get("operator") or "").strip() for d in staff.DISTRICT_STAFF} - seniors
    drivers = set(staff.all_driver_names())
    def role(n: str) -> str:
        if n in seniors: return "senior"
        if n in operators: return "operator"
        if n in drivers: return "driver"
        return "other"
    rows = []
    for r in people.values():
        r["items"].sort(key=lambda x: x["day"], reverse=True)
        r["net"] = r["they"] - r["we"]
        r["role"] = role(r["name"])
        if r["they"] or r["we"]:
            rows.append(r)
    rows.sort(key=lambda r: (-abs(r["net"]), r["name"]))
    return web.json_response({
        "people": rows,
        "they": sum(max(0, r["net"]) for r in rows),
        "we": sum(max(0, -r["net"]) for r in rows),
    }, headers=CORS_HEADERS)


@require_owner
async def handle_bottle_look(request):
    """GET /api/owner/bottle?code=… — что за бутылка под кодом и почём.

    Тот же ответ, что получает водитель у камеры: узнать «эта уже продана»
    надо, пока бутылка в руке, а не после записи расхода."""
    from driver_routes import _guard_bottle, GUARD_SAY
    б, беда = await _guard_bottle(request.query.get("code"))
    if беда:
        return web.json_response({"ok": False, "verdict": беда,
                                  "say": GUARD_SAY.get(беда, "не наша бутылка")},
                                 headers=CORS_HEADERS)
    return web.json_response({"ok": True, "cost": б["cost"], **б["item"]},
                             headers=CORS_HEADERS)


@require_owner
async def handle_extra_del(request):
    """DELETE /api/owner/expenses/extra/{item_id}?day=&driver="""
    item_id = (request.match_info.get("item_id") or "").strip()
    day = (request.query.get("day") or "").strip() or _biz_day()
    driver = (request.query.get("driver") or "").strip()
    # Стёрли запись — если это был согласованный аванс, он уходит и из ведомости.
    старое = await db.get_driver_day(day, driver) or {}
    было = next((e for e in (старое.get("extras") or []) if e.get("id") == item_id), None)
    if было:
        await advance_drop(day, driver, было)
        await hands_salary_drop(было)
    ok = await db.del_driver_expense(day, driver, item_id)
    if not ok:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    await db.expense_photo_del(item_id)
    await db.expense_photo_del(item_id + ":car")      # у мойки — и машина
    await backdate.notify(day, (request.query.get("as") or ""),
                          "доп. расход убран", driver)
    saved = await db.get_driver_day(day, driver)
    base = next((d for d in staff.all_drivers() if d["name"] == driver), None)
    return web.json_response(
        {"ok": True, "driver": _day_row(base, saved) if base else None},
        headers=CORS_HEADERS)


@require_owner
async def handle_extra_decide(request):
    """POST /api/owner/expenses/extra/{item_id}/{action} — принять или отклонить.

    Отклонённая трата не удаляется: водитель должен видеть, что его просьбу
    рассмотрели и отказали, иначе он пришлёт её ещё раз."""
    item_id = (request.match_info.get("item_id") or "").strip()
    action = (request.match_info.get("action") or "").strip()
    if action not in ("approve", "reject"):
        return web.json_response({"error": "bad_action"}, status=400, headers=CORS_HEADERS)
    try:
        body = await request.json()
    except Exception:
        body = {}
    day = str(body.get("day") or "").strip() or _biz_day()
    driver = str(body.get("driver") or "").strip()
    # Причина отказа — по желанию: водитель увидит её у записи.
    note = str(body.get("note") or "").strip()[:200] if action == "reject" else ""

    ok = await db.set_driver_expense_status(
        day, driver, item_id,
        "approved" if action == "approve" else "rejected",
        request["owner_id"], note)
    if not ok:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    log.info(f"[expenses] {day} {driver}: расход {item_id} — {action}"
             + (f" · {note}" if note else ""))
    await backdate.notify(day, str(body.get("as") or ""),
                          "решение по расходу водителя",
                          f"{driver} — " + ("принят" if action == "approve" else "отклонён"))

    saved = await db.get_driver_day(day, driver)
    # Бутылка охране уходит со склада здесь, а не в момент, когда её отдали:
    # до решения владельца это заявление водителя, а не факт — то же правило,
    # что у списаний. Пишем в две книги сразу: реестр кодов помечает бутылку
    # ушедшей, журнал списаний вычитает её там, где счёт идёт от пересчёта.
    # Одна книга без другой ломает остаток.
    item = next((e for e in (saved or {}).get("extras", []) if e.get("id") == item_id), None)
    if action == "approve":
        await _guard_bottle_gone(item, day, driver, request["owner_id"])
        # Аванс зарплаты: согласовали — он сразу в ведомости, и в следующем
        # месяце водитель получит меньше ровно на эту сумму.
        await advance_apply(day, driver, item or {}, str(body.get("as") or ""))
    else:
        await advance_drop(day, driver, item or {})
        await hands_salary_drop(item or {})
        # Отклонённый расход, который прислал сам водитель, — на решение по
        # штрафу (fines_auto; сумма из правил, ноль там — не предлагать).
        if (item or {}).get("by_driver"):
            try:
                import fines_auto
                вид = (EXTRA_KINDS.get(str(item.get("kind") or "")) or {}).get("t") or item.get("comment") or "расход"
                await fines_auto.propose(
                    "exp_rejected", driver, (item or {}).get("district") or "", day,
                    f"{вид} {int(float(item.get('amount') or 0))} AED" + (f" · {note}" if note else ""),
                    key=item_id, ref={"expense": item_id, "day": day})
            except Exception as e:                           # noqa: BLE001
                log.warning(f"[expenses] штраф на решение не предложен: {e}")

    base = next((d for d in staff.all_drivers() if d["name"] == driver), None)
    item = next((e for e in (saved or {}).get("extras", []) if e.get("id") == item_id), None)
    await _tell_driver(driver, item, action == "approve", note)

    return web.json_response(
        {"ok": True, "driver": _day_row(base, saved) if base else None},
        headers=CORS_HEADERS)


async def advance_apply(day: str, driver: str, item: dict, who: str = "") -> str:
    """Согласованный «Аванс зарплаты» — в ведомость (владелец, 20 сен 2026:
    «если старший одобрил, то у водителя правильно пишет, сколько денег он
    отдаёт, а в его зарплате пишется, что в следующем месяце он получает
    меньше на сумму аванса»).

    Деньги водитель взял из наличных смены, а не из фонда, — поэтому расхода
    фонда (fin_entry) здесь нет: сейф просто получил на эту сумму меньше, и
    расходом дня она уже стала сама, как любая согласованная трата. В ведомости
    это обычный аванс «часть зарплаты» с пометкой src=driver."""
    import finance_pay as pay
    вид = str(item.get("kind") or "")
    if вид not in ADVANCE_KINDS or item.get("pay_item"):
        return ""
    amount = _amount(item.get("amount"))
    if amount <= 0:
        return ""
    # Пустой комментарий приложение заполняет названием вида — в ведомости оно
    # ни о чём не говорит, там и так написано, что это аванс.
    коммент = str(item.get("comment") or "").strip()
    if коммент == EXTRA_KINDS.get(вид, {}).get("t"):
        коммент = ""
    iid = secrets.token_hex(5)
    await db.fin_pay_item_add({
        "_id": iid, "name": driver, "kind": "advance", "amount": amount,
        "per_month": 0, "from": day[:7], "day": day, "mode": "part",
        "note": ((ADVANCE_KINDS[вид] + " · " if вид != "advance" else "")
                 + (коммент or "из наличных смены"))[:80],
        "entry": "", "src": "driver", "extra": item.get("id") or "",
        "by": who, "at": datetime.now(timezone.utc)})
    await db.set_driver_expense_fields(day, driver, item.get("id") or "", {"pay_item": iid})
    try:
        import pay_notify as _pn
        await _pn.tell_safe(driver, _pn.added({"name": driver, "kind": "advance", "amount": amount,
                                               "mode": "part", "from": day[:7], "day": day}, who))
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[expenses] аванс: сообщение водителю не ушло: {e}")
    log.info(f"[expenses] аванс {amount} AED водителю {driver} — в ведомость {iid}")
    return iid


async def hands_salary_drop(item: dict) -> bool:
    """Запись расхода — вычет зарплаты из наличных смены (salary_of): её
    стёрли или отклонили — зарплата в ведомости без вычета стоять не может,
    запись выплаты уходит из книги (владелец, 3 окт 2026)."""
    eid = str((item or {}).get("salary_of") or "")
    if not eid:
        return False
    try:
        old = await db.fin_entry_get(eid)
        if old:
            await db.fin_entry_del(eid)
            import finance_routes as _fin
            await _fin._touch(str(old.get("day") or "")[:7] or _biz_day()[:7])
            log.info(f"[expenses] вычет зарплаты {eid} снят — выплата убрана из книги")
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[expenses] выплата {eid} не убрана: {e}")
        return False
    return True


async def advance_drop(day: str, driver: str, item: dict) -> bool:
    """Отказали или стёрли запись — аванс из ведомости уходит."""
    iid = str((item or {}).get("pay_item") or "")
    if not iid:
        return False
    try:
        await db.fin_pay_item_del(iid)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[expenses] аванс {iid} не снят: {e}")
        return False
    await db.set_driver_expense_fields(day, driver, (item or {}).get("id") or "", {"pay_item": ""})
    log.info(f"[expenses] аванс {iid} снят: запись водителя {driver} отменена")
    return True


async def _tell_driver(driver: str, item: dict | None, approved: bool, note: str = ""):
    """Водителю — короткий ответ в его бот: он ждёт решения, а не молчания."""
    try:
        tid = staff.DRIVER_IDS.get(driver)
        if item and tid:
            from api_server import tg_send
            import os as _os
            verdict = "принят" if approved else "отклонён"
            text = f"Расход {item.get('amount')} AED ({item.get('comment','')}) — {verdict}."
            if note and not approved:
                text += f"\n{note}"
            await tg_send(_os.getenv("DRIVER_BOT_TOKEN", ""), tid, text, parse_mode=None)
    except Exception as e:
        log.warning(f"[expenses] ответ водителю: {e}")


@require_owner
async def handle_extra_photo_verdict(request):
    """POST /api/owner/expenses/extra/{item_id}/photo — ответ по одному снимку.

    body {day, driver, which: car|receipt, verdict: ok|no, note?, as}

    У мойки два снимка, и решают по каждому: машина может быть в порядке, а
    чек — нет. Статус записи складывается из ответов: хоть один отклонён —
    отклонена; все приняты — принята. Причина у отказа — по желанию."""
    item_id = (request.match_info.get("item_id") or "").strip()
    try:
        body = await request.json()
    except Exception:
        body = {}
    which = str(body.get("which") or "").strip()
    verdict = str(body.get("verdict") or "").strip()
    if which not in ("car", "receipt") or verdict not in ("ok", "no"):
        return web.json_response({"error": "bad_args"}, status=400, headers=CORS_HEADERS)
    day = str(body.get("day") or "").strip() or _biz_day()
    driver = str(body.get("driver") or "").strip()
    note = str(body.get("note") or "").strip()[:200] if verdict == "no" else ""
    before = next((e for e in ((await db.get_driver_day(day, driver)) or {}).get("extras", [])
                   if e.get("id") == item_id), None)
    item = await db.set_driver_expense_photo_verdict(day, driver, item_id, which, verdict,
                                                     note, request["owner_id"])
    if not item:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    log.info(f"[expenses] {day} {driver}: снимок {which} у {item_id} — {verdict}"
             + (f" · {note}" if note else ""))
    status = item.get("status")
    was = (before or {}).get("status") or "pending"
    if status != was and status in ("approved", "rejected"):
        await backdate.notify(day, str(body.get("as") or ""),
                              "решение по расходу водителя",
                              f"{driver} — " + ("принят" if status == "approved" else "отклонён"))
        saved = await db.get_driver_day(day, driver)
        if status == "approved":
            await _guard_bottle_gone(item, day, driver, request["owner_id"])
        причины = " · ".join(x for x in (item.get("car_note"), item.get("photo_note")) if x)
        await _tell_driver(driver, item, status == "approved", причины)
    saved = await db.get_driver_day(day, driver)
    base = next((d for d in staff.all_drivers() if d["name"] == driver), None)
    return web.json_response(
        {"ok": True, "status": status, "driver": _day_row(base, saved) if base else None},
        headers=CORS_HEADERS)


@require_owner
async def handle_period(request):
    """GET /api/owner/expenses/period?days=30 — сводка по дням и по людям.

    Один день отвечает «сколько потратили сегодня». Ряд дней отвечает на вопрос
    поинтереснее: у кого разовых трат больше и растут ли они."""
    try:
        days = max(1, min(180, int(request.query.get("days", "30"))))
    except ValueError:
        days = 30
    today = _biz_day()
    start = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    rows = await db.get_driver_days_range(start, today)

    by_day, by_driver = {}, {}
    for r in rows:
        working = r.get("working")
        meal = staff.meal_of(r)
        extra = sum(_amount(e.get("amount")) for e in (r.get("extras") or [])
                    if _status(e) == "approved")
        d = by_day.setdefault(r.get("day", ""), {"day": r.get("day", ""), "meal": 0, "extra": 0, "working": 0})
        d["meal"] += meal; d["extra"] += extra; d["working"] += 1 if working is True else 0
        p = by_driver.setdefault(r.get("driver", ""), {"driver": r.get("driver", ""),
                                                       "meal": 0, "extra": 0, "shifts": 0, "items": 0})
        p["meal"] += meal; p["extra"] += extra
        p["shifts"] += 1 if working is True else 0
        p["items"] += len(r.get("extras") or [])

    days_list = sorted(by_day.values(), key=lambda x: x["day"], reverse=True)
    people = sorted(by_driver.values(), key=lambda x: -(x["meal"] + x["extra"]))
    held = await _held(start, today)
    return web.json_response({
        "from": start, "to": today, "days": days,
        "by_day": days_list, "by_driver": people,
        "held": held,
        "held_total": sum(h["amount"] for h in held),
        "total_meal": sum(d["meal"] for d in days_list),
        "total_extra": sum(d["extra"] for d in days_list),
        "total": sum(d["meal"] + d["extra"] for d in days_list),
    }, headers=CORS_HEADERS)


# ── лента месяца (владелец, 4 ноя 2026) ────────────────────────────────────
# «Хочу, чтобы в расходах были фильтры по водителям и/или категориям, по типу
# охрана, парковка, чтобы можно было конкретно смотреть, кто сколько потратил
# за месяц… если фильтр бензин — показывается только история расхода на
# бензин, если водитель — водителя, а если и водитель, и бензин — конкретно
# расход этого водителя на бензин… и посмотреть так же подробно, когда расход
# был совершён, согласован он или отклонён».
#
# Сервер отдаёт месяц целиком одной лентой, фильтрует приложение: записей за
# месяц сотни, а не тысячи, и каждое касание фильтра не должно ходить в сеть.
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _month_item(e: dict, day: str, driver: str, district: str) -> dict:
    """Разовая трата строкой ленты месяца. Без снимков: их миниатюры весят
    больше всего остального вместе взятого, а сам снимок просмотр подтянет по
    id. Зато со всем, по чему трату судят: когда подана и правлена, когда и
    как решена, чем платили, есть ли чек и что по нему сказали.

    money — идёт ли запись в расходы месяца тем же правилом, что в книге
    (finance_routes._spend): утверждена, не бутылка охране (это товар), не
    заказ в долг (деньги у клиента) и не зарплата из выручки на руках (она в
    фонде «зарплата», а не в расходах водителя)."""
    st = _status(e)
    k = _kind(e)
    goods, nocash, salary = is_bottle(e), bool(e.get("nocash")), bool(e.get("salary_of"))
    return {
        "id": str(e.get("id") or ""), "day": day, "driver": driver,
        "district": str(e.get("district") or district or ""),
        "kind": str(e.get("kind") or "other"), "kind_t": str(e.get("kind_t") or k["t"]),
        "amount": _amount(e.get("amount")), "signed": _signed(e), "plus": bool(k.get("plus")),
        "status": st,
        "at": str(e.get("at") or ""), "edited_at": str(e.get("edited_at") or ""),
        "decided_at": str(e.get("decided_at") or ""), "decided_note": str(e.get("decided_note") or ""),
        "by_driver": bool(e.get("by_driver")), "auto": bool(e.get("auto")),
        "pay": str(e.get("pay") or ""), "card": is_card(e),
        "no_receipt": bool(e.get("no_receipt")),
        "photo": bool(e.get("photo") or e.get("thumb")),
        "car_photo": bool(e.get("car_photo") or e.get("car_thumb")),
        "photo_ok": e.get("photo_ok") or None, "car_ok": e.get("car_ok") or None,
        "photo_note": str(e.get("photo_note") or ""), "car_note": str(e.get("car_note") or ""),
        "bottle": str(e.get("bottle") or ""), "goods": goods, "nocash": nocash, "salary": salary,
        "comment": str(e.get("comment") or ""),
        "money": st == "approved" and not (goods or nocash or salary),
    }


def month_items(rows: list, home: dict) -> list:
    """Лента месяца: питание каждого отмеченного дня и каждая разовая трата,
    новые сверху. Питание — отдельным видом meal: строка на человека в день,
    чтобы «кто сколько потратил» сходилось с книгой и по нему."""
    out = []
    for r in rows:
        day, drv = str(r.get("day") or ""), str(r.get("driver") or "")
        # у ученика район — в самой записи дня (config_staff.row_district)
        dist = staff.row_district(r, home)
        meal = staff.meal_of(r)
        if meal:
            out.append({"id": f"meal:{day}:{drv}", "day": day, "driver": drv, "district": dist,
                        "kind": "meal", "kind_t": "Питание", "amount": meal, "signed": meal,
                        "status": "approved", "money": True, "at": "",
                        "working": r.get("working"), "trainee": bool(r.get("trainee"))})
        for e in (r.get("extras") or []):
            out.append(_month_item(e, day, drv, dist))
    out.sort(key=lambda i: (i["day"], i["at"]), reverse=True)
    return out


@require_owner
async def handle_month(request):
    """GET /api/owner/expenses/month?month=YYYY-MM — расходы водителей за
    месяц одной лентой, с людьми и видами для фильтров.

    Суммы — тем же правилом, что расходы водителей в книге месяца: total
    сходится с суммой _spend по дням, extra — то же без питания, card —
    утверждённое безналом, pending — ждущее решения (кроме бутылки охране),
    как в расходах дня."""
    month = (request.query.get("month") or "").strip()
    if not MONTH_RE.match(month):
        month = _biz_day()[:7]
    y, m = int(month[:4]), int(month[5:7])
    start, end = f"{month}-01", f"{month}-{calendar.monthrange(y, m)[1]:02d}"
    rows = await db.get_driver_days_range(start, end)
    roster = staff.all_drivers()
    home = {d["name"]: d.get("district") or "" for d in roster}
    items = month_items(rows, home)
    # Люди — по реестру, в порядке районов, уехавшие тоже: за отработанные
    # смены расходы были. Кого в реестре нет вовсе — следом, по записям.
    drivers = [{"name": d["name"], "district": d.get("district") or "",
                "district_code": d.get("district_code") or "",
                "district_name": d.get("district_name") or "",
                "away": bool(d.get("away"))} for d in roster]
    seen = {d["name"] for d in drivers}
    # ученик месяца (trainee.py) в реестре не стоит, но он не уехавший: своей отметкой
    ученики = {i["driver"] for i in items if i.get("trainee")}
    for name in sorted({i["driver"] for i in items} - seen):
        dist = next((i["district"] for i in items if i["driver"] == name), "")
        drivers.append({"name": name, "district": dist,
                        "district_code": _office_code(dist) if name in ученики else "",
                        "district_name": "", "away": name not in ученики, "trainee": name in ученики})
    money = [i for i in items if i["money"]]
    meal = sum(i["signed"] for i in money if i["kind"] == "meal")
    total = sum(i["signed"] for i in money)
    # Ждущее решения — с бутылкой охране, как в расходах дня: счёт записей и их
    # сумма должны говорить об одном и том же.
    pend = [i for i in items if i["status"] == "pending"]
    return web.json_response({
        "month": month, "from": start, "to": end, "today": _biz_day(),
        "drivers": drivers,
        "kinds": [{"id": "meal", "t": "Питание", "plus": False}]
                 + [{"id": k, "t": v["t"], "plus": bool(v.get("plus"))} for k, v in EXTRA_KINDS.items()],
        "items": items, "n": len(items),
        "total": total, "meal": meal, "extra": total - meal,
        "card": sum(i["signed"] for i in money if i.get("card")),
        "pending": sum(i["signed"] for i in pend), "pending_n": len(pend),
    }, headers=CORS_HEADERS)


def _at_of(v):
    """Момент из записи расхода: строка ISO, как её пишет приложение (бывает и
    datetime). Нет или кривая — None."""
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    s = str(v or "").strip()
    if not s:
        return None
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


async def _guard_bottle_gone(item: dict | None, day: str, driver: str, by: int) -> None:
    """Списать бутылку, отданную охране. Молча ничего не делаем для всего
    остального: код есть только у этого вида расхода."""
    code = str((item or {}).get("code") or "").strip()
    if not code:
        return
    # Со склада уходит столько, сколько несёт код: бутылка — одна, наклейка
    # пива — полкоробки (владелец, 9 ноя 2026: «один код на пиве - всегда
    # полкоробки»). Раньше в журнал писали единицу: у пива это коробка, и
    # остаток района падал на коробку при коде на половину.
    import stock_routes
    несёт = stock_routes.code_units(
        await db.qr_get(code), stock_routes._catalog().get(str(item.get("bottle_id") or "")))
    now = datetime.now(timezone.utc)
    # Списание ложится моментом, когда бутылка ушла с полки, — временем самого
    # расхода (водитель отсканировал код, когда отдавал), а не временем решения
    # старшего. Остаток района считается от пересчёта: снимок минус списания
    # ПОСЛЕ его counted_at (stock_routes._district_base → db.writeoff_since).
    # Ревизия между расходом и решением бутылку камерой уже не видит и пишет
    # снимок без неё; списание временем решения ложилось ПОСЛЕ снимка, и
    # остаток терял её второй раз (B4, 9–10 ноя 2026: полкоробки Corona отдали
    # охране 9-го, снимок ревизии 10-го в 07:27 — 4,5, согласовали в 07:41 —
    # числилось 4,0 при 4,5 на полке). Временем расхода оно ложится ДО снимка,
    # и снимок его уже учёл; расход после снимка — списание после него,
    # вычитается один раз, как и было. Снимок между расходом и решением —
    # обычное дело: ревизию делают утром, расход согласовывают после неё.
    # День записи — день расхода, как и был: лента списаний, «Расходы смены»
    # и удержания считают по нему. Записи без момента (старые) — временем
    # решения, как раньше.
    ушла = _at_of(item.get("at")) or now
    wid = await db.writeoff_add({
        # Позиция обязательна: журнал вычитает со склада по ней, и запись без
        # неё честно лежит в истории, ничего при этом не вычитая.
        "at": min(ушла, now), "day": day, "item": item.get("bottle_id") or "", "code": code,
        "name": item.get("bottle") or "", "qty": несёт, "kind": "охрана",
        "note": (item.get("comment") or "")[:200],
        "district": item.get("district") or "",
        "by": driver, "by_id": 0, "label": item.get("label") or "",
        "state": "ok", "decided_at": now, "decided_by": by,
        "expense": item.get("id"),
    })
    if not await db.qr_write_off(code, wid):
        # Между заявкой и решением бутылку успели списать или продать. Запись
        # оставлять нельзя: она вычтет со склада вторую такую же.
        await db.writeoff_del(wid)
        log.warning(f"[expenses] бутылка {code} уже ушла — списание не записано")
        return
    log.info(f"[expenses] охране отдана {item.get('bottle','')} · {code} · {day}"
             f" · списана {min(ушла, now).isoformat(timespec='minutes')}")
    # Списание легло временем расхода. Район пересчитали между расходом и
    # решением — склад его уже не вычтет; а если камера ревизии успела
    # посчитать эту бутылку ДО того, как её отдали, она осталась в снимке.
    # Тогда снимок доводится (stock_routes.snapshot_late); камера её не видела
    # — в снимке её нет, и ничего не меняется (случай 9–10 ноя, см. выше).
    try:
        await stock_routes.snapshot_late(
            str(item.get("district") or ""), str(item.get("bottle_id") or ""),
            min(ушла, now), несёт, code, f"бутылка охране {code} согласована после ревизии")
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[expenses] снимок ревизии не доведён ({code}): {e}")


@require_owner
async def handle_extra_photo(request):
    """GET /api/owner/expenses/photo/{item_id} — сам чек.

    Без этого маршрута снимок был письмом в никуда: его требовали при записи,
    сохраняли — и никто уже не мог на него взглянуть, а расход утверждали
    вслепую."""
    item_id = (request.match_info.get("item_id") or "").strip()
    # ?car=1 — у мойки второй снимок: машина в процессе мойки, лежит под id+":car".
    img = await db.expense_photo(item_id + (":car" if request.query.get("car") else ""))
    if not img:
        return web.json_response({"error": "no_photo"}, status=404, headers=CORS_HEADERS)
    return web.Response(body=img, content_type="image/jpeg",
                        headers={**CORS_HEADERS, "Cache-Control": "private, max-age=86400"})


async def _opt(request):
    return web.Response(status=200, headers=CORS_HEADERS)


def setup(app):
    r = app.router
    routes = (
        ("/api/owner/expenses",            handle_day,       "GET"),
        ("/api/owner/expenses/period",     handle_period,    "GET"),
        ("/api/owner/expenses/month",      handle_month,     "GET"),
        ("/api/owner/expenses/working",    handle_working,   "POST"),
        ("/api/owner/expenses/extra",      handle_extra_add, "POST"),
        ("/api/owner/bottle",              handle_bottle_look, "GET"),
        ("/api/owner/finance/debts",       handle_debts,     "GET"),
        ("/api/owner/expenses/photo/{item_id}", handle_extra_photo, "GET"),
        ("/api/owner/expenses/extra/{item_id}", handle_extra_del, "DELETE"),
        # Раньше шаблонного «/{action}»: иначе «photo» ушёл бы в него.
        ("/api/owner/expenses/extra/{item_id}/photo", handle_extra_photo_verdict, "POST"),
        ("/api/owner/expenses/extra/{item_id}/{action}", handle_extra_decide, "POST"),
    )
    seen = set()
    for path, handler, method in routes:
        if path not in seen:
            r.add_route("OPTIONS", path, _opt); seen.add(path)
        {"GET": r.add_get, "POST": r.add_post, "DELETE": r.add_delete}[method](path, handler)
    log.info("[expenses] routes mounted")
