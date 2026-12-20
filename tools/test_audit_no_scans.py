"""Пустой заход ревизии не завершается (владелец, 6 дек 2026, B3: заход
завершили через 25 секунд после начала без единого скана — пересчёт лёг
нулями, склад района четыре минуты показывал ноль, решение по недостаче
списало 368 бут на 85 600 AED; «на остатке числится ноль бутылок, а когда
запускаешь ревизию, ждёт какие-то бутылки»).

  • ни одного скана при непустой кодовой полке — 409 no_scans: пересчёта нет,
    склад как был, ревизия идёт;
  • один скан — завершается как обычно, склад = что увидела камера;
  • по учёту на районе пусто (числится 0) — пустой заход завершается: ноль
    сходится с нулём;
  • водитель — тот же отказ через driver_audit.handle_finish (ok: false).

mongomock + настоящий stock_routes.

    python3 tools/test_audit_no_scans.py
"""
import asyncio, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.WARNING)
from datetime import datetime, timezone, timedelta                 # noqa: E402
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402
import db, stock_routes as sr                                      # noqa: E402

FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

РАЙОН = sorted(sr.OFFICE_IDS)[0]
ДЕНЬ = sr._biz_day()
ПОЗ = "p1"


async def склад():
    sr.base_drop()
    b = (await sr._district_base(ДЕНЬ)).get(РАЙОН) or {}
    return float((b.get("have_exact") or {}).get(ПОЗ) or 0)


async def подготовить(имя: str, бутылок: int):
    """Пересчёт пять дней назад на `бутылок`, столько же кодов на полке,
    ревизия сегодня начата, сканов нет."""
    db._db = AsyncMongoMockClient()[имя]
    sr.base_drop()
    t0 = datetime.now(timezone.utc) - timedelta(days=5)
    await db._db.stock_counts.insert_one({
        "district": РАЙОН, "day": t0.date().isoformat(), "counted_at": t0.isoformat(),
        "lines": [{"id": ПОЗ, "actual": бутылок}]})
    for i in range(бутылок):
        await db._db.qr_codes.insert_one({
            "_id": f"c{i}", "status": "active", "product_id": ПОЗ, "district": РАЙОН,
            "qty": 1, "label": f"abs#{i:04d}", "at": t0 + timedelta(hours=i), "origin": РАЙОН})
    await db.audit_set(РАЙОН, ДЕНЬ, {"started_at": datetime.now(timezone.utc).isoformat(),
                                     "started_by": 1, "started_by_name": "STAR"})


async def скан(код: str):
    await db._db.audit_scans.insert_one({
        "district": РАЙОН, "day": ДЕНЬ, "code": код, "product_id": ПОЗ,
        "qty": 1, "verdict": "ok", "at": datetime.now(timezone.utc)})


async def main():
    print("── пустой заход при непустой полке ────────────────────────────")
    await подготовить("ambar_no_scans_1", 5)
    eq("числится 5", await склад(), 5.0)
    st, r = await sr.audit_finish(РАЙОН, ДЕНЬ, 1, "STAR")
    eq("отказ no_scans, ревизия идёт", (st, r.get("error"), (r.get("audit") or {}).get("state")),
       (409, "no_scans", "running"))
    eq("пересчёта за день нет", await db._db.stock_counts.count_documents({"district": РАЙОН, "day": ДЕНЬ}), 0)
    eq("склад как был", await склад(), 5.0)
    a = await db.audit_get(РАЙОН, ДЕНЬ)
    eq("ни завершения, ни недостачи", ("finished_at" in a, "short" in a), (False, False))

    print("── один скан — завершается ────────────────────────────────────")
    await скан("c0")
    st, r = await sr.audit_finish(РАЙОН, ДЕНЬ, 1, "STAR")
    a = r.get("audit") or {}
    eq("завершена, ждёт решения", (st, a.get("state"), (a.get("short") or {}).get("qty")), (200, "pending", 4))
    eq("склад = что увидела камера", await склад(), 1.0)

    print("── по учёту пусто — пустой заход завершается ──────────────────")
    await подготовить("ambar_no_scans_2", 0)
    st, r = await sr.audit_finish(РАЙОН, ДЕНЬ, 1, "STAR")
    eq("числится 0, сканов 0 — закрыта сразу", (st, (r.get("audit") or {}).get("state")), (200, "closed"))

    print("── водитель — тот же отказ ────────────────────────────────────")
    import driver_audit as DA
    await подготовить("ambar_no_scans_3", 3)
    async def водитель(ручка):
        req = make_mocked_request("POST", "/api/driver/audit")
        req._read_bytes = json.dumps({"note": ""}).encode()
        req["driver"] = {"name": "Тест-водитель", "district": РАЙОН}
        req["tg"] = {"id": 101}
        return json.loads((await ручка(req)).text)
    eq("своей ревизии не начинал — завершать нечего, ревизия старшего не в счёт",
       (await водитель(DA.handle_finish)).get("error"), "not_started")
    eq("начал свою", (await водитель(DA.handle_start))["audit"]["state"], "running")
    body = await водитель(DA.handle_finish)
    eq("ok: false, no_scans, ревизия идёт", (body.get("ok"), body.get("error"), body["audit"]["state"]), (False, "no_scans", "running"))
    eq("пересчёта нет и у водителя", await db._db.stock_counts.count_documents({"district": РАЙОН, "day": ДЕНЬ}), 0)
    eq("склад как был", await склад(), 3.0)

    print(("\nПРОВАЛЫ: " + ", ".join(FAIL)) if FAIL else "\nвсё сошлось")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
