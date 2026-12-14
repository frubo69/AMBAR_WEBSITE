"""Расчёт нормы на сервере: что stock_routes._forecast собирает из базы для
stock_forecast.plan и как его число доходит до «Норм», доски оператора и
заявки (владелец, 14 дек 2026: «хочу… системы умной заявки, которая понимала
бы, сколько конкретно в этот день товара нужно на какой район»).

Сам счёт проверяет tools/test_stock_forecast.py; здесь — всё вокруг него.
mongomock + настоящие db.* и stock_routes; каталог настоящий, заказы, поставки
и снимки полок выдуманы. Что сервер обязан передать расчёту, набрано от руки
(ЖДЁМ_*), и расчёт на этом входе сверяется с ответом сервера клетка в клетку.

  А  что сервер собрал из базы: продажи, позиции, полки, завозы, ответы магазина
  Б  ответ сервера = расчёт на собранном от руки входе; опорные клетки числом
  В  _suggested_norms и срок запаса района
  Г  память расчёта: один сбор на все районы, срок жизни, сбой базы
  Д  страницы: «Нормы», доска оператора, заявка — живая и собранная; ручная
     норма сильнее расчёта, ноль — норма, «вернуть расчёт»
  Е  прежнего расчёта в коде нет; что нужно критическим остаткам — на месте;
     две строки STAR — настоящими функциями страницы в node

    python3 tools/test_norm_forecast.py
"""
import asyncio, copy, json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN", "AMBAR_MANAGER_IDS", "AMBAR_DRIVER_IDS", "AMBAR_OPERATOR_IDS",
           "AMBAR_SENIOR_STAR_IDS", "AMBAR_DEVICE_IDS"):
    os.environ[_k] = ""                              # пусто, но задано: .env такое не перекроет
os.environ["AMBAR_OWNER_IDS"] = "1"
import logging
logging.disable(logging.CRITICAL)
from datetime import datetime, timedelta                             # noqa: E402
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402
import db, stock_routes as SR, stock_forecast as F, stock_value    # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)


D = "2026-11-16"                                     # понедельник; история — по 15 ноя
def день(n):
    return (datetime(2026, 11, 16) + timedelta(days=n)).strftime("%Y-%m-%d")


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def зови(h, path, body=None):
    r = make_mocked_request("POST" if body is not None else "GET", path)
    r["owner_id"] = 1; r["owner_user"] = {"id": 1}
    if body is not None:
        r._read_bytes = json.dumps(body).encode()
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


# Закупочные цены — свои: у остальных позиций расчёт берёт цену продажи.
ЦЕНЫ = {"p1": 60.0, "p2": 70.0, "p31": 150.0, "p32": 150.0, "p43": 400.0, "p124": 30.0}
async def _цены():
    return dict(ЦЕНЫ)
stock_value.cost_map = _цены

_N = [0]
def заказ(ts, район, items, **kw):
    _N[0] += 1
    return {"order_id": f"t{_N[0]}", "timestamp": ts, "office_id": район, "status": "delivered",
            "items": items, **kw}


ЗАКАЗЫ = [заказ(f"{день(-i)}T08:00:00", "jvc", [{"id": "p2", "qty": 1}]) for i in range(1, 57)] + [
    заказ("2026-11-10T08:00:00", "jvc", [{"id": "p1", "qty": 3}]),
    # 05:00 по Дубаю 11-го — ещё смена 10-го
    заказ("2026-11-11T01:00:00", "jvc", [{"id": "p1", "qty": 2}]),
    # подписан днём при принятии: поле day главнее времени
    заказ("2026-11-10T08:00:00", "jvc", [{"id": "p1", "qty": 4}], day="2026-11-09"),
    # создан в 09:00 по Дубаю (смена 11-го), принят в 12:00 — смена 12-го
    заказ("2026-11-12T05:00:00", "jvc", [{"id": "p1", "qty": 1}], confirmed_at="2026-11-12T08:00:00"),
    # заказ района Tecom вёз водитель JVC со своей полки
    заказ("2026-11-10T09:00:00", "tecom", [{"id": "p2", "qty": 2}], stock_office="jvc"),
    заказ("2026-11-10T08:00:00", "jvc", [{"id": "p1", "qty": 100}], status="cancelled"),
    заказ("2026-11-10T08:00:00", "jvc", [{"id": "p1", "qty": 100}], test=True),
    # пачка пива своим id, коробка через pcs, чужая позиция и строка скидки
    заказ("2026-11-07T08:00:00", "jvc", [{"id": "p31_12", "qty": 1}, {"id": "p31", "qty": 1, "pcs": 24},
                                          {"id": "zzz", "qty": 5}, {"id": "offer", "qty": 1, "offer": True}]),
    # попал в выборку по времени, но подписан самой сменой — не история
    заказ(f"{D}T05:00:00", "jvc", [{"id": "p1", "qty": 50}], day=D),
    заказ(f"{день(-141)}T08:00:00", "jvc", [{"id": "p66", "qty": 1}]),        # старше двадцати недель
    заказ(f"{день(-140)}T08:00:00", "jvc", [{"id": "p30", "qty": 1}]),        # первый день двадцати недель
    заказ("2026-11-10T08:00:00", "abudhabi", [{"id": "p1", "qty": 7}]),       # не наш район
    заказ("2026-11-10T08:00:00", "bbay", [{"id": "p1", "qty": 1}]),
]
ЖДЁМ_ПРОДАЖИ = {
    "jvc": {"p2": {**{день(-i): 1 for i in range(1, 57)}, "2026-11-10": 3},
            "p1": {"2026-11-09": 4, "2026-11-10": 5, "2026-11-12": 1},
            "p31": {"2026-11-07": 1.5},
            "p30": {день(-140): 1}},
    "bbay": {"p1": {"2026-11-10": 1}},
}

ЕСТЬ = {"done_at": "2026-11-01T09:00:00"}
ПОСТАВКИ = [
    {"_id": "s7", "day": день(-57), "kind": "main", "status": "done",        # раньше восьми недель
     "tasks": {"jvc": ЕСТЬ, "bbay": ЕСТЬ}, "items": [{"id": "p2", "asked": 9, "qty": 0}]},
    {"_id": "s8", "day": день(-56), "kind": "main", "status": "done", "tasks": {"jvc": ЕСТЬ},
     "items": [{"id": "p1", "asked": 1, "qty": 1}, {"id": "p2", "asked": 2, "qty": 0}], "dropped": []},
    {"_id": "s1", "day": "2026-11-01", "kind": "main", "status": "done", "tasks": {"jvc": ЕСТЬ, "bbay": ЕСТЬ},
     "items": [{"id": "p1", "asked": 10, "qty": 10}, {"id": "p2", "asked": 5, "qty": 0},
               {"id": "p31", "asked": 0, "qty": 2}],                         # не просили — привёз сам
     "dropped": [{"id": "p30", "asked": 2}]},
    {"_id": "s2", "day": "2026-11-05", "status": "done", "tasks": {"jvc": ЕСТЬ},   # старая запись без kind
     "items": [{"id": "p1", "asked": 4, "qty": 4}, {"id": "p2", "asked": 3, "qty": 3}]},
    {"_id": "s3", "day": "2026-11-08", "kind": "extra", "status": "done",     # другая база — не магазин
     "tasks": {"jvc": ЕСТЬ, "silicon": ЕСТЬ}, "items": [{"id": "p2", "asked": 9, "qty": 0}]},
    {"_id": "s4", "day": "2026-11-09", "kind": "main", "status": "cancelled",
     "tasks": {"jvc": ЕСТЬ, "silicon": ЕСТЬ}, "items": [{"id": "p2", "asked": 9, "qty": 0}]},
    {"_id": "s5", "day": "2026-11-12", "kind": "main", "status": "open",      # приёмка идёт: JVC уже принял
     "tasks": {"jvc": ЕСТЬ, "bbay": {}}, "items": [{"id": "p2", "asked": 9, "qty": 0}]},
    {"_id": "s6", "day": D, "kind": "main", "status": "done",
     "tasks": {"jvc": ЕСТЬ, "tecom": {**ЕСТЬ, "cancelled_at": "2026-11-16T08:00:00"}, "moon": ЕСТЬ},
     "items": [{"id": "p1", "asked": 2, "qty": 2}, {"id": "p2", "asked": 2, "qty": 0},
               {"id": "p66", "asked": "мусор", "qty": 1}]},
    {"_id": "s9", "day": день(1), "kind": "main", "status": "done", "tasks": {"bbay": ЕСТЬ},   # завтрашняя
     "items": [{"id": "p2", "asked": 9, "qty": 0}]},
]
ЖДЁМ_ЗАВОЗЫ = {"jvc": [день(-56), "2026-11-01", "2026-11-05", "2026-11-12", D], "bbay": ["2026-11-01"]}
ЖДЁМ_МАГАЗИН = {"p1": (4, 4), "p2": (4, 1), "p30": (1, 0)}

СНИМКИ = [
    {"_id": "2026-11-13", "buy_day": "2026-11-14",
     "base": {"p1": {"jvc": {"have": 0, "norm": 5}, "bbay": {"have": 3}}, "p2": {"jvc": {"have": 5}}},
     "dist": {"jvc": {"counted": True}, "bbay": {"counted": True}}},
    # у bbay ни одной позиции с остатком — про его полку в этот день не знаем
    {"_id": "2026-11-14",
     "base": {"p1": {"jvc": {"have": 0}, "bbay": {"have": 0}}, "p2": {"jvc": {"have": "4"}, "bbay": {"have": 0}},
              "p43": {"jvc": {"have": "мусор"}}},
     "dist": {"jvc": {"counted": True}, "bbay": {"counted": True}}},
    # склад tecom не считали; «moon» — не район
    {"_id": "2026-11-15",
     "base": {"p1": {"jvc": {"have": 0}}, "p2": {"jvc": {"have": 2}}, "p31": {"tecom": {"have": 1.5}},
              "p124": {"moon": {"have": 4}}},
     "dist": {"jvc": {"counted": True}, "tecom": {"counted": False}}},
    {"_id": "2026-11-12", "edits": {"p1": {"jvc": 2}}},                       # заявку не собирали — основы нет
    {"_id": день(-59), "base": {"p1": {"jvc": {"have": 9}}}, "dist": {}},     # раньше, чем нужно расчёту
]
ЖДЁМ_ПОЛКИ = {
    "2026-11-13": {"jvc": {"p1": 0.0, "p2": 5.0}, "bbay": {"p1": 3.0}},
    "2026-11-14": {"jvc": {"p1": 0.0, "p2": 4.0, "p43": 0.0}},
    "2026-11-15": {"jvc": {"p1": 0.0, "p2": 2.0}},
}

ВЫЗОВЫ = []
_plan = F.plan
def шпион(day, sales, info, **kw):
    ВЫЗОВЫ.append(copy.deepcopy({"day": day, "sales": sales, "info": info, **kw}))
    return _plan(day, sales, info, **kw)
F.plan = шпион

СЧЁТ = {"заказы": 0, "полки": [], "сбой": False}
_orders, _shelves = db.get_orders_in_range, db.zayavka_shelves
async def заказы_счёт(*a, **kw):
    СЧЁТ["заказы"] += 1
    if СЧЁТ["сбой"]:
        raise RuntimeError("база не ответила")
    return await _orders(*a, **kw)
async def полки_счёт(days):
    СЧЁТ["полки"].append(len(days))
    return await _shelves(days)
db.get_orders_in_range, db.zayavka_shelves = заказы_счёт, полки_счёт


def страница():
    """Две правленые функции STAR — настоящие, из owner/index.html, в node."""
    js = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
function fn(name){
  const i = src.indexOf('\nfunction ' + name + '(');
  if(i < 0) throw new Error('на странице нет ' + name);
  let j = src.indexOf('{', i), n = 0;
  for(; j < src.length; j++){
    if(src[j] === '{') n++;
    else if(src[j] === '}' && --n === 0) break;
  }
  return src.slice(i + 1, j + 1);
}
const escS = s => String(s);
eval(['fmtQty', 'nmMeta'].map(fn).join('\n'));
console.log(JSON.stringify({
  beer: nmMeta({per_day: 0.5, suggested: 2.5, have: 1.5}),
  bottle: nmMeta({per_day: 2, suggested: 12, have: 0}),
  big: nmMeta({per_day: 40, suggested: 1250, have: 3}),
  nosug: nmMeta({suggested: 0, have: 2}),
  manual: nmMeta({per_day: 1, suggested: 0.5, have: 0, manual: true, id: 'p31'}),
}));
"""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(js)
    try:
        out = subprocess.run(["node", f.name, PAGE], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(f.name)
    if out.returncode:
        return {"error": out.stderr.strip()[-400:]}
    return json.loads(out.stdout)


async def main():
    db._db = AsyncMongoMockClient()["ambar_norm_forecast"]
    d = db._db
    await d.orders.insert_many(copy.deepcopy(ЗАКАЗЫ))
    await d.supplies.insert_many(copy.deepcopy(ПОСТАВКИ))
    await d.zayavki.insert_many(copy.deepcopy(СНИМКИ))
    cat = SR._catalog()
    районы = list(SR.OFFICE_IDS)
    eq("каталог: бутылка, две коробки пива, табак", [(SR._unit(cat[p]), cat[p]["cat"]) for p in ("p1", "p31", "p43", "p124")],
       [(1, "Водка"), (24, "Пиво"), (24, "Пиво"), (1, "Сигареты")])
    eq("цены продажи позиций без закупочной", [SR._price(cat[p]) for p in ("p66", "p30")], [250, 2000])

    # ── А ────────────────────────────────────────────────────────────────────
    print("\nА. что сервер собрал из базы")
    SR.forecast_drop()
    fc = await SR._forecast(D)
    eq("расчёт позвали один раз, на смену дня", [c["day"] for c in ВЫЗОВЫ], [D])
    c = ВЫЗОВЫ[0]
    eq("ПРОДАЖИ: день — смены, район — чья полка; отменённый, тестовый, чужой район, сама смена и то, "
       "что старше двадцати недель, не в счёт; пачка пива — полкоробки", c["sales"], ЖДЁМ_ПРОДАЖИ)
    eq("позиции — весь каталог", sorted(c["info"]) == sorted(cat), True)
    eq("бутылка: закупочная цена", c["info"]["p1"], {"unit": 1, "cat": "Водка", "cost": 60.0, "trial": True})
    eq("пиво: коробка из 24", c["info"]["p31"], {"unit": 24, "cat": "Пиво", "cost": 150.0, "trial": True})
    eq("закупочной нет — цена продажи", (c["info"]["p66"]["cost"], c["info"]["p30"]["cost"]), (250.0, 2000.0))
    eq("табак: пробную не ставим", c["info"]["p124"], {"unit": 1, "cat": "Сигареты", "cost": 30.0, "trial": False})
    eq("и больше ни у кого", sorted(p for p, i in c["info"].items() if not i["trial"]),
       sorted(p for p, x in cat.items() if x.get("cat") == "Сигареты"))
    eq("ПОЛКИ: снимки собранных заявок; район без остатков и несчитанный склад — не знаем", c["shelf"], ЖДЁМ_ПОЛКИ)
    eq("из базы взяты снимки только нужных дней: тот, что раньше окна, не читался", sorted(SR._SHELVES), sorted(ЖДЁМ_ПОЛКИ))
    eq("ЗАВОЗЫ: основные поставки за восемь недель, где район принял товар", c["trips"], ЖДЁМ_ЗАВОЗЫ)
    eq("МАГАЗИН: сколько раз просили и сколько раз дал — по принятым поставкам", c["fill"], ЖДЁМ_МАГАЗИН)
    eq("районы — все пять, в рабочем порядке", c["districts"], районы)
    eq("праздники — календарь расчёта, своего сервер не подставляет", "events" in c, False)

    # ── Б ────────────────────────────────────────────────────────────────────
    print("\nБ. ответ сервера = расчёт на входе, собранном от руки")
    инфо = {pid: {"unit": 24 if p.get("cat") == "Пиво" else 1, "cat": p.get("cat") or "",
                  "cost": ЦЕНЫ.get(pid) or float(p.get("price_24_full") or p.get("price_full") or p.get("price") or 0),
                  "trial": p.get("cat") != "Сигареты"} for pid, p in cat.items()}
    eq("позиции, набранные от руки, — те же", c["info"], инфо)
    сам = _plan(D, ЖДЁМ_ПРОДАЖИ, инфо, shelf=ЖДЁМ_ПОЛКИ, trips=ЖДЁМ_ЗАВОЗЫ, fill=ЖДЁМ_МАГАЗИН, districts=районы)
    eq("все клетки всех районов — те же", fc == сам, True)
    eq("клеток — каталог × пять районов", sum(len(fc[o]["cells"]) for o in районы), len(cat) * 5)
    eq("JVC возят с перерывами 41, 4, 7, 4 — запас на неделю", (fc["jvc"]["cover"], fc["jvc"]["gaps"]), (7, [41, 4, 7, 4]))
    eq("остальным — срок по умолчанию", [fc[o]["cover"] for o in районы[1:]], [4, 4, 4, 4])
    К = lambda o, pid: (fc[o]["cells"][pid]["norm"], fc[o]["cells"][pid]["why"])
    eq("p1 в JVC: 10 бутылок за 54 дня — два дня полка была пуста", fc["jvc"]["cells"]["p1"]["per_day"], 0.185)
    eq("p2 в JVC: 58 за 56 дней", fc["jvc"]["cells"]["p2"]["per_day"], 1.036)
    eq("пиво в JVC: полторы коробки за 54 дня — в двух снимках полки его нет", fc["jvc"]["cells"]["p31"]["per_day"], 0.028)
    eq("табак: не брали — ноль: где район работает — пробную не ставим, остальные три не работают",
       [К(o, "p124") for o in районы], [(0, "none"), (0, "none"), (0, "idle"), (0, "idle"), (0, "idle")])
    eq("районы без единой продажи за восемь недель не работают: у всех клеток ноль",
       [sorted({К(o, pid) for pid in cat}) for o in районы[2:]], [[(0, "idle")]] * 3)
    eq("Бизнес Бей с одной продажей за окно — работает: клетки разные",
       sorted({К("bbay", pid)[1] for pid in cat}), ["level", "none", "trial"])
    eq("текила за 250, не брали — пробная", К("bbay", "p66"), (1, "trial"))
    eq("виски за 2000: в JVC брали двадцать недель назад — одна, в других — ноль", (К("jvc", "p30"), К("bbay", "p30")), ((1, "rare"), (0, "none")))
    eq("пиво за 150 там, где не брали, — пробные полкоробки; за 400 — ноль", (К("bbay", "p31"), К("bbay", "p43")), ((0.5, "trial"), (0, "none")))

    # ── В ────────────────────────────────────────────────────────────────────
    print("\nВ. что отдаёт _suggested_norms")
    s = await SR._suggested_norms("bbay", D)
    eq("нулей в ответе нет", [p for p, v in s.items() if not v], [])
    eq("табака и дорогого, чего не брали, нет", [p for p in ("p124", "p30", "p43") if p in s], [])
    eq("пиво — полкоробки, бутылка — целым", (s["p31"], s["p66"], type(s["p66"])), (0.5, 1, int))
    eq("числа — те же, что у расчёта", s, {p: c_["norm"] for p, c_ in fc["bbay"]["cells"].items() if c_["norm"]})
    det = await SR._suggested_norms("jvc", D, detail=True)
    x = fc["jvc"]["cells"]["p1"]
    eq("разбор клетки: норма, ждём, запас, в день, чем взято",
       det["p1"], {"norm": x["norm"], "expect": x["expect"], "safety": x["safety"], "base": 0.185, "cls": x["why"]})
    eq("в разборе тоже без нулевых клеток", [p for p, v in det.items() if not v["norm"]], [])
    eq("срок запаса по районам", await SR._norm_cover(D), {"jvc": 7, "bbay": 4, "silicon": 4, "alguses": 4, "tecom": 4})

    # ── Г ────────────────────────────────────────────────────────────────────
    print("\nГ. память расчёта")
    eq("на все районы и разборы — один сбор из базы", (СЧЁТ["заказы"], len(ВЫЗОВЫ)), (1, 1))
    eq("полки спросили за 58 дней: восемь недель и два дня перед ними", СЧЁТ["полки"], [58])
    eq("второй раз — тот же ответ без базы", ((await SR._forecast(D)) is fc, СЧЁТ["заказы"]), (True, 1))
    SR._FORECAST["at"] -= SR.FORECAST_TTL + 1
    fc2 = await SR._forecast(D)
    eq("через четверть часа считает заново", (fc2 is fc, fc2 == fc, СЧЁТ["заказы"], len(ВЫЗОВЫ)), (False, True, 2, 2))
    eq("прочитанные снимки полок заново не читает — только дни, где их не было", СЧЁТ["полки"], [58, 55])
    eq("срок жизни расчёта — четверть часа", SR.FORECAST_TTL, 900)
    СЧЁТ["сбой"] = True
    SR._FORECAST["at"] -= SR.FORECAST_TTL + 1
    eq("база не ответила — держим прежний расчёт", ((await SR._forecast(D)) is fc2, СЧЁТ["заказы"]), (True, 3))
    eq("и минуту базу не дёргаем", ((await SR._forecast(D)) is fc2, СЧЁТ["заказы"]), (True, 3))
    SR._FORECAST["at"] -= 61
    eq("через минуту пробуем снова", ((await SR._forecast(D)) is fc2, СЧЁТ["заказы"]), (True, 4))
    try:
        await SR._forecast(день(1)); вышло = "ответил"
    except RuntimeError:
        вышло = "ошибка"
    eq("расчёта другого дня в памяти нет — ошибка уходит наверх, нулей вместо норм нет", вышло, "ошибка")
    eq("а расчёт дня остался в памяти", (await SR._forecast(D)) is fc2, True)
    SR.forecast_drop()
    try:
        await SR._forecast(D); вышло = "ответил"
    except RuntimeError:
        вышло = "ошибка"
    eq("память пуста и база молчит — ошибка", вышло, "ошибка")
    СЧЁТ["сбой"] = False
    fc3 = await SR._forecast(D)
    eq("база вернулась — расчёт тот же", fc3 == fc, True)
    eq("после сброса памяти полки читаются заново целиком", СЧЁТ["полки"][-1], 58)
    n = len(ВЫЗОВЫ)
    await SR._forecast(день(1))
    eq("другой день — свой расчёт", (len(ВЫЗОВЫ) - n, ВЫЗОВЫ[-1]["day"], SR._FORECAST["key"]), (1, день(1), день(1)))
    eq("в него уже идёт вчерашняя «сама смена»: 50 бутылок p1", ВЫЗОВЫ[-1]["sales"]["jvc"]["p1"].get(D), 50)
    for i in range(SR.SHELVES_KEEP + 30):
        SR._SHELVES[f"1999-{1 + i // 28:02d}-{1 + i % 28:02d}"] = {}
    SR._FORECAST["at"] -= SR.FORECAST_TTL + 1
    await SR._forecast(день(1))
    eq("снимков в памяти — не больше двухсот дней, остаются свежие",
       (len(SR._SHELVES) <= SR.SHELVES_KEEP, "2026-11-15" in SR._SHELVES), (True, True))
    SR.forecast_drop()
    fc = await SR._forecast(D)

    # ── Д ────────────────────────────────────────────────────────────────────
    print("\nД. страницы")
    N1, N2 = fc["jvc"]["cells"]["p1"]["norm"], fc["jvc"]["cells"]["p2"]["norm"]
    st, w = await зови(SR.handle_norms, f"/api/owner/stock/norms?district=jvc&day={D}")
    rows = {r["id"]: r for r in w["rows"]}
    eq("«Нормы» JVC: запас на неделю по продажам за 56 дней", (st, w["cover_days"], w["window_days"]), (200, 7, 56))
    eq("строка p1: норма = расчёт, разбор — тот же", {k: rows["p1"][k] for k in ("norm", "suggested", "manual", "per_day", "expect", "safety", "cls")},
       {"norm": N1, "suggested": N1, "manual": False, "per_day": 0.185, "expect": x["expect"], "safety": x["safety"], "cls": x["why"]})
    eq("вручную — ничего, заморожено — ноль", (w["manual"], w["frozen_aed"]), (0, 0))
    eq("табака без нормы и остатка в списке нет", "p124" in rows, False)
    st, w = await зови(SR.handle_norms, f"/api/owner/stock/norms?district=bbay&day={D}")
    rows = {r["id"]: r for r in w["rows"]}
    eq("«Нормы» Бизнес Бей: срок по умолчанию", w["cover_days"], 4)
    eq("РАСЧЁТ ПИВА — ПОЛКОРОБКИ, а не ноль", (rows["p31"]["suggested"], rows["p31"]["norm"], rows["p31"]["cls"]), (0.5, 0.5, "trial"))

    st, w = await зови(SR.handle_norms, f"/api/owner/stock/norms?district=silicon&day={D}")
    eq("«Нормы» района, который не работает: строк нет, полка по норме — ноль",
       (st, w["rows"], w["norm_qty"], w["norm_aed"], w["manual"], w["frozen_aed"]), (200, [], 0, 0, 0, 0))

    b = await SR.norms_board(D)
    it = {i["id"]: i for i in b["items"]}
    eq("доска оператора: у неработающих районов норм нет", [b["by_district"][o]["norm"] for o in районы[2:]], [0, 0, 0])
    eq("доска оператора: те же числа, пиво полкоробки, табак ноль",
       (it["p1"]["norm"]["jvc"], it["p31"]["norm"]["bbay"], it["p124"]["norm"]), (N1, 0.5, {o: 0 for o in районы}))
    eq("итог района на доске — сумма расчёта", b["by_district"]["bbay"]["norm"], SR._num(sum(v["norm"] for v in fc["bbay"]["cells"].values())))

    SR.base_drop()
    o = await SR.order_rows(D, live=True)
    r = {x_["id"]: x_ for x_ in o["all_rows"]}
    eq("ЗАЯВКА: норма клетки = расчёт; полка пуста — просим до нормы", (r["p1"]["cells"]["jvc"]["norm"], r["p1"]["cells"]["jvc"]["suggested"], r["p1"]["cells"]["jvc"]["calc"]), (N1, N1, N1))
    eq("пиво: норма полкоробки — в заявке коробка", (r["p31"]["cells"]["bbay"]["norm"], r["p31"]["cells"]["bbay"]["suggested"], r["p31"]["cells"]["bbay"]["calc"]), (0.5, 0.5, 1))
    eq("срок запаса: по районам и самый длинный; окно 56 дней", (o["cover_by"], o["cover_days"], o["window_days"]),
       ({"jvc": 7, "bbay": 4, "silicon": 4, "alguses": 4, "tecom": 4}, 7, 56))
    eq("табак в заявку магазину не идёт и сам не заказывается", ("p124" in r, o["tobacco_qty"], o["tobacco_rows"]), (False, 0, []))
    eq("неработающим районам заявка не просит ничего",
       [sum(x_["cells"][o_]["calc"] for x_ in o["all_rows"]) for o_ in районы[2:]], [0, 0, 0])
    eq("сверх расчёта ничего не стоит: ноль, целым", (o["frozen_aed"], type(o["frozen_aed"])), (0, int))
    eq("заявка просит ровно расчёт: сумма по району", sum(x_["cells"]["bbay"]["calc"] for x_ in o["all_rows"]),
       sum(-(-v["norm"] // 1) for p, v in fc["bbay"]["cells"].items() if cat[p].get("cat") != "Сигареты"))

    await db.set_stock_norm("jvc", "p1", N1 + 3, 1)       # вручную выше расчёта
    await db.set_stock_norm("bbay", "p31", 0, 1)          # ноль — тоже норма
    await db.set_stock_norm("jvc", "p124", 6, 1)          # табак руками
    SR.base_drop()
    o = await SR.order_rows(D, live=True)
    r = {x_["id"]: x_ for x_ in o["all_rows"]}
    eq("ручная норма сильнее расчёта, расчёт виден рядом", (r["p1"]["cells"]["jvc"]["norm"], r["p1"]["cells"]["jvc"]["suggested"], r["p1"]["cells"]["jvc"]["calc"]), (N1 + 3, N1, N1 + 3))
    eq("ручной ноль — ноль: пробную расчёт не подставляет", (r["p31"]["cells"]["bbay"]["norm"], r["p31"]["cells"]["bbay"]["suggested"], r["p31"]["cells"]["bbay"]["calc"]), (0, 0.5, 0))
    eq("сверх расчёта: три бутылки по цене продажи", o["frozen_aed"], 3 * SR._price(cat["p1"]))
    eq("табак с ручной нормой считается, как раньше, своим списком", (o["tobacco_qty"], [x_["id"] for x_ in o["tobacco_rows"]]), (6, ["p124"]))
    st, w = await зови(SR.handle_norms, f"/api/owner/stock/norms?district=jvc&day={D}")
    rows = {x_["id"]: x_ for x_ in w["rows"]}
    eq("«Нормы»: строка вручную, расчёт прежний", (rows["p1"]["norm"], rows["p1"]["suggested"], rows["p1"]["manual"], w["manual"]), (N1 + 3, N1, True, 2))

    res = await SR.freeze_order(D)
    eq("заявку собрали", (res.get("ok"), res.get("buy_day")), (True, день(1)))
    doc = await d.zayavki.find_one({"_id": D})
    eq("в снимке расчёт пива — полкоробки", (doc["base"]["p32"]["bbay"]["suggested"], doc["base"]["p32"]["bbay"]["norm"], doc["base"]["p32"]["bbay"]["calc"]), (0.5, 0.5, 1))
    SR.base_drop()
    o = await SR.order_rows(D)
    r = {x_["id"]: x_ for x_ in o["all_rows"]}
    eq("СОБРАННАЯ заявка читает расчёт пива из снимка полкоробкой", (o["frozen"], r["p32"]["cells"]["bbay"]["suggested"], r["p32"]["cells"]["bbay"]["norm"], r["p32"]["cells"]["bbay"]["calc"]), (True, 0.5, 0.5, 1))
    eq("у собранной заявки срока запаса нет", (o["cover_days"], o["cover_by"], o["window_days"]), (None, {}, 56))
    eq("сверх расчёта — то же число, что до сборки", o["frozen_aed"], 3 * SR._price(cat["p1"]))
    n = len(ВЫЗОВЫ)
    SR.forecast_drop(); SR.base_drop()
    await SR.order_rows(D)
    eq("собранная заявка расчёт не поднимает", len(ВЫЗОВЫ) - n, 0)

    st, _ = await зови(SR.handle_norm_reset, "/api/owner/stock/norm/reset", {"district": "jvc", "product_id": "p1", "to": N1, "as": "Савва"})
    SR.base_drop()
    o = await SR.order_rows(D, live=True)
    r = {x_["id"]: x_ for x_ in o["all_rows"]}
    eq("«вернуть расчёт»: норма снова расчётная", (st, r["p1"]["cells"]["jvc"]["norm"], "jvc:p1" in await db.get_stock_norms()), (200, N1, False))
    лог = await d.stock_changes.find({"kind": "norm", "product_id": "p1"}).to_list(10)
    eq("в истории норм — запись о возврате к расчёту: кто, было, стало",
       [(x_.get("district"), x_.get("old"), x_.get("new"), x_.get("how"), x_.get("by")) for x_ in лог], [("jvc", N1 + 3, N1, "reset", "Савва")])
    eq("нормы p2 расчёт не трогал", r["p2"]["cells"]["jvc"]["norm"], N2)
    await db.set_stock_norm("silicon", "p1", 4, 1)
    SR.base_drop()
    o = await SR.order_rows(D, live=True)
    r = {x_["id"]: x_ for x_ in o["all_rows"]}
    eq("ручная норма в районе, который не работает, главнее: заявка просит её, расчёта рядом нет",
       (r["p1"]["cells"]["silicon"]["norm"], r["p1"]["cells"]["silicon"]["suggested"], r["p1"]["cells"]["silicon"]["calc"]), (4, 0, 4))
    eq("и «лишним на полке» программа её не считает: расчёта у клетки нет", o["frozen_aed"], 0)
    await db.del_stock_norm("silicon", "p1")
    SR.base_drop()

    # ── Е ────────────────────────────────────────────────────────────────────
    print("\nЕ. код и страница")
    eq("прежнего расчёта нет", [n_ for n_ in ("_class_of", "NORM_COVER_DAYS", "NORM_Z", "NORM_LEAD_DAYS", "NORM_SAFETY_CAP",
                                              "NORM_TOP_SHARE", "NORM_MID_SHARE", "NORM_DOW_MIN", "NORM_DOW_CLAMP") if hasattr(SR, n_)], [])
    eq("что нужно критическим остаткам — на месте",
       [n_ for n_ in ("_demand", "_active_from", "_DEMAND", "NORM_HIST_DAYS", "NORM_HALF_LIFE", "NORM_DEAD_SHARE", "NORM_DEAD_RUN", "NORM_MIN_ACTIVE") if not hasattr(SR, n_)], [])
    src = open(os.path.join(ROOT, "stock_routes.py"), encoding="utf-8").read()
    eq("расчёт программы нигде не обрезается до целого", [s_ for s_ in ('int(b.get("suggested")', 'int(d["sug"]', 'int((b.get("sug")', 'int(info.get("norm")') if s_ in src], [])
    eq("сбор для расчёта в базу не пишет", [s_ for s_ in ("insert_", "update_", "replace_", "delete_", ".save(") if s_ in src[src.index("async def _forecast_calc"):src.index("async def _forecast(day")]], [])
    dbsrc = open(os.path.join(ROOT, "db.py"), encoding="utf-8").read()
    кусок = dbsrc[dbsrc.index("async def zayavka_shelves"):dbsrc.index("async def supply_of_day")]
    eq("и две новые выборки базы — только чтение", [s_ for s_ in ("insert_", "update_", "replace_", "delete_") if s_ in кусок], [])
    p = страница()
    eq("страница отработала", p.get("error"), None)
    if not p.get("error"):
        eq("«Нормы»: расчёт пива — «2,5», а не «2 5»", p["beer"], "≈0.5/дн · расчёт <b>2,5</b> · сейчас <b>1,5</b>")
        eq("бутылки — как были", p["bottle"], "≈2/дн · расчёт <b>12</b> · сейчас <b>0</b>")
        eq("тысячи — с пробелом", "расчёт <b>1 250</b>" in p["big"] or "расчёт <b>1 250</b>" in p["big"], True)
        eq("расчёта нет — так и сказано", p["nosug"], "расчёта нет · сейчас <b>2</b>")
        eq("ручная строка: расчёт полкоробки и «вернуть расчёт»", p["manual"].startswith("≈1/дн · расчёт <b>0,5</b> · сейчас <b>0</b><br>") and "вернуть расчёт" in p["manual"], True)

    print("\nИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
