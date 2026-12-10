"""«История перемещений», список «Без заявки»: у каждой строки — когда и как
сделан переезд (владелец, 10 дек 2026, по снимку истории с восемнадцатью
одинаковыми «· сканом»: «надо писать у каждого перемещения время и как было это
перемещение совершено / типо сканом star сканом водителя такого и такого / или
по решению по ревизии»).

До правки строка говорила только «сканом» — и про бутылку, которую поднесли к
камере в STAR, и про бутылку, которую никто не сканировал как переезд: её
перевезло решение по излишку ревизии («числится на другом районе» → «Внести на
район»). Времени не было вовсе. На проде 10 дек из 18 строк дня 15 — сканы STAR
с 20:50 до 21:11, три — решение по ревизии B1 в 15:12.

Что проверяется:

  А. Сервер, настоящие ручки на базе в памяти. Скан из STAR, скан водителя,
     решение по ревизии (ревизия проведена и излишек внесён настоящими
     ручками), прежняя форма «числом»: у строки есть way и отрезок времени
     at_from … at_to. У решения по ревизии время — час самого решения из
     ревизии, а не «секунда до пересчёта», которой датирована запись. Скан и
     решение по ревизии по одной позиции одним путём в один день — две строки,
     не одна. Числового id человека в ответе нет.
  Б. Страница, настоящие mvhFree / _mvhWay / _mvhSpan / _mvhAt, исполненные в
     node: слова и время в строке; решение, принятое на другой день, — с датой.

На прежнем коде падает: way и at_from сервер не отдаёт, mvhFree на странице нет.

    python3 tools/test_move_free_way.py
"""
import asyncio, json, os, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                  # noqa: E402
import db, stock_routes as SR, move_routes as MV                   # noqa: E402
import owner_routes, pay_notify, backdate                          # noqa: E402

U = timezone.utc
DAY = "2026-11-15"
NEXT = "2026-11-16"
ВОДКА, ПИВО = "p1", "p32"
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


def unwrap(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def call(handler, body):
    req = make_mocked_request("POST", "/x")
    req["owner_id"] = 1
    async def _json(): return body
    req.json = _json
    r = await unwrap(handler)(req)
    return r.status, json.loads(r.body)


def дубай(day, чч_мм, сек=0):
    """Момент по часам Дубая — строкой, как его пишет сервер."""
    ч, м = map(int, чч_мм.split(":"))
    d = datetime.strptime(day, "%Y-%m-%d").replace(hour=ч, minute=м, second=сек, tzinfo=U) - timedelta(hours=4)
    return d.isoformat()


async def код(cid, pid, district, qty=1):
    await db._db.qr_codes.insert_one({
        "_id": cid, "status": "active", "product_id": pid, "product_name": SR._catalog()[pid]["name"],
        "district": district, "origin": district, "src": "intake", "qty": qty, "label": cid,
        "at": datetime.now(U) - timedelta(days=9)})


async def полка(oid, per):
    old = datetime.now(U) - timedelta(days=9)
    await db.save_stock_count(oid, "2026-11-04", {
        "district": oid, "day": "2026-11-04", "counted_at": old.isoformat(), "first_time": False, "counted_by": 0,
        "lines": [{"id": p, "name": SR._catalog()[p]["name"], "price": 100, "unit": SR._unit(SR._catalog()[p]),
                   "actual": q, "counted": True} for p, q in per.items()]})
    SR.base_drop()


async def когда(code, at):
    """Скан пишется временем «сейчас» — в тесте ставим час, который проверяем."""
    await db._db.stock_transfers.update_one({"code": code}, {"$set": {"at": at}})


def строка(h, **want):
    for r in h["free"]:
        if all(r.get(k) == v for k, v in want.items()):
            return r
    return None


УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const need = (re, what) => { const m = src.match(re);
  if(!m){ console.log(JSON.stringify({error: 'на странице нет: ' + what})); process.exit(0); }
  return m[0]; };
const page = [
  need(/\nfunction escS\(s\)\{[^\n]*\n/, 'escS'),
  need(/\nconst SHIFT_START_HOUR = \d+;/, 'SHIFT_START_HOUR'),
  need(/\nfunction _hmDubai\(iso\)\{[\s\S]*?\n\}\n/, '_hmDubai'),
  need(/\nfunction fmtQty\(n\)\{[\s\S]*?\n\}\n/, 'fmtQty'),
  need(/\nfunction _mvAmt\(m\)\{[^\n]*\n/, '_mvAmt'),
  need(/\nfunction _mvhAt\(iso, day\)\{[\s\S]*?\n\}\n/, '_mvhAt'),
  need(/\nfunction _mvhSpan\(a, b, day\)\{[\s\S]*?\n\}\n/, '_mvhSpan'),
  need(/\nfunction _mvhWay\(m\)\{[\s\S]*?\n\}\n/, '_mvhWay'),
  need(/\nfunction mvhFree\(m, i, d\)\{[\s\S]*?\n\}\n/, 'mvhFree'),
].join('\n');
const api = new Function(page + '\nreturn {mvhFree};')();
const out = {};
for (const [k, s] of Object.entries(JSON.parse(process.argv[3]))) out[k] = api.mvhFree(s.m, 0, s.d);
console.log(JSON.stringify(out));
"""


def страница(сцены):
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(УЗЕЛ); путь = f.name
    try:
        r = subprocess.run(["node", путь, os.path.join(ROOT, "owner", "index.html"),
                            json.dumps(сцены, ensure_ascii=False)], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(путь)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stderr or r.stdout or "узел ничего не ответил")[-300:]}


def текст(html):
    """Что человек читает в строке: без разметки, пробелы схлопнуты."""
    import re
    return " ".join(re.sub(r"<[^>]+>", " ", html or "").split())


async def main():
    db._db = AsyncMongoMockClient()["ambar_move_free_way"]
    d = db._db
    async def _say(*a, **k): return []
    async def _tell(*a, **k): return 1
    pay_notify.tell_safe = _tell
    owner_routes.notify_owners = _say
    owner_routes.notify_owners_force = _say
    backdate.notify = _say
    SR._biz_day = lambda *a, **k: DAY
    SR.base_drop()

    for oid, per in (("silicon", {ВОДКА: 3, ПИВО: 2}), ("jvc", {ВОДКА: 1, ПИВО: 0}), ("bbay", {ВОДКА: 0, ПИВО: 0})):
        await полка(oid, per)
    for i in range(3): await код(f"sv{i}", ВОДКА, "silicon")
    await код("jv0", ВОДКА, "jvc")
    for i in range(4): await код(f"sb{i}", ПИВО, "silicon", 0.5)

    print("А1. Скан из STAR: две половины коробки, первая и последняя бутылка")
    for c in ("sb0", "sb1"):
        st, r = await call(SR.handle_transfer_scan, {"code": c, "to": "bbay", "as": "Тест-старший"})
        assert st == 200 and r.get("ok"), (st, r)
    await когда("sb0", дубай(DAY, "20:59", 15)); await когда("sb1", дубай(DAY, "21:11", 6))
    h = await MV.history(DAY)
    r = строка(h, product_id=ПИВО, to="bbay") or {}
    eq("строка одна на позицию", len(h["free"]), 1)
    eq("способ — скан STAR", r.get("way"), "star")
    eq("первая бутылка", r.get("at_from"), дубай(DAY, "20:59", 15))
    eq("последняя бутылка", r.get("at_to"), дубай(DAY, "21:11", 6))
    eq("две половины — коробка", (r.get("bottles"), r.get("qty")), (2, 1))
    eq("числового id человека в ответе нет", "by" in r, False)

    print("А2. Скан водителя")
    res = await SR.move_by_code("sv0", "bbay", 77, "Тест-водитель 1", "driver")
    assert res.get("ok"), res
    await когда("sv0", дубай(DAY, "18:40"))
    h = await MV.history(DAY)
    r = строка(h, product_id=ВОДКА, to="bbay") or {}
    eq("способ — скан водителя", (r.get("way"), r.get("by_name")), ("driver", "Тест-водитель 1"))
    eq("одна бутылка — один момент", (r.get("at_from"), r.get("at_to")), (дубай(DAY, "18:40"),) * 2)

    print("А3. Решение по ревизии: бутылка числилась на B3, стоит на B1")
    st, _ = await SR.audit_start("jvc", DAY, 1, "Тест-старший"); assert st == 200, st
    for c in ("jv0", "sv1"):
        await asyncio.sleep(0.02)
        await SR.audit_scan("jvc", DAY, c, 1, "Тест-старший", "")
    await asyncio.sleep(0.02)
    st, rep = await SR.audit_finish("jvc", DAY, 1, "Тест-старший"); assert st == 200, (st, rep)
    чужие = [c["code"] for l in ((rep.get("audit") or {}).get("over") or {}).get("lines") or [] for c in l["codes"]]
    eq("ревизия увидела бутылку другого района", чужие, ["sv1"])
    st, _ = await call(SR.handle_audit_over, {"district": "jvc", "day": DAY, "as": "Тест-старший"})
    eq("излишек внесён", st, 200)
    запись = await d.stock_transfers.find_one({"code": "sv1"}) or {}
    решение = ((await db.audit_get("jvc", DAY) or {}).get("over") or {}).get("resolved_at")
    eq("запись переезда помечена ревизией", запись.get("audit"), DAY)
    eq("и датирована раньше решения", bool(запись.get("at")) and запись["at"] < решение, True)
    # Решение приняли в 15:12; запись — секундой раньше пересчёта, в 14:24.
    await когда("sv1", дубай(DAY, "14:24", 44))
    await d.stock_audits.update_one({"district": "jvc", "day": DAY},
                                    {"$set": {"over.resolved_at": дубай(DAY, "15:12", 33)}})
    h = await MV.history(DAY)
    r = строка(h, product_id=ВОДКА, to="jvc") or {}
    eq("способ — решение по ревизии", r.get("way"), "audit")
    eq("время — час решения, а не секунда до пересчёта",
       (r.get("at_from"), r.get("at_to")), (дубай(DAY, "15:12", 33),) * 2)
    eq("сама запись своим временем", r.get("at"), дубай(DAY, "14:24", 44))

    print("А4. Скан и решение по ревизии одной позиции одним путём — разные строки")
    st, res = await call(SR.handle_transfer_scan, {"code": "sv2", "to": "jvc", "as": "Тест-старший"})
    assert st == 200 and res.get("ok"), (st, res)
    await когда("sv2", дубай(DAY, "21:02", 25))
    h = await MV.history(DAY)
    пары = sorted((r.get("way") or "", r["bottles"]) for r in h["free"] if r["product_id"] == ВОДКА and r["to"] == "jvc")
    eq("две строки: решение и скан", пары, [("audit", 1), ("star", 1)])
    eq("строки дня — от последней к первой",
       [(r.get("way") or "", (r.get("at_to") or "")[11:16]) for r in h["free"]],
       [("star", "17:11"), ("star", "17:02"), ("driver", "14:40"), ("audit", "11:12")])
    eq("день посчитан по строкам", {x["day"]: x["n"] for x in h["days"]}.get(DAY), 4)

    print("А5. Решение на другой день; ревизии нет; прежняя форма «числом»")
    await d.stock_audits.update_one({"district": "jvc", "day": DAY},
                                    {"$set": {"over.resolved_at": дубай(NEXT, "18:15")}})
    h = await MV.history(DAY)
    r = строка(h, way="audit") or {}
    eq("решение назавтра — строка в дне ревизии, время решения", r.get("at_to"), дубай(NEXT, "18:15"))
    await d.stock_audits.delete_many({"district": "jvc", "day": DAY})
    h = await MV.history(DAY)
    r = строка(h, way="audit") or {}
    eq("ревизии нет — время самой записи", (r.get("at_from"), r.get("at_to")), (дубай(DAY, "14:24", 44),) * 2)
    st, _ = await call(SR.handle_transfer, {"from": "silicon", "to": "jvc", "product_id": ПИВО, "qty": 1})
    eq("прежняя форма принята", st, 200)
    h = await MV.history(DAY)
    r = строка(h, product_id=ПИВО, to="jvc") or {}
    eq("способ — числом из STAR", (r.get("way"), r.get("bottles")), ("hand", 0))
    eq("у неё тоже есть время", bool(r.get("at_from")) and r.get("at_from") == r.get("at_to"), True)
    общий = SR.group_transfers(await db.get_stock_transfers(DAY))
    eq("общий список переездов дня — с теми же полями",
       all(g.get("way") and g.get("at_from") and g.get("at_to") for g in общий), True)

    print("Б. Страница: настоящая mvhFree")
    день = {"day": DAY, "today": DAY}
    база = {"from_code": "B3", "to_code": "B2", "from_name": "Силикон", "to_name": "Бизнес Бей",
            "product_name": "Heineken 0.33 bottle", "unit": 24, "qty": 1, "bottles": 2, "by_kind": "owner",
            "by_name": "Тест-старший"}
    сцены = {
        "star": {"d": день, "m": {**база, "way": "star", "at_from": дубай(DAY, "20:59", 15),
                                  "at_to": дубай(DAY, "21:11", 6)}},
        "миг": {"d": день, "m": {**база, "way": "star", "at_from": дубай(DAY, "21:02", 25),
                                 "at_to": дубай(DAY, "21:02", 31)}},
        "driver": {"d": {"day": DAY, "today": NEXT},
                   "m": {**база, "way": "driver", "by_kind": "driver", "by_name": "Тест-водитель 1",
                         "at_from": дубай(DAY, "18:40"), "at_to": дубай(DAY, "18:40")}},
        "audit": {"d": день, "m": {**база, "way": "audit", "audit": DAY, "unit": 1, "bottles": 1,
                                   "product_name": "Absolut 1 ltr", "to_code": "B1", "to_name": "JVC",
                                   "at": дубай(DAY, "14:24", 44),
                                   "at_from": дубай(DAY, "15:12", 33), "at_to": дубай(DAY, "15:12", 33)}},
        "audit_завтра": {"d": {"day": DAY, "today": "2026-11-20"},
                         "m": {**база, "way": "audit", "audit": DAY, "unit": 1, "bottles": 1,
                               "at_from": дубай(NEXT, "18:15"), "at_to": дубай(NEXT, "18:15")}},
        "hand": {"d": день, "m": {**база, "way": "hand", "bottles": 0,
                                  "at_from": дубай(DAY, "12:30"), "at_to": дубай(DAY, "12:30")}},
        "прежний_сервер": {"d": день, "m": {**база, "at": дубай(DAY, "21:11", 6)}},
        "прежний_сервер_ревизия": {"d": день, "m": {**база, "audit": DAY, "at": дубай(DAY, "14:24", 44)}},
    }
    html = страница(сцены)
    if html.get("error"):
        eq("страница исполнилась", html["error"], "")
        html = {}
    t = {k: текст(v) for k, v in html.items()}
    eq("скан STAR: путь, способ и отрезок времени", t.get("star"),
       "B3 → B2 Heineken 0.33 bottle Силикон → Бизнес Бей 1 кор ✕ Сканом STAR 20:59 → 21:11")
    eq("в одну минуту — время один раз", (t.get("миг") or "")[-17:], "Сканом STAR 21:02")
    eq("скан водителя — с именем", (t.get("driver") or "")[-37:], "Сканом водителя Тест-водитель 1 18:40")
    eq("решение по ревизии — час решения", t.get("audit"),
       "B3 → B1 Absolut 1 ltr Силикон → JVC 1 бут ✕ По решению по ревизии 15:12")
    eq("решение на другой день — с датой", (t.get("audit_завтра") or "")[-33:], "По решению по ревизии 16.11 18:15")
    eq("прежняя форма", (t.get("hand") or "")[-20:], "Вручную в STAR 12:30")
    eq("ответ прежнего сервера: скан и время записи", (t.get("прежний_сервер") or "")[-17:], "Сканом STAR 21:11")
    eq("ответ прежнего сервера: ревизия по метке", (t.get("прежний_сервер_ревизия") or "")[-27:],
       "По решению по ревизии 14:24")
    eq("слова «сканом» в подписи пути больше нет", "· сканом" in (html.get("star") or "· сканом"), False)
    eq("способ и время — лентой под строкой, как у передач",
       ('class="mvh-tl"' in (html.get("star") or ""), 'class="mvh-tr"' in (html.get("star") or "")), (True, True))
    eq("у решения по ревизии точка проверки, у скана — обычная",
       ('class="dot chk"' in (html.get("audit") or ""), 'class="dot"' in (html.get("star") or "")), (True, True))
    eq("крестик: у сегодняшней есть, у прошлой своей нет, у водительской есть",
       ("mvhDel(0)" in (html.get("star") or ""), "mvhDel(0)" in (html.get("audit_завтра") or "x mvhDel(0)"),
        "mvhDel(0)" in (html.get("driver") or "")), (True, False, True))
    src = open(os.path.join(ROOT, "owner", "index.html"), encoding="utf-8").read()
    eq("список «Без заявки» рисует mvhFree", "d.free.map((m, i) => mvhFree(m, i, d))" in src, True)

    print("ИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
