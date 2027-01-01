"""«РП−»: чек по желанию и запись выбранным днём (владелец, 9 дек 2026: «Сделать
так, чтобы расходы РП− можно было вносить без обязательной загрузки чека. И
сделать так, чтобы можно было вносить расходы задними числами. Сверху слайд
листать по дням. Сегодня, вчера, позавчера, 1 декабря. В зависимости от того,
какое число выбрано, вносить»).

Смысл: в STAR на странице расхода «РП−» (статья и страница оплат) сверху стоит
лента дней — тот же день, что листает карточка на главной «РП−». «Внести расход»
(до 11 дек 2026 — «Записать») и «Оплатил» пишут тем днём, что стоит на ленте; чек
можно приложить, но без него расход тоже принимается.

  • сервер: расход из РП без снимка принят у любой статьи — обычной, «Что-то
    ещё», аренды офиса, рента машин (у него чек был обязателен с 29 сен); в
    записи photo = false, кадра под fin:<id> нет; со снимком — photo = true и
    кадр лежит; битый снимок — по-прежнему 400;
  • сервер: день записи — тот, что прислали: прошедший день и первое число
    месяца ложатся в свои строки книги, в сегодняшнюю не попадают; владельцам
    о правке говорит backdate.notify — ему уходит день записи;
  • сервер: прежние отказы на месте — «Что-то ещё» без слов (no_comment),
    статья другого месяца (bad_line), депозит до начала учёта (before_start),
    возврат депозита раньше дня внесения (before_paid);
  • STAR: подписи ленты — «Сегодня», «Вчера», «Позавчера», дальше число; в
    будущее и за край месяца страницы хода нет; нажатие на день — к сегодня;
    «Сегодня» — день сервера из книги, прошедший день — ровно тот, что на
    ленте; у прошедшего месяца страница открывается на его последнем дне;
  • STAR: в «Месяцах» главной день не держится — страница расхода оттуда
    открывается на сегодня;
  • STAR: «Внести расход», «Вернуть в РП» и «Оплатил» берут день в момент
    нажатия (с 11 дек 2026 кнопки дока зовут fbLineGo / fbDepRetGo — они ведут
    по шагам формы, а день берут так же, перед самой записью);
    без чека запрос уходит без поля photo, с чеком — с ним; прошедший день —
    с вопросом; возврат депозита раньше дня внесения не уходит вовсе;
  • STAR: клавиатура ушла — высота полосы вкладок перемеряется (иначе
    кнопка дока оставалась под полосой).

    python3 tools/test_rp_day_receipt.py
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
    for м in ("2026-08", FF.МЕС):
        await db.fin_month_set(м, {"rp_open": 100000})
    import owner_auth, backdate, fin_start
    owner_auth.install_alerter(None)
    СЕГ, МЕС, зови = FF.СЕГОДНЯ, FF.МЕС, FF._зови                     # 2026-09-24, 2026-09
    ПРАВКИ = []

    async def _правка(day, who, what, detail="", shown=""):
        ПРАВКИ.append((day, what))
    backdate.notify = _правка
    for lid, name, group in (("LG", "Гараж и ТО", ""), ("LO", fr.OTHER_NAME, ""), ("LR", "Тест-офис", "rent"),
                             ("LC", "Тест-рент", "car"), ("LA", "Тест-реклама", "ads")):
        await db.fin_budget_set({"_id": lid, "month": МЕС, "name": name, "group": group, "plan": 6000, "due": "", "note": "",
                                 "kind": "pool", "ord": 1, "by": 1})
    await db.fin_budget_set({"_id": "LG8", "month": "2026-08", "name": "Гараж и ТО", "group": "", "plan": 6000, "due": "",
                             "note": "", "kind": "pool", "ord": 1, "by": 1})
    тело = {"day": СЕГ, "book": "rp", "amount": 120, "line": "LG", "comment": "", "as": "Т"}
    строки = lambda book, day: sorted((e["amount"], e["photo"], e["line_name"])
                                      for d in book["days"] if d["day"] == day for e in d["expenses"])

    # ── без чека ──
    код, отв = await зови(fr.handle_entry_add, "POST", тело)
    eq("расход без чека сегодня — принят", (код, отв.get("error")), (200, None))
    doc = await db.fin_entry_get(отв["id"])
    eq("в записи: сегодняшний день, photo = false", (doc["day"], doc["photo"], doc["amount"], doc["line"]), (СЕГ, False, 120, "LG"))
    eq("кадра под fin:<id> нет", await db.expense_photo("fin:" + отв["id"]), b"")
    eq("в строке расхода книги — без чека", строки(отв["book"], СЕГ), [(120, False, "Гараж и ТО")])
    for lid, что, сумма in (("LO", "«Что-то ещё» со словами", 31), ("LR", "аренда офиса", 32), ("LC", "рент машин", 33), ("LA", "реклама", 34)):
        код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "line": lid, "amount": сумма, "comment": "слова"})
        eq(f"без чека принят и расход «{что}»", (код, (await db.fin_entry_get(отв["id"]))["photo"]), (200, False))
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "line": "", "amount": 35, "comment": "вне плана"})
    eq("и расход вне статей", код, 200)
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "amount": 36, "photo": "", "thumb": ""})
    eq("пустое поле photo — то же, что без него", (код, (await db.fin_entry_get(отв["id"]))["photo"]), (200, False))

    # ── с чеком ──
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "amount": 40, "photo": FF.КАДР, "thumb": "data:image/jpeg;base64,AAAA"})
    doc = await db.fin_entry_get(отв["id"])
    eq("с чеком — photo = true, кадр лежит под fin:<id>",
       (код, doc["photo"], (await db.expense_photo("fin:" + отв["id"]))[:2]), (200, True, b"\xff\xd8"))
    было = len(await db.fin_entries_get(МЕС + "-01", МЕС + "-30"))
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "photo": "не картинка"})
    eq("битый снимок — по-прежнему 400", (код, отв.get("error")), (400, "bad_photo"))
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "photo": "Q" * (2_000_001)})
    eq("слишком тяжёлый — 400 photo_big", (код, отв.get("error")), (400, "photo_big"))
    eq("отказы ничего не записали", len(await db.fin_entries_get(МЕС + "-01", МЕС + "-30")), было)

    # ── выбранным днём ──
    ПРАВКИ.clear()
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "day": "2026-09-22", "amount": 50})
    doc = await db.fin_entry_get(отв["id"])
    eq("прошедший день без чека — принят этим днём", (код, doc["day"], doc["photo"]), (200, "2026-09-22", False))
    eq("в книге расход лежит в строке своего дня", строки(отв["book"], "2026-09-22"), [(50, False, "Гараж и ТО")])
    eq("и в сегодняшнюю строку не попал", 50 in [a for a, _, _ in строки(отв["book"], СЕГ)], False)
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "day": "2026-09-23", "amount": 51, "photo": FF.КАДР})
    eq("вчера с чеком — день и чек на месте",
       (код, (await db.fin_entry_get(отв["id"]))["day"], строки(отв["book"], "2026-09-23")), (200, "2026-09-23", [(51, True, "Гараж и ТО")]))
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "day": МЕС + "-01", "amount": 52})
    eq("первое число месяца — принято, строка первого дня", (код, строки(отв["book"], МЕС + "-01")), (200, [(52, False, "Гараж и ТО")]))
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "day": "2026-09-22", "line": "LC", "amount": 53})
    eq("оплата рента прошедшим днём без чека — принята", (код, (await db.fin_entry_get(отв["id"]))["day"]), (200, "2026-09-22"))
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "amount": 54})
    eq("о правке владельцам говорит backdate.notify — ему уходит день каждой записи",
       [d for d, _ in ПРАВКИ], ["2026-09-22", "2026-09-23", МЕС + "-01", "2026-09-22", СЕГ])
    eq("и что это расход из РП", {w for _, w in ПРАВКИ}, {"финансы: " + fr.BOOK_T["rp"]})

    # ── прежние отказы ──
    было = len(await db.fin_entries_get("2026-08-01", МЕС + "-30"))
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "line": "LO", "comment": "  "})
    eq("«Что-то ещё» без слов — 400 no_comment, с чеком или без", (код, отв.get("error")), (400, "no_comment"))
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "line": "LO", "comment": "", "photo": FF.КАДР})
    eq("с чеком — тот же отказ", (код, отв.get("error")), (400, "no_comment"))
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "day": "2026-08-31"})
    eq("день другого месяца со статьёй этого — 400 bad_line", (код, отв.get("error")), (400, "bad_line"))
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "day": "2026-08-31", "line": "LG8"})
    eq("со статьёй своего месяца — принято", (код, (await db.fin_entry_get(отв["id"]))["day"]), (200, "2026-08-31"))
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "day": "сегодня"})
    eq("день не датой — 400", код, 400)
    eq("отказы ничего не записали (кроме принятого августа)", len(await db.fin_entries_get("2026-08-01", МЕС + "-30")), было + 1)

    # ── депозит и его возврат выбранным днём ──
    код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "day": "2026-09-20", "amount": 1500, "deposit": True, "comment": "залог"})
    dep = отв.get("id")
    eq("депозит прошедшим днём без чека — принят", (код, (await db.fin_entry_get(dep))["day"]), (200, "2026-09-20"))
    возврат = {"day": "2026-09-19", "book": "in", "amount": 1500, "src": "deposit", "dep_of": dep, "lost": 0, "comment": "Возврат депозита", "as": "Т"}
    код, отв = await зови(fr.handle_entry_add, "POST", возврат)
    eq("возврат раньше дня внесения — 400 before_paid", (код, отв.get("error")), (400, "before_paid"))
    код, отв = await зови(fr.handle_entry_add, "POST", {**возврат, "day": "2026-09-20", "amount": 500})
    eq("в день внесения — принят этим днём", (код, (await db.fin_entry_get(отв["id"]))["day"]), (200, "2026-09-20"))
    код, отв = await зови(fr.handle_entry_add, "POST", {**возврат, "day": "2026-09-22", "amount": 1500})
    eq("больше, чем осталось, — 409 too_much с остатком", (код, отв.get("error"), отв.get("have")), (409, "too_much", 1000))
    код, отв = await зови(fr.handle_entry_add, "POST", {**возврат, "day": "2026-09-22", "amount": 1000})
    eq("остаток позже — принят своим днём", (код, (await db.fin_entry_get(отв["id"]))["day"]), (200, "2026-09-22"))

    # ── до начала учёта ──
    await fin_start.set_day("2026-09-10", "Т")
    try:
        код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "day": "2026-09-05", "amount": 60})
        eq("расход по статье до начала учёта — принят (ляжет в факт бюджета)", код, 200)
        код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "day": "2026-09-05", "amount": 700, "deposit": True})
        eq("депозит до начала учёта — 409 before_start с днём старта", (код, отв.get("error"), отв.get("from")), (409, "before_start", "2026-09-10"))
        код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "day": "2026-09-10", "amount": 700, "deposit": True})
        eq("в день старта — принят", код, 200)
    finally:
        await fin_start.set_day(None, "Т")

    src = open(os.path.join(ROOT, "finance_routes.py"), encoding="utf-8").read()
    eq("отказа no_photo у записи расхода в коде больше нет (остался только у ручки самого кадра)",
       [m.start() > src.index("async def handle_entry_photo") for m in re.finditer(r'"error": "no_photo"', src)], [True])


def _fn(src, head):
    """Функция целиком: от заголовка до первой «}» в начале строки."""
    m = re.search(re.escape(head) + r".*?\n\}\n", src, re.S)
    return m.group(0) if m else None


def _line(src, head):
    """Функция в одну строку."""
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


def _re(src, pat):
    m = re.search(pat, src, re.S)
    return m.group(0) if m else None


def приложение():
    print("── STAR ───────────────────────────────────────────────────────")
    src = open(os.path.join(ROOT, "owner", "index.html"), encoding="utf-8").read()
    части = {"часы": (_line(src, "const SHIFT_START_HOUR = ") or "") + (_fn(src, "function _bizToday(){") or "") + (_fn(src, "function _dayIsoFor(off){") or ""),
             "месяцы": _re(src, r"const MONTHS_GEN = \[.*?\];"),
             "дни недели": _re(src, r"const ACC_WDF = \[.*?\];"),
             "подписи": _fn(src, "function dayBarLabels(off){"),
             "день главной": _line(src, "function fbRpOutDay(){"),
             "месяц сейчас": _line(src, "function fbMonthNow(){"),
             "день без ленты": _line(src, "function fbLineDay(b){"),
             "дней назад": _fn(src, "function fbDayOff(day){"),
             "день в месяц": _fn(src, "function fbRpOutDayFit(b){"),
             "день по умолчанию": _line(src, "function fbRpOutDay0(b){"),
             "лента": _re(src, r"function fbRpDay\(b\)\{.*?\n(?=\n// ── Главная «РП−»)"),
             "режим": _fn(src, "function fbRpOutMode(m){"),
             "главная": _fn(src, "function fbRpOutPage(){"),
             "док": _fn(src, "function fbLineDock(b, l){"),
             "слово кнопки": _line(src, "function fbLineGoT(l){"),
             "набранное": _fn(src, "function fbLineKeep(){"),
             "шаги": (_fn(src, "function fbLineStepOf(noAmt){") or "") + (_line(src, "const FB_LINE_PRE = [") or "") + (_line(src, "function fbLineWalk(){") or "")
                     + (_fn(src, "function fbLineStep(){") or "") + (_re(src, r"const FB_LINE_NEED = \{.*?\};\n") or "") + (_fn(src, "function fbLineNext(){") or ""),
             "нажатие": _fn(src, "async function fbLineGo(){"),
             "шаги возврата": (_fn(src, "function fbDepStepOf(){") or "") + (_fn(src, "function fbDepStep(){") or ""),
             "нажатие возврата": _fn(src, "async function fbDepRetGo(id){"),
             "форма": _fn(src, "function fbLinePayHtml(b, l){"),
             "оплаты": _fn(src, "function fbRentPayHtml(b){"),
             "чек формы": _fn(src, "function fbRcpInner(){"),
             "чек строки": _fn(src, "function fbRentRcp(l, s){"),
             "день словами": _fn(src, "function fbDayT(day){"),
             "вопрос": _fn(src, "async function fbAskDay(day, что){"),
             "поля": (_line(src, "function fbAmt(id){") or "") + (_line(src, "function fbTxt(id){") or ""),
             "запись": _fn(src, "async function fbEntryAdd(book, day){"),
             "запись с вопросами сервера": _fn(src, "async function fbCrSend(path, body, method){"),
             "оплата": _fn(src, "async function fbPayOpen(id){"),
             # с 13 дек 2026 «Оплатил» пишет не только план: сумму строки могли вписать карандашом (tools/test_pay_sum_edit.py)
             "разовая сумма": _line(src, "function fbPayOnce(l){"),
             "курс месяца": _line(src, "function fbPayRate(b){"),
             "сумма оплаты": _fn(src, "function fbPayAmt(b, l){"),
             "разовую сумму запомнить": _line(src, "function fbPaySumSet(id, v){"),
             "возврат": _fn(src, "async function fbDepReturn(id, day){"),
             "клавиатура": _fn(src, "function rpoKbOut(){")}
    нет = [k for k, v in части.items() if not v]
    eq("нашли в owner/index.html все куски", нет, [])
    if нет:
        return
    # со 2 янв 2027 тот же обработчик у страницы «Зарплата»: у неё свой корень, и подписан он тоже один раз
    подписка = "addEventListener('focusout', rpoKbOut)"
    eq("уход фокуса слушают один раз, при создании корня: оболочка «РП−» и страница «Зарплата», больше никто",
       [(_fn(src, f) or "").count(подписка) for f in ("function rpoMount(page, key, content, dock, dockCls){", "function zpdMount(page){")]
       + [src.count(подписка)], [1, 1, 2])
    eq("страницы статьи и оплат вешают жест ленты после каждой отрисовки",
       [("fbRpDayBind();" in (_fn(src, h) or "")) for h in ("function fbLinePay(id, who, car, st){", "function fbLinePayPaint(force){", "function fbRentPay(grp){")]
       + ["fbRpDayBind();" in (_fn(src, "function fbRentPayPaint(force){") or "")], [True, True, True, True])
    eq("у ленты свои правила вида (панель .rp-daybar)", src.count("#ambar-rp-design .rp-daybar{"), 1)
    js = r"""
const RealDate = Date;
let NOW = '2026-12-08T12:00:00+04:00';
Date = class extends RealDate { constructor(...a){ if(a.length) super(...a); else super(NOW); } static now(){ return new RealDate(NOW).getTime(); } };
const LOG = [], TIMERS = [], ASKED = [], SENT = [], TOAST = [];
const setTimeout = (f, ms) => { TIMERS.push([f, ms]); };
let KB = false, ANSWER = true, FAILWITH = null, FLIPS = 0, SWIPE = null, CKL = 0, ACC_BACK = null;
const els = {};
const document = {getElementById: id => els[id] || null, documentElement: {classList: {contains: c => c === 'kb' && KB}}};
const escS = s => String(s == null ? '' : s), fbFmt = v => String(v), luc = n => '<i ' + n + '>';
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}};
const _heroFlip = (d, el) => { FLIPS++; return {then: f => { f(); }}; };
const daySwipe = (el, cfg) => { SWIPE = cfg; };
const cklBar = () => { CKL++; };
const askYes = async t => { ASKED.push(t); return ANSWER; };
const _toast = t => { TOAST.push(t); };
const _setText = () => {}, fbActSet = () => {}, fbMonthT = m => 'Месяц ' + m, accFinRP = () => {};
const rpoMount = (page, key) => { LOG.push(['mount', page, key]); }, rpoPaint = () => {}, rpoBusy = () => {};
const fbRpOutHtml = () => 'HOME', fbRpOutDock = () => 'DOCK', fbRpOutBind = () => {}, fbRpOutPaint = () => { LOG.push(['paint']); };
const rpoSummary = () => '<SUM>', rpoStat = () => '', fbIsTicket = () => false, fbDepChipHtml = () => '', fbPayRow = (b, l) => '<ROW ' + l.id + '>';
const fbLineDepsHtml = (b, l, day) => '<DEPS ' + day + '>', FB_CITIES = [];
const fbIsOther = l => String((l || {}).name || '').toLowerCase() === 'что-то ещё';
const fbLineRows = () => [], fbHistOpen = () => {};
const fbLineDeps = (b, l) => (b.deposits || []).filter(x => x.line === l.id);
const RPO = {busy: false};
const ownerApi = {ownerFetch: async (u, o) => { if(FAILWITH){ const e = new Error('http'); e.payload = FAILWITH; throw e; } SENT.push(o.body); return {}; }};
const accDay = () => 'ACCDAY', fbAskPay = async () => '', fbLineBal = () => 0, _meName = () => 'Тест';
const fbShotMark = () => {}, fbCrHint = () => {}, fbApply = () => {}, fbPaint = () => {}, fbPagePaint = () => {};
const fbCrErr = e => ((e && e.payload) || {}).error === 'before_start' ? 'До начала учёта' : '';
const walAed = v => v, fmtUsdt = v => v;
const fbDueDays = () => 0, fbLeftT = () => '', askDialog = async () => true, askChoice = async () => 'no', fbDepT = () => 'Депозит';
const fbPaySum = l => l.plan, fbRentShotPick = id => { LOG.push(['pick', id]); };
const DEC = {month: '2026-12', today: '2026-12-08', first: '2026-12-01', last: '2026-12-31',
  budget: {lines: [{id: 'LG', name: 'Гараж и ТО', plan: 100}, {id: 'LO', name: 'Что-то ещё'}, {id: 'LC', name: 'Тест-рент', group: 'car', plan: 900}]},
  deposits: [{id: 'D1', line: 'LG', day: '2026-12-07', left: 1500, amount: 1500, open: true, who: '', comment: 'залог'}]};
const NOV = {month: '2026-11', today: '2026-12-08', first: '2026-11-01', last: '2026-11-30', budget: {lines: [{id: 'NG', name: 'Гараж и ТО'}]}, deposits: []};
const FB = {month: '2026-12', rpoOff: 0, rpoMode: 'day', months: {'2026-12': DEC, '2026-11': NOV}};
const fbBook = m => FB.months[m] || null;
/*КУСКИ*/
const out = {};
const set = (month, off, mode) => { FB.month = month; FB.rpoOff = off; FB.rpoMode = mode || 'day'; };
const label = () => { const h = fbRpDayInner(); const m = h.match(/<b>([^<]*)<\/b><i>([^<]*)<\/i>/) || [];
  return [m[1], m[2], /aria-label="День назад" disabled/.test(h), /aria-label="День вперёд" disabled/.test(h), /class="rp-month rp-period back"/.test(h)]; };
// подписи и стрелки
out.labels = [0, 1, 2, 3, 7].map(off => { set('2026-12', off); return label(); });
out.can = [[0, 1], [0, -1], [7, 1], [7, -1], [6, 1]].map(([off, d]) => { set('2026-12', off); return fbRpDayCan(d); });
out.html = (() => { set('2026-12', 0); const h = fbRpDayHtml(); return [/^<section class="rp-panel rp-daybar" id="rpDay"/.test(h), /onclick="fbRpDayStep\(1\)"/.test(h), /onclick="fbRpDayStep\(-1\)"/.test(h), /onclick="fbRpDayHome\(\)"/.test(h)]; })();
// шаги
set('2026-12', 0); out.stepNoBar = [fbRpDayStep(1), FB.rpoOff];
els.rpDay = {innerHTML: '', dataset: {}};
set('2026-12', 0); FLIPS = 0;
out.steps = [];
out.steps.push([fbRpDayStep(1), FB.rpoOff, (els.rpDay.innerHTML.match(/<b>([^<]*)<\/b>/) || [])[1]]);
out.steps.push([fbRpDayStep(1), FB.rpoOff, (els.rpDay.innerHTML.match(/<b>([^<]*)<\/b>/) || [])[1]]);
out.steps.push([fbRpDayStep(-1), FB.rpoOff]);
out.steps.push([fbRpDayStep(-1), FB.rpoOff]);
out.steps.push([fbRpDayStep(-1), FB.rpoOff]);            // в будущее хода нет
out.steps.push([fbRpDayStep(0), FB.rpoOff]);
set('2026-12', 7); out.steps.push([fbRpDayStep(1), FB.rpoOff]);   // за 1 декабря хода нет
out.flips = FLIPS;
// к сегодня
set('2026-12', 5); FLIPS = 0; fbRpDayHome(); out.home = [FB.rpoOff, FLIPS];
fbRpDayHome(); out.homeAtHome = [FB.rpoOff, FLIPS];
// жест
set('2026-12', 0); els.rpDay.dataset = {}; SWIPE = null; fbRpDayBind();
out.swipe = [typeof SWIPE.день, SWIPE.день(), els.rpDay.dataset.swipe];
FB.rpoOff = 2; out.swipe.push(SWIPE.день(), SWIPE.шаг(-1), FB.rpoOff);
SWIPE = null; fbRpDayBind(); out.swipeOnce = SWIPE;
// день записи
set('2026-12', 0); out.day = [fbRpDay(DEC)];
FB.rpoOff = 3; out.day.push(fbRpDay(DEC), fbRpDay(null));
FB.rpoOff = 20; out.day.push(fbRpDay(DEC));               // день ленты вне месяца страницы — день сервера
fbRpOutDayFit(DEC); out.day.push(FB.rpoOff);
// прошедший месяц: страница открывается на его последнем дне
set('2026-11', 0); fbRpOutDayFit(NOV);
out.nov = [FB.rpoOff, fbRpDay(NOV), label(), fbRpDayCan(-1), fbRpDayCan(1)];
FLIPS = 0; fbRpDayHome(); out.nov.push(FB.rpoOff, FLIPS);
FB.rpoOff = 12; fbRpDayHome(); out.nov.push(FB.rpoOff);
// часы телефона и сервера разошлись
NOW = '2026-12-09T09:30:00+04:00';                         // у телефона сутки ещё вчерашние (до 10:00), у сервера уже 9-е
const DEC9 = {...DEC, today: '2026-12-09'}; FB.months['2026-12'] = DEC9;
set('2026-12', 0); out.behind = [_dayIsoFor(0), fbRpDay(DEC9), label().slice(0, 2)];
FB.rpoOff = 1; out.behind.push(fbRpDay(DEC9), label().slice(0, 2));
NOW = '2026-12-09T12:00:00+04:00';                         // телефон уже в 9-м, сервер ещё в 8-м
FB.months['2026-12'] = DEC;
set('2026-12', 0); out.ahead = [_dayIsoFor(0), fbRpDay(DEC), label().slice(0, 2)];
NOW = '2026-12-01T09:30:00+04:00';                         // стык месяцев: у телефона ещё 30 ноября, у сервера 1 декабря
const NOV1 = {...NOV, today: '2026-12-01'}; FB.months['2026-11'] = NOV1;
set('2026-11', 0); out.edge = [_dayIsoFor(0), fbRpDay(NOV1), label().slice(0, 2)];
FB.months['2026-11'] = NOV; NOW = '2026-12-08T12:00:00+04:00';
// «Месяцы» главной день не держат
set('2026-12', 3, 'day'); LOG.length = 0; fbRpOutMode('month'); out.mode = [FB.rpoMode, FB.rpoOff, LOG.length];
fbRpOutMode('day'); out.mode.push(FB.rpoMode, FB.rpoOff);
set('2026-12', 4, 'month'); fbRpOutPage(); out.pageMonth = FB.rpoOff;
set('2026-12', 4, 'day'); fbRpOutPage(); out.pageDay = FB.rpoOff;
set('2026-11', 0, 'month'); fbRpOutPage(); out.pageNov = FB.rpoOff;
set('2026-11', 3, 'day'); fbRpOutPage(); out.pageNovDay = FB.rpoOff;      // 5 декабря — не ноябрь: на последний день ноября
// страницы: лента первой
set('2026-12', 1); FB.shot = null; FB.lwho = null; FB.lcar = null; FB.rentGrp = 'car';
const form = fbLinePayHtml(DEC, DEC.budget.lines[0]), pay = fbRentPayHtml(DEC);
out.pages = [form.indexOf('<section class="rp-panel rp-daybar" id="rpDay"'), form.indexOf('<SUM>') > 0, /<DEPS 2026-12-07>/.test(form),
             pay.indexOf('<section class="rp-panel rp-daybar" id="rpDay"'), /<ROW LC>/.test(pay), /Добавить чек\/документ/.test(form)];
out.rcp = [fbRentRcp({id: 'LC'}, null).replace(/<[^>]*>/g, ''), fbRentRcp({id: 'LC'}, {thumb: 't'}).replace(/<[^>]*>/g, '')];
// док: день берётся в момент нажатия. С 11 дек 2026 кнопки дока зовут fbLineGo / fbDepRetGo: те ведут по
// шагам формы и перед самой записью берут день ленты; запись и возврат на время нажатия подменены.
const press = async (code, self) => {
  const got = [], add = fbEntryAdd, back = fbDepReturn;
  fbEntryAdd = async (b, d) => { got.push(['add', b, d]); }; fbDepReturn = async (id, d) => { got.push(['ret', id, d]); };
  try{ await (new Function('fbLineGo', 'fbDepRetGo', 'return ' + code)).call(self || {}, fbLineGo, fbDepRetGo); } finally{ fbEntryAdd = add; fbDepReturn = back; }
  return got[0];
};
(async () => {
  // форма заполнена, шагов не осталось — нажатие сразу вносит
  els['fbAmt-rp'] = {value: '120', focus(){}}; els['fbCmt-rp'] = {value: 'слова', focus(){}, dataset: {}}; FB.lpage = 'LG'; FB.lseen = true;
  set('2026-12', 0); FB.depRet = null;
  let dock = fbLineDock(DEC, DEC.budget.lines[0]);
  const sub = (dock.match(/id="rpSubmit"[^>]*? onclick="([^"]*)"/) || [])[1];
  out.dock = [sub, await press(sub)]; FB.rpoOff = 2; out.dock.push(await press(sub));
  FB.depRet = 'D1'; dock = fbLineDock(DEC, DEC.budget.lines[0]);
  const ret = (dock.match(/id="rpRetGo" data-id="D1"[^>]*? onclick="([^"]*)">Вернуть в РП/) || [])[1];
  els.fbDepAmt = {value: '1500', focus(){}}; els.fbDepLost = {value: '', focus(){}}; FB.retSeen = true;
  FB.rpoOff = 1; out.dockRet = [ret, await press(ret, {dataset: {id: 'D1'}})]; FB.rpoOff = 0; out.dockRet.push(await press(ret, {dataset: {id: 'D1'}}));
  FB.depRet = null; FB.retSeen = false; delete els.fbDepAmt; delete els.fbDepLost; delete els['fbAmt-rp']; delete els['fbCmt-rp']; FB.lpage = null; FB.lseen = false;
  const fill = (amt, cmt, shot) => { els['fbAmt-rp'] = {value: amt, focus(){}}; els['fbCmt-rp'] = {value: cmt, focus(){}}; delete els['fbWho-rp']; delete els['fbFrom-rp'];
                                     FB.shot = shot ? {photo: 'P', thumb: 'T'} : null; FB.line = 'LG'; FB.lineSet = true; FB.lpage = 'LG'; FB.lcar = null; FB.dep = false; FB.depUse = false; };
  const run = async f => { SENT.length = 0; TOAST.length = 0; ASKED.length = 0; await f(); return {sent: SENT.map(b => [b.day, b.book, b.amount, b.line || '', 'photo' in b ? b.photo : null, b.thumb || null]), toast: TOAST.slice(), asked: ASKED.slice()}; };
  // запись без чека и с чеком
  set('2026-12', 0); fill('120', '', false); out.addNoShot = await run(() => fbEntryAdd('rp', fbRpDay(DEC)));
  set('2026-12', 0); fill('120', '', true); out.addShot = await run(() => fbEntryAdd('rp', fbRpDay(DEC)));
  // прошедший день: вопрос, отказ и согласие
  set('2026-12', 2); fill('75', 'слова', false); ANSWER = false; out.addBackNo = await run(() => fbEntryAdd('rp', fbRpDay(DEC)));
  set('2026-12', 2); fill('75', 'слова', false); ANSWER = true; out.addBackYes = await run(() => fbEntryAdd('rp', fbRpDay(DEC)));
  set('2026-12', 7); fill('75', '', true); out.addFirst = await run(() => fbEntryAdd('rp', fbRpDay(DEC)));
  // прежние отказы формы
  set('2026-12', 0); fill('', '', false); out.addNoAmt = await run(() => fbEntryAdd('rp', fbRpDay(DEC)));
  set('2026-12', 0); fill('10', '', false); FB.line = 'LO'; FB.lpage = 'LO'; out.addOther = await run(() => fbEntryAdd('rp', fbRpDay(DEC)));
  // сервер старой версии ещё требует чек — человек видит причину, а не «Не удалось»
  set('2026-12', 0); fill('120', '', false); FAILWITH = {error: 'no_photo'}; out.addOldServer = await run(() => fbEntryAdd('rp', fbRpDay(DEC))); FAILWITH = null;
  // «Оплатил»: день ленты, чек по желанию
  LOG.length = 0;
  set('2026-12', 0); FB.rentShot = {}; out.payNoShot = await run(() => fbPayOpen('LC'));
  set('2026-12', 1); FB.rentShot = {LC: {photo: 'P', thumb: 'T'}, LX: {photo: 'X', thumb: 'x'}}; out.payShot = await run(() => fbPayOpen('LC'));
  out.payShotLeft = Object.keys(FB.rentShot); out.payPick = LOG.filter(x => x[0] === 'pick').length;
  set('2026-12', 1); FB.rentShot = {}; ANSWER = false; out.payBackNo = await run(() => fbPayOpen('LC')); ANSWER = true;
  // возврат депозита
  const dep = (amt) => { els.fbDepAmt = {value: amt, focus(){}}; els.fbDepLost = {value: ''}; FB.depRet = 'D1'; };
  set('2026-12', 2); dep('1500'); out.retEarly = await run(() => fbDepReturn('D1', fbRpDay(DEC)));            // 6-е, внесён 7-го
  set('2026-12', 1); dep('1500'); ANSWER = false; out.retBackNo = await run(() => fbDepReturn('D1', fbRpDay(DEC)));
  set('2026-12', 1); dep('1500'); ANSWER = true; out.retBackYes = await run(() => fbDepReturn('D1', fbRpDay(DEC)));
  set('2026-12', 0); dep('500'); out.retToday = await run(() => fbDepReturn('D1', fbRpDay(DEC)));
  set('2026-12', 0); dep('500'); FAILWITH = {error: 'before_paid'}; out.retSrvEarly = await run(() => fbDepReturn('D1', fbRpDay(DEC)));
  set('2026-12', 0); dep('500'); FAILWITH = {error: 'before_start', from: '2026-12-08'}; out.retSrvStart = await run(() => fbDepReturn('D1', fbRpDay(DEC)));
  set('2026-12', 0); dep('500'); FAILWITH = {error: 'иное'}; out.retSrvOther = await run(() => fbDepReturn('D1', fbRpDay(DEC))); FAILWITH = null;
  // клавиатура ушла
  TIMERS.length = 0; CKL = 0; KB = false; rpoKbOut();
  out.kb = [TIMERS.length, TIMERS[0][1], CKL]; TIMERS[0][0](); out.kb.push(CKL);
  TIMERS.length = 0; KB = true; rpoKbOut(); TIMERS[0][0](); out.kb.push(CKL);             // фокус в соседнем поле — не трогаем
  console.log(JSON.stringify(out));
})();
""".replace("/*КУСКИ*/", "\n".join(части[k] for k in части))
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(js)
    try:
        r = subprocess.run(["node", f.name], capture_output=True, text=True, timeout=60, env={**os.environ, "TZ": "Asia/Dubai"})
    finally:
        os.unlink(f.name)
    if r.returncode != 0:
        eq("узел исполнил код страницы", r.stderr.strip()[-900:], "")
        return
    o = json.loads(r.stdout.strip().splitlines()[-1])
    eq("подписи ленты: «Сегодня», «Вчера», «Позавчера», дальше число — и день недели под ним",
       [x[:2] for x in o["labels"]], [["Сегодня", "8 декабря, вторник"], ["Вчера", "7 декабря, понедельник"], ["Позавчера", "6 декабря, воскресенье"],
                                      ["5 декабря", "суббота · 2026"], ["1 декабря", "вторник · 2026"]])
    eq("стрелки: сегодня — вперёд нельзя; 1-е число — назад нельзя; между — обе живые",
       [x[2:4] for x in o["labels"]], [[False, True], [False, False], [False, False], [False, False], [True, False]])
    eq("прошедший день помечен (класс back), сегодняшний — нет", [x[4] for x in o["labels"]], [False, True, True, True, True])
    eq("можно ли шагнуть: с сегодня назад — да, вперёд — нет; с 1-го назад — нет, вперёд — да; со 2-го назад — да",
       o["can"], [True, False, False, True, True])
    eq("лента — своя панель с двумя стрелками и нажатием на день", o["html"], [True, True, True, True])
    eq("ленты на экране нет — шаг ничего не меняет", o["stepNoBar"], [False, 0])
    eq("шаги: назад, ещё назад, вперёд, вперёд, в будущее — отказ, пустой шаг — отказ, за 1-е число — отказ",
       o["steps"], [[True, 1, "Вчера"], [True, 2, "Позавчера"], [True, 1], [True, 0], [False, 0], [False, 0], [False, 7]])
    eq("каждый принятый шаг — один полёт ленты, отказ — без полёта", o["flips"], 4)
    eq("нажатие на день — к сегодня одним полётом; уже сегодня — ничего", (o["home"], o["homeAtHome"]), ([0, 1], [0, 1]))
    eq("жест: вперёд от сегодня — упор, с прошедшего дня — ход; шаг жеста листает ленту",
       o["swipe"], ["function", 0, "1", 1, True, 1])
    eq("жест вешается на узел ленты один раз", o["swipeOnce"], None)
    eq("день записи: сегодня — день сервера; прошедший — тот, что на ленте (и без книги); день вне месяца — день сервера, и лента возвращается в месяц",
       o["day"], ["2026-12-08", "2026-12-05", "2026-12-05", "2026-12-08", 0])
    eq("прошедший месяц: лента встаёт на его последний день, вперёд хода нет, назад есть; «к сегодня» — на него же",
       o["nov"], [8, "2026-11-30", ["30 ноября", "понедельник · 2026", False, True, True], False, True, 8, 0, 8])
    eq("телефон отстал от сервера на сутки: «Сегодня» пишет днём сервера, и число под словом — его же; «Вчера» — день ленты",
       o["behind"], ["2026-12-08", "2026-12-09", ["Сегодня", "9 декабря, среда"], "2026-12-07", ["Вчера", "7 декабря, понедельник"]])
    eq("телефон ушёл вперёд: «Сегодня» — всё равно день сервера, в будущее запись не уйдёт",
       o["ahead"], ["2026-12-09", "2026-12-08", ["Сегодня", "8 декабря, вторник"]])
    eq("стык месяцев, телефон ещё в прошлом: пишем последним днём месяца страницы, он и стоит на ленте",
       o["edge"], ["2026-11-30", "2026-11-30", ["Сегодня", "30 ноября, понедельник"]])
    eq("«Месяцы» главной: выбранный день сбрасывается на сегодня, и обратно в «Дни» — сегодня", o["mode"], ["month", 0, 1, "day", 0])
    eq("главная в «Месяцах» день не держит, в «Днях» — держит; у прошедшего месяца — его последний день",
       (o["pageMonth"], o["pageDay"], o["pageNov"], o["pageNovDay"]), (0, 4, 8, 8))
    eq("на странице статьи и на странице оплат лента стоит первой; депозиты статьи знают день ленты; кнопка чека — «Добавить чек/документ»",
       o["pages"], [0, True, True, 0, True, True])
    # с 11 дек 2026 строка чека — из двух кнопок: справа «Чека нет» (tools/test_rp_no_receipt.py)
    eq("строка чека у рента: «Добавить чек/документ», со снимком — «Чек/документ добавлен»; справа «Чека нет»",
       o["rcp"], ["Добавить чек/документЧека нет", "Чек/документ добавленЧека нет"])
    eq("«Внести расход» берёт день в момент нажатия — док при листании не перерисовывается",
       o["dock"], ["fbLineGo()", ["add", "rp", "2026-12-08"], ["add", "rp", "2026-12-06"]])
    eq("«Вернуть в РП» — так же", o["dockRet"], ["fbDepRetGo(this.dataset.id)", ["ret", "D1", "2026-12-07"], ["ret", "D1", "2026-12-08"]])
    eq("без чека сегодня: запрос ушёл без поля photo, без вопроса и без «Нужен чек»",
       o["addNoShot"], {"sent": [["2026-12-08", "rp", 120, "LG", None, None]], "toast": [], "asked": []})
    eq("с чеком: снимок и миниатюра в запросе", o["addShot"]["sent"], [["2026-12-08", "rp", 120, "LG", "P", "T"]])
    eq("прошедший день: вопрос с числом; «нет» — ничего не ушло",
       (o["addBackNo"]["sent"], [a.split("\n")[0] for a in o["addBackNo"]["asked"]]),
       ([], ["Расход из РП за 6 декабря — это прошедший день, не сегодня."]))
    eq("«да» — запись ушла этим днём, без чека", o["addBackYes"]["sent"], [["2026-12-06", "rp", 75, "LG", None, None]])
    eq("1 декабря с чеком — этим днём", o["addFirst"]["sent"], [["2026-12-01", "rp", 75, "LG", "P", "T"]])
    eq("без суммы — «Нужна сумма», «Что-то ещё» без слов — «Впишите, за что»; ничего не ушло",
       (o["addNoAmt"], o["addOther"]), ({"sent": [], "toast": ["Нужна сумма"], "asked": []}, {"sent": [], "toast": ["Впишите, за что"], "asked": []}))
    eq("сервер прежней версии ответил no_photo — причина названа", o["addOldServer"]["toast"], ["Нужен чек/документ"])
    eq("«Оплатил» без чека: ушло днём ленты, без снимка, выбор снимка сам не открывается",
       (o["payNoShot"], o["payPick"]), ({"sent": [["2026-12-08", "rp", 900, "LC", None, None]], "toast": [], "asked": []}, 0))
    eq("«Оплатил» вчера с приложенным чеком: день ленты, снимок в запросе, вопрос про прошедший день",
       (o["payShot"]["sent"], [a.split("\n")[0] for a in o["payShot"]["asked"]]),
       ([["2026-12-07", "rp", 900, "LC", "P", "T"]], ["Оплата аренды за 7 декабря — это прошедший день, не сегодня."]))
    eq("снимок этой строки после оплаты снят, чужой остался", o["payShotLeft"], ["LX"])
    eq("на вопрос про прошедший день «нет» — оплата не ушла", o["payBackNo"]["sent"], [])
    eq("возврат депозита раньше дня внесения: не ушёл, без вопроса, причина названа",
       o["retEarly"], {"sent": [], "toast": ["Раньше дня внесения"], "asked": []})
    eq("возврат прошедшим днём: вопрос; «нет» — не ушёл",
       (o["retBackNo"]["sent"], [a.split("\n")[0] for a in o["retBackNo"]["asked"]]), ([], ["Возврат депозита за 7 декабря — это прошедший день, не сегодня."]))
    eq("«да» — ушёл днём ленты", (o["retBackYes"]["sent"], o["retBackYes"]["toast"]), ([["2026-12-07", "in", 1500, "", None, None]], ["В РП вернулось 1500 AED"]))
    eq("возврат сегодня — без вопроса", (o["retToday"]["sent"], o["retToday"]["asked"]), ([["2026-12-08", "in", 500, "", None, None]], []))
    eq("отказы сервера названы: раньше дня внесения, до начала учёта, прочее",
       (o["retSrvEarly"]["toast"], o["retSrvStart"]["toast"], o["retSrvOther"]["toast"]), (["Раньше дня внесения"], ["До начала учёта"], ["Не удалось вернуть"]))
    eq("клавиатура ушла: через 160 мс полоса вкладок перемеряется; фокус в соседнем поле — нет", o["kb"], [1, 160, 0, 1, 1])


asyncio.run(сервер())
приложение()
print("\n" + ("ВСЁ СОШЛОСЬ" if not FAIL else f"НЕ СОШЛОСЬ: {len(FAIL)} — " + "; ".join(FAIL)))
sys.exit(1 if FAIL else 0)
