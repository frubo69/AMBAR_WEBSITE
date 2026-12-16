"""Заявка магазину у операторов — полный инструмент (владелец, 12 дек 2026:
«сейчас же операторы могут редактировать заявку, верно? но сейчас она чуть
сломана … мне надо чтобы у них в руках теперь был полноценный инструмент … с
утра, когда смена закрывается, старший еще спит, операторы должны видеть
заявку, которая поступает на барракуду, и редактировать ее, добавлять/отбавлять
товар, редактировать их количество, иметь возможность предложить не везти на
определенные районы … нажал оператор, что везти на тиком не надо, тогда в стар
заявка редактируется уже с этим условием, хотя старший может и вернуть любой
район обратно если захотел и так же отредактировать и после операторов ее»).

Сервер — mongomock + настоящие operator_routes и stock_routes; окно — настоящий
operator/order.js в node на малом DOM (tools/mini_dom.js): разметку окно пишет
само, нажимаем её же кнопки; время и сеть — по сценарию, а заявка для окна —
ответ настоящей ручки. Люди выдуманы, районы настоящие. Проверяем:

  • оператор правит только заявку, по которой закупают сегодня: не собрана или
    день закупки прошёл — «ждём», правки, сброс и район отбиваются, в базе
    ничего (так 11 дек в отработанную заявку ушло 38 правок);
  • заявка одна на двоих: строки и клетки у оператора те же, что у старшего;
  • добавить позицию, которой в заявке не было; убавить; убрать совсем;
  • район снят оператором — у старшего он выключен с подписью «оператор, имя,
    время», в итог и в файл магазину не идёт; старший возвращает — подписи
    нет; старший снял — оператор видит и может вернуть; последний район снять
    можно — сняты все, в заявке ничего (с 16 дек 2026; до того отказ 409
    last_district); снятие правок выключенных районов не трогает;
  • число, добавленное руками в район, который потом сняли: в клетке ноль, а
    ручное число сервер отдаёт отдельным полем (fix) — «Убрать из заявки» гасит
    и его, и с районом позиция не возвращается; в снятый район, где у позиции
    ничего нет, ноль не идёт;
  • отметка «правил оператор» и хронология — с именем оператора;
  • тест-режим: видно, править нельзя; чужой день, нечисло, чужой район —
    отказ; ручки под охраной и зарегистрированы, правило правки одно со STAR;
  • окно: плитки районов, строки, клетки; серия нажатий — один запрос после
    паузы, список при этом не перерисовывается; ввод числа; район со
    счётчиком в строке; «Не везём сюда» и «Вернуть в заявку»; «Добавить
    позицию»; поиск по каталогу; «Убрать из заявки» и «Вернуть расчёт»; отказ
    сервера; нажатия во время отправки; опрос; «ещё не собрана»; тест-режим;
    закрытие с неушедшей правкой; «закрыл и сразу открыл» при двух правках;
    «−» у нуля; заявку закрыли, пока окно открыто;
  • STAR: у района, снятого оператором, слева от «Вернуть в заявку» — кто и
    когда; открытая страница замечает снятый район.

Этим тестом до выкладки найдены и исправлены: «−» у нулевой клетки ставил
единицу (минус терялся при разборе числа); «закрыл и сразу открыл» при двух
неушедших правках терял вторую (день заявки брался из уже обнулённого окна).

С того же 12 дек 2026 каждый оператор отвечает за свой район (владелец: «чтобы
каждый оператор мог свой район отдельно редактировать, когда его закроют. То
есть, чтобы каждый отвечал за свой район»): клетку, сброс и район правит тот,
чей район, — районный оператор свои, старший оператор все; запрос без имени
или с чужим именем сервер не принимает (403 not_yours). Здесь это учтено так:
районы правят их операторы (ЧЕЙ), сброс оператора снимает правки только его
районов, а окно и «обратно» гоняются от старшего оператора — у него открыты
все районы, и сценарии окна остаются прежними. Сама заявка по районам (район
закрыл смену — его часть открыта, чужой район только виден, «смена идёт») —
tools/test_op_order_parts.py.

    python3 tools/test_op_order_tool.py
"""
import asyncio, io, json, os, re, subprocess, sys, tempfile
from urllib.parse import quote
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN", "AMBAR_MANAGER_IDS", "AMBAR_DRIVER_IDS", "AMBAR_OPERATOR_IDS",
           "AMBAR_SENIOR_STAR_IDS", "AMBAR_DEVICE_IDS"):
    os.environ[_k] = ""                              # пусто, но задано: .env такое не перекроет
os.environ["AMBAR_OWNER_IDS"] = "1"
os.environ["OPERATOR_IDS"] = "501"
import logging
logging.disable(logging.CRITICAL)
from datetime import datetime, timezone                            # noqa: E402
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402

# Состав — выдуманный, до того как его прочтёт кто-то ещё.
import config_staff as staff                                       # noqa: E402
СОСТАВ = [
    {"district": "jvc",     "operator": "Олеся", "drivers": ["Артём"]},
    {"district": "tecom",   "operator": "Олеся", "drivers": ["Виктор"]},
    {"district": "bbay",    "operator": "Жанна", "drivers": ["Денис"]},
    {"district": "silicon", "operator": "Мирон", "drivers": ["Игнат"]},
    {"district": "alguses", "operator": "Мирон", "drivers": ["Лев"]},
]
staff.DISTRICT_STAFF[:] = СОСТАВ
staff.SENIOR_OPERATORS[:] = [{"id": "savva", "name": "Савва", "telegram_id": 0}]
staff.DEVICES[:] = []
staff.DEVICE_BY_TG.clear()
staff.DISPLAY_NAMES.clear()
staff._BASE_OPERATOR = {s["district"]: s["operator"] for s in СОСТАВ}
staff._BASE_DRIVERS = {s["district"]: list(s["drivers"]) for s in СОСТАВ}
staff._BASE_DRIVER_AT = {n: s["district"] for s in СОСТАВ for n in s["drivers"]}
staff._CODE_DRIVERS = {d: list(v) for d, v in staff._BASE_DRIVERS.items()}
staff._CODE_DRIVER_AT = dict(staff._BASE_DRIVER_AT)
for _d, _v in ((staff.DISTRICT_OPERATOR, staff._BASE_OPERATOR), (staff.DISTRICT_DRIVERS, staff._BASE_DRIVERS),
               (staff._ALL_DRIVERS, staff._BASE_DRIVERS)):
    _d.clear(); _d.update({k: (list(v) if isinstance(v, list) else v) for k, v in _v.items()})
staff.SENIOR_BY_TG = {}
staff.SENIOR_IDS = ()

import db, operator_routes as OP, stock_routes as SR, supply_routes as SUP     # noqa: E402
from config_offices import OFFICE_IDS, OFFICE_CODES                            # noqa: E402

FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

ДЕНЬ, ЗАКУП, ПОСЛЕ = "2026-12-11", "2026-12-12", "2026-12-13"     # смена, день закупки, назавтра
T0 = datetime(2026, 12, 11, 0, 0, tzinfo=timezone.utc)
ВЕЗДЕ, ОДИН, ПИВО, НЕТ = "p1", "p5", "p43", "p50"     # во всех районах · только JVC · пиво в B2 · не в заявке
ОП = "/api/operator/stock/order"
ЧЕЙ = {x["district"]: x["operator"] for x in СОСТАВ}     # кто отвечает за район


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def оп(h, body=None, кто="Олеся", тест=False):
    """Ручка оператора мимо подписи телеграма: GET (body=None) или POST."""
    r = make_mocked_request("POST" if body is not None else "GET",
                            ОП + ("" if body is not None else "?as=" + quote(кто)))
    r["op_id"] = 501; r["op_user"] = {"id": 501}; r["op_test"] = тест
    if body is not None:
        r._read_bytes = body if isinstance(body, bytes) else json.dumps(body).encode()
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


async def ст(h, body=None):
    """Ручка STAR от старшего."""
    r = make_mocked_request("POST" if body is not None else "GET", "/api/owner/stock/order")
    r["owner_id"] = 1; r["owner_user"] = {"id": 1}
    if body is not None:
        r._read_bytes = json.dumps(body).encode()
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


async def у_старшего():
    return (await ст(SR.handle_order))[1]


async def у_оператора(кто="Олеся", тест=False):
    return (await оп(OP.handle_op_order, кто=кто, тест=тест))[1]


def строка(d, pid):
    return next(r for r in d["all_rows"] if r["id"] == pid)


def район(d, oid):
    return next(x for x in d["districts"] if x["id"] == oid)


async def хроника(*виды):
    return [(e.get("kind"), e.get("district") or "", e.get("who") or "", e.get("note") or "")
            for e in await db._db.supply_events.find({"kind": {"$in": list(виды)}}).sort("at", 1).to_list(length=500)]


async def след():
    """Всё, что правка заявки оставляет в базе: клетки, снятые районы, отметки, хроника."""
    return (json.dumps(await db._db.zayavka_edits.find({}).to_list(length=50), default=str, sort_keys=True),
            await db._db.supply_events.count_documents({}))


async def завести(имя):
    """Смена ДЕНЬ: полка и нормы такие, что заявка просит 55 единиц в трёх позициях."""
    db._db = AsyncMongoMockClient()[имя]
    cat = SR._catalog()
    SR._biz_day = lambda *a, **k: ДЕНЬ
    SR._cal_day = lambda *a, **k: ЗАКУП
    async def _sug(district, day, detail=False):      # расчёт по продажам здесь не проверяем
        return {}
    SR._suggested_norms = _sug
    SR.base_drop()
    for oid in OFFICE_IDS:
        await db.save_stock_count(oid, ДЕНЬ, {"district": oid, "day": ДЕНЬ, "counted_at": T0.isoformat(),
            "first_time": True, "counted_by": 0,
            "lines": [{"id": p, "name": cat[p]["name"], "price": 100, "unit": SR._unit(cat[p]),
                       "actual": q, "counted": True} for p, q in ((ВЕЗДЕ, 0), (ОДИН, 1), (ПИВО, 0.5), (НЕТ, 2))]})
        await db.set_stock_norm(oid, ВЕЗДЕ, 10, 1)                 # полка 0, норма 10 — просит 10
    await db.set_stock_norm("jvc", ОДИН, 4, 1)                     # полка 1, норма 4 — просит 3
    await db.set_stock_norm("bbay", ПИВО, 2, 1)                    # полка 0,5 коробки, норма 2 — просит 2
    return cat


async def сервер():
    cat = await завести("ambar_op_order_tool")
    eq("каталог: позиции опыта на месте",
       [(cat[p]["cat"], SR._unit(cat[p])) for p in (ВЕЗДЕ, ОДИН, ПИВО, НЕТ)],
       [("Водка", 1), ("Водка", 1), ("Пиво", 24), ("Ром", 1)])

    print("── заявка не собрана: править нечего ──────────────────────────")
    st, v = await оп(OP.handle_op_order)
    eq("ручка отвечает «ждём»: заявки нет, править нельзя",
       (st, v.get("wait"), v.get("can_edit"), v.get("day"), v.get("rows"), v.get("all_rows"), v.get("districts")),
       (200, True, False, "", [], [], []))
    eq("свои районы оператора известны и без заявки", v.get("mine"), ["jvc", "tecom"])
    было = await след()
    for имя, h, body in (
            ("правка клетки", OP.handle_op_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "jvc", "qty": "3", "as": "Олеся"}),
            ("сброс", OP.handle_op_order_reset, {"day": ДЕНЬ, "id": ВЕЗДЕ, "as": "Олеся"}),
            ("район", OP.handle_op_order_district, {"day": ДЕНЬ, "district": "tecom", "off": True, "as": "Олеся"})):
        st, r = await оп(h, body)
        eq(f"несобранную заявку не правят: {имя}", (st, r.get("error")), (409, "order_closed"))
    eq("и в базе от этих попыток ничего", await след(), было)

    print("── собрана, закупка сегодня: одна заявка на двоих ─────────────")
    await SR.freeze_order(ДЕНЬ)
    eq("заявка собрана на завтра от дня смены: открыта целиком, не по районам", (await SR.order_now()),
       {"day": ДЕНЬ, "buy_day": ЗАКУП, "live": True, "parts": False, "ready": list(OFFICE_IDS)})
    st, v = await оп(OP.handle_op_order)
    eq("оператор читает её и может править",
       (st, v.get("wait"), v.get("can_edit"), v.get("day"), v.get("buy_day"), v.get("mine")),
       (200, False, True, ДЕНЬ, ЗАКУП, ["jvc", "tecom"]))
    s = await у_старшего()
    клетки = lambda d: [(r["id"], {o: (c["need"], c["calc"]) for o, c in r["cells"].items()}) for r in d["all_rows"]]
    eq("строки и клетки те же, что у старшего", клетки(v) == клетки(s), True)
    eq("каталог целиком, табака нет", (len(v["all_rows"]), len(s["all_rows"]),
                                       sum(1 for p in cat.values() if p.get("cat") != "Сигареты")),
       (len(s["all_rows"]), len(v["all_rows"]), len(v["all_rows"])))
    eq("в заявке три позиции, по убыванию", [(r["id"], r["need_total"]) for r in v["rows"]],
       [(ВЕЗДЕ, 50), (ОДИН, 3), (ПИВО, 2)])
    eq("итог", (v["total_qty"], s["total_qty"]), (55, 55))
    eq("районы — все пять, никто не выключен", [(x["id"], x["off"], x["off_by"]) for x in v["districts"]],
       [(o, False, None) for o in OFFICE_IDS])
    eq("другой оператор видит ту же заявку и свои районы",
       ((await у_оператора("Мирон"))["mine"], клетки(await у_оператора("Мирон")) == клетки(s)),
       (["silicon", "alguses"], True))
    eq("закрыли смену до полуночи — заявка на завтра уже правится",
       [setattr(SR, "_cal_day", lambda *a, **k: ДЕНЬ), (await SR.order_now())["live"],
        setattr(SR, "_cal_day", lambda *a, **k: ЗАКУП)][1], True)

    print("── добавить, убавить, убрать ──────────────────────────────────")
    eq("позиции в заявке нет ни в одном районе", (строка(v, НЕТ)["need_total"], НЕТ in [r["id"] for r in v["rows"]]), (0, False))
    st, r = await оп(OP.handle_op_order_edit, {"day": ДЕНЬ, "id": НЕТ, "district": "silicon", "qty": "6", "as": "Мирон"}, "Мирон")
    eq("оператор добавил её в район", (st, r.get("ok"), r["row"]["need_total"], r["row"]["cells"]["silicon"]["need"],
                                        r["row"]["cells"]["silicon"]["calc"], r["row"]["cells"]["silicon"]["edited"]),
       (200, True, 6, 6, 0, True))
    s = await у_старшего()
    eq("у старшего она в заявке, итог вырос", (НЕТ in [x["id"] for x in s["rows"]], s["total_qty"], строка(s, НЕТ)["edited"]),
       (True, 61, True))
    eq("отметка «правил оператор» — его именем", ((s.get("op_edit") or {}).get("by"), (s.get("op_edit") or {}).get("n")), ("Мирон", 1))
    eq("в хронологии — оператор, район и число",
       (await хроника("order_edit"))[-1], ("order_edit", "silicon", "Мирон · оператор", cat[НЕТ]["name"] + " · 6"))
    st, r = await оп(OP.handle_op_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "tecom", "qty": "4", "as": "Олеся"})
    eq("убавил в своём районе", (st, r["row"]["cells"]["tecom"]["need"], r["row"]["cells"]["tecom"]["calc"], r["row"]["need_total"]),
       (200, 4, 10, 44))
    было = await след()
    st, r = await оп(OP.handle_op_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "bbay", "qty": "17", "as": "Олеся"})
    eq("чужой район оператор не правит (с 12 дек: каждый отвечает за свой)", (st, r.get("error"), await след() == было),
       (403, "not_yours", True))
    st, r = await оп(OP.handle_op_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "bbay", "qty": "17", "as": "Жанна"}, "Жанна")
    eq("прибавил хозяин района", (st, r["row"]["cells"]["bbay"]["need"], r["row"]["need_total"]), (200, 17, 51))
    st, r = await оп(OP.handle_op_order_edit, {"day": ДЕНЬ, "id": ОДИН, "district": "jvc", "qty": "0", "as": "Олеся"})
    eq("обнулил единственную клетку позиции", (st, r["row"]["need_total"], r["row"]["edited"], r["row"]["calc_total"]), (200, 0, True, 3))
    s = await у_старшего()
    eq("у старшего её нет в заявке, а в каталоге она с расчётом",
       (ОДИН in [x["id"] for x in s["rows"]], строка(s, ОДИН)["need_total"], строка(s, ОДИН)["cells"]["jvc"]["calc"]), (False, 0, 3))
    eq("итог у старшего: 50 − 6 + 7 + 6 − 3 + 2", (s["total_qty"], (await у_оператора())["total_qty"]), (59, 59))
    st, r = await оп(OP.handle_op_order_edit, {"day": ДЕНЬ, "id": ОДИН, "district": "jvc", "qty": "", "as": "Олеся"})
    eq("пустое число возвращает расчёт клетки", (st, r["row"]["cells"]["jvc"]["need"], r["row"]["cells"]["jvc"]["edited"]), (200, 3, False))
    st, r = await оп(OP.handle_op_order_reset, {"day": ДЕНЬ, "id": ВЕЗДЕ, "as": "Олеся"})
    s = await у_старшего()
    eq("«Вернуть расчёт» по позиции — в своих районах: чужая правка осталась",
       (st, строка(s, ВЕЗДЕ)["cells"]["tecom"]["need"], строка(s, ВЕЗДЕ)["cells"]["bbay"]["need"]), (200, 10, 17))
    st, r = await оп(OP.handle_op_order_reset, {"day": ДЕНЬ, "id": ВЕЗДЕ, "as": "Жанна"}, "Жанна")
    s = await у_старшего()
    eq("хозяин района вернул и её — позиция как собрана",
       (st, строка(s, ВЕЗДЕ)["need_total"], строка(s, ВЕЗДЕ)["edited"], строка(s, НЕТ)["need_total"]), (200, 50, False, 6))
    st, r = await ст(SR.handle_order_edit, {"day": ДЕНЬ, "id": НЕТ, "district": "silicon", "qty": "2", "as": "Тест-старший"})
    eq("старший правит после оператора — оператор видит его число",
       (st, строка(await у_оператора(), НЕТ)["cells"]["silicon"]["need"]), (200, 2))

    print("── оператор снял район ────────────────────────────────────────")
    до = (await у_старшего())["total_qty"]
    n_до = ((await у_старшего()).get("op_edit") or {}).get("n")
    st, r = await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": "tecom", "off": True, "as": "Олеся"})
    eq("сервер принял", (st, r.get("ok"), r.get("off")), (200, True, ["tecom"]))
    s = await у_старшего()
    x = район(s, "tecom")
    eq("у старшего район выключен, и записано, что это оператор",
       (x["off"], (x["off_by"] or {}).get("by"), (x["off_by"] or {}).get("op"), bool(re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d", (x["off_by"] or {}).get("at") or ""))),
       (True, "Олеся", True, True))
    eq("остальные районы на месте, подписи у них нет", [(y["id"], y["off"], y["off_by"]) for y in s["districts"] if y["id"] != "tecom"],
       [(o, False, None) for o in OFFICE_IDS if o != "tecom"])
    к = строка(s, ВЕЗДЕ)["cells"]["tecom"]
    eq("в клетках района ноль, расчёт виден", (к["need"], к["calc"], к["off"]), (0, 10, True))
    eq("итог меньше ровно на район", (s["total_qty"], до - s["total_qty"]), (до - 10, 10))
    eq("это правка оператора: отметка сдвинулась", ((s.get("op_edit") or {}).get("by"), (s.get("op_edit") or {}).get("n")), ("Олеся", n_до + 1))
    eq("в хронологии — «район снят», оператором", (await хроника("order_off", "order_on"))[-1], ("order_off", "tecom", "Олеся · оператор", ""))
    eq("оператор видит то же", [(y["id"], y["off"], (y["off_by"] or {}).get("by"), (y["off_by"] or {}).get("op"))
                                 for y in (await у_оператора("Жанна"))["districts"] if y["off"]], [("tecom", True, "Олеся", True)])
    raw, _ = await SUP._build_book(ДЕНЬ)
    from openpyxl import load_workbook
    ws = load_workbook(io.BytesIO(raw)).active
    шапка = next([c.value for c in row] for row in ws.iter_rows(min_row=1, max_row=8) if "№" in [c.value for c in row])
    eq("в файле магазину колонки снятого района нет, остальные четыре есть",
       [o for o in OFFICE_IDS if any(str(v).startswith(OFFICE_CODES[o] + " ") for v in шапка if v)],
       [o for o in OFFICE_IDS if o != "tecom"])
    st, r = await оп(OP.handle_op_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "tecom", "qty": "0", "as": "Олеся"})
    eq("клетку снятого района обнулить можно («Убрать из заявки»): пока район снят, в ней ноль",
       (st, r["row"]["cells"]["tecom"]["need"], r["row"]["cells"]["tecom"]["off"]), (200, 0, True))

    print("── старший возвращает район и правит дальше ───────────────────")
    st, r = await ст(SR.handle_order_district, {"day": ДЕНЬ, "district": "tecom", "off": False, "as": "Тест-старший"})
    s = await у_старшего()
    eq("вернул", (st, r.get("off"), район(s, "tecom")["off"], район(s, "tecom")["off_by"]), (200, [], False, None))
    eq("подписи нет и у оператора", [(y["off"], y["off_by"]) for y in (await у_оператора())["districts"]], [(False, None)] * 5)
    eq("в хронологии — «район возвращён», старшим", (await хроника("order_off", "order_on"))[-1], ("order_on", "tecom", "Тест-старший", ""))
    eq("убранная позиция в возвращённый район не вернулась",
       (строка(s, ВЕЗДЕ)["cells"]["tecom"]["need"], строка(s, ВЕЗДЕ)["cells"]["tecom"]["edited"]), (0, True))
    st, r = await ст(SR.handle_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "tecom", "qty": "8", "as": "Тест-старший"})
    eq("старший поправил после возврата — оператор видит", (st, строка(await у_оператора(), ВЕЗДЕ)["cells"]["tecom"]["need"]), (200, 8))
    await ст(SR.handle_order_reset, {"day": ДЕНЬ, "as": "Тест-старший"})

    print("── число, добавленное руками в район, который потом сняли ─────")
    await оп(OP.handle_op_order_edit, {"day": ДЕНЬ, "id": НЕТ, "district": "alguses", "qty": "3", "as": "Мирон"}, "Мирон")
    v = await у_оператора()
    eq("ручное число клетки сервер отдаёт отдельным полем; у нетронутых клеток его нет",
       (строка(v, НЕТ)["cells"]["alguses"]["fix"], строка(v, НЕТ)["cells"]["jvc"]["fix"], строка(v, ВЕЗДЕ)["cells"]["alguses"]["fix"]),
       (3, None, None))
    await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": "alguses", "off": True, "as": "Мирон"}, "Мирон")
    v = await у_оператора()
    к = строка(v, НЕТ)["cells"]["alguses"]
    eq("район сняли: в клетке ноль и «не правлено» — а что вернётся с районом, видно по полю",
       (к["need"], к["edited"], к["calc"], к["fix"], строка(v, НЕТ)["need_total"]), (0, False, 0, 3, 0))
    eq("у клетки с расчётом в снятом районе ручного числа нет, расчёт виден",
       (строка(v, ВЕЗДЕ)["cells"]["alguses"]["fix"], строка(v, ВЕЗДЕ)["cells"]["alguses"]["calc"]), (None, 10))
    eq("у старшего поле то же", строка(await у_старшего(), НЕТ)["cells"]["alguses"]["fix"], 3)
    st, r = await оп(OP.handle_op_order_edit, {"day": ДЕНЬ, "id": НЕТ, "district": "alguses", "qty": "0", "as": "Мирон"}, "Мирон")
    eq("оператор погасил его, не возвращая район", (st, r["row"]["cells"]["alguses"]["fix"]), (200, 0))
    await ст(SR.handle_order_district, {"day": ДЕНЬ, "district": "alguses", "off": False, "as": "Тест-старший"})
    s = await у_старшего()
    eq("район вернули — позиция в заявку не вернулась, остальное на месте",
       (строка(s, НЕТ)["need_total"], НЕТ in [x["id"] for x in s["rows"]], строка(s, ВЕЗДЕ)["cells"]["alguses"]["need"], s["total_qty"]),
       (0, False, 10, 55))
    await ст(SR.handle_order_reset, {"day": ДЕНЬ, "as": "Тест-старший"})

    print("── старший снял район сам ─────────────────────────────────────")
    st, r = await ст(SR.handle_order_district, {"day": ДЕНЬ, "district": "bbay", "off": True, "as": "Тест-старший"})
    x = район(await у_оператора(), "bbay")
    eq("оператор видит: выключен, и не оператором", (st, x["off"], (x["off_by"] or {}).get("op"), (x["off_by"] or {}).get("by")),
       (200, True, False, "Тест-старший"))
    st, r = await ст(SR.handle_order_district, {"day": ДЕНЬ, "district": "silicon", "off": True})
    x = район(await у_оператора(), "silicon")
    eq("STAR имени не прислал — время есть, имени нет", (st, x["off"], (x["off_by"] or {}).get("op"), (x["off_by"] or {}).get("by"),
                                                         bool((x["off_by"] or {}).get("at"))), (200, True, False, "", True))
    st, r = await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": "bbay", "off": False, "as": "Жанна"}, "Жанна")
    eq("оператор может вернуть и район, снятый старшим", (st, r.get("off"), район(await у_старшего(), "bbay")["off_by"]),
       (200, ["silicon"], None))
    eq("в хронологии — оператором", (await хроника("order_off", "order_on"))[-1], ("order_on", "bbay", "Жанна · оператор", ""))
    await ст(SR.handle_order_district, {"day": ДЕНЬ, "district": "silicon", "off": False})

    print("── прежняя страница, последний район, снятие правок ───────────")
    было = await след()
    st, r = await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": "jvc", "off": True})
    eq("страница без имени: чей район — не узнать, отказ, в базе ничего (с 12 дек)", (st, r.get("error"), await след() == было),
       (403, "not_yours", True))
    st, r = await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": "jvc", "off": True, "as": "Олеся"})
    x = район(await у_старшего(), "jvc")
    eq("свой район снят, оператором", (st, x["off"], (x["off_by"] or {}).get("op"), (x["off_by"] or {}).get("by")),
       (200, True, True, "Олеся"))
    eq("в хронологии — оператор по имени", (await хроника("order_off", "order_on"))[-1], ("order_off", "jvc", "Олеся · оператор", ""))
    for o in ("bbay", "silicon", "alguses"):
        st, r = await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": o, "off": True, "as": ЧЕЙ[o]}, ЧЕЙ[o])
    eq("четыре района сняты", (st, r.get("off")), (200, ["alguses", "bbay", "jvc", "silicon"]))
    eq("один район везём", (await у_старшего())["total_qty"], 10)
    st, r = await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": "tecom", "off": True, "as": "Олеся"})
    eq("последний район снять можно — сняты все, в заявке ничего (до 16 дек 2026 был отказ 409 last_district)",
       (st, r.get("off"), r.get("total_qty"), (await у_старшего())["total_qty"]),
       (200, ["alguses", "bbay", "jvc", "silicon", "tecom"], 0, 0))
    eq("в хронологии — оператор по имени", (await хроника("order_off", "order_on"))[-1], ("order_off", "tecom", "Олеся · оператор", ""))
    st, r = await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": "tecom", "off": False, "as": "Олеся"})
    eq("последний вернули — один район везём", (st, r.get("off"), (await у_старшего())["total_qty"]),
       (200, ["alguses", "bbay", "jvc", "silicon"], 10))
    await db.zayavka_edit_set(ДЕНЬ, ВЕЗДЕ, "tecom", 3)
    st, r = await ст(SR.handle_order_reset, {"day": ДЕНЬ, "as": "Тест-старший"})
    s = await у_старшего()
    eq("старший снял правки — снятые районы и их подписи остались",
       (st, s["total_qty"], s["off"], [(y["off_by"] or {}).get("op") for y in s["districts"] if y["off"]]),
       (200, 10, ["alguses", "bbay", "jvc", "silicon"], [True, True, True, True]))
    for o in ("jvc", "bbay", "silicon", "alguses"):
        await оп(OP.handle_op_order_district, {"day": ДЕНЬ, "district": o, "off": False, "as": ЧЕЙ[o]}, ЧЕЙ[o])
    s = await у_старшего()
    eq("вернули все — заявка как собрана", (s["total_qty"], s["off"], [y["off_by"] for y in s["districts"]]), (55, [], [None] * 5))
    док = await db._db.zayavka_edits.find_one({"_id": ДЕНЬ}) or {}
    eq("в базе подписей не осталось", (док.get("off"), док.get("off_by")), ([], {}))

    print("── чужое и кривое ─────────────────────────────────────────────")
    было = await след()
    for имя, h, body, ждём in (
            ("вчерашний день в запросе", OP.handle_op_order_edit, {"day": "2026-12-10", "id": ВЕЗДЕ, "district": "jvc", "qty": "1", "as": "Олеся"}, (409, "order_closed")),
            ("запрос без дня", OP.handle_op_order_edit, {"id": ВЕЗДЕ, "district": "jvc", "qty": "1", "as": "Олеся"}, (409, "order_closed")),
            ("район в чужом дне", OP.handle_op_order_district, {"day": ЗАКУП, "district": "jvc", "off": True, "as": "Олеся"}, (409, "order_closed")),
            ("сброс в чужом дне", OP.handle_op_order_reset, {"day": "2026-12-10", "as": "Олеся"}, (409, "order_closed")),
            ("нет такой позиции", OP.handle_op_order_edit, {"day": ДЕНЬ, "id": "нет-такой", "district": "jvc", "qty": "1", "as": "Олеся"}, (400, "unknown_product")),
            ("нет такого района в правке", OP.handle_op_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "марс", "qty": "1", "as": "Олеся"}, (400, "unknown_district")),
            ("нечисло", OP.handle_op_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "jvc", "qty": "много", "as": "Олеся"}, (400, "bad_qty")),
            ("нет такого района в снятии", OP.handle_op_order_district, {"day": ДЕНЬ, "district": "марс", "off": True, "as": "Олеся"}, (400, "unknown_district")),
            ("не JSON", OP.handle_op_order_district, b"{district", (400, "invalid_json")),
            ("список вместо объекта", OP.handle_op_order_edit, b"[1, 2]", (400, "invalid_json"))):
        st, r = await оп(h, body)
        eq(f"отказ: {имя}", (st, r.get("error")), ждём)
    eq("ни одна из попыток до базы не дошла", await след(), было)
    st, r = await оп(OP.handle_op_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "jvc", "qty": "12,4", "as": "Олеся"})
    eq("число с запятой округляется до целого", (st, r["row"]["cells"]["jvc"]["need"]), (200, 12))
    st, r = await оп(OP.handle_op_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "jvc", "qty": "123456", "as": "Олеся"})
    eq("потолок 9 999", (st, r["row"]["cells"]["jvc"]["need"]), (200, 9999))
    await оп(OP.handle_op_order_reset, {"day": ДЕНЬ, "id": ВЕЗДЕ, "as": "Олеся"})

    print("── тест-режим: видно, править нельзя ──────────────────────────")
    st, v = await оп(OP.handle_op_order, тест=True)
    eq("заявка видна, can_edit нет", (st, v.get("wait"), v.get("can_edit"), len(v["rows"]), v["total_qty"]), (200, False, False, 3, 55))
    было = await след()
    for имя, h, body in (
            ("правка", OP.handle_op_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "jvc", "qty": "3", "as": "Олеся"}),
            ("сброс", OP.handle_op_order_reset, {"day": ДЕНЬ, "as": "Олеся"}),
            ("район", OP.handle_op_order_district, {"day": ДЕНЬ, "district": "tecom", "off": True, "as": "Олеся"})):
        st, r = await оп(h, body, тест=True)
        eq(f"из тест-режима не правят: {имя}", (st, r.get("error")), (403, "test_mode"))
    eq("и в базе ничего", await след(), было)

    print("── день закупки прошёл; собрана новая ─────────────────────────")
    SR._cal_day = lambda *a, **k: ПОСЛЕ
    st, v = await оп(OP.handle_op_order)
    eq("назавтра вчерашнюю заявку оператору не показываем", (st, v.get("wait"), v.get("can_edit"), v.get("rows"), v.get("mine")),
       (200, True, False, [], ["jvc", "tecom"]))
    было = await след()
    for имя, h, body in (
            ("правка", OP.handle_op_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "jvc", "qty": "3", "as": "Олеся"}),
            ("сброс", OP.handle_op_order_reset, {"day": ДЕНЬ, "id": ВЕЗДЕ, "as": "Олеся"}),
            ("район", OP.handle_op_order_district, {"day": ДЕНЬ, "district": "tecom", "off": True, "as": "Олеся"})):
        st, r = await оп(h, body)
        eq(f"и не правим — и с оставшейся открытой страницы: {имя}", (st, r.get("error")), (409, "order_closed"))
    eq("отработанная заявка не тронута", await след(), было)
    st, r = await ст(SR.handle_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "jvc", "qty": "9", "as": "Тест-старший"})
    eq("старшему прошлую заявку править никто не закрывал", (st, r["row"]["cells"]["jvc"]["need"]), (200, 9))
    SR._biz_day = lambda *a, **k: ЗАКУП
    await SR.freeze_order(ЗАКУП)
    st, v = await оп(OP.handle_op_order)
    eq("закрыли смену — собрана новая, оператор видит её", (st, v.get("wait"), v.get("day"), v.get("buy_day"), v.get("can_edit")),
       (200, False, ЗАКУП, ПОСЛЕ, True))
    eq("она чистая: ни правок, ни снятых районов вчерашней", (v["off"], v["edited_count"], [y["off_by"] for y in v["districts"]]),
       ([], 0, [None] * 5))
    st, r = await оп(OP.handle_op_order_edit, {"day": ДЕНЬ, "id": ВЕЗДЕ, "district": "jvc", "qty": "3", "as": "Олеся"})
    eq("правка во вчерашнюю с незакрытой страницы — отказ", (st, r.get("error")), (409, "order_closed"))
    st, r = await оп(OP.handle_op_order_district, {"day": ЗАКУП, "district": "tecom", "off": True, "as": "Олеся"})
    eq("а новую правят: район снят", (st, r.get("off")), (200, ["tecom"]))
    eq("вчерашней это не коснулось", (await db.zayavka_off(ДЕНЬ)), [])

    print("── охрана и один путь правки ──────────────────────────────────")
    src = open(os.path.join(ROOT, "operator_routes.py"), encoding="utf-8").read()
    # пятая — согласование района (tools/test_op_order_review.py)
    eq("пять ручек заявки под охраной оператора", len(re.findall(r"@require_operator\s+async def handle_op_order", src)), 5)
    for имя, цель in (("handle_op_order_edit", "handle_order_edit"), ("handle_op_order_reset", "handle_order_reset"),
                      ("handle_op_order_district", "handle_order_district")):
        i = src.index(f"async def {имя}")
        кусок = src[i:src.index("\n\n\n", i)]
        eq(f"{имя}: сперва проверка «какую заявку правят», потом обработчик склада, своей копии нет",
           (кусок.index("_op_order_gate(request") < кусок.index(f"stock_routes.{цель})(request)"),
            "zayavka_" in кусок), (True, False))
    eq("ручки зарегистрированы", all(s in src for s in (
        'r.add_get("/api/operator/stock/order", handle_op_order)',
        'r.add_post("/api/operator/stock/order/edit", handle_op_order_edit)',
        'r.add_post("/api/operator/stock/order/reset", handle_op_order_reset)',
        'r.add_post("/api/operator/stock/order/district", handle_op_order_district)')), True)
    r = make_mocked_request("POST", ОП + "/district")
    r._read_bytes = json.dumps({"day": ЗАКУП, "district": "jvc", "off": True}).encode()
    resp = await OP.handle_op_order_district(r)
    eq("без входа ручка района закрыта", (resp.status in (401, 403), await db.zayavka_off(ЗАКУП)), (True, ["tecom"]))
    ssrc = open(os.path.join(ROOT, "stock_routes.py"), encoding="utf-8").read()
    eq("ручки STAR остались под охраной владельца",
       len(re.findall(r"@require_owner\s+async def handle_order_(?:edit|district|reset)\(", ssrc)), 3)
    return cat


# ── окно: настоящий operator/order.js на малом DOM ───────────────────────────
УЗЕЛ = r"""
const fs = require('fs');
const {makeDocument} = require(process.argv[2]);
const SRC = fs.readFileSync(process.argv[3], 'utf8');
const FIX = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));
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

  const document = makeDocument();
  const toasts = [], pickers = [];
  globalThis.window = globalThis; globalThis.document = document; globalThis.curOp = 'Савва';
  window.toast = t => toasts.push(t); window.haptic = () => {}; window.showOv = id => pickers.push(id);
  window.loadFail = fn => '<div class="lf" data-retry="' + fn + '"></div>';

  // сервер — по сценарию; заявка — ответ настоящей ручки, правила пересчёта — её же
  const copy = x => JSON.parse(JSON.stringify(x));
  const srv = copy(FIX), fix = {}, offBy = new Map();
  const AT = '2026-12-12T02:31:00.123000';          // как отдаёт сервер: UTC без пояса; 06:31 по Дубаю
  function recalc(){
    for(const d of srv.districts){ d.off = offBy.has(d.id); d.off_by = offBy.get(d.id) || null; }
    let total = 0, edited = 0;
    for(const r of srv.all_rows){
      let sum = 0, ed = false;
      for(const d of srv.districts){
        const c = r.cells[d.id], k = r.id + '|' + d.id;
        let need = k in fix ? fix[k] : c.calc;
        if(k in fix && need !== c.calc) ed = true;
        if(d.off) need = 0;
        c.fix = k in fix ? fix[k] : null;
        c.need = need; c.off = d.off; c.edited = (k in fix) && need !== c.calc;
        // число оператора, которое отступает от расчёта, сервер помечает (cell.op): здесь правит только оператор
        if((k in fix) && fix[k] !== c.calc) c.op = true; else delete c.op;
        sum += need;
      }
      r.need_total = sum; r.edited = ed; total += sum; if(ed) edited++;
    }
    srv.all_rows.sort((a, b) => b.need_total - a.need_total || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
    srv.rows = srv.all_rows.filter(r => r.need_total > 0);
    srv.off = srv.districts.filter(d => d.off).map(d => d.id).sort();
    srv.total_qty = total; srv.edited_count = edited;
  }
  let canEdit = true, mode = 'ok';
  const WAIT = () => ({wait: true, can_edit: false, mine: FIX.mine, day: '', buy_day: '', rows: [], all_rows: [],
                       districts: [], off: [], total_qty: 0, edited_count: 0});
  const calls = [], bodies = [], waiting = []; let from = 0;
  const boom = (status, payload) => Object.assign(new Error('operator api ' + status), {status, payload});
  function apply(kind, b){
    if(b.day !== srv.day) throw boom(409, {error: 'order_closed'});
    if(kind === 'edit'){
      const k = b.id + '|' + b.district;
      if(b.qty === '' || b.qty == null) delete fix[k];
      else fix[k] = Math.max(0, Math.min(9999, Math.round(parseFloat(String(b.qty).replace(',', '.')))));
      recalc();
      return {ok: true, row: copy(srv.all_rows.find(r => r.id === b.id)), total_qty: srv.total_qty,
              edited_count: srv.edited_count, rows_count: srv.rows.length};
    }
    if(kind === 'reset'){
      Object.keys(fix).forEach(k => { if(!b.id || k.startsWith(b.id + '|')) delete fix[k]; });
      recalc();
      return {ok: true, total_qty: srv.total_qty, edited_count: srv.edited_count, rows: copy(srv.rows), districts: copy(srv.districts)};
    }
    if(b.off) offBy.set(b.district, {by: b.as || '', op: true, at: AT}); else offBy.delete(b.district);
    recalc();
    return {ok: true, off: copy(srv.off), districts: copy(srv.districts), total_qty: srv.total_qty, rows_count: srv.rows.length};
  }
  window.opApi = {opFetch(path, opt){
    opt = opt || {};
    if((opt.method || 'GET') === 'GET'){
      calls.push(['GET', path, (opt.params || {}).as]);
      if(mode === 'getfail') return Promise.reject(boom(500));
      if(mode === 'wait' || mode === 'closed') return Promise.resolve(WAIT());
      return Promise.resolve(Object.assign(copy(srv), {wait: false, can_edit: canEdit, mine: FIX.mine}));
    }
    const b = opt.body || {}, kind = path.split('/').pop();
    calls.push(['POST', kind, b.as, b.day, kind === 'district' ? b.district : b.id,
                kind === 'edit' ? b.district : kind === 'district' ? b.off : null, kind === 'edit' ? b.qty : null]);
    bodies.push([kind + (kind === 'district' ? (b.off ? '_off' : '_on') : ''), path, copy(b)]);
    if(mode === 'fail') return Promise.reject(boom(500));
    if(mode === 'closed') return Promise.reject(boom(409, {error: 'order_closed'}));
    const run = () => { try{ return Promise.resolve(apply(kind, b)); }catch(e){ return Promise.reject(e); } };
    if(mode === 'slow') return new Promise((res, rej) => waiting.push(() => run().then(res, rej)));
    return run();
  }};
  const since = () => { const x = calls.slice(from); from = calls.length; return x; };
  const G = ['GET', '/api/operator/stock/order', 'Савва'];
  const E = (pid, d, qty) => ['POST', 'edit', 'Савва', srv.day, pid, d, qty];
  const D = (d, off) => ['POST', 'district', 'Савва', srv.day, d, off, null];
  const R = pid => ['POST', 'reset', 'Савва', srv.day, pid, null, null];
  o.G = G; o.day = srv.day;

  (0, eval)(SRC);
  const N = window.opOrd;
  const $ = id => document.getElementById(id);
  const T = el => el ? el.textContent.replace(/\s+/g, ' ').trim() : null;
  const body = () => $('ozvBody');
  const sub = () => T($('ozvSub'));
  // подвал — подписи его кнопок: с 12 дек 2026 в своём районе их две («Добавить позицию | Согласовать»)
  const foot = () => { const f = $('ozvFt'); return f ? f.querySelectorAll('button').map(T).join(' | ') : null; };
  const shown = () => $('ozvOv').classList.contains('show');
  const tiles = () => $('ozvStrip').querySelectorAll('.ozv-d').map(e => [T(e.querySelector('.ozv-dc')), T(e.querySelector('.ozv-dn')), e.className]);
  const tile = id => $('ozvStrip').querySelectorAll('.ozv-d').find(e => e.getAttribute('onclick').includes("'" + id + "'"));
  const rowEl = pid => $('ozv-r-' + pid);
  const head = pid => rowEl(pid).querySelector('.ozv-ah');
  const rowsA = () => body().querySelectorAll('.ozv-a').map(e => [e.id.slice(6), T(e.querySelector('.ozv-ah .ozv-v')),
    T(e.querySelector('.ozv-ah .ozv-b i')), e.className]);
  const rowsD = () => body().querySelectorAll('.ozv-r').map(e => { const i = e.querySelector('.ozv-st input');
    return [e.id.slice(6), i ? i.value : T(e.querySelector('.ozv-v')), T(e.querySelector('.ozv-b i')), e.className, !!i]; });
  const cellEl = (pid, d) => rowEl(pid).querySelector('.ozv-c[data-d="' + d + '"]');
  const cellsOf = pid => rowEl(pid).querySelectorAll('.ozv-c').map(c => { const i = c.querySelector('input'), st = c.querySelector('.ozv-st');
    return [c.dataset.d, T(c.querySelector('.ozv-cn i')), i ? i.value : T(c.querySelector('.ozv-v')), c.className, st ? st.className : null]; });
  const val = (pid, d) => (d ? cellEl(pid, d) : rowEl(pid)).querySelector('input').value;
  const more = (pid, d) => (d ? cellEl(pid, d) : rowEl(pid)).querySelector('button[aria-label="Больше"]');
  const less = (pid, d) => (d ? cellEl(pid, d) : rowEl(pid)).querySelector('button[aria-label="Меньше"]');
  const acts = pid => rowEl(pid).querySelectorAll('.ozv-acts button').map(T);
  const act = (pid, text) => rowEl(pid).querySelectorAll('.ozv-acts button').find(b => T(b).startsWith(text));
  const footBtn = () => $('ozvFt').querySelector('button');
  const poll = async () => { [...intervals.values()][0].fn(); await settle(); };
  const name = id => srv.districts.find(d => d.id === id).name;
  const code = id => srv.districts.find(d => d.id === id).code;
  const P1 = 'p1', P5 = 'p5', BEER = 'p43', NONE = 'p50';
  o.names = srv.districts.map(d => [d.id, d.code, d.name]);

  // ── 1. открыли ──
  await N.open(); await settle();
  o.open = {calls: since(), shown: shown(), sub: sub(), tiles: tiles(), rows: rowsA(), foot: foot(),
            polls: [...intervals.values()].map(t => t.ms), search: !!$('ozvQ'), bar: T($('ozvBar')),
            imgs: body().querySelectorAll('.ozv-img img').map(i => i.getAttribute('src')).slice(0, 1)};

  // ── 2. «Все»: строка раскрывается в клетки районов, серия нажатий — один запрос ──
  head(P1).click();
  o.panel = {cells: cellsOf(P1), acts: acts(P1), cls: rowEl(P1).className, others: rowsA().length};
  let p0 = document.paints.ozvBody, el0 = rowEl(P1); body().scrollTop = 310;
  more(P1, 'jvc').click(); more(P1, 'jvc').click(); more(P1, 'jvc').click();
  o.step = {row: rowsA()[0], tiles: tiles().map(t => t[1]), sub: sub(), cell: cellsOf(P1)[0], acts: acts(P1),
            calls: since(), paints: document.paints.ozvBody - p0, same: rowEl(P1) === el0, scroll: body().scrollTop};
  await advance(399); o.step.early = since();
  await advance(1); o.step.sent = since(); o.step.saved = sub();
  await advance(1800); o.step.later = sub();
  head(P1).click(); o.step.closed = [rowEl(P1).className, cellsOf(P1).length, body().scrollTop];
  head(P1).click();

  // ── 3. число набирают ──
  const inp = cellEl(P1, 'bbay').querySelector('input');
  inp.focus(); inp.value = 'абв'; inp.fire('change');
  o.type = {nan: [inp.value, since()]};
  inp.value = '7,4'; inp.fire('change'); o.type.comma = inp.value;
  inp.value = '123456'; inp.fire('change'); o.type.cap = inp.value;
  inp.value = '10'; inp.fire('change'); o.type.back = cellsOf(P1)[1];
  inp.value = '0'; inp.fire('change'); inp.blur();
  o.type.zero = [cellsOf(P1)[1], rowsA()[0]];
  await advance(400); o.type.sent = since();
  await advance(2000);

  // ── 4. район: счётчик в строке ──
  tile('jvc').click();
  o.dist = {tiles: tiles(), bar: T($('ozvBar').querySelector('.ozv-dbt b')), barSub: T($('ozvBarSub')), tog: T($('ozvTog')),
            rows: rowsD(), foot: foot(), scroll: body().scrollTop, calls: since()};
  p0 = document.paints.ozvBody;
  less(P5).click(); less(P5).click(); less(P5).click(); less(P5).click();
  o.dist.minus = {row: rowsD()[1], barSub: T($('ozvBarSub')), tile: tiles()[1][1], sub: sub(), paints: document.paints.ozvBody - p0};
  await advance(400); o.dist.sent = since();
  await advance(2000);

  // ── 5. «Не везём сюда» ──
  toasts.length = 0; body().scrollTop = 40;
  $('ozvTog').click(); await settle();
  o.off = {calls: since(), toasts: toasts.slice(), tiles: tiles(), bar: $('ozvBar').querySelector('.ozv-db').className,
           barSub: T($('ozvBarSub')), tog: [T($('ozvTog')), $('ozvTog').className], rows: rowsD(), foot: $('ozvFt').innerHTML,
           scroll: body().scrollTop, sub: sub(), steppers: body().querySelectorAll('.ozv-st').length};
  tile('all').click(); head(P1).click();
  o.offAll = {cell: cellsOf(P1)[0], row: rowsA()[0], foot: foot()};
  // ── 6. «Вернуть в заявку» ──
  tile('jvc').click(); toasts.length = 0;
  $('ozvTog').click(); await settle();
  o.on = {calls: since(), toasts: toasts.slice(), tile: tiles()[1], tog: [T($('ozvTog')), $('ozvTog').className],
          rows: rowsD(), foot: foot(), barSub: T($('ozvBarSub'))};

  // ── 6а. район сняли сразу после нажатия по клетке: сперва уходит правка, потом район ──
  more(P1).click();
  $('ozvTog').click(); await settle();
  o.togPend = {calls: since(), rows: rowsD(), tile: tiles()[1][1]};
  $('ozvTog').click(); await settle(); since();
  less(P1).click(); await advance(400); since(); await advance(2000);

  // ── 7. район сняли в STAR; последний район ──
  offBy.set('bbay', {by: 'Тест-старший', op: false, at: AT}); offBy.set('silicon', {by: '', op: false, at: AT});
  offBy.set('alguses', {by: '', op: true, at: AT}); offBy.set('tecom', {by: 'Жанна', op: true, at: AT}); recalc();
  await poll(); since();
  const barOf = id => { tile(id).click(); return T($('ozvBarSub')); };
  o.who = {senior: barOf('bbay'), bare: barOf('silicon'), oldPage: barOf('alguses'), other: barOf('tecom')};
  tile('jvc').click(); toasts.length = 0;
  $('ozvTog').click(); await settle();
  o.last = {calls: since(), toasts: toasts.slice(), tile: tiles()[1][1], tog: T($('ozvTog'))};
  offBy.clear(); recalc(); await poll(); since();

  // ── 8. «Добавить позицию» во «Все» ──
  tile('all').click();
  footBtn().click();
  o.add = {foot: foot(), cats: body().querySelectorAll('.ozv-cat').map(T), n: body().querySelectorAll('.ozv-a').length,
           zero: body().querySelectorAll('.ozv-a').every(e => e.className.split(' ').includes('z')),
           has: [!!rowEl(NONE), !!rowEl(P5), !!rowEl(P1), !!rowEl(BEER)], all: srv.all_rows.length, calls: since()};
  head(NONE).click();
  more(NONE, 'silicon').click(); more(NONE, 'silicon').click();
  o.add.row = rowsA().find(r => r[0] === NONE);
  o.add.cell = cellsOf(NONE).find(c => c[0] === 'silicon');
  await advance(400); o.add.sent = since(); o.add.still = !!rowEl(NONE);
  await advance(2000);
  footBtn().click();
  o.add.done = {foot: foot(), rows: rowsA().map(r => [r[0], r[1]]), sub: sub(), cats: body().querySelectorAll('.ozv-cat').length};

  // ── 9. «Добавить позицию» в районе ──
  tile('tecom').click(); footBtn().click();
  o.addD = {has: [!!rowEl(BEER), !!rowEl(NONE), !!rowEl(P1)], n: body().querySelectorAll('.ozv-r').length, foot: foot()};
  more(BEER).click();
  o.addD.row = rowsD().find(r => r[0] === BEER);
  await advance(400); o.addD.sent = since();
  await advance(2000);
  footBtn().click();
  o.addD.done = rowsD().map(r => [r[0], r[1]]);

  // ── 10. поиск по всему каталогу ──
  tile('all').click();
  const qi = $('ozvQ');
  qi.value = 'BACARDI'; qi.fire('input');
  o.find = {rows: rowsA().map(r => [r[0], r[1], r[3]]), names: body().querySelectorAll('.ozv-a .ozv-b b').map(T)};
  qi.value = 'zzzz'; qi.fire('input'); o.find.none = T(body());
  qi.value = ''; qi.fire('input'); o.find.back = rowsA().map(r => r[0]);
  o.find.calls = since();

  // ── 11. «Убрать из заявки» и «Вернуть расчёт» ──
  offBy.set('tecom', {by: 'Жанна', op: true, at: AT}); recalc(); await poll(); since();
  head(P1).click();
  o.dropBefore = cellsOf(P1).map(c => [c[0], c[2]]);
  act(P1, 'Убрать из заявки').click();
  o.drop = {row: rowsA().find(r => r[0] === P1), acts: acts(P1), all: tiles()[0][1], sub: sub(), calls: since()};
  await advance(400); o.drop.sent = since();
  await advance(2000);
  body().scrollTop = 123;
  act(P1, 'Вернуть расчёт').click(); await settle();
  o.reset = {calls: since(), row: rowsA()[0], scroll: body().scrollTop, cells: cellsOf(P1).map(c => c[2]), acts: acts(P1),
             fix: Object.keys(fix).filter(k => k.startsWith(P1 + '|'))};
  // убранная позиция уходит из списка при следующей перерисовке; район вернули — она в него не вернулась
  act(P1, 'Убрать из заявки').click(); await advance(400); since();
  offBy.clear(); recalc(); await poll(); since();
  o.gone = {inList: !!rowEl(P1), sub: sub(), all: tiles()[0][1]};
  qi.value = 'absolut 1'; qi.fire('input');
  head(P1).click();
  o.found = {rows: rowsA().map(r => [r[0], r[1], r[3]]), cells: cellsOf(P1).map(c => [c[0], c[2], c[1]]), acts: acts(P1)};
  act(P1, 'Вернуть расчёт').click(); await settle();
  qi.value = ''; qi.fire('input');
  o.restored = {calls: since(), row: rowsA()[0]};
  await advance(2000);
  // в снятом районе стоит число, добавленное руками сверх нулевого расчёта: в клетке ноль,
  // его не видно, а с районом оно вернётся. В другом снятом районе у позиции ничего нет.
  fix[NONE + '|tecom'] = 3; offBy.set('tecom', {by: 'Жанна', op: true, at: AT}); offBy.set('jvc', {by: '', op: false, at: AT});
  recalc(); await poll(); since();
  head(NONE).click();
  o.hid = {row: rowsA().find(r => r[0] === NONE), cells: cellsOf(NONE).map(c => [c[0], c[2]])};
  act(NONE, 'Убрать из заявки').click(); await advance(400);
  o.hid.sent = since();
  offBy.clear(); recalc(); await poll(); since();
  o.hid.back = {inList: !!rowEl(NONE), fix: [fix[NONE + '|silicon'], fix[NONE + '|tecom'], fix[NONE + '|jvc']]};
  fix[NONE + '|silicon'] = 2; delete fix[NONE + '|tecom']; recalc(); await poll(); since();
  await advance(2000);
  head(P1).click();

  // ── 12. сервер отказал ──
  mode = 'fail'; toasts.length = 0;
  more(P1, 'jvc').click();
  o.fail = {now: val(P1, 'jvc')};
  await advance(400);
  o.fail.after = {calls: since(), toasts: toasts.slice(), val: val(P1, 'jvc'), sub: sub(), row: rowsA()[0]};
  mode = 'ok'; await advance(4000); o.fail.later = sub();

  // ── 13. нажатия, пока прошлая отправка в пути ──
  mode = 'slow';
  more(P1, 'jvc').click(); await advance(400);
  o.slow = {flying: since(), waiting: waiting.length};
  more(P1, 'jvc').click(); more(P1, 'jvc').click();
  waiting.shift()(); await settle();
  o.slow.afterFirst = [val(P1, 'jvc'), sub(), since()];
  await advance(400);
  o.slow.second = since();
  waiting.shift()(); await settle();
  o.slow.done = [val(P1, 'jvc'), sub(), fix[P1 + '|jvc'], since()];
  mode = 'ok'; await advance(2000);

  // ── 14. опрос ──
  more(P1, 'jvc').click();                              // своя правка в очереди
  fix[P1 + '|silicon'] = 3; recalc();                   // и чужая на сервере
  p0 = document.paints.ozvBody;
  await poll();
  o.poll = {mine: {calls: since(), jvc: val(P1, 'jvc'), silicon: val(P1, 'silicon'), paints: document.paints.ozvBody - p0}};
  await advance(400); o.poll.mine.sent = since(); o.poll.mine.after = [val(P1, 'jvc'), val(P1, 'silicon')];
  await advance(2000);
  fix[BEER + '|bbay'] = 9; offBy.set('alguses', {by: '', op: false, at: AT}); recalc();
  body().scrollTop = 77; p0 = document.paints.ozvBody;
  await poll();
  o.poll.foreign = {calls: since(), tiles: tiles().map(t => t[1]), scroll: body().scrollTop, paints: document.paints.ozvBody - p0,
                    open: rowEl(P1).className.split(' ').includes('open')};
  p0 = document.paints.ozvBody; await poll();
  o.poll.same = {calls: since(), paints: document.paints.ozvBody - p0};
  const typed = cellEl(P1, 'jvc').querySelector('input'), cur = typed.value;
  typed.focus(); typed.value = '4';                     // набирают, ещё не подтвердили
  fix[BEER + '|bbay'] = 5; recalc(); p0 = document.paints.ozvBody;
  await poll();
  o.poll.typing = {calls: since(), paints: document.paints.ozvBody - p0, val: typed.value, all: tiles()[0][1]};
  typed.value = cur; typed.blur();
  await poll();
  o.poll.blurred = {calls: since(), paints: document.paints.ozvBody - p0, all: tiles()[0][1]};
  document.hidden = true; await poll(); o.poll.hidden = since(); document.hidden = false;
  offBy.clear(); recalc(); await poll(); since();

  // ── 15. заявка ещё не собрана ──
  mode = 'wait'; await poll();
  o.wait = {calls: since(), body: T(body()), top: $('ozvTop').innerHTML, foot: $('ozvFt').innerHTML, sub: sub(), strip: !!$('ozvStrip')};
  mode = 'ok'; await poll();
  o.wait.back = {calls: since(), tiles: tiles().length, rows: rowsA().length, foot: foot(), search: !!$('ozvQ'), sub: sub()};
  N.close();
  o.wait.closed = [shown(), intervals.size];

  // ── 16. тест-режим ──
  canEdit = false; await N.open(); await settle(); since();
  head(P1).click();
  o.test = {steppers: body().querySelectorAll('.ozv-st').length, buttons: body().querySelectorAll('.ozv-acts button').length,
            foot: $('ozvFt').innerHTML, rows: rowsA().length, cell: cellsOf(P1)[0]};
  tile('jvc').click();
  o.test.dist = {tog: !!$('ozvTog'), steppers: body().querySelectorAll('.ozv-st').length, row: rowsD()[0], foot: $('ozvFt').innerHTML};
  N.close(); canEdit = true;

  // ── 17. оператор не выбран; заявка не прочиталась ──
  globalThis.curOp = ''; pickers.length = 0;
  await N.open(); await settle();
  o.noop = {pickers: pickers.slice(), calls: since(), shown: shown()};
  globalThis.curOp = 'Савва';
  mode = 'getfail'; await N.open(); await settle();
  o.getfail = {calls: since(), retry: (body().querySelector('.lf') || {getAttribute(){ return null; }}).getAttribute('data-retry'),
               sub: sub(), top: $('ozvTop').innerHTML, foot: $('ozvFt').innerHTML};
  mode = 'ok'; await window.opOrdOpen(); await settle();
  o.getfail.retried = {calls: since(), rows: rowsA().length, tiles: tiles().length};

  // ── 18. закрыли с неушедшей правкой ──
  head(P1).click();
  more(P1, 'jvc').click();
  N.close(); await settle();
  o.close = {calls: since(), shown: shown(), polls: intervals.size};
  // ── 19. закрыли и сразу открыли, две правки, сервер отвечает не сразу ──
  await N.open(); await settle(); since(); head(P1).click();
  mode = 'slow';
  more(P1, 'jvc').click(); more(P1, 'silicon').click();
  const want = [val(P1, 'jvc'), val(P1, 'silicon')];
  N.close(); await settle();
  const opening = N.open(); await settle();
  o.reopen = {early: since()};
  waiting.shift()(); await advance(60);
  o.reopen.mid = since();
  waiting.shift()(); mode = 'ok'; await advance(60); await opening; await settle();
  o.reopen.end = since();
  head(P1).click();
  o.reopen.vals = [[val(P1, 'jvc'), val(P1, 'silicon')], want, [String(fix[P1 + '|jvc']), String(fix[P1 + '|silicon'])]];
  await advance(2000);

  // ── 20. «Вернуть расчёт» при неушедшей правке этой же позиции ──
  more(P1, 'jvc').click(); more(P1, 'alguses').click();
  act(P1, 'Вернуть расчёт').click(); await settle();
  o.resetPend = {calls: since(), row: rowsA()[0]};
  await advance(2000);

  // ── 21. пока окно было открыто, заявку закрыли (наступил следующий день) ──
  mode = 'closed'; toasts.length = 0;
  more(P1, 'jvc').click(); await advance(400);
  o.closed = {calls: since(), toasts: toasts.slice(), body: T(body()), foot: $('ozvFt').innerHTML, strip: !!$('ozvStrip')};
  mode = 'ok';

  o.wire = {};
  for(const [k, path, b] of bodies) if(!o.wire[k]) o.wire[k] = [path, b];
  o.fixEnd = copy(fix);
}catch(e){ o.error = String(e && e.stack || e); }
console.log(JSON.stringify(o));
})();
"""

ЗВЁЗДА = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const need = (re, what) => { const m = src.match(re);
  if(!m){ console.log(JSON.stringify({error: 'на странице нет: ' + what})); process.exit(0); }
  return m[0]; };
const page = [
  need(/\nfunction _utcDate\(iso\)\{[\s\S]*?\n\}\n/, '_utcDate'),
  need(/\nconst _hm = iso => \{[\s\S]*?\};\n/, '_hm'),
  need(/\nfunction _ordOffBy\(x\)\{[\s\S]*?\n\}\n/, '_ordOffBy'),
].join('\n');
const api = new Function(page + '\nreturn {_ordOffBy};')();
const out = {};
for (const [k, d] of Object.entries(JSON.parse(process.argv[3]))) out[k] = api._ordOffBy(d);
console.log(JSON.stringify(out));
"""


def узел(код, *args):
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(код); путь = f.name
    try:
        r = subprocess.run(["node", путь, *args], capture_output=True, text=True, timeout=120)
    finally:
        os.unlink(путь)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stderr or r.stdout or "узел ничего не ответил")[-600:]}


async def заявка_для_окна():
    """То, что окно получит с настоящего сервера: собранная заявка смены, никем не тронутая."""
    await завести("ambar_op_order_page")
    await SR.freeze_order(ДЕНЬ)
    return await у_оператора("Савва")


def окно(заявка):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(заявка, f, ensure_ascii=False); путь = f.name
    try:
        o = узел(УЗЕЛ, os.path.join(ROOT, "tools", "mini_dom.js"), os.path.join(ROOT, "operator", "order.js"), путь)
    finally:
        os.unlink(путь)
    eq("окно исполняется", o.get("error"), None)
    if o.get("error"):
        return {}
    g = lambda *k: __import__("functools").reduce(lambda a, x: (a or {}).get(x) if isinstance(a, dict) else None, k, o)
    G = o["G"]
    E = lambda pid, d, qty: ["POST", "edit", "Савва", ДЕНЬ, pid, d, qty]
    D = lambda d, off: ["POST", "district", "Савва", ДЕНЬ, d, off, None]
    R = lambda pid: ["POST", "reset", "Савва", ДЕНЬ, pid, None, None]
    имя = {i: n for i, _, n in o["names"]}
    плитка = lambda i: OFFICE_CODES[i] + имя[i]
    ШАПКА = "на 12 декабря · 3 позиции"
    ВСЕ5 = "B1 · 10 / B2 · 10 / B3 · 10 / B4 · 10 / B5 · 10"

    print("── окно: открыли ──────────────────────────────────────────────")
    eq("один запрос заявки, с именем оператора", g("open", "calls"), [G])
    eq("окно на экране, в шапке день закупки и число позиций", (g("open", "shown"), g("open", "sub")), (True, ШАПКА))
    eq("плитки: «Все» и пять районов с числом единиц, свои подписаны",
       g("open", "tiles"), [["Все", "55", "ozv-d on"], [плитка("jvc"), "13", "ozv-d mine"], [плитка("bbay"), "12", "ozv-d mine"],
                            [плитка("silicon"), "10", "ozv-d mine"], [плитка("alguses"), "10", "ozv-d mine"], [плитка("tecom"), "10", "ozv-d mine"]])
    eq("строки — позиции заявки с итогом и районами",
       g("open", "rows"), [["p1", "50", ВСЕ5, "ozv-a"], ["p5", "3", "B1 · 3", "ozv-a"], ["p43", "2", "B2 · 2", "ozv-a"]])
    eq("внизу одна кнопка, поиск на месте, полосы района нет, опрос раз в 20 с",
       (g("open", "foot"), g("open", "search"), g("open", "bar"), g("open", "polls")), ("Добавить позицию", True, "", [20000]))

    print("── окно: «Все» — клетки районов ───────────────────────────────")
    eq("строка раскрылась в пять клеток со счётчиками",
       g("panel", "cells"), [[d, "на полке 0", "10", "ozv-c", "ozv-st"] for d in OFFICE_IDS])
    eq("у нетронутой позиции одна кнопка, остальные строки на месте",
       (g("panel", "acts"), g("panel", "cls"), g("panel", "others")), (["Убрать из заявки"], "ozv-a open", 3))
    eq("три нажатия «+»: строка, клетка, итоги — сразу",
       (g("step", "row"), g("step", "cell"), g("step", "tiles")),
       (["p1", "53", "B1 · 13 / B2 · 10 / B3 · 10 / B4 · 10 / B5 · 10 · изменено", "ozv-a open ed"],
        ["jvc", "расчёт 10", "13", "ozv-c", "ozv-st ed"], ["58", "16", "12", "10", "10", "10"]))
    eq("у правленой позиции две кнопки", g("step", "acts"), ["Вернуть расчёт · 50", "Убрать из заявки"])
    eq("список не перерисован и не прыгнул: та же строка, та же прокрутка",
       (g("step", "paints"), g("step", "same"), g("step", "scroll")), (0, True, 310))
    eq("пока нажимают — запросов нет, в шапке «сохраняю…»", (g("step", "calls"), g("step", "early"), g("step", "sub")),
       ([], [], ШАПКА + " · сохраняю…"))
    eq("через паузу — один запрос с итоговым числом, именем и днём", g("step", "sent"), [E("p1", "jvc", "13")])
    eq("«сохранено», потом пометка уходит", (g("step", "saved"), g("step", "later")), (ШАПКА + " · сохранено", ШАПКА))
    eq("строку свернули — прокрутка на месте", g("step", "closed"), ["ozv-a ed", 0, 310])

    print("── окно: число набирают ───────────────────────────────────────")
    eq("нечисло — поле возвращается, запроса нет", g("type", "nan"), ["10", []])
    eq("запятая и потолок", (g("type", "comma"), g("type", "cap")), ("7", "9 999"))
    eq("набрали расчёт — клетка снова не правленая", g("type", "back"), ["bbay", "на полке 0", "10", "ozv-c", "ozv-st"])
    eq("ноль — клетка серая, район ушёл из строки",
       g("type", "zero"), [["bbay", "расчёт 10", "0", "ozv-c z", "ozv-st ed"],
                           ["p1", "43", "B1 · 13 / B3 · 10 / B4 · 10 / B5 · 10 · изменено", "ozv-a open ed"]])
    eq("ушло одно — последнее — число клетки", g("type", "sent"), [E("p1", "bbay", "0")])

    print("── окно: район ────────────────────────────────────────────────")
    eq("плитки: выбран район, итоги те же клетки",
       g("dist", "tiles"), [["Все", "48", "ozv-d"], [плитка("jvc"), "16", "ozv-d on mine"], [плитка("bbay"), "2", "ozv-d mine"],
                            [плитка("silicon"), "10", "ozv-d mine"], [плитка("alguses"), "10", "ozv-d mine"], [плитка("tecom"), "10", "ozv-d mine"]])
    eq("полоса района: название, сколько заявлено, кнопка",
       (g("dist", "bar"), g("dist", "barSub"), g("dist", "tog")), ("B1 · " + имя["jvc"], "16 ед · 2 позиции", "Не везём сюда"))
    eq("строки района — со счётчиком, полкой и расчётом у правленой",
       g("dist", "rows"), [["p1", "13", "на полке 0 · расчёт 10", "ozv-r", True], ["p5", "3", "на полке 1", "ozv-r", True]])
    eq("смена вида запросов не шлёт, список с начала", (g("dist", "calls"), g("dist", "scroll"), g("dist", "foot")), ([], 0, "Добавить позицию"))
    eq("«−» до нуля и ещё раз: ноль, ниже не уходит; строка серая",
       g("dist", "minus", "row"), ["p5", "0", "на полке 1 · расчёт 3", "ozv-r z", True])
    eq("итоги района и заявки пересчитаны на месте",
       (g("dist", "minus", "barSub"), g("dist", "minus", "tile"), g("dist", "minus", "sub"), g("dist", "minus", "paints")),
       ("13 ед · 1 позиция", "13", "на 12 декабря · 2 позиции · сохраняю…", 0))
    eq("ушёл один запрос с нулём", g("dist", "sent"), [E("p5", "jvc", "0")])

    print("── окно: «Не везём сюда» и «Вернуть в заявку» ─────────────────")
    eq("запрос района, затем заявка перечитана", g("off", "calls"), [D("jvc", True), G])
    eq("всплыло, район в плитке «не везём»", (g("off", "toasts"), g("off", "tiles")[1], g("off", "tiles")[0][1]),
       ([имя["jvc"] + " — не везём"], [плитка("jvc"), "не везём", "ozv-d on mine off"], "32"))
    eq("полоса: кто и когда выключил, кнопка «Вернуть в заявку» главная",
       (g("off", "bar"), g("off", "barSub"), g("off", "tog")),
       ("ozv-db off", "не везём · оператор Савва · 06:31", ["Вернуть в заявку", "ozv-btn go"]))
    eq("строки района — то, от чего отказались (что вернётся с ним: правленое 13, обнулённой позиции нет): серые, без счётчиков",
       (g("off", "rows"), g("off", "steppers")), ([["p1", "13", "на полке 0", "ozv-r z", False]], 0))
    eq("добавлять в снятый район некуда; прокрутка на месте; позиций в заявке меньше",
       (g("off", "foot"), g("off", "scroll"), g("off", "sub")), ("", 40, "на 12 декабря · 2 позиции"))
    eq("во «Все» клетка снятого района без счётчика",
       (g("offAll", "cell"), g("offAll", "row"), g("offAll", "foot")),
       (["jvc", "не везём", "—", "ozv-c off z", None], ["p1", "30", "B3 · 10 / B4 · 10 / B5 · 10 · изменено", "ozv-a open ed"], "Добавить позицию"))
    eq("вернули: запрос, всплыло, счётчики и кнопка на месте",
       (g("on", "calls"), g("on", "toasts"), g("on", "tile"), g("on", "tog"), g("on", "foot"), g("on", "barSub")),
       ([D("jvc", False), G], [имя["jvc"] + " снова в заявке"], [плитка("jvc"), "13", "ozv-d on mine"],
        ["Не везём сюда", "ozv-btn"], "Добавить позицию", "13 ед · 1 позиция"))
    eq("строки возвращённого района правятся", g("on", "rows"), [["p1", "13", "на полке 0 · расчёт 10", "ozv-r", True]])
    eq("район сняли сразу после нажатия по клетке: сперва ушла правка, потом район — и в снятом районе стоит уже она",
       g("togPend"), {"calls": [E("p1", "jvc", "14"), D("jvc", True), G],
                      "rows": [["p1", "14", "на полке 0", "ozv-r z", False]], "tile": "не везём"})
    eq("кто выключил: старший по имени, старший без имени, прежняя страница оператора, другой оператор",
       g("who"), {"senior": "не везём · Тест-старший · 06:31", "bare": "не везём · 06:31",
                  "oldPage": "не везём · оператор · 06:31", "other": "не везём · оператор Жанна · 06:31"})
    eq("последний район: снят, как любой (с 16 дек 2026; до того сервер отказывал — «Нельзя выключить все районы»)",
       (g("last", "calls"), g("last", "toasts"), g("last", "tile"), g("last", "tog")),
       ([D("jvc", True), G], [имя["jvc"] + " — не везём"], "не везём", "Вернуть в заявку"))

    print("── окно: «Добавить позицию» ───────────────────────────────────")
    eq("подбор: то, чего в заявке нет, по категориям в порядке полки; кнопка «Готово»",
       (g("add", "foot"), g("add", "cats"), g("add", "n") == g("add", "all") - 2, g("add", "zero"), g("add", "calls")),
       ("Готово", ["Водка", "Виски", "Коньяк", "Джин", "Ром", "Текила", "Ликёр", "Вермут", "Арак", "Вино", "Шампанское",
                   "Просекко", "Пиво"], True, True, []))
    eq("в подборе — не заявленные (и обнулённая), заявленных нет", g("add", "has"), [True, True, False, False])
    eq("число больше нуля кладёт позицию в заявку",
       (g("add", "row"), g("add", "cell"), g("add", "sent")),
       (["p50", "2", "B3 · 2 · изменено", "ozv-a open ed"], ["silicon", "расчёт 0", "2", "ozv-c", "ozv-st ed"], [E("p50", "silicon", "2")]))
    eq("строка не уходит из-под пальца, пока подбор открыт", g("add", "still"), True)
    eq("«Готово» — заявка с новой позицией",
       g("add", "done"), {"foot": "Добавить позицию", "rows": [["p1", "43"], ["p43", "2"], ["p50", "2"]], "sub": ШАПКА, "cats": 0})
    eq("подбор в районе: чего нет в ЭТОМ районе, даже если есть в других",
       (g("addD", "has"), g("addD", "n") == g("add", "all") - 1, g("addD", "foot")), ([True, True, False], True, "Готово"))
    eq("счётчик в строке подбора; полка пива — долями коробки",
       (g("addD", "row"), g("addD", "sent"), g("addD", "done")),
       (["p43", "1", "на полке 0,5 · расчёт 0", "ozv-r", True], [E("p43", "tecom", "1")], [["p1", "10"], ["p43", "1"]]))

    print("── окно: поиск ────────────────────────────────────────────────")
    ряд = g("find", "rows") or []
    eq("поиск идёт по всему каталогу, заявленное первым, остальное серое с нулём",
       (ряд[:1], len(ряд) >= 2, all(r[1] == "0" and r[2] == "ozv-a z" for r in ряд[1:]),
        all("bacardi" in n.lower() for n in g("find", "names"))), ([["p50", "2", "ozv-a ed"]], True, True, True))
    eq("ничего не нашли; очистили — снова заявка; запросов поиск не шлёт",
       (g("find", "none"), g("find", "back"), g("find", "calls")), ("Ничего не нашли", ["p1", "p43", "p50"], []))

    print("── окно: «Убрать из заявки» и «Вернуть расчёт» ────────────────")
    eq("до: позиция в трёх районах, один район снят",
       g("dropBefore"), [["jvc", "13"], ["bbay", "0"], ["silicon", "10"], ["alguses", "10"], ["tecom", "—"]])
    eq("убрали: ноль, строка серая, осталась одна кнопка",
       (g("drop", "row"), g("drop", "acts"), g("drop", "all"), g("drop", "sub"), g("drop", "calls")),
       (["p1", "0", "изменено", "ozv-a open z ed"], ["Вернуть расчёт · 50"], "4", "на 12 декабря · 2 позиции · сохраняю…", []))
    eq("ноль ушёл в каждый район, где позиция стояла, и в снятый",
       g("drop", "sent"), [E("p1", "jvc", "0"), E("p1", "silicon", "0"), E("p1", "alguses", "0"), E("p1", "tecom", "0")])
    eq("«Вернуть расчёт»: запрос, заявка перечитана, позиция как посчитана, прокрутка на месте",
       (g("reset", "calls"), g("reset", "row"), g("reset", "cells"), g("reset", "acts"), g("reset", "scroll"), g("reset", "fix")),
       ([R("p1"), G], ["p1", "40", "B1 · 10 / B2 · 10 / B3 · 10 / B4 · 10", "ozv-a open"], ["10", "10", "10", "10", "—"],
        ["Убрать из заявки"], 123, []))
    eq("убранной позиции после перерисовки в списке нет", (g("gone", "inList"), g("gone", "all"), (g("gone", "sub") or "")[:25]),
       (False, "5", "на 12 декабря · 2 позиции"))
    eq("район вернули — убранная позиция в него не вернулась; находится поиском",
       (g("found", "rows"), g("found", "cells"), g("found", "acts")),
       ([["p1", "0", "ozv-a open z ed"]], [[d, "0", "расчёт 10"] for d in OFFICE_IDS], ["Вернуть расчёт · 50"]))
    eq("и возвращается расчётом", (g("restored", "calls"), g("restored", "row")), ([R("p1"), G], ["p1", "50", ВСЕ5, "ozv-a"]))
    eq("число, добавленное руками в район, который потом сняли, на экране не видно",
       (g("hid", "row"), g("hid", "cells")),
       (["p50", "2", "B3 · 2 · изменено", "ozv-a open ed"],
        [["jvc", "—"], ["bbay", "0"], ["silicon", "2"], ["alguses", "0"], ["tecom", "—"]]))
    eq("«Убрать из заявки» гасит и его; в снятый район, где у позиции ничего нет, ноль не идёт",
       g("hid", "sent"), [E("p50", "silicon", "0"), E("p50", "tecom", "0")])
    eq("районы вернули — позиция не вернулась", g("hid", "back"), {"inList": False, "fix": [0, 0, None]})

    print("── окно: отказ сервера; нажатия во время отправки ─────────────")
    eq("нажали — число сразу", g("fail", "now"), "11")
    eq("сервер отказал: всплыло, заявка перечитана, на экране число сервера",
       g("fail", "after"), {"calls": [E("p1", "jvc", "11"), G], "toasts": ["Заявка не сохранилась"], "val": "10",
                            "sub": ШАПКА + " · не сохранилось", "row": ["p1", "50", ВСЕ5, "ozv-a open"]})
    eq("пометка об отказе уходит", g("fail", "later"), ШАПКА)
    eq("первая правка в пути", (g("slow", "flying"), g("slow", "waiting")), ([E("p1", "jvc", "11")], 1))
    eq("ответ на неё не затёр два нажатия, сделанные следом", g("slow", "afterFirst"), ["13", ШАПКА + " · сохраняю…", []])
    eq("они ушли вторым запросом", g("slow", "second"), [E("p1", "jvc", "13")])
    eq("на экране и на сервере — последнее число", g("slow", "done"), ["13", ШАПКА + " · сохранено", 13, []])

    print("── окно: опрос ────────────────────────────────────────────────")
    eq("своя правка в очереди — чужие числа экран не подменяют",
       (g("poll", "mine", "calls"), g("poll", "mine", "jvc"), g("poll", "mine", "silicon"), g("poll", "mine", "paints")), ([G], "14", "10", 0))
    eq("своя ушла — чужая правка той же позиции пришла с ответом",
       (g("poll", "mine", "sent"), g("poll", "mine", "after")), ([E("p1", "jvc", "14")], ["14", "3"]))
    eq("чужая правка и снятый в STAR район подтянулись, прокрутка и раскрытая строка на месте",
       g("poll", "foreign"), {"calls": [G], "tiles": ["49", "14", "19", "5", "не везём", "11"], "scroll": 77, "paints": 1, "open": True})
    eq("перемен нет — список не перерисован", g("poll", "same"), {"calls": [G], "paints": 0})
    eq("число набирают — экран не трогаем", g("poll", "typing"), {"calls": [G], "paints": 0, "val": "4", "all": "49"})
    eq("вышли из поля — подтянулось", g("poll", "blurred"), {"calls": [G], "paints": 1, "all": "45"})
    eq("панель свёрнута — запросов нет", g("poll", "hidden"), [])

    print("── окно: заявка ещё не собрана; тест-режим; сбои ──────────────")
    eq("день закупки прошёл: одна надпись, ни плиток, ни поиска, ни кнопки",
       (g("wait", "calls"), g("wait", "body"), g("wait", "top"), g("wait", "foot"), g("wait", "sub"), g("wait", "strip")),
       ([G], "Заявка ещё не собрана", "", "", "", False))
    eq("собрали новую — окно само показало её",
       g("wait", "back"), {"calls": [G], "tiles": 6, "rows": 3, "foot": "Добавить позицию", "search": True, "sub": ШАПКА})
    eq("закрыли — окна нет, опрос остановлен", g("wait", "closed"), [False, 0])
    eq("тест-режим: числа без счётчиков и кнопок",
       g("test"), {"steppers": 0, "buttons": 0, "foot": "", "rows": 3, "cell": ["jvc", "расчёт 10", "14", "ozv-c", None],
                   "dist": {"tog": False, "steppers": 0, "row": ["p1", "14", "на полке 0 · расчёт 10", "ozv-r", False], "foot": ""}})
    eq("оператор не выбран — зовём выбор, заявку не читаем", g("noop"), {"pickers": ["opOv"], "calls": [], "shown": False})
    eq("заявка не прочиталась — картинка с повтором, пустой шапкой и без кнопок",
       (g("getfail", "calls"), g("getfail", "retry"), g("getfail", "sub"), g("getfail", "top"), g("getfail", "foot")),
       ([G], "opOrdOpen()", "", "", ""))
    eq("повтор читает", g("getfail", "retried"), {"calls": [G], "rows": 3, "tiles": 6})
    eq("закрыли с неушедшей правкой — она уходит сразу", g("close"), {"calls": [E("p1", "jvc", "15")], "shown": False, "polls": 0})
    eq("закрыли и сразу открыли при двух правках: первая в пути", g("reopen", "early"), [E("p1", "jvc", "16")])
    eq("вторая ушла следом, своим числом и днём, и только потом чтение",
       (g("reopen", "mid"), g("reopen", "end")), ([E("p1", "silicon", "4")], [G]))
    eq("на экране, как нажимали, и на сервере — одно и то же", g("reopen", "vals"), [["16", "4"]] * 3)
    eq("«Вернуть расчёт» при неушедших правках той же позиции: они не уходят",
       g("resetPend"), {"calls": [R("p1"), G], "row": ["p1", "50", ВСЕ5, "ozv-a open"]})
    eq("заявку закрыли, пока окно открыто: отказ, всплыло, «ещё не собрана»",
       g("closed"), {"calls": [E("p1", "jvc", "11"), G], "toasts": ["Заявка не сохранилась"], "body": "Заявка ещё не собрана",
                     "foot": "", "strip": False})
    return o.get("wire") or {}


def звезда():
    print("── STAR: кто выключил район ───────────────────────────────────")
    out = узел(ЗВЁЗДА, os.path.join(ROOT, "owner", "index.html"), json.dumps({
        "оператор": {"off": True, "off_by": {"by": "Олеся", "op": True, "at": "2026-12-12T02:31:00.123000"}},
        "с_поясом": {"off": True, "off_by": {"by": "Олеся", "op": True, "at": "2026-12-12T02:31:00+00:00"}},
        "без_имени": {"off": True, "off_by": {"by": "", "op": True, "at": "2026-12-12T02:31:00"}},
        "без_времени": {"off": True, "off_by": {"by": "Олеся", "op": True, "at": ""}},
        "старший": {"off": True, "off_by": {"by": "Тест-старший", "op": False, "at": "2026-12-12T02:31:00"}},
        "нет_подписи": {"off": True, "off_by": None}, "прежний_сервер": {"off": True}}, ensure_ascii=False))
    eq("страница исполняется", out.get("error"), None)
    eq("район снял оператор — имя и время Дубая", (out.get("оператор"), out.get("с_поясом")), ("Оператор Олеся · 06:31",) * 2)
    eq("прежняя страница оператора — без имени; без времени — без времени",
       (out.get("без_имени"), out.get("без_времени")), ("Оператор · 06:31", "Оператор Олеся"))
    eq("район снял старший, подписи нет, прежний сервер — как было",
       (out.get("старший"), out.get("нет_подписи"), out.get("прежний_сервер")), ("На этот день",) * 3)
    html = open(os.path.join(ROOT, "owner", "index.html"), encoding="utf-8").read()
    eq("подпись стоит слева от «Вернуть в заявку»", html.count(
        "? `<span>${escS(_ordOffBy(x))}</span><button type=\"button\" onclick=\"ordDistOff('${x.id}', false)\">Вернуть в заявку</button>`"), 1)
    тик = re.search(r"async function ordLiveTick\(\)\{[\s\S]*?\n\}\n", html)
    eq("открытая страница замечает снятый и возвращённый район",
       bool(тик and re.search(r"const sig = x => JSON\.stringify\(\[[^;]*\(x\.districts \|\| \[\]\)\.map\(y => \[y\.id, !!y\.off, \(y\.off_by \|\| \{\}\)\.at", тик.group(0))), True)
    eq("имя функции на странице одно", len(re.findall(r"\nfunction _ordOffBy\(", html)), 1)


async def обратно(wire):
    print("── обратно: запросы окна принимает настоящий сервер ───────────")
    await завести("ambar_op_order_wire")
    await SR.freeze_order(ДЕНЬ)
    src = open(os.path.join(ROOT, "operator_routes.py"), encoding="utf-8").read()
    eq("окно прислало все четыре вида запросов", sorted(wire), ["district_off", "district_on", "edit", "reset"])
    if sorted(wire) != ["district_off", "district_on", "edit", "reset"]:
        return
    eq("по зарегистрированным адресам", [f'r.add_post("{wire[k][0]}", ' in src for k in ("edit", "district_off", "district_on", "reset")], [True] * 4)
    st, r = await оп(OP.handle_op_order_edit, wire["edit"][1])
    eq("правка клетки", (st, r.get("ok"), r["row"]["cells"]["jvc"]["need"], sorted(set(("id", "cells", "calc_total")) - set(r["row"]))), (200, True, 13, []))
    st, r = await оп(OP.handle_op_order_district, wire["district_off"][1])
    x = район(await у_старшего(), "jvc")
    eq("район снят, подписан оператором", (st, r.get("off"), (x["off_by"] or {}).get("by"), (x["off_by"] or {}).get("op")), (200, ["jvc"], "Савва", True))
    st, r = await оп(OP.handle_op_order_district, wire["district_on"][1])
    eq("район возвращён", (st, r.get("off")), (200, []))
    st, r = await оп(OP.handle_op_order_reset, wire["reset"][1])
    eq("расчёт возвращён", (st, строка(await у_старшего(), "p1")["need_total"]), (200, 50))


def статика():
    print("── страница оператора ─────────────────────────────────────────")
    js = open(os.path.join(ROOT, "operator", "order.js"), encoding="utf-8").read()
    eq("окно ходит только в свои пять ручек", sorted(set(re.findall(r"/api/operator/[a-z/]+", js))),
       ["/api/operator/stock/order", "/api/operator/stock/order/agree", "/api/operator/stock/order/district",
        "/api/operator/stock/order/edit", "/api/operator/stock/order/reset"])
    eq("отправки в магазин и ответа магазина в окне нет", [w for w in ("supply", "status", "answer", "/api/owner") if w in js], [])
    eq("поясняющей строки под списком больше нет", "Правки сохраняются сразу" in js, False)
    eq("без эмодзи", re.findall(r"[\U0001F000-\U0001FAFF☀-➿⬀-⯿]", js), [])
    кнопки = re.findall(r"\n\.ozv-(?:btn|st button)[^{\n]*\{[^}]*\}", js)
    eq("кнопки сплошные: ни полупрозрачных заливок, ни прозрачного фона",
       (len(кнопки) >= 5, [k for k in кнопки if "rgba(" in k or "transparent" in k or "opacity:0" in k]), (True, []))
    eq("пара кнопок строки — одного размера", ".ozv-acts .ozv-btn{flex:1;" in js, True)
    # Светлая тема: --card3 там почти цвет окна (#EAE4D4 на #EAE5D7) — вторичная
    # кнопка строки читалась бы контуром; правило владельца — сплошная заливка.
    eq("в светлой теме кнопки строки залиты, а не сливаются с окном",
       "body.light .ozv-acts .ozv-btn{background:var(--card)}" in js, True)
    стр = open(os.path.join(ROOT, "operator", "index.html"), encoding="utf-8").read()
    v = re.search(r'<script src="order\.js\?v=(\d+)"', стр)
    eq("панель подключает новый файл окна, а не оставшийся в телефоне", bool(v and int(v.group(1)) >= 7), True)
    eq("в «Меню» строка «Заявка» открывает окно", ("{id:'ordBtn',   t:'Заявка'" in стр, 'id="ordBtn" onclick="opOrdOpen()"' in стр), (True, True))


async def main():
    await сервер()
    wire = окно(await заявка_для_окна())
    звезда()
    await обратно(wire)
    статика()
    print("\nИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
