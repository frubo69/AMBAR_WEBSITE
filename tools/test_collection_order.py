"""STAR → «Выручка» → «Сбор»: районы стоят по коду, B1…B5; у района, с которого получать
нечего, — прочерк и «Выручка собрана», одно слово на всю страницу.

Владелец, 12 дек 2026, со снимком страницы с сервера. На снимке районы сверху вниз: B3 (смена
идёт) — прочерк и «Выручку собрал»; B4 — 6 160 AED «за 2 дня»; B1 (смена идёт) — один прочерк;
B2 — «нечего получать» и «0 AED»; B5 (смена идёт) — один прочерк:

  «почему не расставлены по порядку должно быть с b1-b5
   и статус на понятен почему просто прочерк
   если нечего собирать пусть пишет выручка собрана»

Что было. Страница сама уводила вниз районы, где получать нечего, — поэтому первыми стояли B3 и
B4. У такого района справа стоял прочерк (смена идёт) или «0 AED» (смена закрыта), а что это
значит, было сказано только словами «смена идёт» / «нечего получать» в подписи.

Теперь. Районы стоят по коду, что бы ни было с их выручкой и отметками. У района, где получать
нечего, справа прочерк и под ним зелёным «Выручка собрана»; «0 AED» и слов «нечего получать»
нет. О смене — в подписи, как было.

Тем же днём, на две надписи рядом — «Выручку собрал» у района, отмеченного «Получил», и
«Выручка собрана» у района, где получать нечего:

  «ну типо че за микс что значит нечего получать
   значит выручка собрана
   надо приходить к каким то стандартам уже блять там голову сломать можно»

Одно состояние — одно слово. С района сейчас получать нечего — забрали выручку в этом сборе или
её и не было, — и это называется «Выручка собрана» везде на странице: на карточке района (одна
карточка на оба случая, sdcGotCard), в подписи вкладки «Сбор» (было «Получено со всех · N» и
«Получать нечего») и во всплывающем после последнего «Получил» (было «Выручка получена по всем
районам»). Счёт вкладки «N из M районов» — прежний: районы, где было что получать.

Исполняется настоящее: ручки сбора на базе в памяти (cash-round, отметка района, «соберу завтра»)
и отрисовка списка районов и подписи вкладки из owner/index.html (crRender, sdcDistrict, crSteps,
crToggle) в node на маленьком DOM с разбором разметки, с нажатием кнопок карточки. Имена выдуманные, районы настоящие. Тест ничего
никуда не шлёт: ключи ботов обнуляются до загрузки кода.

    python3 tools/test_collection_order.py
    AMBAR_PAGE=/путь/к/прежней/owner/index.html python3 tools/test_collection_order.py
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
ОПЕР = "Тест-оператор"
ВОД = {"jvc": "Тест-водитель А", "bbay": "Тест-водитель Б", "silicon": "Тест-водитель В",
       "alguses": "Тест-водитель Г", "tecom": "Тест-водитель Д"}
staff.drivers = lambda: [{"name": n, "district": d, "operator": ОПЕР} for d, n in ВОД.items()]
own._biz_date = lambda *_: date.fromisoformat(D2)
NOW = datetime.now(timezone.utc)
КОДЫ = ["B1", "B2", "B3", "B4", "B5"]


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
// ── окружение страницы: то, что crRender зовёт вокруг списка районов, — заглушки ──
const EL = {'sc-collection': node('div', {id: 'sc-collection'}), sdcPin: node('div', {id: 'sdcPin'})};
const document = {getElementById: id => EL[id] || null, fonts: null};
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}};
const luc = (n, cls) => '<svg data-i="' + n + '"' + (cls ? ' class="' + cls + '"' : '') + '></svg>';
const fmt = v => String(Math.round(v || 0));
const _toast = t => { TOAST.push(t); };
const askYes = async () => true;
let CR = F.cr, CR_OPEN = new Set(), CR_BUSY = false, CKL = 1, FB_CR = null, FB_CR_AT = 0, ACC_VIEW = 'cashround';
let CRD = {open: false};
let SDC = {open: new Set(), days: new Set(), calc: new Set(), stage: 1};
let CR_DRV_OPEN = new Set();
const FB = {};
function _setText(){} function sdcMount(){} function crStepsPaint(){} function sdcStage(){} function sdcEven(){}
function crDistPrefetch(){} function crBookDrop(){} function _dayIsoFor(){ return '0000-00-00'; }
// После нажатия страница перечитывает сбор: отдаём ей настоящий ответ сервера «после» (F.after), когда он есть.
const ownerApi = {ownerFetch: async (url, o) => { o = o || {}; const m = o.method || 'GET'; SENT.push([m, url, o.body || null]);
  return m === 'GET' && F.after ? F.after : F.cr; }};
// Вкладка «Распределение» здесь не проверяется: её состояние — «заперта», книги не нужны.
function crDistState(){ return {wait: [], waiting: [], ready: [], known: true, any: false, pend: [], sum: 0, confirmed: 0, locked: true, done: false}; }
const fbFmt = fmt;
function run(el, code){ return (function(){ return eval(code); }).call(el); }
/*КУСКИ*/
const cards = () => all(EL['sc-collection'], '.sc-district');
function view(e){
  const t = sel => text(all(e, sel)[0]) || '';
  const nm = all(e, '.sc-district-name')[0];
  return {code: t('.sc-code'), kind: e.tag === 'details' ? 'раскрывается' : 'строка', collected: e.has('sc-collected'),
    name: text(all(e, '.sc-district-name h2')[0]) || text(all(e, '.sc-district-name strong')[0]) || '',
    sub: nm ? nm.kids.filter(k => typeof k !== 'string' && k.tag === 'span' && !k.attrs.class).map(text).join(' | ') : '',
    money: t('.sc-closed-money') || t('.sc-summary-money'), status: t('.sc-summary-status'),
    check: all(e, '.sc-summary-status svg').map(s => s.attrs['data-i']), green: all(e, '.sc-summary-status').some(s => s.has('sc-confirmed')),
    aria: e.attrs['aria-label'] || '', buttons: all(e, '.sc-district-actions button').map(b => text(b)), whole: text(e)};
}
(async () => {
  const out = {};
  crRender();
  if(F.press){
    const c = cards().find(e => text(all(e, '.sc-code')[0]) === F.press[0]);
    const b = c && all(c, 'button').find(k => text(k) === F.press[1]);
    out.pressed = !!b;
    if(b){ await run(b, unesc(b.attrs.onclick || '')); await tick(); }
  }
  out.cards = cards().map(view);
  out.before = text(all(EL['sc-collection'], '.sc-before')[0]) || '';
  out.after_list = (() => { const k = EL['sc-collection'].kids.filter(x => typeof x !== 'string'); return k.map(x => x.attrs.class || x.tag); })();
  out.pin = all(EL.sdcPin, 'button').map(b => [text(b), 'disabled' in b.attrs]);
  out.src_order = ((F.cr || {}).districts || []).map(x => x.code);
  if(typeof sdcOrder === 'function'){
    const mk = (c, i) => ({code: c, id: i});
    const src = ['B3', 'B10', 'B1', 'B9', 'B2'].map(mk);
    out.order = {codes: sdcOrder(src).map(x => x.code), src: src.map(x => x.code), none: sdcOrder(null).length + sdcOrder(undefined).length,
      same: sdcOrder([mk('B1', 1), mk('B1', 2), mk('B1', 3)]).map(x => x.id), nocode: sdcOrder([mk('B2', 1), {id: 2}, mk('B1', 3)]).map(x => x.id)};
  }
  out.sent = SENT.filter(s => s[0] === 'POST'); out.toast = TOAST.slice();
  // Подпись вкладки «Сбор» — настоящей crSteps, на этапе «Сбор» (1) и на этапе «Распределение» (2).
  const tab = stage => { const root = node('div', {}); root.innerHTML = crSteps(stage);
    const b = all(root, 'button')[0], num = b && all(b, '.sc-step-number')[0], ico = num && all(num, 'svg')[0];
    return [text(b && all(b, 'strong')[0]) || '', text(b && all(b, 'small')[0]) || '', ico ? ico.attrs['data-i'] : text(num)]; };
  out.tab = [tab(1), tab(2)];
  process.stdout.write(JSON.stringify(out));
})().catch(e => { process.stdout.write(JSON.stringify({error: String(e && e.stack || e)})); });
"""

КУСКИ = None
НУЖНЫ = {
    "escS": (_line, "function escS(s){"),
    "pluralize": (_fn, "function pluralize(n, one, few, many){"),
    "_dayName": (_const, "const _dayName = d => {"),
    "_utcDate": (_fn, "function _utcDate(iso){"),
    "_hm": (_const, "const _hm = iso => {"),
    "sdcMoney": (_line, "function sdcMoney(v){"),
    "sdcAed": (_line, "function sdcAed(v, cls){"),
    "crRender": (_fn, "function crRender(){"),
    "sdcLaterAll": (_fn, "function sdcLaterAll(d){"),
    "sdcDistrict": (_fn, "function sdcDistrict(x){"),
    "sdcDay": (_fn, "function sdcDay(x, dd, ждут, n){"),
    "sdcDrivers": (_fn, "function sdcDrivers(x, dd, rows, bad){"),
    "sdcDriver": (_fn, "function sdcDriver(r, day){"),
    "sdcCalc": (_fn, "function sdcCalc(x, dd){"),
    "sdcExpenses": (_fn, "function sdcExpenses(x, carry, pendN){"),
    "sdcItem": (_fn, "function sdcItem(e){"),
    "crToggle": (_fn, "async function crToggle(id){"),
    "crLater": (_fn, "async function crLater(id, on){"),
    "crSteps": (_fn, "function crSteps(stage){"),
}
# На прежних страницах этого нет: порядка — до 20f85ff, общего слова и общей карточки — до этой правки.
ЕСЛИ_ЕСТЬ = {"sdcOrder": (_fn, "function sdcOrder(list){"), "SDC_GOT": (_line, "const SDC_GOT = "),
             "sdcGotCard": (_fn, "function sdcGotCard(x, sub){")}


def куски():
    global КУСКИ
    if КУСКИ is None:
        src = open(PAGE, encoding="utf-8").read()
        части = {k: f(src, head) for k, (f, head) in НУЖНЫ.items()}
        нет = [k for k, v in части.items() if not v]
        eq("функции списка районов найдены на странице", нет, [])
        доп = [v for v in (f(src, head) for f, head in ЕСЛИ_ЕСТЬ.values()) if v]
        КУСКИ = "" if нет else "\n".join(list(части.values()) + доп)
    return КУСКИ


def страница(**F):
    """Исполнить страницу на ответе сервера: список районов (и нажатие кнопки в карточке)."""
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
    db._db = AsyncMongoMockClient()["ambar_collection_order"]
    # Как на снимке владельца: B1 и B5 — смена идёт, получать нечего; B2 — смены нет, получать
    # нечего; B3 — смена идёт, не забран вчерашний день; B4 — смена закрыта, не забраны два дня.
    for oid in ("jvc", "silicon", "tecom"):
        await db.shift_open(D2, oid, {"opened_at": NOW, "operator": ОПЕР, "drivers": {ВОД[oid]: True}})
        await db.save_driver_day(D2, ВОД[oid], {"working": True, "shift_open_at": NOW, "shift_close_at": None})
    заказ("c1", D1, "silicon", 900)
    заказ("d0", D0, "alguses", 2000); заказ("d1", D1, "alguses", 4160)
    app = web.Application(); own.setup(app)
    async with TestClient(TestServer(app)) as cl:
        async def get(p, **q):
            r = await cl.get(p, params=q, headers={"Authorization": "tma 1"}); return await r.json()

        async def post(p, b):
            r = await cl.post(p, json=b, headers={"Authorization": "tma 1"}); return r.status, await r.json()

        async def сбор():
            return await get("/api/owner/cash-round", day=D2)

        async def нажать(cr, код, кнопка):
            """Нажать кнопку карточки на настоящей странице и отправить её запрос в настоящую ручку."""
            r = страница(cr=cr, press=[код, кнопка])
            коды = []
            for метод, url, body in r.get("sent") or []:
                st, _ = await post(url, body)
                коды.append(st)
            return r, коды

        def после(cr_до, cr_после, код, кнопка):
            """То же нажатие на странице, которой сервер отвечает уже по-настоящему: что всплыло и что нарисовано сразу."""
            return страница(cr=cr_до, after=cr_после, press=[код, кнопка])

        def вкладка(r):
            return [tuple(t) for t in r.get("tab") or []]

        def карта(r):
            return {c["code"]: c for c in r.get("cards") or []}

        print("── сервер: районы как на снимке ─────────────────────────────────")
        cr = await сбор()
        eq("сервер отдаёт пять районов", [x["code"] for x in cr["districts"]], КОДЫ)
        eq("получать нечего — B1, B2, B5", [x["code"] for x in cr["districts"] if x["empty"]], ["B1", "B2", "B5"])
        eq("смена идёт — B1, B3, B5", [x["code"] for x in cr["districts"] if x["shift"] == "open"], ["B1", "B3", "B5"])
        eq("к получению: B3 — 900 за вчера, B4 — 6 160 за два дня",
           [(x["code"], x["net_all"], len(x["carry"])) for x in cr["districts"] if not x["empty"]], [("B3", 900, 1), ("B4", 6160, 2)])

        print("── порядок: B1…B5, что бы ни было с выручкой ────────────────────")
        r = страница(cr=cr)
        к = карта(r)
        eq("на странице районы стоят по коду", [c["code"] for c in r.get("cards") or []], КОДЫ)
        eq("под списком районов ничего лишнего", (r.get("after_list"), r.get("before")), (["sc-districts"], ""))
        cr_rev = dict(cr, districts=list(reversed(cr["districts"])))
        r2 = страница(cr=cr_rev)
        eq("сервер отдал районы задом наперёд — страница ставит по коду", (r2.get("src_order"), [c["code"] for c in r2.get("cards") or []]),
           (list(reversed(КОДЫ)), КОДЫ))
        о = r.get("order") or {}
        eq("порядок по коду: B10 после B9, список сервера не переставлен",
           (о.get("codes"), о.get("src")), (["B1", "B2", "B3", "B9", "B10"], ["B3", "B10", "B1", "B9", "B2"]))
        eq("порядок: пустой список, равные коды и район без кода", (о.get("none"), о.get("same"), о.get("nocode")), (0, [1, 2, 3], [2, 3, 1]))

        print("── получать нечего: прочерк и «Выручка собрана» ─────────────────")
        for код, имя in (("B1", "JVC"), ("B2", "Бизнес Бей"), ("B5", "Тиком")):
            c = к.get(код) or {}
            eq(f"{код}: строкой, прочерк и зелёным с галочкой «Выручка собрана»",
               (c.get("name"), c.get("kind"), c.get("money"), c.get("status"), c.get("green"), c.get("check")),
               (имя, "строка", "—", "Выручка собрана", True, ["check"]))
            eq(f"{код}: ни «0», ни «AED», ни «нечего получать», кнопок нет",
               ([s for s in ("0 AED", "AED", "нечего получать") if s in (c.get("whole") or "")], c.get("buttons")), ([], []))
            eq(f"{код}: вид тот же, что у собранного района; вслух — «выручка собрана»",
               (c.get("collected"), c.get("aria")), (True, f"{код}, {имя}, выручка собрана"))
        eq("B1 и B5: в подписи «смена идёт»", [(к.get(k) or {}).get("sub") for k in ("B1", "B5")],
           [f"{ОПЕР} · 1 водитель · смена идёт"] * 2)
        eq("B2: смены нет — в подписи только команда", (к.get("B2") or {}).get("sub"), f"{ОПЕР} · 1 водитель")
        eq("B3 и B4: к получению — суммой, раскрываются, статуса нет",
           [((к.get(k) or {}).get("kind"), (к.get(k) or {}).get("money"), (к.get(k) or {}).get("status"), (к.get(k) or {}).get("sub")) for k in ("B3", "B4")],
           [("раскрывается", "900 AED", "", f"{ОПЕР} · 1 водитель · за 2 ноября"), ("раскрывается", "6160 AED", "", f"{ОПЕР} · 1 водитель · за 2 дня")])
        eq("«Заберу всё завтра» стоит и активна", r.get("pin"), [["Заберу всё завтра", False]])
        eq("вкладка «Сбор»: «0 из 2 районов» — счёт прежний, районы, где было что получать",
           (cr.get("need"), cr.get("done"), вкладка(r)), (2, 0, [("Сбор", "0 из 2 районов", "1"), ("Сбор", "0 из 2 районов", "1")]))

        print("── подпись района, где получать нечего ──────────────────────────")
        b2 = next(x for x in cr["districts"] if x["code"] == "B2")
        b1 = next(x for x in cr["districts"] if x["code"] == "B1")
        cr_d = dict(cr, districts=[dict(b1, on=[ВОД["jvc"]]), dict(b2, debt=350, debt_n=2), dict(b2, id="x", code="B6", operator="", drivers=[])])
        к_d = карта(страница(cr=cr_d))
        eq("смену держит один человек — он назван", (к_d.get("B1") or {}).get("sub"), f"{ОПЕР} · 1 водитель · смена идёт · на смене {ВОД['jvc']}")
        eq("заказ в долг — в подписи, как было", (к_d.get("B2") or {}).get("sub"), f"{ОПЕР} · 1 водитель · в долг 350 за 2 заказа — деньги у клиента")
        eq("ни команды, ни смены — подписи нет, статус на месте", ((к_d.get("B6") or {}).get("sub"), (к_d.get("B6") or {}).get("status")), ("", "Выручка собрана"))
        r_b = страница(cr=dict(cr, before=True))
        eq("день до начала учёта: порядок тот же, подпись под списком на месте",
           ([c["code"] for c in r_b.get("cards") or []], r_b.get("after_list"), r_b.get("before"), r_b.get("pin")),
           (КОДЫ, ["sc-districts", "sc-before"], "До начала учёта", [["Заберу всё завтра", True]]))

        print("── B3: «Получил» при идущей смене — та же «Выручка собрана», место то же ─")
        cr_до = cr
        r, коды = await нажать(cr, "B3", "Получил за 02.11")
        eq("страница послала отметку района, ручка приняла", (r.get("pressed"), r.get("sent"), коды),
           (True, [["POST", "/api/owner/checklist/mark", {"day": D2, "item": "cash:silicon", "done": True}]], [200]))
        cr = await сбор()
        r = страница(cr=cr)
        к = карта(r)
        eq("порядок прежний", [c["code"] for c in r.get("cards") or []], КОДЫ)
        c = к.get("B3") or {}
        eq("B3: прочерк и «Выручка собрана» — то же слово, что у района, где получать нечего",
           (c.get("kind"), c.get("money"), c.get("status"), c.get("green"), c.get("check"), c.get("sub"), c.get("aria")),
           ("строка", "—", "Выручка собрана", True, ["check"], f"{ОПЕР} · 1 водитель · смена идёт", "B3, Силикон, выручка собрана"))
        eq("B3 и B1 — одна карточка: вид, статус, галочка, цвет, кнопок нет",
           [tuple((к.get(k) or {}).get(f) for f in ("kind", "collected", "money", "status", "green", "check", "buttons")) for k in ("B3", "B1")],
           [("строка", True, "—", "Выручка собрана", True, ["check"], [])] * 2)
        eq("у остальных статусы прежние", [(k, (к.get(k) or {}).get("status")) for k in ("B1", "B2", "B4", "B5")],
           [("B1", "Выручка собрана"), ("B2", "Выручка собрана"), ("B4", ""), ("B5", "Выручка собрана")])
        eq("вкладка «Сбор»: «1 из 2 районов»", (cr.get("need"), cr.get("done"), вкладка(r)),
           (2, 1, [("Сбор", "1 из 2 районов", "1"), ("Сбор", "1 из 2 районов", "1")]))
        r_п = после(cr_до, cr, "B3", "Получил за 02.11")
        eq("собрано не всё — после «Получил» ничего не всплывает, B3 на странице сразу «Выручка собрана»",
           (r_п.get("toast"), (карта(r_п).get("B3") or {}).get("status")), ([], "Выручка собрана"))

        print("── B4: «Соберу завтра» и «Получил» — район не двигается ─────────")
        r, коды = await нажать(cr, "B4", "Соберу завтра")
        eq("страница послала «соберу завтра», ручка приняла", (r.get("sent"), коды),
           ([["POST", "/api/owner/cash-round/later", {"day": D2, "on": True, "districts": ["alguses"]}]], [200]))
        cr = await сбор()
        r = страница(cr=cr)
        c = карта(r).get("B4") or {}
        eq("B4 на своём месте, сумма и «соберу завтра»", ([x["code"] for x in r.get("cards") or []], c.get("kind"), c.get("money"), c.get("status")),
           (КОДЫ, "раскрывается", "6160 AED", "соберу завтра"))
        st, _ = await post("/api/owner/cash-round/later", {"day": D2, "on": False, "districts": ["alguses"]})
        cr = await сбор()
        cr_до = cr
        r, коды = await нажать(cr, "B4", "Получил за 2 дня")
        eq("отметка района принята", (st, r.get("sent"), коды),
           (200, [["POST", "/api/owner/checklist/mark", {"day": D2, "item": "cash:alguses", "done": True}]], [200]))
        cr = await сбор()
        r = страница(cr=cr)
        eq("собрано всё: порядок прежний, у всех пяти районов одно и то же — прочерк и «Выручка собрана»",
           [(c["code"], c["kind"], c["money"], c["status"]) for c in r.get("cards") or []],
           [(k, "строка", "—", "Выручка собрана") for k in КОДЫ])
        eq("вслух — у всех пяти «выручка собрана»", sorted({c["aria"].split(", ")[-1] for c in r.get("cards") or []}), ["выручка собрана"])
        eq("«Заберу всё завтра» стоит, неактивна", r.get("pin"), [["Заберу всё завтра", True]])
        eq("сервер: к сбору было два района, оба получены", (cr.get("need"), cr.get("done")), (2, 2))

        print("── вкладка «Сбор» и всплывающее: то же слово ────────────────────")
        eq("собрано всё: вкладка — «Выручка собрана»; на этапе «Распределение» в кружке галочка",
           вкладка(r), [("Сбор", "Выручка собрана", "1"), ("Сбор", "Выручка собрана", "check")])
        r_п = после(cr_до, cr, "B4", "Получил за 2 дня")
        eq("последний «Получил»: всплыло «Выручка собрана по всем районам», на странице сразу пять «Выручка собрана»",
           (r_п.get("toast"), [c["status"] for c in r_п.get("cards") or []]), (["Выручка собрана по всем районам"], ["Выручка собрана"] * 5))
        пусто = [x for x in cr_до["districts"] if x["empty"]]
        r_н = страница(cr=dict(cr_до, need=0, done=0, districts=пусто))
        eq("получать было нечего ни с одного района: карточки и вкладка — «Выручка собрана», в кружке галочка",
           ([c["status"] for c in r_н.get("cards") or []], вкладка(r_н)),
           (["Выручка собрана"] * 3, [("Сбор", "Выручка собрана", "1"), ("Сбор", "Выручка собрана", "check")]))
        r_0 = страница(cr=None)
        eq("сбор ещё не пришёл с сервера — вкладка ничего не утверждает", (r_0.get("cards"), вкладка(r_0)),
           ([], [("Сбор", "", "1"), ("Сбор", "", "1")]))
        старый = await get("/api/owner/cash-round", day="2026-10-20")
        r_с = страница(cr=старый)
        eq("день, когда не работал никто (настоящий ответ сервера): получать нечего — пять «Выручка собрана» и та же вкладка",
           (старый.get("need"), [c["status"] for c in r_с.get("cards") or []], вкладка(r_с)),
           (0, ["Выручка собрана"] * 5, [("Сбор", "Выручка собрана", "1"), ("Сбор", "Выручка собрана", "check")]))

    print("── страница по тексту ───────────────────────────────────────────")
    src = open(PAGE, encoding="utf-8").read()
    тело = _fn(src, "function crRender(){") or ""
    eq("список районов crRender берёт из sdcOrder", ("const list = sdcOrder(d.districts);" in тело, "a.empty - b.empty" in src), (True, False))
    eq("функция порядка на странице одна", len(re.findall(r"^function sdcOrder\(", src, re.M)), 1)
    код = "\n".join(l for l in src.split("\n") if not l.lstrip().startswith("//"))     # без комментариев: в них это слово — цитата
    eq("слов «нечего получать» в разметке страницы нет", код.count("нечего получать"), 0)
    eq("слово состояния записано один раз, карточка собранного района — одна",
       (код.count("'Выручка собрана'"), код.count("Выручка собрана"), len(re.findall(r"^const SDC_GOT = 'Выручка собрана';$", src, re.M)),
        len(re.findall(r"^function sdcGotCard\(", src, re.M)), код.count('class="sc-district sc-compact sc-collected"')), (1, 1, 1, 1, 1))
    eq("других слов для этого состояния в разметке страницы нет",
       [w for w in ("Выручку собрал", "выручку собрал", "Получено со всех", "Получать нечего", "Выручка получена по всем", "нечего получать")
        if w in код], [])
    eq("карточка, вкладка и всплывающее берут слово из одного места",
       ("${luc('check')}${SDC_GOT}</span>" in (_fn(src, "function sdcGotCard(x, sub){") or ""),
        "got ? SDC_GOT :" in (_fn(src, "function crSteps(stage){") or ""),
        "_toast(`${SDC_GOT} по всем районам`)" in (_fn(src, "async function crToggle(id){") or ""),
        (_fn(src, "function sdcDistrict(x){") or "").count("return sdcGotCard(x, ")), (True, True, True, 2))
    eq("правила вида для числа в строке без выручки больше нет", src.count(".sc-compact .sc-summary-money"), 0)

    print("\nВСЁ СОШЛОСЬ" if not FAIL else f"\nПРОВАЛЕНО {len(FAIL)}: {FAIL}")
    sys.exit(1 if FAIL else 0)


asyncio.run(main())
