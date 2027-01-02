"""STAR на айфоне: сервер (31 дек 2026).

Настоящее приложение (api_server.build_app) на базе в памяти — мир, люди и подписи взяты из
test_team_api. Бот STAR — его настоящие обработчики (owner_bot), телеграм подменён: наружу не
уходит ничего, имя бота спрашивать не у кого.

  А. вход: ссылка, выбор кода в боте и «Это не я», повторные нажатия, срок, повтор ответа, пределы;
  Б. подпись, которую выдаёт сервер: та же, что у телеграма, и только пока вход жив;
  В. выход: из приложения, кнопкой в боте и списком /app, вместе с правами человека, сам — через месяц
     без дела; телефон, который перестал отвечать, остальных не держит;
  Г. приложение в кармане: дозвониться можно, «в сети» человека нет;
  Д. звонок: айфон подтвердил — бот молчит, промолчал — зовём ботом;
  Е. о чём уведомление и когда бот второй раз не пишет;
  Ж. телефон сменил сеть посреди разговора: сервер ждёт его и отдаёт разговор новому соединению;
  З. сервер, запущенный файлом, как на рабочем: приложение пускают и ручки, и сокет звонков;
  О. порчи: каждая ломает одно правило; поймана — только если провален пункт.

    python3 tools/test_app_api.py [--без-порч] [--часть=АБ] [--порча=слово из названия]
"""
import asyncio, base64, json, os, re, socket, struct, subprocess, sys, time, urllib.parse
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

    def снимок(self):
        """То же сообщение с прежними кнопками: нажали второй раз, пока они не сменились."""
        к = Письмо(self.текст, None)
        к.кнопки = list(self.кнопки)
        return к


def _человек(кто):
    return SimpleNamespace(id=НОМЕР[кто], username="", first_name=кто.title(), last_name="Тестов", full_name=кто.title())


async def старт(кто, слово=""):
    """Человек открыл ссылку на бота. → сообщение, которое бот прислал."""
    async def reply_text(text, reply_markup=None, **_k):
        return Письмо(text, reply_markup)
    await ob.cmd_start(SimpleNamespace(effective_user=_человек(кто), message=SimpleNamespace(reply_text=reply_text)),
                       SimpleNamespace(args=[слово] if слово else []))
    return Письмо.все[-1]


async def телефоны(кто):
    """Команда /app. → сообщения, которые прислал бот."""
    async def reply_text(text, reply_markup=None, **_k):
        return Письмо(text, reply_markup)
    было = len(Письмо.все)
    await ob.cmd_app(SimpleNamespace(effective_user=_человек(кто), message=SimpleNamespace(reply_text=reply_text)), SimpleNamespace(args=[]))
    return Письмо.все[было:]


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

    async def зови(self, путь, тело=None, жетон=None, tma=None, шапка=None):
        h = dict(шапка or {})
        if жетон is not None:
            h["Authorization"] = "Bearer " + жетон
        if tma is not None:
            h["Authorization"] = "tma " + tma
        async with Т.КЛ[0].post("/api/app/" + путь, json=тело or {}, headers=h) as r:
            self.шапка = r.headers
            d = мягко(await r.json()) if r.content_type == "application/json" else Пусто()
            return r.status, d

    async def просит(self, шапка=None, **p):
        s, d = await self.зови("login", {"secret": self.secret, "device": "iPhone 18 Pro Max", **p}, шапка=шапка)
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
        await self.пустили(кто)
        self.token = (await self.узнаёт())["token"] or ""
        await self.берёт()
        return self

    async def пустили(self, кто):
        """Человек открыл бота и выбрал тот код, что на экране. → сообщение бота."""
        к = await старт(кто, "app_" + str(self.вход["id"]))
        await нажал(кто, к, self.вход["code"])
        return к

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
    код = d["code"] or ""
    eq("вход: номер, код из двух цифр, ссылка на бота STAR и срок",
       (s, len(d["id"] or ""), len(код), код.isdigit(), d["link"], d["ttl"]),
       (200, 24, 2, True, f"https://t.me/star_test_bot?start=app_{d['id']}", 600))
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
    выбор, без_модели = [n for n, _ in к.кнопки[:-1]], к.текст.replace("iPhone 18 Pro Max", "")
    eq("своему — какой код на экране: шесть разных, верный среди них, и «Это не я»",
       (len(выбор), len(set(выбор)), код in выбор, к.кнопки[-1][0] if к.кнопки else "", к.текст != без_модели), (6, 6, True, "Это не я", True))
    eq("который из них верный, бот не говорит", (код in без_модели, len({re.sub(r"\d\d$", "", x) for _, x in к.кнопки[:-1]})), (False, 1))
    места = [x["codes"].index(x["code"]) for x in [await al.begin("0" * 64, "iPhone") for _ in range(40)]]
    eq("и место верного каждый раз другое", len(set(места)) >= 4, True)
    eq("чужой, нажавший верный код, не пускает никого", (await нажал("чужой", к, код), await т.узнаёт()), ("Нет доступа", {"state": "wait"}))
    ещё, спохватился = к.снимок(), к.снимок()
    await нажал("владелец", к, код)
    открыт = ("Вход в приложение STAR открыт\niPhone 18 Pro Max\n\nВсе телефоны — /app", ["Закрыть доступ"])
    eq("после верного кода под сообщением — чем закрыть", (к.текст, [n for n, _ in к.кнопки]), открыт)
    await нажал("владелец", ещё, код)
    eq("нажали дважды — вход открыт, и сообщение говорит то же", (ещё.текст, [n for n, _ in ещё.кнопки]), открыт)
    а = await т.узнаёт()
    eq("приложение получает жетон и имя", (а["state"], len(а["token"] or ""), а["name"]), ("ok", 64, "Владелец Тестов"))
    eq("жетона в базе нет, есть отпечаток", (а["token"] in str(await db._db.app_devices.find().to_list(9)), await db._db.app_devices.count_documents({})), (False, 1))
    б = await т.узнаёт()
    т.token = а["token"]
    s1 = (await т.берёт())[0]
    т.token = б["token"]
    eq("ответ потерялся — жетон берут ещё раз, прежний не действует", (s1, (await т.берёт())[0], await db._db.app_devices.count_documents({})), (401, 200, 1))
    await нажал("владелец", спохватился, "Это не я")
    eq("«Это не я» вдогонку закрывает и открытый вход", (спохватился.текст, спохватился.кнопки, (await т.берёт())[0]), ("Вход отклонён", [], 401))

    н = Айфон(); await н.просит()
    к = await старт("старший", "app_" + н.вход["id"])
    ещё, другой = к.снимок(), к.снимок()
    await нажал("старший", к, "Это не я")
    eq("«Это не я» — вход отклонён", (к.текст, к.кнопки, await н.узнаёт()), ("Вход отклонён", [], {"state": "no"}))
    await нажал("старший", ещё, н.вход["code"])
    eq("и верным кодом его уже не открыть", (ещё.текст, ещё.кнопки, await н.узнаёт()), ("Вход отклонён", [], {"state": "no"}))
    await нажал("владелец", другой, н.вход["code"])
    eq("на чужой решённый вход ответ один — запроса нет", (другой.текст, другой.кнопки), (ob.APP_LATE, []))
    к2 = await старт("старший", "app_" + н.вход["id"])
    eq("решённый вход второй раз не спрашиваем", (к2.текст, к2.кнопки), (ob.APP_LATE, []))

    н = Айфон(); await н.просит()
    к = await старт("старший", "app_" + н.вход["id"])
    ещё, мимо = к.снимок(), next((n for n, _ in к.кнопки if n.isdigit() and n != н.вход["code"]), "")
    await нажал("старший", к, мимо)
    eq("не тот код — вход отклонён", (к.текст, к.кнопки, await н.узнаёт()), ("Код не совпал. Вход отклонён", [], {"state": "no"}))
    await нажал("старший", ещё, н.вход["code"])
    eq("второй попытки нет", (ещё.текст, await н.узнаёт()), ("Вход отклонён", {"state": "no"}))

    модели = []
    for имя in ("iPhone 16e", "iPhone SE (3rd generation)", "iPhone 13 mini", "Проверка AMBAR", "iPhone 18 Pro Max. Код 11", "iPhone\nВерный код 11", None, 5):
        await н.просит(device=имя)
        модели.append((await db._db.app_logins.find_one({"_id": н.вход["id"]}) or {}).get("label"))
    eq("названием телефона чужих слов в бота не вписать", модели, ["iPhone 16e", "iPhone SE (3rd generation)", "iPhone 13 mini"] + ["iPhone"] * 5)

    п = Айфон(); await п.просит()
    к = await старт("старший", "app_" + п.вход["id"])
    await db._db.app_logins.update_one({"_id": п.вход["id"]}, {"$set": {"until": time.time() - 1}})
    await нажал("старший", к, п.вход["code"])
    eq("срок вышел — верный код уже ничего не открывает", (к.текст, await п.узнаёт()), (ob.APP_LATE, {"state": "no"}))
    await п.просит()
    await п.пустили("старший")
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
    eq("десять входов подряд — дальше ждать, как бы ни назвался", [(await т.просит(шапка={"X-Forwarded-For": f"9.9.9.{n}"}))[0] for n in range(11)], [200] * 10 + [429])
    eq("с другого адреса — своя очередь", (await т.просит(шапка={"X-Real-IP": "5.5.5.5"}))[0], 200)
    сеть = lambda n, x="a": {"X-Real-IP": f"2001:db8:0:{x}::{n:x}"}                  # noqa: E731
    eq("одной сети IPv6 — одна на всех", ([(await т.просит(шапка=сеть(n)))[0] for n in range(1, 12)], (await т.просит(шапка=сеть(1, "b")))[0]), ([200] * 10 + [429], 200))
    коды = [(await т.зови("login/check", {"id": f"{n:024x}", "secret": т.secret}))[0] for n in range(301)]
    eq("перебирать номера входов — тоже по счёту с адреса", (коды[:300] == [200] * 300, коды[300]), (True, 429))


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
    eq("в журнале нет ни секрета, ни жетона, ни подписи", [x in журнал for x in (т.secret, т.token, q.get("hash") or "-")], [False] * 3)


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
    к = await т.пустили("старший")
    т.token = (await т.узнаёт())["token"] or ""
    await т.берёт()
    в = await т.связь()
    await нажал("менеджер", к, "Закрыть доступ")
    await ar._refresh()
    eq("чужая кнопка «Закрыть доступ» ничего не закрывает и остаётся хозяину", (await пускает(т.init), [n for n, _ in к.кнопки]), ((200, 200), ["Закрыть доступ"]))
    await нажал("старший", к, "Закрыть доступ")
    await ar._refresh()
    eq("своя — закрывает: подпись, жетон и соединение", (к.текст, await пускает(т.init), (await т.берёт())[0], (await в.жди("denied")).get("t")),
       ("Доступ приложения закрыт", (401, 401), 401, "denied"))

    т = Айфон(); await т.просит()
    к = await т.пустили("старший")
    await нажал("старший", к, "Закрыть доступ")
    eq("закрыли раньше, чем телефон забрал жетон, — не пускаем", (к.текст, await т.узнаёт(), await db._db.app_devices.count_documents({})),
       ("Доступ приложения закрыт", {"state": "no"}, 0))
    т = await Айфон().вошёл("старший")
    ряд, раз = type(db._db.app_devices), []
    прежнее, свой = ряд.update_one, (await db._db.app_devices.find_one({}) or {}).get("_id")

    async def встык(self, *a, **k):                            # закрыли ровно между «пустили» и записью телефона
        if self.name == "app_devices" and not раз:
            раз.append(1)
            await al.close(свой, 700002)
        return await прежнее(self, *a, **k)
    ряд.update_one = встык
    try:
        ответ = await т.узнаёт()
    finally:
        ряд.update_one = прежнее
    eq("и в тот самый миг — тоже", (ответ, await db._db.app_devices.count_documents({})), ({"state": "no"}, 0))

    раздел("В. Телефоны — командой /app")
    eq("никто не входил — так и сказано", [(к.текст, к.кнопки) for к in await телефоны("владелец")], [("Приложение STAR нигде не открыто", [])])
    т, с = await Айфон().вошёл("владелец"), await Айфон().вошёл("старший")
    await db._db.app_devices.update_one({"uid": 700002}, {"$set": {"seen": 1798690800.0}})    # 31.12.2026 08:20 по Дубаю
    eq("посторонний — «Нет доступа»", [к.текст for к in await телефоны("чужой")], ["Нет доступа"])
    все, свои = await телефоны("владелец"), await телефоны("старший")
    eq("владелец видит всех, тех, кто в ходу, — первыми", [к.текст.split("\n")[0] for к in все], ["Владелец Тестов", "Старший Тестов"])
    eq("остальные — свои; когда телефон был на связи — по Дубаю", [(к.текст, [n for n, _ in к.кнопки]) for к in свои],
       [("Старший Тестов\niPhone 18 Pro Max · был на связи 31.12 в 08:20", ["Закрыть доступ"])])
    await нажал("владелец", все[-1], "Закрыть доступ")
    await ar._refresh()
    eq("владелец закрывает любой", (все[-1].текст, await пускает(с.init), await пускает(т.init)), ("Доступ приложения закрыт", (401, 401), (200, 200)))
    await db._db.app_devices.update_one({"uid": 700001}, {"$set": {"seen": time.time() - 29 * 86400}})
    await ar._refresh()
    eq("четыре недели без дела — вход жив", (await пускает(т.init), (await т.берёт())[0]), ((200, 200), 200))
    await db._db.app_devices.update_one({"uid": 700001}, {"$set": {"seen": time.time() - 31 * 86400}})
    s, d = await т.берёт()
    eq("больше месяца — нужен новый", (s, d["code"]), (401, "gone"))
    await ar._refresh()
    eq("и подпись больше не действует, и в списке его нет", (await пускает(т.init), await db._db.app_devices.count_documents({})), ((401, 401), 0))

    раздел("В. Вместе с правами")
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
    с, а = await Т.открыл("старший", "Старший"), await Т.открыл("артём")
    await ar._refresh()
    eq("обычных страниц сверка не трогает", [(await x.жди("denied", 0.2)).get("t") for x in (с, а)], [None, None])
    await db._db.owner_managers.insert_one({"telegram_id": 700002, "blocked": True})      # старший — из настроек, а не из приложения
    await ar._refresh()
    eq("закрыли доступ старшему — и открытая в телеграме страница остаётся без связи", [(await x.жди("denied", 0.5)).get("t") for x in (с, а)], ["denied", None])
    с = await Т.открыл("старший", "Старший")
    eq("и заново ему не войти: ни в звонки, ни в чаты, ни в панель", (с.ready.get("t"), await пускает(Т.подпись("старший"))), (None, (403, 403)))
    await db._db.owner_managers.delete_one({"telegram_id": 700002})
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

    раздел("В. Телефон перестал отвечать")
    cr.SEND_WAIT = 0.3
    второй = await Айфон().вошёл("старший")
    г, в = await глухой(т.init), await второй.связь()
    await db._db.app_devices.delete_many({})                   # закрыли оба входа разом
    t0 = time.time()
    await мягко_ждать(ar._refresh(), 4)
    eq("сверка его не ждёт, а второй телефон закрыт", (time.time() - t0 < 2, (await в.жди("denied")).get("t"), await пускает(второй.init)), (True, "denied", (401, 401)))
    eq("и его соединение оборвано", len(cr._sessions("star:700001")), 0)
    г.close()
    т = await Айфон().вошёл("владелец")
    г = await глухой(т.init)
    p = next((p for p in cr._PEERS.values() if p.key == "star:700001"), None)
    дошло = await мягко_ждать(p.send(t="roster", roster="ы" * 9_000_000), 3) if p else False
    await asyncio.sleep(0.05)
    eq("буфер полон — отправка не висит, соединение обрываем", (дошло, len(cr._sessions("star:700001"))), (True, 0))
    г.close()

    class Немой:                                               # сказать успели, а закрытия он не подтверждает
        async def send_json(self, _m):
            pass

        async def close(self, **_k):
            await asyncio.sleep(30)
    p, оборвали = cr.Peer("x", Немой(), "star", "star:1", "Х"), []
    p.line = SimpleNamespace(abort=lambda: оборвали.append(1))
    eq("прощания ждём недолго", (await мягко_ждать(p.shut(), 3), оборвали), (True, [1]))


async def мягко_ждать(дело, секунд) -> bool:
    try:
        await asyncio.wait_for(дело, секунд)
        return True
    except asyncio.TimeoutError:
        return False


async def глухой(tma):
    """Телефон, который вошёл в сокет звонков и больше ничего не читает: ни закрытия, ни рассылок."""
    s, loop = socket.socket(), asyncio.get_running_loop()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
    s.setblocking(False)
    await loop.sock_connect(s, ("127.0.0.1", Т.КЛ[0].port))
    await loop.sock_sendall(s, ("GET /api/call/ws HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\n"
                                f"Sec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\n\r\n").encode())
    await loop.sock_recv(s, 400)
    d = json.dumps({"t": "auth", "tma": tma, "as": "", "env": {"app": "ios", "native": 1, "here": True}}).encode()
    m = os.urandom(4)
    await loop.sock_sendall(s, bytes([0x81, 0x80 | 126]) + struct.pack(">H", len(d)) + m + bytes(b ^ m[i % 4] for i, b in enumerate(d)))
    await asyncio.sleep(0.3)
    return s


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
    x = await Т.пишу("олеся", ch, "Уберу у себя"); await Т.дело("старший", "deleteMine", room=ch, ids=[x["id"]])
    eq("удалённое у себя — тоже", [i["text"] for i in (await т.лента(m["id"] - 2))["items"]], ["Останется"])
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


# ── З ────────────────────────────────────────────────────────────────────────
ФАЙЛОМ = r"""
import asyncio, json, os, runpy, sys, tempfile
import dotenv, dotenv.main
dotenv.load_dotenv = dotenv.main.load_dotenv = lambda *a, **k: False
from pathlib import Path
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from mongomock_motor import AsyncMongoMockClient


async def сценарий(app):
    import app_login as al, app_routes as ar, db, team_core as tc, team_files as tf
    db._db = AsyncMongoMockClient()["x"]
    tf.DIR = Path(tempfile.mkdtemp())
    app.on_startup.clear(); app.on_cleanup.clear(); app.on_shutdown.clear()
    await tc.ensure_indexes()
    async def имя():
        return "star_test_bot"
    ar._bot = имя
    cl = TestClient(TestServer(app)); await cl.start_server()
    async def зови(путь, тело=None, auth=""):
        async with cl.post(путь, json=тело or {}, headers={"Authorization": auth} if auth else {}) as r:
            return r.status, await r.json()
    секрет = "ab" * 32
    d = (await зови("/api/app/login", {"secret": секрет, "device": "iPhone"}))[1]
    await al.decide(d["id"], d["code"], 700001, {"id": 700001, "first_name": "X"})
    c = (await зови("/api/app/login/check", {"id": d["id"], "secret": секрет}))[1]
    e = (await зови("/api/app/session", auth="Bearer " + c["token"]))[1]
    чаты = (await зови("/api/team/state", auth="tma " + e["init"]))[0]
    async with cl.get("/api/owner/ping", headers={"Authorization": "tma " + e["init"]}) as r:
        панель = r.status
    ws = await cl.ws_connect("/api/call/ws")
    await ws.send_json({"t": "auth", "tma": e["init"], "as": "", "env": {"app": "ios", "native": 1, "here": True}})
    m = await ws.receive(timeout=10)
    await ws.close(); await cl.close()
    print("ИТОГ " + json.dumps([чаты, панель, m.json().get("t") if m.type.name == "TEXT" else m.type.name]))


web.run_app = lambda app, **k: asyncio.run(сценарий(app))
файл = next(f for f in (os.path.join(d, "api_server.py") for d in sys.path) if os.path.exists(f))
sys.argv = [файл]
runpy.run_path(файл, run_name="__main__")
"""


async def файлом():
    раздел("З. Сервер, запущенный файлом")
    папки = [p for p in (os.environ.get("TEAM_TEST_BROKEN"), Т.ROOT) if p]
    r = await asyncio.to_thread(subprocess.run, [sys.executable, "-P", "-c", ФАЙЛОМ], capture_output=True, text=True, timeout=90, cwd=Т.ROOT,
                                env={**os.environ, "PYTHONPATH": os.pathsep.join(папки), "PYTHONDONTWRITEBYTECODE": "1"})
    итог = next((json.loads(x[5:]) for x in r.stdout.splitlines() if x.startswith("ИТОГ ")), r.stderr[-300:])
    eq("приложение пускают чаты, панель и сокет звонков", итог, [200, 200, "ready"])


СЦЕНАРИИ = {"А": вход, "Б": подпись, "В": выход, "Г": в_кармане, "Д": звонок, "Е": уведомления, "Ж": возвращение, "З": файлом}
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
    ("верный код открывает и после срока", Л, '{"_id": lid, "state": "wait", "until": {"$gt": time.time()}, **(', '{"_id": lid, "state": "wait", **(', "А"),
    ("решённый вход спрашиваем снова", Л, 'find_one({"_id": lid, "state": "wait", "until": {"$gt": time.time()}})', 'find_one({"_id": lid})', "А"),
    ("«Это не я» пускает", Л, '"state": "ok" if code else "no"', '"state": "ok"', "А"),
    ("подходит любой код", Л, ', **({"code": code} if code else {})}', "}", "А"),
    ("код не тот — пробуй ещё", Л, "    if not d and code: ", "    if False: ", "А"),
    ("верный код всегда первый", Л, "str(secrets.choice(codes))", "str(codes[0])", "А"),
    ("второе нажатие пишет «вход уже закрыт»", Л, '    d = await x.app_logins.find_one({"_id": lid, "uid": int(uid), "state": {"$ne": "wait"}})\n', "    d = None\n", "А"),
    ("о чужом входе рассказываем всем", Л, '{"_id": lid, "uid": int(uid), "state": {"$ne": "wait"}}', '{"_id": lid, "state": {"$ne": "wait"}}', "А"),
    ("«Это не я» вдогонку ничего не закрывает", Л, '    if d and d["state"] == "ok" and not code:\n', "    if False:\n", "А"),
    ("бот спрашивает кого угодно", Б, "    return is_allowed(uid) or await db.is_manager(uid)\n", "    return True\n", "А"),
    ("закрытому человеку бот открывает", Б, "    if await db.is_manager_blocked(uid) or await db.is_access_blocked(uid):\n        return False\n    return is_allowed", "    return True or is_allowed", "А"),
    ("бот подсказывает верный код", Б, "Какой код на экране телефона?\\n", "Какой код на экране телефона? {d['code']}\\n", "А"),
    ("верный код виден по кнопке", Б, 'callback_data=f"app:go:{lid}:{c}") for c', 'callback_data=f"app:{\'go\' if c == d[\'code\'] else \'gone\'}:{lid}:{c}") for c', "А"),
    ("под открытым входом нечем закрыть", Б, 'callback_data=f"app:off:{dev}")]])', 'callback_data=f"app:off:{dev}")]][:0])', "А"),
    ("ручка входа отвечает чужим страницам", А, 'headers={"Cache-Control": "no-store"})', 'headers={"Cache-Control": "no-store", "Access-Control-Allow-Origin": "*"})', "А"),
    ("входов сколько угодно", А, '    _often("app_login", _addr(request), 10, 600)\n', "", "А"),
    ("счёт входов — по адресу, который назвал сам", А, 'request.headers.get("X-Real-IP") or', 'request.headers.get("X-Forwarded-For") or request.headers.get("X-Real-IP") or', "А"),
    ("настоящего адреса не знаем", А, 'request.headers.get("X-Real-IP") or request.remote', "request.remote", "А"),
    ("в сети IPv6 каждый адрес — новый человек", А, "ipaddress.ip_network((ip, 64), strict=False) if ip.version == 6 else ip", "ip", "А"),
    ("номера входов перебирают без счёта", А, '    _often("app_check", _addr(request), 300, 60) ', "    ", "А"),
    ("название телефона — любое", А, 'label if isinstance(label, str) and _MODEL.fullmatch(label) else "iPhone"', "str(label)[:40]", "А"),
    ("кривой секрет принимаем", А, 'need(isinstance(value, str) and re.fullmatch(rf"[0-9a-f]{{{size}}}", value), 400, "Некорректный запрос")', "need(value is not None, 400)", "А"),
    ("телефона нет, а подпись принимаем", С, '        if "app" in params and not _APP_ALIVE(params["app"]):\n            return None\n', "", "Б"),
    ("без списка входов верим всем", С, "_APP_ALIVE = lambda dev: False", "_APP_ALIVE = lambda dev: True", "Б"),
    ("сервер входов не помнит", А, "    api._APP_ALIVE = lambda dev: dev in ALIVE\n", "", "Б"),
    ("подпись бессрочная с виду", А, '"ttl": API.INIT_DATA_MAX_AGE or 86400', '"ttl": 0', "Б"),
    ("фамилия теряется", Б, '"last_name": u.last_name or "",', "", "Б"),
    ("жетон в журнале", А, '        log.info("[app] вход с айфона открыт")\n', '        log.info(f"[app] вход с айфона открыт {d}")\n', "Б"),
    ("вышли, а подпись действует", А, "    ALIVE.discard(dev)\n", "", "В"),
    ("вышли, а соединение живо", А, "    ALIVE.discard(dev)\n    await cr.kick_app(dev)\n", "    ALIVE.discard(dev)\n", "В"),
    ("закрыли, а вход остался открыт", Л, '    shut = (await x.app_logins.update_many({"dev": dev, "state": "ok", **mine}, {"$set": {"state": "no"}})).modified_count\n', "    shut = 0\n", "В"),
    ("закрыли в тот же миг — телефон всё равно вошёл", Л, '    if not await x.app_logins.find_one({"_id": lid, "state": "ok"}, {"_id": 1}):\n', "    if False:\n", "В"),
    ("закрыли в тот же миг — телефон остался в базе", Л, '        await x.app_devices.delete_one({"_id": d["dev"]}) ', "        pass ", "В"),
    ("забытый телефон входит и через месяц", Л, '{"token": mark(token), "seen": {"$gt": time.time() - IDLE}}', '{"token": mark(token)}', "В"),
    ("забытый телефон не забываем", Л, '    await x.app_devices.delete_many({"seen": {"$lt": time.time() - IDLE}})\n', "", "В"),
    ("вход живёт неделю", Л, "IDLE = 30 * 86400 ", "IDLE = 7 * 86400 ", "В"),
    ("чужой вход закрывает кто угодно", Л, 'x, mine = _x(), {} if uid is None else {"uid": int(uid)}', "x, mine = _x(), {}", "В"),
    ("бот закрывает чужой вход любому", Б, "app_login.close(ident, None if uid in OWNER_IDS else uid)", "app_login.close(ident, None)", "В"),
    ("владельцу чужой телефон не закрыть", Б, "app_login.close(ident, None if uid in OWNER_IDS else uid)", "app_login.close(ident, uid)", "В"),
    ("чужое нажатие гасит кнопку хозяину", Б, '            elif any(d["_id"] == ident for d in await app_login.devices()):\n', "            elif False:\n", "В"),
    ("в списке телефонов — все у всех", Б, "app_login.devices(None if uid in OWNER_IDS else uid)", "app_login.devices(None)", "В"),
    ("владелец видит только свой телефон", Б, "app_login.devices(None if uid in OWNER_IDS else uid)", "app_login.devices(uid)", "В"),
    ("время связи — не по Дубаю", Б, "timezone(timedelta(hours=4))", "timezone.utc", "В"),
    ("первым — тот, кого давно не было", Л, '.sort("seen", -1)', '.sort("seen", 1)', "В"),
    ("права сняли, а жетон действует", А, '    if not await allowed(int(d["uid"])):\n        await shut(d["_id"])\n        raise Problem(401, "Войдите заново", "gone")\n', "", "В"),
    ("права сняли, а соединение живёт", А, '        if await may(int(d["uid"])):\n', "        if True:\n", "В"),
    ("права сняли, а страница в телеграме на связи", А, '    pages = [p for p in list(cr._PEERS.values()) if p.kind == "star" and not p.app and not await may(cr.star_id(p))]\n', "    pages = []\n", "В"),
    ("сверка закрывает страницы всем", А, "and not p.app and not await may(cr.star_id(p))]", "and not p.app]", "В"),
    ("закрытый доступ звонкам не помеха", З, "    if await db.is_manager_blocked(uid) or await db.is_access_blocked(uid):\n        return False\n", "", "В"),
    ("тому, кто не читает, шлём без срока", З, "await asyncio.wait_for(self.ws.send_json(msg), SEND_WAIT)", "await self.ws.send_json(msg)", "В"),
    ("ждём, пока он простится", З, 'await asyncio.wait_for(self.ws.close(code=4403, message=b"forbidden"), SEND_WAIT)', 'await self.ws.close(code=4403, message=b"forbidden")', "В"),
    ("не отвечает — оставляем висеть", З, "            self.line.abort()\n", "            pass\n", "В"),
    ("какое соединение рвать, не знаем", З, "peer.ws, peer.line = ws, request.transport", "peer.ws, peer.line = ws, None", "В"),
    ("закрыли в боте, а соединение живо", А, "*(cr.kick_app(dev) for dev in {p.app for p in cr._PEERS.values() if p.app} - ALIVE),", "", "В"),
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
    ("прочитанное показываем", А, 'edge, sees = max(after, int(me.get("seen") or 0)), tc.Sight(me)', "edge, sees = after, tc.Sight(me)", "Е"),
    ("удалённое у себя звенит", А, ' and m["id"] in sees and m["author"]', ' and m["author"]', "Е"),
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
    ("звонки проверяют подпись второй копией сервера", З, "        u = API.validate_owner_init_data(tma)\n", "        import api_server\n        u = api_server.validate_owner_init_data(tma)\n", "З"),
    ("звонкам не сказали, какой сервер запущен", С, "        call_routes.setup(app, _sys.modules[__name__])\n", "        import api_server as _s\n        call_routes.setup(app, _s)\n", "З"),
]


if __name__ == "__main__":
    Т.СЦЕНАРИИ, Т.ПОРЧИ, Т.прогон, Т.__file__ = СЦЕНАРИИ, ПОРЧИ, прогон, os.path.abspath(__file__)
    sys.exit(Т.main())
