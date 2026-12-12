"""Состояние части района в заявке магазину (владелец, 12 дек 2026: «и смотри на
самой заявке тогда в стар теперь не просто на заявке а на каждом районе по
отдельности получается должно будет писать - согласовали ли они эту заявку или
редактировали - согласовали значит оставили ровно в том виде как она была
сформирована ботом, отредактировали значит вносили изменения / если еще не
редактировали или не согласовывали тоже должно показывать»).

Сервер — mongomock + настоящие operator_routes, stock_routes, shift_end и
supply_routes: смены закрывают настоящей ручкой панели, общую заявку собирает
настоящий shift_end.on_all_closed, ответ магазина пишет настоящий
supply_routes._answer_to_order (бот подменён, в телеграм не уходит ничего).
Окно — настоящий operator/order.js в node на малом DOM (tools/mini_dom.js),
заявка для него — ответы настоящей ручки в каждом состоянии. STAR — настоящие
функции страницы owner/index.html в node. Люди выдуманы, районы настоящие.
Обвязка — общая с tools/test_op_order_tool.py и tools/test_op_order_parts.py.
Проверяем:

  • три состояния части района: «не согласована» (оператор ничего не делал),
    «согласована» (нажал «Согласовать» и ничего не менял), «отредактирована»
    (в части стоит его число, отличное от расчёта, или район снят им); у
    района, чья смена идёт, состояния нет;
  • согласует оператор своего района (старший оператор — любого), за той же
    проверкой, что правка клетки: чужой район, район со сменой, чужой день,
    тест-режим, без имени — отказ без следа в базе; on — «да» или «нет»;
  • повтор ничего не меняет: кто и когда согласовал, остаётся;
  • согласование — не правка: клеток не трогает, отметку «заявку правил
    оператор» не ставит;
  • правка сильнее согласования; часть с правкой согласовать нельзя (409
    edited); вернули расчёт — согласование снова в силе;
  • правки старшего из STAR и ответ магазина состояние района не меняют;
    число старшего поверх числа оператора снимает правку оператора с клетки;
  • район открыли заново и закрыли — прежнее согласование не считается;
  • состояния переходят в собранную заявку; на следующие сутки — с чистого;
  • заявка, которую операторы правили до появления подписи у чисел: район с
    такой правкой — «отредактирован»;
  • у заявок до 11 дек 2026 состояния нет;
  • окно: строка состояния под названием района, «Добавить позицию |
    Согласовать» в своём районе, нажатая «Согласовано» снимает согласование,
    первая правка сразу убирает кнопку и пишет «отредактирована», чужой район
    — состояние без кнопки, отказы — своими словами;
  • STAR: на карточке каждого закрывшегося района полоса «Не согласована» /
    «Согласована · Имя · ЧЧ:ММ» / «Отредактирована · Имя · ЧЧ:ММ».

    python3 tools/test_op_order_review.py
"""
import asyncio, json, os, re, sys, tempfile
from datetime import datetime, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import test_op_order_parts as P                                    # noqa: E402  (гасит токены до импорта сервера)

T = P.T
db, SR, OP, SUP = T.db, T.SR, T.OP, T.SUP
from config_offices import OFFICE_IDS                              # noqa: E402

FAIL = T.FAIL
eq, оп, ст = T.eq, T.оп, T.ст
у_старшего, у_оператора, строка, район, хроника, след = (T.у_старшего, T.у_оператора, T.строка, T.район,
                                                         T.хроника, T.след)
смена, правка, дубай = P.смена, P.правка, P.дубай
ДЕНЬ, ЗАКУП, ПОСЛЕ = T.ДЕНЬ, T.ЗАКУП, T.ПОСЛЕ
ВЕЗДЕ, ОДИН, ПИВО, НЕТ = T.ВЕЗДЕ, T.ОДИН, T.ПИВО, T.НЕТ
АДРЕС = "/api/operator/stock/order/agree"
ПУСТО = {"state": "none", "by": "", "at": "", "n": 0, "ok": None}


async def согл(кто, oid, on=True, день=None, тест=False, **ещё):
    """«Согласовать» (on) или снять согласование — ручкой панели оператора."""
    body = {"day": день or ДЕНЬ, "district": oid, "on": on, **ещё}
    if кто:
        body["as"] = кто
    return await оп(OP.handle_op_order_agree, body, кто or "", тест)


def сост(d, oid):
    """Состояние района без времени: (state, by, n, согласовал ли кто)."""
    r = район(d, oid).get("review")
    return None if r is None else (r["state"], r["by"], r["n"], (r["ok"] or {}).get("by"))


async def документ(день=None):
    return await db._db.zayavka_edits.find_one({"_id": день or ДЕНЬ}) or {}


async def сервер():
    cat = await T.завести("ambar_op_order_review")
    P.БОТ["notify"].clear(); P.БОТ["docs"].clear()

    print("── ни один район смену не закрыл ──────────────────────────────")
    eq("предварительный расчёт у старшего — без состояний районов: согласовывать ещё нечего",
       [район(await у_старшего(), o).get("review") for o in OFFICE_IDS], [None] * 5)
    было = await след()
    eq("заявки для оператора нет — и согласовывать нечего", (await согл("Олеся", "tecom"))[1].get("error"), "order_closed")
    eq("в базе от попытки ничего", await след(), было)

    print("── район закрыл смену: его часть «не согласована» ─────────────")
    await смена("close", "tecom")
    v, s = await у_оператора("Олеся"), await у_старшего()
    eq("у закрывшегося района — «не согласована», у районов, чья смена идёт, состояния нет: оператору",
       [район(v, o).get("review") for o in OFFICE_IDS], [None, None, None, None, ПУСТО])
    eq("и старшему в STAR — то же", [район(s, o).get("review") for o in OFFICE_IDS], [None, None, None, None, ПУСТО])
    eq("правок оператора в клетках нет", [c.get("op") for c in строка(v, ВЕЗДЕ)["cells"].values()], [None] * 5)

    print("── «Согласовать» ──────────────────────────────────────────────")
    итог0 = s["total_qty"]
    st, r = await согл("Олеся", "tecom")
    когда = (r.get("review") or {}).get("at")
    eq("оператор согласовал свой район", (st, r.get("ok"), r.get("district"), r.get("on")), (200, True, "tecom", True))
    eq("в ответе — состояние района: согласована, кем и когда",
       ({**r["review"], "at": bool(когда)}, r["review"]["ok"]),
       ({"state": "agreed", "by": "Олеся", "at": True, "n": 0, "ok": {"by": "Олеся", "at": когда}}, {"by": "Олеся", "at": когда}))
    v, s = await у_оператора("Олеся"), await у_старшего()
    eq("оператор и старший видят одно и то же", (район(v, "tecom")["review"], район(s, "tecom")["review"]), (r["review"], r["review"]))
    eq("другой оператор видит его тоже", район(await у_оператора("Жанна"), "tecom")["review"], r["review"])
    док = await документ()
    eq("в базе — отметка района: кто и когда", (sorted(док), (док.get("ok_d") or {}).get("tecom", {}).get("by"),
                                               hasattr((док.get("ok_d") or {}).get("tecom", {}).get("at"), "isoformat")),
       (["_id", "ok_d"], "Олеся", True))
    eq("согласование — не правка: клеток не трогает, итог тот же, отметки «заявку правил оператор» нет",
       (await db.zayavka_edits(ДЕНЬ), s["total_qty"], await db.zayavka_op(ДЕНЬ), await db.zayavka_op_d(ДЕНЬ), s.get("op_edit"),
        район(s, "tecom").get("op_edit")), ({}, итог0, {}, {}, None, None))
    eq("в хронологии — «район согласовал заявку», подписано оператором",
       await хроника("order_ok", "order_ok_off"), [("order_ok", "tecom", "Олеся · оператор", "")])
    eq("в бот ничего не ушло", (P.БОТ["notify"], P.БОТ["docs"]), ([], []))

    print("── повтор ничего не меняет ────────────────────────────────────")
    было = await след()
    st, r2 = await согл("Олеся", "tecom")
    eq("повтор принят, кто и когда — прежние", (st, r2.get("on"), r2["review"]), (200, True, r["review"]))
    st, r2 = await согл("Савва", "tecom")
    eq("повтор от старшего оператора — тоже: согласовал Олеся", (st, r2["review"]["by"], r2["review"]["at"]), (200, "Олеся", когда))
    eq("в базе и в хронологии ничего нового", await след(), было)

    print("── кто согласует: отказы без следа ────────────────────────────")
    отказы = [
        ("чужой район", await согл("Жанна", "tecom"), (403, "not_yours")),
        ("чужой район — снять согласование", await согл("Жанна", "tecom", False), (403, "not_yours")),
        ("свой район, чья смена идёт", await согл("Олеся", "jvc"), (409, "shift_open")),
        ("район со сменой — и старшему оператору", await согл("Савва", "bbay"), (409, "shift_open")),
        ("без имени", await согл("", "tecom"), (403, "not_yours")),
        ("чужое имя", await согл("Никто", "tecom"), (403, "not_yours")),
        ("имя водителя", await согл("Виктор", "tecom"), (403, "not_yours")),
        ("чужой день", await согл("Олеся", "tecom", день=ЗАКУП), (409, "order_closed")),
        ("без дня", await оп(OP.handle_op_order_agree, {"district": "tecom", "on": True, "as": "Олеся"}), (409, "order_closed")),
        ("тест-режим", await согл(OP.TEST_PERSON, "tecom", тест=True), (403, "test_mode")),
        ("тест-режим под настоящим именем", await согл("Олеся", "tecom", тест=True), (403, "test_mode")),
        ("нет такого района", await согл("Олеся", "марс"), (400, "unknown_district")),
        ("on — слово", await согл("Олеся", "tecom", "да"), (400, "bad_request")),
        ("on — число", await согл("Олеся", "tecom", 1), (400, "bad_request")),
        ("on — пусто", await согл("Олеся", "tecom", None), (400, "bad_request")),
        ("on нет вовсе", await оп(OP.handle_op_order_agree, {"day": ДЕНЬ, "district": "tecom", "as": "Олеся"}), (400, "bad_request")),
        ("не JSON", await оп(OP.handle_op_order_agree, b"{agree"), (400, "invalid_json")),
        ("список вместо объекта", await оп(OP.handle_op_order_agree, [1]), (400, "invalid_json")),
    ]
    for имя, (st, r2), ждём in отказы:
        eq(f"отказ: {имя}", (st, r2.get("error")), ждём)
    eq("и сама функция согласования район со сменой не согласует — и мимо проверки ручки",
       (lambda a: (a[1], a[0].get("error")))(await SR.order_agree(ДЕНЬ, "jvc", True, "Олеся")), (409, "shift_open"))
    eq("ни одна попытка следа не оставила", await след(), было)

    print("── правка сильнее согласования ────────────────────────────────")
    eq("оператор поправил клетку своего района", await правка("Олеся", ВЕЗДЕ, "tecom", 13), (200, 13))
    v, s = await у_оператора("Олеся"), await у_старшего()
    x = район(s, "tecom")["review"]
    eq("часть района — «отредактирована»: кем, одна позиция; согласование при ней осталось",
       (сост(v, "tecom"), сост(s, "tecom"), x["ok"]), (("edited", "Олеся", 1, "Олеся"),) * 2 + ({"by": "Олеся", "at": когда},))
    eq("время — последняя правка оператора в районе", x["at"], район(s, "tecom")["op_edit"]["at"])
    eq("клетка помечена правкой оператора, остальные — нет",
       ({o: c.get("op") for o, c in строка(v, ВЕЗДЕ)["cells"].items() if c.get("op")}, строка(s, ВЕЗДЕ)["cells"]["tecom"].get("op")),
       ({"tecom": True}, True))
    было = await след()
    eq("согласовать часть с правкой нельзя", (lambda a: (a[0], a[1].get("error")))(await согл("Олеся", "tecom")), (409, "edited"))
    eq("и старшему оператору", (lambda a: (a[0], a[1].get("error")))(await согл("Савва", "tecom")), (409, "edited"))
    eq("отказ следа не оставил", await след(), было)
    eq("набрал расчётное число руками — правки нет, согласование снова в силе",
       (await правка("Олеся", ВЕЗДЕ, "tecom", 10), сост(await у_старшего(), "tecom")), ((200, 10), ("agreed", "Олеся", 0, "Олеся")))
    await правка("Олеся", ВЕЗДЕ, "tecom", 13)
    eq("стёр число в клетке (пустое поле возвращает расчёт) — то же, и числа оператора у клетки больше нет",
       (await правка("Олеся", ВЕЗДЕ, "tecom", ""), сост(await у_старшего(), "tecom"),
        (((await документ()).get("opc") or {}).get(ВЕЗДЕ) or {}).get("tecom")), ((200, 10), ("agreed", "Олеся", 0, "Олеся"), None))
    await правка("Олеся", ВЕЗДЕ, "tecom", 13)
    st, _ = await оп(OP.handle_op_order_reset, {"day": ДЕНЬ, "id": ВЕЗДЕ, "as": "Олеся"})
    s = await у_старшего()
    eq("«Вернуть расчёт» — то же: согласована, тем же человеком и тем же временем",
       (st, сост(s, "tecom"), район(s, "tecom")["review"]["at"], строка(s, ВЕЗДЕ)["cells"]["tecom"].get("op")),
       (200, ("agreed", "Олеся", 0, "Олеся"), когда, None))

    print("── снять согласование ─────────────────────────────────────────")
    st, r2 = await согл("Олеся", "tecom", False)
    eq("сняли: район снова «не согласован»", (st, r2.get("on"), r2["review"], сост(await у_старшего(), "tecom")),
       (200, False, ПУСТО, ("none", "", 0, None)))
    eq("отметки в базе нет", ((await документ()).get("ok_d") or {}).get("tecom"), None)
    eq("в хронологии — «согласование района снято»",
       (await хроника("order_ok", "order_ok_off"))[-1], ("order_ok_off", "tecom", "Олеся · оператор", ""))
    было = await хроника("order_ok", "order_ok_off")
    st, r2 = await согл("Олеся", "tecom", False)
    eq("повторное снятие принято и в хронологию не пишет", (st, r2.get("on"), await хроника("order_ok", "order_ok_off") == было), (200, False, True))

    print("── что считается правкой оператора ────────────────────────────")
    await правка("Олеся", НЕТ, "tecom", 2)
    eq("добавил позицию, которой в заявке не было", сост(await у_старшего(), "tecom"), ("edited", "Олеся", 1, None))
    await правка("Олеся", ВЕЗДЕ, "tecom", 0)
    eq("и убрал позицию — две правленые позиции", сост(await у_старшего(), "tecom"), ("edited", "Олеся", 2, None))
    await правка("Олеся", НЕТ, "tecom", 0)
    await правка("Олеся", ВЕЗДЕ, "tecom", 10)
    eq("вернул обе к расчёту — правок нет", сост(await у_старшего(), "tecom"), ("none", "", 0, None))
    await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": "tecom", "off": True, "as": "Олеся"})
    s = await у_старшего()
    eq("снял свой район («Не везём сюда») — это тоже его правка: кем и когда",
       (сост(s, "tecom"), район(s, "tecom")["review"]["at"] == район(s, "tecom")["op_edit"]["at"]), (("edited", "Олеся", 0, None), True))
    было = await след()
    eq("снятый район согласовать нельзя", (lambda a: (a[0], a[1].get("error")))(await согл("Олеся", "tecom")), (409, "district_off"))
    eq("отказ следа не оставил", await след(), было)
    await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": "tecom", "off": False, "as": "Олеся"})
    eq("вернул район — правок нет", сост(await у_старшего(), "tecom"), ("none", "", 0, None))

    print("── правки старшего состояние района не меняют ─────────────────")
    st, _ = await ст(SR.handle_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "tecom", "qty": "15"})
    s = await у_старшего()
    eq("старший поправил клетку района в STAR: клетка правлена, а район — «не согласован»",
       (st, строка(s, ВЕЗДЕ)["cells"]["tecom"]["need"], строка(s, ВЕЗДЕ)["cells"]["tecom"]["edited"],
        строка(s, ВЕЗДЕ)["cells"]["tecom"].get("op"), сост(s, "tecom")), (200, 15, True, None, ("none", "", 0, None)))
    st, r2 = await согл("Олеся", "tecom")
    eq("оператор согласует часть и с числом старшего", (st, сост(await у_старшего(), "tecom")), (200, ("agreed", "Олеся", 0, "Олеся")))
    await правка("Олеся", НЕТ, "tecom", 2)
    eq("оператор добавил позицию — «отредактирована»", сост(await у_старшего(), "tecom"), ("edited", "Олеся", 1, "Олеся"))
    await ст(SR.handle_order_edit, {"day": ДЕНЬ, "id": НЕТ, "district": "tecom", "qty": "4"})
    s = await у_старшего()
    eq("старший поставил в эту клетку своё число — правки оператора в районе больше нет",
       (строка(s, НЕТ)["cells"]["tecom"]["need"], строка(s, НЕТ)["cells"]["tecom"].get("op"), сост(s, "tecom"),
        ((await документ()).get("opc") or {}).get(НЕТ, {}).get("tecom")), (4, None, ("agreed", "Олеся", 0, "Олеся"), None))
    await правка("Олеся", ОДИН, "tecom", 1)
    st, _ = await ст(SR.handle_order_reset, {"day": ДЕНЬ})
    s = await у_старшего()
    eq("старший вернул расчёт по всей заявке — чисел операторов нет, согласование осталось",
       (st, await db.zayavka_edits(ДЕНЬ), [c for r_ in s["all_rows"] for c in r_["cells"].values() if c.get("op")],
        сост(s, "tecom")), (200, {}, [], ("agreed", "Олеся", 0, "Олеся")))
    await ст(SR.handle_order_district, {"day": ДЕНЬ, "district": "tecom", "off": True})
    s = await у_старшего()
    eq("старший снял район сам — состояние района прежнее, согласовать снятый нельзя",
       (район(s, "tecom")["off"], сост(s, "tecom"), (lambda a: (a[0], a[1].get("error")))(await согл("Олеся", "tecom"))),
       (True, ("agreed", "Олеся", 0, "Олеся"), (409, "district_off")))
    await ст(SR.handle_order_district, {"day": ДЕНЬ, "district": "tecom", "off": False})

    print("── район открыли заново ───────────────────────────────────────")
    await смена("close", "bbay")
    eq("закрылся Бизнес Бей — «не согласован», Тиком как был",
       [сост(await у_старшего(), o) for o in ("bbay", "tecom")], [("none", "", 0, None), ("agreed", "Олеся", 0, "Олеся")])
    старое = район(await у_старшего(), "tecom")["review"]["at"]
    await смена("reopen", "tecom")
    s = await у_старшего()
    eq("смена района снова идёт — состояния нет, согласовать нельзя",
       (район(s, "tecom").get("review"), (lambda a: (a[0], a[1].get("error")))(await согл("Олеся", "tecom"))), (None, (409, "shift_open")))
    await asyncio.sleep(0.02)
    await смена("close", "tecom")
    s = await у_старшего()
    eq("закрыли снова — прежнее согласование не считается: «не согласована»",
       (район(s, "tecom")["review"], bool(((await документ()).get("ok_d") or {}).get("tecom"))), (ПУСТО, True))
    было = len(await хроника("order_ok"))
    st, r2 = await согл("Олеся", "tecom")
    eq("согласовали заново — новое время, новая строка хронологии",
       (st, r2["review"]["state"], r2["review"]["at"] > старое, len(await хроника("order_ok")) - было), (200, "agreed", True, 1))

    print("── второй район; заявка собрана ───────────────────────────────")
    await правка("Жанна", ПИВО, "bbay", 5)
    v = await у_оператора("Олеся")
    eq("его оператор поправил свою часть — это видит и оператор другого района",
       [сост(v, o) for o in ("bbay", "tecom")], [("edited", "Жанна", 1, None), ("agreed", "Олеся", 0, "Олеся")])
    for oid in ("jvc", "silicon", "alguses"):
        await смена("close", oid)
    s = await у_старшего()
    eq("закрылся последний: общая заявка собрана, как раньше, — одно сообщение и один файл",
       (await SR.order_now(), s["frozen"], len(P.БОТ["notify"]), len(P.БОТ["docs"])),
       ({"day": ДЕНЬ, "buy_day": ЗАКУП, "live": True, "parts": False, "ready": list(OFFICE_IDS)}, True, 1, 1))
    eq("состояния районов перешли в собранную заявку",
       [сост(s, o) for o in OFFICE_IDS],
       [("none", "", 0, None), ("edited", "Жанна", 1, None), ("none", "", 0, None), ("none", "", 0, None), ("agreed", "Олеся", 0, "Олеся")])
    основа = (await db._db.zayavki.find_one({"_id": ДЕНЬ}) or {}).get("base") or {}
    eq("в основу собранной заявки пометки операторов не попали", ('"op"' in json.dumps(основа, default=str), bool(основа)), (False, True))
    st, r2 = await согл("Олеся", "jvc")
    eq("после сбора оператор согласует свой район; чужой — по-прежнему нет",
       (st, сост(await у_старшего(), "jvc"), (lambda a: (a[0], a[1].get("error")))(await согл("Жанна", "jvc"))),
       (200, ("agreed", "Олеся", 0, "Олеся"), (403, "not_yours")))
    eq("старший оператор согласует любой", ((await согл("Савва", "silicon"))[0], сост(await у_старшего(), "silicon")),
       (200, ("agreed", "Савва", 0, "Савва")))

    print("── ответ магазина состояние не меняет ─────────────────────────")
    await правка("Олеся", ВЕЗДЕ, "jvc", 13)
    await SUP._answer_to_order(ДЕНЬ, [{"id": ВЕЗДЕ, "by_district": {"jvc": 10, "silicon": 7, "alguses": 7, "tecom": 10, "bbay": 10}}],
                               {ВЕЗДЕ: {"jvc": 13, "silicon": 10, "alguses": 10, "tecom": 10, "bbay": 10}})
    s = await у_старшего()
    eq("магазин переписал клетки: числа — его; там, где оператор просил 13, он дал расчётные 10",
       {o: c["need"] for o, c in строка(s, ВЕЗДЕ)["cells"].items()}, {"jvc": 10, "bbay": 10, "silicon": 7, "alguses": 7, "tecom": 10})
    eq("клетка оператора теперь равна расчёту, а правка оператора у неё помечена: смотрим его число, а не клетку",
       (строка(s, ВЕЗДЕ)["cells"]["jvc"]["edited"], строка(s, ВЕЗДЕ)["cells"]["jvc"].get("op"),
        [o for o, c in строка(s, ВЕЗДЕ)["cells"].items() if c.get("op")]), (False, True, ["jvc"]))
    eq("а состояния районов прежние: правка оператора видна и после ответа, согласованный остался согласованным, нетронутый — нетронутым",
       [сост(s, o) for o in OFFICE_IDS],
       [("edited", "Олеся", 1, "Олеся"), ("edited", "Жанна", 1, None), ("agreed", "Савва", 0, "Савва"), ("none", "", 0, None),
        ("agreed", "Олеся", 0, "Олеся")])
    sup = open(os.path.join(ROOT, "supply_routes.py"), encoding="utf-8").read()
    eq("ответ магазина пишет клетку без автора", sup.count("await db.zayavka_edit_set(day, pid, oid, стало)\n"), 1)

    print("── район открыли заново после сбора ───────────────────────────")
    await смена("reopen", "silicon")
    s = await у_старшего()
    eq("заявка остаётся собранной и открытой, согласование района на месте",
       (s["frozen"], район(s, "silicon").get("wait"), сост(s, "silicon")), (True, None, ("agreed", "Савва", 0, "Савва")))
    await asyncio.sleep(0.02)
    await смена("close", "silicon")
    eq("закрыли снова — прежнее согласование не считается", сост(await у_старшего(), "silicon"), ("none", "", 0, None))

    print("── следующие сутки ────────────────────────────────────────────")
    SR._biz_day = lambda *a, **k: ЗАКУП
    SR._cal_day = lambda *a, **k: ЗАКУП
    P.СУТКИ["d"] = ЗАКУП
    await смена("close", "tecom")
    v = await у_оператора("Олеся")
    eq("новая заявка — с чистого: вчерашние согласования и правки в неё не идут",
       (v["day"], [район(v, o).get("review") for o in OFFICE_IDS]), (ЗАКУП, [None, None, None, None, ПУСТО]))
    вчера = await след()
    eq("вчерашнюю оператор не согласует и согласование с неё не снимает",
       ([(lambda a: (a[0], a[1].get("error")))(await согл("Олеся", "tecom", on)) for on in (True, False)], await след() == вчера),
       ([(409, "order_closed")] * 2, True))
    eq("новую — согласует", ((await согл("Олеся", "tecom", день=ЗАКУП))[0], сост(await у_оператора("Олеся"), "tecom")),
       (200, ("agreed", "Олеся", 0, "Олеся")))
    вч = await P.у_старшего_за(ДЕНЬ)
    eq("вчерашняя у старшего открывается своим днём — со своими состояниями",
       [сост(вч, o) for o in ("jvc", "bbay", "tecom")], [("edited", "Олеся", 1, "Олеся"), ("edited", "Жанна", 1, None), ("agreed", "Олеся", 0, "Олеся")])
    SR._biz_day = lambda *a, **k: ДЕНЬ
    SR._cal_day = lambda *a, **k: ЗАКУП
    P.СУТКИ["d"] = ДЕНЬ


async def прежние():
    print("── правки без подписи: заявка, которую правили до состояний ───")
    await T.завести("ambar_op_order_review_old")
    for oid in ("tecom", "bbay"):
        await смена("close", oid)
    # Так писал прежний сервер (5832b8f): число в клетке, отметка района — и ни автора числа, ни «с какого времени».
    t0 = datetime.now(timezone.utc)
    await db._db.zayavka_edits.update_one({"_id": ДЕНЬ}, {"$set": {
        f"by.{ВЕЗДЕ}.tecom": 13, f"by.{НЕТ}.tecom": 0, "at": t0, "op": {"at": t0, "first_at": t0, "by": "Олеся", "n": 2},
        "op_d.tecom": {"at": t0, "first_at": t0, "by": "Олеся", "n": 2}}}, upsert=True)
    s = await у_старшего()
    eq("район, который оператор правил до подписей, — «отредактирован»: одна позиция, кем и когда",
       (сост(s, "tecom"), район(s, "tecom")["review"]["at"] == район(s, "tecom")["op_edit"]["at"], сост(s, "bbay")),
       (("edited", "Олеся", 1, None), True, ("none", "", 0, None)))
    eq("клетка помечена правкой оператора; клетка, где он поставил расчётное число, — нет",
       (строка(s, ВЕЗДЕ)["cells"]["tecom"].get("op"), строка(s, НЕТ)["cells"]["tecom"].get("op")), (True, None))
    было = await след()
    eq("согласовать такую часть нельзя", ((lambda a: (a[0], a[1].get("error")))(await согл("Олеся", "tecom")), await след() == было),
       ((409, "edited"), True))
    await asyncio.sleep(0.02)
    eq("другой район правят уже с подписью", await правка("Жанна", ПИВО, "bbay", 5), (200, 5))
    док = await документ()
    eq("у заявки записано, с какого времени числа операторов подписаны; у прежнего района подписей нет",
       (hasattr(док.get("opc_since"), "isoformat"), док.get("opc"), док["opc_since"] == док["op_d"]["bbay"]["first_at"]),
       (True, {ПИВО: {"bbay": 5}}, True))
    await ст(SR.handle_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "bbay", "qty": "7"})
    s = await у_старшего()
    eq("прежний район — по-прежнему «отредактирован»; в новом считаются только подписанные числа",
       (сост(s, "tecom"), сост(s, "bbay"), строка(s, ВЕЗДЕ)["cells"]["bbay"].get("op")),
       (("edited", "Олеся", 1, None), ("edited", "Жанна", 1, None), None))
    await оп(OP.handle_op_order_reset, {"day": ДЕНЬ, "id": ПИВО, "as": "Жанна"})
    eq("оператор нового района вернул расчёт — число старшего в его районе правкой оператора не считается",
       сост(await у_старшего(), "bbay"), ("none", "", 0, None))
    since = (await документ())["opc_since"]
    await правка("Жанна", ПИВО, "bbay", 4)
    eq("отметка «с какого времени» ставится один раз", (await документ())["opc_since"], since)
    await оп(OP.handle_op_order_reset, {"day": ДЕНЬ, "id": ВЕЗДЕ, "as": "Олеся"})
    s = await у_старшего()
    eq("оператор прежнего района вернул расчёт — «не согласована», согласовать можно",
       (сост(s, "tecom"), (await согл("Олеся", "tecom"))[0], сост(await у_старшего(), "tecom")),
       (("none", "", 0, None), 200, ("agreed", "Олеся", 0, "Олеся")))
    # Ещё раньше (до 12 дек) отметка была одна на всю заявку, без районов: по ней район не назвать.
    await T.завести("ambar_op_order_review_older")
    await смена("close", "tecom")
    await db._db.zayavka_edits.update_one({"_id": ДЕНЬ}, {"$set": {
        f"by.{ВЕЗДЕ}.tecom": 13, "op": {"at": t0, "first_at": t0, "by": "Олеся", "n": 1}}}, upsert=True)
    eq("отметка без района правкой оператора в районе не считается", сост(await у_старшего(), "tecom"), ("none", "", 0, None))

    print("── заявки до 11 декабря: состояния нет ────────────────────────")
    await T.завести("ambar_op_order_review_gate")
    await смена("close", "tecom")
    с_какой = SR.REVIEW_FROM
    eq("состояния районов считаются с заявки смены 11 декабря 2026", с_какой, "2026-12-11")
    SR.REVIEW_FROM = ЗАКУП                                         # как если бы заявка была старше правила
    try:
        s, было = await у_старшего(), await след()
        eq("у заявки старше правила состояния нет ни у одного района", [район(s, o).get("review") for o in OFFICE_IDS], [None] * 5)
        eq("и согласовать её нельзя", ((lambda a: (a[0], a[1].get("error")))(await согл("Олеся", "tecom")), await след() == было),
           ((409, "order_closed"), True))
    finally:
        SR.REVIEW_FROM = с_какой
    eq("а с правила — есть", район(await у_старшего(), "tecom").get("review"), ПУСТО)


async def база():
    print("── база: число оператора, согласование ────────────────────────")
    db._db = T.AsyncMongoMockClient()["ambar_op_order_review_db"]
    D = "2026-12-11"
    async def док():
        d = await db._db.zayavka_edits.find_one({"_id": D}) or {}
        return (d.get("by") or {}), (d.get("opc") or {})
    await db.zayavka_edit_set(D, "p1", "jvc", 5, op=True)
    eq("число оператора: в клетке и рядом — чьё оно", await док(), ({"p1": {"jvc": 5}}, {"p1": {"jvc": 5}}))
    await db.zayavka_edit_set(D, "p1", "jvc", 6)
    eq("запись без автора (ответ магазина) число оператора не трогает", await док(), ({"p1": {"jvc": 6}}, {"p1": {"jvc": 5}}))
    await db.zayavka_edit_set(D, "p1", "jvc", 7, op=False)
    eq("число старшего снимает число оператора с клетки", await док(), ({"p1": {"jvc": 7}}, {"p1": {}}))
    await db.zayavka_edit_set(D, "p1", "jvc", 8, op=True)
    await db.zayavka_edit_set(D, "p1", "jvc", None)
    eq("клетку вернули к расчёту — нет ни числа, ни автора", await док(), ({"p1": {}}, {"p1": {}}))
    for pid, oid in (("p1", "jvc"), ("p1", "bbay"), ("p2", "jvc")):
        await db.zayavka_edit_set(D, pid, oid, 3, op=True)
    eq("сброс позиции по своим районам снимает и число, и автора — только там",
       (await db.zayavka_edit_clear(D, "p1", ["jvc"]), await док()),
       (["jvc"], ({"p1": {"bbay": 3}, "p2": {"jvc": 3}}, {"p1": {"bbay": 3}, "p2": {"jvc": 3}})))
    eq("сброс всей заявки по району", (await db.zayavka_edit_clear(D, None, ["jvc"]), await док()),
       (["jvc"], ({"p1": {"bbay": 3}, "p2": {}}, {"p1": {"bbay": 3}, "p2": {}})))
    await db.zayavka_edit_clear(D, None, None)
    eq("сброс всего — ни чисел, ни авторов", await док(), ({}, {}))
    await db.zayavka_ok_set(D, "jvc", "Олеся")
    r = await db.zayavka_review(D)
    eq("согласование: кто и когда; пустое имя — пустое", (r["ok"]["jvc"]["by"], hasattr(r["ok"]["jvc"]["at"], "isoformat"), r["opc"], r["since"]),
       ("Олеся", True, {}, None))
    await db.zayavka_ok_set(D, "jvc", None)
    eq("снятие согласования", (await db.zayavka_review(D))["ok"], {})
    eq("у заявки без правок состояния читаются пустыми", await db.zayavka_review("2026-01-01"), {"ok": {}, "opc": {}, "since": None})
    await db.zayavka_op_touch(D, "Олеся", ["jvc"])
    первое = (await db.zayavka_review(D))["since"]
    await asyncio.sleep(0.01)
    await db.zayavka_op_touch(D, "Жанна", ["bbay"])
    d = await db._db.zayavka_edits.find_one({"_id": D})
    eq("первая правка оператора ставит «с какого времени числа подписаны», вторая её не двигает",
       (hasattr(первое, "isoformat"), (await db.zayavka_review(D))["since"] == первое, d["op_d"]["jvc"]["first_at"] == первое,
        d["op_d"]["bbay"]["first_at"] > первое), (True, True, True, True))


def охрана():
    print("── охрана ─────────────────────────────────────────────────────")
    src = open(os.path.join(ROOT, "operator_routes.py"), encoding="utf-8").read()
    eq("ручка согласования под охраной оператора и зарегистрирована",
       (len(re.findall(r"@require_operator\s+async def handle_op_order_agree\(", src)),
        src.count(f'r.add_post("{АДРЕС}", handle_op_order_agree)'), src.count(f'"{АДРЕС}"')), (1, 1, 2))
    i = src.index("async def handle_op_order_agree")
    тело = src[i:src.index("\n@require_operator", i)]
    код = тело.split('"""')[2]                                     # без описания
    eq("за той же проверкой, что правка клетки, и до записи", (код.count("await _op_order_gate(request)"),
        код.index("_op_order_gate") < код.index("isinstance(on, bool)") < код.index("stock_routes.order_agree")), (1, True))
    sr = open(os.path.join(ROOT, "stock_routes.py"), encoding="utf-8").read()
    i = sr.index("async def order_agree")
    тело = sr[i:sr.index("\n@require_owner", i)]
    eq("порядок отказов: смена идёт, район снят, есть правки — и только потом запись",
       тело.index('"shift_open"') < тело.index('"district_off"') < тело.index('"edited"') < тело.index("zayavka_ok_set"), True)
    eq("согласование отметку «заявку правил оператор» не ставит и клеток не пишет",
       [w for w in ("zayavka_op_touch", "_order_by", "zayavka_edit_set", "zayavka_edit_clear", "zayavka_off_set") if w in тело], [])
    eq("в STAR согласования нет: ни ручки, ни слова на странице",
       ([p for p in re.findall(r'"(/api/owner/[^"]+)"', sr) if "agree" in p],
        "order/agree" in open(os.path.join(ROOT, "owner", "index.html"), encoding="utf-8").read()), ([], False))
    import supply_log
    eq("хронология знает оба события", (supply_log.KINDS.get("order_ok"), supply_log.KINDS.get("order_ok_off")),
       (("Район согласовал заявку", "ok"), ("Согласование района снято", "")))
    se = open(os.path.join(ROOT, "shift_end.py"), encoding="utf-8").read()
    eq("сбор общей заявки про состояния районов не знает", [w for w in ("review", "ok_d", "opc", "order_agree") if w in se], [])


async def состояния():
    """Что отдают настоящие ручки на каждом шаге: F — оператору (имя состояния_кто), S — старшему в STAR."""
    await T.завести("ambar_op_order_review_page")
    F, S = {}, {}
    async def снять(имя, *кто):
        for k in кто:
            F[f"{имя}_{k}"] = await у_оператора(k)
        S[имя] = await у_старшего()
    await снять("W")                                               # никто не закрылся
    await смена("close", "tecom")
    await снять("N", "Олеся", "Жанна")                             # закрыт Тиком, никто его не трогал
    F["N_тест"] = await у_оператора(OP.TEST_PERSON, тест=True)
    await согл("Олеся", "tecom")
    await снять("G", "Олеся")                                      # Тиком согласован
    await правка("Олеся", ВЕЗДЕ, "tecom", 13)
    await снять("E", "Олеся")                                      # в согласованном — правка оператора
    await оп(OP.handle_op_order_reset, {"day": ДЕНЬ, "id": ВЕЗДЕ, "as": "Олеся"})
    await смена("close", "bbay")
    await снять("B0", "Олеся")                                     # закрылся второй район, его ещё не трогали
    await согл("Жанна", "bbay")
    await снять("B", "Олеся", "Жанна", "Савва")                    # закрыты двое, оба согласованы — каждый своим
    await правка("Жанна", ПИВО, "bbay", 5)
    await снять("BE", "Олеся")                                     # чужой район отредактирован
    await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": "tecom", "off": True, "as": "Олеся"})
    await снять("OFF", "Олеся")                                    # свой район снят оператором
    await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": "tecom", "off": False, "as": "Олеся"})
    await ст(SR.handle_order_district, {"day": ДЕНЬ, "district": "tecom", "off": True})
    await снять("OFFS", "Олеся")                                   # согласованный район снят старшим
    await ст(SR.handle_order_district, {"day": ДЕНЬ, "district": "tecom", "off": False})
    for oid in ("jvc", "silicon", "alguses"):
        await смена("close", oid)
    await снять("C", "Олеся", "Савва")                             # общая заявка собрана
    # Ответ сервера без состояний (прежний сервер, заявка старше правила): ни review, ни пометок клеток.
    for имя, src in (("OLD_Олеся", F["N_Олеся"]),):
        old = json.loads(json.dumps(src))
        for x in old["districts"]:
            x.pop("review", None)
        F[имя] = old
    old = json.loads(json.dumps(S["BE"]))
    for x in old["districts"]:
        x.pop("review", None)
    S["OLD"] = old
    # Согласовано со страницы без имени: подписи «кто» нет.
    bez = json.loads(json.dumps(F["G_Олеся"]))
    for x in bez["districts"]:
        if x.get("review") and x["review"]["state"] == "agreed":
            x["review"]["by"] = ""; x["review"]["ok"]["by"] = ""
    F["GX_Олеся"] = bez
    # Тот же район позже правил другой человек (старший оператор): подпись состояния — его.
    ex = json.loads(json.dumps(F["E_Олеся"]))
    for x in ex["districts"]:
        if x["id"] == "tecom":
            for k in ("review", "op_edit"):
                x[k]["by"] = "Савва"; x[k]["at"] = "2026-12-12T03:59:00"
    F["EX_Олеся"] = ex
    bez = json.loads(json.dumps(S["G"]))
    for x in bez["districts"]:
        if x.get("review") and x["review"]["state"] == "agreed":
            x["review"]["by"] = ""; x["review"]["ok"]["by"] = ""
    S["GX"] = bez
    return F, S


ОКНО_JS = r"""
const fs = require('fs');
const {makeDocument} = require(process.argv[2]);
const SRC = fs.readFileSync(process.argv[3], 'utf8');
const IN = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));
const FIX = IN.F, P1 = IN.ids.all, NONE = IN.ids.none, TEST = IN.test;
const o = {};
(async () => {
try{
  // время — по сценарию
  let now = 0, seq = 0; const timers = new Map(), intervals = new Map();
  globalThis.setTimeout = (fn, ms) => { const id = ++seq; timers.set(id, {fn, at: now + (ms || 0)}); return id; };
  globalThis.clearTimeout = id => { timers.delete(id); };
  globalThis.setInterval = (fn, ms) => { const id = ++seq; intervals.set(id, {fn, ms}); return id; };
  globalThis.clearInterval = id => { intervals.delete(id); };
  const micro = () => new Promise(r => setImmediate(r));
  const settle = async () => { for(let i = 0; i < 12; i++) await micro(); };
  async function advance(ms){
    const end = now + ms;
    for(;;){
      await micro();
      let next = null;
      for(const [id, t] of timers) if(t.at <= end && (!next || t.at < next.t.at)) next = {id, t};
      if(!next) break;
      timers.delete(next.id); now = Math.max(now, next.t.at); next.t.fn();
    }
    now = end; await settle();
  }
  const toasts = [];
  globalThis.window = globalThis;
  window.toast = t => toasts.push(t); window.haptic = () => {}; window.showOv = () => {};
  window.loadFail = fn => '<div class="lf"></div>';
  const copy = x => JSON.parse(JSON.stringify(x));

  // Сервер — по сценарию: состояние — ответ настоящей ручки; правки окна ложатся поверх него, число
  // оператора, которое отступает от расчёта, помечено (cell.op) — как на сервере.
  let cur = '', fixes = {}, refuse = null, after = null, hold = null;
  const calls = [], bodies = []; let from = 0;
  const boom = (status, payload) => Object.assign(new Error('operator api ' + status), {status, payload});
  function view(){
    const d = copy(FIX[cur]);
    if(d.wait) return d;
    const D = {}; d.districts.forEach(x => { D[x.id] = x; });
    let total = 0;
    d.all_rows.forEach(r => {
      let sum = 0, ed = false;
      Object.keys(r.cells).forEach(k => { const c = r.cells[k], key = r.id + '|' + k;
        if(key in fixes){ c.fix = fixes[key];
          if(!D[k].wait && !D[k].off){ c.need = fixes[key]; c.edited = fixes[key] !== c.calc; }
          if(!D[k].wait && fixes[key] !== c.calc) c.op = true; else delete c.op; }
        if(c.edited) ed = true; sum += +c.need || 0; });
      r.need_total = sum; r.edited = ed; total += sum; });
    d.rows = d.all_rows.filter(r => r.need_total > 0);
    d.total_qty = total;
    return d;
  }
  window.opApi = {opFetch(path, opt){
    opt = opt || {};
    if((opt.method || 'GET') === 'GET'){
      calls.push(['GET', (opt.params || {}).as]);
      return Promise.resolve(view());
    }
    const b = opt.body || {}, kind = path.split('/').pop();
    calls.push(kind === 'edit' ? ['edit', b.as, b.day, b.id, b.district, b.qty]
             : kind === 'agree' ? ['agree', b.as, b.day, b.district, b.on]
             : kind === 'district' ? ['district', b.as, b.day, b.district, b.off]
             : ['reset', b.as, b.day, b.id || '']);
    bodies.push([kind === 'agree' ? (b.on ? 'agree_on' : 'agree_off') : kind, path, copy(b)]);
    const run = () => {
      if(refuse){ const e = boom(refuse[0], refuse[1] ? {error: refuse[1]} : null); refuse = null; return Promise.reject(e); }
      if(after){ cur = after; after = null; }
      if(kind === 'edit'){ fixes[b.id + '|' + b.district] = Math.round(parseFloat(String(b.qty).replace(',', '.')));
        const d = view(); return Promise.resolve({ok: true, row: d.all_rows.find(r => r.id === b.id), total_qty: d.total_qty}); }
      if(kind === 'reset'){ const can = new Set(FIX[cur].can || []);
        Object.keys(fixes).forEach(k => { const i = k.indexOf('|');
          if((!b.id || k.slice(0, i) === b.id) && can.has(k.slice(i + 1))) delete fixes[k]; }); }
      return Promise.resolve({ok: true});
    };
    if(hold) return new Promise((res, rej) => { hold.push(() => run().then(res, rej)); });
    return run();
  }};
  const since = () => { const x = calls.slice(from); from = calls.length; return x; };

  const $ = id => document.getElementById(id);
  const T = el => el ? el.textContent.replace(/\s+/g, ' ').trim() : null;
  const HM = s => s == null ? s : String(s).replace(/\d\d:\d\d/g, 'ЧЧ:ММ');
  const body = () => $('ozvBody');
  const idOf = e => (e.getAttribute('onclick').match(/'([^']+)'/) || [])[1];
  const all = () => $('ozvStrip') ? $('ozvStrip').querySelectorAll('.ozv-d') : [];
  const sel = () => all().filter(e => e.className.split(' ').includes('on')).map(idOf).join(',');
  const tile = id => all().find(e => idOf(e) === id);
  // строка состояния под названием района: [подпись (время — ЧЧ:ММ), класс]; полосы района нет — null
  const line = () => { const e = $('ozvBarRev'); return e ? [HM(T(e)), e.className] : null; };
  const lineRaw = () => { const e = $('ozvBarRev'); return e ? T(e) : null; };
  // подвал: [подпись, класс, нажата ли, заперта ли] по кнопкам
  const foot = () => $('ozvFt').querySelectorAll('button').map(b => [T(b), b.className, b.getAttribute('aria-pressed'), !!b.disabled]);
  const ok = () => $('ozvOk');
  const rowEl = pid => $('ozv-r-' + pid);
  const val = pid => { const i = rowEl(pid).querySelector('.ozv-st input'); return i ? i.value : null; };
  const more = pid => rowEl(pid).querySelector('button[aria-label="Больше"]');
  const less = pid => rowEl(pid).querySelector('button[aria-label="Меньше"]');
  const poll = async () => { [...intervals.values()][0].fn(); await settle(); };
  let N;
  async function scene(who, state){
    timers.clear(); intervals.clear(); now = 0;
    globalThis.document = makeDocument(); globalThis.curOp = who;
    toasts.length = 0; calls.length = 0; from = 0; fixes = {}; refuse = null; after = null; hold = null; cur = state;
    (0, eval)(SRC);
    N = window.opOrd;
    await N.open(); await settle();
  }

  // ── 1. свой закрывшийся район, никто не трогал ──
  await scene('Олеся', 'N_Олеся');
  o.n = {sel: sel(), line: line(), foot: foot(), calls: since()};
  tile('all').click();
  o.n.all = {line: line(), foot: foot()};
  N.agree(); await settle();
  o.n.allAgree = since();
  tile('tecom').click();

  // ── 2. «Согласовать»: запрос, пока он идёт — кнопка заперта ──
  hold = []; toasts.length = 0;
  ok().click(); await settle();
  o.ag = {mid: {foot: foot(), calls: since(), tog: $('ozvTog').disabled}};
  ok().click(); N.agree(); await settle();
  o.ag.twice = since();
  after = 'G_Олеся'; { const h = hold; hold = null; h.forEach(f => f()); } await settle();
  o.ag.done = {calls: since(), toasts: toasts.slice(), line: line(), foot: foot(), tog: $('ozvTog').disabled};
  let p0 = document.paints.ozvBody; await poll();
  o.ag.poll = [document.paints.ozvBody - p0, since()];

  // ── 3. первая правка: сразу «отредактирована», кнопки «Согласовано» нет ──
  p0 = document.paints.ozvBody; const top0 = (body().scrollTop = 40);
  more(P1).click();
  o.ed = {now: {line: line(), foot: foot(), calls: since(), val: val(P1), repaint: document.paints.ozvBody - p0, scroll: body().scrollTop}};
  N.agree(); await settle();
  o.ed.agree = since();
  await advance(400);
  o.ed.sent = {calls: since(), line: line(), foot: foot()};
  // вернули число к расчёту — согласование снова в силе
  less(P1).click();
  o.ed.back = {line: line(), foot: foot(), val: val(P1), calls: since()};
  await advance(400);
  o.ed.backSent = since();
  await advance(2000);

  // ── 4. нажатая «Согласовано» снимает согласование ──
  toasts.length = 0; after = 'N_Олеся';
  ok().click(); await settle();
  o.un = {calls: since(), toasts: toasts.slice(), line: line(), foot: foot()};

  // ── 5. неушедшая правка уходит раньше согласования ──
  more(P1).click(); less(P1).click();
  o.dr = {foot: foot(), calls0: since()};
  after = 'G_Олеся'; ok().click(); await settle();
  o.dr.calls = since(); o.dr.line = line();
  await advance(2000); o.dr.later = since();

  // ── 6. отказы — своими словами, заявка перечитана ──
  cur = 'N_Олеся'; await poll(); since();
  o.ref = [];
  for(const r of [[409, 'edited'], [409, 'district_off'], [403, 'not_yours'], [409, 'shift_open'], [409, 'order_closed'], [500, '']]){
    toasts.length = 0; refuse = r;
    ok().click(); await settle();
    o.ref.push([r[1], toasts.slice(), since().map(c => c[0]), foot().map(b => b[0])]);
  }

  // ── 7. в своём районе стоит правка (сервер: «отредактирована») ──
  await scene('Олеся', 'E_Олеся');
  o.e = {sel: sel(), line: line(), raw: lineRaw(), foot: foot(), val: val(P1)};
  N.agree(); await settle();
  o.e.agree = since().filter(c => c[0] !== 'GET');
  const fp0 = document.paints.ozvFt || 0;
  less(P1).click(); less(P1).click();
  o.e.footSame = (document.paints.ozvFt || 0) - fp0;
  less(P1).click();
  o.e.back = {line: line(), foot: foot(), val: val(P1)};
  await advance(2500); since();

  // ── 7в. свою правку отправили; позже район правил другой человек — подпись его ──
  await scene('Олеся', 'E_Олеся');
  more(P1).click(); await advance(400); since();
  o.ex = {mine: line()};
  cur = 'EX_Олеся'; await poll();
  o.ex.other = [lineRaw(), since().map(c => c[0])];
  await advance(2500);

  // ── 7а. «Убрать из заявки» во «Все» — тоже правка оператора ──
  await scene('Олеся', 'G_Олеся');
  tile('all').click();
  N.drop(P1);
  tile('tecom').click();
  o.dp = {line: line(), foot: foot().map(b => b[0]), calls: since().filter(c => c[0] !== 'GET')};
  await advance(2500);
  o.dp.sent = since().filter(c => c[0] !== 'GET');

  // ── 7б. чужой район согласовали: числа те же, а окно обязано заметить ──
  await scene('Олеся', 'B0_Олеся');
  tile('bbay').click();
  o.fa = {before: line()};
  cur = 'B_Олеся'; await poll();
  o.fa.after = line();

  // ── 8. чужой район: состояние видно, кнопки нет ──
  await scene('Олеся', 'B_Олеся');
  o.f = {own: [sel(), line(), foot().map(b => b[0])]};
  tile('bbay').click();
  o.f.bbay = {line: line(), raw: lineRaw(), foot: foot(), tog: !!$('ozvTog')};
  since(); N.agree(); await settle();
  o.f.agree = since();
  p0 = document.paints.ozvBody; cur = 'BE_Олеся'; await poll();
  o.f.poll = {line: line(), repaint: document.paints.ozvBody - p0 > 0};
  p0 = document.paints.ozvBody; await poll();
  o.f.same = document.paints.ozvBody - p0;

  // ── 9. свой район снят оператором ──
  await scene('Олеся', 'OFF_Олеся');
  o.off = {sel: sel(), line: line(), foot: foot(), tog: T($('ozvTog'))};
  since(); N.agree(); await settle();
  o.off.agree = since();

  // ── 9а. свой согласованный район снят старшим: мимо кнопки согласование не снять ──
  await scene('Олеся', 'OFFS_Олеся');
  tile('tecom').click();
  o.offs = {line: line(), foot: foot(), tog: T($('ozvTog'))};
  since(); N.agree(); await settle();
  o.offs.agree = since();

  // ── 10. общая заявка собрана ──
  await scene('Олеся', 'C_Олеся');
  o.c = {jvc: [sel(), line(), foot().map(b => b[0])]};
  tile('tecom').click(); o.c.tecom = [line(), foot().map(b => b[0])];
  tile('bbay').click(); o.c.bbay = [line(), foot().map(b => b[0])];
  tile('silicon').click(); o.c.silicon = [line(), foot().map(b => b[0])];

  // ── 11. старший оператор: любой открытый район ──
  await scene('Савва', 'B_Савва');
  o.s = {sel: sel(), foot: foot().map(b => b[0])};
  tile('bbay').click(); o.s.bbay = [line(), foot().map(b => b[0])];
  since(); toasts.length = 0; after = 'N_Жанна';
  ok().click(); await settle();
  o.s.un = [since(), toasts.slice()];

  // ── 12. тест-режим: смотреть ──
  await scene(TEST, 'N_тест');
  tile('tecom').click();
  o.t = {line: line(), foot: foot(), tog: !!$('ozvTog')};
  since(); N.agree(); await settle();
  o.t.agree = since();

  // ── 13. сервер без состояний ──
  await scene('Олеся', 'OLD_Олеся');
  o.old = {sel: sel(), line: line(), foot: foot()};
  since(); N.agree(); await settle();
  o.old.agree = since();
  more(P1).click();
  o.old.edit = {line: line(), foot: foot().map(b => b[0])};
  await advance(2500);

  // ── 14. согласовано со страницы без имени ──
  await scene('Олеся', 'GX_Олеся');
  o.gx = line();

  o.wire = {}; bodies.forEach(b => { if(b[0].startsWith('agree') && !o.wire[b[0]]) o.wire[b[0]] = [b[1], b[2]]; });
}catch(e){ o.error = String((e && e.stack) || e).slice(0, 900); }
console.log(JSON.stringify(o));
})();
"""


def окно(F, S):
    print("── окно оператора: состояние района и «Согласовать» ───────────")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump({"F": F, "ids": {"all": ВЕЗДЕ, "none": НЕТ}, "test": OP.TEST_PERSON}, f, ensure_ascii=False)
        путь = f.name
    try:
        o = T.узел(ОКНО_JS, os.path.join(ROOT, "tools", "mini_dom.js"), os.path.join(ROOT, "operator", "order.js"), путь)
    finally:
        os.unlink(путь)
    eq("окно исполняется", o.get("error"), None)
    if o.get("error"):
        return {}
    G = lambda кто="Олеся": ["GET", кто]
    A = lambda on, кто="Олеся", oid="tecom": ["agree", кто, ДЕНЬ, oid, on]
    E = lambda qty, кто="Олеся": ["edit", кто, ДЕНЬ, ВЕЗДЕ, "tecom", qty]
    ДОБ = ["Добавить позицию", "ozv-btn", None, False]             # вторая из пары
    ДОБ1 = ["Добавить позицию", "ozv-btn go", None, False]         # одна, главная
    СОГЛ = ["Согласовать", "ozv-btn go", "false", False]
    ГОТОВО = ["Согласовано", "ozv-btn done", "true", False]
    запер = lambda b: b[:3] + [True]
    n = o["n"]
    eq("окно открыто на своём районе: под названием «не согласована», внизу «Добавить позицию» и «Согласовать»",
       (n["sel"], n["line"], n["foot"], n["calls"]), ("tecom", ["не согласована", ""], [ДОБ, СОГЛ], [G()]))
    eq("во «Все» — ни строки состояния, ни «Согласовать»: согласуют район", (n["all"], n["allAgree"]),
       ({"line": None, "foot": [ДОБ1]}, []))
    ag = o["ag"]
    eq("«Согласовать»: один запрос с районом, днём, именем и «да»; пока он идёт, кнопки заперты",
       ag["mid"], {"foot": [ДОБ, запер(СОГЛ)], "calls": [A(True)], "tog": True})
    eq("второе нажатие, пока запрос идёт, не уходит", ag["twice"], [])
    eq("ответ: заявка перечитана, всплыло «согласовано», под названием — кто и когда, кнопка — «Согласовано», нажата",
       ag["done"], {"calls": [G()], "toasts": ["Тиком — согласовано"], "line": ["согласована · Олеся · ЧЧ:ММ", "ok"],
                    "foot": [ДОБ, ГОТОВО], "tog": False})
    eq("обновление без перемен список не перерисовывает", ag["poll"], [0, [G()]])
    ed = o["ed"]
    eq("первая правка: сразу «отредактирована», «Согласовано» ушла, «Добавить позицию» одна; запроса ещё нет, список не перерисован",
       ed["now"], {"line": ["отредактирована · Олеся · ЧЧ:ММ", "ed"], "foot": [ДОБ1], "calls": [], "val": "11", "repaint": 0, "scroll": 40})
    eq("часть с правкой мимо кнопки не согласовать", ed["agree"], [])
    eq("правка ушла — состояние то же", ed["sent"], {"calls": [E("11")], "line": ["отредактирована · Олеся · ЧЧ:ММ", "ed"], "foot": [ДОБ1]})
    eq("вернули число к расчёту — согласование снова в силе, кнопка «Согласовано» на месте",
       (ed["back"], ed["backSent"]),
       ({"line": ["согласована · Олеся · ЧЧ:ММ", "ok"], "foot": [ДОБ, ГОТОВО], "val": "10", "calls": []}, [E("10")]))
    eq("нажатая «Согласовано» снимает согласование: запрос с «нет», всплыло, район снова «не согласован»",
       o["un"], {"calls": [A(False), G()], "toasts": ["Тиком — согласование снято"], "line": ["не согласована", ""], "foot": [ДОБ, СОГЛ]})
    dr = o["dr"]
    eq("нажали клетку и сразу «Согласовать»: сперва уходит правка, потом согласование",
       (dr["foot"], dr["calls0"], dr["calls"], dr["line"], dr["later"]),
       ([ДОБ, СОГЛ], [], [E("10"), A(True), G()], ["согласована · Олеся · ЧЧ:ММ", "ok"], []))
    СЛОВА = {"edited": "В районе есть правки", "district_off": "Район снят с заявки", "not_yours": "Район не ваш",
             "shift_open": "Смена района ещё идёт", "order_closed": "Не получилось — повторите", "": "Не получилось — повторите"}
    eq("отказы сервера — своими словами; заявка перечитана, кнопка на месте",
       o["ref"], [[k, [СЛОВА[k]], ["agree", "GET"], ["Добавить позицию", "Согласовать"]] for k in СЛОВА])
    e = o["e"]
    когда = район(F["E_Олеся"], "tecom")["review"]["at"]
    eq("в районе стоит правка оператора: «отредактирована · кто · когда» — время последней правки, по Дубаю; кнопки «Согласовать» нет",
       (e["sel"], e["raw"], e["line"][1], e["foot"], e["val"], e["agree"]),
       ("tecom", f"отредактирована · Олеся · {дубай(когда)}", "ed", [ДОБ1], "13", []))
    eq("подвал не пересобирается, пока он тот же: два нажатия по клетке — ни одной перерисовки подвала", e["footSame"], 0)
    eq("вернули расчёт руками — согласование, данное до правки, снова в силе",
       e["back"], {"line": ["согласована · Олеся · ЧЧ:ММ", "ok"], "foot": [ДОБ, ГОТОВО], "val": "10"})
    eq("«Убрать из заявки» во «Все» — тоже правка оператора: район сразу «отредактирована», кнопки «Согласовано» нет",
       o["dp"], {"line": ["отредактирована · Олеся · ЧЧ:ММ", "ed"], "foot": ["Добавить позицию"], "calls": [],
                 "sent": [["edit", "Олеся", ДЕНЬ, ВЕЗДЕ, "tecom", "0"]]})
    eq("свою правку отправили, позже район правил другой человек — после чтения заявки подпись состояния его, а не своя",
       o["ex"], {"mine": ["отредактирована · Олеся · ЧЧ:ММ", "ed"], "other": ["отредактирована · Савва · 07:59", ["GET"]]})
    eq("оператор чужого района согласовал свою часть — числа те же, а окно заметило само",
       o["fa"], {"before": ["не согласована", ""], "after": ["согласована · Жанна · ЧЧ:ММ", "ok"]})
    f = o["f"]
    eq("свой район согласован — кнопка «Согласовано»", f["own"], ["tecom", ["согласована · Олеся · ЧЧ:ММ", "ok"], ["Добавить позицию", "Согласовано"]])
    eq("чужой район: состояние видно — кто и когда согласовал, по Дубаю; ни «Согласовать», ни подвала, ни кнопки района",
       (f["bbay"]["raw"], f["bbay"]["line"][1], f["bbay"]["foot"], f["bbay"]["tog"], f["agree"]),
       (f"согласована · Жанна · {дубай(район(F['B_Олеся'], 'bbay')['review']['at'])}", "ok", [], False, []))
    eq("оператор чужого района поправил свою часть — окно подхватило само; без перемен — не перерисовывает",
       (f["poll"], f["same"]), ({"line": ["отредактирована · Жанна · ЧЧ:ММ", "ed"], "repaint": True}, 0))
    eq("свой район снят с заявки: строки состояния нет (там — кто снял), подвала нет, мимо кнопки не согласовать",
       o["off"], {"sel": "tecom", "line": ["", ""], "foot": [], "tog": "Вернуть в заявку", "agree": []})
    eq("свой согласованный район снят старшим: строки состояния и подвала нет, мимо кнопки согласование не снять",
       o["offs"], {"line": ["", ""], "foot": [], "tog": "Вернуть в заявку", "agree": []})
    c = o["c"]
    eq("общая заявка собрана: свой нетронутый район — «не согласована» и «Согласовать»",
       c["jvc"], ["jvc", ["не согласована", ""], ["Добавить позицию", "Согласовать"]])
    eq("свой согласованный — «Согласовано»; чужие — состояние без кнопок",
       (c["tecom"], c["bbay"], c["silicon"]),
       ([["согласована · Олеся · ЧЧ:ММ", "ok"], ["Добавить позицию", "Согласовано"]],
        [["отредактирована · Жанна · ЧЧ:ММ", "ed"], []], [["не согласована", ""], []]))
    s_ = o["s"]
    eq("старший оператор: начинает со «Все»; в любом открытом районе — обе кнопки, согласование района снимает и он",
       (s_["sel"], s_["foot"], s_["bbay"], s_["un"]),
       ("all", ["Добавить позицию"], [["согласована · Жанна · ЧЧ:ММ", "ok"], ["Добавить позицию", "Согласовано"]],
        [[A(False, "Савва", "bbay"), G("Савва")], ["Бизнес Бей — согласование снято"]]))
    eq("тест-режим: состояние видно, кнопок нет, мимо кнопки не согласовать",
       o["t"], {"line": ["не согласована", ""], "foot": [], "tog": False, "agree": []})
    old = o["old"]
    eq("сервер без состояний: строки нет, «Добавить позицию» одна, как раньше; согласование не уходит",
       (old["sel"], old["line"], old["foot"], old["agree"], old["edit"]),
       ("tecom", ["", ""], [ДОБ1], [], {"line": ["", ""], "foot": ["Добавить позицию"]}))
    eq("согласовано со страницы без имени — «согласована · время»", o["gx"], ["согласована · ЧЧ:ММ", "ok"])
    return o.get("wire") or {}


ЗВЕЗДА_JS = r"""
const fs = require('fs');
const {makeDocument} = require(process.argv[2]);
const src = fs.readFileSync(process.argv[3], 'utf8');
const S = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));
const out = {};
try{
  const need = (re, what) => { const m = src.match(re); if(!m) throw new Error('на странице нет: ' + what); return m[0]; };
  const fn = name => need(new RegExp('\\nfunction ' + name + '\\([^)]*\\)\\{[\\s\\S]*?\\n\\}\\n'), name);
  const line = name => need(new RegExp('\\nfunction ' + name + '\\([^)]*\\)\\{[^\\n]*\\}\\n'), name);
  // Значки, деньги и поставки здесь не проверяем: вместо них заглушки; всё остальное — код страницы.
  const page = [
    "var ORD = {d: null, fold: {}, open: '', q: '', view: ''}, ACC_SUP = null;",
    "function ocI(n){ return '<svg data-i=\"' + n + '\"></svg>'; }",
    "function fmt(n){ return String(n); }",
    "function _normRuleText(){ return ''; } function _noscanWord(){ return ''; }",
    line('escS'), fn('pluralize'), need(/\nfunction fmtQty\(n\)\{[^\n]*\n[^\n]*\}\n/, 'fmtQty'),
    line('_ordCap'), line('_ordNum'), need(/\nconst FOLD_MIN = \d+;/, 'FOLD_MIN'),
    fn('_utcDate'), need(/\nconst _hm = iso => \{[\s\S]*?\};\n/, '_hm'),
    fn('_ordParts'), fn('_ordPartsChips'), fn('_ordPartsWord'), fn('_ordPhase'), fn('_ordOpMark'), fn('_ordBuySrc'),
    fn('_ordOffBy'), fn('_ordInBy'), need(/\nconst ORD_REVIEW = \{[\s\S]*?\};\n/, 'ORD_REVIEW'), fn('_ordReviewStrip'),
    fn('_ordShiftStrip'), fn('_ordDistWait'), fn('_ordDistSub'), fn('_ordAskedText'),
    fn('_ordTasks'), fn('_ordReceipt'), fn('ordRow'), fn('_ordCellCalc'), fn('_ordStepper'), fn('_ordCodesLine'),
    fn('ordRowAll'), fn('ordDistricts'),
  ].join('\n');
  const api = new Function(page + '\nreturn {ORD, ordDistricts, _ordReviewStrip, _ordInBy};')();
  const T = el => el ? el.textContent.replace(/\s+/g, ' ').trim() : null;
  const dom = html => { const doc = makeDocument(); doc.body.innerHTML = html; return doc.body; };
  for(const [k, d] of Object.entries(S)){
    api.ORD.d = d; api.ORD.fold = {}; api.ORD.open = '';
    const box = dom(api.ordDistricts(d.all_rows || d.rows || [], d.districts || [], ''));
    out[k] = box.querySelectorAll('.oc-district').map(e => {
      const strips = e.children.filter(c => c.className.split(' ').includes('oc-receipt'));
      const rv = e.querySelector('.oc-review'), tools = e.querySelector('.oc-district-tools'), note = tools && tools.querySelector('span');
      return {d: e.dataset.d, cls: e.className.replace('oc-district', '').trim(),
        // полосы карточки по порядку: смена, состояние
        order: strips.map(c => c.className.split(' ').includes('oc-review') ? 'review' : c.className.split(' ').includes('oc-shift') ? 'shift' : 'other'),
        review: rv ? [T(rv.querySelector('.oc-receipt-label')), T(rv.querySelector('.oc-receipt-value')),
                      rv.className.replace('oc-receipt oc-review ', ''), rv.querySelector('svg').dataset.i] : null,
        note: note ? [T(note), note.className] : null,
        buttons: e.querySelectorAll('button').filter(b => !b.className.includes('oc-district-head')).map(T)}; });
    // раскрытая карточка: полоса состояния остаётся над строками
    const open = (d.districts || []).find(x => !x.wait && !x.off);
    if(open){ api.ORD.fold = {[open.id]: true};
      const b2 = dom(api.ordDistricts(d.all_rows || [], d.districts, ''));
      const card = b2.querySelector('.oc-district.is-open');
      out[k + '_open'] = card ? [card.dataset.d, !!card.querySelector('.oc-review'), card.querySelectorAll('.oc-product').length > 0,
                                 T(card.querySelector('.oc-district-tools span'))] : null; }
  }
  out.none = [api._ordReviewStrip(null), api._ordReviewStrip({}), api._ordReviewStrip({review: null}), api._ordReviewStrip({review: {state: 'чужое'}})];
  // подпись района в заявке: кого и когда называть
  out.inby = [null, {}, {review: null}, {review: {state: 'none', by: 'Олеся', at: '2026-12-12T02:42:00Z'}},
              {review: {state: 'чужое', by: 'Олеся', at: '2026-12-12T02:42:00Z'}},
              {review: {state: 'agreed', by: 'Олеся', at: '2026-12-12T02:42:00Z'}},
              {review: {state: 'edited', by: 'Жанна', at: '2026-12-12T02:47:31.123456+00:00'}},
              {review: {state: 'agreed', by: '', at: '2026-12-12T02:42:00Z'}},
              {review: {state: 'edited', by: 'Жанна', at: ''}}].map(x => api._ordInBy(x));
}catch(e){ out.error = String((e && e.stack) || e).slice(0, 900); }
console.log(JSON.stringify(out));
"""


def звезда(S):
    print("── STAR: состояние на каждой карточке района ──────────────────")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(S, f, ensure_ascii=False); путь = f.name
    try:
        o = T.узел(ЗВЕЗДА_JS, os.path.join(ROOT, "tools", "mini_dom.js"), os.path.join(ROOT, "owner", "index.html"), путь)
    finally:
        os.unlink(путь)
    eq("страница исполняется", o.get("error"), None)
    if o.get("error"):
        return
    к = lambda имя, oid: next(x for x in o[имя] if x["d"] == oid)
    час = lambda имя, oid: дубай(район(S[имя], oid)["review"]["at"])
    НЕТ_ = ["Не согласована", None, "oc-review-none", "clock-3"]
    eq("никто не закрылся — полос состояния нет ни на одной карточке", [x["review"] for x in o["W"]], [None] * 5)
    eq("район закрыл смену: на его карточке под полосой смены — «Не согласована», без времени; у районов, чья смена идёт, полосы нет",
       ([(x["d"], x["order"], x["review"]) for x in o["N"]]),
       [("tecom", ["shift", "review"], НЕТ_)] + [(x, [], None) for x in ("jvc", "bbay", "silicon", "alguses")])
    eq("оператор согласовал: «Согласована · Имя» и время согласования по Дубаю, зелёная",
       к("G", "tecom")["review"], ["Согласована · Олеся", час("G", "tecom"), "oc-review-agreed", "circle-check"])
    eq("оператор поправил: «Отредактирована · Имя» и время последней правки по Дубаю, золотая, значок — карандаш",
       к("E", "tecom")["review"], ["Отредактирована · Олеся", час("E", "tecom"), "oc-review-edited", "pencil"])
    eq("закрыты двое: у каждого района своё состояние и свой оператор",
       [(x["d"], x["review"][:1] + x["review"][2:] if x["review"] else None) for x in o["BE"]],
       [("bbay", ["Отредактирована · Жанна", "oc-review-edited", "pencil"]), ("tecom", ["Согласована · Олеся", "oc-review-agreed", "circle-check"]),
        ("jvc", None), ("silicon", None), ("alguses", None)])
    # Владелец, 12 дек 2026, по снимку страницы: «напиши не "не везем сюда" а "отменить"» и «на тех которые не
    # везем сюда тоже указывай оператора с временем» — у района в заявке кнопка зовётся «Отменить», а слева от
    # неё, как у снятого района, стоит оператор и время: кто согласовал часть или правил её последним.
    eq("район в заявке: кнопка — «Отменить»; слева от неё оператор и время — у отредактированной части последняя правка, у согласованной — согласование",
       ([x["note"] for x in o["BE"][:2]], [x["buttons"] for x in o["BE"][:2]]),
       ([["Оператор Жанна · " + час("BE", "bbay"), ""], ["Оператор Олеся · " + час("BE", "tecom"), ""]], [["Отменить"]] * 2))
    eq("оператор согласовал — слева от «Отменить» он и время согласования",
       (к("G", "tecom")["note"], к("G", "tecom")["buttons"]), (["Оператор Олеся · " + час("G", "tecom"), ""], ["Отменить"]))
    eq("оператор поправил — слева от «Отменить» он и время последней правки",
       (к("E", "tecom")["note"], к("E", "tecom")["buttons"]), (["Оператор Олеся · " + час("E", "tecom"), ""], ["Отменить"]))
    eq("район оператор не трогал («Не согласована») — слева от «Отменить» пусто: назвать некого",
       (к("N", "tecom")["note"], к("N", "tecom")["buttons"]), (["", ""], ["Отменить"]))
    eq("у района, чья смена идёт, — ни подписи, ни кнопки",
       [(x["d"], x["note"], x["buttons"]) for x in o["N"][1:]], [(x, None, []) for x in ("jvc", "bbay", "silicon", "alguses")])
    eq("раскрытая карточка: полоса состояния на месте, над строками; слева от кнопки остаётся оператор района",
       o["BE_open"], ["bbay", True, True, "Оператор Жанна · " + час("BE", "bbay")])
    eq("раскрытая карточка района, который оператор не трогал: слева от кнопки — «Запрошенные количества»",
       o["N_open"], ["tecom", True, True, "Запрошенные количества"])
    eq("район снят оператором: карточка выключена, полоса — «Отредактирована · Имя», слева от кнопки — кто снял",
       (к("OFF", "tecom")["cls"], к("OFF", "tecom")["review"][:1] + к("OFF", "tecom")["review"][2:], re.sub(r"\d\d:\d\d", "ЧЧ:ММ", к("OFF", "tecom")["note"][0]),
        к("OFF", "tecom")["buttons"]),
       ("is-off", ["Отредактирована · Олеся", "oc-review-edited", "pencil"], "Оператор Олеся · ЧЧ:ММ", ["Вернуть в заявку"]))
    eq("согласованный район снят старшим: полоса — «Согласована · Имя», слева — «На этот день»",
       (к("OFFS", "tecom")["cls"], к("OFFS", "tecom")["review"][0], к("OFFS", "tecom")["note"][0]), ("is-off", "Согласована · Олеся", "На этот день"))
    eq("общая заявка собрана: полоса состояния на каждой из пяти карточек, полос смены нет",
       [(x["d"], x["order"], x["review"][0]) for x in o["C"]],
       [("jvc", ["review"], "Не согласована"), ("bbay", ["review"], "Отредактирована · Жанна"), ("silicon", ["review"], "Не согласована"),
        ("alguses", ["review"], "Не согласована"), ("tecom", ["review"], "Согласована · Олеся")])
    eq("согласовано со страницы без имени — «Согласована · оператор»", к("GX", "tecom")["review"][0], "Согласована · оператор")
    eq("а слева от «Отменить» — «Оператор · время», как у района, снятого без имени", к("GX", "tecom")["note"], ["Оператор · " + час("GX", "tecom"), ""])
    eq("общая заявка собрана: подпись оператора — у тех районов, чьи операторы согласовали или правили; кнопка у всех «Отменить»",
       ([(x["d"], x["note"][0]) for x in o["C"]], [x["buttons"] for x in o["C"]]),
       ([("jvc", ""), ("bbay", "Оператор Жанна · " + час("C", "bbay")), ("silicon", ""), ("alguses", ""),
         ("tecom", "Оператор Олеся · " + час("C", "tecom"))], [["Отменить"]] * 5))
    eq("ответ сервера без состояний (заявка старше правила): полос нет, карточки как были",
       ([x["review"] for x in o["OLD"]], [x["order"] for x in o["OLD"][:2]]), ([None] * 5, [["shift"], ["shift"]]))
    eq("нет района, нет состояния, чужое слово — полосы нет", o["none"], ["", "", "", ""])
    eq("подпись района в заявке: нет района, нет состояния, «не согласована», чужое слово — пусто; согласована и отредактирована — оператор и время по Дубаю; без имени — «Оператор · время»; без времени — одно имя",
       o["inby"], ["", "", "", "", "", "Оператор Олеся · 06:42", "Оператор Жанна · 06:47", "Оператор · 06:42", "Оператор Жанна"])
    html = open(os.path.join(ROOT, "owner", "index.html"), encoding="utf-8").read()
    тик = re.search(r"async function ordLiveTick\(\)\{[\s\S]*?\n\}\n", html)
    eq("открытая страница сама замечает согласование и правку района: опрос сверяет состояние и его время",
       bool(тик and "(y.review || {}).state || '', (y.review || {}).at || ''" in тик.group(0)), True)
    eq("полоса стоит под полосой смены, над приёмкой", html.count("${parts ? _ordShiftStrip(x) : ''}${_ordReviewStrip(x)}${rc ? rc.html : ''}"), 1)
    eq("три вида полосы — своими красками; прежней подписи «Правка» и её стиля нет",
       ([html.count(f"#ambar-order-completed .oc-receipt.oc-review-{k}{{background:") for k in ("edited", "none")],
        html.count("#ambar-order-completed .oc-review-agreed .oc-receipt-label{color:"),
        [w for w in ("_ordDistOp", ".oc-district-tools .is-op", "'Правка'") if w in html]), ([1, 1], 1, []))
    eq("кнопка района в заявке на странице одна и зовётся «Отменить»; прежнего названия на странице нет",
       (html.count("""<button type="button" onclick="ordDistOff('${x.id}', true)">Отменить</button>"""), html.count("ordDistOff('${x.id}', true)"),
        "Не везём сюда" in html), (1, 1, False))
    eq("подпись района в заявке стоит слева от кнопки, там же, где «Запрошенные количества», и тем же видом, что у снятого района",
       (html.count("`<span>${escS(_ordInBy(x) || (open ? 'Запрошенные количества' : ''))}</span><button"),
        html.count("? `<span>${escS(_ordOffBy(x))}</span><button")), (1, 1))
    eq("имя функции на странице одно", [len(re.findall(r"\nfunction " + f + r"\(", html)) for f in ("_ordReviewStrip", "_ordInBy")], [1, 1])
    новое = "".join(re.findall(r"\nfunction (?:_ordReviewStrip|_ordInBy)\([\s\S]*?\n\}\n", html)) + need_const(html)
    eq("без эмодзи, без кнопок и ссылок: полоса только показывает", (re.findall(r"[\U0001F000-\U0001FAFF☀-➿⬀-⯿]", новое),
                                                                    [w for w in ("<a ", "<button", "onclick") if w in новое]), ([], []))


def need_const(html):
    m = re.search(r"\nconst ORD_REVIEW = \{[\s\S]*?\};\n", html)
    return m.group(0) if m else ""


async def обратно(wire):
    print("── обратно: запросы окна принимает настоящий сервер ───────────")
    await T.завести("ambar_op_order_review_wire")
    for oid in ("tecom", "bbay"):
        await смена("close", oid)
    eq("окно прислало оба вида запросов по адресу ручки", (sorted(wire), [wire[k][0] for k in sorted(wire)]),
       (["agree_off", "agree_on"], [АДРЕС] * 2))
    if sorted(wire) != ["agree_off", "agree_on"]:
        return
    eq("в теле — день, район, само состояние и имя", [sorted(wire[k][1]) for k in sorted(wire)], [["as", "day", "district", "on"]] * 2)
    st, r = await оп(OP.handle_op_order_agree, wire["agree_on"][1])
    eq("«согласовать» принято: район согласован тем, кто за планшетом", (st, r.get("on"), сост(await у_старшего(), "tecom")),
       (200, True, ("agreed", "Олеся", 0, "Олеся")))
    st, r = await оп(OP.handle_op_order_agree, {**wire["agree_on"][1], "as": "Жанна"}, "Жанна")
    eq("тот же запрос под именем оператора другого района — отказ", (st, r.get("error")), (403, "not_yours"))
    st, r = await оп(OP.handle_op_order_agree, wire["agree_off"][1])
    eq("«снять» принято", (st, r.get("on"), сост(await у_старшего(), "tecom")), (200, False, ("none", "", 0, None)))
    await смена("reopen", "tecom")
    было = await след()
    st, r = await оп(OP.handle_op_order_agree, wire["agree_on"][1])
    eq("район открыли заново — тот же запрос сервер не принимает, в базе ничего", (st, r.get("error"), await след() == было), (409, "shift_open", True))


def статика():
    print("── страница оператора ─────────────────────────────────────────")
    js = open(os.path.join(ROOT, "operator", "order.js"), encoding="utf-8").read()
    eq("окно ходит в ручку согласования", js.count("'" + АДРЕС + "'"), 1)
    eq("шлёт само состояние, а не «переключи»", "body: {day, district: x.id, on, as: me()}" in js, True)
    eq("пара кнопок подвала — одного размера: обе тянутся, рамка в размер не идёт",
       (".ozv-ft .ozv-btn{flex:1;min-width:0;height:48px;font-size:14.5px;border-radius:14px;border:0}" in js,
        ".ozv-ft{" in js and "gap:8px" in js[js.index(".ozv-ft{"):js.index(".ozv-ft{") + 200]), (True, True))
    eq("кнопки сплошные: нажатая «Согласовано» залита, полупрозрачных заливок у подвала нет",
       (".ozv-btn.done{border:0;background:var(--up);color:#0c1a12}" in js,
        re.findall(r"\.ozv-ft[^{}]*\{[^}]*rgba\([^}]*\}", js)), (True, []))
    # На стенде при ширине 320 строка состояния рядом с кнопкой района не вставала: время уходило
    # под многоточие («согласована · Олеся · …»). Раскладку малый DOM не считает — сторожим правило.
    eq("строка состояния — своей строкой во всю ширину полосы района, под названием и кнопкой",
       (".ozv-db{display:flex;flex-wrap:wrap;" in js, ".ozv-db em{flex:0 0 100%;min-width:0;" in js,
        "</button>` : ''}<em id=\"ozvBarRev\" class=\"${rc}\">${esc(rt)}</em></div>`;" in js,
        "<i id=\"ozvBarSub\">${esc(barSub(x))}</i></div>" in js), (True, True, True, True))
    кусок = js[js.index("function footHtml"):js.index("function paint(){")] + js[js.index("async function agree"):js.index("// ── загрузка")]
    eq("без эмодзи и без поясняющих строк", (re.findall(r"[\U0001F000-\U0001FAFF☀-➿⬀-⯿]", js), "<p" in кусок), ([], False))
    стр = open(os.path.join(ROOT, "operator", "index.html"), encoding="utf-8").read()
    v = re.search(r'<script src="order\.js\?v=(\d+)"', стр)
    eq("панель подключает новый файл окна, а не оставшийся в телефоне", bool(v and int(v.group(1)) >= 9), True)


async def main():
    await сервер()
    await прежние()
    await база()
    охрана()
    F, S = await состояния()
    wire = окно(F, S)
    звезда(S)
    await обратно(wire)
    статика()
    print("\nИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
