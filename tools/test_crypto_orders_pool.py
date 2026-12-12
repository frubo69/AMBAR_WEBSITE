"""Крипта по заказам — сразу за РП, вся — РП+ своего дня; делятся только наличные.

Владелец, 12 дек 2026: «у нас есть распределение / и вот была бы у нас только
наличка — было бы идеально / но крипта ломает всю логику … хочется использовать
рп в крипте но не выводить все сразу в наличку а продолжать пользоваться ей с
кошелька». Решение, на которое он ответил «ну тогда надо добавить возможность
забирать крипту из рп в чп тоже»: кошелёк — второй карман РП, и больше ничей;
крипту не распределяем, распределяем только наличные.

Тем же днём он поправил, как крипта ложится на дни: «смотри, по другому делаем /
каждый день ВСЯ крипта которая у нас естть идет на рп / не важно юольше это
еждгнвного рп + илм нет / если меньше - докидываем наличкой / но не копим
крипту в общем». Первая сборка этой схемы держала арифметику его примера от
11 дек («поступило 11350, распределил 8к — у меня осталось 3350, на след. день
капнуло ещё 7…»): крипта закрывала норму дня, а лишнее переходило в счёт нормы
следующих дней. Переноса больше нет.

До этого (11 дек 2026) крипта дня ждала подтверждения дня: её вписывали числом
в «РП+ криптой» (collected_cr) в пределах «свободной крипты», неподтверждённая
висела «к распределению», а расход криптой в такие дни уводил крипта-счёт РП в
минус.

Здесь — настоящие ручки книги на базе в памяти (книга месяца, подтверждение
дня, правка поля, возврат к распределению, расход криптой, вывод крипты в
наличные, перевод крипты в ЧП, норма месяца) и настоящие функции страницы из
owner/index.html в node. Крипта первых дней — числа из примера владельца
(11 350, потом 7 000), норма дня 8 000:

  • крипта дня по заказам — то же число, что «Крипта» дня в книге финансов
    (заказ криптой целиком, крипто-часть комбинированного, отметка crypto_paid;
    «эмуляция», «без оплаты», «в долг» и заказы до начала учёта — не в счёт) —
    вся и сразу в кармане РП «на кошельке»: день подтверждён или ждёт — всё
    равно; «свободной крипты» нет ни в книге крипты, ни в книге месяца;
  • вся крипта дня — РП+ этого же дня, больше она нормы или нет: 11 350 при
    норме 8 000 — в РП 11 350, наличными ноль; назавтра счёт с нуля — вчерашние
    3 350 сверх нормы в зачёт не идут: крипты 7 000 — наличными 1 000; крипты
    нет — наличными вся норма (вверх до целого, не больше наличных после
    Барракуды); «на следующие дни» ничего не откладывается — ни у дня, ни в
    закрытии месяца таких чисел нет;
  • сеть и отчёт держателя карманов не меняют — по ним только «на кошельке»;
  • подтверждение дня — только наличные: «РП+ криптой» от прежней страницы не
    читается, поле дню не вписать (400 bad_field), возврат дня к распределению
    крипту не трогает; дни подтверждают в любом порядке;
  • расход криптой и вывод в наличные (с нашей половиной комиссии) — из
    кармана РП; задним числом — не больше остатка на конец того дня и каждого
    после него (409 no_crypto {have, pocket}, force не снимает); до начала
    учёта — 409 before_start;
  • записи и дни, сделанные до 12 дек (cr_free / cr_rp / fee_free у записей,
    collected_cr у дня), читаются по новому правилу: расход и вывод — из
    кармана РП всей суммой, «РП+ криптой» дня не читается;
  • без нормы наличными в РП+ ничего не предлагается, крипта дня в РП та же;
    другая норма — другое предложение наличных;
  • граница месяца: следующий месяц открывается остатками карманов, излишек
    прошлого месяца в зачёт его нормы не идёт; перевод крипты РП → ЧП —
    движение карманов: «РП криптой» дня и предложение наличных он не меняет;
  • пример на норме 1 000: крипты 1 500 — наличными ноль; назавтра крипты 200
    — наличными 800; крипты ровно норма — наличными ноль;
  • экран: «Касса дня» считает РП наличными от нормы минус крипта дня и
    крипту не правит; подсказка вывода — остаток кармана РП записью дня;
  • нарочно испорченные правила сервера сценарий обязан ловить, испорченные
    правила кода страницы — пункты об экране.

Случайные цепочки по тем же ручкам — tools/fuzz_finance.py (в общем наборе —
tools/test_finance_fuzz.py); перевод крипты РП ⇄ ЧП и карман ЧП —
tools/test_crypto_rp_np.py.

    python3 tools/test_crypto_orders_pool.py
    AMBAR_PAGE=путь/к/другой/owner/index.html — та же проверка на другой странице
"""
import asyncio, json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timezone                               # noqa: E402
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, finance_routes as fr, finance_calc as calc, owner_auth, backdate, rates   # noqa: E402
import crypto_book as cb, fin_start, wallet_ledger, tron              # noqa: E402
import wallet_routes as wr                                            # noqa: E402

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
МЕС, СЕГОДНЯ = "2026-12", "2026-12-11"
Д7, Д8, Д9, Д10, Д11 = (f"2026-12-{n:02d}" for n in (7, 8, 9, 10, 11))
ЧЕТЫРЕ = (Д8, Д9, Д10, Д11)
НОРМА = 8000
OK, DAY, UNDO, ENTRY, MONTH = ("/api/owner/finance/book/day/ok", "/api/owner/finance/book/day",
                               "/api/owner/finance/book/day/undo", "/api/owner/finance/book/entry",
                               "/api/owner/finance/book/month")

FAIL, ВСЕГО, ТИХО = [], [0], [False]
def eq(имя, дали, ждём):
    ок = дали == ждём
    if not ТИХО[0]:
        ВСЕГО[0] += 1
        print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

def раздел(заголовок):
    if not ТИХО[0]:
        print(заголовок)

owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
async def _молча(*a, **k): return None
backdate.notify = _молча
async def _курс(): return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.67}]}
rates.get_rates = _курс
wr._rate = lambda: 3.5                                   # наш курс USDT — постоянный, как в бою
wr.TRON_RECEIVE_ADDRESS = "TTestWallet00000000000000000000001"
async def _old(): return []
wr.old_addresses = _old
async def _bal(a): return {"usdt": 0, "trx": 0, "unknown": False}
async def _tr(a, limit=200, pages=6, min_ts=0): return []
tron.get_balance, tron.get_transfers = _bal, _tr
async def _собрано(day, *a, **k): return [], []          # замок сбора — не об этом тест: районы сдали
fr._cash_wait = _собрано


def utc(день, час=12):
    return datetime.strptime(день, "%Y-%m-%d").replace(hour=час, tzinfo=timezone.utc)

def n2(v):
    return round(float(v or 0), 2)

def крипта(d):
    """«РП криптой» дня — вся крипта дня по заказам."""
    return n2(d.get("cr_in"))

ПРИШЛО = [11350.0, 7000.0, 0.0, 400.0]      # крипта 8, 9, 10 и 11 декабря


async def сценарий():
    """Весь серверный сценарий на чистой базе. Отдаёт снимок книги до первых правок — странице."""
    fr._biz_day = lambda *a, **k: СЕГОДНЯ
    db._db = AsyncMongoMockClient()["ambar_crypto_orders_pool"]
    await db.setting_set(cb.KEY, {"start_ts": int(utc("2026-11-01").timestamp() * 1000), "open_aed": 0, "rate": 3.5})
    await fin_start.set_day(Д8, "тест")
    await db.fin_month_set(МЕС, {"norm": НОРМА})

    n = [0]
    async def заказ(день, сумма, способ="cash", **ещё):
        n[0] += 1
        await db._db.orders.insert_one({"order_id": f"T{n[0]}", "timestamp": f"{день}T10:{n[0] % 60:02d}:00",
                                        "status": "delivered", "total": сумма, "tip": 0, "office_id": "jvc",
                                        "payment_method": способ, **ещё})
    # до начала учёта — крипта была, в счёт не идёт
    await заказ(Д7, 6000); await заказ(Д7, 5000, "crypto", paid=True)
    # первый день примера: 7 450 целиком + 3 900 частью комбинированного = 11 350
    await заказ(Д8, 20000)
    await заказ(Д8, 7450, "crypto", paid=True)
    await заказ(Д8, 9350, "cash", pay_parts={"cash": 5450, "crypto": 3900, "transfer": 0})
    await заказ(Д8, 999, "crypto", paid=True, crypto_emu=True)           # «эмуляция» — не деньги
    await заказ(Д8, 777, "free", crypto_paid=True)                        # «без оплаты»
    await заказ(Д8, 555, "debt", crypto_paid=True)                        # в долг
    await заказ(Д8, 1200, "transfer", paid=True)                          # перевод — не крипта
    # второй день: 4 430 целиком (способ с заглавной) + 2 570 частью = 7 000
    await заказ(Д9, 18000)
    await заказ(Д9, 4430, "Crypto", paid=True)
    await заказ(Д9, 5300, "cash", pay_parts={"cash": 2730, "crypto": 2570})
    # третий день — без крипты; сегодня — 400 по отметке crypto_paid
    await заказ(Д10, 16000)
    await заказ(Д11, 3000)
    await заказ(Д11, 400, "online", crypto_paid=True)

    app = web.Application(); fr.setup(app)
    async with TestClient(TestServer(app)) as cl:
        H = {"Authorization": "tma 1"}
        async def зови(метод, p, b):
            r = await cl.request(метод, p, json=b, headers=H); return r.status, await r.json()
        async def post(p, b):
            return await зови("POST", p, b)
        async def книга(мес=МЕС):
            b = await fr.build(мес)
            return b, {r["day"]: r for r in b["days"]}, b["safe"]
        def стопки(sf):
            """(Барракуда, РП наличными, ЧП наличными, сейф, крипта РП, крипта ЧП)"""
            return tuple(n2(sf[k]) for k in ("b", "rp", "np", "total", "rp_cr", "np_cr"))

        раздел("── А. Крипта по заказам — сразу в кармане РП ─────────────────────")
        b, дни, sf = await книга()
        s = await cb.state()
        снимок = json.loads(json.dumps({"days": [дни[d] for d in ЧЕТЫРЕ], "crypto": b["crypto"], "book": {"days": b["days"]}}, default=str))
        eq("«Крипта» дня в книге финансов: 8, 9, 10, 11 декабря", [дни[d]["crypto"] for d in ЧЕТЫРЕ], [11350, 7000, 0, 400])
        eq("книга крипты считает приход теми же числами", await cb.orders_by_day(Д8), {Д8: 11350.0, Д9: 7000.0, Д11: 400.0})
        eq("день до начала учёта: крипта была, за РП не числится",
           (дни[Д7]["crypto"], дни[Д7].get("before"), крипта(дни[Д7]), n2(дни[Д7]["stack_rp_cr"])), (5000, True, 0.0, 0.0))
        eq("ни один день не подтверждён", [bool(дни[d]["ok"]) for d in ЧЕТЫРЕ], [False] * 4)
        eq("книга крипты: всё пришедшее по заказам — уже в кармане РП, карман ЧП пуст",
           (s["orders"], s["rp"], s["np"], s["book"], s["by_day"], s["np_by_day"]),
           (18750.0, 18750.0, 0.0, 18750.0, {Д8: 11350.0, Д9: 7000.0, Д11: 400.0}, {}))
        eq("«свободной крипты» в книге крипты нет", [k for k in ("free", "free_fact", "pool", "alloc", "wd_free", "fee_in") if k in s], [])
        eq("книга месяца: карманы и сколько можно взять записью дня",
           (b["crypto"]["rp"], b["crypto"]["np"], b["crypto"]["book"], b["crypto"]["rp_days"], sorted(set(b["crypto"]["np_days"].values()))),
           (18750.0, 0.0, 18750.0, {Д8: 11350.0, Д9: 18350.0, Д10: 18350.0, Д11: 18750.0}, [0.0]))
        eq("«свободной» и «к распределению» в книге месяца нет", [k for k in ("free", "free_days", "free_fact") if k in b["crypto"]], [])
        eq("сейф: наличных ноль, крипта РП — рядом и в сумму сейфа не входит",
           (стопки(sf), n2(sf["rp_all"]), n2(sf["np_all"])), ((0.0, 0.0, 0.0, 0.0, 18750.0, 0.0), 18750.0, 0.0))
        eq("у дня нет ни «РП+ криптой», ни предела, ни предложения крипты",
           [k for k in ("collected_cr", "cr_max", "cr_sug", "cr_left", "cr_src") if k in дни[Д8] or k in (дни[Д8].get("manual") or {})], [])

        раздел("── Б. Вся крипта дня — в РП этим днём; меньше нормы — наличными ──")
        eq("«РП криптой» дня — вся крипта дня: 11 350 при норме 8 000, 7 000, ничего и 400", [крипта(дни[d]) for d in ЧЕТЫРЕ], ПРИШЛО)
        eq("выручка дня — наличные", [дни[d]["base"] for d in ЧЕТЫРЕ], [25450, 20730, 16000, 3000])
        eq("Барракуде — половина наличных", [(дни[d]["aside"], дни[d]["aside_src"]) for d in ЧЕТЫРЕ],
           [(12725, "half"), (10365, "half"), (8000, "half"), (1500, "half")])
        eq("8 декабря: крипты больше нормы — наличными в РП+ ноль", (дни[Д8]["collected"], дни[Д8]["collected_src"]), (0, "norm"))
        eq("9 декабря: вчерашние 3 350 сверх нормы в зачёт не идут — крипты 7 000, наличными 1 000", (дни[Д9]["collected"], дни[Д9]["collected_src"]), (1000, "norm"))
        eq("10 декабря: крипты нет — наличными вся норма", (дни[Д10]["collected"], дни[Д10]["collected_src"]), (8000, "norm"))
        eq("сегодня: крипты 400 — наличными до нормы, но не больше остатка после Барракуды", (дни[Д11]["collected"], дни[Д11]["collected_src"]), (1500, "norm"))
        eq("ЧП дня — остаток наличных", [дни[d]["np_plus"] for d in ЧЕТЫРЕ], [12725, 9365, 0, 0])
        eq("«на следующие дни» ничего не отложено: ни у дня, ни в сейфе, ни в открытии месяца таких чисел нет",
           (sorted({k for d in b["days"] for k in d} & {"cr_cover", "cr_carry"}), [k for k in ("cr_carry",) if k in sf],
            [k for k in ("cr_carry_open",) if k in b["opening"] or k in b["opening_carried"]], hasattr(calc, "cr_split")), ([], [], [], False))
        eq("все четыре дня ждут распределения — наличных", [bool(дни[d]["pending"]) for d in ЧЕТЫРЕ], [True] * 4)
        eq("карман РП по дням: 11 350 → 18 350 → 18 350 → 18 750", [n2(дни[d]["stack_rp_cr"]) for d in ЧЕТЫРЕ], [11350.0, 18350.0, 18350.0, 18750.0])
        eq("за месяц в РП пришло криптой 18 750, наличными пока ноль", (n2(b["rp"]["cr_in"]), n2(b["rp"]["collected"]), n2(sf["rp_in"])), (18750.0, 0.0, 18750.0))

        раздел("── В. Сеть и отчёт держателя карманов не меняют ──────────────────")
        await db._db.crypto_moves.insert_one({"_id": "x:in", "txid": "x", "dir": "in", "usdt": 20000.0, "aed": 70000.0,
                                              "rate": 3.5, "ts": int(utc(Д9).timestamp() * 1000), "wallet": "w"})
        ОТЧЁТ = {"aed": 1234.5, "ts": int(utc(Д8, 3).timestamp() * 1000), "day": "2026-12-07"}
        async def _rb(for_book=False): return dict(ОТЧЁТ)
        было_rb, wallet_ledger.report_balance = wallet_ledger.report_balance, _rb
        try:
            s = await cb.state()
            b2, дни2, sf2 = await книга()
            eq("на кошельке — по отчёту с приходом по сети после него", (s["src"], s["wallet"]), ("report", 71234.5))
            eq("карманы — те же, по заказам; разница «на кошельке − карманы» — мимо книги", (s["rp"], s["np"], s["book"], s["diff"]), (18750.0, 0.0, 18750.0, 52484.5))
            eq("раскладка дней та же", [(крипта(дни2[d]), дни2[d]["collected"], дни2[d]["np_plus"]) for d in ЧЕТЫРЕ],
               [(11350.0, 0, 12725), (7000.0, 1000, 9365), (0.0, 8000, 0), (400.0, 1500, 0)])
            eq("книга месяца: карман РП тот же, «на кошельке» — по отчёту", (b2["crypto"]["rp"], b2["crypto"]["wallet"], n2(sf2["rp_cr"])), (18750.0, 71234.5, 18750.0))
        finally:
            wallet_ledger.report_balance = было_rb
        await db._db.crypto_moves.delete_many({})

        раздел("── Г. Подтверждение дня — только наличные ────────────────────────")
        st, r = await post(OK, {"day": Д8, "aside": 12725, "collected": 0, "collected_cr": 5000, "as": "Старший"})   # прежняя страница шлёт и крипту
        eq("8 декабря подтверждено", (st, r.get("ok")), (200, True))
        m = (await db.fin_days_get(Д8, Д8)).get(Д8) or {}
        eq("в дне — наличная раскладка; «РП+ криптой» от прежней страницы не записано",
           (m.get("aside"), m.get("collected"), "collected_cr" in m, m.get("ok")), (12725, 0, False, True))
        b, дни, sf = await книга(); s = await cb.state()
        eq("стопки: Барракуде 12 725, ЧП 12 725, РП наличными ноль; крипта как была", стопки(sf), (12725.0, 0.0, 12725.0, 25450.0, 18750.0, 0.0))
        eq("крипта от подтверждения не изменилась; ждущим дням наличными предложено то же",
           ([крипта(дни[d]) for d in ЧЕТЫРЕ], s["rp"], [дни[d]["collected"] for d in (Д9, Д10, Д11)]), (ПРИШЛО, 18750.0, [1000, 8000, 1500]))
        журнал = await db._db.dist_events.find({"day": Д8}).to_list(None)
        eq("в журнале распределения — наличные и крипта дня, вся",
           [(e["kind"], e.get("aside"), e.get("collected"), e.get("cr_in"), "collected_cr" in e, "cr_cover" in e, e.get("np_plus"), e.get("base")) for e in журнал],
           [("ok", 12725, 0, 11350, False, False, 12725, 25450)])
        st, r = await post(DAY, {"day": Д8, "field": "collected_cr", "value": 8000, "as": "Старший"})
        eq("«РП+ криптой» подтверждённому дню не вписать: 400 bad_field", (st, r.get("error")), (400, "bad_field"))
        st, r = await post(DAY, {"day": Д9, "field": "collected_cr", "value": 100, "as": "Старший"})
        eq("и ждущему дню — тоже", (st, r.get("error"), "collected_cr" in ((await db.fin_days_get(Д9, Д9)).get(Д9) or {})), (400, "bad_field", False))
        st, r = await post(UNDO, {"day": Д8, "as": "Старший"})
        eq("8 декабря вернули к распределению", (st, r.get("ok")), (200, True))
        # записи настоящего журнала — странице: по ним она рисует «Историю» распределения
        снимок["journal"] = json.loads(json.dumps(
            sorted(await db._db.dist_events.find({"day": Д8}).to_list(None), key=lambda e: (str(e.get("at")), e["kind"] != "ok")), default=str))
        eq("в журнале — подтверждение и возврат, оба с криптой дня",
           [(e["kind"], e.get("cr_in")) for e in снимок["journal"]], [("ok", 11350), ("undo", 11350)])
        b, дни, sf = await книга(); s = await cb.state()
        eq("наличные ушли из стопок, крипта на месте", (стопки(sf), s["rp"], крипта(дни[Д8]), bool(дни[Д8]["pending"])),
           ((0.0, 0.0, 0.0, 0.0, 18750.0, 0.0), 18750.0, 11350.0, True))
        st, r = await post(UNDO, {"day": Д8, "as": "Старший"})
        eq("возвращать нечего — 409 not_confirmed", (st, r.get("error")), (409, "not_confirmed"))
        # дни подтверждают в любом порядке: 10-е, потом 8-е, потом 9-е
        for день, барракуде, рп in ((Д10, 8000, 8000), (Д8, 12725, 0), (Д9, 10365, 1000)):
            st, r = await post(OK, {"day": день, "aside": барракуде, "collected": рп, "as": "Старший"})
            _b, _д, _s = await книга()
            eq(f"подтверждён {день[8:]}-й: крипта дней и наличные каждого дня — те же",
               (st, [крипта(_д[d]) for d in ЧЕТЫРЕ], [_д[d]["collected"] for d in ЧЕТЫРЕ]), (200, ПРИШЛО, [0, 1000, 8000, 1500]))
        b, дни, sf = await книга()
        eq("три дня подтверждены: Барракуде 31 090, РП наличными 9 000, ЧП 22 090, сейф 62 180; крипта РП 18 750",
           стопки(sf), (31090.0, 9000.0, 22090.0, 62180.0, 18750.0, 0.0))
        eq("РП целиком — наличные и крипта", (n2(sf["rp_all"]), n2(sf["rp_in"])), (27750.0, 27750.0))

        раздел("── Д. Своя сумма наличными ───────────────────────────────────────")
        st, r = await post(DAY, {"day": Д11, "field": "collected", "value": 1000, "as": "Старший"})
        b, дни, sf = await книга()
        eq("сегодня: своя сумма 1 000 — крипта дня та же, ЧП 500",
           (st, дни[Д11]["collected"], дни[Д11]["collected_src"], крипта(дни[Д11]), дни[Д11]["np_plus"]), (200, 1000, "manual", 400.0, 500))
        st, r = await post(DAY, {"day": Д11, "field": "collected", "value": "", "as": "Старший"})
        b, дни, sf = await книга()
        eq("сняли свою сумму — снова остаток до нормы", (st, дни[Д11]["collected"], дни[Д11]["collected_src"]), (200, 1500, "norm"))
        st, r = await post(DAY, {"day": Д8, "field": "collected", "value": 2000, "as": "Старший"})
        b, дни, sf = await книга()
        eq("8 декабря крипты больше нормы, а наличными положили ещё 2 000 — можно",
           (st, дни[Д8]["collected"], крипта(дни[Д8]), дни[Д8]["np_plus"], n2(sf["rp"])), (200, 2000, 11350.0, 10725, 11000.0))
        st, r = await post(DAY, {"day": Д8, "field": "collected", "value": "", "as": "Старший"})
        b, дни, sf = await книга()
        eq("сняли — у 8 декабря наличными снова ноль", (st, дни[Д8]["collected"], стопки(sf)), (200, 0, (31090.0, 9000.0, 22090.0, 62180.0, 18750.0, 0.0)))
        st, r = await post(OK, {"day": Д8, "aside": 12725, "collected": 0, "as": "Старший"})      # подтвердили заново — ноль записан числом
        eq("8 декабря подтверждено заново с нулём наличными", (st, ((await db.fin_days_get(Д8, Д8)).get(Д8) or {}).get("collected")), (200, 0))

        раздел("── Е. Расход криптой и вывод в наличные — из кармана РП ──────────")
        st, r = await post(ENTRY, {"day": Д11, "book": "rp", "amount": 300, "pay": "crypto", "comment": "хостинг", "as": "Старший"})
        eq("расход криптой сегодня 300 — принят", (st, r.get("ok")), (200, True))
        расход_300 = r.get("id")
        b, дни, sf = await книга(); s = await cb.state()
        eq("карман РП 18 450; наличные не тронуты; «РП криптой» дня и наличные дня — как были",
           (стопки(sf), s["rp"], s["exp"], n2(дни[Д11]["expenses_cr_sum"]), крипта(дни[Д11]), дни[Д11]["collected"]),
           ((31090.0, 9000.0, 22090.0, 62180.0, 18450.0, 0.0), 18450.0, 300.0, 300.0, 400.0, 1500))
        st, r = await post(ENTRY, {"day": Д8, "book": "rp", "amount": 11351, "pay": "crypto", "comment": "задним числом", "as": "Старший"})
        eq("8-м числом 11 351 — отказ: в кармане на конец 8-го было 11 350", (st, r.get("error"), r.get("have"), r.get("pocket")), (409, "no_crypto", 11350.0, "rp"))
        st, r = await post(ENTRY, {"day": Д8, "book": "rp", "amount": 11351, "pay": "crypto", "comment": "задним числом", "force": True, "as": "Старший"})
        eq("force этого не снимает", (st, r.get("error")), (409, "no_crypto"))
        st, r = await post(ENTRY, {"day": Д8, "book": "rp", "amount": 11350, "pay": "crypto", "comment": "задним числом", "as": "Старший"})
        eq("8-м числом ровно 11 350 — принят", (st, r.get("ok")), (200, True))
        расход_8 = r.get("id")
        b, дни, sf = await книга()
        eq("можно взять записью дня: 0 / 7 000 / 7 000 / 7 100", b["crypto"]["rp_days"], {Д8: 0.0, Д9: 7000.0, Д10: 7000.0, Д11: 7100.0})
        eq("расход — не приход: «РП криптой» дней и наличные ждущего дня — прежние",
           ([крипта(дни[d]) for d in ЧЕТЫРЕ], дни[Д11]["collected"], n2(sf["rp_in"])), (ПРИШЛО, 1500, 27750.0))
        st, r = await post(ENTRY, {"day": Д9, "book": "rp", "amount": 7001, "pay": "crypto", "comment": "задним числом", "as": "Старший"})
        eq("9-м числом 7 001 — отказ: есть 7 000", (st, r.get("error"), r.get("have")), (409, "no_crypto", 7000.0))
        st, r = await зови("DELETE", ENTRY, {"id": расход_8, "as": "Старший"})
        eq("расход 8-го убран — крипта вернулась в карман", (st, (await cb.state())["rp"]), (200, 18450.0))
        # вывод в наличные с комиссией 4 USDT: вся — 14, наша половина — 7, расходом РП− «криптой»
        st, r = await post(ENTRY, {"day": Д11, "book": "in", "amount": 1000, "src": "crypto", "fee_usdt": 4, "comment": "вывел", "as": "Старший"})
        eq("вывод 1 000 с комиссией 4 USDT — принят: комиссия 14, наша половина 7", (st, r.get("fee"), r.get("fee_ours"), bool(r.get("fee_id"))), (200, 14.0, 7.0, True))
        вывод, комиссия = r.get("id"), r.get("fee_id")
        b, дни, sf = await книга(); s = await cb.state()
        eq("из кармана РП ушло 1 007, в наличные РП пришла 1 000; сейф вырос на 1 000",
           (стопки(sf), s["rp"], s["wd"], s["exp"]), ((31090.0, 10000.0, 22090.0, 63180.0, 17443.0, 0.0), 17443.0, 1000.0, 307.0))
        eq("день: перекладка 1 000 — не новый приход фонда; наша половина — расход «криптой»",
           (n2(дни[Д11]["cr_cash"]), n2(дни[Д11]["extra_rp"]), n2(дни[Д11]["expenses_cr_sum"]), n2(sf["rp_in"]), n2(sf["rp_all"])),
           (1000.0, 1000.0, 307.0, 27750.0, 27443.0))
        строка = next((e for e in дни[Д11]["expenses"] if e.get("id") == комиссия), {})
        eq("строка комиссии в РП−: 7 AED криптой", (строка.get("amount"), строка.get("pay"), строка.get("comment")), (7.0, "crypto", "Комиссия за вывод крипты"))
        st, r = await post(ENTRY, {"day": Д11, "book": "in", "amount": 17440, "src": "crypto", "fee_usdt": 4, "comment": "всё", "as": "Старший"})
        eq("вывод 17 440 с комиссией — отказ: с нашей половиной нужно 17 447, есть 17 443", (st, r.get("error"), r.get("have"), r.get("pocket")), (409, "no_crypto", 17443.0, "rp"))
        st, r = await зови("DELETE", ENTRY, {"id": вывод, "as": "Старший"})
        b, дни, sf = await книга(); s = await cb.state()
        eq("вывод убран — комиссия ушла вместе с ним, крипта и наличные как до него",
           (st, стопки(sf), s["rp"], n2(дни[Д11]["expenses_cr_sum"]), [e.get("id") for e in дни[Д11]["expenses"]]),
           (200, (31090.0, 9000.0, 22090.0, 62180.0, 18450.0, 0.0), 18450.0, 300.0, [расход_300]))
        st, r = await post(ENTRY, {"day": Д7, "book": "rp", "amount": 100, "pay": "crypto", "comment": "до учёта", "as": "Старший"})
        eq("расход криптой до начала учёта — 409 before_start", (st, r.get("error"), r.get("from")), (409, "before_start", Д8))
        st, r = await post(ENTRY, {"day": Д7, "book": "in", "amount": 100, "src": "crypto", "comment": "до учёта", "as": "Старший"})
        eq("вывод до начала учёта — тоже", (st, r.get("error")), (409, "before_start"))
        st, r = await post(ENTRY, {"day": Д11, "book": "rp", "amount": 100, "pay": "usdt", "comment": "чем?", "as": "Старший"})
        eq("незнакомое «чем платили» — 400 bad_pay", (st, r.get("error")), (400, "bad_pay"))
        st, r = await post(ENTRY, {"day": Д11, "book": "in", "amount": 100, "src": "crypto", "fee_usdt": -1, "comment": "минус", "as": "Старший"})
        eq("комиссия в минус — 400 bad_fee", (st, r.get("error")), (400, "bad_fee"))
        eq("после отказов в книге одна запись — расход 300", [e["_id"] for e in await db.fin_entries_get(Д7, Д11)], [расход_300])

        раздел("── Ж. Записи и дни до 12 декабря — по новому правилу ─────────────")
        # расход криптой, записанный прежним кодом: 200 «из свободной», 100 «с крипта-счёта РП»
        await db._db.fin_entries.insert_one({"_id": "прежний-расход", "day": Д9, "book": "rp", "amount": 300, "pay": "crypto", "cr_free": 200.0,
                                             "cr_rp": 100.0, "comment": "до 12 дек", "who": "", "line": "", "kind": "", "by": "Старший", "at": utc(Д9), "photo": False})
        # вывод, записанный прежним кодом целиком «из свободной» (тогда он считался новым приходом фонда)
        await db._db.fin_entries.insert_one({"_id": "прежний-вывод", "day": Д10, "book": "in", "amount": 500, "src": "crypto", "cr_free": 500.0,
                                             "cr_rp": 0.0, "comment": "до 12 дек", "who": "", "line": "", "kind": "", "by": "Старший", "at": utc(Д10), "photo": False})
        # день, подтверждённый прежним кодом: в нём лежит «РП+ криптой» 8 000
        await db.fin_day_set(Д9, {"collected_cr": 8000})
        b, дни, sf = await книга(); s = await cb.state()
        eq("прежний расход и прежний вывод — из кармана РП всей суммой", (s["rp"], s["exp"], s["wd"]), (17650.0, 600.0, 500.0))
        # испортить это правило одной строкой нельзя: прежние пометки не доходят ни до книги крипты, ни до расчёта дня
        eq("прежних пометок «из свободной / с крипта-счёта» книга крипты из базы и не берёт",
           (len(await db.fin_entries_crypto()), sorted({k for e in await db.fin_entries_crypto() for k in e} & {"cr_free", "cr_rp", "fee_free"})), (3, []))
        eq("и до расчёта дня они не доходят: в записях дня их нет",
           (len(дни[Д9]["expenses"]), len(дни[Д10]["ins"]),
            sorted({k for e in дни[Д9]["expenses"] + дни[Д10]["ins"] for k in e} & {"cr_free", "cr_rp", "fee_free"})), (1, 1, []))
        eq("день: расход криптой 300; вывод 500 — перекладка, не приход",
           (n2(дни[Д9]["expenses_cr_sum"]), n2(дни[Д10]["cr_cash"]), n2(дни[Д10]["extra_rp"]), n2(sf["rp_in"])), (300.0, 500.0, 500.0, 27750.0))
        eq("«РП+ криптой» прежнего дня не читается: крипта дня — по заказам, второй раз не легла",
           (крипта(дни[Д9]), дни[Д9]["collected"], стопки(sf)), (7000.0, 1000, (31090.0, 9500.0, 22090.0, 62680.0, 17650.0, 0.0)))
        await db._db.fin_entries.delete_many({"_id": {"$in": ["прежний-расход", "прежний-вывод"]}})
        await db.fin_day_set(Д9, {}, unset=["collected_cr"])

        раздел("── З. Норма ──────────────────────────────────────────────────────")
        st, r = await post(MONTH, {"month": МЕС, "field": "norm", "value": 0, "as": "Старший"})
        b, дни, sf = await книга()
        eq("нормы нет: «РП криптой» дней и карман РП — те же",
           (st, [крипта(дни[d]) for d in ЧЕТЫРЕ], n2(sf["rp_cr"])), (200, ПРИШЛО, 18450.0))
        eq("ждущему дню без нормы наличными в РП+ ничего не предложено", (дни[Д11]["collected"], дни[Д11]["collected_src"]), (0, ""))
        st, r = await post(MONTH, {"month": МЕС, "field": "norm", "value": 20000, "as": "Старший"})
        b, дни, sf = await книга()
        eq("норма 20 000: «РП криптой» дней та же", (st, [крипта(дни[d]) for d in ЧЕТЫРЕ]), (200, ПРИШЛО))
        eq("ждущему дню наличными — до нормы, но не больше остатка после Барракуды", (дни[Д11]["collected"], дни[Д11]["collected_src"]), (1500, "norm"))
        eq("подтверждённые дни держат свои наличные", [дни[d]["collected"] for d in (Д8, Д9, Д10)], [0, 1000, 8000])
        st, r = await post(MONTH, {"month": МЕС, "field": "norm", "value": 1000, "as": "Старший"})
        b, дни, sf = await книга()
        eq("норма 1 000: сегодня крипты 400 — наличными 600", (st, дни[Д11]["collected"], дни[Д11]["collected_src"], дни[Д11]["np_plus"]), (200, 600, "norm", 900))
        st, r = await post(MONTH, {"month": МЕС, "field": "norm", "value": 400, "as": "Старший"})
        b, дни, sf = await книга()
        eq("норма 400: крипты ровно норма — наличными ноль", (st, дни[Д11]["collected"], дни[Д11]["collected_src"], дни[Д11]["np_plus"]), (200, 0, "norm", 1500))
        st, r = await post(MONTH, {"month": МЕС, "field": "norm", "value": НОРМА, "as": "Старший"})
        b, дни, sf = await книга()
        eq("норму вернули — раскладка на месте", ([крипта(дни[d]) for d in ЧЕТЫРЕ], [дни[d]["collected"] for d in ЧЕТЫРЕ]), (ПРИШЛО, [0, 1000, 8000, 1500]))

        # ── И. Граница месяца — на своей базе; Й. пример на норме 1 000 — на своей ──
        await граница(зови, книга, стопки)
        await пример_1000(книга)
    return снимок


async def граница(зови, книга, стопки):
    """Учёт с 28 ноября, сегодня 2 декабря: в декабрь переходят карманы, а не «крипта сверх нормы»."""
    раздел("── И. Граница месяца и перевод крипты в ЧП ───────────────────────")
    НОЯ, ДЕК = "2026-11", "2026-12"
    Н28, Н29, Н30, Д1, Д2 = "2026-11-28", "2026-11-29", "2026-11-30", "2026-12-01", "2026-12-02"
    fr._biz_day = lambda *a, **k: Д2
    db._db = AsyncMongoMockClient()["ambar_crypto_month_edge"]
    await db.setting_set(cb.KEY, {"start_ts": int(utc("2026-11-01").timestamp() * 1000), "open_aed": 0, "rate": 3.5})
    await fin_start.set_day(Н28, "тест")
    await db.fin_month_set(НОЯ, {"norm": НОРМА}); await db.fin_month_set(ДЕК, {"norm": НОРМА})
    for i, (день, сумма, способ) in enumerate(((Н29, 20000, "cash"), (Н29, 20000, "crypto"), (Н30, 20000, "cash"),
                                              (Д1, 20000, "cash"), (Д1, 1000, "crypto"), (Д2, 4000, "cash"))):
        await db._db.orders.insert_one({"order_id": f"G{i}", "timestamp": f"{день}T10:{i:02d}:00", "status": "delivered", "total": сумма,
                                        "tip": 0, "office_id": "jvc", "payment_method": способ, **({"paid": True} if способ == "crypto" else {})})
    async def post(p, b):
        return await зови("POST", p, b)
    def день(d):
        """(«РП криптой» дня, наличными в РП+)"""
        return (крипта(d), d["collected"])

    bн, дн, sн = await книга(НОЯ)
    eq("ноябрь: 29-го крипты 20 000 — вся в РП этим днём, наличными ноль; 30-го крипты нет — наличными вся норма",
       [день(дн[d]) + (дн[d]["collected_src"],) for d in (Н28, Н29, Н30)], [(0.0, 0, ""), (20000.0, 0, "norm"), (0.0, 8000, "norm")])
    eq("закрытие ноября: в кармане РП 20 000; чисел «крипта сверх нормы» нет ни в сейфе, ни в открытии",
       (n2(sн["rp_cr"]), n2(sн["open_rp_cr"]), "cr_carry" in sн, "cr_carry_open" in bн["opening"]), (20000.0, 0.0, False, False))
    bд, дд, sд = await книга(ДЕК)
    eq("декабрь открывается карманами: в РП 20 000, в ЧП ноль",
       (n2(sд["open_rp_cr"]), n2(sд["open_np_cr"]), "cr_carry_open" in bд["opening"], "cr_carry_open" in bд["opening_carried"]), (20000.0, 0.0, False, False))
    eq("ноябрьские 12 000 сверх нормы в декабрь не переходят: 1-го крипты 1 000 — наличными 7 000; 2-го — всё, что осталось после Барракуды",
       [день(дд[d]) for d in (Д1, Д2)], [(1000.0, 7000), (0.0, 2000)])
    кэш = (await db.fin_month_get(НОЯ)).get("carry_cache") or {}
    eq("закрытие ноября запомнено; о крипте сверх нормы в нём ничего", ("np_open" in кэш, "cr_carry_open" in кэш), (True, False))

    st, r = await post(ENTRY, {"day": Н30, "book": "mv", "amount": 3000, "from": "rp", "to": "np", "pay": "crypto", "as": "Старший"})
    eq("30 ноября из РП в ЧП криптой 3 000 — принят", (st, r.get("ok")), (200, True))
    bн, дн, sн = await книга(НОЯ); bд, дд, sд = await книга(ДЕК)
    eq("перевод — движение карманов: «РП криптой» дней и наличные дней — те же",
       ([день(дн[d]) for d in (Н29, Н30)], n2(дн[Н30]["cr_to_np"]), [день(дд[d]) for d in (Д1, Д2)]),
       ([(20000.0, 0), (0.0, 8000)], 3000.0, [(1000.0, 7000), (0.0, 2000)]))
    eq("конец ноября: в РП 17 000, в ЧП 3 000; декабрь открывается ими",
       (n2(sн["rp_cr"]), n2(sн["np_cr"]), n2(sд["open_rp_cr"]), n2(sд["open_np_cr"])), (17000.0, 3000.0, 17000.0, 3000.0))
    eq("за ноябрь в РП пришло криптой 20 000 — перевод приход не уменьшает", (n2(bн["rp"]["cr_in"]), n2(sн["rp_in"])), (20000.0, 20000.0))
    st, r = await post(ENTRY, {"day": Н29, "book": "mv", "amount": 15000, "from": "rp", "to": "np", "pay": "crypto", "as": "Старший"})
    eq("29 ноября из РП в ЧП 15 000 — больше, чем крипты сверх нормы дня, — принят: в кармане хватает и 29-го, и после", (st, r.get("ok")), (200, True))
    bн, дн, sн = await книга(НОЯ); bд, дд, sд = await книга(ДЕК)
    eq("«РП криптой» 29-го — те же 20 000, наличными по-прежнему ноль; 30-му и декабрю предложено то же",
       ([день(дн[d]) for d in (Н29, Н30)], [день(дд[d]) for d in (Д1, Д2)]), ([(20000.0, 0), (0.0, 8000)], [(1000.0, 7000), (0.0, 2000)]))
    eq("конец ноября: в РП 2 000, в ЧП 18 000; декабрь открывается ими",
       (n2(sн["rp_cr"]), n2(sн["np_cr"]), n2(sд["open_rp_cr"]), n2(sд["open_np_cr"])), (2000.0, 18000.0, 2000.0, 18000.0))
    st, r = await post(ENTRY, {"day": Н29, "book": "mv", "amount": 2001, "from": "rp", "to": "np", "pay": "crypto", "as": "Старший"})
    eq("ещё 2 001 29-м числом — отказ: на конец 30-го в кармане РП останется 2 000", (st, r.get("error"), r.get("have"), r.get("pocket")), (409, "no_crypto", 2000.0, "rp"))
    eq("наличные стопки переводами крипты не тронуты", (стопки(sн)[:4], стопки(sд)[:4]), ((0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 0.0)))


async def пример_1000(книга):
    """Норма 1 000 — пример, которым правило пересказали владельцу: крипты 1 500 — наличными ноль;
    назавтра крипты 200 — наличными 800 (со вчерашним излишком в зачёт вышло бы 300)."""
    раздел("── Й. Пример на норме 1 000 ──────────────────────────────────────")
    Я1, Я2, Я3 = "2026-12-01", "2026-12-02", "2026-12-03"
    fr._biz_day = lambda *a, **k: Я3
    db._db = AsyncMongoMockClient()["ambar_crypto_norm_1000"]
    await db.setting_set(cb.KEY, {"start_ts": int(utc("2026-11-01").timestamp() * 1000), "open_aed": 0, "rate": 3.5})
    await fin_start.set_day(Я1, "тест")
    await db.fin_month_set("2026-12", {"norm": 1000})
    for i, (день, сумма, способ) in enumerate(((Я1, 5000, "cash"), (Я1, 1500, "crypto"), (Я2, 5000, "cash"), (Я2, 200, "crypto"),
                                              (Я3, 5000, "cash"), (Я3, 1000, "crypto"))):
        await db._db.orders.insert_one({"order_id": f"N{i}", "timestamp": f"{день}T10:{i:02d}:00", "status": "delivered", "total": сумма,
                                        "tip": 0, "office_id": "jvc", "payment_method": способ, **({"paid": True} if способ == "crypto" else {})})
    b, дни, sf = await книга("2026-12")
    def тройка(d):
        """(«РП криптой» дня, наличными в РП+, ЧП дня)"""
        return (крипта(d), d["collected"], d["np_plus"])
    eq("день 1: крипты 1 500 — в РП 1 500 криптой, наличными ноль", тройка(дни[Я1]), (1500.0, 0, 2500))
    eq("день 2: вчерашние 500 сверх нормы в зачёт не идут — крипты 200, наличными 800", тройка(дни[Я2]), (200.0, 800, 1700))
    eq("день 3: крипты ровно норма — наличными ноль", тройка(дни[Я3]), (1000.0, 0, 2500))
    eq("в кармане РП — вся крипта трёх дней", (n2(sf["rp_cr"]), n2(b["rp"]["cr_in"])), (2700.0, 2700.0))


# ── страница ────────────────────────────────────────────────────────────────
def _функция(src, имя):
    i = src.index(f"function {имя}(")
    j = src.index("{", src.index(")", i)); depth = 0
    for k in range(j, len(src)):
        depth += src[k] == "{"; depth -= src[k] == "}"
        if depth == 0:
            return src[i:k + 1]
    raise ValueError(имя)


JS = r'''
const fs = require('fs');
const S = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const dom = f => {
  const els = {};
  for(const id of ['cdBarra', 'cdRp']) els[id] = {value: (f && f[id]) != null ? f[id] : '', dataset: {was: ''}};
  global.document = {getElementById: id => els[id] || null};
};
// «Касса дня»: всё о крипте дня страница берёт у самого дня
global.fbBook = () => null; global.fbCr = () => S.crypto;
const out = {};
out.days = S.days.map(d => {
  dom(null); const p = cdyPreview(d), rA = cdyDialRange(d, 'aside'), rR = cdyDialRange(d, 'collected');
  dom({cdRp: '1 000'}); const own = cdyPreview(d);                          // набрали свою сумму наличными
  dom({cdBarra: String(Math.max(0, d.base - 1000))}); const tight = cdyPreview(d);   // Барракуде почти всё
  return {day: d.day, cr: p.cr, sugR: p.sugR, sugA: p.sugA, aside: p.aside, collected: p.collected, np: p.np, dirty: p.dirty,
          maxA: rA.max, maxR: rR.max,
          own: [own.dirty, own.cr, own.collected, own.np], tight: [tight.cr, tight.aside, tight.collected, tight.np]};
});
out.dials = CDY_DIALS;
// подсказка вывода крипты в наличные
global.walAed = v => String(Math.round(v * 100) / 100); global.fmtUsdt = global.walAed;
const txt = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
out.hints = S.asks.map(([day, amount, fee]) => txt(fbCrHintHtml(day, amount, fee)));
// та же подсказка строками карточки — страница «РП+» → «Из крипты»
out.apHints = S.asks.map(([day, amount, fee]) => txt(apCrHintHtml(day, amount, fee)).replace(/&nbsp;/g, ' '));
out.have = S.asks.map(([day]) => [fbCrHave(S.crypto, day), fbCrHave(S.crypto, day, 'np')]);
out.haveNoDays = [fbCrHave({rp: 55, np: 7}, '2026-12-08'), fbCrHave({rp: 55, np: 7}, '2026-12-08', 'np'), fbCrHave({rp: -3}, '2026-12-08')];
// «История РП+»: крипта дня — приход сразу, подтверждения не ждёт
global.apEmpty = () => 'пусто'; global.escS = s => String(s); global.fbDayT = d => d.slice(8); global.fbFmt = n => String(n);
global.apRow = (t, sum, o) => [t, sum, o.sub, o.cls].join(' | ') + '\n';
out.rows = fbRpInRows(S.book).split('</h2>')[1].replace('</section>', '').split('\n').filter(Boolean);
// шапка «РП+»: дни считаются по новому приходу — день с одной перекладкой крипты в наличные в счёт не идёт.
// Книга здесь собрана руками: что значат cr_cash и extra_rp у дня, сверено на сервере выше (раздел Е).
global.FB = {}; global.apMonth = () => ''; global.luc = () => ''; global.apRpExtraForm = () => '';
global.pluralize = (n, a, b, c) => (n % 10 === 1 && n % 100 !== 11) ? a : (n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20)) ? b : c;
const STATS = []; global.apStat = (l, v, u) => { STATS.push([l, v, u].join(' ')); return ''; };
fbRpInHtml({month: '2026-12', today: '2026-12-13', last: '2026-12-31', safe: {rp_in: 19750}, days: [
  {day: '2026-12-08', ok: true, collected: 1000, cr_in: 11350},       // наличные подтверждены и крипта дня
  {day: '2026-12-09', ok: false, collected: 0, cr_in: 7000},           // одна крипта дня
  {day: '2026-12-10', ok: false, collected: 5650, cr_in: 0},           // наличные ждут подтверждения — ещё не приход
  {day: '2026-12-11', ok: false, collected: 1500, cr_in: 400},         // крипта дня
  {day: '2026-12-12', ok: false, extra_rp: 1000, cr_cash: 1000},       // одна перекладка — не приход
  {day: '2026-12-13', ok: false, extra_rp: 1500.35, cr_cash: 1000.35}, // перекладка и 500 нового прихода
  {day: '2026-12-14', future: true, cr_in: 100}]});
out.head = STATS;
// «Сейф»: строка ждущего дня — «РП криптой» называет всю крипту дня
global.SFY = {busy: new Set()}; global.sfyDayLabel = d => ({date: d.slice(8), wd: ''}); global.sfyDeltaCls = () => '';
global.sfySigned = v => String(v); global.sfySource = () => '';
out.safeRows = S.days.map(d => (/data-sf="crypto">([^<]*)</.exec(sfyPendRow(d)) || [])[1] || '');
// «История» распределения: строки — по записям настоящего журнала; запись до 12 дек и запись без крипты — руками
global._dayName = d => d; global.CRH_FIELD = {}; global._hm = () => '';
const meta = e => (/<u>(.*?)<\/u>/.exec(crHistDistRow(e)) || [])[1] || '';
out.hist = S.journal.map(meta).concat([
  meta({kind: 'ok', day: '2026-12-05', aside: 100, collected: 50, collected_cr: 30, np_plus: 20, base: 170, by: 'Старший'}),
  meta({kind: 'ok', day: '2026-12-10', aside: 8000, collected: 8000, cr_in: 0, np_plus: 0, base: 16000, by: 'Старший'})]);
console.log(JSON.stringify(out));
'''


def экран(снимок, спросить, src=None):
    """Настоящие функции страницы на книге настоящего сервера. src — текст страницы вместо файла (для порч)."""
    if src is None:
        src = open(СТРАНИЦА, encoding="utf-8").read()
    пост = "\n".join(l for l in src.split("\n") if l.startswith("const CDY_STEP = ") or l.startswith("const CDY_DIALS = "))
    части = []
    for f in ("cdyTyped", "cdyPreview", "cdyDialGrid", "cdyDialVal", "cdyDialPos", "cdyDialRange", "fbCrHave", "fbCrHintHtml", "apCrHintHtml", "fbRpInRows", "fbRpInHtml",
              "sfyPendRow", "crHistDistRow"):
        try:
            части.append(_функция(src, f))
        except ValueError:
            if not ТИХО[0]:
                print(f"       … на странице нет функции {f}")
            return {}, src
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "t.js"), "w", encoding="utf-8").write(пост + "\n" + "\n".join(части) + JS)
        json.dump({**снимок, "asks": спросить}, open(os.path.join(tmp, "d.json"), "w", encoding="utf-8"), default=str)
        r = subprocess.run(["node", os.path.join(tmp, "t.js"), os.path.join(tmp, "d.json")], capture_output=True, text=True)
    if r.returncode:
        if not ТИХО[0]:
            print("node упал:", r.stderr[-700:])
        return {}, src
    return json.loads(r.stdout), src


def страница(снимок, src=None):
    раздел("── К. Страница: «Касса дня», вывод крипты, «История РП+» ─────────")
    э, src = экран(снимок, [[Д8, 15000, 0], [Д11, 15000, 0], [Д11, 1000, 4], [Д11, 18750, 4], [Д8, 0, 0]], src)
    eq("страница исполняется", bool(э), True)
    if not э:
        return
    по = {x["day"]: x for x in э["days"]}
    серв = {d["day"]: d for d in снимок["days"]}
    eq("«Касса дня» без набранного: «РП криптой» — вся крипта дня, и та, что больше нормы", [по[d]["cr"] for d in ЧЕТЫРЕ], [11350, 7000, 0, 400])
    eq("…РП наличными, Барракуда и ЧП — числа сервера", [(по[d]["aside"], по[d]["collected"], по[d]["np"], по[d]["dirty"]) for d in ЧЕТЫРЕ],
       [(серв[d]["aside"], серв[d]["collected"], серв[d]["np_plus"], False) for d in ЧЕТЫРЕ])
    eq("предложение РП наличными страница считает тем же правилом, что сервер: норма минус крипта дня, вчерашний излишек не в счёт",
       ([по[d]["sugR"] for d in ЧЕТЫРЕ], [серв[d]["collected"] for d in ЧЕТЫРЕ]), ([0, 1000, 8000, 1500], [0, 1000, 8000, 1500]))
    eq("шкала РП наличными — до остатка после Барракуды; Барракуды — до остатка после РП наличными",
       [(по[d]["maxR"], по[d]["maxA"]) for d in ЧЕТЫРЕ], [(12725, 25450), (10365, 19730), (8000, 8000), (1500, 1500)])
    eq("набрали свою сумму наличными 1 000: крипта дня та же, ЧП — остаток",
       [по[d]["own"] for d in ЧЕТЫРЕ], [[True, 11350, 1000, 11725], [True, 7000, 1000, 9365], [True, 0, 1000, 7000], [True, 400, 1000, 500]])
    eq("Барракуде почти всё: РП наличными — что осталось, но не больше недостающего до нормы",
       [по[d]["tight"] for d in ЧЕТЫРЕ], [[11350, 24450, 0, 1000], [7000, 19730, 1000, 0], [0, 15000, 1000, 0], [400, 2000, 1000, 0]])
    eq("у «Кассы дня» две шкалы — Барракуда и РП наличными; шкалы крипты нет", э["dials"], [["cdBarra", "aside"], ["cdRp", "collected"]])
    eq("подсказка вывода: остаток кармана РП записью дня", э["hints"], [
        "На счёте РП криптой 11350 AED Столько крипты нет — можно вывести до 11350 AED",
        "На счёте РП криптой 18750 AED Останется 3750 AED",
        "На счёте РП криптой 18750 AED Останется 17743 AED Комиссия 4 USDT = 14 AED: наша половина 7 — спишется с крипты расходом РП−",
        "На счёте РП криптой 18750 AED Столько крипты нет — с комиссией нужно 18757, есть 18750 AED",
        "На счёте РП криптой 11350 AED"])
    eq("та же подсказка строками карточки на странице «РП+»", э["apHints"], [
        "На счёте РП криптой 11350 AED Столько крипты нет — можно вывести до 11350 AED",
        "На счёте РП криптой 18750 AED Останется 3750 AED",
        "На счёте РП криптой 18750 AED Останется 17743 AED Комиссия 4 USDT 14 AED Наша половина · РП− криптой 7 AED",
        "На счёте РП криптой 18750 AED Столько крипты нет — с комиссией нужно 18757, есть 18750 AED",
        "На счёте РП криптой 11350 AED"])
    eq("сколько в кармане на день — из книги месяца (РП и ЧП); без раскладки по дням — остаток кармана, минус — ноль",
       (э["have"][0], э["have"][1], э["haveNoDays"]), ([11350, 0], [18750, 0], [55, 7, 0]))
    eq("«История РП+»: крипта дня — приход сразу; наличные ждущего дня — «ждёт подтверждения»", э["rows"],
       ["11 | 400 | ждёт подтверждения: 1500 · криптой 400 | ap-good", "10 | 0 | ждёт подтверждения: 8000 | ap-muted",
        "09 | 7000 | ждёт подтверждения: 1000 · криптой 7000 | ap-good", "08 | 11350 | криптой 11350 | ap-good"])
    eq("шапка «РП+»: день с одной перекладкой крипты в наличные в «Дней» не идёт; ждущие наличные и будущий день — тоже",
       э["head"], ["Отложено 19750 AED", "Дней 4 дня", "В среднем 4938 в день"])
    eq("строка дня в «Сейфе»: «РП криптой» — вся крипта дня, и та, что больше нормы; у дня без крипты строки нет",
       э["safeRows"], ["РП криптой · 11350 AED", "РП криптой · 7000 AED", "", "РП криптой · 400 AED"])
    eq("«История» распределения: «криптой» — крипта дня из записи журнала (подтверждение и возврат); у записи до 12 дек — вписанное тогда; нет крипты — слова нет",
       э["hist"], ["за 2026-12-08 · Барракуда 12725 · РП+ 0 · криптой 11350 · ЧП 12725 · Старший",
                   "за 2026-12-08 · Барракуда 12725 · РП+ 0 · криптой 11350 · ЧП 12725 · Старший",
                   "за 2026-12-05 · Барракуда 100 · РП+ 50 · криптой 30 · ЧП 20 · Старший",
                   "за 2026-12-10 · Барракуда 8000 · РП+ 8000 · ЧП 0 · Старший"])
    eq("всплывающее после подтверждения называет крипту дня рядом с наличными РП+",
       src.count("""РП+ ${fbFmt(nb.collected)}${\n    nb.cr_in ? ' + криптой ' + fbFmt(nb.cr_in) : ''}"""), 1)
    # прежних слов и полей на странице нет
    eq("страница не шлёт и не правит «РП+ криптой»: поле осталось только в чтении прежней истории",
       (src.count("collected_cr"), src.count("field: 'collected_cr'"), src.count("cdCrypto'"), src.count("fbCrFree")), (2, 0, 0, 0))
    eq("прежних «свободной крипты» и пределов дня на странице нет",
       [k for k in ("free_days", "cr_max", "cr_sug", "cr_left", "free_fact", "Свободная крипта", "Свободной крипты", "из свободной") if k in src], [])
    eq("«на следующие дни» страница ничего не откладывает: ни строки, ни чисел о закрытой норме и переносе",
       [k for k in ("cdCrCarry", "Крипта на следующие дни", "cr_cover", "cr_carry") if k in src], [])


# ── порчи ───────────────────────────────────────────────────────────────────
def _подмена(mod, имя, a, b):
    """Функция модуля с одной испорченной строкой; возвращает прежнюю."""
    import inspect
    было = getattr(mod, имя)
    src = inspect.getsource(было)
    assert src.count(a) == 1, (имя, a, src.count(a))
    exec(compile(src.replace(a, b), имя + "_mut", "exec"), mod.__dict__)
    return было


ПОРЧИ = (
    ("крипта дня ждёт подтверждения дня (как до 12 дек)", fr, "build",
     "cr_in = calc._n(cr_days.get(d)) if cr_on else 0.0", 'cr_in = calc._n(cr_days.get(d)) if cr_on and m.get("ok") else 0.0'),
    ("крипта до начала учёта числится за РП", cb, "state", "заказы = await orders_by_day(sd)", 'заказы = await orders_by_day("2026-12-01")'),
    ("наличными предлагается вся норма — крипта не в счёт", fr, "build",
     'math.ceil(max(0.0, calc._n(budget["norm"]) - cr_in) - 1e-9)', 'math.ceil(max(0.0, calc._n(budget["norm"])) - 1e-9)'),
    ("наличными предлагается больше, чем осталось после Барракуды", fr, "build",
     "max(0.0, base - calc._n(aside))))", "base))"),
    ("вчерашняя крипта сверх нормы идёт в зачёт нормы сегодня (перенос)", fr, "build",
     'math.ceil(max(0.0, calc._n(budget["norm"]) - cr_in) - 1e-9)',
     'math.ceil(max(0.0, calc._n(budget["norm"]) - cr_in - (max(0.0, calc._n(rows[-1]["cr_in"]) - calc._n(budget["norm"])) if rows else 0.0)) - 1e-9)'),
    ("в РП+ дня идёт не вся крипта дня, а только до нормы", fr, "build",
     "cr_in = calc._n(cr_days.get(d)) if cr_on else 0.0", 'cr_in = min(calc._n(cr_days.get(d)), calc._n(budget["norm"])) if cr_on else 0.0'),
    ("без нормы наличные в РП+ всё равно «предлагаются»", fr, "build", 'if past and base > 0 and budget["norm"]:', "if past and base > 0:"),
    ("перевод крипты в ЧП уменьшает «РП криптой» дня", fr, "build",
     "cr_in = calc._n(cr_days.get(d)) if cr_on else 0.0",
     'cr_in = (calc._n(cr_days.get(d)) - sum(calc._n(x.get("amount")) for x in en["mv"] if x.get("pay") == "crypto" and x.get("from") == "rp")) if cr_on else 0.0'),
    ("сегодняшняя крипта в РП+ не идёт — ждёт конца дня", fr, "build", "cr_on = bool(sd) and d >= sd and not before", "cr_on = bool(sd) and d >= sd and d < today and not before"),
    ("крипта карманов на начало месяца — ноль", fr, "build",
     'opening["opening"]["rp_cr_open"] = crypto_book.rp_before(cb["by_day"], days[0])', 'opening["opening"]["rp_cr_open"] = 0.0'),
    ("из кармана берут больше, чем в нём есть", fr, "_cr_spend_check", "if amount > have + crypto_book.EPS:", "if False:"),
    ("проверка смотрит остаток на сегодня, а не на день записи", fr, "_cr_spend_check",
     'crypto_book.rp_min_from(st["np_by_day" if pocket == "np" else "by_day"], day)', 'sum(st["np_by_day" if pocket == "np" else "by_day"].values())'),
    ("остаток дня записи не считает дни после него", cb, "rp_min_from", "мин = бег if мин is None else min(мин, бег)", "мин = бег if мин is None else мин"),
    ("остаток дня записи берёт только конец периода", cb, "rp_min_from", "мин = бег if мин is None else min(мин, бег)", "мин = бег"),
    ("force снимает отказ «крипты нет»", fr, "handle_entry_add", "            if отказ:\n                return _json(отказ, 409)\n            doc[\"pay\"] = \"crypto\"",
     "            if отказ and not force:\n                return _json(отказ, 409)\n            doc[\"pay\"] = \"crypto\""),
    ("вывод в наличные проверяется без нашей половины комиссии", fr, "handle_entry_add",
     "отказ = await _cr_spend_check(day, round(amount + наша, 2))", "отказ = await _cr_spend_check(day, amount)"),
    ("наша половина комиссии — вся комиссия", fr, "handle_entry_add", "наша = round(fee * crypto_book.FEE_OURS, 2)", "наша = fee"),
    ("комиссия вывода не пишется расходом РП−", fr, "handle_entry_add", "        if комиссия:\n            await db.fin_entry_add(комиссия)", "        if False:\n            await db.fin_entry_add(комиссия)"),
    ("расход криптой до начала учёта принимается", fr, "handle_entry_add", 'if book != "rp" or deposit or src or pay_way == "crypto":', 'if book != "rp" or deposit or src:'),
    ("незнакомое «чем платили» принимается", fr, "handle_entry_add", "if pay_way not in PAY_WAYS:", "if False:"),
    ("вывод убран, а его комиссия осталась", fr, "handle_entry_del", 'if old.get("fee_entry"):', "if False:"),
    ("расход криптой не уходит из кармана РП", cb, "_deltas", 'итог["exp"] += v; put(рп, day, -v)', 'итог["exp"] += v'),
    ("вывод в наличные не уходит из кармана РП", cb, "_deltas", 'итог["wd"] += a; put(рп, day, -a)', 'итог["wd"] += a'),
    ("вывод крипты — новый приход фонда, а не перекладка", fr, "build",
     'cr_cash = sum(calc._n(x.get("amount")) for x in en["in"] if x.get("src") == "crypto")', "cr_cash = 0.0"),
    ("«РП+ криптой» прежней страницы пишется в день", fr, "handle_day_ok",
     'await db.fin_day_set(day, {"aside": aside, "collected": collected,', 'await db.fin_day_set(day, {"aside": aside, "collected": collected, "collected_cr": _num(body.get("collected_cr")) or 0,'),
    ("поле «РП+ криптой» дню можно вписать", fr, "handle_day_set", 'if field not in DAY_FIELDS and field != "note":', 'if field not in DAY_FIELDS + ("collected_cr",) and field != "note":'),
    ("в журнал распределения не идёт крипта дня", fr, "handle_day_ok", 'cr_in=row.get("cr_in"), np_plus=row.get("np_plus")', 'np_plus=row.get("np_plus")'),
    ("в запись о возврате дня к распределению крипта дня не идёт", fr, "handle_day_undo",
     '"cr_in": row.get("cr_in"), "np_plus": row.get("np_plus")', '"np_plus": row.get("np_plus")'),
    ("подтверждение дня кладёт в РП наличными и крипту дня", fr, "handle_day_ok",
     'await db.fin_day_set(day, {"aside": aside, "collected": collected,', 'await db.fin_day_set(day, {"aside": aside, "collected": collected + 8000,'),
    ("книга месяца отдаёт «можно взять» по остатку на сегодня", fr, "build",
     '"rp_days": {d: max(0.0, crypto_book.rp_min_from(cb["by_day"], d))', '"rp_days": {d: max(0.0, cb["rp"])'),
)


async def поломки():
    """Сценарий обязан ловить испорченное правило — иначе его «всё сошлось» ничего не стоит."""
    print("── Л. Сценарий ловит испорченное правило ─────────────────────────")
    for имя, mod, функция, a, b in ПОРЧИ:
        было = _подмена(mod, функция, a, b)
        до = len(FAIL)
        ТИХО[0] = True
        try:
            try:
                await сценарий()
            except Exception as e:                       # noqa: BLE001 — упавший сценарий тоже «пойман»
                FAIL.append(f"сценарий упал: {type(e).__name__}: {e}")
            поймано = len(FAIL) - до
        finally:
            del FAIL[до:]
            ТИХО[0] = False
            setattr(mod, функция, было)
        eq(f"пойман ({поймано}): {имя}", поймано > 0, True)
    до = len(FAIL); ТИХО[0] = True
    try:
        await сценарий()
        чисто = len(FAIL) - до
    finally:
        del FAIL[до:]; ТИХО[0] = False
    eq("после возврата правил сценарий снова чистый", чисто, 0)


ПОРЧИ_СТРАНИЦЫ = (
    ("«Касса дня» срезает крипту дня по норму",
     r"""const cr = Math.max(0, n(d.cr_in));""", r"""const cr = Math.min(norm, Math.max(0, n(d.cr_in)));"""),
    ("«Касса дня» читает прежнее число «закрыто криптой», которого у дня больше нет",
     r"""const cr = Math.max(0, n(d.cr_in));""", r"""const cr = Math.max(0, n(d.cr_cover));"""),
    ("РП наличными предлагается всей нормой, без крипты дня",
     r"""Math.max(0, Math.min(Math.ceil(Math.max(0, norm - cr) - 1e-9), Math.max(0, base - aside))) : 0;""",
     r"""Math.max(0, Math.min(Math.ceil(norm - 1e-9), Math.max(0, base - aside))) : 0;"""),
    ("РП наличными предлагается больше остатка после Барракуды",
     r"""Math.max(0, Math.min(Math.ceil(Math.max(0, norm - cr) - 1e-9), Math.max(0, base - aside))) : 0;""",
     r"""Math.max(0, Math.min(Math.ceil(Math.max(0, norm - cr) - 1e-9), base)) : 0;"""),
    ("крипта дня вычитается из ЧП",
     r"""np: dirty ? (d.before ? 0 : base - aside - collected) : n(d.np_plus)""", r"""np: dirty ? (d.before ? 0 : base - aside - collected - cr) : n(d.np_plus)"""),
    ("шкала РП наличными — до всей выручки",
     r"""else{ max = P.base - P.aside; sug = P.sugR; now = P.collected; }""", r"""else{ max = P.base; sug = P.sugR; now = P.collected; }"""),
    ("шкала Барракуды — до всей выручки",
     r"""max = P.base - (P.rpOwn ? P.collected : P.need); sug = P.sugA;""", r"""max = P.base; sug = P.sugA;"""),
    ("предел шкалы Барракуды считает норму без крипты дня",
     r"""Math.min(base, Math.ceil(Math.max(0, norm - cr) - 1e-9)) : 0;""", r"""Math.min(base, Math.ceil(norm - 1e-9)) : 0;"""),
    ("карман ЧП на день читается из кармана РП",
     r"""v = ((np ? c.np_days : c.rp_days) || {})[day];""", r"""v = (c.rp_days || {})[day];"""),
    ("минус в кармане показан минусом",
     r"""return Math.max(0, +(v != null ? v : np ? c.np : c.rp) || 0);""", r"""return +(v != null ? v : np ? c.np : c.rp) || 0;"""),
    ("подсказка вывода — остаток кармана на сегодня, а не записью дня",
     r"""const have = fbCrHave(c, day), r2 = v => Math.round(v * 100) / 100;
  const есть =""", r"""const have = Math.max(0, +c.rp || 0), r2 = v => Math.round(v * 100) / 100;
  const есть ="""),
    ("…и в карточке «РП+»",
     r"""const have = fbCrHave(c, day), r2 = v => Math.round(v * 100) / 100;
  let out = row(""", r"""const have = Math.max(0, +c.rp || 0), r2 = v => Math.round(v * 100) / 100;
  let out = row("""),
    ("подсказка считает нашей всю комиссию",
     r"""наша = r2(fee / 2), надо = r2(amount + наша);
  if(надо > have + 0.005) return `${есть}""", r"""наша = r2(fee), надо = r2(amount + наша);
  if(надо > have + 0.005) return `${есть}"""),
    ("…и в карточке «РП+»",
     r"""наша = r2(fee / 2), надо = r2(amount + наша);
  // числа в строке-отказе""", r"""наша = r2(fee), надо = r2(amount + наша);
  // числа в строке-отказе"""),
    ("карточка «РП+» не говорит «столько крипты нет»",
     r"""if(надо > have + 0.005) return out + `<p class="ap-pad ap-note ap-bad" role="status">Столько""",
     r"""if(false) return out + `<p class="ap-pad ap-note ap-bad" role="status">Столько"""),
    ("подсказка не говорит «столько крипты нет»",
     r"""if(надо > have + 0.005) return `${есть}<br><span class="dn">Столько""", r"""if(false) return `${есть}<br><span class="dn">Столько"""),
    ("в «Истории РП+» крипта дня ждёт подтверждения дня",
     r"""const col = d.ok ? (d.collected || 0) : 0, cr = d.cr_in || 0,""", r"""const col = d.ok ? (d.collected || 0) : 0, cr = d.ok ? (d.cr_in || 0) : 0,"""),
    ("в «Истории РП+» наличные ждущего дня не подписаны",
     r"""const parts = [], ждёт = !d.ok && d.collected;""", r"""const parts = [], ждёт = false;"""),
    ("день с одной перекладкой крипты в наличные считается днём прихода в шапке «РП+»",
     r"""+ (d.cr_in || 0) + (d.extra_rp || 0) - (d.cr_cash || 0)) > 0.005).length;""", r"""+ (d.cr_in || 0) + (d.extra_rp || 0)) > 0).length;"""),
    ("наличные ждущего дня считаются днём прихода в шапке «РП+»",
     r"""filter(d => !d.future && ((d.ok ? (d.collected || 0) : 0) + (d.cr_in || 0) + (d.extra_rp || 0) - (d.cr_cash || 0)) > 0.005).length;""",
     r"""filter(d => !d.future && ((d.collected || 0) + (d.cr_in || 0) + (d.extra_rp || 0) - (d.cr_cash || 0)) > 0.005).length;"""),
    ("крипта дня в шапке «РП+» ждёт подтверждения дня",
     r"""((d.ok ? (d.collected || 0) : 0) + (d.cr_in || 0) + (d.extra_rp || 0) - (d.cr_cash || 0)) > 0.005).length;""",
     r"""((d.ok ? (d.collected || 0) + (d.cr_in || 0) : 0) + (d.extra_rp || 0) - (d.cr_cash || 0)) > 0.005).length;"""),
    ("строка дня в «Сейфе» срезает крипту дня по норму",
     r"""<p class="sf-day-crypto" data-sf="crypto">РП криптой · ${fbFmt(d.cr_in)} AED</p>""",
     r"""<p class="sf-day-crypto" data-sf="crypto">РП криптой · ${fbFmt(Math.min(d.cr_in, d.norm || 0))} AED</p>"""),
    ("строки «РП криптой» у дня в «Сейфе» нет",
     r"""${d.cr_in ? `<p class="sf-day-crypto" data-sf="crypto">""", r"""${false ? `<p class="sf-day-crypto" data-sf="crypto">"""),
    ("в «Истории» распределения крипта дня не читается",
     r"""const cr = +(e.cr_in != null ? e.cr_in : e.collected_cr) || 0;""", r"""const cr = +(e.collected_cr != null ? e.collected_cr : 0) || 0;"""),
    ("в «Истории» распределения у записей до 12 дек крипты нет",
     r"""const cr = +(e.cr_in != null ? e.cr_in : e.collected_cr) || 0;""", r"""const cr = +(e.cr_in != null ? e.cr_in : 0) || 0;"""),
    ("в «Истории» распределения «криптой» стоит и без крипты",
     r"""cr ? `криптой ${money(cr)}` : '', e.np_plus != null""", r"""`криптой ${money(cr)}`, e.np_plus != null"""),
    ("всплывающее после подтверждения крипту дня не называет",
     r"""nb.cr_in ? ' + криптой ' + fbFmt(nb.cr_in) : ''} · ЧП""", r"""''} · ЧП"""),
    ("у «Кассы дня» осталась третья шкала",
     r"""const CDY_DIALS = [['cdBarra', 'aside'], ['cdRp', 'collected']];""", r"""const CDY_DIALS = [['cdBarra', 'aside'], ['cdRp', 'collected'], ['cdCrypto', 'collected_cr']];"""),
)


def поломки_страницы(снимок):
    """То же для страницы: испорченное правило её кода пункты раздела К обязаны поймать."""
    print("── М. Пункты страницы ловят испорченное правило её кода ──────────")
    чистая = open(СТРАНИЦА, encoding="utf-8").read()
    for имя, a, b in ПОРЧИ_СТРАНИЦЫ:
        if чистая.count(a) != 1:
            eq(f"образец порчи встречается на странице один раз: {имя}", чистая.count(a), 1)
            continue
        до = len(FAIL)
        ТИХО[0] = True
        try:
            страница(снимок, чистая.replace(a, b))
            поймано = len(FAIL) - до
        finally:
            del FAIL[до:]
            ТИХО[0] = False
        eq(f"пойман ({поймано}): {имя}", поймано > 0, True)


async def main():
    снимок = await сценарий()
    страница(снимок)
    if not FAIL:
        await поломки()
        поломки_страницы(снимок)
    else:
        print("── Л. порчи не гонялись: сценарий не прошёл ──")
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
