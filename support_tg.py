"""Поддержка: всё, что уходит в телеграм.

Один модуль на сервер и на бот поддержки: ответ сотрудника клиенту, копия
обращения операторам, исправление уже отправленной копии. Раньше это было
размазано по четырём местам, и каждое решало по-своему, что и каким ботом
слать: из панели клиенту шло «откройте приложение», из бота — пересылка с
именем оператора, а в шапке обращения стоял номер телеграма клиента.

Правила одни:
  * клиенту пишет «поддержка», а не человек: ни имени, ни ника, ни подписи
    оператора, ни пересылки его сообщения;
  * клиент писал в бот — ответ идёт в тот же бот, и без него ответа у клиента
    нет (must); писал из приложения — ответ лежит там, а в основной бот уходит
    его копия с кнопкой «Открыть переписку»;
  * номера телеграма в сообщениях нет; текст идёт без разметки — в нём слова
    клиента, и одна звёздочка раньше стоила оператору всего сообщения.

Токены читаются из окружения на вызове: модуль подключают и до load_dotenv().
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import aiohttp

import db
import support_core as sc

log = logging.getLogger("support")

UPLOAD_DIR = Path(__file__).parent / "uploads" / "support"
CHANNEL_APP, CHANNEL_SUPPORT, CHANNEL_MAIN = "app", "bot", "mainbot"
_CHANNEL_LABEL = {CHANNEL_SUPPORT: "🤖 Бот поддержки", CHANNEL_MAIN: "🤖 Основной бот"}
_NAMES: dict = {}


def main_token() -> str:
    return os.getenv("BOT_TOKEN", "")


def support_token() -> str:
    return os.getenv("SUPPORT_BOT_TOKEN", "")


def operator_ids() -> list:
    return [int(x) for x in os.getenv("OPERATOR_IDS", "").split(",") if x.strip().isdigit()]


async def call(token: str, method: str, payload: dict | None = None, photo: Path | None = None) -> dict:
    """Вызов Bot API. Сбой — пустой ответ, а не исключение: судьбу отправки
    решает вызывающий по полю ok."""
    if not token:
        return {}
    url = f"https://api.telegram.org/bot{token}/{method}"
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as s:
            if photo is not None:
                form = aiohttp.FormData()
                for k, v in (payload or {}).items():
                    form.add_field(k, v if isinstance(v, str) else json.dumps(v))
                form.add_field("photo", Path(photo).read_bytes(), filename=Path(photo).name,
                               content_type="image/jpeg")
                async with s.post(url, data=form) as r:
                    return await r.json()
            async with s.post(url, json=payload or {}) as r:
                return await r.json()
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[support] tg {method} failed: {type(e).__name__}")
        return {}


async def send_text(token: str, chat_id, text: str, kb: dict | None = None,
                    reply_to: int | None = None) -> dict:
    payload = {"chat_id": chat_id, "text": text[:4096]}
    if kb:
        payload["reply_markup"] = kb
    if reply_to:
        payload["reply_parameters"] = {"message_id": reply_to, "allow_sending_without_reply": True}
    return await call(token, "sendMessage", payload)


async def _bot_name(token: str, env: str) -> str:
    """Имя бота — для ссылки. Из окружения, иначе один раз спрашиваем телеграм."""
    if token in _NAMES:
        return _NAMES[token]
    name = os.getenv(env, "").strip().lstrip("@")
    if not name and token:
        r = await call(token, "getMe")
        name = str(((r or {}).get("result") or {}).get("username") or "")
    if name:
        _NAMES[token] = name
    return name


async def main_bot_name() -> str:
    return await _bot_name(main_token(), "BOT_USERNAME")


async def op_bot_name() -> str:
    return await _bot_name(os.getenv("OPERATOR_BOT_TOKEN", ""), "OPERATOR_BOT_USERNAME")


# ── кто пишет ────────────────────────────────────────────────────────────────
def uname(v) -> str:
    """Ник, годный для показа: у клиента без ника в базе лежит прочерк."""
    s = str(v or "").strip().lstrip("@")
    return "" if s in ("", "—", "-", "None") else s


def name_of(u: dict | None) -> str:
    u = u or {}
    return str(u.get("first_name") or u.get("name") or u.get("full_name") or "Клиент").strip() or "Клиент"


def _vetted(u: dict) -> bool:
    """То же правило, что в приложении: проверен или уже получал заказ."""
    if u.get("verified"):
        return True
    try:
        return int(u.get("orders_done", 0) or 0) > 0
    except (TypeError, ValueError):
        return False


def status_tags(u: dict | None) -> str:
    """Чаще всего пишет человек, застрявший на верификации, — без этой строки
    оператор видит голое «Hello» и не понимает, чего от него ждут."""
    if not u:
        return ""
    tags, hi = [], False
    if u.get("is_banned") or u.get("banned"):
        tags.append("🚫 Забанен")
    if u.get("verify_declined"):
        tags.append("❌ Верификация отклонена")
        hi = True
    elif u.get("verify_requested") and not _vetted(u):
        tags.append("⏳ Ожидает верификации")
        hi = True
    elif not _vetted(u):
        tags.append("🔴 Не верифицирован")
    return (("⚠️ " if hi else "") + " | ".join(tags)) if tags else ""


async def head(key: str, who: dict | None = None, channel: str = "") -> tuple[str, dict]:
    """Шапка сообщения операторам: о чём и кто. Номера телеграма в ней нет."""
    uid, oid = sc.parts(key)
    u = None
    try:
        u = await db.get_user(uid)
    except Exception:                                        # noqa: BLE001
        pass
    name = str((who or {}).get("name") or "").strip() or name_of(u)
    nick = uname((who or {}).get("username")) or uname((u or {}).get("username"))
    top = f"📦 Заказ: #{oid}" if oid else (_CHANNEL_LABEL.get(channel) or "📋 Общий вопрос")
    line = f"👤 {name}" + (f" (@{nick})" if nick else "")
    tags = status_tags(u)
    return f"{top}\n{line}" + (f"\n{tags}" if tags else ""), {"name": name, "username": nick}


async def to_operators(key: str, text: str, *, ts: str = "", reply_ts: str = "",
                       photo: Path | None = None, order_btn: bool = True, channel: str = "") -> int:
    """Сообщение всем операторам через бот поддержки. Ответ реплаем на него
    уходит клиенту (support_bot), поэтому связку «сообщение → переписка»
    запоминаем для каждого. Возвращает, скольким дошло."""
    uid, oid = sc.parts(key)
    token = support_token() or main_token()
    kb = None
    if oid and order_btn:
        op_bot = await op_bot_name()
        if op_bot:
            kb = {"inline_keyboard": [[{"text": f"👁 Открыть заказ #{oid}",
                                        "url": f"https://t.me/{op_bot}?start=order_{oid}"}]]}
    sent = 0
    for op_id in operator_ids():
        try:
            reply_id = await db.get_support_fwd_id(key, reply_ts, op_id) if reply_ts else None
            if photo is not None:
                payload = {"chat_id": str(op_id), "caption": text[:1024]}
                if kb:
                    payload["reply_markup"] = kb
                r = await call(token, "sendPhoto", payload, photo=photo)
            else:
                r = await send_text(token, op_id, text, kb, reply_id)
            fwd = ((r or {}).get("result") or {}).get("message_id")
            if not fwd:
                continue
            sent += 1
            entry = {"user_id": uid, "conv_key": key, "order_id": oid or "general"}
            if channel:
                entry["channel"] = channel
            await db.save_support_map_entry(str(fwd), entry)
            if ts:
                await db.save_support_fwd_id(key, ts, op_id, fwd)
        except Exception as e:                               # noqa: BLE001
            log.error(f"[support] forward to operator failed: {type(e).__name__}: {e}")
    return sent


# ── ответ сотрудника клиенту ─────────────────────────────────────────────────
def photo_file(m: dict) -> Path | None:
    """Файл фото сообщения. Имя — только из букв и цифр: путь из базы наружу
    каталога не выводим."""
    aid = sc.attachment_of(m)
    if not aid.startswith("u-"):
        return None
    name, _, ext = aid[2:].rpartition("-")
    p = UPLOAD_DIR / f"{name}.{ext}"
    return p if name.isalnum() and ext.isalnum() and p.is_file() and not p.is_symlink() else None


async def compose(key: str, doc: dict | None, st: dict, m: dict):
    """Как ответ выглядит в телеграме клиента → (токен, текст, кнопка, обязателен ли, канал)."""
    _uid, oid = sc.parts(key)
    channel = st.get("channel") or CHANNEL_APP
    body = str(m.get("text") or m.get("caption") or "")
    if channel in (CHANNEL_SUPPORT, CHANNEL_MAIN):
        token = support_token() if channel == CHANNEL_SUPPORT else main_token()
        return token, ("💬 " + body).strip(), None, True, channel
    ru = ((doc or {}).get("lang") or "ru") != "en"
    top = ("💬 Поддержка AMBAR" if ru else "💬 AMBAR Support") + (f" · #{oid}" if oid else "")
    kb = None
    name = await main_bot_name()
    link = await sc.thread_link(key) if name else ""
    if name and link:
        kb = {"inline_keyboard": [[{"text": "Открыть переписку" if ru else "Open conversation",
                                    "url": f"https://t.me/{name}?startapp=sup_{link}"}]]}
    return main_token(), top + ("\n\n" + body if body else ""), kb, False, CHANNEL_APP


async def deliver(key: str, mid: str) -> dict | None:
    """Отправить ответ сотрудника клиенту в телеграм и записать, что вышло.
    None — такого ответа нет. Повтор доставки новой записи в чате не создаёт."""
    doc = await sc.thread_doc(key)
    msgs = sc.messages_of(doc)
    st = sc.state_of(doc, key)
    _i, m = sc.find_msg(msgs, mid)
    if m is None or m.get("role") != "operator" or m.get("service"):
        return None
    uid, _oid = sc.parts(key)
    token, text, kb, must, channel = await compose(key, doc, st, m)
    f = photo_file(m) if m["type"] == "photo" else None
    if f is not None:
        payload = {"chat_id": str(uid), "caption": text[:1024]}
        if kb:
            payload["reply_markup"] = kb
        r = await call(token, "sendPhoto", payload, photo=f)
    else:
        r = await send_text(token, uid, text, kb)
    ok = bool((r or {}).get("ok"))
    tg = {"state": "accepted" if ok else "failed", "channel": channel, "must": must,
          "at": sc.now_iso()}
    if ok:
        tg["mid"] = ((r or {}).get("result") or {}).get("message_id")
        tg["photo"] = f is not None
    else:
        log.warning(f"[support] reply not accepted by telegram ({channel})")
    await sc.set_delivery(key, m["id"], tg, issue=must and not ok)
    return tg


async def delivered(key: str, mid: str, *, ok: bool, channel: str, tg_mid=None, photo: bool = False):
    """Записать исход отправки, которую сделал сам бот (копия ответа из телеграма)."""
    tg = {"state": "accepted" if ok else "failed", "channel": channel, "must": True,
          "at": sc.now_iso()}
    if ok and tg_mid:
        tg.update(mid=tg_mid, photo=photo)
    await sc.set_delivery(key, mid, tg, issue=not ok)


async def sync_edit(key: str, mid: str) -> bool | None:
    """Ответ исправили — исправить и его копию в телеграме клиента. Не вышло —
    сотрудник видит, что там осталась прежняя версия. None — копии нет."""
    doc = await sc.thread_doc(key)
    msgs = sc.messages_of(doc)
    st = sc.state_of(doc, key)
    _i, m = sc.find_msg(msgs, mid)
    tg = (m or {}).get("tg") or {}
    if m is None or tg.get("state") != "accepted" or not tg.get("mid"):
        return None
    uid, _oid = sc.parts(key)
    # Править копию надо тем же ботом, который её отправил, а канал переписки с
    # тех пор мог смениться.
    token, text, kb, _must, _ch = await compose(key, doc, {**st, "channel": tg.get("channel")}, m)
    payload = {"chat_id": uid, "message_id": tg["mid"]}
    if kb:
        payload["reply_markup"] = kb
    if tg.get("photo"):
        r = await call(token, "editMessageCaption", {**payload, "caption": text[:1024]})
    else:
        r = await call(token, "editMessageText", {**payload, "text": text[:4096]})
    ok = bool((r or {}).get("ok"))
    await sc.patch_message(key, mid, {"tg.edit": "ok" if ok else "failed"})
    return ok
