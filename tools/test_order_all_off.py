"""Заявка магазину: снять можно и последний район (владелец, 16 дек 2026: «сделай так чтобы
операторы могли ве районы отключить в заявке а то им выдает ошибкк типо нельзя выключить все
районы»).

Что было. Ручка «снять район с заявки» (stock_routes.handle_order_district — её зовут и панель
оператора, и STAR) последний район снять не давала: 409 last_district, на экране «Нельзя выключить
все районы». Каждый оператор снимает свой район — и тот, кто снимал последним, получал отказ. Запрет
стоял с 24 сен 2026 (8f200c4) моим решением: «пустая заявка — не заявка».

Теперь. Снять можно и последний: сняты все — в заявке ничего, итог ноль, у каждого района подпись,
кто и когда его снял. Вернуть можно любой — он встаёт со своими числами.

Исполняется настоящее: ручки на базе в памяти — панель оператора (GET /api/operator/stock/order,
POST /api/operator/stock/order/district, с проверкой «свой район») и STAR (GET /api/owner/stock/order,
POST /api/owner/stock/order/district), заявка собрана настоящей freeze_order. Окно оператора —
operator/order.js в node на малом DOM (tools/mini_dom.js), STAR — ordDistOff и карточки районов
(ordDistricts) из owner/index.html в node; обе страницы получают ответы настоящих ручек на те самые
запросы, что прислали (тест сверяет тело запроса). Ожидаемые числа — вторым счётом, от полки и норм,
которые тест сам положил. Люди выдуманы, районы и каталог настоящие.

  А. Случай владельца: каждый оператор снимает свои районы своей ручкой — последний тоже снят;
     у старшего все пять «не везём» с подписью оператора, итог ноль; вернули — числа на месте.
  Б. Старший оператор снимает все пять подряд; STAR снимает последний; чужой район и незнакомый
     район — отказ, как и раньше.
  В. Окно оператора: «Не везём сюда» у последнего района — снят, всплыло «… — не везём».
  Г. STAR: «Отменить» у последнего района — снят, всплыло «… — не везём», у всех пяти карточек
     «Вернуть в заявку».
  Д. По тексту: слов об отказе нет ни на сервере, ни на страницах; панель оператора грузит новый
     order.js.
  Е. Чуткость: нарочно испорченные правила сервера и страниц — каждое тест ловит.

    python3 tools/test_order_all_off.py [--без-порч]
"""
import asyncio, inspect, json, os, re, subprocess, sys, tempfile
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
if hasattr(staff, "OPERATOR_BY_ID"):
    staff.OPERATOR_BY_ID.clear()

import db, operator_routes as OP, stock_routes as SR                # noqa: E402
from config_offices import OFFICE_IDS, OFFICE_CODES                # noqa: E402

ДЕНЬ, ЗАКУП = "2026-12-15", "2026-12-16"                           # смена и день закупки по её заявке
T0 = datetime(2026, 12, 15, 0, 0, tzinfo=timezone.utc)
ВЕЗДЕ, ОДИН, ПИВО = "p1", "p5", "p43"                              # во всех районах · только B1 · пиво в B2
ЧЕЙ = {x["district"]: x["operator"] for x in СОСТАВ}               # кто отвечает за район
СТАРШИЙ = "Тест-старший"                                           # имя старшего в STAR
# Сколько просит каждый район — вторым счётом, от полки и норм ниже: везде полка 0 при норме 10;
# у B1 ещё позиция с полкой 1 при норме 4; у B2 — пиво, полкоробки при норме 2 коробки.
ПРОСИТ = {"jvc": 10 + 3, "bbay": 10 + 2, "silicon": 10, "alguses": 10, "tecom": 10}
ВСЕГО = sum(ПРОСИТ.values())                                       # 55
# Случай владельца: каждый оператор снимает свои районы; последним — B4 Мирона.
ПОРЯДОК = ["jvc", "bbay", "tecom", "silicon", "alguses"]
ПОСЛЕДНИЙ = ПОРЯДОК[-1]
ОП_ПУТЬ, СТ_ПУТЬ = "/api/operator/stock/order", "/api/owner/stock/order"
ОКНО_JS_ФАЙЛ = os.path.join(ROOT, "operator", "order.js")
СТРАНИЦА = os.path.join(ROOT, "owner", "index.html")
ПАНЕЛЬ = os.path.join(ROOT, "operator", "index.html")

FAIL, ВСЕГО_ПУНКТОВ, ТИХО = [], [0], [False]
def eq(имя, дали, ждём):
    ок = дали == ждём
    ВСЕГО_ПУНКТОВ[0] += 1
    if not ТИХО[0]:
        print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def оп(h, body=None, кто="Олеся"):
    """Ручка панели оператора мимо подписи телеграма: GET (body=None) или POST."""
    r = make_mocked_request("POST" if body is not None else "GET",
                            ОП_ПУТЬ + ("" if body is not None else "?as=" + quote(кто)))
    r["op_id"] = 501; r["op_user"] = {"id": 501}; r["op_test"] = False
    if body is not None:
        r._read_bytes = json.dumps(body).encode()
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


async def ст(h, body=None):
    """Ручка STAR от старшего."""
    r = make_mocked_request("POST" if body is not None else "GET", СТ_ПУТЬ)
    r["owner_id"] = 1; r["owner_user"] = {"id": 1}
    if body is not None:
        r._read_bytes = json.dumps(body).encode()
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


async def у_старшего():
    return (await ст(SR.handle_order))[1]


def район(d, oid):
    return next(x for x in d["districts"] if x["id"] == oid)


def снять(oid, off=True, кто=None):
    return {"day": ДЕНЬ, "district": oid, "off": off, "as": кто or ЧЕЙ[oid]}


async def хроника():
    return [(e.get("kind"), e.get("district") or "", e.get("who") or "")
            for e in await db._db.supply_events.find({"kind": {"$in": ["order_off", "order_on"]}})
            .sort("at", 1).to_list(length=500)]


async def завести(имя):
    """Смена ДЕНЬ: полка и нормы такие, что заявка просит ПРОСИТ; заявка собрана настоящей freeze_order."""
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
                       "actual": q, "counted": True} for p, q in ((ВЕЗДЕ, 0), (ОДИН, 1), (ПИВО, 0.5))]})
        await db.set_stock_norm(oid, ВЕЗДЕ, 10, 1)
    await db.set_stock_norm("jvc", ОДИН, 4, 1)
    await db.set_stock_norm("bbay", ПИВО, 2, 1)
    await SR.freeze_order(ДЕНЬ)


# ── сервер ───────────────────────────────────────────────────────────────────
async def сервер():
    """А и Б. Возвращает ответы ручек для страниц (В, Г)."""
    if not ТИХО[0]:
        print("── А. случай владельца: каждый оператор снимает свои районы ───")
    await завести("ambar_all_off_a")
    now = await SR.order_now()
    eq("А0 заявка собрана, закупка сегодня, открыта целиком",
       (now.get("day"), now.get("buy_day"), now.get("live"), sorted(now.get("ready") or [])),
       (ДЕНЬ, ЗАКУП, True, sorted(OFFICE_IDS)))
    s = await у_старшего()
    eq("А0 ни один район не снят, заявка просит по районам — как посчитано от полки и норм",
       (s["off"], s["total_qty"], {x["id"]: sum((r["cells"][x["id"]]["need"] or 0) for r in s["all_rows"]) for x in s["districts"]}),
       ([], ВСЕГО, ПРОСИТ))

    ответы = []
    for oid in ПОРЯДОК[:-1]:
        ответы.append(await оп(OP.handle_op_order_district, снять(oid)))
    eq("А1 четыре оператора сняли свои районы — каждый раз ответ 200",
       [st for st, _ in ответы], [200] * 4)
    s = await у_старшего()
    eq("А1 осталась B4 — заявка просит только её", (s["off"], s["total_qty"]),
       (sorted(ПОРЯДОК[:-1]), ПРОСИТ[ПОСЛЕДНИЙ]))

    окно = {"who": ЧЕЙ[ПОСЛЕДНИЙ], "last": ПОСЛЕДНИЙ}
    окно["gets"] = [(await оп(OP.handle_op_order, кто=ЧЕЙ[ПОСЛЕДНИЙ]))[1]]
    тело = снять(ПОСЛЕДНИЙ)
    st, r = await оп(OP.handle_op_order_district, тело)
    окно["post"] = {"status": st, "body": r, "sent": тело}
    eq("А2 последний район снят своим оператором — 200, сняты все, итог ноль (до 16 дек 2026: 409 last_district)",
       (st, r.get("error"), r.get("off"), r.get("total_qty"), r.get("rows_count")),
       (200, None, sorted(OFFICE_IDS), 0, 0))
    окно["gets"].append((await оп(OP.handle_op_order, кто=ЧЕЙ[ПОСЛЕДНИЙ]))[1])

    s = await у_старшего()
    eq("А3 у старшего все пять «не везём», итог ноль, позиций в заявке нет",
       ([район(s, o)["off"] for o in OFFICE_IDS], s["total_qty"], len(s["rows"])), ([True] * 5, 0, 0))
    eq("А3 у каждого района — кто снял: его оператор, из операторской",
       {o: ((район(s, o).get("off_by") or {}).get("by"), (район(s, o).get("off_by") or {}).get("op")) for o in OFFICE_IDS},
       {o: (ЧЕЙ[o], True) for o in OFFICE_IDS})
    eq("А3 расчёт снятых районов виден — от чего отказались (клетка ноль, расчёт на месте)",
       {o: [(r["cells"][o]["need"], r["cells"][o]["calc"]) for r in s["all_rows"] if r["id"] == ВЕЗДЕ][0] for o in OFFICE_IDS},
       {o: (0, 10) for o in OFFICE_IDS})
    eq("А3 состояние каждой части — «отредактирована» (снял оператор)",
       {o: (район(s, o).get("review") or {}).get("state") for o in OFFICE_IDS}, {o: "edited" for o in OFFICE_IDS})
    v = окно["gets"][-1]
    eq("А3 у оператора то же: все пять сняты, итог ноль", ([район(v, o)["off"] for o in OFFICE_IDS], v["total_qty"]),
       ([True] * 5, 0))
    eq("А3 в хронологии — пять снятий, каждое своим оператором",
       await хроника(), [("order_off", o, f"{ЧЕЙ[o]} · оператор") for o in ПОРЯДОК])

    st, r = await оп(OP.handle_op_order_district, снять("bbay", False))
    s = await у_старшего()
    eq("А4 вернули B2 — она в заявке со своими числами, остальные сняты",
       (st, r.get("off"), s["total_qty"], район(s, "bbay")["off"]),
       (200, sorted(o for o in OFFICE_IDS if o != "bbay"), ПРОСИТ["bbay"], False))

    if not ТИХО[0]:
        print("── Б. старший оператор, STAR, отказы ──────────────────────────")
    await завести("ambar_all_off_b")
    ответы = [await оп(OP.handle_op_order_district, снять(o, кто="Савва"), "Савва") for o in OFFICE_IDS]
    eq("Б1 старший оператор снял все пять подряд — каждый раз 200",
       ([st for st, _ in ответы], ответы[-1][1].get("off"), ответы[-1][1].get("total_qty")),
       ([200] * 5, sorted(OFFICE_IDS), 0))
    for o in OFFICE_IDS:
        await оп(OP.handle_op_order_district, снять(o, False, "Савва"), "Савва")
    s = await у_старшего()
    eq("Б1 вернул все — заявка как была", (s["off"], s["total_qty"]), ([], ВСЕГО))

    for o in ПОРЯДОК[:-1]:
        await оп(OP.handle_op_order_district, снять(o))
    звезда = {"before": await у_старшего()}
    тело = {"day": ДЕНЬ, "district": ПОСЛЕДНИЙ, "off": True, "as": СТАРШИЙ}
    st, r = await ст(SR.handle_order_district, тело)
    звезда["post"] = {"status": st, "body": r, "sent": тело}
    eq("Б2 в STAR снят последний район — 200, сняты все, итог ноль",
       (st, r.get("error"), r.get("off"), r.get("total_qty")), (200, None, sorted(OFFICE_IDS), 0))
    звезда["after"] = await у_старшего()
    eq("Б2 у последнего — подпись старшего, не оператора",
       ((район(звезда["after"], ПОСЛЕДНИЙ).get("off_by") or {}).get("by"), (район(звезда["after"], ПОСЛЕДНИЙ).get("off_by") or {}).get("op")),
       (СТАРШИЙ, False))

    st, r = await оп(OP.handle_op_order_district, снять("jvc", False, "Жанна"))
    eq("Б3 чужой район оператор не трогает — 403 not_yours, как и раньше", (st, r.get("error")), (403, "not_yours"))
    st, r = await ст(SR.handle_order_district, {"day": ДЕНЬ, "district": "нет-такого", "off": True})
    eq("Б3 незнакомый район — 400 unknown_district, как и раньше", (st, r.get("error")), (400, "unknown_district"))
    st, r = await ст(SR.handle_order_district, {"day": ДЕНЬ, "district": "tecom", "off": False, "as": СТАРШИЙ})
    s = await у_старшего()
    eq("Б4 старший вернул B5 — только она в заявке", (st, s["total_qty"], [o for o in OFFICE_IDS if not район(s, o)["off"]]),
       (200, ПРОСИТ["tecom"], ["tecom"]))
    return окно, звезда


# ── окно оператора ───────────────────────────────────────────────────────────
ОКНО_JS = r"""
const fs = require('fs');
const {makeDocument} = require(process.argv[2]);
const SRC = fs.readFileSync(process.argv[3], 'utf8');
const FIX = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));
const o = {};
(async () => {
try{
  let now = 0, seq = 0; const timers = new Map(), intervals = new Map();
  globalThis.setTimeout = (fn, ms) => { const id = ++seq; timers.set(id, {fn, at: now + (ms || 0)}); return id; };
  globalThis.clearTimeout = id => { timers.delete(id); };
  globalThis.setInterval = (fn, ms) => { const id = ++seq; intervals.set(id, {fn, ms}); return id; };
  globalThis.clearInterval = id => { intervals.delete(id); };
  const micro = () => new Promise(r => setImmediate(r));
  const settle = async () => { for(let i = 0; i < 12; i++) await micro(); };
  const document = makeDocument();
  const toasts = [];
  globalThis.window = globalThis; globalThis.document = document; globalThis.curOp = FIX.who;
  window.toast = t => toasts.push(t); window.haptic = () => {}; window.showOv = () => {};
  window.loadFail = fn => '<div class="lf"></div>';
  // сервер — ответы настоящих ручек: заявка до, ответ на снятие, заявка после
  const copy = x => JSON.parse(JSON.stringify(x));
  const calls = []; let g = 0;
  const boom = (status, payload) => Object.assign(new Error('operator api ' + status), {status, payload});
  window.opApi = {opFetch(path, opt){
    opt = opt || {};
    if((opt.method || 'GET') === 'GET'){
      calls.push(['GET', path]);
      const r = FIX.gets[Math.min(g, FIX.gets.length - 1)]; g++;
      return Promise.resolve(copy(r));
    }
    calls.push(['POST', path, copy(opt.body || {})]);
    const p = FIX.post;
    return p.status === 200 ? Promise.resolve(copy(p.body)) : Promise.reject(boom(p.status, copy(p.body)));
  }};
  (0, eval)(SRC);
  const N = window.opOrd, $ = id => document.getElementById(id);
  const T = el => el ? el.textContent.replace(/\s+/g, ' ').trim() : null;
  const tiles = () => $('ozvStrip').querySelectorAll('.ozv-d').map(e => [T(e.querySelector('.ozv-dc')), T(e.querySelector('.ozv-dn')), e.className]);
  const tile = id => $('ozvStrip').querySelectorAll('.ozv-d').find(e => e.getAttribute('onclick').includes("'" + id + "'"));
  const tog = () => { const b = $('ozvTog'); return b ? T(b) : null; };
  await N.open(); await settle();
  o.open = {calls: calls.splice(0), tiles: tiles()};
  tile(FIX.last).click(); await settle();
  o.before = {tog: tog(), head: T($('ozvBar').querySelector('.ozv-dbt b'))};
  toasts.length = 0;
  if($('ozvTog')){ $('ozvTog').click(); await settle(); }
  o.after = {calls: calls.splice(0), toasts: toasts.slice(), tiles: tiles(), tog: tog(),
             bar: $('ozvBar').querySelector('.ozv-db').className};
  tile('all').click(); await settle();
  o.all = T($('ozvBody'));
}catch(e){ o.error = String((e && e.stack) || e).slice(0, 900); }
console.log(JSON.stringify(o));
process.exit(0);
})();
"""


def узел(код, *args):
    with tempfile.TemporaryDirectory() as tmp:
        js = os.path.join(tmp, "run.js")
        open(js, "w", encoding="utf-8").write(код)
        пути = []
        for i, a in enumerate(args):
            if isinstance(a, dict) and "текст" in a:            # подменённый файл страницы
                p = os.path.join(tmp, f"src{i}" + a.get("ext", ".txt"))
                open(p, "w", encoding="utf-8").write(a["текст"])
                пути.append(p)
            elif isinstance(a, (dict, list)):
                p = os.path.join(tmp, f"data{i}.json")
                open(p, "w", encoding="utf-8").write(json.dumps(a, ensure_ascii=False, default=str))
                пути.append(p)
            else:
                пути.append(a)
        r = subprocess.run(["node", js, *пути], capture_output=True, text=True, timeout=120)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stderr or r.stdout or "узел ничего не ответил")[-600:]}


def окно(fix, js_src):
    if not ТИХО[0]:
        print("── В. окно оператора: «Не везём сюда» у последнего района ─────")
    o = узел(ОКНО_JS, os.path.join(ROOT, "tools", "mini_dom.js"), {"текст": js_src, "ext": ".js"}, fix)
    eq("В0 окно исполняется", o.get("error"), None)
    if o.get("error"):
        return
    имя = {x["id"]: x["name"] for x in fix["gets"][0]["districts"]}
    код = {x["id"]: x["code"] for x in fix["gets"][0]["districts"]}
    eq("В1 открыли: четыре плитки «не везём», B4 — со своим числом",
       [t[1] for t in o["open"]["tiles"][1:]],
       [("не везём" if x["id"] != ПОСЛЕДНИЙ else str(ПРОСИТ[ПОСЛЕДНИЙ])) for x in fix["gets"][0]["districts"]])
    eq("В1 у последнего района кнопка «Не везём сюда» на месте",
       (o["before"]["head"], o["before"]["tog"]), (f"{код[ПОСЛЕДНИЙ]} · {имя[ПОСЛЕДНИЙ]}", "Не везём сюда"))
    eq("В2 нажали — ушёл запрос снятия, ровно тот, что принял сервер, затем заявка перечитана",
       o["after"]["calls"], [["POST", ОП_ПУТЬ + "/district", fix["post"]["sent"]], ["GET", ОП_ПУТЬ]])
    eq("В2 всплыло «… — не везём», а не «Нельзя выключить все районы»",
       o["after"]["toasts"], [имя[ПОСЛЕДНИЙ] + " — не везём"])
    eq("В2 все пять плиток районов «не везём»", [t[1] for t in o["after"]["tiles"][1:]], ["не везём"] * 5)
    eq("В2 у снятого района — «Вернуть в заявку», полоса снятого",
       (o["after"]["tog"], o["after"]["bar"]), ("Вернуть в заявку", "ozv-db off"))
    eq("В3 во «Все» — «Позиций нет»", o.get("all"), "Позиций нет")


# ── STAR ─────────────────────────────────────────────────────────────────────
ЗВЕЗДА_JS = r"""
const fs = require('fs');
const {makeDocument} = require(process.argv[2]);
const src = fs.readFileSync(process.argv[3], 'utf8');
const FIX = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));
const out = {};
(async () => {
try{
  const need = (re, what) => { const m = src.match(re); if(!m) throw new Error('на странице нет: ' + what); return m[0]; };
  const fn = name => need(new RegExp('\\nfunction ' + name + '\\([^)]*\\)\\{[\\s\\S]*?\\n\\}\\n'), name);
  const afn = name => need(new RegExp('\\nasync function ' + name + '\\([^)]*\\)\\{[\\s\\S]*?\\n\\}\\n'), name);
  const line = name => need(new RegExp('\\nfunction ' + name + '\\([^)]*\\)\\{[^\\n]*\\}\\n'), name);
  // Значки, деньги, всплывашка, перерисовка и сеть — заглушки; всё остальное — код страницы.
  const page = [
    "var ORD = {d: null, fold: {}, open: '', q: '', view: ''}, ACC_SUP = null;",
    "function ocI(n){ return '<svg data-i=\"' + n + '\"></svg>'; }",
    "function fmt(n){ return String(n); }",
    "function _normRuleText(){ return ''; } function _noscanWord(){ return ''; }",
    "var TOASTS = [], RENDERS = [0], CALLS = [];",
    "function _toast(t){ TOASTS.push(t); }",
    "function _meName(){ return WHO; }",
    "function ordRenderKeep(){ RENDERS[0]++; }",
    "var Telegram = {WebApp: {HapticFeedback: {notificationOccurred(){}, selectionChanged(){}}}};",
    "var ownerApi = {ownerFetch(path, opt){ opt = opt || {}; const m = opt.method || 'GET';" +
      " CALLS.push([m, path, JSON.parse(JSON.stringify(opt.body || opt.params || null))]);" +
      " if(m === 'POST') return POST.status === 200 ? Promise.resolve(JSON.parse(JSON.stringify(POST.body)))" +
      "   : Promise.reject(Object.assign(new Error('owner api ' + POST.status), {status: POST.status, payload: POST.body}));" +
      " return Promise.resolve(JSON.parse(JSON.stringify(AFTER))); }};",
    line('escS'), fn('pluralize'), need(/\nfunction fmtQty\(n\)\{[^\n]*\n[^\n]*\}\n/, 'fmtQty'),
    line('_ordCap'), line('_ordNum'), need(/\nconst FOLD_MIN = \d+;/, 'FOLD_MIN'),
    fn('_utcDate'), need(/\nconst _hm = iso => \{[\s\S]*?\};\n/, '_hm'),
    fn('_ordParts'), fn('_ordPartsChips'), fn('_ordPartsWord'), fn('_ordPhase'), fn('_ordOpMark'), fn('_ordBuySrc'),
    fn('_ordOffBy'), fn('_ordInBy'), need(/\nconst ORD_REVIEW = \{[\s\S]*?\};\n/, 'ORD_REVIEW'), fn('_ordReviewStrip'),
    fn('_ordShiftStrip'), fn('_ordDistWait'), fn('_ordDistSub'), fn('_ordAskedText'),
    fn('_ordTasks'), fn('_ordReceipt'), fn('ordRow'), fn('_ordCellCalc'), fn('_ordStepper'), fn('_ordCodesLine'),
    fn('ordRowAll'), fn('ordDistricts'), afn('ordDistOff'),
  ].join('\n');
  const api = new Function('WHO', 'POST', 'AFTER',
    page + '\nreturn {ORD, ordDistricts, ordDistOff, TOASTS, RENDERS, CALLS};')(FIX.who, FIX.post, FIX.after);
  const T = el => el ? el.textContent.replace(/\s+/g, ' ').trim() : null;
  const dom = html => { const doc = makeDocument(); doc.body.innerHTML = html; return doc.body; };
  const cards = d => dom(api.ordDistricts(d.all_rows || d.rows || [], d.districts || [], '')).querySelectorAll('.oc-district')
    .map(e => [e.dataset.d, e.className.split(' ').includes('is-off'),
               e.querySelectorAll('button').filter(b => (b.getAttribute('onclick') || '').includes('ordDistOff')).map(T)]);
  api.ORD.d = JSON.parse(JSON.stringify(FIX.before));
  out.before = cards(api.ORD.d);
  await api.ordDistOff(FIX.last, true);
  out.calls = api.CALLS; out.toasts = api.TOASTS; out.renders = api.RENDERS[0];
  out.offs = (api.ORD.d.districts || []).map(x => !!x.off);
  out.after = cards(api.ORD.d);
}catch(e){ out.error = String((e && e.stack) || e).slice(0, 900); }
console.log(JSON.stringify(out));
process.exit(0);
})();
"""


def звезда(fix, page_src):
    if not ТИХО[0]:
        print("── Г. STAR: «Отменить» у последнего района ─────────────────────")
    fix = dict(fix, who=СТАРШИЙ, last=ПОСЛЕДНИЙ)
    o = узел(ЗВЕЗДА_JS, os.path.join(ROOT, "tools", "mini_dom.js"), {"текст": page_src, "ext": ".html"}, fix)
    eq("Г0 страница исполняется", o.get("error"), None)
    if o.get("error"):
        return
    имя = {x["id"]: x["name"] for x in fix["before"]["districts"]}
    eq("Г1 до нажатия: четыре карточки «Вернуть в заявку», у последней — «Отменить»",
       [(d, off, b) for d, off, b in o["before"]],
       [(o_, o_ != ПОСЛЕДНИЙ, ["Отменить"] if o_ == ПОСЛЕДНИЙ else ["Вернуть в заявку"]) for o_ in OFFICE_IDS])
    eq("Г2 ушёл запрос снятия, ровно тот, что принял сервер, затем заявка перечитана",
       o["calls"], [["POST", СТ_ПУТЬ + "/district", fix["post"]["sent"]], ["GET", СТ_ПУТЬ, {"day": ДЕНЬ}]])
    eq("Г2 всплыло «… — не везём», а не «Нельзя выключить все районы»; страница перерисована",
       (o["toasts"], o["renders"]), ([имя[ПОСЛЕДНИЙ] + " — не везём"], 1))
    eq("Г3 после: сняты все пять, у каждой карточки «Вернуть в заявку»",
       (o["offs"], [(d, off, b) for d, off, b in o["after"]]),
       ([True] * 5, [(o_, True, ["Вернуть в заявку"]) for o_ in OFFICE_IDS]))


# ── текст ────────────────────────────────────────────────────────────────────
def текст(js_src, page_src, panel_src):
    if not ТИХО[0]:
        print("── Д. по тексту ────────────────────────────────────────────────")
    srv = "".join(open(os.path.join(ROOT, f), encoding="utf-8").read() for f in ("stock_routes.py", "operator_routes.py"))
    код_сервера = "\n".join(l for l in srv.splitlines() if not l.lstrip().startswith("#"))
    eq("Д1 отказа last_district сервер больше не отдаёт (в коде, не в комментариях)",
       bool(re.search(r"""["']last_district["']""", код_сервера)), False)
    eq("Д2 на страницах нет слов «Нельзя выключить все районы»",
       ("Нельзя выключить все районы" in js_src, "Нельзя выключить все районы" in page_src), (False, False))
    eq("Д3 панель оператора грузит новый order.js (версия сменена — планшеты возьмут свежий файл)",
       re.findall(r'<script src="order\.js\?v=(\d+)"></script>', panel_src), ["10"])


# ── прогон ───────────────────────────────────────────────────────────────────
def исходник(mod, имя):
    return inspect.getsource(getattr(mod, имя))


def подменить(mod, имя, было, стало):
    """Нарочно испорченное правило сервера: функция модуля пересобирается из своего текста с правкой."""
    src = исходник(mod, имя)
    assert src.count(было) == 1, (имя, было[:60], src.count(было))
    exec(compile(src.replace(было, стало), mod.__file__, "exec"), mod.__dict__)


async def прогон(порча=None):
    FAIL.clear()
    js_src = open(ОКНО_JS_ФАЙЛ, encoding="utf-8").read()
    page_src = open(СТРАНИЦА, encoding="utf-8").read()
    panel_src = open(ПАНЕЛЬ, encoding="utf-8").read()
    прежние = {}
    if порча:
        где, имя, было, стало = порча
        if где in ("stock_routes", "operator_routes"):
            mod = SR if где == "stock_routes" else OP
            прежние[(mod, имя)] = getattr(mod, имя)
            подменить(mod, имя, было, стало)
        else:
            текст_ = {"order.js": js_src, "owner": page_src, "panel": panel_src}[где]
            assert текст_.count(было) == 1, (где, было[:60], текст_.count(было))
            текст_ = текст_.replace(было, стало)
            if где == "order.js": js_src = текст_
            elif где == "owner": page_src = текст_
            else: panel_src = текст_
    try:
        fix_окно, fix_звезда = await сервер()
        окно(fix_окно, js_src)
        звезда(fix_звезда, page_src)
        текст(js_src, page_src, panel_src)
    except Exception as e:                                          # noqa: BLE001
        FAIL.append(f"упал: {type(e).__name__}: {e}")
    finally:
        for (mod, имя), f in прежние.items():
            setattr(mod, имя, f)
    return list(FAIL)


ПРОВЕРКА = "    off = bool(body.get(\"off\"))\n"
def _отказ(условие):
    return ПРОВЕРКА + ("    if off and " + условие + ":\n"
                       "        return web.json_response({\"error\": \"last_district\"}, status=409, headers=CORS_HEADERS)\n")
ЗАПИСЬ = "    await db.zayavka_off_set(day, district, off, by=имя, op=bool(op))\n"

ПОРЧИ = [
    ("последний район — снова отказ 409 last_district, как до 16 дек 2026",
     ("stock_routes", "handle_order_district", ПРОВЕРКА, _отказ("len(set(await db.zayavka_off(day)) | {district}) >= len(OFFICE_IDS)"))),
    ("отказ остался только оператору",
     ("stock_routes", "handle_order_district", ПРОВЕРКА,
      _отказ("request.get(\"by_operator\") and len(set(await db.zayavka_off(day)) | {district}) >= len(OFFICE_IDS)"))),
    ("отказ остался только в STAR",
     ("stock_routes", "handle_order_district", ПРОВЕРКА,
      _отказ("not request.get(\"by_operator\") and len(set(await db.zayavka_off(day)) | {district}) >= len(OFFICE_IDS)"))),
    ("отказ уже на четвёртом снятом районе",
     ("stock_routes", "handle_order_district", ПРОВЕРКА, _отказ("len(set(await db.zayavka_off(day)) | {district}) >= len(OFFICE_IDS) - 1"))),
    ("последний «снят» ответом 200, а в базу не записан",
     ("stock_routes", "handle_order_district", ЗАПИСЬ,
      "    if not (off and len(set(await db.zayavka_off(day)) | {district}) >= len(OFFICE_IDS)):\n    " + ЗАПИСЬ)),
    ("сняли последний — сервер сам возвращает все районы",
     ("stock_routes", "handle_order_district", ЗАПИСЬ,
      ЗАПИСЬ + "    if off and len(set(await db.zayavka_off(day))) >= len(OFFICE_IDS):\n"
               "        for _o in OFFICE_IDS:\n            await db.zayavka_off_set(day, _o, False)\n")),
    ("заявка при всех снятых районах считает, будто снятых нет",
     ("stock_routes", "order_rows", "\n    off = set(await db.zayavka_off(day))\n",
      "\n    off = set(await db.zayavka_off(day))\n    if len(off) >= len(OFFICE_IDS):\n        off = set()\n")),
    ("окно оператора само не даёт снять последний район",
     ("order.js", None, "    const off = !x.off, day = S.d.day;\n",
      "    const off = !x.off, day = S.d.day;\n"
      "    if(off && dists().filter(y => !y.off).length <= 1){ say('Нельзя выключить все районы', 'err'); return; }\n")),
    ("окно оператора: у последнего района нет «Не везём сюда»",
     ("order.js", None, "      ${canD(x.id) ? `<button class=\"ozv-btn",
      "      ${canD(x.id) && (x.off || dists().filter(y => !y.off).length > 1) ? `<button class=\"ozv-btn")),
    ("окно оператора: ответ 200 на последний район показан ошибкой",
     ("order.js", None, "      say(off ? `${x.name || x.id} — не везём`",
      "      if(off && dists().filter(y => !y.off).length <= 1) throw {payload: {error: 'last_district'}};\n"
      "      say(off ? `${x.name || x.id} — не везём`")),
    ("STAR сам не даёт снять последний район",
     ("owner", None, "async function ordDistOff(id, off){\n  if(ORD.busy) return;\n",
      "async function ordDistOff(id, off){\n  if(ORD.busy) return;\n"
      "  if(off && ((ORD.d || {}).districts || []).filter(y => !y.off).length <= 1){ _toast('Нельзя выключить все районы'); return; }\n")),
    ("STAR: у последнего района нет «Отменить»",
     ("owner", None,
      "</span><button type=\"button\" onclick=\"ordDistOff('${x.id}', true)\">Отменить</button>`}</div>",
      "</span>${dist.filter(y => !y.off).length > 1 ? `<button type=\"button\" onclick=\"ordDistOff('${x.id}', true)\">Отменить</button>` : ''}`}</div>")),
    ("панель оператора грузит прежний order.js — версия не сменена",
     ("panel", None, "order.js?v=10", "order.js?v=9")),
]


async def main():
    провалы = await прогон()
    основных = ВСЕГО_ПУНКТОВ[0]
    if "--без-порч" in sys.argv:
        print(("\nВСЁ СОШЛОСЬ — пунктов " + str(основных)) if not провалы else f"\nПРОВАЛЫ ({len(провалы)}): {провалы}")
        return 1 if провалы else 0
    if провалы:
        print(f"\nПРОВАЛЫ ({len(провалы)}): {провалы}")
        return 1
    print("── Е. чуткость: нарочно испорченные правила ──────────────────────")
    ТИХО[0] = True
    не_пойманы, итоги = [], []
    for имя, порча in ПОРЧИ:
        # Поймана — только провалом пункта: порча, от которой тест упал или страница не исполнилась,
        # ничего не доказывает (так порча могла бы «пройти» любой тест).
        провалы = [f for f in await прогон(порча)
                   if not f.startswith("упал") and not f.startswith(("В0 ", "Г0 "))]
        n = len(провалы)
        итоги.append((имя, n))
        print(("  ok  " if n else "  FAIL") + f" {имя} — провалов {n}")
        if not n:
            не_пойманы.append(имя)
    ТИХО[0] = False
    FAIL.clear()
    for имя in не_пойманы:
        FAIL.append("порча не поймана: " + имя)
    eq(f"Е все {len(ПОРЧИ)} порч пойманы", не_пойманы, [])
    if FAIL:
        print(f"\nПРОВАЛЫ ({len(FAIL)}): {FAIL}")
        return 1
    print(f"\nВСЁ СОШЛОСЬ — пунктов {основных + 1} (из них порч {len(ПОРЧИ)}, все пойманы)")
    return 0


sys.exit(asyncio.run(main()))
