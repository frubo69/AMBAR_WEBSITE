"""«РП−» → «Бензин»: сначала машина (владелец, 8 дек 2026: «сделай так чтобы при
заправке сначала нужно было выбрать автомобиль который заправляешь», и следом:
«я говорил про рп- в star»).

Смысл: в STAR плитка «Бензин» на странице «РП−» открывает не форму расхода, а
машины общего списка; форма открывается только с выбранной машиной, и расход
пишется на неё. В записи остаются id машины и её подпись на день записи.

  • книга месяца несёт cars — машины для выбора: по модели и номеру, без модели
    в конце; у кого машина — только если человек в составе и не уехал; «лёгкая»
    книга списка не несёт; не прочитали машины — пусто, книга не падает;
  • страница шлёт поле car: пустое или неизвестное — 400 car_required, запись не
    создаётся; с машиной из списка — принято, в записи car и car_t («Модель ·
    номер»), они же в строке расхода книги;
  • страница, открытая до обновления, поля не знает — её расход уходит без
    машины, как раньше; у других статей поле не читается;
  • подпись в записи не меняется, когда машину переименовали или убрали;
  • STAR: плитка «Бензин» ведёт на страницу машин, когда они есть, и сразу на
    форму, когда списка нет; форму без машины открыть нельзя никаким путём;
    стрелка с формы — на машины; в строке «Истории» машина видна; в запрос
    машина уходит только со страницы своей статьи.

    python3 tools/test_rp_fuel_car.py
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
    # с 27 дек 2026 расход, которого в РП нет, не принимается: в РП здесь есть деньги (сам отказ — tools/test_no_minus.py)
    await db.fin_month_set(FF.МЕС, {"rp_open": 100000})
    import owner_auth, config_staff as staff
    owner_auth.install_alerter(None)
    staff.roster_rows = lambda: [{"name": "Тест-водитель"}, {"name": "Тест-уехавший"}]
    staff.AWAY = {"Тест-уехавший": "2026-09-01"}
    СЕГ, МЕС, зови = FF.СЕГОДНЯ, FF.МЕС, FF._зови
    for lid, name in (("LF", "Бензин"), ("LO", "Что-то ещё"), ("LT", "Билеты")):
        await db.fin_budget_set({"_id": lid, "month": МЕС, "name": name, "group": "", "plan": 6000, "due": "", "note": "",
                                 "kind": "pool", "ord": 1, "by": 1})
    for cid, model, color, plate, drv in (("c1", "Toyota  Yaris", "белый", "A 10101", "Тест-водитель"),
                                          ("c2", "toyota yaris", " серый ", "a-09 999", ""),
                                          ("c3", "Nissan Sunny", "", "C 30303", "Тест-уехавший"),
                                          ("c4", "", "красный", "H 80808", "Не из состава"),
                                          ("c5", "", "", "", "")):
        await db._db.cars.insert_one({"_id": cid, "model": model, "color": color, "plate": plate, "driver": drv})

    eq("подпись машины — «Модель · номер», лишние пробелы сняты", fr.car_label({"model": " Toyota  Yaris ", "plate": " A 10101 "}),
       "Toyota Yaris · A 10101")
    eq("без модели — один номер; без всего — пусто; не длиннее 60", (fr.car_label({"plate": "H 80808"}), fr.car_label({}), len(fr.car_label({"model": "М" * 90, "plate": "1"}))),
       ("H 80808", "", 60))
    eq("статья «Бензин» узнаётся по названию без регистра и пробелов",
       [fr._is_fuel(x) for x in ({"name": "Бензин"}, {"name": "  бензин "}, {"name": "Бензин и масло"}, {"name": "Билеты"}, None)],
       [True, True, False, False, False])

    book = await fr.build(МЕС)
    eq("книга несёт машины: по модели и номеру, без модели — в конце, без подписи — нет",
       [c["t"] for c in book["cars"]], ["Nissan Sunny · C 30303", "toyota yaris · a-09 999", "Toyota Yaris · A 10101", "H 80808"])
    eq("id, цвет и у кого машина: уехавший и не из состава — машина свободна",
       [(c["id"], c["color"], c["driver"]) for c in book["cars"]],
       [("c3", "", ""), ("c2", "серый", ""), ("c1", "белый", "Тест-водитель"), ("c4", "красный", "")])
    eq("«лёгкая» книга машин не несёт", "cars" in await fr.build(МЕС, light=True), False)

    тело = {"day": СЕГ, "book": "rp", "amount": 120, "line": "LF", "comment": "", "photo": FF.КАДР, "as": "Т"}
    записи = lambda: db.fin_entries_get(МЕС + "-01", МЕС + "-30")
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "car": ""})
    eq("поле car пустое — 400 car_required", (код, отв.get("error")), (400, "car_required"))
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "car": "нет такой"})
    eq("машины нет в списке — 400 car_required", (код, отв.get("error")), (400, "car_required"))
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "car": "c5"})
    eq("машина без модели и номера — выбрать нечего, 400", (код, отв.get("error")), (400, "car_required"))
    eq("отказы ничего не записали", len(await записи()), 0)

    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "car": "c1"})
    eq("с машиной из списка — принято", код, 200)
    doc = await db.fin_entry_get(отв["id"])
    eq("в записи id машины и её подпись", (doc.get("car"), doc.get("car_t")), ("c1", "Toyota Yaris · A 10101"))
    день = next(d for d in отв["book"]["days"] if d["day"] == СЕГ)
    eq("в строке расхода книги — машина", [(e["amount"], e["car"], e["car_t"], e["line_name"]) for e in день["expenses"]],
       [(120, "c1", "Toyota Yaris · A 10101", "Бензин")])
    eq("ответ записи несёт и список машин", len(отв["book"]["cars"]), 4)

    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "amount": 50})
    eq("страница до обновления (поля car нет) — принято без машины", (код, (await db.fin_entry_get(отв["id"])).get("car")), (200, None))
    день = next(d for d in отв["book"]["days"] if d["day"] == СЕГ)
    eq("у записи без машины в книге пустые car и car_t", sorted((e["amount"], e["car"], e["car_t"]) for e in день["expenses"]),
       [(50, "", ""), (120, "c1", "Toyota Yaris · A 10101")])

    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "line": "LO", "comment": "мойка", "car": "c1"})
    eq("у другой статьи поле не читается: принято, машины в записи нет", (код, (await db.fin_entry_get(отв["id"])).get("car")), (200, None))
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "line": "LO", "comment": "мойка", "car": "нет такой"})
    eq("и неизвестная машина у другой статьи записи не мешает", код, 200)
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "line": "LT", "who": "Тест-водитель", "car": ""})
    eq("билет с пустым car — принят, как раньше", код, 200)

    await db.car_update("c1", "Kia Pegas", "белый", "A 10101")
    book = await fr.build(МЕС)
    eq("машину переименовали — в списке новое имя",
       next(c["t"] for c in book["cars"] if c["id"] == "c1"), "Kia Pegas · A 10101")
    eq("а у записанной заправки подпись прежняя", (await db.fin_entry_get(doc["_id"])).get("car_t"), "Toyota Yaris · A 10101")
    await db.car_delete("c1")
    book = await fr.build(МЕС)
    eq("машину убрали — в списке её нет, запись по-прежнему называет её",
       ([c["id"] for c in book["cars"]], next(e["car_t"] for d in book["days"] for e in d["expenses"] if e["car"] == "c1")),
       (["c3", "c2", "c4"], "Toyota Yaris · A 10101"))
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "car": "c1"})
    eq("на убранную машину новую заправку не записать", (код, отв.get("error")), (400, "car_required"))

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


def приложение():
    print("── STAR ───────────────────────────────────────────────────────")
    src = open(os.path.join(ROOT, "owner", "index.html"), encoding="utf-8").read()
    блок = re.search(r"function fbIsFuel\(l\)\{.*?\n(?=// Открытая страница расхода — статья или аренда)", src, re.S)
    части = {"машины": блок.group(0) if блок else None,
             "статья": _fn(src, "function fbLinePay(id, who, car, st){"),
             "назад, когда открыли из «Районов»": "".join(re.findall(r"^function fbRootBack\(key, f\)\{.*\}\n", src, re.M)),
             "плитки": _fn(src, "function fbRpSections(b){"),
             "строка истории": _fn(src, "function fbHistRow(e){"),
             "чем платили": (_fn(src, "function fbPayWayT(e){") or "") + (_fn(src, "function fbPayBtn(e){") or "") or None,
             "история": _fn(src, "function fbHistOpen(line, from){"),
             "запись": _fn(src, "async function fbEntryAdd(book, day){"),
             "запись с вопросами сервера": _fn(src, "async function fbCrSend(path, body, method){"),
             "кому": re.search(r"const FB_WHO = \[.*?\];", src).group(0) + "\n"
                     + re.search(r"function fbNeedsWho\(l\)\{.*?\}\n", src).group(0),
             "поля": re.search(r"function fbAmt\(id\)\{.*?\}\n", src).group(0) + re.search(r"function fbTxt\(id\)\{.*?\}\n", src).group(0)}
    нет = [k for k, v in части.items() if not v]
    eq("нашли в owner/index.html все куски", нет, [])
    if нет:
        return
    js = r"""
const LOG = [];
const els = {};
const document = {getElementById: id => els[id] || null};
const escS = s => String(s == null ? '' : s), fbFmt = v => String(v), luc = n => '<i ' + n + '>';
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}}}};
const _setText = (id, t) => { els[id] = els[id] || {}; els[id].textContent = t; };
const fbActSet = () => {}, fbMonthT = m => 'Месяц ' + m, fbDayT = d => d, rpoIco = () => 'ico', fbIsOther = l => String((l || {}).name || '').toLowerCase() === 'что-то ещё';
const fbCur = b => ({people: [], roles: []}), fbDepBtnRp = () => '';
const fbLinePayHtml = (b, l) => 'FORM ' + l.id, fbLineDock = () => 'DOCK', fbHistHtml = () => 'HIST';
const rpoMount = (page, key, html, dock) => { LOG.push(['mount', page, key]); MOUNT = {page, key, html, dock}; };
const rpoPaint = () => {};
const fbRpOutDayFit = () => {}, fbRpDayBind = () => {};   // лента дней формы (9 дек 2026) — своя проверка в test_rp_day_receipt.py
// шаги кнопки дока, набранное в форме и итог записи (11 дек 2026) — своя проверка в test_fin_done_flow.py
const FD = {x: null}, fdOn = () => false, fbLineStep = () => {}, fbLineKeep = () => null;
const fbWhoPage = id => { LOG.push(['who', id]); }, fbSecPage = g => { LOG.push(['sec', g]); }, fbRpOutPage = () => { LOG.push(['rpout']); };
const accFinRP = () => {};
let MOUNT = null, ACC_BACK = null;
const RPO = {busy: false};
const BOOK = {month: '2026-12', today: '2026-12-08', last: '2026-12-31',
  budget: {lines: [{id: 'LF', name: 'Бензин'}, {id: 'LO', name: 'Что-то ещё'}, {id: 'LT', name: 'Билеты'}, {id: 'LG', name: 'Гараж и ТО', group: 'auto'}]},
  cars: [{id: 'c1', t: 'Toyota Yaris · A 10101', color: 'белый', driver: 'Тест-водитель'},
         {id: 'c2', t: 'Nissan Sunny · C 30303', color: '', driver: ''},
         {id: 'c3', t: 'H 80808', color: 'красный', driver: ''}],
  days: [{day: '2026-12-07', expenses: [{line: 'LF', car: 'c1', amount: 100}, {line: 'LF', car: '', amount: 5000}, {line: 'LO', car: 'c1', amount: 7}]},
         {day: '2026-12-08', expenses: [{line: 'LF', car: 'c1', amount: 20}, {line: 'LF', car: 'c2', amount: 55}]}]};
let B = BOOK;
const fbBook = () => B;
const FB = {month: '2026-12', sec: null};
%s
const out = {};
out.fuel = [fbIsFuel({name: 'Бензин'}), fbIsFuel({name: ' бензин '}), fbIsFuel({name: 'Билеты'}), fbIsFuel(null)];
out.needs = [fbNeedsCar(BOOK, BOOK.budget.lines[0]), fbNeedsCar({...BOOK, cars: []}, BOOK.budget.lines[0]), fbNeedsCar({budget: BOOK.budget}, BOOK.budget.lines[0]), fbNeedsCar(BOOK, BOOK.budget.lines[1])];
const go = b => Object.fromEntries(fbRpSections(b).map(t => [t.t, t.go]));
out.tiles = go(BOOK); out.tilesNoCars = go({...BOOK, cars: []});
// страница машин
fbFuelCars('LF');
out.carPage = {mount: [MOUNT.page, MOUNT.key, MOUNT.dock], who: FB.who, lpage: FB.lpage, title: els.accTitle.textContent, sub: els.accSub.textContent};
ACC_BACK(); out.carBack = LOG[LOG.length - 1];
const html = fbFuelCarsHtml(BOOK, 'LF');
out.rows = [...html.matchAll(/<button type="button" class="rp-who-row" data-c="([^"]*)" onclick="([^"]*)"><span class="rp-who-name">([^<]*)<small>([^<]*)<\/small><\/span>(?:<span class="rp-who-sum">([^<]*)<small class="rp-unit">AED<\/small><\/span>)?/g)].map(m => m.slice(1, 6));
out.head = (html.match(/<h3>([^<]*)<\/h3><span>([^<]*)<\/span>/) || []).slice(1, 3);
out.empty = fbFuelCarsHtml({...BOOK, cars: []}, 'LF');
// форма: без машины — на список; с машиной — форма; чужая машина — на список
LOG.length = 0; fbLinePay('LF');
out.noCar = {log: LOG.slice(), lpage: FB.lpage, who: FB.who};
LOG.length = 0; fbLinePay('LF', undefined, 'нет такой');
out.badCar = {log: LOG.slice(), lpage: FB.lpage};
LOG.length = 0; fbLinePay('LF', undefined, 'c2');
out.withCar = {log: LOG.slice(), lpage: FB.lpage, lcar: FB.lcar, who: FB.who, sub: els.accSub.textContent, title: els.accTitle.textContent};
LOG.length = 0; ACC_BACK(); out.formBack = {log: LOG.slice(), who: FB.who, lcar: FB.lcar};
// список пуст — форма сразу, машины нет
B = {...BOOK, cars: []}; LOG.length = 0; fbLinePay('LF');
out.noList = {log: LOG.slice(), lpage: FB.lpage, lcar: FB.lcar, sub: els.accSub.textContent};
LOG.length = 0; ACC_BACK(); out.noListBack = LOG.slice();
B = BOOK;
// другая статья машину не держит
fbLinePay('LF', undefined, 'c1'); fbLinePay('LO');
out.other = {lpage: FB.lpage, lcar: FB.lcar};
// история статьи и обратно — на форму той же машины
fbLinePay('LF', undefined, 'c1'); const lb = ACC_BACK;
fbHistOpen('LF'); LOG.length = 0; ACC_BACK();
out.histBack = {log: LOG.slice(), lpage: FB.lpage, lcar: FB.lcar, sameBack: ACC_BACK === lb};
// машину убрали, пока смотрели историю — стрелка ведёт на список, и с него — в «РП−»
fbLinePay('LF', undefined, 'c1'); fbHistOpen('LF'); B = {...BOOK, cars: BOOK.cars.filter(c => c.id !== 'c1')};
LOG.length = 0; ACC_BACK(); const p1 = LOG.slice(); LOG.length = 0; ACC_BACK();
out.histBackGone = {first: p1, then: LOG.slice()};
B = BOOK;
// строка истории
const meta = e => (fbHistRow(e).match(/<div class="rp-history-meta">([^<]*)<\/div>/) || [])[1] || '';
out.hist = [meta({id: 'e1', line: 'LF', line_name: 'Бензин', amount: 120, car: 'c1', car_t: 'Toyota Yaris · A 10101', comment: 'полный бак', by: 'Тест'}),
            meta({id: 'e2', line: 'LF', line_name: 'Бензин', amount: 5000, car: '', car_t: '', comment: 'карта', by: ''})];
// запись: что уходит на сервер
const SENT = [];
const ownerApi = {ownerFetch: async (u, o) => { SENT.push(o.body); return {}; }};
const _toast = t => { LOG.push(['toast', t]); }, accDay = () => '2026-12-08', fbAskDay = async () => true, fbAskPay = async () => '', fbLineBal = () => 0;
const rpoBusy = () => {}, _meName = () => 'Тест', fbShotMark = () => {}, fbCrHint = () => {}, fbApply = () => {}, fbPaint = () => {}, fbPagePaint = () => {}, fbCrErr = () => '';
const walAed = v => v, fmtUsdt = v => v;
(async () => {
  const fill = () => { els['fbAmt-rp'] = {value: '120', focus(){}}; els['fbCmt-rp'] = {value: 'слова', focus(){}}; delete els['fbWho-rp']; delete els['fbFrom-rp']; FB.shot = {photo: 'P', thumb: 'T'}; };
  fbLinePay('LF', undefined, 'c2'); fill(); await fbEntryAdd('rp', '2026-12-08');
  out.sentFuel = SENT.map(b => [b.line, b.car, b.amount]); SENT.length = 0;
  fbLinePay('LO'); fill(); await fbEntryAdd('rp', '2026-12-08');
  out.sentOther = SENT.map(b => [b.line, 'car' in b]); SENT.length = 0;
  // машина осталась от страницы «Бензина», а пишут со страницы другой статьи — в запрос она не идёт
  fbLinePay('LO'); FB.lcar = {line: 'LF', id: 'c2', t: 'x'}; fill(); await fbEntryAdd('rp', '2026-12-08');
  out.sentStale = SENT.map(b => [b.line, 'car' in b]); SENT.length = 0;
  B = {...BOOK, cars: []}; fbLinePay('LF'); fill(); await fbEntryAdd('rp', '2026-12-08');
  out.sentNoList = SENT.map(b => [b.line, 'car' in b]); SENT.length = 0;
  console.log(JSON.stringify(out));
})();
""" % "\n".join(части[k] for k in ("кому", "поля", "плитки", "назад, когда открыли из «Районов»", "статья", "машины", "строка истории", "чем платили", "история", "запись",
                                   "запись с вопросами сервера"))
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
    eq("«Бензин» узнаётся по названию", o["fuel"], [True, True, False, False])
    eq("машину спрашиваем у «Бензина», когда список есть", o["needs"], [True, False, False, False])
    eq("плитка «Бензин» ведёт на машины, остальные — как были",
       (o["tiles"]["Бензин"], o["tiles"]["Билеты"], o["tiles"]["Что-то ещё"]), ("fbFuelCars('LF')", "fbWhoPage('LT')", "fbLinePay('LO')"))
    eq("списка машин нет — плитка открывает форму сразу", o["tilesNoCars"]["Бензин"], "fbLinePay('LF')")
    eq("страница машин: своя страница оболочки, без дока, заголовок — статья и месяц",
       (o["carPage"]["mount"], o["carPage"]["who"], o["carPage"]["lpage"], o["carPage"]["title"], o["carPage"]["sub"]),
       (["people", "car:LF", ""], {"id": "LF", "car": True}, None, "Бензин", "Месяц 2026-12"))
    eq("стрелка со страницы машин — в «РП−»", o["carBack"], ["rpout"])
    eq("строки: id в data-c, подпись, цвет и у кого, сумма только по своей статье и машине",
       o["rows"], [["c1", "fbLinePay('LF', undefined, this.dataset.c)", "Toyota Yaris · A 10101", "белый · Тест-водитель", "120"],
                   ["c2", "fbLinePay('LF', undefined, this.dataset.c)", "Nissan Sunny · C 30303", "свободна", "55"],
                   ["c3", "fbLinePay('LF', undefined, this.dataset.c)", "H 80808", "красный · свободна", None]])
    eq("шапка списка: «Машины» и сколько их", o["head"], ["Машины", "3"])
    eq("пустой список — «Машин нет»", "Машин нет" in o["empty"], True)
    eq("форму без машины открыть нельзя: вместо неё — список", (o["noCar"]["log"], o["noCar"]["lpage"], o["noCar"]["who"]),
       ([["mount", "people", "car:LF"]], None, {"id": "LF", "car": True}))
    eq("и с машиной не из списка — тоже список", (o["badCar"]["log"], o["badCar"]["lpage"]), ([["mount", "people", "car:LF"]], None))
    eq("с машиной — форма: в состоянии id и подпись, под заголовком — машина",
       (o["withCar"]["log"], o["withCar"]["lpage"], o["withCar"]["lcar"], o["withCar"]["who"], o["withCar"]["title"], o["withCar"]["sub"]),
       ([["mount", "article", "line:LF:c2"]], "LF", {"line": "LF", "id": "c2", "t": "Nissan Sunny · C 30303"}, None, "Бензин", "Nissan Sunny · C 30303"))
    eq("стрелка с формы — на список машин, выбор снят", (o["formBack"]["log"], o["formBack"]["who"], o["formBack"]["lcar"]),
       ([["mount", "people", "car:LF"]], {"id": "LF", "car": True}, None))
    eq("списка нет — форма без машины, под заголовком месяц, стрелка — в «РП−»",
       (o["noList"]["log"], o["noList"]["lpage"], o["noList"]["lcar"], o["noList"]["sub"], o["noListBack"]),
       ([["mount", "article", "line:LF:"]], "LF", None, "Месяц 2026-12", [["rpout"]]))
    eq("у другой статьи машины в состоянии нет", (o["other"]["lpage"], o["other"]["lcar"]), ("LO", None))
    eq("из «Истории» статьи стрелка возвращает форму той же машины и её «назад»",
       (o["histBack"]["log"], o["histBack"]["lpage"], o["histBack"]["lcar"]["id"], o["histBack"]["sameBack"]),
       ([["mount", "article", "line:LF:c1"]], "LF", "c1", True))
    eq("машину убрали, пока смотрели «Историю»: стрелка — на список, со списка — в «РП−»",
       (o["histBackGone"]["first"], o["histBackGone"]["then"]), ([["mount", "people", "car:LF"]], [["rpout"]]))
    eq("в строке «Истории» машина стоит первой, у записи без машины её нет",
       o["hist"], ["Toyota Yaris · A 10101 · наличными · полный бак · записал Тест", "наличными · карта"])
    eq("в запрос уходит id выбранной машины", o["sentFuel"], [["LF", "c2", 120]])
    eq("у другой статьи поля car в запросе нет", o["sentOther"], [["LO", False]])
    eq("чужая машина в состоянии в запрос другой статьи не попадает", o["sentStale"], [["LO", False]])
    eq("списка нет — «Бензин» уходит без поля car, как раньше", o["sentNoList"], [["LF", False]])


asyncio.run(сервер())
приложение()
print("\n" + ("ВСЁ СОШЛОСЬ" if not FAIL else f"НЕ СОШЛОСЬ: {len(FAIL)} — " + "; ".join(FAIL)))
sys.exit(1 if FAIL else 0)
