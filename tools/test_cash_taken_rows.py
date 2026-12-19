"""«Выручка» → «Сбор»: в списке района только то, что ещё получать (владелец, 11 дек
2026: «зачем 8 и 9 числа снова здесь появились?? я же уже из собирал у меня было
написано все собрано / а когда за сегоня появилась они щачем то обратно
вернулись хоть и как собранные, в списке то они мне зачем»).

Что было. Ночью, пока смена района ещё идёт, старший нажимает «Получил за 2 дня»:
сервер помечает оба прошлых дня забранными с сегодняшней страницы, карточка
района пишет «Выручка собрана» (до 12 дек 2026 — «Выручку собрал») и не раскрывается. Утром смену закрывают, появляется
сегодняшняя выручка — район снова к получению, карточка раскрывается, и в её
списке дней рядом с «Сегодня» стояли оба забранных дня строками «получено · 03:45»
с кнопкой «Вернуть за …». То же — у дня, забранного кнопкой «Забрать за …»: он
оставался в списке строкой «получено».

Теперь прошлые дни, выручку за которые забрали, в список не идут: в нём только
то, что ещё получать. Вернуть забранный день — в «Истории сбора» («Вернуть»),
как и у района, полученного целиком; с 19 дек 2026 — в «Истории выручки» по
дням: день → район → «Вернуть выручку» на странице района (нажатие целиком).

А. Сервер, настоящие ручки STAR на базе в памяти (mongomock): /api/owner/cash-round,
   /checklist/mark, /cash-round/days, /cash-round/back. Здесь сервер даёт
   странице её настоящие ответы и принимает её настоящие запросы.
Б. Страница, настоящие функции из owner/index.html в node на маленьком DOM с
   разбором разметки: карточка района (sdcDistrict, sdcDay и что они зовут),
   нажатия (crToggle, crTakeDay), район дня «Истории выручки» и «Вернуть
   выручку» на странице района (crHistDRow, crBrkRender, crHistUndo). Нажатие
   исполняет onclick кнопки; запрос, который страница при этом послала, уходит
   в ручку из А, и следующая карточка рисуется на её ответе.

Три истории, три района:
  • B1 — как у владельца: два прошлых дня, смена идёт → «Получил за 2 дня» →
    «Выручка собрана» → смену закрыли → в списке один «Сегодня»; забранные дни
    возвращаются из истории и встают в список обычными строками;
  • B2 — «Забрать за …» у одного из дней: день уходит из списка сразу;
  • B3 — забрали только «сегодня», прошлый день остался: карточка как была
    (сегодняшняя строка с «получено» и «Вернуть за сегодня») — не менялось.

Имена выдуманные, районы настоящие. Тест ничего никуда не шлёт: ключи ботов
обнуляются до загрузки кода.

    python3 tools/test_cash_taken_rows.py
    AMBAR_PAGE=/путь/к/прежней/owner/index.html python3 tools/test_cash_taken_rows.py
"""
import asyncio, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from datetime import date, datetime, timezone                         # noqa: E402
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, owner_routes as own, config_staff as staff, owner_auth     # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL = []


def dig(o, *ks):
    for k in ks:
        o = (o or {}).get(k) if isinstance(o, dict) else None
    return o


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
owner_auth.install_alerter(None)
D0, D1, D2 = "2026-11-01", "2026-11-02", "2026-11-03"      # D2 — сегодня
own.CASH_CARRY_FROM = D0
ORDERS = {}


def заказ(oid, day, office, total):
    ORDERS[oid] = {"order_id": oid, "office_id": office, "status": "delivered",
                   "total": total, "payment_method": "cash", "_day": day}


async def orders_from(since):
    return dict(ORDERS)


own.db.orders_from = orders_from
own._order_day = lambda o: o.get("_day")
ВОД_А, ВОД_Б, ВОД_В, ОПЕР = "Тест-водитель А", "Тест-водитель Б", "Тест-водитель В", "Тест-оператор"
staff.drivers = lambda: [{"name": ВОД_А, "district": "jvc", "operator": ОПЕР},
                         {"name": ВОД_Б, "district": "bbay", "operator": ОПЕР},
                         {"name": ВОД_В, "district": "silicon", "operator": ОПЕР}]
own._biz_date = lambda *_: date.fromisoformat(D2)
MEAL = staff.meal_of({"working": True})
NOW = datetime.now(timezone.utc)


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
let CR = F.cr, CR_OPEN = new Set(), CR_BUSY = false, CKL = 1, FB_CR_AT = 1;
let CRD = {open: false};
let SDC = {open: new Set(), days: new Set(), calc: new Set(), stage: 1};
let CR_DRV_OPEN = new Set();
let CRH = {open: true, data: F.hist || null, busy: false, day: F.day || ''};
let CRB = {open: false, ev: null, data: null, pos: 0, at: 0}, BACKS = 0;
const crRender = () => { RENDERS++; }, crBookDrop = () => {}, crHistRender = () => {};
// после возврата — назад на страницу дня (crBrkBack): здесь — заглушкой; расклад дней — не здесь
const crBrkBack = () => { BACKS++; }, crHistOn = () => false, crBrkDay = () => '';
const ownerApi = {ownerFetch: async (url, o) => { o = o || {}; SENT.push([o.method || 'GET', url, o.body || null]);
  return url === '/api/owner/cash-round' ? F.cr : {ok: true, removed: ['—'], events: []}; }};
function run(el, code){ return (function(){ return eval(code); }).call(el); }
/*КУСКИ*/
(async () => {
  const out = {};
  if(F.district){
    const x = (CR.districts || []).find(d => d.id === F.district);
    BODY.innerHTML = sdcDistrict(x);
    const card = BODY.kids.find(k => typeof k !== 'string');
    const t = sel => text(all(card, sel)[0]);
    const days = all(card, '.sc-day').map(d => ({title: text(all(d, '.sc-day-heading strong')[0]), small: text(all(d, '.sc-day-heading small')[0]) || '',
      money: text(all(d, '.sc-day-money strong')[0]), btn: all(d, '.sc-day-receive').map(b => text(b))}));
    out.view = {kind: card.tag === 'details' ? 'раскрывается' : card.has('sc-collected') ? 'собрал' : 'пусто',
      status: t('.sc-summary-status') || '', name: t('.sc-district-name') || '', totals: t('.sc-district-totals') || '', carry: t('.sc-carryover') || '',
      days: days.map(d => d.title), got: days.filter(d => /получено/.test(d.small)).map(d => d.title),
      money: days.map(d => d.money), day_btn: days.flatMap(d => d.btn), main: all(card, '.sc-district-actions button').map(b => text(b)),
      whole: text(card)};
    if(F.press){
      const b = [...all(card, '.sc-district-actions button'), ...all(card, '.sc-day-receive')].find(k => text(k) === F.press);
      out.pressed = !!b;
      if(b){ await run(b, unesc(b.attrs.onclick || '')); await tick(); }
    }
  }
  if(F.hist){
    // страница дня «Истории выручки»: район дня; нажатие — его расклад, вверху «Вернуть выручку»
    const x = (F.hist.days || []).find(d => d.day === F.day) || {districts: []};
    const r = (x.districts || []).find(k => k.id === F.hist_district);
    BODY.innerHTML = r ? crHistDRow(r) : '';
    out.row = {text: text(BODY), st: text(all(BODY, '.rh-st')[0]), onclick: unesc((all(BODY, '.rh-row')[0] || {attrs: {}}).attrs.onclick || '')};
    if(r){
      CRB = {open: true, ev: {...r, day: x.day}, data: {net: r.net, tips: r.tips, days: []}, pos: 0, at: 0};
      crBrkRender();
      const b = all(BODY, '.rh-act')[0];
      out.btn = b ? text(b) : null;
      if(F.hist_press && b){ out.pressed = true; await run(b, unesc(b.attrs.onclick || '')); await tick(); await tick(); }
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
            "_tsMs": _const(src, "const _tsMs = x => {"),
            "_slDay": _line(src, "const _slDay = "),
            "crHistDays": _fn(src, "function crHistDays(days){"),
            "crHistDay": _line(src, "function crHistDay(day){"),
            "crHistWhen": _line(src, "function crHistWhen(iso){"),
            "crHistWho": _line(src, "function crHistWho(v){"),
            "crHistDRow": _fn(src, "function crHistDRow(r){"),
            "crBrkRender": _fn(src, "function crBrkRender(){"),
            "crHistUndo": _fn(src, "async function crHistUndo(){"),
        }
        нет = [k for k, v in части.items() if not v]
        eq("функции карточки района и истории найдены на странице", нет, [])
        КУСКИ = "" if нет else "\n".join(части.values())
    return КУСКИ


def страница(**F):
    """Исполнить страницу на ответе сервера: карточка района (и нажатие в ней) или район дня в истории (и «Вернуть выручку»)."""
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
    db._db = AsyncMongoMockClient()["ambar_cash_taken_rows"]
    # B1 — как у владельца: два прошлых дня не забраны, сегодня смена идёт.
    заказ("a0", D0, "jvc", 1960); заказ("a1", D1, "jvc", 2980); заказ("a2", D2, "jvc", 3195)
    await db.shift_open(D2, "jvc", {"opened_at": NOW, "operator": ОПЕР, "drivers": {ВОД_А: True}})
    await db.save_driver_day(D2, ВОД_А, {"working": True, "shift_open_at": NOW, "shift_close_at": None})
    # B2 — смены закрыты: два прошлых дня и сегодня.
    заказ("b0", D0, "bbay", 500); заказ("b1", D1, "bbay", 700); заказ("b2", D2, "bbay", 400)
    # B3 — смены закрыты: вчера и сегодня.
    заказ("c1", D1, "silicon", 900); заказ("c2", D2, "silicon", 600)
    app = web.Application(); own.setup(app)
    async with TestClient(TestServer(app)) as cl:
        async def get(p, **q):
            r = await cl.get(p, params=q, headers={"Authorization": "tma 1"}); return await r.json()

        async def post(p, b):
            r = await cl.post(p, json=b, headers={"Authorization": "tma 1"}); return r.status, await r.json()

        async def сбор():
            return await get("/api/owner/cash-round", day=D2)

        async def нажать(cr, oid, кнопка):
            """Нажать кнопку карточки на настоящей странице и отправить её запрос в настоящую ручку."""
            r = страница(cr=cr, district=oid, press=кнопка)
            коды = []
            for метод, url, body in r.get("sent") or []:
                st, _ = await post(url, body)
                коды.append(st)
            return r, коды

        рн = lambda cr, oid: next(x for x in cr["districts"] if x["id"] == oid)
        ряд = lambda h, d, oid: next((k for x in h.get("days") or [] if x["day"] == d for k in x.get("districts") or [] if k["id"] == oid), {})
        вид = lambda cr, oid: (страница(cr=cr, district=oid).get("view") or {})

        print("── B1: смена идёт, два прошлых дня не забраны ───────────────────")
        cr = await сбор()
        v = вид(cr, "jvc")
        eq("сервер: перенос за два дня, забранного нет", ([c["day"] for c in рн(cr, "jvc")["carry"]], рн(cr, "jvc")["taken"]), ([D1, D0], []))
        eq("в списке два прошлых дня, сегодняшнего нет", (v.get("kind"), v.get("days")), ("раскрывается", ["2 ноября", "1 ноября"]))
        eq("суммы дней", v.get("money"), ["2980", "1960"])
        eq("у каждого дня своя кнопка, главная — за оба", (v.get("day_btn"), v.get("main")),
           (["Забрать за 2 ноября", "Забрать за 1 ноября"], ["Получил за 2 дня", "Соберу завтра"]))

        print("── B1: «Получил за 2 дня» при идущей смене ──────────────────────")
        r, коды = await нажать(cr, "jvc", "Получил за 2 дня")
        eq("страница послала одну отметку района, ручка приняла", (r.get("pressed"), r.get("sent"), коды),
           (True, [["POST", "/api/owner/checklist/mark", {"day": D2, "item": "cash:jvc", "done": True}]], [200]))
        cr = await сбор()
        j, v = рн(cr, "jvc"), вид(cr, "jvc")
        eq("сервер: район получен, оба дня забраны с сегодняшней страницы", (j["done"], j["got"], [c["day"] for c in j["taken"]], j["carry"]), (True, True, [D1, D0], []))
        eq("карточка: «Выручка собрана», не раскрывается, дней нет", (v.get("kind"), v.get("status"), v.get("days"), v.get("main")), ("собрал", "Выручка собрана", [], []))

        print("── B1: смену закрыли — появилась сегодняшняя выручка ────────────")
        await db.shift_close(D2, "jvc", {"closed_at": NOW, "by_name": ОПЕР})
        await db.save_driver_day(D2, ВОД_А, {"shift_close_at": NOW})
        cr = await сбор()
        j, v = рн(cr, "jvc"), вид(cr, "jvc")
        eq("сервер: район снова к получению, сегодняшнее — 3195 − питание", (j["shift"], j["done"], j["net_all"], j["carry"]), ("closed", False, 3195 - MEAL, []))
        eq("сервер по-прежнему знает оба забранных дня", [(c["day"], c["net"]) for c in j["taken"]], [(D1, 2980), (D0, 1960)])
        eq("в списке один день — «Сегодня»", (v.get("kind"), v.get("days")), ("раскрывается", ["Сегодня"]))
        eq("строк «получено» в списке нет", v.get("got"), [])
        eq("забранных дней на карточке нет ни словом", [s for s in ("1 ноября", "2 ноября", "получено", "Вернуть") if s in (v.get("whole") or "")], [])
        eq("кнопок у дня нет — один день забирает «Получил»", (v.get("day_btn"), v.get("main")), ([], ["Получил", "Соберу завтра"]))
        eq("сверху — только сегодняшнее", (v.get("totals"), v.get("carry")), (f"Чаевые 0 AED Выручка {3195 - MEAL} AED", ""))

        print("── B1: забранные дни — в «Истории выручки», оттуда и возвращаются ──")
        hist = await get("/api/owner/cash-round/days", days=30)
        eq("в истории по дням: B1 за 1 и 2 ноября — получено одним нажатием с сегодняшней страницы",
           ([ряд(hist, d, "jvc").get("state") for d in (D0, D1)], [ряд(hist, d, "jvc").get("press") for d in (D0, D1)],
            [ряд(hist, d, "jvc").get("page") for d in (D0, D1)]),
           (["got", "got"], [[D0, D1], [D0, D1]], [D2, D2]))
        r = страница(hist=hist, day=D1, hist_district="jvc", hist_press=True)
        eq("2 ноября: B1 — «получено», нажатие — его расклад; там «Вернуть выручку»",
           (dig(r, "row", "st"), dig(r, "row", "onclick"), r.get("btn")), ("получено", "crBrk('jvc')", "Вернуть выручку"))
        eq("«Вернуть выручку» спрашивает про оба дня нажатия и шлёт возврат нажатия целиком",
           (r.get("pressed"), r.get("ask"), r.get("sent"), r.get("backs")),
           (True, [f"Вернуть выручку B1 JVC за 1–2 ноября — {2980 + 1960} AED?"],
            [["POST", "/api/owner/cash-round/back", {"district": "jvc", "page": D2, "days": [D0, D1], "whole": True, "window": 30, "view": "days"}]], 1))
        st, back = await post(*r["sent"][0][1:]) if r.get("sent") else (0, {})
        eq("ручка вернула оба дня", (st, back.get("removed"), back.get("extra")), (200, [D0, D1], []))
        cr = await сбор()
        j, v = рн(cr, "jvc"), вид(cr, "jvc")
        eq("сервер: оба дня снова в переносе, забранного нет", ([c["day"] for c in j["carry"]], j["taken"]), ([D1, D0], []))
        eq("в списке три дня, все к получению", (v.get("days"), v.get("got"), v.get("day_btn"), v.get("main")),
           (["Сегодня", "2 ноября", "1 ноября"], [], ["Забрать за сегодня", "Забрать за 2 ноября", "Забрать за 1 ноября"], ["Получил за 3 дня", "Соберу завтра"]))
        r, коды = await нажать(cr, "jvc", "Получил за 3 дня")
        v = вид(await сбор(), "jvc")
        eq("«Получил за 3 дня» — «Выручка собрана»", (коды, v.get("kind"), v.get("status"), v.get("days")), ([200], "собрал", "Выручка собрана", []))

        print("── B2: «Забрать за 2 ноября» — день уходит из списка ────────────")
        cr = await сбор()
        v = вид(cr, "bbay")
        eq("было: три дня, у каждого кнопка", (v.get("days"), v.get("day_btn"), v.get("main")),
           (["Сегодня", "2 ноября", "1 ноября"], ["Забрать за сегодня", "Забрать за 2 ноября", "Забрать за 1 ноября"], ["Получил за 3 дня", "Соберу завтра"]))
        r, коды = await нажать(cr, "bbay", "Забрать за 2 ноября")
        eq("страница послала отметку ровно за этот день, сказала «Получено»", (r.get("sent"), коды, r.get("toast"), r.get("renders")),
           ([["POST", "/api/owner/checklist/mark", {"day": D2, "item": "cash:bbay", "done": True, "only": D1}]], [200], ["Получено за 2 ноября"], 1))
        cr = await сбор()
        j, v = рн(cr, "bbay"), вид(cr, "bbay")
        eq("сервер: 2 ноября забрано, 1 ноября в переносе", ([c["day"] for c in j["taken"]], [c["day"] for c in j["carry"]], j["done"]), ([D1], [D0], False))
        eq("в списке — сегодня и 1 ноября, забранного дня нет", (v.get("days"), v.get("got")), (["Сегодня", "1 ноября"], []))
        eq("2 ноября на карточке нет ни словом", [s for s in ("2 ноября", "получено", "Вернуть") if s in (v.get("whole") or "")], [])
        eq("кнопки — за то, что осталось", (v.get("day_btn"), v.get("main")), (["Забрать за сегодня", "Забрать за 1 ноября"], ["Получил за 2 дня", "Соберу завтра"]))
        eq("сверху — сегодня и 1 ноября", (v.get("totals"), v.get("carry")), ("Чаевые 0 AED Выручка 900 AED", "Из них 500 AED за 1 ноября"))
        hist = await get("/api/owner/cash-round/days", days=30)
        r = страница(hist=hist, day=D1, hist_district="bbay")
        eq("в истории 2 ноября B2 — «получено», нажатие — один этот день, на странице района «Вернуть выручку»",
           (ряд(hist, D1, "bbay").get("state"), ряд(hist, D1, "bbay").get("press"), dig(r, "row", "st"), r.get("btn")),
           ("got", [D1], "получено", "Вернуть выручку"))

        print("── B3: забрали только «сегодня», вчера осталось — как было ──────")
        cr = await сбор()
        r, коды = await нажать(cr, "silicon", "Забрать за сегодня")
        eq("отметка ровно за сегодня", (r.get("sent"), коды), ([["POST", "/api/owner/checklist/mark", {"day": D2, "item": "cash:silicon", "done": True, "only": D2}]], [200]))
        cr = await сбор()
        j, v = рн(cr, "silicon"), вид(cr, "silicon")
        eq("сервер: район отмечен за сегодня, перенос остался", (j["done"], j["solo_today"], [c["day"] for c in j["carry"]], j["taken"]), (True, True, [D1], []))
        eq("сегодняшняя строка стоит с «получено» и «Вернуть за сегодня», вчера — к получению", (v.get("days"), v.get("got"), v.get("day_btn"), v.get("main")),
           (["Сегодня", "2 ноября"], ["Сегодня"], ["Вернуть за сегодня", "Забрать за 2 ноября"], ["Получил · снять отметку"]))

    print("\nВСЁ СОШЛОСЬ" if not FAIL else f"\nПРОВАЛЕНО {len(FAIL)}: {FAIL}")
    sys.exit(1 if FAIL else 0)


asyncio.run(main())
