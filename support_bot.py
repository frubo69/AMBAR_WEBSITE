import os, uuid
from pathlib import Path
import aiohttp as _aiohttp

from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from config import BOT_TOKEN, ADMIN_IDS
import db
import support_inbox

# Main customer bot token (for sending notifications to users)
MAIN_BOT_TOKEN = os.getenv("BOT_TOKEN", "")

# map: forwarded_message_id -> user_id (in-memory, for direct bot users)
MESSAGE_MAP = {}
# dedup: set of already-processed update_ids
_SEEN_UPDATES: set = set()

async def _notify_user(user_id: int, text: str):
    """Send notification to user via main AMBAR bot."""
    if not MAIN_BOT_TOKEN:
        return
    url = f"https://api.telegram.org/bot{MAIN_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": user_id, "text": text, "parse_mode": "Markdown"}
    try:
        async with _aiohttp.ClientSession() as session:
            async with session.post(url, json=payload) as resp:
                r = await resp.json()
                if not r.get("ok"):
                    print(f"⚠️ Notification failed: {r}")
    except Exception as e:
        print(f"⚠️ Notification error: {e}")

def t(user, en, ru):
    """Return RU if user language is Russian, else EN"""
    if user.language_code and user.language_code.startswith("ru"):
        return ru
    return en


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

def format_user_info(user):
    name = user.first_name or ""
    if user.last_name:
        name += f" {user.last_name}"

    username = f"@{user.username}" if user.username else "—"
    lang = user.language_code or "—"

    # Без Markdown намеренно: имя клиента приходит от него самого, и одна
    # звёздочка или подчёркивание в нём роняли отправку целиком — вместе с
    # пересылкой сообщения и связкой «ответ → переписка».
    # Номера телеграма в карточке нет: клиента называем по имени и нику.
    return (
        "👤 New support message\n\n"
        f"Name: {name}\n"
        f"Username: {username}\n"
        f"Language: {lang}\n\n"
        "👇 Message below 👇"
    )


def _lang(user) -> str:
    return "ru" if (getattr(user, "language_code", None) or "").startswith("ru") else "en"


def _staff(user) -> dict:
    """Кто отвечает из телеграма → {id, name} для переписки. Тот же человек в
    панели выбран по имени, поэтому сначала ищем имя оператора по аккаунту:
    иначе его обращения в панели не были бы «Моими»."""
    import support_core as sc
    name = ""
    try:
        import config_staff
        name = config_staff.operator_by_tg(user.id) or ""
    except Exception as e:
        print(f"⚠️ staff lookup failed: {e}")
    if name:
        return {"id": sc.staff_sid(name=name), "name": name}
    shown = ("@" + user.username) if user.username else (user.first_name or "Оператор")
    return {"id": sc.staff_sid(tg_id=user.id), "name": shown}


async def _voice_of(msg):
    """Голосовое из телеграма → запись для переписки, чтобы его можно было
    слушать в панели. Длиннее минуты или не принято — None: останется строка."""
    try:
        import support_voice
        if not msg.voice or not support_voice.available() \
                or (msg.voice.file_size or 0) > support_voice.MAX_BYTES:
            return None
        f = await msg.voice.get_file()
        return await support_voice.accept(bytes(await f.download_as_bytearray()))
    except Exception as e:
        print(f"⚠️ voice not accepted: {type(e).__name__}")
        return None


# -------------------------
# /start command
# -------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    if is_admin(user.id):
        await update.message.reply_text(
            "👋 You are set as support admin.\n"
            "Reply to forwarded messages to answer users."
        )
        return

    await update.message.reply_text(
        t(
            user,
            "👋 Hi!\n\nThis is our support chat.\n"
            "Send any message, photo or file and we'll reply here.",
            "👋 Привет!\n\nЭто чат поддержки.\n"
            "Отправь сообщение, фото или файл — мы ответим здесь."
        )
    )



# -------------------------
# USER → SUPPORT
# -------------------------
async def handle_user_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Правка уже отправленного сообщения — не новое обращение: исправляем ту же
    # реплику в переписке и больше ничего не делаем.
    if update.edited_message is not None:
        return await _user_edited(update, context)
    msg = update.message
    user = update.effective_user
    if msg is None or user is None:
        return

    # Ignore admins here
    if is_admin(user.id):
        return

    # Dedup — skip if we've already processed this update
    if update.update_id in _SEEN_UPDATES:
        return
    _SEEN_UPDATES.add(update.update_id)
    if len(_SEEN_UPDATES) > 10000:
        _SEEN_UPDATES.clear()

    # Пишем в ту же переписку, что и приложение: панель оператора читает
    # support_messages, и без этой записи письмо в бот для неё не существует —
    # оно жило только пересылкой в чате админов.
    conv_key = support_inbox.conv_key(user.id)
    first = True
    reply_mid = msg.reply_to_message.message_id if msg.reply_to_message else 0
    common = dict(channel=support_inbox.CHANNEL_SUPPORT, tg_mid=msg.message_id,
                  reply_tg_mid=reply_mid, lang=_lang(user))
    try:
        if msg.photo:
            f = await msg.photo[-1].get_file()
            upload_dir = Path(__file__).parent / "uploads" / "support"
            upload_dir.mkdir(parents=True, exist_ok=True)
            fname = f"{uuid.uuid4().hex[:12]}.jpg"
            await f.download_to_drive(str(upload_dir / fname))
            conv_key, saved = await support_inbox.capture(
                user.id, photo_url=f"/uploads/support/{fname}",
                caption=(msg.caption or "")[:1000], **common)
        else:
            voice = await _voice_of(msg)
            conv_key, saved = await support_inbox.capture(
                user.id, voice=voice,
                text=(msg.text or msg.caption or ("(голосовое сообщение)" if msg.voice else "(файл)"))[:3000],
                **common)
        first = bool(saved.get("first_in_wait", True))
    except Exception as e:
        print(f"⚠️ Failed to save user message to DB: {e}")

    # «Получили» — один раз на вопрос: пока ответа нет, следующие сообщения
    # клиента подтверждением не сопровождаем.
    if first:
        try:
            await msg.reply_text(t(user, "We got your message. We’ll reply here.",
                                   "Получили сообщение. Ответим здесь."))
        except Exception as e:
            print(f"⚠️ ack failed: {e}")

    # Check ban status for this user
    ban_notice = ""
    try:
        user_doc = await db.get_user(user.id)
        if user_doc and user_doc.get("is_banned"):
            banned_at = (user_doc.get("banned_at") or "")[:10]
            ban_reason = user_doc.get("ban_reason") or "—"
            ban_notice = (
                f"\n\n🔴 ПОЛЬЗОВАТЕЛЬ ЗАБЛОКИРОВАН"
                f"\nДата: {banned_at}"
                f"\nПричина: {ban_reason}"
            )
    except Exception as e:
        print(f"⚠️ Ban check failed: {e}")

    # Forward to admins with user info
    for admin_id in ADMIN_IDS:
        try:
            # Send user info first (with ban notice if applicable)
            info_msg = await context.bot.send_message(
                chat_id=admin_id, text=format_user_info(user) + ban_notice)

            # Forward actual user message
            try:
                forwarded = await msg.forward(chat_id=admin_id)
            except Exception as e:
                # Пересылку может запрещать приватность клиента. Копия доходит
                # всегда, а без неё оператор видел карточку без самого вопроса.
                print(f"⚠️ Forward blocked, copying instead: {e}")
                forwarded = await msg.copy(chat_id=admin_id)

            # Map forwarded message to user
            MESSAGE_MAP[forwarded.message_id] = user.id
            MESSAGE_MAP[info_msg.message_id] = user.id
            # Дублируем связку в базу: MESSAGE_MAP умирает вместе с процессом,
            # и после рестарта ответы оператора уходили в никуда.
            # Карточку клиента привязываем наравне с сообщением: оператор
            # отвечает на ту из двух, что попалась под палец, — а ответ на
            # карточку раньше не находил переписку и пропадал молча.
            for mid in (forwarded.message_id, info_msg.message_id):
                try:
                    await db.save_support_map_entry(str(mid), {
                        "user_id": user.id, "conv_key": conv_key,
                        "order_id": "", "channel": "bot",
                    })
                except Exception as e:
                    print(f"⚠️ DB map save failed: {e}")

        except Exception as e:
            print(f"⚠️ Could not forward to admin {admin_id}: {e}")

    # Complaint keyword detection
    if msg.text:
        try:
            import re as _re
            from api_server import _COMPLAINT_KEYWORDS
            from owner_routes import notify_owners
            text_lower = msg.text.lower()
            matched = [kw for kw in _COMPLAINT_KEYWORDS
                       if _re.search(r'\b' + _re.escape(kw), text_lower)]
            if matched:
                uname = user.username or "—"
                full_name = f"{user.first_name or ''} {user.last_name or ''}".strip()
                highlighted = msg.text[:200]
                for kw in matched:
                    highlighted = _re.sub(
                        r'\b(' + _re.escape(kw) + r'\w*)',
                        r"⟨ *\1* ⟩",
                        highlighted,
                        flags=_re.IGNORECASE,
                    )
                await notify_owners("support.complaint",
                    f"‼️ *Жалоба — ключевые слова*\n"
                    f"Клиент: {full_name} (@{uname})\n"
                    f"Канал: Telegram бот\n\n"
                    f"\"{highlighted}\"",
                    parse_mode="Markdown")
        except Exception as e:
            print(f"⚠️ Complaint detection failed: {e}")


# -------------------------
# ADMIN → USER (reply)
# -------------------------
async def _user_edited(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Клиент исправил своё сообщение в чате бота."""
    msg = update.edited_message
    user = update.effective_user
    if msg is None or user is None or is_admin(user.id):
        return
    body = msg.text or msg.caption or ""
    try:
        got = await support_inbox.edited(user.id, channel=support_inbox.CHANNEL_SUPPORT,
                                         tg_mid=msg.message_id, text=body)
    except Exception as e:
        print(f"⚠️ edit not saved: {e}")
        return
    if not got:
        return
    # Операторам — новая версия ответом на прежнюю, чтобы в их чате не осталась
    # только старая.
    for admin_id in ADMIN_IDS:
        try:
            await context.bot.send_message(chat_id=admin_id,
                                           text=f"✏️ Клиент изменил сообщение\n\n💬 {body[:3500]}")
        except Exception as e:
            print(f"⚠️ edit notice failed: {e}")


async def _admin_edited(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Оператор исправил свой ответ в телеграме — исправляем его в переписке и
    копию у клиента. Чужое, неизвестное и уже изменённое не трогаем."""
    import support_core as sc
    import support_tg
    msg = update.edited_message
    try:
        info = await db.get_support_map_entry(str(msg.reply_to_message.message_id))
    except Exception as e:
        print(f"⚠️ DB lookup failed: {e}")
        return
    key = (info or {}).get("conv_key")
    if not key:
        return
    me = _staff(msg.from_user)
    body = (msg.text or msg.caption or "").strip()
    try:
        for m in sc.messages_of(await sc.thread_doc(key)):
            t_ = m.get("tgm") or {}
            if m.get("role") != "operator" or t_.get("chat") != msg.from_user.id \
                    or t_.get("mid") != msg.message_id:
                continue
            got, _st = await sc.edit(key, m["id"], principal=sc.staff_principal(me["id"]),
                                     staff_id=me["id"], text=body, expected_version=m["version"],
                                     limit=4096)
            if got["version"] > m["version"] and await support_tg.sync_edit(key, m["id"]) is False:
                await msg.reply_text("⚠️ Правка сохранена, но у клиента в Telegram осталась прежняя версия.")
            return
    except sc.SupportError as e:
        why = {"not_assignee": "обращение ведёт другой сотрудник",
               "not_author": "это не ваше сообщение"}.get(e.code, "переписка изменилась")
        try:
            await msg.reply_text(f"⚠️ Правка не принята: {why}.")
        except Exception as ee:
            print(f"⚠️ edit refusal notice failed: {ee}")
    except Exception as e:
        print(f"⚠️ admin edit failed: {e}")


async def handle_admin_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message or update.edited_message
    if msg is None or msg.from_user is None:
        return

    if not is_admin(msg.from_user.id):
        return

    if not msg.reply_to_message:
        return

    if update.edited_message is not None:
        return await _admin_edited(update, context)

    replied_id = msg.reply_to_message.message_id

    # База — первая: в ней лежат и переписки из приложения, и прямые письма в
    # бот. Память оставляем запасным вариантом для старых пересылок.
    conv_info = None
    try:
        conv_info = await db.get_support_map_entry(str(replied_id))
    except Exception as e:
        print(f"⚠️ DB lookup failed: {e}")
    user_id = (conv_info or {}).get("user_id") or MESSAGE_MAP.get(replied_id)

    if not user_id:
        # Ответ на сообщение, которое ни с кем не связано. Если отвечали боту,
        # значит целились в клиента и промахнулись — молчать нельзя: оператор
        # уверен, что ответил.
        try:
            to = msg.reply_to_message.from_user
            if to and to.id == context.bot.id:
                await msg.reply_text(
                    "⚠️ Не понял, кому этот ответ: переписка старше перезапуска "
                    "бота или сообщение уже не связано с клиентом.\n"
                    "Ответьте на свежую карточку клиента — или напишите ему из "
                    "панели оператора.")
        except Exception as e:
            print(f"⚠️ orphan reply notice failed: {e}")
        return

    # Известная переписка — сохраняем ответ в базу, чтобы он был в истории
    if conv_info and conv_info.get("conv_key"):
        import support_core as sc
        import support_tg
        conv_key = conv_info["conv_key"]
        me = _staff(msg.from_user)
        saved = None
        # Чем отвечаем: текст и фото клиенту шлёт сама поддержка, без пересылки
        # сообщения оператора — в пересылке были бы его имя и аккаунт.
        plain = bool(msg.photo or msg.text) and not (msg.document or msg.video or msg.voice
                                                     or msg.sticker or msg.audio or msg.video_note)
        try:
            new = {"role": "operator", "by": me["name"],
                   "tgm": {"chat": msg.from_user.id, "mid": msg.message_id}}
            if msg.photo:
                photo = msg.photo[-1]
                file = await photo.get_file()
                upload_dir = Path(__file__).parent / "uploads" / "support"
                upload_dir.mkdir(parents=True, exist_ok=True)
                fname = f"{uuid.uuid4().hex[:12]}.jpg"
                fpath = upload_dir / fname
                await file.download_to_drive(str(fpath))
                new.update(type="photo", url=f"/uploads/support/{fname}",
                           caption=(msg.caption or "")[:1000])
            else:
                new.update(type="text", text=(msg.text or msg.caption or "(media)")[:3000])
            res = await sc.append(conv_key, new, author=sc.staff_principal(me["id"]), claim=me)
            saved = res.msg
            # Save fwd_id mapping so users can reply to operator messages
            await db.save_support_fwd_id(conv_key, saved["ts"], msg.from_user.id, msg.message_id)
        except Exception as e:
            print(f"⚠️ Failed to save operator reply to DB: {e}")

        order_id = conv_info.get("order_id", "")
        ok = True
        try:
            if saved and plain:
                # Туда, где клиент писал последним; исход записывается у ответа,
                # и из панели его можно отправить повторно.
                tg = await support_tg.deliver(conv_key, saved["id"])
                ok = bool(tg) and (tg.get("state") == "accepted" or not tg.get("must"))
            else:
                # Файл, видео, стикер — как было: в бот поддержки уходит копия без
                # подписи отправителя, в основной бот — строка о файле, клиенту
                # из приложения — напоминание открыть его.
                ch = conv_info.get("channel") or ""
                if ch == support_inbox.CHANNEL_SUPPORT:
                    copied = await msg.copy(chat_id=user_id)
                    if saved:
                        await support_tg.delivered(conv_key, saved["id"], ok=True, channel="bot",
                                                   tg_mid=getattr(copied, "message_id", None))
                elif ch == support_inbox.CHANNEL_MAIN:
                    r = await support_inbox.send_as_main(
                        user_id, "💬 Поддержка прислала файл — откройте чат @ambar_support_bot")
                    ok = bool((r or {}).get("ok"))
                    if saved:
                        await support_tg.delivered(conv_key, saved["id"], ok=ok, channel="mainbot",
                                                   tg_mid=((r or {}).get("result") or {}).get("message_id"))
                else:
                    await _notify_user(user_id, "💬 *Новое сообщение от поддержки*"
                                       + (f" по заказу #{order_id}" if order_id and order_id != "general" else "")
                                       + "\n\nОткройте приложение, чтобы прочитать ответ.")
        except Exception as e:
            ok = False
            print(f"⚠️ Could not send reply to user: {type(e).__name__}: {e}")
            if saved:
                try:
                    await support_tg.delivered(conv_key, saved["id"], ok=False, channel="bot")
                except Exception as ee:
                    print(f"⚠️ delivery state not saved: {ee}")
        if not ok:
            try:
                await msg.reply_text("⚠️ Клиенту не доставлено. Ответ сохранён в переписке — "
                                     "повторите отправку из панели оператора.")
            except Exception as e:
                print(f"⚠️ failure notice failed: {e}")
        await _notify_owners_replied(msg, user_id, order_id, conv_key=conv_key)
        return

    # Direct bot conversation — send reply to user DM
    try:
        await msg.copy(chat_id=user_id)
    except Exception as e:
        print(f"⚠️ Could not send reply to user: {type(e).__name__}: {e}")
        return
    await _notify_owners_replied(msg, user_id, "", conv_key=None)


async def _notify_owners_replied(msg, user_id: int, order_id: str, conv_key: str | None):
    """Owner alert (support.replied toggle): an operator answered a client —
    include WHO replied and the reply text so ambar star sees what was said."""
    try:
        from owner_routes import notify_owners
        u = (await db.get_user(user_id)) or {}
        cname = u.get("first_name") or u.get("name") or "Клиент"
        cuser = u.get("username") or "—"
        op = msg.from_user
        opn = ("@" + op.username) if (op and op.username) else ((op.first_name if op else "") or "оператор")
        reply_txt = (msg.text or msg.caption or ("📷 фото" if msg.photo else "(медиа)"))[:150]
        ctx = f"заказ #{order_id}" if order_id and order_id != "general" else (
            "общий вопрос" if conv_key else "Telegram бот")
        meta = {"conv_key": conv_key,
                "order_id": order_id if order_id and order_id != "general" else ""} if conv_key else None
        await notify_owners(
            "support.replied",
            f"🎧 *Оператор ответил в поддержке*\n"
            f"Клиент: {cname} (@{cuser})\n"
            f"Контекст: {ctx}\n"
            f"Оператор: {opn}\n"
            f"_«{reply_txt}»_",
            meta=meta)
    except Exception as e:
        print(f"⚠️ support.replied notify failed: {e}")


async def post_init(app):
    await db.connect()

def main():
    app = ApplicationBuilder().token(BOT_TOKEN).post_init(post_init).build()

    app.add_handler(CommandHandler("start", start))

    # Ответы админов — в отдельной группе, и это важно. Телеграм отдаёт
    # сообщение только первому подошедшему хендлеру внутри группы. Пока оба
    # стояли рядом, любое сообщение клиента, отправленное реплаем — а так
    # отвечают почти все, — попадало в ветку админа, там отсеивалось по
    # is_admin и исчезало совсем: без подтверждения клиенту, без записи в
    # переписку и без пересылки оператору. Разные группы обрабатываются
    # независимо, поэтому теперь каждое сообщение доходит до своей ветки.
    app.add_handler(
        MessageHandler(filters.REPLY & filters.ALL, handle_admin_reply), group=-1
    )

    # user messages
    app.add_handler(
        MessageHandler(filters.ALL & ~filters.COMMAND, handle_user_message)
    )

    print("🤖 Support bot is running...")
    app.run_polling(drop_pending_updates=True, allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    import asyncio
    asyncio.set_event_loop(asyncio.new_event_loop())
    main()