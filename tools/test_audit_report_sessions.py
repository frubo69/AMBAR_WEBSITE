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

Страница. С 22 дек 2026 отчёт и лист рисует новый вид ревизии (пакет владельца
«Ревизия · STAR и приложение водителя», общий модуль vendor/ambar-rev.js); здесь
исполняются настоящие блок «Ревизия · новый вид (STAR)» страницы и модуль — на
стенде tools/aud_lens_stand.js (pages: true), отчёт открывается так же, как из
чек-листа (audReportOpen), кнопки нажимаются настоящие:
  A. В отчёте с расхождениями две вкладки — «Итог» и «Подходы · N»; на
     «Подходах» — счёт сканов, три последних подхода, «Все подходы · N»;
     решение внизу на обеих.
  B. Нажали на подход — раскрылись его позиции, на экране по-прежнему отчёт
     (не лист), запросов нет, решение на месте; нажали ещё раз — свернулся.
  C. «Все подходы» — все строки и «Свернуть».
  D. Название позиции и имя с «<» и «&» не становятся разметкой.
  E. Подходов нет (или сервер их не прислал, или подход без сканов) — на
     вкладке «Сканов нет», итог как был.
  F. Отчёт другой ревизии открывается со свёрнутыми подходами, даже если метка
     подхода совпала с раскрытым в прежней; вернулись к прежней — тоже.
  G. «Всё сошлось» — подходы на самой странице, решать нечего.
  H. На листе идущей ревизии подходы — вкладкой листа, раскрываются так же.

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
PAGE = os.environ.get("AMBAR_OWNER_PAGE") or os.path.join(ROOT, "owner", "index.html")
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
const {makeStand} = require(process.argv[2]);
const ROOT = process.argv[3], page = process.argv[4];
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

// Сервер стенда отвечает отчётом, который назначил тест; остальное (районы, лист) — полка стенда.
let ОТЧЁТ = null;
const S = makeStand({root: ROOT, role: 'star', page, pages: true, T0: Date.UTC(2026, 11, 10, 9, 30),
  respond: имя => имя === '/report' ? ОТЧЁТ : undefined});
const mid = () => S.one('#stkMid').innerHTML;
const отчёт = async rep => { ОТЧЁТ = rep; await S.wait(S.G.audReportOpen(rep.district, rep.day, 'stock')); };
const подходы = () => S.document.querySelectorAll('#rv-ambar .session').filter(x => S.shown(x) !== null);
const подход = no => S.shown(подходы().find(x => S.txt(x.querySelector('strong')) === 'Подход ' + no) || null);
const see = () => ({
  page: S.page(), view: S.view(), head: S.head(), foot: S.foot(),
  tabs: S.document.querySelectorAll('#rv-ambar [data-go^="tab."]').filter(b => S.shown(b) !== null).map(b => S.txt(b)),
  nos: подходы().map(x => +S.txt(x.querySelector('strong')).replace(/\D/g, '')),
  open: S.document.querySelectorAll('#rv-ambar .session .fold.unfold').length,
  all: S.txt(S.one('#rv-ambar [data-go="more"]')),
  text: S.body(), ушло: S.sent().length,
});
const R = {}, СБОЙ = [];
const пункт = async (имя, fn) => { try{ await fn(); }catch(e){ СБОЙ.push(имя + ': ' + String(e && e.stack || e).split('\n').slice(0, 3).join(' | ')); } };

(async () => {
  await пункт('A', async () => {
    await отчёт(REP('d3', 'B3', 'Третий', SES, true));
    R.A_итог = see();
    R.A_нажали = S.go('tab.1'); await S.run(300);
    R.A = see(); R.A_5 = подход(5); R.A_4 = подход(4);
  });
  await пункт('B', async () => {
    const n = S.sent().length;
    S.go('fold.s5'); await S.run(100);
    R.B = see(); R.B_5 = подход(5); R.B_ушло = S.sent().length - n;
    S.go('fold.s5'); await S.run(100);
    R.B2 = see(); R.B2_5 = подход(5);
  });
  await пункт('C', async () => {
    S.go('more'); await S.run(100); R.C = see();
    // D. Разметка в названии и имени
    S.go('fold.s4'); await S.run(100);
    R.D = {raw: mid().includes('<Noir>') || mid().includes('<b>старший</b>'),
           esc: mid().includes('Pinot &lt;Noir&gt; &amp; Co') && mid().includes('Тест &lt;b&gt;старший&lt;/b&gt;'), текст: подход(4)};
    S.go('more'); await S.run(100); R.C2 = see();
  });
  await пункт('F', async () => {
    // у прежней: раскрыт s4 и «все»
    S.go('more'); await S.run(100); R.F0 = see();
    await отчёт(REP('d4', 'B4', 'Четвёртый', [{...SES[1], no: 1}], true)); S.go('tab.1'); await S.run(300);
    R.F = see();
    await отчёт(REP('d3', 'B3', 'Третий', SES, true)); S.go('tab.1'); await S.run(300);
    R.F2 = see();
  });
  await пункт('E', async () => {
    for(const [k, ses] of [['E1', undefined], ['E2', []], ['E3', [{...SES[0], n: 0}]]]){
      await отчёт(REP('d3', 'B3', 'Третий', ses, true)); const итог = see();
      S.go('tab.1'); await S.run(300); R[k] = {итог, подходы: see()}; }
  });
  await пункт('G', async () => {
    await отчёт(REP('d5', 'B5', 'Пятый', SES.slice(4), false));
    R.G = see(); R.G_1 = подход(1);
  });
  await пункт('H', async () => {
    // Лист идущей ревизии: два захода камерой — два подхода
    for(const [c, ses] of [['r1', 'h1'], ['r2', 'h1'], ['a1', 'h2']]) S.srv.scan({code: c, ses, rid: c});
    await S.openSheet();
    R.H_лист = see(); S.go('tab.1'); await S.run(300);
    const n = S.sent().length; R.H = see();
    S.go('fold.h2'); await S.run(100);
    R.H_раскрыт = see(); R.H_2 = подход(2); R.H_ушло = S.sent().length - n;
  });
  R.СБОЙ = СБОЙ; R.предупреждения = S.warnings.slice(); R.сказано = S.said.slice();
  console.log(JSON.stringify(R));
})().catch(e => { console.error(e); process.exit(1); });
"""


def страница():
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(УЗЕЛ); js = f.name
    try:
        p = subprocess.run(["node", js, os.path.join(ROOT, "tools", "aud_lens_stand.js"), ROOT, PAGE], capture_output=True, text=True, timeout=120)
    finally:
        os.unlink(js)
    if p.returncode != 0 or not p.stdout.strip():
        print("  FAIL узел не отработал:", (p.stderr or p.stdout).strip()[-900:]); FAIL.append("узел"); return
    R = json.loads(p.stdout.strip().splitlines()[-1])
    k = lambda x, *ключи: tuple((x or {}).get(i) for i in ключи)
    eq("сценарий страницы дошёл до конца, предупреждений и всплывающих сообщений нет", (R["СБОЙ"], R["предупреждения"], R["сказано"]), ([], [], []))
    for key, v in sorted(R.items()):
        if os.environ.get("AUD_SES_DUMP"): print("   ", key, "=", json.dumps(v, ensure_ascii=False)[:900])

    print("A. Отчёт с расхождениями: «Итог» и «Подходы»")
    eq("открыт отчёт: шапка, две вкладки, внизу решение", k(R.get("A_итог"), "page", "view", "head", "tabs", "foot"),
       ("report", "report", ["B3 · Третий", "Отчёт · Ждёт решения"], ["Итог", "Подходы 5"], ["Принять решение"]))
    eq("на «Итоге» — расхождения, подходов нет", ("Недостача 2 бутылки Absolut 1 ltr −2 400 AED" in R["A_итог"]["text"], R["A_итог"]["nos"]), (True, []))
    a = R.get("A") or {}
    eq("«Подходы»: счёт сканов, три последних подхода и «Все подходы · 5»", (R.get("A_нажали"), "Всего 16 сканов" in a.get("text", ""), *k(a, "nos", "all")),
       (True, True, [5, 4, 3], "Все подходы · 5"))
    eq("строка подхода: время, сколько шёл, кто, сколько сканов", R.get("A_5"), "Подход 5 16:13 – 16:14 · 1 мин · Тест-старший 4 скана")
    eq("код с вопросом в подходе назван", "С вопросом · 1" in (R.get("A_4") or ""), True)
    eq("расхождений на «Подходах» нет, решение на месте, страница та же", ("Absolut 1 ltr" in a.get("text", ""), *k(a, "page", "foot")),
       (False, "report", ["Принять решение"]))

    print("B. Нажали на подход")
    eq("раскрылся: его позиции; на экране по-прежнему отчёт, запросов нет", (R.get("B_5"), *k(R.get("B"), "open", "page", "view"), R.get("B_ушло")),
       ("Подход 5 16:13 – 16:14 · 1 мин · Тест-старший 4 скана Corona Extra 0.355 bottle 2", 1, "report", "report", 0))
    eq("решение осталось внизу", (R.get("B") or {}).get("foot"), ["Принять решение"])
    eq("нажали ещё раз — свернулся", (R.get("B2_5"), *k(R.get("B2"), "open", "page")),
       ("Подход 5 16:13 – 16:14 · 1 мин · Тест-старший 4 скана", 0, "report"))

    print("C. «Все подходы»")
    eq("все пять и «Свернуть»", k(R.get("C"), "nos", "all", "page"), ([5, 4, 3, 2, 1], "Свернуть", "report"))
    eq("«Свернуть» — снова три", k(R.get("C2"), "nos", "all"), ([5, 4, 3], "Все подходы · 5"))

    print("D. Разметка")
    eq("название и имя с «<» и «&» — текстом", (R["D"]["raw"], R["D"]["esc"]), (False, True))
    eq("на экране они читаются как есть", R["D"]["текст"], "Подход 4 16:10 · Тест <b>старший</b> С вопросом · 1 2 скана Pinot <Noir> & Co 2")

    print("E. Подходов нет")
    for key, что in (("E1", "сервер не прислал"), ("E2", "пустой список"), ("E3", "подход без сканов — не подход")):
        e = R.get(key) or {}
        eq(f"{что}: итог как был, на вкладке «Подходы 0» — «Сканов нет», решение на месте",
           (k(e.get("итог"), "page", "tabs", "foot"), "Недостача 2 бутылки Absolut 1 ltr −2 400 AED" in (e.get("итог") or {}).get("text", ""),
            (e.get("подходы") or {}).get("nos"), "Подходы Сканов нет" in (e.get("подходы") or {}).get("text", ""), (e.get("подходы") or {}).get("foot")),
           (("report", ["Итог", "Подходы 0"], ["Принять решение"]), True, [], True, ["Принять решение"]))

    print("F. Отчёт другой ревизии")
    eq("у прежней раскрыт подход и показаны все", k(R.get("F0"), "nos", "open", "all"), ([5, 4, 3, 2, 1], 1, "Свернуть"))
    eq("другая открыта со свёрнутыми подходами: подход с той же меткой не раскрыт", k(R.get("F"), "head", "tabs", "nos", "open", "all"),
       (["B4 · Четвёртый", "Отчёт · Ждёт решения"], ["Итог", "Подходы 1"], [1], 0, None))
    eq("вернулись к прежней — тоже свёрнута, три последних", k(R.get("F2"), "head", "nos", "open", "all"),
       (["B3 · Третий", "Отчёт · Ждёт решения"], [5, 4, 3], 0, "Все подходы · 5"))

    print("G. Всё сошлось")
    g = R.get("G") or {}
    eq("подходы на самой странице, вкладок и расхождений нет, решать нечего", (*k(g, "page", "head", "tabs", "nos", "foot"), "Всё сошлось" in g.get("text", ""), "Недостача" in g.get("text", "")),
       ("report", ["B5 · Пятый", "Отчёт · Закрыта 17:00"], [], [1], [], True, False))
    eq("строка подхода", R.get("G_1"), "Подход 1 15:51 – 15:52 · 1 мин · Тест-старший 5 сканов")

    print("H. Лист идущей ревизии")
    eq("лист открыт: «Позиции 4» и «Подходы 2»", k(R.get("H_лист"), "page", "view", "tabs", "nos"), ("sheet", "sheet", ["Позиции 4", "Подходы 2"], []))
    eq("на «Подходах» два подхода, оба свёрнуты", k(R.get("H"), "nos", "open", "all"), ([2, 1], 0, None))
    eq("нажали — подход раскрыт на листе, запросов нет", (R.get("H_2"), *k(R.get("H_раскрыт"), "open", "page", "view"), R.get("H_ушло")),
       ("Подход 2 13:00 · Проверяющий 1 скан Absolut <1 ltr> & Co 1", 1, "sheet", "sheet", 0))


async def main():
    await сервер()
    страница()
    print("\nИТОГ:", "все прошли" if not FAIL else f"провалено: {FAIL}")
    return 1 if FAIL else 0

sys.exit(asyncio.run(main()))
