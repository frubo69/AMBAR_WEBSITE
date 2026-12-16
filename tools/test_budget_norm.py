"""«Бюджет»: РП+ ежедневная норма — от того, что ещё нужно до конца месяца, и
того, что уже есть в РП; аренда билдингов — копилкой за месяц до платежа.

Владелец, 16 дек 2026, со снимком «Бюджет · Декабрь 2026» («План 375 710 · РП+
ежедневная норма 12 200 в день»): «сейчас бюджет высчитывается как … план на
месяц … делится на 31 день … бывает так, что он отложил чуть меньше в РП, а
бывает наоборот — чуть больше, а бывает, что мы по ходу пьесы вообще меняем
бюджет … в середине месяца добавили какой-то новый расход … он же взял и
поделил эту сумму на 31, а не на то количество дней, которое осталось до конца
декабря … плюс ко всему не учитывается то, что у нас уже есть в РП на данный
момент … мы не с нуля копим. Нужно правильно посчитать, сколько нам нужно в
день откладывать, чтобы до конца месяца нам в конечном итоге хватило денег …
оплата Building — офис и все здания на районах — … не так, как сейчас: всю
сумму, что платим за год, распределяем по месяцам, — а если в следующем месяце
оплата, начинаем копить за месяц: 5 декабря нужно оплатить аренду за офис —
значит, за месяц до этого начинаем копить, и это автоматически прибавляется в
ежедневный плюс».

Исполняется настоящее: правила budget_norm против второго счёта по дням; книга
месяца (finance_routes.build) на базе в памяти; ручки сервера через настоящее
приложение aiohttp — статья бюджета (POST book/budget), «Доп. РП+» и расход из
РП (POST book/entry), оплата Барракуде из РП (POST book/day/pay), подтверждение
и возврат дня (POST book/day/ok, book/day/undo), норма руками (POST
book/month), выдача зарплаты (POST book/pay/out); функции страницы из
owner/index.html в node на книгах этих ручек.

  А. Правило копилки и нормы (budget_norm) — против второго счёта по дням.
  Б. Книга декабря: случай владельца — нужно, уже есть, дни, норма.
  В. Ручками по ходу месяца: новая статья делится на оставшиеся дни; РП+ больше
     и меньше нормы; оплата по плану норму не меняет; перерасход её поднимает;
     долг фонда Барракуде её не поднимает; крипта дней к распределению; норма
     дня при подтверждении и при возврате; норма руками.
  Г. Зарплаты: за этот месяц — фонд без выплаченного; ведомость прошлого —
     только если он в учёте.
  Д. Месяц впереди, месяц до декабря, закрытый месяц.
  Е. Страница: «Бюджет», «РП+ ежедневная норма», «Аренда офисов», числа на месте.
  Ж. Чуткость: испорченные правила сервера и страницы тест ловит пунктами.

    python3 tools/test_budget_norm.py            (BUDGET_NORM_FAST=1 — без порч)
"""
import asyncio, calendar, inspect, json, os, subprocess, sys, tempfile
from datetime import date, datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, finance_routes as fr, finance_calc as calc, owner_auth, backdate, rates   # noqa: E402
import crypto_book as cb, fin_start, tron, config_staff as staff      # noqa: E402
import wallet_routes as wr                                            # noqa: E402
try:
    import budget_norm as bn                                          # noqa: E402
except ImportError:                       # прежний код (до 16 дек 2026): правила нет — пункты проваливаются
    bn = None

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
МЕС, СЕГОДНЯ, СТАРТ = "2026-12", "2026-12-16", "2026-12-08"
ДНИ = [f"2026-12-{i:02d}" for i in range(1, 32)]

FAIL, ВСЕГО, ТИХО = [], [0], [False]
def eq(имя, дали, ждём):
    ок = дали == ждём
    ВСЕГО[0] += not ТИХО[0]               # пункты прогонов с порчами не считаются
    if not ТИХО[0]:
        print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)
def раздел(t):
    if not ТИХО[0]:
        print(t)

owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
async def _молча(*a, **k): return None
backdate.notify = _молча
async def _курс(): return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.67}]}
rates.get_rates = _курс
wr._rate = lambda: 3.5
wr.TRON_RECEIVE_ADDRESS = "TTestWallet00000000000000000000001"
async def _old(): return []
wr.old_addresses = _old
async def _bal(a): return {"usdt": 0, "trx": 0, "unknown": False}
async def _tr(a, limit=200, pages=6, min_ts=0): return []
tron.get_balance, tron.get_transfers = _bal, _tr
async def _собрано(day, *a, **k): return [], []          # замок сбора — не об этом тест: районы сдали
fr._cash_wait = _собрано
ДЕНЬ_СЕЙЧАС = [СЕГОДНЯ]
fr._biz_day = lambda *a, **k: ДЕНЬ_СЕЙЧАС[0]
# люди — только выдуманные, вписанные руками: список водителей и операторов пуст
staff.SENIOR_OPERATORS = []
staff.operators = lambda: []
staff.operator_names = lambda: []
staff.all_drivers = lambda: []
staff.all_driver_names = lambda: []
staff.roster_rows = lambda: []
staff.AWAY.clear()
staff.sync_away = _молча


# ── Второй счёт ─────────────────────────────────────────────────────────────
def месяцем_раньше(p: date) -> date:
    y, m = (p.year, p.month - 1) if p.month > 1 else (p.year - 1, 12)
    return date(y, m, min(p.day, calendar.monthrange(y, m)[1]))


def через_месяцев(a: date, n: int) -> date:
    k = a.year * 12 + a.month - 1 + n
    y, m = k // 12, k % 12 + 1
    return date(y, m, min(a.day, calendar.monthrange(y, m)[1]))


def доля_по_дням(платёж: str, сумма: float, месяц: str) -> float:
    """Копилка платежа — по дням, без формулы: окно — с той же даты месяцем
    раньше по день до платежа, каждый день окна откладывает сумму / дней окна;
    доля месяца — что отложили дни окна, попавшие в месяц."""
    p = date.fromisoformat(платёж)
    s = месяцем_раньше(p)
    n = (p - s).days
    d, всего = s, 0.0
    while d < p:
        if d.strftime("%Y-%m") == месяц:
            всего += сумма / n
        d += timedelta(days=1)
    return всего


def платежи(якорь: str, период: int, первый: str, последний: str) -> list:
    """Даты платежей ряда якорь ± k·период месяцев в [первый, последний] — перебором."""
    a, out = date.fromisoformat(якорь), []
    for k in range(-300, 300):
        d = через_месяцев(a, k * период).isoformat()
        if первый <= d <= последний:
            out.append(d)
    return sorted(out)


def копилка_месяца(якорь: str, период: int, сумма: float, месяц: str) -> tuple:
    """(платёж месяца, отложить к концу месяца на следующий, отложено в прошлом
    месяце на платежи этого) — по дням."""
    y, m = int(месяц[:4]), int(месяц[5:])
    первый, последний = f"{месяц}-01", f"{месяц}-{calendar.monthrange(y, m)[1]:02d}"
    в_месяце = платежи(якорь, период, первый, последний)
    после = [d for d in платежи(якорь, период, последний, "2100-01-01") if d > последний][:1]
    пм = f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"
    return (сумма * len(в_месяце), sum(доля_по_дням(d, сумма, месяц) for d in после),
            sum(доля_по_дням(d, сумма, пм) for d in в_месяце))


def норма_вручную(нужно, есть, дней):
    """Наименьшая сотня, которая за оставшиеся дни закрывает нужное — шагами."""
    if дней <= 0:
        return 0
    n = 0
    while n * дней < нужно - есть:
        n += 100
    return n


def r0(x):
    """Целыми дирхамами, половина вверх — как на экране."""
    import math
    return int(math.floor(float(x) + 0.5))


# ── Сценарий: база ──────────────────────────────────────────────────────────
ОФИС, Б1, Б2, ГАРАЖ, ПРОДУКТЫ, БИЛЕТЫ, ПОСТЫ, ДРУГОЕ, Б3, ВОДА = "L0", "L1", "L2", "L3", "L4", "L5", "L6", "L7", "L8", "L9"
СТАТЬИ = (  # id, название, группа, вид, сумма, раз в N мес, дата платежа
    (ОФИС, "Аренда офис", "rent", "office", 31000, 1, "2026-12-05"),
    (Б1, "Аренда Тест-Б1", "rent", "", 120000, 12, "2027-01-05"),     # раз в год, 5 января
    (Б2, "Аренда Тест-Б2", "rent", "", 6000, 1, "2026-12-20"),
    (ГАРАЖ, "Гараж и ТО", "auto", "pool", 3000, 1, ""),
    (ПРОДУКТЫ, "Продукты", "home", "pool", 5000, 1, ""),
    (БИЛЕТЫ, "Билеты", "", "pool", 3000, 1, ""),
    (ПОСТЫ, "Посты", "ads", "", 2000, 1, "2026-12-10"),
    (ДРУГОЕ, "Что-то ещё", "", "pool", 0, 1, ""),
    (Б3, "Аренда Тест-Б3", "rent", "", 60000, 12, "2027-03-10"),     # раз в год, копить — с 10 февраля
    (ВОДА, "Вода", "home", "pool", 1000, 1, ""),                     # второй в «Бытовых»: перерасход «Продуктов» её не съедает
)
ЛЮДИ = (("Тест-Первый", 10000), ("Тест-Второй", 8000))
ФОНД = sum(x for _, x in ЛЮДИ)
ПРЕЖНИЙ_ПЛАН = sum(x[4] / x[5] for x in СТАТЬИ) + ФОНД      # прежнее правило: у каждой статьи — сумма / период
РП_НА_НАЧАЛО = 20000
_N = [0]


async def база(старт=СТАРТ, месяц_статей=МЕС, статьи=СТАТЬИ):
    _N[0] += 1
    ДЕНЬ_СЕЙЧАС[0] = СЕГОДНЯ
    db._db = AsyncMongoMockClient()[f"budget_norm_{_N[0]}"]
    await db.setting_set(cb.KEY, {"start_ts": int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp() * 1000),
                                  "open_aed": 0, "rate": 3.5})
    await fin_start.set_day(старт, "тест")
    await db.fin_month_set(МЕС, {"rp_open": РП_НА_НАЧАЛО, "budget_carried": True})
    for i, (lid, name, group, kind, plan, period, nxt) in enumerate(статьи):
        await db.fin_budget_set({"_id": lid, "month": месяц_статей, "name": name, "group": group, "kind": kind,
                                 "plan": plan, "period": period, "next": nxt, "span": 0, "cur": "AED",
                                 "ord": i, "due": 0, "note": ""})
    for n, rate in ЛЮДИ:
        await db.fin_person_set(n, {"role": "other", "manual": True, "work": [{"from": "2026-01-01", "to": ""}]})
        await db.fin_pay_month_set("2026-09", n, {"rate": rate, "unit": "month", "cur": "AED"})
    n = [0]

    async def заказ(день, сумма, способ="cash", **ещё):
        n[0] += 1
        await db._db.orders.insert_one({"order_id": f"N{_N[0]}-{n[0]}", "timestamp": f"{день}T12:{n[0] % 60:02d}:00",
                                        "status": "delivered", "total": сумма, "tip": 0, "office_id": "jvc",
                                        "payment_method": способ, **ещё})
    await заказ("2026-12-09", 10000)
    await заказ("2026-12-13", 40000)        # так и не распределён: на нём видно предложение по норме
    await заказ("2026-12-14", 30000)
    await заказ("2026-12-15", 25000)
    await заказ("2026-12-15", 1000, "crypto", paid=True)
    await заказ("2026-12-16", 2000, "crypto", paid=True)
    # 9 декабря подтверждён до выкладки: нормы в дне нет; РП+ меньше прежней нормы — долга не возвращал
    await db.fin_day_set("2026-12-09", {"ok": True, "aside": 5000, "collected": 2000, "ok_by": "Тест"})


async def книга(месяц=МЕС):
    return await fr.build(месяц)


def нужно_вторым_счётом(оплачено=None, статьи=СТАТЬИ, месяц=МЕС, фонд_остаток=ФОНД, прошлый=0):
    """Нужно до конца месяца по разделам — вторым счётом: у статьи — сумма
    месяца (у билдинга с датой — платёж месяца, по дням) без потраченного, не
    меньше нуля; копилка билдингов на следующий месяц — по дням, без того, что
    по статье оплачено сверх платежа месяца."""
    оплачено = оплачено or {}
    раздел_ = {"rent": 0.0, "save": 0.0, "auto": 0.0, "home": 0.0, "ads": 0.0}
    отдельно = {}
    for lid, name, group, kind, plan, period, nxt in статьи:
        f = оплачено.get(lid, 0.0)
        if group == "rent" and nxt:
            pay, save, _ = копилка_месяца(nxt, period, plan, месяц)
            раздел_["rent"] += max(0.0, pay - f)
            раздел_["save"] += max(0.0, save - max(0.0, f - pay))
        elif group in ("auto", "car"):
            раздел_["auto"] += max(0.0, plan / period - f)
        elif group in ("home", "ads"):
            раздел_[group] += max(0.0, plan / period - f)
        else:
            отдельно[name] = max(0.0, plan / period - f)
    out = {"Зарплаты": r0(фонд_остаток) + r0(прошлый), "Аренда офисов": r0(раздел_["rent"]),
           "На аренду": r0(раздел_["save"]), "Расходы на автомобили": r0(раздел_["auto"]),
           "Бытовые расходы": r0(раздел_["home"]), **{k: r0(v) for k, v in отдельно.items()},
           "Реклама": r0(раздел_["ads"])}
    return {k: v for k, v in out.items() if v > 0}


class М(dict):
    """Ответ сервера, у которого может не быть поля (прежний код): пункт
    проваливается, а не роняет тест."""
    def __missing__(self, k):
        return [] if k == "rows" else None


def строки(nd):
    return {r["t"]: r["v"] for r in (nd or {}).get("rows") or []}


def зп(nd):
    """Строка «Зарплаты» в «нужно»."""
    return М(next((x for x in (nd or {}).get("rows") or [] if x.get("k") == "salary"), {}))


def нужно(b):
    return М(((b or {}).get("budget") or {}).get("need") or {})


def день(b, d):
    return next(r for r in b["days"] if r["day"] == d)


# ── А. Правило ──────────────────────────────────────────────────────────────
def правило():
    раздел("── А. Копилка за месяц до платежа и норма — против второго счёта по дням ──")
    if bn is None:
        eq("правило копилки и нормы (budget_norm) есть", False, True)
        return
    eq("платёж 5 декабря — копим с 5 ноября, 30 дней (пример владельца)", bn.window("2026-12-05"), ("2026-11-05", 30))
    eq("платёж 5 января — копим с 5 декабря, 31 день", bn.window("2027-01-05"), ("2026-12-05", 31))
    eq("платёж 31 марта — копим с 28 февраля", bn.window("2027-03-31"), ("2027-02-28", 31))
    r = bn.rent_month("2027-01-05", 12, 120000, "2026-12")
    eq("раз в год, 5 января: в декабре платежа нет, отложить 27 дней из 31 — 104 516,13",
       (r["pay"], round(r["save"], 2), r["save_for"], r["save_from"]), (0, round(120000 * 27 / 31, 2), "2027-01-05", "2026-12-05"))
    eq("то же — по дням", round(r["save"], 6), round(доля_по_дням("2027-01-05", 120000, "2026-12"), 6))
    r = bn.rent_month("2027-01-05", 12, 120000, "2027-01")
    eq("январь: платёж всей суммой, год на 12 не делится; отложено в декабре — то же 104 516,13",
       (r["pay"], round(r["prev"], 2), r["save"]), (120000, round(120000 * 27 / 31, 2), 0.0))
    r = bn.rent_month("2026-12-05", 1, 31000, "2026-12")
    eq("каждый месяц 5-го: платёж декабря и 27 дней из 31 на 5 января; в ноябре отложено 26 из 30",
       (r["pay"], round(r["save"], 2), round(r["prev"], 2)), (31000, 27000.0, round(31000 * 26 / 30, 2)))
    случаи, мимо = 0, []
    якоря = ("2026-12-05", "2027-01-05", "2026-01-31", "2026-03-10", "2025-11-30", "2026-02-28", "2027-06-15", "2026-12-01")
    for якорь in якоря:
        for период in (1, 2, 3, 6, 12, 24):
            for k in range(0, 30):
                y, m = 2026 + (10 + k) // 12, (10 + k) % 12 + 1
                месяц = f"{y}-{m:02d}"
                r = bn.rent_month(якорь, период, 1000.0, месяц)
                ждём = копилка_месяца(якорь, период, 1000.0, месяц)
                случаи += 1
                if (round(r["pay"], 6), round(r["save"], 6), round(r["prev"], 6)) != tuple(round(x, 6) for x in ждём):
                    мимо.append((якорь, период, месяц))
    eq(f"{случаи} месяцев (8 дат, 6 периодов, 30 месяцев) — платёж, копилка и отложенное раньше по дням: расхождений", мимо[:3], [])
    разрыв = []
    for якорь in якоря:
        for период in (1, 3, 12):
            for k in range(0, 29):
                y, m = 2026 + (10 + k) // 12, (10 + k) % 12 + 1
                y2, m2 = 2026 + (11 + k) // 12, (11 + k) % 12 + 1
                a = bn.rent_month(якорь, период, 1000.0, f"{y}-{m:02d}")["save"]
                b = bn.rent_month(якорь, период, 1000.0, f"{y2}-{m2:02d}")["prev"]
                if abs(a - b) > 1e-6:
                    разрыв.append((якорь, период, f"{y}-{m:02d}"))
    eq("отложенное к концу месяца = то, что следующий месяц считает отложенным: разрывов", разрыв[:3], [])
    eq("норма — вверх до сотни: 181 839 на 16 дней — 11 400", bn.norm(201839, 20000, 16), норма_вручную(201839, 20000, 16))
    eq("норма — ровная сотня остаётся", bn.norm(1600, 0, 16), 100)
    eq("хватает — ноль; дней нет — ноль", (bn.norm(10, 20, 3), bn.norm(5000, 0, 0)), (0, 0))
    eq("с декабря 2026 — новое правило, ноябрь — прежнее", (bn.on("2026-12"), bn.on("2027-01"), bn.on("2026-11")), (True, True, False))


# ── Б–Д. Сервер ─────────────────────────────────────────────────────────────
async def сценарий():
    Ф = {}
    раздел("── Б. Книга декабря: случай владельца ──")
    await база()
    b = await книга()
    bu, nd = b["budget"], b["budget"].get("need") or {}
    Ф["начало"] = b
    левые = [d for d in ДНИ if d >= "2026-12-13"]          # 13–15-го выручка без подтверждения, 16-го — сегодня
    eq("дни к распределению — 13–15-е (выручка без подтверждения), сегодня и до конца месяца", nd.get("left"), левые)
    eq("их 19, а не 31", nd.get("days"), 19)
    ждём = нужно_вторым_счётом()
    eq("нужно до конца месяца по разделам — вторым счётом", строки(nd) if nd else None, ждём)
    eq("нужно — сумма строк", nd.get("sum"), sum(ждём.values()))
    rp = день(b, "2026-12-31")
    eq("в РП — то же, что на экране «РП»: наличными и криптой", (nd.get("rp"), nd.get("rp_cr")),
       (r0(b["safe"]["rp"]), r0(b["safe"]["rp_cr"])))
    eq("в РП наличными: на начало 20 000 + РП+ 9 декабря 2 000; криптой — 1 000 и 2 000 по заказам",
       (nd.get("rp"), nd.get("rp_cr")), (22000, 3000))
    eq("крипта дней к распределению (15-е и сегодня) вычтена из «уже есть»", (nd.get("cr_wait"), nd.get("have")), (3000, 22000))
    N = норма_вручную(nd.get("sum", 0), 22000, 19)
    eq("норма — (нужно − есть) / 19 дней, вверх до сотни", (nd.get("norm"), bu.get("norm"), bu.get("norm_auto")), (N, N, N))
    eq("на странице сходится: нужно − есть = отложить", nd.get("put"), nd.get("sum", 0) - nd.get("have", 0))
    eq("прежнее правило дало бы план / 31 (у годовой аренды — 1/12)", bu.get("norm_legacy"),
       норма_вручную(ПРЕЖНИЙ_ПЛАН, 0, 31))
    eq("дни к распределению живут с этой нормой, 9-е (подтверждён до выкладки) — с прежней",
       (день(b, "2026-12-15")["norm"], день(b, "2026-12-31")["norm"], день(b, "2026-12-09")["norm"]), (N, N, bu.get("norm_legacy")))
    d15 = день(b, "2026-12-15")
    eq("предложение 15-го: РП+ наличными — норма без крипты дня, Барракуде — половина вверх до пятисот",
       (d15["aside"], d15["collected"], d15["collected_src"], d15["pending"]), (12500, min(N - 1000, 25000 - 12500), "norm", True))
    d13 = день(b, "2026-12-13")
    eq("предложение 13-го (крипты нет) — ровно норма", (d13["aside"], d13["collected"], d13["collected_src"]), (20000, N, "norm"))
    eq("план месяца: у билдингов — платежи декабря (офис 31 000, Б2 6 000), годовая — не 1/12", bu["rent"]["plan"], 37000)
    eq("копилка на январь у «Аренды офисов» — то же число, что строка «На аренду»",
       (bu["rent"].get("save"), bu["rent"].get("save_month")), (ждём["На аренду"], "2027-01"))
    б1 = next(l for l in bu["lines"] if l["id"] == Б1)
    eq("годовая аренда Б1: в декабре в плане 0, отложить 104 516, копим с 5 декабря",
       (б1.get("plan_m"), б1.get("save"), б1.get("save_start"), б1.get("next_due")), (0, round(120000 * 27 / 31, 2), "2026-12-05", "2027-01-05"))

    app = web.Application(); fr.setup(app)
    async with TestClient(TestServer(app)) as cl:
        H = {"Authorization": "tma 1"}

        async def post(p, body):
            r = await cl.post(p, json=body, headers=H)
            return r.status, await r.json()

        async def нд():
            bb = await книга()
            return bb, bb["budget"].get("need") or {}

        раздел("── В. По ходу месяца — настоящими ручками ──")
        b0, nd0 = await нд()
        st, r = await post("/api/owner/finance/book/budget", {"month": МЕС, "name": "Тест-новый расход", "plan": 34000, "as": "Тест"})
        b1, nd1 = await нд()
        Ф["новая статья"] = b1
        eq("новая статья 34 000 в середине месяца — принята", st, 200)
        eq("нужно выросло на 34 000", nd1.get("sum", 0) - nd0.get("sum", 0), 34000)
        eq("норма — от нового нужного на те же 19 дней: выросла на 34 000 / 19 (1 790 → сотни), а не на 34 000 / 31",
           (nd1.get("norm"), nd1.get("days"), 1700 <= nd1.get("norm", 0) - nd0.get("norm", 0) <= 1900),
           (норма_вручную(nd1.get("sum", 0), nd1.get("have", 0), 19), 19, True))
        st, r = await post("/api/owner/finance/book/entry", {"day": СЕГОДНЯ, "book": "in", "amount": 19000,
                                                              "comment": "Тест-доложили", "as": "Тест"})
        b2, nd2 = await нд()
        eq("«Доп. РП+» 19 000 — в РП больше на 19 000, «уже есть» тоже", (st, nd2.get("rp", 0) - nd1.get("rp", 0), nd2.get("have", 0) - nd1.get("have", 0)), (200, 19000, 19000))
        eq("норма ниже на 1 000 в день (19 000 / 19)", (nd2.get("norm"), nd1.get("norm", 0) - nd2.get("norm", 0)),
           (норма_вручную(nd2.get("sum", 0), nd2.get("have", 0), 19), 1000))
        st, r = await post("/api/owner/finance/book/entry", {"day": СЕГОДНЯ, "book": "rp", "amount": 31000, "line": ОФИС,
                                                              "comment": "Тест-офис", "pay": "cash", "as": "Тест"})
        b3, nd3 = await нд()
        eq("оплатили офис по плану 31 000: нужно меньше на 31 000, в РП — тоже", (st, nd2.get("sum", 0) - nd3.get("sum", 0), nd2.get("rp", 0) - nd3.get("rp", 0)), (200, 31000, 31000))
        eq("норма от оплаты по плану не меняется", nd3.get("norm"), nd2.get("norm"))
        st, r = await post("/api/owner/finance/book/entry", {"day": СЕГОДНЯ, "book": "rp", "amount": 7000, "line": ПРОДУКТЫ,
                                                              "comment": "Тест-продукты", "pay": "cash", "as": "Тест"})
        b4, nd4 = await нд()
        eq("«Продукты» 7 000 при плане 5 000: в «Бытовых расходах» осталась «Вода» 1 000 — перерасход 2 000 её не съедает",
           (строки(nd4).get("Бытовые расходы"), nd3.get("sum", 0) - nd4.get("sum", 0)), (1000, 5000))
        eq("в РП меньше на 7 000 — норма выше: перерасход набирают оставшиеся дни",
           (nd3.get("rp", 0) - nd4.get("rp", 0), nd4.get("norm"), nd4.get("norm", 0) > nd3.get("norm", 0)),
           (7000, норма_вручную(nd4.get("sum", 0), nd4.get("have", 0), 19), True))
        st, r = await post("/api/owner/finance/book/entry", {"day": СЕГОДНЯ, "book": "rp", "amount": 2000, "line": Б1,
                                                              "comment": "Тест-аванс Б1", "pay": "cash", "as": "Тест"})
        b5, nd5 = await нд()
        eq("годовую Б1 оплатили частью заранее (2 000): копилка на январь меньше на 2 000",
           (st, строки(nd4).get("На аренду", 0) - строки(nd5).get("На аренду", 0)), (200, 2000))
        st, r = await post("/api/owner/finance/book/day/pay", {"day": "2026-12-09", "pay": 9000, "src": "rp", "as": "Тест"})
        b6, nd6 = await нд()
        eq("Барракуде 9 декабря 9 000 при её стопке 5 000, нехватка 4 000 из РП: в РП меньше, «не вернулось» больше — «уже есть» то же",
           (st, nd5.get("rp", 0) - nd6.get("rp", 0), nd6.get("owed"), nd6.get("have")), (200, 4000, 4000, nd5.get("have")))
        eq("долг фонда норму не поднимает (правило 24 окт 2026)", nd6.get("norm"), nd5.get("norm"))
        Ф["долг"] = b6
        N6 = nd6.get("norm") or 0
        st, r = await post("/api/owner/finance/book/day/ok", {"day": "2026-12-14", "aside": 15000, "collected": N6 + 3000, "as": "Тест"})
        b7, nd7 = await нд()
        eq("14-е подтверждено с РП+ больше нормы на 3 000 — принято", st, 200)
        eq("норма 14-го записана в день: та, что была на минуту подтверждения",
           ((await db.fin_days_get("2026-12-14", "2026-12-14"))["2026-12-14"].get("norm"), день(b7, "2026-12-14")["norm"]), (N6, N6))
        eq("сверх нормы вернуло долг фонда: «не вернулось» 4 000 → 1 000", (день(b7, "2026-12-14")["rp_back"], nd7.get("owed")), (3000, 1000))
        eq("дней к распределению — 18: 14-е распределено", (nd7.get("days"), "2026-12-14" in nd7.get("left", [])), (18, False))
        eq("норма оставшихся дней — от нового остатка", nd7.get("norm"), норма_вручную(nd7.get("sum", 0), nd7.get("have", 0), 18))
        N7 = nd7.get("norm") or 0
        st, r = await post("/api/owner/finance/book/day/ok", {"day": "2026-12-15", "aside": 12500, "collected": 2000, "as": "Тест"})
        b8, nd8 = await нд()
        eq("15-е подтверждено с РП+ меньше нормы: дней к распределению 17 — 13-е, сегодня и дальше",
           (st, nd8.get("days"), nd8.get("left", [None, None])[:2]), (200, 17, ["2026-12-13", СЕГОДНЯ]))
        eq("крипта 15-го больше не вычитается: она уже в РП+ подтверждённого дня", nd8.get("cr_wait"), 2000)
        eq("норма 15-го — та, что была", день(b8, "2026-12-15")["norm"], N7)
        eq("недобранное 15-го набирают оставшиеся 17 дней", (nd8.get("norm"), nd8.get("norm", 0) > N7),
           (норма_вручную(nd8.get("sum", 0), nd8.get("have", 0), 17), True))
        Ф["подтверждены"] = b8
        st, r = await post("/api/owner/finance/book/budget", {"month": МЕС, "name": "Тест-ещё расход", "plan": 17000, "as": "Тест"})
        b9, nd9 = await нд()
        eq("бюджет поменяли — нормы подтверждённых дней на месте",
           (день(b9, "2026-12-14")["norm"], день(b9, "2026-12-15")["norm"], день(b9, "2026-12-09")["norm"]),
           (N6, N7, b9["budget"].get("norm_legacy")))
        eq("а оставшиеся дни — с новой нормой (+1 000 в день: 17 000 / 17)", (nd9.get("norm"), nd9.get("norm", 0) - nd8.get("norm", 0)),
           (норма_вручную(nd9.get("sum", 0), nd9.get("have", 0), 17), 1000))
        st, r = await post("/api/owner/finance/book/day/undo", {"day": "2026-12-15", "as": "Тест"})
        b10, nd10 = await нд()
        eq("15-е вернули к распределению: норма из дня ушла, день снова среди оставшихся",
           (st, (await db.fin_days_get("2026-12-15", "2026-12-15"))["2026-12-15"].get("norm"), "2026-12-15" in nd10.get("left", []), nd10.get("days")),
           (200, None, True, 18))
        eq("у вернутого дня — норма оставшихся; его суммы остаются вписанными, как и раньше при возврате",
           (день(b10, "2026-12-15")["norm"], день(b10, "2026-12-15")["collected"], день(b10, "2026-12-15")["collected_src"]),
           (nd10.get("norm"), 2000, "manual"))
        eq("предложение 13-го — новая норма", день(b10, "2026-12-13")["collected"], nd10.get("norm"))
        st, r = await post("/api/owner/finance/book/month", {"month": МЕС, "field": "norm", "value": 9000, "as": "Тест"})
        b11, _ = await нд()
        bu11 = b11["budget"]
        eq("норма руками 9 000 — главнее: у оставшихся дней и в бюджете; расчёт — подсказкой",
           (st, bu11.get("norm"), bu11.get("norm_set"), bu11.get("norm_auto"), день(b11, "2026-12-20")["norm"]),
           (200, 9000, True, нужно(b11)["norm"], 9000))
        eq("предложение 13-го — по норме руками", день(b11, "2026-12-13")["collected"], 9000)
        Ф["руками"] = b11
        st, r = await post("/api/owner/finance/book/month", {"month": МЕС, "field": "norm", "value": None, "as": "Тест"})
        b12, nd12 = await нд()
        eq("норму руками стёрли — снова расчёт", (b12["budget"].get("norm"), b12["budget"].get("norm_set")), (nd12.get("norm"), False))

        раздел("── Г. Зарплаты ──")
        st, r = await post("/api/owner/finance/book/pay/out", {"name": "Тест-Первый", "amount": 4000, "day": СЕГОДНЯ, "month": МЕС, "as": "Тест"})
        b13, nd13 = await нд()
        eq("выдали 4 000 за декабрь: в «Зарплатах» нужно меньше на 4 000, в РП — тоже; норма та же",
           (st, строки(nd12).get("Зарплаты", 0) - строки(nd13).get("Зарплаты", 0), nd12.get("rp", 0) - nd13.get("rp", 0), nd13.get("norm")),
           (200, 4000, 4000, nd12.get("norm")))
        eq("строка зарплат: за декабрь и за ноябрь", (зп(nd13)["cur"], зп(nd13)["prev"]), (ФОНД - 4000, 0))
        st, r = await post("/api/owner/finance/book/pay/out", {"name": "Тест-Второй", "amount": 3000, "day": СЕГОДНЯ, "month": "2026-11", "as": "Тест"})
        b14, nd14 = await нд()
        eq("выдали 3 000 за ноябрь: ноябрь до начала учёта — его ведомость не в счёт, в РП меньше на 3 000",
           (st, зп(nd14)["prev"], nd13.get("rp", 0) - nd14.get("rp", 0)), (200, 0, 3000))
        Ф["зарплаты"] = b13

    # учёт с ноября: ведомость ноября в счёт — что не выплачено, то нужно
    await база(старт="2026-11-01")
    for n, rate in ЛЮДИ:
        await db.fin_entry_add({"_id": f"P{n}", "day": "2026-12-10", "book": "rp", "amount": rate - 1500, "who": n,
                                "line": "", "kind": "salary", "pay_month": "2026-11", "comment": "", "by": "Тест"})
    b, nd = await книга(), None
    nd = нужно(b)
    sal = зп(nd)
    eq("учёт с ноября: за ноябрь не выплачено по 1 500 у двоих — 3 000 в «Зарплатах»", (sal["cur"], sal["prev"], sal["v"]), (ФОНД, 3000, ФОНД + 3000))
    Ф["ноябрь в учёте"] = b

    раздел("── Д. Месяц впереди, месяц до декабря, закрытый месяц ──")
    await база(месяц_статей="2027-01")
    b = await книга("2027-01")
    nd = b["budget"].get("need") or {}
    ждём = нужно_вторым_счётом(месяц="2027-01")
    eq("январь, смотрим 16 декабря: нужно — весь план января и копилка на февраль", строки(nd) if nd else None, ждём)
    отложено = r0(sum(копилка_месяца(nxt, p, plan, "2027-01")[2] for _, _, g, _, plan, p, nxt in СТАТЬИ if g == "rent" and nxt))
    eq("уже есть — отложенное в декабре на январские платежи (по дням), РП не в счёт",
       (nd.get("mode"), nd.get("have"), nd.get("prev"), nd.get("rp")), ("future", отложено, отложено, 0))
    eq("норма января — на все 31 день", (nd.get("days"), nd.get("norm")), (31, норма_вручную(nd.get("sum", 0), отложено, 31)))
    Ф["январь"] = b
    await база(месяц_статей="2026-11")
    b = await книга("2026-11")
    bu = b["budget"]
    eq("ноябрь — по-прежнему: план / 30 дней, годовая на 1/12, без страницы нормы",
       (bu.get("need"), bu.get("norm"), bu["rent"]["plan"]),
       (None, норма_вручную(ПРЕЖНИЙ_ПЛАН, 0, 30), sum(x[4] / x[5] for x in СТАТЬИ if x[2] == "rent")))
    Ф["ноябрь"] = b
    await база()
    for d in ("2026-12-13", "2026-12-14", "2026-12-15"):
        await db.fin_day_set(d, {"ok": True, "aside": 10000, "collected": 3000, "norm": 7700, "ok_by": "Тест"})
    ДЕНЬ_СЕЙЧАС[0] = "2027-01-03"
    b = await книга()
    nd = b["budget"].get("need") or {}
    eq("декабрь из января, все дни подтверждены: дней к распределению нет, норма — последнего дня в учёте",
       (nd.get("mode"), nd.get("days"), nd.get("norm"), b["budget"]["norm"]), ("past", 0, 0, день(b, "2026-12-15")["norm"]))
    eq("это норма, с которой 15-е подтверждено", b["budget"]["norm"], 7700)
    ДЕНЬ_СЕЙЧАС[0] = СЕГОДНЯ

    раздел("── Д2. Хватает ──")
    await база()
    await db.fin_month_set(МЕС, {"rp_open": 400000})
    b = await книга()
    nd = нужно(b)
    eq("в РП больше, чем нужно до конца месяца: норма 0, запас — разница", (nd["norm"], nd["put"], nd["spare"]),
       (0, 0, (nd["have"] or 0) - (nd["sum"] or 0)))
    eq("предложение РП+ 15-го — ничего, вся выручка без Барракуды — ЧП", (день(b, "2026-12-15")["collected"], день(b, "2026-12-15")["np_plus"]),
       (0, 25000 - 12500))
    Ф["хватает"] = b
    return Ф


# ── Е. Страница ─────────────────────────────────────────────────────────────
def _функция(src, имя):
    for заголовок in (f"async function {имя}(", f"function {имя}("):
        i = src.find("\n" + заголовок)
        if i >= 0:
            i += 1
            break
    else:
        raise ValueError(имя)
    j = src.index("{", src.index(")", i)); depth = 0
    for k in range(j, len(src)):
        depth += src[k] == "{"; depth -= src[k] == "}"
        if depth == 0:
            return src[i:k + 1]
    raise ValueError(имя)


def _строка(src, начало):
    i = src.index("\n" + начало) + 1
    return src[i:src.index("\n", i)]


ФУНКЦИИ = ("fbFmt", "fbFmtN", "fbCls", "fbB", "fbTile", "fbCapT", "fbIn", "fbInFmt", "escS", "fbNormMon", "fbNormRow",
           "fbNormNeedRows", "fbNormHaveRows", "fbNormMonPrep", "fbNormPage", "fbPageInfo", "fbRentPage", "fbLineSub",
           "fbValues", "accFinBud", "fbAn", "fbPaint")

JS = r'''
const fs = require('fs');
const inp = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = {};
const strip = h => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
global.fbDueHtml = (d, to) => `Следующий платёж: <b>${d}</b>`;
global._dayIsoFor = () => inp.today;
global.fbLineRow = (l, kid, name) => `<row id="${l.id}">${fbLineSub(l)}</row>`;
global.fbBldName = l => l.name; global.fbBudDepRow = () => ''; global.fbNewRow = () => ''; global._FB_PLUS = '+';
global._SC_CHEV = '>'; global.fbCap = m => `<cap>${m}</cap>`; global.fbBudLines = () => '<lines></lines>'; global.fbDragInit = () => {};
global.fbSalaryPage = () => 'salary'; global.fbCarPage = () => 'car'; global.fbAdsPage = () => 'ads'; global.fbLinePage = () => 'line';
const mid = {innerHTML: ''};
const QS = {};
global.document = {getElementById: id => id === 'accMid' ? mid : null, querySelectorAll: sel => QS[sel] || []};
global.fbAnalysis = () => ''; global.fbPeopleHtml = () => ''; global.fbNpList = () => ''; global.ACC_VIEW = 'finbud';
global.fbCur = () => ({people: [], totals: {}, usd: 0}); global.fbItemSums = () => ({fine: 0, advance: 0, loan: 0});
global.fbWal = () => null; global.fbSafeAll = () => 0; global.fbRpOutMonth = () => 0; global.fbRpOutSum = () => 0;
global.accDay = () => inp.today; global.fbDayOf = () => null; global.fbMonthNow = () => inp.month;
for(const [имя, b] of Object.entries(inp.books)){
  FB.months = {[b.month]: b}; FB.month = b.month; FB.page = {kind: 'norm', id: ''};
  global.fbBook = m => FB.months[m] || null;
  const info = fbPageInfo(b);
  const r = {title: info ? info.title : null, text: info ? strip(info.html) : '',
             html: info ? info.html.replace(/[  ]/g, ' ') : ''};
  FB.page = {kind: 'rent', id: ''};
  const rent = fbPageInfo(b);
  r.rent = rent ? strip(rent.html) : '';
  r.subs = ((b.budget || {}).lines || []).filter(l => l.group === 'rent').map(l => [l.id, strip(fbLineSub(l))]);
  FB.page = null;
  global.fbMonthScreen = async () => b;
  await accFinBud();
  const m = mid.innerHTML.match(/<button class="sc-r fb-normh[^"]*" id="fbNormH" onclick="([^"]+)"/);
  r.normRow = m ? m[1] : null;
  r.normBox = /id="fbNorm"(?! hidden)[^>]*>/.test(mid.innerHTML.replace(/id="fbNorm" hidden/, 'id="fbNorm"HID')) ? 'open' : 'hidden';
  r.V = fbValues();
  out[имя] = r;
}
// перерисовка на месте (настоящая fbPaint): страница открыта по одной книге, пришла другая — число и подпись расчёта
// меняются без перерисовки страницы. Узлы — подделки: <b data-f="nd.norm"> с <u data-fu="nd.norm_u"> внутри.
function наМесте(с, на){
  const b0 = inp.books[с], b1 = inp.books[на];
  FB.months = {[b0.month]: b0}; FB.month = b0.month; FB.page = {kind: 'norm', id: ''};
  global.fbBook = m => FB.months[m] || null;
  const info = fbPageInfo(b0);
  if(!info){ FB.page = null; return null; }          // страницы нет — пункты проваливаются, прогон не падает
  const html = info.html;
  const um = html.match(/<b data-f="nd\.norm"[^>]*>[^<]*<u( data-fu="([^"]+)")?>([^<]*)<\/u>/);
  const u = {dataset: um && um[2] ? {fu: um[2]} : {}, textContent: um ? um[3] : ''};
  Object.defineProperty(u, 'outerHTML', {get(){ return `<u>${u.textContent}</u>`; }});
  const b = {dataset: {f: 'nd.norm'}, innerHTML: '', querySelector: q => q === 'u' ? u : null, classList: {remove(){}, add(){}, contains: () => false}};
  QS['#accMid [data-f]'] = [b]; QS['#accMid [data-fu]'] = um && um[2] ? [u] : [];
  const было = u.textContent;
  FB.months = {[b1.month]: b1};
  fbPaint();
  for(const k in QS) delete QS[k];
  FB.page = null;
  // в настоящем документе подпись — тот самый <u> внутри числа: число без старой подписи + её нынешний текст
  return {было, стало: u.textContent, число: strip(b.innerHTML.replace(/<u>[^<]*<\/u>/, '')) + ' ' + u.textContent};
}
out.наМесте = {руками: наМесте('начало', 'руками'), сняли: наМесте('руками', 'начало')};
process.stdout.write(JSON.stringify(out));
'''


def страница_js(книги, src=None):
    src = src if src is not None else open(СТРАНИЦА, encoding="utf-8").read()
    пост = "\n".join(_строка(src, x) for x in ("const MONTHS_RU = ", "const MONTHS_GEN = "))
    if not пост.rstrip().endswith(";"):
        # MONTHS_GEN — в две строки
        i = src.index("\nconst MONTHS_GEN = ") + 1
        пост = _строка(src, "const MONTHS_RU = ") + "\n" + src[i:src.index(";", i) + 1]
    fb = "var FB = {month: null, months: {}, at: {}, page: null, normOpen: false};"
    def тело(f):
        try:
            return _функция(src, f)
        except ValueError:                # прежняя страница: функции нет — заглушка, пункты проваливаются
            return f"function {f}(){{ return ''; }}"
    js = пост + "\n" + fb + "\n" + "\n".join(тело(f) for f in ФУНКЦИИ) + "\n(async () => {" + JS + "})();"
    данные = {"books": книги, "today": СЕГОДНЯ, "month": МЕС}
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "t.js"), "w", encoding="utf-8").write(js)
        json.dump(данные, open(os.path.join(tmp, "c.json"), "w", encoding="utf-8"), default=str)
        r = subprocess.run(["node", os.path.join(tmp, "t.js"), os.path.join(tmp, "c.json")], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError("node упал: " + r.stderr[-800:])
    return json.loads(r.stdout)


def чистые(b):
    return json.loads(json.dumps(b, default=str))


def страница(Ф, src=None):
    раздел("── Е. Страница ──")
    книги = {k: чистые(Ф[k]) for k in ("начало", "долг", "руками", "зарплаты", "ноябрь в учёте", "январь", "ноябрь", "хватает")}
    П = страница_js(книги, src)
    п, b = П["начало"], книги["начало"]
    nd, bu = нужно(b), М(b["budget"])
    f = lambda n: "—" if n is None else f"{n:,}".replace(",", " ")
    neg = lambda n: None if n is None else -n
    рента = М(bu["rent"] or {})
    eq("«Бюджет» декабря: строка «РП+ ежедневная норма» ведёт на свою страницу", п["normRow"], "fbPageOpen('norm','')")
    eq("ноябрь — как было: строка раскрывает расчёт на месте", П["ноябрь"]["normRow"], "fbNormToggle()")
    eq("страница нормы называется «РП+ ежедневная норма»; в ноябре её нет", (п["title"], П["ноябрь"]["title"]), ("РП+ ежедневная норма", None))
    t = п["text"]
    eq("плитки: «Нужно», «Уже есть», «В день» — числами книги",
       all(x in t for x in (f"Нужно {f(nd['sum'])} AED", f"Уже есть {f(nd['have'])} AED", f"В день {f(bu['norm'])} AED")), True)
    eq("расчёт: отложить / дней = в день", f"{f(nd['put'])} / {nd['days']} дн = {f(nd['norm'])} в день" in t, True)
    eq("разделы «Нужно до конца месяца» — каждый своим числом",
       [f"{r['t'] if r['k'] != 'save' else 'На аренду января'} {f(r['v'])} AED" in t for r in nd["rows"]], [True] * len(nd["rows"]))
    eq("копилка — «На аренду января»", "На аренду января" in t and "На аренду января" not in П["ноябрь"]["text"], True)
    eq("«Уже есть»: в РП наличными и криптой, крипта дней к распределению — с минусом",
       all(x in t for x in (f"В РП · наличными {f(nd['rp'])} AED", f"В РП · криптой {f(nd['rp_cr'])} AED",
                            f"Крипта дней к распределению −{f(nd['cr_wait'])} AED")), True)
    eq("долга фонда нет — строки «не вернулось» нет", "не вернулось" in t, False)
    д = нужно(книги["долг"])
    eq("долг фонда есть — «Барракуде из РП · не вернулось» в «Уже есть»", f"Барракуде из РП · не вернулось {f(д['owed'])} AED" in П["долг"]["text"], True)
    eq("поле «Норма в день»: пустое, подсказка — расчёт, подпись «по расчёту»",
       ('placeholder="' + f(bu["norm_auto"]) + '"' in п["html"], 'value=""' in п["html"], "по расчёту" in t), (True, True, True))
    р = М(книги["руками"]["budget"])
    eq("норма руками: плитка «В день» — 9 000, в поле — 9 000, подсказка — расчёт",
       (f"В день {f(р['norm'])} AED" in П["руками"]["text"], 'value="9 000"' in П["руками"]["html"],
        'placeholder="' + f(р["norm_auto"]) + '"' in П["руками"]["html"]), (True, True, True))
    eq("норма руками: расчёт под плитками подписан «по расчёту», а не «в день»; без нормы руками — «в день»",
       (f"= {f(нужно(книги['руками'])['norm'])} по расчёту" in П["руками"]["text"], "по расчёту" in П["руками"]["text"].split("Нужно до конца")[0],
        f"= {f(nd['norm'])} в день" in t, "по расчёту" in t.split("Нужно до конца")[0]), (True, True, True, False))
    eq("подпись расчёта в числах страницы: «по расчёту» при норме руками, «в день» без неё",
       (П["руками"]["V"].get("nd.norm_u"), п["V"].get("nd.norm_u")), ("по расчёту", "в день"))
    нм = П.get("наМесте") or {}
    eq("норму задали руками на открытой странице — подпись расчёта сменилась на месте, число — расчёт",
       нм.get("руками"), {"было": "в день", "стало": "по расчёту", "число": f(нужно(книги["руками"])["norm"]) + " по расчёту"})
    eq("норму руками сняли — снова «в день»", нм.get("сняли"), {"было": "по расчёту", "стало": "в день", "число": f(nd["norm"]) + " в день"})
    s = зп(нужно(книги["зарплаты"]))
    eq("«Зарплаты» за один месяц — одним числом, без подписи",
       (f"Зарплаты {f(s['v'])} AED" in П["зарплаты"]["text"], "за декабрь" in П["зарплаты"]["text"]), (True, False))
    s = зп(нужно(книги["ноябрь в учёте"]))
    eq("за два месяца — с раскладкой «за декабрь … · за ноябрь …»",
       f"Зарплаты за декабрь {f(s['cur'])} · за ноябрь {f(s['prev'])} {f(s['v'])} AED" in П["ноябрь в учёте"]["text"], True)
    я = нужно(книги["январь"])
    eq("январь: «Уже есть» — «Отложено в декабре на аренду», копилка — «На аренду февраля»",
       (f"Отложено в декабре на аренду {f(я['prev'])} AED" in П["январь"]["text"], "На аренду февраля" in П["январь"]["text"],
        "В РП" in П["январь"]["text"]), (True, True, False))
    х = нужно(книги["хватает"])
    eq("хватает — «Хватает · запас» вместо расчёта", (f"Хватает · запас {f(х['spare'])} AED" in П["хватает"]["text"],
                                                    " дн = " in П["хватает"]["text"]), (True, False))
    eq("«Аренда офисов»: строка «На аренду января» — копилка из книги",
       (f"На аренду января {f(рента['save'])} AED" in п["rent"], "На аренду" in П["ноябрь"]["rent"]), (True, False))
    subs = dict(п["subs"])
    eq("у билдинга, чьё окно началось, — «копим с …»: Б1 — с 5.12, Б2 (платёж 20 декабря) — с 20.11; Б3 (10 марта) — ещё нет",
       (subs.get(Б1), subs.get(Б2), subs.get(Б3)),
       ("Следующий платёж: 2027-01-05 копим с 5.12", "Следующий платёж: 2026-12-20 копим с 20.11", "Следующий платёж: 2027-03-10"))
    eq("в ноябре «копим с» нет", any("копим" in x for _, x in П["ноябрь"]["subs"]), False)
    V = п["V"]
    eq("числа страницы обновляются на месте: нужно, есть, отложить, дни, норма, разделы",
       ([V.get("nd." + k) for k in ("sum", "have", "put", "days", "norm", "rp", "rp_cr", "cr_wait_neg")] + [V.get("nd.r." + r["k"]) for r in nd["rows"]] + [V.get("bu.rent_save")]),
       ([nd[k] for k in ("sum", "have", "put", "days", "norm", "rp", "rp_cr")] + [neg(nd["cr_wait"])] + [r["v"] for r in nd["rows"]] + [рента["save"]]))


# ── Ж. Чуткость ─────────────────────────────────────────────────────────────
def _подмена(mod, имя, a, b):
    было = getattr(mod, имя)
    src = inspect.getsource(было)
    assert src.count(a) == 1, (имя, a, src.count(a))
    exec(compile(src.replace(a, b), имя + "_mut", "exec"), mod.__dict__)
    return было


ПОРЧИ = (
    ("копим не месяцем раньше, а с самого дня платежа", bn, "window", "start = add_months(pay_day, -1)", "start = add_months(pay_day, 0)"),
    ("доля окна — весь месяц, а не дни окна в нём", bn, "share", "lo = max(_d(start), _d(first))", "lo = _d(first)"),
    ("копилка — на платёж этого месяца, а не следующего", bn, "rent_month", "save = share(after, amount, first, last) if after else 0.0",
     "save = sum(share(p, amount, first, last) for p in pays)"),
    ("норма — вниз до сотни", bn, "ceil100", "math.ceil(x / 100.0 - 1e-9)", "math.floor(x / 100.0)"),
    ("у билдингов — прежнее правило: сумма / период", fr, "_budget", "plan_m = rr[\"pay\"]", "pass"),
    ("перерасход статьи уменьшает нужное по другим", fr, "_budget", 'sec["v"] += max(0.0, plan_m - f)', 'sec["v"] += plan_m - f'),
    ("оплата сверх платежа месяца не уменьшает копилку", fr, "_budget", 'sec["save"] += max(0.0, rr["save"] - max(0.0, f - plan_m))', 'sec["save"] += rr["save"]'),
    ("прежняя норма — уже по новому плану", fr, "_budget", "norm_auto(total_old + calc._n(salary.get(\"plan\")), ndays)", "norm_auto(total, ndays)"),
    ("«уже есть» без долга фонда — долг поднимает норму", fr, "_norm_need", "have = rp + rp_cr + owed - cr_wait", "have = rp + rp_cr - cr_wait"),
    ("крипта дней к распределению не вычитается — считается дважды", fr, "_norm_need", "have = rp + rp_cr + owed - cr_wait", "have = rp + rp_cr + owed"),
    ("делится на все дни месяца, а не на оставшиеся", fr, "_norm_need", "k = len(left_days)", "k = len(days)"),
    ("ведомость прошлого месяца в счёте и до начала учёта", fr, "_norm_need", "if not start or pm >= str(start)[:7] else 0.0", "if True else 0.0"),
    ("зарплаты — весь фонд, выплаченное не в счёт", fr, "_sal_rest", 'rest += max(0.0, due - calc._n(r.get("paid")))', "rest += max(0.0, due)"),
    ("месяц впереди: «уже есть» — РП, а не отложенное", fr, "_norm_need", "        have = prev\n", "        have = calc._n(safe.get(\"rp\"))\n"),
    ("к распределению — и подтверждённые дни", fr, "build", "is_left = new and not before and not ok_d and (d >= today or base > 0)",
     "is_left = new and not before and (d >= today or base > 0)"),
    ("норма руками не главнее", fr, "build", 'use = calc._i(calc._n(mdoc["norm"])) if mdoc.get("norm") is not None else nb["norm"]', 'use = nb["norm"]'),
    ("предложение дней к распределению — не по норме", fr, "build", 'r["collected"] = _rp_offer(use, calc._n(r["cr_in"]), mt["base"], r["aside"])', "pass"),
    ("норма подтверждённого дня не читается — прежняя", fr, "build", 'elif ok_d and m.get("norm") is not None:', "elif False:"),
    ("при подтверждении норма в день не пишется", fr, "handle_day_ok", 'fields["norm"] = keep_norm', "pass"),
    ("при возврате норма остаётся в дне", fr, "handle_day_undo", 'unset=["ok", "ok_at", "ok_by", "norm"]', 'unset=["ok", "ok_at", "ok_by"]'),
)

ПОРЧИ_СТРАНИЦЫ = (
    ("строка нормы раскрывается на месте и в декабре", "${bu.need ? `<button class=\"sc-r fb-normh\" id=\"fbNormH\" onclick=\"fbPageOpen('norm','')\">",
     "${false ? `<button class=\"sc-r fb-normh\" id=\"fbNormH\" onclick=\"fbPageOpen('norm','')\">"),
    ("страницы нормы нет", "if(pg.kind === 'norm') return bu.need ?", "if(pg.kind === 'norm') return false ?"),
    ("расчёт делит всё нужное, а не то, что отложить", "<b data-f=\"nd.put\">${fbFmt(nd.put)}</b>", "<b data-f=\"nd.put\">${fbFmt(nd.sum)}</b>"),
    ("«Хватает» не показывается", "    : nd.put > 0 ? `<div class=\"sc-r fb-r fb-eqn\">", "    : true ? `<div class=\"sc-r fb-r fb-eqn\">"),
    ("«На аренду» — не тем месяцем", "if(r.k === 'save') t = `На аренду ${fbNormMon(nd.save_month, true)}`;", "if(r.k === 'save') t = `На аренду ${fbNormMon(FB.month, true)}`;"),
    ("у зарплат нет «за ноябрь»", "r.prev ? `за ${fbNormMon(nd.prev_month)} ${fbFmt(r.prev)}` : ''", "''"),
    ("крипта дней к распределению — без минуса", "'nd.cr_wait_neg', -nd.cr_wait)", "'nd.cr_wait_neg', nd.cr_wait)"),
    ("долг фонда в «Уже есть» не показан", "nd.owed > 0 ? fbNormRow('Барракуде из РП · не вернулось'", "false ? fbNormRow('Барракуде из РП · не вернулось'"),
    ("январь: «Уже есть» — как у текущего месяца", "  if(nd.mode === 'future')\n", "  if(false)\n"),
    ("подсказка поля — норма, а не расчёт", "{ph: fbFmt(bu.norm_auto), phk: 'bu.norm_auto', eu: 'по расчёту'}", "{ph: fbFmt(bu.norm), phk: 'bu.norm_auto', eu: 'по расчёту'}"),
    ("плитка «В день» — расчёт, а не норма (руками не видно)", "${fbTile('В день', 'bu.norm', bu.norm)}", "${fbTile('В день', 'bu.norm', bu.norm_auto)}"),
    ("на «Аренде офисов» нет копилки", "${rent.save ? `<div class=\"sc-r fb-r\"><span>На аренду", "${false ? `<div class=\"sc-r fb-r\"><span>На аренду"),
    ("«копим с» и до начала окна", "if(l.next_due && l.save_start && l.save_start <= _dayIsoFor(0))", "if(l.next_due && l.save_start)"),
    ("числа страницы на месте не обновляются", "    for(const r of nd.rows || []) V['nd.r.' + r.k] = r.v;", ""),
    ("норма руками — расчёт всё равно «в день»", "{unit: bu.norm_set ? 'по расчёту' : 'в день', uk: 'nd.norm_u'}", "{unit: 'в день', uk: 'nd.norm_u'}"),
    ("подпись расчёта на месте не меняется", "  document.querySelectorAll('#accMid [data-fu]').forEach(el => { const v = V[el.dataset.fu]; if(v !== undefined) el.textContent = v; });\n", ""),
    ("подпись расчёта в числах страницы — всегда «в день»", "    V['nd.norm_u'] = bu.norm_set ? 'по расчёту' : 'в день';", "    V['nd.norm_u'] = 'в день';"),
)


async def _тихо(f):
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


async def поломки(Ф):
    раздел("── Ж. Порчи сервера: каждую ловят пункты ──")

    async def прогон():
        правило()
        страница(await сценарий())
    for имя, mod, функция, a, b in ПОРЧИ:
        было = _подмена(mod, функция, a, b)
        try:
            поймано, упал = await _тихо(прогон)
        finally:
            setattr(mod, функция, было)
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)
    поймано, упал = await _тихо(прогон)
    eq("после возврата правил сценарий снова чистый", (поймано, упал), (0, ""))
    раздел("── Ж2. Порчи страницы: каждую ловят пункты ──")
    чистая = open(СТРАНИЦА, encoding="utf-8").read()
    for имя, a, b in ПОРЧИ_СТРАНИЦЫ:
        if чистая.count(a) != 1:
            eq(f"образец порчи встречается на странице один раз: {имя}", чистая.count(a), 1)
            continue
        испорчена = чистая.replace(a, b)

        async def прогон_стр():
            страница(Ф, испорчена)
        поймано, упал = await _тихо(прогон_стр)
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)


async def main():
    правило()
    Ф = await сценарий()
    страница(Ф)
    if FAIL or os.environ.get("BUDGET_NORM_FAST"):
        print("── Ж. порчи не гонялись" + (": сценарий не прошёл ──" if FAIL else " (BUDGET_NORM_FAST) ──"))
    else:
        await поломки(Ф)
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
