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
    return {"inline_keyboard": [[{"text": "Снять режим", "callback_data": f"{CB}:ok:{rid}"},
                                 {"text": "Оставить", "callback_data": f"{CB}:no:{rid}"}]]}


def parse_cb(data: str) -> tuple | None:
    p = str(data or "").split(":")
    return (p[2], p[1] == "ok") if len(p) == 3 and p[0] == CB and p[1] in ("ok", "no") and p[2] else None


def waiting(doc: dict | None) -> bool:
    """Ждёт ли решения запрос в этой записи режима."""
    return bool((doc or {}).get("on")) and ((doc or {}).get("ask") or {}).get("status") == "open"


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


def text(doc: dict) -> str:
    """Сообщение запроса. После решения — то же, с ответом вместо кнопок."""
    a, e = doc.get("ask") or {}, html.escape
    строки = ["🎮 <b>Просит снять режим тетриса</b>",
              " · ".join(x for x in (e(doc["_id"]), e(" ".join(_place(doc)).strip())) if x),
              f"В режиме с {_hm(doc.get('at'))}"]
    if a.get("status") in ("ok", "no"):
        строки += ["", ("🟢 <b>Режим снят</b>" if a["status"] == "ok" else "🎮 <b>Оставлен в режиме</b>")
                   + f" · {e(str(a.get('by') or ''))} · {_hm(a.get('decided_at'))}"]
    return "\n".join(строки)


async def open_list(only_test: bool = False) -> list:
    """Кто ждёт решения — для панели оператора и чек-листа STAR."""
    out = []
    for d in await db.panic_asks():
        if only_test and not staff.is_test_driver(d["_id"]):
            continue
        code, name = _place(d)
        out.append({"id": d["ask"]["id"], "driver": d["_id"], "code": code, "district_name": name,
                    "at": d["ask"]["at"], "since": d.get("at") or "", "by": d.get("by") or ""})
    return out


# ── запрос ──────────────────────────────────────────────────────────────────
async def ask(name: str, press: str = "") -> bool:
    """Водитель просит. Ответ — ждёт ли запрос решения: по нему у него горит точка.

    Второй раз не рассылаем ни повтор того же нажатия (страница не услышала
    ответа), ни новое нажатие, пока прошлый запрос ждёт."""
    новый = {"id": secrets.token_hex(6), "at": datetime.now(timezone.utc).isoformat(),
             "status": "open", **({"press": press} if press else {})}
    if await db.panic_ask(name, новый):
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
        await db.insert_notification("driver.panic", f"{doc['_id']} просит снять режим тетриса")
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
        op_route._bg(_drv_after(doc["_id"], False, кто, "", at))
    return True, doc


async def lift(name: str, кто: str) -> bool:
    """Режим снимают с карточки водителя. Он просил — это и есть ответ на запрос."""
    doc = await db.panic_get(name)
    return waiting(doc) and (await decide(doc["ask"]["id"], True, кто))[0]


def decided(doc: dict | None) -> dict:
    """Чем кончилось — тому, кто нажал вторым."""
    a, снят = (doc or {}).get("ask") or {}, not (doc or {}).get("on")
    # оставил один, а снял потом другой, с карточки водителя: имя первого тут соврало бы
    return {"error": "decided", "by": "" if снят and a.get("status") != "ok" else a.get("by") or "", "lifted": снят}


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
