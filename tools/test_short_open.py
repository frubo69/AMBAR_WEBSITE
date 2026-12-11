"""Недовоз по заявке: район закрыли с недовозом — бутылки, за которые заплачено
по ответу магазина, остаются долгом, пока их не внесли (владелец, 11 дек 2026:
«с барракуды забрали заявку и 2 бутылок там не хватало, водитель нажал
отметить что недовезли 2 бутылки и заявка принялась с недовозом / но эти 2
бутылки все равно надо найти, потому что нам ее получается не дали на
барракуде / … мы же по факту за нее заплатили и прощать не собираемся / как то
надо сделать в чек лист чтобы отображалось / недовоз по заявке и видеть какие
бутылки нам надо найти / и правильно как то это все надо сделать со всей
логикой соответствующей»).

Что было на проде 11 дек (чтением): заявка 9 декабря, район B3 — водитель
заявил недовоз Baileys 1 ltr × 2 в 04:01, старший подтвердил в 04:02, район
закрылся; после этого о двух бутылках не напоминало ничего, а внести найденную
в ту же заявку было нечем.

  A. Как на проде: отчёт водителя, подтверждение, район закрыт — недовоз в
     списке (short_open_tasks) и строкой чек-листа; ручка страницы.
  B. Нашли: старший вносит бутылку со страницы недовоза в закрытый район —
     код ложится приходом этой заявки, склад растёт, недовоз меньше; последняя
     бутылка закрывает недовоз, строка чек-листа уходит; хронология.
  C. Отмена найденной: из камеры («убрать») и крестиком «Внести новый товар» —
     недовоз снова открыт, склад вернулся.
  D. «Внести новый товар» по позиции с недовозом — в заявку; вторая бутылка
     той же позиции — обычный новый товар.
  E. Кто не может: водитель в закрытый район; старший — больше недовоза;
     позиция без недовоза; чужой живой замок.
  F. Что недовозом не считается: открытый район, отменённый район, отменённая
     заявка, заявка на другую базу, заявка до начала счёта (8 декабря 2026).
  G. Отчёт ждёт решения или отклонён, района без отчёта (закрыл старший) —
     недовоз всё равно в списке; решение по закрытому району список не меняет.
  H. Остаток без кодов и недовоз у одного района: остаток вносится как раньше,
     недовоз — отдельно; «Недовоз» по остатку закрытого района переводит
     бутылку из «QR код не внесён» в «Недовоз по заявке».
  I. Соседи: недобор заявки («Докупить на доп. складах») без найденного;
     вид задачи района (need / left / short_left); пиво — полкоробки.
  J. Страница STAR: строка чек-листа ведёт на страницу района заявки, страница
     рисует позиции и «Сканировать», камера шлёт скан с пометкой недовоза.

mongomock: позиционный items.$ бьёт в первый элемент — supply_take/untake
заменены теми же условиями по индексу (как в test_nocode_paths.py), с тем же
счётом найденного, что в db.py. С --real — настоящая монга из MONGO_URI, во
временной базе ambar_fuzz_*, без замен (настоящие запросы db.supply_take /
supply_untake со счётом найденного); базу стирает за собой, страницу (J) не
проверяет. Наружу ничего не шлёт: токены ботов погашены до импорта,
рассыльщик тревог снят.

    python3 tools/test_short_open.py
    python3 tools/test_short_open.py --real            # на VPS, временная база
"""
import asyncio, json, os, re, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
REAL = "--real" in sys.argv
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN",
           "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN", "PROMO_BOT_TOKEN", "AMBAR_GEO_BOT_TOKEN",
           "AMBAR_DEVICE_BOT_TOKEN", "FX_RELAY_TOKEN", "AMBAR_PIXOO_KEY", "TRONGRID_API_KEY"):
    if not (REAL and _k == "MONGO_URI"):
        os.environ[_k] = ""                           # пусто, но задано: .env такое не перекроет
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
if not REAL:                                                       # на сервере mongomock не стоит
    from mongomock_motor import AsyncMongoMockClient              # noqa: E402
import db, supply_routes as sr, stock_routes as SR, supply_log, qr_routes as QR   # noqa: E402
import owner_routes as orr                                         # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
DAY = "2026-12-10"
T0 = datetime.now(timezone.utc) - timedelta(hours=8)
NAMES = {"p1": "Absolut 1 ltr", "p2": "Stolichnaya 1 ltr", "p31": "Heineken 0.33 can",
         "p59": "Tanqueray 1 ltr", "p75": "Hennessy VSOP 1 ltr"}
COUNT = {"bbay": {"p1": 4, "p59": 2}, "tecom": {"p1": 3, "p31": 5}, "silicon": {"p1": 2, "p2": 1, "p75": 1}}
DRV = {"bbay": "Тест-водитель 1", "tecom": "Тест-водитель 2", "silicon": "Тест-водитель 3"}
FAIL = []
N = [0]


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


async def _take(sid, district, product_id, room, now, qty=1, found_room=None, refund_is=None):
    s = await db.supply_get(sid)
    if not s or s.get("status") not in ("open", "done"):
        return None
    i = next((k for k, it in enumerate(s["items"]) if it["id"] == product_id), None)
    if i is None or float((s["items"][i].get("got") or {}).get(district) or 0) > room:
        return None
    inc = {f"items.{i}.got.{district}": qty, f"items.{i}.scanned": 1,
           f"tasks.{district}.scanned": 1, f"tasks.{district}.rev": 1}
    if found_room is not None:
        было = float((((s.get("tasks") or {}).get(district) or {}).get("found") or {}).get(product_id) or 0)
        if было > found_room:
            return None
        if refund_is is not None:
            вернули = float((((s.get("tasks") or {}).get(district) or {}).get("refund") or {}).get(product_id) or 0)
            if вернули > refund_is:
                return None
        inc[f"tasks.{district}.found.{product_id}"] = qty
    await db._db.supplies.update_one({"_id": sid}, {"$inc": inc, "$set": {f"tasks.{district}.last_at": now}})
    return await db.supply_get(sid)


async def _untake(sid, district, product_id, qty=1, found=False):
    s = await db.supply_get(sid)
    i = next((k for k, it in enumerate(s["items"]) if it["id"] == product_id), None)
    if i is None or float((s["items"][i].get("got") or {}).get(district) or 0) < qty:
        return False
    inc = {f"items.{i}.got.{district}": -qty, f"items.{i}.scanned": -1,
           f"tasks.{district}.scanned": -1, f"tasks.{district}.undo": 1, f"tasks.{district}.rev": 1}
    if found:
        было = float((((s.get("tasks") or {}).get(district) or {}).get("found") or {}).get(product_id) or 0)
        if было < qty:
            return False
        inc[f"tasks.{district}.found.{product_id}"] = -qty
    await db._db.supplies.update_one({"_id": sid}, {"$inc": inc})
    return True


async def add_supply(sid, plan, at=None, day=DAY, **ещё):
    now = at or datetime.now(timezone.utc) - timedelta(hours=3)
    await db._db.supplies.insert_one({
        "_id": sid, "status": "open", "at": now, "day": day, "kind": "main",
        "items": [{"id": pid, "name": NAMES[pid], "asked": sum(plan[o].get(pid, 0) for o in plan),
                   "qty": sum(plan[o].get(pid, 0) for o in plan),
                   "by_district": {o: plan[o][pid] for o in plan if pid in plan[o]},
                   "got": {o: 0 for o in plan if pid in plan[o]}}
                  for pid in sorted({p for o in plan for p in plan[o]})],
        "tasks": {o: {"driver": DRV[o], "driver_id": 1, "claimed_at": now, "started_at": None,
                      "noscan_at": None, "done_at": None, "cancelled_at": None, "erev": 0,
                      "scanned": 0} for o in plan}, **ещё})
    SR.base_drop()
    return sid


async def wipe():
    for c in ("qr_codes", "supplies", "supply_events", "qr_found", "qr_locks"):
        await db._db[c].delete_many({})
    SR.base_drop()


def code(prefix="c"):
    N[0] += 1
    return f"{prefix}{N[0]:06d}"


async def unhold(sid, o):
    await db._db.supplies.update_one({"_id": sid}, {"$unset": {f"tasks.{o}.hold": ""}})


async def scan(sid, o, pid, who=None, owner=False, c=None, found=False):
    await unhold(sid, o)
    return await sr.task_scan(sid, o, pid, c or code(), who or DRV[o], 1, "", owner, found=found)


async def scan_n(sid, o, pid, n):
    return [(await scan(sid, o, pid)).get("verdict") for _ in range(n)]


async def stock(o):
    SR.base_drop()
    base = await SR._district_base(DAY)
    have = (base.get(o) or {}).get("have_exact") or {}
    return {p: float(have.get(p, 0)) for p in sorted(COUNT[o])}


def base(o, **plus):
    return {p: float(COUNT[o].get(p, 0) + plus.get(p, 0)) for p in sorted(COUNT[o])}


async def task(sid, o):
    s = await db.supply_get(sid)
    return sr._task_view(sid, s, o, s["tasks"][o], DRV[o])


def unwrap(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def call(handler, body, path="/x", match=None, method="POST", query=""):
    req = make_mocked_request(method, path + (("?" + query) if query else ""), match_info=match or {})
    req["owner_id"] = 1; req["owner_user"] = {"id": 1}
    async def _json(): return body
    req.json = _json
    r = await unwrap(handler)(req)
    return json.loads(r.body if r.body else r.text)


async def new_item(o, pid, c, mode="new"):
    """«Внести новый товар» настоящей ручкой STAR."""
    await db._db.qr_locks.delete_many({})
    await db._db.supplies.update_many({}, {"$unset": {f"tasks.{o}.hold": ""}})
    return await call(QR.handle_scan, {"code": c, "product_id": pid, "district": o, "mode": mode, "as": "Старший"})


async def undo(c):
    """Крестик у строки в «Внести новый товар»."""
    return await call(QR.handle_undo, {"code": c, "as": "Старший"})


async def own_scan(sid, o, pid, c=None, found=True):
    """Скан камерой приёмки из STAR — настоящей ручкой; found — со страницы недовоза."""
    await unhold(sid, o)
    body = {"district": o, "product_id": pid, "code": c or code(), "as": "Старший"}
    if found:
        body["found"] = True
    return await call(sr.handle_own_scan, body, match={"sid": sid})


async def own_undo(sid, o, c):
    await unhold(sid, o)
    return await call(sr.handle_own_undo, {"district": o, "code": c, "as": "Старший"}, match={"sid": sid})


async def own_hold(sid, o, on=True):
    return await call(sr.handle_own_hold, {"district": o, "on": on, "as": "Старший"}, match={"sid": sid})


async def refund(sid, o, pid, undo=False):
    """«Возврат денег» со страницы недовоза (и его отмена из карточки района) — настоящей ручкой."""
    body = {"district": o, "product_id": pid, "as": "Старший"}
    if undo:
        body["undo"] = True
    return await call(sr.handle_own_short_refund, body, match={"sid": sid})


async def kinds(sid):
    return [e["kind"] for e in (await supply_log.timeline(sid))["events"]]


async def short_close(sid, o, lines, решение=True):
    """Водитель заявил недовоз, старший решил; подтверждённый — район закрывается сам."""
    r = await sr.short_report(sid, o, DRV[o], "driver", [{"id": p, "qty": q} for p, q in lines.items()], "не дали")
    assert r.get("ok"), r
    if решение is None:
        return r
    r = await sr.short_decide(sid, o, bool(решение), "Старший")
    assert r.get("ok"), r
    return r


async def owed():
    """{(заявка, район): {позиция: (не довезли, внесено, осталось)}} — список открытых недовозов."""
    return {(x["supply_id"], x["district"]): {l["id"]: (l["need"], l["got"], l["left"]) for l in x["lines"]}
            for x in await sr.short_open_tasks()}


async def chk():
    r = make_mocked_request("GET", "/api/owner/checklist")
    r["owner_id"] = 1; r["owner_user"] = {"id": 1}
    d = json.loads((await unwrap(orr.handle_checklist)(r)).text)
    return [x for x in d["rows"] if x["id"] == "short_open"], d


async def server():
    print("A. Как на проде: водитель заявил недовоз, старший подтвердил, район закрыт (B3, 2 бутылки)")
    await wipe()
    sid = await add_supply("S1", {"silicon": {"p1": 3, "p75": 2}, "bbay": {"p1": 2}})
    eq("район открыт — недовоза в списке нет", await owed(), {})
    await scan_n(sid, "silicon", "p1", 3)
    await short_close(sid, "silicon", {"p75": 2})
    s = await db.supply_get(sid)
    t = s["tasks"]["silicon"]
    eq("район закрыт сам, недовоз подтверждён", (bool(t.get("done_at")), (t.get("short") or {}).get("status"), t.get("miss"),
                                                  [(g["id"], g["gap"]) for g in t.get("gaps") or []]),
       (True, "ok", {"p75": 2}, [("p75", 2)]))
    eq("недовоз в списке: Hennessy VSOP 2, внесено 0", await owed(), {("S1", "silicon"): {"p75": (2, 0, 2)}})
    x = (await sr.short_open_tasks())[0]
    eq("запись — в форме задачи приёмки: район, заявка, числа недовоза",
       (x["district_code"], x["day"], x["need"], x["got"], x["left"], x["positions"], x["status"], x["by"], x["decided_by"], x["owed"]),
       (sr.OFFICE_CODES["silicon"], DAY, 2, 0, 2, 1, "ok", DRV["silicon"], "Старший", True))
    rows, d = await chk()
    eq("чек-лист: одна строка «Недовоз по заявке», красная", [(r["t"], r["state"], r["go"], r["n"]) for r in rows],
       [("Недовоз по заявке", "late", "short_open", 2)])
    eq("подпись строки: район · что найти · заявка", rows[0]["s"],
       f"{sr.OFFICE_CODES['silicon']} · Hennessy VSOP 1 ltr ×2 · заявка от 10 декабря")
    eq("строка знает свою заявку и район", rows[0]["tasks"],
       [{"supply_id": "S1", "district": "silicon", "code": sr.OFFICE_CODES["silicon"], "name": sr.OFFICE_NAMES["silicon"], "day": DAY}])
    eq("строка в счёте невыполненного", d["counts"]["late"] >= 1, True)
    eq("у строки свой ключ — заявка и район: несколько строк страница не путает", rows[0].get("sid"), "S1:silicon")
    r = await call(sr.handle_own_short_open, {}, method="GET", query="as=%D0%A1%D1%82%D0%B0%D1%80%D1%88%D0%B8%D0%B9")
    eq("ручка страницы отдаёт тот же список", [(t["supply_id"], t["district"], [(l["id"], l["left"]) for l in t["lines"]]) for t in r["tasks"]],
       [("S1", "silicon", [("p75", 2)])])
    eq("телеграм-id в ответе ручки нет", any(k in json.dumps(r) for k in ('"driver_id"', '"tg"', '"by_id"')), False)
    eq("склад — только отсканированное", await stock("silicon"), base("silicon", p1=3))

    print("\nB. Нашли: старший вносит бутылку со страницы недовоза")
    await unhold(sid, "silicon")                              # замок последнего скана водителя живёт секунды, находят — через часы
    h = await own_hold(sid, "silicon")
    eq("камера на закрытом районе с недовозом открывается", (h.get("ok"), h.get("verdict")), (True, None))
    eq("район «начатым» заново не помечен", (await kinds(sid)).count("started"), 0)
    r = await own_scan(sid, "silicon", "p75", "F1")
    eq("первая бутылка принята: недовоз 2, внесена 1, осталась 1", (r.get("ok"), r.get("verdict"), r.get("need"), r.get("got"), r.get("left"), r.get("finished"), r.get("found")),
       (True, "taken", 2, 1, 1, False, True))
    q = await db.qr_get("F1")
    eq("код — приход этой заявки с пометкой недовоза", (q.get("src"), q.get("supply_id"), q.get("district"), q.get("status"), q.get("short_found"), q.get("driver")),
       ("intake", "S1", "silicon", "active", True, "Старший"))
    eq("склад вырос на одну", await stock("silicon"), base("silicon", p1=3, p75=1))
    eq("недовоз стал 1", await owed(), {("S1", "silicon"): {"p75": (2, 1, 1)}})
    rows, _ = await chk()
    eq("чек-лист: осталась 1 бутылка", (rows[0]["n"], rows[0]["s"].split(" · ")[1]), (1, "Hennessy VSOP 1 ltr ×1"))
    eq("хронология: недовоз внесён", (await supply_log.timeline(sid))["events"][-1]["title"], "Недовоз внесён")
    v = await task(sid, "silicon")
    eq("вид района: принято 4, по позиции надо 1 и принята 1, недовоза осталось 1",
       (v["got"], [(l["need"], l["got"], l["left"], l["miss"]) for l in v["lines"] if l["id"] == "p75"], v["short_left"], v["short_found"]),
       (4, [(1, 1, 0, 1)], 1, 1))
    r = await own_scan(sid, "silicon", "p75", "F2")
    eq("вторая — последняя: недовоз внесён целиком", (r.get("ok"), r.get("got"), r.get("left"), r.get("finished")), (True, 2, 0, True))
    eq("недовоза больше нет", await owed(), {})
    rows, _ = await chk()
    eq("строка из чек-листа ушла", rows, [])
    eq("склад +2", await stock("silicon"), base("silicon", p1=3, p75=2))
    r = await own_scan(sid, "silicon", "p75", "F3")
    eq("третью не берём: по позиции всё", (r.get("ok"), r.get("verdict"), r.get("need"), r.get("got"), await db.qr_get("F3")), (False, "full", 2, 2, None))
    v = await task(sid, "silicon")
    eq("район принят целиком: надо 5, принято 5", (v["need"], v["got"], v["left"], v["short_left"]), (5, 5, 0, 0))

    print("\nC. Отмена найденной бутылки")
    r = await own_undo(sid, "silicon", "F2")
    eq("«убрать» в камере: убрана, числа — про недовоз", (r.get("ok"), r.get("need"), r.get("got"), r.get("left"), r.get("found"), await db.qr_get("F2")),
       (True, 2, 1, 1, True, None))
    eq("недовоз снова открыт: 1", await owed(), {("S1", "silicon"): {"p75": (2, 1, 1)}})
    eq("склад вернулся", await stock("silicon"), base("silicon", p1=3, p75=1))
    rows, _ = await chk()
    eq("строка чек-листа вернулась", [r["n"] for r in rows], [1])
    r = await undo("F1")
    eq("крестик «Внести новый товар» у найденной: убрана", (r.get("ok"), await db.qr_get("F1")), (True, None))
    eq("недовоз снова 2", await owed(), {("S1", "silicon"): {"p75": (2, 0, 2)}})
    c = code()
    await scan(sid, "bbay", "p1", c=c)
    eq("бутылку чужой открытой приёмки старший из камеры не убирает — как было", (await own_undo(sid, "bbay", c)).get("ok"), False)
    await db._db.qr_codes.update_one({"_id": c}, {"$set": {"at": datetime.now(timezone.utc)}})
    r = await own_scan(sid, "silicon", "p75", "F4")
    закрыт = (await db.supply_get(sid))["tasks"]["silicon"]["done_at"]
    await db._db.supplies.update_one({"_id": sid}, {"$set": {"tasks.silicon.done_at": datetime.now(timezone.utc) - timedelta(hours=40)}})
    await db._db.qr_codes.update_one({"_id": "F4"}, {"$set": {"at": datetime.now(timezone.utc) - timedelta(hours=25)}})
    eq("старше суток — не убирается", ((await own_undo(sid, "silicon", "F4")).get("verdict"), (await undo("F4")).get("ok")), ("closed", False))
    await db._db.qr_codes.update_one({"_id": "F4"}, {"$set": {"at": datetime.now(timezone.utc) - timedelta(hours=41)}})
    eq("внесённую до закрытия района — тоже", (await own_undo(sid, "silicon", "F4")).get("ok"), False)
    await db._db.qr_codes.update_one({"_id": "F4"}, {"$set": {"at": datetime.now(timezone.utc)}})
    await db._db.supplies.update_one({"_id": sid}, {"$set": {"tasks.silicon.done_at": закрыт}})
    eq("свежую — убирается", (await own_undo(sid, "silicon", "F4")).get("ok"), True)

    print("\nD. «Внести новый товар» по позиции с недовозом — в заявку")
    r = await new_item("silicon", "p75", "N1")
    eq("ответ: внесена, ушла в заявку", (r.get("ok"), r.get("new"), r.get("intake"), bool(r.get("label"))), (True, True, "S1", True))
    q = await db.qr_get("N1")
    eq("код — приход заявки с пометкой недовоза", (q.get("src"), q.get("supply_id"), q.get("short_found")), ("intake", "S1", True))
    eq("недовоз 1", await owed(), {("S1", "silicon"): {"p75": (2, 1, 1)}})
    r = await new_item("silicon", "p1", "N2")
    eq("позиция без недовоза — обычный новый товар", (r.get("new"), r.get("intake"), (await db.qr_get("N2")).get("src")), (True, None, "new"))
    r = await new_item("bbay", "p75", "N3")
    eq("та же позиция в другом районе — обычный новый товар, недовоз B3 не тронут",
       (r.get("new"), r.get("intake"), await owed()), (True, None, {("S1", "silicon"): {"p75": (2, 1, 1)}}))
    r = await new_item("silicon", "p75", "N4")
    eq("вторая бутылка недовоза — тоже в заявку, недовоз закрыт", (r.get("intake"), await owed()), ("S1", {}))
    r = await new_item("silicon", "p75", "N5")
    eq("третья — уже обычный новый товар", (r.get("new"), r.get("intake"), (await db.qr_get("N5")).get("src")), (True, None, "new"))
    eq("склад: 3 + 2 недовоза + 1 новая + 1 новая Absolut", await stock("silicon"), base("silicon", p1=4, p75=3))
    r = await undo("N4")
    eq("крестик у внесённой в заявку: недовоз снова 1", (r.get("ok"), await owed()), (True, {("S1", "silicon"): {"p75": (2, 1, 1)}}))
    r = await new_item("silicon", "p75", "N6", mode="cover")
    eq("по пересчёту (cover) — мимо заявки, недовоз на месте", (r.get("intake"), await owed()), (None, {("S1", "silicon"): {"p75": (2, 1, 1)}}))

    print("\nE. Кто не может")
    await wipe()
    sid = await add_supply("S2", {"silicon": {"p1": 2, "p75": 2, "p2": 1}})
    await scan_n(sid, "silicon", "p1", 2); await scan_n(sid, "silicon", "p2", 1)
    await short_close(sid, "silicon", {"p75": 2})
    r = await scan(sid, "silicon", "p75", c="E1")
    eq("водитель в закрытый район — отказ: поставка закрыта", (r.get("ok"), r.get("verdict"), await db.qr_get("E1")), (False, "no_supply", None))
    r = await sr.task_hold(sid, "silicon", DRV["silicon"], 1, True, owner=False)
    eq("и камеру водителю не открыть", r.get("ok"), False)
    r = await own_scan(sid, "silicon", "p1", "E2")
    eq("позиция без недовоза со страницы недовоза — отказ", (r.get("ok"), r.get("verdict"), await db.qr_get("E2")), (False, "full", None))
    r = await own_scan(sid, "silicon", "p1", "E3", found=False)
    eq("и без пометки — район закрыт", (r.get("ok"), r.get("verdict")), (False, "no_supply"))
    await db._db.supplies.update_one({"_id": sid}, {"$set": {"tasks.silicon.hold": {
        "who": "Другой", "kind": "senior", "tg": 2, "at": datetime.now(timezone.utc),
        "until": datetime.now(timezone.utc) + timedelta(seconds=60)}}})
    r = await call(sr.handle_own_scan, {"district": "silicon", "product_id": "p75", "code": "E4", "as": "Старший", "found": True}, match={"sid": sid})
    eq("район сканирует другой — отказ с именем", (r.get("ok"), r.get("verdict"), r.get("by")), (False, "busy", "Другой"))
    eq("камера тоже занята", ((await own_hold(sid, "silicon")).get("verdict")), "busy")
    await unhold(sid, "silicon")
    eq("недовоз цел", await owed(), {("S2", "silicon"): {"p75": (2, 0, 2)}})

    print("\nF. Что недовозом не считается")
    await wipe()
    await add_supply("S3", {"silicon": {"p1": 2, "p75": 1}})                     # открытый район
    await add_supply("S4", {"silicon": {"p75": 2}})                               # отменённый район с недобором
    await db._db.supplies.update_one({"_id": "S4"}, {"$set": {
        "tasks.silicon.done_at": T0, "tasks.silicon.cancelled_at": T0,
        "tasks.silicon.gaps": [{"id": "p75", "name": NAMES["p75"], "need": 2, "got": 0, "gap": 2}], "status": "done"}})
    await add_supply("S5", {"silicon": {"p75": 2}})                               # отменённая заявка
    await db._db.supplies.update_one({"_id": "S5"}, {"$set": {
        "tasks.silicon.done_at": T0, "status": "cancelled",
        "tasks.silicon.gaps": [{"id": "p75", "name": NAMES["p75"], "need": 2, "got": 0, "gap": 2}]}})
    await add_supply("S6", {"silicon": {"p75": 2}}, kind="extra", base="Другая база")   # заявка на другую базу
    await db._db.supplies.update_one({"_id": "S6"}, {"$set": {
        "tasks.silicon.done_at": T0, "status": "done",
        "tasks.silicon.gaps": [{"id": "p75", "name": NAMES["p75"], "need": 2, "got": 0, "gap": 2}]}})
    await add_supply("S7", {"silicon": {"p75": 2}}, day="2026-12-07")             # до начала счёта
    await db._db.supplies.update_one({"_id": "S7"}, {"$set": {
        "tasks.silicon.done_at": T0, "status": "done",
        "tasks.silicon.gaps": [{"id": "p75", "name": NAMES["p75"], "need": 2, "got": 0, "gap": 2}]}})
    eq("открытый район, отменённый район, отменённая заявка, другая база, до 8 декабря — пусто", await owed(), {})
    rows, _ = await chk()
    eq("и строки чек-листа нет", rows, [])
    for s_ in ("S4", "S5", "S6", "S7"):
        r = await own_scan(s_, "silicon", "p75", found=True)
        eq(f"{s_}: найденную не берём", r.get("ok"), False)
    await add_supply("S8", {"silicon": {"p75": 2}}, kind="extra", free_order=True)       # свободная заявка Барракуде
    await db._db.supplies.update_one({"_id": "S8"}, {"$set": {
        "tasks.silicon.done_at": T0, "status": "done",
        "tasks.silicon.gaps": [{"id": "p75", "name": NAMES["p75"], "need": 2, "got": 0, "gap": 2}]}})
    await add_supply("S9", {"silicon": {"p75": 1}}, day="2026-12-08")             # первый день счёта
    await db._db.supplies.update_one({"_id": "S9"}, {"$set": {
        "tasks.silicon.done_at": T0 - timedelta(hours=1), "status": "done",
        "tasks.silicon.gaps": [{"id": "p75", "name": NAMES["p75"], "need": 1, "got": 0, "gap": 1}]}})
    eq("свободная заявка Барракуде и заявка 8 декабря — в списке", await owed(),
       {("S8", "silicon"): {"p75": (2, 0, 2)}, ("S9", "silicon"): {"p75": (1, 0, 1)}})
    eq("самый давний — первым", [x["supply_id"] for x in await sr.short_open_tasks()], ["S9", "S8"])
    rows, _ = await chk()
    eq("по строке на район заявки", sorted((r["tasks"][0]["supply_id"], r["n"]) for r in rows), [("S8", 2), ("S9", 1)])
    r = await new_item("silicon", "p75", "O1")
    eq("«Внести новый товар» идёт в самую давнюю заявку", r.get("intake"), "S9")

    print("\nG. Отчёт ждёт решения, отклонён, района без отчёта")
    await wipe()
    sid = await add_supply("S10", {"silicon": {"p1": 1, "p75": 2}, "bbay": {"p59": 2}, "tecom": {"p1": 2}})
    await scan_n(sid, "silicon", "p1", 1)
    await short_close(sid, "silicon", {"p75": 2}, решение=None)
    r = await sr.task_finish(sid, "silicon", DRV["silicon"], "", False)
    eq("район закрыт с отчётом, который ждёт решения", (r.get("ok"), r.get("short_pending")), (True, True))
    eq("недовоз в списке и пока ждёт", [(x["status"], x["left"]) for x in await sr.short_open_tasks()], [("pending", 2)])
    r = await sr.short_decide(sid, "silicon", False, "Старший")
    eq("отклонён — бутылок на складе всё равно нет: в списке", [(x["status"], x["left"]) for x in await sr.short_open_tasks()], [("no", 2)])
    r = await own_scan(sid, "silicon", "p75", "G1")
    eq("найденная вносится и по отклонённому", (r.get("ok"), r.get("got"), r.get("left")), (True, 1, 1))
    v = await task(sid, "silicon")
    eq("вид района: по позиции надо 2, принята 1", [(l["need"], l["got"], l["left"]) for l in v["lines"] if l["id"] == "p75"], [(2, 1, 1)])
    r = await sr.task_finish(sid, "bbay", "Старший", "", True, True)
    eq("район закрыл старший без отчёта: недовоз 2 — в списке", (await owed()).get(("S10", "bbay")), {"p59": (2, 0, 2)})
    eq("у него отчёта нет", [x["status"] for x in await sr.short_open_tasks() if x["district"] == "bbay"], [""])

    print("\nH. Остаток без кодов и недовоз у одного района")
    await wipe()
    sid = await add_supply("S11", {"bbay": {"p1": 20, "p59": 3}})   # просьба завершить без сканирования — от 90 % принятого
    await scan_n(sid, "bbay", "p1", 20)
    await scan_n(sid, "bbay", "p59", 1)
    await short_close(sid, "bbay", {"p59": 1}, решение=None)
    r = await sr.short_decide(sid, "bbay", True, "Старший")
    eq("недовоз 1 подтверждён, район ещё открыт (остаток 1)", (r.get("ok"), bool((await db.supply_get(sid))["tasks"]["bbay"].get("done_at"))), (True, False))
    r = await sr.fin_request(sid, "bbay", DRV["bbay"], "код не читается")
    r = await sr.fin_decide(sid, "bbay", True, "Старший")
    eq("район закрыт с остатком без кодов", (r.get("ok"), r.get("finished")), (True, True))
    eq("«QR код не внесён» — 1 Tanqueray", {p: n for (d, p), n in (await sr.nocode_qty()).items() if d == "bbay"}, {"p59": 1.0})
    eq("недовоз — 1 Tanqueray", await owed(), {("S11", "bbay"): {"p59": (1, 0, 1)}})
    r = await new_item("bbay", "p59", "H1")
    eq("«Внести новый товар»: сперва остаток с полки", (r.get("intake"), (await db.qr_get("H1")).get("short_found")), ("S11", None))
    eq("остаток погас, недовоз на месте", ({p: n for (d, p), n in (await sr.nocode_qty()).items() if d == "bbay"}, await owed()),
       ({}, {("S11", "bbay"): {"p59": (1, 0, 1)}}))
    r = await new_item("bbay", "p59", "H2")
    eq("следующая — в недовоз", (r.get("intake"), (await db.qr_get("H2")).get("short_found"), await owed()), ("S11", True, {}))
    eq("склад +20 Absolut +3 Tanqueray: одна с приёмки, одна с полки, одна найденная",
       await stock("bbay"), base("bbay", p1=20, p59=3))
    await wipe()
    sid = await add_supply("S12", {"bbay": {"p1": 20, "p59": 2}})
    await scan_n(sid, "bbay", "p1", 20)
    await sr.fin_request(sid, "bbay", DRV["bbay"], "нету на базе")
    await sr.fin_decide(sid, "bbay", True, "Старший")
    eq("район закрыт с остатком 2 без кодов — недовоза нет", (await owed(), {p: n for (d, p), n in (await sr.nocode_qty()).items() if d == "bbay"}), ({}, {"p59": 2.0}))
    r = await own_scan(sid, "bbay", "p59", "H3", found=True)
    eq("со страницы недовоза остаток не берём — недовоза по позиции нет", (r.get("ok"), r.get("verdict")), (False, "full"))
    r = await sr.unscanned_short(sid, "bbay", "p59", "Старший")
    eq("«Недовоз» по остатку: бутылки ушли из «QR код не внесён» в «Недовоз по заявке»",
       (r.get("ok"), {p: n for (d, p), n in (await sr.nocode_qty()).items() if d == "bbay"}, await owed()),
       (True, {}, {("S12", "bbay"): {"p59": (2, 0, 2)}}))
    r = await own_scan(sid, "bbay", "p59", "H4")
    eq("и найденная вносится", (r.get("ok"), r.get("got"), r.get("left")), (True, 1, 1))

    print("\nI. Соседи: недобор заявки, пиво")
    s = await db.supply_get(sid)
    eq("«Докупить на доп. складах»: недобор без найденной бутылки",
       [(r["id"], r["gap"], r["by_district"]) for r in sr._shortfall(s)["rows"]], [("p59", 1, {"bbay": 1})])
    await own_scan(sid, "bbay", "p59", "H5")
    eq("внесли всё — недобора нет", sr._shortfall(await db.supply_get(sid))["rows"], [])
    await wipe()
    sid = await add_supply("S13", {"tecom": {"p31": 2}})
    await scan_n(sid, "tecom", "p31", 2)                     # два кода = одна коробка
    await short_close(sid, "tecom", {"p31": 1})
    eq("пиво: недовоз одна коробка", await owed(), {("S13", "tecom"): {"p31": (1, 0, 1)}})
    r = await own_scan(sid, "tecom", "p31", "B1")
    eq("код пива — полкоробки: осталось полкоробки", (r.get("ok"), r.get("qty"), r.get("got"), r.get("left"), r.get("finished")), (True, 0.5, 0.5, 0.5, False))
    rows, _ = await chk()
    eq("подпись строки при полкоробки — «0,5», как на странице", [r["s"] for r in rows],
       [f"{sr.OFFICE_CODES['tecom']} · Heineken 0.33 can ×0,5 · заявка от 10 декабря"])
    r = await own_scan(sid, "tecom", "p31", "B2")
    eq("второй код закрывает недовоз", (r.get("ok"), r.get("got"), r.get("left"), r.get("finished"), await owed()), (True, 1, 0, True, {}))
    eq("склад: коробка пришла с приёмки, коробка — найденная", (await stock("tecom"))["p31"], float(COUNT["tecom"]["p31"] + 2))

    print("\nK. Магазин вернул деньги: недовоз закрыт без бутылки")
    await wipe()
    sid = await add_supply("S30", {"silicon": {"p1": 3, "p75": 2, "p2": 2}, "bbay": {"p1": 2}})
    await scan_n(sid, "silicon", "p1", 3); await scan_n(sid, "silicon", "p2", 1)
    await short_close(sid, "silicon", {"p75": 2, "p2": 1})
    await unhold(sid, "silicon")
    код = sr.OFFICE_CODES["silicon"]
    eq("недовоз района: Hennessy 2 и Stolichnaya 1", await owed(), {("S30", "silicon"): {"p75": (2, 0, 2), "p2": (1, 0, 1)}})
    склад = await stock("silicon")
    r = await refund(sid, "silicon", "p75")
    eq("возврат денег по Hennessy: закрыт весь остаток позиции, у района ещё Stolichnaya",
       (r.get("ok"), r.get("name"), r.get("qty"), r.get("left"), r.get("cleared")), (True, "Hennessy VSOP 1 ltr", 2, 1, False))
    eq("в списке осталась Stolichnaya", await owed(), {("S30", "silicon"): {"p2": (1, 0, 1)}})
    rows, _ = await chk()
    eq("строка чек-листа — только то, что ещё ждём", [(x["s"], x["n"]) for x in rows],
       [(f"{код} · Stolichnaya 1 ltr ×1 · заявка от 10 декабря", 1)])
    t = await task(sid, "silicon")
    eq("вид района: не хватает 1, возврат 2 по Hennessy",
       (t["short_left"], t["short_found"], t["short_refund"], t["short_refunds"]),
       (1, 0, 2, [{"id": "p75", "name": "Hennessy VSOP 1 ltr", "qty": 2}]))
    eq("ответ ручки несёт тот же вид района", (r["task"]["short_refund"], r["task"]["short_left"]), (2, 1))
    eq("склад от возврата не меняется", await stock("silicon"), склад)
    ev = (await supply_log.timeline(sid))["events"][-1]
    eq("хронология: «Магазин вернул деньги» с позицией и количеством", (ev["title"], ev.get("note")), ("Магазин вернул деньги", "Hennessy VSOP 1 ltr · 2"))
    eq("«Докупить на доп. складах» возврат не вычитает — бутылки на полке нет",
       sorted((x["id"], x["gap"]) for x in sr._shortfall(await db.supply_get(sid))["rows"]), [("p2", 1), ("p75", 2)])
    r = await own_scan(sid, "silicon", "p75", "K1")
    eq("бутылку по закрытой возвратом позиции камера недовоза не берёт", (r.get("ok"), r.get("verdict")), (False, "full"))
    r = await new_item("silicon", "p75", "K2")
    eq("«Внести новый товар» по ней — обычный новый товар, мимо заявки", (r.get("new"), r.get("intake"), (await db.qr_get("K2")).get("src")), (True, None, "new"))
    await undo("K2")
    eq("второй раз по той же позиции закрывать нечего", ((await refund(sid, "silicon", "p75")).get("verdict")), "empty")
    eq("позиция без недовоза — отказ", ((await refund(sid, "silicon", "p1")).get("verdict")), "empty")
    eq("открытый район — отказ", ((await refund(sid, "bbay", "p1")).get("verdict")), "empty")
    eq("нет такой заявки — отказ", ((await refund("S-нет", "silicon", "p2")).get("verdict")), "no_supply")
    await db._db.supplies.update_one({"_id": sid}, {"$set": {"tasks.silicon.hold": {
        "who": "Другой", "kind": "senior", "tg": 2, "at": datetime.now(timezone.utc),
        "until": datetime.now(timezone.utc) + timedelta(seconds=30)}}})
    r = await refund(sid, "silicon", "p2")
    eq("кто-то вносит найденную сейчас — отказ с именем", (r.get("ok"), r.get("verdict"), r.get("by")), (False, "busy", "Другой"))
    await unhold(sid, "silicon")
    r = await refund(sid, "silicon", "p2")
    eq("последняя позиция — недовоз района закрыт", (r.get("ok"), r.get("qty"), r.get("left"), r.get("cleared")), (True, 1, 0, True))
    eq("недовоза в списке нет, строка чек-листа ушла", (await owed(), (await chk())[0]), ({}, []))
    t = await task(sid, "silicon")
    eq("вид района: возврат 3 — по двум позициям", (t["short_left"], t["short_refund"], sorted((x["id"], x["qty"]) for x in t["short_refunds"])),
       (0, 3, [("p2", 1), ("p75", 2)]))
    r = await refund(sid, "silicon", "p75", undo=True)
    eq("отмена возврата по Hennessy: недовоз снова открыт на 2",
       (r.get("ok"), r.get("qty"), r.get("left"), await owed()), (True, 2, 2, {("S30", "silicon"): {"p75": (2, 0, 2)}}))
    rows, _ = await chk()
    eq("строка чек-листа вернулась", [x["s"] for x in rows], [f"{код} · Hennessy VSOP 1 ltr ×2 · заявка от 10 декабря"])
    ev = (await supply_log.timeline(sid))["events"][-1]
    eq("хронология: «Возврат денег отменён»", (ev["title"], ev.get("note")), ("Возврат денег отменён", "Hennessy VSOP 1 ltr · 2"))
    eq("отменять второй раз нечего", ((await refund(sid, "silicon", "p75", undo=True)).get("verdict")), "empty")
    r = await own_scan(sid, "silicon", "p75", "K3")
    eq("одну из двух нашли", (r.get("ok"), r.get("got"), r.get("left")), (True, 1, 1))
    await unhold(sid, "silicon")
    r = await refund(sid, "silicon", "p75")
    eq("за вторую магазин вернул деньги: возврат 1, недовоз района закрыт", (r.get("ok"), r.get("qty"), r.get("cleared")), (True, 1, True))
    t = await task(sid, "silicon")
    eq("вид района: внесено 1, возврат 2 (Hennessy 1, Stolichnaya 1)",
       (t["short_left"], t["short_found"], t["short_refund"], sorted((x["id"], x["qty"]) for x in t["short_refunds"])),
       (0, 1, 2, [("p2", 1), ("p75", 1)]))
    r = await own_undo(sid, "silicon", "K3")
    eq("найденную убрали — ждём одну, возврат за вторую на месте", (r.get("ok"), await owed()), (True, {("S30", "silicon"): {"p75": (1, 0, 1)}}))
    x = (await sr.short_open_tasks())[0]
    eq("строка страницы несёт возврат: ждём 1, внесено 0, возврат 1", [(l["id"], l["need"], l["got"], l["left"], l["refund"]) for l in x["lines"]], [("p75", 1, 0, 1, 1)])
    r = await own_scan(sid, "silicon", "p75", "K4")
    eq("её вносят снова — недовоз закрыт", (r.get("ok"), r.get("need"), r.get("got"), r.get("left"), r.get("finished")), (True, 1, 1, 0, True))
    r = await own_scan(sid, "silicon", "p75", "K5")
    eq("вторую камера не берёт: за неё вернули деньги", (r.get("ok"), r.get("verdict")), (False, "full"))
    eq("склад: одна найденная Hennessy", await stock("silicon"), {**склад, "p75": склад["p75"] + 1})
    await wipe()
    sid = await add_supply("S31", {"tecom": {"p31": 2}})
    await scan_n(sid, "tecom", "p31", 2)
    await short_close(sid, "tecom", {"p31": 1})
    await own_scan(sid, "tecom", "p31", "KB1")
    await unhold(sid, "tecom")
    r = await refund(sid, "tecom", "p31")
    eq("пиво: полкоробки внесли, за полкоробки вернули деньги", (r.get("ok"), r.get("qty"), r.get("cleared")), (True, 0.5, True))
    ev = (await supply_log.timeline(sid))["events"][-1]
    eq("в хронологии полкоробки — «0,5»", ev.get("note"), "Heineken 0.33 can · 0,5")
    await wipe()
    sid = await add_supply("S32", {"silicon": {"p1": 3, "p75": 2}})
    await scan_n(sid, "silicon", "p1", 3)
    await short_close(sid, "silicon", {"p75": 2})
    await own_scan(sid, "silicon", "p75", "KR1")
    await unhold(sid, "silicon")
    eq("две руки: пока смотрели на «внесено 0», найденную внесли — возврат по старому числу не проходит",
       await db.supply_short_refund(sid, "silicon", "p75", 2, 0, 0), False)
    r = await refund(sid, "silicon", "p75")
    eq("по свежему числу — проходит на одну", (r.get("ok"), r.get("qty"), r.get("cleared")), (True, 1, True))
    upd = await db.supply_take(sid, "silicon", "p75", 2 - 1, datetime.now(timezone.utc), 1, found_room=2 - 1, refund_is=0)
    eq("две руки: пока смотрели на «возврат 0», деньги вернули — скан по старому числу не проходит", upd, None)
    eq("и ни найденного, ни принятого не прибавилось",
       ((await db.supply_get(sid))["tasks"]["silicon"].get("found"), (await db.supply_get(sid))["items"][1]["got"]["silicon"]), ({"p75": 1}, 1))
    await wipe()
    sid = await add_supply("S33", {"silicon": {"p1": 1, "p75": 2}, "bbay": {"p59": 2}, "tecom": {"p1": 1, "p2": 1}})
    await scan_n(sid, "silicon", "p1", 1)
    await short_close(sid, "silicon", {"p75": 2}, решение=None)
    await sr.task_finish(sid, "silicon", DRV["silicon"], "", False)
    await unhold(sid, "silicon")
    r = await refund(sid, "silicon", "p75")
    eq("отчёт о недовозе ждёт решения — возврат проходит", (r.get("ok"), r.get("qty"), r.get("cleared")), (True, 2, True))
    await sr.short_decide(sid, "silicon", False, "Старший")
    eq("отчёт потом отклонили — недовоз остаётся закрытым", (await owed()).get(("S33", "silicon")), None)
    await sr.short_decide(sid, "silicon", True, "Старший")
    t = await task(sid, "silicon")
    eq("отчёт потом подтвердили — возврат на месте, ждать нечего", ((await owed()).get(("S33", "silicon")), t["short_refund"], t["short_left"]), (None, 2, 0))
    await sr.task_finish(sid, "bbay", "Старший", "", True, True)
    await unhold(sid, "bbay")
    r = await refund(sid, "bbay", "p59")
    eq("район закрыл старший без отчёта — возврат проходит", (r.get("ok"), r.get("qty"), r.get("cleared")), (True, 2, True))
    eq("у открытого района той же заявки закрывать нечего", ((await refund(sid, "tecom", "p2")).get("verdict")), "empty")
    eq("строк недовоза в чек-листе нет", (await chk())[0], [])


УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const D = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const нет = [];
const взять = re => { const m = src.match(re); return m ? m[0] : ''; };
const надо = (re, что) => { const s = взять(re); if(!s) нет.push(что); return s; };
const код = [
  надо(/\nfunction escS\(s\)\{[^\n]*\n/, 'escS'),
  надо(/\nfunction fmtQty\(n\)\{[\s\S]*?\n  return [^\n]*\}\n/, 'fmtQty'),
  надо(/\nconst CK_GO = \{[\s\S]*?\n\};\n/, 'CK_GO'),
  надо(/\nfunction chkGo\(id, i\)\{[\s\S]*?\n\}\n/, 'chkGo'),
  надо(/\nfunction chkShortOpen\(row\)\{[\s\S]*?\n\}\n/, 'chkShortOpen'),
  надо(/\nconst SOP_ST = \{[^\n]*\n/, 'SOP_ST'),
  надо(/\nfunction sopExit\(\)\{[\s\S]*?\n\}\n/, 'sopExit'),
  надо(/\nasync function sopOpen\(sid, district\)\{[\s\S]*?\n\}\n/, 'sopOpen'),
  надо(/\nfunction sopRender\(\)\{[\s\S]*?\n\}\n/, 'sopRender'),
  надо(/\nfunction sopNext\(\)\{[\s\S]*?\n\}\n/, 'sopNext'),
  надо(/\nfunction sopLine\(pid\)\{[\s\S]*?\n\}\n/, 'sopLine'),
  надо(/\nfunction rcvRevOk\(pid, rev\)\{[\s\S]*?\n\}\n/, 'rcvRevOk'),
  надо(/\nfunction rcvAdopt\(t\)\{[\s\S]*?\n\}\n/, 'rcvAdopt'),
  надо(/\nfunction rcvScan\(code\)\{[\s\S]*?\n\}\n/, 'rcvScan'),
  надо(/\nfunction rcvSync\(r, pid\)\{[\s\S]*?\n\}\n/, 'rcvSync'),
  надо(/\nasync function rcvResync\(\)\{[\s\S]*?\n\}\n/, 'rcvResync'),
  надо(/\nfunction xsShort\(d, t\)\{[\s\S]*?\n\}\n/, 'xsShort'),
  надо(/\nasync function sopRefund\(\)\{[\s\S]*?\n\}\n/, 'sopRefund'),
  надо(/\nfunction xsRefund\(d, t\)\{[\s\S]*?\n\}\n/, 'xsRefund'),
  надо(/\nasync function xsRefundUndo\(sid, district\)\{[\s\S]*?\n\}\n/, 'xsRefundUndo'),
].join('\n');
if(нет.length){ console.log(JSON.stringify({error: 'на странице нет: ' + нет.join(', ')})); process.exit(0); }

const el = {}; const узел = id => el[id] || (el[id] = {innerHTML: '', textContent: ''});
const лог = {open: [], toast: [], back: 0, line: [], push: [], fetch: [], head: [], ask: [], pick: [], post: [], sup: []};
const ENV = {
  document: {getElementById: узел, hidden: false},
  _setText: (id, t) => { узел(id).textContent = t; },
  _qrHead: (title, sub, back) => { узел('accTitle').textContent = title; узел('accSub').textContent = sub;
                                   узел('accFoot').innerHTML = ''; лог.head.push(typeof back); ENV.ACC_BACK = back; },
  _toast: m => лог.toast.push(m),
  _meName: () => 'Старший', _rcvMe: () => 'Старший',
  _dayIsoFor: off => D.days[off] || '', _dayName: d => D.dayName[d] || d,
  accOpen: (id, own) => { лог.open.push(id); ENV.ACC_VIEW = id; if(own) own(); },
  accBack: () => { лог.back++; },
  rcvLine: pid => { лог.line.push(pid); },
  rcvFeed: () => {}, qrFlash: () => {}, scanRoll: () => {},
  SCANQ: {push: j => лог.push.push(j)},
  ownerApi: {ownerFetch: async (path, opt) => { лог.fetch.push(path); if(D.fail) throw new Error('сеть');
                                                 if(path.endsWith('/task/short-refund')){
                                                   лог.post.push({path, body: opt.body});
                                                   return JSON.parse(JSON.stringify(D.answer || {ok: true})); }
                                                 return JSON.parse(JSON.stringify(path.endsWith('/short-open') ? D.owed : D.tasks)); }},
  // Окно-вопрос и окно выбора позиции — настоящие открываются в живом DOM (стенд); здесь — ответ по сценарию.
  askChoice: async (...a) => { лог.ask.push(a.slice(0, 4)); return D.ans === undefined ? 'ok' : D.ans; },
  sopPick: async (title, rows) => { лог.pick.push({title, rows}); return D.pick === null ? null : rows[D.pick || 0]; },
  supLoad: async sid => { лог.sup.push(sid); },
};
let page;
try{
  page = new Function('ENV', `
    let CKL = null, CKL_RETURN = false, ACC_VIEW = null, ACC_BACK = null, SOP = null;
    let RCV = null, RCV_LINE = null, RCV_ROWS = [], RCV_HOME = null, RCV_EXIT = null, RCV_RM = false, RREV = {};
    let SUP_D = null, SUP_BUSY = false, SUP_GOTO = ''; const SUP_OPEN = new Set();
    const askChoice = ENV.askChoice, sopPick = ENV.sopPick, supLoad = ENV.supLoad;
    const document = ENV.document, _setText = ENV._setText, _toast = ENV._toast, _meName = ENV._meName, _rcvMe = ENV._rcvMe,
          _dayIsoFor = ENV._dayIsoFor, _dayName = ENV._dayName, rcvLine = ENV.rcvLine, rcvFeed = ENV.rcvFeed,
          qrFlash = ENV.qrFlash, scanRoll = ENV.scanRoll, SCANQ = ENV.SCANQ, ownerApi = ENV.ownerApi;
    const accOpen = (id, own) => { ACC_VIEW = id; ENV.accOpen(id, own); };
    const accBack = () => ENV.accBack();
    const IC = () => '';
    const _qrHead = (a, b, c) => { ACC_BACK = c; ENV._qrHead(a, b, c); };
  ` + код + `
    return {
      go: async (d, i) => { CKL = d; chkGo('short_open', i); await new Promise(r => setTimeout(r, 5)); },
      next: () => sopNext(), rcv: () => RCV, home: () => RCV_HOME, exit: () => RCV_EXIT, sop: () => SOP,
      back: () => { const f = ACC_BACK; if(f) f(); },
      cam: (pid, owed) => { RCV_LINE = (RCV.lines || []).find(l => l.id === pid); if(owed === false) RCV.owed = false; },
      scan: c => rcvScan(c), resync: () => rcvResync(), ret: () => CKL_RETURN,
      xs: t => xsShort({supply_id: 'x'}, t),
      refund: () => sopRefund(),
      xr: (d, t) => xsRefund(d, t),
      xrUndo: async (d, district) => { SUP_D = d; await xsRefundUndo(d.supply_id, district);
                                       return {goto: SUP_GOTO, open: [...SUP_OPEN], busy: SUP_BUSY}; },
    };`)(ENV);
}catch(e){ console.log(JSON.stringify({error: String(e && e.stack || e).slice(0, 500)})); process.exit(0); }

const чисто = s => String(s).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
(async () => {
  const out = {};
  try{
    if(D.only === 'refund'){
      // страница недовоза → «Возврат денег»
      await page.go(D.chk, D.row);
      const mid = узел('accMid').innerHTML, foot = узел('accFoot').innerHTML;
      out.slugs = mid.split('<button class="pk-row need').slice(1).map(r =>
        чисто((r.match(/<span class="pk-slug">([\s\S]*?)<\/span>/) || ['', ''])[1]));
      out.pair = /<div class="qb-wrap"><div class="qb-row">/.test(foot);
      out.buttons = (foot.match(/<button[^>]*>[\s\S]*?<\/button>/g) || []).map(b => [
        чисто(b), (b.match(/class="([^"]*)"/) || ['', ''])[1], (b.match(/onclick="([^"]*)"/) || ['', ''])[1]]);
      лог.fetch.length = 0; лог.toast.length = 0; лог.back = 0;
      await page.refund();
      out.pick = лог.pick.slice(); out.ask = лог.ask.slice(); out.post = лог.post.slice();
      out.toast = лог.toast.slice(); out.back = лог.back; out.sop = !!page.sop();
      out.reload = лог.fetch.filter(p => p.endsWith('/short-open')).length;
      console.log(JSON.stringify(out)); return;
    }
    if(D.only === 'card'){
      // карточка района в поставке: блок возврата денег и его отмена
      out.xr = D.sup.tasks.map(t => чисто(page.xr(D.sup, t)));
      out.btn = D.sup.tasks.map(t => (page.xr(D.sup, t).match(/<button class="([^"]*)" onclick="([^"]*)"/) || ['', '', '']).slice(1));
      const st = await page.xrUndo(D.sup, D.district);
      out.undo = {pick: лог.pick.slice(), ask: лог.ask.slice(), post: лог.post.slice(), toast: лог.toast.slice(), sup: лог.sup.slice(), ...st};
      console.log(JSON.stringify(out)); return;
    }
    if(D.card) out.xs = D.card.map(t => (чисто(page.xs(t)).match(/^[^·]*(?: · [^·]*?)*?(?= [A-Z])/) || [чисто(page.xs(t))])[0]);
    await page.go(D.chk, D.row);
    const mid = узел('accMid').innerHTML, foot = узел('accFoot').innerHTML;
    out.open = лог.open.slice(); out.ret = page.ret();
    out.title = узел('accTitle').textContent; out.sub = узел('accSub').textContent;
    out.from = чисто((mid.match(/<div class="stk-grp2">([\s\S]*?)<\/div>/) || ['', ''])[1]);
    out.rows = mid.split('<button class="pk-row need').slice(1).map(r => ({
      name: чисто((r.match(/<span class="pk-name">([\s\S]*?)<\/span>/) || ['', ''])[1]),
      slug: чисто((r.match(/<span class="pk-slug">([\s\S]*?)<\/span>/) || ['', ''])[1]),
      n: чисто((r.match(/<span class="pk-n dn">([\s\S]*?)<i>/) || ['', ''])[1]),
      cap: чисто((r.match(/<i>([\s\S]*?)<\/i>/) || ['', ''])[1]),
      click: (r.match(/onclick="([^"]*)"/) || ['', ''])[1]}));
    out.foot = чисто(foot); out.footClick = (foot.match(/onclick="([^"]*)"/) || ['', ''])[1];
    out.buttons = (foot.match(/<button/g) || []).length;
    out.headBack = лог.head[0];
    page.next();
    const R = page.rcv() || {};
    out.cam = {line: лог.line.slice(), owed: R.owed, sid: R.supply_id, district: R.district, need: R.need, got: R.got, left: R.left,
               home: typeof page.home(), exit: typeof page.exit()};
    page.cam(лог.line[0]);
    page.scan('CODE-1');
    out.scan = лог.push.map(j => ({path: j.path, found: j.body.found, pid: j.body.product_id, district: j.body.district, rcv: j.rcv}));
    лог.fetch.length = 0;
    await page.resync();
    out.resync = лог.fetch.slice();
    page.cam(лог.line[0], false);
    лог.push.length = 0; page.scan('CODE-2');
    out.scanPlain = лог.push.map(j => ('found' in j.body));
    лог.fetch.length = 0;
    await page.resync();
    out.resyncPlain = лог.fetch.map(p => p.replace(/^.*\/supply\//, ''));
    // со страницы — назад: в чек-лист, камера и страница сброшены
    await page.go(D.chk, D.row);
    page.back();
    out.back = {n: лог.back, sop: page.sop(), rcv: page.rcv(), home: page.home()};
    // строка устарела: недовоз уже внесли
    лог.toast.length = 0; лог.back = 0;
    D.owed = {tasks: []};
    await page.go(D.chk, D.row);
    out.stale = {toast: лог.toast.slice(), back: лог.back, sop: page.sop()};
    // связи нет
    лог.toast.length = 0; лог.back = 0; D.fail = true;
    await page.go(D.chk, D.row);
    out.fail = {toast: лог.toast.slice(), back: лог.back};
  }catch(e){ out.error = String(e && e.stack || e).slice(0, 500); }
  console.log(JSON.stringify(out));
})();
"""


def страница(данные):
    with tempfile.TemporaryDirectory() as tmp:
        js, data = os.path.join(tmp, "page.js"), os.path.join(tmp, "data.json")
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        open(data, "w", encoding="utf-8").write(json.dumps(данные, ensure_ascii=False, default=str))
        r = subprocess.run(["node", js, PAGE, data], capture_output=True, text=True, timeout=90)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stderr or r.stdout or "узел ничего не ответил")[-600:]}


async def page():
    print("\nJ. Страница STAR: строка чек-листа → страница недовоза → камера")
    await wipe()
    sid = await add_supply("S20", {"silicon": {"p1": 3, "p75": 2, "p2": 2}})
    await scan_n(sid, "silicon", "p1", 3); await scan_n(sid, "silicon", "p2", 1)
    await short_close(sid, "silicon", {"p75": 2, "p2": 1})
    await unhold(sid, "silicon")
    rows, d = await chk()
    i = next(k for k, r in enumerate(d["rows"]) if r["id"] == "short_open")
    owed_ = await call(sr.handle_own_short_open, {}, method="GET", query="as=x")
    tasks = await call(sr.handle_own_tasks, {}, method="GET", match={"sid": sid}, query="as=x")
    вчера = (datetime.strptime(DAY, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
    r = страница({"chk": d, "row": i, "owed": owed_, "tasks": tasks,
                  "days": ["2026-12-12", "2026-12-11"], "dayName": {DAY: "10 декабря"}})
    if r.get("error"):
        eq("страница собралась", r["error"], None)
        return
    код, имя = sr.OFFICE_CODES["silicon"], sr.OFFICE_NAMES["silicon"]
    eq("строка чек-листа открывает страницу недовоза, стрелка вернёт в чек-лист", (r["open"], r["ret"], r["headBack"]), (["shortopen"], True, "function"))
    eq("шапка: «Недовоз по заявке» · район · сколько не хватает", (r["title"], r["sub"]), ("Недовоз по заявке", f"{код} {имя} · не хватает 3"))
    eq("откуда: заявка днём, как в строке чек-листа, и кто её принимал", r["from"], f"Заявка от 10 декабря · {DRV['silicon']}")
    for st, слово in (("pending", " · недовоз ждёт решения"), ("no", " · недовоз отклонён"), ("", "")):
        o2 = json.loads(json.dumps(owed_, default=str))
        o2["tasks"][0]["status"] = st
        o2["tasks"][0]["free_order"] = st == ""
        r2 = страница({"chk": d, "row": i, "owed": o2, "tasks": tasks, "days": [], "dayName": {DAY: "10 декабря"}})
        eq(f"откуда при отчёте «{st or 'нет'}»", r2.get("from"),
           "Заявка от 10 декабря" + (" · свободная" if st == "" else "") + f" · {DRV['silicon']}" + слово)
    eq("позиции: что не довезли, сколько внесено, сколько не хватает",
       [(x["name"], x["slug"], x["n"], x["cap"]) for x in r["rows"]],
       [("Hennessy VSOP 1 ltr", "внесено 0 из 2", "2", "Не хватает"), ("Stolichnaya 1 ltr", "внесено 0 из 1", "1", "Не хватает")])
    eq("строка позиции открывает камеру на ней", [x["click"] for x in r["rows"]], ["sopLine('p75')", "sopLine('p2')"])
    eq("внизу пара кнопок: «Возврат денег» и «Сканировать»", (r["foot"], r["buttons"]), ("Возврат денег Сканировать", 2))
    eq("«Сканировать» — камера приёмки на первой позиции, задача в числах недовоза",
       (r["cam"]["line"], r["cam"]["owed"], r["cam"]["sid"], r["cam"]["district"], r["cam"]["need"], r["cam"]["got"], r["cam"]["left"]),
       (["p75"], True, "S20", "silicon", 3, 0, 3))
    eq("из камеры — назад на страницу, с последней бутылкой — в чек-лист", (r["cam"]["home"], r["cam"]["exit"]), ("function", "function"))
    eq("скан уходит в ту же заявку с пометкой недовоза", r["scan"],
       [{"path": "/api/owner/supply/S20/task/scan", "found": True, "pid": "p75", "district": "silicon", "rcv": True}])
    eq("сверка чисел камеры недовоза — по ручке недовоза", r["resync"], ["/api/owner/supply/short-open"])
    eq("обычная приёмка: скан без пометки, сверка по задаче района", (r["scanPlain"], r["resyncPlain"]), ([False], ["S20/tasks"]))
    eq("стрелка со страницы — в чек-лист, камера и страница сброшены", r["back"], {"n": 1, "sop": None, "rcv": None, "home": None})
    eq("недовоз уже внесли — «Недовоз внесён» и обратно в чек-лист", r["stale"], {"toast": ["Недовоз внесён"], "back": 1, "sop": None})
    eq("связи нет — «Не удалось загрузить», страница на месте", r["fail"], {"toast": ["Не удалось загрузить"], "back": 0})
    # Ответ настоящего скана камеры ложится в строку страницы: числа недовоза
    a = await own_scan(sid, "silicon", "p75", "J1")
    eq("ответ сервера на такой скан — в числах недовоза позиции", (a.get("need"), a.get("got"), a.get("left"), a.get("finished")), (2, 1, 1, False))
    owed_ = await call(sr.handle_own_short_open, {}, method="GET", query="as=x")
    tasks2 = await call(sr.handle_own_tasks, {}, method="GET", match={"sid": sid}, query="as=x")
    карта = [next(t for t in x["tasks"] if t["district"] == "silicon") for x in (tasks, tasks2)]
    r = страница({"chk": d, "row": i, "owed": owed_, "tasks": tasks, "card": карта,
                  "days": [DAY, вчера], "dayName": {DAY: "10 декабря"}})
    eq("карточка района в поставке: отчёт о недовозе как был, после находки — «внесено 1»", r.get("xs"),
       ["Недовоз подтверждён · Старший · 3", "Недовоз подтверждён · Старший · 3 · внесено 1"])
    eq("после скана страница: внесено 1 из 2, не хватает 2 по району; заявка — днём, и когда она сегодняшняя",
       (r.get("sub"), [(x["name"], x["slug"], x["n"]) for x in r.get("rows", [])], r.get("from", "").split(" · ")[0]),
       (f"{код} {имя} · не хватает 2", [("Hennessy VSOP 1 ltr", "внесено 1 из 2", "1"), ("Stolichnaya 1 ltr", "внесено 0 из 1", "1")], "Заявка от 10 декабря"))

    print("\nL. Страница STAR: «Возврат денег» на странице недовоза и отмена в карточке района")
    await wipe()
    sid = await add_supply("S40", {"silicon": {"p1": 3, "p75": 2, "p2": 2}})
    await scan_n(sid, "silicon", "p1", 3); await scan_n(sid, "silicon", "p2", 1)
    await short_close(sid, "silicon", {"p75": 2, "p2": 1})
    await unhold(sid, "silicon")
    rows, d = await chk()
    i = next(k for k, x in enumerate(d["rows"]) if x["id"] == "short_open")
    owed_ = await call(sr.handle_own_short_open, {}, method="GET", query="as=x")
    общее = {"chk": d, "row": i, "owed": owed_, "tasks": {}, "days": [], "dayName": {DAY: "10 декабря"}, "only": "refund"}
    r = страница({**общее, "pick": 1, "answer": {"ok": True, "cleared": False}})
    if r.get("error"):
        eq("страница собралась", r["error"], None)
        return
    eq("подвал: пара в одном ряду — тихая «Возврат денег» и главная «Сканировать»", (r["pair"], r["buttons"]),
       (True, [["Возврат денег", "qb quiet", "sopRefund()"], ["Сканировать", "qb", "sopNext()"]]))
    eq("позиций две — сначала выбор: позиции с тем, что ещё не внесено", r["pick"],
       [{"title": "Магазин вернул деньги", "rows": [{"id": "p75", "name": "Hennessy VSOP 1 ltr", "qty": 2},
                                                   {"id": "p2", "name": "Stolichnaya 1 ltr", "qty": 1}]}])
    eq("потом вопрос: позиция · сколько · район", r["ask"],
       [["Магазин вернул деньги?", f"Stolichnaya 1 ltr · 1 · {код} {имя}", "Подтвердить", "Назад"]])
    eq("решение уходит в заявку: район, позиция, кто", r["post"],
       [{"path": "/api/owner/supply/S40/task/short-refund", "body": {"district": "silicon", "product_id": "p2", "as": "Старший"}}])
    eq("у района ещё недовоз — «Возврат денег подтверждён», страница перечитана и на месте",
       (r["toast"], r["reload"], r["back"], r["sop"]), (["Возврат денег подтверждён"], 1, 0, True))
    r = страница({**общее, "pick": 0, "answer": {"ok": True, "cleared": True}})
    eq("недовоз района кончился — обратно в чек-лист", (r["toast"], r["back"], r["sop"], r["post"][0]["body"]["product_id"]),
       (["Возврат денег подтверждён"], 1, False, "p75"))
    r = страница({**общее, "pick": 0, "ans": "no"})
    eq("«Назад» в вопросе — ничего не ушло", (r["post"], r["toast"], r["back"]), ([], [], 0))
    r = страница({**общее, "pick": None})
    eq("«Назад» в выборе позиции — вопроса нет, ничего не ушло", (r["ask"], r["post"]), ([], []))
    r = страница({**общее, "pick": 0, "answer": {"ok": False, "verdict": "busy", "by": "Другой"}})
    eq("кто-то вносит сейчас — его имя, страница перечитана", (r["toast"], r["reload"], r["back"]), (["Другой вносит сейчас"], 1, 0))
    r = страница({**общее, "pick": 0, "answer": {"ok": False, "verdict": "moved"}})
    eq("сервер отказал — «Не удалось», страница перечитана", (r["toast"], r["reload"]), (["Не удалось"], 1))
    один = json.loads(json.dumps(owed_, default=str))
    один["tasks"][0]["lines"] = [l for l in один["tasks"][0]["lines"] if l["id"] == "p75"]
    r = страница({**общее, "owed": один, "answer": {"ok": True, "cleared": True}})
    eq("позиция одна — выбора нет, сразу вопрос", (r["pick"], r["ask"]),
       ([], [["Магазин вернул деньги?", f"Hennessy VSOP 1 ltr · 2 · {код} {имя}", "Подтвердить", "Назад"]]))
    # настоящий возврат, потом найденную убрали: строка страницы несёт «возврат денег»
    await own_scan(sid, "silicon", "p75", "L1")
    await unhold(sid, "silicon")
    a = await refund(sid, "silicon", "p75")
    eq("настоящая ручка: за вторую Hennessy вернули деньги", (a.get("ok"), a.get("qty"), a.get("cleared")), (True, 1, False))
    await own_undo(sid, "silicon", "L1")
    owed2 = await call(sr.handle_own_short_open, {}, method="GET", query="as=x")
    r = страница({**общее, "owed": owed2, "pick": None})
    eq("подписи строк: у позиции с возвратом — «возврат денег 1»", sorted(r["slugs"]),
       sorted(["внесено 0 из 1 · возврат денег 1", "внесено 0 из 1"]))
    await refund(sid, "silicon", "p2")
    tasks = await call(sr.handle_own_tasks, {}, method="GET", match={"sid": sid}, query="as=x")
    r = страница({"only": "card", "sup": {"supply_id": sid, "tasks": tasks["tasks"]}, "district": "silicon", "pick": 1,
                  "answer": {"ok": True}, "chk": d, "row": i, "owed": owed2, "tasks": {}, "days": [], "dayName": {}})
    if r.get("error"):
        eq("карточка собралась", r["error"], None)
        return
    eq("карточка района: блок «Магазин вернул деньги» — сколько всего и по позициям, одна кнопка отмены", (r["xr"], r["btn"]),
       (["Магазин вернул деньги · 2 Hennessy VSOP 1 ltr 1 Stolichnaya 1 ltr 1 Отменить возврат денег"],
        [["rt-take alt", f"xsRefundUndo('{sid}','silicon')"]]))
    eq("отмена: позиций две — выбор, вопрос, запрос с undo, карточка перечитана на этом районе", r["undo"],
       {"pick": [{"title": "Отменить возврат денег", "rows": [{"id": "p75", "name": "Hennessy VSOP 1 ltr", "qty": 1},
                                                              {"id": "p2", "name": "Stolichnaya 1 ltr", "qty": 1}]}],
        "ask": [["Отменить возврат денег?", f"Stolichnaya 1 ltr · 1 · {код} {имя}", "Отменить возврат", "Назад"]],
        "post": [{"path": f"/api/owner/supply/{sid}/task/short-refund",
                  "body": {"district": "silicon", "product_id": "p2", "undo": True, "as": "Старший"}}],
        "toast": ["Возврат денег отменён"], "sup": [sid], "goto": "d:silicon", "open": ["silicon"], "busy": False})
    без = [t for t in tasks["tasks"]]
    await refund(sid, "silicon", "p2", undo=True); await refund(sid, "silicon", "p75", undo=True)
    tasks = await call(sr.handle_own_tasks, {}, method="GET", match={"sid": sid}, query="as=x")
    r = страница({"only": "card", "sup": {"supply_id": sid, "tasks": tasks["tasks"]}, "district": "silicon",
                  "chk": d, "row": i, "owed": owed2, "tasks": {}, "days": [], "dayName": {}})
    eq("возвратов нет — блока нет, отмена ничего не шлёт", (r["xr"], r["undo"]["post"], r["undo"]["ask"]), ([""], [], []))


async def main():
    client = name = None
    if REAL:
        import time, motor.motor_asyncio
        uri = os.getenv("MONGO_URI", "")
        name = f"ambar_fuzz_{int(time.time())}"
        assert uri and name != "ambar" and name.startswith("ambar_fuzz_")
        opts = {"serverSelectionTimeoutMS": 8000}
        if uri.startswith("mongodb+srv://") or "tls=true" in uri or "ssl=true" in uri:
            import certifi
            opts["tlsCAFile"] = certifi.where()
        client = motor.motor_asyncio.AsyncIOMotorClient(uri, **opts)
        db._db = client[name]
        assert db._db.name == name
        print(f"настоящая монга, временная база {name}")
    else:
        db._db = AsyncMongoMockClient()["ambar_short_open"]
        db.supply_take, db.supply_untake = _take, _untake
    cat = SR._catalog()
    SR._biz_day = lambda *a, **k: DAY
    import pay_notify, owner_auth, backdate
    async def _say(*a, **k): return []
    async def _tell(*a, **k): return 1
    pay_notify.tell_safe = _tell
    orr.notify_owners = _say
    orr.notify_owners_force = _say
    orr.notify_owners_photo = _say
    backdate.notify = _say
    owner_auth.install_alerter(None)
    try:
        await _run(cat)
    finally:
        if REAL:
            await client.drop_database(name)
            print(f"временная база {name} стёрта")


async def _run(cat):
    for o in COUNT:
        await db.save_stock_count(o, "2026-12-09", {
            "district": o, "day": "2026-12-09", "counted_at": T0.isoformat(), "first_time": False,
            "counted_by": 0, "lines": [{"id": pid, "name": NAMES[pid], "price": 100,
                                         "unit": SR._unit(cat[pid]), "actual": q, "counted": True}
                                        for pid, q in COUNT[o].items()]})
    await server()
    if REAL:
        print("\nJ. Страница STAR — в режиме --real не проверяется")
    else:
        await page()
    print()
    if FAIL:
        print(f"ПРОВАЛЕНО {len(FAIL)}:")
        for f in FAIL:
            print("   ·", f)
        sys.exit(1)
    print("все проверки прошли")


if __name__ == "__main__":
    asyncio.run(main())
