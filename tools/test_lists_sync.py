# -*- coding: utf-8 -*-
"""«Кто на каком районе» и зарплатная ведомость — одни и те же водители.

Владелец, 27 дек 2026: «когда я листаю зарплатную ведомость, там нету [водителя]. Но он отображается
почему-то, кто на каком районе, за B3 … И когда я захожу в архив уехавших в зарплатной ведомости,
почему-то нет [его]. Но он есть в районах … Почему не синхронизировано у нас, кто на каком районе
вместе с зарплатной ведомостью?»

Откуда бралось: «Убрать из зарплат» ставит на человека пометку (hidden), и её читает только ведомость.
Водителя убрали так, а отъезд не отметили: на районе он стоит, а ни в ведомости, ни в архиве его нет.

Что проверяется — на настоящих ручках STAR, настоящем реестре водителей и базе в памяти:

  А. Случай владельца: водитель с пометкой стоит на районе — он в ведомости, в фонде «Зарплаты» и в листе
     премий, в архиве его нет; прошлые месяцы — по дням на работе. Кого на районе нет, пометка прячет, как
     и прятала: вписанный руками, уехавший, ещё не вышедший, тест-водитель, оператор.
  Б. «Убрать из зарплат» у водителя на районе — отказ с кодом района, ничего не записано; остальных
     убирают, как прежде; добавить, сменить роль — тоже как прежде.
  В. «В архив уехавших» водителя с пометкой: с района и из ведомости следующего месяца он уходит, в архиве
     стоит, месяцы, где работал, остаются с теми же деньгами; то же — днём отъезда в «Окладе»; «Вернулся» —
     снова и там, и там.
  Г. «Добавить» на страницу районов: уехавший — отказ, ничего не записано и район прежний; вернулся, выйдет
     назначенным днём, новый до первого дня, тест-водитель, совсем новый — можно; новый сразу в ведомости.
  Д. Случайные цепочки тех же нажатий: после каждого — кто на районе, тот в ведомости и в фонде; каждый
     водитель либо на районе, либо в архиве, и никогда — нигде.
  Е. Страница: отказы словами в «Бюджете» и на странице районов; ссылка для входа после отказа не выдаётся.
  Ж. Порчи сервера и страницы: каждую обязаны поймать пункты, дойдя до конца сценария.

    python3 tools/test_lists_sync.py [--без-порч]
"""
import asyncio, inspect, json, os, random, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import dotenv                                                      # noqa: E402
dotenv.load_dotenv = lambda *a, **k: False                         # имена и ключи из .env тесту не нужны
for _k in ("BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN",
           "PROMO_BOT_TOKEN", "AMBAR_GEO_BOT_TOKEN", "AMBAR_DRIVER_IDS", "AMBAR_OPERATOR_IDS", "AMBAR_SENIOR_STAR_IDS"):
    os.environ.pop(_k, None)
os.environ.update(MONGO_URI="", AMBAR_OWNER_IDS="1")
import logging
logging.disable(logging.CRITICAL)
from aiohttp.test_utils import make_mocked_request                  # noqa: E402
from mongomock_motor import AsyncMongoMockClient                    # noqa: E402
import bizday, db, config_staff as staff                            # noqa: E402
import finance_routes as fr, owner_routes as owr                    # noqa: E402
import test_fin_done_flow as DF                                     # noqa: E402 — вырезать функции страницы
from config_offices import OFFICE_IDS, OFFICE_CODES                 # noqa: E402

PAGE = os.path.join(ROOT, "owner", "index.html")
FAIL, ВСЕГО, ТИХО = [], [0], [False]
СЕГ, МЕС, ПРОШЛЫЙ = "2026-12-16", "2026-12", "2026-11"
Р = {OFFICE_CODES[d]: d for d in OFFICE_IDS}                        # «B3» → id района
Б1, Б2, Б3, Б4 = (Р[k] for k in ("B1", "B2", "B3", "B4"))
ДЕНЬ = [СЕГ]


def eq(name, got, want):
    ok = got == want
    if not ТИХО[0]:
        ВСЕГО[0] += 1
        print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)


def раздел(t):
    if not ТИХО[0]: print(t)


# ── Мир: чистая база, настоящий реестр, настоящие ручки ──────────────────────
async def мир():
    db._db = AsyncMongoMockClient()["lists"]
    ДЕНЬ[0] = СЕГ
    fr._biz_day = bizday.biz_day = lambda *a, **k: ДЕНЬ[0]
    staff._CODE_DRIVER_AT, staff._ENV_DRIVER_IDS = {}, {}
    staff._CODE_DRIVERS = {d: [] for d in OFFICE_IDS}
    staff.AWAY.clear(); staff._AWAY_IDS.clear(); staff._ALL_DRIVERS.clear(); staff._HIDDEN.clear()
    staff._ROSTER.update(rows=[], test={}, gone={}, at=0.0)
    staff.SENIOR_OPERATORS = []
    staff.operators = lambda: [{"id": "o1", "name": "Тест-оператор", "senior": False, "telegram_id": None,
                                "districts": [Б1], "drivers": []}]
    staff.operator_names = lambda: ["Тест-оператор"]
    await staff.sync(force=True)


async def водитель(имя, район, *, test=False, оклад=3000, **запись):
    """В реестре (на районе) и в зарплатах, как лежит в базе."""
    if район:
        await db.driver_add(имя, район, 1, test)
    if запись:
        await db.fin_person_set(имя, запись)
    if оклад:
        await db.fin_pay_month_set("2026-09", имя, {"rate": оклад, "unit": "month", "cur": "AED"})
    await staff.sync(force=True)


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def зови(h, метод="POST", **body):
    r = make_mocked_request(метод, "/x"); r["owner_id"] = 1
    r._read_bytes = json.dumps({"as": "Т", **body}).encode()
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


def убрать(имя, **k): return зови(fr.handle_pay_person, name=имя, hidden=True, month=МЕС, **k)
def в_архив(имя, day=None, **k): return зови(fr.handle_pay_archive, name=имя, day=day or ДЕНЬ[0], month=МЕС, **k)
def вернулся(имя, day=None): return зови(fr.handle_pay_return, name=имя, day=day or ДЕНЬ[0], month=МЕС)
def на_район(имя, район, **k): return зови(owr.handle_drivers_add, name=имя, district=район, **k)


async def районы():
    """{код района: [водители]} — то, что рисует «Кто на каком районе»."""
    await staff.sync(force=True)
    d = await owr._staff_payload()
    return {x["code"]: sorted(x["drivers"]) for x in d["districts"] if x["drivers"]}


async def стоят():
    return {n for v in (await районы()).values() for n in v}


async def ведомость(месяц=None):
    return {p["name"]: p for p in (await fr.build(месяц or ДЕНЬ[0][:7]))["pay"]["people"]}


async def фонд(месяц=None):
    return {p["name"] for p in (await fr.pay_month(месяц or ДЕНЬ[0][:7]))["people"]}


async def премии():
    return {p["name"] for p in (await fr._tenure_list(ДЕНЬ[0]))["people"]}


async def архив():
    return [p["name"] for p in await fr._archive_list()]


async def запись(имя):
    d = await db._db.fin_people.find_one({"_id": имя}) or {}
    return {k: v for k, v in d.items() if k not in ("at", "created", "by")}


async def следы():
    """Всё, что записано о людях: отказ не должен оставить следа."""
    return {c: sorted(json.dumps({k: v for k, v in x.items()}, default=str, sort_keys=True, ensure_ascii=False)
                      for x in await db._db[c].find({}).to_list(500)) for c in ("fin_people", "drivers", "fin_pay_months")}


СТАРЫЙ, ПОМЕЧЕН, ОБЫЧНЫЙ, УЕХАЛ, ЖДЁМ, ТЕСТОВЫЙ, МОЙЩИК, ДИР = (
    "Тест-старый", "Тест-помечен", "Тест-обычный", "Тест-уехал", "Тест-ждём", "Тест-водитель", "Тест-мойщик", "Тест-директор")


async def команда():
    await мир()
    await водитель(СТАРЫЙ, Б3, hidden=True)                                                        # старая запись: пометка, периодов нет
    await водитель(ПОМЕЧЕН, Б3, hidden=True, hidden_from="2026-12", work=[{"from": "2026-11-10", "to": ""}])
    await водитель(ОБЫЧНЫЙ, Б1, work=[{"from": "2026-10-01", "to": ""}])
    await водитель(УЕХАЛ, Б2, hidden=True, work=[{"from": "2026-10-01", "to": "2026-12-05"}])
    await водитель(ЖДЁМ, Б2, hidden=True, work=[{"from": "2026-12-20", "to": ""}])
    await водитель(ТЕСТОВЫЙ, Б1, test=True, hidden=True)
    await водитель(МОЙЩИК, "", role="other", manual=True, hidden=True)
    await водитель(ДИР, "", role="other", manual=True)
    await водитель("Тест-оператор", "", role="operator", hidden=True)


async def случай_владельца():
    раздел("── А. На районе стоит, а в ведомости пометка ──────────────────────────")
    await команда()
    eq("«Кто на каком районе»: на B3 оба с пометкой, уехавшего и ещё не вышедшего нет", await районы(),
       {"B1": [ОБЫЧНЫЙ], "B3": sorted([СТАРЫЙ, ПОМЕЧЕН])})
    в = await ведомость()
    eq("в ведомости декабря — все трое с районов и директор; остальных пометка прячет, как и прятала", sorted(в),
       sorted([СТАРЫЙ, ПОМЕЧЕН, ОБЫЧНЫЙ, ДИР]))
    eq("в фонде «Зарплаты» бюджета — те же", sorted(await фонд()), sorted([СТАРЫЙ, ПОМЕЧЕН, ОБЫЧНЫЙ, ДИР]))
    eq("в листе премий — водители с районов", sorted(await премии()), sorted([СТАРЫЙ, ПОМЕЧЕН, ОБЫЧНЫЙ]))
    eq("в архиве — уехавший и ещё не вышедший, с районов — никого", sorted(await архив()), sorted([УЕХАЛ, ЖДЁМ]))
    н = await ведомость(ПРОШЛЫЙ)
    н1, в1 = н.get(ПОМЕЧЕН, {}), в.get(ПОМЕЧЕН, {})
    eq("ноябрь: вышел 10-го — 21 день и 2 100 из 3 000", (н1.get("work_days"), н1.get("accrued")), (21, 2100))
    eq("октябрь: ещё не работал — строки нет", ПОМЕЧЕН in await ведомость("2026-10"), False)
    eq("уехавшего с пометкой нет и в ноябре, хотя он тогда работал (как и было)", УЕХАЛ in н, False)
    eq("в строке он водитель, и вписанным руками не считается", (в1.get("role"), в1.get("manual")), ("driver", False))
    # день отъезда настал — на районе его уже нет, и пометка снова прячет
    await db.fin_person_set(ПОМЕЧЕН, {"work": [{"from": "2026-11-10", "to": СЕГ}]})
    eq("уехал сегодня, а пометка стоит — ни на районе, ни в ведомости, в архиве есть",
       (ПОМЕЧЕН in await стоят(), ПОМЕЧЕН in await ведомость(), ПОМЕЧЕН in await архив()), (False, False, True))
    ДЕНЬ[0] = "2026-12-20"
    eq("20 декабря первый рабочий день — он на районе и сразу в ведомости, пометка не мешает",
       (ЖДЁМ in await стоят(), (await ведомость()).get(ЖДЁМ, {}).get("work_days"), ЖДЁМ in await архив()), (True, 12, False))
    ДЕНЬ[0] = СЕГ


async def убрать_из_зарплат():
    раздел("── Б. «Убрать из зарплат» ───────────────────────────────────────────────")
    await команда()
    было = await следы()
    код, r = await убрать(ОБЫЧНЫЙ)
    eq("водителя с района убрать нельзя: отказ и код района", (код, r.get("error"), r.get("code"), "book" in r),
       (409, "on_district", "B1", False))
    код, r = await убрать(СТАРЫЙ, role="driver")
    eq("и того, на ком пометка уже стоит", (код, r.get("error"), r.get("code")), (409, "on_district", "B3"))
    eq("не записано ничего", await следы() == было, True)
    eq("на районе и в ведомости он по-прежнему", (ОБЫЧНЫЙ in await стоят(), ОБЫЧНЫЙ in await ведомость()), (True, True))
    for имя, кто in ((ДИР, "вписанного руками"), (УЕХАЛ, "уехавшего"), (ЖДЁМ, "ещё не вышедшего"),
                     (ТЕСТОВЫЙ, "тест-водителя"), ("Тест-оператор", "оператора")):
        await db.fin_person_set(имя, {"hidden": False})
        код, r = await убрать(имя)
        eq(f"{кто} убирают, как прежде", (код, (await запись(имя)).get("hidden"), имя in await ведомость()), (200, True, False))
    eq("убранный уехавший — в архиве", УЕХАЛ in await архив(), True)
    код, r = await зови(fr.handle_pay_person, name=ОБЫЧНЫЙ, role="driver", note="ночь", month=МЕС)
    eq("роль и заметку водителю с района правят, как прежде", (код, (await запись(ОБЫЧНЫЙ)).get("note")), (200, "ночь"))
    код, r = await зови(fr.handle_pay_person, name=СТАРЫЙ, role="driver", month=МЕС)
    eq("«Новый сотрудник» с тем же именем — пометка снята", (код, (await запись(СТАРЫЙ)).get("hidden"), СТАРЫЙ in await ведомость()),
       (200, False, True))


async def архив_и_возврат():
    раздел("── В. «В архив уехавших» и «Вернулся» ───────────────────────────────────")
    await команда()
    до = (await ведомость(ПРОШЛЫЙ)).get(ПОМЕЧЕН, {})
    код, r = await в_архив(ПОМЕЧЕН, "2026-12-11")
    з = await запись(ПОМЕЧЕН)
    eq("водителя с пометкой отправляют в архив: период закрыт, пометка и её след сняты",
       (код, з.get("work"), "hidden" in з, "hidden_from" in з), (200, [{"from": "2026-11-10", "to": "2026-12-11"}], False, False))
    eq("с района ушёл, в архиве стоит", (await районы(), ПОМЕЧЕН in await архив()), ({"B1": [ОБЫЧНЫЙ], "B3": [СТАРЫЙ]}, True))
    в = (await ведомость()).get(ПОМЕЧЕН, {})
    eq("декабрь, где он отработал 10 дней из 31, остаётся: 967,74 из 3 000", (в.get("work_days"), в.get("accrued")), (10, 967.74))
    после = (await ведомость(ПРОШЛЫЙ)).get(ПОМЕЧЕН, {})
    деньги = lambda x: [x.get(k) for k in ("work_days", "accrued", "left")]                       # noqa: E731
    eq("ноябрь — с теми же деньгами, что и до архива", (деньги(до), деньги(после)), ([21, 2100, 2100], [21, 2100, 2100]))
    eq("в январе его нет", ПОМЕЧЕН in await ведомость("2027-01"), False)
    код, r = await вернулся(ПОМЕЧЕН)
    eq("«Вернулся» — снова на своём районе, в ведомости и не в архиве",
       (код, (await районы()).get("B3"), ПОМЕЧЕН in await ведомость(), ПОМЕЧЕН in await архив()), (200, sorted([СТАРЫЙ, ПОМЕЧЕН]), True, False))

    # то же днём отъезда в «Окладе»
    await команда()
    код, _ = await зови(fr.handle_pay_work, name=ПОМЕЧЕН, action="end", day="2026-12-11", month=МЕС)
    eq("«Уезжает» в «Окладе» — то же: пометка снята, месяцы работы на месте",
       (код, "hidden" in await запись(ПОМЕЧЕН), (await ведомость()).get(ПОМЕЧЕН, {}).get("work_days"), ПОМЕЧЕН in await стоят()), (200, False, 10, False))
    код, _ = await зови(fr.handle_pay_work, name=УЕХАЛ, action="start", day=СЕГ, month=МЕС)
    eq("«Вышел на работу» в «Окладе» у уехавшего с пометкой — на районе и в ведомости, прошлый приезд тоже виден",
       (код, "hidden" in await запись(УЕХАЛ), УЕХАЛ in await стоят(), (await ведомость()).get(УЕХАЛ, {}).get("work_days"),
        УЕХАЛ in await ведомость(ПРОШЛЫЙ)), (200, False, True, 20, True))
    код, _ = await зови(fr.handle_pay_work, name=ЖДЁМ, action="set", i=0, **{"from": "2026-12-25", "to": ""}, month=МЕС)
    eq("ещё не вышедшему перенесли первый день — пометку не трогаем", (код, (await запись(ЖДЁМ)).get("hidden")), (200, True))
    код, _ = await зови(fr.handle_pay_work, name=МОЙЩИК, action="start", day="2026-12-01", month=МЕС)
    eq("не водитель: периоды правят, пометка на месте", (код, (await запись(МОЙЩИК)).get("hidden"), МОЙЩИК in await ведомость()), (200, True, False))
    код, r = await в_архив(МОЙЩИК)
    eq("убранного не-водителя в архив не отправить — как прежде", (код, r.get("error")), (404, "unknown_person"))


async def добавить_на_район():
    раздел("── Г. «Добавить» на странице районов ────────────────────────────────────")
    await команда()
    было = await следы()
    код, r = await на_район(УЕХАЛ, Б4)
    eq("уехавшего на район не поставить: отказ и день отъезда", (код, r), (409, {"error": "away", "gone": "2026-12-05"}))
    eq("не записано ничего, район в реестре прежний", (await следы() == было, staff.base_district(УЕХАЛ)), (True, Б2))
    await db.fin_person_set("Тест-бывший", {"role": "driver", "manual": True, "work": [{"from": "2026-10-01", "to": "2026-11-01"}]})
    код, r = await на_район("  Тест-бывший ", Б4)
    eq("и того, кто на районе не стоял, а в архиве есть", (код, r.get("error"), await db._db.drivers.find_one({"name": "Тест-бывший"})), (409, "away", None))
    await вернулся(УЕХАЛ)
    eq("нажали «Вернулся» — он на своём районе сам, добавлять не надо", (await районы()).get("B2"), [УЕХАЛ])
    код, r = await на_район(УЕХАЛ, Б4)
    eq("вернувшегося переставить можно", (код, {d["code"]: d["drivers"] for d in r["districts"] if d["drivers"]}.get("B4")), (200, [УЕХАЛ]))
    код, _ = await на_район(ЖДЁМ, Б4)
    eq("новому, чей первый день впереди, район ставят заранее", (код, staff.base_district(ЖДЁМ), ЖДЁМ in await стоят()), (200, Б4, False))
    await вернулся("Тест-бывший", "2026-12-18")
    код, _ = await на_район("Тест-бывший", Б1)
    eq("день выхода назначен — район тоже ставят заранее", (код, "Тест-бывший" in await стоят()), (200, False))
    ДЕНЬ[0] = "2026-12-18"
    eq("настал — он на районе и в ведомости", ("Тест-бывший" in await стоят(), "Тест-бывший" in await ведомость()), (True, True))
    ДЕНЬ[0] = СЕГ
    код, r = await на_район("Тест-новый", Б1)
    eq("совсем новый — сразу и на районе, и в ведомости", (код, "Тест-новый" in await стоят(), "Тест-новый" in await ведомость()), (200, True, True))
    await db.fin_person_set("Тест-проверка", {"work": [{"from": "2026-10-01", "to": "2026-11-01"}]})
    код, _ = await на_район("Тест-проверка", Б1, test=True)
    eq("тест-водителя архив не касается", код, 200)


async def цепочки(сколько=14, шагов=22):
    раздел("── Д. Случайные цепочки ─────────────────────────────────────────────────")
    бед, ходов, отказов, видели = [], 0, {}, set()
    for зерно in range(сколько):
        c = random.Random(20261227 + зерно)
        await мир()
        имена = [f"Тест-{i}" for i in range(1, 7)]
        for i, n in enumerate(имена[:5]):
            периоды = c.choice([None, [{"from": "2026-10-05", "to": ""}], [{"from": "2026-10-05", "to": "2026-12-03"}],
                                [{"from": "2026-12-19", "to": ""}], [{"from": "2026-10-05", "to": "2026-11-20"}, {"from": "2026-12-02", "to": ""}]])
            поля = {"work": периоды} if периоды else {}
            if c.random() < .5:
                поля["hidden"] = True
            await водитель(n, OFFICE_IDS[i % len(OFFICE_IDS)] if c.random() < .8 else "", **поля)
        for _ in range(шагов):
            n, день = c.choice(имена), (datetime.strptime(ДЕНЬ[0], "%Y-%m-%d") + timedelta(days=c.randint(-9, 4))).strftime("%Y-%m-%d")
            что = c.choice(("убрать", "убрать", "добавить", "архив", "архив", "вернулся", "вернулся", "вышел", "уехал", "район", "район", "дальше"))
            if что == "убрать": o = await убрать(n)
            elif что == "добавить": o = await зови(fr.handle_pay_person, name=n, role="driver", month=МЕС)
            elif что == "архив": o = await в_архив(n, день, **({"nopay": c.random() < .5} if c.random() < .5 else {}))
            elif что == "вернулся": o = await вернулся(n, день)
            elif что in ("вышел", "уехал"): o = await зови(fr.handle_pay_work, name=n, action="start" if что == "вышел" else "end", day=день, month=МЕС)
            elif что == "район": o = await на_район(n, c.choice(OFFICE_IDS))
            else:
                ДЕНЬ[0] = (datetime.strptime(ДЕНЬ[0], "%Y-%m-%d") + timedelta(days=c.randint(1, 3))).strftime("%Y-%m-%d"); o = (200, {})
            ходов += 1
            видели.add((что, o[0]))
            if o[0] != 200:
                отказов[o[1].get("error")] = отказов.get(o[1].get("error"), 0) + 1
            где = f"зерно {зерно}, ход {ходов}: {что} {n}"
            if o[0] >= 500:
                бед.append(f"{где} — {o}")
            на, в, ф, а = await стоят(), set(await ведомость()), await фонд(), set(await архив())
            реестр = {str(x["name"]) for x in staff.roster_rows()}
            if на - в: бед.append(f"{где} — на районе, а в ведомости нет: {sorted(на - в)}")
            if на - ф: бед.append(f"{где} — на районе, а в фонде нет: {sorted(на - ф)}")
            if на & а: бед.append(f"{где} — и на районе, и в архиве: {sorted(на & а)}")
            if реестр - на - а: бед.append(f"{где} — нигде: {sorted(реестр - на - а)}")
            if что == "район" and o[0] == 200 and n not in на | а: бед.append(f"{где} — поставили, а его не видно")
    eq(f"{сколько} цепочек по {шагов} нажатия: кто на районе — в ведомости и в фонде, и никто не пропал", бед[:4], [])
    eq("по дороге встретились оба отказа", {k for k in отказов if k in ("on_district", "away")}, {"on_district", "away"})
    eq("и удачные нажатия каждого вида", {ч for ч, k in видели if k == 200},
       {"убрать", "добавить", "архив", "вернулся", "вышел", "уехал", "район", "дальше"})


async def сервер():
    await случай_владельца()
    await убрать_из_зарплат()
    await архив_и_возврат()
    await добавить_на_район()
    await цепочки()


# ── Е. Страница ──────────────────────────────────────────────────────────────
ХОД = r"""
let TOASTS = [], REQ = [], ОТВЕТ = null, CLOSED = 0, LINKS = [], ASK = [], REND = 0;
const _toast = t => TOASTS.push(t);
const _meName = () => 'Т';
const _copy = x => JSON.parse(JSON.stringify(x));
const отказ = (status, payload) => Object.assign(new Error('HTTP ' + status), {status, payload});
const ownerApi = {ownerFetch: async (path, o) => { REQ.push([path, o && o.body]); if(ОТВЕТ instanceof Error) throw ОТВЕТ; return ОТВЕТ || {}; }};
const askDialog = async () => true;
const closePinPop = () => { CLOSED++; };
const crewLinkIssue = async (...a) => { LINKS.push(a); };
const crewRender = () => { REND++; };
const fbApply = () => {}, fbPaint = () => {}, fbBudRepaint = () => {};
const FB = {month: '2026-12', edit: null, at: {}, months: {}};
let CREW = null, CREW_D = null, CREW_ADD_D = 'x';
const поле = {value: 'Тест'};
const document = {getElementById: () => поле};
const BUD = {src: new Map([['p1', {kind: 'person', name: 'Тест'}]]), snap: {month: '2026-12'}};
const budCan = () => true;
"""


def куски(src):
    F = [DF._fn(src, h) for h in ("function budConflict(){", "function budNo(msg){", "async function budCall(path, body, method){",
                                  "function fbOnDistrict(e, name){", "async function fbPersonHideBud(name){", "async function crewLinkAddGo(){")]
    F.append(DF._fn(src, "async function budRun(c, m, v){"))
    return "\n".join(F)


ПРОГОН = r"""
(async () => {
  const out = {};
  const раз = async (имя, ответ, f) => {
    TOASTS = []; REQ = []; CLOSED = 0; LINKS = []; REND = 0; ОТВЕТ = ответ; CREW_ADD_D = 'x';
    let err = null;
    try{ await f(); }catch(e){ err = {local: !!e.local, status: e.status || null, code: e.code || null, msg: String(e.message)}; }
    out[имя] = {t: TOASTS, r: REQ, closed: CLOSED, links: LINKS, err};
  };
  const убрать = () => budRun({kind: 'remove', id: 'p1', month: '2026-12'}, '2026-12', {});
  const район = отказ(409, {error: 'on_district', code: 'B3'});
  await раз('bud', район, убрать);
  await раз('bud_ok', {book: {}}, убрать);
  await раз('bud_else', отказ(500, {error: 'x'}), убрать);
  await раз('bud_net', new TypeError('Failed to fetch'), убрать);
  await раз('nocode', отказ(409, {error: 'on_district', code: ''}), убрать);
  await раз('old', район, () => fbPersonHideBud('Тест'));
  await раз('old_else', отказ(500, {}), () => fbPersonHideBud('Тест'));
  await раз('add', отказ(409, {error: 'away', gone: '2026-12-05'}), crewLinkAddGo);
  await раз('add_else', отказ(400, {error: 'bad_name'}), crewLinkAddGo);
  await раз('add_net', new TypeError('Failed to fetch'), crewLinkAddGo);
  await раз('add_ok', {districts: []}, crewLinkAddGo);
  console.log('ИТОГ ' + JSON.stringify(out));
})().catch(e => { console.log('СБОЙ ' + (e && e.stack || e)); });
"""


def узел(src):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.js")
        open(p, "w", encoding="utf-8").write(ХОД + куски(src) + ПРОГОН)
        r = subprocess.run(["node", p], capture_output=True, text=True, timeout=60)
    for l in r.stdout.splitlines():
        if l.startswith("ИТОГ "):
            return json.loads(l[5:]), ""
    return {}, (r.stdout + r.stderr)[-400:] or "пусто"


def страница(r, сбой):
    раздел("── Е. Страница: отказы словами ──────────────────────────────────────────")
    if not r:
        eq("страница прошла сценарий", сбой, ""); return
    П, Д = "/api/owner/finance/book/pay/person", "/api/owner/drivers/add"
    СЛОВА = "Тест на районе B3 — сначала в архив уехавших"
    тело = {"name": "Тест", "hidden": True, "month": "2026-12", "as": "Т"}
    eq("«Бюджет», «Убрать из зарплат» у водителя с района: словами, записи нет, модуль не ждёт ответа",
       (r["bud"]["t"], r["bud"]["r"], r["bud"]["err"]), ([СЛОВА], [[П, тело]], {"local": True, "status": None, "code": None, "msg": СЛОВА}))
    eq("убрали — тихо", (r["bud_ok"]["t"], r["bud_ok"]["r"], r["bud_ok"]["err"]), ([], [[П, тело]], None))
    eq("другой отказ и пропавшая связь — модулю как были",
       (r["bud_else"]["t"], r["bud_else"]["err"], r["bud_net"]["t"], r["bud_net"]["err"]["local"], r["bud_net"]["err"]["msg"]),
       ([], {"local": False, "status": 500, "code": None, "msg": "HTTP 500"}, [], False, "Failed to fetch"))
    eq("код района не пришёл — фраза без него", r["nocode"]["t"], ["Тест на районе — сначала в архив уехавших"])
    eq("прежняя карточка оклада — теми же словами, другой отказ — как был", (r["old"]["t"], r["old_else"]["t"]), ([СЛОВА], ["Не удалось убрать"]))
    eq("«Добавить» уехавшего: словами, окно закрыто, ссылка не выдаётся",
       (r["add"]["t"], r["add"]["closed"], r["add"]["links"], r["add"]["r"]),
       (["Тест в архиве уехавших — сначала «Вернулся»"], 1, [], [[Д, {"name": "Тест", "district": "x", "as": "Т"}]]))
    eq("другой отказ и связь — как были", (r["add_else"]["t"], r["add_net"]["t"], r["add_else"]["links"]), (["Не удалось добавить"], ["Не удалось добавить"], []))
    eq("добавили — выдаётся ссылка", (r["add_ok"]["t"], r["add_ok"]["links"]), ([], [["Тест", False, True]]))


# ── Ж. Порчи ─────────────────────────────────────────────────────────────────
def _подмена(mod, имя, a, b):
    """Функция модуля с испорченной строкой."""
    src = inspect.getsource(getattr(mod, имя))
    assert src.count(a) == 1, (имя, a, src.count(a))
    exec(compile(src.replace(a, b), имя + "_mut", "exec"), mod.__dict__)


ПОРЧИ = (
    ("пометка прячет водителя с района, как прежде", fr, "_people", " and name not in на_районах:", ":"),
    ("пометка не прячет никого", fr, "_people", "if _removed(d) and not hidden and name not in на_районах:", "if False:"),
    ("на районах — и уехавшие", fr, "_drivers_here", " if not _away_of((by_name.get(n) or {}).get(\"work\"), today)}", "}"),
    ("на районе — только у кого есть периоды", fr, "_drivers_here", "for n in names if not", "for n in names if (by_name.get(n) or {}).get(\"work\") and not"),
    ("убрать с района можно", fr, "handle_pay_person", "if fields.get(\"hidden\") and name in _drivers_here(", "if False and name in _drivers_here("),
    ("убрать нельзя никого", fr, "handle_pay_person", "if fields.get(\"hidden\") and name in _drivers_here({str(d.get(\"_id\")): d for d in await db.fin_people_get()}):",
     "if fields.get(\"hidden\"):"),
    ("водителя с района не дают и править", fr, "handle_pay_person", "if fields.get(\"hidden\") and name in", "if name in"),
    ("отказ без кода района", fr, "handle_pay_person", "\"code\": OFFICE_CODES.get(oid, \"\")", "\"code\": \"\""),
    ("в архив — с пометкой", fr, "handle_pay_archive", ", unset=_unhide(by_name, name, work))", ")"),
    ("«Оклад» пометку не снимает", fr, "handle_pay_work", ", unset=_unhide(docs, name, work))", ")"),
    ("пометку снимают со всех", fr, "_unhide", "return HIDDEN_MARKS if name in _drivers_here(by_name) | _drivers_here(after) else None", "return HIDDEN_MARKS"),
    ("пометку снимают только с того, кто выходит", fr, "_unhide", "_drivers_here(by_name) | _drivers_here(after)", "_drivers_here(after)"),
    ("пометку снимают только с того, кто стоял", fr, "_unhide", "_drivers_here(by_name) | _drivers_here(after)", "_drivers_here(by_name)"),
    ("уехавшего ставят на район", owr, "handle_drivers_add", "if not body.get(\"test\") and (уехал := await fin.away_today(name)):", "if False:"),
    ("тест-водителя держит архив", owr, "handle_drivers_add", "if not body.get(\"test\") and (уехал :=", "if (уехал :="),
    ("новому до первого дня район не поставить", fr, "away_today", "return a if a.get(\"gone\") and not a.get(\"back\") else {}", "return a if not (a.get(\"gone\") and a.get(\"back\")) else {}"),
    ("назначен день выхода — всё равно отказ", fr, "away_today", " and not a.get(\"back\")", ""),
)

ПОРЧИ_СТРАНИЦЫ = (
    ("«Бюджет»: отказ без слов", "catch(e){ const t = fbOnDistrict(e, x.name); if(t) throw budNo(t); throw e; }", "catch(e){ throw e; }"),
    ("«Бюджет»: любой отказ — про район", "p.error === 'on_district' ? `${String(name)", "p ? `${String(name)"),
    ("район не назван", "${p.code ? ' ' + p.code : ''} — сначала в архив", " — сначала в архив"),
    ("прежняя карточка: «не удалось»", "_toast(fbOnDistrict(e, name) || 'Не удалось убрать')", "_toast('Не удалось убрать')"),
    ("«Бюджет»: отказ без имени", "fbOnDistrict(e, x.name)", "fbOnDistrict(e, '')"),
    ("«Добавить» уехавшего: «не удалось»", ".error === 'away' ? `${name} в архиве уехавших", ".error === '' ? `${name} в архиве уехавших"),
    ("после отказа окно висит", "  }catch(e){\n    closePinPop();\n    // уехавшего район", "  }catch(e){\n    // уехавшего район"),
)


async def _тихо(f):
    """Прогон без печати: (провалов пунктами, упал ли)."""
    до = len(FAIL); ТИХО[0] = True
    упал = ""
    try:
        try:
            await f()
        except Exception as e:                       # noqa: BLE001 — упавший прогон поимкой не считается
            упал = f"{type(e).__name__}: {e}"[:160]
        return len(FAIL) - до, упал
    finally:
        del FAIL[до:]; ТИХО[0] = False


async def одна_порча(i):
    """Сценарий сервера с порчей номер i — в отдельном процессе (--порча i)."""
    имя, mod, функция, a, b = ПОРЧИ[i]
    _подмена(mod, функция, a, b)
    print("ПОРЧА " + json.dumps(await _тихо(сервер), ensure_ascii=False))


def в_процессе(i):
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "--порча", str(i)], capture_output=True, text=True, timeout=300, cwd=ROOT)
    for l in r.stdout.splitlines():
        if l.startswith("ПОРЧА "):
            return json.loads(l[6:])
    return 0, (r.stdout + r.stderr)[-300:] or "пусто"


async def поломки(src):
    раздел("── Ж. Порчи сервера ─────────────────────────────────────────────────────")
    with ThreadPoolExecutor(4) as ex:
        итоги = list(ex.map(в_процессе, range(len(ПОРЧИ))))
    for (имя, *_), (поймано, упал) in zip(ПОРЧИ, итоги):
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)
    раздел("── Ж2. Порчи страницы ───────────────────────────────────────────────────")

    def одна(x):
        имя, a, b = x
        return (имя, src.count(a), *(узел(src.replace(a, b)) if src.count(a) == 1 else ({}, "")))
    with ThreadPoolExecutor(4) as ex:
        все = list(ex.map(одна, ПОРЧИ_СТРАНИЦЫ))
    for имя, раз, r, сбой in все:
        if раз != 1:
            eq(f"образец порчи встречается на странице один раз: {имя}", раз, 1); continue

        async def прогон(): страница(r, сбой)
        поймано, упал = await _тихо(прогон)
        eq(f"пойман ({поймано}{', сценарий оборван: ' + (сбой or упал)[:120] if сбой or упал else ''}): {имя}", поймано > 0 and not сбой and not упал, True)


async def main():
    if "--порча" in sys.argv:
        await одна_порча(int(sys.argv[sys.argv.index("--порча") + 1]))
        return 0
    src = open(PAGE, encoding="utf-8").read()
    await сервер()
    страница(*узел(src))
    if FAIL or "--без-порч" in sys.argv:
        print("── Ж. порчи не гонялись" + (": сценарий не прошёл ──" if FAIL else " ──"))
    else:
        await поломки(src)
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
