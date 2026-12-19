"""Стенд «Выручка» → «Сбор»: настоящий STAR поверх настоящих ручек (owner и остальных модулей,
как их монтирует api_server) на базе в памяти. Люди и деньги ВЫДУМАНЫ, районы настоящие.

    python3 tools/collection_stand_server.py [port]      # по умолчанию 8851

Районы при запуске — как на снимке владельца от 12 дек 2026: B1 и B5 — смена идёт, получать
нечего; B2 — смены нет, получать нечего; B3 — смена идёт, не забран вчерашний день; B4 — смена
закрыта, не забраны два дня (6 160 AED, чаевые 100).

    /stand/reset        вернуть районы к виду при запуске (отметки сбора сняты)

    python3 tools/collection_stand_server.py 8851 bar    # раскладка «Распределение»

Раскладка bar — снимок владельца от 12 дек 2026, 21:56 («Распределение · Вчера»: По приложению
25 072 · Барракуда 12 536 · РП криптой 1 900 · РП наличными 6 800 · ЧП за день 5 736; «сделай так
чтобы распределение округляло барракуду до 500/1000 в большую стооону»): вчера два района, B3 и
B4, сдали наличными по 12 536 (25 072), криптой за вчера 1 900, норма РП+ 8 700, сегодня смен
нет; выручка за вчера ещё не получена — её получают на «Сборе», потом день встаёт на этапе
«Распределение», оттуда открывается экран «Распределение» дня. Кошелёк пуст, в сеть стенд не ходит.

    python3 tools/collection_stand_server.py 8851 hist   # раскладка «История сбора»

Раскладка hist — для страницы расклада записи (владелец, 13 дек 2026: «сделай так чтобы в истории
сбора можно было смотереть весь расклад чтобы не возвращать выручу обратно»): выручка уже собрана,
в «Истории сбора» три «Получил» и один «Вернул». B4 — получил за два дня: у водителей расходы
(заправка с чеком, отклонённая парковка, мойка безналом, расход, что ждёт согласования), чаевые,
сверка у одного сошлась, за вчера вписано «сдали по факту» с остатком; B3 — получил за вчера,
расходов нет, один заказ оплачен долларами, один уехал в долг; B2 — получил за вчера и вернул;
B1 и B5 — смена идёт. «Получил» ставит настоящая
функция сервера (cash_receive), «Вернул» — тоже настоящая (cash_back), остальное — теми же
записями, что пишут ручки.

На ней же видно «Вернуть» у района без своих денег за день страницы (дыра, найденная 13 дек
2026): у B3 и B4 за сегодня денег нет, «Получил» забрал перенос. «История» → «Вернуть» у B3 —
на «Сборе» у B3 снова сумма и «Получил за …»; нажали — снова «Выручка собрана». B2 при запуске
уже возвращён: у него сумма и «Получил за …».

    /stand/late         раскладка hist: уже после сбора водитель B4 внёс за вчера расход наличными
                        (парковка 25) — он ждёт согласования; со страницы расклада путь к нему:
                        водитель → «Расходы ждут согласования» → «Расходы смены» и назад по шагам

    python3 tools/collection_stand_server.py 8851 hist2  # раскладка «История выручки» по дням

Раскладка hist2 — «История выручки» одна, по дням (владелец, 19 дек 2026: «придумай, как хитро
их объединить в одну историю»): шесть дней с начала учёта, у каждого сбор и распределение в своём
состоянии (см. расставить_дни).

STAR: http://127.0.0.1:8851/owner/  → «Учёт» → «Выручка»

Вход без Telegram: владелец — учётная запись 1. Стенд никому ничего не шлёт: токены ботов и
списки получателей гасятся до импорта (каталог выше рабочего дерева может держать .env, его
подхватывает load_dotenv), сторожа заказов не запускаются.
"""
import json, os, sys, logging
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN", "AMBAR_MANAGER_IDS", "AMBAR_DRIVER_IDS", "AMBAR_OPERATOR_IDS",
           "AMBAR_SENIOR_STAR_IDS", "AMBAR_DEVICE_IDS"):
    os.environ[_k] = ""                              # пусто, но задано: .env такое не перекроет
os.environ["AMBAR_OWNER_IDS"] = "1"
logging.basicConfig(level=logging.WARNING)
from datetime import datetime, timedelta, timezone                 # noqa: E402
from functools import wraps                                        # noqa: E402
from aiohttp import web                                            # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402

# Состав из кода — выдуманный, до того как его прочтёт кто-то ещё.
import config_staff as staff                                       # noqa: E402
СОСТАВ = [
    {"district": "jvc",     "operator": "Олеся", "drivers": ["Артём", "Богдан"]},
    {"district": "bbay",    "operator": "Жанна", "drivers": ["Денис", "Егор", "Захар"]},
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


def _стенд_владелец(handler):
    """Вход без Telegram: вне его initData пустая, а пустой хвост заголовка «tma » браузер срезает."""
    @wraps(handler)
    async def wrapped(request):
        if request.method == "OPTIONS":
            return web.Response(status=200, headers=owner_auth.CORS_HEADERS)
        request["owner_id"] = 1; request["owner_user"] = {"id": 1, "first_name": "Стенд"}; request["is_owner"] = True
        return await handler(request)
    return wrapped


owner_auth.require_owner = _стенд_владелец
import bizday, db, backdate                                        # noqa: E402

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8851
CASE = sys.argv[2] if len(sys.argv) > 2 else ""          # "bar" — «Распределение», "hist" — «История сбора», "hist2" — «История выручки» по дням (см. шапку)
MODULES = ["owner_routes", "broadcast_routes", "stock_routes", "expense_routes", "qr_routes", "wallet_routes",
           "clients_routes", "stock_value", "finance_routes", "trainee_routes", "rates", "supply_routes",
           "operator_routes"]
NOTES = []


async def _заказ(n, day, office, driver, total, tip=0, **ещё):
    at = bizday.day_start(day) + timedelta(hours=9, minutes=n)
    await db._db.orders.insert_one({"order_id": f"stand-{n}", "office_id": office, "status": "delivered",
                                    "total": total, "tip": tip, "payment_method": "cash", "day": day,
                                    "driver": driver, "timestamp": at.astimezone(timezone.utc).isoformat(),
                                    "delivered_at": at.astimezone(timezone.utc).isoformat(), **ещё})


async def расставить():
    """Районы как на снимке владельца (см. шапку файла)."""
    d = db._db
    for c in ("orders", "shift_opens", "shift_days", "driver_days", "checklist", "cash_events"):
        await d[c].delete_many({})
    if hasattr(db, "_ORDERS_WIN"):
        db._ORDERS_WIN.clear()                           # окно заказов держится в памяти
    today = bizday.biz_day()
    d1 = (bizday.day_start(today) - timedelta(days=1)).strftime("%Y-%m-%d")
    d0 = (bizday.day_start(today) - timedelta(days=2)).strftime("%Y-%m-%d")
    now = datetime.now(timezone.utc)
    for oid in ("jvc", "silicon", "tecom"):              # смена идёт
        s = next(x for x in СОСТАВ if x["district"] == oid)
        await db.shift_open(today, oid, {"opened_at": now, "operator": s["operator"],
                                         "drivers": {n: True for n in s["drivers"]}})
        for n in s["drivers"]:
            await db.save_driver_day(today, n, {"working": True, "shift_open_at": now, "shift_close_at": None})
    await _заказ(1, d1, "silicon", "Игнат", 1450)
    await _заказ(2, d1, "silicon", "Кирилл", 990)
    await _заказ(3, d0, "alguses", "Лев", 2060, tip=40)
    await _заказ(4, d1, "alguses", "Лев", 2050, tip=60)
    await _заказ(5, d1, "alguses", "Матвей", 2150)
    return {"today": today, "carry": [d1, d0]}


async def расставить_распределение():
    """Раскладка bar (см. шапку файла): вчера — 25 072 наличными с двух районов и 1 900 криптой, норма 8 700."""
    import crypto_book as cb, fin_start, pay_notify, rates, tron, wallet_routes as wr
    d = db._db
    for c in ("orders", "shift_opens", "shift_days", "driver_days", "checklist", "cash_events", "fin_days",
              "dist_events", "fin_entries", "crypto_moves"):
        await d[c].delete_many({})
    if hasattr(db, "_ORDERS_WIN"):
        db._ORDERS_WIN.clear()                           # окно заказов держится в памяти

    async def _курс(*a, **k):                            # без сети; ручка курсов зовёт с force
        return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.67}]}
    async def _молча(*a, **k):
        return None
    async def _old():
        return []
    async def _bal(a):
        return {"usdt": 0.0, "trx": 0.0, "unknown": False}
    async def _tr(a, limit=200, pages=6, min_ts=0):
        return []
    rates.get_rates = _курс
    pay_notify.tell_safe = _молча
    wr.TRON_RECEIVE_ADDRESS = "TStandWallet0000000000000000000001"
    wr.old_addresses = _old
    tron.get_balance, tron.get_transfers = _bal, _tr

    today = bizday.biz_day()
    день = lambda k: (bizday.day_start(today) - timedelta(days=k)).strftime("%Y-%m-%d")
    d1 = день(1)
    for m in {день(4)[:7], today[:7]}:
        await db.fin_month_set(m, {"norm": 8700})
    await fin_start.set_day(день(4), "стенд")
    await cb.sync()                                      # книга крипты заведена: открытие 0
    await _заказ(1, d1, "silicon", "Игнат", 7300)
    await _заказ(2, d1, "silicon", "Кирилл", 5236)
    await _заказ(3, d1, "alguses", "Лев", 6000)
    await _заказ(4, d1, "alguses", "Матвей", 6536)
    await _заказ(5, d1, "silicon", "Игнат", 1900, payment_method="crypto", paid=True)
    await cb.sync()
    wr._drop_cache()
    return {"today": today, "carry": [d1], "case": "bar"}


async def расставить_историю():
    """Раскладка hist (см. шапку файла): выручка собрана, в «Истории сбора» записи с расходами и фактом."""
    import owner_routes as own
    d = db._db
    for c in ("orders", "shift_opens", "shift_days", "driver_days", "checklist", "cash_events", "shift_recon"):
        await d[c].delete_many({})
    if hasattr(db, "_ORDERS_WIN"):
        db._ORDERS_WIN.clear()                           # окно заказов держится в памяти
    today = bizday.biz_day()
    день = lambda k: (bizday.day_start(today) - timedelta(days=k)).strftime("%Y-%m-%d")
    d1, d2 = день(1), день(2)
    now = datetime.now(timezone.utc)
    час = lambda day, h, m=0: (bizday.day_start(day) + timedelta(hours=h, minutes=m)).astimezone(timezone.utc).isoformat()
    for oid in ("jvc", "tecom"):                         # смена идёт
        s = next(x for x in СОСТАВ if x["district"] == oid)
        await db.shift_open(today, oid, {"opened_at": now, "operator": s["operator"],
                                         "drivers": {n: True for n in s["drivers"]}})
        for n in s["drivers"]:
            await db.save_driver_day(today, n, {"working": True, "shift_open_at": now, "shift_close_at": None})
    # B4, позавчера: два водителя, чаевые 40, расходы — заправка с чеком, отклонённая парковка, мойка безналом
    await _заказ(1, d2, "alguses", "Лев", 2060, tip=40)
    await _заказ(2, d2, "alguses", "Лев", 1200)
    await _заказ(3, d2, "alguses", "Матвей", 1750)
    await db.save_driver_day(d2, "Лев", {"working": True, "shift_open_at": час(d2, 8), "shift_close_at": час(d2, 20), "extras": [
        {"id": "h1", "amount": 120, "comment": "ENOC", "kind": "fuel", "kind_t": "Заправка", "status": "approved",
         "pay": "cash", "photo": True, "at": час(d2, 11, 5)},
        {"id": "h2", "amount": 20, "comment": "у Dusit", "kind": "parking", "kind_t": "Парковка", "status": "rejected",
         "pay": "cash", "decided_note": "без чека", "at": час(d2, 13, 10)}]})
    await db.save_driver_day(d2, "Матвей", {"working": True, "shift_open_at": час(d2, 8), "shift_close_at": час(d2, 20), "extras": [
        {"id": "h3", "amount": 60, "comment": "", "kind": "wash", "kind_t": "Мойка", "status": "approved",
         "pay": "card", "photo": True, "at": час(d2, 15, 40)}]})
    # B4, вчера: чаевые 60, заправка наличными и расход, что ещё ждёт согласования
    await _заказ(4, d1, "alguses", "Лев", 2050, tip=60)
    await _заказ(5, d1, "alguses", "Матвей", 2150)
    await db.save_driver_day(d1, "Лев", {"working": True, "shift_open_at": час(d1, 8), "shift_close_at": час(d1, 20), "extras": []})
    await db.save_driver_day(d1, "Матвей", {"working": True, "shift_open_at": час(d1, 8), "shift_close_at": час(d1, 20), "extras": [
        {"id": "h4", "amount": 150, "comment": "ADNOC", "kind": "fuel", "kind_t": "Заправка", "status": "approved",
         "pay": "cash", "photo": True, "at": час(d1, 12, 30)},
        {"id": "h5", "amount": 35, "comment": "Salik", "kind": "other", "kind_t": "Что-то ещё", "status": "pending",
         "pay": "card", "at": час(d1, 16, 0)}]})
    # B3 и B2, вчера: без записей дня — расходов нет; в B3 один заказ оплачен долларами, один уехал в долг
    await _заказ(6, d1, "silicon", "Игнат", 1450)
    await _заказ(7, d1, "silicon", "Кирилл", 990)
    await _заказ(9, d1, "silicon", "Игнат", 367, settle={"taken": 367, "fx": {"code": "USD", "amount": 100}})
    await _заказ(10, d1, "silicon", "Кирилл", 300, payment_method="debt")
    await _заказ(8, d1, "bbay", "Денис", 800)
    # сверка: у Льва за позавчера сошлось
    cr = await own.cash_round(today)
    b4 = next(x for x in cr["districts"] if x["id"] == "alguses")
    c2 = next(c for c in b4["carry"] if c["day"] == d2)
    lev = next(r for r in c2["recon"] if r["name"] == "Лев")
    await db.recon_put(d2, "Лев", {"district": "alguses", "cash": lev["cash_app"], "ok": [1, 2, 3], "confirmed": True,
                                   "confirmed_at": час(d2, 20, 5)})
    # «сдали по факту» за вчера — на сотню меньше приложения (как пишет ручка cash-round/fact)
    c1 = next(c for c in b4["carry"] if c["day"] == d1)
    await db.checklist_put(d1, "cashfact:alguses", {"fact": c1["hand"] - 100, "gap": -100, "by": "1"})
    # «Получил» — настоящей функцией сервера; B2 потом вернули — тоже настоящей, той, что зовёт
    # ручка cash-round/back: с днём снимаются отметки дней без денег, и B2 на «Сборе» снова к получению
    for oid in ("bbay", "silicon", "alguses"):
        await own.cash_receive(today, oid, True, "1", "", "Савва")
    await own.cash_back("bbay", today, [d1], "1", "Савва")
    return {"today": today, "carry": [d1, d2], "case": "hist"}


async def расставить_дни():
    """Раскладка hist2 — «История выручки» по дням (19 дек 2026): учёт с дня −6, в
    каждом дне сбор и распределение в своём состоянии. −6: B3 и B4 получены, распределено; −5: B4
    получен, распределили и вернули к распределению; −4: B2 и B3 получены, B5 — нет (ждём выручку);
    −3: B3 и B4 получены, распределено, крипта дня 1 900; −2: выручки нет (в истории дня нет); вчера:
    B2, B3, B4 получены, не распределено; сегодня: B1 и B5 — смена идёт, B4 закрыт и получен. «Получил»
    — настоящей функцией сервера (cash_receive, «за день»), время нажатия — ночью после дня;
    подтверждение и возврат распределения — теми же записями, что пишут ручки (fin_days и журнал)."""
    import crypto_book as cb, fin_start, finance_routes as fr, owner_routes as own, pay_notify, rates, tron, wallet_routes as wr
    d = db._db
    for c in ("orders", "shift_opens", "shift_days", "driver_days", "checklist", "cash_events", "fin_days",
              "dist_events", "fin_entries", "crypto_moves", "shift_recon"):
        await d[c].delete_many({})
    if hasattr(db, "_ORDERS_WIN"):
        db._ORDERS_WIN.clear()                           # окно заказов держится в памяти

    async def _курс(*a, **k):
        return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.67}]}
    async def _молча(*a, **k):
        return None
    async def _old():
        return []
    async def _bal(a):
        return {"usdt": 0.0, "trx": 0.0, "unknown": False}
    async def _tr(a, limit=200, pages=6, min_ts=0):
        return []
    rates.get_rates = _курс
    pay_notify.tell_safe = _молча
    wr.TRON_RECEIVE_ADDRESS = "TStandWallet0000000000000000000001"
    wr.old_addresses = _old
    tron.get_balance, tron.get_transfers = _bal, _tr

    today = bizday.biz_day()
    день = lambda k: (bizday.day_start(today) - timedelta(days=k)).strftime("%Y-%m-%d")
    ночью = lambda day, m=0: bizday.day_start(day) + timedelta(hours=17, minutes=m)   # ~03:00 по Дубаю следующей ночи
    for m in {день(6)[:7], today[:7]}:
        await db.fin_month_set(m, {"norm": 8700})
    await fin_start.set_day(день(6), "стенд")
    await cb.sync()
    n = [0]
    async def заказ(day, office, driver, total, **k):
        n[0] += 1
        await _заказ(n[0], day, office, driver, total, **k)
    await заказ(день(6), "silicon", "Игнат", 4200, tip=50)
    await заказ(день(6), "alguses", "Лев", 3800)
    await заказ(день(5), "alguses", "Матвей", 5100, tip=80)
    await заказ(день(4), "silicon", "Кирилл", 2600)
    await заказ(день(4), "bbay", "Денис", 1900)
    await заказ(день(4), "tecom", "Виктор", 3300, tip=30)
    await заказ(день(3), "silicon", "Игнат", 2750)
    await заказ(день(3), "alguses", "Лев", 4460, tip=40)
    await заказ(день(3), "alguses", "Матвей", 1900, payment_method="crypto", paid=True)
    await заказ(день(1), "bbay", "Егор", 2150)
    await заказ(день(1), "silicon", "Кирилл", 3020, tip=20)
    await заказ(день(1), "alguses", "Лев", 2880)
    await заказ(today, "alguses", "Матвей", 1640)
    await cb.sync()
    now = datetime.now(timezone.utc)
    for oid in ("jvc", "tecom"):                         # смена идёт
        s = next(x for x in СОСТАВ if x["district"] == oid)
        await db.shift_open(today, oid, {"opened_at": now, "operator": s["operator"],
                                         "drivers": {nm: True for nm in s["drivers"]}})
        for nm in s["drivers"]:
            await db.save_driver_day(today, nm, {"working": True, "shift_open_at": now, "shift_close_at": None})

    async def получил(day, oid, m, кто="Савва"):
        await own.cash_receive(today, oid, True, "1", day, кто)
        at = (ночью(day, m) if day != today else now - timedelta(minutes=m)).astimezone(timezone.utc).isoformat()
        await d.cash_events.update_many({"district": oid, "days": day, "kind": "got"}, {"$set": {"at": at}})
        mk = ((await db.checklist_many([day])).get(day) or {}).get(f"cash:{oid}") or {}
        await db.checklist_put(day, f"cash:{oid}", {**mk, "at": at})
    for day, oid, m in ((день(6), "silicon", 2), (день(6), "alguses", 9), (день(5), "alguses", 4),
                        (день(4), "silicon", 1), (день(4), "bbay", 6), (день(3), "silicon", 3), (день(3), "alguses", 7),
                        (день(1), "bbay", 2), (день(1), "silicon", 5), (день(1), "alguses", 11), (today, "alguses", 15)):
        await получил(day, oid, m)

    async def распределил(day, aside, collected, m=30):
        at = ночью(day, m).astimezone(timezone.utc)
        await db.fin_day_set(day, {"aside": aside, "collected": collected, "ok": True, "ok_at": at, "ok_by": "Савва", "by": "Савва"})
        await fr._dist_log("ok", day, "Савва", at=at.isoformat(), aside=aside, collected=collected)
    await распределил(день(6), 4000, 2500)
    await распределил(день(5), 2500, 2000)
    await распределил(день(3), 3500, 1500)
    # −5: вернули к распределению — как ручка book/day/undo
    await db.fin_day_set(день(5), {"by": "Савва"}, unset=["ok", "ok_at", "ok_by", "norm"])
    await fr._dist_log("undo", день(5), "Савва", at=ночью(день(5), 52).astimezone(timezone.utc).isoformat(),
                       aside=2500, collected=2000)
    wr._drop_cache()
    return {"today": today, "carry": [день(1)], "case": "hist2"}


РАСКЛАДКИ = {"bar": расставить_распределение, "hist": расставить_историю, "hist2": расставить_дни}


async def seed(app):
    db._db = AsyncMongoMockClient()["collection_stand"]
    async def _note(*a, **k): NOTES.append((a, k))
    backdate.notify = _note                          # правки задним числом — в список, не в бот
    for s in СОСТАВ:
        for n in s["drivers"]:
            await db.driver_add(n, s["district"], 1)
    await staff.sync(force=True)
    r = await РАСКЛАДКИ.get(CASE, расставить)()
    print(f"стенд: день {r['today']}, STAR http://127.0.0.1:{PORT}/owner/", flush=True)


async def h_reset(request):
    return web.json_response({"ok": True, **(await РАСКЛАДКИ.get(CASE, расставить)())})


async def h_late(request):
    """Раскладка hist: после сбора водитель внёс расход наличными — ждёт согласования."""
    today = bizday.biz_day()
    d1 = (bizday.day_start(today) - timedelta(days=1)).strftime("%Y-%m-%d")
    await db.add_driver_expense(d1, "Лев", {"id": "h9", "amount": 25, "comment": "у ТЦ", "kind": "parking",
                                             "kind_t": "Парковка", "status": "pending", "pay": "cash",
                                             "at": datetime.now(timezone.utc).isoformat()})
    return web.json_response({"ok": True, "day": d1, "driver": "Лев", "amount": 25})


async def h_any(request):
    return web.json_response({"error": "stand"}, status=404)


def main():
    app = web.Application(client_max_size=20 * 1024 * 1024)
    for name in MODULES:
        try:
            __import__(name).setup(app)
        except Exception as e:                       # noqa: BLE001
            print(f"стенд: {name} не смонтирован — {e!r}", flush=True)
    app.on_startup.clear()                           # сторожа заказов и догоняющие правки модулей на стенде не нужны
    app.on_startup.append(seed)
    app.router.add_get("/stand/reset", h_reset)
    app.router.add_get("/stand/late", h_late)
    app.router.add_route("*", "/api/{tail:.*}", h_any)
    page = lambda r: web.FileResponse(os.path.join(ROOT, "owner", "index.html"), headers={"Cache-Control": "no-store"})
    app.router.add_get("/", lambda r: web.HTTPFound("/owner/"))
    app.router.add_get("/owner/", page)
    app.router.add_get("/owner/index.html", page)
    app.router.add_static("/owner/", os.path.join(ROOT, "owner"))
    app.router.add_static("/vendor/", os.path.join(ROOT, "vendor"))
    if os.path.isdir(os.path.join(ROOT, "products")):
        app.router.add_static("/products/", os.path.join(ROOT, "products"))
    web.run_app(app, host="127.0.0.1", port=PORT, print=None)


if __name__ == "__main__":
    main()
