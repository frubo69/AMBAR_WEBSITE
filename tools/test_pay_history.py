"""История денег человека для карточки в «Зарплатах» (владелец, 6 дек 2026:
«нажимая на человека там было именно отображение общей информации / из чего
сложилась его текущая зарплата / должна быть общая история его премий штрафов
всех удержаний и тд»).

Ручка GET /api/owner/finance/book/pay/history?name=&month= отдаёт одной лентой
за все месяцы, свежие сверху:
  • премии (и за стаж), штрафы, удержания, авансы, долги — только его;
  • удержание по списанию — из самого списания, как в ведомости;
  • отменённое — с пометкой, в счёт не идёт (due 0, left 0);
  • выплаты зарплаты — все месяцы, с месяцем, за который платили;
  • аванс — одной строкой удержания, его расход фонда второй раз не идёт;
  • график по месяцу на экране: снимается / осталось / с какого месяца;
  • без имени и с кривым месяцем — 400.

mongomock + настоящий finance_routes.

    python3 tools/test_pay_history.py
"""
import asyncio, inspect, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.WARNING)
from datetime import datetime, timezone                            # noqa: E402
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402
import db, finance_routes as fr                                    # noqa: E402

FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)


def raw(h):
    while True:
        cl = inspect.getclosurevars(h).nonlocals
        nxt = cl.get("handler") or cl.get("fn") or cl.get("func")
        if not nxt:
            return h
        h = nxt


async def history(**q):
    req = make_mocked_request("GET", "/x?" + "&".join(f"{k}={v}" for k, v in q.items()))
    req["owner_id"] = 1
    r = await raw(fr.handle_pay_history)(req)
    return r.status, json.loads(r.text)


ИМЯ, ЧУЖОЙ = "Тест-водитель 1", "Тест-водитель 2"


async def main():
    db._db = AsyncMongoMockClient()["ambar_pay_history"]
    d = db._db
    t = lambda day, hm="12:00": datetime.fromisoformat(f"{day}T{hm}:00+04:00")
    await d.fin_pay_items.insert_many([
        {"_id": "f1", "name": ИМЯ, "kind": "fine", "amount": 1000, "per_month": 500, "from": "2026-12",
         "day": "2026-11-30", "reason": "Превышение скорости · 31 – 50 км/ч", "at": t("2026-11-30")},
        {"_id": "b1", "name": ИМЯ, "kind": "bonus", "amount": 1000, "per_month": 0, "from": "2026-07",
         "day": "2026-07-29", "reason": "Премия за стаж · полгода", "tenure": 1, "at": t("2026-07-29")},
        {"_id": "a1", "name": ИМЯ, "kind": "advance", "mode": "ahead", "amount": 1500, "per_month": 0,
         "from": "2027-01", "day": "2026-12-04", "note": "на билет", "entry": "e-adv", "at": t("2026-12-04")},
        {"_id": "h1", "name": ИМЯ, "kind": "hold", "amount": 300, "per_month": 0, "from": "2026-11",
         "day": "2026-11-20", "note": "ошибся в сверке", "at": t("2026-11-20"),
         "cancelled_at": t("2026-11-21"), "cancelled_by": "Тест-старший"},
        {"_id": "x1", "name": ЧУЖОЙ, "kind": "fine", "amount": 200, "per_month": 0, "from": "2026-12",
         "day": "2026-12-02", "reason": "Неправильная парковка", "at": t("2026-12-02")},
    ])
    await d.writeoffs.insert_one({"_id": "w1", "day": "2026-12-03", "kind": "бой", "name": "Absolut 1 ltr", "qty": 1,
                                  "at": t("2026-12-03"), "comp": {"who": ИМЯ, "amount": 62, "by_name": "Тест-старший",
                                                                  "at": t("2026-12-03", "13:00").isoformat()}})
    await d.fin_entries.insert_many([
        {"_id": "e-nov", "book": "rp", "kind": "salary", "who": ИМЯ, "amount": 3500, "day": "2026-12-01",
         "pay_month": "2026-11", "comment": "", "at": t("2026-12-01", "10:00")},
        {"_id": "e-dec", "book": "rp", "kind": "salary", "who": ИМЯ, "amount": 2000, "day": "2026-12-05",
         "pay_month": "2026-12", "comment": "часть", "pay": "crypto", "at": t("2026-12-05")},
        {"_id": "e-adv", "book": "rp", "kind": "advance", "who": ИМЯ, "amount": 1500, "day": "2026-12-04",
         "at": t("2026-12-04")},
        {"_id": "e-x", "book": "rp", "kind": "salary", "who": ЧУЖОЙ, "amount": 900, "day": "2026-12-05",
         "pay_month": "2026-12", "at": t("2026-12-05")},
    ])

    print("── отказы ─────────────────────────────────────────────────────")
    eq("без имени — 400", (await history(month="2026-12"))[0], 400)
    eq("кривой месяц — 400", (await history(name=ИМЯ, month="2026-13"))[0], 400)

    print("── лента декабря ──────────────────────────────────────────────")
    st, r = await history(name=ИМЯ, month="2026-12")
    rows = r.get("rows") or []
    eq("ответ", (st, r.get("name"), r.get("month")), (200, ИМЯ, "2026-12"))
    eq("только его, свежие сверху, аванс одной строкой",
       [(x["type"], x["id"]) for x in rows],
       [("pay", "e-dec"), ("item", "a1"), ("item", "wo:w1:0"), ("pay", "e-nov"), ("item", "f1"), ("item", "h1"), ("item", "b1")])
    by = {x["id"]: x for x in rows}
    eq("штраф по частям: снимается 500, останется 500",
       (by["f1"]["t"], by["f1"]["due"], by["f1"]["left"], by["f1"]["done"], by["f1"]["start"]), ("Штраф", 500, 500, False, "2026-12"))
    eq("аванс наперёд: вид словами, с января, в декабре не снимается",
       (by["a1"]["t"], by["a1"]["start"], by["a1"]["due"], by["a1"]["note"]), ("Зарплата наперёд", "2027-01", 0, "на билет"))
    eq("удержание по списанию — из списания",
       (by["wo:w1:0"]["kind"], by["wo:w1:0"]["src"], by["wo:w1:0"]["amount"], by["wo:w1:0"]["reason"], by["wo:w1:0"]["due"]),
       ("hold", "writeoff", 62, "Бой · Absolut 1 ltr × 1", 62))
    eq("отменённое — с пометкой и вне счёта",
       (by["h1"]["cancelled"], by["h1"]["cancelled_day"], by["h1"]["due"], by["h1"]["left"]), (True, "2026-11-21", 0, 0))
    eq("премия за стаж", (by["b1"]["kind"], by["b1"]["tenure"], by["b1"]["reason"]), ("bonus", True, "Премия за стаж · полгода"))
    eq("выплата за ноябрь в декабре", (by["e-nov"]["pay_month"], by["e-nov"]["day"], by["e-nov"]["amount"]), ("2026-11", "2026-12-01", 3500))
    eq("выплата криптой с пометкой", (by["e-dec"]["pay"], by["e-dec"]["comment"]), ("crypto", "часть"))
    eq("время строкой", all(isinstance(x["at"], str) for x in rows), True)

    print("── та же лента глазами января ──────────────────────────────────")
    _, r1 = await history(name=ИМЯ, month="2027-01")
    by1 = {x["id"]: x for x in r1["rows"]}
    eq("штраф: вторая половина в январе, потом закрыт", (by1["f1"]["due"], by1["f1"]["left"]), (500, 0))
    eq("аванс снимается в январе", by1["a1"]["due"], 1500)
    _, r2 = await history(name=ИМЯ, month="2027-02")
    eq("в феврале штраф погашен", {x["id"]: x for x in r2["rows"]}["f1"]["done"], True)

    print("── человек без денег ───────────────────────────────────────────")
    st, r = await history(name="Тест-никто", month="2026-12")
    eq("пустая лента, не ошибка", (st, r.get("rows")), (200, []))

    print(("\nПРОВАЛЫ: " + ", ".join(FAIL)) if FAIL else "\nвсё сошлось")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
