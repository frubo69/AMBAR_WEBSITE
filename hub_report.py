"""«По районам» (STAR, с «Обзора»): деньги и заказы районов, операторов и водителей.

Окно, валовая, чаевые, расход и чистыми — теми же функциями, что «Обзор»
(owner_routes), поэтому главное число на двух страницах одно. Два правила
страницы: «без оплаты» и «эмуляция» не входят никуда — ни в суммы, ни в число
заказов, ни в оценку; «в работе» и список заказов — заказы этого же отрезка,
чтобы счёт над списком равнялся тому, что в списке.

Чей результат. Заказ — района, в котором сделан, и водителя, который его вёз.
Оператор — того дня: из открытой смены, иначе из заказа, иначе по расстановке
(op_tea._who). Перестановка сегодня вчерашних заказов не перекладывает. Старшему
— заказы, которые принял он сам: те же деньги уже лежат в районах, вместе эти
строки не складывают.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

import cash_math
import config_staff as staff
import db
import op_tea
from bizday import day_of, order_day
from config_offices import OFFICE_CODES, OFFICE_IDS, OFFICE_NAMES

STATUS = {"pending": "new", "approved": "way", "delivered": "done", "declined": "cancel", "cancelled": "cancel"}
TOP, RECENT, ORDERS = 8, 15, 5000


def _own():
    import owner_routes
    return owner_routes


def _paid(pairs: list) -> list:
    return [(dt, o) for dt, o in pairs if o.get("payment_method") != "free" and not cash_math.is_crypto_emu(o)]


async def _read(a: str, b: str, back: int = 0) -> tuple:
    """Заказы дней a…b (и back дней до них) теми же окнами, что «Обзор»."""
    own = _own()
    start, end, *_ = own._range_window(a, b)
    since = start - timedelta(days=back + 1)
    return await db.orders_from(since.astimezone(timezone.utc).isoformat().replace("+00:00", "")), start, end


def _total(o: dict) -> int:
    return int(o.get("total") or 0)


def _driver(o: dict) -> str:
    return str(o.get("driver") or "").strip()


def _stats(everything: list, done: list) -> dict:
    """Одна строка рейтинга или один район — по своим заказам."""
    own = _own()
    d = own._delivery_stats(done)
    votes = [int(o["review_score"]) for _, o in done if o.get("review_score")]
    gross = sum(_total(o) for _, o in done)
    return {"total": len(everything), "done": len(done), "gross": gross, "avg": gross // len(done) if done else None,
            "mins": d["avg_min"] if d["sample"] else None, "late": d["late_count"],
            "rating": round(sum(votes) / len(votes), 2) if votes else None, "votes": len(votes),
            "tips": own._tips_for(done)["total"]}


def _split(pairs: list, key) -> dict:
    out = defaultdict(list)
    for dt, o in pairs:
        out[key(o)].append((dt, o))
    return out


def _row(dt, o: dict) -> dict:
    at = dt.astimezone(_own().DUBAI_TZ)
    return {"id": str(o.get("order_id") or ""), "day": order_day(o), "time": at.strftime("%H:%M"),
            "client": str(o.get("customer_name") or "").strip(), "who": _driver(o), "price": _total(o),
            "status": STATUS.get(o.get("status"), "cancel")}


def _rows(pairs: list, limit: int) -> list:
    return [_row(dt, o) for dt, o in sorted(pairs, key=lambda x: x[0], reverse=True)[:limit]]


def _goods(done: list) -> list:
    out: dict = {}
    for _, o in done:
        for it in o.get("items") or []:
            name = str(it.get("name") or "").strip() or "—"
            e = out.setdefault(name, {"id": str(it.get("id") or ""), "name": name, "qty": 0, "aed": 0})
            e["id"] = e["id"] or str(it.get("id") or "")
            q = int(it.get("qty") or 1)
            e["qty"] += q
            e["aed"] += int(it.get("line_total") or (it.get("price") or 0) * q)
    return sorted(out.values(), key=lambda x: -x["aed"])[:TOP]


def _pay(done: list) -> dict:
    """Чем платили. Части сводят сумму ровно: наличные — всё, что не крипта, не
    перевод и не долг, как на «Обзоре»."""
    gross = sum(_total(o) for _, o in done)
    crypto = round(sum(cash_math.crypto_part(o) for _, o in done))
    wire = round(sum(cash_math.transfer_part(o) for _, o in done))
    debt = sum(_total(o) for _, o in done if o.get("payment_method") == "debt")
    return {"cash": gross - crypto - wire - debt, "crypto": crypto, "wire": wire, "debt": debt}


def _money(done: list, spend: int) -> dict:
    gross, tips = sum(_total(o) for _, o in done), _own()._tips_for(done)["total"]
    return {"net": gross - tips - spend, "gross": gross, "tips": tips, "spend": spend}


def _person(name: str) -> dict:
    """Имя строки и куда она ведёт. Уехавшего показывают без имени — «не в списке»."""
    return {"name": name, "gone": bool(name) and staff.is_away(name)}


def _driver_rows(everything: list, done: list, places: list) -> list:
    """Водители: у кого были заказы, и те, кто сейчас на районах, — с нулями."""
    a, d = _split(everything, _driver), _split(done, _driver)
    home: dict = {}
    for oid in places:
        for n in staff.here(staff.DISTRICT_DRIVERS.get(oid, [])):
            home[n] = OFFICE_CODES[oid]
    out = []
    for name in dict.fromkeys([*home, *a]):
        areas = _split(a.get(name, []), lambda o: OFFICE_CODES.get(o.get("office_id") or "", ""))
        by = _split(d.get(name, []), lambda o: OFFICE_CODES.get(o.get("office_id") or "", ""))
        out.append({**_person(name), "kind": "driver", **_stats(a.get(name, []), d.get(name, [])),
                    "areas": sorted(x for x in areas if x),
                    "by": {k: _stats(v, by.get(k, [])) for k, v in areas.items() if k}})
    return sorted(out, key=lambda x: (not x["name"], -x["gross"], x["name"]))


def _operator_rows(everything: list, done: list, opens: dict, places: list) -> list:
    """Районные операторы — по дню заказа, старшие — по принятым ими заказам."""
    who = lambda o: op_tea._who(o, order_day(o), opens)
    a, d = _split(everything, who), _split(done, who)
    out = []
    now = {staff.DISTRICT_OPERATOR.get(oid) or "" for oid in places}
    seniors = [s for s in staff.SENIOR_OPERATORS if not staff.is_away(s["name"])]
    for name in dict.fromkeys([*sorted(now), *a]):
        if not name:
            continue
        areas = _split(a.get(name, []), lambda o: OFFICE_CODES.get(o.get("office_id") or "", ""))
        by = _split(d.get(name, []), lambda o: OFFICE_CODES.get(o.get("office_id") or "", ""))
        codes = set(areas) | {OFFICE_CODES[x] for x in places if staff.DISTRICT_OPERATOR.get(x) == name}
        tips = [{**_person(n), "tips": _own()._tips_for(v)["total"]} for n, v in _split(d.get(name, []), _driver).items()]
        out.append({**_person(name), "kind": "operator", **_stats(a.get(name, []), d.get(name, [])),
                    "areas": sorted(x for x in codes if x), "by": {k: _stats(areas.get(k, []), by.get(k, [])) for k in codes if k},
                    "from": sorted((x for x in tips if x["tips"]), key=lambda x: -x["tips"])})
    for s in seniors:
        ids = {int(x) for x in (s.get("telegram_id"), s.get("env_tg")) if x}
        mine = lambda ps: [(dt, o) for dt, o in ps if o.get("operator_id") in ids or o.get("created_by") in ids]
        ma, md = mine(everything), mine(done)
        areas = _split(ma, lambda o: OFFICE_CODES.get(o.get("office_id") or "", ""))
        by = _split(md, lambda o: OFFICE_CODES.get(o.get("office_id") or "", ""))
        resp = _own()._resp_stats(ma)
        # Чай старшему не идёт: бутылки возят водители районов, и он уже там.
        row = {**_person(s["name"]), "kind": "senior", **_stats(ma, md), "areas": sorted(x for x in areas if x),
               "by": {k: {**_stats(v, by.get(k, [])), "tips": None} for k, v in areas.items() if k}, "from": [],
               "reaction": resp["avg_sec"] if resp["sample"] else None, "tips": None}
        if ma or len(places) > 1:
            out.append(row)
    return sorted(out, key=lambda x: (-x["gross"], x["name"]))


async def _opens(a: str, b: str) -> dict:
    return {(x["day"], x["district"]): x for x in await db.shift_journal(a, b) if x["kind"] == "open"}


async def districts(a: str, b: str) -> dict:
    """Страница целиком за дни a…b. Один день — со сравнением с предыдущим."""
    own = _own()
    await own._staff_fresh()
    single = a == b
    orders, start, end = await _read(a, b, back=1 if single else 0)
    everything = _paid(own._all_orders_in_window(orders, start, end))
    done = _paid(own._orders_in_window(orders, start, end))
    spent = await own._drivers_spend(start, end)
    by_spend = spent.get("by_district") or {}
    opens = await _opens(a, b)
    place = lambda o: o.get("office_id") if o.get("office_id") in OFFICE_IDS else ""
    da, dd = _split(everything, place), _split(done, place)

    was, was_spend, prev_day = {}, {}, ""
    if single:
        prev_day = day_of(start - timedelta(hours=1))
        was = _split(_paid(own._orders_in_window(orders, start - timedelta(days=1), start)), place)
        was_spend = (await own._drivers_spend(start - timedelta(days=1), start)).get("by_district") or {}

    out = []
    for oid in OFFICE_IDS:
        mine, ready = da.get(oid, []), dd.get(oid, [])
        app = [(dt, o) for dt, o in ready if o.get("source") != "manual"]
        by_status = _split(mine, lambda o: STATUS.get(o.get("status"), "cancel"))
        gross = sum(_total(o) for _, o in ready)
        app_sum = sum(_total(o) for _, o in app)
        out.append({
            "id": OFFICE_CODES[oid], "name": OFFICE_NAMES.get(oid, ""), **_stats(mine, ready),
            **_money(ready, int(by_spend.get(oid) or 0)),
            "way": len(by_status.get("way", [])), "fresh": len(by_status.get("new", [])),
            "cancel": len(by_status.get("cancel", [])),
            "app": app_sum, "appN": len(app), "call": gross - app_sum, "callN": len(ready) - len(app), **_pay(ready),
            "prev": ({k: v for k, v in _money(was.get(oid, []), int(was_spend.get(oid) or 0)).items() if k in ("net", "gross")}
                     if single else None),
            "operators": _operator_rows(mine, ready, opens, [oid]), "drivers": _driver_rows(mine, ready, [oid]),
            "goods": _goods(ready), "recent": _rows(mine, RECENT)})

    # Заказ без района и расход человека без района: одной строкой в конце,
    # чтобы районы вместе с ней сводили итог.
    lost_spend = int(spent.get("total") or 0) - sum(x["spend"] for x in out)
    lost = None
    if da.get("") or lost_spend:
        lost = {**_stats(da.get("", []), dd.get("", [])), **_money(dd.get("", []), lost_spend)}
    whole = _stats(everything, done)
    today = day_of(datetime.now(timezone.utc))
    return {"from": a, "to": b, "today": today, "prevDay": prev_day, "norm": own.LATE_THRESHOLD_FALLBACK,
            "total": {**_money(done, int(spent.get("total") or 0)), "orders": whole["total"], "done": whole["done"],
                      "mins": whole["mins"]},
            "districts": out, "lost": lost,
            "operators": _operator_rows(everything, done, opens, list(OFFICE_IDS)),
            "drivers": _driver_rows(everything, done, list(OFFICE_IDS))}


async def orders(a: str, b: str, code: str) -> dict:
    """Заказы района за те же дни, новые сверху."""
    oid = next((k for k, v in OFFICE_CODES.items() if v == code), "")
    got, start, end = await _read(a, b)
    await _own()._staff_fresh()
    mine = [(dt, o) for dt, o in _paid(_own()._all_orders_in_window(got, start, end)) if o.get("office_id") == oid]
    rows = _rows(mine, ORDERS)
    gone = {n for n in {r["who"] for r in rows} if n and staff.is_away(n)}
    return {"area": code, "from": a, "to": b, "count": len(mine), "list": rows, "gone": sorted(gone)}
