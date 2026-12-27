"""Бывший водитель: что остаётся на его телефоне.

Владелец, 27 дек 2026: «когда они уезжают или мы их увольняем… нужно сделать
так, чтобы на их телефоне было так, будто они никогда в жизни на нас не
работали».

Телефон отвязали (или сменили), человек уехал — и с этой минуты:
  • приложение на его телефоне — только игра, своя память оттуда стёрта
    (driver/index.html, ответ сервера gone / away);
  • чат с ботом водителя пуст: стираем и своё, и то, что человек написал боту;
    кнопка у поля ввода — «Играть», на /start бот отвечает игрой (driver_bot.py);
  • бот больше ничего не пишет: отвязанного и уехавшего нет в
    config_staff.DRIVER_IDS, а адрес все отправки берут оттуда;
  • в чате бота геопозиции снимаются трансляция и история под ней;
  • у отвязанного гаснет ключ трекера, открытое соединение звонков закрывается.

Чего бот не может: стереть сообщение старше двух суток (предел телеграма),
убрать сам чат из списка, снимки экрана и приложение-трекер. Поэтому всё, что
попадает в чат водителя, и чистится через восемь часов (owner_sweep.py) — к дню
увольнения старого там не остаётся.

В сам чат ничего не пишем: сообщение всплыло бы у человека уведомлением.
Уехавший вернулся — приложение, кнопка и сообщения возвращаются сами.
"""
import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import config_staff as staff
import db

log = logging.getLogger("ambar")

EVERY_SEC = 60
CAN_DELETE = timedelta(hours=48)     # сколько телеграм разрешает стирать
PACK = 100                           # столько номеров берёт deleteMessages
# Сколько номеров просматриваем вниз от свежего. Номера у бота общие на все
# личные чаты, и за двое суток их набегает не одна тысяча: один звонок
# водителю — десятки сообщений-гудков.
LOOKBACK = 6000
AHEAD = 100                          # выше известного: гудки и сообщения самих людей в реестр не пишутся
SPLITS = 300                         # сколько запросов за чистку можно потратить на дробление пачек

# ── игра вместо приложения ──────────────────────────────────────────────────
# Одна карточка на два случая: её кладёт в чат скрытый режим
# (operator_routes._drv_cover), и ею же бот отвечает бывшему (driver_bot.py).
GAME_IMG = Path(__file__).parent / "cover_game_drive.jpg"
GAME_BTN = "\u25B6\uFE0F Играть"
GAME_TEXT = ("\U0001F3AE *BLOCK DRIVE — классический тетрис*\n\n"
             "Тот самый: фигуры падают, ряды исчезают, скорость растёт. "
             "Без регистрации, без интернета, без рекламы.\n\n"
             "Управление одной рукой, партия занимает пару минут — "
             "как раз чтобы скоротать ожидание.\n\n"
             "Рекорд сохраняется. Побейте свой.")
MENU_TEXT = "Играть"


def game_url() -> str:
    """Приложение, открытое сразу игрой: с g=1 она рисуется первым же кадром,
    не дожидаясь ответа сервера."""
    base = os.getenv("DRIVER_WEBAPP_URL", "https://ambar-delivery.com/driver/")
    return base + ("&" if "?" in base else "?") + "g=1"


# ── телеграм ────────────────────────────────────────────────────────────────
async def _call(token: str, method: str, payload: dict) -> dict | None:
    """Один запрос. None — телеграм не ответил; просит подождать — ждём."""
    import aiohttp
    for _ in range(3):
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as s:
                async with s.post(f"https://api.telegram.org/bot{token}/{method}", json=payload) as r:
                    res = await r.json()
        except Exception as e:                           # noqa: BLE001
            log.debug(f"[gone] {method}: {type(e).__name__}")
            return None
        wait = ((res or {}).get("parameters") or {}).get("retry_after")
        if not wait:
            return res
        await asyncio.sleep(min(float(wait), 60) + 0.5)
    return None


def _shut(res: dict) -> bool:
    """Стирать нечем и незачем: чата нет, бота заблокировали, токен не тот."""
    d = str((res or {}).get("description") or "").lower()
    return (res or {}).get("error_code") in (401, 403, 404) or "chat not found" in d or "deactivated" in d


async def _erase(token: str, chat: int, ids: list, left: dict) -> str:
    """Стереть пачку номеров: ok — стёрли что было; old — дошли до сообщений,
    которые телеграм стирать уже не даёт; shut — чата нет; net — связи нет.

    Номера, которых в чате нет, телеграм пропускает молча. А хоть одно сообщение
    старше двух суток — отказ на всю пачку: делим её пополам, пока не останется
    само это сообщение. left — сколько ещё запросов можно на это потратить."""
    res = await _call(token, "deleteMessages", {"chat_id": chat, "message_ids": ids})
    if res is None:
        return "net"
    if res.get("ok"):
        return "ok"
    if _shut(res):
        return "shut"
    if len(ids) == 1:
        return "old" if "can't be deleted" in str(res.get("description") or "").lower() else "ok"
    out, k = "ok", len(ids) // 2
    for half in (ids[k:], ids[:k]):                      # от свежих к старым
        if left["n"] <= 0:
            return "old"
        left["n"] -= 1
        how = await _erase(token, chat, half, left)
        if how in ("net", "shut"):
            return how
        out = "old" if how == "old" else out
    return out


# ── чистка ──────────────────────────────────────────────────────────────────
def _ours(chat: int) -> bool:
    """В реестре этого чата — сообщения бота водителя, а не операторского
    (ключ там чат, и у человека он один на обоих ботов)."""
    from owner_sweep import _token_for
    return _token_for(chat) == os.getenv("DRIVER_BOT_TOKEN", "")


async def _wipe(tid: int, name: str) -> bool:
    """Чат с ботом водителя. False — связь оборвалась, повторить."""
    token = os.getenv("DRIVER_BOT_TOKEN", "")
    if not token:
        return True
    # Скрытый режим включён — в чате лежит игра, её не трогаем.
    cover = await db.panic_doc(f"drv:{name}") or {}
    keep = {int(cover["cover_msg"])} if cover.get("on") and cover.get("cover_msg") else set()
    top = await db.drv_msgs_top([c for c in staff.driver_accounts() if _ours(c)])
    known = sorted(set(await db.drv_msgs_take(tid) if _ours(tid) else ()) - keep)
    hi = max([top] + known)
    if not hi:
        return False                     # откуда идти, пока не знаем: напишет бот хоть кому-то — узнаем
    hi, lo = hi + AHEAD, max(1, hi + AHEAD - LOOKBACK)
    # Записанное — поимённо, остальное — подряд вниз от свежего номера.
    packs = [(known[k:k + PACK], False) for k in range(0, len(known), PACK)]
    packs += [(range(max(lo, k - PACK + 1), k + 1), True) for k in range(hi, lo - 1, -PACK)]
    left = {"n": SPLITS}
    for ids, подряд in packs:
        if not staff.has_left(tid):
            return True                  # привязали снова или вернулся — это уже рабочий чат
        ids = [i for i in ids if i not in keep]
        how = await _erase(token, tid, ids, left) if ids else "ok"
        if how == "net":
            return False
        if how == "shut" or (how == "old" and подряд):
            break                        # чата нет — или дальше всё старше двух суток
    return True


async def _geo(tid: int, name: str, why: str) -> bool:
    """Чат с ботом геопозиции: трансляция и история под ней."""
    if not staff.has_left(tid):
        return True                      # пока чистили чат, привязали снова — трансляция уже рабочая
    token = os.getenv("AMBAR_GEO_BOT_TOKEN", "")
    probe = next((p for p in await db.geo_probe_all() if int(p.get("_id") or 0) == tid), None) or {}
    at = probe.get("at")
    young = bool(at) and datetime.now(timezone.utc) - _utc(at) < CAN_DELETE
    # Уехавший со старой трансляцией: стереть её телеграм уже не даст. Оставляем
    # как есть — вернётся человек, она уже идёт.
    if why == "away" and at and not young:
        return True
    # Проба снимается первой: иначе сторож увидел бы пропажу и поднял старшего.
    await db.geo_probe_clear(tid)
    live = await db.driver_pos_live(name) or {}
    off = net = False
    if token and live.get("mid") and int(live.get("chat") or 0) == tid:
        res = await _call(token, "deleteMessage", {"chat_id": tid, "message_id": int(live["mid"])})
        off, net = bool((res or {}).get("ok")), res is None
    if token and not net and young and probe.get("mid"):
        mid = int(probe["mid"])
        ids = list(range(max(1, mid - PACK + 1), mid + 1))
        net = await _erase(token, tid, ids, {"n": SPLITS}) == "net"
    # Стёртая трансляция — выключенная, а сам телеграм об этом не скажет.
    if off or (why != "away" and not net):
        await db.driver_pos_stop(name)
    if net and probe.get("mid"):
        await db.geo_probe_set(tid, name, int(probe["mid"]))     # по ней в следующий раз и найдём, что стирать
    return not net


async def _menu(tid: int, left: bool = True) -> None:
    """Кнопка у поля ввода: «Играть», а у того, кто снова работает, — общая
    («Панель»). За ней же раз в пять минут следит сам бот (driver_bot.away_sync)."""
    token = os.getenv("DRIVER_BOT_TOKEN", "")
    if token:
        await _call(token, "setChatMenuButton", {"chat_id": tid, "menu_button": {
            "type": "web_app", "text": MENU_TEXT, "web_app": {"url": game_url()}}
            if left else {"type": "default"}})


async def clean(tid: int, name: str, why: str) -> bool:
    """Убрать с телефона всё, что можно убрать отсюда."""
    try:
        import call_routes
        await call_routes.kick_driver(tid)
    except Exception as e:                               # noqa: BLE001
        log.warning(f"[gone] {name}: соединение звонков не закрыто: {e}")
    await _menu(tid)
    a = await _wipe(tid, name)
    b = await _geo(tid, name, why)
    return a and b


def _utc(at):
    return at if getattr(at, "tzinfo", None) else at.replace(tzinfo=timezone.utc)


async def tick() -> int:
    """Кого пора почистить: отвязанного — сразу, уехавшего — раз за отъезд.
    Возвращает, скольких почистили."""
    await staff.sync()                   # кто уехал — на эту минуту: по старому списку почистили бы не того
    rows = await db.drv_gone_all()
    if rows is None:
        return 0
    rows = {int(r["_id"]): r for r in rows}
    for tid, name in staff.driver_accounts().items():
        r = rows.get(tid)
        if not staff.has_left(tid):
            if r:                                        # снова работает
                await db.drv_gone_del(tid)
                rows.pop(tid)
                await _menu(tid, left=False)
        elif tid in staff.DRIVER_BY_TG:                  # уехал, телефон привязан
            since = staff.away_since(name)
            if not r or r.get("why") != "away" or r.get("since") != since:
                await db.drv_gone_add(tid, name, "away", since)
                rows[tid] = await db.drv_gone_get(tid) or {}
    n, now = 0, datetime.now(timezone.utc)
    for tid, r in rows.items():
        at = r.get("at")
        if r.get("cleaned_at") or not at or now - _utc(at) > CAN_DELETE:
            continue                                     # готово — или телеграм уже не даст
        name, why = str(r.get("name") or ""), str(r.get("why") or "")
        if not staff.has_left(tid):
            continue
        if await clean(tid, name, why):
            await db.drv_gone_done(tid)
            _LATE.discard(tid)
            n += 1
            log.info(f"[gone] {name}: телефон почищен ({why})")
        elif tid not in _LATE:                           # раз, а не каждую минуту
            _LATE.add(tid)
            log.warning(f"[gone] {name}: с первого раза не вышло, повторяю каждую минуту")
    return n


# ── когда ───────────────────────────────────────────────────────────────────
# Кнопка «Отвязать» зовёт wake() и не ждёт: чистка — это десятки запросов.
# Идёт одна чистка за раз; попросили посреди неё — после неё пойдёт ещё круг.
_RUN = {"busy": False, "again": False}
_TASKS: set = set()
_LATE: set = set()                       # с первого раза не вышло — об этом в журнале уже есть


async def run() -> int:
    if _RUN["busy"]:
        _RUN["again"] = True
        return 0
    _RUN["busy"], n = True, 0
    try:
        while True:
            _RUN["again"] = False
            n += await tick()
            if not _RUN["again"]:
                return n
    except Exception as e:                               # noqa: BLE001
        log.warning(f"[gone] сбой: {e}")
        return n
    finally:
        _RUN["busy"] = False


def wake() -> None:
    t = asyncio.get_running_loop().create_task(run())
    _TASKS.add(t)
    t.add_done_callback(_TASKS.discard)


async def loop(app=None):
    await asyncio.sleep(25)              # даём подняться остальному
    while True:
        await run()
        await asyncio.sleep(EVERY_SEC)
