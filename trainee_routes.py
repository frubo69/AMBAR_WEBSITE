"""Ручки ученика (STAR): завести, закрепить за наставником, выключить и вернуть
питание за день, сделать водителем. Что такое ученик и как лежат его деньги —
в trainee.py; «в архив уехавших» и «вернулся» — общие ручки «Зарплат»
(finance_routes.handle_pay_archive / handle_pay_return), они знают про ученика.

  GET  /api/owner/trainee?name=         страница ученика: наставник, район, дни
  POST /api/owner/trainee/add           {name, day?, mentor?, district?, month?, as}
  POST /api/owner/trainee/set           {name, mentor?, district?, day?, month?, as}
  POST /api/owner/trainee/meal          {name, day, on, as}
  POST /api/owner/trainee/promote       {name, district, car?, month?, as}

Ответы без единого telegram id.
"""
from __future__ import annotations

import logging
import re
import secrets
from datetime import datetime, timedelta, timezone

from aiohttp import web

import db
import backdate
import config_staff as staff
import finance_pay as pay
import trainee
from config_offices import OFFICE_IDS, OFFICE_CODES, OFFICE_NAMES
from owner_auth import require_owner, CORS_HEADERS

log = logging.getLogger("trainee")


def _json(data, status=200):
    import json
    return web.json_response(data, status=status, headers=CORS_HEADERS,
                             dumps=lambda o: json.dumps(o, default=str))


async def _opt(request):
    return web.Response(status=204, headers=CORS_HEADERS)


def _who(body: dict) -> str:
    return str(body.get("as") or "").strip()[:40]


def _month(body: dict) -> str:
    m = str(body.get("month") or "").strip()
    return m if re.match(r"^\d{4}-(0[1-9]|1[0-2])$", m) else trainee.today()[:7]


async def _book(month: str) -> dict | None:
    """Книга месяца после правки — тем же ответом, что у ручек «Зарплат»:
    ведомость на экране обновляется без второго запроса."""
    try:
        import finance_routes as fin
        return await fin.build(month)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[trainee] книга {month} не собрана: {e}")
        return None


async def _touch(day: str) -> None:
    """Питание дня поменялось — закрытие месяца и переносы следующих считаются
    заново, как от любой записи в месяц."""
    try:
        import finance_routes as fin
        await fin._touch(day[:7])
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[trainee] переносы {day[:7]} не сброшены: {e}")


async def _doc(name: str) -> dict | None:
    return next((d for d in await db.fin_people_get() if str(d.get("_id") or "") == name), None)


def _where(mentor: str, district: str) -> tuple:
    """Наставник и район из запроса: (наставник, район, ошибка). С наставником
    район — его (ученик ходит за ним), и он же остаётся запасным, если
    наставника уберут из реестра. Без наставника район выбирают руками."""
    mentor, district = str(mentor or "").strip(), str(district or "").strip()
    if mentor:
        if mentor not in staff.driver_names():               # только те, кто сейчас на работе
            return "", "", "unknown_mentor"
        return mentor, staff.district_map().get(mentor) or "", ""
    if district not in OFFICE_IDS:
        return "", "", "unknown_district"
    return "", district, ""


@require_owner
async def handle_card(request):
    """GET ?name= — страница ученика."""
    name = str(request.query.get("name") or "").strip()[:40]
    c = await trainee.card(name) if name else None
    if not c:
        return _json({"error": "unknown_trainee"}, 404)
    return _json({"ok": True, "trainee": c})


@require_owner
async def handle_add(request):
    """POST {name, day?, mentor?, district?, month?, as} — завести ученика.

    day — день приезда (по умолчанию сегодня); питание идёт с него, но не
    раньше сегодняшнего: прошедшие дни уже собраны и не досчитываются. Нужен
    наставник (водитель, который сейчас на работе) или район. Имя должно быть
    новым для всей команды — см. trainee.name_taken."""
    try:
        body = await request.json()
    except Exception:                                        # noqa: BLE001
        return _json({"error": "invalid_json"}, 400)
    name = re.sub(r"\s+", " ", str(body.get("name") or "")).strip()[:40]
    if len(name) < 2:
        return _json({"error": "bad_name"}, 400)
    today = trainee.today()
    day = str(body.get("day") or "")[:10] or today
    if not pay._day(day):
        return _json({"error": "bad_day"}, 400)
    mentor, district, err = _where(body.get("mentor"), body.get("district"))
    if err:
        return _json({"error": err}, 400)
    try:
        await staff.sync()
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[trainee] реестр не перечитан: {e}")
    taken = trainee.name_taken(name, await db.fin_people_get())
    if taken:
        return _json({"error": "name_taken", "whose": taken}, 409)
    who = _who(body)
    await db.fin_person_set(name, {
        "role": trainee.ROLE, "hidden": False, "by": who,
        "work": [{"from": day, "to": "", "tr": True}],
        "trainee": {"mentor": mentor, "district": district, "since": max(day, today),
                    "by": who, "at": datetime.now(timezone.utc).isoformat()}})
    await trainee.sync(name)
    log.info(f"[trainee] заведён {name} · с {day} · "
             f"{('наставник ' + mentor) if mentor else OFFICE_CODES.get(district, district)} · {who or '—'}")
    return _json({"ok": True, "trainee": await trainee.card(name), "book": await _book(_month(body))})


@require_owner
async def handle_set(request):
    """POST {name, mentor?, district?, day?, month?, as} — сменить наставника
    или район (mentor пустой — без наставника, тогда нужен district) и/или
    поправить день приезда (day). Сегодняшнее питание переходит за новым
    районом сразу, прошедшие дни остаются, где были. День приезда позже
    прежнего убирает питание дней до него."""
    try:
        body = await request.json()
    except Exception:                                        # noqa: BLE001
        return _json({"error": "invalid_json"}, 400)
    name = str(body.get("name") or "").strip()[:40]
    doc = await _doc(name)
    if not doc or doc.get("role") != trainee.ROLE:
        return _json({"error": "unknown_trainee"}, 404)
    who = _who(body)
    fields: dict = {"by": who}
    if "mentor" in body or "district" in body:
        mentor, district, err = _where(body.get("mentor"), body.get("district"))
        if err:
            return _json({"error": err}, 400)
        fields["trainee"] = {**(doc.get("trainee") or {}), "mentor": mentor, "district": district}
    if body.get("day"):
        day = str(body.get("day") or "")[:10]
        work = pay.work_clean(doc.get("work"))
        if not pay._day(day) or not work or work[-1]["to"] or not work[-1].get("tr"):
            return _json({"error": "bad_day"}, 400)          # день приезда правят, пока он ученик
        work, err = pay.work_apply(work, "set", i=len(work) - 1, a=day, b="")
        if err:
            return _json({"error": err}, 400)
        fields["work"] = work
    await db.fin_person_set(name, fields)
    await trainee.sync(name, who=who)
    t = fields.get("trainee")
    log.info(f"[trainee] {name}:"
             + (f" наставник {t['mentor']}" if t and t["mentor"] else "")
             + (f" район {OFFICE_CODES.get(t['district'], '')}" if t and not t["mentor"] else "")
             + (f" приехал {fields['work'][-1]['from']}" if "work" in fields else "")
             + f" · {who or '—'}")
    return _json({"ok": True, "trainee": await trainee.card(name), "book": await _book(_month(body))})


@require_owner
async def handle_meal(request):
    """POST {name, day, on, as} — питание ученика за день: on false — выключить
    (за день ничего не начислено), true — вернуть. Только день, за который у
    него есть запись ученика. Прошедший день — «правка задним числом»."""
    try:
        body = await request.json()
    except Exception:                                        # noqa: BLE001
        return _json({"error": "invalid_json"}, 400)
    name = str(body.get("name") or "").strip()[:40]
    day = str(body.get("day") or "")[:10]
    if not name or not pay._day(day) or "on" not in body:
        return _json({"error": "bad_request"}, 400)
    on, who = bool(body.get("on")), _who(body)
    if on:
        ok = await db.trainee_day_set(day, name, unset=["meal_off", "meal_off_by", "meal_off_at"])
    else:
        ok = await db.trainee_day_set(day, name, {"meal_off": True, "meal_off_by": who,
                                                  "meal_off_at": datetime.now(timezone.utc).isoformat()})
    if not ok:
        return _json({"error": "no_day"}, 404)
    await _touch(day)
    log.info(f"[trainee] {name} {day}: питание {'возвращено' if on else 'выключено'} · {who or '—'}")
    await backdate.notify(day, who, "питание ученика",
                          f"{name} — {'возвращено' if on else 'выключено'}, {trainee.MEAL} AED")
    return _json({"ok": True, "trainee": await trainee.card(name)})


async def promote(name: str, district: str, car: str, who: str, by: int = 0) -> dict:
    """Само повышение (handle_promote) — одним путём для «Зарплат» и «Районов».
    Отказ — {error, status}."""
    import owner_routes as own
    if district not in OFFICE_IDS:
        return {"error": "unknown_district", "status": 400}
    today = trainee.today()
    doc = await _doc(name)
    if not doc or doc.get("role") != trainee.ROLE or not trainee.is_now(doc, today):
        return {"error": "not_trainee", "status": 409}
    try:
        await staff.sync(force=True)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[trainee] реестр не перечитан: {e}")
    if name in own._roster_names():
        return {"error": "name_taken", "whose": "driver", "status": 409}
    if car and not any(c["_id"] == car for c in await own._fleet()):
        return {"error": "unknown_car", "status": 404}
    now = datetime.now(timezone.utc)
    # Периоды: учеником по сегодня, водителем с сегодня.
    work = pay.work_clean(doc.get("work"))
    last = work[-1]
    if last["from"] and last["from"] >= today:
        work = work[:-1] + [{"from": today, "to": ""}]
    else:
        work = work[:-1] + [{**last, "to": today}, {"from": today, "to": ""}]
    work = pay.work_clean(work)
    err = pay.work_error(work)
    if err:
        return {"error": err, "status": 400}
    # 1. Сегодняшняя запись дня — сначала она: круг записей (trainee.sync)
    #    увидит уже не запись ученика и ничего с ней не сделает.
    row = await db.get_driver_day(today, name) or {}
    if row.get("trainee"):
        unset = ["trainee", "district", "mentor", "meal_off", "meal_off_by", "meal_off_at"]
        await db.trainee_day_set(today, name, {"promoted_at": now.isoformat()},
                                 unset=unset + (["working"] if row.get("meal_off") else []))
    # 2. Человек: периоды, роль снята, история ученичества остаётся.
    was_at = trainee.district_of(doc)
    await db.fin_person_set(name, {
        "work": work, "by": who,
        "trainee": {**(doc.get("trainee") or {}), "district": was_at, "promoted": today,
                    "promoted_by": who, "promoted_at": now.isoformat()}},
        unset=["role", "manual"])
    # 3. Реестр водителей.
    await db.driver_add(name, district, by)
    await staff.sync(force=True)
    out = {"ok": True, "name": name, "district": district, "district_code": OFFICE_CODES.get(district, ""),
           "district_name": OFFICE_NAMES.get(district, district), "day": today,
           "car": "", "car_error": "", "link": "", "code": "", "until": ""}
    # 4. Машина — свободная; заняли, пока выбирали, — скажем, не отменяя повышение.
    if car:
        try:
            out["car_error"] = await own._car_assign(car, name, "take", "", by)
            out["car"] = "" if out["car_error"] else car
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[trainee] машина {name}: {e}")
            out["car_error"] = "failed"
    # 5. Ссылка для входа — тем же кодом, что выдаёт «Телефоны водителей».
    try:
        code = "".join(secrets.choice(own._CODE_ABC) for _ in range(8))
        await db.set_driver_code(name, code, by)
        await staff.sync(force=True)
        out.update(code=code, link=own._invite_link(await own._driver_bot_username(), code),
                   until=(now + timedelta(days=own.CODE_TTL_DAYS)).isoformat())
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[trainee] ссылка {name}: {e}")
    await trainee.sync_safe(name)
    log.info(f"[trainee] {name} стал водителем · {OFFICE_CODES.get(district)}"
             + (f" · машина {car}" if out["car"] else "") + f" · {who or '—'}")
    return out


@require_owner
async def handle_promote(request):
    """POST {name, district, car?, month?, as} — ученик стал водителем, с
    сегодняшнего дня и одним действием:

      • период ученика закрыт сегодняшним днём, обычный открыт с него же
        (учеником не пробыл и дня — остаётся один обычный период);
      • роль ученика снята, человек заведён в реестр водителей в district —
        с этого момента он в районе, в бригаде у оператора и в «Водителях»;
      • сегодняшняя запись дня перестаёт быть записью ученика: «дома», 40,
        пока не отметят на смене (выключенный день остаётся без отметки);
      • car — свободная машина из списка, если выбрали;
      • ссылка для входа в приложение водителя — как у всех (owner_routes).

    Машина не закрепилась или ссылка не выдалась — повышение уже состоялось:
    car_error / link пустой, остальное доделывают в «Кто на каком районе»."""
    try:
        body = await request.json()
    except Exception:                                        # noqa: BLE001
        return _json({"error": "invalid_json"}, 400)
    out = await promote(str(body.get("name") or "").strip()[:40], str(body.get("district") or "").strip(),
                        str(body.get("car") or "").strip(), _who(body), request.get("owner_id") or 0)
    if out.get("error"):
        return _json(out, out.pop("status"))
    import owner_routes as own
    out["book"] = await _book(_month(body))
    try:
        out["staff"] = await own._staff_payload()
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[trainee] штат после повышения не собран: {e}")
    return _json(out)


def setup(app):
    r = app.router
    routes = (
        ("/api/owner/trainee", handle_card, "GET"),
        ("/api/owner/trainee/add", handle_add, "POST"),
        ("/api/owner/trainee/set", handle_set, "POST"),
        ("/api/owner/trainee/meal", handle_meal, "POST"),
        ("/api/owner/trainee/promote", handle_promote, "POST"),
    )
    for path, handler, method in routes:
        r.add_route("OPTIONS", path, _opt)
        r.add_route(method, path, handler)
    log.info("[trainee] routes mounted")
