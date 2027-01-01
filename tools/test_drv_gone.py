# -*- coding: utf-8 -*-
"""Отвязка телефона водителя и что остаётся на телефоне бывшего.

Владелец, 27 дек 2026: «почему не работает отвязка телефона у водителя» и
«когда они уезжают или мы их увольняем… нужно сделать так, чтобы на их телефоне
было так, будто они никогда в жизни на нас не работали».

Ручки STAR и водителя, сокет звонков и бот водителя — настоящие. Телеграм —
понарошку: помнит, что лежит в каждом чате, номера у бота общие на все чаты, и
стирать даёт двое суток, как настоящий. Наружу не уходит ни один запрос.

  А. «Отвязать»: доступ, чат, кнопка, геопозиция, трекер — и чужие чаты целы.
  Б. Что бот отвечает бывшему: на всё — игра, ни слова о работе.
  В. «Сменить телефон», привязка новой ссылкой, тот же телефон снова.
  Г. Уехал — вернулся: всё само, по разу; бот уехавшему не пишет.
  Д. Пределы: двое суток, нет связи, бота заблокировали, номеров не знаем.
  Е. Скрытый режим, привязка посреди чистки, тест-водитель, две чистки разом.
  Ж. Живое соединение звонков.
  З. Приложение водителя: игра вместо него, память телефона, возвращение.
  И. STAR: вопрос перед отвязкой виден целиком, «Отмена» ничего не делает.
  К. Чуткость: каждую порчу ловит провал пункта, а не обрыв сценария.

    python3 tools/test_drv_gone.py            (--без-порч — только сценарии)
"""
import asyncio, hashlib, hmac, json, logging, os, re, subprocess, sys, tempfile, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

НАСТОЯЩИЙ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.environ.get("GONE_ROOT") or НАСТОЯЩИЙ          # дерево с одним испорченным файлом
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import dotenv                                                    # noqa: E402
dotenv.load_dotenv = lambda *a, **k: False                       # ключи из .env тесту не нужны
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "OPERATOR_IDS", "AMBAR_MANAGER_IDS",
           "AMBAR_DRIVER_IDS", "AMBAR_OPERATOR_IDS", "AMBAR_SENIOR_STAR_IDS", "AMBAR_DEVICE_IDS", "DRIVER_WEBAPP_URL"):
    os.environ.pop(_k, None)
БОТ, ГЕО, СТАР = "11:TESTDRIVER", "12:TESTGEO", "13:TESTOWNER"
os.environ.update(MONGO_URI="", AMBAR_OWNER_IDS="1", DRIVER_BOT_TOKEN=БОТ, AMBAR_GEO_BOT_TOKEN=ГЕО,
                  AMBAR_OWNER_BOT_TOKEN=СТАР, DRIVER_BOT_USERNAME="test_driver_bot", AMBAR_TEST_DRIVER_IDS="5006")
logging.disable(logging.CRITICAL)
import aiohttp                                                   # noqa: E402
from aiohttp import web                                          # noqa: E402
from aiohttp.test_utils import TestClient, TestServer            # noqa: E402
from mongomock_motor import AsyncMongoMockClient                 # noqa: E402
import api_server, bizday, call_routes, config_staff as staff, db, driver_routes, drv_gone   # noqa: E402
import owner_auth, owner_routes, owner_sweep                     # noqa: E402
import driver_bot                                                # noqa: E402
from config_offices import OFFICES                               # noqa: E402
from telegram import Update                                      # noqa: E402
from telegram.ext import Application                             # noqa: E402
from telegram.request import HTTPXRequest                        # noqa: E402

FAIL, ПУНКТОВ, ТИХО = [], [0], [False]


def eq(имя, дали, ждём):
    ПУНКТОВ[0] += 1
    ок = дали == ждём
    if not ТИХО[0]:
        print(("  ok   " if ок else "  FAIL ") + имя + ("" if ок else f": {str(дали)[:400]} ≠ {str(ждём)[:300]}"))
    if not ок:
        FAIL.append(имя)


def шапка(t):
    if not ТИХО[0]:
        print("\n" + t)


# ── наружу — никуда ───────────────────────────────────────────────────────────
НАРУЖУ = []
_запрос = aiohttp.ClientSession._request


async def _только_сюда(self, method, url, **k):
    if "127.0.0.1" not in str(url):
        НАРУЖУ.append(re.sub(r"/bot[^/]+", "/bot", str(url)))
        raise aiohttp.ClientError("тест: наружу нельзя")
    return await _запрос(self, method, url, **k)
aiohttp.ClientSession._request = _только_сюда


# ── телеграм понарошку ────────────────────────────────────────────────────────
class Телеграм:
    def __init__(self):
        self.next, self.chats, self.menu, self.calls = {}, {}, {}, []
        self.down, self.shut, self.hook = (), set(), None         # down — боты, которым телеграм не отвечает

    def put(self, token, chat, text, hours=0.0, by="bot", kb=None, kind="sendMessage"):
        n = self.next[token] = self.next.get(token, 1000) + 1
        self.chats.setdefault((token, int(chat)), {})[n] = {
            "text": text, "by": by, "kb": kb, "kind": kind, "at": datetime.now(timezone.utc) - timedelta(hours=hours)}
        return n

    def чат(self, chat, token=БОТ):
        return [m["text"] for _, m in sorted(self.chats.get((token, int(chat)), {}).items())]

    async def call(self, token, method, p):
        self.calls.append((token, method, p))
        if self.hook:
            await self.hook(method, p)
        if token in self.down:
            return None
        chat = int(p.get("chat_id") or 0)
        if method == "getMe":
            return {"ok": True, "result": {"id": 11, "is_bot": True, "first_name": "DRIVE", "username": "test_driver_bot"}}
        if chat in self.shut:
            return {"ok": False, "error_code": 403, "description": "Forbidden: bot was blocked by the user"}
        box = self.chats.get((token, chat), {})
        нельзя = {"ok": False, "error_code": 400, "description": "Bad Request: message can't be deleted"}
        if method in ("deleteMessages", "deleteMessage"):
            ids = p["message_ids"] if method == "deleteMessages" else [p["message_id"]]
            if len(ids) > 100 or not ids:
                return {"ok": False, "error_code": 400, "description": "Bad Request: wrong number of messages"}
            есть = [i for i in ids if i in box]
            if any(datetime.now(timezone.utc) - box[i]["at"] > timedelta(hours=48) for i in есть):
                return нельзя
            if method == "deleteMessage" and not есть:
                return {"ok": False, "error_code": 400, "description": "Bad Request: message to delete not found"}
            for i in есть:
                del box[i]
            return {"ok": True, "result": True}
        if method == "setChatMenuButton":
            self.menu[chat] = p["menu_button"]
            return {"ok": True, "result": True}
        mid = self.put(token, chat, p.get("text") or p.get("caption") or "", kb=p.get("reply_markup"), kind=method)
        return {"ok": True, "result": {"message_id": mid, "date": int(time.time()), "chat": {"id": chat, "type": "private"},
                                       "text": p.get("text") or ""}}


TG = Телеграм()


async def _запрос_бота(self, url, method, request_data=None, **k):
    token, name = url.split("/bot", 1)[1].split("/", 1)
    res = await TG.call(token, name, dict(request_data.parameters) if request_data else {})
    return (200 if res["ok"] else res["error_code"]), json.dumps(res).encode()
HTTPXRequest.do_request = _запрос_бота
_настоящий_call = drv_gone._call
drv_gone._call = lambda token, method, p: TG.call(token, method, p)


# ── мир ───────────────────────────────────────────────────────────────────────
ЛЮДИ = {"Первый": 5001, "Второй": 5002, "Третий": 5003, "Четвёртый": 5004, "Пятый": 5005, "Тестовый": 5006}
СТАРОЕ = "трое суток назад"
КЛИЕНТ, ПРИЛОЖЕНИЕ = [None], [None]


def назад(**k):
    return datetime.now(timezone.utc) - timedelta(**k)


def день(n):
    return (datetime.strptime(bizday.biz_day(), "%Y-%m-%d") + timedelta(days=n)).strftime("%Y-%m-%d")


async def мир():
    global TG
    TG = Телеграм()
    db._db = AsyncMongoMockClient()["gone"]
    await db._db.drivers.create_index("name", unique=True)
    staff.AWAY.clear(); staff._AWAY_IDS.clear()
    staff._ROSTER.update(rows=[], test={}, gone={}, at=0.0)
    driver_bot._MENU.clear(); driver_bot._ATTEMPTS.clear()
    drv_gone._LATE.clear(); drv_gone._RUN.update(busy=False, again=False)
    for i, (n, tid) in enumerate(ЛЮДИ.items()):
        await db.driver_add(n, OFFICES[i % len(OFFICES)]["id"], 1, test=n == "Тестовый")
        await db._db.drivers.update_one({"name": n}, {"$set": {"telegram_id": tid, "linked_at": назад(days=40)}})
        TG.put(БОТ, tid, СТАРОЕ, 72)
        for k, t in enumerate(("заказ: улица, дом", "аванс выдан", "смена закрыта")):
            await db.drv_msg_add(tid, TG.put(БОТ, tid, t, 6 - k), назад(hours=6 - k))
        TG.put(БОТ, tid, "[сам] я на месте", 2, by="user")
        TG.put(БОТ, tid, "вам звонят", 1)
        поток = TG.put(ГЕО, tid, "[трансляция]", 5, by="user")
        for _ in range(5):
            проба = TG.put(ГЕО, tid, "игра", 5)
        await db.geo_probe_set(tid, n, проба)
        await db.driver_pos_set(n, bizday.biz_day(), 25.1, 55.2, назад(minutes=1), until=назад(days=-300), live=(tid, поток))
        await db.tracker_issue(n, n, 1)
    await staff.sync(force=True)


ВИСЕЛО = 26 * 3600                       # столько приложение простояло свёрнутым: подпись телеграма живёт сутки


def подпись(uid, token=БОТ, давно=0):
    d = {"auth_date": str(int(time.time()) - давно), "user": json.dumps({"id": uid, "first_name": "Т"}, separators=(",", ":"))}
    chk = "\n".join(f"{k}={v}" for k, v in sorted(d.items()))
    d["hash"] = hmac.new(hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest(), chk.encode(), hashlib.sha256).hexdigest()
    return urllib.parse.urlencode(d)


async def ответ(uid, давно=0, token=БОТ):
    """Приложение водителя спрашивает сервер: (код, что ответил). давно — сколько секунд назад его открыли."""
    r = await КЛИЕНТ[0].get("/api/driver/ping", headers={"Authorization": "tma " + подпись(uid, token, давно)})
    return r.status, await r.json() if r.content_type == "application/json" else {}


async def вход(uid, давно=0, token=БОТ):
    """То же коротко: (код, ok или причина отказа)."""
    код, j = await ответ(uid, давно, token)
    return код, "ok" if j.get("ok") else j.get("error")


async def стар(path, **body):
    r = await КЛИЕНТ[0].post(path, json=body, headers={"Authorization": "tma " + подпись(1, СТАР)})
    return r.status, await r.json()


async def дочистить():
    while drv_gone._TASKS:
        await asyncio.gather(*list(drv_gone._TASKS))
        await asyncio.sleep(0)           # законченную задачу gather отдаёт сразу — без этого из списка её убрать некогда


async def написал(uid, text):
    """Человек пишет боту водителя: сообщение ложится в чат и доходит до бота. Что бот ответил — [(текст, кнопка, адрес)]."""
    mid = TG.put(БОТ, uid, text, by="user")
    msg = {"message_id": mid, "date": int(time.time()), "chat": {"id": uid, "type": "private"},
           "from": {"id": uid, "is_bot": False, "first_name": "Т"}, "text": text}
    if text.startswith("/"):
        msg["entities"] = [{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}]
    app = ПРИЛОЖЕНИЕ[0]
    await app.process_update(Update.de_json({"update_id": mid, "message": msg}, app.bot))
    out = []
    for n, m in sorted(TG.chats[(БОТ, uid)].items()):
        if n > mid and m["by"] == "bot":
            b = (((m["kb"] or {}).get("inline_keyboard") or [[{}]])[0][0]) if m["kb"] else {}
            out.append((m["text"], b.get("text"), (b.get("web_app") or {}).get("url")))
    return out


async def уехал(имя, до=0, с=-200):
    await db._db.fin_people.replace_one({"_id": имя}, {"_id": имя, "work": [{"from": день(с), "to": день(до)}]}, upsert=True)
    await staff.sync_away()


async def выйдет(имя, через):
    """Новый: первый рабочий день — через столько дней, раньше не работал."""
    await db._db.fin_people.replace_one({"_id": имя}, {"_id": имя, "work": [{"from": день(через), "to": ""}]}, upsert=True)
    await staff.sync_away()


async def вернулся(имя):
    await db._db.fin_people.replace_one({"_id": имя}, {"_id": имя, "work": [{"from": день(-200), "to": день(-5)}, {"from": день(0), "to": ""}]}, upsert=True)
    await staff.sync_away()


ИГРА = [(drv_gone.GAME_TEXT, drv_gone.GAME_BTN, drv_gone.game_url())]
ИГРАТЬ = {"type": "web_app", "text": "Играть", "web_app": {"url": drv_gone.game_url()}}
ОБЩАЯ = {"type": "default"}
О_РАБОТЕ = re.compile(r"панел|менедж|доступ|смен|заказ|водител|ссылк|район|демо|геопоз|микрофон|\bid\b|работ|старш", re.I)


async def бывший(tid):
    r = await db.drv_gone_get(tid) or {}
    return r.get("why"), bool(r.get("cleaned_at"))


async def геочат(имя):
    tid = ЛЮДИ[имя]
    pos = await db._db.driver_pos.find_one({"_id": имя}) or {}
    return (len(TG.чат(tid, ГЕО)), any(p["_id"] == tid for p in await db.geo_probe_all()),
            "until" in pos, имя in await db.trackers_all())


async def записаны(uid):
    d = await db._db.driver_msgs.find_one({"_id": uid}) or {}
    return [TG.chats[(БОТ, uid)][m["m"]]["text"] for m in d.get("msgs") or [] if m["m"] in TG.chats[(БОТ, uid)]]


# ── А, Б ──────────────────────────────────────────────────────────────────────
async def часть_а():
    шапка("── А. «Отвязать» ──")
    await мир()
    eq("А до отвязки приложение открывается", await вход(5001), (200, "ok"))
    eq("А висело открытым больше суток: работающему — обычный отказ", await вход(5001, ВИСЕЛО), (401, "unauthorized"))
    до = TG.чат(5002)
    st, j = await стар("/api/owner/drivers/unlink", name="Первый")
    строка = next((r for r in j.get("links", []) if r.get("name") == "Первый"), {})
    eq("А ручка отвязки: принято, в списке — не привязан", (st, bool(строка), bool(строка.get("linked"))), (200, True, False))
    eq("А приложение закрыто сразу, не дожидаясь чистки, и сервер говорит «бывший»", await вход(5001), (403, "gone"))
    eq("А висело открытым больше суток — и тогда «бывший»: на экране старые заказы", await вход(5001, ВИСЕЛО), (403, "gone"))
    eq("А чужой аккаунт бывшим не считается", (await вход(777), await вход(777, ВИСЕЛО)), ((403, "forbidden"), (401, "unauthorized")))
    eq("А подпись не телеграма — обычный отказ, кем ни назовись", (await вход(5001, 0, "11:ЧУЖОЙ"), await вход(5001, ВИСЕЛО, "11:ЧУЖОЙ")),
       ((401, "unauthorized"), (401, "unauthorized")))
    читаем = staff.sync

    async def _молчит(*a, **k):
        raise RuntimeError("база молчит")
    staff.sync = _молчит
    try:
        eq("А база не отвечает — обычный отказ, а не сбой", await вход(5001, ВИСЕЛО), (401, "unauthorized"))
    finally:
        staff.sync = читаем
    await дочистить()
    eq("А чат с ботом: осталось только то, что телеграм стирать не даёт", TG.чат(5001), [СТАРОЕ])
    eq("А чаты остальных не тронуты", (TG.чат(5002), await вход(5002)), (до, (200, "ok")))
    eq("А у поля ввода — «Играть», открывается сразу игрой", (TG.menu.get(5001), "g=1" in drv_gone.game_url()), (ИГРАТЬ, True))
    eq("А геопозиция: чат пуст, проба снята, трансляция погашена, ключ трекера отозван", await геочат("Первый"), (0, False, False, False))
    eq("А у остальных геопозиция и трекер на месте", await геочат("Второй"), (6, True, True, True))
    eq("А запись: отвязан, телефон почищен", await бывший(5001), ("unlink", True))
    eq("А бот ему больше не пишет", (staff.DRIVER_IDS.get("Первый"), staff.driver_chats("Первый")), (None, []))
    eq("А в расписании человек остался", "Первый" in staff.driver_names(), True)
    n = len(TG.calls)
    await drv_gone.run()
    eq("А второй раз к почищенному телефону не ходим", len(TG.calls) - n, 0)
    st, j = await стар("/api/owner/drivers/unlink", name="Никто")
    eq("А незнакомое имя — отказ", (st, j.get("error")), (404, "unknown_driver"))
    st, _ = await стар("/api/owner/drivers/unlink", name="Первый")
    await дочистить()
    eq("А отвязать отвязанного — ничего не меняет", (st, await бывший(5001), len(TG.calls) - n), (200, ("unlink", True), 0))

    шапка("── Б. Что бот отвечает бывшему ──")
    старые = TG.чат(5001)
    for что in ("/start", "/start drv_OLDCODE1", "OLDCODE1", "/demo", "/where", "/id", "/mic"):
        eq(f"Б «{что}» — игра и ничего кроме", await написал(5001, что), ИГРА)
    for _ in range(6):
        ответ = await написал(5001, "/start drv_OLDCODE1")
    eq("Б коды кончились («слишком много попыток») — всё равно игра", ответ, ИГРА)
    eq("Б на обычные слова молчит", await написал(5001, "ребята, верните доступ"), [])
    слова = [m["text"] for m in TG.chats[(БОТ, 5001)].values() if m["by"] == "bot" and m["text"] not in старые]
    eq("Б в ответах бывшему нет ни слова о работе", [t for t in слова if О_РАБОТЕ.search(t)], [])
    сам = await записаны(5001)
    eq("Б его собственные сообщения записаны на стирание, игра — нет",
       ("/where" in сам, "ребята, верните доступ" in сам, drv_gone.GAME_TEXT in сам), (True, True, False))
    eq("Б чистка раз в пять минут идёт в его чат ботом водителя", owner_sweep._token_for(5001), БОТ)
    eq("Б работающему бот отвечает как прежде", [x[1:] for x in await написал(5002, "/start")],
       [("Открыть панель", driver_bot.DRIVER_WEBAPP_URL)])
    eq("Б работающему /demo, /mic — своё, не игра", ("Демо" in (await написал(5002, "/demo"))[0][0],
       "микрофона" in (await написал(5002, "/mic"))[0][0]), (True, True))
    eq("Б чужому — как прежде: нужна ссылка", "ссылку-приглашение" in (await написал(777, "/start"))[0][0], True)
    eq("Б чужому на негодный код — отказ, и оба сообщения записаны на стирание",
       ("недействительна" in (await написал(778, "/start drv_OLDCODE1"))[0][0], len(await записаны(778))), (True, 2))
    TG.menu.clear()
    n = await driver_bot.away_sync(ПРИЛОЖЕНИЕ[0].bot)
    eq("Б бот сам следит за кнопкой: у бывшего «Играть», у работающих общая",
       (TG.menu.get(5001), TG.menu.get(5002), TG.menu.get(5006), n), (ИГРАТЬ, ОБЩАЯ, ОБЩАЯ, 6))
    eq("Б ничего не изменилось — кнопок не трогает", await driver_bot.away_sync(ПРИЛОЖЕНИЕ[0].bot), 0)


# ── В ─────────────────────────────────────────────────────────────────────────
async def часть_в():
    шапка("── В. Смена телефона и привязка ──")
    await мир()
    st, j = await стар("/api/owner/drivers/code", name="Третий")
    eq("В привязанному без подтверждения ссылку не даём", (st, j.get("error"), await вход(5003)), (409, "linked", (200, "ok")))
    st, j = await стар("/api/owner/drivers/code", name="Третий", force=True)
    await дочистить()
    код = j.get("code") or ""
    eq("В ссылка выдана, прежний телефон закрыт и почищен", (st, len(код), await вход(5003), TG.чат(5003), await бывший(5003)),
       (200, 8, (403, "gone"), [СТАРОЕ], ("change", True)))
    eq("В трекер при смене телефона остаётся", (await геочат("Третий"))[3], True)
    ответ = await написал(5903, f"/start drv_{код}")
    eq("В новый телефон привязан", (ответ[0][0].startswith("Готово: вы подключены как Третий"), await вход(5903)), (True, (200, "ok")))
    eq("В старый так и закрыт", await вход(5003), (403, "gone"))
    eq("В бот пишет на новый", staff.driver_chats("Третий"), [5903])
    eq("В его «/start drv_…» и ответ записаны на стирание", len(await записаны(5903)), 2)
    # Ссылку дали тому же телефону, что был раньше.
    st, j = await стар("/api/owner/drivers/code", name="Третий", force=True)
    await дочистить()
    TG.menu.clear()
    await написал(5003, f"/start drv_{j.get('code')}")
    eq("В прежний телефон привязали снова: кнопка сразу общая, записи о бывшем нет", (TG.menu.get(5003), await бывший(5003)), (ОБЩАЯ, (None, False)))
    # Привязал бот, а сервер — другая служба и ещё помнит прошлое.
    staff._ROSTER["gone"][5003] = "Третий"
    staff.DRIVER_BY_TG.pop(5003); staff.DRIVER_IDS.pop("Третий")
    staff._ROSTER["at"] = time.time() + 3600
    eq("В сервер ещё помнит его бывшим — перед отказом перечитывает и пускает", await вход(5003), (200, "ok"))
    # Аккаунт вписали обратно без ссылки: запись о бывшем ещё лежит, но он уже работает.
    await db.unlink_driver("Второй"); await staff.sync(force=True)
    await db.driver_adopt("Второй", 5002); await staff.sync(force=True)
    eq("В привязан без ссылки — уже не бывший", (staff.is_gone(5002), staff.has_left(5002), await вход(5002)), (False, False, (200, "ok")))
    await drv_gone.run()
    eq("В и чат его не чистим, запись убираем", (len(TG.чат(5002)), await бывший(5002)), (6, (None, False)))
    ссылка = await написал(5002, "/start drv_OLDCODE1")
    eq("В работающему старая ссылка — «недействительна», не игра", "недействительна" in ссылка[0][0], True)


# ── Г ─────────────────────────────────────────────────────────────────────────
async def часть_г():
    шапка("── Г. Уехал — вернулся ──")
    await мир()
    await уехал("Четвёртый", до=0)
    eq("Г уехал: приложение закрыто", await вход(5004), (403, "away"))
    eq("Г уехал: бот не пишет, но узнаёт", (staff.driver_chats("Четвёртый"), (staff.driver_by_tg(5004) or {}).get("name"), staff.has_left(5004)),
       ([], "Четвёртый", True))
    eq("Г остальным пишет", staff.driver_chats("Второй"), [5002])
    await staff.sync(force=True)
    eq("Г перечитали реестр — уехавшему всё так же не пишет", staff.driver_chats("Четвёртый"), [])
    # Реестр перечитывают в два приёма: люди, потом отъезды. Сообщение, ушедшее между ними, уехавшему тоже не нужно.
    посреди, как_было = [], db.drv_gone_all
    async def между():
        посреди.append(staff.driver_chats("Четвёртый"))
        return await как_было()
    db.drv_gone_all = между
    try:
        await staff.sync(force=True)
    finally:
        db.drv_gone_all = как_было
    eq("Г и посреди перечитывания", посреди, [[]])
    await drv_gone.run()
    eq("Г чат уехавшего почищен сам, без «Отвязать»", (TG.чат(5004), TG.menu.get(5004), await бывший(5004)), ([СТАРОЕ], ИГРАТЬ, ("away", True)))
    eq("Г геопозиция снята, ключ трекера ждёт возвращения", await геочат("Четвёртый"), (0, False, False, True))
    eq("Г чаты работающих целы", (len(TG.чат(5002)), TG.menu.get(5002)), (6, None))
    n = len(TG.calls)
    await drv_gone.run(); await staff.sync(force=True); await drv_gone.run()
    eq("Г за один отъезд — одна чистка", len(TG.calls) - n, 0)
    eq("Г уехавшему бот отвечает игрой", (await написал(5004, "/start"), await написал(5004, "/where")), (ИГРА, ИГРА))
    eq("Г «бывшим» (gone) уехавший не считается: телефон привязан", (staff.is_gone(5004), 5004 in staff._ROSTER["gone"]), (False, False))
    # Служба только что поднялась: кто уехал, ещё не прочитано, а аккаунт известен из .env.
    staff.AWAY.clear(); staff._AWAY_IDS.clear()
    staff._ROSTER.update(rows=[], test={}, gone={}, at=0.0)
    n = len(TG.calls)
    await drv_gone.run()
    eq("Г сервер перезапустили — уехавшего за вернувшегося не принимаем",
       (len(TG.calls) - n, await бывший(5004), TG.menu.get(5004)), (0, ("away", True), ИГРАТЬ))
    # Точка от уехавшего не хранится: телефон мог слать её по старой памяти.
    app = ПРИЛОЖЕНИЕ[0]
    т0 = (await db._db.driver_pos.find_one({"_id": "Четвёртый"}))["at"]
    for uid in (5004, 5002):
        await app.process_update(Update.de_json({"update_id": uid, "message": {
            "message_id": 90000 + uid, "date": int(time.time()), "chat": {"id": uid, "type": "private"},
            "from": {"id": uid, "is_bot": False, "first_name": "Т"},
            "location": {"latitude": 25.0, "longitude": 55.0, "live_period": 3600}}}, app.bot))
    p4, p2 = [(await db._db.driver_pos.find_one({"_id": n})) for n in ("Четвёртый", "Второй")]
    eq("Г точку уехавшего не берём, работающего — берём", (p4["at"] == т0, p2["lat"]), (True, 25.0))
    eq("Г висело открытым больше суток — ответ уехавшему тот же, с днём отъезда",
       (await ответ(5004, ВИСЕЛО), (await ответ(5004))[1].get("since")), (await ответ(5004), staff.away_since("Четвёртый")))
    await вернулся("Четвёртый")
    eq("Г вернулся: приложение открыто сразу, бот снова пишет", (await вход(5004), staff.driver_chats("Четвёртый")), ((200, "ok"), [5004]))
    eq("Г вернулся, а страница висит с прошлых суток: обычный отказ", await вход(5004, ВИСЕЛО), (401, "unauthorized"))
    await drv_gone.run()
    eq("Г вернулся: кнопка общая, записи нет", (TG.menu.get(5004), await бывший(5004)), (ОБЩАЯ, (None, False)))
    TG.put(БОТ, 5004, "новый заказ")
    await уехал("Четвёртый", до=0, с=0)
    await drv_gone.run()
    eq("Г уехал второй раз — чистим снова", ("новый заказ" in TG.чат(5004), TG.menu.get(5004)), (False, ИГРАТЬ))
    # Отъезд отметили в «Зарплатах» — и больше никто реестр не перечитывал.
    await db._db.fin_people.replace_one({"_id": "Второй"}, {"_id": "Второй", "work": [{"from": день(-9), "to": день(0)}]}, upsert=True)
    staff._ROSTER["at"] = 0.0
    await drv_gone.run()
    eq("Г отъезд отметили — ближайший круг узнал сам", (TG.чат(5002), staff.driver_chats("Второй")), ([СТАРОЕ], []))
    # Уехал давно, трансляция стоит третьи сутки: стереть её телеграм не даст — оставляем до возвращения.
    await db._db.geo_probes.update_one({"_id": 5005}, {"$set": {"at": назад(hours=60)}})
    for m in TG.chats[(ГЕО, 5005)].values():
        m["at"] = назад(hours=60)
    await уехал("Пятый", до=-30)
    await drv_gone.run()
    eq("Г уехал месяц назад: чат почищен, старая трансляция не тронута", (TG.чат(5005), await геочат("Пятый")), ([СТАРОЕ], (6, True, True, True)))
    # Отвязали того, кто уже уехал, — и вернулся он в расписание без телефона.
    await db.unlink_driver("Пятый"); await staff.sync(force=True); await drv_gone.run()
    eq("Г уехавшего отвязали: бывший и дальше", (await бывший(5005), await вход(5005)), (("unlink", True), (403, "gone")))
    # Отвязала другая служба, а в приложении, висевшем больше суток, никто больше сервер не спрашивал.
    await db.unlink_driver("Третий"); staff._ROSTER["at"] = 0.0
    eq("Г отвязали мимо этой службы — висевшее открытым узнаёт с первого вопроса", await вход(5003, ВИСЕЛО), (403, "gone"))
    # Новый: привязали до первого рабочего дня. Он не уехал — игры, чистки и молчания бота быть не должно.
    await мир()
    await выйдет("Четвёртый", 3)
    await drv_gone.run(); await driver_bot.away_sync(ПРИЛОЖЕНИЕ[0].bot)
    r = await КЛИЕНТ[0].get("/api/driver/ping", headers={"Authorization": "tma " + подпись(5004)})
    eq("Г новый до первого дня: приложение закрыто, дня отъезда в ответе нет", (r.status, await r.json()), (403, {"error": "away", "since": ""}))
    eq("Г новый до первого дня, висело больше суток: обычный отказ, не игра", await вход(5004, ВИСЕЛО), (401, "unauthorized"))
    eq("Г новый до первого дня: не бывший, чат цел, кнопка общая, бот пишет",
       (staff.has_left(5004), len(TG.чат(5004)), TG.menu.get(5004), await бывший(5004), staff.driver_chats("Четвёртый")),
       (False, 6, ОБЩАЯ, (None, False), [5004]))
    eq("Г новый до первого дня: на /start — «не на работе», а не игра",
       await написал(5004, "/start"), [("Панель закрыта: вы сейчас не на работе.\n\nОна откроется сама, когда вы выйдете на смену.", None, None)])
    await выйдет("Четвёртый", 0)
    eq("Г новый вышел: приложение открыто", await вход(5004), (200, "ok"))
    await db._db.fin_people.replace_one({"_id": "Четвёртый"}, {"_id": "Четвёртый", "work": [{"from": день(-60), "to": день(-9)}, {"from": день(4), "to": ""}]}, upsert=True)
    await staff.sync_away(); await drv_gone.run()
    eq("Г уехал, и день возвращения уже известен: до него — бывший", (await вход(5004), staff.has_left(5004), TG.чат(5004), TG.menu.get(5004)),
       ((403, "away"), True, [СТАРОЕ], ИГРАТЬ))


# ── Д ─────────────────────────────────────────────────────────────────────────
async def часть_д():
    шапка("── Д. Пределы ──")
    await мир()
    # Среди записанных — и те, что старше двух суток: пачка целиком не стирается.
    for m in TG.chats[(БОТ, 5001)].values():
        m["at"] = назад(hours=60)
    for i in range(90):
        ч = 49 if i < 37 else 3
        await db.drv_msg_add(5001, TG.put(БОТ, 5001, f"{ч} ч", ч), назад(hours=ч))
    TG.put(БОТ, 5001, "[сам] пишу", 1, by="user")
    n = len(TG.calls)
    await db.unlink_driver("Первый"); await staff.sync(force=True); await drv_gone.run()
    пачки = [p["message_ids"] for t, m, p in TG.calls[n:] if m == "deleteMessages" and t == БОТ]
    eq("Д старые сообщения в пачке не мешают стереть остальные", (len(TG.чат(5001)), sorted(set(TG.чат(5001)[6:]))), (6 + 37, ["49 ч"]))
    eq("Д дошли до старых — вниз по номерам не идём", len(пачки) < 200, True)
    eq("Д больше ста номеров за раз не просим", max([len(p) for p in пачки] or [999]) <= 100, True)
    # Связи нет.
    for кого, бот, осталось in (("бота водителя", БОТ, (6, 0)), ("бота геопозиции", ГЕО, (1, 6))):
        await мир()
        TG.down = (бот,)
        await стар("/api/owner/drivers/unlink", name="Первый"); await дочистить()
        eq(f"Д телеграм не отвечает у {кого}: доступ всё равно закрыт, чистка ждёт",
           (await вход(5001), await бывший(5001), (len(TG.чат(5001)), len(TG.чат(5001, ГЕО)))), ((403, "gone"), ("unlink", False), осталось))
        await drv_gone.run()
        TG.down = ()
        await drv_gone.run()
        eq(f"Д телеграм вернулся у {кого} — следующим кругом почищено всё",
           (await бывший(5001), TG.чат(5001), await геочат("Первый")), (("unlink", True), [СТАРОЕ], (0, False, False, False)))
    # Прошло двое суток — стирать нечего и незачем.
    await мир()
    await db.unlink_driver("Первый"); await staff.sync(force=True)
    await db._db.drv_gone.update_one({"_id": 5001}, {"$set": {"at": назад(hours=49)}})
    n = len(TG.calls)
    await drv_gone.run()
    eq("Д отвязан трое суток назад и не почищен — больше не пробуем", (len(TG.calls) - n, await бывший(5001)), (0, ("unlink", False)))
    # Человек заблокировал бота.
    await мир()
    TG.shut.add(5001)
    n = len(TG.calls)
    await стар("/api/owner/drivers/unlink", name="Первый"); await дочистить()
    eq("Д бот заблокирован: один отказ — и готово, без шестидесяти запросов",
       (await бывший(5001), len([1 for t, m, p in TG.calls[n:] if m == "deleteMessages" and t == БОТ])), (("unlink", True), 1))
    # Ни одного номера не знаем — откуда идти вниз, неизвестно.
    await мир()
    await db._db.driver_msgs.delete_many({})
    await стар("/api/owner/drivers/unlink", name="Первый"); await дочистить()
    eq("Д номеров нет — не «готово», а повторить", await бывший(5001), ("unlink", False))
    await db.drv_msg_add(5002, TG.put(БОТ, 5002, "свежее"), назад(hours=0))
    await drv_gone.run()
    eq("Д бот написал другому — номер известен, чат бывшего почищен", (await бывший(5001), TG.чат(5001)), (("unlink", True), [СТАРОЕ]))
    # Телеграм просит подождать; не отвечает вовсе.
    ответы = [{"ok": False, "error_code": 429, "parameters": {"retry_after": 0.01}}, {"ok": True, "result": True}]

    class _Ответ:
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def json(self):
            if not ответы: raise ValueError("не разобрать")
            return ответы.pop(0)

    class _Сессия(_Ответ):
        def __init__(self, **k): pass
        def post(self, url, json=None): return _Ответ()
    класс, спать = aiohttp.ClientSession, asyncio.sleep
    ждали = []

    async def _сон(s):
        ждали.append(round(s, 2)); await спать(0)
    aiohttp.ClientSession, asyncio.sleep = _Сессия, _сон
    try:
        a, b = await _настоящий_call(БОТ, "deleteMessages", {}), await _настоящий_call(БОТ, "deleteMessages", {})
    finally:
        aiohttp.ClientSession, asyncio.sleep = класс, спать
    eq("Д просят подождать — ждём и повторяем; ответа нет — None", (a, b, ждали), ({"ok": True, "result": True}, None, [0.51]))


# ── Е ─────────────────────────────────────────────────────────────────────────
async def часть_е():
    шапка("── Е. Скрытый режим, гонки, тест-водитель ──")
    await мир()
    игра = TG.put(БОТ, 5005, "прикрытие")
    await db.panic_set("drv:Пятый", True, "", {"cover_msg": игра})
    await стар("/api/owner/drivers/unlink", name="Пятый"); await дочистить()
    eq("Е скрытый режим: игра в чате остаётся, остальное стёрто", TG.чат(5005), [СТАРОЕ, "прикрытие"])
    # Привязали снова посреди чистки: дальше это рабочий чат.
    await мир()
    await db.unlink_driver("Первый")
    await db.set_driver_code("Первый", "GOODCODE", 1)
    await staff.sync(force=True)
    пачек = []

    async def _посреди(method, p):
        if method == "deleteMessages" and p["chat_id"] == 5001:
            пачек.append(1)
            if len(пачек) == 1:
                await db.link_driver("GOODCODE", 5001, {}); await staff.sync(force=True)
    TG.hook = _посреди
    await drv_gone.run()
    TG.hook = None
    eq("Е привязали посреди чистки — остановилась", (len(пачек), await вход(5001), await бывший(5001)), (1, (200, "ok"), (None, False)))
    eq("Е и трансляцию его уже не трогает", await геочат("Первый"), (6, True, True, True))
    # Тест-водитель записан ещё и в .env: отвязанный кнопкой, он обратно не войдёт.
    await мир()
    await уехал("Тестовый")
    eq("Е тест-водитель до отвязки входит, отъезд его не касается", (await вход(5006), await вход(5006, ВИСЕЛО)), ((200, "ok"), (401, "unauthorized")))
    await стар("/api/owner/drivers/unlink", name="Тестовый"); await дочистить()
    eq("Е тест-водителя отвязали — игра и у него", (await вход(5006), TG.чат(5006), await бывший(5006)), ((403, "gone"), [СТАРОЕ], ("unlink", True)))
    eq("Е и в висевшем открытым больше суток", await вход(5006, ВИСЕЛО), (403, "gone"))
    # Просят чистить, пока чистка идёт: вторая не начинается рядом, а идёт следом.
    круги, сразу = [], []
    настоящий = drv_gone.tick

    async def _круг():
        круги.append(1); сразу.append(1)
        eqмакс.append(len(сразу))
        await asyncio.sleep(0.02)
        сразу.pop()
        return 1
    eqмакс = []
    drv_gone.tick = _круг
    try:
        drv_gone.wake(); drv_gone.wake(); await asyncio.sleep(0.005); drv_gone.wake()
        await дочистить()
    finally:
        drv_gone.tick = настоящий
    eq("Е три просьбы разом — по одной чистке за раз, и ещё круг после", (max(eqмакс), len(круги)), (1, 2))
    # Реестр бывших не прочитался — помним прежний, а не «никого».
    было = db.drv_gone_all

    async def _сбой(): raise RuntimeError("база")
    db.drv_gone_all = _сбой
    try:
        await staff.sync(force=True)
    finally:
        db.drv_gone_all = было
    eq("Е база моргнула — бывший остаётся бывшим", staff.is_gone(5006), True)
    # Человек сидит ещё и в операторах: его чат в реестре — операторский, чужим ботом не стираем.
    await мир()
    os.environ["OPERATOR_IDS"], os.environ["OPERATOR_BOT_TOKEN"] = "5001", "14:TESTOPER"
    try:
        await db.unlink_driver("Первый"); await staff.sync(force=True)
        eq("Е он же оператор: чат в реестре — операторского бота", (owner_sweep._token_for(5001), drv_gone._ours(5001)), ("14:TESTOPER", False))
        await drv_gone.run()
        d = await db._db.driver_msgs.find_one({"_id": 5001})
        eq("Е он же оператор: чат водителя почищен, записи операторского не тронуты", (TG.чат(5001), len(d["msgs"])), ([СТАРОЕ], 3))
    finally:
        os.environ.pop("OPERATOR_IDS"); os.environ.pop("OPERATOR_BOT_TOKEN")


# ── Ж ─────────────────────────────────────────────────────────────────────────
async def часть_ж():
    шапка("── Ж. Живое соединение ──")
    await мир()

    async def связь(uid):
        ws = await КЛИЕНТ[0].ws_connect("/api/call/ws")
        await ws.send_json({"tma": подпись(uid), "env": {}})
        return ws, (await ws.receive_json(timeout=5)).get("t")

    async def чем_кончилось(ws):
        """Что пришло до закрытия и закрыто ли."""
        видел = []
        while True:
            try:
                m = await ws.receive(timeout=0.4)
            except asyncio.TimeoutError:
                return видел, False
            if m.type != aiohttp.WSMsgType.TEXT:
                return видел, True
            видел.append(json.loads(m.data).get("t"))
    первый, a = await связь(5001)
    второй, b = await связь(5002)
    eq("Ж работающие на связи", (a, b), ("ready", "ready"))
    await стар("/api/owner/drivers/unlink", name="Первый"); await дочистить()
    видел, закрыт = await чем_кончилось(первый)
    eq("Ж отвязали — его соединение закрыто", (видел[-1:], закрыт), (["denied"], True))
    eq("Ж у остальных связь цела", (await чем_кончилось(второй))[1], False)
    _, t = await связь(5001)
    eq("Ж заново не войти", t, "denied")
    await уехал("Четвёртый")
    _, t = await связь(5004)
    eq("Ж уехавшего на связь не пускаем", t, "denied")
    w6, t = await связь(5006)
    eq("Ж тест-водителя — пускаем", t, "ready")
    await второй.close(); await w6.close()


# ── З, И. Страницы ────────────────────────────────────────────────────────────
def функция(src, имя):
    i = src.index(f"function {имя}(")
    if src[max(0, i - 6):i] == "async ":
        i -= 6
    j = src.index("{", src.index(")", i)); depth = 0
    for k in range(j, len(src)):
        depth += src[k] == "{"; depth -= src[k] == "}"
        if depth == 0:
            return src[i:k + 1]
    raise ValueError(имя)


def строка(src, начало):
    i = src.index(начало)
    return src[i:src.index("\n", i)]


def node(js):
    with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as f:
        f.write(js)
    try:
        r = subprocess.run(["node", f.name], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(f.name)
    if r.returncode or not r.stdout.strip():
        raise RuntimeError("node упал: " + (r.stderr or r.stdout)[-600:])
    return json.loads(r.stdout)


# Чего в вырезанном коде нет, то — пустая функция; память, таймеры и сервер — свои.
СРЕДА = r'''
const __noop = function(){};
function __env(o){
  const store = {...(o.store || {})}, cls = new Set(o.cls || []), els = {}, timers = [], on = {}, calls = [];
  const el = id => els[id] || (els[id] = {id, textContent: '', dataset: {}, style: {}, h: {}, value: '', cls: new Set(),
    classList: {add(c){ els[id].cls.add(c); }, remove(c){ els[id].cls.delete(c); },
                toggle(c, v){ v ? els[id].cls.add(c) : els[id].cls.delete(c); }, contains(c){ return els[id].cls.has(c); }},
    addEventListener(t, f){ (els[id].h[t] = els[id].h[t] || []).push(f); }, querySelectorAll(){ return []; }, querySelector(){ return null; }});
  const base = {
    __store: store, __cls: cls, __els: els, __timers: timers, __calls: calls, __on: on, __reloads: 0, __toasts: [],
    setTimeout(f, ms){ timers.push({f, ms}); return timers.length; }, clearTimeout(n){ if(n && timers[n - 1]) timers[n - 1].f = __noop; },
    setInterval(){ return 0; },
    location: {search: o.search || '', reload(){ base.__reloads++; }},
    localStorage: {getItem(k){ if(o.nostore) throw new Error('память'); return k in store ? store[k] : null; },
                   setItem(k, v){ if(o.nostore) throw new Error('память'); store[k] = String(v); }, removeItem(k){ if(o.nostore) throw new Error('память'); delete store[k]; }},
    document: {hidden: false, title: 'AMBAR · Водитель', body: {style: {}, classList: {add(){}, remove(){}}},
      documentElement: {classList: {add(c){ cls.add(c); }, toggle(c, v){ v ? cls.add(c) : cls.delete(c); }, contains(c){ return cls.has(c); }}},
      getElementById: el, querySelector(){ return null; }, querySelectorAll(){ return []; }, addEventListener(t, f){ (on[t] = on[t] || []).push(f); }},
    tg: {version: '9.0'}, CAR_SHOT_KEY: 'car_shot', XP_DRAFT_KEY: 'xp_draft', CALL: {quit(){ base.__closed = (base.__closed || 0) + 1; }}, CALLS: null,
    // игра (vendor/ambar-play.js): что страница ей сказала и чего от неё ждёт
    __play: {}, AmbarPlay: {on(h){ Object.assign(base.__play, h); }, sync(s){ Object.assign(base.__play, s); }, open(){}},
    window: {addEventListener(){}}, toast(t){ base.__toasts.push(t); }, _toast(t){ base.__toasts.push(t); }, escS: s => String(s), _meName: () => 'Я',
    drvApi: {drvFetch(path){ calls.push(path); return base.__server(path); }},
    ...o.add,
  };
  return new Proxy(base, {has(){ return true; }, get(t, k){ if(k === Symbol.unscopables) return undefined; return k in t ? t[k] : k in globalThis ? globalThis[k] : __noop; }});
}
const __tick = async () => { for(let i = 0; i < 12; i++) await new Promise(r => setImmediate(r)); };
const __no = (status, error, since) => () => Promise.reject(Object.assign(new Error('x'), {status, payload: error ? {error, since} : undefined}));
const __net = () => Promise.reject(new Error('сети нет'));
const __yes = (panic) => path => path === '/api/driver/ping' ? Promise.resolve({ok: true, driver: {name: 'Тест', district_name: ''}, panic: !!panic}) : __net();
const __out = {};
'''


def страница_водителя(src):
    """Пункты по тексту страницы: [(имя, что вышло, что ждали)]."""
    п = []
    eq = lambda *a: п.append(a)                                                                                           # noqa: E731
    первый = src[src.index("<script>") + 8:src.index("</script>")]
    eq("З штора — первым скриптом страницы, до стилей", ("hid-boot" in первый, src.index("<script>") < src.index("<style>")), (True, True))
    eq("З штора прячет всё, кроме игры", all(src.count(s) == 1 for s in (
        "html.hid-boot body{visibility:hidden}", "html.hid-boot #ambarPlay{z-index:400;visibility:visible}")), True)
    eq("З игра встаёт первой в теле страницы, сразу под шторой", len(re.findall(
        r"<body[^>]*>\s*(?:<!--.*?-->\s*)*<div id=\"ambarPlay\"></div>\n<script>try\{ AmbarPlay\.mount\('drive', document\.documentElement\.classList\.contains\('hid-boot'\)\); \}catch\(e\)\{\}</script>", src, re.S)), 1)
    код = "\n".join([строка(src, "let GONE = false;"), строка(src, "try{ GONE = "),
                     строка(src, "const errCode"), строка(src, "const isEarly"), строка(src, "const isLockOut"), строка(src, "const isGone"), строка(src, "let _goneAsk"), строка(src, "let PNC_SAY"), строка(src, "let PNC_ASK"), строка(src, "const pncId"),
                     строка(src, "const APP_TITLE"), строка(src[src.index("function goneAgain("):], "document.addEventListener(")]
                    + [функция(src, f) for f in ("boot", "lockOut", "goneSet", "goneBack", "goneAgain", "load", "shLoad",
                                                 "panicWatch", "pncSay", "panicTell", "panicSet", "pncDot", "pncHold", "pncSync", "panicAsk", "panicRemote", "paintPanic", "callHush")]
                    + [строка(src, "try{ AmbarPlay.on(")])
    js = СРЕДА + "const __head = " + json.dumps(первый) + ";\nfunction __page(env){ with(env){ return (function(){\n" + r'''
  let ME = null, ORDERS = null, EXP = null, HIST = null, LOCKED = false, PANIC = false, TAB = 'orders', SH = null, GM = null, _handAt = 0, _expSig = null;
  ''' + код + r'''
  return {boot, load, shLoad, panicWatch, panicSet, st: () => ({GONE, LOCKED, PANIC, me: !!ME})};
  })(); } }
const виды = (env, p) => ({игра: env.__cls.has('hid-boot') && !!env.__play.active, заголовок: env.document.title,
  отказ: (env.__els.deny || {cls: new Set()}).cls.has('show') ? env.__els.denyT.textContent : '', память: Object.keys(env.__store).sort(), заново: env.__reloads, ...p.st()});
const запуск = async (o, server) => { const env = __env(o); env.__server = server; const p = __page(env); await p.boot(); await __tick(); return [env, p]; };
(async () => {
  const РАБОТА = {bf_best: '900', ambar_panic: '0', ambar_panic_press: 'н', drv_test: '1', car_shot: '{}', xp_draft: '{}', ambar_map: 'x', чужое: 'z'};
  // первый кадр: что решает скрипт в <head>
  __out.штора = [['?g=1', {}], ['?v=2&g=1', {}], ['', {ambar_gone: '1'}], ['', {ambar_panic: '1'}], ['', {}], ['?g=10', {}], ['?bg=1', {}], ['', {ambar_gone: '0'}]].map(([search, store]) => {
    const env = __env({search, store}); new Function('env', 'with(env){' + __head + '}')(env); return env.__cls.has('hid-boot'); });
  // работающий
  let [e, p] = await запуск({store: {}}, __yes());
  __out.работает = [виды(e, p), e.__els.dName.textContent];
  // отвязали: приложение открывают
  [e, p] = await запуск({store: {...РАБОТА}}, __no(403, 'gone'));
  const до = e.__reloads; e.__timers.filter(t => t.ms === 120).forEach(t => t.f());
  __out.отвязан = [виды(e, p), до, e.__closed || 0];
  [e, p] = await запуск({store: {...РАБОТА}}, __no(403, 'away', '2026-12-20'));
  __out.уехал = виды(e, p);
  // новый: первый рабочий день ещё впереди
  [e, p] = await запуск({store: {...РАБОТА}}, __no(403, 'away', '')); __out.новый = [виды(e, p), (e.__els.denyS || {}).textContent || ''];
  // первый вопрос серверу не ждёт телеграма о геопозиции
  let env = __env({store: {}, add: {geoReady: () => new Promise(() => {})}}); env.__server = __no(403, 'gone'); p = __page(env); p.boot(); await __tick();
  __out.не_ждём = виды(env, p).игра;
  // отвязали, пока приложение открыто: опрос заказов, опрос смены
  for(const имя of ['load', 'shLoad']){
    [e, p] = await запуск({store: {}}, __yes()); e.__server = __no(403, 'gone'); await p[имя](); await __tick();
    __out[имя] = [виды(e, p).игра, e.__store.ambar_gone, e.__timers.some(t => t.ms === 120)];
  }
  // скрытый режим: партия не обрывается, перезагрузки нет
  [e, p] = await запуск({store: {ambar_panic: '1', bf_best: '5'}}, __yes(true)); e.__server = __no(403, 'gone'); await p.panicWatch(); await __tick();
  __out.скрытый = [виды(e, p), e.__timers.some(t => t.ms === 120)];
  // бывший открыл снова
  const ждёт = {store: {ambar_gone: '1', bf_best: '5'}};
  [e, p] = await запуск(ждёт, __no(403, 'gone')); __out.снова = [виды(e, p), e.__calls.length, e.__timers.some(t => t.ms === 10000)];
  // память недоступна — игра без перезагрузок по кругу
  [e, p] = await запуск({nostore: true}, __no(403, 'gone')); __out.без_памяти = [виды(e, p).игра, e.__timers.some(t => t.ms === 120)];
  // вернулся
  [e, p] = await запуск(ждёт, __yes()); __out.вернулся = [виды(e, p), e.__els.dName.textContent];
  [e, p] = await запуск(ждёт, __no(403, 'geo_locked')); __out.замок = виды(e, p);
  [e, p] = await запуск(ждёт, __no(403, 'away', '')); __out.снова_новый = виды(e, p);
  [e, p] = await запуск({search: '?g=1', store: {}}, __yes()); __out.по_играть = виды(e, p);
  // связь: нет сети и сервер перезапускают — спросить ещё раз; отказ — не спрашивать
  for(const [имя, ответ] of [['нет_сети', __net], ['перезапуск', __no(502)], ['чужой_g1', __no(403, 'forbidden')]]){
    [e, p] = await запуск(ждёт, ответ); const ещё = e.__timers.filter(t => t.ms === 10000);
    const n = e.__calls.length; e.__server = __yes(); ещё.forEach(t => t.f()); await __tick();
    __out[имя] = [ещё.length, e.__calls.length > n, виды(e, p).игра];
  }
  // свернули и развернули — спросить; пока вопрос в пути — второго нет
  [e, p] = await запуск(ждёт, __no(403, 'gone')); let n = e.__calls.length; e.__server = () => new Promise(() => {});
  e.__on.visibilitychange[0](); e.__on.visibilitychange[0](); await __tick(); __out.развернули = e.__calls.length - n;
  [e, p] = await запуск(ждёт, __no(403, 'gone')); n = e.__calls.length; e.document.hidden = true; e.__on.visibilitychange[0](); await __tick(); __out.свёрнуто = e.__calls.length - n;
  // чужой и прочие отказы — как прежде
  [e, p] = await запуск({store: {}}, __no(403, 'forbidden')); __out.чужой = виды(e, p);
  [e, p] = await запуск({store: {}}, __no(403, 'geo_locked')); __out.закрыт = виды(e, p);
  // долгое нажатие на название: спрятанный водитель просит снять режим, игра остаётся; у бывшего — ничего
  __out.нажатие = [];
  for(const o of [{store: {ambar_panic: '1'}}, ждёт]){
    [e, p] = await запуск(o, o === ждёт ? __no(403, 'gone') : __yes(true));
    if(e.__play.canHold) e.__play.hold(); await __tick();
    __out.нажатие.push([виды(e, p).игра, e.__calls.includes('/api/driver/panic')]);
  }
  process.stdout.write(JSON.stringify(__out));
})();
'''
    o = node(js)
    вид = lambda **k: {"игра": False, "заголовок": "AMBAR · Водитель", "отказ": "", "память": [], "заново": 0,          # noqa: E731
                       "GONE": False, "LOCKED": False, "PANIC": False, "me": False, **k}
    игра = lambda **k: вид(**{"игра": True, "заголовок": "BLOCK DRIVE", "GONE": True, "LOCKED": True, **k})               # noqa: E731
    eq("З первый кадр — игра: по «Играть», с меткой, в скрытом режиме; иначе приложение",
       o["штора"], [True, True, True, True, False, False, False, False])
    eq("З работающий — обычное приложение", o["работает"], [вид(me=True), "Тест"])
    eq("З отвязан: игра, своё из памяти стёрто, чужое и рекорд целы, страница открыта заново, звонки закрыты",
       o["отвязан"], [игра(память=sorted(["ambar_gone", "bf_best", "чужое"]), заново=1), 0, 1])
    eq("З уехал: то же самое", (o["уехал"]["игра"], o["уехал"]["отказ"], o["уехал"]["память"]), (True, "", sorted(["ambar_gone", "bf_best", "чужое"])))
    eq("З новый до первого дня: «Вы не на работе», а не игра; в памяти всё на месте", o["новый"],
       [вид(отказ="Вы не на работе", память=sorted(["bf_best", "ambar_panic", "ambar_panic_press", "drv_test", "car_shot", "xp_draft", "ambar_map", "чужое"])),
        "Приложение откроется само, когда вы выйдете на работу."])
    eq("З о геопозиции телеграм молчит — бывшего всё равно узнали сразу", o["не_ждём"], True)
    eq("З отвязали с открытым приложением: игра по ближайшему опросу", (o["load"], o["shLoad"]), ([True, "1", True], [True, "1", True]))
    eq("З в скрытом режиме: партия идёт дальше, страницу не перезагружаем",
       o["скрытый"], [игра(память=["ambar_gone", "bf_best"], PANIC=True, me=True), False])
    eq("З бывший открыл снова: игра, один тихий вопрос серверу, без повторов",
       o["снова"], [игра(память=["ambar_gone", "bf_best"], LOCKED=False), 1, False])
    eq("З память телефона недоступна: игра, без перезагрузок по кругу", o["без_памяти"], [True, False])
    eq("З вернулся: приложение само, метки нет", o["вернулся"], [вид(память=["bf_best"], me=True), "Тест"])
    eq("З вернулся, но вход закрыт сторожем геопозиции: его экран, а не игра",
       (o["замок"]["игра"], o["замок"]["отказ"], o["замок"]["память"]), (False, "Вход закрыт", ["bf_best"]))
    eq("З бывшего взяли снова, первый день впереди: «Вы не на работе», а не игра", o["снова_новый"], вид(отказ="Вы не на работе", память=["bf_best"]))
    eq("З работающий нажал старую «Играть» — приложение", o["по_играть"], вид(me=True))
    eq("З нет сети — игра и вопрос через десять секунд, потом приложение", o["нет_сети"], [1, True, False])
    eq("З сервер перезапускают — так же", o["перезапуск"], [1, True, False])
    eq("З отказ — повторять незачем", o["чужой_g1"], [0, False, True])
    eq("З развернули — спросить один раз; свёрнуто — не спрашивать", (o["развернули"], o["свёрнуто"]), (1, 0))
    eq("З чужому — «Нет доступа», как прежде", o["чужой"], вид(отказ="Нет доступа"))
    eq("З геозамок — «Вход закрыт», как прежде", o["закрыт"], вид(отказ="Вход закрыт", LOCKED=True))
    eq("З долгое нажатие: спрятанный просит снять режим, игра на месте; у бывшего не делает ничего", o["нажатие"], [[True, True], [True, False]])
    eq("З слов «отмечены уехавшим» на странице нет", "отмечены уехавшим" in src, False)
    return п


def страница_стар(src):
    п = []
    eq = lambda *a: п.append(a)                                                                                           # noqa: E731
    js = СРЕДА + "function __page(env){ with(env){ return (function(){ let CREW = null, CREW_D = null;\n" + "\n".join(
        функция(src, f) for f in ("crewLinkIssue", "crewLinkUnlink", "_crewPop")) + r'''
  return {crewLinkIssue, crewLinkUnlink, _crewPop}; })(); } }
(async () => {
  const ход = async (ответ, fn, server) => {
    const спросили = [], ушло = [];
    const env = __env({add: {askChoice(...a){ спросили.push(a.slice(0, 4)); return Promise.resolve(ответ); }, _copy: x => x,
      ownerApi: {ownerFetch(path, o){ ушло.push([path, (o || {}).body]); return server ? server() : Promise.resolve({links: [], code: 'ABCDEFGH', link: 'x', until: ''}); }}}});
    env.window = {innerWidth: 440, innerHeight: 956};
    const p = __page(env); await fn(p); await __tick(); return {спросили, ушло, сказали: env.__toasts};
  };
  __out.отвязать = await ход('ok', p => p.crewLinkUnlink('Лев'));
  __out.отмена = await ход('no', p => p.crewLinkUnlink('Лев'));
  __out.мимо = await ход(null, p => p.crewLinkUnlink('Лев'));
  __out.сбой = await ход('ok', p => p.crewLinkUnlink('Лев'), __net);
  __out.сменить = await ход('ok', p => p.crewLinkIssue('Лев', true));
  __out.не_менять = await ход('no', p => p.crewLinkIssue('Лев', true));
  __out.первая = await ход('no', p => p.crewLinkIssue('Лев', false));
  // окно у строки: якорь где угодно — окно целиком на экране
  __out.окно = [[100, 140, 300], [900, 940, 300], [-400, -360, 215], [1500, 1540, 215], [40, 80, 573], [500, 540, 573]].map(([top, bottom, h]) => {
    const env = __env({}); env.window = {innerWidth: 440, innerHeight: 956};
    const pop = {style: {}, offsetWidth: 200, offsetHeight: h, addEventListener(){}};
    env.document.createElement = () => pop; env.document.body.append = () => {};
    env.document.querySelector = () => ({getBoundingClientRect: () => ({top, bottom, right: 400})});
    __page(env)._crewPop('x', ''); const m = /^max\(calc\(var\(--safe-top, 0px\) \+ 10px\), (-?[\d.]+)px\)$/.exec(pop.style.top);
    const y = m ? Math.max(10, +m[1]) : NaN; return y >= 10 && y + h <= 956; });
  process.stdout.write(JSON.stringify(__out));
})();
'''
    o = node(js)
    вопрос = ["Отвязать телефон?", "Лев · доступ закроется сразу, переписка с ботом сотрётся. Имя, смены и деньги останутся.", "Отвязать", "Отмена"]
    eq("И «Отвязать телефон» — вопрос посреди экрана, «Отвязать» отправляет, итог виден", o["отвязать"],
       {"спросили": [вопрос], "ушло": [["/api/owner/drivers/unlink", {"name": "Лев", "as": "Я"}]], "сказали": ["Телефон отвязан"]})
    eq("И «Отмена» и нажатие мимо ничего не отправляют", (o["отмена"]["ушло"], o["мимо"]["ушло"], o["отмена"]["сказали"]), ([], [], []))
    eq("И не вышло — так и сказано", o["сбой"]["сказали"], ["Не удалось отвязать"])
    eq("И «Сменить телефон»: вопрос, потом ссылка", ([в[0] for в in o["сменить"]["спросили"]], o["сменить"]["ушло"]),
       (["Сменить телефон?"], [["/api/owner/drivers/code", {"name": "Лев", "force": True, "as": "Я"}]]))
    eq("И «Отмена» — телефон прежний", o["не_менять"]["ушло"], [])
    eq("И первая ссылка — без вопроса", (o["первая"]["спросили"], len(o["первая"]["ушло"])), ([], 1))
    eq("И окно у строки целиком на экране, где бы ни стоял якорь", o["окно"], [True] * 6)
    eq("И строка меню зовёт отвязку этого человека", len(re.findall(r"onclick=\"crewLinkUnlink\('\$\{[^}]+\}'\)\"", src)), 1)
    return п


# ── запуск ────────────────────────────────────────────────────────────────────
V, T = "driver/index.html", "owner/index.html"
СТРАНИЦЫ = {V: страница_водителя, T: страница_стар}


async def часть_з():
    шапка("── З. Приложение водителя ──")
    for пункт in страница_водителя(open(os.path.join(ROOT, V), encoding="utf-8").read()):
        eq(*пункт)


async def часть_и():
    шапка("── И. STAR ──")
    for пункт in страница_стар(open(os.path.join(ROOT, T), encoding="utf-8").read()):
        eq(*пункт)

ЧАСТИ = (часть_а, часть_в, часть_г, часть_д, часть_е, часть_ж, часть_з, часть_и)


async def сценарии():
    owner_auth.install_validator(api_server.validate_owner_init_data)
    app = web.Application()
    for m in (owner_routes, driver_routes):
        m.setup(app)
    call_routes.setup(app, api_server)
    app.on_startup.clear()
    пойман = []
    Application.run_polling = lambda self, **k: пойман.append(self)
    driver_bot.main()
    ПРИЛОЖЕНИЕ[0] = пойман[0]

    async def _упало(update, ctx):
        FAIL.append(f"бот упал: {type(ctx.error).__name__}: {ctx.error}")
    ПРИЛОЖЕНИЕ[0].add_error_handler(_упало)
    async with TestClient(TestServer(app)) as c:
        КЛИЕНТ[0] = c
        await ПРИЛОЖЕНИЕ[0].initialize()
        for часть in ЧАСТИ:
            try:
                await часть()
            except Exception as e:                               # noqa: BLE001
                if not ТИХО[0]:
                    import traceback; traceback.print_exc()
                FAIL.append(f"упал: {часть.__name__}: {type(e).__name__}: {str(e)[:200]}")
        await ПРИЛОЖЕНИЕ[0].shutdown()
    eq("наружу не ушло ничего", НАРУЖУ, [])


# ── К. чуткость ───────────────────────────────────────────────────────────────
D, B, S, Q, R, O, W, C = ("drv_gone.py", "db.py", "config_staff.py", "driver_routes.py", "driver_bot.py", "owner_routes.py",
                          "owner_sweep.py", "call_routes.py")
# (имя, файл, что, на что)
ПОРЧИ = (
    ("после отвязки чистка не начинается", O, "    drv_gone.wake()\n    log.info(f\"[staff] телефон отвязан", "    log.info(f\"[staff] телефон отвязан"),
    ("ключ трекера не отзывается", O, "    await db.tracker_revoke(name)            # приложение-трекер", "    # приложение-трекер"),
    ("прежний телефон при смене не чистят", O, "    if row.get(\"telegram_id\"):\n        drv_gone.wake()", "    if False:\n        drv_gone.wake()"),
    ("отвязка не оставляет записи", B, "        await drv_gone_add(was[\"telegram_id\"], name, \"unlink\")", "        pass"),
    ("смена телефона не оставляет записи", B, "        await drv_gone_add(was[\"telegram_id\"], name, \"change\")", "        pass"),
    ("привязанный снова остаётся в бывших", B, "        await drv_gone_del(telegram_id)               # был бывшим", "        # был бывшим"),
    ("самый свежий номер в чате не помним", B, "    return top\n\n\nasync def drv_msgs_due", "    return 0\n\n\nasync def drv_msgs_due"),
    ("висевшее открытым больше суток у бывшего — обычный отказ", Q, "            left = await _late_left(request, init_data)\n", "            left = None\n"),
    ("висевшее открытым больше суток у уехавшего — обычный отказ", Q, "    return {\"error\": \"away\", \"since\": since} if since else None", "    return None"),
    ("висевшее открытым больше суток у работающего — игра", Q, "    return {\"error\": \"away\", \"since\": since} if since else None", "    return {\"error\": \"away\", \"since\": since}"),
    ("висевшее открытым больше суток у чужого — «бывший»", Q, "        return {\"error\": \"gone\"} if staff.is_gone(uid) else None", "        return {\"error\": \"gone\"}"),
    ("просроченная подпись пускает", Q, "        if abs(time.time() - int(pairs.get(\"auth_date\", 0))) > INIT_DATA_MAX_AGE:", "        if False:"),
    ("подпись не телеграма годится", Q, "        return pairs if hmac.compare_digest(calc, got) else None", "        return pairs"),
    ("висевшее открытым: реестр не перечитан", Q, "        uid = json.loads(pairs.get(\"user\", \"{}\")).get(\"id\")\n        await staff.sync()\n", "        uid = json.loads(pairs.get(\"user\", \"{}\")).get(\"id\")\n"),
    ("висевшее открытым: база молчит — сбой", Q, "        log.warning(f\"[driver] просроченный вход не разобран: {e}\")\n        return None", "        raise"),
    ("висевшее открытым: отъезд касается и тест-водителя", Q, "    since = \"\" if me.get(\"test\") else staff.away_since(me[\"name\"])", "    since = staff.away_since(me[\"name\"])"),
    ("бывшего сервер не отличает от чужого", Q, "        if not me and staff.is_gone(uid):", "        if False:"),
    ("перед отказом бывшему реестр не перечитан", Q, "            try:\n                await staff.sync(force=True)\n            except Exception as e:\n                log.warning(f\"[driver] реестр не перечитан: {e}\")\n            me = staff.driver_by_tg(uid)\n", ""),
    ("уехавшему бот пишет", S, "        _refilter()\n    _mute_away()", "        _refilter()"),
    ("новому до первого дня бот не пишет", S, "for n in DRIVER_IDS if away_since(n)]:\n        _AWAY_IDS[n] = DRIVER_IDS.pop(n)\n    for n in [n for n in _AWAY_IDS if not away_since(n)]:",
     "for n in DRIVER_IDS if n in AWAY]:\n        _AWAY_IDS[n] = DRIVER_IDS.pop(n)\n    for n in [n for n in _AWAY_IDS if n not in AWAY]:"),
    ("новый до первого дня — бывший", S, "    return bool(away_since(name)) if name else is_gone(tid)", "    return is_away(name) if name else is_gone(tid)"),
    ("перечитали реестр — уехавшему снова пишет", S, "    _AWAY_IDS.clear(); _mute_away()", "    _AWAY_IDS.clear()"),
    ("вернувшемуся бот не пишет", S, "        DRIVER_IDS.setdefault(n, _AWAY_IDS.pop(n))", "        _AWAY_IDS.pop(n)"),
    ("уехавший — не «ушёл»", S, "    return bool(away_since(name)) if name else is_gone(tid)", "    return is_gone(tid)"),
    ("запись об отъезде считается отвязкой", S, "                               if r.get(\"why\") != \"away\"}", "                               }"),
    ("отвязанного тест-водителя пускает .env", S, "    if is_gone(tid):\n        return None\n", ""),
    ("привязанного снова считаем бывшим", S, "    return tid in _ROSTER.get(\"gone\", ()) and tid not in DRIVER_BY_TG and tid not in _ROSTER[\"test\"]", "    return tid in _ROSTER.get(\"gone\", ())"),
    ("кнопку «Играть» сервер не ставит", D, "    await _menu(tid)\n    a = await _wipe", "    a = await _wipe"),
    ("«Играть» открывает приложение без g=1", D, " + \"g=1\"", " + \"g=0\""),
    ("чат не чистится", D, "    a = await _wipe(tid, name)", "    a = True"),
    ("чат геопозиции не чистится", D, "    b = await _geo(tid, name, why)", "    b = True"),
    ("проба не снимается", D, "    await db.geo_probe_clear(tid)\n", ""),
    ("трансляция не гасится", D, "        await db.driver_pos_stop(name)", "        pass"),
    ("у уехавшего сносим и старую трансляцию", D, "    if why == \"away\" and at and not young:\n        return True\n", ""),
    ("стираем только записанное", D, "    packs += [(range(max(lo, k - PACK + 1), k + 1), True) for k in range(hi, lo - 1, -PACK)]\n", ""),
    ("выше известного номера не смотрим", D, "AHEAD = 100 ", "AHEAD = 0 "),
    ("старое сообщение останавливает всю чистку", D, "        if how == \"shut\" or (how == \"old\" and подряд):", "        if how in (\"shut\", \"old\"):"),
    ("отказ на пачку — пачка брошена", D, "    if len(ids) == 1:\n        return \"old\" if", "    if len(ids) > 1:\n        return \"old\" if"),
    ("номеров не знаем — «готово»", D, "        return False                     # откуда идти", "        return True                     # откуда идти"),
    ("нет связи — «готово»", D, "        if how == \"net\":\n            return False\n", "        if how == \"net\":\n            return True\n"),
    ("бот геопозиции не ответил — «готово»", D, "    return not net\n", "    return True\n"),
    ("бот геопозиции не ответил — проба потеряна", D, "    if net and probe.get(\"mid\"):", "    if False:"),
    ("заблокировали бота — стучимся до конца", D, "    if _shut(res):\n        return \"shut\"\n", ""),
    ("после двух суток всё ещё пробуем", D, " or now - _utc(at) > CAN_DELETE:\n", ":\n"),
    ("почищенный чистится каждую минуту", D, "        if r.get(\"cleaned_at\") or not at", "        if not at"),
    ("список перед кругом не перечитан", D, "    await staff.sync()                   # кто уехал", "    # кто уехал"),
    ("отъезд не замечаем", D, "        elif tid in staff.DRIVER_BY_TG: ", "        elif False: "),
    ("второй отъезд не чистится", D, "                await db.drv_gone_del(tid)\n                rows.pop(tid)\n                await _menu(tid, left=False)", "                rows.pop(tid)\n                await _menu(tid, left=False)"),
    ("вернувшемуся кнопку не возвращаем", D, "                await _menu(tid, left=False)", "                pass"),
    ("привязали посреди чистки — сносим трансляцию", D, "    if not staff.has_left(tid):\n        return True                      # пока чистили", "    if False:\n        return True                      # пока чистили"),
    ("игру скрытого режима тоже стираем", D, "if cover.get(\"on\") and cover.get(\"cover_msg\") else set()", "if False else set()"),
    ("привязали посреди чистки — стираем дальше", D, "        if not staff.has_left(tid):\n            return True                  # привязали", "        if False:\n            return True                  # привязали"),
    ("две чистки рядом", D, "    if _RUN[\"busy\"]:\n        _RUN[\"again\"] = True\n        return 0\n", ""),
    ("просьба посреди чистки теряется", D, "        _RUN[\"again\"] = True\n        return 0", "        return 0"),
    ("чат оператора чистим ботом водителя", D, "    known = sorted(set(await db.drv_msgs_take(tid) if _ours(tid) else ()) - keep)", "    known = sorted(set(await db.drv_msgs_take(tid)) - keep)"),
    ("телеграм просит подождать — бросаем", D, "        if not wait:\n            return res", "        return res"),
    ("соединение звонков не закрываем", D, "        await call_routes.kick_driver(tid)", "        pass"),
    ("закрываем соединения всех водителей", C, "if p.kind == \"drv\" and p.account == int(account or 0)))", "if p.kind == \"drv\"))"),
    ("уехавшего пускаем на связь", C, "            if me and (me.get(\"test\") or not staff.is_away(me[\"name\"])):", "            if me:"),
    ("чистка раз в пять минут бывшего не знает", W, "    if staff.has_left(chat_id):\n        return os.getenv(\"DRIVER_BOT_TOKEN\", \"\")\n", ""),
    ("/start бывшему — про ссылку", R, "    if staff.has_left(uid):\n        await _play(update)\n        return\n", ""),
    ("новому до первого дня бот отвечает «откройте панель»", R, "    if staff.is_away(me[\"name\"]):\n", "    if False:\n"),
    ("старая ссылка бывшему — отказ словами", R, "    if status != \"ok\" and staff.has_left(u.id):\n        await _play(update)\n        return\n", ""),
    ("команды бывшему — как всем", R, "        if staff.has_left(update.effective_user.id):\n            await _play(update)\n            return\n", ""),
    ("после привязки кнопка прежняя", R, "        await _menu_for(update.get_bot(), u.id, False)\n", ""),
    ("свои сообщения не записываем", R, "    app.add_handler(MessageHandler(filters.UpdateType.MESSAGE & ~filters.LOCATION, keep_all), group=1)\n", ""),
    ("отказ чужому не записываем", R, "    if status != \"ok\":\n        await _remember(update.message)\n", ""),
    ("игру записываем на стирание", R, "        await update.message.reply_photo(drv_gone.GAME_IMG", "        await _remember(await update.message.reply_photo(drv_gone.GAME_IMG"),
    ("точку уехавшего берём", R, "    if not me or staff.has_left(update.effective_user.id):", "    if not me:"),
    ("бот снимает кнопку только у привязанных", R, "    for tid, name in staff.driver_accounts().items():", "    for tid, name in staff.DRIVER_BY_TG.items():"),
    ("первый кадр по «Играть» — приложение", V, "<script>try{ if(/[?&]g=1(&|$)/.test(location.search) || localStorage", "<script>try{ if(localStorage"),
    ("метка на первый кадр не влияет", V, "|| localStorage.getItem('ambar_gone') === '1'\n  || localStorage", "|| localStorage"),
    ("бывшему — «Нет доступа»", V, "  catch(e){ if(isGone(e)) goneSet(); else if(!PANIC) lockOut(e); return; }\n  document.getElementById('dAv')", "  catch(e){ if(!PANIC) lockOut(e); return; }\n  document.getElementById('dAv')"),
    ("уехавший — не бывший", V, "const isGone = e => errCode(e) === 'gone' || (errCode(e) === 'away' && !isEarly(e));", "const isGone = e => errCode(e) === 'gone';"),
    ("новому до первого дня — игра", V, "const isGone = e => errCode(e) === 'gone' || (errCode(e) === 'away' && !isEarly(e));", "const isGone = e => errCode(e) === 'gone' || errCode(e) === 'away';"),
    ("новому до первого дня — «Нет доступа»", V, " : isEarly(e) ? 'Вы не на работе' : 'Нет доступа';", " : 'Нет доступа';"),
    ("взяли снова, первый день впереди — игра", V, "const isLockOut = e => errCode(e) === 'geo_locked' || isEarly(e);", "const isLockOut = e => errCode(e) === 'geo_locked';"),
    ("сначала ждём телеграм", V, "  drvApi.drvFetch('/api/driver/ping').catch(e => { if(isGone(e)) goneSet(); });\n", ""),
    ("опрос заказов бывшего не узнаёт", V, "catch(err){ if(isGone(err)) goneSet(); else if(isLockOut(err)", "catch(err){ if(isLockOut(err)"),
    ("опрос смены бывшего не узнаёт", V, "    if(isGone(e)){ goneSet(); return; }\n", ""),
    ("в скрытом режиме отвязку не видно", V, "  }catch(e){ if(isGone(e)) goneSet(); }\n}", "  }catch(e){}\n}"),
    ("скрытый режим: партия обрывается", V, "  if(kept && !PANIC) setTimeout", "  if(kept) setTimeout"),
    ("без памяти — перезагрузки по кругу", V, "  if(kept && !PANIC) setTimeout", "  if(!PANIC) setTimeout"),
    ("страницу заново не открываем", V, "  if(kept && !PANIC) setTimeout(() => location.reload(), 120);\n", ""),
    ("черновики остаются в телефоне", V, "    ['ambar_panic', 'ambar_panic_press', 'drv_test', CAR_SHOT_KEY, XP_DRAFT_KEY, 'ambar_map'].forEach", "    ['ambar_panic', 'ambar_panic_press'].forEach"),
    ("номер нажатия остаётся в телефоне", V, "    ['ambar_panic', 'ambar_panic_press', 'drv_test',", "    ['ambar_panic', 'drv_test',"),
    ("память телефона стираем всю", V, "    localStorage.setItem('ambar_gone', '1');\n", "    Object.keys(__store).forEach(k => localStorage.removeItem(k)); localStorage.setItem('ambar_gone', '1');\n"),
    ("звонки не закрываем", V, "    try{ callHush(); }catch(e){}\n", ""),
    ("вернувшемуся — игра", V, "  try{ localStorage.removeItem('ambar_gone'); }catch(e){}\n", ""),
    ("геозамок вернувшегося — игра", V, "    if(!isLockOut(e)){\n", "    if(true){\n"),
    ("нет сети — больше не спрашиваем", V, "setTimeout(goneAgain, 10000)", "void 0"),
    ("перезапуск сервера — отказ навсегда", V, "if(!e.status || e.status >= 500) setTimeout", "if(!e.status) setTimeout"),
    ("развернули — не спрашиваем", V, "document.addEventListener('visibilitychange', goneAgain);", "document.addEventListener('visibilitychange', () => {});"),
    ("спрашиваем и свёрнутыми", V, "if(GONE && !_goneAsk && !document.hidden) boot();", "if(GONE && !_goneAsk) boot();"),
    ("вопросы наперегонки", V, "if(GONE && !_goneAsk && !document.hidden) boot();", "if(GONE && !document.hidden) boot();"),
    ("бывший просит снять режим", V, "canHold: PANIC && !GONE && ", "canHold: (PANIC || GONE) && "),
    ("бывшему игру не показали", V, "AmbarPlay.sync({active: PANIC || GONE,", "AmbarPlay.sync({active: PANIC,"),
    ("игра встаёт не первой", V, "<div id=\"ambarPlay\"></div>\n<script>try{ AmbarPlay.mount(", "<div></div><div id=\"ambarPlay\"></div>\n<script>try{ AmbarPlay.mount("),
    ("заголовок страницы прежний", V, "  document.title = on ? 'BLOCK DRIVE' : APP_TITLE;\n", ""),
    ("«Отмена» всё равно отвязывает", T, "    'Отвязать', 'Отмена', 'go', 'no');\n  if(a !== 'ok') return;", "    'Отвязать', 'Отмена', 'go', 'no');\n  if(a === null) return;"),
    ("итог отвязки не виден", T, "    _toast('Телефон отвязан');\n", ""),
    ("«Отмена» всё равно меняет телефон", T, "      'Выдать ссылку', 'Отмена', 'go', 'no');\n    if(a !== 'ok') return;", "      'Выдать ссылку', 'Отмена', 'go', 'no');\n    if(a === null) return;"),
    ("окно у строки — где якорь", T, "  pop.style.top = `max(calc(var(--safe-top, 0px) + 10px), ${y}px)`;", "  pop.style.top = `max(calc(var(--safe-top, 0px) + 10px), ${r.bottom + 8}px)`;"),
    ("окно у строки уезжает вниз", T, " : Math.min(r.top - hh - 8, низ);", " : r.top - hh - 8;"),
)
ДОЛЕЙ = 6


def _процесс(**env):
    try:
        r = subprocess.run([sys.executable, os.path.abspath(__file__)], capture_output=True, text=True, timeout=300, env={**os.environ, **env})
    except subprocess.TimeoutExpired:
        return {"пунктов": 0, "провалы": ["упал: не кончился за пять минут"]}
    try:
        return json.loads(r.stdout.splitlines()[-1])
    except (IndexError, ValueError):
        return {"пунктов": 0, "провалы": [f"упал: процесс кончился без ответа: {(r.stderr or r.stdout)[-300:]}"]}


def _зеркало(куда, файл, текст):
    """Дерево ссылок на настоящее, в котором один файл — испорченный."""
    папка, _, имя = файл.rpartition("/")
    for n in os.listdir(НАСТОЯЩИЙ):
        if n[0] != "." and n not in ("node_modules", "__pycache__", папка or имя):
            os.symlink(os.path.join(НАСТОЯЩИЙ, n), os.path.join(куда, n))
    if папка:
        os.mkdir(os.path.join(куда, папка))
        for n in os.listdir(os.path.join(НАСТОЯЩИЙ, папка)):
            if n != имя:
                os.symlink(os.path.join(НАСТОЯЩИЙ, папка, n), os.path.join(куда, папка, n))
    with open(os.path.join(куда, файл), "w", encoding="utf-8") as f:
        f.write(текст)


def _испорченный(папка, порча):
    имя, файл, было, стало = порча
    txt = open(os.path.join(НАСТОЯЩИЙ, файл), encoding="utf-8").read()
    if txt.count(было) != 1:
        return имя, None, f"образец встречается {txt.count(было)} раз"
    txt = txt.replace(было, стало)
    if имя.startswith("игру записываем"):
        txt = txt.replace("                                         parse_mode=\"Markdown\", reply_markup=kb)\n    else:", "                                         parse_mode=\"Markdown\", reply_markup=kb))\n    else:")
    if файл in СТРАНИЦЫ:
        try:
            return имя, {"провалы": [n for n, дали, ждём in СТРАНИЦЫ[файл](txt) if дали != ждём]}, ""
        except Exception as e:                                   # noqa: BLE001
            return имя, {"провалы": [f"упал: {type(e).__name__}: {str(e)[:200]}"]}, ""
    try:
        compile(txt, файл, "exec")
    except SyntaxError as e:
        return имя, None, f"испорченный код не разбирается: {e}"
    где = tempfile.mkdtemp(dir=папка)
    _зеркало(где, файл, txt)
    return имя, _процесс(GONE_QUIET="1", GONE_ROOT=где), ""


def порчи():
    шапка(f"── К. чуткость: {len(ПОРЧИ)} порч, по {ДОЛЕЙ} разом ──")
    with tempfile.TemporaryDirectory() as папка, ThreadPoolExecutor(ДОЛЕЙ) as ex:
        for имя, о, беда in ex.map(lambda p: _испорченный(папка, p), ПОРЧИ):
            if о is None:
                eq(f"К порча годится: {имя}", беда, "")
                continue
            пунктом = [f for f in о["провалы"] if not re.match("упал|бот упал", f)]
            eq(f"К поймана ({len(пунктом)}): {имя}", bool(пунктом) or о["провалы"][:2], True)
            eq(f"К сценарий при порче цел: {имя}", [f for f in о["провалы"] if re.match("упал|бот упал", f)][:1], [])


def main():
    ТИХО[0] = bool(os.environ.get("GONE_QUIET"))
    asyncio.run(сценарии())
    if ТИХО[0]:                                                  # прогон испорченной копии
        print(json.dumps({"пунктов": ПУНКТОВ[0], "провалы": FAIL}, ensure_ascii=False))
        return 1 if FAIL else 0
    if "--без-порч" not in sys.argv[1:] and not FAIL:
        порчи()
    print(f"\nИТОГ: {'все прошли' if not FAIL else f'провалено {len(FAIL)}: {FAIL[:12]}'} — пунктов {ПУНКТОВ[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
