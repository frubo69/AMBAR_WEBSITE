"""Заправка: сначала машина (владелец, 8 дек 2026: «сделай так чтобы при
заправке сначала нужно было выбрать автомобиль который заправляешь»).

Смысл: водитель на странице «Бензин» сначала выбирает машину из общего списка,
и только потом вписывает сумму, оплату и снимает чек. В записи заправки
остаются id машины и её подпись на день заправки, старший видит её в заявке.

  • список машин приходит вместе с расходами: своя первой, дальше по модели и
    номеру, без модели — в конце; чья машина, в списке не сказано;
  • новое приложение шлёт поле car всегда: пустое или неизвестное — 400
    car_required, запись не создаётся;
  • с машиной — принято, в записи car и car_t («Модель · номер»);
  • правка той же записи меняет машину; правка без поля car (приложение,
    открытое до обновления, или пересъёмка чека) машину не трогает;
  • старое приложение поля не знает — его заправка уходит без машины, как раньше;
  • «не было» машину не спрашивает; у мойки, парковки и прочего поля нет;
  • подпись в записи не меняется, когда машину переименовали или убрали;
  • старшему подпись уходит в уведомлении и в ленте месяца (car_t);
  • приложение водителя: выбор машины читается в порядке «выбрали у этой
    записи → черновик → записанная», убранная из списка машина выбором не
    считается; sendExpense без машины запрос не шлёт.
"""
import asyncio, base64, inspect, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("MONGO_URI", ""); os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging
logging.disable(logging.CRITICAL)
from aiohttp.test_utils import make_mocked_request
from mongomock_motor import AsyncMongoMockClient
import db, driver_routes as dr, expense_routes as er, owner_routes

FAIL = []
def eq(name, got, want):
    ok = got == want
    print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)

D = "2026-12-08"
dr._biz_day = lambda *a, **k: D
PHOTO = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8" + b"\x00" * 3000).decode()
ME = {"name": "Тест-водитель", "district": "b1", "district_code": "B1"}
OLD = {"name": "Тест-старый", "district": "b2", "district_code": "B2"}
SAID = []


async def _say(kind, text, *a, **k):
    SAID.append((kind, text))
owner_routes.notify_owners = _say


def raw(h):
    while True:
        cl = inspect.getclosurevars(h).nonlocals
        nxt = cl.get("handler") or cl.get("fn") or cl.get("func")
        if not nxt:
            return h
        h = nxt


async def post(body, me=ME):
    req = make_mocked_request("POST", "/x")
    req._read_bytes = json.dumps(body).encode()
    req["driver"] = me; req["tg"] = {"id": 1}
    r = await raw(dr.handle_expense_add)(req)
    return r.status, json.loads(r.text)


async def view(me=ME):
    req = make_mocked_request("GET", "/x"); req["driver"] = me; req["tg"] = {"id": 1}
    return json.loads((await raw(dr.handle_expenses)(req)).text)


async def fuel(me=ME):
    d = await db._db.driver_days.find_one({"day": D, "driver": me["name"]}) or {}
    return [x for x in (d.get("extras") or []) if x.get("kind") == "fuel"]


def app():
    """Приложение водителя: блок выбора машины вынимаем из driver/index.html и
    исполняем узлом с заглушками — проверяется код, а не его чтение."""
    print("── приложение водителя ────────────────────────────────────────")
    src = open(os.path.join(ROOT, "driver", "index.html"), encoding="utf-8").read()
    блок = re.search(r"let XP_AUTO = \{rec: '', car: ''\}, XP_AUTO_PICK = false;.*?\n(?=// Выбранная машина одной строкой)",
                     src, re.S)
    шлёт = re.search(r"async function sendExpense\(btn, kind\)\{.*?\n\}\n", src, re.S)
    if not блок or not шлёт:
        eq("нашли в driver/index.html блок машины и отправку", (bool(блок), bool(шлёт)), (True, True))
        return
    тело = шлёт.group(0)
    eq("без машины запрос не уходит: проверка стоит до запроса",
       0 <= тело.find("if(авто === ''){ xpAutoNeed(); return; }") < тело.find("drvApi.drvFetch"), True)
    eq("машина уходит полем car", "...(авто ? {car: авто} : {})" in тело, True)
    js = """
let EXP = {cars: [{id: 'c1', model: 'Kia Pegas', color: 'белый', plate: '41127', mine: true},
                  {id: 'c2', model: 'Nissan Sunny', color: 'серый', plate: '60314', mine: false}], extras: []};
let DRAFT = {};
const xpDraftGet = (k, w) => (DRAFT[k] || {})[w] != null ? DRAFT[k][w] : null;
const esc = s => String(s), svg = () => '<svg>', ICO = {ok: ''};
%s
const out = {};
out.пусто = xpAutoOf();
DRAFT = {fuel: {car: 'c2'}};                 out.черновик = xpAutoOf();
DRAFT = {fuel: {car: 'нет такой'}};          out.чужой_черновик = xpAutoOf();
DRAFT = {}; EXP.extras = [{id: 'x1', kind: 'fuel', car: 'c1'}];
                                              out.записанная = xpAutoOf();
XP_AUTO = {rec: 'x1', car: 'c2'};            out.выбрали_у_записи = xpAutoOf();
XP_AUTO = {rec: 'другая', car: 'c2'};        out.выбор_от_другой_записи = xpAutoOf();
XP_AUTO = {rec: '', car: ''}; EXP.extras = [{id: 'x1', kind: 'fuel', car: 'убрали'}];
                                              out.машину_убрали = xpAutoOf();
EXP.cars = [];                               out.список_пуст = [xpAutos().length, xpAutoOf()];
EXP.cars = [{id: 'c1', model: 'Kia Pegas', color: 'белый', plate: '41127', mine: true},
            {id: 'c3', model: '', color: '', plate: '18846', mine: false}];
const html = xpAutoList('c1');
out.строк = (html.match(/class="xp-auto( on)?" /g) || []).length;
out.отмечена = (html.match(/class="xp-auto on" data-id="([^"]*)"/) || [])[1] || '';
out.своя = html.includes('белый · ваша');
out.без_модели = /<b>18846<\\/b>/.test(html) && !/<u>18846<\\/u>/.test(html);
console.log(JSON.stringify(out));
""" % блок.group(0)
    f = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8")
    f.write(js); f.close()
    r = subprocess.run(["node", f.name], capture_output=True, text=True)
    os.unlink(f.name)
    if r.returncode:
        eq("узел выполнил код приложения", r.stderr.strip()[:300], "")
        return
    v = json.loads(r.stdout)
    eq("ничего не выбрано — машины нет", v["пусто"], "")
    eq("выбор из черновика", v["черновик"], "c2")
    eq("черновик с машиной не из списка — не выбор", v["чужой_черновик"], "")
    eq("у записанной заправки — её машина", v["записанная"], "c1")
    eq("сменили у этой записи — новая", v["выбрали_у_записи"], "c2")
    eq("выбор, сделанный у другой записи, не подставляется", v["выбор_от_другой_записи"], "c1")
    eq("машину записи убрали из списка — выбирать заново", v["машину_убрали"], "")
    eq("список пуст — шага выбора нет", v["список_пуст"], [0, ""])
    eq("в списке все машины", v["строк"], 2)
    eq("отмечена выбранная", v["отмечена"], "c1")
    eq("своя подписана «ваша»", v["своя"], True)
    eq("без модели — номер заголовком, без дубля справа", v["без_модели"], True)


async def main():
    db._db = AsyncMongoMockClient()["ambar_fuel_car"]
    from datetime import datetime as _dt, timezone as _tz
    for who in (ME, OLD):
        await db._db.driver_days.update_one({"day": D, "driver": who["name"]},
                                            {"$set": {"shift_open_at": _dt.now(_tz.utc)}}, upsert=True)
    await db._db.cars.insert_many([
        {"_id": "car_b", "model": "Nissan  Sunny", "color": "белый", "plate": "60 314", "driver": "Тест-другой"},
        {"_id": "car_a", "model": "Kia Pegas", "color": "серый", "plate": "41127", "driver": ""},
        {"_id": "car_m", "model": "Toyota Yaris", "color": "серебристый", "plate": "25590", "driver": "Тест-водитель"},
        {"_id": "car_z", "model": "", "color": "", "plate": "18846", "driver": ""},
        {"_id": "car_c", "model": "Kia Pegas", "color": "белый", "plate": "33871", "driver": "Тест-старый"},
    ])

    print("── список машин для страницы «Бензин» ─────────────────────────")
    v = await view()
    eq("своя первой, дальше по модели и номеру, без модели — в конце",
       [c["id"] for c in v["cars"]], ["car_m", "car_c", "car_a", "car_b", "car_z"])
    eq("своя отмечена, и только она", [c["id"] for c in v["cars"] if c["mine"]], ["car_m"])
    eq("чья машина — не сказано", sorted(v["cars"][0]), ["color", "id", "mine", "model", "plate"])
    eq("лишние пробелы в модели и номере убраны",
       next((c["model"], c["plate"]) for c in v["cars"] if c["id"] == "car_b"), ("Nissan Sunny", "60 314"))
    eq("у другого водителя своя — другая",
       [c["id"] for c in (await view(OLD))["cars"] if c["mine"]], ["car_c"])

    print("── новое приложение: без машины заправку не примем ────────────")
    st, r = await post({"kind": "fuel", "amount": 90, "comment": "", "pay": "cash",
                        "car": "", "photo": PHOTO, "thumb": PHOTO})
    eq("пустое поле — 400 car_required", (st, r.get("error"), r.get("kind")), (400, "car_required", "fuel"))
    st, r = await post({"kind": "fuel", "amount": 90, "comment": "", "pay": "cash",
                        "car": "car_нет", "photo": PHOTO, "thumb": PHOTO})
    eq("неизвестная машина — тоже", (st, r.get("error")), (400, "car_required"))
    eq("записи не появилось", await fuel(), [])
    eq("старшим ничего не ушло", SAID, [])

    print("── с машиной — принято ─────────────────────────────────────────")
    st, r = await post({"kind": "fuel", "amount": 90, "comment": "", "pay": "cash",
                        "car": "car_b", "photo": PHOTO, "thumb": PHOTO})
    eq("принято", (st, r.get("error")), (200, None))
    eq("в ответе машина и подпись", (r["item"].get("car"), r["item"].get("car_t")), ("car_b", "Nissan Sunny · 60 314"))
    rec = await fuel()
    eq("в базе — то же", [(x.get("car"), x.get("car_t"), x.get("amount"), x.get("status")) for x in rec],
       [("car_b", "Nissan Sunny · 60 314", 90, "pending")])
    eq("чужую машину заправить можно: выбирают машину, а не водителя", rec[0].get("by_driver"), "Тест-водитель")
    eq("старшему ушла заявка с машиной",
       [(k, "Nissan Sunny · 60 314" in t, "90 AED" in t) for k, t in SAID], [("expenses.request", True, True)])
    v = await view()
    eq("приложение видит машину у записи",
       [(x.get("car"), x.get("car_t")) for x in v["extras"] if x["kind"] == "fuel"],
       [("car_b", "Nissan Sunny · 60 314")])
    первая = rec[0]["id"]

    print("── правка той же записи ───────────────────────────────────────")
    st, r = await post({"kind": "fuel", "amount": 95, "comment": "", "pay": "card", "car": "car_a"})
    eq("сменили машину — принято", (st, r.get("error")), (200, None))
    rec = await fuel()
    eq("запись та же, машина новая",
       [(x["id"] == первая, x.get("car"), x.get("car_t"), x.get("amount")) for x in rec],
       [(True, "car_a", "Kia Pegas · 41127", 95)])
    eq("в уведомлении о правке — новая машина", "Kia Pegas · 41127" in SAID[-1][1], True)
    st, r = await post({"kind": "fuel", "amount": 95, "comment": "", "pay": "card", "car": ""})
    eq("правка с пустой машиной — 400", (st, r.get("error")), (400, "car_required"))
    st, r = await post({"kind": "fuel", "amount": 97, "comment": "", "photo": PHOTO, "thumb": PHOTO})
    eq("правка без поля car (пересъёмка чека) — принята", (st, r.get("error")), (200, None))
    rec = await fuel()
    eq("и машину не трогает", [(x.get("car"), x.get("car_t"), x.get("amount")) for x in rec],
       [("car_a", "Kia Pegas · 41127", 97)])
    eq("в ответе машина осталась", (r["item"].get("car"), r["item"].get("car_t")), ("car_a", "Kia Pegas · 41127"))

    print("── подпись в записи — на день заправки ────────────────────────")
    await db._db.cars.update_one({"_id": "car_a"}, {"$set": {"model": "Kia Rio", "plate": "99999"}})
    eq("машину переименовали — запись говорит прежнее", (await fuel())[0].get("car_t"), "Kia Pegas · 41127")
    await db._db.cars.delete_one({"_id": "car_a"})
    eq("машину убрали — запись говорит прежнее", (await fuel())[0].get("car_t"), "Kia Pegas · 41127")
    st, r = await post({"kind": "fuel", "amount": 97, "comment": "", "pay": "card", "car": "car_a"})
    eq("а выбрать убранную уже нельзя", (st, r.get("error")), (400, "car_required"))

    print("── приложение, открытое до обновления ─────────────────────────")
    st, r = await post({"kind": "fuel", "amount": 70, "comment": "", "pay": "cash",
                        "photo": PHOTO, "thumb": PHOTO}, OLD)
    eq("поля car нет — принято, как раньше", (st, r.get("error")), (200, None))
    eq("запись без машины", [("car" in x, "car_t" in x, x.get("amount")) for x in await fuel(OLD)],
       [(False, False, 70)])
    eq("в уведомлении лишней строки нет", SAID[-1][1].count("\n"), 2)

    print("── где машину не спрашивают ───────────────────────────────────")
    await db._db.driver_days.update_one({"day": D, "driver": "Тест-третий"},
                                        {"$set": {"shift_open_at": _dt.now(_tz.utc)}}, upsert=True)
    третий = {"name": "Тест-третий", "district": "b3", "district_code": "B3"}
    st, r = await post({"kind": "fuel", "none": True}, третий)
    eq("«не было» — без машины", (st, r.get("none")), (200, True))
    st, r = await post({"kind": "parking", "amount": 20, "comment": "стоянка", "pay": "cash",
                        "car": "", "photo": PHOTO, "thumb": PHOTO}, третий)
    eq("у парковки поле car ничего не значит", (st, r.get("error"), "car" in r.get("item", {})), (200, None, False))

    print("── что видит старший ──────────────────────────────────────────")
    x = (await fuel())[0]
    eq("лента месяца несёт подпись машины", er._month_item(x, D, "Тест-водитель", "b1").get("car_t"), "Kia Pegas · 41127")
    eq("у записи без машины — пусто", er._month_item((await fuel(OLD))[0], D, "Тест-старый", "b2").get("car_t"), "")
    eq("подпись машины", (dr.car_label({"model": " Kia  Pegas ", "plate": "41127"}), dr.car_label({"plate": "18846"}),
                          dr.car_label({"model": "Kia Pegas"}), dr.car_label({})),
       ("Kia Pegas · 41127", "18846", "Kia Pegas", ""))
    src = open(os.path.join(ROOT, "owner", "index.html"), encoding="utf-8").read()
    eq("в STAR машина стоит в заявке, в принятых и в ленте «Расходы»",
       (src.count("const кто = [e.car_t || '',"), src.count("const что = [e.car_t || '',"),
        src.count("const sub = [escS(e.driver), e.car_t ? escS(e.car_t) : '',")), (1, 1, 1))

    app()
    print()
    print("ИТОГ:", "все проверки прошли" if not FAIL else f"ПРОВАЛОВ {len(FAIL)}: {FAIL}")
    sys.exit(1 if FAIL else 0)


asyncio.run(main())
