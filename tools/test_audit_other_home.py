"""Ревизия: бутылка с чужого района подписана «числился за B3» — в подходе и в
излишке; у бутылок этого района не пишем ничего.

Владелец, 20 дек 2026, о ревизии B1 за 18 дек (излишек 4, из них Black Label 2,
а в «Истории перемещений» Black Label один): «в 19-м подходе мы отсканировали
Black Label, но это какой? … мне нужно понимать конкретно, какой из них пришёл
излишком с другого района»; «чтобы ты писал район только если она с чужого
района … если ревизия на B1 проходит, а black label этот с B3, так и пиши.
Числился за B3».

Было: в подходе — только «Black Label 1», в излишке — «+2 · числится на B3»
одной строкой на обе бутылки.

Сервер (mongomock + настоящие stock_routes и db):
  1. Его случай: своя бутылка, которую прошлая ревизия не нашла, и чужая той же
     позиции в другом подходе. Лист, «Завершить», «Внести на район», история
     перемещений.
  2. Свои и чужие одной позиции в одном подходе, чужие — с двух районов.
  3. Чужая бутылка, уже стоящая в снимке района («Внести на район» не нажали):
     в излишек не идёт — и в подходе без пометки, пока ревизия идёт и после.
  4. Пиво: код чужого района — полкоробки.
  5. Списанная бутылка другого района.
  6. Сканов ревизии уже нет; подходы не прочитались.
Страница (исполнением настоящих функций owner/index.html на ответах сервера):
  А. Подход раскрыт: чужая — своей строкой с пометкой, свои — без.
  Б. Излишек: строка на бутылку, сумма строк — число в шапке раздела.
  В. Крайние случаи строк излишка.
  Г. Лист и сканер говорят то же слово. С 22 дек 2026 сканер ревизии — новый
     экран (пакет владельца «Сканер V2»): откуда бутылка, он показывает
     маршрутом «Числилась B3 → Найдена B1»; прежнего «числится на» нет ни на
     листе, ни в сканере.
  Д. Чуткость: каждую порчу правила ловит провал пункта.

    python3 tools/test_audit_other_home.py            (--без-порч — только сценарии)
"""
import asyncio, json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if os.environ.get("HOME_PATCH"):                       # прогон испорченной копии (Д)
    sys.path.insert(0, os.environ["HOME_PATCH"])
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN",
           "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ["AMBAR_OWNER_IDS"] = "1"
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timedelta, timezone                 # noqa: E402
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                  # noqa: E402
import db, stock_routes as SR                                      # noqa: E402
import owner_routes, pay_notify, backdate                          # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.environ.get("HOME_PAGE") or os.path.join(ROOT, "owner", "index.html")
ТИХО = bool(os.environ.get("HOME_QUIET"))
U = timezone.utc
PREV, DAY = "2026-12-10", "2026-12-18"
B1, B3, B4 = "jvc", "silicon", "alguses"
CAT = SR._catalog()
BL, AB = "p11", "p1"                                   # Black Label, Absolut
BEER = next(p for p, x in CAT.items() if SR._unit(x) > 1)
FAIL, N = [], [0]


def eq(имя, дали, ждём):
    ок = дали == ждём; N[0] += 1
    скажи(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


def скажи(s):
    if not ТИХО:
        print(s)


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


async def reg(district, pid, *codes):
    """Коды стоят на районе с прошлого месяца."""
    at = datetime.now(U) - timedelta(days=20)
    for c in codes:
        await db._db.qr_codes.insert_one({
            "_id": c, "status": "active", "product_id": pid, "product_name": CAT[pid]["name"],
            "district": district, "origin": district, "at": at, "src": "intake",
            "qty": SR.code_qty(CAT[pid]), "label": c})
    SR.base_drop()


async def shelf(**lines):
    """Лист пересчёта каждого района — с чего считает склад."""
    at = datetime.now(U) - timedelta(days=15)
    for o, ln in lines.items():
        await db.save_stock_count(o, "2026-12-01", {
            "district": o, "day": "2026-12-01", "counted_at": at.isoformat(), "first_time": False,
            "counted_by": 0, "lines": [{"id": p, "name": CAT[p]["name"], "price": 100, "unit": SR._unit(CAT[p]),
                                         "actual": q, "counted": True} for p, q in ln.items()]})
    SR.base_drop()


async def base(**lines):
    for c in ("qr_codes", "audit_scans", "stock_audits", "stock_counts", "stock_transfers", "writeoffs"):
        await db._db[c].delete_many({})
    await shelf(**lines)


async def walk(day, *подходы):
    """Ревизия B1: каждый список — один заход в сканер."""
    st, _ = await SR.audit_start(B1, day, 1, "Тест-старший"); await asyncio.sleep(.005)
    for i, codes in enumerate(подходы, 1):
        for c in codes:
            await SR.audit_scan(B1, day, c, 1, "Тест-старший", f"{day}-{i}")
            await asyncio.sleep(.003)


def подходы(x):
    """{номер: [(позиция, район чужой бутылки или None, сколько)]}."""
    return {s["no"]: [(i["id"], i.get("home_code"), i["qty"]) for i in s["items"]] for s in x["sessions"]}


def коды(rep):
    """Бутылки излишка: позиция → [(код, вердикт, район, подход, единиц)]."""
    return {l["id"]: sorted((c["code"], c["verdict"], c["home_code"], c.get("ses"), c.get("qty")) for c in l["codes"])
            for l in (rep["audit"]["over"] or {}).get("lines") or []}


def помечено(x):
    """Сколько единиц с чужих районов названо в подходах."""
    return sum(q for s in подходы(x).values() for _, h, q in s if h is not None)


ОТВЕТЫ = {}                                            # ответы сервера — странице


async def сервер():
    db._db = AsyncMongoMockClient()["ambar_audit_other_home"]
    async def _say(*a, **k): return []
    async def _tell(*a, **k): return 1
    pay_notify.tell_safe = _tell
    owner_routes.notify_owners = _say; owner_routes.notify_owners_force = _say
    backdate.notify = _say
    SR._biz_day = lambda *a, **k: DAY

    скажи("1. Его случай: Black Label 2 в излишке, с B3 — один")
    await base(**{B1: {BL: 3, AB: 2}, B3: {BL: 1}, B4: {AB: 1}})
    await reg(B1, BL, "OWN1", "OWN2", "OWN3"); await reg(B1, AB, "A1", "A2")
    await reg(B3, BL, "FOR1"); await reg(B4, AB, "FORA")
    await walk(PREV, ["OWN1", "OWN2", "A1", "A2"])     # OWN3 прошлая ревизия не нашла
    await SR.audit_finish(B1, PREV, 1, "Тест-старший")
    await walk(DAY, ["OWN1", "A1"], ["A2", "OWN2", "OWN3"], ["FOR1", "FORA"])
    sh = await SR.audit_sheet(B1, DAY)
    ОТВЕТЫ["лист"] = sh
    eq("лист: в подходе 3 обе бутылки с чужих районов, в 1 и 2 — свои без района", подходы(sh),
       {1: [(AB, None, 1), (BL, None, 1)], 2: [(BL, None, 2), (AB, None, 1)], 3: [(AB, "B4", 1), (BL, "B3", 1)]})
    eq("наружу — код района, а не id и не сами коды бутылок",
       sorted({k for s in sh["sessions"] for i in s["items"] for k in i}), ["home_code", "id", "name", "qty"])
    eq("строки листа: чужая — у тех же позиций", {r["id"]: r["other_from"] for r in sh["rows"] if r["other"]},
       {BL: "B3", AB: "B4"})
    st, rep = await SR.audit_finish(B1, DAY, 1, "Тест-старший")
    eq("в итогах подходы те же", подходы(rep), подходы(sh))
    eq("излишек 3: Black Label 2, Absolut 1", (rep["audit"]["over"]["qty"],
       {l["id"]: l["qty"] for l in rep["audit"]["over"]["lines"]}), (3, {BL: 2, AB: 1}))
    eq("каждая бутылка излишка названа: чужая — район и подход 3; своя — без района и подхода", коды(rep),
       {BL: [("FOR1", "other", "B3", 3, 1), ("OWN3", "back", "", None, 1)], AB: [("FORA", "other", "B4", 3, 1)]})
    ОТВЕТЫ["итоги"] = rep
    st, r = await call(SR.handle_audit_over, {"district": B1, "day": DAY, "as": "Тест-старший"})
    eq("«Внести на район»: перевезены две, обе чужие", (st, r["audit"]["over"]["moved"]), (200, 2))
    eq("внесли — бутылка уже на B1, а в итогах по-прежнему «с B3» и подход", (коды(r), подходы(r)), (коды(rep), подходы(rep)))
    ОТВЕТЫ["внесено"] = r
    tr = SR.group_transfers(await db._db.stock_transfers.find({}).to_list(length=50))
    eq("в перемещениях Black Label один — тот, что с B3", [(t["from_code"], t["to_code"], t["qty"], t["way"])
       for t in tr if t["product_id"] == BL], [("B3", "B1", 1, "audit")])
    st, r = await call(SR.handle_audit_report, None, f"district={B1}&day={DAY}")
    eq("отчёт по ссылке — то же", (st, коды(r), подходы(r)), (200, коды(rep), подходы(rep)))
    d = await db.audit_get(B1, DAY)
    eq("в базе запись ревизии без подходов и единиц — это только для экрана",
       sorted({k for l in d["over"]["lines"] for c in l["codes"] for k in c} & {"ses", "qty"}), [])
    await walk(DAY + ".02", ["FOR1", "OWN1"])
    eq("следующая ревизия: бутылка уже своя — района нет", подходы(await SR.audit_sheet(B1, DAY + ".02")), {1: [(BL, None, 2)]})

    скажи("2. Свои и чужие одной позиции в одном подходе")
    await base(**{B1: {BL: 2, AB: 3}, B3: {BL: 2}, B4: {BL: 1}})
    await reg(B1, BL, "O1", "O2"); await reg(B1, AB, "A1", "A2", "A3")
    await reg(B3, BL, "F1", "F2"); await reg(B4, BL, "G1")
    await walk(DAY, ["A1", "A2", "F1", "O1", "A3", "G1", "O2"], ["F2"])
    sh = await SR.audit_sheet(B1, DAY)
    eq("чужие строки — сразу под своей, порядок позиций по общему числу: 4 и 3", подходы(sh)[1],
       [(BL, None, 2), (BL, "B3", 1), (BL, "B4", 1), (AB, None, 3)])
    eq("сумма строк подхода — число в его строке", [(s["no"], s["qty"], sum(i["qty"] for i in s["items"])) for s in sh["sessions"]],
       [(2, 1, 1), (1, 7, 7)])
    st, rep = await SR.audit_finish(B1, DAY, 1, "Тест-старший")
    eq("излишек: две с B3 из подходов 1 и 2, одна с B4", коды(rep),
       {BL: [("F1", "other", "B3", 1, 1), ("F2", "other", "B3", 2, 1), ("G1", "other", "B4", 1, 1)]})
    ОТВЕТЫ["два района"] = rep

    скажи("3. Чужая уже стоит в снимке района")
    await base(**{B1: {BL: 1}, B3: {BL: 2}})
    await reg(B1, BL, "O1"); await reg(B3, BL, "H1", "N1")
    await walk(PREV, ["O1", "H1"])
    st, rep = await SR.audit_finish(B1, PREV, 1, "Тест-старший")   # «Внести на район» не нажали
    eq("прошлая ревизия: H1 — излишек с B3", коды(rep), {BL: [("H1", "other", "B3", 1, 1)]})
    await walk(DAY, ["O1", "H1"], ["N1"])
    sh = await SR.audit_sheet(B1, DAY)
    eq("идёт: H1 в счёте как своя — без района; N1 — с B3", подходы(sh), {1: [(BL, None, 2)], 2: [(BL, "B3", 1)]})
    eq("идёт: в подходах чужих столько же, сколько в строках листа", помечено(sh), sum(r["other"] for r in sh["rows"]))
    st, rep = await SR.audit_finish(B1, DAY, 1, "Тест-старший")
    eq("завершена: то же, и в излишке только N1", (подходы(rep), коды(rep)),
       (подходы(sh), {BL: [("N1", "other", "B3", 2, 1)]}))
    st, r = await call(SR.handle_audit_report, None, f"district={B1}&day={PREV}")
    eq("прошлая ревизия помнит своё: H1 с B3", подходы(r), {1: [(BL, None, 1), (BL, "B3", 1)]})

    скажи("4. Пиво: код — полкоробки")
    await base(**{B1: {BEER: 1}, B4: {BEER: 1}})
    await reg(B1, BEER, "b1", "b2"); await reg(B4, BEER, "x1", "x2")
    await walk(DAY, ["b1", "b2", "x1"])
    st, rep = await SR.audit_finish(B1, DAY, 1, "Тест-старший")
    eq("чужой код — 0,5 коробки: в подходе и в излишке", (подходы(rep), коды(rep)),
       ({1: [(BEER, None, 1), (BEER, "B4", .5)]}, {BEER: [("x1", "other", "B4", 1, .5)]}))
    ОТВЕТЫ["пиво"] = rep

    скажи("5. Списанная бутылка другого района")
    await base(**{B1: {BL: 1}, B3: {BL: 0}})
    await reg(B1, BL, "O1"); await reg(B3, BL, "W1")
    await db._db.qr_codes.update_one({"_id": "W1"}, {"$set": {"status": "written", "out_at": datetime.now(U) - timedelta(days=16)}})
    SR.base_drop()
    await walk(DAY, ["O1"], ["W1"])
    st, rep = await SR.audit_finish(B1, DAY, 1, "Тест-старший")
    eq("в подходе — с B3, в излишке — списана, с B3, подход 2", (подходы(rep), коды(rep)),
       ({1: [(BL, None, 1)], 2: [(BL, "B3", 1)]}, {BL: [("W1", "written", "B3", 2, 1)]}))
    ОТВЕТЫ["списана"] = rep

    скажи("5а. Район в реестре не записан")
    await base(**{B1: {BL: 1}})
    await reg(B1, BL, "O1"); await reg("", BL, "N1", "NW")
    await db._db.qr_codes.update_one({"_id": "NW"}, {"$set": {"status": "written", "out_at": datetime.now(U) - timedelta(days=16)}})
    SR.base_drop()
    await walk(DAY, ["O1", "N1"], ["NW"])
    st, rep = await SR.audit_finish(B1, DAY, 1, "Тест-старший")
    eq("не за B1 — в подходе и в излишке чужая без кода района; списанная — без пометки", (подходы(rep), коды(rep)),
       ({1: [(BL, None, 1), (BL, "", 1)], 2: [(BL, None, 1)]},
        {BL: [("N1", "other", "", 1, 1), ("NW", "written", "", None, 1)]}))
    ОТВЕТЫ["без района"] = rep

    скажи("6. Подходов нет")
    await base(**{B1: {BL: 1, BEER: 0}, B3: {BL: 1}, B4: {BEER: 1}})
    await reg(B1, BL, "O1"); await reg(B3, BL, "F1"); await reg(B4, BEER, "x1", "x2")
    await walk(DAY, ["O1", "F1", "x1"])
    st, rep = await SR.audit_finish(B1, DAY, 1, "Тест-старший")
    было = db.audit_sessions
    async def упал(*a, **k): raise RuntimeError("нет связи")
    db.audit_sessions = упал
    st, r = await call(SR.handle_audit_report, None, f"district={B1}&day={DAY}")
    db.audit_sessions = было
    eq("подходы не прочитались — отчёт есть, район назван, подхода нет", (st, r["sessions"], коды(r)),
       (200, [], {BL: [("F1", "other", "B3", None, 1)], BEER: [("x1", "other", "B4", None, .5)]}))
    await db._db.audit_scans.delete_many({})
    st, r = await call(SR.handle_audit_report, None, f"district={B1}&day={DAY}")
    eq("сканов уже нет — то же", (st, r["sessions"], коды(r)),
       (200, [], {BL: [("F1", "other", "B3", None, 1)], BEER: [("x1", "other", "B4", None, .5)]}))
    ОТВЕТЫ["без сканов"] = r


# ── страница ─────────────────────────────────────────────────────────────────
УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const ОТВ = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const fn = имя => { const m = src.match(new RegExp('\\n((?:async )?function ' + имя + '\\([\\s\\S]*?\\n\\})\\n'))
  || src.match(new RegExp('\\n(function ' + имя + '\\(.*\\})')); if(!m) throw new Error('на странице нет: ' + имя); return m[1]; };
const EL = {};
const el = id => EL[id] || (EL[id] = {id, innerHTML: '', textContent: '', classList: {add(){}, remove(){}, toggle(){}}});
globalThis.document = {getElementById: el, querySelector: () => null};
globalThis.STK = {view: 'report', sheet: null, report: null};
globalThis._setRail = () => {}; globalThis._stkHead = () => {}; globalThis._audHap = () => {};
globalThis.fmtHM = globalThis._hmDubai = iso => String(iso || '').slice(11, 16);
globalThis._dayName = globalThis._audCalT = d => String(d);
globalThis.fmt = n => String(n);
globalThis._SC_CHEV = globalThis._AUD_CHECK = globalThis._CHEV = '';
globalThis.audPage = () => {};
(0, eval)(['escS', 'pluralize', 'fmtQty', '_audUnitTag', '_audSecUnit', '_audU', '_audCoded', 'audUnits', 'audRow',
           'audSesHtml', '_audSesPaint', 'audSesToggle', 'audReport'].map(fn).join('\n'));

const txt = s => s.replace(/<[^>]+>/g, '\u0001').replace(/\u0001+/g, '|').replace(/\s+/g, ' ').replace(/^\||\|$/g, '').trim();
const mid = () => el('stkMid').innerHTML;
// Строки раскрытого подхода: [название, пометка или null, сколько]
const подход = id => { STK.sesOpen = ''; audSesToggle(id);
  const b = mid().split('<div class="ses-items">')[1]; if(!b) return null;
  return [...b.split('</button>')[0].matchAll(/<div><span>([\s\S]*?)<\/span><b>([^<]*)<\/b><\/div>/g)].map(m => {
    const i = m[1].match(/^([\s\S]*?)<i>([\s\S]*?)<\/i>$/); return i ? [i[1], i[2], m[2]] : [m[1], null, m[2]]; }); };
// Раздел «Излишки»: число шапки и строки [название, подпись или null, сколько]
const излишки = rep => { STK.sesOpen = ''; audReport(rep);
  const b = (mid().match(/<div class="aud-sec warn"><div class="aud-sec-h"><span>Излишки<\/span>([\s\S]*)$/) || [])[1] || '';
  const rows = b.split('<div class="aud-r">').slice(1).map(r => [
    (r.match(/<span class="ord-r-n">([^<]*)/) || [])[1],
    (r.match(/<span class="aud-r-s(?: far)?">([^<]*)<\/span>/) || [])[1] ?? null,
    txt((r.match(/<span class="aud-d">([\s\S]*?)<\/span>/) || [])[1] || '')]);
  // Цветом — только строки с чужого района
  const цвет = b.split('<div class="aud-r">').slice(1).filter(r => r.includes('class="aud-r-s far"')).length;
  return {шапка: (b.match(/<b>([^<]*)<u>/) || [])[1], строки: rows, цвет}; };
const R = {};
const ит = ОТВ['итоги'];
audReport(ит);
R.подход3 = подход(ит.sessions.find(s => s.no === 3).id);
audReport(ит); R.подход2 = подход(ит.sessions.find(s => s.no === 2).id);
R.итоги = излишки(ит); R.внесено = излишки(ОТВ['внесено']); R.два = излишки(ОТВ['два района']);
R.пиво = излишки(ОТВ['пиво']); R.безрайона = излишки(ОТВ['без района']); R.списана = излишки(ОТВ['списана']); R.без = излишки(ОТВ['без сканов']);
const с1 = ОТВ['два района']; audReport(с1); R.два_подход1 = подход(с1.sessions.find(s => s.no === 1).id);

// Крайние строки излишка — собранные руками
const C = (verdict, home, home_code, ses, qty) => ({code: 'c', verdict, home, home_code, ...(ses ? {ses} : {}), qty: qty || 1});
const одна = l => излишки({...ит, audit: {...ит.audit, over: {qty: l.qty, lines: [{id: 'p11', name: 'Black <Label> & Co', unit: 1,
  other: 0, written: 0, sold: 0, ...l}]}}}).строки;
R.своя = одна({qty: 1, codes: []});
R.старая = одна({qty: 1, other: 2, codes: [C('other', 'silicon', 'B3', 2), C('other', 'alguses', 'B4', 5)]});
R.безсвоих = одна({qty: 1, other: 1, sold: 1, codes: [C('other', 'silicon', 'B3', 2), C('sold', 'jvc', 'B1')]});
R.неизвестен = одна({qty: 1, other: 1, codes: [C('other', 'office_x', '', 4)]});
R.своясписана = одна({qty: 1, written: 1, codes: [C('written', 'jvc', 'B1', 3)]});
R.порядок = одна({qty: 3, other: 3, codes: [C('other', 'silicon', 'B3', 12), C('other', 'silicon', 'B3', 3), C('other', 'silicon', 'B3', 3)]});
STK.sesOpen = '';
R.разметка = подходТекст([{id: 'x', name: 'A <b> & C', home_code: 'B3', qty: 1}, {id: 'y', name: 'D', home_code: '', qty: 2}]);
function подходТекст(items){ audReport({...ит, sessions: [{no: 1, id: 'z1', from: '', to: '', by_name: '', n: 3, qty: 3, odd: 0, items}]}); return подход('z1'); }

// Лист идущей ревизии: строка позиции
R.лист = ОТВ['лист'].rows.filter(r => r.other).map(r => txt(audRow(r, false)).split('|').filter(x => /числи/.test(x)));
// Сканер и лист: в ревизии одно слово. Лист и отчёт — их функции; сканер — весь
// его блок на странице (от своей метки до audDisposeLens).
R.слова = ['audRow', 'audReport', 'audSesHtml'].map(f => { const c = fn(f);
  return [f, (c.match(/числится на/g) || []).length, (c.match(/числился за \$/g) || []).length > 0]; });
const лa = src.indexOf('// Скан ревизии · star'), лb = src.indexOf('function audDisposeLens(){');
const линза = лa > 0 && лb > лa ? src.slice(лa, лb) : '';
R.сканер = [линза.length > 20000, (линза.match(/числится на/g) || []).length,
  (линза.match(/<small>Числилась<\/small>/g) || []).length, (линза.match(/<small>Найдена<\/small>/g) || []).length];
R.старый_сканер = ['audRowInfo', 'audDone'].filter(f => new RegExp('\\nfunction ' + f + '\\(').test(src));
console.log(JSON.stringify(R));
"""


def страница():
    with tempfile.TemporaryDirectory() as t:
        js, ans = os.path.join(t, "u.js"), os.path.join(t, "ans.json")
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        json.dump(ОТВЕТЫ, open(ans, "w", encoding="utf-8"), ensure_ascii=False)
        p = subprocess.run(["node", js, PAGE, ans], capture_output=True, text=True, timeout=60)
    if p.returncode != 0 or not p.stdout.strip():
        скажи("  FAIL узел не отработал: " + (p.stderr or p.stdout).strip()[-700:]); FAIL.append("упал: узел"); return
    R = json.loads(p.stdout.strip().splitlines()[-1])
    Б, А, П = CAT[BL]["name"], CAT[AB]["name"], CAT[BEER]["name"]

    скажи("А. Подход раскрыт")
    eq("подход 3: обе подписаны, чья какая", R["подход3"], [[А, "числился за B4", "1"], [Б, "числился за B3", "1"]])
    eq("подход 2: свои — без пометок", R["подход2"], [[Б, None, "2"], [А, None, "1"]])
    eq("свои и чужие одной позиции — рядом", R["два_подход1"],
       [[Б, None, "2"], [Б, "числился за B3", "1"], [Б, "числился за B4", "1"], [А, None, "3"]])
    eq("«<» и «&» остались буквами, район неизвестен — словами", R["разметка"],
       [["A &lt;b&gt; &amp; C", "числился за B3", "1"], ["D", "числился за другим районом", "2"]])

    скажи("Б. Излишек")
    когда = next(l["back_date"] for l in ОТВЕТЫ["итоги"]["audit"]["over"]["lines"] if l.get("back"))
    строки = [[Б, "числился за B3 · подход 3", "+1"], [Б, f"числилась, на ревизии {когда} не найдена", "+1"],
              [А, "числился за B4 · подход 3", "+1"]]
    eq("Black Label двумя строками: одна с B3, вторая — своя", sorted(R["итоги"]["строки"], key=str), sorted(строки, key=str))
    eq("строки в сумме — число раздела", (R["итоги"]["шапка"], len(R["итоги"]["строки"])), ("3", 3))
    eq("цветом выделены только чужие: две из трёх; списанная — нет", (R["итоги"]["цвет"], R["два"]["цвет"], R["списана"]["цвет"]), (2, 2, 0))
    eq("после «Внести на район» — те же строки", R["внесено"]["строки"], R["итоги"]["строки"])
    eq("два района — две строки, у B3 оба подхода", (R["два"]["шапка"], R["два"]["строки"]),
       ("3", [[Б, "числился за B3 · подходы 1, 2", "+2"], [Б, "числился за B4 · подход 1", "+1"]]))
    eq("пиво: +0,5 коробки", R["пиво"]["строки"], [[П, "числился за B4 · подход 1", "+0,5|кор"]])
    eq("списанная с B3", R["списана"]["строки"], [[Б, "была списана · числился за B3 · подход 2", "+1"]])
    eq("района в реестре нет: чужая — словами, списанная — без района", R["безрайона"]["строки"],
       [[Б, "числился за другим районом · подход 1", "+1"], [Б, "была списана", "+1"]])
    eq("сканов нет — район без подхода", sorted(R["без"]["строки"], key=str),
       sorted([[Б, "числился за B3", "+1"], [П, "числился за B4", "+0,5|кор"]], key=str))

    скажи("В. Крайние случаи")
    и = "Black &lt;Label&gt; &amp; Co"
    eq("своя лишняя без истории — просто строка", R["своя"], [[и, None, "+1"]])
    eq("чужих кодов больше, чем излишка (ревизии до 16 ноя) — одной строкой, сумма та же", R["старая"],
       [[и, "числился за B3, B4 · 2", "+1"]])
    eq("своих лишних нет, а пометка о своей есть — не теряется", R["безсвоих"],
       [[и, "числился за B3 · подход 2 · ушла с заказом", "+1"]])
    eq("район неизвестен", R["неизвестен"], [[и, "числился за другим районом · подход 4", "+1"]])
    eq("своя списанная — без района", R["своясписана"], [[и, "была списана", "+1"]])
    eq("подходы по порядку и без повторов", R["порядок"], [[и, "числился за B3 · подходы 3, 12", "+3"]])

    скажи("Г. Одно слово в ревизии")
    eq("лист: строка позиции", sorted(R["лист"]), [["числился за B3 · 1"], ["числился за B4 · 1"]])
    eq("«числится на» на листе и в отчёте не осталось, «числился за» — везде", R["слова"],
       [[f, 0, True] for f in ("audRow", "audReport", "audSesHtml")])
    eq("сканер ревизии: «числится на» нет; откуда бутылка — «Числилась», где нашли — «Найдена»", R["сканер"], [True, 0, 1, 1])
    eq("прежней карточки сканера на странице нет", R["старый_сканер"], [])


# ── Д. чуткость ──────────────────────────────────────────────────────────────
# (имя, файл, что, на что) — испорченное правило. Поймана — только провалом
# пункта: упавший прогон не в счёт.
ПОРЧИ = (
    ("в подходе чужая — вместе со своими", "db.py", "чужая = code not in own and (", "чужая = False and ("),
    ("посчитанная своей — с районом", "db.py", "чужая = code not in own and (", "чужая = True and ("),
    ("своя — тоже с районом", "db.py", 'home not in ("", district))', 'home != "")'),
    ("списанная чужая — без района", "db.py", ' or home not in ("", district))', ")"),
    ("два района — одной строкой", "db.py", "(pid, home if чужая else None)", "(pid, чужая)"),
    ("единицы чужого кода — всегда 1", "db.py", 'it["codes"][code] = q', 'it["codes"][code] = 1.0'),
    ("порядок — по числу строки, а не позиции", "db.py",
     'key=lambda x: (-всего[x["id"]], x["name"])', 'key=lambda x: (-x["qty"], x["name"])'),

    ("идёт: посчитанные своими не узнаны", "stock_routes.py",
     "    return set(await _audit_held(district, day))\n", "    return set()\n"),
    ("завершена: посчитанные своими забыты", "stock_routes.py",
     '        return set(a.get("held") or ())\n', "        return set()\n"),
    ("завершённая судит по нынешнему снимку", "stock_routes.py",
     '    if (a or {}).get("finished_at"):\n        return set(a.get("held")', '    if False:\n        return set(a.get("held")'),
    ("наружу — id района", "stock_routes.py", 'OFFICE_CODES.get(it.pop("home"), "")', 'it.pop("home")'),
    ("наружу — коды бутылок", "stock_routes.py", 'it.pop("codes").items()', 'it["codes"].items()'),
    ("строки позиции вразброс", "stock_routes.py",
     '        r["items"].sort(key=lambda x: (место', '        sorted(r["items"], key=lambda x: (место'),
    ("номер подхода в излишке — не назван", "stock_routes.py", '**({"ses": no} if no else {})', "**({})"),
    ("номер подхода — соседний", "stock_routes.py", 'где.update({code: (r["no"], q)', 'где.update({code: (r["no"] + 1, q)'),
    ("сканов нет — пиво целой коробкой", "stock_routes.py", "or (0, unit)", "or (0, 1)"),
    ("излишек — без подходов", "stock_routes.py", '"over": _over_where(view["over"], где)', '"over": view["over"]'),

    ("в подходе пометки нет", "страница", "${i.home_code != null", "${false"),
    ("в подходе пометка у всех", "страница", "${i.home_code != null", "${true"),
    ("излишек — одной строкой", "страница", "const делим = чужих <= (l.qty || 0);", "const делим = false;"),
    ("излишек делим всегда", "страница", "const делим = чужих <= (l.qty || 0);", "const делим = true;"),
    ("своих лишних не видно", "страница", "if(своих > 0 || !части.length) части", "if(!части.length) части"),
    ("своя — тем же цветом", "страница", "части.push([своих, bits, '']);", "части.push([своих, bits, ' far']);"),
    ("своя строка и при нуле", "страница", "if(своих > 0 || !части.length) части", "if(true) части"),
    ("пометка о своей потеряна", "страница", "else части[части.length - 1][1].push(...bits);", ""),
    ("подходы — как попались", "страница", "[...h.ses].sort((a, b) => a - b).join(', ')", "[...h.ses].join(', ')"),
    ("подходы — по буквам", "страница", "[...h.ses].sort((a, b) => a - b).join(', ')", "[...h.ses].sort().join(', ')"),
    ("несколько подходов — «подход»", "страница", "h.ses.size > 1 ? 'подходы' : 'подход'", "'подход'"),
    ("бутылки, а не единицы", "страница", "h.n += c.qty || 1;", "h.n += 1;"),
    ("районы излишка — наоборот", "страница", "[...дома].sort((a, b) => a[0] < b[0] ? -1 : 1).map(",
     "[...дома].sort((a, b) => a[0] < b[0] ? 1 : -1).map("),
    ("списанная чужая в излишке — без района", "страница", "...изДругих('written').map(h => h.чья)", ""),
    ("списанная своя — с районом", "страница", "c.home && c.home !== rep.district", "c.home"),
    ("чужая без района — не названа", "страница", "(вид === 'other' || c.home", "(c.home"),
    ("лист говорит по-старому", "страница", "числился за ${escS(r.other_from", "числится на ${escS(r.other_from"),
    ("сканер говорит по-старому", "страница", "<small>Числилась</small>", "<small>числится на</small>"),
)


def _прогон(**env):
    r = subprocess.run([sys.executable, os.path.abspath(__file__)], capture_output=True, text=True, timeout=180,
                       env={**os.environ, "HOME_QUIET": "1", **env})
    try:
        return json.loads(r.stdout.splitlines()[-1])
    except (IndexError, ValueError):
        return [f"упал: {(r.stderr or r.stdout).strip()[-200:]}"]


def _порча(папка, порча):
    имя, файл, было, стало = порча
    путь = os.path.join(ROOT, *(("owner", "index.html") if файл == "страница" else (файл,)))
    txt = open(путь, encoding="utf-8").read()
    if txt.count(было) != 1:
        return имя, [f"упал: образец встречается {txt.count(было)} раз"]
    где = tempfile.mkdtemp(dir=папка)
    цель = os.path.join(где, "index.html" if файл == "страница" else файл)
    with open(цель, "w", encoding="utf-8") as f:
        f.write(txt.replace(было, стало))
    if файл == "страница":
        return имя, _прогон(HOME_PAGE=цель)
    os.symlink(os.path.join(ROOT, "catalog.json"), os.path.join(где, "catalog.json"))
    return имя, _прогон(HOME_PATCH=где)


def порчи():
    print(f"Д. Чуткость: {len(ПОРЧИ)} порч")
    with tempfile.TemporaryDirectory() as папка, ThreadPoolExecutor(max(2, min(6, (os.cpu_count() or 4) - 2))) as ex:
        for имя, провалы in ex.map(lambda p: _порча(папка, p), ПОРЧИ):
            пунктом = [f for f in провалы if not f.startswith("упал")]
            eq(f"поймана ({len(пунктом)}): {имя}", bool(пунктом) or провалы[:2], True)
    eq("без порчи — чисто", _прогон(), [])


async def main():
    await сервер()
    страница()
    if ТИХО:
        print(json.dumps(FAIL, ensure_ascii=False))
        return 1 if FAIL else 0
    if "--без-порч" not in sys.argv[1:] and not FAIL:
        порчи()
    print("\nИТОГ:", f"все прошли — пунктов {N[0]}" if not FAIL else f"провалено {len(FAIL)} из {N[0]}: {FAIL}")
    return 1 if FAIL else 0

sys.exit(asyncio.run(main()))
