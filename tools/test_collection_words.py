"""STAR → «Финансы» → «Выручка» → «Сбор», карточка района: о расходах — «ждут согласования» без
числа; чаевые слева, выручка справа, у дня справа выручка без чаевых.

Владелец, 11 дек 2026, два сообщения подряд:

  «почему пишет ждеь решения один расход в сборе выручки когда по факту у нас по два расхода на
   два района / пусть вообще не пишет там количество, пусть просто пишет расходы ждут согласования»

  снимок «Выручка 2 995 AED | Чаевые 100 AED» над днём «Сегодня · чаевые 100 AED · 3 095 AED»:
  «короче это путает / переноси чай влево, выручку вправо, а сумму справа которую собрать пиши за
   вычетом чаевых, а не полную сумму, просто чаевые слева сделай чуть более очевидными»

Что было. 1) Число расходов в «Сборе» было своё: сбор держат только расходы из наличных, расход
безналом ждёт решения так же, но в счёт не шёл. Утром 11 декабря в двух районах ждали по два
расхода — один наличными и один безналом, — и карточка каждого писала «1 расход», «Ждёт решения ·
1 расход», «1 ждёт». 2) Сверху у района стояли «Выручка | Чаевые», а у дня справа — сколько сдали
водители, то есть выручка вместе с чаевыми: число дня не совпадало ни с одним из двух верхних.

Теперь. 1) Числа расходов в «Сборе» нет нигде, слова одни — «расходы ждут согласования»: под
суммой свёрнутой карточки, в предупреждении над кнопками, в заголовке и строке «Расходов за
смену», у строки расхода, у водителя и на странице его дня. Когда сбор заперт и что его держит —
как было. 2) Сверху «Чаевые | Выручка»; у дня слева первой в подписи и золотом «Чаевые N AED»,
справа — выручка дня без чаевых: суммы дней складываются в выручку района, чаевые дней — в
чаевые района. «Сдали по факту» сверяется по-прежнему с тем, что сдали водители (обе пачки).

Исполняется настоящее: ручки сбора на базе в памяти (cash-round, «Сдали по факту», страница
водителя) и функции карточки и страницы водителя из owner/index.html в node на маленьком DOM с
разбором разметки, с нажатием. Имена выдуманные, районы настоящие. Тест ничего никуда не шлёт:
ключи ботов обнуляются до загрузки кода.

    python3 tools/test_collection_words.py
    AMBAR_PAGE=/путь/к/прежней/owner/index.html python3 tools/test_collection_words.py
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
ЧАЙ = next(p for p in own._read_catalog() if int(p.get("tip") or 0) > 0)      # позиция каталога с чаевыми
СТАВКА = int(ЧАЙ["tip"])


def заказ(oid, day, office, кто, total, бутылок=0):
    ORDERS[oid] = {"order_id": oid, "office_id": office, "district": office, "driver": кто, "status": "delivered",
                   "total": total, "payment_method": "cash", "day": day, "source": "manual",
                   "timestamp": f"{day}T12:00:00", "confirmed_at": f"{day}T12:00:00", "delivered_at": f"{day}T12:30:00",
                   "items": [{"id": ЧАЙ["id"], "qty": бутылок, "name": "Тест-бутылка", "price": 300}] if бутылок else []}


async def orders_from(since, **_):
    return dict(ORDERS)


own.db.orders_from = orders_from
ВОД_А, ВОД_Б, ВОД_В, ВОД_Г, ОПЕР = "Тест-водитель А", "Тест-водитель Б", "Тест-водитель В", "Тест-водитель Г", "Тест-оператор"
B1, B2, B3 = "jvc", "bbay", "silicon"
staff.drivers = lambda: [{"name": ВОД_А, "district": B1, "operator": ОПЕР},
                         {"name": ВОД_Б, "district": B2, "operator": ОПЕР},
                         {"name": ВОД_В, "district": B2, "operator": ОПЕР},
                         {"name": ВОД_Г, "district": B3, "operator": ОПЕР}]
own._biz_date = lambda *_: date.fromisoformat(D2)
MEAL = staff.meal_of({"working": True})
NOW = datetime.now(timezone.utc)


def расход(kind, kind_t, amount, pay, кто):
    return {"id": f"e-{kind}-{pay}-{amount}", "amount": amount, "comment": "", "kind": kind, "kind_t": kind_t, "plus": False,
            "pay": pay, "by": 0, "by_name": кто, "status": "pending", "at": f"{D2}T22:15:00+04:00"}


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
const BODY = node('body', {}), ACCMID = node('div', {id: 'accMid'});
// ── окружение страницы ──
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}};
const document = {getElementById: id => id === 'accMid' ? ACCMID : null};
const luc = (n, cls) => '<svg data-i="' + n + '"' + (cls ? ' class="' + cls + '"' : '') + '></svg>';
const IC = n => '<svg data-i="' + n + '"></svg>';
const fmt = v => String(Math.round(v || 0));
const _toast = t => { TOAST.push(t); };
let CR = F.cr, CR_OPEN = new Set(), CR_BUSY = false, CKL = 1, FB_CR_AT = 1;
let SDC = {open: new Set(), days: new Set(), calc: new Set(), stage: 1};
let CR_DRV_OPEN = new Set();
let CRV = {open: false, data: null};
const crDrvDay = d => d;
const ownerApi = {ownerFetch: async (url, o) => { o = o || {}; SENT.push([o.method || 'GET', url, o.body || null]); return {ok: true}; }};
function run(el, code){ return (function(){ return eval(code); }).call(el); }
const num = s => { const m = /−?\d+/.exec(String(s || '').replace(/\s/g, '')); return m ? +m[0].replace('−', '-') : null; };
/*КУСКИ*/
(async () => {
  const out = {};
  if(F.district){
    const x = (CR.districts || []).find(d => d.id === F.district);
    BODY.innerHTML = sdcDistrict(x);
    const card = BODY.kids.find(k => typeof k !== 'string');
    const t = sel => text(all(card, sel)[0]);
    const cells = all(card, '.sc-district-totals div').map(d => ({label: text(all(d, 'span')[0]), value: text(all(d, 'strong')[0]), gold: all(d, 'strong.sc-gold').length > 0}));
    const days = all(card, '.sc-day').map(d => { const sm = all(d, '.sc-day-heading small')[0]; const first = sm && sm.kids[0];
      const inp = all(d, 'input')[0];
      return {title: text(all(d, '.sc-day-heading strong')[0]), small: text(sm) || '', tips: text(all(d, '.sc-day-heading .sc-day-tips')[0]),
        tips_first: !!(first && typeof first !== 'string' && first.has('sc-day-tips')),
        money: num(text(all(d, '.sc-day-money strong')[0])), expected: inp ? +inp.attrs['data-expected'] : null, placeholder: inp ? num(inp.attrs.placeholder) : null,
        drivers: all(d, '.sc-driver').map(r => ({name: text(all(r, '.sc-driver-link span')[0]), notes: all(r, '.sc-driver-notes span').map(s => text(s))})),
        calc: all(d, '.sc-calculation dl div').map(r => [text(all(r, 'dt')[0]), text(all(r, 'dd')[0])])}; });
    const exp = all(card, '.sc-expenses')[0];
    const sum = exp ? all(exp, 'summary span') : [];
    const att = all(card, '.sc-attention')[0];
    out.view = {
      status: t('.sc-summary-status') || '', status_cls: all(card, '.sc-summary-status.sc-warning').length,
      attention: att ? [text(all(att, 'strong')[0]), text(all(att, 'small')[0]), att.attrs.onclick || ''] : null,
      totals: cells, carry: t('.sc-carryover') || '', days,
      exp_head: sum.map(s => text(s)),
      exp_rows: exp ? all(exp, '.sc-expense-body div').map(r => [text(all(r, 'span')[0]), text(all(r, 'strong')[0])]) : [],
      main: all(card, '.sc-district-actions button').map(b => [text(b), 'aria-disabled' in b.attrs]),
      whole: text(card)};
    if(F.press){
      const b = all(card, '.sc-district-actions button').find(k => text(k) === F.press);
      out.pressed = !!b;
      if(b){ await run(b, unesc(b.attrs.onclick || '')); await tick(); }
    }
  }
  if(F.driver){
    CRV = {open: true, data: F.driver}; crDriverRender();
    const big = all(ACCMID, '.cr-big').map(b => text(all(b, 'i')[0]));
    out.drv = {whole: text(ACCMID), big, items: all(ACCMID, '.cr-it').map(i => text(all(i, '.cr-it-b')[0])),
      subs: all(ACCMID, '.cr-sub').map(s => text(s)), btn: all(ACCMID, 'button.cdr-act').map(b => [text(b), b.attrs.onclick || ''])};
  }
  out.sent = SENT.filter(s => s[0] === 'POST'); out.toast = TOAST.slice();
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
            "crNeedExp": _fn(src, "function crNeedExp(коды){"),
            "sdcDistrict": _fn(src, "function sdcDistrict(x){"),
            "SDC_GOT": _line(src, "const SDC_GOT = "),
            "sdcGotCard": _fn(src, "function sdcGotCard(x, sub){"),
            "sdcDay": _fn(src, "function sdcDay(x, dd, ждут, n){"),
            "sdcDrivers": _fn(src, "function sdcDrivers(x, dd, rows, bad){"),
            "sdcDriver": _fn(src, "function sdcDriver(r, day){"),
            "sdcCalc": _fn(src, "function sdcCalc(x, dd){"),
            "sdcExpenses": _fn(src, "function sdcExpenses(x, carry, pendN){"),
            "sdcItem": _fn(src, "function sdcItem(e){"),
            "crItem": _fn(src, "function crItem(e){"),
            "crDriverRender": _fn(src, "function crDriverRender(){"),
        }
        нет = [k for k, v in части.items() if not v]
        eq("функции карточки района и страницы водителя найдены на странице", нет, [])
        КУСКИ = "" if нет else "\n".join(части.values())
    return КУСКИ


def страница(**F):
    """Исполнить страницу на ответе сервера: карточка района (и нажатие в ней) или страница водителя."""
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


ЧИСЛО = re.compile(r"\d+\s+(?:расход(?:а|ов)?|жд[её]т)(?![а-яё])")        # «1 расход», «2 расхода», «1 ждёт», «2 ждут»
СЧЁТ = re.compile(r"\d+\s+расход(?:а|ов)?(?![а-яё])")                    # на странице водителя «из них 20 ждёт …» — сумма, не счёт


async def main():
    db._db = AsyncMongoMockClient()["ambar_collection_words"]
    # B1 — чаевые: сегодня две бутылки с чаевыми, вчера одна; вчера не собрано.
    заказ("a1", D1, B1, ВОД_А, 1500, 1)
    заказ("a2", D2, B1, ВОД_А, 2395, 2); заказ("a3", D2, B1, ВОД_А, 700)
    await db.save_driver_day(D1, ВОД_А, {"working": True})
    await db.save_driver_day(D2, ВОД_А, {"working": True})
    # B2 — как утром 11 декабря: у двух водителей по расходу, один наличными, один безналом.
    заказ("b1", D2, B2, ВОД_Б, 2150); заказ("b2", D2, B2, ВОД_В, 450)
    await db.save_driver_day(D2, ВОД_Б, {"working": True, "extras": [расход("fuel", "Заправка", 90, "cash", ВОД_Б)]})
    await db.save_driver_day(D2, ВОД_В, {"working": True, "extras": [расход("fuel", "Заправка", 120, "card", ВОД_В)]})
    # B3 — у одного водителя два расхода: безналом и наличными.
    заказ("c1", D2, B3, ВОД_Г, 1100)
    await db.save_driver_day(D2, ВОД_Г, {"working": True, "extras": [расход("fuel", "Заправка", 110, "card", ВОД_Г),
                                                                    расход("other", "Что-то ещё", 20, "cash", ВОД_Г)]})
    for o, люди in ((B1, [ВОД_А]), (B2, [ВОД_Б, ВОД_В]), (B3, [ВОД_Г])):
        await db.shift_open(D2, o, {"opened_at": NOW, "operator": ОПЕР, "drivers": {n: True for n in люди}})
        for n in люди:
            await db.save_driver_day(D2, n, {"shift_open_at": NOW, "shift_close_at": NOW})
        await db.shift_close(D2, o, {"closed_at": NOW, "by_name": ОПЕР})
    app = web.Application(); own.setup(app)
    async with TestClient(TestServer(app)) as cl:
        async def get(p, **q):
            r = await cl.get(p, params=q, headers={"Authorization": "tma 1"}); return await r.json()

        async def post(p, b):
            r = await cl.post(p, json=b, headers={"Authorization": "tma 1"}); return r.status, await r.json()

        async def сбор():
            return await get("/api/owner/cash-round", day=D2)

        рн = lambda cr, oid: next(x for x in cr["districts"] if x["id"] == oid)
        вид = lambda cr, oid, **k: страница(cr=cr, district=oid, **k)
        ждут = lambda x: sorted((e["kind"], e["amount"], e.get("pay") or "") for e in x["items"] if e["status"] == "pending")

        print("── сервер: что ждёт решения и что из этого держит сбор ──────────")
        cr = await сбор()
        b2, b3 = рн(cr, B2), рн(cr, B3)
        eq("B2: ждут два расхода, из наличных один — 90", (ждут(b2), b2["spend_pending"]),
           ([("fuel", 90, "cash"), ("fuel", 120, "card")], 90))
        eq("B3: ждут два расхода, из наличных один — 20", (ждут(b3), b3["spend_pending"]),
           ([("fuel", 110, "card"), ("other", 20, "cash")], 20))
        eq("у водителей: расход из наличных ждёт у Б и Г, у В — только безналом",
           {r["name"]: r["exp_pending"] for x in (b2, b3) for r in x["recon"]}, {ВОД_Б: 1, ВОД_В: 0, ВОД_Г: 1})

        print("── B2: два расхода ждут — число не стоит нигде ──────────────────")
        r = вид(cr, B2, press="Получил"); v = r.get("view") or {}
        eq("под суммой свёрнутой карточки — «расходы ждут согласования»", (v.get("status"), v.get("status_cls")),
           ("расходы ждут согласования", 1))
        eq("предупреждение над кнопками ведёт в «Расходы смены»", v.get("attention"),
           ["Расходы ждут согласования", "Получение пока недоступно", "crToExp()"])
        eq("заголовок «Расходов за смену»", v.get("exp_head"), ["Расходы за смену", "ждут согласования"])
        eq("строка суммы — «Ждут согласования · 90 AED», без числа расходов",
           [x for x in v.get("exp_rows") or [] if "согласования" in (x[0] or "") and "·" not in (x[0] or "")],
           [["Ждут согласования", "90 AED"]])
        eq("оба расхода стоят строками, каждый «ждёт согласования»",
           sorted(x for x in v.get("exp_rows") or [] if "Заправка" in (x[0] or "")),
           sorted([[f"22:15 · Заправка · {ВОД_Б} · ждёт согласования", "−90 AED"],
                   [f"22:15 · Заправка · {ВОД_В} · безналом — не из наличных · ждёт согласования", "−120 AED"]]))
        eq("в строках расходов «ждёт согласования» дважды, «решения» нет",
           (sum("ждёт согласования" in (x[0] or "") for x in v.get("exp_rows") or []), "решения" in (v.get("whole") or "")), (2, False))
        день = (v.get("days") or [{}])[0]
        eq("у водителя с расходом из наличных — «расходы ждут согласования», у второго пометки нет",
           {d["name"]: d["notes"] for d in день.get("drivers") or []}, {ВОД_Б: ["расходы ждут согласования"], ВОД_В: []})
        eq("в расчёте выручки — «Ждут согласования · 90 AED»",
           [x for x in день.get("calc") or [] if "согласования" in (x[0] or "")], [["Ждут согласования", "90 AED"]])
        eq("числа расходов в карточке нет («1 расход», «1 ждёт»)", ЧИСЛО.findall(v.get("whole") or "?"), [])
        eq("сбор заперт, как был: «Получил» и «Соберу завтра» с замком", v.get("main"), [["Получил", True], ["Соберу завтра", True]])
        eq("нажатие на запертую «Получил» — подсказка, запроса нет", (r.get("pressed"), r.get("toast"), r.get("sent")),
           (True, ["Сначала подтвердите расходы · B2"], []))

        print("── B3: два расхода у одного водителя ────────────────────────────")
        v = вид(cr, B3).get("view") or {}
        eq("под суммой — те же слова, числа нет", (v.get("status"), ЧИСЛО.findall(v.get("whole") or "?")), ("расходы ждут согласования", []))
        eq("строка суммы — «Ждут согласования · 20 AED»",
           [x for x in v.get("exp_rows") or [] if x[0] == "Ждут согласования"], [["Ждут согласования", "20 AED"]])
        eq("оба расхода строками", sum("ждёт согласования" in (x[0] or "") for x in v.get("exp_rows") or []), 2)

        print("── страница дня водителя (из строки водителя в «Сборе») ─────────")
        d = await get("/api/owner/cash-round/driver", day=D2, name=ВОД_Г)
        eq("сервер: у водителя ждёт один расход из наличных на 20", ((d.get("exp") or {}).get("pending_n"), (d.get("exp") or {}).get("pending")), (1, 20))
        p = страница(driver=d).get("drv") or {}
        eq("кнопка в «Расходы смены» — словами, без числа", p.get("btn"), [["Расходы ждут согласования", "crDrvToExp()"]])
        eq("под суммами и под списком — «из них 20 ждёт согласования»",
           [("из них 20 ждёт согласования" in s) for s in p.get("subs") or []][:2], [True, True])
        eq("оба расхода в списке — «ждёт согласования»", sum("ждёт согласования" in (i or "") for i in p.get("items") or []), 2)
        eq("числа расходов и слов «решения», «Решить» на странице нет",
           (СЧЁТ.findall(p.get("whole") or "?"), "решения" in (p.get("whole") or "?"), "Решить" in (p.get("whole") or "?")), ([], False, False))

        print("── B1: чаевые слева, выручка справа ─────────────────────────────")
        b1 = рн(cr, B1)
        сег = {"net": 3095 - 2 * СТАВКА - MEAL, "tips": 2 * СТАВКА, "hand": 3095 - MEAL}
        вч = {"net": 1500 - СТАВКА - MEAL, "tips": СТАВКА, "hand": 1500 - MEAL}
        eq("сервер: сегодня и вчера — выручка, чаевые, сдали", ((b1["net"], b1["tips"], b1["hand"]), [(c["day"], c["net"], c["tips"], c["hand"]) for c in b1["carry"]]),
           ((сег["net"], сег["tips"], сег["hand"]), [(D1, вч["net"], вч["tips"], вч["hand"])]))
        eq("сервер: у района выручка и чаевые за оба дня", (b1["net_all"], b1["tips_all"]), (сег["net"] + вч["net"], 3 * СТАВКА))
        v = вид(cr, B1).get("view") or {}
        eq("сверху слева «Чаевые» (золотом), справа «Выручка»", v.get("totals"),
           [{"label": "Чаевые", "value": f"{3 * СТАВКА} AED", "gold": True},
            {"label": "Выручка", "value": f"{сег['net'] + вч['net']} AED", "gold": False}])
        дни = v.get("days") or []
        eq("дни", [x.get("title") for x in дни], ["Сегодня", "2 ноября"])
        eq("у дня справа — выручка без чаевых", [x.get("money") for x in дни], [сег["net"], вч["net"]])
        eq("у дня слева — «Чаевые N AED», первыми в подписи", [(x.get("tips"), x.get("tips_first"), x.get("small")) for x in дни],
           [(f"Чаевые {сег['tips']} AED", True, f"Чаевые {сег['tips']} AED"), (f"Чаевые {вч['tips']} AED", True, f"Чаевые {вч['tips']} AED")])
        eq("суммы дней справа складываются в выручку района, чаевые дней — в чаевые района",
           (sum(x.get("money") or 0 for x in дни), sum(int(re.sub(r"\D", "", x.get("tips") or "0") or 0) for x in дни)),
           (b1["net_all"], b1["tips_all"]))
        eq("перенос — та же сумма, что справа у вчерашнего дня", v.get("carry"), f"Из них {вч['net']} AED за 2 ноября")
        eq("«Сдали по факту» по-прежнему сверяется с тем, что сдали водители (обе пачки)",
           [(x.get("expected"), x.get("placeholder")) for x in дни], [(сег["hand"], сег["hand"]), (вч["hand"], вч["hand"])])
        eq("сдали = выручка + чаевые (расходов в ожидании и валюты нет)", [x.get("expected") for x in дни],
           [сег["net"] + сег["tips"], вч["net"] + вч["tips"]])
        eq("в расчёте выручки — та же выручка, что справа у дня",
           [next((c[1] for c in x.get("calc") or [] if c[0] == "Выручка"), None) for x in дни], [f"{сег['net']} AED", f"{вч['net']} AED"])
        eq("главная кнопка — как была", v.get("main"), [["Получил за 2 дня", False], ["Соберу завтра", False]])

        print("── «Сдали по факту»: пометка встаёт после чаевых ────────────────")
        st, _ = await post("/api/owner/cash-round/fact", {"day": D2, "district": B1, "fact": сег["hand"], "page": D2})
        v = вид(await сбор(), B1).get("view") or {}
        eq("сдали ровно по приложению — «Чаевые … · сошлось», справа та же выручка",
           (st, (v.get("days") or [{}])[0].get("small"), (v.get("days") or [{}])[0].get("money")),
           (200, f"Чаевые {сег['tips']} AED · сошлось", сег["net"]))
        st, _ = await post("/api/owner/cash-round/fact", {"day": D2, "district": B1, "fact": сег["hand"] - 100, "page": D2})
        v = вид(await сбор(), B1).get("view") or {}
        eq("сдали на 100 меньше — «Чаевые … · остаток 100», выручка справа не меняется",
           (st, (v.get("days") or [{}])[0].get("small"), (v.get("days") or [{}])[0].get("money")),
           (200, f"Чаевые {сег['tips']} AED · остаток 100", сег["net"]))

    print("\nВСЁ СОШЛОСЬ" if not FAIL else f"\nПРОВАЛЕНО {len(FAIL)}: {FAIL}")
    sys.exit(1 if FAIL else 0)


asyncio.run(main())
