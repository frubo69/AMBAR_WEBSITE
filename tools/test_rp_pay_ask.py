"""STAR → «РП−» и «Кошелёк»: чем платили — наличными или криптой; трата криптой уходит
с кошелька; отчёт кошелька сверяется с книгой.

Владелец, 16 дек 2026, около 01:55 по Дубаю: «Почему, когда я заполняю rp-, мне не
предлагаются опции, откуда это списывать, из наличных или из крипты… Почему ты просто
из РП берешь? Ведь у нас тогда получается на кошельке сумма остается та же самая…
можно к этой цифре добавить еще вторым значением, типа поступило на кошелек, потратил
или там расход… и потом, когда загружается отчет, смотреть, совпадает ли… Нужно сделать
все максимально понятно и максимально правильно… От и до. На всех этапах».

Что было (по журналу сервера; боевая база не читалась): страница спрашивала «Чем
платили?» только при крипте в кармане РП, иначе молча писала «наличными»; загрузка
отчёта 15 дек второй раз завела траты 8 дек, внесённые рукой 11 и 9 дек (отчёт сверялся
с записями только того же дня) — карман крипты РП ушёл вниз; сверку сервер считал, но
страница её не показывала.

Исполняется настоящее: ручки сервера на базе в памяти (запись, смена способа, отмена,
загрузка отчёта держателя, кошелёк, сверка, «внести», «не в книгу») и функции страницы
из owner/index.html в node. Ожидаемое посчитано здесь вторым счётом: было + поступило −
потратили = осталось — по строкам выдуманного отчёта и по записям сценария.

  А. 15 декабря, как было: отчёт завёл траты, потом их же внесли рукой другим днём со
     страницы, открытой до выкладки, — задвоение; сервер при запуске (heal) оставляет
     записи человека, строки отчёта ссылаются на них; второй запуск ничего не находит;
     убрали запись человека — запись из отчёта вернулась.
  Б. Отчёт после записей рукой: те же траты другим днём не задваиваются; расход, у
     которого не спросили, чем платили, а он есть в отчёте, — «криптой»; ответили
     «наличными» — не трогается; трата, которой в книге нет, — заведена.
  В. Сверка: у приложения и у кошелька — было, поступило, потратили, осталось;
     «Осталось · Кошелёк» = «Остаток по отчёту»; «Осталось · Приложение» = крипта РП
     книги; по сменам; разница раскладывается по записям без остатка.
  Г. Расход криптой после отчёта сразу уменьшает остаток кошелька; наличными — нет.
  Д. Вопросы сервера: та же трата уже в отчёте («это он» / «это другой»), крипты в
     кармане меньше («записать всё равно»); страница, открытая до выкладки, без
     вопросов — задвоение снимает следующая загрузка.
  Е. Смена способа у внесённого расхода и её отказы.
  Ж. «Не сошлось»: «Наличными», «Отменить», «Внести», «Не в книгу».
  З. Страница: «Чем платили?» — всегда, с остатками; ответ уходит и «наличными»;
     вопросы сервера; способ словами в строках; кнопка «Криптой» в «Истории»; «Сверка»
     и «По сменам»; «Не сошлось»; итог загрузки отчёта.
  И. Чуткость: испорченные правила сервера и страницы тест ловит пунктами (упавший
     прогон поимкой не считается).

    python3 tools/test_rp_pay_ask.py
"""
import asyncio, base64, inspect, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""                          # до импорта кода проекта: ни в базу, ни в телеграм
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, finance_routes as fr, owner_auth, backdate, rates          # noqa: E402
import crypto_book as cb, fin_start, wallet_ledger as WL, tron        # noqa: E402
import wallet_routes as wr, wallet_check as wc                        # noqa: E402
from wallet_report_fixture import отчёт_xlsx                           # noqa: E402
import test_fin_done_flow as DF                                       # noqa: E402 — как вырезать куски страницы

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL, ВСЕГО, ТИХО = [], [0], [False]


def eq(имя, дали, ждём):
    ок = дали == ждём
    if not ТИХО[0]:
        ВСЕГО[0] += 1
        print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


def раздел(t):
    if not ТИХО[0]:
        print(t)


СЕГОДНЯ, МЕС = "2026-12-15", "2026-12"
Д = lambda n: f"2026-12-{n:02d}"                                     # noqa: E731
ENTRY, PAY, REPORT = "/api/owner/finance/book/entry", "/api/owner/finance/book/entry/pay", "/api/owner/wallet/report"
RECON, WALLET = "/api/owner/wallet/recon", "/api/owner/wallet"
ENTER, ASSIGN = "/api/owner/wallet/ledger/enter", "/api/owner/wallet/ledger/assign"
КУРС = 3.5
ОТКРЫТИЕ = 20000.0          # на кошельке утром 8 декабря — и крипта РП на начало учёта (rp_cr_open)
# Заказы криптой: день → AED. Отчёт несёт их же приходом.
ЗАКАЗЫ = {Д(8): 7000.0, Д(9): 3500.0, Д(10): 700.0}
ЗАКАЗ_14 = 350.0
ПРИХОД, ВЫВОД = "Приход от клиента", "Вывод USDT"
# Строки отчёта держателя (время по Дубаю, после 10:00 — учётный день тот же).
ОП1 = [
    ("08.12.2026 12:00", ПРИХОД, 7000, "заказ"),
    ("08.12.2026 15:00", ВЫВОД, -12000, "Снятие наличных"),
    ("08.12.2026 15:30", ВЫВОД, -734, "Снятие наличных банкомат"),
    ("08.12.2026 16:00", ВЫВОД, -3250, "Авиабилет Ташкент - Дубай"),
    ("09.12.2026 13:00", ПРИХОД, 3500, "заказ"),
    ("09.12.2026 20:00", ВЫВОД, -200, "Вода в офис"),
    ("10.12.2026 14:00", ВЫВОД, -1400, "VIP ENOC: баланс 1400"),
    ("10.12.2026 18:00", ПРИХОД, 700, "заказ"),
    ("11.12.2026 12:00", ВЫВОД, -500, "Подписка ChatGPT PLUS"),
]
ОП2 = ОП1 + [
    ("12.12.2026 14:00", ВЫВОД, -300, "Такси"),
    ("13.12.2026 14:00", ВЫВОД, -650, "Шиномонтаж"),
    ("14.12.2026 12:00", ВЫВОД, -460, "Запчасти"),
    ("14.12.2026 13:00", ВЫВОД, -250, "Ремонт телефона"),
    ("14.12.2026 15:00", ВЫВОД, -120, "Мойка машины"),
    ("14.12.2026 16:00", ПРИХОД, 350, "заказ"),
]


def отчёт(ops):
    """Строки в формате отчёта держателя: остаток после каждой — второй счёт от открытия."""
    out, бал = [], ОТКРЫТИЕ
    for i, (когда, вид, aed, что) in enumerate(ops, 1):
        бал = round(бал + aed, 2)
        out.append([i, когда, вид, "USDT", round(abs(aed) / КУРС, 2), КУРС, aed, бал, что])
    return out


def остаток_отчёта(ops):
    return round(ОТКРЫТИЕ + sum(a for _, _, a, _ in ops), 2)


def n2(v):
    return round(float(v or 0) + 0.0, 2)


def копия(x):
    return json.loads(json.dumps(x, default=str))


# ── обвязка сервера ─────────────────────────────────────────────────────────
owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
ПИСЬМА = []
async def _письмо(day, by, title, text=""): ПИСЬМА.append((day, title))   # noqa: E302
backdate.notify = _письмо
async def _курс(): return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.67}]}   # noqa: E302
rates.get_rates = _курс
wr._rate = lambda: КУРС
wr.TRON_RECEIVE_ADDRESS = "TTestWallet00000000000000000000001"
async def _old(): return []                                                # noqa: E302
wr.old_addresses = _old
async def _bal(a): return {"usdt": 0, "trx": 0, "unknown": False}         # noqa: E302
async def _tr(a, limit=200, pages=6, min_ts=0): return []                  # noqa: E302
tron.get_balance, tron.get_transfers = _bal, _tr
async def _собрано(day, *a, **k): return [], []                           # noqa: E302
fr._cash_wait = _собрано


async def база(имя):
    """Чистая база: учёт с 8 декабря, крипта РП на начало — то, что было на кошельке утром 8-го,
    отчёт держателя идёт в книгу, заказы криптой 8–10 декабря."""
    fr._biz_day = lambda *a, **k: СЕГОДНЯ
    db._db = AsyncMongoMockClient()[имя]
    wr._drop_cache()
    await db.setting_set(cb.KEY, {"start_ts": 1764547200000, "open_aed": 0, "rate": КУРС})
    await fin_start.set_day(Д(8), "тест")
    # наличные РП на начало: чего на счету нет, с 27 дек 2026 не потратить (tools/test_no_minus.py)
    await db.fin_month_set(МЕС, {"norm": 8000, "rp_cr_open": ОТКРЫТИЕ, "rp_open": 2000})
    await db.setting_set(WL.BOOK_KEY, {"on": True})
    for i, (день, сумма) in enumerate(ЗАКАЗЫ.items()):
        await заказ(f"K{i}", день, сумма)


async def заказ(oid, день, сумма):
    await db._db.orders.insert_one({"order_id": oid, "day": день, "timestamp": f"{день}T14:00:00", "status": "delivered",
                                    "total": сумма, "tip": 0, "office_id": "jvc", "payment_method": "crypto", "paid": True})


class Мягкий(dict):
    """Ответ сервера, у которого может не быть поля: испорченный код должен проваливать
    пункты, а не ронять тест. Нет поля — пустой Мягкий: в счёте он ноль, в строке — пусто."""
    def __missing__(self, k):
        return Мягкий()

    def __float__(self):
        return 0.0

    __add__ = __radd__ = lambda self, o: o if not self else NotImplemented
    __sub__ = lambda self, o: -o if not self and not isinstance(o, str) else NotImplemented
    __rsub__ = lambda self, o: o if not self else NotImplemented
    __neg__ = lambda self: 0.0 if not self else NotImplemented
    __hash__ = lambda self: 0


def мягко(x):
    if isinstance(x, dict):
        return Мягкий({k: мягко(v) for k, v in x.items()})
    if isinstance(x, list):
        return [мягко(v) for v in x]
    return x


class Сервер:
    """Ручки сервера через настоящий aiohttp: то, что видит страница."""
    def __init__(self, cl):
        self.cl, self.H = cl, {"Authorization": "tma 1"}

    async def зови(self, метод, путь, b=None, params=None):
        r = await self.cl.request(метод, путь, json=b, params=params, headers=self.H)
        try:
            return r.status, мягко(await r.json())
        except Exception:                                         # noqa: BLE001
            return r.status, Мягкий()

    async def запись(self, **b):
        return await self.зови("POST", ENTRY, {"as": "Старший", **b})

    async def убрать(self, eid):
        return await self.зови("DELETE", ENTRY, {"id": eid, "as": "Старший"})

    async def способ(self, **b):
        return await self.зови("POST", PAY, {"as": "Старший", **b})

    async def отчёт(self, ops, имя="crypto_wallet_report.xlsx"):
        return await self.зови("POST", REPORT, {"name": имя, "as": "Старший",
                                               "data": base64.b64encode(отчёт_xlsx(отчёт(ops))).decode()})

    async def сверка(self, month=""):
        return (await self.зови("GET", RECON, params={"month": month} if month else None))[1]

    async def кошелёк(self):
        return (await self.зови("GET", WALLET, params={"fresh": "1"}))[1]

    async def книга(self, month=МЕС):
        return мягко(копия(await fr.build(month)))


def сверка_законы(rc):
    """Тождества сверки: остаток = было + поступило − потратили, у обоих; разница трат —
    ровно по записям «нет в отчёте», «нет в РП−», «сумма другая»."""
    ins, outs, rest = rc["in"], rc["out"], rc["rest"]
    return (n2(rc["open"] + ins["app"] + rc["extra"] - rc["skip"] - outs["app"]) == n2(rest["app"]),
            n2(rc["open"] + ins["wal"] + rc["extra"] - rc["skip"] - outs["wal"] + rc["gap"]) == n2(rest["wal"]),
            n2(sum(x["diff"] for x in rc["other"]) + sum(x["amount"] for x in rc["no_book"]) - sum(x["amount"] for x in rc["no_report"])) == n2(outs["diff"]),
            n2(ins["diff"] - outs["diff"] + rc["gap"]) == n2(rest["diff"]),
            n2(sum(x["in_app"] for x in rc["days"])) == n2(ins["app"]), n2(sum(x["out_wal"] for x in rc["days"])) == n2(outs["wal"]))


def коротко(rc):
    """Сверка одной строкой чисел: было, поступило (прил./кош.), потратили, осталось, разница, ок."""
    return (n2(rc.get("open")), n2(rc["in"]["app"]), n2(rc["in"]["wal"]), n2(rc["out"]["app"]), n2(rc["out"]["wal"]),
            n2(rc["rest"]["app"]), n2(rc["rest"]["wal"]), n2(rc["rest"]["diff"]), rc["ok"])


def списки(rc):
    return ([(x["day"], x["amount"]) for x in rc["no_report"]], [(x["day"], x["amount"], x["desc"]) for x in rc["no_book"]],
            [(x["day"], x["amount"], x["wal"], x["diff"]) for x in rc["other"]])


async def строка_отчёта(desc):
    """Строка журнала отчёта целиком (и was — прежняя запись, которую строка помнит)."""
    return мягко(await db._db.wallet_ledger.find_one({"desc": desc}) or {})


# ── А. 15 декабря, как было ──────────────────────────────────────────────────
async def раздел_а(Ф):
    раздел("── А. 15 декабря: те же траты внесены рукой и заведены отчётом ──────")
    await база("ambar_rp_pay_a")
    app = web.Application(); fr.setup(app); wr.setup(app)
    async with TestClient(TestServer(app)) as cl:
        S = Сервер(cl)
        # рукой — раньше отчёта и другим днём, чем строка отчёта
        _, h1 = await S.запись(day=Д(10), book="in", amount=12000, src="crypto", comment="снял наличными", ask=1)
        _, h2 = await S.запись(day=Д(10), book="in", amount=734, src="crypto", comment="снял наличными", ask=1)
        _, h3 = await S.запись(day=Д(9), book="rp", amount=3250, pay="crypto", comment="Билет Ташкент", ask=1)
        eq("три траты рукой записаны", [bool(x.get("ok")) for x in (h1, h2, h3)], [True] * 3)
        # загрузка 15 дек: до 16 дек 2026 отчёт сверялся с записями только того же дня
        было = (wc.WINDOW, wc.FEE_DAYS)
        wc.WINDOW, wc.FEE_DAYS = 0, 0
        try:
            st, up = await S.отчёт(ОП1)
        finally:
            wc.WINDOW, wc.FEE_DAYS = было
        L = up.get("ledger") or {}
        eq("отчёт по старому правилу (только тот же день): заведены все шесть трат, и те три — второй раз",
           (st, L.get("booked"), sorted(x["amount"] for x in L.get("entered") or [])), (200, 6, [200.0, 500.0, 734.0, 1400.0, 3250.0, 12000.0]))
        авто = мягко({x["amount"]: x["id"] for x in L["entered"]})
        # владелец убрал запись 3 250, заведённую отчётом (так было 15 дек)
        st, _ = await S.убрать(авто[3250.0])
        s = await cb.state()
        двойной = n2(ОТКРЫТИЕ + sum(ЗАКАЗЫ.values()) - 2 * (12000 + 734) - 3250 - 200 - 1400 - 500)
        eq("до починки: выводы 12 000 и 734 в книге дважды — крипта РП меньше на 12 734", (st, s["rp"]), (200, двойной))
        rc = await S.сверка()
        eq("…и сверка это видит: у кошелька 13 116, у приложения 382, в «нет в отчёте» — два вывода рукой",
           (rc.get("ok"), n2(rc["rest"]["wal"]), n2(rc["rest"]["app"]), n2(rc["rest"]["diff"]), sorted(списки(rc)[0]), списки(rc)[1:]),
           (False, остаток_отчёта(ОП1), двойной, 12734.0, [(Д(10), 734.0), (Д(10), 12000.0)], ([], [])))
        async with fr._CR_LOCK:
            слито = await wc.heal()
        eq("запуск сервера (heal): два вывода 8 декабря слиты с записями 10 декабря",
           sorted((x["day"], x["amount"], x["hand_day"], x["cash"]) for x in слито), [(Д(8), 734.0, Д(10), True), (Д(8), 12000.0, Д(10), True)])
        eq("записи, заведённые отчётом, убраны; записи человека на месте",
           [bool(await db.fin_entry_get(авто[a])) for a in (12000.0, 734.0)] + [bool(await db.fin_entry_get(x["id"])) for x in (h1, h2)], [False, False, True, True])
        r12 = await строка_отчёта("Снятие наличных")
        eq("строка отчёта ссылается на запись человека, прежняя запись хранится у строки",
           (r12.get("book"), (r12.get("was") or {}).get("_id")), ("dup:" + h1["id"], авто[12000.0]))
        s = await cb.state()
        верно = n2(ОТКРЫТИЕ + sum(ЗАКАЗЫ.values()) - 12000 - 734 - 3250 - 200 - 1400 - 500)
        eq("крипта РП — как на кошельке по отчёту", (s["rp"], верно), (остаток_отчёта(ОП1), остаток_отчёта(ОП1)))
        rc = await S.сверка()
        eq("сверка сошлась: осталось у приложения и у кошелька одно", коротко(rc)[5:], (верно, верно, 0.0, True))
        async with fr._CR_LOCK:
            eq("второй запуск ничего не находит", await wc.heal(), [])
        st, up = await S.отчёт(ОП1)
        L = up.get("ledger") or {}
        eq("тот же отчёт ещё раз: ничего не заведено, ничего не слито, повторов нет",
           (st, L.get("booked"), L.get("entered"), up["ledger"].get("merged"), (up.get("recon") or {}).get("ok")), (200, 0, [], [], True))
        # убрали запись человека — вернулась та, что завёл отчёт
        st, _ = await S.убрать(h2["id"])
        вернулась = await db.fin_entry_get(авто[734.0])
        eq("убрали вывод 734 рукой — вывод из отчёта вернулся тем же id, строка снова ссылается на него",
           (st, bool(вернулась), (вернулась or {}).get("wal") == (await строка_отчёта("Снятие наличных банкомат"))["_id"],
            (await строка_отчёта("Снятие наличных банкомат")).get("book")), (200, True, True, "entry:" + авто[734.0]))
        eq("сверка по-прежнему сходится", (await S.сверка()).get("ok"), True)
        Ф["heal"] = слито


# ── Б–Ж. Новый порядок ───────────────────────────────────────────────────────
async def сценарий():
    Ф = {"today": СЕГОДНЯ, "month": МЕС}
    del ПИСЬМА[:]
    await раздел_а(Ф)
    await база("ambar_rp_pay_b")
    app = web.Application(); fr.setup(app); wr.setup(app)
    async with TestClient(TestServer(app)) as cl:
        S = Сервер(cl)
        раздел("── Б. Записи рукой, потом отчёт ────────────────────────────────────")
        _, H1 = await S.запись(day=Д(11), book="in", amount=12000, src="crypto", comment="снял наличными", ask=1)
        _, H2 = await S.запись(day=Д(11), book="in", amount=734, src="crypto", comment="снял наличными", ask=1)
        _, H3 = await S.запись(day=Д(9), book="rp", amount=3250, pay="crypto", comment="Билет Ташкент", ask=1)
        _, H4 = await S.запись(day=Д(10), book="rp", amount=1400, comment="ENOC")            # страница до 16 дек: без «чем платили»
        _, H5 = await S.запись(day=Д(9), book="rp", amount=200, pay="cash", comment="Вода", ask=1)
        _, H6 = await S.запись(day=Д(12), book="rp", amount=300, pay="crypto", comment="Такси", ask=1)
        eq("шесть записей рукой приняты", [bool(x.get("ok")) for x in (H1, H2, H3, H4, H5, H6)], [True] * 6)
        e4, e5 = await db.fin_entry_get(H4["id"]), await db.fin_entry_get(H5["id"])
        eq("ответ «наличными» лежит в записи; без ответа — поля нет", (e5.get("pay"), "pay" in e4), ("cash", False))
        s0 = await S.книга()
        eq("крипта РП до отчёта: открытие + заказы − выводы, расход и такси криптой",
           n2(s0["safe"]["rp_cr"]), n2(ОТКРЫТИЕ + sum(ЗАКАЗЫ.values()) - 12000 - 734 - 3250 - 300))
        st, up = await S.отчёт(ОП1)
        Ф["up1"] = копия(up)
        L = up.get("ledger") or {}
        eq("отчёт загружен: три траты узнаны в записях другого дня, ни одна не заведена второй раз",
           (st, L.get("dup"), sorted(x["amount"] for x in L.get("entered") or [])), (200, 3, [200.0, 500.0]))
        eq("расход 1 400 без ответа «чем платили» есть в отчёте — теперь криптой",
           [(x["id"], x["day"], x["amount"]) for x in L.get("switched") or []], [(H4["id"], Д(10), 1400.0)])
        e4, e5 = await db.fin_entry_get(H4["id"]), await db.fin_entry_get(H5["id"])
        eq("…в записи — «криптой»; «Вода» с ответом «наличными» не тронута, «Вода в офис» из отчёта — отдельной записью",
           (e4.get("pay"), e5.get("pay"), [x["desc"] for x in L["entered"] if x["amount"] == 200.0]), ("crypto", "cash", ["Вода в офис"]))
        eq("слито ничего (задвоений нет)", L.get("merged"), [])
        for ключ, x in (("Снятие наличных", H1), ("Снятие наличных банкомат", H2), ("Авиабилет Ташкент - Дубай", H3), ("VIP ENOC: баланс 1400", H4)):
            r = await строка_отчёта(ключ)
            eq(f"строка «{ключ}» ссылается на запись человека", r.get("book"), "dup:" + x["id"])
        раздел("── В. Сверка ─────────────────────────────────────────────────────")
        rc = Ф["rc1"] = await S.сверка()
        потрачено = n2(12000 + 734 + 3250 + 1400 + 200 + 500 + 300)
        осталось = n2(ОТКРЫТИЕ + sum(ЗАКАЗЫ.values()) - потрачено)
        eq("было 20 000; поступило 11 200 и 11 200; потратили 18 384 и 18 384; осталось 12 816 и 12 816; сошлось",
           коротко(rc), (ОТКРЫТИЕ, 11200.0, 11200.0, потрачено, потрачено, осталось, осталось, 0.0, True))
        eq("тождества сверки", сверка_законы(rc), (True,) * 6)
        eq("«не сошлось» пусто", списки(rc), ([], [], []))
        eq("сверка — с первого дня учёта по сегодня", (rc["month"], rc["from"], rc["to"], rc["now"]), (МЕС, Д(8), СЕГОДНЯ, True))
        eq("по сменам: приход у обоих, траты — днём строки отчёта, такси после отчёта — своим днём",
           [(x["day"], x["in_app"], x["in_wal"], x["out_app"], x["out_wal"]) for x in rc["days"]],
           [(Д(12), 0.0, 0.0, 300.0, 300.0), (Д(11), 0.0, 0.0, 500.0, 500.0), (Д(10), 700.0, 700.0, 1400.0, 1400.0),
            (Д(9), 3500.0, 3500.0, 200.0, 200.0), (Д(8), 7000.0, 7000.0, 15984.0, 15984.0)])
        w = Ф["w1"] = await S.кошелёк()
        b = await S.книга()
        eq("«Остаток по отчёту» = «Осталось · Кошелёк» = крипта РП книги = «на кошельке» книги",
           (w["book"]["wallet"], w["recon"]["rest"]["wal"], n2(b["safe"]["rp_cr"]), b["crypto"]["wallet"]), (осталось,) * 4)
        eq("последняя строка отчёта 13 116, такси после неё — 300", (w["book"]["report"]["spent_after"], остаток_отчёта(ОП1)), (300.0, 13116.0))
        Ф["book1"] = b

        раздел("── Г. Расход после отчёта ───────────────────────────────────────")
        st, r = await S.запись(day=Д(13), book="rp", amount=650, pay="crypto", comment="Шиномонтаж", ask=1)
        Ф["add650"] = копия(r)
        w = await S.кошелёк()
        eq("расход 650 криптой — остаток кошелька сразу меньше на 650, книга говорит то же",
           (st, r.get("in_report"), w["book"]["wallet"], r["book"]["crypto"]["wallet"], n2(r["book"]["safe"]["rp_cr"])), (200, False, n2(осталось - 650), n2(осталось - 650), n2(осталось - 650)))
        нал0 = n2(r["book"]["safe"]["rp"])
        st, r = await S.запись(day=Д(13), book="rp", amount=80, pay="cash", comment="Хлеб", ask=1)
        H80 = r.get("id")
        w = await S.кошелёк()
        eq("расход 80 наличными: кошелёк и крипта РП те же, наличные РП меньше на 80",
           (st, w["book"]["wallet"], n2(r["book"]["safe"]["rp_cr"]), n2(r["book"]["safe"]["rp"])), (200, n2(осталось - 650), n2(осталось - 650), n2(нал0 - 80)))
        rc = await S.сверка()
        eq("сверка сошлась: потратили 19 034 у обоих", коротко(rc)[3:], (n2(потрачено + 650), n2(потрачено + 650), n2(осталось - 650), n2(осталось - 650), 0.0, True))

        раздел("── Д. Второй отчёт, вопросы сервера ──────────────────────────────")
        await заказ("K14", Д(14), ЗАКАЗ_14)
        _, H7 = await S.запись(day=Д(14), book="rp", amount=457, pay="crypto", comment="Запчасти", ask=1)
        st, up = await S.отчёт(ОП2)
        Ф["up2"] = копия(up)
        L = up["ledger"]
        eq("второй отчёт: заведены «Ремонт телефона» и «Мойка машины», задвоений нет",
           (st, sorted((x["amount"], x["desc"]) for x in L["entered"]), L["switched"], L["merged"]),
           (200, [(120.0, "Мойка машины"), (250.0, "Ремонт телефона")], [], []))
        авто = мягко({x["amount"]: x["id"] for x in L["entered"]})
        rc = Ф["rc2"] = await S.сверка()
        потрачено2 = n2(потрачено + 650 + 457 + 250 + 120)
        осталось2 = n2(ОТКРЫТИЕ + sum(ЗАКАЗЫ.values()) + ЗАКАЗ_14 - потрачено2)
        eq("запчасти: внесено 457, в отчёте 460 — «сумма другая», разница −3",
           (коротко(rc), списки(rc)), ((ОТКРЫТИЕ, 11550.0, 11550.0, потрачено2, n2(потрачено2 + 3), осталось2, остаток_отчёта(ОП2), -3.0, False),
                                      ([], [], [(Д(14), 457.0, 460.0, 3.0)])))
        eq("тождества сверки", сверка_законы(rc), (True,) * 6)
        eq("кошелёк: остаток — последняя строка второго отчёта", (await S.кошелёк())["book"]["wallet"], остаток_отчёта(ОП2))
        # та же трата рукой, а отчёт её уже завёл
        записей_14 = len(await db.fin_entries_get(Д(14), Д(14)))
        st, r = await S.запись(day=Д(14), book="rp", amount=250, pay="crypto", comment="Ремонт телефона", ask=1)
        Ф["in_report"] = копия(r)
        t = r.get("twin") or {}
        eq("«Ремонт телефона» 250 рукой — вопрос: уже есть в отчёте (какая запись, день, сумма, что)",
           (st, r.get("error"), t.get("id"), t.get("day"), t.get("amount"), t.get("desc"), t.get("cash")),
           (409, "in_report", авто[250.0], Д(14), 250.0, "Ремонт телефона", False))
        eq("пока не ответили — ничего не записано", len(await db.fin_entries_get(Д(14), Д(14))), записей_14)
        st, r = await S.запись(day=Д(14), book="rp", amount=250, pay="crypto", comment="Ремонт телефона", ask=1, twin=t.get("id"))
        Ф["twin_ok"] = копия(r)
        hand = r.get("id")
        r250 = await строка_отчёта("Ремонт телефона")
        eq("«Это он»: осталась запись человека, запись из отчёта убрана, строка ссылается на запись человека",
           (st, r.get("in_report"), bool(await db.fin_entry_get(авто[250.0])), r250.get("book")), (200, True, False, "dup:" + hand))
        eq("сверка та же — только «сумма другая»", (коротко(await S.сверка())[5:], списки(await S.сверка())[:2]), ((осталось2, остаток_отчёта(ОП2), -3.0, False), ([], [])))
        st, _ = await S.убрать(hand)
        eq("убрали запись человека — вернулась запись из отчёта", (st, bool(await db.fin_entry_get(авто[250.0])), (await строка_отчёта("Ремонт телефона")).get("book")),
           (200, True, "entry:" + авто[250.0]))
        st, r = await S.запись(day=Д(14), book="rp", amount=250, pay="crypto", comment="Ремонт телефона", ask=1, twin="no")
        другой = r.get("id")
        rc = await S.сверка()
        w = await S.кошелёк()
        # день последней строки отчёта, записано позже неё — в отчёте её ещё нет: ушла с кошелька у обоих
        eq("«Это другой»: записано отдельно, строка отчёта помечена у записи; кошелёк меньше на 250, в сверке у обоих",
           (st, r.get("in_report"), ((await db.fin_entry_get(другой)) or {}).get("chk"), w["book"]["report"]["spent_after"], w["book"]["wallet"],
            списки(rc), n2(rc["rest"]["diff"])),
           (200, False, [r250["_id"]], 250.0, n2(остаток_отчёта(ОП2) - 250), ([], [], [(Д(14), 457.0, 460.0, 3.0)]), -3.0))
        await S.убрать(другой)
        # крипты в кармане меньше
        st, r = await S.запись(day=Д(14), book="rp", amount=99999, pay="crypto", comment="много", ask=1)
        Ф["no_crypto"] = копия(r)
        есть = n2(ОТКРЫТИЕ + sum(ЗАКАЗЫ.values()) + ЗАКАЗ_14 - (12000 + 734 + 3250 + 1400 + 200 + 500 + 300 + 650 + 457 + 250 + 120))
        eq("99 999 криптой — вопрос: в кармане РП меньше, сколько есть (11 689 — и в книге столько же)",
           (st, r.get("error"), r.get("pocket"), r.get("have"), n2((await S.книга())["safe"]["rp_cr"])), (409, "no_crypto", "rp", есть, есть))
        st, r = await S.запись(day=Д(14), book="rp", amount=99999, pay="crypto", comment="много", ask=1, force=True)
        eq("«Записать всё равно» — записано", (st, r.get("ok")), (200, True))
        await S.убрать(r.get("id"))
        # страница, открытая до выкладки, вопроса не получает — задвоение снимет следующая загрузка
        st, r = await S.запись(day=Д(14), book="rp", amount=120, pay="crypto", comment="Мойка")
        старый = r.get("id")
        eq("без ask сервер не спрашивает: записано второй раз", (st, bool(старый)), (200, True))
        st, up = await S.отчёт(ОП2)
        Ф["up3"] = копия(up)
        eq("следующая загрузка слила «Мойку» с записью человека",
           (st, [(x["amount"], x["hand_day"]) for x in up["ledger"]["merged"]], bool(await db.fin_entry_get(авто[120.0])), bool(await db.fin_entry_get(старый))),
           (200, [(120.0, Д(14))], False, True))

        раздел("── Е. Смена способа у внесённого расхода ─────────────────────────")
        до = await S.книга()
        st, r = await S.способ(id=H80, pay="crypto", ask=1)
        Ф["pay80"] = копия(r)
        rc = await S.сверка()
        eq("«Хлеб» 80: наличными → криптой; крипта РП меньше на 80, наличные больше; в отчёте его нет — «нет в отчёте»",
           (st, r.get("pay"), r.get("was"), n2(r["book"]["safe"]["rp_cr"]) - n2(до["safe"]["rp_cr"]), n2(r["book"]["safe"]["rp"]) - n2(до["safe"]["rp"]), списки(rc)[0]),
           (200, "crypto", "cash", -80.0, 80.0, [(Д(13), 80.0)]))
        eq("владельцам — «оплачен криптой, а не наличными»", ПИСЬМА[-1:], [(Д(13), "финансы: расход из РП оплачен криптой, а не наличными")])
        st, r = await S.способ(id=H80, pay="cash", ask=1)
        rc = await S.сверка()
        eq("обратно наличными — как было", (st, r.get("pay"), r.get("was"), n2(r["book"]["safe"]["rp_cr"]), списки(rc)[0]), (200, "cash", "crypto", n2(до["safe"]["rp_cr"]), []))
        писем = len(ПИСЬМА)
        st, r = await S.способ(id=H80, pay="cash")
        eq("тот же способ — ничего не меняется, писем нет", (st, r.get("pay"), r.get("was"), len(ПИСЬМА) - писем), (200, "cash", "cash", 0))
        eq("отказы: способ не тот, записи нет, трата из отчёта",
           [(await S.способ(id=H80, pay="card"))[1].get("error"), (await S.способ(id="nope", pay="crypto"))[1].get("error"),
            (await S.способ(id=авто[250.0], pay="cash"))[1].get("error")], ["bad_pay", "not_found", "from_report"])
        _, r7 = await S.запись(day=Д(7), book="rp", amount=10, pay="cash", comment="до учёта")
        st, r = await S.способ(id=r7.get("id"), pay="crypto")
        eq("до начала учёта криптой — отказ", (st, r.get("error")), (409, "before_start"))
        await S.убрать(r7.get("id"))
        после0 = (await S.кошелёк())["book"]["report"]["spent_after"]
        _, rw = await S.запись(day=Д(14), book="in", amount=1000, src="crypto", fee_usdt=2, comment="вывод с комиссией", ask=1)
        eq("вывод 1 000 с комиссией 2 USDT: с кошелька ушло 1 007 — вывод и вся комиссия, строка нашей половины второй раз не вычитается",
           n2((await S.кошелёк())["book"]["report"]["spent_after"] - после0), 1007.0)
        st, r = await S.способ(id=rw.get("fee_id"), pay="cash")
        eq("комиссия вывода — способ не меняется", (st, r.get("error")), (400, "no_switch"))
        await S.убрать(rw.get("id"))
        # наличный расход, а трата есть в отчёте: смена способа спрашивает так же
        _, h = await S.запись(day=Д(14), book="rp", amount=250, pay="cash", comment="ремонт", ask=1)
        st, r = await S.способ(id=h.get("id"), pay="crypto", ask=1)
        eq("наличный расход → криптой, а такая трата из отчёта есть: вопрос", (st, r.get("error"), (r.get("twin") or {}).get("id")), (409, "in_report", авто[250.0]))
        st, r = await S.способ(id=h.get("id"), pay="crypto", ask=1, twin=авто[250.0])
        eq("«Это он» — запись из отчёта убрана, у человека «криптой»", (st, r.get("in_report"), bool(await db.fin_entry_get(авто[250.0])), ((await db.fin_entry_get(h["id"])) or {}).get("pay")),
           (200, True, False, "crypto"))
        st, r = await S.способ(id=h.get("id"), pay="cash", ask=1)
        eq("обратно наличными — запись из отчёта вернулась", (st, bool(await db.fin_entry_get(авто[250.0]))), (200, True))
        await S.убрать(h.get("id"))
        eq("после всех смен сверка та же", списки(await S.сверка()), ([], [], [(Д(14), 457.0, 460.0, 3.0)]))

        раздел("── Ж. «Не сошлось» ──────────────────────────────────────────────")
        подписка = next((x["id"] for x in Ф["up1"]["ledger"]["entered"] if x["amount"] == 500.0), "")
        st, _ = await S.убрать(подписка)
        rc = Ф["rc_nobook"] = await S.сверка()
        строка = (await строка_отчёта("Подписка ChatGPT PLUS"))
        eq("убрали «Подписку» из отчёта — «есть в отчёте, нет в РП−», внести можно",
           (st, [(x["key"], x["day"], x["amount"], x["desc"], x["cash"], x["can"]) for x in rc["no_book"]], n2(rc["rest"]["diff"])),
           (200, [(строка["_id"], Д(11), 500.0, "Подписка ChatGPT PLUS", False, True)], -503.0))
        st, up = await S.отчёт(ОП2)
        eq("тот же отчёт ещё раз: убранную трату второй раз не заводит — она так и стоит в «нет в РП−»",
           (st, up["ledger"]["entered"], [x["key"] for x in (await S.сверка())["no_book"]]), (200, [], [строка["_id"]]))
        st, r = await S.зови("POST", ENTER, {"key": строка["_id"], "as": "Старший"})
        Ф["enter"] = копия(r)
        eq("«Внести»: запись заведена по строке отчёта", (st, r.get("ok"), r.get("day"), r.get("amount"), r.get("desc"), r.get("cash")),
           (200, True, Д(11), 500.0, "Подписка ChatGPT PLUS", False))
        eq("сверка — снова только «сумма другая»", списки(await S.сверка()), ([], [], [(Д(14), 457.0, 460.0, 3.0)]))
        eq("отказы «внести»: уже в книге, нет строки, не трата",
           [(await S.зови("POST", ENTER, {"key": строка["_id"]}))[1].get("error"), (await S.зови("POST", ENTER, {"key": "nope"}))[1].get("error"),
            (await S.зови("POST", ENTER, {"key": (await строка_отчёта("заказ"))["_id"]}))[1].get("error")],
           ["booked", "not_found", "not_expense"])
        await S.убрать(r.get("id"))
        st, r = await S.зови("POST", ASSIGN, {"key": строка["_id"], "skip": True, "as": "Старший"})
        rc = await S.сверка()
        eq("«Не в книгу»: трата не наша — 500 в «не в книге» у обоих, «нет в РП−» пусто",
           (st, n2(rc["skip"]), списки(rc)[1], n2(rc["rest"]["diff"])), (200, 500.0, [], -3.0))
        eq("тождества сверки", сверка_законы(rc), (True,) * 6)
        # «Сумма другая»: убрали 457 и внесли 460
        st, _ = await S.убрать(H7["id"])
        st, r = await S.запись(day=Д(14), book="rp", amount=460, pay="crypto", comment="Запчасти", ask=1)
        rc = Ф["rc_end"] = await S.сверка()
        eq("внесли 460 вместо 457 — сошлось", (st, r.get("in_report"), списки(rc), rc["ok"], n2(rc["rest"]["diff"])), (200, False, ([], [], []), True, 0.0))
        w = Ф["w_end"] = await S.кошелёк()
        b = Ф["book_end"] = await S.книга()
        # «Не в книгу» — не наш расход: с кошелька ушёл, карман РП не уменьшил; в сверке он строкой у обоих
        eq("в конце: «Остаток по отчёту» = «Осталось» у обоих = крипта РП книги без «не в книге» 500",
           (w["book"]["wallet"], rc["rest"]["wal"], rc["rest"]["app"], n2(b["safe"]["rp_cr"] - rc["skip"]), rc["skip"]),
           (остаток_отчёта(ОП2),) * 4 + (500.0,))
        Ф["ids"] = {"H80": H80, "H3": H3["id"], "H4": H4["id"], "auto250": авто[250.0]}
    return Ф


# ── З. Страница: настоящие функции owner/index.html и owner/api.js против живого сервера ──
ПРЕЛЮДИЯ = r"""
const F = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const RealDate = Date;
let NOW = new RealDate(F.today + 'T18:00:00+04:00').getTime();
Date = class extends RealDate { constructor(...a){ if(a.length) super(...a); else super(NOW); } static now(){ return NOW; } };
const N = s => String(s == null ? '' : s).replace(/[  ]/g, ' ');
const strip = h => N(String(h == null ? '' : h).replace(/<[^>]*>/g, ' ')).replace(/\s+/g, ' ').trim();
const sleep = ms => new Promise(r => setTimeout(r, ms));
const SHOWN = [], TOAST = [], TEXT = {}, NAV = [], INPUTS = {}, SENT = [];
let MOUNT = {html: '', foot: ''}, PAINT = 0, PAGEPAINT = 0, RENDER = 0, LOADS = 0;
let ACC_VIEW = 'wallet', ACC_WAL = null, ACC_BACK = null;
// окно поверх страницы: кнопки и их подписи — из разметки, которую строит сама страница
function kids(html){
  const out = [], re = /<button\b([^>]*)>([\s\S]*?)<\/button>/g; let m;
  while((m = re.exec(html))){
    const attrs = {}; m[1].replace(/([\w-]+)(?:="([^"]*)")?/g, (_, k, v) => { attrs[k] = v === undefined ? '' : v; return ''; });
    const dataset = {}; Object.keys(attrs).forEach(k => { if(k.startsWith('data-')) dataset[k.slice(5)] = attrs[k]; });
    out.push({id: attrs.id || '', className: attrs.class || '', dataset, attrs, text: strip(m[2]), html: m[2], onclick: null});
  }
  return out;
}
function mkEl(tag){
  const e = {tagName: String(tag).toUpperCase(), className: '', _h: '', _kids: [], listeners: {},
    addEventListener(t, f){ (e.listeners[t] = e.listeners[t] || []).push(f); },
    remove(){ const i = SHOWN.indexOf(e); if(i >= 0) SHOWN.splice(i, 1); },
    querySelectorAll(sel){ return sel === '[data-pay]' ? e._kids.filter(k => 'pay' in k.dataset) : []; },
    querySelector(sel){ return sel.startsWith('#') ? (e._kids.find(k => k.id === sel.slice(1)) || null) : null; }};
  Object.defineProperty(e, 'innerHTML', {get(){ return e._h; }, set(v){ e._h = v; e._kids = kids(v); }});
  return e;
}
const document = {createElement: mkEl, body: {append: (...a) => { SHOWN.push(...a); }},
  querySelectorAll: sel => sel === '.pin-pop,.pin-back' ? SHOWN.filter(e => /\bpin-(pop|back)\b/.test(e.className)) : [],
  getElementById: id => INPUTS[id] || null};
// настоящий клиент ручек (owner/api.js) — к живому серверу теста
const window = {location: {search: '', origin: F.api}, Telegram: {WebApp: {initData: '1'}}};
const localStorage = {getItem: () => null};
eval(require('fs').readFileSync(F.apijs, 'utf8'));
const ownerApi = window.ownerApi;
{ const of = ownerApi.ownerFetch; ownerApi.ownerFetch = (p, o) => { SENT.push([(o && o.method) || 'GET', p, (o && o.body) || null]); return of(p, o); }; }
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}};
const luc = n => '<svg data-i="' + n + '"></svg>';
const _toast = t => { TOAST.push(N(t)); }, _meName = () => 'Тест', _setText = (id, t) => { TEXT[id] = N(t); };
const fbAskDay = async () => true, _dayIsoFor = () => F.today, fbMonthNow = () => F.month;
const fbBudRepaint = () => {}, fbPaint = () => { PAINT++; }, fbPagePaint = () => { PAGEPAINT++; };
const apMount = (html, foot) => { MOUNT = {html, foot: foot || ''}; };
const loadFail = go => '<i>loadFail ' + go + '</i>';
const accWallet = () => { NAV.push('wallet'); }, walBlockRender = () => { RENDER++; };
const FB = {month: F.month, months: {}, payPreset: '', payBusy: '', delBusy: '', line: '', lineSet: false, lpage: '', dep: false, depUse: false, shot: null, noRcp: ''};
// форма статьи «РП−» (fbEntryAdd): страница статьи, машины, депозиты и итог записи — мимо, их тут нет
const RPO = {busy: false}, rpoBusy = () => {}, accDay = () => F.today, fbIsOther = () => false, fbLineBal = () => 0,
      fbShotMark = () => {}, fbCrHint = () => {};
const fbBook = m => FB.months[m] || null;
const fbApply = b => { if(b && b.month) FB.months[b.month] = b; };
const fbLoad = async m => { LOADS++; fbApply(await ownerApi.ownerFetch('/api/owner/finance/book', {params: {month: m}})); };
// человек: ждёт окно, читает его, нажимает кнопку по подписи
const pop = () => SHOWN.find(e => /\bpin-pop\b/.test(e.className)) || null;
async function waitPop(ms){ const t0 = RealDate.now(); while(RealDate.now() - t0 < (ms || 4000)){ if(pop()) return pop(); await sleep(5); } return null; }
const popInfo = () => { const p = pop(); return p ? {text: strip(p.innerHTML), cls: p.className,
  buttons: p._kids.map(k => [k.text, k.className, k.dataset.pay || k.id, /fb-pp-low/.test(k.html)])} : null; };
function press(t){ const p = pop(); const k = p && p._kids.find(x => x.text === t || x.text.startsWith(t + ' '));
  if(!k || !k.onclick) return 'нет кнопки «' + t + '»'; k.onclick(); return 'ok'; }
async function done(pr, ms){ let ok = false; pr.then(() => { ok = true; }, () => { ok = true; });
  const t0 = RealDate.now(); while(!ok && RealDate.now() - t0 < (ms || 8000)) await sleep(5); return ok; }
const out = {};
"""

ХОД = r"""
(async () => {
  const sent = () => SENT.filter(s => s[0] !== 'GET').map(s => [s[0], s[1].split('/').slice(-2).join('/'), s[2]]);
  const add = async (amount, cmt, answers) => {
    INPUTS['fbAmt-ln'] = {value: String(amount)}; INPUTS['fbCmt-ln'] = {value: cmt};
    SENT.length = 0; TOAST.length = 0;
    const r = fbLineEntryAdd(F.line), seen = [];
    for(const a of answers){ await waitPop(); seen.push([popInfo(), press(a)]); }
    const fin = await done(r);
    return {seen, sent: sent(), toast: TOAST.slice(), fin, left: !!pop()};
  };
  await fbLoad(F.month);
  const S = F.step;
  if(S === 'low') out.low = await add(120, 'губки', ['Наличными']);
  // форма статьи «РП−» — та, которой вносит владелец: поля fbAmt-rp / fbCmt-rp, статья выбрана
  const form = async (amount, cmt, answers) => {
    INPUTS['fbAmt-rp'] = {value: String(amount)}; INPUTS['fbCmt-rp'] = {value: cmt};
    FB.line = F.line; FB.lineSet = true;
    SENT.length = 0; TOAST.length = 0;
    const r = fbEntryAdd('rp'), seen = [];
    for(const a of answers){ await waitPop(); seen.push([popInfo(), press(a)]); }
    const fin = await done(r);
    return {seen, sent: sent(), toast: TOAST.slice(), fin, left: !!pop(), cleared: INPUTS['fbAmt-rp'].value};
  };
  if(S === 'form_low') out.form_low = await form(45, 'мыло', ['Наличными']);
  if(S === 'form_crypto') out.form_crypto = await form(25, 'скотч', ['Криптой']);
  if(S === 'empty'){
    WAL_RC = F.rc; WAL_RC_ON = true; walReconBody();
    out.empty = {title: TEXT.accTitle, text: strip(MOUNT.html), foot: strip(MOUNT.foot)};
  }
  if(S === 'cash') out.cash = await add(80, 'хлеб', ['Наличными']);
  if(S === 'crypto') out.crypto = await add(650, 'шиномонтаж', ['Криптой']);
  if(S === 'twin') out.twin = await add(500, 'подписка', ['Криптой', 'Это он']);
  if(S === 'other') out.other = await add(500, 'подписка второй раз', ['Криптой']);
  if(S === 'back') out.back = await add(99999, 'много', ['Криптой', 'Вернуться назад']);
  if(S === 'force') out.force = await add(99999, 'много', ['Криптой', 'Записать всё равно']);
  if(S === 'pick_back') out.pick_back = await add(70, 'передумал', ['Вернуться назад']);
  if(S === 'switch'){
    const sw = async (id, answer) => {
      const x = fbEntryInfo(id); SENT.length = 0; TOAST.length = 0;
      const btn = fbPayBtn({...x.e, day: x.day}), way = fbPayWayT(x.e);
      const r = fbEntryPay(id); await waitPop(); const seen = [popInfo(), press(answer)];
      const fin = await done(r);
      return {btn: strip(btn), pressed: (btn.match(/aria-pressed="(\w+)"/) || [])[1] || '', way, seen, sent: sent(), toast: TOAST.slice(), fin,
              after: fbPayWayT(fbEntryInfo(id).e)};
    };
    out.toCrypto = await sw(F.id, 'Криптой');
    out.toCash = await sw(F.id, 'Наличными');
  }
  if(S === 'ways'){
    const b = fbBook(F.month);
    out.ways = {};
    (b.days || []).forEach(d => (d.expenses || []).forEach(e => {
      const h = fbPayBtn({...e, day: d.day});
      out.ways[e.id] = [fbPayWayT(e), h ? (h.match(/aria-pressed="(\w+)"/) || [])[1] : 'нет кнопки'];
    }));
  }
  if(S === 'card'){
    ACC_WAL = await ownerApi.ownerFetch('/api/owner/wallet', {params: {fresh: 1}});
    const h = walReconHtml(ACC_WAL.recon), d = walDaysHtml(ACC_WAL.recon);
    out.card = {text: strip(h), bad: (h.match(/class="ap-value ap-(bad|gold)"/g) || []).length, good: /Сошлось/.test(h),
                btn: (h.match(/onclick="walRecon\('([^']*)'\)"/) || [])[1], hero: ACC_WAL.book && ACC_WAL.book.wallet};
    out.days = {text: strip(d), bad: (d.match(/class="ap-(bad|gold)"/g) || []).length, rows: (d.match(/<tr>/g) || []).length,
                outs: (d.match(/<tr class="wal-out">/g) || []).length};
  }
  if(S === 'recon'){
    ACC_WAL = await ownerApi.ownerFetch('/api/owner/wallet', {params: {fresh: 1}});
    await walRecon();
    out.pages = [{text: strip(MOUNT.html), sub: TEXT.accSub, title: TEXT.accTitle}];
    for(const [act, key, answer] of F.actions){
      SENT.length = 0; TOAST.length = 0;
      const f = {cash: walReconCash, del: walReconDel, enter: walReconEnter, skip: walReconSkip}[act];
      const r = f(key); const seen = [];
      if(answer){ await waitPop(); seen.push([popInfo(), press(answer)]); }
      const fin = await done(r);
      out.pages.push({act, seen, sent: sent(), toast: TOAST.slice(), fin, text: strip(MOUNT.html), busy: WAL_RC_BUSY, title: TEXT.accTitle});
    }
    NAV.length = 0; ACC_BACK(); out.back = NAV.slice();
  }
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""

ХОД_ОТЧЁТ = r"""
(async () => {
  out.rep = [];
  for(const up of F.ups){
    walReportDone(up, 'crypto_wallet_report.xlsx');
    const h = MOUNT.html;
    const card = t => { const m = h.split('<section class="ap-card">').find(s => s.includes('<span>' + t + '</span>')); return m ? strip(m) : ''; };
    out.rep.push({title: TEXT.accTitle, sub: TEXT.accSub, recon: /data-wal-recon/.test(h), btn: (h.match(/onclick="walRecon\('([^']*)'\)"/) || [])[1],
                  merged: card('Убраны повторы'), switched: card('Оплачены криптой'), entered: card('Внесены из отчёта')});
  }
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""


def куски(src):
    _fn, _line = DF._fn, DF._line
    части = {
        "escS": _line(src, "function escS(s){"),
        "MONTHS_GEN": DF._const(src, "const MONTHS_GEN = ["),
        "MONTHS_NOM": _line(src, "const MONTHS_NOM = ["),
        "fbFmt": _fn(src, "function fbFmt(n){"),
        "fbDayT": _fn(src, "function fbDayT(day){"),
        "fbFmtN": _line(src, "function fbFmtN(v, dec){"),
        "fmtUsdt": _fn(src, "function fmtUsdt(n){"),
        "walAed": _line(src, "function walAed(v){"),
        "pluralize": _fn(src, "function pluralize(n, one, few, many){"),
        "closePinPop": _fn(src, "function closePinPop(){"),
        "askDialog": _fn(src, "function askDialog(t, sub, okLabel, cancelLabel, okClass){"),
        "askChoice": _fn(src, "function askChoice(t, sub, okLabel, noLabel, okClass, noClass){"),
        "fbCr": _line(src, "function fbCr(month){"),
        "fbCrHave": _fn(src, "function fbCrHave(c, day, pocket){"),
        "fbCrErr": _fn(src, "function fbCrErr(e){"),
        "fbLow": _fn(src, "function fbLow(b, k, day){"),
        "fbDayOf": _line(src, "function fbDayOf(book, day){"),
        "fbNoCash": _fn(src, "function fbNoCash(p){"),
        "fbAskPay": _fn(src, "async function fbAskPay("),
        "fbPayPick": _fn(src, "function fbPayPick(x){"),
        "fbCrSend": _fn(src, "async function fbCrSend(path, body, method){"),
        "fbAmt / fbTxt": (_line(src, "function fbAmt(id){") or "") + (_line(src, "function fbTxt(id){") or "") or None,
        "fbLineEntryAdd": _fn(src, "async function fbLineEntryAdd(lid){"),
        "fbEntryAdd": _fn(src, "async function fbEntryAdd(book, day){"),
        "fbEntryInfo": _fn(src, "function fbEntryInfo(id){"),
        "fbPayWayT": _fn(src, "function fbPayWayT(e){"),
        "fbPayBtn": _fn(src, "function fbPayBtn(e){"),
        "fbEntryPay": _fn(src, "async function fbEntryPay(id){"),
        "wapRow": _fn(src, "function wapRow(name, val, sub, muted){"),
        "wapA": _line(src, "function wapA(v, cls, sign){"),
        "_walWhen": _fn(src, "function _walWhen(ms){"),
        "apStat": _fn(src, "function apStat(label, v, unit, key, cls){"),
        "walSgn": _line(src, "function walSgn(v, plus){"),
        "walDiffTd": _fn(src, "function walDiffTd(v){"),
        "walReconHtml": _fn(src, "function walReconHtml(rc, from){"),
        "walDaysHtml": _fn(src, "function walDaysHtml(rc){"),
        "WAL_RC": _line(src, "let WAL_RC = null, WAL_RC_BUSY = '', WAL_RC_ON = false;"),
        "walRecon": _fn(src, "async function walRecon(from){"),
        "walReconLoad": _fn(src, "async function walReconLoad(){"),
        "walReconBody": _fn(src, "function walReconBody(){"),
        "walReconAfter": _fn(src, "async function walReconAfter(month){"),
        "walReconCash": _fn(src, "async function walReconCash(id){"),
        "walReconDel": _fn(src, "async function walReconDel(id){"),
        "walReconEnter": _fn(src, "async function walReconEnter(key){"),
        "walReconSkip": _fn(src, "async function walReconSkip(key){"),
        "WAL_REP": _line(src, "let WAL_REP = null;"),
        "walReportDone": _fn(src, "function walReportDone(r, name){"),
        "walReportShow": _fn(src, "function walReportShow(){"),
        "walReportBody": _fn(src, "function walReportBody(){"),
    }
    return части


def _данные(F):
    return json.loads(json.dumps(F, default=str))


async def узел(src, F, ход=ХОД):
    """Исполняет куски страницы в node; ответ — JSON последней строки, иначе {} (и текст ошибки, если не тихо)."""
    части = куски(src)
    if not all(части.values()):
        return {}                                   # каких кусков нет — сказано один раз, в начале раздела
    F = {"today": СЕГОДНЯ, "month": МЕС, "apijs": os.path.join(ROOT, "owner", "api.js"), **F}
    with tempfile.TemporaryDirectory() as tmp:
        js, data = os.path.join(tmp, "page.js"), os.path.join(tmp, "data.json")
        open(js, "w", encoding="utf-8").write(ПРЕЛЮДИЯ + "\n".join(части.values()) + ход)
        json.dump(_данные(F), open(data, "w", encoding="utf-8"), ensure_ascii=False)
        p = await asyncio.create_subprocess_exec("node", js, data, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                                                 env={**os.environ, "TZ": "Asia/Dubai"})      # время строк отчёта — по Дубаю, как у владельца
        try:
            so, se = await asyncio.wait_for(p.communicate(), 90)
        except asyncio.TimeoutError:
            p.kill(); so, se = b"", b"timeout"
    try:
        return json.loads(so.decode().strip().splitlines()[-1])
    except Exception:                                         # noqa: BLE001
        if not ТИХО[0]:
            print("node:", (se.decode() or so.decode())[-1500:])
        return {}


async def страница_вживую(src=None):
    """Шаги владельца на странице STAR — настоящие функции и настоящий клиент ручек против сервера теста;
    после каждого шага — что легло в базу и что на кошельке."""
    раздел("── З. Страница: «Чем платили?», вопросы сервера, «Криптой» в истории, «Сверка», «Не сошлось» ──")
    if src is None:
        src = open(СТРАНИЦА, encoding="utf-8").read()
    eq("нашли в owner/index.html все куски", [k for k, v in куски(src).items() if not v], [])
    await база("ambar_rp_pay_page")
    # как у владельца 16 дек: в кармане крипты РП ноль — прежняя страница молча писала «наличными»
    await db.fin_month_set(МЕС, {"rp_cr_open": 0, "rp_open": 0})
    await db._db.orders.delete_many({})
    app = web.Application(); fr.setup(app); wr.setup(app)
    async with TestClient(TestServer(app)) as cl:
        S = Сервер(cl)
        api = str(cl.make_url("")).rstrip("/")
        await S.зови("POST", "/api/owner/finance/book/budget", {"month": МЕС, "name": "Хозтовары", "plan": 3000, "group": "", "as": "Т"})
        lid = next((l["id"] for l in (await S.книга())["budget"]["lines"] if l["name"] == "Хозтовары"), "")
        await S.запись(day=Д(8), book="in", amount=5000, comment="Старт")
        шаг = lambda имя, **k: узел(src, {"api": api, "line": lid, "step": имя, **k})     # noqa: E731
        расходы = lambda: db.fin_entries_where({"book": "rp"})                         # noqa: E731

        def окно(seen, i=0):
            x = (seen[i][0] if len(seen) > i else None) or {}
            return x.get("text"), [b[0] for b in x.get("buttons") or []]

        r = (await шаг("low")).get("low") or {}
        e = [x for x in await расходы() if x.get("comment") == "губки"]
        eq("в кармане крипты РП ноль — «Чем платили?» всё равно спрошено: сумма, наличные в сейфе, крипта на кошельке",
           окно(r.get("seen") or []), ("Чем платили? 120 AED Наличными в сейфе 5 000 AED Криптой на кошельке 0 AED Вернуться назад",
                                      ["Наличными в сейфе 5 000 AED", "Криптой на кошельке 0 AED", "Вернуться назад"]))
        low = [b for b in ((r.get("seen") or [[{}]])[0][0] or {}).get("buttons") or []]
        eq("крипты меньше суммы — её подпись красным, выбрать можно; нажатая строка не отмечена",
           [(b[1], b[3]) for b in low], [("crw-ask-r", False), ("crw-ask-r", True), ("crw-ask-b no", False)])
        eq("«Наличными» — запрос с ответом «наличными», запись «наличными», окно закрыто",
           ([(s[0], s[1], s[2].get("pay"), s[2].get("ask")) for s in r.get("sent") or []], [x.get("pay") for x in e], r.get("left"), r.get("fin")),
           ([("POST", "book/entry", "cash", 1)], ["cash"], False, True))
        r = (await шаг("form_low")).get("form_low") or {}
        e = [x for x in await расходы() if x.get("comment") == "мыло"]
        eq("форма статьи «РП−» (ею вносит владелец), в кармане крипты ноль: «Чем платили?» спрошено; «Наличными» — запись «наличными», форма очищена",
           (окно(r.get("seen") or [])[0], [(s[1], s[2].get("pay"), s[2].get("ask"), s[2].get("line")) for s in r.get("sent") or []],
            [x.get("pay") for x in e], r.get("cleared"), r.get("left")),
           ("Чем платили? 45 AED Наличными в сейфе 4 880 AED Криптой на кошельке 0 AED Вернуться назад", [("book/entry", "cash", 1, lid)], ["cash"], "", False))
        r = (await шаг("pick_back")).get("pick_back") or {}
        eq("«Вернуться назад» в окне — ничего не отправлено", (r.get("sent"), r.get("fin"), r.get("left")), ([], True, False))
        # дальше — учёт с отчётом: крипта РП на начало, заказы, отчёт 8–11 декабря
        await db.fin_month_set(МЕС, {"rp_cr_open": ОТКРЫТИЕ})
        for i, (день, сумма) in enumerate(ЗАКАЗЫ.items()):
            await заказ(f"K{i}", день, сумма)
        await fr._touch(МЕС)
        _, up = await S.отчёт(ОП1)
        авто = мягко({x["amount"]: x["id"] for x in (up.get("ledger") or {}).get("entered") or []})
        кошелёк = lambda: S.кошелёк()                                                 # noqa: E731
        w0 = (await кошелёк())["book"]["wallet"]
        eq("отчёт загружен: на кошельке 13 116", w0, остаток_отчёта(ОП1))
        нал = n2((await S.книга())["safe"]["rp"])

        r = (await шаг("cash")).get("cash") or {}
        e = [x for x in await расходы() if x.get("comment") == "хлеб"]
        b = await S.книга()
        eq("80 «Наличными»: в окне наличные и крипта РП — числа «РП»; запись «наличными»; кошелёк тот же, наличные РП меньше на 80",
           (окно(r.get("seen") or [])[1], [x.get("pay") for x in e], (await кошелёк())["book"]["wallet"], n2(b["safe"]["rp"])),
           ([f"Наличными в сейфе {нал:,.0f} AED".replace(",", " "), "Криптой на кошельке 13 116 AED", "Вернуться назад"], ["cash"], w0, n2(нал - 80)))
        хлеб = e[0]["_id"] if e else ""
        r = (await шаг("crypto")).get("crypto") or {}
        e = [x for x in await расходы() if x.get("comment") == "шиномонтаж"]
        eq("650 «Криптой»: запрос «криптой», запись «криптой», кошелёк сразу меньше на 650",
           ([(s[2].get("pay"), s[2].get("ask")) for s in r.get("sent") or []], [x.get("pay") for x in e], (await кошелёк())["book"]["wallet"]),
           ([("crypto", 1)], ["crypto"], n2(w0 - 650)))
        r = (await шаг("twin")).get("twin") or {}
        e = [x for x in await расходы() if x.get("comment") == "подписка"]
        строка500 = await строка_отчёта("Подписка ChatGPT PLUS")
        eq("500 «Криптой», а такая трата уже из отчёта: вопрос — что, когда, сколько; «Это он» и «Это другой»",
           окно(r.get("seen") or [], 1), ("Расход уже есть в отчёте кошелька 11 декабря · 500 AED · Подписка ChatGPT PLUS Это он Это другой", ["Это он", "Это другой"]))
        eq("«Это он»: второй запрос — с id той записи; осталась запись человека, из отчёта — убрана; кошелёк тот же",
           ([(s[2].get("ask"), s[2].get("twin")) for s in r.get("sent") or []], len(e), bool(await db.fin_entry_get(авто[500.0])),
            строка500.get("book"), (await кошелёк())["book"]["wallet"]),
           ([(1, None), (1, авто[500.0])], 1, False, "dup:" + (e[0]["_id"] if e else "?"), n2(w0 - 650)))
        r = (await шаг("other")).get("other") or {}
        e = [x for x in await расходы() if x.get("comment") == "подписка второй раз"]
        eq("ещё 500 «Криптой»: строка отчёта уже у записи человека — спрашивать не о чем, записано одним запросом",
           ((окно(r.get("seen") or [])[0] or "").startswith("Чем платили? 500 AED"), [(s[2].get("ask"), s[2].get("twin")) for s in r.get("sent") or []], len(e), r.get("left")),
           (True, [(1, None)], 1, False))
        if e:
            await S.убрать(e[0]["_id"])
        r = (await шаг("back")).get("back") or {}
        есть = n2(w0 - 650)
        eq("99 999 «Криптой»: в окне крипта красным; сервер — «в РП криптой только …»; «Вернуться назад» — не записано",
           ([b[3] for b in (((r.get("seen") or [[{}]])[0][0]) or {}).get("buttons") or []][1:2] == [True], окно(r.get("seen") or [], 1),
            [x for x in await расходы() if x.get("comment") == "много"]),
           (True, (f"В РП криптой только {есть:,.0f} AED Записать всё равно Вернуться назад".replace(",", " "), ["Записать всё равно", "Вернуться назад"]), []))
        r = (await шаг("force")).get("force") or {}
        e = [x for x in await расходы() if x.get("comment") == "много"]
        eq("«Записать всё равно» — второй запрос с force, записано",
           ([(s[2].get("ask"), s[2].get("force")) for s in r.get("sent") or []], [x.get("pay") for x in e]), ([(1, None), (1, True)], ["crypto"]))
        for x in e:
            await S.убрать(x["_id"])

        r = await шаг("switch", id=хлеб)
        a, c = r.get("toCrypto") or {}, r.get("toCash") or {}
        eq("«Хлеб» в истории: «наличными», кнопка «Криптой» не нажата; окно — с отмеченным «Наличными»",
           (a.get("way"), a.get("btn"), a.get("pressed"), [bb[1] for bb in ((a.get("seen") or [{}])[0] or {}).get("buttons") or []]),
           ("наличными", "Криптой", "false", ["crw-ask-r main", "crw-ask-r", "crw-ask-b no"]))
        eq("«Криптой» — смена способа с вопросами сервера; «Оплачено криптой · 80 AED»; строка — «криптой»",
           ([(s[1], s[2].get("pay"), s[2].get("ask")) for s in a.get("sent") or []], a.get("toast"), a.get("after")),
           ([("entry/pay", "crypto", 1)], ["Оплачено криптой · 80 AED"], "криптой"))
        eq("обратно «Наличными»: окно отмечает «Криптой», запрос «наличными», строка «наличными»",
           ([bb[1] for bb in ((c.get("seen") or [{}])[0] or {}).get("buttons") or []], [(s[2].get("pay")) for s in c.get("sent") or []], c.get("toast"), c.get("after")),
           (["crw-ask-r", "crw-ask-r main", "crw-ask-b no"], ["cash"], ["Оплачено наличными · 80 AED"], "наличными"))
        eq("в базе «наличными», кошелёк как до смены", (((await db.fin_entry_get(хлеб)) or {}).get("pay"), (await кошелёк())["book"]["wallet"]), ("cash", n2(w0 - 650)))

        r = (await шаг("card")).get("card") or {}
        d = (await шаг("card")).get("days") or {}
        осталось = n2(w0 - 650)
        eq("«Сверка» на «Кошельке»: было, поступило, потратили, осталось у приложения и у кошелька; «Сошлось»",
           (r.get("text"), r.get("good"), r.get("bad"), r.get("btn"), r.get("hero")),
           (f"Сверка · Декабрь Приложение Кошелёк Было 8 декабря 20 000 20 000 Поступило +11 200 +11 200 Потратили −18 734 −18 734 "
            f"Осталось {осталось:,.0f} {осталось:,.0f} Разница Сошлось".replace(",", " "), True, 0, None, осталось))
        eq("«По сменам»: шапка, пять смен, итоги «Поступило» и «Потратили»; у каждой смены с тратами — строка «расход»; всё сошлось",
           (d.get("rows"), d.get("outs"), d.get("bad")), (1 + 5 + 2, 5, 0))

        # «Не сошлось»: убрали записи отчёта 200 и 1 400, внесли криптой 777 и 333, которых в отчёте нет
        await S.убрать(авто[200.0]); await S.убрать(авто[1400.0])
        _, x777 = await S.запись(day=Д(10), book="rp", amount=777, pay="crypto", comment="лишний", line=lid, ask=1)
        _, x333 = await S.запись(day=Д(9), book="rp", amount=333, pay="crypto", comment="ошибка", line=lid, ask=1)
        r = (await шаг("card")).get("card") or {}
        потр_п, потр_к = 18734 - 200 - 1400 + 777 + 333, 18734
        eq("карточка: потратили по книге и по отчёту разное, разница, «Не сошлось · 4»", (r.get("good"), r.get("btn"), r.get("text")),
           (False, "", (f"Сверка · Декабрь Приложение Кошелёк Было 8 декабря 20 000 20 000 Поступило +11 200 +11 200 Потратили −{потр_п:,.0f} −{потр_к:,.0f} "
                        f"Осталось {31200 - потр_п:,.0f} {31200 - потр_к:,.0f} Разница −{n2(200 + 1400 - 777 - 333):,.0f} AED Не сошлось · 4").replace(",", " ")))
        r200, r1400 = await строка_отчёта("Вода в офис"), await строка_отчёта("VIP ENOC: баланс 1400")
        p = await шаг("recon", actions=[["cash", x777["id"], "Наличными"], ["del", x333["id"], "Отменить запись"],
                                         ["enter", r200["_id"], None], ["skip", r1400["_id"], "Не писать"]])
        pages = p.get("pages") or []
        g = lambda i, k: (pages[i] if len(pages) > i else {}).get(k)                   # noqa: E731
        eq("«Не сошлось»: две записи без строки отчёта, две строки без записи — с кнопками",
           (g(0, "title"), g(0, "sub"), g(0, "text")),
           ("Не сошлось", "Декабрь · с 8 декабря",
            "Есть в РП−, нет в отчёте 2 Хозтовары 10 декабря · лишний 777 AED Наличными Отменить Хозтовары 9 декабря · ошибка 333 AED Наличными Отменить "
            "Есть в отчёте, нет в РП− 2 VIP ENOC: баланс 1400 10.12.2026 14:00 1 400 AED Внести Не в книгу Вода в офис 09.12.2026 20:00 200 AED Внести Не в книгу"))
        eq("«Наличными» у 777: окно отмечает «Криптой»; запрос «наличными»; строка ушла",
           ([bb[1] for bb in ((g(1, "seen") or [[{}]])[0][0] or {}).get("buttons") or []], [(s[1], s[2].get("pay")) for s in g(1, "sent") or []],
            g(1, "toast"), "лишний" in (g(1, "text") or ""), ((await db.fin_entry_get(x777["id"])) or {}).get("pay")),
           (["crw-ask-r", "crw-ask-r main", "crw-ask-b no"], [("entry/pay", "cash")], ["Оплачено наличными · 777 AED"], False, "cash"))
        eq("«Отменить» у 333: вопрос «Отменить запись?» с суммой и днём; запись убрана",
           ((((g(2, "seen") or [[{}]])[0][0]) or {}).get("text"), [s[0] for s in g(2, "sent") or []], g(2, "toast"), bool(await db.fin_entry_get(x333["id"]))),
           ("Отменить запись? Хозтовары · 333 AED от 9 декабря. Запись уйдёт из книги. Отменить запись Вернуться назад", ["DELETE"], ["Запись отменена"], False))
        r200 = await строка_отчёта("Вода в офис")
        eq("«Внести» у «Вода в офис»: запись по строке отчёта, строка ушла",
           ([(s[1], s[2].get("key")) for s in g(3, "sent") or []], g(3, "toast"), str(r200.get("book") or "").startswith("entry:"), "Вода в офис" in (g(3, "text") or "")),
           ([("ledger/enter", r200["_id"])], ["Расход внесён · 200 AED · Что-то ещё"], True, False))
        r1400 = await строка_отчёта("VIP ENOC: баланс 1400")
        eq("«Не в книгу» у ENOC: вопрос с названием, суммой и днём; строка «не в книге»",
           ((((g(4, "seen") or [[{}]])[0][0]) or {}).get("text"), [(s[1], s[2].get("skip")) for s in g(4, "sent") or []], r1400.get("book")),
           ("Не писать в книгу? VIP ENOC: баланс 1400 · 1 400 AED от 10 декабря Не писать Оставить", [("ledger/assign", True)], "skip"))
        eq("расхождений не осталось: на странице заголовок «Сверка» и сама сверка — «Не в книге» строкой у обоих, «Сошлось»; пока были — «Не сошлось»",
           ([g(i, "title") for i in range(1, 5)], (g(4, "text") or "").startswith("Сверка · Декабрь"), "Не в книге −1 400 −1 400" in (g(4, "text") or ""),
            (g(4, "text") or "").endswith("Разница Сошлось"), "Всё сошлось" in (g(4, "text") or "")),
           (["Не сошлось", "Не сошлось", "Не сошлось", "Сверка"], True, True, True, False))
        eq("стрелка назад — «Кошелёк»", p.get("back"), ["wallet"])
        r = (await шаг("card")).get("card") or {}
        eq("на «Кошельке» снова «Сошлось», «Не в книге» строкой у обоих", (r.get("good"), r.get("btn"), "Не в книге −1 400 −1 400" in (r.get("text") or "")), (True, None, True))

        # способ словами в каждой строке «Истории»
        _, стар = await S.запись(day=Д(14), book="rp", amount=55, comment="старое", line=lid)              # страница до 16 дек: без ответа
        _, до = await S.запись(day=Д(7), book="rp", amount=10, pay="cash", comment="до учёта", line=lid)
        _, вывод = await S.запись(day=Д(14), book="in", amount=1000, src="crypto", fee_usdt=2, comment="вывод", ask=1)
        w = (await шаг("ways")).get("ways") or {}
        шины = next((x["_id"] for x in await расходы() if x.get("comment") == "шиномонтаж"), "")
        eq("в «Истории»: из отчёта — «криптой · по отчёту кошелька» без кнопки; криптой — кнопка нажата; наличными и без ответа — «наличными», кнопка не нажата; "
           "до начала учёта и комиссия вывода — без кнопки",
           [w.get(i) for i in (авто[3250.0], шины, хлеб, стар.get("id"), до.get("id"), вывод.get("fee_id"))],
           [["криптой · по отчёту кошелька", "нет кнопки"], ["криптой", "true"], ["наличными", "false"], ["наличными", "false"],
            ["наличными", "нет кнопки"], ["криптой", "нет кнопки"]])
        rc0 = {"month": МЕС, "from": Д(8), "open": 0, "extra": 0, "skip": 0, "gap": 0, "ok": False,
               "in": {"app": 1000, "wal": 400, "diff": -600}, "out": {"app": 0, "wal": 0, "diff": 0},
               "rest": {"app": 1000, "wal": 400, "diff": -600}, "no_report": [], "no_book": [], "other": [], "days": []}
        r = (await шаг("empty", rc=rc0)).get("empty") or {}
        eq("трат, где книга и отчёт расходятся, нет, а пришло меньше заказов: на странице не «Всё сошлось», а сверка с разницей −600",
           (r.get("title"), "Всё сошлось" in (r.get("text") or ""), (r.get("text") or "").split("Разница")[-1].strip(), r.get("foot")),
           ("Сверка", False, "−600 AED", "Готово"))
        w1 = (await кошелёк())["book"]["wallet"]
        r = (await шаг("form_crypto")).get("form_crypto") or {}
        e = [x for x in await расходы() if x.get("comment") == "скотч"]
        eq("форма статьи «РП−», «Криптой»: запись «криптой», кошелёк сразу меньше на 25",
           ([(s[2].get("pay"), s[2].get("ask")) for s in r.get("sent") or []], [x.get("pay") for x in e], n2(w1 - (await кошелёк())["book"]["wallet"])),
           ([("crypto", 1)], ["crypto"], 25.0))


async def отчёт_страница(Ф, src=None):
    """Итог загрузки отчёта на ответах настоящей ручки из сценария."""
    раздел("── З2. Итог загрузки отчёта ─────────────────────────────────────")
    if src is None:
        src = open(СТРАНИЦА, encoding="utf-8").read()
    r = (await узел(src, {"api": "http://127.0.0.1:9", "ups": [Ф["up1"], Ф["up3"]]}, ХОД_ОТЧЁТ)).get("rep") or [{}, {}]
    a, b = r[0] if r else {}, r[1] if len(r) > 1 else {}
    eq("первая загрузка: «Отчёт кошелька», сверка карточкой, расход без ответа — «Оплачены криптой», две траты — «Внесены из отчёта»",
       (a.get("title"), a.get("sub"), a.get("recon"), a.get("btn"), a.get("merged"), a.get("switched"), a.get("entered")),
       ("Отчёт кошелька", "9 строк · crypto_wallet_report.xlsx", True, None, "",
        "Оплачены криптой 1 ENOC 10 декабря 1 400 AED",
        "Внесены из отчёта 2 Вода в офис 9 декабря · без статьи 200 AED Подписка ChatGPT PLUS 11 декабря · без статьи 500 AED"))
    eq("загрузка после записи страницей без вопросов: «Убраны повторы» — что, сумма, день строки и день записи; «Не сошлось» ведёт со страницы итога",
       (b.get("merged"), b.get("btn")), ("Убраны повторы 1 Мойка машины 14 декабря · уже внесён 14 декабря 120 AED", "rep"))


# ── И. Чуткость ─────────────────────────────────────────────────────────────
def _подмена(mod, имя, a, b):
    """Функция модуля с одной испорченной строкой; возвращает прежнюю."""
    было = getattr(mod, имя)
    src = inspect.getsource(было)
    assert src.count(a) == 1, (имя, a, src.count(a))
    exec(compile(src.replace(a, b), имя + "_mut", "exec"), mod.__dict__)
    return было


import wallet_routes as _wr                                           # noqa: E402
ПОРЧИ = (
    ("сервер не спрашивает «уже есть в отчёте» — записывает второй раз", fr, "_cr_gate", 'if ответ or body.get("ask"):', "if False:"),
    ("«Записать всё равно» не принимается", fr, "_cr_gate", 'if not двойник and not body.get("force"):', "if not двойник:"),
    ("«Это он» — запись из отчёта остаётся: задвоение", fr, "_cr_done", 'await wallet_check.absorb(двойник["id"], doc)', "pass"),
    ("ответ «наличными» в запись не ложится", fr, "handle_entry_add", 'doc["pay"] = "cash"', "pass"),
    ("способ меняется и у траты из отчёта", fr, "handle_entry_pay", 'if old.get("wal"):', "if False:"),
    ("трата узнаётся в отчёте только тем же днём (как до 16 дек)", wc, "fit", "if дней <= WINDOW and мимо <= _near(aed):", "if дней == 0 and мимо <= _near(aed):"),
    ("отчёт заводит трату, внесённую рукой, второй раз", WL, "book", "u = связь.get(k)", "u = None"),
    ("расход без ответа, найденный в отчёте, остаётся наличными — отчёт заводит его второй раз", wc, "lookalikes",
     'rows = [r for r in rows if r.get("kind") in ("out", "sim") and out_aed(r) > EPS]', "rows = []"),
    ("ответ «наличными» не в счёт: загрузка переписывает его «криптой»", wc, "lookalikes",
     'es = await db.fin_entries_where({"book": "rp", "pay": {"$exists": False},', 'es = await db.fin_entries_where({"book": "rp",'),
    ("запуск сервера задвоения не убирает", wc, "heal", "if f and f[0] < 2:", "if False:"),
    ("загрузка отчёта задвоения не убирает", _wr, "handle_report", 'журнал["merged"] = await wallet_check.heal()', 'журнал["merged"] = []'),
    ("убрали запись человека — запись из отчёта не возвращается", wc, "release", "await db.fin_entry_add(was)", "pass"),
    ("убранная запись из отчёта заводится следующей загрузкой снова", wc, "release", '{"book": "removed"}', '{"book": ""}'),
    ("вывод в наличные уносит с кошелька без комиссии", wc, "gone", 'return a + float(e.get("fee") or 0)', "return a"),
    ("трата, найденная в отчёте, уменьшает остаток второй раз", wc, "standing",
     'not u["wal"] and u["id"] not in записи and after(u, ts0, day0)', 'not u["wal"] and after(u, ts0, day0)'),
    ("сверка не знает, что трат после отчёта в нём быть не может", wc, "recon",
     'if u["id"] in после:\n            put(u["day"], "out_wal", u["amt"])', 'if False:\n            put(u["day"], "out_wal", u["amt"])'),
    ("сверка не видит «не наш расход»", wc, "recon", "не_наши += -aed", "не_наши += 0"),
)

ПОРЧИ_СТРАНИЦЫ = (
    ("форма статьи «РП−» не спрашивает «Чем платили?»",
     "const pay = book === 'rp' && amount - depUse > 0.005 ? await fbAskPay(", "const pay = book === 'rp' && false ? await fbAskPay("),
    ("форма статьи «РП−» не отправляет ответ «наличными»",
     "                              ...(pay ? {pay} : {}),", "                              ...(pay === 'crypto' ? {pay} : {}),"),
    ("пустая «Не сошлось» пишет «Всё сошлось» и при разнице",
     "apMount(есть || (rc.month ? walReconHtml(rc) :", "apMount(есть || (false ? walReconHtml(rc) :"),
    ("заголовок «Не сошлось» остаётся и когда всё сошлось", "_setText('accTitle', есть ? 'Не сошлось' : 'Сверка');", "_setText('accTitle', 'Не сошлось');"),
    ("прежнее правило: в кармане крипты ноль — молча «наличными»",
     "  return fbPayPick({month, amount, day});", "  return (fbCr(month).rp > 0) ? fbPayPick({month, amount, day}) : 'cash';"),
    ("крипты меньше суммы — в окне не видно", "`на кошельке ${fbFmtN(s.rp_cr != null ? s.rp_cr : null)} AED`, low)}",
     "`на кошельке ${fbFmtN(s.rp_cr != null ? s.rp_cr : null)} AED`, false)}"),
    ("в окне нет остатков", "`в сейфе ${fbFmtN(s.rp != null ? s.rp : null)} AED`", "`в сейфе`"),
    ("окно смены способа не отмечает нынешний", "x.now === id ? ' main' : ''", "''"),
    ("ответ «наличными» не уходит на сервер", "line: lid, as: _meName(), pay});", "line: lid, as: _meName(), ...(pay === 'crypto' ? {pay} : {})});"),
    ("страница не говорит серверу, что отвечает на вопросы", "let extra = {ask: 1};", "let extra = {};"),
    ("«Это он» и «Это другой» перепутаны", "twin: a === 'ok' ? t.id : 'no'", "twin: a === 'ok' ? 'no' : t.id"),
    ("вопрос о нехватке крипты — без числа",
     "if(!await askDialog(`В ${p.pocket === 'np' ? 'ЧП' : 'РП'} криптой только ${walAed(p.have)} AED`, '',", "if(!await askDialog('Криптой не хватает', '',"),
    ("«Записать всё равно» не доходит до сервера", "extra = {...extra, force: true};", "extra = {...extra, force: false};"),
    ("у расхода без ответа способ не написан", "  return 'наличными';\n}", "  return '';\n}"),
    ("кнопка «Криптой» и у трат из отчёта", "if(!e.id || e.wal || e.pay === 'hands' ||", "if(!e.id || e.pay === 'hands' ||"),
    ("смена способа шлёт прежний способ", "{id, pay: to, as: _meName()});", "{id, pay: now, as: _meName()});"),
    ("«Сошлось» при любой разнице", "${Math.abs(diff) < 1 ? wapRow('Разница',", "${true ? wapRow('Разница',"),
    ("нет кнопки «Не сошлось»", "${n ? `<div class=\"ap-pad\"><button type=\"button\" class=\"ap-button\" onclick=\"walRecon(",
     "${false ? `<div class=\"ap-pad\"><button type=\"button\" class=\"ap-button\" onclick=\"walRecon("),
    ("«Потратили» у приложения — число кошелька", "tr('Потратили', walSgn(-rc.out.app), walSgn(-rc.out.wal))", "tr('Потратили', walSgn(-rc.out.wal), walSgn(-rc.out.wal))"),
    ("в сменах нет строки расхода", "(x.out_app || x.out_wal) ? трата(x.out_app, x.out_wal) : ''", "''"),
    ("«Наличными» на «Не сошлось» оставляет криптой", "body: {id, pay: 'cash', as: _meName()}", "body: {id, pay: 'crypto', as: _meName()}"),
    ("«Не в книгу» на «Не сошлось» не доходит до сервера", "WAL_RC_BUSY = key + ':skip'; walReconBody();\n  try{ await ownerApi.ownerFetch('/api/owner/wallet/ledger/assign', {method: 'POST', body: {key, skip: true,",
     "WAL_RC_BUSY = key + ':skip'; walReconBody();\n  try{ await ownerApi.ownerFetch('/api/owner/wallet/ledger/assign', {method: 'POST', body: {key,"),
    ("после правки «Не сошлось» не перечитывает сверку",
     "if(w){ ACC_WAL = w; walBlockRender(); } }catch(e){}\n  await walReconLoad();", "if(w){ ACC_WAL = w; walBlockRender(); } }catch(e){}"),
    ("стрелка назад с «Не сошлось» никуда не ведёт", "WAL_RC = null; accWallet();\n  };", "WAL_RC = null;\n  };"),
    ("итог загрузки без «Убраны повторы»", "const убраны = книга(L.merged,", "const убраны = '' && книга(L.merged,"),
    ("итог загрузки без сверки", "${r.recon && r.recon.month ? walReconHtml(r.recon, 'rep') : ''}", "${''}"),
)


async def _тихо(f):
    """Прогон без печати: (провалов пунктами, упал ли)."""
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


async def поломки():
    раздел("── И. Порчи сервера: каждую ловят пункты ───────────────────────────")
    for имя, mod, функция, a, b in ПОРЧИ:
        было = _подмена(mod, функция, a, b)
        try:
            поймано, упал = await _тихо(сценарий)
        finally:
            setattr(mod, функция, было)
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)
    поймано, упал = await _тихо(сценарий)
    eq("после возврата правил сценарий снова чистый", (поймано, упал), (0, ""))


async def поломки_страницы(Ф):
    раздел("── И2. Порчи страницы: каждую ловят пункты ─────────────────────────")
    чистая = open(СТРАНИЦА, encoding="utf-8").read()
    for имя, a, b in ПОРЧИ_СТРАНИЦЫ:
        if чистая.count(a) != 1:
            eq(f"образец порчи встречается на странице один раз: {имя}", чистая.count(a), 1)
            continue
        испорчена = чистая.replace(a, b)
        async def прогон():
            await страница_вживую(испорчена)
            await отчёт_страница(Ф, испорчена)
        поймано, упал = await _тихо(прогон)
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)


async def main():
    Ф = await сценарий()
    await страница_вживую()
    await отчёт_страница(Ф)
    if FAIL or os.environ.get("RP_PAY_FAST"):
        print("── И. порчи не гонялись" + (": сценарий не прошёл ──" if FAIL else " (RP_PAY_FAST) ──"))
    else:
        await поломки()
        await поломки_страницы(Ф)
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
