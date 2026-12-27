"""«История сбора» → «Вернуть»: район после возврата снова к получению.

Дыра найдена 13 дек 2026 при работе над раскладом записи истории (f0046a7);
владелец о ней не писал, была она с первого дня «Вернуть» (4 ноя 2026).

Что было. У района за день страницы своих денег нет, есть перенос прошлых дней.
«Получил» целиком помечает дни переноса (via — этой страницей), пустые дни
переноса тоже, и ставит отметку дню страницы. История пустые дни не показывает,
страница шлёт в «Вернуть» только показанные — и у возвращённой записи оставались
отметки пустых дней и отметка дня страницы. Она и держала район на этой странице
«Выручка собрана»: возвращённый день снова в переносе, а денег на экране нет и
«Получил» нажать не на чем, пока не сменятся сутки. Хуже того: открылась после
этого смена района — и выручка самого дня страницы числилась полученной, хотя её
никто не получал (день готов к распределению, в перенос следующих дней не едет).

Теперь. «Вернуть» снимает названные дни, а с ними — оставшиеся отметки «Получил
целиком» этой страницы (отметку её дня и via), когда ни одного дня с деньгами
они больше не держат. Остался день с деньгами — не трогаются. Отметки «за день»
(solo) лишними не снимаются. Ничего не вернули — ничего не снимается.

С 19 дек 2026 история одна и по дням («История выручки»): «Вернуть выручку» —
на странице района за день, и возвращает нажатие «Получил» целиком (все его
дни, whole); ручка с whole снимает с ними и остальные отметки того же нажатия.

Исполняется настоящее. Сервер — ручки STAR на базе в памяти (mongomock):
cash-round, checklist/mark, cash-round/history, cash-round/days, cash-round/back,
cash-round/later, cash-round/fact, cash-round/detail. Страница — функции из
owner/index.html в node на малом DOM: карточка района, кнопки «Получил за …» и
«Забрать за …», подпись вкладки «Сбор», плитка «Сбор» хаба «Финансов», район дня
«Истории выручки» и «Вернуть выручку» на странице района. Нажатие
исполняет onclick кнопки; запрос, который страница при этом послала, уходит в
настоящую ручку, и следующий экран рисуется на её ответе. Ожидаемые числа набраны
от руки по списку внесённого.

Имена выдуманные, районы настоящие. Тест ничего никуда не шлёт: ключи ботов и
адрес базы обнуляются до загрузки кода.

    python3 tools/test_cash_back_whole.py
    AMBAR_PAGE=/путь/к/другой/owner/index.html python3 tools/test_cash_back_whole.py
"""
import asyncio, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from datetime import date, datetime, timedelta, timezone              # noqa: E402
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, owner_routes as own, config_staff as staff, owner_auth     # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL, ВСЕГО = [], [0]


def eq(имя, дали, ждём):
    ок = дали == ждём
    ВСЕГО[0] += 1
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
owner_auth.install_alerter(None)


def день(n):
    """n-й день ноября 2026 (0 и меньше — октябрь)."""
    return (date(2026, 11, 1) + timedelta(days=n - 1)).isoformat()


D1, D2, D3, P, N = день(1), день(2), день(3), день(4), день(5)       # P — сегодня, страница сбора; N — завтра
СЕГОДНЯ = [P]
own._biz_date = lambda *_: date.fromisoformat(СЕГОДНЯ[0])
ОПЕР = "Тест-оператор"
ВОДИТЕЛЬ = {"jvc": "Тест-водитель А", "bbay": "Тест-водитель Б", "silicon": "Тест-водитель В",
            "alguses": "Тест-водитель Г", "tecom": "Тест-водитель Д"}
РЕЕСТР = [{"name": n, "district": o, "operator": ОПЕР} for o, n in ВОДИТЕЛЬ.items()]
staff.drivers = lambda all=False: list(РЕЕСТР)
staff.all_drivers = lambda: list(РЕЕСТР)
staff.is_away = lambda n: False
staff.base_district = lambda n: next((d["district"] for d in РЕЕСТР if d["name"] == n), "")
staff.base_operator = lambda d: ОПЕР
staff.is_test_driver = lambda n: False
staff.test_driver_names = lambda: set()


async def _sync(*a, **k):
    return None


staff.sync = _sync
staff.DISPLAY_NAMES[1] = "Старший"
MEAL = staff.meal_of({"working": True})
NOW = datetime.now(timezone.utc)
MARK, ROUND, HIST, BACK, LATER, FACT, DETAIL, DAYS = (
    "/api/owner/checklist/mark", "/api/owner/cash-round", "/api/owner/cash-round/history",
    "/api/owner/cash-round/back", "/api/owner/cash-round/later", "/api/owner/cash-round/fact",
    "/api/owner/cash-round/detail", "/api/owner/cash-round/days")
B1, B2, B3, B4, B5 = (own.OFFICE_CODES[o] for o in ("jvc", "bbay", "silicon", "alguses", "tecom"))
НОМЕР = [0]


async def _все_заказы(since_iso=None, **k):
    """Как db.orders_from: заказы с названного момента (в базе — то же сравнение строк времени)."""
    return {o["order_id"]: o async for o in db._db.orders.find({}, {"_id": 0})
            if since_iso is None or str(o.get("timestamp") or "") >= str(since_iso)}


async def мир(имя, сегодня=P, с=D1):
    """Чистая база на сюжет; перенос считается с дня «с», сегодня — «сегодня»."""
    db._db = AsyncMongoMockClient()[f"ambar_cash_back_{имя}"]
    db.orders_from = _все_заказы
    own.CASH_CARRY_FROM = с
    СЕГОДНЯ[0] = сегодня


async def заказ(d, район, сумма):
    """Доставленный заказ наличными за учётный день d; везёт водитель этого района."""
    НОМЕР[0] += 1
    hm = f"09:{НОМЕР[0] % 60:02d}"
    await db._db.orders.insert_one({
        "order_id": f"z{НОМЕР[0]}", "status": "delivered", "driver": ВОДИТЕЛЬ[район], "office_id": район,
        "payment_method": "cash", "items": [], "total": сумма, "tip": 0, "day": d,
        "timestamp": f"{d}T{hm}:00", "confirmed_at": f"{d}T{hm}:00", "delivered_at": f"{d}T{hm}:40"})


async def отметки(oid):
    """Отметки сбора района по всем дням базы: {} — «Получил» на странице этого дня,
    via / solo — с какой страницы, later — «Соберу завтра»."""
    out = {}
    async for doc in db._db.checklist.find({}):
        m = (doc.get("items") or {}).get(f"cash:{oid}")
        if m:
            out[doc["day"]] = ({k: m[k] for k in ("via", "solo", "later") if m.get(k)}
                               if m.get("done") or m.get("later") else {"?": m})
    return dict(sorted(out.items()))


async def журнал(oid):
    ev = [e async for e in db._db.cash_events.find({"district": oid})]
    ev.sort(key=lambda e: str(e.get("at") or ""))
    return [(e.get("kind"), e.get("mode"), e.get("page"), e.get("days")) for e in ev]


def _назад(iso, минут):
    try:
        return (datetime.fromisoformat(str(iso)) - timedelta(minutes=минут)).isoformat()
    except ValueError:
        return iso


async def прошло(минут):
    """Прошло столько минут: время всех записей журнала и отметок сбора уходит назад."""
    async for e in db._db.cash_events.find({}):
        await db._db.cash_events.update_one({"_id": e["_id"]}, {"$set": {"at": _назад(e.get("at"), минут)}})
    async for doc in db._db.checklist.find({}):
        items = doc.get("items") or {}
        for k, m in items.items():
            if k.startswith("cash") and isinstance(m, dict) and m.get("at"):
                m["at"] = _назад(m["at"], минут)
        await db._db.checklist.update_one({"_id": doc["_id"]}, {"$set": {"items": items}})


async def слепок():
    """Вся база строкой — чтобы увидеть любую запись, сделанную ручкой."""
    out = {}
    for c in sorted(await db._db.list_collection_names()):
        out[c] = sorted([json.dumps(d, sort_keys=True, default=str, ensure_ascii=False) async for d in db._db[c].find({})])
    return json.dumps(out, sort_keys=True, ensure_ascii=False)


# ── страница: настоящие функции в node ─────────────────────────────────────────
def _fn(src, head):
    """Функция целиком: от заголовка до первой «}» в начале строки."""
    m = re.search(r"^" + re.escape(head) + r".*?\n\}\n", src, re.S | re.M)
    return m.group(0) if m else None


def _line(src, head):
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


def _const(src, head):
    """Стрелочная функция в несколько строк: от заголовка до строки, что кончается на «};»."""
    m = re.search(r"^" + re.escape(head) + r".*?\};\n", src, re.S | re.M)
    return m.group(0) if m else None


УЗЕЛ = r"""
const F = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const tick = () => new Promise(r => setImmediate(r));
const TOAST = [], SENT = [];
let RENDERS = 0;
const unesc = s => String(s).replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
// ── маленький DOM: дерево из разметки, выборка «.класс тег.класс» ──
const VOID = new Set(['input', 'br', 'img', 'hr']);
function node(tag, attrs){
  const cls = new Set(String(attrs.class || '').split(/\s+/).filter(Boolean));
  const e = {tag, attrs, kids: [], parent: null, id: attrs.id || '', has: c => cls.has(c)};
  Object.defineProperty(e, 'innerHTML', {set: h => { e.kids = []; build(e, String(h)); }, get: () => ''});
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
const BODY = node('body', {});
// ── окружение страницы ──
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}};
const luc = (n, cls) => '<svg data-i="' + n + '"' + (cls ? ' class="' + cls + '"' : '') + '></svg>';
const fmt = v => String(Math.round(v || 0));
const _toast = t => { TOAST.push(t); };
const ASK = []; const askYes = async t => { ASK.push(t); return true; };
const document = {getElementById: id => id === 'accMid' ? BODY : null};
let CR = F.cr || null, CR_OPEN = new Set(), CR_BUSY = false, CKL = 1, FB_CR_AT = 1;
let CRD = {open: false};
let SDC = {open: new Set(), days: new Set(), calc: new Set(), stage: 1};
let CR_DRV_OPEN = new Set();
let CRH = {open: true, data: F.days || null, busy: false, day: F.day || ''};
let CRB = {open: false, ev: null, data: null, pos: 0, at: 0}, BACKS = 0;
// после возврата — назад на страницу дня (crBrkBack): здесь — заглушкой; расклад дней — не здесь
const crBrkBack = () => { BACKS++; }, crHistOn = () => false, crBrkDay = () => '';
const FB = {months: {}, month: ''};
let FB_CR = F.cr || null, FB_CR_ERR = false, CR_BOOK = 0;      // книга в пути — не здесь (test_dist_open.py)
const _dayIsoFor = () => (F.cr || {}).today || '';
const fbDayT = d => d;
const crRender = () => { RENDERS++; }, crBookDrop = () => {}, crHistRender = () => {};
const ownerApi = {ownerFetch: async (url, o) => { o = o || {}; SENT.push([o.method || 'GET', url, o.body || null]);
  return url === '/api/owner/cash-round' ? F.cr : {ok: true, removed: ['—'], events: []}; }};
function run(el, code){ return (function(){ return eval(code); }).call(el); }
/*КУСКИ*/
(async () => {
  const out = {};
  if(F.tab){ BODY.innerHTML = crSteps(1); out.tab = text(all(BODY, 'small')[0]); }
  if(F.tile){ BODY.innerHTML = fhCollectionTile();
    const b = all(BODY, 'button')[0];
    out.tile = {left: text(all(BODY, '.fh-left strong')[0]), label: unesc((b && b.attrs['aria-label']) || '')}; }
  if(F.district){
    const x = (CR.districts || []).find(d => d.id === F.district);
    BODY.innerHTML = sdcDistrict(x);
    const card = BODY.kids.find(k => typeof k !== 'string');
    const t = sel => text(all(card, sel)[0]);
    const days = all(card, '.sc-day').map(d => ({title: text(all(d, '.sc-day-heading strong')[0]), small: text(all(d, '.sc-day-heading small')[0]) || '',
      money: text(all(d, '.sc-day-money strong')[0]), btn: all(d, '.sc-day-receive').map(b => text(b))}));
    out.view = {kind: card.tag === 'details' ? 'раскрывается' : card.has('sc-collected') ? 'собрана' : 'другое',
      status: t('.sc-summary-status') || '', closed: t('.sc-closed-money') || '', totals: t('.sc-district-totals') || '', carry: t('.sc-carryover') || '',
      days: days.map(d => d.title), got: days.filter(d => /получено/.test(d.small)).map(d => d.title),
      money: days.map(d => d.money), day_btn: days.flatMap(d => d.btn), main: all(card, '.sc-district-actions button').map(b => text(b))};
    if(F.press){
      const b = [...all(card, '.sc-district-actions button'), ...all(card, '.sc-day-receive')].find(k => text(k) === F.press);
      out.pressed = !!b;
      if(b){ await run(b, unesc(b.attrs.onclick || '')); await tick(); }
    }
  }
  if(F.days){
    // страница дня «Истории выручки»: район дня; нажатие — его расклад, вверху «Вернуть выручку»
    const x = (F.days.days || []).find(d => d.day === F.day) || {districts: []};
    const r = (x.districts || []).find(k => k.id === F.row);
    BODY.innerHTML = r ? crHistDRow(r) : '';
    out.row = {text: text(BODY), st: text(all(BODY, '.rh-st')[0]), press: r ? r.press : null};
    if(r){
      CRB = {open: true, ev: {...r, day: x.day}, data: {net: r.net, tips: r.tips, days: []}, pos: 0, at: 0};
      crBrkRender();
      const b = all(BODY, '.rh-act')[0];
      out.btn = b ? text(b) : null;
      if(F.back_press && b){ out.pressed = true; await run(b, unesc(b.attrs.onclick || '')); await tick(); await tick(); }
    }
  }
  out.ask = ASK.slice(); out.backs = BACKS;
  out.sent = SENT.filter(s => s[0] === 'POST'); out.toast = TOAST.slice(); out.renders = RENDERS;
  process.stdout.write(JSON.stringify(out));
})().catch(e => { process.stdout.write(JSON.stringify({error: String(e && e.stack || e)})); });
"""

КУСКИ = None


def куски():
    global КУСКИ
    if КУСКИ is None:
        src = open(PAGE, encoding="utf-8").read()
        части = {
            "escS": _line(src, "function escS(s){"),
            "pluralize": _fn(src, "function pluralize(n, one, few, many){"),
            "_dayName": _const(src, "const _dayName = d => {"),
            "_utcDate": _fn(src, "function _utcDate(iso){"),
            "_hm": _const(src, "const _hm = iso => {"),
            "sdcMoney": _line(src, "function sdcMoney(v){"),
            "sdcAed": _line(src, "function sdcAed(v, cls){"),
            "sdcDistrict": _fn(src, "function sdcDistrict(x){"),
            "SDC_GOT": _line(src, "const SDC_GOT = "),
            "sdcGotCard": _fn(src, "function sdcGotCard(x, sub){"),
            "sdcDay": _fn(src, "function sdcDay(x, dd, ждут, n){"),
            "sdcDrivers": _fn(src, "function sdcDrivers(x, dd, rows, bad){"),
            "sdcDriver": _fn(src, "function sdcDriver(r, day){"),
            "sdcCalc": _fn(src, "function sdcCalc(x, dd){"),
            "sdcExpenses": _fn(src, "function sdcExpenses(x, carry, pendN){"),
            "sdcItem": _fn(src, "function sdcItem(e){"),
            "crTakeDay": _fn(src, "async function crTakeDay(id, day, done){"),
            "crToggle": _fn(src, "async function crToggle(id){"),
            "crLater": _fn(src, "async function crLater(id, on){"),
            "_tsMs": _const(src, "const _tsMs = x => {"),
            "_slDay": _line(src, "const _slDay = "),
            "crHistDays": _fn(src, "function crHistDays(days){"),
            "crHistDay": _line(src, "function crHistDay(day){"),
            "crHistWhen": _line(src, "function crHistWhen(iso){"),
            "crHistWho": _line(src, "function crHistWho(v){"),
            "crHistDRow": _fn(src, "function crHistDRow(r){"),
            "crBrkRender": _fn(src, "function crBrkRender(){"),
            "crHistUndo": _fn(src, "async function crHistUndo(){"),
            # подпись вкладки «Сбор»
            "crSteps": _fn(src, "function crSteps(stage){"),
            "crDistState": _fn(src, "function crDistState(){"),
            "crDistDays": _fn(src, "function crDistDays(){"),
            "crWait": _line(src, "function crWait(){"),
            "crDayInfo": _line(src, "function crDayInfo(day){"),
            "crDayReady": _line(src, "function crDayReady(day){"),
            "crDistBook": _line(src, "function crDistBook(day){"),
            "crDayBookWait": _line(src, "function crDayBookWait(day){"),
            "crDayOpen": _line(src, "function crDayOpen(day){"),
            "fbFmt": _fn(src, "function fbFmt(n){"),
            "fbBook": _line(src, "function fbBook(month){"),
            "fbDayOf": _line(src, "function fbDayOf(book, day){"),
            # плитка «Сбор» хаба «Финансов»
            "fbCrcDays": _fn(src, "function fbCrcDays(c){"),
            "fbCrcState": _fn(src, "function fbCrcState(){"),
            "fhCollectionTile": _fn(src, "function fhCollectionTile(){"),
        }
        нет = [k for k, v in части.items() if not v]
        eq("функции карточки района, вкладки, плитки и истории найдены на странице", нет, [])
        КУСКИ = "" if нет else "\n".join(части.values())
    return КУСКИ


def страница(**F):
    """Исполнить страницу на ответе сервера: карточка района (и нажатие в ней), подпись вкладки
    «Сбор», плитка хаба, район дня в «Истории выручки» (и «Вернуть выручку» на его странице)."""
    код = куски()
    if not код:
        return {}
    with tempfile.TemporaryDirectory() as tmp:
        js, fx = os.path.join(tmp, "page.js"), os.path.join(tmp, "f.json")
        open(js, "w", encoding="utf-8").write(УЗЕЛ.replace("/*КУСКИ*/", код))
        json.dump(F, open(fx, "w", encoding="utf-8"), ensure_ascii=False, default=str)
        p = subprocess.run(["node", js, fx], capture_output=True, text=True, timeout=60)
    try:
        r = json.loads(p.stdout)
    except Exception:
        r = {"error": (p.stderr or p.stdout)[-700:]}
    if r.get("error"):
        eq("страница исполнилась", r.get("error"), None)
        return {}
    return r


async def main():
    app = web.Application(); own.setup(app)
    async with TestClient(TestServer(app)) as cl:
        ВХОД = {"Authorization": "tma 1"}

        async def get(p, **q):
            r = await cl.get(p, params=q, headers=ВХОД)
            try:
                return await r.json()
            except Exception:
                return {}

        async def post(p, b):
            r = await cl.post(p, json=b, headers=ВХОД)
            try:
                j = await r.json()
            except Exception:
                j = {}
            return r.status, (j if isinstance(j, dict) else {})

        async def сбор(d=None):
            return await get(ROUND, day=d or СЕГОДНЯ[0])

        async def история():
            return await get(HIST, days=30, kind="cash")

        def рн(cr, oid):
            return next((x for x in cr.get("districts") or [] if x["id"] == oid), {})

        def экран(cr, oid):
            """Карточка района, подпись вкладки «Сбор» и плитка хаба — на одном ответе сервера."""
            r = страница(cr=cr, district=oid, tab=True, tile=True)
            return r.get("view") or {}, r.get("tab"), (r.get("tile") or {}).get("left")

        async def нажать(cr, oid, кнопка):
            """Нажать кнопку карточки на настоящей странице и отправить её запрос в настоящую ручку."""
            r = страница(cr=cr, district=oid, press=кнопка)
            коды = []
            for _метод, url, body in r.get("sent") or []:
                st, _ = await post(url, body)
                коды.append(st)
            return r, коды

        async def вернуть(oid, день):
            """«Вернуть выручку» на настоящей странице: «История выручки» по дням (настоящий ответ
            /cash-round/days) → день → район → его страница → «Вернуть выручку»; запрос страницы —
            в настоящую ручку. Отвечает: что сделала страница, район дня, статус и ответ ручки."""
            r = страница(days=await get(DAYS, days=30), day=день, row=oid, back_press=True)
            ответы = [await post(url, body) for _метод, url, body in r.get("sent") or []]
            st, back = ответы[0] if ответы else (0, {})
            return r, r.get("row") or {}, st, back

        def возврат(oid, page, days):
            """Запрос «Вернуть выручку» страницы: нажатие целиком, ответ — историей по дням."""
            return [["POST", BACK, {"district": oid, "page": page, "days": days, "whole": True, "window": 30, "view": "days"}]]

        def запись(hist, oid, kind="got", page=None, mode=None):
            return next((e for e in hist.get("events") or [] if e["district"] == oid and e["kind"] == kind
                         and (page is None or e["page"] == page) and (mode is None or e["mode"] == mode)), {})

        def дни(e):
            return [d["day"] for d in e.get("days") or []]

        def перенос(x):
            return [(c["day"], c["net"]) for c in x.get("carry") or []]

        def готовность(cr, d):
            x = next((z for z in cr.get("days") or [] if z["day"] == d), None)
            return (x["ready"], x["wait"], x["got"]) if x else None

        def счёт(cr):
            return (cr.get("done"), cr.get("need"), cr.get("all_done"), cr.get("settled"))

        def события(hist, oid):
            return [(e["kind"], e["mode"], дни(e), e["left"], e["active"], e["net"]) for e in hist.get("events") or [] if e["district"] == oid]

        ВСЕ = lambda: {D1: {"via": P}, D2: {"via": P}, D3: {"via": P}, P: {}}       # «Получил» целиком со страницы P

        print("── А. Случай из задачи: у района за день страницы своих денег нет, есть перенос ──")
        await мир("a")
        await заказ(D2, "bbay", 800)          # B2: деньги только за 2 ноября
        await заказ(P, "jvc", 1000)           # B1: свои деньги сегодня
        await заказ(D3, "silicon", 500)       # B3: перенос за 3 ноября
        cr = await сбор()
        b = рн(cr, "bbay")
        v, вкладка, плитка = экран(cr, "bbay")
        до_сервер = (b.get("empty"), b.get("done"), b.get("net"), перенос(b), b.get("net_all"), b.get("later"))
        до_карточка = (v.get("kind"), v.get("days"), v.get("money"), v.get("main"), v.get("totals"), v.get("carry"))
        eq("сервер: своих денег за день страницы нет, в переносе 2 ноября — 800", до_сервер, (False, False, 0, [(D2, 800)], 800, False))
        eq("счёт страницы: три района к получению, получено ноль", счёт(cr), (0, 3, False, False))
        eq("карточка B2: раскрывается, один день, «Получил за 02.11»", до_карточка,
           ("раскрывается", ["2 ноября"], ["800"], ["Получил за 02.11", "Соберу завтра"], "Чаевые 0 AED Выручка 800 AED", "Из них 800 AED за 2 ноября"))
        eq("вкладка «Сбор» — «0 из 3 районов», плитка хаба — «осталось 3»", (вкладка, плитка), ("0 из 3 районов", "3"))
        eq("2 ноября ждёт B2", готовность(cr, D2), (False, [B2], []))
        соседи_до = {o: рн(cr, o) for o in ("jvc", "silicon", "alguses", "tecom")}
        расклад_до = await get(DETAIL, district="bbay", days=D2)
        eq("расклад 2 ноября (ручка расклада записи): выручка 800", (расклад_до.get("net"), [d.get("day") for d in расклад_до.get("days") or []]), (800, [D2]))

        r, коды = await нажать(cr, "bbay", "Получил за 02.11")
        eq("«Получил за 02.11»: страница послала одну отметку района, ручка приняла", (r.get("pressed"), r.get("sent"), коды),
           (True, [["POST", MARK, {"day": P, "item": "cash:bbay", "done": True}]], [200]))
        eq("отметки: три дня переноса этой страницей (и пустые) и день страницы", await отметки("bbay"), ВСЕ())
        cr = await сбор()
        b = рн(cr, "bbay")
        v, вкладка, плитка = экран(cr, "bbay")
        eq("сервер: район получен, счёт 1 из 3", (b.get("done"), счёт(cr), готовность(cr, D2)), (True, (1, 3, False, False), (True, [], [B2])))
        eq("карточка: прочерк и «Выручка собрана», не раскрывается, кнопок нет", (v.get("kind"), v.get("closed"), v.get("status"), v.get("days"), v.get("main")),
           ("собрана", "—", "Выручка собрана", [], []))
        eq("вкладка — «1 из 3 районов», плитка — «осталось 2»", (вкладка, плитка), ("1 из 3 районов", "2"))

        hist = await история()
        e = запись(hist, "bbay")
        eq("история: «Получил» со страницы 4 ноября за 2 ноября — 800, держит его", (e.get("mode"), e.get("page"), дни(e), e.get("left"), e.get("active"), e.get("net"), e.get("by")),
           ("all", P, [D2], [D2], True, 800, "Старший"))
        r, строка, st, back = await вернуть("bbay", D2)
        eq("2 ноября в «Истории выручки»: B2 — «получено», нажатие — этот день; на странице района «Вернуть выручку» и вопрос — день и сумма",
           (all(s in строка.get("text", "") for s in ("B2", "Бизнес Бей", "800")), строка.get("st"), строка.get("press"), r.get("btn"), r.get("ask")),
           (True, "получено", [D2], "Вернуть выручку", ["Вернуть выручку B2 Бизнес Бей за 2 ноября — 800 AED?"]))
        eq("«Вернуть выручку» шлёт возврат нажатия — 2 ноября, целиком", (r.get("pressed"), r.get("sent")), (True, возврат("bbay", P, [D2])))
        eq("страница говорит «снова к получению»", r.get("toast"), ["B2 Бизнес Бей · вернули за 2 ноября — снова к получению"])
        eq("ручка: вернула 2 ноября, с ним сняла отметки дней без денег — пустых дней переноса и дня страницы", (st, back.get("removed"), back.get("extra")), (200, [D2], [D1, D3, P]))
        eq("отметок района не осталось", await отметки("bbay"), {})
        eq("журнал: «получил» и «вернул» — одни и те же четыре дня", await журнал("bbay"), [("got", "all", P, [D1, D2, D3, P]), ("back", "hist", P, [D1, D2, D3, P])])
        eq("история нажатий: «Вернул за 2 ноября — 800», «Получил» больше ничего не держит", события(await история(), "bbay"),
           [("back", "hist", [D2], [], False, 800), ("got", "all", [D2], [], False, 800)])
        рд = next((k for x in back.get("days") or [] if x["day"] == D2 for k in x.get("districts") or [] if k["id"] == "bbay"), {})
        eq("ответ ручки — история по дням: 2 ноября B2 снова ждём, вернул — Старший", (рд.get("state"), рд.get("back_by"), bool(рд.get("back_at")), рд.get("press")),
           ("wait", "Старший", True, []))

        cr = await сбор()
        b = рн(cr, "bbay")
        v, вкладка, плитка = экран(cr, "bbay")
        eq("ПОСЛЕ «ВЕРНУТЬ» — сервер: район не получен, 2 ноября снова в переносе, 800 к получению",
           (b.get("empty"), b.get("done"), b.get("net"), перенос(b), b.get("net_all"), b.get("later")), до_сервер)
        eq("ПОСЛЕ «ВЕРНУТЬ» — карточка: снова сумма и «Получил за 02.11», как до нажатия",
           (v.get("kind"), v.get("days"), v.get("money"), v.get("main"), v.get("totals"), v.get("carry")), до_карточка)
        eq("счёт страницы снова 0 из 3, вкладка и плитка — тоже", (счёт(cr), вкладка, плитка), ((0, 3, False, False), "0 из 3 районов", "3"))
        eq("2 ноября снова ждёт B2 — распределить его нельзя", готовность(cr, D2), (False, [B2], []))
        eq("остальные районы страницы — как были", {o: рн(cr, o) for o in соседи_до} == соседи_до, True)
        eq("расклад возвращённой записи — те же числа", await get(DETAIL, district="bbay", days=D2) == расклад_до, True)

        СЕГОДНЯ[0] = N
        crN = await сбор(N)
        bN = рн(crN, "bbay")
        vN, _, _ = экран(crN, "bbay")
        eq("страница следующего дня: 2 ноября в переносе, «Получил за 02.11»", (bN.get("done"), bN.get("empty"), перенос(bN), bN.get("net_all"), vN.get("main")),
           (False, False, [(D2, 800)], 800, ["Получил за 02.11", "Соберу завтра"]))
        bD = рн(await сбор(D2), "bbay")
        eq("страница самого 2 ноября: 800 своей выручкой, не получено", (bD.get("done"), bD.get("net"), перенос(bD)), (False, 800, []))
        СЕГОДНЯ[0] = P

        await прошло(10)
        cr = await сбор()
        r, коды = await нажать(cr, "bbay", "Получил за 02.11")
        cr = await сбор()
        b = рн(cr, "bbay")
        v, вкладка, плитка = экран(cr, "bbay")
        eq("повторное «Получил за 02.11» — снова «Выручка собрана»", (коды, b.get("done"), v.get("kind"), v.get("status"), счёт(cr), вкладка, плитка),
           ([200], True, "собрана", "Выручка собрана", (1, 3, False, False), "1 из 3 районов", "2"))
        eq("отметки — снова те же четыре", await отметки("bbay"), ВСЕ())
        hist = await история()
        eq("история: новое «Получил» держит 2 ноября, прежнее — возвращено", [(x[0], x[3], x[4]) for x in события(hist, "bbay")],
           [("got", [D2], True), ("back", [], False), ("got", [], False)])
        r, строка, st, back = await вернуть("bbay", D2)
        v, вкладка, плитка = экран(await сбор(), "bbay")
        eq("и его можно вернуть ещё раз — так же", (st, back.get("removed"), back.get("extra"), await отметки("bbay"), v.get("main"), вкладка),
           (200, [D2], [D1, D3, P], {}, ["Получил за 02.11", "Соберу завтра"], "0 из 3 районов"))

        print("── Б. Деньги: после «Вернуть» открылась смена района — выручка дня не числится полученной ──")
        await мир("b")
        await заказ(D3, "tecom", 700)
        cr = await сбор()
        r, коды = await нажать(cr, "tecom", "Получил за 03.11")
        cr = await сбор()
        v, вкладка, плитка = экран(cr, "tecom")
        eq("район один: «Получил» закрывает сбор дня — вкладка «Выручка собрана», плитка «осталось 0»", (коды, счёт(cr), вкладка, плитка),
           ([200], (1, 1, True, True), "Выручка собрана", "0"))
        r, строка, st, back = await вернуть("tecom", D3)
        eq("«Вернуть»: 3 ноября и отметки дней без денег", (st, back.get("removed"), back.get("extra"), await отметки("tecom")), (200, [D3], [D1, D2, P], {}))
        cr = await сбор()
        v, вкладка, плитка = экран(cr, "tecom")
        eq("сбор дня снова не закрыт: вкладка «0 из 1 районов», плитка «осталось 1», на карточке «Получил за 03.11»", (счёт(cr), вкладка, плитка, v.get("main")),
           ((0, 1, False, False), "0 из 1 районов", "1", ["Получил за 03.11", "Соберу завтра"]))
        # смена района открылась уже после «Вернуть»
        await db.shift_open(P, "tecom", {"opened_at": NOW, "operator": ОПЕР, "drivers": {ВОДИТЕЛЬ["tecom"]: True}})
        await db.save_driver_day(P, ВОДИТЕЛЬ["tecom"], {"working": True, "shift_open_at": NOW, "shift_close_at": None})
        await заказ(P, "tecom", 900)
        cr = await сбор()
        t = рн(cr, "tecom")
        eq("смена идёт: район не получен, к получению перенос, день страницы ждёт B5", (t.get("shift"), t.get("done"), t.get("got"), t.get("net_all"), готовность(cr, P)),
           ("open", False, False, 700, (False, [B5], [])))
        await db.shift_close(P, "tecom", {"closed_at": NOW, "by_name": ОПЕР})
        await db.save_driver_day(P, ВОДИТЕЛЬ["tecom"], {"shift_close_at": NOW})
        cr = await сбор()
        t = рн(cr, "tecom")
        v, вкладка, плитка = экран(cr, "tecom")
        eq("смену закрыли: выручка дня страницы не получена и к получению вместе с возвращённым днём",
           (t.get("shift"), t.get("done"), t.get("net"), t.get("net_all"), готовность(cr, P), готовность(cr, D3)),
           ("closed", False, 900 - MEAL, 900 - MEAL + 700, (False, [B5], []), (False, [B5], [])))
        eq("карточка: «Сегодня» и 3 ноября, «Получил за 2 дня»; вкладка «0 из 1 районов»", (v.get("kind"), v.get("days"), v.get("money"), v.get("main"), вкладка),
           ("раскрывается", ["Сегодня", "3 ноября"], [str(900 - MEAL), "700"], ["Получил за 2 дня", "Соберу завтра"], "0 из 1 районов"))
        СЕГОДНЯ[0] = N
        tN = рн(await сбор(N), "tecom")
        eq("страница следующего дня: в переносе и день страницы, и возвращённый день", (перенос(tN), tN.get("net_all")), ([(P, 900 - MEAL), (D3, 700)], 900 - MEAL + 700))
        eq("в истории нет «Получил», которое что-то держит у B5", [e["left"] for e in (await история()).get("events") or [] if e["district"] == "tecom" and e["kind"] == "got"], [[]])

        print("── В. У страницы свои деньги и перенос: возвращаются оба дня, пустые отметки — с ними ──")
        await мир("v")
        await заказ(P, "jvc", 1000); await заказ(D2, "jvc", 600)
        cr = await сбор()
        v, _, _ = экран(cr, "jvc")
        eq("карточка: «Сегодня» и 2 ноября, «Получил за 2 дня»", (v.get("days"), v.get("money"), v.get("main")), (["Сегодня", "2 ноября"], ["1000", "600"], ["Получил за 2 дня", "Соберу завтра"]))
        r, коды = await нажать(cr, "jvc", "Получил за 2 дня")
        eq("отметки: день страницы и три дня переноса", (коды, await отметки("jvc")), ([200], ВСЕ()))
        hist = await история()
        e = запись(hist, "jvc")
        eq("история: запись за 2 и 4 ноября — 1 600", (дни(e), e.get("left"), e.get("net")), ([D2, P], [D2, P], 1600))
        r, строка, st, back = await вернуть("jvc", P)
        eq("страница 4 ноября: нажатие — 2 и 4 ноября; шлёт оба дня с деньгами, целиком", (строка.get("press"), r.get("ask"), r.get("sent")),
           ([D2, P], ["Вернуть выручку B1 JVC за 2 ноября, 4 ноября — 1600 AED?"], возврат("jvc", P, [D2, P])))
        eq("ручка: вернула оба дня; пустые дни переноса сняты с ними", (st, back.get("removed"), back.get("extra"), await отметки("jvc")), (200, [D2, P], [D1, D3], {}))
        cr = await сбор()
        j = рн(cr, "jvc")
        v, _, _ = экран(cr, "jvc")
        eq("карточка снова: два дня, 1 600, «Получил за 2 дня»", (j.get("done"), j.get("net_all"), v.get("days"), v.get("main")), (False, 1600, ["Сегодня", "2 ноября"], ["Получил за 2 дня", "Соберу завтра"]))

        print("── Г. Вернули часть дней нажатия (ручкой): что с деньгами — держится ──")
        await мир("g1")
        await заказ(P, "silicon", 400); await заказ(D1, "silicon", 100); await заказ(D3, "silicon", 200)
        st, _ = await post(MARK, {"day": P, "item": "cash:silicon", "done": True})
        eq("у страницы свои деньги: «Получил» целиком", (st, await отметки("silicon")), (200, ВСЕ()))
        st, back = await post(BACK, {"district": "silicon", "page": P, "days": [D1]})
        eq("вернули 1 ноября: остальное нажатие на месте, лишнего не снято", (st, back.get("removed"), back.get("extra"), await отметки("silicon")),
           (200, [D1], [], {D2: {"via": P}, D3: {"via": P}, P: {}}))
        e = запись(back, "silicon")
        eq("в истории «Получил» ещё держит 3 и 4 ноября", (e.get("active"), e.get("left")), (True, [D3, P]))
        st, back = await post(BACK, {"district": "silicon", "page": P, "days": [D3]})
        eq("вернули 3 ноября: день страницы с деньгами — отметки на месте", (back.get("removed"), back.get("extra"), await отметки("silicon")), ([D3], [], {D2: {"via": P}, P: {}}))
        st, back = await post(BACK, {"district": "silicon", "page": P, "days": [P]})
        eq("вернули день страницы — последний с деньгами: пустой 2 ноября снят с ним", (back.get("removed"), back.get("extra"), await отметки("silicon")), ([P], [D2], {}))

        await мир("g2")
        await заказ(D1, "alguses", 300); await заказ(D3, "alguses", 500)
        st, _ = await post(MARK, {"day": P, "item": "cash:alguses", "done": True})
        eq("у страницы своих денег нет, в переносе два дня: «Получил» целиком", (st, await отметки("alguses")), (200, ВСЕ()))
        st, back = await post(BACK, {"district": "alguses", "page": P, "days": [D1]})
        eq("вернули 1 ноября: 3 ноября с деньгами ещё держится — отметки на месте", (st, back.get("removed"), back.get("extra"), await отметки("alguses")),
           (200, [D1], [], {D2: {"via": P}, D3: {"via": P}, P: {}}))
        cr = await сбор()
        a = рн(cr, "alguses")
        eq("район этой страницей ещё получен, 3 ноября — за ним", (a.get("done"), готовность(cr, D3), готовность(cr, D1)), (True, (True, [], [B4]), (False, [B4], [])))
        st, back = await post(BACK, {"district": "alguses", "page": P, "days": [D3]})
        eq("вернули 3 ноября — последний с деньгами: сняты и пустой день переноса, и день страницы", (back.get("removed"), back.get("extra"), await отметки("alguses")), ([D3], [D2, P], {}))
        cr = await сбор()
        a = рн(cr, "alguses")
        v, _, _ = экран(cr, "alguses")
        eq("карточка: оба дня к получению, 800, «Получил за 2 дня»", (a.get("done"), перенос(a), a.get("net_all"), v.get("days"), v.get("main")),
           (False, [(D3, 500), (D1, 300)], 800, ["3 ноября", "1 ноября"], ["Получил за 2 дня", "Соберу завтра"]))

        print("── Д. Смена района идёт: «Получил» забирает перенос по дням (solo) — возврат как был ──")
        await мир("d")
        await заказ(D1, "bbay", 300); await заказ(D3, "bbay", 500); await заказ(P, "bbay", 900)
        await db.shift_open(P, "bbay", {"opened_at": NOW, "operator": ОПЕР, "drivers": {ВОДИТЕЛЬ["bbay"]: True}})
        await db.save_driver_day(P, ВОДИТЕЛЬ["bbay"], {"working": True, "shift_open_at": NOW, "shift_close_at": None})
        cr = await сбор()
        b = рн(cr, "bbay")
        v, _, _ = экран(cr, "bbay")
        eq("смена идёт: на карточке только перенос", (b.get("shift"), v.get("days"), v.get("main")), ("open", ["3 ноября", "1 ноября"], ["Получил за 2 дня", "Соберу завтра"]))
        r, коды = await нажать(cr, "bbay", "Получил за 2 дня")
        eq("отметки: дни переноса поимённо (solo), отметки дня страницы нет", (коды, await отметки("bbay")), ([200], {D1: {"solo": P}, D2: {"solo": P}, D3: {"solo": P}}))
        cr = await сбор()
        b = рн(cr, "bbay")
        v, _, _ = экран(cr, "bbay")
        eq("район получен (перенос забран), «Выручка собрана»", (b.get("done"), b.get("got"), v.get("kind"), v.get("status")), (True, True, "собрана", "Выручка собрана"))
        hist = await история()
        e = запись(hist, "bbay")
        eq("история: «Получил» при идущей смене за 1 и 3 ноября", (e.get("mode"), дни(e), e.get("left")), ("live", [D1, D3], [D1, D3]))
        r, строка, st, back = await вернуть("bbay", D3)
        eq("отметки по дням одним нажатием — одно нажатие: страница шлёт оба дня", (строка.get("press"), r.get("sent")), ([D1, D3], возврат("bbay", P, [D1, D3])))
        eq("ручка: вернула оба дня, лишнего нет", (st, back.get("removed"), back.get("extra")), (200, [D1, D3], []))
        eq("отметки «за день» лишними не снимаются: пустой 2 ноября как был", await отметки("bbay"), {D2: {"solo": P}})
        cr = await сбор()
        b = рн(cr, "bbay")
        v, _, _ = экран(cr, "bbay")
        eq("карточка: перенос снова к получению", (b.get("done"), b.get("got"), перенос(b), v.get("main")), (False, False, [(D3, 500), (D1, 300)], ["Получил за 2 дня", "Соберу завтра"]))

        print("── Е. «Забрать за день» и «Получил» целиком на одной странице ──")

        async def заготовка_Е(имя):
            await мир(имя)
            await заказ(D1, "alguses", 300); await заказ(D2, "alguses", 400)
            r1, к1 = await нажать(await сбор(), "alguses", "Забрать за 1 ноября")
            cr = await сбор()
            v, _, _ = экран(cr, "alguses")
            r2, к2 = await нажать(cr, "alguses", "Получил за 02.11")
            return r1.get("sent"), к1, v.get("main"), r2.get("sent"), к2

        s1, к1, главная, s2, к2 = await заготовка_Е("e1")
        eq("«Забрать за 1 ноября» — отметка ровно за этот день; остался один день — «Получил за 02.11»", (s1, к1, главная, s2, к2),
           ([["POST", MARK, {"day": P, "item": "cash:alguses", "done": True, "only": D1}]], [200], ["Получил за 02.11", "Соберу завтра"],
            [["POST", MARK, {"day": P, "item": "cash:alguses", "done": True}]], [200]))
        eq("отметки: 1 ноября — «за день», 2 ноября, пустой 3-го и день страницы — целиком", await отметки("alguses"), {D1: {"solo": P}, D2: {"via": P}, D3: {"via": P}, P: {}})
        hist = await история()
        eq("история: две записи — целиком за 2 ноября и «за день» за 1 ноября", [(x[1], x[2], x[3]) for x in события(hist, "alguses")], [("all", [D2], [D2]), ("solo", [D1], [D1])])
        r, строка, st, back = await вернуть("alguses", D2)
        eq("2 ноября — нажатие целиком, только этот день с деньгами", (строка.get("press"), r.get("sent")), ([D2], возврат("alguses", P, [D2])))
        eq("вернули «Получил» целиком: 2 ноября и пустые; день, забранный «за день», не тронут", (st, back.get("removed"), back.get("extra"), await отметки("alguses")),
           (200, [D2], [D3, P], {D1: {"solo": P}}))
        cr = await сбор()
        a = рн(cr, "alguses")
        v, _, _ = экран(cr, "alguses")
        eq("карточка: 2 ноября к получению, 1 ноября по-прежнему забрано", (a.get("done"), перенос(a), [t_["day"] for t_ in a.get("taken") or []], a.get("net_all"), v.get("days"), v.get("main")),
           (False, [(D2, 400)], [D1], 400, ["2 ноября"], ["Получил за 02.11", "Соберу завтра"]))
        e = запись(await история(), "alguses", mode="solo")
        eq("запись «за день» в истории держит 1 ноября", (e.get("active"), e.get("left")), (True, [D1]))
        st, back = await post(BACK, {"district": "alguses", "page": P, "days": [D1]})
        eq("вернули и её: отметок нет, оба дня в переносе", (back.get("removed"), back.get("extra"), await отметки("alguses"), перенос(рн(await сбор(), "alguses"))), ([D1], [], {}, [(D2, 400), (D1, 300)]))

        await заготовка_Е("e2")
        r, строка, st, back = await вернуть("alguses", D1)
        eq("1 ноября — «забрать за день»: нажатие — один этот день", (строка.get("press"), r.get("sent")), ([D1], возврат("alguses", P, [D1])))
        eq("другой порядок — сначала вернули «за день»: «Получил» целиком держит 2 ноября, его отметки на месте", (st, back.get("removed"), back.get("extra"), await отметки("alguses")),
           (200, [D1], [], {D2: {"via": P}, D3: {"via": P}, P: {}}))
        e = запись(await история(), "alguses", mode="all")
        eq("запись целиком в истории держит 2 ноября", (e.get("active"), e.get("left")), (True, [D2]))
        СЕГОДНЯ[0] = N
        eq("возвращённый 1 ноября — в переносе страницы следующего дня", перенос(рн(await сбор(N), "alguses")), [(D1, 300)])
        СЕГОДНЯ[0] = P
        r, строка, st, back = await вернуть("alguses", D2)
        eq("вернули и целиком: 2 ноября и пустые — отметок нет", (st, back.get("removed"), back.get("extra"), await отметки("alguses")), (200, [D2], [D3, P], {}))
        cr = await сбор()
        a = рн(cr, "alguses")
        v, _, _ = экран(cr, "alguses")
        eq("карточка: оба дня, 700, «Получил за 2 дня»", (a.get("done"), a.get("net_all"), v.get("days"), v.get("main")), (False, 700, ["2 ноября", "1 ноября"], ["Получил за 2 дня", "Соберу завтра"]))

        print("── Ж. «Забрать за сегодня» при своих деньгах и переносе — возврат как был ──")
        await мир("zh")
        await заказ(P, "jvc", 1000); await заказ(D2, "jvc", 600)
        r, коды = await нажать(await сбор(), "jvc", "Забрать за сегодня")
        eq("отметка ровно за сегодня", (r.get("sent"), коды, await отметки("jvc")), ([["POST", MARK, {"day": P, "item": "cash:jvc", "done": True, "only": P}]], [200], {P: {"solo": P}}))
        hist = await история()
        e = запись(hist, "jvc")
        eq("история: «за день» за 4 ноября", (e.get("mode"), дни(e), e.get("left")), ("solo", [P], [P]))
        r, строка, st, back = await вернуть("jvc", P)
        j = рн(await сбор(), "jvc")
        eq("вернули: отметок нет, район к получению целиком", (st, back.get("removed"), back.get("extra"), await отметки("jvc"), j.get("done"), j.get("net_all")), (200, [P], [], {}, False, 1600))

        print("── З. «Получил целиком» держит одни пустые дни, деньги забраны «за день» ──")
        await мир("z")
        await заказ(D2, "bbay", 800)
        st1, _ = await post(MARK, {"day": P, "item": "cash:bbay", "done": True, "only": D2})
        st2, _ = await post(MARK, {"day": P, "item": "cash:bbay", "done": True})        # с другой, устаревшей страницы
        eq("отметки: 2 ноября — «за день», пустые дни и день страницы — целиком", (st1, st2, await отметки("bbay")), (200, 200, {D1: {"via": P}, D2: {"solo": P}, D3: {"via": P}, P: {}}))
        hist = await история()
        eq("в истории одна запись — «за день» за 2 ноября (нажатие без дней с деньгами не показывается)", [(x[1], x[2], x[3]) for x in события(hist, "bbay")], [("solo", [D2], [D2])])
        r, строка, st, back = await вернуть("bbay", D2)
        eq("вернули день: отметки «Получил целиком» больше ничего с деньгами не держат — сняты и они", (st, back.get("removed"), back.get("extra"), await отметки("bbay")), (200, [D2], [D1, D3, P], {}))
        cr = await сбор()
        b = рн(cr, "bbay")
        v, _, _ = экран(cr, "bbay")
        eq("карточка: 800 и «Получил за 02.11»", (b.get("done"), перенос(b), v.get("kind"), v.get("main")), (False, [(D2, 800)], "раскрывается", ["Получил за 02.11", "Соберу завтра"]))

        print("── И. Старые отметки без журнала и старая отметка на весь день ──")
        await мир("i")
        await заказ(D2, "silicon", 500)
        когда = (NOW - timedelta(days=3)).isoformat()
        await db.checklist_put(D2, "cash:silicon", {"done": True, "by": "1", "via": P, "at": когда})
        await db.checklist_put(D3, "cash:silicon", {"done": True, "by": "1", "via": P, "at": когда})
        await db.checklist_put(P, "cash:silicon", {"done": True, "by": "1", "at": когда})
        await db.checklist_set(D1, "cash", True, "1")                # отметка на весь день — до отметок по районам
        hist = await история()
        e = запись(hist, "silicon")
        eq("журнала нет — нажатие собрано из отметок", (await журнал("silicon"), str(e.get("id") or "").startswith(f"m:silicon:{P}:"), e.get("mode"), дни(e), e.get("left"), e.get("active")),
           ([], True, "all", [D2], [D2], True))
        r, строка, st, back = await вернуть("silicon", D2)
        eq("«Вернуть выручку» шлёт 2 ноября, целиком", r.get("sent"), возврат("silicon", P, [D2]))
        eq("ручка: вернула 2 ноября, сняла пустой 3-го и день страницы", (st, back.get("removed"), back.get("extra"), await отметки("silicon")), (200, [D2], [D3, P], {}))
        eq("старая отметка на весь день не тронута", ((await db.checklist_get(D1)).get("cash") or {}).get("done"), True)
        eq("в журнале — одна запись «вернул»", await журнал("silicon"), [("back", "hist", P, [D2, D3, P])])
        s = рн(await сбор(), "silicon")
        eq("район к получению: 500 за 2 ноября", (s.get("done"), перенос(s)), (False, [(D2, 500)]))

        print("── К. Отметку дня страницы переставили позже (второе нажатие с устаревшей страницы) ──")
        await мир("k")
        await заказ(D2, "bbay", 800)
        st1, _ = await post(MARK, {"day": P, "item": "cash:bbay", "done": True})
        await прошло(10)
        st2, _ = await post(MARK, {"day": P, "item": "cash:bbay", "done": True})
        сырые = {doc["day"]: (doc.get("items") or {}).get("cash:bbay") or {} async for doc in db._db.checklist.find({})}
        разрыв = abs(own._cash_ts(сырые.get(P, {}).get("at")) - own._cash_ts(сырые.get(D2, {}).get("at")))
        eq("отметка дня страницы на десять минут новее отметок переноса", (st1, st2, разрыв > 120, await отметки("bbay")), (200, 200, True, ВСЕ()))
        hist = await история()
        eq("в истории одна запись с деньгами — первое нажатие, держит 2 ноября", [(x[1], x[2], x[3]) for x in события(hist, "bbay")], [("all", [D2], [D2])])
        r, строка, st, back = await вернуть("bbay", D2)
        v, _, _ = экран(await сбор(), "bbay")
        eq("вернули: отметка дня страницы снята, хоть и поставлена позже", (st, back.get("removed"), back.get("extra"), await отметки("bbay"), v.get("main")),
           (200, [D2], [D1, D3, P], {}, ["Получил за 02.11", "Соберу завтра"]))

        print("── Л. День страницы с одним питанием — день с деньгами ──")
        await мир("l")
        await заказ(D2, "tecom", 800)
        await db.save_driver_day(P, ВОДИТЕЛЬ["tecom"], {"working": True, "shift_open_at": f"{P}T04:00:00+00:00", "shift_close_at": f"{P}T16:00:00+00:00"})
        cr = await сбор()
        t = рн(cr, "tecom")
        eq("у дня страницы заказов нет, есть питание водителя: выручка дня в минусе", (t.get("orders"), t.get("spend"), t.get("net"), t.get("net_all"), t.get("empty")), (0, MEAL, -MEAL, 800 - MEAL, False))
        st, _ = await post(MARK, {"day": P, "item": "cash:tecom", "done": True})
        hist = await история()
        e = запись(hist, "tecom")
        eq("история: запись за 2 и 4 ноября", (st, дни(e), e.get("left"), e.get("net")), (200, [D2, P], [D2, P], 800 - MEAL))
        st, back = await post(BACK, {"district": "tecom", "page": P, "days": [D2]})
        eq("вернули 2 ноября: день страницы с питанием — день с деньгами, отметки на месте", (back.get("removed"), back.get("extra"), await отметки("tecom")), ([D2], [], {D1: {"via": P}, D3: {"via": P}, P: {}}))
        st, back = await post(BACK, {"district": "tecom", "page": P, "days": [P]})
        eq("вернули день страницы: пустые сняты с ним", (back.get("removed"), back.get("extra"), await отметки("tecom")), ([P], [D1, D3], {}))

        print("── М. Чужое не трогается: другой район, другая страница, «Соберу завтра», «сдали по факту» ──")
        await мир("m", сегодня=D2)
        await заказ(D1, "bbay", 100); await заказ(D2, "bbay", 800); await заказ(D3, "bbay", 250)
        await заказ(D3, "silicon", 500); await заказ(D3, "alguses", 300)
        st0, _ = await post(MARK, {"day": D2, "item": "cash:bbay", "done": True})           # 2 ноября: «Получил» на странице 2-го
        СЕГОДНЯ[0] = P
        st1, _ = await post(MARK, {"day": P, "item": "cash:silicon", "done": True})         # B3 получен страницей 4-го
        st2, later = await post(LATER, {"day": P, "on": True, "districts": ["alguses"]})    # B4 — «Соберу завтра»
        st3, _ = await post(FACT, {"day": D3, "district": "bbay", "fact": 240, "page": P})  # «сдали по факту» за 3 ноября
        st4, _ = await post(MARK, {"day": P, "item": "cash:bbay", "done": True})            # B2: 3 ноября страницей 4-го
        eq("расставлено", (st0, st1, st2, later.get("changed"), st3, st4), (200, 200, 200, ["alguses"], 200, 200))
        eq("отметки B2: 1 и 2 ноября держит страница 2-го, 3 ноября и день страницы — страница 4-го", await отметки("bbay"), {D1: {"via": D2}, D2: {}, D3: {"via": P}, P: {}})
        чужое_до = (await отметки("silicon"), await отметки("alguses"), (await db.checklist_get(D3)).get("cashfact:bbay"))
        eq("у соседей: B3 получен целиком, у B4 «Соберу завтра», у B2 за 3 ноября вписан факт 240", (чужое_до[0], чужое_до[1], (чужое_до[2] or {}).get("fact")),
           (ВСЕ(), {P: {"later": True}}, 240))
        hist = await история()
        e = запись(hist, "bbay", page=P)
        eq("история: запись страницы 4-го за 3 ноября", (дни(e), e.get("left")), ([D3], [D3]))
        r, строка, st, back = await вернуть("bbay", D3)
        eq("3 ноября: нажатие страницы 4-го — один этот день", (строка.get("press"), r.get("sent")), ([D3], возврат("bbay", P, [D3])))
        eq("ручка: вернула 3 ноября и сняла день страницы 4-го", (st, back.get("removed"), back.get("extra")), (200, [D3], [P]))
        eq("отметки страницы 2 ноября на месте", await отметки("bbay"), {D1: {"via": D2}, D2: {}})
        eq("соседи, «Соберу завтра» и «сдали по факту» не тронуты", (await отметки("silicon"), await отметки("alguses"), (await db.checklist_get(D3)).get("cashfact:bbay")) == чужое_до, True)
        e2 = запись(await история(), "bbay", page=D2)
        eq("запись страницы 2 ноября по-прежнему держит свои дни", (e2.get("active"), e2.get("left")), (True, [D1, D2]))
        cr = await сбор()
        b = рн(cr, "bbay")
        eq("B2 к получению: 250 за 3 ноября; у B4 «соберу завтра» как было", (b.get("done"), перенос(b), рн(cr, "alguses").get("later"), рн(cr, "silicon").get("done")), (False, [(D3, 250)], True, True))
        r, строка, st, back = await вернуть("bbay", D2)
        eq("вернули и нажатие страницы 2 ноября (сегодня — 4-е): запрос и запись журнала — со страницей 2 ноября",
           (строка.get("press"), r.get("sent"), st, back.get("removed"), back.get("extra"), await отметки("bbay"), (await журнал("bbay"))[-1:]),
           ([D1, D2], возврат("bbay", D2, [D1, D2]), 200, [D1, D2], [], {}, [("back", "hist", D2, [D1, D2])]))
        b = рн(await сбор(), "bbay")
        eq("все три дня B2 — в переносе сегодняшней страницы", (b.get("done"), перенос(b), b.get("net_all")), (False, [(D3, 250), (D2, 800), (D1, 100)], 1150))
        st, _ = await post(MARK, {"day": P, "item": "cash:bbay", "done": True})
        e2 = запись(await история(), "bbay", page=D2)
        eq("«Получил» на странице 4-го: дни теперь держит она — запись страницы 2 ноября не держит ничего", (st, await отметки("bbay"), e2.get("active"), e2.get("left")), (200, ВСЕ(), False, []))

        print("── Н. Отказы и края ручки ──")
        await мир("n")
        await заказ(D2, "bbay", 800)
        await post(MARK, {"day": P, "item": "cash:bbay", "done": True, "only": D2})
        await post(MARK, {"day": P, "item": "cash:bbay", "done": True})
        до = await слепок()
        r = await cl.post(BACK, json={"district": "bbay", "page": P, "days": [D2]})
        eq("без подписи — отказ", r.status, 401)
        r = await cl.get(BACK, headers=ВХОД)
        eq("GET — не принимается", r.status, 405)
        отказы = [({"district": "nowhere", "page": P, "days": [D2]}, "bad_district"),
                  ({"page": P, "days": [D2]}, "bad_district"),
                  ({"district": "bbay", "page": "вчера", "days": [D2]}, "bad_day"),
                  ({"district": "bbay", "days": [D2]}, "bad_day"),
                  ({"district": "bbay", "page": P, "days": ["2026-13-45"]}, "bad_day"),
                  ({"district": "bbay", "page": P, "days": []}, "bad_args"),
                  ({"district": "bbay", "page": P}, "bad_args"),
                  ({"district": "bbay", "page": P, "days": [день(-i) for i in range(own.CASH_CARRY_MAX + 2)]}, "bad_args")]
        получили = []
        for body, _код in отказы:
            st, j = await post(BACK, body)
            получили.append((st, j.get("error")))
        eq("отказы: чужой район, без района, кривая страница, без страницы, несуществующий день, без дней, дней больше окна", получили, [(400, код) for _b, код in отказы])
        eq("отказы в базе ничего не изменили", await слепок() == до, True)
        пустые = []
        for body in ({"district": "bbay", "page": P, "days": [N]},              # у дня отметки нет
                     {"district": "bbay", "page": D3, "days": [D2]},            # не та страница: 2 ноября держит страница 4-го
                     {"district": "jvc", "page": P, "days": [D2]}):             # другой район: у него отметок нет
            st, j = await post(BACK, body)
            пустые.append((st, j.get("removed"), j.get("extra")))
        eq("возвращать нечего (день без отметки, не та страница, другой район) — ничего не вернули и не сняли", пустые, [(200, [], [])] * 3)
        eq("и в базе ничего не изменилось: пустые отметки «Получил целиком» на месте, записи в журнале нет", (await слепок() == до, await отметки("bbay")),
           (True, {D1: {"via": P}, D2: {"solo": P}, D3: {"via": P}, P: {}}))
        st, j = await post(BACK, {"district": "bbay", "page": P, "days": [D2, D2], "window": 7})
        eq("настоящий возврат (день назван дважды — возвращён один раз); окно истории — как просили", (st, j.get("removed"), j.get("extra"), j.get("days")), (200, [D2], [D1, D3, P], 7))
        после = await слепок()
        st, j = await post(BACK, {"district": "bbay", "page": P, "days": [D2]})
        eq("тот же возврат ещё раз — возвращать уже нечего, в базе ничего нового", (st, j.get("removed"), j.get("extra"), await слепок() == после), (200, [], [], True))

        print("── О. Не сосчитали дни без денег — отметки остаются ──")
        await мир("o")
        await заказ(D2, "bbay", 800)
        await post(MARK, {"day": P, "item": "cash:bbay", "done": True})
        вернуть_fn = getattr(own, "cash_back", None)
        eq("функция возврата есть", callable(вернуть_fn), True)

        async def сломано(*a, **k):
            raise RuntimeError("нет связи")

        async def попытка():
            try:
                return await вернуть_fn("bbay", P, [D2], "1", "")
            except Exception as e:                                    # noqa: BLE001
                return ("упал", type(e).__name__)

        if callable(вернуть_fn):
            настоящая = own._cash_amounts
            own._cash_amounts = сломано
            try:
                итог = await попытка()
            finally:
                own._cash_amounts = настоящая
            eq("суммы дней не сосчитались: названный день возвращён, остальные отметки не тронуты", (итог, await отметки("bbay")), (([D2], []), {D1: {"via": P}, D3: {"via": P}, P: {}}))
            await post(MARK, {"day": P, "item": "cash:bbay", "done": True})           # 2 ноября снова помечено этой страницей
            db.orders_from = сломано
            try:
                итог = await попытка()
            finally:
                db.orders_from = _все_заказы
            eq("заказы не прочитались: то же — отметки не тронуты", (итог, await отметки("bbay")), (([D2], []), {D1: {"via": P}, D3: {"via": P}, P: {}}))
            await post(MARK, {"day": P, "item": "cash:bbay", "done": True})
            st, j = await post(BACK, {"district": "bbay", "page": P, "days": [D2]})
            eq("связь вернулась: следующий возврат снимает всё", (st, j.get("removed"), j.get("extra"), await отметки("bbay")), (200, [D2], [D1, D3, P], {}))

        print("── П. Окно переноса — 31 день: отметки снимаются до самой дальней ──")
        P2 = день(20)
        await мир("p", сегодня=P2, с="2026-10-01")
        await заказ(день(15), "bbay", 800)
        st, _ = await post(MARK, {"day": P2, "item": "cash:bbay", "done": True})
        m = await отметки("bbay")
        eq("«Получил» целиком пометил 31 день назад и день страницы", (st, len(m), min(m, default=None), max(m, default=None), m.get(день(15)), m.get(P2)), (200, 32, день(-11), P2, {"via": P2}, {}))
        СЕГОДНЯ[0] = день(23)                                         # возвращают через три дня
        hist = await история()
        e = запись(hist, "bbay")
        eq("история: запись страницы 20 ноября за 15 ноября", (e.get("page"), дни(e), e.get("left")), (P2, [день(15)], [день(15)]))
        r, строка, st, back = await вернуть("bbay", день(15))
        eq("«Вернуть выручку» шлёт страницу нажатия — 20 ноября, хотя сегодня 23-е", r.get("sent"), возврат("bbay", P2, [день(15)]))
        лишние = back.get("extra") or []
        eq("ручка: вернула 15 ноября и сняла все 31 отметку без денег — от 20 октября до дня страницы", (st, back.get("removed"), len(лишние), лишние[:1], лишние[-1:]),
           (200, [день(15)], 31, [день(-11)], [P2]))
        eq("отметок района не осталось ни одной", await отметки("bbay"), {})
        eq("в журнале обе записи — со страницей 20 ноября, по 32 дня", [(k, mode, pg, len(dd)) for k, mode, pg, dd in await журнал("bbay")], [("got", "all", P2, 32), ("back", "hist", P2, 32)])
        b = рн(await сбор(), "bbay")
        eq("15 ноября — в переносе сегодняшней страницы", (b.get("done"), перенос(b)), (False, [(день(15), 800)]))

        print("── Т. «Соберу завтра» на странице возврата не снимается ──")
        await мир("t")
        await заказ(D1, "alguses", 300); await заказ(D2, "alguses", 400)
        r, коды = await нажать(await сбор(), "alguses", "Забрать за 1 ноября")
        r2, коды2 = await нажать(await сбор(), "alguses", "Соберу завтра")
        eq("забрали 1 ноября, остальное — «Соберу завтра»", (коды, r2.get("sent"), коды2, await отметки("alguses")),
           ([200], [["POST", LATER, {"day": P, "on": True, "districts": ["alguses"]}]], [200], {D1: {"solo": P}, P: {"later": True}}))
        r, строка, st, back = await вернуть("alguses", D1)
        a = рн(await сбор(), "alguses")
        eq("вернули 1 ноября: «Соберу завтра» как стояло", (st, back.get("removed"), back.get("extra"), await отметки("alguses"), a.get("later"), перенос(a)),
           (200, [D1], [], {P: {"later": True}}, True, [(D2, 400), (D1, 300)]))

    print(f"\nВСЁ СОШЛОСЬ — {ВСЕГО[0]} из {ВСЕГО[0]}" if not FAIL else f"\nПРОВАЛЕНО {len(FAIL)} из {ВСЕГО[0]}: {FAIL}")
    sys.exit(1 if FAIL else 0)


asyncio.run(main())
