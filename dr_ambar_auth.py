"""AMBAR customer Mini App → private tournament API. No client identity or amount overrides."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hmac
import logging
import os
import re
import time
from urllib.parse import parse_qsl

from aiohttp import web

TOURNAMENT = "ambar-new-year-private"
ENDS_MS = 1798704000000      # 31.12.2026 12:00 Asia/Dubai
MIN_FILS = 30_000
MAX_INT = 2**53 - 1
LOG = logging.getLogger("dr.auth")


def _ms(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        d = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if d.tzinfo is None:
            return None
        return int(d.timestamp() * 1000)
    except (OverflowError, ValueError, OSError):
        return None


def _start():
    start = _ms(os.environ.get("DR_ORDERS_FROM"))
    if not start or not 0 < start < ENDS_MS:
        raise RuntimeError("Set DR_ORDERS_FROM to the campaign start with UTC offset")
    return start


def _account(a):
    return isinstance(a, str) and bool(re.fullmatch(r"[1-9][0-9]{0,15}", a)) and int(a) <= MAX_INT


def _integer(v):
    return type(v) is int and 0 <= v <= MAX_INT


def _fils(aed):
    if isinstance(aed, bool) or not isinstance(aed, (str, float, int, Decimal)):
        raise ValueError("Invalid amount")
    try:
        value = Decimal(str(aed))
        if not value.is_finite() or abs(value) > MAX_INT // 100:
            raise ValueError("Amount outside range")
        v = value * 100
        if v != v.to_integral_value():
            raise ValueError("Invalid precision")
        return int(v)
    except (InvalidOperation, ArithmeticError) as exc:
        raise ValueError("Invalid amount") from exc


def _goods(order, catalog, unit_price):
    # Re-price the accepted cart once. Never use a client line_total for a regular SKU.
    cost = 0
    for item in order["items"]:
        if item.get("gift") or item.get("dr_prize"):
            continue
        if item.get("offer"):
            discount = _fils(item["line_total"])
            if discount > 0:
                return 0
            cost += discount
            continue
        product = catalog.get(item.get("id"))
        raw = item.get("qty")
        if not product or not re.fullmatch(r"[1-9][0-9]{0,5}", str(raw)):
            return 0
        price = _fils(unit_price(product, item.get("pcs")))
        if price < 0:
            return 0
        cost += price * int(raw)
    tip = _fils(order.get("tip") or 0)
    total = _fils(order["total"])
    return cost if 0 <= tip <= total and cost == total - tip else 0


async def goods_snapshot(order, load_catalog, unit_price):
    # A tournament data issue must never interrupt the shop's normal checkout.
    try:
        catalog = await asyncio.to_thread(load_catalog)
        return _goods(order, catalog, unit_price)
    except Exception as exc:
        LOG.warning("Tournament price check unavailable (%s)", type(exc).__name__)
        return 0


def cash_receipt(order, settled):
    """Store the driver's explicit 'exact cash' acknowledgement with the existing request."""
    if settled is not True or order.get("settle") or order.get("pay_parts"):
        return None
    if (order.get("payment_method") or "cash") != "cash" or order.get("paid"):
        return None
    try:
        total = _fils(order["total"])
        return total if total > 0 else None
    except (KeyError, ValueError):
        return None


def _paid_goods(o, total, tip, goods):
    # A recorded payment method or a delivery timestamp alone does not prove receipt.
    method = o.get("payment_method") or "cash"
    if o.get("pay_parts"):
        return 0
    if method == "crypto" and o.get("paid") is True and o.get("crypto_txid"):
        return goods
    if method != "cash":
        return 0
    settle = o.get("settle") or {}
    if settle.get("taken") is not None:
        return max(0, min(goods, _fils(settle["taken"]) - tip))
    req = o.get("driver_req") or {}
    if (req.get("kind") == "delivered" and req.get("status") == "applied"
            and _integer(req.get("dr_cash_fils")) and req["dr_cash_fils"] == total):
        return goods
    return 0


_TRIAL = ("test", "crypto_emu")     # тест-заказ и «Эмуляция»: в счёт идут только на репетиции


def _qualifying_amounts(o, rehearsal=False):
    """One pricing rule for the pending indicator and for confirmed orders."""
    # rehearsal — у аккаунта репетиция (решает магазин, api_server._dr_rehearsal): метки из _TRIAL
    # заказ из счёта не выводят. Всё остальное — как у любого заказа.
    if (o.get("source") != "app"
            or o.get("payment_method") in ("debt", "free")
            or any(o.get(k) for k in ("crypto_test", "dr_crypto_test", "cancelled", "cancelled_at"))
            or not rehearsal and any(o.get(k) for k in _TRIAL)):
        return None
    try:
        total, tip = _fils(o["total"]), _fils(o.get("tip") or 0)
    except (KeyError, ValueError, TypeError):
        return None
    verified = o.get("dr_goods_fils")
    refunded = o.get("dr_refunded_fils", 0)
    if not 0 <= tip <= total or not _integer(verified) or not _integer(refunded):
        return None
    goods = min(verified, total - tip)
    if goods - refunded < MIN_FILS:
        return None
    return total, tip, goods, refunded


def pending_order(o, rehearsal=False):
    """Display hint only. This flag never grants permission to start a ranked run."""
    if (not os.environ.get("DR_INTERNAL_TOKEN") or o.get("status") != "pending"
            or o.get("confirmed_at") or o.get("delivered_at") or _qualifying_amounts(o, rehearsal) is None):
        return False
    start = _ms(os.environ.get("DR_ORDERS_FROM"))
    created = _ms(o.get("timestamp"))
    now = int(time.time() * 1000)
    if not start or not created or not 0 < start <= created <= now < ENDS_MS:
        return False
    items = o.get("items")
    return isinstance(items, list) and any(
        isinstance(item, dict) and item.get("id") and not item.get("gift")
        and not item.get("dr_prize") and not item.get("offer")
        and re.fullmatch(r"[1-9][0-9]{0,5}", str(item.get("qty")))
        for item in items
    )


def normalize(o, start, now, rehearsal=False):
    """Only return the non-identifying fields used by cup.mjs. Never infer a missing timestamp."""
    amounts = _qualifying_amounts(o, rehearsal)
    if amounts is None or o.get("status") not in ("approved", "delivered"):
        return None
    total, tip, goods, refunded = amounts
    at = _ms(o.get("confirmed_at"))
    if not at or not start <= at <= now or at >= ENDS_MS:
        return None
    delivered = o["status"] == "delivered"
    completed = _ms(o.get("delivered_at")) if delivered else None
    if completed is not None and not at <= completed <= now:
        completed = None
    try:
        paid = 0
        # Репетиция даёт допуск к заездам, но не приз: тест-заказ и «Эмуляция» оплаченными не считаются.
        if completed is not None and not any(o.get(k) for k in _TRIAL):
            review = o.get("dr_payment_review")
            if review is not None:
                # Explicit finance reconciliation for wire transfers, edited or split payments.
                if (review.get("total_fils") == total and review.get("tip_fils") == tip
                        and _integer(review.get("paid_goods_fils"))
                        and at <= (_ms(review.get("verified_at")) or 0) <= now):
                    paid = min(review["paid_goods_fils"], goods)
            else:
                paid = _paid_goods(o, total, tip, goods)
    except (KeyError, ValueError, TypeError, AttributeError):
        return None
    return {"currency": "AED", "status": "delivered" if delivered else "accepted",
            "acceptedAt": at, "completedAt": completed, "amountFils": goods,
            "paid": paid > 0, "paidFils": paid, "refundedFils": refunded, "cancelled": False}


_FIELDS = ("customer_id source status payment_method confirmed_at delivered_at total tip "
           "dr_goods_fils dr_refunded_fils dr_payment_review test crypto_test dr_crypto_test crypto_emu "
           "cancelled cancelled_at paid crypto_txid pay_parts settle.taken "
           "driver_req.kind driver_req.status driver_req.dr_cash_fils").split()


def _free_row(start):
    """Допуск без заказа: строка, по которой сервер турнира открывает зачётные заезды. Время —
    начало турнира, а не «сейчас»: иначе допуск сдвигался бы на каждой сверке. Не доставлена и
    не оплачена — права на приз не даёт."""
    return {"currency": "AED", "status": "accepted", "acceptedAt": start, "completedAt": None,
            "amountFils": MIN_FILS, "paid": False, "paidFils": 0, "refundedFils": 0, "cancelled": False}


async def orders_for(accounts, *, session=None, rehearsal=None, free=None):
    if (not isinstance(accounts, list) or len(accounts) > 250 or not all(map(_account, accounts))
            or len(set(accounts)) != len(accounts)):
        raise ValueError("Invalid account set")
    import db
    store = db._db_or_none()
    if store is None:
        raise RuntimeError("Order store unavailable")
    start = _start()
    now = int(time.time() * 1000)
    result = {key: [] for key in accounts}
    if not accounts:
        return result
    # rehearsal — вопрос магазину «у этого аккаунта репетиция?» (api_server._dr_rehearsal). Таким
    # в счёт идут и их тест-заказы: остальным выборка прячет тест, как и раньше.
    trial = [a for a in accounts if await rehearsal(int(a))] if rehearsal is not None else []
    hide_test = db._test_filt(False)
    if trial:
        hide_test = {"$or": [hide_test, {"customer_id": {"$in": trial + list(map(int, trial))}}]}
    # Both integer and string Telegram IDs occur in the shop. A missing DB is never an empty list.
    query = {"source": "app", "customer_id": {"$in": accounts + list(map(int, accounts))},
             "status": {"$in": ["approved", "delivered"]}, **hide_test,
             "confirmed_at": {"$gte": datetime.fromtimestamp(start // 1000, timezone.utc).isoformat()[:19]}}
    cursor = store.orders.find(query, {"_id": 0, **dict.fromkeys(_FIELDS, 1)}, session=session)
    async for doc in cursor:
        key = str(doc["customer_id"])
        if key not in result:
            raise RuntimeError("Invalid order owner")
        row = normalize(doc, start, now, key in trial)
        if row:
            result[key].append(row)
    # free — вопрос магазину «этому аккаунту заказ для допуска не нужен?» (api_server._dr_free).
    # Выдача приза его не задаёт: has_fulfilled_order видит только настоящие заказы.
    if free is not None:
        for key in accounts:
            if await free(int(key)):
                result[key].append(_free_row(start))
    return result


async def has_fulfilled_order(account: str, min_order_fils: int, started_at: int, *, session=None) -> bool:
    if (not _account(account) or min_order_fils != MIN_FILS or not _integer(started_at)
            or not _start() <= started_at < ENDS_MS or started_at > int(time.time() * 1000)):
        return False
    rows = (await orders_for([account], session=session))[account]
    return any(o["acceptedAt"] <= started_at and o["completedAt"] and o["paid"]
               and o["paidFils"] - o["refundedFils"] >= MIN_FILS for o in rows)


def identify(raw, validate, max_age):
    if not isinstance(raw, str) or not 1 <= len(raw) <= 8192 or not raw.isascii():
        return None
    try:
        fields = parse_qsl(raw, keep_blank_values=True, strict_parsing=True, max_num_fields=32)
        data = dict(fields)
        if len(fields) != len(data) or not data.get("hash") or not data.get("user"):
            return None
        if not -300 <= time.time() - int(data["auth_date"]) <= max_age:
            return None
        user = validate(raw)
        uid = user.get("id") if isinstance(user, dict) else None
        return str(uid) if _integer(uid) and uid > 0 else None
    except (KeyError, ValueError, TypeError):
        return None


def install_dr_routes(app, validate_init_data, max_age, allow=None, rehearsal=None, free=None,
                      friends=None, notices=None):
    # allow — отбор магазина (api_server._dr_allowed): кому турнир открыт. Не задан — открыт всем.
    # rehearsal — у кого репетиция (api_server._dr_rehearsal): им в допуск идут тест-заказ и
    # «Эмуляция». Не задан — репетиции нет ни у кого, считается только настоящий заказ.
    # free — кому допуск без заказа (api_server._dr_free). Не задан — никому.
    # friends — сколько попыток у кого за приглашённых друзей (api_server._dr_bonus).
    # notices — отправка сообщений игрокам в бот (dr_notices.deliver). Не задана — ручки нет.
    secret = os.environ.get("DR_INTERNAL_TOKEN", "")
    if not secret:
        return
    if not re.fullmatch(r"[!-~]{32,256}", secret):
        raise RuntimeError("Invalid DR_INTERNAL_TOKEN")
    _start()
    max_age = max_age if max_age > 0 else 86_400
    expected = ("Bearer " + secret).encode("ascii")

    async def route(request):
        headers = {"Cache-Control": "no-store"}
        def fail(code):
            return web.json_response({"error": "unavailable" if code == 503 else "rejected"},
                                     status=code, headers=headers)
        auth = request.headers.getall("Authorization", [])
        if len(auth) != 1 or not hmac.compare_digest(auth[0].encode(), expected):
            return fail(403)
        if request.content_type != "application/json" or not 0 < (request.content_length or 0) <= 32768:
            return fail(400)
        try:
            body = await request.json()
            if not isinstance(body, dict):
                return fail(400)
            if request.path == "/internal/dr/session":
                if set(body) != {"initData"}:
                    return fail(401)
                account = identify(body.get("initData"), validate_init_data, max_age)
                if not account:
                    return fail(401)
                import db
                if db._db_or_none() is None:
                    return fail(503)
                if await db.is_banned(int(account)):
                    return fail(401)
                if allow is not None and not await allow(int(account)):
                    return fail(401)
                result = {"account": account}
            elif request.path == "/internal/dr/orders":
                if set(body) != {"accounts", "tournamentId"} or body["tournamentId"] != TOURNAMENT:
                    return fail(400)
                result = {"players": [{"account": a, "orders": orders}
                                      for a, orders in (await orders_for(body["accounts"], rehearsal=rehearsal, free=free)).items()]}
                if friends is not None:
                    # Друзей не посчитали — допуск отдаём без них: попытки в турнире остаются прежними.
                    try:
                        extra = await friends([int(p["account"]) for p in result["players"]])
                    except Exception as exc:
                        LOG.warning("Tournament invites unavailable (%s)", type(exc).__name__)
                    else:
                        for p in result["players"]:
                            p["bonus"] = extra.get(int(p["account"]), 0)
            elif request.path == "/internal/dr/notices":
                if set(body) != {"items"}:
                    return fail(400)
                result = {"done": await notices(body["items"])}
            else:
                from dr_gifts import sync_gift
                result = await sync_gift(body)
            return web.json_response(result, headers=headers)
        except ValueError:
            return fail(400)
        except Exception as exc:
            LOG.warning("AMBAR tournament bridge unavailable (%s)", type(exc).__name__)
            return fail(503)
    for name in ("session", "orders", "cart-prize", *(("notices",) if notices is not None else ())):
        app.router.add_post("/internal/dr/" + name, route)
