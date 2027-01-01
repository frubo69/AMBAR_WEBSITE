"""Водитель просит снять режим тетриса (31 дек 2026).

Владелец: «вывести из режима тетриса водителя мог только оператор или старший…
а старшему и операторам в это время приходил запрос, и они уже решали, снимать
или нет». Удержание названия игры приложение больше не открывает — это запрос.
Решают кнопкой под сообщением бота, в панели оператора и в STAR; кто нажал
первым, тот и решил: условие «ещё ждёт» стоит в самом обновлении базы.

Модуль общий для API и для обоих ботов: тексты, кнопки и решение одни на всех.
"""
import asyncio
import html
import logging
import os
import re
import secrets
from datetime import datetime, timedelta, timezone

import db
import config_staff as staff
import op_route
from config_offices import OFFICE_CODES, OFFICE_NAMES

log = logging.getLogger("tetris")
DUBAI = timezone(timedelta(hours=4))
CB = "tet"                              # кнопка: tet:<ok|no>:<номер запроса>
_MONTHS = ("янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек")


def keyboard(rid: str) -> dict:
    return {"inline_keyboard": [[{"text": "Оставить", "callback_data": f"{CB}:no:{rid}"},
                                 {"text": "Снять режим", "callback_data": f"{CB}:ok:{rid}"}]]}


def parse_cb(data: str) -> tuple | None:
    p = str(data or "").split(":")
    return (p[2], p[1] == "ok") if len(p) == 3 and p[0] == CB and p[1] in ("ok", "no") and p[2] else None


def waiting(doc: dict | None) -> bool:
    """Ждёт ли решения запрос в этой записи режима."""
    return bool((doc or {}).get("on")) and ((doc or {}).get("ask") or {}).get("status") == "open"


def where(name: str, district: str = "") -> str:
    """«B2 Район» — для второй строки сообщений."""
    return " ".join(_place({"_id": name, "district": district})).strip()


def _place(doc: dict) -> tuple:
    """Район водителя — по сегодняшней расстановке; нет его в ней — каким был, когда прятался."""
    d = next((x for x in staff.drivers() if x["name"] == doc["_id"]), None) or {}
    oid = d.get("district") or doc.get("district") or ""
    return OFFICE_CODES.get(oid, ""), OFFICE_NAMES.get(oid, "")


def _hm(iso) -> str:
    try:
        t = datetime.fromisoformat(str(iso)).astimezone(DUBAI)
    except (TypeError, ValueError):
        return ""
    день = "" if t.date() == datetime.now(DUBAI).date() else f"{t.day} {_MONTHS[t.month - 1]}, "
    return день + t.strftime("%H:%M")


# ── сообщения ───────────────────────────────────────────────────────────────
# Всё, что боты пишут о режиме (пакет «Режим тетриса и Локатор», 31 дек 2026):
# первая строка — кто и что, вторая — район, кто, когда. Разметка HTML.
def _e(x) -> str:
    return html.escape(str(x or ""), quote=False)


def _line(*части) -> str:
    return " · ".join(_e(x) for x in части if x)


def _plain(т: str) -> str:
    """Те же слова без разметки и знака впереди — в «Алерты» и в архив."""
    return html.unescape(re.sub(r"</?b>", "", т)).split(" ", 1)[-1]


def _msg(знак: str, что: str, *строки) -> str:
    return "\n".join([f"{знак} <b>{что}</b>", *(x for x in строки if x)])


ЗВОНИТЕ = "\n\n<b>Не пишите — позвоните.</b>"


def text(doc: dict) -> str:
    """Сообщение запроса. После решения — то же, с ответом вместо кнопок."""
    a = doc.get("ask") or {}
    т = _msg("🎮", f"{_e(doc['_id'])} просит снять режим тетриса",
             _line(" ".join(_place(doc)).strip(), f"в режиме с {_hm(doc.get('at'))}"))
    if a.get("status") in ("ok", "no"):
        т += "\n\n" + ("🟢 <b>Режим снят</b>" if a["status"] == "ok" else "🎮 <b>Оставлен в режиме</b>") \
            + " · " + _line(a.get("by"), _hm(a.get("decided_at")))
    return т


def text_in(name: str, где: str, когда: str, кто: str = "", заказов: int | None = None) -> str:
    """Водитель в режиме: спрятался сам — с числом заказов в работе, ввели — с тем, кто ввёл."""
    return _msg("🆘", f"{_e(name)}: режим тетриса включён", _line(где, кто or "водитель", когда),
                "" if заказов is None else f"Заказов в работе: {заказов}") + ЗВОНИТЕ


def text_out(name: str, где: str, когда: str, кто: str) -> str:
    return _msg("🟢", f"{_e(name)}: режим тетриса снят", _line(где, кто, когда))


def text_oper(name: str, on: bool, районы: list, когда: str, заказов: int = 0) -> str:
    """Скрытый режим оператора: слово другое, чем у водителя, — и дело другое."""
    return _msg("🫥" if on else "🟢", f"{_e(name)}: скрытый режим {'включён' if on else 'снят'}",
                _line(", ".join(районы), когда),
                "Заказы пока у ближайшего оператора" if on else f"Вернули заказов: {заказов}") + (ЗВОНИТЕ if on else "")


async def tell_star(kind: str, т: str, где: str, кто: str = "") -> None:
    """Сообщение в STAR: в бот — как написано, в «Алерты» и архив — без разметки."""
    from owner_routes import notify_owners_force
    await notify_owners_force("operator.hidden" if kind.startswith("oper") else "driver.panic", т, parse_mode="HTML",
                              keep=_plain(т), meta={"mode": kind, "where": где, "by": кто})


# ── что видят экраны ────────────────────────────────────────────────────────
def mode(doc: dict | None) -> dict:
    """Режим водителя одной записью — её получают и локатор, и просьбы, и ответ на решение.

    rev растёт с каждой переменой: пришло меньшее число — ответ опоздал. period —
    ключ включения, req — ключ просьбы, которая ждёт; None — этого точно нет."""
    d, a = doc or {}, (doc or {}).get("ask") or {}
    on, ждёт = bool(d.get("on")), waiting(d)
    return {"rev": int(d.get("rev") or 0), "period": _pid(d) if on else None, "req": a["id"] if ждёт else None,
            "since": str(d.get("at") or "") if on else "", "asked": str(a.get("at") or "") if ждёт else "",
            "by": str(d.get("by") or "") if on else ""}


def _pid(doc: dict) -> str:
    return str(doc.get("pid") or doc.get("at") or doc["_id"])


def _mins(iso) -> int:
    """Сколько минут просьба ждёт — по часам сервера: телефонам в этом не верим."""
    try:
        return max(0, int((datetime.now(timezone.utc) - datetime.fromisoformat(str(iso))).total_seconds() // 60))
    except (TypeError, ValueError):
        return 0


async def open_list(only_test: bool = False) -> list:
    """Кто ждёт решения — для панели оператора и чек-листа STAR."""
    out = []
    for d in await db.panic_asks():
        if only_test and not staff.is_test_driver(d["_id"]):
            continue
        code, name = _place(d)
        out.append({"id": d["ask"]["id"], "driver": d["_id"], "code": code, "district_name": name,
                    "at": d["ask"]["at"], "since": d.get("at") or "", "by": d.get("by") or "",
                    "period": _pid(d), "rev": int(d.get("rev") or 0), "mins": _mins(d["ask"]["at"])})
    return out


СВЕЖЕЕ = timedelta(minutes=2)            # столько ответ ещё нужен экрану, у которого карточка просьбы открыта


async def closed_list(кто: str = "", only_test: bool = False) -> list:
    """Ответы последних минут: экран, с которого карточка сейчас уйдёт, покажет, чем кончилось и кто решил."""
    out = []
    for d in await db.panic_decided((datetime.now(timezone.utc) - СВЕЖЕЕ).isoformat()):
        if only_test and not staff.is_test_driver(d["_id"]):
            continue
        a = d["ask"]
        out.append({"id": a["id"], "driver": d["_id"], "period": _pid(d), "lifted": a["status"] == "ok",
                    "by": a.get("by") or "", "at": a.get("decided_at") or "", "mine": bool(кто) and a.get("by") == кто})
    return out


async def board(кто: str = "", only_test: bool = False) -> dict:
    """Просьбы целиком: кто ждёт и чем кончились последние — одним ответом."""
    return {"open": await open_list(only_test), "closed": await closed_list(кто, only_test)}


# ── запрос ──────────────────────────────────────────────────────────────────
async def ask(name: str, press: str = "", pid: str = "") -> bool:
    """Водитель просит. Ответ — ждёт ли запрос решения: по нему у него горит точка.

    Второй раз не рассылаем ни повтор того же нажатия (страница не услышала
    ответа), ни новое нажатие, пока прошлый запрос ждёт. pid — в каком включении
    он просит: режим сняли и включили заново — та просьба кончилась вместе с ним."""
    новый = {"id": secrets.token_hex(6), "at": datetime.now(timezone.utc).isoformat(),
             "status": "open", **({"press": press} if press else {})}
    if await db.panic_ask(name, новый, pid):
        log.warning(f"[tetris] {name} просит снять режим")
        op_route._bg(_tell(новый["id"]))        # ответ водителю телеграма не ждёт: запрос уже в панелях
    return waiting(await db.panic_get(name))


def operator_chats() -> set:
    """Операторы, старшие и общий планшет — чаты бота операторов."""
    from api_server import OPERATOR_IDS
    return {int(x) for x in [*OPERATOR_IDS, *staff.OPERATOR_BY_ID, *staff.SENIOR_IDS,
                             *(d["telegram_id"] for d in staff.DEVICES)] if x}


def _token(бот: str) -> str:
    return os.getenv("OPERATOR_BOT_TOKEN" if бот == "op" else "AMBAR_OWNER_BOT_TOKEN", "")


async def _tell(rid: str) -> None:
    """Разослать всем, кто решает. Спрятавшимся бот не пишет: сообщение встало бы поверх их игры."""
    from api_server import tg_send
    doc = await db.panic_ask_get(rid)
    if not doc:
        return
    спрятаны = await db.panic_all()
    чаты, ключи = {d.get("chat_id") for d in спрятаны}, {d["_id"] for d in спрятаны}
    кому = [("op", c) for c in sorted(operator_chats() - чаты)] \
        + [("star", c) for c in await db.get_all_manager_ids() if f"star:{c}" not in ключи]

    async def послать(бот, чат):
        try:
            r = await tg_send(_token(бот), чат, text(doc), parse_mode="HTML", reply_markup=keyboard(rid))
            if r and r.get("ok"):
                return {"bot": бот, "chat_id": чат, "message_id": r["result"]["message_id"]}
            log.error(f"[tetris] запрос не принят телеграмом ({бот}): {(r or {}).get('description')}")
        except Exception as e:                   # noqa: BLE001
            log.error(f"[tetris] запрос не ушёл ({бот}): {e}")

    msgs = [m for m in await asyncio.gather(*(послать(*x) for x in кому if _token(x[0]))) if m]
    try:
        await db.insert_notification("driver.panic", f"{doc['_id']} просит снять режим тетриса",
                                     meta={"mode": "ask", "where": " ".join(_place(doc)).strip()})
    except Exception as e:                       # noqa: BLE001
        log.error(f"[tetris] в ленту не записано: {e}")
    doc = await db.panic_ask_msgs(rid, msgs)
    if doc and not waiting(doc):                 # решили, пока рассылали
        await _close(doc)


async def _close(doc: dict) -> None:
    """Ответ — во все сообщения запроса: кнопка, по которой решать уже нечего, висеть не должна."""
    from api_server import tg_edit

    async def поправить(m):
        try:
            await tg_edit(_token(m["bot"]), m["chat_id"], m["message_id"], text(doc))
        except Exception as e:                   # noqa: BLE001
            log.info(f"[tetris] сообщение не поправлено: {e}")

    await asyncio.gather(*(поправить(m) for m in (doc.get("ask") or {}).get("msgs") or []))


# ── решение ─────────────────────────────────────────────────────────────────
async def decide(rid: str, ok: bool, кто: str) -> tuple:
    """(принято ли это решение, запись). Не принято — запрос уже решили или его больше нет."""
    at = datetime.now(timezone.utc)
    doc = await db.panic_decide(rid, ok, кто, at.isoformat())
    if not doc:
        return False, await db.panic_ask_get(rid)
    log.warning(f"[tetris] {кто}: {doc['_id']} — {'режим снят' if ok else 'оставлен в режиме'}")
    op_route._bg(_close(doc))
    if ok:
        from operator_routes import _drv_after
        op_route._bg(_drv_after(doc["_id"], False, кто, at))
    return True, doc


async def lift(name: str, кто: str, pid: str = "") -> bool:
    """Режим снимают с карточки водителя. Он просил — это и есть ответ на запрос."""
    doc = await db.panic_get(name)
    return waiting(doc) and (not pid or pid == _pid(doc)) and (await decide(doc["ask"]["id"], True, кто))[0]


def decided(doc: dict | None) -> dict:
    """Чем кончилось — тому, кто нажал вторым."""
    a, снят = (doc or {}).get("ask") or {}, not (doc or {}).get("on")
    # оставил один, а снял потом другой, с карточки водителя: имя первого тут соврало бы
    return {"error": "decided", "by": "" if снят and a.get("status") != "ok" else a.get("by") or "", "lifted": снят}


async def answer(rid: str, ok: bool, кто: str, only_test: bool = False) -> tuple:
    """Решение из приложения: (принято, ответ странице). В ответе — просьбы как они стали и запись режима:
    страница перерисовывает их сразу, не дожидаясь своего опроса."""
    принято, doc = await decide(rid, ok, кто)
    return принято, {**({"ok": True} if принято else decided(doc)),
                     **({"driver": doc["_id"], "mode": mode(doc)} if doc else {}), "tetris": await board(кто, only_test)}


async def pressed(q, можно: bool) -> None:
    """Кнопка под сообщением — одна на бота операторов и бота STAR."""
    hit, u = parse_cb(q.data), q.from_user
    if not hit:
        return
    if not можно:
        await q.answer("Нет доступа", show_alert=True)
        return
    кто = (staff.operator_by_tg(u.id) or (staff.DEVICE_BY_TG.get(u.id) or {}).get("name")
           or staff.display_name(u.id, u.full_name))
    try:
        принято, doc = await decide(*hit, кто)
    except Exception as e:                       # noqa: BLE001
        log.error(f"[tetris] решение не записано: {e}")
        await q.answer("Не получилось. Решите в приложении", show_alert=True)
        return
    await q.answer(("Режим снят" if hit[1] else "Оставлен в режиме") if принято else "Уже решено")
    if принято:
        return
    try:
        await (q.edit_message_text(text(doc), parse_mode="HTML") if doc
               else q.edit_message_reply_markup(reply_markup=None))
    except Exception:                            # noqa: BLE001
        pass                                     # сообщение уже поправлено
