"""Каждая новая ревизия — новая запись, а не переделка прежней (владелец,
7 дек 2026, на окно «Начать новую ревизию? Решения по прежней откатятся, её
сканы уйдут в архив — счёт начнётся с нуля»: «зачем мне высвечивается что все
решения откатятся … мне надо чтобы каждая новая ревизия была новой ревизией а
не переделкой старой … решение принятое по самой последней ревизии — самое
актуальное, ровно до тех пор пока не будет принято решение по новой ревизии …
после того как закончили какую-то ревизию, там была недостача, должно быть так
что программа всё равно помнит эти коды, на случай если на следующей ревизии
эту бутылку всё-таки найдут … пусть пишет как излишки, что когда-то этот товар
числился на складе, но при последней ревизии найден не был, и добавляется всё
обратно на склад»).

С 6 дек «Новая ревизия» в те же сутки была той же записью с нуля: пересчёт
прежней стирался, списания недостачи и переезды излишка откатывались. Теперь:
  • прежняя остаётся как есть — снимок, сканы, отчёт, решение по недостаче;
  • новая лежит на своём ключе (день с номером), считает полку против того,
    что склад числит сейчас: снимок прежней плюс всё, что было после;
  • бутылка, которой прежняя не нашла, а новая увидела, — излишек с подписью
    «числилась, на ревизии такого-то не найдена», с новым снимком она снова в
    остатке; код при недостаче из реестра не уходит;
  • списание новой ложится на день без номера, переезд тем же днём после
    второго снимка склад видит;
  • отмена новой возвращает экран к прежней, её номер занимают заново;
  • «Возобновить» — только последнюю ревизию района;
  • идущую, прошлых суток, чужой район — отказ.

mongomock + настоящий stock_routes.

    python3 tools/test_audit_restart.py
"""
import asyncio, json, os, sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                  # noqa: E402
import db, stock_routes as SR, driver_audit as DA                  # noqa: E402
import owner_routes, pay_notify, backdate                          # noqa: E402
from config_offices import OFFICE_CODES                            # noqa: E402

U = timezone.utc
DAY = "2026-11-15"
K2, K3 = DAY + ".02", DAY + ".03"
O, O2 = sorted(OFFICE_CODES)[:2]
NAMES = {"p1": "Absolut 1 ltr", "p2": "Stolichnaya 1 ltr"}
FAIL = []
OLD = None


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


def now():
    return datetime.now(U)


async def tick():
    await asyncio.sleep(0.02)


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


async def reg(code, pid, at=None, district=O):
    await db._db.qr_codes.insert_one({
        "_id": code, "status": "active", "product_id": pid, "product_name": NAMES[pid],
        "district": district, "origin": district, "at": at or now(), "src": "intake", "qty": 1,
        "label": code})
    SR.base_drop()


async def count(o, day, at, lines: dict):
    cat = SR._catalog()
    await db.save_stock_count(o, day, {
        "district": o, "day": day, "counted_at": at.isoformat(), "first_time": False,
        "counted_by": 0, "lines": [{"id": pid, "name": NAMES[pid], "price": 100,
                                     "unit": SR._unit(cat[pid]), "actual": q, "counted": True}
                                    for pid, q in lines.items()]})
    SR.base_drop()


async def stock(o, pid):
    SR.base_drop()
    have = ((await SR._district_base(DAY)).get(o) or {}).get("have_exact") or {}
    return float(have.get(pid, 0))


async def base(own: dict):
    """Прошлый снимок 9 дней назад у обоих районов; коды заводятся отдельно."""
    global OLD
    for c in ("qr_codes", "qr_found", "qr_locks", "stock_counts", "stock_audits", "audit_scans",
              "audit_scans_dropped", "orders", "writeoffs", "stock_transfers", "supplies"):
        await db._db[c].delete_many({})
    OLD = now() - timedelta(days=9)
    await count(O, "2026-11-04", OLD + timedelta(hours=1), own)
    await count(O2, "2026-11-04", OLD + timedelta(hours=1), {p: 0 for p in own})


async def see(day, *codes):
    for c in codes:
        await SR.audit_scan(O, day, c, 1, "Старший", "")
        await tick()


async def finish(day):
    st, rep = await SR.audit_finish(O, day, 1, "Старший"); assert st == 200, (st, rep)
    return rep


async def snap(pid, day):
    return next((l["actual"] for l in (await db.get_stock_count(O, day) or {}).get("lines") or []
                 if l["id"] == pid), None)


def ln(rep_or_sheet, pid):
    r = next((r for r in rep_or_sheet.get("rows") or [] if r["id"] == pid), None)
    return r and (r["expected"], r["actual"], r["diff"])


async def restart(district=O, day=DAY):
    return await call(SR.handle_audit_restart, {"district": district, "day": day, "as": "STAR"})


async def main():
    db._db = AsyncMongoMockClient()["ambar_audit_restart"]
    d = db._db
    async def _say(*a, **k): return []
    async def _tell(*a, **k): return 1
    pay_notify.tell_safe = _tell
    owner_routes.notify_owners = _say
    owner_routes.notify_owners_force = _say
    backdate.notify = _say
    SR._biz_day = lambda *a, **k: DAY

    print("A. Первая ревизия: недостача решена")
    await base({"p1": 3, "p2": 2})
    for c in ("A1", "A2", "A3"): await reg(c, "p1", OLD)
    for c in ("S1", "S2"): await reg(c, "p2", OLD)
    st, _ = await SR.audit_start(O, DAY, 1, "Старший"); await tick()
    await see(DAY, "A1", "S1", "S2")                    # A2 и A3 не нашли
    rep = await finish(DAY)
    eq("первая: недостача Absolut 2, снимок 1, склад 1",
       ([(l["id"], l["qty"]) for l in (rep["audit"]["short"] or {}).get("lines") or []], await snap("p1", DAY), await stock(O, "p1")),
       ([("p1", 2)], 1, 1.0))
    st, r = await call(SR.handle_audit_short, {"district": O, "day": DAY, "blame": False, "as": "Старший"})
    eq("первая закрыта, списание недостачи одно", (r["audit"]["state"], await d.writeoffs.count_documents({})), ("closed", 1))
    eq("коды пропавших из реестра не ушли: обе за районом, активны",
       [((await db.qr_get(c)) or {}).get("status") for c in ("A2", "A3")], ["active", "active"])

    print("── отказы ─────────────────────────────────────────────────────")
    st, r = await restart("нет-такого")
    eq("чужой район — 400", (st, r.get("error")), (400, "unknown_district"))
    st, r = await restart(O, "2026-11-04")
    eq("прошлые сутки — 409", (st, r.get("error")), (409, "not_today"))

    print("B. Новая ревизия — новая запись, прежняя не тронута")
    st, r = await restart()
    eq("ответ: идёт, свой ключ, прежняя названа", (st, r.get("ok"), r.get("day"), r.get("prev"), (r.get("audit") or {}).get("state")),
       (200, True, K2, DAY, "running"))
    a1 = await db.audit_get(O, DAY)
    eq("прежняя как была: закрыта, решение на месте (было: откат)",
       (SR._audit_view(a1)["state"], bool((a1.get("short") or {}).get("resolved_at")), len((a1.get("short") or {}).get("writeoffs") or []),
        "restarts" in a1), ("closed", True, 1, False))
    eq("списание прежней не снято (было: 0)", await d.writeoffs.count_documents({}), 1)
    eq("снимок прежней на месте (было: стёрт), её сканы под её ключом (было: в архив)",
       (await snap("p1", DAY), await d.audit_scans.count_documents({"district": O, "day": DAY}),
        await d.audit_scans_dropped.count_documents({})), (1, 3, 0))
    eq("текущая ревизия района — новая", (await SR.audit_now(O), (await db.audits_by_day(DAY))[O]["day"]), (K2, K2))
    st, sheet = await call(SR.handle_audit_sheet, None, f"district={O}")
    eq("лист без дня — новая: идёт, сканов нет, числится по снимку прежней (Absolut 1, Stolichnaya 2)",
       (sheet["day"], sheet["audit"]["state"], sheet["scan"].get("total"), ln(sheet, "p1"), ln(sheet, "p2")),
       (K2, "running", 0, (1, 0, 1), (2, 0, 2)))
    eq("склад от начала новой не изменился", (await stock(O, "p1"), await stock(O, "p2")), (1.0, 2.0))
    st, r = await restart()
    eq("идёт — второй раз не начать", (st, r.get("error")), (409, "not_finished"))
    st, r = await SR.audit_start(O, await SR.audit_now(O), 1, "STAR")
    eq("«Начать» при идущей — она же", (st, (r.get("audit") or {}).get("state")), (200, "running"))

    print("C. Бутылку из прошлой недостачи нашли — излишек, обратно на склад")
    await see(K2, "A1", "A2", "S1")                     # A2 нашлась; S2 теперь нет
    st, sheet = await call(SR.handle_audit_sheet, None, f"district={O}&day={K2}")
    eq("лист: Absolut числится 1, лежит 2 (+1); Stolichnaya не хватает 1", (ln(sheet, "p1"), ln(sheet, "p2")), ((1, 2, -1), (2, 1, 1)))
    rep = await finish(K2)
    over = (rep["audit"]["over"] or {}).get("lines") or []
    eq("излишек: Absolut 1 — числилась, прежняя ревизия не нашла; код назван, не «новый»",
       [(l["id"], l["qty"], l.get("back"), l.get("back_date"), [(c["code"], c["verdict"]) for c in l["codes"]]) for l in over],
       [("p1", 1, 1, SR.audit_date(a1), [("A2", "back")])])
    eq("кодов «не в реестре» нет", rep["audit"]["alien"], 0)
    eq("снимок новой: Absolut 2 — бутылка снова в остатке; снимок прежней цел",
       (await snap("p1", K2), await stock(O, "p1"), await snap("p1", DAY)), (2, 2.0, 1))
    eq("недостача новой — только новое: Stolichnaya 1",
       [(l["id"], l["qty"]) for l in (rep["audit"]["short"] or {}).get("lines") or []], [("p2", 1)])
    st, r = await call(SR.handle_audit_short, {"district": O, "day": K2, "blame": False, "as": "Старший"})
    w = await d.writeoffs.find_one({"audit_day": K2})
    eq("списание новой: день без номера, ревизия — её ключ; списание прежней на месте",
       (w.get("day"), w.get("item"), w.get("qty"), await d.writeoffs.count_documents({})), (DAY, "p2", 1, 2))
    st, r = await call(SR.handle_audit_over, {"district": O, "day": K2, "as": "Старший"})
    eq("излишек внесён: ревизия закрыта, перевозить нечего, склад тот же",
       (r["audit"]["state"], (r["audit"]["over"] or {}).get("moved"), await stock(O, "p1")), ("closed", 0, 2.0))
    st, hist = await call(SR.handle_audits, None, "limit=20")
    eq("в истории обе ревизии района, свежая первой",
       [x["day"] for x in hist["audits"] if x["district"] == O and x["day"].startswith(DAY)], [K2, DAY])

    print("D. Переезд тем же днём после второго снимка склад видит")
    await tick()
    await db.add_stock_transfer({"day": DAY, "from": O, "to": O2, "product_id": "p1", "qty": 1.0,
                                 "src": "hand", "by": 1, "by_kind": "owner", "at": now().isoformat()})
    eq("увезли 1 Absolut: здесь 1, у соседа 1", (await stock(O, "p1"), await stock(O2, "p1")), (1.0, 1.0))
    await d.stock_transfers.delete_many({})

    print("E. «Возобновить» — только последнюю")
    st, r = await SR.audit_reopen(O, DAY, "STAR")
    eq("прежнюю — отказ", (st, r.get("error")), (409, "not_last"))
    eq("прежняя цела", (SR._audit_view(await db.audit_get(O, DAY))["state"], await snap("p1", DAY)), ("closed", 1))
    st, r = await SR.audit_reopen(O, K2, "STAR")
    eq("последнюю — можно: её решения сняты, её снимок стёрт, склад снова от прежней",
       (st, (r.get("undone") or {}).get("writeoffs"), await snap("p1", K2), await stock(O, "p1"), await d.writeoffs.count_documents({})),
       (200, 1, None, 1.0, 1))
    rep = await finish(K2)
    eq("завершили снова: тот же итог", (await snap("p1", K2), [(l["id"], l.get("back")) for l in (rep["audit"]["over"] or {}).get("lines") or []]),
       (2, [("p1", 1)]))

    print("F. Третья ревизия и отмена новой")
    st, r = await restart(O, K2)
    eq("после второй — третья", (st, r.get("day")), (200, K3))
    await see(K3, "A1")
    st, r = await SR.audit_cancel(O, K3, 1, "STAR")
    eq("отменили третью: текущая снова вторая, она ждёт решения",
       (st, await SR.audit_now(O), SR._audit_view(await db.audit_get(O, await SR.audit_now(O)))["state"]), (200, K2, "pending"))
    st, r = await restart()
    eq("новая после отмены занимает тот же номер, сканов отменённой под ним нет",
       (st, r.get("day"), await d.audit_scans.count_documents({"district": O, "day": K3}),
        await d.audit_scans_dropped.count_documents({"district": O, "day": K3})), (200, K3, 0, 1))

    print("G. У водителя района ревизия своя, к ревизиям старшего она не относится")
    class Rq(dict):
        query = {}
    eq("район и ключ водителя: свой номер, а не текущая старшего", await DA._where(Rq(driver={"district": O})),
       (O, f"{DAY}.d01", {}))
    Rq.query = {"day": K3}
    eq("и по ключу старшего он попадает в свою", (await DA._where(Rq(driver={"district": O})))[1], f"{DAY}.d01")

    print(("\nПРОВАЛЫ: " + ", ".join(FAIL)) if FAIL else "\nвсё сошлось")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
