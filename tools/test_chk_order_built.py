"""STAR → CHECK → «Чек-лист смены»: собранная и не отправленная заявка магазину — красная строка
сразу, а не с полудня дня закупки (владелец, 14 дек 2026, по снимку чек-листа в 07:45: все строки
красные, а «Заявка в магазин · не отправлена» с кнопками «Отправил в магазин» и «Сегодня не
заказываем» — зелёная с крестиком: «почему заявка еще не отправлена а цвет зеленый у алерта»).

Что было. У строки «Заявка в магазин» срок по часам дня закупки: «пора» с 12:00, «поздно» в 15:00.
Заявку собирают под утро, и до полудня строка считалась «ещё не время» — зелёная с крестиком
(правило двух цветов от 5 ноя 2026: зелёный — сделано или ещё не время), хотя заявка уже собрана
и ждёт только отправки.

Теперь. Заявка собрана и не отправлена — строка красная («пора») с минуты сборки. Отправили —
ждём магазин: до полудня зелёная с крестиком, с 12:00 красная, как было. «Поздно» по-прежнему в
15:00 дня закупки. «Сегодня не заказываем» и ответ магазина — как были. Заявки нет вовсе —
строка по часам, как была.

  A. Правило по часам — настоящая owner_routes._order_rows на сетке времени: собрана / не собрана,
     отправлена / нет, «не заказываем», магазин ответил всем / не всем; второй, отдельный счёт
     ожидаемого цвета — в тесте. Срок строки и остальные строки (приёмка, свободная заявка) не
     меняются.
  B. Ручки на базе в памяти (чек-лист и отметки): утро, новая заявка собрана — красная; «Отправил
     в магазин» — зелёная с крестиком; «Снять отметку» — снова красная; «Сегодня не заказываем» и
     «Вернуть заявку»; магазин ответил; заявок нет вовсе; строка «Заявку не редактировали»; что
     ручка говорит правилу о заявке — собрана или нет.
  C. Страница — настоящие chkRow, chkRowAct, cklSeen и cklHeadHtml в node на ответах сервера:
     класс строки, значок, кнопки, счёт шапки; какой класс каким цветом — из стилей страницы.

    python3 tools/test_chk_order_built.py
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
import db, stock_routes as SR, owner_routes as orr                    # noqa: E402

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


async def зови(h, path, body=None):
    r = make_mocked_request("POST" if body is not None else "GET", path)
    r["owner_id"] = 1; r["owner_user"] = {"id": 1}
    if body is not None:
        r._read_bytes = json.dumps(body).encode()
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


async def лист():
    return (await зови(orr.handle_checklist, "/api/owner/checklist"))[1]


async def отметь(d, item, done):
    return (await зови(orr.handle_checklist_mark, "/api/owner/checklist/mark",
                       {"day": d.get("order_mark_day") or d["day"], "item": item, "done": done}))[0]


def сутки(day, n):
    return (datetime.strptime(day, "%Y-%m-%d") + timedelta(days=n)).strftime("%Y-%m-%d")


def одна(d, iid):
    return next((r for r in d["rows"] if r["id"] == iid), None) or {}


def задача(driver="", done=False):
    return {"qty": 10, "positions": 1, "scanned": 0, "driver": driver, "driver_id": 1 if driver else 0,
            "claimed_at": None, "started_at": None, "done_at": datetime.now(timezone.utc) if done else None,
            "last_at": None, "undo": 0, "note": "", "gaps": [], "flags": [], "cancelled_at": None}


async def собери(day, когда, pid):
    await db.zayavka_freeze_set(day, {pid: {orr.OFFICE_IDS[0]: {"have": 1, "norm": 3, "calc": 2, "suggested": 3}}},
                                сутки(day, 1))
    await db._db.zayavki.update_one({"_id": day}, {"$set": {"frozen_at": когда}})


def строки(sup, marks, now, day, buy, built):
    """Настоящее правило. У прежнего сервера признака «собрана» нет — зовём как он умеет:
    тест тогда падает пунктами, а не целиком."""
    try:
        return orr._order_rows(sup, marks, now, day, orr.CHK_PLAN, buy_day=buy, built=built)
    except TypeError:
        return orr._order_rows(sup, marks, now, day, orr.CHK_PLAN, buy_day=buy)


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
  надо(/\nconst ICO_CHEV *= *'[^\n]*';\n/, 'ICO_CHEV'),
  надо(/\nconst CK_ST = \{[\s\S]*?\n\};\n/, 'CK_ST'),
  надо(/\nfunction cklHeadHtml\(d\)\{[\s\S]*?\n\}\n/, 'cklHeadHtml'),
  надо(/\nfunction cklSeen\(d\)\{[\s\S]*?\n\}\n/, 'cklSeen'),
  надо(/\nconst CK_ALWAYS = new Set\([^\n]*\);\n/, 'CK_ALWAYS'),
  надо(/\nfunction chkRow\(r, i\)\{[\s\S]*?\n\}\n/, 'chkRow'),
  надо(/\nfunction chkRowAct\(r\)\{[\s\S]*?\n\}\n/, 'chkRowAct'),
  надо(/\nfunction cklKey\(r\)\{[^\n]*\}\n/, 'cklKey'),
].join('\n');
if(нет.length){ console.log(JSON.stringify({error: 'на странице нет: ' + нет.join(', ')})); process.exit(0); }
const обвязка = `let CKL = null;`;
const сценарии = `
const голо = s => String(s).replace(/<[^>]*>/g, '').replace(/\\s+/g, ' ').trim();
const out = {};
for(const k of Object.keys(DATA)){
  const d = DATA[k]; CKL = d;
  const r = (d.rows || []).find(x => x.id === 'order_sent');
  const h = r ? chkRow(r, d.rows.indexOf(r)) : '';
  const кл = ((h.match(/<button class="([^"]*)"/) || [])[1] || '').split(/\\s+/).filter(Boolean);
  out[k] = {
    классы: кл.filter(c => ['late', 'now', 'soon', 'done'].includes(c)),
    значок: /M20 6 9 17l-5-5/.test(h) ? 'галочка' : /M6 6l12 12M18 6L6 18/.test(h) ? 'крестик' : '?',
    подпись: голо((h.match(/<span class="ck-s">([\\s\\S]*?)<\\/span>/) || [])[1] || ''),
    кнопки: (h.match(/<span class="ck-act[^>]*>[^<]*<\\/span>/g) || []).map(голо),
    на_экране: cklSeen(d).some(x => x.id === 'order_sent'),
    шапка: голо(cklHeadHtml(d)),
  };
}
const стиль = sel => { const m = src.match(new RegExp(sel.replace(/[.*+?^$()|[\\]\\\\]/g, '\\\\$&') + '\\\\{color:var\\\\((--[a-z]+)\\\\)')); return m ? m[1] : null; };
out['цвет:пора и опаздывает'] = стиль('.ck-r.late .ck-dot,.ck-r.now .ck-dot');
out['цвет:сделано и впереди'] = стиль('.ck-r.done .ck-dot,.ck-r.soon .ck-dot');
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
    TZ = orr.DUBAI_TZ
    print("── A. правило по часам ─────────────────────────────────────────")
    СМЕНА, ЗАКУП = "2026-12-13", "2026-12-14"          # как у владельца: смена 13-го, закупка 14-го
    def в(day, hm):
        h, m = hm.split(":")
        return datetime.strptime(day, "%Y-%m-%d").replace(hour=int(h), minute=int(m), tzinfo=TZ)
    ПОРА, ПОЗДНО = в(ЗАКУП, "12:00"), в(ЗАКУП, "15:00")
    НЕТ = {"exists": False, "open_list": [], "wait_list": []}
    ВСЕМ = {"exists": True, "total": 3, "planned": 3, "open_list": [], "wait_list": []}
    НЕ_ВСЕМ = {"exists": True, "total": 2, "planned": 3, "open_list": [], "wait_list": []}
    М = lambda sent=False, skip=False: {"order_sent": {"done": sent}, "order_skip": {"done": skip}}

    def цвет(built, sent, skip, sup, t):
        """Второй, отдельный счёт: каким должен быть цвет строки."""
        if skip: return "done"
        if sup["exists"] and sup["total"] >= sup["planned"]: return "done"
        if t >= ПОЗДНО: return "late"
        if t >= ПОРА: return "now"
        if built and not sent and not sup["exists"]: return "now"
        return "soon"

    def строка(built, sent=False, skip=False, sup=НЕТ, t=None, day=СМЕНА):
        return next(r for r in строки(sup, М(sent, skip), t, day, ЗАКУП, built) if r["id"] == "order_sent")

    снимок = строка(True, t=в(ЗАКУП, "07:45"))
    eq("A1 как на снимке владельца: 14 декабря 07:45, заявка на 14-е собрана и не отправлена — красная «пора»",
       (снимок["s"], снимок["state"]), ("не отправлена", "now"))
    eq("A1a срок строки прежний — 15:00 дня закупки, опоздания нет",
       (снимок["due"], снимок["due_at"][:16], снимок["late_min"]), ("15:00", f"{ЗАКУП}T15:00", 0))
    до = [(СМЕНА, "23:00"), (ЗАКУП, "00:30"), (ЗАКУП, "05:50"), (ЗАКУП, "06:11"), (ЗАКУП, "07:45"),
          (ЗАКУП, "09:59"), (ЗАКУП, "10:00"), (ЗАКУП, "11:59")]
    после = [(ЗАКУП, "12:00"), (ЗАКУП, "14:59"), (ЗАКУП, "15:00"), (ЗАКУП, "23:30")]
    eq("A2 собрана и не отправлена — красная в любую минуту до полудня",
       [строка(True, t=в(*x))["state"] for x in до], ["now"] * len(до))
    eq("A3 с полудня — как было: «пора» до 15:00, потом «опаздывает»",
       [строка(True, t=в(*x))["state"] for x in после], ["now", "now", "late", "late"])
    eq("A4 отправлена, магазин молчит — до полудня зелёная с крестиком, дальше по часам",
       [строка(True, sent=True, t=в(*x))["state"] for x in до + после],
       ["soon"] * len(до) + ["now", "now", "late", "late"])
    eq("A4a и подпись у неё «отправлена · ждём ответ магазина»", строка(True, sent=True, t=в(ЗАКУП, "07:45"))["s"],
       "отправлена · ждём ответ магазина")
    eq("A5 заявки нет вовсе — строка по часам, как была: до полудня зелёная с крестиком",
       [строка(False, t=в(*x))["state"] for x in до + после],
       ["soon"] * len(до) + ["now", "now", "late", "late"])
    eq("A6 «Сегодня не заказываем» — зелёная с галочкой в любой час",
       ({строка(True, skip=True, t=в(*x))["state"] for x in до + после}, строка(True, skip=True, t=в(ЗАКУП, "07:45"))["s"]),
       ({"done"}, "сегодня заявки нет"))
    eq("A7 магазин ответил всем — сделано; не всем — по часам, отметка «отправлена» цвет не меняет",
       ({строка(True, sup=ВСЕМ, t=в(*x))["state"] for x in до + после},
        [строка(True, sent=s, sup=НЕ_ВСЕМ, t=в(ЗАКУП, "07:45"))["state"] for s in (False, True)],
        строка(True, sup=НЕ_ВСЕМ, t=в(ЗАКУП, "12:30"))["state"]),
       ({"done"}, ["soon", "soon"], "now"))
    сетка, расход = 0, []
    for built in (True, False):
        for sent in (True, False):
            for skip in (True, False):
                for sup in (НЕТ, ВСЕМ, НЕ_ВСЕМ):
                    for x in до + после:
                        сетка += 1
                        t = в(*x)
                        if строка(built, sent, skip, sup, t)["state"] != цвет(built, sent, skip, sup, t):
                            расход.append((built, sent, skip, sup["exists"] and sup["total"], x[1]))
    eq(f"A8 вся сетка ({сетка} сочетаний) сходится со вторым счётом", расход[:6], [])
    # Закупка в сутках самого чек-листа (после десяти утра строка говорит о той же заявке).
    eq("A9 сутки чек-листа — день закупки: то же правило",
       [строка(True, t=в(ЗАКУП, h), day=ЗАКУП)["state"] for h in ("10:05", "11:59", "12:00", "15:00")],
       ["now", "now", "now", "late"])
    # Остальные строки заявки правило не трогает.
    свободные = {**НЕТ, "wait_list": [{"supply_id": "F1", "day": ЗАКУП, "sent_at": None, "qty": 5},
                                      {"supply_id": "F2", "day": ЗАКУП, "sent_at": в(ЗАКУП, "07:00"), "qty": 5}]}
    r = строки(свободные, М(), в(ЗАКУП, "07:45"), СМЕНА, ЗАКУП, True)
    eq("A10 свободная заявка: не высланная красная, высланная зелёная — как были",
       [(x["id"], x["state"], x.get("sid")) for x in r if x["id"] == "free_order"],
       [("free_order", "now", "F1"), ("free_order", "soon", "F2")])
    открытая = {**ВСЕМ, "open_list": [{"supply_id": "S1", "day": ЗАКУП, "kind": "main", "base": "", "free_order": False,
                                       "left": [orr.OFFICE_IDS[0]], "free": 1}]}
    r = строки(открытая, М(sent=True), в(ЗАКУП, "07:45"), СМЕНА, ЗАКУП, True)
    eq("A11 «Принятие поставки» до полудня зелёная с крестиком — как была",
       [(x["id"], x["state"]) for x in r], [("order_sent", "done"), ("supply_in", "soon")])

    print("── B. ручки на базе в памяти ───────────────────────────────────")
    now = datetime.now(TZ)
    day = orr._biz_day_start(now).date().isoformat()
    вчера, завтра = сутки(day, -1), сутки(day, 1)
    oid = list(orr.OFFICE_IDS)
    утром = (orr._biz_day_start(now) - timedelta(hours=4)).astimezone(timezone.utc)
    сейчас = datetime.now(timezone.utc)
    SR.base_drop()
    pid = next(iter(SR._catalog()))
    db._db = AsyncMongoMockClient()["ambar_chk_built"]
    await собери(вчера, утром, pid)
    await db.checklist_set(day, "order_sent", True, "1")
    await db._db.supplies.insert_one(
        {"_id": "S-old", "at": утром + timedelta(minutes=1), "status": "done", "day": day, "kind": "main",
         "items": [], "tasks": {oid[0]: задача("Водитель А", done=True)}})
    d = await лист(); r = одна(d, "order_sent")
    eq("B1 новую ещё не собрали — строка про вчерашнюю: магазин ответил, сделано", (r.get("s"), r.get("state")),
       ("магазин ответил · заявки у всех районов", "done"))
    случаи = {"до сборки": d}

    await собери(day, сейчас - timedelta(minutes=2), pid)
    d = await лист(); r = одна(d, "order_sent")
    eq("B2 собрали новую — «не отправлена» и красная «пора», срок — 15:00 дня закупки",
       (r.get("s"), r.get("state"), (r.get("due_at") or "")[:16], r.get("late_min")),
       ("не отправлена", "now", f"{завтра}T15:00", 0))
    eq("B2a в счёте чек-листа она среди «пора», а счёт сходится со строками",
       (d["counts"]["now"] == sum(1 for x in d["rows"] if x["state"] == "now"),
        sum(d["counts"].values()) == len(d["rows"]), r in [x for x in d["rows"] if x["state"] == "now"]),
       (True, True, True))
    o = одна(d, "order_ops")
    eq("B2b «Заявку не редактировали» — про ту же заявку, красная, как была", (o.get("order_day"), o.get("state")), (day, "now"))
    случаи["собрана, не отправлена"] = d

    st = await отметь(d, "order_sent", True)
    d = await лист(); r = одна(d, "order_sent")
    eq("B3 «Отправил в магазин» — ждём магазин: зелёная с крестиком",
       (st, r.get("s"), r.get("state")), (200, "отправлена · ждём ответ магазина", "soon"))
    случаи["отправлена"] = d
    st = await отметь(d, "order_sent", False)
    d = await лист(); r = одна(d, "order_sent")
    eq("B4 «Снять отметку» — снова красная", (st, r.get("s"), r.get("state")), (200, "не отправлена", "now"))

    st = await отметь(d, "order_skip", True)
    d = await лист(); r = одна(d, "order_sent")
    eq("B5 «Сегодня не заказываем» — зелёная с галочкой", (st, r.get("s"), r.get("state")), (200, "сегодня заявки нет", "done"))
    случаи["не заказываем"] = d
    await отметь(d, "order_skip", False)
    d = await лист(); r = одна(d, "order_sent")
    eq("B5a «Вернуть заявку» — снова красная", (r.get("s"), r.get("state")), ("не отправлена", "now"))

    await db._db.supplies.insert_one(
        {"_id": "S-new", "at": сейчас - timedelta(minutes=1), "status": "open", "day": завтра, "kind": "main",
         "items": [], "tasks": {oid[0]: задача("Водитель А"), oid[1]: задача()}})
    d = await лист(); r = одна(d, "order_sent")
    eq("B6 магазин ответил — сделано", (r.get("s"), r.get("state")), ("магазин ответил · заявки у всех районов", "done"))
    случаи["магазин ответил"] = d

    # Собрана только вчерашняя и не отправлена: сутки смотрят на неё, закупка — сегодня.
    db._db = AsyncMongoMockClient()["ambar_chk_built_old"]
    await собери(вчера, утром, pid)
    d = await лист(); r = одна(d, "order_sent")
    поздно = now >= datetime.strptime(day, "%Y-%m-%d").replace(hour=15, tzinfo=TZ)
    eq("B7 вчерашняя собрана и не отправлена — красная и до полудня дня закупки",
       (r.get("s"), r.get("state"), d.get("order_mark_day")), ("не отправлена", "late" if поздно else "now", day))

    db._db = AsyncMongoMockClient()["ambar_chk_built_none"]
    d = await лист(); r = одна(d, "order_sent")
    полдень = datetime.strptime(day, "%Y-%m-%d").replace(hour=12, tzinfo=TZ)
    eq("B8 заявок не было вовсе — строка по часам, как была",
       (r.get("s"), r.get("state")), ("не отправлена", "late" if поздно else "now" if now >= полдень else "soon"))
    случаи["заявок нет"] = {**d, "rows": [{**x, "state": "soon"} if x["id"] == "order_sent" else x for x in d["rows"]]}

    # Что ручка говорит правилу: собрана ли заявка, о которой строка.
    настоящее, сказано = orr._order_rows, []
    def подслушать(*a, **k):
        сказано.append(k.get("built"))
        return настоящее(*a, **k)
    orr._order_rows = подслушать
    try:
        db._db = AsyncMongoMockClient()["ambar_chk_built_spy"]
        await лист()                                                  # заявок нет
        await собери(вчера, утром, pid); await лист()                 # собрана только вчерашняя
        await собери(day, сейчас - timedelta(minutes=2), pid); await лист()   # собрана новая
    finally:
        orr._order_rows = настоящее
    eq("B9 ручка говорит правилу, собрана ли заявка: нет заявок — нет; вчерашняя — да; новая — да",
       сказано, [False, True, True])

    print("── C. страница ─────────────────────────────────────────────────")
    out = страница(случаи)
    eq("C0 страница исполняется", out.get("error"), None)
    v = out.get("собрана, не отправлена") or {}
    eq("C1 собрана и не отправлена — строка класса «пора», крестик, обе кнопки на месте",
       (v.get("классы"), v.get("значок"), v.get("подпись"), v.get("кнопки"), v.get("на_экране")),
       (["now"], "крестик", "не отправлена", ["Отправил в магазин", "Сегодня не заказываем"], True))
    eq("C1a «пора» на странице красная, «впереди» зелёная — из её стилей",
       (out.get("цвет:пора и опаздывает"), out.get("цвет:сделано и впереди")), ("--dn", "--up"))
    v = out.get("отправлена") or {}
    eq("C2 отправлена — «впереди» (зелёная), крестик, кнопка «Снять отметку»",
       (v.get("классы"), v.get("значок"), v.get("подпись"), v.get("кнопки")),
       (["soon"], "крестик", "отправлена · ждём ответ магазина", ["Снять отметку"]))
    v = out.get("не заказываем") or {}
    eq("C3 «Сегодня не заказываем» — сделано, галочка, «Вернуть заявку»",
       (v.get("классы"), v.get("значок"), v.get("кнопки")), (["done"], "галочка", ["Вернуть заявку"]))
    v = out.get("магазин ответил") or {}
    eq("C4 магазин ответил — сделано, галочка, кнопок нет", (v.get("классы"), v.get("значок"), v.get("кнопки")), (["done"], "галочка", []))
    v = out.get("заявок нет") or {}
    eq("C5 «впереди» страница рисует зелёной с крестиком — как раньше", (v.get("классы"), v.get("значок")), (["soon"], "крестик"))
    a, b = (out.get("собрана, не отправлена") or {}).get("шапка") or "", (out.get("отправлена") or {}).get("шапка") or ""
    eq("C6 счёт шапки от цвета не зависит: строка не сделана и до, и после отправки", (a, a != ""), (b, True))

    print("ИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
