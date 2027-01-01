"""Ручки «Районов» (STAR): люди, машины, телефоны, вещи, сроки, аренда, вход.

  GET  /api/owner/hub                      состояние страницы целиком (hub_state.view)
  POST /api/owner/hub/op                   {op, args, seen, op_id} — одно действие (hub_ops)
  POST /api/owner/hub/undo                 {id, op_id} — вернуть правку
  GET  /api/owner/hub/history?month=&key=  журнал месяца; key — одна запись
  GET  /api/owner/hub/ticket?id=&what=     чем войти сейчас: ссылка или адрес приложения; tracker — настройка трекера
  GET  /api/owner/hub/mileage?month=       журнал пробега
  GET  /api/owner/hub/payments             что платили рентакарам и залоги
  GET  /api/owner/hub/districts?from=&to=  «По районам» (hub_report)
  GET  /api/owner/hub/orders?from=&to=&area=B3  заказы района за те же дни
  POST /api/owner/hub/photo                {photo} — снимок до осмотра → {id}
  GET  /api/owner/hub/photo?id=

Правка отвечает свежим состоянием: страница рисует то, что записано, а не то,
что она надеялась записать. Запись поменяли раньше — 409 changed, и тоже со
свежим состоянием; не записано ничего.

Ответы без единого telegram id. Ссылка для входа едет одним ответом и нигде не
сохраняется.
"""
from __future__ import annotations

import json
import logging
import re

from aiohttp import web

import config_staff as staff
import hub_access
import hub_core as core
import hub_ops as ops
import hub_report as report
import hub_state as state
import photos
from owner_auth import CORS_HEADERS, require_owner

log = logging.getLogger("hub")


def _j(data, status: int = 200):
    return web.json_response(data, status=status, headers={**CORS_HEADERS, "Cache-Control": "private, no-store"},
                             dumps=lambda o: json.dumps(o, default=str, ensure_ascii=False))


def _who(request) -> str:
    """Рабочее имя того, кто нажал: по подписи, а не из тела запроса."""
    u = request.get("owner_user") or {}
    full = (u.get("full_name") or f'{u.get("first_name", "")} {u.get("last_name", "")}').strip()
    return staff.display_name(request.get("owner_id"), full)


def _can(request) -> bool:
    import owner_routes
    return owner_routes._can_manage_users(int(request.get("owner_id") or 0))


async def _view(request) -> dict:
    return state.view(await state.load(), _who(request), _can(request))


async def _body(request) -> dict:
    try:
        b = await request.json()
    except Exception:                                        # noqa: BLE001
        raise core.Refuse("invalid_json", status=400) from None
    if not isinstance(b, dict):
        raise core.Refuse("invalid_json", status=400)
    return b


def safe(handler):
    """Один перевод отказов в ответы — для всех ручек."""
    @require_owner
    async def wrapped(request):
        try:
            return await handler(request)
        except core.Down:
            return _j({"error": "db"}, 503)
        except core.Stale as e:
            return _j({"error": "changed", "what": str(e), "state": await _view(request)}, 409)
        except core.Refuse as e:
            return _j({**e.more, "error": e.code, "at": e.at}, e.status)
    return wrapped


@safe
async def handle_state(request):
    return _j(await _view(request))


OP_ID = re.compile(r"[\w-]{8,64}")


@safe
async def handle_op(request):
    b = await _body(request)
    op_id = str(b.get("op_id") or "")
    if not OP_ID.fullmatch(op_id):
        raise core.Refuse("op_id", status=400)               # без него повтор записал бы второй раз
    args, seen = b.get("args") or {}, b.get("seen") or {}
    if not isinstance(args, dict) or not isinstance(seen, dict):
        raise core.Refuse("invalid_json", status=400)
    r = await ops.run(str(b.get("op") or ""), args, who=_who(request), uid=int(request.get("owner_id") or 0),
                      can_manage=_can(request), seen=seen, op_id=op_id)
    return _j(await _done(request, r))


async def _done(request, r: dict) -> dict:
    ev = r.pop("event", None)
    v = await _view(request)
    mine = next((h for h in v["history"] if ev and h["id"] == str(ev["_id"])), None)
    return {"ok": True, **r, "event": mine, "state": v}


@safe
async def handle_undo(request):
    b = await _body(request)
    op_id = str(b.get("op_id") or "")
    if not OP_ID.fullmatch(op_id):
        raise core.Refuse("op_id", status=400)
    r = await ops.undo(str(b.get("id") or ""), who=_who(request), uid=int(request.get("owner_id") or 0), op_id=op_id)
    return _j(await _done(request, r))


MONTH = re.compile(r"\d{4}-(0[1-9]|1[0-2])")


def _month(request) -> str:
    m = str(request.query.get("month") or "") or core.today()[:7]
    if not MONTH.fullmatch(m):
        raise core.Refuse("bad_month", status=400)
    return m


@safe
async def handle_history(request):
    if core.box("hub_events") is None:
        raise core.Down()
    return _j(await state.history(_month(request), str(request.query.get("key") or "")))


@safe
async def handle_ticket(request):
    b, pid = await state.load(), str(request.query.get("id") or "")
    if request.query.get("what") == "tracker":
        return _j(await hub_access.tracker_text(b, pid))
    return _j(await hub_access.ticket(b, pid, _can(request)))


@safe
async def handle_mileage(request):
    return _j(await state.mileage(await state.load(), _month(request)))


@safe
async def handle_payments(request):
    return _j(await state.payments(await state.load()))


def _span(request) -> tuple:
    a, b = str(request.query.get("from") or ""), str(request.query.get("to") or "")
    a = a or core.today()
    b = b or a
    if not state.is_day(a) or not state.is_day(b) or b < a or b > core.today() or ops.between(a, b) > 366:
        raise core.Refuse("bad_period", status=400)
    return a, b


@safe
async def handle_districts(request):
    if core.box("hub_events") is None:
        raise core.Down()
    return _j(await report.districts(*_span(request)))


@safe
async def handle_orders(request):
    if core.box("hub_events") is None:
        raise core.Down()
    code = str(request.query.get("area") or "")
    if code not in state.OID:
        raise core.Refuse("bad_area", status=400)
    return _j(await report.orders(*_span(request), code))


@safe
async def handle_photo_add(request):
    img, bad = photos.decode((await _body(request)).get("photo"))
    if bad or not img:
        raise core.Refuse(bad or "bad_photo", status=400)
    return _j({"ok": True, "id": await core.photo_add(img, int(request.get("owner_id") or 0))})


@safe
async def handle_photo(request):
    img = await core.photo_get(str(request.query.get("id") or ""))
    if not img:
        raise core.Refuse("no_photo", status=404)
    return web.Response(body=img, content_type="image/png" if img[:2] == b"\x89P" else "image/jpeg",
                        headers={**CORS_HEADERS, "Cache-Control": "private, max-age=86400"})


async def _start(app) -> None:
    try:
        await ops.lines_load()
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[hub] номера линий не прочитаны: {e}")


def setup(app) -> None:
    r = app.router
    for path, get, post in (("", handle_state, None), ("/op", None, handle_op), ("/undo", None, handle_undo),
                            ("/history", handle_history, None), ("/ticket", handle_ticket, None),
                            ("/mileage", handle_mileage, None), ("/payments", handle_payments, None),
                            ("/districts", handle_districts, None), ("/orders", handle_orders, None),
                            ("/photo", handle_photo, handle_photo_add)):
        r.add_route("OPTIONS", "/api/owner/hub" + path, get or post)
        if get:
            r.add_get("/api/owner/hub" + path, get)
        if post:
            r.add_post("/api/owner/hub" + path, post)
    app.on_startup.append(_start)
