"""Чаты сотрудников: кто вошёл, ручки, живые обновления, сообщение бота.

Переписка — в team_core, вложения — в team_files. Здесь то, что связывает их с
АМБАРом.

Кто вошёл. Три приложения — три бота и три подписи; отдельных паролей у чатов
нет. Водителя проверяет та же ручка, что и всё его приложение (require_driver):
отвязали телефон, уехал, закрыт вход — чаты закрыты той же минутой. Оператор на
своём телефоне — всегда он сам, на общем планшете — тот, кто выбран на панели.

Кто кого видит — правила звонков (call_routes._roster), второго списка нет.

Живое обновление идёт по сокету звонков: «у вас что-то изменилось» и число
непрочитанных. Содержания в нём нет, страница забирает его ручкой.

Закрытому приложению пишет бот — одно сообщение, пока человек не откроет
приложение. Водителю нейтрально, без имён: его чат с ботом выглядит игрой.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import os
import re
import time
from functools import wraps
from urllib.parse import quote, unquote

from aiohttp import web

import call_routes as cr
import config_staff as staff
import db
import support_stt
import team_core as tc
import team_files as tf
from team_core import Problem, need

log = logging.getLogger("team")

API = None                           # модуль api_server — ставит setup()
CORS = {"Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Headers": "Authorization, Content-Type, X-Team-As, X-Team-File",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS"}
CLOSED = "Доступ закрыт"
REOPEN = "Закройте приложение и откройте заново"
NOTICE_AFTER = 8                     # секунд: открыл приложение сам — бот не нужен
SHOWN_AFTER = 3                      # ещё столько — айфону, который на связи, но уведомления не показал
VOICE_PAUSES = (5_000, 30_000)
_TASKS: set = set()


def _j(data, status: int = 200):
    return web.json_response(data, status=status, headers={**CORS, "Cache-Control": "private, no-store"})


def _spawn(coro):
    async def run():
        try:
            await coro
        except asyncio.CancelledError:
            raise
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[team] фон: {type(e).__name__}: {e}")
    t = asyncio.get_running_loop().create_task(run())
    _TASKS.add(t)
    t.add_done_callback(_TASKS.discard)
    return t


class Refused(Exception):
    """Отказ, который приложение водителя уже умеет читать: gone, away, geo_locked."""
    def __init__(self, response):
        super().__init__("refused")
        self.response = response


# ── кто работает ─────────────────────────────────────────────────────────────
_STAFF = {"at": 0.0, "keys": frozenset()}
_TOP = {"at": 0.0, "db": frozenset(), "blocked": frozenset()}


async def _top(force: bool = False):
    """Менеджеры, заведённые из приложения, и те, кому доступ закрыли."""
    if not force and time.monotonic() - _TOP["at"] < 20:
        return
    try:
        rows = await db.get_managers()
        shut = {int(r["telegram_id"]) for r in rows if r.get("blocked")} | set(await db.get_blocked_access_ids())
        _TOP.update(at=time.monotonic(), blocked=frozenset(shut),
                    db=frozenset(int(r["telegram_id"]) for r in rows if not r.get("blocked")))
    except Exception as e:                                   # noqa: BLE001 — остаётся прежний список
        log.warning(f"[team] менеджеры не прочитаны: {type(e).__name__}")


def _working() -> frozenset:
    """Ключи всех, кто сейчас работает. Раз в секунду: спрашивают на каждое имя."""
    t = time.monotonic()
    if t - _STAFF["at"] > 1:
        drivers = {n for n in cr._all_drivers() if not staff.is_away(n)} | staff.test_driver_names()
        ops = cr._operator_names() | {n for n in staff.OPERATOR_BY_ID.values() if n}
        top = (cr._star_ids() | _TOP["db"]) - _TOP["blocked"]
        _STAFF.update(at=t, keys=frozenset([*(f"drv:{n}" for n in drivers), *(f"op:{n}" for n in ops),
                                            *(f"star:{i}" for i in top)]))
    return _STAFF["keys"]


# Кого в чужую группу можно только позвать: владельца и тех, кто назван в
# настройке. Пока она пуста — всех из STAR: лучше лишнее приглашение, чем
# человек, молча поставленный в группу.
_ONLY = {int(i) for i in re.findall(r"\d+", os.getenv("AMBAR_TEAM_INVITE_ONLY", ""))}


def _protected(key: str) -> bool:
    kind, _, ident = key.partition(":")
    return kind == "star" and (not _ONLY or cr._is_owner(ident) or int(ident) in _ONLY)


tc.ACTIVE = lambda key: key in _working()
tc.PROTECTED = _protected
tc.OWNER = lambda key: key.startswith("star:") and cr._is_owner(key[5:])
tc.LIVE = lambda key: bool(cr._present(key))
tc.LAST = lambda key: int((cr._LAST_SEEN.get(key) or 0) * 1000)


# ── кто вошёл ────────────────────────────────────────────────────────────────
async def _peer(request, raw: str) -> cr.Peer:
    import driver_routes
    import operator_routes
    signed = driver_routes._signed
    if signed(raw, driver_routes.DRIVER_BOT_TOKEN):
        ok = {}

        async def inside(r):
            ok["me"] = r["driver"]
        answer = await driver_routes.require_driver(inside)(request)
        if not ok:
            raise Refused(answer)
        me = ok["me"]
        return cr.Peer("", None, "drv", f"drv:{me['name']}", me["name"],
                       own_op=(me.get("operator") or "").strip(), account=request["tg"].get("id"))
    if signed(raw, operator_routes.OPERATOR_BOT_TOKEN):
        u = operator_routes._validate_operator_init_data(raw)
        need(u, 401, REOPEN, "unauthorized")
        need(u.get("id") in operator_routes.OPERATOR_IDS, 403, CLOSED, "forbidden")
        name = staff.operator_by_tg(u["id"])
        if not name:                                         # общий планшет: за ним тот, кто выбран на панели
            name = unquote(request.headers.get("X-Team-As", ""))[:80].strip()
            need(name in cr._operator_names(), 403, "Выберите оператора", "no_person")
        return cr.Peer("", None, "op", f"op:{name}", name, account=u["id"])
    from config import MANAGER_IDS, OWNER_IDS
    u = API.validate_owner_init_data(raw)
    uid = int((u or {}).get("id") or 0)
    need(uid, 401, REOPEN, "unauthorized")
    need(not (await db.is_manager_blocked(uid) or await db.is_access_blocked(uid)), 403, CLOSED, "blocked")
    need(uid in OWNER_IDS or uid in MANAGER_IDS or await db.is_manager(uid), 403, CLOSED, "forbidden")
    name = cr._star_name(uid)
    if name == "AMBAR STAR" and cr.imya_ok((u.get("first_name") or "").strip()):
        name = u["first_name"].strip()
    return cr.Peer("", None, "star", f"star:{uid}", name)


def _places() -> dict:
    """Где работает человек — кодами районов."""
    from config_offices import OFFICE_CODES
    out = {f"drv:{d['name']}": d.get("district_code") or "" for d in staff.drivers()}
    ops: dict = {}
    for d in staff.DISTRICT_STAFF:
        n, code = (d.get("operator") or "").strip(), OFFICE_CODES.get(d["district"], "")
        if n and code:
            ops.setdefault(n, []).append(code)
    out.update({f"op:{n}": " · ".join(c) for n, c in ops.items()})
    return out


async def _known(peer: cr.Peer) -> list:
    """Строки контактов человека. Кого ещё не было — заводим карточку, и её id
    сразу уходит в списки звонков у всех, кто открыл приложение."""
    rows = [r for r in cr._roster(peer) if not r["key"].startswith("dev:")]
    if await tc.ensure([(peer.key, peer.label), *((r["key"], r["name"]) for r in rows)]):
        _spawn(cr._broadcast_roster())
    return rows


async def _who(request) -> tc.Who:
    auth = request.headers.get("Authorization", "")
    raw = auth[4:] if auth.startswith("tma ") else ""
    need(raw, 401, REOPEN, "unauthorized")
    await cr.refresh_staff()
    await cr._names_load()
    await _top()
    _STAFF["at"] = 0.0
    peer = await _peer(request, raw)
    rows, where = await _known(peer), _places()
    sees = {tc.sid(r["key"]): {"name": r["name"], "where": where.get(r["key"]) or r.get("where") or ""} for r in rows}
    return tc.Who(tc.sid(peer.key), peer.key, peer.label, sees, top=peer.kind == "star")


def _guard(limit: int, per: float = 60):
    """Вход, предел частоты и отказ понятным текстом. В журнал — только имя
    команды: ни текстов, ни имён файлов, ни номеров чатов."""
    def deco(fn):
        @wraps(fn)
        async def wrapped(request):
            if request.method == "OPTIONS":
                return web.Response(status=200, headers=CORS)
            try:
                who = await _who(request)
                need(not API._rate_limited("team_" + fn.__name__, who.id, limit, per), 429,
                     "Слишком часто. Повторите через минуту")
                return await fn(request, who)
            except Refused as e:
                return e.response
            except Problem as e:
                return _j({"error": str(e), "code": e.code}, e.status)
            except (web.HTTPException, asyncio.CancelledError, ConnectionResetError):
                raise
            except Exception as e:                           # noqa: BLE001
                log.exception(f"[team] {fn.__name__}: {type(e).__name__}")
                return _j({"error": "Не удалось выполнить действие. Повторите позже", "code": ""}, 503)
        return wrapped
    return deco


async def _body(request, cap: int) -> dict:
    data = bytearray()
    async for part in request.content.iter_chunked(16384):
        data += part
        need(len(data) <= cap, 413, "Превышен допустимый размер")
    try:
        p = json.loads(bytes(data))
    except ValueError:
        p = None
    need(isinstance(p, dict), 400, "Некорректный запрос")
    return p


# ── ручки ────────────────────────────────────────────────────────────────────
@_guard(300)
async def state(request, who):
    p = await _body(request, 128 * 1024)
    if p.get("open"):                                        # раздел на экране — сообщение бота больше не нужно
        await _withdraw(who.id)
    full = await tc.state(who, p.get("have"), p.get("pics"))
    slim = {**full, "rooms": [{k: v for k, v in r.items() if k not in ("messages", "pins")} for r in full["rooms"]]}
    tag = hashlib.sha1(json.dumps(slim, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    if p.get("tag") == tag and not any("messages" in r for r in full["rooms"]):
        return _j({"same": True})
    return _j({**full, "tag": tag})


@_guard(120)
async def history(request, who):
    p = await _body(request, 4096)
    return _j(await tc.history(who, p.get("room"), p.get("before")))


@_guard(90)
async def search(request, who):
    p = await _body(request, 4096)
    return _j(await tc.search(who, p.get("query"), p.get("before"), p.get("archivedOnly", False)))


@_guard(300)
async def action(request, who):
    out, fx = await tc.act(who, await _body(request, 64 * 1024))
    _after(fx)
    return _j(out)


@_guard(60)
async def upload(request, who):
    try:
        p = json.loads(unquote(request.headers.get("X-Team-File", "")))
    except ValueError:
        p = None
    need(isinstance(p, dict), 400, "Некорректный запрос")
    name = tf.good_name(tc.checked(p.get("name"), 200))
    voice, video, seconds = p.get("voice") is True, p.get("round") is True, p.get("duration") or 0
    need(not (voice and video))
    need(type(seconds) in (int, float) and math.isfinite(seconds) and seconds >= 0)
    # Размер снимка нужен ленте, чтобы оставить под него место заранее. Прислали негодный — обойдётся без него.
    shot = tuple(p.get(k) for k in "wh")
    if not all(type(n) is int and 0 < n <= 20000 for n in shot):
        shot = None
    need((request.content_length or 1) <= tf.MAX_FILE, 413, tf.TOO_BIG)
    rid = await tc.may_upload(who, p.get("room"))
    need(tf.room_left(), 503, "На сервере кончилось место. Файл не сохранён")
    tmp, size, wave = tf.DIR / f".in-{tc.token()}", 0, []
    try:
        with open(tmp, "xb") as out:
            async for part in request.content.iter_chunked(65536):
                size += len(part)
                need(size <= tf.MAX_FILE, 413, tf.TOO_BIG)
                out.write(part)
        need(size, 413, tf.TOO_BIG)
        mime = await asyncio.to_thread(tf.kind_of, p.get("mime"), name, tmp, voice)
        if voice:
            tmp, seconds, wave = await tf.accept_voice(tmp, who.id)
            mime, size, name = "audio/mp4", tmp.stat().st_size, "voice.m4a"
        elif video:                                          # кружок: кадр и длительность — из самого файла
            need(mime in ("video/webm", "video/mp4", "video/quicktime"), 415, "Для видеосообщения нужен видеофайл")
            tmp, seconds, mime, name = await tf.accept_round(tmp, who.id)
            size = tmp.stat().st_size
        blob = tf.keep(tmp)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    try:
        fid = await tc.add_file(who, rid, blob, name=name, mime=mime, size=size, voice=voice, duration=seconds,
                                wave=wave, video=video, shot=shot,
                                doc=p.get("doc") is True and not video and mime.startswith(("image/", "video/")),
                                asr="queued" if (voice or video) and support_stt.available() else "off")
    except BaseException:
        _unlink([blob])
        raise
    return _j({"id": fid, **({"waveform": wave} if voice else {}), **({"duration": seconds} if voice or video else {})})


@_guard(600)
async def file(request, who):
    f = await tc.file_for(who.id, request.match_info["fid"])
    path = tf.path_of(f["blob"])
    need(path, 404, "Файл недоступен")
    return web.FileResponse(path, headers={
        **CORS, "Content-Type": f["mime"], "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; sandbox",
        "Content-Disposition": "attachment; filename*=UTF-8''" + quote(f["name"], safe="")})


# ── что сделать после записи ─────────────────────────────────────────────────
def _unlink(blobs):
    for b in blobs:
        p = tf.path_of(b)
        if p:
            p.unlink(missing_ok=True)


async def _let_go():
    """Удалённое у всех ждёт «Отмены». Не дождалось — стираем и с диска."""
    await asyncio.sleep(tc.BACK_MS / 1000 + 0.05)
    _unlink(await tc.let_go())


def _after(fx: tc.Fx):
    _unlink(fx.unlink)
    if fx.back:
        _spawn(_let_go())
    if fx.voice and _VOICE["wake"]:
        _VOICE["wake"].set()
    _poke(fx.touch)
    for rid, author in fx.news:
        _spawn(_news(rid, author))
    for rid, uid in fx.invited:
        _poke([uid], ring=True)
        _spawn(_notify(uid, rid, "Приглашение в группу"))


_DIRTY: dict = {}                    # id → звякнуть ли: пришло новое
_FLUSH = {"task": None}


def _poke(uids, ring: bool = False):
    """Сказать открытым приложениям, что у человека что-то изменилось. Копим
    десятую секунды: одно действие трогает человека несколько раз."""
    for uid in uids:
        _DIRTY[uid] = _DIRTY.get(uid, False) or ring
    if _DIRTY and (_FLUSH["task"] is None or _FLUSH["task"].done()):
        _FLUSH["task"] = _spawn(_flush())


async def _flush():
    while _DIRTY:
        await asyncio.sleep(0.12)
        batch = dict(_DIRTY)
        _DIRTY.clear()
        for uid, ring in batch.items():
            peers = cr._sessions(tc.key_of(uid))
            if peers:
                n = await tc.badge(uid)
                for p in peers:
                    await p.send(t="team", unread=n, ring=bool(ring))


async def _news(rid: str, author: str):
    uids = await tc.listeners(rid, author)
    _poke(uids, ring=True)
    await asyncio.gather(*(_notify(u, rid, "Новое сообщение", author) for u in uids))


# ── сообщение бота закрытому приложению ──────────────────────────────────────
_WAITING: set = set()


def _address(key: str) -> tuple:
    kind, _, name = key.partition(":")
    token, chat, url = cr._ring_to(kind, name)
    if kind == "drv":
        chat = (staff.driver_chats(name) or [0])[0]
    elif kind == "op" and not chat:
        chat = next((int(s.get("telegram_id") or 0) for s in staff.SENIOR_OPERATORS if s["name"] == name), 0)
    return token, int(chat or 0), url


def _busy(uid: str) -> bool:
    d = tc.person(uid)
    return not d or bool(d.get("notice")) or not tc.ACTIVE(d["key"]) or tc.online(uid)


async def _newest(uid: str) -> int:
    """Последнее сообщение, о котором человеку полагается сказать."""
    out = 0
    async for r in tc._x().team_rooms.find({"members.u": uid}):
        me = tc.member(r, uid)
        if not (me.get("muted") or me.get("archived")):
            t = await tc._tail(r["_id"])
            out = max([out, *(m["id"] for m in t.msgs if m["author"] != uid and not m["deleted"])])
    return out


async def _shown(uid: str) -> bool:
    """Айфон сам показал уведомления обо всём, что пришло, — второго от бота не
    надо. На связи, но промолчал — даём ему ещё немного."""
    key = tc.key_of(uid)
    for pause in (0, SHOWN_AFTER):
        if pause:
            if not any(p.native for p in cr._sessions(key)):
                return False
            await asyncio.sleep(pause)
        if cr.NOTED.get(key, 0) >= await _newest(uid):
            return True
    return False


async def _notify(uid: str, rid: str, what: str, author: str = ""):
    if uid in _WAITING or _busy(uid):
        return
    _WAITING.add(uid)
    try:
        await asyncio.sleep(NOTICE_AFTER)
        if _busy(uid) or not await tc.badge(uid):
            return
        if author and (await _shown(uid) or _busy(uid)):
            return
        key = tc.key_of(uid)
        token, chat, url = _address(key)
        if not (token and chat and url) or await cr.hidden(key):
            return
        text = what
        if not key.startswith("drv:"):
            group = await tc.group_name(rid)
            text += f" · {group or (tc.person(author) or {}).get('name') or ''}".rstrip(" ·")
        res = await API.tg_send(token, chat, text, parse_mode=None, reply_markup={"inline_keyboard": [[
            {"text": "Открыть", "web_app": {"url": url + "/?team=1"}}]]})
        mid = ((res or {}).get("result") or {}).get("message_id")
        if mid:
            await tc.set_notice(uid, {"chat": chat, "mid": int(mid), "at": tc.now()})
            if tc.online(uid):                               # открыл, пока отправляли
                await _withdraw(uid)
    finally:
        _WAITING.discard(uid)


async def _withdraw(uid: str):
    """Человек открыл приложение — убрать сообщение бота из его чата."""
    n = (tc.person(uid) or {}).get("notice")
    if n:
        await tc.set_notice(uid, None)
        _spawn(cr._tg_delete(_address(tc.key_of(uid))[0], n["chat"], n["mid"]))


# ── приложение открыли и закрыли (call_routes зовёт по сокету) ───────────────
async def joined(peer: cr.Peer):
    await _top()
    await _known(peer)
    uid = tc.sid(peer.key)
    if not peer.here:                                        # айфон на связи, но в кармане: человек ничего не открыл
        return

    async def rest():
        await _withdraw(uid)
        await tc.saw(uid)
        _poke([uid])
    _spawn(rest())


def left(key: str):
    uid = tc.sid(key)
    if uid:
        tc.drop_presence(uid)
        _spawn(tc.saw(uid, force=True))


# ── расшифровка голосовых ────────────────────────────────────────────────────
_VOICE = {"wake": None}


async def _voice_once() -> bool:
    f = await tc.next_voice()
    if not f:
        return False
    path, text, tries, began = tf.path_of(f["blob"]), "", int(f.get("tries") or 0) + 1, time.monotonic()
    if path:
        try:
            text = await tf.transcribe(path)
        except support_stt.Busy:
            if tries <= len(VOICE_PAUSES):
                await tc.voice_later(f["blob"], tries, VOICE_PAUSES[tries - 1])
                return True
        except Exception as e:                               # noqa: BLE001 — запись не читается, повтор не поможет
            log.warning(f"[team] расшифровка: {type(e).__name__}")
    _after(await tc.voice_done(f["blob"], text))
    log.info(f"[team] расшифровка: {'готова' if text else 'без текста'}, "
             f"{float(f.get('duration') or 0):.0f} с записи за {time.monotonic() - began:.1f} с")
    return True


async def _voice_loop():
    _VOICE["wake"] = asyncio.Event()
    await asyncio.sleep(6)
    while True:
        _VOICE["wake"].clear()
        pause = 60.0
        try:
            while await _voice_once():
                pass
            due = await tc.next_voice_at()
            if due:
                pause = min(pause, max(1.0, (due - tc.now()) / 1000))
        except asyncio.CancelledError:
            raise
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[team] расшифровка, фон: {type(e).__name__}: {e}")
        try:
            await asyncio.wait_for(_VOICE["wake"].wait(), pause)
        except asyncio.TimeoutError:
            pass


# ── уборка ───────────────────────────────────────────────────────────────────
async def _sweep():
    _unlink(await tc.sweep())
    _unlink(await tc.let_go())
    edge = time.time() - 2 * 3600
    old = [p for p in tf.DIR.iterdir() if p.is_file() and p.stat().st_mtime < edge]
    for p in old:
        if p.name.startswith(".in-"):
            p.unlink(missing_ok=True)
    blobs = [p.name for p in old if not p.name.startswith(".in-")]
    for k in range(0, len(blobs), 500):                      # байты без записи в базе: обрыв посреди загрузки
        part = blobs[k:k + 500]
        _unlink(set(part) - await tc.known_blobs(part))


async def _background():
    await asyncio.sleep(3)
    try:
        await tc.ensure_indexes()
        n = await tc.load_people()
        await _top(force=True)
        await cr.refresh_staff()
        log.info(f"[team] сотрудников в чатах: {n}, расшифровка: {'есть' if support_stt.available() else 'нет'}")
        # Перезапуск мог застать сообщение между записью и ботом.
        for rid, author, ts in await tc.lately(10 * 60_000):
            for uid in await tc.listeners(rid, author):
                if ts > int((tc.person(uid) or {}).get("seen") or 0):
                    _spawn(_notify(uid, rid, "Новое сообщение", author))
    except asyncio.CancelledError:
        raise
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[team] подготовка: {type(e).__name__}: {e}")
    while True:
        try:
            await _sweep()
        except asyncio.CancelledError:
            raise
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[team] уборка: {type(e).__name__}: {e}")
        await asyncio.sleep(600)


async def _start(app):
    app["team_bg"] = [asyncio.create_task(_background()), asyncio.create_task(_voice_loop())]


async def _stop(app):
    for t in app.get("team_bg") or []:
        t.cancel()


def setup(app, api):
    """api — модуль api_server, тот, что запущен (см. support_routes.setup)."""
    global API
    API = api
    tf.prepare()
    for method, path, h in (("POST", "/api/team/state", state), ("POST", "/api/team/history", history),
                            ("POST", "/api/team/search", search), ("POST", "/api/team/action", action),
                            ("POST", "/api/team/upload", upload), ("GET", "/api/team/file/{fid}", file)):
        app.router.add_route("OPTIONS", path, h)
        app.router.add_route(method, path, h)
    cr.JOINED[:] = [joined]
    cr.LEFT[:] = [left]
    cr.SID = tc.sid
    app.on_startup.append(_start)
    app.on_cleanup.append(_stop)
    log.info("[team] team routes mounted")
