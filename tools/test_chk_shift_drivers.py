"""Чек-лист STAR, строка «Смена открыта / закрыта», половина «закрыты ли»: район закрыт, когда
его закрыл оператор И каждый водитель района, открывший свою смену, её закрыл (владелец, 11 дек
2026: «почему в чек листе сейчас водиели еще смену не щакрыли все а уже пигет чт овсе 5
закрыоись районов»).

Что было. Счёт закрытых районов останавливался на операторе: район закрыл оператор — закрыт.
Водитель закрывает свою смену после оператора (шаги 3 и 4 закрытия), поэтому строка писала
«все 5 районов закрылись» и становилась зелёной, пока водители ещё закрывались. 11 декабря
последний район оператор закрыл в 06:24, последний водитель закрыл смену в 06:39. Открытие с
10 сентября считается с водителями («район открыт = оператор открыл и каждый отмеченный водитель
открыл»), закрытие — нет; «Сбор» при этом район с незакрытой сменой водителя уже держал
«смена идёт».

Теперь: пока у закрытого оператором района есть водитель с открытой своей сменой, район в счёт
закрытых не входит, строка — «закрыто 4 из 5 · не закрыли: Имя B4» (имена с кодом района, как
«не открыли» днём), счёт на плитке «Районов» тот же. Водителей района, который оператор ещё не
закрыл, строка не называет: им закрываться ещё рано.

Настоящие ручки STAR на базе в памяти (mongomock) и настоящий реестр водителей
(config_staff.sync): GET /api/owner/checklist?day=, GET /api/owner/shift-state?day=,
owner_routes._chk_shift и cash_round. Дни берутся прошедшие — у них половина «закрыты ли»
наступила при любых настоящих часах. Имена выдуманные, районы настоящие. Тест ничего никуда не
шлёт: ключи ботов обнуляются до загрузки кода.

    python3 tools/test_chk_shift_drivers.py
"""
import asyncio, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from datetime import date, datetime, timedelta, timezone             # noqa: E402
from aiohttp.test_utils import make_mocked_request                    # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, owner_routes as own, config_staff as staff, owner_auth     # noqa: E402
from config_offices import OFFICE_IDS, OFFICE_CODES                   # noqa: E402

FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


owner_auth.install_alerter(None)
B1, B2, B3, B4, B5 = OFFICE_IDS
КОД = OFFICE_CODES
ОПЕР = "Тест-оператор"
СОСТАВ = {B1: ["Тест-водитель А"], B2: ["Тест-водитель Б", "Тест-водитель В"], B3: ["Тест-водитель Г"],
          B4: ["Тест-водитель Д", "Тест-водитель Е"], B5: ["Тест-водитель Ж"]}
ВСЕ = [n for o in OFFICE_IDS for n in СОСТАВ[o]]
NOW = datetime.now(timezone.utc)
СЕГОДНЯ = own._biz_day_start(datetime.now(own.DUBAI_TZ)).date()
день = lambda назад: (СЕГОДНЯ - timedelta(days=назад)).isoformat()
кто = lambda sh: sh.get("left") or {}          # на прежнем коде такого поля нет — сверяем поведение, а не поле


async def ручка(h, путь):
    r = make_mocked_request("GET", путь); r["owner_id"] = 1; r["owner_user"] = {"id": 1}
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return json.loads((await h(r)).text)


async def строка(day):
    d = await ручка(own.handle_checklist, f"/api/owner/checklist?day={day}")
    return next(x for x in d["rows"] if x["id"] == "shift")


async def плитка(day):
    return await ручка(own.handle_shift_state, f"/api/owner/shift-state?day={day}")


async def открыть(day, районы=OFFICE_IDS, кроме=()):
    """Операторы открыли районы и отметили водителей; водители открыли свои смены."""
    for o in районы:
        await db.shift_open(day, o, {"opened_at": NOW, "operator": ОПЕР, "drivers": {n: True for n in СОСТАВ[o]}})
        for n in СОСТАВ[o]:
            if n not in кроме:
                await db.save_driver_day(day, n, {"working": True, "shift_open_at": NOW, "shift_close_at": None})


async def район_закрыл(day, *районы):
    for o in районы:
        await db.shift_close(day, o, {"closed_at": NOW, "by_name": ОПЕР})


async def водитель_закрыл(day, *имена):
    for n in имена:
        await db.save_driver_day(day, n, {"shift_close_at": NOW})


async def main():
    db._db = AsyncMongoMockClient()["ambar_chk_shift_drivers"]
    for o in OFFICE_IDS:
        for n in СОСТАВ[o]:
            await db.driver_add(n, o, 1)
    await staff.sync(force=True)

    print("── все районы открыты, никто не закрылся ────────────────────────")
    D = день(2)
    await открыть(D)
    sh, r = await own._chk_shift(D), await строка(D)
    eq("открыты все пять, закрытых нет, называть некого", (sh["open"], sh["closed"], кто(sh)), (5, 0, {}))
    eq("строка: «закрыто 0 из 5» без имён — операторы ещё не закрыли", (r["s"], r["state"], r["n"]), ("закрыто 0 из 5", "late", 5))

    print("── операторы закрыли все пять, водители ещё на смене ────────────")
    await район_закрыл(D, *OFFICE_IDS)
    sh, r, p = await own._chk_shift(D), await строка(D), await плитка(D)
    eq("закрытых районов нет: у каждого водитель с открытой сменой", sh["closed"], 0)
    eq("кто не закрыл — по районам", кто(sh), {o: sorted(СОСТАВ[o]) for o in OFFICE_IDS})
    eq("строка не зелёная, счёт 5", (r["state"], r["n"]), ("late", 5))
    eq("строка называет первых четверых с кодом района и многоточие", r["s"],
       f"закрыто 0 из 5 · не закрыли: Тест-водитель А {КОД[B1]}, Тест-водитель Б {КОД[B2]}, "
       f"Тест-водитель В {КОД[B2]}, Тест-водитель Г {КОД[B3]}…")
    eq("плитка «Районов»: закрыто 0 из 5", (p["phase"], p["closed"], p["total"]), ("closing", 0, 5))

    print("── водители закрываются по одному ───────────────────────────────")
    await водитель_закрыл(D, "Тест-водитель А", "Тест-водитель Б", "Тест-водитель Г", "Тест-водитель Ж")
    sh, r = await own._chk_shift(D), await строка(D)
    eq("закрыты B1, B3, B5; B2 и B4 держат по водителю", (sh["closed"], кто(sh)),
       (3, {B2: ["Тест-водитель В"], B4: ["Тест-водитель Д", "Тест-водитель Е"]}))
    eq("строка: трое с кодами районов", (r["s"], r["n"]),
       (f"закрыто 3 из 5 · не закрыли: Тест-водитель В {КОД[B2]}, Тест-водитель Д {КОД[B4]}, Тест-водитель Е {КОД[B4]}", 2))
    await водитель_закрыл(D, "Тест-водитель В", "Тест-водитель Д")
    sh, r, p = await own._chk_shift(D), await строка(D), await плитка(D)
    eq("остался один водитель B4 — как утром 11 декабря", (sh["closed"], кто(sh)), (4, {B4: ["Тест-водитель Е"]}))
    eq("строка: «закрыто 4 из 5 · не закрыли: …», не зелёная", (r["s"], r["state"], r["n"]),
       (f"закрыто 4 из 5 · не закрыли: Тест-водитель Е {КОД[B4]}", "late", 1))
    eq("плитка «Районов»: 4 из 5", (p["closed"], p["total"]), (4, 5))

    print("── «Сбор» того же дня говорит то же: у B4 смена идёт ────────────")
    было = own._biz_date
    own._biz_date = lambda *_: date.fromisoformat(D)
    try:
        cr = await own.cash_round(D)
    finally:
        own._biz_date = было
    смены = {x["id"]: (x["shift"], x.get("on") or []) for x in cr["districts"]}
    eq("«Сбор»: смена идёт только у B4, держит её тот же водитель",
       смены, {o: (("open", ["Тест-водитель Е"]) if o == B4 else ("closed", [])) for o in OFFICE_IDS})

    print("── последний водитель закрыл смену ──────────────────────────────")
    await водитель_закрыл(D, "Тест-водитель Е")
    sh, r, p = await own._chk_shift(D), await строка(D), await плитка(D)
    eq("закрыты все пять, ждать некого", (sh["closed"], кто(sh)), (5, {}))
    eq("строка: «все 5 районов закрылись», зелёная", (r["s"], r["state"], r["n"]), ("все 5 районов закрылись", "done", 0))
    eq("плитка «Районов»: 5 из 5", (p["closed"], p["total"]), (5, 5))

    print("── район, который оператор ещё не закрыл: водителей не называем ─")
    D = день(3)
    await открыть(D)
    await район_закрыл(D, B1, B3, B4, B5)
    await водитель_закрыл(D, *[n for o in (B1, B3, B4, B5) for n in СОСТАВ[o]])
    sh, r = await own._chk_shift(D), await строка(D)
    eq("B2 открыт, его водители на смене — в «не закрыли» их нет", (sh["closed"], кто(sh)), (4, {}))
    eq("строка: «закрыто 4 из 5» без имён", (r["s"], r["n"]), ("закрыто 4 из 5", 1))
    await район_закрыл(D, B2)
    r = await строка(D)
    eq("оператор закрыл B2 — теперь его водителей ждём по именам", r["s"],
       f"закрыто 4 из 5 · не закрыли: Тест-водитель Б {КОД[B2]}, Тест-водитель В {КОД[B2]}")

    print("── кто району закрыться не мешает ───────────────────────────────")
    D = день(4)
    await открыть(D, кроме=("Тест-водитель В",))                 # отмечен оператором, свою смену не открывал
    await db.save_driver_day(D, "Тест-водитель Е", {"working": False, "shift_open_at": None})   # дома
    await водитель_закрыл(D, "Тест-водитель Г")                  # отпущен раньше: закрыл до оператора
    sh = await own._chk_shift(D)
    eq("до закрытия районов: отпущенный раньше район не закрывает", (sh["closed"], кто(sh)), (0, {}))
    await район_закрыл(D, *OFFICE_IDS)
    await водитель_закрыл(D, "Тест-водитель А", "Тест-водитель Б", "Тест-водитель Д", "Тест-водитель Ж")
    sh, r = await own._chk_shift(D), await строка(D)
    eq("не открывавший смену, домашний и отпущенный раньше закрытию не мешают", (sh["closed"], кто(sh)), (5, {}))
    eq("строка зелёная", (r["s"], r["state"]), ("все 5 районов закрылись", "done"))

    print("── открытие считается как раньше ────────────────────────────────")
    D = день(5)
    await открыть(D, районы=(B1, B2, B4), кроме=("Тест-водитель В",))
    sh, p = await own._chk_shift(D), await плитка(D)
    eq("открыты B1 и B4; B2 ждёт водителя; закрытых нет", (sh["open"], sh["waiting"], sh["closed"], кто(sh)),
       (2, {B2: ["Тест-водитель В"]}, 0, {}))
    eq("плитка отдаёт тот же счёт открытых", (p["open"], p["waiting"]), (2, {B2: ["Тест-водитель В"]}))

    print("\nВСЁ СОШЛОСЬ" if not FAIL else f"\nПРОВАЛЕНО {len(FAIL)}: {FAIL}")
    sys.exit(1 if FAIL else 0)


asyncio.run(main())
