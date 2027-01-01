"""Шапка чек-листа STAR считает то, что стоит на экране (владелец, 11 дек 2026, по снимку
«8/9 выполнено» над четырьмя строками: «ну согласись с какого хуя тут 8/9 / писать надо
ровно то что вижу на экране, а вижу я 4 задачи 3 из которых сделаны. то есть 3/4 но точно
никак не 8/9»).

Что было. В списке стоят четыре постоянные строки («Смена открыта / закрыта», «Расходы
водителей», «Заявка в магазин», «Сбор выручки» — владелец, 5 окт 2026: «эти пункты должны
оставаться на виду, выполнены они или нет») и всё несделанное; сделанное из остальных строк
из списка уходит. А шапка считала все строки ответа сервера: утром 11 декабря их было
девять, сделано восемь, пять сделанных в списке не стояли — над четырьмя строками было
«8/9». Теперь шапка считает по тому же отбору, что и список: сколько строк на экране и
сколько из них с галочкой. «Не выполнено» от этого не меняется — несделанное стоит всегда.

Настоящие функции чек-листа из owner/index.html исполняются в node: страница рисует шапку и
список, тест читает нарисованное.

  А. Снимок владельца: девять строк, восемь сделаны → «3/4», «1 задача не выполнена», полоса
     на три четверти, в списке четыре строки, три с галочкой. Счёт сервера страница не берёт.
  Б. Утро со стенда (заявка «впереди» — зелёная с крестиком, не сделана), всё сделано —
     «4/4 · смена закрыта», сделано только убранное из списка — «0/4».
  В. Ответы настоящей ручки чек-листа на базе в памяти (пустая база; заявка с «Сегодня не
     заказываем»; открытая приёмка): число слева — сколько нарисовано строк с галочкой,
     справа — сколько строк нарисовано, «не выполнено» — сколько нарисовано без галочки.

    python3 tools/test_chk_head_seen.py
"""
import asyncio, json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timedelta, timezone                    # noqa: E402
from aiohttp.test_utils import make_mocked_request                    # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, stock_routes as SR, owner_routes as orr                    # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
ВСЕГДА = {"shift", "expenses", "order_sent", "cash"}
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const CASES = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const нет = [];
const взять = re => { const m = src.match(re); return m ? m[0] : ''; };
const надо = (re, что) => { const s = взять(re); if(!s) нет.push(что); return s; };
const код = [
  надо(/\nfunction escS\(s\)\{[^\n]*\n/, 'escS'),
  надо(/\nfunction pluralize\(n, one, few, many\)\{[\s\S]*?\n\}\n/, 'pluralize'),
  надо(/\nconst ICO_CHEV\s+= [^\n]*\n/, 'ICO_CHEV'),
  надо(/\nconst CK_ST = \{[\s\S]*?\n\};\n/, 'CK_ST'),
  надо(/\nfunction cklHeadHtml\(d\)\{[\s\S]*?\n\}\n/, 'cklHeadHtml'),
  надо(/\nfunction cklSeen\(d\)\{[\s\S]*?\n\}\n/, 'cklSeen'),
  надо(/\nfunction cklList\(d\)\{[^\n]*\n/, 'cklList'),
  надо(/\nfunction chkRender\(\)\{[\s\S]*?\n\}\n/, 'chkRender'),
  надо(/\nconst CK_ALWAYS = new Set\([^\n]*\n/, 'CK_ALWAYS'),
  надо(/\nfunction chkRow\(r, i\)\{[\s\S]*?\n\}\n/, 'chkRow'),
  взять(/\nfunction chkOrderDay\(\)\{[^\n]*\}\n/),
  надо(/\nfunction chkRowAct\(r\)\{[\s\S]*?\n\}\n/, 'chkRowAct'),
  надо(/\nfunction cklKey\(r\)\{[^\n]*\n/, 'cklKey'),
].join('\n');
if(нет.length){ console.log(JSON.stringify({error: 'на странице нет: ' + нет.join(', ')})); process.exit(0); }

const mid = {innerHTML: ''};
const ENV = {document: {querySelector: () => null, getElementById: id => id === 'accMid' ? mid : {innerHTML: '', textContent: ''}}, _setText: () => {}};
let page;
try{
  page = new Function('ENV', 'let CKL = null; const document = ENV.document, _setText = ENV._setText, TTR = null, cklTtrPlace = () => {};\n' + код +
    '\nreturn {draw: d => { CKL = d; chkRender(); }};')(ENV);
}catch(e){ console.log(JSON.stringify({error: String(e && e.stack || e).slice(0, 400)})); process.exit(0); }

const чисто = s => s.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
const out = {};
for(const k of Object.keys(CASES)){
  try{
    page.draw(CASES[k]);
    const h = mid.innerHTML;
    const v = h.match(/<span class="ck-h-v">(\d+)<u><s class="sl">\/<\/s>(\d+)<\/u><\/span>/);
    const w = h.match(/<span class="ck-h-w">([^<]*)<\/span>/);
    const s = h.match(/<div class="ck-h-s">([\s\S]*?)<\/div>/);
    const b = h.match(/<div class="ck-track"><i style="width:(\d+)%">/);
    const rows = h.split('<button class="ck-r ').slice(1);
    out[k] = {
      head: v ? v[1] + '/' + v[2] : null, word: w ? w[1] : null, left: s ? чисто(s[1]) : null,
      bar: b ? +b[1] : null, all: h.includes('class="ck-head all"'),
      drawn: rows.length, ticks: rows.filter(r => r.includes('M20 6 9 17l-5-5')).length,
      titles: rows.map(r => { const m = r.match(/<span class="ck-t">([^<]*)<\/span>/); return m ? m[1] : ''; }),
    };
  }catch(e){ out[k] = {error: String(e && e.stack || e).slice(0, 300)}; }
}
console.log(JSON.stringify(out));
"""


def страница(случаи):
    with tempfile.TemporaryDirectory() as tmp:
        js, data = os.path.join(tmp, "page.js"), os.path.join(tmp, "data.json")
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        open(data, "w", encoding="utf-8").write(json.dumps(случаи, ensure_ascii=False))
        r = subprocess.run(["node", js, PAGE, data], capture_output=True, text=True, timeout=90)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stderr or r.stdout or "узел ничего не ответил")[-400:]}


def строка(id, t, s, state, **ещё):
    r = {"id": id, "t": t, "s": s, "state": state, "go": "x"}
    r.update(ещё)
    return r


def ответ(rows, counts=None, **ещё):
    d = {"day": "2026-12-10", "time": "08:39", "rows": rows,
         "counts": counts or {k: sum(1 for r in rows if r["state"] == k) for k in ("late", "now", "soon", "done")},
         "order_sent": False, "order_skip": False, "order_answered": False}
    d.update(ещё)
    return d


# Утро 11 декабря, 08:39, по снимку владельца: строк девять, сделано восемь, на экране четыре — три с
# галочкой и «Сбор выручки». Какие пять сделанных строк были убраны из списка, по снимку не видно;
# здесь стоят обычные утренние.
СНИМОК = [
    строка("shift", "Смена открыта / закрыта", "все 5 районов закрылись", "done"),
    строка("expenses", "Расходы водителей", "все разобраны", "done"),
    строка("writeoffs", "Брак / бой / утеря", "заявок нет", "done"),
    строка("order_ops", "Заявку отредактировали", "операторы · на 11 декабря · в 06:51", "done"),
    строка("order_sent", "Заявка в магазин", "магазин ответил · заявки у всех районов", "done"),
    строка("supply_in", "Принятие поставки", "приём закрыт", "done", sid="s-1"),
    строка("audit", "Ревизия", "проведена", "done"),
    строка("unscanned", "QR код не внесён", "все бутылки в реестре", "done"),
    строка("cash", "Сбор выручки", "собрал 0 из 5 районов · выручка 18 495 AED", "late"),
]
ЧЕТЫРЕ = ["Смена открыта / закрыта", "Расходы водителей", "Заявка в магазин", "Сбор выручки"]
# Утро со стенда: новая заявка собрана и «впереди» — зелёная с крестиком, не сделана.
СТЕНД = [
    строка("shift", "Смена открыта / закрыта", "закрыто 0 из 5", "late"),
    строка("expenses", "Расходы водителей", "все разобраны", "done"),
    строка("writeoffs", "Брак / бой / утеря", "заявок нет", "done"),
    строка("order_ops", "Заявку отредактировали", "операторы · на 11 декабря · в 08:59", "done"),
    строка("order_sent", "Заявка в магазин", "не отправлена", "soon"),
    строка("audit", "Ревизия", "проведена", "done"),
    строка("unscanned", "QR код не внесён", "пересчёта нет · B1 B2 B3 B4 B5", "late"),
    строка("cash", "Сбор выручки", "наличных за смену не было", "done"),
    строка("prices", "Не внесены цены в прайс", "3 позиции без закупочной цены", "late"),
]


def сделай(rows, **состояния):
    return [dict(r, state=состояния.get(r["id"], r["state"])) for r in rows]


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def лист():
    r = make_mocked_request("GET", "/api/owner/checklist")
    r["owner_id"] = 1; r["owner_user"] = {"id": 1}
    return json.loads((await голый(orr.handle_checklist)(r)).text)


async def с_ручки():
    """Три ответа настоящей ручки чек-листа на базе в памяти."""
    now = datetime.now(orr.DUBAI_TZ)
    day = orr._biz_day_start(now).date().isoformat()
    вчера = (datetime.strptime(day, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
    oid = list(orr.OFFICE_IDS)
    SR.base_drop()
    pid = next(iter(SR._catalog()))
    out = {}
    db._db = AsyncMongoMockClient()["ambar_chk_head_a"]
    out["ручка: пустая база"] = await лист()
    # Заявка прошлой смены, «Сегодня не заказываем»: строка заявки сделана и стоит, приёмка сделана и убрана.
    db._db = AsyncMongoMockClient()["ambar_chk_head_b"]
    await db.zayavka_freeze_set(вчера, {pid: {oid[0]: {"have": 1, "norm": 3, "calc": 2, "suggested": 3}}}, day)
    await db.checklist_set(day, "order_skip", True, "1")
    out["ручка: сегодня не заказываем"] = await лист()
    # Магазин ответил, приёмка идёт: строка приёмки не сделана и стоит.
    db._db = AsyncMongoMockClient()["ambar_chk_head_c"]
    await db.zayavka_freeze_set(вчера, {pid: {oid[0]: {"have": 1, "norm": 3, "calc": 2, "suggested": 3}}}, day)
    await db.checklist_set(day, "order_sent", True, "1")
    await db._db.supplies.insert_one(
        {"_id": "S-1", "at": datetime.now(timezone.utc) - timedelta(hours=1), "status": "open", "day": day,
         "kind": "main", "items": [],
         "tasks": {oid[0]: {"qty": 10, "positions": 1, "scanned": 0, "driver": "Водитель А", "driver_id": 1,
                            "claimed_at": None, "started_at": None, "done_at": None, "last_at": None, "undo": 0,
                            "note": "", "gaps": [], "flags": [], "cancelled_at": None}}})
    out["ручка: приёмка идёт"] = await лист()
    return out


def main():
    ручка = asyncio.run(с_ручки())
    случаи = {
        "снимок": ответ(СНИМОК, order_sent=True, order_answered=True),
        "чужой счёт": ответ(СНИМОК, counts={"late": 5, "now": 0, "soon": 0, "done": 0}, order_sent=True, order_answered=True),
        "стенд": ответ(СТЕНД),
        "всё сделано": ответ(сделай(СНИМОК, cash="done"), order_sent=True, order_answered=True),
        "сделано только убранное": ответ(сделай(СНИМОК, shift="late", expenses="now", order_sent="late", cash="late")),
        **ручка,
    }
    out = страница(случаи)
    eq("страница исполняется", out.get("error"), None)
    g = lambda k: out.get(k) or {}

    print("── А. снимок владельца: девять строк, восемь сделаны ───────────")
    r = g("снимок")
    eq("А1 в шапке «3/4», а не «8/9»", (r.get("head"), r.get("word")), ("3/4", "выполнено"))
    eq("А2 в списке те же четыре строки, три с галочкой", (r.get("titles"), r.get("ticks")), (ЧЕТЫРЕ, 3))
    eq("А3 «1 задача не выполнена», полоса на три четверти", (r.get("left"), r.get("bar"), r.get("all")),
       ("1 задача не выполнена", 75, False))
    r = g("чужой счёт")
    eq("А4 счёт сервера шапка не берёт — считает нарисованное", (r.get("head"), r.get("left")),
       ("3/4", "1 задача не выполнена"))

    print("── Б. другие утра ──────────────────────────────────────────────")
    r = g("стенд")
    eq("Б1 шесть строк, две с галочкой — «2/6»; заявка «впереди» не сделана",
       (r.get("head"), r.get("drawn"), r.get("ticks"), r.get("left"), r.get("bar")),
       ("2/6", 6, 2, "4 задачи не выполнены", 33))
    r = g("всё сделано")
    eq("Б2 всё сделано — «4/4 · смена закрыта»", (r.get("head"), r.get("word"), r.get("left"), r.get("bar"), r.get("all")),
       ("4/4", "смена закрыта", "все задачи выполнены", 100, True))
    r = g("сделано только убранное")
    eq("Б3 сделано только то, чего в списке нет, — «0/4»", (r.get("head"), r.get("ticks"), r.get("left"), r.get("bar")),
       ("0/4", 0, "4 задачи не выполнены", 0))

    print("── В. ответы настоящей ручки ───────────────────────────────────")
    убрано = 0
    for k, d in ручка.items():
        r = g(k)
        видно = [x for x in d["rows"] if x["id"] in ВСЕГДА or x["state"] != "done"]
        галочек = sum(1 for x in видно if x["state"] == "done")
        убрано += len(d["rows"]) - len(видно)
        eq(f"В {k}: слева нарисованные галочки, справа нарисованные строки",
           (r.get("head"), r.get("drawn"), r.get("ticks")), (f"{галочек}/{len(видно)}", len(видно), галочек))
        не = len(видно) - галочек
        eq(f"В {k}: «не выполнено» — нарисованные без галочки",
           (r.get("left") or "").split(" ")[0], str(не) if не else "все")
    eq("В сделанное и убранное из списка в этих ответах есть", убрано > 0, True)

    print("ИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(main())
