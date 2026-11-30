"""История норм и прайса: «Склад» → плитки «Нормы» и «Прайс» → «История»
(владелец, 30 ноя 2026: «в обеих из них так же историю, типа как историю
изменения нормы и прайса закупок»).

  A. Норма: запись «что было → что стало, кто»; серия нажатий по одной клетке
     за минуты — одна запись; вернулись к исходному — записи нет; другой
     человек или давняя запись — отдельная.
  B. «Вернуть расчёт»: запись с числом расчёта; поставил и вернул в одно окно —
     ничего; без ручной нормы — ничего.
  C. Закупочная цена: рукой, снятая правка, принятая цена магазина.
  D. Прайс продажи: handle_catalog_update пишет прайс, цену приложения —
     только если прислана одна.
  E. Ручка истории: счёт за дни, списки, засев из ручных норм и цен один раз.

    python3 tools/test_stock_changes.py
"""
import asyncio, json, os, sys, shutil, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
import db, stock_routes as stk, stock_value as sv, owner_routes as orr   # noqa: E402
FAIL = []
WHO = "Тест-старший"


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)


async def call(h, method, body=None, path="/x", match=None):
    req = make_mocked_request(method, path, match_info=match or {})
    req["owner_id"] = 1; req["owner_user"] = {"id": 1}
    async def js(): return body or {}
    req.json = js
    while hasattr(h, "__wrapped__"): h = h.__wrapped__
    res = await h(req)
    return res.status, json.loads(res.body)


async def rows(kind=""):
    out = await db.stock_changes(kind)
    return [(r.get("how"), r.get("old"), r.get("new"), r.get("by"), r.get("n")) for r in out]


async def age(minutes):
    """Последней записи — minutes минут: окно склейки позади."""
    r = await db._db.stock_changes.find_one({}, sort=[("at", -1)])
    await db._db.stock_changes.update_one({"_id": r["_id"]}, {"$set": {
        "at": datetime.now(timezone.utc) - timedelta(minutes=minutes)}})


async def clean():
    await db._db.stock_changes.delete_many({})
    await db._db.stock_norms.delete_many({})
    await db._db.cost_prices.delete_many({})
    await db._db.app_settings.delete_many({})
    sv._COST["at"] = 0.0; sv._COST["map"] = {}


async def main():
    db._db = AsyncMongoMockClient()["stock_changes"]
    sv._sheet_cost = lambda: {}                      # прайс с листа — не в этом тесте
    cat = stk._catalog()
    pid, pid2 = list(cat)[0], list(cat)[1]
    d1, d2 = stk.OFFICE_IDS[0], stk.OFFICE_IDS[1]

    print("A. Норма")
    await clean()
    st, r = await call(stk.handle_set_norm, "POST", {"district": d1, "product_id": pid, "norm": 12, "was": 10, "as": WHO})
    eq("12 вместо расчёта 10 — запись 10 → 12", (st, await rows("norm")), (200, [("hand", 10, 12, WHO, 1)]))
    await call(stk.handle_set_norm, "POST", {"district": d1, "product_id": pid, "norm": 14, "as": WHO})
    eq("ещё нажатие — та же запись, 10 → 14, два нажатия", await rows("norm"), [("hand", 10, 14, WHO, 2)])
    await call(stk.handle_set_norm, "POST", {"district": d1, "product_id": pid, "norm": 10, "as": WHO})
    eq("вернулись к 10 — записи нет", await rows("norm"), [])
    await call(stk.handle_set_norm, "POST", {"district": d1, "product_id": pid, "norm": 12, "was": 10, "as": WHO})
    await call(stk.handle_set_norm, "POST", {"district": d1, "product_id": pid, "norm": 13, "as": "Тест-второй"})
    eq("другой человек — своя запись (ручная 12 → 13)", await rows("norm"),
       [("hand", 12, 13, "Тест-второй", 1), ("hand", 10, 12, WHO, 1)])
    await call(stk.handle_set_norm, "POST", {"district": d2, "product_id": pid, "norm": 5, "was": 4, "as": WHO})
    eq("другой район — своя запись", (await rows("norm"))[0], ("hand", 4, 5, WHO, 1))
    await db._db.stock_changes.delete_many({})
    await call(stk.handle_set_norm, "POST", {"district": d1, "product_id": pid, "norm": 20, "as": WHO})
    await age(11)
    await call(stk.handle_set_norm, "POST", {"district": d1, "product_id": pid, "norm": 22, "as": WHO})
    eq("через 11 минут — новая запись от ручной 20", await rows("norm"), [("hand", 20, 22, WHO, 1), ("hand", 13, 20, WHO, 1)])
    await call(stk.handle_set_norm, "POST", {"district": d1, "product_id": pid, "norm": 22, "as": WHO})
    eq("то же число ещё раз — ничего нового", len(await rows("norm")), 2)
    st, r = await call(stk.handle_set_norm, "POST", {"district": d1, "product_id": pid, "norm": 3, "was": "мусор", "as": WHO})
    eq("was-мусор не ломает запись: старое — ручная 22", (st, (await rows("norm"))[0]), (200, ("hand", 20, 3, WHO, 2)))

    print("\nB. Вернуть расчёт")
    await clean()
    await call(stk.handle_set_norm, "POST", {"district": d1, "product_id": pid, "norm": 12, "was": 10, "as": WHO})
    await call(stk.handle_norm_reset, "POST", {"district": d1, "product_id": pid, "to": 10, "as": WHO})
    eq("поставил 12 и сразу вернул расчёт 10 — записи нет", await rows("norm"), [])
    await call(stk.handle_set_norm, "POST", {"district": d1, "product_id": pid, "norm": 12, "was": 10, "as": WHO})
    await age(11)
    await call(stk.handle_norm_reset, "POST", {"district": d1, "product_id": pid, "to": 11, "as": WHO})
    eq("давняя ручная 12 → расчёт 11: запись reset", await rows("norm"), [("reset", 12, 11, WHO, 1), ("hand", 10, 12, WHO, 1)])
    await call(stk.handle_norm_reset, "POST", {"district": d1, "product_id": pid, "to": 11, "as": WHO})
    eq("ручной нормы уже нет — повторный reset ничего не пишет", len(await rows("norm")), 2)
    await call(stk.handle_set_norm, "POST", {"district": d1, "product_id": pid2, "norm": 7, "was": 6, "as": WHO})
    await age(11)
    await call(stk.handle_norm_reset, "POST", {"district": d1, "product_id": pid2, "as": WHO})
    eq("reset без числа — «расчёт» (new пустой)", (await rows("norm"))[0], ("reset", 7, None, WHO, 1))

    print("\nC. Закупочная цена")
    await clean()
    st, r = await call(sv.handle_cost_set, "POST", {"id": pid, "price": 40, "as": WHO})
    eq("цены не было → 40 рукой", (st, r.get("cost"), await rows("price")), (200, 40, [("hand", None, 40, WHO, 1)]))
    await call(sv.handle_cost_set, "POST", {"id": pid, "price": 45, "as": WHO})
    eq("поправил через минуту — та же запись, → 45", await rows("price"), [("hand", None, 45, WHO, 2)])
    await age(11)
    st, r = await call(sv.handle_cost_set, "POST", {"id": pid, "price": 0, "as": WHO})
    eq("правку сняли, другой цены нет — запись 45 → пусто (reset)", (st, r.get("cost"), (await rows("price"))[0]),
       (200, None, ("reset", 45, None, WHO, 1)))
    await sv.price_proposals_add([{"id": pid2, "name": cat[pid2].get("name", ""), "ours": None, "theirs": 50, "unit": 1}])
    st, r = await call(sv.handle_proposal, "POST", {"id": pid2, "accept": True, "as": WHO})
    eq("приняли цену магазина 50 — запись file", (st, (await rows("price"))[0]), (200, ("file", None, 50, WHO, 1)))
    eq("в счёте норм этого нет", await rows("norm"), [])

    print("\nD. Прайс продажи")
    await clean()
    tmp = Path(tempfile.mkdtemp()) / "catalog.json"
    cat_file = orr.CATALOG_FILE
    shutil.copy(cat_file, tmp)
    orr.CATALOG_FILE = tmp
    было = int(next(p for p in json.loads(tmp.read_text()) if p.get("id") == pid).get("price_full") or 0)
    st, r = await call(orr.handle_catalog_update, "POST", {"price_full": было + 10, "as": WHO},
                       path=f"/api/owner/catalog/{pid}", match={"product_id": pid})
    eq("прайс +10 — запись price_full", (st, await rows("price")), (200, [("hand", было, было + 10, WHO, 1)]))
    r0 = (await db.stock_changes("price"))[0]
    eq("поле и единица записаны", (r0.get("field"), r0.get("kind"), r0.get("district")), ("price_full", "price", ""))
    st, r = await call(orr.handle_catalog_update, "POST", {"price_full": было + 20, "price": было + 20, "as": WHO},
                       path=f"/api/owner/catalog/{pid}", match={"product_id": pid})
    eq("прайс и цена приложения вместе — одна запись, прайс", await rows("price"), [("hand", было, было + 20, WHO, 2)])
    st, r = await call(orr.handle_catalog_update, "POST", {"price": было + 20},
                       path=f"/api/owner/catalog/{pid}", match={"product_id": pid})
    eq("цена приложения та же, что уже стоит — записи нет", len(await rows("price")), 1)
    st, r = await call(orr.handle_catalog_update, "POST", {"stock": False},
                       path=f"/api/owner/catalog/{pid}", match={"product_id": pid})
    eq("наличие без цен — в историю прайса не идёт", (st, len(await rows("price"))), (200, 1))
    eq("каталог репозитория не тронут", int(next(p for p in json.loads(Path(stk.__file__).parent.joinpath("catalog.json").read_text())
                                                if p.get("id") == pid).get("price_full") or 0), было)
    orr.CATALOG_FILE = cat_file                      # каталог обратно — иначе E видит пустой
    shutil.rmtree(tmp.parent, ignore_errors=True)

    print("\nE. Ручка истории и засев")
    await clean()
    five = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()
    await db._db.stock_norms.insert_one({"district": d1, "product_id": pid, "norm": 7, "by": 1, "at": five})
    await db._db.cost_prices.insert_one({"_id": pid2, "price": 33, "by_name": WHO, "at": datetime.now(timezone.utc) - timedelta(days=2)})
    st, r = await call(stk.handle_changes, "GET", path="/api/owner/stock/changes?days=30")
    eq("счёт за 30 дней — по одной норме и цене из засева", (st, r), (200, {"days": 30, "norm": 1, "price": 1}))
    st, r = await call(stk.handle_changes, "GET", path="/api/owner/stock/changes?kind=norm&days=30")
    c = r["changes"][0]
    eq("норма из засева: 7 вручную, район с кодом, дата пять дней назад",
       (c["new"], c["old"], c["how"], c["district"], c["district_code"] == stk.OFFICE_CODES.get(d1, ""), c["at"][:10]),
       (7, None, "hand", d1, True, five[:10]))
    st, r = await call(stk.handle_changes, "GET", path="/api/owner/stock/changes?kind=price&days=30")
    c = r["changes"][0]
    eq("цена из засева: 33 рукой, кто записан", (c["new"], c["kind"], c["by"], c["name"] == cat[pid2].get("name", "")), (33, "cost", WHO, True))
    st, r = await call(stk.handle_changes, "GET", path="/api/owner/stock/changes?days=30")
    eq("второй раз засев не повторяется", r, {"days": 30, "norm": 1, "price": 1})
    st, r = await call(stk.handle_changes, "GET", path="/api/owner/stock/changes?days=1")
    eq("за сутки — ничего", r, {"days": 1, "norm": 0, "price": 0})
    st, r = await call(stk.handle_changes, "GET", path="/api/owner/stock/changes?kind=norm&days=abc&limit=zz")
    eq("мусор в days/limit — значения по умолчанию", (st, r["days"], len(r["changes"])), (200, 30, 1))
    await call(stk.handle_set_norm, "POST", {"district": d1, "product_id": pid, "norm": 9, "as": WHO})
    st, r = await call(stk.handle_changes, "GET", path="/api/owner/stock/changes?kind=norm&days=30")
    eq("новая правка сверху: ручная 7 → 9, n=1", [(x["old"], x["new"], x["n"]) for x in r["changes"]], [(7, 9, 1), (None, 7, 1)])

    print("\nИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
