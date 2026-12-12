"""Заявка магазину открывается операторам по районам (владелец, 12 дек 2026:
«я так понимаю, что заявка, она появляется только тогда, когда закрыли все
районы, правильно? … Пусть общая заявка в само приложение, которая
автоматически собирается, эту логику давай сейчас не трогать, которая в бот
отправляется после того, как все районы закрыли. Тем не менее … даже просто вот
один район закрыл кто-то, допустим, условно говоря, теком закрылся район,
открывай тогда заявку хотя бы частично на теком, чтобы оператор с текома уже
мог редактировать свою часть. Потом бизнес-бэй закрылся, он может редактировать
свою часть и так далее. И очень грамотно, интуитивно, понятно отображай это в
нашей сейчас заявке. Вот, точнее, в заявке в боте star … чтобы не ждать, пока
последний район закроет смену … чтобы каждый оператор мог свой район отдельно
редактировать, когда его закроют. То есть, чтобы каждый отвечал за свой район»).

Сервер — mongomock + настоящие operator_routes, stock_routes, shift_end и
supply_routes: смены районов закрывают и открывают заново настоящими ручками
панели оператора, последний закрывшийся район собирает общую заявку настоящим
shift_end.on_all_closed (сообщение и файл в бот — подменены и записаны, в
телеграм не уходит ничего). Окно — настоящий operator/order.js в node на малом
DOM (tools/mini_dom.js), заявка для него — ответы настоящей ручки в каждом
состоянии. STAR — настоящие функции страницы owner/index.html в node. Люди
выдуманы, районы настоящие. Обвязка (состав, полка, запросы) — общая с
tools/test_op_order_tool.py. Проверяем:

  • ни один район не закрыл смену — заявки для оператора нет, как и раньше;
  • район закрыл смену — его часть открыта: заявка «собирается по районам»,
    в ней числа только закрывшихся; общая заявка при этом не собрана, в бот
    ничего не ушло;
  • правит район тот, чей он (то же правило, что у закрытия смены): свой
    открытый — да; свой, чья смена идёт, — 409 shift_open; чужой — 403
    not_yours; старший оператор — любой открытый; без имени и с чужим именем —
    отказ; отказы в базе следа не оставляют;
  • «Не везём сюда» и «Вернуть расчёт» — по тому же правилу; сброс оператора
    снимает правки только его открытых районов;
  • у района видно, кто и когда его правил (отметка по районам);
  • район открыли заново до сбора — его часть закрылась, правки лежат и
    возвращаются с повторным закрытием;
  • закрылся последний — общая заявка собрана как раньше: основа — расчёт от
    склада без единой правки (совпадает с контрольной базой, где никто ничего
    не правил), одно сообщение и один файл в бот; ранние правки и снятый район
    стоят в собранной заявке и в файле;
  • после сбора правило «свой район» остаётся; район открыли заново после
    сбора — заявка остаётся собранной и открытой;
  • на следующие сутки первая закрытая смена открывает новую заявку, вчерашняя
    для операторов закрыта;
  • окно: открывается на своём районе, плитки «смена идёт» не нажимаются,
    чужой открытый район виден числами без счётчиков и подписан оператором,
    «Убрать из заявки» и «Вернуть расчёт» — только про свои клетки, опрос
    подхватывает закрывшийся и открытый заново район, старший начинает с
    «Все», ответ прежнего сервера правится как раньше;
  • STAR: «Собирается по районам · Смену закрыли N из M районов», коды районов
    под состоянием, закрывшиеся районы первыми с полосой «Смена закрыта · кто ·
    когда» (кто правил свою часть — с 12 дек полосой состояния района, её
    сторожит tools/test_op_order_review.py), остальные — в одну строку «Смена
    идёт»; пока собирается, отправки в магазин на странице нет.

    python3 tools/test_op_order_parts.py
"""
import asyncio, io, json, os, re, sys, tempfile
from datetime import date
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import test_op_order_tool as T                                     # noqa: E402  (гасит токены до импорта сервера)
from aiohttp.test_utils import make_mocked_request                 # noqa: E402

db, SR, OP, SUP = T.db, T.SR, T.OP, T.SUP
import shift_end, shift_recon, owner_routes                        # noqa: E402
from config_offices import OFFICE_IDS, OFFICE_CODES               # noqa: E402

FAIL = T.FAIL
eq, оп, ст = T.eq, T.оп, T.ст
у_старшего, у_оператора, строка, район, хроника, след = (T.у_старшего, T.у_оператора, T.строка, T.район,
                                                         T.хроника, T.след)
ДЕНЬ, ЗАКУП, ПОСЛЕ = T.ДЕНЬ, T.ЗАКУП, T.ПОСЛЕ
ВЕЗДЕ, ОДИН, ПИВО, НЕТ = T.ВЕЗДЕ, T.ОДИН, T.ПИВО, T.НЕТ
ЧЕЙ = T.ЧЕЙ
ЖДУТ = lambda *закрыты: [o for o in OFFICE_IDS if o not in закрыты]

# Смены закрывают настоящей ручкой: сутки — ДЕНЬ, день отработан, сверки нет.
СУТКИ = {"d": ДЕНЬ}
OP._biz_date = lambda dt: date.fromisoformat(СУТКИ["d"])
OP._hours_in = lambda day: 20.0
shift_recon.district_problems = lambda *a, **k: asyncio.sleep(0, [])

# В бот не уходит ничего: сообщение и файл записываем.
БОТ = {"notify": [], "docs": []}
async def _notify(key, text, *a, **k): БОТ["notify"].append((key, text))
async def _ids(): return [777]
async def _send(uid, raw, name, caption): БОТ["docs"].append((uid, raw, name, caption)); return True, ""
owner_routes.notify_owners = _notify
db.get_all_manager_ids = _ids
SUP._send_doc = _send


async def смена(что, oid, кто=None):
    """Закрыть (close) или открыть заново (reopen) смену района — ручкой панели оператора."""
    r = make_mocked_request("POST", "/api/operator/shift/" + что)
    r["op_id"] = 501; r["op_user"] = {"id": 501}; r["op_test"] = False
    r._read_bytes = json.dumps({"district": oid, "as": кто or ЧЕЙ[oid]}).encode()
    resp = await T.голый(OP.handle_shift_close if что == "close" else OP.handle_shift_reopen)(r)
    return resp.status, json.loads(resp.text)


def клетки(d, pid):
    return {o: (c["need"], c["calc"], bool(c.get("wait"))) for o, c in строка(d, pid)["cells"].items()}


async def у_старшего_за(день):
    """Заявка названного дня — как её спрашивает STAR (?day=)."""
    r = make_mocked_request("GET", "/api/owner/stock/order?day=" + день)
    r["owner_id"] = 1; r["owner_user"] = {"id": 1}
    resp = await T.голый(SR.handle_order)(r)
    return json.loads(resp.text)


async def правка(кто, pid, oid, qty, день=None, тест=False):
    st, r = await оп(OP.handle_op_order_edit, {"day": день or ДЕНЬ, "id": pid, "district": oid, "qty": str(qty),
                                               **({"as": кто} if кто else {})}, кто or "", тест)
    return (st, r.get("error")) if st != 200 else (st, r["row"]["cells"][oid]["need"])


async def сервер():
    cat = await T.завести("ambar_op_order_parts")
    БОТ["notify"].clear(); БОТ["docs"].clear()
    имя = lambda p: cat[p]["name"]

    print("── ни один район смену не закрыл ──────────────────────────────")
    eq("собирать нечего", (await SR.order_asm(), await SR.order_now()),
       ({}, {"day": "", "buy_day": "", "live": False, "parts": False, "ready": list(OFFICE_IDS)}))
    v = await у_оператора()
    eq("оператору заявки нет, править нечего", (v.get("wait"), v.get("can_edit"), v.get("can"), v.get("mine")),
       (True, False, [], ["jvc", "tecom"]))
    s = await у_старшего()
    eq("у старшего — предварительный расчёт всех районов, как раньше",
       (s["phase"], s.get("parts"), s["frozen"], s["total_qty"], [x.get("wait") for x in s["districts"]]),
       ("draft", None, False, 55, [None] * 5))

    print("── Тиком закрыл смену: его часть открыта ──────────────────────")
    st, r = await смена("close", "tecom")
    eq("смена Тикома закрыта настоящей ручкой, остальные работают", (st, r.get("ok"), r.get("all_closed")), (200, True, False))
    asm = await SR.order_asm()
    eq("заявка собирается по районам: закрыт один, кем — записано",
       (asm.get("day"), asm.get("buy_day"), sorted(asm.get("closed") or {}), (asm.get("closed") or {}).get("tecom", {}).get("by")),
       (ДЕНЬ, ЗАКУП, ["tecom"], "Олеся"))
    eq("правят её: день смены, закупка завтра, открыт Тиком",
       await SR.order_now(), {"day": ДЕНЬ, "buy_day": ЗАКУП, "live": True, "parts": True, "ready": ["tecom"]})
    eq("общая заявка не собрана, в бот ничего не ушло",
       (bool(await db.zayavka_freeze_get(ДЕНЬ)), await db._db.zayavki.count_documents({}), БОТ["notify"], БОТ["docs"]),
       (False, 0, [], []))
    st, v = await оп(OP.handle_op_order)
    eq("оператор Тикома читает заявку и может править свой открытый район",
       (st, v.get("wait"), v.get("can_edit"), v.get("day"), v.get("buy_day"), v.get("mine"), v.get("can")),
       (200, False, True, ДЕНЬ, ЗАКУП, ["jvc", "tecom"], ["tecom"]))
    eq("в ответе сказано, кто закрылся, а кто работает", v.get("parts"), {"ready": ["tecom"], "wait": ЖДУТ("tecom")})
    x = район(v, "tecom")
    eq("у закрывшегося района — кто и когда закрыл смену",
       (x.get("wait"), x.get("closed_by"), bool(re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d", x.get("closed_at") or ""))),
       (False, "Олеся", True))
    eq("у остальных — «смена идёт», времени нет",
       [(y["id"], y.get("wait"), y.get("closed_by"), y.get("closed_at")) for y in v["districts"] if y["id"] != "tecom"],
       [(o, True, "", "") for o in ЖДУТ("tecom")])
    eq("у каждого района — оператор, который за него отвечает", {y["id"]: y.get("operator") for y in v["districts"]}, ЧЕЙ)
    eq("в клетках: у Тикома число, у остальных ноль и «смена идёт», расчёт при этом виден",
       клетки(v, ВЕЗДЕ), {**{o: (0, 10, True) for o in ЖДУТ("tecom")}, "tecom": (10, 10, False)})
    eq("в заявке только то, что просит закрывшийся район",
       ([(r_["id"], r_["need_total"], r_["calc_total"]) for r_ in v["rows"]], v["total_qty"]), ([(ВЕЗДЕ, 10, 10)], 10))
    eq("позиции районов, чья смена идёт, в заявку не идут, а в каталоге стоят",
       (строка(v, ОДИН)["need_total"], строка(v, ПИВО)["need_total"], len(v["all_rows"]) > 100), (0, 0, True))
    s = await у_старшего()
    eq("у старшего та же заявка: собирается, не собрана, поставки нет",
       (s.get("parts"), s["frozen"], s.get("supply"), s["day"], s["buy_day"], s["total_qty"],
        клетки(s, ВЕЗДЕ) == клетки(v, ВЕЗДЕ), [y.get("wait") for y in s["districts"]]),
       ({"ready": ["tecom"], "wait": ЖДУТ("tecom")}, False, None, ДЕНЬ, ЗАКУП, 10, True, [True, True, True, True, False]))
    eq("другой районный оператор: его район работает — править ему нечего",
       [(await у_оператора("Жанна")).get(k) for k in ("wait", "can_edit", "mine", "can")], [False, True, ["bbay"], []])
    eq("старший оператор: его районы — все, править можно открытый",
       [(await у_оператора("Савва")).get(k) for k in ("mine", "can")], [[x["district"] for x in T.СОСТАВ], ["tecom"]])
    eq("тест-режим: видно, править нельзя — и «Тесту», у которого районы все",
       ([(await у_оператора(тест=True)).get(k) for k in ("wait", "can_edit", "can")],
        [(await у_оператора(OP.TEST_PERSON, тест=True)).get(k) for k in ("wait", "can_edit", "mine", "can")]),
       ([False, False, []], [False, False, [x["district"] for x in T.СОСТАВ], []]))

    print("── кто что правит ─────────────────────────────────────────────")
    eq("свой открытый район — правится", await правка("Олеся", ВЕЗДЕ, "tecom", 12), (200, 12))
    было = await след()
    for что, дали, ждём in (
            ("свой район, чья смена идёт", await правка("Олеся", ВЕЗДЕ, "jvc", 12), (409, "shift_open")),
            ("чужой район, смена идёт", await правка("Олеся", ВЕЗДЕ, "bbay", 12), (403, "not_yours")),
            ("чужой открытый район", await правка("Жанна", ВЕЗДЕ, "tecom", 3), (403, "not_yours")),
            ("свой район другого оператора, смена идёт", await правка("Жанна", ВЕЗДЕ, "bbay", 3), (409, "shift_open")),
            ("старший оператор, смена района идёт", await правка("Савва", ВЕЗДЕ, "bbay", 3), (409, "shift_open")),
            ("имя не из списка", await правка("Прохожий", ВЕЗДЕ, "tecom", 3), (403, "not_yours")),
            ("водитель вместо оператора", await правка("Виктор", ВЕЗДЕ, "tecom", 3), (403, "not_yours")),
            ("без имени", await правка("", ВЕЗДЕ, "tecom", 3), (403, "not_yours")),
            ("день не тот", await правка("Олеся", ВЕЗДЕ, "tecom", 3, день="2026-12-10"), (409, "order_closed")),
            ("тест-режим", await правка("Олеся", ВЕЗДЕ, "tecom", 3, тест=True), (403, "test_mode"))):
        eq(f"отказ: {что}", дали, ждём)
    for что, h, body, кто, ждём in (
            ("снять чужой район", OP.handle_op_order_district, {"district": "tecom", "off": True}, "Жанна", (403, "not_yours")),
            ("снять свой район, чья смена идёт", OP.handle_op_order_district, {"district": "jvc", "off": True}, "Олеся", (409, "shift_open")),
            ("снять район без имени", OP.handle_op_order_district, {"district": "tecom", "off": True}, "", (403, "not_yours")),
            ("сброс: свои районы ещё работают", OP.handle_op_order_reset, {"id": ВЕЗДЕ}, "Жанна", (409, "shift_open")),
            ("сброс всей заявки: свои районы ещё работают", OP.handle_op_order_reset, {}, "Мирон", (409, "shift_open")),
            ("сброс: имя не из списка", OP.handle_op_order_reset, {"id": ВЕЗДЕ}, "Прохожий", (403, "not_yours")),
            ("сброс без имени", OP.handle_op_order_reset, {"id": ВЕЗДЕ}, "", (403, "not_yours"))):
        st, r = await оп(h, {"day": ДЕНЬ, **body, **({"as": кто} if кто else {})}, кто)
        eq(f"отказ: {что}", (st, r.get("error")), ждём)
    eq("ни один отказ до базы не дошёл", await след(), было)
    eq("старший оператор правит открытый район", await правка("Савва", ВЕЗДЕ, "tecom", 11), (200, 11))
    s = await у_старшего()
    eq("отметка заявки «правил оператор» — последний и счёт", ((s.get("op_edit") or {}).get("by"), (s.get("op_edit") or {}).get("n")), ("Савва", 2))
    eq("у района — кто и когда его правил; у остальных отметки нет",
       [(y["id"], (y.get("op_edit") or {}).get("by"), (y.get("op_edit") or {}).get("n"),
         bool((y.get("op_edit") or {}).get("at"))) for y in s["districts"]],
       [(o, None, None, False) for o in ЖДУТ("tecom")] + [("tecom", "Савва", 2, True)])
    eq("то же видит оператор", (район(await у_оператора(), "tecom").get("op_edit") or {}).get("by"), "Савва")
    eq("в базе отметка лежит по районам", sorted(await db.zayavka_op_d(ДЕНЬ)), ["tecom"])
    eq("в хронологии — кто, район и число", (await хроника("order_edit"))[-2:],
       [("order_edit", "tecom", "Олеся · оператор", имя(ВЕЗДЕ) + " · 12"), ("order_edit", "tecom", "Савва · оператор", имя(ВЕЗДЕ) + " · 11")])

    print("── добавить, снять район, вернуть расчёт — в своём районе ─────")
    eq("позиция, которой в заявке не было, добавлена в свой район", await правка("Олеся", НЕТ, "tecom", 4), (200, 4))
    v = await у_оператора()
    eq("она в заявке, итог вырос", ([r_["id"] for r_ in v["rows"]], v["total_qty"]), ([ВЕЗДЕ, НЕТ], 15))
    st, r = await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": "tecom", "off": True, "as": "Олеся"})
    x = район(await у_старшего(), "tecom")
    eq("«Не везём сюда» в своём открытом районе: у старшего район выключен оператором",
       (st, r.get("off"), x["off"], (x["off_by"] or {}).get("by"), (x["off_by"] or {}).get("op"), x.get("wait"),
        (await у_старшего())["total_qty"]), (200, ["tecom"], True, "Олеся", True, False, 0))
    st, r = await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": "tecom", "off": False, "as": "Олеся"})
    eq("вернул", (st, r.get("off"), (await у_старшего())["total_qty"]), (200, [], 15))
    # Старший в STAR правит и район, чья смена идёт: его ручку никто не закрывал.
    st, r = await ст(SR.handle_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "jvc", "qty": "7", "as": "Тест-старший"})
    eq("правка старшего в районе, чья смена идёт, принята и ждёт района: в клетке пока ноль",
       (st, клетки(await у_старшего(), ВЕЗДЕ)["jvc"], строка(await у_старшего(), ВЕЗДЕ)["cells"]["jvc"]["fix"]), (200, (0, 10, True), 7))
    st, r = await оп(OP.handle_op_order_reset, {"day": ДЕНЬ, "id": ВЕЗДЕ, "as": "Олеся"})
    правки = await db.zayavka_edits(ДЕНЬ)
    eq("«Вернуть расчёт» оператора снял правку его открытого района — и только её",
       (st, клетки(await у_старшего(), ВЕЗДЕ)["tecom"], правки.get(ВЕЗДЕ), правки.get(НЕТ)), (200, (10, 10, False), {"jvc": 7}, {"tecom": 4}))
    eq("в хронологии сброса — чей район", (await хроника("order_reset"))[-1], ("order_reset", "", "Олеся · оператор", имя(ВЕЗДЕ) + " · B5"))

    print("── закрылся Бизнес Бей ────────────────────────────────────────")
    st, r = await смена("close", "bbay")
    eq("второй район закрыт, заявка всё ещё собирается",
       (st, r.get("all_closed"), await SR.order_now(), bool(await db.zayavka_freeze_get(ДЕНЬ)), БОТ["notify"], БОТ["docs"]),
       (200, False, {"day": ДЕНЬ, "buy_day": ЗАКУП, "live": True, "parts": True, "ready": ["bbay", "tecom"]}, False, [], []))
    eq("его оператор правит свою часть, чужой — нет",
       (await правка("Жанна", ПИВО, "bbay", 5), await правка("Олеся", ПИВО, "bbay", 9), (await у_оператора("Жанна")).get("can")),
       ((200, 5), (403, "not_yours"), ["bbay"]))
    v = await у_оператора()
    eq("в заявке два района: 10 + 5 в Бизнес Бей, 10 + 4 в Тикоме",
       (v["total_qty"], v["parts"], клетки(v, ВЕЗДЕ)["bbay"], клетки(v, ПИВО)["bbay"]),
       (29, {"ready": ["bbay", "tecom"], "wait": ЖДУТ("bbay", "tecom")}, (10, 10, False), (5, 2, False)))

    print("── район открыли заново до сбора ──────────────────────────────")
    st, r = await смена("reopen", "tecom")
    v = await у_оператора()
    eq("Тиком открыт заново: его часть закрылась, в заявке один район",
       (st, r.get("ok"), (await SR.order_now())["ready"], v.get("can"), v["total_qty"], клетки(v, НЕТ)["tecom"], район(v, "tecom").get("wait")),
       (200, True, ["bbay"], [], 15, (0, 0, True), True))
    eq("править её нельзя", await правка("Олеся", ВЕЗДЕ, "tecom", 9), (409, "shift_open"))
    eq("а что успели поправить — лежит на месте", ((await db.zayavka_edits(ДЕНЬ)).get(НЕТ), строка(v, НЕТ)["cells"]["tecom"]["fix"]), ({"tecom": 4}, 4))
    eq("о повторном открытии до сбора старшим не пишется: заявки ещё нет", БОТ["notify"], [])
    st, r = await смена("close", "tecom")
    v = await у_оператора()
    eq("закрыли снова — часть открыта, правки вернулись", (st, (await SR.order_now())["ready"], v.get("can"), клетки(v, НЕТ)["tecom"], v["total_qty"]),
       (200, ["bbay", "tecom"], ["tecom"], (4, 0, False), 29))

    print("── закрылся последний: общая заявка собирается, как раньше ────")
    for oid in ("jvc", "silicon"):
        st, r = await смена("close", oid)
        eq(f"{OFFICE_CODES[oid]} закрыт — ждём остальных, в бот ничего",
           (st, r.get("all_closed"), bool(await db.zayavka_freeze_get(ДЕНЬ)), len(БОТ["notify"]), len(БОТ["docs"])), (200, False, False, 0, 0))
    eq("правка старшего дождалась района: клетка JVC теперь с его числом", клетки(await у_старшего(), ВЕЗДЕ)["jvc"], (7, 10, False))
    st, r = await смена("close", "alguses")
    снимок = await db.zayavka_freeze_get(ДЕНЬ)
    основа = снимок.get("base") or {}
    eq("последний район закрыт — заявка собрана на завтра", (st, r.get("all_closed"), снимок.get("buy_day"), await SR.order_asm(),
                                                    await SR.order_now()),
       (200, True, ЗАКУП, {}, {"day": ДЕНЬ, "buy_day": ЗАКУП, "live": True, "parts": False, "ready": list(OFFICE_IDS)}))
    eq("основа заявки — расчёт от склада, ни одной правки в ней нет",
       ({o: основа[ВЕЗДЕ][o]["calc"] for o in OFFICE_IDS}, основа[ОДИН]["jvc"]["calc"], основа[ПИВО]["bbay"]["calc"], НЕТ in основа
        and any(c.get("calc") for c in основа[НЕТ].values())),
       ({o: 10 for o in OFFICE_IDS}, 3, 2, False))
    eq("в бот — одно сообщение о закрытой смене с собранной заявкой и один файл",
       ([k for k, _ in БОТ["notify"]], ["Заявка собрана" in t for _, t in БОТ["notify"]],
        [(uid, caption) for uid, _, _, caption in БОТ["docs"]]),
       (["shift.closed"], [True], [(777, "Заявка в магазин · " + ЗАКУП)]))
    s = await у_старшего()
    eq("собранная заявка = основа + то, что поправили раньше, по районам",
       (s.get("parts"), s["frozen"], s["phase"], s["total_qty"], клетки(s, ВЕЗДЕ), клетки(s, ПИВО)["bbay"], клетки(s, НЕТ)["tecom"],
        [y.get("wait") for y in s["districts"]]),
       (None, True, "asked", 59, {"jvc": (7, 10, False), "bbay": (10, 10, False), "silicon": (10, 10, False),
                                  "alguses": (10, 10, False), "tecom": (10, 10, False)}, (5, 2, False), (4, 0, False), [None] * 5))
    eq("сообщение называет тот же итог", "59 бутылок" in БОТ["notify"][0][1], True)
    from openpyxl import load_workbook
    ws = load_workbook(io.BytesIO(БОТ["docs"][0][1])).active
    листы = [[c.value for c in row] for row in ws.iter_rows()]
    шапка = next(r_ for r_ in листы if "№" in r_)
    кол = {o: next(i for i, t in enumerate(шапка) if t and str(t).startswith(OFFICE_CODES[o] + " ")) for o in OFFICE_IDS}
    в_файле = lambda p, o: next((r_[кол[o]] for r_ in листы if имя(p) in r_), "нет строки")
    eq("в файле для бота — ранние правки операторов и старшего",
       (в_файле(ВЕЗДЕ, "jvc"), в_файле(ВЕЗДЕ, "tecom"), в_файле(ПИВО, "bbay"), в_файле(НЕТ, "tecom"), в_файле(ОДИН, "jvc")),
       (7, 10, 5, 4, 3))
    eq("отметки по районам остались: кто правил свою часть",
       {y["id"]: (y.get("op_edit") or {}).get("by") for y in s["districts"]},
       {"jvc": None, "bbay": "Жанна", "silicon": None, "alguses": None, "tecom": "Олеся"})
    # Контроль: та же полка и нормы, никто ничего не открывал и не правил.
    своя = db._db
    await T.завести("ambar_op_order_parts_ctl")
    await SR.freeze_order(ДЕНЬ)
    чистая = (await db.zayavka_freeze_get(ДЕНЬ)).get("base")
    db._db = своя; SR.base_drop()
    eq("основа та же, что в базе, где заявку по районам никто не открывал", (bool(основа), основа == чистая), (True, True))

    print("── после сбора: каждый по-прежнему отвечает за свой район ─────")
    v = await у_оператора()
    eq("оператору открыты оба его района, ожидающих нет",
       (v.get("can"), v.get("parts"), [y.get("wait") for y in v["districts"]], v["total_qty"]), (["jvc", "tecom"], None, [None] * 5, 59))
    eq("свой — правит, чужой — нет, старший оператор — любой",
       (await правка("Олеся", ОДИН, "jvc", 2), await правка("Олеся", ВЕЗДЕ, "silicon", 1), await правка("Савва", ВЕЗДЕ, "silicon", 8)),
       ((200, 2), (403, "not_yours"), (200, 8)))
    st, r = await оп(OP.handle_op_order_reset, {"day": ДЕНЬ, "as": "Мирон"}, "Мирон")
    правки = await db.zayavka_edits(ДЕНЬ)
    eq("сброс всей заявки районным оператором снимает правки только его районов",
       (st, правки.get(ВЕЗДЕ), правки.get(ОДИН), правки.get(ПИВО), правки.get(НЕТ)),
       (200, {"jvc": 7}, {"jvc": 2}, {"bbay": 5}, {"tecom": 4}))
    eq("в хронологии — чьи районы", (await хроника("order_reset"))[-1], ("order_reset", "", "Мирон · оператор", "вся заявка · B3, B4"))
    st, r = await ст(SR.handle_order_reset, {"day": ДЕНЬ, "id": НЕТ, "as": "Тест-старший"})
    eq("сброс старшего из STAR — по всем районам, как раньше", (st, (await db.zayavka_edits(ДЕНЬ)).get(НЕТ)), (200, None))

    print("── район открыли заново после сбора ───────────────────────────")
    было_бот = (len(БОТ["notify"]), len(БОТ["docs"]))
    st, r = await смена("reopen", "silicon")
    eq("заявка остаётся собранной и открытой целиком",
       (st, r.get("ok"), await SR.order_asm(), (await SR.order_now())["ready"], (await у_оператора("Мирон")).get("can"),
        await правка("Мирон", ВЕЗДЕ, "silicon", 6)),
       (200, True, {}, list(OFFICE_IDS), ["silicon", "alguses"], (200, 6)))
    eq("старшим о повторном открытии пишется, как раньше", [k for k, _ in БОТ["notify"][было_бот[0]:]], ["shift.closed"])
    st, r = await смена("close", "silicon")
    eq("закрыли снова, день не изменился — второй заявки и второго файла нет",
       (st, r.get("all_closed"), len(БОТ["docs"]) - было_бот[1], (await db.zayavka_freeze_get(ДЕНЬ)).get("base") == основа),
       (200, True, 0, True))

    print("── следующие сутки ────────────────────────────────────────────")
    SR._biz_day = lambda *a, **k: ЗАКУП
    SR._cal_day = lambda *a, **k: ЗАКУП
    СУТКИ["d"] = ЗАКУП
    eq("идёт день закупки, никто не закрылся: правят вчера собранную",
       await SR.order_now(), {"day": ДЕНЬ, "buy_day": ЗАКУП, "live": True, "parts": False, "ready": list(OFFICE_IDS)})
    вчера = await след()
    st, r = await смена("close", "tecom")
    eq("первая закрытая смена новых суток открывает новую заявку",
       (st, await SR.order_now()), (200, {"day": ЗАКУП, "buy_day": ПОСЛЕ, "live": True, "parts": True, "ready": ["tecom"]}))
    v = await у_оператора()
    eq("оператор видит её: новый день, один район", (v.get("day"), v.get("buy_day"), v.get("can"), v.get("parts", {}).get("ready")),
       (ЗАКУП, ПОСЛЕ, ["tecom"], ["tecom"]))
    eq("вчерашняя для оператора закрыта, новая правится",
       (await правка("Олеся", ВЕЗДЕ, "tecom", 3), await след() == вчера, await правка("Олеся", ВЕЗДЕ, "tecom", 3, день=ЗАКУП)),
       ((409, "order_closed"), True, (200, 3)))
    eq("вчерашние правки на месте", (await db.zayavka_edits(ДЕНЬ)).get(ОДИН), {"jvc": 2})
    # Магазин ответил на вчерашнюю заявку: поставка датирована днём закупки — это и есть новые сутки.
    await db._db.supplies.insert_one({"_id": "sup-вчера", "day": ЗАКУП, "kind": "main", "status": "open",
                                      "at": T.T0, "total_qty": 40, "asked_qty": 59, "gap_qty": 19, "items": [], "tasks": {}})
    s = await у_старшего()
    eq("ответ магазина на вчерашнюю заявку к собираемой не относится",
       (s["day"], s.get("supply"), s["phase"], s.get("parts"), s["total_qty"]),
       (ЗАКУП, None, "draft", {"ready": ["tecom"], "wait": ЖДУТ("tecom")}, 3))
    вч = await у_старшего_за(ДЕНЬ)
    eq("вчерашняя заявка у старшего открывается своим днём: собрана, без «смена идёт», все районы числами",
       (вч["day"], вч["frozen"], вч.get("parts"), [y.get("wait") for y in вч["districts"]], клетки(вч, ВЕЗДЕ)["jvc"]),
       (ДЕНЬ, True, None, [None] * 5, (7, 10, False)))
    s_вчера = (await ст(SR.handle_order_edit, {"day": ДЕНЬ, "id": ОДИН, "district": "jvc", "qty": "1", "as": "Тест-старший"}))[0]
    eq("старшему прошлую заявку править никто не закрывал", s_вчера, 200)
    SR._biz_day = lambda *a, **k: ДЕНЬ
    SR._cal_day = lambda *a, **k: ЗАКУП
    СУТКИ["d"] = ДЕНЬ

    print("── база: снятие правок по районам ─────────────────────────────")
    db._db = T.AsyncMongoMockClient()["ambar_op_order_parts_db"]
    for p, o, n in ((ВЕЗДЕ, "jvc", 1), (ВЕЗДЕ, "bbay", 2), (ВЕЗДЕ, "tecom", 3), (ОДИН, "jvc", 4), (ПИВО, "bbay", 5)):
        await db.zayavka_edit_set(ДЕНЬ, p, o, n)
    eq("по позиции в названных районах: сняты только они, в ответе — что снято",
       (await db.zayavka_edit_clear(ДЕНЬ, ВЕЗДЕ, districts=["jvc", "tecom", "silicon"]), (await db.zayavka_edits(ДЕНЬ)).get(ВЕЗДЕ)),
       (["jvc", "tecom"], {"bbay": 2}))
    # Клетки снимаются по одной (чужую, поставленную в ту же секунду, не задеть), и от
    # позиции без клеток остаётся пустая оболочка — как при снятии одной клетки; заявка её не видит.
    async def правки_без_пустых():
        return {k: v for k, v in (await db.zayavka_edits(ДЕНЬ)).items() if v}
    eq("по всей заявке в названных районах",
       (await db.zayavka_edit_clear(ДЕНЬ, None, districts=["bbay"]), await правки_без_пустых()), (["bbay"], {ОДИН: {"jvc": 4}}))
    eq("пустой список районов не снимает ничего", (await db.zayavka_edit_clear(ДЕНЬ, None, districts=[]), await правки_без_пустых()),
       ([], {ОДИН: {"jvc": 4}}))
    eq("без районов — всё, как раньше", (await db.zayavka_edit_clear(ДЕНЬ), await db.zayavka_edits(ДЕНЬ)), (["jvc"], {}))
    await db.zayavka_op_touch(ДЕНЬ, "Олеся", ["jvc", "tecom"]); await db.zayavka_op_touch(ДЕНЬ, "Савва", ["tecom"])
    d = await db.zayavka_op_d(ДЕНЬ)
    eq("отметка по районам: последний, счёт, первая минута не позже последней",
       ({o: (m.get("by"), m.get("n"), m.get("first_at") <= m.get("at")) for o, m in d.items()}, (await db.zayavka_op(ДЕНЬ)).get("n")),
       ({"jvc": ("Олеся", 1, True), "tecom": ("Савва", 2, True)}, 2))

    print("── охрана ─────────────────────────────────────────────────────")
    src = open(os.path.join(ROOT, "operator_routes.py"), encoding="utf-8").read()
    gate = src[src.index("async def _op_order_gate"):src.index("@require_operator", src.index("async def _op_order_gate"))]
    eq("порядок отказов: тест-режим, не JSON, какая заявка, чей район, открыта ли его часть",
       [gate.index(w) for w in ('"test_mode"', '"invalid_json"', '"order_closed"', '"not_yours"', '"shift_open"')]
       == sorted(gate.index(w) for w in ('"test_mode"', '"invalid_json"', '"order_closed"', '"not_yours"', '"shift_open"')), True)
    eq("чей район — по тому же правилу, что у закрытия смены", ("_op_scope(request" in gate, "_scope(people, who, districts)" in src), (True, True))
    for имя_, цель in (("handle_op_order_edit", "handle_order_edit"), ("handle_op_order_reset", "handle_order_reset"),
                       ("handle_op_order_district", "handle_order_district")):
        i = src.index(f"async def {имя_}")
        кусок = src[i:src.index("\n\n\n", i)]
        eq(f"{имя_}: проверка стоит перед обработчиком склада",
           кусок.index("_op_order_gate(request") < кусок.index(f"stock_routes.{цель})(request)"), True)
    for файл, слова in (("shift_end.py", ("order_asm", "order_now", "parts")), ("supply_routes.py", ("order_asm", "order_now"))):
        текст = open(os.path.join(ROOT, файл), encoding="utf-8").read()
        eq(f"{файл}: сбор общей заявки и файл для бота о заявке по районам не знают", [w for w in слова if w in текст], [])
    return cat


# ── окно оператора и страница STAR: заявка — ответы настоящих ручек ──────────
async def состояния():
    """Что отдают настоящие ручки на каждом шаге: F — оператору (имя состояния_кто), S — старшему в STAR."""
    await T.завести("ambar_op_order_parts_page")
    F, S = {}, {}
    async def снять(имя, *кто):
        for k in кто:
            F[f"{имя}_{k}"] = await у_оператора(k)
        S[имя] = await у_старшего()
    await снять("W", "Олеся")                                      # никто не закрылся
    await смена("close", "tecom")
    await снять("A", "Олеся", "Жанна")                             # закрыт Тиком
    F["A_тест"] = await у_оператора(OP.TEST_PERSON, тест=True)
    await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": "tecom", "off": True, "as": "Олеся"})
    await снять("Aoff", "Олеся")                                   # Тиком снят с заявки своим оператором
    await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": "tecom", "off": False, "as": "Олеся"})
    await смена("close", "bbay")
    await правка("Жанна", ПИВО, "bbay", 5)
    await снять("B", "Олеся", "Жанна", "Савва")                    # закрыты Бизнес Бей и Тиком
    await смена("reopen", "tecom")
    await снять("R", "Олеся")                                      # Тиком открыли заново
    await смена("close", "tecom")
    for oid in ("jvc", "silicon", "alguses"):
        await смена("close", oid)
    await снять("C", "Олеся", "Савва")                             # общая заявка собрана
    # Ответ прежнего сервера (c9dcb28): ни can, ни parts, ни «смена идёт», ни оператора района.
    old = json.loads(json.dumps(F["C_Олеся"]))
    for k in ("can", "parts"):
        old.pop(k, None)
    for x in old["districts"]:
        for k in ("wait", "closed_at", "closed_by", "operator", "op_edit"):
            x.pop(k, None)
    for r_ in old["all_rows"] + old["rows"]:
        for c in r_["cells"].values():
            c.pop("wait", None)
    F["OLD_Олеся"] = old
    # Район, которому заказывать нечего (полка не ниже нормы): закрыл смену — числа заявки не сдвинулись.
    await T.завести("ambar_op_order_parts_empty")
    await db.set_stock_norm("alguses", ВЕЗДЕ, 0, 1)
    await смена("close", "tecom")
    await снять("E1", "Олеся")
    await смена("close", "alguses")
    await снять("E2", "Олеся")
    # Порядок строк района. JVC просит «везде-позицию» мало (2), остальные районы — по 10; а позицию «только
    # JVC» — 3. Закрылся второй район — по итогу заявки эти позиции меняются местами.
    await T.завести("ambar_op_order_parts_sort")
    await db.set_stock_norm("jvc", ВЕЗДЕ, 2, 1)
    await смена("close", "jvc")
    await снять("P1", "Олеся")
    await смена("close", "bbay")
    await снять("P2", "Олеся")
    return F, S


def дубай(iso):
    from datetime import datetime, timedelta, timezone
    d = datetime.fromisoformat(str(iso))
    if d.tzinfo is not None:
        d = d.astimezone(timezone.utc).replace(tzinfo=None)
    return (d + timedelta(hours=4)).strftime("%H:%M")


ОКНО_JS = r"""
const fs = require('fs');
const {makeDocument} = require(process.argv[2]);
const SRC = fs.readFileSync(process.argv[3], 'utf8');
const IN = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));
const FIX = IN.F, P1 = IN.ids.all, P5 = IN.ids.one, BEER = IN.ids.beer, NONE = IN.ids.none;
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

  // Сервер — по сценарию: состояние — ответ настоящей ручки; правки окна ложатся поверх него
  // (в район, чья смена идёт, и в снятый с заявки число не встаёт — как на сервере).
  let cur = '', fixes = {}, refuse = null, after = null;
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
          // число оператора, которое отступает от расчёта, сервер помечает (cell.op)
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
             : kind === 'district' ? ['district', b.as, b.day, b.district, b.off]
             : ['reset', b.as, b.day, b.id || '']);
    bodies.push([kind + (kind === 'district' ? (b.off ? '_off' : '_on') : ''), path, copy(b)]);
    if(refuse) return Promise.reject(boom(refuse[0], {error: refuse[1]}));
    if(after){ cur = after; after = null; }
    if(kind === 'edit'){ fixes[b.id + '|' + b.district] = Math.round(parseFloat(String(b.qty).replace(',', '.')));
      const d = view(); return Promise.resolve({ok: true, row: d.all_rows.find(r => r.id === b.id), total_qty: d.total_qty}); }
    if(kind === 'reset'){ const can = new Set(FIX[cur].can || []);
      Object.keys(fixes).forEach(k => { const i = k.indexOf('|');
        if((!b.id || k.slice(0, i) === b.id) && can.has(k.slice(i + 1))) delete fixes[k]; }); }
    return Promise.resolve({ok: true});
  }};
  const since = () => { const x = calls.slice(from); from = calls.length; return x; };

  const $ = id => document.getElementById(id);
  const T = el => el ? el.textContent.replace(/\s+/g, ' ').trim() : null;
  const HM = s => s == null ? s : String(s).replace(/\d\d:\d\d/g, 'ЧЧ:ММ');
  const body = () => $('ozvBody');
  const sub = () => T($('ozvSub'));
  // подвал — подписи его кнопок: с 12 дек 2026 в своём районе их две («Добавить позицию | Согласовать»)
  const foot = () => { const f = $('ozvFt'); return f ? f.querySelectorAll('button').map(T).join(' | ') : null; };
  const idOf = e => (e.getAttribute('onclick').match(/'([^']+)'/) || [])[1];
  const all = () => $('ozvStrip') ? $('ozvStrip').querySelectorAll('.ozv-d') : [];
  const tiles = () => all().map(e => [idOf(e), T(e.querySelector('.ozv-dn')), e.className]);
  const locked = () => all().filter(e => e.disabled).map(idOf);
  const sel = () => all().filter(e => e.className.split(' ').includes('on')).map(idOf).join(',');
  const tile = id => all().find(e => idOf(e) === id);
  const tileVal = id => T(tile(id).querySelector('.ozv-dn'));
  const bar = () => T($('ozvBar').querySelector('.ozv-dbt b'));
  const barSub = () => HM(T($('ozvBarSub')));
  const tog = () => T($('ozvTog'));
  const nSt = () => body().querySelectorAll('.ozv-st').length;
  const rowEl = pid => $('ozv-r-' + pid);
  const head = pid => rowEl(pid).querySelector('.ozv-ah');
  const rowsA = () => body().querySelectorAll('.ozv-a').map(e => [e.id.slice(6), T(e.querySelector('.ozv-ah .ozv-v')),
    T(e.querySelector('.ozv-ah .ozv-b i'))]);
  const rowsD = () => body().querySelectorAll('.ozv-r').map(e => { const i = e.querySelector('.ozv-st input');
    return [e.id.slice(6), i ? i.value : T(e.querySelector('.ozv-v')), T(e.querySelector('.ozv-b i')), !!i]; });
  // строки с номерами: район и «Все»
  const numsD = () => body().querySelectorAll('.ozv-r').map(e => [T(e.querySelector('s')), e.id.slice(6)]);
  const numsA = () => body().querySelectorAll('.ozv-a').map(e => [T(e.querySelector('.ozv-ah s')), e.id.slice(6)]);
  const cellEl = (pid, d) => rowEl(pid).querySelector('.ozv-c[data-d="' + d + '"]');
  // клетка: район, подпись, число, счётчик ли
  const cellsOf = pid => rowEl(pid).querySelectorAll('.ozv-c').map(c => { const i = c.querySelector('input');
    return [c.dataset.d, T(c.querySelector('.ozv-cn i')), i ? i.value : T(c.querySelector('.ozv-v')), !!c.querySelector('.ozv-st')]; });
  const more = (pid, d) => (d ? cellEl(pid, d) : rowEl(pid)).querySelector('button[aria-label="Больше"]');
  const acts = pid => rowEl(pid).querySelectorAll('.ozv-acts button').map(T);
  const act = (pid, text) => rowEl(pid).querySelectorAll('.ozv-acts button').find(b => T(b).startsWith(text));
  const footBtn = () => $('ozvFt').querySelector('button');
  const poll = async () => { [...intervals.values()][0].fn(); await settle(); };
  let N;
  async function scene(who, state){
    timers.clear(); intervals.clear(); now = 0;
    globalThis.document = makeDocument(); globalThis.curOp = who;
    toasts.length = 0; calls.length = 0; from = 0; fixes = {}; refuse = null; after = null; cur = state;
    (0, eval)(SRC);
    N = window.opOrd;
    await N.open(); await settle();
  }

  // ── 1. Олеся (JVC и Тиком), закрыт один Тиком ──
  await scene('Олеся', 'A_Олеся');
  o.a = {calls: since(), sub: sub(), tiles: tiles(), locked: locked(), sel: sel(), bar: bar(), barSub: barSub(), tog: tog(),
         rows: rowsD(), foot: foot(), polls: [...intervals.values()].map(t => t.ms), day: FIX[cur].day};
  tile('jvc').click(); N.pick('bbay');
  o.a.waitPick = [sel(), since()];
  let p0 = document.paints.ozvBody; await poll();
  o.a.samePoll = [document.paints.ozvBody - p0, since()];
  more(P1).click(); more(P1).click(); more(P1).click();
  o.a.step = {row: rowsD()[0], sub: sub(), tile: tileVal('tecom'), all: tileVal('all'), barSub: barSub(), calls: since()};
  await advance(400); o.a.sent = since(); o.a.saved = sub();
  await advance(2000);
  tile('all').click(); head(P1).click();
  o.a.all = {rows: rowsA(), cells: cellsOf(P1), acts: acts(P1), foot: foot()};
  N.step(P1, 'jvc', 1); N.step(P1, 'bbay', 1); N.type(P1, 'jvc', {value: '5'}); N.type(P1, 'bbay', {value: '5'});
  await advance(500);
  o.a.shut = [since(), cellsOf(P1).map(c => c[2])];
  act(P1, 'Вернуть расчёт').click(); await settle();
  o.a.reset = {calls: since(), cells: cellsOf(P1).map(c => c[2]), acts: acts(P1)};
  await advance(2000);
  footBtn().click(); head(NONE).click();
  o.a.add = cellsOf(NONE);
  more(NONE, 'tecom').click(); await advance(400);
  o.a.addSent = since();
  footBtn().click();
  o.a.added = rowsA();
  await advance(2000);
  tile('tecom').click(); toasts.length = 0; after = 'Aoff_Олеся';
  $('ozvTog').click(); await settle();
  o.a.off = {calls: since(), toasts: toasts.slice(), tile: tileVal('tecom'), barSub: barSub(), tog: tog(), steppers: nSt(),
             rows: rowsD(), foot: $('ozvFt').innerHTML};
  toasts.length = 0; after = 'A_Олеся';
  $('ozvTog').click(); await settle();
  o.a.on = {calls: since(), toasts: toasts.slice(), tile: tileVal('tecom'), tog: tog(), steppers: nSt()};
  o.wire = {}; bodies.forEach(b => { if(!o.wire[b[0]]) o.wire[b[0]] = [b[1], b[2]]; });

  // ── 2. закрылся Бизнес Бей: окно подхватило само ──
  cur = 'B_Олеся'; await poll();
  o.b = {calls: since(), sub: sub(), tiles: tiles(), locked: locked(), sel: sel()};
  tile('bbay').click();
  o.b.foreign = {sel: sel(), bar: bar(), barSub: barSub(), tog: tog(), rows: rowsD(), foot: $('ozvFt').innerHTML, steppers: nSt()};
  N.step(P1, 'bbay', 1); N.add(true); await N.toggle(); await advance(500);
  o.b.foreignCalls = [since(), $('ozvFt').innerHTML, nSt(), rowsD().length];
  tile('all').click(); head(P1).click();
  o.b.all = {cells: cellsOf(P1), acts: acts(P1), foot: foot()};
  more(P1, 'tecom').click();
  o.b.mine = {row: rowsA().find(r => r[0] === P1), acts: acts(P1)};
  head(NONE).click();
  o.b.none = {cells: cellsOf(NONE).map(c => [c[0], c[2], c[3]]), acts: acts(NONE)};
  await advance(400); since();
  // позиция, которую правил оператор чужого района: своей правки нет — кнопок нет; своя появилась —
  // «Вернуть расчёт» обещает чужой район таким, как он стоит (5), а не его расчёт (2)
  head(BEER).click();
  o.b.beer = {cells: cellsOf(BEER).map(c => [c[0], c[1], c[2], c[3]]), acts: acts(BEER)};
  more(BEER, 'tecom').click();
  o.b.beerMine = {row: rowsA().find(r => r[0] === BEER), acts: acts(BEER)};
  await advance(400); o.b.beerSent = since();
  act(BEER, 'Вернуть расчёт').click(); await settle();
  o.b.beerBack = {calls: since(), row: rowsA().find(r => r[0] === BEER), acts: acts(BEER)};
  await advance(2000);
  N.drop(P1); await advance(400);
  o.b.drop = since();
  await advance(2000);
  // своя правка набрана числом — она же стоит и после того, как район открыли и закрыли заново
  N.type(P1, 'tecom', {value: '12'}); await advance(400);
  o.b.typed = since();
  await advance(2000);

  // ── 3. свой район открыли заново, пока окно на нём ──
  tile('tecom').click();
  cur = 'R_Олеся'; await poll();
  o.r = {sub: sub(), tecom: tileVal('tecom'), locked: locked(), sel: sel(), body: T(body()), barSub: barSub(), tog: tog(),
         foot: $('ozvFt').innerHTML, calls: since()};
  N.step(P1, 'tecom', 1); N.add(true); await N.toggle(); await advance(500);
  o.r.shut = [since(), T(body()), $('ozvFt').innerHTML];
  tile('all').click();
  o.r.all = {rows: rowsA(), foot: $('ozvFt').innerHTML};
  head(P1).click();
  o.r.cells = cellsOf(P1);

  // ── 4. закрылся последний: заявка собрана ──
  cur = 'C_Олеся'; await poll();
  o.c = {sub: sub(), tiles: tiles(), locked: locked(), foot: foot(), cells: cellsOf(P1)};

  // ── 5. Жанна (Бизнес Бей): её район ещё работает ──
  await scene('Жанна', 'A_Жанна');
  o.j = {calls: since(), sel: sel(), tiles: tiles(), foot: $('ozvFt').innerHTML, steppers: nSt(), rows: rowsA()};
  head(P1).click();
  o.j.cells = cellsOf(P1); o.j.acts = acts(P1);
  tile('tecom').click();
  o.j.foreign = [barSub(), tog(), nSt(), $('ozvFt').innerHTML];
  tile('all').click(); head(P1).click();
  cur = 'B_Жанна'; await poll();
  o.j.b = {sel: sel(), sub: sub(), bbay: tiles().find(t => t[0] === 'bbay'), cells: cellsOf(P1), foot: foot()};
  await scene('Жанна', 'B_Жанна');
  o.j.fresh = {sel: sel(), bar: bar(), barSub: barSub(), rows: rowsD(), tog: tog(), foot: foot()};

  // ── 6. старший оператор ──
  await scene('Савва', 'B_Савва');
  o.s = {calls: since(), sel: sel(), tiles: tiles(), foot: foot()};
  head(P1).click();
  o.s.cells = cellsOf(P1); o.s.acts = acts(P1);
  tile('tecom').click(); o.s.tecom = [barSub(), tog(), nSt() > 0];
  tile('bbay').click(); o.s.bbay = [barSub(), tog(), nSt() > 0];

  // ── 7. заявка собрана — окно открывают заново ──
  await scene('Олеся', 'C_Олеся');
  o.c2 = {sel: sel(), sub: sub(), tog: tog(), steppers: nSt() > 0, foot: foot()};
  tile('bbay').click(); o.c2.foreign = [barSub(), tog(), nSt(), $('ozvFt').innerHTML];
  await scene('Савва', 'C_Савва');
  o.c3 = {sel: sel(), foot: foot()};

  // ── 8. открыли раньше первого закрытия ──
  await scene('Олеся', 'W_Олеся');
  o.w = {body: T(body()), top: $('ozvTop').innerHTML, sub: sub(), foot: $('ozvFt').innerHTML};
  cur = 'A_Олеся'; await poll();
  o.w.after = {sel: sel(), sub: sub(), steppers: nSt(), tog: tog()};

  // ── 9. сервер отказал ──
  await scene('Олеся', 'A_Олеся'); since();
  refuse = [403, 'not_yours']; toasts.length = 0; $('ozvTog').click(); await settle();
  o.ref = {mine: [toasts.slice(), since()]};
  refuse = [409, 'shift_open']; toasts.length = 0; $('ozvTog').click(); await settle();
  o.ref.open = [toasts.slice(), since()];
  toasts.length = 0; more(P1).click(); await advance(400); await settle();
  o.ref.edit = [toasts.slice(), since(), sub(), rowsD()[0][1]];

  // ── 10. тест-режим ──
  await scene(IN.test, 'A_тест');
  o.t = {sel: sel(), steppers: nSt(), foot: $('ozvFt').innerHTML};
  head(P1).click(); o.t.cells = cellsOf(P1).map(c => c[3]); o.t.acts = acts(P1);
  tile('tecom').click(); o.t.tecom = [tog(), nSt(), $('ozvFt').innerHTML];

  // ── 10а. закрылся чужой район, которому заказывать нечего: числа те же, а окно обязано это показать ──
  await scene('Олеся', 'E1_Олеся');
  o.e = {before: [sub(), tileVal('alguses'), locked(), tileVal('all')]};
  cur = 'E2_Олеся'; await poll();
  o.e.after = [sub(), tileVal('alguses'), locked(), tileVal('all')];

  // ── 10б. порядок строк района: закрылся чужой район — итог заявки перетасовал «Все», а район стоит как стоял ──
  await scene('Олеся', 'P1_Олеся');
  o.p = {sel: sel(), d1: numsD()};
  tile('all').click(); o.p.a1 = numsA(); tile('jvc').click();
  more(P1).click(); more(P1).click(); more(P1).click(); more(P1).click(); await advance(500);   // 2 → 6: больше, чем у соседки
  body().scrollTop = 40; p0 = document.paints.ozvBody;
  cur = 'P2_Олеся'; await advance(2000); await poll();
  o.p.d2 = numsD(); o.p.redrawn = document.paints.ozvBody - p0; o.p.scroll = body().scrollTop;
  tile('all').click(); o.p.a2 = numsA();
  tile('jvc').click(); footBtn().click(); more(NONE).click(); await advance(500); footBtn().click();
  o.p.d3 = numsD();

  // ── 11. ответ прежнего сервера ──
  await scene('Олеся', 'OLD_Олеся');
  o.old = {sel: sel(), sub: sub(), cls: tiles().map(t => t[2]), locked: locked(), foot: foot()};
  head(P1).click(); o.old.cells = cellsOf(P1).map(c => [c[0], c[3]]);
  tile('bbay').click(); o.old.bbay = [barSub(), tog(), nSt() > 0, foot()];
}catch(e){ o.error = String((e && e.stack) || e).slice(0, 900); }
console.log(JSON.stringify(o));
})();
"""


def окно(F):
    print("── окно оператора: район закрыл смену — его часть открыта ─────")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump({"F": F, "ids": {"all": ВЕЗДЕ, "one": ОДИН, "beer": ПИВО, "none": НЕТ}, "test": OP.TEST_PERSON}, f, ensure_ascii=False)
        путь = f.name
    try:
        o = T.узел(ОКНО_JS, os.path.join(ROOT, "tools", "mini_dom.js"), os.path.join(ROOT, "operator", "order.js"), путь)
    finally:
        os.unlink(путь)
    eq("окно исполняется", o.get("error"), None)
    if o.get("error"):
        return {}
    G = lambda кто: ["GET", кто]
    E = lambda кто, pid, oid, qty: ["edit", кто, ДЕНЬ, pid, oid, qty]
    D = lambda кто, oid, off: ["district", кто, ДЕНЬ, oid, off]
    ЖДЁТ = lambda oid: [oid, "смена идёт", "—", False]            # клетка района, чья смена идёт
    a = o["a"]
    eq("открыли: один запрос с именем оператора, опрос раз в 20 секунд", (a["calls"], a["polls"]), ([G("Олеся")], [20000]))
    eq("в шапке — день закупки и сколько районов закрылось", a["sub"], "на 12 декабря · закрыты 1 из 5")
    eq("плитки: закрывшийся район числом, остальные «смена идёт»; свои районы помечены",
       a["tiles"], [["all", "10", "ozv-d"], ["jvc", "смена идёт", "ozv-d mine wait"], ["bbay", "смена идёт", "ozv-d wait"],
                    ["silicon", "смена идёт", "ozv-d wait"], ["alguses", "смена идёт", "ozv-d wait"], ["tecom", "10", "ozv-d on mine"]])
    eq("плитки районов, чья смена идёт, не нажимаются", (a["locked"], a["waitPick"]), (["jvc", "bbay", "silicon", "alguses"], ["tecom", []]))
    eq("окно открыто сразу на своём закрывшемся районе: счётчик, «Не везём сюда», «Добавить позицию» и «Согласовать»",
       (a["sel"], a["bar"], a["barSub"], a["tog"], a["rows"], a["foot"]),
       ("tecom", "B5 · Тиком", "10 ед · 1 позиция", "Не везём сюда", [[ВЕЗДЕ, "10", "на полке 0", True]], "Добавить позицию | Согласовать"))
    eq("обновление без перемен список не перерисовывает", a["samePoll"], [0, [G("Олеся")]])
    eq("три «+» в своём районе: на экране сразу, запроса ещё нет",
       a["step"], {"row": [ВЕЗДЕ, "13", "на полке 0 · расчёт 10", True], "sub": "на 12 декабря · закрыты 1 из 5 · сохраняю…",
                   "tile": "13", "all": "13", "barSub": "13 ед · 1 позиция", "calls": []})
    eq("уходят одним запросом в свой район", (a["sent"], a["saved"]),
       ([E("Олеся", ВЕЗДЕ, "tecom", "13")], "на 12 декабря · закрыты 1 из 5 · сохранено"))
    eq("«Все»: у районов, чья смена идёт, — ни числа, ни счётчика; у своего — счётчик",
       a["all"], {"rows": [[ВЕЗДЕ, "13", "B5 · 13 · изменено"]],
                  "cells": [ЖДЁТ("jvc"), ЖДЁТ("bbay"), ЖДЁТ("silicon"), ЖДЁТ("alguses"), ["tecom", "расчёт 10", "13", True]],
                  "acts": ["Вернуть расчёт · 10", "Убрать из заявки"], "foot": "Добавить позицию"})
    eq("в клетку района, чья смена идёт, число не встаёт и не уходит — ни «+», ни набором",
       a["shut"], [[], ["—", "—", "—", "—", "13"]])
    eq("«Вернуть расчёт» — запрос сброса и чтение", a["reset"],
       {"calls": [["reset", "Олеся", ДЕНЬ, ВЕЗДЕ], G("Олеся")], "cells": ["—", "—", "—", "—", "10"], "acts": ["Убрать из заявки"]})
    eq("«Добавить позицию» во «Все»: счётчик только у своего открытого района",
       a["add"], [ЖДЁТ("jvc"), ЖДЁТ("bbay"), ЖДЁТ("silicon"), ЖДЁТ("alguses"), ["tecom", "на полке 2", "0", True]])
    eq("добавленная позиция ушла в свой район и встала в заявку",
       (a["addSent"], a["added"]), ([E("Олеся", НЕТ, "tecom", "1")], [[ВЕЗДЕ, "10", "B5 · 10"], [НЕТ, "1", "B5 · 1 · изменено"]]))
    eq("«Не везём сюда» в своём районе: запрос района и чтение, район снят, строки без счётчиков, подвала нет",
       a["off"], {"calls": [D("Олеся", "tecom", True), G("Олеся")], "toasts": ["Тиком — не везём"], "tile": "не везём",
                  "barSub": "не везём · оператор Олеся · ЧЧ:ММ", "tog": "Вернуть в заявку", "steppers": 0,
                  "rows": [[ВЕЗДЕ, "10", "на полке 0", False], [НЕТ, "1", "на полке 2", False]], "foot": ""})
    eq("«Вернуть в заявку»", a["on"], {"calls": [D("Олеся", "tecom", False), G("Олеся")], "toasts": ["Тиком снова в заявке"],
                                         "tile": "11", "tog": "Не везём сюда", "steppers": 2})

    print("── окно: закрылся второй район — чужой ────────────────────────")
    b = o["b"]
    eq("окно подхватило само: закрыты 2 из 5, чужой район стоит числом и нажимается",
       (b["calls"], b["sub"], b["tiles"], b["locked"], b["sel"]),
       ([G("Олеся")], "на 12 декабря · закрыты 2 из 5",
        [["all", "26", "ozv-d"], ["jvc", "смена идёт", "ozv-d mine wait"], ["bbay", "15", "ozv-d"], ["silicon", "смена идёт", "ozv-d wait"],
         ["alguses", "смена идёт", "ozv-d wait"], ["tecom", "11", "ozv-d on mine"]], ["jvc", "silicon", "alguses"], "tecom"))
    eq("чужой район виден числами: ни счётчиков, ни «Не везём сюда», ни подвала; под названием — чей он",
       b["foreign"], {"sel": "bbay", "bar": "B2 · Бизнес Бей", "barSub": "15 ед · 2 позиции · оператор Жанна", "tog": None,
                      "rows": [[ВЕЗДЕ, "10", "на полке 0", False], [ПИВО, "5", "на полке 0,5 · расчёт 2", False]], "foot": "", "steppers": 0})
    eq("и мимо кнопок его не тронуть: «+», «Добавить позицию» и снятие района никуда не ушли, список тот же", b["foreignCalls"], [[], "", 0, 2])
    eq("«Все»: в чужой клетке число без счётчика, в своей — счётчик; кнопок у нетронутой позиции нет",
       b["all"], {"cells": [ЖДЁТ("jvc"), ["bbay", "на полке 0", "10", False], ЖДЁТ("silicon"), ЖДЁТ("alguses"),
                            ["tecom", "на полке 0", "10", True]], "acts": [], "foot": "Добавить позицию"})
    eq("своя правка: «Вернуть расчёт» считает чужой район как есть; «Убрать из заявки» нет — позиция стоит и в чужом районе",
       b["mine"], {"row": [ВЕЗДЕ, "21", "B2 · 10 / B5 · 11 · изменено"], "acts": ["Вернуть расчёт · 20"]})
    eq("позиция только в своём районе — обе кнопки", b["none"],
       {"cells": [["jvc", "—", False], ["bbay", "0", False], ["silicon", "—", False], ["alguses", "—", False], ["tecom", "1", True]],
        "acts": ["Вернуть расчёт · 0", "Убрать из заявки"]})
    eq("позиция, правленая в чужом районе: в чужой клетке число и её расчёт, кнопок у нас нет",
       b["beer"], {"cells": [["jvc", "смена идёт", "—", False], ["bbay", "расчёт 2", "5", False], ["silicon", "смена идёт", "—", False],
                             ["alguses", "смена идёт", "—", False], ["tecom", "на полке 0,5", "0", True]], "acts": []})
    eq("добавили её в свой район: «Вернуть расчёт» обещает чужую правку как есть — 5, а не расчёт 2",
       (b["beerMine"], b["beerSent"]), ({"row": [ПИВО, "6", "B2 · 5 / B5 · 1 · изменено"], "acts": ["Вернуть расчёт · 5"]},
                                        [E("Олеся", ПИВО, "tecom", "1")]))
    eq("и после сброса чужая правка на месте", b["beerBack"],
       {"calls": [["reset", "Олеся", ДЕНЬ, ПИВО], G("Олеся")], "row": [ПИВО, "5", "B2 · 5 · изменено"], "acts": []})
    eq("«убрать» шлёт ноль только в свой открытый район", b["drop"], [E("Олеся", ВЕЗДЕ, "tecom", "0")])
    eq("число в свою клетку набрано", b["typed"], [E("Олеся", ВЕЗДЕ, "tecom", "12")])

    print("── окно: свой район открыли заново ────────────────────────────")
    r = o["r"]
    eq("окно стояло на нём: «Смена идёт», ни кнопки района, ни подвала; плитка заперта",
       (r["calls"], r["sub"], r["tecom"], r["locked"], r["sel"], r["body"], r["barSub"], r["tog"], r["foot"]),
       ([G("Олеся")], "на 12 декабря · закрыты 1 из 5", "смена идёт", ["jvc", "silicon", "alguses", "tecom"], "tecom", "Смена идёт",
        "смена идёт", None, ""))
    eq("править нечем: «+», «Добавить позицию» и снятие района никуда не ушли", r["shut"], [[], "Смена идёт", ""])
    eq("во «Все» остался чужой район, своих открытых нет — подвала нет",
       (r["all"], r["cells"]), ({"rows": [[ВЕЗДЕ, "10", "B2 · 10"], [ПИВО, "5", "B2 · 5 · изменено"]], "foot": ""},
                                [ЖДЁТ("jvc"), ["bbay", "на полке 0", "10", False], ЖДЁТ("silicon"), ЖДЁТ("alguses"), ЖДЁТ("tecom")]))

    print("── окно: закрылся последний — заявка собрана ──────────────────")
    c = o["c"]
    eq("в шапке снова число позиций, ожидающих плиток нет", (c["sub"], c["locked"], [t[2] for t in c["tiles"]], c["foot"]),
       ("на 12 декабря · 4 позиции", [], ["ozv-d on", "ozv-d mine", "ozv-d", "ozv-d", "ozv-d", "ozv-d mine"], "Добавить позицию"))
    eq("свои районы со счётчиками, чужие числами; набранное раньше стоит", c["cells"],
       [["jvc", "на полке 0", "10", True], ["bbay", "на полке 0", "10", False], ["silicon", "на полке 0", "10", False],
        ["alguses", "на полке 0", "10", False], ["tecom", "расчёт 10", "12", True]])
    c2, c3 = o["c2"], o["c3"]
    eq("собранную открывают заново: районный оператор — на своём первом районе, старший — на «Все»",
       (c2["sel"], c2["sub"], c2["tog"], c2["steppers"], c2["foot"], c3), ("jvc", "на 12 декабря · 3 позиции", "Не везём сюда", True,
                                                                           "Добавить позицию | Согласовать", {"sel": "all", "foot": "Добавить позицию"}))
    eq("чужой район и в собранной заявке только виден", c2["foreign"], ["15 ед · 2 позиции · оператор Жанна", None, 0, ""])

    print("── окно: другой оператор и старший оператор ───────────────────")
    j = o["j"]
    eq("её район ещё работает: заявка видна числами на «Все», править нечем",
       (j["calls"], j["sel"], j["tiles"], j["foot"], j["steppers"], j["rows"], j["cells"], j["acts"]),
       ([G("Жанна")], "all", [["all", "10", "ozv-d on"], ["jvc", "смена идёт", "ozv-d wait"], ["bbay", "смена идёт", "ozv-d mine wait"],
                               ["silicon", "смена идёт", "ozv-d wait"], ["alguses", "смена идёт", "ozv-d wait"], ["tecom", "10", "ozv-d"]],
        "", 0, [[ВЕЗДЕ, "10", "B5 · 10"]], [ЖДЁТ("jvc"), ЖДЁТ("bbay"), ЖДЁТ("silicon"), ЖДЁТ("alguses"), ["tecom", "на полке 0", "10", False]], []))
    eq("чужой закрывшийся район — числами, с именем его оператора", j["foreign"], ["10 ед · 1 позиция · оператор Олеся", None, 0, ""])
    eq("её район закрылся при открытом окне: счётчик в её клетке и подвал появились сами",
       j["b"], {"sel": "all", "sub": "на 12 декабря · закрыты 2 из 5", "bbay": ["bbay", "15", "ozv-d mine"],
                "cells": [ЖДЁТ("jvc"), ["bbay", "на полке 0", "10", True], ЖДЁТ("silicon"), ЖДЁТ("alguses"), ["tecom", "на полке 0", "10", False]],
                "foot": "Добавить позицию"})
    eq("открыла заново — сразу на своём районе", j["fresh"],
       {"sel": "bbay", "bar": "B2 · Бизнес Бей", "barSub": "15 ед · 2 позиции",
        "rows": [[ВЕЗДЕ, "10", "на полке 0", True], [ПИВО, "5", "на полке 0,5 · расчёт 2", True]], "tog": "Не везём сюда", "foot": "Добавить позицию"})
    s_ = o["s"]
    eq("старший оператор: начинает со «Все», все районы его, правит каждый открытый",
       (s_["calls"], s_["sel"], [t[2] for t in s_["tiles"]], s_["foot"], s_["cells"], s_["acts"], s_["tecom"], s_["bbay"]),
       ([G("Савва")], "all", ["ozv-d on", "ozv-d mine wait", "ozv-d mine", "ozv-d mine wait", "ozv-d mine wait", "ozv-d mine"], "Добавить позицию",
        [ЖДЁТ("jvc"), ["bbay", "на полке 0", "10", True], ЖДЁТ("silicon"), ЖДЁТ("alguses"), ["tecom", "на полке 0", "10", True]],
        ["Убрать из заявки"], ["10 ед · 1 позиция", "Не везём сюда", True], ["15 ед · 2 позиции", "Не везём сюда", True]))

    print("── окно: до первого закрытия, отказы, тест-режим, прежний сервер ──")
    w = o["w"]
    eq("никто не закрылся — «Заявка ещё не собрана», без плиток и кнопок", (w["body"], w["top"], w["sub"], w["foot"]),
       ("Заявка ещё не собрана", "", "", ""))
    eq("свой район закрылся при открытом окне — оно само встало на него",
       w["after"], {"sel": "tecom", "sub": "на 12 декабря · закрыты 1 из 5", "steppers": 1, "tog": "Не везём сюда"})
    ref = o["ref"]
    eq("сервер отказал: район не ваш; смена района идёт — окно говорит это словами и перечитывает заявку",
       (ref["mine"], ref["open"]), ([["Район не ваш"], [D("Олеся", "tecom", True), G("Олеся")]],
                                    [["Смена района ещё идёт"], [D("Олеся", "tecom", True), G("Олеся")]]))
    eq("отказ на правке: «Заявка не сохранилась», числа перечитаны",
       ref["edit"], [["Заявка не сохранилась"], [E("Олеся", ВЕЗДЕ, "tecom", "11"), G("Олеся")],
                     "на 12 декабря · закрыты 1 из 5 · не сохранилось", "10"])
    t_ = o["t"]
    eq("тест-режим: заявка видна, ни счётчиков, ни кнопок", t_,
       {"sel": "all", "steppers": 0, "foot": "", "cells": [False] * 5, "acts": [], "tecom": [None, 0, ""]})
    e = o["e"]
    eq("закрылся район с пустой заявкой: числа те же, а плитка и шапка обновились сами",
       (e["before"], e["after"]), (["на 12 декабря · закрыты 1 из 5", "смена идёт", ["jvc", "bbay", "silicon", "alguses"], "10"],
                                   ["на 12 декабря · закрыты 2 из 5", "0", ["jvc", "bbay", "silicon"], "10"]))
    p_ = o["p"]
    eq("район: строки стоят по расчёту района — что он просит больше, выше; номер — место в списке района",
       (p_["sel"], p_["d1"], p_["a1"]), ("jvc", [["1", ОДИН], ["2", ВЕЗДЕ]], [["1", ОДИН], ["2", ВЕЗДЕ]]))
    eq("закрылся чужой район: «Все» перетасовано по новому итогу, а список района стоит как стоял — и после своей правки",
       (p_["a2"], p_["d2"], p_["redrawn"] > 0, p_["scroll"]),
       ([["1", ВЕЗДЕ], ["2", ОДИН], ["3", ПИВО]], [["1", ОДИН], ["2", ВЕЗДЕ]], True, 40))
    eq("позиция, добавленная руками (расчёта нет), встаёт в конец списка района",
       p_["d3"], [["1", ОДИН], ["2", ВЕЗДЕ], ["3", НЕТ]])
    old = o["old"]
    eq("ответ прежнего сервера (без районов оператора): правится всё, как раньше", old,
       {"sel": "all", "sub": "на 12 декабря · 3 позиции", "cls": ["ozv-d on", "ozv-d mine", "ozv-d", "ozv-d", "ozv-d", "ozv-d mine"],
        "locked": [], "foot": "Добавить позицию", "cells": [[x, True] for x in ("jvc", "bbay", "silicon", "alguses", "tecom")],
        "bbay": ["15 ед · 2 позиции", "Не везём сюда", True, "Добавить позицию"]})
    return o.get("wire") or {}


# ── STAR: настоящие функции страницы «Заявка» на ответах настоящей ручки ─────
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
  const api = new Function(page + '\nreturn {ORD, _ordParts, _ordPartsChips, _ordPartsWord, _ordPhase, _ordBuySrc, _ordCellCalc,'
    + ' _ordOpMark, ordDistricts, ordRowAll};')();
  const T = el => el ? el.textContent.replace(/\s+/g, ' ').trim() : null;
  const HM = s => s == null ? s : String(s).replace(/\d\d:\d\d/g, 'ЧЧ:ММ');
  const dom = html => { const doc = makeDocument(); doc.body.innerHTML = html; return doc.body; };
  for(const [k, d] of Object.entries(S)){
    const ph = api._ordPhase(d);
    api.ORD.d = d; api.ORD.fold = {}; api.ORD.open = '';
    const box = dom(api.ordDistricts(d.all_rows || d.rows || [], d.districts || [], ''));
    const lab = box.querySelector('.oc-section-label');
    const cards = box.querySelectorAll('.oc-district').map(e => { const tools = e.querySelector('.oc-district-tools');
      const strip = e.querySelector('.oc-shift'), head = e.querySelector('.oc-district-head'), note = tools && tools.querySelector('span');
      return [e.dataset.d, e.className.replace('oc-district', '').trim(), head.tagName.toLowerCase(),
        T(e.querySelector('[data-oc-sub]')), T(e.querySelector('.oc-district-value small')),
        strip ? [T(strip.querySelector('.oc-receipt-label')), HM(T(strip.querySelector('.oc-receipt-value')))] : null,
        note ? [HM(T(note)), note.className] : null,
        e.querySelectorAll('button').filter(b => !b.className.includes('oc-district-head')).map(T)]; });
    out[k] = {parts: api._ordParts(d), word: api._ordPartsWord(d), phase: [ph.ico, ph.t, HM(ph.s)], src: api._ordBuySrc(d),
              chips: dom(api._ordPartsChips(d)).querySelectorAll('.oc-part').map(e => [T(e), e.className.includes('is-ready')]),
              mark: HM(T(dom(api._ordOpMark(d)))), label: [T(lab.querySelector('h2')), T(lab.querySelector('p')), T(lab.querySelector('span'))],
              cards, times: box.querySelectorAll('.oc-shift').map(e => [e.parentElement.dataset.d, T(e.querySelector('.oc-receipt-value'))])};
    // раскрытая карточка закрывшегося района и раскрытая строка общего каталога
    const open = (d.districts || []).find(x => !x.wait && !x.off);
    if(open){ api.ORD.fold = {[open.id]: true};
      const b2 = dom(api.ordDistricts(d.all_rows || [], d.districts, ''));
      out[k].open = [b2.querySelectorAll('.oc-district.is-open').map(e => e.dataset.d),
                     b2.querySelectorAll('.oc-product').map(e => [e.dataset.id, T(e.querySelector('.ord-r-v'))])]; }
    const r = (d.all_rows || [])[0];
    if(r){ api.ORD.open = r.id;
      out[k].row = dom(api.ordRowAll(r, d.districts, 1)).querySelectorAll('.oc-edit-cell').map(e =>
        [e.dataset.d, T(e.querySelector('.ord-c-calc')), !!e.querySelector('.oc-stepper'), e.className.includes('is-off')]); }
  }
  out.words = [api._ordCellCalc({wait: true, have: 3}), api._ordCellCalc({off: true}),
               api._ordCellCalc({edited: true, calc: 4}), api._ordCellCalc({have: 2.5})];
}catch(e){ out.error = String((e && e.stack) || e).slice(0, 900); }
console.log(JSON.stringify(out));
"""


def звезда(S):
    print("── STAR: заявка собирается по районам ─────────────────────────")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(S, f, ensure_ascii=False); путь = f.name
    try:
        o = T.узел(ЗВЕЗДА_JS, os.path.join(ROOT, "tools", "mini_dom.js"), os.path.join(ROOT, "owner", "index.html"), путь)
    finally:
        os.unlink(путь)
    eq("страница исполняется", o.get("error"), None)
    if o.get("error"):
        return
    ЖДЁТ = lambda oid: [oid, "is-wait", "div", "Смена идёт", "не закрыт", None, None, []]       # карточка района, чья смена идёт
    КОДЫ = lambda *горят: [[OFFICE_CODES[x], x in горят] for x in OFFICE_IDS]
    СТРОКА = lambda *ждут: [[x, "Смена идёт", False, True] if x in ждут else [x, "На полке 0", True, False] for x in OFFICE_IDS]
    w, a, off, b, r, c, e2 = (o[k] for k in ("W", "A", "Aoff", "B", "R", "C", "E2"))
    eq("никто не закрылся — как раньше: предварительный расчёт, пять обычных карточек",
       (w["parts"], w["word"], w["phase"], w["src"], w["chips"], w["label"], [x[:3] + x[5:] for x in w["cards"]]),
       (None, "", ["calculator", "Предварительный расчёт", "Смену ещё не закрывали"], "По расчёту", [],
        ["Заявка по районам", "Запрошено 55 единиц", "5 районов"], [[x, "", "button", None, ["", ""], ["Отменить"]] for x in OFFICE_IDS]))
    eq("закрылся Тиком: «Собирается по районам · Смену закрыли 1 из 5 районов», в сводке и на хабе — то же",
       (a["parts"], a["phase"], a["src"], a["word"], a["label"]),
       ({"n": 1, "all": 5}, ["clock-3", "Собирается по районам", "Смену закрыли 1 из 5 районов"], "1 из 5 районов", "собирается · 1 из 5",
        ["Заявка по районам", "Запрошено 10 единиц", "1 из 5"]))
    eq("под состоянием — коды пяти районов, горит закрывшийся", a["chips"], КОДЫ("tecom"))
    eq("закрывшийся район стоит первым: его заявка, полоса «Смена закрыта · кто», кнопка «Отменить»",
       a["cards"][0], ["tecom", "", "button", "В заявке 10 ед. · 1 поз.", "AED по заявке", ["Смена закрыта · Олеся", "ЧЧ:ММ"], ["", ""], ["Отменить"]])
    eq("время в полосе — когда закрыли смену, по Дубаю",
       a["times"], [["tecom", дубай(район(S["A"], "tecom")["closed_at"])]])
    eq("остальные ниже, в одну строку: «Смена идёт», без чисел, не раскрываются, кнопок нет",
       a["cards"][1:], [ЖДЁТ(x) for x in ("jvc", "bbay", "silicon", "alguses")])
    eq("карточка закрывшегося района раскрывается в строки с числами", a["open"], [["tecom"], [[ВЕЗДЕ, "10"]]])
    eq("общий каталог: у районов, чья смена идёт, — «Смена идёт» без счётчика", (a["row"], o["words"]),
       (СТРОКА("jvc", "bbay", "silicon", "alguses"), ["Смена идёт", "Не везём", "Расчёт 4", "На полке 2,5"]))
    eq("оператор снял свой район: карточка выключена, «Оператор Имя · время», старший возвращает кнопкой",
       (off["cards"][0], off["mark"], off["label"][1:]),
       (["tecom", "is-off", "button", "Не везём · было 10 ед.", "выключен", ["Смена закрыта · Олеся", "ЧЧ:ММ"], ["Оператор Олеся · ЧЧ:ММ", ""],
         ["Вернуть в заявку"]], "Отредактирована оператором в ЧЧ:ММ", ["Запрошено 0 единиц", "1 из 5"]))
    # Кто правил свою часть, с 12 дек 2026 стоит полосой состояния района («Отредактирована · Имя · ЧЧ:ММ»,
    # tools/test_op_order_review.py), а слева от кнопки района — «Оператор Имя · ЧЧ:ММ», как у снятого района
    # (владелец, тем же днём: «и на тех которые не везем сюда тоже указывай оператора с временем»); у района,
    # который оператор не трогал, слева пусто.
    eq("закрылись двое: оба первыми, у каждого — кто закрыл смену; слева от кнопки — оператор, правивший свою часть, у нетронутого района пусто",
       (b["phase"][2], b["src"], b["chips"], b["label"], [x[0] for x in b["cards"]], [x[5] for x in b["cards"][:2]], [x[6] for x in b["cards"][:2]],
        b["cards"][2:]),
       ("Смену закрыли 2 из 5 районов", "2 из 5 районов", КОДЫ("bbay", "tecom"), ["Заявка по районам", "Запрошено 25 единиц", "2 из 5"],
        ["bbay", "tecom", "jvc", "silicon", "alguses"], [["Смена закрыта · Жанна", "ЧЧ:ММ"], ["Смена закрыта · Олеся", "ЧЧ:ММ"]],
        [["Оператор Жанна · ЧЧ:ММ", ""], ["", ""]], [ЖДЁТ(x) for x in ("jvc", "silicon", "alguses")]))
    eq("закрывшийся район, которому заказывать нечего, стоит карточкой: видно, что смену он закрыл",
       (e2["phase"][2], e2["label"], [x[0] for x in e2["cards"]], e2["cards"][0]),
       ("Смену закрыли 2 из 5 районов", ["Заявка по районам", "Запрошено 10 единиц", "2 из 5"], ["alguses", "tecom", "jvc", "bbay", "silicon"],
        ["alguses", "", "button", "В заявке 0 ед. · 0 поз.", "AED по заявке", ["Смена закрыта · Мирон", "ЧЧ:ММ"], ["", ""], ["Отменить"]]))
    eq("район открыли заново — он снова «Смена идёт», внизу",
       (r["phase"][2], r["chips"], [x[0] for x in r["cards"]], r["cards"][-1], r["row"]),
       ("Смену закрыли 1 из 5 районов", КОДЫ("bbay"), ["bbay", "jvc", "silicon", "alguses", "tecom"], ЖДЁТ("tecom"),
        СТРОКА("jvc", "silicon", "alguses", "tecom")))
    eq("закрылся последний — заявка собрана, как раньше: обычные карточки в своём порядке, полос и кодов нет",
       (c["parts"], c["word"], c["phase"], c["src"], c["chips"], c["label"], [x[:3] + [x[5], x[7]] for x in c["cards"]], c["row"]),
       (None, "", ["upload", "Ожидает отправки в магазин", "Собрана в ЧЧ:ММ"], "По заявке", [],
        ["Заявка по районам", "Запрошено 58 единиц", "5 районов"], [[x, "", "button", None, ["Отменить"]] for x in OFFICE_IDS], СТРОКА()))
    eq("а кто правил свою часть — остаётся у района и в собранной заявке: отметка района на месте",
       [bool((район(S["C"], x).get("op_edit") or {}).get("by")) for x in OFFICE_IDS], [False, True, False, False, True])
    html = open(os.path.join(ROOT, "owner", "index.html"), encoding="utf-8").read()
    eq("пока заявка собирается, отправки в магазин на странице нет",
       html.count("document.getElementById('accFoot').innerHTML = d.parts ? '' : `<button type=\"button\" class=\"oc-primary\" id=\"ordShare\""), 1)
    eq("коды районов стоят под состоянием заявки, над отметкой оператора", html.count("${общий ? '' : _ordPartsChips(d)}${_ordOpMark(d)}"), 1)
    eq("шапка страницы: «на <день закупки>» и у собираемой", html.count("${d.frozen || d.parts ? 'на ' : ''}${_dayName(когда)}"), 1)
    eq("хаб закупки: «собирается · N из M» на обеих плитках", html.count("_ordPartsWord(d) || 'заявка'"), 2)
    тик = re.search(r"async function ordLiveTick\(\)\{[\s\S]*?\n\}\n", html)
    eq("открытая страница сама замечает закрывшийся район и правку оператора в районе",
       bool(тик and "!!x.parts" in тик.group(0) and "!!y.wait, (y.op_edit || {}).at || ''" in тик.group(0)), True)
    eq("имена функций на странице по одному",
       [len(re.findall(r"\nfunction " + f + r"\(", html)) for f in ("_ordParts", "_ordPartsChips", "_ordPartsWord", "_ordReviewStrip",
                                                                      "_ordShiftStrip", "_ordDistWait")], [1] * 6)
    новое = "".join(re.findall(r"\nfunction (?:_ordParts|_ordPartsChips|_ordPartsWord|_ordReviewStrip|_ordShiftStrip|_ordDistWait)\([\s\S]*?\n\}\n", html))
    eq("без эмодзи и без кнопок-ссылок", (re.findall(r"[\U0001F000-\U0001FAFF☀-➿⬀-⯿]", новое), "<a " in новое), ([], False))


async def обратно(wire):
    print("── обратно: запросы окна принимает настоящий сервер ───────────")
    await T.завести("ambar_op_order_parts_wire")
    for oid in ("tecom", "bbay"):
        await смена("close", oid)
    виды = ["district_off", "district_on", "edit", "reset"]
    eq("окно прислало все четыре вида запросов", sorted(wire), виды)
    if sorted(wire) != виды:
        return
    src = open(os.path.join(ROOT, "operator_routes.py"), encoding="utf-8").read()
    eq("по зарегистрированным адресам", [f'r.add_post("{wire[k][0]}", ' in src for k in виды], [True] * 4)
    ручка = {"edit": OP.handle_op_order_edit, "reset": OP.handle_op_order_reset,
             "district_off": OP.handle_op_order_district, "district_on": OP.handle_op_order_district}
    st, r = await оп(ручка["edit"], wire["edit"][1])
    eq("правка своего открытого района", (st, r.get("ok"), r["row"]["cells"]["tecom"]["need"]), (200, True, 13))
    st, r = await оп(ручка["district_off"], wire["district_off"][1])
    x = район(await у_старшего(), "tecom")
    eq("район снят, подписан оператором", (st, r.get("off"), (x["off_by"] or {}).get("by"), (x["off_by"] or {}).get("op")), (200, ["tecom"], "Олеся", True))
    st, r = await оп(ручка["district_on"], wire["district_on"][1])
    eq("район возвращён", (st, r.get("off")), (200, []))
    st, r = await оп(ручка["reset"], wire["reset"][1])
    eq("расчёт возвращён", (st, клетки(await у_старшего(), ВЕЗДЕ)["tecom"]), (200, (10, 10, False)))
    чужие = [await оп(ручка[k], {**wire[k][1], "as": "Жанна"}, "Жанна") for k in ("edit", "district_off", "district_on")]
    eq("те же запросы под именем оператора другого района — отказ", [(st, r.get("error")) for st, r in чужие], [(403, "not_yours")] * 3)
    await смена("reopen", "tecom")
    было = await след()
    снова = [await оп(ручка[k], wire[k][1]) for k in ("edit", "district_off", "district_on", "reset")]
    eq("район открыли заново — те же запросы сервер не принимает, в базе ничего",
       ([(st, r.get("error")) for st, r in снова], await след() == было), ([(409, "shift_open")] * 4, True))
    await смена("reopen", "bbay")
    снова = [await оп(ручка[k], wire[k][1]) for k in ("edit", "district_off", "reset")]
    eq("открыли и второй — заявки нет вовсе", [(st, r.get("error")) for st, r in снова], [(409, "order_closed")] * 3)


def статика():
    print("── страница оператора ─────────────────────────────────────────")
    js = open(os.path.join(ROOT, "operator", "order.js"), encoding="utf-8").read()
    eq("окно ходит только в свои пять ручек", sorted(set(re.findall(r"/api/operator/[a-z/]+", js))),
       ["/api/operator/stock/order", "/api/operator/stock/order/agree", "/api/operator/stock/order/district",
        "/api/operator/stock/order/edit", "/api/operator/stock/order/reset"])
    eq("без эмодзи", re.findall(r"[\U0001F000-\U0001FAFF☀-➿⬀-⯿]", js), [])
    eq("поясняющих строк о районах в окне нет: только состояние",
       [w for w in ("Дождитесь", "Чтобы править", "можно будет", "Подождите", "Это чужой район") if w in js], [])
    eq("плитка района, чья смена идёт, заперта в разметке", "${wait ? ' disabled' : ''}" in js, True)
    стр = open(os.path.join(ROOT, "operator", "index.html"), encoding="utf-8").read()
    v = re.search(r'<script src="order\.js\?v=(\d+)"', стр)
    eq("панель подключает новый файл окна, а не оставшийся в телефоне", bool(v and int(v.group(1)) >= 8), True)


async def main():
    await сервер()
    F, S = await состояния()
    wire = окно(F)
    звезда(S)
    await обратно(wire)
    статика()
    print("\nИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
