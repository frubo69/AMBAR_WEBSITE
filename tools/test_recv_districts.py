"""STAR → «Учёт» → «Закупка» → «Барракуда»: в блоке «Приём товара», пока магазин не ответил,
стоят только районы, куда везём, — снятые с заявки («Не везём») в список не идут, возвращённые
возвращаются (владелец, 14 дек 2026, со снимками: «Заявка» на 14 декабря — B4 и B5 «Не везём ·
выключен», а на хабе «Приём товара · ждём магазин» все пять районов: «и смотри видишь страницу
прием товара ждем магазин / не помещай туда все районы, помещай только те на которые везем /
видишь у нас допустим на два района не везут, так значит и оставляй три / если добавят обратно
тогда уже возвращай»).

Что было. Карточка заявки на хабе (auOrderCard) показывала районы поставки только после ответа
магазина (правило 24 окт 2026: «заявка на один район не должна показывать четыре пустых
строки»), а до ответа — все районы заявки, и снятые тоже.

mongomock + настоящие ручки: заявка (GET stock/order), снять и вернуть район (POST
stock/order/district — её же зовёт панель оператора), список поставок (GET supply); страница —
исполнением её настоящих функций в node (auOrderCard, auRecvDistricts, supStage, _supCur,
_supMain) на ответах этих ручек. Ожидаемый список районов тест считает сам — по тому, какие
районы он снял, а не по ответу сервера.

  A. Магазин не ответил. Все районы в заявке — пять строк по порядку B1…B5. Сняли два, как на
     снимке, — три строки; вернули один — четыре; район снял оператор — его нет; оставили один —
     одна строка; сняли и его — строк нет, «Районы не выбраны» (с 16 дек 2026 сервер даёт снять и
     последний район, до того — 409 last_district); вернули все — снова пять. Счётчик
     «ждём магазин», строки не нажимаются, число строк для вида хаба — по тому, что на экране.
     Предварительный расчёт (заявка ещё не собрана) — то же правило.
  B. Магазин ответил — районы поставки, как было: снятые потом флажки не в счёт, отменённый
     район поставки на месте со словом «отменён», строки ведут в приёмку.
  C. Собранные руками ответы: район, чья смена ещё идёт (заявка собирается по районам), в списке
     стоит; сняты все — «Районы не выбраны»; заявки нет — ничего не падает.
  D. Текст страницы: список берётся из одной функции.

    python3 tools/test_recv_districts.py
"""
import asyncio, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN", "AMBAR_MANAGER_IDS", "AMBAR_DRIVER_IDS", "AMBAR_OPERATOR_IDS",
           "AMBAR_SENIOR_STAR_IDS", "AMBAR_DEVICE_IDS"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timedelta, timezone                    # noqa: E402
from aiohttp.test_utils import make_mocked_request                    # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, stock_routes as SR, supply_routes as SUP, owner_routes as orr   # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def зови(h, path, body=None, оператор=""):
    r = make_mocked_request("POST" if body is not None else "GET", path)
    r["owner_id"] = 1; r["owner_user"] = {"id": 1}
    if оператор:
        r["by_operator"] = оператор              # так район снимает панель оператора
    if body is not None:
        r._read_bytes = json.dumps(body).encode()
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


def сутки(day, n):
    return (datetime.strptime(day, "%Y-%m-%d") + timedelta(days=n)).strftime("%Y-%m-%d")


def задача(driver="", done=False, cancelled=False):
    сейчас = datetime.now(timezone.utc)
    return {"qty": 10, "positions": 1, "scanned": 0, "driver": driver, "driver_id": 1 if driver else 0,
            "claimed_at": None, "started_at": None, "done_at": сейчас if done else None,
            "last_at": None, "undo": 0, "note": "", "gaps": [], "flags": [],
            "cancelled_at": сейчас if cancelled else None}


УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const DATA = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const нет = [];
const взять = re => { const m = src.match(re); return m ? m[0] : ''; };
const надо = (re, что) => { const s = взять(re); if(!s) нет.push(что); return s; };
const код = [
  надо(/\nfunction escS\(s\)\{[^\n]*\}\n/, 'escS'),
  надо(/\nfunction pluralize\(n, one, few, many\)\{[\s\S]*?\n\}\n/, 'pluralize'),
  надо(/\nfunction _takenPct\(took, total, done\)\{[\s\S]*?\n\}\n/, '_takenPct'),
  надо(/\nfunction _supMain\(list\)\{[\s\S]*?\n\}\n/, '_supMain'),
  надо(/\nfunction _supCur\(list\)\{[\s\S]*?\n\}\n/, '_supCur'),
  надо(/\nfunction supStage\(\)\{[\s\S]*?\n\}\n/, 'supStage'),
  надо(/\nfunction _noscanWord\(t\)\{[\s\S]*?\n\}\n/, '_noscanWord'),
  надо(/\nfunction _ordParts\(d\)\{[\s\S]*?\n\}\n/, '_ordParts'),
  надо(/\nfunction _ordPartsWord\(d\)\{[\s\S]*?\n\}\n/, '_ordPartsWord'),
  надо(/\nfunction prCount\(\)\{[^\n]*\}\n/, 'prCount'),
  надо(/\nfunction auHistRow\(\)\{[\s\S]*?\n\}\n/, 'auHistRow'),
  взять(/\nfunction auRecvDistricts\(d, sup\)\{[\s\S]*?\n\}\n/),   // на прежней странице её нет — пункты упадут сами
  надо(/\nfunction auOrderCard\(\)\{[\s\S]*?\n\}\n/, 'auOrderCard'),
].join('\n');
if(нет.length){ console.log(JSON.stringify({error: 'на странице нет: ' + нет.join(', ')})); process.exit(0); }

const обвязка = `
let ORD = null, ACC_SUP = null, PR_D = null, PR_N = 0;
const AR_ICO = {list: '', pin: '', right: '', check: '[v]', history: '', arrow: '', file: '', upload: ''};
const fmt = n => String(Math.round(+n || 0)), fmtQty = n => String(+n || 0), ciCard = () => '';
`;
const сценарии = `
const голо = s => String(s).replace(/<[^>]*>/g, '').replace(/\\s+/g, ' ').trim();
function вид(c){
  ORD = c.order ? {d: c.order} : {};
  const list = (c.supply && c.supply.supplies) || [];
  ACC_SUP = c.supply ? {list, open: _supMain(list)} : null;
  const card = auOrderCard(), h = card.html;
  const строки = h.match(/<button type="button" class="au-district[\\s\\S]*?<\\/button>/g) || [];
  return {
    этап: supStage().k,
    коды: строки.map(s => (s.match(/<span class="au-code">([^<]*)</) || [])[1]),
    имена: строки.map(s => голо((s.match(/<strong>([\\s\\S]*?)<\\/strong>/) || [])[1] || '')),
    слова: строки.map(s => голо((s.match(/<span class="au-district-state">([\\s\\S]*?)<\\/span><\\/span>/) || [])[1] || '')),
    жмутся: строки.filter(s => /onclick="accSupply\\('who','/.test(s)).length,
    счётчик: голо((h.match(/<span class="au-counter">([\\s\\S]*?)<\\/span>\\s*<\\/div>/) || [])[1] || ''),
    пусто_видно: /<div class="au-empty" data-empty>/.test(h),
    пусто_слова: голо((h.match(/<div class="au-empty" data-empty[^>]*>([^<]*)</) || [])[1] || ''),
    n: card.n,
    заявка: голо((h.match(/data-step="request">[\\s\\S]*?<strong>([^<]*)</) || [])[1] || ''),
    состояние: голо((h.match(/data-phase>([^<]*)</) || [])[1] || ''),
  };
}
const out = {};
for(const k of Object.keys(DATA)){
  try{ out[k] = вид(DATA[k]); }catch(e){ out[k] = {error: String(e && e.stack || e).slice(0, 300)}; }
}
out['текст:список из функции'] = /const dist = auRecvDistricts\\(d, sup\\);/.test(src);
out['текст:функция одна'] = (src.match(/\\nfunction auRecvDistricts\\(/g) || []).length;
out['текст:мимо функции районов не берут'] = !/const dist = Object\\.keys\\(tasks\\)\\.length \\? \\(d\\.districts[^\\n]*\\n  const rows = dist\\.map\\(x => \\{\\n    const t = sup && tasks\\[x\\.id\\];\\n    const rc/.test(src);
return out;
`;
try{
  console.log(JSON.stringify(new Function('DATA', 'src', обвязка + код + сценарии)(DATA, src)));
}catch(e){ console.log(JSON.stringify({error: String(e && e.stack || e).slice(0, 400)})); }
"""


def страница(случаи):
    with tempfile.TemporaryDirectory() as tmp:
        js, data = os.path.join(tmp, "page.js"), os.path.join(tmp, "data.json")
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        open(data, "w", encoding="utf-8").write(json.dumps(случаи, ensure_ascii=False, default=str))
        r = subprocess.run(["node", js, PAGE, data], capture_output=True, text=True, timeout=90)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stderr or r.stdout or "узел ничего не ответил")[-400:]}


async def main():
    now = datetime.now(orr.DUBAI_TZ)
    day = orr._biz_day_start(now).date().isoformat()
    завтра = сутки(day, 1)
    oid = list(SR.OFFICE_IDS)
    КОД = lambda o: SR.OFFICE_CODES.get(o, o)
    по_коду = {КОД(o): o for o in oid}
    все_коды = [КОД(o) for o in oid]
    SR.base_drop()
    pid = next(iter(SR._catalog()))
    сейчас = datetime.now(timezone.utc)

    async def заявка(d=day):
        return (await зови(SR.handle_order, f"/api/owner/stock/order?day={d}"))[1]

    async def поставки():
        return (await зови(SUP.handle_list, "/api/owner/supply"))[1]

    async def район(код, off, оператор="", d=day):
        return await зови(SR.handle_order_district, "/api/owner/stock/order/district",
                          {"day": d, "district": по_коду[код], "off": off}, оператор=оператор)

    async def снимок(d=day):
        return {"order": await заявка(d), "supply": await поставки()}

    сняты = set()                                  # что снял сам тест — от этого считается ожидаемое
    ждём = lambda: [k for k in все_коды if k not in сняты]
    случаи, ждали = {}, {}

    print("── A. магазин не ответил ───────────────────────────────────────")
    db._db = AsyncMongoMockClient()["ambar_recv_a"]
    await db.zayavka_freeze_set(day, {pid: {o: {"have": 1, "norm": 3, "calc": 2, "suggested": 3} for o in oid}}, завтра)
    await db._db.zayavki.update_one({"_id": day}, {"$set": {"frozen_at": сейчас - timedelta(minutes=5)}})
    z = await заявка()
    eq("A0 заявка собрана, магазин не отвечал, районов пять и ни один не снят",
       (z.get("frozen"), z.get("phase"), [x["code"] for x in z["districts"]], [x["off"] for x in z["districts"]]),
       (True, "asked", все_коды, [False] * len(oid)))
    eq("A0a коды районов — как на снимке владельца", все_коды, ["B1", "B2", "B3", "B4", "B5"])
    случаи["A1 все в заявке"] = await снимок(); ждали["A1 все в заявке"] = ждём()

    for k in ("B4", "B5"):
        st, r = await район(k, True); сняты.add(k)
    eq("A2 сняли B4 и B5 настоящей ручкой", (st, r.get("ok"), sorted(КОД(o) for o in r.get("off") or [])), (200, True, ["B4", "B5"]))
    случаи["A2 сняты B4 и B5 — как на снимке"] = await снимок(); ждали["A2 сняты B4 и B5 — как на снимке"] = ждём()

    st, r = await район("B4", False); сняты.discard("B4")
    eq("A3 вернули B4", (st, sorted(КОД(o) for o in r.get("off") or [])), (200, ["B5"]))
    случаи["A3 вернули B4"] = await снимок(); ждали["A3 вернули B4"] = ждём()

    st, r = await район("B2", True, оператор="Жанна"); сняты.add("B2")
    z = await заявка()
    eq("A4 B2 снял оператор — у района записано, что из операторской",
       (st, [(x["code"], bool((x.get("off_by") or {}).get("op"))) for x in z["districts"] if x["off"]]),
       (200, [("B2", True), ("B5", False)]))
    случаи["A4 район снял оператор"] = await снимок(); ждали["A4 район снял оператор"] = ждём()

    for k in ("B3", "B4"):
        await район(k, True); сняты.add(k)
    случаи["A5 остался один район"] = await снимок(); ждали["A5 остался один район"] = ждём()
    st, r = await район("B1", True); сняты.add("B1")
    eq("A5a последний район снят настоящей ручкой — сняты все (до 16 дек 2026 был отказ 409 last_district)",
       (st, r.get("ok"), sorted(КОД(o) for o in r.get("off") or [])), (200, True, все_коды))
    случаи["A5a сняты все"] = await снимок(); ждали["A5a сняты все"] = ждём()

    for k in list(сняты):
        await район(k, False); сняты.discard(k)
    случаи["A6 вернули все"] = await снимок(); ждали["A6 вернули все"] = ждём()

    # Предварительный расчёт: заявка этих суток ещё не собрана.
    db._db = AsyncMongoMockClient()["ambar_recv_live"]
    for k in ("B1", "B3"):
        await район(k, True)
    z = await заявка()
    eq("A7 расчёт предварительный, сняты B1 и B3", (z.get("frozen"), [x["code"] for x in z["districts"] if x["off"]]), (False, ["B1", "B3"]))
    случаи["A7 предварительный расчёт"] = await снимок(); ждали["A7 предварительный расчёт"] = ["B2", "B4", "B5"]

    print("── B. магазин ответил ──────────────────────────────────────────")
    db._db = AsyncMongoMockClient()["ambar_recv_b"]
    await db.zayavka_freeze_set(day, {pid: {o: {"have": 1, "norm": 3, "calc": 2, "suggested": 3} for o in oid}}, завтра)
    await db._db.zayavki.update_one({"_id": day}, {"$set": {"frozen_at": сейчас - timedelta(minutes=30)}})
    for k in ("B4", "B5"):
        await район(k, True)
    await db._db.supplies.insert_one(
        {"_id": "S-new", "at": сейчас - timedelta(minutes=10), "status": "open", "day": завтра, "kind": "main",
         "items": [], "total_qty": 30, "asked_qty": 30,
         "tasks": {по_коду["B1"]: задача("Водитель А", done=True), по_коду["B2"]: задача("Водитель Б"),
                   по_коду["B3"]: задача()}})
    s = await снимок()
    eq("B0 поставка открыта и привязана к заявке", ((s["order"].get("supply") or {}).get("supply_id"), s["order"].get("phase"),
       [x.get("supply_id") for x in s["supply"]["supplies"] if x.get("status") == "open"]), ("S-new", "taking", ["S-new"]))
    случаи["B1 ответ на три района"] = s
    # После ответа районы снимали и возвращали: список — по поставке, а не по флажкам заявки.
    await db.zayavka_off_set(day, по_коду["B4"], False); await db.zayavka_off_set(day, по_коду["B1"], True)
    случаи["B2 флажки поменялись после ответа"] = await снимок()
    await db._db.supplies.update_one({"_id": "S-new"}, {"$set": {"tasks." + по_коду["B3"]: задача(cancelled=True)}})
    случаи["B3 район поставки отменён"] = await снимок()

    print("── C. собранные руками ответы ──────────────────────────────────")
    основа = случаи["A2 сняты B4 и B5 — как на снимке"]["order"]
    идёт = json.loads(json.dumps(основа, default=str))
    for x in идёт["districts"]:
        if x["code"] == "B1":
            x["wait"] = True
    идёт["parts"] = {"ready": [по_коду[k] for k in ("B2", "B3")], "wait": [по_коду["B1"]]}
    идёт["phase"] = "draft"
    случаи["C1 смена B1 ещё идёт"] = {"order": идёт, "supply": {"supplies": []}}
    ничего = json.loads(json.dumps(основа, default=str))
    for x in ничего["districts"]:
        x["off"] = True
    случаи["C2 сняты все"] = {"order": ничего, "supply": {"supplies": []}}
    случаи["C3 заявки нет"] = {"order": None, "supply": None}
    без_флажка = json.loads(json.dumps(основа, default=str))
    for x in без_флажка["districts"]:
        x.pop("off", None)
    случаи["C4 прежний сервер без флажка"] = {"order": без_флажка, "supply": {"supplies": []}}

    out = страница(случаи)
    eq("страница исполняется", out.get("error"), None)
    имя = {x["code"]: x["name"] for x in основа["districts"]}

    print("── страница: магазин не ответил ────────────────────────────────")
    for k in [k for k in случаи if k.startswith("A")]:
        v = out.get(k) or {}
        eq(f"{k}: районы «Приёма товара»", v.get("коды"), ждали[k])
        eq(f"{k}: названия — те же районы, слов о приёмке нет",
           (v.get("имена"), v.get("слова")), ([имя[c] for c in ждали[k]], [""] * len(ждали[k])))
        eq(f"{k}: «ждём магазин», строки не нажимаются, число строк — что на экране, «Районы не выбраны» — только без строк",
           (v.get("этап"), v.get("счётчик"), v.get("жмутся"), v.get("n"), v.get("пусто_видно")),
           ("none", "ждём магазин", 0, len(ждали[k]), not ждали[k]))
    eq("A2 как на снимке владельца: из пяти осталось три", (out.get("A2 сняты B4 и B5 — как на снимке") or {}).get("коды"), ["B1", "B2", "B3"])
    eq("A3 «добавят обратно — возвращай»: B4 снова в списке", "B4" in ((out.get("A3 вернули B4") or {}).get("коды") or []), True)
    eq("A5 один район — и число строк один (хаб в разреженном виде)", (out.get("A5 остался один район") or {}).get("n"), 1)
    v = out.get("A5a сняты все") or {}
    eq("A5a сняты все настоящей ручкой — строк нет, видно «Районы не выбраны»",
       (v.get("коды"), v.get("n"), v.get("пусто_видно"), v.get("пусто_слова")), ([], 0, True, "Районы не выбраны"))
    eq("A1/A6 число в шаге «Заявка» от списка районов не зависит — его считает сервер",
       ((out.get("A1 все в заявке") or {}).get("заявка"), (out.get("A2 сняты B4 и B5 — как на снимке") or {}).get("заявка")),
       (str(случаи["A1 все в заявке"]["order"]["total_qty"]), str(случаи["A2 сняты B4 и B5 — как на снимке"]["order"]["total_qty"])))

    print("── страница: магазин ответил ───────────────────────────────────")
    v = out.get("B1 ответ на три района") or {}
    eq("B1 районы — по поставке: B1 принят, B2 в работе, B3 свободен",
       (v.get("коды"), v.get("слова")), (["B1", "B2", "B3"], ["[v]принято · Водитель А", "в работе · Водитель Б", ""]))
    eq("B1a счётчик приёмки и нажатия — как были", (v.get("этап"), v.get("счётчик"), v.get("жмутся"), v.get("n")),
       ("live", "завершено1 / 3", 3, 3))
    v = out.get("B2 флажки поменялись после ответа") or {}
    eq("B2 после ответа список не зависит от флажков заявки: снятый B1 стоит, возвращённого B4 нет",
       v.get("коды"), ["B1", "B2", "B3"])
    v = out.get("B3 район поставки отменён") or {}
    eq("B3 отменённый район поставки на месте со словом «отменён»", (v.get("коды"), v.get("слова")[-1:] if v.get("слова") else None),
       (["B1", "B2", "B3"], ["отменён"]))

    print("── страница: собранные руками ответы ───────────────────────────")
    v = out.get("C1 смена B1 ещё идёт") or {}
    eq("C1 район, чья смена идёт, в списке стоит; снятых нет; состояние «собирается»",
       (v.get("коды"), v.get("состояние")), (["B1", "B2", "B3"], "собирается · 2 из 3"))
    v = out.get("C2 сняты все") or {}
    eq("C2 сняты все — строк нет, видно «Районы не выбраны»",
       (v.get("коды"), v.get("n"), v.get("пусто_видно"), v.get("пусто_слова")), ([], 0, True, "Районы не выбраны"))
    v = out.get("C3 заявки нет") or {}
    eq("C3 заявки нет — карточка рисуется, строк нет", (v.get("error"), v.get("коды"), v.get("n")), (None, [], 0))
    v = out.get("C4 прежний сервер без флажка") or {}
    eq("C4 сервер флажка не прислал — районы стоят все, как раньше", v.get("коды"), все_коды)

    print("── D. текст страницы ───────────────────────────────────────────")
    eq("D1 карточка берёт список из auRecvDistricts", out.get("текст:список из функции"), True)
    eq("D2 функция списка одна", out.get("текст:функция одна"), 1)
    eq("D3 мимо функции карточка районы не берёт", out.get("текст:мимо функции районов не берут"), True)

    print("ИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
