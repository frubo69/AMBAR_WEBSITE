"""Стенд «заявка у оператора»: настоящая панель оператора и настоящий STAR поверх
настоящих ручек (operator, stock, owner и остальных модулей, как их монтирует
api_server) на базе в памяти. Люди, остатки и нормы ВЫДУМАНЫ, районы и
каталог настоящие. Заявка собрана (заморожена) настоящим freeze_order.

    python3 tools/oporder_stand_server.py [port]      # по умолчанию 8846

Состояние заявки переключается ручкой стенда:
    /stand/order?m=fresh   собрана, закупка сегодня — оператор правит (как при запуске)
    /stand/order?m=old     последняя собранная — на вчера: оператору править нечего
    /stand/order?m=none    собранных заявок нет вовсе
    /stand/order?m=sent    отметка «отправлена в магазин»
    /stand/order?m=clean   снять правки, выключенные районы и отметки

Заявка по районам (12 дек 2026): район закрыл смену — его часть заявки открыта,
не дожидаясь остальных. Смены на стенде закрывает настоящая ручка панели:
    /stand/shift?reset=1               новые сутки: заявка этих суток не собрана, смены
                                       идут; собранная при запуске лежит под вчерашним днём
    /stand/shift?close=tecom&as=Олеся  закрыть смену района (as — кто за планшетом;
                                       не назван — оператор района). Закрылся последний —
                                       общая заявка собирается настоящим shift_end
    /stand/shift?reopen=tecom&as=Олеся открыть район заново

Оператор: http://127.0.0.1:8846/operator/        STAR: http://127.0.0.1:8846/owner/

Вход без Telegram: оператор — учётная запись 501 (она же тестер, поэтому
«Тест-режим» в меню панели включается и заявка в нём только видна), владелец —
учётная запись 1. Стенд никому ничего не шлёт: токены ботов и списки
получателей гасятся до импорта (каталог выше рабочего дерева может держать
.env, его подхватывает load_dotenv), сторожа заказов не запускаются.
"""
import json, os, sys, logging
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN", "AMBAR_MANAGER_IDS", "AMBAR_DRIVER_IDS", "AMBAR_OPERATOR_IDS",
           "AMBAR_SENIOR_STAR_IDS", "AMBAR_DEVICE_IDS"):
    os.environ[_k] = ""                              # пусто, но задано: .env такое не перекроет
os.environ["AMBAR_OWNER_IDS"] = "1"
os.environ["OPERATOR_IDS"] = "501"
os.environ["AMBAR_TEST_OPERATOR_IDS"] = "501"
os.environ["DRIVER_BOT_USERNAME"] = "stand_driver_bot"
logging.basicConfig(level=logging.WARNING)
from aiohttp import web                                            # noqa: E402
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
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
if hasattr(staff, "OPERATOR_BY_ID"):
    staff.OPERATOR_BY_ID.clear()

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
import operator_routes as opr                                      # noqa: E402
import stock_routes as SR                                          # noqa: E402

# Оператор стенда: подпись телеграма не проверяем, человек один и тот же.
opr._validate_operator_init_data = lambda _s: {"id": 501, "first_name": "Стенд"}

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8846
MODULES = ["owner_routes", "broadcast_routes", "stock_routes", "expense_routes", "qr_routes", "wallet_routes",
           "clients_routes", "stock_value", "finance_routes", "trainee_routes", "rates", "supply_routes",
           "operator_routes"]
NOTES = []


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


@web.middleware
async def вход_оператора(request, handler):
    """Панель вне Telegram шлёт «tma » с пустым хвостом — дописываем его сами."""
    if request.path.startswith("/api/operator/") and request.method != "OPTIONS":
        request = request.clone(headers={**request.headers, "Authorization": "tma stand"})
    return await handler(request)


async def seed(app):
    db._db = AsyncMongoMockClient()["oporder_stand"]
    async def _note(*a, **k): NOTES.append((a, k))
    backdate.notify = _note                          # правки задним числом — в список, не в бот
    today = bizday.biz_day()
    for s in СОСТАВ:
        for n in s["drivers"]:
            await db.driver_add(n, s["district"], 1)
    await staff.sync(force=True)
    # Полка каждого района — пересчётом; нормы — рукой, как на проде (норма
    # стоит у всех позиций листа, кроме табака). Числа выдуманы и зависят
    # только от номера строки, чтобы стенд каждый раз был одним и тем же.
    cat = SR._catalog()
    ids = sorted(cat, key=SR.order_key)
    for k, oid in enumerate(SR.OFFICE_IDS):
        lines = []
        for i, pid in enumerate(ids):
            beer = SR._unit(cat[pid]) > 1
            if cat[pid].get("cat") == "Сигареты":
                continue
            n = (i * 7 + k * 5) % 13
            норма = [2.5, 4, 7, 10, 12][(i + k) % 5] if beer else [0, 1, 2, 3, 4, 6, 12, 18, 24, 36][(i * 3 + k) % 10]
            await db.set_stock_norm(oid, pid, норма, 0)
            if (i + k) % 11 == 0:
                continue                                 # в этот район позицию не вносили — прочерк
            lines.append({"id": pid, "actual": (n / 2 if beer else n)})
        r = make_mocked_request("POST", "/api/owner/stock/count")
        r["owner_id"] = 1; r["owner_user"] = {"id": 1}; r["is_owner"] = True
        r._read_bytes = json.dumps({"district": oid, "day": today, "lines": lines}).encode()
        resp = await голый(SR.handle_save)(r)
        if resp.status != 200:
            print(f"стенд: пересчёт {oid} не записан — {resp.text[:200]}", flush=True)
    await db.stock_norm_rule_set({"kind": "sheet", "day": today, "note": "стенд"})
    SR.base_drop()
    # Заявка смены — настоящей сборкой, как при закрытии смены.
    fr = await SR.freeze_order(today)
    app["shift_day"] = today
    app["buy_day"] = fr.get("buy_day") or ""
    print(f"стенд: заявка смены {today} собрана — {fr}", flush=True)
    print(f"стенд: день {today}, оператор http://127.0.0.1:{PORT}/operator/ · "
          f"STAR http://127.0.0.1:{PORT}/owner/", flush=True)


async def h_any(request):
    return web.json_response({"error": "stand"}, status=404)


async def h_stand_order(request):
    """Переключатель состояния заявки на стенде (см. шапку файла)."""
    from datetime import datetime, timedelta, timezone
    m = request.query.get("m") or "fresh"
    app = request.app
    day = app["shift_day"]
    cal = datetime.now(bizday.DUBAI_TZ)
    z = db._db.zayavki
    if m == "fresh":
        await z.update_one({"_id": day}, {"$set": {"buy_day": app["buy_day"]}})
        if not await z.find_one({"_id": day, "base": {"$exists": True}}):
            await SR.freeze_order(day)
    elif m == "old":
        await z.update_one({"_id": day}, {"$set": {"buy_day": (cal - timedelta(days=1)).strftime("%Y-%m-%d")}})
    elif m == "none":
        await z.delete_many({})
    elif m == "sent":
        doc = await z.find_one({"_id": day}) or {}
        await db.checklist_set(doc.get("buy_day") or app["buy_day"], "order_sent", True, "Стенд") \
            if hasattr(db, "checklist_set") else None
    elif m == "clean":
        await db._db.zayavka_edits.delete_many({})
    doc = await z.find_one({"_id": day}, {"buy_day": 1, "frozen_at": 1}) or {}
    return web.json_response({"ok": True, "m": m, "day": day, "buy_day": doc.get("buy_day"),
                              "frozen": bool(doc)}, dumps=lambda o: json.dumps(o, default=str))


async def h_stand_shift(request):
    """Смены районов на стенде (см. шапку файла): закрытие и повторное открытие —
    настоящими ручками панели оператора, сброс суток — руками в базе."""
    from datetime import timedelta
    q, app = request.query, request.app
    day = app["shift_day"]
    сделано = {}
    if q.get("reset"):
        вчера = (bizday.day_start(day) - timedelta(days=1)).strftime("%Y-%m-%d")
        z = db._db.zayavki
        doc = await z.find_one({"_id": day})
        if doc:                                          # собранная при запуске — «вчерашняя»
            await z.delete_many({"_id": {"$in": [day, вчера]}})
            await z.insert_one({**doc, "_id": вчера, "day": вчера, "buy_day": day})
        await db._db.zayavka_edits.delete_many({"_id": day})
        await db._db.shift_days.delete_many({})
        SR.base_drop()
        сделано["reset"] = True
    for что, h in (("close", opr.handle_shift_close), ("reopen", opr.handle_shift_reopen)):
        oid = (q.get(что) or "").strip()
        if not oid:
            continue
        кто = (q.get("as") or "").strip() or staff.DISTRICT_OPERATOR.get(oid) or ""
        r = make_mocked_request("POST", "/api/operator/shift/" + что)
        r["op_id"] = 501; r["op_user"] = {"id": 501}; r["op_test"] = False
        # force: сутки стенда могут быть молодыми; force_recon: сверки на стенде нет.
        r._read_bytes = json.dumps({"district": oid, "as": кто, "force": 1, "force_recon": 1}).encode()
        resp = await голый(h)(r)
        try:
            сделано[что] = {"status": resp.status, **json.loads(resp.text)}
        except Exception:                                # noqa: BLE001
            сделано[что] = {"status": resp.status}
    shifts = await db.shifts_for_day(day)
    return web.json_response({"ok": True, "day": day, **сделано,
                              "closed": [o for o in SR.OFFICE_IDS if o in shifts],
                              "now": await SR.order_now()},
                             dumps=lambda o: json.dumps(o, default=str, ensure_ascii=False))


def main():
    app = web.Application(client_max_size=20 * 1024 * 1024, middlewares=[вход_оператора])
    for name in MODULES:
        try:
            __import__(name).setup(app)
        except Exception as e:                       # noqa: BLE001
            print(f"стенд: {name} не смонтирован — {e!r}", flush=True)
    app.on_startup.clear()                           # сторожа заказов и догоняющие правки модулей на стенде не нужны
    app.on_startup.append(seed)
    app.router.add_get("/stand/order", h_stand_order)
    app.router.add_get("/stand/shift", h_stand_shift)
    app.router.add_route("*", "/api/{tail:.*}", h_any)
    def page(кто):
        return lambda r: web.FileResponse(os.path.join(ROOT, кто, "index.html"),
                                          headers={"Cache-Control": "no-store"})
    app.router.add_get("/", lambda r: web.HTTPFound("/operator/"))
    for кто in ("operator", "owner"):
        app.router.add_get(f"/{кто}/", page(кто))
        app.router.add_get(f"/{кто}/index.html", page(кто))
        app.router.add_static(f"/{кто}/", os.path.join(ROOT, кто))
    app.router.add_static("/vendor/", os.path.join(ROOT, "vendor"))
    if os.path.isdir(os.path.join(ROOT, "products")):
        app.router.add_static("/products/", os.path.join(ROOT, "products"))
    web.run_app(app, host="127.0.0.1", port=PORT, print=None)


if __name__ == "__main__":
    main()
