"""Каталог из STAR: завести позицию, убрать из каталога, вернуть, удалить
совсем, фото и «Чай оператору».

Владелец, 26 дек 2026: «как можно грамотно сделать так, чтобы я сам мог
добавлять, удалять товар из каталога из STAR, чтобы при добавлении всё везде
правильно заводилось — и эта позиция на склад, и учёт полный со всем, что
необходимо подтянуть», и следом: «и чай оператору тоже, да, галочку делай».
До этого дня в STAR у позиции менялись только цены, «в наличии» и нормы, а
новую позицию заводили руками в коде: запись в catalog.json, файл фотографии,
строка в config_stock_order.

Что значит «завелось везде»
---------------------------
Каталог один на всех — catalog.json. Его читают витрина клиента, панель
операторов, приложение водителя, склад, ревизия, нормы, заявка магазину и
«Внести товар», и каждый перечитывает файл сам (по времени файла или при
каждом запросе). Поэтому правильно записанная позиция появляется у всех разом,
без перезапуска. «Правильно» — это шесть вещей, и все шесть делает add():

  • номер. id — «p» и следующее число после самого большого, какое когда-либо
    выдавалось (каталог и архив убранных). Заново номер не выдаётся; свободен
    он только после «Удалить совсем» у позиции, которой нигде не пользовались;
  • место в обходе полок. В config_stock_order её не вписывают: её строка —
    её же номер (own_no: p127 → 127), постоянный. По нему идут лист склада,
    ревизия, «Прайс» и файл заявки магазину;
  • место на витрине — в конце своей категории. Витрина рисует заголовок
    категории там, где категория сменилась, поэтому в хвост каталога новую
    позицию ставить нельзя;
  • единица учёта. У пива — коробка с шагом в полкоробки: это решают поля
    price_12_full / price_24_full (stock_routes._unit), а панель оператора и
    клиент узнают пиво по категории — нужны и категория, и обе цены;
  • метка QR. Метки считаются обходом каталога, и новая позиция в середине
    сдвинула бы метки тех, кто стоит после неё; поэтому её метка выбирается
    один раз, из свободных, и записывается в ней самой (qr_routes.slug_map);
  • закупочная цена и нормы — туда же, куда их кладут «Прайс» и «Нормы»
    (db.cost_override_set, stock_routes.norm_set), с теми же строками истории.
    В сам каталог закупку не пишем: файл отдаётся клиентам.

Остаток новой позиции — ноль на всех районах: товар приходит заявкой и
приёмкой или через «Внести товар», как любой другой.

«Убрать из каталога»
--------------------
Стереть запись нельзя: склад считает только то, что есть в каталоге
(`pid not in cat` по всему stock_routes), и бутылки на полке молча выпали бы из
учёта. Поэтому убранная позиция уходит в архив (catalog_archive.json рядом с
каталогом) и исчезает с витрины, у операторов, из заявки, норм и листов
склада, а «Вернуть» ставит её обратно — на прежнее место витрины, с тем же
номером, меткой, ценами и фото.
Убрать можно, только когда позицию ничто не держит (blocks): остаток на любом
районе, коды в реестре, заказы в работе, идущая заявка или приёмка, подарок по
акции, приз турнира, действующий оффер.

«Удалить совсем» — только из архива и только позицию, заведённую из STAR, у
которой нет ни одного следа (clean): её и не было. Тогда уходит всё: запись,
снимок, нормы, ручная закупка, строки истории. Так убирают пробную позицию.

Кому можно
----------
Только владельцу (owner_routes._can_manage_users), не старшим: позиция сразу
видна клиентам. Чтение (form / pos / archive) — тем же, кому и запись.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import os
import re
import shutil
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path

from aiohttp import web

import db
import owner_routes
import stock_routes
from config_offices import OFFICE_IDS, OFFICE_NAMES, OFFICE_CODES
from config_stock_order import STOCK_ORDER, own_no
from owner_auth import require_owner

log = logging.getLogger(__name__)

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Authorization, Content-Type",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
}

ARCHIVE_NAME = "catalog_archive.json"
# Поля записи архива, которых нет у позиции каталога: когда и кем убрана и где
# стояла на витрине.
ARCHIVE_ONLY = ("archived_at", "archived_by", "before", "cats_before")
# Чай оператору за бутылку: у всех отмеченных позиций каталога ставка одна
# (поле tip, 12 позиций на 26 дек 2026). Галочка ставит её же.
TIP_RATE = 50
MAX_PHOTO = 1_500_000                    # снимок позиции после ужатия на телефоне
NAME_MIN, NAME_MAX, DESC_MAX = 2, 60, 300
# Название уходит в разметку витрины, в сообщения телеграма с разметкой и в
# файл заявки — поэтому только буквы, цифры, пробел и . , & + - / ( ) % '.
# Кавычка, звёздочка, подчёркивание и скобки разметки ломают одно из трёх
# мест. Апостроф в каталоге уже есть (Gordon's, Hendrick's) и всеми читается;
# айфон ставит вместо него «умный» — приводим к прямому.
NAME_RE = re.compile(r"[0-9A-Za-zА-Яа-яЁё .,&+\-/()%']+")
LIVE_ORDER = ("pending", "confirmed", "approved")      # заказ в работе
LIVE_SUPPLY = ("open", "draft", "wait")                 # заявка или приёмка идёт
ZAYAVKA_LIVE_H = 48                                      # сколько заявка магазину считается идущей
PRIZE_WAIT_D = 30                                        # сколько дней после итогов турнира ждут победителя
_ID = re.compile(r"p(\d+)$")
_DONE: dict = {}                         # rid → ответ: повтор запроса не заводит вторую позицию
_DONE_MAX = 64
_add_lock = asyncio.Lock()


class Bad(Exception):
    """Отказ со словом для страницы."""
    def __init__(self, code: str, status: int = 400, **extra):
        super().__init__(code)
        self.code, self.status, self.extra = code, status, extra


# ── файлы ─────────────────────────────────────────────────────────────────────
def _cat_file() -> Path:
    return Path(owner_routes.CATALOG_FILE)


def _arch_file() -> Path:
    return _cat_file().with_name(ARCHIVE_NAME)


def _products_dir() -> Path:
    return _cat_file().parent / "products"


def _load() -> list:
    """Каталог — строго: owner_routes._read_catalog на сбой чтения отдаёт пустой
    список, и запись поверх него оставила бы в каталоге одну позицию."""
    data = json.loads(_cat_file().read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data or not all(isinstance(p, dict) for p in data):
        raise ValueError("catalog.json не список позиций")
    return data


def archive_read() -> list:
    """Убранные позиции. Файла нет — архив пуст; файл битый — это сбой, а не
    пустой архив: по нему считается следующий номер."""
    f = _arch_file()
    if not f.exists():
        return []
    data = json.loads(f.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{ARCHIVE_NAME} не список")
    return [a for a in data if isinstance(a, dict) and a.get("id")]


def _dump(path: Path, data) -> None:
    """Записать целиком и разом: витрина клиента и панели читают файл в любой
    момент, половина файла — это пустой каталог у всех."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        if path.exists():
            shutil.copymode(path, tmp)
        else:
            os.chmod(tmp, 0o644)
    except OSError:
        pass
    os.replace(tmp, path)


def _save(catalog: list, was: int) -> None:
    """Каталог после правки состава. was — сколько позиций было: состав за одно
    действие меняется ровно на одну, иное — ошибка в коде, файл не трогаем.
    Прежний каталог остаётся рядом (catalog.json.prev)."""
    if abs(len(catalog) - was) > 1 or not catalog:
        raise ValueError(f"каталог: было {was}, стало {len(catalog)} — не пишу")
    ids = [p.get("id") for p in catalog]
    if len(set(ids)) != len(ids):
        raise ValueError("каталог: повтор id — не пишу")
    try:
        shutil.copy2(_cat_file(), _cat_file().with_name(_cat_file().name + ".prev"))
    except OSError as e:
        log.warning(f"[catalog] копия прежнего каталога не сделана: {e}")
    _dump(_cat_file(), catalog)


# ── разбор запроса ────────────────────────────────────────────────────────────
def _num_of(pid) -> int:
    m = _ID.match(str(pid or ""))
    return int(m.group(1)) if m else 0


def next_id(catalog: list, archive: list) -> str:
    """Следующий номер: за самым большим из выданных — в каталоге и в архиве —
    и не раньше конца обхода полок."""
    top = max([_num_of(p.get("id")) for p in list(catalog) + list(archive)] + [len(STOCK_ORDER)])
    return f"p{top + 1}"


def clean_name(raw) -> str:
    name = re.sub(r"\s+", " ", re.sub("[\u2018\u2019\u02bc`]", "'", str(raw or ""))).strip()
    if not (NAME_MIN <= len(name) <= NAME_MAX):
        raise Bad("bad_name")
    if not NAME_RE.fullmatch(name) or not re.search(r"[A-Za-zА-Яа-яЁё]", name):
        raise Bad("bad_name")
    return name


def _key(name) -> str:
    return re.sub(r"\s+", " ", re.sub("[\u2018\u2019\u02bc`]", "'", str(name or ""))).strip().casefold()


def cats(catalog: list, archive: list = ()) -> list:
    """Категории как на витрине — по порядку каталога; те, что остались только в
    архиве, — на своих местах (cat_lineup). beer — у категории цены за 12 и за
    24 (единица — коробка)."""
    rows = list(catalog) + list(archive)
    out = []
    for c in cat_lineup(catalog, list(archive)):
        one = next((p for p in rows if str(p.get("cat") or "") == c), None)
        if not c or one is None:
            continue
        out.append({"cat": c, "catE": str(one.get("catE") or c),
                    "beer": any(q.get("price_24_full") or q.get("price_12_full")
                                for q in rows if q.get("cat") == c)})
    return out


def _price(raw, code: str) -> int:
    try:
        v = int(str(raw).strip())
    except (TypeError, ValueError):
        raise Bad(code)
    if v < 1 or v > 100000:
        raise Bad(code)
    return v


def photo_parse(raw) -> tuple:
    """(байты, расширение) из «data:image/…;base64,…». Тип — по первым байтам,
    а не по заголовку: в products/ кладём только картинку."""
    s = str(raw or "")
    m = re.match(r"data:image/(?:jpeg|jpg|png|webp);base64,", s)
    if not m:
        raise Bad("bad_photo")
    try:
        b = base64.b64decode(s[m.end():], validate=True)
    except Exception:                               # noqa: BLE001
        raise Bad("bad_photo")
    if not b:
        raise Bad("bad_photo")
    if len(b) > MAX_PHOTO:
        raise Bad("photo_big")
    if b[:3] == b"\xff\xd8\xff":
        return b, "jpg"
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return b, "png"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return b, "webp"
    raise Bad("bad_photo")


def photo_save(pid: str, b: bytes, ext: str) -> str:
    """Снимок позиции → products/<id>_<отпечаток>.<ext>; отдаёт адрес для img.
    Имя от содержимого: новый снимок — новый адрес, кэш телефона не мешает."""
    d = _products_dir()
    d.mkdir(exist_ok=True)
    name = f"{pid}_{hashlib.sha1(b).hexdigest()[:10]}.{ext}"
    tmp = d / (name + ".tmp")
    tmp.write_bytes(b)
    try:
        os.chmod(tmp, 0o644)
    except OSError:
        pass
    os.replace(tmp, d / name)
    return f"/products/{name}"


def photo_drop(img, pid: str) -> None:
    """Убрать с диска снимок, загруженный из STAR. Прежние снимки (pNNN.webp)
    лежат в репозитории — их не трогаем."""
    m = re.fullmatch(rf"/products/({re.escape(pid)}_[0-9a-f]{{10}}\.(?:jpg|png|webp))", str(img or ""))
    if not m:
        return
    try:
        (_products_dir() / m.group(1)).unlink()
    except OSError:
        pass


def parse_new(body: dict, catalog: list, archive: list) -> dict:
    """Что завести — из тела запроса; Bad со словом, если чего-то не хватает."""
    name = clean_name(body.get("name"))
    meta = next((c for c in cats(catalog, archive) if c["cat"] == str(body.get("cat") or "")), None)
    if not meta:
        raise Bad("bad_cat")
    spec = {"name": name, "cat": meta["cat"], "catE": meta["catE"], "beer": meta["beer"]}
    if meta["beer"]:
        spec["full"] = {"price_full": _price(body.get("price_12"), "bad_price_12"),
                        "price_12_full": _price(body.get("price_12"), "bad_price_12"),
                        "price_24_full": _price(body.get("price_24"), "bad_price_24")}
    else:
        spec["full"] = {"price_full": _price(body.get("price"), "bad_price")}
    cost = body.get("cost")
    if cost in (None, ""):
        spec["cost"] = 0.0
    else:
        try:
            spec["cost"] = float(str(cost).strip().replace(",", "."))
        except (TypeError, ValueError):
            raise Bad("bad_cost")
        if not (0 < spec["cost"] <= 100000):
            raise Bad("bad_cost")
    norms = {}
    given = body.get("norms") if isinstance(body.get("norms"), dict) else {}
    for o, v in given.items():
        if v in (None, ""):
            continue
        try:
            n = float(str(v).strip().replace(",", "."))
        except (TypeError, ValueError):
            raise Bad("bad_norm")
        if o not in OFFICE_IDS or not (0 <= n <= 9999):
            raise Bad("bad_norm")
        norms[o] = n
    spec["norms"] = norms
    spec["tip"] = body.get("tip") is True
    desc = re.sub(r"\s+", " ", str(body.get("desc") or "")).strip()
    if len(desc) > DESC_MAX or re.search(r"[<>]", desc):
        raise Bad("bad_desc")
    spec["desc"] = desc
    spec["photo"] = photo_parse(body["photo"]) if body.get("photo") else None
    return spec


def build(pid: str, spec: dict, img: str, slug: str) -> dict:
    """Запись каталога — теми же полями и в том же порядке, что у прежних."""
    item = {"id": pid, "cat": spec["cat"], "catE": spec["catE"], "name": spec["name"],
            "nameE": spec["name"], "price": 0, "stock": True, "isNew": False, "img": img,
            "desc": spec["desc"], "descE": ""}
    for full, v in spec["full"].items():
        app, old = owner_routes.PRICE_MIRROR[full]
        item[full] = v
        item[app] = owner_routes.app_price_from_full(v)
        if owner_routes.APP_DISCOUNT > 0:
            item[old] = v
    if spec["tip"]:
        item["tip"] = TIP_RATE
    item["slug"] = slug
    item["added"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return item


def _spot(order: list, before) -> int:
    """Место в порядке order для того, перед чем стояли before: сразу за
    последним из них, кто в order есть; никого нет — в начало."""
    have = {k: i for i, k in enumerate(order)}
    at = [have[k] for k in (before or []) if k in have]
    return max(at) + 1 if at else 0


def lineup(catalog: list, archive: list, cat: str) -> list:
    """id позиций категории по порядку витрины — вместе с убранными, каждая на
    своём месте. Убранная помнит всех, кто стоял в категории перед ней (before);
    новые позиции встают в конец, поэтому этого хватает, чтобы порядок сходился,
    в какой бы очерёдности позиции ни убирали и ни возвращали."""
    order = [p.get("id") for p in catalog if p.get("cat") == cat]
    for a in archive:
        if a.get("cat") != cat or a.get("id") in order:
            continue
        order.insert(_spot(order, a["before"]) if isinstance(a.get("before"), list) else len(order),
                     a.get("id"))
    return order


def cat_lineup(catalog: list, archive: list) -> list:
    """Категории по порядку витрины — вместе с теми, что остались только в
    архиве (убрали последнюю позицию категории), каждая на своём месте."""
    order = list(dict.fromkeys(str(p.get("cat") or "") for p in catalog))
    for a in archive:
        c = str(a.get("cat") or "")
        if c in order:
            continue
        order.insert(_spot(order, a["cats_before"]) if isinstance(a.get("cats_before"), list)
                     else len(order), c)
    return order


def _cat_start(catalog: list, archive: list, cat: str) -> int:
    """Где в каталоге начнётся категория, которой в нём сейчас нет: перед
    первой позицией ближайшей следующей по витрине категории; такой нет — в
    конце каталога."""
    order = cat_lineup(catalog, archive)
    if cat not in order:
        return len(catalog)
    for c in order[order.index(cat) + 1:]:
        at = next((i for i, p in enumerate(catalog) if p.get("cat") == c), None)
        if at is not None:
            return at
    return len(catalog)


def insert(catalog: list, item: dict, archive: list = ()) -> list:
    """Новая позиция — в конец своей категории. Категории в каталоге сейчас нет
    (все её позиции убраны) — на место категории по витрине."""
    at = max((i for i, p in enumerate(catalog) if p.get("cat") == item["cat"]), default=None)
    out = list(catalog)
    out.insert(_cat_start(catalog, list(archive), item["cat"]) if at is None else at + 1, item)
    return out


def put_back(catalog: list, archive: list, rec: dict, item: dict) -> list:
    """Возвращённая позиция — на прежнее место витрины: сразу за последней из
    тех, кто стоял перед ней в категории и сейчас в каталоге; никого из них нет
    — первой в категории. Запись без памяти о месте — как новая, в конец."""
    if not isinstance(rec.get("before"), list):
        return insert(catalog, item, archive)
    cat = item.get("cat")
    pos = {p.get("id"): i for i, p in enumerate(catalog) if p.get("cat") == cat}
    hit = [pos[k] for k in rec["before"] if k in pos]
    if hit:
        at = max(hit) + 1
    elif pos:
        at = min(pos.values())
    else:
        at = _cat_start(catalog, [a for a in archive if a.get("id") != item.get("id")] + [rec], cat)
    return catalog[:at] + [item] + catalog[at:]


def view(item: dict) -> dict:
    """Позиция для страницы: что завели и под каким номером."""
    unit = stock_routes._unit(item)
    out = {"id": item["id"], "no": own_no(item["id"]) or 0, "name": item.get("name", ""),
           "cat": item.get("cat", ""), "img": item.get("img") or "", "unit": unit,
           "price": stock_routes._price(item), "tip": int(item.get("tip") or 0) > 0,
           "stock": item.get("stock") is not False}
    if unit > 1:
        out["price_12"] = int(item.get("price_12_full") or 0)
    return out


def _may(request) -> bool:
    try:
        return owner_routes._can_manage_users(int(request["owner_id"]))
    except Exception:                               # noqa: BLE001
        return False


def may(uid) -> bool:
    """Может ли человек править состав каталога — для «Прайса»: кнопки, которая
    не сработает, на странице нет."""
    try:
        return owner_routes._can_manage_users(int(uid))
    except Exception:                               # noqa: BLE001
        return False


def _who(body: dict) -> str:
    return str((body or {}).get("as") or "").strip()[:60]


def _err(code: str, status: int = 400, **extra):
    return web.json_response({"error": code, **extra}, status=status, headers=CORS_HEADERS)


def _ok(data: dict):
    return web.json_response(data, headers=CORS_HEADERS)


async def _body(request) -> dict:
    try:
        b = await request.json()
    except Exception:                               # noqa: BLE001
        raise Bad("bad_json")
    if not isinstance(b, dict):
        raise Bad("bad_json")
    return b


def _drop_caches() -> None:
    """Склад и оценка склада держат основу в памяти — пусть пересоберут."""
    try:
        stock_routes.base_drop()
    except Exception as e:                          # noqa: BLE001
        log.warning(f"[catalog] основа склада не сброшена: {e}")
    try:
        import stock_value
        stock_value._COST["at"] = 0.0
    except Exception as e:                          # noqa: BLE001
        log.warning(f"[catalog] цены закупки не сброшены: {e}")


# ── что держит позицию в каталоге ─────────────────────────────────────────────
async def blocks(pid: str) -> list:
    """Почему позицию нельзя убрать — фактами, по одному на строку. Пусто —
    можно. Остаток не посчитался — это тоже причина: вслепую не убираем."""
    out = []
    try:
        base = await stock_routes._base_calc(stock_routes._biz_day(), norms=False)
    except Exception as e:                          # noqa: BLE001
        log.warning(f"[catalog] остаток {pid} не посчитан: {e}")
        base = None
    if base is None:
        out.append({"k": "unknown"})
    else:
        for o in OFFICE_IDS:
            try:
                q = float(((base.get(o) or {}).get("have_exact") or {}).get(pid) or 0)
            except (TypeError, ValueError):
                q = 0.0
            if q > 0:
                out.append({"k": "stock", "district": o, "code": OFFICE_CODES.get(o, ""),
                            "name": OFFICE_NAMES.get(o, o), "qty": stock_routes._num(q)})
    d = db._db_or_none()
    if d is None:
        return out or [{"k": "unknown"}]
    # Коды в реестре: бутылка с наклейкой числится, даже если остаток района
    # ещё не пересчитан.
    if not any(b["k"] == "stock" for b in out):
        n = await d.qr_codes.count_documents({"product_id": pid, "status": "active"})
        if n:
            out.append({"k": "qr", "n": int(n)})
    n = await d.orders.count_documents({"items.id": pid, "status": {"$in": list(LIVE_ORDER)}})
    if n:
        out.append({"k": "orders", "n": int(n)})
    n = 0
    async for s in d.supplies.find({"items.id": pid, "status": {"$in": list(LIVE_SUPPLY)}},
                                   {"items": 1}):
        if _positive(next((it for it in (s.get("items") or []) if it.get("id") == pid), {})):
            n += 1
    if n or await _asked_lately(d, pid):
        out.append({"k": "supply"})
    try:
        import config_gift
        if config_gift.ITEM_ID == pid:
            out.append({"k": "gift"})
    except Exception:                               # noqa: BLE001
        pass
    try:
        if await _prize(d, pid):
            out.append({"k": "prize"})
    except Exception as e:                          # noqa: BLE001
        log.warning(f"[catalog] призы турнира не прочитаны: {e}")
    n = 0
    try:
        import offers
        async for doc in d.offers.find({"status": "new",
                                        "$or": [{"items.id": pid}, {"gift.id": pid}]}):
            if offers.state(doc) == "active":
                n += 1
    except Exception as e:                          # noqa: BLE001
        log.warning(f"[catalog] офферы с {pid} не прочитаны: {e}")
    if n:
        out.append({"k": "offer", "n": n})
    return out


async def _prize(d, pid: str) -> bool:
    """Приз турнира Delivery Run. Победителю его кладут в корзину прямо из
    каталога (dr_gifts._product): нет позиции — нет и приза. Держит до итогов и
    дальше, пока приз не получен; победителя так и не записали за PRIZE_WAIT_D
    дней после итогов — больше не держит."""
    import dr_gifts
    if await d.dr_gifts.find_one({"sku": pid, "state": {"$ne": "redeemed"}}, {"_id": 1}):
        return True
    item = next((p for p in await asyncio.to_thread(_load) if p.get("id") == pid), None)
    if item is None:
        return False
    for place in (1, 2, 3):
        # Чем награждают за место, решает сам турнир — его же правилом. Снятое
        # «в наличии» приз не отменяет: позиция всё равно за ним.
        if not dr_gifts._product(place, {pid: {**item, "stock": True}}):
            continue
        g = await d.dr_gifts.find_one({"cup": dr_gifts.CUP, "place": place}, {"state": 1})
        if g:
            if g.get("state") != "redeemed":
                return True
        elif datetime.now(timezone.utc).timestamp() * 1000 < dr_gifts.CLOSE_MS + PRIZE_WAIT_D * 86_400_000:
            return True
    return False


async def _asked_lately(d, pid: str) -> bool:
    """Просили ли позицию у магазина в последней заявке и не старше ли она
    ZAYAVKA_LIVE_H часов: файл ушёл, ответ ещё не загружен — поставки пока нет,
    а товар уже едет."""
    doc = await d.zayavki.find_one({"asked": {"$exists": True}}, sort=[("at", -1)])
    if not doc:
        return False
    try:
        if float((doc.get("asked") or {}).get(pid) or 0) <= 0:
            return False
    except (TypeError, ValueError):
        return False
    at = doc.get("at")
    if isinstance(at, str):
        try:
            at = datetime.fromisoformat(at.replace("Z", "+00:00"))
        except ValueError:
            at = None
    if not isinstance(at, datetime):
        return True
    if at.tzinfo is None:
        at = at.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - at).total_seconds() < ZAYAVKA_LIVE_H * 3600


def _positive(doc) -> bool:
    """Есть ли в записи хоть одно число больше нуля — на любой глубине, кроме
    цен и номеров: строка «позиция · 0 · 0» следом не считается."""
    if isinstance(doc, dict):
        return any(_positive(v) for k, v in doc.items()
                   if k not in ("price", "unit", "no", "id", "_id", "name"))
    if isinstance(doc, (list, tuple)):
        return any(_positive(v) for v in doc)
    return isinstance(doc, (int, float)) and not isinstance(doc, bool) and doc > 0


async def clean(pid: str) -> bool:
    """Позицией нигде не пользовались: ни кода, ни заказа, ни поставки, ни
    заявки магазину (и числа в ней руками), ни списания, ни переезда, ни строки
    ревизии с числом, ни оффера. Только такую можно удалить совсем — и её номер
    выдать заново."""
    if _num_of(pid) <= len(STOCK_ORDER):
        return False                                 # прежние позиции — только в архив
    d = db._db_or_none()
    if d is None:
        return False
    if await d.qr_codes.find_one({"product_id": pid}, {"_id": 1}):
        return False
    if await d.orders.find_one({"items.id": pid}, {"_id": 1}):
        return False
    if await d.writeoffs.find_one({"item": pid}, {"_id": 1}):
        return False
    if await d.stock_transfers.find_one({"product_id": pid}, {"_id": 1}):
        return False
    if await d.offers.find_one({"$or": [{"items.id": pid}, {"gift.id": pid}]}, {"_id": 1}):
        return False
    async for s in d.supplies.find({"items.id": pid}, {"items": 1}):
        if _positive(next((it for it in (s.get("items") or []) if it.get("id") == pid), {})):
            return False
    if await d.zayavki.find_one({f"asked.{pid}": {"$gt": 0}}, {"_id": 1}):
        return False
    if await d.zayavka_edits.find_one({f"by.{pid}": {"$exists": True}}, {"_id": 1}):
        return False                                 # число в заявке ставили руками
    for coll in (d.stock_counts, d.stock_audits):
        async for s in coll.find({"lines.id": pid}, {"lines": 1}):
            if any(_positive(l) for l in (s.get("lines") or []) if l.get("id") == pid):
                return False
    return True


# ── действия ──────────────────────────────────────────────────────────────────
async def add(body: dict, by_id: int = 0) -> dict:
    """Завести позицию. Отдаёт её вид (view) и что записано вместе с ней."""
    who = _who(body)
    async with owner_routes._catalog_lock:
        catalog = await asyncio.to_thread(_load)
        archive = await asyncio.to_thread(archive_read)
        spec = parse_new(body, catalog, archive)
        k = _key(spec["name"])
        for where, rows in (("catalog", catalog), ("archive", archive)):
            hit = next((p for p in rows if _key(p.get("name")) == k), None)
            if hit:
                raise Bad("exists", 409, where=where, id=hit.get("id"))
        pid = next_id(catalog, archive)
        import qr_routes
        slug = qr_routes.slug_pick(spec["name"], pid, set(qr_routes.slug_map().values()))
        img = ""
        if spec["photo"]:
            img = await asyncio.to_thread(photo_save, pid, *spec["photo"])
        item = build(pid, spec, img, slug)
        try:
            await asyncio.to_thread(_save, insert(catalog, item, archive), len(catalog))
        except Exception:
            photo_drop(img, pid)
            raise
    log.info(f"[catalog] {by_id} завёл {pid} «{spec['name']}» · {spec['cat']} · "
             + " ".join(f"{f}={v}" for f, v in spec["full"].items())
             + f" · закупка {spec['cost'] or '—'} · нормы {spec['norms'] or '—'}"
             + (" · чай" if spec["tip"] else "") + (" · фото" if img else ""))
    out = {"ok": True, "item": view(item), "cost": None, "norms": {}}
    # Закупка и нормы — теми же путями, что «Прайс» и «Нормы»: с историей.
    box = "price_24_full" if spec["beer"] else "price_full"
    await stock_routes.change_log("price", pid, None, spec["full"][box], who, "hand", field=box)
    if spec["cost"]:
        try:
            await db.cost_override_set(pid, spec["cost"], who)
            await stock_routes.change_log("cost", pid, None, round(spec["cost"], 2), who, "hand")
            out["cost"] = round(spec["cost"], 2)
        except Exception as e:                      # noqa: BLE001
            log.error(f"[catalog] закупка {pid} не записана: {e}")
    for o, n in spec["norms"].items():
        try:
            res = await stock_routes.norm_set(o, pid, n, None, who, by_id)
            if res:
                out["norms"][o] = res["norm"]
        except Exception as e:                      # noqa: BLE001
            log.error(f"[catalog] норма {o}/{pid} не записана: {e}")
    _drop_caches()
    return out


async def remove(pid: str, who: str = "", by_id: int = 0) -> dict:
    """Убрать из каталога в архив. Bad('busy') с причинами — позицию что-то держит."""
    why = await blocks(pid)
    async with owner_routes._catalog_lock:
        catalog = await asyncio.to_thread(_load)
        item = next((p for p in catalog if p.get("id") == pid), None)
        if item is None:
            raise Bad("not_found", 404)
        if why:
            raise Bad("busy", 409, blocks=why)
        archive = await asyncio.to_thread(archive_read)
        import qr_routes
        line, cl = lineup(catalog, archive, item.get("cat")), cat_lineup(catalog, archive)
        rec = {**item, "slug": item.get("slug") or qr_routes.slug_map().get(pid) or "",
               "archived_at": datetime.now(timezone.utc).isoformat(), "archived_by": who,
               # место на витрине — чтобы «Вернуть» поставил туда же
               "before": line[:line.index(pid)],
               "cats_before": cl[:cl.index(str(item.get("cat") or ""))]}
        # Сначала архив, потом каталог: оборвётся между — позиция в обоих, и это
        # поправимо; в обратном порядке её не было бы нигде.
        await asyncio.to_thread(_dump, _arch_file(),
                                [a for a in archive if a.get("id") != pid] + [rec])
        await asyncio.to_thread(_save, [p for p in catalog if p.get("id") != pid], len(catalog))
    log.info(f"[catalog] {by_id} убрал из каталога {pid} «{item.get('name', '')}»")
    _drop_caches()
    return {"ok": True, "id": pid, "name": item.get("name", ""), "how": "archived"}


async def restore(pid: str, by_id: int = 0) -> dict:
    """Вернуть из архива — на прежнее место витрины, с тем же номером, меткой,
    ценами и снимком."""
    async with owner_routes._catalog_lock:
        archive = await asyncio.to_thread(archive_read)
        rec = next((a for a in archive if a.get("id") == pid), None)
        if rec is None:
            raise Bad("not_found", 404)
        catalog = await asyncio.to_thread(_load)
        item = {k: v for k, v in rec.items() if k not in ARCHIVE_ONLY}
        if not any(p.get("id") == pid for p in catalog):
            k = _key(item.get("name"))
            hit = next((p for p in catalog if _key(p.get("name")) == k), None)
            if hit:
                raise Bad("exists", 409, where="catalog", id=hit.get("id"))
            await asyncio.to_thread(_save, put_back(catalog, archive, rec, item), len(catalog))
        await asyncio.to_thread(_dump, _arch_file(), [a for a in archive if a.get("id") != pid])
    log.info(f"[catalog] {by_id} вернул в каталог {pid} «{item.get('name', '')}»")
    _drop_caches()
    return {"ok": True, "item": view(item)}


async def purge(pid: str, by_id: int = 0) -> dict:
    """Удалить совсем — из архива, только позицию без единого следа."""
    if not await clean(pid):
        raise Bad("used", 409)
    async with owner_routes._catalog_lock:
        archive = await asyncio.to_thread(archive_read)
        rec = next((a for a in archive if a.get("id") == pid), None)
        if rec is None:
            raise Bad("not_found", 404)
        await asyncio.to_thread(_dump, _arch_file(), [a for a in archive if a.get("id") != pid])
        photo_drop(rec.get("img"), pid)
    # Вместе с записью — всё, что завели при ней: её как не было, и номер
    # достанется следующей позиции чистым.
    d = db._db_or_none()
    try:
        await db.cost_override_set(pid, 0)
        if d is not None:
            await d.stock_norms.delete_many({"product_id": pid})
            await d.stock_changes.delete_many({"product_id": pid})
    except Exception as e:                          # noqa: BLE001
        log.error(f"[catalog] следы {pid} убраны не все: {e}")
    log.info(f"[catalog] {by_id} удалил совсем {pid} «{rec.get('name', '')}»")
    _drop_caches()
    return {"ok": True, "id": pid, "name": rec.get("name", ""), "how": "purged"}


async def set_photo(pid: str, raw, by_id: int = 0) -> dict:
    b, ext = photo_parse(raw)
    async with owner_routes._catalog_lock:
        catalog = await asyncio.to_thread(_load)
        item = next((p for p in catalog if p.get("id") == pid), None)
        if item is None:
            raise Bad("not_found", 404)
        old = item.get("img")
        item["img"] = await asyncio.to_thread(photo_save, pid, b, ext)
        try:
            await asyncio.to_thread(_save, catalog, len(catalog))
        except Exception:
            if old != item["img"]:
                photo_drop(item["img"], pid)
            raise
        if old != item["img"]:
            photo_drop(old, pid)
    log.info(f"[catalog] {by_id} поставил снимок {pid}: {item['img']}")
    return {"ok": True, "id": pid, "img": item["img"]}


async def set_tip(pid: str, on: bool, by_id: int = 0) -> dict:
    async with owner_routes._catalog_lock:
        catalog = await asyncio.to_thread(_load)
        item = next((p for p in catalog if p.get("id") == pid), None)
        if item is None:
            raise Bad("not_found", 404)
        if on:
            item["tip"] = TIP_RATE
        else:
            item.pop("tip", None)
        await asyncio.to_thread(_save, catalog, len(catalog))
    log.info(f"[catalog] {by_id} · чай оператору {pid}: {'да' if on else 'нет'}")
    return {"ok": True, "id": pid, "tip": bool(on)}


# ── ручки ─────────────────────────────────────────────────────────────────────
def _guard(handler):
    """Только владельцу, старшим — нет; отказ действия — своим словом, сбой — 500
    без подробностей. Кто пришёл, проверяет @require_owner — он стоит над каждой
    ручкой явно: снятый поймает tools/audit_auth.py."""
    @wraps(handler)
    async def wrapped(request):
        if not _may(request):
            return _err("forbidden", 403)
        try:
            return _ok(await handler(request))
        except Bad as e:
            return _err(e.code, e.status, **e.extra)
        except Exception as e:                      # noqa: BLE001
            log.exception(f"[catalog] {request.path}: {e}")
            return _err("failed", 500)
    return wrapped


@require_owner
@_guard
async def handle_form(request):
    """Что нужно форме новой позиции: категории, районы, номер, который она получит."""
    catalog = await asyncio.to_thread(_load)
    archive = await asyncio.to_thread(archive_read)
    return {"cats": cats(catalog, archive),
            "districts": [{"id": o, "code": OFFICE_CODES.get(o, ""),
                           "name": OFFICE_NAMES.get(o, o)} for o in OFFICE_IDS],
            "no": _num_of(next_id(catalog, archive)), "tip_rate": TIP_RATE,
            "archived": len(archive)}


@require_owner
@_guard
async def handle_pos(request):
    """Страница позиции: снимок, чай оператору и что держит её в каталоге."""
    pid = (request.query.get("id") or "").strip()
    catalog = await asyncio.to_thread(_load)
    item = next((p for p in catalog if p.get("id") == pid), None)
    if item is None:
        raise Bad("not_found", 404)
    return {**view(item), "blocks": await blocks(pid)}


@require_owner
@_guard
async def handle_archive(request):
    """«Убранные»: новые сверху; clean — позицию можно удалить совсем."""
    rows = []
    for a in reversed(await asyncio.to_thread(archive_read)):
        rows.append({**view(a), "at": str(a.get("archived_at") or ""),
                     "by": str(a.get("archived_by") or ""), "clean": await clean(a["id"])})
    return {"rows": rows}


@require_owner
@_guard
async def handle_add(request):
    """Тот же запрос второй раз (ответ не дошёл, нажали дважды) вторую позицию
    не заводит: по rid отдаётся первый ответ. Запросы идут по одному."""
    body = await _body(request)
    rid = str(body.get("rid") or "")[:64]
    async with _add_lock:
        if rid and rid in _DONE:
            return _DONE[rid]
        out = await add(body, int(request["owner_id"]))
        if rid:
            if len(_DONE) >= _DONE_MAX:
                _DONE.pop(next(iter(_DONE)))
            _DONE[rid] = out
        return out


@require_owner
@_guard
async def handle_remove(request):
    """body: {id, purge?} — purge: сразу удалить совсем, если следов нет (отмена
    только что заведённой); следы есть — позиция остаётся в архиве."""
    body = await _body(request)
    pid = str(body.get("id") or "").strip()
    out = await remove(pid, _who(body), int(request["owner_id"]))
    if body.get("purge") is True:
        try:
            out = await purge(pid, int(request["owner_id"]))
        except Bad:
            pass
    return out


@require_owner
@_guard
async def handle_restore(request):
    body = await _body(request)
    return await restore(str(body.get("id") or "").strip(), int(request["owner_id"]))


@require_owner
@_guard
async def handle_purge(request):
    body = await _body(request)
    return await purge(str(body.get("id") or "").strip(), int(request["owner_id"]))


@require_owner
@_guard
async def handle_photo(request):
    body = await _body(request)
    return await set_photo(str(body.get("id") or "").strip(), body.get("photo"),
                           int(request["owner_id"]))


@require_owner
@_guard
async def handle_tip(request):
    body = await _body(request)
    if not isinstance(body.get("on"), bool):
        raise Bad("bad_args")
    return await set_tip(str(body.get("id") or "").strip(), body["on"], int(request["owner_id"]))


async def _opt(request):
    return web.Response(status=200, headers=CORS_HEADERS)


def setup(app):
    # Под /catalog/edit/…: у /api/owner/catalog/{product_id} один отрезок пути,
    # с ним эти адреса не пересекаются.
    for path, fn, method in (
        ("/api/owner/catalog/edit/form",    handle_form,    "GET"),
        ("/api/owner/catalog/edit/pos",     handle_pos,     "GET"),
        ("/api/owner/catalog/edit/archive", handle_archive, "GET"),
        ("/api/owner/catalog/edit/add",     handle_add,     "POST"),
        ("/api/owner/catalog/edit/remove",  handle_remove,  "POST"),
        ("/api/owner/catalog/edit/restore", handle_restore, "POST"),
        ("/api/owner/catalog/edit/purge",   handle_purge,   "POST"),
        ("/api/owner/catalog/edit/photo",   handle_photo,   "POST"),
        ("/api/owner/catalog/edit/tip",     handle_tip,     "POST"),
    ):
        app.router.add_route("OPTIONS", path, _opt)
        app.router.add_route(method, path, fn)
    log.info("[catalog] ручки правки состава подключены")
