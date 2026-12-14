"""Стенд «крипта в РП»: настоящие finance_routes, wallet_routes и crypto_book
поверх базы в памяти и выдуманного кошелька; страница STAR — настоящая, из
каталога owner. Экран проверяется настоящим путём: нажал → запрос → пересчёт.

    python3 tools/crypto_stand_server.py [port]         # по умолчанию 8791

С 12 дек 2026 крипта по заказам — сразу за РП (карман «на кошельке»), без
подтверждения дня, и вся она — РП+ своего дня, больше она нормы или нет: на
следующие дни ничего не откладывается, назавтра счёт с нуля; наличными в РП+
предлагается то, чего крипте дня до нормы не хватило; делятся только наличные.
Крипту переводят между карманами РП и ЧП («Перевод» → «Криптой»), из ЧП её
забирают («ЧП» → «Забрать» → «Криптой»).
Стенд начинает учёт за три дня до сегодня и кладёт заказы из примера
владельца: в первый день криптой 11 350 (7 450 целиком и 3 900 частью
комбинированного), во второй 7 000, в третий ничего, сегодня 400; норма дня
8 000. Районы за эти дни на стенде считаются сдавшими выручку (замок сбора не
об этом).

GET /stand/order?aed=3000&day=YYYY-MM-DD — «заказ оплатили криптой» (день по
умолчанию — сегодня). Выдуманный кошелёк: GET /stand/inflow?aed=2000 — «пришло
на кошелёк» (в наших дирхамах), GET /stand/out?aed=500 — «с кошелька ушло»: на
карманы РП и ЧП они не влияют, только на экран кошелька. Суммы выдуманы.

GET /stand/case?name=dec9 — вместо примера кладёт проверочный случай с сервера
(владелец, 12 дек 2026, со снимком «Распределение · 9 декабря»: «но подожди 9
же 6920 крипты пришло а распределять пишет 1736»): учёт с 8 декабря 2026,
сегодня — 12 декабря (день стенда закреплён), норма 8 700, дни не подтверждены;
крипта по заказам 8–11 декабря — 11 350, 6 920, 3 000 и 1 900; «РП−» криптой
9-го — 2 427, 400 и 3 250; 11-го два «Доп. РП+ из крипты» — 12 000 и 734,
записью прежнего вида («из свободной крипты»); ещё пять расходов криптой на
10 810 стоят 6 декабря, до начала учёта (в журнале сервера они созданы 8-м
числом, 9 декабря владелец попросил перенести расходы 8-го на 6-е): в «РП−»
они видны, из кармана РП не уходят — в кармане 4 359. Набор восстановлен по
журналу сервера, базу никто не читал; наличные 9-го (16 850) — со снимка,
наличные остальных дней и 12 декабря выдуманы; кошелёк пуст.
GET /stand/case?name=dec11 — тот же случай, но наличные 11 декабря — со снимка
владельца от 12 дек 2026, 21:56 («Распределение · Вчера, 11 декабря»: По
приложению 25 072 · Барракуда 12 536 · РП криптой 1 900 · РП наличными 6 800 ·
ЧП за день 5 736; «сделай так чтобы распределение округляло барракуду до
500/1000 в большую стооону / допустим если 12340 - то пусть предлагает сразу
12500 / если 12549 - пусть сразу 13000»): на этом наборе у 11 декабря
Барракуда 13 000 и ЧП за день 5 272, у 9 декабря — 8 500 вместо 8 425.
GET /stand/case?name=example — обратно пример. То же при запуске:
python3 tools/crypto_stand_server.py 8791 dec9 (или dec11).

GET /stand/book?on=1 — остаток по отчёту держателя идёт в книгу крипты, как в
бою с 18 окт 2026 (выключатель wallet_ledger.BOOK_KEY): «Кошелёк» показывает
«Остаток по отчёту» = последняя строка отчёта + приход по сети после неё −
записи криптой после неё, а не то, что лежит на адресе; on=0 — обратно.
Смена набора (/stand/case) выключатель сбрасывает.
"""
import asyncio, os, sys, time, logging
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""                           # до импорта кода проекта: стенд не ходит ни в базу, ни в телеграм
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
logging.basicConfig(level=logging.WARNING)
from aiohttp import web                                            # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402
import owner_auth                                                  # noqa: E402
owner_auth.require_owner = lambda h: h            # стенд: без initData (как fb_stand_server)
import db, rates, backdate, tron, pay_notify                       # noqa: E402
import finance_routes as fr, wallet_routes as wr, crypto_book as cb   # noqa: E402

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8791
CASE = sys.argv[2] if len(sys.argv) > 2 else "example"
W = {"bal": 0.0, "tr": [], "n": 0}
_BIZ_DAY = fr._biz_day                            # настоящий «сегодня»; случай dec9 закрепляет свой день


def move(aed, вход=True):
    W["n"] += 1
    usdt = round(aed / 3.5, 6)
    W["bal"] = round(W["bal"] + (usdt if вход else -usdt), 6)
    W["tr"].append({"txid": f"stand{W['n']:04d}{'a' * 40}", "amount": usdt, "in": вход,
                    "peer": "TStandClient00000000000000000000001", "ts": int(time.time() * 1000)})


async def seed():
    fr._biz_day = _BIZ_DAY
    W.update(bal=0.0, tr=[], n=0); W.pop("report", None)
    db._db = AsyncMongoMockClient()["crypto_stand"]

    async def _курс():
        return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.67}]}
    rates.get_rates = _курс

    async def _молча(*a, **k):
        return None
    backdate.notify = _молча
    pay_notify.tell_safe = _молча
    wr.TRON_RECEIVE_ADDRESS = "TStandWallet0000000000000000000001"

    async def _old():
        return []
    wr.old_addresses = _old

    async def _bal(a):
        return {"usdt": W["bal"], "trx": 12.5, "unknown": False}

    async def _tr(a, limit=200, pages=6, min_ts=0):
        return [dict(t) for t in sorted(W["tr"], key=lambda t: -t["ts"]) if t["ts"] >= min_ts]
    tron.get_balance, tron.get_transfers = _bal, _tr
    async def _сдали(day, *a, **k):               # замок сбора: районы выручку сдали
        return [], []
    fr._cash_wait = _сдали
    from datetime import datetime, timedelta
    import fin_start
    today = fr._biz_day()
    month = today[:7]
    день = lambda k: (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=k)).strftime("%Y-%m-%d")
    for m in {день(3)[:7], month}:
        await db.fin_month_set(m, {"norm": 8000})
    await fin_start.set_day(день(3), "стенд")
    await cb.sync()                                   # книга заведена: открытие 0
    await asyncio.sleep(0.01)
    n = 0
    for d in fr._month_days(month):
        if d > today:
            break
        n += 1
        await db._db.orders.insert_one({"order_id": f"S{n}", "timestamp": f"{d}T14:00:00", "status": "delivered",
                                        "total": 38000 + 1500 * n, "tip": 0, "office_id": "jvc"})
    # крипта по заказам — пример владельца: 11 350, на следующий день ещё 7 000
    for k, сумма, ещё in ((3, 7450, {"payment_method": "crypto", "paid": True}),
                          (3, 9350, {"payment_method": "cash", "pay_parts": {"cash": 5450, "crypto": 3900, "transfer": 0}}),
                          (2, 4430, {"payment_method": "crypto", "paid": True}),
                          (2, 5300, {"payment_method": "cash", "pay_parts": {"cash": 2730, "crypto": 2570, "transfer": 0}}),
                          (0, 400, {"payment_method": "crypto", "paid": True})):
        await order(сумма, день(k), **ещё)
    move(1000)
    await cb.sync()
    try:
        await seed_report()
    except Exception as e:                            # noqa: BLE001 — отчёт стенду не обязателен
        logging.warning(f"[stand] отчёт кошелька не загружен: {e}")


async def seed_dec9(нал11=20000):
    """Проверочный случай с сервера (см. описание стенда): записи прежнего вида, дни не подтверждены.
    нал11 — наличные 11 декабря: 20 000 выдуманы, 25 072 — со снимка владельца (случай dec11)."""
    from datetime import datetime, timezone
    import fin_start
    Д6, Д8, Д9, Д10, Д11, Д12 = (f"2026-12-{n:02d}" for n in (6, 8, 9, 10, 11, 12))
    fr._biz_day = lambda *a, **k: Д12
    W.update(bal=0.0, tr=[], n=0); W.pop("report", None)
    db._db = AsyncMongoMockClient()["crypto_stand_dec9"]
    await db.fin_month_set("2026-12", {"norm": 8700})
    await fin_start.set_day(Д8, "стенд")
    await cb.sync()                                   # книга заведена: открытие 0
    await asyncio.sleep(0.01)
    # наличные: 9-го — со снимка владельца; остальные дни и сегодня выдуманы
    for n, (d, сумма) in enumerate(((Д8, 30000), (Д9, 16850), (Д10, 20000), (Д11, нал11), (Д12, 24000))):
        await db._db.orders.insert_one({"order_id": f"N{n}", "timestamp": f"{d}T14:00:00", "status": "delivered",
                                        "total": сумма, "tip": 0, "office_id": "jvc"})
    for d, сумма in ((Д8, 11350), (Д9, 6920), (Д10, 3000), (Д11, 1900)):
        await order(сумма, d)
    когда = lambda d, час: datetime.strptime(d, "%Y-%m-%d").replace(hour=час, tzinfo=timezone.utc)
    # пять расходов на 10 810 — 6 декабря, до начала учёта: 9 дек владелец попросил перенести на него расходы 8-го
    for i, (d, сумма) in enumerate(((Д6, 9000), (Д6, 650), (Д6, 1000), (Д6, 100), (Д6, 60), (Д9, 2427), (Д9, 400), (Д9, 3250))):
        await db._db.fin_entries.insert_one({"_id": f"dec9-rp-{i}", "day": d, "book": "rp", "amount": сумма, "pay": "crypto",
                                             "cr_free": 0.0, "cr_rp": float(сумма), "comment": "расход криптой", "who": "", "line": "",
                                             "kind": "", "by": "Старший", "at": когда(d, 12), "photo": False})
    for i, сумма in enumerate((12000, 734)):
        await db._db.fin_entries.insert_one({"_id": f"dec9-in-{i}", "day": Д11, "book": "in", "amount": сумма, "src": "crypto",
                                             "cr_free": float(сумма), "cr_rp": 0.0, "comment": "из крипты", "who": "", "line": "",
                                             "kind": "", "by": "Старший", "at": когда(Д11, 15), "photo": False})
    await cb.sync()
    wr._drop_cache()


async def h_case(request):
    """GET /stand/case?name=dec9|dec11|example — сменить набор стенда на ходу."""
    name = request.query.get("name") or "example"
    if name not in ("example", "dec9", "dec11"):
        return web.json_response({"error": "bad_case"}, status=400)
    await (seed_dec9() if name == "dec9" else seed_dec9(25072) if name == "dec11" else seed())
    wr._drop_cache()
    st = await cb.state()
    return web.json_response({"ok": True, "case": name, "today": fr._biz_day(), "rp": st.get("rp"), "np": st.get("np")})


async def order(aed, day, **ещё):
    """Заказ с криптой: доставлен в день day."""
    W["n"] += 1
    await db._db.orders.insert_one({"order_id": f"C{W['n']}", "timestamp": f"{day}T15:{W['n'] % 60:02d}:00",
                                    "status": "delivered", "total": int(aed), "tip": 0, "office_id": "jvc",
                                    **(ещё or {"payment_method": "crypto", "paid": True})})


async def seed_report():
    """Отчёт владельца кошелька (12 окт 2026): статьи как в бою, переводы в
    сети под приходы отчёта, сам отчёт — через настоящую ручку."""
    import base64, json
    from datetime import datetime, timezone, timedelta
    from aiohttp.test_utils import make_mocked_request
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    from wallet_report_fixture import ОПЕРАЦИИ, отчёт_xlsx
    month = fr._biz_day()[:7]
    import secrets
    for i, (имя, kind, group) in enumerate((("Билеты", "pool", ""), ("Бензин", "pool", ""), ("Визы", "pool", ""),
                                            ("Хоз. нужды", "pool", "home"), ("Покупка", "pool", "sim"),
                                            ("Пополнение", "pool", "sim"), ("Что-то ещё", "pool", ""))):
        await db.fin_budget_set({"_id": secrets.token_hex(4), "month": month, "name": имя, "plan": 1500, "due": 0,
                                 "note": "", "kind": kind, "group": group, "cur": "AED", "period": 1, "next": "",
                                 "span": 0, "ord": 10 + i, "by": ""})
    DUBAI = timezone(timedelta(hours=4))
    for op in ОПЕРАЦИИ:
        if op[2] != "Приход от клиента":
            continue
        когда = datetime.strptime(op[1], "%d.%m.%Y %H:%M").replace(tzinfo=DUBAI)
        W["n"] += 1
        W["tr"].append({"txid": f"rep{W['n']:04d}{'b' * 40}", "amount": float(op[4]), "in": True,
                        "peer": "TStandClient00000000000000000000002", "ts": int(когда.timestamp() * 1000) + 15000})
    await cb.sync()
    r = make_mocked_request("POST", "/api/owner/wallet/report"); r["owner_id"] = 1
    r._read_bytes = json.dumps({"name": "crypto_wallet_report_stand.xlsx", "as": "Владелец",
                                "data": base64.b64encode(отчёт_xlsx()).decode()}).encode()
    h = wr.handle_report
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    resp = await h(r)
    W["report"] = json.loads(resp.text)
    wr._drop_cache()


async def h_inflow(request):
    move(float(request.query.get("aed") or 1000))
    await asyncio.sleep(0.01)
    r = await cb.sync()
    wr._drop_cache()
    return web.json_response({"ok": True, **r, "state": {k: v for k, v in (await cb.state()).items() if k != "by_day"}})


async def h_order(request):
    day = request.query.get("day") or fr._biz_day()
    await order(float(request.query.get("aed") or 1000), day)
    wr._drop_cache()
    st = await cb.state()
    return web.json_response({"ok": True, "day": day, "orders": st.get("orders"), "rp": st.get("rp"), "np": st.get("np")})


async def h_out(request):
    move(float(request.query.get("aed") or 500), False)
    await asyncio.sleep(0.01)
    await cb.sync(); wr._drop_cache()
    return web.json_response({"ok": True})


async def h_book(request):
    """GET /stand/book?on=1 — остаток по отчёту держателя идёт в книгу крипты (как в бою); on=0 — обратно."""
    import wallet_ledger
    on = (request.query.get("on") or "1") not in ("0", "false", "no")
    await db.setting_set(wallet_ledger.BOOK_KEY, {"on": on})
    wr._drop_cache()
    st = await cb.state()
    return web.json_response({"ok": True, "on": on, "src": st.get("src"), "wallet": st.get("wallet"), "chain": st.get("chain"),
                              "report": st.get("report")})


async def h_report(request):
    """Ответ последней загрузки отчёта — экрану «Отчёт кошелька» стенда."""
    return web.json_response(W.get("report") or {})


async def h_any(request):
    return web.json_response({"error": "stand"}, status=404)


def main():
    app = web.Application(client_max_size=20 * 1024 * 1024)

    async def _start(app):
        await seed()                                  # подмены сети и бота ставит он; случай dec9 — поверх
        if CASE in ("dec9", "dec11"):
            await seed_dec9(25072 if CASE == "dec11" else 20000)
    app.on_startup.append(_start)
    fr.setup(app); wr.setup(app)
    app.router.add_get("/stand/inflow", h_inflow)
    app.router.add_get("/stand/order", h_order)
    app.router.add_get("/stand/out", h_out)
    app.router.add_get("/stand/report", h_report)
    app.router.add_get("/stand/book", h_book)
    app.router.add_get("/stand/case", h_case)
    app.router.add_route("*", "/api/{tail:.*}", h_any)
    app.router.add_get("/", lambda r: web.FileResponse(os.path.join(ROOT, "owner", "index.html")))
    app.router.add_static("/", os.path.join(ROOT, "owner"))
    web.run_app(app, host="127.0.0.1", port=PORT, print=None)


if __name__ == "__main__":
    main()
