"""«Бюджет» — все экраны пакета AMBAR-Бюджет-все-экраны (17 дек 2026), встроенные в STAR: модуль пакета
owner/ambar-budget.mjs (с owner/data.mjs и owner/ambar-budget.css, байт в байт как в пакете) и переходник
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
  Е. Чуткость: порчи сервера и страницы ловятся пунктами.

    python3 tools/test_budget_module.py           (BUD_FAST=1 — без порч)
"""
import asyncio, hashlib, inspect, json, os, pathlib, re, sys, tempfile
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
# хеши файлов пакета (строки BEGIN FILE пакета 17 дек 2026)
ХЕШИ = {МОДУЛЬ: "c323549ec792f6ab162a08bf05a1a165f43e3c64bbdd93af5c1e7de585f306bc",
        ДАННЫЕ: "6f1cd2e4ed7529629372b4f574f5f58f39d1aa899b46c2f1d38b910fd18baa86",
        СТИЛЬ: "a947eb17124693429c2bbb69c5d6916c84895f4741191d9260ad619d43150e5f",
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
         ("budMonth", _fn), ("budHex", _fn), ("budLineId", _fn), ("budPersonId", _fn), ("budHash", _fn),
         ("budAddDays", _fn), ("budFit", _fn), ("budHow", _fn), ("budPayDesc", _fn), ("budIcon", _fn),
         ("budDeps", _fn), ("budDeposit", _fn), ("budBuild", _fn), ("budUse", _fn), ("budAbort", _fn),
         ("budWait", _fn), ("budLoad", _fn), ("budCan", _fn), ("budConflict", _fn), ("budNo", _fn),
         ("budSpan", _fn), ("budCall", _fn), ("budMutate", _fn), ("budRun", _fn), ("budReceipt", _fn),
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
const FB = {months: {}, month: TODAY.slice(0, 7), seq: 0, applied: 0};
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
  FB.applied = seq; FB.months[b.month] = b;
  for(const m of Object.keys(FB.months)) if(m > b.month) delete FB.months[m];
}
async function fbLoad(month, force){
  if(!force && FB.months[month]) return FB.months[month];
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
      let snap = null, err = null;
      try{ snap = await budLoad(st.month); }catch(e){ err = String(e && e.message || e); }
      R.push({snap, err, prep: snap ? prep(snap) : null, book: st.book ? await raw(st.month) : null}); continue;
    }
    if(st.op === 'can'){ R.push(budCan(fill(st.cmd)) === true); continue; }
    if(st.op === 'mutate'){
      const c = st.same && last ? last : {...fill(st.cmd), requestId: 'rq-' + R.length};
      last = c; NET.length = 0; TOASTS.length = 0; NETFAIL = st.netfail || null;
      let res = null, err = null;
      try{ res = await budMutate(c); }catch(e){ err = {code: e.code || null, status: e.status || null, local: !!e.local, msg: String(e && e.message || e)}; }
      R.push({ok: !err, err, createdId: res && res.createdId, unchanged: res && res.unchanged, was: c.version,
              snap: res && res.snapshot, prep: res ? prep(res.snapshot) : null, net: NET.map(x => [x[0], x[1], x[2]]),
              toasts: TOASTS.slice(), pend: BUD.pend, book: st.book ? await raw(st.book) : null});
      continue;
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
console.log(JSON.stringify(R));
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
            "команды": await сценарий_команды(src), "связка": await сценарий_связка(src), "раздача": await раздача()}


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


def проверки_файлов(src):
    for f, h in ХЕШИ.items():
        eq(f"{os.path.basename(f)} — байт в байт как в пакете", hashlib.sha256(open(f, "rb").read()).hexdigest(), h)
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
    # шрифты модуля — свои имена, только для #ab-budget
    ff = re.findall(r"@font-face\{font-family:'AB (Manrope|Space Grotesk)';font-style:normal;font-weight:([0-9 ]+);", src)
    eq("шрифты «Бюджета»: Manrope 200–800, Space Grotesk 300–700, из vendor/fonts",
       sorted(set(ff)), [("Manrope", "200 800"), ("Space Grotesk", "300 700")])
    чужие = [m.group(0)[:60] for m in re.finditer(r"[^\n{}]*\{[^{}]*\"AB (?:Manrope|Space Grotesk)\"[^{}]*\}", src)
             if not m.group(0).lstrip().startswith("#accOv #ab-budget")]
    eq("свои имена шрифтов — только в правилах #ab-budget", чужие, [])
    eq("прежние страницы «Бюджета» с экрана не открываются", src.count("fbBudPages("), 2)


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
    проверки_связки(Ф)
    проверки_раздачи(Ф)
    проверки_файлов(src)


async def поломки():
    чистая = open(СТРАНИЦА, encoding="utf-8").read()
    раздел("── Е. Порчи сервера: каждую ловят пункты ──")
    for имя, mod, функция, a, b in ПОРЧИ:
        if os.environ.get("BUD_ONLY") and os.environ["BUD_ONLY"] not in имя:
            continue
        было = _подмена(mod, функция, a, b)
        try:
            поймано, упал = await _тихо(lambda: проверки(чистая))
        finally:
            setattr(mod, функция, было)
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)
    раздел("── Е2. Порчи страницы: каждую ловят пункты ──")
    for имя, a, b in ПОРЧИ_СТРАНИЦЫ:
        if os.environ.get("BUD_ONLY") and os.environ["BUD_ONLY"] not in имя:
            continue
        if чистая.count(a) != 1:
            eq(f"образец порчи встречается на странице один раз: {имя}", чистая.count(a), 1)
            continue
        испорчена = чистая.replace(a, b)
        поймано, упал = await _тихо(lambda: проверки(испорчена))
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)
    поймано, упал = await _тихо(lambda: проверки(чистая))
    eq("после возврата правил сценарий снова чистый", (поймано, упал), (0, ""))


async def main():
    await проверки(open(СТРАНИЦА, encoding="utf-8").read())
    if FAIL or os.environ.get("BUD_FAST"):
        print("── Е. порчи не гонялись" + (": сценарий не прошёл ──" if FAIL else " (BUD_FAST) ──"))
    else:
        await поломки()
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
