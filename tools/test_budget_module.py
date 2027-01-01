"""«Бюджет» — все экраны пакета AMBAR-Бюджет-все-экраны (17 дек 2026), встроенные в STAR: модуль пакета
owner/ambar-budget.mjs (с owner/data.mjs и owner/ambar-budget.css, байт в байт как в пакете; у модуля v9 — одна
правка fleetDismiss, см. ПРАВКА_МОДУЛЯ, и наши слова про команду, см. СЛОВА_МОДУЛЯ) и переходник
страницы (BUD, bud* в owner/index.html): снимок месяца для модуля из книги финансов и «Истории» аренды,
команды модуля — на прежние ручки книги.

Владелец, 17 дек 2026: файл пакета AMBAR-Бюджет-все-экраны-для-Claude-2026-12-17.txt и «доделывай, выкладывай,
не дожидаясь моего разрешения».

Исполняется настоящее: ручки книги через настоящее приложение aiohttp на базе в памяти — статьи бюджета
(POST/DELETE book/budget, POST book/budget/fill), люди и оклады (POST book/pay/person, book/pay/month,
book/pay/order), норма руками (POST book/month), расходы, депозит и его возврат (POST/DELETE book/entry),
выплаты (POST book/pay/out), книга месяца (GET book), «История» аренды (GET book/rent/history); переходник
страницы из owner/index.html в node — его запросы идут к этим ручкам настоящим HTTP; каждый снимок проверяет
prepareBudget пакета (owner/data.mjs) — тем же, чем модуль проверяет его перед показом; раздача файлов —
api_server.handle_static. Ожидаемое — вторым счётом: что тест сам положил (оклады, планы статей, расходы,
выплаты, депозит) и разделы прежней страницы «Осталось» (budget.left_by сервера).

  А. Снимок декабря (новое правило): проверка пакета проходит; «План», «Потрачено», «Осталось» — числа
     книги; строка на человека фонда, на выплату вне фонда, на статью и «Вне плана»; суммы строк и операций —
     целыми, в сумме ровно числа раздела и месяца; разделы модуля — те же числа, что «Осталось» по разделам
     на прежней странице; операция — на каждый положенный расход, кроме внесённого депозита, под своей
     строкой; здания — код района, следующий платёж, платёж этого месяца и копилка; рент — день и окно,
     не отмеченный платёж — датой его окна; депозит; водители — по районам; оклад в долларах и в день;
     норма, средства РП и дни до конца месяца; «История» аренды.
  Б. Ноябрь (прежнее правило), пустые месяцы, права (can): что модулю можно и что нельзя.
  В. Команды модуля на настоящих ручках: новая статья, здание, рент и водитель с районом; правка суммы,
     заметки (дробная сумма, дата первого платежа и окно не трогаются) и оклада; убрать статью и человека;
     убрать расход; порядок людей; норма руками и обратно; депозит — внести, забрать, сгорел; «Из прошлого
     месяца» и «По образцу»; версия не та — CONFLICT без записи; ответа не было — повтор не пишет второй
     раз; слишком длинное название — отказ без запроса.
  Г. Связка страницы с модулем (в node на заглушках): вход, стрелка назад ровно на шаг, перерисовка только
     по новой книге, новые сутки, уход.
  Д. Раздача и страница: файлы модуля — 200 и без кэша, .mjs — text/javascript, файлы — как в пакете;
     стиль и модуль подключены по разу, прежний вход в «Бюджет» не открывается, шрифты модуля — только
     в #ab-budget.
  Ж. Пакет v9 (18 дек 2026): автопарк — машины общего списка (db.cars) в снимке нынешнего месяца, ренткар
     машины — статья рента месяца; прошлый месяц — без автопарка, автопарк не прочитан — тоже; перенос машин
     одним пакетом (POST book/car/assign): проверка пакета модуля (checkVehicleChanges) до записи и после,
     сумм и прошлых месяцев не трогает, где машина сейчас — сверяется (другой экран успел — «Данные
     изменились», книга перечитывается), повтор с тем же id запроса не пишет второй раз, пакет — целиком
     или никак (и в гонке — назад), прошлый месяц и чужой id запроса — отказ; рент с машинами не убирается;
     оклад 0 — нулём; подпись человека — дни на работе.
  Е. Чуткость: порчи сервера и страницы ловятся пунктами. Порчи гоняются долями в нескольких процессах
     (этот же файл с BUD_SHARD=k/n): подряд их ~90 прогонов сценария — дольше 600 с, что run_all даёт тесту.

    python3 tools/test_budget_module.py           (BUD_FAST=1 — без порч, BUD_ONLY=<часть имени> — эти порчи)
"""
import aiohttp, asyncio, hashlib, inspect, json, os, pathlib, re, sys, tempfile
from datetime import datetime, timezone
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
import db, finance_routes as fr, owner_auth, backdate, rates, fin_start, tron   # noqa: E402
import crypto_book as cb, config_staff as staff, wallet_routes as wr  # noqa: E402
import pay_notify                                                     # noqa: E402
from config_offices import OFFICES                                    # noqa: E402
import math, traceback                                                # noqa: E402


def цел(v):
    """До целого, половина вверх — как Math.round и fbFmt страницы."""
    return int(math.floor(float(v) + 0.5))
logging.disable(logging.CRITICAL)

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
МОДУЛЬ = os.path.join(ROOT, "owner", "ambar-budget.mjs")
ДАННЫЕ = os.path.join(ROOT, "owner", "data.mjs")
СТИЛЬ = os.path.join(ROOT, "owner", "ambar-budget.css")
ЛИЦЕНЗИЯ = os.path.join(ROOT, "owner", "LUCIDE-LICENSE.txt")
# хеши файлов пакета: v9 (18 дек 2026) — цели TARGET его заплатки к пакету 17 дек; лицензия — пакета 17 дек.
# Модуль — v9 с одной правкой: fleetDismiss сперва убирает подложку, потом возвращает строку ошибки к низу формы
# (в v9 — наоборот: в общем «Автопарке» нижняя полоса формы есть только внутри подложки «Перенести машину?»,
# insertBefore бросает NotFoundError, «Отмена» и крестик окно не закрывают — так и на стенде пакета, qa.html).
МОДУЛЬ_ПАКЕТА = "ca8f0875b7b4fa26d990091bba832c8b34ece98d28756c14ce5f1f0299ea7c1a"
ПРАВКА_МОДУЛЯ = (" error.hidden=true;sheet.insertBefore(error,q('.rf-toolbar',sheet));\n cover.remove();\n",
                 " error.hidden=true;cover.remove();sheet.insertBefore(error,q('.rf-toolbar',sheet));\n")
# Слова про своих — одни на все экраны: «Команда» (владелец, 1 янв 2027: «не сотрудники не работники не персонал /
# команда»; сторож — tools/test_team_word.py). Здесь поимённо каждая подпись пакета и то, что стоит вместо неё;
# всё остальное в модуле — как в пакете.
СЛОВА_МОДУЛЯ = (
    ("I('search',19),'Найти сотрудника')", "I('search',19),'Поиск по команде')"),
    ("I('plus',17)+'Добавить','Добавить человека',", "I('plus',17)+'Добавить','Добавить в команду',"),
    ('aria-label="Поиск сотрудников"', 'aria-label="Поиск по команде"'),
    ("'Никого не нашли':'Пока нет сотрудников'", "'Никого не нашли':'В команде пока никого нет'"),
    ("' из '+staff.length:'Сотрудники';", "' из '+staff.length:'Команда';"),
    ("notify('Сотрудник убран из зарплат')", "notify('Убрано из зарплат')"),
    ('<h2 id="ab-sheet-title">Новый сотрудник</h2>', '<h2 id="ab-sheet-title">Новый в команде</h2>'),
    ('aria-label="Имя" placeholder="Имя сотрудника"', 'aria-label="Имя" placeholder="Введите имя"'),
    ("({pay:'Сотрудники',office:'Платежи',reserve:'Билдинги'})", "({pay:'Команда',office:'Платежи',reserve:'Билдинги'})"),
    ("ads:'Добавить рекламу',pay:'Добавить человека',", "ads:'Добавить рекламу',pay:'Добавить в команду',"),
    ("staff?'Имя сотрудника':'Введите название'", "staff?'Введите имя':'Введите название'"),
)
ХЕШИ = {МОДУЛЬ: "9f0b9318d20ed3a8e51f57d61f741485afed3a59ee99958ad035ee3599290019",
        ДАННЫЕ: "bb85ab4d7134c70934567cfb6e96f7089a180b97940d11789b4a95f0475ad291",
        СТИЛЬ: "dd30526a6967ddac113e51ba34bd7f80376cf0b2490018b7432b110eb870e175",
        ЛИЦЕНЗИЯ: "b495047bd93a9b06913511076f504daba17d5bbeb3e0650f3bb53a4220329c57"}
СЕГОДНЯ = ["2026-12-16"]
КУРС = 3.67                                     # наличный курс доллара, что тест дал книге
Р = [(o["name"], o["code"]) for o in OFFICES]   # районы — настоящие; в выводе — только код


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
        print(_коды(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}")))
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


async def _курс(): return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": КУРС}]}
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
fr._biz_day = lambda *a, **k: СЕГОДНЯ[0]
staff.SENIOR_OPERATORS = []
staff.operators = lambda: []
staff.operator_names = lambda: []
staff.all_drivers = lambda: []
staff.all_driver_names = lambda: []
staff.roster_rows = lambda: []
staff.AWAY.clear()
staff.sync_away = _молча

# ── Что кладёт тест ──────────────────────────────────────────────────────────
Н = [o["name"] for o in OFFICES]
СТАТЬИ = (  # ключ, имя, группа, план, период, первый платёж, окно, валюта, офис
    ("OF", "Аренда офис", "rent", 31000, 1, "2026-12-05", 0, "AED", True),
    ("B1", "Аренда " + Н[0], "rent", 120000, 12, "2027-01-05", 0, "AED", False),
    ("B2", "Аренда " + Н[1], "rent", 37500, 3, "2026-12-05", 0, "AED", False),
    ("B3", "Аренда " + Н[2], "rent", 15500, 12, "2026-12-03", 0, "AED", False),
    ("B4", "Аренда " + Н[3], "rent", 6500, 1, "2026-12-26", 0, "AED", False),
    ("RN", "Рент Nissan", "car", 7000, 1, "2026-12-23", 3, "AED", False),
    ("RT", "Рент Toyota", "car", 20000, 1, "2026-12-15", 0, "AED", False),
    ("BEN", "Бензин", "auto", 8000, 1, "", 0, "AED", False),
    ("PARK", "Парковка", "auto", 1000.4, 1, "", 0, "AED", False),
    ("GAR", "Гараж и ТО", "auto", 3000, 1, "", 0, "AED", False),
    ("PROD", "Продукты", "home", 4000, 1, "", 0, "AED", False),
    ("HOZ", "Хоз. нужды", "home", 1000.4, 1, "", 0, "AED", False),
    ("KOM", "Коммуналка", "home", 1450.75, 1, "", 0, "AED", False),
    ("SIMB", "Покупка", "sim", 500.5, 1, "", 0, "AED", False),
    ("SIMP", "Пополнение", "sim", 1000.5, 1, "", 0, "AED", False),
    ("TIC", "Билеты", "", 3000, 1, "", 0, "AED", False),
    ("VIS", "Визы", "", 2000, 1, "", 0, "AED", False),
    ("ADP", "Посты", "ads", 1000, 1, "2026-12-28", 0, "USD", False),
    ("ADI", "Интеграция бота", "ads", 5000, 1, "", 0, "AED", False))
ЛЮДИ = (  # имя, роль, район (индекс OFFICES или None), ставка, валюта, за что
    ("Тест Офис", "other", None, 10000, "AED", "month"),
    ("Тест Старший", "senior", None, 8000, "AED", "month"),
    ("Тест Оператор", "operator", None, 1500, "USD", "month"),
    ("Тест Водитель", "driver", 0, 3500, "AED", "month"),
    ("Тест Сменщик", "driver", 1, 150, "AED", "day"))
ПЛАН_ЛЮДЕЙ = {"Тест Офис": 10000, "Тест Старший": 8000, "Тест Оператор": 1500 * КУРС, "Тест Водитель": 3500,
              "Тест Сменщик": 150 * 31}
РАСХОДЫ = (  # день, ключ статьи ('' — без статьи), сумма, способ, комментарий
    ("2026-12-06", "B2", 37500, "cash", ""), ("2026-12-09", "OF", 31000, "cash", ""),
    ("2026-12-09", "BEN", 2500, "cash", ""), ("2026-12-10", "PROD", 1800, "cash", "Рынок"),
    ("2026-12-11", "PARK", 4.35, "cash", ""), ("2026-12-12", "HOZ", 700, "cash", ""),
    ("2026-12-12", "PROD", 2600, "crypto", ""), ("2026-12-13", "", 500, "cash", "Шарики к празднику"),
    ("2026-12-14", "ADI", 5000, "cash", ""), ("2026-12-14", "TIC", 1200.4, "cash", ""),
    ("2026-12-15", "GAR", 3500, "cash", "Колодки"), ("2026-12-15", "OF", 500, "cash", "Свет"))
ВЫПЛАТЫ = (  # день, кто, сумма, за месяц
    ("2026-12-10", "Тест Офис", 4000, "2026-12"), ("2026-12-12", "Тест Водитель", 3500, "2026-12"),
    ("2026-12-14", "Уехавший Тест", 900, "2026-12"), ("2026-12-15", "Тест Старший", 2000, "2026-11"))
ДЕПОЗИТ = ("2026-12-10", "RN", 1000)
# копилка декабря на платежи января (копим с той же даты месяцем раньше, поровну в день): офис — с 5 декабря
# 27 дней из 31 от 31 000; B1 — с 5 декабря 27 из 31 от 120 000; B4 — с 26 декабря 6 из 31 от 6 500
КОПИЛКА = {"OF": 31000 * 27 / 31, "B1": 120000 * 27 / 31, "B4": 6500 * 6 / 31}


def _hex(s):
    return s.encode("utf-8").hex()


def P(имя):
    return "p-" + _hex(имя)


_N = [0]


async def база():
    _N[0] += 1
    db._db = AsyncMongoMockClient()[f"bud_{_N[0]}"]
    await db.setting_set(cb.KEY, {"start_ts": int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp() * 1000),
                                  "open_aed": 0, "rate": 3.5})
    await fin_start.set_day("2026-12-08", "тест")
    await db.fin_month_set("2026-12", {"rp_open": 60000, "np_open": 42000, "safe_b_open": 4618, "budget_carried": True})
    for m in ("2026-07", "2026-08", "2026-09", "2026-10", "2026-11"):
        await db.fin_month_set(m, {"budget_carried": True})
    # заказ криптой сегодня — «Крипта сегодняшнего дня» в «Уже есть»
    await db._db.orders.insert_one({"order_id": "C1", "timestamp": "2026-12-16T11:00:00", "status": "delivered",
                                    "total": 300, "tip": 0, "office_id": OFFICES[0]["id"], "payment_method": "crypto",
                                    "paid": True})


async def засев(post):
    ид = {}
    for k, name, group, plan, period, nxt, span, cur, office in СТАТЬИ:
        r = await post("book/budget", {"month": "2026-12", "name": name, "plan": plan, "group": group, "cur": cur,
                                       "period": period, "next": nxt, "span": span, "note": "",
                                       "due": 10 if k == "KOM" else 0, **({"office": True} if office else {})})
        ид[k] = r.get("id")
    for k, name, plan, nxt in (("NOF", "Аренда офис", 30000, "2026-11-05"), ("NB1", "Аренда " + Н[0], 31250, "2026-11-15")):
        r = await post("book/budget", {"month": "2026-11", "name": name, "plan": plan, "group": "rent", "period": 1,
                                       "next": nxt, "span": 0, **({"office": True} if k == "NOF" else {})})
        ид[k] = r.get("id")
    r = await post("book/budget", {"month": "2026-09", "name": "Сентябрьская", "plan": 777, "group": ""})
    ид["SEP"] = r.get("id")
    for name, role, d, rate, cur, unit in ЛЮДИ:
        await post("book/pay/person", {"name": name, "role": role, "month": "2026-12",
                                       **({"district": OFFICES[d]["id"]} if d is not None else {})})
        for m in ("2026-11", "2026-12"):
            await post("book/pay/month", {"month": m, "name": name, "field": "unit", "value": unit})
            await post("book/pay/month", {"month": m, "name": name, "field": "rate", "value": rate, "cur": cur})
    for day, k, amt, pay_way, cmt in РАСХОДЫ:
        r = await post("book/entry", {"day": day, "book": "rp", "amount": amt, "line": ид.get(k, "") if k else "",
                                      "pay": pay_way, "comment": cmt, "force": True})
        ид.setdefault("E", []).append((r.get("id") or (r.get("entry") or {}).get("id"), day, k, amt, pay_way, cmt))
    d, k, amt = ДЕПОЗИТ
    r = await post("book/entry", {"day": d, "book": "rp", "amount": amt, "line": ид[k], "deposit": True, "pay": "cash",
                                  "comment": "", "force": True})
    ид["DEP"] = r.get("id") or (r.get("entry") or {}).get("id")
    for day, name, amt, m in ВЫПЛАТЫ:
        r = await post("book/pay/out", {"name": name, "amount": amt, "day": day, "pay": "cash", "month": m})
        ид.setdefault("PAY", {})[name] = r.get("id")
    return ид


async def с_клиентом(ход):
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

        async def книга(m):
            r = await cl.get("/api/owner/finance/book", params={"month": m}, headers=H)
            return await r.json()
        base = str(cl.make_url("")).rstrip("/")
        out = await ход(post, книга, base)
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
         ("const MONTHS_GEN = ", _const), ("const MONTHS_RU = ", _line),
         ("fbFmt", _fn), ("fbDayT", _fn), ("fbPayWayT", _fn), ("fbNormMonPrep", _fn), ("escS", _fn),
         ("fbWorkDm", _fn), ("fbWorkLastDay", _fn), ("fbWorkLbl", _fn),
         ("budMonth", _fn), ("budHex", _fn), ("budLineId", _fn), ("budPersonId", _fn), ("budVehId", _fn), ("budHash", _fn),
         ("budAddDays", _fn), ("budFit", _fn), ("budHow", _fn), ("budPayDesc", _fn), ("budIcon", _fn),
         ("budDeps", _fn), ("budDeposit", _fn), ("budBuild", _fn), ("budUse", _fn), ("budAbort", _fn),
         ("budWait", _fn), ("budLoad", _fn), ("budCan", _fn), ("budConflict", _fn), ("budNo", _fn),
         ("budSpan", _fn), ("budCall", _fn), ("budMutate", _fn), ("budMutateGo", _fn), ("budRun", _fn), ("budReceipt", _fn),
         ("budOnView", _fn), ("budLeave", _fn), ("budHost", _fn), ("accFinBud", _fn), ("budKbOut", _fn),
         ("budBack", _fn), ("budRepaint", _fn), ("budDayTick", _fn), ("budUnmount", _fn))

УЗЕЛ = r"""
import fs from 'node:fs';
import {prepareBudget} from '__DATA__';
const IN = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const BASE = IN.base || '';
globalThis.localStorage = {getItem(){ return null; }, setItem(){}};
let TODAY = IN.today;
function _dayIsoFor(){ return TODAY; }
function fbMonthNow(){ return TODAY.slice(0, 7); }
const FB = {months: {}, at: {}, month: TODAY.slice(0, 7), seq: 0, applied: 0};
const NET = []; let NETFAIL = null;
const ownerApi = {async ownerFetch(path, o = {}){
  const method = o.method || 'GET';
  const url = BASE + path + (o.params ? '?' + new URLSearchParams(o.params) : '');
  NET.push([method, path, o.body ? JSON.parse(JSON.stringify(o.body)) : null]);
  if(NETFAIL === 'before' && method !== 'GET'){ NETFAIL = null; throw new Error('нет связи'); }
  const r = await fetch(url, {method, headers: {'Content-Type': 'application/json', 'Authorization': 'tma 1'},
                              body: o.body ? JSON.stringify(o.body) : undefined});
  const j = await r.json().catch(() => null);
  if(NETFAIL && method !== 'GET'){ NETFAIL = null; throw new Error('связь оборвалась'); }
  if(!r.ok){ const e = new Error('owner api ' + r.status); e.status = r.status; e.payload = j; throw e; }
  return j;
}};
// как на странице: книга в память, книги следующих месяцев выбрасываются
function fbApply(b, seq){
  if(!b || !b.month) return;
  if(seq === undefined) seq = ++FB.seq;
  if(seq < FB.applied) return;
  FB.applied = seq; FB.months[b.month] = b; FB.at[b.month] = Date.now();
  for(const m of Object.keys(FB.months)) if(m > b.month) delete FB.months[m];
}
// как fbStale на странице: в памяти и не помечена «не та» (FB.at = 0) — из памяти
async function fbLoad(month, force){
  if(!force && FB.months[month] && FB.at[month] !== 0) return FB.months[month];
  const seq = ++FB.seq, b = await ownerApi.ownerFetch('/api/owner/finance/book', {params: {month}});
  fbApply(b, seq); return FB.months[month] || b;
}
const FB_RHIST = {h: null};
async function fbRentHistLoad(){
  const seq = FB.applied, have = FB_RHIST.h;
  if(have && have.rows && have.seq === seq) return have;
  try{ const d = await ownerApi.ownerFetch('/api/owner/finance/book/rent/history'); return FB_RHIST.h = {seq, rows: d.rows || []}; }
  catch(e){ return FB_RHIST.h = {seq, rows: null}; }
}
const TOASTS = []; function _toast(t){ TOASTS.push(t); }
function _meName(){ return 'Тест'; }
async function fbAskPay(){ return 'cash'; }
async function fbCrSend(path, body){ return ownerApi.ownerFetch(path, {method: 'POST', body}); }
const SHOTS = []; async function fbShotOpen(id, t){ SHOTS.push([id, t]); }
let ACC_VIEW = 'finbud', ACC_BACK = null, CLOSED = 0;
function accClose(){ CLOSED++; ACC_VIEW = null; }
const _fbKey = n => String(n || '').replace(/\s+/g, ' ').trim().toUpperCase();
const FB_PERSON_SUB = {};
// связка: оболочка и модуль — заглушки
const ELS = {}, TEXT = {};
function el(id){ return ELS[id] || (ELS[id] = {id, innerHTML: '', classList: {s: new Set(), add(...a){ a.forEach(x => this.s.add(x)); },
  remove(...a){ a.forEach(x => this.s.delete(x)); }, contains(x){ return this.s.has(x); }},
  ls: [], addEventListener(t, f){ this.ls.push([t, f]); }}); }
const document = {getElementById: id => (id === 'ab-budget' && !el('accMid').innerHTML.includes('id="ab-budget"')) ? null : el(id),
                  addEventListener(){}, documentElement: {classList: {s: new Set(), contains(x){ return this.s.has(x); }}}};
let BARS = 0; function cklBar(){ BARS++; }
el('accOv').classList.add('show');
function _setText(id, t){ TEXT[id] = t; }
function loadFail(s){ return '<fail ' + s + '>'; }
const MOD = {mounts: [], backs: 0, refreshes: 0, destroyed: 0, fail: false};
async function budMod(){
  if(MOD.fail) throw new Error('нет модуля');
  return {mountBudget(root, host){ MOD.mounts.push([root && root.id, host]);
    return {ready: Promise.resolve(true), back(){ MOD.backs++; }, refresh(){ MOD.refreshes++; }, destroy(){ MOD.destroyed++; }}; }};
}
/*КУСКИ*/
function prep(snap){
  try{ const p = prepareBudget(snap, snap.month); return {ok: true, sections: p.sections.map(s => [s.id, s.value]), totals: p.totals()}; }
  catch(e){ return {ok: false, err: String(e && e.message || e)}; }
}
async function raw(m){ const r = await fetch(BASE + '/api/owner/finance/book?month=' + m, {headers: {'Authorization': 'tma 1'}}); return r.json(); }
function fill(c){ const s = BUD.snap; return {...c, month: c.month || (s && s.month), version: c.version || (s && s.version)}; }
const R = [];
let last = null;
for(const st of IN.steps){
  try{
    if(st.op === 'today'){ TODAY = st.v; R.push(null); continue; }
    if(st.op === 'snap'){
      FB.month = st.month;
      if(st.fresh) delete FB.months[st.month];
      let snap = null, err = null;
      try{ snap = await budLoad(st.month); }catch(e){ err = String(e && e.message || e); }
      R.push({snap, err, prep: snap ? prep(snap) : null, book: st.book ? await raw(st.month) : null}); continue;
    }
    if(st.op === 'can'){ R.push(budCan(fill(st.cmd)) === true); continue; }
    if(st.op === 'mutate'){
      const c = st.same && last ? last : {...fill(st.cmd), requestId: 'rq-' + String(R.length).padStart(8, '0')};
      last = c; NET.length = 0; TOASTS.length = 0; NETFAIL = st.netfail || null;
      // автопарк — как модуль (write): пакет проверяется по снимку модуля до записи (checkVehicleChanges), ответ — после
      let pre = null, verify = null, post = null;
      if(st.fleet){ try{ verify = prepareBudget(BUD.snap, BUD.snap.month).checkVehicleChanges(c.changes); }catch(e){ pre = String(e && e.message || e); } }
      let res = null, err = null;
      try{ res = await budMutate(c); }catch(e){ err = {code: e.code || null, status: e.status || null, local: !!e.local, msg: String(e && e.message || e)}; }
      if(st.fleet && res && verify){ try{ verify(prepareBudget(res.snapshot, res.snapshot.month)); post = true; }catch(e){ post = String(e && e.message || e); } }
      R.push({ok: !err, err, createdId: res && res.createdId, unchanged: res && res.unchanged, was: c.version,
              snap: res && res.snapshot, prep: res ? prep(res.snapshot) : null, net: NET.map(x => [x[0], x[1], x[2]]),
              toasts: TOASTS.slice(), pend: BUD.pend, book: st.book ? await raw(st.book) : null, rid: c.requestId,
              fleet: st.fleet ? [pre, post] : null});
      continue;
    }
    // запись с другого экрана (например, «РП−»): мимо страницы, книга в её памяти остаётся прежней
    if(st.op === 'post'){
      const r = await fetch(BASE + '/api/owner/finance/' + st.path, {method: 'POST', headers: {'Content-Type': 'application/json',
        'Authorization': 'tma 1'}, body: JSON.stringify({...st.body, as: 'Тест'})});
      await r.text().catch(() => '');           // тело дочитать: иначе соединение висит и node не выходит ~30 с
      R.push({status: r.status}); continue;
    }
    if(st.op === 'receipt'){
      let err = null;
      try{ await budReceipt(st.q); }catch(e){ err = String(e.message || e); }
      R.push({err, shots: SHOTS.slice()}); continue;
    }
    if(st.op === 'glue'){ R.push(await glue()); continue; }
    R.push({crash: 'нет шага ' + st.op});
  }catch(e){ R.push({crash: String(e && e.stack || e).slice(0, 600)}); }
}
async function glue(){
  const G = {};
  // вход: модуль на месте середины, класс раздела, шапка оболочки
  ACC_VIEW = 'finbud'; await accFinBud();
  G.mount = [MOD.mounts.length, MOD.mounts[0] && MOD.mounts[0][0], el('accOv').classList.contains('bud'),
             el('accMid').innerHTML, TEXT.accTitle, !!BUD.api];
  const host = MOD.mounts[0] && MOD.mounts[0][1];
  G.host = host ? [typeof host.load, typeof host.mutate, typeof host.can, typeof host.receipt, typeof host.leave,
                   typeof host.onView, typeof host.subscribe, typeof host.onError, host.month, host.layout] : null;
  FB.month = '2027-01'; G.capped = host ? host.month : null; FB.month = '2026-11'; G.past = host ? host.month : null;
  FB.month = '2026-12';
  G.can_strict = host ? [host.can({kind: 'history', month: '2026-12'}) === true || host.can({kind: 'history', month: '2026-12'}) === false] : null;
  // поле модуля потеряло фокус: через 160 мс (сторож клавиатуры снимает kb за 80) — высота таббара заново;
  // фокус перешёл в соседнее поле (kb стоит) — нет
  const fo = el('ab-budget').ls.filter(x => x[0] === 'focusout').map(x => x[1]), kbs = document.documentElement.classList.s;
  const wait = ms => new Promise(r => setTimeout(r, ms));
  BARS = 0; kbs.clear(); fo.forEach(f => f({})); await wait(100); const k1 = BARS; await wait(150); const k2 = BARS;
  BARS = 0; kbs.add('kb'); fo.forEach(f => f({})); await wait(250); const k3 = BARS; kbs.clear();
  G.kb = [fo.length, k1, k2, k3];
  // назад: ровно один шаг модуля и только в разделе «Бюджет»
  const b1 = budBack(); ACC_VIEW = 'finsafe'; const b2 = budBack(); ACC_VIEW = 'finbud';
  G.back = [b1, b2, MOD.backs];
  // перерисовка: та же книга — ничего, новая — одно перечитывание
  BUD.snap = {month: '2026-12'}; BUD.used = {x: 1}; FB.months['2026-12'] = BUD.used;
  budRepaint(); const r1 = MOD.refreshes;
  FB.months['2026-12'] = {x: 2}; budRepaint();
  G.repaint = [r1, MOD.refreshes];
  // новые сутки
  MOD.refreshes = 0; BUD.today = TODAY; budDayTick(); const t1 = MOD.refreshes;
  TODAY = '2026-12-17'; budDayTick(); G.tick = [t1, MOD.refreshes, BUD.today]; TODAY = IN.today;
  // вид и месяц модуля — общий месяц финансов, будущий — нет
  FB.month = '2026-12'; budOnView({month: '2026-11', layout: 'tiles'}); G.view = [FB.month, BUD.layout];
  budOnView({month: '2027-02', layout: 'list'}); G.view.push(FB.month, BUD.layout);
  // назад с главной — «Финансы»
  CLOSED = 0; budLeave({month: '2026-10', layout: 'list'}); G.leave = [CLOSED, FB.month]; ACC_VIEW = 'finbud';
  // уход
  const d0 = MOD.destroyed, s0 = BUD.seq; budUnmount();
  G.unmount = [MOD.destroyed - d0, BUD.api, BUD.seq - s0, BUD.refresh];
  // модуль не загрузился — экран «Не удалось загрузить» с повтором
  MOD.fail = true; el('accMid').innerHTML = ''; await accFinBud(); G.fail = el('accMid').innerHTML; MOD.fail = false;
  return G;
}
// ответ — и выйти (после записи в трубу целиком): незакрытые соединения и таймеры не держат прогон
process.stdout.write(JSON.stringify(R) + '\n', () => process.exit(0));
"""


def узел_код(src):
    куски, нет = [], []
    for имя, f in КУСКИ:
        кусок = f(src, имя)
        if not кусок:
            нет.append(имя)
        куски.append(кусок or "")
    if нет:
        return None, нет
    return (УЗЕЛ.replace("__DATA__", pathlib.Path(ДАННЫЕ).resolve().as_uri())
            .replace("/*КУСКИ*/", "\n".join(куски))), None


async def узел(src, base, шаги, today=None):
    код, нет = узел_код(src)
    if нет:
        return {"нет": нет}
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "t.mjs"), "w", encoding="utf-8") as f:
            f.write(код)
        with open(os.path.join(tmp, "in.json"), "w", encoding="utf-8") as f:
            json.dump({"base": base, "today": today or СЕГОДНЯ[0], "steps": шаги}, f, ensure_ascii=False)
        p = await asyncio.create_subprocess_exec("node", os.path.join(tmp, "t.mjs"), os.path.join(tmp, "in.json"),
                                                 stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        out, err = await asyncio.wait_for(p.communicate(), 120)
    if p.returncode:
        return {"упал": err.decode()[-600:]}
    return {"R": json.loads(out)}


# ── Сценарии ─────────────────────────────────────────────────────────────────
def L(ид, k):
    return "l-" + ид[k]


async def сценарий_снимок(src):
    async def ход(post, книга, base):
        ид = await засев(post)
        у = await узел(src, base, [{"op": "snap", "month": "2026-12", "book": True},
                                   {"op": "snap", "month": "2026-11", "book": True},
                                   {"op": "snap", "month": "2026-10"}, {"op": "snap", "month": "2026-08"}])
        hist = None
        return {"ид": ид, "у": у, "hist": hist}
    return await с_клиентом(ход)


async def сценарий_права(src, ид_снимка=None):
    async def ход(post, книга, base):
        ид = await засев(post)
        dec = [{"op": "snap", "month": "2026-12"}]
        sal = [e for e in ид["E"] if e[2] == ""]               # расход без статьи — «Вне плана»
        шаги = dec + [
            {"op": "can", "cmd": {"kind": "history"}},
            {"op": "can", "cmd": {"kind": "create", "group": "single"}},
            {"op": "can", "cmd": {"kind": "create", "group": "pay"}},
            {"op": "can", "cmd": {"kind": "create", "group": "reserve"}},
            {"op": "can", "cmd": {"kind": "edit", "id": "outside"}},
            {"op": "can", "cmd": {"kind": "edit", "id": P("Уехавший Тест")}},
            {"op": "can", "cmd": {"kind": "edit", "id": P("Тест Офис")}},
            {"op": "can", "cmd": {"kind": "edit", "id": L(ид, "B1")}},
            {"op": "can", "cmd": {"kind": "reorder", "id": P("Тест Офис")}},
            {"op": "can", "cmd": {"kind": "reorder", "id": L(ид, "BEN")}},
            {"op": "can", "cmd": {"kind": "remove", "id": P("Уехавший Тест")}},
            {"op": "can", "cmd": {"kind": "removeExpense", "id": "outside", "opId": sal[0][0]}},
            {"op": "can", "cmd": {"kind": "removeExpense", "id": P("Тест Офис"), "opId": ид["PAY"]["Тест Офис"]}},
            {"op": "can", "cmd": {"kind": "receipt", "id": "outside", "opId": sal[0][0]}},
            {"op": "can", "cmd": {"kind": "addDeposit", "id": L(ид, "RT")}},
            {"op": "can", "cmd": {"kind": "addDeposit", "id": L(ид, "BEN")}},
            {"op": "can", "cmd": {"kind": "addDeposit", "id": L(ид, "OF")}},
            {"op": "can", "cmd": {"kind": "copy", "source": "default"}},
            {"op": "can", "cmd": {"kind": "rate", "month": "2026-11"}},
            {"op": "snap", "month": "2026-11"},
            {"op": "can", "cmd": {"kind": "addDeposit", "id": L(ид, "NB1")}},
            {"op": "snap", "month": "2026-08"},
            {"op": "can", "cmd": {"kind": "copy", "source": "default"}},
            {"op": "can", "cmd": {"kind": "copy", "source": "previous"}},
            {"op": "snap", "month": "2026-10"},
            {"op": "can", "cmd": {"kind": "copy", "source": "previous"}},
            {"op": "receipt", "q": {"month": "2026-12", "id": "outside", "opId": sal[0][0]}}]
        return {"ид": ид, "у": await узел(src, base, шаги)}
    return await с_клиентом(ход)


async def сценарий_команды(src):
    async def ход(post, книга, base):
        ид = await засев(post)
        out_e = [e for e in ид["E"] if e[2] == ""][0]
        шаги = [
            {"op": "snap", "month": "2026-12"},
            # 1–4 новые строки
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "create", "group": "single",
                                                         "values": {"title": "Курсы", "amount": 2500, "currency": "AED"}}},
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "create", "group": "office", "values": {
                "title": "Аренда " + Н[4], "amount": 8000, "currency": "AED", "interval": 3, "date": "2026-12-27", "note": ""}}},
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "create", "group": "rent", "values": {
                "title": "Рент Kia", "amount": 6000, "currency": "AED", "interval": 1, "date": "2026-12-20",
                "end": "2026-12-22", "note": "по чётным"}}},
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "create", "group": "pay", "values": {
                "title": "Тест Новый", "amount": 4200, "currency": "AED", "role": 3, "districtCode": OFFICES[2]["code"]}}},
            # 5–7 правки
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "edit", "id": L(ид, "BEN"), "values": {
                "amount": 9000, "currency": "AED", "interval": 1, "date": None, "note": ""}}},
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "edit", "id": L(ид, "B2"), "values": {
                "amount": 37500, "currency": "AED", "interval": 3, "date": "2027-03-05", "note": "ключи у охраны"}}},
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "edit", "id": L(ид, "KOM"), "values": {
                "amount": 1451, "currency": "AED", "interval": 1, "date": None, "note": "счётчик"}}},
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "edit", "id": L(ид, "RN"), "values": {
                "amount": 7000, "currency": "AED", "interval": 1, "date": "2026-12-23", "end": "2026-12-26", "note": "Nissan"}}},
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "edit", "id": P("Тест Старший"), "values": {
                "amount": 8500, "currency": "AED"}}},
            # 10–12 убрать
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "remove", "id": L(ид, "VIS")}},
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "remove", "id": P("Тест Новый")}},
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "removeExpense", "id": "outside", "opId": out_e[0]}},
            # 13 порядок
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "reorder", "id": P("Тест Сменщик"),
                                                         "targetId": P("Тест Водитель")}},
            # 14–15 норма
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "rate", "manual": 15000}},
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "rate", "manual": None}},
            # 16–18 депозит
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "addDeposit", "id": L(ид, "RT"), "value": 2000}},
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "returnDeposit", "id": L(ид, "RN")}},
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "loseDeposit", "id": L(ид, "RT")}},
            # 19 версия не та
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "create", "group": "single", "version": "старая",
                                                         "values": {"title": "Не та версия", "amount": 1, "currency": "AED"}}},
            # 20–21 ответа не было, а запись прошла — повтор той же команды не пишет второй раз
            {"op": "mutate", "netfail": "after", "cmd": {"kind": "create", "group": "single",
                                                         "values": {"title": "Связь", "amount": 300, "currency": "AED"}}},
            {"op": "mutate", "same": True, "book": "2026-12", "cmd": {}},
            # 22–23 связь оборвалась до записи — повтор пишет, один раз
            {"op": "mutate", "netfail": "before", "cmd": {"kind": "create", "group": "single",
                                                          "values": {"title": "Связь два", "amount": 400, "currency": "AED"}}},
            {"op": "mutate", "same": True, "book": "2026-12", "cmd": {}},
            # 24 длинное название
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "create", "group": "single",
                                                         "values": {"title": "Ж" * 41, "amount": 5, "currency": "AED"}}},
            # 25–28 пустые месяцы
            {"op": "snap", "month": "2026-08"},
            {"op": "mutate", "book": "2026-08", "cmd": {"kind": "copy", "source": "default"}},
            {"op": "snap", "month": "2026-10"},
            {"op": "mutate", "book": "2026-10", "cmd": {"kind": "copy", "source": "previous"}}]
        return {"ид": ид, "у": await узел(src, base, шаги)}
    return await с_клиентом(ход)


# Машины общего списка (выдуманные): ключ, модель, номер, рент (название статьи), свой id — у машины, заведённой
# из записи водителя, id — «car_» и номер, бывает кириллицей
МАШИНЫ = (("A", "Nissan Sunny", "T 501", "Рент Nissan", None), ("B", "Toyota Yaris", "T 502", "Рент Toyota", None),
          ("C", "Kia Pegas", "T 503", "", None), ("D", "Hyundai Accent", "Ж 777", "", "car_Ж777"),
          ("E", "Mitsubishi Attrage", "", "Рент Старый", None), ("F", "", "T 506", "", None))


def vid(cid):
    """id машины для модуля — как budVehId страницы: латиница, цифры, _ и - как есть, иначе «x» и байты."""
    return "v-" + (cid if re.fullmatch(r"[\w-]+", cid, re.ASCII) else "x" + _hex(cid))


async def _сырой(base, method, path, body):
    async with aiohttp.ClientSession() as ses:
        async with ses.request(method, base + "/api/owner/finance/" + path, json={**body, "as": "Тест"},
                               headers={"Authorization": "tma 1"}) as r:
            try:
                j = await r.json()
            except Exception:                    # noqa: BLE001
                j = {}
            return r.status, j.get("error")


async def _рент(cid):
    return str(next((c.get("rent") or "" for c in await db.cars_all() if str(c.get("_id")) == cid), "нет машины"))


async def сценарий_автопарк(src):
    async def ход(post, книга, base):
        ид = await засев(post)
        r = await post("book/budget", {"month": "2026-12", "name": "Рент Kia", "plan": 6000, "group": "car", "period": 1,
                                       "next": "2026-12-20", "span": 0, "note": ""})
        ид["KIA"] = r.get("id")
        М = {}
        for k, model, plate, rent, own in МАШИНЫ:
            if own:
                await db._db.cars.insert_one({"_id": own, "model": model, "color": "", "plate": plate, "driver": "", "rent": ""})
                cid = own
            else:
                cid = await db.car_add(model, "белый", plate)
            if rent:
                await db.car_set_rent(cid, rent, "Тест")
            М[k] = cid
        # вышел на работу 15 декабря — подпись «с 15.12», 17 дней из 31
        await post("book/pay/person", {"name": "Тест Приехал", "role": "operator", "month": "2026-12"})
        await post("book/pay/month", {"month": "2026-12", "name": "Тест Приехал", "field": "rate", "value": 3100, "cur": "AED"})
        await post("book/pay/work", {"name": "Тест Приехал", "action": "start", "day": "2026-12-15", "month": "2026-12"})

        def V(k):
            return vid(М[k])

        def ch(k, a, b):
            return {"id": V(k), "from": L(ид, a) if a else None, "to": L(ид, b) if b else None}
        шаги = [
            {"op": "snap", "month": "2026-12", "book": True},                                              # 0
            {"op": "snap", "month": "2026-11"},                                                            # 1
            {"op": "snap", "month": "2026-12"},                                                            # 2
            {"op": "can", "cmd": {"kind": "assignVehicles"}},                                              # 3
            {"op": "mutate", "fleet": True, "book": "2026-12",
             "cmd": {"kind": "assignVehicles", "changes": [ch("C", None, "RN")]}},                         # 4
            {"op": "mutate", "fleet": True, "book": "2026-12",
             "cmd": {"kind": "assignVehicles", "changes": [ch("A", "RN", "RT"), ch("B", "RT", None)]}},   # 5
            {"op": "post", "path": "book/car/rent", "body": {"month": "2026-12", "car": М["C"], "rent": ""}},  # 6
            {"op": "mutate", "fleet": True, "book": "2026-12",
             "cmd": {"kind": "assignVehicles", "changes": [ch("C", "RN", "RT")]}},                         # 7
            {"op": "snap", "month": "2026-12"},                                                            # 8
            {"op": "mutate", "fleet": True, "netfail": "after",
             "cmd": {"kind": "assignVehicles", "changes": [ch("D", None, "RT")]}},                         # 9
            {"op": "mutate", "fleet": True, "same": True, "book": "2026-12", "cmd": {}},                   # 10
            {"op": "mutate", "fleet": True, "netfail": "before",
             "cmd": {"kind": "assignVehicles", "changes": [ch("E", None, "RN")]}},                         # 11
            {"op": "mutate", "fleet": True, "same": True, "book": "2026-12", "cmd": {}},                   # 12
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "remove", "id": L(ид, "RT")}},            # 13
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "remove", "id": L(ид, "KIA")}},           # 14
            # прошлый месяц после всех перестановок машин — перечитан с сервера
            {"op": "snap", "month": "2026-11", "fresh": True},                                             # 15
            {"op": "snap", "month": "2026-12"},                                                            # 16
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "create", "group": "pay", "values": {
                "title": "Тест Ноль", "amount": 0, "currency": "AED", "role": 0}}},                       # 17
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "edit", "id": P("Тест Офис"), "values": {
                "amount": 0, "currency": "AED"}}},                                                         # 18
            {"op": "mutate", "book": "2026-12", "cmd": {"kind": "edit", "id": P("Тест Старший"), "values": {
                "amount": 2500, "currency": "$"}}},                                                        # 19
            {"op": "today", "v": "2027-01-01"},                                                            # 20
            {"op": "can", "cmd": {"kind": "assignVehicles"}},                                              # 21
            {"op": "today", "v": СЕГОДНЯ[0]}]                                                              # 22
        у = await узел(src, base, шаги)
        после = {k: await _рент(М[k]) for k in М}
        Д = {}
        if "R" in у and len(у["R"]) == len(шаги):
            rid4 = у["R"][4].get("rid") or ""
            Д["ноябрь"] = await _сырой(base, "POST", "book/car/assign", {
                "month": "2026-11", "request_id": "rq-direct-0001", "changes": [{"car": М["C"], "from": None, "to": ид["RN"]}]})
            Д["чужой id"] = await _сырой(base, "POST", "book/car/assign", {
                "month": "2026-12", "request_id": rid4, "changes": [{"car": М["B"], "from": None, "to": ид["RN"]}]})
            Д["короткий id"] = await _сырой(base, "POST", "book/car/assign", {
                "month": "2026-12", "request_id": "rq1", "changes": [{"car": М["B"], "from": None, "to": ид["RN"]}]})
            Д["пакет"] = (*await _сырой(base, "POST", "book/car/assign", {
                "month": "2026-12", "request_id": "rq-direct-0002",
                "changes": [{"car": М["C"], "from": None, "to": ид["RN"]}, {"car": М["B"], "from": ид["RN"], "to": None}]}),
                await _рент(М["C"]), await _рент(М["B"]))
            Д["убрать"] = (*await _сырой(base, "DELETE", "book/budget", {"id": ид["RT"]}),
                           "Рент Toyota" in _lines(await книга("2026-12")))
            # гонка: пока пакет писался, вторую машину переставили на другом экране — пакет назад целиком
            было, n = getattr(db, "car_set_rent_if", None), [0]

            async def гонка(cid, expect, rent, by=""):
                n[0] += 1
                if n[0] == 2:
                    await db.car_set_rent(cid, "Рент Nissan", "другой экран")
                return await было(cid, expect, rent, by)
            if было is None:                      # прежний сервер: записи «если машина там, где была» нет
                Д["гонка"] = ("нет db.car_set_rent_if",)
            else:
                db.car_set_rent_if = гонка
                try:
                    Д["гонка"] = (*await _сырой(base, "POST", "book/car/assign", {
                        "month": "2026-12", "request_id": "rq-direct-0003",
                        "changes": [{"car": М["C"], "from": None, "to": ид["RN"]}, {"car": М["B"], "from": None, "to": ид["RT"]}]}),
                        await _рент(М["C"]), await _рент(М["B"]))
                finally:
                    db.car_set_rent_if = было
            лог = await db._db.car_rent_log.find({}).to_list(100)
            Д["журнал"] = sorted((x["_id"] == у["R"][9].get("rid"), len(x.get("changes") or [])) for x in лог)
            Д["журнал D"] = [[(c["car"] == М["D"], c["from_line"], c["to_line"], c["from"], c["to"]) for c in x["changes"]]
                             for x in лог if x["_id"] == у["R"][9].get("rid")]
            # автопарк не прочитан (база машин не ответила) — у модуля «Нет данных об автопарке», а не «Автопарк пуст»
            всё = db.cars_all

            async def нет():
                raise RuntimeError("машины не прочитаны")
            db.cars_all = нет
            try:
                Д["без машин"] = await узел(src, base, [{"op": "snap", "month": "2026-12", "book": True}])
            finally:
                db.cars_all = всё
        return {"ид": ид, "машины": М, "у": у, "после": после, "прямо": Д}
    return await с_клиентом(ход)


async def сценарий_связка(src):
    return {"у": await узел(src, "", [{"op": "glue"}])}


async def раздача():
    app = web.Application()
    app.router.add_get("/{path:.*}", A.handle_static)
    out = {}
    async with TestClient(TestServer(app)) as cl:
        for p in ("/owner/ambar-budget.mjs", "/owner/data.mjs", "/owner/ambar-budget.css", "/owner/LUCIDE-LICENSE.txt",
                  "/owner/qa.html", "/owner/sample.mjs", "/owner/verify.mjs", "/owner/OTHER.txt"):
            r = await cl.get(p)
            out[p] = (r.status, (r.headers.get("Content-Type") or "").split(";")[0], r.headers.get("Cache-Control"),
                      hashlib.sha256(await r.read()).hexdigest() if r.status == 200 else "")
    return out


async def сценарии(src):
    return {"снимок": await сценарий_снимок(src), "права": await сценарий_права(src),
            "команды": await сценарий_команды(src), "связка": await сценарий_связка(src), "раздача": await раздача(),
            "автопарк": await сценарий_автопарк(src)}


# ── Проверки ─────────────────────────────────────────────────────────────────
def _row(snap, rid):
    return next((r for r in (snap or {}).get("rows") or [] if r["id"] == rid), None)


def _lines(book):
    return {l["name"]: l for l in ((book or {}).get("budget") or {}).get("lines") or []}


def _people(book):
    return [p["name"] for p in (((book or {}).get("budget") or {}).get("salary") or {}).get("people") or []]


def _entries(book):
    return [e for d in (book or {}).get("days") or [] for e in d.get("expenses") or []]


def _incomes(book):
    return [e for d in (book or {}).get("days") or [] for e in d.get("ins") or d.get("incomes") or []]


def проверки_снимка(Ф):
    раздел("── А. Снимок декабря (новое правило) ──")
    С = Ф["снимок"]
    у = С["у"]
    if "R" not in у:
        eq("переходник нашёлся и исполнился", у, "R")
        return
    eq("засев — без отказов ручек", С["отказы"], [])
    ид = С["ид"]
    dec, nov, oct_, aug = у["R"]
    eq("снимок декабря собран", dec.get("err"), None)
    s, p, b = dec.get("snap") or {}, dec.get("prep") or {}, dec.get("book") or {}
    eq("проверка пакета (prepareBudget) проходит", p.get("ok"), True)
    if not s or not p.get("ok"):
        eq("ошибка проверки", p.get("err"), None)
        return
    bu = b["budget"]
    # второй счёт: «Потрачено» — всё, что тест положил из РП, кроме внесённого депозита; каждая операция — своим
    # числом до целого, половина вверх (как fbFmt на «РП−»)
    потрачено = sum(цел(e[2]) for e in РАСХОДЫ) + sum(цел(v[2]) for v in ВЫПЛАТЫ)
    eq("«Потрачено» — положенное тестом (без депозита), каждая операция своим числом до целого",
       s["totals"]["paid"], потрачено)
    eq("«Осталось» — число книги целым, «План» — «Осталось» и «Потрачено» вместе",
       (s["totals"]["left"], s["totals"]["plan"]), (цел(bu["left"]), цел(bu["left"]) + потрачено))
    eq("«План» — от плана книги меньше чем на дирхам", abs(s["totals"]["plan"] - bu["total"]) < 1, True)
    eq("сумма модуля — та же, что у пакета", p["totals"], s["totals"])
    # разделы модуля = «Осталось» по разделам прежней страницы (left_by сервера)
    ключи = {"salary": "pay", "rent": "office", "save": "reserve", "auto": "car", "home": "home", "sim": "sim",
             "ads": "ads", "off": "outside"}
    ждём = {}
    for x in bu.get("left_by") or []:
        k = x["k"]
        ждём[ключи.get(k) or ("l-" + k[3:] if k.startswith("ln:") else k)] = x["v"]
    дали = {k: v for k, v in p["sections"] if v}
    eq("разделы — те же числа, что «Осталось» по разделам (без нулевых)", дали, {k: v for k, v in ждём.items() if v})
    eq("разделы в сумме — «Осталось»", sum(v for _, v in p["sections"]), s["totals"]["left"])
    # строки
    rows = s["rows"]
    eq("строк: 5 человек фонда, выплата вне фонда, 20 статей, «Вне плана»",
       (sum(r["group"] == "pay" and r.get("active") is not False for r in rows),
        sum(r.get("active") is False for r in rows), sum(r["id"].startswith("l-") for r in rows),
        sum(r["id"] == "outside" for r in rows)), (5, 1, 20, 1))
    eq("люди фонда — оклад месяца (второй счёт)",
       {r["title"]: r["planned"] for r in rows if r["group"] == "pay" and r.get("active") is not False},
       {k.split(" · ")[0]: round(v) for k, v in ПЛАН_ЛЮДЕЙ.items()})
    op_ = _row(s, P("Тест Оператор")) or {}
    eq("оклад в долларах — «$», ставка и в дирхамах", (op_.get("amount"), op_.get("currency"), op_.get("amountAED")),
       (1500, "$", round(1500 * КУРС)))
    см = _row(s, P("Тест Сменщик")) or {}
    eq("оклад в день — ставка, дней месяца, «в день»", (см.get("amount"), см.get("workedDays"), см.get("note")),
       (150, 31, "в день"))
    дистр = [d["code"] for d in s["districts"]]
    eq("районы — по порядку config_offices, водитель — своим районом",
       (дистр, дистр[(_row(s, P("Тест Водитель")) or {}).get("district", -1)],
        дистр[(_row(s, P("Тест Сменщик")) or {}).get("district", -1)]),
       ([o["code"] for o in OFFICES], OFFICES[0]["code"], OFFICES[1]["code"]))
    вне = _row(s, P("Уехавший Тест")) or {}
    eq("выплата тому, кого нет в фонде, — строка вне фонда с этой выплатой",
       (вне.get("active"), вне.get("planned"), [(o["date"], o["value"], o["desc"]) for o in вне.get("ops") or []]),
       (False, 0, [("2026-12-14", 900, "Зарплата")]))
    ст = _row(s, P("Тест Старший")) or {}
    eq("выплата за прошлый месяц — «Зарплата за ноябрь»", [(o["value"], o["desc"]) for o in ст.get("ops") or []],
       [(2000, "Зарплата за ноябрь")])
    # операции: каждый положенный расход — один раз, своим id, под своей строкой; депозит — нигде
    где = {o["id"]: r["id"] for r in rows for o in r["ops"]}
    eq("операция на каждый расход — под своей статьёй, без статьи — «Вне плана»",
       {e[0]: где.get(e[0]) for e in ид["E"]},
       {e[0]: (L(ид, e[2]) if e[2] else "outside") for e in ид["E"]})
    eq("внесённый депозит — не расход, операции нет", ид["DEP"] in где, False)
    eq("операции — целыми, в сумме строки — её «Потрачено»",
       all(isinstance(o["value"], int) for r in rows for o in r["ops"]), True)
    ops = {o["id"]: o for r in rows for o in r["ops"]}
    eq("сумма операции — как положили, до целого (4,35 → 4, 1 200,4 → 1 200), день — день расхода",
       sorted((ops[e[0]]["value"], ops[e[0]]["date"]) for e in ид["E"] if e[0] in ops),
       sorted((цел(e[3]), e[1]) for e in ид["E"]))
    eq("чем платили и комментарий",
       sorted((ops[e[0]]["how"], ops[e[0]]["desc"]) for e in ид["E"] if e[2] in ("PROD", "GAR", "")),
       sorted([("Криптой", ""), ("Наличными", "Колодки"), ("Наличными", "Рынок"), ("Наличными", "Шарики к празднику")]))
    # здания
    of, b1, b2, b3, b4 = (_row(s, L(ид, k)) or {} for k in ("OF", "B1", "B2", "B3", "B4"))
    eq("офис — «Офис» без кода, здания — код района",
       (of.get("title"), of.get("code"), b1.get("code"), b2.get("code"), b3.get("code"), b4.get("code")),
       ("Офис", None, OFFICES[0]["code"], OFFICES[1]["code"], OFFICES[2]["code"], OFFICES[3]["code"]))
    eq("офис: следующий платёж 5 января, платёж месяца 5 декабря, копим с 5 декабря",
       (of.get("date"), of.get("dueDate"), of.get("since")), ("2027-01-05", "2026-12-05", "2026-12-05"))
    eq("B3: платёж 3 декабря не отмечен — платёж месяца им и следующий через год",
       (b3.get("date"), b3.get("dueDate"), b3.get("interval")), ("2027-12-03", "2026-12-03", 12))
    eq("B1: платежа в декабре нет — без платежа месяца, раз в 12 месяцев, в месяц — 10 000",
       (b1.get("date"), b1.get("dueDate"), b1.get("interval"), b1.get("monthlyAED"), b1.get("planned")),
       ("2027-01-05", None, 12, 10000, 0))
    eq("копилка на январь — в плане (второй счёт: дни окна в декабре)",
       {k: (_row(s, L(ид, k)) or {}).get("reserve") for k in КОПИЛКА},
       {k: round(v) for k, v in КОПИЛКА.items()})
    eq("B4: копим на 26 января", b4.get("saveBy"), "2027-01-26")
    rn, rt = _row(s, L(ид, "RN")) or {}, _row(s, L(ид, "RT")) or {}
    eq("рент: 23 декабря с окном до 26-го и депозит 1 000 с 10 декабря",
       (rn.get("date"), rn.get("end"), rn.get("deposit")), ("2026-12-23", "2026-12-26", {"value": 1000, "since": "2026-12-10"}))
    eq("рент: платёж 15 декабря не отмечен — дата его окна, а не январская", rt.get("date"), "2026-12-15")
    ad = _row(s, L(ид, "ADP")) or {}
    eq("реклама в долларах — «$», в дирхамах по курсу книги", (ad.get("amount"), ad.get("currency"), ad.get("amountAED"),
                                                              ad.get("planned")), (1000, "$", round(1000 * КУРС), round(1000 * КУРС)))
    kom = _row(s, L(ид, "KOM")) or {}
    eq("план с филсами — целым (1 450,75 → 1 451)", kom.get("planned"), 1451)
    sb, sp = _row(s, L(ид, "SIMB")) or {}, _row(s, L(ид, "SIMP")) or {}
    eq("Sim: 500,5 и 1 000,5 — 501 и 1 000, раздел — 1 501, как у сервера",
       (sb.get("planned"), sp.get("planned"), dict(p["sections"]).get("sim")), (501, 1000, 1501))
    по_имени, кривые = {n: k for k, n, *_ in СТАТЬИ}, []
    for l in bu["lines"]:
        k = по_имени.get(l["name"])
        r = (_row(s, L(ид, k)) or {}) if k else None
        if r is not None and abs(r.get("planned", 0) + (r.get("reserve") or 0) - (l["plan_m"] + (l.get("save") or 0))) >= 1:
            кривые.append(k)
    eq("строки статей: «План» (с копилкой) — план книги, от него меньше чем на дирхам", кривые, [])
    eq("офис оплачен сверх платежа на 500 — план 31 000, копилка 27 000, «Аренда офисов» без него, «На аренду» меньше на 500",
       (of.get("planned"), of.get("reserve"), [(o["date"], o["value"], o["desc"]) for o in of.get("ops") or []][-1:]),
       (31000, 27000, [("2026-12-15", 500, "Свет")]))
    nd = bu["need"]
    eq("норма — расчёт книги, руками — нет, дней до конца месяца, курс",
       (s["auto"], s["manual"], s["days"], s["fx"], s["legacy"]), (round(bu["norm_auto"]), None, 16, КУРС, False))
    eq("«Уже есть»: наличные и крипта РП, крипта сегодняшнего дня — с минусом",
       [(f["label"], f["value"]) for f in s["funds"]],
       [("В РП · наличными", round(nd["rp"])), ("В РП · криптой", round(nd["rp_cr"])),
        ("Крипта сегодняшнего дня", -300)])
    eq("«История» аренды — оплаты зданий с кодами, свежие сверху",
       [(h["title"], h.get("code"), h["op"]["date"], h["op"]["value"]) for h in s["history"]],
       [("Офис", None, "2026-12-15", 500), ("Офис", None, "2026-12-09", 31000),
        (Н[1] or "Аренда", OFFICES[1]["code"], "2026-12-06", 37500)])
    раздел("── Б. Ноябрь, пустые месяцы ──")
    s2, p2 = nov.get("snap") or {}, nov.get("prep") or {}
    eq("ноябрь (прежнее правило): проверка пакета, без копилки и средств РП",
       (p2.get("ok"), s2.get("legacy"), s2.get("funds"), any(r.get("reserve") for r in s2.get("rows") or []), s2.get("days")),
       (True, True, [], False, 30))
    т2, bu2 = s2.get("totals") or {}, nov["book"]["budget"]
    eq("ноябрь: «Осталось» — число книги, «План» — от книги меньше дирхама",
       (т2.get("left"), abs((т2.get("plan") or 0) - bu2["total"]) < 1), (цел(bu2["left"]), True))
    for имя, x in (("август", aug), ("октябрь", oct_)):
        eq(f"{имя}: статей, окладов и трат нет — пустой месяц (rows=[]), проверка пакета проходит",
           ((x.get("snap") or {}).get("rows"), (x.get("snap") or {}).get("totals"), (x.get("prep") or {}).get("ok")),
           ([], {"plan": 0, "paid": 0, "left": 0}, True))


def проверки_прав(Ф):
    раздел("── Б2. Права модуля (can) ──")
    у = Ф["права"]["у"]
    if "R" not in у:
        eq("переходник нашёлся и исполнился", у, "R")
        return
    R = у["R"]
    имена = ["история аренды есть", "новая статья", "новый человек", "раздел копилки — не создаётся", "«Вне плана» не правится",
             "вне фонда не правится", "человек правится", "здание правится", "люди двигаются", "статьи не двигаются",
             "вне фонда не убирается", "расход «Вне плана» убирается", "выплата из «Бюджета» не убирается",
             "чека нет — чек не открывается", "депозит у рента", "у бензина депозита нет", "у офиса депозита нет",
             "«По образцу» — только в пустом месяце", "норма — только своего месяца"]
    ждём = [True, True, True, False, False, False, True, True, True, False, False, True, False, False, True, False, False,
            False, False]
    eq("права декабря", dict(zip(имена, R[1:20])), dict(zip(имена, ждём)))
    eq("ноябрь: депозит прошлого месяца — нельзя", R[21], False)
    eq("август пустой: «По образцу» — можно, «Из прошлого месяца» — нет (в июле пусто)", (R[23], R[24]), (True, False))
    eq("октябрь пустой: «Из прошлого месяца» — можно (в сентябре статья есть)", R[26], True)
    eq("чек без фото — не открывается", R[27], {"err": "budget: чека нет", "shots": []})


def проверки_команд(Ф):
    раздел("── В. Команды модуля на настоящих ручках ──")
    К = Ф["команды"]
    у = К["у"]
    if "R" not in у:
        eq("переходник нашёлся и исполнился", у, "R")
        return
    eq("засев и команды — без отказов ручек", К["отказы"], [])
    ид = К["ид"]
    R = у["R"]
    упали = [x.get("crash") for x in R if isinstance(x, dict) and x.get("crash")]
    eq("шаги исполнились: 29, без падений", (len(R), упали), (29, []))
    if len(R) != 29 or упали:
        return

    def sn(i):
        return R[i].get("snap") or {}

    def bk(i):
        return R[i].get("book") or {}

    def ppl(i):
        return {p["name"]: p for p in ((bk(i).get("budget") or {}).get("salary") or {}).get("people") or []}

    def ok(i):
        return bool(R[i].get("ok") and (R[i].get("prep") or {}).get("ok") and R[i]["snap"]["version"] != R[i]["was"])

    eq("каждая запись: ответ — новый снимок, проверка пакета, версия другая",
       [i for i in list(range(1, 19)) + [23, 26, 28] if not ok(i)], [])
    ln = _lines(bk(1))
    курсы = ln.get("Курсы") or {}
    eq("новая статья: в книге, план, без группы; модуль находит её по createdId",
       (курсы.get("plan"), курсы.get("group"), R[1]["createdId"], bool(_row(sn(1), R[1].get("createdId")))),
       (2500, "", "l-" + str(курсы.get("id")), True))
    зд = _lines(bk(2)).get("Аренда " + Н[4]) or {}
    eq("новое здание: группа аренды офисов, раз в 3 месяца с 27 декабря, код района",
       (зд.get("group"), зд.get("period"), зд.get("next"), (_row(sn(2), R[2].get("createdId")) or {}).get("code")),
       ("rent", 3, "2026-12-27", OFFICES[4]["code"]))
    kia = _lines(bk(3)).get("Рент Kia") or {}
    eq("новый рент: 20–22 декабря (окно 2 дня), заметка", (kia.get("group"), kia.get("next"), kia.get("span"), kia.get("note")),
       ("car", "2026-12-20", 2, "по чётным"))
    нв = ppl(4).get("Тест Новый") or {}
    eq("новый водитель: роль, район, оклад", (нв.get("role"), нв.get("district_code"), нв.get("rate")),
       ("driver", OFFICES[2]["code"], 4200))
    сн = sn(4)
    коды = [d["code"] for d in сн.get("districts") or []]
    ix = (_row(сн, R[4].get("createdId")) or {}).get("district", -1)
    eq("модуль видит его в своём районе", коды[ix] if 0 <= ix < len(коды) else None, OFFICES[2]["code"])
    ben = _lines(bk(5)).get("Бензин") or {}
    eq("правка суммы: план 9 000, статья та же", (ben.get("plan"), ben.get("id")), (9000, ид["BEN"]))
    б2 = _lines(bk(6)).get("Аренда " + Н[1]) or {}
    eq("правка заметки здания: сумма, раз в 3 месяца и первый платёж — как были",
       (б2.get("plan"), б2.get("period"), б2.get("next"), б2.get("note")), (37500, 3, "2026-12-05", "ключи у охраны"))
    ком = _lines(bk(7)).get("Коммуналка") or {}
    eq("правка заметки: сумма с филсами (1 450,75) и день оплаты — как были", (ком.get("plan"), ком.get("due"), ком.get("note")),
       (1450.75, 10, "счётчик"))
    рн = _lines(bk(8)).get("Рент Nissan") or {}
    eq("правка заметки рента: окно 3 дня и дата — как были", (рн.get("next"), рн.get("span"), рн.get("note")),
       ("2026-12-23", 3, "Nissan"))
    стр = ppl(9).get("Тест Старший") or {}
    eq("правка оклада", стр.get("rate"), 8500)
    eq("убрать статью: «Визы» нет", "Визы" in _lines(bk(10)), False)
    eq("убрать человека: «Тест Новый» нет в фонде", "Тест Новый" in _people(bk(11)), False)
    out_id = [e for e in ид["E"] if e[2] == ""][0][0]
    eq("убрать расход «Вне плана»: записи нет, строки «Вне плана» нет",
       (any(e.get("id") == out_id for e in _entries(bk(12))), bool(_row(sn(12), "outside"))), (False, False))
    вод = [n for n in _people(bk(13)) if n in ("Тест Водитель", "Тест Сменщик")]
    eq("порядок: Сменщик — перед Водителем", вод, ["Тест Сменщик", "Тест Водитель"])
    bu14, bu15 = bk(14).get("budget") or {}, bk(15).get("budget") or {}
    eq("норма руками 15 000 и обратно расчёт",
       (bool(bu14.get("norm_set")), sn(14).get("manual"), bool(bu15.get("norm_set")), sn(15).get("manual", "нет снимка")),
       (True, 15000, False, None))
    деп = [e for e in _entries(bk(16)) if e.get("deposit") and e.get("line") == ид["RT"]]
    eq("внести депозит: расход из РП с отметкой депозита, сегодня, 2 000", [(e.get("amount"), e.get("day")) for e in деп],
       [(2000, СЕГОДНЯ[0])])
    eq("модуль: у рента депозит 2 000 с сегодняшнего дня", (_row(sn(16), L(ид, "RT")) or {}).get("deposit"),
       {"value": 2000, "since": СЕГОДНЯ[0]})
    dep_rn = [d for d in bk(17).get("deposits") or [] if d.get("line") == ид["RN"]]
    eq("забрать депозит: вернулся весь, открытого нет", [(d.get("back"), bool(d.get("open"))) for d in dep_rn], [(1000, False)])
    eq("модуль: у рента депозита больше нет", (_row(sn(17), L(ид, "RN")) or {}).get("deposit"), None)
    dep_rt = [d for d in bk(18).get("deposits") or [] if d.get("line") == ид["RT"]]
    eq("сгорел: удержан весь, открытого нет", [(d.get("lost"), bool(d.get("open"))) for d in dep_rt], [(2000, False)])
    eq("модуль: «сгорел»", (_row(sn(18), L(ид, "RT")) or {}).get("deposit"), {"value": 0, "lost": True})
    eq("версия не та — CONFLICT, ни одной записи, статьи нет",
       ((R[19]["err"] or {}).get("code"), [n for n in R[19]["net"] if n[0] != "GET"], "Не та версия" in _lines(bk(19))),
       ("CONFLICT", [], False))
    eq("ответа не было: ошибка без статуса, команда запомнена", ((R[20]["err"] or {}).get("status"), R[20]["pend"] is not None),
       (None, True))
    eq("…запись прошла — повтор той же команды не пишет второй раз (CONFLICT по перечитанной книге)",
       ((R[21]["err"] or {}).get("code"), [n[0] for n in R[21]["net"] if n[0] != "GET"],
        sum(1 for l in (bk(21).get("budget") or {}).get("lines") or [] if l["name"] == "Связь")), ("CONFLICT", [], 1))
    eq("связь оборвалась до записи: ошибка без статуса, команда запомнена",
       ((R[22]["err"] or {}).get("status"), R[22]["pend"] is not None), (None, True))
    eq("…повтор пишет, один раз", (R[23]["ok"], sum(1 for l in (bk(23).get("budget") or {}).get("lines") or [] if l["name"] == "Связь два")),
       (True, 1))
    eq("длинное название — отказ здесь же, без запроса",
       ((R[24]["err"] or {}).get("local"), [n for n in R[24]["net"] if n[0] != "GET"], R[24]["toasts"]),
       (True, [], ["Название — не длиннее 40 знаков"]))
    авг = _lines(bk(26))
    eq("«По образцу» в пустом августе — статьи образца без сумм, план не пустой",
       (R[26]["ok"], len(авг) > 0, all(not l.get("plan") for l in авг.values()), len(sn(26).get("rows") or []) > 0),
       (True, True, True, True))
    окт = _lines(bk(28))
    eq("«Из прошлого месяца» в пустом октябре — статьи сентября с планом",
       (R[28]["ok"], (окт.get("Сентябрьская") or {}).get("plan")), (True, 777))


def проверки_автопарка(Ф):
    раздел("── Ж. Автопарк, оклад нулём, подпись человека (пакет v9) ──")
    А = Ф["автопарк"]
    у = А["у"]
    if "R" not in у:
        eq("переходник нашёлся и исполнился", у, "R")
        return
    eq("засев — без отказов ручек", А["отказы"], [])
    R = у["R"]
    упали = [x.get("crash") for x in R if isinstance(x, dict) and x.get("crash")]
    eq("шаги исполнились: 23, без падений", (len(R), упали), (23, []))
    if len(R) != 23 or упали:
        return
    ид, М = А["ид"], А["машины"]

    def V(k):
        return vid(М[k])

    def sn(i):
        return R[i].get("snap") or {}

    def bk(i):
        return R[i].get("book") or {}

    def авто(snap):
        return {v["id"]: (v["model"], v["plate"], v["rentId"]) for v in snap.get("vehicles") or []}

    def на(snap, k):
        return next((v["rentId"] for v in snap.get("vehicles") or [] if v["id"] == V(k)), "нет машины")

    def в_книге(b, k):
        return next(((c.get("rent"), c.get("line")) for c in b.get("cars") or [] if c.get("id") == М[k]), None)

    def ppl(i):
        return {p["name"]: p for p in ((bk(i).get("budget") or {}).get("salary") or {}).get("people") or []}

    def записи(i):
        return [(n[0], n[1]) for n in R[i]["net"] if n[0] != "GET"]
    s0 = sn(0)
    eq("снимок декабря с автопарком собран, проверка пакета проходит", (R[0].get("err"), (R[0].get("prep") or {}).get("ok")),
       (None, True))
    eq("автопарк — машины общего списка: модель, номер (нет — «—»), ренткар — статья рента этого месяца; "
       "рента в месяце нет — без ренткара; id с кириллицей — латиницей",
       авто(s0), {V("A"): ("Nissan Sunny", "T 501", L(ид, "RN")), V("B"): ("Toyota Yaris", "T 502", L(ид, "RT")),
                  V("C"): ("Kia Pegas", "T 503", None), V("D"): ("Hyundai Accent", "Ж 777", None),
                  V("E"): ("Mitsubishi Attrage", "—", None), V("F"): ("—", "T 506", None)})
    eq("в книге у машины — модель и номер порознь, статья рента месяца",
       [(c.get("model"), c.get("plate"), c.get("line")) for c in bk(0).get("cars") or [] if c.get("id") in (М["A"], М["E"])],
       [("Mitsubishi Attrage", "", ""), ("Nissan Sunny", "T 501", ид["RN"])])
    eq("прошлый месяц — без автопарка («Нет данных об автопарке»): сегодняшние закрепления туда не подставляются",
       ("vehicles" in sn(1), (R[1].get("prep") or {}).get("ok")), (False, True))
    eq("автопарк менять можно — нынешний месяц", R[3], True)
    eq("C — в ренткар: проверка пакета до записи и подтверждение после (checkVehicleChanges)", (R[4]["ok"], R[4]["fleet"]),
       (True, [None, True]))
    тело = next((n[2] for n in R[4]["net"] if n[0] == "POST"), None) or {}
    eq("…одна запись — пакет машин: машина общего списка, откуда и куда — статьи месяца, id запроса модуля",
       (записи(4), тело.get("changes"), тело.get("request_id") == R[4]["rid"]),
       ([("POST", "/api/owner/finance/book/car/assign")], [{"car": М["C"], "from": "", "to": ид["RN"]}], True))
    eq("…в общем списке машин: C — за «Рент Nissan» (тот же рент видят «РП−» и «Бензин»)", в_книге(bk(4), "C"),
       ("Рент Nissan", ид["RN"]))
    eq("перенос и открепление одним пакетом: A — в Toyota, B — без ренткара; подтверждение проходит",
       (R[5]["ok"], R[5]["fleet"], на(sn(5), "A"), на(sn(5), "B"), записи(5)),
       (True, [None, True], L(ид, "RT"), None, [("POST", "/api/owner/finance/book/car/assign")]))
    без = lambda x: {k: v for k, v in x.items() if k not in ("vehicles", "version")}   # noqa: E731
    eq("машины между ренткарами не трогают денег: суммы, платежи, даты, депозиты и итоги — те же", без(sn(5)) == без(sn(2)),
       True)
    eq("C уже сняли на другом экране, снимок старый — «Данные изменились», ничего не записано",
       (R[6]["status"], (R[7]["err"] or {}).get("code"), записи(7), в_книге(bk(7), "C")),
       (200, "CONFLICT", [("POST", "/api/owner/finance/book/car/assign")], ("", "")))
    eq("…после «Данные изменились» книга перечитывается с сервера: C — без ренткара", на(sn(8), "C"), None)
    eq("ответа не было: ошибка без статуса, команда запомнена", ((R[9]["err"] or {}).get("status"), R[9]["pend"] is not None),
       (None, True))
    eq("…запись прошла — повтор с тем же id запроса не пишет второй раз, подтверждение проходит",
       (R[10]["ok"], R[10]["fleet"], R[10]["rid"] == R[9]["rid"], записи(10), на(sn(10), "D"), (А["прямо"] or {}).get("журнал D")),
       (True, [None, True], True, [("POST", "/api/owner/finance/book/car/assign")], L(ид, "RT"),
        [[(True, "", ид["RT"], "", "Рент Toyota")]]))
    eq("связь оборвалась до записи — повтор пишет, один раз",
       ((R[11]["err"] or {}).get("status"), R[12]["ok"], R[12]["fleet"], на(sn(12), "E")), (None, True, [None, True], L(ид, "RN")))
    eq("рент, за которым машины, не убирается — «Данные изменились», рент на месте",
       ((R[13]["err"] or {}).get("code"), "Рент Toyota" in _lines(bk(13))), ("CONFLICT", True))
    eq("рент без машин убирается", (R[14]["ok"], "Рент Kia" in _lines(bk(14))), (True, False))
    eq("машины в общем списке после всех перестановок",
       А["после"], {"A": "Рент Toyota", "B": "", "C": "", "D": "Рент Toyota", "E": "Рент Nissan", "F": ""})
    eq("день сменился на январь — автопарк декабря менять нельзя", R[21], False)
    eq("прошлый месяц после всех перестановок машин — тот же снимок, та же версия", sn(15) == sn(1) and bool(sn(1)), True)
    # оклад нулём (пакет: «Подтверждённый ноль оставляй числом»)
    нл = ppl(17).get("Тест Ноль") or {}
    eq("новый человек с окладом 0 — в книге 0 (декабрь), у модуля 0 (не «Заполнить»)",
       (R[17]["ok"], нл.get("rate"), (_row(sn(17), R[17].get("createdId")) or {}).get("amount"),
        [n[2].get("month") for n in R[17]["net"] if n[0] == "POST"]), (True, 0, 0, ["2026-12", "2026-12"]))
    оф = _row(sn(18), P("Тест Офис")) or {}
    eq("оклад поправили на 0 — в книге 0, у модуля 0 AED (подтверждение модуля: сумма и валюта)",
       (R[18]["ok"], (ppl(18).get("Тест Офис") or {}).get("rate"), оф.get("amount"), оф.get("currency") or "AED"),
       (True, 0, 0, "AED"))
    ст = _row(sn(19), P("Тест Старший")) or {}
    eq("оклад 2 500 $ — в книге в долларах, у модуля «$» и дирхамы по курсу",
       (R[19]["ok"], (ppl(19).get("Тест Старший") or {}).get("rate"), (ppl(19).get("Тест Старший") or {}).get("cur"),
        ст.get("amount"), ст.get("currency"), ст.get("amountAED")), (True, 2500, "USD", 2500, "$", round(2500 * КУРС)))
    пр = _row(s0, P("Тест Приехал")) or {}
    eq("вышел 15 декабря — подпись «с 15.12», 17 дней, оклад за них", (пр.get("note"), пр.get("workedDays"), пр.get("planned")),
       ("с 15.12", 17, 1700))
    Д = А["прямо"]
    if not Д:
        eq("прямые запросы к ручке", Д, "есть")
        return
    eq("пакет за прошлый месяц — отказ", Д["ноябрь"], (409, "not_current"))
    eq("тот же id запроса с другими машинами — отказ", Д["чужой id"], (409, "request_reused"))
    eq("id запроса короче 8 знаков — отказ", Д["короткий id"], (400, "bad_request"))
    eq("пакет, где вторая машина не там, — отказ целиком, первая не тронута", Д["пакет"], (409, "conflict", "", ""))
    eq("убрать рент с машинами ручкой — отказ rent_has_cars, рент на месте", Д["убрать"], (409, "rent_has_cars", True))
    eq("пока пакет писался, вторую машину переставили — отказ, первая возвращена", Д["гонка"],
       (409, "conflict", "", "Рент Nissan"))
    eq("журнал: запись на пакет — четыре, повтор второй не дал", Д["журнал"], [(False, 1), (False, 1), (False, 2), (True, 1)])
    бм = (Д["без машин"].get("R") or [{}])[0] if isinstance(Д["без машин"], dict) else {}
    eq("машины не прочитаны — у модуля нет автопарка («Нет данных»), а не пустой; в книге — пусто и cars_ok: false",
       ("vehicles" in (бм.get("snap") or {}), (бм.get("prep") or {}).get("ok"), (бм.get("book") or {}).get("cars"),
        (бм.get("book") or {}).get("cars_ok")), (False, True, [], False))


def проверки_связки(Ф):
    раздел("── Г. Связка страницы с модулем ──")
    у = Ф["связка"]["у"]
    if "R" not in у:
        eq("переходник нашёлся и исполнился", у, "R")
        return
    G = у["R"][0]
    if not isinstance(G, dict) or G.get("crash"):
        eq("связка исполнилась", G, "без падения")
        return
    eq("вход: модуль на #ab-budget, класс раздела, заголовок", G["mount"],
       [1, "ab-budget", True, '<div id="ab-budget" lang="ru"></div>', "Бюджет", True])
    eq("host — все ручки модуля, месяц и вид", G["host"],
       ["function", "function", "function", "function", "function", "function", "function", "function", "2026-12", "list"])
    eq("месяц модуля — не позже текущего, прошлый — как есть", (G["capped"], G["past"]), ("2026-12", "2026-11"))
    eq("поле модуля потеряло фокус — через 160 мс высота таббара заново, фокус в соседнем поле — нет",
       G["kb"], [1, 0, 1, 0])
    eq("назад: в «Бюджете» — один шаг модуля, вне — не его", G["back"], [True, False, 1])
    eq("перерисовка: та же книга — нет, новая — одно перечитывание", G["repaint"], [0, 1])
    eq("новые сутки — перечитать", G["tick"], [0, 1, "2026-12-17"])
    eq("вид и месяц модуля — общий месяц финансов, будущий — нет", G["view"], ["2026-11", "tiles", "2026-11", "list"])
    eq("назад с главной — «Финансы», месяц модуля остаётся", G["leave"], [1, "2026-10"])
    eq("уход: модуль снят, загрузка отменена", G["unmount"], [1, None, 1, None])
    eq("модуль не загрузился — «Не удалось загрузить» с повтором", G["fail"], "<fail accOpen('finbud')>")


def проверки_раздачи(Ф):
    раздел("── Д. Раздача и страница ──")
    Р_ = Ф["раздача"]
    for p, f in (("/owner/ambar-budget.mjs", МОДУЛЬ), ("/owner/data.mjs", ДАННЫЕ)):
        eq(f"{p}: 200, text/javascript, с перепроверкой, тот же файл", Р_[p],
           (200, "text/javascript", "no-cache", ХЕШИ[f]))
    eq("стиль модуля: 200, text/css, с перепроверкой", Р_["/owner/ambar-budget.css"],
       (200, "text/css", "no-cache", ХЕШИ[СТИЛЬ]))
    eq("уведомление о лицензии значков — отдаётся", Р_["/owner/LUCIDE-LICENSE.txt"][0], 200)
    eq("стенд и проверки пакета наружу не отдаются, другие .txt — тоже",
       [Р_[p][0] for p in ("/owner/qa.html", "/owner/sample.mjs", "/owner/verify.mjs", "/owner/OTHER.txt")], [404] * 4)


def _селекторы(css):
    """Селекторы правил (и внутри @media) — текст перед «{», без комментариев и строк."""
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
    """Правила <style> страницы, что могут лечь на узлы модуля: последнее звено — только классы модуля (или голый
    тег под классом модуля), звенья выше — то, что стоит над #ab-budget (#accMid, #accOv, body, html), или классы
    модуля; селектор не под #ab-budget. Так было с .pr-line (строка отчёта по рекламе — на заголовке группы
    «Зарплат») и .dp-head (шапка календаря — на шапке «Сумма депозита»)."""
    css = open(os.path.join(ROOT, "owner", "ambar-budget.css"), encoding="utf-8").read()
    mjs = open(МОДУЛЬ, encoding="utf-8").read()
    КЛ = r"\.(-?[_a-zA-Z][\w-]*)"
    мод = set(re.findall(КЛ, " ".join(_селекторы(css))))
    for m in re.finditer(r"class=\\?[\"']([^\"']*)", mjs):
        мод.update(t for t in re.split(r"\s+|\$\{[^}]*\}", m.group(1)) if re.fullmatch(r"-?[_a-zA-Z][\w-]*", t or ""))
    атр = set(re.findall(r"\b([a-z][\w-]*)=\\?[\"']", mjs)) | {"hidden", "disabled", "inert", "open", "checked"}
    ХОСТ_ID, ХОСТ_КЛ = {"accMid", "accOv"}, {"stk-mid", "stk-ov", "show", "bar-on", "bud"}

    def звено(c, last):
        c = re.sub(r"::?[\w-]+", "", c)
        if re.match(r"^(html|body|:root)\b", c):
            return not last
        ids, cls = re.findall(r"#([\w-]+)", c), re.findall(КЛ, c)
        if any(a not in атр for a in re.findall(r"\[\s*([\w-]+)", c)):
            return False
        if last:
            return ("голый" if not cls else all(x in мод for x in cls)) if not ids else False
        return all(i in ХОСТ_ID for i in ids) and all(x in мод or x in ХОСТ_КЛ for x in cls)

    out = []
    for st in re.findall(r"<style[^>]*>(.*?)</style>", src, flags=re.S):
        for sel in _селекторы(st):
            for p in _части(sel):
                if "#ab-budget" in p:
                    continue
                cs = [c for c in re.split(r"\s*[>+~]\s*|\s+", re.sub(r"\((?:[^()]|\([^()]*\))*\)", "", p).strip()) if c]
                if not cs:
                    continue
                last = звено(cs[-1], True)
                if not last or not all(звено(c, False) for c in cs[:-1]):
                    continue
                if last == "голый" and not any(x in мод and x not in ХОСТ_КЛ for c in cs[:-1] for x in re.findall(КЛ, c)):
                    continue
                out.append(p[:80])
    return out


def проверки_файлов(src):
    for f, h in ХЕШИ.items():
        if f == МОДУЛЬ:
            м = open(f, encoding="utf-8").read()
            eq("слова про команду в модуле — каждое на своём месте, прежних подписей пакета нет",
               [стало for было, стало in СЛОВА_МОДУЛЯ if (м.count(стало), м.count(было)) != (1, 0)], [])
            for было, стало in СЛОВА_МОДУЛЯ:
                м = м.replace(стало, было)
            eq("ambar-budget.mjs — как в пакете, кроме одной правки (fleetDismiss: сперва подложку) и этих слов",
               (м.count(ПРАВКА_МОДУЛЯ[1]), м.count(ПРАВКА_МОДУЛЯ[0]),
                hashlib.sha256(м.replace(ПРАВКА_МОДУЛЯ[1], ПРАВКА_МОДУЛЯ[0]).encode("utf-8")).hexdigest()),
               (1, 0, МОДУЛЬ_ПАКЕТА))
        eq(f"{os.path.basename(f)} — байт в байт как в пакете" + (" (с этими правками)" if f == МОДУЛЬ else ""),
           hashlib.sha256(open(f, "rb").read()).hexdigest(), h)
    eq("стиль модуля подключён один раз", src.count('<link rel="stylesheet" href="ambar-budget.css">'), 1)
    eq("модуль грузится одним import", len(re.findall(r"import\('\./ambar-budget\.mjs'", src)), 1)
    eq("вход в «Бюджет» — один, это модуль", (len(re.findall(r"^async function accFinBud\(", src, re.M)),
                                             "mountBudget" in (_fn(src, "accFinBud") or "")), (1, True))
    ab = _fn(src, "accBack") or ""
    eq("стрелка назад оболочки — сперва отчёт ДДС, потом модуль «Бюджета»",
       0 <= ab.find("if(ddsBack()) return;") < ab.find("if(budBack()) return;"), True)
    ao, ac = _fn(src, "accOpen") or "", _fn(src, "_accClose") or ""
    eq("переход и закрытие раздела снимают модуль и класс", ("budUnmount();" in ao, "'bud'" in ao, "budUnmount();" in ac,
                                                           "'bud'" in ac), (True, True, True, True))
    eq("перерисовка месячного экрана — budRepaint", "finbud: () => budRepaint()," in src, True)
    # шрифты модуля — свои имена, только для #ab-budget; те же начертания проекта с 19 дек 2026 — и у модуля
    # «Курсов валют» (#am-rates: пакет велит один набор шрифтов), но тоже только под своим корнем
    ff = re.findall(r"@font-face\{font-family:'AB (Manrope|Space Grotesk)';font-style:normal;font-weight:([0-9 ]+);", src)
    eq("шрифты «Бюджета»: Manrope 200–800, Space Grotesk 300–700, из vendor/fonts",
       sorted(set(ff)), [("Manrope", "200 800"), ("Space Grotesk", "300 700")])
    чужие = [m.group(0)[:60] for m in re.finditer(r"[^\n{}]*\{[^{}]*\"AB (?:Manrope|Space Grotesk)\"[^{}]*\}", src)
             if not m.group(0).lstrip().startswith(("#accOv #ab-budget", "#accOv #am-rates", "#accOv #ap19"))]
    eq("свои имена шрифтов — только в правилах модулей (#ab-budget, #am-rates, #ap19 — «Анализ»)", чужие, [])
    eq("прежние страницы «Бюджета» с экрана не открываются", src.count("fbBudPages("), 2)
    eq("стиль STAR не ложится на узлы модуля (классы модуля в правилах STAR — только под #ab-budget "
       "или с :where(:not(#ab-budget *)))", _стиль_задевает(src), [])


# ── Е. Чуткость ──────────────────────────────────────────────────────────────
def _подмена(mod, имя, a, b):
    было = getattr(mod, имя)
    src = inspect.getsource(было)
    assert src.count(a) == 1, (имя, a, src.count(a))
    exec(compile(src.replace(a, b), имя + "_mut", "exec"), mod.__dict__)
    return было


ПОРЧИ = (
    ("день платежа месяца не передаётся", fr, "_budget", 'pay_day=(rr["pay_day"] if rr else sch.get("due_day") or ""),',
     'pay_day="",'),
    ("окно этого месяца не запоминается", fr, "_schedule", "            due_day = d\n", ""),
    ("районов в книге нет", fr, "_pay_plan", "districts=[dict(id=o[\"id\"], code=o[\"code\"], name=o[\"name\"]) for o in OFFICES])",
     "districts=[])"),
    ("район нового водителя не сохраняется", fr, "handle_pay_person", '            fields["district"] = district\n', ""),
    ("водитель, вписанный руками, — без района", fr, "_people",
     '            add(str(d.get("_id")), d.get("role") or "other", districts=свой(d))\n    try:',
     '            add(str(d.get("_id")), d.get("role") or "other", districts=[])\n    try:'),
    # пакет v9: автопарк
    ("у машины нет статьи рента месяца", fr, "build", 'c["line"] = rl.get(c.get("rent") or "", "")', 'c["line"] = ""'),
    ("машины не прочитаны — как «машин нет»", fr, "build", 'book["cars_ok"] = cars is not None', 'book["cars_ok"] = True'),
    ("модель машины не передаётся", fr, "_book_cars", '"model": model,', ''),
    ("номер машины не передаётся", fr, "_book_cars", '"plate": " ".join(str(c.get("plate") or "").split()),', ''),
    ("пакет: где машина сейчас — не сверяется", fr, "handle_car_assign", 'by_name.get(was, "") != fr or ', ''),
    ("пакет: повтор пишет второй раз", fr, "handle_car_assign", "        if done:\n", "        if False:\n"),
    ("пакет: тот же id с другими машинами — принят", fr, "handle_car_assign",
     '            if not same:\n                return _json({"error": "request_reused"}, 409)\n', ''),
    ("пакет: прошлый месяц — принят", fr, "handle_car_assign",
     '    if month != _biz_day()[:7]:\n        return _json({"error": "not_current"}, 409)\n', ''),
    ("пакет: записанное не откатывается", fr, "handle_car_assign", "for car2, was2, rent2 in reversed(wrote):",
     "for car2, was2, rent2 in []:"),
    ("пакет: машина пишется без условия", db, "car_set_rent_if",
     'flt = {"_id": cid, "rent": expect} if expect else {"_id": cid, "$or": [{"rent": ""}, {"rent": None}]}',
     'flt = {"_id": cid}'),
    ("пакет: журнал не пишется", fr, "handle_car_assign", "await db.car_rent_log_add({", "await asyncio.sleep(0, {"),
    ("рент с машинами убирается", fr, "handle_budget_del", '            return _json({"error": "rent_has_cars"}, 409)\n',
     '            pass\n'),
    ("рент без машин не убирается", fr, "handle_budget_del", "if not twin and any(", "if not twin or any("),
)

ПОРЧИ_СТРАНИЦЫ = (
    ("внесённый депозит — расход статьи", "    if(e.deposit) continue;\n", ""),
    ("выплаты людям — не людям", "    if(BUD_PAY.has(e.kind)){ put(byWho, String(e.who || ''), e); continue; }\n", ""),
    ("«Вне плана» не показывается", "  if(outside.length){", "  if(false){"),
    ("«План» строки — своим числом, а не «Осталось» раздела с потраченным",
     "}else x.planned = Math.max(0, a + r.paid);", "}else x.planned = Math.max(0, Math.round(r.P));"),
    ("операция — не своим числом (вверх)", "value: Math.round(+e.amount || 0), how: budHow(e),",
     "value: Math.ceil(+e.amount || 0), how: budHow(e),"),
    ("оплаченное сверх платежа — копилка не меньше", "{ x.planned = p0; x.reserve = b + r.paid - p0; }",
     "{ x.planned = p0; x.reserve = b; }"),
    ("здание с датой платежа — как статья (без копилки)", "const rr = x.group === 'office' && !legacy &&",
     "const rr = false && x.group === 'office' && !legacy &&"),
    ("«Осталось» разделов — каждый вниз до целого, без числа сервера",
     "  if(!V) V = budFit(secs.map(z => z.mem.reduce((a, r) => a + z.val(r), 0)), leftT);",
     "  V = secs.map(z => Math.floor(z.mem.reduce((a, r) => a + z.val(r), 0)));"),
    ("здание — без кода района", "x.code = String(l.code || '').trim() || '—';", "x.code = '—';"),
    ("здание — первым платежом, а не следующим", "x.date = String(l.next_due || l.next);", "x.date = String(l.next);"),
    ("платёж месяца не виден", "if(day) x.dueDate = day;", ""),
    ("не отмеченный платёж ренты — январской датой", "x.date = late ? day : String(l.next_due || l.next);",
     "x.date = String(l.next_due || l.next);"),
    ("копилка — не в плане", "    if(g === 'office' && !legacy && +l.save > 0) addPlan(x, 'reserve', l.save);\n", ""),
    ("копим с — не виден", "if(!legacy && l.save_start) x.since = String(l.save_start);", ""),
    ("депозит — не виден", "if(dep){ const d = budDeposit(b, l); if(d) x.deposit = d; }", ""),
    ("сгоревший депозит — как лежащий", "return top && +top.lost > 0 && !(+top.back > 0) ? {value: 0, lost: true} : null;", "return null;"),
    ("водитель — без района", "if(role === 3) x.district = distIx(String(p.district || ''));", "if(role === 3) x.district = distIx('');"),
    ("оклад в долларах — дирхамами", "if(p.cur === 'USD'){ x.currency = '$';", "if(false){ x.currency = '$';"),
    ("выплата вне фонда — как сотрудник", "group: 'pay', role, active: false,", "group: 'pay', role,"),
    ("выплата за другой месяц — без месяца", "if(/^\\d{4}-\\d\\d$/.test(pm) && pm !== m) t +=", "if(false) t +="),
    ("чем платили — всегда «наличными»", "  const t = all ? 'из депозита' : (dep > 0 ? `из депозита ${fbFmt(dep)} · ` : '') + fbPayWayT(e);",
     "  const t = 'наличными';"),
    ("норма руками не видна", "manual: bu.norm_set ? Math.max(0, Math.round(+bu.norm_legacy || 0)) : null,", "manual: null,"),
    ("дней — весь месяц", "Math.round(legacy ? +bu.days || 0 : +nd.days || 0)", "Math.round(+bu.days || 0)"),
    ("крипта сегодняшнего дня — с плюсом", "value: -Math.round(+nd.cr_today), icon: 'calendar-clock'",
     "value: Math.round(+nd.cr_today), icon: 'calendar-clock'"),
    ("«История» аренды не идёт в снимок", "const rows = h && h.rows ? h.rows : null;", "const rows = null;"),
    ("депозит — и в прошлых месяцах", "return !!x && x.kind === 'line' && !!x.dep && s.month === fbMonthNow();",
     "return !!x && x.kind === 'line' && !!x.dep;"),
    ("чек — и без фото", "case 'receipt': return !!x && !!x.ops && !!(x.ops.get(String(c.opId)) || {}).photo;",
     "case 'receipt': return !!x && !!x.ops;"),
    ("выплату можно убрать из «Бюджета»", "case 'removeExpense': return !!x && x.kind !== 'person' &&",
     "case 'removeExpense': return !!x &&"),
    ("новый водитель — без района", "        body.district = d.id;\n", ""),
    ("правка — сумма с филсами округляется", "plan: sameAmt ? +l.plan || 0 :", "plan: sameAmt ? row.amount :"),
    ("правка — день оплаты сбрасывается", "note: String(v.note || ''), due: +l.due || 0,", "note: String(v.note || ''),"),
    ("пустой месяц — со строками людей без оклада",
     "if(!lines.length && !(Math.abs(+bu.total || 0) > 0.005) && rows.every(x => x.amount == null && !src.get(x.id).es.length)){",
     "if(false){"),
    ("«Из прошлого месяца» — и без плана-источника",
     "(c.source === 'previous' && !!((BUD.used || {}).budget || {}).prev_has)", "c.source === 'previous'"),
    ("правка — первый платёж здания сдвигается", "body.next = sameDate ? String(l.next || '') : (v.date || '');",
     "body.next = v.date || '';"),
    ("правка — окно ренты теряется", "? Math.max(0, +l.span || 0) : budSpan(v.date, v.end);", "? 0 : 0;"),
    ("порядок — в конец", "names.splice(i, 1); names.splice(j, 0, x.name);", "names.splice(i, 1); names.push(x.name);"),
    ("убрать расход — не тот", "{id: String(c.opId)}, 'DELETE');", "{id: String(c.id)}, 'DELETE');"),
    ("забрать депозит — нулём", "amount: lost ? 0 : left,", "amount: lost ? 0 : 0,"),
    ("сгорел — не отмечается", "lost: lost ? left : 0,", "lost: 0,"),
    ("версия не сверяется", "if(!b0 || budBuild(b0, BUD.rows)[0].version !== c.version) throw budConflict();",
     "if(!b0) throw budConflict();"),
    ("ответа не было — повтор пишет второй раз", "if(BUD.pend && BUD.pend === c.requestId){", "if(false){"),
    ("длинное название — уходит на сервер", "if(name.length > 40) throw budNo('Название — не длиннее 40 знаков');", ""),
    ("месяц модуля — и будущий", "return m > c ? c : m; }", "return m; }"),
    ("назад — мимо модуля", "  BUD.api.back();\n  return true;", "  return true;"),
    ("назад — и вне «Бюджета»", "if(!BUD.api || ACC_VIEW !== 'finbud') return false;", "if(!BUD.api) return false;"),
    ("перерисовка — каждый раз", "  if(m && FB.months[m] === BUD.used) return;\n", ""),
    ("новые сутки — не перечитывается", "  BUD.today = t;\n  BUD.api.refresh();", "  BUD.today = t;"),
    ("уход — модуль не снимается", "  if(BUD.api){ try{ BUD.api.destroy(); }catch(e){} BUD.api = null; }\n", ""),
    ("уход фокуса с поля — таббар не перемеряется", "  document.getElementById('ab-budget').addEventListener('focusout', budKbOut);\n", ""),
    ("таббар перемеряется и при поднятой клавиатуре",
     "function budKbOut(){\n  setTimeout(() => { if(!document.documentElement.classList.contains('kb')) cklBar(); }, 160);",
     "function budKbOut(){\n  setTimeout(() => { cklBar(); }, 160);"),
    ("таббар перемеряется сразу, пока класс kb не снят",
     "function budKbOut(){\n  setTimeout(() => { if(!document.documentElement.classList.contains('kb')) cklBar(); }, 160);",
     "function budKbOut(){\n  if(!document.documentElement.classList.contains('kb')) cklBar();"),
    ("стиль модуля не подключён", '<link rel="stylesheet" href="ambar-budget.css">\n', ""),
    ("стрелка назад оболочки — мимо модуля", "  if(budBack()) return;\n", ""),
    ("переход в другой раздел — модуль остаётся", "  budUnmount();                                        // «Бюджет» (модуль пакета) — тоже\n", ""),
    ("шрифты «Бюджета» — на всю страницу", '#accOv #ab-budget .ab-phone{font-family:"AB Manrope"', '.ab-phone{font-family:"AB Manrope"'),
    # пакет v9
    ("автопарка нет в снимке", "  if(vehicles) snap.vehicles = vehicles;\n", ""),
    ("автопарк — и в прошлых месяцах", "if(m === current && b.cars_ok === true && Array.isArray(b.cars)){",
     "if(b.cars_ok === true && Array.isArray(b.cars)){"),
    ("машины не прочитаны — «Автопарк пуст»", "b.cars_ok === true && ", ""),
    ("id машины — как есть, с кириллицей", "return 'v-' + (/^[\\w-]+$/.test(id) ? id : 'x' + budHex(id));", "return 'v-' + id;"),
    ("машина без модели — пустая модель", "model: String(c.model || '').trim() || '—'", "model: String(c.model || '').trim()"),
    ("ренткар машины не виден", "rentId: rid && rentIds.has(rid) ? rid : null", "rentId: null"),
    ("автопарк можно менять и в сменившемся месяце", "case 'assignVehicles': return s.month === fbMonthNow() && Array.isArray(s.vehicles);",
     "case 'assignVehicles': return Array.isArray(s.vehicles);"),
    ("пакет машин — без id запроса", "request_id: String(c.requestId || ''), changes", "changes"),
    ("отказ пакета — не «Данные изменились»",
     "try{ await budCall('/api/owner/finance/book/car/assign', {month: m, request_id: String(c.requestId || ''), changes}); }\n"
     "      catch(e){ if(e && e.status === 409) throw budConflict(); throw e; }",
     "await budCall('/api/owner/finance/book/car/assign', {month: m, request_id: String(c.requestId || ''), changes});"),
    ("повтор пакета машин — «Данные изменились»", " && c.kind !== 'assignVehicles') throw budConflict();", ") throw budConflict();"),
    ("после «Данные изменились» — книга из памяти",
     "    if(e && e.code === 'CONFLICT' && c && c.month && FB.at) FB.at[c.month] = 0;\n", ""),
    ("рент с машинами — сырой отказ",
     "try{ await budCall('/api/owner/finance/book/budget', {id: x.l.id}, 'DELETE'); }\n"
     "        catch(e){ if(e && e.status === 409) throw budConflict(); throw e; }",
     "await budCall('/api/owner/finance/book/budget', {id: x.l.id}, 'DELETE');"),
    ("оклад 0 у нового — не записывается", "if(v.amount != null && +v.amount >= 0)", "if(v.amount != null && +v.amount > 0)"),
    ("оклад 0 при правке — сбрасывается", "field: 'rate', value: a,", "field: 'rate', value: a > 0 ? a : null,"),
    ("подпись — без дней на работе", "FB_PERSON_SUB[_fbKey(name)] || '', fbWorkLbl(p), p.unit === 'day'",
     "FB_PERSON_SUB[_fbKey(name)] || '', p.unit === 'day'"),
    ("стиль STAR: плашка строки отчёта по рекламе — и на заголовке группы «Зарплат»",
     ".pr-line:where(:not(#ab-budget *)){", ".pr-line{"),
    ("стиль STAR: плашка календаря — и на шапке «Сумма депозита»", ".dp-head:where(:not(#ab-budget *)){", ".dp-head{"),
)


async def _тихо(f):
    до = len(FAIL); ТИХО[0] = True
    упал = ""
    try:
        try:
            await f()
        except Exception as e:                       # noqa: BLE001 — упавший прогон поимкой не считается
            tb = [f for f in traceback.extract_tb(e.__traceback__) if f.filename.endswith("test_budget_module.py")]
            упал = (f"{type(e).__name__}: {e}"[:160] + (f" (строка {tb[-1].lineno})" if tb else ""))
        return len(FAIL) - до, упал
    finally:
        del FAIL[до:]; ТИХО[0] = False


async def проверки(src):
    Ф = await сценарии(src)
    проверки_снимка(Ф)
    проверки_прав(Ф)
    проверки_команд(Ф)
    проверки_автопарка(Ф)
    проверки_связки(Ф)
    проверки_раздачи(Ф)
    проверки_файлов(src)


def _порчи():
    """Все порчи одним списком — сперва сервера, потом страницы; номер в нём — доля и порядок вывода."""
    return ([("сервер", п) for п in ПОРЧИ] + [("страница", п) for п in ПОРЧИ_СТРАНИЦЫ])


def _порча_нужна(п):
    return not (os.environ.get("BUD_ONLY") and os.environ["BUD_ONLY"] not in п[0])


МЕТКА = "@@порча "
ДОЛЕЙ = max(2, min(8, (os.cpu_count() or 4) - 2))


async def доля(k, n):
    """Процесс-доля (BUD_SHARD=k/n): чистый прогон, порчи с номером i % n == k, снова чистый прогон —
    каждое тихо, ответ — строки МЕТКА + json (их собирает поломки(); пункты считает только он)."""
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
                continue                                    # пишет главный процесс
            испорчена = чистая.replace(a, b)
            поймано, упал = await _тихо(lambda: проверки(испорчена))
        ответ(i, поймано, упал)
    ответ(-1, *await _тихо(lambda: проверки(чистая)))


async def поломки():
    чистая = open(СТРАНИЦА, encoding="utf-8").read()
    n = ДОЛЕЙ
    procs = [await asyncio.create_subprocess_exec(
        sys.executable, os.path.abspath(__file__), env={**os.environ, "BUD_SHARD": f"{k}/{n}"},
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
    for вид, заголовок in (("сервер", "── Е. Порчи сервера: каждую ловят пункты ──"),
                           ("страница", "── Е2. Порчи страницы: каждую ловят пункты ──")):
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
    if os.environ.get("BUD_SHARD"):
        k, n = map(int, os.environ["BUD_SHARD"].split("/"))
        await доля(k, n)
        return 0
    await проверки(open(СТРАНИЦА, encoding="utf-8").read())
    if FAIL or os.environ.get("BUD_FAST"):
        print("── Е. порчи не гонялись" + (": сценарий не прошёл ──" if FAIL else " (BUD_FAST) ──"))
    else:
        await поломки()
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
