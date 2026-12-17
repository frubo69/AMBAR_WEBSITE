"""Отчёт ДДС за день, период и месяц с таблицами — пакет AMBAR-ДДС-День-Месяц-Таблицы
(17 дек 2026), встроенный в STAR: карточка «Отчёт ДДС» на главной «Сейфа» и сам отчёт
(owner/ambar-dds.mjs, owner/ledger.mjs, owner/ambar-dds.css).

Владелец, 17 дек 2026: «делай и выкладывай сразу без моего одобрения» — пакет целиком.
Своих чисел у отчёта нет: книгу финансов (GET book) на проводки раскладывает переходник
страницы (ddsDay, ddsRaw), остатки на границах периода — стопки книги, независимая сверка.

Исполняется настоящее: ручки книги через настоящее приложение aiohttp на базе в памяти —
подтверждение распределения (POST book/day/ok), оплата Барракуде (POST book/day/pay),
расходы, депозит и оплата из него, возврат депозита, выплаты, приходы, вывод крипты с
комиссией, переводы наличными и криптой (POST book/entry), зарплата из РП (POST
book/pay/out), книга месяца (GET book); раздача файлов (api_server.handle_static);
переходник страницы из owner/index.html (DDS_*, fbDayOf, ddsT, ddsDay, ddsRaw) и проводка
пакета owner/ledger.mjs (createReportSource) в node на ответах этих ручек; связка
страницы с модулем (ddsFirst, ddsHost, ddsLoad, ddsOpenDay, ddsOnState, ddsBackToSafe,
ddsBack, ddsRepaint, ddsDayTick, ddsEntrySync, ddsEntryDrop, ddsSafeEnter, ddsUnmount) —
в node на заглушках; проверка пакета tools/dds/verify.mjs — на owner/ledger.mjs и
owner/ambar-dds.mjs. Зарплата с рук водителя кладётся в базу напрямую той же записью,
что пишет ручка (ручке нужна смена водителя и его наличные за день).

  А. Контрольный пример пакета на настоящих ручках: декабрь наличными
     106 618 + 179 537 − 166 282 = 119 873; в РП− 15 операций на 55 555 — 24 000, 15 500
     и семь статей на 16 055; 16 декабря 120 373 − 200 − 300 = 119 873; выручки дней без
     подтверждения нет; у каждого дня и кармана остатки — как в книге.
  Б. День со множеством записей: очередь записи (выручка — минутой подтверждения, крипта
     по заказам — по одной, моментом заказа), переводы парами, вывод крипты с комиссией в
     филсах, депозит и возврат, зарплата с рук — не в отчёте, Барракуде сверх её стопки;
     дни без записей, с одной и с двумя; переход месяца.
  В. Раздача и файлы: .mjs — text/javascript без кэша, verify.mjs наружу не отдаётся;
     файлы пакета — как в пакете; страница подключает их один раз, прежнего отчёта нет.
  Г. Связка страницы с модулем.
  Д. verify.mjs пакета.
  Е. Чуткость: порчи сервера, раздачи и страницы ловятся пунктами.

    python3 tools/test_dds_report.py           (DDS_FAST=1 — без порч)
"""
import asyncio, hashlib, inspect, json, mimetypes, os, pathlib, re, shutil, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
# Пояс машины — не UTC (как у разработчика): время без пояса из базы должно читаться как UTC,
# иначе момент подтверждения и оплаты уезжает от времени записей (на сервере пояс — Etc/UTC).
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
logging.disable(logging.CRITICAL)

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
LEDGER = os.path.join(ROOT, "owner", "ledger.mjs")
МОДУЛЬ = os.path.join(ROOT, "owner", "ambar-dds.mjs")
СТИЛЬ = os.path.join(ROOT, "owner", "ambar-dds.css")
VERIFY = os.path.join(ROOT, "tools", "dds", "verify.mjs")
# хеши файлов пакета (строки BEGIN FILE пакета 17 дек 2026); ambar-dds.mjs — с единицей учёта
# в филсах (две строки), его хеша тут нет
ХЕШИ = {LEDGER: "98dd28fcef0546e40f5a66f0fc8391e0edb9223f6bcb68d3d97185700ee4d2a2",
        СТИЛЬ: "40101ad882bd71ec9db344634fa36216a28d92b65d6058a2adea6d9bcbc3e40b",
        VERIFY: "54725d3110692e4e0490ecc492648ccd1c99cfce63432c2764a91ba8aca8acd9"}
СТАРТ = "2026-12-08"
ДЕНЬ = ["2026-12-16"]
DUBAI = timezone(timedelta(hours=4))
# Районы — настоящие (имя из config_offices); в выводе — только код района
Р = [(o["name"], o["code"]) for o in OFFICES]
Б2 = "Аренда " + Р[1][0]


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
fr._biz_day = lambda *a, **k: ДЕНЬ[0]
staff.SENIOR_OPERATORS = []
staff.operators = lambda: []
staff.operator_names = lambda: []
staff.all_drivers = lambda: []
staff.all_driver_names = lambda: []
staff.roster_rows = lambda: []
staff.AWAY.clear()
staff.sync_away = _молча

# ── База ─────────────────────────────────────────────────────────────────────
СТАТЬИ = (  # id, имя, группа, вид, план
    ("OF", "Аренда офис", "rent", "office", 24000),
    ("B2", Б2, "rent", "", 15500),
    ("BEN", "Бензин", "auto", "pool", 8000),
    ("PROD", "Продукты", "home", "pool", 4000),
    ("HOZ", "Хоз. нужды", "home", "pool", 1000),
    ("SIM", "Sim", "sim", "pool", 1000),
    ("PARK", "Парковка", "auto", "pool", 1000),
    ("GAR", "Гараж и ТО", "auto", "pool", 3000),
)
_N = [0]


async def база(имя, рп, чп, б):
    _N[0] += 1
    db._db = AsyncMongoMockClient()[f"dds_{имя}_{_N[0]}"]
    await db.setting_set(cb.KEY, {"start_ts": int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp() * 1000),
                                  "open_aed": 0, "rate": 3.5})
    await fin_start.set_day(СТАРТ, "тест")
    await db.fin_month_set("2026-12", {"rp_open": рп, "np_open": чп, "safe_b_open": б, "budget_carried": True})
    for i, (lid, name, group, kind, plan) in enumerate(СТАТЬИ):
        await db.fin_budget_set({"_id": lid, "month": "2026-12", "name": name, "group": group, "kind": kind,
                                 "plan": plan, "period": 1, "next": "", "span": 0, "cur": "AED",
                                 "ord": i, "due": 0, "note": ""})


async def заказ(oid, ts, сумма, способ, **ещё):
    await db._db.orders.insert_one({"order_id": oid, "timestamp": ts, "status": "delivered", "total": сумма,
                                    "tip": 0, "office_id": OFFICES[0]["id"], "payment_method": способ,
                                    **({"paid": True} if способ == "crypto" else {}), **ещё})


async def с_клиентом(ход):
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
                отказы.append((path, body.get("day"), r.status, j.get("error")))
            return j

        async def книга(m):
            r = await cl.get("/api/owner/finance/book", params={"month": m}, headers=H)
            return await r.json()
        out = await ход(post, книга)
        out["отказы"] = отказы
        return out


# ── А. Контрольный пример пакета ─────────────────────────────────────────────
ДНИ_А = (  # день, наличными по заказам, Барракуде, РП+ наличными (ЧП+ — остаток)
    ("2026-12-08", 22000, 11000, 6000), ("2026-12-09", 25000, 12500, 6000), ("2026-12-10", 24000, 12000, 6000),
    ("2026-12-11", 26000, 13000, 6000), ("2026-12-12", 27000, 13500, 6000), ("2026-12-13", 28000, 14000, 6000),
    ("2026-12-14", 24000, 12000, 6000))
ЖДУТ_А = (("2026-12-15", 9000), ("2026-12-16", 5000))       # выручку ещё не распределили
КРИПТА_А = (("2026-12-09T08:15:00", 1000), ("2026-12-09T15:40:00", 500), ("2026-12-10T09:00:00", 1200),
            ("2026-12-16T11:00:00", 300))
РАСХОДЫ_А = (  # 15 операций из РП на 55 555: «Аренда офис» 24 000, Б2 15 500 и семь статей на 16 055
    ("2026-12-08", "OF", 24000), ("2026-12-08", "BEN", 2500), ("2026-12-09", "B2", 15500),
    ("2026-12-09", "PROD", 1800), ("2026-12-10", "HOZ", 700), ("2026-12-10", "SIM", 1000),
    ("2026-12-11", "BEN", 2300), ("2026-12-11", "PARK", 400), ("2026-12-12", "PROD", 1450),
    ("2026-12-12", "GAR", 2550), ("2026-12-13", "PARK", 455), ("2026-12-14", "BEN", 1900),
    ("2026-12-15", "", 500), ("2026-12-16", "HOZ", 200), ("2026-12-16", "PROD", 300))
ВЫПЛАТЫ_А = (("2026-12-10", "Тест-Первый", 12000), ("2026-12-12", "Тест-Второй", 9000),
             ("2026-12-14", "Тест-Третий", 7500), ("2026-12-15", "Тест-Владелец", 6227))
БАРРАКУДЕ_А = (("2026-12-09", 23500), ("2026-12-11", 25000), ("2026-12-13", 27500))
КОМИССИЯ_USDT = 1.3
КОМИССИЯ = round(round(КОМИССИЯ_USDT * 3.5, 2) * cb.FEE_OURS, 2)     # наша половина, AED


async def сценарий_А():
    ДЕНЬ[0] = "2026-12-16"
    await база("a", 60000, 42000, 4618)                    # в сейфе на начало учёта 106 618
    for день, нал, _, _ in ДНИ_А:
        await заказ("A-" + день, день + "T10:00:00", нал, "cash")
    for день, нал in ЖДУТ_А:
        await заказ("A-" + день, день + "T10:00:00", нал, "cash")
    for i, (ts, v) in enumerate(КРИПТА_А):
        await заказ(f"AC{i}", ts, v, "crypto")

    async def ход(post, книга):
        for день, _, б, рп in ДНИ_А:
            await post("book/day/ok", {"day": день, "aside": б, "collected": рп})
        for день, сумма in БАРРАКУДЕ_А:
            await post("book/day/pay", {"day": день, "pay": сумма, "src": "rp"})
        for день, lid, сумма in РАСХОДЫ_А:
            await post("book/entry", {"day": день, "book": "rp", "amount": сумма, "line": lid, "pay": "cash",
                                      "comment": "" if lid else "Тест-без статьи"})
        for день, кто, сумма in ВЫПЛАТЫ_А:
            await post("book/entry", {"day": день, "book": "np", "amount": сумма, "who": кто, "comment": "Тест-выплата"})
        await post("book/entry", {"day": "2026-12-12", "book": "in", "src": "crypto", "amount": 2000,
                                  "fee_usdt": КОМИССИЯ_USDT, "comment": "Из крипты"})
        await post("book/entry", {"day": "2026-12-13", "book": "in", "amount": 1537, "comment": "Тест-доложили"})
        # до начала учёта (8 декабря) — как на боевой базе: расход ложится только в факт бюджета,
        # стопки не трогает (выплату из ЧП до начала учёта сервер не берёт); в отчёте его нет
        await post("book/entry", {"day": "2026-12-03", "book": "rp", "amount": 999, "line": "BEN", "pay": "cash",
                                  "comment": "Тест-до учёта"})
        return {"книги": {"2026-12": await книга("2026-12")}}
    return await с_клиентом(ход)


# ── Б. День со множеством записей, переход месяца ────────────────────────────
async def сценарий_Б():
    ДЕНЬ[0] = "2026-12-16"
    await база("b", 10000, 5000, 1000)
    await заказ("B-cash", "2026-12-10T10:00:00", 10000, "cash")
    # крипта 10-го — в базе не по порядку времени; у одного заказа момент — когда приняли
    await заказ("BC1", "2026-12-10T19:45:00", 600, "crypto")
    await заказ("BC2", "2026-12-10T07:20:00", 1000, "crypto")
    await заказ("BC3", "2026-12-11T03:00:00", 400, "crypto")          # 07:00 по Дубаю — ещё сутки 10-го
    await заказ("BC4", "2026-12-10T05:00:00", 700, "crypto",           # создан в 09:00 по Дубаю (сутки 9-го),
                confirmed_at=datetime(2026, 12, 10, 10, 30, tzinfo=DUBAI))   # принят в 10:30 — сутки 10-го

    async def ход(post, книга):
        Д = "2026-12-10"
        await post("book/entry", {"day": Д, "book": "rp", "amount": 1000, "line": "BEN", "pay": "cash", "comment": "Тест-заправка"})
        await post("book/entry", {"day": Д, "book": "np", "amount": 500, "who": "Тест-Первый", "comment": "аванс"})
        await post("book/day/ok", {"day": Д, "aside": 5000, "collected": 3000})
        await post("book/entry", {"day": Д, "book": "rp", "amount": 300, "line": "SIM", "pay": "crypto"})
        await post("book/entry", {"day": Д, "book": "mv", "amount": 700, "from": "rp", "to": "np", "comment": "Тест-перевод"})
        await post("book/entry", {"day": Д, "book": "mv", "amount": 200, "from": "rp", "to": "np", "pay": "crypto"})
        await post("book/entry", {"day": Д, "book": "mv", "amount": 150, "from": "np", "to": "rp"})
        await post("book/entry", {"day": Д, "book": "mv", "amount": 250, "from": "b", "to": "rp"})
        await post("book/entry", {"day": Д, "book": "in", "src": "crypto", "amount": 800, "fee_usdt": КОМИССИЯ_USDT,
                                  "comment": "Из крипты"})
        await post("book/entry", {"day": Д, "book": "rp", "amount": 4.35, "line": "PARK", "pay": "cash"})
        деп = await post("book/entry", {"day": Д, "book": "rp", "amount": 2000, "line": "B2", "deposit": True,
                                        "comment": "Тест-депозит"})
        await post("book/entry", {"day": Д, "book": "rp", "amount": 3000, "line": "B2", "dep_use": 1500, "pay": "cash"})
        # зарплата с рук водителя — той же записью, что пишет POST book/pay/out с src hands
        await db.fin_entry_add({"_id": "HANDS1", "day": Д, "book": "rp", "amount": 400, "comment": "Зарплата",
                                "who": "Тест-Водитель", "line": "", "kind": "salary", "pay_month": "2026-12",
                                "pay": "hands", "src": "hands", "hands_day": Д, "by": "Тест",
                                "at": datetime.now(timezone.utc)})
        await post("book/pay/out", {"name": "Тест-Второй", "amount": 900, "day": Д})
        await post("book/day/pay", {"day": Д, "pay": 6500, "src": "mix", "rp": 500})
        await post("book/entry", {"day": Д, "book": "in", "amount": 300, "who": "Тест-Старший", "comment": "Тест-доложили"})
        await post("book/entry", {"day": Д, "book": "np", "amount": 100, "pay": "crypto", "who": "Тест-Владелец", "comment": "себе"})
        await post("book/entry", {"day": Д, "book": "in", "src": "deposit", "dep_of": деп.get("id") or "", "amount": 400,
                                  "lost": 100, "comment": "Тест-вернули"})
        # день с одной записью и день с двумя
        await post("book/entry", {"day": "2026-12-09", "book": "rp", "amount": 250, "line": "BEN", "pay": "cash"})
        await post("book/entry", {"day": "2026-12-11", "book": "np", "amount": 100, "who": "Тест-Первый"})
        await post("book/entry", {"day": "2026-12-11", "book": "rp", "amount": 50, "line": "PARK", "pay": "cash"})
        дек = await книга("2026-12")
        # переход месяца: сегодня — 2 января, записи 31 декабря, 1 и 2 января
        ДЕНЬ[0] = "2027-01-02"
        await post("book/entry", {"day": "2026-12-31", "book": "np", "amount": 100, "who": "Тест-Второй"})
        await post("book/entry", {"day": "2027-01-01", "book": "np", "amount": 200, "who": "Тест-Первый"})
        await post("book/entry", {"day": "2027-01-02", "book": "in", "amount": 50, "comment": "Тест-январь"})
        return {"книги": {"2026-12": дек},
                "январь": {"2026-12": await книга("2026-12"), "2027-01": await книга("2027-01")}}
    try:
        return await с_клиентом(ход)
    finally:
        ДЕНЬ[0] = "2026-12-16"


# ── В. Раздача ───────────────────────────────────────────────────────────────
async def раздача():
    app = web.Application()
    app.router.add_get("/{path:.+}", A.handle_static)
    out = {}
    настоящий = mimetypes.guess_type

    def без_mjs(url, strict=True):
        return (None, None) if str(url).endswith(".mjs") else настоящий(url, strict)
    async with TestClient(TestServer(app)) as cl:
        for p in ("/owner/ambar-dds.mjs", "/owner/ledger.mjs", "/owner/ambar-dds.css", "/tools/dds/verify.mjs"):
            r = await cl.get(p)
            out[p] = (r.status, (r.headers.get("Content-Type") or "").split(";")[0], r.headers.get("Cache-Control"),
                      hashlib.sha256(await r.read()).hexdigest())
        # mimetypes, который .mjs не знает (зависит от версии Python и /etc/mime.types)
        mimetypes.guess_type = без_mjs
        try:
            r = await cl.get("/owner/ambar-dds.mjs")
            out["без_mjs"] = (r.status, (r.headers.get("Content-Type") or "").split(";")[0])
        finally:
            mimetypes.guess_type = настоящий
    return out


# ── Узел: переходник страницы и проводка пакета ──────────────────────────────
def _fn(src, name):
    m = re.search(r"^(?:async )?function " + re.escape(name) + r"\(.*?\n\}\n", src, re.S | re.M)
    return m.group(0) if m else None


def _line(src, head):
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


def _const(src, head):
    m = re.search(r"^" + re.escape(head) + r".*?;\n", src, re.S | re.M)
    return m.group(0) if m else None


КУСКИ = (("const DDS = {", _const), ("const DDS_F = ", _line), ("const DDS_GRP = ", _line),
         ("const DDS_ACC = ", _line), ("const DDS_TO = ", _line), ("const DDS_FROM = ", _line),
         ("function fbDayOf(", _line), ("fbMonthAdd", _fn), ("ddsT", _fn), ("ddsDay", _fn), ("ddsRaw", _fn),
         ("ddsFirst", _fn), ("ddsHost", _fn), ("ddsLoad", _fn), ("ddsOpenDay", _fn), ("ddsOnState", _fn),
         ("ddsBackToSafe", _fn), ("ddsBack", _fn), ("ddsRepaint", _fn), ("ddsDayTick", _fn), ("ddsEntrySync", _fn),
         ("ddsEntryDrop", _fn), ("ddsSafeEnter", _fn), ("ddsUnmount", _fn))

УЗЕЛ = r"""
import fs from 'node:fs';
import {createReportSource, ordinal, iso} from '__LEDGER__';
const IN = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
// заглушки страницы
let TODAY = '2026-12-16';
function _dayIsoFor(){ return TODAY; }
function fbMonthNow(){ return _dayIsoFor(0).slice(0, 7); }
const FB = {months: {}, month: '2026-12'};
function fbBook(m){ return FB.months[m] || null; }
let SRC = {};
const LOADS = [];
// как fbApply: книга месяца, легшая в память, выбрасывает книги следующих месяцев
async function fbLoad(m){ LOADS.push(m); const b = SRC[m]; if(!b) return null; FB.months[m] = b;
  for(const k of Object.keys(FB.months)) if(k > m) delete FB.months[k]; return b; }
const NAV = {plain: false};
let ACC_VIEW = null;
const OPENED = [];
function accOpen(id){ OPENED.push([id, NAV.plain]); ACC_VIEW = id; }
let MOUNTS = 0;
function ddsEntryMount(){ MOUNTS++; }
/*КУСКИ*/
const out = {t: [ddsT('2026-12-10T06:30:00'), ddsT('2026-12-10T10:30:00+04:00'), ddsT('2026-12-10 06:30:00.123456'),
                 ddsT('2026-12-10T06:30:00.123'), ddsT('2026-12-10T06:30:00Z'), ddsT(''), ddsT('мусор')]};
const legs = es => es.map(e => [e.account, e.group, e.amount, e.category, e.note, e.person, e.deposit || 0,
                                e.transfer || '', e.id, e.order, e.day, e.posted]);
function rep(books, from, to, scope){
  try{
    const raw = ddsRaw(books, from, to);
    if(raw.status !== 'ready') return {status: raw.status};
    const lo = ordinal(from), hi = ordinal(to), m = createReportSource(raw, lo, hi)(lo, hi, scope);
    return {opening: m.opening, income: m.income, expense: m.expense, closing: m.closing,
            mismatches: m.mismatches.map(x => [x.title, x.diff]), pairs: m.pairs.length,
            counted: m.counted.map(e => [iso(e.day), e.account, e.group, e.amount, e.category, e.person, e.note]),
            raw_closing: raw.closing};
  }catch(e){ return {error: String(e && e.message || e)}; }
}
for(const [k, sc] of Object.entries(IN.scen)){
  const r = {days: {}, reps: {}};
  for(const b of Object.values(sc.books)) for(const d of b.days) if(!d.future){
    try{ r.days[d.day] = legs(ddsDay(d)); }catch(e){ r.days[d.day] = {error: String(e && e.message || e)}; }
  }
  for(const q of sc.reps) r.reps[q.join('|')] = rep(sc.books, q[0], q[1], q[2]);
  out[k] = r;
}
// связка страницы с модулем
async function glue(books){
  const G = {};
  let backs = 0, refreshes = 0, destroyed = 0;
  const entryRefresh = [];
  SRC = books; TODAY = '2027-01-02'; FB.month = '2027-01'; FB.months = {};
  try{
    const r = await ddsLoad({from: '2026-12-30', to: '2027-01-02'}, true);
    G.load = [LOADS.slice(), Object.keys(FB.months).sort(), r.status, Object.keys(DDS.used || {}).sort(), DDS.today];
  }catch(e){ G.load = ['ошибка', String(e.message)]; }
  const ac = new AbortController(); ac.abort();
  try{ await ddsLoad({from: '2027-01-01', to: '2027-01-02', signal: ac.signal}); G.abort = 'прочитал'; }catch(e){ G.abort = e.name; }
  try{ await ddsLoad({from: '2027-02-01', to: '2027-02-02'}); G.nobook = 'прочитал'; }catch(e){ G.nobook = 'отказ'; }
  FB.months = {'2027-01': books['2027-01']};
  G.first = ddsFirst();
  FB.months = {}; FB.month = '2027-01';
  G.first_nobook = ddsFirst();
  FB.months = {'2027-01': {...books['2027-01'], start_day: '2027-05-01'}};
  G.first_late = ddsFirst();
  FB.months = {'2027-01': books['2027-01']}; FB.month = '2026-12';
  const h = ddsHost({scope: 2, openDay: 'день'});
  G.host = [h.first, h.today, h.month, h.scope, h.openDay, typeof h.load, typeof h.onError];
  TODAY = '2027-01-03'; FB.month = '2027-01'; G.host_live = [h.today, h.month]; TODAY = '2027-01-02';
  DDS.scope = 0; FB.month = '2026-12'; OPENED.length = 0;
  ddsOpenDay();
  G.open = [DDS.initial, OPENED.slice(), FB.stackFrom];
  DDS.initial = null; FB.month = '2027-01';
  ddsOnState({view: 'month', month: '2026-12', scope: 1}); G.on = [FB.month];
  ddsOnState({view: 'month', month: '2027-02', scope: 1}); G.on.push(FB.month);
  ddsOnState({view: 'table', month: '2026-11', scope: 1}); G.on.push(FB.month);
  ddsOnState({view: 'day', month: '2026-11', scope: 1}); G.on.push(FB.month);
  DDS.scope = 1; OPENED.length = 0;
  ddsBackToSafe({view: 'day', scope: 2}); G.back = [DDS.scope, OPENED.slice(), NAV.plain];
  ddsBackToSafe({view: 'day', scope: 7}); G.back.push(DDS.scope);
  OPENED.length = 0; ddsSafeEnter(); G.enter = [DDS.scope, OPENED.slice()];
  DDS.api = {back(){ backs++; }, refresh(){ refreshes++; }, destroy(){ destroyed++; }};
  ACC_VIEW = 'finddc'; const b1 = ddsBack(); ACC_VIEW = 'finsafe'; const b2 = ddsBack();
  G.bk = [b1, b2, backs];
  FB.months = {'2026-12': books['2026-12'], '2027-01': books['2027-01']};
  DDS.used = {'2026-12': books['2026-12'], '2027-01': books['2027-01']};
  ddsRepaint(); G.repaint = [refreshes];
  FB.months['2027-01'] = {...books['2027-01']};
  ddsRepaint(); G.repaint.push(refreshes);
  refreshes = 0; DDS.today = '2027-01-02'; TODAY = '2027-01-02'; FB.month = '2027-01'; DDS.scope = 1;
  DDS.entry = {refresh(m, s){ entryRefresh.push([m, s]); return Promise.resolve(); }, destroy(){ destroyed++; }};
  DDS.entryRoot = {isConnected: true}; DDS.entryKey = {m: '2027-01', s: 1, b: fbBook('2027-01')};
  ddsDayTick(); G.tick = [[refreshes, entryRefresh.length]];
  TODAY = '2027-01-03';
  ddsDayTick(); G.tick.push([refreshes, entryRefresh.length, DDS.today]);
  TODAY = '2027-01-02'; entryRefresh.length = 0; MOUNTS = 0;
  DDS.entryKey = {m: '2027-01', s: 1, b: fbBook('2027-01')};
  ddsEntrySync(); G.sync = [entryRefresh.length];
  DDS.scope = 2; ddsEntrySync();
  FB.month = '2026-12'; ddsEntrySync();
  FB.months['2026-12'] = {...books['2026-12']}; ddsEntrySync();
  ddsEntrySync(true);
  G.sync.push(entryRefresh.slice(), MOUNTS);
  DDS.entryRoot = {isConnected: false}; ddsEntrySync(); G.sync.push(MOUNTS);
  destroyed = 0; const seq = DDS.seq;
  ddsUnmount(); G.unmount = [destroyed, DDS.api, DDS.entry, DDS.entryRoot, DDS.seq - seq];
  return G;
}
out.glue = await glue(IN.glue);
console.log(JSON.stringify(out));
"""


def узел(вход, src):
    куски, нет = [], []
    for имя, f in КУСКИ:
        кусок = f(src, имя)
        if not кусок:
            нет.append(имя)
        куски.append(кусок or "")
    if нет:
        return {"нет": нет}
    код = (УЗЕЛ.replace("__LEDGER__", pathlib.Path(LEDGER).resolve().as_uri())
           .replace("/*КУСКИ*/", "\n".join(куски)))
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "t.mjs"), "w", encoding="utf-8") as f:
            f.write(код)
        with open(os.path.join(tmp, "in.json"), "w", encoding="utf-8") as f:
            json.dump(вход, f, ensure_ascii=False)
        r = subprocess.run(["node", os.path.join(tmp, "t.mjs"), os.path.join(tmp, "in.json")],
                           capture_output=True, text=True, timeout=120)
    if r.returncode:
        return {"упал": r.stderr[-600:]}
    return json.loads(r.stdout)


def _дни(a, b):
    d, out = datetime.strptime(a, "%Y-%m-%d"), []
    while d.strftime("%Y-%m-%d") <= b:
        out.append(d.strftime("%Y-%m-%d"))
        d += timedelta(days=1)
    return out


def запросы_узла(Ф):
    дни_а = _дни("2026-12-01", "2026-12-16")
    реп_а = [[d, d, s] for d in дни_а for s in (0, 1, 2)] + [
        ["2026-12-08", "2026-12-16", s] for s in (0, 1, 2)] + [["2026-12-01", "2026-12-16", s] for s in (0, 1, 2)]
    реп_б = [[d, d, s] for d in дни_а for s in (0, 1, 2)] + [["2026-12-08", "2026-12-16", s] for s in (0, 1, 2)]
    реп_я = [[a, b, s] for a, b in (("2026-12-30", "2027-01-02"), ("2027-01-01", "2027-01-02"), ("2026-12-31", "2026-12-31"),
                                    ("2027-01-01", "2027-01-01"), ("2027-01-02", "2027-01-02"), ("2026-12-08", "2026-12-31"))
             for s in (0, 1, 2)]
    return {"scen": {"А": {"books": Ф["А"]["книги"], "reps": реп_а},
                     "Б": {"books": Ф["Б"]["книги"], "reps": реп_б},
                     "Я": {"books": Ф["Б"]["январь"], "reps": реп_я}},
            "glue": Ф["Б"]["январь"]}


# ── Проверки ─────────────────────────────────────────────────────────────────
def AED(v):
    return v / 100 if isinstance(v, int) and v % 100 else (v // 100 if isinstance(v, int) else v)


def _день(b, d):
    return next((r for r in b["days"] if r["day"] == d), {})


ISO = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d{1,6})?$")


def проверки_А(Ф, У):
    раздел("── А. Контрольный пример пакета: декабрь наличными 106 618 + 179 537 − 166 282 = 119 873 ──")
    a, у = Ф["А"], У.get("А") or {}
    eq("все записи сценария приняты ручками", a["отказы"], [])
    b = a["книги"]["2026-12"]
    eq("учёт — с 8 декабря (start_day книги)", b.get("start_day"), СТАРТ)
    ok = {d: _день(b, d).get("ok_at") or "" for d, *_ in ДНИ_А}
    eq("у подтверждённых дней — момент подтверждения (UTC, как pay_at)", sorted(d for d, t in ok.items() if not ISO.match(t)), [])
    eq("у дней без подтверждения момента нет", [_день(b, d).get("ok_at") for d, _ in ЖДУТ_А], ["", ""])
    eq("у оплаты Барракуде — момент оплаты", [bool(ISO.match(_день(b, d).get("pay_at") or "")) for d, _ in БАРРАКУДЕ_А], [True] * 3)
    eq("крипта 9 декабря — каждая оплата с моментом заказа, по времени", _день(b, "2026-12-09").get("cr_at"),
       [["2026-12-09T08:15:00", 1000], ["2026-12-09T15:40:00", 500]])
    r = (у.get("reps") or {})
    м1 = r.get("2026-12-08|2026-12-16|1") or {}
    eq("наличные за декабрь (с 8-го по сегодня): начало + приход + расход = конец",
       tuple(AED(м1.get(k)) for k in ("opening", "income", "expense", "closing")), (106618, 179537, -166282, 119873))
    eq("…и сходится со стопками книги на 16 декабря — расхождений нет", м1.get("mismatches"), [])
    м0 = r.get("2026-12-01|2026-12-16|1") or {}
    eq("с 1 декабря (дни до учёта — без движений, начало — открытие месяца) — те же числа",
       tuple(AED(м0.get(k)) for k in ("opening", "income", "expense", "closing", "mismatches")),
       (106618, 179537, -166282, 119873, []))
    рм = [e for e in (м1.get("counted") or []) if e[1] == "rp" and e[2] == "РП−"]
    eq("в РП− 15 операций на 55 555", (len(рм), AED(sum(e[3] for e in рм))), (15, -55555))
    по = {}
    for e in рм:
        по[e[4]] = по.get(e[4], 0) + e[3]
    крупные = {k: AED(v) for k, v in по.items() if k in ("Аренда офис", Б2)}
    прочие = {k: AED(v) for k, v in по.items() if k not in ("Аренда офис", Б2)}
    eq("две крупные статьи — 24 000 и 15 500", крупные, {"Аренда офис": -24000, Б2: -15500})
    eq("остальные семь статей дают 16 055", (len(прочие), sum(прочие.values())), (7, -16055))
    eq("…по статьям, расход без статьи — «Вне плана»", прочие,
       {"Бензин": -6700, "Продукты": -3550, "Хоз. нужды": -900, "Sim": -1000, "Парковка": -855, "Гараж и ТО": -2550,
        "Вне плана": -500})
    м16 = r.get("2026-12-16|2026-12-16|1") or {}
    eq("16 декабря: из 120 373 после двух расходов на 200 и 300 остаётся 119 873",
       (AED(м16.get("opening")), [(e[4], AED(e[3])) for e in м16.get("counted") or []], AED(м16.get("closing")), м16.get("mismatches")),
       (120373, [("Хоз. нужды", -200), ("Продукты", -300)], 119873, []))
    выручка = {d: [e for e in (у.get("days") or {}).get(d) or [] if e[3] in ("Из выручки", "Остаток выручки")]
               for d in _дни("2026-12-08", "2026-12-16")}
    eq("расход до начала учёта (3 декабря) в книге есть, в отчёте его нет",
       (sorted(x["day"] for x in b["days"] if x["day"] < СТАРТ and (x.get("expenses") or [])),
        [d for d, es in (у.get("days") or {}).items() if d < СТАРТ and es]), (["2026-12-03"], []))
    eq("строк выручки 15 и 16 декабря (распределение не подтверждено) нет", (выручка.get("2026-12-15"), выручка.get("2026-12-16")), ([], []))
    eq("у подтверждённых дней — по три: Барракуде, в РП+, остаток в ЧП+ (в сумме — выручка дня)",
       [(d, [AED(e[2]) for e in выручка.get(d) or []]) for d, *_ in ДНИ_А],
       [(d, [б, рп, нал - б - рп]) for d, нал, б, рп in ДНИ_А])
    вып = [(e[5], AED(e[3])) for e in м1.get("counted") or [] if e[2] == "ЧП−"]
    eq("ЧП− — выплаты с получателем", вып, [(кто, -сумма) for _, кто, сумма in ВЫПЛАТЫ_А])
    eq("Барракуда− — три оплаты на 76 000", [AED(e[3]) for e in м1.get("counted") or [] if e[2] == "Барракуда−"],
       [-сумма for _, сумма in БАРРАКУДЕ_А])
    eq("Доп РП+ — вывод крипты в наличные и приход в фонд",
       [(e[4], AED(e[3])) for e in м1.get("counted") or [] if e[2] == "Доп РП+"], [("Из крипты", 2000), ("Тест-доложили", 1537)])
    м2 = r.get("2026-12-08|2026-12-16|2") or {}
    eq("крипта: по заказам 3 000, вывод 2 000 и наша половина комиссии — расходом «Вне плана» в филсах",
       (AED(м2.get("income")), [(e[4], e[6], AED(e[3])) for e in м2.get("counted") or [] if e[3] < 0], м2.get("mismatches")),
       (3000, [("Вывод в наличные", "", -2000), ("Вне плана", "Комиссия за вывод крипты", -КОМИССИЯ)], []))
    плохие = [k for k, v in r.items() if v.get("error") or v.get("status") or v.get("mismatches")]
    eq("каждый день с 1 по 16 декабря, каждый срез и период — остатки сходятся со стопками книги", плохие, [])
    eq("все проводки — проведены, у каждой своя очередь в дне",
       sorted({(e[11], e[9] == i) for d, es in (у.get("days") or {}).items() if isinstance(es, list) for i, e in enumerate(es)}),
       [(True, True)])


def проверки_Б(Ф, У):
    раздел("── Б. День со множеством записей: очередь, пары, филсы, депозит, с рук, переход месяца ──")
    бб, у = Ф["Б"], У.get("Б") or {}
    eq("все записи сценария приняты ручками", бб["отказы"], [])
    b = бб["книги"]["2026-12"]
    д10 = _день(b, "2026-12-10")
    eq("крипта 10-го — каждая оплата своим моментом (принят, иначе создан), по времени, в UTC",
       д10.get("cr_at"), [["2026-12-10T06:30:00", 700], ["2026-12-10T07:20:00", 1000], ["2026-12-10T19:45:00", 600],
                          ["2026-12-11T03:00:00", 400]])
    eq("у дня — момент подтверждения и оплаты Барракуде", (bool(ISO.match(д10.get("ok_at") or "")), bool(ISO.match(д10.get("pay_at") or ""))),
       (True, True))
    ноги = (у.get("days") or {}).get("2026-12-10")
    if not isinstance(ноги, list):
        eq("день раскладывается на проводки", ноги, [])
        return
    КР = "Крипта по заказам"
    ждём = [
        ("rpCoin", "РП+", 700, КР), ("rpCoin", "РП+", 1000, КР), ("rpCoin", "РП+", 600, КР), ("rpCoin", "РП+", 400, КР),
        ("rp", "РП−", -1000, "Бензин"),
        ("profit", "ЧП−", -500, "Выплата"),
        ("barra", "Барракуда+", 5000, "Из выручки"), ("rp", "РП+", 3000, "Из выручки"),
        ("profit", "ЧП+", AED(round((д10.get("np_plus") or 0) * 100)), "Остаток выручки"),
        ("rpCoin", "РП−", -300, "Sim"),
        ("rp", "РП−", -700, "Перевод в ЧП"), ("profit", "ЧП+", 700, "Перевод из РП"),
        ("rpCoin", "РП−", -200, "Перевод в ЧП"), ("profitCoin", "ЧП+", 200, "Перевод из РП"),
        ("profit", "ЧП−", -150, "Перевод в РП"), ("rp", "Доп РП+", 150, "Перевод из ЧП"),
        ("barra", "Барракуда−", -250, "Перевод в РП"), ("rp", "Доп РП+", 250, "Перевод из Барракуды"),
        ("rpCoin", "РП−", -800, "Вывод в наличные"), ("rp", "Доп РП+", 800, "Из крипты"),
        ("rpCoin", "РП−", -КОМИССИЯ, "Вне плана"),
        ("rp", "РП−", -4.35, "Парковка"),
        ("rp", "РП−", -2000, "Депозит · " + Б2),
        ("rp", "РП−", -1500, Б2),
        ("rp", "РП−", -900, "Зарплата"),
        ("barra", "Барракуда−", -5750, "Оплата Барракуде"), ("rp", "РП−", -500, "Барракуде сверх её стопки"),
        ("profit", "ЧП−", -250, "Барракуде сверх её стопки"),
        ("rp", "Доп РП+", 300, "Тест-доложили"),
        ("profitCoin", "ЧП−", -100, "Выплата"),
        ("rp", "Доп РП+", 400, "Возврат депозита"),
    ]
    eq("остаток выручки в ЧП+ — 10 000 − 5 000 − 3 000", д10.get("np_plus"), 2000)
    eq("10 декабря — в очереди записи: крипта по заказам временем заказов, выручка — минутой подтверждения",
       [(e[0], e[1], AED(e[2]), e[3]) for e in ноги], ждём)
    кто = {e[3]: (e[4], e[5], AED(e[6])) for e in ноги if e[3] in ("Выплата", "Бензин", "Зарплата", "Тест-доложили", Б2, "Вне плана", "Возврат депозита")}
    eq("у записей — комментарий, у выплат и прихода — кто, у оплаты из депозита — покрытое депозитом",
       кто, {"Выплата": ("себе", "Тест-Владелец", 0), "Бензин": ("Тест-заправка", "", 0),
             "Зарплата": ("Тест-Второй · Зарплата", "Тест-Второй", 0), "Тест-доложили": ("Тест-Старший", "Тест-Старший", 0),
             Б2: ("", "", 1500), "Вне плана": ("Комиссия за вывод крипты", "", 0),
             "Возврат депозита": ("Тест-вернули", "", 0)})
    eq("первая выплата — «аванс» Тест-Первому", [(e[4], e[5]) for e in ноги if e[1] == "ЧП−" and e[2] == -50000], [("аванс", "Тест-Первый")])
    пары = {}
    for i, e in enumerate(ноги):
        if e[7]:
            пары.setdefault(e[7], []).append((i, e[2]))
    eq("переводы — по две стороны с общей меткой, рядом, сначала откуда", sorted(
        (len(v), v[1][0] - v[0][0] if len(v) == 2 else None, v[0][1] < 0, sum(x[1] for x in v)) for v in пары.values()),
        [(2, 1, True, 0)] * 5)
    eq("зарплаты с рук водителя в отчёте нет", [e for e in ноги if e[5] == "Тест-Водитель"], [])
    eq("суммы — в филсах: комиссия и парковка не округлены", sorted(e[2] for e in ноги if e[2] % 100),
       sorted([-round(КОМИССИЯ * 100), -435]))
    дни = у.get("days") or {}
    eq("8 декабря — день без записей, 9-го — с одной, 11-го — с двумя",
       (дни.get("2026-12-08"), [(e[3], AED(e[2])) for e in дни.get("2026-12-09") or []],
        [(e[3], AED(e[2])) for e in дни.get("2026-12-11") or []]),
       ([], [("Бензин", -250)], [("Выплата", -100), ("Парковка", -50)]))
    r = у.get("reps") or {}
    д8 = r.get("2026-12-08|2026-12-08|0") or {}
    eq("день без записей — начало = конец, прихода и расхода нет",
       (д8.get("opening") == д8.get("closing"), д8.get("income"), д8.get("expense"), д8.get("mismatches")), (True, 0, 0, []))
    плохие = [k for k, v in r.items() if v.get("error") or v.get("status") or v.get("mismatches")]
    eq("каждый день и период декабря, каждый срез — остатки сходятся со стопками книги", плохие, [])
    я = (У.get("Я") or {}).get("reps") or {}
    плохие = [k for k, v in я.items() if v.get("error") or v.get("status") or v.get("mismatches")]
    eq("переход месяца: с 30 декабря по 2 января, январь от его открытия, 31 декабря — остатки сходятся", плохие, [])
    я1, д31 = я.get("2027-01-01|2027-01-02|1") or {}, я.get("2026-12-31|2026-12-31|1") or {}
    eq("начало января — конец 31 декабря (открытие месяца — перенос)", (я1.get("opening"), я1.get("opening") == д31.get("closing")),
       (д31.get("closing"), True))
    eq("январские записи — в январе", [(e[0], e[4], AED(e[3])) for e in (я.get("2026-12-30|2027-01-02|1") or {}).get("counted") or []],
       [("2026-12-31", "Выплата", -100), ("2027-01-01", "Выплата", -200), ("2027-01-02", "Тест-январь", 50)])


def проверки_раздачи(Ф):
    раздел("── В. Раздача: модуль — text/javascript без кэша, проверка пакета наружу не отдаётся ──")
    р = Ф["раздача"]
    for p, f in (("/owner/ambar-dds.mjs", МОДУЛЬ), ("/owner/ledger.mjs", LEDGER)):
        eq(f"{p} — 200, text/javascript, с перепроверкой, тот же файл", р.get(p),
           (200, "text/javascript", "no-cache", hashlib.sha256(open(f, "rb").read()).hexdigest()))
    eq("/owner/ambar-dds.css — 200, text/css, с перепроверкой", (р.get("/owner/ambar-dds.css") or ())[:3], (200, "text/css", "no-cache"))
    eq("tools/dds/verify.mjs наружу не отдаётся", (р.get("/tools/dds/verify.mjs") or ())[:1], (404,))
    eq("тип модуля ставит сервер, даже если mimetypes .mjs не знает", р.get("без_mjs"), (200, "text/javascript"))


def проверки_связки(У):
    раздел("── Г. Связка страницы с модулем ──")
    G = У.get("glue") or {}
    T0 = int(datetime(2026, 12, 10, 6, 30, tzinfo=timezone.utc).timestamp()) * 1_000_000
    eq("момент записи: без пояса — UTC, с поясом — то же мгновение, доли секунды — до микросекунд; нет — null",
       У.get("t"), [T0, T0, T0 + 123456, T0 + 123000, T0, None, None])
    eq("период через два месяца: книги — по порядку месяцев, в памяти остаются обе, отчёт помнит, по каким строился",
       G.get("load"), [["2026-12", "2027-01"], ["2026-12", "2027-01"], "ready", ["2026-12", "2027-01"], "2027-01-02"])
    eq("отменённая загрузка — AbortError, без книги — отказ, а не нули", (G.get("abort"), G.get("nobook")), ("AbortError", "отказ"))
    eq("первый день учёта — из книги; книги нет — первое число месяца; позже сегодняшнего — сегодня",
       (G.get("first"), G.get("first_nobook"), G.get("first_late")), ("2026-12-08", "2027-01-01", "2027-01-02"))
    eq("host: первый день, рабочий день, месяц финансов, срез, свои колбэки", G.get("host"),
       ["2026-12-08", "2027-01-02", "2026-12", 2, "день", "function", "function"])
    eq("host читает рабочий день и месяц при каждом обращении", G.get("host_live"), ["2027-01-03", "2027-01"])
    eq("карточка «Сейфа» → сегодняшний рабочий день, месяц «Сейфа», срез карточки; назад потом — в «Сейф»",
       G.get("open"), [{"view": "day", "from": "2027-01-02", "to": "2027-01-02", "month": "2026-12", "scope": 0},
                       [["finddc", False]], "finsafe"])
    eq("месяц на странице отчёта — общий месяц финансов; будущий, таблица и день — не трогают",
       G.get("on"), ["2026-12", "2026-12", "2026-12", "2026-12"])
    eq("назад из дня — в «Сейф» со срезом отчёта, без второго отклика; неверный срез не берётся",
       G.get("back"), [2, [["finsafe", True]], False, 2])
    eq("вход в «Сейф» с «Финансов» — снова наличные", G.get("enter"), [1, [["finsafe", False]]])
    eq("стрелка оболочки на отчёте — один шаг модуля, вне отчёта — мимо", G.get("bk"), [True, False, 1])
    eq("перерисовка раздела: книги те же — отчёт не трогается, книга поменялась — перечитывается", G.get("repaint"), [0, 1])
    eq("новые рабочие сутки — перечитываются и отчёт, и карточка", G.get("tick"), [[0, 0], [1, 1, "2027-01-03"]])
    eq("карточка: без перемен — не перечитывается; срез, месяц, книга, новые сутки — перечитывается; снятая — ставится заново",
       G.get("sync"), [0, [["2027-01", 2], ["2026-12", 2], ["2026-12", 2], ["2026-12", 2]], 0, 1])
    eq("уход с отчёта — модуль и карточка сняты, старые ответы не дорисуются", G.get("unmount"), [2, None, None, None, 1])


def проверки_файлов():
    раздел("── В2. Файлы пакета и страница ──")
    eq("ledger.mjs, ambar-dds.css и verify.mjs — байт в байт как в пакете",
       {os.path.basename(f): hashlib.sha256(open(f, "rb").read()).hexdigest() == h for f, h in ХЕШИ.items()},
       {"ledger.mjs": True, "ambar-dds.css": True, "verify.mjs": True})
    mod = open(МОДУЛЬ, encoding="utf-8").read()
    eq("модуль — с единицей учёта в филсах (UNIT = 100)", "const UNIT=100;" in mod, True)
    src = open(СТРАНИЦА, encoding="utf-8").read()
    head = src[:src.index("</head>")] if "</head>" in src else ""
    eq("стиль пакета подключён один раз, в шапке страницы",
       (src.count('href="ambar-dds.css"'), head.count('<link rel="stylesheet" href="ambar-dds.css">')), (1, 1))
    eq("модуль импортируется в одном месте, проверка пакета на страницу не попала",
       (src.count("import('./ambar-dds.mjs'"), "verify.mjs" in src), (1, False))
    eq("прежнего отчёта нет: ни раскладки, ни блока неподтверждённой выручки",
       [w for w in ("fbDdcParts", "fbDdcTable", "cfdBodyHtml", "cfdShell", "cf-wait", "finDdcCard", "#ambar-cashflow-day") if w in src], [])
    eq("на «Сейфе» — пустой слот карточки, отчёт ставит свой в середину раздела",
       (src.count('<div id="af-dds"></div>'), "#ambar-safe #af-dds" in src), (2, True))


def проверка_пакета():
    раздел("── Д. verify.mjs пакета — на файлах приложения ──")
    with tempfile.TemporaryDirectory() as tmp:
        for f in (LEDGER, МОДУЛЬ, VERIFY):
            shutil.copy(f, tmp)
        r = subprocess.run(["node", os.path.join(tmp, "verify.mjs")], capture_output=True, text=True, timeout=120, cwd=tmp)
    eq("node verify.mjs проходит", (r.returncode, "проверки пройдены" in r.stdout), (0, True))


async def сценарии():
    return {"А": await сценарий_А(), "Б": await сценарий_Б(), "раздача": await раздача()}


def проверки(Ф, src=None):
    У = узел(запросы_узла(Ф), src if src is not None else open(СТРАНИЦА, encoding="utf-8").read())
    if У.get("нет") or У.get("упал"):
        eq("куски страницы нашлись и исполнились", У.get("нет") or У.get("упал"), None)
        return
    проверки_А(Ф, У)
    проверки_Б(Ф, У)
    проверки_раздачи(Ф)
    проверки_связки(У)


# ── Е. Чуткость ──────────────────────────────────────────────────────────────
def _подмена(mod, имя, a, b):
    было = getattr(mod, имя)
    src = inspect.getsource(было)
    assert src.count(a) == 1, (имя, a, src.count(a))
    exec(compile(src.replace(a, b), имя + "_mut", "exec"), mod.__dict__)
    return было


ПОРЧИ = (
    ("момент подтверждения не передаётся", fr, "build",
     'ok_at=_utc_iso(m["ok_at"]) if isinstance(m.get("ok_at"), datetime) and r["ok"] else "",', 'ok_at="",'),
    ("оплаты крипты по заказам не передаются", fr, "build", 'cr_at=meta[d]["cr_at"],', "cr_at=[],"),
    ("крипта по заказам — без моментов", cb, "orders_by_day", "at.setdefault(day, []).append([_order_ts(o), v])", "pass"),
    ("момент крипты — когда создан, а не когда приняли", cb, "_order_ts", "t = bizday.order_at(o)", 't = o.get("timestamp")'),
    ("крипта дня — в порядке базы, а не по времени", fr, "build",
     "cr_at=sorted(cr_at_days.get(d) or [], key=lambda x: str(x[0])) if cr_on else []",
     "cr_at=list(cr_at_days.get(d) or []) if cr_on else []"),
    ("время из базы без пояса — поясом машины", fr, "_utc_iso",
     "    if dt.tzinfo is None:\n        dt = dt.replace(tzinfo=timezone.utc)\n", ""),
    ("тип .mjs не ставится сервером", A, "handle_static", 'if filepath.suffix == ".mjs":\n        mime = "text/javascript"', "pass"),
    ("модуль — в кэше на сутки", A, "handle_static", ' or filepath.suffix == ".mjs"', ""),
)

ПОРЧИ_СТРАНИЦЫ = (
    # переходник
    ("выручка дня без подтверждения — в отчёте", "  if(d.counted){\n    const t = ddsT(d.ok_at);", "  if(true){\n    const t = ddsT(d.ok_at);"),
    ("записи до начала учёта — в отчёте", "  if(!d || d.before) return [];", "  if(!d) return [];"),
    ("зарплата с рук водителя — в отчёте", "    if(e.pay === 'hands') continue;\n", ""),
    ("покрытое депозитом — тоже из сейфа", "const use = e.deposit ? 0 : Math.max(0, Math.min(n(e.dep_use), n(e.amount)));", "const use = 0;"),
    ("расход криптой — наличными", "one(ddsT(e.at), 3, e.pay === 'crypto' ? 'rpCoin' : 'rp',", "one(ddsT(e.at), 3, 'rp',"),
    ("выплата криптой — наличными", "one(ddsT(e.at), 4, e.pay === 'crypto' ? 'profitCoin' : 'profit',", "one(ddsT(e.at), 4, 'profit',"),
    ("выручка — в начале дня, а не минутой подтверждения", "    const t = ddsT(d.ok_at);\n", "    const t = null;\n"),
    ("оплата Барракуде — в начале дня", "  { const t = ddsT(d.pay_at);", "  { const t = null;"),
    ("крипта по заказам — одной строкой", "if(cr && crs.length && crs.reduce(", "if(false && crs.reduce("),
    ("момент без долей секунды", "* 1000 + +(m[7] || '').padEnd(6, '0');", "* 1000;"),
    ("пояс момента не учитывается", "if(m[8] && m[8] !== 'Z'){", "if(false){"),
    ("филсы — вниз, а не до ближайшего", "const DDS_F = v => Math.round((+v || 0) * 100);", "const DDS_F = v => Math.floor((+v || 0) * 100);"),
    ("начало периода — стопки того же дня", "const prev = fb.days[fb.days.indexOf(fd) - 1]", "const prev = fb.days[fb.days.indexOf(fd)]"),
    ("конец периода — стопки первого дня",
     "const closing = {cash: DDS_F(td.stack_total), rpCoin: DDS_F(td.stack_rp_cr), profitCoin: DDS_F(td.stack_np_cr)};",
     "const closing = {cash: DDS_F(fd.stack_total), rpCoin: DDS_F(fd.stack_rp_cr), profitCoin: DDS_F(fd.stack_np_cr)};"),
    ("открытие месяца без ЧП", "DDS_F(o.safe_b_open) + DDS_F(o.rp_open) + DDS_F(o.np_open)", "DDS_F(o.safe_b_open) + DDS_F(o.rp_open)"),
    ("вторая сторона перевода — без общей метки", "leg(ta, a, {id: id + ':in', transfer: id,", "leg(ta, a, {id: id + ':in',"),
    ("перевод в наличную РП — в «РП+», а не в «Доп РП+»", "note: o.note, plus: 'Доп РП+'})]);", "note: o.note})]);"),
    ("Барракуде из РП сверх её стопки — не видно", "leg('rp', -F(d.pay_rp), {id: 'pay:rp:' + day", "leg('rp', 0, {id: 'pay:rp:' + day"),
    ("расход без статьи — не «Вне плана»", "(e.kind_t || e.line_name || 'Вне плана')", "(e.kind_t || e.line_name || 'Без статьи')"),
    ("депозит — без пометки «Депозит ·»", "(e.deposit ? 'Депозит · ' : '')", "''"),
    ("у выплаты нет получателя", "note: e.comment, person: e.who});", "note: e.comment});"),
    ("возврат депозита — как приход в фонд", "{id, category: e.src === 'deposit' ? 'Возврат депозита' : (e.comment || 'Приход в фонд')",
     "{id, category: (e.comment || 'Приход в фонд')"),
    # связка
    ("книги месяцев — с последнего", "for(let m = from.slice(0, 7); m <= to.slice(0, 7); m = fbMonthAdd(m, 1)){",
     "for(let m = to.slice(0, 7); m >= from.slice(0, 7); m = fbMonthAdd(m, -1)){"),
    ("отмена загрузки не слышна", "    if(sig && sig.aborted){ const e = new Error('Отменено'); e.name = 'AbortError'; throw e; }\n", ""),
    ("книги нет — нули", "    if(!b || !Array.isArray(b.days)) throw new Error('Нет книги месяца');\n", ""),
    ("первый день учёта — и позже сегодняшнего", "  return f > t ? t : f;\n", "  return f;\n"),
    ("карточка — месяц сегодняшнего дня, а не «Сейфа»", "month: s.month || FB.month || fbMonthNow(),", "month: s.month || fbMonthNow(),"),
    ("из «Сейфа» — не сегодняшний рабочий день", "from: s.from || t, to: s.to || s.from || t,",
     "from: s.from || (FB.month || fbMonthNow()) + '-01', to: s.to || s.from || t,"),
    ("месяц отчёта — и будущий", "if(s && s.view === 'month' && /^\\d{4}-\\d\\d$/.test(s.month || '') && s.month <= fbMonthNow()) FB.month = s.month;",
     "if(s && s.view === 'month' && /^\\d{4}-\\d\\d$/.test(s.month || '')) FB.month = s.month;"),
    ("общий месяц меняют и таблица, и день", "if(s && s.view === 'month' && /^", "if(s && /^"),
    ("назад в «Сейф» — без среза отчёта", "  if(s && [0, 1, 2].includes(s.scope)) DDS.scope = s.scope;\n", ""),
    ("назад в «Сейф» — второй отклик", "  NAV.plain = true;\n  try{ accOpen('finsafe'); }finally{ NAV.plain = false; }", "  accOpen('finsafe');"),
    ("вход в «Сейф» — срез прошлого раза", "function ddsSafeEnter(){\n  DDS.scope = 1;\n", "function ddsSafeEnter(){\n"),
    ("стрелка назад — и вне отчёта", "if(!DDS.api || ACC_VIEW !== 'finddc') return false;", "if(!DDS.api) return false;"),
    ("перерисовка — каждый раз", "  if(u && Object.keys(u).every(m => FB.months[m] === u[m])) return;\n", ""),
    ("новые сутки — карточка не перечитывается", "  if(DDS.entry) ddsEntrySync(true);\n", ""),
    ("карточка перечитывается при каждой перерисовке «Сейфа»",
     "    if(!force && b && k && k.m === m && k.s === DDS.scope && k.b === b) return;\n", ""),
    ("уход с отчёта — модуль не снимается", "  if(DDS.api){ try{ DDS.api.destroy(); }catch(e){} DDS.api = null; }\n", ""),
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
    раздел("── Е. Порчи сервера и раздачи: каждую ловят пункты ──")

    async def прогон():
        проверки(await сценарии())
    for имя, mod, функция, a, b in ПОРЧИ:
        было = _подмена(mod, функция, a, b)
        try:
            поймано, упал = await _тихо(прогон)
        finally:
            setattr(mod, функция, было)
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)
    A.PUBLIC_EXTS.discard(".mjs")
    try:
        поймано, упал = await _тихо(прогон)
    finally:
        A.PUBLIC_EXTS.add(".mjs")
    eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): .mjs — не в списке раздаваемых", поймано > 0 and not упал, True)
    поймано, упал = await _тихо(прогон)
    eq("после возврата правил сценарий снова чистый", (поймано, упал), (0, ""))
    раздел("── Е2. Порчи страницы: каждую ловят пункты ──")
    чистая = open(СТРАНИЦА, encoding="utf-8").read()
    for имя, a, b in ПОРЧИ_СТРАНИЦЫ:
        if чистая.count(a) != 1:
            eq(f"образец порчи встречается на странице один раз: {имя}", чистая.count(a), 1)
            continue
        испорчена = чистая.replace(a, b)

        async def прогон_стр():
            проверки(Ф, испорчена)
        поймано, упал = await _тихо(прогон_стр)
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)


async def main():
    Ф = await сценарии()
    проверки(Ф)
    проверки_файлов()
    проверка_пакета()
    if FAIL or os.environ.get("DDS_FAST"):
        print("── Е. порчи не гонялись" + (": сценарий не прошёл ──" if FAIL else " (DDS_FAST) ──"))
    else:
        await поломки(Ф)
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
