"""«Анализ» — модуль пакета «Анализ и динамика рентабельности» (19 дек 2026), встроенный в STAR: owner/analysis.mjs с
owner/analysis-model.mjs (правки пакета — деньги в филсах и округление как на карточке, см. ПРАВКИ_*) и
owner/analysis.css (байт в байт), переходник страницы (ANL, anl* в owner/index.html) и ручка истории
GET /api/owner/finance/analysis.

Владелец, 19 дек 2026: файл пакета AMBAR-Анализ-и-динамика-рентабельности-для-Claude-2026-12-19.txt.

Исполняется настоящее: ручки книги через настоящее приложение aiohttp на базе в памяти (засев — статьи, люди,
расходы, депозит, выплаты, ручная закупка — настоящими ручками; заказы, закупка, расходы водителей и то, что
было до начала учёта, — прямой записью в базу: ручки до начала учёта депозиты не берут), ручка истории,
переходник страницы из owner/index.html в node — его запросы идут к этим ручкам настоящим HTTP; каждый снимок
проверяет build пакета (owner/analysis-model.mjs) — тем же, чем модуль проверяет его перед показом; «Бюджет» —
снимок budBuild страницы и prepareBudget пакета «Бюджета» (owner/data.mjs). Ожидаемое — вторым счётом: книга
месяца (GET book) — для месяца целиком; та же база без событий после N-го числа каждого месяца — её книга для
среза «1–N»; по статьям — записи, что тест сам положил.

  А. Ручка истории: месяцы от первого месяца книги до текущего (не больше трёх лет), целиком и «1–N»; итоги и
     прибыль — как у книги; срез «1–N» — как книга, где после N-го ничего нет; строки по статьям — второй
     счёт по записям (выплаты людям — «Зарплаты», внесённый депозит — не расход, без статьи — «Вне плана»,
     ключ статьи — офис, код здания или название); ключ статьи в книге — тот же; без подписи — отказ;
     только чтение; сбой — 503.
  Б. Снимок для модуля: выбранный месяц — книга «Финансов», та же, что у карточки; вал, расходы, прибыль и
     рентабельность на экране — те же числа, что на карточке «Аналитика месяца» (и на границе округления);
     пять групп расходов и депозиты; бюджет — «Осталось» месяца как в «Бюджете» (книги), «Осталось» строки
     — как у статьи в «Бюджете», «Потрачено» — точная сумма записей; типы, значки и имена строк; статьи
     соседних месяцев — по одному ключу; рабочий день — сервера; история не далась — анализ месяца без неё;
     отмена; память истории.
  В. Связка страницы с модулем (в node на заглушках): вход, назад ровно на шаг, уход на «Финансы» (или в
     чек-лист), перерисовка только по новой книге, новые сутки, уход из раздела, «Не удалось загрузить».
  Г. Раздача и страница: файлы пакета — по хешам (с правками), раздача .mjs и стиля, оболочка раздела,
     прежней страницы «Анализа» нет, стиль STAR на узлы модуля не ложится.
  Д. Чуткость: порчи сервера и страницы ловятся пунктами (поймана — только провалом пункта).

    python3 tools/test_analysis_module.py          (ANL_FAST=1 — без порч, ANL_ONLY=<часть имени> — эти порчи)
"""
import asyncio, hashlib, inspect, json, os, pathlib, re, sys, tempfile, traceback
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
os.environ["TZ"] = "Asia/Dubai"
import time; time.tzset()
import logging; logging.disable(logging.CRITICAL)
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import api_server as A                                                # noqa: E402
import db, finance_routes as fr, owner_auth, backdate, rates, fin_start, tron, stock_value, cash_math   # noqa: E402
import crypto_book as cb, config_staff as staff, wallet_routes as wr  # noqa: E402
import pay_notify                                                     # noqa: E402
from config_offices import OFFICES                                    # noqa: E402

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
МОДУЛЬ = os.path.join(ROOT, "owner", "analysis.mjs")
МОДЕЛЬ = os.path.join(ROOT, "owner", "analysis-model.mjs")
СТИЛЬ = os.path.join(ROOT, "owner", "analysis.css")
ДАННЫЕ_БЮДЖЕТА = os.path.join(ROOT, "owner", "data.mjs")
# sha256 файлов пакета (как в пакете); модуль и модель — с правками ниже (пакет: «при наличии филсов сохрани точную
# денежную арифметику в адаптере и модели, адаптируй шаги ввода, формат и тесты»). Правка — (как в пакете, как у
# нас); тест возвращает каждую назад и сверяет хеш пакета.
ХЕШ_ПАКЕТА = {МОДУЛЬ: "a701305981f927b1a88fb0426bd4cd9074884bd23216755476939e9980c14bdf",
              МОДЕЛЬ: "db7304224f8126f528bd57eaea415cf6cb7cf059ee879323737ab712bbb5b0a3",
              СТИЛЬ: "b69bb4129422ba8017ecfeadefa65c88b37f7a0f8472e514d1b990d5c50fddd4"}
ПРАВКИ_МОДУЛЯ = (
    # деньги — филсы (U = 100): на экране целые дирхамы, до целого — как fbFmt карточки (Math.round)
    ("const f=n=>n==null||!Number.isFinite(n)?'—':(Math.round(Math.abs(n))",
     "const U=100;\nconst fx=n=>n==null||!Number.isFinite(n)?'—':(Math.round(Math.abs(n))"),
    ("const signed=n=>(Math.round(n)>0?'+':'')+f(n);",
     "const f=n=>n==null||!Number.isFinite(n)?'—':fx(Math.round(n/U));\nconst signed=n=>(Math.round(n/U)>0?'+':'')+f(n);"),
    # проценты — до целого, как рентабельность на карточке (Math.round)
    ("const percent=n=>n==null?'—':f(n)+'%';", "const percent=n=>n==null?'—':fx(Math.round(n))+'%';"),
    ("const many=(n,x,y,z)=>f(n)+' '", "const many=(n,x,y,z)=>fx(n)+' '"),
    ("(Math.abs(b.profit)>999999?", "(Math.abs(b.profit)>999999*U?"),
    ("(Math.max(b.gross,b.expenses)>999999?", "(Math.max(b.gross,b.expenses)>999999*U?"),
    ("pair('Операций',f(r.tx.length))", "pair('Операций',fx(r.tx.length))"),
    ("const p=project(data(),leaves(),cuts,goal),text=", "const p=project(data(),leaves(),cuts,goal,U),text="),
    ("const backToShare=d?Math.round(-d.effect):0;", "const backToShare=d?Math.round(-d.effect/U)*U:0;"),
    ("const neutral=Math.abs(r.effect)<.5;", "const neutral=Math.abs(r.effect)<.5*U;"),
    ('step="1" value="\'+v+\'"', 'step="\'+(k===\'goal\'?1:U)+\'" value="\'+v+\'"'),
    ("const b=data(),p=project(b,leaves(),cuts,goal),saved=", "const b=data(),p=project(b,leaves(),cuts,goal,U),saved="),
    ("return /^\\d{1,12}$/.test(v)?Number(v):null;", "return /^\\d{1,12}$/.test(v)?Number(v)*U:null;"),
    ("cuts[id]=clamp(Math.round(b.costs[i]-b.prev.costs[i]*b.gross/b.prev.gross),0,maxCut(id));",
     "cuts[id]=clamp(Math.round((b.costs[i]-b.prev.costs[i]*b.gross/b.prev.gross)/U)*U,0,maxCut(id));"),
    ("step=id==='goal'?1:maxCut(id)>20000?500:100;", "step=id==='goal'?1:maxCut(id)>20000*U?500*U:100*U;"))
ПРАВКИ_МОДЕЛИ = (
    ("export function project(b,items,cuts,goal){", "export function project(b,items,cuts,goal,unit=1){"),
    ("const need=Math.max(0,Math.ceil((goal*b.gross-100*b.profit)/100));",
     "const need=Math.max(0,unit*Math.ceil((goal*b.gross-100*b.profit)/(100*unit)));"))
СЕГОДНЯ = "2026-12-16"
N = 16                                         # сегодняшний рабочий день — срезы «1–N»
МЕСЯЦЫ = ("2026-09", "2026-10", "2026-11", "2026-12")
Р = [(o["name"], o["code"]) for o in OFFICES]  # районы — настоящие; в выводе — только код


def _коды(s):
    for n, c in sorted(Р, key=lambda x: -len(x[0])):
        if n:
            s = s.replace(n, c)
    return s


FAIL, ВСЕГО, ТИХО = [], [0], [False]


def eq(имя, дали, ждём):
    ок = дали == ждём
    ВСЕГО[0] += not ТИХО[0]
    if not ТИХО[0]:
        print(_коды(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))[:900])
    if not ок:
        FAIL.append(имя)


def раздел(t):
    if not ТИХО[0]:
        print(t)


# ── Ничего наружу ────────────────────────────────────────────────────────────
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


async def _old(): return []
wr.old_addresses = _old


async def _bal(a): return {"usdt": 0, "trx": 0, "unknown": False}


async def _tr(a, limit=200, pages=6, min_ts=0): return []
tron.get_balance, tron.get_transfers = _bal, _tr


async def _собрано(day, *a, **k): return [], []
fr._cash_wait = _собрано
fr._biz_day = lambda *a, **k: СЕГОДНЯ
staff.SENIOR_OPERATORS = []
staff.operators = lambda: []
staff.operator_names = lambda: []
staff.all_drivers = lambda: []
staff.all_driver_names = lambda: []
staff.roster_rows = lambda: []
staff.AWAY.clear()
staff.sync_away = _молча
ЦЕНЫ = {"P1": 12.25, "P2": 33.5}               # себестоимость позиций закупки


async def _себестоимость(): return dict(ЦЕНЫ)
stock_value.cost_map = _себестоимость
cash_math.tea_rates = lambda: {"T1": 15}       # «чайная» бутылка — 15 AED чая операторам

# ── Что кладёт тест ──────────────────────────────────────────────────────────
Н = [o["name"] for o in OFFICES]
СТАТЬИ = (  # ключ, имя, группа сервера, план, офис, с датой платежа
    ("OF", "Аренда офис", "rent", 30000, True, True),
    ("B1", "Аренда " + Н[0], "rent", 12000, False, True),
    ("BEN", "Бензин", "auto", 5000, False, False),
    ("PROD", "Продукты", "home", 3000, False, False),
    ("SIM", "Пополнение", "sim", 500, False, False),
    ("TIC", "Билеты", "", 2000, False, False))
ИМЯ = {k: n for k, n, *_ in СТАТЬИ}
ЛЮДИ = (("Тест Офис", "other", 10000), ("Тест Старший", "senior", 8000))
# расходы из РП: день, статья ('' — без статьи), сумма, депозит внесён, покрыто депозитом
РАСХОДЫ = (
    ("2026-10-03", "BEN", 1200.4, 0, 0), ("2026-10-10", "PROD", 800, 0, 0), ("2026-10-16", "", 99.99, 0, 0),
    ("2026-10-20", "OF", 30000, 0, 0),
    ("2026-11-02", "BEN", 1300, 0, 0), ("2026-11-04", "PROD", 4.35, 0, 0), ("2026-11-16", "TIC", 1500.5, 0, 0),
    ("2026-11-18", "", 70, 0, 0), ("2026-11-06", "SIM", 250.25, 0, 0), ("2026-11-21", "OF", 30000, 0, 0),
    # парковки вне плана с филсами: «Бюджет» округляет каждую (4), книга — нет; до «Осталось» книги строкам с
    # планом не хватает 1,40 — их раскладывают по нескольким строкам
    ("2026-11-07", "", 4.45, 0, 0), ("2026-11-08", "", 4.45, 0, 0), ("2026-11-09", "", 4.45, 0, 0), ("2026-11-10", "", 4.45, 0, 0),
    ("2026-12-02", "BEN", 700.25, 0, 0), ("2026-12-09", "PROD", 950, 0, 0), ("2026-12-10", "TIC", 1999.99, 0, 0),
    ("2026-12-12", "", 40.1, 0, 0), ("2026-12-15", "OF", 30000, 0, 0), ("2026-12-10", "B1", 3000.75, 0, 0),
    ("2026-12-11", "SIM", 125.5, 0, 0))
# до начала учёта (8 дек) — прямой записью: депозит B1 в октябре, оплата из него и возврат с удержанием
ДЕПОЗИТ_ДО = (("dep0", "2026-10-05", 2000.0), ("use0", "2026-10-20", 3000.0, 1500.0), ("ret0", "2026-10-25", 300.0, 200.0))
# после начала — ручками: внесли депозит B1, вернули с удержанием
ДЕПОЗИТ = (("2026-12-09", 2600), ("2026-12-13", 900, 150.5))
ВЫПЛАТЫ = (("2026-10-12", "Тест Офис", 4000, "2026-10"), ("2026-11-12", "Тест Офис", 4100.5, "2026-11"),
           ("2026-12-12", "Тест Офис", 4200, "2026-12"), ("2026-12-14", "Тест Старший", 900, "2026-11"),
           ("2026-11-28", "Тест Старший", 3000, "2026-11"))
ЧП = (("2026-12-12", 500),)
ЗАКУПКА_РУКАМИ = (("2026-11-20", 777.77, "база"), ("2026-12-14", 612.4, "ручка"))
ДНИ_ЗАКАЗОВ = {"2026-10": (2, 5, 9, 16, 17, 30), "2026-11": (1, 3, 16, 20, 28), "2026-12": (1, 6, 9, 12, 15, 16)}


def _хеш(имя):
    return "n-" + hashlib.sha1(" ".join(имя.split()).lower().encode("utf-8")).hexdigest()[:16]


def КЛЮЧ(k):
    """Ключ статьи между месяцами — второй счёт: офис, здание — код района, остальные — название."""
    if k == "OF":
        return "office"
    if k == "B1":
        return "b-" + OFFICES[0]["code"].lower()
    return _хеш(ИМЯ[k])


def _ф(v):
    return int(round(float(v) * 100))


def статьи_месяца(m):
    return [k for k, *_ in СТАТЬИ if not (m == "2026-10" and k in ("TIC", "SIM"))] if m != "2026-09" else []


def строки_ожидаем(m, до):
    """Расходы из РП месяца m по день до включительно, по ключам статей, в филсах — как «Фактический расход» книги:
    выплаты людям — «Зарплаты», внесённый депозит — не расход, оплата из депозита — вся сумма, без статьи —
    «Вне плана»."""
    acc = {}

    def add(k, v):
        acc[k] = acc.get(k, 0) + _ф(v)
    for day, k, amt, *_ in РАСХОДЫ:
        if day[:7] == m and int(day[8:]) <= до:
            add(КЛЮЧ(k) if k else "outside", amt)
    _id, day, amt, cover = ДЕПОЗИТ_ДО[1]
    if day[:7] == m and int(day[8:]) <= до:
        add(КЛЮЧ("B1"), amt)
    for day, who, amt, _m in ВЫПЛАТЫ:
        if day[:7] == m and int(day[8:]) <= до:
            add("salary", amt)
    return acc


def _заказ(oid, day, hour, total, tip=0, pm="cash", office=0, items=None):
    dt = datetime.strptime(f"{day} {hour:02d}:00", "%Y-%m-%d %H:%M") - timedelta(hours=4)
    return dict(order_id=oid, timestamp=dt.strftime("%Y-%m-%dT%H:%M:%S"), status="delivered", total=total, tip=tip,
                office_id=OFFICES[office]["id"], payment_method=pm, paid=True, items=items or [])


_N = [0]


async def база():
    _N[0] += 1
    db._db = AsyncMongoMockClient()[f"anl_{_N[0]}"]
    await db.setting_set(cb.KEY, {"start_ts": int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp() * 1000),
                                  "open_aed": 0, "rate": 3.5})
    await fin_start.set_day("2026-12-08", "тест")
    await db.fin_month_set("2026-12", {"rp_open": 60000, "np_open": 42000, "safe_b_open": 4618, "budget_carried": True})
    for m in ("2026-09", "2026-10", "2026-11"):
        await db.fin_month_set(m, {"budget_carried": True})


async def засев(post, keep):
    """Засев; keep(day) — класть ли событие этого дня (вторая база — без событий после N-го числа)."""
    ид = {}
    for m in МЕСЯЦЫ[1:]:
        for k in статьи_месяца(m):
            _k, name, group, plan, office, dated = next(x for x in СТАТЬИ if x[0] == k)
            r = await post("book/budget", {"month": m, "name": name, "plan": plan, "group": group, "period": 1,
                                           "next": f"{m}-05" if dated else "", "span": 0, "note": "",
                                           **({"office": True} if office else {})})
            ид[(m, k)] = r.get("id")
    for name, role, rate in ЛЮДИ:
        await post("book/pay/person", {"name": name, "role": role, "month": "2026-11"})
        for m in ("2026-11", "2026-12"):
            await post("book/pay/month", {"month": m, "name": name, "field": "unit", "value": "month"})
            await post("book/pay/month", {"month": m, "name": name, "field": "rate", "value": rate, "cur": "AED"})
    O, n = [], 0
    for m, dd in ДНИ_ЗАКАЗОВ.items():
        for d in dd:
            n += 1
            day = f"{m}-{d:02d}"
            if not keep(day):
                continue
            O.append(_заказ(f"A{n}", day, 14, 1000 + 37 * n, tip=10 if n % 3 == 0 else 0, pm=("cash", "card", "crypto")[n % 3],
                            items=[{"id": "T1", "qty": 2}] if n % 2 else []))
            O.append(_заказ(f"B{n}", day, 22, 450 + n, office=1))
            if n % 4 == 0:
                O.append(_заказ(f"F{n}", day, 15, 300, pm="free"))
    if O:
        await db._db.orders.insert_many(O)
    DD = [{"day": f"{m}-{d:02d}", "driver": "Тест Водитель", "working": True,
           "extras": [{"id": f"x{m}{d}", "amount": 25.5 + d, "kind": "other", "status": "approved", "pay": "cash"}]}
          for m in МЕСЯЦЫ[1:] for d in ((3, 16, 18) if m < "2026-12" else (3, 11, 16)) if keep(f"{m}-{d:02d}")]
    if DD:
        await db._db.driver_days.insert_many(DD)
    SU = [{"_id": f"S{m}{d}", "day": f"{m}-{d:02d}", "kind": "main", "items": [{"id": "P1", "qty": q}, {"id": "P2", "qty": 1}]}
          for m in МЕСЯЦЫ[1:] for d, q in ((4, 2.5), (16, 3), (21 if m < "2026-12" else 14, 1.5)) if keep(f"{m}-{d:02d}")]
    if SU:
        await db._db.supplies.insert_many(SU)
    for day, k, amt, *_ in РАСХОДЫ:
        if keep(day):
            r = await post("book/entry", {"day": day, "book": "rp", "amount": amt, "line": ид.get((day[:7], k), "") if k else "",
                                          "pay": "cash", "comment": "Тест · " + (k or "вне плана"), "force": True})
            ид.setdefault("E", []).append(r.get("id") or (r.get("entry") or {}).get("id"))

    def at(d):
        return datetime.strptime(d + " 12:00", "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
    (i0, d0, a0), (i1, d1, a1, c1), (i2, d2, a2, l2) = ДЕПОЗИТ_ДО
    if keep(d0):
        await db.fin_entry_add({"_id": i0, "day": d0, "book": "rp", "amount": a0, "line": ид[("2026-10", "B1")],
                                "deposit": True, "pay": "cash", "comment": "", "who": "", "kind": "", "by": "Тест", "at": at(d0)})
    if keep(d1):
        await db.fin_entry_add({"_id": i1, "day": d1, "book": "rp", "amount": a1, "line": ид[("2026-10", "B1")],
                                "dep_use": c1, "dep_uses": [{"of": i0, "amount": c1}], "pay": "cash", "comment": "",
                                "who": "", "kind": "", "by": "Тест", "at": at(d1)})
    if keep(d2):
        await db.fin_entry_add({"_id": i2, "day": d2, "book": "in", "src": "deposit", "dep_of": i0, "amount": a2, "lost": l2,
                                "comment": "", "who": "", "kind": "", "line": "", "by": "Тест", "at": at(d2)})
    (dd0, da0), (dd1, da1, dl1) = ДЕПОЗИТ
    dep = {}
    if keep(dd0):
        dep = await post("book/entry", {"day": dd0, "book": "rp", "amount": da0, "line": ид[("2026-12", "B1")],
                                        "deposit": True, "pay": "cash", "comment": ""})
    if keep(dd1):
        await post("book/entry", {"day": dd1, "book": "in", "src": "deposit", "dep_of": dep.get("id") or "",
                                  "amount": da1, "lost": dl1, "comment": ""})
    for day, who, amt, pm in ВЫПЛАТЫ:
        if keep(day):
            await post("book/pay/out", {"name": who, "amount": amt, "day": day, "pay": "cash", "month": pm})
    for day, amt in ЧП:
        if keep(day):
            await post("book/entry", {"day": day, "book": "np", "amount": amt, "who": "Тест", "comment": "себе", "force": True})
    for day, v, how in ЗАКУПКА_РУКАМИ:
        if keep(day):
            if how == "база":
                await db.fin_day_set(day, {"ordered_fact": v})
            else:
                await post("book/day", {"day": day, "field": "ordered_fact", "value": v})
    return ид


async def _снимок_базы():
    out = {}
    for name in sorted(await db._db.list_collection_names()):
        docs = await db._db[name].find({}).to_list(None)
        out[name] = hashlib.sha256(json.dumps(sorted(json.dumps(d, sort_keys=True, default=str) for d in docs)).encode()).hexdigest()
    return out


async def с_клиентом(ход, keep=lambda d: True):
    await база()
    app = web.Application()
    fr.setup(app)
    async with TestClient(TestServer(app)) as cl:
        H = {"Authorization": "tma 1"}
        отказы = []

        async def post(path, body):
            r = await cl.post("/api/owner/finance/" + path, json={**body, "as": "Тест"}, headers=H)
            try:
                j = await r.json()
            except Exception:                    # noqa: BLE001
                j = {}
            if r.status != 200:
                отказы.append((path, r.status, j.get("error")))
            return j

        async def get(path, params=None, headers=H):
            r = await cl.get("/api/owner/finance/" + path, params=params or {}, headers=headers)
            try:
                return r.status, await r.json()
            except Exception:                    # noqa: BLE001
                return r.status, None
        ид = await засев(post, keep)
        base = str(cl.make_url("")).rstrip("/")
        out = await ход(get, ид, base)
        out["отказы"] = отказы
        return out


# ── Узел: переходник страницы в node, запросы — к настоящим ручкам ───────────
def _fn(src, name):
    m = re.search(r"^(?:async )?function " + re.escape(name) + r"\([^\n]*\}[ \t]*\n", src, re.M)
    if m and m.group(0).count("{") == m.group(0).count("}"):
        return m.group(0)
    m = re.search(r"^(?:async )?function " + re.escape(name) + r"\(.*?\n\}\n", src, re.S | re.M)
    return m.group(0) if m else None


def _line(src, head):
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


def _const(src, head):
    m = re.search(r"^" + re.escape(head) + r".*?;\n", src, re.S | re.M)
    return m.group(0) if m else None


КУСКИ = (("const BUD = {", _const), ("const BUD_GROUP = ", _line), ("const BUD_SERVER_GROUP = ", _line),
         ("const BUD_ROLE = ", _line), ("const BUD_ROLE_KEY = ", _line), ("const BUD_PAY = ", _line), ("const BUD_LEFT_KEY = ", _line),
         ("const MONTHS_GEN = ", _const), ("const MONTHS_RU = ", _line), ("const MONTHS_RU_SHORT = ", _line),
         ("const FB_TTL = ", _line),
         ("fbFmt", _fn), ("fbAn", _fn), ("fbDayT", _fn), ("fbPayWayT", _fn), ("fbNormMonPrep", _fn), ("escS", _fn),
         ("fbWorkDm", _fn), ("fbWorkLastDay", _fn), ("fbWorkLbl", _fn),
         ("budMonth", _fn), ("budHex", _fn), ("budLineId", _fn), ("budPersonId", _fn), ("budVehId", _fn), ("budHash", _fn),
         ("budAddDays", _fn), ("budFit", _fn), ("budHow", _fn), ("budPayDesc", _fn), ("budIcon", _fn),
         ("budDeps", _fn), ("budDeposit", _fn), ("budBuild", _fn), ("budKbOut", _fn),
         ("const ANL = {", _line), ("const ANL_U = ", _line), ("const ANL_GROUP = ", _line), ("const ANL_ICON = {", _const),
         ("const ANL_GICON = ", _line),
         ("anlF", _fn), ("anlIcon", _fn), ("anlDue", _fn), ("anlBook", _fn), ("anlTx", _fn), ("anlBudget", _fn),
         ("anlOwn", _fn), ("anlHistRow", _fn), ("anlHistBook", _fn), ("anlHist", _fn), ("anlRead", _fn),
         ("anlLeave", _fn), ("anlBridge", _fn), ("accFinAnl", _fn), ("anlRefit", _fn), ("anlBack", _fn), ("anlRepaint", _fn),
         ("anlDayTick", _fn), ("anlUnmount", _fn), ("fbAnOpen", _fn))

УЗЕЛ = r"""
import fs from 'node:fs';
import {build, ratio, fundBridge} from '__MODEL__';
import {prepareBudget} from '__DATA__';
const IN = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const BASE = IN.base || '';
globalThis.localStorage = {getItem(){ return null; }, setItem(){}};
let TODAY = IN.today;
function _dayIsoFor(){ return TODAY; }
function fbMonthNow(){ return TODAY.slice(0, 7); }
const FB = {months: {}, at: {}, month: TODAY.slice(0, 7), seq: 0, applied: 0};
const NET = [], UNH = []; let FAILPATH = null;
// необработанный отказ промиса: в браузере — «Uncaught (in promise)» в консоли; здесь — пунктом, а не падением
process.on('unhandledRejection', e => { UNH.push(String((e && e.name) || e)); });
const ownerApi = {async ownerFetch(path, o = {}){
  const method = o.method || 'GET';
  NET.push(path);
  if(FAILPATH && path.includes(FAILPATH)){ FAILPATH = null; throw new Error('нет связи'); }
  const url = BASE + path + (o.params ? '?' + new URLSearchParams(o.params) : '');
  const r = await fetch(url, {method, headers: {'Authorization': 'tma 1'}, signal: o.signal});
  const j = await r.json().catch(() => null);
  if(!r.ok){ const e = new Error('owner api ' + r.status); e.status = r.status; e.payload = j; throw e; }
  return j;
}};
// как на странице: книга в память, книги следующих месяцев выбрасываются; свежая минуту
function fbApply(b, seq){
  if(!b || !b.month) return;
  if(seq === undefined) seq = ++FB.seq;
  if(seq < FB.applied) return;
  FB.applied = seq; FB.months[b.month] = b; FB.at[b.month] = Date.now();
  for(const m of Object.keys(FB.months)) if(m > b.month) delete FB.months[m];
}
async function fbLoad(month, force){
  if(!force && FB.months[month] && FB.at[month] !== 0) return FB.months[month];
  const seq = ++FB.seq, b = await ownerApi.ownerFetch('/api/owner/finance/book', {params: {month}});
  fbApply(b, seq); return FB.months[month] || b;
}
let ACC_VIEW = 'finanl', ACC_BACK = null, CKL_RETURN = false, CLOSED = 0, CKL = 0, OPENED = [];
function accClose(){ CLOSED++; ACC_VIEW = null; }
function accChecklist(){ CKL++; }
function accOpen(id){ OPENED.push(id); }
const _fbKey = n => String(n || '').replace(/\s+/g, ' ').trim().toUpperCase();
const FB_PERSON_SUB = {};
const ELS = {}, TEXT = {};
function el(id){ return ELS[id] || (ELS[id] = {id, innerHTML: '', classList: {s: new Set(), add(...a){ a.forEach(x => this.s.add(x)); },
  remove(...a){ a.forEach(x => this.s.delete(x)); }, contains(x){ return this.s.has(x); }},
  ls: [], addEventListener(t, f){ this.ls.push([t, f]); }}); }
const document = {getElementById: id => (id === 'anl-host' && !el('accMid').innerHTML.includes('id="anl-host"')) ? null : el(id),
                  addEventListener(){}, documentElement: {classList: {s: new Set(), contains(x){ return this.s.has(x); }}}};
let BARS = 0; function cklBar(){ BARS++; }
el('accOv').classList.add('show');
// анимации раздела (getAnimations) и корень модуля в хосте: какие события ему пришли
let ANIMS = [];
el('accOv').getAnimations = () => ANIMS;
const ROOT = {ev: [], dispatchEvent(e){ this.ev.push([e.type, e.bubbles]); return true; }};
el('anl-host').querySelector = sel => sel === '#ap19' ? ROOT : null;
if(typeof FocusEvent === 'undefined') globalThis.FocusEvent = class FocusEvent extends Event {};
function _setText(id, t){ TEXT[id] = t; }
function loadFail(s){ return '<fail ' + s + '>'; }
const MOD = {mounts: [], backs: 0, refreshes: 0, destroyed: 0, fail: false, boom: false, hold: null};
function anlMod(){
  if(MOD.fail) return Promise.reject(new Error('нет модуля'));
  const mod = {mountAnalysis(host, api){ if(MOD.boom) throw new Error('упал при показе'); MOD.mounts.push([host && host.id, api]);
    return {ready: Promise.resolve(true), back(){ MOD.backs++; }, refresh(){ MOD.refreshes++; }, destroy(){ MOD.destroyed++; }}; }};
  return MOD.hold ? MOD.hold.then(() => mod) : Promise.resolve(mod);
}
/*КУСКИ*/
const DISP = new Function(IN.disp + '\nreturn {U, fx, f, percent};')();
const num = s => s === '—' ? null : Number(String(s).replace(/[\s\u00a0\u202f%]/g, '').replace('−', '-'));
function bookSum(b){
  if(!b) return null;
  return {ym: b.ym, n: b.n, gross: b.gross, expenses: b.expenses, profit: b.profit, margin: b.margin, costs: b.costs, dep: b.dep,
          rp: b.rp, reconciled: b.reconciled, issue: b.issue, hasBudget: b.hasBudget, plan: b.plan, spent: b.spent, left: b.left,
          rows: (b.rows || []).map(r => ({key: r.key, type: r.type, plan: r.plan, spent: r.spent, tx: r.tx ? r.tx.map(t => [t.id, t.d, t.v, t.t]) : null,
                                          name: r.name, icon: r.icon, group: r.group, due: r.due}))};
}
function budCmp(b){
  let built; try{ built = budBuild(b, null); }catch(e){ return {err: String(e && e.message || e)}; }
  const [snap, src] = built, p = prepareBudget(snap, snap.month), t = p.totals(), rows = {}, titles = {};
  for(const x of snap.rows){
    const s = src.get(x.id), y = p.byId.get(x.id);
    const k = s.kind === 'person' ? 'salary' : s.kind === 'outside' ? 'outside' : String(s.l.key || '');
    rows[k] = (rows[k] || 0) + (y.planned || 0) + (y.reserve || 0) - y.paid;
    if(s.kind === 'line') titles[k] = x.title;
  }
  return {left: t.left, plan: t.plan, paid: t.paid, rows, titles};
}
function card(b){
  const an = fbAn(b);
  return {gross: num(fbFmt(an.gross)), out: num(fbFmt(an.out)), profit: num(fbFmt(an.profit)), margin: an.margin, G: Math.round(an.gross * 100), P: Math.round(an.profit * 100)};
}
function disp(c){
  return {gross: num(DISP.f(c.gross)), out: num(DISP.f(c.expenses)), profit: num(DISP.f(c.profit)), margin: num(DISP.percent(c.margin)),
          left: c.left == null ? null : num(DISP.f(c.left)), plan: c.plan == null ? null : num(DISP.f(c.plan)), spent: c.spent == null ? null : num(DISP.f(c.spent)),
          rows: Object.fromEntries((c.rows || []).filter(r => r.plan > 0).map(r => [r.key, num(DISP.f(r.plan - r.spent))]))};
}
const R = [];
for(const st of IN.steps){
  try{
    if(st.op === 'today'){ TODAY = st.v; R.push(null); continue; }
    if(st.op === 'fail'){ FAILPATH = st.path; R.push(null); continue; }
    if(st.op === 'forget'){ ANL.hist = null; R.push(null); continue; }
    if(st.op === 'read'){
      NET.length = 0;
      const ctl = new AbortController();
      let snap = null, err = null;
      const p = anlRead(st.month, ctl.signal);
      if(st.abort) ctl.abort();
      try{ snap = await p; }catch(e){ err = {name: e && e.name, msg: String(e && e.message || e)}; }
      const out = {snap, err, net: NET.slice(), first: ANL.first, used: ANL.used === FB.months[st.month], amonth: ANL.month};
      if(snap){
        try{
          const m = build(snap);
          out.model = {scope: m.scope, index: m.index, today: m.today, n: m.n, cur: bookSum(m.current), prev: bookSum(m.current.prev),
                       days: m.series.days.map(x => [x.ym, x.n, !!x.missing, x.missing ? null : x.rp]),
                       full: m.series.full.map(x => [x.ym, !!x.missing, x.missing ? null : x.rp]),
                       fund: m.current.prev ? (fundBridge(m.current.prev, m.current) || null) && fundBridge(m.current.prev, m.current).map(t => [t.key, t.a, t.b]) : null};
          out.disp = disp(m.current);
        }catch(e){ out.model = {err: String(e && e.message || e)}; }
        const b = FB.months[st.month];
        out.card = card(b); out.bud = budCmp(b);
        out.book = {totals: b.totals, econ: b.econ, left: (b.budget || {}).left};
        // филсы, что переходник разложил по строкам до «Осталось» книги: строки модуля минус строки «Бюджета»
        if(out.model && out.model.cur && out.bud.rows)
          out.anl_d = out.model.cur.rows.filter(r => r.plan > 0).reduce((a, r) => a + r.plan - r.spent - 100 * (out.bud.rows[r.key] || 0), 0);
      }
      const a = anlBridge(); out.bridge = {month: a.month, min: a.minMonth, fns: [typeof a.read, typeof a.onBack, typeof a.onError]};
      R.push(out); continue;
    }
    if(st.op === 'synthetic'){
      R.push(st.books.map(([gross, econ]) => {
        const b = {totals: {gross}, econ}, an = fbAn(b), a = anlBook(b.totals, an.profit);
        return [[num(fbFmt(an.gross)), num(fbFmt(an.out)), num(fbFmt(an.profit)), an.margin],
                [num(DISP.f(a.gross)), num(DISP.f(a.expenses)), num(DISP.f(a.profit)), num(DISP.percent(ratio(a.profit, a.gross)))]];
      }));
      continue;
    }
    if(st.op === 'books'){ R.push(st.books.map(([t, econ]) => anlBook(t, econ))); continue; }
    if(st.op === 'glue'){ R.push(await glue()); continue; }
    R.push({crash: 'нет шага ' + st.op});
  }catch(e){ R.push({crash: String(e && e.stack || e).slice(0, 600)}); }
}
async function glue(){
  const G = {}, wait = ms => new Promise(r => setTimeout(r, ms));
  // вход: модуль на месте середины, класс раздела, шапка оболочки, мост; раздел ещё влетает — модуль меряет себя
  // ещё раз, когда анимации кончились (событие focusout корню, не всплывает), не раньше
  let fin; ANIMS = [{playState: 'running', finished: new Promise(r => { fin = r; })}, {playState: 'finished', finished: Promise.resolve()}];
  ACC_VIEW = 'finanl'; FB.month = '2026-11'; await accFinAnl();
  await wait(5); const e0 = ROOT.ev.slice(); fin(); await wait(5);
  G.refit = [e0, ROOT.ev.slice()];
  // анимации нет — второго замера нет; ушли до конца анимации — тоже; анимацию оборвали (раздел закрыт) — тоже
  ROOT.ev.length = 0; ANIMS = [{playState: 'finished', finished: Promise.resolve()}]; await accFinAnl(); await wait(5);
  const q1 = ROOT.ev.length;
  let fin2; ANIMS = [{playState: 'running', finished: new Promise(r => { fin2 = r; })}]; await accFinAnl();
  ACC_VIEW = 'finsafe'; fin2(); await wait(5); ACC_VIEW = 'finanl'; const q2 = ROOT.ev.length;
  let cut; ANIMS = [{playState: 'running', finished: new Promise((_, j) => { cut = j; })}]; await accFinAnl();
  ACC_VIEW = 'finsafe'; cut(new Error('AbortError')); await wait(5); ACC_VIEW = 'finanl';
  G.refitNo = [q1, q2, ROOT.ev.length, UNH.length];
  // дальше — один вход начисто (у заглушки хост один и тот же, обработчики копились бы)
  ANIMS = []; MOD.mounts.length = 0; el('anl-host').ls.length = 0; FB.month = '2026-11'; await accFinAnl();
  const api = MOD.mounts[0] && MOD.mounts[0][1];
  G.mount = [MOD.mounts.length, MOD.mounts[0] && MOD.mounts[0][0], el('accOv').classList.contains('anl'),
             el('accMid').innerHTML, TEXT.accTitle, !!ANL.api, ANL.day];
  G.api = api ? [api.month, typeof api.read, typeof api.onBack, typeof api.onError, 'minMonth' in api] : null;
  FB.month = '2027-02'; G.capped = anlBridge().month; FB.month = '2026-12';
  // поле модуля потеряло фокус: через 160 мс (сторож клавиатуры снимает kb за 80) — высота полосы вкладок заново;
  // фокус перешёл в соседнее поле (kb стоит) — нет
  const fo = el('anl-host').ls.filter(x => x[0] === 'focusout').map(x => x[1]), kbs = document.documentElement.classList.s;
  BARS = 0; kbs.clear(); fo.forEach(f => f({})); await wait(100); const k1 = BARS; await wait(150); const k2 = BARS;
  BARS = 0; kbs.add('kb'); fo.forEach(f => f({})); await wait(250); const k3 = BARS; kbs.clear();
  G.kb = [fo.length, k1, k2, k3];
  // назад: ровно один шаг модуля и только в разделе «Анализ»
  const b1 = anlBack(); ACC_VIEW = 'finsafe'; const b2 = anlBack(); ACC_VIEW = 'finanl';
  G.back = [b1, b2, MOD.backs];
  // назад с главной модуля: «Финансы» с последним месяцем модуля; будущий месяц — не ставится; из чек-листа — туда;
  // ACC_BACK (вход не с «Финансов») — туда; вне раздела — ничего
  CLOSED = 0; FB.month = '2026-12'; api.onBack('2026-10'); G.leave = [CLOSED, FB.month]; ACC_VIEW = 'finanl';
  CLOSED = 0; api.onBack('2027-03'); G.leaveFuture = [CLOSED, FB.month]; ACC_VIEW = 'finanl';
  CLOSED = 0; CKL = 0; CKL_RETURN = true; api.onBack('2026-11'); G.leaveCkl = [CLOSED, CKL, CKL_RETURN]; ACC_VIEW = 'finanl';
  let called = 0; CLOSED = 0; ACC_BACK = () => { called++; }; api.onBack('2026-11'); G.leaveBack = [CLOSED, called, ACC_BACK]; ACC_VIEW = 'finanl';
  CLOSED = 0; ACC_VIEW = 'finsafe'; api.onBack('2026-09'); G.leaveOther = [CLOSED, FB.month]; ACC_VIEW = 'finanl';
  // ошибка модуля — в консоль только текст
  const warn = console.warn, said = []; console.warn = (...a) => said.push(a.join(' '));
  api.onError(new Error('снимок не сошёлся')); console.warn = warn; G.err = said;
  // перерисовка: та же книга — ничего, новая — одно обновление (и история заново)
  ANL.month = '2026-12'; ANL.used = {x: 1}; FB.months['2026-12'] = ANL.used; ANL.hist = {day: TODAY, at: Date.now(), data: {}};
  MOD.refreshes = 0; anlRepaint(); const r1 = MOD.refreshes;
  FB.months['2026-12'] = {x: 2}; anlRepaint();
  G.repaint = [r1, MOD.refreshes, ANL.hist];
  // новые сутки — снимок заново; те же — нет
  MOD.refreshes = 0; ANL.day = TODAY; ANL.hist = {day: TODAY, at: Date.now(), data: {}}; anlDayTick(); const t1 = MOD.refreshes;
  const was = TODAY; TODAY = '2026-12-17'; anlDayTick(); G.tick = [t1, MOD.refreshes, ANL.day, ANL.hist]; TODAY = was;
  // уход
  const d0 = MOD.destroyed, s0 = ANL.seq; ANL.first = '2026-09'; anlUnmount();
  G.unmount = [MOD.destroyed - d0, ANL.api, ANL.seq - s0, ANL.used, ANL.month, ANL.first];
  // ушли, пока грузился модуль, — модуль не встаёт
  let go; MOD.hold = new Promise(r => { go = r; }); const n0 = MOD.mounts.length;
  const p = accFinAnl(); ACC_VIEW = 'finsafe'; go(); await p; MOD.hold = null; ACC_VIEW = 'finanl';
  G.gone = [MOD.mounts.length - n0, ANL.api];
  // модуль не загрузился / упал при показе — «Не удалось загрузить» с повтором, класса раздела нет
  el('accOv').classList.remove('anl'); MOD.fail = true; el('accMid').innerHTML = ''; await accFinAnl(); G.fail = el('accMid').innerHTML; MOD.fail = false;
  MOD.boom = true; el('accMid').innerHTML = ''; await accFinAnl(); G.boom = [el('accMid').innerHTML, el('accOv').classList.contains('anl'), ANL.api]; MOD.boom = false;
  // карточка «Аналитика месяца» → раздел «Анализ»
  OPENED.length = 0; fbAnOpen(); G.open = OPENED.slice();
  return G;
}
setTimeout(() => process.stdout.write(JSON.stringify({R, unh: UNH}) + '\n', () => process.exit(0)), 20);
"""


def _показ(mjs):
    """Формат денег и процентов модуля (U, fx, f, percent) — строками из самого analysis.mjs."""
    out = []
    for head in ("const U=", "const fx=", "const f=", "const percent="):
        m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", mjs, re.M)
        out.append(m.group(0) if m else "")
    return "".join(out)


def узел_код(src):
    куски, нет = [], []
    for имя, f in КУСКИ:
        кусок = f(src, имя)
        if not кусок:
            нет.append(имя)
        куски.append(кусок or "")
    if нет:
        return None, нет
    return (УЗЕЛ.replace("__MODEL__", pathlib.Path(МОДЕЛЬ).resolve().as_uri())
            .replace("__DATA__", pathlib.Path(ДАННЫЕ_БЮДЖЕТА).resolve().as_uri())
            .replace("/*КУСКИ*/", "\n".join(куски))), None


async def узел(src, base, шаги, today=СЕГОДНЯ, mjs=None):
    код, нет = узел_код(src)
    if нет:
        return {"нет": нет}
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "t.mjs"), "w", encoding="utf-8") as f:
            f.write(код)
        with open(os.path.join(tmp, "in.json"), "w", encoding="utf-8") as f:
            json.dump({"base": base, "today": today, "steps": шаги,
                       "disp": _показ(mjs if mjs is not None else open(МОДУЛЬ, encoding="utf-8").read())}, f, ensure_ascii=False)
        p = await asyncio.create_subprocess_exec("node", os.path.join(tmp, "t.mjs"), os.path.join(tmp, "in.json"),
                                                 stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        out, err = await asyncio.wait_for(p.communicate(), 120)
    if p.returncode:
        return {"упал": err.decode()[-600:]}
    j = json.loads(out)
    return {"R": j["R"], "unh": j["unh"]}


# ── Сценарии ─────────────────────────────────────────────────────────────────
ПОЛЯ = ("gross", "ordered", "expenses", "dep_paid", "dep_lost", "dep_used", "spend", "tips", "tea")
_Т = {"gross": 1000, "ordered": 100, "expenses": 300, "dep_paid": 50, "dep_lost": 20, "dep_used": 30, "spend": 40, "tips": 5, "tea": 10}
ГРУППЫ = (  # итоги книги и прибыль → пять групп пакета и депозиты (филсы); None — групп нет, итоги остаются
    (_Т, 545, [10000, 25000, 4000, 1500, 5000], [2000, 3000, 5000]),          # сходится
    (_Т, 544.95, [10005, 25000, 4000, 1500, 5000], [2000, 3000, 5000]),      # закупка — остаток, 5 филсов в допуске
    (_Т, 544.5, None, None),                                                  # невязка 50 филсов
    (dict(_Т, expenses=40), 805, None, None))                                 # внесено депозитов больше расходов РП
СИНТЕТИКА = ((1000.3, 500.8), (1000, -125), (0, -50), (12006.49, -31047.99), (100.25, 50.75), (2, 1.005),
             (8, 1), (99999.5, -0.5), (0.3, 0.1))


async def сценарий_полный(src, mjs=None):
    async def ход(get, ид, base):
        до = await _снимок_базы()
        st, an = await get("analysis")
        после = await _снимок_базы()
        нет_подписи = (await get("analysis", headers={}))[0]
        чужая = (await get("analysis", headers={"Authorization": "tma мусор"}))[0]
        книги = {}
        for m in МЕСЯЦЫ:
            книги[m] = (await get("book", {"month": m}))[1]
        st2, an2 = await get("analysis")             # после книг: «Что-то ещё» дописан — строк с ним нет
        шаги = [{"op": "read", "month": "2026-12"}, {"op": "read", "month": "2026-11"}, {"op": "read", "month": "2026-10"},
                {"op": "read", "month": "2026-09"},
                {"op": "synthetic", "books": СИНТЕТИКА},
                # память истории: второй раз за минуту — без запроса; новые сутки — с запросом
                {"op": "forget"}, {"op": "read", "month": "2026-12"}, {"op": "read", "month": "2026-12"},
                {"op": "today", "v": "2026-12-17"}, {"op": "read", "month": "2026-12"},
                # у телефона уже 17-е, у сервера — 16-е: рабочий день — сервера
                {"op": "forget"}, {"op": "read", "month": "2026-12"}, {"op": "today", "v": СЕГОДНЯ},
                # история не далась — месяц без неё; отмена
                {"op": "forget"}, {"op": "fail", "path": "/finance/analysis"}, {"op": "read", "month": "2026-12"},
                {"op": "forget"}, {"op": "read", "month": "2026-11", "abort": True},
                {"op": "books", "books": [[t, e] for t, e, *_ in ГРУППЫ]},
                {"op": "glue"}]
        у = await узел(src, base, шаги, mjs=mjs)
        return {"ид": ид, "st": st, "an": an, "до": до, "после": после, "нет_подписи": нет_подписи, "чужая": чужая,
                "книги": книги, "st2": st2, "an2": an2, "у": у}
    return await с_клиентом(ход)


async def сценарий_срез():
    async def ход(get, ид, base):
        return {"книги": {m: (await get("book", {"month": m}))[1] for m in МЕСЯЦЫ}}
    return await с_клиентом(ход, keep=lambda d: int(d[8:10]) <= N)


async def сценарий_граница():
    async def ход(get, ид, base):
        было = fr.AN_MONTHS
        fr.AN_MONTHS = 2
        try:
            st, an = await get("analysis")
        finally:
            fr.AN_MONTHS = было
        прежний = fr._sales

        async def _сбой(days):
            raise RuntimeError("база легла")
        fr._sales = _сбой
        try:
            st2, an2 = await get("analysis")
        finally:
            fr._sales = прежний
        return {"st": st, "an": an, "st2": st2, "an2": an2}
    return await с_клиентом(ход)


async def раздача():
    app = web.Application()
    app.router.add_get("/{path:.*}", A.handle_static)
    out = {}
    css8 = hashlib.sha256(open(СТИЛЬ, "rb").read()).hexdigest()[:8]
    async with TestClient(TestServer(app)) as cl:
        for p in ("/owner/analysis.mjs", "/owner/analysis-model.mjs", "/owner/analysis.css", f"/owner/analysis.css?v={css8}",
                  "/owner/qa/index.html", "/owner/qa/model.test.mjs", "/owner/fonts.css", "/owner/fonts/ApManrope-cyrillic.woff2"):
            r = await cl.get(p)
            out[p] = (r.status, (r.headers.get("Content-Type") or "").split(";")[0], r.headers.get("Cache-Control"),
                      hashlib.sha256(await r.read()).hexdigest() if r.status == 200 else "")
    return out


async def сценарии(src, mjs=None):
    return {"полный": await сценарий_полный(src, mjs), "срез": await сценарий_срез(), "граница": await сценарий_граница(),
            "раздача": await раздача()}


# ── Проверки ─────────────────────────────────────────────────────────────────
def _итоги(v):
    return {k: v.get(k) for k in ПОЛЯ} | {"econ": v.get("econ")} if v else None


def _книга_итоги(b):
    return {k: b["totals"].get(k) for k in ПОЛЯ} | {"econ": b.get("econ")}


def _строки(v):
    return {r["key"]: r["fils"] for r in (v or {}).get("rows") or []}


def проверки_ручки(Ф):
    раздел("── А. Ручка истории: те же числа, что у книги ──")
    П, С, Г = Ф["полный"], Ф["срез"], Ф["граница"]
    an = П["an"] or {}
    eq("отказов при засеве нет (ручки книги приняли всё)", П["отказы"] + С["отказы"], [])
    eq("ответ: 200, рабочий день сервера, первый месяц книги", (П["st"], an.get("as_of"), an.get("first")), (200, СЕГОДНЯ, "2026-09"))
    M = {x["ym"]: x for x in an.get("months") or []}
    eq("месяцы — от первого месяца книги до текущего, по порядку", [x["ym"] for x in an.get("months") or []], list(МЕСЯЦЫ))
    eq("у каждого месяца срез «1–N» — по сегодняшний рабочий день", [M.get(m, {}).get("through") for m in МЕСЯЦЫ], [N] * 4)
    eq("текущий месяц — только срез, целиком — нет", (M.get("2026-12") or {}).get("full"), None)
    for m in МЕСЯЦЫ[:-1]:
        eq(f"{m} целиком — итоги и прибыль книги месяца", _итоги((M.get(m) or {}).get("full")), _книга_итоги(П["книги"][m]))
    eq("2026-12 по сегодня — итоги и прибыль книги месяца", _итоги((M.get("2026-12") or {}).get("days")), _книга_итоги(П["книги"]["2026-12"]))
    for m in МЕСЯЦЫ:
        eq(f"{m} с 1-го по {N}-е — книга базы, где после {N}-го ничего нет", _итоги((M.get(m) or {}).get("days")), _книга_итоги(С["книги"][m]))
    # второй счёт по записям засева
    for m in МЕСЯЦЫ:
        if m < "2026-12":
            eq(f"{m} целиком — расходы из РП по статьям (филсы)", _строки((M.get(m) or {}).get("full")), строки_ожидаем(m, 31))
        eq(f"{m} 1–{N} — расходы из РП по статьям (филсы)", _строки((M.get(m) or {}).get("days")), строки_ожидаем(m, N))
    # сумма строк — расходы из РП книги со всей суммой оплаты из депозита (как «Бюджет»)
    for m in МЕСЯЦЫ[1:]:
        t = П["книги"][m]["totals"]
        v = (M.get(m) or {}).get("full") or (M.get(m) or {}).get("days")
        eq(f"{m}: сумма строк — расходы РП без внесённого депозита, оплата из депозита — вся",
           sum(_строки(v).values()), _ф(t["expenses"]) - _ф(t["dep_paid"]) + _ф(t["dep_used"]))
    # имена и признаки строк
    dec = {r["key"]: r for r in ((M.get("2026-12") or {}).get("days") or {}).get("rows") or []}
    b1 = dec.get(КЛЮЧ("B1")) or {}
    eq("строка офиса и здания: статья, группа аренды, офис/код района",
       [(dec.get("office") or {}).get("kind"), (dec.get("office") or {}).get("office"), b1.get("kind"), b1.get("code"), b1.get("group")],
       ["line", True, "line", OFFICES[0]["code"], "rent"])
    eq("строка выплат людям и трат без статьи — без имён и ключей книги",
       [{k: v for k, v in (dec.get(x) or {}).items() if k != "fils"} for x in ("salary", "outside")],
       [{"key": "salary", "kind": "salary"}, {"key": "outside", "kind": "outside"}])
    # ключ статьи в книге — тот же
    книга = П["книги"]["2026-12"]["budget"]["lines"]
    ключи = {l["name"]: l.get("key") for l in книга}
    eq("ключ статьи в книге: офис, здание — код района, остальные — название (и «Что-то ещё»)",
       [ключи.get(ИМЯ[k]) for k in ("OF", "B1", "BEN", "PROD", "SIM", "TIC")] + [ключи.get("Что-то ещё")],
       [КЛЮЧ(k) for k in ("OF", "B1", "BEN", "PROD", "SIM", "TIC")] + [_хеш("Что-то ещё")])
    eq("ключи статей месяца разные", len(set(ключи.values())), len(ключи))
    eq("только чтение: база после ответа ручки та же", П["после"], П["до"])
    eq("без подписи и с чужой подписью — отказ", (П["нет_подписи"] in (401, 403), П["чужая"] in (401, 403)), (True, True))
    eq("после книг (дописан «Что-то ещё») — те же месяцы и строки",
       [(x["ym"], _строки(x.get("full")), _строки(x.get("days"))) for x in (П["an2"] or {}).get("months") or []],
       [(x["ym"], _строки(x.get("full")), _строки(x.get("days"))) for x in an.get("months") or []])
    eq("не дальше заданного числа месяцев от текущего (AN_MONTHS = 2)",
       (Г["st"], (Г["an"] or {}).get("first"), [x["ym"] for x in (Г["an"] or {}).get("months") or []]), (200, "2026-11", ["2026-11", "2026-12"]))
    eq("сбой сборки — 503 unavailable", (Г["st2"], Г["an2"]), (503, {"error": "unavailable"}))


ЗНАЧКИ = {"back", "next", "down", "up", "plus", "minus", "arr", "check", "cross", "compare", "sliders", "box", "other", "oil",
          "none", "sim", "wallet", "car", "coffee", "shield", "sal", "rent", "visa", "repair", "food", "ticket", "util", "pie",
          "trend", "cal", "doc", "reset", "scale"}


def _ряд(rows, k):
    return next((r for r in rows or [] if r["key"] == k), None)


def проверки_снимка(Ф):
    раздел("── Б. Снимок для модуля: числа карточки, «Бюджета» и книги ──")
    П = Ф["полный"]
    у = П["у"]
    if "R" not in у:
        eq("переходник в node отработал", у, {"R": "…"})
        return
    R = у["R"]
    eq("необработанных отказов промисов нет (в браузере — ошибка в консоли)", у.get("unh"), [])
    dec, nov, octo, sep = R[0], R[1], R[2], R[3]
    for r, m in ((dec, "2026-12"), (nov, "2026-11"), (octo, "2026-10"), (sep, "2026-09")):
        eq(f"{m}: снимок собран, модель пакета его принимает", (r.get("err"), (r.get("model") or {}).get("err")), (None, None))
    if any((r.get("model") or {}).get("err") or r.get("err") for r in (dec, nov, octo, sep)):
        return
    eq("снимок: месяц, рабочий день сервера, все месяцы истории по разу",
       (dec["snap"]["month"], dec["snap"]["asOf"], sorted(x["ym"] for x in dec["snap"]["months"])), ("2026-12", СЕГОДНЯ, list(МЕСЯЦЫ)))
    s12 = next(x for x in dec["snap"]["months"] if x["ym"] == "2026-12")
    eq("текущий месяц: целиком — нет, срез — по сегодня, своя книга", (s12["full"], s12["through"], bool(s12["days"])), (None, N, True))
    s11 = next(x for x in nov["snap"]["months"] if x["ym"] == "2026-11")
    eq("прошедший месяц: целиком — своя книга, срез — из истории", (bool(s11["full"]), s11["through"], bool(s11["days"]),
                                                                   "budget" in (s11["full"] or {}), "budget" in (s11["days"] or {})),
       (True, N, True, True, False))
    eq("модель: текущий — срез «1–N», прошедший — месяц целиком",
       [(x["model"]["scope"], x["model"]["cur"]["ym"], x["model"]["cur"]["n"]) for x in (dec, nov, octo)],
       [("days", "2026-12", N), ("full", "2026-11", 0), ("full", "2026-10", 0)])
    eq("модель: соседний месяц для сравнения есть", [(x["model"]["prev"] or {}).get("ym") for x in (dec, nov, octo)],
       ["2026-11", "2026-10", "2026-09"])
    eq("модель: все срезы «1–N» и все прошедшие месяцы на месте", (dec["model"]["days"], dec["model"]["full"]),
       ([[m, N, False, True] for m in МЕСЯЦЫ], [["2026-09", False, True], ["2026-10", False, False], ["2026-11", False, True]]))
    # одно название — одно число: вал, расходы, прибыль, рентабельность
    for r, m in ((dec, "2026-12"), (nov, "2026-11"), (octo, "2026-10")):
        c, d = r["card"], r["disp"]
        eq(f"{m}: на экране «Анализа» — числа карточки «Аналитика месяца» (вал, расходы, прибыль, рентабельность)",
           [d["gross"], d["out"], d["profit"], d["margin"]], [c["gross"], c["out"], c["profit"], c["margin"]])
        cur = r["model"]["cur"]
        eq(f"{m}: в филсах — вал и прибыль книги, расходы — вал минус прибыль",
           (cur["gross"], cur["profit"], cur["expenses"]), (c["G"], c["P"], c["G"] - c["P"]))
        t = r["book"]["totals"]
        eq(f"{m}: пять групп — закупка, из РП без внесённого депозита и покрытого им, водители, чай и чаевые, депозиты",
           cur["costs"], [_ф(t["ordered"]), _ф(t["expenses"]) - _ф(t["dep_paid"]), _ф(t["spend"]), _ф(t["tips"]) + _ф(t["tea"]),
                          _ф(t["dep_lost"]) + _ф(t["dep_used"])])
        eq(f"{m}: депозиты — удержано, списано в оплату, внесено", cur["dep"], [_ф(t["dep_lost"]), _ф(t["dep_used"]), _ф(t["dep_paid"])])
    eq("в засеве есть всё: закупка руками, чай и чаевые, водители, депозит — внесён, удержан, списан",
       [all(_ф(octo["book"]["totals"][k]) > 0 for k in ("ordered", "tips", "tea", "spend", "dep_paid", "dep_lost", "dep_used")),
        _ф(dec["book"]["totals"]["dep_lost"]) > 0, _ф(dec["book"]["totals"]["dep_paid"]) > 0], [True, True, True])
    eq("на границе округления карточка и «Анализ» — одни числа (вал, расходы, прибыль; рентабельность при вале)",
       [x[0] if g else x[0][:3] for x, (g, _e) in zip(R[4], СИНТЕТИКА)], [x[1] if g else x[1][:3] for x, (g, _e) in zip(R[4], СИНТЕТИКА)])
    eq("нулевой вал: карточка — 0 %, «Анализ» — прочерк (правило пакета)", [R[4][2][0][3], R[4][2][1][3]], [0, None])
    eq("пять групп: закупка — остаток до расходов (в допуске десяти филсов), невязка или минус — групп нет, итоги те же",
       [(x["gross"], x["expenses"], x["profit"], x["costs"], x["dep"]) for x in R[18]],
       [(_ф(t["gross"]), _ф(t["gross"]) - _ф(e), _ф(e), c, dp) for t, e, c, dp in ГРУППЫ])
    # бюджет: «Осталось» — книги и «Бюджета», строки — как в «Бюджете», «Потрачено» — точно
    for r, m, до in ((dec, "2026-12", N), (nov, "2026-11", 31), (octo, "2026-10", 31)):
        cur, d, bud = r["model"]["cur"], r["disp"], r["bud"]
        eq(f"{m}: бюджет сверен (план − потрачено = осталось, суммы строк — итоги)", (cur["hasBudget"], cur["reconciled"], cur["issue"]),
           (True, True, False))
        eq(f"{m}: «Осталось» месяца — книги (филсы)", cur["left"], _ф(r["book"]["left"]))
        eq(f"{m}: «Осталось» месяца на экране — то же, что в «Бюджете»", d["left"], bud.get("left"))
        eq(f"{m}: «Осталось» каждой строки с планом на экране — как у статьи в «Бюджете»", d["rows"],
           {k: v for k, v in (bud.get("rows") or {}).items() if k in d["rows"]})
        eq(f"{m}: строки с планом — статьи с суммой и «Зарплаты» с фондом", sorted(d["rows"]),
           sorted([КЛЮЧ(k) for k in статьи_месяца(m)] + (["salary"] if m >= "2026-11" else [])))
        eq(f"{m}: «Потрачено» строки — точная сумма записей (второй счёт)", {x["key"]: x["spent"] for x in cur["rows"] if x["spent"]},
           строки_ожидаем(m, до))
        eq(f"{m}: «Потрачено» месяца — точная сумма записей, «План» — «Осталось» и «Потрачено»",
           (cur["spent"], cur["plan"]), (sum(строки_ожидаем(m, до).values()), cur["left"] + sum(строки_ожидаем(m, до).values())))
    eq("в засеве есть месяц, где филсов до «Осталось» книги полдирхама и больше (ложатся на несколько строк)",
       [m for r, m in ((dec, "2026-12"), (nov, "2026-11"), (octo, "2026-10")) if abs(r.get("anl_d") or 0) >= 50] != [], True)
    rows = dec["model"]["cur"]["rows"]
    по = {x["key"]: x for x in rows}
    k = КЛЮЧ
    eq("типы строк: дата платежа — обязательный, SIM — разовый, лимиты, «Что-то ещё» — без плана, «Вне плана»",
       [по.get(x, {}).get("type") for x in ("salary", k("OF"), k("B1"), k("BEN"), k("PROD"), k("SIM"), k("TIC"), _хеш("Что-то ещё"), "outside")],
       ["due", "due", "due", "limit", "limit", "single", "limit", "unbudgeted", "outside"])
    eq("план: «Что-то ещё» — 0, «Вне плана» — нет", [по.get(_хеш("Что-то ещё"), {}).get("plan"), по.get("outside", {}).get("plan")], [0, None])
    eq("срок обязательного платежа — дата книги («5 янв»), у зарплат — без даты",
       [по.get(x, {}).get("due") for x in (k("OF"), k("B1"), "salary")], ["5 янв", "5 янв", ""])
    eq("имена: офис — «Офис», здание — короткое имя района (как в «Бюджете»), люди — «Зарплаты»",
       [по.get(x, {}).get("name") for x in ("office", k("B1"), "salary", "outside", k("BEN"))],
       ["Офис", dec["bud"]["titles"].get(k("B1")), "Зарплаты", "Вне плана", "Бензин"])
    eq("здание названо не целиком («Аренда …»), а коротко", (по.get(k("B1"), {}).get("name") or "").startswith("Аренда"), False)
    eq("разделы — как в «Бюджете»", [по.get(x, {}).get("group") for x in ("office", k("BEN"), k("PROD"), k("SIM"), k("TIC"), "salary")],
       ["Аренда офисов", "Расходы на автомобили", "Бытовые расходы", "SIM", "", ""])
    eq("значки — из набора модуля, по названию и разделу",
       [по.get(x, {}).get("icon") for x in ("office", k("B1"), k("BEN"), k("PROD"), k("SIM"), k("TIC"), _хеш("Что-то ещё"), "salary", "outside")],
       ["rent", "rent", "oil", "food", "sim", "ticket", "other", "sal", "none"])
    eq("все значки строк — из набора модуля", sorted({x["icon"] for x in rows} - ЗНАЧКИ), [])
    eq("операции строк — каждая запись, в днях среза", sorted((x["key"], len(x["tx"] or [])) for x in rows if x["spent"]),
       sorted((kk, n) for kk, n in {kk: sum(1 for e in РАСХОДЫ if e[0][:7] == "2026-12" and int(e[0][8:]) <= N and (КЛЮЧ(e[1]) if e[1] else "outside") == kk)
                                     + (sum(1 for v in ВЫПЛАТЫ if v[0][:7] == "2026-12") if kk == "salary" else 0)
                                     for kk in строки_ожидаем("2026-12", N)}.items()))
    eq("операции «Зарплат» — имя и вид выплаты (за другой месяц — с месяцем), суммы и дни записей",
       sorted((t[3], t[1], t[2]) for t in по.get("salary", {}).get("tx") or []),
       [("Тест Офис · Зарплата", 12, 420000), ("Тест Старший · Зарплата за ноябрь", 14, 90000)])
    eq("в текстах операций нет длинных чисел (id людей не показываем)",
       [t[3] for x in rows for t in (x["tx"] or []) if re.search(r"\d{6,}", t[3] or "")], [])
    # статьи соседних месяцев — по одному ключу; разбивка РП
    eq("строки истории — те же ключи, что у статей месяца (сравнение статей)",
       sorted(kk for kk, *_ in (dec["model"]["fund"] or [])), sorted(set(строки_ожидаем("2026-12", N)) | set(строки_ожидаем("2026-11", N))))
    eq("сравнение статей «1–N» декабря с ноябрём — суммы обоих месяцев",
       sorted((kk, a, b) for kk, a, b in (dec["model"]["fund"] or [])),
       sorted((kk, строки_ожидаем("2026-11", N).get(kk, 0), строки_ожидаем("2026-12", N).get(kk, 0))
              for kk in set(строки_ожидаем("2026-12", N)) | set(строки_ожидаем("2026-11", N))))
    eq("разбивка РП сверена: декабрь и ноябрь — да, октябрь (оплата из депозита) — нет",
       [dec["model"]["cur"]["rp"], nov["model"]["cur"]["rp"], octo["model"]["cur"]["rp"]], [True, True, False])
    hist = next(x for x in dec["snap"]["months"] if x["ym"] == "2026-10")["full"]
    hr = {x["id"]: x for x in hist.get("rpRows") or []}
    eq("история: имена офиса и здания — как у статей месяца, у статей нет плана", ([hr.get("office", {}).get("name"),
                                                                                  hr.get(k("B1"), {}).get("name")],
                                                                                 sorted({x["type"] for x in hr.values() if x["id"] != "outside"})),
       (["Офис", dec["bud"]["titles"].get(k("B1"))], ["unbudgeted"]))
    eq("история: «Вне плана» — без плана, значок none; «Зарплаты» — sal",
       [(hr.get("outside", {}).get("plan"), hr.get("outside", {}).get("icon")), hr.get("salary", {}).get("icon")], [(None, "none"), "sal"])
    eq("пустой месяц (сентябрь): нули, бюджет пуст", [sep["model"]["cur"][x] for x in ("gross", "expenses", "profit", "plan", "spent", "left")],
       [0, 0, 0, 0, 0, 0])
    # память истории, рабочий день, сбой истории, отмена
    n_an = lambda r: sum(1 for p in r["net"] if "/finance/analysis" in p)   # noqa: E731
    eq("история: первый раз — запрос, второй за минуту — без, новые сутки — снова", [n_an(R[6]), n_an(R[7]), n_an(R[9])], [1, 0, 1])
    eq("у телефона 17-е, у сервера 16-е — рабочий день и срез сервера", (R[11]["snap"]["asOf"], R[11]["model"]["n"]), (СЕГОДНЯ, N))
    eq("история не далась — анализ месяца без неё (только выбранный месяц, без ошибки)",
       (R[15].get("err"), [x["ym"] for x in (R[15]["snap"] or {}).get("months") or []], (R[15].get("model") or {}).get("err"),
        (R[15].get("model") or {}).get("prev")), (None, ["2026-12"], None, None))
    eq("история не далась — прибыль месяца та же", (R[15].get("disp") or {}).get("profit"), dec["disp"]["profit"])
    eq("отмена запроса — AbortError", (R[17].get("err") or {}).get("name"), "AbortError")
    eq("мост: месяц финансов, первый месяц книги — после чтения, функции", R[0]["bridge"],
       {"month": "2026-12", "min": "2026-09", "fns": ["function", "function", "function"]})
    eq("книга выбранного месяца — та, что у «Финансов» (память страницы)", [R[0]["used"], R[0]["amonth"]], [True, "2026-12"])


def проверки_связки(Ф):
    раздел("── В. Связка страницы с модулем ──")
    у = Ф["полный"]["у"]
    G = (у.get("R") or [{}])[-1] or {}
    if "crash" in G or not G:
        eq("связка отработала", G, {"…": "…"})
        return
    eq("вход: модуль в середине раздела, класс anl, заголовок, мост", G.get("mount"),
       [1, "anl-host", True, '<div id="anl-host"></div>', "Анализ", True, СЕГОДНЯ])
    eq("мост: месяц — месяц финансов, функции, нижняя граница месяцев", G.get("api"), ["2026-11", "function", "function", "function", True])
    eq("раздел влетает — модуль меряет себя ещё раз после анимации (focusout корню, не всплывает), не раньше",
       G.get("refit"), [[], [["focusout", False]]])
    eq("анимации нет, ушли до её конца, её оборвали — второго замера нет, отказов без обработчика нет",
       G.get("refitNo"), [0, 0, 0, 0])
    eq("месяц финансов из будущего — модулю текущий", G.get("capped"), "2026-12")
    eq("поле ушло из фокуса — через 160 мс высота полосы вкладок заново; фокус в соседнем поле — нет", G.get("kb"), [1, 0, 1, 0])
    eq("назад — ровно один шаг модуля и только в «Анализе»", G.get("back"), [True, False, 1])
    eq("назад с главной модуля — «Финансы» с месяцем модуля", G.get("leave"), [1, "2026-10"])
    eq("будущий месяц модуля месяцем финансов не становится", G.get("leaveFuture"), [1, "2026-10"])
    eq("открыт из чек-листа — назад в чек-лист", G.get("leaveCkl"), [0, 1, False])
    eq("вход не с «Финансов» (ACC_BACK) — назад туда же", G.get("leaveBack"), [0, 1, None])
    eq("не в «Анализе» — назад модуля ничего не делает", G.get("leaveOther"), [0, "2026-11"])
    eq("ошибка модуля — в консоль только её текст", G.get("err"), ["[analysis] снимок не сошёлся"])
    eq("перерисовка: та же книга — ничего, новая — одно обновление и история заново", G.get("repaint"), [0, 1, None])
    eq("новые сутки — снимок заново (и история), те же — нет", G.get("tick"), [0, 1, "2026-12-17", None])
    eq("уход: модуль снят один раз, состояние сброшено", G.get("unmount"), [1, None, 1, None, "", ""])
    eq("ушли, пока грузился модуль, — модуль не встаёт", G.get("gone"), [0, None])
    eq("модуль не загрузился — «Не удалось загрузить» с повтором", G.get("fail"), "<fail accOpen('finanl')>")
    eq("модуль упал при показе — то же, класса раздела нет", G.get("boom"), ["<fail accOpen('finanl')>", False, None])
    eq("карточка «Аналитика месяца» открывает раздел «Анализ»", G.get("open"), ["finanl"])


def _селекторы(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'", "\"\"", css)
    out, buf = [], ""
    for ch in css:
        if ch == "{":
            if buf.strip() and not buf.strip().startswith("@"):
                out.append(buf.strip())
            buf = ""
        elif ch in "};":
            buf = ""
        else:
            buf += ch
    return out


def _части(sel):
    out, d, cur = [], 0, ""
    for ch in sel:
        d += ch in "(["
        d -= ch in ")]"
        if ch == "," and not d:
            out.append(cur.strip()); cur = ""
        else:
            cur += ch
    return out + ([cur.strip()] if cur.strip() else [])


def _стиль_задевает(src):
    """Правила <style> STAR, что могут лечь на узлы модуля: в последнем звене — только классы модуля, звенья выше —
    то, что стоит над #ap19 (#accMid, #accOv, #anl-host, классы оболочки, html, body), или классы модуля; селектор
    не ограничен :where(:not(#ap19 *)) и не под #ap19. Так было с .hero (карточка выручки: sticky, top 124px,
    отступы, свечение) и .chip / .hero-main."""
    css = open(СТИЛЬ, encoding="utf-8").read()
    mjs = open(МОДУЛЬ, encoding="utf-8").read()
    КЛ = r"\.(-?[_a-zA-Z][\w-]*)"
    мод = set(re.findall(КЛ, " ".join(_селекторы(css))))
    for m in re.finditer(r"class=\\?[\"']([^\"']*)", mjs):
        мод.update(t for t in re.split(r"\s+|'\+[^+]*\+'", m.group(1)) if re.fullmatch(r"-?[_a-zA-Z][\w-]*", t or ""))
    ХОСТ_ID, ХОСТ_КЛ = {"accMid", "accOv", "anl-host"}, {"stk-mid", "stk-ov", "show", "bar-on", "anl"}
    out = []
    for st in re.findall(r"<style[^>]*>(.*?)</style>", src, flags=re.S):
        for sel in _селекторы(st):
            for p in _части(sel):
                if "#ap19" in p:
                    continue
                q = re.sub(r"\((?:[^()]|\([^()]*\))*\)", "", p).strip()
                cs = [c for c in re.split(r"\s*[>+~]\s*|\s+", q) if c]
                if not cs:
                    continue
                last = re.sub(r"::?[\w-]+", "", cs[-1])
                cls, ids = re.findall(КЛ, last), re.findall(r"#([\w-]+)", last)
                if ids or not cls or not all(x in мод for x in cls):
                    continue
                if all(re.match(r"^(html|body|:root)", c) or (set(re.findall(r"#([\w-]+)", c)) <= ХОСТ_ID and
                       all(x in мод or x in ХОСТ_КЛ for x in re.findall(КЛ, c))) for c in cs[:-1]):
                    out.append(p[:90])
    return out


def проверки_страницы(Ф, src):
    раздел("── Г. Раздача и страница ──")
    Р_ = Ф["раздача"]
    for f, правки in ((МОДУЛЬ, ПРАВКИ_МОДУЛЯ), (МОДЕЛЬ, ПРАВКИ_МОДЕЛИ)):
        t = open(f, encoding="utf-8").read()
        счёт = [t.count(b) for a, b in правки]
        for a, b in правки:
            t = t.replace(b, a)
        eq(f"{os.path.basename(f)} — пакет и ровно эти правки (филсы и округление карточки)",
           (счёт, hashlib.sha256(t.encode("utf-8")).hexdigest()), ([1] * len(правки), ХЕШ_ПАКЕТА[f]))
    eq("analysis.css — байт в байт как в пакете", hashlib.sha256(open(СТИЛЬ, "rb").read()).hexdigest(), ХЕШ_ПАКЕТА[СТИЛЬ])
    for p, f in (("/owner/analysis.mjs", МОДУЛЬ), ("/owner/analysis-model.mjs", МОДЕЛЬ)):
        eq(f"{p}: 200, text/javascript, с перепроверкой, тот же файл", Р_[p],
           (200, "text/javascript", "no-cache", hashlib.sha256(open(f, "rb").read()).hexdigest()))
    css = hashlib.sha256(open(СТИЛЬ, "rb").read()).hexdigest()
    css_p = [p for p in Р_ if p.startswith("/owner/analysis.css")]
    eq("стиль: 200, text/css, тот же файл (и с меткой ?v=)", [Р_[p][:2] + (Р_[p][3],) for p in css_p], [(200, "text/css", css)] * 2)
    eq("стенд проверок и шрифты пакета в STAR не легли",
       [Р_[p][0] for p in ("/owner/qa/index.html", "/owner/qa/model.test.mjs", "/owner/fonts.css", "/owner/fonts/ApManrope-cyrillic.woff2")],
       [404] * 4)
    eq("стиль подключён один раз, метка — начало его хеша",
       re.findall(r'<link rel="stylesheet" href="analysis\.css\?v=([0-9a-f]+)">', src), [css[:8]])
    eq("модуль грузится одним import (с повтором после сбоя)",
       (len(re.findall(r"import\('\./analysis\.mjs'", src)), "import('./analysis.mjs' + (ANL.tries ? '?r=' + ANL.tries : ''))" in src), (1, True))
    css_need = ("#accOv.anl .stk-top,#accOv.anl #accRail,#accOv.anl .stk-foot{display:none}",
                "#accOv.anl .stk-mid{display:flex;flex-direction:column;min-height:0;padding:var(--safe-top,0px) 0 var(--safe-bottom,0px);overflow:hidden;background:#0b0a10}",
                "#accOv.anl.bar-on #accMid{padding-bottom:var(--tbh,80px)}",
                "html.kb #accOv.anl.bar-on #accMid{padding-bottom:0}",
                "#accOv.anl #anl-host{flex:1 1 auto;min-height:0;position:relative}",
                '#accOv #ap19{--aptext:"AB Manrope",-apple-system,sans-serif;--apdigits:"AB Space Grotesk","AB Manrope",sans-serif}')
    eq("оболочка раздела: шапка, рейка и подвал спрятаны, модуль над полосой вкладок, шрифты — проекта",
       [src.count(x) for x in css_need], [1] * len(css_need))
    mod_css = re.sub(r"/\*.*?\*/", "", open(СТИЛЬ, encoding="utf-8").read(), flags=re.S)
    eq("шрифты модуля — только через --aptext/--apdigits (их и перекрывает страница)",
       (sorted(set(re.findall(r"font-family:([^;}]*)", mod_css))) == [] or all("var(--ap" in x for x in re.findall(r"font-family:([^;}]*)", mod_css)),
        "--aptext:ApManrope" in mod_css, "--apdigits:ApSpace" in mod_css), (True, True, True))
    ao, ac, ab = _fn(src, "accOpen") or "", _fn(src, "_accClose") or "", _fn(src, "accBack") or ""
    eq("вход в раздел и уход: класс anl снимается, модуль снимается",
       ["'anl'" in ao, "anlUnmount();" in ao, "'anl'" in ac, "anlUnmount();" in ac], [True] * 4)
    eq("раздел finanl — модуль", bool(re.search(r"if\(id === 'finanl'\) +accFinAnl\(\);", ao)), True)
    eq("стрелка назад оболочки сначала спрашивает модуль — после «Курсов валют»",
       ab.find("if(anlBack()) return;") > ab.find("if(rtsBack()) return;") > 0, True)
    eq("перерисовка месячного экрана — anlRepaint", "finanl: () => anlRepaint()," in src, True)
    eq("новые сутки — раз в минуту и при возврате на экран",
       [src.count("setInterval(anlDayTick, 60000);"), src.count("document.addEventListener('visibilitychange', () => { if(!document.hidden) anlDayTick(); });")], [1, 1])
    eq("карточка «Аналитика месяца» — вход в «Анализ» с каждой цифры",
       [(_fn(src, "fbAnOpen") or "").strip(), (_fn(src, "fhAnalytics") or "").count('onclick="fbAnOpen()"')],
       ["function fbAnOpen(){ accOpen('finanl'); }", 2])
    старое = ('id="finAnOv"', "finAnMid", "function fbAnClose", "function fbAnalysis", "FB_AN_G", "fbList-an", ".fb-an-sum",
              ".fb-an-bar{position:relative;height:6px", ".fb-an-bar s{", ".fb-an-h{", ".fb-an-s{", "'finAnOv'",
              "an = document.getElementById('finAnOv')")
    eq("прежняя страница «Анализа» убрана (разметка, код, стиль)", [x for x in старое if x in src], [])
    eq("стиль STAR не ложится на узлы модуля (классы модуля в правилах STAR — с :where(:not(#ap19 *)))", _стиль_задевает(src), [])
    eq("свои имена шрифтов на «Анализе» — только в правиле #accOv #ap19",
       [m.group(0)[:50] for m in re.finditer(r"[^\n{}]*\{[^{}]*\"AB (?:Manrope|Space Grotesk)\"[^{}]*\}", src)
        if "#ap19" in m.group(0) and not m.group(0).lstrip().startswith("#accOv #ap19")], [])
    eq("имена anl*/ANL на странице — только переходник «Анализа»",
       sorted(set(re.findall(r"\bfunction (anl\w+)\(", src))),
       sorted(["anlMod", "anlF", "anlIcon", "anlDue", "anlBook", "anlTx", "anlBudget", "anlOwn", "anlHistRow", "anlHistBook",
               "anlHist", "anlRead", "anlLeave", "anlBridge", "anlRefit", "anlBack", "anlRepaint", "anlDayTick", "anlUnmount"]))


# ── Д. Чуткость ──────────────────────────────────────────────────────────────
def _подмена(mod, имя, a, b):
    было = getattr(mod, имя)
    src = inspect.getsource(было)
    assert src.count(a) == 1, (имя, a, src.count(a))
    код = src.replace(a, b)
    if код.lstrip().startswith("@require_owner"):
        код = код.replace("@require_owner\n", "", 1)
        ns = dict(mod.__dict__)
        exec(compile(код, имя + "_mut", "exec"), ns)
        mod.__dict__[имя] = fr.require_owner(ns[имя])
    else:
        exec(compile(код, имя + "_mut", "exec"), mod.__dict__)
    return было


ПОРЧИ = (
    ("внесённый депозит — расход статьи", fr, "_an_rows", "        elif e.get(\"deposit\"):\n            continue\n", ""),
    ("выплаты людям — не «Зарплаты»", fr, "_an_rows", "if e.get(\"kind\") in pay.PAY_KINDS:", "if False:"),
    ("закупка руками не главнее", fr, "_an_month", "ordered = br.day_order(bills.get(d), pu[\"by_id\"], m.get(\"ordered_fact\"), pu[\"ordered\"])",
     "ordered = br.day_order(bills.get(d), pu[\"by_id\"], None, pu[\"ordered\"])"),
    ("удержанное из депозита не считается", fr, "_an_month", "dep_lost = sum(calc._n(x.get(\"lost\")) for x in en[\"in\"] if x.get(\"src\") == \"deposit\")",
     "dep_lost = 0"),
    ("срез «1–N» — на день длиннее", fr, "_an_month", "calc.compute(rows[:n], {})", "calc.compute(rows[:n + 1], {})"),
    ("срез «1–N» — без расходов РП последнего дня", fr, "_an_month", "flat(n), keys, info)", "flat(n - 1), keys, info)"),
    ("целиком — и у текущего месяца", fr, "_an_month", "    if month < today[:7]:\n", "    if month <= today[:7]:\n"),
    ("офис — ключом названия", fr, "_line_keys", "            if office:\n                base = \"office\"\n",
     "            if False:\n                base = \"office\"\n"),
    ("здание — ключом названия", fr, "_line_keys", "            elif code:\n                base = \"b-\" + code.lower()\n", ""),
    ("ключ статьи — с регистром названия", fr, "_line_keys", "name = \" \".join(str(ln.get(\"name\") or \"\").split()).lower()",
     "name = str(ln.get(\"name\") or \"\")"),
    ("ключа статьи в книге нет", fr, "_budget", "key=keys.get(str(ln.get(\"_id\")), \"\"),", ""),
    ("история — без ограничения длины", fr, "handle_analysis", "    first = max(min(have + [cur]), floor)\n", "    first = min(have + [cur])\n"),
    ("сбой — пустой ответ вместо 503", fr, "handle_analysis", "return _json({\"error\": \"unavailable\"}, 503)", "return _json({\"as_of\": today, \"first\": cur, \"months\": []})"),
    ("срез — без сегодняшнего дня", fr, "_an_month", "through=n if n <= len(days) else None", "through=n - 1 if n <= len(days) else None"),
)

ПОРЧИ_СТРАНИЦЫ = (
    ("расходы — без закупки (вал − прибыль считается по группам)", "const base = E - fund - drv - tip - dep;", "const base = anlF(t.ordered);"),
    ("из РП — вместе с внесённым депозитом", "const fund = anlF(t.expenses) - paid,", "const fund = anlF(t.expenses),"),
    ("депозиты — без списанного в оплату", "dep = lost + used;", "dep = lost;"),
    ("чай операторов — не в группе чая", "tip = anlF(t.tips) + anlF(t.tea),", "tip = anlF(t.tips),"),
    ("группы — и при невязке закупки", "&& Math.abs(base - anlF(t.ordered)) <= 10;", ";"),
    ("прибыль — своим счётом, не книги", "const out = anlBook(b.totals, fbAn(b).profit);",
     "const out = anlBook(b.totals, (+b.totals.gross || 0) - (+b.totals.ordered || 0) - (+b.totals.expenses || 0) - (+b.totals.spend || 0) - (+b.totals.tips || 0));"),
    ("филсы — вниз, а не до ближайшего", "function anlF(v){ return Math.round((+v || 0) * ANL_U); }", "function anlF(v){ return Math.floor((+v || 0) * ANL_U); }"),
    ("карточка — расходы дробной арифметикой", "return {gross, out: (G - P) / 100, profit, margin: G ? Math.round(100 * P / G) : 0};",
     "return {gross, out: gross - profit, profit, margin: gross ? Math.round(profit / gross * 100) : 0};"),
    ("«Осталось» месяца — не книги", "  let d = anlF((b.budget || {}).left) + spent - plan;", "  let d = 0;"),
    ("филсы остатка — одной строке", "    const k = d > 0 ? Math.min(d, 49) : Math.max(d, -50, -r.plan);", "    const k = Math.max(d, -r.plan);"),
    ("«Осталось» строки — не «Бюджета» (план — весь план статьи)", "const plan = planned > 0 ? Math.max(0, (planned - paid) * ANL_U + spent) : 0;",
     "const plan = planned > 0 ? planned * ANL_U : 0;"),
    ("копилка здания — не в плане", "const planned = (+x.planned || 0) + (+x.reserve || 0);", "const planned = +x.planned || 0;"),
    ("люди — каждый своей строкой", "if(s.kind === 'person'){ people = true; sal.plan += plan; sal.spent += spent; sal.tx.push(...tx); continue; }",
     "if(s.kind === 'person'){ people = true; rows.push({id: 'p-' + x.id, name: x.title, icon: 'sal', plan, spent, type: plan ? 'due' : 'unbudgeted', due: '', tx: anlTx(tx, day)}); continue; }"),
    ("«Вне плана» — с нулевым планом", "rows.push({id: 'outside', name: 'Вне плана', icon: 'none', plan: null, spent, type: 'outside'",
     "rows.push({id: 'outside', name: 'Вне плана', icon: 'none', plan: 0, spent, type: 'unbudgeted'"),
    ("ключ строки — id статьи месяца", "rows.push({id: String(l.key || 'line-' + l.id), name: x.title,", "rows.push({id: 'line-' + l.id, name: x.title,"),
    ("тип — всегда лимит", "type: !plan ? 'unbudgeted' : x.date ? 'due' : g === 'sim' || x.interval ? 'single' : 'limit',",
     "type: !plan ? 'unbudgeted' : 'limit',"),
    ("срок платежа — без даты", "due: plan && x.date ? anlDue(x.date) : '',", "due: '',"),
    ("значок — только по разделу", "function anlIcon(name, g){ return ANL_ICON[budIcon(name)] || ANL_GICON[g] || 'other'; }",
     "function anlIcon(name, g){ return ANL_GICON[g] || 'other'; }"),
    ("здание в истории — полным именем", "const name = String((g === 'office' ? (r.office ? 'Офис' : r.short || r.name) : r.name) || '').trim() || 'Без названия';",
     "const name = String(r.name || '').trim() || 'Без названия';"),
    ("разделы — не из «Бюджета»", "const ANL_GROUP = {office: 'Аренда офисов', car: 'Расходы на автомобили', rent: 'Аренда машин', home: 'Бытовые расходы', sim: 'SIM', ads: 'Реклама'};",
     "const ANL_GROUP = {};"),
    ("история не далась — ошибка", "const hp = anlHist(signal).then(h => h, () => null);", "const hp = anlHist(signal);"),
    ("отказ истории — необработанный, пока ждём книгу", "const hp = anlHist(signal).then(h => h, () => null);",
     "const hp = anlHist(signal).catch(e => { if(signal && signal.aborted) throw e; return null; });"),
    ("отмена не слышна", "  if(signal && signal.aborted) throw new DOMException('Отменено', 'AbortError');\n", ""),
    ("рабочий день — телефона", "let asOf = h && /^\\d{4}-\\d\\d-\\d\\d$/.test(h.as_of || '') ? h.as_of : _dayIsoFor(0);", "let asOf = _dayIsoFor(0);"),
    ("целиком — и у текущего месяца", "if(month === today) months.push({ym: month, full: null, through: n, days: own(n, mine && mine.days)});",
     "if(month === today) months.push({ym: month, full: own(n, mine && mine.days), through: n, days: own(n, mine && mine.days)});"),
    ("прошедший месяц — без среза «1–N»", "else months.push({ym: month, full: own(new Date(+month.slice(0, 4), +month.slice(5, 7), 0).getDate(), mine && mine.full), ...slice(mine)});",
     "else months.push({ym: month, full: own(new Date(+month.slice(0, 4), +month.slice(5, 7), 0).getDate(), mine && mine.full), through: null, days: null});"),
    ("история без памяти", "  if(h && h.day === day && Date.now() - h.at < FB_TTL) return h.data;\n", ""),
    ("память истории — и в новые сутки", "if(h && h.day === day && Date.now() - h.at < FB_TTL) return h.data;", "if(h && Date.now() - h.at < FB_TTL) return h.data;"),
    ("первый месяц книги не доходит до модуля", "  if(h && /^\\d{4}-\\d\\d$/.test(h.first || '')) ANL.first = h.first;\n", ""),
    ("месяц модуля — и будущий", "month: FB.month && FB.month <= fbMonthNow() ? FB.month : fbMonthNow(),", "month: FB.month || fbMonthNow(),"),
    ("ошибка модуля — со всем объектом в консоль", "onError: e => { try{ console.warn('[analysis]', (e && e.message) || String(e)); }catch(x){} }",
     "onError: e => { try{ console.warn('[analysis]', e && e.message, JSON.stringify(e)); }catch(x){} }"),
    ("назад — мимо модуля и вне «Анализа»", "if(!ANL.api || ACC_VIEW !== 'finanl') return false;", "if(!ANL.api) return false;"),
    ("назад с главной — месяц финансов не тот", "  if(/^\\d{4}-\\d\\d$/.test(month || '') && month <= fbMonthNow()) FB.month = month;\n", ""),
    ("назад с главной — и будущий месяц", "if(/^\\d{4}-\\d\\d$/.test(month || '') && month <= fbMonthNow()) FB.month = month;",
     "if(/^\\d{4}-\\d\\d$/.test(month || '')) FB.month = month;"),
    ("назад с главной — мимо чек-листа", "  if(CKL_RETURN){ CKL_RETURN = false; accChecklist(); return; }\n  accClose();\n}\nfunction anlBridge(",
     "  accClose();\n}\nfunction anlBridge("),
    ("назад с главной — и вне «Анализа»", "function anlLeave(month){\n  if(ACC_VIEW !== 'finanl') return;\n", "function anlLeave(month){\n"),
    ("перерисовка — каждый раз", "  if(!b || b === ANL.used) return;\n", "  if(!b) return;\n"),
    ("перерисовка — история прежняя", "  ANL.hist = null;\n  ANL.api.refresh();\n}\n// Новые", "  ANL.api.refresh();\n}\n// Новые"),
    ("новые сутки — не перечитываются", "  if(!ANL.day || t === ANL.day) return;\n  ANL.day = t; ANL.hist = null;\n  ANL.api.refresh();",
     "  return;"),
    ("уход — модуль не снимается", "  if(ANL.api){ try{ ANL.api.destroy(); }catch(e){} ANL.api = null; }\n  ANL.hist = null;",
     "  ANL.hist = null;"),
    ("уход — первый месяц книги остаётся", "ANL.hist = null; ANL.used = null; ANL.month = ''; ANL.first = '';", "ANL.hist = null; ANL.used = null; ANL.month = '';"),
    ("ушли, пока грузился модуль, — всё равно встаёт", "  if(gone()) return;\n  ov.classList.add('anl');", "  ov.classList.add('anl');"),
    ("уход фокуса — полоса вкладок не перемеряется", "  host.addEventListener('focusout', budKbOut);\n", ""),
    ("раздел влетел — модуль себя не перемеряет", "    anlRefit(ov, host, gone);\n", ""),
    ("перемер — событием, что всплывает", "r.dispatchEvent(new FocusEvent('focusout'));", "r.dispatchEvent(new FocusEvent('focusout', {bubbles: true}));"),
    ("перемер — сразу, не дожидаясь конца анимации", "  if(!run.length) return;\n  Promise.all(run.map(a => a.finished.catch(() => {}))).then(() => {",
     "  if(!run.length) return;\n  Promise.resolve().then(() => {"),
    ("перемер — и после ухода из раздела", "    const r = !gone() && host.querySelector('#ap19');", "    const r = host.querySelector('#ap19');"),
    ("перемер — оборванная анимация без обработчика", "run.map(a => a.finished.catch(() => {}))", "run.map(a => a.finished)"),
    ("модуль упал при показе — класс раздела остаётся", "    ANL.api = null;\n    ov.classList.remove('anl');\n", "    ANL.api = null;\n"),
    ("карточка — прежняя страница", "function fbAnOpen(){ accOpen('finanl'); }", "function fbAnOpen(){ accOpen('finbud'); }"),
    ("стрелка оболочки — мимо модуля", "  if(anlBack()) return;\n", ""),
    ("переход в другой раздел — модуль остаётся", "  anlUnmount();                                        // «Анализ» (модуль пакета) — тоже\n", ""),
    ("закрытие раздела — модуль остаётся", "  anlUnmount();                                        // «Анализ» снят; следующий вход — с главной, история заново\n", ""),
    ("класс раздела остаётся при входе в другой", "'bud', 'rts', 'anl', 'cdy', 'sfe', 'pyr'", "'bud', 'rts', 'cdy', 'sfe', 'pyr'"),
    ("перерисовка месячного экрана — мимо «Анализа»", "finanl: () => anlRepaint(), ", ""),
    ("оболочка: шапка STAR над модулем", "#accOv.anl .stk-top,#accOv.anl #accRail,#accOv.anl .stk-foot{display:none}\n", ""),
    ("модуль под полосой вкладок", "#accOv.anl.bar-on #accMid{padding-bottom:var(--tbh,80px)}\n", ""),
    ("шрифты пакета, не проекта", '#accOv #ap19{--aptext:"AB Manrope",-apple-system,sans-serif;--apdigits:"AB Space Grotesk","AB Manrope",sans-serif}\n', ""),
    ("стиль модуля не подключён", '<link rel="stylesheet" href="analysis.css?v=b69bb412">\n', ""),
    ("карточка выручки STAR ложится на шапку модуля", ".hero:where(:not(#ap19 *)){position:sticky;", ".hero{position:sticky;"),
    ("фишка STAR ложится на фишку модуля", ".chip:where(:not(#ap19 *)){font-size:11px;", ".chip{font-size:11px;"),
)


async def _тихо(f):
    до = len(FAIL); ТИХО[0] = True
    упал = ""
    try:
        try:
            await f()
        except Exception as e:                       # noqa: BLE001 — упавший прогон поимкой не считается
            tb = [x for x in traceback.extract_tb(e.__traceback__) if x.filename.endswith("test_analysis_module.py")]
            упал = (f"{type(e).__name__}: {e}"[:160] + (f" (строка {tb[-1].lineno})" if tb else ""))
        return len(FAIL) - до, упал
    finally:
        del FAIL[до:]; ТИХО[0] = False


async def проверки(src):
    Ф = await сценарии(src)
    проверки_ручки(Ф)
    проверки_снимка(Ф)
    проверки_связки(Ф)
    проверки_страницы(Ф, src)


def _порчи():
    return [("сервер", п) for п in ПОРЧИ] + [("страница", п) for п in ПОРЧИ_СТРАНИЦЫ]


def _порча_нужна(п):
    return not (os.environ.get("ANL_ONLY") and os.environ["ANL_ONLY"] not in п[0])


МЕТКА = "@@порча "
ДОЛЕЙ = max(2, min(8, (os.cpu_count() or 4) - 2))


async def доля(k, n):
    """Процесс-доля (ANL_SHARD=k/n): чистый прогон, порчи с номером i % n == k, снова чистый прогон — каждое тихо,
    ответ — строки МЕТКА + json (их собирает поломки(); пункты считает только он)."""
    чистая = open(СТРАНИЦА, encoding="utf-8").read()

    def ответ(i, поймано, упал):
        print(МЕТКА + json.dumps({"i": i, "поймано": поймано, "упал": упал}, ensure_ascii=False), flush=True)

    ответ(-2, *await _тихо(lambda: проверки(чистая)))
    for i, (вид, п) in enumerate(_порчи()):
        if i % n != k or not _порча_нужна(п):
            continue
        if вид == "сервер":
            имя, mod, функция, a, b = п
            было = _подмена(mod, функция, a, b)
            try:
                поймано, упал = await _тихо(lambda: проверки(чистая))
            finally:
                setattr(mod, функция, было)
        else:
            имя, a, b = п
            if чистая.count(a) != 1:
                continue
            испорчена = чистая.replace(a, b)
            поймано, упал = await _тихо(lambda: проверки(испорчена))
        ответ(i, поймано, упал)
    ответ(-1, *await _тихо(lambda: проверки(чистая)))


async def поломки():
    чистая = open(СТРАНИЦА, encoding="utf-8").read()
    n = ДОЛЕЙ
    procs = [await asyncio.create_subprocess_exec(
        sys.executable, os.path.abspath(__file__), env={**os.environ, "ANL_SHARD": f"{k}/{n}"},
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT) for k in range(n)]
    try:
        outs = await asyncio.wait_for(asyncio.gather(*(p.communicate() for p in procs)), 540)
    except asyncio.TimeoutError:
        for p in procs:
            if p.returncode is None:
                p.kill()
                await p.wait()
        outs = [(b"", None)] * n
    итог, чисто, сбои = {}, {}, []
    for k, (p, (out, _)) in enumerate(zip(procs, outs)):
        txt = (out or b"").decode("utf-8", "replace")
        for line in txt.splitlines():
            if line.startswith(МЕТКА):
                r = json.loads(line[len(МЕТКА):])
                if r["i"] < 0:
                    чисто[(k, r["i"])] = (r["поймано"], r["упал"])
                else:
                    итог[r["i"]] = (r["поймано"], r["упал"])
        if p.returncode != 0:
            сбои.append((k, p.returncode, "\n".join(l for l in txt.splitlines() if not l.startswith(МЕТКА))[-800:]))
    все = _порчи()
    for вид, заголовок in (("сервер", "── Д. Порчи сервера: каждую ловят пункты ──"),
                           ("страница", "── Д2. Порчи страницы: каждую ловят пункты ──")):
        раздел(заголовок)
        for i, (в, п) in enumerate(все):
            if в != вид or not _порча_нужна(п):
                continue
            имя = п[0]
            if в == "страница" and чистая.count(п[1]) != 1:
                eq(f"образец порчи встречается на странице один раз: {имя}", чистая.count(п[1]), 1)
                continue
            if i not in итог:
                eq(f"порча прогнана: {имя}", False, True)
                continue
            поймано, упал = итог[i]
            eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)
    eq(f"доли порч ({n} процессов) кончились без сбоя", [(k, код) for k, код, _ in сбои], [])
    for k, код, хвост in сбои:
        print(f"   доля {k} (код {код}), конец вывода:\n{хвост}")
    eq("в каждой доле сценарий чистый до порч и после возврата правил",
       sorted(чисто.items()), sorted(((k, i), (0, "")) for k in range(n) for i in (-2, -1)))


async def main():
    if os.environ.get("ANL_SHARD"):
        k, n = map(int, os.environ["ANL_SHARD"].split("/"))
        await доля(k, n)
        return 0
    await проверки(open(СТРАНИЦА, encoding="utf-8").read())
    if FAIL or os.environ.get("ANL_FAST"):
        print("── Д. порчи не гонялись" + (": сценарий не прошёл ──" if FAIL else " (ANL_FAST) ──"))
    else:
        await поломки()
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
