"""Уехал «без выплаты» (владелец, 8 дек 2026: «есть люди, которые уехали, и
выплачивать им ничего не надо — пусть при нажатии «в архив уехавших»
спрашивает, с выплатой или без его в архив кидать»).

  • отметка nopay стоит на закрытом периоде работы: день отъезда поправили —
    она на месте, период открыли заново — её нет, новый приезд её не трогает;
  • за дни такого приезда невыплаченный остаток не причитается — в месяце
    отъезда и в прежних месяцах приезда; выплаченное остаётся выплаченным,
    переплата и минус (аванс больше начисленного) — как были;
  • весь месяц на работе — такой приезд, ничего не платили и платить нечего —
    строки уехавшего в ведомости нет (он в архиве); долг по графику строку
    держит; кто «уезжает» наперёд и ещё работает — в ведомости с нулём;
  • уехал и снова вышел в том же месяце — дни нового приезда оплачиваются;
  • «в архив» с nopay: true ставит отметку, false снимает, без ключа (прежний
    клиент) — как была; уже уехавшему отметку можно поменять тем же запросом;
  • фонд «Зарплаты» бюджета дней «без выплаты» не видит, кроме выплаченного;
  • в списке архива у строки nopay.

    python3 tools/test_pay_nopay.py
"""
import asyncio, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from aiohttp.test_utils import make_mocked_request                     # noqa: E402
from mongomock_motor import AsyncMongoMockClient                       # noqa: E402
import db, finance_pay as fp, finance_routes as fr, config_staff as staff   # noqa: E402
from config_offices import OFFICE_IDS                                  # noqa: E402

FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

TODAY, M, PREV = "2026-12-07", "2026-12", "2026-11"
D1 = OFFICE_IDS[0]
ВОД, ВОД2, ОП, ПОВАР = "Тест-водитель 1", "Тест-водитель 2", "Тест-оператор 1", "Тест-повар"
USD = 3.67


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def post(h, body):
    r = make_mocked_request("POST", "/x"); r["owner_id"] = 1
    r._read_bytes = json.dumps({"month": M, "as": "Тест-старший", **body}).encode()
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


async def get(h):
    r = make_mocked_request("GET", "/x"); r["owner_id"] = 1
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


async def doc(name):
    return await db._db.fin_people.find_one({"_id": name}) or {}


def строка(book, name):
    return next((p for p in book["pay"]["people"] if p["name"] == name), None)


def месяц(work, month, rate=3100, unit="month", items=(), payouts=(), days_auto=0, bonus=None):
    """Месяц одного человека чистой математикой: оклад 3 100 в месяц — в декабре ровно 100 в день."""
    eff = dict(rate=rate, unit=unit, cur="AED", days=None, bonus=bonus)
    return fp.person_month(dict(name="Х", role="driver", work=work), month, eff, days_auto, list(items), list(payouts), USD)


def суммы(r):
    return tuple(r[k] for k in ("accrued", "plus", "minus", "to_pay", "paid", "left"))


def математика():
    print("── отметка на периоде ─────────────────────────────────────────")
    eq("закрытый период держит отметку, открытый — нет",
       fp.work_clean([{"from": "2026-11-01", "to": "2026-12-05", "nopay": True}, {"from": "2026-12-20", "to": "", "nopay": True}]),
       [{"from": "2026-11-01", "to": "2026-12-05", "nopay": True}, {"from": "2026-12-20", "to": ""}])
    W = [{"from": "2026-11-01", "to": "2026-12-05", "nopay": True}]
    eq("дни «без выплаты»: декабрь 4 (день отъезда не рабочий), ноябрь 30, октябрь 0",
       tuple(fp.work_nopay(W, m) for m in ("2026-12", "2026-11", "2026-10")), (4, 30, 0))
    eq("без отметки — ноль", fp.work_nopay([{"from": "2026-11-01", "to": "2026-12-05"}], "2026-12"), 0)
    w, err = fp.work_apply(W, "set", i=0, a="2026-11-01", b="2026-12-03")
    eq("день отъезда поправили — отметка на месте", (w, err), ([{"from": "2026-11-01", "to": "2026-12-03", "nopay": True}], ""))
    w, err = fp.work_apply(W, "set", i=0, a="2026-11-01", b="")
    eq("период открыли заново («убрать дату») — отметки нет", (w, err), ([{"from": "2026-11-01", "to": ""}], ""))
    w, err = fp.work_apply(W, "start", "2026-12-20")
    eq("вернулся — новый приезд без отметки, прошлый с ней",
       (w, err), ([{"from": "2026-11-01", "to": "2026-12-05", "nopay": True}, {"from": "2026-12-20", "to": ""}], ""))
    w, err = fp.work_apply([{"from": "2026-11-01", "to": ""}], "end", "2026-12-05")
    eq("«уезжает» в окладе — без отметки (с выплатой)", (w, err), ([{"from": "2026-11-01", "to": "2026-12-05"}], ""))

    print("── месяц отъезда ──────────────────────────────────────────────")
    r = месяц([{"from": "2026-11-01", "to": "2026-12-05"}], M)
    eq("с выплатой: 4 дня из 31 — 400 к выплате", (суммы(r), r["nopay_days"], r["nopay_all"], r["nopay_off"]), ((400, 0, 0, 400, 0, 400), 0, False, 0))
    r = месяц(W, M)
    eq("без выплаты, ничего не платили — нули, не причитается 400",
       (суммы(r), r["nopay_days"], r["nopay_all"], r["nopay_off"]), ((0, 0, 0, 0, 0, 0), 4, True, 400))
    r = месяц(W, M, payouts=[dict(amount=150)])
    eq("выплатили 150 из 400 — начислено 150, остатка нет, не причитается 250",
       (суммы(r), r["nopay_off"]), ((150, 0, 0, 150, 150, 0), 250))
    r = месяц(W, M, payouts=[dict(amount=400)])
    eq("выплатили всё — как было", (суммы(r), r["nopay_off"]), ((400, 0, 0, 400, 400, 0), 0))
    r = месяц(W, M, payouts=[dict(amount=500)])
    eq("переплата — как была: остаток −100", (суммы(r), r["nopay_off"]), ((400, 0, 0, 400, 500, -100), 0))
    штраф = dict(_id="f", kind="fine", amount=100, per_month=0, **{"from": M})
    r = месяц(W, M, items=[штраф])
    eq("штраф 100 при начисленных 400 — закрыли друг друга, строка пустая",
       (суммы(r), r["fines"], r["nopay_all"], r["nopay_off"], r["debt"]), ((0, 0, 0, 0, 0, 0), 0, True, 300, 0))
    аванс = dict(_id="a", kind="advance", amount=600, per_month=0, mode="part", **{"from": M})
    r = месяц(W, M, items=[аванс])
    eq("аванс 600 больше начисленных 400 — минус 200 как был",
       (суммы(r), r["advance"], r["nopay_off"]), ((400, 0, 600, -200, 0, -200), 600, 0))
    долг = dict(_id="l", kind="fine", amount=900, per_month=300, **{"from": M})
    r = месяц(W, M, items=[долг])
    eq("штраф по частям: 300 этого месяца закрыты, 600 остаются долгом — строку держит долг",
       (суммы(r), r["debt"], r["nopay_off"]), ((0, 0, 0, 0, 0, 0), 600, 100))
    r = месяц(W, M, bonus=310)
    eq("премия в месяц 310 (за 4 дня — 40) тоже не причитается", (суммы(r), r["bonus_due"], r["nopay_off"]), ((0, 0, 0, 0, 0, 0), 0, 440))
    разовая = dict(_id="b", kind="bonus", amount=200, per_month=0, **{"from": M})
    r = месяц(W, M, items=[разовая])
    eq("разовая премия 200 — тоже", (суммы(r), r["bonus_once"], r["nopay_off"]), ((0, 0, 0, 0, 0, 0), 0, 600))
    r = месяц(W, M, rate=150, unit="day", days_auto=3)
    eq("ставка в день: 3 смены по 150 — не причитаются", (суммы(r), r["nopay_off"]), ((0, 0, 0, 0, 0, 0), 450))

    print("── прежние месяцы приезда ─────────────────────────────────────")
    r = месяц(W, PREV, rate=3000)
    eq("ноябрь не оплачен — нули, не причитается 3 000", (суммы(r), r["nopay_all"], r["nopay_off"]), ((0, 0, 0, 0, 0, 0), True, 3000))
    r = месяц(W, PREV, rate=3000, payouts=[dict(amount=3000)])
    eq("ноябрь оплачен — как был", (суммы(r), r["nopay_off"]), ((3000, 0, 0, 3000, 3000, 0), 0))
    r = месяц(W, "2026-10", rate=3100)
    eq("октябрь — до приезда: дней нет, отметка ни при чём", (суммы(r), r["work_days"], r["nopay_days"]), ((0, 0, 0, 0, 0, 0), 0, 0))

    print("── уехал и снова вышел в том же месяце ────────────────────────")
    W2 = [{"from": "2026-11-01", "to": "2026-12-05", "nopay": True}, {"from": "2026-12-20", "to": ""}]
    r = месяц(W2, M)
    eq("4 дня «без выплаты» + 12 дней нового приезда: к выплате 1 200 из 1 600",
       (суммы(r), r["work_days"], r["nopay_days"], r["nopay_all"], r["nopay_off"]), ((1200, 0, 0, 1200, 0, 1200), 16, 4, False, 400))
    r = месяц(W2, M, payouts=[dict(amount=300)])
    eq("за первый приезд успели выдать 300 — не причитается 100, за новый — 1 200",
       (суммы(r), r["nopay_off"]), ((1500, 0, 0, 1500, 300, 1200), 100))
    r = месяц([{"from": "2026-11-01", "to": "2026-12-05"}, {"from": "2026-12-20", "to": "2026-12-25", "nopay": True}], M)
    eq("отметка на втором приезде (5 дней): первый оплачивается — 400 из 900",
       (суммы(r), r["nopay_days"], r["nopay_off"]), ((400, 0, 0, 400, 0, 400), 5, 500))


async def main():
    математика()

    db._db = AsyncMongoMockClient()["ambar_nopay"]
    fr._biz_day = lambda *a, **k: TODAY
    staff.SENIOR_OPERATORS = []
    staff.operators = lambda: [{"id": "o1", "name": ОП, "senior": False, "telegram_id": None, "districts": [D1], "drivers": [ВОД, ВОД2]}]
    staff.operator_names = lambda: [ОП]
    staff.all_drivers = lambda: [{"name": ВОД, "district": D1, "operator": ОП}, {"name": ВОД2, "district": D1, "operator": ОП}]
    staff.all_driver_names = lambda: [ВОД, ВОД2]
    staff.sync_away = _nothing
    await db.fin_person_set(ВОД, {"work": [{"from": "2026-11-01", "to": ""}]})
    await db.fin_person_set(ВОД2, {"work": [{"from": "2026-10-01", "to": ""}]})
    await db.fin_person_set(ОП, {"work": [{"from": "2026-03-01", "to": ""}]})
    for n, rate in ((ВОД, 3100), (ВОД2, 3100), (ОП, 6200)):
        await db.fin_pay_month_set("2026-09", n, {"rate": rate, "unit": "month", "cur": "AED"})

    print("── в архив с выплатой — как раньше ────────────────────────────")
    b0 = await fr.build(M)
    eq("до отъезда: к выплате за декабрь 3 100 + 3 100 + 6 200", b0["pay"]["totals"]["to_pay"], 12400)
    st, r = await post(fr.handle_pay_archive, {"name": ВОД, "day": "2026-12-05", "nopay": False})
    eq("уехал 5 декабря с выплатой — период закрыт без отметки", (st, (await doc(ВОД))["work"]), (200, [{"from": "2026-11-01", "to": "2026-12-05"}]))
    row = строка(r["book"], ВОД)
    eq("в декабре он остаётся: 4 дня, 400 к выплате", row and (row["work_days"], row["to_pay"], row["nopay_days"]), (4, 400, 0))
    eq("итог ведомости: 400 + 3 100 + 6 200", r["book"]["pay"]["totals"]["to_pay"], 9700)
    eq("в архиве он «с выплатой»", [(p["name"], p["nopay"]) for p in r["archive"]], [(ВОД, False)])
    фонд = await fr._pay_plan(M, 31, USD)
    eq("фонд декабря — с его 400", (фонд["plan"], sorted(p["name"] for p in фонд["people"])), (9700, sorted([ВОД, ВОД2, ОП])))

    print("── уже уехавшему — «без выплаты» тем же запросом ──────────────")
    st, r = await post(fr.handle_pay_archive, {"name": ВОД, "day": TODAY, "nopay": True})
    eq("день отъезда прежний, отметка стоит",
       (st, (await doc(ВОД))["work"]), (200, [{"from": "2026-11-01", "to": "2026-12-05", "nopay": True}]))
    eq("в ведомости декабря его нет", строка(r["book"], ВОД), None)
    eq("итог ведомости без его 400: 3 100 + 6 200", r["book"]["pay"]["totals"]["to_pay"], 9300)
    eq("в архиве он «без выплаты»", [(p["name"], p["nopay"]) for p in r["archive"]], [(ВОД, True)])
    eq("счёт архива — один", r["book"]["pay"]["archived"], 1)
    фонд = await fr._pay_plan(M, 31, USD)
    eq("фонд декабря — без него", (фонд["plan"], sorted(p["name"] for p in фонд["people"])), (9300, sorted([ВОД2, ОП])))
    eq("фонд в книге тот же", r["book"]["budget"]["salary"]["plan"], 9300)
    b = await fr.build(PREV)
    eq("ноябрь не оплачен — и там его строки нет", строка(b, ВОД), None)
    st, r = await get(fr.handle_pay_archive_list)
    eq("список архива: отметка у строки", [(p["name"], p["nopay"]) for p in r["people"]], [(ВОД, True)])

    print("── выплаченное остаётся ───────────────────────────────────────")
    await db.fin_entry_add({"_id": "e-nov", "book": "rp", "kind": "salary", "who": ВОД, "amount": 1000, "day": "2026-12-01",
                            "pay_month": PREV, "at": "2026-12-01T10:00:00"})
    row = строка(await fr.build(PREV), ВОД)
    eq("за ноябрь выдали 1 000 из 3 100 — строка есть: начислено 1 000, остатка нет",
       row and (row["accrued"], row["to_pay"], row["paid"], row["left"], row["nopay_off"]), (1000, 1000, 1000, 0, 2100))
    фонд = await fr._pay_plan(PREV, 30, USD)
    eq("фонд ноября — с его выплаченной 1 000", next((p["plan"] for p in фонд["people"] if p["name"] == ВОД), None), 1000)
    await db.fin_entry_add({"_id": "e-dec", "book": "rp", "kind": "salary", "who": ВОД, "amount": 150, "day": "2026-12-03",
                            "at": "2026-12-03T10:00:00"})
    b = await fr.build(M)
    row = строка(b, ВОД)
    eq("в декабре выдали 150 (запись без месяца — по дню): строка есть, остатка нет",
       row and (row["accrued"], row["to_pay"], row["paid"], row["left"]), (150, 150, 150, 0))
    eq("фонд декабря в книге — с его 150", b["budget"]["salary"]["plan"], 9450)

    print("── отметка: ключа нет — как была; false — снята ───────────────")
    st, r = await post(fr.handle_pay_archive, {"name": ВОД, "day": TODAY})
    eq("запрос без nopay (прежний клиент) — отметка на месте", (st, (await doc(ВОД))["work"][-1].get("nopay")), (200, True))
    st, r = await post(fr.handle_pay_archive, {"name": ВОД, "day": TODAY, "nopay": False})
    eq("nopay: false — отметка снята", (st, (await doc(ВОД))["work"]), (200, [{"from": "2026-11-01", "to": "2026-12-05"}]))
    row = строка(r["book"], ВОД)
    eq("декабрь снова с начислением: 400, выдано 150, остаток 250", row and (row["accrued"], row["paid"], row["left"]), (400, 150, 250))
    eq("в архиве снова «с выплатой»", [(p["name"], p["nopay"]) for p in r["archive"]], [(ВОД, False)])

    print("── «Уезжает» в окладе и отметка ───────────────────────────────")
    await post(fr.handle_pay_archive, {"name": ВОД, "day": TODAY, "nopay": True})
    st, r = await post(fr.handle_pay_work, {"name": ВОД, "action": "set", "i": 0, "from": "2026-11-01", "to": "2026-12-03"})
    eq("день отъезда поправили в окладе — отметка на месте",
       (st, (await doc(ВОД))["work"]), (200, [{"from": "2026-11-01", "to": "2026-12-03", "nopay": True}]))
    st, r = await post(fr.handle_pay_work, {"name": ВОД, "action": "set", "i": 0, "from": "2026-11-01", "to": ""})
    eq("дату убрали — снова работает, отметки нет", (st, (await doc(ВОД))["work"]), (200, [{"from": "2026-11-01", "to": ""}]))
    row = строка(r["book"], ВОД)
    eq("декабрь — полный оклад", row and (row["accrued"], row["nopay_days"]), (3100, 0))

    print("── сразу «без выплаты» днём отъезда ───────────────────────────")
    st, r = await post(fr.handle_pay_archive, {"name": ВОД2, "day": "2026-12-06", "nopay": True})
    eq("водитель 2 уезжает 6 декабря без выплаты", (st, (await doc(ВОД2))["work"]), (200, [{"from": "2026-10-01", "to": "2026-12-06", "nopay": True}]))
    eq("в ведомости декабря его нет", строка(r["book"], ВОД2), None)
    eq("в архиве он один — водитель 1 снова работает", [(p["name"], p["nopay"]) for p in r["archive"]], [(ВОД2, True)])
    st, r = await post(fr.handle_pay_archive, {"name": ОП, "day": "2026-12-20", "nopay": True})
    eq("оператор уезжает 20 декабря (наперёд) без выплаты — отметка на периоде",
       (st, (await doc(ОП))["work"]), (200, [{"from": "2026-03-01", "to": "2026-12-20", "nopay": True}]))
    eq("в архиве его ещё нет — он на работе", [p["name"] for p in r["archive"]], [ВОД2])
    row = строка(r["book"], ОП)
    eq("пока работает, строка в ведомости стоит (иначе его не было бы нигде): 19 дней, к выплате 0",
       row and (row["work_days"], row["accrued"], row["to_pay"], row["nopay_all"], row["nopay_off"]), (19, 0, 0, True, 3800))
    # день отъезда — выбранный при отправке в архив, и позже назначенного тоже (владелец, 8 дек 2026: «в какую
    # дату его в архив уехавших отправили в такую он и уехал»); отметка при переносе на месте
    st, r = await post(fr.handle_pay_archive, {"name": ОП, "day": "2026-12-25"})
    eq("отъезд перенесли позже, на 25 декабря (ключа nopay нет) — день новый, отметка на месте",
       (st, (await doc(ОП))["work"]), (200, [{"from": "2026-03-01", "to": "2026-12-25", "nopay": True}]))
    row = строка(r["book"], ОП)
    eq("дней стало 24, к выплате по-прежнему 0", row and (row["work_days"], row["to_pay"], row["nopay_all"], row["nopay_off"]), (24, 0, True, 4800))
    st, r = await post(fr.handle_pay_archive, {"name": ОП, "day": "2026-12-20", "nopay": True})
    eq("и обратно на 20 декабря", (st, (await doc(ОП))["work"]), (200, [{"from": "2026-03-01", "to": "2026-12-20", "nopay": True}]))

    print("── вернулся ───────────────────────────────────────────────────")
    st, r = await post(fr.handle_pay_return, {"name": ВОД2, "day": TODAY})
    eq("водитель 2 вернулся 7 декабря — новый приезд, прошлый с отметкой",
       (st, (await doc(ВОД2))["work"]), (200, [{"from": "2026-10-01", "to": "2026-12-06", "nopay": True}, {"from": TODAY, "to": ""}]))
    row = строка(r["book"], ВОД2)
    eq("декабрь: 5 дней «без выплаты» + 25 новых — к выплате 2 500",
       row and (row["work_days"], row["nopay_days"], row["accrued"], row["to_pay"], row["nopay_off"]), (30, 5, 2500, 2500, 500))
    eq("в архиве его нет", [p["name"] for p in r["archive"]], [])

    print("── убранный «Убрать из зарплат», но уехавший — отметку поменять можно ──")
    await db.fin_person_set(ВОД, {"work": [{"from": "2026-11-01", "to": "2026-12-05"}], "hidden": True})
    st, r = await post(fr.handle_pay_archive, {"name": ВОД, "day": "2026-12-05"})
    eq("без nopay убранного «в архив» не отправить — 404, как было", (st, r.get("error")), (404, "unknown_person"))
    st, r = await post(fr.handle_pay_archive, {"name": ВОД, "day": "2026-12-05", "nopay": True})
    eq("с nopay — он в архиве, отметка стоит, день прежний, скрытие на месте",
       (st, (await doc(ВОД))["work"], (await doc(ВОД)).get("hidden")), (200, [{"from": "2026-11-01", "to": "2026-12-05", "nopay": True}], True))
    eq("в архиве он «без выплаты»", [(p["name"], p["nopay"]) for p in r["archive"]], [(ВОД, True)])
    await db.fin_person_set(ПОВАР, {"role": "other", "manual": True, "hidden": True, "work": [{"from": "2026-01-01", "to": ""}]})
    st, r = await post(fr.handle_pay_archive, {"name": ПОВАР, "day": TODAY, "nopay": True})
    eq("убранный и не уехавший — 404 и с nopay", (st, r.get("error"), (await doc(ПОВАР))["work"]), (404, "unknown_person", [{"from": "2026-01-01", "to": ""}]))
    await db.fin_person_set(ВОД, {"work": [{"from": "2026-11-01", "to": ""}]}, unset=["hidden"])

    print("── день отъезда настал ────────────────────────────────────────")
    fr._biz_day = lambda *a, **k: "2026-12-20"
    b = await fr.build(M)
    eq("20 декабря оператор уехал — в ведомости его нет, он в архиве «без выплаты»",
       (строка(b, ОП), [(p["name"], p["nopay"]) for p in await fr._archive_list()]), (None, [(ОП, True)]))
    fr._biz_day = lambda *a, **k: TODAY

    print("\nИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


async def _nothing(*a, **k):
    return None


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
