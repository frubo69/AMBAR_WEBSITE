"""Вход операторов: кому открыты панель и бот операторов.

Список был один — OPERATOR_IDS и AMBAR_OPERATOR_IDS из настроек сервера: чтобы
впустить нового оператора, правили настройки и перезапускали службы. С 31 дек
2026 его заводят в «Районах» («Добавить человека» → «Выдать ссылку»):
одноразовая ссылка ведёт в бота операторов, и аккаунт, который её открыл, —
вход этого человека. Настройки работают, как работали; «Закрыть доступ» гасит и
вход из настроек. Уехал — вход по ссылке закрывается сам.

  op_access в базе: {_id: ключ человека в «Зарплатах», name, code, until, by, at,
                     accounts: [{id, name, username, at}], closed: [аккаунты]}

IDS — один список на процесс и меняется на месте: его держат api_server,
operator_routes, operator_bot и config_offices. Кто читал настройку на каждом
обращении, берёт ids().
"""
from __future__ import annotations

import asyncio
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv

# Список собирается при первой же загрузке модуля. Кто бы его ни подключил
# раньше остальных — настройки к этому месту уже прочитаны: с пустым списком
# бот операторов пускал бы всех.
load_dotenv()
log = logging.getLogger("op_access")

TTL_DAYS = 7
ABC = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"             # без похожих знаков, как у кода водителя


def _env() -> list:
    return [int(x) for x in os.getenv("OPERATOR_IDS", "").split(",") if x.strip().isdigit()]


IDS: list = _env()
ADDED: dict = {}      # {аккаунт: имя} — вошли по ссылке
CLOSED: dict = {}     # {аккаунт: (имя, был ли в IDS)} — вход закрыт в «Районах»


def ids() -> list:
    base = _env()
    return [i for i in base if i not in CLOSED] + [i for i in ADDED if i not in base]


def live(doc: dict | None) -> datetime | None:
    """До какого времени действует невыбранная ссылка."""
    until = (doc or {}).get("until")
    if not until or not doc.get("code"):
        return None
    until = until if until.tzinfo else until.replace(tzinfo=timezone.utc)
    return until if until > datetime.now(timezone.utc) else None


# ── списки в памяти ─────────────────────────────────────────────────────────
def _undo_last(staff) -> bool:
    """Списки — к настройкам сервера. True — было что убирать."""
    was = bool(ADDED or CLOSED or staff.NEW_OPERATORS)
    for tid, name in ADDED.items():
        if staff.OPERATOR_BY_ID.get(tid) == name:
            del staff.OPERATOR_BY_ID[tid]
        if tid in IDS:
            IDS.remove(tid)
    for tid, (name, listed) in CLOSED.items():
        if name:
            staff.OPERATOR_BY_ID.setdefault(tid, name)
        if listed and tid not in IDS:
            IDS.append(tid)
    staff.SENIOR_OPERATORS[:] = [s for s in staff.SENIOR_OPERATORS if not s.get("hub")]
    for s in staff.SENIOR_OPERATORS:
        if "env_tg" in s:
            s["telegram_id"] = s.pop("env_tg")
    ADDED.clear()
    CLOSED.clear()
    staff.NEW_OPERATORS.clear()
    return was


def apply(people: list, access: list) -> None:
    """people — записи «Зарплат», access — записи op_access. Заведённый в
    «Районах» помечен полем hub: люди, вписанные в «Зарплаты» раньше, в списки
    операторов сами не попадают."""
    import config_staff as staff
    was = _undo_last(staff)
    docs = {str(d.get("_id") or ""): d for d in people or []}
    base = set(staff._BASE_OPERATOR.values()) | {s["name"] for s in staff.SENIOR_OPERATORS}
    for pid, d in docs.items():
        if d.get("hub") and d.get("role") in ("operator", "senior") and not d.get("hidden") and pid not in base \
                and not staff.is_away(pid):
            staff.NEW_OPERATORS[pid] = d["role"]
            if d["role"] == "senior":
                staff.SENIOR_OPERATORS.append({"id": staff._slug(pid), "name": pid, "telegram_id": 0, "hub": True})
    seniors = {s["name"]: s for s in staff.SENIOR_OPERATORS}
    for a in access or []:
        name, pid = str(a.get("name") or ""), str(a.get("_id") or "")
        for tid in [int(t) for t in a.get("closed") or []]:
            CLOSED[tid] = (staff.OPERATOR_BY_ID.pop(tid, ""), tid in IDS)
            if tid in IDS:
                IDS.remove(tid)
            s = seniors.get(name)
            if s and int(s.get("telegram_id") or 0) == tid:
                s["env_tg"], s["telegram_id"] = s.get("env_tg", s["telegram_id"]), 0
        if staff.is_away(pid) or (docs.get(pid) or {}).get("hidden"):
            continue                                         # уехал — и входа нет
        for acc in a.get("accounts") or []:
            tid = int(acc.get("id") or 0)
            if not tid or tid in ADDED:
                continue
            if tid not in IDS:
                IDS.append(tid)
                ADDED[tid] = name
            if name in seniors:
                s = seniors[name]
                if not s.get("hub"):
                    s.setdefault("env_tg", s["telegram_id"])
                s["telegram_id"] = tid
            elif staff.OPERATOR_BY_ID.get(tid) != name:
                staff.OPERATOR_BY_ID[tid] = name
                ADDED.setdefault(tid, name)
    if was or ADDED or CLOSED or staff.NEW_OPERATORS:
        staff.SENIOR_BY_TG = {int(s["telegram_id"]): s for s in staff.SENIOR_OPERATORS if s.get("telegram_id")}
        staff.SENIOR_IDS = tuple(staff.SENIOR_BY_TG)


async def refresh(people: list | None = None) -> None:
    import db
    access = await rows()
    if access is None:
        return                                               # не прочитали — остаётся прежний список
    apply(await db.fin_people_get() if people is None else people, access)


async def loop(interval: float = 30.0) -> None:
    """Для службы, где реестр по кругу не перечитывают: бот операторов."""
    import config_staff as staff
    while True:
        try:
            await staff.sync(force=True)
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[op] список операторов не прочитан: {e}")
        await asyncio.sleep(interval)


# ── база ────────────────────────────────────────────────────────────────────
def _box():
    import db
    d = db._db_or_none()
    return None if d is None else d.op_access


async def rows() -> list | None:
    b = _box()
    return None if b is None else await b.find({}).to_list(length=500)


async def get(pid: str) -> dict | None:
    b = _box()
    return None if b is None else await b.find_one({"_id": pid})


def _listed(name: str) -> list:
    """Аккаунты человека, впущенные не ссылкой, а настройками сервера."""
    import config_staff as staff
    return [t for t in staff.operator_chats(name) if t not in ADDED] \
        + [int(s["telegram_id"]) for s in staff.SENIOR_OPERATORS
           if s["name"] == name and s.get("telegram_id") and int(s["telegram_id"]) not in ADDED]


async def issue(pid: str, name: str, by: str, anew: bool = False) -> dict | None:
    """Одноразовая ссылка: прежняя, если была, с этого момента не действует.
    anew — вошедшему: прежний вход закрывает та же запись."""
    b = _box()
    if b is None:
        return None
    now = datetime.now(timezone.utc)
    code = "".join(secrets.choice(ABC) for _ in range(10))
    until = now + timedelta(days=TTL_DAYS)
    put: dict = {"$set": {"name": name, "code": code, "until": until, "by": by, "at": now}}
    if anew:
        put["$set"]["accounts"] = []
        put["$addToSet"] = {"closed": {"$each": _listed(name)}}
    await b.update_one({"_id": pid}, put, upsert=True)
    return {"code": code, "until": until}


async def revoke(pid: str, code: str) -> bool:
    """Отозвать именно эту невыбранную ссылку. False — по ней уже вошли."""
    b = _box()
    if b is None or not code:
        return False
    r = await b.update_one({"_id": pid, "code": code}, {"$unset": {"code": "", "until": ""}})
    return r.matched_count > 0


async def close(pid: str, name: str, by: str) -> bool:
    """Закрыть вход на всех устройствах: и вошедшим по ссылке, и тем, кто в
    настройках сервера. Новая ссылка откроет его снова."""
    b = _box()
    if b is None:
        return False
    await b.update_one({"_id": pid}, {"$set": {"name": name, "accounts": [], "closed_by": by, "closed_at": datetime.now(timezone.utc)},
                                      "$addToSet": {"closed": {"$each": _listed(name)}}, "$unset": {"code": "", "until": ""}}, upsert=True)
    return True


def link(bot: str, code: str) -> str:
    return f"https://t.me/{bot}?start=op_{code}" if bot and code else ""


async def bind(code: str, telegram_id: int, tg: dict | None = None) -> tuple:
    """Аккаунт открыл ссылку: (имя, '') — вошёл, ('', почему) — нет. Условие на
    код в самом запросе: двое разом по одной ссылке не войдут."""
    import config_staff as staff
    b, tid, now = _box(), int(telegram_id or 0), datetime.now(timezone.utc)
    code = str(code or "").strip().upper()
    if b is None or not code or not tid:
        return "", "dead"
    if tid in staff.DEVICE_BY_TG:
        return "", "device"                                  # общий планшет — не вход одного человека
    if staff.driver_by_tg(tid):
        return "", "driver"
    doc = await b.find_one({"code": code, "until": {"$gt": now}})
    if not doc or staff.is_away(str(doc["_id"])):
        return "", "dead"
    acc = {"id": tid, "name": str((tg or {}).get("first_name") or ""), "username": str((tg or {}).get("username") or ""), "at": now}
    got = await b.find_one_and_update({"_id": doc["_id"], "code": code},
                                      {"$set": {"accounts": [acc]}, "$pull": {"closed": tid}, "$unset": {"code": "", "until": ""}})
    if not got:
        return "", "dead"
    await b.update_many({"_id": {"$ne": doc["_id"]}, "accounts.id": tid}, {"$pull": {"accounts": {"id": tid}}})
    await staff.sync(force=True)
    log.info(f"[op] вошёл по ссылке: {doc['name']}")
    return str(doc["name"]), ""
