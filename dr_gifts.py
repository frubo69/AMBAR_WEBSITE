"""AMBAR New Year 2026 • internal gift ledger and the existing order writer.

The web client never sends a SKU, a voucher or a price for a prize.
The internal route must authenticate the tournament service BEFORE sync_gift.
"""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import re
import time
import unicodedata
from decimal import Decimal, InvalidOperation

CUP = "ambar-new-year-private"
CLOSE_MS = 1798704000000  # 2026-12-31 12:00:00 Asia/Dubai
MIN_FILS = 30_000
_KEYS = {"tournamentId", "account", "reference", "place", "startedAt", "minOrderFils",
         "action", "quantity", "unitPriceFils", "currency"}
_prepared = None


def _enabled():
    return os.getenv("DR_GIFTS_ENABLED") == "1" and time.time_ns() // 1_000_000 >= CLOSE_MS


def _identity(b):
    if (not isinstance(b, dict) or set(b) != _KEYS
            or b["tournamentId"] != CUP
            or not isinstance(b["account"], str)
            or not re.fullmatch(r"[1-9][0-9]{0,15}", b["account"])
            or int(b["account"]) >= 2**53
            or not isinstance(b["reference"], str)
            or not re.fullmatch(r"[0-9a-f]{16}", b["reference"])
            or any(type(b[k]) is not int for k in
                   ("startedAt", "minOrderFils", "place", "quantity", "unitPriceFils"))
            or b["place"] not in (1, 2, 3) or not 0 < b["startedAt"] < CLOSE_MS
            or b["minOrderFils"] != MIN_FILS or b["action"] not in ("ensure", "hold")
            or b["quantity"] != 1 or b["unitPriceFils"] != 0 or b["currency"] != "AED"):
        raise ValueError("bad_prize_request")
    return {"_id": CUP + ":" + b["account"], "cup": CUP, "account": b["account"],
            "reference": b["reference"], "place": b["place"], "startedAt": b["startedAt"]}


def _read_catalog():
    # api_server.STATIC_DIR is the MINIAPP directory. Fail closed on a missing or
    # malformed current catalog instead of issuing from a stale cached entry.
    try:
        products = json.loads(Path(__file__).with_name("catalog.json").read_text("utf-8"))
        return {p["id"]: p for p in products}
    except (OSError, ValueError, TypeError, KeyError):
        return {}


def _product(place, catalog):
    sku = os.getenv(f"DR_PRIZE_{place}_SKU", "p90" if place == 1 else "").strip()
    p = catalog.get(sku)
    if not sku or not p or p.get("stock") is not True or not p.get("name"):
        return None
    try:
        amount = Decimal(str(p.get("price")))
        if not amount.is_finite() or amount <= 0 or (place != 1 and amount > {2: 300, 3: 100}[place]):
            return None
    except InvalidOperation:
        return None
    if place == 1:
        name = unicodedata.normalize("NFKD", str(p["name"])).encode("ascii", "ignore").decode()
        if not re.search(r"\bdom\s+perignon\b", name, re.I):
            return None
    return {"id": sku, "name": str(p["name"])}


def _line(product, lang):
    title = "🎁 Приз AMBAR" if lang == "ru" else "🎁 AMBAR prize"
    return {"id": product["id"], "name": f"{title} · {product['name']}",
            "qty": 1, "price": 0, "line_total": 0, "gift": True, "dr_prize": True}


def _state_from_order(g, o):
    # The operator can undo a cancellation. Never auto-release an attached gift.
    if not o or str(o.get("customer_id")) != g["account"] or o.get("dr_prize_ref") != g["reference"]:
        return "review"
    lines = [it for it in o.get("items", []) if it.get("dr_prize")]
    if len(lines) != 1:
        return "review"
    line = lines[0]
    if (not line.get("gift") or line.get("id") != g.get("sku") or line.get("qty") != 1
            or line.get("price") != 0 or line.get("line_total") != 0):
        return "review"
    if o.get("status") == "delivered":
        return "redeemed"
    if o.get("status") in ("pending", "approved", "confirmed"):
        return "reserved"
    return "review"


async def _ensure_indexes(mongo):
    global _prepared
    if _prepared is mongo:
        return
    await mongo.dr_gifts.create_index([("cup", 1), ("place", 1)], unique=True)
    await mongo.dr_gifts.create_index([("cup", 1), ("reference", 1)], unique=True)
    await mongo.orders.create_index("dr_prize_ref", unique=True,
                                    partialFilterExpression={"dr_prize_ref": {"$type": "string"}})
    _prepared = mongo


async def _within(mongo, action):
    from pymongo.read_concern import ReadConcern
    from pymongo.write_concern import WriteConcern
    async with await mongo.client.start_session() as session:
        return await session.with_transaction(action, read_concern=ReadConcern("snapshot"),
                                              write_concern=WriteConcern("majority"))


async def _qualified(g, session):
    from dr_ambar_auth import has_fulfilled_order
    return await has_fulfilled_order(g["account"], MIN_FILS, g["startedAt"], session=session)


async def _sync(mongo, b, identity, session):
    coll = mongo.dr_gifts
    prev = await coll.find_one({"_id": identity["_id"]}, session=session)
    if prev and any(prev.get(k) != v for k, v in identity.items()):
        raise ValueError("prize_conflict")
    g = dict(prev or identity)
    if g.get("state") == "redeemed":
        return "redeemed"
    if g.get("order_id"):
        order = await mongo.orders.find_one({"order_id": g["order_id"]},
            {"status": 1, "customer_id": 1, "dr_prize_ref": 1, "items": 1}, session=session)
        g["state"] = _state_from_order(g, order)
    elif b["action"] == "ensure" and await _qualified(g, session):
        product = _product(g["place"], await asyncio.to_thread(_read_catalog))
        g["state"] = "review"
        if product and (not g.get("sku") or g["sku"] == product["id"]):
            g.update(state="added", sku=product["id"])
    else:
        g["state"] = "review"
    if prev != g:
        g["updated_ms"] = time.time_ns() // 1_000_000
        if prev:
            await coll.replace_one({"_id": g["_id"]}, g, session=session)
        else:
            await coll.insert_one(g, session=session)
    return g["state"]


async def sync_gift(body):
    """POST /internal/dr/cart-prize, via the authenticated dr_ambar_auth route."""
    identity = _identity(body)
    if not _enabled():
        return {"reference": identity["reference"], "state": "review"}
    import db
    mongo = db._db_or_none()
    if mongo is None:
        raise RuntimeError("shop_unavailable")
    await _ensure_indexes(mongo)
    state = await _within(mongo, lambda s: _sync(mongo, body, identity, s))
    if body["action"] == "hold" and state != "redeemed":
        state = "review"
    return {"reference": identity["reference"], "state": state, "quantity": 1,
            "unitPriceFils": 0, "currency": "AED"}


def _eligible_checkout(order):
    # dr_goods_fils is a server-side snapshot from dr_ambar_auth. The winner
    # does not need another 300 AED. Only a genuine app checkout may carry a gift.
    return (order.get("source") == "app" and order.get("status") == "pending"
            and not any(order.get(k) for k in ("test", "crypto_test", "crypto_emu", "dr_crypto_test"))
            and order.get("payment_method") not in ("debt", "free")
            and int(order.get("dr_goods_fils") or 0) > 0
            and any(not i.get("gift") and not i.get("offer") for i in order.get("items", [])))


async def _insert(mongo, order, key, session):
    # The driver may retry this callback after a write conflict. Do not mutate
    # its input or notify the operator until both writes have committed.
    doc = dict(order)
    g = await mongo.dr_gifts.find_one({"_id": key}, session=session)
    if g and g.get("state") == "added" and not g.get("order_id"):
        product = _product(g["place"], await asyncio.to_thread(_read_catalog))
        change = {"state": "review", "updated_ms": time.time_ns() // 1_000_000}
        if (product and product["id"] == g["sku"] and g["account"] == str(doc["customer_id"])
                and await _qualified(g, session)):
            line = _line(product, doc.get("lang", "ru"))
            doc["items"] = [*doc["items"], line]
            doc["item_lines"] = doc["item_lines"] + f"\n  • {line['name']} ×1 = 0 AED"
            doc["dr_prize_ref"] = g["reference"]
            change.update(state="reserved", order_id=doc["order_id"])
        claimed = await mongo.dr_gifts.update_one(
            {"_id": key, "state": "added", "reference": g["reference"], "order_id": {"$exists": False}},
            {"$set": change}, session=session)
        if claimed.matched_count != 1:
            raise RuntimeError("prize_conflict")
    await mongo.orders.insert_one(dict(doc), session=session)
    return doc


async def save_app_order(db, order):
    """Drop-in for db.save_order at the single MINIAPP finalization point."""
    if not _enabled():
        return await db.save_order(order["order_id"], order)
    mongo = db._db_or_none()
    if mongo is None:
        raise RuntimeError("shop_unavailable")
    key = CUP + ":" + str(order["customer_id"])
    if _eligible_checkout(order) and await mongo.dr_gifts.find_one(
            {"_id": key, "state": "added"}, {"_id": 1}):
        saved = await _within(mongo, lambda s: _insert(mongo, order, key, s))
        order.update(saved)
    else:
        # No user-supplied order id may overwrite a previously attached prize,
        # including when the crypto watcher retries an already promoted invoice.
        await mongo.orders.insert_one(dict(order))
    db._orders_dirty()
