"""STAR на айфоне: ручки для приложения.

Приложение — оболочка: экраны в нём те же страницы. От сервера ему нужно три
вещи, которых у страницы в телеграме нет:

  • войти без телеграма — /api/app/login, /login/check, /session, /logout
    (как устроен вход, написано в app_login);
  • узнать, о чём показать уведомление на заблокированном экране, — /api/app/feed;
  • потерять доступ сразу: вышли в приложении, закрыли кнопкой в боте или убрали
    человека из STAR — подпись перестаёт действовать и живое соединение рвётся.

Подпись входа здесь выдаёт сам сервер тем же способом, что телеграм, и той же
подписью бота STAR; отличается она одной меткой «app» — номером телефона, с
которого вошли. Проверка подписи (api_server) такую метку без живого входа не
пропускает.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import ipaddress
import json
import logging
import re
import time
import urllib.parse

from aiohttp import web

import app_login as al
import call_routes as cr
import db
import team_core as tc
import team_routes as tr
from team_core import Problem, need

log = logging.getLogger("app")

API = None                           # модуль api_server — ставит setup()
ALIVE: set = set()                   # телефоны, вход с которых действует
CHECK_EVERY = 10                     # секунд: закрыли кнопкой в боте — столько идёт до сервера
PREVIEW = 240                        # знаков текста в уведомлении
# Название телефона бот показывает владельцу, а присылает его кто угодно: берём только
# похожее на модель — «iPhone 18 Pro Max», «iPhone SE (3rd generation)».
_MODEL = re.compile(r"iPhone( ([0-9]{1,2}e?|SE|X[SR]?|Air|Air [0-9]|Fold|Duo|Ultra))?( (mini|Plus|Pro|Pro Max|Max))?"
                    r"( \([0-9](st|nd|rd|th) generation\))?")
_BOT = {"name": "", "at": 0.0}


def _j(data, status: int = 200):
    return web.json_response(data, status=status, headers={"Cache-Control": "no-store"})


def _plain(fn):
    """Ручки входа: браузеру они не нужны (заголовков для чужих страниц нет),
    отказ — понятным текстом, в журнал — ни секретов, ни жетонов."""
    async def wrapped(request):
        try:
            return await fn(request)
        except Problem as e:
            return _j({"error": str(e), "code": e.code}, e.status)
        except al.Unavailable:
            return _j({"error": "Сервер не ответил. Повторите попытку", "code": ""}, 503)
        except (web.HTTPException, asyncio.CancelledError, ConnectionResetError):
            raise
        except Exception as e:                               # noqa: BLE001
            log.exception(f"[app] {fn.__name__}: {type(e).__name__}")
            return _j({"error": "Сервер не ответил. Повторите попытку", "code": ""}, 503)
    wrapped.__name__ = fn.__name__
    return wrapped


def _often(bucket: str, key, limit: int, per: float):
    need(not API._rate_limited(bucket, key, limit, per), 429, "Слишком часто. Повторите через несколько минут")


def _addr(request) -> str:
    """Откуда пришли. X-Real-IP ставит наш nginx; X-Forwarded-For посторонний пишет себе
    какой захочет. У IPv6 человеку выдают целую сеть /64 — её и считаем одним адресом."""
    try:
        ip = ipaddress.ip_address(request.headers.get("X-Real-IP") or request.remote or "")
    except ValueError:
        return "?"
    return str(ipaddress.ip_network((ip, 64), strict=False) if ip.version == 6 else ip)


def _hex(value, size: int) -> str:
    need(isinstance(value, str) and re.fullmatch(rf"[0-9a-f]{{{size}}}", value), 400, "Некорректный запрос")
    return value


async def allowed(uid: int) -> bool:
    """То же правило, что у всех ручек STAR (owner_auth.require_owner)."""
    return await cr.star_allowed(uid)


def mint(user: dict, dev: str) -> str:
    """Подпись входа: та же строка, что телеграм кладёт странице в initData."""
    p = {"auth_date": str(int(time.time())), "app": dev,
         "user": json.dumps(user, ensure_ascii=False, separators=(",", ":"))}
    check = "\n".join(f"{k}={v}" for k, v in sorted(p.items()))
    key = hmac.new(b"WebAppData", API.OWNER_BOT_TOKEN.encode(), hashlib.sha256).digest()
    return urllib.parse.urlencode({**p, "hash": hmac.new(key, check.encode(), hashlib.sha256).hexdigest()})


async def _bot() -> str:
    """Имя бота STAR для ссылки t.me — спрашиваем у телеграма один раз."""
    if not _BOT["name"] and API.OWNER_BOT_TOKEN and time.monotonic() - _BOT["at"] > 5:
        _BOT["at"] = time.monotonic()
        try:
            import aiohttp
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as s:
                async with s.get(f"https://api.telegram.org/bot{API.OWNER_BOT_TOKEN}/getMe") as r:
                    _BOT["name"] = str(((await r.json()).get("result") or {}).get("username") or "")
        except Exception as e:                               # noqa: BLE001 — адрес запроса с токеном в журнал не идёт
            log.warning(f"[app] имя бота не узнали: {type(e).__name__}")
    return _BOT["name"]


# ── вход ─────────────────────────────────────────────────────────────────────
@_plain
async def login(request):
    _often("app_login", _addr(request), 10, 600)
    _often("app_login_all", "all", 1000, 600)               # чтобы не засыпали базу; людей столько не бывает
    p = await tr._body(request, 2048)
    secret, label = _hex(p.get("secret"), 64), p.get("device")
    bot = await _bot()
    need(bot, 503, "Телеграм не ответил. Повторите попытку")
    d = await al.begin(secret, label if isinstance(label, str) and _MODEL.fullmatch(label) else "iPhone")
    return _j({"id": d["_id"], "code": d["code"], "link": f"https://t.me/{bot}?start=app_{d['_id']}", "ttl": al.TTL})


@_plain
async def login_check(request):
    _often("app_check", _addr(request), 300, 60)             # приложение спрашивает раз в две секунды
    p = await tr._body(request, 1024)
    lid, secret = _hex(p.get("id"), 24), _hex(p.get("secret"), 64)
    d = await al.take(lid, secret)
    if d["state"] == "ok":
        ALIVE.add(d["dev"])
        log.info("[app] вход с айфона открыт")
        return _j({"state": "ok", "token": d["token"], "name": _name(d["user"])})
    return _j({"state": d["state"]})


def _name(user: dict) -> str:
    return " ".join(str(user.get(k) or "") for k in ("first_name", "last_name")).strip()


async def _device(request) -> dict:
    """Телефон по жетону. Нет такого — «gone»: приложение забывает вход и стирает своё."""
    auth = request.headers.get("Authorization", "")
    token = auth[7:] if auth.startswith("Bearer ") else ""
    d = await al.device(token) if re.fullmatch(r"[0-9a-f]{64}", token) else None
    need(d, 401, "Войдите заново", "gone")
    return d


@_plain
async def session(request):
    d = await _device(request)
    _often("app_session", d["_id"], 40, 60)
    if not await allowed(int(d["uid"])):
        await shut(d["_id"])
        raise Problem(401, "Войдите заново", "gone")
    ALIVE.add(d["_id"])
    await al.seen(d["_id"])
    return _j({"init": mint(d["user"], d["_id"]), "ttl": API.INIT_DATA_MAX_AGE or 86400, "name": _name(d["user"])})


@_plain
async def logout(request):
    await shut((await _device(request))["_id"])
    return _j({"ok": True})


async def shut(dev: str):
    """Закрыть вход с телефона: подпись больше не действует, соединение рвётся."""
    await al.close(dev)
    ALIVE.discard(dev)
    await cr.kick_app(dev)


async def _refresh():
    """Сверить живые входы с базой: закрыть могли кнопкой в боте (это другой
    процесс), а человека — убрать из STAR. Соединение приложения живёт днями, и
    само оно об этом не узнало бы; открытая в телеграме страница — тоже."""
    before, rows = set(ALIVE), await al.devices()
    keep, rights = set(), {}

    async def may(uid):
        if uid not in rights:
            rights[uid] = await allowed(uid)
        return rights[uid]
    for d in rows:
        if await may(int(d["uid"])):
            keep.add(d["_id"])
        else:
            await al.close(d["_id"])
    # Пока сверяли, могли войти с нового телефона и закрыть старый: трогаем только то, что видели.
    ALIVE.difference_update(before - keep)
    ALIVE.update(keep - before)
    pages = [p for p in list(cr._PEERS.values()) if p.kind == "star" and not p.app and not await may(cr.star_id(p))]
    # Разом и со сроком: тот, кто перестал отвечать, остальных не держит.
    await asyncio.gather(*(cr.kick_app(dev) for dev in {p.app for p in cr._PEERS.values() if p.app} - ALIVE),
                         *(p.shut() for p in pages))


async def _watch():
    first = True
    while True:
        try:
            if first:
                await al.ensure_indexes()
                first = False
            await _refresh()
        except asyncio.CancelledError:
            raise
        except Exception as e:                               # noqa: BLE001 — остаётся прежний список
            log.warning(f"[app] входы не сверены: {type(e).__name__}")
        await asyncio.sleep(CHECK_EVERY)


# ── о чём показать уведомление ───────────────────────────────────────────────
def _clock(sec) -> str:
    n = max(0, int(sec or 0))
    return f"{n // 60}:{n % 60:02d}"


def _says(m: dict) -> str:
    """Сообщение одной строкой — теми же словами, что в списке чатов."""
    f = m.get("file")
    if m["text"]:
        return m["text"]
    if not f:
        return ""
    mime = f["mime"]
    if f["voice"]:
        return "Голосовое · " + _clock(round(f["duration"]))
    if mime.startswith("image/"):
        return "Фото"
    if f.get("round"):
        return "Видеосообщение · " + _clock(-(-f["duration"] // 1))
    if mime.startswith("video/"):
        return "Видео"
    return "Аудио" if mime.startswith("audio/") else f["name"]


async def _names(who: tc.Who) -> dict:
    """Имена, которые человек сам дал другим."""
    out = {}
    async for c in tc._x().team_contacts.find({"viewer": who.id}, {"target": 1, "first": 1, "last": 1}):
        name = " ".join((c.get("first") or "", c.get("last") or "")).strip()
        if name:
            out[c["target"]] = name
    return out


async def news(who: tc.Who, after: int | None) -> dict:
    """Новое после места after: чаты без звука и архив молчат, как и бот. Место —
    номер сообщения: записи идут по одной, номера растут вместе с ними."""
    own = await _names(who)
    named = lambda uid: own.get(uid) or (who.sees.get(uid) or {}).get("name") \
        or (tc.person(uid) or {}).get("name") or ""                                 # noqa: E731
    cursor, items, clear = int(after or 0), [], []
    async for r in tc._x().team_rooms.find({"members.u": who.id}):
        me, t = tc.member(r, who.id), await tc._tail(r["_id"])
        if t.msgs:
            cursor = max(cursor, t.msgs[-1]["id"])
        if not await tc._unread(r, me, t):
            clear.append(r["_id"])
            continue
        if after is None or me.get("muted") or me.get("archived") or me.get("hidden"):
            continue
        edge, sees = max(after, int(me.get("seen") or 0)), tc.Sight(me)
        fresh = [m for m in t.msgs if m["id"] > edge and m["id"] in sees and m["author"] != who.id and not m["deleted"]]
        other = next((m["u"] for m in r["members"] if m["u"] != who.id), "") if r.get("pair") else ""
        for m in fresh:
            items.append({"id": m["id"], "room": r["_id"], "title": named(other) if other else r.get("name") or "",
                          "who": named(m["author"]), "text": _says(m)[:PREVIEW], "at": m["ts"], "group": not other,
                          **({"album": m["album"]} if m.get("album") else {})})
    items.sort(key=lambda i: i["id"])
    return {"cursor": cursor, "unread": await tc.badge(who.id), "items": _albums(items)[-30:], "clear": clear}


def _albums(items: list) -> list:
    """Альбом — одно уведомление, а не десять: «5 фото» или подпись к нему."""
    out, seen = [], {}
    for i in items:
        key = (i["room"], i.pop("album", None))
        if not key[1]:
            out.append(i)
            continue
        if key not in seen:
            seen[key] = {**i, "n": 0, "say": ""}
            out.append(seen[key])
        a = seen[key]
        a["n"] += 1
        a["id"], a["at"] = i["id"], i["at"]
        if i["text"] != "Фото":
            a["say"] = a["say"] or i["text"]
    for a in out:
        n, say = a.pop("n", 0), a.pop("say", "")
        if n:
            a["text"] = say or (f"{n} фото" if n > 1 else "Фото")
    return out


@tr._guard(240)
async def feed(request, who):
    p = await tr._body(request, 1024)
    after = p.get("after")
    need(after is None or type(after) is int and 0 <= after < 2 ** 53)
    return tr._j(await news(who, after))


# ── подключение ──────────────────────────────────────────────────────────────
def setup_feed(app):
    """Лента уведомлений — отдельно: она нужна и версии «Связи» для браузера, где вход свой."""
    app.router.add_route("OPTIONS", "/api/app/feed", feed)
    app.router.add_post("/api/app/feed", feed)


async def _start(app):
    app["app_watch"] = asyncio.create_task(_watch())


async def _stop(app):
    if app.get("app_watch"):
        app["app_watch"].cancel()


def setup(app, api):
    """api — модуль api_server, тот, что запущен (см. support_routes.setup)."""
    global API
    API = api
    api._APP_ALIVE = lambda dev: dev in ALIVE
    app.router.add_post("/api/app/login", login)
    app.router.add_post("/api/app/login/check", login_check)
    app.router.add_post("/api/app/session", session)
    app.router.add_post("/api/app/logout", logout)
    setup_feed(app)
    app.on_startup.append(_start)
    app.on_cleanup.append(_stop)
    log.info("[app] app routes mounted")
