"""Сумма дня района в «Сборе выручки» — ровно сумма «Сдал» его водителей.

Владелец, 8 дек 2026, со снимками за 5 декабря: «вот два водителя, у них
написано 2000, 2750 — то есть сдать должны 4750. а почему тогда пишет сдать
4700?»; «это же простое а+б / есть с — общая сумма. она из двух водителей,
один сдал а, другой б». В бою было два расхождения:
  • заказы шли в район, где их приняли, а «Сдал» — по водителю: двое из
    района X отвезли заказы района Y на 100 и 150, водитель района Z — заказ
    X на 200; у X вышло 4 700 при «Сдал» 2 000 + 2 750;
  • у дня стояла выручка без чая, а «Сдал» — обе пачки: у Z разница ещё и
    на чай.
Здесь такой же день на выдуманных людях и деньгах: деньги за заказ — в районе того, кто
его отвёз; у дня — сумма обеих пачек; выручка дня в целом не меняется;
«Сдали по факту» сверяется с суммой дня.
Район водителя — только тот, за которым он закреплён в программе (владелец,
8 дек 2026: «расходы и питание водителя и вобще учет смены считаются ТОЛЬКО за
тем районом куда его закрепили программно»): уехавший — там же; кого в реестре
нет, тому район не подбирается. Без базы (mongomock)."""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MONGO_URI", ""); os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging
logging.disable(logging.CRITICAL)
from mongomock_motor import AsyncMongoMockClient
import db, cash_math as cm, cash_driver, owner_routes as own, config_staff as staff
from config_offices import OFFICE_IDS

FAIL = []
def eq(name, got, want):
    ok = got == want
    print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)

D = "2026-12-05"
X, Y, Z = OFFICE_IDS[3], OFFICE_IDS[2], OFFICE_IDS[1]
TEA = next(iter(cm.tea_rates()))            # «чайная» бутылка каталога — 50 AED
ROSTER = [{"name": "Тест-икс 1", "district": X, "operator": "Тест-оп X"},
          {"name": "Тест-икс 2", "district": X, "operator": "Тест-оп X"},
          {"name": "Тест-игрек", "district": Y, "operator": "Тест-оп Y"},
          {"name": "Тест-зет 1", "district": Z, "operator": "Тест-оп Z"},
          {"name": "Тест-зет 2", "district": Z, "operator": "Тест-оп Z"}]
staff.all_drivers = lambda: list(ROSTER)
staff.is_away = lambda n: False


def order(i, drv, oid, total, tea=0):
    return {"order_id": i, "status": "delivered", "total": total, "tip": 0, "payment_method": "cash",
            "office_id": oid, "driver": drv, "day": D,
            "items": [{"id": TEA, "qty": tea}] if tea else []}


ORDERS = [order("1", "Тест-икс 1", X, 2000), order("2", "Тест-икс 1", Y, 100),
          order("3", "Тест-икс 2", X, 1500), order("4", "Тест-икс 2", X, 1200), order("5", "Тест-икс 2", Y, 150),
          order("6", "Тест-зет 1", X, 200), order("7", "Тест-зет 1", Z, 4350, tea=4),
          order("8", "Тест-зет 2", Z, 2600, tea=1), order("9", "Тест-зет 2", Z, 1500)]


def ex(i, amount, kind, status="approved", pay="cash"):
    return {"id": i, "amount": amount, "kind": kind, "status": status, "pay": pay}


async def main():
    db._db = AsyncMongoMockClient()["ambar_district_sum"]
    await db._db.driver_days.insert_many([
        {"day": D, "driver": "Тест-икс 1", "working": True,
         "extras": [ex("a", 20, "other"), ex("b", 135, "fuel", pay="card")]},
        {"day": D, "driver": "Тест-икс 2", "working": True, "extras": [ex("c", 20, "other")]},
        {"day": D, "driver": "Тест-зет 1", "working": True, "extras": []},
        {"day": D, "driver": "Тест-зет 2", "working": True, "extras": [ex("d", 40, "wash"), ex("e", 85, "fuel")]}])

    print("── 5 декабря: у района — сумма «Сдал» его водителей ───────────")
    a = await own._cash_amounts(D, ORDERS)
    rows = await cash_driver.rows(D, ORDERS)
    сдал = lambda oid: [r["cash_app"] for r in rows.get(oid) or []]
    eq("X: водители сдали 2 000 и 2 750", sorted(сдал(X)), [2000, 2750])
    eq("X: у дня 4 750 = 2 000 + 2 750 (было 4 700)", a[X]["hand"], 4750)
    eq("Z: водители сдали 4 470 и 3 895", sorted(сдал(Z)), [3895, 4470])
    eq("Z: у дня 8 365 = 4 470 + 3 895, с чаем 250", (a[Z]["hand"], a[Z]["tips"]), (8365, 250))
    eq("Y: свои водители не работали — получать нечего", (a[Y]["empty"], сдал(Y)), (True, []))
    eq("у каждого района сумма дня = сумма «Сдал»",
       [oid for oid in OFFICE_IDS if a[oid]["hand"] != sum(сдал(oid))], [])
    eq("X: 5 заказов — чужие, что отвезли его водители, тоже", a[X]["orders"], 5)
    # Выручка дня в целом та же: деньги переехали между районами, не появились.
    by_office = 4700 + 7915 + 250                     # как считалось по району заказа
    eq("выручка дня в целом не изменилась", sum(a[o]["net"] for o in OFFICE_IDS), by_office)

    print("── расход ждёт решения: и у дня, и у водителя вычтен ─────────")
    await db.add_driver_expense(D, "Тест-икс 1", ex("f", 60, "wash", status="pending"))
    a = await own._cash_amounts(D, ORDERS)
    rows = await cash_driver.rows(D, ORDERS)
    eq("X: 1 940 + 2 750 = 4 690", (sorted(сдал(X)), a[X]["hand"]), ([1940, 2750], 4690))
    eq("выручка (без ждущего) та же", a[X]["net"], 4750)

    print("── «Сдали по факту» сверяется с суммой дня ──────────────────")
    f = await own._cash_fact(D, X, a[X]["hand"], {D: {f"cashfact:{X}": {"fact": 4690}}})
    eq("вписали 4 690 — сошлось", (f["fact"], ((await db.checklist_get(D)) or {}).get(f"cashfact:{X}", {}).get("gap")),
       (4690, 0))
    await own._cash_fact(D, X, a[X]["hand"], {D: {f"cashfact:{X}": {"fact": 4640}}})
    eq("вписали 4 640 — остаток 50", ((await db.checklist_get(D)) or {}).get(f"cashfact:{X}", {}).get("gap"), -50)

    print("── заказ без водителя — в своём районе, как раньше ────────────")
    a = await own._cash_amounts(D, ORDERS + [order("10", "", Y, 300)])
    eq("Y: 300 без водителя", (a[Y]["cash"], a[Y]["hand"]), (300, 300))

    print("── уехавший, который в этот день возил, — там, где закреплён ──")
    staff.is_away = lambda n: n == "Тест-икс 2"
    a = await own._cash_amounts(D, ORDERS)
    rows = await cash_driver.rows(D, ORDERS)
    eq("X: его строка и деньги на месте (1 940 + 2 750)", (sorted(сдал(X)), a[X]["hand"]), ([1940, 2750], 4690))
    eq("X: его расход 20 — у X", a[X]["spend"], 80 + 20 + 80 + 20)
    staff.is_away = lambda n: False

    print("── не закреплён ни за каким районом (нет в реестре) ──────────")
    NEW = "Тест-новичок"
    a0 = await own._cash_amounts(D, ORDERS)
    await db._db.driver_days.insert_one({"day": D, "driver": NEW, "working": True, "extras": [ex("g", 30, "other")]})
    more = ORDERS + [order("11", NEW, Y, 300), order("12", NEW, Z, 250)]
    a = await own._cash_amounts(D, more)
    rows = await cash_driver.rows(D, more)
    его = lambda oid: next(((r["cash_app"], r["orders"]) for r in rows.get(oid) or [] if r["name"] == NEW), None)
    eq("строка в районе каждого его заказа, только с этим заказом, без питания и расхода",
       (его(Y), его(Z), его(X)), ((300, 1), (250, 1), None))
    eq("его заказы — в своих районах", (a[Y]["hand"], a[Z]["hand"]), (300, 8365 + 250))
    eq("его питание 80 и расход 30 — ни в одном районе",
       [a[o]["spend"] - a0[o]["spend"] for o in OFFICE_IDS], [0] * len(OFFICE_IDS))
    eq("у каждого района сумма дня = сумма «Сдал»",
       [oid for oid in OFFICE_IDS if a[oid]["hand"] != sum(сдал(oid))], [])


asyncio.run(main())
print("ИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
sys.exit(1 if FAIL else 0)
