"""Чаты сотрудников: переписка, группы, приглашения, папки, вложения.

Логика — из пакета «AMBAR Team Messenger» (server/store.py), только база наша:
там SQLite с транзакциями, здесь MongoDB. Правила и тексты отказов те же.

Кто такой сотрудник и кого он видит, решает не этот файл, а team_routes: сюда
приходит уже проверенный человек (Who) со списком тех, кого он видит. Правила
видимости у чатов и звонков одни — call_routes._roster.

Целостность. Сервер — один процесс, поэтому запись идёт по одной под общим
замком (_W), а порядок шагов внутри выбран так, что обрыв посередине ничего не
портит: сначала сообщение, потом всё, что на него ссылается. От повтора запроса
защищают ключ попытки (nonce) и уникальные индексы.

Номера людей. Наружу идёт только случайный id сотрудника. Ключ звонков (у STAR в
нём номер телеграма) остаётся на сервере.
"""
from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import json
import logging
import re
import secrets
import time
from collections import Counter
from datetime import datetime, timezone

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

import db

log = logging.getLogger("team")

MAX_FILE = 10 * 1024 * 1024          # nginx больше десяти мегабайт не пропускает
MAX_TEXT = 4000
PAGE = 100
SEARCH_PAGE = 40
ONLINE_MS = 35_000
ACTIVITY_MS = 6_000
DRAFT_MS = 30 * 60 * 1000            # столько живёт вложение, которое так и не отправили
BACK_MS = 12_000                     # столько удалённое у всех ещё можно вернуть: «Отмена» висит пять секунд, остальное — на связь
MAX_ALBUM = 10                       # фотографий в одном альбоме
FOLDER_TTL = 7 * 24 * 60 * 60 * 1000
MAX_FOLDERS = 30
JPEG_URI = "data:image/jpeg;base64,"
MAX_PICTURE = 32_000                 # знаков вместе с началом: фото контакта и группы — маленький JPEG
MAX_SHELF = 50                       # недавних файлов под скрепкой
MAX_REPORTS = 20                     # жалоб от одного человека за сутки
WALLPAPERS = {t + s for t in ("default", "midnight", "lagoon", "dusk", "graphite", "forest", "love", "photo")
              for s in ("", "-day")}
FOLDER_COLORS = ("", "blue", "green", "orange", "red", "purple", "cyan", "pink")
BAD = "Проверьте введённые данные"
_EMOJI = re.compile("[\U0001f000-\U0001faff\u2300-\u27ff\ufe0f\u200d]+")
_NAME = re.compile(r"@?[A-Za-zА-Яа-яЁё0-9_]{3,32}")
_FOLDER_ID = re.compile(r"direct|group|f_[a-zA-Z0-9_-]{1,96}")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


class Problem(Exception):
    """Отказ, который увидит человек. code — для страницы, когда ей надо
    отличить причину (бывший водитель, нет личного профиля)."""
    def __init__(self, status: int = 400, message: str = BAD, code: str = ""):
        super().__init__(message)
        self.status, self.code = status, code


def need(ok, status: int = 400, message: str = BAD, code: str = ""):
    if not ok:
        raise Problem(status, message, code)


def now() -> int:
    return time.time_ns() // 1_000_000


def token() -> str:
    return secrets.token_hex(16)


def checked(value, size: int = 128, optional: bool = False) -> str:
    need(isinstance(value, str) and len(value) <= size and "\x00" not in value)
    need(not any(0xD800 <= ord(c) <= 0xDFFF for c in value))
    need(optional or value.strip())
    return value.strip()


def number(value) -> int:
    need(type(value) is int and 0 < value < 2 ** 53)
    return value


def checked_picture(value) -> str:
    """Фото контакта или группы: пусто — убрать, иначе настоящий JPEG строкой data:."""
    if value == "":
        return ""
    need(isinstance(value, str))
    need(len(value) <= MAX_PICTURE, 413, "Слишком большое фото")
    need(value.startswith(JPEG_URI), 400, "Нужно фото в формате JPEG")
    payload = value[len(JPEG_URI):]
    try:
        raw = base64.b64decode(payload, validate=True)
    except (ValueError, binascii.Error):
        raise Problem(400, "Некорректное фото") from None
    need(raw.startswith(b"\xff\xd8\xff") and raw.endswith(b"\xff\xd9")
         and base64.b64encode(raw).decode("ascii") == payload, 400, "Некорректное фото")
    return value


def _x():
    x = db._db_or_none()
    need(x is not None, 503, "Не удалось выполнить действие. Повторите позже")
    return x


_W = asyncio.Lock()                  # запись — по одной
_BACK: dict = {}                     # только что удалённое у всех: номер → кто удалил, докуда ждём, каким оно было

# Что о человеке знает team_routes. Ставит setup(): core звонков не импортирует.
ACTIVE = lambda key: False           # работает ли сейчас                      # noqa: E731
PROTECTED = lambda key: True         # в чужую группу — только приглашением     # noqa: E731
LIVE = lambda key: False             # открыто ли приложение                   # noqa: E731


# ── люди ─────────────────────────────────────────────────────────────────────
# Карточки держим в памяти: их десятки, а нужны они на каждый запрос.
_PEOPLE: dict = {}                   # id → карточка
_IDS: dict = {}                      # ключ звонков → id


class Who:
    """Проверенный сотрудник: id, ключ и те, кого он видит (id → строка)."""
    __slots__ = ("id", "key", "name", "sees", "top")

    def __init__(self, uid: str, key: str, name: str, sees: dict, top: bool = False):
        self.id, self.key, self.name, self.sees = uid, key, name, sees
        self.top = top               # человек из STAR: ему видно, кто владелец


def _remember(d: dict) -> dict:
    _PEOPLE[d["_id"]] = d
    _IDS[d["key"]] = d["_id"]
    return d


def sid(key: str) -> str:
    """id сотрудника по ключу звонков; ещё не заведён — пусто."""
    return _IDS.get(key, "")


def person(uid: str) -> dict | None:
    return _PEOPLE.get(uid)


def key_of(uid: str) -> str:
    return (_PEOPLE.get(uid) or {}).get("key", "")


async def load_people() -> int:
    async for d in _x().team_staff.find({}):
        _remember(d)
    return len(_PEOPLE)


async def ensure(rows) -> bool:
    """Завести карточки тем, кого ещё нет: [(ключ, имя)]. True — кто-то новый."""
    rows = [(k, n) for k, n in rows if k]
    if all(k in _IDS and _PEOPLE[_IDS[k]]["name"] == n for k, n in rows):
        return False
    x, fresh = _x(), False
    async with _W:
        for key, name in rows:
            uid = _IDS.get(key)
            if uid is None:
                old = await x.team_staff.find_one({"key": key})
                if old:
                    uid = _remember(old)["_id"]
            if uid is not None:
                if _PEOPLE[uid]["name"] != name:
                    await x.team_staff.update_one({"_id": uid}, {"$set": {"name": name}})
                    _PEOPLE[uid]["name"] = name
                continue
            n = await _next("staff")
            d = {"_id": "p" + secrets.token_hex(9), "key": key, "name": name, "n": n,
                 "canon": await _handle(name), "username": "", "folders": None, "fv": 0,
                 "seen": 0, "at": datetime.now(timezone.utc)}
            await x.team_staff.insert_one(d)
            _remember(d)
            fresh = True
    return fresh


_LATIN = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
                  "a b v g d e e zh z i y k l m n o p r s t u f kh ts ch sh sch  y  e yu ya".split(" ")))


async def _handle(name: str) -> str:
    """Имя пользователя новому сотруднику: его же имя латиницей, а занято — с
    номером («artem», «artem2»). Сменить его человек может сам."""
    word = "".join(_LATIN.get(c, c) for c in name.casefold())
    word = re.sub(r"[^a-z0-9]+", "_", word).strip("_")[:24]
    word = word if len(word) >= 3 else f"staff_{word}".strip("_")
    n = 1
    while await _x().team_staff.find_one({"canon": word + (str(n) if n > 1 else "")}, {"_id": 1}):
        n += 1
    return word + (str(n) if n > 1 else "")


async def _next(what: str) -> int:
    d = await _x().team_counters.find_one_and_update(
        {"_id": what}, {"$inc": {"n": 1}}, upsert=True, return_document=ReturnDocument.AFTER)
    return int(d["n"])


async def ensure_indexes():
    x = _x()
    await x.team_staff.create_index("key", unique=True)
    await x.team_staff.create_index("canon", unique=True)
    await x.team_rooms.create_index("members.u")
    await x.team_rooms.create_index("invites.u")
    await x.team_rooms.create_index("pair", unique=True, sparse=True)
    await x.team_messages.create_index([("room", 1), ("_id", -1)])
    await x.team_messages.create_index([("room", 1), ("author", 1), ("nonce", 1)], unique=True)
    await x.team_messages.create_index("file", sparse=True)
    await x.team_files.create_index([("author", 1), ("msg", 1)])
    await x.team_files.create_index([("asr", 1), ("next", 1)])
    await x.team_files.create_index("blob")
    await x.team_shares.create_index("uid")
    await x.team_contacts.create_index("viewer")
    await x.team_reports.create_index([("reporter", 1), ("ts", -1)])
    await x.team_requests.create_index("at", expireAfterSeconds=30 * 86400)


# ── кто в сети и кто печатает ────────────────────────────────────────────────
# Только в памяти: пережить перезапуск тут нечему. «Был в сети» пишем в карточку.
_PRES: dict = {}                     # id → {сеанс: [когда, чат, что делает]}


def _fresh(uid: str, age: int) -> list:
    edge = now() - age
    return [s for s in _PRES.get(uid, {}).values() if s[0] > edge]


def online(uid: str) -> bool:
    d = _PEOPLE.get(uid)
    return bool(d) and ACTIVE(d["key"]) and (bool(_fresh(uid, ONLINE_MS)) or bool(LIVE(d["key"])))


async def saw(uid: str, force: bool = False):
    """Отметить, что человек был здесь. В базу — не чаще раза в минуту."""
    d = _PEOPLE.get(uid)
    if not d:
        return
    t = now()
    if force or t - int(d.get("seen") or 0) > 60_000:
        d["seen"] = t
        await _x().team_staff.update_one({"_id": uid}, {"$set": {"seen": t}})


def _activity(room: dict, me: dict) -> dict:
    out = {}
    if me.get("hidden"):
        return out
    edge = max(now() - ACTIVITY_MS, int(me.get("clearedAt") or 0))
    for m in room["members"]:
        if m["u"] == me["u"] or not ACTIVE(key_of(m["u"])):
            continue
        does = [s[2] for s in _PRES.get(m["u"], {}).values()
                if s[0] > edge and s[1] == room["_id"] and s[2]]
        if does:                     # пишет с одного устройства, печатает с другого — важнее запись
            out[m["u"]] = "recording" if "recording" in does else "typing"
    return out


def drop_presence(uid: str, room: str = ""):
    """Человек ушёл из чата (room) или лишился доступа (без room)."""
    if not room:
        _PRES.pop(uid, None)
        return
    for s in _PRES.get(uid, {}).values():
        if s[1] == room:
            s[1] = s[2] = None


# ── чаты: участники и границы видимого ───────────────────────────────────────
def member(room: dict, uid: str) -> dict | None:
    return next((m for m in room["members"] if m["u"] == uid), None)


def floor(m: dict) -> int:
    """Ниже этого номера человек сообщений не видит: их не было при нём или он
    очистил историю у себя."""
    return max(int(m.get("after") or 0), int(m.get("cleared") or 0))


class Sight:
    """Что человек видит в чате: всё новее его границы, кроме удалённого им у себя."""
    __slots__ = ("low", "gone")

    def __init__(self, m: dict):
        self.low, self.gone = floor(m), frozenset(m.get("gone") or ())

    def __contains__(self, mid: int) -> bool:
        return mid > self.low and mid not in self.gone

    def ids(self, past: int = 0, before: int | None = None) -> dict:
        """То же условием к базе: новее past и старше before."""
        q = {"$gt": max(self.low, past)}
        if before is not None:
            q["$lt"] = before
        if self.gone:
            q["$nin"] = list(self.gone)
        return q


def _new_member(uid: str, after: int) -> dict:
    return {"u": uid, "after": after, "seen": 0, "cleared": 0, "clearedAt": 0, "pinnedAt": 0,
            "wallpaper": "default", "manual": False, "muted": False, "archived": False, "hidden": False}


def owner(room: dict) -> str | None:
    """Кто управляет группой сейчас. Создатель уволен или уехал — самый давний
    из оставшихся; выданные прежним приглашения при этом не действуют."""
    if room.get("pair"):
        return None
    own = room.get("owner")
    if own and member(room, own) and ACTIVE(key_of(own)):
        return own
    return next((m["u"] for m in room["members"] if ACTIVE(key_of(m["u"]))), None)


def present(room: dict, uid: str = "") -> list:
    """Участники, как их видят остальные: уехавших и уволенных в группе нет
    (владелец, 30 сен 2026: уехавшие нигде не указываются). Вернётся — снова в
    ней. Чат на двоих остаётся чатом на двоих."""
    if room.get("pair"):
        return room["members"]
    return [m for m in room["members"] if m["u"] == uid or ACTIVE(key_of(m["u"]))]


def _pending(room: dict) -> list:
    own = owner(room)
    return [i for i in room.get("invites") or [] if own and i["from"] == own and not member(room, i["u"])]


async def _access(who: Who, rid) -> tuple[dict, dict]:
    r = await _x().team_rooms.find_one({"_id": checked(rid), "members.u": who.id})
    need(r, 403, "Нет доступа к чату")
    return r, member(r, who.id)


async def _save(room: dict, *fields):
    await _x().team_rooms.update_one({"_id": room["_id"]}, {"$set": {f: room.get(f) for f in fields}})


# ── последние сообщения чата — в памяти ──────────────────────────────────────
# Версия хвоста меняется при любой правке сообщений. По ней же страница узнаёт,
# что её копия устарела, и заново получает только такие чаты.
_BOOT = secrets.token_hex(3)
_VER: dict = {}
_TAIL: dict = {}
_TAIL_MAX = 300


class Tail:
    __slots__ = ("ver", "msgs", "pins", "full", "counts")

    def __init__(self, ver, msgs, pins, full):
        self.ver, self.msgs, self.pins, self.full = ver, msgs, pins, full
        self.counts = {}             # (граница, кто) → непрочитанных старше хвоста


def _stale(rid: str):
    _VER[rid] = _VER.get(rid, 0) + 1
    _TAIL.pop(rid, None)


def _shape(m: dict, files: dict) -> dict:
    """Сообщение для страницы, пока без того, что зависит от читающего."""
    f = files.get(m.get("file")) if m.get("file") else None
    out = {"id": m["_id"], "author": m["author"], "ts": m["ts"], "text": m["text"],
           "reply": m.get("reply"), "edited": bool(m.get("edited")), "deleted": bool(m.get("deleted")),
           "forwarded": bool(m.get("forwarded")), "file": None, "reactions": {}}
    if f:
        out["file"] = {"id": f["_id"], "name": f["name"], "mime": f["mime"], "size": f["size"],
                       "duration": f.get("duration") or 0, "voice": bool(f.get("voice")),
                       "transcript": f.get("transcript") or "", "asr": f.get("asr") or "off"}
        if f.get("wave"):
            out["file"]["waveform"] = f["wave"]
        if f.get("round"):
            out["file"]["round"] = True
        if f.get("w"):
            out["file"].update(w=f["w"], h=f["h"])
        if f.get("doc"):
            out["file"]["doc"] = True
        if m.get("heard") is not None:
            out["_heard"] = m["heard"]
    for r in m.get("re") or []:
        out["reactions"].setdefault(r["e"], []).append(r["u"])
    if m.get("card") and not out["deleted"]:
        out["_card"] = m["card"]
    if m.get("album") and not out["deleted"]:
        out["album"] = m["album"]
    return out


async def _shaped(rows: list) -> list:
    ids = [m["file"] for m in rows if m.get("file")]
    files = {f["_id"]: f async for f in _x().team_files.find({"_id": {"$in": ids}})} if ids else {}
    return [_shape(m, files) for m in rows]


async def _tail(rid: str) -> Tail:
    for _ in range(4):
        t = _TAIL.get(rid)
        if t:
            return t
        ver, x = _VER.get(rid, 0), _x()
        rows = await x.team_messages.find({"room": rid}).sort("_id", -1).limit(PAGE + 1).to_list(PAGE + 1)
        full = len(rows) <= PAGE
        rows = rows[:PAGE][::-1]
        room = await x.team_rooms.find_one({"_id": rid}, {"pins": 1}) or {}
        ids = list(room.get("pins") or [])
        pinned = {m["_id"]: m async for m in x.team_messages.find({"_id": {"$in": ids}, "deleted": False})} \
            if ids else {}
        t = Tail(f"{_BOOT}{ver:x}", await _shaped(rows),
                 await _shaped([pinned[i] for i in reversed(ids) if i in pinned]), full)
        if _VER.get(rid, 0) == ver:                          # пока читали, никто не менял
            if len(_TAIL) >= _TAIL_MAX:
                _TAIL.pop(next(iter(_TAIL)))
            _TAIL[rid] = t
            return t
    return t


def _for(uid: str, m: dict, sees: Sight) -> dict:
    """То же сообщение глазами конкретного человека."""
    card, heard = m.get("_card"), m.get("_heard")
    if not card and heard is None and not (m["reply"] and m["reply"] not in sees):
        return m
    m = {k: v for k, v in m.items() if k not in ("_card", "_heard")}
    # Точка у длительности: чужое не слушал я, своё — ещё никто.
    if heard is not None and (not heard if m["author"] == uid else uid not in heard):
        m["unheard"] = True
    if m["reply"] and m["reply"] not in sees:
        m["reply"] = None            # на что отвечают, было до него или он это удалил
    if card:
        m["folder"] = {"name": card["name"], "id": folder_target(uid, m["author"], card["source"], card["digest"])}
    return m


def _view(uid: str, msgs: list, sees: Sight) -> list:
    return [_for(uid, m, sees) for m in msgs if m["id"] in sees]


async def _recent(uid: str, rid: str, t: Tail, sees: Sight) -> list:
    """Последняя сотня глазами человека. Место удалённых у себя занимают сообщения
    постарше: получив меньше сотни, страница решит, что выше ничего нет."""
    rows = _view(uid, t.msgs, sees)
    if t.full or not any(m["id"] in sees.gone for m in t.msgs):
        return rows
    more = await _x().team_messages.find({"room": rid, "_id": sees.ids(before=t.msgs[0]["id"])}) \
        .sort("_id", -1).limit(len(t.msgs) - len(rows)).to_list(PAGE)
    return _view(uid, await _shaped(more[::-1]), sees) + rows


async def _unread(room: dict, me: dict, t: Tail) -> int:
    sees = Sight(me)
    edge = max(int(me.get("seen") or 0), sees.low)
    n = sum(1 for m in t.msgs if m["id"] > edge and m["id"] in sees and m["author"] != me["u"] and not m["deleted"])
    if t.full or not t.msgs or t.msgs[0]["id"] <= edge + 1:
        return n
    k = (edge, me["u"], len(sees.gone))
    if k not in t.counts:
        t.counts[k] = await _x().team_messages.count_documents(
            {"room": room["_id"], "_id": sees.ids(edge, t.msgs[0]["id"]),
             "author": {"$ne": me["u"]}, "deleted": False})
    return n + t.counts[k]


async def badge(uid: str) -> int:
    """Число на кнопке «Связь»: непрочитанные сообщения (без архива и чатов без
    звука) и приглашения."""
    n = 0
    async for r in _x().team_rooms.find({"members.u": uid}):
        me = member(r, uid)
        if me.get("archived") or me.get("muted") or me.get("hidden"):
            continue
        n += max(1 if me.get("manual") else 0, await _unread(r, me, await _tail(r["_id"])))
    async for r in _x().team_rooms.find({"invites.u": uid}):
        n += any(i["u"] == uid for i in _pending(r))
    return n


# ── снимок для страницы ──────────────────────────────────────────────────────
def _user(who: Who, uid: str) -> dict | None:
    d = _PEOPLE.get(uid)
    if not d:
        return None
    row, key = who.sees.get(uid), d["key"]
    works = ACTIVE(key)
    on = online(uid)
    out = {"id": uid, "name": (row or {}).get("name") or d["name"], "role": role(who, key),
           "inviteOnly": bool(PROTECTED(key)), "username": d.get("username") or d["canon"],
           "staffCode": str(100000 + int(d["n"])), "online": on,
           "lastSeen": None if on or not works else (_last_seen(d) or None)}
    if (row or {}).get("where"):
        out["district"] = row["where"]
    if uid != who.id and row is None:
        out["aside"] = True          # знаком только по общему чату: в «Контактах» его нет
    return out


# Когда приложение закрылось, первым узнаёт сокет звонков.
LAST = lambda key: 0                                                            # noqa: E731


def _last_seen(d: dict) -> int:
    return max(int(d.get("seen") or 0), int(LAST(d["key"]) or 0))


def role(who: Who, key: str) -> str:
    """Роль словами пакета. Водителям и операторам владелец подписан, как и в
    звонках, «старшим»: кто из STAR владелец, видно только внутри STAR."""
    kind = key.partition(":")[0]
    if kind == "drv":
        return "driver"
    if kind == "op":
        return "op"
    return "owner" if who.top and OWNER(key) else "star"


OWNER = lambda key: False                                                       # noqa: E731


def wallpaper(room: dict, me: dict) -> str:
    """Фон чата для человека: свой (фото с его телефона или выбранный до общих
    тем) — иначе общая тема чата."""
    mine = me.get("wallpaper") or "default"
    return mine if mine != "default" else (room.get("theme") or "default")


async def state(who: Who, have: dict | None = None, pics=None) -> dict:
    """Всё, что показывает страница. have — {чат: версия}: сообщения чата, копия
    которого у страницы свежая, второй раз не шлём. pics — фото, которые у
    страницы уже есть (их метки): такие идут меткой «#…», а не картинкой."""
    have = have if isinstance(have, dict) else {}
    x = _x()
    rooms = await x.team_rooms.find({"members.u": who.id}).to_list(None)
    rooms.sort(key=lambda r: (int(member(r, who.id).get("pinnedAt") or 0), int(r.get("at") or 0), r["_id"]),
               reverse=True)
    tails = await asyncio.gather(*(_tail(r["_id"]) for r in rooms))
    known, out = {who.id, *who.sees}, []
    for r, t in zip(rooms, tails):
        me, own = member(r, who.id), owner(r)
        sees, inside = Sight(me), present(r, who.id)
        low = sees.low
        known.update(m["u"] for m in inside)
        known.update(m["author"] for m in t.msgs if m["id"] > low)
        d = {"id": r["_id"], "historyRev": f"{low}.{int(r.get('arch') or 0) + int(me.get('arch') or 0)}",
             "type": "direct" if r.get("pair") else "group", "name": r.get("name") or "", "owner": own,
             "members": [m["u"] for m in inside],
             "pending": [i["u"] for i in _pending(r)] if own == who.id else [],
             "read": {m["u"]: int(m.get("seen") or 0) for m in inside},
             # Чужую границу «очистил у себя» не показываем — только когда человек вошёл.
             "since": {m["u"]: low if m["u"] == who.id else int(m.get("after") or 0) for m in inside},
             "unread": await _unread(r, me, t), "pinnedAt": int(me.get("pinnedAt") or 0),
             "wallpaper": wallpaper(r, me), "manualUnread": bool(me.get("manual")),
             "muted": bool(me.get("muted")), "archived": bool(me.get("archived")),
             "hidden": bool(me.get("hidden")), "activity": _activity(r, me),
             "v": f"{t.ver}.{low}.{len(sees.gone)}"}
        if not r.get("pair"):
            d["picture"] = r.get("picture") or ""
        known.update(d["pending"])
        if have.get(r["_id"]) != d["v"]:
            d["messages"] = await _recent(who.id, r["_id"], t, sees)
            d["pins"] = _view(who.id, t.pins, sees)
        out.append(d)
    invites = []
    async for r in x.team_rooms.find({"invites.u": who.id}):
        for i in _pending(r):
            if i["u"] == who.id:
                invites.append({"id": r["_id"], "name": r.get("name") or "", "from": i["from"]})
                known.add(i["from"])
    d = _PEOPLE[who.id]
    folders = _folders(d)
    _keep(folders, {r["id"] for r in out if not r["hidden"]})
    first = [who.id, *who.sees]
    users = [u for u in (_user(who, i) for i in [*first, *sorted(known.difference(first))]) if u]
    # Имя, заметка и фото, которые человек сам дал другому, видит только он.
    mine = {c["target"]: c async for c in x.team_contacts.find({"viewer": who.id})}
    for u in users:
        c = mine.get(u["id"])
        if c:
            u["contact"] = {k: c.get(k) or "" for k in ("first", "last", "note", "picture")}
            u["originalName"] = u["name"]
            u["name"] = " ".join((u["contact"]["first"], u["contact"]["last"])).strip() or u["originalName"]
    res = {"me": who.id, "users": users, "rooms": out, "invites": invites,
           "folders": folders, "folderVersion": int(d.get("fv") or 0)}
    if isinstance(pics, list):
        has, fresh = {h for h in pics if isinstance(h, str)}, {}

        def ref(data: str) -> str:
            if not data:
                return ""
            h = hashlib.sha1(data.encode()).hexdigest()[:20]
            if h not in has:
                fresh[h] = data
            return "#" + h
        for u in users:
            if u.get("contact"):
                u["contact"]["picture"] = ref(u["contact"]["picture"])
        for d in out:
            if d.get("picture"):
                d["picture"] = ref(d["picture"])
        res["pictures"] = fresh
    return res


async def history(who: Who, rid, before) -> dict:
    r, me = await _access(who, rid)
    sees = Sight(me)
    rows = await _x().team_messages.find({"room": r["_id"], "_id": sees.ids(before=number(before))}) \
        .sort("_id", -1).limit(PAGE).to_list(PAGE)
    return {"messages": _view(who.id, await _shaped(rows[::-1]), sees)}


def _words(text: str, f: dict | None = None) -> str:
    """Строка для поиска: текст, расшифровка и имя файла — по строке на каждое,
    чтобы запрос не нашёлся на стыке."""
    parts = [text or ""] + ([f.get("transcript") or "", f.get("name") or ""] if f else [])
    return "\n".join(p for p in parts if p).casefold()


async def search(who: Who, query, before=None, archived=False) -> dict:
    need(type(archived) is bool)
    term = checked(query, 160).casefold()
    need("\n" not in term)
    x, sees = _x(), {}
    async for r in x.team_rooms.find({"members.u": who.id}, {"members": 1}):
        me = member(r, who.id)
        if not me.get("hidden") and (me.get("archived") or not archived):
            sees[r["_id"]] = Sight(me)
    if not sees:
        return {"hits": [], "next": None}
    q = {"room": {"$in": list(sees)}, "deleted": False, "s": {"$regex": re.escape(term)}}
    if before is not None:
        q["_id"] = {"$lt": number(before)}
    rows = []
    async for m in x.team_messages.find(q).sort("_id", -1):
        if m["_id"] in sees[m["room"]]:
            rows.append(m)
            if len(rows) > SEARCH_PAGE:
                break
    more = len(rows) > SEARCH_PAGE
    rows = rows[:SEARCH_PAGE]
    ids = [m["file"] for m in rows if m.get("file")]
    files = {f["_id"]: f async for f in x.team_files.find({"_id": {"$in": ids}})} if ids else {}
    hits = []
    for m in rows:
        hit = {"room": m["room"], "id": m["_id"], "author": m["author"], "ts": m["ts"], "text": m["text"]}
        f = files.get(m.get("file"))
        if f:
            hit["file"] = {"name": f["name"], "mime": f["mime"], "voice": bool(f.get("voice")),
                           "transcript": f.get("transcript") or "", "asr": f.get("asr") or "off"}
            hit["file"].update({k: True for k in ("round", "doc") if f.get(k)})
        hits.append(hit)
    return {"hits": hits, "next": hits[-1]["id"] if more else None}


# ── папки ────────────────────────────────────────────────────────────────────
def _folders(d: dict) -> list:
    if d.get("folders") is not None:
        return json.loads(json.dumps(d["folders"]))          # копия: дальше её правят
    return [{"id": k, "name": n, "types": [k], "include": [], "exclude": [], "color": ""}
            for k, n in (("direct", "Личные"), ("group", "Группы"))]


def _keep(folders: list, visible: set):
    for f in folders:
        for side in ("include", "exclude"):
            f[side] = [r for r in f[side] if r in visible]


async def _save_folders(uid: str, folders: list):
    d = _PEOPLE[uid]
    fv = int(d.get("fv") or 0) + 1
    x = _x()
    await x.team_staff.update_one({"_id": uid}, {"$set": {"folders": folders, "fv": fv}})
    d["folders"], d["fv"] = folders, fv
    await x.team_shares.delete_many({"uid": uid})            # набор другой — прежние коды не действуют


async def _forget_room(uid: str, rid: str):
    if uid not in _PEOPLE:
        return
    folders = _folders(_PEOPLE[uid])
    if any(rid in f["include"] or rid in f["exclude"] for f in folders):
        for f in folders:
            for side in ("include", "exclude"):
                f[side] = [r for r in f[side] if r != rid]
        await _save_folders(uid, folders)


async def _folder_rooms(uid: str) -> list:
    return [(r, member(r, uid)) async for r in _x().team_rooms.find({"members.u": uid})
            if not member(r, uid).get("hidden")]


def _valid_folders(raw, visible: set) -> list:
    need(isinstance(raw, list) and len(raw) <= MAX_FOLDERS, 400, "Допустимо до 30 папок")
    out, ids = [], set()
    for item in raw:
        need(isinstance(item, dict))
        fid = item.get("id")
        need(isinstance(fid, str) and _FOLDER_ID.fullmatch(fid) and fid not in ids, 400,
             "Недопустимый или повторный идентификатор папки")
        ids.add(fid)
        name = checked(item.get("name"), 32)
        need(not _CONTROL.search(name))
        color = item.get("color", "")
        need(color in FOLDER_COLORS)
        f = {"id": fid, "name": name, "color": color}
        for side in ("types", "include", "exclude"):
            values = item.get(side)
            need(isinstance(values, list) and all(isinstance(s, str) for s in values))
            need(len(set(values)) == len(values))
            if side == "types":
                need(set(values) <= {"direct", "group"})
            else:
                need(set(values) <= visible, 403, "Один из чатов недоступен")
            f[side] = values
        need(not set(f["include"]) & set(f["exclude"]), 400,
             "Один и тот же чат нельзя добавить и исключить одновременно")
        out.append(f)
    return out


def folder_digest(code) -> str:
    return hashlib.sha256(checked(code).encode()).hexdigest()


def folder_target(actor: str, own: str, source: str, digest: str) -> str:
    """id копии чужой папки: свой у каждого получателя, чужих номеров не выдаёт."""
    if actor == own:
        return source
    return "f_" + hashlib.sha256(f"importFolder:{digest}:{actor}".encode()).hexdigest()[:32]


async def _shared(digest: str) -> tuple[str, dict]:
    row = await _x().team_shares.find_one({"_id": digest})
    d = _PEOPLE.get((row or {}).get("uid"))
    ok = row and row["expires"] > now() and d and ACTIVE(d["key"]) and int(d.get("fv") or 0) == row["version"]
    f = next((f for f in _folders(d) if f["id"] == row["folder"]), None) if ok else None
    need(f, 404, "Код недействителен или истёк")
    return d["_id"], f


async def _preview_folder(who: Who, digest: str) -> dict:
    own, f = await _shared(digest)
    # Чужих чатов не раскрываем: из правил остаются только общие группы.
    mine = {r["_id"] for r, _m in await _folder_rooms(who.id) if not r.get("pair")}
    theirs = {r["_id"] for r, _m in await _folder_rooms(own) if not r.get("pair")}
    _keep([f], mine & theirs)
    return {"folderId": folder_target(who.id, own, f["id"], digest),
            "folder": {k: f[k] for k in ("name", "types", "include", "exclude", "color")}}


async def _folder_command(who: Who, op: str, p: dict) -> dict:
    d = _PEOPLE[who.id]
    version, folders = int(d.get("fv") or 0), _folders(d)
    asked = p.get("version")
    need(type(asked) is int and asked >= 0)
    need(asked == version, 409, "Настройки папок изменились. Обновите список")
    if op == "setFolders":
        visible = {r["_id"] for r, _m in await _folder_rooms(who.id)}
        await _save_folders(who.id, _valid_folders(p.get("folders"), visible))
        return {"ok": True, "room": None, "folderVersion": version + 1}
    fid = p.get("folder")
    f = next((f for f in folders if f["id"] == fid), None)
    if op == "shareFolder":
        need(f, 404, "Папка недоступна")
        code, t, x = token(), now(), _x()
        await x.team_shares.delete_many({"expires": {"$lte": t}})
        await x.team_shares.insert_one({"_id": folder_digest(code), "uid": who.id, "version": version,
                                        "folder": fid, "expires": t + FOLDER_TTL})
        return {"code": code}
    need(f or fid == "all", 404, "Папка недоступна")
    action = p.get("action")
    need(action in ("read", "mute", "unmute"))
    for r, me in await _folder_rooms(who.id):
        kind = "direct" if r.get("pair") else "group"
        if me.get("archived") or (f and r["_id"] in f["exclude"]):
            continue
        if f and kind not in f["types"] and r["_id"] not in f["include"]:
            continue
        if action == "read":
            await _mark(r, me, False)
        else:
            me["muted"] = action == "mute"
            await _save(r, "members")
    return {"ok": True, "room": None}


async def _import_folder(who: Who, p: dict) -> dict:
    r, me = await _access(who, p.get("room"))
    m = await _message(r, me, p.get("id"))
    need(not m.get("deleted") and m.get("card"), 404, "Карточка папки недоступна")
    card = m["card"]
    target = folder_target(who.id, m["author"], card["source"], card["digest"])
    folders = _folders(_PEOPLE[who.id])
    # Добавленная раньше копия — уже своя папка: повтор её не трогает.
    if not any(f["id"] == target for f in folders):
        seen = await _preview_folder(who, card["digest"])
        need(seen["folderId"] == target, 404, "Карточка папки недоступна")
        need(len(folders) < MAX_FOLDERS, 400, "Допустимо до 30 папок")
        folders.append({"id": target, **seen["folder"]})
        await _save_folders(who.id, folders)
    return {"room": r["_id"], "folderId": target}


# ── сообщения ────────────────────────────────────────────────────────────────
async def _message(room: dict, me: dict, mid) -> dict:
    mid = number(mid)
    m = await _x().team_messages.find_one({"_id": mid, "room": room["_id"]}) if mid in Sight(me) else None
    need(m, 404, "Сообщение недоступно")
    return m


async def _changed(room: dict, mid: int):
    """Правка сообщения: снять хвост, а если оно старше сотни последних —
    сменить версию архива, иначе открытая у кого-то история осталась бы прежней."""
    t = await _tail(room["_id"])
    if t.msgs and mid < t.msgs[0]["id"]:
        await _x().team_rooms.update_one({"_id": room["_id"]}, {"$inc": {"arch": 1}})
    _stale(room["_id"])


async def _last_id(rid: str, me: dict | None = None, past: int = 0) -> int:
    """Последнее сообщение чата — новее past и глазами человека, если он назван."""
    d = await _x().team_messages.find({"room": rid, "_id": Sight(me or {}).ids(past)}, {"_id": 1}) \
        .sort("_id", -1).limit(1).to_list(1)
    return d[0]["_id"] if d else 0


async def _post(fx: "Fx", room: dict, author: str, text: str, *, nonce: str, fp: str, reply=None,
                file: dict | None = None, card: dict | None = None, forwarded: bool = False,
                album: str = "", ts: int | None = None) -> int:
    """Записать сообщение. Оно возвращает чат всем, кто убрал его из списка.
    album — общий ключ фотографий одного альбома, ts — их общее время."""
    x, mid = _x(), await _next("message")
    m = {"_id": mid, "room": room["_id"], "author": author, "ts": ts or now(), "text": text, "reply": reply,
         "nonce": nonce, "fp": fp, "edited": False, "deleted": False, "forwarded": forwarded, "re": [],
         "s": _words(text, file)}
    if file:
        m["file"] = file["_id"]
        if file.get("voice") or file.get("round"):
            m["heard"] = []                                  # кто прослушал; у сообщений постарше поля нет — и точки тоже
    if card:
        m["card"] = card
    if album:
        m["album"] = album
    await x.team_messages.insert_one(m)
    if file:
        await x.team_files.update_one({"_id": file["_id"]}, {"$set": {"msg": mid}})
        fx.voice |= file.get("asr") == "queued"
    fields = {"lastAt": m["ts"]}
    if any(k.get("hidden") for k in room["members"]):
        for k in room["members"]:
            k["hidden"] = False
        fields["members"] = room["members"]
    await x.team_rooms.update_one({"_id": room["_id"]}, {"$set": fields})
    _stale(room["_id"])
    fx.room(room)
    if (room["_id"], author) not in fx.news:                 # альбом — одна новость, а не десять
        fx.news.append((room["_id"], author))
    return mid


async def _drop_file(fx: "Fx", fid):
    """Убрать вложение. Сами байты могут быть общими с пересланной копией."""
    if not fid:
        return
    x = _x()
    f = await x.team_files.find_one({"_id": fid})
    if not f:
        return
    await x.team_files.delete_one({"_id": fid})
    if f["blob"] not in _kept() and not await x.team_files.find_one({"blob": f["blob"]}, {"_id": 1}):
        fx.unlink.append(f["blob"])


async def _redact(fx: "Fx", who: Who, room: dict, m: dict):
    """Стереть у всех. Подлинник ещё BACK_MS лежит в памяти, а байты вложения — на диске: человек может передумать."""
    if m.get("deleted"):
        return
    x, mid, pins = _x(), m["_id"], room.get("pins") or []
    file = await x.team_files.find_one({"_id": m["file"]}) if m.get("file") else None
    _BACK[mid] = {"by": who.id, "till": now() + BACK_MS, "m": m, "file": file, "pin": pins.index(mid) if mid in pins else None}
    fx.back = True
    await x.team_messages.update_one({"_id": mid}, {
        "$set": {"deleted": True, "text": "", "s": "", "edited": False, "reply": None,
                 "forwarded": False, "re": []}, "$unset": {"file": "", "card": "", "album": "", "heard": ""}})
    if mid in pins:
        room["pins"] = [p for p in pins if p != mid]
        await _save(room, "pins")
    if file:
        await x.team_files.delete_one({"_id": file["_id"]})
    await _changed(room, mid)


async def _bring_back(fx: "Fx", who: Who, r: dict, me: dict, ids):
    """Вернуть то, что сам только что удалил у всех, — каким оно было: с вложением, реакциями и закрепом."""
    # Повтор после обрыва: уже вернулось — не ошибка.
    items = [m for m in await _picked(r, me, ids) if m.get("deleted")]
    kept = [_BACK.get(m["_id"]) for m in items]
    need(all(k and k["by"] == who.id and k["till"] > now() for k in kept), 409, "Вернуть уже нельзя")
    x = _x()
    for k in reversed(kept):                                 # закрепы встают по своим местам с конца
        m, file, pins = k["m"], k["file"], list(r.get("pins") or [])
        if file:
            await x.team_files.insert_one(file)
            fx.voice |= file.get("asr") == "queued"
        await x.team_messages.update_one({"_id": m["_id"]}, {"$set": {n: v for n, v in m.items() if n != "_id"}})
        del _BACK[m["_id"]]
        if k["pin"] is not None and len(pins) < 10:
            r["pins"] = pins[:k["pin"]] + [m["_id"]] + pins[k["pin"]:]
            await _save(r, "pins")
        await _changed(r, m["_id"])


def _kept() -> set:
    """Байты, которые ждут, не передумает ли человек."""
    return {k["file"]["blob"] for k in _BACK.values() if k["file"]}


async def let_go() -> list:
    """Срок вернуть вышел — забыть. → байты, которые больше никому не нужны."""
    async with _W:
        late = [mid for mid, k in _BACK.items() if k["till"] <= now()]
        blobs = {k["file"]["blob"] for k in map(_BACK.pop, late) if k["file"]} - _kept()
        return [b for b in blobs if not await _x().team_files.find_one({"blob": b}, {"_id": 1})]


async def _picked(room: dict, me: dict, ids) -> list:
    need(isinstance(ids, list) and 1 <= len(ids) <= 20, 400, "Выберите от 1 до 20 сообщений")
    mids = sorted(number(i) for i in ids)
    need(len(set(mids)) == len(mids))
    return [await _message(room, me, i) for i in mids]


def _reaches(r: dict):
    """Уволенному или уехавшему не пишем: доступа у него нет, он не прочтёт."""
    need(not r.get("pair") or all(ACTIVE(key_of(m["u"])) for m in r["members"]), 409,
         "Сейчас не в команде")


def _key(*parts) -> str:
    """Имя, которое не придумывают заново: из одних и тех же данных выходит то же самое."""
    return hashlib.sha256(":".join(map(str, parts)).encode()).hexdigest()


async def _draft(who: Who, r: dict, fid: str) -> dict:
    """Своё загруженное и ещё не отправленное вложение этого чата."""
    f = await _x().team_files.find_one({"_id": fid, "room": r["_id"], "author": who.id, "msg": None,
                                        "ts": {"$gte": now() - DRAFT_MS}})
    need(f and not await _x().team_messages.find_one({"file": fid}, {"_id": 1}), 409,
         "Файл недоступен. Выберите его заново")
    return f


async def _send_album(fx: "Fx", who: Who, r: dict, me: dict, p: dict) -> int:
    """От двух до десяти фотографий одной отправкой: у каждой своё сообщение, ключ
    альбома общий, подпись и ответ — у первой. → номер первой."""
    x, ids, reply = _x(), p["files"], p.get("reply")
    need("file" not in p and "folderCode" not in p, 400, "Отправьте альбом отдельно")
    need(isinstance(ids, list) and 2 <= len(ids) <= MAX_ALBUM, 400, f"Выберите от 2 до {MAX_ALBUM} фотографий")
    ids = [checked(i) for i in ids]
    need(len(set(ids)) == len(ids), 400, "Вложения не должны повторяться")
    text = checked(p.get("text", ""), MAX_TEXT, optional=True)
    reply = number(reply) if reply is not None else None
    nonce = _nonce(p)
    fp = hashlib.sha256(json.dumps([text, ids, reply]).encode()).hexdigest()
    album = _key("album", r["_id"], who.id, nonce)[:24]
    # Имена остальных снимков — из имени первого: повтор после обрыва допишет недостающие.
    names = [nonce] + ["al_" + _key(r["_id"], who.id, nonce, i) for i in range(1, len(ids))]
    there = {m["nonce"]: m async for m in x.team_messages.find(
        {"room": r["_id"], "author": who.id, "nonce": {"$in": names}}, {"nonce": 1, "fp": 1, "ts": 1})}
    first = there.get(nonce)
    if first:
        need(first["fp"] == fp, 409, "Этот идентификатор уже использован")
        if len(there) == len(ids):
            return first["_id"]
    _reaches(r)
    if reply is not None and not first:
        need(not (await _message(r, me, reply)).get("deleted"), 404, "Исходное сообщение удалено")
    # Сначала проверяем все снимки, потом пишем: отказ не оставит в чате половину альбома.
    files = {}
    for name, fid in zip(names, ids):
        if name not in there:
            files[name] = await _draft(who, r, fid)
            need(files[name]["mime"].startswith("image/") and not files[name].get("doc"), 415,
                 "В альбом можно добавить только фотографии")
    ts, mid = first["ts"] if first else now(), first["_id"] if first else 0
    for i, name in enumerate(names):
        if name in files:
            n = await _post(fx, r, who.id, "" if i else text, nonce=name, fp=fp, reply=None if i else reply,
                            file=files[name], album=album, ts=ts)
            mid = mid or n
    return mid


async def _copy(src: dict, rid: str, uid: str) -> dict:
    """Вложение ещё раз: байты общие, а права и имя — свои."""
    file = {**src, "_id": token(), "room": rid, "author": uid, "ts": now(), "msg": None, "tries": 0, "next": 0}
    await _x().team_files.insert_one(file)
    return file


def _nonce(p: dict) -> str:
    nonce = checked(p.get("nonce"))
    need(not nonce.startswith(("fw_", "al_")))               # так подписаны пересланные копии и снимки альбома
    return nonce


async def _send(fx: "Fx", who: Who, r: dict, me: dict, p: dict):
    """`again` — файл, который уже есть в переписке: уходит без загрузки."""
    x = _x()
    text = checked(p.get("text", ""), MAX_TEXT, optional=True)
    nonce = _nonce(p)
    fid, again, reply = p.get("file") or None, p.get("again") or None, p.get("reply")
    fid = checked(fid) if fid is not None else None
    reply = number(reply) if reply is not None else None
    body, digest = [text, fid, reply], None
    if again is not None:
        need(not fid and "folderCode" not in p, 400, "Отправьте файл отдельным сообщением")
        again = checked(again)
        body.append("again:" + again)
    if "folderCode" in p:
        need(not text and not fid, 400, "Отправьте папку отдельным сообщением")
        digest = folder_digest(p["folderCode"])
        body.append(digest)
    need(text or fid or again or digest, 400, "Введите сообщение или прикрепите файл")
    fp = hashlib.sha256(json.dumps(body).encode()).hexdigest()
    old = await x.team_messages.find_one({"room": r["_id"], "author": who.id, "nonce": nonce}, {"fp": 1})
    if old:                                                  # ответ потерялся по дороге, пришёл повтор
        need(old["fp"] == fp, 409, "Этот идентификатор уже использован")
        return
    _reaches(r)
    if reply is not None:
        need(not (await _message(r, me, reply)).get("deleted"), 404, "Исходное сообщение удалено")
    card = file = None
    if digest:
        own, f = await _shared(digest)
        need(own == who.id, 403, "Можно поделиться только своей папкой")
        text, card = f'Папка «{f["name"]}»', {"digest": digest, "source": f["id"], "name": f["name"]}
    if fid:
        file = await _draft(who, r, fid)
    elif again:
        src = await file_for(who.id, again)
        need(not src.get("voice") and not src.get("round"), 400, "Отправить можно только файл")
        file = await _copy(src, r["_id"], who.id)
    await _post(fx, r, who.id, text, nonce=nonce, fp=fp, reply=reply, file=file, card=card)


async def _forward(fx: "Fx", who: Who, r: dict, me: dict, p: dict):
    x = _x()
    items = await _picked(r, me, p.get("ids"))
    to = p.get("to")
    need(isinstance(to, list) and 1 <= len(to) <= 10, 400, "Выберите от 1 до 10 чатов")
    targets = {}
    for rid in to:
        t, _me = await _access(who, rid)
        need(t["_id"] not in targets)
        _reaches(t)
        targets[t["_id"]] = t
    nonce = checked(p.get("nonce"))
    fp = hashlib.sha256(json.dumps([[m["_id"] for m in items], sorted(targets)]).encode()).hexdigest()
    key = f"{r['_id']}:{who.id}:{nonce}"
    old = await x.team_requests.find_one({"_id": key})
    if old:
        need(old["fp"] == fp, 409, "Этот идентификатор уже использован")
        if old.get("done"):
            return
    need(all(not m.get("deleted") for m in items), 404, "Сообщение удалено")
    need(not any(m.get("card") for m in items), 403, "Карточки папок нельзя пересылать")
    if not old:
        await x.team_requests.insert_one({"_id": key, "fp": fp, "done": False, "at": datetime.now(timezone.utc)})
    # Два снимка альбома и больше приходят альбомом, один — обычным фото.
    albums = Counter(m["album"] for m in items if m.get("album"))
    for rid in sorted(targets):
        for m in items:
            # Имя копии — из запроса: повтор после обрыва допишет недостающее, а не всё заново.
            once = "fw_" + _key(key, rid, m["_id"])
            if await x.team_messages.find_one({"room": rid, "author": who.id, "nonce": once}, {"_id": 1}):
                continue
            file = None
            src = await x.team_files.find_one({"_id": m["file"]}) if m.get("file") else None
            if src:
                file = await _copy(src, rid, who.id)
            album = _key(key, rid, m["album"])[:24] if albums[m.get("album")] > 1 else ""
            await _post(fx, targets[rid], who.id, m["text"], nonce=once, fp=fp, file=file, forwarded=True,
                        album=album)
    await x.team_requests.update_one({"_id": key}, {"$set": {"done": True}})


async def _edit(fx: "Fx", who: Who, r: dict, me: dict, op: str, p: dict):
    x = _x()
    m = await _message(r, me, p.get("id"))
    mid = m["_id"]
    if op == "react":
        need(not m.get("deleted"), 404, "Сообщение удалено")
        emoji = checked(p.get("emoji"), 16)
        need(_EMOJI.fullmatch(emoji))
        mine = [k for k in m.get("re") or [] if k["u"] == who.id]
        there = any(k["e"] == emoji for k in mine)
        active = p.get("active", not there)
        need(type(active) is bool)
        if active == there:
            return
        if active:
            need(len(mine) < 12, 400, "Слишком много реакций")
            await x.team_messages.update_one({"_id": mid}, {"$push": {"re": {"e": emoji, "u": who.id}}})
        else:
            await x.team_messages.update_one({"_id": mid}, {"$pull": {"re": {"e": emoji, "u": who.id}}})
    else:
        need(m["author"] == who.id, 403, "Можно изменить только своё сообщение")
        need(not m.get("deleted"), 404, "Сообщение удалено")
        need(not m.get("card"), 403, "Карточку папки нельзя изменить")
        f = await x.team_files.find_one({"_id": m["file"]}) if m.get("file") else None
        text = checked(p.get("text"), MAX_TEXT, optional=bool(f))
        await x.team_messages.update_one({"_id": mid}, {"$set": {"edited": True, "text": text,
                                                                 "s": _words(text, f)}})
    await _changed(r, mid)
    fx.room(r)


# ── что человек делает с чатом у себя ────────────────────────────────────────
async def _mark(r: dict, me: dict, unread: bool, through: int | None = None):
    if unread:
        me["manual"] = True
    else:
        if through is None:
            through = await _last_id(r["_id"], me)
        me["seen"], me["manual"] = max(int(me.get("seen") or 0), through), False
    await _save(r, "members")


async def _pin_room(who: Who, r: dict, me: dict, active):
    need(type(active) is bool)
    if active == bool(me.get("pinnedAt")):
        return
    stamp = 0
    if active:
        pinned = [int(member(o, who.id).get("pinnedAt") or 0)
                  async for o in _x().team_rooms.find({"members.u": who.id}, {"members": 1})]
        stamp = max(now(), max(pinned, default=0) + 1)
    me["pinnedAt"] = stamp
    await _save(r, "members")


async def _clear(r: dict, me: dict, before):
    # Двигаем только до подтверждённой границы: повтор не сотрёт то, что пришло позже.
    if number(before) == int(me.get("cleared") or 0):
        return
    await _message(r, me, before)
    me["cleared"], me["clearedAt"], me["manual"] = before, now(), False
    if me.get("gone"):
        me["gone"] = [i for i in me["gone"] if i > before]
    await _save(r, "members")


async def _forget(r: dict, me: dict, ids):
    """Удалить у себя: у остальных сообщения остаются, как были."""
    had = set(me.get("gone") or ())
    # Уже удалённое — не ошибка: ответ мог потеряться, и пришёл повтор.
    ids = {m["_id"] for m in await _picked(r, {**me, "gone": ()}, ids)} - had
    if not ids:
        return
    me["gone"], t = sorted(had | ids), await _tail(r["_id"])
    if t.msgs and min(ids) < t.msgs[0]["id"]:                # старше последней сотни: страница перечитает и то, что выше
        me["arch"] = int(me.get("arch") or 0) + 1
    await _save(r, "members")


async def _hide(who: Who, r: dict, me: dict, before):
    need(type(before) is int and before >= 0)
    if before:
        await _clear(r, me, before)
    # Пришло новое, пока человек подтверждал, — чат остаётся.
    later = await _last_id(r["_id"], me, before)
    me.update(pinnedAt=0, archived=False, manual=False, hidden=not later)
    await _save(r, "members")
    if not later:
        await _forget_room(who.id, r["_id"])


async def _rooms_action(who: Who, p: dict):
    action, items = p.get("action"), p.get("items")
    need(action in ("read", "archive", "restore", "hide"))
    need(isinstance(items, list) and 1 <= len(items) <= 200, 400, "Выберите от 1 до 200 чатов")
    picked = {}
    for item in items:                                       # сперва проверяем все, потом меняем
        need(isinstance(item, dict))
        rid, before = checked(item.get("room")), item.get("before")
        need(rid not in picked and type(before) is int and 0 <= before < 2 ** 53)
        r, me = await _access(who, rid)
        if action in ("read", "hide") and before and before != int(me.get("cleared") or 0):
            await _message(r, me, before)
        picked[rid] = (r, me, before)
    for r, me, before in picked.values():
        if action == "read":
            await _mark(r, me, False, 0 if before == int(me.get("cleared") or 0) else before)
        elif action == "hide":
            await _hide(who, r, me, before)
        else:
            me["archived"] = action == "archive"
            await _save(r, "members")


# ── группы и приглашения ─────────────────────────────────────────────────────
async def _add(fx: "Fx", who: Who, r: dict, users):
    """Кого-то сразу, кого-то приглашением: владельца и защищённых сотрудников
    в чужую группу молча не ставят — ни при создании, ни потом."""
    need(isinstance(users, list) and 1 <= len(users) <= 200)
    ids = list(dict.fromkeys(checked(u) for u in users))
    need(any(u != who.id for u in ids))
    start = await _last_id(r["_id"])
    for uid in ids:
        if uid == who.id or member(r, uid):
            continue
        d = _PEOPLE.get(uid)
        need(d and uid in who.sees and ACTIVE(d["key"]), 403, "Требуется активный профиль в команде")
        rest = [i for i in r.get("invites") or [] if i["u"] != uid]
        if PROTECTED(d["key"]):
            if not any(i["u"] == uid and i["from"] == who.id for i in r.get("invites") or []):
                r["invites"] = rest + [{"u": uid, "from": who.id, "at": now()}]
                fx.invited.append((r["_id"], uid))
        else:
            r["invites"] = rest
            r["members"].append(_new_member(uid, start))
            fx.touch.add(uid)
    fx.touch.update(i["u"] for i in r.get("invites") or [])


async def _direct(who: Who, user) -> tuple[str, dict]:
    user = checked(user)
    need(user != who.id)
    x, pair = _x(), "|".join(sorted((who.id, user)))
    r = await x.team_rooms.find_one({"pair": pair})
    if r:                                                    # чат на пару один и навсегда
        me = member(r, who.id)
        if me.get("hidden"):
            me["hidden"] = False
            await _save(r, "members")
        return r["_id"], r
    d = _PEOPLE.get(user)
    need(d and user in who.sees and ACTIVE(d["key"]), 403, "Требуется активный профиль в команде")
    r = {"_id": token(), "pair": pair, "at": now(), "arch": 0, "pins": [], "invites": [], "lastAt": 0,
         "members": [_new_member(who.id, 0), _new_member(user, 0)]}
    await x.team_rooms.insert_one(r)
    return r["_id"], r


async def _leave(fx: "Fx", who: Who, r: dict, user: str):
    x = _x()
    was = owner(r)
    invited = any(i["u"] == user for i in r.get("invites") or [])
    inside = bool(member(r, user))
    need(invited or inside, 404, "Участник не найден")
    fx.room(r)
    fx.touch.add(user)
    r["invites"] = [i for i in r.get("invites") or [] if i["u"] != user]
    r["members"] = [m for m in r["members"] if m["u"] != user]
    if user == was:                                          # управление — самому давнему, приглашения отозваны
        fx.touch.update(i["u"] for i in r["invites"])
        r["invites"], r["owner"] = [], None
        r["owner"] = owner(r)
    await _save(r, "members", "invites", "owner")
    if inside:
        await _forget_room(user, r["_id"])
    drop_presence(user, r["_id"])
    async for f in x.team_files.find({"room": r["_id"], "author": user, "msg": None}, {"_id": 1}):
        await _drop_file(fx, f["_id"])


async def _preview_invite(who: Who, rid) -> dict:
    """Что видно до решения: название, кто зовёт, сколько людей и последние
    сообщения. Ни членства, ни доступа к файлам это не даёт."""
    x = _x()
    r = await x.team_rooms.find_one({"_id": checked(rid), "invites.u": who.id})
    mine = next((i for i in _pending(r) if i["u"] == who.id), None) if r else None
    need(mine, 403, "Приглашение недоступно")
    rows = await x.team_messages.find({"room": r["_id"], "deleted": False}).sort("_id", -1).limit(15).to_list(15)
    out = []
    for m in await _shaped(rows[::-1]):
        f = m["file"]
        out.append({"id": m["id"], "author": m["author"], "ts": m["ts"], "text": m["text"],
                    "file": {k: f[k] for k in ("name", "mime", "voice", "duration", "round", "doc") if k in f} if f else None})
    return {"room": r["_id"], "name": r["name"], "from": mine["from"], "members": len(present(r)),
            "messages": out, "people": {u["id"]: u["name"] for u in
                                        (_user(who, i) for i in {m["author"] for m in out}) if u}}


# ── команда со страницы ──────────────────────────────────────────────────────
class Fx:
    """Что сделать после записи: кого разбудить, что стереть с диска."""
    __slots__ = ("touch", "news", "invited", "unlink", "voice", "back")

    def __init__(self):
        self.touch: set = set()      # у кого изменилась картина
        self.news: list = []         # (чат, автор) — новое сообщение
        self.invited: list = []      # (чат, кого позвали)
        self.unlink: list = []       # байты, которые больше никому не нужны
        self.voice = False           # появилось голосовое для расшифровки
        self.back = False            # удалили у всех: через BACK_MS зайти за тем, что уже не вернут (let_go)

    def room(self, r: dict):
        self.touch.update(m["u"] for m in r["members"])


async def presence(who: Who, p: dict) -> tuple[dict, Fx]:
    session, on, does = checked(p.get("session")), p.get("online"), p.get("activity")
    need(type(on) is bool and does in (None, "typing", "recording"))
    fx, r = Fx(), None
    if p.get("room") is not None:
        r, _me = await _access(who, p["room"])
    need(not does or (on and r))
    mine = _PRES.setdefault(who.id, {})
    edge = now() - ONLINE_MS
    for s in [s for s, v in mine.items() if v[0] <= edge]:
        mine.pop(s)
    was = mine.get(session)
    if on:
        need(len(mine) < 20 or session in mine, 429, "Слишком много открытых окон")
        mine[session] = [now(), r["_id"] if r else None, does]
    else:
        mine.pop(session, None)
    await saw(who.id, force=not on)
    before = (was[1], was[2]) if was and was[2] else None
    after = (r["_id"], does) if does else None
    if before != after:                                      # начал или перестал печатать — сказать чату
        for rid in {x[0] for x in (before, after) if x}:
            room = r if r and r["_id"] == rid else await _x().team_rooms.find_one({"_id": rid})
            if room:
                fx.room(room)
        fx.touch.discard(who.id)
    return {"ok": True, "room": r["_id"] if r else None}, fx


async def act(who: Who, p) -> tuple[dict, Fx]:
    need(isinstance(p, dict))
    op, fx = checked(p.get("op")), Fx()
    if op == "presence":
        return await presence(who, p)
    if op == "previewInvite":
        return await _preview_invite(who, p.get("room")), fx
    if op == "myFiles":
        return await my_files(who), fx
    if op == "previewFolder":
        return await _preview_folder(who, folder_digest(p.get("code"))), fx
    async with _W:
        try:
            return await _act(fx, who, op, p), fx
        except DuplicateKeyError:                            # тот же запрос пришёл второй раз и успел раньше
            raise Problem(409, "Повторите попытку") from None


async def _act(fx: Fx, who: Who, op: str, p: dict) -> dict:
    x = _x()
    if op in ("setFolders", "folderAction", "shareFolder"):
        fx.touch.add(who.id)
        return await _folder_command(who, op, p)
    if op == "importFolder":
        fx.touch.add(who.id)
        return await _import_folder(who, p)
    if op == "roomsAction":
        await _rooms_action(who, p)
        fx.touch.add(who.id)
        return {"ok": True, "room": None}
    if op == "editContact":
        await _edit_contact(who, p)
        fx.touch.add(who.id)
        return {"ok": True, "room": None}
    if op == "username":
        value = p.get("value")
        need(isinstance(value, str) and _NAME.fullmatch(value), 400,
             "Введите от 3 до 32 букв, цифр или знаков подчёркивания")
        name = value.removeprefix("@")
        taken = await x.team_staff.find_one({"canon": name.casefold(), "_id": {"$ne": who.id}}, {"_id": 1})
        need(not taken, 409, "Это имя уже занято")
        await x.team_staff.update_one({"_id": who.id}, {"$set": {"username": name, "canon": name.casefold()}})
        _PEOPLE[who.id].update(username=name, canon=name.casefold())
        fx.touch.add(who.id)
        return {"ok": True, "room": None}
    if op == "direct":
        rid, _r = await _direct(who, p.get("user"))
        fx.touch.add(who.id)
        return {"ok": True, "room": rid}
    if op == "group":
        r = {"_id": token(), "name": checked(p.get("name"), 80), "owner": who.id, "at": now(), "arch": 0,
             "pins": [], "invites": [], "lastAt": 0, "members": [_new_member(who.id, 0)]}
        await _add(fx, who, r, p.get("users"))
        await x.team_rooms.insert_one(r)
        fx.room(r)
        return {"ok": True, "room": r["_id"]}
    if op in ("accept", "decline"):
        r = await x.team_rooms.find_one({"_id": checked(p.get("room")), "invites.u": who.id})
        need(r and any(i["u"] == who.id for i in _pending(r)), 409, "Приглашение уже недоступно")
        r["invites"] = [i for i in r["invites"] if i["u"] != who.id]
        if op == "accept":
            r["members"].append(_new_member(who.id, await _last_id(r["_id"])))
        await _save(r, "invites", "members")
        fx.room(r)
        fx.touch.add(who.id)
        return {"ok": True, "room": r["_id"]}

    r, me = await _access(who, p.get("room"))
    rid = r["_id"]
    if op == "pinRoom":
        await _pin_room(who, r, me, p.get("active"))
    elif op in ("muteRoom", "archiveRoom"):
        need(type(p.get("active")) is bool)
        me["muted" if op == "muteRoom" else "archived"] = p["active"]
        await _save(r, "members")
    elif op == "markRoom":
        need(type(p.get("unread")) is bool)
        await _mark(r, me, p["unread"])
        if not p["unread"]:
            fx.room(r)                                       # у собеседников появятся галочки
    elif op == "hideRoom":
        await _hide(who, r, me, p.get("before"))
    elif op == "wallpaper":
        need(r.get("pair") or owner(r) == who.id, 403, "Тему группы может менять только администратор")
        need(isinstance(p.get("value"), str) and p["value"] in WALLPAPERS, 400, "Выберите фон из списка")
        if p["value"] in ("photo", "photo-day"):             # фото лежит на телефоне человека — фон только его
            me["wallpaper"] = p["value"]
            await _save(r, "members")
        else:                                                # готовая тема — общая: свои фоны чата снимаются
            for m in r["members"]:
                m["wallpaper"] = "default"
            r["theme"] = "" if p["value"] == "default" else p["value"]
            await _save(r, "members", "theme")
            fx.room(r)
    elif op == "reportGroup":
        need(not r.get("pair"), 403, "Пожаловаться можно только на группу")
        reason = p.get("reason")
        need(isinstance(reason, str) and 1 <= len(reason.strip()) <= 500, 400,
             "Укажите причину жалобы от 1 до 500 символов")
        day = await x.team_reports.count_documents({"reporter": who.id, "ts": {"$gt": now() - 86_400_000}})
        need(day < MAX_REPORTS, 429, "Слишком много жалоб. Повторите позже")
        # Отдельно от переписки: в снимок, поиск и счётчики жалоба не попадает.
        await x.team_reports.insert_one({"room": rid, "name": r.get("name") or "", "reporter": who.id,
                                         "ts": now(), "reason": checked(reason.strip(), 500)})
        return {"ok": True, "room": rid}
    elif op == "clearHistory":
        await _clear(r, me, p.get("before"))
    elif op in ("rename", "add", "remove", "leave"):
        need(not r.get("pair") and (op == "leave" or owner(r) == who.id), 403, "Действие недоступно")
        if op != "leave" and r.get("owner") != who.id:       # управление перешло — закрепляем
            r["owner"] = who.id
            r["invites"] = [i for i in r.get("invites") or [] if i["from"] == who.id]
            await _save(r, "owner", "invites")
        if op == "rename":
            name, fields = checked(p.get("name"), 80), ["name"]
            if "picture" in p:                               # нет поля — фото прежнее, пусто — убрать
                r["picture"] = checked_picture(p["picture"])
                fields.append("picture")
            r["name"] = name
            await _save(r, *fields)
            fx.touch.update(i["u"] for i in r.get("invites") or [])
        elif op == "add":
            await _add(fx, who, r, p.get("users"))
            await _save(r, "members", "invites")
        else:
            user = who.id if op == "leave" else checked(p.get("user"))
            need(op == "leave" or user != who.id)
            await _leave(fx, who, r, user)
        fx.room(r)
    elif op == "send" and "files" in p:
        mid = await _send_album(fx, who, r, me, p)
        fx.touch.add(who.id)
        return {"ok": True, "room": rid, "id": mid}
    elif op == "send":
        await _send(fx, who, r, me, p)
    elif op == "forward":
        await _forward(fx, who, r, me, p)
    elif op == "pin":
        m = await _message(r, me, p.get("id"))
        need(not m.get("deleted"), 404, "Сообщение удалено")
        need(type(p.get("active")) is bool)
        pins = list(r.get("pins") or [])
        if p["active"] != (m["_id"] in pins):
            need(not p["active"] or len(pins) < 10, 409, "Можно закрепить до 10 сообщений")
            r["pins"] = pins + [m["_id"]] if p["active"] else [i for i in pins if i != m["_id"]]
            await _save(r, "pins")
            _stale(rid)
            fx.room(r)
    elif op in ("delete", "deleteMany"):
        items = await _picked(r, me, p.get("ids") if op == "deleteMany" else [p.get("id")])
        need(all(m["author"] == who.id for m in items), 403, "Можно удалить только свои сообщения")
        for m in items:
            await _redact(fx, who, r, m)
        fx.room(r)
    elif op == "undelete":
        await _bring_back(fx, who, r, me, p.get("ids"))
        fx.room(r)
    elif op == "deleteMine":
        await _forget(r, me, p.get("ids"))
    elif op == "read":
        m = await _message(r, me, p.get("id"))
        await _mark(r, me, False, m["_id"])
        fx.room(r)
    elif op == "heard":                                      # голосовое или кружок включили
        m = await _message(r, me, p.get("id"))
        if m["author"] != who.id and who.id not in m.get("heard", [who.id]):
            await x.team_messages.update_one({"_id": m["_id"]}, {"$push": {"heard": who.id}})
            await _changed(r, m["_id"])
            fx.room(r)
    elif op in ("edit", "react"):
        await _edit(fx, who, r, me, op, p)
    else:
        raise Problem(400, "Неизвестная команда")
    fx.touch.add(who.id)
    return {"ok": True, "room": rid}


async def _edit_contact(who: Who, p: dict):
    """Своя запись о другом сотруднике: имя, заметка, фото. Видит её только
    автор; роли, общее имя, код и права человека остаются прежними."""
    x, target = _x(), checked(p.get("user"))
    need(target != who.id)
    d = _PEOPLE.get(target)
    seen = d and (target in who.sees or await x.team_rooms.find_one(
        {"$and": [{"members.u": who.id}, {"members.u": target}]}, {"_id": 1}))
    need(seen, 404, "Нет в команде")
    first = checked(p.get("first"), 64, optional=True)
    last = checked(p.get("last"), 64, optional=True)
    note = checked(p.get("note"), 500, optional=True)
    key = f"{who.id}:{target}"
    if "picture" in p:
        picture = checked_picture(p["picture"])
    else:
        old = await x.team_contacts.find_one({"_id": key}, {"picture": 1})
        picture = (old or {}).get("picture") or ""
    if not any((first, last, note, picture)):
        await x.team_contacts.delete_one({"_id": key})
        return
    await x.team_contacts.update_one({"_id": key}, {"$set": {
        "viewer": who.id, "target": target, "first": first, "last": last, "note": note, "picture": picture}},
        upsert=True)


# ── вложения ─────────────────────────────────────────────────────────────────
async def may_upload(who: Who, rid) -> str:
    """До приёма байтов: свой ли это чат и не копит ли человек неотправленное."""
    r, _me = await _access(who, rid)
    n = await _x().team_files.count_documents({"author": who.id, "msg": None, "ts": {"$gte": now() - DRAFT_MS}})
    need(n < 30, 429, "Слишком много неотправленных вложений")
    return r["_id"]


async def add_file(who: Who, rid: str, blob: str, *, name: str, mime: str, size: int, voice: bool,
                   duration: float, wave: list, asr: str, video: bool = False, shot: tuple | None = None,
                   doc: bool = False) -> str:
    """video — видеосообщение («кружок»). Признак ставит приём файла; командой его не сменить. shot — ширина и высота снимка.
    doc — снимок или ролик, посланный файлом: в ленте он документ, а не картинка."""
    fid = token()
    async with _W:
        await _access(who, rid)                              # пока грузили, могли исключить из группы
        await _x().team_files.insert_one({
            "_id": fid, "room": rid, "author": who.id, "ts": now(), "name": name, "mime": mime, "size": size,
            "voice": voice, "duration": duration, "wave": wave, "asr": asr, "transcript": "", "blob": blob,
            "msg": None, "tries": 0, "next": 0, **({"round": True} if video else {}),
            **({"w": shot[0], "h": shot[1]} if shot else {}), **({"doc": True} if doc else {})})
    return fid


async def file_for(uid: str, fid) -> dict:
    """Вложение, которое этот человек вправе открыть: оно в видимом ему
    неудалённом сообщении."""
    x = _x()
    f = await x.team_files.find_one({"_id": checked(fid)})
    r = await x.team_rooms.find_one({"_id": f["room"], "members.u": uid}) if f and f.get("msg") else None
    m = await x.team_messages.find_one({"_id": f["msg"], "deleted": False, "file": f["_id"]}) if r else None
    need(m and m["_id"] in Sight(member(r, uid)), 404, "Файл недоступен")
    return f


async def my_files(who: Who) -> dict:
    """Что показать под скрепкой: файлы, которые человек посылал, и музыка его чатов — новое сверху.
    Одни и те же байты, посланные дважды, — одна строка."""
    x, sees, own, music = _x(), {}, {}, {}
    async for r in x.team_rooms.find({"members.u": who.id}, {"members": 1}):
        sees[r["_id"]] = Sight(member(r, who.id))
    plain = {"msg": {"$ne": None}, "voice": False, "round": {"$ne": True}}
    for shelf, q in ((own, {"author": who.id, "$or": [{"doc": True}, {"mime": {"$not": re.compile("^(image|video|audio)/")}}]}),
                     (music, {"room": {"$in": list(sees)}, "mime": {"$regex": "^audio/"}})):
        async for f in x.team_files.find({**plain, **q}).sort("ts", -1).limit(MAX_SHELF * 4):
            if len(shelf) < MAX_SHELF and f["msg"] in sees.get(f["room"], ()):
                shelf.setdefault(f["blob"], {"id": f["_id"], "name": f["name"], "mime": f["mime"], "size": f["size"],
                                             "ts": f["ts"], **({"doc": True} if f.get("doc") else {})})
    return {"files": list(own.values()), "audio": list(music.values())}


async def sweep() -> list:
    """Неотправленное старше получаса. → байты, которые можно стереть."""
    fx, x = Fx(), _x()
    async with _W:
        old = await x.team_files.find({"msg": None, "ts": {"$lt": now() - DRAFT_MS}}).limit(200).to_list(200)
        for f in old:
            m = await x.team_messages.find_one({"file": f["_id"]}, {"_id": 1})
            if m:                                            # сообщение записалось, а пометка у файла — нет
                await x.team_files.update_one({"_id": f["_id"]}, {"$set": {"msg": m["_id"]}})
            else:
                await _drop_file(fx, f["_id"])
    return fx.unlink


async def known_blobs(blobs: list) -> set:
    return _kept() | {f["blob"] async for f in _x().team_files.find({"blob": {"$in": blobs}}, {"blob": 1})}


# ── расшифровка голосовых ────────────────────────────────────────────────────
async def next_voice() -> dict | None:
    rows = await _x().team_files.find({"asr": "queued", "msg": {"$ne": None}, "next": {"$lte": now()}}) \
        .sort("ts", 1).limit(1).to_list(1)
    return rows[0] if rows else None


async def next_voice_at() -> int:
    rows = await _x().team_files.find({"asr": "queued", "msg": {"$ne": None}}).sort("next", 1).limit(1).to_list(1)
    return int(rows[0].get("next") or 0) if rows else 0


async def voice_later(blob: str, tries: int, pause_ms: int):
    await _x().team_files.update_many({"blob": blob, "asr": "queued"},
                                      {"$set": {"tries": tries, "next": now() + pause_ms}})


async def voice_done(blob: str, text: str) -> Fx:
    """Текст готов — во все сообщения с этой записью, и в пересланные тоже."""
    fx, x = Fx(), _x()
    async with _W:
        async for f in x.team_files.find({"blob": blob, "asr": "queued"}):
            f["transcript"], f["asr"] = text, "ready" if text else "failed"
            await x.team_files.update_one({"_id": f["_id"]}, {"$set": {"transcript": text, "asr": f["asr"]}})
            m = await x.team_messages.find_one({"file": f["_id"]})
            r = await x.team_rooms.find_one({"_id": f["room"]}) if m else None
            if not r:
                continue
            await x.team_messages.update_one({"_id": m["_id"]}, {"$set": {"s": _words(m["text"], f)}})
            await _changed(r, m["_id"])
            fx.room(r)
    return fx


# ── кому написать в бот ──────────────────────────────────────────────────────
async def listeners(rid: str, author: str) -> list:
    """Кого касается новое сообщение: все участники, кроме автора и тех, кто
    выключил у чата звук."""
    r = await _x().team_rooms.find_one({"_id": rid}, {"members": 1})
    return [m["u"] for m in (r or {}).get("members") or []
            if m["u"] != author and not m.get("muted") and not m.get("archived")]


async def set_notice(uid: str, notice: dict | None):
    """Сообщение бота, которое сейчас висит у человека. Больше одного не шлём."""
    d = _PEOPLE.get(uid)
    if d:
        d["notice"] = notice
        await _x().team_staff.update_one({"_id": uid}, {"$set": {"notice": notice}})


async def group_name(rid: str) -> str:
    """Название группы; у чата на двоих — пусто."""
    return ((await _x().team_rooms.find_one({"_id": rid}, {"name": 1})) or {}).get("name") or ""


async def lately(ms: int) -> list:
    """После перезапуска: чаты, где недавно писали, — (чат, автор последнего, когда)."""
    out = []
    async for r in _x().team_rooms.find({"lastAt": {"$gt": now() - ms}}, {"_id": 1}):
        t = await _tail(r["_id"])
        if t.msgs:
            out.append((r["_id"], t.msgs[-1]["author"], t.msgs[-1]["ts"]))
    return out
