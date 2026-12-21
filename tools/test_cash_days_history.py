"""«История выручки» — одна история сбора и распределения по дням, и пометка
о последнем отчёте в «Кошельке».

Владелец, 19 дек 2026: «Нужно пофиксить историю сбора и историю
распределения. Сейчас это две раздельные истории, поэтому неудобно, когда,
допустим, нечего распределять, и в историю распределения, соответственно, я
тоже не могу зайти. Поэтому придумай, как хитро их объединить в одну историю,
и сделай все красиво»; «Сделай понятнее, интуитивно понятно, сразу прозрачно
историю сбора и распределения, чтобы там информацию можно было посмотреть. Не
дожидаясь, пока что-то нужно будет распределять»; и следом: «сделай еще где
то в кошельке пометку когда был загружен посдений отчет чтобы было видно».

Исполняется настоящее. Сервер — ручки STAR на базе в памяти (mongomock):
checklist/mark («Получил», «Забрать за день», «Получил» при идущей смене),
cash-round/back, cash-round/days, finance/book/day/ok, book/day («Собрал по
факту»), book/day/undo, finance/book, wallet. Страница — функции «Истории
выручки» и пометки «Кошелька» из owner/index.html в node на малом DOM; её
запросы идут через owner/api.js страницы в те же настоящие ручки (fetch на
порт тестового сервера).

Ожидаемое — вторым счётом: заказы, что тест положил (выручка района — его
наличные заказы, чаевые — их чай), нажатия журнала сбора, книга месяца
(GET finance/book), отчёты кошелька, что тест записал.

А — сервер, история по дням: дни с начала учёта, новые первыми, день без
выручки не идёт; районы дня — получено / ждём / смена идёт, когда и кто,
страница и дни нажатия (press: «Получил» целиком — все его дни; «забрать за
день» — свой; «Получил» при идущей смене — все его дни); вернули — когда и
кто; итоги дня без районов на смене; распределение — подтверждено (раскладка,
крипта дня, когда и кто), ждём выручку (кого), не распределено (и кто
вернул), откуда выручка (по приложению / по факту); без входа — 401.
Б — страница: «История выручки» с любого этапа; пока едет — серые карточки;
список — день карточкой: число и месяц, «Сегодня» / «Вчера» / день недели,
«Собрано N из M» (недобор выделен) или «Смена идёт», выручка дня (книги, пока
смены не идут) и одно слово о распределении; страница дня — «Сбор» районами и
«Распределение»; назад — ровно на шаг (день → список на то же место → этап,
откуда открыли); «Вернуть» распределение — вопрос, запрос в ручку, день снова
«Не распределено», книга и значок вкладки перечитаны; возврат, который уже
сделали с другого устройства, — «Возвращать уже нечего», история перечитана;
сбой загрузки и повтор; пустая история.
В — «Вернуть выручку» целиком: нажатие «Получил» — все его дни, «за день» —
только свой.
Г — «Кошелёк»: когда загружен последний отчёт (UTC), ждёт ли чек-лист новый —
мимо полуминутного кэша; без входа — 401; на экране — «отчёт загружен
сегодня / вчера / <дата> в ЧЧ:ММ», красным, когда ждём; отчётов не было —
«отчёт ещё не загружали».
Д — чуткость: нарочно испорченные правила сервера и страницы; поймана —
только провалом пункта.

Имена выдуманные, районы настоящие. Тест ничего никуда не шлёт: ключи ботов и
адрес базы обнуляются до загрузки кода.

    python3 tools/test_cash_days_history.py
    python3 tools/test_cash_days_history.py --без-порч
    AMBAR_PAGE=/путь/к/другой/owner/index.html python3 tools/test_cash_days_history.py
"""
import asyncio, inspect, json, os, re, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from datetime import date, datetime, timedelta, timezone            # noqa: E402
from zoneinfo import ZoneInfo                                         # noqa: E402
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, owner_routes as own, finance_routes as fr, owner_auth      # noqa: E402
import backdate, bizday, rates, tron, wallet_routes as wr             # noqa: E402
import config_staff as staff, crypto_book as cb, fin_start, pay_notify   # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
API_JS = os.path.join(ROOT, "owner", "api.js")
DUBAI = ZoneInfo("Asia/Dubai")
FAIL, ВСЕГО, ТИХО = [], [0], [False]


def eq(имя, дали, ждём):
    ок = дали == ждём
    ВСЕГО[0] += 1
    if not ТИХО[0]:
        print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"), flush=True)
    if not ок:
        FAIL.append(имя)


def шапка(t):
    if not ТИХО[0]:
        print(t, flush=True)


# ── окружение: вход, тишина, без сети ────────────────────────────────────────
owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
owner_auth.install_alerter(None)


async def _молча(*a, **k):
    return None


async def _курс(*a, **k):
    return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.67}]}


async def _old():
    return []


async def _bal(a):
    return {"usdt": 0.0, "trx": 0.0, "unknown": False}


async def _tr(a, limit=200, pages=6, min_ts=0):
    return []


backdate.notify = _молча
pay_notify.tell_safe = _молча
rates.get_rates = _курс
wr.TRON_RECEIVE_ADDRESS = "TTestWallet00000000000000000000009"
wr.old_addresses = _old
tron.get_balance, tron.get_transfers = _bal, _tr
staff.drivers = lambda *a, **k: []
staff.all_drivers = lambda *a, **k: []
staff.sync = _молча
staff.DISPLAY_NAMES[1] = "Старший"

TODAY = fr._biz_day()
D = lambda k: (date.fromisoformat(TODAY) - timedelta(days=k)).isoformat()
B1, B2, B3, B4, B5 = "jvc", "bbay", "silicon", "alguses", "tecom"
КОД, ИМЯ = own.OFFICE_CODES, own.OFFICE_NAMES
# (дней назад, район, наличными, чаевые) — заказы, что лягут в базу; чай сидит в цене бутылки: выручка района —
# наличные без чая (владелец, 19 сен 2026: «две пачки — выручка и чай»)
ЗАКАЗЫ = [(6, B3, 4200, 50), (6, B4, 3800, 0), (5, B4, 5100, 80), (4, B3, 2600, 0), (4, B2, 1900, 0), (4, B5, 3300, 30),
          (3, B1, 700, 0), (3, B3, 2750, 0), (3, B4, 4460, 40), (1, B1, 1500, 0), (1, B2, 2150, 0), (1, B3, 3020, 20),
          (1, B4, 2880, 0), (0, B4, 1640, 0), (0, B1, 1200, 0)]
КРИПТА = [(3, B4, 1900)]                      # оплачено криптой — в выручку района не идёт, идёт в крипту дня
ИДУТ = (B1, B5)                               # смена сегодня идёт
MARK, BACK, DAYS, BOOK = ("/api/owner/checklist/mark", "/api/owner/cash-round/back", "/api/owner/cash-round/days",
                          "/api/owner/finance/book")
OK, DAYF, UNDO, WAL = ("/api/owner/finance/book/day/ok", "/api/owner/finance/book/day", "/api/owner/finance/book/day/undo",
                       "/api/owner/wallet")


def fmt(v):
    """Как сумма стоит на экране: «8 000», «−80»."""
    return ("−" if v < 0 else "") + f"{abs(int(round(v))):,}".replace(",", " ")


RU_MON = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
RH_MON = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]
WD = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]


def день_т(d):
    x = date.fromisoformat(d)
    return f"{x.day} {RU_MON[x.month - 1]}"


def когда(iso):
    """«18 декабря · 05:02» — момент по Дубаю, как crHistWhen."""
    if not iso:
        return ""
    t = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    t = t.astimezone(DUBAI)
    return f"{t.day} {RU_MON[t.month - 1]} · {t:%H:%M}"


def wd(d):
    if d == TODAY:
        return "Сегодня"
    if d == D(1):
        return "Вчера"
    return WD[date.fromisoformat(d).weekday()]


# ── страница: настоящие функции в node ───────────────────────────────────────
def _fn(src, head):
    m = re.search(r"^" + re.escape(head) + r".*?\n\}\n", src, re.S | re.M)
    return m.group(0) if m else None


def _line(src, head):
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


def _arr(src, head):
    m = re.search(r"^" + re.escape(head) + r".*?\];\n", src, re.S | re.M)
    return m.group(0) if m else None


def _const(src, head):
    m = re.search(r"^" + re.escape(head) + r".*?\};\n", src, re.S | re.M)
    return m.group(0) if m else None


def куски(src):
    """Что страница исполняет: история по дням, пометка кошелька и то, на чём они стоят."""
    нужны = [
        ("escS", _line(src, "function escS(s){")), ("MONTHS_GEN", _arr(src, "const MONTHS_GEN = [")),
        ("ACC_WDF", _arr(src, "const ACC_WDF = [")), ("fbFmt", _fn(src, "function fbFmt(n){")),
        ("fbDayT", _fn(src, "function fbDayT(day){")), ("sfyDayLabel", _fn(src, "function sfyDayLabel(day){")),
        ("_tsMs", _const(src, "const _tsMs = x => {")), ("_slDay", _line(src, "const _slDay = ")),
        ("_dayName", _const(src, "const _dayName = d => {")), ("_utcDate", _fn(src, "function _utcDate(iso){")),
        ("_hm", _const(src, "const _hm = iso => {")), ("conv", _line(src, "function conv(aed){")),
        ("fmt", _line(src, "function fmt(aed){")), ("sdcMoney", _line(src, "function sdcMoney(v){")),
        ("_setText", _line(src, "function _setText(id, txt){")),
        ("crHistBlank", _fn(src, "function crHistBlank(){")), ("CRH", _line(src, "let CRH = crHistBlank();")),
        ("crHist", _fn(src, "function crHist(){")), ("crHistOn", _fn(src, "function crHistOn(){")),
        ("crHistLoad", _fn(src, "async function crHistLoad(){")), ("crHistBack", _fn(src, "function crHistBack(){")),
        ("crHistDay", _line(src, "function crHistDay(day){")), ("crHistWd", _fn(src, "function crHistWd(day){")),
        ("crHistHead", _fn(src, "function crHistHead(){")), ("crHistRender", _fn(src, "function crHistRender(){")),
        ("RH_MON", _line(src, "const RH_MON = [")), ("crHistDistSt", _fn(src, "function crHistDistSt(s){")),
        ("crHistCard", _fn(src, "function crHistCard(x){")), ("crHistOpen", _fn(src, "function crHistOpen(day){")),
        ("crHistDayBack", _fn(src, "function crHistDayBack(){")), ("crHistDays", _fn(src, "function crHistDays(days){")),
        ("crHistWhen", _line(src, "function crHistWhen(iso){")), ("crHistWho", _line(src, "function crHistWho(v){")),
        ("crHistDayHtml", _fn(src, "function crHistDayHtml(x){")), ("crHistDRow", _fn(src, "function crHistDRow(r){")),
        ("crHistDistHtml", _fn(src, "function crHistDistHtml(x){")),
        ("crHistDistUndo", _fn(src, "async function crHistDistUndo(day){")),
        ("crHistFresh", _fn(src, "async function crHistFresh(){")),
        ("walRepMark", _fn(src, "function walRepMark(d){")), ("walSubMark", _fn(src, "function walSubMark(d, прежнее){")),
    ]
    нет = [k for k, v in нужны if not v]
    return "".join(v for _, v in нужны if v), нет


УЗЕЛ = r"""
const F = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const copy = o => o == null ? o : JSON.parse(JSON.stringify(o));
const tick = () => new Promise(r => setImmediate(r));
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function until(fn, ms){ const t0 = Date.now(); while(!fn()){ if(Date.now() - t0 > (ms || 6000)) return false; await sleep(5); } await tick(); return true; }
const TOAST = [], ASK = [], SENT = [], ACCS = [], APPLIED = [], ERR = [];
let CKLR = 0;
const unesc = s => String(s).replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
// ── маленький DOM: дерево из разметки, выборка «.класс тег.класс», [атрибут] ──
const VOID = new Set(['input', 'br', 'img', 'hr']);
function node(tag, attrs){
  const cls = new Set(String(attrs.class || '').split(/\s+/).filter(Boolean));
  const e = {tag, attrs, kids: [], parent: null, id: attrs.id || '', has: c => cls.has(c), scrollTop: 0};
  let txt = '';
  Object.defineProperty(e, 'innerHTML', {set: h => { e.kids = []; txt = ''; build(e, String(h)); }, get: () => ''});
  Object.defineProperty(e, 'textContent', {set: t => { e.kids = []; txt = String(t); }, get: () => e.kids.length ? text(e) : txt});
  e.classList = {remove: c => { cls.delete(c); }, add: c => { cls.add(c); }, contains: c => cls.has(c)};
  e.querySelector = sel => qs(e, sel);
  return e;
}
function build(root, html){
  const re = /<(\/?)([a-zA-Z][\w-]*)((?:\s+[\w:-]+(?:="[^"]*")?)*)\s*(\/?)>|([^<]+)/g;
  let cur = root, m;
  while((m = re.exec(html))){
    if(m[5] !== undefined){ if(m[5].trim()) cur.kids.push(unesc(m[5])); continue; }
    const tag = m[2].toLowerCase();
    if(m[1]){ let p = cur; while(p !== root && p.tag !== tag) p = p.parent; if(p !== root) cur = p.parent; continue; }
    const attrs = {}; (m[3] || '').replace(/([\w:-]+)(?:="([^"]*)")?/g, (_, k, v) => { attrs[k] = v === undefined ? '' : v; return ''; });
    const e = node(tag, attrs); e.parent = cur; cur.kids.push(e);
    if(!VOID.has(tag) && !m[4]) cur = e;
  }
}
const text = e => !e ? null : e.kids.map(k => typeof k === 'string' ? k : text(k)).join(' ').replace(/\s+/g, ' ').trim();
function walk(e, out){ for(const k of e.kids){ if(typeof k === 'string') continue; out.push(k); walk(k, out); } return out; }
function all(root, sel){
  const comps = sel.trim().split(/\s+/).map(p => ({tag: (/^([a-zA-Z][\w-]*)/.exec(p) || [])[1] || '', cls: [...p.matchAll(/\.([\w-]+)/g)].map(x => x[1])}));
  const ok = (e, c) => (!c.tag || e.tag === c.tag) && c.cls.every(x => e.has(x));
  return walk(root, []).filter(e => { if(!ok(e, comps[comps.length - 1])) return false;
    let i = comps.length - 2, p = e.parent; while(i >= 0 && p && p !== root.parent){ if(p.tag && ok(p, comps[i])) i--; p = p.parent; } return i < 0; });
}
function qs(root, sel){
  const m = /^\[([\w-]+)\]$/.exec(sel.trim());
  if(m) return walk(root, []).find(e => m[1] in e.attrs) || null;
  return all(root, sel)[0] || null;
}
const T = (root, sel) => text(all(root, sel)[0] || null);
const A = (root, sel, a) => ((all(root, sel)[0] || {attrs: {}}).attrs[a] || '');
const cls = e => (e && e.attrs.class) || '';
const EL = {};
for(const id of ['accMid', 'accTitle', 'accSub', 'accAct', 'accFoot', 'accOv']) EL[id] = node('div', {id});
EL.accOv.classList.add('sdc');
const document = {getElementById: id => EL[id] || null};
const MID = EL.accMid;
// ── сеть: owner/api.js страницы, fetch — в настоящий тестовый сервер; ответ можно придержать или уронить ──
let GATE = null, DOWN = false;
const realFetch = global.fetch;
global.fetch = async (url, o) => {
  const u = new URL(url), g = GATE, down = DOWN && u.pathname === '/api/owner/cash-round/days';
  SENT.push([(o && o.method) || 'GET', u.pathname, o && o.body ? JSON.parse(o.body) : Object.fromEntries(u.searchParams)]);
  if(g) await g.p;
  if(down) throw new TypeError('Failed to fetch');
  return realFetch(url, o);
};
global.window = {location: {search: '', origin: F.base}, Telegram: {WebApp: {initData: '1'}}};
global.localStorage = {getItem: () => null};
eval(require('fs').readFileSync(F.api, 'utf8'));
const ownerApi = window.ownerApi;
const gate = () => { let r; const p = new Promise(x => { r = x; }); return {p, open: r}; };
// ── окружение страницы ──
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}};
const luc = n => '<svg data-i="' + n + '"></svg>';
const norm = t => String(t).replace(/[\u00a0\u202f]/g, ' ');
const _toast = t => { TOAST.push(norm(t)); };
let ASK_YES = true;
const askYes = async t => { ASK.push(norm(t)); return ASK_YES; };
const loadFail = retry => '<div class="lf"><button type="button" class="lf-btn"' + (retry ? ' onclick="' + retry + '"' : '') + '>Попробовать ещё раз</button></div>';
const fbApply = b => { APPLIED.push(b && b.month); };
const fbCrErr = () => '';
const cklRefresh = () => { CKLR++; };
const _meName = () => 'Старший';
let curCur = 'AED', CUR_RATE = 3.67;
let CR = {day: F.today}, CRD = {open: false, back: null, direct: false}, CR_DAY = '', CR_GO = 0, CR_DIRECT = false;
let ACC_BACK = null, CKL = 1, CKL_CNT = 1, FB_CR_AT = 1;
const accDay = () => F.today;
function accCashRound(){ ACCS.push({day: CR_DAY, go: CR_GO, direct: CR_DIRECT}); }
function сборНазад(){} function этапНазад(){}
/*КУСКИ*/
// ── нажатие как в браузере: обработчик элемента, затем предков ──
function fire(el, code, event){ return eval(code); }
async function click(el){
  if(!el) return 0;
  const ev = {target: el}, ps = [];
  for(let p = el; p; p = p.parent){ const code = p.attrs && p.attrs.onclick; if(code) ps.push(fire(p, unesc(code), ev)); }
  await Promise.all(ps);
  return ps.length;
}
function listView(){
  return {title: EL.accTitle.textContent, sub: EL.accSub.textContent, back: ACC_BACK ? ACC_BACK.name : null, top: MID.scrollTop,
    open: CRH.open, day: CRH.day, sdc: EL.accOv.classList.contains('sdc'), act: text(EL.accAct), foot: text(EL.accFoot),
    busy: all(MID, 'div.rh').some(e => 'aria-busy' in e.attrs), sk: all(MID, '.rh-sk').length, none: T(MID, '.rh-none'),
    fail: all(MID, '.lf').length, retry: unesc(A(MID, '.lf-btn', 'onclick')),
    cards: all(MID, 'button.rh-day').filter(c => !c.has('rh-sk')).map(c => ({onclick: unesc(c.attrs.onclick || ''), label: unesc(c.attrs['aria-label'] || ''),
      d: T(c, '.rh-date b'), m: T(c, '.rh-date i'), wd: T(c, '.rh-name strong'), sub: T(c, '.rh-name span'),
      warn: !!(all(c, '.rh-name span')[0] || {has: () => false}).has('warn'), money: T(c, '.rh-money'),
      st: T(c, '.rh-st'), stCls: cls(all(c, '.rh-st')[0]), icon: all(c, '.rh-st svg').map(s => s.attrs['data-i'])}))};
}
function dayView(){
  const secs = all(MID, 'section.rh-sec');
  const sb = secs.find(s => s.attrs['aria-label'] === 'Сбор'), ds = secs.find(s => s.attrs['aria-label'] === 'Распределение');
  return {title: EL.accTitle.textContent, sub: EL.accSub.textContent, back: ACC_BACK ? ACC_BACK.name : null, top: MID.scrollTop,
    day: A(MID, 'div.rh', 'data-rh-day'), act: text(EL.accAct), foot: text(EL.accFoot),
    sbor: sb ? {got: T(sb, '.rh-cap i'), rows: all(sb, 'button.rh-row').map(r => ({onclick: unesc(r.attrs.onclick || ''),
      code: T(r, '.rh-code'), name: T(r, '.rh-name strong'), sub: T(r, '.rh-name span'), money: T(r, '.rh-money'), st: T(r, '.rh-st')}))} : null,
    dist: ds ? {st: T(ds, '.rh-cap .rh-st'), base: (all(ds, '.rh-base').map(b => [T(b, 'span'), T(b, 'b')])[0]) || null,
      // ячейка — название и число; крипта дня — третьим в той ячейке, где стоит (22 дек 2026: в «РП», под её числом)
      split: all(ds, 'dl.rh-split div').map(x => [T(x, 'dt'), T(x, 'dd')].concat(all(x, '.rh-cr').map(text))), cr: T(ds, '.rh-cr'), wait: T(ds, '.rh-wait span'),
      foot: T(ds, '.rh-foot span'), act: all(ds, '.rh-act').map(b => [text(b), unesc(b.attrs.onclick || '')])} : null};
}
const шаги = {};
async function шаг(имя, f){ try{ шаги[имя] = await f(); }catch(e){ ERR.push(имя + ': ' + String(e && e.stack || e).slice(0, 300)); } }
const out = {};
(async () => {
  try{
    if(F.mode === 'empty'){
      await шаг('empty', async () => { crHist(); await until(() => CRH.data); return listView(); });
    } else if(F.mode === 'page'){
      const Д = F.d;
      // 1. «История» с этапа «Сбор»: пока едет ответ — серые карточки, экран не схлопывается
      await шаг('loading', async () => {
        ACC_BACK = сборНазад; GATE = gate(); crHist(); await tick();
        const v = listView(); const g = GATE; GATE = null; g.open(); return v; });
      await шаг('list', async () => { await until(() => CRH.data); return listView(); });
      // 2. день — его страница; назад — список на том же месте
      await шаг('open3', async () => { MID.scrollTop = 120; crHistOpen(Д[3]); return dayView(); });
      await шаг('back3', async () => { ACC_BACK(); return listView(); });
      for(const k of [0, 1, 4, 5, 6]) await шаг('day' + k, async () => { crHistOpen(Д[k]); const v = dayView(); crHistDayBack(); return v; });
      // 3. «Вернуть» распределение 6-го дня с его страницы
      await шаг('undo6', async () => {
        crHistOpen(Д[6]); ASK.length = 0; TOAST.length = 0; SENT.length = 0;
        const b = all(MID, 'section.rh-sec .rh-act')[0];
        await click(b); await until(() => TOAST.length);
        return {ask: ASK.slice(), sent: SENT.filter(s => s[0] === 'POST'), toast: TOAST.slice(), applied: APPLIED.slice(), ckl: CKLR,
                CKL, CKL_CNT, FB_CR_AT, busy: CRH.busy, view: dayView()}; });
      // 4. 3-й день вернули с другого устройства, на этом экране он ещё «Распределено»
      await шаг('stale3', async () => {
        crHistDayBack(); crHistOpen(Д[3]);
        const до = dayView();
        await ownerApi.ownerFetch('/api/owner/finance/book/day/undo', {method: 'POST', body: {day: Д[3], as: 'Другой'}});
        TOAST.length = 0; SENT.length = 0;
        await click(all(MID, 'section.rh-sec .rh-act')[0]);
        await until(() => TOAST.length && SENT.filter(s => s[1] === '/api/owner/cash-round/days').length);
        await until(() => (CRH.data.days.find(x => x.day === Д[3]) || {dist: {}}).dist.state !== 'ok', 3000);
        return {до, toast: TOAST.slice(), sent: SENT.map(s => s[0] + ' ' + s[1]), view: dayView()}; });
      // 5. назад: день → список → этап «Сбор» того же дня, стрелка этапа — прежняя
      await шаг('close1', async () => { crHistDayBack(); const v = listView(); ACC_BACK();
        return {list: v.back, acc: ACCS.slice(-1)[0], back: ACC_BACK ? ACC_BACK.name : null, open: CRH.open}; });
      // 6. с этапа «Распределение» (прямой заход из чек-листа) — назад на него же, со своей стрелкой
      await шаг('close2', async () => {
        CRD = {open: true, back: этапНазад, direct: true}; CR_GO = 0; CR_DIRECT = false; ACC_BACK = () => {};
        crHist(); await until(() => CRH.data); const v = listView(); ACC_BACK();
        CRD = {open: false, back: null, direct: false};
        return {sub: v.sub, acc: ACCS.slice(-1)[0], back: ACC_BACK ? ACC_BACK.name : null, open: CRH.open}; });
      // 7. открытый день пропал из ответа — список, стрелка — из истории
      await шаг('vanish', async () => {
        ACC_BACK = сборНазад; crHist(); await until(() => CRH.data); crHistOpen(Д[4]);
        CRH.data = {...CRH.data, days: CRH.data.days.filter(x => x.day !== Д[4])}; crHistRender();
        const v = listView(); ACC_BACK(); return {cards: v.cards.length, day: v.day, back: v.back, title: v.title}; });
      // 8. окно больше 29 дней — «за 30 дней»
      await шаг('head30', async () => {
        ACC_BACK = сборНазад; crHist(); await until(() => CRH.data);
        CRH.data = {...CRH.data, from: F.from40}; crHistRender(); const s = EL.accSub.textContent; ACC_BACK(); return s; });
      // 9. сбой загрузки — «Не удалось загрузить» с повтором; повтор — список
      await шаг('fail', async () => {
        ACC_BACK = сборНазад; DOWN = true; crHist(); await until(() => all(MID, '.lf').length);
        const v = listView(); DOWN = false;
        await click(all(MID, '.lf-btn')[0]); await until(() => CRH.data);
        const v2 = listView(); ACC_BACK(); return {fail: v, retry: v2}; });
      // 10. пометка «Кошелька»
      await шаг('wal', async () => {
        const now = Date.parse(F.wal_now), было = Date.now; Date.now = () => now;
        const r = F.wal.map(d => { EL.accSub.textContent = 'x'; walSubMark(d, 'прежнее');
          const m = EL.accSub.kids.find(k => typeof k !== 'string');
          return [EL.accSub.textContent, m ? cls(m) : null]; });
        Date.now = было; return r; });
    }
  }catch(e){ ERR.push('сценарий: ' + String(e && e.stack || e).slice(0, 400)); }
  console.log(JSON.stringify({шаги, ERR}));
})();
"""


async def узел(src, данные):
    """Страница в node на настоящем сервере; ответ — что было на экране по шагам. Сервер должен жить, пока
    идёт node: запуск — асинхронный."""
    код, нет = куски(src)
    if нет:
        return {"шаги": {}, "ERR": ["на странице нет: " + ", ".join(нет)]}
    with tempfile.TemporaryDirectory() as tmp:
        js, f = os.path.join(tmp, "t.js"), os.path.join(tmp, "d.json")
        open(js, "w", encoding="utf-8").write(УЗЕЛ.replace("/*КУСКИ*/", код))
        json.dump(данные, open(f, "w", encoding="utf-8"), ensure_ascii=False, default=str)
        p = await asyncio.create_subprocess_exec("node", js, f, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        o, e = await p.communicate()
    try:
        return json.loads(o.decode().strip().splitlines()[-1])
    except Exception:                                        # noqa: BLE001
        return {"шаги": {}, "ERR": ["node: " + (e.decode()[-600:] or o.decode()[-600:])]}


# ── сервер: заказы, нажатия, книга ────────────────────────────────────────────
async def _заказ(n, day, office, total, tip=0, **ещё):
    at = bizday.day_start(day) + timedelta(hours=9, minutes=n)
    await db._db.orders.insert_one({"order_id": f"t-{n}", "office_id": office, "status": "delivered", "total": total, "tip": tip,
                                    "payment_method": "cash", "day": day, "driver": "",
                                    "timestamp": at.astimezone(timezone.utc).isoformat(),
                                    "delivered_at": at.astimezone(timezone.utc).isoformat(), **ещё})


def ждём_районы():
    """Второй счёт: районы каждого дня — выручка (наличные без чая) и чаевые из положенных заказов."""
    out = {}
    for k, oid, cash, tip in ЗАКАЗЫ:
        r = out.setdefault(D(k), {}).setdefault(oid, {"net": 0, "tips": 0})
        r["net"] += cash - tip
        r["tips"] += tip
    return out


def ряд(ответ, день, oid=None):
    дни = (ответ or {}).get("days")
    x = next((d for d in дни if isinstance(d, dict) and d.get("day") == день), None) if isinstance(дни, list) else None
    if oid is None or x is None:
        return x
    return next((r for r in x.get("districts") or [] if r.get("id") == oid), None)


async def сценарий(src):
    """Весь путь: сервер с нуля, нажатия и книга, история по дням, страница на ней, возвраты, «Кошелёк»."""
    db._db = AsyncMongoMockClient()["ambar_cash_days"]
    if hasattr(db, "_ORDERS_WIN"):
        db._ORDERS_WIN.clear()
    wr._drop_cache()
    await fin_start.set_day(D(6), "тест")
    await cb.sync()
    app = web.Application(); own.setup(app); fr.setup(app); wr.setup(app)
    async with TestClient(TestServer(app)) as cl:
        H = {"Authorization": "tma 1"}
        base = str(cl.make_url("")).rstrip("/")

        async def get(p, auth=True, **q):
            r = await cl.get(p, params=q, headers=H if auth else {})
            try:
                return r.status, await r.json()
            except Exception:                                # noqa: BLE001
                return r.status, {}

        async def post(p, b):
            r = await cl.post(p, json=b, headers=H)
            try:
                return r.status, await r.json()
            except Exception:                                # noqa: BLE001
                return r.status, {}

        шапка("── А0. Пустая история ─────────────────────────────────────────────")
        st, пусто = await get(DAYS, days=30)
        eq("А0 ручка: учёт с 6 дней назад, выручки не было — дней нет", (st, пусто.get("from"), пусто.get("today"), пусто.get("days")),
           (200, D(6), TODAY, []))
        э = await узел(src, {"mode": "empty", "base": base, "api": API_JS, "today": TODAY})
        v = э["шаги"].get("empty") or {}
        eq("А0 страница: «История выручки», с начала учёта, «Выручки ещё не было», стрелка — назад из истории",
           (v.get("title"), v.get("sub"), v.get("none"), v.get("cards"), v.get("back"), э.get("ERR")),
           ("История выручки", f"с {день_т(D(6))}", "Выручки ещё не было", [], "crHistBack", []))

        # заказы, смены, нажатия, книга
        for n, (k, oid, cash, tip) in enumerate(ЗАКАЗЫ):
            await _заказ(n, D(k), oid, cash, tip)
        for n, (k, oid, cr) in enumerate(КРИПТА):
            await _заказ(100 + n, D(k), oid, cr, payment_method="crypto", paid=True)
        await cb.sync()
        if hasattr(db, "_ORDERS_WIN"):
            db._ORDERS_WIN.clear()                           # окно заказов в памяти: пустая история выше его держит
        now = datetime.now(timezone.utc)
        for oid in ИДУТ:
            await db.shift_open(TODAY, oid, {"opened_at": now, "operator": "Тест-оператор", "drivers": {}})

        async def получил(oid, only=None):
            b = {"day": TODAY, "item": f"cash:{oid}", "done": True}
            if only:
                b["only"] = only
            st, r = await post(MARK, b)
            return st
        нажатия = [await получил(B3, D(6)), await получил(B3, D(4)), await получил(B3),          # B3: за день, за день, «Получил»
                   await получил(B4, D(6)), await получил(B4),                                  # B4: за день, «Получил»
                   await получил(B2, D(4)),                                                     # B2: за день — и вернули
                   await получил(B1)]                                                           # B1: «Получил» при идущей смене
        ст_в, в = await post(BACK, {"district": B2, "page": TODAY, "days": [D(4)], "whole": True, "window": 30, "view": "days"})
        книга = [(await post(OK, {"day": D(6), "aside": 4000, "collected": 2500, "as": "Старший"}))[0],
                 (await post(DAYF, {"day": D(5), "field": "handed_fact", "value": 5000, "as": "Старший"}))[0],
                 (await post(OK, {"day": D(5), "aside": 2500, "collected": 2000, "as": "Старший"}))[0],
                 (await post(UNDO, {"day": D(5), "as": "Старший", "window": 30}))[0],
                 (await post(OK, {"day": D(3), "aside": 3000, "collected": 1500, "as": "Старший"}))[0]]
        eq("нажатия, возврат и книга — ручки отвечают 200", (нажатия, ст_в, книга), ([200] * 7, 200, [200] * 5))

        шапка("── А. Сервер: история по дням ────────────────────────────────────")
        st, h = await get(DAYS, days=30)
        st401, _ = await get(DAYS, auth=False, days=30)
        eq("А1 без входа — 401, со входом — 200", (st401, st), (401, 200))
        eq("А2 дни — с начала учёта, новые первыми; позавчерашний без выручки не идёт",
           (h.get("from"), h.get("today"), [x.get("day") for x in h.get("days") or []]),
           (D(6), TODAY, [TODAY, D(1), D(3), D(4), D(5), D(6)]))
        ждём = ждём_районы()
        журнал = sorted(await db.cash_events_since("2000-01-01"), key=lambda e: str(e.get("at")))
        def нажал(oid, d, kind="got"):
            """Второй счёт: последнее нажатие журнала по району и дню."""
            e = [x for x in журнал if x.get("district") == oid and d in (x.get("days") or []) and x.get("kind") == kind]
            return e[-1] if e else {}
        состояния = {
            TODAY: {B1: "live", B4: "got", B5: "live"},
            D(1): {B1: "got", B2: "wait", B3: "got", B4: "got"},
            D(3): {B1: "got", B3: "got", B4: "got"},
            D(4): {B2: "wait", B3: "got", B5: "wait"},
            D(5): {B4: "got"},
            D(6): {B3: "got", B4: "got"},
        }
        нажатия_дней = {  # второй счёт: какие дни держит одно нажатие
            (B3, D(6)): [D(6)], (B3, D(4)): [D(4)], (B3, D(3)): [D(3), D(1)], (B3, D(1)): [D(3), D(1)],
            (B4, D(6)): [D(6)], (B4, D(5)): [D(5), D(3), D(1), TODAY], (B4, D(3)): [D(5), D(3), D(1), TODAY],
            (B4, D(1)): [D(5), D(3), D(1), TODAY], (B4, TODAY): [D(5), D(3), D(1), TODAY],
            (B1, D(3)): [D(3), D(1)], (B1, D(1)): [D(3), D(1)],
        }
        for d, сост in состояния.items():
            x = ряд(h, d) or {}
            ожид = []
            for oid in own.OFFICE_IDS:
                if oid not in сост:
                    continue
                a = (ждём.get(d) or {}).get(oid) or {"net": 0, "tips": 0}
                s = сост[oid]
                g = нажал(oid, d) if s == "got" else {}
                b = нажал(oid, d, "back") if s == "wait" else {}
                ожид.append({"id": oid, "code": КОД[oid], "name": ИМЯ[oid], "net": a["net"], "tips": a["tips"], "state": s,
                             "at": str(g.get("at") or ""), "by": "Старший" if g else "", "page": TODAY if g else "",
                             "press": sorted(нажатия_дней.get((oid, d), [])) if g else [],
                             "back_at": str(b.get("at") or ""), "back_by": "Старший" if b else ""})
            eq(f"А3 {d}: районы дня — по порядку районов, выручка и чаевые по заказам, состояние, когда и кто, страница и дни нажатия, вернули",
               x.get("districts"), ожид)
            счёт = [r for r in ожид if r["state"] != "live"]
            eq(f"А4 {d}: итоги дня — без районов на смене", (x.get("net"), x.get("tips"), x.get("need"), x.get("got"), x.get("live"), x.get("today")),
               (sum(r["net"] for r in счёт), sum(r["tips"] for r in счёт), len(счёт), sum(r["state"] == "got" for r in счёт),
                len(ожид) - len(счёт), d == TODAY))
        книги = {}
        for m in sorted({x["day"][:7] for x in h.get("days") or []}):
            книги.update({r["day"]: r for r in (await get(BOOK, month=m))[1].get("days") or []})
        undo5 = [e for e in await db.dist_events_since("2000-01-01") if e.get("day") == D(5) and e.get("kind") == "undo"]
        def расп(d, state, **k):
            b = книги.get(d) or {}
            base = b.get("base")
            r = {"state": state, "base": round(float(base), 2) if base is not None else None, "src": str(b.get("handed_src") or ""),
                 "aside": None, "collected": None, "cr_in": None, "np_plus": None, "at": "", "by": "", "wait": [], "undo_at": "", "undo_by": ""}
            if state == "ok":
                r.update(aside=b.get("aside"), collected=b.get("collected"), cr_in=b.get("cr_in"), np_plus=b.get("np_plus"),
                         at=str(b.get("ok_at") or ""), by=str(b.get("ok_by") or ""))
            r.update(k)
            return r
        eq("А5 сегодня — ждём выручку: районы, чья смена идёт", (ряд(h, TODAY) or {}).get("dist"), расп(TODAY, "wait", wait=[КОД[B1], КОД[B5]]))
        eq("А6 вчера — ждём выручку B2", (ряд(h, D(1)) or {}).get("dist"), расп(D(1), "wait", wait=[КОД[B2]]))
        eq("А7 3 дня назад — подтверждено: раскладка, крипта дня, ЧП, когда и кто — из книги", (ряд(h, D(3)) or {}).get("dist"), расп(D(3), "ok"))
        eq("А7a …и в книге это Барракуда 3 000, РП 1 500, крипта дня 1 900, подтвердил Старший",
           tuple((книги.get(D(3)) or {}).get(k) for k in ("aside", "collected", "cr_in", "ok_by")), (3000, 1500, 1900, "Старший"))
        eq("А8 4 дня назад — ждём выручку B2 (вернули) и B5", (ряд(h, D(4)) or {}).get("dist"), расп(D(4), "wait", wait=[КОД[B2], КОД[B5]]))
        eq("А9 5 дней назад — не распределено (вернули к распределению): кто и когда; выручка — «по факту» 5 000",
           (ряд(h, D(5)) or {}).get("dist"),
           расп(D(5), "ready", undo_at=str((undo5[-1] if undo5 else {}).get("at") or ""), undo_by="Старший"))
        eq("А9a …в книге выручка дня — 5 000 «по факту», а по приложению — 5 020", ((книги.get(D(5)) or {}).get("base"), (книги.get(D(5)) or {}).get("handed_src")),
           (5000, "manual"))
        eq("А10 6 дней назад — подтверждено", (ряд(h, D(6)) or {}).get("dist"), расп(D(6), "ok"))
        eq("А11 ответ возврата района с view: days — история по дням, B2 4 дня назад «ждём» и вернули",
           ((ряд(в, D(4), B2) or {}).get("state"), (ряд(в, D(4), B2) or {}).get("back_by"), в.get("removed"), в.get("extra")),
           ("wait", "Старший", [D(4)], []))

        шапка("── Б. Страница ───────────────────────────────────────────────────")
        cal = "2026-12-19"
        def utc(d, hm):
            return datetime.fromisoformat(f"{d}T{hm}:00").replace(tzinfo=DUBAI).astimezone(timezone.utc).isoformat()
        cd = lambda k: (date.fromisoformat(cal) - timedelta(days=k)).isoformat()
        wal = [{"report_last": {"at": utc(cal, "10:05"), "wait": False}}, {"report_last": {"at": utc(cd(1), "22:40"), "wait": True}},
               {"report_last": {"at": utc(cd(3), "09:15"), "wait": True}}, {"report_last": {"at": "", "wait": True}}, {"report_last": None}, {}]
        э = await узел(src, {"mode": "page", "base": base, "api": API_JS, "today": TODAY, "d": {str(k): D(k) for k in range(7)},
                             "from40": (date.fromisoformat(TODAY) - timedelta(days=40)).isoformat(),
                             "wal": wal, "wal_now": utc(cal, "15:00")})
        ш = э.get("шаги") or {}
        общие = ("сценарий:", "node:", "на странице нет")
        eq("Б0 страница загрузилась и прошла сценарий", [e for e in э.get("ERR") or [] if e.startswith(общие)], [])
        eq("Б0a ни один шаг не бросил исключения", [e for e in э.get("ERR") or [] if not e.startswith(общие)], [])
        v = ш.get("loading") or {}
        eq("Б1 «История» со «Сбора»: пока едет ответ — четыре серые карточки, заголовок «История выручки», шапка раздела без оболочки сбора, стрелка — из истории",
           (v.get("busy"), v.get("sk"), v.get("title"), v.get("sdc"), v.get("act"), v.get("foot"), v.get("back")),
           (True, 4, "История выручки", False, "", "", "crHistBack"))
        v = ш.get("list") or {}
        eq("Б2 шапка списка: «История выручки» с начала учёта", (v.get("title"), v.get("sub"), v.get("busy"), v.get("sk")),
           ("История выручки", f"с {день_т(D(6))}", False, 0))
        слово = {"ok": "Распределено", "ready": "Не распределено", "wait": "Ждём выручку", "none": "Нечего распределять"}
        ожид_карт = []
        for x in h.get("days") or []:
            d, s = x["day"], x["dist"]
            всего = x["need"] + x["live"]
            sub = "Смена идёт" if x["live"] else f"Собрано {x['got']} из {всего}"
            деньги = s["base"] if s["base"] is not None and not x["live"] else x["net"]
            dd = date.fromisoformat(d)
            ожид_карт.append({"onclick": f"crHistOpen('{d}')", "label": день_т(d), "d": str(dd.day), "m": RH_MON[dd.month - 1],
                              "wd": wd(d), "sub": sub, "warn": not x["live"] and x["got"] < всего, "money": f"{fmt(деньги)} AED",
                              "st": слово[s["state"]], "stCls": {"ok": "rh-st ok", "ready": "rh-st gold"}.get(s["state"], "rh-st"),
                              "icon": {"ok": ["check"], "wait": ["lock-keyhole"]}.get(s["state"], [])})
        eq("Б3 карточки дней: число и месяц, «Сегодня» / «Вчера» / день недели, сколько собрано (недобор выделен) или «Смена идёт», выручка дня и одно слово",
           v.get("cards"), ожид_карт)
        eq("Б3a выручка карточки — та же, что у дня в книге (5 дней назад — 5 000 «по факту», а не 5 020 по приложению); сегодня, пока смены идут, — только собираемое",
           [c.get("money") for c in v.get("cards") or []],
           [f"{fmt(1640)} AED", f"{fmt(9530)} AED", f"{fmt(7870)} AED", f"{fmt(7770)} AED", f"{fmt(5000)} AED", f"{fmt(7950)} AED"])

        def ожид_ряды(d):
            out = []
            for r in (ряд(h, d) or {}).get("districts") or []:
                if r["state"] == "got":
                    sub, st, money = " · ".join(filter(None, [когда(r["at"]), r["by"]])), "получено", f"{fmt(r['net'])} AED"
                elif r["state"] == "live":
                    sub, st, money = "смена идёт", None, "—"
                else:
                    sub = " · ".join(filter(None, [f"вернули {когда(r['back_at'])}" if r["back_at"] else "", r["back_by"]])) or None
                    st, money = "ждём", f"{fmt(r['net'])} AED"
                out.append({"onclick": f"crBrk('{r['id']}')", "code": r["code"], "name": r["name"], "sub": sub, "money": money, "st": st})
            return out
        v = ш.get("open3") or {}
        d3 = ряд(h, D(3)) or {}
        s3 = d3.get("dist") or {}
        eq("Б4 страница дня 3 дня назад: шапка — дата и день недели, стрелка — к списку, шапка раздела и подвал чистые, вверху",
           (v.get("title"), v.get("sub"), v.get("back"), v.get("day"), v.get("act"), v.get("foot"), v.get("top")),
           (день_т(D(3)), wd(D(3)), "crHistDayBack", D(3), "", "", 0))
        eq("Б5 «Сбор»: «получено 3 из 3», районы — код, название, когда и кто, выручка, «получено»",
           (v.get("sbor") or {}), {"got": "получено 3 из 3", "rows": ожид_ряды(D(3))})
        eq("Б6 «Распределение»: «Распределено», откуда выручка, Барракуда · РП · ЧП, крипта дня, когда и кто, «Вернуть»",
           v.get("dist"), {"st": "Распределено", "base": ["По приложению", f"{fmt(s3.get('base') or 0)} AED"],
                           "split": [["Барракуда", "3 000"], ["РП", "1 500", "+ криптой 1 900"], ["ЧП", fmt(s3.get("np_plus") or 0)]],
                           "cr": "+ криптой 1 900", "wait": None, "foot": f"{когда(s3.get('at'))} · Старший",
                           "act": [["Вернуть", f"crHistDistUndo('{D(3)}')"]]})
        v = ш.get("back3") or {}
        eq("Б7 назад со страницы дня — список на том же месте, стрелка — из истории", (v.get("day"), len(v.get("cards") or []), v.get("top"), v.get("back")),
           ("", 6, 120, "crHistBack"))
        v = ш.get("day0") or {}
        eq("Б8 сегодня: «Сбор» — B4 получен, B1 и B5 — смена идёт (без суммы и слова); «Распределение» — «Ждём выручку» B1 · B5, выручки дня строкой нет",
           (v.get("sub"), v.get("sbor"), v.get("dist")),
           ("Сегодня", {"got": "получено 1 из 3", "rows": ожид_ряды(TODAY)},
            {"st": "Ждём выручку", "base": None, "split": [], "cr": None, "wait": f"{КОД[B1]} · {КОД[B5]}", "foot": None, "act": []}))
        v = ш.get("day4") or {}
        d4 = ряд(h, D(4)) or {}
        eq("Б9 4 дня назад: B2 — «вернули <когда> · Старший», «ждём»; B5 — «ждём»; «Ждём выручку» B2 · B5, выручка дня по приложению",
           (v.get("sbor"), v.get("dist")),
           ({"got": "получено 1 из 3", "rows": ожид_ряды(D(4))},
            {"st": "Ждём выручку", "base": ["По приложению", f"{fmt((d4.get('dist') or {}).get('base') or 0)} AED"], "split": [], "cr": None,
             "wait": f"{КОД[B2]} · {КОД[B5]}", "foot": None, "act": []}))
        v = ш.get("day5") or {}
        s5 = (ряд(h, D(5)) or {}).get("dist") or {}
        eq("Б10 5 дней назад: «Не распределено», «Собрал по факту 5 000», кто и когда вернул к распределению, «Вернуть» нет",
           v.get("dist"), {"st": "Не распределено", "base": ["Собрал по факту", "5 000 AED"], "split": [], "cr": None, "wait": None,
                           "foot": f"вернули {когда(s5.get('undo_at'))} · Старший", "act": []})
        v = ш.get("day1") or {}
        eq("Б11 вчера: подпись «Вчера», B2 — «ждём» без «вернули»", (v.get("sub"), (v.get("sbor") or {}).get("rows")), ("Вчера", ожид_ряды(D(1))))

        шапка("── Б. «Вернуть» распределение ─────────────────────────────────────")
        u = ш.get("undo6") or {}
        _, h2 = await get(DAYS, days=30)
        s6 = (ряд(h2, D(6)) or {}).get("dist") or {}
        eq("Б12 вопрос — день и раскладка; запрос — ручка отмены с именем, окном и видом истории по дням",
           (u.get("ask"), u.get("sent")),
           ([f"Вернуть выручку за {день_т(D(6))} к распределению (Барракуда 4 000 · РП+ 2 500)?"],
            [["POST", UNDO, {"day": D(6), "as": "Старший", "window": 30, "view": "days"}]]))
        eq("Б13 на сервере день снова не подтверждён: «Не распределено», вернул — Старший", (s6.get("state"), s6.get("undo_by")), ("ready", "Старший"))
        eq("Б14 на экране сразу — из ответа ручки: «Не распределено», кто и когда вернул, «Вернуть» нет",
           (u.get("view") or {}).get("dist"),
           {"st": "Не распределено", "base": ["По приложению", f"{fmt(s6.get('base') or 0)} AED"], "split": [], "cr": None, "wait": None,
            "foot": f"вернули {когда(s6.get('undo_at'))} · Старший", "act": []})
        eq("Б15 книга месяца — из ответа, «Сейф», сбор и чек-лист перечитаются, значок вкладки — сразу; итог — словами",
           (u.get("applied"), u.get("ckl"), u.get("CKL"), u.get("CKL_CNT"), u.get("FB_CR_AT"), u.get("busy"), u.get("toast")),
           ([D(6)[:7]], 1, None, None, 0, False, [f"Вернули выручку за {день_т(D(6))} — снова к распределению"]))
        u = ш.get("stale3") or {}
        _, h3 = await get(DAYS, days=30)
        s3b = (ряд(h3, D(3)) or {}).get("dist") or {}
        eq("Б16 вернули с другого устройства: на экране ещё «Распределено»; «Вернуть» — «Возвращать уже нечего», история перечитана",
           (((u.get("до") or {}).get("dist") or {}).get("st"), u.get("toast"), [s for s in u.get("sent") or [] if "undo" in s or "days" in s]),
           ("Распределено", ["Возвращать уже нечего — день не подтверждён"], [f"POST {UNDO}", f"GET {DAYS}"]))
        eq("Б17 …и экран показывает, как есть: «Не распределено», вернул — Другой",
           ((u.get("view") or {}).get("dist") or {}).get("st"), "Не распределено")
        eq("Б17a …подпись — когда и кто вернул", ((u.get("view") or {}).get("dist") or {}).get("foot"),
           f"вернули {когда(s3b.get('undo_at'))} · Другой")

        шапка("── Б. Назад — ровно на шаг ────────────────────────────────────────")
        v = ш.get("close1") or {}
        eq("Б18 со страницы дня — список (стрелка — из истории), из списка — этап «Сбор» того же дня со своей стрелкой",
           (v.get("list"), v.get("acc"), v.get("back"), v.get("open")),
           ("crHistBack", {"day": TODAY, "go": 0, "direct": False}, "сборНазад", False))
        v = ш.get("close2") or {}
        eq("Б19 открыли с этапа «Распределение» (прямой заход) — назад на него же, прямой заход и его стрелка не теряются",
           (v.get("acc"), v.get("back"), v.get("open")), ({"day": TODAY, "go": 2, "direct": True}, "этапНазад", False))
        v = ш.get("vanish") or {}
        eq("Б20 открытый день пропал из ответа — список, стрелка — из истории", (v.get("day"), v.get("cards"), v.get("back"), v.get("title")),
           ("", 5, "crHistBack", "История выручки"))
        eq("Б21 окно больше 29 дней — «за 30 дней»", ш.get("head30"), "за 30 дней")
        v = ш.get("fail") or {}
        eq("Б22 сбой загрузки — «Не удалось загрузить» с повтором, повтор — список",
           ((v.get("fail") or {}).get("fail"), (v.get("fail") or {}).get("retry"), len((v.get("retry") or {}).get("cards") or []),
            (v.get("retry") or {}).get("fail")),
           (1, "crHistLoad()", 6, 0))

        шапка("── В. «Вернуть выручку» — нажатие целиком ─────────────────────────")
        st, r = await post(BACK, {"district": B3, "page": TODAY, "days": [D(6)], "whole": True, "window": 30, "view": "days"})
        eq("В1 «забрать за день» с whole — снят только свой день; «Получил» целиком того же района не тронут",
           (st, r.get("removed"), r.get("extra"), (ряд(r, D(6), B3) or {}).get("state"),
            (ряд(r, D(3), B3) or {}).get("state"), (ряд(r, D(1), B3) or {}).get("press")),
           (200, [D(6)], [], "wait", "got", [D(3), D(1)]))
        st, r = await post(BACK, {"district": B4, "page": TODAY, "days": [D(3)], "whole": True, "window": 30, "view": "days"})
        eq("В2 один день «Получил» целиком с whole — сняты и остальные его дни (с деньгами и пустые), «за день» — нет",
           (st, r.get("removed"), r.get("extra"),
            [(ряд(r, d, B4) or {}).get("state") for d in (D(6), D(5), D(3), D(1), TODAY)]),
           (200, [D(3)], [D(5), D(4), D(2), D(1), TODAY], ["got", "wait", "wait", "wait", "wait"]))
        марки = await db.checklist_many([D(k) for k in range(7)])
        eq("В3 отметок нажатия B4 со страницы сегодня не осталось; «за день» 6 дней назад — на месте",
           ([d for d in (D(5), D(4), D(3), D(2), D(1), TODAY) if ((марки.get(d) or {}).get(f"cash:{B4}") or {}).get("done")],
            bool(((марки.get(D(6)) or {}).get(f"cash:{B4}") or {}).get("done"))),
           ([], True))

        шапка("── Г. «Кошелёк»: когда загружен последний отчёт ─────────────────")
        st401, _ = await get(WAL, auth=False)
        st, w = await get(WAL)
        eq("Г1 без входа — 401; отчётов не было — времени нет, чек-лист ждёт", (st401, st, w.get("report_last")), (401, 200, {"at": "", "wait": True}))
        давно = (datetime.now(timezone.utc) - timedelta(days=3)).replace(microsecond=0)
        await db.wallet_report_add({"at": давно, "by_name": "Тест", "name": "отчёт.csv"})
        st, w = await get(WAL)
        eq("Г2 загрузили отчёт 3 дня назад — его момент в UTC, чек-лист ждёт новый; ответ — из полуминутного кэша, пометка — свежая",
           (st, w.get("cached"), w.get("report_last")), (200, True, {"at": давно.isoformat(), "wait": True}))
        сейчас = datetime.now(timezone.utc).replace(microsecond=0)
        await db.wallet_report_add({"at": сейчас, "by_name": "Тест", "name": "отчёт2.csv"})
        st, w = await get(WAL)
        eq("Г3 загрузили сейчас — момент новый, чек-лист не ждёт", (st, w.get("report_last")), (200, {"at": сейчас.isoformat(), "wait": False}))
        eq("Г3a «ждёт» — та же мерка, что у строки чек-листа «Загрузить отчёт крипты»",
           (own._wallet_report_wait(datetime.now(DUBAI), давно) is not None, own._wallet_report_wait(datetime.now(DUBAI), сейчас) is not None),
           (True, False))
        было = db.wallet_reports
        async def _сломан(*a, **k):
            raise RuntimeError("база не отвечает")
        db.wallet_reports = _сломан
        try:
            st, w = await get(WAL)
        finally:
            db.wallet_reports = было
        eq("Г4 отчёты не прочитались — пометки нет, остальное отвечает", (st, "report_last" in w, w.get("report_last"), "balance" in w or "usdt" in w or "transfers" in w),
           (200, True, None, True))
        eq("Г5 на экране: сегодня, вчера, дата — «отчёт загружен … в ЧЧ:ММ» (по Дубаю), красным — когда ждём; отчётов не было — «отчёт ещё не загружали»; пометки нет — прежняя подпись",
           ш.get("wal"),
           [["отчёт загружен сегодня в 10:05", "wal-mark"], ["отчёт загружен вчера в 22:40", "wal-mark late"],
            [f"отчёт загружен {день_т(cd(3))} в 09:15", "wal-mark late"], ["отчёт ещё не загружали", "wal-mark late"],
            ["прежнее", None], ["прежнее", None]])


def _подмена(mod, имя, a, b):
    """Функция модуля с одной испорченной строкой; возвращает прежнюю."""
    было = getattr(mod, имя)
    src = inspect.getsource(было)
    assert src.count(a) == 1, (имя, a, src.count(a))
    exec(compile(src.replace(a, b), f"{имя}_порча", "exec"), mod.__dict__)
    return было


ПОРЧИ_СЕРВЕРА = (
    ("нажатие «Получил» при идущей смене — каждый день отдельно", own, "cash_days",
     """f"solo {row['at'] or d}" if m.get("solo") else \"\"""", """f"solo {d}" if m.get("solo") else \"\""""),
    ("«Получил» целиком — каждый день отдельно", own, "cash_days",
     """f"solo {row['at'] or d}" if m.get("solo") else \"\"""", """f"solo {row['at'] or d}" if m.get("solo") else d"""),
    ("«за день» одной страницы — одним нажатием", own, "cash_days",
     """f"solo {row['at'] or d}" if m.get("solo") else \"\"""", """"solo" if m.get("solo") else \"\""""),
    ("район на смене — «ждём»", own, "cash_days",
     """"state": "got" if got else ("live" if on else "wait"),""", """"state": "got" if got else "wait","""),
    ("районы на смене — в итогах дня", own, "cash_days", """cnt = [r for r in rows if r["state"] != "live"]""", "cnt = rows"),
    ("ждём выручку — без районов на смене", own, "cash_days",
     """wait = [r["code"] for r in rows if r["state"] != "got"]""", """wait = [r["code"] for r in rows if r["state"] == "wait"]"""),
    ("кто вернул к распределению — не виден", own, "cash_days", """if de and de[-1].get("kind") == "undo":""", "if False:"),
    ("крипта дня — не передаётся", own, "cash_days", """cr_in=b.get("cr_in"),""", "cr_in=None,"),
    ("«вернули» у района — не виден", own, "cash_days", """elif evs and evs[-1].get("kind") == "back":""", "elif False:"),
    ("«по факту» — не передаётся", own, "cash_days", """src=str(b.get("handed_src") or ""))""", """src="")"""),
    ("день без выручки — в истории", own, "cash_days", """        if not rows and dist["state"] not in ("ok", "ready"):
            continue
""", ""),
    ("старые дни первыми", own, "cash_days", "for d in reversed(day_list):", "for d in day_list:"),
    ("окно — не с начала учёта", own, "cash_days", "since = max(await _cash_from(), (today - timedelta(days=days_back - 1)).isoformat())",
     "since = (today - timedelta(days=days_back - 1)).isoformat()"),
    ("whole — остальные дни нажатия не снимаются", own, "cash_back", "extra = rest                                         # нажатие целиком",
     "extra = []"),
    ("whole — снимает и «Получил» целиком, когда вернули «за день»", own, "cash_back",
     """if whole and rest and any(not held[d].get("solo") for d in removed):""", "if whole and rest:"),
    ("возврат района — отвечает прежней историей", own, "handle_cash_back",
     """hist = await cash_days(window) if str(body.get("view") or "") == "days" else await cash_history(window)""",
     "hist = await cash_history(window)"),
    ("отмена распределения — отвечает прежней историей", fr, "handle_day_undo",
     """hist = await _own.cash_days(window) if str(body.get("view") or "") == "days" else await _own.cash_history(window, "dist")""",
     """hist = await _own.cash_history(window, "dist")"""),
    ("история по дням — без входа", own, "handle_cash_days", "@require_owner\n", ""),
    ("«Кошелёк» без входа", wr, "handle_wallet", "@require_owner\n", ""),
    ("пометка отчёта — из кэша", wr, "handle_wallet", """return web.json_response({**_CACHE["data"], "cached": True, "report_last": последний},""",
     """return web.json_response({**_CACHE["data"], "cached": True},"""),
    ("чек-лист «ждёт» — всегда нет", wr, "_report_last",
     """"wait": own._wallet_report_wait(datetime.now(own.DUBAI_TZ), at) is not None}""", """"wait": False}"""),
    ("момент отчёта — местным временем", wr, "_report_last", "at.astimezone(timezone.utc).isoformat()", "at.astimezone(own.DUBAI_TZ).isoformat()"),
)

ПОРЧИ_СТРАНИЦЫ = (
    ("выручка карточки — по заказам, а не книги", "const v = s.base != null && !x.live ? s.base : x.net;", "const v = x.net;"),
    ("выручка карточки — книги и при идущей смене", "const v = s.base != null && !x.live ? s.base : x.net;", "const v = s.base != null ? s.base : x.net;"),
    ("слово «Не распределено» — как «Распределено»", """if(st === 'ready') return '<span class="rh-st gold">Не распределено</span>';""",
     """if(st === 'ready') return '<span class="rh-st gold">Распределено</span>';"""),
    ("«Смена идёт» не видно", "const sub = x.live ? 'Смена идёт' : all ?", "const sub = all ?"),
    ("недобор не выделен", "const warn = !x.live && all && x.got < all;", "const warn = false;"),
    ("«Вчера» нет", "  if(t && Date.parse(t + 'T12:00:00Z') - Date.parse(day + 'T12:00:00Z') === 86400000) return 'Вчера';\n", ""),
    ("«Собрал по факту» — как «По приложению»", "s.src === 'manual' ? 'Собрал по факту'", "s.src === 'manual' ? 'По приложению'"),
    ("крипта дня не видна", "+s.cr_in ? `<dd class=\"rh-cr\">+\\u00a0криптой ${fbFmt(s.cr_in)}</dd>` : ''", "''"),
    ("крипта дня — в ячейке «ЧП», а не «РП»",
     "${cell('РП', s.collected, +s.cr_in ? `<dd class=\"rh-cr\">+\\u00a0криптой ${fbFmt(s.cr_in)}</dd>` : '')}${cell('ЧП', s.np_plus)}",
     "${cell('РП', s.collected)}${cell('ЧП', s.np_plus, +s.cr_in ? `<dd class=\"rh-cr\">+\\u00a0криптой ${fbFmt(s.cr_in)}</dd>` : '')}"),
    ("у крипты дня нет знака «+»", "<dd class=\"rh-cr\">+\\u00a0криптой ${", "<dd class=\"rh-cr\">криптой ${"),
    ("«Вернуть» никуда не ведёт", """onclick="crHistDistUndo('${x.day}')">""", """onclick="">"""),
    ("кого ждём — не видно", "const ждём = st === 'wait' && (s.wait || []).length ?", "const ждём = false ?"),
    ("кто вернул распределение — не видно", "const вернули = s.undo_at ?", "const вернули = false ?"),
    ("выручка дня строкой и при идущей смене", "const base = s.base != null && !x.live ?", "const base = s.base != null ?"),
    ("«вернули» у района не видно", "r.back_at ? [`вернули ${crHistWhen(r.back_at)}`, crHistWho(r.back_by)] : []", "[]"),
    ("район на смене — с суммой", "${live ? '—' : `${sdcMoney(r.net)}<small>AED</small>`}", "${`${sdcMoney(r.net)}<small>AED</small>`}"),
    ("отмена — без вида истории по дням", "{day, as: _meName(), window: 30, view: 'days'}", "{day, as: _meName(), window: 30}"),
    ("отмена — книга месяца не обновляется", "  if(r && r.book) fbApply(r.book);\n  FB_CR_AT = 0; CKL = null; CKL_CNT = null; cklRefresh();",
     "  FB_CR_AT = 0; CKL = null; CKL_CNT = null; cklRefresh();"),
    ("отмена — значок вкладки не перечитывается", "FB_CR_AT = 0; CKL = null; CKL_CNT = null; cklRefresh();", "FB_CR_AT = 0; CKL = null;"),
    ("устаревшая отмена — история не перечитывается", "    if(code === 'not_confirmed') crHistFresh();\n", ""),
    ("назад со дня — мимо списка", "  CRH.day = day;\n  ACC_BACK = crHistDayBack;\n", "  CRH.day = day;\n"),
    ("назад в список — наверх, а не на то же место", "if(mid) mid.scrollTop = CRH.pos || 0;", "if(mid) mid.scrollTop = 0;"),
    ("назад из истории — не на этап «Распределение»", "if(from2){ CR_GO = 2; CR_DIRECT = direct; }", "if(from2){ CR_DIRECT = direct; }"),
    ("назад из истории — стрелка этапа теряется", "ACC_BACK = (from2 ? CRH.back2 : CRH.back) || null;", "ACC_BACK = null;"),
    ("пока едет — пусто", """${'<div class="rh-day rh-sk"></div>'.repeat(4)}""", ""),
    ("сбой — пусто", "if(crHistOn() && !CRH.data) mid.innerHTML = `<div data-rh>${loadFail('crHistLoad()')}</div>`;",
     "if(false) mid.innerHTML = '';"),
    ("день пропал — стрелка остаётся у дня", "if(CRH.day && !crHistDay(CRH.day)){ CRH.day = ''; ACC_BACK = crHistBack; }",
     "if(CRH.day && !crHistDay(CRH.day)){ CRH.day = ''; }"),
    ("шапка — всегда «за 30 дней»", "t && f && t - f < 29 * 86400000 ?", "false ?"),
    ("пустая история без слов", """'<div class="rh" data-rh><div class="rh-none">Выручки ещё не было</div></div>'""", """'<div class="rh" data-rh></div>'"""),
    ("пометка: «сегодня» — датой", "day === сегодня ? 'сегодня'", "false ? 'сегодня'"),
    ("пометка: «вчера» — датой", ": day === вчера ? 'вчера'", ": false ? 'вчера'"),
    ("пометка не красная, когда ждём", "${r.wait ? ' late' : ''}", ""),
    ("отчётов не было — пометка пустая", "let t = 'отчёт ещё не загружали';", "let t = '';"),
    ("пометки нет — подпись пустая", "if(m) el.innerHTML = m; else el.textContent = прежнее;", "if(m) el.innerHTML = m; else el.textContent = '';"),
)


async def прогон(src=None):
    """Весь сценарий; провалы — список имён."""
    if src is None:
        src = open(PAGE, encoding="utf-8").read()
    до = len(FAIL)
    try:
        await сценарий(src)
    except Exception as e:                                   # noqa: BLE001
        FAIL.append(f"упал: {type(e).__name__}: {e}")
    провалы = FAIL[до:]
    del FAIL[до:]
    return провалы


async def main():
    src = open(PAGE, encoding="utf-8").read()
    провалы = await прогон(src)
    if провалы:
        print(f"\nПРОВАЛЕНО {len(провалы)} из {ВСЕГО[0]}: {провалы}")
        return 1
    пунктов = ВСЕГО[0]
    if "--без-порч" in sys.argv:
        print(f"\nВСЁ СОШЛОСЬ — {пунктов} из {пунктов}")
        return 0
    шапка("── Д. Чуткость: нарочно испорченные правила ───────────────────────")
    не_пойманы, упали = [], []
    ТИХО[0] = True
    for имя, mod, функция, a, b in ПОРЧИ_СЕРВЕРА:
        было = _подмена(mod, функция, a, b)
        try:
            п = await прогон(src)
        finally:
            setattr(mod, функция, было)
        ТИХО[0] = False
        упал = [x for x in п if x.startswith("упал")]
        print(("  ok  " if п and not упал else "  FAIL") + f" сервер: {имя} — провалов {len(п)}" + (f" (упал: {упал[0][:120]})" if упал else ""), flush=True)
        ТИХО[0] = True
        (упали if упал else не_пойманы if not п else []).append(имя)
    for имя, a, b in ПОРЧИ_СТРАНИЦЫ:
        if src.count(a) != 1:
            ТИХО[0] = False
            print(f"  FAIL страница: {имя} — образец встречается {src.count(a)} раз", flush=True)
            ТИХО[0] = True
            не_пойманы.append(имя)
            continue
        п = await прогон(src.replace(a, b))
        ТИХО[0] = False
        упал = [x for x in п if x.startswith("упал") or x.startswith("Б0 ")]
        print(("  ok  " if п and not упал else "  FAIL") + f" страница: {имя} — провалов {len(п)}" + (f" (упал: {упал[0][:120]})" if упал else ""), flush=True)
        ТИХО[0] = True
        (упали if упал else не_пойманы if not п else []).append(имя)
    п = await прогон(src)
    ТИХО[0] = False
    eq(f"Д все {len(ПОРЧИ_СЕРВЕРА) + len(ПОРЧИ_СТРАНИЦЫ)} порч пойманы провалом пункта", не_пойманы, [])
    eq("Д ни одна порча не уронила прогон", упали, [])
    eq("Д после возврата правил сценарий снова чистый", п, [])
    if FAIL:
        print(f"\nПРОВАЛЕНО: {FAIL}")
        return 1
    print(f"\nВСЁ СОШЛОСЬ — {пунктов} пунктов, порч {len(ПОРЧИ_СЕРВЕРА) + len(ПОРЧИ_СТРАНИЦЫ)}, все пойманы")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
