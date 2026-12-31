# -*- coding: utf-8 -*-
"""Водитель просит снять режим тетриса, а решают оператор и старший (31 дек 2026).

Владелец: «чтобы вывести из режима тетриса водителя мог только оператор или старший… а старшему+операторам в это время
приходил запрос, и они уже решали, снимать или нет». Удержание названия игры — просьба, а не выход.

Сервер и кнопки обоих ботов здесь настоящие, телеграм, база и часы — подставные, из test_hidden_ring.py. Код страниц —
целыми функциями, без браузера. Люди и районы выдуманы, наружу не уходит ничего.

  А. Просьба: отвечаем сразу, телеграма не ждём; приходит каждому, кто решает, по одной, с двумя кнопками. Спрятавшимся
     бот не пишет. Повтор того же нажатия и новое, пока прошлая ждёт, — не новость; после ответа новое — новая просьба.
  Б. Решение: кто нажал первым, тот и решил, где бы ни нажал — в боте, в панели, в STAR, на карточке водителя. Ответ
     встаёт во все сообщения вместо кнопок, и в те, что ещё ехали. Старая кнопка новый режим не снимает.
  В. Кто решает и где это видно: кнопки ботов, тест-режим, очередь, лента, локатор, чек-лист, ответ водителю.
  Г. Панель оператора: сигнал, полоса над очередью, окно «Оставить | Снять режим», опоздавшему — кто решил.
  Д. STAR: две кнопки на карточке чек-листа, нажатие на неё — карточка водителя в локаторе, «назад» — в чек-лист.
  Е. Чуткость: порчи всего перечисленного. Поймана — только провалом пункта, а не тем, что прогон упал.

Игра, удержание названия и точка у водителя — tools/test_hidden_mode.py.

    python3 tools/test_tetris_req.py [--без-порч]
"""
import asyncio, json, os, re, signal, subprocess, sys, tempfile, types
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_hidden_ring as Р                                        # noqa: E402
from test_hidden_ring import (КНОПКИ, КОРЕНЬ, ЛЕНТА, ЧАТЫ, Т_ВОД, Т_ОПЕР, Т_STAR, _без_входа, aiohttp, api_server, db,       # noqa: E402
                              driver_routes, operator_routes, owner_routes, staff, играть, секунда, штора)
from telegram.ext import CallbackQueryHandler                       # noqa: E402
import config_offices, operator_bot, owner_bot, tetris_req          # noqa: E402,E401

config_offices.OFFICE_CODES["d1"], config_offices.OFFICE_NAMES["d1"] = "B7", "Район"
# каждый, кто решает, известен из своего списка: оператор по доступу, оператор по району, старший, планшет, STAR
api_server.OPERATOR_IDS = [700504]
staff.OPERATOR_BY_ID.clear(); staff.OPERATOR_BY_ID.update({700501: "Олеся", 700502: "Жанна"})        # noqa: E702
staff.SENIOR_IDS = (700503,)
staff.DISPLAY_NAMES.clear(); staff.DISPLAY_NAMES.update({700001: "Владелец", 700002: "Старший"})     # noqa: E702
ЛЮДИ = {"Олеся": (Т_ОПЕР, 700501), "Жанна": (Т_ОПЕР, 700502), "старшая смены": (Т_ОПЕР, 700503), "по доступу": (Т_ОПЕР, 700504), "планшет": (Т_ОПЕР, 700601),
        "владелец": (Т_STAR, 700001), "старший": (Т_STAR, 700002)}
СТРАНИЦЫ = {"оператор": "operator/index.html", "star": "owner/index.html"}
ВРЕМЯ = re.compile(r"(?:\d+ [а-я]+, )?\d\d:\d\d")
ТЕКСТ = "🎮 <b>Просит снять режим тетриса</b>\nАртём · B7 Район\nВ режиме с ЧЧ:ММ"
ЖДЁТ = [(ТЕКСТ, ["Снять режим", "Оставить"])]
ВСЕ_СЛОВА = []                                                      # всё, что боты написали за прогон


class Хватит(Exception):
    """Порча поймана первым же проваленным пунктом: остальные гнать незачем."""


def eq(имя, дали, ждём):
    Р.eq(имя, дали, ждём)
    if Р.ТИХО and Р.FAIL:
        raise Хватит


def снял(кто):
    return [(f"{ТЕКСТ}\n\n🟢 <b>Режим снят</b> · {кто} · ЧЧ:ММ", [])]


def оставил(кто):
    return [(f"{ТЕКСТ}\n\n🎮 <b>Оставлен в режиме</b> · {кто} · ЧЧ:ММ", [])]


def у_всех(письма, кроме=()):
    return {кто: [] if кто in кроме else письма for кто in ЛЮДИ}


# ── люди и их нажатия ──────────────────────────────────────────────────
class Запрос(dict):
    def __init__(self, тело=None, query=None, **k):
        super().__init__(**k)
        self._тело, self.query, self.headers, self.method = тело or {}, query or {}, {}, "POST"

    async def json(self):
        return self._тело


async def ручка(f, *a, **k):
    try:
        r = await _без_входа(f)(Запрос(*a, **k))
    except Exception:                                               # noqa: BLE001
        return 500, {}
    return r.status, json.loads(r.text)


async def спрятан(press="н1"):
    await штора("водитель", True, press)
    await asyncio.sleep(1)


async def просьба(press="п1"):
    return json.loads((await штора("водитель", False, press)).text)


def видят():
    """Просьбы в чатах тех, кто решает: текст и подписи кнопок."""
    return {кто: [(ВРЕМЯ.sub("ЧЧ:ММ", т), [k for k, _ in КНОПКИ[n]]) for n, т in ЧАТЫ.get(чат, {}).items() if "Просит снять" in т]
            for кто, чат in ЛЮДИ.items()}


def под_сообщением(кто, подпись="Снять режим"):
    """Что пришлёт кнопка под просьбой в этом чате."""
    return next((d for n in ЧАТЫ.get(ЛЮДИ[кто], {}) for k, d in КНОПКИ[n] if k == подпись), "")


def обработчик(бот, data):
    """Кто в этом боте возьмёт нажатие: первый подходящий в том порядке, в каком их ставит сам бот."""
    взяли = []

    class Сборка:
        def __getattr__(self, _):
            return lambda *a, **k: self

        def add_handler(self, h, group=0):
            if isinstance(h, CallbackQueryHandler) and (h.pattern is None or h.pattern.match(data)):
                взяли.append(h.callback)
    прежняя, бот.Application = бот.Application, Сборка()
    try:
        бот.main()
    finally:
        бот.Application = прежняя
    return взяли[0]


async def кнопка(кто, data, uid=None):
    """Нажал кнопку под сообщением бота: что всплыло и чем стало само сообщение."""
    токен, чат = ЛЮДИ[кто]
    сказали, правка = [], []

    async def answer(text=None, show_alert=False):
        сказали.append((text, show_alert))

    async def edit_message_text(text, **_):
        правка.append(ВРЕМЯ.sub("ЧЧ:ММ", text).split("\n\n")[-1])

    async def edit_message_reply_markup(reply_markup=None):
        правка.append(reply_markup)
    q = types.SimpleNamespace(data=data, from_user=types.SimpleNamespace(id=uid or чат, full_name="Из телеграма", username=None), answer=answer,
                              edit_message_text=edit_message_text, edit_message_reply_markup=edit_message_reply_markup)
    бот = operator_bot if токен == Т_ОПЕР else owner_bot
    try:
        await обработчик(бот, data)(types.SimpleNamespace(callback_query=q, effective_user=q.from_user), None)
    except Exception as e:                                          # noqa: BLE001
        return f"упало: {e}"
    return сказали + правка


async def панель(ok, rid, кто="Жанна", **k):
    return await ручка(operator_routes.handle_tetris, {"as": кто, "id": rid, "ok": ok}, op_user={"id": 700502, "first_name": "Ж"}, **k)


async def стар(ok, rid):
    return await ручка(owner_routes.handle_tetris, {"id": rid, "ok": ok}, owner_id=700002, owner_user={"id": 700002, "first_name": "С"})


async def номер():
    return ((await tetris_req.open_list()) or [{"id": "нет"}])[0]["id"]


async def режим():
    """Спрятан ли, ждёт ли просьба — и то же словами ответа водителю."""
    d = await db.panic_get("Артём")
    код, p = await ручка(driver_routes.handle_ping, driver={**Р.КТО["водитель"][3], "id": 700801, "district_code": "B7", "district_name": "Район"})
    ok = (bool(d), tetris_req.waiting(d))
    return ok if (p.get("panic"), p.get("ask")) == ok else (ok, код, p.get("panic"), p.get("ask"))


def прикрытий():
    return len(ЧАТЫ.get((Т_ВОД, 700801), {}))


def владельцу():
    """Что о режиме водителя сказали владельцу, кроме самой просьбы."""
    return [ВРЕМЯ.sub("ЧЧ:ММ", x[4]).split("\n\n")[0] for x in ЛЕНТА if x[1] == "послал" and x[3] == 700001 and x[4].startswith("🟢")]


СНЯТ = ["🟢 *Режим тетриса снят*\nАртём · снял {} · ЧЧ:ММ"]


async def итог(пауза=30):
    await asyncio.sleep(пауза)
    ВСЕ_СЛОВА.extend(x[4] for x in ЛЕНТА if x[1] in ("послал", "поправил"))
    return видят(), await режим()


# ── А. просьба ─────────────────────────────────────────────────────────
async def просит():
    await спрятан()
    Р.СТОИТ["sendMessage"] = 4.0
    с = секунда()
    ответ = await просьба()
    сразу, ждут = секунда() - с, [{k: v for k, v in x.items() if k not in ("id", "at", "since")} for x in await tetris_req.open_list()]
    return ответ, сразу, ждут, await итог()


async def не_спрятан():
    ни_разу = await просьба()
    await спрятан()
    await operator_routes.drv_panic("Артём", False, "Олеся")
    return ни_разу, await просьба("п2"), await итог(), await номер()


async def повторы():
    await спрятан()
    db._db.panic = Р.Штора(db._db.panic)
    ответы = await asyncio.gather(*(просьба() for _ in range(3)))
    for пауза, press in ((10, "п1"), (60, "п2")):
        await asyncio.sleep(пауза)
        ответы.append(await просьба(press))
    return [x["ask"] for x in ответы], await итог(), len(await tetris_req.open_list())


async def после_ответа():
    await спрятан()
    await просьба()
    await панель(False, await номер())
    await asyncio.sleep(5)
    повтор = await просьба()
    было = await итог()
    return повтор["ask"], было, (await просьба("п2"))["ask"], await итог()


async def спрятаны():
    await спрятан()
    await штора("оператор", True)
    await штора("планшет", True)
    await штора("старший", True)
    await asyncio.sleep(5)
    await просьба()
    return await итог(), len(await tetris_req.open_list())


async def не_всем(падает):
    """Одному телеграм не ответил; потом решили."""
    await спрятан()
    настоящая = api_server.tg_send

    async def сбой(token, chat, *a, **k):
        if chat == 700502:
            if падает:
                raise RuntimeError("сети нет")
            return {"ok": False, "description": "бот заблокирован"}
        return await настоящая(token, chat, *a, **k)
    api_server.tg_send = сбой
    try:
        await просьба()
        до = await итог()
        await стар(True, await номер())
        return до, await итог()
    finally:
        api_server.tg_send = настоящая


async def вчера():
    """Спрятался ещё вчера: в сообщении — с датой."""
    await db.panic_set("Артём", True, "2026-12-29T17:23:00+00:00", {})
    await просьба()
    await asyncio.sleep(5)
    return [т.split("\n")[2] for т in ЧАТЫ.get(ЛЮДИ["Олеся"], {}).values() if "Просит" in т]


# ── Б. решение ─────────────────────────────────────────────────────────
async def кнопкой(кто, подпись, второй):
    """Решил кнопкой бота; потом другой нажал свою, ещё висящую у него на экране."""
    await спрятан()
    await просьба()
    await asyncio.sleep(5)
    своя, чужая = под_сообщением(кто, подпись), под_сообщением(второй)
    нажал = await кнопка(кто, своя)
    потом = await итог()
    return нажал, потом, прикрытий(), владельцу(), await кнопка(второй, чужая), await итог() == потом


async def разом(первый):
    """Оператор снимает, старший оставляет — в один миг."""
    await спрятан()
    await просьба()
    await asyncio.sleep(5)
    rid = await номер()
    db._db.panic = Р.Штора(db._db.panic)
    дела = [панель(True, rid), стар(False, rid)]
    а, б = await asyncio.gather(*(дела if первый == "оператор" else дела[::-1]))
    return (а, б) if первый == "оператор" else (б, а), await итог(), len(владельцу())


async def пока_рассылали(js):
    await спрятан()
    Р.СТОИТ["sendMessage"] = 4.0
    await просьба()
    await asyncio.sleep(1)
    rid = await номер()
    await js()
    return await итог(), len(await tetris_req.open_list()), await панель(True, rid)


async def с_карточки():
    await спрятан()
    await просьба()
    await asyncio.sleep(5)
    await operator_routes.drv_panic("Артём", True, "Жанна")          # уже спрятан: ничего не меняется
    ждёт = await итог(5), прикрытий()
    await operator_routes.drv_panic("Артём", False, "Олеся", "панели")
    return ждёт, await итог(), прикрытий(), владельцу()


async def оставили_потом_сняли():
    """Ответил один, снял потом другой: опоздавшему имя первого не называем."""
    await спрятан()
    await просьба()
    await asyncio.sleep(5)
    rid = await номер()
    await панель(False, rid, "Кто-то")                              # такого оператора нет: подпишет тот, кто вошёл
    await operator_routes.drv_panic("Артём", False, "Олеся")
    return (await итог())[0]["Олеся"], await панель(True, rid)


async def подпись(где):
    """Ввели и сняли с карточки водителя: рабочим именем и в окне просьбы, и в ответе."""
    async def карточка(on):
        if где == "STAR":
            return (await ручка(owner_routes.handle_where_panic, {"driver": "Артём", "on": on}, owner_id=700002, owner_user={"id": 700002, "first_name": "С"}))[0]
        return (await ручка(operator_routes.handle_drv_panic, {"as": "Олеся" if где == "планшет" else "", "driver": "Артём", "on": on},
                            op_user={"id": 700601 if где == "планшет" else 700502, "username": "podpis"}))[0]
    настоящие, staff.driver_names = staff.driver_names, lambda: ["Артём"]
    try:
        коды = [await карточка(True)]
        await asyncio.sleep(5)
        await просьба()
        await asyncio.sleep(5)
        кто = [x["by"] for x in await tetris_req.open_list()]
        коды.append(await карточка(False))
    finally:
        staff.driver_names = настоящие
    return коды, кто, [т.split("\n\n")[1:] for т, _ in (await итог())[0]["Олеся"]]


async def старая_кнопка():
    """Режим сняли, водитель спрятался снова — а в чате висит кнопка прошлой просьбы."""
    await спрятан()
    await просьба()
    await asyncio.sleep(5)
    старая, rid = под_сообщением("Жанна"), await номер()
    await панель(True, rid)
    await спрятан("н2")
    нажал = await кнопка("Жанна", старая)
    return нажал, await панель(True, rid), await режим()


async def база_молчит():
    await спрятан()
    await просьба()
    await asyncio.sleep(5)
    настоящая, rid = db.panic_decide, await номер()

    async def сбой(*_a, **_k):
        raise RuntimeError("база не ответила")
    db.panic_decide = сбой
    try:
        сбои = await кнопка("Жанна", под_сообщением("Жанна")), (await панель(True, rid))[0]
    finally:
        db.panic_decide = настоящая
    return сбои, await итог(), await кнопка("Жанна", под_сообщением("Жанна")), await режим()


async def сняли_пока_чистили():
    """Три рабочих сообщения стираются по секунде, а режим сняли на половине первой."""
    await Р._работа("водитель")
    дело = asyncio.ensure_future(штора("водитель", True, "н1"))
    await asyncio.sleep(0.5)
    await operator_routes.drv_panic("Артём", False, "Олеся")
    await дело
    await asyncio.sleep(20)
    return await режим(), [т for т in Р._чат("водитель") if not т.startswith("Работа")]


# ── В. кто решает и где видно ──────────────────────────────────────────
async def посторонние():
    await спрятан()
    await просьба()
    await asyncio.sleep(5)
    data = под_сообщением("Жанна")
    return [await кнопка("Жанна", data, 999), await кнопка("старший", data, 999)], await итог()


async def видно(кто="Артём", тест=False):
    """Где эту просьбу видит оператор и где — старший."""
    await спрятан()
    await просьба()
    await asyncio.sleep(1)
    await db._db.driver_pos.insert_many([{"_id": n, "at": "2026-12-31T17:20:00+00:00", "lat": 25.0, "lon": 55.0} for n in ("Лев", "Денис")])
    if not тест:                                                    # второй просит с точкой на карте, третий спрятан и молчит
        for n in ("Лев", "Денис"):
            await db.panic_set(n, True, "2026-12-31T17:00:00+00:00", {})
        await tetris_req.ask("Лев")
    k = {"op_user": {"id": 700502}, "op_test": тест}
    q = {"as": "Тест" if тест else "Жанна"}
    _, очередь = await ручка(operator_routes.handle_queue, None, q, **k)
    _, лента = await ручка(operator_routes.handle_feed, None, q, **k)
    _, чек = await ручка(owner_routes.handle_checklist, owner_id=700001, owner_user={"id": 700001})
    rid = await номер()
    живые = await operator_routes.drivers_live(["Артём", "Лев", "Денис", "Нет"], operator_routes._biz_date(operator_routes.datetime.now(operator_routes.DUBAI_TZ)))
    ждёт = (operator_routes.datetime.fromisoformat((await tetris_req.open_list())[0]["at"]) + operator_routes.timedelta(hours=4)).strftime("%H:%M")
    строки = [r for r in чек.get("rows", []) if r["id"] == "tetris" and r["driver"] == "Артём"]
    return {"очередь": [(x["driver"], x["code"], x["district_name"], x["id"] == rid) for x in очередь.get("tetris", []) if x["driver"] != "Лев"],
            "лента": [(x["type"], x["title"], x["sub"], x["key"] == rid, x["weight"]) for x in лента.get("need", []) if x["driver"] != "Лев"],
            "локатор": {x["driver"]: (x["panic"], x["ask"]) for x in живые["drivers"]},
            "чек-лист": [(r["t"], ВРЕМЯ.sub("ЧЧ:ММ", r["s"]), r["state"], r["go"], r["driver"], r["sid"] == rid, r["due"] == ждёт) for r in строки]}


async def тест_режим(тестовый):
    """Из тест-режима решают только за тест-водителя."""
    настоящие = staff.test_driver_names
    if тестовый:
        staff.test_driver_names = lambda: {"Артём"}
    try:
        await спрятан()
        await просьба()
        видно = [x["driver"] for x in await tetris_req.open_list(only_test=True)]
        return видно, (await панель(True, await номер(), op_test=True))[0], (await режим())[0]
    finally:
        staff.test_driver_names = настоящие


def сервер():
    aiohttp.ClientSession._request = Р._телеграм
    signal.alarm(100)
    # А
    eq("А просит: ответ сразу, хотя телеграм думает; пришло каждому по одной, с двумя кнопками", играть(просит),
       ({"ok": True, "ask": True}, 0.0, [{"driver": "Артём", "code": "B7", "district_name": "Район", "by": ""}], (у_всех(ЖДЁТ), (True, True))))
    eq("А не спрятан — просить не о чем", играть(не_спрятан), ({"ok": True, "ask": False}, {"ok": True, "ask": False}, (у_всех([]), (False, False)), "нет"))
    eq("А три запроса об одном нажатии разом, потом ещё, потом новое нажатие — просьба одна", играть(повторы), ([True] * 5, (у_всех(ЖДЁТ), (True, True)), 1))
    ответ = оставил("Жанна")
    eq("А ответили — повтор того же нажатия молчит, а новое — новая просьба", играть(после_ответа),
       (False, (у_всех(ответ), (True, False)), True, (у_всех(ответ + ЖДЁТ), (True, True))))
    eq("А спрятавшимся бот не пишет, просьба ждёт их в приложении", играть(спрятаны), ((у_всех(ЖДЁТ, ("Олеся", "планшет", "старший")), (True, True)), 1))
    for падает in (False, True):
        eq("А одному не дошло (" + ("нет сети" if падает else "телеграм отказал") + ") — остальным дошло, и ответ встал у всех", играть(lambda п=падает: не_всем(п)),
           ((у_всех(ЖДЁТ, ("Жанна",)), (True, True)), (у_всех(снял("Старший"), ("Жанна",)), (False, False))))
    eq("А спрятался не сегодня — с датой", играть(вчера), ["В режиме с 29 дек, 21:23"])
    # Б
    eq("Б «Снять» в боте операторов: приложение вернулось, чат чист, у всех ответ, второй опоздал", играть(lambda: кнопкой("Жанна", "Снять режим", "старший")),
       ([("Режим снят", False)], (у_всех(снял("Жанна")), (False, False)), 0, [СНЯТ[0].format("Жанна")], [("Уже решено", False), снял("Жанна")[0][0].split("\n\n")[1]], True))
    eq("Б «Снять» с планшета — от имени планшета", играть(lambda: кнопкой("планшет", "Снять режим", "Олеся"))[1][0]["Олеся"], снял("Планшет операторов"))
    eq("Б «Оставить» в боте STAR: игра и прикрытие на месте, владельцу лишнего не пишем", играть(lambda: кнопкой("старший", "Оставить", "Олеся")),
       ([("Оставлен в режиме", False)], (у_всех(оставил("Старший")), (True, False)), 1, [], [("Уже решено", False), оставил("Старший")[0][0].split("\n\n")[1]], True))
    решено = {"error": "decided"}
    eq("Б двое разом, оператор первый: снят, старшему — кто и что решил", играть(lambda: разом("оператор")),
       (((200, {"ok": True}), (409, {**решено, "by": "Жанна", "lifted": True})), (у_всех(снял("Жанна")), (False, False)), 1))
    eq("Б двое разом, старший первый: оставлен", играть(lambda: разом("старший")),
       (((409, {**решено, "by": "Старший", "lifted": False}), (200, {"ok": True})), (у_всех(оставил("Старший")), (True, False)), 0))

    async def решил():
        await панель(True, await номер())

    async def мимо_просьбы():
        await db.panic_set("Артём", False, "")
    eq("Б решили, пока сообщения ехали, — ответ встал и в них", играть(lambda: пока_рассылали(решил)),
       ((у_всех(снял("Жанна")), (False, False)), 0, (409, {**решено, "by": "Жанна", "lifted": True})))
    eq("Б режим кончился, пока сообщения ехали, — кнопок под ними нет", играть(lambda: пока_рассылали(мимо_просьбы)),
       ((у_всех([(ТЕКСТ, [])]), (False, False)), 0, (409, {**решено, "by": "", "lifted": True})))
    eq("Б «ввести» спрятанному просьбы не стирает и второго прикрытия не кладёт; сняли с карточки — это и есть ответ", играть(с_карточки),
       (((у_всех(ЖДЁТ), (True, True)), 1), (у_всех(снял("Олеся")), (False, False)), 0, [СНЯТ[0].format("Олеся")]))
    for где, имя in (("планшет", "Олеся"), ("телефон", "Жанна"), ("STAR", "Старший")):
        eq(f"Б ввели и сняли с карточки, {где}: рабочее имя, а не подпись аккаунта", играть(lambda г=где: подпись(г)), ([200, 200], [имя], [снял(имя)[0][0].split("\n\n")[1:]]))
    eq("Б оставил один, снял потом другой: чужим именем снятие не подписываем", играть(оставили_потом_сняли), (оставил("Жанна"), (409, {**решено, "by": "", "lifted": True})))
    eq("Б кнопка прошлой просьбы новый режим не снимает", играть(старая_кнопка), ([("Уже решено", False), None], (409, {**решено, "by": "", "lifted": True}), (True, False)))
    eq("Б база не ответила: сказали, просьба ждёт дальше, вторая попытка удалась", играть(база_молчит),
       (([("Не получилось. Решите в приложении", True)], 500), (у_всех(ЖДЁТ), (True, True)), [("Режим снят", False)], (False, False)))
    eq("Б режим сняли, пока чистился чат, — прикрытия в нём не остаётся", играть(сняли_пока_чистили), ((False, False), []))
    # В
    eq("В посторонний решить не может ни в одном боте", играть(посторонние), ([[("Нет доступа", True)]] * 2, (у_всех(ЖДЁТ), (True, True))))
    просит_ = "Артём просит снять режим тетриса"
    eq("В видно оператору чужого района, в ленте, в локаторе и в чек-листе", играть(видно),
       {"очередь": [("Артём", "B7", "Район", True)], "лента": [("tetris", просит_, "B7 Район", True, 0)], "локатор": {"Артём": (True, True), "Лев": (True, True), "Денис": (True, False), "Нет": (False, False)},
        "чек-лист": [("Снять режим тетриса", "Артём · B7 · просит с ЧЧ:ММ", "late", "tetris", "Артём", True, True)]})
    eq("В в тест-режиме настоящих просьб не видно", [играть(lambda: видно(тест=True))[k] for k in ("очередь", "лента")], [[], []])
    eq("В из тест-режима: за настоящего решить нельзя, за тест-водителя можно", [играть(lambda т=т: тест_режим(т)) for т in (False, True)], [([], 403, True), (["Артём"], 200, False)])
    eq("В режим водителя везде зовётся одинаково", [т for т in ВСЕ_СЛОВА if "крыт" in т and "режим" in т], [])
    signal.alarm(0)


# ── Г, Д. страницы ─────────────────────────────────────────────────────
def _функция(src, имя):
    m = re.search(r"^(?:async )?function " + re.escape(имя) + r"\(", src, re.M)
    s = src[m.start():]
    первая = s.split("\n", 1)[0]
    return (первая if первая.rstrip().endswith("}") else s[:s.index("\n}\n") + 2]) + "\n"


def _отрезок(src, начало, конец):
    i = src.index(начало)
    return src[i:src.index(конец, i)]


def _строка(src, образец):
    m = re.search(образец, src, re.M)
    return (m.group(0) if m else "") + "\n"


def куски(т):
    о, s = т["оператор"], т["star"]
    return {"оператор": _строка(о, r"^const _esc=.*$") + _отрезок(о, "const FD_ICO={", "async function loadFeed(") + _отрезок(о, "const TTR_ICO=", "// Вернуть отпущенного в смену")
            + "".join(_функция(о, n) for n in ("loadQueue", "_fdRow", "_hmDubai", "showOv", "hideOv", "whRow", "whPanic", "renderQueue")),
            "star": _функция(s, "escS") + _отрезок(s, "let _ttrBusy = false;", "// «Отложить до завтра» на карточке виз")
            + "".join(_функция(s, n) for n in ("chkRow", "chkRowAct", "chkGo", "whereOpen", "whereClose", "whereLoad", "whBack", "whPaint", "whPick", "whCard", "whRow"))
            + "const CK_GO = {\n" + _строка(s, r"^  tetris: .*$") + "};\n"}


СЦЕНЫ_JS = r"""
const vm = require('vm'), D = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {};
const тихо = async () => { for(let i = 0; i < 5; i++) await new Promise(р => setImmediate(р)); };
process.on('unhandledRejection', () => {});                         // страница упала молча — покажет пункт
const сцена = async (имя, дело) => { try{ out[имя] = await дело(); }catch(e){ out[имя] = 'упало: ' + (e && e.message || e); } };
for(const код of Object.values(D)) new vm.Script(код);              // не разбирается — это не поимка
const текст = html => String(html).replace(/<svg[\s\S]*?<\/svg>/g, '').replace(/<[^>]+>/g, '|').split('|').map(x => x.replace(/\s+/g, ' ').trim()).filter(Boolean);
const зовёт = html => [...String(html).matchAll(/onclick="([^"]*)"[^>]*>(?:<[^>]+>)*([^<]*)/g)].map(x => [x[2].trim(), x[1].replace(/&#39;/g, "'")]);
function мир(кто, ещё){
  const LOG = [], элы = {}, лог = (...x) => { LOG.push(x); };
  const эл = id => элы[id] || (элы[id] = (() => { const к = new Set(); return {id, к, innerHTML: '', textContent: '', style: {}, hidden: false, scrollTop: 0, offsetWidth: 1, classList: {add: x => к.add(x), remove: x => к.delete(x), contains: x => к.has(x), toggle(x, да){ да ? к.add(x) : к.delete(x); }}}; })());
  // сервер: чем ответит на решение — ошибкой, «уже решено», не сразу
  const с = {ошибка: null, ждать: null, очередь: {new: []}, где: {drivers: []}};
  const сеть = async (u, оп) => { if(оп && оп.method === 'POST'){ лог('шлёт', u, оп.body); if(с.ждать) await с.ждать; if(с.ошибка) throw с.ошибка; return {ok: true}; } return JSON.parse(JSON.stringify(u.endsWith('/queue') ? с.очередь : u.endsWith('/where') ? с.где : {})); };
  const ctx = Object.assign({console, JSON, Math, Promise, Object, Array, String, Number, Error, Set, Map, Date, isNaN, parseInt, setInterval: () => 1, clearInterval(){}, setTimeout: () => 1, requestAnimationFrame(){},
    document: {hidden: false, getElementById: эл, querySelector: () => null, querySelectorAll: () => []}, Telegram: {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}}, loadFail: () => 'СБОЙ',
    // панель оператора
    $: эл, PANIC: false, curOp: 'Олеся', BACK_DAY: '', Q: {}, ORDERS: [], CRQ: {}, _landed: true, showOrders: true, qLane: 'new', _seenNew: null, _attention: 0, _attNew: 0, _attReq: 0, opApi: {opFetch: сеть}, loadFeed: async () => { лог('лента'); },
    alarmHit(){ лог('звон'); }, alarmKeep(){ лог('ждёт'); }, alarmStop(){ лог('тихо'); }, toast: т => лог('строка', т), haptic(){}, _openReq: () => false, reconPills(){}, applyView(){}, crqClose(){}, crqBanner: () => '[закрыть смену]', fdClose(){}, _alarmPaint(){}, qFilter: 'all',
    whState: () => 'online', whDur: () => '', whOffWhy: () => '', IC_LIVE: '', IC_OFF: '', WH: {data: null, view: 'list'}, WH_PROF: '',
    // STAR
    _whFilter: 'people', _whLeft: () => '', _byDistCode: () => 0, pluralize: (n, a) => a, IC_DEVICES: '', HIDE: false, CKL: {rows: []}, CKL_RETURN: null, CK_ST: {soon: {c: ''}, late: {c: 'late'}}, ICO_CHEV: '', cklKey: r => r.id + ':' + r.sid, ownerApi: {ownerFetch: сеть}, _toast: т => лог('строка', т), accChecklist: () => лог('чек-лист заново'),
    whDragInit(){}, whSegInit(){}, whSnap: п => лог('шторка', п), whSegSync(){}, whStripPaint(){}, _whSwap(){}, whMapPaint(){}, whRouteScreen(){}, _setText: (id, t) => { эл(id).textContent = t; }, WH_MS: 10000}, ещё || {});
  ctx.window = ctx; vm.createContext(ctx); vm.runInContext(D[кто], ctx);
  const м = {ctx, с, эл, LOG, в: js => vm.runInContext(js, ctx), было: что => LOG.filter(x => x[0] === что).map(x => x.length > 2 ? x.slice(1) : x[1])};
  return м;
}
const решено = (by, lifted) => Object.assign(Error('409'), {status: 409, payload: {error: 'decided', by, lifted}});
const T = (id, driver = 'Артём') => ({id, driver, code: 'B7', district_name: 'Район', at: '2026-12-31T17:05:00+00:00', since: '2026-12-31T14:30:00+00:00', by: ''});
(async () => {
  // ── Г. панель ──
  const панель = async (...просьбы) => { const м = мир('оператор'); м.с.очередь = {new: [], tetris: просьбы}; await м.в('loadQueue()'); return м; };
  await сцена('полоса', async () => { const м = await панель(T('а1'), T('а2', "О'Нил <b>")); const h = м.в('ttrBanner()'); м.в('Q = {}'); return [текст(h), зовёт(h).map(x => x[1]), м.в('ttrBanner()')]; });
  await сцена('очередь рисует полосу первой', async () => { const м = мир('оператор', {Q: {tetris: [T('а1')]}}); м.в('renderQueue()'); const h = м.эл('ordersWrap').innerHTML, где = ['просит снять режим тетриса', '[закрыть смену]', 'class="q-tabs"'].map(x => h.indexOf(x)); return где[0] >= 0 && где[0] < где[1] && где[1] < где[2]; });
  await сцена('сигнал', async () => { const м = await панель(); м.с.очередь.tetris = [T('а1')]; await м.в('loadQueue()'); const звон = м.было('звон').length, ждёт = м.было('ждёт').length; await м.в('loadQueue()'); const раз = м.было('звон').length; м.с.очередь.tetris = [T('а2')]; await м.в('loadQueue()'); return [звон, ждёт, раз, м.было('звон').length]; });
  await сцена('окно', async () => { const м = await панель(T('а1'), Object.assign(T('а2'), {by: 'Жанна'})); м.в("ttrOpen('а1')"); const h = м.эл('ttrSheet').innerHTML, видно = м.эл('ttrOv').к.has('show'); м.в("ttrOpen('а2')"); return [видно, текст(h), зовёт(h), текст(м.эл('ttrSheet').innerHTML).slice(-3, -2)]; });
  await сцена('окно решённого', async () => { const м = await панель(T('а1')); м.в("ttrOpen('нет')"); return [м.эл('ttrOv').к.has('show'), м.было('строка')]; });
  for(const ok of [true, false]) await сцена('решил ' + ok, async () => { const м = await панель(T('а1')); м.в("ttrOpen('а1')"); м.с.очередь.tetris = []; await м.в(`ttrSend(${ok})`); return [м.было('шлёт'), м.было('строка'), м.эл('ttrOv').к.has('show'), м.в('Q.tetris.length'), м.было('лента').length]; });
  await сцена('нажал дважды', async () => { const м = await панель(T('а1')); м.в("ttrOpen('а1')"); let д; м.с.ждать = new Promise(р => { д = р; }); const п = [м.в('ttrSend(true)'), м.в('ttrSend(true)')]; д(); await Promise.all(п); return м.было('шлёт').length; });
  await сцена('нет сети', async () => { const м = await панель(T('а1')); м.в("ttrOpen('а1')"); м.с.ошибка = Error('сети нет'); await м.в('ttrSend(true)'); const сбой = [м.было('строка'), м.эл('ttrOv').к.has('show')]; м.с.ошибка = null; await м.в('ttrSend(true)'); return [сбой, м.было('шлёт').length, м.эл('ttrOv').к.has('show')]; });
  for(const [кто, снят] of [['Жанна', true], ['Старший', false], ['', true]]) await сцена('опоздал: ' + кто + снят, async () => { const м = await панель(T('а1')); м.в("ttrOpen('а1')"); м.с.ошибка = решено(кто, снят); м.с.очередь.tetris = []; await м.в('ttrSend(true)'); return [м.было('строка'), м.эл('ttrOv').к.has('show'), м.в('Q.tetris.length')]; });
  await сцена('решили без него', async () => { const м = await панель(T('а1')); м.в("ttrOpen('а1')"); await м.в('loadQueue()'); const ждёт = м.эл('ttrOv').к.has('show'); м.с.очередь.tetris = []; await м.в('loadQueue()'); await м.в('loadQueue()'); return [ждёт, м.эл('ttrOv').к.has('show'), м.было('строка')]; });
  await сцена('очередь пришла, пока решал', async () => { const м = await панель(T('а1')); м.в("ttrOpen('а1')"); let д; м.с.ждать = new Promise(р => { д = р; }); const п = м.в('ttrSend(true)'); м.с.очередь.tetris = []; await м.в('loadQueue()'); д(); await п; return м.было('строка'); });
  await сцена('лента', async () => { const м = мир('оператор'); const h = м.в("_fdRow({type: 'tetris', kind: 'tetris', key: 'а1', title: 'Артём просит', sub: 'B7', order_id: ''}, 'hot')"); return [зовёт(h).map(x => x[1]), h.includes(м.в('FD_ICO.tetris') || '—')]; });
  await сцена('локатор', async () => { const м = мир('оператор'); return [[true, true], [true, false], [false, false]].map(([panic, ask]) => (м.в('whRow')({driver: 'Артём', panic, ask, orders: 0, done: 0}).match(/<u>(.*?)<\/u>/) || [])[1] || ''); });
  for(const да of [true, false]) await сцена('карточка: ' + да, async () => { const м = мир('оператор', {askYesOp: async () => да, whereLoad: async () => { лог_('локатор'); }}), лог_ = x => м.LOG.push([x, 1]); await м.в("whPanic('Артём', false)"); return [м.было('шлёт'), м.было('локатор').length]; });
  // ── Д. STAR ──
  const строка = {id: 'tetris', sid: 'а1', go: 'tetris', t: 'Снять режим тетриса', s: 'Артём · B7', state: 'late', driver: 'Артём'};
  const стар = () => мир('star', {CKL: {rows: [{id: 'shift'}, строка]}});
  await сцена('STAR: карточка', async () => { const м = стар(), h = м.в('chkRowAct')(строка); return [зовёт(h).map(x => [x[0], x[1].replace('event.stopPropagation(); ', '')]), (h.match(/class="ck-act pair/g) || []).length, h.includes('stopPropagation'), м.в('chkRow')(строка, 1).includes(h)]; });
  for(const ok of [true, false]) await сцена('STAR: решил ' + ok, async () => { const м = стар(); await м.в(`chkTetris('а1', ${ok})`); return [м.было('шлёт'), м.было('строка'), м.было('чек-лист заново').length]; });
  await сцена('STAR: нажал дважды', async () => { const м = стар(); let д; м.с.ждать = new Promise(р => { д = р; }); const п = [м.в("chkTetris('а1', true)"), м.в("chkTetris('а1', false)")]; д(); await Promise.all(п); return м.было('шлёт').length; });
  await сцена('STAR: нет сети', async () => { const м = стар(); м.с.ошибка = Error('сети нет'); await м.в("chkTetris('а1', true)"); const сбой = [м.было('строка'), м.было('чек-лист заново').length]; м.с.ошибка = null; await м.в("chkTetris('а1', true)"); return [сбой, м.было('шлёт').length]; });
  for(const [кто, снят] of [['Жанна', true], ['', false]]) await сцена('STAR: опоздал ' + снят, async () => { const м = стар(); м.с.ошибка = решено(кто, снят); await м.в("chkTetris('а1', false)"); return [м.было('строка'), м.было('чек-лист заново').length]; });
  const где = [{driver: 'Артём', panic: true, ask: true, code: 'B7', name: 'Район', orders: 0, done: 0}, {driver: 'Денис', panic: true, ask: false, orders: 0, done: 0}, {driver: 'Лев', panic: false, ask: false, orders: 0, done: 0}];
  const локатор = async js => { const м = стар(); м.с.где = {drivers: где}; м.ctx.whList = 0; м.в(js); await тихо(); return м; }, открыт = м => м.эл('whOv').к.has('show');
  const карточка = м => { const h = м.эл('whList').innerHTML; return [м.в('WH.view'), м.эл('whTtl').textContent, (h.match(/wh-card-sos">(.*?)</) || [])[1] || '', (h.match(/wh-card-go[^>]*>(.*?)</) || [])[1] || '']; };
  await сцена('STAR: с карточки в локатор и назад', async () => { const м = await локатор("chkGo('tetris', 1)"); const на = [открыт(м), м.в('CKL_RETURN'), карточка(м), м.было('шторка')]; м.в('whBack()'); return [на, открыт(м)]; });
  await сцена('STAR: локатор из меню', async () => { const м = await локатор('whereOpen()'); const список = [м.в('WH.view'), м.было('шторка')]; м.в("whPick('Денис')"); await тихо(); const к = карточка(м); м.в('whBack()'); await тихо(); return [список, к, открыт(м), м.в('WH.view')]; });
  await сцена('STAR: на карте выбрал другого', async () => { const м = await локатор("chkGo('tetris', 1)"); м.в("whPick('Лев')"); await тихо(); const к = карточка(м); м.в('whBack()'); await тихо(); return [к, открыт(м), м.в('WH.view')]; });
  await сцена('STAR: водителя в локаторе нет', async () => { const м = await локатор("CKL.rows[1].driver = 'Кто-то'; chkGo('tetris', 1)"); return [открыт(м), м.в('WH.view')]; });
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def страницы(т, eq=eq):
    r = subprocess.run(["node", "-e", СЦЕНЫ_JS], input=json.dumps(куски(т)), capture_output=True, text=True, timeout=60)
    if r.returncode or not r.stdout.strip():
        raise RuntimeError("код не исполнился: " + r.stderr[-400:])
    o = json.loads(r.stdout.strip().splitlines()[-1])
    просит_ = "Артём просит снять режим тетриса"
    eq("Г полоса: кто, откуда и когда, своя у каждой просьбы; просьб нет — нет и полосы", o["полоса"],
       [[просит_, "B7 · запрос в 21:05", "Решить", "O&#39;Нил".replace("O", "О") + " &lt;b&gt; просит снять режим тетриса", "B7 · запрос в 21:05", "Решить"], ["ttrOpen('а1')", "ttrOpen('а2')"], ""])
    eq("Г полоса стоит над очередью, выше просьбы закрыть смену", o["очередь рисует полосу первой"], True)
    eq("Г новая просьба звенит один раз и ждёт, следующая — снова", o["сигнал"], [1, 1, 1, 2])
    eq("Г окно: кто, где, с какого времени, кто включил, две кнопки", o["окно"],
       [True, [просит_, "B7 Район", "В режиме с", "18:30", "Кто включил", "водитель", "Оставить", "Снять режим"], [["Оставить", "ttrSend(false)"], ["Снять режим", "ttrSend(true)"]], ["Жанна"]])
    eq("Г просьбу уже решили — окна нет, сказали", o["окно решённого"], [False, ["Запрос уже решён"]])
    for ok, слово in (("true", "режим снят"), ("false", "оставлен в режиме")):
        eq(f"Г решил ({слово}): ушло один раз, окно закрыто, очередь и лента свежие", o["решил " + ok],
           [[["/api/operator/tetris", {"as": "Олеся", "id": "а1", "ok": ok == "true"}]], ["Артём: " + слово], False, 0, 1])
        eq(f"Д решил ({слово}): ушло, сказали, чек-лист свежий", o["STAR: решил " + ok], [[["/api/owner/tetris", {"id": "а1", "ok": ok == "true"}]], ["Артём: " + слово], 1])
    eq("Г нажал дважды — ушло один раз", o["нажал дважды"], 1)
    eq("Г нет сети: окно на месте, вторая попытка уходит", o["нет сети"], [[["Не получилось — повторите"], True], 2, False])
    for чего, что in (("Жаннаtrue", "режим снят · Жанна"), ("Старшийfalse", "оставлен в режиме · Старший"), ("true", "режим снят")):
        eq(f"Г опоздал: «{что}», окно закрыто, очередь свежая", o["опоздал: " + чего], [["Уже решено: " + что], False, 0])
    eq("Г решил другой, пока окно открыто, — закрылось само, сказали один раз", o["решили без него"], [True, False, ["Запрос уже решён"]])
    eq("Г очередь пришла, пока решал сам, — лишнего не говорим", o["очередь пришла, пока решал"], ["Артём: режим снят"])
    eq("Г строка ленты открывает то же окно, со своим значком", o["лента"], [["fdClose();ttrOpen('а1')"], True])
    eq("Г локатор: просит, в режиме, работает", o["локатор"], ["просит снять режим", "режим тетриса", ""])
    eq("Г с карточки водителя: спросил и послал с именем того, кто за планшетом; передумал — ничего", [o["карточка: true"], o["карточка: false"]],
       [[[["/api/operator/driver-panic", {"as": "Олеся", "driver": "Артём", "on": False}]], 1], [[], 0]])
    eq("Д карточка чек-листа: две кнопки одного вида, нажатие на них карточку не открывает", o["STAR: карточка"],
       [[["Оставить", "chkTetris('а1', false)"], ["Снять режим", "chkTetris('а1', true)"]], 2, True, True])
    eq("Д нажал дважды — ушло один раз", o["STAR: нажал дважды"], 1)
    eq("Д нет сети: сказали, можно ещё раз", o["STAR: нет сети"], [[["Не получилось — повторите"], 0], 2])
    eq("Д опоздал: кто решил и что, чек-лист свежий", o["STAR: опоздал true"], [["Уже решено: режим снят · Жанна"], 1])
    eq("Д опоздал, имени нет: что решено", o["STAR: опоздал false"], [["Уже решено: оставлен в режиме"], 1])
    eq("Д карточка чек-листа ведёт к водителю в локатор, «назад» — сразу в чек-лист", o["STAR: с карточки в локатор и назад"],
       [[True, False, ["card", "Артём", "просит снять режим", "Снять режим тетриса"], ["card"]], False])
    eq("Д локатор из меню — как был: список, карточка, назад в список", o["STAR: локатор из меню"],
       [["list", ["half"]], ["card", "Денис", "режим тетриса", "Снять режим тетриса"], True, "list"])
    eq("Д выбрал на карте другого — «назад» ведёт в список", o["STAR: на карте выбрал другого"], [["card", "Лев", "", "Ввести в режим тетриса"], True, "list"])
    eq("Д водителя в локаторе нет — список, а не пустота", o["STAR: водителя в локаторе нет"], [True, "list"])


# ── Е. чуткость ────────────────────────────────────────────────────────
Т, Б, В, О, С, БО, БС = "tetris_req.py", "db.py", "driver_routes.py", "operator_routes.py", "owner_routes.py", "operator_bot.py", "owner_bot.py"
НАШЛИ = '    принято, doc = await tetris_req.decide(rid, bool(body.get("ok")), await _op_who(request, body))\n'
СТАР = '    принято, doc = await tetris_req.decide(str(body.get("id") or ""), bool(body.get("ok")), _star_who(request))\n'
ПОРЧИ = [
    # просьба
    ("водитель выходит сам", В, "await tetris_req.ask(me[\"name\"], press)}", "await db.panic_set(me[\"name\"], False, \"\", {}, press)}"),
    ("ответ ждёт телеграма", Т, "        op_route._bg(_tell(новый[\"id\"]))  ", "        await _tell(новый[\"id\"])  "),
    ("никому не разослали", Т, "        op_route._bg(_tell(новый[\"id\"]))  ", "        pass  "),
    ("просит и снятый", Б, "{\"_id\": driver, \"on\": True, \"ask.status\"", "{\"_id\": driver, \"ask.status\""),
    ("новое нажатие поверх ждущей просьбы", Б, "\"ask.status\": {\"$ne\": \"open\"},", ""),
    ("повтор после ответа — снова просьба", Б, "if ask.get(\"press\") else {})},\n        {\"$set\": {\"ask\": ask}}", "if False else {})},\n        {\"$set\": {\"ask\": ask}}"),
    ("номер нажатия не запомнили", Т, "**({\"press\": press} if press else {})", "**{}"),
    ("не всем: доступ к панели", Т, "[*OPERATOR_IDS, *staff", "[*staff"),
    ("не всем: операторы районов", Т, "*staff.OPERATOR_BY_ID, ", ""),
    ("не всем: старшие", Т, "*staff.SENIOR_IDS,", ""),
    ("не всем: планшет", Т, "*(d[\"telegram_id\"] for d in staff.DEVICES)] if x}", "] if x}"),
    ("не всем: STAR", Т, "for c in await db.get_all_manager_ids() if", "for c in [] if"),
    ("боты перепутаны", Т, "if бот == \"op\" else", "if бот != \"op\" else"),
    ("пишем спрятавшемуся оператору", Т, "sorted(operator_chats() - чаты)", "sorted(operator_chats())"),
    ("пишем спрятавшемуся старшему", Т, " if f\"star:{c}\" not in ключи]", "]"),
    ("один без сети — не дошло никому дальше", Т, "        except Exception as e:                   # noqa: BLE001\n            log.error(f\"[tetris] запрос не ушёл",
     "        except KeyError as e:                    # noqa: BLE001\n            log.error(f\"[tetris] запрос не ушёл"),
    ("кнопок нет", Т, "parse_mode=\"HTML\", reply_markup=keyboard(rid))", "parse_mode=\"HTML\")"),
    ("кнопки перепутаны", Т, "return (p[2], p[1] == \"ok\")", "return (p[2], p[1] != \"ok\")"),
    ("района нет", Т, "return OFFICE_CODES.get(oid, \"\"), OFFICE_NAMES.get(oid, \"\")", "return \"\", \"\""),
    ("дата не названа", Т, "день = \"\" if t.date() == datetime.now(DUBAI).date() else", "день = \"\" if True else"),
    ("время не дубайское", Т, ".astimezone(DUBAI)\n", "\n"),
    # решение
    ("«Снять» не снимает", Б, "**({\"on\": False, \"off_at\": at} if ok else {})", "**{}"),
    ("«Оставить» снимает", Б, "**({\"on\": False, \"off_at\": at} if ok else {})", "**{\"on\": False, \"off_at\": at}"),
    ("решают оба", Б, "{\"ask.id\": rid, \"ask.status\": \"open\", \"on\": True}", "{\"ask.id\": rid, \"on\": True}"),
    ("решают о том, что кончилось", Б, "{\"ask.id\": rid, \"ask.status\": \"open\", \"on\": True}", "{\"ask.id\": rid, \"ask.status\": \"open\"}"),
    ("кто решил, не записано", Б, "\"ask.by\": by, ", ""),
    ("старая кнопка решает за новую просьбу", Т, "    doc = await db.panic_decide(rid, ok, кто, at.isoformat())\n",
     "    doc = await db.panic_decide(((await db.panic_asks()) or [{\"ask\": {\"id\": rid}}])[0][\"ask\"][\"id\"], ok, кто, at.isoformat())\n"
     "    doc = doc or await db.panic_get(\"Артём\")\n"),
    ("ответа в сообщениях нет", Т, "    op_route._bg(_close(doc))\n", ""),
    ("кнопки остались", Т, "m[\"message_id\"], text(doc))", "m[\"message_id\"], text(doc), reply_markup=keyboard(doc[\"ask\"][\"id\"]))"),
    ("ответ перепутан", Т, "if a[\"status\"] == \"ok\" else \"🎮 <b>Оставлен", "if a[\"status\"] != \"ok\" else \"🎮 <b>Оставлен"),
    ("номера сообщений не запомнили", Т, "    doc = await db.panic_ask_msgs(rid, msgs)\n", "    doc = None\n"),
    ("решили, пока ехало, — кнопки висят", Т, "    if doc and not waiting(doc):   ", "    if False:   "),
    ("запись до сообщений, а не после", Б, "{\"$set\": {\"ask.msgs\": msgs}}, return_document=ReturnDocument.AFTER)", "{\"$set\": {\"ask.msgs\": msgs}}, return_document=ReturnDocument.BEFORE)"),
    ("кончившийся режим ещё ждёт", Т, "    return bool((doc or {}).get(\"on\")) and", "    return"),
    ("кончившийся режим ещё в списке", Б, "find({\"on\": True, \"ask.status\": \"open\"})", "find({\"ask.status\": \"open\"})"),
    ("после «Снять» прикрытие в чате", Т, "    if ok:\n        from operator_routes", "    if False:\n        from operator_routes"),
    ("после «Оставить» прикрытие убрано", Т, "    if ok:\n        from operator_routes", "    if True:\n        from operator_routes"),
    ("опоздавшему — без имени", Т, "        return False, await db.panic_ask_get(rid)\n", "        return False, None\n"),
    ("опоздавшему — чужое имя", Т, "\"by\": \"\" if снят and a.get(\"status\") != \"ok\" else a", "\"by\": a"),
    ("опоздавшему — наоборот", Т, "\"lifted\": снят}", "\"lifted\": not снят}"),
    ("сняли с карточки — просьба висит", О, "    if not on and await tetris_req.lift(name, кто):\n", "    if False:\n"),
    ("ввели спрятанного ещё раз", О, "    if on and await db.panic_get(name):\n", "    if False:\n"),
    ("снятому в чат ляжет прикрытие", О, "            if not await db.panic_get(name):\n", "            if False:\n"),
    # кто решает
    ("бот операторов слушает любого", БО, "tetris_req.pressed(q, q.from_user.id in tetris_req.operator_chats())", "tetris_req.pressed(q, True)"),
    ("бот операторов не слушает никого", БО, "tetris_req.pressed(q, q.from_user.id in tetris_req.operator_chats())", "tetris_req.pressed(q, False)"),
    ("бот STAR слушает любого", БС, "tetris_req.pressed(q, await _may_app(q.from_user.id))", "tetris_req.pressed(q, True)"),
    ("кнопку берёт общий обработчик", БО, "    app.add_handler(CallbackQueryHandler(on_tetris, pattern=r\"^tet:\"))\n    app.add_handler(CallbackQueryHandler(cb))\n",
     "    app.add_handler(CallbackQueryHandler(cb))\n    app.add_handler(CallbackQueryHandler(on_tetris, pattern=r\"^tet:\"))\n"),
    ("посторонний решает", Т, "    if not можно:\n", "    if False:\n"),
    ("планшет без имени", Т, "(staff.DEVICE_BY_TG.get(u.id) or {}).get(\"name\")", "None"),
    ("старший — именем из телеграма", Т, "or staff.display_name(u.id, u.full_name))", "or u.full_name)"),
    ("база молчит — бот молчит", Т, "        принято, doc = await decide(*hit, кто)\n    except Exception as e:", "        принято, doc = await decide(*hit, кто)\n    except KeyError as e:"),
    ("опоздавшему в боте не поправили", Т, "    if принято:\n        return\n", "    return\n"),
    ("опоздавшему в боте — «снят»", Т, " if принято else \"Уже решено\")", ")"),
    ("панель: всегда снять", О, НАШЛИ, НАШЛИ.replace("bool(body.get(\"ok\"))", "True")),
    ("панель: опоздал, а ответ «готово»", О, НАШЛИ + "    return web.json_response({\"ok\": True} if принято else", НАШЛИ + "    return web.json_response({\"ok\": True} if True else"),
    ("панель: чужое имя на веру", О, "return who if _scope(_people_for(request, districts), who, districts) else", "return who or"),
    ("панель: подпись аккаунта вместо имени", О, "who, districts) else _op_person(request[\"op_user\"])", "who, districts) else _op_name(request[\"op_user\"])"),
    ("карточка у оператора: подпись аккаунта", О, "await drv_panic(name, on, await _op_who(request, body))", "await drv_panic(name, on, _op_name(request[\"op_user\"]))"),
    ("карточка в STAR: без имени", С, "await pos.drv_panic(name, on, _star_who(request), \"панели\")", "await pos.drv_panic(name, on, \"панель\", \"панели\")"),
    ("тест-режим снимает настоящего", О, "    if _tflag(request) and not _staff_mod.is_test_driver(", "    if False and not _staff_mod.is_test_driver("),
    ("тест-режим не снимает никого", О, "    if _tflag(request) and not _staff_mod.is_test_driver(", "    if _tflag(request) or not _staff_mod.is_test_driver("),
    ("STAR: всегда снять", С, СТАР, СТАР.replace("bool(body.get(\"ok\"))", "True")),
    ("STAR: без имени", С, СТАР, СТАР.replace(", _star_who(request))", ", \"\")")),
    ("STAR: опоздал, а ответ «готово»", С, СТАР + "    return web.json_response({\"ok\": True} if принято else", СТАР + "    return web.json_response({\"ok\": True} if True else"),
    # где видно
    ("очередь не показывает", О, "        \"close_reqs\": creqs, \"tetris\": tetris,\n", "        \"close_reqs\": creqs, \"tetris\": [],\n"),
    ("тест-режиму видны настоящие: очередь", О, "        tetris = await tetris_req.open_list(only_test=_tflag(request))\n", "        tetris = await tetris_req.open_list()\n"),
    ("тест-режиму видны настоящие: лента", О, "        for t in await tetris_req.open_list(only_test=_tflag(request)):\n", "        for t in await tetris_req.open_list():\n"),
    ("тест-водителя тест-режим не видит", Т, "if only_test and not staff", "if only_test or not staff"),
    ("лента не показывает", О, "        for t in await tetris_req.open_list(only_test=_tflag(request)):\n", "        for t in []:\n"),
    ("лента: ниже прочего", О, "\"driver\": t[\"driver\"], \"district\": t[\"code\"], \"weight\": 0})", "\"driver\": t[\"driver\"], \"district\": t[\"code\"], \"weight\": 5})"),
    ("лента: не та просьба", О, "\"text\": \"\", \"key\": t[\"id\"],", "\"text\": \"\", \"key\": \"\","),
    ("локатор: просьбы нет", О, "                просят.add(d[\"_id\"])\n", "                pass\n"),
    ("локатор: просит каждый спрятанный", О, "            if tetris_req.waiting(d):\n", "            if True:\n"),
    ("локатор: без точки не видно", О, "                        \"panic\": name in скрыты, \"ask\": name in просят,\n", "                        \"panic\": name in скрыты, \"ask\": False,\n"),
    ("локатор: с точкой не видно", О, "            \"panic\": name in скрыты, \"ask\": name in просят,\n        })\n", "            \"panic\": name in скрыты, \"ask\": False,\n        })\n"),
    ("водителю точка не положена", В, "\"ask\": tetris_req.waiting(режим),", "\"ask\": False,"),
    ("у водителя точка всегда", В, "\"ask\": tetris_req.waiting(режим),", "\"ask\": bool(режим),"),
    ("чек-лист: строки нет", С, "        просят = await tetris_req.open_list()\n", "        просят = []\n"),
    ("чек-лист: не горит", С, "    (\"tetris\",      12.0, 12.0, False),", "    (\"tetris\",      40.0, 40.0, False),"),
    ("чек-лист: срок не с минуты запроса", С, "        row.update({\"due\": at.strftime(\"%H:%M\"), \"due_at\": at.isoformat(), \"sid\"", "        row.update({\"sid\""),
    ("чек-лист: не та просьба", С, "\"sid\": x[\"id\"], \"driver\": x[\"driver\"],\n", "\"sid\": \"\", \"driver\": x[\"driver\"],\n"),
    ("чек-лист: вести некуда", С, "False, now, day, plan, go=\"tetris\", n=1)", "False, now, day, plan, go=\"\", n=1)"),
    ("чек-лист: время не дубайское", С, "        at = _geo_dt(x[\"at\"]).astimezone(DUBAI_TZ)\n        row = _chk_row(\"tetris\"", "        at = _geo_dt(x[\"at\"])\n        row = _chk_row(\"tetris\""),
    ("прежнее имя режима", О, "*Режим тетриса снят*", "*Скрытый режим снят*"),
]
П, Г = "оператор", "star"
ПОРЧИ_СТРАНИЦ = [
    ("полосы нет", П, "${ttrBanner()}${crqBanner()}", "${crqBanner()}"),
    ("полоса ниже закрытия смены", П, "${ttrBanner()}${crqBanner()}", "${crqBanner()}${ttrBanner()}"),
    ("полоса: имя как есть", П, "<b>${_esc(t.driver)} просит снять режим тетриса</b>", "<b>${t.driver} просит снять режим тетриса</b>"),
    ("полоса: время не запроса", П, "'запрос в '+_hmDubai(t.at)", "'запрос в '+_hmDubai(t.since)"),
    ("полоса открывает не ту", П, "L.map(t=>`<button class=\"crq\" onclick=\"ttrOpen('${_esc(t.id)}')\">", "L.map(t=>`<button class=\"crq\" onclick=\"ttrOpen('${_esc(L[0].id)}')\">"),
    ("не звенит", П, "    ...(r.tetris||[]).map(t=>'tetris:'+t.id),\n", ""),
    ("вторая просьба не звенит", П, "map(t=>'tetris:'+t.id)", "map(t=>'tetris:'+t.driver)"),
    ("решили без него — окно висит", П, "  if(TTR && !_ttrBusy && !_ttrOf(TTR)){ ttrClose(); toast('Запрос уже решён'); }\n", ""),
    ("решили без него — молча", П, "!_ttrOf(TTR)){ ttrClose(); toast('Запрос уже решён'); }", "!_ttrOf(TTR)){ ttrClose(); }"),
    ("говорит дважды", П, "  if(TTR && !_ttrBusy && !_ttrOf(TTR))", "  if(TTR && !_ttrOf(TTR))"),
    ("закрытое окно помнит просьбу", П, "function ttrClose(){ hideOv('ttrOv'); TTR=''; }", "function ttrClose(){ hideOv('ttrOv'); }"),
    ("окно решённого", П, "if(!t){ toast('Запрос уже решён'); return; }\n  TTR=id;", "if(!t){ return; }\n  TTR=id;"),
    ("окно: с какого времени — не то", П, "kv('В режиме с', _hmDubai(t.since))", "kv('В режиме с', _hmDubai(t.at))"),
    ("окно: кто включил", П, "t.by||'водитель'", "'водитель'"),
    ("окно: кнопки перепутаны", П, "onclick=\"ttrSend(false)\">Оставить", "onclick=\"ttrSend(true)\">Оставить"),
    ("панель: дважды", П, "if(!t || _ttrBusy) return;", "if(!t) return;"),
    ("панель: после сбоя не нажать", П, "  }finally{ _ttrBusy=false; }\n  ttrClose();", "  }\n  ttrClose();"),
    ("панель: сбой закрывает окно", П, "toast('Не получилось — повторите', 'err'); return; }       // окно", "toast('Не получилось — повторите', 'err'); }       // окно"),
    ("карточка: без имени", П, "body:{as: curOp, driver: name, on}", "body:{driver: name, on}"),
    ("карточка: снимает не спросив", П, "  if(!ok) return;\n  try{\n    await opApi.opFetch('/api/operator/driver-panic'", "  try{\n    await opApi.opFetch('/api/operator/driver-panic'"),
    ("панель: не та просьба", П, "body:{as:curOp, id:t.id, ok}", "body:{as:curOp, id:'', ok}"),
    ("панель: без имени", П, "body:{as:curOp, id:t.id, ok}", "body:{id:t.id, ok}"),
    ("панель: слово наоборот", П, "toast(ok ? `${t.driver}: режим снят`", "toast(!ok ? `${t.driver}: режим снят`"),
    ("панель: опоздал — кто, не сказали", П, "'оставлен в режиме'}${d.by ? ' · '+d.by : ''}`, 'err');\n  }finally{ _ttrBusy=false; }", "'оставлен в режиме'}`, 'err');\n  }finally{ _ttrBusy=false; }"),
    ("панель: опоздал — наоборот", П, "toast(`Уже решено: ${d.lifted ?", "toast(`Уже решено: ${!d.lifted ?"),
    ("панель: очередь старая", П, "  ttrClose();\n  await loadQueue(); try", "  ttrClose();\n  try"),
    ("панель: лента старая", П, "  ttrClose();\n  await loadQueue(); try{ loadFeed(); }catch(e){}", "  ttrClose();\n  await loadQueue();"),
    ("строка ленты не открывает", П, "           : x.type==='tetris' ? `fdClose();ttrOpen('${_esc(x.key||'')}')`\n", ""),
    ("строка ленты без значка", П, "  tetris:'<path d=\"M3 6h18v6h-6v6H9v-6H3z\"/><path d=\"M9 6v6h6V6\"/>',\n", ""),
    ("локатор панели не говорит", П, "${r.ask ? 'просит снять режим' : 'режим тетриса'}</u>", "${'режим тетриса'}</u>"),
    ("STAR: кнопок нет", Г, "  if(r.id === 'tetris') return act('Оставить'", "  if(r.id === '—') return act('Оставить'"),
    ("STAR: кнопки перепутаны", Г, "act('Оставить', `chkTetris('${escS(r.sid)}', false)`", "act('Оставить', `chkTetris('${escS(r.sid)}', true)`"),
    ("STAR: кнопки разные", Г, "`chkTetris('${escS(r.sid)}', true)`, 'pair go')", "`chkTetris('${escS(r.sid)}', true)`, 'wide')"),
    ("STAR: не та просьба", Г, "body:{id, ok}});\n    _toast(ok ? `${r.driver}: режим снят`", "body:{ok}});\n    _toast(ok ? `${r.driver}: режим снят`"),
    ("STAR: дважды", Г, "  if(!r || _ttrBusy) return;", "  if(!r) return;"),
    ("STAR: после сбоя не нажать", Г, "  }finally{ _ttrBusy = false; }\n  accChecklist();", "  }\n  accChecklist();"),
    ("STAR: сбой молча", Г, "if(d.error !== 'decided'){ _toast('Не получилось — повторите'); return; }\n    _toast(`Уже решено: ${d.lifted ? 'режим", "if(d.error !== 'decided'){ return; }\n    _toast(`Уже решено: ${d.lifted ? 'режим"),
    ("STAR: слово наоборот", Г, "_toast(ok ? `${r.driver}: режим снят`", "_toast(!ok ? `${r.driver}: режим снят`"),
    ("STAR: опоздал — кто, не сказали", Г, "'оставлен в режиме'}${d.by ? ' · ' + d.by : ''}`", "'оставлен в режиме'}`"),
    ("STAR: опоздал — наоборот", Г, "_toast(`Уже решено: ${d.lifted ? 'режим снят'", "_toast(`Уже решено: ${!d.lifted ? 'режим снят'"),
    ("STAR: чек-лист старый", Г, "  }finally{ _ttrBusy = false; }\n  accChecklist();", "  }finally{ _ttrBusy = false; }"),
    ("STAR: карточка ведёт в список", Г, "CKL_RETURN = false; whereOpen(r.driver); }", "CKL_RETURN = false; whereOpen(); }"),
    ("STAR: чек-лист откроется второй раз", Г, "CKL_RETURN = false; whereOpen(r.driver); }", "whereOpen(r.driver); }"),
    ("STAR: шторка не по карточке", Г, "whSnap(name ? 'card' : 'half', false);", "whSnap('half', false);"),
    ("STAR: назад — в список", Г, "  if(WH.direct){ whereClose(); return; }\n", ""),
    ("STAR: выбрал другого, а назад — вон", Г, "  const same = WH.sel === name;\n  WH.direct = false;\n", "  const same = WH.sel === name;\n"),
    ("STAR: водителя нет — локатор закрылся", Г, "if(!r){ WH.direct = false; whBack(); return; }", "if(!r){ whBack(); return; }"),
    ("STAR: карточка не говорит", Г, "${r.ask ? 'просит снять режим' : 'режим тетриса'}</span>", "${'режим тетриса'}</span>"),
]


def читать(путь):
    with open(os.path.join(КОРЕНЬ, путь), encoding="utf-8") as f:
        return f.read()


def _испорченная(т, п):
    """Порча страницы: тот же набор пунктов, но на испорченном тексте."""
    имя, где, было, стало = п
    if т[где].count(было) != 1 or было == стало:
        return имя, None, f"строка в {СТРАНИЦЫ[где]} встречается {т[где].count(было)} раз"
    мимо = []
    try:
        страницы({**т, где: т[где].replace(было, стало)}, lambda пункт, дали, ждём: None if дали == ждём else мимо.append(пункт))
    except Exception as e:                                          # noqa: BLE001
        return имя, None, f"прогон упал: {e}"
    return имя, мимо, ""


def main():
    if Р.ТИХО:                                                      # один прогон — итог одной строкой для порчи
        упал = ""
        try:
            сервер()
        except Хватит:
            pass
        except BaseException as e:                                  # noqa: BLE001
            упал = f"{type(e).__name__}: {e}"
        print(json.dumps({"провалы": Р.FAIL, "упал": упал}, ensure_ascii=False))
        return 0
    print("── Водитель просит снять режим тетриса ───────────────────────────")
    т = {k: читать(v) for k, v in СТРАНИЦЫ.items()}
    сервер()
    страницы(т)
    if Р.FAIL:
        print(f"\nПРОВАЛЫ ({len(Р.FAIL)}): {Р.FAIL}")
        return 1
    if "--без-порч" in sys.argv:
        print(f"\nВСЁ СОШЛОСЬ: {Р.ВСЕГО[0]} пунктов (порчи не прогонялись)")
        return 0
    print("── Е. чуткость: нарочно испорченный код ──────────────────────────")
    with tempfile.TemporaryDirectory() as папка, ThreadPoolExecutor(6) as ex:
        вышло = list(ex.map(lambda п: _испорченная(т, п), ПОРЧИ_СТРАНИЦ)) \
            + list(ex.map(lambda kp: Р._испорченный(папка, *kp, os.path.abspath(__file__)), enumerate(ПОРЧИ)))
    мимо = []
    for имя, провалы, беда in вышло:
        поймана = bool(провалы) and not беда
        print(("  ok  " if поймана else "  FAIL") + f" {имя}: " + (беда or (f"пунктов {len(провалы)} — «{провалы[0]}»" if провалы else "не поймана")))
        if not поймана:
            мимо.append(имя)
    if мимо:
        print(f"\nНЕ ПОЙМАНЫ ({len(мимо)}): {мимо}")
        return 1
    print(f"\nВСЁ СОШЛОСЬ: {Р.ВСЕГО[0]} пунктов, порч {len(вышло)}, все пойманы")
    return 0


if __name__ == "__main__":
    sys.exit(main())
