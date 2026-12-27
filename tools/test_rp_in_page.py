"""STAR → «Финансы» → «Сейф» → «РП» → «РП+»: под числами месяца — сразу список по дням.

Владелец, 15 дек 2026, со снимком страницы «РП+ · Декабрь 2026» в 21:39 по Дубаю («Отложено
57 140 AED · Дней 7 · В среднем 8 163 в день», под числами — строка «Доп. РП+» с плюсом и кнопка
«История РП+»): «убери доп рп+ здесь внутри и вместо кнопки истории показывай сразу историю
списком».

Было: на странице «РП+» (левая плитка экрана «РП») под числами месяца стояли строка «Доп. РП+»,
раскрывавшая форму записи, и кнопка «История РП+» — список по дням открывался отдельной страницей.

Стало: под числами месяца — сразу список по дням, тот же, что на странице «История РП+»
(fbRpInRows): день, из чего сложилось (ждёт подтверждения, криптой, возврат за Барракуду, зарплата
с рук водителя, приход и перекладка), сколько легло в РП. Строки «Доп. РП+» с формой и кнопки
«История РП+» на странице нет, подвала нет. «Доп. РП+» вносят со своей плитки экрана «РП» —
страница «Доп. РП+» прежняя (числа месяца, форма, «История Доп. РП+»), списка по дням на ней нет.
Страница «История РП+» (кнопка «История» под плиткой «РП+») — прежняя.

Исполняется настоящее: ручки сервера через приложение aiohttp на базе в памяти («Учёт с»,
подтверждение и возврат дня, оплата Барракуде из РП, запись и отмена записи книги, книга месяца GET)
и функции страницы из owner/index.html в node (fbRpInPage, fbRpInHtml, fbRpInRows, fbRpInPaint,
fbRpInHist, fbRpExtra, apRpSync, apRpToggle, fbMonthStep, fbPagePaint и кирпичи apRow / apAmt /
apStat / apMonth / apEmpty) — на ответах этих ручек. Ожидаемое записано вторым, отдельным счётом:
руками, по тому, что тест сам внёс. Не через ручку внесены только две записи книги — зарплата с рук
водителя (её ручка требует смены водителя) и приход дня до начала учёта (такой день ручка не
принимает): обе лежат в базе, книгу по ним считает сервер.

    python3 tools/test_rp_in_page.py
    python3 tools/test_rp_in_page.py --без-порч       — без раздела о порчах
    AMBAR_PAGE=путь/к/другой/owner/index.html — та же проверка на другой странице
"""
import asyncio, json, os, re, subprocess, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
os.environ["TZ"] = "UTC"; time.tzset()
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timezone                               # noqa: E402
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, finance_routes as fr, owner_auth, backdate, rates          # noqa: E402
import crypto_book as cb, fin_start, tron                             # noqa: E402
import wallet_routes as wr                                            # noqa: E402

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
МЕС, СЕГОДНЯ = "2026-12", "2026-12-15"
Д6, Д7, Д8, Д9, Д10, Д11, Д12, Д13, Д14, Д15 = (f"2026-12-{n:02d}" for n in range(6, 16))
НОРМА = 8700
КТО = "Тест Старший"
BOOK, ENTRY, OK, UNDO, PAY, START = (
    "/api/owner/finance/book", "/api/owner/finance/book/entry", "/api/owner/finance/book/day/ok",
    "/api/owner/finance/book/day/undo", "/api/owner/finance/book/day/pay", "/api/owner/finance/book/start")

FAIL, ВСЕГО, ТИХО = [], [0], [False]
def eq(имя, дали, ждём):
    ок = дали == ждём
    if not ТИХО[0]:
        ВСЕГО[0] += 1
        print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

def раздел(заголовок):
    if not ТИХО[0]:
        print(заголовок)

owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
async def _молча(*a, **k): return None
backdate.notify = _молча
async def _курс(): return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.67}]}
rates.get_rates = _курс
wr._rate = lambda: 3.5
wr.TRON_RECEIVE_ADDRESS = "TTestWallet00000000000000000000001"
async def _old(): return []
wr.old_addresses = _old
async def _bal(a): return {"usdt": 0, "trx": 0, "unknown": False}
async def _tr(a, limit=200, pages=6, min_ts=0): return []
tron.get_balance, tron.get_transfers = _bal, _tr
async def _собрано(day, *a, **k): return [], []          # замок сбора — не об этом тест: районы сдали
fr._cash_wait = _собрано


def n2(v):
    return round(float(v or 0), 2)

def копия(x):
    return json.loads(json.dumps(x, default=str))


async def база(имя, заказы):
    """Чистая база: норма РП 8 700 в день и заказы — наличная выручка и крипта по дням.
    «Учёт с» ставит сам сценарий — ручкой."""
    fr._biz_day = lambda *a, **k: СЕГОДНЯ
    db._db = AsyncMongoMockClient()[имя]
    fin_start._cache.update(day=None, at=0.0, loaded=False)
    await db.setting_set(cb.KEY, {"start_ts": int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp() * 1000),
                                  "open_aed": 0, "rate": 3.5})
    await db.fin_month_set(МЕС, {"norm": НОРМА})
    for i, (день, сумма, способ) in enumerate(заказы):
        await db._db.orders.insert_one({"order_id": f"{имя}-{i}", "timestamp": f"{день}T10:{i:02d}:00",
                                        "status": "delivered", "total": сумма, "tip": 0, "office_id": "jvc",
                                        "payment_method": способ, **({"paid": True} if способ == "crypto" else {})})


class Сервер:
    """Настоящее приложение aiohttp с ручками финансов."""
    def __init__(self, cl):
        self.cl, self.H = cl, {"Authorization": "tma 1"}

    async def зови(self, метод, путь, тело=None, **q):
        r = await self.cl.request(метод, путь, json=тело, params=q or None, headers=self.H)
        await asyncio.sleep(0.004)                       # у каждой записи — своя миллисекунда
        return r.status, await r.json()

    async def post(self, путь, **тело):
        return await self.зови("POST", путь, {**тело, "as": КТО})

    async def книга(self, мес=МЕС):
        st, b = await self.зови("GET", BOOK, month=мес)
        assert st == 200, (st, b)
        return копия(b)

    async def подтвердить(self, день, барракуде, в_рп):
        st, r = await self.post(OK, day=день, aside=барракуде, collected=в_рп)
        return st, (r.get("ok") or r.get("error"))

    async def запись(self, **тело):
        st, r = await self.post(ENTRY, **тело)
        return st, r.get("id") or r.get("error")


async def сценарий():
    """Что отдал сервер на каждом шаге: книги месяца — на них исполняется страница."""
    Ф = {"books": {}, "now": {}, "шаги": {}}
    К, Ш, СЕЙЧАС = Ф["books"], Ф["шаги"], Ф["now"]

    # ── Числа снимка владельца: учёт с 8 декабря, семь дней подтверждены, сегодня ещё нет ──
    await база("ambar_rp_in_snap", (
        (Д6, 9000, "cash"), (Д7, 12000, "cash"), (Д8, 22000, "cash"), (Д9, 17400, "cash"), (Д10, 25072, "cash"),
        (Д10, 1900, "crypto"), (Д11, 24680, "cash"), (Д12, 21000, "cash"), (Д13, 19000, "cash"), (Д14, 12000, "cash"),
        (Д15, 5000, "cash")))
    app = web.Application(); fr.setup(app)
    async with TestClient(TestServer(app)) as cl:
        С = Сервер(cl)
        Ш["снимок: учёт с 8 декабря"] = (await С.post(START, day=Д8))[0]
        for день, б, рп in ((Д8, 11000, 8700), (Д9, 8700, 8700), (Д10, 13000, 6800), (Д11, 12500, 8700),
                            (Д12, 10500, 8700), (Д13, 9500, 8700), (Д14, 6000, 4940)):
            Ш[f"снимок: подтверждён {день}"] = await С.подтвердить(день, б, рп)
        К["снимок"] = await С.книга()

    # ── Главный сценарий: всё, из чего складывается строка дня ──
    await база("ambar_rp_in_main", (
        (Д6, 9000, "cash"), (Д7, 12000, "cash"), (Д8, 22000, "cash"), (Д9, 17400, "cash"), (Д10, 25072, "cash"),
        (Д10, 1900, "crypto"), (Д11, 24680, "cash"), (Д12, 21000, "cash"), (Д12, 3000, "crypto"), (Д13, 19000, "cash"),
        (Д14, 5000, "cash")))
    app = web.Application(); fr.setup(app)
    async with TestClient(TestServer(app)) as cl:
        С = Сервер(cl)
        # приход дня до начала учёта — такие записи остались в бою от дней до старта; ручка такой день не принимает
        await db.fin_entry_add({"_id": "до-старта", "day": Д6, "book": "in", "amount": 270, "comment": "", "who": "", "line": "",
                                "kind": "", "by": КТО, "at": datetime(2026, 12, 6, 13, 0, tzinfo=timezone.utc), "photo": False})
        Ш["учёт с 8 декабря"] = (await С.post(START, day=Д8))[0]
        К["старт"] = await С.книга()
        for день, б, рп in ((Д8, 11000, 8700), (Д9, 8700, 8700)):
            Ш[f"подтверждён {день}"] = await С.подтвердить(день, б, рп)
        # Барракуде 9-го оплачено больше её стопки (11 000 + 8 700): недостающие 2 000 — из РП
        st, r = await С.post(PAY, day=Д9, pay=21700, src="rp")
        Ш["оплата Барракуде 9-го, 2 000 из РП"] = (st, r.get("from_b"), r.get("from_np"), r.get("from_rp"))
        # 10-го в РП положено на 2 000 сверх нормы (8 800 наличными + 1 900 криптой) — долг Барракуды фонду вернулся
        for день, б, рп in ((Д10, 13000, 8800), (Д11, 12500, 8700), (Д13, 9500, 8700)):
            Ш[f"подтверждён {день}"] = await С.подтвердить(день, б, рп)
        Ш["Доп. РП+ 11-го"], приход_11 = await С.запись(day=Д11, book="in", amount=1200, comment="Продали холодильник")
        Ш["вывод крипты в наличные 12-го"], _ = await С.запись(day=Д12, book="in", amount=1000, src="crypto", fee_usdt=0, comment="вывел")
        # зарплата из наличных на руках у водителя: расход РП с pay=hands (ручка требует смены водителя)
        await db.fin_entry_add({"_id": "с-рук", "day": Д13, "book": "rp", "amount": 600, "comment": "", "who": "Тест Водитель", "line": "",
                                "kind": "salary", "pay": "hands", "src": "hands", "hands_day": Д13, "by": КТО,
                                "at": datetime(2026, 12, 13, 18, 0, tzinfo=timezone.utc), "photo": False})
        Ш["Доп. РП+ сегодня"], _ = await С.запись(day=Д15, book="in", amount=450, comment="")
        К["всё"] = await С.книга()
        Ш["подтверждён 12-го"] = await С.подтвердить(Д12, 10500, 5700)
        К["12-е подтверждено"] = await С.книга()
        st, r = await С.post(UNDO, day=Д12)
        Ш["12-е возвращено"] = (st, r.get("ok") or r.get("error"))
        К["12-е возвращено"] = await С.книга()
        st, r = await С.зови("DELETE", ENTRY, {"id": приход_11, "as": КТО})
        Ш["приход 11-го отменён"] = (st, r.get("ok") or r.get("error"))
        К["без прихода 11-го"] = await С.книга()
        К["ноябрь"] = await С.книга("2026-11")
        fr._biz_day = lambda *a, **k: "2027-01-03"
        К["декабрь из января"] = await С.книга()
        К["январь"] = await С.книга("2027-01")
    for имя in К:
        СЕЙЧАС[имя] = "2027-01" if "январ" in имя else МЕС
    return Ф


def _функция(src, имя):
    """Функция страницы целиком — по скобкам, вместе со словом async перед ней."""
    i = src.index(f"function {имя}(")
    j = src.index("{", src.index(")", i)); depth = 0
    for k in range(j, len(src)):
        depth += src[k] == "{"; depth -= src[k] == "}"
        if depth == 0:
            return ("async " if src[max(0, i - 6):i] == "async " else "") + src[i:k + 1]
    raise ValueError(имя)


JS = r'''
const fs = require('fs');
const inp = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const LUC = new Proxy({}, {get: () => '<path d="M0 0"/>'});
let NOWM = '', FB = {}, ACC_BACK = null, FINRP = 0, FOOT = '', SCROLL = '', ACTIVE = null, LOADS = 0;
const TEXT = {}, MOUNTS = [], FOCUS = [], TOAST = [], EL = {};
function fbMonthNow(){ return NOWM; }
const sp = s => String(s === undefined || s === null ? '' : s).replace(/[  ]/g, ' ');
const strip = h => sp(String(h || '').replace(/<svg[\s\S]*?<\/svg>/g, '').replace(/<[^>]+>/g, ' ')).replace(/\s+/g, ' ').trim();
const unesc = s => String(s).replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
// ── страница: узлы с id из вставленной разметки — их и находит getElementById ──
function mk(id, attrs, where){
  const el = {id, attrs, _where: where, value: attrs.value !== undefined ? unesc(attrs.value) : '', hidden: 'hidden' in attrs,
              disabled: 'disabled' in attrs, textContent: '', dataset: {}, previousElementSibling: null};
  Object.keys(attrs).forEach(k => { if(k.startsWith('data-')) el.dataset[k.slice(5)] = unesc(attrs[k]); });
  el.focus = () => { ACTIVE = el; FOCUS.push(id); };
  el.blur = () => { if(ACTIVE === el) ACTIVE = null; };
  el.querySelector = () => null; el.hasAttribute = () => false; el.setAttribute = () => {};
  return el;
}
function parse(html, where){
  Object.keys(EL).forEach(k => { if(EL[k]._where === where) delete EL[k]; });
  const re = /<([a-z0-9]+)\b([^>]*)>/g; let m;
  while((m = re.exec(html))){
    const attrs = {}; m[2].replace(/([\w-]+)(?:="([^"]*)")?/g, (_, k, v) => { attrs[k] = v === undefined ? '' : v; return ''; });
    if(attrs.id) EL[attrs.id] = mk(attrs.id, attrs, where);
  }
  if(ACTIVE && EL[ACTIVE.id] !== ACTIVE) ACTIVE = null;
}
const document = {getElementById: id => EL[id] || null, body: {}, querySelector: () => null,
  get activeElement(){ return ACTIVE || document.body; }, documentElement: {classList: {contains: () => false}}};
// оболочка страниц «Сейфа»: лента и подвал — куда страница кладёт разметку
const apFoot = html => { FOOT = html || ''; parse(FOOT, 'foot'); };
const apMount = (html, foot, o) => { MOUNTS.push({html, keep: !!(o && o.keep)}); if(!EL.apScroll) EL.apScroll = mk('apScroll', {}, 'root');
  SCROLL = html; parse(html, 'scroll'); apFoot(foot || ''); };
// прочее окружение страницы
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}};
const fbActSet = () => {}, _setText = (id, t) => { TEXT[id] = t; }, _toast = t => { TOAST.push(t); };
const accFinRP = () => { FINRP++; };
const fbBook = m => FB.months[m] || null;
const fbRepaint = () => fbPagePaint();                 // ветка общего fbRepaint для открытой страницы книги
const fbLoad = async () => { LOADS++; };
const apCrHintHtml = () => '', fbCrHint = () => {};    // карточка крипты формы «Доп. РП+» — не об этом тест
const apRpDoneHtml = () => '<i>итог записи</i>', apRpDoneBusy = () => {};
/*КУСКИ*/
const ROW = '<div class="ap-row">';
function rowsOf(html){
  return html.split(ROW).slice(1).map(part => {
    const val = part.match(/<span class="ap-value([^"]*)">([\s\S]*?)<small class="ap-unit">([^<]*)<\/small><\/span>/) || [];
    return {name: sp((part.match(/<p class="ap-name">([\s\S]*?)<\/p>/) || [])[1]), sub: sp((part.match(/<p class="ap-sub">([\s\S]*?)<\/p>/) || ['', ''])[1]),
            subs: (part.match(/<p class="ap-sub/g) || []).length, cls: (val[1] || '').trim(), amt: sp(val[2]).trim(), unit: val[3] || '',
            btn: /<button/.test(part)};
  });
}
// список по дням, как он стоит на странице: карточка с заголовком или пустое состояние
function listOf(html){
  const i = html.indexOf('<section class="ap-card"><h2 class="ap-heading">'), j = html.indexOf('<section class="ap-empty">');
  const k = i >= 0 ? i : j; if(k < 0) return '';
  return html.slice(k, html.indexOf('</section>', k) + 10);
}
function shot(){
  const html = SCROLL, list = listOf(html);
  const iMonth = html.indexOf('<div class="ap-month" data-month-bar="'), iStats = html.indexOf('<div class="ap-stats'), iList = list ? html.indexOf(list) : -1;
  return {
    title: TEXT.accTitle || '', sub: TEXT.accSub || '',
    month: sp((html.match(/<div class="ap-month" data-month-bar="[\d-]+">[\s\S]*?<span>([^<]*)<\/span>/) || [])[1]),
    nextOff: /aria-label="Следующий месяц" disabled/.test(html),
    stats: [...html.matchAll(/<div class="ap-stat"><span>([^<]*)<\/span><strong[^>]*>([^<]*)<\/strong><small>([^<]*)<\/small><\/div>/g)].map(m => [sp(m[1]), sp(m[2]), sp(m[3])]),
    statKey: (html.match(/<strong data-f="([^"]*)">/) || [])[1] || '',
    head: sp((list.match(/<h2 class="ap-heading">([^<]*)/) || [])[1]),
    rows: rowsOf(html), listRows: rowsOf(list).length,
    empty: sp((html.match(/<section class="ap-empty">(?:<svg[\s\S]*?<\/svg>)?<p>([^<]*)<\/p><\/section>/) || [])[1]),
    order: [iMonth >= 0 && iStats > iMonth, iStats >= 0 && iList > iStats],          // месяц над числами, числа над списком
    sections: (html.match(/<section\b/g) || []).length,
    form: !!EL['fbAdd-in'], formOpen: !!EL['fbAdd-in'] && !EL['fbAdd-in'].hidden, fields: ['fbSrc-in', 'fbAmt-in', 'fbCmt-in'].filter(id => EL[id]),
    acts: [...html.matchAll(/<button\b[^>]*onclick="([^"]*)"/g)].map(m => m[1]),
    words: {extra: /Доп\. РП\+/.test(strip(html)), hist: /История/.test(strip(html))},
    foot: [...FOOT.matchAll(/<button\b[^>]*onclick="([^"]*)"[^>]*>/g)].map(m => m[1]),
    footBtn: EL.apRpGo ? [EL.apRpGo.textContent, EL.apRpGo.disabled] : null,
    back: ACC_BACK === accFinRP ? 'РП' : typeof ACC_BACK === 'function' ? 'своя' : 'нет',
    state: [FB.rpPage, !!FB.rpExtra, !!FB.rpOpen, !!FB.rpDone],
    emoji: /[\u{1F300}-\u{1FAFF}☀-➿]/u.test(html + FOOT),
  };
}
function reset(months, month, now){
  NOWM = now; FB = {month, months, inSrc: '', rpPage: null};
  ACC_BACK = null; FINRP = 0; FOOT = ''; SCROLL = ''; ACTIVE = null;
  MOUNTS.length = 0; FOCUS.length = 0; TOAST.length = 0;
  Object.keys(EL).forEach(k => delete EL[k]); Object.keys(TEXT).forEach(k => delete TEXT[k]);
}
function run(b, now){
  reset({[b.month]: b}, b.month, now);
  const o = {};
  // плитка «РП+» экрана «РП»
  fbRpInPage();
  const first = SCROLL, firstList = listOf(first);
  o.in = shot(); o.in.mounts = MOUNTS.length; o.in.rowsFn = firstList === fbRpInRows(b) && first.endsWith(firstList);
  // раскрывать на «РП+» нечего
  let n = MOUNTS.length; apRpToggle(); o.toggle = [MOUNTS.length - n, !!EL['fbAdd-in'], FOOT];
  // фоновая перерисовка (книга дочиталась): то же самое, место в списке не сбрасывается
  n = MOUNTS.length; fbRpInPaint();
  o.repaint = {mounts: MOUNTS.length - n, keep: (MOUNTS[MOUNTS.length - 1] || {}).keep, same: SCROLL === first, foot: FOOT};
  // кнопка «История» под плиткой «РП+»
  fbRpInHist();
  o.hist = shot(); o.hist.listSame = listOf(SCROLL) === firstList;
  // плитка «Доп РП+»
  fbRpExtra();
  o.extra = shot(); o.extra.focus = FOCUS[FOCUS.length - 1] || '';
  // и снова плитка «РП+» — после «Доп. РП+»
  fbRpInPage();
  const again = shot();
  o.again = {same: SCROLL === first, form: again.form, foot: again.foot, title: again.title, state: again.state, back: again.back};
  return o;
}
async function monthWalk(dec, other){
  reset({[dec.month]: dec, [other.month]: other}, dec.month, dec.month);
  fbRpInPage();
  const first = SCROLL, o = {};
  let n = MOUNTS.length; await fbMonthStep(-1);
  o.prev = shot(); o.prev.mounts = MOUNTS.length - n; o.prev.keep = (MOUNTS[MOUNTS.length - 1] || {}).keep; o.prev.fbMonth = FB.month;
  n = MOUNTS.length; await fbMonthStep(1);
  o.next = {same: SCROLL === first, sub: TEXT.accSub, title: TEXT.accTitle, mounts: MOUNTS.length - n, fbMonth: FB.month};
  n = MOUNTS.length; await fbMonthStep(1);
  o.stop = {mounts: MOUNTS.length - n, fbMonth: FB.month, loads: LOADS};
  return o;
}
(async () => {
  const out = {books: {}};
  for(const key of Object.keys(inp.books)){
    try{ out.books[key] = run(inp.books[key], inp.now[key]); }
    catch(e){ out.books[key] = {err: String(e && e.stack || e).slice(0, 500)}; }
  }
  try{ out.walk = await monthWalk(inp.books[inp.walk[0]], inp.books[inp.walk[1]]); }
  catch(e){ out.walk = {err: String(e && e.stack || e).slice(0, 500)}; }
  process.stdout.write(JSON.stringify(out));
})();
'''

ФУНКЦИИ = ("escS", "luc", "pluralize", "fbFmt", "fbFmtN", "fbDayT", "fbAtT", "_hmDubai", "fbMonthT", "fbMonthAdd", "fbMonthStep",
           "fbMonthOn", "fbMonthSay", "fbMonthWait", "fbMonthBack",
           "fbPagePaint", "fbAmt", "fbTxt", "fbAddToggle", "apAmt", "apStat", "apMonth", "apEmpty", "apRow",
           "fbRpInPage", "fbRpInHist", "fbRpExtra", "fbRpExtraHist", "fbRpInPaint", "apRpToggle", "apRpSync", "apRpStepOf",
           "apRpStep", "apRpFormGet", "apRpExtraForm", "fbRpInHtml", "fbRpInRows", "fbRpExtraRows")
ПРОГУЛКА = ("всё", "ноябрь")


def страница(данные, src=None):
    """Функции страницы на книгах сервера. Отдаёт (что вышло, текст страницы)."""
    src = src if src is not None else open(СТРАНИЦА, encoding="utf-8").read()
    try:
        пост = [re.search(r"^const MONTHS_GEN = \[[\s\S]*?\];", src, re.M).group(0),
                re.search(r"^const MONTHS_RU = \[.*?\];", src, re.M).group(0)]
        js = JS.replace("/*КУСКИ*/", "\n".join(пост) + "\n" + "\n".join(_функция(src, f) for f in ФУНКЦИИ))
    except (ValueError, AttributeError) as e:
        eq("куски страницы найдены", repr(e), "")
        return None, src
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "t.js"), "w", encoding="utf-8").write(js)
        json.dump({"books": данные["books"], "now": данные["now"], "walk": ПРОГУЛКА},
                  open(os.path.join(tmp, "c.json"), "w", encoding="utf-8"), default=str)
        r = subprocess.run(["node", os.path.join(tmp, "t.js"), os.path.join(tmp, "c.json")], capture_output=True, text=True)
    if r.returncode:
        eq("страница исполнилась", r.stderr[-600:], "")
        return None, src
    return json.loads(r.stdout), src


def упала(r):
    """Страница не исполнилась или хоть один проход по ней оборвался ошибкой."""
    return r is None or bool((r.get("walk") or {}).get("err")) or any((v or {}).get("err") for v in (r.get("books") or {}).values())


# ── Ожидаемое — вторым счётом, руками ────────────────────────────────────────
ЗЕЛ, СЕР = "ap-good", "ap-muted"
def числа(отложено, дней, слово, среднее):
    return [["Отложено", отложено, "AED"], ["Дней", дней, слово], ["В среднем", среднее, "в день"]]

# Снимок владельца: 8 700 × 6 + 4 940 = 57 140 за семь подтверждённых дней, в среднем 8 162,86 → 8 163;
# 10-го из 8 700 — 6 800 наличными и 1 900 криптой; сегодня (15-го) выручка 5 000 ещё не распределена:
# Барракуде предложено 2 500, в РП — оставшиеся 2 500.
СНИМОК = [("15 декабря", "ждёт подтверждения: 2 500", "0", СЕР), ("14 декабря", "", "4 940", ЗЕЛ), ("13 декабря", "", "8 700", ЗЕЛ),
          ("12 декабря", "", "8 700", ЗЕЛ), ("11 декабря", "", "8 700", ЗЕЛ), ("10 декабря", "криптой 1 900", "8 700", ЗЕЛ),
          ("9 декабря", "", "8 700", ЗЕЛ), ("8 декабря", "", "8 700", ЗЕЛ)]
# Учёт начат, ничего не подтверждено: в РП легла только крипта по заказам (3 000 и 1 900). Предложение в РП —
# норма 8 700 минус крипта дня, но не больше того, что осталось после Барракуды (половина выручки вверх до 500):
# 9-го 17 400 − 9 000 = 8 400, 14-го 5 000 − 2 500 = 2 500.
СТАРТ = [("14 декабря", "ждёт подтверждения: 2 500", "0", СЕР), ("13 декабря", "ждёт подтверждения: 8 700", "0", СЕР),
         ("12 декабря", "ждёт подтверждения: 5 700 · криптой 3 000", "3 000", ЗЕЛ), ("11 декабря", "ждёт подтверждения: 8 700", "0", СЕР),
         ("10 декабря", "ждёт подтверждения: 6 800 · криптой 1 900", "1 900", ЗЕЛ), ("9 декабря", "ждёт подтверждения: 8 400", "0", СЕР),
         ("8 декабря", "ждёт подтверждения: 8 700", "0", СЕР)]
# Всё вместе: 8-го 8 700; 9-го 8 700; 10-го 8 800 + 1 900 криптой (из них 2 000 сверх нормы — возврат за
# Барракуду); 11-го 8 700 + приход 1 200; 12-го день не подтверждён — крипта 3 000, вывод крипты в наличные
# 1 000 приходом не считается; 13-го 8 700 + 600 зарплаты с рук водителя; 14-го ждёт; 15-го приход 450.
# 8 700 + 8 700 + 10 700 + 9 900 + 3 000 + 9 300 + 0 + 450 = 50 750; дней с приходом 7 (без 14-го): 7 250.
def всё(двенадцатое=("ждёт подтверждения: 5 700 · криптой 3 000 · приход 1 000 · из них перекладка 1 000", "3 000"),
        одиннадцатое=("приход 1 200", "9 900")):
    return [("15 декабря", "приход 450", "450", ЗЕЛ), ("14 декабря", "ждёт подтверждения: 2 500", "0", СЕР),
            ("13 декабря", "зарплата с рук водителя 600", "9 300", ЗЕЛ), ("12 декабря", *двенадцатое, ЗЕЛ),
            ("11 декабря", *одиннадцатое, ЗЕЛ), ("10 декабря", "криптой 1 900 · возврат за Барракуду 2 000", "10 700", ЗЕЛ),
            ("9 декабря", "", "8 700", ЗЕЛ), ("8 декабря", "", "8 700", ЗЕЛ)]
БЕЗ_ПРИХОДА = всё(одиннадцатое=("", "8 700"))
НОЛЬ = числа("0", "0", "дней", "0")
ПУСТО = "В этом месяце в РП ещё не откладывали"

# имя книги: (месяц словами, числа месяца, строки сверху вниз, «Отложено» своим счётом, стрелка «следующий месяц» заперта)
ЖДЁМ = {
    "снимок": ("Декабрь 2026", числа("57 140", "7", "дней", "8 163"), СНИМОК, 57140.0, True),
    "старт": ("Декабрь 2026", числа("4 900", "2", "дня", "2 450"), СТАРТ, 4900.0, True),
    "всё": ("Декабрь 2026", числа("50 750", "7", "дней", "7 250"), всё(), 50750.0, True),
    # 12-е подтверждено с 5 700 в РП: 50 750 + 5 700 = 56 450, дней по-прежнему 7 → 8 064
    "12-е подтверждено": ("Декабрь 2026", числа("56 450", "7", "дней", "8 064"),
                          всё(двенадцатое=("криптой 3 000 · приход 1 000 · из них перекладка 1 000", "8 700")), 56450.0, True),
    "12-е возвращено": ("Декабрь 2026", числа("50 750", "7", "дней", "7 250"), всё(), 50750.0, True),
    # приход 1 200 отменён: 50 750 − 1 200 = 49 550 → 7 079
    "без прихода 11-го": ("Декабрь 2026", числа("49 550", "7", "дней", "7 079"), БЕЗ_ПРИХОДА, 49550.0, True),
    "ноябрь": ("Ноябрь 2026", НОЛЬ, [], 0.0, False),
    "декабрь из января": ("Декабрь 2026", числа("49 550", "7", "дней", "7 079"), БЕЗ_ПРИХОДА, 49550.0, False),
    "январь": ("Январь 2027", НОЛЬ, [], 0.0, True),
}
ШАГИ = {
    "снимок: учёт с 8 декабря": 200, **{f"снимок: подтверждён {d}": (200, True) for d in (Д8, Д9, Д10, Д11, Д12, Д13, Д14)},
    "учёт с 8 декабря": 200, **{f"подтверждён {d}": (200, True) for d in (Д8, Д9, Д10, Д11, Д13)},
    "оплата Барракуде 9-го, 2 000 из РП": (200, 19700, 0, 2000),
    "Доп. РП+ 11-го": 200, "вывод крипты в наличные 12-го": 200, "Доп. РП+ сегодня": 200,
    "подтверждён 12-го": (200, True), "12-е возвращено": (200, True), "приход 11-го отменён": (200, True),
}
СТРЕЛКИ = ["fbMonthStep(-1)", "fbMonthStep(1)"]


def число(amt):
    return float(str(amt).replace(" ", "").replace("−", "-") or 0)


def сверка_книги(имя, r, b):
    месяц, stats, строки, отложено, заперта = ЖДЁМ[имя]
    if r.get("err"):
        eq(f"«{имя}»: страница исполнилась", r["err"], "")
        return
    A, H, X = r["in"], r["hist"], r["extra"]
    eq(f"«{имя}»: «РП+» — заголовок, месяц и три числа месяца",
       (A["title"], A["sub"], A["month"], A["stats"], A["statKey"]), ("РП+", месяц, месяц, stats, "safe.rp_in"))
    eq(f"«{имя}»: под числами — список по дням сверху вниз: день, из чего, сколько, цвет",
       [(x["name"], x["sub"], x["amt"], x["cls"]) for x in A["rows"]], строки)
    eq(f"«{имя}»: строки в сумме — «Отложено», оно же число сервера и свой счёт",
       (n2(sum(число(x["amt"]) for x in A["rows"])), n2(b["safe"]["rp_in"])), (отложено, отложено))
    eq(f"«{имя}»: список — карточка «По дням» под карточкой чисел, пустой месяц — словами",
       (A["head"], A["empty"], A["order"], A["sections"], A["listRows"]),
       ("По дням" if строки else "", "" if строки else ПУСТО, [True, True], 2, len(строки)))
    eq(f"«{имя}»: у каждой строки валюта и не больше одной подписи, строки не нажимаются, эмодзи нет",
       ({x["unit"] for x in A["rows"]} - {"AED"}, [x["subs"] for x in A["rows"] if x["subs"] > 1], [x["btn"] for x in A["rows"] if x["btn"]], A["emoji"]),
       (set(), [], [], False))
    eq(f"«{имя}»: строки «Доп. РП+» и формы на «РП+» нет, кнопки «История РП+» нет — из кнопок только стрелки месяца",
       (A["form"], A["fields"], A["words"], A["acts"]), (False, [], {"extra": False, "hist": False}, СТРЕЛКИ))
    eq(f"«{имя}»: подвала на «РП+» нет, стрелка назад — на «РП», страница вставлена один раз",
       (A["foot"], A["footBtn"], A["back"], A["mounts"], A["state"]), ([], None, "РП", 1, ["in", False, False, False]))
    eq(f"«{имя}»: стрелка «следующий месяц» заперта только на текущем месяце", A["nextOff"], заперта)
    eq(f"«{имя}»: список на «РП+» — тот же, что на странице «История РП+», и стоит в конце страницы",
       (A["rowsFn"], H["listSame"], [(x["name"], x["sub"], x["amt"], x["cls"]) for x in H["rows"]] == строки), (True, True, True))
    eq(f"«{имя}»: раскрывать на «РП+» нечего — формы и подвала не появляется", r["toggle"], [0, False, ""])
    eq(f"«{имя}»: фоновая перерисовка «РП+» — та же страница, место в списке не сбрасывается, подвала нет",
       (r["repaint"]["mounts"], r["repaint"]["keep"], r["repaint"]["same"], r["repaint"]["foot"]), (1, True, True, ""))
    eq(f"«{имя}»: страница «История РП+» прежняя — месяц и список, чисел месяца и кнопок нет",
       (H["title"], H["sub"], H["month"], H["stats"], H["acts"], H["foot"], H["back"], H["form"]),
       ("История РП+", месяц, месяц, [], СТРЕЛКИ, [], "РП", False))
    eq(f"«{имя}»: страница «Доп. РП+» прежняя — те же числа месяца, раскрытая форма с курсором в сумме и «История Доп. РП+»",
       (X["title"], X["stats"], X["formOpen"], X["fields"], X["acts"], X["focus"], X["back"], X["state"]),
       ("Доп. РП+", stats, True, ["fbSrc-in", "fbAmt-in", "fbCmt-in"], СТРЕЛКИ + ["apRpToggle()", "fbRpExtraHist('form')"], "fbAmt-in", "РП",
        ["in", True, True, False]))
    eq(f"«{имя}»: на «Доп. РП+» списка по дням нет, в подвале одна кнопка — без суммы «Далее», заперта",
       (X["rows"], X["head"], X["empty"], X["foot"], X["footBtn"]), ([], "", "", ["apRpGo()"], ["Далее", True]))
    eq(f"«{имя}»: после «Доп. РП+» плитка «РП+» открывает ту же страницу со списком — без формы и подвала",
       (r["again"]["same"], r["again"]["form"], r["again"]["foot"], r["again"]["title"], r["again"]["state"], r["again"]["back"]),
       (True, False, [], "РП+", ["in", False, False, False], "РП"))


def сверка(r, src, данные):
    К, Р = данные["books"], r.get("books") or {}
    раздел("── А. Числа снимка владельца: «Отложено 57 140 · Дней 7 · В среднем 8 163» ───────")
    сн = Р.get("снимок") or {}
    eq("под числами снимка владельца теперь сразу дни: сегодняшний, что ждёт подтверждения, и семь подтверждённых",
       ((сн.get("in") or {}).get("stats"), [x["name"] for x in (сн.get("in") or {}).get("rows") or []]),
       (числа("57 140", "7", "дней", "8 163"), [x[0] for x in СНИМОК]))
    сверка_книги("снимок", сн, К["снимок"])

    раздел("── Б. Что принял сервер ────────────────────────────────────────────────────")
    eq("каждый шаг сценария принят ручкой",
       {k: v if isinstance(v, int) else v[0] if isinstance(ШАГИ.get(k), int) else tuple(v) for k, v in данные["шаги"].items()}, ШАГИ)
    дни = {d["day"]: d for d in К["всё"]["days"]}
    eq("приход дня до начала учёта (6 декабря, 270) сервер в РП не кладёт — дня в списке нет",
       (bool(дни[Д6]["before"]), n2(дни[Д6]["extra_rp"]), [i["amount"] for i in дни[Д6].get("ins") or []]), (True, 0.0, [270]))
    eq("сервер: 9-го из РП ушло Барракуде 2 000, 10-го вернулось 2 000; 12-го перекладка 1 000; 13-го с рук 600",
       (n2(дни[Д9]["pay_rp"]), n2(дни[Д10]["rp_back"]), n2(дни[Д12]["cr_cash"]), n2(дни[Д13]["expenses_hands_sum"])), (2000.0, 2000.0, 1000.0, 600.0))

    раздел("── В. Учёт начат, дни ждут подтверждения ───────────────────────────────────")
    сверка_книги("старт", Р.get("старт") or {}, К["старт"])

    раздел("── Г. Всё, из чего складывается строка дня ─────────────────────────────────")
    сверка_книги("всё", Р.get("всё") or {}, К["всё"])

    раздел("── Д. Книга меняется — список следует за ней ───────────────────────────────")
    for имя in ("12-е подтверждено", "12-е возвращено", "без прихода 11-го"):
        сверка_книги(имя, Р.get(имя) or {}, К[имя])

    раздел("── Е. Другие месяцы ────────────────────────────────────────────────────────")
    for имя in ("ноябрь", "декабрь из января", "январь"):
        сверка_книги(имя, Р.get(имя) or {}, К[имя])

    раздел("── Ж. Стрелки месяца на странице «РП+» ─────────────────────────────────────")
    w = r.get("walk") or {}
    if w.get("err"):
        eq("проход по месяцам исполнился", w["err"], "")
    else:
        p = w.get("prev") or {}
        eq("месяц назад: та же страница «РП+» за ноябрь — нули и «ещё не откладывали», формы и подвала нет",
           (p.get("title"), p.get("sub"), p.get("month"), p.get("stats"), p.get("rows"), p.get("empty"), p.get("form"), p.get("foot"), p.get("fbMonth")),
           ("РП+", "Ноябрь 2026", "Ноябрь 2026", НОЛЬ, [], ПУСТО, False, [], "2026-11"))
        eq("месяц назад: страница вставлена один раз, на месте (без прыжка наверх), стрелка вперёд открыта",
           (p.get("mounts"), p.get("keep"), p.get("nextOff")), (1, True, False))
        eq("месяц вперёд: снова декабрь, страница та же, что при входе",
           ((w.get("next") or {}).get("same"), (w.get("next") or {}).get("sub"), (w.get("next") or {}).get("title"),
            (w.get("next") or {}).get("mounts"), (w.get("next") or {}).get("fbMonth")), (True, "Декабрь 2026", "РП+", 1, "2026-12"))
        eq("дальше текущего месяца стрелка не ведёт: ничего не перерисовано, книга не запрошена",
           ((w.get("stop") or {}).get("mounts"), (w.get("stop") or {}).get("fbMonth"), (w.get("stop") or {}).get("loads")), (0, "2026-12", 0))

    раздел("── З. По тексту страницы ───────────────────────────────────────────────────")
    eq("функции страницы «РП+» объявлены по одному разу",
       [len(re.findall(rf"^(?:async )?function {f}\(", src, re.M)) for f in ("fbRpInPage", "fbRpInHtml", "fbRpInRows", "fbRpInPaint", "fbRpInHist", "fbRpExtra", "fbRpExtraHist")],
       [1] * 7)
    eq("экран «РП»: плитка «РП+» открывает «РП+», плитка «Доп РП+» — «Доп. РП+», под каждой своя «История»",
       (src.count('onclick="fbRpInPage()"><span class="ap-rp-tile-label">РП+ '), src.count("${hist('fbRpInHist()', 'История РП+')}"),
        src.count('onclick="fbRpExtra()"><span class="ap-rp-tile-label">Доп РП+ '), src.count("${hist('fbRpExtraHist()', 'История Доп. РП+')}")),
       (1, 1, 1, 1))
    eq("в разметке страницы «РП+» кнопки «История РП+» больше нет",
       [w_ for w_ in ("fbRpInHist()", "История РП+") if w_ in re.sub(r"^\s*//.*$", "", _функция(src, "fbRpInHtml"), flags=re.M)], [])


# ── Порчи: каждое испорченное правило страницы пункты обязаны поймать ───────────
# Порча обязана оставлять страницу исполнимой: оборвавшийся проход — не поимка.
_СПИСОК = "if(!FB.rpExtra) return `${stats}\n  ${fbRpInRows(b)}`;"
_РЯДЫ = "if(!rows.length) return apEmpty('calendar-days', 'В этом месяце в РП ещё не откладывали');\n  return `<section class=\"ap-card\"><h2 class=\"ap-heading\">По дням</h2>"
ПОРЧИ = (
    ("списка на «РП+» нет — одни числа месяца", _СПИСОК, "if(!FB.rpExtra) return `${stats}`;"),
    ("на «РП+» вместо списка — кнопка «История РП+», как раньше", _СПИСОК,
     "if(!FB.rpExtra) return `${stats}\n  <button type=\"button\" class=\"ap-button\" onclick=\"fbRpInHist()\">${luc('history')}<span>История РП+</span>${luc('chevron-right')}</button>`;"),
    ("под списком на «РП+» осталась кнопка «История РП+»", _СПИСОК,
     "if(!FB.rpExtra) return `${stats}\n  ${fbRpInRows(b)}<button type=\"button\" class=\"ap-button\" onclick=\"fbRpInHist()\">${luc('history')}<span>История РП+</span>${luc('chevron-right')}</button>`;"),
    ("на «РП+» вернулась строка «Доп. РП+» с формой", "if(!FB.rpExtra) return `${stats}", "if(false) return `${stats}"),
    ("список — над числами месяца", _СПИСОК, "if(!FB.rpExtra) return `${fbRpInRows(b)}\n  ${stats}`;"),
    ("на «РП+» — записи «Доп. РП+», а не дни", _СПИСОК, "if(!FB.rpExtra) return `${stats}\n  ${fbRpExtraRows(b)}`;"),
    ("список по дням встал и на страницу «Доп. РП+»", "if(!FB.rpExtra) return `${stats}\n  ${fbRpInRows(b)}`;\n",
     "if(!FB.rpExtra) return `${stats}\n  ${fbRpInRows(b)}`;\n  if(FB.rpExtra) return `${stats}\n  ${fbRpInRows(b)}<div id=\"fbAdd-in\" data-month=\"${b.month}\">${apRpExtraForm(b.today)}</div>`;\n"),
    ("после «Доп. РП+» страница «РП+» остаётся с формой", "if(FB.rpPage === 'in') FB.rpExtra = mode === 'extra';", "if(mode === 'extra') FB.rpExtra = true;"),
    ("плитка «Доп РП+» открывает страницу без формы", "if(FB.rpPage === 'in') FB.rpExtra = mode === 'extra';", "if(FB.rpPage === 'in') FB.rpExtra = false;"),
    ("заголовок «РП+» — «История РП+»", "FB.rpExtra ? 'Доп. РП+' : 'РП+'", "FB.rpExtra ? 'Доп. РП+' : 'История РП+'"),
    ("стрелка назад с «РП+» ведёт не на «РП»", ": accFinRP;\n  if(mode === 'extra' && !o.quiet)", ": fbRpInHist;\n  if(mode === 'extra' && !o.quiet)"),
    ("на «РП+» остался подвал с кнопкой «Внести»", "const f = document.getElementById('fbAdd-in'); if(!f){ apFoot(''); return; }",
     "const f = document.getElementById('fbAdd-in'); if(!f){ apFoot('<button type=\"button\" class=\"ap-button ap-primary\" id=\"apRpGo\" onclick=\"apRpGo()\">Внести</button>'); return; }"),
    ("фоновая перерисовка сбрасывает место в списке", "apMount(fbRpInHtml(b), '', {keep: !FB.rpDone});", "apMount(fbRpInHtml(b), '', {});"),
    ("фоновая перерисовка страницу «РП+» не трогает", "if(f) FB.rpOpen = open;                           // после записи форма уже закрыта",
     "if(!f && FB.rpPage === 'in') return;"),
    ("смена месяца страницу «РП+» не перерисовывает", "else if(FB.rpPage) fbRpInPaint();", "else if(FB.rpPage === 'hist') fbRpInPaint();"),
    ("страница «История РП+» осталась без списка", "if(FB.rpPage === 'hist') return `${apMonth(b.month)}${fbRpInRows(b)}`;", "if(FB.rpPage === 'hist') return `${apMonth(b.month)}`;"),
    ("день, что ждёт подтверждения, идёт в сумму строки", "const col = d.ok ? (d.collected || 0) : 0, cr = d.cr_in || 0,", "const col = (d.collected || 0), cr = d.cr_in || 0,"),
    ("крипта дня в сумму строки не идёт", "sum = col + cr + (d.extra_rp || 0)", "sum = col + (d.extra_rp || 0)"),
    ("перекладка крипты в наличные считается приходом", "- (d.cr_cash || 0) + (d.expenses_hands_sum || 0);", "+ (d.expenses_hands_sum || 0);"),
    ("зарплата с рук водителя в сумму строки не идёт", "- (d.cr_cash || 0) + (d.expenses_hands_sum || 0);", "- (d.cr_cash || 0);"),
    ("приход «Доп. РП+» в сумму строки не идёт", "sum = col + cr + (d.extra_rp || 0)", "sum = col + cr"),
    ("старые дни сверху", "> 0).reverse();", "> 0);"),
    ("в списке все дни месяца, и без прихода", ".filter(d => !d.future && ((d.collected || 0) + (d.cr_in || 0) + (d.extra_rp || 0) + (d.expenses_hands_sum || 0)) > 0).reverse();",
     ".filter(d => !d.future).reverse();"),
    ("день с одной зарплатой с рук или одним приходом из списка выпал", "+ (d.extra_rp || 0) + (d.expenses_hands_sum || 0)) > 0).reverse();", ") > 0).reverse();"),
    ("подписи «ждёт подтверждения» нет", "if(ждёт) parts.push(", "if(false) parts.push("),
    ("подписи «криптой» нет", "if(cr) parts.push(", "if(false) parts.push("),
    ("подписи «возврат за Барракуду» нет", "if(d.ok && d.rp_back) parts.push(", "if(false) parts.push("),
    ("подписи «зарплата с рук водителя» нет", "if(d.expenses_hands_sum) parts.push(", "if(false) parts.push("),
    ("подписи «приход» нет", "if(d.extra_rp) parts.push(", "if(false) parts.push("),
    ("перекладка в подписи не названа", "${d.cr_cash ? ` · из них перекладка ${fbFmt(d.cr_cash)}` : ''}", ""),
    ("день, что ждёт подтверждения, — зелёным, как пришедший", "cls: sum && (!ждёт || cr) ? 'ap-good' : 'ap-muted'", "cls: 'ap-good'"),
    ("все дни серым", "cls: sum && (!ждёт || cr) ? 'ap-good' : 'ap-muted'", "cls: 'ap-muted'"),
    ("день — числом, а не словами", "apRow(escS(fbDayT(d.day)), sum,", "apRow(escS(d.day), sum,"),
    ("заголовок списка — не «По дням»", _РЯДЫ, _РЯДЫ.replace("По дням</h2>", "История РП+</h2>")),
    ("пустой месяц — пустое место без слов", "if(!rows.length) return apEmpty('calendar-days', 'В этом месяце в РП ещё не откладывали');", "if(!rows.length) return '';"),
    ("«Отложено» — не число сервера, а остаток РП", "apStat('Отложено', s.rp_in, 'AED', 'safe.rp_in')", "apStat('Отложено', s.rp, 'AED', 'safe.rp_in')"),
    ("«Дней» считает и дни, что ждут подтверждения",
     "((d.ok ? (d.collected || 0) : 0) + (d.cr_in || 0) + (d.extra_rp || 0) - (d.cr_cash || 0)) > 0.005).length;",
     "((d.collected || 0) + (d.cr_in || 0) + (d.extra_rp || 0) - (d.cr_cash || 0)) > 0.005).length;"),
    ("«В среднем» делится на тридцать, а не на дни с приходом", "n ? Math.round((s.rp_in || 0) / n) : 0", "Math.round((s.rp_in || 0) / 30)"),
    ("плитка «РП+» экрана «РП» открывает страницу истории", 'onclick="fbRpInPage()"><span class="ap-rp-tile-label">РП+ ',
     'onclick="fbRpInHist()"><span class="ap-rp-tile-label">РП+ '),
    ("с экрана «РП» ушла кнопка «История» под плиткой «РП+»", "${hist('fbRpInHist()', 'История РП+')}", ""),
    ("плитка «Доп РП+» экрана «РП» открывает «РП+»", 'onclick="fbRpExtra()"><span class="ap-rp-tile-label">Доп РП+ ',
     'onclick="fbRpInPage()"><span class="ap-rp-tile-label">Доп РП+ '),
)


def порчи(данные):
    раздел("── И. Испорченное правило страницы пункты ловят ─────────────────────────────")
    чистая = open(СТРАНИЦА, encoding="utf-8").read()
    for имя, a, b in ПОРЧИ:
        if чистая.count(a) != 1:
            eq(f"образец порчи встречается на странице один раз: {имя}", чистая.count(a), 1)
            continue
        до = len(FAIL)
        ТИХО[0] = True
        try:
            r, src = страница(данные, чистая.replace(a, b))
            цела = not упала(r)
            if цела:
                сверка(r, src, данные)
            поймано = len(FAIL) - до
        finally:
            del FAIL[до:]
            ТИХО[0] = False
        if not цела:
            eq(f"порча оставляет страницу исполнимой (оборванный проход — не поимка): {имя}", "оборвалась", "исполнилась")
            continue
        eq(f"пойман ({поймано}): {имя}", поймано > 0, True)


async def main():
    данные = await сценарий()
    r, src = страница(данные)
    if r:
        сверка(r, src, данные)
    if not FAIL and "--без-порч" not in sys.argv:
        порчи(данные)
    elif FAIL:
        print("── И. порчи не гонялись: сценарий не прошёл ──")
    print(f"\n{'ВСЁ СОШЛОСЬ' if not FAIL else 'ПРОВАЛЫ (' + str(len(FAIL)) + '): ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
