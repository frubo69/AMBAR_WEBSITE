"""Ревизия у водителя — самопроверка района (владелец, 20 дек 2026: «приведи
интерфейсы, поведение программы к тому состоянию, которое сейчас у старшего…
Ревизия водителей не должна влиять на склад никаким образом. Она просто должна
оповещать старшего, что ревизия была проведена, и её нужно просто проверить,
посмотреть. На это должен быть отдельный алерт в чек-листе… точно так же должна
быть опция „Отменить ревизию“. Точно так же они смогут просматривать свои
подходы»).

Считает она так же, как ревизия старшего: те же строки, вердикты, подходы и
остановка на чужой полке — ядром stock_routes.audit_*. Отличия:

  • это отдельная запись, а не общая со старшим: свой ключ («2026-12-20.d01»,
    db.audit_is_driver) и свои коллекции. Две ревизии района — старшего и
    водителя — идут порознь и друг друга не видят;
  • склад она не меняет: завершение записывает итог и больше ничего — ни снимка
    склада (stock_counts), ни списаний, ни переездов, ни отметок у кодов. И
    решений в ней нет: недостача и излишек здесь — то, что увидела камера;
  • район — только свой: берётся из входа водителя (request["driver"]), а не из
    запроса. Одна на всех водителей района; в подходах видно, кто сканировал;
  • денег водитель не видит: ни закупки, ни прайса, ни суммы недостачи;
  • по завершении старшему уходит сообщение (AMBAR STAR, событие stock.audit), а
    в чек-листе встаёт строка «Проверить саморевизию» — и стоит, пока он не
    откроет отчёт и не нажмёт «Проверено» (closed_at, stock_routes.handle_audit_seen).

Раз в неделю, с понедельника, она обязательна — см. «саморевизия по
понедельникам» ниже. С 10 по 20 дек 2026 ревизия у водителей была выключена (см. on).
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from aiohttp import web

import bizday
import db
import stock_routes as SR
from config_offices import OFFICE_IDS, OFFICE_CODES, OFFICE_NAMES

log = logging.getLogger(__name__)

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, X-Ambar-Test",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
}
_TELLS: set = set()          # отчёты в пути: держим ссылку, пока задача не кончится
# Вид страницы водителя, который умеет нынешний лист. Страница, открытая до 20
# дек 2026, номера не называет, и кнопка «Ревизия» у неё остаётся неактивной,
# какой и была: прежний экран показал бы новый лист как попало.
PAGE = "2"


def on() -> bool:
    """Включена ли ревизия у водителей. С 10 дек 2026 была выключена (владелец:
    «все что касается ревизий у водителей сейчас отключаем»): она писала снимок
    склада, а проходы бросали незавершёнными. 20 дек 2026 возвращена — склад она
    больше не трогает. AMBAR_DRIVER_AUDIT=0 выключает снова: кнопка на «Товаре»
    остаётся на месте неактивной (off в /brief), а ручки отвечают audit_off."""
    return os.getenv("AMBAR_DRIVER_AUDIT", "1").strip() != "0"


async def refuse(request, *, sheet: bool = False, status: int = 200):
    """Отказ водителю, пока его ревизия выключена. sheet — вместе с листом:
    открытая страница кладёт ответ «Завершить» и «Отменить» на место листа и
    без него осталась бы с пустым экраном."""
    body = {"ok": False, "error": "audit_off"}
    if sheet:
        district, key, _ = await _where(request)
        if district:
            body.update(await _full(district, key))
    return _json(body, status)


def _json(data, status: int = 200):
    return web.json_response(data, status=status, headers=CORS_HEADERS,
                             dumps=lambda o: json.dumps(o, default=str))


# ── какая ревизия сейчас ─────────────────────────────────────────────────────
def _live(a: dict) -> bool:
    """Начата и не отменена: идёт или завершена."""
    return bool(a.get("started_at")) and (bool(a.get("finished_at")) or not a.get("dropped_at"))


def _next_key(rows: list, today: str) -> str:
    """Ключ новой ревизии района: день и номер через d. rows — ревизии водителей
    района, свежие первыми. Отменённый заход в хвосте дня отдаёт свой номер
    новому: его сканы уже в архиве, а пометку снимет SR.audit_start."""
    свои = [r for r in rows if SR._day_of(r.get("day") or "") == today]
    if свои and not _live(свои[0]):
        return str(свои[0]["day"])
    n = max([0] + [int(k[12:]) for k in (str(r.get("day") or "") for r in свои) if k[12:].isdigit()])
    return f"{today}.d{n + 1:02d}"


async def _current(district: str) -> tuple:
    """(ключ, запись) — ревизия, которая у водителей района на экране.

    Незавершённая остаётся текущей, пока её не завершат или не отменят: смена
    идёт через десять утра, где кончаются учётные сутки, и начатый ночью проход
    не должен пропадать с экрана. Завершённая — до конца своих суток: видно, чем
    кончилась, и её можно возобновить. Дальше — «не начата», на новом ключе."""
    rows = await db.driver_audits_of(district)
    today = SR._biz_day()
    a = next((r for r in rows if _live(r)), None)
    if a and (not a.get("finished_at") or SR._day_of(a["day"]) == today):
        return str(a["day"]), a
    return _next_key(rows, today), {}


async def _where(request, body: dict = None) -> tuple:
    """(район, ключ, запись) водителя. Район — из его входа: выбрать чужой ему
    нечем. Ключ называет страница (day листа, который на экране): пока её
    держали открытой, другой водитель мог завершить эту ревизию и начать новую,
    и скан со старого экрана в новую попасть не должен. Ключа нет или такой
    записи у района нет — текущая."""
    district = (request["driver"].get("district") or "").strip()
    if district not in OFFICE_IDS:
        return "", "", {}
    key = str((body if body is not None else request.query).get("day") or "").strip()
    if db.audit_is_driver(key):
        a = await db.audit_get(district, key)
        if a:
            return district, key, a
    return (district, *await _current(district))


# ── саморевизия по понедельникам ─────────────────────────────────────────────
# Владелец, 20 дек 2026: «каждый понедельник теперь водители обязаны делать
# саморевизию. Первый, кто открыл смену на районе, освобождается от этой
# ответственности… И у второго и у третьего будет смена заблокирована, пока хотя
# бы один из них не проведёт эту ревизию». С чего начинаем — в тот же день:
# «давай с этого понедельника… это вот коснётся только водителей на B1 и B3… А со
# следующей недели уже всех районов это коснётся».
#
# Здесь — за какую неделю район её должен и проведена ли. Кого она держит перед
# открытием смены, решает driver_routes._self_audit.
WEEKLY_FROM = {"B1": "2026-12-21", "B3": "2026-12-21"}
WEEKLY_ALL = "2026-12-28"
# Неделя саморевизии — с шести утра понедельника: воскресная смена к шести
# кончилась, и посчитанное ещё на ней — за прошлую неделю.
WEEKLY_HOUR = 6


def _monday(day: str) -> datetime:
    """Начало (10:00) понедельника той недели, где учётные сутки day."""
    d = bizday.day_start(day)
    return d - timedelta(days=d.weekday())


def _utc(t: datetime) -> str:
    """Момент так же, как лежит finished_at: ISO, UTC — сравнивается строкой."""
    return t.astimezone(timezone.utc).isoformat()


def weekly_due(district: str, day: str) -> str:
    """Понедельник, за который район должен саморевизию в учётные сутки day.
    Пусто — не должен: правило до района ещё не дошло или ревизия выключена.

    Не провели в понедельник — должны и во вторник, и дальше, пока не проведут;
    со следующего понедельника — новая."""
    if not on() or district not in OFFICE_IDS:
        return ""
    mon = _monday(day).strftime("%Y-%m-%d")
    return mon if mon >= WEEKLY_FROM.get(OFFICE_CODES.get(district, ""), WEEKLY_ALL) else ""


async def weekly_done(day: str, district: str = "") -> dict:
    """{район: ревизия} — где за неделю суток day саморевизия проведена. Идёт в
    зачёт любая завершённая ревизия водителей района, кто бы из них её ни вёл.
    Ревизия старшего — другая запись и саморевизии не заменяет."""
    mon = _monday(day)
    rows = await db.driver_audits_done(_utc(mon.replace(hour=WEEKLY_HOUR)),
                                       _utc(mon + timedelta(days=7)), district)
    return {r["district"]: r for r in rows}


async def weekly_state(district: str, day: str) -> dict | None:
    """Саморевизия района для экрана водителя. need — ещё не проведена: idle —
    не начата, running — идёт, by и at — кто начал и когда. Проведена — кто и
    когда завершил; проведена раньше этих суток — None, говорить не о чем. None и
    там, где нет ни одной бутылки с кодом: начать такую ревизию нельзя, и смена
    была бы заперта навсегда."""
    where = {"code": OFFICE_CODES.get(district, ""), "name": OFFICE_NAMES.get(district, district)}
    a = (await weekly_done(day, district)).get(district)
    if a:
        if str(a["finished_at"]) < _utc(bizday.day_start(day).replace(hour=WEEKLY_HOUR)):
            return None
        return {**where, "need": False, "state": "done",
                "by": a.get("finished_by_name") or "", "at": a["finished_at"]}
    _, a = await _current(district)
    идёт = bool(a) and not a.get("finished_at")
    if not идёт and not await db.qr_any(district):
        return None
    return {**where, "need": True, "state": "running" if идёт else "idle",
            "by": (a.get("started_by_name") or "") if идёт else "",
            "at": (a.get("started_at") or "") if идёт else ""}


# ── лист без денег ───────────────────────────────────────────────────────────
ROW = ("id", "name", "no", "unit", "expected", "coded", "actual", "diff", "noqr",
       "other", "other_from", "zero", "missing")


def _view(a: dict) -> dict:
    """Состояние ревизии без денег: суммы недостачи и закупка — не водителю."""
    v = SR._audit_view(a)
    short, over = v.get("short") or {}, v.get("over") or {}
    return {
        "state": v["state"], "date": v["date"],
        "started_at": v["started_at"], "started_by": v["started_by"],
        "finished_at": v["finished_at"], "finished_by": v["finished_by"],
        "closed_at": v["closed_at"], "note": v["note"], "alien": v["alien"],
        "short": [{"id": l.get("id"), "name": l.get("name", ""), "qty": l.get("qty"),
                   "unit": l.get("unit") or 1} for l in short.get("lines") or []],
        "over": [{"id": l.get("id"), "name": l.get("name", ""), "qty": l.get("qty"),
                  "unit": l.get("unit") or 1, "written": l.get("written") or 0, "sold": l.get("sold") or 0,
                  "back": l.get("back") or 0, "back_date": l.get("back_date") or "",
                  "codes": [{k: c.get(k) for k in ("verdict", "home_code", "qty", "ses") if c.get(k)}
                            for c in l.get("codes") or [] if c.get("verdict") != "back"]}
                 for l in over.get("lines") or []],
    }


def _sheet(sh: dict, a: dict) -> dict:
    """Лист для водителя — тот же, что у старшего (SR.audit_sheet), без денег."""
    t = sh.get("totals") or {}
    return {
        "district": sh.get("district"), "district_code": sh.get("district_code", ""),
        "district_name": sh.get("district_name", ""), "day": sh.get("day"),
        "coded": sh.get("coded") or 0,
        "rows": [{k: r[k] for k in ROW if k in r} for r in sh.get("rows") or []],
        "totals": {k: t.get(k) or 0 for k in ("positions", "scan_qty")},
        "scan": {k: (sh.get("scan") or {}).get(k) or 0 for k in ("total", "odd")},
        "sessions": sh.get("sessions") or [],
        "audit": _view(a),
    }


async def _full(district: str, key: str) -> dict:
    sh = await SR.audit_sheet(district, key)
    a = await db.audit_get(district, key) or {}
    if not a.get("finished_at"):
        return _sheet(sh, a)
    # Завершена — лист несёт и отчёт: подход и район чужой бутылки в излишке,
    # коды не из реестра — как в отчёте старшего.
    _, где = await SR._audit_sessions(district, key, a)
    out = _sheet(sh, {**a, "over": SR._over_where(a.get("over"), где)})
    if a.get("alien"):
        out["audit"]["alien_codes"] = (await SR._audit_alien(district, key) or {}).get("codes") or []
    return out


async def _answer(district: str, key: str, st: int, res: dict):
    """Ответ действию вместе с листом: экран сразу показывает, чем кончилось."""
    return _json({"ok": st == 200, **({} if st == 200 else {"error": res.get("error")}),
                  **(await _full(district, key))})


# ── действия ─────────────────────────────────────────────────────────────────
def _district_lock(district: str) -> asyncio.Lock:
    """Начать и начать новую — по одному на район: два водителя, нажавшие разом,
    попадают в одну ревизию, а не заводят две."""
    return SR._audit_lock(district, "driver")


async def finish(district: str, key: str, by: int, who: str, note: str = "") -> tuple:
    """(код, ответ). Завершить ревизию водителя: записать, что увидела камера.

    Склад не трогаем: снимка нет, «числится» остаётся каким было. Строки и
    разбор — те же, что при завершении у старшего (SR._audit_finish)."""
    async with SR._audit_lock(district, key):
        a = await db.audit_get(district, key) or {}
        if a.get("finished_at"):
            return 409, {"error": "finished"}
        if not _live(a):
            return 409, {"error": "not_started"}
        await SR._audit_recode(district, key)
        await SR._audit_refresh_alien(district, key, a)
        lines, counted = await SR._audit_lines(district, key)
        total = int((await db.audit_scan_stats(district, key)).get("total") or 0)
        # Ни одного скана при непустой полке — пустой заход: старшему ушло бы
        # «не хватает всего района». Бросить его — «Отменить ревизию».
        if not total and sum(float(l.get("coded") or 0) for l in lines) > 0:
            return 409, {"error": "no_scans"}
        codes = await db.audit_scan_codes(district, key)
        try:
            back = await SR._audit_back(district, key, codes)
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[audit] {district} {key}: найденные из прежней недостачи не прочитаны: {e}")
            back = {}
        try:
            held = sorted(await SR._audit_held(district, key)) if counted else []
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[audit] {district} {key}: чужие коды снимка не прочитаны: {e}")
            held = []
        tot, short, over, alien = SR._audit_verdicts(lines, codes, back, held)
        await db.audit_set(district, key, {
            "finished_at": datetime.now(timezone.utc).isoformat(), "finished_by": int(by or 0),
            "finished_by_name": str(who or "").strip()[:60], "finished_kind": "driver",
            "finished_note": str(note or "").strip()[:300],
            "short": short, "over": over, "alien": alien,
            "result": {**tot, "scan_qty": total, "counted": counted},
            "lines": [{k: l.get(k, d) for k, d in (
                ("id", ""), ("expected", 0), ("coded", 0), ("actual", 0), ("diff", 0), ("noqr", 0),
                ("loss", 0), ("went", 0), ("guard", 0), ("wait", 0), ("wait0", 0),
                ("other", 0), ("other_from", ""), ("open", 0))} for l in lines],
            **({"back": back} if back else {}), **({"held": held} if held else {})})
    log.info(f"[audit] {district} {key}: водитель {who or '—'} завершил — не хватает {tot['short_qty']}, "
             f"излишек {tot['over_qty']}, не в реестре {alien}, сканом {total}; склад не менялся")
    return 200, {"ok": True}


async def reopen(district: str, key: str, by_name: str) -> tuple:
    """(код, ответ). Вернуть завершённую в работу: сканы на месте, счёт идёт с
    того, где остановились. Откатывать нечего — завершение ничего, кроме самой
    записи, не меняло. Строка в чек-листе старшего встанет снова, когда её
    завершат заново."""
    async with SR._audit_lock(district, key):
        a = await db.audit_get(district, key) or {}
        if not a.get("finished_at"):
            return 409, {"error": "not_finished"}
        if (await _current(district))[0] != key:     # район уже считают заново
            return 409, {"error": "not_last"}
        await db.audit_unset(district, key, [
            "finished_at", "finished_by", "finished_by_name", "finished_kind", "finished_note",
            "closed_at", "closed_by", "closed_by_name", "short", "over", "alien", "result",
            "lines", "back", "held"])
        await db.audit_set(district, key, {
            "reopened_at": datetime.now(timezone.utc).isoformat(), "reopened_by_name": by_name,
            "reopens": int(a.get("reopens") or 0) + 1})
        await SR._audit_recode(district, key)        # пока была завершена, коды могли удалить и вернуть
    log.info(f"[audit] {district} {key}: водитель {by_name or '—'} возобновил")
    return 200, {"ok": True}


async def restart(district: str, by: int, by_name: str) -> tuple:
    """(код, ответ с ключом). Новая ревизия после завершённой — новой записью:
    прежняя остаётся со своим отчётом."""
    async with _district_lock(district):
        key, a = await _current(district)
        if a and not a.get("finished_at"):
            return 409, {"error": "not_finished", "day": key}
        key = _next_key(await db.driver_audits_of(district), SR._biz_day())
        st, res = await SR.audit_start(district, key, by, by_name)
    return st, {**res, "day": key}


# ── ручки (обёрнуты require_driver и _no_test в driver_routes) ──────────────
async def _body(request) -> dict:
    try:
        b = await request.json()
        return b if isinstance(b, dict) else {}
    except Exception:                               # noqa: BLE001
        return {}


def _uid(request) -> int:
    return int(request["tg"].get("id") or 0)


async def handle_state(request):
    """GET ?day= — лист ревизии своего района: состояние, позиции, подходы."""
    district, key, _ = await _where(request)
    if not district:
        return _json({"error": "no_district"}, 409)
    return _json(await _full(district, key))


async def handle_brief(request):
    """GET — только состояние, для кнопки на «Товаре»: лист считается тяжело,
    а кнопка перерисовывается при каждом опросе вкладки."""
    district = (request["driver"].get("district") or "").strip()
    if district not in OFFICE_IDS:
        return _json({"state": "none"})
    key, a = await _current(district)
    st = SR._audit_view(a)["state"]
    n = (await db.audit_scan_stats(district, key)).get("total", 0) if st == "running" else 0
    # off — кнопка на месте, но неактивна: выключена (on) или страница старая (PAGE).
    return _json({"state": st, "district_code": OFFICE_CODES.get(district, ""),
                  "district_name": OFFICE_NAMES.get(district, district), "scans": int(n or 0),
                  "off": not on() or request.query.get("v") != PAGE})


async def handle_start(request):
    """POST — начать ревизию своего района или продолжить начатую. Завершённую
    не трогает: её возобновляют или начинают новую."""
    b = await _body(request)
    district, key, _ = await _where(request, b)
    if not district:
        return _json({"error": "no_district"}, 409)
    async with _district_lock(district):
        key, a = await _current(district)            # пока ждали, мог начать другой водитель
        st, res = ((409, {"error": "finished"}) if a.get("finished_at") else
                   await SR.audit_start(district, key, _uid(request), request["driver"]["name"]))
    return await _answer(district, key, st, res)


async def handle_restart(request):
    """POST — новая ревизия района после завершённой."""
    district, _, _ = await _where(request, {})
    if not district:
        return _json({"error": "no_district"}, 409)
    st, res = await restart(district, _uid(request), request["driver"]["name"])
    return await _answer(district, res["day"], st, res)


async def handle_reopen(request):
    """POST {day} — возобновить завершённую."""
    district, key, _ = await _where(request, await _body(request))
    if not district:
        return _json({"error": "no_district"}, 409)
    st, res = await reopen(district, key, request["driver"]["name"])
    return await _answer(district, key, st, res)


async def handle_scan_state(request):
    """GET ?day= — что уже насчитал проход: камера открывается с этого счёта."""
    district, key, _ = await _where(request)
    if not district:
        return _json({"error": "no_district"}, 409)
    return _json(await SR.audit_scan_state(district, key))


def _closed(a: dict) -> str:
    """Почему в эту ревизию больше не сканируют; пусто — сканируют."""
    return "finished" if a.get("finished_at") else "" if _live(a) else "not_started"


async def handle_scan(request):
    """POST {code, day, ses, rid} — бутылка в проход. Вердикт — сервера, как у
    старшего. Отказ — 200 с ok: false: страница не повторяет такой скан. rid —
    метка этого скана: его повтор с телефона не «уже посчитана» (SR.audit_scan)."""
    b = await _body(request)
    district, key, a = await _where(request, b)
    if not district:
        return _json({"ok": False, "error": "no_district"})
    code = SR.audit_code(b.get("code"))
    if not code:
        return _json({"ok": False, "error": "empty_code"})
    if _closed(a):
        return _json({"ok": False, "error": _closed(a)})
    return _json(await SR.audit_scan(district, key, code, _uid(request), request["driver"]["name"],
                                     str(b.get("ses") or ""), str(b.get("rid") or "")))


async def handle_undo(request):
    """POST {code, day} — убрать бутылку, записанную зря, пока ревизия идёт."""
    b = await _body(request)
    district, key, a = await _where(request, b)
    if not district:
        return _json({"ok": False, "error": "no_district"})
    if _closed(a):
        return _json({"ok": False, "error": _closed(a)})
    return _json(await SR.audit_scan_undo(district, key, SR.audit_code(b.get("code"))))


async def handle_foreign_drop(request):
    """POST {home, day} — считали чужую полку: убрать её сканы из прохода."""
    b = await _body(request)
    district, key, a = await _where(request, b)
    if not district:
        return _json({"ok": False, "error": "no_district"})
    if _closed(a):
        return _json({"ok": False, "error": _closed(a)})
    st, res = await SR.audit_foreign_drop(district, key, str(b.get("home") or "").strip(),
                                          request["driver"]["name"])
    return _json(res if st == 200 else {"ok": False, **res})


async def handle_cancel(request):
    """POST {day} — отменить начатую и недоделанную: сканы уходят в архив,
    старшему — сообщение, что успели насчитать."""
    district, key, _ = await _where(request, await _body(request))
    if not district:
        return _json({"ok": False, "error": "no_district"})
    async with SR._audit_lock(district, key):
        st, res = await SR.audit_cancel(district, key, _uid(request), request["driver"]["name"])
    # На экране после отмены — не пустой лист отменённой, а «не начата» или
    # прежняя ревизия этих суток, если была: как у старшего (db.audit_pick).
    return await _answer(district, (await _current(district))[0], st, res)


async def handle_finish(request):
    """POST {day, note?} — завершить. Старшему — сообщение и строка в чек-листе."""
    b = await _body(request)
    district, key, _ = await _where(request, b)
    if not district:
        return _json({"ok": False, "error": "no_district"})
    who = request["driver"]["name"]
    st, res = await finish(district, key, _uid(request), who, str(b.get("note") or ""))
    if st == 200:
        t = asyncio.create_task(tell(district, key, await db.audit_get(district, key) or {}, who))
        _TELLS.add(t)
        t.add_done_callback(_TELLS.discard)
    return await _answer(district, key, st, res)


# ── сообщение старшему ───────────────────────────────────────────────────────
def _q(qty, unit) -> str:
    """Количество словами склада: бутылки, у пива коробки (0,5 — двенадцать банок)."""
    s = str(SR._num(qty or 0)).replace(".", ",")
    return f"{s} {'кор' if (unit or 1) > 1 else 'бут'}"


def _codes(n: int) -> str:
    n = int(n or 0)
    k = n % 100
    w = "кодов" if 11 <= k <= 19 else "код" if k % 10 == 1 else "кода" if 2 <= k % 10 <= 4 else "кодов"
    return f"{n} {w}"


def owner_text(a: dict, driver: str) -> str:
    """Старшему — Markdown, как остальные сообщения AMBAR STAR."""
    from owner_routes import _md
    district = a.get("district") or ""
    where = f"{OFFICE_CODES.get(district, '')} {OFFICE_NAMES.get(district, district)}".strip()
    res = a.get("result") or {}
    m = SR._minutes_between(a.get("started_at"), a.get("finished_at"))
    out = [f"📋 *Саморевизия — {_md(where)}*",
           _md(f"Провёл {driver} · отсканировано {int(res.get('scan_qty') or 0)}" + (f" · {m} мин" if m else ""))]
    short, over = a.get("short") or {}, a.get("over") or {}
    short_rows = [f"{l.get('name', '')} — {_q(l.get('qty'), l.get('unit'))}" for l in short.get("lines") or []]
    over_rows = []
    for l in over.get("lines") or []:
        homes = sorted({c.get("home_code") for c in l.get("codes") or []
                        if c.get("verdict") == "other" and c.get("home_code")})
        why = []
        if homes:
            why.append("числился за " + ", ".join(homes))
        if l.get("written"):
            why.append("была списана" if l["written"] == 1 else f"было списано {l['written']}")
        if l.get("sold"):
            why.append("ушла с заказом" if l["sold"] == 1 else f"ушли с заказом {l['sold']}")
        over_rows.append(f"{l.get('name', '')} — {_q(l.get('qty'), l.get('unit'))}"
                         + (f" · {', '.join(why)}" if why else ""))
    alien = int(a.get("alien") or 0)
    if not short_rows and not over_rows and not alien:
        out += ["", "Всё сошлось."]
    # Итог одной цифрой не пишем: у пива коробки, у остального бутылки, и
    # сумма «3» из двух бутылок и коробки соврала бы. Счёт — в строках.
    for head, rows in (("Недостача", short_rows), ("Излишки", over_rows)):
        if rows:
            out += ["", f"*{head}:*"] + [f"• {_md(r)}" for r in rows[:12]]
            if len(rows) > 12:
                out.append(f"…и ещё {len(rows) - 12}")
    # «Ключ: значение» — так строку разложит и лента уведомлений в STAR.
    if alien:
        out += ["", f"Не из реестра: {_codes(alien)}"]
    if a.get("finished_note"):
        out += ["", f"_{_md(a['finished_note'])}_"]
    # Путь — ровно теми словами, что на экранах STAR.
    return "\n".join(out + ["", "Склад не менялся. Посмотреть: STAR → Чек-лист смены → «Проверить саморевизию»"])


def open_button(district: str, day: str) -> dict | None:
    """Кнопка под сообщением старшему — STAR сразу на этом отчёте, одним
    нажатием (владелец, 19 сен 2026: «сделай, чтобы открывалось сразу одним
    нажатием»). Адрес — от OWNER_WEBAPP_URL: наш домен людям не даём, и
    адреса нет — нет и кнопки, сообщение уходит без неё."""
    url = os.getenv("OWNER_WEBAPP_URL", "").strip()
    if not url:
        return None
    url += ("&" if "?" in url else "?") + urlencode({"go": "audit", "d": district, "day": day})
    return {"inline_keyboard": [[{"text": "Открыть отчёт", "web_app": {"url": url}}]]}


async def tell(district: str, day: str, a: dict, driver: str) -> None:
    """Старшему — что ревизию провели и чем она кончилась. В ленту уведомлений
    STAR — с районом и ключом: строка «Алертов» по ним открывает сам отчёт."""
    try:
        from owner_routes import notify_owners
        await notify_owners("stock.audit", owner_text(a, driver),
                            meta={"district": district, "day": day},
                            reply_markup=open_button(district, day))
    except Exception as e:                          # noqa: BLE001
        log.error(f"[audit] сообщение старшему не ушло ({district}): {e}")
