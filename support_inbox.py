"""Единая точка приёма обращений клиента.

Написать нам можно тремя способами: чат внутри приложения, бот поддержки и
основной бот. В базу попадал только первый — остальные два жили пересылками в
чате админов или не жили вообще, и панель оператора их не видела. Здесь всё
сводится в одну переписку на клиента: где бы человек ни написал, обращение
одно, история одна, и ответ уходит туда, где он писал последним.
"""

import os
from datetime import datetime, timezone

import aiohttp

import db

CHANNEL_APP     = "app"      # чат внутри мини-аппа
CHANNEL_SUPPORT = "bot"      # @ambar_support_bot
CHANNEL_MAIN    = "mainbot"  # основной бот AMBAR

# Читаем окружение на вызове, а не на импорте: модуль подключают и до
# load_dotenv(), и тогда токены оказались бы пустыми навсегда.
def _support_token() -> str:
    return os.getenv("SUPPORT_BOT_TOKEN", "")


def _main_token() -> str:
    return os.getenv("BOT_TOKEN", "")


def _operator_ids() -> list:
    return [int(x) for x in os.getenv("OPERATOR_IDS", "").split(",")
            if x.strip().isdigit()]

_CHANNEL_LABEL = {
    CHANNEL_SUPPORT: "🤖 Бот поддержки",
    CHANNEL_MAIN:    "🤖 Основной бот",
}


def conv_key(uid: int) -> str:
    """Тот же ключ, что у «Общего вопроса» в приложении: переписка одна."""
    return f"{uid}_general"


def status_line(u: dict | None) -> str:
    """Кто пишет. Чаще всего это человек, застрявший на верификации, — без
    этой строки оператор видит голое «Hello» и не понимает, чего от него ждут."""
    u = u or {}
    tags = []
    if u.get("is_banned") or u.get("banned"):
        tags.append("🚫 Забанен")
    if u.get("verify_declined"):
        tags.append("❌ Верификация отклонена")
    elif u.get("verify_requested") and not u.get("verified"):
        tags.append("⏳ Ждёт верификации")
    elif not u.get("verified") and not int(u.get("orders_done", 0) or 0):
        tags.append("🔴 Не верифицирован")
    return " | ".join(tags)


async def _replied_to(uid: int, channel: str, reply_tg_mid: int) -> tuple[str, str]:
    """На какое наше сообщение клиент ответил в телеграме → (переписка, сообщение).

    Ответ поддержки по заказу приходит клиенту копией в бот; ответ на эту копию
    должен вернуться в переписку того же заказа, а не в «Общий вопрос»."""
    import support_core as sc
    if not reply_tg_mid:
        return "", ""
    for d in await sc.client_docs(uid):
        for m in sc.messages_of(d):
            t = m.get("tg") or {}
            if m.get("role") == "operator" and t.get("mid") == int(reply_tg_mid) \
                    and (t.get("channel") or "app") in (channel, "app" if channel == CHANNEL_MAIN else channel):
                return d.get("conv_key") or "", m["id"]
            t = m.get("tgm") or {}
            if m.get("role") == "user" and t.get("bot") == channel and t.get("mid") == int(reply_tg_mid):
                return d.get("conv_key") or "", m["id"]
    return "", ""


async def capture(uid: int, *, channel: str, text: str = "",
                  photo_url: str = "", caption: str = "", tg_mid: int = 0,
                  reply_tg_mid: int = 0, lang: str = "", voice: dict | None = None) -> tuple[str, dict]:
    """Сохранить входящее клиента. Возвращает (ключ переписки, сообщение).

    Запись — общая на все входы (support_core): сообщение получает имя и номер,
    переписка — «ждёт ответа», канал ответа меняется той же операцией.
    tg_mid — номер сообщения в чате с ботом: по нему находим реплику, когда
    клиент правит её в телеграме. reply_tg_mid — на какое сообщение бота он
    ответил. voice — принятое голосовое (support_voice.accept).
    В сообщении first_in_wait: с него ли началось ожидание ответа или клиент
    перешёл писать в другой чат — только тогда ему пишут «получили: ответим
    здесь»; на каждое письмо подряд подтверждение не шлём."""
    import support_core
    key = conv_key(uid)
    ts = datetime.now(timezone.utc).isoformat()
    if voice:
        msg = {"role": "user", "type": "voice", "ts": ts, "via": channel,
               "transcript_status": "off", **voice}
    elif photo_url:
        msg = {"role": "user", "type": "photo", "url": photo_url,
               "caption": caption or "", "ts": ts, "via": channel}
    else:
        msg = {"role": "user", "type": "text",
               "text": text or caption or "(файл)", "ts": ts, "via": channel}
    if tg_mid:
        msg["tgm"] = {"bot": channel, "mid": int(tg_mid)}
    first = True
    try:
        quote = ""
        if reply_tg_mid:
            k, quote = await _replied_to(uid, channel, reply_tg_mid)
            key = k or key
        was = support_core.state_of(await support_core.thread_doc(key), key).get("channel") or ""
        res = await support_core.append(key, msg, channel=channel, lang=lang, reply_to_id=quote)
        first = res.state.get("waiting_start_seq") == res.msg.get("seq") or was != channel
        msg = dict(res.msg)
    except support_core.Unavailable:
        # Базы нет — обращение всё равно уходит операторам в телеграм: бот для
        # клиента остаётся живым каналом, даже когда панель его не видит.
        print("⚠️ support: база недоступна, обращение не записано")
    msg["first_in_wait"] = first
    return key, msg


async def edited(uid: int, *, channel: str, tg_mid: int, text: str) -> dict | None:
    """Клиент исправил в телеграме сообщение, которое уже лежит в переписке.

    Находим его по точному совпадению бота и номера сообщения. Не нашли, текст
    тот же или правка невозможна — ничего не делаем: новое обращение из правки
    не рождается. Возвращает исправленное сообщение или None."""
    import support_core as sc
    body = (text or "").strip()
    if not body or not tg_mid:
        return None
    try:
        for doc in await sc.client_docs(uid):
            key = doc.get("conv_key") or ""
            for m in sc.messages_of(doc):
                t = m.get("tgm") or {}
                if m.get("role") != "user" or t.get("bot") != channel or t.get("mid") != int(tg_mid):
                    continue
                if m["type"] == "voice" or \
                        body == str(m.get("caption" if m["type"] == "photo" else "text") or "").strip():
                    return None
                got, _st = await sc.edit(key, m["id"], principal=sc.client_principal(uid),
                                         text=body, expected_version=m["version"], limit=4096)
                return {**got, "conv_key": key} if got["version"] > m["version"] else None
    except sc.SupportError as e:
        print(f"⚠️ support: правка из телеграма не принята ({e.code})")
    return None


async def _tg(token: str, method: str, payload: dict) -> dict:
    if not token:
        return {}
    url = f"https://api.telegram.org/bot{token}/{method}"
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(url, json=payload) as r:
                return await r.json()
    except Exception as e:
        print(f"⚠️ tg {method} failed: {e}")
        return {}


async def send_as_support(uid: int, text: str) -> dict:
    return await _tg(_support_token(), "sendMessage", {"chat_id": uid, "text": text})


async def send_as_main(uid: int, text: str) -> dict:
    return await _tg(_main_token(), "sendMessage", {"chat_id": uid, "text": text})


async def notify_operators(uid: int, user_doc: dict | None, text: str,
                           channel: str, key: str):
    """Разослать обращение операторам так же, как это делает приложение, и
    запомнить связку сообщение→клиент: ответ реплаем в телеграме должен
    работать и после перезапуска ботов."""
    u = user_doc or {}
    # Номера телеграма в сообщении нет: клиента называем по имени и нику.
    name = (u.get("first_name") or u.get("name") or "Клиент").strip() or "Клиент"
    uname = str(u.get("username") or "").strip().lstrip("@")
    uname = "" if uname in ("—", "-", "None") else uname
    st = status_line(u)
    header = (f"{_CHANNEL_LABEL.get(channel, '🤖 Бот')}\n"
              f"👤 {name}" + (f" (@{uname})" if uname else "") + "\n"
              + (f"{st}\n" if st else "")
              + f"\n💬 {text}")
    for op_id in _operator_ids():
        r = await _tg(_support_token(), "sendMessage",
                      {"chat_id": op_id, "text": header})
        mid = (r.get("result") or {}).get("message_id")
        if mid:
            try:
                await db.save_support_map_entry(str(mid), {
                    "user_id": uid, "conv_key": key,
                    "order_id": "", "channel": channel,
                })
            except Exception as e:
                print(f"⚠️ DB map save failed: {e}")
