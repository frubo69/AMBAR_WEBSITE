"""Стенд «Рассылка»: настоящая страница STAR поверх настоящих ручек рассылки
(broadcast_routes и остальных модулей, как их монтирует api_server) на базе в
памяти. Клиенты ВЫДУМАНЫ.

    python3 tools/bcast_stand_server.py [port]          # по умолчанию 8862

STAR: http://127.0.0.1:8862/owner/  →  «Настройки» → «Ещё» → «Рассылка»
Что «ушло в телеграм»: GET /stand/sent (и POST /stand/reset — забыть).

Стенд никому ничего не шлёт. Токены ботов и списки получателей гасятся до
импорта (каталог выше рабочего дерева может держать .env, его подхватывает
load_dotenv), а выход рассылки в сеть подменён целиком: вместо aiohttp у
broadcast_routes стоит подставной телеграм, который складывает запросы в
список и отвечает «ok». Картинки рассылки ложатся во временную папку, не в
рабочее дерево.
"""
import json as _json, os, sys, logging, tempfile, types
from pathlib import Path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN", "OPERATOR_IDS", "AMBAR_MANAGER_IDS", "AMBAR_DRIVER_IDS", "AMBAR_OPERATOR_IDS",
           "AMBAR_SENIOR_STAR_IDS", "AMBAR_DEVICE_IDS", "BROADCAST_RU_IDS"):
    os.environ[_k] = ""                              # пусто, но задано: .env такое не перекроет
os.environ["AMBAR_OWNER_IDS"] = "1"
os.environ["WEBAPP_URL"] = "https://stand.example/"
logging.basicConfig(level=logging.WARNING)
import aiohttp                                                     # noqa: E402
from aiohttp import web                                            # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402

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
import db                                                          # noqa: E402
import broadcast_routes as B                                       # noqa: E402

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8862
MODULES = ["owner_routes", "broadcast_routes", "stock_routes", "expense_routes", "qr_routes", "wallet_routes",
           "clients_routes", "stock_value", "finance_routes", "trainee_routes", "rates", "supply_routes"]
SENT = []                                            # что получил бы телеграм, по порядку


class _Ответ:
    def __init__(self, тело): self._тело = тело
    async def __aenter__(self): return self
    async def __aexit__(self, *a): return False
    async def json(self): return self._тело


class ПодставнойТелеграм:
    """Вместо aiohttp.ClientSession у рассылки: запрос — в список, в сеть — ничего."""
    async def __aenter__(self): return self
    async def __aexit__(self, *a): return False

    def post(self, url, json=None, data=None):
        метод = url.rsplit("/", 1)[-1]
        поля = dict(json or {})
        if data is not None:                         # снимок файлом: поля формы
            for опции, _заголовки, значение in data._fields:
                имя = опции.get("name")
                поля[имя] = "<файл>" if имя == "photo" else значение
        if isinstance(поля.get("reply_markup"), str):
            поля["reply_markup"] = _json.loads(поля["reply_markup"])
        SENT.append({"method": метод, **поля})
        итог = {"message_id": len(SENT)}
        if метод == "sendPhoto":
            итог["photo"] = [{"file_id": f"stand-file-{len(SENT)}"}]
        return _Ответ({"ok": True, "result": итог})


B.aiohttp = types.SimpleNamespace(ClientSession=ПодставнойТелеграм, FormData=aiohttp.FormData)
B.BOT_TOKEN = ""
B.STATIC_DIR = Path(tempfile.mkdtemp(prefix="bcast_stand_"))       # картинки — не в рабочее дерево


async def seed(app):
    db._db = AsyncMongoMockClient()["bcast_stand"]
    люди = [("ru", 6), ("en", 4), ("", 2), ("de", 1)]             # язык телеграма и сколько таких
    n = 0
    for язык, сколько in люди:
        for _ in range(сколько):
            n += 1
            await db._db.users.insert_one({
                "telegram_id": 1000 + n, "first_name": f"Стенд-клиент {n}", "language_code": язык,
                "first_seen": f"2026-12-{n:02d}T10:00:00", "orders_count": 0, "total_spent": 0})
    await db._db.users.insert_one({"telegram_id": 1900, "first_name": "Стенд-бан", "language_code": "ru",
                                   "is_banned": True, "first_seen": "2026-12-20T10:00:00"})
    print(f"стенд рассылки: клиентов {n} + 1 в бане, STAR http://127.0.0.1:{PORT}/owner/", flush=True)


async def h_sent(request):
    return web.json_response({"sent": SENT}, dumps=lambda o: _json.dumps(o, ensure_ascii=False))


async def h_reset(request):
    SENT.clear()
    return web.json_response({"ok": True})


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
    app.router.add_get("/stand/sent", h_sent)
    app.router.add_post("/stand/reset", h_reset)
    app.router.add_route("*", "/api/{tail:.*}", h_any)
    idx = lambda r: web.FileResponse(os.path.join(ROOT, "owner", "index.html"), headers={"Cache-Control": "no-store"})
    app.router.add_get("/", lambda r: web.HTTPFound("/owner/"))
    app.router.add_get("/owner/", idx)
    app.router.add_get("/owner/index.html", idx)
    app.router.add_static("/owner/", os.path.join(ROOT, "owner"))
    app.router.add_static("/vendor/", os.path.join(ROOT, "vendor"))
    (B.STATIC_DIR / "uploads").mkdir(parents=True, exist_ok=True)
    app.router.add_static("/uploads/", str(B.STATIC_DIR / "uploads"))
    web.run_app(app, host="127.0.0.1", port=PORT, print=None)


if __name__ == "__main__":
    main()
