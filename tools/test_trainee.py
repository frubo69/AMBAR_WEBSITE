"""Категория «ученик» (владелец, 11 дек 2026: «у нас есть водители, а есть
ученики, сейчас учёта учеников нет… ученик закрепляется за каким-то водителем…
своей машины у ученика нет, только вот 40 дирхам он получает в любом случае
каждый день… а потом получает повышение и переквалифицируется из ученика в
полноценного водителя… нужно продумать ручку, чтоб эти 40 можно было ему
отключить за какой-то отдельный день… как только он становится водителем —
чтобы одной кнопкой его можно было везде добавлять и до кучи выдавалась
ссылка на приложение»). Его решения по развилкам, тот же день: питание — из
выручки района, как у водителя «дома»; район — по наставнику; стаж для премии
— с дня, когда стал водителем.

Что проверяется, настоящими ручками на базе в памяти (mongomock) и настоящим
реестром водителей (config_staff.sync):

  • периоды: время учеником — период с отметкой tr; оклад за эти дни не идёт,
    в месяце повышения — только за дни водителем; стаж — с дня повышения;
  • завести: имя новое для всей команды, наставник или район, питание — с дня,
    когда завели, прошедшие дни не досчитываются;
  • 40 в день — запись дня с районом в ней самой: книга, сбор и строки
    водителей считают её в одном и том же районе, сумма района = сумма строк;
  • день выключается и возвращается; круг записей выключенный день не трогает;
  • район — за наставником: сегодняшняя запись переезжает, прошедшие нет;
  • ведомость: раздел «Ученики», в фонде зарплат и в листе премий ученика нет;
  • повышение одним действием: реестр, район, машина, ссылка; сегодняшние 40
    становятся 80 по отметке, а не складываются; прожитые дни остаются за
    прежним районом;
  • архив уехавших и возврат; визы; команда;
  • ученика нет среди водителей: отметить его «на смене» нельзя.

Имена выдуманные, районы настоящие.

    python3 tools/test_trainee.py
"""
import asyncio, json, os, sys
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# Тест ничего никуда не шлёт: ключи ботов обнулены до загрузки кода (load_dotenv заданное не перекрывает,
# а .env основного каталога подхватывается и из рабочей копии).
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
os.environ["DRIVER_BOT_USERNAME"] = "test_driver_bot"
import logging; logging.disable(logging.CRITICAL)
from aiohttp.test_utils import make_mocked_request                     # noqa: E402
from mongomock_motor import AsyncMongoMockClient                       # noqa: E402
import bizday, db, backdate                                            # noqa: E402
import finance_pay as pay, finance_routes as fr, expense_routes as er  # noqa: E402
import owner_routes as own, cash_driver, config_staff as staff         # noqa: E402
from config_offices import OFFICE_IDS, OFFICE_CODES                    # noqa: E402
try:
    import trainee, trainee_routes as tr                               # noqa: E402
except ImportError:                                                    # прежний код: модулей ученика нет
    trainee = tr = None

FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

def нет(имя):
    print(f"  FAIL {имя}: на этом коде не проверить — нет модуля ученика")
    FAIL.append(имя)

D1, D2, D3, D4 = OFFICE_IDS[0], OFFICE_IDS[1], OFFICE_IDS[2], OFFICE_IDS[3]
НАСТ, НАСТ2, ВОД3 = "Тест-наставник", "Тест-наставник 2", "Тест-водитель 3"
У1, У2, У3, У4, У5 = "Тест-ученик", "Тест-ученик 2", "Тест-ученик 3", "Тест-ученик 4", "Тест-ученик 5"
СТАРЫЙ = "Тест-бывший ученик"
NOW = {"day": "2026-12-11"}
M = "2026-12"
NOTES = []                                           # «правки задним числом»


def сдвиг(day, n):
    return (datetime.strptime(day, "%Y-%m-%d") + timedelta(days=n)).strftime("%Y-%m-%d")


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def post(h, body):
    r = make_mocked_request("POST", "/x"); r["owner_id"] = 1
    r._read_bytes = json.dumps({"as": "Тест-старший", **body}).encode()
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


async def get(h, q=""):
    r = make_mocked_request("GET", "/x" + (("?" + q) if q else "")); r["owner_id"] = 1
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


async def doc(name):
    return await db._db.fin_people.find_one({"_id": name}) or {}


async def день(day, name):
    return await db._db.driver_days.find_one({"day": day, "driver": name}, {"_id": 0}) or {}


async def дни(name):
    rows = await db._db.driver_days.find({"driver": name}, {"_id": 0}).to_list(length=500)
    return sorted(r["day"] for r in rows)


def заказ(i, drv, oid, total, day):
    return {"order_id": i, "status": "delivered", "total": total, "tip": 0, "payment_method": "cash",
            "office_id": oid, "driver": drv, "day": day, "items": []}


async def деньги(day, orders=()):
    """(суммы районов по сбору, строки водителей по районам, книга дня)."""
    a = await own._cash_amounts(day, list(orders))
    rows = await cash_driver.rows(day, list(orders))
    book = (await fr._spend([day]))[day]
    return a, rows, book


def сходится(a, rows, book):
    """Три места об одном: у каждого района сумма дня = сумма строк, расход
    района в книге = расход района в сборе (вместе с безналом)."""
    плохо = [OFFICE_CODES[o] for o in OFFICE_IDS
             if a[o]["hand"] != sum(r["cash_app"] for r in rows.get(o) or [])
             or a[o]["spend"] + a[o]["spend_card"] != (book["spend_by"].get(o) or 0)]
    if book["spend_by"].get(""):
        плохо.append("без района")
    return плохо


async def main():
    db._db = AsyncMongoMockClient()["ambar_trainee"]
    bizday.biz_day = lambda *a, **k: NOW["day"]
    fr._biz_day = lambda *a, **k: NOW["day"]
    er._biz_day = lambda *a, **k: NOW["day"]
    async def _note(day, who, what, detail="", shown=""):
        if day < NOW["day"]:
            NOTES.append((day, who, what, detail))
    backdate.notify = _note
    # Реестр — настоящий: водители из базы поверх расписания из кода.
    for n, d in ((НАСТ, D1), (НАСТ2, D2), (ВОД3, D3)):
        await db.driver_add(n, d, 1)
    await staff.sync(force=True)
    T = NOW["day"]

    print("── периоды: время учеником без оклада ─────────────────────────")
    W = [{"from": "2026-12-01", "to": "2026-12-15", "tr": True}, {"from": "2026-12-15", "to": ""}]
    eq("отметка ученика переживает чистку периодов", pay.work_clean(W)[0].get("tr"), True)
    eq("периоды в порядке: ученик по 15-е, водитель с 15-го", pay.work_error(pay.work_clean(W)), "")
    w = pay.work_in(W, M)
    eq("оклад — за 17 дней водителем из 31", (w["days"], w["of"], w["spans"]), (17, 31, [["2026-12-15", "2026-12-31"]]))
    wt = getattr(pay, "work_tr", lambda *a: {})(W, M)
    eq("учеником — 14 дней, с 1-го по 14-е", (wt.get("days"), wt.get("spans")), (14, [["2026-12-01", "2026-12-14"]]))
    eq("14-го он ученик", pay.work_now(W, "2026-12-14").get("tr"), True)
    x = pay.work_now(W, "2026-12-15")
    eq("15-го — уже водитель, первый день", (x["on"], x.get("tr"), x["since"], x["day_n"]), (True, False, "2026-12-15", 1))
    r = pay.person_month({"name": "Х", "work": W}, M, {"rate": 1000, "unit": "month", "cur": "USD"}, 0, [], [], 3.67)
    eq("оклад 1 000 $ за месяц повышения — 17/31, а не весь", (r["accrued"], r["work_days"], r.get("tr_days")),
       (round(1000 * 3.67 * 17 / 31, 2), 17, 14))
    r = pay.person_month({"name": "Х", "work": [{"from": "2026-12-01", "to": "", "tr": True}]}, M,
                         {"rate": 1000, "unit": "month", "cur": "USD"}, 0, [], [], 3.67)
    eq("ученик весь месяц — начислено 0, дней оклада 0, учеником 31", (r["accrued"], r["work_days"], r.get("tr_days")), (0, 0, 31))
    eq("«уехал» у ученика — период остаётся периодом ученика",
       pay.work_apply([{"from": "2026-12-01", "to": "", "tr": True}], "end", "2026-12-20")[0],
       [{"from": "2026-12-01", "to": "2026-12-20", "tr": True}])
    eq("поправили день — отметка на месте",
       pay.work_apply([{"from": "2026-12-01", "to": "", "tr": True}], "set", i=0, a="2026-12-03", b="")[0],
       [{"from": "2026-12-03", "to": "", "tr": True}])
    eq("у водителя периоды как были", pay.work_apply([{"from": "2026-05-10", "to": ""}], "end", "2026-11-20")[0],
       [{"from": "2026-05-10", "to": "2026-11-20"}])
    import tenure
    eq("стаж для премии — с дня, когда стал водителем", tenure.period(W).get("from"), "2026-12-15")
    eq("питание: ученик 40, выключенный день 0, водителя meal_off не касается",
       (staff.meal_of({"working": False, "trainee": True}), staff.meal_of({"working": False, "trainee": True, "meal_off": True}),
        staff.meal_of({"working": True, "meal_off": True})), (40, 0, 80))

    print("── запись дня ученика: книга, сбор и строки — об одном ────────")
    # Без ручек: запись ученика лежит в базе, как её заводит программа.
    ДЕНЬ0 = "2026-12-09"
    await db._db.driver_days.insert_many([
        {"day": ДЕНЬ0, "driver": НАСТ, "working": True},
        {"day": ДЕНЬ0, "driver": "Тест-ученик 0", "working": False, "trainee": True, "district": D1, "mentor": НАСТ}])
    a, rows, book = await деньги(ДЕНЬ0, [заказ("1", НАСТ, D1, 500, ДЕНЬ0)])
    eq("сбор: у района наставника расход 80 + 40", a[D1]["spend"], 120)
    eq("сбор: район сдаёт 500 − 80 − 40", a[D1]["hand"], 380)
    eq("сбор: питание ученика строкой «ученик»",
       [(i["who"], i["amount"], i["note"]) for i in a[D1]["items"] if i["who"] == "Тест-ученик 0"],
       [("Тест-ученик 0", 40, "ученик")])
    eq("строки района: наставник 420 и ученик −40",
       sorted((r["name"], r["cash_app"], bool(r.get("trainee"))) for r in rows[D1]),
       [("Тест-наставник", 420, False), ("Тест-ученик 0", -40, True)])
    eq("книга: расход дня 120, весь — за районом наставника", (book["spend"], book["spend_by"]), (120, {D1: 120}))
    eq("у каждого района сумма дня = сумма строк = книга", сходится(a, rows, book), [])
    await db._db.driver_days.delete_many({"day": ДЕНЬ0})

    if trainee is None:
        for x in ("завести ученика", "питание по дням", "выключить день", "район за наставником", "ведомость",
                  "повышение", "архив и возврат", "визы и команда"):
            нет(x)
        return итог()

    print("── завести ученика ────────────────────────────────────────────")
    st, r = await post(tr.handle_add, {"name": У1, "day": сдвиг(T, -3), "mentor": НАСТ})
    d = await doc(У1)
    eq("заведён: роль ученика, период с дня приезда с отметкой",
       (st, d.get("role"), d.get("work")), (200, "trainee", [{"from": сдвиг(T, -3), "to": "", "tr": True}]))
    eq("наставник записан, питание — с сегодня, не с приезда",
       ((d.get("trainee") or {}).get("mentor"), (d.get("trainee") or {}).get("since")), (НАСТ, T))
    eq("прошедшие три дня не досчитаны: запись дня одна, сегодняшняя", await дни(У1), [T])
    x = await день(T, У1)
    eq("запись: 40 как «дома», район и наставник — в ней самой",
       (x.get("working"), x.get("trainee"), x.get("district"), x.get("mentor"), staff.meal_of(x)), (False, True, D1, НАСТ, 40))
    eq("в ответе — страница ученика и книга", (r["trainee"]["name"], r["trainee"]["district_code"], bool(r.get("book"))),
       (У1, OFFICE_CODES[D1], True))
    eq("в реестре водителей его нет", (У1 in staff.all_driver_names(), У1 in own._roster_names()), (False, False))
    eq("на странице: он здесь, дня отъезда нет", (r["trainee"].get("away"), r["trainee"].get("gone"), r["trainee"].get("now")), (False, "", True))
    st, r = await post(tr.handle_add, {"name": У1, "mentor": НАСТ})
    eq("то же имя второй раз — нельзя", (st, r.get("error"), r.get("whose")), (409, "name_taken", "person"))
    st, r = await post(tr.handle_add, {"name": "  тест-НАСТАВНИК ", "district": D2})
    eq("имя водителя (другой регистр, пробелы) — нельзя", (st, r.get("whose")), (409, "driver"))
    st, r = await post(tr.handle_add, {"name": staff.operator_names()[0], "district": D2})
    eq("имя оператора — нельзя", (st, r.get("whose")), (409, "operator"))
    st, r = await post(tr.handle_add, {"name": "Тест-никто"})
    eq("ни наставника, ни района — нельзя", (st, r.get("error")), (400, "unknown_district"))
    st, r = await post(tr.handle_add, {"name": "Тест-никто", "mentor": "Тест-кого-нет"})
    eq("наставник не из водителей — нельзя", (st, r.get("error")), (400, "unknown_mentor"))
    st, r = await post(tr.handle_add, {"name": "Т", "district": D2})
    eq("имя из одной буквы — нельзя", (st, r.get("error")), (400, "bad_name"))
    eq("отказы никого не завели", await doc("Тест-никто"), {})
    st, r = await post(tr.handle_add, {"name": У2, "district": D2})
    eq("без наставника — район руками", (st, r["trainee"]["mentor"], r["trainee"]["district"]), (200, "", D2))
    st, r = await post(fr.handle_pay_person, {"name": "Тест-руками", "role": "trainee", "month": M})
    eq("«Новый сотрудник» с ролью ученика — нельзя", (st, r.get("error")), (400, "bad_role"))

    print("── 40 в день: район, книга, сбор ──────────────────────────────")
    await db.save_driver_day(T, НАСТ, {"working": True})
    a, rows, book = await деньги(T, [заказ("2", НАСТ, D1, 700, T)])
    eq("район наставника: 700 − 80 − 40 = 580", (a[D1]["spend"], a[D1]["hand"]), (120, 580))
    eq("район без наставника: день не пустой, сдать −40", (a[D2]["spend"], a[D2]["hand"], a[D2]["empty"]), (40, -40, False))
    eq("ученики района названы", (a[D1].get("trainees"), a[D2].get("trainees")), ([У1], [У2]))
    eq("водителей района ученик не пополнил", У1 in a[D1]["drivers"], False)
    eq("у каждого района сумма дня = сумма строк = книга", сходится(a, rows, book), [])
    eq("книга: питание учеников — в расходе своих районов", (book["spend"], book["spend_by"]), (160, {D1: 120, D2: 40}))
    wait, got = own.cash_split(a, {})
    eq("сбор ждёт оба района", sorted(wait), sorted([OFFICE_CODES[D1], OFFICE_CODES[D2]]))
    sp = await own._drivers_spend(bizday.day_start(T), bizday.day_start(T) + timedelta(days=1))
    eq("«Обзор»: 160 за день, ученики — не «выходные»",
       (sp["total"], sp["days_working"], sp["days_off"], sp.get("days_trainee")), (160, 1, 0, 2))
    eq("«Обзор»: по районам", {k: v for k, v in sp["by_district"].items() if v}, {D1: 120, D2: 40})
    st, r = await get(er.handle_day, f"day={T}")
    ур = {x["name"]: x for x in r["drivers"]}
    eq("«Расходы» дня: ученик строкой с отметкой, 40, район наставника",
       (ур[У1].get("trainee"), ур[У1]["meal"], ур[У1]["district"], ур[У1].get("mentor")), (True, 40, D1, НАСТ))
    eq("«Расходы» дня: у строки ученика свой id, не пустой и не как у водителя",
       (ур[У1].get("id"), ур[У2].get("id"), len({x.get("id") for x in r["drivers"]}) == len(r["drivers"])), ("tr-" + У1, "tr-" + У2, True))
    eq("«Расходы» дня: итог питания 160; «дома» — ноль, учеников двое",
       (r["totals"]["meal"], r["totals"]["off"], r["totals"]["working"], r["totals"].get("trainees")), (160, 0, 1, 2))
    st, r = await get(er.handle_month, f"month={M}")
    мес = [i for i in r["items"] if i["driver"] == У1]
    eq("«Расходы» месяца: питание ученика с отметкой и районом",
       [(i["kind"], i["amount"], i["district"], i.get("trainee")) for i in мес], [("meal", 40, D1, True)])
    чел = next(p for p in r["drivers"] if p["name"] == У1)
    eq("«Расходы» месяца: ученик в людях — не «уехавший»", (чел.get("trainee"), чел["away"]), (True, False))
    st, r = await post(er.handle_working, {"driver": У1, "working": True, "day": T})
    eq("отметить ученика «на смене» нельзя: он не водитель", (st, r.get("error")), (400, "unknown_driver"))

    print("── новые сутки и круг записей ─────────────────────────────────")
    NOW["day"] = T2 = сдвиг(T, 1)
    out = await trainee.sync()
    eq("круг завёл запись каждому ученику", sorted(out["added"]), [(У1, T2), (У2, T2)])
    out = await trainee.sync()
    eq("второй круг ничего не меняет", (out["added"], out["dropped"], out["moved"]), ([], [], []))
    eq("у ученика два дня", await дни(У1), [T, T2])

    print("── выключить день и вернуть ───────────────────────────────────")
    st, r = await post(tr.handle_meal, {"name": У1, "day": T, "on": False})
    eq("вчерашний день выключен", (st, [(x["day"], x["on"], x["amount"]) for x in r["trainee"]["days"]]),
       (200, [(T2, True, 40), (T, False, 0)]))
    eq("итог страницы: 40 за один день, один выключен", (r["trainee"]["total"], r["trainee"]["n_on"], r["trainee"]["n_off"]), (40, 1, 1))
    eq("прошедший день — «правка задним числом»", [(n[0], n[2]) for n in NOTES], [(T, "питание ученика")])
    a, rows, book = await деньги(T, [заказ("2", НАСТ, D1, 700, T)])
    eq("за выключенный день района: 700 − 80, без ученика", (a[D1]["spend"], a[D1]["hand"], a[D1].get("trainees")), (80, 620, []))
    eq("строки ученика за этот день нет", [r_["name"] for r_ in rows[D1]], [НАСТ])
    eq("сходится и без него", сходится(a, rows, book), [])
    await trainee.sync()
    eq("круг выключенный день не трогает", (await день(T, У1)).get("meal_off"), True)
    st, r = await post(tr.handle_meal, {"name": У1, "day": T, "on": True})
    eq("день возвращён", (st, r["trainee"]["total"], (await день(T, У1)).get("meal_off")), (200, 80, None))
    a, rows, book = await деньги(T, [заказ("2", НАСТ, D1, 700, T)])
    eq("и район снова сдаёт 580", (a[D1]["hand"], сходится(a, rows, book)), (580, []))
    st, r = await post(tr.handle_meal, {"name": У1, "day": сдвиг(T, -1), "on": False})
    eq("день, за который записи нет, не выключить", (st, r.get("error")), (404, "no_day"))
    st, r = await post(tr.handle_meal, {"name": НАСТ, "day": T, "on": False})
    eq("питание водителя этой ручкой не выключить", (st, (await день(T, НАСТ)).get("meal_off")), (404, None))
    st, r = await get(tr.handle_card, "name=" + НАСТ.replace(" ", "%20"))
    eq("страницы ученика у водителя нет", st, 404)

    print("── район — за наставником ─────────────────────────────────────")
    await db.driver_add(НАСТ, D4, 1)                          # наставника переставили
    await staff.sync(force=True)
    out = await trainee.sync()
    eq("сегодняшняя запись ушла за наставником", (out["moved"], (await день(T2, У1)).get("district")), ([(У1, T2)], D4))
    eq("вчерашняя осталась, где была", (await день(T, У1)).get("district"), D1)
    st, r = await post(tr.handle_set, {"name": У1, "mentor": НАСТ2})
    eq("сменили наставника — район его", (st, r["trainee"]["mentor"], r["trainee"]["district"]), (200, НАСТ2, D2))
    x = await день(T2, У1)
    eq("сегодняшняя запись — с новым наставником и районом", (x.get("mentor"), x.get("district")), (НАСТ2, D2))
    st, r = await post(tr.handle_set, {"name": У1, "mentor": "", "district": D3})
    eq("без наставника — район руками", (st, r["trainee"]["mentor"], r["trainee"]["district"], (await день(T2, У1)).get("district")),
       (200, "", D3, D3))
    st, r = await post(tr.handle_set, {"name": У1, "mentor": НАСТ})
    eq("вернули наставника", (st, (await день(T2, У1)).get("district")), (200, D4))
    st, r = await post(tr.handle_set, {"name": НАСТ, "mentor": НАСТ2})
    eq("водителю наставника не назначить", (st, r.get("error")), (404, "unknown_trainee"))
    await db.driver_add(НАСТ, D1, 1); await staff.sync(force=True); await trainee.sync()

    print("── ведомость ──────────────────────────────────────────────────")
    await db.fin_pay_month_set(M, НАСТ, {"rate": 3000, "unit": "month", "cur": "AED"})
    b = await fr.build(M)
    p = next(x for x in b["pay"]["people"] if x["name"] == У1)
    eq("ученик — в разделе «Ученики», начислено 0", (p["role"], p["accrued"], p["to_pay"], p["work_days"]), ("trainee", 0, 0, 0))
    eq("раздел «Ученики» назван, последним", b["pay"]["roles"][-1], {"id": "trainee", "t": "Ученики"})
    eq("у строки — наставник, район и питание месяца",
       {k: p["trainee"][k] for k in ("mentor", "district", "now", "meal_days", "meal_off", "meal_sum")},
       {"mentor": НАСТ, "district": D1, "now": True, "meal_days": 2, "meal_off": 0, "meal_sum": 80})
    eq("ученики стоят после водителей", [x["role"] for x in b["pay"]["people"]][-2:], ["trainee", "trainee"])
    plan = await fr._pay_plan(M, 31, 3.67)
    eq("в фонде зарплат ученика нет", У1 in {x["name"] for x in plan["people"]}, False)
    лист = await fr._tenure_list(T2)
    eq("в листе премий ученика нет", У1 in {x["name"] for x in лист["people"]}, False)
    eq("в отъезде он не числится", (staff.is_away(У1), b["pay"]["archived"]), (False, 0))

    print("── повышение ──────────────────────────────────────────────────")
    cid = await db.car_add("Тест-машина", "белая", "T 00001", 1)
    st, r = await post(tr.handle_promote, {"name": У1, "district": D3, "car": cid, "month": M})
    d = await doc(У1)
    eq("стал водителем: роль ученика снята", (st, d.get("role")), (200, None))
    eq("периоды: учеником по сегодня, водителем с сегодня",
       d.get("work"), [{"from": сдвиг(T, -3), "to": T2, "tr": True}, {"from": T2, "to": ""}])
    eq("в реестре водителей, в выбранном районе",
       (У1 in staff.driver_names(), staff.district_map().get(У1), У1 in staff.DISTRICT_DRIVERS.get(D3, [])), (True, D3, True))
    eq("ссылка на приложение — как у всех водителей",
       (r["link"].startswith("https://t.me/test_driver_bot?start=drv_"), len(r["code"]), r["link"].endswith(r["code"]), bool(r["until"])),
       (True, 8, True, True))
    eq("код лежит у водителя, телефон не привязан",
       ((await db.get_driver_by_code(r["code"])) or {}).get("name"), У1)
    eq("машина закреплена", (r["car"], r["car_error"], next(c for c in await db.cars_fleet() if c["_id"] == cid).get("driver")),
       (cid, "", У1))
    eq("в ответе — книга и штат; в штате он водитель, не ученик",
       (bool(r.get("book")), У1 in [x["name"] for x in r["staff"]["drivers"]], У1 in [x["name"] for x in r["staff"]["trainees"]]),
       (True, True, False))
    x = await день(T2, У1)
    eq("сегодняшняя запись — уже не ученика: «дома», 40", (x.get("trainee"), x.get("district"), x.get("working"), staff.meal_of(x)),
       (None, None, False, 40))
    await trainee.sync()
    eq("круг её не трогает и новой не заводит", (await дни(У1), (await день(T2, У1)).get("trainee")), ([T, T2], None))
    a, rows, book = await деньги(T2)
    eq("сегодня его 40 — за новым районом, один раз", (a[D3]["spend"], a[D1]["spend"], a[D3]["hand"]), (40, 0, -40))
    eq("сходится", сходится(a, rows, book), [])
    st, r2 = await post(er.handle_working, {"driver": У1, "working": True, "day": T2})
    a, rows, book = await деньги(T2)
    eq("отметили на смене — 80, а не 40 + 80", (st, a[D3]["spend"], book["spend_by"].get(D3)), (200, 80, 80))
    a, rows, book = await деньги(T, [заказ("2", НАСТ, D1, 700, T)])
    eq("вчерашний день ученика остался за районом наставника", (a[D1]["spend"], a[D3]["spend"], a[D1]["hand"]), (120, 0, 580))
    eq("и сходится", сходится(a, rows, book), [])
    eq("его строка за вчера — в прежнем районе, с отметкой ученика",
       [(x["name"], x["cash_app"], x.get("trainee")) for x in rows[D1] if x["name"] == У1], [(У1, -40, True)])
    st, r2 = await post(er.handle_working, {"driver": У1, "working": True, "day": T})
    eq("день, прожитый учеником, как день водителя не отметить", (st, r2.get("error"), (await день(T, У1)).get("working")),
       (409, "trainee_day", False))
    st, r2 = await get(er.handle_day, f"day={T}")
    ур = {x["name"]: x for x in r2["drivers"]}
    eq("«Расходы» за вчера: он — ученик, в прежнем районе, один раз",
       (ур[У1].get("trainee"), ур[У1]["district"], sum(1 for x in r2["drivers"] if x["name"] == У1)), (True, D1, 1))
    b = await fr.build(M)
    p = next(x for x in b["pay"]["people"] if x["name"] == У1)
    eq("ведомость месяца повышения: водитель, оклад за 20 дней водителем, учеником — 4 (с приезда 8-го по 11-е)",
       (p["role"], p["work_days"], p["tr_days"], p["work_spans"]), ("driver", 20, 4, [[T2, "2026-12-31"]]))
    eq("питание учеником в строке осталось", (p["trainee"]["meal_days"], p["trainee"]["meal_sum"], p["trainee"]["promoted"]), (1, 40, T2))
    лист = await fr._tenure_list(T2)
    eq("стаж — с дня повышения", next(x["start"] for x in лист["people"] if x["name"] == У1), T2)
    st, r2 = await post(tr.handle_promote, {"name": У1, "district": D3})
    eq("повысить второй раз нельзя", (st, r2.get("error")), (409, "not_trainee"))
    st, r2 = await post(tr.handle_promote, {"name": НАСТ, "district": D3})
    eq("водителя «повысить» нельзя", (st, r2.get("error")), (409, "not_trainee"))
    st, r2 = await post(tr.handle_promote, {"name": У2, "district": "нет-такого"})
    eq("без района — нельзя", (st, r2.get("error"), (await doc(У2)).get("role")), (400, "unknown_district", "trainee"))
    st, r2 = await post(tr.handle_promote, {"name": У2, "district": D2, "car": "нет-такой"})
    eq("машины нет в списке — ничего не меняется", (st, r2.get("error"), (await doc(У2)).get("role")), (404, "unknown_car", "trainee"))
    st, r2 = await post(tr.handle_promote, {"name": У2, "district": D2, "car": cid})
    eq("машину заняли раньше — повышение состоялось, о машине сказано",
       (st, r2["car"], r2["car_error"], У2 in staff.driver_names(), bool(r2["link"])), (200, "", "changed", True, True))

    print("── завели и в тот же день повысили ────────────────────────────")
    await post(tr.handle_add, {"name": У5, "mentor": НАСТ})
    st, r = await post(tr.handle_promote, {"name": У5, "district": D1})
    eq("один обычный период с сегодня, без периода ученика", (st, (await doc(У5)).get("work")), (200, [{"from": T2, "to": ""}]))
    x = await день(T2, У5)
    eq("запись дня одна, «дома», 40", (await дни(У5), x.get("trainee"), staff.meal_of(x)), ([T2], None, 40))

    print("── выключенный сегодня день и повышение ───────────────────────")
    await post(tr.handle_add, {"name": У4, "district": D4})
    await post(tr.handle_meal, {"name": У4, "day": T2, "on": False})
    st, r = await post(tr.handle_promote, {"name": У4, "district": D4})
    x = await день(T2, У4)
    eq("выключенный день после повышения — без отметки, 0", (st, x.get("trainee"), x.get("working"), x.get("meal_off"), staff.meal_of(x)),
       (200, None, None, None, 0))

    print("── месяц, прожитый учеником целиком ───────────────────────────")
    await db.driver_add(СТАРЫЙ, D2, 1); await staff.sync(force=True)
    await db.fin_person_set(СТАРЫЙ, {"work": [{"from": "2026-11-10", "to": "2026-12-05", "tr": True}, {"from": "2026-12-05", "to": ""}],
                                    "trainee": {"mentor": НАСТ2, "district": D2, "since": "2026-11-10", "promoted": "2026-12-05"}})
    b = await fr.build("2026-11")
    p = next((x for x in b["pay"]["people"] if x["name"] == СТАРЫЙ), {})
    eq("ноябрь: он в «Учениках», 21 день, без оклада", (p.get("role"), p.get("tr_days"), p.get("work_days"), p.get("accrued")),
       ("trainee", 21, 0, 0))
    b = await fr.build(M)
    p = next((x for x in b["pay"]["people"] if x["name"] == СТАРЫЙ), {})
    eq("декабрь: водитель, 27 дней оклада и 4 учеником", (p.get("role"), p.get("work_days"), p.get("tr_days")), ("driver", 27, 4))

    print("── архив уехавших и возврат ───────────────────────────────────")
    await post(tr.handle_add, {"name": У3, "mentor": НАСТ2})
    NOW["day"] = T3 = сдвиг(T2, 1)
    await trainee.sync()
    eq("два дня питания", await дни(У3), [T2, T3])
    NOTES.clear()
    st, r = await post(fr.handle_pay_archive, {"name": У3, "day": T3, "month": M})
    eq("уехал сегодня: период закрыт, отметка ученика на месте",
       (st, (await doc(У3)).get("work")), (200, [{"from": T2, "to": T3, "tr": True}]))
    eq("за день отъезда питания нет, вчерашнее осталось", await дни(У3), [T2])
    арх = next((x for x in r["archive"] if x["name"] == У3), {})
    eq("в архиве — «ученик», с районом наставника", (арх.get("role"), арх.get("role_ru"), арх.get("district"), арх.get("gone")),
       ("trainee", "ученик", D2, T3))
    eq("среди учеников сейчас его нет", У3 in [x["name"] for x in await trainee.active()], False)
    st, c = await get(tr.handle_card, "name=" + У3.replace(" ", "%20"))
    eq("страница уехавшего: день отъезда назван, он всё ещё ученик",
       (st, c["trainee"].get("gone"), c["trainee"].get("away"), c["trainee"].get("role"), c["trainee"].get("now")), (200, T3, True, "trainee", False))
    await trainee.sync()
    eq("круг уехавшему ничего не заводит", await дни(У3), [T2])
    st, r = await post(tr.handle_promote, {"name": У3, "district": D2})
    eq("уехавшего не повысить", (st, r.get("error")), (409, "not_trainee"))
    st, r = await post(fr.handle_pay_return, {"name": У3, "day": сдвиг(T3, 2), "month": M})
    d = await doc(У3)
    eq("вернётся послезавтра — учеником", (st, d.get("work")[-1], d["trainee"]["since"]),
       (200, {"from": сдвиг(T3, 2), "to": "", "tr": True}, сдвиг(T3, 2)))
    await trainee.sync()
    eq("до возврата питания нет", await дни(У3), [T2])
    NOW["day"] = T5 = сдвиг(T3, 2)
    await trainee.sync()
    eq("в день возврата — снова 40", await дни(У3), [T2, T5])
    st, r = await post(fr.handle_pay_archive, {"name": У3, "day": T2, "month": M})
    eq("уехал задним числом, раньше, чем вернулся, — нельзя", (st, r.get("error")), (400, "end_before_start"))
    NOW["day"] = T7 = сдвиг(T5, 2)
    await trainee.sync()
    eq("три дня с возврата", await дни(У3), [T2, T5, сдвиг(T5, 1), T7])
    NOTES.clear()
    st, r = await post(fr.handle_pay_archive, {"name": У3, "day": сдвиг(T5, 1), "month": M})
    eq("уехал вчера: вчерашнее и сегодняшнее питание убрано", (st, await дни(У3)), (200, [T2, T5]))
    eq("о прошедшем дне сказано «правкой задним числом»", [(n[0], n[2]) for n in NOTES], [(сдвиг(T5, 1), "питание ученика")])

    print("── визы и команда ─────────────────────────────────────────────")
    await post(tr.handle_add, {"name": "Тест-ученик 6", "mentor": ВОД3})
    v = {x["name"]: x for x in await own._visas_view(T7)}
    eq("в визах ученик есть, с ролью и районом", (v["Тест-ученик 6"]["role"], v["Тест-ученик 6"]["code"]), ("trainee", OFFICE_CODES[D3]))
    s = await own._staff_payload()
    eq("в команде ученик — под наставником, среди водителей его нет",
       ([(x["name"], x["mentor"], x["district"]) for x in s["trainees"]], "Тест-ученик 6" in [x["name"] for x in s["drivers"]],
        any("Тест-ученик 6" in x["drivers"] for x in s["districts"])),
       ([("Тест-ученик 6", ВОД3, D3)], False, False))
    eq("телефона и ссылки у ученика нет", "Тест-ученик 6" in [x["name"] for x in s["links"]], False)

    print("── до начала учёта записей нет ────────────────────────────────")
    d6 = await doc("Тест-ученик 6")
    eq("учёт с 8-го: дни раньше не заводятся",
       trainee.due_days({**d6, "work": [{"from": "2026-12-01", "to": "", "tr": True}], "trainee": {"since": "2026-12-05"}},
                        "2026-12-10", "2026-12-08"), ["2026-12-08", "2026-12-09", "2026-12-10"])
    return итог()


def итог():
    print("\nИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
