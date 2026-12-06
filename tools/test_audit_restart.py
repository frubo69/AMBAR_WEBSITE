"""Новая ревизия вместо завершённой в те же сутки (владелец, 6 дек 2026, B3:
ревизию завершили на 200 из 367,5 и закрыли недостачей без виновного —
«сделай так, чтобы я смог провести на силиконе ревизию; почему мне пишет
«Возобновить ревизию» — я новую начать хочу»).

Ревизия района одна на учётные сутки, поэтому «новая» — та же запись с нуля:
  • всё, что завершённая записала, откатывается: списания недостачи (с
    удержанием — водителю «удержание снято»), пересчёт склада, переезды
    излишка;
  • сканы — в архив, под районом пусто; наклейки, внесённые на ревизии,
    остаются в счёте, как при «Возобновить» (освобождённая шла приходом и
    ложилась в новый пересчёт лишней бутылкой «без кода»);
  • переезд излишка возвращается только свой — записанный этой ревизией;
  • ревизия снова идёт, начата заново, прежняя — в restarts;
  • идущую, прошлых суток, чужой район — отказ.

mongomock + настоящий stock_routes.

    python3 tools/test_audit_restart.py
"""
import asyncio, inspect, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.WARNING)
from datetime import datetime, timezone                            # noqa: E402
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402
import db, stock_routes as sr                                      # noqa: E402

FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

СКАЗАНО = []
async def _tell(doc): СКАЗАНО.append(doc)
sr._writeoff_comp_tell = _tell
РАЙОН, СОСЕД = sorted(sr.OFFICE_IDS)[:2]
СЕГОДНЯ = sr._biz_day()


def raw(h):
    while True:
        cl = inspect.getclosurevars(h).nonlocals
        nxt = cl.get("handler") or cl.get("fn") or cl.get("func")
        if not nxt:
            return h
        h = nxt


async def restart(district, day):
    req = make_mocked_request("POST", "/x")
    req._read_bytes = json.dumps({"district": district, "day": day, "as": "STAR"}).encode()
    req["owner_id"] = 1
    r = await raw(sr.handle_audit_restart)(req)
    return r.status, json.loads(r.text)


async def main():
    db._db = AsyncMongoMockClient()["ambar_audit_restart"]
    d = db._db
    t0 = "2026-12-06T14:09:04+00:00"
    # завершённая и закрытая ревизия: недостача решена (одно списание с удержанием,
    # одно без), излишек внесён переездом, пересчёт записан, 3 скана, наклейка на ревизии
    await d.writeoffs.insert_many([
        {"_id": "w1", "district": РАЙОН, "kind": "недостача", "src": "audit", "qty": 1,
         "comp": {"amount": 200, "who": "Тест-водитель 1", "split": [{"who": "Тест-водитель 1", "amount": 200}]}},
        {"_id": "w2", "district": РАЙОН, "kind": "недостача", "src": "audit", "qty": 2}])
    await db.audit_set(РАЙОН, СЕГОДНЯ, {
        "started_at": t0, "started_by": 7, "started_by_name": "Тест-старший",
        "finished_at": "2026-12-06T15:25:43+00:00", "finished_by": 7, "finished_by_name": "Тест-старший",
        "closed_at": "2026-12-06T15:31:38+00:00", "alien": 0, "lines": [{"id": "p1"}],
        "short": {"qty": 3, "aed": 600, "resolved_at": "2026-12-06T15:31:38+00:00", "writeoffs": ["w1", "w2"]},
        "over": {"qty": 1, "resolved_at": "2026-12-06T15:26:07+00:00",
                 "lines": [{"id": "p2", "codes": [{"code": "c-over", "verdict": "other"}]}]},
        "result": {"expected": 367.5, "actual": 200.0, "short_qty": 168.5}})
    await d.stock_counts.insert_one({"district": РАЙОН, "day": СЕГОДНЯ, "audit_finished_at": "x", "rows": []})
    for i in range(3):
        await d.audit_scans.insert_one({"_id": f"{РАЙОН}:{СЕГОДНЯ}:c{i}", "district": РАЙОН, "day": СЕГОДНЯ,
                                        "code": f"c{i}", "verdict": "ok", "qty": 1.0, "product_id": "p1"})
    await d.qr_codes.insert_one({"_id": "c-found", "status": "active", "district": РАЙОН,
                                 "found": {"district": РАЙОН, "day": СЕГОДНЯ}})
    # излишек внесён: c-over переехал с соседнего района сюда переездом этой ревизии
    t_over = "2026-12-06T15:25:42+00:00"
    tid = await db.add_stock_transfer({"day": СЕГОДНЯ, "from": СОСЕД, "to": РАЙОН, "product_id": "p2",
                                       "qty": 1.0, "src": "qr", "code": "c-over", "by": 7,
                                       "by_kind": "owner", "audit": СЕГОДНЯ, "at": t_over})
    await d.qr_codes.insert_one({"_id": "c-over", "status": "active", "district": РАЙОН, "product_id": "p2",
                                 "moves": [{"from": СОСЕД, "to": РАЙОН, "at": t_over, "by": 7, "transfer": tid}]})

    print("── отказы ─────────────────────────────────────────────────────")
    st, r = await restart("нет-такого", СЕГОДНЯ)
    eq("чужой район — 400", (st, r.get("error")), (400, "unknown_district"))
    st, r = await restart(РАЙОН, "2026-11-25")
    eq("прошлые сутки — 409", (st, r.get("error")), (409, "not_today"))

    print("── новая ревизия вместо закрытой ──────────────────────────────")
    st, r = await restart(РАЙОН, СЕГОДНЯ)
    eq("ответ", (st, r.get("ok"), r.get("archived"), r.get("undone")),
       (200, True, 3, {"writeoffs": 2, "moves": 1, "restored": 0}))
    eq("списания недостачи сняты", await d.writeoffs.count_documents({}), 0)
    eq("водителю — «удержание снято», без суммы", [(x.get("by"), x.get("comp")) for x in СКАЗАНО],
       [("Тест-водитель 1", {})])
    eq("переезд излишка вернули: бутылка у соседа, в книге переезда нет",
       ((await d.qr_codes.find_one({"_id": "c-over"}))["district"], await d.stock_transfers.count_documents({})),
       (СОСЕД, 0))
    eq("пересчёт склада стёрт", await d.stock_counts.count_documents({"district": РАЙОН, "day": СЕГОДНЯ}), 0)
    eq("под районом сканов нет", await d.audit_scans.count_documents({"district": РАЙОН, "day": СЕГОДНЯ}), 0)
    eq("сканы целы — в архиве", await d.audit_scans_dropped.count_documents({"district": РАЙОН, "day": СЕГОДНЯ}), 3)
    eq("наклейка с ревизии остаётся в счёте, как при «Возобновить»",
       "found" in (await d.qr_codes.find_one({"_id": "c-found"})), True)
    a = await db.audit_get(РАЙОН, СЕГОДНЯ)
    v = sr._audit_view(a)
    eq("ревизия идёт, начата заново, итогов нет",
       (v["state"], a.get("started_at") != t0, a.get("started_by_name"), v["short"], v["over"], v["result"],
        "finished_at" in a, "closed_at" in a, "lines" in a),
       ("running", True, "STAR", None, None, None, False, False, False))
    пр = (a.get("restarts") or [{}])[-1]
    eq("прежняя — в restarts", (len(a.get("restarts") or []), пр.get("started_at"), пр.get("finished_by_name"),
                                (пр.get("result") or {}).get("actual"), пр.get("scans"), пр.get("writeoffs"), пр.get("restarted_by_name")),
       (1, t0, "Тест-старший", 200.0, 3, 2, "STAR"))

    print("── идущую заново не начать ────────────────────────────────────")
    st, r = await restart(РАЙОН, СЕГОДНЯ)
    eq("идёт — 409", (st, r.get("error"), (r.get("audit") or {}).get("state")), (409, "not_finished", "running"))
    код, отв = await sr.audit_start(РАЙОН, СЕГОДНЯ, 1, "STAR")
    eq("«Начать» после неё — та же идущая ревизия", (код, (отв.get("audit") or {}).get("state")), (200, "running"))

    print("── вторая завершённая — снова можно, история копится ──────────")
    await db.audit_set(РАЙОН, СЕГОДНЯ, {"finished_at": "2026-12-06T17:00:00+00:00", "finished_by_name": "STAR",
                                       "result": {"actual": 366.0}})
    st, r = await restart(РАЙОН, СЕГОДНЯ)
    a = await db.audit_get(РАЙОН, СЕГОДНЯ)
    eq("вторая новая", (st, len(a.get("restarts") or []), (a["restarts"][-1].get("result") or {}).get("actual")),
       (200, 2, 366.0))

    print(("\nПРОВАЛЫ: " + ", ".join(FAIL)) if FAIL else "\nвсё сошлось")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
