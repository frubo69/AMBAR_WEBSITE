"""Архив уехавших (владелец, 30 ноя 2026: «создай архив уехавших водителей …
чтобы убрать из зп ведомости и премий тех, кто уехал, а из архива возвращать
тех, кто вернулся»; на первый вариант с отдельной отметкой: «суть была в том,
что те, кто в отъезде / уволены, — в архиве»).

  • архив — это «в отъезде»: последний период работы закрыт днём не позже
    сегодняшнего; отдельной отметки нет, «Уезжает» в окладе — тот же отъезд;
  • в ведомости уехавшего нет в месяце без единого дня на работе и без денег;
    месяцы, где он работал или получал (выплата, удержание, долг), — как были;
  • фонд «Зарплаты» бюджета и лист премий уехавших не видят;
  • «в архив» = закрыть период днём отъезда (уже уехал — день прежний;
    «уезжает» наперёд — в выбранный день, раньше он назначенного или позже:
    владелец, 8 дек 2026 — «в какую дату его в архив уехавших отправили в
    такую он и уехал»; раньше выхода нельзя, неизвестный — 404),
    у вписанного руками без периодов — период «до дня»;
  • «вернулся» — новый период с дня (прошлые остаются); не в отъезде — 409,
    внутрь прошлого периода — 400;
  • список архива: имя без уточнения ключа, роль по ростеру, район, день
    отъезда, с какого дня работал, день выхода наперёд; свежие сверху;
  • «Убрать из зарплат» (hidden) прячет из ведомости; убранный с закрытым
    периодом — в архиве, «вернулся» снимает hidden (и след первой версии
    архива — hidden_from / gone); убранный без отъезда — нигде.

    python3 tools/test_pay_archive.py
"""
import asyncio, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from aiohttp.test_utils import make_mocked_request                     # noqa: E402
from mongomock_motor import AsyncMongoMockClient                       # noqa: E402
import db, finance_routes as fr, config_staff as staff                 # noqa: E402
from config_offices import OFFICE_IDS, OFFICE_CODES                    # noqa: E402

FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

TODAY, M, PREV = "2026-11-30", "2026-11", "2026-10"
D1 = OFFICE_IDS[0]
ВОД, ВОД2, ОП, ПОВАР, ДИР = "Тест-водитель 1", "Тест-водитель 2", "Тест-оператор 1", "Тест-повар", "Тест-директор"
OPK = f"{ОП} · {fr.ROLE_KEY['operator']}"          # ключ оператора-тёзки в ведомости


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


def имена(book):
    return sorted(p["name"] for p in book["pay"]["people"])


async def в_ведомости(name, month):
    return name in имена(await fr.build(month))


async def main():
    db._db = AsyncMongoMockClient()["ambar_archive"]
    fr._biz_day = lambda *a, **k: TODAY
    staff.SENIOR_OPERATORS = []
    staff.operators = lambda: [{"id": "o1", "name": ОП, "senior": False, "telegram_id": None, "districts": [D1], "drivers": [ВОД, ВОД2]}]
    staff.operator_names = lambda: [ОП]
    staff.all_drivers = lambda: [{"name": ВОД, "district": D1, "operator": ОП}, {"name": ВОД2, "district": D1, "operator": ОП}]
    staff.all_driver_names = lambda: [ВОД, ВОД2]
    staff.sync_away = _nothing
    await db.fin_person_set(ПОВАР, {"role": "other", "manual": True, "hidden": True})      # старое «Убрать из зарплат»
    await db.fin_person_set(ДИР, {"role": "other", "manual": True})                        # без периодов
    await db.fin_person_set(ВОД, {"work": [{"from": "2026-05-10", "to": ""}]})
    await db.fin_person_set(ВОД2, {"work": [{"from": "2026-01-10", "to": "2026-10-05"}]})  # уехал 5 октября
    await db.fin_person_set(ОП, {"work": [{"from": "2026-03-01", "to": ""}]})
    for n, rate in ((ВОД, 3000), (ВОД2, 3000), (ОП, 5000), (ПОВАР, 2000), (ДИР, 9000)):
        await db.fin_pay_month_set("2026-09", n, {"rate": rate, "unit": "month", "cur": "AED"})

    print("── кто в ведомости ────────────────────────────────────────────")
    b = await fr.build(M)
    eq("ноябрь: уехавшего в октябре нет, скрытого старой кнопкой нет", имена(b), sorted([ДИР, ОП, ВОД]))
    eq("счёт архива — один (водитель 2)", b["pay"]["archived"], 1)
    eq("октябрь: уехал 5-го — работал 4 дня, в ведомости", await в_ведомости(ВОД2, PREV), True)
    bud = await fr.pay_month(M)
    eq("фонд «Зарплаты» ноября — без уехавшего", ВОД2 in {p["name"] for p in bud["people"]}, False)
    bud = await fr.pay_month(PREV)
    eq("фонд октября — с ним", ВОД2 in {p["name"] for p in bud["people"]}, True)
    лист = await fr._tenure_list(TODAY)
    eq("лист премий без уехавшего", sorted(p["name"] for p in лист["people"]), sorted([ОП, ВОД]))

    print("── уехал, но деньги были ──────────────────────────────────────")
    await db._db.fin_pay_items.insert_one({"_id": "it-a", "name": ВОД2, "kind": "advance", "amount": 400, "per_month": 0,
                                           "from": M, "day": "2026-11-03", "mode": "part", "at": "2026-11-03T10:00:00"})
    b = await fr.build(M)
    row = next((p for p in b["pay"]["people"] if p["name"] == ВОД2), None)
    eq("удержание в ноябре — уехавший в ведомости, с минусом и без дней", row and (row["minus"], row["work_days"]), (400, 0))
    eq("в архиве он всё равно есть", b["pay"]["archived"], 1)
    await db._db.fin_pay_items.delete_one({"_id": "it-a"})
    eq("убрали удержание — его снова нет", await в_ведомости(ВОД2, M), False)

    print("── в архив ────────────────────────────────────────────────────")
    st, r = await post(fr.handle_pay_archive, {"name": ВОД, "day": "2026-11-20"})
    x = await doc(ВОД)
    eq("водитель уезжает 20-го — период закрыт, скрытия нет",
       (st, r.get("ok"), x.get("hidden"), x.get("work")), (200, True, None, [{"from": "2026-05-10", "to": "2026-11-20"}]))
    eq("в ноябре он остаётся — работал 19 дней", next((p["work_days"] for p in r["book"]["pay"]["people"] if p["name"] == ВОД), None), 19)
    eq("в архиве двое, свежий сверху", [p["name"] for p in r["archive"]], [ВОД, ВОД2])
    eq("счёт архива — два", r["book"]["pay"]["archived"], 2)
    eq("в декабре его нет", await в_ведомости(ВОД, "2026-12"), False)
    лист = await fr._tenure_list(TODAY)
    eq("в листе премий его нет", [p["name"] for p in лист["people"]], [ОП])
    st, r = await post(fr.handle_pay_archive, {"name": ВОД, "day": TODAY})
    eq("ещё раз, другим днём — день отъезда прежний", (st, (await doc(ВОД))["work"][-1]["to"]), (200, "2026-11-20"))
    await db.fin_person_set(ОП, {"work": [{"from": "2026-03-01", "to": "2026-12-10"}]})
    st, r = await post(fr.handle_pay_archive, {"name": ОП, "day": "2026-11-25"})
    eq("«уезжает 10 декабря», в архив 25-го — уезжает 25-го", (st, (await doc(ОП))["work"]), (200, [{"from": "2026-03-01", "to": "2026-11-25"}]))
    # владелец, 8 дек 2026: «в какую дату его в архив уехавших отправили в такую он и уехал» — и позже назначенного
    await db.fin_person_set(ОП, {"work": [{"from": "2026-03-01", "to": "2026-12-10"}]})
    st, r = await post(fr.handle_pay_archive, {"name": ОП, "day": "2026-12-20"})
    eq("«уезжает 10 декабря», в архив 20 декабря — уезжает 20-го (позже назначенного)",
       (st, (await doc(ОП))["work"]), (200, [{"from": "2026-03-01", "to": "2026-12-20"}]))
    st, r = await post(fr.handle_pay_archive, {"name": ОП, "day": "2026-12-05"})
    eq("и обратно раньше — 5 декабря", (st, (await doc(ОП))["work"]), (200, [{"from": "2026-03-01", "to": "2026-12-05"}]))
    st, r = await post(fr.handle_pay_archive, {"name": ОП, "day": TODAY})
    eq("сегодняшним днём — уехал сегодня", (st, (await doc(ОП))["work"]), (200, [{"from": "2026-03-01", "to": TODAY}]))
    st, r = await post(fr.handle_pay_archive, {"name": ОП, "day": "2026-12-20"})
    eq("уже уехал — день прежний, наперёд этим запросом не переносится",
       (st, (await doc(ОП))["work"]), (200, [{"from": "2026-03-01", "to": TODAY}]))
    await db.fin_person_set(ОП, {"work": [{"from": "2026-03-01", "to": "2026-11-25"}]})    # как было перед этими проверками
    st, r = await post(fr.handle_pay_archive, {"name": ДИР, "day": "2026-11-15"})
    eq("вписанный руками без периодов — период «до дня», в архиве «офис»",
       (st, (await doc(ДИР))["work"], next((p["role_ru"], p["gone"]) for p in r["archive"] if p["name"] == ДИР)),
       (200, [{"from": "", "to": "2026-11-15"}], ("вписан руками", "2026-11-15")))
    await db.fin_person_set(ОП, {"work": [{"from": "2026-03-01", "to": ""}]})
    st, r = await post(fr.handle_pay_archive, {"name": ОП, "day": "2026-02-01"})
    eq("уехать раньше, чем вышел, нельзя", (st, r.get("error")), (400, "end_before_start"))
    st, r = await post(fr.handle_pay_archive, {"name": "Тест-никто", "day": TODAY})
    eq("неизвестного в ведомости — 404", (st, r.get("error")), (404, "unknown_person"))
    st, r = await post(fr.handle_pay_archive, {"name": ПОВАР, "day": TODAY})
    eq("убранного старой кнопкой тоже нет — 404", (st, r.get("error")), (404, "unknown_person"))
    st, r = await post(fr.handle_pay_archive, {"name": ОП, "day": "2026-13-40"})
    eq("кривая дата — 400", (st, r.get("error")), (400, "bad_day"))
    eq("оператор от отказов не пострадал", (await doc(ОП))["work"], [{"from": "2026-03-01", "to": ""}])

    print("── список архива ──────────────────────────────────────────────")
    await db.fin_person_set(ВОД2, {"work": [{"from": "2026-01-10", "to": "2026-10-05"}, {"from": "2026-12-15", "to": ""}]})
    st, r = await get(fr.handle_pay_archive_list)
    row = next(p for p in r["people"] if p["name"] == ВОД2)
    eq("водитель: роль, район, уехал, с какого дня работал, выйдет 15 декабря",
       (st, r["n"], row["role_ru"], row["district_code"], row["gone"], row["since"], row["back"]),
       (200, 3, "водитель", OFFICE_CODES.get(D1, ""), "2026-10-05", "2026-01-10", "2026-12-15"))
    eq("порядок — по дню отъезда, свежие сверху", [p["name"] for p in r["people"]], [ВОД, ДИР, ВОД2])
    eq("повара (старое скрытие) в архиве нет", any(p["name"] == ПОВАР for p in r["people"]), False)
    await db.fin_person_set(OPK, {"work": [{"from": "2026-02-01", "to": "2026-09-30"}]})
    staff.all_drivers = lambda: [{"name": ВОД, "district": D1, "operator": ОП}, {"name": ВОД2, "district": D1, "operator": ОП}, {"name": ОП, "district": D1, "operator": ОП}]
    staff.all_driver_names = lambda: [ВОД, ВОД2, ОП]
    st, r = await get(fr.handle_pay_archive_list)
    row = next(p for p in r["people"] if p["name"] == OPK)
    eq("оператор-тёзка: ключ уточнён, зовут по имени, роль «оператор», без района",
       (row["title"], row["role_ru"], row["district_code"]), (ОП, "оператор", ""))
    await db._db.fin_people.delete_one({"_id": OPK})
    staff.all_drivers = lambda: [{"name": ВОД, "district": D1, "operator": ОП}, {"name": ВОД2, "district": D1, "operator": ОП}]
    staff.all_driver_names = lambda: [ВОД, ВОД2]
    await db.fin_person_set(ВОД2, {"work": [{"from": "2026-01-10", "to": "2026-10-05"}]})

    print("── вернулся ───────────────────────────────────────────────────")
    st, r = await post(fr.handle_pay_return, {"name": ВОД2, "day": "2026-11-28"})
    x = await doc(ВОД2)
    eq("водитель 2 вернулся 28 ноября — новый период, прошлый остался",
       (st, x.get("back"), x.get("work")),
       (200, "2026-11-28", [{"from": "2026-01-10", "to": "2026-10-05"}, {"from": "2026-11-28", "to": ""}]))
    eq("в ведомости ноября снова есть — 3 дня", next((p["work_days"] for p in r["book"]["pay"]["people"] if p["name"] == ВОД2), None), 3)
    eq("в ответе архив без него", [p["name"] for p in r["archive"]], [ВОД, ДИР])
    лист = await fr._tenure_list("2026-12-05")
    eq("лист премий: стаж заново с 28 ноября", next((p["start"], p["months"]) for p in лист["people"] if p["name"] == ВОД2), ("2026-11-28", 0))
    st, r = await post(fr.handle_pay_return, {"name": ВОД2, "day": TODAY})
    eq("не в отъезде — 409", (st, r.get("error")), (409, "not_archived"))
    st, r = await post(fr.handle_pay_return, {"name": ВОД, "day": "2026-11-10"})
    eq("выйти внутрь прошлого периода нельзя", (st, r.get("error")), (400, "overlap"))
    eq("водитель 1 так и в архиве", (await doc(ВОД))["work"][-1]["to"], "2026-11-20")
    st, r = await post(fr.handle_pay_return, {"name": ПОВАР, "day": TODAY})
    eq("убранного старой кнопкой вернуть отсюда нельзя — 409", (st, r.get("error")), (409, "not_archived"))

    print("── убран «Убрать из зарплат» после отъезда (как на проде) ──────")
    await db.fin_person_set(ВОД, {"hidden": True, "hidden_from": M, "gone": "2026-11-20"})
    eq("уехавший и убранный: в ведомости нет, в архиве есть",
       (await в_ведомости(ВОД, M), any(p["name"] == ВОД for p in await fr._archive_list())), (False, True))
    st, r = await post(fr.handle_pay_return, {"name": ВОД, "day": "2026-12-01"})
    x = await doc(ВОД)
    eq("вернулся — hidden и след первой версии сняты", (st, x.get("hidden"), x.get("hidden_from"), x.get("gone"), x["work"][-1]), (200, None, None, None, {"from": "2026-12-01", "to": ""}))
    eq("снова в ведомости — в декабре", await в_ведомости(ВОД, "2026-12"), True)

    print("── старое «Убрать из зарплат» ─────────────────────────────────")
    st, r = await post(fr.handle_pay_person, {"name": ДИР, "hidden": True})
    eq("убран, но уехал 15 ноября: в ведомости нет, в архиве есть", (st, await в_ведомости(ДИР, M), any(p["name"] == ДИР for p in await fr._archive_list())), (200, False, True))
    st, r = await post(fr.handle_pay_person, {"name": ДИР, "role": "other"})
    eq("добавили заново — снова виден (в архиве по-прежнему: период «до 15 ноября» остался)",
       (st, (await doc(ДИР)).get("hidden"), any(p["name"] == ДИР for p in await fr._archive_list())), (200, False, True))
    await db.fin_person_set(ПОВАР, {"work": [{"from": "2026-01-01", "to": ""}]})
    eq("убранный с открытым периодом — не уехал, в архиве его нет", any(p["name"] == ПОВАР for p in await fr._archive_list()), False)

    print("\nИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


async def _nothing(*a, **k):
    return None


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
