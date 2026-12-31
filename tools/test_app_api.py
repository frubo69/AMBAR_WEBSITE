"""STAR на айфоне: сервер (31 дек 2026).

Настоящее приложение (api_server.build_app) на базе в памяти — мир, люди и подписи взяты из
test_team_api. Бот STAR — его настоящие обработчики (owner_bot), телеграм подменён: наружу не
уходит ничего, имя бота спрашивать не у кого.

  А. вход: код, ссылка, вопрос бота, «Войти» и «Это не я», срок, повтор ответа;
  Б. подпись, которую выдаёт сервер: та же, что у телеграма, и только пока вход жив;
  В. выход: из приложения, кнопкой в боте, вместе с правами человека;
  Г. приложение в кармане: дозвониться можно, «в сети» человека нет;
  Д. звонок: айфон подтвердил — бот молчит, промолчал — зовём ботом;
  Е. о чём уведомление и когда бот второй раз не пишет;
  Ж. телефон сменил сеть посреди разговора: сервер ждёт его и отдаёт разговор новому соединению;
  О. порчи: каждая ломает одно правило; поймана — только если провален пункт.

    python3 tools/test_app_api.py [--без-порч] [--часть=АБ] [--порча=слово из названия]
"""
import asyncio, os, sys, time, urllib.parse
from types import SimpleNamespace
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_team_api as Т                                           # noqa: E402 — глушит .env, выдумывает людей и токены
from test_team_api import eq, раздел, Пусто, мягко, ид              # noqa: E402
import app_login as al, app_routes as ar, owner_bot as ob           # noqa: E402
import api_server, call_routes as cr, db, team_core as tc, team_routes as tr      # noqa: E402

ДОВЕРИЕ = api_server._APP_ALIVE                                     # как сервер судит, пока приложение не подключено
ob.OWNER_IDS, ob.MANAGER_IDS = {700001}, {700002, 700003}
НОМЕР = {"владелец": 700001, "старший": 700002, "менеджер": 700003, "новый": 700004, "чужой": 700999}
ЗВОНКИ = []


async def _рингтон(token, chat, text, kb):
    ЗВОНКИ.append((token, chat, text.split("\n")[0]))
    return {"ok": True, "result": {"message_id": 7000 + len(ЗВОНКИ)}}


# ── бот ──────────────────────────────────────────────────────────────────────
class Письмо:
    """Сообщение бота: что в нём сейчас написано и какие под ним кнопки."""
    все: list = []

    def __init__(self, текст, кнопки):
        self.chat_id, self.message_id = 1, len(Письмо.все) + 1
        self.правь(текст, кнопки)
        Письмо.все.append(self)

    def правь(self, текст, кнопки):
        self.текст = текст
        self.кнопки = [(b.text, b.callback_data or "") for row in (кнопки.inline_keyboard if кнопки else []) for b in row]


def _человек(кто):
    return SimpleNamespace(id=НОМЕР[кто], username="", first_name=кто.title(), last_name="Тестов", full_name=кто.title())


async def старт(кто, слово=""):
    """Человек открыл ссылку на бота. → сообщение, которое бот прислал."""
    async def reply_text(text, reply_markup=None, **_k):
        return Письмо(text, reply_markup)
    await ob.cmd_start(SimpleNamespace(effective_user=_человек(кто), message=SimpleNamespace(reply_text=reply_text)),
                       SimpleNamespace(args=[слово] if слово else []))
    return Письмо.все[-1]


async def нажал(кто, письмо, кнопка):
    """→ всплывающий ответ бота; текст письма меняется на месте."""
    ответ = []

    async def answer(text="", show_alert=False):
        ответ.append(text)

    async def edit(text, reply_markup=None, **_k):
        письмо.правь(text, reply_markup)
    data = next((d for n, d in письмо.кнопки if n == кнопка), "")
    await ob.on_app(SimpleNamespace(effective_user=_человек(кто),
                                    callback_query=SimpleNamespace(data=data, answer=answer, edit_message_text=edit)), None)
    return "".join(ответ)


# ── приложение ───────────────────────────────────────────────────────────────
class Айфон:
    n = 0

    def __init__(self):
        Айфон.n += 1
        self.secret = f"{Айфон.n:064x}"
        self.token = self.init = ""

    async def зови(self, путь, тело=None, жетон=None, tma=None):
        h = {}
        if жетон is not None:
            h["Authorization"] = "Bearer " + жетон
        if tma is not None:
            h["Authorization"] = "tma " + tma
        async with Т.КЛ[0].post("/api/app/" + путь, json=тело or {}, headers=h) as r:
            self.шапка = r.headers
            d = мягко(await r.json()) if r.content_type == "application/json" else Пусто()
            return r.status, d

    async def просит(self, **p):
        s, d = await self.зови("login", {"secret": self.secret, "device": "iPhone 18 Pro Max", **p})
        self.вход = d
        return s, d

    async def узнаёт(self, **p):
        return (await self.зови("login/check", {"id": self.вход["id"], "secret": self.secret, **p}))[1]

    async def берёт(self):
        """Свежая подпись по жетону. → (код, ответ)"""
        s, d = await self.зови("session", жетон=self.token)
        self.init = d["init"] or ""
        return s, d

    async def вошёл(self, кто):
        """Весь вход одним шагом — тем же путём, что у человека."""
        await self.просит()
        await нажал(кто, await старт(кто, "app_" + str(self.вход["id"])), "Войти")
        self.token = (await self.узнаёт())["token"] or ""
        await self.берёт()
        return self

    async def лента(self, after):
        s, d = await self.зови("feed", {"after": after}, tma=self.init)
        return d if s == 200 else Пусто(отказ=s)

    async def связь(self, here=True, **env):
        ws = await Т.КЛ[0].ws_connect("/api/call/ws")
        await ws.send_json({"t": "auth", "tma": self.init, "as": "", "env": {"tg": "ios", "w": 440, "app": "ios", "native": 1, "here": here, **env}})
        s = Т.Сокет(ws)
        s.ready = await s.жди("ready")
        s.шли = ws.send_json
        return s


async def пускает(init, путь="team/state"):
    """Что отвечает сервер на эту подпись: чаты и обычная ручка STAR."""
    async with Т.КЛ[0].post("/api/" + путь, json={}, headers={"Authorization": "tma " + init}) as r:
        a = r.status
    async with Т.КЛ[0].get("/api/owner/ping", headers={"Authorization": "tma " + init}) as r:
        return a, r.status


# ── А ────────────────────────────────────────────────────────────────────────
async def вход():
    раздел("А. Вход")
    т = Айфон()
    s, d = await т.просит()
    eq("вход: номер, код в две пары цифр, ссылка на бота STAR и срок",
       (s, len(d["id"] or ""), len(d["code"] or ""), (d["code"] or "   ")[2], d["link"], d["ttl"]),
       (200, 24, 5, " ", f"https://t.me/star_test_bot?start=app_{d['id']}", 600))
    запись = await db._db.app_logins.find_one({"_id": d["id"]})
    eq("сам секрет в базе не лежит", т.secret in str(запись), False)
    eq("другим страницам браузера ручка не отвечает", "Access-Control-Allow-Origin" in т.шапка, False)
    eq("пока не ответили боту — ждём", await т.узнаёт(), {"state": "wait"})
    eq("чужой секрет — отказ", await т.узнаёт(secret="f" * 64), {"state": "no"})
    eq("кривой запрос — отказ, а не сбой",
       [(await Айфон().просит(secret=x))[0] for x in ("", "1", "Z" * 64, 5, None)] + [(await т.зови("login/check", {"id": "нет", "secret": т.secret}))[0]], [400] * 6)
    к = await старт("чужой", "app_" + d["id"])
    eq("постороннему бот отвечает двумя словами", (к.текст, к.кнопки), ("Нет доступа", []))
    к = await старт("владелец", "app_" + d["id"])
    eq("своему — вопрос с тем же кодом и телефоном", (d["code"] in к.текст, "iPhone 18 Pro Max" in к.текст, [n for n, _ in к.кнопки]),
       (True, True, ["Войти", "Это не я"]))
    eq("чужой, нажавший «Войти», не пускает никого", (await нажал("чужой", к, "Войти"), await т.узнаёт()), ("Нет доступа", {"state": "wait"}))
    await нажал("владелец", к, "Войти")
    eq("после «Войти» под сообщением — чем закрыть", (к.текст, [n for n, _ in к.кнопки]),
       ("Вход в приложение STAR открыт\niPhone 18 Pro Max", ["Закрыть доступ"]))
    а = await т.узнаёт()
    eq("приложение получает жетон и имя", (а["state"], len(а["token"] or ""), а["name"]), ("ok", 64, "Владелец Тестов"))
    eq("жетона в базе нет, есть отпечаток", (а["token"] in str(await db._db.app_devices.find().to_list(9)), await db._db.app_devices.count_documents({})), (False, 1))
    б = await т.узнаёт()
    т.token = а["token"]
    s1 = (await т.берёт())[0]
    т.token = б["token"]
    eq("ответ потерялся — жетон берут ещё раз, прежний не действует", (s1, (await т.берёт())[0], await db._db.app_devices.count_documents({})), (401, 200, 1))

    н = Айфон(); await н.просит()
    к = await старт("старший", "app_" + н.вход["id"])
    await нажал("старший", к, "Это не я")
    eq("«Это не я» — вход отклонён", (к.текст, к.кнопки, await н.узнаёт()), ("Вход отклонён", [], {"state": "no"}))
    к2 = await старт("старший", "app_" + н.вход["id"])
    eq("решённый вход второй раз не спрашиваем", (к2.текст, к2.кнопки), (ob.APP_LATE, []))

    п = Айфон(); await п.просит()
    к = await старт("старший", "app_" + п.вход["id"])
    await db._db.app_logins.update_one({"_id": п.вход["id"]}, {"$set": {"until": time.time() - 1}})
    await нажал("старший", к, "Войти")
    eq("срок вышел — «Войти» уже ничего не открывает", (к.текст, await п.узнаёт()), (ob.APP_LATE, {"state": "no"}))
    await п.просит()
    await нажал("старший", await старт("старший", "app_" + п.вход["id"]), "Войти")
    await db._db.app_logins.update_one({"_id": п.вход["id"]}, {"$set": {"until": time.time() - 1}})
    eq("и открытый вход после срока жетона не даёт", await п.узнаёт(), {"state": "no"})

    м = await Айфон().вошёл("новый")
    eq("менеджер, заведённый в приложении, тоже входит", (await м.берёт())[0], 200)
    await db._db.owner_managers.update_one({"telegram_id": 700004}, {"$set": {"blocked": True}})
    к = await старт("новый", "app_" + т.вход["id"])
    eq("доступ закрыли — бот и вопроса не задаёт", (к.текст, к.кнопки), ("Нет доступа", []))
    к = await старт("владелец")
    eq("обычный старт бота — как был", (к.текст, len(к.кнопки)), ("Панель владельца AMBAR", 1))
    api_server._rate_limited = ОГРАНИЧИТЕЛЬ
    api_server._rl_hits.clear()
    т = Айфон()
    eq("десять входов подряд — дальше ждать", [(await т.просит())[0] for _ in range(11)], [200] * 10 + [429])


# ── Б ────────────────────────────────────────────────────────────────────────
async def подпись():
    раздел("Б. Подпись входа")
    т = await Айфон().вошёл("владелец")
    s, d = await т.берёт()
    q = dict(urllib.parse.parse_qsl(d["init"] or ""))
    eq("подпись — на сутки, с именем человека", (s, d["ttl"], d["name"], мягко(__import__("json").loads(q.get("user") or "{}"))["last_name"]),
       (200, 86400, "Владелец Тестов", "Тестов"))
    eq("с ней работают и чаты, и панель", await пускает(т.init), (200, 200))
    eq("и номера человек остаётся собой: в чатах он — владелец", (await т.зови("feed", {"after": None}, tma=т.init))[0], 200)
    eq("сокет звонков пускает", (await т.связь()).ready["kind"], "star")
    eq("подпись телеграма работает, как раньше", await пускает(Т.подпись("владелец")), (200, 200))
    чужая = ar.mint({"id": 700001, "first_name": "Владелец"}, "0" * 16)
    eq("настоящая подпись с телефона, которого нет, — отказ", await пускает(чужая), (401, 401))
    битая = т.init.replace(q.get("app") or "-", "0" * 16)
    eq("подменить телефон в подписи нельзя", await пускает(битая), (401, 401))
    eq("без жетона, с чужим и с подписью вместо жетона — отказ «gone»",
       [((r := await т.зови("session", **k))[0], r[1]["code"]) for k in ({}, {"жетон": ""}, {"жетон": "f" * 64}, {"жетон": "x"}, {"tma": т.init})], [(401, "gone")] * 5)
    eq("вход для приложения не подключился — таким подписям не верим", ДОВЕРИЕ(q.get("app")), False)
    ar.ALIVE.clear()
    eq("пока список входов не прочитан — отказ, а не доверие", await пускает(т.init), (401, 401))
    await ar._refresh()
    eq("прочитали — снова пускает", await пускает(т.init), (200, 200))
    журнал = "\n".join(Т.ЖУРНАЛ.строки)
    eq("в журнале нет ни секрета, ни жетона, ни подписи", [x in журнал for x in (т.secret, т.token, q.get("hash") or "-", т.вход["code"] or "-")], [False] * 4)


# ── В ────────────────────────────────────────────────────────────────────────
async def выход():
    раздел("В. Выход")
    т = await Айфон().вошёл("владелец")
    в = await т.связь()
    s = (await т.зови("logout", жетон=т.token))[0]
    eq("вышли в приложении — подпись не действует сразу", (s, await пускает(т.init)), (200, (401, 401)))
    eq("и соединение закрыто", (await в.жди("denied")).get("t"), "denied")
    eq("жетон мёртв", (await т.берёт())[0], 401)
    eq("и тем же входом новый не взять", await т.узнаёт(), {"state": "no"})

    т = Айфон(); await т.просит()
    к = await старт("старший", "app_" + т.вход["id"])
    await нажал("старший", к, "Войти")
    т.token = (await т.узнаёт())["token"] or ""
    await т.берёт()
    в = await т.связь()
    await нажал("владелец", к, "Закрыть доступ")
    await ar._refresh()
    eq("чужая кнопка «Закрыть доступ» ничего не закрывает", await пускает(т.init), (200, 200))
    к.правь(к.текст, None)
    к.кнопки = [("Закрыть доступ", "app:off:" + str((await db._db.app_devices.find_one({"uid": 700002}) or {}).get("_id")))]
    await нажал("старший", к, "Закрыть доступ")
    await ar._refresh()
    eq("своя — закрывает: подпись, жетон и соединение", (к.текст, await пускает(т.init), (await т.берёт())[0], (await в.жди("denied")).get("t")),
       ("Доступ приложения закрыт", (401, 401), 401, "denied"))

    т = await Айфон().вошёл("новый")
    в = await т.связь()
    await db._db.owner_managers.update_one({"telegram_id": 700004}, {"$set": {"blocked": True}})
    s, d = await т.берёт()
    eq("человека убрали из STAR — жетон не действует, вход стёрт", (s, d["code"], await db._db.app_devices.count_documents({"uid": 700004})), (401, "gone", 0))
    eq("и соединение закрыто сразу", (await в.жди("denied")).get("t"), "denied")
    await db._db.owner_managers.update_one({"telegram_id": 700004}, {"$set": {"blocked": False}})
    т = await Айфон().вошёл("новый")
    в = await т.связь()
    await db._db.owner_managers.update_one({"telegram_id": 700004}, {"$set": {"blocked": True}})
    await ar._refresh()
    eq("само приложение ни о чём не спросило — сервер закрывает сам", ((await в.жди("denied")).get("t"), len(ar.ALIVE)), ("denied", 0))
    т = await Айфон().вошёл("владелец")
    старое = al.devices

    async def медленно():
        rows = await старое()
        await б.вошёл("владелец")                             # вошли с другого телефона, пока сверяли список
        return rows
    б, al.devices = Айфон(), медленно
    try:
        await ar._refresh()
    finally:
        al.devices = старое
    eq("вошли, пока сервер сверял список, — вход не пропал", (await пускает(б.init), await пускает(т.init)), ((200, 200), (200, 200)))


# ── Г ────────────────────────────────────────────────────────────────────────
async def в_кармане():
    раздел("Г. Приложение в кармане")
    т = await Айфон().вошёл("старший")
    о = await Т.открыл("олеся", "Олеся")
    строка = lambda s: next((r for r in s["roster"] or [] if r["name"] == "Старший"), Пусто())
    os.environ["AMBAR_OWNER_BOT_TOKEN"] = ""                  # телеграмом дозвониться нельзя — остаётся само приложение
    в = await т.связь(here=False)
    await о.слей()
    а = await т.зови("feed", {"after": None}, tma=т.init)
    о2 = await Т.открыл("жанна", "Жанна")
    r = строка(о2.ready)
    eq("в фоне: не «в сети», но дозвониться можно", (r["online"], r["ring"], r["devs"]), (False, True, []))
    eq("и в чатах он не в сети", Т.чел(await Т.вид("олеся"), "старший")["online"], False)
    await о.слей()
    await в.шли({"t": "here", "on": True})
    r = строка(await о.жди("roster", где=lambda m: строка(m)["online"]))
    eq("открыл — все сразу видят «в сети»", (r["online"], r["devs"]), (True, ["телефон"]))
    eq("и в чатах", Т.чел(await Т.вид("олеся"), "старший")["online"], True)
    await о.слей()
    await в.шли({"t": "here", "on": False})
    r = строка(await о.жди("roster", где=lambda m: not строка(m)["online"]))
    eq("убрал в карман — снова нет, и видно, когда ушёл", (r["online"], abs((r["seen"] or 0) - time.time()) < 3, r["ring"]), (False, True, True))
    было = cr._LAST_SEEN.get("star:700002")
    cr._LAST_SEEN["star:700002"] = 1000.0
    await в.закрой()
    eq("соединение в фоне оборвалось — время ухода прежнее", cr._LAST_SEEN.get("star:700002"), 1000.0)
    r = строка((await Т.открыл("жанна", "Жанна")).ready)
    eq("и дозвониться больше некуда", (r["online"], r["ring"]), (False, False))
    await о.слей()
    await о.ws.send_json({"t": "here", "on": False})
    r = next((r for r in (await т.связь()).ready["roster"] or [] if r["name"] == "Олеся"), Пусто())
    eq("страница так о себе сказать не может", r["online"], True)
    eq("лента уведомлений не считается приходом", (а[0], было is not None), (200, True))


# ── Д ────────────────────────────────────────────────────────────────────────
async def звонок():
    раздел("Д. Звонок")
    cr.RANG_WAIT = 0.25
    т = await Айфон().вошёл("старший")
    в = await т.связь(here=False)
    о = await Т.открыл("олеся", "Олеся")
    await о.ws.send_json({"t": "call", "to": "star:700002"})
    з, к = await в.жди("ring"), await о.жди("calling")
    eq("айфону в фоне приходит звонок, с адресами связи", (з["frm"], з["call"] == к["call"], bool(з["ice"]), bool(к["ice"])), ("Олеся", True, True, True))
    await в.шли({"t": "ringing", "call": з["call"]})
    await asyncio.sleep(0.5)
    eq("подтвердил, что звонит, — бот молчит", ЗВОНКИ, [])
    await о.ws.send_json({"t": "bye", "call": з["call"]})
    eq("звонящий передумал — айфон узнаёт", (await в.жди("cancel"))["call"], з["call"])
    await о.слей(0.1)

    await о.ws.send_json({"t": "call", "to": "star:700002"})
    з = await в.жди("ring")
    await asyncio.sleep(0.15)
    eq("ждём подтверждения — бот ещё молчит", ЗВОНКИ, [])
    await asyncio.sleep(0.4)
    eq("не подтвердил — зовём ботом", ЗВОНКИ[:1], [(Т.Т_STAR, 700002, "Входящий звонок · Олеся")])
    в2 = await т.связь(here=True)
    з2 = await в2.жди("ring")
    eq("открыл приложение посреди звонка — звонок его ждёт", (з2["call"] == з["call"], bool(з2["ice"])), (True, True))
    await в2.шли({"t": "accept", "call": з["call"]})
    да, взял = await о.жди("accepted"), await в2.жди("joined")
    eq("ответил — соединили", (да["by"], взял["peer"], (await в.жди("cancel"))["call"]), ("Старший", "Олеся", з["call"]))
    eq("и обоим — свежие адреса связи", (bool(да["ice"]), bool(взял["ice"])), (True, True))
    await о.ws.send_json({"t": "bye", "call": з["call"]})
    await в2.жди("end"); await о.слей(0.1); await в2.закрой()
    await asyncio.sleep(0.05)
    ЗВОНКИ.clear()

    ж = await Т.открыл("старший")                             # та же панель открыта и в телеграме
    await о.ws.send_json({"t": "call", "to": "star:700002"})
    a, b = await в.жди("ring"), await ж.жди("ring")
    await asyncio.sleep(0.5)
    eq("открыт и телеграм — звонят оба, бот не нужен", (a["call"] == b["call"], bool(a["call"]), ЗВОНКИ), (True, True, []))
    await ж.ws.send_json({"t": "accept", "call": b["call"]})
    eq("взяли в телеграме — айфон замолчал", (await в.жди("cancel"))["call"], a["call"])
    await о.ws.send_json({"t": "bye", "call": b["call"]})
    await ж.закрой(); await о.слей(0.1)

    await о.ws.send_json({"t": "call", "to": "star:700002"})
    з = await в.жди("ring")
    л = await Т.открыл("олеся", "Олеся")
    await л.ws.send_json({"t": "ringing", "call": з["call"]})
    await asyncio.sleep(0.6)
    eq("подтвердить чужой звонок нельзя", len(ЗВОНКИ) > 0, True)
    await о.ws.send_json({"t": "bye", "call": з["call"]})
    await asyncio.sleep(0.1)
    ЗВОНКИ.clear()
    await в.шли({"t": "call", "to": "op:Олеся"})
    eq("и сам он звонит, как со страницы", ((await о.жди("ring"))["frm"], bool((await в.жди("calling"))["ice"])), ("Старший", True))


# ── Е ────────────────────────────────────────────────────────────────────────
async def уведомления():
    раздел("Е. Уведомления")
    tr.SHOWN_AFTER = 0.15
    т = await Айфон().вошёл("старший")
    ch = await Т.чат("олеся", "direct", user=ид("старший"))
    старое = await Т.пишу("олеся", ch, "Было до приложения")
    н = await т.лента(None)
    eq("первый запуск: старое не показываем, место и число есть", (н["items"], н["unread"], н["cursor"], н["clear"]), ([], 1, старое["id"], []))
    m = await Т.пишу("олеся", ch, "Привет")
    н = await т.лента(н["cursor"])
    eq("новое — одной записью", н["items"], [{"id": m["id"], "room": ch, "title": "Олеся", "who": "Олеся", "text": "Привет", "at": m["ts"], "group": False}])
    eq("место сдвинулось, второй раз того же нет", (н["cursor"], (await т.лента(н["cursor"]))["items"]), (m["id"], []))
    await Т.дело("старший", "editContact", user=ид("олеся"), first="Оля", last="", note="")
    g = await Т.чат("олеся", "group", name="Смена", users=[ид("старший"), ид("жанна")])
    await Т.дело("старший", "accept", room=g)
    место = (await т.лента(None))["cursor"]
    await Т.пишу("жанна", g, "Всем"); await Т.пишу("олеся", ch, "Тебе")
    н = await т.лента(место)
    eq("в группе — её имя и кто написал; своё имя контакта — и тут", [(i["title"], i["who"], i["group"]) for i in н["items"]],
       [("Смена", "Жанна", True), ("Оля", "Оля", False)])
    место = н["cursor"]
    await Т.пишу("старший", ch, "Сам"); eq("о своём не говорим", (await т.лента(место))["items"], [])
    await Т.дело("старший", "muteRoom", room=g, active=True)
    x = await Т.пишу("жанна", g, "Тихо")
    н = await т.лента(место)
    eq("без звука — молчим, но место двигаем", (н["items"], н["cursor"]), ([], x["id"]))
    await Т.дело("старший", "muteRoom", room=g, active=False)
    m = await Т.пишу("олеся", ch, "Прочту на странице")
    await Т.дело("старший", "read", room=ch, id=m["id"])
    н = await т.лента(место)
    eq("прочитано на странице — не показываем, показанное снимаем", ([i["room"] for i in н["items"]], н["clear"]), ([g], [ch]))
    await Т.пишу("олеся", ch, "Останется")
    m = await Т.пишу("олеся", ch, "Ой"); await Т.дело("олеся", "delete", room=ch, id=m["id"])
    eq("удалённое не показываем", [i["text"] for i in (await т.лента(m["id"] - 2))["items"]], ["Останется"])
    a, _b = await Т.пишу("олеся", ch, "Раз"), await Т.пишу("олеся", ch, "Два")
    await Т.дело("старший", "read", room=ch, id=a["id"])
    eq("прочитано до половины — показываем остальное", [i["text"] for i in (await т.лента(m["id"] - 2))["items"]], ["Два"])
    место = (await т.лента(None))["cursor"]
    for имя, вид, байты in (("снимок.png", "image/png", Т._png()), ("накладная.pdf", "application/pdf", b"%PDF-1.4 x")):
        _s, f = await Т.файл("олеся", ch, name=имя, mime=вид, data=байты)
        await Т.пишу("олеся", ch, file=f["id"])
    _s, f = await Т.файл("олеся", ch, name="г.webm", mime="audio/webm", data=Т.звук(3), voice=True, duration=3)
    await Т.пишу("олеся", ch, file=f["id"])
    eq("вложение — словом, как в списке чатов", [i["text"] for i in (await т.лента(место))["items"]], ["Фото", "накладная.pdf", "Голосовое · 0:03"])
    place = (await т.лента(None))["cursor"]
    await Т.пишу("олеся", ch, "ы" * 900)
    eq("длинный текст — началом", len((await т.лента(place))["items"][0]["text"] or ""), ar.PREVIEW)
    eq("альбом — одним уведомлением", [(i["id"], i["text"]) for i in ar._albums([
        {"id": 1, "room": "a", "text": "Фото", "at": 1, "album": "x"}, {"id": 2, "room": "a", "text": "Фото", "at": 1, "album": "x"},
        {"id": 3, "room": "a", "text": "Привет", "at": 1}, {"id": 4, "room": "b", "text": "Фото", "at": 1, "album": "x"},
        {"id": 5, "room": "a", "text": "С полки", "at": 1, "album": "y"}, {"id": 6, "room": "a", "text": "Фото", "at": 1, "album": "y"}])],
       [(2, "2 фото"), (3, "Привет"), (4, "Фото"), (6, "С полки")])
    eq("кривое место — отказ", [(await т.зови("feed", {"after": x}, tma=т.init))[0] for x in (-1, "5", 1.5, True)], [400] * 4)
    eq("без подписи ленты нет", [(await т.зови("feed", {"after": None}, tma=x))[0] for x in ("", "чушь")], [401, 401])

    # бот второй раз не пишет
    в = await т.связь(here=False)
    await Т.тихо(0.3); Т.БОТ.clear()
    await tc.set_notice(ид("старший"), None)                   # бот писал, пока соединения не было; второй раз сам он не пишет
    m = await Т.пишу("олеся", ch, "На экран")
    p = await в.жди("team")
    eq("айфону в фоне приходит «есть новое»", (p["ring"], p["unread"] > 0), (True, True))
    await в.шли({"t": "noted", "at": (await т.лента(m["id"] - 1))["cursor"]})
    await Т.тихо(0.3)
    eq("айфон показал уведомление — бот молчит", Т.БОТ, [])
    await Т.пишу("олеся", ch, "Не дошло")
    await Т.тихо(0.5)
    eq("айфон промолчал — пишет бот", [(b["chat"], b["text"]) for b in Т.БОТ], [(700002, "Новое сообщение · Олеся")])
    eq("приложение в фоне сообщение бота не стирает", Т.СТЁРТО, [])
    await в.шли({"t": "here", "on": True})
    await asyncio.sleep(0.05); await Т.тихо()
    eq("открыли — стирает", len(Т.СТЁРТО), 1)
    await в.шли({"t": "here", "on": False}); await asyncio.sleep(0.05)
    await Т.тихо(); Т.БОТ.clear()
    m = await Т.пишу("олеся", ch, "Позже")
    await в.жди("team", где=lambda p: p["ring"])
    await asyncio.sleep(0.1)
    await в.шли({"t": "noted", "at": m["id"]})
    await Т.тихо(0.3)
    eq("показал чуть позже — бот подождал", Т.БОТ, [])
    с = await Т.открыл("жанна", "Жанна")
    await с.ws.send_json({"t": "noted", "at": 10 ** 9})
    await asyncio.sleep(0.05)
    eq("страница за айфон не распишется", "op:Жанна" in cr.NOTED, False)
    await в.закрой()
    await Т.пишу("олеся", ch, "Соединения нет")
    await Т.тихо(0.1)
    eq("соединения нет — бот пишет сразу, без лишнего ожидания", len(Т.БОТ), 1)


# ── Ж ────────────────────────────────────────────────────────────────────────
async def возвращение():
    раздел("Ж. Телефон сменил сеть посреди разговора")
    cr.BACK_WAIT = 0.6
    т = await Айфон().вошёл("старший")
    о, в = await Т.открыл("олеся", "Олеся"), await т.связь()

    async def говорят():
        await о.слей(0.05); await в.слей(0.05)
        await о.ws.send_json({"t": "call", "to": "star:700002"})
        c = (await в.жди("ring"))["call"]
        await в.шли({"t": "accept", "call": c})
        await о.жди("accepted"); await в.жди("joined")
        await о.слей(0.05); await в.слей(0.05)
        return c

    async def вернулся(кто, c, **env):
        s = await кто.связь(**env)
        await s.шли({"t": "back", "call": c})
        return s
    положил = lambda s, секунд: s.жди("end", секунд)

    c = await говорят()
    await в.закрой()
    eq("айфон потерял связь — трубку у собеседника не кладём", (await положил(о, 0.2)).get("t"), None)
    ж = await Т.открыл("жанна", "Жанна")
    await ж.ws.send_json({"t": "call", "to": "star:700002"})
    eq("пока его ждём, для остальных он занят", (await ж.жди("failed"))["why"], "busy_them")
    await о.ws.send_json({"t": "micstate", "on": False})
    в = await вернулся(т, c)
    eq("вернулся — разговор на новом соединении", ((await в.жди("back"))["call"], (await в.жди("camallow")).get("t")), (c, "camallow"))
    eq("и знает, что собеседник тем временем выключил микрофон", (await в.жди("micstate")).get("on"), False)
    await о.ws.send_json({"t": "ice", "data": {"candidate": "от страницы"}})
    await в.шли({"t": "sdp", "data": {"type": "offer", "sdp": "от айфона"}})
    eq("переговоры снова идут в обе стороны", ((await в.жди("ice"))["data"], (await о.жди("sdp"))["data"]),
       ({"candidate": "от страницы"}, {"type": "offer", "sdp": "от айфона"}))
    eq("срок ожидания снят", (await положил(о, 0.8)).get("t"), None)

    async def слова(s):
        """Что из переговоров пришло: предложения и ответы — текстом, кандидаты — своим."""
        await s.жди("", 0.15)
        d, s.почта[:] = [m["data"] for m in s.почта if m["t"] in ("sdp", "ice")], []
        return [x.get("sdp") or x.get("candidate") for x in d]
    sdp = lambda s, вид, текст: s.ws.send_json({"t": "sdp", "data": {"type": вид, "sdp": текст}})
    ice = lambda s, текст: s.ws.send_json({"t": "ice", "data": {"candidate": текст}})
    await sdp(о, "answer", "ответ 0"); await sdp(о, "offer", "старое"); await ice(о, "к старому")
    await sdp(о, "offer", "новое"); await ice(о, "к новому")   # соединение айфона мертво, но с виду ещё живо
    await в.слей(0.1)
    старое, в = в, await вернулся(т, c)
    eq("сервер ещё не знает, что прежнее умерло, — всё равно пускает", (await в.жди("back"))["call"], c)
    eq("и отдаёт предложение, на которое айфон не ответил, с его кандидатами", await слова(в), ["новое", "к новому"])
    await sdp(в, "answer", "ответ"); await ice(о, "поздний"); await о.слей(0.1)
    await старое.закрой()
    eq("прежнее закрылось позже — разговору это не мешает", (await положил(о, 0.8)).get("t"), None)
    await в.закрой()
    в = await вернулся(т, c); await в.жди("back")
    eq("отвеченного предложения второй раз нет", await слова(в), ["поздний"])
    await sdp(о, "answer", "на что-то давнее"); await ice(о, "к ответу"); await в.слей(0.1)
    await в.закрой()
    в = await вернулся(т, c); await в.жди("back")
    eq("и ответов собеседника — тоже", await слова(в), ["к ответу"])
    for n in range(80):
        await ice(о, str(n))
    await о.ws.send_json({"t": "ice", "data": {"candidate": "ы" * 70000}})
    await в.закрой()
    в = await вернулся(т, c); await в.жди("back")
    x = await слова(в)
    eq("храним в меру", (len(x), x[-1:]), (64, ["79"]))
    await в.шли({"t": "bye", "call": c})
    eq("положил трубку с нового — собеседник узнал", (await положил(о, 1))["why"], "hangup")

    c = await говорят()
    чужой, второй = await Айфон().вошёл("владелец"), await Айфон().вошёл("старший")
    ч, д = await вернулся(чужой, c), await вернулся(второй, c)
    eq("в чужой разговор не войти, в свой с другого телефона — тоже", [((await s.жди("end"))["why"], (await s.жди("back", 0.1)).get("t")) for s in (ч, д)],
       [("link", None)] * 2)
    await о.ws.send_json({"t": "ice", "data": {"candidate": "2"}})
    eq("и он от этого не прервался", (await в.жди("ice"))["data"], {"candidate": "2"})
    await д.закрой(); await ч.закрой()
    await в.закрой()
    eq("не вернулся — кладём сами", (await положил(о, 1.5))["why"], "link")
    в = await вернулся(т, c)
    eq("вернулся слишком поздно — разговора уже нет", ((await в.жди("end"))["why"], (await в.жди("back", 0.1)).get("t")), ("link", None))

    c = await говорят()
    await в.закрой()
    await т.зови("logout", жетон=т.token)
    eq("вход закрыли, пока ждали, — кладём сразу", (await положил(о, 0.3)).get("why"), "link")
    т = await Айфон().вошёл("старший"); в = await т.связь()
    await говорят()
    await о.закрой()
    eq("страница за собой ждать не просит", (await положил(в, 0.3)).get("why"), "link")


СЦЕНАРИИ = {"А": вход, "Б": подпись, "В": выход, "Г": в_кармане, "Д": звонок, "Е": уведомления, "Ж": возвращение}
ОГРАНИЧИТЕЛЬ = api_server._rate_limited


async def прогон(какие):
    async def _имя():
        return "star_test_bot"
    ar._bot, cr._tg_ring, cr.RING_STEP = _имя, _рингтон, 0.2
    for k in какие:
        закрыть = await Т.мир()
        os.environ["AMBAR_OWNER_BOT_TOKEN"] = Т.Т_STAR
        ar.ALIVE.clear(); cr.NOTED.clear(); cr._PENDING.clear(); cr._CALLS.clear(); ЗВОНКИ.clear(); Письмо.все.clear()
        try:
            await СЦЕНАРИИ[k]()
        finally:
            for call in list(cr._CALLS.values()):
                if call.ring_task:
                    call.ring_task.cancel()
            await закрыть()


# ── О. порчи ─────────────────────────────────────────────────────────────────
Л, А, С, З, Ч, Б = "app_login.py", "app_routes.py", "api_server.py", "call_routes.py", "team_routes.py", "owner_bot.py"
ПОРЧИ = [
    ("секрет лежит в базе как есть", Л, '"secret": mark(secret), "code"', '"secret": mark(secret), "raw": secret, "code"', "А"),
    ("жетон лежит в базе как есть", Л, '"$set": {"token": mark(token), "uid"', '"$set": {"token": mark(token), "raw": token, "uid"', "А"),
    ("секрет не сверяем", Л, ' or not hmac.compare_digest(d["secret"], mark(secret))', "", "А"),
    ("открытый вход живёт и после срока", Л, ' or d["until"] < time.time():', ":", "А"),
    ("«Войти» работает и после срока", Л, '{"_id": lid, "state": "wait", "until": {"$gt": time.time()}},\n        {"$set"', '{"_id": lid, "state": "wait"},\n        {"$set"', "А"),
    ("решённый вход спрашиваем снова", Л, 'find_one({"_id": lid, "state": "wait", "until": {"$gt": time.time()}})', 'find_one({"_id": lid})', "А"),
    ("«Это не я» пускает", Л, '"state": "ok" if ok else "no"', '"state": "ok"', "А"),
    ("бот спрашивает кого угодно", Б, "    return is_allowed(uid) or await db.is_manager(uid)\n", "    return True\n", "А"),
    ("закрытому человеку бот открывает", Б, "    if await db.is_manager_blocked(uid) or await db.is_access_blocked(uid):\n        return False\n    return is_allowed", "    return True or is_allowed", "А"),
    ("код в вопросе бота не тот", Б, "Код на экране: {d['code']}", "Код на экране: 00 00", "А"),
    ("под открытым входом нечем закрыть", Б, 'callback_data=f"app:off:{d[\'dev\']}")]])', 'callback_data=f"app:off:{d[\'dev\']}")]][:0])', "А"),
    ("ручка входа отвечает чужим страницам", А, 'headers={"Cache-Control": "no-store"})', 'headers={"Cache-Control": "no-store", "Access-Control-Allow-Origin": "*"})', "А"),
    ("входов сколько угодно", А, '    _often("app_login", API._client_ip(request), 10, 600)\n', "", "А"),
    ("кривой секрет принимаем", А, 'need(isinstance(value, str) and re.fullmatch(rf"[0-9a-f]{{{size}}}", value), 400, "Некорректный запрос")', "need(value is not None, 400)", "А"),
    ("телефона нет, а подпись принимаем", С, '        if "app" in params and not _APP_ALIVE(params["app"]):\n            return None\n', "", "Б"),
    ("без списка входов верим всем", С, "_APP_ALIVE = lambda dev: False", "_APP_ALIVE = lambda dev: True", "Б"),
    ("сервер входов не помнит", А, "    api._APP_ALIVE = lambda dev: dev in ALIVE\n", "", "Б"),
    ("подпись бессрочная с виду", А, '"ttl": API.INIT_DATA_MAX_AGE or 86400', '"ttl": 0', "Б"),
    ("фамилия теряется", Б, '"last_name": u.last_name or "",', "", "Б"),
    ("жетон в журнале", А, '        log.info("[app] вход с айфона открыт")\n', '        log.info(f"[app] вход с айфона открыт {d}")\n', "Б"),
    ("вышли, а подпись действует", А, "    ALIVE.discard(dev)\n", "", "В"),
    ("вышли, а соединение живо", А, "    ALIVE.discard(dev)\n    await cr.kick_app(dev)\n", "    ALIVE.discard(dev)\n", "В"),
    ("после выхода жетон берут снова", Л, '        await x.app_logins.update_many({"dev": dev}, {"$set": {"state": "no"}})\n', "        pass\n", "В"),
    ("чужой вход закрывает кто угодно", Л, '{"_id": dev, "uid": int(uid)}', '{"_id": dev}', "В"),
    ("права сняли, а жетон действует", А, '    if not await allowed(int(d["uid"])):\n        await shut(d["_id"])\n        raise Problem(401, "Войдите заново", "gone")\n', "", "В"),
    ("права сняли, а соединение живёт", А, "        if rights[uid]:\n", "        if True:\n", "В"),
    ("закрыли в боте, а соединение живо", А, "    for dev in {p.app for p in cr._PEERS.values() if p.app} - ALIVE:\n        await cr.kick_app(dev)\n", "", "В"),
    ("закрыли в боте, а подпись жива", А, "    ALIVE.difference_update(before - keep)\n", "", "В"),
    ("сверка списка выгоняет только что вошедшего", А, "    ALIVE.difference_update(before - keep)\n    ALIVE.update(keep - before)\n", "    ALIVE.clear()\n    ALIVE.update(keep)\n", "В"),
    ("метку телефона с сокета не читаем", З, '        peer.app = _app_of(hello.get("tma"))\n', "", "В"),
    ("в кармане — «в сети»", З, "        live = _present(key)\n", "        live = _sessions(key)\n", "Г"),
    ("в чатах в кармане — «в сети»", Ч, "tc.LIVE = lambda key: bool(cr._present(key))", "tc.LIVE = lambda key: bool(cr._sessions(key))", "Г"),
    ("в кармане дозвониться нельзя", З, '"ring": bool(_sessions(key)) or _ringable(key),', '"ring": _ringable(key),', "Г"),
    ("открыл из кармана — никто не узнал", З, "                _gone(peer)\n            await _broadcast_roster()\n", "                _gone(peer)\n", "Г"),
    ("обрыв в кармане — «только что ушёл»", З, "    if p.here:\n        _gone(p)\n", "    _gone(p)\n", "Г"),
    ("убрал в карман — времени ухода нет", З, "            else:\n                _gone(peer)\n", "", "Г"),
    ("страница прячется от всех", З, "        if peer.native and on != peer.here:", "        if on != peer.here:", "Г"),
    ("бот зовёт, хотя айфон звонит", З, "    if call.rang or not _ringable(call.callee_key):\n", "    if not _ringable(call.callee_key):\n", "Д"),
    ("айфон промолчал — и бот молчит", З, "    if call.rang or not _ringable(call.callee_key):\n", "    if True:\n", "Д"),
    ("проснувшийся айфон о звонке не узнаёт", З, "        _PENDING[to_key] = (cid, time.time() + RING_TTL)\n        call.ring_task = asyncio.create_task(_ring_native", "        call.ring_task = asyncio.create_task(_ring_native", "Д"),
    ("открыт телеграм, а бот всё равно зовёт", З, "    if all(p.native for p in targets):\n", "    if any(p.native for p in targets):\n        targets[0].native and None\n    if any(p.native for p in targets):\n", "Д"),
    ("звонок подтверждает кто угодно", З, "        if call and peer.native and call.callee_key in peer.keys:\n", "        if call:\n", "Д"),
    ("адреса связи к звонку не приложены", З, "                     order=order, video=call.video, ice=ice_servers())\n", "                     order=order, video=call.video)\n", "Д"),
    ("у звонящего пропуск к ретранслятору старый", З, 'by=p.dlabel, ice=ice_servers())', 'by=p.dlabel)', "Д"),
    ("у ответившего пропуск к ретранслятору старый", З, 'peer=call.caller.label, ice=ice_servers())', 'peer=call.caller.label)', "Д"),
    ("первый запуск вываливает старое", А, "        if after is None or me.get", "        after = after or 0\n        if me.get", "Е"),
    ("о своём — тоже уведомление", А, ' and m["author"] != who.id and not m["deleted"]]', ' and not m["deleted"]]', "Е"),
    ("об удалённом — тоже", А, ' and m["author"] != who.id and not m["deleted"]]', ' and m["author"] != who.id]', "Е"),
    ("чат без звука звенит", А, ' or me.get("muted") or me.get("archived")', ' or me.get("archived")', "Е"),
    ("прочитанное показываем", А, 'edge = max(after, int(me.get("seen") or 0), tc.floor(me))', "edge = max(after, tc.floor(me))", "Е"),
    ("прочитанное не снимаем", А, '            clear.append(r["_id"])\n', "", "Е"),
    ("место стоит, пока чат молчит", А, '        if t.msgs:\n            cursor = max(cursor, t.msgs[-1]["id"])\n', '        if t.msgs and not me.get("muted"):\n            cursor = max(cursor, t.msgs[-1]["id"])\n', "Е"),
    ("своё имя контакта в уведомлении не то", А, 'named = lambda uid: own.get(uid) or ', "named = lambda uid: ", "Е"),
    ("голосовое — именем файла", А, '    if f["voice"]:\n        return "Голосовое · " + _clock(round(f["duration"]))\n', "", "Е"),
    ("альбом — десятью уведомлениями", А, "        if not key[1]:\n", "        if True:\n", "Е"),
    ("подпись альбома теряется", А, '            a["text"] = say or (', '            a["text"] = (', "Е"),
    ("простыня в уведомлении", А, "_says(m)[:PREVIEW]", "_says(m)", "Е"),
    ("бот пишет и после айфона", Ч, "        if author and (await _shown(uid) or _busy(uid)):\n            return\n", "", "Е"),
    ("бот не ждёт айфон", Ч, "    for pause in (0, SHOWN_AFTER):\n", "    for pause in (0,):\n", "Е"),
    ("айфон промолчал — и бот молчит о сообщении", Ч, "        if cr.NOTED.get(key, 0) >= await _newest(uid):\n", "        if cr.NOTED.get(key, 0):\n", "Е"),
    ("айфон в кармане стирает сообщение бота", Ч, "    if not peer.here:                                        # айфон на связи, но в кармане: человек ничего не открыл\n        return\n", "", "Е"),
    ("открыли из кармана — сообщение бота висит", З, "            if on:\n                await _came(peer)\n            else:\n                _gone(peer)\n", "            if not on:\n                _gone(peer)\n", "Е"),
    ("за айфон расписывается страница", З, '        if peer.native and type(m.get("at")) is int:\n', '        if type(m.get("at")) is int:\n', "Е"),
    ("сменил сеть — трубку кладём", З, "            if call and peer.native and call.answered:\n", "            if False:\n", "Ж"),
    ("пропавшего ждём вечно", З, "    await asyncio.sleep(BACK_WAIT)\n", "    await asyncio.sleep(99)\n", "Ж"),
    ("вернулся, а срок идёт", З, "    if task:\n        task.cancel()\n    was.call", "    was.call", "Ж"),
    ("прежнее соединение кладёт трубку", З, "    was.call, p.call = None, call\n", "    p.call = call\n", "Ж"),
    ("в разговор возвращается кто угодно", З, "x.native and x.key == p.key and x.app == p.app", "x.native", "Ж"),
    ("в разговор возвращаются с другого телефона", З, "x.key == p.key and x.app == p.app", "x.key == p.key", "Ж"),
    ("ждём и страницу", З, "            if call and peer.native and call.answered:\n", "            if call and call.answered:\n", "Ж"),
    ("пока пропал — не занят", З, " or _is_lost(to_key)\n", "\n", "Ж"),
    ("вход закрыли, а пропавшего ждём", З, '        await _end(call, "link")                         # пропавший', '        pass                         # пропавший', "Ж"),
    ("про микрофон собеседника не напомнили", З, "        if caller != (p is call.caller):\n", "        if False:\n", "Ж"),
    ("разговора нет, а сервер молчит", З, '        await p.send(t="end", call=cid, why="link", say="")\n        return\n', "        return\n", "Ж"),
    ("предложение ушло в мёртвое соединение — и пропало", З, "            _keep(call, peer, t, data)\n", "", "Ж"),
    ("отвеченное предложение приходит снова", З, "            call.mail[mine] = []                             # ответил", "            pass                             # ответил", "Ж"),
    ("чужой ответ приходит снова", З, '        if kind != "offer":\n', '        if kind not in ("offer", "answer"):\n', "Ж"),
    ("с новым предложением приходит и старое", З, "        box = call.mail[not mine] = []\n", "        box = call.mail[not mine]\n", "Ж"),
    ("храним без меры", З, "    if len(box) > 64:\n        del box[1]\n", "", "Ж"),
    ("храним любую простыню", З, "    if len(str(data)) < 65536:\n", "    if True:\n", "Ж"),
    ("звонивший и ответивший перепутаны", З, "    if call.caller is was:\n        call.caller = p\n    else:\n        call.callee = p\n", "    call.caller = p\n", "Ж"),
]


if __name__ == "__main__":
    Т.СЦЕНАРИИ, Т.ПОРЧИ, Т.прогон, Т.__file__ = СЦЕНАРИИ, ПОРЧИ, прогон, os.path.abspath(__file__)
    sys.exit(Т.main())
