"""«Бюджет» → плитка «Осталось» → страница «Осталось»: на что конкретно ещё
остались деньги.

Владелец, 17 дек 2026: «сделай, когда я нажимаю на осталось 244, открывалась
страница, чтобы я видел, на что бы конкретно у меня ещё остались деньги …
в максимально прозрачном, интуитивно понятном виде, не захламляй, не
нагромождай».

Исполняется настоящее: ручки сервера через настоящее приложение aiohttp на базе
в памяти — оплаты зданий, траты по статьям, депозит и расход без статьи (POST
book/entry), аванс и долг (POST book/pay/item), выплата зарплаты (POST
book/pay/out), книга месяца (GET book); функции страницы из owner/index.html в
node на ответах этих ручек (fbBudPages — прежняя accFinBud, fbTile, fbB, fbIn, fbCap, fbCapT,
fbPageOpen, fbPageBack, fbPageInfo, fbPageRender, fbBudRepaint, fbLeftPage,
fbLeftSec, fbLeftItem, fbLeftToggle, fbBudGroupExpand, fbBldName, fbDayT,
fbNormMon, fbMonthT, fbFmt, escS). Ожидаемое — вторым счётом: план статей,
оклады, оплаты и выплаты, что тест сам положил; копилка — дни окна платежа,
что приходятся на декабрь; коды районов — из config_offices.

  А. Сервер: разделы «Осталось» в сумме — ровно «Осталось» «Бюджета» и те же,
     что у страницы нормы; в разделе — люди, здания, статьи, в сумме — ровно
     число раздела; выплачено, оплачено, потрачено — как записано; ЧП и
     депозит — не в счёт; оплачено сверх платежа — из копилки; ноябрь
     (прежнее правило) — тоже есть, без «На аренду».
  Б. Страница: плитка «Осталось» на «Бюджете» — кнопка на страницу; на ней те
     же три плитки, «На что» и разделы, свёрнутые; раскрыл — кто, какое здание
     и день, какая статья, сколько уже выплачено, оплачено, потрачено;
     перерасход — красным с минусом; назад — «Бюджет».
  В. Чуткость: испорченные правила сервера и страницы тест ловит пунктами.

    python3 tools/test_left_page.py            (LEFT_PAGE_FAST=1 — без порч)
"""
import asyncio, inspect, json, math, os, subprocess, sys, tempfile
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
import db, finance_routes as fr, owner_auth, backdate, rates, fin_start, tron   # noqa: E402
import crypto_book as cb, config_staff as staff, wallet_routes as wr  # noqa: E402
import pay_notify                                                     # noqa: E402
from config_offices import OFFICES                                    # noqa: E402

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
СЕГОДНЯ, СТАРТ = "2026-12-16", "2026-11-01"
# Районы — настоящие (имя из config_offices); в выводе — только код района
Р = [(o["name"], o["code"]) for o in OFFICES]


def _коды(s):
    for n, c in sorted(Р, key=lambda x: -len(x[0])):
        s = s.replace(n, c)
    return s


FAIL, ВСЕГО, ТИХО = [], [0], [False]
def eq(имя, дали, ждём):
    ок = дали == ждём
    ВСЕГО[0] += not ТИХО[0]               # пункты прогонов с порчами не считаются
    if not ТИХО[0]:
        print(_коды(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}")))
    if not ок:
        FAIL.append(имя)
def раздел(t):
    if not ТИХО[0]:
        print(t)

# ── Ничего наружу: ни владельцу, ни водителям ────────────────────────────────
owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
if hasattr(owner_auth, "install_alerter"):
    owner_auth.install_alerter(None)
async def _молча(*a, **k): return None
backdate.notify = _молча
pay_notify.tell_safe = _молча
fr._pn.tell_safe = _молча
async def _курс(): return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.67}]}
rates.get_rates = _курс
wr._rate = lambda: 3.5
wr.TRON_RECEIVE_ADDRESS = "TTestWallet00000000000000000000001"
async def _old(): return []
wr.old_addresses = _old
async def _bal(a): return {"usdt": 0, "trx": 0, "unknown": False}
async def _tr(a, limit=200, pages=6, min_ts=0): return []
tron.get_balance, tron.get_transfers = _bal, _tr
async def _собрано(day, *a, **k): return [], []
fr._cash_wait = _собрано
fr._biz_day = lambda *a, **k: СЕГОДНЯ
# расписание пусто: люди — вписанные руками, с ролями
staff.SENIOR_OPERATORS = []
staff.operators = lambda: []
staff.operator_names = lambda: []
staff.all_drivers = lambda: []
staff.all_driver_names = lambda: []
staff.roster_rows = lambda: []
staff.AWAY.clear()
staff.sync_away = _молча


# ── Сценарий ─────────────────────────────────────────────────────────────────
# Здания — настоящие районы; «Склад» и «Кладовая» — здания не из районов: кода
# у них нет. Офис и рент машины стоят в списке статей после других — первыми
# их ставит сервер.
def статья(lid, month, name, plan, group="", kind="", period=1, nxt="", span=0, cur="AED", ord_=0):
    return {"_id": lid, "month": month, "name": name, "group": group, "kind": kind, "plan": plan,
            "period": period, "next": nxt, "span": span, "cur": cur, "ord": ord_, "due": 0, "note": ""}
СТАТЬИ = [
    статья("B1", "2026-12", "Аренда " + Р[0][0], 120000, "rent", period=12, nxt="2027-01-05", ord_=1),
    статья("B2", "2026-12", "Аренда " + Р[1][0], 9000, "rent", nxt="2026-12-20", ord_=2),
    статья("B3", "2026-12", "Аренда " + Р[2][0], 60000, "rent", period=12, nxt="2027-03-10", ord_=3),
    статья("B4", "2026-12", "Аренда " + Р[3][0], 6500, "rent", nxt="2026-12-26", ord_=4),
    статья("B5", "2026-12", "Аренда " + Р[4][0], 8000, "rent", nxt="2026-12-27", ord_=5),
    статья("SK", "2026-12", "Аренда Склад", 1000, "rent", nxt="2026-12-01", ord_=6),
    статья("KL", "2026-12", "Аренда Кладовая", 2000, "rent", ord_=7),                     # без даты платежа
    статья("OF", "2026-12", "Аренда офис", 31000, "rent", "office", nxt="2026-12-05", ord_=8),
    статья("GAR", "2026-12", "Гараж и ТО", 6000, "auto", "pool", ord_=10),
    статья("BEN", "2026-12", "Бензин", 14000, "auto", "pool", ord_=11),
    статья("PARK", "2026-12", "Парковка", 1000, "auto", "pool", ord_=12),
    статья("CAR", "2026-12", "Тест Рент", 4500, "car", nxt="2026-12-02", span=3, ord_=13),
    статья("PROD", "2026-12", "Продукты", 8000, "home", "pool", ord_=20),
    статья("HOZ", "2026-12", "Хоз. нужды", 2000, "home", "pool", ord_=21),
    статья("SIM", "2026-12", "Sim", 3500, "sim", "pool", ord_=30),
    статья("TIC", "2026-12", "Билеты", 3000, "", "pool", ord_=40),
    статья("VIZ", "2026-12", "Визы", 2000, "", "pool", ord_=41),
    статья("POS", "2026-12", "Посты", 500, "ads", nxt="2026-12-25", cur="USD", ord_=50),
    статья("INT", "2026-12", "Интеграция бота", 999.5, "ads", nxt="2026-12-28", ord_=51),
    # ноябрь — прежнее правило: сумма / период, копилки нет
    статья("OF11", "2026-11", "Аренда офис", 31000, "rent", "office", ord_=0),
    статья("B2_11", "2026-11", "Аренда " + Р[1][0], 9000, "rent", ord_=1),
    статья("BEN11", "2026-11", "Бензин", 14000, "auto", "pool", ord_=2),
]
# в базе — не в порядке групп: водитель первым
ЛЮДИ = (("Тест-Водитель", "driver", 7500, "AED"), ("Тест-Оператор", "operator", 9000, "AED"),
        ("Тест-Доллар", "other", 1001, "USD"), ("Тест-Старший", "senior", 10000, "AED"),
        ("Тест-Офис", "other", 12000, "AED"))

_N = [0]


async def база():
    _N[0] += 1
    db._db = AsyncMongoMockClient()[f"left_page_{_N[0]}"]
    await db.setting_set(cb.KEY, {"start_ts": int(datetime(2026, 10, 1, tzinfo=timezone.utc).timestamp() * 1000),
                                  "open_aed": 0, "rate": 3.5})
    await fin_start.set_day(СТАРТ, "тест")
    await db.fin_month_set("2026-11", {"rp_open": 300000, "budget_carried": True})
    await db.fin_month_set("2026-12", {"budget_carried": True})
    for s in СТАТЬИ:
        await db.fin_budget_set(dict(s))
    for name, role, rate, cur in ЛЮДИ:
        await db.fin_person_set(name, {"role": role, "manual": True, "work": [{"from": "2026-01-01", "to": ""}]})
        await db.fin_pay_month_set("2026-09", name, {"rate": rate, "unit": "month", "cur": cur})


async def сценарий():
    """Деньги — настоящими ручками (как «Оплатил» и «Внести расход» на «РП−»,
    «Аванс», «Долг» и «Выдать зарплату» в «Зарплатах»); то, чего ручкой не
    сделать, — записью в базу тем же видом."""
    await база()
    app = web.Application(); fr.setup(app)
    Ф = {}
    async with TestClient(TestServer(app)) as cl:
        H = {"Authorization": "tma 1"}

        async def post(path, body):
            r = await cl.post(path, json={"as": "Тест", **body}, headers=H)
            j = await r.json()
            assert r.status == 200, (path, body, r.status, j)

        расход = lambda day, line, amount, **k: post("/api/owner/finance/book/entry", {
            "day": day, "book": "rp", "amount": amount, "line": line, "pay": "cash", "comment": "", "who": "", **k})
        выдать = lambda name, amount, day, month: post("/api/owner/finance/book/pay/out", {
            "name": name, "amount": amount, "day": day, "month": month})
        пункт = lambda name, kind, amount, day: post("/api/owner/finance/book/pay/item", {
            "name": name, "kind": kind, "amount": amount, "day": day, "pay": "cash"})
        # ноябрь: офис оплачен, «Бензин» сверх плана, «Тест-Офис» получил всё
        await расход("2026-11-05", "OF11", 31000)
        await расход("2026-11-10", "BEN11", 15000)
        await выдать("Тест-Офис", 12000, "2026-11-30", "2026-11")
        # декабрь: здания — офис всё, B2 частью, B5 всё, «Склад» сверх платежа, B4 — только депозит
        await расход("2026-12-05", "OF", 31000)
        await расход("2026-12-14", "B2", 4000)
        await расход("2026-12-15", "B5", 8000)
        await расход("2026-12-02", "SK", 1500)
        await post("/api/owner/finance/book/entry", {"day": "2026-12-01", "book": "rp", "amount": 6600, "line": "B4",
                                                     "deposit": True, "comment": "", "who": ""})
        # статьи: перерасход, траты частью, ровно по плану; расход без статьи
        await расход("2026-12-09", "GAR", 6500)
        await расход("2026-12-10", "BEN", 10000)
        await расход("2026-12-11", "PARK", 1000)
        await расход("2026-12-11", "PROD", 3000)
        await расход("2026-12-12", "TIC", 3000)
        await расход("2026-12-11", "", 1500, comment="Тест-без статьи")
        # люди: аванс и выплата одному, всё — другому, долг — третьему, выплата тому, кого в фонде нет
        await пункт("Тест-Офис", "advance", 5000, "2026-12-10")
        await выдать("Тест-Офис", 2000, СЕГОДНЯ, "2026-12")
        await выдать("Тест-Старший", 10000, "2026-12-15", "2026-12")
        await пункт("Тест-Оператор", "loan", 1000, "2026-12-11")
        await выдать("Тест-Ушедший", 4000, "2026-12-09", "2026-11")
        t0 = datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc)
        for doc in (
            # запись статьи, которой в декабре уже нет, — «вне плана»
            {"_id": "zz1", "day": "2026-12-12", "book": "rp", "amount": 700, "line": "ZZ", "kind": "", "pay": "cash",
             "comment": "", "who": "", "by": "Тест", "at": t0},
            # из ЧП — не из бюджета: ни здание, ни зарплата
            {"_id": "np1", "day": "2026-12-13", "book": "np", "amount": 1234, "line": "B4", "kind": "", "pay": "cash",
             "comment": "", "who": "", "by": "Тест", "at": t0},
            {"_id": "np2", "day": "2026-12-13", "book": "np", "amount": 2000, "line": "", "kind": "salary",
             "pay_month": "2026-12", "comment": "", "who": "Тест-Оператор", "by": "Тест", "at": t0},
        ):
            await db.fin_entry_add(doc)
        Ф["книги"] = {}
        for m in ("2026-11", "2026-12"):
            r = await cl.get("/api/owner/finance/book", params={"month": m}, headers=H)
            Ф["статус " + m] = r.status
            Ф["книги"][m] = json.loads(json.dumps(await r.json(), default=str))
    return Ф


# ── Второй счёт ──────────────────────────────────────────────────────────────
def доля(сумма, платёж, месяц="2026-12"):
    """Копилка на платёж в месяце: окно — с той же даты месяцем раньше по день
    до платежа, поровну в день; в месяц — его дни окна."""
    p = date.fromisoformat(платёж)
    нач = p.replace(year=p.year - 1, month=12) if p.month == 1 else p.replace(month=p.month - 1)
    дней = (p - нач).days
    свои = sum(1 for i in range(дней) if (нач + timedelta(days=i)).isoformat()[:7] == месяц)
    return сумма * свои / дней


def ждём_декабрь(bu):
    """Разделы декабря: ключ, название, сколько осталось (точно, до подгонки
    в дирхамы) и что внутри — (кто, сколько, день, выплачено/оплачено/потрачено)."""
    usd = bu["salary"]["usd"]
    оклад = {"Тест-Водитель": 7500, "Тест-Оператор": 9000, "Тест-Доллар": 1001 * usd, "Тест-Старший": 10000,
             "Тест-Офис": 12000}
    выплачено = {"Тест-Офис": 7000, "Тест-Старший": 10000, "Тест-Оператор": 1000}
    # порядок — группами, как на странице «Зарплаты»; внутри группы — как в фонде
    фонд = [p["name"] for r in ("other", "senior", "operator", "driver") for p in bu["salary"]["people"] if p["role"] == r]
    люди = [(n, оклад[n] - выплачено.get(n, 0), "", выплачено.get(n, 0)) for n in фонд] + [("Тест-Ушедший", -4000, "", 4000)]
    к = lambda i: Р[i][1]
    здания = [(к(1), 9000 - 4000, "2026-12-20", 4000), (к(3), 6500, "2026-12-26", 0), ("Кладовая", 2000, "", 0)]
    копилка = [("Офис", доля(31000, "2027-01-05"), "2027-01-05", 0), (к(0), доля(120000, "2027-01-05"), "2027-01-05", 0),
               (к(1), доля(9000, "2027-01-20"), "2027-01-20", 0), (к(3), доля(6500, "2027-01-26"), "2027-01-26", 0),
               (к(4), доля(8000, "2027-01-27"), "2027-01-27", 0),
               ("Склад", доля(1000, "2027-01-01") - 500, "2027-01-01", 0)]       # 500 оплачено сверх платежа декабря
    авто = [("Тест Рент", 4500, "", 0), ("Гараж и ТО", -500, "", 6500), ("Бензин", 4000, "", 10000)]
    быт = [("Продукты", 5000, "", 3000), ("Хоз. нужды", 2000, "", 0)]
    рек = [("Посты", 500 * usd, "", 0), ("Интеграция бота", 999.5, "", 0)]
    s = lambda rows: sum(x[1] for x in rows)
    return [("salary", "Зарплаты", s(люди), _не_ноль(люди)), ("rent", "Аренда офисов", s(здания), здания),
            ("save", "На аренду", s(копилка), копилка), ("auto", "Расходы на автомобили", s(авто), авто),
            ("home", "Бытовые расходы", s(быт), быт), ("sim", "Sim", 3500, [("Sim", 3500, "", 0)]),
            ("ln:VIZ", "Визы", 2000, []), ("ads", "Реклама", s(рек), рек), ("off", "Вне плана", -2200, [])]


def _не_ноль(rows):
    """Кому ничего не осталось (выплачено всё) — строки нет."""
    return [x for x in rows if abs(x[1]) >= 0.5]


def ждём_ноябрь(bu):
    usd = bu["salary"]["usd"]
    фонд = [p["name"] for r in ("other", "senior", "operator", "driver") for p in bu["salary"]["people"] if p["role"] == r]
    оклад = {"Тест-Водитель": 7500, "Тест-Оператор": 9000, "Тест-Доллар": 1001 * usd, "Тест-Старший": 10000, "Тест-Офис": 12000}
    люди = [(n, оклад[n] - (12000 if n == "Тест-Офис" else 0), "", 12000 if n == "Тест-Офис" else 0) for n in фонд]
    return [("salary", "Зарплаты", sum(x[1] for x in люди), _не_ноль(люди)),
            ("rent", "Аренда офисов", 9000, [(Р[1][1], 9000, "", 0)]),
            ("auto", "Расходы на автомобили", -1000, [("Бензин", -1000, "", 15000)])]


def кто(x):
    """Строка раздела без имён районов: код района, «Офис» или имя не-района."""
    return x.get("code") or x.get("t")


def видно(left_by):
    """Что сервер отдал для страницы: разделы с не нулём и их строки."""
    return [(r["k"], r["t"], r["v"], [(кто(x), x["v"], x.get("day", ""), x.get("paid", 0)) for x in r.get("items") or []])
            for r in left_by if r["v"]]


def близко(дали, ждём):
    """Целые дирхамы против точного счёта: имена, дни и выплаченное — как есть,
    число — меньше чем на дирхам от точного и целое."""
    if len(дали) != len(ждём):
        return False
    for (k, t, v, it), (k2, t2, v2, it2) in zip(дали, ждём):
        if (k, t) != (k2, t2) or not isinstance(v, int) or abs(v - v2) >= 1 or len(it) != len(it2):
            return False
        for (n, x, d, p), (n2, x2, d2, p2) in zip(it, it2):
            if (n, d, p) != (n2, d2, p2) or not isinstance(x, int) or abs(x - x2) >= 1:
                return False
    return True


def сервер(Ф):
    раздел("── А. Сервер ──")
    eq("книги ноября и декабря — 200", (Ф["статус 2026-11"], Ф["статус 2026-12"]), (200, 200))
    bu = Ф["книги"]["2026-12"].get("budget") or {}
    lb = bu.get("left_by") or []
    дали, exp = видно(lb), ждём_декабрь(bu)
    eq("декабрь: разделы и что в них — как положили (целыми дирхамами, точный счёт — меньше дирхама)",
       близко(дали, exp), True)
    eq("разделы по порядку: зарплаты, здания, копилка, машины, быт, Sim, статьи, реклама, вне плана",
       [(k, t) for k, t, *_ in дали], [(k, t) for k, t, *_ in exp])
    eq("разделы в сумме — ровно «Осталось» «Бюджета» (на экране — целыми, половина вверх)",
       sum(r["v"] for r in lb), math.floor(bu.get("left", 0) + 0.5))
    eq("в каждом разделе строки в сумме — ровно число раздела",
       {r["k"]: sum(x["v"] for x in r["items"]) for r in lb if r.get("items")},
       {r["k"]: r["v"] for r in lb if r.get("items")})
    nd = (bu.get("need") or {}).get("rows") or []
    eq("те же разделы и числа, что в «Осталось» на странице нормы", [(r["k"], r["t"], r["v"]) for r in lb if r["v"]],
       [(r["k"], r["t"], r["v"]) for r in nd])
    ит = {r["k"]: {кто(x): x for x in r.get("items") or []} for r in lb}
    eq("зарплаты: выплачено — авансы, долги и выплаты из РП этого месяца; из ЧП — не в счёт",
       {n: x["paid"] for n, x in ит.get("salary", {}).items()},
       {"Тест-Доллар": 0, "Тест-Офис": 7000, "Тест-Оператор": 1000, "Тест-Водитель": 0, "Тест-Ушедший": 4000})
    eq("кто получил всё — его нет; кого нет в фонде, а выплачено — с минусом",
       ("Тест-Старший" in ит.get("salary", {}), (ит.get("salary", {}).get("Тест-Ушедший") or {}).get("v")), (False, -4000))
    eq("здания: B4 — депозит и расход из ЧП не оплата, платёж стоит целиком",
       (ит.get("rent", {}).get(Р[3][1]) or {}).get("v"), 6500)
    eq("здания: оплаченные (офис, B5) и «Склад», оплаченный сверх платежа, — не в «Аренде офисов»",
       sorted(set(ит.get("rent", {})) & {"Офис", Р[4][1], "Склад"}), [])
    eq("у здания — код района как на «Бюджете», офис — «Офис», остальные — имя",
       [(x.get("office"), x.get("code"), x.get("t") if not x.get("code") else "") for r in lb if r["k"] in ("rent", "save")
        for x in r["items"]],
       [(False, Р[1][1], ""), (False, Р[3][1], ""), (False, "", "Кладовая"), (True, "", "Офис"), (False, Р[0][1], ""),
        (False, Р[1][1], ""), (False, Р[3][1], ""), (False, Р[4][1], ""), (False, "", "Склад")])
    eq("имя билдинга района — имя района из настроек",
       all(x["t"] == next(n for n, c in Р if c == x["code"]) for r in lb if r["k"] in ("rent", "save") for x in r["items"] if x.get("code")),
       True)
    nbu = Ф["книги"]["2026-11"].get("budget") or {}
    nlb = nbu.get("left_by") or []
    eq("ноябрь (прежнее правило): разделы и что в них — без «На аренду»", близко(видно(nlb), ждём_ноябрь(nbu)), True)
    eq("ноябрь: разделы в сумме — «Осталось» «Бюджета»", sum(r["v"] for r in nlb), math.floor(nbu.get("left", 0) + 0.5))
    return lb


# ── Страница в node ──────────────────────────────────────────────────────────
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


def _const(src, начало):
    i = src.index("\n" + начало) + 1
    return src[i:src.index(";", i) + 1]


ФУНКЦИИ = ("fbBudPages", "fbTile", "fbB", "fbIn", "fbInFmt", "fbFmt", "fbFmtN", "fbCls", "fbCap", "fbCapT", "fbMonthT",
           "fbPageOpen", "fbPageBack", "fbPageInfo", "fbPageRender", "fbBudRepaint", "fbLeftPage", "fbLeftSec",
           "fbLeftItem", "fbLeftToggle", "fbBudGroupExpand", "fbBldName", "fbDayT", "fbNormMon", "escS")
КОНСТАНТЫ = ("const MONTHS_RU = ", "const MONTHS_GEN = ")

JS = r'''
const fs = require('fs');
const inp = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = {};
const sp = s => String(s).replace(/[  ]/g, ' ');
const strip = h => sp(String(h).replace(/<[^>]+>/g, ' ')).replace(/\s+/g, ' ').trim();
const _SC_CHEV = '<svg class="chev"></svg>', _FB_L = '<svg class="l"></svg>', _FB_R = '<svg class="r"></svg>';
// Малый DOM: середина раздела и тело открытой страницы в ней; шапка — заголовок, подзаголовок, действие
const T = {};
global._setText = (id, t) => { T[id] = t; };
let act = null;
global.fbActSet = h => { act = h; };
const mid = {scrollTop: 0, _h: ''};
Object.defineProperty(mid, 'innerHTML', {get(){ return this._h; }, set(v){ this._h = v; }});
const body = {};
Object.defineProperty(body, 'innerHTML', {get(){ return mid._h; }, set(v){ mid._h = `<div class="fb-page" id="fbPageBody">${v}</div>`; }});
global.document = {getElementById: id => id === 'accMid' ? mid : id === 'fbPageBody' && mid._h.includes('id="fbPageBody"') ? body : null};
global.ACC_VIEW = 'finbud'; global.ACC_BACK = null;
const old = JSON.parse(JSON.stringify(inp.dec)); delete old.budget.left_by; old.month = '2026-10';
global.FB = {month: '2026-12', months: {'2026-12': inp.dec, '2026-11': inp.nov, '2026-10': old}, at: {}, page: null, edit: null};
global.fbBook = m => FB.months[m] || null;
global.fbMonthScreen = async () => fbBook(FB.month);
global.fbMonthNow = () => '2026-12';
global.fbBudLines = () => '<lines></lines>';
global.fbDragInit = () => {}; global.fbFillFocus = () => {}; global.fbDayReload = () => {};
global.FB_SAL_GROUPS = []; global.fbStaffPill = n => `<pill>${n}</pill>`;
global.fbRentHistBtn = () => '<hist></hist>'; global.fbRentHistGo = () => {}; global.fbRentHistPage = () => '<renthist></renthist>';
global.fbSalaryPage = () => '<salary></salary>'; global.fbNormPage = () => '<norm></norm>'; global.fbRentPage = () => '<rent></rent>';
global.fbCarPage = () => '<car></car>'; global.fbAdsPage = () => '<ads></ads>'; global.fbLinePage = () => '<line></line>';
global.Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, selectionChanged(){}}}};
const flush = async () => { for(let i = 0; i < 6; i++) await new Promise(r => setImmediate(r)); };
// Что на экране: плитки, подпись списка, разделы (название, число, красное ли, раскрывается ли, открыт ли) и строки внутри
function экран(){
  const h = sp(mid.innerHTML);
  const tiles = [...h.matchAll(/<(div|button) class="aud-t([^"]*)"([^>]*)>\s*<span class="aud-tl">([^<]*)<\/span>\s*<b class="aud-tv[^"]*"[^>]*>([^<]*)<\/b>/g)]
    .map(m => ({tag: m[1], tap: /\btap\b/.test(m[2]), go: (m[3].match(/onclick="([^"]*)"/) || [])[1] || null, t: m[4], v: m[5]}));
  const i = h.indexOf('id="fbLeftList">');
  const list = i < 0 ? '' : h.slice(i);
  const cards = list.split('<div class="fb-card').slice(1).map(c => {
    const k = c.indexOf('<div class="fb-kids"'), head = k < 0 ? c : c.slice(0, k), kids = k < 0 ? '' : c.slice(k);
    const vm = head.match(/<b class="fb-e-v( dn)?">([^<]*)<u>AED<\/u><\/b>/);
    return {t: strip((head.match(/<span class="fb-e-b"><b>([\s\S]*?)<\/b>/) || [])[1] || head), v: vm ? vm[2] : null, red: !!(vm && vm[1]),
            group: /^ group/.test(c), open: /^ group open"/.test(c), go: (head.match(/onclick="([^"]*)"/) || [])[1] || null,
            shut: k >= 0 && /^<div class="fb-kids" hidden>/.test(kids),
            items: [...kids.matchAll(/<div class="fb-e fb-bl fb-kid"><span class="fb-e-b"><b>([\s\S]*?)<\/b>(?:<i>([\s\S]*?)<\/i>)?<\/span><b class="fb-e-v( dn)?">([^<]*)<u>AED<\/u><\/b><\/div>/g)]
              .map(m => ({code: (m[1].match(/<span class="fb-bcode">([^<]*)<\/span>/) || [])[1] || '', name: strip(m[1]), sub: strip(m[2] || ''), v: m[4], red: !!m[3]}))};
  });
  return {tiles, cap: (h.match(/<div class="sc-cap"><span>([^<]*)<\/span><\/div><div class="fb-one" id="fbLeftList">/) || [])[1] || null,
          cards, emoji: /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/u.test(h)};
}
const шапка = () => ({title: T.accTitle || null, sub: T.accSub || null, act, kind: FB.page ? FB.page.kind : null});
const раскрыть = () => { for(const c of экран().cards) if(c.go && !c.open) eval(c.go); };
(async () => {
  // 1. «Бюджет» декабря: плитка «Осталось» — кнопка на страницу
  await fbBudPages(false);
  out.main = экран();
  // книга сервера до правки (без раскладки) — плитка простая, страницы нет
  FB.month = '2026-10'; await fbBudPages(false);
  out.mainOld = экран();
  FB.page = {kind: 'left', id: '', from: null}; out.oldInfo = fbPageInfo(old); FB.page = null;
  FB.month = '2026-12'; await fbBudPages(false);
  // 2. Нажали «Осталось»
  const go = (out.main.tiles.find(t => t.t === 'Осталось') || {}).go;
  if(go) eval(go); else fbPageOpen('left', '');
  out.page = {...шапка(), back: ACC_BACK === fbPageBack, ...экран()};
  // 3. Раскрыли все разделы, что раскрываются; потом «Зарплаты» свернули
  раскрыть();
  out.open = экран();
  const зп = out.open.cards.find(c => c.t === 'Зарплаты');
  if(зп && зп.go) eval(зп.go);
  out.salShut = экран();
  // 4. Назад — «Бюджет»
  if(ACC_BACK) await ACC_BACK(); await flush();
  out.back = {kind: FB.page ? FB.page.kind : null, main: mid.innerHTML.includes('<lines></lines>'), act};
  // 5. Ноябрь (прежнее правило): та же плитка, своя страница
  FB.month = '2026-11'; FB.leftOpen = {}; await fbBudPages(false);
  const ngo = (экран().tiles.find(t => t.t === 'Осталось') || {}).go;
  if(ngo) eval(ngo); else fbPageOpen('left', '');
  out.nov = {...шапка(), ...экран()};
  раскрыть();
  out.novOpen = экран();
  process.stdout.write(JSON.stringify(out));
})().catch(e => { process.stdout.write(JSON.stringify({error: String(e && e.stack || e)})); });
'''


def страница_js(Ф, src=None):
    src = src if src is not None else open(СТРАНИЦА, encoding="utf-8").read()
    части = [_const(src, s) for s in КОНСТАНТЫ]
    for f in ФУНКЦИИ:
        try:
            части.append(_функция(src, f))
        except ValueError:                # прежняя страница: функции нет — заглушка, пункты проваливаются
            части.append(f"function {f}(){{ return ''; }}")
    js = "\n".join(части) + "\n" + JS
    данные = {"dec": Ф["книги"]["2026-12"], "nov": Ф["книги"]["2026-11"]}
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "t.js"), "w", encoding="utf-8").write(js)
        json.dump(данные, open(os.path.join(tmp, "c.json"), "w", encoding="utf-8"), default=str)
        r = subprocess.run(["node", os.path.join(tmp, "t.js"), os.path.join(tmp, "c.json")], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError("node упал: " + r.stderr[-800:])
    п = json.loads(r.stdout)
    if "error" in п:
        raise RuntimeError("страница упала: " + п["error"][:600])
    return п


def fmt(n):
    """Число как на экране (fbFmt): целыми, половина вверх, «−» и пробелы."""
    n = math.floor(n + 0.5)
    return ("−" if n < 0 else "") + f"{abs(n):,}".replace(",", " ")


МЕС = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
def день(d):
    return f"{int(d[8:])} {МЕС[int(d[5:7]) - 1]}" if d else ""


def одна_строка(r):
    """Раздел без раскрытия: внутри ничего или одна статья с тем же именем (Sim)."""
    its = r.get("items") or []
    return not its or (len(its) == 1 and its[0]["t"] == r["t"])


def строки_ждём(r):
    """Как строки раздела должны выглядеть: кто (код района / имя), подпись, число, красное ли."""
    out = []
    for x in [] if одна_строка(r) else r.get("items") or []:
        бзд = r["k"] in ("rent", "save")
        сделано = (("выплачено" if r["k"] == "salary" else "оплачено" if бзд else "потрачено") + " " + fmt(x["paid"])) \
            if x.get("paid", 0) > 0 and r["k"] != "save" else ""
        sub = " · ".join(p for p in ((день(x.get("day", "")) if бзд else ""), сделано) if p)
        out.append((x.get("code") or x["t"], sub, fmt(x["v"]), x["v"] < 0))
    return out


def на_экране(c):
    return [(x["code"] or x["name"], x["sub"], x["v"], x["red"]) for x in c["items"]]


def страница(Ф, src=None):
    раздел("── Б. Страница ──")
    П = страница_js(Ф, src)
    bu = Ф["книги"]["2026-12"]["budget"]
    lb = [r for r in bu.get("left_by") or [] if r["v"]]
    плитки = lambda e: [(t["t"], t["v"], t["tag"], t["go"]) for t in e["tiles"]]
    eq("«Бюджет»: «Осталось» — кнопка на страницу «Осталось», «План» и «Фактический расход» — простые плитки",
       плитки(П["main"]), [("План", fmt(bu["total"]), "div", None), ("Фактический расход", fmt(bu["fact"]), "div", None),
                          ("Осталось", fmt(bu["left"]), "button", "fbPageOpen('left','')")])
    eq("книга без раскладки (сервер до правки) — плитка простая, страницы нет",
       ([t["tag"] for t in П["mainOld"]["tiles"]], П["oldInfo"]), (["div", "div", "div"], None))
    с = П["page"]
    eq("нажали — страница «Осталось» · «Декабрь 2026», в шапке справа пусто, стрелка назад — страниц «Бюджета»",
       (с["title"], с["sub"], с["act"], с["kind"], с["back"]), ("Осталось", "Декабрь 2026", "", "left", True))
    eq("сверху — те же три плитки, что на «Бюджете», не кнопки", [(t["t"], t["v"], t["tag"]) for t in с["tiles"]],
       [(t, v, "div") for t, v, *_ in плитки(П["main"])])
    eq("под ними — «На что»", с["cap"], "На что")
    сек_ждём = [("На аренду января" if r["k"] == "save" else r["t"], fmt(r["v"]), r["v"] < 0) for r in lb]
    eq("разделы — те, где что-то осталось, по порядку, с числом; меньше нуля — красным",
       [(c["t"], c["v"], c["red"]) for c in с["cards"]], сек_ждём)
    eq("сумма разделов на экране — то самое «Осталось» плитки",
       sum(int(c["v"].replace("−", "-").replace(" ", "")) for c in с["cards"] if c["v"]),
       int(next((t["v"] for t in с["tiles"] if t["t"] == "Осталось"), "0").replace("−", "-").replace(" ", "")))
    раскр = {"Зарплаты", "Аренда офисов", "На аренду января", "Расходы на автомобили", "Бытовые расходы", "Реклама"}
    eq("раскрываются разделы с тем, что внутри; Sim (одна статья Sim), «Визы» и «Вне плана» — простой строкой",
       {c["t"]: bool(c["group"] and c["go"]) for c in с["cards"]}, {c["t"]: c["t"] in раскр for c in с["cards"]})
    eq("сначала все свёрнуты", [c["t"] for c in с["cards"] if c["group"] and (c["open"] or not c["shut"])], [])
    о = {c["t"]: c for c in П["open"]["cards"]}
    eq("раскрыли — все открыты", sorted(t for t, c in о.items() if c["open"] and not c["shut"]), sorted(раскр))
    for r in lb:
        t = "На аренду января" if r["k"] == "save" else r["t"]
        if t not in раскр:
            continue
        eq(f"«{t}»: внутри — кто или что, подпись, сколько; перерасход — красным с минусом",
           на_экране(о[t]) if t in о else None, строки_ждём(r))
        eq(f"«{t}»: строки в сумме — число раздела",
           sum(int(x["v"].replace("−", "-").replace(" ", "")) for x in о[t]["items"]) if t in о else None,
           int(о[t]["v"].replace("−", "-").replace(" ", "")) if t in о else 0)
    eq("у здания — код района в золотой таблетке, у офиса и не-районов — нет",
       [x["code"] for t in ("Аренда офисов", "На аренду января") if t in о for x in о[t]["items"]],
       [x.get("code") or "" for r in lb if r["k"] in ("rent", "save") for x in r["items"]])
    з = {c["t"]: c for c in П["salShut"]["cards"]}
    eq("«Зарплаты» свернули — свёрнуты, остальные открыты",
       ((з.get("Зарплаты") or {}).get("shut"), sorted(t for t, c in з.items() if c["open"] and not c["shut"])),
       (True, sorted(раскр - {"Зарплаты"})))
    eq("назад — «Бюджет»: страниц нет, шапка пустая", (П["back"]["kind"], П["back"]["main"], П["back"]["act"]), (None, True, ""))
    n = П["nov"]
    nlb = [r for r in (Ф["книги"]["2026-11"]["budget"].get("left_by") or []) if r["v"]]
    eq("ноябрь: страница «Осталось» · «Ноябрь 2026» — разделы без «На аренду»",
       (n["title"], n["sub"], [(c["t"], c["v"], c["red"]) for c in n["cards"]]),
       ("Осталось", "Ноябрь 2026", [(r["t"], fmt(r["v"]), r["v"] < 0) for r in nlb]))
    no = {c["t"]: c for c in П["novOpen"]["cards"]}
    eq("ноябрь: внутри — люди, здание без дня (прежнее правило), перерасход «Бензина»",
       {t: на_экране(c) for t, c in no.items()}, {r["t"]: строки_ждём(r) for r in nlb})
    eq("эмодзи нет", any(П[k]["emoji"] for k in ("main", "page", "open", "nov", "novOpen")), False)


# ── В. Чуткость ──────────────────────────────────────────────────────────────
def _подмена(mod, имя, a, b):
    было = getattr(mod, имя)
    src = inspect.getsource(было)
    assert src.count(a) == 1, (имя, a, src.count(a))
    exec(compile(src.replace(a, b), имя + "_mut", "exec"), mod.__dict__)
    return было


ПОРЧИ = (
    ("здание: оплачено сверх платежа — с минусом в «Аренде офисов»", "_budget", "v=max(0.0, plan_m - f),", "v=plan_m - f,"),
    ("здание: оплаченное частью не вычитается", "_budget", "v=max(0.0, plan_m - f),", "v=plan_m,"),
    ("копилка: оплаченное сверх платежа не вычитается", "_budget", 'v=save - max(0.0, f - plan_m), day=rr["save_for"]',
     'v=save, day=rr["save_for"]'),
    ("здание: день — следующего платежа, а не этого месяца", "_budget", 'day=rr["pay_day"], paid=calc._i(f)',
     'day=rr["save_for"], paid=calc._i(f)'),
    ("копилка без дня платежа", "_budget", 'day=rr["save_for"]))', 'day=""))'),
    ("статья: потраченное не передаётся", "_budget", 'paid=calc._i(f), car=group == "car"', 'paid=0, car=group == "car"'),
    ("рент машины — не первым", "_budget", 'its.get("auto", []).sort(key=lambda x: not x["car"])', "pass"),
    ("офис — не первым", "_budget", 'its.get(k, []).sort(key=lambda x: not x["office"])', "its.get(k, [])"),
    ("в разделах ничего нет", "_budget", 'left_by = [dict(r, items=_left_fit(its.get(r["k"]) or [], r["v"])) for r in left_rows]',
     "left_by = [dict(r, items=[]) for r in left_rows]"),
    ("рент машины — своим разделом, не в «Расходах на автомобили»", "_budget",
     '("auto", "Расходы на автомобили") if group in ("auto", "car") else', '("auto", "Расходы на автомобили") if group == "auto" else'),
    ("выплачено человеку — последняя выплата, а не все", "_budget",
     'paid_by[who] = paid_by.get(who, 0.0) + calc._n(e.get("amount"))', 'paid_by[who] = calc._n(e.get("amount"))'),
    ("раскладка — только с декабря", "_budget", "left_by=left_by,", "left_by=left_by if new else None,"),
    ("человеку — весь оклад, выплаченное не вычитается", "_left_people", 'v=calc._n(p.get("plan")) - got', 'v=calc._n(p.get("plan"))'),
    ("выплачено тем, кого нет в фонде, — не видно", "_left_people",
     'return out + [dict(t=w or "Без имени", v=-got, paid=calc._i(got)) for w, got in rest.items() if got]', "return out"),
    ("люди — не группами", "_left_people",
     'key=lambda p: roles.index(p.get("role")) if p.get("role") in roles else len(roles))', "key=lambda p: 0)"),
    ("строки не подогнаны к числу раздела", "_left_fit", "fit = _fit(vals, target)", "fit = [math.floor(v) for v in vals]"),
    ("строки с нулём — тоже", "_left_fit", "return [dict(x, v=v) for x, v in zip(items, fit) if v]",
     "return [dict(x, v=v) for x, v in zip(items, fit)]"),
)

ПОРЧИ_СТРАНИЦЫ = (
    ("плитка «Осталось» — не кнопка", "{mode: 'neg', go: bu.left_by ? \"fbPageOpen('left','')\" : ''}", "{mode: 'neg'}"),
    ("страницы нет", "if(pg.kind === 'left') return bu.left_by ?", "if(pg.kind === 'left') return false ?"),
    ("разделы с нулём — тоже", "secs = (bu.left_by || []).filter(s => s.v);", "secs = (bu.left_by || []);"),
    ("плитка «Осталось» на странице — «План»", "${fbTile('Осталось', 'bu.left', bu.left, {mode: 'neg'})}\n    </div></div>\n    <div class=\"sc\">${fbCapT('На что')}",
     "${fbTile('Осталось', 'bu.left', bu.total, {mode: 'neg'})}\n    </div></div>\n    <div class=\"sc\">${fbCapT('На что')}"),
    ("все разделы раскрыты сразу", "!!(FB.leftOpen || {})[s.k]", "true"),
    ("раздел с одной своей статьёй раскрывается", "(its.length === 1 && its[0].t === s.t)", "false"),
    ("«На аренду» без месяца", "`На аренду ${fbNormMon(((b.budget || {}).rent || {}).save_month, true)}`", "'На аренду'"),
    ("раздел меньше нуля — не красным", "<b class=\"fb-e-v${s.v < 0 ? ' dn' : ''}\">", "<b class=\"fb-e-v\">"),
    ("перерасход в строке — не красным", "<b class=\"fb-e-v${\n    x.v < 0 ? ' dn' : ''}\">", "<b class=\"fb-e-v${\n    ''}\">"),
    ("здание без кода района", "fbBldName({office: x.office, code: x.code, short: x.t})", "escS(x.t)"),
    ("у людей — «потрачено», а не «выплачено»", "k === 'salary' ? 'выплачено'", "k === 'salary' ? 'потрачено'"),
    ("у здания нет дня", "bld && x.day ? fbDayT(x.day) : ''", "''"),
    ("что уже выплачено / оплачено / потрачено — не видно", "k === 'save' ? '' : done", "''"),
    ("раскрытие не срабатывает", "{[k]: !(FB.leftOpen || {})[k]}", "{}"),
    ("раскрыл — не перерисовалось", "FB.leftOpen = Object.assign({}, FB.leftOpen, {[k]: !(FB.leftOpen || {})[k]});\n  fbBudRepaint();",
     "FB.leftOpen = Object.assign({}, FB.leftOpen, {[k]: !(FB.leftOpen || {})[k]});"),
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
    раздел("── В. Порчи сервера: каждую ловят пункты ──")

    async def прогон():
        ф = await сценарий()
        сервер(ф)
        страница(ф)
    for имя, функция, a, b in ПОРЧИ:
        было = _подмена(fr, функция, a, b)
        try:
            поймано, упал = await _тихо(прогон)
        finally:
            setattr(fr, функция, было)
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)
    поймано, упал = await _тихо(прогон)
    eq("после возврата правил сценарий снова чистый", (поймано, упал), (0, ""))
    раздел("── В2. Порчи страницы: каждую ловят пункты ──")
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
    Ф = await сценарий()
    сервер(Ф)
    страница(Ф)
    if FAIL or os.environ.get("LEFT_PAGE_FAST"):
        print("── В. порчи не гонялись" + (": сценарий не прошёл ──" if FAIL else " (LEFT_PAGE_FAST) ──"))
    else:
        await поломки(Ф)
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
