"""Поддержка: ручки клиента, оператора и STAR.

Переписка одна на все три приложения, и меняется она в одном месте —
support_core. Здесь только вход и выход: кто спрашивает, что ему можно, что уйдёт
в телеграм.

Три набора ручек:
  клиент    /api/support/…            подпись клиентского бота
  оператор  /api/operator/support/…   подпись бота операторов
  STAR      /api/owner/support/…      подпись бота владельца, только чтение

Прежние ручки оставлены рядом и отвечают в прежнем виде. Страницы сами не
перезагружаются, а панель оператора открыта всю смену: экран, открытый до
выкладки, должен доработать как работал. Прежние —
  /api/support/messages, /api/operator/support, /api/operator/support/thread,
  /api/operator/support/customers, /api/owner/support-threads,
  /api/owner/support-thread; отправка (send, send-image) — общая, она понимает
  оба вида запроса.

Клиенту наружу идёт только то, что собрал support_core.client_message: имени
оператора, заметок, служебных строк и скрытых им сообщений там нет. Номер
телеграма не показывается никому: сотрудник на странице — это имя.
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import time
import uuid
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path

from aiohttp import web

import db
import operator_routes as opr
import support_core as sc
import support_stt
import support_tg as stg
import support_voice
from operator_routes import require_operator
from owner_auth import CORS_HEADERS, require_owner
from star_owner import attach_star_staff

log = logging.getLogger("support")

API = None                      # модуль api_server — ставит setup(): подпись, лимиты, телеграм
PHOTO_MAX = 5 * 1024 * 1024
NOREPLY_AFTER = 15 * 60         # секунд без ответа — и владельцы узнают
_ORDER_RE = re.compile(r"[A-Za-z0-9_-]{1,40}")
_BATCH_RE = re.compile(r"[A-Za-z0-9_-]{6,64}")
_PHOTO_AID = re.compile(r"^u-([0-9a-zA-Z]{6,40})-(jpg|jpeg|png|gif|webp|heic)$")
_PHOTO_MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
               "gif": "image/gif", "webp": "image/webp", "heic": "image/heic"}
_TASKS: set = set()
_INFLIGHT: set = set()          # задания рассылки, которые уже кто-то делает


# ── ответ и отказ ────────────────────────────────────────────────────────────
def _j(data, status: int = 200):
    return web.json_response(data, status=status, headers=CORS_HEADERS)


def _fail(e: sc.SupportError):
    return _j({"error": e.code, **e.extra}, e.status)


def _safe(handler):
    """Отказ службы переписок — ответом с кодом, а не падением ручки."""
    @wraps(handler)
    async def wrapped(request):
        try:
            return await handler(request)
        except sc.SupportError as e:
            return _fail(e)
        except web.HTTPException:
            raise
        except Exception as e:                               # noqa: BLE001
            log.exception(f"[support] {request.method} {request.path}: {e}")
            return _j({"error": "server"}, 500)
    return wrapped


def _int(v, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


async def _json(request) -> dict:
    try:
        body = await request.json()
    except Exception:                                        # noqa: BLE001
        body = None
    return body if isinstance(body, dict) else {}


async def _read_form(request, cap: int = PHOTO_MAX + 256 * 1024) -> dict:
    """Поля формы. Текст — строкой, файл — {data, name}. Больше cap не читаем:
    предел тела у aiohttp на потоковое чтение формы не действует."""
    try:
        reader = await request.multipart()
    except Exception:                                        # noqa: BLE001
        raise sc.SupportError("bad_form")
    out, total = {}, 0
    async for part in reader:
        buf = bytearray()
        while True:
            chunk = await part.read_chunk(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > cap:
                raise sc.TooLong("too_large")
            buf += chunk
        name = part.name or ""
        if part.filename is not None or name in ("image", "audio"):
            out[name] = {"data": bytes(buf), "name": part.filename or ""}
        else:
            out[name] = buf.decode("utf-8", "replace")
    return out


# ── клиент: кто это ──────────────────────────────────────────────────────────
def require_client(handler=None, *, empty: str = ""):
    """Ручка клиента: подпись телеграма обязательна.

    Новая страница шлёт её заголовком, прежняя — в теле запроса (у снимка —
    полем формы). empty — имя списка, которым прежняя ручка чтения отвечает на
    негодную подпись вместо отказа: вне телеграма экран не должен падать."""
    def deco(fn):
        @wraps(fn)
        async def wrapped(request):
            if request.method == "OPTIONS":
                return web.Response(status=200, headers=CORS_HEADERS)
            auth = request.headers.get("Authorization", "")
            raw = auth[4:] if auth.startswith("tma ") else ""
            body = form = None
            if request.method == "POST":
                if (request.content_type or "").lower().startswith("multipart/"):
                    if not raw:
                        try:
                            form = await _read_form(request)
                        except sc.SupportError as e:
                            return _fail(e)
                        raw = str(form.get("initData") or "")
                else:
                    body = await _json(request)
                    raw = raw or str(body.get("initData") or "")
            elif empty and not auth.startswith("tma "):
                return _j({"error": "missing auth"}, 401)
            user = API.validate_init_data(raw) if raw else None
            if not user or not user.get("id"):
                if empty and request.method == "GET":
                    return _j({empty: []})
                return _j({"error": "auth failed"}, 401)
            request["client"] = user
            request["body"] = body
            request["form"] = form
            return await fn(request)
        return wrapped
    return deco(handler) if callable(handler) else deco


def _uid(request) -> int:
    return int(request["client"]["id"])


def _who(user: dict) -> dict:
    return {"name": f"{user.get('first_name', '')} {user.get('last_name', '')}".strip(),
            "username": _uname(user.get("username"))}


_uname = stg.uname


def _name(u: dict | None) -> str:
    return str((u or {}).get("first_name") or (u or {}).get("name") or (u or {}).get("full_name") or "—")


async def _banned(uid: int) -> bool:
    try:
        return bool(await db.is_banned(uid))
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[support] ban check failed: {e}")
        return False


async def _client_key(uid: int, src, *, create: bool = False) -> str:
    """Ключ переписки клиента из запроса. Чужой ключ — отказ; новая переписка
    по заказу заводится только по своему заказу."""
    key = str(src.get("key") or src.get("conv_key") or "").strip()
    if key:
        if key != str(uid) and not key.startswith(f"{uid}_"):
            raise sc.Forbidden()
        if "_" not in key:
            return key                                       # самый старый вид ключа: только читать
        tail = key.partition("_")[2]
    else:
        tail = str(src.get("order_id") or "").strip().lstrip("#")
    if tail in ("", "general"):
        return f"{uid}_general"
    if not _ORDER_RE.fullmatch(tail):
        raise sc.SupportError("bad_order")
    key = f"{uid}_{tail}"
    if create and not await sc.thread_doc(key):
        o = (await sc.orders_brief([tail])).get(tail)
        if not o or str(o.get("customer_id")) != str(uid):
            raise sc.NotFound("order")
    return key


def _features(*, phone: bool = False) -> dict:
    return {"voice": support_voice.available(), "transcript": support_stt.available(),
            "callback": bool(phone),
            "photos": True, "photo_max": PHOTO_MAX, "text_max": sc.CLIENT_TEXT_MAX}


def _page(msgs: list, q, conv) -> dict:
    """Кусок переписки: новое после отметки, старое до отметки или хвост.

    next_after_seq — по какое сообщение переписка просмотрена этим ответом. Он
    считает и то, что читающему не показано: иначе скрытое сообщение в конце
    держало бы отметку на месте, и опрос вечно читал бы одно и то же."""
    limit = max(1, min(_int(q.get("limit"), 60), 200))
    n = len(msgs)
    if "after_seq" in q:
        after = max(0, _int(q.get("after_seq")))
        vis = [x for x in (conv(m) for m in msgs if m["seq"] > after) if x]
        more = len(vis) > limit
        out = vis[:limit]
        return {"messages": out, "next_after_seq": out[-1]["seq"] if more else n,
                "has_more": more}
    before = _int(q.get("before_seq")) or n + 1
    vis = [x for x in (conv(m) for m in msgs if m["seq"] < before) if x]
    out = vis[-limit:]
    res = {"messages": out, "oldest_seq": out[0]["seq"] if out else 0,
           "has_older": len(vis) > limit, "has_more": False}
    if "before_seq" not in q:
        res["next_after_seq"] = n
    return res


# ── вложения ─────────────────────────────────────────────────────────────────
def _save_photo(data: bytes) -> tuple[str, Path]:
    """Тип — по самим байтам, а не по названию: каталог раздаётся наружу, и
    «фото» с именем evil.html стало бы нашей страницей."""
    if not data:
        raise sc.SupportError("no image")
    if len(data) > PHOTO_MAX:
        raise sc.TooLong("too_large")
    ext = API._sniff_image_ext(data)
    if not ext:
        raise sc.SupportError("not_an_image")
    stg.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    fname = f"{uuid.uuid4().hex[:12]}{ext}"
    path = stg.UPLOAD_DIR / fname
    path.write_bytes(data)
    return f"/uploads/support/{fname}", path


def _photo_file(aid: str):
    m = _PHOTO_AID.fullmatch(aid or "")
    if not m:
        return None
    p = stg.UPLOAD_DIR / f"{m.group(1)}.{m.group(2)}"
    return (p, _PHOTO_MIME[m.group(2)]) if p.is_file() and not p.is_symlink() else None


def _file_of(m: dict):
    """Файл вложения сообщения → (путь, тип) или None."""
    aid = sc.attachment_of(m)
    return support_voice.path_of(aid) if m.get("type") == "voice" else _photo_file(aid)


async def _client_may(uid: int, aid: str) -> bool:
    """Вложение лежит в переписке этого клиента, в сообщении, которое ему видно."""
    for d in await sc.client_docs(uid):
        for m in sc.messages_of(d):
            if m["type"] in ("photo", "voice") and sc.attachment_of(m) == aid:
                return sc.client_sees(m)
    return False


def _send_file(found):
    if not found:
        return _j({"error": "not_found"}, 404)
    path, mime = found
    return web.FileResponse(path, headers={
        **CORS_HEADERS, "Content-Type": mime, "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff"})


def _batch(src) -> dict:
    bid = str(src.get("batch_id") or "")
    if not bid:
        return {}
    idx = _int(src.get("batch_index"), -1)
    if not _BATCH_RE.fullmatch(bid) or not 0 <= idx < 6:
        raise sc.SupportError("bad_batch")
    return {"batch_id": bid, "batch_index": idx}


# ── телеграм ─────────────────────────────────────────────────────────────────
def _spawn(coro):
    t = asyncio.ensure_future(coro)
    _TASKS.add(t)
    t.add_done_callback(_TASKS.discard)
    return t


def _job(kind: str, **extra) -> dict:
    return {"id": sc.new_id("j"), "kind": kind, **extra}


async def _run_job(key: str, job: dict):
    """Рассылка по записанному сообщению. Задание лежит в переписке с той же
    записи, что и сообщение: перезапуск посреди рассылки её не теряет."""
    jid = job.get("id") or ""
    if jid in _INFLIGHT:
        return
    _INFLIGHT.add(jid)
    try:
        kind = job.get("kind")
        if kind == "inbound":
            await _fan_inbound(key, job)
        elif kind == "reply":
            await stg.deliver(key, job.get("mid"))
    except Exception as e:                                   # noqa: BLE001
        log.exception(f"[support] job {job.get('kind')} {key}: {e}")
    finally:
        _INFLIGHT.discard(jid)
        try:
            await sc.job_done(key, jid)
        except Exception:                                    # noqa: BLE001
            pass


async def _fan_inbound(key: str, job: dict):
    """Сообщение клиента из приложения → операторам в телеграм и владельцам."""
    doc = await sc.thread_doc(key)
    msgs = sc.messages_of(doc)
    _i, m = sc.find_msg(msgs, job.get("mid"))
    if m is None:
        return
    _uid, oid = sc.parts(key)
    top, who = await stg.head(key, job.get("who"))
    reply_ts = ""
    if m.get("reply_to_id"):
        _k, target = sc.find_msg(msgs, m["reply_to_id"])
        reply_ts = (target or {}).get("ts", "")
    if m["type"] == "photo":
        cap = m.get("caption") or ""
        await stg.to_operators(key, f"📸 Фото\n{top}" + (f"\n\n💬 {cap}" if cap else ""),
                               ts=m["ts"], reply_ts=reply_ts, photo=stg.photo_file(m))
    elif m["type"] == "voice":
        sec = int(m.get("duration_ms") or 0) // 1000
        await stg.to_operators(
            key, f"🎤 Голосовое сообщение · {sec // 60}:{sec % 60:02d}\n{top}\n\n"
                 "Слушать — в панели, раздел «Поддержка».", ts=m["ts"], reply_ts=reply_ts)
    else:
        await stg.to_operators(key, f"{top}\n\n💬 {m.get('text') or ''}", ts=m["ts"],
                               reply_ts=reply_ts)
        await _owners_new(key, oid, who["name"], who["username"] or "—", m.get("text") or "")
    log.info(f"[support] inbound {m['type']} order={oid or 'general'}")


async def _owners_new(key: str, oid: str, user_name: str, username: str, text: str):
    """Владельцам: новое обращение, а при словах жалобы — жалоба. Кто подписан
    на оба события, получает только жалобу."""
    try:
        from owner_routes import notify_owners, OWNER_BOT_TOKEN
        ctx_lbl = f"заказ #{oid}" if oid else "общий вопрос"
        meta = {"conv_key": key, "order_id": oid}
        low = text.lower()
        matched = [kw for kw in API._COMPLAINT_KEYWORDS if re.search(r"\b" + re.escape(kw), low)]
        text_new = (f"💬 *Новое обращение в поддержку*\n"
                    f"Клиент: {user_name} (@{username})\n"
                    f"Контекст: {ctx_lbl}\n"
                    f"_{text[:100]}_")
        if not matched:
            await notify_owners("support.new", text_new, meta=meta)
            return
        highlighted = text[:200]
        for kw in matched:
            highlighted = re.sub(r"\b(" + re.escape(kw) + r"\w*)", r"⟨ *\1* ⟩", highlighted,
                                 flags=re.IGNORECASE)
        text_complaint = (f"⚠️ *Жалоба — ключевые слова*\n"
                          f"Клиент: {user_name} (@{username})\n"
                          f"Контекст: {ctx_lbl}\n\n"
                          f"\"{highlighted}\"")
        complaint_subs = await db.get_owners_subscribed_to("support.complaint")
        new_subs = await db.get_owners_subscribed_to("support.new")
        await db.insert_notification("support.complaint", text_complaint, meta=meta)
        for owner in complaint_subs:
            try:
                r = await API.tg_send(OWNER_BOT_TOKEN, owner, text_complaint, parse_mode="Markdown")
                if not r or not r.get("ok"):
                    log.error(f"[owner-notif] support.complaint TG error: {r}")
            except Exception as e:                           # noqa: BLE001
                log.error(f"[owner-notif] support.complaint failed: {e}")
        await db.insert_notification("support.new", text_new, meta=meta)
        for owner in new_subs:
            if owner in set(complaint_subs):
                continue
            try:
                r = await API.tg_send(OWNER_BOT_TOKEN, owner, text_new, parse_mode="Markdown")
                if not r or not r.get("ok"):
                    log.error(f"[owner-notif] support.new TG error: {r}")
            except Exception as e:                           # noqa: BLE001
                log.error(f"[owner-notif] support.new failed: {e}")
    except Exception as e:                                   # noqa: BLE001
        log.error(f"[owner-notif] support notification failed: {e}")


async def _owners_replied(key: str, who: str, text: str):
    try:
        from owner_routes import notify_owners
        uid, oid = sc.parts(key)
        u = (await sc.users_brief([uid])).get(uid) or {}
        await notify_owners(
            "support.replied",
            f"🎧 *Оператор ответил в поддержке*\n"
            f"Клиент: {_name(u)} (@{_uname(u.get('username')) or '—'})\n"
            f"Контекст: {'заказ #' + oid if oid else 'общий вопрос'}\n"
            f"Оператор: {who}\n"
            f"_«{text[:150]}»_",
            meta={"conv_key": key, "order_id": oid})
    except Exception as e:                                   # noqa: BLE001
        log.error(f"[support] support.replied notify failed: {e}")


async def _event(key: str, name: str, text: str, by: str = ""):
    """Строка хода обращения — для сотрудников. Клиенту она не видна."""
    try:
        msg = {"role": "system", "type": "event", "service": True, "event": name, "text": text}
        if by:
            msg["by"] = by
        await sc.append(key, msg)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[support] event {name}: {e}")


# ── клиент ───────────────────────────────────────────────────────────────────
@require_client
@_safe
async def c_threads(request):
    """Мои обращения: строка на переписку, непрочитанное, что включено."""
    uid = _uid(request)
    me = sc.client_principal(uid)
    rows = []
    for d in await sc.client_docs(uid):
        key = d.get("conv_key") or ""
        if "_" not in key:
            continue
        row = sc.client_thread(d, key, me)
        if not row["count"] and not row["callback"]:
            continue
        if d.get("link"):
            row["link"] = d["link"]
        rows.append(row)
    orders = await sc.orders_brief([r["order_id"] for r in rows])
    for r in rows:
        o = orders.get(r["order_id"]) or {}
        r["order_status"] = o.get("status", "") if str(o.get("customer_id")) == str(uid) else ""
    rows.sort(key=lambda r: r["last_public_at"], reverse=True)
    u = (await sc.users_brief([uid])).get(uid) or {}
    return _j({"threads": rows, "unread_total": sum(r["unread_count"] for r in rows),
               "features": _features(phone=bool(u.get("phone_verified")))})


@require_client
@_safe
async def c_thread(request):
    """Переписка: хвост, новое после отметки или старое до неё; правки и скрытия."""
    uid = _uid(request)
    me = sc.client_principal(uid)
    q = request.query
    key = await _client_key(uid, q)
    doc = await sc.thread_doc(key)
    msgs = sc.messages_of(doc)
    st = sc.state_of(doc, key)
    changes, resync = sc.client_changes(doc, msgs, me, _int(q.get("after_change")))
    row = sc.client_thread(doc, key, me)
    if row["order_id"] and "after_seq" not in q:
        o = (await sc.orders_brief([row["order_id"]])).get(row["order_id"]) or {}
        row["order_status"] = o.get("status", "") if str(o.get("customer_id")) == str(uid) else ""
    # Отметки «прочитано» у прежней переписки нет: непрочитанных в ней ноль, и
    # черту «Новые сообщения» ставить не перед чем — прочитано всё, что есть.
    seen = (st.get("read") or {}).get("client")
    return _j({"key": key, **_page(msgs, q, lambda m: sc.client_message(m, msgs, me)),
               "changes": changes, "resync": resync,
               "change_cursor": int(st.get("change_cursor") or 0),
               "revision": int((doc or {}).get("revision") or 0),
               "read_seq": int(seen if seen is not None else (msgs[-1]["seq"] if msgs else 0)),
               "thread": row})


@require_client(empty="messages")
@_safe
async def c_messages_old(request):
    """Чтение переписки прежней страницей клиента: список целиком или после времени."""
    uid = _uid(request)
    key = request.query.get("conv_key", "")
    if key != str(uid) and not key.startswith(f"{uid}_"):
        return _j({"error": "forbidden"}, 403)
    me = sc.client_principal(uid)
    msgs = sc.messages_of(await sc.thread_doc(key))
    after = request.query.get("after", "")
    out = [x for x in (sc.client_message(m, msgs, me) for m in msgs
                       if not after or m["ts"] > after) if x]
    return _j({"messages": out})


def _reply_args(src) -> dict:
    return {"cmid": str(src.get("client_msg_id") or ""),
            "reply_to_id": str(src.get("reply_to_id") or ""),
            "reply_to_ts": str(src.get("reply_to_ts") or "")}


async def _client_sent(request, key: str, res: sc.Appended, extra: dict | None = None):
    """Ответ на отправку клиента + рассылка операторам, если сообщение новое."""
    uid = _uid(request)
    me = sc.client_principal(uid)
    _touched()
    out = {"ok": True, "ts": res.msg["ts"],
           "message": sc.client_message(res.msg, res.msgs, me),
           "duplicate": not res.created, **(extra or {})}
    return _j(out)


@require_client
@_safe
async def c_send(request):
    body = request["body"] or {}
    uid = _uid(request)
    # Каждое сообщение уходит операторам в телеграм: без тормоза это пушка,
    # наведённая на чат команды.
    if API._rate_limited("support", uid, 20, 60):
        log.warning("[rl] support flood")
        return API._too_many()
    if await _banned(uid):
        return _j({"error": "banned"}, 403)
    text = str(body.get("text") or "").strip()
    if not text:
        return _j({"error": "empty message"}, 400)
    if len(text) > sc.CLIENT_TEXT_MAX:
        raise sc.TooLong(limit=sc.CLIENT_TEXT_MAX)
    key = await _client_key(uid, body, create=True)
    msg = {"role": "user", "type": "text", "text": text, "via": "app"}
    quote = str(body.get("reply_to_text") or "").strip()
    if quote and not body.get("reply_to_id"):
        msg["reply_to_text"] = quote[:300]
        msg["reply_to_role"] = body.get("reply_to_role") if body.get("reply_to_role") in ("user", "operator") else ""
    job = _job("inbound", who=_who(request["client"]))
    res = await sc.append(key, msg, channel="app", lang=str(body.get("lang") or ""),
                          job=job, **_reply_args(body))
    if res.created:
        _spawn(_run_job(key, {**job, "mid": res.msg["id"]}))
    return await _client_sent(request, key, res)


@require_client
@_safe
async def c_send_image(request):
    uid = _uid(request)
    if API._rate_limited("upload", uid, 30, 300):
        log.warning("[rl] upload flood")
        return API._too_many(300)
    form = request["form"] or await _read_form(request)
    if await _banned(uid):
        return _j({"error": "banned"}, 403)
    data = (form.get("image") or {}).get("data") if isinstance(form.get("image"), dict) else None
    caption = str(form.get("caption") or "").strip()
    if len(caption) > sc.CLIENT_TEXT_MAX:
        raise sc.TooLong(limit=sc.CLIENT_TEXT_MAX)
    key = await _client_key(uid, form, create=True)
    batch = _batch(form)
    url, path = _save_photo(data or b"")
    msg = {"role": "user", "type": "photo", "url": url, "caption": caption, "via": "app",
           "digest": hashlib.sha256(data).hexdigest(), **batch}
    job = _job("inbound", who=_who(request["client"]))
    try:
        res = await sc.append(key, msg, channel="app", lang=str(form.get("lang") or ""),
                              job=job, **_reply_args(form))
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    if res.created:
        _spawn(_run_job(key, {**job, "mid": res.msg["id"]}))
    else:
        path.unlink(missing_ok=True)                         # повтор: второй файл не нужен
    return await _client_sent(request, key, res, {"url": res.msg.get("url", "")})


@require_client
@_safe
async def c_send_voice(request):
    uid = _uid(request)
    if not support_voice.available():
        return _j({"error": "voice_off"}, 404)
    if API._rate_limited("voice", uid, 12, 300):
        return API._too_many(300)
    form = request["form"] or await _read_form(request, cap=support_voice.MAX_BYTES + 64 * 1024)
    if await _banned(uid):
        return _j({"error": "banned"}, 403)
    cmid = str(form.get("client_msg_id") or "")
    if not cmid:
        raise sc.SupportError("client_msg_id")
    data = (form.get("audio") or {}).get("data") if isinstance(form.get("audio"), dict) else None
    key = await _client_key(uid, form, create=True)
    try:
        info = await support_voice.accept(data or b"")
    except support_voice.BadVoice as e:
        code = str(e.args[0] if e.args else "format")
        return _j({"error": "bad_voice", "reason": code}, 413 if code == "size" else 415)
    # Есть чем расшифровать — запись ждёт текста («pending»); нечем — текста у
    # неё не будет («off»), и обещать его никому не надо.
    stt = "pending" if support_stt.available() else "off"
    msg = {"role": "user", "type": "voice", "via": "app", "transcript_status": stt,
           "digest": hashlib.sha256(data).hexdigest(), **info}
    job = _job("inbound", who=_who(request["client"]))
    try:
        res = await sc.append(key, msg, channel="app", lang=str(form.get("lang") or ""), job=job,
                              cmid=cmid, reply_to_id=str(form.get("reply_to_id") or ""))
    except BaseException:
        support_voice.discard(info["attachment_id"])
        raise
    if res.created:
        _spawn(_run_job(key, {**job, "mid": res.msg["id"]}))
        _stt_kick()
    else:
        support_voice.discard(info["attachment_id"])
    return await _client_sent(request, key, res)


@require_client
@_safe
async def c_read(request):
    body = request["body"] or {}
    uid = _uid(request)
    key = await _client_key(uid, body)
    return _j({"ok": True, "read_seq": await sc.mark_read(key, "client", body.get("through_seq"))})


@require_client
@_safe
async def c_edit(request):
    body = request["body"] or {}
    uid = _uid(request)
    me = sc.client_principal(uid)
    if API._rate_limited("support-edit", uid, 30, 60):
        return API._too_many()
    if await _banned(uid):
        return _j({"error": "banned"}, 403)
    key = await _client_key(uid, body)
    text = body.get("text") if "text" in body else body.get("caption")
    before = int(body.get("expected_version") or 0)
    m, _st = await sc.edit(key, str(body.get("message_id") or ""), principal=me, text=text,
                           expected_version=body.get("expected_version"),
                           request_id=str(body.get("request_id") or ""))
    msgs = sc.messages_of(await sc.thread_doc(key))
    _i, cur = sc.find_msg(msgs, m["id"])
    if cur and cur["version"] > before and cur["version"] == m["version"]:
        _spawn(_fan_edited(key, cur))
    return _j({"ok": True, "message": sc.client_message(cur or m, msgs, me)})


async def _fan_edited(key: str, m: dict):
    """Клиент исправил сообщение — операторам, которые ведут переписку в
    телеграме, приходит новая версия ответом на прежнюю."""
    try:
        top, _w = await stg.head(key)
        body = m.get("text") or m.get("caption") or ""
        await stg.to_operators(key, f"✏️ Клиент изменил сообщение\n{top}\n\n💬 {body}",
                               reply_ts=m["ts"])
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[support] edited fan-out: {e}")


@require_client
@_safe
async def c_hide(request):
    body = request["body"] or {}
    uid = _uid(request)
    key = await _client_key(uid, body)
    return _j(await sc.hide(key, str(body.get("message_id") or ""),
                            principal=sc.client_principal(uid)))


@require_client
@_safe
async def c_feedback(request):
    """Ответ на «Вопрос решён?»."""
    body = request["body"] or {}
    uid = _uid(request)
    key = await _client_key(uid, body)
    helped = bool(body.get("helped"))
    st, changed = await sc.feedback(key, resolution_id=str(body.get("resolution_id") or ""),
                                    helped=helped)
    _touched()
    if changed:
        await _event(key, "helped" if helped else "not_helped",
                     "Клиент: вопрос решён" if helped else "Клиент: вопрос не решён")
        if not helped:
            top, _w = await stg.head(key, _who(request["client"]))
            _spawn(stg.to_operators(key, f"↩️ Клиент ответил: вопрос не решён\n{top}"))
    doc = await sc.thread_doc(key)
    return _j({"ok": True, "thread": sc.client_thread(doc, key, sc.client_principal(uid))})


@require_client
@_safe
async def c_callback(request):
    """Попросить перезвонить или отменить просьбу."""
    body = request["body"] or {}
    uid = _uid(request)
    if API._rate_limited("support-call", uid, 10, 60):
        return API._too_many()
    if await _banned(uid):
        return _j({"error": "banned"}, 403)
    want = bool(body.get("want", True))
    key = await _client_key(uid, body, create=want)
    u = (await sc.users_brief([uid])).get(uid) or {}
    phone = str(u.get("phone_verified") or "")
    if want and not phone:
        raise sc.Conflict("no_phone")
    st, changed = await sc.callback(key, want=want)
    _touched()
    if changed:
        await _event(key, "callback_requested" if want else "callback_cancelled",
                     "Клиент попросил перезвонить" if want else "Клиент отменил просьбу о звонке")
        top, _w = await stg.head(key, _who(request["client"]))
        # Номер — тот, что клиент подтвердил: оператор звонит прямо из сообщения.
        _spawn(stg.to_operators(key, (f"📞 Клиент просит перезвонить\n{top}\n📱 {phone}" if want
                                      else f"📞 Клиент отменил просьбу о звонке\n{top}")))
    doc = await sc.thread_doc(key)
    return _j({"ok": True, "thread": sc.client_thread(doc, key, sc.client_principal(uid))})


@require_client
@_safe
async def c_photo(request):
    aid = request.match_info.get("aid", "")
    found = _photo_file(aid)
    if not found or not await _client_may(_uid(request), aid):
        return _j({"error": "not_found"}, 404)
    return _send_file(found)


@require_client
@_safe
async def c_voice(request):
    aid = request.match_info.get("aid", "")
    found = support_voice.path_of(aid)
    if not found or not await _client_may(_uid(request), aid):
        return _j({"error": "not_found"}, 404)
    return _send_file(found)


# ── сотрудники: общее ────────────────────────────────────────────────────────
def _me(request, src=None) -> dict:
    """Кто работает в панели: имя, выбранное за планшетом; без выбора — аккаунт."""
    who = str((src or {}).get("as") or request.query.get("as") or "").strip()[:60]
    if who and who in _people(request):
        return {"id": sc.staff_sid(name=who), "name": who}
    try:
        who = opr._staff_mod.operator_by_tg(request["op_id"]) or ""
    except Exception:                                        # noqa: BLE001
        who = ""
    if who:
        return {"id": sc.staff_sid(name=who), "name": who}
    u = request["op_user"]
    name = ("@" + u["username"]) if u.get("username") else (
        f"{u.get('first_name', '')} {u.get('last_name', '')}".strip() or "Оператор")
    return {"id": sc.staff_sid(tg_id=request["op_id"]), "name": name}


def _people(request) -> list:
    try:
        return [p["name"] for p in opr._people_for(request, opr._districts())]
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[support] список людей панели не прочитан: {e}")
        return []


def _brief(u: dict | None) -> dict:
    """Клиент для сотрудника: имя и чем с ним связаться. Номера телеграма нет."""
    u = u or {}
    return {
        "name": _name(u),
        "username": _uname(u.get("username")),
        "phone": str(u.get("phone_verified") or ""),
        "verified": bool(u.get("verified")),
        "banned": bool(u.get("banned") or u.get("is_banned")),
        "verify_wait": bool(u.get("verify_requested") and not u.get("verified")
                            and not u.get("verify_declined")),
        "verify_declined": bool(u.get("verify_declined")),
    }


def _order_brief(o: dict | None):
    if not o:
        return None
    return {"order_id": o.get("order_id", ""), "status": o.get("status", ""),
            "total": o.get("total", 0), "address": o.get("address", ""), "lane": opr._lane(o)}


async def _rows(docs: list, sid: str = "") -> list:
    """Строки очереди: состояние обращения, клиент и заказ — двумя запросами на всё."""
    uids, oids = set(), set()
    for d in docs:
        uid, oid = sc.parts(d.get("conv_key") or "")
        uids.add(uid)
        oids.add(oid)
    users = await sc.users_brief(uids)
    orders = await sc.orders_brief(oids)
    out = []
    for d in docs:
        key = d.get("conv_key") or ""
        uid, oid = sc.parts(key)
        if not uid:
            continue
        st = sc.state_of(d, key)
        row = {"key": key, "order_id": oid, "client": _brief(users.get(uid)),
               "order": _order_brief(orders.get(oid)) if oid else None,
               "last_ts": st.get("last_ts") or "", "last_role": st.get("last_role") or "",
               "last_text": st.get("last_text") or "", "last_type": st.get("last_type") or "",
               "last_duration_ms": int(st.get("last_voice_ms") or 0),
               "last_hidden": bool(st.get("last_hidden")),
               "last_by": st.get("last_by") or "",
               "last_mine": bool(sid) and bool(st.get("last_author"))
               and st.get("last_author") == sc.staff_principal(sid),
               **sc.staff_state(st, op_id=sid, revision=int(d.get("revision") or 0))}
        row["unread"] = bool(sid) and int(st.get("last_inbound_seq") or 0) > sc.staff_cursor(st, sid)
        out.append(row)
    return out


_COUNTS: dict = {}


def _touched():
    """Очередь изменилась — числа на фильтрах пересчитать при следующем запросе."""
    _COUNTS.clear()


async def _counts(sid: str) -> dict:
    """Числа на фильтрах — по всей очереди, а не по загруженной странице."""
    now = time.monotonic()
    hit = _COUNTS.get(sid)
    if hit and now - hit[0] < 3:
        return hit[1]
    c = await sc.queue_counts(sid)
    if len(_COUNTS) > 200:
        _COUNTS.clear()
    _COUNTS[sid] = (now, c)
    return c


async def _thread_out(key: str, q, *, me: dict | None, people: list | None = None,
                      must_exist: bool = False) -> dict:
    """Переписка для сотрудника. Первое открытие — с карточкой клиента, заказом
    и его прежними обращениями; опрос — только новое."""
    uid, oid = sc.parts(key)
    if not uid:
        raise sc.SupportError("bad_key")
    doc = await sc.thread_doc(key)
    if must_exist and doc is None:
        raise sc.NotFound("thread not found")
    msgs = sc.messages_of(doc)
    st = sc.state_of(doc, key)
    sid = (me or {}).get("id") or ""
    viewer = sc.staff_principal(sid) if sid else ""
    write = bool(me)
    out = {"key": key, "order_id": oid,
           **_page(msgs, q, lambda m: sc.staff_message(m, msgs, st, viewer=viewer, can_write=write)),
           "state": sc.staff_state(st, op_id=sid, revision=int((doc or {}).get("revision") or 0)),
           "changes": sc.staff_changes(doc, msgs, st, _int(q.get("after_change")),
                                       viewer=viewer, can_write=write),
           "notes": [{"id": n.get("id"), "at": n.get("at"), "by": n.get("by"), "text": n.get("text")}
                     for n in (doc or {}).get("notes") or []]}
    if "after_seq" in q:
        return out
    u = (await sc.users_brief([uid])).get(uid) or {}
    # Номер аккаунта — только здесь, в открытой переписке и в соседних переписках
    # того же человека: по нему профиль клиента сверяет, что карточка, заказы и
    # история — одного аккаунта, а не тёзки. На экран он не выводится.
    out["client"] = {"id": uid, **_brief(u), "orders_total": u.get("orders_total", 0),
                     "note": u.get("custom_name", "")}
    out["order"] = _order_brief((await sc.orders_brief([oid])).get(oid)) if oid else None
    others = [d for d in await sc.client_rows(uid) if d.get("conv_key") != key]
    out["others"] = [{**r, "client": {"id": uid, **r["client"]}} for r in await _rows(others, sid)]
    if me:
        out["me"] = {"name": me["name"]}
        out["staff"] = [{"sid": sc.staff_sid(name=n), "name": n} for n in (people or [])
                        if sc.staff_sid(name=n) != sid]
    return out


async def waiting_brief(limit: int = 60) -> list:
    """Вопросы без ответа — для ленты «нужно внимание» панели оператора."""
    docs = await sc.waiting_rows(limit)
    users = await sc.users_brief([sc.parts(d.get("conv_key") or "")[0] for d in docs])
    out = []
    for d in docs:
        uid, oid = sc.parts(d.get("conv_key") or "")
        if uid:
            out.append({"key": d["conv_key"], "order_id": oid, "name": _name(users.get(uid)),
                        "last_text": str(d.get("last_text") or "")[:90],
                        "at": d.get("waiting_since") or d.get("last_ts") or ""})
    return out


# ── оператор ─────────────────────────────────────────────────────────────────
@require_operator
@_safe
async def op_queue(request):
    """Очередь: кто ждёт — сверху, давние выше; фильтр и числа считает сервер."""
    me = _me(request)
    name = request.query.get("filter") or "all"
    if name not in ("all", "waiting", "mine", "done"):
        name = "all"
    # limit — сколько спокойных обращений отдать: панель просит столько, сколько
    # уже показывает, и получает список целиком свежим, а не кусками разной давности.
    docs, nxt = await sc.queue_page(name, me["id"], before_ms=_int(request.query.get("before")),
                                    limit=_int(request.query.get("limit"), 60))
    return _j({"rows": await _rows(docs, me["id"]), "counts": await _counts(me["id"]),
               "next": nxt, "filter": name, "me": {"name": me["name"]}})


@require_operator
@_safe
async def op_badge(request):
    """Сколько обращений ждут — для значка на кнопке «Поддержка»."""
    return _j({"waiting": (await _counts(_me(request)["id"]))["waiting"]})


@require_operator
@_safe
async def op_open(request):
    """Переписка. Открыть — не значит прочитать: «прочитано» страница шлёт
    отдельно, когда сообщения действительно показаны."""
    key = (request.query.get("key") or "").strip()
    return _j(await _thread_out(key, request.query, me=_me(request), people=_people(request)))


@require_operator
@_safe
async def op_read(request):
    body = await _json(request)
    me = _me(request, body)
    key = str(body.get("key") or "").strip()
    if not sc.parts(key)[0]:
        raise sc.SupportError("bad_key")
    return _j({"ok": True, "read_seq": await sc.mark_read(key, f"ops.{me['id']}",
                                                         body.get("through_seq"))})


async def _staff_sent(key: str, me: dict, res: sc.Appended, job: dict, notify_text: str):
    """Доставить ответ клиенту и собрать ответ странице — новой и прежней."""
    if res.created:
        _INFLIGHT.add(job["id"])
        try:
            await stg.deliver(key, res.msg["id"])
        finally:
            _INFLIGHT.discard(job["id"])
            await sc.job_done(key, job["id"])
        _spawn(_owners_replied(key, me["name"], notify_text))
    _touched()
    doc = await sc.thread_doc(key)
    msgs = sc.messages_of(doc)
    st = sc.state_of(doc, key)
    _i, m = sc.find_msg(msgs, res.msg["id"])
    m = m or res.msg
    delivered = not (((m.get("tg") or {}).get("state") == "failed") and (m.get("tg") or {}).get("must"))
    old = {"role": "operator", "type": m["type"], "ts": m["ts"], "by": m.get("by", "")}
    for k in ("text", "url", "caption"):
        if m.get(k) is not None:
            old[k] = m[k]
    if not delivered:
        old["delivered"] = False
    return _j({"ok": True, "duplicate": not res.created,
               "message": sc.staff_message(m, msgs, st, viewer=sc.staff_principal(me["id"]),
                                           can_write=True),
               "state": sc.staff_state(st, op_id=me["id"],
                                       revision=int((doc or {}).get("revision") or 0)),
               "msg": old, "delivered": delivered})


@require_operator
@_safe
async def op_send(request):
    """Ответ оператора из панели. Пишется в ту же переписку, что и ответ
    реплаем в телеграме; клиенту уходит туда, где он писал последним."""
    body = await _json(request)
    me = _me(request, body)
    key = str(body.get("key") or "").strip()
    text = str(body.get("text") or "").strip()
    if not sc.parts(key)[0] or not text:
        raise sc.SupportError("bad_request")
    if len(text) > sc.STAFF_TEXT_MAX:
        raise sc.TooLong(limit=sc.STAFF_TEXT_MAX)
    job = _job("reply")
    through = body.get("responds_through_seq")
    res = await sc.append(key, {"role": "operator", "type": "text", "text": text, "by": me["name"]},
                          author=sc.staff_principal(me["id"]), claim=me, job=job,
                          through=None if through is None else _int(through),
                          cmid=str(body.get("client_msg_id") or ""),
                          reply_to_id=str(body.get("reply_to_id") or ""))
    log.info(f"[support] reply from panel ({me['name']})")
    return await _staff_sent(key, me, res, job, text)


@require_operator
@_safe
async def op_send_image(request):
    form = await _read_form(request)
    me = _me(request, form)
    key = str(form.get("key") or "").strip()
    if not sc.parts(key)[0]:
        raise sc.SupportError("bad_request")
    caption = str(form.get("caption") or "").strip()
    if len(caption) > 1000:
        raise sc.TooLong(limit=1000)
    data = (form.get("image") or {}).get("data") if isinstance(form.get("image"), dict) else None
    batch = _batch(form)
    url, path = _save_photo(data or b"")
    job = _job("reply")
    through = form.get("responds_through_seq")
    try:
        res = await sc.append(key, {"role": "operator", "type": "photo", "url": url,
                                    "caption": caption, "by": me["name"],
                                    "digest": hashlib.sha256(data).hexdigest(), **batch},
                              author=sc.staff_principal(me["id"]), claim=me, job=job,
                              through=None if through in (None, "") else _int(through),
                              cmid=str(form.get("client_msg_id") or ""),
                              reply_to_id=str(form.get("reply_to_id") or ""))
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    if not res.created:
        path.unlink(missing_ok=True)
    return await _staff_sent(key, me, res, job, caption or "Фото")


@require_operator
@_safe
async def op_edit(request):
    body = await _json(request)
    me = _me(request, body)
    key = str(body.get("key") or "").strip()
    text = body.get("text") if "text" in body else body.get("caption")
    before = _int(body.get("expected_version"))
    m, _st = await sc.edit(key, str(body.get("message_id") or ""),
                           principal=sc.staff_principal(me["id"]), staff_id=me["id"], text=text,
                           expected_version=body.get("expected_version"),
                           request_id=str(body.get("request_id") or ""))
    if m["version"] > before:
        await stg.sync_edit(key, m["id"])
    doc = await sc.thread_doc(key)
    msgs = sc.messages_of(doc)
    st = sc.state_of(doc, key)
    _i, cur = sc.find_msg(msgs, m["id"])
    return _j({"ok": True, "message": sc.staff_message(cur or m, msgs, st, can_write=True,
                                                       viewer=sc.staff_principal(me["id"]))})


_ACTION_TEXT = {
    "take": "В работе: {by}", "handover": "Принято от оператора: {by}",
    "resolve": "Решено: {by}", "reopen": "Снова в работе: {by}",
    "callback_done": "Перезвонили — {by}", "callback_missed": "Не дозвонились — {by}",
}


@require_operator
@_safe
async def op_action(request):
    """Взять, передать, решить, вернуть в работу, заметка, итог звонка."""
    body = await _json(request)
    me = _me(request, body)
    key = str(body.get("key") or "").strip()
    act = str(body.get("action") or "")
    if not sc.parts(key)[0]:
        raise sc.SupportError("bad_key")
    to = None
    if act == "assign":
        want = str(body.get("to") or "")
        name = next((n for n in _people(request) if sc.staff_sid(name=n) == want), "")
        if not name:
            raise sc.SupportError("bad_assignee")
        to = {"id": want, "name": name}
    before = sc.state_of(await sc.thread_doc(key), key)
    st = await sc.action(key, act, op=me, to=to, text=str(body.get("text") or ""),
                         expected_revision=body.get("expected_revision"),
                         request_id=str(body.get("request_id") or ""))
    _touched()
    if act == "assign":
        if (before.get("assignee") or {}).get("id") != to["id"]:
            await _event(key, "assigned", f"Передано: {me['name']} → {to['name']}", me["name"])
    elif act in _ACTION_TEXT and (
            act in ("callback_done", "callback_missed")
            or before.get("status") != st.get("status")
            or (before.get("assignee") or {}).get("id") != (st.get("assignee") or {}).get("id")):
        await _event(key, act, _ACTION_TEXT[act].format(by=me["name"]), me["name"])
    doc = await sc.thread_doc(key)
    st = sc.state_of(doc, key)
    return _j({"ok": True,
               "state": sc.staff_state(st, op_id=me["id"],
                                       revision=int((doc or {}).get("revision") or 0)),
               "notes": [{"id": n.get("id"), "at": n.get("at"), "by": n.get("by"), "text": n.get("text")}
                         for n in (doc or {}).get("notes") or []]})


@require_operator
@_safe
async def op_retry(request):
    """«Повторить доставку»: ответ записан, а в телеграм клиента не ушёл."""
    body = await _json(request)
    me = _me(request, body)
    key = str(body.get("key") or "").strip()
    mid = str(body.get("message_id") or "")
    if not sc.parts(key)[0]:
        raise sc.SupportError("bad_key")
    if await stg.deliver(key, mid) is None:
        raise sc.NotFound()
    _touched()
    doc = await sc.thread_doc(key)
    msgs = sc.messages_of(doc)
    st = sc.state_of(doc, key)
    _i, m = sc.find_msg(msgs, mid)
    return _j({"ok": True,
               "message": sc.staff_message(m, msgs, st, viewer=sc.staff_principal(me["id"]),
                                           can_write=True),
               "state": sc.staff_state(st, op_id=me["id"],
                                       revision=int((doc or {}).get("revision") or 0))})


@require_operator
@_safe
async def op_history(request):
    key = (request.query.get("key") or "").strip()
    return _j({"versions": await sc.history(key, request.query.get("message_id") or "")})


_CUSTOMERS = {"at": 0.0, "list": []}


async def _customers() -> list:
    """Клиенты для поиска. Список общий и меняется редко — держим минуту."""
    if time.monotonic() - _CUSTOMERS["at"] > 60 or not _CUSTOMERS["list"]:
        _CUSTOMERS.update(at=time.monotonic(), list=await sc.customers_brief())
    return _CUSTOMERS["list"]


@require_operator
@_safe
async def op_find(request):
    """Найти клиента, чтобы написать первым: по имени, нику, телефону или
    номеру заказа. По номеру телеграма не ищем и его не показываем."""
    q = (request.query.get("q") or "").strip().lower().lstrip("@#")
    if len(q) < 2:
        return _j({"customers": []})
    out = []
    oid = q.upper()
    if _ORDER_RE.fullmatch(oid) and oid.startswith("AMB"):
        o = (await sc.orders_brief([oid])).get(oid)
        uid = _int((o or {}).get("customer_id"))
        if uid:
            u = (await sc.users_brief([uid])).get(uid) or {}
            out.append({"key": f"{uid}_{oid}", "order_id": oid, **_brief(u),
                        "orders_total": u.get("orders_total", 0)})
    digits = "".join(c for c in q if c.isdigit())
    hits = []
    for u in await _customers():
        uid = _int(u.get("telegram_id"))
        if not uid:
            continue
        phone = str(u.get("phone_verified") or "")
        if (q in _name(u).lower() or q in _uname(u.get("username")).lower()
                or (len(digits) >= 4 and digits in phone)):
            hits.append((str(u.get("last_seen") or u.get("first_seen") or ""), uid, u))
    hits.sort(key=lambda h: h[0], reverse=True)
    out += [{"key": f"{uid}_general", "order_id": "", **_brief(u),
             "orders_total": u.get("orders_total", 0)} for _seen, uid, u in hits[:40]]
    return _j({"customers": out})


@require_operator
@_safe
async def op_photo(request):
    return _send_file(_photo_file(request.match_info.get("aid", "")))


@require_operator
@_safe
async def op_voice(request):
    return _send_file(support_voice.path_of(request.match_info.get("aid", "")))


# ── оператор: прежние ручки для страниц, открытых до выкладки ────────────────
def _old_row(r: dict) -> dict:
    uid, _oid = sc.parts(r["key"])
    lane = (r.get("order") or {}).get("lane", "")
    wait = bool(r.get("waiting_ms"))
    prio = ((0 if lane == "new" else 1 if lane == "work" else 2) if wait
            else (3 if lane in ("new", "work") else 4))
    return {"key": r["key"], "order_id": r["order_id"],
            "order_status": (r.get("order") or {}).get("status", ""), "order_lane": lane,
            "order_total": (r.get("order") or {}).get("total", 0),
            "client": {"id": uid, **r["client"]}, "wait": wait, "prio": prio,
            "last_ts": r["last_ts"], "last_role": r["last_role"],
            "last_text": r["last_text"][:90], "channel": r.get("channel", ""), "seen": not wait}


def _old_msg(m: dict) -> dict | None:
    if m.get("role") not in ("user", "operator"):
        return None
    out = {"role": m["role"], "type": m["type"], "ts": m["ts"]}
    for k in ("text", "url", "caption", "by", "via", "reply_to_text", "reply_to_role"):
        if m.get(k) is not None:
            out[k] = m[k]
    if m["type"] == "voice":
        out.update(type="text", text="Голосовое сообщение")
    tg = m.get("tg") or {}
    if m.get("delivered") is False or (tg.get("state") == "failed" and tg.get("must")):
        out["delivered"] = False
    return out


@require_operator
@_safe
async def op_list_old(request):
    me = _me(request)
    docs, _nxt = await sc.queue_page("all", me["id"], limit=200)
    rows = [_old_row(r) for r in await _rows(docs, me["id"])]
    rows.sort(key=lambda r: r["prio"])
    return _j({"threads": rows, "waiting": sum(1 for r in rows if r["wait"])})


@require_operator
@_safe
async def op_thread_old(request):
    key = (request.query.get("key") or "").strip()
    uid, oid = sc.parts(key)
    if not uid:
        return _j({"error": "bad_key"}, 400)
    doc = await sc.thread_doc(key)
    msgs = sc.messages_of(doc)
    u = (await sc.users_brief([uid])).get(uid) or {}
    order = _order_brief((await sc.orders_brief([oid])).get(oid)) if oid else None
    others = [d for d in await sc.client_rows(uid) if d.get("conv_key") != key]
    return _j({"key": key, "order_id": oid, "channel": (doc or {}).get("channel", ""),
               "order": order,
               "client": {"id": uid, **_brief(u), "orders_total": u.get("orders_total", 0),
                          "note": u.get("custom_name", "")},
               "messages": [x for x in map(_old_msg, msgs) if x],
               "others": [_old_row(r) for r in await _rows(others)]})


@require_operator
@_safe
async def op_customers_old(request):
    q = (request.query.get("q") or "").strip().lower().lstrip("@")
    digits = "".join(c for c in q if c.isdigit())
    hits = []
    for u in await _customers():
        uid = _int(u.get("telegram_id"))
        if not uid:
            continue
        phone = str(u.get("phone_verified") or "")
        if q and not (q in _name(u).lower() or q in _uname(u.get("username")).lower()
                      or q in str(uid) or (digits and digits in phone)):
            continue
        hits.append((str(u.get("last_seen") or u.get("first_seen") or ""), uid, u))
    hits.sort(key=lambda h: h[0], reverse=True)
    return _j({"customers": [{"id": uid, **_brief(u), "orders_total": u.get("orders_total", 0),
                              "last_seen": seen} for seen, uid, u in hits[:40]]})


# ── STAR: только чтение ──────────────────────────────────────────────────────
@require_owner
@_safe
async def ow_queue(request):
    docs, nxt = await sc.recent_rows(before_ms=_int(request.query.get("before")))
    return _j({"rows": await _rows(docs), "next": nxt})


async def _owner_key(request) -> str:
    key = (request.query.get("key") or "").strip()
    if not key and request.query.get("order"):
        key = await sc.key_for_order(request.query.get("order"))
    if not key:
        raise sc.NotFound("thread not found")
    return key


@require_owner
@_safe
async def ow_open(request):
    # Владелец только читает: оператор может открыть пустую переписку, чтобы
    # написать первым, а для владельца переписки, которой нет, нет вовсе.
    return _j(await _thread_out(await _owner_key(request), request.query, me=None, must_exist=True))


@require_owner
@_safe
async def ow_history(request):
    key = (request.query.get("key") or "").strip()
    return _j({"versions": await sc.history(key, request.query.get("message_id") or "")})


@require_owner
@_safe
async def ow_photo(request):
    return _send_file(_photo_file(request.match_info.get("aid", "")))


@require_owner
@_safe
async def ow_voice(request):
    return _send_file(support_voice.path_of(request.match_info.get("aid", "")))


def _star_states(docs: list) -> tuple[dict, dict]:
    """Состояния для сводки STAR: кто ведёт и с какого времени клиент ждёт.

    Берутся из тех же записей, что и очередь оператора, отдельных копий нет.
    Начало ожидания — то же число, по которому очередь считает «ждёт N минут»."""
    states, names = {}, {}
    for d in docs:
        key = d.get("conv_key") or ""
        st = sc.state_of(d, key)
        a = st.get("assignee") or None
        aid = str((a or {}).get("id") or "")
        row = {"key": key, "assignee_id": aid or None, "status": st.get("status") or sc.NEW}
        if aid:
            names[aid] = str(a.get("name") or "")
        ms = int(st.get("waiting_ms") or 0)
        if not st.get("waiting_since"):
            row.update(waiting_since=None, waiting_start_seq=None)
        elif ms > 0:
            row.update(waiting_since=datetime.fromtimestamp(ms / 1000, timezone.utc),
                       waiting_start_seq=st.get("waiting_start_seq"))
        states[key] = row
    return states, names


@require_owner
@_safe
async def ow_threads_old(request):
    """Список «Чаты» STAR: последние переписки, у каждой — ответственный и
    начало ожидания. Время — серверное: часы телефона сверяются по server_now.

    «Проверен» и «заблокирован» — для значка на аватаре: те же два признака, что
    видит оператор, из той же пачки записей клиентов, которой строится список
    (_rows читает всех разом), — отдельных запросов на клиента нет."""
    docs, _nxt = await sc.recent_rows(limit=50)
    rows = await _rows(docs)
    public = [{"key": r["key"], "order_id": r["order_id"], "name": r["client"]["name"],
               "username": r["client"]["username"],
               "verified": r["client"]["verified"], "banned": r["client"]["banned"],
               "count": r["count"],
               "last_ts": r["last_ts"], "last_role": r["last_role"],
               "last_text": r["last_text"][:80]} for r in rows]
    states, names = _star_states(docs)
    return _j(attach_star_staff(public, states, names, now=datetime.now(timezone.utc),
                                owner_authorized=True))


@require_owner
@_safe
async def ow_thread_old(request):
    key = await _owner_key(request)
    uid, oid = sc.parts(key)
    u = (await sc.users_brief([uid])).get(uid) or {}
    msgs = sc.messages_of(await sc.thread_doc(key))
    b = _brief(u)
    return _j({"key": key, "order_id": oid,
               "client": {"id": uid, "name": b["name"], "username": b["username"],
                          "verified": b["verified"], "banned": b["banned"]},
               "messages": [x for x in map(_old_msg, msgs) if x]})


# ── фон: подготовка базы, недоделанная рассылка, «клиент ждёт» ───────────────
async def _noreply_tick():
    """Клиент ждёт ответа четверть часа — владельцы узнают. Один раз на ожидание.

    Давнее не будим: служба могла стоять, и письмо о вчерашнем вопросе — шум.
    «Один раз» держит сама запись: отметку ставит тот, кто успел первым, и
    письмо шлёт только он — сколько бы процессов ни смотрело в очередь."""
    now = int(datetime.now(timezone.utc).timestamp() * 1000)
    coll = sc._coll()
    cur = coll.find({"waiting_ms": {"$gt": now - 6 * 3600 * 1000, "$lt": now - NOREPLY_AFTER * 1000}},
                    {"_id": 0, "conv_key": 1, "waiting_start_seq": 1, "last_text": 1}).limit(100)
    for d in [d async for d in cur]:
        key, seq = d["conv_key"], d.get("waiting_start_seq")
        r = await coll.update_one({"conv_key": key, "waiting_start_seq": seq,
                                   "alert_seq": {"$ne": seq}}, {"$set": {"alert_seq": seq}})
        if not r.modified_count:
            continue
        try:
            from owner_routes import notify_owners
            uid, oid = sc.parts(key)
            u = (await sc.users_brief([uid])).get(uid) or {}
            await notify_owners(
                "support.noreply",
                f"⏰ *Клиент ждёт ответа 15 минут*\n"
                f"Клиент: {_name(u)} (@{_uname(u.get('username')) or '—'})\n"
                f"Контекст: {'заказ #' + oid if oid else 'общий вопрос'}\n"
                f"_{str(d.get('last_text') or '')[:100]}_",
                meta={"conv_key": key, "order_id": oid})
        except Exception as e:                               # noqa: BLE001
            log.error(f"[support] support.noreply notify failed: {e}")


async def _sweep_jobs():
    now = int(datetime.now(timezone.utc).timestamp() * 1000)
    for key, job in await sc.jobs_pending():
        if job.get("id") in _INFLIGHT or now - sc.ms_of(job.get("at")) < 90_000:
            continue
        if now - sc.ms_of(job.get("at")) > 6 * 3600 * 1000:
            await sc.job_done(key, job.get("id"))            # слишком старое — не рассылаем
            continue
        await _run_job(key, job)


# ── фон: расшифровка голосовых ───────────────────────────────────────────────
STT_RETRY_MS = (5_000, 30_000)      # пауза перед второй и перед третьей попыткой
STT_REQUEUE_DAYS = 7                # голосовые не старше этого, принятые без расшифровки, расшифровываем
STT_START_DELAY = 5                 # секунд от запуска сервера до первого прохода очереди
_STT = {"wake": None}


def _stt_kick():
    """Пришло голосовое — очередь смотрим сейчас, а не по расписанию."""
    ev = _STT.get("wake")
    if ev is not None:
        ev.set()


async def _stt_once(now: int | None = None) -> bool:
    """Одна запись из очереди: взять, расшифровать, записать итог.
    False — брать нечего: очередь пуста, занята или её время не пришло."""
    t = sc.now_ms() if now is None else int(now)
    for key, mid, due in await sc.stt_queue():
        if due > t:
            continue
        job = await sc.stt_claim(key, mid, now=t)
        if not job:
            continue
        aid = sc.attachment_of(job)
        found = support_voice.path_of(aid)
        text, retry, began = "", 0, time.monotonic()
        if found:
            try:
                text = await support_stt.transcribe(found[0])
            except support_stt.Busy:
                retry = STT_RETRY_MS[min(int(job["stt_tries"]), len(STT_RETRY_MS)) - 1]
            except Exception as e:                           # noqa: BLE001 — запись не читается, повтор не поможет
                log.warning(f"[support] расшифровка: {type(e).__name__}")
        status = await sc.stt_publish(key, mid, aid, text=text, retry_ms=retry, now=now)
        # В журнал — только итог и время: ни текста, ни того, чья запись.
        log.info(f"[support] расшифровка: {status or 'уже не нужна'}, "
                 f"{int(job.get('duration_ms') or 0) / 1000:.0f} с записи за {time.monotonic() - began:.1f} с")
        return True
    return False


async def _stt_loop():
    _STT["wake"] = asyncio.Event()
    await asyncio.sleep(STT_START_DELAY)
    try:
        on = support_stt.available()
        # Одна строка на запуск: по журналу видно, идёт ли на этой машине расшифровка.
        log.info("[support] расшифровка голосовых: " + ("включена" if on else "выключена — движка на машине нет"))
        if on:
            n = await sc.stt_requeue(sc.now_ms() - STT_REQUEUE_DAYS * 86400 * 1000)
            if n:
                log.info(f"[support] голосовых без расшифровки поставлено в очередь: {n}")
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[support] расшифровка, подготовка: {e}")
    while True:
        _STT["wake"].clear()
        pause = 60.0
        try:
            while await _stt_once():
                pass
            dues = [due for _k, _m, due in await sc.stt_queue()]
            if dues:
                pause = min(pause, max(1.0, (min(dues) - sc.now_ms()) / 1000))
        except asyncio.CancelledError:
            raise
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[support] расшифровка, фон: {e}")
        try:
            await asyncio.wait_for(_STT["wake"].wait(), pause)
        except asyncio.TimeoutError:
            pass


async def _background():
    await asyncio.sleep(3)
    try:
        await sc.ensure_indexes()
        done = await sc.backfill()
        if done:
            log.info(f"[support] состояние поставлено прежним перепискам: {done}")
        done = await sc.voice_len_backfill()
        if done:
            log.info(f"[support] длина голосового поставлена в сводку переписок: {done}")
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[support] подготовка базы: {e}")
    tick = 0
    while True:
        try:
            await _noreply_tick()
            if tick % 5 == 0:
                await _sweep_jobs()
        except asyncio.CancelledError:
            raise
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[support] фон: {e}")
        tick += 1
        await asyncio.sleep(60)


async def _support_bg_start(app):
    app["support_bg"] = asyncio.create_task(_background())
    app["support_stt"] = asyncio.create_task(_stt_loop())


async def _support_bg_stop(app):
    for name in ("support_bg", "support_stt"):
        t = app.get(name)
        if t:
            t.cancel()


def setup(app, api):
    """api — модуль api_server (тот, что запущен): подпись клиента, лимиты,
    отправка в телеграм. Передаётся, а не импортируется: сервер запускают как
    __main__, и импорт по имени дал бы вторую копию модуля со своим состоянием."""
    global API
    API = api
    stg.UPLOAD_DIR = api.UPLOAD_DIR
    routes = [
        ("GET",  "/api/support/threads",                 c_threads),
        ("GET",  "/api/support/thread",                  c_thread),
        ("GET",  "/api/support/messages",                c_messages_old),
        ("POST", "/api/support/send",                    c_send),
        ("POST", "/api/support/send-image",              c_send_image),
        ("POST", "/api/support/send-voice",              c_send_voice),
        ("POST", "/api/support/read",                    c_read),
        ("POST", "/api/support/edit",                    c_edit),
        ("POST", "/api/support/hide",                    c_hide),
        ("POST", "/api/support/feedback",                c_feedback),
        ("POST", "/api/support/callback",                c_callback),
        ("GET",  "/api/support/photo/{aid}",             c_photo),
        ("GET",  "/api/support/voice/{aid}",             c_voice),
        ("GET",  "/api/operator/support/queue",          op_queue),
        ("GET",  "/api/operator/support/badge",          op_badge),
        ("GET",  "/api/operator/support/open",           op_open),
        ("POST", "/api/operator/support/read",           op_read),
        ("POST", "/api/operator/support/send",           op_send),
        ("POST", "/api/operator/support/send-image",     op_send_image),
        ("POST", "/api/operator/support/edit",           op_edit),
        ("POST", "/api/operator/support/action",         op_action),
        ("POST", "/api/operator/support/retry-delivery", op_retry),
        ("GET",  "/api/operator/support/history",        op_history),
        ("GET",  "/api/operator/support/find",           op_find),
        ("GET",  "/api/operator/support/photo/{aid}",    op_photo),
        ("GET",  "/api/operator/support/voice/{aid}",    op_voice),
        ("GET",  "/api/operator/support",                op_list_old),
        ("GET",  "/api/operator/support/thread",         op_thread_old),
        ("GET",  "/api/operator/support/customers",      op_customers_old),
        ("GET",  "/api/owner/support/queue",             ow_queue),
        ("GET",  "/api/owner/support/open",              ow_open),
        ("GET",  "/api/owner/support/history",           ow_history),
        ("GET",  "/api/owner/support/photo/{aid}",       ow_photo),
        ("GET",  "/api/owner/support/voice/{aid}",       ow_voice),
        ("GET",  "/api/owner/support-threads",           ow_threads_old),
        ("GET",  "/api/owner/support-thread",            ow_thread_old),
    ]
    for method, path, handler in routes:
        app.router.add_route("OPTIONS", path, handler)
        app.router.add_route(method, path, handler)
    app.on_startup.append(_support_bg_start)
    app.on_cleanup.append(_support_bg_stop)
