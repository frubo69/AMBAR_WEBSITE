"""Стенд «Ревизия водителя»: приложение водителя и STAR — настоящие страницы поверх настоящих
ручек — на одной базе в памяти. Люди и остатки ВЫДУМАНЫ, районы настоящие.

    python3 tools/drv_audit_stand_server.py [port]         # по умолчанию 8861
    python3 tools/drv_audit_stand_server.py [port] shift   # саморевизия перед открытием смены

    водитель B4   http://127.0.0.1:8861/driver/   → «Товар» → «Ревизия»
    другой B4     http://127.0.0.1:8861/driver/?u=402
    водитель B5   http://127.0.0.1:8861/driver/?u=501
    старший       http://127.0.0.1:8861/owner/    → «Учёт» → «Чек-лист смены»

Камеры на стенде нет: обе страницы снимают холст, на котором стенд рисует QR-код, —
распознаёт его настоящий сканер, с настоящим прицелом. Показать бутылку — в консоли:

    await __show('b4p10-0')      навести на код; __show('') — отвести камеру
    __cam.y = .85                сдвинуть код мимо прицела (0…1 от высоты кадра), .46 — в прицел
    __camDeny = true             камера откажет, как без разрешения

Коды B4 — b4<товар>-<номер>; b5p10-0 — бутылка с B5; wr-0 — списанная; so-0 — ушла с
заказом; sticker-1 — в реестре такого нет.

С «shift» смену никто ещё не открывал, а саморевизию должны все районы: на B4 водителей трое
(третий — ?u=403), на B5 двое (?u=502). Первый открывает свободно, остальных держит ревизия.

    /stand/geo?on=0  выключить всем трансляцию; on=1 — вернуть
    /stand/stock     отпечаток всего, кроме ревизий водителей: до и после них он один и тот же
    /stand/notes     что ушло старшему
    /stand/reset     вернуть базу к виду при запуске

Вход без Telegram. Стенд никому ничего не шлёт: токены ботов и списки получателей гасятся до
импорта, сторожа не запускаются.
"""
import asyncio, hashlib, io, json, os, sys, logging
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN", "AMBAR_MANAGER_IDS", "AMBAR_DRIVER_IDS", "AMBAR_OPERATOR_IDS",
           "AMBAR_SENIOR_STAR_IDS", "AMBAR_DEVICE_IDS", "AMBAR_DRIVER_AUDIT"):
    os.environ[_k] = ""                              # пусто, но задано: .env такое не перекроет
os.environ["AMBAR_OWNER_IDS"] = "1"
logging.basicConfig(level=logging.WARNING)
from datetime import datetime, timedelta, timezone                 # noqa: E402
from functools import wraps                                        # noqa: E402
from aiohttp import web                                            # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402

import config_staff as staff                                       # noqa: E402
ВОДИТЕЛИ = {401: {"name": "Лев", "district": "alguses"}, 402: {"name": "Матвей", "district": "alguses"},
            501: {"name": "Глеб", "district": "tecom"}}
СМЕНА = "shift" in sys.argv[2:]
if СМЕНА:
    ВОДИТЕЛИ.update({403: {"name": "Тимур", "district": "alguses"}, 502: {"name": "Остап", "district": "tecom"}})


async def _нет(*a, **k):
    return None


def _водитель(uid, *a, **k):
    from config_offices import OFFICE_CODES, OFFICE_NAMES
    m = ВОДИТЕЛИ.get(uid)
    return m and {"id": f"stand{uid}", "name": m["name"], "district": m["district"], "operator": "Олеся",
                  "district_code": OFFICE_CODES[m["district"]], "district_name": OFFICE_NAMES[m["district"]]}


staff.sync = _нет
staff.driver_by_tg = _водитель
staff.is_away = lambda *a, **k: False

import owner_auth                                                  # noqa: E402


def _стенд_владелец(handler):
    """Вход без Telegram: вне его initData пустая."""
    @wraps(handler)
    async def wrapped(request):
        if request.method == "OPTIONS":
            return web.Response(status=200, headers=owner_auth.CORS_HEADERS)
        request["owner_id"] = 1; request["owner_user"] = {"id": 1, "first_name": "Стенд"}; request["is_owner"] = True
        return await handler(request)
    return wrapped


owner_auth.require_owner = _стенд_владелец
import db                                                          # noqa: E402
import driver_routes as DR                                         # noqa: E402
import stock_routes as SR                                          # noqa: E402
# Кто из водителей вошёл, страница стенда говорит сама (см. ВХОД ниже).
DR._valid_init_data = lambda s, t: {"id": int(s) if str(s).isdigit() else 401, "first_name": "Стенд"}
_смена = DR._shift_view


async def _смена_идёт(me):
    """Смена открыта, геопозиция видна — иначе поверх приложения стоит замок."""
    return {**(await _смена(me)), "opened": True, "closed": False, "opened_at": datetime.now(timezone.utc).isoformat(),
            "geo": {"ok": True, "stream": True, "watch_ok": True}, "car_need": False, "must": []}


ГЕО = {"ok": True}
if СМЕНА:
    import car_intake, driver_audit                                # noqa: E402,E401
    driver_audit.WEEKLY_FROM, driver_audit.WEEKLY_ALL = {}, "2020-01-06"
    staff.all_drivers = lambda: [dict(m) for m in ВОДИТЕЛИ.values()]
    staff.DISTRICT_DRIVERS = {o: [m["name"] for m in ВОДИТЕЛИ.values() if m["district"] == o]
                              for o in {m["district"] for m in ВОДИТЕЛИ.values()}}
    staff.here = lambda names: list(names or [])

    async def _гео(me, since=None):
        ok = ГЕО["ok"]
        return {"ok": ok, "fresh": ok, "stream": ok, "watch_ok": ok, "left_min": 60, "endless": True}

    async def _машина(me):
        return {"need": False, "since": "", "why": "", "car": None, "free": [], "nocar": False}

    DR._geo_for, DR._late_alert, car_intake.state = _гео, _нет, _машина
else:
    DR._shift_view = _смена_идёт

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8861
MODULES = ["owner_routes", "broadcast_routes", "stock_routes", "expense_routes", "qr_routes", "wallet_routes",
           "clients_routes", "stock_value", "finance_routes", "trainee_routes", "rates", "supply_routes",
           "operator_routes", "driver_routes"]
# B4: позиция → (числится, из них с кодами). У трёх бутылок кода нет.
ПОЛКА = {"p1": (6, 6), "p10": (5, 5), "p11": (3, 3), "p12": (4, 2), "p13": (2, 2), "p59": (3, 3), "p55": (4, 4),
         "p48": (2, 2), "p78": (2, 1), "p105": (5, 5), "p31": (3, 3), "p43": (2, 2), "p47": (1, 1)}


async def посеять(*_):
    db._db = AsyncMongoMockClient()["drv_audit_stand"]
    d, cat, day = db._db, SR._catalog(), SR._biz_day()
    вчера = datetime.now(timezone.utc) - timedelta(hours=30)
    for oid, полка in {"alguses": ПОЛКА, "tecom": {"p10": (6, 6), "p1": (2, 2)}, "silicon": {"p11": (3, 3)}}.items():
        await db.save_stock_count(oid, day, {
            "district": oid, "day": day, "counted_at": вчера.isoformat(), "first_time": True, "counted_by": 0,
            "lines": [{"id": p, "name": cat[p]["name"], "price": 100, "unit": SR._unit(cat[p]), "actual": n,
                       "counted": True} for p, (n, _) in полка.items()]})
        код = {"alguses": "b4", "tecom": "b5", "silicon": "b3"}[oid]
        for p, (_, с_кодом) in полка.items():
            шт = SR.code_qty(cat[p])                 # пиво: два кода на коробку
            for i in range(int(с_кодом / шт)):
                await d.qr_codes.insert_one({
                    "_id": f"{код}{p}-{i}", "status": "active", "product_id": p, "product_name": cat[p]["name"],
                    "label": f"{p}#{i + 1:06d}", "district": oid, "origin": oid, "src": "cover", "qty": шт,
                    "at": вчера})
    for cid, st, p in (("wr-0", "written", "p1"), ("so-0", "sold", "p10")):
        await d.qr_codes.insert_one({"_id": cid, "status": st, "product_id": p, "product_name": cat[p]["name"],
                                     "label": f"{p}#000099", "district": "alguses", "origin": "alguses",
                                     "src": "cover", "qty": 1, "at": вчера})
    if СМЕНА:                                        # районы открыты оператором, все отмечены на работе
        ГЕО["ok"] = True
        for oid, кто in staff.DISTRICT_DRIVERS.items():
            await d.shift_opens.insert_one({"day": day, "district": oid, "operator": "Олеся", "drivers": {n: True for n in кто},
                                            "at": datetime.now(timezone.utc) - timedelta(minutes=20)})
            for n in кто:
                await db.save_driver_day(day, n, {"working": True})
    SR.base_drop()


async def h_stock(request):
    """Всё, что есть в базе, кроме ревизий водителей и ленты сообщений старшему."""
    out = {}
    for name in sorted(await db._db.list_collection_names()):
        if name.startswith("driver_audit") or name in ("owner_notifications", "notifications"):
            continue
        rows = [json.dumps(r, default=str, sort_keys=True, ensure_ascii=False)
                for r in await db._db[name].find({}).to_list(length=100000)]
        if rows:
            out[name] = [len(rows), hashlib.sha1("\n".join(sorted(rows)).encode()).hexdigest()[:12]]
    return web.json_response(out)


async def h_notes(request):
    out = []
    for name in await db._db.list_collection_names():
        if "notif" in name:
            out += await db._db[name].find({}, {"_id": 0}).to_list(length=200)
    return web.json_response(out, dumps=lambda o: json.dumps(o, default=str, ensure_ascii=False))


async def h_reset(request):
    await посеять()
    return web.json_response({"ok": True})


async def h_geo(request):
    ГЕО["ok"] = request.query.get("on") != "0"
    return web.json_response(ГЕО)


async def h_any(request):
    return web.json_response({"error": "stand"}, status=404)


async def h_qr(request):
    import qrcode
    buf = io.BytesIO()
    qrcode.make(request.query.get("c", ""), border=3, box_size=8).save(buf, "PNG")
    return web.Response(body=buf.getvalue(), content_type="image/png")


# Телеграма и камеры на стенде нет: кто вошёл — из адреса (?u=), кадр — с холста.
ВХОД = """<script>
if(!location.hash) history.replaceState(null, '', location.pathname + location.search + '#tgWebAppData='
  + (new URLSearchParams(location.search).get('u') || '401') + '&tgWebAppVersion=8.0&tgWebAppPlatform=ios');
</script>"""
КАМЕРА = """<script>
(() => {
  const cv = document.createElement('canvas'); cv.width = 1080; cv.height = 1920;
  const g = cv.getContext('2d');
  window.__cam = {img: null, x: .5, y: .46, size: .4};
  const рисуй = () => {
    const f = g.createLinearGradient(0, 0, 0, cv.height);
    f.addColorStop(0, '#4b4038'); f.addColorStop(.55, '#2c2723'); f.addColorStop(1, '#171411');
    g.fillStyle = f; g.fillRect(0, 0, cv.width, cv.height);
    if(__cam.img){
      const s = cv.width * __cam.size, x = cv.width * __cam.x - s / 2, y = cv.height * __cam.y - s / 2;
      g.fillStyle = '#d9c49a'; g.beginPath(); g.arc(x + s / 2, y + s / 2, s * .78, 0, 7); g.fill();
      g.imageSmoothingEnabled = false; g.drawImage(__cam.img, x, y, s, s);
    }
    requestAnimationFrame(рисуй);
  };
  рисуй();
  window.__show = code => new Promise(r => {
    if(!code){ __cam.img = null; return r(true); }
    const i = new Image();
    i.onload = () => { __cam.img = i; r(true); }; i.onerror = () => r(false);
    i.src = '/stand/qr?c=' + encodeURIComponent(code);
  });
  Object.defineProperty(navigator, 'mediaDevices', {configurable: true, value: {
    getUserMedia: async () => {
      if(window.__camDeny) throw new DOMException('denied', 'NotAllowedError');
      return cv.captureStream(30);
    },
    enumerateDevices: async () => []}});
})();
</script>"""


def страница(app_dir, вставка=""):
    async def h(request):
        html = open(os.path.join(ROOT, app_dir, "index.html"), encoding="utf-8").read()
        if вставка:
            html = html.replace("<head>", "<head>" + вставка, 1)
        return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-store"})
    return h


def main():
    app = web.Application(client_max_size=20 * 1024 * 1024)
    for name in MODULES:
        try:
            __import__(name).setup(app)
        except Exception as e:                       # noqa: BLE001
            print(f"стенд: {name} не смонтирован — {e!r}", flush=True)
    app.on_startup.clear()                           # сторожа на стенде не нужны
    app.on_startup.append(посеять)
    for path, h in (("stock", h_stock), ("notes", h_notes), ("reset", h_reset), ("geo", h_geo), ("qr", h_qr)):
        app.router.add_get(f"/stand/{path}", h)
    app.router.add_route("*", "/api/{tail:.*}", h_any)
    for name, вставка in (("driver", ВХОД + КАМЕРА), ("owner", КАМЕРА)):
        app.router.add_get(f"/{name}/", страница(name, вставка))
        app.router.add_get(f"/{name}/index.html", страница(name, вставка))
        app.router.add_static(f"/{name}/", os.path.join(ROOT, name))
    for name in ("vendor", "products"):
        app.router.add_static(f"/{name}/", os.path.join(ROOT, name))
    web.run_app(app, host="127.0.0.1", port=PORT, print=None)


if __name__ == "__main__":
    main()
