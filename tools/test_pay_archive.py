"""Архив уехавших (владелец, 30 ноя 2026: «создай архив уехавших водителей с
очень удобным интуитивно понятным управлением, чтобы убрать из зп ведомости и
премий тех, кто уехал, а из архива возвращать тех, кто вернулся»).

  • архив — это «скрыт» (hidden) с месяца, в котором положили (hidden_from):
    в ведомости и бюджете прошлых месяцев человек остаётся, с месяца архива —
    нет; старое «Убрать из зарплат» без hidden_from прячет везде, как раньше;
  • «в архив» закрывает период работы днём отъезда (как «Уезжает» в окладе);
    уже уехал — день прежний; «уезжает» позже — уезжает в выбранный день;
    нельзя уехать раньше, чем вышел; неизвестного в ведомости — 404;
  • лист премий и бюджет «Зарплаты» архивных не видят; в книге — счёт архива;
  • «вернулся» — новый период с выбранного дня (прошлые приезды остаются),
    снова в ведомости; не из архива — 409; выйти внутрь прошлого периода — 400;
  • список архива: имя без уточнения ключа, роль, район, день отъезда, свежие сверху.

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

TODAY, M = "2026-11-30", "2026-11"
D1 = OFFICE_IDS[0]
ВОД, ОП, ПОВАР = "Тест-водитель 1", "Тест-оператор 1", "Тест-повар"


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def post(h, body, path="/x"):
    r = make_mocked_request("POST", path); r["owner_id"] = 1
    r._read_bytes = json.dumps({"month": M, "as": "Тест-старший", **body}).encode()
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


async def get(h, path="/x"):
    r = make_mocked_request("GET", path); r["owner_id"] = 1
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


async def doc(name):
    return await db._db.fin_people.find_one({"_id": name}) or {}


def имена(book):
    return sorted(p["name"] for p in book["pay"]["people"])


async def main():
    db._db = AsyncMongoMockClient()["ambar_archive"]
    fr._biz_day = lambda *a, **k: TODAY
    staff.SENIOR_OPERATORS = []
    staff.operators = lambda: [{"id": "o1", "name": ОП, "senior": False, "telegram_id": None, "districts": [D1], "drivers": [ВОД]}]
    staff.operator_names = lambda: [ОП]
    staff.all_drivers = lambda: [{"name": ВОД, "district": D1, "operator": ОП}]
    staff.all_driver_names = lambda: [ВОД]
    staff.sync_away = _nothing
    await db.fin_person_set(ПОВАР, {"role": "other", "manual": True})
    await db.fin_person_set(ВОД, {"work": [{"from": "2026-05-10", "to": ""}]})
    await db.fin_person_set(ОП, {"work": [{"from": "2026-03-01", "to": ""}]})
    for n, rate in ((ВОД, 3000), (ОП, 5000), (ПОВАР, 2000)):
        await db.fin_pay_month_set("2026-10", n, {"rate": rate, "unit": "month", "cur": "AED"})

    print("── скрыт с месяца архива ──────────────────────────────────────")
    d = {"hidden": True, "hidden_from": "2026-11"}
    eq("прошлый месяц — в ведомости", fr._hidden_in(d, "2026-10"), False)
    eq("месяц архива — нет", fr._hidden_in(d, "2026-11"), True)
    eq("следующий — нет", fr._hidden_in(d, "2026-12"), True)
    eq("месяц не задан — нет", fr._hidden_in(d, ""), True)
    eq("старое «убрать» без месяца — нет нигде", fr._hidden_in({"hidden": True}, "2025-01"), True)
    eq("не скрыт — есть", fr._hidden_in({"hidden": False, "hidden_from": "2026-01"}, "2026-11"), False)

    print("── в архив ────────────────────────────────────────────────────")
    st, r = await post(fr.handle_pay_archive, {"name": ВОД, "day": "2026-11-20"})
    eq("водитель уехал 20-го — в архиве", (st, r.get("ok")), (200, True))
    x = await doc(ВОД)
    eq("скрыт с ноября, день отъезда записан, период закрыт этим днём",
       (x.get("hidden"), x.get("hidden_from"), x.get("gone"), x.get("work")),
       (True, "2026-11", "2026-11-20", [{"from": "2026-05-10", "to": "2026-11-20"}]))
    eq("в ведомости ноября его нет, повар и оператор есть", имена(r["book"]), sorted([ОП, ПОВАР]))
    eq("в книге — счёт архива", r["book"]["pay"].get("archived"), 1)
    eq("в ответе — список архива с ним", [p["name"] for p in r["archive"]], [ВОД])
    okt = await fr.build("2026-10")
    eq("в октябре он остаётся — тогда работал", ВОД in имена(okt), True)
    bud = await fr.pay_month("2026-10")
    eq("бюджет «Зарплаты» октября — тоже с ним", ВОД in {p["name"] for p in bud["people"]}, True)
    bud = await fr.pay_month(M)
    eq("бюджет ноября — без него", ВОД in {p["name"] for p in bud["people"]}, False)
    лист = await fr._tenure_list(TODAY)
    eq("листа премий без него", [p["name"] for p in лист["people"]], [ОП])
    st, r = await post(fr.handle_pay_archive, {"name": ОП, "day": "2026-02-01"})
    eq("уехать раньше, чем вышел, нельзя", (st, r.get("error")), (400, "end_before_start"))
    st, r = await post(fr.handle_pay_archive, {"name": "Тест-никто", "day": TODAY})
    eq("неизвестного в ведомости — 404", (st, r.get("error")), (404, "unknown_person"))
    st, r = await post(fr.handle_pay_archive, {"name": ОП, "day": "2026-13-40"})
    eq("кривая дата — 400", (st, r.get("error")), (400, "bad_day"))
    eq("оператор от отказов не пострадал", (await doc(ОП)).get("hidden"), None)

    print("── уже отмечен уехавшим / уезжает позже ───────────────────────")
    await db.fin_person_set(ОП, {"work": [{"from": "2026-03-01", "to": "2026-11-10"}]})
    st, r = await post(fr.handle_pay_archive, {"name": ОП, "day": TODAY})
    x = await doc(ОП)
    eq("уже уехал 10-го — день отъезда прежний, период не тронут",
       (st, x.get("gone"), x.get("work")), (200, "2026-11-10", [{"from": "2026-03-01", "to": "2026-11-10"}]))
    await db.fin_person_set(ОП, {"hidden": False, "work": [{"from": "2026-03-01", "to": "2026-12-10"}]}, unset=["hidden_from", "gone"])
    st, r = await post(fr.handle_pay_archive, {"name": ОП, "day": "2026-11-25"})
    x = await doc(ОП)
    eq("«уезжает 10 декабря», в архив 25-го — уезжает 25-го",
       (st, x.get("gone"), x.get("work")), (200, "2026-11-25", [{"from": "2026-03-01", "to": "2026-11-25"}]))
    eq("в архиве двое, свежий сверху", [p["name"] for p in await fr._archive_list()], [ОП, ВОД])

    print("── список архива ──────────────────────────────────────────────")
    st, r = await get(fr.handle_pay_archive_list)
    row = next(p for p in r["people"] if p["name"] == ВОД)
    eq("водитель: роль, район, день отъезда, с какого дня работал",
       (st, r["n"], row["role"], row["role_ru"], row["district_code"], row["gone"], row["since"], row["by"]),
       (200, 2, "driver", "водитель", OFFICE_CODES.get(D1, ""), "2026-11-20", "2026-05-10", "Тест-старший"))
    eq("имя без уточнения ключа", fr._arch_title("Парвиз · оператор"), "Парвиз")
    row = next(p for p in r["people"] if p["name"] == ОП)
    eq("оператор из ростера без роли в документе — «оператор», без района", (row["role"], row["role_ru"], row["district_code"]), ("operator", "оператор", ""))

    print("── вернулся ───────────────────────────────────────────────────")
    st, r = await post(fr.handle_pay_return, {"name": ВОД, "day": "2026-12-01"})
    x = await doc(ВОД)
    eq("водитель вернулся 1 декабря — новый период, прошлый остался, снова виден",
       (st, x.get("hidden"), x.get("hidden_from"), x.get("gone"), x.get("back"), x.get("work")),
       (200, False, None, None, "2026-12-01",
        [{"from": "2026-05-10", "to": "2026-11-20"}, {"from": "2026-12-01", "to": ""}]))
    eq("в ведомости ноября снова есть (за дни до отъезда)", ВОД in имена(r["book"]), True)
    eq("счёт архива — один (оператор)", r["book"]["pay"].get("archived"), 1)
    eq("в ответе архив без него", [p["name"] for p in r["archive"]], [ОП])
    лист = await fr._tenure_list("2026-12-05")
    eq("лист премий: стаж заново с 1 декабря", next((p["start"], p["months"]) for p in лист["people"] if p["name"] == ВОД), ("2026-12-01", 0))
    st, r = await post(fr.handle_pay_return, {"name": ВОД, "day": TODAY})
    eq("не из архива — 409", (st, r.get("error")), (409, "not_archived"))
    st, r = await post(fr.handle_pay_return, {"name": ОП, "day": "2026-11-20"})
    eq("выйти внутрь прошлого периода нельзя", (st, r.get("error")), (400, "overlap"))
    eq("оператор так и в архиве", (await doc(ОП)).get("hidden"), True)

    print("── старое «Убрать из зарплат» ─────────────────────────────────")
    st, r = await post(fr.handle_pay_person, {"name": ПОВАР, "hidden": True})
    x = await doc(ПОВАР)
    eq("скрыт с этого месяца, в архиве виден без дня отъезда",
       (st, x.get("hidden"), x.get("hidden_from"), next((p["gone"], p["role_ru"]) for p in r_arch(await fr._archive_list(), ПОВАР))),
       (200, True, "2026-11", ("", "вписан руками")))
    st, r = await post(fr.handle_pay_return, {"name": ПОВАР, "day": "2026-12-03"})
    x = await doc(ПОВАР)
    eq("вернулся без прошлых периодов — первый период с этого дня",
       (st, x.get("hidden"), x.get("hidden_from"), x.get("work")), (200, False, None, [{"from": "2026-12-03", "to": ""}]))
    st, r = await post(fr.handle_pay_person, {"name": ПОВАР, "role": "other"})
    x = await doc(ПОВАР)
    eq("добавили заново через старую ручку — не скрыт, без месяца", (x.get("hidden"), x.get("hidden_from")), (False, None))

    print("\nИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


def r_arch(rows, name):
    return [p for p in rows if p["name"] == name]


async def _nothing(*a, **k):
    return None


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
