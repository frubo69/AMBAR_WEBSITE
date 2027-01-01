"""«Районы»: вход в приложение — выдать, отозвать, закрыть, открыть, трекер.

Пять ролей — пять разных входов, и чужой ссылки никому не выдаём:

  водитель          одноразовая ссылка бота водителей — та же, что была в «Кто на
                    каком районе» (db.set_driver_code)
  оператор, старший одноразовая ссылка бота операторов (op_access)
  оператор
  старший (STAR)    доступ выдаёт владелец в «Управлять доступом»: добавление по
                    ссылке там выключено, и отсюда его не обходим — только видно,
                    открыт вход или нет
  ученик            приложения у него нет, пока он не станет водителем

Код и ссылка в журнал, в лог и в сохранённый ответ не попадают: событие помнит
только кому, что было и что стало. Поэтому доступ не «возвращают» из истории —
невыбранную ссылку отзывают, открытый вход закрывают.
"""
from __future__ import annotations

import logging
import os
import secrets
from datetime import timedelta

import config_staff as staff
import db
import drv_gone
import geo_watch
import hub_core as core
import hub_state as state
import op_access
from hub_core import Made, Refuse, Stale
from hub_ops import Ask, join_operator, new_driver, op, said
from hub_state import DRIVER, LEAD, OID, OPERATOR, STAR, TRAINEE

log = logging.getLogger("hub")

TITLE = "Вход в приложение"


def word(p: dict, today: str) -> str:
    """Состояние входа — одним словом на всех экранах."""
    if p["blocked"]:
        return "вход закрыт"
    l = p["link"]
    if l["state"] == "invited":
        return f"ссылка выдана до {said(l['until'], today)}"
    return "вход открыт" if l["state"] == "open" else "доступ не выдан"


def _one(x: Ask, *roles, by_hand: bool = False, anyone: bool = False) -> dict:
    """by_hand — годится и водитель, вписанный в ведомость руками: в реестре его ещё
    нет. anyone — право владельца не нужно и для старших: это не вход."""
    p = x.person(x.a.get("id"))
    if p["role"] not in roles:
        raise Refuse("no_app", status=400)
    if p["role"] in (LEAD, STAR) and not x.can_manage and not anyone:
        raise Refuse("owner_only", status=403)
    x.check("person:" + p["id"])
    if p["role"] == DRIVER and not (p["roster"] or p["test"] or by_hand):
        raise Refuse("no_app", status=400)
    return p


def _made(p: dict, title: str, was: str, now: str, act, changes: list = (), **extra) -> Made:
    touch = [f"drivers/{p['id']}/access"] if p["role"] == DRIVER else [f"fin_people/{p['id']}/{k}" for k in ("access", "hub")]
    return Made(title, f"{title} · {p['name']} · {was} → {now}", "Команда", ["person:" + p["id"]], list(changes), locked=True,
                touch=touch, act=act, extra=extra)


async def _op_bot() -> str:
    name = (os.getenv("OPERATOR_BOT_USERNAME") or "").strip().lstrip("@")
    if not name:
        import api_server
        name = await api_server._resolve_op_bot_username() or ""
    return name


@op("access.issue")
async def issue(x: Ask) -> Made:
    """Одноразовая ссылка. Прежняя невыбранная перестаёт действовать; вошедшему
    водителю — это «Вход на новом телефоне»: старый теряет доступ сразу.
    Вписанного в ведомость руками ссылка заводит в дело: водителя — в реестр, на
    его район, оператора — в списки операторов. Оклад и дни работы те же."""
    import owner_routes as own
    p = _one(x, DRIVER, OPERATOR, LEAD, by_hand=True)
    if p["blocked"]:
        raise Refuse("blocked")
    was, before, join = p["link"]["state"], word(p, x.b.day), [join_operator(x, p)]
    if p["role"] == DRIVER and not (p["roster"] or p["test"]):
        area = str(x.a.get("area") or "")
        if area not in OID:
            raise Refuse("no_area", at="area", status=400)
        join = [new_driver(x, p["id"], OID[area]),
                core.edit("fin_people", p["id"], x.b.docs.get(p["id"]), role="", manual=False, district="")]
        before = f"{area} · {before}"
    got: dict = {}
    if p["role"] == DRIVER:
        code, until = "".join(secrets.choice(own._CODE_ABC) for _ in range(8)), core.now() + timedelta(days=own.CODE_TTL_DAYS)

        async def act():
            await db.set_driver_code(p["id"], code, x.uid)
            await staff.sync(force=True)
            if was == "open":
                drv_gone.wake()                              # прежний телефон — чистим сразу
            got.update(code=code, link=own._invite_link(await own._driver_bot_username(), code))
    else:
        if was == "open":
            raise Refuse("linked")                           # вошедшему — обычный адрес приложения
        until = core.now() + timedelta(days=op_access.TTL_DAYS)

        async def act():
            r = await op_access.issue(p["id"], p["name"], x.who)
            got.update(code=r["code"], link=op_access.link(await _op_bot(), r["code"]))
    day = until.astimezone(core.DUBAI).strftime("%Y-%m-%d")
    got.update(id=p["id"], role=p["role"], until=day)
    after = ("новая ссылка до " if was == "invited" else "ссылка выдана до ") + said(day, x.b.day)
    return _made(p, TITLE, before, after, act, join, ticket=got)


@op("access.revoke")
async def revoke(x: Ask) -> Made:
    """Отозвать невыбранную ссылку — именно ту, что действует сейчас. По ней
    успели войти — «Уже поменяли», вход остаётся открытым."""
    p = _one(x, DRIVER, OPERATOR, LEAD)
    if p["link"]["state"] != "invited":
        raise Stale("person:" + p["id"])
    if p["role"] == DRIVER:
        code = str(x.b.row(p["id"]).get("code") or "")

        async def act():
            r = await core.box("drivers").update_one({"name": p["id"], "telegram_id": None, "code": code}, {"$set": {"code": None}})
            if not code or not r.matched_count:
                raise Stale("person:" + p["id"])
            await staff.sync(force=True)
    else:
        code = str((await op_access.get(p["id"]) or {}).get("code") or "")

        async def act():
            if not await op_access.revoke(p["id"], code):
                raise Stale("person:" + p["id"])
    return _made(p, TITLE, word(p, x.b.day), "доступ не выдан", act)


@op("access.close")
async def close(x: Ask) -> Made:
    """Закрыть открытый вход: у водителя — отвязать телефон, у оператора — на
    всех устройствах. Имя, смены и деньги остаются."""
    p = _one(x, DRIVER, OPERATOR, LEAD)
    if p["link"]["state"] != "open":
        raise Stale("person:" + p["id"])

    async def act():
        if p["role"] == DRIVER:
            await db.unlink_driver(p["id"])
            await db.tracker_revoke(p["id"])                 # трекер дальше слал бы точки в никуда
            await staff.sync(force=True)
            drv_gone.wake()
        else:
            await op_access.close(p["id"], p["name"], x.who)
            await staff.sync(force=True)
    return _made(p, TITLE, word(p, x.b.day), "доступ не выдан", act)


@op("access.unlock")
async def unlock(x: Ask) -> Made:
    """Вход, который закрыл сторож геопозиции."""
    import owner_routes as own
    p = _one(x, DRIVER)
    if not p["blocked"]:
        raise Stale("person:" + p["id"])

    async def act():
        if not await own.geo_open(p["id"], x.who):
            raise Stale("person:" + p["id"])
    return _made(p, "Доступ", "вход закрыт", "вход открыт", act)


def track_key(p: dict) -> str:
    return (geo_watch.SENIOR_PREFIX if p["role"] == STAR else "") + p["name"]


@op("access.tracker")
async def tracker(x: Ask) -> Made:
    """Ключ трекера: выдать (с текстом настройки) или забрать. Старшему — любой в
    STAR, как и раньше кнопкой «Трекер STAR»: входа в приложение ключ не даёт."""
    import owner_routes as own
    p, on = _one(x, DRIVER, STAR, anyone=True), bool(x.a.get("on"))
    if p["tracker"] == on:
        raise Stale("person:" + p["id"])
    star, key, got = p["role"] == STAR, track_key(p), {}

    async def act():
        if not on:
            await db.tracker_revoke(key)
            return
        token = await db.tracker_issue(key, p["name"] + (" (STAR)" if star else ""), x.uid)
        if not token:
            raise core.Down()
        got.update(id=p["id"], text=own._track_text(p["name"], token, own._track_url()))
    say = lambda v: "выдан" if v else "не выдан"
    return _made(p, "Трекер", say(not on), say(on), act, **({"tracker": got} if on else {}))


@op("trainee.promote")
async def promote(x: Ask) -> Made:
    """Ученик — водитель с сегодняшнего дня; ссылка для входа сразу."""
    import trainee_routes
    p, code = x.person(x.a.get("id"), TRAINEE), str(x.a.get("area") or "")
    x.check("person:" + p["id"])
    if code not in OID:
        raise Refuse("no_area", at="area", status=400)
    got: dict = {}

    async def act():
        r = await trainee_routes.promote(p["id"], OID[code], "", x.who, x.uid)
        if r.get("error"):
            raise Refuse(r["error"], status=r["status"])
        got.update(id=p["id"], role=DRIVER, code=r["code"], link=r["link"], until=until)
    import owner_routes as own
    until = (core.now() + timedelta(days=own.CODE_TTL_DAYS)).astimezone(core.DUBAI).strftime("%Y-%m-%d")
    m = _made({**p, "role": DRIVER}, "Водитель", "ученик", f"водитель · {code} · ссылка выдана до {said(until, x.b.day)}", act,
              ticket=got)
    m.text = f"{p['name']} · ученик → водитель · {code} · ссылка выдана до {said(until, x.b.day)}"
    m.touch.append("fin_people/" + p["id"] + "/role")
    return m


async def ticket(b: state.Book, pid: str, can_manage: bool) -> dict:
    """Чем войти сейчас: действующая ссылка с кодом, а кто уже вошёл — обычный
    адрес приложения. Не выдано — Stale: на экране было другое."""
    import owner_routes as own
    p = b.here(pid)
    if not p or p["blocked"] or p["link"]["kind"] not in ("driver", "operator"):
        raise Stale(f"person:{pid}")
    if p["role"] == LEAD and not can_manage:
        raise Refuse("owner_only", status=403)
    out = {"id": p["id"], "role": p["role"], "until": p["link"]["until"], "code": "", "link": ""}
    driver, st = p["link"]["kind"] == "driver", p["link"]["state"]
    bot = await own._driver_bot_username() if driver else await _op_bot()
    if st == "open":
        return {**out, "open": True, "link": f"https://t.me/{bot}" if bot else ""}
    if st != "invited":
        raise Stale("person:" + p["id"])
    if driver:
        out["code"] = str(b.row(p["id"]).get("code") or "")
        out["link"] = own._invite_link(bot, out["code"])
    else:
        out["code"] = str((await op_access.get(p["id"]) or {}).get("code") or "")
        out["link"] = op_access.link(bot, out["code"])
    return out


async def tracker_text(b: state.Book, pid: str) -> dict:
    """Настройка выданного трекера ещё раз: ключ тот же, новый не заводим. И когда
    он в последний раз прислал точку: не было ни одной — человек его не настроил."""
    import owner_routes as own
    p = b.here(pid)
    got = (await db.trackers_all()).get(track_key(p)) if p and p["role"] in (DRIVER, STAR) else None
    if not got:
        raise Stale(f"person:{pid}")
    at = core.when(got.get("last_at"))
    return {"id": p["id"], "text": own._track_text(p["name"], got["token"], own._track_url()),
            "day": core.day_of(at), "time": core.clock(at) if at else ""}
