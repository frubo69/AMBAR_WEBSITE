"""Стенд «ученик»: настоящая страница STAR поверх настоящих ручек (owner,
expense, finance, trainee и остальных модулей, как их монтирует api_server) на
базе в памяти. Люди, машины и деньги ВЫДУМАНЫ, районы настоящие.

    python3 tools/trainee_stand_server.py [port]        # по умолчанию 8799

STAR: http://127.0.0.1:8799/owner/

Стенд никому ничего не шлёт: токены ботов и списки получателей гасятся до
импорта (каталог выше рабочего дерева может держать .env, его подхватывает
load_dotenv), сторожа заказов не запускаются.
"""
import asyncio, os, sys, logging
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN", "OPERATOR_IDS", "AMBAR_MANAGER_IDS", "AMBAR_DRIVER_IDS", "AMBAR_OPERATOR_IDS",
           "AMBAR_SENIOR_STAR_IDS", "AMBAR_DEVICE_IDS"):
    os.environ[_k] = ""                              # пусто, но задано: .env такое не перекроет
os.environ["AMBAR_OWNER_IDS"] = "1"
os.environ["DRIVER_BOT_USERNAME"] = "stand_driver_bot"
logging.basicConfig(level=logging.WARNING)
from aiohttp import web                                            # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402

# Состав из кода — выдуманный, до того как его прочтёт кто-то ещё.
import config_staff as staff                                       # noqa: E402
СОСТАВ = [
    {"district": "jvc",     "operator": "Олеся", "drivers": ["Артём", "Богдан"]},
    {"district": "tecom",   "operator": "Олеся", "drivers": ["Виктор", "Глеб"]},
    {"district": "bbay",    "operator": "Жанна", "drivers": ["Денис", "Егор", "Захар"]},
    {"district": "silicon", "operator": "Мирон", "drivers": ["Игнат", "Кирилл"]},
    {"district": "alguses", "operator": "Мирон", "drivers": ["Лев", "Матвей"]},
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

import owner_auth                                                  # noqa: E402
from functools import wraps                                        # noqa: E402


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

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8799
MODULES = ["owner_routes", "broadcast_routes", "stock_routes", "expense_routes", "qr_routes", "wallet_routes",
           "clients_routes", "stock_value", "finance_routes", "trainee_routes", "rates", "supply_routes"]
NOTES = []


def сдвиг(day, n):
    return (datetime.strptime(day, "%Y-%m-%d") + timedelta(days=n)).strftime("%Y-%m-%d")


async def seed(app):
    import trainee
    db._db = AsyncMongoMockClient()["trainee_stand"]
    async def _note(*a, **k): NOTES.append((a, k))
    backdate.notify = _note                          # правки задним числом — в список, не в бот
    today = bizday.biz_day()
    await db.setting_set("fin_start", {"day": сдвиг(today, -3)})
    for s in СОСТАВ:
        for n in s["drivers"]:
            await db.driver_add(n, s["district"], 1)
    await staff.sync(force=True)
    # машины: одна закреплена, три свободны
    c1 = await db.car_add("Nissan Sunny", "белый", "D 41207", 1)
    await db.car_set_driver(c1, "Артём", 1)
    await db.car_add("Toyota Yaris", "серый", "K 55318", 1)
    await db.car_add("Mitsubishi Attrage", "белый", "R 90214", 1)
    await db.car_add("Kia Pegas", "синий", "M 27761", 1)
    # заказы и отметки дня: чтобы у «Сбора выручки» и «Расходов» были деньги
    now = datetime.now(timezone.utc)
    for i, (drv, oid, total) in enumerate([("Денис", "bbay", 1250), ("Денис", "bbay", 900), ("Егор", "bbay", 450),
                                           ("Артём", "jvc", 700), ("Игнат", "silicon", 1100)]):
        ts = (now - timedelta(minutes=30 + i * 7)).isoformat().replace("+00:00", "")
        await db._db.orders.insert_one({
            "order_id": f"ST{i + 1}", "status": "delivered", "total": total, "tip": 0, "payment_method": "cash",
            "office_id": oid, "district": oid, "driver": drv, "day": today, "timestamp": ts, "updated_at": ts,
            "confirmed_at": ts, "customer_name": f"Стенд-клиент {i + 1}", "phone": f"+971 50 000 00{i + 1:02d}",
            "address": "Стенд, дом 1", "items": [], "source": "manual"})
    for drv in ("Денис", "Егор", "Артём", "Игнат"):
        await db._db.driver_days.insert_one({"day": today, "driver": drv, "working": True, "extras": []})
    await db._db.driver_days.insert_one({"day": today, "driver": "Захар", "working": False, "extras": []})
    # ученик с четырьмя днями за плечами (один выключен) и ученик без наставника
    start = сдвиг(today, -3)
    await db.fin_person_set("Назар", {"role": "trainee", "hidden": False, "by": "Савва",
                                      "work": [{"from": start, "to": "", "tr": True}],
                                      "trainee": {"mentor": "Денис", "district": "bbay", "since": start,
                                                  "by": "Савва", "at": now}})
    await db.fin_person_set("Стёпа", {"role": "trainee", "hidden": False, "by": "Савва",
                                      "work": [{"from": today, "to": "", "tr": True}],
                                      "trainee": {"mentor": "", "district": "silicon", "since": today,
                                                  "by": "Савва", "at": now}})
    await trainee.sync()
    await db.trainee_day_set(сдвиг(today, -1), "Назар", {"meal_off": True, "meal_off_by": "Савва", "meal_off_at": now})
    app["trainee"] = asyncio.create_task(trainee.loop())
    print(f"стенд: день {today}, STAR http://127.0.0.1:{PORT}/owner/", flush=True)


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
    app.router.add_route("*", "/api/{tail:.*}", h_any)
    idx = lambda r: web.FileResponse(os.path.join(ROOT, "owner", "index.html"), headers={"Cache-Control": "no-store"})
    app.router.add_get("/", lambda r: web.HTTPFound("/owner/"))
    app.router.add_get("/owner/", idx)
    app.router.add_get("/owner/index.html", idx)
    app.router.add_static("/owner/", os.path.join(ROOT, "owner"))
    app.router.add_static("/vendor/", os.path.join(ROOT, "vendor"))
    web.run_app(app, host="127.0.0.1", port=PORT, print=None)


if __name__ == "__main__":
    main()
