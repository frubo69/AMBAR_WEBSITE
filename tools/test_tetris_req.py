# -*- coding: utf-8 -*-
"""Водитель просит снять режим тетриса, а решают оператор и старший (31 дек 2026).

Владелец: «чтобы вывести из режима тетриса водителя мог только оператор или старший… а старшему+операторам в это время
приходил запрос, и они уже решали, снимать или нет». Удержание названия игры — просьба, а не выход.

Сервер и кнопки обоих ботов здесь настоящие, телеграм, база и часы — подставные, из test_hidden_ring.py. Люди и районы
выдуманы, наружу не уходит ничего.

  А. Просьба: отвечаем сразу, телеграма не ждём; приходит каждому, кто решает, по одной, с двумя кнопками. Спрятавшимся
     бот не пишет. Повтор того же нажатия и новое, пока прошлая ждёт, — не новость; после ответа новое — новая просьба.
  Б. Решение: кто нажал первым, тот и решил, где бы ни нажал — в боте, в панели, в STAR, на карточке водителя. Ответ
     встаёт во все сообщения вместо кнопок, и в те, что ещё ехали. Старая кнопка новый режим не снимает.
  В. Кто решает и где это видно: кнопки ботов, тест-режим, очередь, лента, локатор, чек-лист, ответ водителю.
  Г. Режим — одна запись на все экраны: номер растёт с каждой переменой, у включения свой ключ. Команда с карточки
     действует на то включение, которое человек видел; опоздавшему — каким режим стал. Не прочитали базу — «не знаю».
  Д. Чуткость: порчи всего перечисленного. Поймана — только провалом пункта, а не тем, что прогон упал.

Просьбы на экранах, вход в режим и игра — tools/test_tetris_ui.py; локатор — tools/test_locator.py; удержание названия и
ответ водителю — tools/test_hidden_mode.py.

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
ВРЕМЯ = re.compile(r"(?:\d+ [а-я]+, )?\d\d:\d\d")
ТЕКСТ = "🎮 <b>Артём просит снять режим тетриса</b>\nB7 Район · в режиме с ЧЧ:ММ"
ЖДЁТ = [(ТЕКСТ, ["Оставить", "Снять режим"])]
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
    return {кто: [(ВРЕМЯ.sub("ЧЧ:ММ", т), [k for k, _ in КНОПКИ[n]]) for n, т in ЧАТЫ.get(чат, {}).items() if "просит снять" in т]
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


def решение(пара):
    """Ответ на решение без того, что страница перерисует следом: об этом — свой пункт в «Г»."""
    код, d = пара
    return код, {k: v for k, v in d.items() if k not in ("driver", "mode", "tetris")}


async def панель(ok, rid, кто="Жанна", **k):
    return решение(await ручка(operator_routes.handle_tetris, {"as": кто, "id": rid, "ok": ok}, op_user={"id": 700502, "first_name": "Ж"}, **k))


async def стар(ok, rid):
    return решение(await ручка(owner_routes.handle_tetris, {"id": rid, "ok": ok}, owner_id=700002, owner_user={"id": 700002, "first_name": "С"}))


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


СНЯТ = ["🟢 <b>Артём: режим тетриса снят</b>\nB7 Район · {} · ЧЧ:ММ"]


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
    сразу, ждут = секунда() - с, [{k: v for k, v in x.items() if k not in ("id", "at", "since", "period", "rev")} for x in await tetris_req.open_list()]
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
    return [т.split("\n")[1] for т in ЧАТЫ.get(ЛЮДИ["Олеся"], {}).values() if "просит" in т]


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
    await operator_routes.drv_panic("Артём", False, "Олеся")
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


# ── Г. режим — одна запись ─────────────────────────────────────────────
async def запись():
    return tetris_req.mode((await db.panic_docs(["Артём"])).get("Артём"))


async def по_шагам():
    """Номер версии и ключи — от перемены к перемене, как их видит любой экран."""
    шаги, ключи = [], []

    async def шаг(что):
        m = await запись()
        for k in (m["period"], m["req"]):
            if k and k not in ключи:
                ключи.append(k)
        шаги.append((что, m["rev"], ключи.index(m["period"]) if m["period"] else None, ключи.index(m["req"]) if m["req"] else None, bool(m["since"]), bool(m["asked"])))
    await шаг("не прятался")
    await спрятан()
    await шаг("спрятался")
    await просьба()
    await шаг("просит")
    await просьба()
    await шаг("повтор")
    await панель(False, await номер())
    await шаг("оставили")
    await просьба("п2")
    await шаг("просит снова")
    await панель(True, await номер())
    await шаг("сняли")
    await спрятан("н2")
    await шаг("спрятался снова")
    return шаги


async def карточкой(где, on, period=None):
    тело = {"driver": "Артём", "on": on, "as": "Олеся", **({} if period is None else {"period": period})}
    if где == "STAR":
        код, d = await ручка(owner_routes.handle_where_panic, тело, owner_id=700002, owner_user={"id": 700002, "first_name": "С"})
    else:
        код, d = await ручка(operator_routes.handle_drv_panic, тело, op_user={"id": 700601, "username": "podpis"})
    return код, d.get("error", ""), d.get("panic"), (d.get("mode") or {}).get("period")


async def с_ключом(где):
    """Ползунок в карточке: действует на то включение, которое человек видел; опоздавшему — каким режим стал."""
    настоящие, staff.driver_names = staff.driver_names, lambda: ["Артём"]
    try:
        ввёл = await карточкой(где, True, "")
        ключ = (await запись())["period"]
        ещё = await карточкой(где, True, "")
        чужой = await карточкой(где, False, "другое включение")
        на_месте, версии = bool(await db.panic_get("Артём")), [(await запись())["rev"]]
        снял_ = await карточкой(где, False, ключ)
        версии.append((await запись())["rev"])
        дважды = await карточкой(где, False, ключ)
        версии.append((await запись())["rev"])
        прежняя = [(await карточкой(где, on))[:3] for on in (True, True, False, False)]       # страница прежней версии ключа не шлёт
        return [x[:3] + (x[3] == ключ if x[3] else None,) for x in (ввёл, ещё, чужой)], на_месте, снял_, дважды, версии, прежняя
    finally:
        staff.driver_names = настоящие


async def прежняя_запись(где):
    """Спрятался до 1 янв 2027: в записи ни ключа, ни номера — за ключ идёт время, и всё действует как у новых."""
    настоящие, staff.driver_names = staff.driver_names, lambda: ["Артём"]
    try:
        await спрятан()
        await db._db.panic.update_one({"_id": "Артём"}, {"$unset": {"pid": "", "rev": ""}})
        было = await запись()
        я = {**Р.КТО["водитель"][3], "id": 700801, "district_code": "B7", "district_name": "Район"}
        _, свой = await ручка(driver_routes.handle_ping, driver=я)
        просит_ = await ручка(driver_routes.handle_panic, {"on": False, "press": "п1", "period": свой.get("period")}, driver=я)
        чужой = await карточкой(где, False, "другое включение")
        снял_ = await карточкой(где, False, было["period"])
        return было["rev"], было["period"] == было["since"], просит_[1].get("ask"), чужой[:3], снял_, (await запись())["rev"]
    finally:
        staff.driver_names = настоящие


async def вводят_двое():
    db._db.panic = Р.Штора(db._db.panic)
    вышло = sorted(await asyncio.gather(*(operator_routes.drv_panic("Артём", True, к) for к in ("Олеся", "Жанна"))))
    await asyncio.sleep(30)
    return вышло, прикрытий(), (await запись())["rev"]


async def просит_из_прошлого():
    """Просьба ехала, а режим сняли и включили заново: на новое включение она не ложится."""
    await спрятан()
    ключ = (await запись())["period"]
    await operator_routes.drv_panic("Артём", False, "Олеся")
    await спрятан("н2")
    тело = {"on": False, "press": "п1", "period": ключ}
    я = {**Р.КТО["водитель"][3], "id": 700801, "district_code": "B7", "district_name": "Район"}
    мимо = await ручка(driver_routes.handle_panic, тело, driver=я)
    код, свой = await ручка(driver_routes.handle_ping, driver=я)
    в_цель = await ручка(driver_routes.handle_panic, {**тело, "press": "п2", "period": свой.get("period")}, driver=я)
    return мимо[1].get("ask"), свой.get("period") == (await запись())["period"], в_цель[1].get("ask")


async def ответ_решившим():
    """Что получает страница вместе с решением: режим и просьбы, какими они стали."""
    await спрятан()
    await просьба()
    await asyncio.sleep(5)
    rid = await номер()
    первый = await ручка(operator_routes.handle_tetris, {"as": "Жанна", "id": rid, "ok": True}, op_user={"id": 700502})
    второй = await ручка(owner_routes.handle_tetris, {"id": rid, "ok": False}, owner_id=700002, owner_user={"id": 700002, "first_name": "С"})
    кратко = lambda d: (d["driver"], d["mode"]["period"], d["mode"]["rev"], d["tetris"]["open"], [(x["id"] == rid, x["driver"], x["lifted"], x["by"], x["mine"]) for x in d["tetris"]["closed"]])        # noqa: E731
    _, очередь = await ручка(operator_routes.handle_queue, None, {"as": "Жанна"}, op_user={"id": 700502}, op_test=False)
    свежие = [(x["by"], x["mine"]) for x in очередь["tetris_closed"]]
    давно = (operator_routes.datetime.now(operator_routes.DUBAI_TZ) - operator_routes.timedelta(minutes=3)).astimezone(operator_routes.timezone.utc)
    await db._db.panic.update_one({"_id": "Артём"}, {"$set": {"ask.decided_at": давно.isoformat()}})
    return кратко(первый[1]), кратко(второй[1]), свежие, await tetris_req.closed_list("Жанна")


async def не_прочитали():
    """База не ответила: экраны узнают «не знаю», а не «никого нет»."""
    await спрятан()
    await просьба()
    await asyncio.sleep(1)
    настоящие = db.panic_asks, db.panic_docs

    async def сбой(*_a, **_k):
        raise RuntimeError("база не ответила")
    db.panic_asks = db.panic_docs = сбой
    try:
        _, очередь = await ручка(operator_routes.handle_queue, None, {"as": "Жанна"}, op_user={"id": 700502}, op_test=False)
        _, чек = await ручка(owner_routes.handle_checklist, owner_id=700001, owner_user={"id": 700001})
        живые = await operator_routes.drivers_live(["Артём"], operator_routes._biz_date(operator_routes.datetime.now(operator_routes.DUBAI_TZ)))
    finally:
        db.panic_asks, db.panic_docs = настоящие
    return очередь["tetris"], чек["tetris"], [(x["mode"], x["panic"], x["ask"]) for x in живые["drivers"]]


async def сообщения():
    """Имя с разметкой не ломает сообщение, а «Алерты» читают те же слова без неё."""
    т = tetris_req.text_in("Ан<др>ей & Ко", "B7 Район", "21:02", заказов=3)
    return т, tetris_req._plain(т), tetris_req.text_in("Артём", "B7 Район", "21:02", "Олеся"), tetris_req.text_out("Артём", "", "21:40", "Олеся"), \
        tetris_req.text_oper("Олеся", True, ["B7", "B8"], "21:02"), tetris_req.text_oper("Олеся", False, ["B7"], "21:40", 2)


def сервер():
    aiohttp.ClientSession._request = Р._телеграм
    signal.alarm(100)
    # А
    eq("А просит: ответ сразу, хотя телеграм думает; пришло каждому по одной, с двумя кнопками", играть(просит),
       ({"ok": True, "ask": True}, 0.0, [{"driver": "Артём", "code": "B7", "district_name": "Район", "by": "", "mins": 0}], (у_всех(ЖДЁТ), (True, True))))
    eq("А не спрятан — просить не о чем", играть(не_спрятан), ({"ok": True, "ask": False}, {"ok": True, "ask": False}, (у_всех([]), (False, False)), "нет"))
    eq("А три запроса об одном нажатии разом, потом ещё, потом новое нажатие — просьба одна", играть(повторы), ([True] * 5, (у_всех(ЖДЁТ), (True, True)), 1))
    ответ = оставил("Жанна")
    eq("А ответили — повтор того же нажатия молчит, а новое — новая просьба", играть(после_ответа),
       (False, (у_всех(ответ), (True, False)), True, (у_всех(ответ + ЖДЁТ), (True, True))))
    eq("А спрятавшимся бот не пишет, просьба ждёт их в приложении", играть(спрятаны), ((у_всех(ЖДЁТ, ("Олеся", "планшет", "старший")), (True, True)), 1))
    for падает in (False, True):
        eq("А одному не дошло (" + ("нет сети" if падает else "телеграм отказал") + ") — остальным дошло, и ответ встал у всех", играть(lambda п=падает: не_всем(п)),
           ((у_всех(ЖДЁТ, ("Жанна",)), (True, True)), (у_всех(снял("Старший"), ("Жанна",)), (False, False))))
    eq("А спрятался не сегодня — с датой", играть(вчера), ["B7 Район · в режиме с 29 дек, 21:23"])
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
    eq("В режим водителя везде зовётся одинаково", [т for т in ВСЕ_СЛОВА if "Артём" in т and "крыт" in т], [])
    # Г
    eq("Г номер растёт с каждой переменой, у включения и у просьбы свой ключ, повтор — не перемена", играть(по_шагам),
       [("не прятался", 0, None, None, False, False), ("спрятался", 1, 0, None, True, False), ("просит", 2, 0, 1, True, True), ("повтор", 2, 0, 1, True, True),
        ("оставили", 3, 0, None, True, False), ("просит снова", 4, 0, 2, True, True), ("сняли", 5, None, None, False, False), ("спрятался снова", 6, 3, None, True, False)])
    for где in ("планшет", "STAR"):
        eq(f"Г ползунок в карточке, {где}: снимает то включение, которое видел; опоздал — каким режим стал; прежняя страница — как раньше", играть(lambda г=где: с_ключом(г)),
           ([(200, "", True, True), (409, "changed", True, True), (409, "changed", True, True)], True, (200, "", False, None), (409, "changed", False, None), [1, 2, 2],
            [(200, "", True), (200, "", True), (200, "", False), (200, "", False)]))
        eq(f"Г спрятался до 1 янв, {где}: ключа и номера в записи нет — просит и снимается так же", играть(lambda г=где: прежняя_запись(г)),
           (0, True, True, (409, "changed", True), (200, "", False, None), 2))
    eq("Г вводят двое разом — ввёл один, прикрытие одно", играть(вводят_двое), ([False, True], 1, 1))
    eq("Г просьба из прошлого включения на новое не ложится, свежая — ложится", играть(просит_из_прошлого), (False, True, True))
    eq("Г с решением страница получает режим и просьбы, какими они стали; две минуты спустя ответ не нужен", играть(ответ_решившим),
       (("Артём", None, 3, [], [(True, "Артём", True, "Жанна", True)]), ("Артём", None, 3, [], [(True, "Артём", True, "Жанна", False)]), [("Жанна", True)], []))
    eq("Г база не прочиталась — «не знаю», а не «никого»", играть(не_прочитали), (None, None, [(None, False, False)]))
    eq("Г сообщения: кто и что, где и кем, что делать; имя разметку не ломает, в «Алерты» — без неё", играть(сообщения),
       ("🆘 <b>Ан&lt;др&gt;ей &amp; Ко: режим тетриса включён</b>\nB7 Район · водитель · 21:02\nЗаказов в работе: 3\n\n<b>Не пишите — позвоните.</b>",
        "Ан<др>ей & Ко: режим тетриса включён\nB7 Район · водитель · 21:02\nЗаказов в работе: 3\n\nНе пишите — позвоните.",
        "🆘 <b>Артём: режим тетриса включён</b>\nB7 Район · Олеся · 21:02\n\n<b>Не пишите — позвоните.</b>", "🟢 <b>Артём: режим тетриса снят</b>\nОлеся · 21:40",
        "🫥 <b>Олеся: скрытый режим включён</b>\nB7, B8 · 21:02\nЗаказы пока у ближайшего оператора\n\n<b>Не пишите — позвоните.</b>",
        "🟢 <b>Олеся: скрытый режим снят</b>\nB7 · 21:40\nВернули заказов: 2"))
    signal.alarm(0)


# ── Д. чуткость ────────────────────────────────────────────────────────
Т, Б, В, О, С, БО, БС = "tetris_req.py", "db.py", "driver_routes.py", "operator_routes.py", "owner_routes.py", "operator_bot.py", "owner_bot.py"
НАШЛИ = '    принято, ответ = await tetris_req.answer(rid, bool(body.get("ok")), await _op_who(request, body), _tflag(request))\n'
СТАР = '    принято, ответ = await tetris_req.answer(str(body.get("id") or ""), bool(body.get("ok")), _star_who(request))\n'
ПОРЧИ = [
    # просьба
    ("водитель выходит сам", В, "await tetris_req.ask(me[\"name\"], press, str(body.get(\"period\") or \"\")[:40])", "await db.panic_set(me[\"name\"], False, \"\", {}, press)"),
    ("ответ ждёт телеграма", Т, "        op_route._bg(_tell(новый[\"id\"]))  ", "        await _tell(новый[\"id\"])  "),
    ("никому не разослали", Т, "        op_route._bg(_tell(новый[\"id\"]))  ", "        pass  "),
    ("просит и снятый", Б, "{\"_id\": driver, \"on\": True, \"ask.status\"", "{\"_id\": driver, \"ask.status\""),
    ("новое нажатие поверх ждущей просьбы", Б, "\"ask.status\": {\"$ne\": \"open\"},", ""),
    ("повтор после ответа — снова просьба", Б, "if ask.get(\"press\") else {})},\n        {\"$set\": {\"ask\": ask}, \"$inc\"", "if False else {})},\n        {\"$set\": {\"ask\": ask}, \"$inc\""),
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
    ("сняли с карточки — просьба висит", О, "    if not on and await tetris_req.lift(name, кто, pid):\n", "    if False:\n"),
    ("ввели спрятанного ещё раз", О, "\"by\": кто, \"remote\": True}, fresh=True, pid=pid):", "\"by\": кто, \"remote\": True}, pid=pid):"),
    ("снятому в чат ляжет прикрытие", О, "            if not await db.panic_get(name):\n", "            if False:\n"),
    # одна запись режима на все экраны
    ("номер версии не растёт: спрятался", Б, "{\"$set\": новое, \"$unset\": {k: \"\" for k in _PANIC_FIELDS if k not in новое}, \"$inc\": {\"rev\": 1}}", "{\"$set\": новое, \"$unset\": {k: \"\" for k in _PANIC_FIELDS if k not in новое}}"),
    ("номер версии не растёт: просит", Б, "{\"$set\": {\"ask\": ask}, \"$inc\": {\"rev\": 1}})", "{\"$set\": {\"ask\": ask}})"),
    ("номер версии не растёт: решили", Б, "**({\"on\": False, \"off_at\": at} if ok else {})}, \"$inc\": {\"rev\": 1}},", "**({\"on\": False, \"off_at\": at} if ok else {})}},"),
    ("номер версии не растёт: сняли", Б, "{\"$set\": {\"on\": False, \"off_at\": at, **номер}, \"$inc\": {\"rev\": 1}}", "{\"$set\": {\"on\": False, \"off_at\": at, **номер}}"),
    ("ключ включения прежний", Б, "новое = {\"on\": True, \"at\": at, \"pid\": secrets.token_hex(6),", "новое = {\"on\": True, \"at\": at, \"pid\": \"один\","),
    ("прошлая просьба осталась в новом включении", Б, "_PANIC_FIELDS = (\"press\", \"off_at\", \"ask\",", "_PANIC_FIELDS = (\"press\", \"off_at\","),
    ("ключ снятого режима отдаём", Т, "\"period\": _pid(d) if on else None", "\"period\": _pid(d)"),
    ("время снятого режима отдаём", Т, "\"since\": str(d.get(\"at\") or \"\") if on else \"\", \"asked\"", "\"since\": str(d.get(\"at\") or \"\"), \"asked\""),
    ("снимает чужое включение", Б, "{\"_id\": driver, **({\"on\": True, **_panic_pid(pid)} if pid else {})},\n            {\"$set\": {\"on\": False", "{\"_id\": driver},\n            {\"$set\": {\"on\": False"),
    ("спрятавшийся до 1 янв ключом не узнан", Б, "{\"$or\": [{\"pid\": pid}, {\"pid\": {\"$exists\": False}, \"at\": pid}]}", "{\"pid\": pid}"),
    ("у спрятавшегося до 1 янв ключа нет", Т, "str(doc.get(\"pid\") or doc.get(\"at\") or doc[\"_id\"])", "str(doc.get(\"pid\") or doc[\"_id\"])"),
    ("снятый снимается ещё раз", Б, "**({\"on\": True, **_panic_pid(pid)} if pid else {})", "**(_panic_pid(pid) if pid else {})"),
    ("опоздавшему ответ «готово»", О, "    if not вышло and not старая:\n", "    if False:\n"),
    ("прежней странице — отказ", О, "    if not вышло and not старая:\n", "    if not вышло:\n"),
    ("карточка ключа не передаёт", О, "\"\" if on else str(body.get(\"period\") or \"\"))\n    m = tetris_req.mode", "\"\")\n    m = tetris_req.mode"),
    ("просьба ложится на новое включение", Б, "\"ask.status\": {\"$ne\": \"open\"}, **(_panic_pid(pid) if pid else {}),", "\"ask.status\": {\"$ne\": \"open\"},"),
    ("водитель своего ключа не знает", В, "\"period\": tetris_req.mode(режим)[\"period\"],", "\"period\": \"\","),
    ("с решением режима не прислали", Т, "**({\"driver\": doc[\"_id\"], \"mode\": mode(doc)} if doc else {})", "**({\"driver\": doc[\"_id\"], \"mode\": mode(None)} if doc else {})"),
    ("свой ответ не узнан", Т, "\"mine\": bool(кто) and a.get(\"by\") == кто}", "\"mine\": False}"),
    ("чужой ответ назван своим", Т, "\"mine\": bool(кто) and a.get(\"by\") == кто}", "\"mine\": bool(кто)}"),
    ("ответ висит вечно", Т, "await db.panic_decided((datetime.now(timezone.utc) - СВЕЖЕЕ).isoformat())", "await db.panic_decided(\"\")"),
    ("снято названо оставленным", Т, "\"lifted\": a[\"status\"] == \"ok\",", "\"lifted\": False,"),
    ("очередь не прочитали — «никого»", О, "        tetris = None\n", "        tetris = []\n"),
    ("чек-лист не прочитали — «никого»", С, "        режим = None\n    for x in (режим", "        режим = {\"open\": [], \"closed\": []}\n    for x in (режим"),
    ("локатор не прочитали — «снят»", О, "        m = режим.get(name)\n", "        m = режим.get(name) or tetris_req.mode(None)\n"),
    ("имя с разметкой как есть", Т, "return html.escape(str(x or \"\"), quote=False)", "return str(x or \"\")"),
    ("в «Алерты» — с разметкой", Т, "return html.unescape(re.sub(r\"</?b>\", \"\", т)).split(\" \", 1)[-1]", "return т"),
    ("не сказано, что делать", Т, "f\"Заказов в работе: {заказов}\") + ЗВОНИТЕ", "f\"Заказов в работе: {заказов}\")"),
    ("оператору — «режим тетриса»", Т, "{_e(name)}: скрытый режим {", "{_e(name)}: режим тетриса {"),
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
    ("панель: опоздал, а ответ «готово»", О, НАШЛИ + "    return web.json_response(ответ, status=200 if принято else 409", НАШЛИ + "    return web.json_response(ответ, status=200 if True else 409"),
    ("панель: чужое имя на веру", О, "return who if _scope(_people_for(request, districts), who, districts) else", "return who or"),
    ("панель: подпись аккаунта вместо имени", О, "who, districts) else _op_person(request[\"op_user\"])", "who, districts) else _op_name(request[\"op_user\"])"),
    ("карточка у оператора: подпись аккаунта", О, "await drv_command(name, body, await _op_who(request, body))", "await drv_command(name, body, _op_name(request[\"op_user\"]))"),
    ("карточка в STAR: без имени", С, "await pos.drv_command(name, body, _star_who(request))", "await pos.drv_command(name, body, \"панель\")"),
    ("тест-режим снимает настоящего", О, "    if _tflag(request) and not _staff_mod.is_test_driver(", "    if False and not _staff_mod.is_test_driver("),
    ("тест-режим не снимает никого", О, "    if _tflag(request) and not _staff_mod.is_test_driver(", "    if _tflag(request) or not _staff_mod.is_test_driver("),
    ("STAR: всегда снять", С, СТАР, СТАР.replace("bool(body.get(\"ok\"))", "True")),
    ("STAR: без имени", С, СТАР, СТАР.replace(", _star_who(request))", ", \"\")")),
    ("STAR: опоздал, а ответ «готово»", С, СТАР + "    return web.json_response(ответ, status=200 if принято else 409", СТАР + "    return web.json_response(ответ, status=200 if True else 409"),
    # где видно
    ("очередь не показывает", О, "        \"close_reqs\": creqs, \"tetris\": tetris, \"tetris_closed\"", "        \"close_reqs\": creqs, \"tetris\": [], \"tetris_closed\""),
    ("тест-режиму видны настоящие: очередь", О, "        tetris = await tetris_req.open_list(only_test=_tflag(request))\n", "        tetris = await tetris_req.open_list()\n"),
    ("тест-режиму видны настоящие: лента", О, "        for t in await tetris_req.open_list(only_test=_tflag(request)):\n", "        for t in await tetris_req.open_list():\n"),
    ("тест-водителя тест-режим не видит", Т, "    for d in await db.panic_asks():\n        if only_test and not staff", "    for d in await db.panic_asks():\n        if only_test or not staff"),
    ("лента не показывает", О, "        for t in await tetris_req.open_list(only_test=_tflag(request)):\n", "        for t in []:\n"),
    ("лента: ниже прочего", О, "\"driver\": t[\"driver\"], \"district\": t[\"code\"], \"weight\": 0,", "\"driver\": t[\"driver\"], \"district\": t[\"code\"], \"weight\": 5,"),
    ("лента: не та просьба", О, "\"text\": \"\", \"key\": t[\"id\"],", "\"text\": \"\", \"key\": \"\","),
    ("локатор: просьбы нет", О, "\"ask\": bool(m and m[\"req\"])}", "\"ask\": False}"),
    ("локатор: просит каждый спрятанный", О, "\"ask\": bool(m and m[\"req\"])}", "\"ask\": bool(m and m[\"period\"])}"),
    ("локатор: без точки не видно", О, "\"has\": False, \"online\": False, **_mode(name),", "\"has\": False, \"online\": False, \"panic\": False, \"ask\": False,"),
    ("локатор: с точкой не видно", О, "**числа, **_mode(name),\n        })", "**числа, \"panic\": False, \"ask\": False,\n        })"),
    ("водителю точка не положена", В, "\"ask\": tetris_req.waiting(режим),", "\"ask\": False,"),
    ("у водителя точка всегда", В, "\"ask\": tetris_req.waiting(режим),", "\"ask\": bool(режим),"),
    ("чек-лист: строки нет", С, "    for x in (режим or {}).get(\"open\") or []:\n", "    for x in []:\n"),
    ("чек-лист: не горит", С, "    (\"tetris\",      12.0, 12.0, False),", "    (\"tetris\",      40.0, 40.0, False),"),
    ("чек-лист: срок не с минуты запроса", С, "        row.update({\"due\": at.strftime(\"%H:%M\"), \"due_at\": at.isoformat(), \"sid\"", "        row.update({\"sid\""),
    ("чек-лист: не та просьба", С, "\"sid\": x[\"id\"], \"driver\": x[\"driver\"],\n", "\"sid\": \"\", \"driver\": x[\"driver\"],\n"),
    ("чек-лист: вести некуда", С, "False, now, day, plan, go=\"tetris\", n=1)", "False, now, day, plan, go=\"\", n=1)"),
    ("чек-лист: время не дубайское", С, "        at = _geo_dt(x[\"at\"]).astimezone(DUBAI_TZ)\n        row = _chk_row(\"tetris\"", "        at = _geo_dt(x[\"at\"])\n        row = _chk_row(\"tetris\""),
    ("прежнее имя режима", Т, ": режим тетриса снят\", _line(где, кто, когда))", ": скрытый режим снят\", _line(где, кто, когда))"),
]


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
    сервер()
    if Р.FAIL:
        print(f"\nПРОВАЛЫ ({len(Р.FAIL)}): {Р.FAIL}")
        return 1
    if "--без-порч" in sys.argv:
        print(f"\nВСЁ СОШЛОСЬ: {Р.ВСЕГО[0]} пунктов (порчи не прогонялись)")
        return 0
    print("── Д. чуткость: нарочно испорченный код ──────────────────────────")
    with tempfile.TemporaryDirectory() as папка, ThreadPoolExecutor(6) as ex:
        вышло = list(ex.map(lambda kp: Р._испорченный(папка, *kp, os.path.abspath(__file__)), enumerate(ПОРЧИ)))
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
