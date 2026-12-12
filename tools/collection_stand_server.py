"""Стенд «Выручка» → «Сбор»: настоящий STAR поверх настоящих ручек (owner и остальных модулей,
как их монтирует api_server) на базе в памяти. Люди и деньги ВЫДУМАНЫ, районы настоящие.

    python3 tools/collection_stand_server.py [port]      # по умолчанию 8851

Районы при запуске — как на снимке владельца от 12 дек 2026: B1 и B5 — смена идёт, получать
нечего; B2 — смены нет, получать нечего; B3 — смена идёт, не забран вчерашний день; B4 — смена
закрыта, не забраны два дня (6 160 AED, чаевые 100).

    /stand/reset        вернуть районы к виду при запуске (отметки сбора сняты)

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
MODULES = ["owner_routes", "broadcast_routes", "stock_routes", "expense_routes", "qr_routes", "wallet_routes",
           "clients_routes", "stock_value", "finance_routes", "trainee_routes", "rates", "supply_routes",
           "operator_routes"]
NOTES = []


async def _заказ(n, day, office, driver, total, tip=0):
    at = bizday.day_start(day) + timedelta(hours=9, minutes=n)
    await db._db.orders.insert_one({"order_id": f"stand-{n}", "office_id": office, "status": "delivered",
                                    "total": total, "tip": tip, "payment_method": "cash", "day": day,
                                    "driver": driver, "timestamp": at.astimezone(timezone.utc).isoformat(),
                                    "delivered_at": at.astimezone(timezone.utc).isoformat()})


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


async def seed(app):
    db._db = AsyncMongoMockClient()["collection_stand"]
    async def _note(*a, **k): NOTES.append((a, k))
    backdate.notify = _note                          # правки задним числом — в список, не в бот
    for s in СОСТАВ:
        for n in s["drivers"]:
            await db.driver_add(n, s["district"], 1)
    await staff.sync(force=True)
    r = await расставить()
    print(f"стенд: день {r['today']}, STAR http://127.0.0.1:{PORT}/owner/", flush=True)


async def h_reset(request):
    return web.json_response({"ok": True, **(await расставить())})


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
