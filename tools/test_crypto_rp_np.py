"""Крипта из РП в ЧП — переводом; у ЧП свой карман на кошельке.

Владелец, 12 дек 2026, в ответ на «кошелёк — второй карман РП, и больше ничей;
крипту не распределяем, распределяем только наличные»: «ну тогда надо добавить
возможность забирать крипту из рп в чп тоже / то есть сделать такой вид
перевода».

До этого крипта жила только у РП: «Перевод» двигал наличные стопки сейфа
(Барракуда, РП, ЧП), забрать из ЧП можно было только наличными, а кошелёк
делился на «крипта-счёт РП» и «свободную, к распределению».

Что проверяется.

  А. Сервер — настоящие ручки книги на базе в памяти:
     • перевод «криптой» РП → ЧП: из кармана РП ушло, в карман ЧП пришло;
       наличные стопки, сейф и суммы наличных переводов не тронуты; запись
       отменяется — карманы как были;
     • перевод — движение карманов, а не раскладка дня: «РП криптой» дня (вся
       крипта дня, больше она нормы или нет) и предложение наличных в РП+ он
       не меняет — ни у своего дня, ни у следующих; предел перевода — остаток
       кармана РП;
     • отказы без следа: больше, чем в кармане этим днём и каждым следующим
       (409 no_crypto {have, pocket}, force не снимает; «Выдать» из ЧП
       криптой с force с 16 дек 2026 принимается), крипта в Барракуду
       и из неё, счёт сам в себя, до начала учёта, незнакомое «чем», сумма
       не та, без входа;
     • обратно ЧП → РП: крипта возвращается в карман РП, в РП+ дня не идёт и
       наличных дню не убавляет;
     • «Выдать» из ЧП криптой — из кармана ЧП, наличные ЧП не тронуты;
       наличная выплата крипту не трогает;
     • отмена перевода — только пока крипта лежит там, куда её перевели
       (409 cr_spent {have, pocket}), в обе стороны;
     • на кошельке = РП + ЧП; с отчётом держателя «потрачено после отчёта»
       считает забранное из ЧП, а переводы между карманами — нет;
     • следующий месяц открывается обоими карманами;
     • перевод наличных — как раньше (409 not_enough, force).
  Б. Страница — настоящие функции из owner/index.html в node на ответах
     сервера из пункта А, с нажатиями и вводом: «Перевод» («Наличными |
     Криптой», счета-карманы, запрос, итог, отмена, слова отказов, история),
     «ЧП» (строка крипты, «Выдать» — «Чем», запрос, итог, отмена, отказ),
     раскладка дня (крипта между карманами в сейф не ложится).
  В. Обратно: тела запросов, собранные страницей, принимает настоящий сервер.
  Г. Нарочно испорченные правила сервера сценарий обязан ловить; испорченные
     правила кода страницы — пункты раздела Б.

Правило «крипта по заказам — сразу за РП, вся — РП+ своего дня» (владелец,
12 дек 2026: «каждый день ВСЯ крипта которая у нас естть идет на рп / не важно
юольше это еждгнвного рп + илм нет / если меньше - докидываем наличкой / но не
копим крипту в общем») — tools/test_crypto_orders_pool.py;
случайные цепочки по тем же ручкам — tools/test_finance_fuzz.py.

    python3 tools/test_crypto_rp_np.py
    AMBAR_PAGE=путь/к/другой/owner/index.html — та же проверка на другой странице
"""
import asyncio, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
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
import wallet_routes as wr, wallet_check as wc                        # noqa: E402
import test_fin_done_flow as DF                                       # noqa: E402 — обвязка страницы: DOM, оболочки, сеть

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
МЕС, СЕГОДНЯ = "2026-12", "2026-12-11"
Д7, Д8, Д9, Д10, Д11 = (f"2026-12-{n:02d}" for n in (7, 8, 9, 10, 11))
ЧЕТЫРЕ = (Д8, Д9, Д10, Д11)
НОРМА = 8000
НАЛ0 = (0.0, 5000.0, 500.0, 5500.0)                      # наличные сейфа до первой записи: Барракуда, РП, ЧП, всего
ENTRY = "/api/owner/finance/book/entry"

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
ПИСЬМА = []                                              # что ушло бы владельцам о записи задним числом
async def _письмо(day, by, title, text=""): ПИСЬМА.append((day, title))
backdate.notify = _письмо
async def _курс(): return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.67}]}
rates.get_rates = _курс
wr._rate = lambda: 3.5                                   # наш курс USDT — постоянный, как в бою
wr.TRON_RECEIVE_ADDRESS = "TTestWallet00000000000000000000001"
async def _old(): return []
wr.old_addresses = _old
async def _bal(a): return {"usdt": 0, "trx": 0, "unknown": False}
async def _tr(a, limit=200, pages=6, min_ts=0): return []
tron.get_balance, tron.get_transfers = _bal, _tr
async def _собрано(day, *a, **k): return [], []          # замок сбора — не об этом тест
fr._cash_wait = _собрано


def utc(день, час=12):
    return datetime.strptime(день, "%Y-%m-%d").replace(hour=час, tzinfo=timezone.utc)

def n2(v):
    return round(float(v or 0), 2)

def крипта(d):
    """«РП криптой» дня — вся крипта дня по заказам."""
    return n2(d.get("cr_in"))

ПРИШЛО = [11350.0, 7000.0, 0.0, 400.0]      # крипта 8, 9, 10 и 11 декабря
НАЛИЧНЫМИ = [0, 1000, 8000, 1500]           # что предложено в РП+ наличными: норма 8 000 минус крипта дня, не больше остатка после Барракуды

def копия(x):
    return json.loads(json.dumps(x, default=str))


async def база(имя):
    """Чистая база: учёт с 8 декабря, норма 8 000, крипта по заказам 11 350 / 7 000 / — / 400."""
    fr._biz_day = lambda *a, **k: СЕГОДНЯ
    db._db = AsyncMongoMockClient()[имя]
    await db.setting_set(cb.KEY, {"start_ts": int(utc("2026-11-01").timestamp() * 1000), "open_aed": 0, "rate": 3.5})
    await fin_start.set_day(Д8, "тест")
    # наличные в сейфе с начала учёта: чего на счету нет, с 27 дек 2026 не взять («никаких минусов»)
    await db.fin_month_set(МЕС, {"norm": НОРМА, "rp_open": 5000, "np_open": 500})
    for i, (день, сумма, способ) in enumerate(((Д7, 6000, "cash"), (Д7, 5000, "crypto"), (Д8, 20000, "cash"), (Д8, 11350, "crypto"),
                                              (Д9, 18000, "cash"), (Д9, 7000, "crypto"), (Д10, 16000, "cash"),
                                              (Д11, 3000, "cash"), (Д11, 400, "crypto"))):
        await db._db.orders.insert_one({"order_id": f"T{i}", "timestamp": f"{день}T10:{i:02d}:00", "status": "delivered", "total": сумма,
                                        "tip": 0, "office_id": "jvc", "payment_method": способ, **({"paid": True} if способ == "crypto" else {})})


async def сценарий():
    """Серверный сценарий на чистой базе. Отдаёт ответы сервера — на них исполняется страница."""
    await база("ambar_crypto_rp_np")
    del ПИСЬМА[:]
    Ф = {"today": СЕГОДНЯ, "month": МЕС}
    app = web.Application(); fr.setup(app)
    async with TestClient(TestServer(app)) as cl:
        H = {"Authorization": "tma 1"}
        async def зови(метод, b, вход=True):
            r = await cl.request(метод, ENTRY, json=b, headers=H if вход else {}); return r.status, await r.json()
        async def post(b, **k):
            return await зови("POST", b, **k)
        async def убрать(eid):
            return await зови("DELETE", {"id": eid, "as": "Старший"})
        async def книга(мес=МЕС):
            b = await fr.build(мес)
            return b, {r["day"]: r for r in b["days"]}, b["safe"]
        async def карманы():
            s = await cb.state()
            return (s["rp"], s["np"], s["book"])
        def наличные(sf):
            return tuple(n2(sf[k]) for k in ("b", "rp", "np", "total"))
        def перевод(день, сумма, откуда="rp", куда="np", **ещё):
            return {"day": день, "book": "mv", "amount": сумма, "from": откуда, "to": куда, "pay": "crypto", "as": "Старший", **ещё}
        async def записей():
            return len(await db.fin_entries_get(Д7, Д11))

        раздел("── А. Перевод криптой РП → ЧП ────────────────────────────────────")
        b, дни, sf = await книга()
        Ф["book0"] = копия(b)
        eq("до переводов: крипта вся в кармане РП, в ЧП пусто", (await карманы(), n2(sf["rp_cr"]), n2(sf["np_cr"])), ((18750.0, 0.0, 18750.0), 18750.0, 0.0))
        eq("«РП криптой» дней — вся крипта дня: 11 350 / 7 000 / — / 400", [крипта(дни[d]) for d in ЧЕТЫРЕ], ПРИШЛО)
        eq("наличными в РП+ предложено 0 / 1 000 / 8 000 / 1 500", [дни[d]["collected"] for d in ЧЕТЫРЕ], НАЛИЧНЫМИ)
        st, r = await post(перевод(Д11, 2000, comment="в прибыль"))
        eq("перевод 2 000 криптой РП → ЧП — принят", (st, r.get("ok"), bool(r.get("id"))), (200, True, True))
        Ф["mv"] = копия(r); т0 = r.get("id")
        sf = r["book"]["safe"]; дни = {x["day"]: x for x in r["book"]["days"]}
        s = await cb.state()
        eq("книга крипты: из кармана РП ушло, в карман ЧП пришло, на кошельке столько же",
           (s["rp"], s["np"], s["book"], s["to_np"], s["to_rp"], s["np_out"], s["by_day"][Д11], s["np_by_day"]), (16750.0, 2000.0, 18750.0, 2000.0, 0.0, 0.0, -1600.0, {Д11: 2000.0}))
        eq("книга месяца: карманы и «всего у счёта»", (n2(sf["rp_cr"]), n2(sf["np_cr"]), n2(sf["rp_all"]), n2(sf["np_all"]), n2(sf["cr_to_np"]), n2(sf["cr_to_rp"])),
           (16750.0, 2000.0, 21750.0, 2500.0, 2000.0, 0.0))
        eq("наличные стопки и сейф не тронуты; в суммах наличных переводов его нет",
           (наличные(sf), [n2(sf[k]) for k in ("mv_rp_out", "mv_rp_in", "mv_np_in", "mv_np_out")]), (НАЛ0, [0.0, 0.0, 0.0, 0.0]))
        запись = (дни[Д11].get("moves") or [{}])[0]
        eq("строка перевода в дне: откуда, куда, чем", (len(дни[Д11]["moves"]), запись.get("from"), запись.get("to"), запись.get("pay"), запись.get("amount"), запись.get("comment")),
           (1, "rp", "np", "crypto", 2000, "в прибыль"))
        eq("день: ушло криптой в ЧП 2 000; наличных переводов нет; карманы на конец дня",
           (n2(дни[Д11]["cr_to_np"]), n2(дни[Д11]["mv_rp_out"]), n2(дни[Д11]["mv_np_in"]), n2(дни[Д11]["stack_rp_cr"]), n2(дни[Д11]["stack_np_cr"])), (2000.0, 0.0, 0.0, 16750.0, 2000.0))
        eq("«РП криптой» сегодняшнего дня — те же 400, наличными предложено то же", (крипта(дни[Д11]), дни[Д11]["collected"]), (400.0, 1500))
        eq("сколько можно взять записью дня: РП 11 350 / 16 750 / 16 750 / 16 750, ЧП 0 / 0 / 0 / 2 000",
           (r["book"]["crypto"]["rp_days"], r["book"]["crypto"]["np_days"], r["book"]["crypto"]["rp"], r["book"]["crypto"]["np"]),
           ({Д8: 11350.0, Д9: 16750.0, Д10: 16750.0, Д11: 16750.0}, {Д8: 0.0, Д9: 0.0, Д10: 0.0, Д11: 2000.0}, 16750.0, 2000.0))
        eq("владельцам о записи — «перевод РП → ЧП криптой»", ПИСЬМА[-1:], [(Д11, "финансы: перевод РП → ЧП криптой")])
        st, r = await убрать(т0)
        Ф["mv_del"] = копия(r)
        eq("перевод отменён — карманы как были", (st, await карманы(), n2(r["book"]["safe"]["np_cr"]), await записей()), (200, (18750.0, 0.0, 18750.0), 0.0, 0))

        раздел("── Б. Перевод — движение карманов, раскладку дня не меняет ───────")
        st, r = await post(перевод(Д11, 2000, comment="в прибыль")); т1 = r.get("id")
        st, r = await post(перевод(Д8, 3000)); т2 = r.get("id")
        b, дни, sf = await книга()
        eq("8-м числом 3 000 в ЧП — принят; карманы 13 750 и 5 000", (st, await карманы()), (200, (13750.0, 5000.0, 18750.0)))
        eq("«РП криптой» 8-го — те же 11 350; в ЧП 8-м числом ушло 3 000", (крипта(дни[Д8]), n2(дни[Д8]["cr_to_np"])), (11350.0, 3000.0))
        eq("«РП криптой» остальных дней — та же", [крипта(дни[d]) for d in (Д9, Д10, Д11)], ПРИШЛО[1:])
        eq("наличными дням предложено то же: 0 / 1 000 / 8 000 / 1 500", [дни[d]["collected"] for d in ЧЕТЫРЕ], НАЛИЧНЫМИ)
        eq("карманы по дням: РП 8 350 / 15 350 / 15 350 / 13 750, ЧП 3 000 / 3 000 / 3 000 / 5 000",
           ([n2(дни[d]["stack_rp_cr"]) for d in ЧЕТЫРЕ], [n2(дни[d]["stack_np_cr"]) for d in ЧЕТЫРЕ]), ([8350.0, 15350.0, 15350.0, 13750.0], [3000.0, 3000.0, 3000.0, 5000.0]))
        st, r = await post(перевод(Д8, 1000)); т3 = r.get("id")
        b, дни, sf = await книга()
        eq("ещё 1 000 8-м числом — в ЧП ушло 4 000, больше, чем крипты сверх нормы дня (3 350): принят, «РП криптой» 8-го та же",
           (st, крипта(дни[Д8]), n2(дни[Д8]["cr_to_np"])), (200, 11350.0, 4000.0))
        eq("наличными дням предложено то же, 8-му — по-прежнему ноль", ([крипта(дни[d]) for d in ЧЕТЫРЕ], [дни[d]["collected"] for d in ЧЕТЫРЕ]), (ПРИШЛО, НАЛИЧНЫМИ))
        eq("карманы 12 750 и 6 000; можно взять записью дня: РП 7 350 / 12 750…, ЧП 4 000 / 4 000 / 4 000 / 6 000",
           (await карманы(), b["crypto"]["rp_days"], b["crypto"]["np_days"]),
           ((12750.0, 6000.0, 18750.0), {Д8: 7350.0, Д9: 12750.0, Д10: 12750.0, Д11: 12750.0}, {Д8: 4000.0, Д9: 4000.0, Д10: 4000.0, Д11: 6000.0}))
        eq("наличные по-прежнему не тронуты", наличные(sf), НАЛ0)
        Ф["book_np"] = копия(b)

        раздел("── В. Отказы — без следа ─────────────────────────────────────────")
        было = await записей()
        st, r = await post(перевод(Д8, 7351))
        eq("8-м числом 7 351 — отказ: в кармане РП на конец 8-го 7 350", (st, r.get("error"), r.get("have"), r.get("pocket")), (409, "no_crypto", 7350.0, "rp"))
        st, r = await post(перевод(Д8, 7351, force=True))
        eq("force этого не снимает", (st, r.get("error")), (409, "no_crypto"))
        st, r = await post(перевод(Д9, 12751))
        eq("9-м числом 12 751 — отказ: на конец 9-го было 14 350, но сегодня осталось 12 750", (st, r.get("error"), r.get("have"), r.get("pocket")), (409, "no_crypto", 12750.0, "rp"))
        st, r = await post(перевод(Д11, 12751)); Ф["err_rp"] = копия(r)
        eq("сегодня 12 751 — отказ: есть 12 750", (st, r.get("error"), r.get("have")), (409, "no_crypto", 12750.0))
        st, r = await post(перевод(Д9, 4001, "np", "rp")); Ф["err_np"] = копия(r)
        eq("из ЧП в РП 9-м числом 4 001 — отказ: в кармане ЧП 4 000", (st, r.get("error"), r.get("have"), r.get("pocket")), (409, "no_crypto", 4000.0, "np"))
        for имя, тело, ждём in (
            ("крипта в Барракуду", перевод(Д11, 100, "rp", "b"), (400, "bad_move")),
            ("крипта из Барракуды", перевод(Д11, 100, "b", "np"), (400, "bad_move")),
            ("счёт сам в себя", перевод(Д11, 100, "rp", "rp"), (400, "bad_move")),
            ("счёта нет", перевод(Д11, 100, "rp", "xx"), (400, "bad_move")),
            ("до начала учёта", перевод(Д7, 100), (409, "before_start")),
            ("незнакомое «чем»", {**перевод(Д11, 100), "pay": "usdt"}, (400, "bad_pay")),
            ("сумма ноль", перевод(Д11, 0), (400, "bad_amount")),
            ("сумма в минус", перевод(Д11, -5), (400, "bad_amount")),
        ):
            st, r = await post(тело)
            eq(f"отказ: {имя}", (st, r.get("error")), ждём)
        st, r = await post(перевод(Д11, 100), вход=False)
        eq("без входа — 401", st, 401)
        st, r = await post({"day": Д11, "book": "np", "amount": 6001, "pay": "crypto", "who": "Владелец", "comment": "себе", "as": "Старший"}); Ф["err_np_take"] = копия(r)
        eq("забрать из ЧП криптой 6 001 — отказ: в кармане ЧП 6 000", (st, r.get("error"), r.get("have"), r.get("pocket")), (409, "no_crypto", 6000.0, "np"))
        st, r = await post({"day": Д8, "book": "np", "amount": 4001, "pay": "crypto", "who": "Владелец", "comment": "себе", "as": "Старший"})
        eq("забрать 8-м числом 4 001 — отказ: на конец 8-го в ЧП 4 000", (st, r.get("error"), r.get("have"), r.get("pocket")), (409, "no_crypto", 4000.0, "np"))
        # С 16 дек 2026 забранное «всё равно» (force) записывается: крипта с кошелька уже ушла.
        st, r = await post({"day": Д8, "book": "np", "amount": 4001, "pay": "crypto", "who": "Владелец", "comment": "себе", "force": True, "as": "Старший"})
        eq("с force — записано, и его можно убрать", ((st, r.get("ok")), (await убрать(r.get("id")))[0]), ((200, True), 200))
        st, r = await post({"day": Д7, "book": "np", "amount": 10, "pay": "crypto", "who": "Владелец", "comment": "себе", "as": "Старший"})
        eq("забрать криптой до начала учёта — 409 before_start", (st, r.get("error")), (409, "before_start"))
        eq("после отказов записей столько же, карманы те же", (await записей() - было, await карманы()), (0, (12750.0, 6000.0, 18750.0)))

        раздел("── Г. «Выдать» из ЧП криптой ─────────────────────────────────────")
        del ПИСЬМА[:]
        st, r = await post({"day": Д11, "book": "np", "amount": 1500, "pay": "crypto", "who": "Владелец", "comment": "себе", "as": "Старший"})
        Ф["np"] = копия(r); з0 = r.get("id")
        sf = r["book"]["safe"]; дни = {x["day"]: x for x in r["book"]["days"]}
        s = await cb.state()
        eq("забрали 1 500 криптой — принято: из кармана ЧП ушло, с кошелька тоже", (st, s["rp"], s["np"], s["book"], s["np_out"], s["out_book"]), (200, 12750.0, 4500.0, 17250.0, 1500.0, 1500.0))
        eq("книга месяца: крипта ЧП 4 500, забрано криптой 1 500; наличные ЧП и сейф не тронуты",
           (n2(sf["np_cr"]), n2(sf["np_cr_out"]), наличные(sf), n2(sf["np_all"])), (4500.0, 1500.0, НАЛ0, 5000.0))
        строка = (дни[Д11].get("payouts") or [{}])[0]
        eq("день: выплата помечена «криптой» и из наличных ЧП не вычтена",
           (строка.get("pay"), строка.get("who"), n2(дни[Д11]["payouts_sum"]), n2(дни[Д11]["payouts_cr_sum"]), n2(дни[Д11]["stack_np"]), n2(дни[Д11]["stack_np_cr"])),
           ("crypto", "Владелец", 1500.0, 1500.0, 500.0, 4500.0))
        eq("владельцам о записи — «выплата из прибыли криптой»", ПИСЬМА[-1:], [(Д11, "финансы: выплата из прибыли криптой")])
        st, r = await убрать(з0); Ф["np_del"] = копия(r)
        eq("запись отменена — крипта вернулась в ЧП", (st, await карманы()), (200, (12750.0, 6000.0, 18750.0)))

        раздел("── Д. Обратно ЧП → РП ────────────────────────────────────────────")
        st, r = await post(перевод(Д11, 500, "np", "rp")); о1 = r.get("id")
        b, дни, sf = await книга(); s = await cb.state()
        eq("из ЧП в РП 500 криптой — принят: карманы 13 250 и 5 500", (st, s["rp"], s["np"], s["book"], s["to_np"], s["to_rp"]), (200, 13250.0, 5500.0, 18750.0, 6000.0, 500.0))
        eq("книга месяца: в РП вернулось криптой 500", (n2(sf["cr_to_rp"]), n2(дни[Д11]["cr_to_rp"]), n2(дни[Д11]["cr_to_np"]), n2(sf["rp_cr"]), n2(sf["np_cr"])), (500.0, 500.0, 2000.0, 13250.0, 5500.0))
        eq("вернувшаяся из ЧП крипта в РП+ дня не идёт: «РП криптой» сегодня — те же 400, наличными то же", (крипта(дни[Д11]), дни[Д11]["collected"]), (400.0, 1500))
        eq("владельцам — «перевод ЧП → РП криптой»", ПИСЬМА[-1:], [(Д11, "финансы: перевод ЧП → РП криптой")])
        st, r = await post({"day": Д11, "book": "np", "amount": 1500, "pay": "crypto", "who": "Владелец", "comment": "себе", "as": "Старший"}); з1 = r.get("id")
        st2, r2 = await post({"day": Д9, "book": "np", "amount": 2000, "pay": "crypto", "who": "Владелец", "comment": "раньше", "as": "Старший"}); з2 = r2.get("id")
        b, дни, sf = await книга()
        eq("забрали из ЧП криптой 1 500 сегодня и 2 000 девятым числом: в ЧП 2 000",
           (st, st2, await карманы(), [n2(дни[d]["stack_np_cr"]) for d in ЧЕТЫРЕ], n2(sf["np_cr_out"])), (200, 200, (13250.0, 2000.0, 15250.0), [4000.0, 2000.0, 2000.0, 2000.0], 3500.0))
        for сила in ({}, {"force": True}):
            st, r = await post({"day": Д11, "book": "np", "amount": 501, "who": "Владелец", "comment": "наличными", "as": "Старший", **сила})
            eq(f"забрать наличными 501{' с force' if сила else ''} — отказ: наличных в ЧП 500, крипта ЧП тут не в счёт",
               (st, r.get("error"), r.get("have"), r.get("from")), (409, "not_enough", 500, "np"))
        st, r = await post({"day": Д11, "book": "np", "amount": 100, "who": "Владелец", "comment": "наличными", "as": "Старший"}); н1 = r.get("id")
        b, дни, sf = await книга()
        eq("забрали 100 наличными: крипта ЧП та же, наличные ЧП −100", (st, n2(sf["np_cr"]), наличные(sf), n2(дни[Д11]["payouts_cr_sum"]), n2(дни[Д11]["payouts_sum"])),
           (200, 2000.0, (0.0, 5000.0, 400.0, 5400.0), 1500.0, 1600.0))
        st, r = await убрать(н1)
        eq("наличную выплату убрали", (st, наличные(r["book"]["safe"])), (200, НАЛ0))

        раздел("── Е. Перевод наличных — как раньше ──────────────────────────────")
        for сила in ({}, {"force": True}):
            st, r = await post({"day": Д11, "book": "mv", "amount": 5001, "from": "rp", "to": "np", "as": "Старший", **сила})
            eq(f"наличными 5 001 из РП в ЧП{' с force' if сила else ''} — отказ: в стопке РП 5 000 (крипта РП тут не в счёт)",
               (st, r.get("error"), r.get("have"), r.get("from")), (409, "not_enough", 5000, "rp"))
        del ПИСЬМА[:]
        st, r = await post({"day": Д11, "book": "mv", "amount": 100, "from": "rp", "to": "np", "as": "Старший"}); н2 = r.get("id")
        sf = r["book"]["safe"]
        eq("100 — принят: наличные РП −100, ЧП +100; карманы крипты те же",
           (st, наличные(sf), n2(sf["mv_rp_out"]), n2(sf["mv_np_in"]), n2(sf["cr_to_np"]), await карманы()), (200, (0.0, 4900.0, 600.0, 5500.0), 100.0, 100.0, 6000.0, (13250.0, 2000.0, 15250.0)))
        eq("владельцам — «перевод РП → ЧП», без «криптой»", ПИСЬМА[-1:], [(Д11, "финансы: перевод РП → ЧП")])
        st, r = await post({"day": Д11, "book": "mv", "amount": 50, "from": "np", "to": "rp", "pay": "cash", "as": "Старший"}); н3 = r.get("id")
        eq("«чем: наличными» словом — тот же наличный перевод", (st, (await db.fin_entry_get(н3) or {}).get("pay") in (None, "", "cash"), наличные(r["book"]["safe"]), await карманы()),
           (200, True, (0.0, 4950.0, 550.0, 5500.0), (13250.0, 2000.0, 15250.0)))
        Ф["book_hist"] = копия(r["book"]); Ф["t1"], Ф["t2"] = т1, т2
        st, r = await убрать(н3); st2, r2 = await убрать(н2)
        eq("наличные переводы убраны: их деньги никто не тратил", (st, st2, наличные(r2["book"]["safe"])), (200, 200, НАЛ0))

        раздел("── Ж. Отмена перевода — пока крипта лежит там, куда её перевели ──")
        st, r = await post({"day": Д11, "book": "rp", "amount": 13000, "pay": "crypto", "comment": "закупка", "as": "Старший"}); р1 = r.get("id")
        eq("расход криптой 13 000 из РП — принят: в кармане РП 250", (st, await карманы()), (200, (250.0, 2000.0, 2250.0)))
        eq("владельцам о расходе — без «криптой» в названии", ПИСЬМА[-1:], [(Д11, "финансы: расход из фонда")])
        st, r = await убрать(о1)
        eq("отменить перевод ЧП → РП 500 нельзя: в РП осталось 250", (st, r.get("error"), r.get("have"), r.get("pocket")), (409, "cr_spent", 250.0, "rp"))
        eq("запись на месте, карманы те же", (bool(await db.fin_entry_get(о1)), await карманы()), (True, (250.0, 2000.0, 2250.0)))
        st, r = await убрать(р1)
        st2, r2 = await убрать(о1)
        eq("расход убрали — перевод отменился: карманы 12 750 и 2 500", (st, st2, await карманы(), n2(r2["book"]["safe"]["cr_to_rp"])), (200, 200, (12750.0, 2500.0, 15250.0), 0.0))
        st, r = await убрать(т2); Ф["err_spent"] = копия(r)
        eq("отменить перевод РП → ЧП 3 000 от 8-го нельзя: 9-го в ЧП оставалось 2 000", (st, r.get("error"), r.get("have"), r.get("pocket")), (409, "cr_spent", 2000.0, "np"))
        st, r = await убрать(з2)
        st2, r2 = await убрать(т2)
        b, дни, sf = await книга(); s = await cb.state()
        eq("выплату 9-го убрали — перевод отменился: карманы 15 750 и 1 500", (st, st2, s["rp"], s["np"], s["book"], s["to_np"], s["np_out"]), (200, 200, 15750.0, 1500.0, 17250.0, 3000.0, 1500.0))
        eq("переводы, выплаты и их отмены раскладку дней не меняли: «РП криптой» и наличные — как до первого перевода",
           ([крипта(дни[d]) for d in ЧЕТЫРЕ], [дни[d]["collected"] for d in ЧЕТЫРЕ]), (ПРИШЛО, НАЛИЧНЫМИ))
        st, r = await post(перевод(Д8, 300, "np", "rp")); о2 = r.get("id")
        b, дни, sf = await книга()
        eq("обратный перевод 8-м числом в РП+ дня не идёт: «РП криптой» 8-го — те же 11 350, наличными ноль",
           (st, крипта(дни[Д8]), дни[Д8]["collected"], n2(дни[Д8]["cr_to_rp"]), await карманы()), (200, 11350.0, 0, 300.0, (16050.0, 1200.0, 17250.0)))
        st, r = await убрать(о2)
        st2, r2 = await убрать("нет-такой")
        eq("его убрали; записи, которой нет, — 404", (st, st2, r2.get("error"), await карманы()), (200, 404, "not_found", (15750.0, 1500.0, 17250.0)))
        st, r = await post({"day": Д8, "book": "mv", "amount": 2000, "from": "rp", "to": "np", "as": "Старший"}); н4 = r.get("id")
        b, дни, sf = await книга()
        eq("наличный перевод 8-м числом крипту не трогает: «РП криптой» 8-го та же, криптой в ЧП 8-м числом — та же 1 000; наличные РП −2 000 и ЧП +2 000",
           (st, крипта(дни[Д8]), n2(дни[Д8]["cr_to_np"]), наличные(sf), await карманы()), (200, 11350.0, 1000.0, (0.0, 3000.0, 2500.0, 5500.0), (15750.0, 1500.0, 17250.0)))
        st, r = await убрать(н4)
        eq("и убирается без оглядки на крипту: в кармане ЧП 8-го всего 1 000", (st, наличные((r.get("book") or {}).get("safe") or {"b": 1, "rp": 1, "np": 1, "total": 1}), await карманы()),
           (200, НАЛ0, (15750.0, 1500.0, 17250.0)))

        раздел("── З. На кошельке = РП + ЧП ──────────────────────────────────────")
        s = await cb.state()
        eq("карманы вместе — то, что пришло по заказам, минус забранное из ЧП", (s["book"], round(s["orders"] - s["np_out"], 2), s["rp"] + s["np"]), (17250.0, 17250.0, 17250.0))
        ОТЧЁТ = {"aed": 20000.0, "ts": int(utc(Д8, 3).timestamp() * 1000), "day": "2026-12-07"}
        async def _rb(for_book=False): return dict(ОТЧЁТ)
        было_rb, wallet_ledger.report_balance = wallet_ledger.report_balance, _rb
        try:
            s = await cb.state()
            eq("с отчётом держателя: потрачено после отчёта — забранные из ЧП 1 500; переводы между карманами с кошелька ничего не уносят",
               (s["src"], s["report"]["spent_after"], s["wallet"], s["diff"]), ("report", 1500.0, 18500.0, 1250.0))
            кошелёк = (await wr._build()).get("book") or {}
            eq("экрану кошелька — оба кармана и разница с тем, что на кошельке",
               (кошелёк.get("rp"), кошелёк.get("np"), кошелёк.get("book"), кошелёк.get("wallet"), кошелёк.get("diff"), "free" in кошелёк), (15750.0, 1500.0, 17250.0, 18500.0, 1250.0, False))
        finally:
            wallet_ledger.report_balance = было_rb
        выданные = wc.units(await db.fin_entries_where({"book": "np", "pay": "crypto"}))
        eq("на «Кошельке» (сверка с отчётом) та же запись названа тем же словом — «Выдали из ЧП»",
           (bool(выданные), set((await wc._names(выданные)).values())), (True, {"Выдали из ЧП"}))

        раздел("── И. Следующий месяц открывается обоими карманами ───────────────")
        bя, _д, sя = await книга("2027-01")
        eq("январь: карман РП 15 750 и карман ЧП 1 500 на начало и на конец; чисел «крипта сверх нормы» в открытии нет",
           (n2(sя["open_rp_cr"]), n2(sя["open_np_cr"]), n2(sя["rp_cr"]), n2(sя["np_cr"]), "cr_carry_open" in bя["opening"], наличные(sя)), (15750.0, 1500.0, 15750.0, 1500.0, False, НАЛ0))
    return Ф


# ── страница ────────────────────────────────────────────────────────────────
ПРЕЖДЕ = DF.УЗЕЛ.split("/*КУСКИ*/")[0]
for _было, _стало in (
    # карточка остатка — с ключом и подписью единицы: видно, какой счёт показан
    ("rpoStat = (l, k, v) => '<i>' + l + ' ' + v + '</i>'",
     "rpoStat = (l, k, v, o) => '<i data-k=\"' + k + '\">' + l + ' ' + v + ' ' + ((o && o.unit) || 'AED') + '</i>'"),
    # вопрос о прошедшем дне — запоминаем, как назван перевод
    ("fbAskDay = async () => true", "fbAskDay = async (day, t) => { DAYASK.push(t); return true; }"),
    # всплывающая строка — ещё и как есть, с неразрывными пробелами (обвязка их сглаживает)
    ("_toast = t => { TOAST.push(nbsp(t)); }", "_toast = t => { TOASTRAW.push(t); TOAST.push(nbsp(t)); }"),
):
    assert ПРЕЖДЕ.count(_было) == 1, _было
    ПРЕЖДЕ = ПРЕЖДЕ.replace(_было, _стало)

ХОД = r"""
const DAYASK = [], TOASTRAW = [];
const apMonth = m => '<i>месяц ' + m + '</i>', pluralize = (n, a, b, c) => c;
const fbLinePayPaint = () => {};
const out = {};
const N = s => String(s == null ? '' : s).replace(/[  ]/g, ' ');
(async () => {
  const segs = () => ALL.scroll.filter(e => e.attrs.role === 'tab').map(e => e.textContent + ':' + e.attrs['aria-selected']);
  const stats = () => (SCROLLHTML.match(/<i data-k="[^"]*">[^<]*<\/i>/g) || []).map(s => N(s.replace(/<i data-k="([^"]*)">([^<]*)<\/i>/, '$1 | $2')));
  const accounts = () => N(strip(SCROLLHTML.split('rp-account-pair">')[1].split('<section class="rp-panel rp-transfer-details"')[0]));
  const keys = () => (SCROLLHTML.match(/data-f="[^"]+"/g) || []).map(s => s.slice(8, -1));
  const toasts = () => { const t = TOAST.map(N); TOAST.length = 0; return t; };
  // ═══ «Перевод»: наличными — как было; «Криптой» — карманы РП и ЧП ═══
  fbMovePage(accFinRP);
  out.cash = {segs: segs(), stats: stats(), accounts: accounts(), dir: [FB.mv.from, FB.mv.to], cr: !!FB.mv.cr};
  type('fbAmt-mv', '2000'); await click('fbMvGo');                       // «Далее» — к комментарию
  out.cashBtn = [N(B('fbMvGo')[0]), EL.fbMvGo.attrs['aria-label']];
  pressText('Криптой');
  out.cr = {segs: segs(), stats: stats(), accounts: accounts(), dir: [FB.mv.from, FB.mv.to], cr: !!FB.mv.cr, amt: EL['fbAmt-mv'].value,
            btn: [N(B('fbMvGo')[0]), B('fbMvGo')[1], EL.fbMvGo.attrs['aria-label']], two: /rp-account-balances rp-two/.test(SCROLLHTML)};
  pressText('Криптой'); out.crAgain = PAINTS.length;                     // второе нажатие по выбранному — ничего
  const paintsWas = PAINTS.length; pressText('Криптой'); out.crAgain = PAINTS.length - paintsWas;
  type('fbCmt-mv', 'в прибыль');
  ANSWERS.push({res: F.mv});
  await click('fbMvGo'); await tick();
  out.sent = SENT.slice(); out.dayAsk = DAYASK.slice();
  out.done = {card: !!EL.fdCard, text: N(text()), dock: dock(), keys: keys(), form: !!EL['fbAmt-mv']};
  NOW += 500;
  ANSWERS.push({res: F.mv_del});
  await click('fdUndoB'); await tick();
  out.undo = {sent: SENT[1], form: !!EL['fbAmt-mv'], amt: EL['fbAmt-mv'] && EL['fbAmt-mv'].value, cmt: EL['fbCmt-mv'] && EL['fbCmt-mv'].value,
              cr: !!FB.mv.cr, segs: segs(), stats: stats(), toast: toasts()};
  // в кармане столько нет: подпись суммы — отказ, кнопка заперта, на сервер ничего не уходит (27 дек 2026)
  let asked = ASKED.length, sent = SENT.length;
  const cap = () => { const c = document.querySelector('#fbPayBody .rp-transfer-amount > span'); return c && [N(c.textContent), c.classList.contains('fb-lack')]; };
  type('fbAmt-mv', '18750'); out.lackFit = [cap(), B('fbMvGo')[1]];
  type('fbAmt-mv', '18751'); out.lack = [cap(), B('fbMvGo')[1], click('fbMvGo'), SENT.length - sent, ASKED.length - asked, toasts()];
  // в книге на экране хватает, а на сервере уже нет — отказ сервера своими словами
  type('fbAmt-mv', '13000');
  ANSWERS.push({fail: F.err_rp}); await click('fbMvGo'); await tick();
  out.errRpRaw = TOASTRAW.slice(-1);
  out.errRp = {toast: toasts(), form: !!EL['fbAmt-mv'], asked: ASKED.length - asked, sent: SENT.length - sent, amt: EL['fbAmt-mv'].value};
  fbMoveSwap();
  out.swap = {dir: [FB.mv.from, FB.mv.to], btn: N(B('fbMvGo')[0]), accounts: accounts(), lack: [cap(), B('fbMvGo')[1]]};
  FB.months[F.month] = F.book_np; fbMovePaint(true); type('fbAmt-mv', '5000');          // в ЧП криптой 6 000
  ANSWERS.push({fail: F.err_np}); await click('fbMvGo'); await tick();
  out.errNp = toasts();
  ANSWERS.push({fail: {error: 'bad_move'}}); await click('fbMvGo'); await tick();
  out.errMove = toasts();
  ANSWERS.push({fail: {error: 'boom'}}); await click('fbMvGo'); await tick();
  out.errAny = toasts();
  out.sentCr = SENT.slice(sent).map(s => [s[0], s[2].from, s[2].to, s[2].pay, 'force' in s[2]]);
  // назад к наличным: направление то же, счета — стопки сейфа
  pressText('Наличными');
  out.back = {segs: segs(), stats: stats(), dir: [FB.mv.from, FB.mv.to], btn: N(B('fbMvGo')[0]), lack: [cap(), B('fbMvGo')[1]]};
  type('fbAmt-mv', '400');                                               // наличных в ЧП 500
  ANSWERS.push({fail: {error: 'bad_move'}}); await click('fbMvGo'); await tick();
  out.errMoveCash = toasts();
  // наличными выбрали Барракуду, переключили на крипту — счета встают РП → ЧП
  FB.months[F.month] = F.mv_del.book; FB.mv.from = 'b'; FB.mv.to = 'np'; fbMovePaint(true);
  pressText('Криптой');
  out.fromB = {dir: [FB.mv.from, FB.mv.to], accounts: accounts()};
  // ═══ история переводов и отмена из неё ═══
  FB.months[F.month] = F.book_hist;
  fbMvHistPage();
  out.hist = N(text());
  out.ask = [F.t1, F.t2].map(id => { const q = fbEntryAsk(fbEntryInfo(id)); return [q.t, N(q.sub), q.ok]; });
  const cashId = (fbMoveRows(F.book_hist).find(e => e.pay !== 'crypto') || {}).id;
  out.askCash = (() => { const q = fbEntryAsk(fbEntryInfo(cashId)); return N(q.sub); })();
  const takeId = (((F.book_hist.days.find(d => d.day === F.today) || {}).payouts || []).find(e => e.pay === 'crypto') || {}).id;
  out.askTake = (() => { const q = fbEntryAsk(fbEntryInfo(takeId)); return [q.t, N(q.sub), q.ok]; })();
  const btn = ALL.scroll.find(e => e.tagName === 'BUTTON' && e.dataset.id === F.t2);
  asked = ASKED.length; sent = SENT.length; const loads0 = LOADS;
  ANSWERS.push({fail: F.err_spent});
  await run(btn, btn.attrs.onclick); await tick();
  out.histErr = {asked: ASKED.slice(asked).map(a => a.slice(0, 3)), sent: SENT.slice(sent).map(s => [s[0], s[2].id === F.t2]), toast: toasts(), loads: LOADS - loads0};
  // ═══ «ЧП»: крипта ЧП строкой, «Выдать» — наличными или криптой ═══
  ACC_VIEW = 'finnp'; FB.movePage = false; FB.mvHist = false;
  const cryptoRow = h => N(strip('<div' + h.split('<div class="ap-row ap-np-crypto"')[1].split('<div class="ap-buttons ap-np-acts">')[0]));
  const radios = n => ALL.scroll.filter(e => e.attrs.name === n).map(e => e.value + ':' + e.checked);
  FB.months[F.month] = F.book0;
  let h = fbNpHtml(F.book0);
  out.np0 = {hidden: /id="fbNpCr" hidden/.test(h), row: cryptoRow(h)};
  fbNpAct('take'); out.np0.radios = radios('fbNpPay'); out.np0.sub = N(TEXT.accSub); out.np0.pay = FB.npAct.pay;
  FB.months[F.month] = F.book_np;
  h = fbNpHtml(F.book_np);
  out.np1 = {hidden: /id="fbNpCr" hidden/.test(h), row: cryptoRow(h), key: /<span data-f="safe\.np_cr">/.test(h), list: N(strip(fbNpList(F.book_np)))};
  out.npTaken = N(strip(fbNpList(F.np.book)));
  fbNpAct('mv'); out.npMv = {radios: radios('fbNpPay'), pay: FB.npAct.pay, sub: N(TEXT.accSub)};
  fbNpAct('take');
  out.take = {radios: radios('fbNpPay'), sub: N(TEXT.accSub), pay: FB.npAct.pay};
  const crRadio = ALL.scroll.find(e => e.attrs.name === 'fbNpPay' && e.value === 'crypto');
  run(crRadio, crRadio.attrs.onchange);
  out.takeCr = {pay: FB.npAct.pay, sub: N(TEXT.accSub)};
  type('fbNpAmt', '1500'); out.takeCr.btn1 = N(B('fbNpGo')[0]);
  type('fbNpWho', 'Владелец'); type('fbNpCmt', 'себе'); out.takeCr.btn2 = N(B('fbNpGo')[0]);
  sent = SENT.length;
  ANSWERS.push({res: F.np});
  await click('fbNpGo'); await tick();
  out.takeSent = SENT.slice(sent);
  out.takeDone = {card: !!EL.fdCard, text: N(text()), dock: dock(), keys: keys(), sub: N(TEXT.accSub), toast: toasts()};
  NOW += 500;
  ANSWERS.push({res: F.np_del});
  await click('fdUndoB'); await tick();
  out.takeUndo = {pay: FB.npAct && FB.npAct.pay, radios: radios('fbNpPay'), amt: EL.fbNpAmt && EL.fbNpAmt.value, who: EL.fbNpWho && EL.fbNpWho.value,
                  sub: N(TEXT.accSub), btn: EL.fbNpGo && N(B('fbNpGo')[0]), toast: toasts()};
  type('fbNpAmt', '99999');
  // в кармане ЧП меньше: с 16 дек 2026 — вопрос «записать всё равно?»; «Вернуться назад» — форма как была
  asked = ASKED.length; sent = SENT.length; ASK = false;
  ANSWERS.push({fail: F.err_np_take}); await click('fbNpGo'); await tick();
  out.takeErr = {toast: toasts(), form: !!EL.fbNpAmt, card: !!EL.fdCard, asked: ASKED.slice(asked).map(a => a.slice(0, 4)), sent: SENT.length - sent,
                 amt: EL.fbNpAmt && EL.fbNpAmt.value};
  ASK = true;
  ANSWERS.push({fail: {error: 'boom'}}); await click('fbNpGo'); await tick();
  out.takeErrAny = toasts();
  // назад к наличным — запрос без «криптой»
  const cashRadio = ALL.scroll.find(e => e.attrs.name === 'fbNpPay' && e.value === 'cash');
  run(cashRadio, cashRadio.attrs.onchange);
  type('fbNpAmt', '70'); out.takeCash = {pay: FB.npAct.pay, sub: N(TEXT.accSub), btn: N(B('fbNpGo')[0])};
  sent = SENT.length;
  ANSWERS.push({res: {id: 'x1', book: F.book_np}}); await click('fbNpGo'); await tick();
  out.takeCashSent = SENT.slice(sent).map(s => s[2]);
  out.takeCashDone = N(text());
  // ═══ отчёт ДДС дня (переходник ddsDay, 17 дек 2026): крипта между карманами и забранное
  // криптой — на счетах крипты, в сейф (наличные) не ложатся ═══
  const day = F.book_hist.days.find(d => d.day === F.today);
  const es = ddsDay(day);
  out.ddc = {moves: (day.moves || []).map(m => [m.from, m.to, m.pay || '', m.amount]), payouts: (day.payouts || []).map(e => [e.pay || '', e.amount]),
             legs: es.map(e => [e.account, e.group, e.amount / 100, N(e.category), e.transfer ? 'пара' : ''])};
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""


def страница(данные, src=None):
    """Исполняет куски страницы на ответах сервера. src — текст страницы вместо файла (для порч)."""
    раздел("── К. Страница: «Перевод», «ЧП», раскладка дня ────────────────────")
    if src is None:
        src = open(СТРАНИЦА, encoding="utf-8").read()
    _fn, _line = DF._fn, DF._line
    части = {
        "escS": _line(src, "function escS(s){"),
        "MONTHS_GEN": (re.search(r"^const MONTHS_GEN = \[.*?\];\n", src, re.S | re.M) or [None])[0],
        "fbFmt": _fn(src, "function fbFmt(n){"),
        "fbFmtN": _line(src, "function fbFmtN(v, dec){"),
        "fmtUsdt": _fn(src, "function fmtUsdt(n){"),
        "fbDayT": _fn(src, "function fbDayT(day){"),
        "fbCrErr": _fn(src, "function fbCrErr(e){"),
        "fbLow": _fn(src, "function fbLow(b, k, day){"),
        "fbNoCash": _fn(src, "function fbNoCash(p){"),
        "fbCrHave": _fn(src, "function fbCrHave(c, day, pocket){"),
        "fbMoveLack": _fn(src, "function fbMoveLack(){"),
        "fbLackPaint": _fn(src, "function fbLackPaint(cap, inp, lack, name){"),
        "fbNpLack": _fn(src, "function fbNpLack(){"),
        "fbNpRefused": _fn(src, "async function fbNpRefused(e, t){"),
        "walAed": _line(src, "function walAed(v){"),
        "fbCrSend": _fn(src, "async function fbCrSend(path, body, method){"),
        "fbAmt / fbTxt": (_line(src, "function fbAmt(id){") or "") + (_line(src, "function fbTxt(id){") or "") or None,
        "fbLineDay": _line(src, "function fbLineDay(b){"),
        "FD": _line(src, "const FD = {x: null};"),
        "fdOn": _line(src, "function fdOn(page){"),
        "fdKeep": _fn(src, "function fdKeep(page){"),
        "fdOpen": _fn(src, "function fdOpen(x){"),
        "fdAed": _line(src, "function fdAed(v, key){"),
        "fdHtml": _fn(src, "function fdHtml(x, b){"),
        "fdFoot": _fn(src, "function fdFoot(x){"),
        "fdPaint": _fn(src, "function fdPaint(){"),
        "fdBusy": _fn(src, "function fdBusy(on){"),
        "fdLeave": _fn(src, "function fdLeave(){"),
        "fdOk": _fn(src, "function fdOk(){"),
        "fdUndo": _fn(src, "async function fdUndo(){"),
        "fdUndone": _fn(src, "function fdUndone(x, book){"),
        "FB_MV_TO": _line(src, "const FB_MV_TO = {"),
        "fbEntryInfo": _fn(src, "function fbEntryInfo(id){"),
        "fbEntryAsk": _fn(src, "function fbEntryAsk(x){"),
        "fbEntryDel": _fn(src, "async function fbEntryDel(id, btn){"),
        "FB_MV_T / FB_MV_I": (_line(src, "const FB_MV_T = {") or "") + (_line(src, "const FB_MV_I = {") or "") or None,
        "fbMovePage": _fn(src, "function fbMovePage(back){"),
        "fbMovePaint": _fn(src, "function fbMovePaint(force){"),
        "fbMoveKeep": _fn(src, "function fbMoveKeep(){"),
        "fbMoveSwap": _fn(src, "function fbMoveSwap(){"),
        "fbMoveCr": _fn(src, "function fbMoveCr(on){"),
        "fbMoveRows": _fn(src, "function fbMoveRows(b){"),
        "fbMoveHtml": _fn(src, "function fbMoveHtml(b){"),
        "fbMoveDock": _fn(src, "function fbMoveDock(b){"),
        "fbMoveStepOf": _fn(src, "function fbMoveStepOf(){"),
        "fbMoveStep": _fn(src, "function fbMoveStep(){"),
        "fbMoveNext": _fn(src, "function fbMoveNext(){"),
        "fbMoveGo": _fn(src, "async function fbMoveGo(){"),
        "fbMoveDoneRows": _fn(src, "function fbMoveDoneRows(b, x){"),
        "fbMvHistPage": _fn(src, "function fbMvHistPage(){"),
        "fbMvHistPaint": _line(src, "function fbMvHistPaint(){"),
        "fbMvHistHtml": _fn(src, "function fbMvHistHtml(b){"),
        "fbMoveAdd": _fn(src, "async function fbMoveAdd(day){"),
        "apAmt": _fn(src, "function apAmt(v, o){"),
        "fbNpHtml": _fn(src, "function fbNpHtml(b){"),
        "fbNpRows": _fn(src, "function fbNpRows(b){"),
        "fbNpList": _fn(src, "function fbNpList(b){"),
        "fbNpAct": _fn(src, "function fbNpAct(kind, keep){"),
        "fbNpActHtml": _fn(src, "function fbNpActHtml(b, k){"),
        "fbNpActTo": _fn(src, "function fbNpActTo(k){"),
        "fbNpActPay": _fn(src, "function fbNpActPay(k){"),
        "fbNpActSub": _fn(src, "function fbNpActSub(){"),
        "fbNpSeen": _line(src, "function fbNpSeen(f){"),
        "fbNpStepOf": _fn(src, "function fbNpStepOf(){"),
        "fbNpNext": _fn(src, "function fbNpNext(){"),
        "fbNpActFoot": _fn(src, "function fbNpActFoot(){"),
        "fbNpActGo": _fn(src, "async function fbNpActGo(){"),
        "fbNpDoneRows": _fn(src, "function fbNpDoneRows(b, x){"),
        "fbNpTransfer": _fn(src, "async function fbNpTransfer(day, amount, comment, to){"),
        "fbPagePaint": _fn(src, "function fbPagePaint(){"),
        "DDS_*": "\n".join((re.search(r"^const " + k + r" = .*$", src, re.M) or [""])[0] for k in ("DDS_F", "DDS_GRP", "DDS_ACC", "DDS_TO", "DDS_FROM")).strip() or None,
        "ddsT": _fn(src, "function ddsT(s){"),
        "ddsDay": _fn(src, "function ddsDay(d){"),
    }
    нет = [k for k, v in части.items() if not v]
    eq("нашли в owner/index.html все куски", нет, [])
    r = {}
    if not нет:
        with tempfile.TemporaryDirectory() as tmp:
            js, data = os.path.join(tmp, "page.js"), os.path.join(tmp, "data.json")
            open(js, "w", encoding="utf-8").write(ПРЕЖДЕ + "\n".join(части.values()) + ХОД)
            json.dump(данные, open(data, "w", encoding="utf-8"), ensure_ascii=False, default=str)
            p = subprocess.run(["node", js, data], capture_output=True, text=True, timeout=60)
        try:
            r = json.loads(p.stdout.strip().splitlines()[-1])
        except Exception:                                     # noqa: BLE001
            if not ТИХО[0]:
                print("node:", (p.stderr or p.stdout)[-1500:])
    eq("страница исполняется", bool(r), True)
    return r, src, части


def сверка(r, src, части):
    """Что показала и отправила страница."""
    g = lambda *path: _путь(r, path)                                              # noqa: E731
    eq("«Перевод» открывается наличными: вкладки «Наличными | Криптой», три стопки сейфа",
       (g("cash", "segs"), g("cash", "stats"), g("cash", "dir"), g("cash", "cr")),
       (["Наличными:true", "Криптой:false"], ["safe.b | Барракуда 0 AED", "safe.rp | РП 5000 AED · наличные", "safe.np | ЧП 500 AED"], ["rp", "np"], False))
    eq("счета в наличном виде — остатки стопок", g("cash", "accounts"), "Откуда РП 5 000 AED Куда ЧП 500 AED")
    eq("кнопка наличного перевода — без «криптой»", g("cashBtn"), ["Перевести РП → ЧП", "Перевести РП в ЧП"])
    eq("«Криптой»: два кармана на кошельке — РП и ЧП, Барракуды нет; набранная сумма на месте",
       (g("cr", "segs"), g("cr", "stats"), g("cr", "two"), g("cr", "dir"), g("cr", "cr"), g("cr", "amt")),
       (["Наличными:false", "Криптой:true"], ["safe.rp_cr | РП 18750 AED · крипта", "safe.np_cr | ЧП 0 AED · крипта"], True, ["rp", "np"], True, "2000"))
    eq("счета — остатки карманов", g("cr", "accounts"), "Откуда РП 18 750 AED Куда ЧП 0 AED")
    eq("кнопка — «Перевести криптой РП → ЧП»", g("cr", "btn"), ["Перевести криптой РП → ЧП", False, "Перевести криптой РП в ЧП"])
    eq("повторное нажатие по выбранной вкладке страницу не перерисовывает", g("crAgain"), 0)
    eq("запрос один: перевод РП → ЧП с пометкой «криптой»", g("sent"),
       [["POST", "book/entry", {"day": СЕГОДНЯ, "book": "mv", "amount": 2000, "comment": "в прибыль", "from": "rp", "to": "np", "as": "Тест", "pay": "crypto"}]])
    eq("вопрос о дне называет перевод крипты", g("dayAsk"), ["Перевод крипты между счетами"])
    eq("итог на месте формы: «Переведено · РП → ЧП · криптой», что стало в карманах",
       (g("done", "card"), g("done", "form"), g("done", "text"), g("done", "dock"), g("done", "keys")),
       (True, False, "Переведено 2 000 AED РП → ЧП · криптой Комментарий в прибыль День 11 декабря, ЧЧ:ММ На счёте РП криптой 16 750 AED На счёте ЧП криптой 2 000 AED",
        ["Отменить перевод", "Готово"], ["safe.rp_cr", "safe.np_cr"]))
    eq("«Отменить перевод»: запрос на отмену, форма вернулась с набранным и на вкладке «Криптой», карманы прежние",
       (g("undo", "sent", 0), bool(g("undo", "sent", 2, "id")), g("undo", "form"), g("undo", "amt"), g("undo", "cmt"), g("undo", "cr"), g("undo", "segs"), g("undo", "stats"), g("undo", "toast")),
       ("DELETE", True, True, "2000", "в прибыль", True, ["Наличными:false", "Криптой:true"],
        ["safe.rp_cr | РП 18750 AED · крипта", "safe.np_cr | ЧП 0 AED · крипта"], ["Перевод отменён"]))
    eq("вся крипта РП, 18 750, — можно; на дирхам больше — «На счёте не хватает средств», кнопка заперта, ничего не ушло",
       (g("lackFit"), g("lack")), ([["Сумма перевода", False], False], [["На счёте не хватает средств", True], True, "заперта", 0, 0, []]))
    eq("отказ «в кармане РП столько нет» — словами, без вопроса «перевести всё равно?» и без повтора; форма и сумма на месте",
       (g("errRp", "toast"), g("errRp", "asked"), g("errRp", "sent"), g("errRp", "form"), g("errRp", "amt")), (["В РП криптой только 12 750 AED"], 0, 1, True, "13000"))
    eq("число в отказе не рвётся между строками: пробелы в нём и перед AED неразрывные", g("errRpRaw"), ["В РП криптой только 12\u00a0750\u00a0AED"])
    eq("поменяли счета местами: ЧП → РП, кнопка — «Перевести криптой ЧП → РП»", (g("swap", "dir"), g("swap", "btn"), g("swap", "accounts")),
       (["np", "rp"], "Перевести криптой ЧП → РП", "Откуда ЧП 0 AED Куда РП 18 750 AED"))
    eq("крипты в ЧП нет — перевести её оттуда нельзя", g("swap", "lack"), [["На счёте не хватает средств", True], True])
    eq("отказ «в кармане ЧП столько нет»", g("errNp"), ["В ЧП криптой только 4 000 AED"])
    eq("отказ «крипта — только между РП и ЧП»", g("errMove"), ["Крипта переводится между РП и ЧП"])
    eq("прочий отказ — «Не удалось перевести»", g("errAny"), ["Не удалось перевести"])
    eq("все четыре запроса ушли с пометкой «криптой», force нет", g("sentCr"),
       [["POST", "rp", "np", "crypto", False], ["POST", "np", "rp", "crypto", False], ["POST", "np", "rp", "crypto", False], ["POST", "np", "rp", "crypto", False]])
    eq("назад «Наличными»: направление то же, счета — стопки, кнопка без «криптой»",
       (g("back", "segs"), g("back", "stats"), g("back", "dir"), g("back", "btn")),
       (["Наличными:true", "Криптой:false"], ["safe.b | Барракуда 0 AED", "safe.rp | РП 5000 AED · наличные", "safe.np | ЧП 500 AED"], ["np", "rp"], "Перевести ЧП → РП"))
    eq("наличными 5 000 из ЧП, где 500, — «На счёте не хватает средств», хотя крипты в ЧП 6 000", g("back", "lack"), [["На счёте не хватает средств", True], True])
    eq("у наличного перевода тот же отказ сервера — прежними словами", g("errMoveCash"), ["Откуда и куда — разные счета"])
    eq("выбрана Барракуда, переключили на «Криптой» — счета встают РП → ЧП", (g("fromB", "dir"), g("fromB", "accounts")), (["rp", "np"], "Откуда РП 18 750 AED Куда ЧП 0 AED"))
    история = g("hist") or ""
    eq("история переводов: перевод криптой подписан, наличный — нет",
       (история.count("РП → ЧП · криптой"), история.count("ЧП → РП · криптой"), история.count("РП → ЧП 1"), история.count("ЧП → РП 1"), "Переводы за месяц 6" in история), (3, 1, 1, 1, True))
    eq("вопрос отмены называет перевод крипты и куда она вернётся", g("ask"),
       [["Отменить перевод?", "РП → ЧП · криптой · 2 000 AED от 11 декабря. Крипта вернётся в РП.", "Отменить перевод"],
        ["Отменить перевод?", "РП → ЧП · криптой · 3 000 AED от 8 декабря. Крипта вернётся в РП.", "Отменить перевод"]])
    eq("у наличного перевода вопрос прежний — «Деньги вернутся»", (g("askCash") or "").endswith("Деньги вернутся в ЧП."), True)
    eq("вопрос отмены забранного криптой — «Крипта вернётся в ЧП»", g("askTake"),
       ["Отменить запись?", "Выдали криптой · Владелец · 1 500 AED от 11 декабря. Крипта вернётся в ЧП.", "Отменить запись"])
    eq("отмена из истории, сервер отказал «крипта уже потрачена» — сказано, сколько осталось; месяц перечитан",
       (g("histErr", "asked"), g("histErr", "sent"), g("histErr", "toast"), g("histErr", "loads")),
       ([["Отменить перевод?", "РП → ЧП · криптой · 3 000 AED от 8 декабря. Крипта вернётся в РП.", "Отменить перевод"]], [["DELETE", True]],
        ["Отменить нельзя: в ЧП криптой осталось 2 000 AED"], 1))
    eq("«ЧП», крипты в ЧП нет: строки крипты не видно, «Выдать» — без «Чем»",
       (g("np0", "hidden"), g("np0", "radios"), g("np0", "sub"), g("np0", "pay")), (True, [], "ЧП · 500 AED", "cash"))
    eq("«ЧП», крипта в ЧП есть: под остатком строка «Крипта · на кошельке»", (g("np1", "hidden"), g("np1", "row"), g("np1", "key")), (False, "Крипта на кошельке 6 000 AED", True))
    список = g("np1", "list") or ""
    eq("операции ЧП: переводы из РП подписаны «криптой»", (список.count("Перевод из РП · криптой"), "+2 000 AED" in список, "+3 000 AED" in список), (3, True, True))
    взято = g("npTaken") or ""
    eq("операции ЧП: забранное криптой подписано «Выдали криптой · кому»", ("Выдали криптой · Владелец" in взято, взято.count("Перевод из РП · криптой")), (True, 3))
    eq("«Перевести из ЧП» — наличные, «Чем» не спрашивает", (g("npMv", "radios"), g("npMv", "pay"), g("npMv", "sub")), ([], "cash", "ЧП · 500 AED"))
    eq("«Выдать из ЧП»: «Чем — Наличными | Криптой», выбраны наличные", (g("take", "radios"), g("take", "pay"), g("take", "sub")), (["cash:true", "crypto:false"], "cash", "ЧП · 500 AED"))
    eq("выбрали «Криптой»: под заголовком — крипта ЧП; кнопка ведёт по шагам и называет «криптой»",
       (g("takeCr", "pay"), g("takeCr", "sub"), g("takeCr", "btn1"), g("takeCr", "btn2")), ("crypto", "ЧП криптой · 6 000 AED", "Далее", "Выдать криптой 1 500 AED"))
    eq("запрос один: выплата из ЧП с пометкой «криптой»", g("takeSent"),
       [["POST", "book/entry", {"day": СЕГОДНЯ, "book": "np", "amount": 1500, "comment": "себе", "who": "Владелец", "line": "", "as": "Тест", "pay": "crypto", "ask": 1}]])
    eq("итог: «Выдано · криптой», что стало в кармане ЧП",
       (g("takeDone", "card"), g("takeDone", "text"), g("takeDone", "dock"), g("takeDone", "keys"), g("takeDone", "sub")),
       (True, "Выдано 1 500 AED криптой Кому Владелец За что себе День 11 декабря, ЧЧ:ММ На счёте ЧП криптой 4 500 AED", ["Отменить запись", "Готово"], ["safe.np_cr"], "ЧП криптой · 4 500 AED"))
    eq("«Отменить запись»: форма вернулась с набранным и с «Криптой»",
       (g("takeUndo", "pay"), g("takeUndo", "radios"), g("takeUndo", "amt"), g("takeUndo", "who"), g("takeUndo", "sub"), g("takeUndo", "btn"), g("takeUndo", "toast")),
       ("crypto", ["cash:false", "crypto:true"], "1500", "Владелец", "ЧП криптой · 6 000 AED", "Выдать криптой 1 500 AED", ["Запись отменена"]))
    eq("в кармане ЧП меньше — вопрос «записать всё равно?»; «Вернуться назад» — второго запроса нет, форма с набранным на месте",
       (g("takeErr", "asked"), g("takeErr", "sent"), g("takeErr", "toast"), g("takeErr", "form"), g("takeErr", "card"), g("takeErr", "amt")),
       ([["В ЧП криптой только 6 000 AED", "", "Записать всё равно", "Вернуться назад"]], 1, [], True, False, "99999"))
    eq("прочий отказ — «Не удалось выдать»", g("takeErrAny"), ["Не удалось выдать"])
    eq("назад «Наличными»: под заголовком наличные ЧП, кнопка и запрос — без «криптой»",
       (g("takeCash", "pay"), g("takeCash", "sub"), g("takeCash", "btn"), [("pay" in x, x.get("book"), x.get("amount")) for x in (g("takeCashSent") or [])]),
       ("cash", "ЧП · 500 AED", "Выдать 70 AED", [(False, "np", 70)]))
    eq("итог наличной выплаты — остаток наличных ЧП", "На счёте ЧП 500 AED" in (g("takeCashDone") or "") and "криптой" not in (g("takeCashDone") or ""), True)
    eq("раскладка дня: в дне есть и переводы криптой, и наличные, и забранное криптой",
       (g("ddc", "moves"), g("ddc", "payouts")), ([["rp", "np", "crypto", 2000], ["np", "rp", "crypto", 500], ["rp", "np", "", 100], ["np", "rp", "", 50]], [["crypto", 1500]]))
    ноги = g("ddc", "legs") or []
    eq("…а в отчёте ДДС на наличных счетах — только наличные переводы: РП− 100 → ЧП+ 100, ЧП− 50 → Доп РП+ 50",
       sorted(x for x in ноги if x[0] in ("rp", "profit", "barra")),
       sorted([["rp", "РП−", -100, "Перевод в ЧП", "пара"], ["profit", "ЧП+", 100, "Перевод из РП", "пара"],
               ["profit", "ЧП−", -50, "Перевод в РП", "пара"], ["rp", "Доп РП+", 50, "Перевод из ЧП", "пара"]]))
    eq("…переводы криптой — парами на счетах крипты, забранное криптой — ЧП− крипты",
       sorted(x for x in ноги if x[0] in ("rpCoin", "profitCoin") and not x[3].startswith("Крипта по заказам")),
       sorted([["rpCoin", "РП−", -2000, "Перевод в ЧП", "пара"], ["profitCoin", "ЧП+", 2000, "Перевод из РП", "пара"],
               ["profitCoin", "ЧП−", -500, "Перевод в РП", "пара"], ["rpCoin", "РП+", 500, "Перевод из ЧП", "пара"],
               ["profitCoin", "ЧП−", -1500, "Выплата", ""]]))
    # по тексту страницы
    спрос = DF._fn(src, "function fbMoveAsk(side){") or ""
    eq("окно выбора счёта: для крипты — только РП и ЧП, остаток — кармана", ("(cr ? ['rp', 'np'] : ['b', 'rp', 'np'])" in спрос, "cr ? {rp: s.rp_cr, np: s.np_cr}" in спрос), (True, True))
    кошелёк = DF._fn(src, "function walChainBody(d, поОтчёту){") or ""
    eq("экран кошелька: «Крипта по счетам» — РП и ЧП; «к распределению» и «свободной» на нём нет",
       ("Крипта по счетам</h2>" in кошелёк, "wapRow('РП', wapA(k.rp" in кошелёк, "wapRow('ЧП', wapA(k.np" in кошелёк,
        bool(re.search(r"[Кк] распределению|Свободн|k\.free", re.sub(r"^\s*//.*$", "", кошелёк, flags=re.M)))), (True, True, True, False))
    eq("стили новых частей есть", (".rp-transfer-kind" in src, ".ap-np-crypto" in src, ".rp-account-balances.rp-two" in src), (True, True, True))
    eq("id новых элементов не заняты именами функций", [n for n in ("fbNpCr", "fbNpPay") if re.search(r"function " + n + r"\(", src)], [])
    eq("без эмодзи в новых кусках", [k for k in ("fbMoveHtml", "fbMoveDock", "fbNpHtml", "fbNpActHtml") if re.search("[\U0001F300-\U0001FAFF☀-➿]", части.get(k) or "")], [])


def _путь(r, path):
    for k in path:
        try:
            r = r[k]
        except Exception:                                     # noqa: BLE001
            return None
    return r


async def обратно(r):
    """Тела запросов, собранные страницей, — настоящему серверу."""
    print("── Л. Обратно: запросы страницы принимает сервер ─────────────────")
    тела = [(_путь(r, ("sent", 0, 2)), "перевод криптой РП → ЧП"), (_путь(r, ("takeSent", 0, 2)), "забрать из ЧП криптой")]
    if not all(t for t, _ in тела):
        eq("страница собрала оба запроса", False, True)
        return
    await база("ambar_crypto_rp_np_back")
    app = web.Application(); fr.setup(app)
    async with TestClient(TestServer(app)) as cl:
        H = {"Authorization": "tma 1"}
        async def post(b, h=H):
            x = await cl.post(ENTRY, json=b, headers=h); return x.status, await x.json()
        st, a = await post(тела[0][0])
        s = await cb.state()
        eq("перевод, собранный страницей, принят: карманы 16 750 и 2 000", (st, a.get("ok"), s["rp"], s["np"]), (200, True, 16750.0, 2000.0))
        запись = await db.fin_entry_get(a.get("id") or "") or {}
        eq("в базе — перевод «криптой» с подписью того, кто за экраном", (запись.get("book"), запись.get("from"), запись.get("to"), запись.get("pay"), запись.get("by"), запись.get("day")),
           ("mv", "rp", "np", "crypto", "Тест", СЕГОДНЯ))
        st, b = await post(тела[1][0])
        s = await cb.state()
        eq("выплата из ЧП криптой, собранная страницей, принята: в ЧП 500", (st, b.get("ok"), s["np"], s["np_out"]), (200, True, 500.0, 1500.0))
        st, c = await post(тела[1][0])
        eq("та же выплата второй раз — отказ: в ЧП 500", (st, c.get("error"), c.get("have"), c.get("pocket")), (409, "no_crypto", 500.0, "np"))
        st, d = await post(тела[0][0], {})
        eq("тот же перевод без входа — 401", st, 401)
        x = await cl.delete(ENTRY, json={"id": a.get("id"), "as": "Тест"}, headers=H)
        e = await x.json()
        eq("отмена перевода после выплаты — отказ: в ЧП осталось 500", (x.status, e.get("error"), e.get("have"), e.get("pocket")), (409, "cr_spent", 500.0, "np"))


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
    ("из кармана берут больше, чем в нём есть", fr, "_cr_spend_check", "if amount > have + crypto_book.EPS:", "if False:"),
    ("карман ЧП проверяется по карману РП", fr, "_cr_spend_check", 'st["np_by_day" if pocket == "np" else "by_day"]', 'st["by_day"]'),
    ("в отказе не назван карман", fr, "_cr_spend_check", '"have": have, "pocket": pocket}', '"have": have}'),
    ("остаток кармана — на сегодня, а не на день записи", fr, "_cr_spend_check",
     'crypto_book.rp_min_from(st["np_by_day" if pocket == "np" else "by_day"], day)', 'sum(st["np_by_day" if pocket == "np" else "by_day"].values())'),
    ("перевод из ЧП проверяется по карману РП", fr, "handle_entry_add",
     'отказ = await _cr_spend_check(day, amount, mv_from)', 'отказ = await _cr_spend_check(day, amount, "rp")'),
    ("выплата из ЧП проверяется по карману РП", fr, "handle_entry_add",
     'pocket="np" if book == "np" else "rp")', 'pocket="rp")'),
    ("перевод криптой не проверяется вовсе", fr, "handle_entry_add",
     'отказ = await _cr_spend_check(day, amount, mv_from)', 'отказ = None'),
    ("крипту переводят и в Барракуду", fr, "handle_entry_add", 'if book == "mv" and pay_way == "crypto" and {mv_from, mv_to} != {"rp", "np"}:', "if False:"),
    ("перевод криптой упирается в наличные стопки", fr, "handle_entry_add", 'if счёт and pay_way != "crypto":', "if счёт:"),
    ("наличный перевод наличных не проверяет", fr, "handle_entry_add", 'if счёт and pay_way != "crypto":', "if False:"),
    ("force снова снимает отказ «на счёте не хватает»", fr, "handle_entry_add", "if отказ := await _cash_check(day, счёт, amount - dep_use):",
     'if (отказ := await _cash_check(day, счёт, amount - dep_use)) and not body.get("force"):'),
    ("пометка «криптой» в запись не пишется", fr, "handle_entry_add", '            doc["pay"] = "crypto"\n', "            pass\n"),
    ("force снимает отказ «крипты нет» у перевода", fr, "handle_entry_add", "            if отказ:\n                return _json(отказ, 409)\n            doc[\"pay\"] = \"crypto\"",
     "            if отказ and not body.get('force'):\n                return _json(отказ, 409)\n            doc[\"pay\"] = \"crypto\""),
    ("владельцам о переводе не сказано «криптой»", fr, "handle_entry_add", '+ (" криптой" if pay_way == "crypto" and book != "rp" else ""),', '+ "",'),
    ("…а о расходе из РП сказано", fr, "handle_entry_add", '+ (" криптой" if pay_way == "crypto" and book != "rp" else ""),', '+ (" криптой" if pay_way == "crypto" else ""),'),
    ("перевод отменяют, хотя крипта уже потрачена", fr, "handle_entry_del", 'if old.get("book") == "mv" and old.get("pay") == "crypto":', "if False:"),
    ("при отмене проверяется не тот карман", fr, "handle_entry_del", '"np" if old.get("to") == "np" else "rp")', '"rp" if old.get("to") == "np" else "np")'),
    ("отказ отмены назван «крипты нет»", fr, "handle_entry_del", 'return _json({**отказ, "error": "cr_spent"}, 409)', "return _json(отказ, 409)"),
    ("наличный перевод отменяется с оглядкой на крипту", fr, "handle_entry_del", 'if old.get("book") == "mv" and old.get("pay") == "crypto":', 'if old.get("book") == "mv":'),
    ("переведённое в ЧП в карман ЧП не приходит", cb, "_deltas", 'итог["to_np"] += a; put(рп, day, -a); put(чп, day, a)', 'итог["to_np"] += a; put(рп, day, -a)'),
    ("переведённое в ЧП из кармана РП не уходит", cb, "_deltas", 'итог["to_np"] += a; put(рп, day, -a); put(чп, day, a)', 'итог["to_np"] += a; put(чп, day, a)'),
    ("обратный перевод карманы не двигает", cb, "_deltas", 'итог["to_rp"] += a; put(чп, day, -a); put(рп, day, a)', 'итог["to_rp"] += a'),
    ("забранное криптой из кармана ЧП не уходит", cb, "_deltas", 'итог["np_out"] += a; put(чп, day, -a)', 'итог["np_out"] += a'),
    ("на кошельке — только карман РП", cb, "state", "book = _r(rp + np_)", "book = _r(rp)"),
    ("переводы между карманами — «потрачено после отчёта»", wc, "gone",
     'if e.get("book") == "np" and e.get("pay") == "crypto":', 'if e.get("pay") == "crypto":'),
    ("на «Кошельке» выданное из ЧП названо по-прежнему — «Забрали из ЧП»", wc, "_names", '"Выдали из ЧП"', '"Забрали из ЧП"'),
    ("забранное из ЧП после отчёта с кошелька «не ушло»", wc, "gone", 'if e.get("book") == "np" and e.get("pay") == "crypto":', "if False:"),
    ("перевод криптой лёг и в наличные стопки сейфа", calc, "compute", "cr_to_rp += a\n                continue", "cr_to_rp += a"),
    ("забранное криптой уходит и из наличных ЧП", calc, "compute", "np_st = np_st + np_c - (pay_sum - pay_cr) - pay_b_extra + mv_np", "np_st = np_st + np_c - pay_sum - pay_b_extra + mv_np"),
    ("забранное криптой из крипты ЧП в книге месяца не уходит", calc, "compute", "np_cr = np_cr + mv_cr - pay_cr", "np_cr = np_cr + mv_cr"),
    ("обратный перевод считается как прямой", calc, "compute", "mv_cr = cr_to_np - cr_to_rp", "mv_cr = cr_to_np + cr_to_rp"),
    ("перевод в ЧП из крипты РП в книге месяца не уходит", calc, "compute", "rp_cr = rp_cr + cr_in - exp_cr - cr_cash - mv_cr", "rp_cr = rp_cr + cr_in - exp_cr - cr_cash"),
    ("перевод крипты в ЧП уменьшает «РП криптой» дня", fr, "build", "cr_in = calc._n(cr_days.get(d)) if cr_on else 0.0",
     'cr_in = (calc._n(cr_days.get(d)) - sum(calc._n(x.get("amount")) for x in en["mv"] if x.get("pay") == "crypto" and x.get("from") == "rp" and x.get("to") == "np")) if cr_on else 0.0'),
    ("вернувшаяся из ЧП крипта идёт в РП+ дня", fr, "build", "cr_in = calc._n(cr_days.get(d)) if cr_on else 0.0",
     'cr_in = (calc._n(cr_days.get(d)) + sum(calc._n(x.get("amount")) for x in en["mv"] if x.get("pay") == "crypto" and x.get("to") == "rp")) if cr_on else 0.0'),
    ("наличный перевод в ЧП уменьшает «РП криптой» дня", fr, "build", "cr_in = calc._n(cr_days.get(d)) if cr_on else 0.0",
     'cr_in = (calc._n(cr_days.get(d)) - sum(calc._n(x.get("amount")) for x in en["mv"] if x.get("pay") != "crypto" and x.get("from") == "rp" and x.get("to") == "np")) if cr_on else 0.0'),
    # с 16 дек 2026 предложение дней к распределению считается вторым проходом книги (budget_norm):
    # порча — там, где оно считается теперь (у строки дня переводы — moves)
    ("перевод крипты в ЧП прибавляет наличных к предложению дня", fr, "build",
     'r["collected"] = _rp_offer(use, calc._n(r["cr_in"]), mt["base"], r["aside"])',
     'r["collected"] = _rp_offer(use, calc._n(r["cr_in"]) - sum(calc._n(x.get("amount")) for x in r["moves"] if x.get("pay") == "crypto" and x.get("from") == "rp"), mt["base"], r["aside"])'),
    ("«можно взять из ЧП» считается по карману РП", fr, "build",
     '"np_days": {d: max(0.0, crypto_book.rp_min_from(cb["np_by_day"], d))', '"np_days": {d: max(0.0, crypto_book.rp_min_from(cb["by_day"], d))'),
    ("карман ЧП на начало месяца — ноль", fr, "build",
     'opening["opening"]["np_cr_open"] = crypto_book.rp_before(cb["np_by_day"], days[0])', 'opening["opening"]["np_cr_open"] = 0.0'),
)


async def поломки():
    """Сценарий обязан ловить испорченное правило — иначе его «всё сошлось» ничего не стоит."""
    print("── М. Сценарий ловит испорченное правило ─────────────────────────")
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
    ("перевод криптой уходит без пометки «криптой»",
     r"""{day, book: 'mv', amount, comment, from, to, as: _meName(), ...(cr ? {pay: 'crypto'} : {})}""",
     r"""{day, book: 'mv', amount, comment, from, to, as: _meName()}"""),
    ("перевод криптой сверяется с наличными", r"""const low = mv.cr ? {have: fbCrHave(b.crypto || {}, day, mv.from)} :""", r"""const low = false ? {} :"""),
    ("перевод криптой из ЧП сверяется с карманом РП", r"""{have: fbCrHave(b.crypto || {}, day, mv.from)}""", r"""{have: fbCrHave(b.crypto || {}, day)}"""),
    ("«Криптой» при выбранной Барракуде счета не переставляет",
     r"""if(on && (FB.mv.from === 'b' || FB.mv.to === 'b')){ FB.mv.from = 'rp'; FB.mv.to = 'np'; }""", ""),
    ("повторное нажатие по выбранной вкладке перерисовывает форму",
     r"""if(!FB.mv || !!FB.mv.cr === !!on) return;""", r"""if(!FB.mv) return;"""),
    ("в «Криптой» показаны стопки сейфа",
     r"""+ (cr ? `<div class="rp-account-balances rp-two" role=""", r"""+ (false ? `<div class="rp-account-balances rp-two" role="""),
    ("у счетов «Откуда» и «Куда» в «Криптой» — остатки наличных",
     r"""key = k => cr ? k + '_cr' : k;""", r"""key = k => k;"""),
    ("кнопка перевода не говорит «криптой»",
     r"""else btn.innerHTML = `<span>Перевести${mv.cr ? ' криптой' : ''}<span""", r"""else btn.innerHTML = `<span>Перевести<span"""),
    ("подпись кнопки для чтения с экрана не говорит «криптой»",
     r"""aria-label="Перевести ${mv.cr ? 'криптой ' : ''}${FB_MV_T[mv.from]}""", r"""aria-label="Перевести ${FB_MV_T[mv.from]}"""),
    ("вопрос о прошедшем дне не называет крипту",
     r"""cr ? 'Перевод крипты между счетами' : 'Перевод между счетами'""", r"""'Перевод между счетами'"""),
    ("в итоге перевода не сказано «криптой»",
     r"""sub: `${FB_MV_T[from]} → ${FB_MV_T[to]}${cr ? ' · криптой' : ''}`,""", r"""sub: `${FB_MV_T[from]} → ${FB_MV_T[to]}`,"""),
    ("итог перевода показывает наличные стопки",
     r"""fbMoveDoneRows(bk, {id: res.id, day, comment, from, to, cr}),""", r"""fbMoveDoneRows(bk, {id: res.id, day, comment, from, to}),"""),
    ("после отмены форма возвращается наличной",
     r"""FB.mv = {from, to, amt: typed, cmt: comment, seen: true, cr};""", r"""FB.mv = {from, to, amt: typed, cmt: comment, seen: true};"""),
    ("на отказ «крипты нет» страница спрашивает «перевести всё равно?»",
     r"""'Откуда и куда — разные счета') : fbCrErr(e) || 'Не удалось перевести');""",
     r"""'Откуда и куда — разные счета') : fbCrErr(e) || 'Не удалось перевести'); if(p.error === 'no_crypto') await askDialog(fbCrErr(e), '', 'Перевести всё равно');"""),
    ("отказ «крипты нет» у перевода — без слов",
     r""": fbCrErr(e) || 'Не удалось перевести');""", r""": 'Не удалось перевести');"""),
    ("отказ «крипта — между РП и ЧП» — прежними словами",
     r"""(cr ? 'Крипта переводится между РП и ЧП' : 'Откуда и куда — разные счета')""", r"""'Откуда и куда — разные счета'"""),
    ("число в отказе рвётся между строками",
     r"""f = v => fmtUsdt(v).replace(/ /g, '\u00a0'), где =""", r"""f = v => fmtUsdt(v), где ="""),
    ("в отказе не назван карман ЧП",
     r"""где = p.pocket === 'np' ? 'ЧП' : 'РП'""", r"""где = 'РП'"""),
    ("история переводов не подписывает «криптой»",
     r"""${FB_MV_T[e.to] || '?'}${e.pay === 'crypto' ? ' · криптой' : ''}</div>""", r"""${FB_MV_T[e.to] || '?'}</div>"""),
    ("вопрос отмены не говорит, что вернётся крипта",
     r"""const cr = e.pay === 'crypto';      // крипта между карманами""", r"""const cr = false;      // крипта между карманами"""),
    ("в окне выбора счёта для крипты стоит Барракуда",
     r"""(cr ? ['rp', 'np'] : ['b', 'rp', 'np']).map(""", r"""(['b', 'rp', 'np']).map("""),
    ("строка крипты ЧП видна и без крипты",
     r"""id="fbNpCr"${s.np_cr ? '' : ' hidden'}>""", r"""id="fbNpCr">"""),
    ("строки крипты ЧП нет и с криптой",
     r"""id="fbNpCr"${s.np_cr ? '' : ' hidden'}>""", r"""id="fbNpCr" hidden>"""),
    ("«Чем» спрашивается и без крипты в ЧП",
     r"""const crOn = +(b.safe || {}).np_cr > 0 || a.pay === 'crypto';""", r"""const crOn = true;"""),
    ("«Чем» не спрашивается и с криптой в ЧП",
     r"""const crOn = +(b.safe || {}).np_cr > 0 || a.pay === 'crypto';""", r"""const crOn = false;"""),
    ("забранное криптой уходит без пометки «криптой»",
     r"""{day, book: 'np', amount, comment, who, line: '', as: _meName(), ...(cr ? {pay: 'crypto'} : {})}""",
     r"""{day, book: 'np', amount, comment, who, line: '', as: _meName()}"""),
    ("под заголовком «Выдать» всегда наличные ЧП",
     r"""a && a.pay === 'crypto' ? `ЧП криптой · ${fbFmt(s.np_cr)} AED` : `ЧП · ${fbFmt(s.np)} AED`""", r"""`ЧП · ${fbFmt(s.np)} AED`"""),
    ("кнопка «Выдать» не говорит «криптой»",
     r"""`Выдать${a.pay === 'crypto' ? ' криптой' : ''}${ok ?""", r"""`Выдать${ok ?"""),
    ("в итоге «Выдано» не сказано «криптой»",
     r"""sub: take ? (cr ? 'криптой' : '') :""", r"""sub: take ? '' :"""),
    ("итог «Выдано» показывает наличные ЧП",
     r"""x.cr ? ['На счёте ЧП криптой', fdAed(s.np_cr, 'safe.np_cr')] : ['На счёте ЧП', fdAed(s.np, 'safe.np')],""", r"""['На счёте ЧП', fdAed(s.np, 'safe.np')],"""),
    ("после отмены «Выдать» возвращается наличным",
     r"""fbNpAct(a.kind, {to, pay: a.pay, amt: typed,""", r"""fbNpAct(a.kind, {to, amt: typed,"""),
    # с 16 дек 2026 «в кармане меньше» у «Выдать» — вопрос «записать всё равно?» (fbCrSend), а не отказ
    ("в кармане ЧП меньше — вопрос не говорит, сколько есть",
     r"""`В ${p.pocket === 'np' ? 'ЧП' : 'РП'} криптой только ${walAed(p.have)} AED`""", r"""'Криптой не хватает'"""),
    ("в кармане ЧП меньше — молча пишет в минус, не спросив",
     r"""if(p.error === 'no_crypto' && !extra.force){""", r"""if(p.error === 'no_crypto' && !extra.force && false){"""),
    ("операции ЧП не подписывают переводы «криптой»",
     r"""const cr = e.pay === 'crypto' ? ' · криптой' : '';
      if(e.from === 'np')""", r"""const cr = '';
      if(e.from === 'np')"""),
    ("операции ЧП не подписывают забранное «криптой»",
     r"""t: `Выдали${e.pay === 'crypto' ? ' криптой' : ''}${e.who ?""", r"""t: `Выдали${e.who ?"""),
    # отчёт ДДС дня (переходник ddsDay, 17 дек 2026)
    ("крипта между карманами легла в отчёт наличными",
     "    if(e.pay === 'crypto'){\n      const fa = e.from === 'rp' && e.to === 'np' ? 'rpCoin'",
     "    if(false){\n      const fa = e.from === 'rp' && e.to === 'np' ? 'rpCoin'"),
    ("забранное криптой легло в отчёт наличными ЧП−",
     r"""one(ddsT(e.at), 4, e.pay === 'crypto' ? 'profitCoin' : 'profit', -F(e.amount),""",
     r"""one(ddsT(e.at), 4, 'profit', -F(e.amount),"""),
    ("перевод в наличную РП лёг в «РП+», а не в «Доп РП+»",
     r"""note: o.note, plus: 'Доп РП+'})]);""", r"""note: o.note})]);"""),
)


def поломки_страницы(данные):
    """То же для страницы: испорченное правило её кода пункты раздела К обязаны поймать."""
    print("── Н. Пункты страницы ловят испорченное правило её кода ──────────")
    чистая = open(СТРАНИЦА, encoding="utf-8").read()
    for имя, a, b in ПОРЧИ_СТРАНИЦЫ:
        if чистая.count(a) != 1:
            eq(f"образец порчи встречается на странице один раз: {имя}", чистая.count(a), 1)
            continue
        до = len(FAIL)
        ТИХО[0] = True
        try:
            r, src, части = страница(данные, чистая.replace(a, b))
            if r:
                сверка(r, src, части)
            поймано = len(FAIL) - до
        finally:
            del FAIL[до:]
            ТИХО[0] = False
        eq(f"пойман ({поймано}): {имя}", поймано > 0, True)


async def main():
    данные = await сценарий()
    r, src, части = страница(данные)
    if r:
        сверка(r, src, части)
        await обратно(r)
    if not FAIL:
        await поломки()
        поломки_страницы(данные)
    else:
        print("── М. порчи не гонялись: сценарий не прошёл ──")
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
