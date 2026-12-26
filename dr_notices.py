"""Турнир Delivery Run → сообщения клиенту в бот AMBAR: его обогнали, попытки кончились, друг открыл
приложение.

Кому и когда писать, решает сервер турнира (cup.mjs, notices): он знает таблицу, попытки и то, что
человек уже видел сам. Здесь — язык, текст, кнопка и отправка. Тексты — те, что владелец одобрил
26 дек 2026 («Да, делай»); тем же решением +5 попыток за каждого нового человека, который пришёл в
бот по ссылке клиента и открыл приложение (db.friends_opened)."""
from __future__ import annotations

import asyncio
from html import escape
import logging
import os
import re
import time
from urllib.parse import quote

import aiohttp

import db

LOG = logging.getLogger("dr.notices")
RUNS_PER_FRIEND = 5
KINDS = ("passed", "spent", "friends")
BOT = os.getenv("BOT_USERNAME", "").strip().lstrip("@") or "AmBarDelivery_bot"      # как shareInvite() на странице
CUP_LINK = f"https://t.me/{BOT}?startapp=cup"                                       # страница откроет турнир сама
SHARE = {"ru": "Гоняю в AMBAR за бутылку Dom Pérignon 🍾 Обгонишь меня?",
         "en": "I'm racing for a bottle of Dom Pérignon on AMBAR 🍾 Think you can beat me?"}
# Сервер турнира ждёт ответа 25 секунд: сколько успели за BUDGET — столько и отправили, остальное он
# пришлёт снова через полминуты.
BUDGET, TIMEOUT = 18, aiohttp.ClientTimeout(total=6, connect=3)


def _ru(n: int, one: str, few: str, many: str) -> str:
    n %= 100
    return many if 10 < n < 20 else one if n % 10 == 1 else few if 2 <= n % 10 <= 4 else many


def _th(n: int) -> str:
    return f"{n:,}" + ("th" if 10 < n % 100 < 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))


def _num(n: int, ru: bool) -> str:
    return f"{n:,}".replace(",", "\u00a0") if ru else f"{n:,}"


def _check(item) -> None:
    """Чужое или кривое сообщение не отправляем: ошибка — и сервер турнира пришлёт его снова."""
    def whole(name, least=0):
        v = item.get(name)
        return type(v) is int and least <= v < 2**53
    ok = (isinstance(item, dict) and item.get("kind") in KINDS
          and isinstance(item.get("account"), str) and re.fullmatch(r"[1-9][0-9]{0,15}", item["account"])
          and isinstance(item.get("key"), str) and re.fullmatch(r"[a-z]+:[0-9]{1,16}", item["key"])
          and isinstance(item.get("last"), bool) and whole("remaining"))
    if ok and item["kind"] == "passed":
        nick = item.get("nick")
        ok = (all(whole(k, 1) for k in ("place", "was", "count", "score")) and whole("gap")
              and (nick is None or isinstance(nick, str) and 0 < len(nick) <= 64))
    elif ok and item["kind"] == "friends":
        ok = whole("added", 1)
    if not ok:
        raise ValueError("Invalid notice")


def message(item: dict, lang: str) -> tuple[str, str, str]:
    """(текст в разметке HTML, надпись на кнопке, куда она ведёт)."""
    ru, left = lang == "ru", item["remaining"]
    share = (f"https://t.me/share/url?url={quote(f'https://t.me/{BOT}?start=ref_' + item['account'], safe='')}"
             f"&text={quote(SHARE['ru' if ru else 'en'], safe='')}")
    invite = ("Пригласить друга" if ru else "Invite a friend", share)
    ask = (f"Пригласите друга: он откроет приложение, а вы получите +{RUNS_PER_FRIEND} попыток." if ru else
           f"Invite a friend: once they open the app, you get +{RUNS_PER_FRIEND} runs.")
    if item["kind"] == "friends":
        added = item["added"]
        one = added <= RUNS_PER_FRIEND
        title = f"🎉 +{added} {_ru(added, 'попытка', 'попытки', 'попыток')}" if ru else f"🎉 +{added} runs"
        who = (("Друг открыл" if one else "Друзья открыли") + " AMBAR по вашему приглашению." if ru else
               ("Your friend" if one else "Your friends") + " opened AMBAR with your invite.")
        now = (f"Теперь у вас {left} {_ru(left, 'попытка', 'попытки', 'попыток')}." if ru else
               f"You now have {left} run{'' if left == 1 else 's'}.")
        lines, button = [f"{who} {now}"], ("В турнир" if ru else "Play", CUP_LINK)
    elif item["kind"] == "spent":
        title = "🏁 Попытки на сегодня закончились" if ru else "🏁 No runs left today"
        if item["last"]:
            when = "Турнир закрывается сегодня в 12:00." if ru else "The cup closes today at 12:00."
        else:
            when = ("Новые 10 будут в 00:00 по Дубаю. Не хотите ждать?" if ru else
                    "10 new ones at midnight, Dubai time. Can't wait?")
        lines, button = [f"{when} {ask} " + ("И так за каждого друга." if ru else "Same for every friend.")], invite
    else:
        place, count = item["place"], item["count"]
        if item["was"] <= 3 < place:
            title = "🎁 Вы больше не в призовой тройке" if ru else "🎁 You're out of the top three"
        elif item["was"] == 1:
            title = "🍾 Дон Периньон ускользает" if ru else "🍾 Dom Pérignon is slipping away"
        else:
            title = "🏍 Вас обогнали" if ru else "🏍 You've been overtaken"
        score, gap = _num(item["score"], ru), _num(item["gap"], ru)
        nick = item.get("nick")
        if count > 1:
            what = (f"Вас {_ru(count, 'обошёл', 'обошли', 'обошли')} {count} {_ru(count, 'игрок', 'игрока', 'игроков')}." if ru else
                    f"{count} players passed you.")
        elif ru:
            what = (f"{'Игрок ' + escape(nick) if nick else 'Другой игрок'} набрал {score} "
                    f"{_ru(item['score'], 'очко', 'очка', 'очков')} и обошёл вас на {gap}.")
        else:
            what = f"{escape(nick) if nick else 'Another player'} scored {score} and beat you by {gap}."
        lines = [f"{what} " + (f"Вы теперь на {place}-м месте." if ru else f"You're now {_th(place)}.")]
        if left:
            lines.append(f"Попыток на сегодня: {left}." if ru else f"Runs left today: {left}.")
            button = ("Вернуть место" if ru else "Take it back", CUP_LINK)
        else:
            lines.append(("Попытки на сегодня закончились. " if ru else "You're out of runs for today. ") + ask)
            button = invite
    return "\n".join([f"<b>{title}</b>", *lines]), *button


async def _claim(uid: int, kind: str, key: str) -> bool:
    """Занять новость до отправки: ответ серверу турнира мог потеряться, и он пришлёт её ещё раз.
    Нет — она уже уходила."""
    r = await db._db_or_none().users.update_one({"telegram_id": uid, f"dr_told.{kind}": {"$ne": key}},
                                                {"$set": {f"dr_told.{kind}": key}})
    return r.modified_count == 1


async def _send(sess, payload: dict) -> str:
    """ok — ушло, gone — писать некому, later — точно не ушло, повторить; lost — ответа нет, могло уйти."""
    from broadcast_routes import FAIL_PERMANENT, _fail_reason
    try:
        async with sess.post(f"https://api.telegram.org/bot{os.getenv('BOT_TOKEN', '')}/sendMessage", json=payload) as r:
            res = await r.json(content_type=None)
    except (aiohttp.ClientConnectorError, aiohttp.ServerTimeoutError):
        return "later"
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
        return "lost"
    if not isinstance(res, dict):
        return "lost"
    if res.get("ok"):
        return "ok"
    why = _fail_reason(res)
    if why == "flood" or int(res.get("error_code") or 0) >= 500:
        return "later"
    if why not in FAIL_PERMANENT:
        LOG.warning("сообщение турнира не принято: %s", str(res.get("description") or "")[:120])
    return "gone"


async def deliver(items) -> list[bool]:
    """Ответ — по одному на сообщение: да — больше не присылать, нет — прислать позже."""
    from broadcast_routes import _bucket
    if not isinstance(items, list) or not 0 < len(items) <= 50:
        raise ValueError("Invalid notices")
    for item in items:
        _check(item)
    if db._db_or_none() is None:
        raise RuntimeError("User store unavailable")
    # Ночью по Дубаю (01:00–10:00) — без звука: друг может открыть приложение и в четыре утра.
    silent = 1 <= (time.time() + 4 * 3600) % 86400 // 3600 < 10
    till, wait, done, total = time.monotonic() + BUDGET, False, [], {}
    async with aiohttp.ClientSession(timeout=TIMEOUT) as sess:
        for item in items:
            uid, kind, key = int(item["account"]), item["kind"], item["key"]
            if wait or time.monotonic() > till:
                done.append(False)
                continue
            user = await db.get_user(uid)
            if not user or await db.is_banned(uid) or not await _claim(uid, kind, key):
                done.append(True)
                continue
            text, label, url = message(item, _bucket(user))
            how = await _send(sess, {"chat_id": uid, "text": text, "parse_mode": "HTML", "disable_notification": silent,
                                     "reply_markup": {"inline_keyboard": [[{"text": label, "url": url}]]}})
            if how == "later":
                wait = True
                await db._db_or_none().users.update_one({"telegram_id": uid, f"dr_told.{kind}": key},
                                                        {"$unset": {f"dr_told.{kind}": ""}})
            total[how] = total.get(how, 0) + 1
            done.append(how != "later")
    if total:
        LOG.info("[турнир] сообщения игрокам: %s", ", ".join(f"{k} {n}" for k, n in sorted(total.items())))
    return done
