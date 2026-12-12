"""Остаток крипты по отчёту кошелька при старте учёта позже отчёта (9 дек 2026).

Владелец перенёс расходы РП− на 6 дек и начал учёт с 8 дек (стопки на конец
7-го по пересчёту). Отчёт кошелька был раньше — на 1 дек. Книга крипты
отсекала записи «до учёта» и в остатке по отчёту: расходы криптой 6 дек
переставали из него вычитаться, кошелёк и свободная крипта вырастали на их
сумму, и свободную предложило бы в РП+.

  • всё потраченное криптой после отчёта вычитается из его остатка, даже если
    это было раньше дня старта учёта;
  • потраченное до отчёта уже сидит в его остатке — второй раз не вычитается;
  • счёт РП криптой — с открытия дня старта (rp_cr_open), расходы до старта
    его не трогают: они уже в открытии;
  • с 12 дек 2026 крипта по заказам с дня старта вся и сразу числится за РП
    (tools/test_crypto_orders_pool.py): «свободной крипты» больше нет, от
    отчёта карман РП не зависит; по отчёту — только «на кошельке».

    python3 tools/test_crypto_report_start.py
"""
import asyncio, os, sys
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from mongomock_motor import AsyncMongoMockClient                  # noqa: E402
import db, fin_start, crypto_book as cb, wallet_ledger            # noqa: E402

FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

def utc(день, час=12):
    return datetime.strptime(день, "%Y-%m-%d").replace(hour=час, tzinfo=timezone.utc)

ОТЧЁТ = {"aed": 1000.0, "ts": int(utc("2026-12-01").timestamp() * 1000), "day": "2026-12-01"}

async def main():
    db._db = AsyncMongoMockClient()["ambar_crypto_report_start"]
    async def _rb(for_book=False): return dict(ОТЧЁТ)
    wallet_ledger.report_balance = _rb
    await db.setting_set(cb.KEY, {"start_ts": int(utc("2026-11-01").timestamp() * 1000), "open_aed": 0, "rate": 3.5})
    await fin_start.set_day("2026-12-08", "т")
    await db.fin_month_set("2026-12", {"rp_cr_open": 700})
    for eid, день, сумма in (("до отчёта", "2026-11-30", 50), ("6 дек", "2026-12-06", 300), ("8 дек", "2026-12-08", 100)):
        await db._db.fin_entries.insert_one({"_id": eid, "day": день, "book": "rp", "pay": "crypto",
                                             "amount": сумма, "at": utc(день)})

    for oid, день, сумма in (("до старта", "2026-12-06", 900), ("8 дек", "2026-12-08", 250)):
        await db._db.orders.insert_one({"order_id": oid, "timestamp": f"{день}T12:00:00", "status": "delivered", "total": сумма,
                                        "tip": 0, "office_id": "jvc", "payment_method": "crypto", "paid": True})

    print("Учёт с 8 дек, отчёт на 1 дек, расход криптой 6 дек")
    s = await cb.state()
    eq("остаток — по отчёту", (s["src"], s["start_day"]), ("report", "2026-12-08"))
    eq("кошелёк: 1000 по отчёту − 300 (6 дек) − 100 (8 дек)", s["wallet"], 600.0)
    eq("из отчёта вычтено и то, что до старта", s["report"]["spent_after"], 400.0)
    eq("счёт РП: 700 на утро 8 дек + 250 по заказам 8 дек − 100 расходом 8 дек", (s["open_rp"], s["orders"], s["rp"]), (700.0, 250.0, 850.0))
    eq("заказ до старта и расходы до старта карман РП не двигают; «свободной крипты» в книге нет",
       (s["orders_days"], s["by_day"], "free" in s, "free_fact" in s), ({"2026-12-08": 250.0}, {"2026-12-08": 850.0}, False, False))
    eq("карман ЧП пуст; на кошельке против карманов — 600 − 850", (s["np"], s["book"], s["diff"]), (0.0, 850.0, -250.0))

    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + ', '.join(FAIL)}")
    sys.exit(1 if FAIL else 0)

asyncio.run(main())
