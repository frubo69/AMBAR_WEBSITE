"""Из чего сложилась зарплата: строки расклада, снимок при выплате, пересмотр со страницы «Зарплата».

Владелец, 1 янв 2027: «в зарплатной ведомости есть информация о том, какие у человека были начисления и
списания… а когда он заходит в РП минус — там не видно, из чего собственно сложилась та сумма, которую он
выплачивает человеку». Пакет AMBAR-SALARY-DETAILS: расчёт человека за месяц и пересмотр из него.

  А. Строки (pay_sheet): в сумме ровно число в шапке — у всех видов людей пакета (оклад в дирхамах и в
     долларах, неполный месяц, ставка в день, премии, штраф по частям, аванс, долг, списание, «без выплаты»,
     минус, ноль, «оклад не задан»); подписи; что можно пересмотреть.
  Б. Сервер, настоящими ручками на базе в памяти. Снимок ложится в выплату той же записью; закрытая выплата
     не меняется от курса, оклада, суммы штрафа и амнистии — разница отдельной строкой «После выплаты»;
     часть и доплата; отмена выплаты открывает расчёт; переплата; выплата без оклада; старые выплаты без
     снимка — только то, что сходится. Пересмотр: версия записи (второй старший, повтор, оба разом), закрытый
     расчёт, доля списания; чужим — отказ. Снимок не собрался — деньги всё равно записаны.
  В. Случайные месяцы: строки сходятся всегда, закрытое не двигается.
  Г. Порчи правил: каждую ловят пункты.

    python3 tools/test_pay_sheet.py            (PAY_SHEET_FAST=1 — без порч)
"""
import asyncio, inspect, json, os, random, sys
from datetime import datetime, timedelta, timezone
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
import bizday, db, finance_pay as fp, finance_routes as fr            # noqa: E402
import pay_sheet as ps, owner_auth, owner_routes, backdate, rates     # noqa: E402
import fin_start, tron, crypto_book as cb, config_staff as staff      # noqa: E402
import wallet_routes as wr, stock_routes as SR, stock_value as SV     # noqa: E402
import pay_notify                                                     # noqa: E402

М, ПМ, СЕГОДНЯ, СТАРТ = "2026-12", "2026-11", "2026-12-31", "2026-11-01"
H, СТАРШИЙ = {"Authorization": "tma 1"}, "Тест-старший"
КУРС = {"v": 3.677}

FAIL, ВСЕГО, ТИХО = [], [0], [False]
def eq(имя, дали, ждём):
    ок = дали == ждём
    ВСЕГО[0] += not ТИХО[0]
    if not ТИХО[0]:
        print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)
def раздел(t):
    if not ТИХО[0]:
        print(t)


# ── Ничего наружу ────────────────────────────────────────────────────────────
owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
if hasattr(owner_auth, "install_alerter"):
    owner_auth.install_alerter(None)
ПИСЬМА = []
async def _молча(*a, **k): return None
async def _письмо(кому, текст, *a, **k): ПИСЬМА.append((str(кому or ""), str(текст or "").split("\n")[0]))
backdate.notify = _молча
pay_notify.tell_safe = _письмо
fr._pn.tell_safe = _письмо
owner_routes.notify_owners = _молча
owner_routes.tg_edit_caption = _молча
async def _курс(*a, **k): return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.6805, "cash_buy_aed": КУРС["v"]}]}
rates.get_rates = _курс
wr._rate = lambda: 3.5
wr.TRON_RECEIVE_ADDRESS = "TTestWallet00000000000000000000001"
async def _пусто(*a, **k): return []
wr.old_addresses = _пусто
async def _bal(a): return {"usdt": 0, "trx": 0, "unknown": False}
tron.get_balance, tron.get_transfers = _bal, _пусто
async def _собрано(day, *a, **k): return [], []
fr._cash_wait = _собрано
for _m in (fr, SR):
    _m._biz_day = lambda *a, **k: СЕГОДНЯ
bizday.biz_day = lambda *a, **k: СЕГОДНЯ
async def _цены(): return {}
SV.cost_map = _цены
staff.SENIOR_OPERATORS = []
staff.operators = lambda: []
staff.operator_names = lambda: []
staff.all_drivers = lambda: []
staff.all_driver_names = lambda: []
staff.roster_rows = lambda: []
staff.AWAY.clear()
staff.sync_away = _молча


# ── А. Строки ────────────────────────────────────────────────────────────────
U = timezone.utc
def в(day, h=14, m=0): return datetime.fromisoformat(f"{day}T{h:02d}:{m:02d}:00+00:00")
def вещь(i, kind, amount, day, **k):
    return {"_id": i, "name": "Х", "kind": kind, "amount": amount, "per_month": k.pop("per", 0), "from": k.pop("frm", М), "day": day,
            "note": "", "reason": "", "entry": "", "by": СТАРШИЙ, "at": k.pop("at", в(day)), **k}
def плата(i, amount, day, h=15): return {"id": i, "amount": amount, "day": day, "at": str(в(day, h).replace(tzinfo=None)), "pay": "cash"}


def месяц(rate=4500, cur="AED", unit="month", work=(), items=(), pays=(), bonus=None, days=None, usd=3.67, snaps=None, строго=False):
    """Человек месяца и его расклад — тем же путём, что в книге, но без базы."""
    eff = {"rate": rate, "cur": cur, "unit": unit, "bonus": bonus, "days": days}
    shut = ps.closing(list(pays), snaps or {}, М)
    r = fp.person_month({"name": "Х", "role": "driver", "work": [dict(w) for w in work]}, М, eff, 0, [dict(i) for i in items],
                        [dict(p) for p in pays], shut["usd"] if shut else usd)
    try:
        return r, ps.build(r, ps.index(list(items), "Х"), snaps or {}, М)
    except ps.Mismatch:
        if строго:
            raise
        return r, ps.bare(r)                         # как на сервере: строки не сошлись — число без строк


def строки(s, *где):
    return [(r.get("t", "выплата"), r["v"]) for k in где or ("earned", "withheld", "paid", "after") for r in s[k]]


def сходится(s):
    нач = sum(r["v"] or 0 for r in s["earned"] + s["withheld"])
    пл, после = sum(r["v"] for r in s["paid"]), sum(r["v"] for r in s["after"])
    if s["state"] == "paid":
        return пл == s["head"] and (not s["full"] or нач == s["head"])
    return нач - пл + после == (s["head"] or 0)


ШТ_ЧАСТЯМИ = вещь("f1", "fine", 1500, "2026-11-18", per=500, frm=ПМ, reason="Превышение скорости · 51 – 70 км/ч")
ЛЮДИ = (
    # (что, как посчитать, состояние, число, строки)
    ("оклад в дирхамах", dict(rate=10050), "due", 10050, [("Оклад", 10050)]),
    ("оклад в долларах", dict(rate=2500, cur="USD"), "due", 9175, [("Оклад", 9175)]),
    ("неполный месяц в долларах", dict(rate=3000, cur="USD", work=[{"from": "2026-12-15", "to": ""}]), "due", 6038, [("Оклад", 6038)]),
    ("премия за месяц и разовая", dict(rate=9000, bonus=500, items=[вещь("b", "bonus", 300, "2026-12-31", reason="Смена в праздник")]),
     "due", 9800, [("Оклад", 9000), ("Премия за месяц", 500), ("Премия", 300)]),
    ("штраф и удержание", dict(rate=5500, items=[вещь("h", "hold", 150, "2026-12-17", note="Ошибка в сверке"), вещь("f", "fine", 200, "2026-12-09", reason="Дисциплина")]),
     "due", 5150, [("Оклад", 5500), ("Штраф", -200), ("Удержание", -150)]),
    ("штраф по частям, аванс и премия за стаж", dict(items=[ШТ_ЧАСТЯМИ, вещь("a", "advance", 1000, "2026-12-05", mode="part", note="на телефон"),
                                                           вещь("t", "bonus", 1000, "2026-12-12", note="Премия за стаж · 6 месяцев", tenure=1)]),
     "due", 4000, [("Оклад", 4500), ("Премия за стаж", 1000), ("Штраф", -500), ("Аванс", -1000)]),
    ("ставка в день", dict(rate=200, unit="day", days=24), "due", 4800, [("Оклад", 4800)]),
    ("зарплата выдана наперёд — ноль", dict(items=[вещь("a", "advance", 4500, "2026-11-28", mode="ahead")]), "due", 0, [("Оклад", 4500), ("Аванс", -4500)]),
    ("минус", dict(work=[{"from": "2026-12-26", "to": ""}], items=[вещь("f", "fine", 1000, "2026-12-29"), вещь("h", "hold", 300, "2026-12-30")]),
     "due", -429, [("Оклад", 871), ("Штраф", -1000), ("Удержание", -300)]),
    ("долг частями и удержание по списанию", dict(items=[вещь("l", "loan", 2000, "2026-11-10", per=500, frm=ПМ, note="на билет"),
                                                          вещь("wo:W1:0", "hold", 120, "2026-12-19", reason="Бой · Тест-водка × 1", src="writeoff", wid="W1")]),
     "due", 3880, [("Оклад", 4500), ("Долг", -500), ("Удержание", -120)]),
    ("оклад не задан", dict(rate=None), "due", None, [("Оклад", None)]),
    ("оклад не задан, а премия есть", dict(rate=None, items=[вещь("b", "bonus", 300, "2026-12-31")]), "due", 300, [("Оклад", None), ("Премия", 300)]),
    ("выплачена часть", dict(rate=5000, pays=[плата("p1", 2000, "2026-12-28")]), "part", 3000, [("Оклад", 5000), ("выплата", 2000)]),
    ("копейки штрафа берёт на себя оклад", dict(rate=1300, cur="USD", bonus=333, work=[{"from": "2026-12-22", "to": ""}],
                                                items=[вещь("f", "fine", 99.5, "2026-12-28")]), "due", 1547, [("Оклад", 1540), ("Премия за месяц", 107), ("Штраф", -100)]),
    ("уехал «без выплаты»", dict(work=[{"from": "2026-04-05", "to": "2026-12-12", "nopay": True}], pays=[плата("p1", 500, "2026-12-10")]),
     "paid", 500, [("Оклад", 1597), ("Без выплаты", -1097), ("выплата", 500)]),
)


def математика():
    раздел("── А. Строки ──────────────────────────────────────────────────")
    for что, как, сост, число, ждём in ЛЮДИ:
        _, s = месяц(**как)
        eq(f"{что}: состояние, число, строки; сумма строк равна числу", (s["state"], s["head"], строки(s), сходится(s)), (сост, число, ждём, True))
    _, s = месяц(rate=3000, cur="USD", work=[{"from": "2026-12-15", "to": ""}])
    eq("подпись и формула неполного месяца в долларах", (s["earned"][0]["sub"], s["earned"][0]["conv"], s["share"]),
       ("3 000 $ × 3,67 · 17 из 31 дн · с 15 декабря", {"usd": 3000, "fx": 3.67, "days": "17 из 31 дн", "when": "с 15 декабря"}, "17 из 31 дн"))
    _, s = месяц(work=[{"from": "2026-03-20", "to": "2026-12-20"}])
    eq("уехал среди месяца: «19 из 31 дн · до 19 декабря»", s["earned"][0]["sub"], "4 500 · 19 из 31 дн · до 19 декабря")
    _, s = месяц(work=[{"from": "2026-12-05", "to": "2026-12-11"}])
    eq("приезд внутри месяца: «5 – 10 декабря»", s["earned"][0]["sub"], "4 500 · 6 из 31 дн · 5 – 10 декабря")
    _, s = месяц(work=[{"from": "2026-12-01", "to": "2026-12-06"}, {"from": "2026-12-20", "to": ""}])
    eq("два приезда — без дат", s["earned"][0]["sub"], "4 500 · 17 из 31 дн")
    _, s = месяц(rate=200, unit="day", days=24)
    eq("ставка в день: «24 дн × 200»", (s["earned"][0]["sub"], s["earned"][0]["conv"]), ("24 дн × 200", {"daily": 200, "count": 24}))
    _, s = месяц()
    eq("полный оклад в дирхамах — без подписи и формулы", (s["earned"][0]["sub"], "conv" in s["earned"][0]), ("", False))
    _, s = месяц(items=[ШТ_ЧАСТЯМИ, вещь("a", "advance", 4000, "2025-10-30", mode="ahead", note="на билет"),
                        вещь("b", "bonus", 1000, "2026-12-12", note="Премия за стаж · 6 месяцев", tenure=1)])
    eq("подписи удержаний: причина · комментарий · день · «500 из 1 500»; год — у давней записи; стаж — без повтора названия",
       [r["sub"] for r in s["withheld"]] + [s["earned"][1]["sub"]],
       ["зарплата наперёд · на билет · 30 октября 2025", "Превышение скорости · 51 – 70 км/ч · 18 ноября · 500 из 1 500", "6 месяцев · 12 декабря"])
    w = s["withheld"][1]
    eq("у штрафа по частям: вся сумма, шаг и снятое раньше", (w["full"], w["per"], w["taken"]), (1500, 500, 500))
    _, s = месяц(items=[вещь("f", "fine", 200, "2026-12-09"), вещь("h", "hold", 150, "2026-12-17"), вещь("a", "advance", 100, "2026-12-18"),
                        вещь("wo:W1:0", "hold", 120, "2026-12-19", src="writeoff", wid="W1"), вещь("l", "loan", 50, "2026-12-20"), вещь("b", "bonus", 30, "2026-12-21"),
                        вещь("f0", "fine", 999, "2026-12-08", cancelled_at=в("2026-12-10"))])
    eq("пересматривают штраф, удержание и удержание по списанию — и только их; отменённого штрафа в строках нет",
       [(r["k"], r.get("rec", {}).get("id")) for r in s["earned"] + s["withheld"]],
       [("salary", None), ("bonus", None), ("fine", "f"), ("hold", "h"), ("advance", None), ("writeoff", "wo:W1:0"), ("loan", None)])
    eq("версия записи — в каждой такой строке", all(r["rec"]["rev"] for r in s["withheld"] if r.get("rec")), True)
    for имя, строка, итог, ждём in (("дирхам округления берёт оклад", 100, 101, [101]), ("разница больше округления — расклада нет, а не подгонка", 100, 500, "Mismatch")):
        try:
            дали = [r["v"] for r in ps._round([dict(k="salary", x=строка)], итог)]
        except ps.Mismatch:
            дали = "Mismatch"
        eq(имя, дали, ждём)


# ── Случайные месяцы ─────────────────────────────────────────────────────────
def случайно(n=400):
    раздел("── В. Случайные месяцы ────────────────────────────────────────")
    rnd, плохо, мигом, закрытий, шагов = random.Random(20270102), [], [], 0, 0
    for k in range(n):
        дело = dict(rate=rnd.choice([None, 4500, 5000, 1300, 3333.33, 200]), cur=rnd.choice(["AED", "AED", "USD"]), unit=rnd.choice(["month", "month", "month", "day"]),
                    bonus=rnd.choice([None, None, 333, 500.5]), days=rnd.choice([None, 11, 24]), usd=rnd.choice([3.67, 3.68, 3.7]),
                    work=rnd.choice([[], [], [{"from": "2026-12-09", "to": ""}], [{"from": "2026-10-01", "to": "2026-12-21"}],
                                     [{"from": "2026-12-02", "to": "2026-12-07"}, {"from": "2026-12-18", "to": ""}],
                                     [{"from": "2026-10-01", "to": "2026-12-12", "nopay": True}]]))
        items, pays, snaps, т, закрыт = [], [], {}, в("2026-12-01", 0), None
        for ш in range(rnd.randint(2, 11)):
            т += timedelta(minutes=rnd.randint(1, 3000)); шагов += 1
            день = т.strftime("%Y-%m-%d")
            что = rnd.choice(["item", "item", "item", "pay", "pay", "all", "all", "cancel", "edit", "undo", "rate", "usd", "drop"])
            r, s = месяц(items=items, pays=pays, snaps=snaps, **дело)
            if что == "item":
                вид = rnd.choice(["fine", "hold", "advance", "loan", "bonus", "fine"])
                items.append(вещь(f"i{k}_{ш}", вид, rnd.choice([100, 250.5, 1000, 99.99, 1500]), день, per=rnd.choice([0, 0, 125, 333]), frm=rnd.choice([М, М, ПМ]), at=т))
            elif что in ("pay", "all"):
                сумма = r["left"] if что == "all" else rnd.choice([500, 1000, 2000.5])
                if сумма > 0:
                    e = {"_id": f"p{k}_{ш}", "amount": сумма, "day": день, "at": т, "who": "Х"}
                    try:
                        снимок = ps.snap(r, ps.index(items, "Х"), М, e)
                    except Exception as err:      # noqa: BLE001
                        плохо.append((k, ш, f"снимок: {type(err).__name__} {err}")); break
                    if rnd.random() < 0.8:        # пятая часть выплат — «старые», без снимка
                        snaps[e["_id"]] = json.loads(json.dumps(снимок))
                    pays.append(плата(e["_id"], сумма, день) | {"at": str(т.replace(tzinfo=None))})
            elif что == "cancel" and items:
                x = rnd.choice(items); x["cancelled_at"] = None if x.get("cancelled_at") else т
            elif что == "edit" and items:
                x = rnd.choice(items); x["amount"] = rnd.choice([50, 700, 1200.25]); x["revised_at"] = т
            elif что == "undo" and pays:
                e = pays.pop(rnd.randrange(len(pays))); snaps.pop(e["id"], None)
            elif что == "rate":
                дело["rate"] = rnd.choice([4500, 4800, 1200, None])
            elif что == "usd":
                дело["usd"] = rnd.choice([3.66, 3.67, 3.71])
            elif что == "drop" and items:
                items.pop(rnd.randrange(len(items)))
            try:
                r, s = месяц(items=items, pays=pays, snaps=snaps, строго=True, **дело)
            except Exception as err:              # noqa: BLE001
                плохо.append((k, ш, что, f"{type(err).__name__} {err}")); break
            if not сходится(s) or (s["state"] != "paid" and s["head"] is not None and s["head"] != ps.whole(r["left"])) or \
                    (s["state"] == "paid" and (ps.whole(r["left"]) > 0 or s["head"] != ps.whole(r["paid"]))):
                плохо.append((k, ш, что, s["state"], s["head"], r["left"]))
                break
            shut = ps.closing(pays, snaps, М)
            if shut and закрыт and shut["parts"] == закрыт["parts"] and s["full"] and len(shut["parts"]) == len(pays):
                закрытий += 1
                if [(x["k"], x["id"], x["v"], x["sub"]) for x in s["earned"] + s["withheld"]] != \
                        [(x["k"], x["id"], x["v"], x["sub"]) for x in закрыт["lines"] if s["state"] == "paid" or x["k"] != "over"]:
                    мигом.append((k, ш, что))
            закрыт = shut
    eq(f"{n} случайных месяцев, {шагов} шагов: расклад собрался и сошёлся на каждом шаге", плохо[:5], [])
    eq(f"закрытый расчёт не двинулся ни разу ({закрытий} проверок)", (мигом[:5], закрытий > n // 3), ([], True))


# ── Б. Сервер ────────────────────────────────────────────────────────────────
ВОД = [f"Тест-водитель {i}" for i in range(1, 15)]
_N = [0]


async def база():
    _N[0] += 1
    КУРС["v"] = 3.677
    db._db = AsyncMongoMockClient()[f"pay_sheet_{_N[0]}"]
    del ПИСЬМА[:]
    await db.setting_set(cb.KEY, {"start_ts": int(datetime(2026, 10, 1, tzinfo=U).timestamp() * 1000), "open_aed": 0, "rate": 3.5})
    await fin_start.set_day(СТАРТ, "тест")
    await db.fin_month_set(ПМ, {"rp_open": 900000, "budget_carried": True})
    for n in ВОД:
        await db.fin_person_set(n, {"role": "driver", "manual": True, "work": [{"from": "2026-10-01", "to": ""}]})
        await db.fin_pay_month_set(ПМ, n, {"rate": 4500, "cur": "AED", "unit": "month", "by": СТАРШИЙ})


class Сервер:
    def __init__(self, cl): self.cl = cl

    async def зови(self, метод, путь, body=None, params=None, headers=H):
        r = await self.cl.request(метод, путь, json=body, params=params, headers=headers)
        try:
            j = await r.json()
        except Exception:                             # noqa: BLE001
            j = {}
        return r.status, j

    async def книга(self, month=М): return (await self.зови("GET", "/api/owner/finance/book", params={"month": month}))[1]
    async def человек(self, name, book=None):
        b = book or await self.книга()
        return next((p for p in (b.get("pay") or {}).get("people") or [] if p["name"] == name), {"sheet": {"state": None, "head": None, "earned": [], "withheld": [], "paid": [], "after": [], "full": None}})
    async def расклад(self, name, book=None): return (await self.человек(name, book))["sheet"]
    async def вещь(self, name, kind, amount, day, **k):
        st, r = await self.зови("POST", "/api/owner/finance/book/pay/item", {"name": name, "kind": kind, "amount": amount, "day": day, "month": М, "as": СТАРШИЙ, **k})
        assert st == 200, (st, r)
        return r["id"]
    async def платить(self, name, amount, day="2026-12-29", **k):
        return await self.зови("POST", "/api/owner/finance/book/pay/out", {"name": name, "amount": amount, "day": day, "month": М, "pay": "cash", "as": СТАРШИЙ, **k})
    async def отменить(self, eid): return await self.зови("DELETE", "/api/owner/finance/book/entry", {"id": eid, "as": СТАРШИЙ})
    async def править(self, iid, **k): return await self.зови("POST", "/api/owner/finance/book/pay/item/edit", {"id": iid, "month": М, "as": СТАРШИЙ, "per_month": 0, **k})
    async def снять(self, iid, **k): return await self.зови("DELETE", "/api/owner/finance/book/pay/item", {"id": iid, "month": М, "as": СТАРШИЙ, **k})
    async def вернуть(self, iid, **k): return await self.зови("POST", "/api/owner/finance/book/pay/item/restore", {"id": iid, "month": М, "as": СТАРШИЙ, **k})
    async def оклад(self, name, value, cur="AED"):
        st, r = await self.зови("POST", "/api/owner/finance/book/pay/month", {"name": name, "month": М, "field": "rate", "value": value, "cur": cur, "as": СТАРШИЙ})
        assert st == 200, (st, r)


def rec(s, k="fine", где=("withheld", "after")):
    return next((r["rec"] for g in где for r in s[g] if r["k"] == k and r.get("rec")), None) or {}


async def сервер(S):
    раздел("── Б. Сервер ──────────────────────────────────────────────────")
    А, Б, В, Г, Д, Е, Ж, З, И, К, Л, О, П, Р = ВОД
    вставки = []
    настоящая = db.fin_entry_add
    async def подсмотр(doc): вставки.append(json.loads(json.dumps(doc, default=str))); await настоящая(doc)
    db.fin_entry_add = подсмотр
    try:
        раздел("  · снимок ложится в выплату той же записью")
        await S.оклад(А, 1500, "USD")
        штраф = await S.вещь(А, "fine", 105, "2026-12-09", reason="Тест-причина")
        p = await S.человек(А)
        eq("до выплаты: «К выплате» 5 400 = 5 505 − 105", (p["sheet"]["state"], p["sheet"]["head"], строки(p["sheet"])), ("due", 5400, [("Оклад", 5505), ("Штраф", -105)]))
        st, r = await S.платить(А, p["left"])
        s0 = await S.расклад(А, r["book"])
        лежит = await db._db.fin_entries.find_one({"_id": r["id"]}) or {}
        sh = лежит.get("sheet") or {}
        eq("выплата и снимок — одна вставка; в снимке человек, месяц, версия, курс, строки, выплаты, «рассчитались»",
           (len(вставки), bool(вставки[0].get("sheet")), sh.get("name"), sh.get("month"), sh.get("v"), sh.get("usd"), [(x["k"], x["v"], x["sub"]) for x in sh.get("lines") or []],
            [(x["id"], x["day"], x["amount"]) for x in sh.get("parts") or []], sh.get("closed")),
           (1, True, А, М, 1, 3.67, [("salary", 5505, "1 500 $ × 3,67"), ("fine", -105, "Тест-причина · 9 декабря")], [(r["id"], "2026-12-29", 5400)], True))
        eq("после выплаты: «Выплачено» 5 400, строки те же, пересмотреть нечего",
           (s0["state"], s0["head"], s0["day"], строки(s0), rec(s0)), ("paid", 5400, "2026-12-29", [("Оклад", 5505), ("Штраф", -105), ("выплата", 5400)], {}))
        b = await S.книга()
        eq("снимок в ответах не уходит: ни в записях дней, ни в выплатах человека",
           ("\"lines\":" in json.dumps(b, ensure_ascii=False).replace(" ", "") and any("sheet" in e for d in b["days"] for k in ("expenses", "payouts") for e in d.get(k) or []),
            any("sheet" in e for e in (await S.человек(А, b))["payouts"])), (False, False))

        раздел("  · закрытое не меняется, новое — отдельно")
        КУРС["v"] = 3.999
        p = await S.человек(А)
        eq("курс обменника сменился: закрытый расчёт прежний, «осталось» ноль", (p["sheet"]["state"], строки(p["sheet"]), p["left"], p["to_pay"], p["usd"]),
           ("paid", [("Оклад", 5505), ("Штраф", -105), ("выплата", 5400)], 0, 5400, 3.67))
        КУРС["v"] = 3.677
        поздний = await S.вещь(А, "fine", 300, "2026-12-29", reason="Тест-поздний")
        s = await S.расклад(А)
        eq("штраф тем же днём, но после выплаты — в «После выплаты», его пересмотреть можно", (s["state"], s["head"], строки(s, "earned", "withheld"), строки(s, "after"), rec(s).get("id")),
           ("paid", 5400, [("Оклад", 5505), ("Штраф", -105)], [("Штраф", -300)], поздний))
        st, r = await S.снять(поздний, rev=rec(s)["rev"], calc=1)
        eq("амнистия позднего штрафа из расчёта: прошла, строки «После выплаты» нет", (st, строки(await S.расклад(А, r["book"]), "after")), (200, []))
        st, r = await S.снять(штраф)
        s = await S.расклад(А)
        eq("амнистия штрафа из закрытого расчёта (из истории): закрытое прежнее, 105 — отдельной строкой, «Осталось» 105",
           (st, s["state"], s["head"], строки(s), rec(s)), (200, "part", 105, [("Оклад", 5505), ("Штраф", -105), ("выплата", 5400), ("Амнистия", 105)], {}))
        st, r = await S.вернуть(штраф)
        await S.оклад(А, 1600, "USD")
        s = await S.расклад(А)
        eq("оклад подняли после выплаты: прибавка — отдельной строкой с «было», по курсу закрытой выплаты",
           (s["state"], s["head"], строки(s, "earned", "withheld"), [(x["t"], x["v"], x["sub"]) for x in s["after"]]),
           ("part", 367, [("Оклад", 5505), ("Штраф", -105)], [("Оклад", 367, "1 600 $ × 3,67 · было 5 505")]))
        st, r = await S.платить(А, 367, "2026-12-30")
        s, второй = await S.расклад(А, r["book"]), r["id"]
        eq("доплатили — всё одним расчётом: 5 767 = 5 872 − 105, две выплаты", (s["state"], s["head"], строки(s), s["after"]),
           ("paid", 5767, [("Оклад", 5872), ("Штраф", -105), ("выплата", 5400), ("выплата", 367)], []))
        await S.оклад(А, 1700, "USD")
        s = await S.расклад(А)
        eq("оклад подняли ещё раз: закрытое — по последнему расчёту, а не по первому", (s["state"], s["head"], строки(s, "earned", "withheld"), [(x["v"], x["sub"]) for x in s["after"]]),
           ("part", 367, [("Оклад", 5872), ("Штраф", -105)], [(367, "1 700 $ × 3,67 · было 5 872")]))
        await S.оклад(А, 1600, "USD")
        await S.отменить(второй)
        s = await S.расклад(А)
        eq("доплату отменили — снова первый закрытый расчёт и прибавка отдельно", (s["state"], s["head"], строки(s, "earned", "withheld", "after")),
           ("part", 367, [("Оклад", 5505), ("Штраф", -105), ("Оклад", 367)]))

        раздел("  · часть, доплата, отмена")
        шт = await S.вещь(Б, "fine", 500, "2026-12-10")
        st, r = await S.платить(Б, 1000, "2026-12-27")
        s, п1 = await S.расклад(Б, r["book"]), r["id"]
        eq("выплатили часть: «Осталось» 3 000, штраф ещё можно пересмотреть", (s["state"], s["head"], строки(s), rec(s).get("id")),
           ("part", 3000, [("Оклад", 4500), ("Штраф", -500), ("выплата", 1000)], шт))
        st, r = await S.править(шт, amount=700, rev=rec(s)["rev"], calc=1)
        s = await S.расклад(Б, r["book"])
        eq("штраф пересмотрели до расчёта — «Осталось» 2 800, отдельной строки нет", (st, s["head"], строки(s, "withheld", "after")), (200, 2800, [("Штраф", -700)]))
        st, r = await S.платить(Б, 2800, "2026-12-29")
        s, п2 = await S.расклад(Б, r["book"]), r["id"]
        eq("доплатили: «Выплачено» 3 800 двумя выплатами", (s["state"], s["head"], строки(s, "paid"), s["day"]), ("paid", 3800, [("выплата", 1000), ("выплата", 2800)], "2026-12-29"))
        await S.отменить(п2)
        s = await S.расклад(Б)
        eq("последнюю отменили: осталась первая, строки снова открыты", (s["state"], s["head"], строки(s, "paid"), rec(s).get("id")), ("part", 2800, [("выплата", 1000)], шт))
        st, r = await S.платить(Б, 2800, "2026-12-29")
        await S.отменить(п1)
        s = await S.расклад(Б)
        eq("отменили первую из двух: закрытого расчёта больше нет, «Осталось» 1 000, штраф открыт", (s["state"], s["head"], строки(s), rec(s).get("id")),
           ("part", 1000, [("Оклад", 4500), ("Штраф", -700), ("выплата", 2800)], шт))
        целый = (await db._db.fin_entries.find_one({"_id": r["id"]}))["sheet"]
        await db._db.fin_entries.update_one({"_id": r["id"]}, {"$set": {"sheet.parts": [{"id": r["id"], "day": "2026-12-29", "amount": 2800}], "sheet.lines.0.v": 1}})
        s = await S.расклад(Б)
        eq("снимок испорчен (строки не сходятся) — число и выплаты без строк, книга не падает", (s["state"], s["head"], s["full"], строки(s)), ("part", 1000, False, [("выплата", 2800)]))
        await db._db.fin_entries.update_one({"_id": r["id"]}, {"$set": {"sheet": целый}})

        раздел("  · переплата, нет оклада, «без выплаты»")
        st, r = await S.платить(В, 5000)
        s = await S.расклад(В, r["book"])
        eq("выплатили больше, чем причиталось: «Переплата» строкой, сумма — выплаченная", (s["state"], s["head"], строки(s)), ("paid", 5000, [("Оклад", 4500), ("Переплата", 500), ("выплата", 5000)]))
        await S.вещь(В, "bonus", 1200, "2026-12-30")
        s = await S.расклад(В)
        eq("потом премия 1 200: «Осталось» 700 — переплата зачтена", (s["state"], s["head"], строки(s), сходится(s)),
           ("part", 700, [("Оклад", 4500), ("выплата", 5000), ("Премия", 1200)], True))
        await db._db.fin_pay_months.delete_many({"name": Г})
        st, r = await S.платить(Г, 2000)
        s = await S.расклад(Г, r["book"])
        eq("оклад не задан, а 2 000 выплатили: сумма есть, состава нет", (s["state"], s["head"], s["full"], строки(s)), ("paid", 2000, False, [("выплата", 2000)]))
        await S.оклад(Г, 4500)
        s = await S.расклад(Г)
        eq("вписали оклад — обычный расчёт: «Осталось» 2 500", (s["state"], s["head"], строки(s), s["after"]), ("part", 2500, [("Оклад", 4500), ("выплата", 2000)], []))
        st, r = await S.платить(Д, 500, "2026-12-10")
        await db.fin_person_set(Д, {"work": [{"from": "2026-10-01", "to": "2026-12-12", "nopay": True}]})
        s = await S.расклад(Д)
        eq("уехал «без выплаты» после части: остаток не причитается, «Выплачено» 500", (s["state"], s["head"], строки(s)),
           ("paid", 500, [("Оклад", 1597), ("Без выплаты", -1097), ("выплата", 500)]))

        раздел("  · выплаты, записанные до снимков")
        async def старая(name, amount, day="2026-12-28", час=12):
            eid = f"old{len(вставки)}_{name[-2:].strip()}"
            await настоящая({"_id": eid, "day": day, "book": "rp", "amount": amount, "comment": "Зарплата", "who": name, "line": "", "kind": "salary", "pay_month": М,
                             "pay": "cash", "by": СТАРШИЙ, "at": в(day, час)})
            return eid
        async def записал(iid, at): await db._db.fin_pay_items.update_one({"_id": iid}, {"$set": {"at": at}})
        await записал(await S.вещь(Е, "fine", 200, "2026-12-05"), в("2026-12-05"))
        await старая(Е, 4300)
        s = await S.расклад(Е)
        eq("сходится ровно — строки показываем, пересматривать нечего", (s["state"], s["head"], s["full"], строки(s), rec(s)),
           ("paid", 4300, True, [("Оклад", 4500), ("Штраф", -200), ("выплата", 4300)], {}))
        позже = await S.вещь(Е, "fine", 150, "2026-12-28")
        await записал(позже, в("2026-12-28", 18))
        s = await S.расклад(Е)
        eq("штраф того же дня, записанный позже выплаты, — в «После выплаты»", (s["state"], s["head"], строки(s, "withheld", "after"), rec(s).get("id")), ("paid", 4300, [("Штраф", -200), ("Штраф", -150)], позже))
        await старая(Ж, 4900)
        s = await S.расклад(Ж)
        eq("не сходится (переплата без снимка) — сумма и день, без выдуманной строки", (s["state"], s["head"], s["full"], строки(s)), ("paid", 4900, False, [("выплата", 4900)]))
        await S.оклад(З, 1500, "USD")
        await старая(З, 5505)
        КУРС["v"] = 3.681
        s = await S.расклад(З)
        eq("старая выплата в долларах, курс с тех пор другой: прежний курс не выдумываем — по книге осталось 15", (s["state"], s["head"], строки(s), сходится(s)),
           ("part", 15, [("Оклад", 5520), ("выплата", 5505)], True))
        КУРС["v"] = 3.677
        первая = await старая(И, 1500)
        st, r = await S.платить(И, 3000, "2026-12-29")
        s = await S.расклад(И, r["book"])
        eq("часть — старая, доплата — новая: закрыто одним снимком с обеими выплатами",
           (s["state"], s["head"], строки(s), [x["id"] for x in (await db._db.fin_entries.find_one({"_id": r["id"]}))["sheet"]["parts"]] == [первая, r["id"]]),
           ("paid", 4500, [("Оклад", 4500), ("выплата", 1500), ("выплата", 3000)], True))

        раздел("  · снимок не собрался — деньги записаны")
        честный = ps.snap
        def падает(*a, **k): raise RuntimeError("тест")
        ps.snap = падает
        try:
            st, r = await S.платить(К, 4500)
        finally:
            ps.snap = честный
        d = await db._db.fin_entries.find_one({"_id": (r or {}).get("id")}) or {}
        s = await S.расклад(К)
        eq("выплата прошла без снимка и читается как старая", (st, d.get("amount"), "sheet" in d, s["state"], s["head"], s["full"]), (200, 4500, False, "paid", 4500, True))

        раздел("  · пересмотр: версия записи")
        f = await S.вещь(Л, "fine", 1500, "2026-12-11", per_month=500)
        v1 = rec(await S.расклад(Л))["rev"]
        ист = next(h for h in (await S.книга())["pay"]["history"] if h["id"] == f)
        лента = next(h for h in (await S.зови("GET", "/api/owner/finance/book/pay/history", params={"name": Л, "month": М}))[1]["rows"] if h["id"] == f)
        eq("версия одна и та же в расчёте, в «Истории штрафов» и в ленте человека", (ист["rev"], лента["rev"]), (v1, v1))
        st, r = await S.править(f, amount=900, per_month=300, note="тест", rev=v1, calc=1)
        v2 = rec(await S.расклад(Л, r["book"]))["rev"]
        eq("первый старший исправил: 900 по 300", (st, v1 != v2, [(x["v"], x["full"], x["per"]) for x in (await S.расклад(Л))["withheld"]]), (200, True, [(-300, 900, 300)]))
        st, r = await S.править(f, amount=100, rev=v1, calc=1)
        eq("второй с прежней страницы — 409 stale, сумма первого цела, в ответе свежая книга", (st, r.get("error"), [x["full"] for x in (await S.расклад(Л, r.get("book")))["withheld"]]), (409, "stale", [900]))
        st, r = await S.снять(f, rev=v1)
        eq("амнистия с прежней страницы — тоже 409", (st, r.get("error"), bool((await db.fin_pay_item_get(f)).get("cancelled_at"))), (409, "stale", False))
        del ПИСЬМА[:]
        ответы = await asyncio.gather(S.снять(f, rev=v2, calc=1), S.снять(f, rev=v2, calc=1))
        eq("нажали двое разом: прошла одна, человеку одно сообщение", (sorted(x[0] for x in ответы), len([1 for k, _ in ПИСЬМА if k == Л])), ([200, 409], 1))
        v3 = next(h for h in (await S.книга())["pay"]["history"] if h["id"] == f)["rev"]
        st, r = await S.вернуть(f, rev=v2)
        eq("вернуть с прежней версией — 409", (st, r.get("error")), (409, "stale"))
        st, r = await S.вернуть(f, rev=v3)
        eq("вернуть с нынешней — вернулся", (st, строки(await S.расклад(Л, r["book"]), "withheld")), (200, [("Штраф", -300)]))
        st, r = await S.править(f, amount=800)
        eq("без версии (прежняя страница) — как раньше, правится", (st, (await db.fin_pay_item_get(f))["amount"]), (200, 800))
        # запись изменилась между чтением и записью: вторая запись не проходит, а не затирает
        настоящий = db.fin_pay_item_get
        async def отстал(iid):
            d = await настоящий(iid)
            await db._db.fin_pay_items.update_one({"_id": iid}, {"$set": {"note": "другой старший"}})
            return d
        v = fp.rev(await настоящий(f))
        db.fin_pay_item_get = отстал
        try:
            st, r = await S.править(f, amount=10, rev=v)
        finally:
            db.fin_pay_item_get = настоящий
        eq("запись сменили между чтением и записью — 409, чужая правка цела", (st, r.get("error"), (await db.fin_pay_item_get(f))["amount"], (await db.fin_pay_item_get(f))["note"]), (409, "stale", 800, "другой старший"))

        раздел("  · пересмотр: расчёт закрыли, пока страница была открыта")
        f = await S.вещь(О, "fine", 400, "2026-12-12")
        v = rec(await S.расклад(О))["rev"]
        await S.платить(О, 4100)
        st, r = await S.снять(f, rev=v, calc=1)
        eq("снять из расчёта, который уже выплачен, — 409 closed, штраф на месте", (st, r.get("error"), bool((await db.fin_pay_item_get(f)).get("cancelled_at")), (await S.расклад(О, r.get("book")))["state"]),
           (409, "closed", False, "paid"))
        st, r = await S.править(f, amount=1, rev=v, calc=1)
        eq("править — тоже 409", (st, r.get("error"), (await db.fin_pay_item_get(f))["amount"]), (409, "closed", 400))
        st, r = await S.снять(f, rev=v)
        eq("из истории (без calc) — можно, как раньше", (st, строки(await S.расклад(О, r["book"]), "after")), (200, [("Амнистия", 400)]))

        раздел("  · удержание по списанию")
        t0 = datetime(2026, 12, 19, 18, 0, tzinfo=U)
        wid = await db.writeoff_add({"day": "2026-12-19", "kind": "бой", "name": "Тест-джин", "item": "", "qty": 2, "by": Р, "own": False, "district": "", "district_code": "", "note": "", "state": "ok", "at": t0})
        зови = lambda body, headers=H: S.зови("POST", f"/api/owner/stock/writeoff/{wid}/compensate", {"as": СТАРШИЙ, **body}, headers=headers)      # noqa: E731
        st, _ = await зови({"who": f"{Р}, {П}", "amount": 300, "split": [{"who": Р, "amount": 200}, {"who": П, "amount": 100}]})
        s = await S.расклад(П)
        line = next(r for r in s["withheld"] if r["k"] == "writeoff")
        eq("удержание по списанию — строкой со ссылкой на списание и своей долей; пересмотреть можно", (st, line["v"], line["wid"], line["sub"], line["rec"]["src"], line["rec"]["amount"]),
           (200, -100, wid, "Бой · Тест-джин × 2 · 19 декабря", "writeoff", 100))
        st, r = await зови({"drop": П, "seen": 70, "calc": М})
        eq("доля на экране другая — 409 stale, доли целы", (st, r.get("error"), [(x["who"], x["amount"]) for x in db.writeoff_comp_parts(await db.writeoff_get(wid))]), (409, "stale", [(Р, 200), (П, 100)]))
        st, r = await зови({"drop": Р, "seen": 200, "calc": М})
        s = await S.расклад(П)
        eq("сняли с соседа — у этого человека та же строка, пересмотреть можно", (st, строки(s, "withheld"), rec(s, "writeoff").get("amount")), (200, [("Удержание", -100)], 100))
        await S.платить(П, 4400)
        eq("выплата закрыла расчёт: строка списания в ней", строки(await S.расклад(П)), [("Оклад", 4500), ("Удержание", -100), ("выплата", 4400)])
        st, r = await зови({"drop": П, "seen": 100, "calc": М})
        eq("из расчёта закрытой выплаты — 409 closed", (st, r.get("error"), len(db.writeoff_comp_parts(await db.writeoff_get(wid)))), (409, "closed", 1))
        st, r = await зови({"drop": П})
        s = await S.расклад(П)
        eq("из «Списаний» — можно: закрытое прежнее, 100 — в «После выплаты»", (st, (r.get("dropped") or {}).get("amount"), s["state"], s["head"], строки(s)),
           (200, 100, "part", 100, [("Оклад", 4500), ("Удержание", -100), ("выплата", 4400), ("Удержание снято", 100)]))

        раздел("  · чужим — отказ")
        eq("без входа и с чужим id — 401 и 403, подпись «as» прав не даёт",
           [(await S.зови(m, u, {"id": f, "as": "STAR", "amount": 1, "name": Л}, headers=h))[0] in (401, 403) for h in ({}, {"Authorization": "tma 777"})
            for m, u in (("DELETE", "/api/owner/finance/book/pay/item"), ("POST", "/api/owner/finance/book/pay/item/edit"), ("POST", "/api/owner/finance/book/pay/item/restore"),
                         ("POST", "/api/owner/finance/book/pay/out"), ("GET", "/api/owner/finance/book"))], [True] * 10)
        b = await S.книга()
        t = b["pay"]["totals"]
        eq("итоги списка — сумма строк людей: причитается, выплачено, осталось", (round(t["to_pay"] - sum(p["to_pay"] for p in b["pay"]["people"]), 2), round(t["paid"] - sum(p["paid"] for p in b["pay"]["people"]), 2),
                                                                                  round(t["left"] - sum(p["left"] for p in b["pay"]["people"]), 2)), (0, 0, 0))
        eq("у всех людей строки сошлись с числом", [p["name"] for p in b["pay"]["people"] if not сходится(p["sheet"])], [])
    finally:
        db.fin_entry_add = настоящая


# ── Г. Чуткость ──────────────────────────────────────────────────────────────
ПОРЧИ = (
    ("снимок в выплату не пишется", fr, "handle_pay_out", "        doc.update(await _pay_snap(month, doc))\n", ""),
    ("снимок дописывается второй записью", fr, "handle_pay_out", "        doc.update(await _pay_snap(month, doc))\n        await db.fin_entry_add(doc)\n",
     "        await db.fin_entry_add(doc)\n        await db._db.fin_entries.update_one({'_id': doc['_id']}, {'$set': await _pay_snap(month, doc)})\n"),
    ("курс закрытой выплаты — сегодняшний", fr, "_pay_rows", "        if shut and pay._n(shut.get(\"usd\")) > 0:\n            fx[name] = pay._n(shut[\"usd\"])\n", ""),
    ("не собрался снимок — выплата падает", fr, "_pay_snap", "    except Exception as e:                        # noqa: BLE001\n        log.warning(f\"[fin] снимок выплаты {doc.get('who')} за {month} не собран: {e}\")\n",
     "    except ZeroDivisionError as e:\n        log.warning(str(e))\n"),
    ("версию записи не сверяем", fr, "_pen_guard", "if body.get(\"rev\") and str(body[\"rev\"]) != pay.rev(old):", "if False:"),
    ("закрытый расчёт не проверяем", fr, "_pen_guard", "if body.get(\"calc\") and not await", "if False and not await"),
    ("правка поверх чужой", fr, "_pen_set", "        return await db.fin_pay_item_swap(old, fields, pay.REV)\n", "        pass\n"),
    ("лента человека без версии", fr, "pay_history", "rev=v[\"rev\"]", "rev=\"\""),
    ("доля списания на экране не сверяется", db, "writeoff_comp_drop", "if seen is not None and sum(x[\"amount\"] for x in mine) != seen:", "if False:"),
    ("закрытый расчёт у списания не проверяем", SR, "handle_writeoff_compensate", "if body.get(\"calc\"):", "if False:"),
    ("снимок годен и без своих выплат", ps, "closing", "                and all(abs(have.get(str(p.get(\"id\")), -1.0) - _n(p.get(\"amount\"))) < 0.005 for p in s[\"parts\"]):\n", "                and True:\n"),
    ("годится и незакрывающий снимок", ps, "closing", "and s.get(\"closed\") and", "and"),
    ("берём самый ранний снимок", ps, "closing", "reverse=True", "reverse=False"),
    ("переплата спрятана в оклад", ps, "snap", "    over = whole(paid) - whole(due) if closed and whole(due - paid) < 0 else 0\n", "    over = 0\n"),
    ("закрыли выплату без оклада", ps, "snap", "closed = row.get(\"rate\") is not None and whole(due - paid) <= 0", "closed = whole(due - paid) <= 0"),
    ("разница после закрытия пропадает", ps, "_after", "        if abs(d) >= 0.005:\n", "        if False:\n"),
    ("снятое после закрытия пропадает", ps, "_after", "        if not _n(old[\"x\"]):\n            continue\n", "        continue\n"),
    ("закрытое можно пересмотреть", ps, "build", "base = [show(r, not locked) for r in base]", "base = [show(r, True) for r in base]"),
    ("позднее пересмотреть нельзя", ps, "build", "after=[show(r, bool(r.get(\"new\"))) for r in after])", "after=[show(r, False) for r in after])"),
    ("границу старой выплаты ищем по дням", ps, "build", "late = [r for r in now if r[\"id\"] in raws and _ts(raws[r[\"id\"]]) > t]", "late = [r for r in now if r[\"id\"] in raws and r[\"day\"] > last[\"day\"]]"),
    ("старая выплата не сходится — строки всё равно", ps, "build", "base, after = old if exact else [], [dict(r, new=True) for r in late]", "base, after = old, [dict(r, new=True) for r in late]"),
    ("несходящееся подгоняем окладом", ps, "_round", "        if who is None or abs(diff) > 2 + len(named) / 2:\n            raise Mismatch(f\"{sum(r['v'] or 0 for r in out)} вместо {total}\")\n", ""),
    ("ключ строки списания — с местом в раскладке", ps, "key", "return s.rsplit(\":\", 1)[0] if s.startswith(\"wo:\") else s", "return s"),
    ("отрицательная половина — вниз", ps, "_v", "return whole(x) if x >= 0 else -whole(-x)", "return int(x)"),
    ("удержания от новых к старым", ps, "lines", "items.sort(key=lambda p: (p[0][\"day\"], p[1]))", "items.sort(key=lambda p: (p[0][\"day\"], p[1]), reverse=True)"),
    ("«без выплаты» — не строкой", ps, "lines", "    if _n(row.get(\"nopay_off\")):\n", "    if False:\n"),
    ("слагаемые — уже после «без выплаты»", fp, "person_month", "calc = dict(accrued=_i(accrued), bonus=_i(bonus_due),", "calc = dict(accrued=_i(accrued - 1), bonus=_i(bonus_due),"),
)


def _подмена(mod, имя, a, b):
    было = getattr(mod, имя)
    src = inspect.getsource(было)
    assert src.count(a) == 1, (имя, a, src.count(a))
    exec(compile(src.replace(a, b), имя + "_mut", "exec"), mod.__dict__)
    return было


async def прогон():
    математика()
    случайно(60 if ТИХО[0] else 400)
    await база()
    app = web.Application(); fr.setup(app); SR.setup(app)
    async with TestClient(TestServer(app)) as cl:
        await сервер(Сервер(cl))


async def тихо():
    до, упал = len(FAIL), ""
    ТИХО[0] = True
    try:
        try:
            await прогон()
        except Exception as e:                       # noqa: BLE001 — упавший прогон поимкой не считается
            упал = f"{type(e).__name__}: {e}"[:160]
        return FAIL[до:], упал
    finally:
        del FAIL[до:]; ТИХО[0] = False


async def main():
    await прогон()
    if FAIL or os.environ.get("PAY_SHEET_FAST"):
        print("── Г. порчи не гонялись" + (": сценарий не прошёл ──" if FAIL else " (PAY_SHEET_FAST) ──"))
    else:
        раздел("── Г. Порчи: каждую ловят пункты ──")
        for имя, мод, функция, a, b in ПОРЧИ:
            было = _подмена(мод, функция, a, b)
            try:
                поймано, упал = await тихо()
            finally:
                setattr(мод, функция, было)
            eq(f"пойман ({len(поймано)}{', упал: ' + упал if упал else ''}): {имя}", bool(поймано), True)
        eq("после возврата правил всё снова сходится", await тихо(), ([], ""))
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
