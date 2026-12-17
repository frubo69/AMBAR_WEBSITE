"""«Бюджет» → «Аренда офисов» → «История»: когда за какие билдинги платили.

Владелец, 17 дек 2026: «наверху аренды офисов сделай историю, чтобы я видел,
когда за какие билдинги платили».

Исполняется настоящее: ручки сервера через настоящее приложение aiohttp на базе
в памяти — оплата здания, депозит и оплата из депозита (POST book/entry),
отмена оплаты (DELETE book/entry), книга месяца (GET book) и история (GET
book/rent/history); функции страницы из owner/index.html в node на ответах
этих ручек (fbPageOpen, fbPageBack, fbPageInfo, fbPageRender, fbActSet,
fbRentHistBtn, fbRentHistLoad, fbRentHistPage, fbRentHistBody, fbRentHistRow,
fbRentHistPaint, fbRentHistGo, fbRentHistRetry, fbBldName, fbDayT, fbPayWayT,
fbMonthT, fbCapT, fbFmt, escS, luc). Ожидаемое — вторым счётом: оплаты, что
тест сам положил, коды районов — из config_offices.

  А. Сервер: оплаты офиса и билдингов за три месяца, свежие сверху; депозит,
     расход из ЧП, машины, гараж, расход без статьи и статьи, которой нет, — не
     оплаты; оплата из депозита — всей суммой; отменённая уходит; имя и код —
     как на «Бюджете»; сумма месяца — «Фактический расход» «Аренды офисов».
  Б. Страница: «История» в шапке «Аренды офисов» и только там; страница — по
     месяцам, строка — здание, день, чем платили, сумма; пока едет — серые
     строки; назад — на «Аренду офисов», ещё назад — «Бюджет»; книга
     поменялась — читает заново, до ответа прежние строки; сорвалось — ещё два
     раза, потом «Не удалось загрузить» с повтором; оплат нет — «История пока
     пуста».
  В. Чуткость: испорченные правила сервера и страницы тест ловит пунктами.

    python3 tools/test_rent_history.py            (RENT_HISTORY_FAST=1 — без порч)
"""
import asyncio, inspect, json, os, subprocess, sys, tempfile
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
import db, finance_routes as fr, owner_auth, backdate, rates, fin_start, tron   # noqa: E402
import crypto_book as cb, config_staff as staff, wallet_routes as wr  # noqa: E402
import pay_notify                                                     # noqa: E402
from config_offices import OFFICES                                    # noqa: E402

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
СЕГОДНЯ, СТАРТ = "2026-12-16", "2026-11-01"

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
# люди — не об этом тест: списки пусты
staff.SENIOR_OPERATORS = []
staff.operators = lambda: []
staff.operator_names = lambda: []
staff.all_drivers = lambda: []
staff.all_driver_names = lambda: []
staff.roster_rows = lambda: []
staff.AWAY.clear()
staff.sync_away = _молча


# ── Сценарий ─────────────────────────────────────────────────────────────────
# Здания — настоящие районы (имя из config_offices, в выводе — только код);
# «Склад» — здание не из районов: кода у него нет.
Р = [(o["name"], o["code"]) for o in OFFICES]
def статья(lid, month, name, group="rent", kind="", plan=1000):
    d = {"_id": lid, "month": month, "name": name, "kind": kind, "plan": plan, "period": 1, "next": "",
         "span": 0, "cur": "AED", "ord": 0, "due": 0, "note": ""}
    if group is not None:
        d["group"] = group
    return d
СТАТЬИ = [
    статья("O10", "2026-10", "Аренда офис", kind="office"),
    статья("B1_10", "2026-10", "Аренда " + Р[0][0]),
    статья("B3_10", "2026-10", "Аренда " + Р[2][0], group=None),     # старая строка без поля group — по названию
    статья("O11", "2026-11", "Аренда офис", kind="office"),
    статья("B1_11", "2026-11", "Аренда " + Р[0][0]),
    статья("B2_11", "2026-11", "Аренда " + Р[1][0]),
    статья("G11", "2026-11", "Гараж и ТО", group="auto", kind="pool"),
    статья("A11", "2026-11", "Аренда", group="car"),                # аренда машин — не здание
    статья("O12", "2026-12", "Аренда офис", kind="office"),
    статья("B1_12", "2026-12", "Аренда " + Р[0][0]),
    статья("B2_12", "2026-12", "Аренда " + Р[1][0]),
    статья("B4_12", "2026-12", "Аренда " + Р[3][0]),
    статья("S12", "2026-12", "Аренда Склад"),
]


_N = [0]


async def база():
    _N[0] += 1
    db._db = AsyncMongoMockClient()[f"rent_history_{_N[0]}"]
    await db.setting_set(cb.KEY, {"start_ts": int(datetime(2026, 10, 1, tzinfo=timezone.utc).timestamp() * 1000),
                                  "open_aed": 0, "rate": 3.5})
    await fin_start.set_day(СТАРТ, "тест")
    await db.fin_month_set("2026-11", {"rp_open": 200000, "budget_carried": True})
    for s in СТАТЬИ:
        await db.fin_budget_set(dict(s))


async def сценарий():
    """Оплаты — настоящей ручкой (как «Оплатил» на «РП−» → «Аренда офисов»),
    то, чего ручкой не сделать без кошелька, — записью в базу тем же видом."""
    await база()
    app = web.Application(); fr.setup(app)
    Ф = {}
    async with TestClient(TestServer(app)) as cl:
        H = {"Authorization": "tma 1"}

        async def post(body):
            r = await cl.post("/api/owner/finance/book/entry", json={"as": "Тест", "comment": "", "who": "", **body}, headers=H)
            j = await r.json()
            assert r.status == 200, (body, r.status, j)
            return j["id"]

        async def hist():
            # ручки нет — 404 текстом: пункты проваливаются, прогон не падает
            r = await cl.get("/api/owner/finance/book/rent/history", headers=H)
            try:
                return r.status, await r.json()
            except Exception:                         # noqa: BLE001
                return r.status, {}

        Ф["без входа"] = (await cl.get("/api/owner/finance/book/rent/history")).status
        st, Ф["пусто"] = await hist()
        Ф["пусто статус"] = st
        оплата = lambda day, line, amount, **k: post({"day": day, "book": "rp", "amount": amount, "line": line, "pay": "cash", **k})
        await оплата("2026-10-05", "O10", 30000)                           # до начала учёта: в факт бюджета, РП не трогает
        await оплата("2026-10-10", "B3_10", 15500)
        await оплата("2026-11-05", "O11", 31000)
        await post({"day": "2026-11-20", "book": "rp", "amount": 6100, "line": "B2_11", "deposit": True})   # депозит — не оплата
        await оплата("2026-11-20", "B2_11", 6000)
        await оплата("2026-11-07", "G11", 550)                             # гараж — не здание
        await оплата("2026-11-08", "A11", 800)                             # аренда машин — не здание
        await post({"day": "2026-11-09", "book": "rp", "amount": 300, "line": "", "pay": "cash", "comment": "Без статьи"})
        await оплата("2026-12-05", "O12", 31000)
        await оплата("2026-12-06", "B2_12", 37500, dep_use=6000)          # депозит B2 из ноября сгорел в оплату
        await post({"day": "2026-12-01", "book": "rp", "amount": 6600, "line": "B4_12", "deposit": True})
        await post({"day": "2026-12-10", "book": "rp", "amount": 6500, "line": "B4_12", "dep_use": 6500})   # вся — из депозита
        await оплата("2026-12-12", "S12", 1200)
        отменят = await оплата("2026-12-03", "B1_12", 900)
        t0 = datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc)
        for doc in (
            # криптой по отчёту кошелька и из выручки на руках — как их пишут кошелёк и «Расходы водителей»
            {"_id": "cr1", "day": "2026-12-14", "book": "rp", "amount": 3000, "line": "B1_12", "kind": "", "pay": "crypto",
             "wal": True, "comment": "", "who": "", "by": "Тест", "at": t0 - timedelta(days=2)},
            {"_id": "hd1", "day": "2026-12-15", "book": "rp", "amount": 2000, "line": "B1_12", "kind": "", "pay": "hands",
             "hands_day": "2026-12-13", "comment": "", "who": "", "by": "Тест", "at": t0 - timedelta(days=1)},
            # один день, две оплаты: позже записанная — выше
            {"_id": "d1", "day": "2026-12-16", "book": "rp", "amount": 500, "line": "B1_12", "kind": "", "pay": "cash",
             "comment": "", "who": "", "by": "Тест", "at": t0},
            {"_id": "d2", "day": "2026-12-16", "book": "rp", "amount": 700, "line": "S12", "kind": "", "pay": "cash",
             "comment": "", "who": "", "by": "Тест", "at": t0 + timedelta(minutes=5)},
            # не оплаты здания: выплата из ЧП, зарплата, запись статьи, которой нет ни в одном месяце
            {"_id": "np1", "day": "2026-12-11", "book": "np", "amount": 4100, "line": "B1_12", "kind": "", "pay": "cash",
             "comment": "", "who": "", "by": "Тест", "at": t0},
            {"_id": "sal1", "day": "2026-12-11", "book": "rp", "amount": 4200, "line": "B1_12", "kind": "salary",
             "comment": "", "who": "Тест-Первый", "by": "Тест", "at": t0},
            {"_id": "zz1", "day": "2026-12-11", "book": "rp", "amount": 4300, "line": "ZZ", "kind": "", "pay": "cash",
             "comment": "", "who": "", "by": "Тест", "at": t0},
        ):
            await db.fin_entry_add(doc)
        st, Ф["до отмены"] = await hist()
        Ф["до отмены статус"] = st
        r = await cl.delete("/api/owner/finance/book/entry", json={"id": отменят, "as": "Тест"}, headers=H)
        Ф["отмена"] = r.status
        st, Ф["история"] = await hist()
        Ф["статус"] = st
        Ф["книги"] = {}
        for m in ("2026-10", "2026-11", "2026-12"):
            r = await cl.get("/api/owner/finance/book", params={"month": m}, headers=H)
            Ф["книги"][m] = json.loads(json.dumps(await r.json(), default=str))
    return Ф


# Второй счёт: что положили — свежие сверху. way — как строка подписана на экране.
def ждём(с_отменённой=False):
    к = lambda i: Р[i][1]
    def о(day, i, amount, pay="cash", way="наличными", dep=0, hands="", wal=False):
        code, short, office = (("", "Офис", True) if i == "офис" else ("", "Склад", False) if i == "склад"
                               else (к(i), Р[i][0], False))
        return dict(day=day, code=code, short=short, office=office, amount=amount, pay=pay, way=way,
                    dep_use=dep, hands_day=hands, wal=wal)
    rows = [
        о("2026-12-16", "склад", 700),
        о("2026-12-16", 0, 500),
        о("2026-12-15", 0, 2000, pay="hands", way="из выручки на руках за 13 декабря", hands="2026-12-13"),
        о("2026-12-14", 0, 3000, pay="crypto", way="криптой · по отчёту кошелька", wal=True),
        о("2026-12-12", "склад", 1200),
        о("2026-12-10", 3, 6500, pay="", way="из депозита", dep=6500),
        о("2026-12-06", 1, 37500, way="из депозита 6 000 · наличными", dep=6000),
        о("2026-12-05", "офис", 31000),
        о("2026-11-20", 1, 6000),
        о("2026-11-05", "офис", 31000),
        о("2026-10-10", 2, 15500),
        о("2026-10-05", "офис", 30000),
    ]
    if с_отменённой:
        rows.insert(8, о("2026-12-03", 0, 900))      # после 5 декабря
    return rows


def коротко(rows):
    """Строки ответа без имён районов — день, код или имя не-района, сумма."""
    return [(r["day"], r["code"] or r["short"], r["amount"]) for r in rows]


def сервер(Ф):
    раздел("── А. Сервер ──")
    eq("без входа — 401", Ф["без входа"], 401)
    eq("оплат ещё нет — пустой список", (Ф["пусто статус"], Ф["пусто"]), (200, {"rows": []}))
    eq("отмена оплаты — 200", Ф["отмена"], 200)
    eq("ответ — 200", Ф["статус"], 200)
    rows = Ф["история"].get("rows") or []
    exp = ждём()
    eq("оплаты офиса и билдингов за три месяца, свежие сверху; в один день позже записанная — выше",
       коротко(rows), коротко(exp))
    eq("здание — как на «Бюджете»: офис, имя без «Аренда », код района из настроек",
       [(r["office"], r["short"] if not r["code"] else r["code"], r["code"]) for r in rows],
       [(r["office"], r["short"] if not r["code"] else r["code"], r["code"]) for r in exp])
    eq("имя билдинга района — имя района из настроек", [r["short"] == x["short"] for r, x in zip(rows, exp)], [True] * len(exp))
    eq("чем платили и сколько из депозита — как записано",
       [(r["pay"], r["hands_day"], r["wal"], r["dep_use"]) for r in rows],
       [(r["pay"], r["hands_day"], r["wal"], r["dep_use"]) for r in exp])
    до = Ф["до отмены"].get("rows") or []
    eq("до отмены оплата 3 декабря была, после — ушла",
       (("2026-12-03", Р[0][1], 900) in коротко(до), ("2026-12-03", Р[0][1], 900) in коротко(rows)), (True, False))
    eq("депозит, расход из ЧП, зарплата, гараж, машины, без статьи и статья, которой нет, — не оплаты здания",
       sorted({r["amount"] for r in до} & {6100, 6600, 550, 800, 300, 4100, 4200, 4300}), [])
    eq("в ответе только поля страницы", sorted(rows[0].keys()) if rows else [],
       sorted(["id", "day", "amount", "pay", "hands_day", "wal", "dep_use", "office", "short", "code"]))
    # одно название — одно число: оплаты месяца в «Истории» = «Фактический расход» «Аренды офисов» месяца,
    # и здания — те же строки, что на «Бюджете»
    сумма = {m: sum(r["amount"] for r in rows if r["day"][:7] == m) for m in Ф["книги"]}
    eq("сумма оплат месяца = «Фактический расход» «Аренды офисов» на «Бюджете»",
       {m: сумма[m] for m in sorted(Ф["книги"])},
       {m: ((Ф["книги"][m].get("budget") or {}).get("rent") or {}).get("fact") for m in sorted(Ф["книги"])})
    бюдж = {(l["office"], l["short"], l["code"]) for b in Ф["книги"].values()
            for l in ((b.get("budget") or {}).get("lines") or []) if l.get("group") == "rent"}
    eq("каждое здание «Истории» — строкой на «Бюджете»", sorted({(r["office"], r["short"], r["code"]) for r in rows} - бюдж), [])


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


def _строка(src, начало):
    i = src.index("\n" + начало) + 1
    return src[i:src.index("\n", i)]


def _объект(src, начало):
    """Многострочное «const X = {…};» целиком — по скобкам."""
    i = src.index("\n" + начало) + 1
    j = src.index("{", i); depth = 0
    for k in range(j, len(src)):
        depth += src[k] == "{"; depth -= src[k] == "}"
        if depth == 0:
            return src[i:k + 1] + ";"
    raise ValueError(начало)


ФУНКЦИИ = ("fbPageOpen", "fbPageBack", "fbPageInfo", "fbPageRender", "fbActSet", "fbRentHistBtn", "fbRentHistLoad",
           "fbRentHistPage", "fbRentHistBody", "fbRentHistRow", "fbRentHistPaint", "fbRentHistGo", "fbRentHistRetry",
           "fbBldName", "fbDayT", "fbPayWayT", "fbMonthT", "fbCapT", "fbFmt", "escS", "luc")
СТРОКИ = ("const MONTHS_RU = ", "const MONTHS_GEN = ", "const FB_RHIST = ", "let _fbRHistBusy = ")

JS = r'''
const fs = require('fs');
const inp = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = {};
const sp = s => String(s).replace(/[  ]/g, ' ');
const strip = h => sp(String(h).replace(/<[^>]+>/g, ' ')).replace(/\s+/g, ' ').trim();
// Малый DOM: середина раздела, шапка (заголовок, подзаголовок, действие) и лента «Истории» внутри середины
const T = {};
global._setText = (id, t) => { T[id] = t; };
const act = {innerHTML: ''};
let box = null;
const mid = {scrollTop: 0, _h: ''};
Object.defineProperty(mid, 'innerHTML', {get(){ return this._h; }, set(v){ this._h = v; box = v.includes('id="fbRHist"') ? {innerHTML: null, attrs: {}, setAttribute(k, x){ this.attrs[k] = x; }} : null; }});
global.document = {getElementById: id => id === 'accMid' ? mid : id === 'accAct' ? act : id === 'fbRHist' ? box : null};
const экран = () => box && box.innerHTML !== null ? box.innerHTML : mid.innerHTML;
const занят = () => box && box.attrs['aria-busy'] !== undefined ? box.attrs['aria-busy'] : ((mid.innerHTML.match(/id="fbRHist" aria-busy="(\w+)"/) || [])[1] || null);
global.ACC_VIEW = 'finbud'; global.ACC_BACK = null;
global.FB = {month: '2026-12', months: {'2026-12': inp.book}, at: {}, page: null, edit: null, applied: 5};
global.fbBook = m => FB.months[m] || null;
global.FB_SAL_GROUPS = []; global.fbStaffPill = n => `<pill>${n}</pill>`;
global.fbSalaryPage = () => '<salary></salary>'; global.fbNormPage = () => '<norm></norm>'; global.fbRentPage = () => '<rent></rent>';
global.fbCarPage = () => '<car></car>'; global.fbAdsPage = () => '<ads></ads>'; global.fbLinePage = () => '<line></line>';
global.fbDragInit = () => {}; global.fbFillFocus = () => {};
global.loadFail = retry => `<fail data-retry="${retry}">Не удалось загрузить</fail>`;
// «Бюджет» под страницами: страница открыта — рисует её, нет — главный экран
let главный = 0;
global.fbBudPages = async keep => { if(!keep) FB.page = null; if(FB.page){ fbPageRender('back'); return; } главный++; mid.innerHTML = '<budget></budget>'; };
// Ручка: ответы сервера, сорвать N раз, придержать ответ
const calls = [];
const M = {data: null, fail: 0, hold: false};
let held = [];
global.ownerApi = {ownerFetch: (path, opts) => {
  calls.push(path + (opts ? ' ' + JSON.stringify(opts) : ''));
  if(M.fail > 0){ M.fail--; return Promise.reject(new Error('net')); }
  const d = JSON.parse(JSON.stringify(M.data));
  if(M.hold) return new Promise(r => held.push(() => r(d)));
  return Promise.resolve(d);
}};
global.setTimeout = f => { f(); return 0; };        // повторы без ожидания
const flush = async () => { for(let i = 0; i < 6; i++) await new Promise(r => setImmediate(r)); };
const отпустить = async () => { const h = held; held = []; h.forEach(f => f()); await flush(); };
// Что на экране «Истории»: карточки месяцев (подпись и строки), серые строки, отказ, пусто
function лента(){
  const h = sp(экран());
  const cards = [...h.matchAll(/<div class="sc">(<div class="sc-cap"><span>([^<]*)<\/span><\/div>)?([\s\S]*?)(?=<div class="sc"|$)/g)]
    .filter(c => c[3].includes('class="fb-e"')).map(c => ({cap: c[2] || '', rows: [...c[3].matchAll(/<div class="fb-e"><span class="fb-e-b"><b>([\s\S]*?)<\/b><i>([^<]*)<\/i><\/span>\s*<b class="fb-e-v">([^<]*)<u>AED<\/u><\/b><\/div>/g)]
      .map(r => ({name: strip(r[1]), code: (r[1].match(/<span class="fb-bcode">([^<]*)<\/span>/) || [])[1] || '', sub: strip(r[2]), v: strip(r[3])}))}));
  return {cards, skel: (h.match(/<span class="fb-e-b"><b><span class="sk sk-line"/g) || []).length,
          fail: (h.match(/<fail data-retry="([^"]*)">/) || [])[1] || null, empty: /История пока пуста/.test(h),
          emoji: /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/u.test(h)};
}
const шапка = () => ({title: T.accTitle, sub: T.accSub, act: strip(act.innerHTML), go: (act.innerHTML.match(/onclick="([^"]+)"/) || [])[1] || null,
                     icon: /<svg class="lucide lucide-history/.test(act.innerHTML), kind: FB.page ? FB.page.kind : null});
(async () => {
  // 1. «Аренда офисов»: в шапке — «История»; на других страницах «Бюджета» — нет
  FB.page = null; fbPageOpen('rent', '');
  out.rent = шапка();
  out.others = {};
  for(const k of ['salary', 'norm', 'car', 'ads']){ FB.page = {kind: k, id: '', from: null}; fbPageRender(); out.others[k] = strip(act.innerHTML); }
  // 2. Нажали «История»: пока ответ едет — серые строки, потом — лента
  FB.page = null; fbPageOpen('rent', '');
  M.data = inp.hist1; M.hold = true;
  eval(out.rent.go);
  out.open = {...шапка(), busy: занят(), ...лента(), calls: calls.slice()};
  await отпустить();
  out.loaded = {...шапка(), busy: занят(), ...лента()};
  // 3. Назад — «Аренда офисов» с «Историей» в шапке; ещё назад — «Бюджет», шапка пустая
  out.backIs = ACC_BACK === fbPageBack;
  const г0 = главный;
  await ACC_BACK(); await flush();
  out.back1 = шапка();
  await ACC_BACK(); await flush();
  out.back2 = {...шапка(), main: главный - г0};
  // 4. Снова открыли, книга та же — лента сразу, без нового запроса
  calls.length = 0;
  fbPageOpen('rent', ''); fbPageOpen('renthist', '');
  out.again = {calls: calls.length, ...лента()};
  // 5. Книга поменялась (оплату отменили) — до ответа прежняя лента, потом новая
  ACC_BACK(); await flush();
  FB.applied += 3; M.data = inp.hist2; M.hold = true; calls.length = 0;
  fbPageOpen('renthist', '');
  out.stale = {calls: calls.length, busy: занят(), ...лента()};
  await отпустить();
  out.fresh = {busy: занят(), ...лента()};
  // 6. Сорвалось дважды — третий раз сам, лента
  ACC_BACK(); await flush();
  FB_RHIST.h = null; FB.applied += 1; M.hold = false; M.fail = 2; calls.length = 0;
  fbPageOpen('renthist', ''); await flush();
  out.flaky = {calls: calls.length, ...лента()};
  // 7. Сорвалось трижды — «Не удалось загрузить» с повтором; повтор — серые строки, потом лента
  ACC_BACK(); await flush();
  FB_RHIST.h = null; FB.applied += 1; M.fail = 3; calls.length = 0;
  fbPageOpen('renthist', ''); await flush();
  out.failed = {calls: calls.length, busy: занят(), ...лента()};
  M.hold = true; calls.length = 0;
  eval(out.failed.fail);
  out.retry = {calls: calls.length, busy: занят(), ...лента()};
  await отпустить();
  out.retried = {busy: занят(), ...лента()};
  // 8. Оплат нет — «История пока пуста»
  ACC_BACK(); await flush();
  FB_RHIST.h = null; FB.applied += 1; M.data = {rows: []}; M.hold = false;
  fbPageOpen('renthist', ''); await flush();
  out.none = лента();
  process.stdout.write(JSON.stringify(out));
})().catch(e => { process.stdout.write(JSON.stringify({error: String(e && e.stack || e)})); });
'''


def страница_js(Ф, src=None):
    src = src if src is not None else open(СТРАНИЦА, encoding="utf-8").read()
    части = []
    for s in СТРОКИ:
        try:
            line = _строка(src, s)
        except ValueError:                # прежняя страница: ленты нет — пустая, пункты проваливаются
            line = s.replace("const ", "var ").replace("let ", "var ") + ("{h: null};" if "FB_RHIST" in s else "null;")
        if s == "const MONTHS_GEN = " and not line.rstrip().endswith(";"):
            i = src.index("\n" + s) + 1
            line = src[i:src.index(";", i) + 1]
        части.append(line.replace("const FB_RHIST", "var FB_RHIST").replace("let _fbRHistBusy", "var _fbRHistBusy"))
    try:
        части.append(_объект(src, "const LUC = "))           # значки luc()
    except ValueError:
        части.append("const LUC = {};")
    for f in ФУНКЦИИ:
        try:
            части.append(_функция(src, f))
        except ValueError:                # прежняя страница: функции нет — заглушка, пункты проваливаются
            части.append(f"function {f}(){{ return ''; }}")
    js = "\n".join(части) + "\n" + JS
    данные = {"book": Ф["книги"]["2026-12"], "hist1": Ф["до отмены"], "hist2": Ф["история"]}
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
    return f"{n:,}".replace(",", " ")


def строки_ждём(с_отменённой=False):
    """Как строки должны выглядеть на экране: имя (код в таблетке + имя), подпись, сумма."""
    out = []
    for r in ждём(с_отменённой):
        d = r["day"]
        день = f"{int(d[8:])} {['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'][int(d[5:7]) - 1]}"
        out.append({"name": "Офис" if r["office"] else (f"{r['code']} {r['short']}" if r["code"] else r["short"]),
                    "code": r["code"], "sub": f"{день} · {r['way']}", "v": fmt(r["amount"])})
    return out


def по_месяцам(rows):
    имена = {"2026-12": "Декабрь 2026", "2026-11": "Ноябрь 2026", "2026-10": "Октябрь 2026"}
    out = []
    for r in ждём():
        if not out or out[-1] != имена[r["day"][:7]]:
            out.append(имена[r["day"][:7]])
    return out


def страница(Ф, src=None):
    раздел("── Б. Страница ──")
    П = страница_js(Ф, src)
    без_имён = lambda rows: [{**r, "name": r["code"] or r["name"]} for r in rows]   # в выводе — коды, не имена районов
    eq("«Аренда офисов»: в шапке справа — «История» со значком, ведёт на страницу истории",
       (П["rent"]["title"], П["rent"]["act"], П["rent"]["icon"], П["rent"]["go"]), ("Аренда офисов", "История", True, "fbPageOpen('renthist','')"))
    eq("на других страницах «Бюджета» «Истории» в шапке нет", {k: "История" in v for k, v in П["others"].items()},
       {"salary": False, "norm": False, "car": False, "ads": False})
    о = П["open"]
    eq("нажали — страница «История» · «Аренда офисов», шапка без кнопки", (о["title"], о["sub"], о["act"], о["kind"]),
       ("История", "Аренда офисов", "", "renthist"))
    eq("пока ответ едет — три серые строки, лента занята, один запрос", (о["skel"], о["busy"], len(о["cards"]), о["calls"]),
       (3, "true", 0, ["/api/owner/finance/book/rent/history"]))
    л = П["loaded"]
    exp = строки_ждём(True)
    eq("пришло — карточка на месяц: декабрь, ноябрь, октябрь", [c["cap"] for c in л["cards"]], по_месяцам(None))
    eq("строки — здание, день и чем платили, сумма; свежие сверху (как положили)",
       без_имён([r for c in л["cards"] for r in c["rows"]]), без_имён(exp))
    eq("у билдинга района — код в золотой таблетке, у офиса и «Склада» — нет",
       [r["code"] for c in л["cards"] for r in c["rows"]], [r["code"] for r in exp])
    eq("лента не занята, эмодзи нет", (л["busy"], л["emoji"]), ("false", False))
    eq("назад — функция страниц «Бюджета»", П["backIs"], True)
    eq("назад — «Аренда офисов» с «Историей» в шапке", (П["back1"]["kind"], П["back1"]["title"], П["back1"]["act"]),
       ("rent", "Аренда офисов", "История"))
    eq("ещё назад — «Бюджет», шапка пустая", (П["back2"]["kind"], П["back2"]["act"], П["back2"]["main"]), (None, "", 1))
    eq("снова открыли, книга та же — лента сразу, без запроса", (П["again"]["calls"], П["again"]["skel"], len(П["again"]["cards"])), (0, 0, 3))
    eq("книга поменялась — запрос, до ответа прежняя лента (с отменённой оплатой), не серые строки",
       (П["stale"]["calls"], П["stale"]["skel"], len([r for c in П["stale"]["cards"] for r in c["rows"]])), (1, 0, len(exp)))
    eq("ответ пришёл — отменённой оплаты нет", без_имён([r for c in П["fresh"]["cards"] for r in c["rows"]]), без_имён(строки_ждём()))
    eq("сорвалось дважды — третий раз сам, лента", (П["flaky"]["calls"], len(П["flaky"]["cards"]), П["flaky"]["fail"]), (3, 3, None))
    eq("сорвалось трижды — «Не удалось загрузить» с повтором", (П["failed"]["calls"], П["failed"]["fail"], len(П["failed"]["cards"])),
       (3, "fbRentHistRetry()", 0))
    eq("повтор — серые строки и запрос, потом лента", (П["retry"]["skel"], П["retry"]["fail"], П["retry"]["calls"], len(П["retried"]["cards"])),
       (3, None, 1, 3))
    eq("оплат нет — «История пока пуста»", (П["none"]["empty"], len(П["none"]["cards"])), (True, 0))


# ── В. Чуткость ──────────────────────────────────────────────────────────────
def _подмена(mod, имя, a, b):
    было = getattr(mod, имя)
    src = inspect.getsource(было)
    assert src.count(a) == 1, (имя, a, src.count(a))
    exec(compile(src.replace(a, b), имя + "_mut", "exec"), mod.__dict__)
    return было


ПОРЧИ = (
    ("депозит — тоже оплата", "rent_history", 'or e.get("deposit") or', "or"),
    ("расход из ЧП — тоже оплата", "rent_history", 'e.get("book", "rp") != "rp" or', ""),
    ("старые сверху", "rent_history", "reverse=True", "reverse=False"),
    ("в один день — по порядку записи, позже записанная ниже", "rent_history", 'key=lambda r: (r["day"], r["_at"])', 'key=lambda r: r["day"]'),
    ("только последний месяц бюджета", "rent_history", "for m in await db.fin_budget_months():",
     "for m in (await db.fin_budget_months())[-1:]:"),
    ("здания и машины, и гараж", "rent_history", 'if _line_group(ln) == "rent":', 'if _line_group(ln) in ("rent", "car", "auto"):'),
    ("из депозита не видно", "rent_history", 'dep_use=calc._i(calc._n(e.get("dep_use")))', "dep_use=0"),
    ("чем платили не передаётся", "rent_history", 'pay=e.get("pay") or ""', 'pay=""'),
    ("здание без кода района", "_rent_label", 'return office, short, OFFICE_CODES.get(oid, "")', 'return office, short, ""'),
    ("ручка не смонтирована", "setup", '("/api/owner/finance/book/rent/history", handle_rent_history, "GET"),', ""),
)

ПОРЧИ_СТРАНИЦЫ = (
    ("в шапке «Аренды офисов» нет «Истории»", "  } else if(FB.page.kind === 'rent') fbActSet(fbRentHistBtn());\n  else fbActSet('');",
     "  } else fbActSet('');"),
    ("«История» в шапке у всех страниц «Бюджета»", "  } else if(FB.page.kind === 'rent') fbActSet(fbRentHistBtn());\n  else fbActSet('');",
     "  } else fbActSet(fbRentHistBtn());"),
    ("под заголовком «Истории» — месяц", "_setText('accSub', info.sub || fbMonthT(b.month));", "_setText('accSub', fbMonthT(b.month));"),
    ("открыли — не читает", "  if(FB.page.kind === 'renthist') fbRentHistGo();\n", ""),
    ("книга поменялась — не перечитывает", "  if(h && h.rows && h.seq === FB.applied) return;", "  if(h && h.rows) return;"),
    ("пока едет — пусто", "    [58, 46, 52].map(w =>", "    [].map(w =>"),
    ("сорвалось — «История пока пуста»", "if(!rows) return `<div data-existing-component=\"load-fail\">${loadFail('fbRentHistRetry()')}</div>`;",
     "if(!rows) return '<div class=\"sc\"><div class=\"fb-none\">История пока пуста</div></div>';"),
    ("без повторов", "          if(i >= 2){\n            if(!have || !have.rows) FB_RHIST.h", "          if(i >= 0){\n            if(!have || !have.rows) FB_RHIST.h"),
    ("повтор не сбрасывает отказ", "function fbRentHistRetry(){\n  FB_RHIST.h = null;", "function fbRentHistRetry(){\n"),
    ("все месяцы — одной карточкой", "if(!by.length || by[by.length - 1].m !== m) by.push({m, rows: []});", "if(!by.length) by.push({m, rows: []});"),
    ("вся из депозита — «наличными»", "const way = all ? 'из депозита' :", "const way = false ? 'из депозита' :"),
    ("часть из депозита не видна", "const way = all ? 'из депозита' : (dep > 0 ? `из депозита ${fbFmt(dep)} · ` : '')",
     "const way = all ? 'из депозита' : ''"),
    ("имя без кода района", "<b>${fbBldName(r)}</b>", "<b>${escS(r.short)}</b>"),
    ("день не виден", "<i>${escS(fbDayT(r.day))} · ${way}</i>", "<i>${way}</i>"),
    ("назад — мимо «Аренды офисов» на «Бюджет»", "FB.page = {kind, id: id || '', from: FB.page};", "FB.page = {kind, id: id || '', from: null};"),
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
    if FAIL or os.environ.get("RENT_HISTORY_FAST"):
        print("── В. порчи не гонялись" + (": сценарий не прошёл ──" if FAIL else " (RENT_HISTORY_FAST) ──"))
    else:
        await поломки(Ф)
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
