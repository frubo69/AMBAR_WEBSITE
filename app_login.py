"""Вход в STAR с айфона: приложение вместо телеграма.

Паролей у АМБАРа нет ни у кого: человека признаёт телеграм. Поэтому приложение
входит через бота STAR. Оно придумывает себе секрет, сервер запоминает только
его отпечаток и отдаёт код и ссылку на бота. Бот спрашивает того, кто ссылку
открыл, с тем же кодом; после «Войти» приложение забирает жетон этого телефона.

Жетоном ничего нельзя сделать, кроме одного: взять подпись входа (app_routes) —
точно такую, какую телеграм даёт странице при запуске. Ни одной ручке STAR не
нужно знать, что человек пришёл из приложения, и права у него те же, той же
минутой.

Здесь только база: этими функциями пользуются два процесса — сервер (app_routes)
и бот STAR (owner_bot).
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from datetime import datetime, timezone

from pymongo import ReturnDocument

import db

TTL = 600                            # секунд на то, чтобы ответить боту


class Unavailable(Exception):
    """База недоступна: ответа нет, а не «нельзя»."""


def _x():
    x = db._db_or_none()
    if x is None:
        raise Unavailable
    return x


def mark(secret: str) -> str:
    """Отпечаток. Сами секреты и жетоны в базе не лежат."""
    return hashlib.sha256(secret.encode()).hexdigest()


async def ensure_indexes():
    x = _x()
    await x.app_logins.create_index("at", expireAfterSeconds=86400)
    await x.app_devices.create_index("token", unique=True)
    await x.app_devices.create_index("uid")


async def begin(secret: str, label: str) -> dict:
    """Приложение просит войти. → запись с кодом и номером входа."""
    n = secrets.randbelow(10_000)
    d = {"_id": secrets.token_hex(12), "secret": mark(secret), "code": f"{n // 100:02d} {n % 100:02d}",
         "label": label, "dev": secrets.token_hex(8), "state": "wait", "until": time.time() + TTL,
         "at": datetime.now(timezone.utc)}
    await _x().app_logins.insert_one(d)
    return d


async def asked(lid: str) -> dict | None:
    """Вход, который ещё ждёт ответа, — о нём бот и спрашивает."""
    return await _x().app_logins.find_one({"_id": lid, "state": "wait", "until": {"$gt": time.time()}})


async def decide(lid: str, ok: bool, uid: int, user: dict) -> dict | None:
    """Ответ боту. Второе нажатие, чьё бы оно ни было, ничего не меняет."""
    return await _x().app_logins.find_one_and_update(
        {"_id": lid, "state": "wait", "until": {"$gt": time.time()}},
        {"$set": {"state": "ok" if ok else "no", "uid": int(uid), "user": user}},
        return_document=ReturnDocument.AFTER)


async def take(lid: str, secret: str) -> dict:
    """Приложение спрашивает, пустили ли его. → {state: wait | ok | no, token?, dev?, user?}.

    Ответ мог потеряться по дороге, поэтому с тем же секретом до конца срока
    жетон можно взять ещё раз: прежний при этом перестаёт действовать."""
    x = _x()
    d = await x.app_logins.find_one({"_id": lid})
    if not d or not hmac.compare_digest(d["secret"], mark(secret)) or d["until"] < time.time():
        return {"state": "no"}
    if d["state"] != "ok":
        return {"state": d["state"]}
    token = secrets.token_hex(32)
    await x.app_devices.update_one({"_id": d["dev"]}, {
        "$set": {"token": mark(token), "uid": d["uid"], "user": d["user"], "label": d["label"], "seen": time.time()},
        "$setOnInsert": {"at": datetime.now(timezone.utc)}}, upsert=True)
    return {"state": "ok", "token": token, "dev": d["dev"], "user": d["user"]}


async def device(token: str) -> dict | None:
    return await _x().app_devices.find_one({"token": mark(token)}) if token else None


async def seen(dev: str):
    await _x().app_devices.update_one({"_id": dev}, {"$set": {"seen": time.time()}})


async def devices() -> list:
    return await _x().app_devices.find({}, {"uid": 1}).to_list(None)


async def close(dev: str, uid: int | None = None) -> bool:
    """Закрыть вход с этого телефона. uid — чей он: чужой кнопкой не закрыть."""
    x = _x()
    q = {"_id": dev} if uid is None else {"_id": dev, "uid": int(uid)}
    gone = (await x.app_devices.delete_one(q)).deleted_count > 0
    if gone:                                                 # тем же входом жетон больше не взять
        await x.app_logins.update_many({"dev": dev}, {"$set": {"state": "no"}})
    return gone
