"""STAR → CHECK → «Чек-лист смены»: строка «Распределение» (владелец, 16 дек 2026: «Сделай
отдельный алерт на распределение, потому что сейчас есть только на сбор алерт»).

Правило. Выручку дня собрали (сдали все районы, где за день было что брать), а распределение дня
не подтверждено — в чек-листе своя строка «Распределение», сразу под «Сбором выручки»:
красная, в подписи дни и их выручка — те же дни и та же сумма, что в сводке «К распределению» на
этапе «Распределение» страницы сбора. Нажатие ведёт сразу на этот этап, стрелка назад оттуда —
в чек-лист. Подтвердили все такие дни — строки нет. За эти сутки — «пора», за прошлые —
«опаздывает» (оба красные).

  А. Ручки на базе в памяти — чек-лист, сбор, «Получил», книга, «сдали по факту», подтверждение
     дня и его отмена: случай владельца (собрали, не распределили), место строки, подпись, цвет,
     счёт; погасла после подтверждения, вернулась после отмены; «сдали по факту» меняет сумму; два
     дня; день, где районы ещё не сдали; день этих суток; готовый день без выручки; книга
     собирается, только когда есть что проверять; книга упала — чек-лист отвечает.
  Б. Страница — настоящие функции owner/index.html в node на ответах этих ручек: вид строки, счёт
     шапки, сводка «К распределению» (crDistState) — те же дни и та же сумма, что в строке; нажатие
     — сразу этап «Распределение», стрелка назад — чек-лист без оболочки страницы сбора; «Касса
     дня», «История» и вкладка «Сбор» с этапа — назад по шагам; прежний вход со «Сбора выручки» не
     изменился и после прямого захода; распределять уже нечего — всё равно этап (с 27 дек 2026, вид
     его — в test_dist_open.py); подтверждение и отмена перечитывают значок вкладки.
  В. Чуткость: нарочно испорченные правила сервера и страницы. Поймана — только провалом пункта:
     порча, от которой прогон упал или страница не исполнилась, ничего не доказывает.

Ожидаемое — вторым счётом: выручка дня — сумма заказов наличными, что тест сам положил (минус
расход водителя у дня без выручки), дни словами — своим счётом, путь по экранам — рассказом.
Люди и деньги выдуманы, районы настоящие.

    python3 tools/test_chk_dist.py [--без-порч]
"""
import asyncio, inspect, json, os, re, subprocess, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN", "AMBAR_MANAGER_IDS", "AMBAR_DRIVER_IDS", "AMBAR_OPERATOR_IDS",
           "AMBAR_SENIOR_STAR_IDS", "AMBAR_DEVICE_IDS"):
    os.environ[_k] = ""                              # пусто, но задано: .env такое не перекроет
os.environ["AMBAR_OWNER_IDS"] = "1"
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timedelta, timezone                 # noqa: E402
from aiohttp import web                                            # noqa: E402
from aiohttp.test_utils import TestClient, TestServer              # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402

# Состав выдуманный — до того, как его прочтёт кто-то ещё (как на стенде сбора).
import config_staff as staff                                       # noqa: E402
СОСТАВ = [
    {"district": "jvc",     "operator": "Олеся", "drivers": ["Артём", "Богдан"]},
    {"district": "bbay",    "operator": "Жанна", "drivers": ["Денис", "Егор"]},
    {"district": "silicon", "operator": "Мирон", "drivers": ["Игнат", "Кирилл"]},
    {"district": "alguses", "operator": "Мирон", "drivers": ["Лев", "Матвей"]},
    {"district": "tecom",   "operator": "Олеся", "drivers": ["Виктор", "Глеб"]},
]
staff.DISTRICT_STAFF[:] = СОСТАВ
staff.SENIOR_OPERATORS[:] = [{"id": "savva", "name": "Савва", "telegram_id": 0}]
staff.DEVICES[:] = []
staff.DEVICE_BY_TG.clear()
staff.DISPLAY_NAMES.clear()
staff._BASE_OPERATOR = {s["district"]: s["operator"] for s in СОСТАВ}
staff._BASE_DRIVERS = {s["district"]: list(s["drivers"]) for s in СОСТАВ}
staff._BASE_DRIVER_AT = {n: s["district"] for s in СОСТАВ for n in s["drivers"]}
staff._CODE_DRIVERS = {d: list(v) for d, v in staff._BASE_DRIVERS.items()}
staff._CODE_DRIVER_AT = dict(staff._BASE_DRIVER_AT)
for _d, _v in ((staff.DISTRICT_OPERATOR, staff._BASE_OPERATOR), (staff.DISTRICT_DRIVERS, staff._BASE_DRIVERS),
               (staff._ALL_DRIVERS, staff._BASE_DRIVERS)):
    _d.clear(); _d.update({k: (list(v) if isinstance(v, list) else v) for k, v in _v.items()})
staff.SENIOR_BY_TG = {}
staff.SENIOR_IDS = ()
if hasattr(staff, "OPERATOR_BY_ID"):
    staff.OPERATOR_BY_ID.clear()

import owner_auth                                                  # noqa: E402
owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
import db, bizday, backdate, rates, tron, pay_notify               # noqa: E402
import wallet_routes as wr, owner_routes as own, finance_routes as fr   # noqa: E402


async def _молча(*a, **k):
    return None
backdate.notify = _молча
pay_notify.tell_safe = _молча
async def _курс(*a, **k):
    return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.67}]}
rates.get_rates = _курс
wr.TRON_RECEIVE_ADDRESS = "TTestWallet00000000000000000000001"
async def _old():
    return []
wr.old_addresses = _old
async def _bal(a):
    return {"usdt": 0.0, "trx": 0.0, "unknown": False}
async def _tr(a, limit=200, pages=6, min_ts=0):
    return []
tron.get_balance, tron.get_transfers = _bal, _tr

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL: list = []
ТИХО = [False]
ВСЕГО_ПУНКТОВ = [0]
ID, ИМЯ = "dist", "Распределение"
МЕСЯЦЫ = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября",
          "октября", "ноября", "декабря"]
CHECK, ROUND, MARK = "/api/owner/checklist", "/api/owner/cash-round", "/api/owner/checklist/mark"
BOOK, OK, UNDO, DAYSET = ("/api/owner/finance/book", "/api/owner/finance/book/day/ok",
                          "/api/owner/finance/book/day/undo", "/api/owner/finance/book/day")


def шапка(t):
    if not ТИХО[0]:
        print(t)


def eq(имя, дали, ждём):
    ок = дали == ждём
    if not ТИХО[0]:
        print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


# ── второй счёт ──────────────────────────────────────────────────────────────
def день_словами(d):
    dt = datetime.strptime(d, "%Y-%m-%d")
    return f"{dt.day} {МЕСЯЦЫ[dt.month - 1]}"


def дни_словами(days):
    """«15 декабря», «14 и 15 декабря», «30 ноября и 1 декабря» — свой счёт, до трёх дней."""
    if len({d[:7] for d in days}) == 1:
        числа = [str(int(d[8:])) for d in days]
        голова = ", ".join(числа[:-1])
        return (f"{голова} и {числа[-1]}" if голова else числа[-1]) + " " + МЕСЯЦЫ[int(days[-1][5:7]) - 1]
    имена = [день_словами(d) for d in days]
    return ", ".join(имена[:-1]) + " и " + имена[-1]


def деньги(n):
    return f"{n:,}".replace(",", " ") + " AED"


def строка(ck):
    return next((r for r in (ck or {}).get("rows") or [] if r.get("id") == ID), None)


async def заказ(n, day, office, driver, total, **ещё):
    at = bizday.day_start(day) + timedelta(hours=9, minutes=n)
    await db._db.orders.insert_one({"order_id": f"t-{n}", "office_id": office, "status": "delivered",
                                    "total": total, "tip": 0, "payment_method": "cash", "day": day,
                                    "driver": driver, "timestamp": at.astimezone(timezone.utc).isoformat(),
                                    "delivered_at": at.astimezone(timezone.utc).isoformat(), **ещё})
    db._ORDERS_WIN.clear()                               # окно заказов держится в памяти


def у_границы():
    """Сутки чек-листа и книги меняются в SHIFT_START_HOUR по Дубаю. Прогон, начатый за две минуты
    до смены, переждёт её: «сегодня» теста и «сегодня» ручек должны быть одними сутками."""
    now = datetime.now(own.DUBAI_TZ)
    грань = now.replace(hour=own.SHIFT_START_HOUR, minute=0, second=0, microsecond=0)
    return 0 <= (грань - now).total_seconds() < 120


# ── А. сервер ────────────────────────────────────────────────────────────────
async def сервер():
    while у_границы():
        await asyncio.sleep(5)
    db._db = AsyncMongoMockClient()[f"ambar_chk_dist_{time.time_ns()}"]
    db._ORDERS_WIN.clear()
    import fin_start
    ДЕНЬ = fr._biz_day()
    D = lambda k: (datetime.strptime(ДЕНЬ, "%Y-%m-%d") - timedelta(days=k)).strftime("%Y-%m-%d")
    D1, D2, D3 = D(1), D(2), D(3)
    await fin_start.set_day(D(5), "тест")
    for s in СОСТАВ:
        for n in s["drivers"]:
            await db.driver_add(n, s["district"], 1)
    await staff.sync(force=True)
    # Вчера (D1) — как у владельца: B3 и B4 сдают наличными, выручка 7 300 + 5 236 + 6 000 + 6 536.
    await заказ(1, D1, "silicon", "Игнат", 7300)
    await заказ(2, D1, "silicon", "Кирилл", 5236)
    await заказ(3, D1, "alguses", "Лев", 6000)
    await заказ(4, D1, "alguses", "Матвей", 6536)
    ВЫРУЧКА_D1 = 7300 + 5236 + 6000 + 6536

    fx = {"day": ДЕНЬ, "D1": D1, "D2": D2, "D3": D3}
    сборок = [0]
    настоящая = fr.build

    async def считаем(month, depth=0, light=False):
        сборок[0] += 1
        return await настоящая(month, depth, light)
    fr.build = считаем
    app = web.Application()
    fr.setup(app); own.setup(app)
    try:
        async with TestClient(TestServer(app)) as cl:
            H = {"Authorization": "tma 1"}

            async def get(p, **q):
                r = await cl.get(p, params=q, headers=H)
                try:
                    return r.status, await r.json()
                except Exception:                                   # noqa: BLE001
                    return r.status, None                           # 500 — пункт провалится, прогон не упадёт

            async def post(p, b):
                r = await cl.post(p, json=b, headers=H)
                return r.status, await r.json()

            async def лист():
                st, ck = await get(CHECK)
                assert st == 200, (st, ck)
                return ck

            async def получил(oid, day=None):
                st, r = await post(MARK, {"day": day or ДЕНЬ, "item": f"cash:{oid}", "done": True, "as": "Савва"})
                assert st == 200, (st, r)

            async def день_книги(day):
                st, b = await get(BOOK, month=day[:7])
                return next((x for x in b.get("days") or [] if x.get("day") == day), {})

            async def подтвердить(day):
                b = await день_книги(day)
                return await post(OK, {"day": day, "aside": b.get("aside") or 0, "collected": b.get("collected") or 0,
                                       "as": "Савва"})

            шапка("── А. случай владельца: собрали, не распределили ─────────────────")
            ck = await лист()
            ids = [r["id"] for r in ck["rows"]]
            cash = next((r for r in ck["rows"] if r["id"] == "cash"), {})
            eq("А1 до сбора: «Сбор выручки» горит, строки распределения нет",
               (cash.get("state") in ("late", "now", "soon"), cash.get("s", "").startswith("собрал 0 из 2"), строка(ck)),
               (True, True, None))
            await получил("silicon")
            eq("А2 сдал один район из двух — день не готов, строки нет", строка(await лист()), None)
            await получил("alguses")
            ck = await лист(); r = строка(ck) or {}
            cash = next((x for x in ck["rows"] if x["id"] == "cash"), {})
            eq("А3 сдали оба — «Сбор выручки» сделан", cash.get("state"), "done")
            eq("А4 строка «Распределение»: подпись — день и выручка, красная, ведёт на этап, один день",
               (r.get("t"), r.get("s"), r.get("state"), r.get("go"), r.get("n"), r.get("days")),
               (ИМЯ, f"{дни_словами([D1])} · {деньги(ВЫРУЧКА_D1)}", "late", "dist", 1, [D1]))
            ids = [x["id"] for x in ck["rows"]]
            eq("А5 в списке она сразу под «Сбором выручки», одна",
               (ids[ids.index("cash") + 1] if ID in ids else None, ids.count(ID)), (ID, 1))
            eq("А6 счёт чек-листа сходится со строками, она — среди «опаздывает»",
               (sum(ck["counts"].values()) == len(ck["rows"]),
                ck["counts"]["late"] == sum(1 for x in ck["rows"] if x["state"] == "late")), (True, True))
            eq("А7 в плане чек-листа «Распределение» — сразу после «Сбора выручки»",
               [p[0] for p in own.CHK_PLAN][[p[0] for p in own.CHK_PLAN].index("cash") + 1:][:1], [ID])
            fx["ck_one"] = ck
            fx["cr_one"] = (await get(ROUND, day=ДЕНЬ))[1]
            fx["book_one"] = {m: (await get(BOOK, month=m))[1] for m in sorted({D1[:7], ДЕНЬ[:7]})}

            шапка("── А. подтвердили — погасла; вернули — снова горит ───────────────")
            st, x = await подтвердить(D1)
            ck2 = await лист()
            eq("А8 распределение дня подтверждено — строки нет, строк в чек-листе на одну меньше",
               (st, строка(ck2), len(ck["rows"]) - len(ck2["rows"])), (200, None, 1))
            fx["ck_none"] = ck2
            st, x = await post(UNDO, {"day": D1, "as": "Савва", "window": 30})
            r = строка(await лист()) or {}
            eq("А9 подтверждение отменили — день снова к распределению, строка та же",
               (st, r.get("s"), r.get("state")), (200, f"{дни_словами([D1])} · {деньги(ВЫРУЧКА_D1)}", "late"))

            шапка("── А. «сдали по факту» — сумма из книги ──────────────────────────")
            st, x = await post(DAYSET, {"day": D1, "field": "handed_fact", "value": 25000, "as": "Савва"})
            b = await день_книги(D1)
            r = строка(await лист()) or {}
            eq("А10 вписали «сдали по факту» 25 000 — в строке 25 000, как выручка дня в книге",
               (st, b.get("base"), r.get("s")), (200, 25000, f"{дни_словами([D1])} · {деньги(25000)}"))
            await post(DAYSET, {"day": D1, "field": "handed_fact", "value": "", "as": "Савва"})
            eq("А10a сняли — снова по приложению", (строка(await лист()) or {}).get("s"),
               f"{дни_словами([D1])} · {деньги(ВЫРУЧКА_D1)}")

            шапка("── А. два дня ────────────────────────────────────────────────────")
            await заказ(5, D2, "bbay", "Денис", 800)
            r = строка(await лист()) or {}
            eq("А11 позавчера у B2 800, ещё не сдали — в строке только вчерашний день",
               (r.get("days"), r.get("s")), ([D1], f"{дни_словами([D1])} · {деньги(ВЫРУЧКА_D1)}"))
            await получил("bbay")
            ck = await лист(); r = строка(ck) or {}
            eq("А12 сдали — два дня по порядку, выручка обоих, «опаздывает»",
               (r.get("days"), r.get("n"), r.get("s"), r.get("state")),
               ([D2, D1], 2, f"{дни_словами([D2, D1])} · {деньги(ВЫРУЧКА_D1 + 800)}", "late"))
            fx["ck_two"] = ck
            fx["cr_two"] = (await get(ROUND, day=ДЕНЬ))[1]
            fx["book_two"] = {m: (await get(BOOK, month=m))[1] for m in sorted({D2[:7], D1[:7], ДЕНЬ[:7]})}
            st, x = await подтвердить(D2)
            r = строка(await лист()) or {}
            eq("А13 подтвердили позавчера — остался вчерашний",
               (st, r.get("days"), r.get("s")), (200, [D1], f"{дни_словами([D1])} · {деньги(ВЫРУЧКА_D1)}"))
            fx["ok_D2"] = x.get("book")
            st, x = await подтвердить(D1)
            eq("А14 подтвердили и вчера — строки нет", (st, строка(await лист())), (200, None))
            fx["ok_D1"] = x.get("book")

            шапка("── А. книга — только когда есть что проверять ───────────────────")
            сборок[0] = 0
            await лист()
            eq("А15 готовые дни все подтверждены — книга не собирается", сборок[0], 0)

            шапка("── А. день этих суток ────────────────────────────────────────────")
            await заказ(6, ДЕНЬ, "tecom", "Виктор", 1500)
            eq("А16 сегодня у B5 1 500, ещё не сдали — строки нет", строка(await лист()), None)
            await получил("tecom")
            сборок[0] = 0
            r = строка(await лист()) or {}
            eq("А17 сдали — строка за эти сутки «пора» (красная), сумма дня",
               (r.get("days"), r.get("s"), r.get("state")), ([ДЕНЬ], f"{дни_словами([ДЕНЬ])} · {деньги(1500)}", "now"))
            eq("А18 есть что проверять — книга собрана", сборок[0] >= 1, True)
            st, x = await подтвердить(ДЕНЬ)
            eq("А19 подтвердили — строки нет", (st, строка(await лист())), (200, None))

            шапка("── А. готовый день без выручки ───────────────────────────────────")
            # Три дня назад у B1 100 наличными, а водитель потратил 150 — выручка дня −50
            # (без отметки «на смене»: с ней к расходу добавилось бы питание).
            await заказ(7, D3, "jvc", "Артём", 100)
            await db.save_driver_day(D3, "Артём", {"extras": [
                {"id": "x1", "amount": 150, "comment": "ENOC", "kind": "fuel", "kind_t": "Заправка",
                 "status": "approved", "pay": "cash", "photo": True,
                 "at": (bizday.day_start(D3) + timedelta(hours=11)).astimezone(timezone.utc).isoformat()}]})
            await получил("jvc")
            _, cr = await get(ROUND, day=ДЕНЬ)
            готов = next((x for x in cr.get("days") or [] if x.get("day") == D3), {})
            b = await день_книги(D3)
            eq("А20 день готов по сбору, выручка в книге −50 — строки нет",
               (готов.get("ready"), b.get("base"), строка(await лист())), (True, -50, None))

            шапка("── А. книга упала — чек-лист отвечает ────────────────────────────")
            await заказ(8, D3, "bbay", "Егор", 900)
            await получил("bbay")
            r = строка(await лист()) or {}
            eq("А21 тот же день, B2 сдал 900 — выручка 850, строка есть", (r.get("days"), r.get("s")),
               ([D3], f"{дни_словами([D3])} · {деньги(850)}"))

            async def упала(month, depth=0, light=False):
                raise RuntimeError("книга не собралась")
            fr.build = упала
            try:
                st, ck = await get(CHECK)
            finally:
                fr.build = считаем
            eq("А22 книга не собралась — чек-лист 200, «Сбор выручки» на месте, строки нет",
               (st, "cash" in [x["id"] for x in (ck or {}).get("rows") or []], строка(ck)), (200, True, None))
    finally:
        fr.build = настоящая
    return fx


# ── Б. страница ──────────────────────────────────────────────────────────────
УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const DATA = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const нет = [];
const взять = re => { const m = src.match(re); return m ? m[0] : ''; };
const надо = (re, что) => { const s = взять(re); if(!s) нет.push(что); return s; };
const fn = (имя, async_) => надо(new RegExp('\\n' + (async_ ? 'async ' : '') + 'function ' + имя + '\\([^)]*\\)\\{[\\s\\S]*?\\n\\}\\n'), имя);
const fn1 = имя => надо(new RegExp('\\nfunction ' + имя + '\\([^)]*\\)\\{[^\\n]*\\}\\n'), имя);
const код = [
  fn1('escS'), fn('pluralize'),
  надо(/\nconst ICO_CHEV *= *'[^\n]*';\n/, 'ICO_CHEV'),
  надо(/\nconst CK_ST = \{[\s\S]*?\n\};\n/, 'CK_ST'),
  fn('cklHeadHtml'), fn('cklSeen'), fn1('cklList'),
  надо(/\nconst CK_ALWAYS = new Set\([^\n]*\);\n/, 'CK_ALWAYS'),
  fn('chkRow'), fn('chkRowAct'), fn1('cklKey'),
  надо(/\nconst CK_GO = \{[\s\S]*?\n\};\n/, 'CK_GO'),
  fn('chkGo'),
  надо(/\nlet CR = null[^\n]*\n/, 'CR'),
  надо(/\nlet CRD = \{[^\n]*\n/, 'CRD'),
  надо(/\nlet CR_GO = 0;\n/, 'CR_GO'),
  взять(/\nlet CR_DIRECT = false;\n/),            // на прежней странице его нет — тогда пункты провалятся, не прогон
  надо(/\nlet CR_POS = 0;\n/, 'CR_POS'),
  fn('crHistBlank'), надо(/\nlet CRH = crHistBlank\(\);\n/, 'CRH'), fn1('crHistDay'), fn('crHistOn'),
  fn('accCashRound', true), fn('crDist', true), fn('crDistBack'), fn('crDistOpenDay'),
  fn('crHist'), fn('crHistBack'), fn('crStage'), fn('crDistState'),
  fn('crDistDays'), fn1('crWait'), fn1('crDayInfo'), fn1('crDayReady'), fn1('crDistBook'),
  fn1('crDayBookWait'), fn1('crDayOpen'), fn1('crBookMonths'), fn('crBookOld'), fn('crBookGet', true), надо(/\nlet CR_BOOK = 0;[^\n]*\n/, 'CR_BOOK'),
  fn1('fbBook'), fn1('fbDayOf'), fn1('fbStale'),
  fn('accBack'), fn('accChecklist', true), fn('crDistOk', true), fn('fbDayOk', true), fn('crHistDistUndo', true),
].join('\n');
if(нет.length){ console.log(JSON.stringify({error: 'на странице нет: ' + нет.join(', ')})); process.exit(0); }

const обвязка = `
const зов = [];
const тик = async () => { for(let i = 0; i < 30; i++) await new Promise(r => setImmediate(r)); };
const элементы = {};
function элемент(id){
  if(!элементы[id]){
    const cls = new Set(id === 'accOv' ? ['show'] : []);
    элементы[id] = {id, innerHTML: '', dataset: {}, scrollTop: 0, hidden: false, isConnected: true,
      classList: {add: (...a) => a.forEach(x => cls.add(x)), remove: (...a) => a.forEach(x => cls.delete(x)),
                  contains: x => cls.has(x), toggle: (x, on) => { if(on === undefined ? !cls.has(x) : on) cls.add(x); else cls.delete(x); }},
      классы: () => [...cls].sort(),
      querySelector: () => null, querySelectorAll: () => [], addEventListener(){}, setAttribute(){}, removeAttribute(){}};
  }
  return элементы[id];
}
const document = {getElementById: элемент, querySelector: () => null, querySelectorAll: () => [],
                  createElement: () => элемент('tmp' + Math.random()), documentElement: элемент('html'), fonts: null};
const location = {search: ''};
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, selectionChanged(){}, notificationOccurred(){}}}};
let ACC_VIEW = 'checklist', ACC_BACK = null, CKL_RETURN = false, CKL = null, CKL_CNT = null, CKL_SEQ = 0, CR_B = null;
const TTR = null; function cklTtrTake(){} function cklTtrPlace(){}   // карточки просьб — tools/test_tetris_ui.py
let CRB = {open: false}, CRV = {open: false}, FB_CR = null, FB_CR_AT = 0, CKL_BUSY = false;
const RPO = {back: false}, SCAN = {stop(){}};
const FB = {months: {}, at: {}};
const FB_TTL = 60000;
const ДЕНЬ = DATA.day;
const ответы = {cr: DATA.cr_two, ckl: DATA.ck_two, ok: {}};
function _setText(){}
function _toast(t){ зов.push('toast:' + t); }
function _dayName(d){ return d; }
function _dayIsoFor(){ return ДЕНЬ; }
function accDay(){ return ДЕНЬ; }
function _meName(){ return 'Савва'; }
function loadFail(){ зов.push('loadFail'); return '<div class="lf"></div>'; }
function fbFmt(v){ return String(v); }
function fbCrErr(){ return ''; }
function fbApply(b){ if(b && b.month){ FB.months[b.month] = b; FB.at[b.month] = Date.now(); } }
function fbHubRepaint(){} function fbPaint(){} function fbRepaint(){} function fbDayReload(){}
function cdyDialsFlush(){} function cdyPreview(){ return null; }
function crBookDrop(){ зов.push('crBookDrop'); }
async function fbLoad(m){ FB.months[m] = (DATA.books || {})[m] || {month: m, days: []}; FB.at[m] = Date.now(); return FB.months[m]; }
function crRender(){ зов.push('crRender'); элемент('accOv').classList.add('sdc'); }
function sdcMount(){ элемент('accOv').classList.add('sdc'); }
function crDistBind(){} function crStepsPaint(){} function sdcEdge(){}
function sdcStage(n){ зов.push('stage:' + n); }
function crDistRender(){ зов.push('crDistRender'); }
function crHistRender(){ зов.push('crHistRender'); }
function crHistLoad(){}
async function askYes(){ return true; }
function cklSkin(){} function daySkel(){} function chkRender(){ зов.push('chkRender'); } function cklMark(){}
function cklRefresh(){ зов.push('cklRefresh'); }
function qrnBack(){ return false; } function ddsBack(){ return false; } function budBack(){ return false; } function rtsBack(){ return false; } function anlBack(){ return false; } function fbSelClose(){ return false; } function pyqBack(){ return false; } function pysBack(){ return false; }
function pyrAddBack(){ return false; } function pyaBack(){ return false; } function zpdBack(){ return false; } function navFlow(){ return false; }
function navGo(d, f){ f(); }
function accClose(){ зов.push('accClose'); ACC_VIEW = 'closed'; }
function fbGoDay(day){ зов.push('fbGoDay:' + day); ACC_VIEW = 'finday'; }
function accOpen(id){
  зов.push('accOpen:' + id);
  элемент('accOv').classList.remove('sdc');
  ACC_VIEW = id;
  if(id === 'cashround') accCashRound();
}
const ownerApi = {async ownerFetch(path, opt){
  opt = opt || {};
  const q = opt.params ? Object.entries(opt.params).map(([k, v]) => k + '=' + v).join('&') : '';
  зов.push((opt.method || 'GET') + ' ' + path + (q ? '?' + q : ''));
  if(path === '/api/owner/cash-round') return JSON.parse(JSON.stringify(ответы.cr));
  if(path === '/api/owner/checklist') return JSON.parse(JSON.stringify(ответы.ckl));
  if(path === '/api/owner/cash-round/history') return {n: 0, events: [], dist: []};
  if(path === '/api/owner/finance/book/day/ok') return {ok: true, day: opt.body.day, book: (DATA.ok || {})[opt.body.day] || null};
  if(path === '/api/owner/finance/book/day/undo') return {ok: true, book: null, dist: [], events: []};
  throw new Error('нет ручки ' + path);
}};
function экран(){
  if(CRH.open) return 'история';
  if(ACC_VIEW === 'finday') return 'касса дня';
  if(ACC_VIEW === 'checklist') return 'чек-лист';
  if(ACC_VIEW === 'cashround') return CRD.open ? 'распределение' : 'сбор';
  return ACC_VIEW;
}
async function шаг(f){ f(); await тик(); return экран(); }
function вЧекЛист(){ ACC_VIEW = 'checklist'; ACC_BACK = null; CKL_RETURN = false; CKL = JSON.parse(JSON.stringify(ответы.ckl)); CRH.open = false; }
function место(id){ return ((CKL && CKL.rows) || []).findIndex(r => r.id === id); }
`;

const сценарии = `
const out = {};
// 1. вид строки и шапка
const ckl = DATA.ck_one, row = (ckl.rows || []).find(r => r.id === 'dist');
if(row){
  CKL = ckl;
  const i = ckl.rows.indexOf(row), html = chkRow(row, i);
  out.вид = {классы: (html.match(/class="ck-r ([^"]*)"/) || [])[1] || '', крестик: html.includes('M6 6l12 12'),
             название: (html.match(/<span class="ck-t">([^<]*)</) || [])[1], подпись: (html.match(/<span class="ck-s">([^<]*)</) || [])[1],
             нажатие: (html.match(/onclick="([^"]*)"/) || [])[1], место: i,
             на_экране: cklSeen(ckl).includes(row)};
}
out.шапка = {со_строкой: cklHeadHtml(DATA.ck_one), без: cklHeadHtml(DATA.ck_none),
             строк_со: cklSeen(DATA.ck_one).length, строк_без: cklSeen(DATA.ck_none).length};
// 2. сводка «К распределению» — на тех же ответах сервера
CR = DATA.cr_two; FB.months = {}; for(const [m, b] of Object.entries(DATA.books || {})) FB.months[m] = b;
const st = crDistState();
out.сводка = {дни: st.pend.map(b => b.day).sort(), сумма: st.sum};
CR = DATA.cr_one; FB.months = {}; for(const [m, b] of Object.entries(DATA.books_one || {})) FB.months[m] = b;
const st1 = crDistState();
out.сводка_один = {дни: st1.pend.map(b => b.day).sort(), сумма: st1.sum};
FB.months = {};

// 3. нажатие и стрелка назад
const путь = async (имя, шаги) => {
  вЧекЛист(); зов.length = 0;
  const экраны = [];
  for(const f of шаги) экраны.push(await шаг(f));
  out[имя] = {экраны, зов: зов.slice(), оболочка: элемент('accOv').классы(), назад: ACC_BACK ? (ACC_BACK.name || 'функция') : null,
              direct: !!(CRD && CRD.direct), в_чек_лист: CKL_RETURN};
};
const dist = () => chkGo('dist', место('dist')), cash = () => chkGo('cash', место('cash'));
await путь('прямо', [dist]);
await путь('прямо_назад', [dist, accBack]);
await путь('прямо_назад_ещё', [dist, accBack, accBack]);
await путь('со_сбора', [cash, () => crStage(2), accBack, accBack]);
await путь('касса_дня', [dist, () => crDistOpenDay(DATA.D1), accBack, accBack]);
await путь('история', [dist, () => crHist(), accBack, accBack]);
await путь('вкладка_сбор', [dist, () => crStage(1), accBack]);
await путь('после_прямого_со_сбора', [cash, () => crStage(2), accBack, accBack]);
ответы.cr = DATA.cr_wait;
await путь('не_сдали', [dist, accBack]);
ответы.cr = DATA.cr_two;
// день сбора — день чек-листа
вЧекЛист(); зов.length = 0; await шаг(dist);
out.день_сбора = зов.filter(x => x.startsWith('GET /api/owner/cash-round'));
// 4. подтверждение и отмена перечитывают значок вкладки
вЧекЛист(); зов.length = 0; await шаг(dist);
CKL = {day: ДЕНЬ, rows: []}; CKL_CNT = {late: 1};
await crDistOk(DATA.D2, undefined, undefined, true); await тик();
out.подтвердили_один = {зов: зов.filter(x => /cklRefresh|book\\/day\\/ok/.test(x)), CKL: CKL, CKL_CNT: CKL_CNT, экран: экран()};
зов.length = 0; CKL = {day: ДЕНЬ, rows: []}; CKL_CNT = {late: 1};
await crDistOk(DATA.D1, undefined, undefined, true); await тик();
out.подтвердили_все = {зов: зов.filter(x => /cklRefresh|book\\/day\\/ok/.test(x)), CKL: CKL, CKL_CNT: CKL_CNT, экран: экран()};
FB.months = {}; for(const [m, b] of Object.entries(DATA.books || {})) FB.months[m] = b;
зов.length = 0; CKL = {day: ДЕНЬ, rows: []}; CKL_CNT = {late: 1};
await fbDayOk(DATA.D1, true); await тик();
out.касса_подтвердила = {зов: зов.filter(x => /cklRefresh|book\\/day\\/ok/.test(x)), CKL: CKL, CKL_CNT: CKL_CNT};
зов.length = 0; CKL = {day: ДЕНЬ, rows: []}; CKL_CNT = {late: 0};
CRH = Object.assign(crHistBlank(), {open: true, page: ДЕНЬ,
  data: {days: [{day: DATA.D1, districts: [], dist: {state: 'ok', aside: 1, collected: 2}}]}});
await crHistDistUndo(DATA.D1); await тик();
out.отменили = {зов: зов.filter(x => /cklRefresh|book\\/day\\/undo/.test(x)), CKL: CKL, CKL_CNT: CKL_CNT};
CRH.open = false;
return out;
`;
(async () => {
  try{
    const f = new (Object.getPrototypeOf(async function(){}).constructor)('DATA', обвязка + код + сценарии);
    console.log(JSON.stringify(await f(DATA)));
  }catch(e){ console.log(JSON.stringify({error: String(e && e.stack || e).slice(0, 600)})); }
})();
"""


def страница(fx, src):
    with tempfile.TemporaryDirectory() as tmp:
        js, data, page = (os.path.join(tmp, x) for x in ("page.js", "data.json", "index.html"))
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        open(page, "w", encoding="utf-8").write(src)
        open(data, "w", encoding="utf-8").write(json.dumps(fx, ensure_ascii=False, default=str))
        r = subprocess.run(["node", js, page, data], capture_output=True, text=True, timeout=120)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:                                               # noqa: BLE001
        return {"error": (r.stderr or r.stdout or "узел ничего не ответил")[-600:]}


def числа(s):
    return [int(x) for x in re.findall(r"\d+", s or "")]


def сумма_подписи(s):
    """«14 и 15 декабря · 25 872 AED» → 25 872: число после «·», пробелы внутри — разряды."""
    хвост = (s or "").split("·")[-1]
    return int("".join(re.findall(r"\d", хвост))) if re.search(r"\d", хвост) else None


def звезда(fx, src):
    шапка("── Б. страница ───────────────────────────────────────────────────")
    D1, D2, ДЕНЬ = fx["D1"], fx["D2"], fx["day"]
    # Распределять нечего: тот же ответ сбора, но день ещё не сдан ни одним районом.
    не_сдали = json.loads(json.dumps(fx["cr_two"]))
    for x in не_сдали.get("days") or []:
        x["ready"] = False; x["wait"] = (x.get("wait") or []) + (x.get("got") or []); x["got"] = []
    for x in не_сдали.get("districts") or []:
        if not x.get("empty"):
            x["done"] = False
    data = {**fx, "cr_wait": не_сдали, "books": fx["book_two"], "books_one": fx["book_one"],
            "ok": {D2: fx.get("ok_D2"), D1: fx.get("ok_D1")}}
    out = страница(data, src)
    eq("Б0 страница исполняется", out.get("error"), None)
    v = out.get("вид") or {}
    r = строка(fx["ck_one"]) or {}
    eq("Б1 строка на экране: красная, с крестиком, название и подпись с сервера",
       (v.get("на_экране"), v.get("классы"), v.get("крестик"), v.get("название"), v.get("подпись")),
       (True, "late", True, ИМЯ, r.get("s")))
    eq("Б1a нажатие зовёт chkGo со своим местом в списке", v.get("нажатие"), f"chkGo('dist', {v.get('место')})")
    ш = out.get("шапка") or {}
    a, b = числа(re.sub(r"<[^>]+>", " ", ш.get("со_строкой") or "")), числа(re.sub(r"<[^>]+>", " ", ш.get("без") or ""))
    eq("Б2 шапка: со строкой на одну задачу и на одну несделанную больше, сделанных столько же",
       (ш.get("строк_со", 0) - ш.get("строк_без", 0), (a[1] - b[1]) if len(a) > 2 and len(b) > 2 else None,
        (a[0] == b[0]) if a and b else None), (1, 1, True))
    с = out.get("сводка") or {}
    r2 = строка(fx["ck_two"]) or {}
    eq("Б3 сводка «К распределению» на этапе — те же дни и та же сумма, что в строке (два дня)",
       (с.get("дни"), с.get("сумма")), (r2.get("days"), сумма_подписи(r2.get("s"))))
    eq("Б3a и в случае владельца (один день)",
       ((out.get("сводка_один") or {}).get("дни"), (out.get("сводка_один") or {}).get("сумма")),
       (r.get("days"), сумма_подписи(r.get("s"))))
    п = out.get("прямо") or {}
    eq("Б4 нажатие — сразу этап «Распределение» того же дня, что у чек-листа",
       (п.get("экраны"), [x for x in п.get("зов") or [] if x.startswith(("accOpen", "GET"))], п.get("direct")),
       (["распределение"], ["accOpen:cashround", f"GET /api/owner/cash-round?day={ДЕНЬ}"], True))
    п = out.get("прямо_назад") or {}
    eq("Б5 стрелка назад с этапа — чек-лист, ровно на шаг, перечитанный с сервера",
       (п.get("экраны"), [x for x in п.get("зов") or [] if x.startswith(("GET /api/owner/checklist", "chkRender"))]),
       (["распределение", "чек-лист"], ["GET /api/owner/checklist", "chkRender"]))
    eq("Б5a оболочка страницы сбора снята — чек-лист со своими полями", п.get("оболочка"), ["show"])
    п = out.get("прямо_назад_ещё") or {}
    eq("Б5b ещё раз назад — раздел закрывается (возврат в чек-лист не повис)",
       (п.get("экраны"), "accClose" in (п.get("зов") or [])), (["распределение", "чек-лист", "closed"], True))
    eq("Б6 со «Сбора выручки» — как было: сбор → вкладка «Распределение» → назад на сбор → назад в чек-лист",
       (out.get("со_сбора") or {}).get("экраны"), ["сбор", "распределение", "сбор", "чек-лист"])
    eq("Б7 с этапа в «Кассу дня» и назад — снова этап, ещё назад — чек-лист",
       (out.get("касса_дня") or {}).get("экраны"), ["распределение", "касса дня", "распределение", "чек-лист"])
    eq("Б8 с этапа в «Историю» и назад — снова этап, ещё назад — чек-лист",
       (out.get("история") or {}).get("экраны"), ["распределение", "история", "распределение", "чек-лист"])
    eq("Б9 вкладка «Сбор» с этапа, потом назад — чек-лист, откуда пришли",
       (out.get("вкладка_сбор") or {}).get("экраны"), ["распределение", "сбор", "чек-лист"])
    eq("Б10 после прямого захода прежний вход со «Сбора выручки» — тот же путь",
       (out.get("после_прямого_со_сбора") or {}).get("экраны"), ["сбор", "распределение", "сбор", "чек-лист"])
    eq("Б11 распределять нечего (районы не сдали) — всё равно этап «Распределение», назад — чек-лист",
       (out.get("не_сдали") or {}).get("экраны"), ["распределение", "чек-лист"])
    eq("Б12 сбор открыт за день чек-листа", out.get("день_сбора"), [f"GET /api/owner/cash-round?day={ДЕНЬ}"])
    п = out.get("подтвердили_один") or {}
    eq("Б13 подтвердили день на этапе — значок вкладки перечитан, чек-лист в памяти сброшен, этап на месте",
       (п.get("зов"), п.get("CKL"), п.get("CKL_CNT"), п.get("экран")),
       (["POST /api/owner/finance/book/day/ok", "cklRefresh"], None, None, "распределение"))
    п = out.get("подтвердили_все") or {}
    eq("Б14 подтвердили последний — то же, и страница вернулась на «Сбор»",
       (п.get("зов"), п.get("CKL"), п.get("CKL_CNT"), п.get("экран")),
       (["POST /api/owner/finance/book/day/ok", "cklRefresh"], None, None, "сбор"))
    п = out.get("касса_подтвердила") or {}
    eq("Б15 подтвердили в «Кассе дня» или «Сейфе» — значок вкладки тоже перечитан",
       (п.get("зов"), п.get("CKL"), п.get("CKL_CNT")), (["POST /api/owner/finance/book/day/ok", "cklRefresh"], None, None))
    п = out.get("отменили") or {}
    eq("Б16 вернули день к распределению из «Истории» — значок вкладки перечитан",
       (п.get("зов"), п.get("CKL"), п.get("CKL_CNT")), (["POST /api/owner/finance/book/day/undo", "cklRefresh"], None, None))
    эмодзи = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️]")
    eq("Б17 в названии и подписи строки эмодзи нет", [bool(эмодзи.search(x)) for x in (ИМЯ, r.get("s") or "")],
       [False, False])


# ── прогон ───────────────────────────────────────────────────────────────────
def подменить(mod, имя, было, стало):
    """Нарочно испорченное правило сервера: функция модуля пересобирается из своего текста с правкой."""
    src = inspect.getsource(getattr(mod, имя))
    assert src.count(было) == 1, (имя, было[:60], src.count(было))
    exec(compile(src.replace(было, стало), mod.__file__, "exec"), mod.__dict__)


ФИКС: dict = {}


async def прогон(порча=None):
    FAIL.clear()
    src = open(PAGE, encoding="utf-8").read()
    прежние, план = {}, None
    if порча:
        где, имя, было, стало = порча
        if где == "сервер":
            прежние[имя] = getattr(own, имя)
            подменить(own, имя, было, стало)
        elif где == "план":
            план = own.CHK_PLAN[:]
            own.CHK_PLAN[:] = [p for p in own.CHK_PLAN if p[0] != ID] + [p for p in own.CHK_PLAN if p[0] == ID]
        else:
            assert src.count(было) == 1, (где, было[:60], src.count(было))
            src = src.replace(было, стало)
    try:
        if порча and порча[0] == "страница" and ФИКС:
            fx = ФИКС                                # ответы сервера те же, что в чистом прогоне
        else:
            fx = await сервер()
            if not порча:
                ФИКС.update(fx)
        звезда(fx, src)
    except Exception as e:                                          # noqa: BLE001
        FAIL.append(f"упал: {type(e).__name__}: {e}")
    finally:
        for имя, f in прежние.items():
            setattr(own, имя, f)
        if план is not None:
            own.CHK_PLAN[:] = план
    return list(FAIL)


ГОТОВ = "    ready = sorted({x[\"day\"] for x in (cr.get(\"days\") or []) if x.get(\"ready\") and x.get(\"day\")})\n"
ОТСЕВ = "    left = [d for d in ready if not (marks.get(d) or {}).get(\"ok\")]\n"
ВЫРУЧКА = "    days = [d for d in left if int((rows.get(d) or {}).get(\"base\") or 0) > 0]\n"
КНИГА = ("    if not left:\n        return [], 0\n    import finance_routes as fr\n    rows: dict = {}\n"
         "    for month in sorted({d[:7] for d in left}):\n")
СУММА = "    return days, sum(int(rows[d][\"base\"]) for d in days)\n"
ЦВЕТ = "        row.update({\"state\": \"late\" if dist_days[0] < day else \"now\", \"due\": \"\", \"late_min\": 0,\n"
ЛОВИМ = "    try:\n        dist_days, dist_sum = await _chk_dist(cr)\n    except Exception as e:                       # noqa: BLE001\n        log.warning(f\"[chk] распределение не посчитано: {e}\")\n        dist_days, dist_sum = [], 0\n"

ПОРЧИ = [
    ("строки распределения нет — как до 16 дек 2026",
     ("сервер", "handle_checklist", "    if dist_days:\n", "    if False:\n")),
    ("день в строке и до того, как районы сдали",
     ("сервер", "_chk_dist", ГОТОВ, ГОТОВ.replace(" if x.get(\"ready\") and x.get(\"day\")", " if x.get(\"day\")"))),
    ("подтверждённый день остаётся в строке",
     ("сервер", "_chk_dist", ОТСЕВ, "    left = list(ready)\n")),
    ("готовый день без выручки — тоже в строке",
     ("сервер", "_chk_dist", ВЫРУЧКА, "    days = [d for d in left if d in rows]\n")),
    ("сумма — выручка по приложению из сбора, а не из книги («сдали по факту» не видно)",
     ("сервер", "_chk_dist", СУММА,
      "    net = {x[\"day\"]: int(x.get(\"net\") or 0) for x in cr.get(\"days\") or []}\n"
      "    return days, sum(net.get(d, 0) for d in days)\n")),
    ("красная «опаздывает» и за эти сутки",
     ("сервер", "handle_checklist", ЦВЕТ, ЦВЕТ.replace("\"late\" if dist_days[0] < day else \"now\"", "\"late\""))),
    ("цвет по плану: за эти сутки — зелёная «впереди»",
     ("сервер", "handle_checklist", ЦВЕТ, ЦВЕТ.replace("\"state\": \"late\" if dist_days[0] < day else \"now\", ", ""))),
    ("строка ведёт на «Сбор выручки», а не на этап",
     ("сервер", "handle_checklist", "False, now, day, plan, go=\"dist\", n=len(dist_days))",
      "False, now, day, plan, go=\"cash\", n=len(dist_days))")),
    ("в подписи нет дней",
     ("сервер", "handle_checklist", "f\"{_chk_days_human(dist_days)} · {dist_sum:,}\"", "f\"{dist_sum:,}\"")),
    ("книга собирается за все готовые дни, и за подтверждённые",
     ("сервер", "_chk_dist", КНИГА,
      "    import finance_routes as fr\n    rows: dict = {}\n    for month in sorted({d[:7] for d in ready}):\n")),
    ("книга упала — чек-лист падает целиком",
     ("сервер", "handle_checklist", ЛОВИМ, "    dist_days, dist_sum = await _chk_dist(cr)\n")),
    ("строка не на своём месте в плане — в конце списка",
     ("план", None, None, None)),
    # страница
    ("нажатие никуда не ведёт — у строки нет перехода",
     ("страница", None, "  dist:      () => { CR_GO = 2; CR_DIRECT = true; accOpen('cashround'); },\n", "")),
    ("нажатие открывает «Сбор», а не этап «Распределение»",
     ("страница", None, "  dist:      () => { CR_GO = 2; CR_DIRECT = true; accOpen('cashround'); },\n",
      "  dist:      () => accOpen('cashround'),\n")),
    ("распределять нечего — вместо этапа остаётся «Сбор», как до 27 дек 2026",
     ("страница", None, "  if(go === 2){\n    crDist();\n", "  if(go === 2 && crDistState().ready.length){\n    crDist();\n")),
    ("стрелка назад с этапа — на «Сбор», а не в чек-лист",
     ("страница", None, "    if(direct){ CRD.direct = true; ACC_BACK = null; }", "    if(direct){ CRD.direct = true; }")),
    ("прямой заход не помнится на этапе",
     ("страница", None, "    if(direct){ CRD.direct = true; ACC_BACK = null; }", "    if(direct){ ACC_BACK = null; }")),
    ("«Касса дня» теряет прямой заход",
     ("страница", None, "ACC_BACK = () => { CR_DAY = d0; CR_GO = 2; CR_DIRECT = direct; accOpen('cashround'); };",
      "ACC_BACK = () => { CR_DAY = d0; CR_GO = 2; accOpen('cashround'); };")),
    ("«История» не запоминает прямой заход",
     ("страница", None, "direct: from2 && !!CRD.direct,", "direct: false,")),
    ("«История» теряет прямой заход",
     ("страница", None, "  if(from2){ CR_GO = 2; CR_DIRECT = direct; }", "  if(from2){ CR_GO = 2; }")),
    ("чек-лист не снимает оболочку страницы сбора",
     ("страница", None, "classList.remove('apg', 'sdc');", "classList.remove('apg');")),
    ("подтверждение на этапе не перечитывает значок вкладки",
     ("страница", None, "  CKL = null; CKL_CNT = null; cklRefresh();   // строка чек-листа «Распределение»: чек-лист перечитается при возврате, значок вкладки — сразу\n", "")),
    ("подтверждение в «Кассе дня» не перечитывает значок вкладки",
     ("страница", None, "    CKL = null; CKL_CNT = null; cklRefresh();   // строка чек-листа «Распределение» — как после этапа «Распределение»\n", "")),
    ("отмена из «Истории» не перечитывает значок вкладки",
     ("страница", None, "FB_CR_AT = 0; CKL = null; CKL_CNT = null; cklRefresh();", "FB_CR_AT = 0; CKL = null;")),
]


async def main():
    провалы = await прогон()
    ВСЕГО_ПУНКТОВ[0] = 0
    if провалы:
        print(f"\nПРОВАЛЫ ({len(провалы)}): {провалы}")
        return 1
    if "--без-порч" in sys.argv:
        print("\nВСЁ СОШЛОСЬ")
        return 0
    шапка("── В. чуткость: нарочно испорченные правила ──────────────────────")
    ТИХО[0] = True
    не_пойманы = []
    for имя, порча in ПОРЧИ:
        все = await прогон(порча)
        упал = [f for f in все if f.startswith("упал") or f.startswith("Б0 ")]
        провалы = [f for f in все if f not in упал]
        n = len(провалы)
        if упал:
            print(f"  ..   {имя} — прогон упал или страница не исполнилась: {упал[0][:120]}", flush=True)
        кто = ", ".join(sorted({f.split(" ")[0] for f in провалы}))
        print(("  ok  " if n else "  FAIL") + f" {имя} — провалов {n}" + (f" ({кто})" if n else ""), flush=True)
        if not n:
            не_пойманы.append(имя)
    ТИХО[0] = False
    FAIL.clear()
    eq(f"В все {len(ПОРЧИ)} порч пойманы", не_пойманы, [])
    if FAIL:
        print(f"\nПРОВАЛЫ ({len(FAIL)}): {FAIL}")
        return 1
    print(f"\nВСЁ СОШЛОСЬ (порч {len(ПОРЧИ)}, все пойманы)")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
