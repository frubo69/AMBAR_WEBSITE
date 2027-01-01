"""«Районы» как учёт всего: хранение, журнал правок и отмена.

Владелец, 31 дек 2026: «мне нужен хаб в котором можно будет вести учет всего,
машин, людей, смен, телефонов виз и всего всего прочего». Вкладка «Районы» в
STAR показывает то, что уже ведётся (реестр водителей, перестановки, машины,
ремонты, визы, смены), и добавляет то, чего не было: рабочие телефоны, вещи,
сроки документов, осмотры, рентакары с договорами.

Второго учёта рядом с первым нет. Район водителя — в driver_map, машина — в
cars, виза — в staff_visas, как и раньше; здесь только общий способ их менять.

Правка — список изменений: какая запись, что в ней было, что стало. Прежде чем
писать, каждая запись сверяется с тем, что «было»: разошлось — не пишется
ничего. Отмена — тот же список наоборот, и она проходит то же сравнение:
вернуть можно только то, что с тех пор никто не тронул. Отсюда же и история:
событие хранит свой список, а не пересказ.
"""
from __future__ import annotations

import asyncio
import calendar
import logging
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from pymongo.errors import DuplicateKeyError

import bizday
import db

log = logging.getLogger("hub")
UTC = timezone.utc
DUBAI = timezone(timedelta(hours=4))

# Одна правка за раз на весь учёт. Обмен машинами трогает две машины и двух
# водителей: две таких правки вперемешку оставили бы машину у двоих.
LOCK = asyncio.Lock()

# Своё: этих записей до «Районов» не было.
OWN = frozenset({"hub_phones", "hub_items", "hub_docs", "hub_rents", "hub_contracts", "hub_exams",
                 "hub_lines", "hub_cars_off", "hub_drives"})
# Чужое: то, что ведут и другие экраны. Правим те же записи теми же полями.
SHARED = frozenset({"cars", "car_repairs", "car_intakes", "staff_visas", "driver_map", "staff_map",
                    "drivers", "fin_people"})
# Где ключ записи — не _id.
KEYS = {"drivers": "name"}
# Кто и когда записал — не содержание: по этим полям записи не сверяем.
META = frozenset({"_id", "at", "by", "created", "created_at", "created_by", "edited_at", "edited_by",
                  "rent_at", "rent_by", "ours_phone_by", "code_by"})
OPS_KEEP = timedelta(days=3)
PHOTO_KEEP = timedelta(days=2)
MAX_PHOTO = 6 * 1024 * 1024


class Down(Exception):
    """Базы нет."""


class Stale(Exception):
    """Запись уже не та, что видел экран: кто-то успел раньше."""

    def __init__(self, what: str = ""):
        super().__init__(what or "changed")
        self.what = what


class Refuse(Exception):
    """Так нельзя: код — странице, поле — какое подсветить."""

    def __init__(self, code: str, at: str = "", status: int = 409, **more):
        super().__init__(code)
        self.code, self.at, self.status, self.more = code, at, status, more


# ── время ───────────────────────────────────────────────────────────────────
def now() -> datetime:
    """Сейчас — до миллисекунд, как их хранит база: иначе записанное и
    прочитанное обратно время не сошлись бы."""
    at = datetime.now(UTC)
    return at.replace(microsecond=at.microsecond // 1000 * 1000)


def today() -> str:
    """Учётные сутки: ночь до десяти утра — ещё «вчера», как и везде в STAR."""
    return bizday.biz_day()


def clock(at: datetime | None = None) -> str:
    return (at or now()).astimezone(DUBAI).strftime("%H:%M")


def when(v) -> datetime | None:
    """Время из записи: база отдаёт его без пояса, а хранит в UTC."""
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=UTC)
    return bizday.parse_ts(v) if v else None


def day_of(v) -> str:
    at = when(v)
    return bizday.biz_day(at) if at else ""


def hm(v) -> str:
    at = when(v)
    return clock(at) if at else ""


def new_id(kind: str) -> str:
    return f"{kind}_{secrets.token_hex(5)}"


# ── сравнение записей ───────────────────────────────────────────────────────
def norm(v):
    """К виду, который можно сравнить. Пустое и отсутствующее — одно и то же:
    поле rent у машины бывает пустой строкой, а бывает, что его нет вовсе."""
    if isinstance(v, datetime):
        at = when(v).astimezone(UTC)
        return ("at", calendar.timegm(at.timetuple()) * 1000 + at.microsecond // 1000)
    if isinstance(v, bool):
        return v or None
    if isinstance(v, dict):
        rows = {str(k): norm(x) for k, x in v.items() if k not in META}
        return {k: x for k, x in sorted(rows.items()) if x is not None} or None
    if isinstance(v, (list, tuple)):
        return [norm(x) for x in v] or None
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return None if v in ("", None) else v


def same(a, b) -> bool:
    return norm(a) == norm(b)


# ── хранение ────────────────────────────────────────────────────────────────
def box(coll: str):
    d = db._db_or_none()
    if d is None:
        raise Down()
    return d[coll]


def key_of(coll: str) -> str:
    return KEYS.get(coll, "_id")


async def read(coll: str, rid: str) -> dict | None:
    return await box(coll).find_one({key_of(coll): rid})


async def rows(coll: str, flt: dict | None = None, *, sort=None, limit: int = 2000, hide: tuple = ()) -> list:
    cur = box(coll).find(flt or {}, {k: 0 for k in hide} or None)
    if sort:
        cur = cur.sort(sort)
    return await cur.to_list(length=limit)


_READY = {"at": None}


async def ready() -> None:
    """Индексы: повтор запроса и осиротевшие снимки база убирает сама."""
    d = db._db_or_none()
    if d is None or _READY["at"] is d:
        return
    _READY["at"] = d
    try:
        await d.hub_ops.create_index("at", expireAfterSeconds=int(OPS_KEEP.total_seconds()))
        await d.hub_events.create_index([("at", -1)])
        await d.hub_events.create_index("keys")
        await d.hub_drives.create_index([("car", 1), ("end", -1)])
        await d.hub_exams.create_index("car")
        await d.hub_photos.create_index([("used", 1), ("at", 1)])
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[hub] индексы: {e}")


# ── изменения ───────────────────────────────────────────────────────────────
def edit(coll: str, rid: str, doc: dict | None, **fields) -> dict | None:
    """Поля записи: было — из doc, стало — fields. Ничего не меняется — None."""
    was = {k: (doc or {}).get(k) for k in fields}
    if all(norm(was[k]) == norm(v) for k, v in fields.items() if k not in META):
        return None
    return {"c": coll, "id": rid, "was": was, "now": dict(fields)}


def put(coll: str, rid: str, was: dict | None, now_: dict | None) -> dict | None:
    """Запись целиком: завести (was=None), убрать (now_=None), заменить."""
    if was is None and now_ is None:
        return None
    if was is not None and now_ is not None and same(was, now_):
        return None
    strip = lambda d: None if d is None else {k: v for k, v in d.items() if k != "_id"}
    return {"c": coll, "id": rid, "whole": True, "was": strip(was), "now": strip(now_)}


def back(ch: dict) -> dict:
    return {**ch, "was": ch["now"], "now": ch["was"]}


def target(ch: dict) -> set:
    """Что именно тронуто: целая запись или её поля. По этому видно, ложилась
    ли поверх правки другая."""
    at = f"{ch['c']}/{ch['id']}"
    if ch.get("whole"):
        return {at + "/*"}
    return {f"{at}/{k}" for k in ch["now"] if k not in META}


def crosses(a: set, b: set) -> bool:
    if a & b:
        return True
    whole = lambda s: {x[:-2] for x in s if x.endswith("/*")}
    stem = lambda s: {x.rsplit("/", 1)[0] for x in s}
    return bool(whole(a) & stem(b) or whole(b) & stem(a))


async def write(ch: dict) -> None:
    """Одно изменение. Запись не та, что «было», — Stale, ничего не тронуто."""
    coll, rid, was, new = ch["c"], ch["id"], ch["was"], ch["now"]
    if coll not in OWN and coll not in SHARED:
        raise Refuse("bad_target", status=400)
    k, b = key_of(coll), box(coll)
    cur = await b.find_one({k: rid})
    at = f"{coll}/{rid}"
    if ch.get("whole"):
        if (cur is None) != (was is None) or not same(cur, was and {**was, k: rid}):
            raise Stale(at)
        if new is None:
            await b.delete_one({k: rid})
        elif cur is None:
            try:
                await b.insert_one({**new, k: rid})
            except DuplicateKeyError:
                raise Stale(at) from None
        else:
            await b.replace_one({"_id": cur["_id"]}, {**new, k: rid})
        return
    if cur is None or not same({f: cur.get(f) for f in was}, was):
        raise Stale(at)
    # Простые поля — ещё и в условие записи: между чтением и записью успел бы
    # другой процесс, а замок у нас только свой.
    flt = {"_id": cur["_id"]}
    for f in was:
        if f not in META and isinstance(cur.get(f), (str, int, float, bool)):
            flt[f] = cur[f]
    upd: dict = {}
    for f, v in new.items():
        if v is None:
            upd.setdefault("$unset", {})[f] = ""
        else:
            upd.setdefault("$set", {})[f] = v
    if upd and (await b.update_one(flt, upd)).matched_count == 0:
        raise Stale(at)


async def take_back(changes: list) -> None:
    for ch in reversed(changes):
        try:
            await write(back(ch))
        except Exception as e:                               # noqa: BLE001
            log.error(f"[hub] не вернулось: {ch['c']}/{ch['id']}: {type(e).__name__}: {e}")


async def apply(changes: list) -> None:
    """Все изменения или ни одного: на первом же отказе сделанное — назад."""
    done = []
    try:
        for ch in changes:
            await write(ch)
            done.append(ch)
    except BaseException:
        await take_back(done)
        raise


# ── событие ─────────────────────────────────────────────────────────────────
GROUPS = ("Команда", "Машины", "Телефоны", "Сроки", "Прочее")


@dataclass
class Made:
    """Что решила сделать ручка: изменения и слова о них."""
    title: str
    text: str
    group: str
    keys: list
    changes: list
    locked: bool = False              # отменить нельзя: вход выдан, телефон отвязан
    back: str = ""                    # слова возврата: та же строка наоборот
    pairs: list = field(default_factory=list)     # что показать на «Готово»
    open: list = field(default_factory=list)      # что открыть после записи: [страница, id]
    invite: str = ""                  # кому сразу предложить ссылку для входа
    pics: list = field(default_factory=list)      # снимки, которые взял осмотр
    touch: list = field(default_factory=list)     # «запись/поле», тронутые мимо изменений: код входа
    act: object = None                # что ещё сделать этой же правкой (вход, трекер)
    extra: dict = field(default_factory=dict)     # одноразовое: ссылка, код — в журнал не идёт


def event_of(made: Made, by: str, by_id: int = 0) -> dict:
    at = now()
    return {"_id": new_id("ev"), "at": at, "day": today(), "time": clock(at), "by": by, "by_id": int(by_id or 0),
            "group": made.group, "title": made.title, "text": made.text, "back": made.back,
            "keys": list(dict.fromkeys(k for k in made.keys if k)),
            "changes": [c for c in made.changes if c], "touch": list(made.touch), "locked": bool(made.locked)}


async def commit(made: Made, by: str, by_id: int = 0) -> dict:
    """Записать правку и событие о ней. Событие не легло — правка назад: правка,
    которой нет в истории, для владельца — «само поменялось». Действие, которое
    назад не взять (закрыли вход), — последним: к нему строка истории уже есть."""
    ev = event_of(made, by, by_id)
    if made.group not in GROUPS:
        raise ValueError(made.group)
    await apply(ev["changes"])
    written = False
    try:
        await box("hub_events").insert_one(dict(ev))
        written = True
        if made.act:
            await made.act()
    except Exception:
        await take_back(ev["changes"])
        if written:                                          # действие не вышло — и строки о нём нет
            await box("hub_events").delete_one({"_id": ev["_id"]})
        raise
    log.info(f"[hub] {ev['group']}: {ev['title']} · {len(ev['changes'])} изм · {by}")
    return ev


async def events(limit: int = 400, flt: dict | None = None) -> list:
    return await rows("hub_events", flt, sort=[("at", -1)], limit=limit)


async def events_month(month: str) -> list:
    return await rows("hub_events", {"day": {"$gte": month + "-01", "$lte": month + "-31"}},
                      sort=[("at", -1)], limit=5000)


def touched(ev: dict) -> set:
    out = {t for t in ev.get("touch") or []}
    for c in ev.get("changes") or []:
        out |= target(c)
    return out


def undoable(evs: list) -> set:
    """Какие события можно вернуть: не возврат, не вернули, не заперто, и
    поверх него ничего не ложилось. evs — новые сверху, без пропусков."""
    out, later = set(), []
    for ev in evs:
        # Возвращённая правка и её возврат друг друга гасят: под ними всё как было.
        if ev.get("undone") or ev.get("undo_of"):
            continue
        mine = touched(ev)
        if ev.get("changes") and not ev.get("locked") and not any(crosses(mine, x) for x in later):
            out.add(str(ev["_id"]))
        if mine:
            later.append(mine)
    return out


def turned(text: str) -> str:
    """Строка события наоборот: «A · было → стало» → «A · стало → было»."""
    parts = []
    for part in str(text or "").split(" · "):
        two = part.split(" → ")
        parts.append(" → ".join(reversed(two)) if len(two) == 2 else part)
    return " · ".join(parts)


async def undo(eid: str, by: str, by_id: int = 0) -> dict:
    ev = await read("hub_events", eid)
    if not ev:
        raise Refuse("no_event", status=404)
    if ev.get("undone") or ev.get("undo_of") or ev.get("locked") or not ev.get("changes"):
        raise Stale("event")
    after = await events(5000, {"at": {"$gte": ev["at"]}})
    if str(ev["_id"]) not in undoable(after):
        raise Stale("event")
    changes = [back(c) for c in reversed(ev["changes"])]
    await apply(changes)
    at = now()
    rec = {"_id": new_id("ev"), "at": at, "day": today(), "time": clock(at), "by": by, "by_id": int(by_id or 0),
           "group": ev["group"], "title": "Возврат", "text": "Возврат · " + (ev.get("back") or turned(ev.get("text"))),
           "keys": ev["keys"], "changes": changes, "touch": ev.get("touch") or [], "locked": True, "undo_of": eid}
    try:
        await box("hub_events").insert_one(dict(rec))
    except Exception:
        await take_back(changes)
        raise
    await box("hub_events").update_one({"_id": eid}, {"$set": {"undone": True, "undone_at": at, "undone_by": by}})
    log.info(f"[hub] возврат {eid} · {by}")
    return rec


# ── повтор запроса ──────────────────────────────────────────────────────────
async def op_seen(op_id: str) -> dict | None:
    """Этот запрос уже выполнен — чем он кончился. Связь оборвалась на ответе,
    страница послала его снова: второй раз не пишем."""
    if not op_id:
        return None
    return await box("hub_ops").find_one({"_id": op_id})


async def op_done(op_id: str, op: str, event: str, by_id: int = 0, reply: dict | None = None) -> None:
    """reply — ответ без одноразового: повтору отдаём его же."""
    if not op_id:
        return
    try:
        await box("hub_ops").insert_one({"_id": op_id, "op": op, "event": event, "by_id": int(by_id or 0), "at": now(),
                                         "reply": reply or {}})
    except DuplicateKeyError:
        pass


# ── снимки осмотров ─────────────────────────────────────────────────────────
async def photo_add(img: bytes, by_id: int = 0) -> str:
    """Снимок до осмотра: лежит ничьим, пока осмотр его не возьмёт. Не взяли за
    два дня — убираем: закрыли форму, не сохранив."""
    from bson.binary import Binary
    b = box("hub_photos")
    await b.delete_many({"used": False, "at": {"$lt": now() - PHOTO_KEEP}})
    pid = new_id("pic")
    await b.insert_one({"_id": pid, "img": Binary(img), "used": False, "by_id": int(by_id or 0), "at": now()})
    return pid


async def photo_get(pid: str) -> bytes:
    doc = await box("hub_photos").find_one({"_id": pid}) or {}
    return bytes(doc.get("img") or b"")


async def photos_take(ids: list) -> None:
    """Снимки взял осмотр. Отменят осмотр — снимки остаются: запись о нём в
    истории, и вернуть её обратно должно быть чем."""
    if ids:
        await box("hub_photos").update_many({"_id": {"$in": list(ids)}}, {"$set": {"used": True}})


async def photos_known(ids: list) -> bool:
    ids = list(dict.fromkeys(ids))
    return not ids or await box("hub_photos").count_documents({"_id": {"$in": ids}}) == len(ids)
