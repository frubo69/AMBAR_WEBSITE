"""«РП−» → «Аренда машин»: машины за рентами (владелец, 9 дек 2026: «в рп- надо
учитывать какие тачки в каких рент карах мы арендуем, там где оплата рент кар /
нужно закреплять какие то машины из тех что у нас в компании за этими рент
карами»).

Смысл: рент записывается у машины (поле rent — название статьи «Аренды машин»),
у машины один рент. На странице оплаты рентов у каждого — его машины, кнопка
ведёт на список всех машин с галочками.

  • сервер: закрепить, перенести на другой рент, снять; рент — только статья
    группы car открытого месяца, машина — только из списка и с подписью; деньги
    месяца это не трогает; книга несёт у машины rent;
  • рент переименовали в нынешнем месяце — машины переезжают на новое название;
    переименовали в прошлом месяце — машины остаются;
  • перенос бюджета в новый месяц держит дни платежа (span): до 9 дек они
    терялись, и окно «с 15 по 20» становилось одним 15-м;
  • STAR: под рентом — «Машины» и сколько, ниже каждая «Модель · номер»,
    кнопка «Выбрать» / «Изменить»; у зданий и рекламы строки нет; страница
    машин — галочки, у машины чужого рента — его название, перенос
    переспрашивает; стрелка — обратно на оплату рентов, туда, откуда пришли.

    python3 tools/test_rp_rent_cars.py
"""
import asyncio, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("MONGO_URI", ""); os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging
logging.disable(logging.CRITICAL)
import fuzz_finance as FF                                          # noqa: E402

FAIL = []


def eq(name, got, want):
    ok = got == want
    print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)


async def сервер():
    print("── сервер ─────────────────────────────────────────────────────")
    db, fr = await FF._сервер_готовь()
    import owner_auth, config_staff as staff
    owner_auth.install_alerter(None)
    staff.roster_rows = lambda: [{"name": "Тест-водитель"}]
    staff.AWAY = {}
    МЕС, зови = FF.МЕС, FF._зови
    ПРОШ = fr._prev_month(МЕС)

    print("── перенос бюджета держит дни платежа ──")
    eq("_rows_from_prev: у статьи с датой span тот же, у статьи без даты и у «пула» — 0",
       [r["span"] for r in fr._rows_from_prev([
           {"name": "Р1", "group": "car", "plan": 100, "next": "2026-08-15", "span": 5},
           {"name": "Р2", "group": "car", "plan": 100, "next": "", "span": 4},
           {"name": "Бензин", "kind": "pool", "plan": 100, "next": "2026-08-01", "span": 3},
           {"name": "Р3", "group": "car", "plan": 100, "next": "2026-08-15", "span": 99},
           {"name": "Р4", "group": "car", "plan": 100, "next": "2026-08-15", "span": "x"}])],
       [5, 0, 0, fr.MAX_SPAN, 0])
    for i, (lid, name, group, kind, nxt, span) in enumerate((
            ("PA", "Тест-Рент А", "car", "", "2026-08-15", 5), ("PB", "Тест-Рент Б", "car", "", "", 0),
            ("PF", "Бензин", "", "pool", "", 0), ("PO", "Аренда офис", "rent", "office", "2026-08-01", 0))):
        await db.fin_budget_set({"_id": lid, "month": ПРОШ, "name": name, "group": group, "kind": kind, "plan": 1000 * (i + 1),
                                 "due": 0, "note": "", "cur": "AED", "period": 1, "next": nxt, "span": span, "ord": i, "by": "Т"})
    eq("бюджет переехал в новый месяц", await fr._budget_carry(МЕС), 4)
    lines = {ln["name"]: ln for ln in await db.fin_budget_get(МЕС)}
    eq("у рента окно платежа то же — 5 дней", (lines["Тест-Рент А"].get("next"), lines["Тест-Рент А"].get("span")), ("2026-08-15", 5))
    book = await fr.build(МЕС)
    bl = {l["name"]: l for l in book["budget"]["lines"]}
    # сегодня 24 сен: сентябрьское окно прошло — следующее «с 15 по 20» октября, пять дней, как было
    eq("и в книге окно в пять дней: «с 15 по 20»", (bl["Тест-Рент А"]["next_due"], bl["Тест-Рент А"]["next_to"]), ("2026-10-15", "2026-10-20"))
    ЛА, ЛБ = lines["Тест-Рент А"]["_id"], lines["Тест-Рент Б"]["_id"]

    print("── закрепление ──")
    for cid, model, color, plate, drv in (("c1", "Toyota Yaris", "белый", "A 10101", "Тест-водитель"),
                                          ("c2", "Nissan Sunny", "серый", "C 30303", ""),
                                          ("c3", "", "", "", ""),
                                          ("c4", "Kia Rio", "", "K 40404", "")):
        await db._db.cars.insert_one({"_id": cid, "model": model, "color": color, "plate": plate, "driver": drv})
    рент = lambda: {c["id"]: c["rent"] for c in book["cars"]}
    book = await fr.build(МЕС)
    eq("книга несёт у машины rent — пока ни за кем", рент(), {"c2": "", "c4": "", "c1": ""})
    деньги = lambda b: (b["budget"]["car"], b["budget"]["total"], b["budget"]["fact"])
    до = деньги(book)

    тело = {"month": МЕС, "car": "c1", "rent": "Тест-Рент А", "as": "Т"}
    код, отв = await зови(fr.handle_car_rent, "POST", тело)
    eq("закрепить машину за рентом — 200", код, 200)
    doc = await db._db.cars.find_one({"_id": "c1"})
    eq("у машины рент и кто закрепил", (doc.get("rent"), doc.get("rent_by")), ("Тест-Рент А", "Т"))
    book = отв["book"]
    eq("ответ несёт книгу с машиной за рентом", рент()["c1"], "Тест-Рент А")
    eq("деньги месяца не тронуты", деньги(book), до)

    for имя, тело2, ждём in (
            ("рента нет в бюджете месяца — 400 no_rent", {**тело, "rent": "Нет такого"}, (400, "no_rent")),
            ("статья не из «Аренды машин» («Бензин») — 400 no_rent", {**тело, "rent": "Бензин"}, (400, "no_rent")),
            ("и не здание («Аренда офис») — 400 no_rent", {**тело, "rent": "Аренда офис"}, (400, "no_rent")),
            ("машины нет — 404 no_car", {**тело, "car": "нет такой"}, (404, "no_car")),
            ("машина без модели и номера — 404 no_car", {**тело, "car": "c3"}, (404, "no_car")),
            ("без машины — 404 no_car", {**тело, "car": ""}, (404, "no_car")),
            ("кривой месяц — 400", {**тело, "month": "2026-13"}, (400, "bad_request"))):
        код, отв = await зови(fr.handle_car_rent, "POST", тело2)
        eq(имя, (код, отв.get("error")), ждём)
    eq("отказы рент не сдвинули", (await db._db.cars.find_one({"_id": "c1"})).get("rent"), "Тест-Рент А")

    код, отв = await зови(fr.handle_car_rent, "POST", {**тело, "rent": "Тест-Рент Б"})
    book = отв["book"]
    eq("перенос на другой рент: у машины рент один", (код, рент()["c1"]), (200, "Тест-Рент Б"))
    код, отв = await зови(fr.handle_car_rent, "POST", {**тело, "rent": ""})
    book = отв["book"]
    eq("снять с рента: рент пустой", (код, рент()["c1"]), (200, ""))

    await db.fin_budget_set({"_id": "PS", "month": ПРОШ, "name": "Старый Рент", "group": "car", "kind": "", "plan": 1, "due": 0,
                             "note": "", "cur": "AED", "period": 1, "next": "", "span": 0, "ord": 9, "by": "Т"})
    код, _ = await зови(fr.handle_car_rent, "POST", {**тело, "rent": "Старый Рент"})
    eq("рент прошлого месяца на странице этого месяца — 400", код, 400)
    код, _ = await зови(fr.handle_car_rent, "POST", {**тело, "month": ПРОШ, "rent": "Старый Рент"})
    eq("со страницы прошлого месяца — его рент принят", код, 200)

    print("── рент переименовали ──")
    for c in ("c1", "c2"):
        await зови(fr.handle_car_rent, "POST", {**тело, "car": c})
    код, отв = await зови(fr.handle_budget_set, "POST", {"month": МЕС, "id": ЛА, "name": "Тест-Рент Альфа", "plan": 2000, "as": "Т"})
    book = отв["book"]
    eq("в нынешнем месяце — машины переехали на новое название",
       (код, рент()["c1"], рент()["c2"]), (200, "Тест-Рент Альфа", "Тест-Рент Альфа"))
    код, отв = await зови(fr.handle_budget_set, "POST", {"month": МЕС, "id": ЛБ, "name": "Тест-Рент Б", "plan": 900, "as": "Т"})
    book = отв["book"]
    eq("правка суммы без нового названия машин не трогает", рент()["c1"], "Тест-Рент Альфа")
    await db.fin_budget_set({"_id": "PZ", "month": ПРОШ, "name": "Тест-Рент Альфа", "group": "car", "kind": "", "plan": 1, "due": 0,
                             "note": "", "cur": "AED", "period": 1, "next": "", "span": 0, "ord": 10, "by": "Т"})
    код, _ = await зови(fr.handle_budget_set, "POST", {"month": ПРОШ, "id": "PZ", "name": "Тест-Рент Омега", "plan": 1, "as": "Т"})
    eq("переименовали в прошлом месяце — машины остались",
       (код, (await db._db.cars.find_one({"_id": "c1"})).get("rent")), (200, "Тест-Рент Альфа"))
    код, _ = await зови(fr.handle_budget_set, "POST", {"month": МЕС, "id": lines["Бензин"]["_id"], "name": "Бензин и масло", "plan": 1, "as": "Т"})
    eq("переименовали не рент — машины на месте", (await db._db.cars.find_one({"_id": "c2"})).get("rent"), "Тест-Рент Альфа")

    было = db.cars_all

    async def _беда():
        raise RuntimeError("нет связи")
    db.cars_all = _беда
    try:
        book = await fr.build(МЕС)
        eq("машины не прочитались — книга собралась, список пуст", (book["cars"], len(book["days"]) > 0), ([], True))
    finally:
        db.cars_all = было


def _fn(src, head):
    """Функция целиком: от заголовка до первой «}» в начале строки."""
    m = re.search(re.escape(head) + r".*?\n\}\n", src, re.S)
    return m.group(0) if m else None


def _line(src, head):
    """Функция в одну строку."""
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


def приложение():
    print("── STAR ───────────────────────────────────────────────────────")
    src = open(os.path.join(ROOT, "owner", "index.html"), encoding="utf-8").read()
    блок = re.search(r"function fbRentNames\(b\)\{.*?\n(?=// ── чек к оплате рента)", src, re.S)
    части = {"машины рента": блок.group(0) if блок else None,
             "строка оплаты": _fn(src, "function fbPayRow(b, l){"),
             # с 13 дек 2026 сумма строки — кнопка с карандашом, число могли вписать (tools/test_pay_sum_edit.py)
             "валюта статьи": _line(src, "function fbPayCur(l){"),
             "разовая сумма": _line(src, "function fbPayOnce(l){"),
             "сумма статьи": _line(src, "function fbPayOwn(l){"),
             "курс месяца": _line(src, "function fbPayRate(b){"),
             "сумма оплаты": _fn(src, "function fbPayAmt(b, l){"),
             "перерисовка": _fn(src, "function fbWhoPaint(){")}
    нет = [k for k, v in части.items() if not v]
    eq("нашли в owner/index.html все куски", нет, [])
    if нет:
        return
    eq("строка машин стоит в строке оплаты — между чеком и депозитом",
       "fbRentRcp(l, снимок) : ''}${fbRentCarsLine(b, l)}${fbBldDepRow(b, l)}" in части["строка оплаты"], True)
    js = r"""
const LOG = [];
const els = {};
const document = {getElementById: id => els[id] || null};
const escS = s => String(s == null ? '' : s).replace(/</g, '&lt;'), fbFmt = v => String(v), luc = n => '<i ' + n + '>';
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}};
const _setText = (id, t) => { els[id] = els[id] || {}; els[id].textContent = t; };
const fbActSet = () => {};
const rpoMount = (page, key, html, dock) => { LOG.push(['mount', page, key]); MOUNT = {page, key, html, dock}; };
const rpoPaint = (html) => { LOG.push(['paint']); PAINT = html; };
const fbRentPay = g => { LOG.push(['rentpay', g, FB.sec]); };
const fbWhoHtml = () => 'WHO', fbWhoDock = () => '', fbFuelCarsHtml = () => 'FUEL';
const rpoMoney = (v, c) => '<M ' + v + '>', fbPaidOf = () => null, fbPaySum = l => l.plan || 0, fbRpDue = () => null;
const fbPayRcpNeed = l => l.group === 'car', fbRentRcp = () => '<RCP>', fbBldDepRow = () => '<DEP>';
let MOUNT = null, PAINT = null, ACC_BACK = null;
const RPO = {busy: false};
const BOOK = {month: '2026-12', budget: {lines: [
    {id: 'LA', name: 'Тест-Рент А', group: 'car', plan: 9000}, {id: 'LB', name: 'Тест-Рент Б', group: 'car', plan: 7000},
    {id: 'LO', name: 'Аренда офис', group: 'rent', office: true, plan: 12000}, {id: 'LF', name: 'Бензин', plan: 6000}]},
  cars: [{id: 'c1', t: 'Kia Rio · K 40404', color: '', driver: '', rent: 'Тест-Рент А'},
         {id: 'c2', t: 'Nissan Sunny · C 30303', color: 'серый', driver: 'Тест-водитель', rent: 'Тест-Рент Б'},
         {id: 'c3', t: 'Toyota Yaris · A 10101', color: 'белый', driver: '', rent: 'Тест-Рент А'},
         {id: 'c4', t: 'H 80808', color: '', driver: '', rent: 'Рент, которого нет'},
         {id: 'c5', t: 'Mazda 6 · M 50505', color: 'чёрный', driver: '', rent: ''}],
  days: []};
let B = BOOK;
const fbBook = () => B;
const FB = {month: '2026-12', sec: 'auto', rentGrp: 'car', who: null};
let ASK = true;
const ASKED = [];
const askDialog = async (t, sub, ok, no) => { ASKED.push([t, sub, ok, no]); return ASK; };
const SENT = [];
let FAILNEXT = false;
const ownerApi = {ownerFetch: async (u, o) => { SENT.push([u, o.body]); if(FAILNEXT){ FAILNEXT = false; throw new Error('x'); } return {book: B}; }};
const _meName = () => 'Тест', fbApply = () => { LOG.push(['apply']); }, fbPaint = () => {}, fbPagePaint = () => { LOG.push(['pagepaint']); };
const _toast = t => { LOG.push(['toast', t]); };
%s
const out = {};
// строка оплаты
const line = (id) => { const h = fbPayRow(B, B.budget.lines.find(l => l.id === id)); const m = h.match(/<div class="rp-deposit-line rp-rent-cars">.*?<\/button><\/div>/s); return m ? m[0] : null; };
const parse = h => h && {n: (h.match(/<span>Машины<strong>([^<]*)<\/strong><\/span>/) || [])[1], cars: [...h.matchAll(/<b>([^<]*)<\/b>/g)].map(m => m[1]),
  btn: (h.match(/onclick="([^"]*)">([^<]*)<\/button>/) || []).slice(1, 3), id: (h.match(/data-l="([^"]*)"/) || [])[1]};
out.rowA = parse(line('LA')); out.rowB = parse(line('LB')); out.rowO = line('LO');
B = {...BOOK, cars: BOOK.cars.map(c => ({...c, rent: ''}))};
out.rowNone = parse(line('LA'));
B = {...BOOK, cars: undefined};
out.rowNoList = parse(line('LA'));
B = BOOK;
out.order = (() => { const h = fbPayRow(BOOK, BOOK.budget.lines[0]); return [h.indexOf('<RCP>'), h.indexOf('rp-rent-cars'), h.indexOf('<DEP>')]; })();
// страница машин
fbRentCars('LA');
out.page = {mount: [MOUNT.page, MOUNT.key, MOUNT.dock], who: FB.who, title: els.accTitle.textContent, sub: els.accSub.textContent, rentGrp: FB.rentGrp, sec: FB.sec};
const rows = h => [...h.matchAll(/<button type="button" class="rp-who-row" data-c="([^"]*)" aria-pressed="(true|false)" onclick="([^"]*)"><span class="rp-who-name">([^<]*)(?:<small>([^<]*)<\/small>)?<\/span><span class="rp-rent-box" aria-hidden="true"><i check><\/span><\/button>/g)].map(m => [m[1], m[2], m[4], m[5] || '']);
out.rows = rows(MOUNT.html);
out.onclick = (MOUNT.html.match(/onclick="([^"]*)"/) || [])[1];
out.head = (MOUNT.html.match(/<h3>([^<]*)<\/h3><span>([^<]*)<\/span>/) || []).slice(1, 3);
out.empty = fbRentCarsHtml({...BOOK, cars: []}, 'LA');
LOG.length = 0; ACC_BACK(); out.back = LOG.slice();
fbRentCars('LO'); out.notRent = FB.who;
FB.rentGrp = null; FB.sec = null; fbRentCars('LB'); LOG.length = 0; ACC_BACK(); out.backTop = LOG.slice();
// перерисовка открытой страницы
fbRentCars('LA'); LOG.length = 0; _setText('accSub', 'Месяц'); fbWhoPaint(); out.repaint = [LOG.slice(), PAINT === fbRentCarsHtml(BOOK, 'LA'), els.accSub.textContent];
// нажатия
const btn = (c, pressed) => { const b = {dataset: {c}, attrs: {'aria-pressed': pressed}, setAttribute(k, v){ this.attrs[k] = v; }}; return b; };
(async () => {
  let b5 = btn('c5', 'false'); await fbRentCarPick('LA', b5);
  out.free = {sent: SENT.slice(), asked: ASKED.length, pressed: b5.attrs['aria-pressed']}; SENT.length = 0;
  let b1 = btn('c1', 'true'); await fbRentCarPick('LA', b1);
  out.off = {sent: SENT.slice(), asked: ASKED.length, pressed: b1.attrs['aria-pressed']}; SENT.length = 0;
  let b4 = btn('c4', 'false'); await fbRentCarPick('LA', b4);
  out.stale = {sent: SENT.slice(), asked: ASKED.length}; SENT.length = 0;
  ASK = false; let b2 = btn('c2', 'false'); await fbRentCarPick('LA', b2);
  out.moveNo = {sent: SENT.slice(), asked: ASKED.slice(), pressed: b2.attrs['aria-pressed']}; SENT.length = 0; ASKED.length = 0;
  ASK = true; b2 = btn('c2', 'false'); await fbRentCarPick('LA', b2);
  out.moveYes = {sent: SENT.slice(), asked: ASKED.length, pressed: b2.attrs['aria-pressed']}; SENT.length = 0;
  FAILNEXT = true; LOG.length = 0; await fbRentCarPick('LA', btn('c5', 'false'));
  out.fail = LOG.filter(x => x[0] === 'toast' || x[0] === 'pagepaint' || x[0] === 'apply'); SENT.length = 0;
  // пока пишется — второе нажатие не уходит
  let release; const slow = new Promise(r => { release = r; });
  ownerApi.ownerFetch = async (u, o) => { SENT.push([u, o.body]); await slow; return {book: B}; };
  const p1 = fbRentCarPick('LA', btn('c5', 'false')); await fbRentCarPick('LA', btn('c3', 'true'));
  out.busy = SENT.length; release(); await p1;
  console.log(JSON.stringify(out));
})();
""" % "\n".join(части[k] for k in ("строка оплаты", "валюта статьи", "разовая сумма", "сумма статьи", "курс месяца", "сумма оплаты", "машины рента", "перерисовка"))
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(js)
    try:
        r = subprocess.run(["node", f.name], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(f.name)
    if r.returncode != 0:
        eq("узел исполнил код страницы", r.stderr.strip()[-600:], "")
        return
    o = json.loads(r.stdout.strip().splitlines()[-1])
    eq("под рентом — «Машины», сколько, каждая «Модель · номер» по списку, кнопка «Изменить»",
       o["rowA"], {"n": "2", "cars": ["Kia Rio · K 40404", "Toyota Yaris · A 10101"], "btn": ["fbRentCars(this.dataset.l)", "Изменить"], "id": "LA"})
    eq("у другого рента — свои машины", (o["rowB"]["n"], o["rowB"]["cars"]), ("1", ["Nissan Sunny · C 30303"]))
    eq("у здания строки машин нет", o["rowO"], None)
    eq("машин нет — «нет» и «Выбрать»", (o["rowNone"]["n"], o["rowNone"]["cars"], o["rowNone"]["btn"][1]), ("нет", [], "Выбрать"))
    eq("книга без списка машин — тоже «нет», строка не падает", (o["rowNoList"]["n"], o["rowNoList"]["btn"][1]), ("нет", "Выбрать"))
    eq("порядок под платежом: чек, машины, депозит", o["order"][0] < o["order"][1] < o["order"][2], True)
    eq("страница машин: своя страница оболочки без дока, заголовок — рент, под ним «Машины»",
       (o["page"]["mount"], o["page"]["who"], o["page"]["title"], o["page"]["sub"]),
       (["people", "rent:LA", ""], {"id": "LA", "rent": True}, "Тест-Рент А", "Машины"))
    eq("галочки: свои — нажаты; у чужого рента — его название; рент, которого в месяце нет, не показан",
       o["rows"], [["c1", "true", "Kia Rio · K 40404", ""],
                   ["c2", "false", "Nissan Sunny · C 30303", "серый · Тест-водитель · Тест-Рент Б"],
                   ["c3", "true", "Toyota Yaris · A 10101", "белый"],
                   ["c4", "false", "H 80808", ""],
                   ["c5", "false", "Mazda 6 · M 50505", "чёрный"]])
    eq("нажатие — fbRentCarPick со строкой", o["onclick"], "fbRentCarPick('LA', this)")
    eq("шапка списка: «Машины» и сколько их", o["head"], ["Машины", "5"])
    eq("пустой список — «Машин нет»", "Машин нет" in o["empty"], True)
    eq("стрелка — на оплату рентов, и группа, откуда пришли, на месте", o["back"], [["rentpay", "car", "auto"]])
    eq("не рент (здание) — страница машин не открывается", o["notRent"], {"id": "LA", "rent": True})
    eq("пришли прямо из «РП−» — стрелка на оплату рентов без группы", o["backTop"], [["rentpay", "car", None]])
    eq("открытая страница перерисовывается своим списком, под заголовком снова «Машины», не месяц", o["repaint"], [[["paint"]], True, "Машины"])
    eq("свободную машину — за рент: без вопроса, галочка сразу",
       o["free"], {"sent": [["/api/owner/finance/book/car/rent", {"month": "2026-12", "car": "c5", "rent": "Тест-Рент А", "as": "Тест"}]], "asked": 0, "pressed": "true"})
    eq("свою — снять: рент пустой", (o["off"]["sent"][0][1]["rent"], o["off"]["asked"], o["off"]["pressed"]), ("", 0, "false"))
    eq("машина рента, которого в месяце нет, — как свободная, без вопроса", (o["stale"]["sent"][0][1]["rent"], o["stale"]["asked"]), ("Тест-Рент А", 0))
    eq("машина другого рента — сначала вопрос; «Вернуться назад» — ничего не ушло",
       (o["moveNo"]["sent"], o["moveNo"]["asked"], o["moveNo"]["pressed"]),
       ([], [["Перенести машину?", "Nissan Sunny · C 30303 сейчас за Тест-Рент Б", "Перенести", "Вернуться назад"]], "false"))
    eq("«Перенести» — уходит на этот рент", (o["moveYes"]["sent"][0][1]["rent"], o["moveYes"]["pressed"]), ("Тест-Рент А", "true"))
    eq("не записалось — «Не удалось записать» и страница перерисована как была", o["fail"], [["toast", "Не удалось записать"], ["pagepaint"]])
    eq("пока пишется — второе нажатие не уходит", o["busy"], 1)


asyncio.run(сервер())
приложение()
print("\n" + ("ВСЁ СОШЛОСЬ" if not FAIL else f"НЕ СОШЛОСЬ: {len(FAIL)} — " + "; ".join(FAIL)))
sys.exit(1 if FAIL else 0)
