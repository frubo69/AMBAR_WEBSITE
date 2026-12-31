"""Отдельная версия «Связи» для браузера: вдвоём проверить звонки, сообщения и голосовые.

Сервер звонков и чатов — тот же код, что у рабочих приложений (call_routes, team_routes и всё, что
они зовут), страница собрана из тех же модулей vendor/. Своё здесь только вход: вместо телеграма —
ссылка с ключом и список выдуманных людей.

К рабочему не прикасается. .env не читается, токены ботов выдуманы, база живёт в памяти: перезапустили
службу — переписка началась заново. В телеграм ничего не уходит: отправка подменена, а на сервере служба
работает от своего пользователя, рабочей папки не видит и в интернет выйти не может (install.sh).

Звонкам нужен ретранслятор. Его временный пароль (на десять минут) служба берёт там же, где любая открытая
страница приложения, — у рабочего сервера по адресу из TEAM_ONLINE_ICE. Постоянного секрета у неё нет.

    TEAM_ONLINE_KEY=<не короче 16 знаков> python3 team_online/server.py [порт]
"""
import asyncio
import hashlib
import hmac
import json
import logging
import os
import secrets
import shutil
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8791
KEY = os.environ.get("TEAM_ONLINE_KEY", "")
if len(KEY) < 16:
    sys.exit("TEAM_ONLINE_KEY не задан или короче 16 знаков")

import dotenv                                                      # noqa: E402
import dotenv.main                                                 # noqa: E402
dotenv.load_dotenv = dotenv.main.load_dotenv = lambda *a, **k: False


# Люди выдуманы. Номера — тоже: по ним сервер отличает, кто вошёл, наружу они не выходят.
PEOPLE = [
    {"id": "maxim",  "kind": "star",   "tg": 2,   "name": "Максим", "role": "Старший"},
    {"id": "denis",  "kind": "star",   "tg": 1,   "name": "Денис",  "role": "Владелец"},
    {"id": "olesya", "kind": "op",     "tg": 501, "name": "Олеся",  "role": "Оператор"},
    {"id": "zhanna", "kind": "op",     "tg": 502, "name": "Жанна",  "role": "Оператор"},
    {"id": "artem",  "kind": "driver", "tg": 801, "name": "Артём",  "role": "Водитель"},
    {"id": "bogdan", "kind": "driver", "tg": 802, "name": "Богдан", "role": "Водитель"},
]
# Подписи входа — из ключа ссылки: службу перезапустили, а открытые страницы остаются вошедшими.
TOKENS = {k: f"{n}:" + hmac.new(KEY.encode(), f"bot:{k}".encode(), hashlib.sha256).hexdigest()[:35]
          for n, k in enumerate(("star", "op", "driver"), 1)}
ICE_URL = os.environ.get("TEAM_ONLINE_ICE", "")


def _ids(kind):
    return [p for p in PEOPLE if p["kind"] == kind]


for _k in [k for k in os.environ if k.startswith(("AMBAR_", "TRON", "SUPPORT_", "OPERATOR_", "DRIVER_", "OWNER_"))
           or k.endswith("_BOT_TOKEN")]:
    del os.environ[_k]
os.environ.update({
    "MONGO_URI": "", "ORDERS_FILE": "", "BOT_TOKEN": "9:" + secrets.token_hex(16), "SUPPORT_BOT_TOKEN": "",
    "AMBAR_OWNER_BOT_TOKEN": TOKENS["star"], "OPERATOR_BOT_TOKEN": TOKENS["op"], "DRIVER_BOT_TOKEN": TOKENS["driver"],
    "AMBAR_OWNER_IDS": "1", "AMBAR_MANAGER_IDS": "2",
    "AMBAR_STAR_NAMES": ",".join(f"{p['tg']}:{p['name']}" for p in _ids("star")),
    "OPERATOR_IDS": ",".join(str(p["tg"]) for p in _ids("op")),
    "AMBAR_OPERATOR_IDS": ",".join(f"{p['tg']}:{p['name']}" for p in _ids("op")),
    "AMBAR_DRIVER_IDS": ",".join(f"{p['name']}:{p['tg']}" for p in _ids("driver")),
    # Адресов приложений нет — «позвонить в телеграм» некуда: кого нет на странице, до того не дозвониться.
    "DRIVER_WEBAPP_URL": "/", "OPERATOR_WEBAPP_URL": "", "OWNER_WEBAPP_URL": "",
    "AMBAR_STUN_URL": "",
})

sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
from aiohttp import web                                            # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402

import config_staff as staff                                       # noqa: E402

_STAFF = [("jvc", "Олеся", ["Артём"]), ("tecom", "Жанна", ["Богдан"]), ("bbay", "Олеся", []),
          ("silicon", "Жанна", []), ("alguses", "Олеся", [])]
staff.DISTRICT_STAFF[:] = [{"district": d, "operator": o, "drivers": list(v)} for d, o, v in _STAFF]
staff.SENIOR_OPERATORS[:] = []
staff.DEVICES[:] = []
staff.DEVICE_BY_TG.clear()
staff.DISPLAY_NAMES.clear()
staff._BASE_OPERATOR = {d: o for d, o, _ in _STAFF}
staff._BASE_DRIVERS = {d: list(v) for d, _, v in _STAFF}
staff._BASE_DRIVER_AT = {n: d for d, _, v in _STAFF for n in v}
staff._CODE_DRIVERS = {d: list(v) for d, _, v in _STAFF}
staff._CODE_DRIVER_AT = dict(staff._BASE_DRIVER_AT)
for _to, _from in ((staff.DISTRICT_OPERATOR, staff._BASE_OPERATOR), (staff.DISTRICT_DRIVERS, staff._BASE_DRIVERS),
                   (staff._ALL_DRIVERS, staff._BASE_DRIVERS)):
    _to.clear()
    _to.update({k: list(v) if isinstance(v, list) else v for k, v in _from.items()})
staff.SENIOR_BY_TG = {}
staff.SENIOR_IDS = ()

import db                                                          # noqa: E402
import api_server                                                  # noqa: E402
import app_routes                                                  # noqa: E402
import call_routes as cr                                           # noqa: E402
import support_stt                                                 # noqa: E402
import team_files as tf                                            # noqa: E402
import team_routes as tr                                           # noqa: E402

log = logging.getLogger("online")
for _what, _ok in (("база", not db.MONGO_URI), ("состав", staff.DRIVER_IDS.get("Артём") == 801),
                   ("подпись", api_server.OWNER_BOT_TOKEN == TOKENS["star"])):
    if not _ok:
        sys.exit(f"версия для браузера не запущена: {_what} не из этого файла")

# База в памяти — значит, и вложения прошлого запуска уже ничьи: папка каждый раз новая.
tf.DIR = Path(os.environ.get("STATE_DIRECTORY") or tempfile.mkdtemp(prefix="team_online_")) / "files"
shutil.rmtree(tf.DIR, ignore_errors=True)
db._db = AsyncMongoMockClient()["team_online"]


async def _nowhere(*_a, **_k):
    return {"ok": False}


api_server.tg_send = cr._tg_ring = cr._tg_delete = _nowhere
# Движок расшифровки на рабочем сервере запирает root. Здесь вся служба уже без сети и без прав.
if os.geteuid() != 0:
    support_stt._cage = lambda: []
support_stt.THREADS = min(support_stt.THREADS, 2)      # рабочей расшифровке — больше ядер, чем пробе

# ── ретранслятор звонков ─────────────────────────────────────────────────────
_ICE = {"list": []}
cr.ice_servers = lambda: list(_ICE["list"])


async def _ice_loop():
    """Пароль живёт десять минут, берём свежий раз в минуту: странице достаётся почти полный срок."""
    import aiohttp
    while True:
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as s:
                async with s.get(ICE_URL) as resp:
                    got = (await resp.json()).get("ice")
            if isinstance(got, list) and got:
                _ICE["list"] = got
        except asyncio.CancelledError:
            raise
        except Exception as e:                               # noqa: BLE001 — остаётся прежний список
            log.warning(f"ретранслятор не ответил: {type(e).__name__}")
        await asyncio.sleep(60)


# ── вход ─────────────────────────────────────────────────────────────────────
def _init_data(p: dict) -> str:
    """То же, что телеграм отдаёт приложению при запуске, подписанное здешним выдуманным ботом."""
    pairs = {"auth_date": str(int(time.time())), "query_id": secrets.token_hex(8),
             "user": json.dumps({"id": p["tg"], "first_name": p["name"]}, ensure_ascii=False)}
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", TOKENS[p["kind"]].encode(), hashlib.sha256).digest()
    return urlencode({**pairs, "hash": hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()})


def _key_of(p: dict) -> str:
    return f"star:{p['tg']}" if p["kind"] == "star" else f"{'drv' if p['kind'] == 'driver' else 'op'}:{p['name']}"


async def enter(request):
    """Без имени — список людей и кто из них сейчас на странице; с именем — вход этим человеком."""
    try:
        q = json.loads((await request.content.read(2048)).decode())
        key, who = str(q.get("key") or ""), str(q.get("who") or "")
    except (ValueError, AttributeError):
        return web.json_response({"error": "key"}, status=403)
    if not hmac.compare_digest(key.encode(), KEY.encode()):
        return web.json_response({"error": "key"}, status=403)
    p = next((p for p in PEOPLE if p["id"] == who), None)
    if p:
        return web.json_response({"init": _init_data(p), "kind": p["kind"], "name": p["name"], "role": p["role"]})
    return web.json_response({"people": [{"id": p["id"], "name": p["name"], "role": p["role"],
                                          "busy": bool(cr._sessions(_key_of(p)))} for p in PEOPLE]})


VENDOR = {"ambar-call.js", "ambar-calls-ui.js", "ambar-team.js", "ambar-fail.js"}   # последний — картинка «Не удалось загрузить»


async def page(_request):
    v = "".join(hashlib.sha1((ROOT / "vendor" / n).read_bytes()).hexdigest()[:4] for n in sorted(VENDOR))
    return web.Response(text=(HERE / "page.html").read_text(encoding="utf-8").replace("{{v}}", v), content_type="text/html")


async def vendor(request):
    name = request.match_info["name"]
    if name not in VENDOR:
        raise web.HTTPNotFound()
    return web.FileResponse(ROOT / "vendor" / name, headers={"Cache-Control": "public, max-age=31536000, immutable"})


@web.middleware
async def quiet(request, handler):
    """Страница не для поиска, не для чужих рамок и не выдаёт свой адрес дальше."""
    resp = await handler(request)
    if not resp.prepared:
        resp.headers.setdefault("Cache-Control", "no-store")
        resp.headers.update({"X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer",
                             "X-Frame-Options": "DENY", "X-Content-Type-Options": "nosniff"})
    return resp


async def ready(app):
    cr._NAMES_LOADED = True
    await staff.sync(force=True)
    if ICE_URL:
        app["ice"] = asyncio.create_task(_ice_loop())
        await asyncio.sleep(1.5)
    relay = any("turn:" in str(x.get("urls")) for x in _ICE["list"])
    log.info(f"ретранслятор: {'есть' if relay else 'нет'}, расшифровка: {'есть' if support_stt.available() else 'нет'}")


async def bye(app):
    if app.get("ice"):
        app["ice"].cancel()


def build():
    app = web.Application(middlewares=[quiet], client_max_size=64 * 1024)
    app.router.add_get("/", page)
    app.router.add_post("/enter", enter)
    app.router.add_get("/vendor/{name}", vendor)
    cr.setup(app, api_server)
    tr.setup(app, api_server)
    app_routes.setup_feed(app)                             # уведомления приложения на айфоне; вход у пробы свой
    app.on_startup.append(ready)
    app.on_cleanup.append(bye)
    return app


if __name__ == "__main__":
    web.run_app(build(), host="127.0.0.1", port=PORT, access_log=None, print=None)
