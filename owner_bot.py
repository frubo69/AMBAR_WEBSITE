#!/usr/bin/env python3
"""
AMBAR Owner/Manager Bot — @ambar_manage_bot

Minimal Telegram bot whose entire job is to launch the owner dashboard
miniapp at https://owner.ambar-delivery.com/. Kept intentionally thin:
no business logic, no DB, no state. Anything beyond "open the panel"
lives in the miniapp itself.

Что здесь всё-таки есть, кроме кнопки
-------------------------------------
Одно решение — согласование списания. Списание приходит владельцу снимком с
двумя кнопками, и до его ответа товар со склада не вычитается. Отвечать на
вопрос надо там, где он задан: гонять человека в приложение ради двух кнопок
под фотографией, которую он и так видит, — лишний шаг в единственном месте,
где решение занимает секунду. Кнопку обрабатывает тот процесс, который держит
этот токен, то есть этот; поэтому здесь появились `db` и одна запись в неё.
Тексты у бота и у приложения общие — `writeoff_msg`.

И второе — вход в приложение STAR на айфоне. Телеграма внутри него нет, а
признать человека может только телеграм: приложение показывает код, бот
спрашивает хозяина аккаунта, какой код он видит (`app_login`). Все телефоны с
открытым входом — по команде /app, там же вход закрывают.

Access model
------------
- OWNER_IDS: hardcoded in config.py, always allowed.
- MANAGER_IDS: comma-separated env var AMBAR_MANAGER_IDS, same access.
- Anyone else: polite "access restricted" reply; no data leaked.

The same OWNER_IDS ∪ MANAGER_IDS gate is enforced server-side on every
/api/owner/* endpoint via require_owner (owner_auth.py). This bot's gate
is just UX — the API would reject unauthorized callers anyway.
"""
import os
import logging

from dotenv import load_dotenv
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    WebAppInfo,
    MenuButtonWebApp,
    MenuButtonDefault,
)
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

import app_login
import db
import writeoff_msg as wm

load_dotenv()

OWNER_BOT_TOKEN = os.getenv("AMBAR_OWNER_BOT_TOKEN", "")
OWNER_WEBAPP_URL = os.getenv(
    "OWNER_WEBAPP_URL", "https://owner.ambar-delivery.com/"
)
# OWNER_IDS hardcoded here as a small set for defense-in-depth; the real
# enforcement is server-side in require_owner. Keep in sync with config.py.
OWNER_IDS = {686932322, 982022772}
MANAGER_IDS = {
    int(x.strip())
    for x in os.getenv("AMBAR_MANAGER_IDS", "").split(",")
    if x.strip().isdigit()
}

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)   # адрес запроса содержит токен — в журнал ему нельзя
log = logging.getLogger("owner-bot")


def is_allowed(uid: int) -> bool:
    return uid in OWNER_IDS or uid in MANAGER_IDS


def launcher_keyboard() -> InlineKeyboardMarkup:
    """Inline button that opens the miniapp inside Telegram's WebView."""
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(
            "📊 Открыть панель",
            web_app=WebAppInfo(url=OWNER_WEBAPP_URL),
        )]]
    )


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Кнопку получает только тот, кто в списке.

    Раньше её отдавали всем: доступ всё равно проверяется и в приложении, и на
    каждом запросе к серверу, так что нажать было безопасно. Но безопасно ≠
    правильно. Посторонний, нажав кнопку, грузил приложение, получал семь
    отказов подряд и поднимал тревогу — а главное, узнавал, что за этим ботом
    что-то есть.

    Теперь чужому не отдаётся ничего, кроме двух слов. Ни названия панели, ни
    кнопки, ни намёка, что список доступа существует и в него можно попроситься.
    """
    uid = update.effective_user.id
    allowed = is_allowed(uid)
    log.info(
        "/start uid=%s @%s allowed=%s",
        uid, update.effective_user.username, allowed,
    )
    word = (context.args or [""])[0]
    if word.startswith("app_"):
        await _ask_app(update, uid, word[4:])
        return
    if not allowed:
        await _track(await update.message.reply_text("Нет доступа"))
        return
    await _track(await update.message.reply_text(
        "Панель владельца AMBAR",
        reply_markup=launcher_keyboard(),
    ))


# ── вход в приложение на айфоне ──────────────────────────────────────────────
APP_LATE = "Вход уже закрыт. Начните его в приложении ещё раз"


async def _may_app(uid: int) -> bool:
    """Кого пустит сама панель (owner_auth.require_owner): список из настроек и
    менеджеры, которых завели в приложении; закрыли доступ — нет."""
    if await db.is_manager_blocked(uid) or await db.is_access_blocked(uid):
        return False
    return is_allowed(uid) or await db.is_manager(uid)


async def _ask_app(update: Update, uid: int, lid: str):
    """Приложение прислало сюда за разрешением. Верный код не называем: ссылку мог
    прислать посторонний, а у того, кто сам не входит, кода перед глазами нет."""
    try:
        ok = await _may_app(uid)
        d = await app_login.asked(lid) if ok else None
    except Exception as e:                                  # noqa: BLE001
        log.error("вход в приложение: база недоступна: %s", type(e).__name__)
        await _track(await update.message.reply_text("База недоступна — попробуйте позже"))
        return
    if not ok:
        await _track(await update.message.reply_text("Нет доступа"))
        return
    if not d:
        await _track(await update.message.reply_text(APP_LATE))
        return
    codes = [InlineKeyboardButton(c, callback_data=f"app:go:{lid}:{c}") for c in d["codes"]]
    await _track(await update.message.reply_text(
        f"Вход в приложение STAR\n{d['label']}\n\nКакой код на экране телефона?\n"
        "Не входите сейчас сами — нажмите «Это не я»",
        reply_markup=InlineKeyboardMarkup([codes[i:i + 3] for i in range(0, len(codes), 3)] + [[
            InlineKeyboardButton("Это не я", callback_data=f"app:no:{lid}")]])))


def _app_off(dev: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("Закрыть доступ", callback_data=f"app:off:{dev}")]])


async def cmd_app(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Телефоны с открытым приложением STAR: владельцу — все, остальным — свои.
    Сообщение о входе через восемь часов стирается, а закрыть его надо и потом."""
    from datetime import datetime, timedelta, timezone
    uid = update.effective_user.id
    try:
        ok = await _may_app(uid)
        rows = await app_login.devices(None if uid in OWNER_IDS else uid) if ok else []
    except Exception as e:                                  # noqa: BLE001
        log.error("телефоны с приложением: база недоступна: %s", type(e).__name__)
        await _track(await update.message.reply_text("База недоступна — попробуйте позже"))
        return
    if not rows:
        await _track(await update.message.reply_text("Приложение STAR нигде не открыто" if ok else "Нет доступа"))
        return
    for d in rows[:20]:
        u = d.get("user") or {}
        name = " ".join(str(u.get(k) or "") for k in ("first_name", "last_name")).strip()
        was = datetime.fromtimestamp(float(d["seen"]), timezone(timedelta(hours=4)))
        await _track(await update.message.reply_text(
            f"{name}\n{d['label']} · был на связи {was:%d.%m} в {was:%H:%M}", reply_markup=_app_off(d["_id"])))


async def on_app(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ответ на вход и «Закрыть доступ». Доступ закрывает тот, чей это вход, или
    владелец; приложение теряет его в ближайшие секунды."""
    q = update.callback_query
    _, what, ident, code = ((q.data or "") + ":::").split(":")[:4]
    u = update.effective_user
    uid = u.id if u else 0
    try:
        if not await _may_app(uid):
            await q.answer("Нет доступа", show_alert=True)
            return
        await q.answer()
        if what == "off":
            if await app_login.close(ident, None if uid in OWNER_IDS else uid):
                log.info("вход в приложение STAR закрыт кнопкой")
            elif any(d["_id"] == ident for d in await app_login.devices()):
                return                                      # чужой вход: кнопка остаётся тому, чей он
            text, kb = "Доступ приложения закрыт", None
        else:
            user = {"id": uid, "first_name": u.first_name or "", "last_name": u.last_name or "",
                    "username": u.username or ""}
            d = await app_login.decide(ident, code or None, uid, {k: v for k, v in user.items() if v})
            if not d:
                text, kb = APP_LATE, None
            elif d["state"] == "ok":
                text, kb = f"Вход в приложение STAR открыт\n{d['label']}\n\nВсе телефоны — /app", _app_off(d["dev"])
            else:
                text, kb = "Вход отклонён" if not code or code == d["code"] else "Код не совпал. Вход отклонён", None
    except Exception as e:                                  # noqa: BLE001
        log.error("вход в приложение: база недоступна: %s", type(e).__name__)
        try:
            await q.answer("База недоступна — попробуйте позже", show_alert=True)
        except Exception:                                   # noqa: BLE001 — нажатию уже ответили
            pass
        return
    try:
        await q.edit_message_text(text, reply_markup=kb)
    except Exception as e:                                  # noqa: BLE001
        log.info("сообщение о входе не дописано: %s", str(e)[:80])


async def _track(msg):
    """Записать сообщение в реестр чата владельца.

    По этому реестру переписка стирается на 47-м часу и целиком — по тревоге
    (owner_sweep). Пишем и свои ответы, и входящие: в приватном чате телеграм
    разрешает боту удалять и те, и другие, но только если знаешь их номера."""
    try:
        if msg is not None:
            await db.owner_msg_add(msg.chat_id, msg.message_id, "bot")
    except Exception as e:
        log.debug("реестр: %s", e)


async def on_any_update(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Первым делом — запомнить входящее, что бы это ни было.

    Кроме геопозиции. Живая трансляция «пока не выключу» — это одно сообщение
    старшего, которое телеграм правит каждые несколько секунд. Попав в реестр,
    оно стиралось чистильщиком ровно через восемь часов, и вместе с ним
    телеграм гасил трансляцию: старший её не выключал, а владельцы через
    четверть часа получали «не виден». 7 сентября: последняя точка 20:05:08,
    чистка 20:05:26. Точка старшего — не переписка, ей в реестре не место;
    тревожный вайп её тоже не тронет, и это правильно: в ней нет ничего, кроме
    того, где он стоит."""
    msg = update.effective_message
    if msg is not None and getattr(msg, "location", None):
        return
    await _track(msg)


async def on_location(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Точка старшего: разовая или из трансляции, которую он включил в этом
    чате. Живые обновления приходят правкой того же сообщения. Владельцам
    геопозицию не считаем — только старшему: его смотрят из панели."""
    from datetime import datetime, timezone, timedelta
    msg = update.effective_message
    loc = getattr(msg, "location", None) if msg else None
    if not loc or not update.effective_user:
        return
    try:
        import config_staff as staff
        import geo_watch
        name = staff.senior_star_by_tg(update.effective_user.id)
    except Exception as e:
        log.warning("старший не определён: %s", e)
        return
    if not name:
        return
    now = datetime.now(timezone.utc)
    period = getattr(loc, "live_period", None)
    until = now + timedelta(seconds=int(period)) if period else None
    stop = bool(update.edited_message and not period)
    try:
        await db.driver_pos_set(geo_watch.SENIOR_PREFIX + name, geo_watch._biz_day(),
                                loc.latitude, loc.longitude, now, until=until,
                                stop_live=stop,
                                acc=getattr(loc, "horizontal_accuracy", None))
    except Exception as e:
        log.warning("точка старшего не записана: %s", e)
        return
    started = bool(update.message and period)
    if started or stop:
        try:
            await geo_watch.on_senior_stream(name, on=started, now=now)
        except Exception as e:
            log.warning("владельцам о трансляции старшего не ушло: %s", e)
    if update.message and not period:
        await _track(await update.message.reply_text("Точка принята."))


async def on_any_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Любое сообщение — снова кнопка. Чужому — те же два слова."""
    if not update.effective_user:
        return
    if not is_allowed(update.effective_user.id):
        await _track(await update.message.reply_text("Нет доступа"))
        return
    await _track(await update.message.reply_text(
        "Панель владельца AMBAR",
        reply_markup=launcher_keyboard(),
    ))


async def on_writeoff(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Решение по списанию — прямо под фотографией.

    Ответить телеграму надо в любом случае и первым делом: без answer у
    нажавшего крутится часик на кнопке, и он жмёт второй раз.

    Переход разрешён только из «ждёт» — это проверяет сама база. Поэтому два
    владельца, нажавшие одновременно, получат один результат, а второй увидит,
    кто решил до него, вместо молчаливой перезаписи чужого решения."""
    q = update.callback_query
    hit = wm.parse_cb(q.data if q else "")
    if not hit:
        return
    wid, ok = hit
    uid = update.effective_user.id if update.effective_user else 0
    if not is_allowed(uid):
        await q.answer("Нет доступа", show_alert=True)
        return
    # Отвечаем сразу и молча: иначе на кнопке крутится часик и по ней жмут
    # второй раз. Результат человек увидит там, где смотрит, — в самой подписи
    # под фотографией; всплывающее «Согласовано» до записи в базу было бы
    # обещанием, которое ещё не факт что сбудется.
    await q.answer()
    name = (update.effective_user.full_name or "").strip()[:60]
    if not ok:
        # Утерю не отклоняют (владелец, 22 окт 2026): списать на компанию
        # или удержать с виновного — второе только в STAR, там выбирают кого.
        try:
            cur = await db.writeoff_get(wid) or {}
        except Exception:                                   # noqa: BLE001
            cur = {}
        if str(cur.get("kind") or "") == "потеря" and cur.get("state") == "pending":
            await q.answer("Утерю не отклоняют: «Списать без виновного» здесь или «Удержать с виновного» в STAR",
                           show_alert=True)
            return
    try:
        doc = await db.writeoff_decide(wid, ok, uid, name)
    except Exception as e:
        log.error("списание %s: база недоступна: %s", wid, e)
        await q.answer("База недоступна — решите в панели", show_alert=True)
        return
    if not doc:
        # Уже решено — вторым нажатием ничего не меняем, но кнопки в этом чате
        # снимаем: висят они именно потому, что решал кто-то другой.
        cur = await db.writeoff_get(wid) or {}
        by = cur.get("decided_by_name") or "другой владелец"
        try:
            if str(cur.get("kind") or "") == "отмена":
                await q.edit_message_text(
                    text=wm.decided_caption(wm.cancel_text(cur), (cur.get("state") == "ok"),
                                            by, "отмена"),
                    parse_mode="HTML", reply_markup=None)
            else:
                await q.edit_message_caption(
                    caption=wm.decided_caption(q.message.caption_html or "",
                                               (cur.get("state") == "ok"), by),
                    parse_mode="HTML")
        except Exception:
            pass
        return
    if ok:
        # Запись несёт момент, когда бутылку разбили. Район за это время
        # пересчитали — склад её уже не вычтет, а камера ревизии могла успеть
        # её посчитать: снимок доводится, как и при согласовании из STAR
        # (stock_routes.writeoff_snapshot → snapshot_late): по номеру записи
        # снимок отдаёт бутылку, которую держал, пока списание ждало решения.
        try:
            import stock_routes as _sr
            await _sr.writeoff_snapshot(doc)
        except Exception as e:                              # noqa: BLE001
            log.warning("списание %s: снимок ревизии не доведён: %s", wid, e)
    await _writeoff_after(context, doc, ok, name, q)


async def _writeoff_after(context, doc: dict, ok: bool, by_name: str, q=None):
    """Снять кнопки у всех, кому вопрос задавали, и ответить водителю.

    Кнопка, которая больше ничего не делает, хуже отсутствующей: по ней жмут и
    получают отказ, не понимая, что вопрос давно закрыт. А водитель ждёт ответа
    — от него зависит, зачтён ему бой или эти бутылки спросят с него в
    пересчёте."""
    # Обычно сообщений столько, скольким владельцам вопрос задавали. Но если
    # их не записали (упала база в момент отправки), под руками всё равно есть
    # одно — то, по кнопке которого только что нажали. Оставить на нём живую
    # кнопку нельзя ни в каком случае.
    msgs = doc.get("msgs") or []
    if not msgs and q is not None and q.message:
        msgs = [{"chat_id": q.message.chat_id, "message_id": q.message.message_id}]
    kind = str(doc.get("kind") or "")
    cap = None
    for m in msgs:
        try:
            if kind == "отмена":
                # Вопрос по отмене после «На месте» уходил текстом, без снимка:
                # правится сам текст, кнопки снимаются тем же вызовом.
                await context.bot.edit_message_text(
                    chat_id=m["chat_id"], message_id=m["message_id"],
                    text=wm.decided_caption(wm.cancel_text(doc), ok, by_name, kind),
                    parse_mode="HTML", reply_markup=None)
                continue
            if cap is None:
                cur = await context.bot.edit_message_reply_markup(
                    chat_id=m["chat_id"], message_id=m["message_id"], reply_markup=None)
                cap = wm.decided_caption(cur.caption_html or "", ok, by_name)
                await context.bot.edit_message_caption(
                    chat_id=m["chat_id"], message_id=m["message_id"],
                    caption=cap, parse_mode="HTML")
            else:
                await context.bot.edit_message_caption(
                    chat_id=m["chat_id"], message_id=m["message_id"],
                    caption=cap, parse_mode="HTML")
        except Exception as e:
            log.info("кнопки у %s не сняты: %s", m.get("chat_id"), str(e)[:80])
    tid = None
    try:
        import config_staff as staff
        tid = staff.DRIVER_IDS.get((doc.get("by") or "").strip())
    except Exception as e:
        log.warning("список водителей не прочитан: %s", e)
    token = os.getenv("DRIVER_BOT_TOKEN", "")
    if tid and token:
        try:
            from telegram import Bot
            from datetime import datetime, timezone
            q = doc.get("qty") or 0
            q = int(q) if float(q) == int(q) else q
            sent = await Bot(token).send_message(
                tid, wm.driver_text(doc.get("name", ""), q,
                                    ok, doc.get("decided_note", ""), kind))
            # В реестр чата водителя: это сообщение шлёт STAR-бот, но приходит
            # оно в водительский чат — и скрытый режим водителя должен его
            # стирать. Без записи решение по списанию оставалось бы в чате.
            if sent:
                await db.drv_msg_add(int(tid), int(sent.message_id),
                                     datetime.now(timezone.utc))
        except Exception as e:
            log.warning("водителю не ушло: %s", e)


async def on_tetris(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Водитель просит снять режим тетриса: «Снять» или «Оставить» под сообщением."""
    import tetris_req
    q = update.callback_query
    await tetris_req.pressed(q, await _may_app(q.from_user.id))


async def on_geo_unlock(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Снять замок сторожа геопозиции — кнопкой под сообщением о нём.

    Ключ в кнопке одноразовый: второе нажатие, чьё бы оно ни было, замка не
    найдёт и только снимет кнопку. Кто открыл — записываем именем, как зовут в
    работе, и дописываем в то же сообщение: остальные владельцы видят, что
    вопрос закрыт и кем."""
    from datetime import datetime, timezone
    q = update.callback_query
    key = (q.data or "")[len("geo:un:"):] if q else ""
    uid = update.effective_user.id if update.effective_user else 0
    if not key:
        return
    if not is_allowed(uid):
        await q.answer("Нет доступа", show_alert=True)
        return
    await q.answer()
    who = "старший"
    try:
        import config_staff as staff
        who = staff.display_name(uid, update.effective_user.full_name or "")
    except Exception as e:
        log.warning("имя старшего не прочитано: %s", e)
    try:
        name = await db.geo_lock_clear(key, who, datetime.now(timezone.utc))
    except Exception as e:
        log.error("замок %s: база недоступна: %s", key, e)
        await q.answer("База недоступна — попробуйте позже", show_alert=True)
        return
    if not name:
        try:
            await q.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass
        return
    try:
        await q.edit_message_text((q.message.text or "") + f"\n\n✅ Доступ открыт — {who}",
                                  reply_markup=None)
    except Exception as e:
        log.info("сообщение о замке не дописано: %s", str(e)[:80])
    tid = None
    try:
        import config_staff as staff
        tid = staff.DRIVER_IDS.get(name)
    except Exception as e:
        log.warning("список водителей не прочитан: %s", e)
    token = os.getenv("DRIVER_BOT_TOKEN", "")
    if tid and token:
        try:
            from telegram import Bot
            import geo_watch as _gw
            link = await _gw.geo_bot_link()
            sent = await Bot(token).send_message(
                tid, "✅ Доступ в приложение открыт. Включите трансляцию геопозиции "
                     "в боте геопозиции" + (f" {link}" if link else "") + " и откройте смену.")
            # В реестр чата водителя: сообщение шлёт STAR-бот, а приходит оно
            # в водительский чат, и скрытый режим водителя должен его стирать.
            if sent:
                await db.drv_msg_add(int(tid), int(sent.message_id),
                                     datetime.now(timezone.utc))
        except Exception as e:
            log.warning("водителю не ушло: %s", e)
    log.info("замок снят: %s — %s", name, who)


async def post_init(application: Application):
    """Кнопка приложения — только у тех, кто в списке.

    Общая кнопка меню ставится сразу всем, кто откроет бота: телеграм показывает
    её ещё до первого сообщения. Поэтому общую снимаем, а каждому из своих
    ставим личную — телеграм умеет и так."""
    try:
        await db.connect()
        import config_staff as _staff, asyncio as _aio
        await _staff.sync(force=True)
        _aio.get_event_loop().create_task(_staff.roster_loop(30))
    except Exception as e:
        log.warning("база недоступна — согласование списаний работать не будет: %s", e)
    try:
        await application.bot.set_chat_menu_button(menu_button=MenuButtonDefault())
        log.info("общая кнопка меню снята — она видна посторонним")
    except Exception as e:
        log.warning("не удалось снять общую кнопку: %s", e)
    for uid in sorted(OWNER_IDS | MANAGER_IDS):
        try:
            await application.bot.set_chat_menu_button(
                chat_id=uid,
                menu_button=MenuButtonWebApp(
                    text="Панель",
                    web_app=WebAppInfo(url=OWNER_WEBAPP_URL),
                ),
            )
        except Exception as e:
            # Не открывал бота — телеграму некуда ставить. Появится при /start.
            log.info("кнопка для %s не поставлена: %s", uid, str(e)[:80])
    log.info("кнопка приложения выдана %s своим", len(OWNER_IDS | MANAGER_IDS))


def main():
    if not OWNER_BOT_TOKEN:
        raise RuntimeError(
            "AMBAR_OWNER_BOT_TOKEN is not set — add it to /opt/ambar/.env"
        )

    app = (
        Application.builder()
        .token(OWNER_BOT_TOKEN)
        .post_init(post_init)
        .build()
    )
    app.add_handler(MessageHandler(filters.ALL, on_any_update), group=-1)
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("app", cmd_app))
    app.add_handler(CallbackQueryHandler(on_writeoff, pattern=r"^wo:(ok|no):"))
    app.add_handler(CallbackQueryHandler(on_geo_unlock, pattern=r"^geo:un:"))
    app.add_handler(CallbackQueryHandler(on_tetris, pattern=r"^tet:"))
    app.add_handler(CallbackQueryHandler(on_app, pattern=r"^app:(go|no|off):[0-9a-f]+(:\d\d)?$"))
    # Геопозиция — раньше общего обработчика: иначе на каждую точку
    # трансляции прилетала бы кнопка панели.
    app.add_handler(MessageHandler(filters.LOCATION, on_location))
    app.add_handler(MessageHandler(filters.UpdateType.EDITED_MESSAGE & filters.LOCATION, on_location))
    app.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND, on_any_message))

    log.info("🔐 AMBAR Owner Bot starting — miniapp: %s", OWNER_WEBAPP_URL)
    log.info("   allowed owners: %s", sorted(OWNER_IDS))
    log.info("   allowed managers: %s", sorted(MANAGER_IDS) or "(none)")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
