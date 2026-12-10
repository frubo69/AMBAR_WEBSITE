"""STAR → склад → итоги ревизии (отчёт): подходы видны так же, как на листе, пока
ревизия шла (владелец, 10 дек 2026: «сделай еще плз так чтоб в итогах ревизии
тоже можно было посмотреть подходы / прям как когда во время проведения
ревизии»).

Было: карточка «Подходы» стояла только на листе ревизии; сервер подходы отчёту
не отдавал, экран итогов их не рисовал.

Сервер (mongomock + настоящий stock_routes):
  1. Ответ «Завершить» несёт те же подходы, что лист перед завершением.
  2. Отчёт по ссылке (GET) — те же; время строкой, числового id человека нет.
  3. Ответ на решение по недостаче — те же: карточка не пропадает после решения.
  4. Вторая ревизия за сутки: у каждой в отчёте свои подходы.

Страница (исполнением настоящего кода owner/index.html: audReport, audSesHtml,
audSesToggle, audSesAll):
  A. В итогах карточка «Подходы» стоит между итогом и расхождениями: три
     последних подхода, «Все подходы · N».
  B. Нажали на подход — раскрылись его позиции, на экране по-прежнему итоги
     (не лист), подвал с решением на месте; нажали ещё раз — свернулся.
  C. «Все подходы» — все строки и «Свернуть».
  D. Название позиции и имя с «<» и «&» не становятся разметкой.
  E. Подходов нет (или сервер их не прислал) — карточки нет, итоги как были.
  F. Итоги другой ревизии открываются со свёрнутой карточкой, даже если номер
     подхода совпал с раскрытым в прежней.
  G. «Всё сошлось» — карточка тоже есть.
  H. На листе идущей ревизии нажатие перерисовывает лист, как раньше.

    python3 tools/test_audit_report_sessions.py
"""
import asyncio, json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timedelta, timezone                 # noqa: E402
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                  # noqa: E402
import db, stock_routes as SR                                      # noqa: E402
import owner_routes, pay_notify, backdate                          # noqa: E402
from config_offices import OFFICE_CODES                            # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "owner", "index.html")
U = timezone.utc
DAY = "2026-11-15"
K2 = DAY + ".02"
O, O2 = sorted(OFFICE_CODES)[:2]
NAMES = {"p1": "Absolut 1 ltr", "p2": "Stolichnaya 1 ltr"}
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


# ── сервер ───────────────────────────────────────────────────────────────────
def unwrap(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def call(handler, body, query=""):
    req = make_mocked_request("GET" if query else "POST", "/x" + (("?" + query) if query else ""))
    req["owner_id"] = 1
    async def _json(): return body
    req.json = _json
    r = await unwrap(handler)(req)
    return r.status, json.loads(r.body)


async def reg(code, pid, at):
    await db._db.qr_codes.insert_one({
        "_id": code, "status": "active", "product_id": pid, "product_name": NAMES[pid],
        "district": O, "origin": O, "at": at, "src": "intake", "qty": 1, "label": code})
    SR.base_drop()


async def count(o, day, at, lines: dict):
    cat = SR._catalog()
    await db.save_stock_count(o, day, {
        "district": o, "day": day, "counted_at": at.isoformat(), "first_time": False,
        "counted_by": 0, "lines": [{"id": pid, "name": NAMES[pid], "price": 100,
                                     "unit": SR._unit(cat[pid]), "actual": q, "counted": True}
                                    for pid, q in lines.items()]})
    SR.base_drop()


async def see(day, ses, *codes):
    """Один заход в сканер: все его сканы уходят с одной меткой."""
    for c in codes:
        await SR.audit_scan(O, day, c, 1, "Тест-старший", ses)
        await asyncio.sleep(0.02)


def вид(ss):
    """Подходы короче: (номер, метка, кодов, [позиция, сколько])."""
    return None if ss is None else [(x["no"], x["id"], x["n"], [(i["id"], i["qty"]) for i in x["items"]]) for x in ss]


async def сервер():
    db._db = AsyncMongoMockClient()["ambar_audit_report_sessions"]
    async def _say(*a, **k): return []
    async def _tell(*a, **k): return 1
    pay_notify.tell_safe = _tell
    owner_routes.notify_owners = _say
    owner_routes.notify_owners_force = _say
    backdate.notify = _say
    SR._biz_day = lambda *a, **k: DAY

    old = datetime.now(U) - timedelta(days=9)
    await count(O, "2026-11-04", old + timedelta(hours=1), {"p1": 3, "p2": 2})
    await count(O2, "2026-11-04", old + timedelta(hours=1), {"p1": 0, "p2": 0})
    for c in ("A1", "A2", "A3"): await reg(c, "p1", old)
    for c in ("S1", "S2"): await reg(c, "p2", old)

    print("1. «Завершить»: в итогах те же подходы, что были на листе")
    st, _ = await SR.audit_start(O, DAY, 1, "Тест-старший"); await asyncio.sleep(0.02)
    await see(DAY, "aaa", "A1", "S1")
    await see(DAY, "bbb", "S2")                          # A2 и A3 не нашли — недостача 2
    лист = (await SR.audit_sheet(O, DAY))["sessions"]
    eq("лист перед завершением: два подхода, новый сверху", вид(лист),
       [(2, "bbb", 1, [("p2", 1)]), (1, "aaa", 2, [("p1", 1), ("p2", 1)])])
    st, rep = await SR.audit_finish(O, DAY, 1, "Тест-старший")
    eq("ревизия завершена, недостача ждёт решения", (st, rep["audit"]["state"], (rep["audit"].get("short") or {}).get("qty")),
       (200, "pending", 2))
    eq("в ответе «Завершить» подходы есть — те же (было: нет)", вид(rep.get("sessions")), вид(лист))

    print("2. Отчёт по ссылке")
    st, r = await call(SR.handle_audit_report, None, f"district={O}&day={DAY}")
    eq("отчёт отдаёт подходы — те же, что лист (было: нет)", (st, вид(r.get("sessions"))), (200, вид(лист)))
    ss = r.get("sessions") or [{}]
    eq("время подхода строкой, кто сканировал — именем", (isinstance(ss[0].get("from"), str), isinstance(ss[0].get("to"), str),
                                                           ss[0].get("by_name")), (True, True, "Тест-старший"))
    eq("числового id человека в подходе нет", sorted(ss[0]), ["by_name", "from", "id", "items", "n", "no", "odd", "qty", "to"])

    print("3. Решение по недостаче")
    st, r = await call(SR.handle_audit_short, {"district": O, "day": DAY, "blame": False, "as": "Тест-старший"})
    eq("ревизия закрыта, подходы в ответе остались (было: нет)", (st, r["audit"]["state"], вид(r.get("sessions"))),
       (200, "closed", вид(лист)))

    print("4. Вторая ревизия за сутки — свои подходы у каждой")
    st, r = await call(SR.handle_audit_restart, {"district": O, "day": DAY, "as": "Тест-старший"})
    eq("новая ревизия начата своим ключом", (st, r.get("day")), (200, K2))
    await see(K2, "ccc", "A1", "A2")
    await see(K2, "ddd", "S1")
    await see(K2, "eee", "S2")
    st, rep2 = await SR.audit_finish(O, K2, 1, "Тест-старший")
    eq("итоги новой: три её подхода", (st, вид(rep2.get("sessions"))),
       (200, [(3, "eee", 1, [("p2", 1)]), (2, "ddd", 1, [("p2", 1)]), (1, "ccc", 2, [("p1", 2)])]))
    st, r = await call(SR.handle_audit_report, None, f"district={O}&day={DAY}")
    eq("итоги прежней: её два подхода, как были", (st, вид(r.get("sessions"))), (200, вид(лист)))


# ── страница ─────────────────────────────────────────────────────────────────
УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const need = (re, what) => { const m = src.match(re);
  if(!m){ console.log(JSON.stringify({error: 'на странице нет: ' + what})); process.exit(0); }
  return m[0]; };
const opt = re => { const m = src.match(re); return m ? m[0] : ''; };

// ── экран: два блока склада, в которые пишут лист и отчёт ───────────────────
const EL = {};
const el = id => EL[id] || (EL[id] = {id, innerHTML: '', textContent: '', onclick: null,
  classList: {add(){}, remove(){}, toggle(){}}});
globalThis.document = {getElementById: el, querySelector: () => null};

// ── то, что отчёту нужно от остальной страницы ──────────────────────────────
globalThis.STK = {view: 'report', district: 'silicon', sheet: null, report: null};
globalThis._setRail = () => {}; globalThis._stkHead = () => {}; globalThis._audHap = () => {};
globalThis.fmtHM = iso => String(iso || '').slice(11, 16);
globalThis._hmDubai = globalThis.fmtHM;
globalThis._dayName = d => String(d); globalThis._audCalT = d => String(d);
globalThis.fmt = n => String(n);
globalThis.fmtQty = n => String(n).replace('.', ',');
globalThis.audUnits = rows => ({short: 2, over: 0});
globalThis._SC_CHEV = ''; globalThis._AUD_CHECK = ''; globalThis._CHEV = '';
// Лист ревизии: настоящая карточка подходов под пометкой, что это лист.
globalThis.ЛИСТОВ = 0;
globalThis.audPage = () => { ЛИСТОВ++; el('stkMid').innerHTML = 'ЛИСТ' + audSesHtml(STK.sheet || {}); el('stkFoot').innerHTML = 'подвал листа'; };

// ── настоящий код страницы ───────────────────────────────────────────────────
const code = [
  need(/function escS\(s\)\{.*\}/, 'escS'),
  need(/function pluralize\(n, one, few, many\)\{[\s\S]*?\n\}/, 'pluralize'),
  need(/function _audUnitTag\(l\)\{.*\}/, '_audUnitTag'),
  need(/function _audSecUnit\(b\)\{.*\}/, '_audSecUnit'),
  need(/function audSesHtml\(sh\)\{[\s\S]*?\n\}/, 'audSesHtml'),
  opt(/function _audSesPaint\(\)\{.*\}/),
  need(/function audSesToggle\(id\)\{.*\}/, 'audSesToggle'),
  need(/function audSesAll\(\)\{.*\}/, 'audSesAll'),
  need(/function audReport\(rep\)\{[\s\S]*?\n\}/, 'audReport'),
].join('\n');
(0, eval)(code);

const T = (h, m, s) => `2026-12-10T${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s || 0).padStart(2, '0')}+00:00`;
const SES = [
  {no: 5, id: 's5', from: T(12, 13), to: T(12, 14, 10), by_name: 'Тест-старший', n: 4, qty: 2, odd: 0,
   items: [{id: 'p43', name: 'Corona Extra 0.355 bottle', qty: 2}]},
  {no: 4, id: 's4', from: T(12, 10), to: T(12, 10, 30), by_name: 'Тест <b>старший</b>', n: 2, qty: 2, odd: 1,
   items: [{id: 'p97', name: 'Pinot <Noir> & Co', qty: 2}]},
  {no: 3, id: 's3', from: T(12, 6), to: T(12, 6, 40), by_name: 'Тест-старший', n: 2, qty: 2, odd: 0,
   items: [{id: 'p59', name: 'Tanqueray 1 ltr', qty: 1}, {id: 'p63', name: 'Drumshanbo 0.7', qty: 1}]},
  {no: 2, id: 's2', from: T(11, 59), to: T(11, 59, 50), by_name: 'Тест-старший', n: 3, qty: 3, odd: 0,
   items: [{id: 'p10', name: 'Red Label 1 ltr', qty: 3}]},
  {no: 1, id: 's1', from: T(11, 51), to: T(11, 52, 40), by_name: 'Тест-старший', n: 5, qty: 5, odd: 0,
   items: [{id: 'p1', name: 'Absolut 1 ltr', qty: 5}]},
];
const REP = (district, code, name, sessions, short) => ({
  district, district_code: code, district_name: name, day: '2026-12-10',
  audit: {state: short ? 'pending' : 'closed', date: '2026-12-10', closed_at: T(13, 0),
          short: short ? {qty: 2, aed: 400, lines: [{id: 'p1', name: 'Absolut 1 ltr', qty: 2, loss: 400}]} : null, over: null},
  totals: {positions: 6, scan_qty: 16, short_qty: short ? 2 : 0, short_aed: short ? 400 : 0},
  rows: [], alien: null, sessions});

const mid = () => el('stkMid').innerHTML;
const cnt = (re) => (mid().match(re) || []).length;
const see = () => ({
  card: cnt(/class="sc ses-card"/g),
  cap: (mid().match(/<span>Подходы<\/span><i>([^<]*)<\/i>/) || [])[1] || null,
  nos: (mid().match(/<b>Подход (\d+)<\/b>/g) || []).map(s => +s.replace(/\D/g, '')),
  open: cnt(/class="ses-items"/g),
  all: (mid().match(/<button class="ses-all"[^>]*>([^<]*)<\/button>/) || [])[1] || null,
  report: cnt(/class="aud-res"/g), secs: cnt(/class="aud-sec /g),
  order: [mid().indexOf('class="aud-res"'), mid().indexOf('class="sc ses-card"'), mid().indexOf('class="aud-sec ')],
  foot: el('stkFoot').innerHTML.replace(/<[^>]+>/g, ''),
  view: STK.view, листов: ЛИСТОВ,
});
const R = {};

// A. Итоги с расхождениями
audReport(REP('silicon', 'B3', 'Силикон', SES, true));
R.A = see();
R.A_sub5 = (mid().match(/<b>Подход 5<\/b><i>([^<]*)<\/i>/) || [])[1] || null;
R.A_sub4 = (mid().match(/<b>Подход 4<\/b><i>([^<]*)<\/i>/) || [])[1] || null;

// B. Нажали на подход
audSesToggle('s5');
R.B = see();
R.B_items = (mid().match(/<div class="ses-items">([\s\S]*?)<\/div><\/div>/) || [])[1] || null;
audSesToggle('s5');
R.B2 = see();

// C. Все подходы
audSesAll();
R.C = see();
// D. Разметка в названии и имени
audSesToggle('s4');
R.D = {raw: mid().includes('<Noir>') || mid().includes('<b>старший</b>'),
       esc: mid().includes('Pinot &lt;Noir&gt; &amp; Co') && mid().includes('Тест &lt;b&gt;старший&lt;/b&gt;')};
audSesAll();
R.C2 = see();

// F. Итоги другой ревизии — подход с тем же номером и меткой не раскрыт
audSesAll();                                   // у прежней: раскрыт s4 и «все»
audReport(REP('alguses', 'B4', 'Алгусес', [{...SES[1], no: 1}], true));
R.F = see();
audReport(REP('silicon', 'B3', 'Силикон', SES, true));
R.F2 = see();

// E. Подходов нет
audReport(REP('silicon', 'B3', 'Силикон', undefined, true));
R.E1 = see();
audReport(REP('silicon', 'B3', 'Силикон', [], true));
R.E2 = see();
audReport(REP('silicon', 'B3', 'Силикон', [{...SES[0], n: 0}], true));
R.E3 = see();

// G. Всё сошлось
audReport(REP('tecom', 'B5', 'Тиком', SES.slice(4), false));
R.G = see();

// H. Лист идущей ревизии
STK.view = 'sheet'; STK.report = null;
STK.sheet = {district: 'bbay', day: '2026-12-10', sessions: SES.slice(3)};
ЛИСТОВ = 0; audPage(); ЛИСТОВ = 0;
audSesToggle('s2');
R.H = see(); R.H_sheet = mid().startsWith('ЛИСТ');

console.log(JSON.stringify(R));
"""


def страница():
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(УЗЕЛ); js = f.name
    try:
        p = subprocess.run(["node", js, PAGE], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(js)
    if p.returncode != 0 or not p.stdout.strip():
        print("  FAIL узел не отработал:", (p.stderr or p.stdout).strip()[-600:]); FAIL.append("узел"); return
    R = json.loads(p.stdout.strip().splitlines()[-1])
    if R.get("error"):
        print("  FAIL", R["error"]); FAIL.append(R["error"]); return
    k = lambda x, *ключи: tuple(x.get(i) for i in ключи)

    print("A. Итоги с расхождениями: карточка между итогом и расхождениями")
    a = R["A"]
    eq("карточка «Подходы» в итогах есть (было: нет)", k(a, "card", "cap"), (1, "5 · 16 бутылок"))
    eq("три последних подхода и «Все подходы · 5»", k(a, "nos", "all"), ([5, 4, 3], "Все подходы · 5"))
    eq("стоит после итога и перед расхождениями", a["order"][0] < a["order"][1] < a["order"][2] and a["order"][0] >= 0, True)
    eq("строка подхода: время, сколько шёл, кто", R["A_sub5"], "12:13 – 12:14 · 1 мин · Тест-старший")
    eq("код с вопросом в подходе назван", (R["A_sub4"] or "").endswith("1 с вопросом"), True)
    eq("итоги и решение на месте", k(a, "report", "secs", "foot"), (1, 1, "Принять решение"))

    print("B. Нажали на подход")
    b = R["B"]
    eq("раскрылся, на экране по-прежнему итоги, лист не рисовался", k(b, "open", "report", "secs", "view", "листов"),
       (1, 1, 1, "report", 0))
    eq("в раскрытом — его позиции", "Corona Extra 0.355 bottle" in (R["B_items"] or "") and "<b>2</b>" in (R["B_items"] or ""), True)
    eq("подвал с решением остался", b["foot"], "Принять решение")
    eq("нажали ещё раз — свернулся", k(R["B2"], "open", "report"), (0, 1))

    print("C. «Все подходы»")
    eq("все пять и «Свернуть»", k(R["C"], "nos", "all", "report"), ([5, 4, 3, 2, 1], "Свернуть", 1))
    eq("«Свернуть» — снова три", k(R["C2"], "nos", "all"), ([5, 4, 3], "Все подходы · 5"))

    print("D. Разметка")
    eq("название и имя с «<» и «&» — текстом", (R["D"]["raw"], R["D"]["esc"]), (False, True))

    print("E. Подходов нет")
    eq("сервер не прислал — карточки нет, итоги как были", k(R["E1"], "card", "report", "secs", "foot"), (0, 1, 1, "Принять решение"))
    eq("пустой список — карточки нет", k(R["E2"], "card", "report"), (0, 1))
    eq("подход без сканов — не подход", k(R["E3"], "card", "report"), (0, 1))

    print("F. Итоги другой ревизии")
    eq("карточка свёрнута: подход с той же меткой не раскрыт", k(R["F"], "card", "nos", "open", "all"), (1, [1], 0, None))
    eq("вернулись к прежней — тоже свёрнута", k(R["F2"], "nos", "open", "all"), ([5, 4, 3], 0, "Все подходы · 5"))

    print("G. Всё сошлось")
    eq("карточка есть, расхождений нет, решать нечего", k(R["G"], "card", "nos", "report", "secs", "foot"), (1, [1], 1, 0, ""))

    print("H. Лист идущей ревизии")
    eq("нажатие перерисовало лист, подход раскрыт", (R["H_sheet"], *k(R["H"], "open", "листов", "report", "view")),
       (True, 1, 1, 0, "sheet"))


async def main():
    await сервер()
    страница()
    print("\nИТОГ:", "все прошли" if not FAIL else f"провалено: {FAIL}")
    return 1 if FAIL else 0

sys.exit(asyncio.run(main()))
