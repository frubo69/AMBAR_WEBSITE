"""
AMBAR — shared MongoDB helpers.
All three processes (api_server, bot, operator_bot) import this module.
Each process maintains its own Motor client pointing at the same Atlas cluster.
"""
from __future__ import annotations
import os, logging, re, json, secrets
from datetime import datetime, timezone, timedelta
import motor.motor_asyncio
import certifi
from pymongo.errors import DuplicateKeyError
from dotenv import load_dotenv
from config import OWNER_IDS, MANAGER_IDS

load_dotenv()
log        = logging.getLogger(__name__)
MONGO_URI  = os.getenv("MONGO_URI", "")

_client: motor.motor_asyncio.AsyncIOMotorClient | None = None
_db = None


async def connect():
    """Connect to MongoDB Atlas and create indexes. Idempotent."""
    global _client, _db
    if _db is not None:
        return _db
    if not MONGO_URI:
        log.warning("⚠️  MONGO_URI not set — DB unavailable")
        return None
    # tlsCAFile передаём ТОЛЬКО облачным адресам: сам факт этой настройки
    # включает в драйвере TLS, и локальная база, которая по TLS не слушает,
    # отвечает обрывом рукопожатия. Для Atlas свежий набор корневых
    # сертификатов по-прежнему нужен — на старых системах иначе не соединиться.
    _opts = {"serverSelectionTimeoutMS": 8000}
    if MONGO_URI.startswith("mongodb+srv://") or "tls=true" in MONGO_URI \
            or "ssl=true" in MONGO_URI:
        _opts["tlsCAFile"] = certifi.where()
    _client = motor.motor_asyncio.AsyncIOMotorClient(MONGO_URI, **_opts)
    _db = _client.ambar
    try:
        await _db.orders.create_index("order_id", unique=True)
        await _db.orders.create_index("customer_id")
        # Очередь панели: что нового, что в работе, что тронули после отметки.
        await _db.orders.create_index([("status", 1), ("timestamp", -1)])
        await _db.orders.create_index("updated_at")
        # Окно по времени — самый частый запрос всех экранов денег.
        await _db.orders.create_index("timestamp")
        await _db.users.create_index("telegram_id", unique=True)
        await _db.users.create_index("referred_by", partialFilterExpression={"referred_new": True})   # friends_opened
        await _db.support_messages.create_index("conv_key", unique=True)
        await _db.support_map.create_index("fwd_msg_id", unique=True)
        # Персональные предложения: код — ключ ссылки, второго такого быть не может.
        await _db.offers.create_index("code", unique=True)
        await _db.shifts.create_index([("operator_id", 1), ("status", 1)])
        # Приход после пересчёта спрашивается на каждую заявку — по району,
        # источнику и времени.
        await _db.qr_codes.create_index([("district", 1), ("src", 1), ("at", 1)])
        # Проход камерой по полке: счёт по позициям спрашивается после каждого
        # скана, и без индекса это перебор всего прохода на каждую бутылку.
        await _db.audit_scans.create_index([("district", 1), ("day", 1)])
        await _db.stock_audits.create_index([("district", 1), ("day", 1)], unique=True)
        # Ревизия водителя — в своих коллекциях (audit_is_driver), с теми же индексами.
        await _db.driver_audit_scans.create_index([("district", 1), ("day", 1)])
        await _db.driver_audits.create_index([("district", 1), ("day", 1)], unique=True)
        await _db.shift_days.create_index([("day", 1)])
        # Страховка на случай незакрытой смены: полтора суток без обновлений —
        # и запись о положении водителя уходит сама. Срок считается от «at», а
        # он переписывается каждой точкой, так что живого водителя это не
        # трогает.
        await _db.driver_pos.create_index("at", expireAfterSeconds=36 * 3600)
        # Маршруты по дням: живут DAY_TRACK_KEEP дней и уходят сами.
        await _db.driver_tracks.create_index("exp", expireAfterSeconds=0)
        await _db.driver_tracks.create_index([("name", 1), ("day", 1)])
        await _db.owner_managers.create_index("telegram_id", unique=True)
        await _db.drivers.create_index("name", unique=True)
        # Один телеграм-аккаунт не может быть двумя водителями. Partial, потому
        # что непривязанных записей с telegram_id=None может быть сколько угодно.
        await _db.drivers.create_index(
            "telegram_id", unique=True,
            partialFilterExpression={"telegram_id": {"$type": "long"}},
        )
        await _db.driver_days.create_index([("day", 1), ("driver", 1)], unique=True)
        await _db.owner_access_log.create_index("telegram_id", unique=True)
        await _db.owner_access_log.create_index([("status", 1), ("last_attempt_at", -1)])
        await _db.owner_notifications.create_index([("created_at", -1)])
        await _db.owner_notifications.create_index("event_key")
        # Хронология заявки (supply_log.py): записи читают по поставке и по
        # дню заявки, всегда по времени.
        await _db.supply_events.create_index([("sid", 1), ("at", 1)])
        await _db.supply_events.create_index([("day", 1), ("at", 1)])
        # Журнал сбора выручки (owner_routes.cash_receive): история читается
        # назад по времени.
        await _db.cash_events.create_index([("at", -1)])
        # Журнал распределения (finance_routes.handle_day_ok / handle_day_set):
        # история на «Выручке» читает его назад по времени вместе со сбором.
        await _db.dist_events.create_index([("at", -1)])
        # Реестр переписки owner-бота: свипер ходит по дате, тревога — по чату.
        await _db.owner_msgs.create_index("at")
        await _db.owner_msgs.create_index("chat_id")
        # Crypto invoices: one per order; a txid binds to exactly one invoice so
        # a transfer can never credit two orders. Partial (string-only) index so
        # the many invoices with txid=None/unset don't collide on the null value.
        await _db.crypto_invoices.create_index("order_id", unique=True)
        await _db.crypto_invoices.create_index(
            "txid", unique=True,
            partialFilterExpression={"txid": {"$type": "string"}},
        )
        # No two WAITING invoices may share a USDT amount — the amount is how an
        # incoming transfer is matched to exactly one order. Partial so confirmed/
        # expired invoices (which keep their amount) don't collide.
        await _db.crypto_invoices.create_index(
            "amount_usdt", unique=True,
            partialFilterExpression={"status": "waiting"},
        )
        await _db.crypto_invoices.create_index([("status", 1), ("expires_at_ms", 1)])
        await _db.crypto_invoices.create_index("customer_id")
        # Clean up duplicate owner_prefs docs (keep newest by updated_at).
        try:
            pipeline = [{"$group": {"_id": "$owner_id", "count": {"$sum": 1}}},
                        {"$match": {"count": {"$gt": 1}}}]
            async for group in _db.owner_prefs.aggregate(pipeline):
                oid = group["_id"]
                docs = await _db.owner_prefs.find(
                    {"owner_id": oid}, {"_id": 1, "updated_at": 1}
                ).sort("updated_at", -1).to_list(length=50)
                if len(docs) > 1:
                    dup_ids = [d["_id"] for d in docs[1:]]
                    await _db.owner_prefs.delete_many({"_id": {"$in": dup_ids}})
                    log.info(f"[owner-prefs] cleaned {len(dup_ids)} dupes for owner_id={oid}")
        except Exception as e:
            log.warning(f"[owner-prefs] dupe cleanup: {e}")
        try:
            await _db.owner_prefs.create_index("owner_id", unique=True)
        except Exception:
            pass
        # Migrate old prefs dict → prefs_json for any docs still in old format.
        try:
            cursor = _db.owner_prefs.find({"prefs_json": {"$exists": False}})
            async for doc in cursor:
                prefs = doc.get("prefs")
                if isinstance(prefs, dict):
                    # Handle both flat {"orders.new": true} and nested
                    # {orders: {new: true}} (MongoDB dot-key corruption).
                    flat = {}
                    for k, v in prefs.items():
                        if isinstance(v, dict):
                            for k2, v2 in v.items():
                                flat[f"{k}.{k2}"] = v2
                        else:
                            flat[k] = v
                    await _db.owner_prefs.update_one(
                        {"_id": doc["_id"]},
                        {"$set": {"prefs_json": json.dumps(flat)},
                         "$unset": {"prefs": ""}},
                    )
                    log.info(f"[owner-prefs] migrated prefs→prefs_json for owner_id={doc.get('owner_id')}")
                else:
                    # No prefs at all — set defaults.
                    await _db.owner_prefs.update_one(
                        {"_id": doc["_id"]},
                        {"$set": {"prefs_json": json.dumps(_DEFAULT_PREFS)}},
                    )
                    log.info(f"[owner-prefs] set default prefs_json for owner_id={doc.get('owner_id')}")
        except Exception as e:
            log.warning(f"[owner-prefs] migration: {e}")
        # Seed the debt-program (В ДОЛГ) test account — idempotent.
        try:
            await _db.users.update_one(
                {"telegram_id": DEBT_TEST_ACCOUNT},
                {"$set": {"debt_allowed": True},
                 "$setOnInsert": {
                     "telegram_id": DEBT_TEST_ACCOUNT,
                     "debt": 0.0,
                     "is_banned": False,
                     "first_seen": datetime.now(timezone.utc),
                     "orders_total": 0, "orders_done": 0, "orders_declined": 0,
                     "total_spent": 0, "support_tickets": 0,
                     "notes": "", "verified": False, "verify_requested": False,
                 }},
                upsert=True,
            )
        except Exception as e:
            log.warning(f"[debt] seed test account: {e}")
        log.info("✅ MongoDB connected — db: ambar")
    except Exception as e:
        log.error(f"MongoDB index error: {e}")
    return _db


def close():
    if _client:
        _client.close()


def _db_or_none():
    return _db


# ── Orders ────────────────────────────────────────────────────────────────────

# Список заказов целиком читают почти все экраны: выручка, люди, районы,
# очередь панели. Открытие AMBAR STAR — это десяток запросов подряд, и каждый
# тянул все четыреста заказов из Atlas по сети заново. Держим их две секунды:
# столько живёт одна пачка запросов от одной страницы. Любая запись сбрасывает
# кэш сразу, поэтому «свежесть» здесь ничем не жертвует — новый заказ виден в
# тот же миг, что и раньше.
_ORDERS_CACHE = {"at": 0.0, "docs": None}
_ORDERS_WIN: dict = {}          # окно по времени → (когда прочитали, заказы)
_ORDERS_TTL = 2.0


def _orders_dirty():
    _ORDERS_CACHE["docs"] = None
    _ORDERS_WIN.clear()


# ── Тест-режим ───────────────────────────────────────────────────────────────
# Тестовые заказы (test: True) и смены тест-водителя лежат в тех же коллекциях,
# но выборки по умолчанию их не видят: деньги, склад, статистика, очереди
# операторов и водителей считаются без них. Кому нужны именно они — тест-
# оператор и тест-водитель — просят test=True явно. Фильтр один на все
# выборки, чтобы тест не просочился в отчёт через забытый экран.
def _test_filt(test) -> dict:
    if test is None:
        return {}
    return {"test": True} if test else {"test": {"$ne": True}}


def _test_driver_filt(test) -> dict:
    # Имён у тест-водителей столько, сколько тест-аккаунтов (18 сен 2026 их
    # два), поэтому фильтр по набору: иначе смена второго уехала бы в деньги.
    import config_staff as _staff
    if test is None:
        return {}
    names = sorted(_staff.test_driver_names())
    return {"driver": {"$in": names}} if test else {"driver": {"$nin": names}}


async def save_order(oid: str, data: dict):
    db = _db_or_none()
    if db is None: return
    await db.orders.update_one({"order_id": oid}, {"$set": data}, upsert=True)
    _orders_dirty()


async def update_order(oid: str, **kw):
    db = _db_or_none()
    if db is None: return
    await db.orders.update_one({"order_id": oid}, {"$set": kw})
    _orders_dirty()
    if "status" in kw:
        await _offer_follow(db, oid, kw["status"])


# ── Персональные предложения (offers.py) ─────────────────────────────────────
# Документ: code, status (new → ordered → delivered), items, gift, discount,
# expires_at, order_id, used_by. Код занимается атомарно при приёме заказа.
async def offer_create(doc: dict) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    await db.offers.insert_one(dict(doc))
    return doc


async def offer_get(code: str) -> dict | None:
    db = _db_or_none()
    if db is None or not code: return None
    return await db.offers.find_one({"code": code}, {"_id": 0})


async def offer_claim(code: str, oid: str, uid, now_iso: str) -> dict | None:
    """Занять код под заказ — атомарно: два заказа по одному коду разом не
    пройдут. None — код занят, истёк или его нет."""
    db = _db_or_none()
    if db is None or not code: return None
    from pymongo import ReturnDocument
    r = await db.offers.find_one_and_update(
        {"code": code, "status": "new", "expires_at": {"$gt": now_iso}},
        {"$set": {"status": "ordered", "order_id": oid, "used_by": uid, "used_at": now_iso}},
        return_document=ReturnDocument.AFTER)
    if r:
        r.pop("_id", None)
    return r


async def offer_release(code: str, oid: str) -> bool:
    """Вернуть код в оборот — только если он занят именно этим заказом."""
    db = _db_or_none()
    if db is None or not code: return False
    r = await db.offers.update_one({"code": code, "order_id": oid, "status": "ordered"},
                                   {"$set": {"status": "new"}})
    return bool(r.modified_count)


async def offers_list(limit: int = 50) -> list:
    db = _db_or_none()
    if db is None: return []
    cur = db.offers.find({}, {"_id": 0}).sort("created_at", -1).limit(limit)
    return await cur.to_list(length=limit)


async def _offer_follow(db, oid: str, status: str) -> None:
    """Статус оффера идёт за статусом заказа (offers.follow_status): отказ и
    отмена возвращают код в оборот, доставка закрывает. Сбой здесь заказ не
    трогает — код останется занятым, это безопаснее обратного."""
    try:
        o = await db.orders.find_one({"order_id": oid}, {"_id": 0, "offer": 1})
        code = ((o or {}).get("offer") or {}).get("code")
        if not code: return
        import offers as _of
        st = _of.follow_status(status)
        if st is None: return
        await db.offers.update_one({"code": code, "order_id": oid}, {"$set": {"status": st}})
    except Exception as e:                                   # noqa: BLE001
        logging.getLogger(__name__).warning(f"[offer] follow {oid} -> {status}: {e}")


async def order_mark_arrived(oid: str, name: str, at: str) -> bool:
    """«На месте» — один раз на водителя: второе нажатие (или два разом) не
    отправит оператору то же самое ещё раз. Переназначили заказ другому —
    тот отмечается заново."""
    db = _db_or_none()
    if db is None: return False
    r = await db.orders.update_one(
        {"order_id": oid, "status": "approved", "driver_arrived_by": {"$ne": name}},
        {"$set": {"driver_arrived_at": at, "driver_arrived_by": name}})
    _orders_dirty()
    return r.modified_count > 0


# ── Экстренная ситуация ─────────────────────────────────────────────────────
# Водитель может оказаться там, где в его телефон смотрит кто-то ещё. Тогда он
# переводит приложение в скрытый режим, и оно перестаёт быть приложением
# доставки. Состояние держим на сервере, а не только в телефоне: снаружи должно
# быть видно, что человек в беде, а само приложение может быть закрыто,
# переустановлено или разряжено.
#
# pid — ключ включения: новый каждый раз, как человек спрятался. rev — номер
# версии записи, растёт с каждой переменой и сам не сбрасывается: по нему экран
# отличает свежий ответ сервера от опоздавшего (tetris_req.mode).
_PANIC_FIELDS = ("press", "off_at", "ask", "cover_msg", "district", "district_code", "operator",
                 "by", "remote", "chat_id", "districts", "kind", "driver")


async def panic_set(driver: str, on: bool, at, meta: dict = None, press: str = "", fresh: bool = False,
                    pid: str = "") -> bool:
    """False — сервер это уже знал: такое нажатие приходило или штора и так снята.

    press — номер нажатия «спрятаться». Страница повторяет запрос, пока не
    услышит ответ, и номер у повторов один. Он остаётся в записи и после выхода:
    запрос, застрявший в сети, не спрячет того, кто уже вышел. Проверка и запись —
    одно действие: сеть вернулась, и повторы приходят разом.

    fresh — прячем за другого человека: уже спрятанного не трогаем, двое нажали
    разом — спрятал один. pid — снимаем именно это включение: пока смотрели на
    карточку, режим могли снять и включить заново."""
    db = _db_or_none()
    if db is None: return True
    номер = {"press": press} if press else {}
    if not on:
        было = await db.panic.find_one_and_update(
            {"_id": driver, **({"on": True, **_panic_pid(pid)} if pid else {})},
            {"$set": {"on": False, "off_at": at, **номер}, "$inc": {"rev": 1}}, upsert=bool(press) and not pid)
        return bool((было or {}).get("on"))
    новое = {"on": True, "at": at, "pid": secrets.token_hex(6), **(meta or {}), **номер}
    try:
        await db.panic.update_one(
            {"_id": driver, **({"press": {"$ne": press}} if press else {}), **({"on": {"$ne": True}} if fresh else {})},
            {"$set": новое, "$unset": {k: "" for k in _PANIC_FIELDS if k not in новое}, "$inc": {"rev": 1}}, upsert=True)
    except DuplicateKeyError:      # запись есть, и номер в ней этот же — или человек уже спрятан
        return False
    return True


def _panic_pid(pid: str) -> dict:
    """Запись этого включения. У спрятавшихся до 31 дек 2026 ключа нет — вместо него время."""
    return {"$or": [{"pid": pid}, {"pid": {"$exists": False}, "at": pid}]}


async def panic_get(driver: str) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    doc = await db.panic.find_one({"_id": driver})
    return doc if (doc or {}).get("on") else None


async def panic_doc(who: str) -> dict | None:
    """Запись шторы целиком, включена она или уже снята: в ней лежит id
    прикрытия, а снимать его приходится как раз после выключения."""
    db = _db_or_none()
    if db is None: return None
    return await db.panic.find_one({"_id": who})


async def panic_chat(chat_id: int) -> dict | None:
    """Включённая штора этого чата. Общий планшет прячется под именем своего
    аккаунта, а звонят ему как устройству — найти его можно только по чату."""
    db = _db_or_none()
    if db is None: return None
    return await db.panic.find_one({"on": True, "chat_id": int(chat_id)})


async def panic_cover(who: str, msg_id: int) -> bool:
    """Запомнить прикрытие у включённой шторы. False — её уже сняли: чат чистится
    не мгновенно, и человек мог выйти раньше. Включать её заново нельзя — сервер
    считал бы вышедшего спрятанным, и бот ему больше не позвонил бы."""
    db = _db_or_none()
    if db is None: return True
    r = await db.panic.update_one({"_id": who, "on": True}, {"$set": {"cover_msg": int(msg_id)}})
    return bool(r.matched_count)


async def panic_all() -> list:
    """Кто сейчас в скрытом режиме — для панели и для владельца."""
    db = _db_or_none()
    if db is None: return []
    return await db.panic.find({"on": True}).to_list(length=50)


async def panic_docs(names: list) -> dict:
    """Записи режима этих водителей, включён он или снят: {имя: запись}."""
    db = _db_or_none()
    if db is None: return {}
    return {d["_id"]: d for d in await db.panic.find({"_id": {"$in": list(names)}}).to_list(length=200)}


# Водитель сам из режима не выходит (владелец, 31 дек 2026): он просит, а снимает
# оператор или старший — tetris_req.py. Запрос лежит в записи режима, поле ask:
# спрятался заново — прежнего запроса в ней нет.
async def panic_ask(driver: str, ask: dict, pid: str = "") -> bool:
    """False — режима нет, запрос уже ждёт или это повтор того, на который ответили.
    pid — в каком включении попросили: на следующее просьба не переносится."""
    db = _db_or_none()
    if db is None: return False
    r = await db.panic.update_one(
        {"_id": driver, "on": True, "ask.status": {"$ne": "open"}, **(_panic_pid(pid) if pid else {}),
         **({"ask.press": {"$ne": ask["press"]}} if ask.get("press") else {})},
        {"$set": {"ask": ask}, "$inc": {"rev": 1}})
    return bool(r.matched_count)


async def panic_ask_get(rid: str) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    return await db.panic.find_one({"ask.id": rid})


async def panic_asks() -> list:
    """Запросы, которые ждут решения, — старые первыми."""
    db = _db_or_none()
    if db is None: return []
    return await db.panic.find({"on": True, "ask.status": "open"}).sort("ask.at", 1).to_list(length=50)


async def panic_decided(since: str) -> list:
    """Запросы, на которые ответили с этой минуты: чем кончилось — тем, у кого карточка ещё на экране."""
    db = _db_or_none()
    if db is None: return []
    return await db.panic.find({"ask.status": {"$in": ["ok", "no"]}, "ask.decided_at": {"$gte": since}}).to_list(length=50)


async def panic_ask_msgs(rid: str, msgs: list) -> dict | None:
    """Где лежат сообщения с кнопками. Ответ — запись целиком: пока их рассылали,
    запрос могли и решить."""
    db = _db_or_none()
    if db is None: return None
    from pymongo import ReturnDocument
    return await db.panic.find_one_and_update(
        {"ask.id": rid}, {"$set": {"ask.msgs": msgs}}, return_document=ReturnDocument.AFTER)


async def panic_decide(rid: str, ok: bool, by: str, at: str) -> dict | None:
    """Ответ на запрос вместе с самим режимом — одно действие: кто нажал первым, тот
    и решил, и решение не остаётся без выхода. None — запрос уже не ждёт."""
    db = _db_or_none()
    if db is None: return None
    from pymongo import ReturnDocument
    return await db.panic.find_one_and_update(
        {"ask.id": rid, "ask.status": "open", "on": True},
        {"$set": {"ask.status": "ok" if ok else "no", "ask.by": by, "ask.decided_at": at,
                  **({"on": False, "off_at": at} if ok else {})}, "$inc": {"rev": 1}},
        return_document=ReturnDocument.AFTER)


# ── Переписка по заказу ─────────────────────────────────────────────────────
# Водитель и оператор разговаривают о конкретном заказе — и разговор живёт на
# самом заказе, а не отдельной перепиской. Причина простая: обсуждают всегда
# «этот адрес», «эти бутылки», и через неделю в споре нужна не переписка, а
# заказ вместе с ней.
#
# Кто где остановился, помним двумя метками времени, а не флагом «прочитано» на
# каждом сообщении: сторон всего две, и вопрос у обеих один — есть ли что-то
# новее того, что я видел.
async def order_chat_add(oid: str, msg: dict) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    from pymongo import ReturnDocument
    doc = await db.orders.find_one_and_update(
        {"order_id": oid},
        {"$push": {"chat": msg},
         "$set": {"chat_at": msg.get("at"),
                  # Своё сообщение писавший уже видел — иначе счётчик
                  # непрочитанного загорелся бы у самого автора.
                  f"chat_seen_{msg.get('by')}": msg.get("at")}},
        projection={"_id": 0}, return_document=ReturnDocument.AFTER)
    if doc: _orders_dirty()
    return doc


async def order_chat_seen(oid: str, side: str, at: str) -> None:
    db = _db_or_none()
    if db is None: return
    await db.orders.update_one({"order_id": oid}, {"$set": {f"chat_seen_{side}": at}})
    _orders_dirty()


async def get_order(oid: str) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    return await db.orders.find_one({"order_id": oid}, {"_id": 0})


async def get_order_by_client_req(customer_id: int, client_req: str) -> dict | None:
    """Последний заказ клиента с этим ключом попытки (api_server.handle_create_order:
    повтор той же попытки получает уже записанный заказ, а не второй)."""
    db = _db_or_none()
    if db is None: return None
    return await db.orders.find_one({"customer_id": customer_id, "client_req": client_req},
                                    {"_id": 0}, sort=[("timestamp", -1)])


async def get_active_orders(telegram_id: int) -> list:
    """Return all pending/approved/delivered orders for a user, newest first.
    Delivered orders are included so the in-app review UI can be shown,
    but excluded once the user has already submitted a review."""
    db = _db_or_none()
    if db is None: return []
    cursor = db.orders.find(
        {"customer_id": telegram_id, "status": {"$in": ["pending", "approved", "delivered"]},
         "$or": [
             {"status": {"$in": ["pending", "approved"]}},
             {"status": "delivered", "review_score": {"$exists": False}, "review_skipped": {"$ne": True}},
         ]},
        {"_id": 0},
        sort=[("timestamp", -1)]
    )
    return await cursor.to_list(length=10)


async def get_all_orders(office_id=None, *, test=False) -> dict:
    """Returns {order_id: order_doc, ...}.

    office_id can be:
      • None  → no office filter (returns all orders)
      • str   → orders from that single office
      • list  → orders from any office in the list (used by operators who
                handle multiple offices — central+north+south, etc.)
    Empty list is treated as 'no orders for this operator' to avoid
    accidentally returning everyone's orders to a non-operator."""
    import time as _t
    db = _db_or_none()
    if db is None: return {}
    if office_id is None:
        if test is False and _ORDERS_CACHE["docs"] is not None and \
           _t.monotonic() - _ORDERS_CACHE["at"] < _ORDERS_TTL:
            return _ORDERS_CACHE["docs"]
        filt = {}
    elif isinstance(office_id, (list, tuple, set)):
        if not office_id:
            return {}
        filt = {"office_id": {"$in": list(office_id)}}
    else:
        filt = {"office_id": office_id}
    filt.update(_test_filt(test))
    cursor = db.orders.find(filt, {"_id": 0})
    # Без потолка. Здесь стояло length=2000 с переезда на Mongo (24 мар 2026,
    # заказов тогда были десятки) — и без сортировки: на 2001-м заказе самые
    # свежие молча выпали бы из очереди планшета, бота оператора и экранов
    # STAR. Найдено 13 ноя 2026 на 1927 заказах, до потолка оставалось 73.
    docs = await cursor.to_list(length=None)
    out = {o["order_id"]: o for o in docs}
    if office_id is None and test is False:
        _ORDERS_CACHE["docs"] = out
        _ORDERS_CACHE["at"] = _t.monotonic()
    return out


async def orders_from(since_iso: str, *, test=False) -> dict:
    """Заказы с указанного момента плюс все незакрытые — их возраст не важен.

    Экраны считают деньги за окно, а не за всю историю. Читать ради «сегодня»
    четыреста заказов — это мегабайт по сети, и на нашем тарифе Atlas он идёт
    семь секунд: скорость там режется по объёму, а не по числу запросов.
    Незакрытые берём любого возраста: заказ, висящий с ночи, обязан попасть в
    «в работе» независимо от выбранного окна.
    """
    import time as _t
    db = _db_or_none()
    if db is None: return {}
    key = (since_iso, test)
    hit = _ORDERS_WIN.get(key)
    if hit and _t.monotonic() - hit[0] < _ORDERS_TTL:
        return hit[1]
    # Не тащим то, чем экран денег не пользуется: готовые строки чека и номера
    # сообщений в телеграме занимают треть каждого заказа и нужны только боту.
    cur = db.orders.find({"$or": [
        {"timestamp": {"$gte": since_iso}},
        {"status": {"$in": ["pending", "approved"]}},
    ], **_test_filt(test)}, {"_id": 0, "item_lines": 0, "op_msg_ids": 0, "customer_msg_ids": 0,
         "_delivered_notif_msgs": 0})
    # Без потолка, как и get_all_orders: окно в две тысячи заказов обрезалось
    # бы так же молча (13 ноя 2026).
    docs = await cur.to_list(length=None)
    out = {o["order_id"]: o for o in docs}
    # Панель открывает несколько экранов сразу, и все спрашивают одно окно.
    # Держим его те же две секунды, что и полный список.
    if len(_ORDERS_WIN) > 8: _ORDERS_WIN.clear()
    _ORDERS_WIN[key] = (_t.monotonic(), out)
    return out


async def get_user_orders(tg_id: int) -> list:
    db = _db_or_none()
    if db is None: return []
    # Match both int and string customer_id (handles DB migration type mismatches)
    cursor = db.orders.find(
        {"customer_id": {"$in": [tg_id, str(tg_id)]}},
        {"_id": 0}
    ).sort("timestamp", -1)
    return await cursor.to_list(length=200)


# ── Users ─────────────────────────────────────────────────────────────────────

async def upsert_user(telegram_id: int, **fields):
    """Upsert user doc. Matches existing schema field names."""
    db = _db_or_none()
    if db is None: return
    now = datetime.now(timezone.utc)
    fields["last_seen"] = now
    # Move phone → add to phones array if provided
    phone = fields.pop("phone", None)
    set_fields = fields
    update = {
        "$set": set_fields,
        "$setOnInsert": {
            "telegram_id": telegram_id,
            "is_banned": False,
            "first_seen": now,
            "orders_total": 0,
            "orders_done": 0,
            "orders_declined": 0,
            "total_spent": 0,
            "support_tickets": 0,
            "notes": "",
            "verified": False,
            "verify_requested": False,
        },
    }
    if phone:
        # Normalize to digits only so "+971 50 123 4567" and "971501234567"
        # don't both get stored as separate entries in the phones array.
        digits = re.sub(r"\D", "", str(phone))
        if digits:
            update["$addToSet"] = {"phones": digits}
    await db.users.update_one({"telegram_id": telegram_id}, update, upsert=True)


async def get_user(telegram_id: int) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    return await db.users.find_one({"telegram_id": telegram_id}, {"_id": 0})


async def is_banned(telegram_id: int) -> bool:
    u = await get_user(telegram_id)
    if not u:
        return False
    # New schema: explicit is_banned field
    if u.get("is_banned") is True:
        return True
    # Old schema fallback: documents migrated from JSON had ban_reason but no is_banned field.
    # If is_banned is not explicitly False (i.e. was never set) and ban_reason exists → banned.
    if u.get("is_banned") is None and u.get("ban_reason"):
        # Backfill the field so future checks are fast
        db = _db_or_none()
        if db is not None:
            try:
                await db.users.update_one(
                    {"telegram_id": telegram_id},
                    {"$set": {"is_banned": True}}
                )
            except Exception:
                pass
        return True
    return False


async def ban_user(telegram_id: int, reason: str, by: int):
    db = _db_or_none()
    if db is None: return
    await db.users.update_one(
        {"telegram_id": telegram_id},
        {"$set": {"is_banned": True, "ban_reason": reason, "banned_by": by,
                  "banned_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True,
    )


async def unban_user(telegram_id: int):
    db = _db_or_none()
    if db is None: return
    await db.users.update_one(
        {"telegram_id": telegram_id},
        {"$set": {"is_banned": False, "ban_reason": None, "banned_by": None, "banned_at": None}},
    )


async def _increment_user(telegram_id: int, **counters):
    """Atomically increment numeric fields on a user doc."""
    db = _db_or_none()
    if db is None: return
    await db.users.update_one({"telegram_id": telegram_id}, {"$inc": counters})


async def get_all_banned() -> list:
    db = _db_or_none()
    if db is None: return []
    cursor = db.users.find({"is_banned": True}, {"_id": 0})
    return await cursor.to_list(length=500)


# ── Addresses ─────────────────────────────────────────────────────────────────

async def save_address(telegram_id: int, addr_entry: dict):
    """Адрес клиента — в его профиль, наверх списка, максимум восемь.

    Приложение держит адреса в памяти телефона, и до сих пор этим всё и
    заканчивалось: в заказ уезжала копия строки, а в базе у человека адресов
    не было вовсе. Отсюда «нет сохранённых адресов» у клиента, который только
    что сделал заказ, и невозможность подсказать адрес оператору по телефону.
    Теперь каждый заказ пополняет книгу адресов: повтор не плодим, считаем,
    сколько раз ездили, и помним, когда были в последний раз."""
    db = _db_or_none()
    if db is None: return
    addr = (addr_entry.get("address") or "").strip()
    if not addr:
        return
    u = await get_user(telegram_id) or {}
    lst = list(u.get("addresses", []) or [])
    norm = addr.lower()
    prev = next((a for a in lst if (a.get("address") or "").strip().lower() == norm), None)
    lst = [a for a in lst if (a.get("address") or "").strip().lower() != norm]
    entry = {**(prev or {}), **{k: v for k, v in addr_entry.items() if v not in (None, "", {})}}
    entry["address"] = addr
    entry["orders"] = int((prev or {}).get("orders") or 0) + 1
    entry["used_at"] = addr_entry.get("used_at") or datetime.now(timezone.utc).isoformat()
    if not prev:
        entry["first_at"] = entry["used_at"]
    lst.insert(0, entry)
    await upsert_user(telegram_id, addresses=lst[:8])


# ── User state ────────────────────────────────────────────────────────────────

async def get_ustate(telegram_id: int) -> dict:
    u = await get_user(telegram_id)
    return (u or {}).get("state", {})


async def set_ustate(telegram_id: int, data: dict):
    await upsert_user(telegram_id, state=data)


async def upd_ustate(telegram_id: int, **kw):
    u     = await get_user(telegram_id) or {}
    state = {**u.get("state", {}), **kw}
    await upsert_user(telegram_id, state=state)


# ── Support messages ──────────────────────────────────────────────────────────

async def get_support_conv(conv_key: str) -> list:
    db = _db_or_none()
    if db is None: return []
    doc = await db.support_messages.find_one({"conv_key": conv_key})
    return doc.get("messages", []) if doc else []


async def support_threads_brief(limit: int = 300) -> list:
    """Все переписки, но только с последним сообщением каждой.

    Список тикетов в панели оператора обновляется постоянно, а переписки растут;
    тянуть их целиком ради одной строки предпросмотра — лишний мегабайт на
    каждый опрос."""
    db = _db_or_none()
    if db is None: return []
    cursor = db.support_messages.find(
        {}, {"_id": 0, "conv_key": 1, "channel": 1, "seen_operator": 1,
             "messages": {"$slice": -1}})
    return await cursor.to_list(length=limit)


async def support_mark_seen(conv_key: str, ts: str):
    """Оператор открыл переписку — значит прочитал её по это сообщение.

    Хранится метка времени последнего увиденного сообщения, а не флаг: придёт
    новое — переписка снова станет непрочитанной сама, без отдельного сброса."""
    db = _db_or_none()
    if db is None or not ts:
        return
    await db.support_messages.update_one(
        {"conv_key": conv_key}, {"$set": {"seen_operator": str(ts)}}, upsert=True)


async def users_by_ids(ids: list) -> dict:
    """Пачкой: {telegram_id: user}. По одному — это N запросов на список."""
    db = _db_or_none()
    if db is None: return {}
    try:
        want = [int(i) for i in ids]
    except (TypeError, ValueError):
        return {}
    if not want: return {}
    docs = await db.users.find({"telegram_id": {"$in": want}}, {"_id": 0}).to_list(length=len(want) + 10)
    return {int(d.get("telegram_id") or 0): d for d in docs}


async def get_recent_support_convs(limit: int = 50) -> list:
    """Recent support conversations, newest-last-message first (owner app list)."""
    db = _db_or_none()
    if db is None: return []
    docs = await db.support_messages.find({}, {"_id": 0}).to_list(length=500)
    docs.sort(key=lambda d: (d.get("messages") or [{}])[-1].get("ts", ""), reverse=True)
    return docs[:limit]


async def append_support_msg(conv_key: str, msg: dict):
    """Дописать сообщение в переписку поддержки. Запись одна на все входы —
    support_core.append: у сообщения появляются имя и номер, а состояние
    переписки (ждёт ли клиент ответа, кто ведёт) меняется той же операцией.
    База недоступна — исключение, а не молчаливое «записано»."""
    import support_core
    return (await support_core.append(conv_key, dict(msg))).msg


async def save_support_map_entry(fwd_id: str, entry: dict):
    db = _db_or_none()
    if db is None: return
    await db.support_map.update_one(
        {"fwd_msg_id": fwd_id},
        {"$set": {**entry, "fwd_msg_id": fwd_id}},
        upsert=True,
    )


async def save_support_fwd_id(conv_key: str, ts: str, op_id: int, fwd_msg_id: int):
    """Map a message timestamp to its forwarded Telegram message ID per operator."""
    db = _db_or_none()
    if db is None: return
    await db.support_fwd_ids.update_one(
        {"conv_key": conv_key, "ts": ts, "op_id": op_id},
        {"$set": {"fwd_msg_id": fwd_msg_id}},
        upsert=True,
    )


async def get_support_fwd_id(conv_key: str, ts: str, op_id: int) -> int | None:
    """Look up the forwarded Telegram message ID for a given message."""
    db = _db_or_none()
    if db is None: return None
    doc = await db.support_fwd_ids.find_one(
        {"conv_key": conv_key, "ts": ts, "op_id": op_id}
    )
    return doc.get("fwd_msg_id") if doc else None


async def get_support_map_entry(fwd_id: str) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    return await db.support_map.find_one({"fwd_msg_id": fwd_id}, {"_id": 0})


async def set_user_field(telegram_id: int, **fields):
    """Set arbitrary fields on a user document."""
    db = _db_or_none()
    if db is None: return
    await db.users.update_one({"telegram_id": telegram_id}, {"$set": fields})


async def friend_opened(telegram_id: int) -> bool:
    """Новый человек, пришедший в бот по ссылке клиента (referred_new), впервые открыл приложение.
    Отмечаем один раз: следующие запуски ничего не меняют."""
    db = _db_or_none()
    if db is None: return False
    r = await db.users.update_one(
        {"telegram_id": telegram_id, "referred_new": True, "ref_opened_at": {"$exists": False}},
        {"$set": {"ref_opened_at": datetime.now(timezone.utc)}})
    return r.modified_count == 1


async def friends_opened(inviters) -> dict:
    """{пригласивший: сколько новых людей пришли по его ссылке и открыли приложение}. Счётчика нет —
    считаем самих людей, поэтому никто не зачтётся дважды."""
    db = _db_or_none()
    if db is None: raise RuntimeError("DB unavailable")
    n = {}
    async for u in db.users.find({"referred_by": {"$in": list(inviters)}, "referred_new": True,
                                  "ref_opened_at": {"$exists": True}}, {"_id": 0, "referred_by": 1}):
        n[u["referred_by"]] = n.get(u["referred_by"], 0) + 1
    return n


async def verify_user(telegram_id: int):
    """Mark user as verified (operator-approved)."""
    db = _db_or_none()
    if db is None: return
    await db.users.update_one(
        {"telegram_id": telegram_id},
        {"$set": {"verified": True, "verified_at": datetime.now(timezone.utc).isoformat()}},
    )


async def decline_verification(telegram_id: int):
    """Mark user's verification as declined."""
    db = _db_or_none()
    if db is None: return
    await db.users.update_one(
        {"telegram_id": telegram_id},
        {"$set": {"verify_declined": True, "verify_declined_at": datetime.now(timezone.utc).isoformat()}},
    )


async def undecline_verification(telegram_id: int):
    """Remove verification decline flag (for re-verification)."""
    db = _db_or_none()
    if db is None: return
    await db.users.update_one(
        {"telegram_id": telegram_id},
        {"$set": {"verify_declined": False, "verify_declined_at": None}},
    )


async def get_declined_verification_users() -> list:
    """Return users whose verification was declined."""
    db = _db_or_none()
    if db is None: return []
    cursor = db.users.find(
        {"verify_declined": True, "$or": [{"verified": False}, {"verified": {"$exists": False}}]},
        {"_id": 0}
    )
    return await cursor.to_list(length=200)


async def get_pending_orders_for_user(customer_id: int) -> list:
    """Return pending orders for a given customer."""
    db = _db_or_none()
    if db is None: return []
    cursor = db.orders.find(
        {"customer_id": customer_id, "status": "pending"},
        {"_id": 0}
    )
    return await cursor.to_list(length=50)


async def submit_verify_request(telegram_id: int, recommender_name: str, recommender_phone: str,
                                 source: str = "", source_detail: str = ""):
    """Store verification request info and mark as pending."""
    db = _db_or_none()
    if db is None: return
    fields = {
        "verify_requested": True,
        "verify_source": source,
        "verify_source_detail": source_detail,
        "verify_recommender_name": recommender_name,
        "verify_recommender_phone": recommender_phone,
        "verify_requested_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.users.update_one(
        {"telegram_id": telegram_id},
        {"$set": fields},
    )


# ── Shifts ────────────────────────────────────────────────────────────────────

async def open_shift(operator_id: int, office_id: str = None):
    """Open a new shift for an operator. Close any existing open shift first."""
    db = _db_or_none()
    if db is None: return
    # Close any existing open shift
    await db.shifts.update_many(
        {"operator_id": operator_id, "status": "open"},
        {"$set": {"status": "closed", "closed_at": datetime.now(timezone.utc).isoformat()}},
    )
    await db.shifts.insert_one({
        "operator_id": operator_id,
        "office_id": office_id,
        "status": "open",
        "opened_at": datetime.now(timezone.utc).isoformat(),
        "closed_at": None,
    })


async def close_shift(operator_id: int) -> dict | None:
    """Close the active shift and return the shift doc."""
    db = _db_or_none()
    if db is None: return None
    now = datetime.now(timezone.utc).isoformat()
    shift = await db.shifts.find_one(
        {"operator_id": operator_id, "status": "open"}, {"_id": 0}
    )
    if not shift:
        return None
    await db.shifts.update_one(
        {"operator_id": operator_id, "status": "open"},
        {"$set": {"status": "closed", "closed_at": now}},
    )
    shift["closed_at"] = now
    shift["status"] = "closed"
    return shift


async def get_active_shift(operator_id: int) -> dict | None:
    """Return the currently open shift for an operator, or None."""
    db = _db_or_none()
    if db is None: return None
    return await db.shifts.find_one(
        {"operator_id": operator_id, "status": "open"}, {"_id": 0}
    )


async def get_orders_in_range(start_iso: str, end_iso: str, office_id: str = None,
                              limit: int | None = 500, fields: list = None, *,
                              test=False) -> list:
    """Заказы за период.

    limit обрезает по убыванию времени, то есть отрезает всегда самое старое.
    Для суток пятисот хватает с запасом, а на длинных окнах такая обрезка
    выглядит как «в начале месяца ничего не продавали» — и портит ровно те
    числа, ради которых длинное окно и берут. Кто просит месяц и больше,
    передаёт limit=None: пусть лучше запрос будет тяжелее, чем итог неверным.

    fields — проекция: на длинных окнах из заказа нужны четыре поля, а не
    адреса с перепиской. Меньше байтов по сети — быстрее и дешевле."""
    db = _db_or_none()
    if db is None: return []
    filt = {"timestamp": {"$gte": start_iso, "$lte": end_iso}, **_test_filt(test)}
    if office_id:
        filt["office_id"] = office_id
    proj = {"_id": 0}
    if fields:
        proj.update({f: 1 for f in fields})
    cursor = db.orders.find(filt, proj).sort("timestamp", -1)
    return await cursor.to_list(length=limit)


async def get_unverified_users_with_orders() -> list:
    """Return users who are not verified and have placed at least one order."""
    db = _db_or_none()
    if db is None: return []
    # Get distinct customer_ids from orders
    order_cids = await db.orders.distinct("customer_id")
    # Normalize to int (handles possible string ids)
    int_cids = set()
    for c in order_cids:
        try:
            int_cids.add(int(c))
        except (ValueError, TypeError):
            pass
    if not int_cids:
        return []
    cursor = db.users.find(
        {"telegram_id": {"$in": list(int_cids)}, "$or": [{"verified": False}, {"verified": {"$exists": False}}]},
        {"_id": 0}
    )
    return await cursor.to_list(length=200)


async def get_customers_invited_by(operator_id: int) -> list:
    """Return customers who joined via this operator's /start op_<id> link."""
    db = _db_or_none()
    if db is None: return []
    cursor = db.users.find(
        {"invited_by_operator": operator_id},
        {"_id": 0}
    ).sort("invited_at", -1)
    return await cursor.to_list(length=500)


async def get_common_invite_customers() -> list:
    """Return customers who joined via the common /start op link (invited_by_operator=0)."""
    db = _db_or_none()
    if db is None: return []
    cursor = db.users.find(
        {"invited_by_operator": 0},
        {"_id": 0}
    ).sort("invited_at", -1)
    return await cursor.to_list(length=500)


async def get_owner_prefs(owner_id: int) -> dict:
    """Notification preferences for one owner — what events they want pushed
    via @ambar_manage_bot.  Returns sensible defaults if nothing saved yet."""
    db = _db_or_none()
    if db is None: return {}
    doc = await db.owner_prefs.find_one({"owner_id": owner_id}, {"_id": 0})
    if not doc:
        return {
            "owner_id": owner_id,
            "master": True,
            "preset": "important",
            "quiet": {"enabled": False, "from": "22:00", "to": "08:00"},
            "prefs": dict(_DEFAULT_PREFS),
        }
    if "prefs_json" in doc:
        try:
            doc["prefs"] = json.loads(doc.pop("prefs_json"))
        except Exception:
            doc["prefs"] = {}
    return doc


async def set_owner_prefs(owner_id: int, body: dict) -> None:
    """Upsert the full notif-pref doc. The prefs dict (which has dotted keys
    like 'orders.new') is stored as a JSON string to avoid MongoDB dot-notation
    issues."""
    db = _db_or_none()
    if db is None: return
    doc = {
        "owner_id": owner_id,
        "master": body.get("master", True),
        "preset": body.get("preset", "custom"),
        "quiet": body.get("quiet", {}),
        "prefs_json": json.dumps(body.get("prefs", {})),
        "revThreshold": body.get("revThreshold", 10000),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.owner_prefs.update_one(
        {"owner_id": owner_id},
        {"$set": doc},
        upsert=True,
    )
    log.info(f"[owner-prefs] saved for {owner_id}: master={doc['master']}")


async def set_quiet_msg_id(owner_id: int, msg_id: int | None) -> None:
    """Store the Telegram message_id of the quiet-mode indicator message."""
    db = _db_or_none()
    if db is None: return
    if msg_id is None:
        await db.owner_prefs.update_one(
            {"owner_id": owner_id}, {"$unset": {"_quiet_msg_id": ""}})
    else:
        await db.owner_prefs.update_one(
            {"owner_id": owner_id}, {"$set": {"_quiet_msg_id": msg_id}})


async def get_quiet_msg_id(owner_id: int) -> int | None:
    """Get the stored quiet-mode Telegram message_id."""
    db = _db_or_none()
    if db is None: return None
    doc = await db.owner_prefs.find_one(
        {"owner_id": owner_id}, {"_id": 0, "_quiet_msg_id": 1})
    return (doc or {}).get("_quiet_msg_id")


_DEFAULT_PREFS = {
    "orders.new": True, "orders.new500": False, "orders.new1000": True,
    "orders.free": True,                     # заказ без оплаты — тревога всем, мимо настроек
    "orders.delivered": False, "orders.cancelled": True, "orders.declined": True,
    "orders.driver_done": True, "orders.reverted": True, "orders.edited": True,
    "orders.backfilled": True,
    "timing.late45": True, "timing.notAccepted5": True, "timing.enroute30": False,
    # Клиент оформил заказ и завис на анкете верификации: заказ операторам не
    # виден, пока он её не отправит (21 сен 2026).
    "orders.verify_stuck": True,
    "reviews.bad3": True, "reviews.good5": False, "reviews.comment": True, "reviews.any": False,
    "digest.morning": True, "digest.evening": True, "digest.weekly": False, "digest.monthly": False,
    "stock.low": True, "stock.out": True,
    # Списание — это убыток, и узнавать о нём из отчёта в конце месяца поздно.
    "stock.writeoff": True,
    # Смена закрыта у всех — с этим сообщением приходит и заявка в магазин:
    # выключать его незачем, но право такое есть.
    "shift.closed": True,
    # Приёмка: итог по району и отдельно — то, на что стоит посмотреть глазами.
    "supply.done": True, "supply.flag": True,
    # Водитель просит завершить приёмку, не отсканировав остаток, — решение
    # за старшим (владелец, 4 ноя 2026). Уходит всем, мимо настроек; ключ
    # здесь — ради архива и списка событий.
    "supply.finreq": True,
    # Ревизию провёл водитель района — итог старшему (владелец, 19 сен 2026:
    # «по итогам ревизии отчёт старшему должен приходить и операторам»).
    "stock.audit": True,
    "customers.new": False, "customers.verify": True, "customers.verified": True, "customers.vip": False,
    "customers.vipReturn": False, "customers.vipChurn": False,
    "ops.officeEmpty": True,
    # Чужая бутылка у водителя — не паника, но владелец должен узнать в тот же
    # день: по умолчанию включено.
    "qr.alien": True,
    # Наклейка, которой нет в реестре: решение за владельцем, и без этой вести
    # находка так и останется лежать в СТАРе незамеченной (25 сен 2026).
    "qr.found": True,
    # Экстренная ситуация у водителя. Выключить нельзя по смыслу — здесь стоит
    # ради того, чтобы событие было в общем списке уведомлений.
    "driver.panic": True,
    # Водитель открыл смену позже 18:00 (владелец, 22 сен 2026: «это правило»,
    # с 15:00 переделано на 18:00 тем же днём).
    "driver.late_shift": True,
    # Смена открыта и к 07:00 не закрыта — штраф на решение (владелец, 3 ноя 2026).
    "driver.shift_left": True,
    # Принял машину: снимок одометра и пробег, вписанный руками. Новенький или
    # вернувшийся из отпуска, без этого на смену не выйдет (29 сен 2026).
    "driver.car_intake": True,
    "finance.revenueLow": True, "finance.avgDrop": True,
    "finance.cancelSpike": True, "finance.record": False, "finance.tipHigh": False,
    "support.new": False, "support.noreply": True, "support.complaint": True, "support.escalation": False,
    "support.replied": True,
    "system.botDown": True, "system.apiErrors": True, "system.dbDown": True, "system.deploy": False,
    "delivery.browser": True,
}


async def ensure_owner_prefs(owner_id: int) -> None:
    """Atomic: create a default prefs doc only if none exists.
    Also cleans up duplicate docs and migrates old prefs→prefs_json."""
    db = _db_or_none()
    if db is None or not owner_id: return

    # 1. Delete ALL duplicate docs for this owner, keeping only the newest.
    cursor = db.owner_prefs.find({"owner_id": owner_id}, {"_id": 1, "updated_at": 1})
    docs = await cursor.to_list(length=50)
    if len(docs) > 1:
        docs.sort(key=lambda d: d.get("updated_at", ""), reverse=True)
        dup_ids = [d["_id"] for d in docs[1:]]
        await db.owner_prefs.delete_many({"_id": {"$in": dup_ids}})
        log.info(f"[owner-prefs] cleaned {len(dup_ids)} duplicate docs for {owner_id}")

    # 2. Atomic upsert: insert defaults only if no doc exists.
    await db.owner_prefs.update_one(
        {"owner_id": owner_id},
        {"$setOnInsert": {
            "owner_id": owner_id,
            "master": True,
            "preset": "important",
            "quiet": {"enabled": False, "from": "22:00", "to": "08:00"},
            "prefs_json": json.dumps(_DEFAULT_PREFS),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }},
        upsert=True,
    )

    # 3. Migrate old format (prefs dict → prefs_json string).
    doc = await db.owner_prefs.find_one({"owner_id": owner_id})
    if doc and "prefs_json" not in doc and isinstance(doc.get("prefs"), dict):
        await db.owner_prefs.update_one(
            {"_id": doc["_id"]},
            {"$set": {"prefs_json": json.dumps(doc["prefs"])}, "$unset": {"prefs": ""}},
        )


async def get_owners_subscribed_to(event_key: str) -> list:
    """Return owner_ids whose prefs have event_key enabled, master is on,
    and we're not in their quiet hours.

    Managers who have never opened the dashboard (no prefs doc) get
    _DEFAULT_PREFS applied — so they receive important notifications
    out of the box.  Once they save any prefs, only those are used."""
    db = _db_or_none()
    if db is None: return []

    # 1. Fetch ALL prefs docs (including master=False) so we know who has
    #    explicitly configured their prefs.
    cursor = db.owner_prefs.find(
        {},
        {"_id": 0, "owner_id": 1, "master": 1, "quiet": 1,
         "prefs_json": 1, "prefs": 1, "updated_at": 1},
    )
    rows = await cursor.to_list(length=200)

    # Deduplicate: if multiple docs exist for one owner_id, use the newest.
    best: dict[int, dict] = {}
    for r in rows:
        oid = r.get("owner_id")
        if oid is None:
            continue
        prev = best.get(oid)
        if prev is None or (r.get("updated_at", "") > prev.get("updated_at", "")):
            best[oid] = r

    configured_ids = set(best.keys())

    # 2. Collect every manager ID (env owners + env managers + DB managers).
    all_manager_ids = set(OWNER_IDS) | set(MANAGER_IDS)
    try:
        db_managers = await get_managers()
        for m in db_managers:
            if not m.get("blocked"):
                all_manager_ids.add(m["telegram_id"])
    except Exception:
        pass

    # 3. Managers without a prefs doc get _DEFAULT_PREFS.
    for mid in all_manager_ids:
        if mid not in configured_ids:
            best[mid] = {
                "owner_id": mid,
                "master": True,
                "prefs_json": json.dumps(_DEFAULT_PREFS),
            }

    # 4. Filter by master, event_key, and quiet hours.
    out = []
    now_h = datetime.now(timezone.utc).astimezone(timezone(timedelta(hours=4))).hour
    for r in best.values():
        if r.get("master") is False:
            continue
        if "prefs_json" in r:
            try:
                p = json.loads(r["prefs_json"])
            except Exception:
                p = {}
        else:
            p = r.get("prefs") or {}
        # Ключа может не быть вовсе: событие завели позже, чем человек сохранил
        # настройки. Молчать в этом случае — худший вариант: он не отказывался,
        # он просто не знал. Берём значение по умолчанию.
        if not p.get(event_key, _DEFAULT_PREFS.get(event_key, False)):
            continue
        q = r.get("quiet") or {}
        if q.get("enabled"):
            try:
                from_h = int(str(q.get("from","22:00")).split(":")[0])
                to_h   = int(str(q.get("to","08:00")).split(":")[0])
                in_quiet = (now_h >= from_h or now_h < to_h) if from_h >= to_h else (from_h <= now_h < to_h)
                if in_quiet:
                    continue
            except Exception:
                pass
        out.append(r["owner_id"])
    return out


async def get_all_manager_ids() -> list:
    """Every owner/manager id (env owners + env managers + active DB managers),
    ignoring prefs/master/quiet — for force-delivering critical notifications
    (e.g. crypto-paid orders) that must reach owners regardless of filters."""
    ids = set(OWNER_IDS) | set(MANAGER_IDS)
    try:
        for m in await get_managers():
            if not m.get("blocked") and m.get("telegram_id"):
                ids.add(m["telegram_id"])
    except Exception:
        pass
    return list(ids)


async def get_configured_owner_ids() -> list:
    """Return owner_ids that have ANY doc in owner_prefs (regardless of master)."""
    db = _db_or_none()
    if db is None: return []
    cursor = db.owner_prefs.find({}, {"_id": 0, "owner_id": 1})
    docs = await cursor.to_list(length=200)
    return [d["owner_id"] for d in docs if "owner_id" in d]


async def get_managers() -> list:
    """Return all DB-stored managers as plain dicts. Sorted newest-first."""
    db = _db_or_none()
    if db is None: return []
    cursor = db.owner_managers.find({}, {"_id": 0}).sort("added_at", -1)
    return await cursor.to_list(length=200)


async def add_manager(telegram_id: int, name: str = "", username: str = "", added_by: int = 0) -> dict:
    """Upsert a manager. Returns the saved document. No-op if telegram_id is 0."""
    db = _db_or_none()
    if db is None or not telegram_id:
        return {}
    doc = {
        "telegram_id": int(telegram_id),
        "name": (name or "").strip(),
        "username": (username or "").lstrip("@").strip(),
        "added_by": int(added_by) if added_by else 0,
        "added_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.owner_managers.update_one(
        {"telegram_id": int(telegram_id)},
        {"$set": doc},
        upsert=True,
    )
    return doc


async def remove_manager(telegram_id: int) -> bool:
    """Delete a manager by telegram_id. Returns True if a row was removed."""
    db = _db_or_none()
    if db is None: return False
    res = await db.owner_managers.delete_one({"telegram_id": int(telegram_id)})
    return res.deleted_count > 0


async def is_manager(telegram_id: int) -> bool:
    """Check if a Telegram user is a DB-stored manager AND not blocked."""
    db = _db_or_none()
    if db is None: return False
    doc = await db.owner_managers.find_one({"telegram_id": int(telegram_id)}, {"_id": 1, "blocked": 1})
    return bool(doc) and not doc.get("blocked", False)


# ── Звонки: как зовут тех, у кого нет имени в настройках ────────────────────
# Имя менеджера, не названного в AMBAR_STAR_NAMES, сервис узнаёт, когда тот
# открывает приложение. В памяти оно жило до перезапуска: после него человек
# стоял в контактах безымянной строкой «AMBAR STAR», пока сам не зайдёт
# (17 ноя 2026: «почему у амбар (владельца) нет меня в списке контактов?»).
async def call_names_get() -> dict:
    """{telegram_id: имя} — имена, увиденные при входе в связь."""
    db = _db_or_none()
    if db is None: return {}
    out = {}
    async for d in db.call_names.find({}, {"name": 1}):
        try:
            if d.get("name"):
                out[int(d["_id"])] = str(d["name"])
        except (TypeError, ValueError):
            continue
    return out


async def call_name_set(telegram_id: int, name: str) -> None:
    db = _db_or_none()
    if db is None or not telegram_id or not name: return
    await db.call_names.update_one(
        {"_id": int(telegram_id)},
        {"$set": {"name": str(name), "at": datetime.now(timezone.utc)}}, upsert=True)


async def is_manager_blocked(telegram_id: int) -> bool:
    """True if user has a blocked record in owner_managers."""
    db = _db_or_none()
    if db is None: return False
    doc = await db.owner_managers.find_one({"telegram_id": int(telegram_id)}, {"_id": 1, "blocked": 1})
    return bool(doc) and bool(doc.get("blocked", False))


async def set_manager_blocked(telegram_id: int, blocked: bool, by: int = 0) -> bool:
    """Toggle the blocked flag on a manager. Returns True if a row was updated."""
    db = _db_or_none()
    if db is None: return False
    upd = {"blocked": bool(blocked)}
    if blocked:
        upd["blocked_at"] = datetime.now(timezone.utc).isoformat()
        upd["blocked_by"] = int(by) if by else 0
    else:
        upd["blocked_at"] = ""
        upd["blocked_by"] = 0
    res = await db.owner_managers.update_one(
        {"telegram_id": int(telegram_id)},
        {"$set": upd},
    )
    return res.matched_count > 0


# ── Owner access log: track unauthorized attempts + explicit blocks ──────────
# Rows are keyed by telegram_id and have a status:
#   'pending'  — unauthorized user tried to open the bot, awaiting decision
#   'blocked'  — explicitly denied by owner (sees "blocked" deny screen)
#   'approved' — a record exists but the user is allowed (rare; usually means
#                they were promoted to manager and we kept the log row for history)
async def log_access_attempt(user: dict, request_path: str = "", ip: str = "", ua: str = "") -> dict:
    """Upsert an access-log entry from a Telegram user dict. Returns
    {is_first_in_window: bool, doc: dict} so the caller can decide whether
    to fire a Telegram alert (we throttle to once per 24h per user)."""
    db = _db_or_none()
    if db is None or not user:
        return {"is_first_in_window": False, "doc": {}}
    tg_id = int(user.get("id") or 0)
    if not tg_id:
        return {"is_first_in_window": False, "doc": {}}
    now = datetime.now(timezone.utc)
    existing = await db.owner_access_log.find_one({"telegram_id": tg_id}, {"_id": 0})
    is_first = True
    if existing:
        try:
            last = datetime.fromisoformat(existing.get("last_attempt_at", ""))
            if (now - last).total_seconds() < 24 * 3600:
                is_first = False
        except Exception:
            pass
    update = {
        "telegram_id":      tg_id,
        "username":         user.get("username", ""),
        "first_name":       user.get("first_name", ""),
        "last_name":        user.get("last_name", ""),
        "language_code":    user.get("language_code", ""),
        "is_premium":       bool(user.get("is_premium", False)),
        "allows_pm":        bool(user.get("allows_write_to_pm", False)),
        "photo_url":        user.get("photo_url", ""),
        "last_attempt_at":  now.isoformat(),
        "last_path":        request_path,
        "last_ip":          ip,
        "last_user_agent":  ua,
    }
    inc = {"attempts": 1}
    set_on_insert = {
        "first_attempt_at": now.isoformat(),
        "status":           "pending",
        "blocked_at":       "",
        "blocked_by":       0,
    }
    await db.owner_access_log.update_one(
        {"telegram_id": tg_id},
        {"$set": update, "$inc": inc, "$setOnInsert": set_on_insert},
        upsert=True,
    )
    doc = await db.owner_access_log.find_one({"telegram_id": tg_id}, {"_id": 0})
    return {"is_first_in_window": is_first, "doc": doc or {}}


async def get_access_log(status: str = "") -> list:
    """Return access-log entries, newest first. Filter by status if given."""
    db = _db_or_none()
    if db is None: return []
    q = {"status": status} if status else {}
    cursor = db.owner_access_log.find(q, {"_id": 0}).sort("last_attempt_at", -1)
    return await cursor.to_list(length=500)


async def get_access_entry(telegram_id: int) -> dict:
    db = _db_or_none()
    if db is None: return {}
    doc = await db.owner_access_log.find_one({"telegram_id": int(telegram_id)}, {"_id": 0})
    return doc or {}


async def set_access_status(telegram_id: int, status: str, by: int = 0) -> bool:
    """Update status of an access-log entry. Status: pending|blocked|approved."""
    db = _db_or_none()
    if db is None: return False
    if status not in ("pending", "blocked", "approved"):
        return False
    upd = {"status": status}
    if status == "blocked":
        upd["blocked_at"] = datetime.now(timezone.utc).isoformat()
        upd["blocked_by"] = int(by) if by else 0
    else:
        upd["blocked_at"] = ""
        upd["blocked_by"] = 0
    res = await db.owner_access_log.update_one(
        {"telegram_id": int(telegram_id)},
        {"$set": upd},
    )
    return res.matched_count > 0


async def get_access_attempt(telegram_id: int) -> dict | None:
    """Строка журнала попыток доступа. Нужна, чтобы подставить имя и @username
    для id, которые есть только в .env и больше нигде."""
    db = _db_or_none()
    if db is None: return None
    return await db.owner_access_log.find_one(
        {"telegram_id": int(telegram_id)}, {"_id": 0})


async def is_access_blocked(telegram_id: int) -> bool:
    """True if user has an access-log row with status='blocked'."""
    db = _db_or_none()
    if db is None: return False
    doc = await db.owner_access_log.find_one(
        {"telegram_id": int(telegram_id), "status": "blocked"},
        {"_id": 1},
    )
    return doc is not None


async def get_blocked_access_ids() -> set:
    """Return the set of telegram_ids with status='blocked' in access_log.
    Used to mark env-managers as blocked in the managers list UI without
    requiring them to have a DB row in owner_managers."""
    db = _db_or_none()
    if db is None: return set()
    cursor = db.owner_access_log.find({"status": "blocked"}, {"_id": 0, "telegram_id": 1})
    rows = await cursor.to_list(length=500)
    return {int(r["telegram_id"]) for r in rows if r.get("telegram_id")}


async def upsert_access_block(telegram_id: int, by: int = 0, hint: dict = None) -> dict:
    """Upsert an access-log row in 'blocked' status — used to revoke
    env-managers who don't have an owner_managers row. The optional `hint`
    can pre-fill name/username so the UI shows something nicer than just
    the bare ID."""
    db = _db_or_none()
    if db is None or not telegram_id:
        return {}
    now = datetime.now(timezone.utc).isoformat()
    set_doc = {
        "telegram_id": int(telegram_id),
        "status":      "blocked",
        "blocked_at":  now,
        "blocked_by":  int(by) if by else 0,
        "last_attempt_at": now,
    }
    if hint:
        if hint.get("name"):     set_doc["first_name"] = hint["name"]
        if hint.get("username"): set_doc["username"]   = hint["username"].lstrip("@")
    set_on_insert = {
        "first_attempt_at": now,
        "attempts":         0,
        "first_name":       hint.get("name", "")     if hint else "",
        "last_name":        "",
        "username":         (hint.get("username", "") if hint else "").lstrip("@"),
        "language_code":    "",
        "is_premium":       False,
        "allows_pm":        False,
        "photo_url":        "",
        "last_path":        "",
        "last_ip":          "",
        "last_user_agent":  "",
    }
    await db.owner_access_log.update_one(
        {"telegram_id": int(telegram_id)},
        {"$set": set_doc, "$setOnInsert": set_on_insert},
        upsert=True,
    )
    doc = await db.owner_access_log.find_one({"telegram_id": int(telegram_id)}, {"_id": 0})
    return doc or {}


# Клиент — это человек с телеграм-аккаунтом. Запись с telegram_id 0 человеком
# не является: под этим номером идут телефонные заказы, у которых клиента в
# боте нет, и такую запись однажды завёл сквозной тест (tools/e2e.py). В
# списке она выглядела клиентом с 755 заказами и 8 645 потраченными (владелец,
# 24 сен 2026: «это что такое»). Ни в список, ни в счётчик её не пускаем.
CUSTOMER_Q = {"telegram_id": {"$gt": 0}}


async def customers_count() -> int:
    """Размер базы одним числом — для живого счётчика в STAR: опрашивать
    полный список ради одной цифры раз в пять секунд было бы расточительно."""
    db = _db_or_none()
    if db is None: return 0
    return int(await db.users.count_documents(CUSTOMER_Q))


async def get_all_customers() -> list:
    """Return all user documents, newest-first."""
    db = _db_or_none()
    if db is None: return []
    # Потолок высокий не для красоты: по этому списку идёт рассылка, и клиент,
    # не попавший в выборку, молча её не получит. База растёт сотнями в месяц,
    # и прежние 2000 однажды отрезали бы хвост без единого следа в счётчиках.
    cursor = db.users.find(CUSTOMER_Q, {"_id": 0}).sort("first_seen", -1)
    return await cursor.to_list(length=100000)


async def award_referral_points(referrer_id: int, referred_id: int, points: int):
    """Award referral points to the referrer and log the referral."""
    db = _db_or_none()
    if db is None: return
    await db.users.update_one(
        {"telegram_id": referrer_id},
        {
            "$inc": {"referral_points": points},
            "$push": {"referrals": {"user_id": referred_id, "points": points,
                                     "at": datetime.now(timezone.utc)}},
        },
    )


# ── Owner notifications ──────────────────────────────────────────────────────

async def insert_notification(event_key: str, text: str, owner_id: int = 0, meta: dict | None = None) -> None:
    """Persist a notification event. owner_id=0 means broadcast. `meta` carries
    routing hints for the owner app (e.g. the support conv_key) — the
    notifications API returns it verbatim."""
    db = _db_or_none()
    if db is None: return
    doc = {
        "event_key": event_key,
        "text": text,
        "owner_id": owner_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    if meta:
        doc["meta"] = meta
    await db.owner_notifications.insert_one(doc)


async def geo_events_since(since_iso: str, limit: int = 300) -> list:
    """Водители включили / выключили геопозицию — с какой минуты (19 сен
    2026): «События» оператора берут отсюда своих, по meta.district."""
    db = _db_or_none()
    if db is None: return []
    cur = db.owner_notifications.find(
        {"event_key": {"$in": ["drivers.geo_on", "drivers.geo_off"]},
         "created_at": {"$gte": since_iso}, "meta.driver": {"$exists": True}},
        {"_id": 0}).sort("created_at", -1).limit(limit)
    return await cur.to_list(length=limit)


async def get_notifications_since(since_iso: str, owner_id: int = 0, limit: int = 50) -> list:
    """Return notifications created after `since_iso`."""
    db = _db_or_none()
    if db is None: return []
    filt = {
        "created_at": {"$gt": since_iso},
        "$or": [{"owner_id": 0}, {"owner_id": owner_id}],
    }
    cursor = db.owner_notifications.find(filt, {"_id": 0}).sort("created_at", -1).limit(limit)
    return await cursor.to_list(length=limit)


async def get_recent_notifications(owner_id: int = 0, limit: int = 30) -> list:
    """Return the most recent N notifications."""
    db = _db_or_none()
    if db is None: return []
    filt = {"$or": [{"owner_id": 0}, {"owner_id": owner_id}]}
    cursor = db.owner_notifications.find(filt, {"_id": 0}).sort("created_at", -1).limit(limit)
    return await cursor.to_list(length=limit)


# ── Broadcasts (owner self-serve promo sender) ───────────────────────────────
async def mark_user_unreachable(telegram_id: int, reason: str) -> None:
    """Телеграм отказался доставлять этому человеку — запомнить почему.

    Пишем только при смене состояния: рассылка идёт по всей базе, и слепой
    апдейт на каждого — это лишняя тысяча записей за проход."""
    db = _db_or_none()
    if db is None or not telegram_id: return
    await db.users.update_one(
        {"telegram_id": int(telegram_id), "unreachable": {"$ne": reason}},
        {"$set": {"unreachable": reason,
                  "unreachable_at": datetime.now(timezone.utc).isoformat()}})


async def clear_user_unreachable(telegram_id: int) -> None:
    """Дошло — значит человек снова доступен, и метка обязана уйти.

    Заблокировавший бота может его разблокировать, и узнать об этом можно
    только удавшейся отправкой. Метка, пережившая своё основание, вечно
    занижала бы аудиторию."""
    db = _db_or_none()
    if db is None or not telegram_id: return
    await db.users.update_one(
        {"telegram_id": int(telegram_id), "unreachable": {"$exists": True}},
        {"$unset": {"unreachable": "", "unreachable_at": ""}})


async def save_broadcast(doc: dict) -> None:
    """Upsert a broadcast job by job_id — live counters + final stats/history."""
    db = _db_or_none()
    if db is None or not doc.get("job_id"): return
    await db.broadcasts.update_one({"job_id": doc["job_id"]}, {"$set": doc}, upsert=True)


async def get_broadcast(job_id: str) -> dict | None:
    db = _db_or_none()
    if db is None or not job_id: return None
    return await db.broadcasts.find_one({"job_id": job_id}, {"_id": 0})


async def get_recent_broadcasts(limit: int = 10) -> list:
    db = _db_or_none()
    if db is None: return []
    cursor = db.broadcasts.find({}, {"_id": 0}).sort("created_at", -1).limit(limit)
    return await cursor.to_list(length=limit)


# ── Crypto invoices (USDT TRC-20, watch-only) ────────────────────────────────
# An invoice lifecycle: waiting → confirmed (terminal) or expired. We credit only
# on irreversible (solidified) transfers, so there is no intermediate "detected"
# state server-side — "open" means strictly "waiting". The order payload is stored
# on the invoice so the confirmed payment can be promoted into a real order
# without ever trusting a client "paid" claim.
_CRYPTO_OPEN = ["waiting"]


def _dup_key_field(e: DuplicateKeyError) -> str:
    """Which unique index a DuplicateKeyError tripped: 'amount_usdt', 'order_id',
    'txid', or '' if undeterminable. Reads keyPattern (4.2+), falls back to text."""
    try:
        kp = (e.details or {}).get("keyPattern") or {}
        for f in ("amount_usdt", "order_id", "txid"):
            if f in kp:
                return f
    except Exception:
        pass
    msg = str(e)
    for f in ("amount_usdt", "order_id", "txid"):
        if f in msg:
            return f
    return ""


async def create_crypto_invoice(doc: dict) -> str:
    """Insert a new invoice. Returns 'ok', or which unique constraint blocked it:
    'dup_amount' (another waiting invoice holds this amount — caller should pick a
    new one and retry), 'dup_order' (order_id exists), or 'error'."""
    db = _db_or_none()
    if db is None: return "error"
    try:
        await db.crypto_invoices.insert_one(doc)
        return "ok"
    except DuplicateKeyError as e:
        field = _dup_key_field(e)
        if field == "amount_usdt": return "dup_amount"
        if field == "order_id":    return "dup_order"
        log.warning(f"[crypto] create invoice dup (oid={doc.get('order_id')}): {e}")
        return "error"
    except Exception as e:
        log.warning(f"[crypto] create invoice failed (oid={doc.get('order_id')}): {e}")
        return "error"


async def reissue_crypto_invoice(oid: str, fields: dict) -> str:
    """Re-quote an existing (expired) invoice in place. Returns 'ok', 'dup_amount'
    (the new amount collides with another waiting invoice — pick a new one and
    retry), or 'error'. Used instead of update_crypto_invoice when `fields` sets a
    new amount_usdt that must stay unique among waiting invoices."""
    db = _db_or_none()
    if db is None: return "error"
    try:
        await db.crypto_invoices.update_one({"order_id": oid}, {"$set": fields})
        return "ok"
    except DuplicateKeyError as e:
        if _dup_key_field(e) == "amount_usdt": return "dup_amount"
        log.warning(f"[crypto] reissue dup (oid={oid}): {e}")
        return "error"
    except Exception as e:
        log.warning(f"[crypto] reissue failed (oid={oid}): {e}")
        return "error"


async def get_crypto_invoice(oid: str) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    return await db.crypto_invoices.find_one({"order_id": oid}, {"_id": 0})


async def wallet_link_set(txid: str, doc: dict) -> bool:
    """Связать поступление с заказом. Перевод — ключ: он приходит один раз.

    Личный заказ оператор ведёт руками: скидывает номер кошелька, деньги падают
    напрямую, счёта нет. Связать их автоматически не с чем — значит связывает
    человек, и эта связь тоже запись, со своим автором и временем."""
    db = _db_or_none()
    if db is None or not txid: return False
    await db.wallet_links.update_one({"_id": txid}, {"$set": doc}, upsert=True)
    return True


async def wallet_link_del(txid: str) -> bool:
    db = _db_or_none()
    if db is None or not txid: return False
    r = await db.wallet_links.delete_one({"_id": txid})
    return bool(r.deleted_count)


async def wallet_links(txids: list = None) -> dict:
    """{txid: связь} — по списку переводов или все сразу."""
    db = _db_or_none()
    if db is None: return {}
    q = {"_id": {"$in": [t for t in txids if t]}} if txids else {}
    out = {}
    async for d in db.wallet_links.find(q):
        out[d.pop("_id")] = d
    return out


async def wallet_purpose_set(txid: str, doc: dict) -> bool:
    """Назначение платежа по кошельку. Ключ — перевод: он приходит один раз.

    Владелец кошелька раз в неделю присылает отчёт с назначениями (владелец,
    20 сен 2026). Отчёт сверяется с переводами, и у каждого платежа появляется
    своё назначение — здесь оно и лежит, рядом с привязкой к заказу, но
    отдельно от неё: заказ и назначение отвечают на разные вопросы."""
    db = _db_or_none()
    if db is None or not txid: return False
    await db.wallet_purposes.update_one({"_id": txid}, {"$set": doc}, upsert=True)
    return True


async def wallet_purpose_del(txid: str) -> bool:
    db = _db_or_none()
    if db is None or not txid: return False
    r = await db.wallet_purposes.delete_one({"_id": txid})
    return bool(r.deleted_count)


async def wallet_purposes(txids: list = None) -> dict:
    """{txid: назначение} — по списку переводов или все сразу."""
    db = _db_or_none()
    if db is None: return {}
    q = {"_id": {"$in": [t for t in txids if t]}} if txids else {}
    out = {}
    async for d in db.wallet_purposes.find(q):
        out[d.pop("_id")] = d
    return out


async def wallet_report_add(doc: dict) -> None:
    """Загруженный отчёт — в историю: когда, кто, сколько строк и что сошлось."""
    db = _db_or_none()
    if db is None: return
    await db.wallet_reports.insert_one(doc)


async def wallet_reports(limit: int = 20) -> list:
    db = _db_or_none()
    if db is None: return []
    return await db.wallet_reports.find({}, {"rows_raw": 0}).sort("at", -1).to_list(length=limit)


async def crypto_paid_totals() -> dict:
    """Сколько всего оплачено криптой по НАШИМ счетам — за всё время.

    Это другой источник, чем лента кошелька, и потому он и нужен: лента
    показывает последние переводы, а вопрос «сколько всего пришло по заказам»
    про всю историю. Плюс видно, у скольких счетов есть txid: без него оплату
    невозможно узнать в переводе, и на экране кошелька она уходит в «не через
    приложение», хотя счёт был."""
    db = _db_or_none()
    if db is None: return {}
    cur = db.crypto_invoices.aggregate([
        {"$match": {"status": "confirmed"}},
        {"$group": {"_id": None,
                    "usdt": {"$sum": "$amount_usdt"},
                    "orders": {"$sum": 1},
                    "with_tx": {"$sum": {"$cond": [
                        {"$eq": [{"$type": "$txid"}, "string"]}, 1, 0]}}}},
    ])
    rows = await cur.to_list(length=1)
    r = rows[0] if rows else {}
    return {"usdt": round(float(r.get("usdt") or 0), 2),
            "orders": int(r.get("orders") or 0),
            "with_tx": int(r.get("with_tx") or 0)}


async def crypto_invoices_by_txids(txids: list) -> dict:
    """Счета, оплаченные этими переводами: {txid: счёт}.

    Нужно экрану кошелька: приход, за которым стоит наш счёт, — это оплата
    заказа, а приход без счёта — деньги, пришедшие мимо. Разделить их можно
    только так: txid у счёта уникален."""
    db = _db_or_none()
    txids = [t for t in (txids or []) if t]
    if db is None or not txids: return {}
    cur = db.crypto_invoices.find(
        {"txid": {"$in": txids}},
        {"_id": 0, "txid": 1, "order_id": 1, "amount_usdt": 1, "status": 1})
    return {d["txid"]: d for d in await cur.to_list(length=len(txids)) if d.get("txid")}


async def crypto_invoice_addresses() -> list:
    """Все адреса приёма, на которые когда-либо выставлялись счета. Кошелёк
    сменили — старый должен остаться виден: там лежат деньги и история."""
    db = _db_or_none()
    if db is None: return []
    try:
        rows = await db.crypto_invoices.distinct("address")
    except Exception as e:
        log.warning(f"[crypto] адреса счетов не прочитаны: {e}")
        return []
    return [a for a in rows if a]


async def update_crypto_invoice(oid: str, **kw):
    db = _db_or_none()
    if db is None: return
    await db.crypto_invoices.update_one({"order_id": oid}, {"$set": kw})


async def list_open_crypto_invoices(limit: int = 200) -> list:
    """Invoices still awaiting payment / confirmation (non-terminal)."""
    db = _db_or_none()
    if db is None: return []
    cursor = db.crypto_invoices.find({"status": {"$in": _CRYPTO_OPEN}}, {"_id": 0}).limit(limit)
    return await cursor.to_list(length=limit)


async def reserved_crypto_amounts() -> set:
    """USDT amounts currently reserved by open invoices. The invoice endpoint
    picks an amount NOT in this set so an incoming transfer maps to exactly one
    order (amount is the matching key alongside the unique-txid guard)."""
    db = _db_or_none()
    if db is None: return set()
    cursor = db.crypto_invoices.find({"status": {"$in": _CRYPTO_OPEN}},
                                     {"_id": 0, "amount_usdt": 1})
    docs = await cursor.to_list(length=1000)
    return {round(float(d.get("amount_usdt", 0)), 6) for d in docs}


async def claim_crypto_txid(oid: str, txid: str) -> bool:
    """Atomically bind `txid` to invoice `oid` exactly once (idempotency).

    Returns True only if THIS call performed the binding, or the invoice already
    carries this exact txid (idempotent re-call). Returns False if the invoice
    already has a different txid, or the txid is bound to another invoice (the
    unique-sparse index raises, which we catch) — the caller must NOT credit."""
    db = _db_or_none()
    if db is None: return False
    try:
        res = await db.crypto_invoices.update_one(
            {"order_id": oid, "$or": [{"txid": None}, {"txid": {"$exists": False}}]},
            {"$set": {"txid": txid}},
        )
        if res.modified_count == 1:
            return True
        cur = await db.crypto_invoices.find_one({"order_id": oid}, {"_id": 0, "txid": 1})
        return bool(cur and cur.get("txid") == txid)
    except Exception as e:
        log.warning(f"[crypto] claim_txid conflict (oid={oid} txid={txid}): {e}")
        return False


async def mark_crypto_confirmed(oid: str, confirmations: int) -> bool:
    """Atomically flip a not-yet-confirmed invoice to 'confirmed'. Returns True
    only if THIS call performed the flip — so confirmation is logged once even if
    the watcher sees the same transfer on several polls."""
    db = _db_or_none()
    if db is None: return False
    now = datetime.now(timezone.utc)
    res = await db.crypto_invoices.update_one(
        {"order_id": oid, "status": {"$ne": "confirmed"}},
        {"$set": {"status": "confirmed", "confirmations": confirmations,
                  "confirmed_at_ms": int(now.timestamp() * 1000),
                  "confirmed_at": now.isoformat()}},
    )
    return res.modified_count == 1


async def claim_crypto_promotion(oid: str) -> bool:
    """Exactly-once gate for promoting a confirmed invoice into a real order.

    Atomically stamps `promoted_at_ms` only if it is absent, returning True only
    to the caller that won. Promotion is fail-closed: we stamp BEFORE building the
    order, so a crash mid-promotion never double-creates / double-notifies — at
    worst an order isn't auto-created and is recoverable from the stored payload+txid."""
    db = _db_or_none()
    if db is None: return False
    res = await db.crypto_invoices.update_one(
        {"order_id": oid, "promoted_at_ms": {"$exists": False}},
        {"$set": {"promoted_at_ms": int(datetime.now(timezone.utc).timestamp() * 1000)}},
    )
    return res.modified_count == 1


async def list_confirmed_unpromoted_crypto_invoices(limit: int = 50) -> list:
    """Confirmed invoices whose promotion hasn't completed (e.g. a restart landed
    between confirm and promote). The watcher retries these each tick."""
    db = _db_or_none()
    if db is None: return []
    cursor = db.crypto_invoices.find(
        {"status": "confirmed", "promoted_at_ms": {"$exists": False}}, {"_id": 0}
    ).limit(limit)
    return await cursor.to_list(length=limit)


# ── Debt (В ДОЛГ) ─────────────────────────────────────────────────────────────
# Selected customers may take orders on credit. Fields on the user doc:
#   debt_allowed  — gates the В ДОЛГ payment option (whitelist, admin-managed)
#   free_allowed  — gates «Без оплаты»: заказ уезжает без денег (не в выручку)
#   debt          — current balance in AED (grows on delivery, admin edits down)
#   debt_history  — audit log: order deliveries and manual admin edits

DEBT_TEST_ACCOUNT = 686932322


def _round_aed(v) -> float:
    try:
        return round(float(v or 0), 2)
    except (TypeError, ValueError):
        return 0.0


async def is_debt_allowed(telegram_id: int) -> bool:
    u = await get_user(int(telegram_id))
    return bool(u and u.get("debt_allowed") and not u.get("is_banned"))


async def is_free_allowed(telegram_id: int) -> bool:
    """Разрешена ли этому клиенту оплата «Без оплаты» — заказ, за который денег
    не берут вовсе (свои, подарок, замена). Белый список, как и «В долг»."""
    u = await get_user(int(telegram_id))
    return bool(u and u.get("free_allowed") and not u.get("is_banned"))


async def set_free_allowed(telegram_id: int, allowed: bool, by: int = 0):
    """Включить/выключить способ «Без оплаты» у клиента."""
    db = _db_or_none()
    if db is None: return
    now = datetime.now(timezone.utc)
    await db.users.update_one(
        {"telegram_id": int(telegram_id)},
        {"$set": {"free_allowed": bool(allowed),
                  "free_allowed_changed_at": now.isoformat(),
                  "free_allowed_changed_by": int(by) if by else 0},
         "$setOnInsert": {
             "telegram_id": int(telegram_id), "debt": 0.0,
             "is_banned": False, "first_seen": now,
             "orders_total": 0, "orders_done": 0, "orders_declined": 0,
             "total_spent": 0, "support_tickets": 0,
             "notes": "", "verified": False, "verify_requested": False,
         }},
        upsert=True,
    )


async def is_crypto_emu_allowed(telegram_id: int) -> bool:
    """Открыта ли клиенту «Эмуляция» — заказ, который проходит ровно как
    оплаченный криптой, только без перевода (владелец, 5 дек 2026). Белый
    список, как «В долг» и «Без оплаты»; включает только владелец."""
    u = await get_user(int(telegram_id))
    return bool(u and u.get("crypto_emu_allowed") and not u.get("is_banned"))


async def set_crypto_emu_allowed(telegram_id: int, allowed: bool, by: int = 0):
    """Включить/выключить «Эмуляцию» у клиента."""
    db = _db_or_none()
    if db is None: return
    now = datetime.now(timezone.utc)
    await db.users.update_one(
        {"telegram_id": int(telegram_id)},
        {"$set": {"crypto_emu_allowed": bool(allowed),
                  "crypto_emu_allowed_changed_at": now.isoformat(),
                  "crypto_emu_allowed_changed_by": int(by) if by else 0}},
    )


async def get_debt(telegram_id: int) -> float:
    u = await get_user(int(telegram_id))
    return _round_aed((u or {}).get("debt"))


async def set_debt_allowed(telegram_id: int, allowed: bool, by: int = 0):
    """Enable/disable the В ДОЛГ payment option for a customer."""
    db = _db_or_none()
    if db is None: return
    now = datetime.now(timezone.utc)
    await db.users.update_one(
        {"telegram_id": int(telegram_id)},
        {"$set": {"debt_allowed": bool(allowed),
                  "debt_allowed_changed_at": now.isoformat(),
                  "debt_allowed_changed_by": int(by) if by else 0},
         "$setOnInsert": {
             "telegram_id": int(telegram_id), "debt": 0.0,
             "is_banned": False, "first_seen": now,
             "orders_total": 0, "orders_done": 0, "orders_declined": 0,
             "total_spent": 0, "support_tickets": 0,
             "notes": "", "verified": False, "verify_requested": False,
         }},
        upsert=True,
    )


async def add_debt(telegram_id: int, amount: float, order_id: str = "", note: str = ""):
    """Atomically shift a customer's debt by `amount` (negative to reduce).
    Used when a В ДОЛГ order is delivered (+total) or delivery is undone (−total)."""
    db = _db_or_none()
    if db is None: return
    delta = _round_aed(amount)
    entry = {
        "delta": delta,
        "order_id": order_id,
        "note": note,
        "at": datetime.now(timezone.utc).isoformat(),
    }
    await db.users.update_one(
        {"telegram_id": int(telegram_id)},
        {"$inc": {"debt": delta}, "$push": {"debt_history": entry}},
    )


async def debts_of(ids: list) -> dict:
    """{telegram_id: долг} пачкой. Водителю на экран нужен долг сразу по всем
    клиентам смены, а спрашивать по одному — это запрос на каждый заказ."""
    db = _db_or_none()
    if db is None or not ids: return {}
    # $ne: 0 в монго ловит и тех, у кого поля нет вовсе, — а это почти все.
    cur = db.users.find({"telegram_id": {"$in": [int(i) for i in ids]},
                         "debt": {"$exists": True, "$ne": 0}},
                        {"_id": 0, "telegram_id": 1, "debt": 1})
    return {int(u["telegram_id"]): _round_aed(u.get("debt"))
            for u in await cur.to_list(length=200)}


async def set_debt(telegram_id: int, new_amount: float, by: int = 0, note: str = "") -> dict:
    """Admin edit: set debt to an absolute value (e.g. after a cash repayment).
    Returns {"old": …, "new": …}."""
    db = _db_or_none()
    if db is None: return {}
    old = await get_debt(telegram_id)
    new = _round_aed(new_amount)
    entry = {
        "set": new, "old": old,
        "by": int(by) if by else 0,
        "note": note,
        "at": datetime.now(timezone.utc).isoformat(),
    }
    await db.users.update_one(
        {"telegram_id": int(telegram_id)},
        {"$set": {"debt": new}, "$push": {"debt_history": entry}},
    )
    return {"old": old, "new": new}


async def claim_debt_delivery(oid: str) -> bool:
    """Exactly-once gate: True only the first time a В ДОЛГ order is counted
    into the debt balance (protects against double-taps on «Доставлено»)."""
    db = _db_or_none()
    if db is None: return False
    res = await db.orders.update_one(
        {"order_id": oid, "debt_counted": {"$ne": True}},
        {"$set": {"debt_counted": True}},
    )
    if res.modified_count: _orders_dirty()
    return res.modified_count == 1


async def claim_order_flag(oid: str, flag: str) -> bool:
    """Отметка «уже посчитано» на заказе — ровно один раз. Счётчики клиента
    прибавляются из бота и из приложения оператора, и без такой отметки
    двойное нажатие или два пути дали бы два плюса на один заказ."""
    db = _db_or_none()
    if db is None: return False
    res = await db.orders.update_one({"order_id": oid, flag: {"$ne": True}},
                                     {"$set": {flag: True}})
    if res.modified_count: _orders_dirty()
    return res.modified_count == 1


async def unclaim_order_flag(oid: str, flag: str) -> bool:
    """Снять отметку — при возврате заказа из доставленных."""
    db = _db_or_none()
    if db is None: return False
    res = await db.orders.update_one({"order_id": oid, flag: True},
                                     {"$set": {flag: False}})
    if res.modified_count: _orders_dirty()
    return res.modified_count == 1


async def customer_delivered_stats(telegram_id: int) -> dict:
    """Сколько доставлено и на сколько — по самим заказам, а не по счётчикам
    на клиенте: счётчики отставали, когда доставку закрывали не через бота."""
    db = _db_or_none()
    if db is None: return {"orders_done": 0, "total_spent": 0}
    cur = db.orders.find({"customer_id": {"$in": [telegram_id, str(telegram_id)]},
                          "status": "delivered", "test": {"$ne": True}},
                         {"_id": 0, "total": 1})
    n = spent = 0
    async for o in cur:
        n += 1; spent += int(o.get("total") or 0)
    return {"orders_done": n, "total_spent": spent}


async def unclaim_debt_delivery(oid: str) -> bool:
    """Reverse of claim_debt_delivery — used by undo-delivered."""
    db = _db_or_none()
    if db is None: return False
    res = await db.orders.update_one(
        {"order_id": oid, "debt_counted": True},
        {"$set": {"debt_counted": False}},
    )
    if res.modified_count: _orders_dirty()
    return res.modified_count == 1


async def get_debtors() -> list:
    """Debt-program customers: whitelisted OR still carrying a balance
    (so revoking debt_allowed never hides an unpaid debt). Biggest debt first."""
    db = _db_or_none()
    if db is None: return []
    cursor = db.users.find(
        {"$or": [{"debt_allowed": True}, {"debt": {"$gt": 0}}]},
        {"_id": 0},
    ).sort("debt", -1)
    return await cursor.to_list(length=500)


# ─── склад: пересчёты, перемещения, нормы ──────────────────────────────────
# Пересчёт хранится целиком за день и район: так видно и что ввели, и с чем
# сравнивали, а вчерашний документ служит опорой для завтрашнего ожидания.

async def save_stock_count(district: str, day: str, doc: dict):
    db = _db_or_none()
    if db is None: return
    if audit_is_driver(day):
        # Ревизия водителя склад не меняет (владелец, 20 дек 2026): снимка от
        # неё не бывает ни при каком пути сюда.
        log.error(f"[stock] снимок склада от ревизии водителя не записан: {district} {day}")
        return
    await db.stock_counts.update_one(
        {"district": district, "day": day}, {"$set": doc}, upsert=True)


async def get_stock_count(district: str, day: str) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    return await db.stock_counts.find_one({"district": district, "day": day}, {"_id": 0})


async def get_last_stock_count(district: str, before_day: str | None = None) -> dict | None:
    """Последний пересчёт района. before_day — строго раньше этой даты: именно
    он служит отправной точкой для ожидаемого остатка."""
    db = _db_or_none()
    if db is None: return None
    q = {"district": district}
    if before_day:
        q["day"] = {"$lt": before_day}
    cur = db.stock_counts.find(q, {"_id": 0}).sort("day", -1).limit(1)
    rows = await cur.to_list(length=1)
    return rows[0] if rows else None


async def stock_count_first() -> str:
    """Когда склад пересчитали впервые (counted_at самого раннего пересчёта):
    раньше этого момента остатка нет — его не считали."""
    db = _db_or_none()
    if db is None: return ""
    rows = await db.stock_counts.find({"counted_at": {"$nin": [None, ""]}}, {"_id": 0, "counted_at": 1}) \
        .sort("counted_at", 1).limit(1).to_list(length=1)
    return str(rows[0].get("counted_at") or "") if rows else ""


async def get_stock_counts_recent(district: str, before_day: str | None = None,
                                  limit: int = 40) -> list:
    """Последние пересчёты района, свежие первыми — с позициями.

    Нужны, чтобы знать, когда каждую позицию последний раз реально считали
    глазами: то, что не продавалось, всё равно может уйти боем или в карман,
    и такие позиции надо возвращать на проверку по кругу."""
    db = _db_or_none()
    if db is None: return []
    q = {"district": district}
    if before_day:
        q["day"] = {"$lte": before_day}
    cur = db.stock_counts.find(q, {"_id": 0}).sort("day", -1).limit(int(limit))
    return await cur.to_list(length=int(limit))


# ── привязка водителей ───────────────────────────────────────────────────────
# Водитель до сих пор существовал в системе только как имя в заказе. Чтобы он
# мог открыть своё приложение, имя нужно связать с телеграм-аккаунтом, а связать
# может только владелец: одноразовый код, ссылка, первый вход — и привязка
# закрывается. Без этого любой, кто узнает имя, стал бы водителем.

async def get_driver_link(telegram_id: int) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    return await db.drivers.find_one({"telegram_id": int(telegram_id)}, {"_id": 0})


async def get_driver_by_name(name: str) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    return await db.drivers.find_one({"name": name}, {"_id": 0})


async def get_driver_by_code(code: str) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    return await db.drivers.find_one({"code": code, "telegram_id": None}, {"_id": 0})


async def get_driver_links() -> list:
    db = _db_or_none()
    if db is None: return []
    return await db.drivers.find({}, {"_id": 0}).to_list(length=200)


async def set_driver_code(name: str, code: str, by: int):
    """Выдать (или перевыпустить) код привязки. Старый код с этого момента мёртв.
    Был привязан телефон — его аккаунт уходит в бывшие (drv_gone)."""
    db = _db_or_none()
    if db is None: return
    was = await db.drivers.find_one_and_update(
        {"name": name},
        {"$set": {"name": name, "code": code, "telegram_id": None,
                  "code_by": by, "code_at": datetime.now(timezone.utc)}},
        upsert=True,
    )
    if (was or {}).get("telegram_id"):
        await drv_gone_add(was["telegram_id"], name, "change")


async def link_driver(code: str, telegram_id: int, tg: dict) -> dict | None:
    """Привязать аккаунт к коду. Возвращает запись водителя или None.

    Условие telegram_id: None в фильтре — защита от гонки: если код уже
    сработал, второй запрос ничего не найдёт и никого не привяжет."""
    db = _db_or_none()
    if db is None: return None
    r = await db.drivers.find_one_and_update(
        {"code": code, "telegram_id": None},
        {"$set": {"telegram_id": int(telegram_id),
                  "tg_name": tg.get("first_name", ""),
                  "tg_username": tg.get("username", ""),
                  "linked_at": datetime.now(timezone.utc)}},
        return_document=True,
    )
    if r:
        # Один аккаунт — один водитель: последняя привязка снимает прежние.
        # Иначе владелец, открыв ссылку «Худобы», остался бы заодно и
        # «Тест-водителем», и кто он в приложении, решал бы порядок списков.
        await db.drivers.update_many(
            {"telegram_id": int(telegram_id), "name": {"$ne": r.get("name")}},
            {"$set": {"telegram_id": None, "unlinked_at": datetime.now(timezone.utc),
                      "unlinked_why": "rebound"}})
        await drv_gone_del(telegram_id)               # был бывшим — снова рабочий
        r.pop("_id", None)
    return r


async def unlink_driver(name: str) -> bool:
    """Отвязать аккаунт — водитель уволился или потерял телефон. Аккаунт
    остаётся в бывших (drv_gone): по этой записи чистят его чат и по ней же
    приложение на его телефоне показывает только игру."""
    db = _db_or_none()
    if db is None: return False
    was = await db.drivers.find_one_and_update(
        {"name": name},
        {"$set": {"telegram_id": None, "code": None, "unlinked_at": datetime.now(timezone.utc)}},
    )
    if (was or {}).get("telegram_id"):
        await drv_gone_add(was["telegram_id"], name, "unlink")
    return bool(was)


# ── Бывшие телефоны водителей (27 дек 2026) ─────────────────────────────────
# Аккаунт, у которого доступ забрали: телефон отвязали («unlink»), сменили
# («change») или человек уехал («away» — такой телефон привязан и вернётся
# вместе с ним). Без этой записи отвязанный аккаунт неотличим от чужого: его
# чат с ботом некому дочистить, а приложение отвечает «Нет доступа» вместо
# игры. Чистит и отвечает drv_gone.py.
async def drv_gone_add(telegram_id, name: str, why: str, since: str = "") -> None:
    """Записать в бывшие — с этого места чат считается ещё не чищенным."""
    db = _db_or_none()
    if db is None or not telegram_id: return
    await db.drv_gone.replace_one(
        {"_id": int(telegram_id)},
        {"_id": int(telegram_id), "name": name, "why": why, "since": since,
         "at": datetime.now(timezone.utc)},
        upsert=True)


async def drv_gone_del(telegram_id) -> None:
    """Снова работает: привязали по новой ссылке или вернулся из отъезда."""
    db = _db_or_none()
    if db is None or not telegram_id: return
    await db.drv_gone.delete_one({"_id": int(telegram_id)})


async def drv_gone_get(telegram_id) -> dict | None:
    db = _db_or_none()
    if db is None or not telegram_id: return None
    return await db.drv_gone.find_one({"_id": int(telegram_id)})


async def drv_gone_all() -> list | None:
    """Все бывшие. None — базы нет: «никого» и «не знаем» — разные ответы."""
    db = _db_or_none()
    if db is None: return None
    return await db.drv_gone.find({}).to_list(length=2000)


async def drv_gone_done(telegram_id) -> None:
    """Телефон почищен: второй раз к нему не возвращаемся."""
    db = _db_or_none()
    if db is None or not telegram_id: return
    await db.drv_gone.update_one({"_id": int(telegram_id)},
                                 {"$set": {"cleaned_at": datetime.now(timezone.utc)}})


async def driver_add(name: str, district: str, by: int = 0, test: bool = False) -> None:
    """Завести водителя (или поправить район у заведённого). Телефон и код
    при этом не трогаются: заведение и привязка — разные действия."""
    db = _db_or_none()
    if db is None: return
    await db.drivers.update_one(
        {"name": name},
        {"$setOnInsert": {"name": name, "telegram_id": None, "code": None,
                          "created_at": datetime.now(timezone.utc), "created_by": int(by or 0)},
         "$set": {"district": district, "test": bool(test)}},
        upsert=True)


# ── машины: общий список, у каждой свой водитель ─────────────────────────────
# Владелец, 18 сен 2026: «в „Кто на каком районе“ за каждым водителем закрепить
# его автомобиль», и следом: «надо же уметь и между водителями перезакреплять
# машины». Машина — своя запись (cars), водитель — поле driver в ней ("" —
# свободна). Снятая с водителя машина не пропадает, а ждёт в свободных. Первые
# часы машина жила полем car в записи водителя — cars_import_from_drivers
# переносит её оттуда один раз.

def car_plate_key(plate: str) -> str:
    """Номер без пробелов и знаков, заглавными: «97 448» и «97448» — одна машина."""
    return re.sub(r"[^0-9A-Za-zА-Яа-яЁё]", "", str(plate or "")).upper()


async def cars_all() -> list:
    db = _db_or_none()
    if db is None: return []
    return await db.cars.find({}).to_list(length=500)


async def cars_fleet() -> list:
    """Все машины. Пусто — сначала переносим заведённые полем в записи водителя
    (так было первые часы 18 сен)."""
    cars = await cars_all()
    if not cars and await cars_import_from_drivers():
        cars = await cars_all()
    return cars


async def car_add(model: str, color: str, plate: str, by: int = 0) -> str:
    """Новая машина — свободной; за водителем её закрепляет car_set_driver."""
    import secrets
    db = _db_or_none()
    if db is None: return ""
    cid = "car_" + secrets.token_hex(4)
    now = datetime.now(timezone.utc)
    await db.cars.insert_one({"_id": cid, "model": model, "color": color, "plate": plate,
                              "driver": "", "at": now, "by": int(by or 0), "created_at": now})
    return cid


async def car_update(cid: str, model: str, color: str, plate: str, by: int = 0) -> bool:
    db = _db_or_none()
    if db is None: return False
    r = await db.cars.update_one({"_id": cid}, {"$set": {"model": model, "color": color, "plate": plate,
                                                         "edited_at": datetime.now(timezone.utc),
                                                         "edited_by": int(by or 0)}})
    return r.matched_count > 0


async def car_delete(cid: str) -> bool:
    db = _db_or_none()
    if db is None: return False
    return (await db.cars.delete_one({"_id": cid})).deleted_count > 0


async def car_repair_set(cid: str, info: dict | None) -> bool:
    """Машина в ремонте (info: когда, кто сдал, пробег, что с ней) или забрана
    из ремонта (None). Закрепление за водителем при этом не меняется."""
    db = _db_or_none()
    if db is None: return False
    upd = {"$set": {"repair": info}} if info else {"$unset": {"repair": ""}}
    r = await db.cars.update_one({"_id": cid}, upd)
    return r.matched_count > 0


# Журнал ремонтов (1 окт 2026): одна запись на «сдали → забрали». Отметка на
# машине (cars.repair) отвечает «в ремонте ли сейчас», журнал — «сколько раз,
# на сколько дней, что чинили и сколько проехала в сервисе».
async def car_repair_open(doc: dict) -> str:
    db = _db_or_none()
    if db is None: return ""
    now = datetime.now(timezone.utc)
    rid = f"{doc.get('car_id')}:{now.strftime('%Y%m%d%H%M%S%f')}"
    await db.car_repairs.insert_one({"_id": rid, "out_at": now, **doc})
    return rid


async def car_repair_close(car_id: str, fields: dict) -> bool:
    """Закрыть последний открытый ремонт этой машины."""
    db = _db_or_none()
    if db is None: return False
    r = await db.car_repairs.find_one_and_update(
        {"car_id": car_id, "back_at": None},
        {"$set": {"back_at": datetime.now(timezone.utc), **fields}}, sort=[("out_at", -1)])
    return bool(r)


async def car_repairs_list(limit: int = 200) -> list:
    db = _db_or_none()
    if db is None: return []
    return await db.car_repairs.find({}).sort("out_at", -1).to_list(length=limit)


async def car_set_driver(cid: str, driver: str, by: int = 0, expect: str | None = None) -> bool:
    """Закрепить машину за водителем ("" — свободна). expect — у кого машина
    должна быть сейчас: не сходится — ничего не меняем, кто-то успел раньше."""
    db = _db_or_none()
    if db is None: return False
    flt = {"_id": cid}
    if expect is not None:
        flt["driver"] = expect
    r = await db.cars.update_one(flt, {"$set": {"driver": driver or "", "at": datetime.now(timezone.utc),
                                                "by": int(by or 0)}})
    return r.matched_count > 0


async def car_set_rent(cid: str, rent: str, by: str = "") -> bool:
    """Машина — за рентом, у которого мы её арендуем ("" — ни за каким).
    Владелец, 9 дек 2026: «в рп- надо учитывать какие тачки в каких рент карах мы
    арендуем … нужно закреплять какие то машины из тех что у нас в компании за
    этими рент карами». Рент — название статьи «Аренды машин»: статьи бюджета
    каждый месяц заводятся заново, со своими id, а название переходит из месяца в
    месяц. Поле у машины, а не у статьи, — у одной машины один рент."""
    db = _db_or_none()
    if db is None: return False
    r = await db.cars.update_one({"_id": cid}, {"$set": {"rent": rent or "", "rent_at": datetime.now(timezone.utc),
                                                         "rent_by": str(by or "")[:40]}})
    return r.matched_count > 0


async def car_set_rent_if(cid: str, expect: str, rent: str, by: str = "") -> bool:
    """Как car_set_rent, но только если рент машины сейчас — expect ("" — ни за
    каким, поля может и не быть): пакет машин из «Бюджета» (пакет AMBAR-Бюджет v9,
    18 дек 2026) пишется целиком или никак — не сошлось, кто-то успел раньше."""
    db = _db_or_none()
    if db is None: return False
    flt = {"_id": cid, "rent": expect} if expect else {"_id": cid, "$or": [{"rent": ""}, {"rent": None}]}
    r = await db.cars.update_one(flt, {"$set": {"rent": rent or "", "rent_at": datetime.now(timezone.utc),
                                                "rent_by": str(by or "")[:40]}})
    return r.matched_count > 0


async def car_rent_log_get(rid: str) -> dict | None:
    """Пакет машин с этим id запроса уже записан — его запись в журнале."""
    db = _db_or_none()
    if db is None or not rid: return None
    return await db.car_rent_log.find_one({"_id": rid})


async def car_rent_log_add(doc: dict) -> None:
    """Журнал пакетов машин между рентами: id запроса, месяц, кто, какие машины
    откуда куда (статьи месяца и названия рентов)."""
    db = _db_or_none()
    if db is None: return
    await db.car_rent_log.insert_one({**doc, "at": datetime.now(timezone.utc)})


async def cars_rent_rename(old: str, new: str) -> int:
    """Рент переименовали в бюджете — его машины переезжают на новое название."""
    db = _db_or_none()
    if db is None or not old or old == new: return 0
    r = await db.cars.update_many({"rent": old}, {"$set": {"rent": new}})
    return r.modified_count


async def cars_import_from_drivers() -> int:
    """Машины из записей водителей — в общий список. Ключ записи — номер, так
    что повторный перенос (два запроса разом) ничего не удвоит; из записи
    водителя поле убирается, и удалённая потом машина не воскреснет."""
    db = _db_or_none()
    if db is None: return 0
    n = 0
    for r in await db.drivers.find({"car": {"$exists": True}}).to_list(length=500):
        car = r.get("car") or {}
        if isinstance(car, dict) and any(str(v or "").strip() for v in car.values()):
            key = car_plate_key(car.get("plate")) or re.sub(r"\s+", "_", str(r.get("name") or ""))
            await db.cars.update_one(
                {"_id": "car_" + key},
                {"$setOnInsert": {"model": str(car.get("model") or ""), "color": str(car.get("color") or ""),
                                  "plate": str(car.get("plate") or ""), "driver": str(r.get("name") or ""),
                                  "at": r.get("car_at") or datetime.now(timezone.utc),
                                  "by": int(r.get("car_by") or 0),
                                  "created_at": r.get("car_at") or datetime.now(timezone.utc)}},
                upsert=True)
            n += 1
        await db.drivers.update_one({"_id": r["_id"]}, {"$unset": {"car": ""}})
    return n


# ── приём машины: пробег на въезде ───────────────────────────────────────────
# Владелец, 29 сен 2026: «водители, которые приезжают новенькие или с отпуска,
# должны будут фотографировать пробег машины и вписывать его вручную, это будет
# процедурой принятия автомобиля; без этого выйти на работу будет нельзя».
#
# Одна запись на период работы: _id = «имя:день начала периода». Повторный
# запрос ничего не удвоит, а новый период (вернулся из отпуска) — это новый
# ключ, то есть новый приём. Правило, когда он нужен, живёт в car_intake.py.
#
# Снимок — отдельной записью, как чек расхода: строку читают каждый раз, а
# картинку открывают редко.

def car_intake_id(name: str, since: str) -> str:
    return f"{str(name or '').strip()}:{str(since or '').strip()}"


async def car_intake_get(name: str, since: str) -> dict | None:
    d = _db_or_none()
    if d is None: return None
    return await d.car_intakes.find_one({"_id": car_intake_id(name, since)})


async def car_intake_set(name: str, since: str, doc: dict) -> bool:
    """Принял машину. True — записали впервые; повтор не трогает первую запись:
    пробег на въезде бывает один, и переписывать его задним числом незачем."""
    d = _db_or_none()
    if d is None: return False
    from pymongo.errors import DuplicateKeyError
    rec = {"_id": car_intake_id(name, since), "driver": str(name or ""), "since": str(since or ""),
           "at": datetime.now(timezone.utc), **doc}
    try:
        await d.car_intakes.insert_one(rec)
        return True
    except DuplicateKeyError:
        return False


async def car_intake_skip(name: str, since: str, by: str, note: str = "") -> bool:
    """Пропустить приём (машины нет, в ремонте, выходит на чужой). Запись всё
    равно заводится: «пропустили и почему» — такой же факт, как пробег."""
    return await car_intake_set(name, since, {"skipped": True, "skip_by": str(by or ""),
                                              "note": str(note or "")})


# С 1 окт 2026 показаний много: каждый месяц и при каждой смене машины
# (car_intake.py). Поэтому рядом с записью «на период» живёт журнал — у каждого
# показания свой _id. Пропуск владельца — такая же строка журнала. Снятое
# владельцем показание («переснять») не удаляется, а гасится полем void.

_CAR_LIVE = {"void": {"$ne": True}}


async def car_reading_add(name: str, doc: dict) -> str:
    """Новая строка журнала пробега. Возвращает её _id (он же ключ снимка)."""
    d = _db_or_none()
    if d is None: return ""
    now = datetime.now(timezone.utc)
    iid = f"{str(name or '').strip()}:{doc.get('car_id') or '-'}:{now.strftime('%Y%m%d%H%M%S%f')}"
    await d.car_intakes.insert_one({"_id": iid, "driver": str(name or ""), "at": now, **doc})
    return iid


async def car_reading_mine(name: str, car_id: str) -> dict | None:
    """Последнее показание (или пропуск) этого водителя по этой машине.
    car_id пустой — по любой."""
    d = _db_or_none()
    if d is None: return None
    flt = {"driver": str(name or ""), **_CAR_LIVE}
    if car_id:
        flt["car_id"] = car_id
    rows = await d.car_intakes.find(flt).sort("at", -1).limit(1).to_list(length=1)
    return rows[0] if rows else None


async def car_reading_get(iid: str) -> dict | None:
    d = _db_or_none()
    if d is None or not iid: return None
    return await d.car_intakes.find_one({"_id": iid})


async def car_reading_void(iid: str, by: str) -> bool:
    d = _db_or_none()
    if d is None or not iid: return False
    r = await d.car_intakes.update_one({"_id": iid, **_CAR_LIVE}, {"$set": {
        "void": True, "void_by": str(by or ""), "void_at": datetime.now(timezone.utc)}})
    return r.modified_count > 0


async def car_intake_last(car_id: str, before=None) -> dict | None:
    """Прошлое показание этой машины — чтобы видеть разницу и ловить нелепые числа."""
    d = _db_or_none()
    if d is None or not car_id: return None
    flt = {"car_id": car_id, "km": {"$gt": 0}, **_CAR_LIVE}
    if before is not None:
        flt["at"] = {"$lt": before}
    rows = await d.car_intakes.find(flt).sort("at", -1).limit(1).to_list(length=1)
    return rows[0] if rows else None


async def car_intakes_list(limit: int = 50) -> list:
    d = _db_or_none()
    if d is None: return []
    return await d.car_intakes.find({}).sort("at", -1).to_list(length=limit)


async def car_intake_photo_set(iid: str, photo: bytes, thumb: str = "") -> None:
    d = _db_or_none()
    if d is None or not iid or not photo: return
    from bson.binary import Binary
    await d.car_intake_photos.replace_one(
        {"_id": iid}, {"_id": iid, "img": Binary(photo), "thumb": thumb,
                       "at": datetime.now(timezone.utc)}, upsert=True)


async def car_intake_photo(iid: str) -> bytes:
    d = _db_or_none()
    if d is None: return b""
    doc = await d.car_intake_photos.find_one({"_id": iid}) or {}
    return bytes(doc.get("img") or b"")


async def driver_gear_set(name: str, ours_phone: bool, by: int = 0) -> bool:
    """Наш телефон у водителя — или он его вернул.

    Владелец, 24 сен 2026: «отметь у Муина, что у него наш телефон, он его
    должен вернуть». Живёт в реестре водителей рядом с машиной: это такая же
    выданная вещь, и спрашивают о ней там же, где «кто на каком районе»."""
    d = _db_or_none()
    if d is None: return False
    upd = ({"$set": {"ours_phone": True, "ours_phone_at": datetime.now(timezone.utc),
                     "ours_phone_by": int(by or 0)}} if ours_phone
           else {"$unset": {"ours_phone": "", "ours_phone_at": "", "ours_phone_by": ""}})
    r = await d.drivers.update_one({"name": name}, upd)
    return r.matched_count > 0


async def driver_adopt(name: str, telegram_id: int, by: int = 0) -> None:
    """Перенос уже работающего водителя из .env в базу: телефон известен,
    привязывать заново его не просим."""
    db = _db_or_none()
    if db is None: return
    await db.drivers.update_one(
        {"name": name},
        {"$set": {"telegram_id": int(telegram_id), "code": None,
                  "linked_at": datetime.now(timezone.utc), "linked_by": int(by or 0)}})


# ── расходы по водителям ─────────────────────────────────────────────────────
# Один документ на (день, водитель): отметка о выходе, ставка питания и список
# разовых трат. Ключ составной, потому что и то и другое правят в течение дня по
# одному человеку, а не всей сменой разом.

# ── реклама: откуда к нам приходят ──────────────────────────────────────────
async def promo_chat_seen(chat_id: int, title: str):
    """Реестр чатов, где рекламный бот отвечал.

    Нужен ради названий: в ссылке едет id, а в отчёте владелец должен видеть
    «Dubai Expats», а не «1002345678». Заодно считаем ответы — без них выйдет,
    что чат не приводит клиентов, хотя бот там ни разу и не сработал."""
    db = _db_or_none()
    if db is None: return
    now = datetime.now(timezone.utc)
    await db.promo_chats.update_one(
        {"_id": int(chat_id)},
        {"$set": {"title": title, "last": now},
         "$setOnInsert": {"first": now},
         "$inc": {"replies": 1}},
        upsert=True)


# ── Журнал рекламы ──────────────────────────────────────────────────────────
# Счётчик «11 ответов» говорит, что бот сработал, но не говорит ни когда, ни на
# чей вопрос, ни где это сообщение лежит. А спрашивают всегда именно это:
# человек пришёл — откуда именно, из какого поста, из какого разговора.
# Поэтому каждое срабатывание пишется отдельной строкой, со ссылкой на само
# сообщение там, где телеграм её позволяет собрать.
async def promo_log_add(doc: dict):
    db = _db_or_none()
    if db is None: return
    doc.setdefault("at", datetime.now(timezone.utc))
    try:
        await db.promo_log.insert_one(doc)
    except Exception as e:
        log.warning(f"promo_log_add: {e}")


async def promo_log(kind: str = "", limit: int = 300) -> list:
    """Журнал от свежего к старому. kind: 'reply' | 'post' | пусто — всё."""
    db = _db_or_none()
    if db is None: return []
    q = {"kind": kind} if kind else {}
    rows = await db.promo_log.find(q, {"_id": 0}).sort("at", -1).to_list(length=limit)
    for r in rows:
        r["at"] = str(r.get("at") or "")
    return rows


async def spend_by_customer() -> dict:
    """{telegram_id: {n, aed}} по доставленным заказам.

    Считает база, а не сервер: раньше ради этой сводки вычитывались все заказы
    целиком — мегабайт по сети и восемь секунд на тарифе, где скорость режется
    объёмом. Здесь же наружу выходит по три числа на клиента."""
    db = _db_or_none()
    if db is None: return {}
    cur = db.orders.aggregate([
        {"$match": {"status": "delivered", "test": {"$ne": True},
                    "customer_id": {"$nin": [None, 0]}}},
        {"$group": {"_id": "$customer_id", "n": {"$sum": 1},
                    "aed": {"$sum": {"$ifNull": ["$total", 0]}}}},
    ])
    out = {}
    for d in await cur.to_list(length=5000):
        try:
            out[int(d["_id"])] = {"n": int(d["n"]), "aed": int(d["aed"] or 0)}
        except (TypeError, ValueError):
            continue
    return out


async def get_promo_chats() -> list:
    db = _db_or_none()
    if db is None: return []
    return await db.promo_chats.find({}).to_list(length=500)


async def get_users_by_via() -> list:
    """Все, у кого записан канал прихода, — сырьё для отчёта по рекламе."""
    db = _db_or_none()
    if db is None: return []
    cur = db.users.find(
        {"invited_via": {"$exists": True, "$nin": [None, ""]}},
        {"_id": 0, "telegram_id": 1, "invited_via": 1, "invited_at": 1,
         "name": 1, "username": 1, "verified": 1})
    return await cur.to_list(length=20000)


# ── Заявки: что именно мы просили у магазина ────────────────────────────────
# Снимок нужен ради одной вещи — понять при возврате файла, что магазин
# отказал. В файле все позиции каталога, и ноль в строке сам по себе ничего не
# говорит: то ли не давали, то ли и не просили.
async def zayavka_save(day: str, asked: dict, by: dict = None):
    """Снимок заявки. `asked` — итоги по позициям, `by` — те же числа по точкам.

    Разбивка нужна разнице: магазин урезал Absolut с 20 до 12, и вопрос не
    «сколько не хватает», а «в какой район не доедет»."""
    db = _db_or_none()
    if db is None: return
    # $set, а не replace: в том же документе лежит заморозка дня (base,
    # buy_day) — replace_one стирал её при каждой отправке файла, и экран
    # заявки жил «предварительным расчётом» (найдено 24 окт 2026).
    await db.zayavki.update_one(
        {"_id": day}, {"$set": {"asked": asked, "by": by or {},
                                "at": datetime.now(timezone.utc)}},
        upsert=True)


async def zayavka_freeze_set(day: str, base: dict, buy_day: str, dist: dict = None) -> bool:
    """Заморозить заявку дня. Пишется ОДИН РАЗ — при закрытии смены.

    Владелец, 25 сен 2026: «заявка формируется автоматически только один раз
    в день, после закрытия смены, и она НЕ динамическая; дальше её могут
    только вручную редактировать, пока не сформируется новая». Поэтому запись
    только если снимка ещё нет: повторный расчёт не имеет права переписать
    числа, на которые человек уже смотрел и по которым, может быть, уже ушёл
    файл магазину.

    В снимке — только то, что считается от склада: остаток, норма, расчёт,
    перемещения. Ручные правки и выключенные районы НЕ замораживаются: они
    ложатся поверх при чтении и должны меняться в любой момент.
    """
    db = _db_or_none()
    if db is None: return False
    # upsert с фильтром «base ещё нет» на уже замороженном дне попытался бы
    # вставить второй документ с тем же _id — и это была бы ошибка дубликата
    # ключа, а не тихий отказ. Ловим её: «уже заморожено» — обычный ответ, а
    # не поломка.
    try:
        r = await db.zayavki.update_one(
            {"_id": day, "base": {"$exists": False}},
            {"$set": {"base": base, "buy_day": buy_day, "dist": dist or {},
                      "frozen_at": datetime.now(timezone.utc)},
             "$setOnInsert": {"asked": {}, "by": {}}},
            upsert=True)
    except Exception as e:                       # DuplicateKeyError и родня
        if "duplicate" not in str(e).lower():
            raise
        return False
    return bool(r.modified_count or r.upserted_id)


async def zayavka_freeze_get(day: str) -> dict:
    """{base, buy_day, frozen_at} или {} — если день ещё не замораживали."""
    db = _db_or_none()
    if db is None: return {}
    doc = await db.zayavki.find_one({"_id": day},
                                    {"base": 1, "buy_day": 1, "frozen_at": 1, "dist": 1})
    if not doc or not doc.get("base"):
        return {}
    return {"base": doc["base"], "buy_day": doc.get("buy_day") or "",
            "dist": doc.get("dist") or {}, "frozen_at": doc.get("frozen_at")}


async def zayavka_shelves(days: list) -> dict:
    """{день: {"base", "dist"}} собранных заявок этих дней — у кого есть основа.

    Расчёту норм (stock_routes._forecast) нужен остаток района на конец каждой
    смены за восемь недель: день, когда товара на полке не было, в спрос не
    идёт. Основа дня пишется один раз (zayavka_freeze_set) и больше не
    меняется, поэтому спрашивать стоит только те дни, которых ещё нет на руках.
    """
    db = _db_or_none()
    if db is None or not days: return {}
    cur = db.zayavki.find({"_id": {"$in": list(days)}, "base": {"$exists": True}},
                          {"base": 1, "dist": 1})
    return {d["_id"]: {"base": d.get("base") or {}, "dist": d.get("dist") or {}}
            for d in await cur.to_list(length=len(days))}


async def supplies_main_span(day_from: str, day_to: str) -> list:
    """Основные поставки магазина с днём закупки в отрезке (включительно),
    кроме отменённых — коротко: день, статус, задачи районов и что из
    запрошенного магазин дал: [{day, status, tasks, items: [{id, asked, qty}],
    dropped: [{id}]}].

    По ним расчёт норм видит, как часто району возят и какие позиции магазин
    привозит через раз. Закупки на других базах (kind = extra) сюда не идут:
    это разовая покупка, а не ритм."""
    db = _db_or_none()
    if db is None or not day_from or not day_to: return []
    cur = db.supplies.find(
        {"day": {"$gte": day_from, "$lte": day_to}, "kind": {"$in": [None, "main"]},
         "status": {"$ne": "cancelled"}},
        {"day": 1, "status": 1, "tasks": 1, "items.id": 1, "items.asked": 1,
         "items.qty": 1, "dropped.id": 1})
    return await cur.to_list(length=2000)


async def supply_of_day(day: str) -> dict:
    """Основная поставка, собранная по заявке этого дня (kind != extra).

    Связка нужна экрану заявки: она собирается при закрытии смены, а
    окончательный вид принимает, когда магазин прислал ответ (владелец,
    25 сен 2026). До ответа показываем «просим», после — «дают».
    """
    db = _db_or_none()
    if db is None: return {}
    # Состав нужен: по нему считается, на сколько мы в итоге закупаемся.
    return await db.supplies.find_one(
        {"day": day, "kind": {"$ne": "extra"}}, sort=[("at", -1)]) or {}


async def supply_of_order(days: list, since=None, until=None) -> dict:
    """Основная поставка, заведённая по СОБРАННОЙ заявке (kind != extra), или {}.

    days  — день закупки документа и день его смены. Поставка датируется днём
            закупки (4 ноя 2026); до того — учётными сутками загрузки ответа,
            и у ответа, загруженного до 10:00, это был день смены.
    since — когда заявку собрали (frozen_at). Поставка, заведённая раньше, —
            ответ на ПРОШЛУЮ заявку: её день закупки и есть день этой смены.
            Без этой границы утром, пока магазин не ответил, новая заявка
            показывала вчерашнюю поставку — «Приняли всё» и вчерашние числа
            вместо того, что просим сегодня (владелец, 9 ноя 2026).
    until — когда собрали следующую заявку: с этого момента ответ магазина
            ложится уже на неё (supply_routes.answer_day берёт последний
            высланный документ). Нужна старым дням, где две поставки стоят
            под одним числом.
    """
    db = _db_or_none()
    if db is None: return {}
    days = [d for d in dict.fromkeys(days or []) if d]
    if not days: return {}
    since, until = _dt_aware(since), _dt_aware(until)
    rows = await db.supplies.find({"day": {"$in": days}, "kind": {"$ne": "extra"}}) \
                            .sort("at", -1).to_list(length=20)
    for s in rows:
        at = _dt_aware(s.get("at"))
        if at and since and at < since:
            continue                    # заведена до сборки этой заявки
        if at and until and at >= until:
            continue                    # заведена уже при следующей заявке
        return s
    return {}


async def zayavka_frozen_after(day: str):
    """Когда собрали следующую заявку после документа этого дня, или None."""
    db = _db_or_none()
    if db is None or not day: return None
    rows = await db.zayavki.find({"_id": {"$gt": day}, "base": {"$exists": True}},
                                 {"frozen_at": 1}).sort("_id", 1).to_list(length=3)
    for doc in rows:
        if isinstance(doc.get("_id"), str) and len(doc["_id"]) == 10:
            return doc.get("frozen_at")
    return None


# ── коды, найденные водителем и не внесённые в реестр ───────────────────────
# Водитель пикает мешки свободным сканером и натыкается на наклейку, которой в
# учёте нет. Сам он её внести не может — позицию выбирает владелец (25 сен
# 2026: «пусть приходит сообщение в АМБАР СТАР, и можно либо ничего с ним не
# делать, либо зачислить на склад как позицию, я сам выберу какую»).

async def qr_found_add(code: str, district: str, driver: str, at) -> bool:
    """Записать находку. True — если такой ещё не находили (тогда шлём весть)."""
    d = _db_or_none()
    if d is None or not code: return False
    r = await d.qr_found.update_one(
        {"_id": code},
        {"$setOnInsert": {"code": code, "district": district, "driver": driver,
                          "at": at, "status": "open"}},
        upsert=True)
    return bool(r.upserted_id)


async def qr_found_list(status: str = "open", limit: int = 50) -> list:
    d = _db_or_none()
    if d is None: return []
    q = {"status": status} if status else {}
    return await d.qr_found.find(q, {"_id": 0}).sort("at", -1).to_list(length=limit)


async def qr_found_close(code: str, status: str, by: str = "") -> bool:
    """Решение принято: added — внесли на склад, ignored — оставили как есть."""
    d = _db_or_none()
    if d is None or not code: return False
    r = await d.qr_found.update_one(
        {"_id": code, "status": "open"},
        {"$set": {"status": status, "decided_at": datetime.now(timezone.utc),
                  "decided_by": by}})
    return bool(r.modified_count)


async def zayavka_freeze_for_buy(buy_day: str) -> dict:
    """Собранная заявка, по которой закупаемся В ЭТОТ день.

    Экран спрашивает «заявку на 25 сентября», а документ лежит под днём
    закрытой смены (24-го): смену закрывают утром, и собранная в этот момент
    заявка — заявка на сегодня. Ищем по дню закупки, иначе экран просит день,
    под которым снимка нет, и считает заново — ровно то, от чего уходили.
    """
    db = _db_or_none()
    if db is None or not buy_day: return {}
    doc = await db.zayavki.find_one({"buy_day": buy_day, "base": {"$exists": True}},
                                    sort=[("_id", -1)])
    if not doc:
        return {}
    return {"day": doc["_id"], "base": doc.get("base") or {},
            "buy_day": doc.get("buy_day") or "", "dist": doc.get("dist") or {},
            "frozen_at": doc.get("frozen_at")}


async def zayavka_freeze_last() -> dict:
    """Самая свежая замороженная заявка: {day, base, buy_day, dist, frozen_at}.

    Днём на экране должна стоять та заявка, что собралась утром при закрытии
    смены, — а не живой прикид на завтрашнюю (владелец, 25 сен 2026: «вот
    сформировалась заявка — всё, дальше её могут только вручную
    редактировать, пока не сформируется новая в конце смены»). Поэтому экран
    спрашивает не «сегодняшний день», а «последнюю собранную».
    """
    db = _db_or_none()
    if db is None: return {}
    doc = await db.zayavki.find_one({"base": {"$exists": True}}, sort=[("_id", -1)])
    if not doc:
        return {}
    return {"day": doc["_id"], "base": doc.get("base") or {},
            "buy_day": doc.get("buy_day") or "", "dist": doc.get("dist") or {},
            "frozen_at": doc.get("frozen_at")}


async def zayavka_freeze_last_meta() -> dict:
    """Самая свежая собранная заявка без основы: {day, buy_day, frozen_at} или {}.

    То же, что zayavka_freeze_last, только без сотен клеток: панели оператора
    перед каждой правкой нужно знать лишь, какая заявка сейчас последняя и на
    какой день по ней закупают."""
    db = _db_or_none()
    if db is None: return {}
    doc = await db.zayavki.find_one({"base": {"$exists": True}},
                                    {"buy_day": 1, "frozen_at": 1}, sort=[("_id", -1)])
    if not doc:
        return {}
    return {"day": doc["_id"], "buy_day": doc.get("buy_day") or "",
            "frozen_at": doc.get("frozen_at")}


async def zayavka_last() -> dict:
    db = _db_or_none()
    if db is None: return {}
    doc = await db.zayavki.find_one(sort=[("at", -1)])
    return (doc or {}).get("asked") or {}


async def zayavka_last_full() -> dict:
    db = _db_or_none()
    if db is None: return {}
    return await db.zayavki.find_one(sort=[("at", -1)]) or {}


# ── Приём заказа: захват, а не запись ───────────────────────────────────────
# Заказ достаётся одному. Два оператора с двух устройств нажимают «Принять»
# одновременно чаще, чем кажется: карточка висит у всех, и когда она наконец
# появляется, тянутся к ней сразу двое. Обычный update здесь молча пропустил бы
# обоих — клиент получил бы два подтверждения с разным временем.
#
# Поэтому статус меняем условием: сработало — заказ твой, вернулось ничего —
# его взяли раньше, и это не ошибка, а нормальный ответ, который надо показать.
async def order_day_now(district: str) -> str:
    """Каким днём подписать заказ, который берут в работу сейчас: учётные
    сутки, а если смену этого района за них уже закрыли — следующий день
    (bizday.py). Иначе утренний заказ падал бы в закрытую и посчитанную смену."""
    from bizday import biz_day, next_day
    day = biz_day()
    db = _db_or_none()
    if db is None or not district:
        return day
    try:
        if await db.shift_days.find_one({"_id": f"{day}:{district}"}, {"_id": 1}):
            return next_day(day)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[orders] день заказа: смены не прочитаны ({e})")
    return day


async def shift_day_get(day: str, district: str) -> dict | None:
    """Запись закрытия смены района за день (shift_days {day}:{district}) или
    None — смену ещё не закрывали."""
    db = _db_or_none()
    if db is None or not district: return None
    return await db.shift_days.find_one({"_id": f"{day}:{district}"})


async def claim_order(oid: str, fields: dict) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    from pymongo import ReturnDocument
    doc = await db.orders.find_one_and_update(
        {"order_id": oid, "status": "pending"},
        {"$set": fields},
        projection={"_id": 0},
        return_document=ReturnDocument.AFTER)
    if doc: _orders_dirty()
    return doc


async def orders_changed_since(iso: str, limit: int = 400) -> list:
    """Заказы, тронутые после указанного момента — для опроса из панели.

    Панель спрашивает «что нового» каждые пару секунд; выкачивать всю смену
    ради одного изменившегося заказа незачем."""
    db = _db_or_none()
    if db is None: return []
    cur = db.orders.find({"updated_at": {"$gt": iso}}, {"_id": 0}) \
                   .sort("updated_at", 1).limit(limit)
    return await cur.to_list(length=limit)


# ── Кто на каком районе ─────────────────────────────────────────────────────
# Расписание живёт в config_staff, но люди меняются местами чаще, чем выходит
# релиз: ушёл в отпуск, взяли нового, поменялись сменами. Перестановка лежит
# здесь и накладывается поверх расписания, поэтому её всегда видно и всегда
# можно снять — в коде остаётся то, как задумано.
async def staff_map_get() -> dict:
    db = _db_or_none()
    if db is None: return {}
    cur = db.staff_map.find({})
    return {d["_id"]: d["operator"] async for d in cur if d.get("operator")}


async def staff_map_set(district: str, operator: str):
    db = _db_or_none()
    if db is None: return
    if operator:
        await db.staff_map.replace_one(
            {"_id": district}, {"_id": district, "operator": operator,
                                "at": datetime.now(timezone.utc)}, upsert=True)
    else:
        await db.staff_map.delete_one({"_id": district})


async def staff_map_clear():
    db = _db_or_none()
    if db is None: return
    await db.staff_map.delete_many({})


async def driver_map_clear():
    db = _db_or_none()
    if db is None: return
    await db.driver_map.delete_many({})


async def driver_map_get() -> dict:
    """Кто из водителей стоит не там, где в расписании: имя → район."""
    db = _db_or_none()
    if db is None: return {}
    cur = db.driver_map.find({})
    return {d["_id"]: d["district"] async for d in cur if d.get("district")}


async def driver_map_set(driver: str, district: str):
    db = _db_or_none()
    if db is None: return
    if district:
        await db.driver_map.replace_one(
            {"_id": driver}, {"_id": driver, "district": district,
                              "at": datetime.now(timezone.utc)}, upsert=True)
    else:
        await db.driver_map.delete_one({"_id": driver})


# ── Картинки, уже загруженные в телеграм ────────────────────────────────────
# Раз отданный телеграму файл получает file_id и живёт у них вечно. Дальше
# карточку можно собирать по этому id, и телеграму не нужно ходить к нам за
# картинкой в момент, когда человек набирает имя бота: именно это хождение и
# показывает пустую карточку — оно медленное и молча срывается.
async def tg_file_get(name: str):
    db = _db_or_none()
    if db is None: return None
    doc = await db.tg_files.find_one({"_id": name})
    return (doc or {}).get("file_id")


async def tg_file_set(name: str, file_id: str):
    db = _db_or_none()
    if db is None: return
    await db.tg_files.replace_one(
        {"_id": name}, {"_id": name, "file_id": file_id,
                        "at": datetime.now(timezone.utc)}, upsert=True)


# ── Ручные правки заявки ────────────────────────────────────────────────────
# Расчёт по норме — предложение, а не приговор: владелец видит полку своими
# глазами и знает, что через два дня свадьба, а по этой позиции магазин тянет.
# Правка живёт отдельно от расчёта, поэтому её всегда можно снять и вернуться
# к тому, что посчитала программа.
async def zayavka_edit_set(day: str, pid: str, district: str, qty, op=None):
    """Ручное число клетки заявки; qty=None — вернуть расчёт.

    op — чьё это число. True — оператора: рядом с клеткой пишем то же число
    под opc.<позиция>.<район>. По нему STAR знает, что часть района
    отредактировал оператор (владелец, 12 дек 2026: на каждом районе —
    «согласовали ли они эту заявку или редактировали»): сами клетки автора не
    хранят. False — старшего: отметку оператора с клетки снимаем, число теперь
    его. None — отметку не трогаем: так пишет ответ магазина, и после ответа
    видно, что оператор правил до него. Возврат расчёта снимает и отметку."""
    db = _db_or_none()
    if db is None: return
    key, чьё = f"by.{pid}.{district}", f"opc.{pid}.{district}"
    if qty is None:
        await db.zayavka_edits.update_one({"_id": day}, {"$unset": {key: "", чьё: ""}}, upsert=True)
        return
    upd = {"$set": {key: _half(qty), "at": datetime.now(timezone.utc)}}
    if op is True:
        upd["$set"][чьё] = _half(qty)
    elif op is False:
        upd["$unset"] = {чьё: ""}
    await db.zayavka_edits.update_one({"_id": day}, upd, upsert=True)


async def zayavka_edit_clear(day: str, pid: str = None, districts=None) -> list:
    """Снять правки количеств. Выключенные районы (off) это не трогает: их
    выключают отдельным решением, и «снять правки» его не отменяет.

    districts — только в этих районах: оператор отвечает за свои районы и
    чужих правок не снимает (владелец, 12 дек 2026: «чтобы каждый отвечал за
    свой район»). None — во всех, как у старшего. Возвращает районы, в
    которых правка действительно была и снята.

    Вместе с числом снимается и отметка «число оператора» (opc, см.
    zayavka_edit_set): клетка вернулась к расчёту — правки оператора в ней нет."""
    db = _db_or_none()
    if db is None: return []
    doc = await db.zayavka_edits.find_one({"_id": day}, {"by": 1, "opc": 1}) or {}
    by = doc.get("by") or {}
    opc = doc.get("opc") or {}
    if districts is None:
        было = sorted({o for k, cells in by.items() if (not pid or k == pid)
                       for o in (cells or {})})
        снять = {f"by.{pid}": "", f"opc.{pid}": ""} if pid else {"by": "", "opc": ""}
        await db.zayavka_edits.update_one({"_id": day}, {"$unset": снять})
        return было
    свои = set(districts)
    снять = {f"by.{k}.{o}": "" for k, cells in by.items() if (not pid or k == pid)
             for o in (cells or {}) if o in свои}
    чьи = {f"opc.{k}.{o}": "" for k, cells in opc.items() if (not pid or k == pid)
           for o in (cells or {}) if o in свои}
    if снять or чьи:
        await db.zayavka_edits.update_one({"_id": day}, {"$unset": {**снять, **чьи}})
    return sorted({k.rsplit(".", 1)[1] for k in снять})


async def zayavka_ok_set(day: str, district: str, by=None) -> None:
    """Оператор согласовал часть заявки своего района — или согласование
    снято (by=None).

    Владелец, 12 дек 2026: «на каждом районе по отдельности … должно будет
    писать — согласовали ли они эту заявку или редактировали — согласовали
    значит оставили ровно в том виде как она была сформирована ботом».
    Согласование — действие оператора: «не открывал» и «посмотрел и оставил
    как есть» по одним клеткам не различить. Лежит у правок заявки дня:
    ok_d.<район> = {by, at}."""
    db = _db_or_none()
    if db is None: return
    key = f"ok_d.{district}"
    if by is None:
        await db.zayavka_edits.update_one({"_id": day}, {"$unset": {key: ""}})
        return
    await db.zayavka_edits.update_one(
        {"_id": day}, {"$set": {key: {"by": str(by or "")[:60], "at": datetime.now(timezone.utc)}}},
        upsert=True)


async def zayavka_review(day: str) -> dict:
    """{ok: {район: {by, at}}, opc: {позиция: {район: число}}, since} —
    согласования районов и числа, поставленные операторами: из них состояние
    части района («согласована / отредактирована / не согласована»)."""
    db = _db_or_none()
    if db is None: return {"ok": {}, "opc": {}, "since": None}
    doc = await db.zayavka_edits.find_one({"_id": day}, {"ok_d": 1, "opc": 1, "opc_since": 1}) or {}
    return {"ok": doc.get("ok_d") or {}, "opc": doc.get("opc") or {},
            # С какого момента правки операторов этой заявки подписаны (см.
            # zayavka_op_touch); None — подписанных правок у неё не было.
            "since": doc.get("opc_since")}


async def zayavka_op_touch(day: str, who: str = "", districts=()) -> None:
    """Заявку дня правил оператор — след рядом с её правками.

    Владелец, 10 дек 2026: «у меня в приложении STAR я не вижу, редактировали
    операторы эту заявку или нет». Сами клетки автора не хранят (и ответ
    магазина пишет в них же), поэтому отметка своя: когда оператор сохранил
    правку в первый и в последний раз, кто и сколько раз. «Вернуть расчёт» из
    операторской — тоже его правка. Снятие правок старшим отметку не стирает:
    оператор заявку правил, а что из этого осталось — видно по клеткам."""
    db = _db_or_none()
    if db is None or not day: return
    now = datetime.now(timezone.utc)
    кто = str(who or "")[:60]
    ставим = {"op.at": now, "op.by": кто}
    # opc_since — с какого момента числа операторов в этой заявке подписаны
    # (opc, см. zayavka_edit_set): ставит первая же правка оператора при этом
    # коде. Район, который оператор начал править раньше (first_at меньше),
    # правили ещё без подписи — его ручные числа без автора считаются числами
    # оператора (stock_routes.order_rows). Так читается заявка смены 11 дек
    # 2026: её правили утром 12-го, между выкладкой «заявки по районам» и
    # выкладкой состояний районов.
    первое = {"op.first_at": now, "opc_since": now}
    счёт = {"op.n": 1}
    # И по району: каждый оператор отвечает за свой район, и старший в STAR
    # видит на карточке района, кто его часть заявки правил и когда.
    for o in districts or ():
        ставим[f"op_d.{o}.at"] = now
        ставим[f"op_d.{o}.by"] = кто
        первое[f"op_d.{o}.first_at"] = now
        счёт[f"op_d.{o}.n"] = 1
    await db.zayavka_edits.update_one(
        {"_id": day}, {"$set": ставим, "$min": первое, "$inc": счёт}, upsert=True)


async def zayavka_freeze_meta(day: str) -> dict:
    """Собрана ли заявка дня и когда: {buy_day, frozen_at} или {}.

    То же условие, что у zayavka_freeze_get (основа есть и не пуста), только
    без самой основы: в ней сотни клеток, а чек-листу, который страница
    перечитывает каждые пять минут, нужны два поля."""
    db = _db_or_none()
    if db is None or not day: return {}
    doc = await db.zayavki.find_one({"_id": day, "base": {"$exists": True, "$ne": {}}},
                                    {"buy_day": 1, "frozen_at": 1})
    if not doc:
        return {}
    return {"buy_day": doc.get("buy_day") or "", "frozen_at": doc.get("frozen_at")}


async def zayavka_op(day: str) -> dict:
    """Отметка «заявку правил оператор»: {at, first_at, by, n} или {}."""
    db = _db_or_none()
    if db is None or not day: return {}
    doc = await db.zayavka_edits.find_one({"_id": day}, {"op": 1})
    return (doc or {}).get("op") or {}


async def zayavka_op_d(day: str) -> dict:
    """Отметки «часть заявки района правил оператор»: {район: {at, first_at, by, n}}."""
    db = _db_or_none()
    if db is None or not day: return {}
    doc = await db.zayavka_edits.find_one({"_id": day}, {"op_d": 1})
    return dict((doc or {}).get("op_d") or {})


async def zayavka_off_set(day: str, district: str, off: bool, by: str = "", op: bool = False) -> None:
    """Район не едет в эту заявку (или снова едет).

    Владелец, 24 сен 2026: «закупка нужна честно прям именно на один билдинг,
    дай все остальные вручную отменить и отправить на Барракуду». Решение —
    на день: назавтра заявка собирается заново и просит всё, что нужно.

    Рядом с решением — кто и когда его принял (off_by.<район> = {by, at, op}):
    район снимает и оператор, пока старший спит, и старший, открыв STAR, должен
    видеть, что район выключил не он (владелец, 12 дек 2026: «нажал оператор,
    что везти на тиком не надо, тогда в стар заявка редактируется уже с этим
    условием, хотя старший может и вернуть любой район обратно»). Вернули
    район — запись о том, кто выключал, уходит вместе с решением."""
    db = _db_or_none()
    if db is None: return
    now = datetime.now(timezone.utc)
    upd = {"$addToSet" if off else "$pull": {"off": district}}
    upd["$set"] = {"at": now}
    if off:
        upd["$set"][f"off_by.{district}"] = {"by": str(by or "")[:60], "at": now, "op": bool(op)}
    else:
        upd["$unset"] = {f"off_by.{district}": ""}
    await db.zayavka_edits.update_one({"_id": day}, upd, upsert=True)


async def zayavka_off(day: str) -> list:
    """Районы, выключенные из заявки этого дня."""
    db = _db_or_none()
    if db is None: return []
    doc = await db.zayavka_edits.find_one({"_id": day}, {"off": 1})
    return list((doc or {}).get("off") or [])


async def zayavka_off_by(day: str) -> dict:
    """Кто и когда выключил район из заявки дня: {район: {by, at, op}}."""
    db = _db_or_none()
    if db is None or not day: return {}
    doc = await db.zayavka_edits.find_one({"_id": day}, {"off_by": 1})
    return dict((doc or {}).get("off_by") or {})


async def zayavka_doc(day: str) -> dict:
    """Документ заявки дня целиком — хронологии нужны frozen_at и at."""
    db = _db_or_none()
    if db is None or not day: return {}
    return await db.zayavki.find_one({"_id": day}) or {}


async def zayavka_edits_doc(day: str) -> dict:
    db = _db_or_none()
    if db is None or not day: return {}
    return await db.zayavka_edits.find_one({"_id": day}) or {}


# ── Журнал заявки (supply_log.py) ───────────────────────────────────────────
# Запись — один шаг: {sid, day, kind, who, district, note, data, at}. sid пуст у
# шагов заявки дня (файл выслан, правки) — они лежат под day (zayavki._id).
async def supplies_of_day(day: str) -> list:
    """Поставки магазина за день закупки — без состава, только времена."""
    db = _db_or_none()
    if db is None or not day: return []
    return await db.supplies.find({"day": day, "kind": {"$in": [None, "main"]}},
                                  {"at": 1, "first_at": 1, "replaced_at": 1}).to_list(length=50)


async def supply_event_add(doc: dict) -> None:
    db = _db_or_none()
    if db is None: return
    await db.supply_events.insert_one(doc)


async def supply_events(sid: str) -> list:
    db = _db_or_none()
    if db is None or not sid: return []
    return await db.supply_events.find({"sid": sid}).sort("at", 1).to_list(length=2000)


async def supply_events_day(day: str) -> list:
    """Шаги заявки дня без поставки: файл выслан, заявку поправили."""
    db = _db_or_none()
    if db is None or not day: return []
    return await db.supply_events.find({"sid": "", "day": day}).sort("at", 1).to_list(length=2000)


# ── Журнал сбора выручки (owner_routes.cash_receive, cash_history) ───────────
# Запись — одно нажатие: {kind: got|back, district, page, days: [...], mode,
# by (имя, не id), at}. got — «Получил» (целиком, за день или перенос при
# идущей смене), back — отметку сняли (кнопкой на странице или из истории).
async def cash_event_add(doc: dict) -> None:
    db = _db_or_none()
    if db is None: return
    await db.cash_events.insert_one(doc)


async def cash_events_since(at_iso: str) -> list:
    """Записи журнала не старше at_iso, новые первыми."""
    db = _db_or_none()
    if db is None: return []
    return await db.cash_events.find({"at": {"$gte": at_iso}}, {"_id": 1, "kind": 1, "district": 1, "page": 1,
                                                                 "days": 1, "mode": 1, "by": 1, "at": 1}
                                     ).sort("at", -1).to_list(length=2000)


# ── Журнал распределения (finance_routes.handle_day_ok / handle_day_set,
# owner_routes.cash_history) ─────────────────────────────────────────────────
# Запись — одно нажатие: {kind: ok|set, day, at, by (имя, не id), …}. ok —
# «Подтвердить распределение»: aside, collected, np_plus, base — раскладка и
# выручка дня на момент подтверждения, cr_in — крипта дня, вся в РП+, какой
# она была в ту минуту (с 12 дек 2026; до этого — collected_cr, «РП+
# криптой», вписанное числом), again — день уже был подтверждён; set — правка
# поля уже подтверждённого дня: field, value, was.
# Черновик неподтверждённого дня сюда не идёт — его запишет подтверждение.
async def dist_event_add(doc: dict) -> None:
    db = _db_or_none()
    if db is None: return
    await db.dist_events.insert_one(doc)


async def dist_events_since(at_iso: str) -> list:
    """Записи журнала распределения не старше at_iso, новые первыми."""
    db = _db_or_none()
    if db is None: return []
    return await db.dist_events.find({"at": {"$gte": at_iso}},
                                     {"_id": 1, "kind": 1, "day": 1, "at": 1, "by": 1, "aside": 1, "collected": 1,
                                      "collected_cr": 1, "cr_in": 1, "np_plus": 1, "base": 1, "again": 1, "field": 1,
                                      "value": 1, "was": 1}).sort("at", -1).to_list(length=2000)


async def dist_events_day(day: str) -> list:
    """Записи журнала распределения за день раскладки (kind, at), старые первыми —
    finance_routes.handle_day_undo смотрит, есть ли в журнале само подтверждение."""
    db = _db_or_none()
    if db is None: return []
    return await db.dist_events.find({"day": day}, {"_id": 1, "kind": 1, "at": 1}).sort("at", 1).to_list(length=500)


async def zayavka_edits(day: str) -> dict:
    db = _db_or_none()
    if db is None: return {}
    doc = await db.zayavka_edits.find_one({"_id": day})
    return (doc or {}).get("by") or {}


# ── Поставки: заявка ушла в магазин, вернулась и стала списком на забор ─────
async def supply_save(doc: dict):
    db = _db_or_none()
    if db is None: return
    await db.supplies.replace_one({"_id": doc["_id"]}, doc, upsert=True)


async def supply_insert(doc: dict) -> bool:
    """Завести НОВУЮ поставку. False — номер занят: supply_save записал бы
    поверх и молча стёр чужую заявку, а здесь это отказ."""
    db = _db_or_none()
    if db is None: return True
    from pymongo.errors import DuplicateKeyError
    try:
        await db.supplies.insert_one(doc)
        return True
    except DuplicateKeyError:
        return False


# Настройки, которые правит старший в приложении (правила штрафов и т. п.):
# один документ на ключ в app_settings.
async def setting_get(key: str) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    return await db.app_settings.find_one({"_id": key}, {"_id": 0})


async def setting_set(key: str, doc: dict) -> None:
    db = _db_or_none()
    if db is None: return
    await db.app_settings.replace_one({"_id": key}, {"_id": key, **doc}, upsert=True)


async def once_mark(key: str, day: str) -> bool:
    """Отметить «сегодня это уже сделано». True — отметили сейчас (значит,
    делать), False — отметка уже стояла. Для того, что шлётся раз в сутки:
    рестарт службы не должен слать второй раз."""
    db = _db_or_none()
    if db is None: return False
    from pymongo.errors import DuplicateKeyError
    try:
        await db.once_marks.insert_one({"_id": f"{key}:{day}", "at": datetime.now(timezone.utc)})
        return True
    except DuplicateKeyError:
        return False


async def supply_replace_untouched(doc: dict, districts: list, statuses: tuple = ("open",)) -> bool:
    """Заменить открытую поставку новой целиком — только если по ней ещё ничего
    не приняли. Условие стоит в самом запросе: между «посмотрел, что не
    начинали» и «записал» помещается первая бутылка водителя, и замена стёрла
    бы её из заявки, оставив в реестре. statuses — в каких статусах можно:
    свободная заявка Барракуде получает ответ магазина из wait."""
    db = _db_or_none()
    if db is None: return False
    q = {"_id": doc["_id"], "status": {"$in": list(statuses)}}
    for o in districts:
        q[f"tasks.{o}.noscan_at"] = None
        q[f"tasks.{o}.done_at"] = None
        q[f"tasks.{o}.scanned"] = {"$in": [0, None]}
    r = await db.supplies.replace_one(q, doc)
    return r.matched_count > 0


async def supply_main_open(day: str) -> dict | None:
    """Открытая основная поставка этого дня — самая свежая."""
    db = _db_or_none()
    if db is None: return None
    return await db.supplies.find_one(
        {"status": "open", "day": day, "kind": {"$in": [None, "main"]}}, sort=[("at", -1)])


async def supply_get(sid: str) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    return await db.supplies.find_one({"_id": sid})


async def supply_list(limit: int = 30, status: str = None) -> list:
    db = _db_or_none()
    if db is None: return []
    q = {"status": status} if status else {}
    cur = db.supplies.find(q).sort("at", -1).limit(limit)
    rows = await cur.to_list(length=limit)
    for r in rows:
        r["supply_id"] = r.pop("_id")
        r["at"] = str(r.get("at") or "")
    return rows


async def intake_scanners(sids: list) -> dict:
    """{(поставка, район): [{who, n, units, first, last}, …]} — кто и сколько
    кодов отсканировал по приёмке. По именам из самих кодов, а не по задаче:
    район мог начать водитель, а дочитать старший. Убранные из приёмки коды
    стёрты из реестра (task_undo → qr_remove), их здесь нет — их число
    держит сама задача (undo)."""
    db = _db_or_none()
    if db is None or not sids: return {}
    cur = db.qr_codes.aggregate([
        {"$match": {"supply_id": {"$in": list(sids)}, "src": {"$in": ["intake", "cover"]}}},
        {"$group": {"_id": {"s": "$supply_id", "o": {"$ifNull": ["$origin", "$district"]},
                            "w": {"$ifNull": ["$driver", ""]}},
                    "n": {"$sum": 1}, "u": {"$sum": QR_QTY},
                    "first": {"$min": "$at"}, "last": {"$max": "$at"}}},
    ])
    out: dict = {}
    for d in await cur.to_list(length=5000):
        k = d.get("_id") or {}
        out.setdefault((k.get("s"), k.get("o")), []).append(
            {"who": k.get("w") or "", "n": int(d.get("n") or 0), "units": _qn(d.get("u") or 0),
             "first": d.get("first"), "last": d.get("last")})
    for lst in out.values():
        lst.sort(key=lambda x: -x["n"])
    return out


async def supply_task_cancel(sid: str, district: str, who: str, now) -> bool:
    """Отменить задачу района точечно: только если она ещё открыта и не
    отменена. Документ целиком не переписываем — скан по соседнему району в
    эту же секунду остаётся на месте."""
    db = _db_or_none()
    if db is None: return False
    r = await db.supplies.update_one(
        {"_id": sid, "status": "open", f"tasks.{district}.done_at": None,
         f"tasks.{district}.cancelled_at": None},
        {"$set": {f"tasks.{district}.cancelled_at": now, f"tasks.{district}.cancelled_by": who,
                  f"tasks.{district}.driver": "", f"tasks.{district}.driver_id": 0,
                  f"tasks.{district}.claimed_at": None}})
    return r.modified_count > 0


async def supply_set(sid: str, fields: dict, only_open: bool = True) -> bool:
    """Поставить поля поставки (статус, время закрытия) одним $set."""
    db = _db_or_none()
    if db is None: return False
    q = {"_id": sid, "status": "open"} if only_open else {"_id": sid}
    r = await db.supplies.update_one(q, {"$set": fields})
    return r.modified_count > 0


async def supply_base_rename(sid: str, old: str, new: str) -> bool:
    """Назвать базу доп. заявки по факту — в любом статусе. У черновиков,
    собранных из её недобора, в «где уже искали» старое имя меняется на новое."""
    db = _db_or_none()
    if db is None: return False
    r = await db.supplies.update_one({"_id": sid}, {"$set": {"base": new}})
    if old:
        async for c in db.supplies.find({"from_supply": sid, "tried_bases": old}, {"tried_bases": 1}):
            tried = list(dict.fromkeys(new if b == old else b for b in (c.get("tried_bases") or [])))
            await db.supplies.update_one({"_id": c["_id"]}, {"$set": {"tried_bases": tried}})
    return r.modified_count > 0


async def supplies_children(sids: list) -> dict:
    """Заявки, собранные из недобора указанных: {родитель: [дети]}. Дети —
    без задач целиком: нужен состав по районам, статус и база."""
    db = _db_or_none()
    if db is None or not sids: return {}
    cur = db.supplies.find({"from_supply": {"$in": list(sids)}},
                           {"items": 1, "status": 1, "base": 1, "from_supply": 1, "at": 1,
                            "tasks": 1, "total_qty": 1})
    out: dict = {}
    for r in await cur.to_list(length=200):
        r["supply_id"] = r.pop("_id")
        out.setdefault(r.get("from_supply") or "", []).append(r)
    return out


async def supply_buy_set(sid: str, product_id: str, doc: dict | None) -> bool:
    """Записать закупку позиции на доп. складе. doc=None — стереть запись.

    Живёт в самой заявке, а не отдельной книгой: докупали именно по этому
    недобору, и в отрыве от него цена ни о чём не говорит."""
    db = _db_or_none()
    if db is None or not sid or not product_id: return False
    upd = ({"$unset": {f"buys.{product_id}": ""}} if doc is None
           else {"$set": {f"buys.{product_id}": doc}})
    r = await db.supplies.update_one({"_id": sid}, upd)
    return bool(r.matched_count)


async def supply_bump(sid: str, product_id: str, by: int) -> dict | None:
    """Отметить, что одна бутылка позиции забрана.

    Считаем прямо в документе поставки: у водителя на экране должно быть
    «7 из 12», а собирать это из реестра кодов на каждый скан — лишний проход
    по всей коллекции ради одного числа."""
    db = _db_or_none()
    if db is None: return None
    from pymongo import ReturnDocument
    return await db.supplies.find_one_and_update(
        {"_id": sid, "items.id": product_id},
        {"$inc": {"items.$.scanned": 1}, "$set": {"last_by": by}},
        return_document=ReturnDocument.AFTER)


# ── Приёмка: задача района и принятые по ней бутылки ────────────────────────
# Поставка приходит одна на все районы, а забирают её по частям: у каждого
# района свой водитель и своя машина. Поэтому единица работы — не поставка, а
# пара «поставка × район»: её берут, по ней сканируют и её закрывают.
#
# Захват атомарный по той же причине, что и заказ: карточка висит у всех
# водителей района, и тянутся к ней сразу двое. Обычный update молча пропустил
# бы обоих, и в магазин поехали бы две машины за одним товаром.
async def supply_task_claim(sid: str, district: str, driver: str,
                            driver_id: int, now, staff: bool = False) -> tuple:
    """staff — район взял на себя старший из STAR («Принимаю сам»), а не
    водитель: по этому флагу «без сканирования» потом отпускает район
    водителям (supply_routes.held_by_staff), по имени не угадываем."""
    db = _db_or_none()
    if db is None: return False, None
    from pymongo import ReturnDocument
    doc = await db.supplies.find_one_and_update(
        {"_id": sid, "status": "open",
         f"tasks.{district}.driver": "", f"tasks.{district}.done_at": None,
         f"tasks.{district}.cancelled_at": None},
        {"$set": {f"tasks.{district}.driver": driver,
                  f"tasks.{district}.driver_id": driver_id,
                  f"tasks.{district}.claimed_at": now,
                  **({f"tasks.{district}.staff": True} if staff else {})},
         **({} if staff else {"$unset": {f"tasks.{district}.staff": ""}})},
        return_document=ReturnDocument.AFTER)
    if doc:
        return True, (doc.get("tasks") or {}).get(district)
    cur = await db.supplies.find_one({"_id": sid}, {"tasks": 1})
    return False, ((cur or {}).get("tasks") or {}).get(district)


async def supply_task_release(sid: str, district: str, driver: str = None,
                              untouched: bool = False) -> bool:
    """Отпустить задачу. driver задан — отпускает сам водитель и только свою.
    untouched — только пока по ней ничего не принято: условие в самом запросе,
    чтобы первая бутылка и «вернуть» не прошли одновременно."""
    db = _db_or_none()
    if db is None: return False
    q = {"_id": sid, f"tasks.{district}.done_at": None}
    if driver is not None:
        q[f"tasks.{district}.driver"] = driver
    if untouched:
        q[f"tasks.{district}.noscan_at"] = None
        q[f"tasks.{district}.scanned"] = {"$in": [0, None]}
    # флаг старшего снимаем $unset: $set False на задаче без флага считался бы
    # правкой, и «снять с водителя» с ничейного района отвечал бы «снято»
    r = await db.supplies.update_one(q, {"$set": {
        f"tasks.{district}.driver": "", f"tasks.{district}.driver_id": 0,
        f"tasks.{district}.claimed_at": None}, "$unset": {f"tasks.{district}.staff": ""}})
    return r.modified_count > 0


async def supply_take(sid: str, district: str, product_id: str, room, now, qty=1,
                      found_room=None, refund_is=None):
    """Принять один код по строке задачи: бутылку (1) или полкоробки пива (0.5).
    None — строка уже добрана. room = план − qty: принимаем, пока принятое не
    больше room, чтобы коробка не перелезла через план.

    found_room задан — это бутылка недовоза закрытого района, которую нашли
    (владелец, 11 дек 2026): она же идёт в счёт найденного по позиции
    (tasks.<район>.found), и принимаем, пока найденное не больше found_room =
    недовоз − qty, — тем же запросом, чтобы две руки не внесли одну и ту же
    недостающую бутылку дважды. refund_is — за сколько единиц позиции магазин
    вернул деньги (tasks.<район>.refund) по тому, что видел зовущий: вырос
    возврат за это время — скан не проходит, недовоза под бутылку уже нет.

    Условие «принято меньше подтверждённого» стоит в самом запросе, а не в
    коде над ним: между «посмотрел» и «прибавил» помещается ещё один скан, и
    тогда по строке из 23 бутылок приедет 24-я. Лишняя бутылка в остатке
    страшнее отказа: её потом не отличить от настоящей."""
    db = _db_or_none()
    if db is None: return None
    from pymongo import ReturnDocument
    # Поставка со статусом done тоже принимает код: район, закрытый с
    # разрешения старшего без сканирования остатка (unscanned_at), досканируют
    # с полки уже после закрытия — ту ли задачу трогают, проверяет task_scan.
    flt = {"_id": sid, "status": {"$in": ["open", "done"]},
           "items": {"$elemMatch": {"id": product_id, f"got.{district}": {"$lte": room}}}}
    inc = {f"items.$.got.{district}": qty, "items.$.scanned": 1,
           f"tasks.{district}.scanned": 1,
           # Версия задачи района: растёт с каждым сканом и «убрать».
           # По ней приложение отличает свежий ответ от запоздавшего.
           f"tasks.{district}.rev": 1}
    if found_room is not None:
        k = f"tasks.{district}.found.{product_id}"
        усл = [{"$or": [{k: {"$exists": False}}, {k: {"$lte": found_room}}]}]
        if refund_is is not None:
            kr = f"tasks.{district}.refund.{product_id}"
            усл.append({"$or": [{kr: {"$exists": False}}, {kr: {"$lte": refund_is}}]})
        flt["$and"] = усл
        inc[k] = qty
    return await db.supplies.find_one_and_update(
        flt, {"$inc": inc, "$set": {f"tasks.{district}.last_at": now}},
        return_document=ReturnDocument.AFTER)


async def supply_untake(sid: str, district: str, product_id: str, qty=1,
                        found: bool = False) -> bool:
    """Снять один код — водитель отменил последний скан (бутылку или полкоробки пива).
    found — это была найденная бутылка недовоза закрытого района: снимается и
    из найденного по позиции (tasks.<район>.found), недовоз снова открыт."""
    db = _db_or_none()
    if db is None: return False
    flt = {"_id": sid, "items": {"$elemMatch": {"id": product_id,
                                                f"got.{district}": {"$gte": qty}}}}
    inc = {f"items.$.got.{district}": -qty, "items.$.scanned": -1,
           f"tasks.{district}.scanned": -1, f"tasks.{district}.undo": 1,
           f"tasks.{district}.rev": 1}
    if found:
        k = f"tasks.{district}.found.{product_id}"
        flt[k] = {"$gte": qty}
        inc[k] = -qty
    r = await db.supplies.update_one(flt, {"$inc": inc})
    return r.modified_count > 0


async def supply_line_set(sid: str, district: str, product_id: str, qty,
                          name: str, now) -> dict | None:
    """Поправить строку задачи района: сколько этого товара везти в район.

    Разрешено ровно до того, как район начали принимать: замок стоит в самом
    запросе — started_at, noscan_at и done_at должны быть пусты. Первый скан
    водителя ставит started_at тем же атомарным условием, поэтому правка и
    первая бутылка не проходят одновременно: кто-то один из них проигрывает.
    Каждая правка поднимает erev района — по нему водитель узнаёт, что
    задача изменилась. None — замок или поставки нет."""
    db = _db_or_none()
    if db is None: return None
    # Черновик тоже правится: это заявка, которую ещё не отправили водителям,
    # и поправить её до отправки — самое время.
    # wait — свободная заявка Барракуде до ответа магазина: состав ещё правится.
    guard = {"_id": sid, "status": {"$in": ["open", "draft", "wait"]},
             f"tasks.{district}.started_at": None,
             f"tasks.{district}.noscan_at": None,
             f"tasks.{district}.done_at": None}
    qty = max(0, _qn(qty or 0))            # у пива на базе — до полкоробки
    # got.{district} = 0 ставим явно: приём считает «got < need» прямо в
    # запросе, а сравнение с отсутствующим полем в Mongo не совпадает никогда —
    # строка без ключа была бы «полной» с первой же бутылки. До первого скана
    # (а замок в guard это и гарантирует) там нечего затирать.
    # Сначала ключ, потом количество — двумя запросами, каждый под тем же
    # замком: если между ними район успели начать, второй не пройдёт, а лишний
    # got=0 у строки без количества ничего не значит.
    await db.supplies.update_one(
        {**guard, "items": {"$elemMatch": {"id": product_id,
                                           f"got.{district}": {"$exists": False}}}},
        {"$set": {f"items.$.got.{district}": 0}})
    r = await db.supplies.update_one(
        {**guard, "items.id": product_id},
        {"$set": {f"items.$.by_district.{district}": qty, "updated_at": now},
         "$inc": {f"tasks.{district}.erev": 1}})
    if r.matched_count == 0:
        if qty <= 0:
            # Убирать нечего: строки нет. Но замок проверить надо честно.
            return await db.supplies.find_one(guard)
        r = await db.supplies.update_one(
            guard,
            {"$push": {"items": {"id": product_id, "name": name or product_id,
                                 "asked": 0, "qty": qty, "scanned": 0,
                                 "by_district": {district: qty}, "got": {district: 0}}},
             "$set": {"updated_at": now},
             "$inc": {f"tasks.{district}.erev": 1}})
        if r.matched_count == 0:
            return None
    # Производные числа — заново: у позиции сумма по районам, у района сумма
    # по позициям, у поставки общий итог.
    doc = await db.supplies.find_one({"_id": sid})
    if not doc:
        return None
    items = doc.get("items") or []
    # До полкоробки, не int: у пива в заявке на базу 2,5 коробки резались до 2,
    # а 0,5 — до нуля в итогах позиции, района и заявки (найдено 8 ноя 2026).
    for it in items:
        it["qty"] = _qn(sum(float(v or 0) for v in (it.get("by_district") or {}).values()))
    tq = _qn(sum(float((it.get("by_district") or {}).get(district) or 0) for it in items))
    tp = sum(1 for it in items if float((it.get("by_district") or {}).get(district) or 0) > 0)
    total = _qn(sum(float(it.get("qty") or 0) for it in items))
    await db.supplies.update_one({"_id": sid}, {"$set": {
        "items": items, f"tasks.{district}.qty": tq, f"tasks.{district}.positions": tp,
        "total_qty": total}})
    doc["items"] = items
    doc["tasks"][district]["qty"] = tq
    doc["tasks"][district]["positions"] = tp
    doc["total_qty"] = total
    return doc


async def supply_task_start(sid: str, district: str, now) -> None:
    """Отметить начало приёмки — только первый раз.

    Время начала и время конца дают окно, в которое всё происходило. По нему
    видно и честную разгрузку на сорок минут, и «приём» за полторы минуты."""
    db = _db_or_none()
    if db is None: return
    await db.supplies.update_one(
        {"_id": sid, f"tasks.{district}.started_at": None},
        {"$set": {f"tasks.{district}.started_at": now}})


async def supply_noscan_photo_set(sid: str, district: str, photo: bytes, thumb: str = "") -> None:
    """Снимок чека базы при приёмке без сканирования (30 сен 2026). Байтами
    рядом с задачей, как чек расхода; на задаче — только флажок."""
    db = _db_or_none()
    if db is None or not photo: return
    from bson.binary import Binary
    await db.supply_photos.replace_one(
        {"_id": f"{sid}:{district}"},
        {"_id": f"{sid}:{district}", "img": Binary(photo), "thumb": thumb,
         "at": datetime.now(timezone.utc)}, upsert=True)
    await db.supplies.update_one({"_id": sid}, {"$set": {f"tasks.{district}.noscan_photo": True}})


async def supply_noscan_photo(sid: str, district: str) -> bytes:
    db = _db_or_none()
    if db is None: return b""
    doc = await db.supply_photos.find_one({"_id": f"{sid}:{district}"}) or {}
    return bytes(doc.get("img") or b"")


async def supply_task_noscan(sid: str, district: str, who: str, now) -> dict | None:
    """Товар забрали, коды не читали. Задача остаётся открытой.

    Это не закрытие, а долг: бутылки стоят на полке, а в реестре их нет. Пока
    их не отсканируют, у задачи нет done_at, у поставки — статуса done, и
    человек в приложении видит её как незаконченную. Второй раз отметить
    нельзя — первая отметка и есть та, с которой считается срок."""
    db = _db_or_none()
    if db is None: return None
    from pymongo import ReturnDocument
    return await db.supplies.find_one_and_update(
        {"_id": sid, "status": "open",
         f"tasks.{district}.done_at": None, f"tasks.{district}.noscan_at": None},
        {"$set": {f"tasks.{district}.noscan_at": now,
                  f"tasks.{district}.noscan_by": who}},
        return_document=ReturnDocument.AFTER)


async def supply_task_na(sid: str, district: str, product_id: str, qty) -> bool:
    """«Нет в наличии» по позиции района: сколько единиц снято (0 — отметку
    убрать). Только пока район открыт — условие в самом запросе."""
    db = _db_or_none()
    if db is None: return False
    k = f"tasks.{district}"
    q = {"_id": sid, "status": "open", f"{k}.done_at": None, f"{k}.cancelled_at": None}
    upd = ({"$set": {f"{k}.na.{product_id}": qty}} if qty
           else {"$unset": {f"{k}.na.{product_id}": ""}})
    r = await db.supplies.update_one(q, upd)
    return r.matched_count > 0


async def base_price_set(key: str, base: str, product_id: str, price: float, name: str,
                         now, who: str, sid: str) -> None:
    """Цена позиции на конкретной другой базе — последняя, по которой брали.
    Нулевая цена стирает запись."""
    db = _db_or_none()
    if db is None or not key or not product_id: return
    _id = f"{key}:{product_id}"
    if not price or price <= 0:
        await db.base_prices.delete_one({"_id": _id}); return
    await db.base_prices.update_one({"_id": _id}, {"$set": {
        "base_key": key, "base": base, "item": product_id, "name": name,
        "price": float(price), "at": now, "by": str(who or "")[:60], "supply_id": sid}},
        upsert=True)


async def base_price_rekey(old_key: str, new_key: str, base: str, sid: str) -> int:
    """Базу назвали по факту — цены, записанные этой заявкой при старом имени,
    переезжают под новое. Ключ сидит в _id, поэтому запись удаляется и
    кладётся заново; чужие записи под старым именем не трогаем."""
    db = _db_or_none()
    if db is None or not old_key or not new_key or old_key == new_key: return 0
    n = 0
    async for p in db.base_prices.find({"base_key": old_key, "supply_id": sid}):
        await db.base_prices.delete_one({"_id": p["_id"]})
        p.update(_id=f"{new_key}:{p.get('item')}", base_key=new_key, base=base)
        await db.base_prices.replace_one({"_id": p["_id"]}, p, upsert=True)
        n += 1
    return n


async def base_prices(key: str = "") -> list:
    """Цены других баз: одной (key) или всех."""
    db = _db_or_none()
    if db is None: return []
    cur = db.base_prices.find({"base_key": key} if key else {}, {"_id": 0})
    return await cur.to_list(length=2000)


async def supply_short_set(sid: str, district: str, rec: dict) -> bool:
    """Отчёт о недовозе по району. Один живой на район: пока прошлый ждёт
    решения, второй не ложится — условие в самом фильтре."""
    db = _db_or_none()
    if db is None: return False
    k = f"tasks.{district}"
    r = await db.supplies.update_one(
        {"_id": sid, f"{k}.done_at": None, f"{k}.cancelled_at": None,
         f"{k}.short.status": {"$ne": "pending"}},
        {"$set": {f"{k}.short": rec}})
    return r.modified_count > 0


async def supply_short_decide(sid: str, district: str, status: str, who: str,
                              now, miss: dict | None) -> bool:
    """Решение старшего по отчёту. Подтверждение переносит недовоз в miss."""
    db = _db_or_none()
    if db is None: return False
    k = f"tasks.{district}"
    upd = {f"{k}.short.status": status, f"{k}.short.decided_at": now,
           f"{k}.short.decided_by": str(who or "")[:60]}
    if miss is not None:
        upd[f"{k}.miss"] = miss
    r = await db.supplies.update_one(
        {"_id": sid, f"{k}.short.status": "pending"}, {"$set": upd})
    return r.modified_count > 0


# ── завершить приёмку без сканирования остатка (владелец, 4 ноя 2026) ────────
# Водитель просит закрыть район, не отсканировав часть позиций; разрешает или
# запрещает старший. Просьба — tasks.<район>.fin_req {status pending|ok|no|void,
# lines, note, by, at, decided_by, decided_at}; разрешение закрывает район и
# записывает остаток: unscanned {позиция: единиц}, unscanned_at, unscanned_by
# (кто просил), unscanned_ok_by (кто разрешил). Пока остаток не досканирован,
# район числится в unscanned_open поставки — по нему склад держит товар на
# полке и «Внести / удалить товар» показывает его как неотсканированный.
async def supply_fin_set(sid: str, district: str, rec: dict) -> bool:
    """Просьба завершить без сканирования. Одна живая на район: пока прошлая
    ждёт решения, вторая не ложится — условие в самом фильтре."""
    db = _db_or_none()
    if db is None: return False
    k = f"tasks.{district}"
    r = await db.supplies.update_one(
        {"_id": sid, "status": "open", f"{k}.done_at": None, f"{k}.cancelled_at": None,
         f"{k}.fin_req.status": {"$ne": "pending"}},
        {"$set": {f"{k}.fin_req": rec}})
    return r.modified_count > 0


async def supply_fin_decide(sid: str, district: str, status: str, who: str, now,
                            unscanned: dict | None = None, asked_by: str = "") -> bool:
    """Решение по просьбе: ok, no или void (район закрыли обычным путём, пока
    просьба ждала). ok записывает остаток без кодов и ставит район в
    unscanned_open; переход — только из pending, атомарно."""
    db = _db_or_none()
    if db is None: return False
    k = f"tasks.{district}"
    upd = {f"{k}.fin_req.status": status, f"{k}.fin_req.decided_at": now,
           f"{k}.fin_req.decided_by": str(who or "")[:60]}
    extra = {}
    if status == "ok":
        upd.update({f"{k}.unscanned": dict(unscanned or {}), f"{k}.unscanned_at": now,
                    f"{k}.unscanned_by": str(asked_by or "")[:60],
                    f"{k}.unscanned_ok_by": str(who or "")[:60]})
        if unscanned:
            extra["$addToSet"] = {"unscanned_open": district}
    r = await db.supplies.update_one(
        {"_id": sid, f"{k}.fin_req.status": "pending"}, {"$set": upd, **extra})
    return r.modified_count > 0


async def supply_unscanned_clear(sid: str, district: str, now) -> bool:
    """Остаток района досканирован до последней бутылки — район больше не
    держит поставку в списке незавершённого приёма."""
    db = _db_or_none()
    if db is None: return False
    r = await db.supplies.update_one(
        {"_id": sid, "unscanned_open": district},
        {"$pull": {"unscanned_open": district},
         "$set": {f"tasks.{district}.unscanned_done_at": now}})
    return r.modified_count > 0


async def supply_unscanned_short(sid: str, district: str, miss: dict, gaps: list,
                                 unscanned: dict, short: dict, rec: dict) -> bool:
    """Остаток закрытого района, которого на полке нет: магазин не дал
    (владелец, 14 ноя 2026: Hennessy VSOP, B3 — водитель написал «нету на
    баракуда» в просьбе завершить без сканирования, район закрыли с остатком,
    и бутылка, которой нет, горела «QR код не внесён»). Недовоз ложится в miss
    (сканировать его больше не просят), в gaps (недобор для магазина) и в
    short (карточка района: «Недовоз подтверждён»); unscanned — что ещё лежит
    без кодов. Только пока район числится в unscanned_open."""
    db = _db_or_none()
    if db is None: return False
    k = f"tasks.{district}"
    r = await db.supplies.update_one(
        {"_id": sid, "unscanned_open": district, f"{k}.done_at": {"$ne": None}},
        {"$set": {f"{k}.miss": miss, f"{k}.gaps": gaps, f"{k}.unscanned": unscanned,
                  f"{k}.short": short},
         "$push": {f"{k}.unscanned_short": rec}})
    return r.modified_count > 0


async def supply_unscanned_reopen(sid: str, district: str) -> bool:
    """Скан остатка отменили — район снова держит поставку в незавершённом
    приёме. Только для района, закрытого с остатком без кодов."""
    db = _db_or_none()
    if db is None: return False
    r = await db.supplies.update_one(
        {"_id": sid, f"tasks.{district}.unscanned_at": {"$ne": None}},
        {"$addToSet": {"unscanned_open": district},
         "$unset": {f"tasks.{district}.unscanned_done_at": ""}})
    return r.matched_count > 0


async def supplies_unscanned(limit: int = 20) -> list:
    """Поставки, где у какого-то района остаток закрыт без сканирования и ещё
    не досканирован, — любого статуса: сама поставка обычно уже done."""
    db = _db_or_none()
    if db is None: return []
    cur = db.supplies.find({"unscanned_open.0": {"$exists": True}}).sort("at", -1).limit(limit)
    return await cur.to_list(length=limit)


async def supply_short_refund(sid: str, district: str, product_id: str, qty,
                              found_was, refund_was) -> bool:
    """Недовоз позиции закрытого района закрыт без бутылки: магазин вернул
    деньги (владелец, 11 дек 2026) — qty единиц ложатся в
    tasks.<район>.refund. found_was и refund_was — сколько найдено и сколько
    уже закрыто возвратом по тому, что видел зовущий: условие «не выросло»
    стоит в самом запросе, чтобы найденная бутылка и возврат вместе не
    перелезли через недовоз."""
    db = _db_or_none()
    if db is None: return False
    t = f"tasks.{district}"
    kf, kr = f"{t}.found.{product_id}", f"{t}.refund.{product_id}"
    r = await db.supplies.update_one(
        {"_id": sid, f"{t}.done_at": {"$ne": None},
         "$and": [{"$or": [{kf: {"$exists": False}}, {kf: {"$lte": found_was}}]},
                  {"$or": [{kr: {"$exists": False}}, {kr: {"$lte": refund_was}}]}]},
        {"$inc": {kr: qty, f"{t}.rev": 1}})
    return r.modified_count > 0


async def supply_short_refund_undo(sid: str, district: str, product_id: str, qty) -> bool:
    """Возврат денег по позиции отменён: qty единиц снимаются из
    tasks.<район>.refund — недовоз снова открыт."""
    db = _db_or_none()
    if db is None: return False
    t = f"tasks.{district}"
    kr = f"{t}.refund.{product_id}"
    r = await db.supplies.update_one(
        {"_id": sid, kr: {"$gte": qty}},
        {"$inc": {kr: -qty, f"{t}.rev": 1}})
    return r.modified_count > 0


async def supplies_short_closed(day_from: str, districts: list, limit: int = 300) -> list:
    """Поставки с дня day_from, где какой-то район закрыли с недобором
    (tasks.<район>.gaps), кроме отменённых, — самые старые первыми. Что из
    недобора уже нашли и внесли, разбирает supply_routes.short_open_tasks."""
    db = _db_or_none()
    if db is None or not districts: return []
    cur = db.supplies.find(
        {"day": {"$gte": str(day_from or "")}, "status": {"$ne": "cancelled"},
         "$or": [{f"tasks.{d}.gaps.0": {"$exists": True}} for d in districts]},
        {"items": 1, "tasks": 1, "kind": 1, "base": 1, "free_order": 1,
         "day": 1, "at": 1, "status": 1}).sort("at", 1).limit(limit)
    return await cur.to_list(length=limit)


async def supply_task_finish(sid: str, district: str, gaps: list,
                             note: str, now) -> dict | None:
    """Закрыть задачу района. Возвращает поставку целиком."""
    db = _db_or_none()
    if db is None: return None
    from pymongo import ReturnDocument
    doc = await db.supplies.find_one_and_update(
        {"_id": sid, f"tasks.{district}.done_at": None, f"tasks.{district}.cancelled_at": None},
        {"$set": {f"tasks.{district}.done_at": now,
                  f"tasks.{district}.gaps": gaps,
                  f"tasks.{district}.note": note}},
        return_document=ReturnDocument.AFTER)
    if not doc:
        return None
    # Поставка закрыта, когда закрыт последний район: пока хоть один в работе,
    # она остаётся открытой и видна водителям. Отменённый район — закрыт.
    if all((t or {}).get("done_at") or (t or {}).get("cancelled_at")
           for t in (doc.get("tasks") or {}).values()):
        await db.supplies.update_one({"_id": sid},
                                     {"$set": {"status": "done", "done_at": now}})
        doc["status"] = "done"
    return doc


async def supply_task_hold(sid: str, district: str, who: str, kind: str,
                           tg: int, now, until, closed_ok: bool = False) -> tuple:
    """Занять приёмку района под сканирование: (заняли ли, кем занято).

    Двое у одной задачи — это не удвоенная скорость, а накладки: старший
    вносит коды с полки, водитель в это же время досканирует ту же заявку
    из машины. Живой замок другого человека не перебивается, свой —
    продлевается. Срок короткий, продлевает его каждый скан и пульс экрана:
    ушёл с камеры или пропала связь — замок отпадает сам."""
    db = _db_or_none()
    if db is None: return True, None
    cur = await db.supplies.find_one({"_id": sid}, {f"tasks.{district}": 1})
    task = ((cur or {}).get("tasks") or {}).get(district) or {}
    hold = task.get("hold") or {}
    live = bool(hold) and _dt_aware(hold.get("until")) is not None \
        and _dt_aware(hold.get("until")) >= now
    if live and hold.get("who") != who:
        return False, hold
    at = hold.get("at") if (live and hold.get("who") == who) else now
    # Закрытый район занять нельзя — кроме закрытого без сканирования остатка
    # (unscanned_at): его досканируют с полки после закрытия. closed_ok —
    # район закрыт с недовозом, и старший вносит найденную бутылку: что
    # недовоз ещё открыт, проверил тот, кто зовёт (supply_routes).
    может = [{f"tasks.{district}.done_at": None},
             {f"tasks.{district}.unscanned_at": {"$ne": None}}]
    if closed_ok:
        может.append({f"tasks.{district}.gaps.0": {"$exists": True}})
    r = await db.supplies.update_one(
        {"_id": sid, "status": {"$in": ["open", "done"]},
         "$and": [{"$or": может},
                  {"$or": [{f"tasks.{district}.hold": None},
                           {f"tasks.{district}.hold.until": {"$lt": now}},
                           {f"tasks.{district}.hold.who": who}]}]},
        {"$set": {f"tasks.{district}.hold": {"who": who, "kind": kind, "tg": int(tg or 0),
                                              "at": at, "until": until}}})
    if r.matched_count == 0:
        cur = await db.supplies.find_one({"_id": sid}, {f"tasks.{district}.hold": 1})
        return False, (((cur or {}).get("tasks") or {}).get(district) or {}).get("hold")
    return True, {"who": who, "kind": kind, "at": at, "until": until}


async def supply_task_unhold(sid: str, district: str, who: str) -> bool:
    """Отпустить приёмку — только свой замок."""
    db = _db_or_none()
    if db is None: return True
    r = await db.supplies.update_one({"_id": sid, f"tasks.{district}.hold.who": who},
                                     {"$unset": {f"tasks.{district}.hold": ""}})
    return r.modified_count > 0


def _dt_aware(v):
    """Дата из базы бывает без пояса — сравнивать её с now() нельзя."""
    if not isinstance(v, datetime): return None
    return v if v.tzinfo else v.replace(tzinfo=timezone.utc)


async def supply_task_flag(sid: str, district: str, flag: dict) -> None:
    """Пометка о странном на приёмке. Не блокирует — показывает старшему."""
    db = _db_or_none()
    if db is None: return
    await db.supplies.update_one({"_id": sid},
                                 {"$push": {f"tasks.{district}.flags": flag}})


async def supplies_with_open_tasks(limit: int = 10) -> list:
    """Поставки, в которых есть незакрытые задачи — то, что видит водитель."""
    db = _db_or_none()
    if db is None: return []
    cur = db.supplies.find({"status": "open"}).sort("at", -1).limit(limit)
    return await cur.to_list(length=limit)


async def supplies_free_waiting(limit: int = 12) -> list:
    """Свободные заявки Барракуде, ещё без ответа магазина (status wait):
    заявка по норме вычитает их как уже попрошенное (supply_routes.pending_qty)."""
    db = _db_or_none()
    if db is None: return []
    cur = db.supplies.find({"status": "wait", "free_order": True}).sort("at", -1).limit(limit)
    return await cur.to_list(length=limit)


async def supplies_since(day_from: str, limit: int = 80) -> list:
    """Поставки с учётного дня и позже, любого статуса, с задачами и составом —
    история приёмок водителя: закрытая задача не исчезает, в неё заходят
    посмотреть, что и сколько принимали."""
    db = _db_or_none()
    if db is None: return []
    cur = db.supplies.find({"day": {"$gte": day_from}},
                           {"items": 1, "tasks": 1, "kind": 1, "base": 1, "day": 1,
                            "at": 1, "status": 1, "buys": 1}).sort("at", -1).limit(limit)
    return await cur.to_list(length=limit)


# Код несёт количество: бутылка — 1, код пива — 0.5. QR клеится на коробку, а
# не на банку, и на каждой коробке два кода (владелец, 16–17 сен 2026: «мы
# вообще не считаем в банках… только ящики», «каждое сканирование пива это шаг
# +0.5»); сколько несёт код, решает stock_routes.code_qty. Поэтому все
# счётчики реестра складывают qty, а не считают документы; у старых записей
# без поля — единица.
QR_QTY = {"$ifNull": ["$qty", 1]}


def _qn(v):
    """Количество единиц: целое целым, половина половиной."""
    try:
        v = round(float(v or 0) * 2) / 2
    except (TypeError, ValueError):
        return 0
    return int(v) if v == int(v) else v


def _dt_utc(v):
    """Момент из базы — со знаком пояса: дата монги (бывает без пояса, это UTC)
    или строка ISO. Не разобрать — None."""
    if isinstance(v, str):
        try:
            v = datetime.fromisoformat(v.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    if not isinstance(v, datetime):
        return None
    return v if v.tzinfo else v.replace(tzinfo=timezone.utc)


# Код, который ни разу не убирали из реестра и не вносили заново: у него одна
# жизнь, и вся она — в его записи. Приход таких кодов счётчики ниже складывают
# прямо по реестру. У остальных за плечами удаления и возвраты, и каждое
# двигало склад — их считает qr_lives (stock_routes._life_book).
QR_CALM = {"status": {"$ne": "deleted"}, "re_at": {"$exists": False},
           "reused": {"$exists": False}}


async def intake_since(district: str, since, until=None) -> dict:
    """Сколько единиц принято на район после указанного момента: позиция →
    единиц (коды складываются по qty: бутылка 1, код пива 0.5). Только коды,
    которые с тех пор не убирали и не вносили заново (QR_CALM).

    Нужно заявке: пересчёт был вчера, ночью пришла поставка, и без этого
    программа завтра закажет то, что уже стоит на полке. until — не позже
    этого момента: склад на начало прошедшей смены."""
    db = _db_or_none()
    if db is None or not since: return {}
    # По району ПРИХОДА (origin), а не по нынешнему: код, уехавший сканом в
    # другой район, уже учтён переездом, и считать его приходом там второй
    # раз нельзя. У старых кодов origin нет — там берём district.
    # intake_extra — вторая половина коробки у кодов пива, принятых до 17 сен
    # 2026: приёмка тогда закрывалась одним кодом на коробку (qty 1). Код стал
    # полкоробки, а коробка на складе осталась — её держит это поле, пока
    # район не пересчитают (код старше пересчёта сюда уже не попадает).
    cur = db.qr_codes.aggregate([
        {"$match": {"src": "intake", "at": {"$gt": since, **({"$lte": until} if until else {})},
                    "$or": [{"origin": district}, {"origin": {"$exists": False}, "district": district}],
                    **QR_CALM}},
        {"$group": {"_id": "$product_id",
                    "n": {"$sum": {"$add": [QR_QTY, {"$ifNull": ["$intake_extra", 0]}]}}}},
    ])
    return {d["_id"]: _qn(d["n"]) for d in await cur.to_list(length=500) if d["_id"]}


async def supply_codes_until(sid: str, district: str, until) -> dict:
    """{позиция: единиц} — сколько по поставке отсканировали в район к моменту
    until: сколько её было «got» тогда. Нужно складу на прошедший момент, когда
    задачу приняли без сканирования и досканировали позже. Отменённый скан
    стирает код целиком, поэтому здесь его и нет."""
    db = _db_or_none()
    if db is None or not sid: return {}
    cur = db.qr_codes.aggregate([
        {"$match": {"supply_id": sid, "src": {"$in": ["intake", "cover"]}, "at": {"$lte": until},
                    "$or": [{"origin": district}, {"origin": {"$exists": False}, "district": district}]}},
        {"$group": {"_id": "$product_id", "n": {"$sum": QR_QTY}}},
    ])
    return {d["_id"]: _qn(d["n"]) for d in await cur.to_list(length=500) if d["_id"]}


# ── Списания: бой, брак, просрочка, потеря ─────────────────────────────────
# Списание — это признание, что товар исчез не через кассу. Пока такого места
# не было, исчезнувшее превращалось в «пересчёт наврал», и заявка каждый раз
# заказывала то, чего уже нет. Поэтому у списания три обязательных свойства:
# кто, что именно и фотография. Без фотографии запись не принимается — не из
# недоверия, а потому что иначе списание становится способом закрыть недостачу.
WRITEOFF_KINDS = ("бой", "брак", "просрочка", "потеря")


async def writeoff_add(doc: dict, photo: bytes = b"") -> str:
    """Записать списание. Фото кладём отдельно: список читают часто, а
    картинки в тех же документах тянули бы по мегабайту на каждое открытие."""
    db = _db_or_none()
    if db is None: return ""
    import uuid
    wid = uuid.uuid4().hex[:12]
    # Списание не вычитается со склада, пока владелец его не согласовал: до
    # решения это заявление водителя, а не факт. Записи, сделанные до того,
    # как согласование появилось, поля не имеют вовсе — они были учтены сразу,
    # и отменять их задним числом нечестно.
    doc = {**doc, "_id": wid, "state": doc.get("state") or "pending"}
    await db.writeoffs.insert_one(doc)
    if photo:
        from bson.binary import Binary
        await db.writeoff_photos.insert_one(
            {"_id": wid, "img": Binary(photo), "at": doc.get("at")})
    return wid


# Что считается вычтенным со склада: согласованное и всё старое, у которого
# поля state нет вовсе. Отклонённое и ждущее решения на остаток не влияют —
# бутылка либо ещё стоит на полке, либо это недостача, а не бой.
WRITEOFF_COUNTED = {"state": {"$nin": ["pending", "no"]}}


# «Списывать нечего» — тоже запись, а не пустой экран.
#
# Пустой список отвечает сразу на два вопроса и ни на один честно: то ли за
# день ничего не разбили, то ли забыли записать. Отметка отвечает на первый,
# и у неё есть автор и время: сказать «ничего не было» — это утверждение,
# и оно должно быть чьим-то.
async def writeoff_none_set(day: str, by: int, by_name: str) -> None:
    db = _db_or_none()
    if db is None or not day: return
    await db.writeoff_none.update_one(
        {"_id": day},
        {"$set": {"by": int(by or 0), "by_name": str(by_name or "")[:60],
                  "at": datetime.now(timezone.utc).isoformat()}}, upsert=True)


async def writeoff_none_clear(day: str) -> None:
    db = _db_or_none()
    if db is None or not day: return
    await db.writeoff_none.delete_one({"_id": day})


async def writeoff_by_cid(cid: str) -> dict | None:
    """Запись по ключу окна списания — защита от двойной отправки."""
    db = _db_or_none()
    if db is None or not cid: return None
    return await db.writeoffs.find_one({"cid": cid}, {"img": 0})


async def writeoff_none_get(day: str) -> dict | None:
    db = _db_or_none()
    if db is None or not day: return None
    d = await db.writeoff_none.find_one({"_id": day})
    if d: d["day"] = d.pop("_id")
    return d


async def writeoff_del(wid: str) -> bool:
    """Убрать запись списания вместе с её снимком.

    Нужна ровно в одном месте: когда бутылку успели списать между чтением кода
    и записью. Оставлять такую запись нельзя — она вычтет со склада вторую
    такую же бутылку, которой нет."""
    db = _db_or_none()
    if db is None or not wid: return False
    await db.writeoff_photos.delete_one({"_id": wid})
    r = await db.writeoffs.delete_one({"_id": wid})
    return r.deleted_count > 0


async def writeoff_cancel_drop(order_id: str) -> tuple:
    """Заказ, отменённый после «На месте», вернули в доставку: вопрос «вернулись
    ли бутылки» снимается — нерешённые записи стираем. (стёрто, осталось решённых)."""
    db = _db_or_none()
    if db is None or not order_id: return (0, 0)
    q = {"src": "cancel", "order_id": order_id}
    r = await db.writeoffs.delete_many({**q, "state": "pending"})
    left = await db.writeoffs.count_documents({**q, "state": {"$ne": "pending"}})
    return (int(r.deleted_count), int(left))


async def writeoff_get(wid: str) -> dict | None:
    db = _db_or_none()
    if db is None or not wid: return None
    return await db.writeoffs.find_one({"_id": wid}, {"img": 0})


async def writeoff_decide(wid: str, ok: bool, by: int, by_name: str = "",
                          note: str = "") -> dict | None:
    """Согласовать списание или отклонить — ровно один раз.

    Решение принимают в двух местах сразу: кнопкой в мини-аппе и кнопкой в
    боте под фотографией. Плюс телеграм переспрашивает нажатие при плохой
    связи. Поэтому переход разрешён только из «ждёт»: второе нажатие ничего не
    меняет и возвращает пусто, а не переписывает уже принятое решение."""
    db = _db_or_none()
    if db is None or not wid: return None
    from pymongo import ReturnDocument
    doc = await db.writeoffs.find_one_and_update(
        {"_id": wid, "state": "pending"},
        {"$set": {"state": "ok" if ok else "no",
                  "decided_at": datetime.now(timezone.utc),
                  "decided_by": int(by or 0),
                  "decided_by_name": str(by_name or "")[:60],
                  "decided_note": str(note or "")[:200]}},
        projection={"img": 0}, return_document=ReturnDocument.AFTER)
    # Списание сканом от водителя: бутылка известна по коду, но до решения она
    # остаётся в остатке — реестр не трогаем при скане. Согласовали — теперь
    # она списана и в реестре, одним движением здесь, потому что решение
    # принимают из двух мест (панель и кнопка в боте) и оба зовут сюда.
    # Отклонили — бутылка так и стоит в остатке и вылезет недостачей.
    if doc and ok and doc.get("code") and not doc.get("own"):
        try:
            await qr_write_off(str(doc["code"]), wid)
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[writeoff] {wid}: бутылка {doc.get('code')} не помечена: {e}")
    return doc


async def writeoff_pending_by_code(code: str) -> dict | None:
    """Ждёт ли уже решения списание этой самой бутылки. Пока оно висит,
    бутылка в реестре активна — и вторую запись на неё делать нельзя."""
    db = _db_or_none()
    if db is None or not code: return None
    return await db.writeoffs.find_one({"code": code, "state": "pending"},
                                       {"_id": 1, "by": 1, "at": 1})


async def writeoff_compensate(wid: str, who: str, amount: int, note: str,
                              by: int, by_name: str = "", split: list = None) -> dict | None:
    """Назначить удержание по списанию — или снять его.

    Удержание живёт на самом списании, а не отдельной записью: иначе одно и то
    же событие пришлось бы держать в двух местах и следить, чтобы они не
    разошлись. Отсюда же берётся и сумма удержаний по человеку — складыванием.

    Удерживать можно только по согласованному: у ждущего решения ещё нет факта,
    а отклонённое и так остаётся недостачей на том, у кого пропало — списывать
    с него второй раз значит взять дважды за одно.

    Пустой человек или ноль — это снятие удержания: передумать владелец имеет
    право, и отдельная кнопка для этого не нужна."""
    db = _db_or_none()
    if db is None or not wid: return None
    from pymongo import ReturnDocument
    amount = max(0, int(amount or 0))
    who = str(who or "").strip()[:60]
    if not who or not amount:
        upd = {"$unset": {"comp": ""}}
    else:
        comp = {"who": who, "amount": amount, "note": str(note or "")[:200],
                "at": datetime.now(timezone.utc),
                "by": int(by or 0), "by_name": str(by_name or "")[:60]}
        # Виноватых несколько — сумма разложена по людям. who и amount при этом
        # остаются общими: всё, что читает удержание по-старому, видит целое.
        if split and len(split) > 1:
            comp["split"] = [{"who": str(x["who"])[:60], "amount": int(x["amount"])} for x in split]
        upd = {"$set": {"comp": comp}}
    return await db.writeoffs.find_one_and_update(
        {"_id": wid, "state": "ok"}, upd,
        projection={"img": 0}, return_document=ReturnDocument.AFTER)


def writeoff_comp_parts(doc: dict | None) -> list:
    """С кого и сколько удержано по списанию: доли раскладки, а без неё — один
    человек со всей суммой. Удержания нет — пусто."""
    comp = (doc or {}).get("comp") or {}
    if not int(comp.get("amount") or 0):
        return []
    return [{"who": str(x.get("who") or "").strip(), "amount": int(x.get("amount") or 0)}
            for x in (comp.get("split") or [{"who": comp.get("who"), "amount": comp.get("amount")}])]


async def writeoff_comp_drop(wid: str, who: str, seen: int | None = None) -> tuple:
    """Снять удержание по списанию с одного человека — остальным их доли
    остаются (владелец, 21 дек 2026: «в любом из этих мест можно было снимать
    штраф или удержание с человека»).

    В «Истории штрафов» и в истории человека удержание по списанию стоит
    строкой на каждого виноватого. Снять его с одного — не значит простить
    остальным: их доли, время и автор записи остаются как были, общая сумма
    меньше на снятую долю. Остался один — удержание снова обычное, без
    раскладки; не осталось никого — удержания нет.

    Возвращает (списание после, снятая доля). Доли этого человека нет (сняли
    секундой раньше, нажали второй раз) — списание как есть и None: повтор
    ничего не меняет. Списания нет или оно не согласовано — (None, None).
    seen — доля, которую видел нажавший: теперь она другая (раскладку успели
    переписать) — списание как есть и False, снимать не ту сумму не берёмся."""
    db = _db_or_none()
    who = str(who or "").strip()
    if db is None or not wid or not who: return None, None
    from pymongo import ReturnDocument
    for _ in range(3):
        doc = await db.writeoffs.find_one({"_id": wid, "state": "ok"}, {"img": 0})
        if not doc:
            return None, None
        comp = doc.get("comp") or {}
        parts = writeoff_comp_parts(doc)
        mine = [x for x in parts if x["who"] == who]
        if not mine:
            return doc, None
        if seen is not None and sum(x["amount"] for x in mine) != seen:
            return doc, False
        rest = [x for x in parts if x["who"] != who]
        if rest:
            new = {k: v for k, v in comp.items() if k != "split"}
            new["who"] = ", ".join(x["who"] for x in rest)[:60]
            new["amount"] = sum(x["amount"] for x in rest)
            if len(rest) > 1:
                new["split"] = [{"who": x["who"][:60], "amount": x["amount"]} for x in rest]
            upd = {"$set": {"comp": new}}
        else:
            upd = {"$unset": {"comp": ""}}
        # Меняем только то удержание, которое прочитали: второй владелец мог
        # переписать его между чтением и записью — тогда читаем заново.
        after = await db.writeoffs.find_one_and_update(
            {"_id": wid, "state": "ok", "comp.who": comp.get("who"), "comp.amount": comp.get("amount")},
            upd, projection={"img": 0}, return_document=ReturnDocument.AFTER)
        if after:
            return after, {"who": who, "amount": sum(x["amount"] for x in mine)}
    return None, None


async def writeoff_pending(limit: int = 100) -> list:
    """Списания, ждущие решения — старые сверху: первым разбирают то, что
    висит дольше всех."""
    db = _db_or_none()
    if db is None: return []
    cur = db.writeoffs.find({"state": "pending"}, {"img": 0}).sort("at", 1).limit(int(limit))
    return await cur.to_list(length=int(limit))


async def writeoff_note_msg(wid: str, sent: list) -> None:
    """Запомнить сообщения в чатах владельцев — чтобы после решения убрать у
    них кнопки. Иначе второй владелец жмёт по уже решённому и получает отказ."""
    db = _db_or_none()
    if db is None or not wid or not sent: return
    await db.writeoffs.update_one({"_id": wid}, {"$set": {"msgs": sent}})


async def writeoff_photo(wid: str) -> bytes:
    db = _db_or_none()
    if db is None or not wid: return b""
    d = await db.writeoff_photos.find_one({"_id": wid}, {"_id": 0, "img": 1})
    return bytes((d or {}).get("img") or b"")


async def writeoff_list(since=None, district: str = "", by: str = "",
                        state: str = "", day: str = "", limit: int = 300) -> list:
    """История списаний, новые сверху. Без фотографий — их берут по одной."""
    db = _db_or_none()
    if db is None: return []
    q = {}
    if day:     q["day"] = day
    if since:   q["at"] = {"$gte": since}
    if district: q["district"] = district
    if by:       q["by"] = by
    if state:    q["state"] = state
    cur = db.writeoffs.find(q, {"img": 0}).sort("at", -1).limit(int(limit))
    return await cur.to_list(length=int(limit))


async def writeoff_comps(who: str = "", limit: int = 2000) -> list:
    """Согласованные списания с удержанием, без картинок — для зарплат и
    профиля водителя. who — только те, где этот человек виновный (один или в
    раскладке по людям)."""
    db = _db_or_none()
    if db is None: return []
    q = {"comp.amount": {"$gt": 0}, **WRITEOFF_COUNTED}
    if who:
        q["$or"] = [{"comp.who": who}, {"comp.split.who": who}]
    cur = db.writeoffs.find(q, {"img": 0, "thumb": 0}).sort("at", -1).limit(int(limit))
    return await cur.to_list(length=int(limit))


async def writeoff_since(since: dict, skip_coded: bool = False,
                         skip_audit: bool = True, until=None) -> dict:
    """Сколько бутылок списано после пересчёта: {район: {позиция: шт}}.

    Тому же расчёту, что учитывает приход и продажи: разбитая бутылка ушла со
    склада так же честно, как проданная, и заявка должна знать об этом раньше,
    чем следующий пересчёт.

    skip_audit — не считать недостачу, записанную ревизией (src=audit): она
    уже сидит в самом пересчёте, которым ревизия закончилась, — фактический
    остаток записан без этих бутылок. Вычесть её ещё раз значит потерять
    бутылку дважды. Тот, кто считает ОТ РЕЕСТРА, наоборот, обязан её вычесть:
    коды пропавших бутылок в реестре остались активными.

    until — не позже этого момента: склад на начало прошедшей смены."""
    db = _db_or_none()
    out = {}
    if db is None or not since: return out
    for district, dt in (since or {}).items():
        if not dt: continue
        cur = db.writeoffs.aggregate([
            {"$match": {"district": district, "at": {"$gt": dt, **({"$lte": until} if until else {})},
                        **WRITEOFF_COUNTED,
                        # Списанное сканом уже вышло из реестра: у той бутылки
                        # статус сменился, и она не считается активной. Тому,
                        # кто считает ОТ РЕЕСТРА, вычитать её второй раз нельзя;
                        # тому, кто считает от ручного пересчёта, — обязательно.
                        **({"code": {"$in": [None, ""]}} if skip_coded else {}),
                        **({"src": {"$ne": "audit"}} if skip_audit else {})}},
            {"$group": {"_id": "$item", "n": {"$sum": "$qty"}}},
        ])
        got = {d["_id"]: _qn(d["n"]) for d in await cur.to_list(length=500) if d["_id"]}
        if got: out[district] = got
    return out


async def delivered_stamp(since_iso: str) -> tuple:
    """(сколько доставленных с момента, самая поздняя отметка) — дешёвая метка
    для кэша основы склада. Заказ доставили или отменили доставленный —
    метка другая, и основа считается заново, в каком бы процессе заказ ни
    закрыли (бот оператора живёт отдельно от API и сбросить его кэш не может)."""
    db = _db_or_none()
    if db is None: return (0, "", "")
    # Считаем и последнюю правку: «вернули в доставку» и «доставлен» снова
    # за минуту оставляют то же число заказов, а склад менять обязаны.
    cur = db.orders.aggregate([
        {"$match": {"timestamp": {"$gte": since_iso}, "status": "delivered", "test": {"$ne": True}}},
        {"$group": {"_id": None, "n": {"$sum": 1},
                    "last": {"$max": "$delivered_at"}, "upd": {"$max": "$updated_at"}}},
    ])
    rows = await cur.to_list(length=1)
    if not rows: return (0, "", "")
    return (int(rows[0].get("n") or 0), str(rows[0].get("last") or ""), str(rows[0].get("upd") or ""))


async def sold_since(since_iso: str) -> list:
    """Доставленные заказы с указанного момента — для отката остатка вперёд.

    Пересчёт склада — это снимок на момент времени. Пока его не повторили,
    честный остаток = снимок + приход − продажи. Без последнего слагаемого
    заявка считает, что всё проданное с того дня по-прежнему стоит на полке."""
    db = _db_or_none()
    if db is None: return []
    # Бутылка уходит со склада в момент доставки, а не в момент заказа: заказ,
    # принятый до пересчёта и довезённый после него, тоже списывается. Где
    # отметки доставки нет (старые пути), остаётся время заказа.
    cur = db.orders.find({"status": "delivered", "test": {"$ne": True},
                          "$or": [{"delivered_at": {"$gte": since_iso}},
                                  {"timestamp": {"$gte": since_iso}}]},
                         {"_id": 0, "timestamp": 1, "delivered_at": 1, "office_id": 1, "items": 1,
                          "stock_office": 1,
                          # Когда заказ приняли: тогда бутылки и уходят с полки
                          # (ревизия отматывает по нему, stock_routes._left_shelf).
                          "confirmed_at": 1})
    return await cur.to_list(length=None)


async def orders_in_transit() -> list:
    """Заказы в пути: приняты (status approved), ещё не доставлены.

    Бутылки таких заказов уже уехали с полки — водитель везёт их клиенту, —
    а склад вычтет их только при отметке «доставлен» (sold_since). Ревизия,
    которая идёт в это время, бутылку под камерой не увидит; без этого списка
    она звала её недостачей, а после доставки склад списывал её второй раз
    (stock_routes._audit_in_transit)."""
    db = _db_or_none()
    if db is None: return []
    cur = db.orders.find({"status": "approved", "test": {"$ne": True}},
                         {"_id": 0, "order_id": 1, "timestamp": 1, "confirmed_at": 1,
                          "delivered_at": 1, "driver": 1, "office_id": 1, "stock_office": 1,
                          "items": 1})
    return await cur.to_list(length=1000)


# ── Сообщения боту водителя ─────────────────────────────────────────────────
# Что мы отправили водителю в телеграм, помним по номерам сообщений: иначе в
# скрытом режиме их нечем убрать. Только водительский бот и только его чат —
# ничего из переписки старших и операторов сюда не попадает и попасть не может.
async def drv_msg_add(chat_id: int, mid: int, at):
    """Запомнить отправленное. Держим двое суток: дольше телеграм удалять не
    даёт, и хранить номера, которыми уже нельзя воспользоваться, незачем."""
    db = _db_or_none()
    if db is None or not (chat_id and mid): return
    from datetime import datetime as _dt, timedelta as _td, timezone as _tz
    edge = (at if hasattr(at, "isoformat") else _dt.now(_tz.utc)) - _td(hours=48)
    try:
        await db.driver_msgs.update_one(
            {"_id": int(chat_id)},
            {"$push": {"msgs": {"$each": [{"m": int(mid), "at": at}], "$slice": -300}},
             "$max": {"top": int(mid)}},
            upsert=True)
        await db.driver_msgs.update_one(
            {"_id": int(chat_id)}, {"$pull": {"msgs": {"at": {"$lt": edge}}}})
    except Exception as e:
        log.debug(f"drv_msg_add {chat_id}/{mid}: {e}")


async def drv_msgs_take(chat_id: int) -> list:
    """Забрать номера и сразу забыть их: удаление — дело одноразовое, а
    повторная попытка по тем же номерам только шумит в логах."""
    db = _db_or_none()
    if db is None or not chat_id: return []
    from pymongo import ReturnDocument
    doc = await db.driver_msgs.find_one_and_update(
        {"_id": int(chat_id)}, {"$set": {"msgs": []}},
        return_document=ReturnDocument.BEFORE)
    return [int(m["m"]) for m in ((doc or {}).get("msgs") or []) if m.get("m")]


async def drv_msgs_top(chats) -> int:
    """Самый старший известный номер сообщения в этих чатах. Номера у бота
    общие на все личные чаты, поэтому свежий номер в любом из них говорит,
    откуда вниз идти чистке (drv_gone.py). Не знаем — 0."""
    db = _db_or_none()
    chats = [int(c) for c in chats or [] if c]
    if db is None or not chats: return 0
    top = 0
    async for d in db.driver_msgs.find({"_id": {"$in": chats}}, {"top": 1, "msgs.m": 1}):
        top = max([top, int(d.get("top") or 0)] + [int(m.get("m") or 0) for m in d.get("msgs") or []])
    return top


async def drv_msgs_due(before, limit: int = 300) -> list:
    """Что пора стереть по возрасту: [(chat_id, message_id), …].

    Реестр общий для водителей и операторов — ключ здесь чат, а не человек, и
    боту всё равно, кто на том конце. Возвращаем парами, потому что удалять
    придётся тем же токеном, но в разные чаты."""
    db = _db_or_none()
    if db is None: return []
    # Монга отдаёт даты без часового пояса — она хранит UTC и говорит об этом
    # отдельно. Сравнивать их с датой, у которой пояс есть, питон отказывается,
    # поэтому приводим обе стороны к одному виду, а не надеемся на удачу.
    def _гол(x):
        return x.replace(tzinfo=None) if getattr(x, "tzinfo", None) else x
    край = _гол(before)
    out = []
    cur = db.driver_msgs.find({"msgs.at": {"$lt": before}}, {"msgs": 1})
    async for d in cur:
        for m in (d.get("msgs") or []):
            at = m.get("at")
            if at is None or not m.get("m"):
                continue
            try:
                стар = _гол(at) < край
            except TypeError:
                continue
            if стар:
                out.append((int(d["_id"]), int(m["m"])))
                if len(out) >= limit:
                    return out
    return out


async def drv_msg_drop(chat_id: int, mid: int) -> None:
    """Забыть один номер. Зовётся после попытки удаления — удалось или нет.

    Не удалось — значит уже не удастся: телеграм отказывает по возрасту, и
    очередь копилась бы вечно, пересчитывая одно и то же каждые пять минут."""
    db = _db_or_none()
    if db is None or not (chat_id and mid): return
    try:
        await db.driver_msgs.update_one(
            {"_id": int(chat_id)}, {"$pull": {"msgs": {"m": int(mid)}}})
    except Exception as e:
        log.debug(f"drv_msg_drop {chat_id}/{mid}: {e}")


# ── Где водители ────────────────────────────────────────────────────────────
# Координаты приходят живой трансляцией телеграма: водитель сам включает её на
# смену и сам видит её у себя в чате с таймером и кнопкой «остановить».
#
# Что храним и почему именно так. Точка «сейчас» — одна на водителя, с
# перезаписью: диспетчеру нужна не история, а текущее положение. Трек — только
# за идущую смену, и он стирается, когда район закрывают. Сверху страховка
# сроком жизни: если смену забыли закрыть, документ уйдёт сам через полтора
# суток после последнего обновления.
#
# Чего здесь нет: вечного архива передвижений. Он не нужен для работы, а
# украсть его можно только тогда, когда он есть.
TRACK_MAX = 2000              # точек на смену: восемь часов раз в пятнадцать секунд
DAY_TRACK_MAX = 6000          # точек в маршруте дня: сутки раз в пятнадцать секунд
DAY_TRACK_KEEP = 30           # дней хранить маршруты по дням; дальше уходят сами

# Стоит или едет — по якорю: место, где человек сейчас, и с какой минуты он
# там. Точка дальше GEO_STILL_M от якоря (и дальше точности самой точки —
# телефон в помещении отдаёт точки с разбросом в сотни метров) — поехал, якорь
# переезжает. Ближе — стоит, якорь на месте. «Пропавшим» человек считается
# только без движения GEO_LOST_SEC подряд: телефон в кармане присылает точку
# раз в несколько минут, и это не пропажа, а стоянка.
GEO_STILL_M = 150
GEO_LOST_SEC = 2 * 3600


def _geo_m(lat1, lon1, lat2, lon2) -> float:
    import math
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371000.0 * math.asin(math.sqrt(a))


def geo_moved(prev: dict | None, lat: float, lon: float, acc, day: str) -> bool:
    """Переезжает ли якорь на эту точку. Нет якоря или другой учётный день —
    да: стояние не тянется через ночь."""
    if not prev or prev.get("mv_lat") is None or prev.get("mv_at") is None:
        return True
    if day and prev.get("day") and prev.get("day") != day:
        return True
    try:
        # Разброс точки расширяет круг, но не безгранично: телеграм отдаёт
        # точность и в полтора километра, и с таким кругом весь район — «на месте».
        radius = max(float(GEO_STILL_M), min(float(acc or 0), 500.0))
        return _geo_m(float(prev["mv_lat"]), float(prev["mv_lon"]), float(lat), float(lon)) > radius
    except (TypeError, ValueError):
        return True


# Насколько близко к концу срока должна прийти правка, чтобы считать её концом
# трансляции, а не выключением руками. Телеграм присылает её с точностью до
# нескольких секунд; берём минуту с запасом.
STOP_EDGE_SEC = 90


async def driver_pos_set(name: str, day: str, lat: float, lon: float, at,
                         until=None, acc=None, stop_live: bool = False,
                         live=None, keepalive=None) -> None:
    """Точка водителя. until — до какого времени идёт трансляция.

    stop_live гасит признак трансляции. Раньше его не было, потому что срок
    кончался сам: восемь часов истекали, и «идёт ли трансляция» отвечало время.
    С бессрочной трансляцией отвечать стало нечему — телеграм присылает срок на
    шестьдесят восемь лет вперёд, и выключенная трансляция навсегда осталась бы
    для нас включённой. Единственный честный признак её конца — сообщение от
    самого телеграма, что она кончилась."""
    db = _db_or_none()
    if db is None or not name: return
    pt = {"lat": round(float(lat), 6), "lon": round(float(lon), 6), "at": at}
    doc = {"$set": {"lat": pt["lat"], "lon": pt["lon"], "at": at, "day": day},
           "$push": {"track": {"$each": [pt], "$slice": -TRACK_MAX}}}
    try:
        prev = await db.driver_pos.find_one({"_id": name}, {"mv_lat": 1, "mv_lon": 1,
                                                            "mv_at": 1, "day": 1, "until": 1})
    except Exception:                            # noqa: BLE001
        prev = None
    if geo_moved(prev, pt["lat"], pt["lon"], acc, day):
        doc["$set"].update({"mv_lat": pt["lat"], "mv_lon": pt["lon"], "mv_at": at})
    if keepalive and not stop_live and until is None:
        # Точка от трекер-приложения (Traccar Client / OwnTracks, 15 сен 2026):
        # срока трансляции у неё нет, но она идёт сама и каждые полминуты.
        # Считаем «трансляцией», которая гаснет через keepalive после
        # последней точки; бессрочный срок телеграма при этом не укорачиваем.
        pu = (prev or {}).get("until")
        if pu is not None and getattr(pu, "tzinfo", None) is None:
            pu = pu.replace(tzinfo=timezone.utc)
        cand = at + timedelta(seconds=int(keepalive))
        until = cand if (pu is None or pu < cand) else pu
    stop_why = ""
    if stop_live:
        # Телеграм присылает одну и ту же правку и когда человек нажал «Стоп»,
        # и когда у трансляции просто вышел срок. Различаем по сроку: правка
        # пришла на его конце — значит трансляция кончилась сама, и человека
        # за это винить нельзя (владелец, 24 сен 2026: «мы же с айпада не
        # выключали геопозицию, а он всё равно пишет „выключена“»).
        pu = (prev or {}).get("until")
        if pu is not None and getattr(pu, "tzinfo", None) is None:
            pu = pu.replace(tzinfo=timezone.utc)
        stop_why = "expired" if (pu and abs((at - pu).total_seconds()) <= STOP_EDGE_SEC) else "self"
        doc["$unset"] = {"until": ""}
        doc["$set"]["stopped_at"] = at
        doc["$set"]["stopped_why"] = stop_why
    elif until is not None:
        doc["$set"]["until"] = until
    if live:
        # Каким сообщением телеграма идёт трансляция (chat, message_id):
        # конец прежнего сообщения — включил заново — не должен гасить новую.
        doc["$set"].update({"live_chat": int(live[0]), "live_mid": int(live[1])})
    if acc is not None:
        doc["$set"]["acc"] = round(float(acc), 1)
    await db.driver_pos.update_one({"_id": name}, doc, upsert=True)
    # Та же точка — в маршрут дня. Маршруты смотрят по дням (владелец,
    # 10 сен 2026), а живой трек в driver_pos стирается с закрытием смены.
    # Дневной документ уходит сам через DAY_TRACK_KEEP дней (TTL по exp):
    # вечного архива передвижений по-прежнему нет.
    try:
        from datetime import timedelta as _td
        await db.driver_tracks.update_one(
            {"_id": f"{day}:{name}"},
            {"$set": {"name": name, "day": day, "at": at},
             "$setOnInsert": {"exp": at + _td(days=DAY_TRACK_KEEP)},
             "$push": {"pts": {"$each": [pt], "$slice": -DAY_TRACK_MAX}}},
            upsert=True)
    except Exception as e:                       # noqa: BLE001
        import logging as _lg
        _lg.getLogger("db").warning(f"маршрут дня не записан ({name}): {e}")
    # Чем кончилась трансляция, если кончилась: «self» — выключили руками,
    # «expired» — вышел срок. Звонящему это нужно, чтобы не назвать вторым
    # первое (штраф ставится только за первое).
    return stop_why


# ── трекер-приложения (15 сен 2026) ──────────────────────────────────────────
# Телеграм в фоне точек не шлёт; Traccar Client / OwnTracks на телефоне — шлют
# сами. Каждому человеку свой ключ; по нему ручка /api/track находит, чью
# точку приняла. Ключ — единственный секрет, никаких id телеграма.
TRACK_ABC = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

async def tracker_issue(key: str, label: str = "", by: int = 0) -> str:
    """Ключ трекера для точки key (имя водителя или op:Старший): существующий
    или новый. Один ключ на человека: старое приложение продолжает слать."""
    db = _db_or_none()
    if db is None or not key: return ""
    doc = await db.trackers.find_one({"key": key})
    if doc:
        return doc["_id"]
    import secrets as _sec
    token = "".join(_sec.choice(TRACK_ABC) for _ in range(10))
    await db.trackers.insert_one({"_id": token, "key": key, "label": label or key,
                                  "created_at": datetime.now(timezone.utc), "by": int(by or 0)})
    return token


async def tracker_revoke(key: str) -> bool:
    db = _db_or_none()
    if db is None or not key: return False
    r = await db.trackers.delete_many({"key": key})
    return r.deleted_count > 0


async def tracker_by_token(token: str) -> dict | None:
    db = _db_or_none()
    if db is None or not token: return None
    return await db.trackers.find_one({"_id": str(token)})


async def tracker_seen(token: str, at, batt=None) -> None:
    db = _db_or_none()
    if db is None or not token: return
    fields = {"last_at": at}
    if batt is not None:
        fields["batt"] = batt
    await db.trackers.update_one({"_id": str(token)}, {"$set": fields})


async def trackers_all() -> dict:
    """key → {token, last_at, batt}: для штатной страницы STAR."""
    db = _db_or_none()
    if db is None: return {}
    out = {}
    async for d in db.trackers.find({}):
        out[d["key"]] = {"token": d["_id"], "last_at": d.get("last_at"), "batt": d.get("batt")}
    return out


async def driver_pos_live(name: str) -> dict | None:
    """Сообщение, которым сейчас идёт трансляция: {chat, mid} или None."""
    db = _db_or_none()
    if db is None or not name: return None
    d = await db.driver_pos.find_one({"_id": name}, {"live_chat": 1, "live_mid": 1}) or {}
    return {"chat": d.get("live_chat"), "mid": d["live_mid"]} if d.get("live_mid") else None


async def driver_pos_stop(name: str, at=None) -> None:
    """Трансляция кончилась без точки: чат с ботом удалён или бот заблокирован
    (15 сен 2026). Срок гасим, момент запоминаем — приложение и сторож
    смотрят на него, а не ждут, пока точка остынет."""
    db = _db_or_none()
    if db is None or not name: return
    await db.driver_pos.update_one(
        {"_id": name},
        {"$unset": {"until": ""}, "$set": {"stopped_at": at or datetime.now(timezone.utc)}})


# Пробы чатов бота геопозиции: своё последнее сообщение в чате водителя.
# Телеграм не сообщает об удалении переписки, поэтому бот раз в минуту трогает
# это сообщение; пропало — чата нет, трансляции нет.
async def geo_probe_set(chat_id: int, name: str, mid: int) -> None:
    db = _db_or_none()
    if db is None: return
    await db.geo_probes.replace_one(
        {"_id": int(chat_id)},
        {"_id": int(chat_id), "name": name, "mid": int(mid), "at": datetime.now(timezone.utc)},
        upsert=True)


async def geo_probe_all() -> list:
    db = _db_or_none()
    if db is None: return []
    return await db.geo_probes.find({}).to_list(length=500)


async def geo_probe_clear(chat_id: int) -> None:
    db = _db_or_none()
    if db is None: return
    await db.geo_probes.delete_one({"_id": int(chat_id)})


async def driver_pos_all(names: list = None) -> list:
    """Последние точки. Трек не отдаём: он тяжёлый и нужен по одному водителю."""
    db = _db_or_none()
    if db is None: return []
    q = {"_id": {"$in": list(names)}} if names else {}
    rows = await db.driver_pos.find(q, {"track": 0}).to_list(length=100)
    for r in rows:
        r["driver"] = r.pop("_id")
        r["at"] = str(r.get("at") or "")
        r["until"] = str(r.get("until") or "")
    return rows


async def driver_track(name: str, day: str = "") -> list:
    """Маршрут за день: из дневного документа, а его нет — из живого трека,
    если он про этот день (точки до появления дневных маршрутов)."""
    db = _db_or_none()
    if db is None or not name: return []
    pts = []
    if day:
        t = await db.driver_tracks.find_one({"_id": f"{day}:{name}"}, {"pts": 1})
        pts = (t or {}).get("pts") or []
    if not pts:
        d = await db.driver_pos.find_one({"_id": name}, {"track": 1, "day": 1})
        if not d or (day and d.get("day") != day):
            return []
        pts = d.get("track") or []
    return [{"lat": p["lat"], "lon": p["lon"], "at": str(p.get("at") or "")} for p in pts]


async def driver_track_clear(names: list) -> int:
    """Стереть треки: смену закрыли, маршрут больше никому не нужен.

    Точка «сейчас» остаётся — по ней видно, что водитель ещё в сети, — а вот
    маршрут за смену уходит совсем."""
    db = _db_or_none()
    if db is None or not names: return 0
    res = await db.driver_pos.update_many({"_id": {"$in": list(names)}},
                                          {"$set": {"track": []}})
    return res.modified_count


# ── Геопозиция на смене: пропажи и запрет входа ─────────────────────────────
# Водитель на смене обязан быть виден. Сторож (geo_watch) раз в минуту смотрит,
# у кого из открывших смену геопозиция пропала, и запоминает здесь, с какой
# минуты её нет: одно сообщение старшему на одну пропажу, а не на каждый проход.
# Если к концу смены она так и не вернулась — вход в приложение закрывается,
# и открыть его может только старший, кнопкой под сообщением бота.
#
# Одна запись на водителя. Замок живёт отдельно от пропажи: пропажа сбрасывается
# с новыми сутками, замок — только рукой старшего.
async def geo_watch_get(name: str) -> dict:
    db = _db_or_none()
    if db is None or not name: return {}
    return await db.driver_geo_watch.find_one({"_id": name}) or {}


async def geo_watch_set(name: str, fields: dict, unset: list = None) -> None:
    db = _db_or_none()
    if db is None or not name: return
    doc = {"$set": {**fields}}
    if unset:
        doc["$unset"] = {k: "" for k in unset}
    await db.driver_geo_watch.update_one({"_id": name}, doc, upsert=True)


async def geo_lock_set(name: str, at, why: str = "") -> str:
    """Закрыть вход. Возвращает короткий ключ замка — он идёт в кнопку бота,
    а не имя: имя в кнопке телеграм режет по длине, ключ — нет."""
    import secrets as _secrets
    db = _db_or_none()
    if db is None or not name: return ""
    key = _secrets.token_hex(4)
    await db.driver_geo_watch.update_one(
        {"_id": name},
        {"$set": {"locked_at": at, "lock_id": key, "lock_why": why},
         "$unset": {"off_since": "", "off_why": "", "unlocked_at": "", "unlocked_by": ""}},
        upsert=True)
    return key


# ── Трансляции старшего: с какого устройства ────────────────────────────────
# Телефон и планшет под одним аккаунтом; бот по id их не отличит. Какое
# устройство — говорит сам старший кнопкой под ответом бота, а помним это по
# номеру сообщения трансляции: правки живой точки приходят тем же номером.
async def geo_stream_set(chat_id, mid, device: str, name: str, extra: dict = None) -> None:
    db = _db_or_none()
    if db is None: return
    from datetime import datetime as _dt, timezone as _tz
    await db.geo_streams.update_one(
        {"_id": f"{int(chat_id)}:{int(mid)}"},
        {"$set": {"device": device, "name": name, "at": _dt.now(_tz.utc), **(extra or {})}},
        upsert=True)


async def geo_stream_doc(chat_id, mid) -> dict:
    db = _db_or_none()
    if db is None: return {}
    return await db.geo_streams.find_one({"_id": f"{int(chat_id)}:{int(mid)}"}) or {}


async def geo_stream_get(chat_id, mid) -> str:
    """phone / tablet / '' (не спрашивали или не ответили)."""
    return (await geo_stream_doc(chat_id, mid)).get("device") or ""


async def driver_pos_snapshot(name: str) -> dict | None:
    """Запись точки без трека — чтобы было к чему вернуться."""
    db = _db_or_none()
    if db is None or not name: return None
    return await db.driver_pos.find_one({"_id": name}, {"track": 0})


async def driver_pos_restore(name: str, snap: dict | None, since) -> None:
    """Вернуть запись к снимку, а точки трека с момента since — убрать.
    Снимка не было — записи не было, её и не оставляем."""
    db = _db_or_none()
    if db is None or not name: return
    if not snap:
        await db.driver_pos.delete_one({"_id": name})
        return
    fields = {k: snap[k] for k in ("lat", "lon", "at", "day", "acc") if k in snap}
    doc = {"$set": fields}
    if since is not None:
        doc["$pull"] = {"track": {"at": {"$gte": since}}}
    if snap.get("until") is not None:
        doc["$set"]["until"] = snap["until"]
    else:
        doc["$unset"] = {"until": ""}
    await db.driver_pos.update_one({"_id": name}, doc)


async def geo_lock_get(name: str) -> dict | None:
    """Замок, если он закрыт. Открытый — не замок."""
    db = _db_or_none()
    if db is None or not name: return None
    d = await db.driver_geo_watch.find_one({"_id": name, "locked_at": {"$ne": None}})
    return d if d and d.get("locked_at") else None


async def geo_locks_all() -> list:
    """Кто сейчас без входа — для панели: чек-лист и «Команда»."""
    db = _db_or_none()
    if db is None: return []
    cur = db.driver_geo_watch.find({"locked_at": {"$ne": None}})
    return [{"name": d["_id"], "locked_at": d.get("locked_at"),
             "why": d.get("lock_why") or ""} async for d in cur if d.get("locked_at")]


async def geo_lock_clear_name(name: str, by_name: str, at) -> bool:
    """Открыть вход по имени — из панели. False — замка не было."""
    db = _db_or_none()
    if db is None or not name: return False
    d = await db.driver_geo_watch.find_one_and_update(
        {"_id": name, "locked_at": {"$ne": None}},
        {"$set": {"locked_at": None, "unlocked_at": at, "unlocked_by": by_name},
         "$unset": {"lock_id": ""}})
    return bool(d and d.get("locked_at"))


async def geo_lock_clear(lock_id: str, by_name: str, at) -> str | None:
    """Открыть вход по ключу. Возвращает имя водителя; None — такого замка
    нет или его уже открыли (второе нажатие ничего не меняет)."""
    db = _db_or_none()
    if db is None or not lock_id: return None
    d = await db.driver_geo_watch.find_one_and_update(
        {"lock_id": lock_id, "locked_at": {"$ne": None}},
        {"$set": {"locked_at": None, "unlocked_at": at, "unlocked_by": by_name},
         "$unset": {"lock_id": ""}})
    return d.get("_id") if d else None


# ── Смена: день закрыт, продажи посчитаны ───────────────────────────────────
# Смена закрывается по району: сутки считает не программа по часам, а человек,
# который знает, что заказов больше не будет. Пока район не закрыт, продажи
# этого дня не окончательны и заявку по ним собирать нельзя.
async def shift_close(day: str, district: str, doc: dict) -> bool:
    """Закрыть смену района. False — её уже закрывали."""
    db = _db_or_none()
    if db is None: return False
    from pymongo.errors import DuplicateKeyError
    try:
        await db.shift_days.insert_one({"_id": f"{day}:{district}", "day": day,
                                        "district": district, **doc})
        return True
    except DuplicateKeyError:
        return False


async def shift_crew_add(day: str, district: str, name: str) -> None:
    """Водитель без отметки оператора сам открыл смену — он на смене: пишем в
    бригаду района. Отметку, которую поставил оператор, не трогаем."""
    db = _db_or_none()
    if db is None or not district or not name: return
    await db.shift_opens.update_one(
        {"_id": f"{day}:{district}", f"drivers.{name}": {"$exists": False}},
        {"$set": {f"drivers.{name}": True}})


async def shift_crew_set(day: str, district: str, drivers: dict) -> bool:
    """Переписать бригаду открытой смены района. False — смену не открывали."""
    db = _db_or_none()
    if db is None: return False
    r = await db.shift_opens.update_one(
        {"_id": f"{day}:{district}"},
        {"$set": {"drivers": {str(k): bool(v) for k, v in (drivers or {}).items()},
                  "crew_at": datetime.now(timezone.utc)}})
    return r.matched_count > 0


async def shift_open(day: str, district: str, doc: dict) -> bool:
    """Открыть смену района. False — её уже открывали сегодня.

    Отдельным документом, а не флагом в закрытии: открытие и закрытие — два
    разных события с разным временем и разными людьми, и в истории они должны
    стоять порознь."""
    db = _db_or_none()
    if db is None: return False
    from pymongo.errors import DuplicateKeyError
    try:
        await db.shift_opens.insert_one({"_id": f"{day}:{district}", "day": day,
                                         "district": district, **doc})
        return True
    except DuplicateKeyError:
        return False


async def shift_gate_since(day: str) -> str:
    """С каких суток запрет «работать только после открытия смены» действует.

    Записывается один раз — в первый же проход после появления запрета. День
    выката не считается: люди уже работают, и запирать их посреди смены за то,
    что утром такой кнопки не существовало, нельзя."""
    db = _db_or_none()
    if db is None: return ""
    doc = await db.shift_opens.find_one({"_id": "*:gate"})
    if doc:
        return doc.get("since") or ""
    await db.shift_opens.update_one(
        {"_id": "*:gate"}, {"$setOnInsert": {"since": day, "day": day, "district": "*"}},
        upsert=True)
    return day


async def driver_gate_since(day: str) -> str:
    """С каких суток водителю нельзя работать без открытой смены.

    Тот же приём, что и у операторов, и по той же причине: водитель, который
    сейчас на адресе, не должен упереться в новый экран из-за того, что мы
    выкатили обновление посреди его смены."""
    db = _db_or_none()
    if db is None: return ""
    doc = await db.shift_opens.find_one({"_id": "*:dgate"})
    if doc:
        return doc.get("since") or ""
    await db.shift_opens.update_one(
        {"_id": "*:dgate"}, {"$setOnInsert": {"since": day, "day": day, "district": "*"}},
        upsert=True)
    return day


async def shift_opens_for_day(day: str) -> dict:
    db = _db_or_none()
    if db is None: return {}
    cur = db.shift_opens.find({"day": day, "district": {"$ne": "*"}})
    return {d["district"]: d async for d in cur}


async def shift_opens_between(day_from: str, day_to: str) -> dict:
    """Открытия смен районов за дни [day_from, day_to]: {(день, район): документ}.
    Одним запросом — чаю операторов за месяц нужен оператор каждого дня."""
    db = _db_or_none()
    if db is None: return {}
    cur = db.shift_opens.find({"day": {"$gte": day_from, "$lte": day_to}, "district": {"$ne": "*"}},
                              {"_id": 0, "day": 1, "district": 1, "operator": 1})
    return {(d["day"], d["district"]): d async for d in cur}


async def shift_opened_after(at, district: str = "") -> bool:
    """Открывал ли оператор смену после момента at (района, если задан).

    Нужно водителю после закрытия смены: пока новую никто не открыл, ему
    показывают итоги закрытой, а «открыть снова» нет (владелец, 15 сен 2026)."""
    db = _db_or_none()
    if db is None or not at: return False
    q = {"district": {"$ne": "*"}, "opened_at": {"$gt": at}}
    if district: q["district"] = district
    return bool(await db.shift_opens.find_one(q, {"_id": 1}))


async def shift_open_drop(day: str, district: str) -> bool:
    """Убрать отметку об открытии — на случай ошибки старшего."""
    db = _db_or_none()
    if db is None: return False
    r = await db.shift_opens.delete_one({"_id": f"{day}:{district}"})
    return r.deleted_count > 0


async def shift_journal(day_from: str, day_to: str) -> list:
    """История открытий и закрытий за период, одним списком.

    Открытие и закрытие лежат в разных коллекциях, потому что это разные
    события, но читают их вместе: вопрос всегда один — что было со сменой."""
    db = _db_or_none()
    if db is None: return []
    # Служебные пометки («с какого дня напоминаем», «с какого дня запрет»)
    # лежат в тех же коллекциях под районом «*». Это не события смены.
    q = {"day": {"$gte": day_from, "$lte": day_to}, "district": {"$ne": "*"}}
    out = []
    for d in await db.shift_opens.find(q).to_list(length=1000):
        out.append({**d, "kind": "open", "at": d.get("opened_at")})
    for d in await db.shift_days.find(q).to_list(length=1000):
        out.append({**d, "kind": "close", "at": d.get("closed_at")})
    out.sort(key=lambda x: str(x.get("at") or ""), reverse=True)
    return out


async def shift_reopen(day: str, district: str) -> bool:
    db = _db_or_none()
    if db is None: return False
    r = await db.shift_days.delete_one({"_id": f"{day}:{district}"})
    return r.deleted_count > 0


async def shifts_for_day(day: str) -> dict:
    db = _db_or_none()
    if db is None: return {}
    cur = db.shift_days.find({"day": day})
    return {d["district"]: d async for d in cur}


async def shift_nag_since(day: str) -> str:
    """С каких суток напоминания вообще работают.

    Записывается один раз — в первый же проход после появления функции. Всё,
    что раньше, не напоминаем: закрыть те смены было нечем."""
    db = _db_or_none()
    if db is None: return ""
    doc = await db.shift_days.find_one({"_id": "*:nag"})
    if doc:
        return doc.get("since") or ""
    await db.shift_days.update_one(
        {"_id": "*:nag"}, {"$setOnInsert": {"since": day, "day": day, "district": "*"}},
        upsert=True)
    return day


async def shift_day_mark(day: str, field: str) -> bool:
    """Пометить день: «заявку по нему уже собрали». True — пометили мы.

    Отдельным документом на день, а не флагом на последнем районе: закрыться
    последним может любой район, а собрать заявку нужно ровно один раз. Кто
    первым поставил пометку, тот и собирает — остальным вернётся False, и они
    ничего не сделают."""
    db = _db_or_none()
    if db is None: return False
    from pymongo.errors import DuplicateKeyError
    try:
        r = await db.shift_days.update_one(
            {"_id": f"{day}:*", field: {"$exists": False}},
            {"$set": {field: datetime.now(timezone.utc), "day": day, "district": "*"}},
            upsert=True)
        return bool(r.modified_count or r.upserted_id)
    except DuplicateKeyError:
        # Документ дня уже есть и пометка в нём стоит — собрал кто-то другой.
        return False


# ── AMBAR STOCK: реестр бутылок по их кодам ─────────────────────────────────
async def qr_next_seq(product_id: str) -> int:
    """Номер следующей бутылки этой позиции.

    Счётчик отдельным документом, а не «сколько сейчас в реестре»: после
    удаления бутылки номер не должен переиспользоваться, иначе два разных
    физических экземпляра однажды получат одну метку."""
    db = _db_or_none()
    if db is None: return 0
    from pymongo import ReturnDocument
    d = await db.counters.find_one_and_update(
        {"_id": f"qr:{product_id}"}, {"$inc": {"n": 1}},
        upsert=True, return_document=ReturnDocument.AFTER)
    return int((d or {}).get("n") or 1)


async def qr_add(code: str, product_id: str, product_name: str, district,
                 by: int, at, label: str = "", extra: dict = None) -> bool:
    """Записать бутылку. True — записали (или вернули убранную), False — этот
    код уже есть. Подробный ответ — qr_register."""
    return bool((await qr_register(code, product_id, product_name, district,
                                   by, at, label, extra)).get("ok"))


async def qr_register(code: str, product_id: str, product_name: str, district,
                      by: int, at, label: str = "", extra: dict = None) -> dict:
    """Записать бутылку: новую — вставкой, убранную из реестра — вернуть
    (qr_readd). {"ok": True, "readd": False} — новая запись; {"ok": True,
    "readd": True, …} — вернули убранную; {"ok": False, "why": "exists" |
    "busy", "doc": …} — не записали.

    Код лежит в _id, поэтому вторая запись с тем же номером невозможна на
    уровне базы, а не «проверяется кодом»: между проверкой и вставкой два
    человека успевают отсканировать одну полку."""
    db = _db_or_none()
    if db is None: return {"ok": False, "why": "nodb"}
    from pymongo.errors import DuplicateKeyError
    for _ in range(3):
        try:
            await db.qr_codes.insert_one({
                "_id": code, "status": "active", "product_id": product_id,
                "product_name": product_name, "district": district,
                "label": label, "by": by, "at": at, **(extra or {})})
            return {"ok": True, "readd": False}
        except DuplicateKeyError:
            r = await qr_readd(code, product_id, product_name, district, by, at, label, extra)
            if r.get("why") != "gone":
                return r
            # Запись стёрли между вставкой и возвратом — вставляем заново.
    return {"ok": False, "why": "busy"}


async def qr_readd(code: str, product_id: str, product_name: str, district,
                   by: int, at, label: str = "", extra: dict = None) -> dict:
    """Вернуть в реестр убранную бутылку — под тем названием и в тот район,
    которые выбрали сейчас. Так чинят путаницу: на приёмке бутылку записали не
    той позицией, её убирают из реестра и вносят заново правильной.

    Склад (владелец, 20 дек 2026: «почему удалить qr код бутылки не списывает
    бутылку со склада», «а внести товар добавлял на склад»): удаление сняло
    бутылку с остатка, возврат ставит её на остаток — в минуту возврата, новым
    названием и в том районе, куда внесли. Прежняя жизнь кода при этом
    остаётся как была: пришла приёмкой под старым названием, ездила, убрана
    (qr_lives). Поэтому переезды, сделанные до удаления, не переименовываем —
    они прежней позиции, — и вернуть бутылку можно на любой район, а не
    только на тот, где её убрали.

    У бутылки с поставки (src intake) остаются отметка прихода, время прихода,
    кто принял, район прихода, поставка и водитель: это факт поставки.
    Меняются название, метка, район и статус, а сам возврат записан рядом
    (re_at, re_by, re_src). Внесённые руками (new) и кодом к посчитанной
    бутылке (cover) возвращаются новой записью — по выбранной кнопке.

    Что было до возврата — отдельной записью (qr_readds, по коду и моменту
    возврата): из неё склад читает прежнюю жизнь кода, а отмена скана
    возвращает бутылку туда, откуда взяли (qr_scan_undo)."""
    db = _db_or_none()
    if db is None: return {"ok": False, "why": "nodb"}
    extra = dict(extra or {})
    for _ in range(3):
        old = await db.qr_codes.find_one({"_id": code})
        if not old:
            return {"ok": False, "why": "gone"}
        if old.get("status") != "deleted":
            return {"ok": False, "why": "exists", "doc": old}
        intake = old.get("src") == "intake"
        renamed = (old.get("product_id") or "") != product_id
        qty = extra.get("qty")
        re_at = at.isoformat() if hasattr(at, "isoformat") else str(at)
        s = {"status": "active", "product_id": product_id, "product_name": product_name,
             "district": district, "label": label,
             "re_at": re_at, "re_by": by, "re_src": str(extra.get("src") or ""),
             "re_from": (old.get("product_name") or "") if renamed else ""}
        # Метка «наклейка на ревизии» прежней жизни кода не наследуется: возврат
        # кнопкой «новый товар» — явный выбор, что это бутылка-приход.
        unset = {"was": "", "del_at": "", "del_by": "", "found": ""}
        if intake:
            if qty is not None:
                s["qty"] = qty
            # Вторая половина коробки (intake_extra — коды пива, принятые до
            # 17 сен) бывает только у пива: переименовали в бутылку — её нет.
            if renamed and float(qty if qty is not None else old.get("qty") or 1) >= 1:
                unset["intake_extra"] = ""
        else:
            s.update({"by": by, "at": at, **extra})
        # Как было — до правки: упади она на полпути, лишняя запись ничего не
        # значит (и отмена, и qr_lives сверяют момент возврата), а пропавшая —
        # отнимет отмену и прежнюю жизнь кода.
        await db.qr_readds.replace_one(
            {"_id": f"{code}|{re_at}"},
            {"_id": f"{code}|{re_at}", "code": code, "re_at": re_at, "district": district,
             "moves": len(old.get("moves") or []),
             "prev": {k: v for k, v in old.items() if k != "_id"}},
            upsert=True)
        # Условие — та самая убранная запись: её могли вернуть или убрать
        # заново, пока мы читали, и тогда пробуем ещё раз с тем, что есть.
        r = await db.qr_codes.update_one(
            {"_id": code, "status": "deleted", "del_at": old.get("del_at")},
            {"$set": s, "$unset": unset})
        if not r.modified_count:
            continue
        try:
            import stock_routes as _sr
            _sr.base_drop()      # бутылка вернулась на остаток
        except Exception:
            pass
        return {"ok": True, "readd": True, "intake": intake, "renamed": renamed,
                "was": old.get("product_name") or ""}
    return {"ok": False, "why": "busy"}


async def qr_reuse(code: str, product_id: str, product_name: str, district,
                   by: int, at, label: str = "", extra: dict = None) -> bool:
    """Убранную из реестра запись занимает приёмка: бутылку с этим кодом
    принимают сейчас, по этой поставке.

    Владелец, 14 ноя 2026: остаток приёмки («QR код не внесён») внесли кнопкой
    «Внести новый товар», увидели, что строка горит, и убрали код «Удалить
    товар». Запись осталась убранной — и приёмка на этот код отвечала «уже в
    реестре», проверка — «НЕ НАША, нет в реестре», а «Внести новый товар»
    возвращал его приходом мимо приёмки: три экрана, три ответа про одну
    наклейку, и строка не гасла ничем.

    Здесь не возврат (qr_readd), а новая жизнь кода: приход — этой поставкой и
    сейчас, каким бы он ни был раньше. Прежняя запись целиком (и то, что она
    сама заняла раньше) лежит в reused.prev — по ней склад помнит прежнюю
    жизнь кода (qr_lives), а отмена скана (qr_reuse_undo) возвращает её как
    была.

    Не берём: запись, которая ездила между районами (у неё история переездов,
    и переписать её приходом значило бы оставить переезды без бутылки), и
    убранную списанную или проданную. True — заняли."""
    db = _db_or_none()
    if db is None: return False
    old = await db.qr_codes.find_one({"_id": code, "status": "deleted"})
    if not old or (old.get("moves") or []) or (old.get("was") or "active") != "active":
        return False
    prev = {k: v for k, v in old.items() if k != "_id"}
    doc = {"_id": code, "status": "active", "product_id": product_id,
           "product_name": product_name, "district": district, "label": label,
           "by": by, "at": at, **(extra or {}), "reused": {"at": at, "prev": prev}}
    r = await db.qr_codes.replace_one(
        {"_id": code, "status": "deleted", "del_at": old.get("del_at")}, doc)
    if r.modified_count:
        try:
            import stock_routes as _sr
            _sr.base_drop()
        except Exception:
            pass
    return r.modified_count > 0


async def qr_reuse_undo(code: str) -> bool:
    """Отмена скана, занявшего убранную запись: запись снова убрана, как была
    до скана. False — код не из таких или его с тех пор тронули."""
    db = _db_or_none()
    if db is None: return False
    doc = await db.qr_codes.find_one({"_id": code})
    prev = ((doc or {}).get("reused") or {}).get("prev")
    if not prev:
        return False
    r = await db.qr_codes.replace_one({"_id": code, "status": "active"}, {"_id": code, **prev})
    if r.modified_count:
        try:
            import stock_routes as _sr
            _sr.base_drop()
        except Exception:
            pass
    return r.modified_count > 0


async def qr_scan_undo(code: str, max_age_h: float = 24, drop_by: int | None = None) -> dict:
    """Отменить скан «Внести товар» — вернуть как было до него.

    Новую запись стираем, как раньше. Возвращённую из убранных (qr_readd) —
    не стираем: у неё история (приход с поставки, переезды), а скан лишь вернул
    её в реестр. Восстанавливаем запись, какой она была до скана (убранной, с
    прежним названием). Раньше отмена стирала и такую запись — вместе с
    приходом, и бутылка с поставки пропадала со склада.

    drop_by — район с тех пор пересчитали (stock_routes.counted_since), и
    бутылка уже в его снимке: стереть запись мало, со склада она уйдёт, только
    если её удалить. Тогда отмена и есть «Удалить товар» — от этого человека.

    Не трогаем: бутылку с тех пор увезли, списали или продали (why="touched");
    скан старше суток (отменяют только что сделанное); бутылку с поставки,
    которую не возвращали, — её приёмку отменяет водитель у своей задачи."""
    db = _db_or_none()
    if db is None: return {"ok": False, "why": "nodb"}
    doc = await db.qr_codes.find_one({"_id": code})
    if not doc:
        return {"ok": False, "why": "unknown"}
    now = datetime.now(timezone.utc)

    def fresh(v) -> bool:
        if isinstance(v, str):
            try:
                v = datetime.fromisoformat(v.replace("Z", "+00:00"))
            except ValueError:
                return False
        if not isinstance(v, datetime):
            return False
        if v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)
        return now - v <= timedelta(hours=max_age_h)

    if doc.get("re_at"):
        snap = await db.qr_readds.find_one({"_id": f"{code}|{doc['re_at']}"})
        if not snap:
            return {"ok": False, "why": "no_snapshot"}
        if not fresh(doc.get("re_at")):
            return {"ok": False, "why": "too_late"}
        if (doc.get("status") != "active" or doc.get("district") != snap.get("district")
                or len(doc.get("moves") or []) != int(snap.get("moves") or 0)):
            return {"ok": False, "why": "touched"}
        if drop_by is not None:
            return {"ok": bool(await qr_drop(code, drop_by, now)), "restored": False}
        r = await db.qr_codes.replace_one(
            {"_id": code, "status": "active", "re_at": doc["re_at"]},
            {"_id": code, **(snap.get("prev") or {})})
        if not r.modified_count:
            return {"ok": False, "why": "busy"}
        # До 20 дек 2026 возврат под другим названием переименовывал и прежние
        # переезды бутылки: у тех снимков их названия лежат здесь.
        for t in snap.get("transfers") or []:
            await db.stock_transfers.update_one(
                {"_id": t.get("id")},
                {"$set": {"product_id": t.get("product_id"), "product_name": t.get("product_name"),
                          "qty": t.get("qty")}})
        await db.qr_readds.delete_one({"_id": snap["_id"]})
        try:
            import stock_routes as _sr
            _sr.base_drop()
        except Exception:
            pass
        return {"ok": True, "restored": True}
    if doc.get("src") == "intake" or doc.get("supply_id"):
        return {"ok": False, "why": "supply"}
    if not fresh(doc.get("at")):
        return {"ok": False, "why": "too_late"}
    if drop_by is not None:
        return {"ok": bool(await qr_drop(code, drop_by, now)), "restored": False}
    return {"ok": await qr_remove(code), "restored": False}


async def qr_write_off(code: str, wid: str) -> bool:
    """Пометить конкретную бутылку списанной. False — её уже списали или продали.

    Условие по статусу стоит в самом запросе, а не проверкой перед ним: два
    человека могут поднести к камере одну и ту же разбитую бутылку, и вторая
    попытка должна не пройти, а не списать её дважды."""
    db = _db_or_none()
    if db is None: return False
    r = await db.qr_codes.update_one(
        {"_id": code, "status": "active"},
        {"$set": {"status": "written", "writeoff": wid,
                  "written_at": datetime.now(timezone.utc).isoformat()}})
    return r.matched_count > 0


async def qr_write_off_undo(code: str) -> bool:
    """Вернуть бутылку в остаток — когда списание по коду отменяют."""
    db = _db_or_none()
    if db is None: return False
    r = await db.qr_codes.update_one(
        {"_id": code, "status": "written"},
        {"$set": {"status": "active"}, "$unset": {"writeoff": "", "written_at": ""}})
    return r.matched_count > 0


async def qr_marked_since(since, districts: list = None) -> dict:
    """Сколько бутылок внесли в базу руками после указанного момента.

    Руками — то есть не приёмкой: приход от магазина считается отдельно и уже
    попал в «приняли». Здесь остаётся ровно то, что довозили с доп. складов и
    заводили через «Внести товар»."""
    db = _db_or_none()
    if db is None or not since: return {}
    q = {"at": {"$gt": since}, "src": {"$ne": "intake"}}
    if districts:
        q["district"] = {"$in": list(districts)}
    cur = db.qr_codes.aggregate([{"$match": q},
                                 {"$group": {"_id": "$district", "n": {"$sum": QR_QTY}}}])
    return {d["_id"]: _qn(d["n"]) for d in await cur.to_list(length=50) if d["_id"]}


async def qr_remove(code: str) -> bool:
    db = _db_or_none()
    if db is None: return False
    r = await db.qr_codes.delete_one({"_id": code})
    try:
        import stock_routes as _sr
        _sr.base_drop()          # код ушёл/вернулся — склад и долг считать заново
    except Exception:
        pass
    return r.deleted_count > 0


async def qr_drop(code: str, by: int, at) -> dict | None:
    """Убрать бутылку из реестра и со склада, не стирая её историю.

    Стереть запись насовсем нельзя: тогда исчезает и то, что с этой бутылкой
    было, — где стояла, кто её вносил, списывали ли её. Поэтому «удалить» —
    это статус: в остатке её больше нет, а история цела и удаление отменяемо.
    Со склада района бутылка уходит этой же минутой (qr_lives,
    stock_routes._life_book).
    Прежний статус запоминаем в `was`, иначе возврат сделает активной бутылку,
    которая была списана.

    Возвращает запись ДО удаления или None, если такой в реестре нет."""
    db = _db_or_none()
    if db is None: return None
    from pymongo import ReturnDocument
    d = await db.qr_codes.find_one_and_update(
        {"_id": code, "status": {"$ne": "deleted"}},
        [{"$set": {"was": {"$ifNull": ["$was", "$status"]}, "status": "deleted",
                   "del_at": at, "del_by": by}}],
        return_document=ReturnDocument.BEFORE)
    if d:
        d["code"] = d.pop("_id")
    try:
        import stock_routes as _sr
        _sr.base_drop()          # код ушёл/вернулся — склад и долг считать заново
    except Exception:
        pass
    return d


async def qr_drop_undo(code: str) -> bool:
    """Вернуть бутылку в реестр — тем статусом, с каким её убирали."""
    db = _db_or_none()
    if db is None: return False
    d = await db.qr_codes.find_one({"_id": code, "status": "deleted"}, {"was": 1, "del_at": 1})
    if not d: return False
    # Условие — то самое удаление: пока читали, код могли вернуть или убрать заново.
    r = await db.qr_codes.update_one(
        {"_id": code, "status": "deleted", "del_at": d.get("del_at")},
        {"$set": {"status": d.get("was") or "active"}, "$unset": {"was": "", "del_at": "", "del_by": ""}})
    try:
        import stock_routes as _sr
        _sr.base_drop()          # код ушёл/вернулся — склад и долг считать заново
    except Exception:
        pass
    return bool(r.modified_count)


async def qr_relabel_mark(code: str, mark: dict) -> bool:
    """Отметка «наименование сменили» у кода, который только что убрали и
    внесли другой позицией одним сканом (qr_routes.handle_relabel).

    Склад отметку не читает: смена наименования — это удаление и внесение, и
    считаются они как всегда (qr_lives). Отметка нужна истории («смена
    наименования» вместо «внесена заново»), повторному запросу (тот же ответ,
    а не вторая смена) и письму владельцу. Она — про нынешнюю жизнь кода:
    life — её момент возврата (re_at), а у кода, занявшего остаток приёмки
    (qr_reuse), — момент записи (at); убрали и внесли снова — момент другой,
    и прежняя отметка к новой жизни не относится."""
    db = _db_or_none()
    if db is None: return False
    r = await db.qr_codes.update_one({"_id": code, "status": "active"}, {"$set": {"relabel": mark}})
    return bool(r.matched_count)


def _qr_life(code: str, d: dict, snap: dict | None) -> dict:
    """Одна жизнь кода — от внесения до удаления — по его записи d. snap —
    снимок возврата (qr_readds), если эта жизнь началась возвратом убранного."""
    moves = [{"from": m.get("from") or "", "to": m.get("to") or "", "at": _dt_utc(m.get("at")),
              "tid": str(m.get("transfer") or "")}
             for m in (d.get("moves") or [])[int((snap or {}).get("moves") or 0):]]
    src = str(d.get("src") or "")
    q = _qn(d.get("qty") or 1) or 1                  # сама бутылка; приход старого кода пива — коробка
    home = ((snap.get("district") if snap else d.get("origin"))
            or (moves[0]["from"] if moves else d.get("district")) or "")
    start = _dt_utc(d.get("re_at") if snap else d.get("at"))
    return {"code": code, "back": bool(snap), "src": src, "re_src": str(d.get("re_src") or ""),
            "pid": d.get("product_id") or "", "name": d.get("product_name") or "",
            "label": d.get("label") or "", "unit": float(q), "home": home,
            "qty": float(q + (_qn(d.get("intake_extra") or 0) if src == "intake" else 0)),
            "start": start or datetime.min.replace(tzinfo=timezone.utc),
            "end": (_dt_utc(d.get("del_at")) or start) if d.get("status") == "deleted" else None,
            "at_end": d.get("district") or "", "was": str(d.get("was") or ""),
            "moves": moves, "found": dict(d.get("found") or {}),
            "supply_id": str(d.get("supply_id") or ""), "driver": str(d.get("driver") or ""),
            "by": (d.get("re_by") if snap else d.get("by")) or 0, "del_by": d.get("del_by") or 0,
            "next": None}


async def qr_lives(since=None, codes=None) -> dict:
    """{код: [жизнь, …]} — всё, что было с кодами, которые убирали из реестра,
    вносили заново или занимали приёмкой; старшая жизнь первой.

    Владелец, 20 дек 2026: «почему удалить qr код бутылки не списывает бутылку
    со склада», «а внести товар добавлял на склад, все как и должно быть».
    Значит, складу мало знать, какой код сейчас: удаление — минус в свою
    минуту, возврат — плюс в свою, каждое под тем названием и в том районе,
    где это было. Нынешнее состояние лежит в самой записи, прежнее — в снимке
    возврата (qr_readds.prev) или в записи, которую заняла приёмка
    (reused.prev); отсюда цепочка.

    since — только коды, с которыми что-то было с этого момента (у остальных
    последняя жизнь кончилась или началась раньше); codes — только эти.
    Удаление без даты поставить некуда — такой записи склад не видит."""
    db = _db_or_none()
    if db is None or (codes is not None and not codes): return {}
    if since is None:
        был = [{"status": "deleted", "del_at": {"$ne": None}}, {"re_at": {"$exists": True}},
               {"reused": {"$exists": True}}]
    else:
        с = since - timedelta(seconds=1)
        был = [{"status": "deleted", "del_at": {"$gte": с}},
               {"re_at": {"$gte": с.astimezone(timezone.utc).isoformat()}},
               {"reused.at": {"$gte": с}}]
    q: dict = {"$or": был}
    if codes is not None:
        q["_id"] = {"$in": [str(c) for c in codes]}
    docs = await db.qr_codes.find(q).to_list(length=20000)
    if not docs: return {}
    snaps = {s["_id"]: s for s in await db.qr_readds.find(
        {"code": {"$in": [d["_id"] for d in docs]}}).to_list(length=20000)}
    out = {}
    for d in docs:
        code, chain, cur = str(d["_id"]), [], d
        for _ in range(60):
            snap = snaps.get(f"{code}|{cur.get('re_at')}") if cur.get("re_at") else None
            chain.append(_qr_life(code, cur, snap))
            cur = snap.get("prev") if snap else (cur.get("reused") or {}).get("prev")
            if not cur:
                break
        chain.reverse()
        for a, b in zip(chain, chain[1:]):
            a["next"] = b["start"]
            a["end"] = a["end"] or b["start"]        # прежняя жизнь всегда кончилась удалением
        out[code] = chain
    return out


async def qr_deleted_of(codes) -> dict:
    """{код: запись} — какие из этих кодов сейчас убраны из реестра."""
    db = _db_or_none()
    codes = [str(c) for c in codes or () if c]
    if db is None or not codes: return {}
    rows = await db.qr_codes.find({"_id": {"$in": codes}, "status": "deleted"},
                                  {"del_at": 1, "district": 1, "moves": 1}).to_list(length=len(codes))
    return {str(r["_id"]): r for r in rows}


async def qr_seen_in_checks(code: str, limit: int = 20) -> list:
    """Где эта бутылка попадалась в проверках у водителей."""
    db = _db_or_none()
    if db is None: return []
    out = []
    cur = db.qr_checks.find({"items.code": code}, {"_id": 0, "at": 1, "driver": 1,
                                                  "district": 1, "items": 1,
                                                  "by": 1, "by_name": 1}
                            ).sort("at", -1).limit(limit)
    async for d in cur:
        it = next((x for x in (d.get("items") or []) if x.get("code") == code), {})
        out.append({"at": d.get("at"), "driver": d.get("driver") or "",
                    "district": d.get("district") or "",
                    "by": d.get("by"), "by_name": d.get("by_name") or "",
                    "verdict": it.get("verdict") or ""})
    return out


async def qr_seen_in_audits(code: str, limit: int = 20) -> list:
    """Где эта бутылка попадалась в ревизии проходом."""
    db = _db_or_none()
    if db is None: return []
    cur = db.audit_scans.find({"code": code}, {"_id": 0, "day": 1, "district": 1,
                                               "at": 1}).sort("day", -1).limit(limit)
    return await cur.to_list(length=limit)


async def qr_stats() -> dict:
    db = _db_or_none()
    if db is None: return {}
    cur = db.qr_codes.aggregate([{"$group": {"_id": "$status", "n": {"$sum": 1}}}])
    return {d["_id"]: d["n"] for d in await cur.to_list(length=20)}


async def qr_by_product() -> list:
    """Сколько бутылок записано по каждой позиции — это и есть остаток в штуках."""
    db = _db_or_none()
    if db is None: return []
    cur = db.qr_codes.aggregate([
        {"$match": {"status": "active"}},
        {"$group": {"_id": "$product_id",
                    "name": {"$first": "$product_name"},
                    "n": {"$sum": 1},
                    "last": {"$max": "$at"}}},
        {"$sort": {"n": -1}},
    ])
    rows = await cur.to_list(length=500)
    return [{"product_id": r["_id"], "name": r.get("name") or r["_id"],
             "count": r["n"], "last": str(r.get("last") or "")} for r in rows]


async def qr_since_by_district() -> dict:
    """С какого момента на каждой точке ведётся реестр — первый её код."""
    db = _db_or_none()
    if db is None: return {}
    cur = db.qr_codes.aggregate([{"$group": {"_id": "$district", "at": {"$min": "$at"}}}])
    return {d["_id"]: d["at"] for d in await cur.to_list(length=50) if d["_id"] and d["at"]}


async def qr_consumed(since: dict) -> dict:
    """Сколько с тех пор продано и списано на каждой точке.

    Реестр знает, что бутылку внесли, и не знает, что её увезли: на доставке
    коды никто не сканирует. Поэтому «продано» считаем не по кодам, а по
    доставленным заказам — тем же способом, что и остаток на складе. Иначе в
    реестре вечно стоит число, которое было верным один день."""
    db = _db_or_none()
    out = {k: {"sold": 0, "written": 0} for k in (since or {})}
    if db is None or not since:
        return out
    lo = min(since.values())
    lo_iso = lo.isoformat() if hasattr(lo, "isoformat") else str(lo)
    cur = db.orders.find({"timestamp": {"$gte": lo_iso}, "status": "delivered",
                          "test": {"$ne": True}},
                         {"_id": 0, "timestamp": 1, "office_id": 1, "items": 1})
    for o in await cur.to_list(length=None):
        oid = o.get("office_id") or ""
        if oid not in out:
            continue
        ts = str(o.get("timestamp") or "")
        s = since[oid]
        s_iso = s.isoformat() if hasattr(s, "isoformat") else str(s)
        if ts < s_iso:
            continue
        out[oid]["sold"] += sum(int(i.get("qty") or 0) for i in (o.get("items") or []))
    for district, dt in since.items():
        cur = db.writeoffs.aggregate([
            # Списанное сканом здесь не считаем: та бутылка уже вышла из
            # реестра сменой статуса, и второй раз её вычитать нельзя.
            {"$match": {"district": district, "at": {"$gte": dt}, **WRITEOFF_COUNTED,
                        "code": {"$in": [None, ""]}}},
            {"$group": {"_id": None, "n": {"$sum": "$qty"}}}])
        rows = await cur.to_list(length=1)
        out[district]["written"] = int((rows[0]["n"] if rows else 0) or 0)
    return out


# ── ревизия сканированием ───────────────────────────────────────────────────
# Проход по полке камерой: каждая бутылка отмечается своим кодом. Отсюда
# берётся факт — сколько штук позиции на точке лежит на самом деле, — а всё,
# чего камера не увидела, остаётся недостачей.
#
# Ключ записи — район, день и сам код. Двойной скан одной бутылки физически не
# может дать двойку в остатке: вторая запись с тем же ключом не вставится.
# Проверять это отдельно нельзя — посчитанная дважды бутылка в базе выглядит
# точно так же, как настоящая, и найти её потом не по чему.

def _audit_key(district: str, day: str, code: str) -> str:
    return f"{district}:{day}:{code}"


# Ревизия водителя — отдельная от ревизии старшего (владелец, 20 дек 2026:
# «ревизия водителей не должна влиять на склад никаким образом. Она просто
# должна оповещать старшего, что ревизия была проведена»). Ключ у неё свой —
# день с номером через d: «2026-12-20.d01», — и по ключу же выбирается, где она
# лежит: driver_audits, driver_audit_scans, driver_audit_scans_dropped. Поэтому
# функции ниже, которые получают (район, ключ), работают с обеими, а всё, что
# читает ревизии без ключа, — склад, история, «Решения по ревизиям», идущие и
# незавершённые, наклейки — ревизий водителей не видит вовсе.
def audit_is_driver(key) -> bool:
    """Ключ ревизии водителя: «2026-12-20.d01»."""
    return str(key or "")[10:12] == ".d"


def _audits_of(db, key):
    return db.driver_audits if audit_is_driver(key) else db.stock_audits


def _scans_of(db, key):
    return db.driver_audit_scans if audit_is_driver(key) else db.audit_scans


def _scans_off(db, key):
    return db.driver_audit_scans_dropped if audit_is_driver(key) else db.audit_scans_dropped


async def audit_scan_add(district: str, day: str, code: str, doc: dict) -> bool:
    """Записать бутылку в проход. False — эту уже сканировали сегодня."""
    db = _db_or_none()
    if db is None: return False
    try:
        await _scans_of(db, day).insert_one({
            "_id": _audit_key(district, day, code), "district": district,
            "day": day, "code": code, **doc})
        return True
    except DuplicateKeyError:
        return False


async def audit_scan_rid(district: str, day: str, code: str) -> str:
    """Метка скана, которым эту бутылку записали в проход (rid): по ней сервер
    узнаёт повтор того же скана с телефона. Скана нет или он без метки — пусто."""
    db = _db_or_none()
    if db is None: return ""
    s = await _scans_of(db, day).find_one({"_id": _audit_key(district, day, code)}, {"rid": 1})
    return str((s or {}).get("rid") or "")


async def audit_scan_update(district: str, day: str, code: str, fields: dict) -> bool:
    """Поправить вердикт скана: код, которого в реестре не было, внесли —
    теперь это бутылка с позицией, и в счёт прохода она входит."""
    db = _db_or_none()
    if db is None: return False
    r = await _scans_of(db, day).update_one({"_id": _audit_key(district, day, code)},
                                        {"$set": dict(fields)})
    return bool(r.matched_count)


async def audit_scan_del(district: str, day: str, code: str) -> bool:
    """Убрать последний скан — тот, что человек только что сделал зря."""
    db = _db_or_none()
    if db is None: return False
    r = await _scans_of(db, day).delete_one({"_id": _audit_key(district, day, code)})
    return bool(r.deleted_count)


# Подходы ревизии (владелец, 1 окт 2026: старший сканирует подходами — 10–15
# бутылок, возвращается к списку — и хочет видеть, сколько было в последнем и
# в предыдущих). Подход — это один заход в сканер: приложение метит свои сканы
# одной меткой `ses`. У сканов без метки (старые ревизии, старая версия
# приложения) подходы восстанавливаются по паузам: тишина дольше трёх минут
# или другой человек — значит, новый подход.
AUDIT_SES_GAP = 180


async def audit_sessions(district: str, day: str, own=()) -> list:
    """Подходы ревизии, новые сверху: номер, с и по, кто, сколько кодов, сколько
    единиц и какими позициями. Пустых подходов не бывает — их делают сканы.

    Бутылка с чужого района — отдельной строкой той же позиции:
    {…, home: район, codes: {код: единиц}} (владелец, 20 дек 2026: «в 19-м
    подходе отсканировали Black Label, но это какой?»). own — чужие коды,
    которые ревизия считает наравне со своими (stock_routes._audit_held):
    они остаются в общей строке."""
    db = _db_or_none()
    if db is None: return []
    rows = await _scans_of(db, day).find({"district": district, "day": day}) \
                               .sort("at", 1).to_list(length=20000)
    out, cur = [], None
    for r in rows:
        at = r.get("at")
        if isinstance(at, datetime) and at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        ses, by = str(r.get("ses") or ""), r.get("by")
        новый = cur is None
        if cur is not None:
            if ses or cur["ses"]:
                новый = ses != cur["ses"]
            else:
                пауза = (at - cur["_to"]).total_seconds() if isinstance(at, datetime) and cur["_to"] else 0
                новый = пауза > AUDIT_SES_GAP or by != cur["_by"]
        if новый:
            cur = {"ses": ses, "_by": by, "by_name": r.get("by_name") or "", "from": at, "_to": at,
                   "n": 0, "qty": 0.0, "odd": 0, "_items": {}}
            out.append(cur)
        cur["_to"] = at
        cur["n"] += 1
        if r.get("verdict") != "ok":
            cur["odd"] += 1
        if r.get("product_id"):
            q = float(r.get("qty") or 1)
            cur["qty"] += q
            pid, code, home = r["product_id"], str(r.get("code") or ""), str(r.get("home") or "")
            чужая = code not in own and (r.get("verdict") == "other" or home not in ("", district))
            it = cur["_items"].setdefault((pid, home if чужая else None), {
                "id": pid, "name": r.get("product_name") or "", "qty": 0.0,
                **({"home": home, "codes": {}} if чужая else {})})
            it["qty"] += q
            if чужая:
                it["codes"][code] = q
    res = []
    for i, c in enumerate(out, 1):
        # Порядок — по общему числу позиции в подходе, вместе с чужими.
        всего: dict = {}
        for it in c["_items"].values():
            всего[it["id"]] = всего.get(it["id"], 0.0) + it["qty"]
        res.append({"no": i, "id": c["ses"] or f"auto{i}", "from": c["from"], "to": c["_to"],
                    "by_name": c["by_name"], "n": c["n"], "qty": c["qty"], "odd": c["odd"],
                    "items": sorted(c["_items"].values(), key=lambda x: (-всего[x["id"]], x["name"]))})
    return res[::-1]


async def audit_scans_archive(district: str, day: str, stamp: str) -> int:
    """Сканы отменённого захода — в архив (audit_scans_dropped), чтобы новая
    ревизия того же района и дня началась с нуля. Не стираем: под заходом
    бывают сотни сканов, и по ним потом разбирают, что именно считали."""
    db = _db_or_none()
    if db is None: return 0
    rows = await _scans_of(db, day).find({"district": district, "day": day}).to_list(length=20000)
    if not rows:
        return 0
    for r in rows:
        r["src_id"] = r.pop("_id"); r["dropped"] = stamp
    await _scans_off(db, day).insert_many(rows)
    await _scans_of(db, day).delete_many({"district": district, "day": day})
    return len(rows)


async def audit_foreign_tail(district: str, day: str, home: str, limit: int = 2000) -> list:
    """Хвост прохода: последние сканы подряд с вердиктом «другой район» и
    одним и тем же районом home — [код, …], от свежего к старому. Первый же
    скан другого вида хвост обрывает. Так узнают, что считают чужую полку:
    бутылки одного чужого района идут под камеру одна за другой."""
    db = _db_or_none()
    if db is None or not home: return []
    out = []
    async for s in _scans_of(db, day).find({"district": district, "day": day},
                                       {"code": 1, "verdict": 1, "home": 1}) \
                                 .sort("at", -1).limit(int(limit)):
        if (s.get("verdict") or "") != "other" or (s.get("home") or "") != home:
            break
        out.append(str(s.get("code") or ""))
    return out


async def audit_scans_archive_codes(district: str, day: str, codes: list, stamp: str,
                                    why: str = "") -> int:
    """Убрать из прохода названные сканы — в тот же архив, что сканы
    отменённого захода (audit_scans_dropped), не стирая. Сколько убрано."""
    db = _db_or_none()
    if db is None or not codes: return 0
    ids = [_audit_key(district, day, c) for c in codes]
    rows = await _scans_of(db, day).find({"_id": {"$in": ids}}).to_list(length=len(ids))
    if not rows:
        return 0
    for r in rows:
        r["src_id"] = r.pop("_id"); r["dropped"] = stamp
        if why:
            r["dropped_why"] = why
    await _scans_off(db, day).insert_many(rows)
    await _scans_of(db, day).delete_many({"_id": {"$in": [r["src_id"] for r in rows]}})
    return len(rows)


async def audit_scans_at(keys) -> dict:
    """{(район, день, код): {at, pid, verdict, qty}} — видела ли камера ревизии
    эти коды: по ключам прохода, без чтения всех его сканов."""
    db = _db_or_none()
    keys = list(keys or ())
    if db is None or not keys: return {}
    out = {}
    for водителя in (False, True):
        свои = [k for k in keys if audit_is_driver(k[1]) == водителя]
        if not свои:
            continue
        async for s in _scans_of(db, свои[0][1]).find(
                {"_id": {"$in": [_audit_key(*k) for k in свои]}},
                {"district": 1, "day": 1, "code": 1, "at": 1, "product_id": 1, "verdict": 1, "qty": 1}):
            out[(s.get("district"), s.get("day"), str(s.get("code") or ""))] = {
                "at": _dt_utc(s.get("at")), "pid": s.get("product_id") or "",
                "verdict": s.get("verdict") or "", "qty": _qn(s.get("qty") or 1) or 1}
    return out


async def audit_scans_gone(district: str, day: str, codes=None) -> list:
    """Сканы прохода, ушедшие в архив вместе с удалённым кодом
    (audit_scans_archive_codes с причиной deleted), — их возвращают, когда код
    вернули."""
    db = _db_or_none()
    if db is None or (codes is not None and not codes): return []
    q = {"district": district, "day": day, "dropped_why": "deleted"}
    if codes is not None:
        q["code"] = {"$in": list(codes)}
    return await _scans_off(db, day).find(q).sort("at", 1).to_list(length=5000)


async def audit_scan_back(rec: dict, fields: dict) -> bool:
    """Скан из архива — обратно в проход, в свою минуту, с нынешними позицией
    и вердиктом (fields). Код за это время отсканировали заново — правим тот
    скан, а архивный больше не нужен. True — скан в проходе."""
    db = _db_or_none()
    if db is None or not rec or not rec.get("src_id"): return False
    doc = {k: v for k, v in rec.items() if k not in ("_id", "src_id", "dropped", "dropped_why")}
    try:
        await _scans_of(db, rec.get("day")).insert_one({**doc, **fields, "_id": rec["src_id"]})
    except DuplicateKeyError:
        await _scans_of(db, rec.get("day")).update_one({"_id": rec["src_id"]}, {"$set": dict(fields)})
    await _scans_off(db, rec.get("day")).delete_one({"_id": rec["_id"]})
    return True


async def audits_open() -> list:
    """Идущие ревизии: начаты, не завершены и не отменены — за любой день."""
    db = _db_or_none()
    if db is None: return []
    return await db.stock_audits.find(
        {"started_at": {"$nin": [None, ""]}, "finished_at": {"$exists": False},
         "dropped_at": {"$exists": False}}, {"_id": 0}).to_list(length=100)


async def audit_scan_counts(district: str, day: str) -> dict:
    """{позиция: сколько бутылок увидела камера}. Чужие коды сюда не попадают:
    у них нет позиции, и приписать их некуда."""
    db = _db_or_none()
    if db is None: return {}
    cur = _scans_of(db, day).aggregate([
        {"$match": {"district": district, "day": day, "product_id": {"$ne": ""}}},
        {"$group": {"_id": "$product_id", "n": {"$sum": QR_QTY}}}])
    return {d["_id"]: _qn(d["n"]) for d in await cur.to_list(length=800) if d["_id"]}


async def audit_scan_spans(district: str, day: str) -> dict:
    """{позиция: (первый скан, последний скан)} — когда её считали.

    Ревизия — не мгновение, а часы: к одной полке человек подошёл в шесть
    вечера, к другой в девять. Сравнивать обе с остатком «сейчас» нельзя —
    ночная продажа превратится в излишек, а утренняя поставка в недостачу.
    Первый скан — момент, когда позицию посчитали; последний — до какого
    момента её ещё считали (см. stock_routes._gone_after)."""
    db = _db_or_none()
    if db is None: return {}
    cur = _scans_of(db, day).aggregate([
        {"$match": {"district": district, "day": day, "product_id": {"$ne": ""}}},
        {"$group": {"_id": "$product_id", "at": {"$min": "$at"}, "last": {"$max": "$at"}}}])
    out = {}
    for d in await cur.to_list(length=800):
        at, last = d.get("at"), d.get("last")
        if d["_id"] and isinstance(at, datetime):
            if not isinstance(last, datetime):
                last = at
            out[d["_id"]] = (at if at.tzinfo else at.replace(tzinfo=timezone.utc),
                             last if last.tzinfo else last.replace(tzinfo=timezone.utc))
    return out


async def audit_scan_times(district: str, day: str) -> dict:
    """{позиция: когда её начали считать} — первый скан каждой позиции."""
    return {pid: span[0] for pid, span in (await audit_scan_spans(district, day)).items()}


async def audit_scan_marks(district: str, day: str) -> dict:
    """{код: {at, pid, verdict, home, qty}} — что и когда увидела камера этой
    ревизии, по коду. Нужно, чтобы отличить бутылку, которая уже в счёте
    прохода, от той, которую камера не видела (stock_routes._audit_drift)."""
    db = _db_or_none()
    if db is None: return {}
    out = {}
    async for s in _scans_of(db, day).find(
            {"district": district, "day": day},
            {"_id": 0, "code": 1, "at": 1, "product_id": 1, "verdict": 1, "home": 1, "qty": 1}):
        at = s.get("at")
        if isinstance(at, datetime) and at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        out[str(s.get("code") or "")] = {
            "at": at if isinstance(at, datetime) else None,
            "pid": s.get("product_id") or "", "verdict": s.get("verdict") or "",
            "home": s.get("home") or "", "qty": _qn(s.get("qty") or 1) or 1}
    return out


async def audit_scan_others(district: str, day: str) -> dict:
    """{код: (позиция, единиц)} — бутылки с кодом другого района, которые
    камера ревизии района за этот день видела здесь и посчитала в снимок
    (вердикт other, stock_routes._audit_held)."""
    db = _db_or_none()
    if db is None: return {}
    out = {}
    async for s in _scans_of(db, day).find(
            {"district": district, "day": day, "verdict": "other", "product_id": {"$nin": [None, ""]}},
            {"_id": 0, "code": 1, "product_id": 1, "qty": 1}):
        out[str(s.get("code") or "")] = (s.get("product_id") or "", _qn(s.get("qty") or 1) or 1)
    out.pop("", None)
    return out


async def audit_scan_seen(district: str, day: str, code: str) -> bool:
    """Видела ли камера ревизии района за этот день бутылку с этим кодом
    (с позицией — то есть посчитала её в снимок)."""
    db = _db_or_none()
    if db is None or not code: return False
    return bool(await db.audit_scans.find_one(
        {"district": district, "day": day, "code": code, "product_id": {"$nin": [None, ""]}},
        {"_id": 1}))


async def income_codes(district: str, since) -> list:
    """Коды, которыми товар встал на склад района после момента since:
    приёмка (src intake) и «внести новый товар» (src new, не наклейки на
    ревизии) — [{code, pid, at, qty, src}], по времени. То же, что
    intake_since и qr_manual_events считают суммой, но поимённо: ревизии надо
    знать про каждый код, видела ли его камера. Коды, которые убирали или
    вносили заново, — отдельно (stock_routes._audit_income)."""
    db = _db_or_none()
    if db is None or not since: return []
    out = []
    async for d in db.qr_codes.find(
            {"at": {"$gt": since}, **QR_CALM,
             "$and": [
                 {"$or": [{"origin": district}, {"origin": {"$exists": False}, "district": district}]},
                 {"$or": [{"src": "intake"}, {"src": "new", "found": {"$exists": False}}]}]},
            {"product_id": 1, "at": 1, "qty": 1, "intake_extra": 1, "src": 1}):
        pid, at = d.get("product_id") or "", d.get("at")
        if not pid or not isinstance(at, datetime):
            continue
        q = _qn(d.get("qty") or 1) or 1
        if d.get("src") == "intake":
            q += _qn(d.get("intake_extra") or 0)
        out.append({"code": str(d.get("_id") or ""), "pid": pid, "src": d.get("src") or "",
                    "at": at if at.tzinfo else at.replace(tzinfo=timezone.utc), "qty": q})
    out.sort(key=lambda e: e["at"])
    return out


async def writeoff_rows(district: str, since) -> list:
    """Списания района после момента — [{at, pid, qty, code}], без недостач
    ревизии (src=audit): те уже в её пересчёте. То же, что writeoff_events, но
    с кодом бутылки, если списывали сканом."""
    db = _db_or_none()
    if db is None or not since: return []
    out = []
    async for w in db.writeoffs.find(
            {"district": district, "at": {"$gt": since}, "src": {"$ne": "audit"},
             **WRITEOFF_COUNTED}, {"_id": 0, "item": 1, "at": 1, "qty": 1, "code": 1}):
        pid, at = w.get("item") or "", w.get("at")
        if not pid or not isinstance(at, datetime):
            continue
        out.append({"pid": pid, "code": str(w.get("code") or ""), "qty": _qn(w.get("qty") or 0),
                    "at": at if at.tzinfo else at.replace(tzinfo=timezone.utc)})
    out.sort(key=lambda e: e["at"])
    return out


async def intake_events(district: str, since) -> dict:
    """{позиция: [(момент, единиц), …]} — приёмка по кодам после момента.
    То же, что intake_since, но со временем: ревизии нужно знать, приехала
    бутылка до того, как полку посчитали, или после."""
    db = _db_or_none()
    if db is None or not since: return {}
    out: dict = {}
    async for d in db.qr_codes.find(
            {"src": "intake", "at": {"$gt": since},
             "$or": [{"origin": district}, {"origin": {"$exists": False}, "district": district}]},
            {"_id": 0, "product_id": 1, "at": 1, "qty": 1, "intake_extra": 1}):
        pid, at = d.get("product_id") or "", d.get("at")
        if not pid or not isinstance(at, datetime):
            continue
        q = (_qn(d.get("qty") or 1) or 1) + _qn(d.get("intake_extra") or 0)
        out.setdefault(pid, []).append((at if at.tzinfo else at.replace(tzinfo=timezone.utc), q))
    for ev in out.values():
        ev.sort(key=lambda e: e[0])
    return out


async def writeoff_events(district: str, since) -> dict:
    """{позиция: [(момент, единиц), …]} — списания после момента, со временем.
    Недостачу самой ревизии (src=audit) не берём: она уже в её пересчёте."""
    db = _db_or_none()
    if db is None or not since: return {}
    out: dict = {}
    async for w in db.writeoffs.find(
            {"district": district, "at": {"$gt": since}, "src": {"$ne": "audit"},
             **WRITEOFF_COUNTED}, {"_id": 0, "item": 1, "at": 1, "qty": 1}):
        pid, at = w.get("item") or "", w.get("at")
        if not pid or not isinstance(at, datetime):
            continue
        out.setdefault(pid, []).append(
            (at if at.tzinfo else at.replace(tzinfo=timezone.utc), _qn(w.get("qty") or 0)))
    for ev in out.values():
        ev.sort(key=lambda e: e[0])
    return out


async def writeoffs_of_codes(codes) -> dict:
    """{код: [{wid, at, decided, counted}]} — списания этих бутылок сканом, без
    недостач ревизии. counted — уже вычтено со склада (WRITEOFF_COUNTED),
    decided — когда согласовали, pending — ещё ждёт решения."""
    db = _db_or_none()
    codes = [str(c) for c in codes or () if c]
    if db is None or not codes: return {}
    out: dict = {}
    async for w in db.writeoffs.find({"code": {"$in": codes}, "src": {"$ne": "audit"}},
                                     {"code": 1, "at": 1, "decided_at": 1, "state": 1}):
        out.setdefault(str(w.get("code")), []).append({
            "wid": str(w["_id"]), "at": _dt_utc(w.get("at")), "decided": _dt_utc(w.get("decided_at")),
            "pending": w.get("state") == "pending",
            "counted": (w.get("state") or "") not in ("pending", "no")})
    return out


async def writeoff_waiting(district: str) -> list:
    """Списания района, ждущие решения, — [{wid, pid, qty, at, code, src,
    order_id}], без недостач ревизии. Со склада они ещё не вычтены
    (WRITEOFF_COUNTED), а разбитую бутылку камера ревизии не видит
    (stock_routes._audit_waiting)."""
    db = _db_or_none()
    if db is None or not district: return []
    out = []
    async for w in db.writeoffs.find(
            {"district": district, "state": "pending", "src": {"$ne": "audit"}},
            {"_id": 1, "item": 1, "at": 1, "qty": 1, "code": 1, "src": 1, "order_id": 1}):
        pid, at = w.get("item") or "", w.get("at")
        if not pid or not isinstance(at, datetime):
            continue
        out.append({"wid": str(w["_id"]), "pid": pid, "qty": _qn(w.get("qty") or 0),
                    "at": at if at.tzinfo else at.replace(tzinfo=timezone.utc),
                    "code": str(w.get("code") or ""), "src": str(w.get("src") or ""),
                    "order_id": str(w.get("order_id") or "")})
    out.sort(key=lambda e: e["at"])
    return out


async def audit_scan_odd(district: str, day: str, limit: int = 60) -> list:
    """Всё, на что стоит посмотреть глазами: коды не из реестра, бутылки с
    чужой точки и уже списанные. Каждая такая — вопрос, а не ошибка скана."""
    db = _db_or_none()
    if db is None: return []
    cur = _scans_of(db, day).find({"district": district, "day": day,
                               "verdict": {"$ne": "ok"}}).sort("at", -1).limit(limit)
    return await cur.to_list(length=limit)


async def audit_scan_stats(district: str, day: str) -> dict:
    db = _db_or_none()
    if db is None: return {"total": 0, "odd": 0, "at": ""}
    total = await _scans_of(db, day).count_documents({"district": district, "day": day})
    odd = await _scans_of(db, day).count_documents(
        {"district": district, "day": day, "verdict": {"$ne": "ok"}})
    last = await _scans_of(db, day).find({"district": district, "day": day}) \
                               .sort("at", -1).limit(1).to_list(length=1)
    return {"total": int(total), "odd": int(odd),
            "at": str((last[0].get("at") if last else "") or "")}


async def audit_scan_clear(district: str, day: str) -> int:
    """Начать проход заново. Нужно, когда посреди ревизии стало ясно, что
    считали не ту полку: дочищать по одной бутылке — не вариант."""
    db = _db_or_none()
    if db is None: return 0
    r = await _scans_of(db, day).delete_many({"district": district, "day": day})
    return int(r.deleted_count)


async def audit_scan_codes(district: str, day: str) -> list:
    """Все бутылки прохода с вердиктом: по ним излишек разбирают поштучно —
    чужую перевозят сюда, списанную возвращают в остаток."""
    db = _db_or_none()
    if db is None: return []
    cur = _scans_of(db, day).find({"district": district, "day": day},
                              {"_id": 0, "code": 1, "product_id": 1, "verdict": 1,
                               "home": 1, "product_name": 1})
    return await cur.to_list(length=5000)


# ── ревизия: состояние по району и дню ──────────────────────────────────────
# Пересчёт (stock_counts) рождается только в конце ревизии: до него он был бы
# документом без строк, а такой документ остальной учёт принял бы за
# «последний пересчёт» и увидел бы пустой склад. Поэтому «начата», «завершена»
# и решения по недостаче и излишку живут отдельно, здесь.

async def audit_get(district: str, day: str) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    return await _audits_of(db, day).find_one({"district": district, "day": day}, {"_id": 0})


async def audit_set(district: str, day: str, fields: dict) -> dict:
    """Дописать поля состояния ревизии. Возвращает документ целиком."""
    db = _db_or_none()
    if db is None: return {}
    from pymongo import ReturnDocument
    doc = await _audits_of(db, day).find_one_and_update(
        {"district": district, "day": day},
        {"$set": {**fields, "district": district, "day": day}},
        upsert=True, projection={"_id": 0}, return_document=ReturnDocument.AFTER)
    return doc or {}


async def audit_unset(district: str, day: str, fields: list) -> dict:
    """Снять поля состояния — так ревизия возвращается из «завершена» в «идёт»."""
    db = _db_or_none()
    if db is None: return {}
    from pymongo import ReturnDocument
    doc = await _audits_of(db, day).find_one_and_update(
        {"district": district, "day": day},
        {"$unset": {f: "" for f in fields}},
        projection={"_id": 0}, return_document=ReturnDocument.AFTER)
    return doc or {}


async def delete_stock_count(district: str, day: str) -> bool:
    """Стереть пересчёт дня — когда ревизию возобновили и снимок запишут заново."""
    db = _db_or_none()
    if db is None: return False
    r = await db.stock_counts.delete_one({"district": district, "day": day})
    return r.deleted_count > 0


async def qr_unrestore(code: str, status: str) -> bool:
    """Обратное qr_restore: возобновили ревизию — бутылка снова числится
    списанной (или проданной), как до внесения излишка."""
    db = _db_or_none()
    if db is None or status not in ("written", "sold"): return False
    r = await db.qr_codes.update_one(
        {"_id": code, "status": "active"},
        {"$set": {"status": status}, "$pop": {"restored": 1}})
    return r.matched_count > 0


def audit_day(key: str) -> str:
    """Учётные сутки ревизии по её ключу. Первая ревизия района за сутки
    лежит на самом дне («2026-12-06»), каждая следующая — на дне с номером
    («2026-12-06.02»): у неё свои сканы, свой снимок склада и свои решения.
    Событиям (списание, переезд, уведомление) нужен день без номера."""
    return str(key or "")[:10]


def _audit_idle(a: dict | None) -> bool:
    """Отменённый и не завершённый заход — «не начата»."""
    return bool((a or {}).get("dropped_at")) and not (a or {}).get("finished_at")


async def audit_docs(district: str, day: str) -> list:
    """Ревизии района за учётные сутки по порядку: первая, вторая, …"""
    db = _db_or_none()
    if db is None: return []
    day = audit_day(day)
    rows = await db.stock_audits.find(
        {"district": district, "day": {"$gte": day, "$lt": day + "/"}}, {"_id": 0}).to_list(length=200)
    return sorted(rows, key=lambda r: str(r.get("day") or ""))


def audit_pick(rows: list) -> dict | None:
    """Текущая из ревизий района за сутки: последняя по порядку. Отменённый
    заход в хвосте не в счёт — после отмены на экране снова прежняя ревизия."""
    rows = sorted(rows or [], key=lambda r: str(r.get("day") or ""))
    live = [r for r in rows if not _audit_idle(r)]
    return (live or rows or [None])[-1]


async def audit_newer(district: str, key: str) -> bool:
    """Считали ли район после этой ревизии: есть пересчёт или начатая (и не
    отменённая) ревизия с ключом позже."""
    db = _db_or_none()
    if db is None or not key: return False
    if await db.stock_counts.find_one({"district": district, "day": {"$gt": key}}, {"_id": 1}):
        return True
    async for a in db.stock_audits.find(
            {"district": district, "day": {"$gt": key}, "started_at": {"$nin": [None, ""]}},
            {"_id": 0, "dropped_at": 1, "finished_at": 1}):
        if not _audit_idle(a):
            return True
    return False


async def audits_by_day(day: str) -> dict:
    """{район: состояние} за день — для списка районов. Ревизий района за
    сутки бывает несколько (audit_day) — берётся текущая."""
    db = _db_or_none()
    if db is None: return {}
    day = audit_day(day)
    rows = await db.stock_audits.find(
        {"day": {"$gte": day, "$lt": day + "/"}}, {"_id": 0}).to_list(length=400)
    by: dict = {}
    for r in rows:
        by.setdefault(r.get("district"), []).append(r)
    return {d: audit_pick(v) for d, v in by.items()}


async def audits_unfinished(before_day: str, limit: int = 20) -> dict:
    """{район: ревизия} — начатые в прошлые дни и не завершённые.

    Ревизия привязана ко дню: начали вчера, не нажали «Завершить» — сегодня
    экран спрашивает сегодняшний день, и вчерашняя со всеми сканами исчезает
    с глаз (владелец, 23 сен 2026: «вчера проводилась ревизия, не завершена,
    сегодня исчезла — можешь вернуть, чтобы я её закончил»). Ничего не
    терялось: вот она. На район берём самую свежую.

    Брошенные (`dropped_at`) не показываем. Так бывает, когда район посчитали
    заново и довели до конца, а прежний заход остался висеть строкой «не
    завершена» и сбивал с толку (владелец, 25 сен 2026: «это неактуальная
    ревизия, которая ломает логику»). Сканы при этом остаются в базе: строку
    убираем с глаз, а не стираем — вернуть можно, сняв поле."""
    db = _db_or_none()
    if db is None: return {}
    rows = await db.stock_audits.find(
        {"day": {"$lt": before_day}, "finished_at": {"$exists": False},
         "dropped_at": {"$exists": False}},
        {"_id": 0}).sort("day", -1).limit(int(limit)).to_list(length=int(limit))
    out: dict = {}
    for r in rows:
        out.setdefault(r.get("district"), r)
    return out


async def audits_pending() -> list:
    """Завершённые, но не закрытые: недостача или излишек ждут решения."""
    db = _db_or_none()
    if db is None: return []
    return await db.stock_audits.find(
        {"finished_at": {"$exists": True}, "closed_at": {"$exists": False}},
        {"_id": 0}).to_list(length=100)


async def driver_audits_of(district: str, limit: int = 40) -> list:
    """Ревизии водителей района, свежие первыми (ключ растёт со временем), — без
    строк и разбора: по этому списку выбирают текущую, и читают его при каждом
    опросе вкладки «Товар»."""
    db = _db_or_none()
    if db is None or not district: return []
    return await db.driver_audits.find(
        {"district": district},
        {"_id": 0, "lines": 0, "short": 0, "over": 0, "back": 0, "held": 0, "result": 0}) \
        .sort("day", -1).limit(int(limit)).to_list(length=int(limit))


async def driver_audits_unseen() -> list:
    """Ревизии водителей, которые провели, а старший ещё не посмотрел: строки
    «Проверить саморевизию» в чек-листе STAR."""
    db = _db_or_none()
    if db is None: return []
    return await db.driver_audits.find(
        {"finished_at": {"$exists": True}, "closed_at": {"$exists": False}},
        {"_id": 0, "lines": 0, "back": 0, "held": 0, "result": 0}).to_list(length=100)


async def driver_audits_done(since: str, until: str, district: str = "") -> list:
    """Ревизии водителей, завершённые с since до until (ISO, UTC), по времени, —
    только кто и когда: проведена ли саморевизия недели (driver_audit.weekly_done)."""
    db = _db_or_none()
    if db is None: return []
    q = {"finished_at": {"$gte": since, "$lt": until}}
    if district:
        q["district"] = district
    return await db.driver_audits.find(
        q, {"_id": 0, "district": 1, "day": 1, "finished_at": 1, "finished_by_name": 1}) \
        .sort("finished_at", 1).to_list(length=200)


async def qr_restore(code: str, district: str, by: int, at) -> bool:
    """Вернуть в остаток бутылку, которая по бумагам ушла (списана, продана),
    а на полке нашлась ревизией. Активную не трогаем — ей и так хорошо."""
    db = _db_or_none()
    if db is None: return False
    r = await db.qr_codes.update_one(
        {"_id": code, "status": {"$in": ["written", "sold"]}},
        {"$set": {"status": "active", "district": district},
         "$unset": {"writeoff": "", "written_at": ""},
         "$push": {"restored": {"at": at, "by": by, "district": district}}})
    return r.matched_count > 0


async def qr_by_product_district(district: str) -> dict:
    """{позиция: сколько бутылок с кодами лежит на этой точке}."""
    db = _db_or_none()
    if db is None or not district: return {}
    cur = db.qr_codes.aggregate([
        {"$match": {"status": "active", "district": district}},
        {"$group": {"_id": "$product_id", "n": {"$sum": QR_QTY}}},
    ])
    return {d["_id"]: _qn(d["n"]) for d in await cur.to_list(length=500) if d["_id"]}


async def qr_by_product_district_all() -> dict:
    """{точка: {позиция: сколько бутылок}} — одним запросом по всем точкам.

    Список позиций во «Внести товар» показывает число рядом с каждой строкой, и
    это число про ТУ точку, на которой стоит человек. Общий счёт по всем точкам
    в этом месте — не сводка, а ошибка: на B3 показывалось то, что лежит на B4."""
    db = _db_or_none()
    if db is None: return {}
    cur = db.qr_codes.aggregate([
        {"$match": {"status": "active"}},
        {"$group": {"_id": {"d": "$district", "p": "$product_id"}, "n": {"$sum": QR_QTY}}},
    ])
    out = {}
    for r in await cur.to_list(length=5000):
        d, pid = (r["_id"] or {}).get("d"), (r["_id"] or {}).get("p")
        if not d or not pid: continue
        out.setdefault(d, {})[pid] = _qn(r["n"])
    return out


async def qr_added_since(since) -> dict:
    """Сколько бутылок завели на каждой точке с этого момента — «за смену».

    Считаем по времени записи, а не по статусу: снятая тем же днём бутылка
    (отмена скана) из счёта уходит, потому что её стирают, а не помечают.
    Время в базе бывает и датой, и строкой — спрашиваем обоими видами."""
    db = _db_or_none()
    if db is None: return {}
    iso = since.isoformat() if hasattr(since, "isoformat") else str(since)
    cur = db.qr_codes.aggregate([
        {"$match": {"status": {"$ne": "deleted"},
                    "$or": [{"at": {"$gte": since}}, {"at": {"$gte": iso}}]}},
        {"$group": {"_id": "$district", "n": {"$sum": QR_QTY}}},
    ])
    return {d["_id"]: _qn(d["n"]) for d in await cur.to_list(length=50) if d["_id"]}


async def qr_by_district() -> dict:
    """Сколько бутылок записано на каждой точке — для выбора точки."""
    db = _db_or_none()
    if db is None: return {}
    cur = db.qr_codes.aggregate([
        {"$match": {"status": "active"}},
        {"$group": {"_id": "$district", "n": {"$sum": QR_QTY}}},
    ])
    return {d["_id"]: _qn(d["n"]) for d in await cur.to_list(length=50) if d["_id"]}


async def qr_any(district: str) -> bool:
    """Есть ли на районе хоть одна бутылка с кодом: нет — камере считать нечего."""
    db = _db_or_none()
    if db is None: return False
    return bool(await db.qr_codes.find_one({"district": district, "status": "active"}, {"_id": 1}))


async def qr_count_product(product_id: str) -> int:
    db = _db_or_none()
    if db is None: return 0
    return await db.qr_codes.count_documents({"product_id": product_id,
                                              "status": "active"})


async def qr_last(limit: int = 20) -> list:
    db = _db_or_none()
    if db is None: return []
    cur = db.qr_codes.find({}).sort("at", -1).limit(limit)
    rows = await cur.to_list(length=limit)
    for r in rows:
        r["code"] = r.pop("_id")
        r["at"] = str(r.get("at") or "")
    return rows


async def qr_manual_events(district: str, since) -> dict:
    """{позиция: [момент, …]} — когда именно каждую бутылку внесли руками как
    новый товар (src=new) после момента since (None — за всё время). Моменты
    по порядку и всегда со знаком пояса: складу они нужны рядом с продажами,
    а продажа, случившаяся ДО внесения, внесённую бутылку списывать не
    должна. Коды, которые с тех пор убирали или вносили заново, здесь не в
    счёт (QR_CALM): их приход и расход — в qr_lives. Наклейки на ревизии
    (found, см. qr_mark_found) — тоже: та бутылка посчитана ревизией и лежит в
    её пересчёте."""
    db = _db_or_none()
    if db is None: return {}
    from datetime import datetime as _dt, timezone as _tz
    # По району внесения (origin): переехавшая сканом бутылка учтена переездом.
    q = {"src": "new", "found": {"$exists": False}, **QR_CALM,
         "$or": [{"origin": district}, {"origin": {"$exists": False}, "district": district}]}
    if since is not None:
        q["at"] = {"$gt": since}
    out = {}
    async for d in db.qr_codes.find(q, {"_id": 0, "product_id": 1, "at": 1, "qty": 1}):
        pid = d.get("product_id") or ""
        if not pid:
            continue
        qty = _qn(d.get("qty") or 1) or 1
        at = d.get("at")
        if isinstance(at, str):
            try:
                at = _dt.fromisoformat(at.replace("Z", "+00:00"))
            except ValueError:
                at = None
        if not isinstance(at, _dt):
            at = _dt.min.replace(tzinfo=_tz.utc)      # без момента — считаем самой ранней
        elif at.tzinfo is None:
            at = at.replace(tzinfo=_tz.utc)
        out.setdefault(pid, []).append((at, qty))
    for ats in out.values():
        ats.sort(key=lambda e: e[0])
    return out


async def qr_manual_since(district: str, since) -> dict:
    """{позиция: бутылок}, внесённых руками как новый товар после since —
    тот же счёт, что qr_manual_events, без моментов."""
    return {pid: len(ats) for pid, ats in (await qr_manual_events(district, since)).items()}


async def qr_mark_found(code: str, district: str, day: str, at) -> bool:
    """Наклейка на ревизии: код внесли руками к бутылке, которую камера уже
    видела в ревизии района (district, day). Бутылка — в счёте той ревизии и в
    её пересчёте, поэтому приходом код не считается: qr_manual_events его не
    видит (владелец, 4 ноя 2026). True — пометили сейчас.

    Ревизия водителя метку не ставит: пересчёта от неё нет, и бутылка без
    прихода пропала бы со склада."""
    db = _db_or_none()
    if db is None or audit_is_driver(day): return False
    r = await db.qr_codes.update_one(
        {"_id": code, "found": {"$exists": False}},
        {"$set": {"found": {"district": district, "day": day, "at": at}}})
    return bool(r.modified_count)


async def qr_unmark_found(code: str, district: str = "", day: str = "") -> bool:
    """Снять метку «наклейка на ревизии» (district/day — только метку этой
    ревизии; пусто — любую). True — метка была и снята."""
    db = _db_or_none()
    if db is None: return False
    q = {"_id": code, "found": {"$exists": True}}
    if district:
        q["found.district"] = district
    if day:
        q["found.day"] = day
    r = await db.qr_codes.update_one(q, {"$unset": {"found": ""}})
    return bool(r.modified_count)


async def qr_unfound_audit(district: str, day: str) -> int:
    """Снять метки ревизии района за день со всех кодов — заход отменили или
    проход начали заново: пересчёта от него не будет, и внесённые в его время
    бутылки снова обычный приход. Сколько кодов освобождено."""
    db = _db_or_none()
    if db is None: return 0
    r = await db.qr_codes.update_many({"found.district": district, "found.day": day},
                                      {"$unset": {"found": ""}})
    return int(r.modified_count)


async def audit_scans_of_code(district: str, code: str) -> list:
    """Сканы этого кода в ревизиях района — день и вердикт, свежие первыми."""
    db = _db_or_none()
    if db is None: return []
    cur = db.audit_scans.find({"district": district, "code": code},
                              {"_id": 0, "day": 1, "verdict": 1, "at": 1}).sort("day", -1)
    return await cur.to_list(length=50)


async def qr_history(since) -> tuple:
    """Что вносили и что убирали из реестра с какого-то момента — без самих
    кодов: истории нужны позиция, точка, кто и когда, а не номера."""
    db = _db_or_none()
    if db is None: return [], []
    f = {"_id": 0, "product_id": 1, "product_name": 1, "district": 1, "by": 1, "at": 1,
         "src": 1, "driver": 1, "supply_id": 1, "del_at": 1, "del_by": 1, "status": 1,
         "re_at": 1, "relabel": 1}
    added = await db.qr_codes.find({"at": {"$gte": since}}, f).to_list(length=50000)
    removed = await db.qr_codes.find({"del_at": {"$gte": since}}, f).to_list(length=50000)
    return added, removed


async def qr_readded_since(since) -> list:
    """Возвращённые в реестр после since (qr_readd) — для истории внесений:
    у бутылки с поставки время записи — время прихода, и сам возврат иначе
    нигде бы не показался. Момент возврата — строкой ISO (re_at).

    Сюда же — коды, у которых после since сменили наименование, а встали они
    в остаток приёмки (qr_reuse): возврата у такой записи нет, момент смены —
    в её отметке (relabel.at, тоже строкой ISO)."""
    db = _db_or_none()
    if db is None: return []
    iso = since.isoformat() if hasattr(since, "isoformat") else str(since)
    f = {"_id": 0, "product_id": 1, "product_name": 1, "district": 1, "at": 1,
         "re_at": 1, "re_by": 1, "re_from": 1, "src": 1, "relabel": 1}
    return await db.qr_codes.find({"$or": [{"re_at": {"$gte": iso}}, {"relabel.at": {"$gte": iso}}]},
                                  f).to_list(length=50000)


async def qr_lock_take(key: str, by: int, name: str, now, until):
    """Занять позицию на точке под пересчёт.

    Возвращает (заняли ли, кем занято). Атомарно: два человека жмут «считать
    Absolut на B2» в одну секунду, и без этого оба получили бы «да» — а потом
    посчитали бы одну полку дважды, каждый со своим числом."""
    db = _db_or_none()
    if db is None: return True, None
    from pymongo import ReturnDocument
    from pymongo.errors import DuplicateKeyError
    try:
        doc = await db.qr_locks.find_one_and_update(
            {"_id": key, "$or": [{"by": by}, {"until": {"$lt": now}}]},
            {"$set": {"by": by, "name": name, "until": until, "at": now}},
            upsert=True, return_document=ReturnDocument.AFTER)
        return True, doc
    except DuplicateKeyError:
        # Запись есть и она не наша и не протухла — значит занято.
        return False, await db.qr_locks.find_one({"_id": key})


async def qr_lock_free(key: str, by: int) -> bool:
    db = _db_or_none()
    if db is None: return True
    r = await db.qr_locks.delete_one({"_id": key, "by": by})
    return r.deleted_count > 0


async def qr_locks(now) -> list:
    """Кто что сейчас считает. Протухшие не показываем — человек просто ушёл."""
    db = _db_or_none()
    if db is None: return []
    cur = db.qr_locks.find({"until": {"$gte": now}})
    rows = await cur.to_list(length=500)
    for r in rows:
        r["key"] = r.pop("_id")
        r["until"] = str(r.get("until") or "")
        r["at"] = str(r.get("at") or "")
    return rows


async def audit_unscanned(district: str, day: str, pids: list, limit: int = 12) -> dict:
    """{позиция: [бутылки, которых камера на этой ревизии не видела]}.

    «Не хватает одной» у полки бесполезно: искать нечего, если не сказать —
    какой (владелец, 24 сен 2026: «что теперь с недостачей?»). Отдаём коды с
    этикеткой, датой и тем, откуда бутылка приехала. Их бывает больше, чем
    недостача: у проданной бутылки код из реестра не исчезает, — поэтому это
    кандидаты на поиск, а не приговор."""
    d = _db_or_none()
    if d is None or not pids: return {}
    видели = {str(s["code"]) async for s in _scans_of(d, day).find(
        {"district": district, "day": day}, {"code": 1})}
    out: dict = {}
    for pid in pids:
        строки = []
        async for q in d.qr_codes.find(
                {"product_id": pid, "district": district, "status": "active"}).sort("at", -1):
            c = str(q["_id"])
            if c in видели:
                continue
            ходы = q.get("moves") or []
            строки.append({"code": c, "label": q.get("label") or "",
                           "at": str(q.get("at") or "")[:19],
                           "from": (ходы[-1].get("from") if ходы else "") or "",
                           "moved_at": str(ходы[-1].get("at") or "")[:19] if ходы else ""})
            if len(строки) >= limit:
                break
        if строки:
            out[pid] = строки
    return out


async def qr_list(product_id: str, district: str, limit: int = 500) -> list:
    """Бутылки этой позиции на этой точке — новые сверху."""
    db = _db_or_none()
    if db is None: return []
    q = {"product_id": product_id, "status": "active"}
    if district: q["district"] = district
    cur = db.qr_codes.find(q).sort("at", -1).limit(limit)
    rows = await cur.to_list(length=limit)
    for r in rows:
        r["code"] = r.pop("_id")
        r["at"] = str(r.get("at") or "")
    return rows


# ── проверки бутылок ────────────────────────────────────────────────────────
# Проверка — это сессия: подошли к машине водителя и просканировали, что в ней
# лежит. Хранится одним документом, потому что смысл имеет именно сессия
# целиком: «двенадцать бутылок, одна чужая» читается, а двенадцать отдельных
# записей — нет.

async def qr_check_start(driver: str, district: str, by: int, by_name: str) -> str:
    db = _db_or_none()
    if db is None: return ""
    r = await db.qr_checks.insert_one({
        "driver": driver, "district": district, "by": by, "by_name": by_name,
        "at": datetime.now(timezone.utc), "open": True,
        "items": [], "total": 0, "bad": 0, "warn": 0})
    return str(r.inserted_id)


async def qr_check_add(check_id: str, item: dict) -> bool:
    """Дописать бутылку в проверку. Повтор в той же сессии не считается."""
    db = _db_or_none()
    if db is None: return False
    from bson import ObjectId
    try: oid = ObjectId(check_id)
    except Exception: return False
    inc = {"total": 1}
    if item.get("verdict") == "alien": inc["bad"] = 1
    elif item.get("verdict") in ("written", "other_district"): inc["warn"] = 1
    r = await db.qr_checks.update_one(
        {"_id": oid, "items.code": {"$ne": item.get("code")}},
        {"$push": {"items": item}, "$inc": inc})
    return bool(r.modified_count)


async def qr_check_end(check_id: str) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    from bson import ObjectId
    try: oid = ObjectId(check_id)
    except Exception: return None
    await db.qr_checks.update_one({"_id": oid}, {"$set": {"open": False,
                                  "closed_at": datetime.now(timezone.utc)}})
    d = await db.qr_checks.find_one({"_id": oid})
    if d: d["id"] = str(d.pop("_id"))
    return d


async def qr_check_get(check_id: str) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    from bson import ObjectId
    try: oid = ObjectId(check_id)
    except Exception: return None
    d = await db.qr_checks.find_one({"_id": oid})
    if d: d["id"] = str(d.pop("_id"))
    return d


async def qr_checks(days: int = 30) -> list:
    """История проверок за период — новые сверху."""
    db = _db_or_none()
    if db is None: return []
    since = datetime.now(timezone.utc) - timedelta(days=days)
    out = []
    async for d in db.qr_checks.find({"at": {"$gte": since}}).sort("at", -1).limit(200):
        d["id"] = str(d.pop("_id"))
        out.append(d)
    return out


async def qr_get(code: str) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    d = await db.qr_codes.find_one({"_id": code})
    if d:
        d["code"] = d.pop("_id")
    return d


async def qr_get_all(codes) -> dict:
    """{код: запись реестра} одним запросом: снятое перемещение — это десятки
    бутылок, и читать их по одной незачем."""
    db = _db_or_none()
    codes = [str(c) for c in codes or () if c]
    if db is None or not codes: return {}
    rows = await db.qr_codes.find({"_id": {"$in": codes}}).to_list(length=len(codes))
    return {r["_id"]: {**{k: v for k, v in r.items() if k != "_id"}, "code": r["_id"]} for r in rows}


# Бутылка на складе: не списана, не продана и не убрана из реестра. У старых
# записей статуса нет вовсе — это тоже «на складе».
QR_LIVE = {"status": {"$nin": ["written", "sold", "deleted"]}}


async def qr_move(code: str, frm: str, to: str, tid: str, by: int, at, back_of: str = "") -> bool:
    """Переставить бутылку на другой офис. False — её там уже нет.

    Реестр знает каждую бутылку поштучно, и «переехала» для него — это смена
    офиса у той же записи, а не новая: иначе одна бутылка считалась бы дважды,
    на старом месте и на новом.

    Офис отправителя стоит в условии, а не только в записи: два человека могут
    сканировать одну полку одновременно, и вторая попытка перевезти ту же
    бутылку должна не пройти, а не увезти её со следующего места.

    back_of — чьим снятием вернулась (снятая задача перемещения, back_by_code):
    отметка ложится той же записью. Списанную в эту же секунду так не везём."""
    db = _db_or_none()
    if db is None: return False
    r = await db.qr_codes.update_one(
        {"_id": code, "district": frm, **(QR_LIVE if back_of else {})},
        {"$set": {"district": to, **({"back_of": back_of} if back_of else {})},
         "$push": {"moves": {"from": frm, "to": to, "at": at, "by": by,
                             "transfer": tid}}})
    return r.matched_count > 0


async def qr_move_undo(code: str, tid: str = "", back_of: str = "") -> dict | None:
    """Вернуть бутылку туда, откуда её только что перевезли.

    Отменяем только последний переезд и только если бутылка всё ещё там, куда
    он её поставил: иначе отмена перечеркнула бы чужой, более поздний. tid —
    когда отменяют не «последнее», а конкретную запись перемещения: если
    последний переезд бутылки уже другой, отменять нечего. Переезд, сделанный
    до того, как код убрали и внесли заново, — из прежней жизни бутылки: её с
    тех пор поставили на район руками, и отмена увезла бы её оттуда. back_of —
    см. qr_move."""
    db = _db_or_none()
    if db is None: return None
    d = await db.qr_codes.find_one({"_id": code}, {"moves": 1, "district": 1, "re_at": 1})
    last = ((d or {}).get("moves") or [])[-1:]
    if not last: return None
    last = last[0]
    if d.get("re_at"):
        snap = await db.qr_readds.find_one({"_id": f"{code}|{d['re_at']}"}, {"moves": 1})
        if len(d["moves"]) <= int((snap or {}).get("moves") or 0): return None
    if (d.get("district") or "") != (last.get("to") or ""): return None
    if tid and str(last.get("transfer") or "") != str(tid): return None
    # Прочитанное — в условии записи: двое отменяют один переезд разом, и
    # второй снял бы следующий за ним, чужой.
    n = len(d["moves"])
    r = await db.qr_codes.update_one(
        {"_id": code, "district": d.get("district"), f"moves.{n - 1}.transfer": last.get("transfer"),
         f"moves.{n}": {"$exists": False}, **(QR_LIVE if back_of else {})},
        {"$set": {"district": last.get("from") or "", **({"back_of": back_of} if back_of else {})},
         "$pop": {"moves": 1}})
    return last if r.matched_count else None


async def biz_greeted(telegram_id: int) -> bool:
    """Здоровались ли уже с этим человеком от имени бизнес-аккаунта.

    Без базы возвращаем True: поздороваться дважды хуже, чем не поздороваться —
    второе приветствие подряд выглядит как сбой."""
    db = _db_or_none()
    if db is None: return True
    return await db.biz_greetings.find_one({"_id": telegram_id}) is not None


async def mark_biz_greeted(telegram_id: int, **fields):
    db = _db_or_none()
    if db is None: return
    await db.biz_greetings.update_one(
        {"_id": telegram_id},
        {"$setOnInsert": {"at": datetime.now(timezone.utc), **fields}}, upsert=True)


async def get_driver_day(day: str, driver: str) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    return await db.driver_days.find_one({"day": day, "driver": driver}, {"_id": 0})


async def get_driver_days(day: str, *, test=False) -> list:
    db = _db_or_none()
    if db is None: return []
    return await db.driver_days.find({"day": day, **_test_driver_filt(test)},
                                     {"_id": 0}).to_list(length=200)


async def get_driver_days_range(day_from: str, day_to: str, *, test=False) -> list:
    """Расходы за отрезок — для сводки по неделе или месяцу."""
    db = _db_or_none()
    if db is None: return []
    cur = db.driver_days.find({"day": {"$gte": day_from, "$lte": day_to},
                               **_test_driver_filt(test)}, {"_id": 0})
    return await cur.to_list(length=5000)


async def driver_last_closed(driver: str, before: str, days: int = 14) -> dict | None:
    """Последняя закрытая смена водителя до дня before (не включая), не
    старше days суток: {day, closed_at} или None."""
    db = _db_or_none()
    if db is None: return None
    since = (datetime.strptime(before, "%Y-%m-%d") - timedelta(days=days)).strftime("%Y-%m-%d")
    d = await db.driver_days.find_one(
        {"driver": driver, "day": {"$lt": before, "$gte": since}, "shift_close_at": {"$ne": None}},
        {"_id": 0, "day": 1, "shift_close_at": 1}, sort=[("day", -1)])
    return {"day": d["day"], "closed_at": d["shift_close_at"]} if d else None


async def save_driver_day(day: str, driver: str, fields: dict):
    db = _db_or_none()
    if db is None: return
    await db.driver_days.update_one(
        {"day": day, "driver": driver},
        {"$set": {**fields, "day": day, "driver": driver}},
        upsert=True,
    )


# ── ученик: питание записями дня (trainee.py) ────────────────────────────────
# Запись дня ученика — та же driver_days, что у водителя: working False (40,
# как «дома»), отметка trainee и район с наставником в самой записи. Писать и
# убирать их можно только через эти четыре функции: они трогают одни записи с
# отметкой trainee, запись водителя им не видна.
async def trainee_day_add(day: str, driver: str, fields: dict) -> bool:
    """Завести запись дня ученика, если на этот день у человека записи нет.
    Существующую не трогает — в ней может стоять выключенный день или это уже
    день водителя. True — запись появилась."""
    db = _db_or_none()
    if db is None: return False
    try:
        r = await db.driver_days.update_one(
            {"day": day, "driver": driver},
            {"$setOnInsert": {**fields, "day": day, "driver": driver, "trainee": True}},
            upsert=True)
    except Exception as e:                                   # noqa: BLE001
        if "duplicate" in str(e).lower() or "E11000" in str(e):
            return False                                     # два круга разом: запись уже завёл первый
        raise
    return r.upserted_id is not None


async def trainee_days(driver: str = "", day_from: str = "", day_to: str = "") -> list:
    """Записи дня учеников по возрастанию дня: одного человека или всех, за
    отрезок или за всё время."""
    db = _db_or_none()
    if db is None: return []
    filt: dict = {"trainee": True}
    if driver:
        filt["driver"] = driver
    if day_from or day_to:
        filt["day"] = {**({"$gte": day_from} if day_from else {}), **({"$lte": day_to} if day_to else {})}
    rows = await db.driver_days.find(filt, {"_id": 0}).to_list(length=5000)
    rows.sort(key=lambda r: (str(r.get("day") or ""), str(r.get("driver") or "")))
    return rows


async def trainee_day_set(day: str, driver: str, fields: dict | None = None, unset: list | None = None) -> bool:
    """Поправить запись дня ученика (выключить день, вернуть, сменить район).
    False — такой записи ученика нет."""
    db = _db_or_none()
    if db is None: return False
    upd: dict = {}
    if fields:
        upd["$set"] = dict(fields)
    if unset:
        upd["$unset"] = {k: "" for k in unset}
    if not upd:
        return False
    r = await db.driver_days.update_one({"day": day, "driver": driver, "trainee": True}, upd)
    return bool(r.matched_count)


async def trainee_days_drop(driver: str, days: list) -> int:
    """Убрать записи дня ученика за эти дни (день вышел из периода ученика)."""
    db = _db_or_none()
    if db is None or not days: return 0
    r = await db.driver_days.delete_many({"driver": driver, "trainee": True, "day": {"$in": list(days)}})
    return int(r.deleted_count or 0)


async def set_driver_no_expense(day: str, driver: str, kind: str, none: bool):
    """«Сегодня не заправлялся». Это ответ, а не расход.

    Держим отдельным полем, а не записью на ноль дирхамов: ноль в списке трат
    выглядит как ошибка ввода и занимает строку в учёте у старшего. А ответить
    водитель обязан — иначе непонятно, то ли расхода не было, то ли он забыл.
    Разница между «нет» и «молчит» и есть весь смысл поля."""
    db = _db_or_none()
    if db is None: return
    key = f"no_expense.{kind}"
    if none:
        await db.driver_days.update_one(
            {"day": day, "driver": driver},
            {"$set": {key: datetime.now(timezone.utc).isoformat()},
             "$setOnInsert": {"day": day, "driver": driver}}, upsert=True)
    else:
        await db.driver_days.update_one({"day": day, "driver": driver},
                                        {"$unset": {key: ""}})


async def expense_by_code(code: str) -> dict | None:
    """Есть ли уже расход по этой бутылке. Отданную охране бутылку могут поднести
    к камере второй раз — рукой того же водителя через час или чужой. Со склада
    она уходит только при согласовании, поэтому до него реестр молчит, и
    единственное, что помнит про неё, — сама запись расхода."""
    db = _db_or_none()
    if db is None or not code: return None
    return await db.driver_days.find_one(
        {"extras": {"$elemMatch": {"code": code,
                                   "status": {"$ne": "rejected"}}}},
        {"_id": 1})


async def guard_pending_codes() -> list:
    """Бутылки, отданные охране и ждущие решения старшего: [{code, bottle_id,
    district, at, day, driver, id}]. Со склада такая уходит только при
    согласовании (expense_routes._guard_bottle_gone); до него про неё знает
    лишь запись расхода — ревизии района это нужно, чтобы не писать бутылку,
    которую камера уже не видит, недостачей (stock_routes._audit_lines)."""
    db = _db_or_none()
    if db is None: return []
    out = []
    cur = db.driver_days.find(
        {"extras": {"$elemMatch": {"kind": "guard", "status": "pending",
                                   "code": {"$nin": [None, ""]}}}},
        {"_id": 0, "day": 1, "driver": 1, "extras": 1})
    async for d in cur:
        for e in d.get("extras") or []:
            code = str(e.get("code") or "").strip()
            if (e.get("kind") or "") != "guard" or (e.get("status") or "") != "pending" or not code:
                continue
            out.append({"code": code, "bottle_id": str(e.get("bottle_id") or ""),
                        "district": str(e.get("district") or "").strip(),
                        "at": e.get("at") or "", "day": str(d.get("day") or ""),
                        "driver": str(d.get("driver") or ""), "id": str(e.get("id") or "")})
    return out


async def expense_photo_set(item_id: str, photo: bytes, thumb: str = "") -> None:
    """Снимок чека к разовой трате. Лежит отдельно от самой записи: строку
    расхода читают каждый день, а картинку открывают раз.

    Кадр кладём байтами, как и у списаний. Строкой base64 он занимал на треть
    больше места и на выдаче всё равно требовал обратного разбора."""
    db = _db_or_none()
    if db is None or not item_id or not photo: return
    from bson.binary import Binary
    await db.expense_photos.replace_one(
        {"_id": item_id},
        {"_id": item_id, "img": Binary(photo), "thumb": thumb,
         "at": datetime.now(timezone.utc)}, upsert=True)


async def expense_photo_del(item_id: str) -> None:
    """Расход убрали — чек уходит с ним. Снимок без строки не доказывает ничего
    и найтись уже не сможет: искать его не по чему."""
    db = _db_or_none()
    if db is None or not item_id: return
    await db.expense_photos.delete_one({"_id": item_id})


async def expense_photo_take(item_id: str) -> dict | None:
    """Вынуть снимок из базы целиком (кадр, миниатюра, время) — одним запросом:
    из двух рук его получит одна. Нужно, когда чек убирают у записи, которая
    остаётся: если отметка у записи потом не снимется, снимок кладут обратно
    как был (expense_photo_back). None — снимка нет."""
    db = _db_or_none()
    if db is None or not item_id: return None
    return await db.expense_photos.find_one_and_delete({"_id": item_id})


async def expense_photo_back(doc: dict | None) -> None:
    """Вернуть снимок, вынутый expense_photo_take, — тем же документом и только
    на пустое место: если под этим ключом уже лежит другой снимок (приложили,
    пока этот был на руках), его не затираем."""
    db = _db_or_none()
    if db is None or not doc or not doc.get("_id"): return
    await db.expense_photos.update_one(
        {"_id": doc["_id"]}, {"$setOnInsert": {k: v for k, v in doc.items() if k != "_id"}}, upsert=True)


async def expense_photo(item_id: str) -> bytes:
    """Сам чек. Ради него всё и затевалось: строка расхода доказывает только
    то, что кто-то её написал."""
    db = _db_or_none()
    if db is None or not item_id: return b""
    d = await db.expense_photos.find_one({"_id": item_id}, {"_id": 0, "img": 1})
    return bytes((d or {}).get("img") or b"")


async def add_driver_expense(day: str, driver: str, item: dict):
    """Разовый расход. Пишется через $push, чтобы две записи подряд с разных
    устройств не затирали друг друга."""
    db = _db_or_none()
    if db is None: return
    await db.driver_days.update_one(
        {"day": day, "driver": driver},
        {"$push": {"extras": item}, "$setOnInsert": {"day": day, "driver": driver}},
        upsert=True,
    )


async def update_driver_expense(day: str, driver: str, item_id: str,
                                amount: int, comment: str,
                                thumb: str | None = None, kind: str = "",
                                kind_t: str = "", plus: bool | None = None,
                                car_thumb: str | None = None, pay: str | None = None) -> bool:
    """Водитель поправил свою же трату. Решение менеджера при этом сбрасывается:
    утверждали одну сумму, а стала другая — значит, смотреть надо заново.

    Миниатюру трогаем, только если чек переснят: сам кадр лежит по тому же id и
    заменяется вместе с ним, а строка должна показывать новый, а не прежний."""
    db = _db_or_none()
    if db is None: return False
    now = datetime.now(timezone.utc).isoformat()
    поля = {"extras.$.amount": amount,
            "extras.$.comment": comment,
            "extras.$.status": "pending",
            "extras.$.edited_at": now}
    if kind:
        поля["extras.$.kind"] = kind
        поля["extras.$.kind_t"] = kind_t
        поля["extras.$.plus"] = bool(plus)
    if pay:
        поля["extras.$.pay"] = pay
    # Новый снимок — новый вопрос: прежний ответ старшего по нему снимается.
    if thumb is not None:
        поля["extras.$.photo"] = True
        поля["extras.$.thumb"] = thumb
        поля["extras.$.photo_ok"] = None
        поля["extras.$.photo_note"] = ""
    # Мойка: второй снимок — машина в процессе мойки, отдельно от чека.
    if car_thumb is not None:
        поля["extras.$.car_photo"] = True
        поля["extras.$.car_thumb"] = car_thumb
        поля["extras.$.car_ok"] = None
        поля["extras.$.car_note"] = ""
    r = await db.driver_days.update_one(
        {"day": day, "driver": driver, "extras.id": item_id},
        {"$set": поля,
         "$unset": {"extras.$.decided_by": "", "extras.$.decided_at": ""}},
    )
    return bool(r.matched_count)


async def driver_expense_pull_order(day: str, driver: str, oid: str, kind: str) -> int:
    """Убрать автоматические записи по заказу (чай за допродажу при отмене
    заказа). Сколько строк ушло."""
    db = _db_or_none()
    if db is None or not (day and driver and oid): return 0
    r = await db.driver_days.update_one({"day": day, "driver": driver},
                                        {"$pull": {"extras": {"order": oid, "kind": kind}}})
    return int(r.modified_count)


async def driver_expense_car_clear(day: str, driver: str, item_id: str) -> bool:
    """Водитель убрал снимок машины у мойки — новый снимет, когда удобно.

    Сам кадр стирается отдельно (expense_photo_del по id+":car"); здесь —
    строка: без снимка машины и снова на решение, потому что менеджер
    смотрел на другую запись. Чек при этом остаётся."""
    db = _db_or_none()
    if db is None: return False
    r = await db.driver_days.update_one(
        {"day": day, "driver": driver, "extras.id": item_id},
        {"$set": {"extras.$.car_photo": False, "extras.$.car_thumb": "",
                  "extras.$.status": "pending",
                  "extras.$.edited_at": datetime.now(timezone.utc).isoformat()},
         "$unset": {"extras.$.decided_by": "", "extras.$.decided_at": ""}})
    return bool(r.matched_count)


async def set_driver_expense_status(day: str, driver: str, item_id: str,
                                    status: str, by: int, note: str = "") -> bool:
    """Решение менеджера по трате. Позиционный $ обновляет ровно тот элемент
    массива, что попал в фильтр, — соседние записи не трогаются.

    Решение по всей записи разом ставит и ответ по каждому снимку: принял —
    оба снимка в порядке, отклонил — причина одна на запись (decided_note)."""
    db = _db_or_none()
    if db is None: return False
    поля = {"extras.$.status": status,
            "extras.$.decided_by": by,
            "extras.$.decided_at": datetime.now(timezone.utc).isoformat(),
            "extras.$.decided_note": str(note or "")[:200]}
    if status == "approved":
        поля["extras.$.photo_ok"] = "ok"
        поля["extras.$.car_ok"] = "ok"
    r = await db.driver_days.update_one(
        {"day": day, "driver": driver, "extras.id": item_id},
        {"$set": поля},
    )
    return bool(r.matched_count)


async def set_driver_expense_fields(day: str, driver: str, item_id: str, fields: dict) -> bool:
    """Дописать служебные поля у записи расхода — например, id аванса в
    ведомости, чтобы при отказе снять ровно его."""
    db = _db_or_none()
    if db is None or not (day and driver and item_id and fields): return False
    r = await db.driver_days.update_one(
        {"day": day, "driver": driver, "extras.id": item_id},
        {"$set": {f"extras.$.{k}": v for k, v in fields.items()}})
    return bool(r.matched_count)


def expense_status_from_photos(item: dict) -> str:
    """Статус записи по ответам на её снимки: хоть один отклонён — отклонена;
    все, что есть, приняты — принята; иначе ждёт."""
    verdicts = []
    if item.get("photo"):
        verdicts.append(item.get("photo_ok"))
    if item.get("car_photo"):
        verdicts.append(item.get("car_ok"))
    if not verdicts:
        return item.get("status") or "pending"
    if any(v == "no" for v in verdicts):
        return "rejected"
    if all(v == "ok" for v in verdicts):
        return "approved"
    return "pending"


async def set_driver_expense_photo_verdict(day: str, driver: str, item_id: str,
                                           which: str, verdict: str, note: str,
                                           by: int) -> dict | None:
    """Ответ по одному снимку: машина (car) или чек (receipt), «ok» или «no»
    с причиной. Статус записи пересчитывается от снимков. Возвращает запись."""
    db = _db_or_none()
    if db is None: return None
    поле = "car" if which == "car" else "photo"
    r = await db.driver_days.update_one(
        {"day": day, "driver": driver, "extras.id": item_id},
        {"$set": {f"extras.$.{поле}_ok": verdict,
                  f"extras.$.{поле}_note": str(note or "")[:200]}})
    if not r.matched_count:
        return None
    d = await db.driver_days.find_one({"day": day, "driver": driver}, {"extras": 1})
    item = next((e for e in (d or {}).get("extras") or [] if e.get("id") == item_id), None)
    if not item:
        return None
    status = expense_status_from_photos(item)
    now = datetime.now(timezone.utc).isoformat()
    upd = {"extras.$.status": status}
    if status == "pending":
        await db.driver_days.update_one(
            {"day": day, "driver": driver, "extras.id": item_id},
            {"$set": upd, "$unset": {"extras.$.decided_by": "", "extras.$.decided_at": ""}})
    else:
        upd.update({"extras.$.decided_by": by, "extras.$.decided_at": now})
        await db.driver_days.update_one(
            {"day": day, "driver": driver, "extras.id": item_id}, {"$set": upd})
    item["status"] = status
    return item


async def del_driver_expense(day: str, driver: str, item_id: str) -> bool:
    db = _db_or_none()
    if db is None: return False
    r = await db.driver_days.update_one(
        {"day": day, "driver": driver},
        {"$pull": {"extras": {"id": item_id}}},
    )
    return bool(r.modified_count)


async def get_finished_audits(limit: int = 40) -> list:
    """Завершённые ревизии, свежие первыми — без позиций.

    Позиции тянутся отдельно, когда открывают конкретный отчёт: список из сорока
    ревизий по сто двадцать две строки в каждой — это мегабайты ради заголовков."""
    db = _db_or_none()
    if db is None: return []
    cur = db.stock_counts.find(
        {"audit_finished_at": {"$exists": True}},
        {"_id": 0, "lines": 0},
    ).sort("audit_finished_at", -1).limit(int(limit))
    return await cur.to_list(length=int(limit))


# ── Чек-лист смены ─────────────────────────────────────────────────────────
# Галочка ставится сама везде, где её можно вывести из данных. Здесь хранится
# только то, чего система не видит: деньги на руках, разговор с человеком,
# решение по норме. Ключ — рабочие сутки, а не календарный день.

async def checklist_get(day: str) -> dict:
    db = _db_or_none()
    if db is None:
        return {}
    doc = await db.checklist.find_one({"day": day}, {"_id": 0, "items": 1})
    return (doc or {}).get("items") or {}


async def checklist_set(day: str, item: str, done: bool, by: str = "") -> dict:
    db = _db_or_none()
    if db is None:
        return {}
    now = datetime.now(timezone.utc).isoformat()
    if done:
        val = {"done": True, "by": by, "at": now}
        await db.checklist.update_one({"day": day},
                                      {"$set": {f"items.{item}": val, "day": day}},
                                      upsert=True)
    else:
        val = {}
        await db.checklist.update_one({"day": day},
                                      {"$unset": {f"items.{item}": ""},
                                       "$set": {"day": day}}, upsert=True)
    return val


async def checklist_many(days: list) -> dict:
    """{день: отметки} за несколько дней одним запросом — сбору выручки нужно
    смотреть назад, пока не встретится день, где район получили."""
    db = _db_or_none()
    if db is None or not days:
        return {}
    out = {d: {} for d in days}
    async for doc in db.checklist.find({"day": {"$in": list(days)}}, {"_id": 0, "day": 1, "items": 1}):
        out[doc.get("day")] = doc.get("items") or {}
    return out


async def checklist_put(day: str, item: str, val: dict | None) -> None:
    """Отметка целиком, со своими полями (via — каким днём получили, later —
    «Соберу завтра»); None — снять."""
    db = _db_or_none()
    if db is None:
        return
    if val is None:
        await db.checklist.update_one({"day": day}, {"$unset": {f"items.{item}": ""},
                                                     "$set": {"day": day}}, upsert=True)
        return
    val = {**val, "at": val.get("at") or datetime.now(timezone.utc).isoformat()}
    await db.checklist.update_one({"day": day}, {"$set": {f"items.{item}": val, "day": day}},
                                  upsert=True)


async def get_stock_counts_for_day(day: str) -> list:
    db = _db_or_none()
    if db is None: return []
    # Снимок второй ревизии за сутки лежит на дне с номером (audit_day).
    day = audit_day(day)
    return await db.stock_counts.find({"day": {"$gte": day, "$lt": day + "/"}},
                                      {"_id": 0, "lines": 0}).to_list(length=100)


async def add_stock_transfer(doc: dict) -> str:
    """Записать перемещение. Возвращает id — по нему его потом отменяют."""
    db = _db_or_none()
    if db is None: return ""
    r = await db.stock_transfers.insert_one(dict(doc))
    return str(r.inserted_id)


async def delete_stock_transfer(tid: str) -> bool:
    """Убрать ошибочное перемещение. Физически удаляем: перемещение — не событие
    истории, а поправка к остатку, и «отменённая» строка только путала бы счёт."""
    from bson import ObjectId
    db = _db_or_none()
    if db is None: return False
    try:
        r = await db.stock_transfers.delete_one({"_id": ObjectId(tid)})
    except Exception:
        return False
    return r.deleted_count > 0


async def get_stock_transfers(day: str) -> list:
    # Потолок высокий не для красоты: перемещение сканом — это строка на каждую
    # бутылку, и день большого переезда легко даёт их сотни. Недобранные строки
    # тихо испортили бы пересчёт обоим районам.
    db = _db_or_none()
    if db is None: return []
    return await db.stock_transfers.find({"day": day}).to_list(length=5000)


async def get_stock_transfers_since(day_from: str) -> list:
    """Перемещения с этого дня по сегодняшний — для истории. Потолок тот же:
    сканом пишется строка на бутылку, и месяц переездов — это тысячи строк."""
    db = _db_or_none()
    if db is None: return []
    return await db.stock_transfers.find({"day": {"$gte": day_from}}) \
        .sort([("day", -1), ("at", -1)]).to_list(length=5000)


async def sold_orders_between(since_iso: str, until_iso: str) -> list:
    """Доставленные заказы за окно (по моменту доставки, где он есть) — с
    водителем и номером: лента движений склада показывает, кто продал."""
    db = _db_or_none()
    if db is None: return []
    cur = db.orders.find({"status": "delivered", "test": {"$ne": True},
                          "$or": [{"delivered_at": {"$gte": since_iso, "$lt": until_iso}},
                                  {"delivered_at": {"$exists": False}, "timestamp": {"$gte": since_iso, "$lt": until_iso}},
                                  {"delivered_at": None, "timestamp": {"$gte": since_iso, "$lt": until_iso}}]},
                         {"_id": 0, "order_id": 1, "timestamp": 1, "delivered_at": 1, "office_id": 1,
                          "items": 1, "driver": 1, "stock_office": 1})
    return await cur.to_list(length=5000)


async def qr_codes_between(product_id: str, start, end) -> list:
    """Коды позиции, заведённые в окно: приёмка (intake/cover) и внесённые
    руками (new) — для ленты движений склада. Кто с тех пор убран или внесён
    заново — в qr_lives."""
    db = _db_or_none()
    if db is None: return []
    cur = db.qr_codes.find({"product_id": product_id, "at": {"$gte": start, "$lt": end},
                            "src": {"$in": ["intake", "cover", "new"]}, **QR_CALM},
                           {"_id": 1, "at": 1, "qty": 1, "driver": 1, "by": 1, "supply_id": 1,
                            "origin": 1, "district": 1, "src": 1, "found": 1, "label": 1})
    return await cur.to_list(length=5000)


async def writeoffs_between(product_id: str, start, end) -> list:
    """Согласованные списания позиции за окно, кроме недостачи ревизии (она
    уже в самом пересчёте)."""
    db = _db_or_none()
    if db is None: return []
    cur = db.writeoffs.find({"item": product_id, "at": {"$gte": start, "$lt": end},
                             "src": {"$ne": "audit"}, **WRITEOFF_COUNTED},
                            {"_id": 1, "at": 1, "qty": 1, "kind": 1, "district": 1, "by": 1, "note": 1})
    return await cur.to_list(length=2000)


# ── Визы сотрудников (владелец, 6 окт 2026) ────────────────────────────────
#   staff_visas {_id: имя, until: 'YYYY-MM-DD' | '', abroad: bool, note: str, by, at,
#                remind: за сколько дней до срока напомнить (своё; нет — общий), remind_by}
#   Имя — как в реестре водителей / у операторов; человек не из реестра тоже
#   может быть здесь (имя как записали).
async def visas_all() -> list:
    d = _db_or_none()
    if d is None: return []
    return await d.staff_visas.find({}).to_list(length=500)


async def visa_set(name: str, fields: dict) -> dict:
    d = _db_or_none()
    if d is None: return {}
    from pymongo import ReturnDocument
    doc = await d.staff_visas.find_one_and_update(
        {"_id": name}, {"$set": {**fields, "_id": name, "at": datetime.now(timezone.utc)}},
        upsert=True, return_document=ReturnDocument.AFTER)
    return doc or {}


async def visa_del(name: str) -> bool:
    d = _db_or_none()
    if d is None: return False
    r = await d.staff_visas.delete_one({"_id": name})
    return bool(r.deleted_count)


async def stock_transfers_after(at_iso: str) -> list:
    """Переезды с указанного момента (поле at, ISO в UTC) — для основы склада.

    Основа считает по времени, а не по дню: переезд после пересчёта района
    двигает его остаток, переезд до пересчёта в остатке уже учтён. Потолок
    большой по той же причине, что и у дневной выборки: скан пишет строку на
    каждую бутылку."""
    db = _db_or_none()
    if db is None or not at_iso: return []
    return await db.stock_transfers.find({"at": {"$gte": str(at_iso)}}) \
        .sort([("at", 1)]).to_list(length=20000)


async def get_stock_transfers_by_driver(name: str, day_from: str) -> list:
    """Переезды одного водителя с этого дня — для его истории и отмены."""
    db = _db_or_none()
    if db is None: return []
    return await db.stock_transfers.find(
        {"by_kind": "driver", "by_name": name, "day": {"$gte": day_from}}) \
        .sort([("day", -1), ("at", -1)]).to_list(length=2000)


async def get_stock_transfer(tid: str) -> dict | None:
    from bson import ObjectId
    db = _db_or_none()
    if db is None: return None
    try:
        return await db.stock_transfers.find_one({"_id": ObjectId(tid)})
    except Exception:
        return None


async def stock_transfers_by_ids(tids) -> dict:
    """{номер: строка книги переездов} — по номерам, одним запросом."""
    from bson import ObjectId
    db = _db_or_none()
    ids = []
    for t in tids or ():
        try: ids.append(ObjectId(str(t)))
        except Exception: continue
    if db is None or not ids: return {}
    rows = await db.stock_transfers.find({"_id": {"$in": ids}}).to_list(length=len(ids))
    return {str(r["_id"]): r for r in rows}


async def stock_transfers_of_move(mid: str) -> list:
    """Строки книги, записанные по заявке на перемещение mid."""
    db = _db_or_none()
    if db is None or not mid: return []
    return await db.stock_transfers.find({"move_id": mid}).to_list(length=5000)


def _half(v):
    """Количество до половины учётной единицы: полкоробки пива — 0,5; целое
    отдаём целым, чтобы в ответах не было «10.0»."""
    try:
        v = round(float(v or 0) * 2) / 2
    except (TypeError, ValueError):
        v = 0.0
    return int(v) if v == int(v) else v


async def get_stock_norms() -> dict:
    """{"district:product_id": норма} — только заданные вручную. Ноль — тоже
    норма («не держим»), он отдаётся как 0, а не пропускается; половина
    единицы (полкоробки пива) сохраняется."""
    db = _db_or_none()
    if db is None: return {}
    rows = await db.stock_norms.find({}, {"_id": 0}).to_list(length=2000)
    return {f'{r["district"]}:{r["product_id"]}': _half(r.get("norm")) for r in rows}


async def stock_norm_rule_get() -> dict:
    """Откуда взяты нормы: {"kind": "snapshot", "day": …, "at": …} — «нормой
    назначен склад на начало смены такого-то дня» (владелец, 16 сен 2026);
    пусто — нормы считаются по продажам, как раньше."""
    db = _db_or_none()
    if db is None: return {}
    doc = await db.stock_norm_rule.find_one({"_id": "rule"}, {"_id": 0})
    return doc or {}


async def stock_norm_rule_set(doc: dict):
    db = _db_or_none()
    if db is None: return
    await db.stock_norm_rule.replace_one({"_id": "rule"}, {"_id": "rule", **doc}, upsert=True)


async def del_stock_norm(district: str, product_id: str):
    """Убрать ручную норму — позиция снова считается по продажам."""
    db = _db_or_none()
    if db is None: return
    await db.stock_norms.delete_one({"district": district, "product_id": product_id})


async def set_stock_norm(district: str, product_id: str, norm, by: int = 0):
    db = _db_or_none()
    if db is None: return
    await db.stock_norms.update_one(
        {"district": district, "product_id": product_id},
        {"$set": {"district": district, "product_id": product_id, "norm": _half(norm),
                  "by": by, "at": datetime.now(timezone.utc).isoformat()}},
        upsert=True)


# ── Журнал изменений норм и прайса ───────────────────────────────────────────
# «Склад» → плитки «Нормы» и «Прайс» → «История» (владелец, 30 ноя 2026: «в
# обеих из них так же историю, типа как историю изменения нормы и прайса
# закупок»). Запись — одно решение: что было, что стало, кто и когда. Серия
# нажатий «+» по одной клетке за несколько минут — одна запись (old от первого
# нажатия, new от последнего): «10 → 11, 11 → 12, 12 → 13» историей не читается.
STOCK_CHANGE_MERGE_MIN = 10


def _same_val(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    try:
        return abs(float(a) - float(b)) < 0.005
    except (TypeError, ValueError):
        return a == b


async def stock_change_add(doc: dict) -> None:
    """doc: kind ('norm' | 'cost' | 'price'), product_id, name, unit, old, new,
    by, how, district (у норм), field (у прайса продажи); at ставится здесь.
    Склеивается с последней записью той же клетки того же человека, если ей
    меньше STOCK_CHANGE_MERGE_MIN минут; вернулись к исходному — запись
    стирается. Не бросает: журнал не должен ронять само изменение."""
    db = _db_or_none()
    if db is None: return
    try:
        now = datetime.now(timezone.utc)
        key = {"kind": doc.get("kind"), "product_id": doc.get("product_id"),
               "district": doc.get("district") or "", "field": doc.get("field") or "",
               "by": doc.get("by") or ""}
        last = await db.stock_changes.find_one(key, sort=[("at", -1)])
        at = _dt_aware((last or {}).get("at"))
        if last and at and now - at < timedelta(minutes=STOCK_CHANGE_MERGE_MIN):
            if _same_val(last.get("new"), doc.get("new")):
                return                                   # то же число ещё раз — не событие
            if _same_val(last.get("old"), doc.get("new")):
                await db.stock_changes.delete_one({"_id": last["_id"]})
                return
            await db.stock_changes.update_one({"_id": last["_id"]}, {"$set": {
                **{k: v for k, v in doc.items() if k != "old"}, "at": now,
                "n": int(last.get("n") or 1) + 1}})
            return
        if _same_val(doc.get("old"), doc.get("new")):
            return
        await db.stock_changes.insert_one({**doc, "district": doc.get("district") or "",
                                           "field": doc.get("field") or "", "at": now, "n": 1})
    except Exception as e:                                   # noqa: BLE001
        import logging
        logging.getLogger(__name__).warning(f"[stock] журнал изменений не записан: {e}")


async def stock_changes(kind: str = "", since=None, limit: int = 300) -> list:
    """Записи журнала, новые сверху. kind 'price' — закупка и продажа вместе."""
    db = _db_or_none()
    if db is None: return []
    q = {}
    if kind == "price": q["kind"] = {"$in": ["cost", "price"]}
    elif kind: q["kind"] = kind
    if since is not None: q["at"] = {"$gte": since}
    rows = await db.stock_changes.find(q).sort("at", -1).to_list(length=limit)
    for r in rows: r["_id"] = str(r["_id"])
    return rows


async def stock_changes_count(since) -> dict:
    """{norm, price}: сколько записей с since — числа на плитках «Склада»."""
    db = _db_or_none()
    if db is None: return {"norm": 0, "price": 0}
    return {"norm": await db.stock_changes.count_documents({"kind": "norm", "at": {"$gte": since}}),
            "price": await db.stock_changes.count_documents({"kind": {"$in": ["cost", "price"]},
                                                              "at": {"$gte": since}})}


async def support_set_channel(conv_key: str, channel: str):
    """Откуда пришёл клиент: 'bot' — писал прямо в бот поддержки, 'app' — из
    приложения. От этого зависит, куда доставлять ответ оператора."""
    db = _db_or_none()
    if db is None: return
    await db.support_messages.update_one(
        {"conv_key": conv_key}, {"$set": {"channel": channel}}, upsert=True)


async def support_channel(conv_key: str) -> str:
    db = _db_or_none()
    if db is None: return ""
    doc = await db.support_messages.find_one({"conv_key": conv_key},
                                             {"_id": 0, "channel": 1})
    return (doc or {}).get("channel", "")


# ── Переписка owner-бота: реестр, чистка и архив ──────────────────────────
# Телеграм разрешает боту удалять только свои сообщения не старше 48 часов.
# Поэтому переписку с владельцем ведём по реестру: каждое отправленное и
# принятое сообщение записываем, чуть раньше срока стираем (свипер на 47-м
# часу), а по тревоге сносим всё, что в реестре осталось. Содержимое при этом
# не теряется: текст события лежит в owner_notifications и в бэкапах.

async def owner_msg_add(chat_id: int, message_id: int, event_key: str = "",
                        at: str = "") -> None:
    db = _db_or_none()
    if db is None or not (chat_id and message_id): return
    await db.owner_msgs.update_one(
        {"_id": f"{chat_id}:{message_id}"},
        {"$setOnInsert": {
            "chat_id": int(chat_id), "message_id": int(message_id),
            "event_key": event_key,
            "at": at or datetime.now(timezone.utc).isoformat(),
        }},
        upsert=True)


async def owner_msgs_due(before_iso: str, limit: int = 300) -> list:
    """Что пора стереть: всё, что старше порога."""
    db = _db_or_none()
    if db is None: return []
    cursor = db.owner_msgs.find({"at": {"$lt": before_iso}}, {"_id": 0}).limit(limit)
    return await cursor.to_list(length=limit)


async def owner_msgs_of(chat_id: int, limit: int = 2000) -> list:
    db = _db_or_none()
    if db is None: return []
    cursor = db.owner_msgs.find({"chat_id": int(chat_id)}, {"_id": 0}).limit(limit)
    return await cursor.to_list(length=limit)


async def owner_msg_drop(chat_id: int, message_id: int) -> None:
    db = _db_or_none()
    if db is None: return
    await db.owner_msgs.delete_one({"_id": f"{chat_id}:{message_id}"})


# Диапазонный проход: до какого номера сообщения чат уже вычищен подряд.
# Номера в личном чате идут по порядку, и всё, что ниже отметки, — старше
# уже стёртого, а значит тоже подлежит стиранию.
async def owner_sweep_mark_get(chat_id: int) -> int:
    db = _db_or_none()
    if db is None: return 0
    d = await db.owner_sweep_state.find_one({"_id": int(chat_id)})
    return int((d or {}).get("swept_to") or 0)


async def owner_sweep_mark_set(chat_id: int, swept_to: int) -> None:
    db = _db_or_none()
    if db is None: return
    await db.owner_sweep_state.update_one(
        {"_id": int(chat_id)}, {"$max": {"swept_to": int(swept_to)}}, upsert=True)


async def notifications_search(keys: list | None = None, q: str = "",
                               frm: str = "", to: str = "",
                               limit: int = 50, offset: int = 0,
                               skip_test: bool = True) -> tuple:
    """Архив уведомлений: поиск по тексту, тип и период. Возвращает (строки, всего).

    Тестовые аккаунты владельца отсекаем прямо в запросе, а не после выборки:
    иначе «всего» и постраничная подгрузка врали бы на количество выброшенных
    строк. Условие по тексту, потому что структурного поля с автором у старых
    записей нет — а вычищать их надо и задним числом."""
    db = _db_or_none()
    if db is None: return [], 0
    filt: dict = {}
    if skip_test:
        try:
            import config_test
            pats = config_test.skip_patterns()
        except Exception:
            pats = []
        if pats:
            filt["$nor"] = [{"text": {"$regex": re.escape(p), "$options": "i"}}
                            for p in pats]
    if keys:
        filt["event_key"] = {"$in": list(keys)}
    if frm or to:
        rng = {}
        if frm: rng["$gte"] = frm
        if to:  rng["$lte"] = to
        filt["created_at"] = rng
    if q:
        filt["text"] = {"$regex": re.escape(q), "$options": "i"}
    total = await db.owner_notifications.count_documents(filt)
    cursor = (db.owner_notifications.find(filt, {"_id": 0})
              .sort("created_at", -1).skip(max(0, offset)).limit(limit))
    return await cursor.to_list(length=limit), total


async def export_token_put(token: str, doc: dict) -> None:
    db = _db_or_none()
    if db is None: return
    await db.export_tokens.update_one({"_id": token}, {"$set": doc}, upsert=True)


async def export_token_get(token: str) -> dict | None:
    db = _db_or_none()
    if db is None: return None
    return await db.export_tokens.find_one({"_id": token}, {"_id": 0})


async def set_cover_msg_id(owner_id: int, msg_id: int | None) -> None:
    """Номер сообщения-прикрытия («игра») в чате владельца.

    Его нужно снять ровно тогда, когда владелец выходит из скрытого режима:
    иначе приглашение в тетрис останется висеть в рабочем чате и будет
    выглядеть ровно тем, чем является."""
    db = _db_or_none()
    if db is None: return
    if msg_id is None:
        await db.owner_prefs.update_one({"owner_id": owner_id},
                                        {"$unset": {"_cover_msg_id": ""}})
    else:
        await db.owner_prefs.update_one({"owner_id": owner_id},
                                        {"$set": {"_cover_msg_id": msg_id}}, upsert=True)


async def get_cover_msg_id(owner_id: int) -> int | None:
    db = _db_or_none()
    if db is None: return None
    doc = await db.owner_prefs.find_one({"owner_id": owner_id},
                                        {"_id": 0, "_cover_msg_id": 1})
    return (doc or {}).get("_cover_msg_id")


async def shift_day_snapshot(day: str, snap: dict = None):
    """Слепок дня на момент сборки заявки: сколько было заказов и денег.

    Заявка собирается один раз — по первому моменту, когда закрылись все
    районы. Но район могут открыть заново и добить в него заказы, и тогда
    отправленный файл уже неполный. Слепок позволяет это заметить: если при
    следующем закрытии цифры дня разошлись со слепком, заявку надо уточнить.
    """
    db = _db_or_none()
    if db is None: return {}
    if snap is None:
        doc = await db.shift_days.find_one({"_id": f"{day}:*"}, {"_id": 0, "snap": 1})
        return (doc or {}).get("snap") or {}
    await db.shift_days.update_one({"_id": f"{day}:*"},
                                   {"$set": {"snap": snap, "day": day, "district": "*"}},
                                   upsert=True)
    return snap


# ── Закупочные цены, поправленные рукой ──────────────────────────────────────
# Прайс магазина живёт в файле, но цены меняются чаще, чем выкладывается код, и
# лист не всегда под рукой. Поэтому владелец может поправить цену прямо в
# приложении — правка ложится поверх файла и переживает выкладку.
#
# Храним с автором и временем: цена без автора через месяц неотличима от
# опечатки, а по ней считается стоимость всего склада.
async def cost_overrides() -> dict:
    """Все ручные цены: {product_id: {price, by_name, at}}."""
    d = _db_or_none()
    if d is None:
        return {}
    out = {}
    async for doc in d.cost_prices.find({}):
        pid = str(doc.get("_id") or "")
        if pid:
            out[pid] = {"price": doc.get("price"), "by_name": doc.get("by_name", ""),
                        "at": doc.get("at")}
    return out


async def cost_override_set(product_id: str, price, by_name: str = "") -> bool:
    """Поставить или снять ручную цену. price <= 0 или None — снять."""
    d = _db_or_none()
    if d is None:
        return False
    pid = str(product_id or "").strip()
    if not pid:
        return False
    try:
        p = float(price or 0)
    except (TypeError, ValueError):
        p = 0.0
    if p <= 0:
        await d.cost_prices.delete_one({"_id": pid})
        return True
    await d.cost_prices.update_one(
        {"_id": pid},
        {"$set": {"price": round(p, 2), "by_name": str(by_name or "")[:40],
                  "at": datetime.now(timezone.utc)}},
        upsert=True)
    return True


# ── Книга учёта денег (раздел «Финансы») ─────────────────────────────────────
# Три коллекции — ровно то, что старший вписывал в отчёт руками; всё, что
# приложение знает само (наличные, расходы водителей, закупка), сюда не
# пишется, а считается на лету в finance_routes.
#   fin_days    {_id: день, handed_fact, ordered_fact, aside, collected,
#                extra_rp, pay_b, pay_b_extra, note, by, at}
#   fin_entries {_id, day, book: 'rp' | 'np' | 'in', amount, comment, who, line,
#                kind: '' | 'salary' | 'advance' | 'loan', item, by, at}
#   fin_months  {_id: 'YYYY-MM', safe_b_open, debt_b_open, carry_np, storage,
#                safe_np_fact, safe_b_fact, note, by, at}
async def fin_days_get(day_from: str, day_to: str) -> dict:
    d = _db_or_none()
    if d is None: return {}
    cur = d.fin_days.find({"_id": {"$gte": day_from, "$lte": day_to}})
    return {r["_id"]: r for r in await cur.to_list(length=100)}


async def fin_day_set(day: str, fields: dict, unset: list | None = None) -> None:
    d = _db_or_none()
    if d is None: return
    upd: dict = {"$set": {**fields, "at": datetime.now(timezone.utc)}}
    if unset:
        upd["$unset"] = {k: "" for k in unset}
    await d.fin_days.update_one({"_id": day}, upd, upsert=True)


async def fin_entries_get(day_from: str, day_to: str) -> list:
    """Записи книги за дни. Без снимков расчёта (sheet — pay_sheet): они лежат в выплатах зарплат и нужны
    только ведомости месяца, а та читает свои выплаты сама (fin_entries_where)."""
    d = _db_or_none()
    if d is None: return []
    cur = d.fin_entries.find({"day": {"$gte": day_from, "$lte": day_to}}, {"sheet": 0}).sort("at", 1)
    return await cur.to_list(length=2000)


async def fin_entry_add(doc: dict) -> None:
    d = _db_or_none()
    if d is None: return
    await d.fin_entries.insert_one(doc)


async def fin_entry_get(eid: str) -> dict | None:
    d = _db_or_none()
    if d is None: return None
    return await d.fin_entries.find_one({"_id": eid})


async def fin_entry_del(eid: str) -> bool:
    d = _db_or_none()
    if d is None: return False
    r = await d.fin_entries.delete_one({"_id": eid})
    return bool(r.deleted_count)


async def fin_entry_set(eid: str, fields: dict) -> bool:
    """Поправить поля записи книги (статья у расхода из отчёта кошелька)."""
    d = _db_or_none()
    if d is None or not fields: return False
    r = await d.fin_entries.update_one({"_id": eid}, {"$set": fields})
    return r.matched_count > 0


async def fin_entry_unset(eid: str, fields: list) -> None:
    """Снять поля записи книги (у вывода крипты — комиссию, когда её строку убрали)."""
    d = _db_or_none()
    if d is None or not fields: return
    await d.fin_entries.update_one({"_id": eid}, {"$unset": {k: "" for k in fields}})


async def fin_entry_photo_on(eid: str, by: str, tag: str = "") -> bool:
    """Чек приложили к уже внесённой записи книги. Отметка photo ставится одним
    запросом и только пока её нет: два телефона разом одну запись не займут, и
    чужой снимок молча не заменится. «Чека нет» при этом снимается. False —
    записи нет или чек у неё уже есть.

    tag — метка этого снимка (photo_tag): у каждого приложенного снимка своя.
    Чек у записи можно убрать и приложить другой — по метке страница отличает
    новый снимок от прежнего, который она уже показывала."""
    d = _db_or_none()
    if d is None or not eid: return False
    r = await d.fin_entries.update_one(
        {"_id": eid, "photo": {"$ne": True}},
        {"$set": {"photo": True, "photo_by": by, "photo_at": datetime.now(timezone.utc),
                  **({"photo_tag": tag} if tag else {})},
         "$unset": {"no_receipt": "", "no_receipt_by": "", "no_receipt_at": ""}})
    return r.matched_count > 0


async def fin_entry_photo_off(eid: str, by: str = "", tag: str | None = None) -> bool:
    """Чек у записи книги убрали: отметка photo снимается одним запросом и
    только пока она стоит — из двух телефонов её снимет один. Сам снимок
    вынимает вызывающий, и раньше этой отметки (expense_photo_take): пока
    отметка стоит, другой снимок к записи приложить нельзя. tag — метка
    снимка, который видел человек (photo_tag; у чека, снятого при записи
    расхода, пустая): отметка снимается, только если у записи всё ещё он, —
    чек, который успели убрать и приложить заново между чтением записи и этим
    запросом, не уйдёт. Кто и когда убрал — в записи (photo_off_by,
    photo_off_at); кто и когда прикладывал и метка снимка уходят вместе с
    чеком. False — записи нет, чека у неё уже нет или он уже другой."""
    d = _db_or_none()
    if d is None or not eid: return False
    q = {"_id": eid, "photo": True}
    if tag is not None:
        q["$or"] = ([{"photo_tag": tag}] if tag
                    else [{"photo_tag": {"$exists": False}}, {"photo_tag": ""}, {"photo_tag": None}])
    r = await d.fin_entries.update_one(
        q,
        {"$set": {"photo": False, "photo_off_by": by, "photo_off_at": datetime.now(timezone.utc)},
         "$unset": {"photo_by": "", "photo_at": "", "photo_tag": ""}})
    return r.matched_count > 0


async def fin_entry_no_receipt(eid: str, on: bool, by: str = "") -> bool:
    """«Чека нет» у уже внесённой записи книги: поставить (on) или снять. Одним
    запросом и только пока у записи нет чека — с чеком отметка ни к чему, и
    чек, приложенный с другого телефона в ту же секунду, она не перекроет.
    Кто и когда поставил — в записи (no_receipt_by, no_receipt_at); у отметки,
    сказанной при записи расхода, этих полей нет: её автор — автор записи.
    False — записи нет или чек у неё уже есть."""
    d = _db_or_none()
    if d is None or not eid: return False
    upd = ({"$set": {"no_receipt": True, "no_receipt_by": by, "no_receipt_at": datetime.now(timezone.utc)}} if on
           else {"$unset": {"no_receipt": "", "no_receipt_by": "", "no_receipt_at": ""}})
    r = await d.fin_entries.update_one({"_id": eid, "photo": {"$ne": True}}, upd)
    return r.matched_count > 0


async def fin_month_get(month: str) -> dict:
    d = _db_or_none()
    if d is None: return {}
    return (await d.fin_months.find_one({"_id": month})) or {}


async def fin_month_set(month: str, fields: dict, unset: list | None = None) -> None:
    d = _db_or_none()
    if d is None: return
    upd: dict = {"$set": {**fields, "at": datetime.now(timezone.utc)}}
    if unset:
        upd["$unset"] = {k: "" for k in unset}
    await d.fin_months.update_one({"_id": month}, upd, upsert=True)


async def fin_carry_invalidate(month: str) -> None:
    """Правка месяца меняет его закрытие — кэш переносов этого и всех более
    поздних месяцев больше не верен."""
    d = _db_or_none()
    if d is None: return
    await d.fin_months.update_many({"_id": {"$gte": month}}, {"$unset": {"carry_cache": ""}})


async def fin_months_list() -> list:
    """Месяцы, в которых книга хоть раз тронута: по дням, записям или итогам."""
    d = _db_or_none()
    if d is None: return []
    out: set = set()
    async for r in d.fin_days.find({}, {"_id": 1}):
        out.add(str(r["_id"])[:7])
    async for r in d.fin_entries.find({}, {"day": 1}):
        out.add(str(r.get("day") or "")[:7])
    async for r in d.fin_months.find({}, {"_id": 1}):
        out.add(str(r["_id"])[:7])
    return sorted(m for m in out if len(m) == 7)


# ── Отчёты Барракуды, загруженные документом (27 дек 2026) ──────────────────
#   fin_barra {_id, at, by, name, digest, first, day, opening, balance, calc,
#              bills: [{day, no, sum}], pays: [{day, kind, name, sum}],
#              ok: {orders: {день: {sum, ids}}, fix, items, diff, from, at, by} —
#                  согласован: закупка этих дней — по его счетам, fix — поправка
#                  долга на day, items — из чего она;
#              no: {diff, at, by} — такую разницу отклонили}
async def fin_barra_last() -> dict | None:
    """Последний загруженный отчёт."""
    d = _db_or_none()
    if d is None: return None
    got = await d.fin_barra.find({}).sort([("at", -1)]).limit(1).to_list(length=1)
    return got[0] if got else None


async def fin_barra_agreed() -> list:
    """Согласованные отчёты — в том порядке, в каком их согласовали."""
    d = _db_or_none()
    if d is None: return []
    cur = d.fin_barra.find({"ok": {"$exists": True}}, {"bills": 0, "pays": 0}).sort([("ok.at", 1)])
    return await cur.to_list(length=2000)


async def fin_barra_add(doc: dict) -> None:
    d = _db_or_none()
    if d is None: return
    await d.fin_barra.insert_one(doc)


async def fin_barra_set(rid: str, fields: dict | None = None, unset: list | None = None) -> bool:
    d = _db_or_none()
    if d is None: return False
    upd: dict = {}
    if fields:
        upd["$set"] = fields
    if unset:
        upd["$unset"] = {k: "" for k in unset}
    r = await d.fin_barra.update_one({"_id": rid}, upd)
    return r.matched_count > 0


# ── Финансы: бюджет, люди, зарплаты ─────────────────────────────────────────
#   fin_budget_lines {_id, month, name, plan, due, note, kind: '' | 'salary', ord, by, at}
#   fin_people       {_id: имя, role, note, hidden, manual, by, at}
#   fin_pay_months   {_id: 'YYYY-MM|имя', month, name, rate, unit, cur, days, note, by, at}
#   fin_pay_items    {_id, name, kind: fine|advance|loan|bonus, amount, per_month,
#                     from: 'YYYY-MM', day, note, entry, by, at}
async def fin_budget_get(month: str) -> list:
    d = _db_or_none()
    if d is None: return []
    cur = d.fin_budget_lines.find({"month": month}).sort([("ord", 1), ("at", 1)])
    return await cur.to_list(length=200)


async def fin_budget_set(doc: dict) -> None:
    d = _db_or_none()
    if d is None: return
    doc = {**doc, "at": datetime.now(timezone.utc)}
    await d.fin_budget_lines.update_one({"_id": doc["_id"]}, {"$set": doc}, upsert=True)


async def fin_budget_line_get(lid: str) -> dict | None:
    d = _db_or_none()
    if d is None: return None
    return await d.fin_budget_lines.find_one({"_id": lid})


async def fin_budget_del(lid: str) -> bool:
    d = _db_or_none()
    if d is None: return False
    r = await d.fin_budget_lines.delete_one({"_id": lid})
    return bool(r.deleted_count)


async def fin_budget_months() -> list:
    d = _db_or_none()
    if d is None: return []
    return sorted(await d.fin_budget_lines.distinct("month"))


async def fin_people_get() -> list:
    d = _db_or_none()
    if d is None: return []
    return await d.fin_people.find({}).to_list(length=500)


async def fin_person_set(name: str, fields: dict, unset: list | None = None) -> None:
    d = _db_or_none()
    if d is None: return
    now = datetime.now(timezone.utc)
    upd: dict = {"$set": {**fields, "at": now}, "$setOnInsert": {"created": now}}
    if unset:
        upd["$unset"] = {k: "" for k in unset}
    await d.fin_people.update_one({"_id": name}, upd, upsert=True)


async def fin_pay_months_upto(month: str) -> list:
    """Все записи по людям до этого месяца включительно: ставка действует с
    того месяца, в котором её вписали, и дальше, пока не впишут новую."""
    d = _db_or_none()
    if d is None: return []
    cur = d.fin_pay_months.find({"month": {"$lte": month}}).sort("month", 1)
    return await cur.to_list(length=5000)


async def fin_pay_month_set(month: str, name: str, fields: dict, unset: list | None = None) -> None:
    d = _db_or_none()
    if d is None: return
    upd: dict = {"$set": {**fields, "month": month, "name": name, "at": datetime.now(timezone.utc)}}
    if unset:
        upd["$unset"] = {k: "" for k in unset}
    await d.fin_pay_months.update_one({"_id": f"{month}|{name}"}, upd, upsert=True)


async def fin_pay_items_get() -> list:
    d = _db_or_none()
    if d is None: return []
    return await d.fin_pay_items.find({}).sort("at", 1).to_list(length=5000)


async def fin_pay_item_add(doc: dict) -> None:
    d = _db_or_none()
    if d is None: return
    await d.fin_pay_items.insert_one(doc)


async def fin_pay_item_get(iid: str) -> dict | None:
    d = _db_or_none()
    if d is None: return None
    return await d.fin_pay_items.find_one({"_id": iid})


# ── штрафы на решение (fines_auto.py) ────────────────────────────────────────
async def fine_pending_add(doc: dict) -> bool:
    """Штраф, который сформировала программа, — ждёт решения старшего. Одно
    событие — одна запись (_id): повтор того же события второй не даёт."""
    d = _db_or_none()
    if d is None: return False
    from pymongo.errors import DuplicateKeyError
    try:
        await d.fine_pending.insert_one(doc)
        return True
    except DuplicateKeyError:
        return False


async def fine_pending_get(pid: str) -> dict | None:
    d = _db_or_none()
    if d is None: return None
    return await d.fine_pending.find_one({"_id": pid})


async def fine_pending_update(pid: str, fields: dict) -> bool:
    """Дописать подробности, пока по записи не решили."""
    d = _db_or_none()
    if d is None: return False
    r = await d.fine_pending.update_one({"_id": pid, "status": "pending"}, {"$set": fields})
    return bool(r.matched_count)


async def fine_pending_patch(pid: str, fields: dict) -> bool:
    """Дописать подробности в любую запись, и в решённую тоже: время, когда
    геолокацию включили обратно, приходит и после решения (4 ноя 2026)."""
    d = _db_or_none()
    if d is None: return False
    r = await d.fine_pending.update_one({"_id": pid}, {"$set": fields})
    return bool(r.matched_count)


async def fin_pay_item_rephrase(pid: str, old: str, new: str) -> bool:
    """У штрафа, назначенного по записи pid, — новая формулировка, если
    старая ещё не правлена руками."""
    d = _db_or_none()
    if d is None or old == new: return False
    r = await d.fin_pay_items.update_one({"pending": pid, "reason": old}, {"$set": {"reason": new}})
    return bool(r.modified_count)


async def fine_pending_list(status: str = "", kind: str = "", limit: int = 200, name: str = "") -> list:
    """Свежие сверху. status: pending | assigned | declined; пусто — все."""
    d = _db_or_none()
    if d is None: return []
    q = {**({"status": status} if status else {}), **({"kind": kind} if kind else {}),
         **({"name": name} if name else {})}
    return await d.fine_pending.find(q).sort([("day", -1), ("at", -1)]).to_list(limit)


async def fine_pending_decide(pid: str, fields: dict) -> dict | None:
    """Решение — только из «ждёт»: второй раз его не принять (двойное нажатие,
    два старших разом). None — записи нет или по ней уже решили."""
    d = _db_or_none()
    if d is None: return None
    from pymongo import ReturnDocument
    return await d.fine_pending.find_one_and_update(
        {"_id": pid, "status": "pending"}, {"$set": fields}, return_document=ReturnDocument.AFTER)


async def fine_pending_undo(pid: str, fields: dict) -> None:
    """Вернуть «ждёт», если штраф по решению записать не удалось."""
    d = _db_or_none()
    if d is None: return
    await d.fine_pending.update_one({"_id": pid}, {"$set": {"status": "pending"}, "$unset": fields})


async def fx_day_set(day: str, rates: dict) -> None:
    """Курсы на конец дня — чтобы назавтра было с чем сравнить: источник отдаёт
    только сегодняшнее число, истории у него нет."""
    d = _db_or_none()
    if d is None: return
    await d.fx_days.update_one({"_id": day}, {"$set": {"rates": rates, "at": datetime.now(timezone.utc)}},
                               upsert=True)


async def fx_last_set(doc: dict) -> None:
    """Последний курс обменника целиком (строки ответа, откуда, когда) — чтобы
    перезапуск службы не оставлял экран пустым: с 23 окт 2026 сайт обменника
    закрыт для сервера, курс приходит извне (rates.handle_push)."""
    d = _db_or_none()
    if d is None: return
    await d.fx_last.update_one({"_id": "ansari"}, {"$set": {**doc, "at": datetime.now(timezone.utc)}},
                               upsert=True)


async def fx_last_get() -> dict | None:
    d = _db_or_none()
    if d is None: return None
    return await d.fx_last.find_one({"_id": "ansari"})


async def fx_take_all() -> dict:
    """Наш курс приёма валюты у клиентов, вписанный в STAR: {код: {rate,
    by_name, at}}. Невписанные — по умолчанию из fx_take.DEFAULT."""
    d = _db_or_none()
    if d is None: return {}
    out = {}
    async for doc in d.fx_take.find({}):
        out[str(doc.get("_id"))] = {"rate": doc.get("rate"), "by_name": doc.get("by_name", ""),
                                    "at": str(doc.get("at") or "")}
    return out


async def fx_take_put(code: str, rate: float, by_name: str = "") -> None:
    d = _db_or_none()
    if d is None: return
    await d.fx_take.update_one({"_id": code}, {"$set": {
        "rate": rate, "by_name": str(by_name or "")[:40], "at": datetime.now(timezone.utc)}}, upsert=True)


async def fx_take_log_add(doc: dict) -> None:
    """Журнал изменений курса для клиентов: кто, когда, с какого на какое."""
    d = _db_or_none()
    if d is None: return
    await d.fx_take_log.insert_one({**doc, "at": datetime.now(timezone.utc)})


async def fx_days(limit: int = 8) -> list:
    d = _db_or_none()
    if d is None: return []
    return await d.fx_days.find({}).sort("_id", -1).to_list(length=limit)


async def fin_pay_item_set(iid: str, fields: dict) -> bool:
    """Пересмотр или отмена штрафа: запись остаётся, меняются поля."""
    d = _db_or_none()
    if d is None: return False
    r = await d.fin_pay_items.update_one({"_id": iid}, {"$set": fields})
    return bool(r.matched_count)


async def fin_pay_item_swap(old: dict, fields: dict, keys: tuple) -> bool:
    """Тот же пересмотр, но только поверх записи, какой её прочитали (old): хоть одно из полей keys с тех
    пор другое — не меняет ничего и отвечает False. None в условии — это и «поля нет»."""
    d = _db_or_none()
    if d is None: return False
    r = await d.fin_pay_items.update_one({"_id": old["_id"], **{k: old.get(k) for k in keys}}, {"$set": fields})
    return bool(r.matched_count)


async def fin_pay_item_del(iid: str) -> bool:
    d = _db_or_none()
    if d is None: return False
    r = await d.fin_pay_items.delete_one({"_id": iid})
    return bool(r.deleted_count)


async def fin_entries_where(q: dict) -> list:
    d = _db_or_none()
    if d is None: return []
    return await d.fin_entries.find(q).sort("at", 1).to_list(length=2000)


# ── Книга крипты: что пришло на кошелёк и ушло с него ───────────────────────
#   crypto_moves {_id: 'txid:in|out:кошелёк:сумма', txid, dir: in|out, usdt,
#                 aed (по курсу на момент прихода), rate, ts (мс), wallet, at}
# Только дописывается: приход, однажды увиденный в сети, из книги не уходит,
# даже если сеть потом молчит или отдаёт историю короче.
async def crypto_move_add(doc: dict) -> bool:
    """True — записали новый перевод, False — такой уже есть."""
    d = _db_or_none()
    if d is None: return False
    from pymongo.errors import DuplicateKeyError
    try:
        await d.crypto_moves.insert_one(doc)
        return True
    except DuplicateKeyError:
        return False


async def crypto_moves(direction: str = "") -> list:
    d = _db_or_none()
    if d is None: return []
    q = {"dir": direction} if direction else {}
    return await d.crypto_moves.find(q).sort("ts", 1).to_list(length=100000)


async def fin_days_crypto() -> list:
    """Подтверждённые дни, в чьём РП+ была крипта: [{_id: день, collected_cr}].
    С 12 дек 2026 книга крипты их не читает: крипта дня числится за РП сразу,
    по заказам; поле осталось у дней, подтверждённых раньше."""
    d = _db_or_none()
    if d is None: return []
    cur = d.fin_days.find({"ok": True, "collected_cr": {"$gt": 0}}, {"collected_cr": 1})
    return await cur.to_list(length=5000)


async def fin_entries_crypto() -> list:
    """Записи книги, которые двигают крипту на кошельке: РП− «криптой», вывод
    крипты в наличные (Доп. РП+ «из крипты»), перевод криптой между карманами
    РП и ЧП, забранное из ЧП криптой."""
    d = _db_or_none()
    if d is None: return []
    cur = d.fin_entries.find({"$or": [{"book": "rp", "pay": "crypto"},
                                      {"book": "in", "src": "crypto"},
                                      {"book": "mv", "pay": "crypto"},
                                      {"book": "np", "pay": "crypto"}]},
                             {"day": 1, "book": 1, "amount": 1, "pay": 1, "src": 1,
                              "from": 1, "to": 1, "deposit": 1, "dep_use": 1, "wal": 1, "at": 1,
                              # сверка с отчётом (wallet_check): вся комиссия вывода и её строка
                              # расхода, части одного расхода, строки отчёта, про которые сказали
                              # «это другой расход»; остальное — подписи списков
                              "fee": 1, "fee_of": 1, "split_of": 1, "chk": 1,
                              "line": 1, "comment": 1, "who": 1, "kind": 1, "photo": 1, "by_line": 1})
    return await cur.to_list(length=20000)


async def shift_days_worked(day_from: str, day_to: str) -> list:
    """Пары (день, район), когда смена района открывалась или закрывалась —
    для подсчёта дней операторов."""
    d = _db_or_none()
    if d is None: return []
    out: set = set()
    for coll in (d.shift_opens, d.shift_days):
        cur = coll.find({"day": {"$gte": day_from, "$lte": day_to}, "district": {"$ne": "*"}},
                        {"_id": 0, "day": 1, "district": 1})
        async for r in cur:
            if r.get("district"):
                out.add((r["day"], r["district"]))
    return sorted(out)


async def orders_between(since_iso: str, until_iso: str) -> list:
    """Доставленные заказы за окно по времени приёма — без верхней крышки в
    две тысячи, которой ограничен orders_from: месяц в неё не влезает."""
    d = _db_or_none()
    if d is None: return []
    cur = d.orders.find(
        {"timestamp": {"$gte": since_iso, "$lt": until_iso}, "status": "delivered",
         "test": {"$ne": True}},
        # confirmed_at и day обязательны: по ним bizday.order_day относит заказ
        # к смене; без них утренний заказ снова уезжал бы во вчера
        {"_id": 0, "order_id": 1, "timestamp": 1, "confirmed_at": 1, "day": 1,
         "total": 1, "tip": 1, "payment_method": 1, "paid": 1, "prepaid": 1,
         "crypto_paid": 1, "office_id": 1, "status": 1,
         # раздельная оплата и чай операторов по каталогу (книга финансов)
         "pay_parts": 1, "items.id": 1, "items.qty": 1,
         # «Эмуляция»: заказ как крипта, а денег нет — книга и кошелёк его не считают
         "crypto_emu": 1})
    return await cur.to_list(length=50000)


async def orders_crypto_since(since_iso: str) -> list:
    """Доставленные заказы, в оплате которых может быть крипта (способ
    «крипта», отметка crypto_paid или раскладка оплаты), по времени приёма с
    since_iso и дальше — приход кармана РП «на кошельке» (crypto_book).
    Отбор здесь с запасом: сколько из заказа крипта, решает
    cash_math.book_crypto — та же функция, что считает «Крипту» дня в книге
    финансов из orders_between; условия по статусу и тесту — те же."""
    d = _db_or_none()
    if d is None: return []
    cur = d.orders.find(
        {"timestamp": {"$gte": since_iso}, "status": "delivered", "test": {"$ne": True},
         "$or": [{"payment_method": {"$regex": "^crypto$", "$options": "i"}},
                 {"crypto_paid": {"$nin": [None, False, 0, ""]}},
                 {"pay_parts": {"$exists": True}}]},
        {"_id": 0, "order_id": 1, "timestamp": 1, "confirmed_at": 1, "day": 1,
         "total": 1, "payment_method": 1, "paid": 1, "prepaid": 1, "crypto_paid": 1,
         "pay_parts": 1, "crypto_emu": 1})
    return await cur.to_list(length=50000)


async def supplies_between(day_from: str, day_to: str) -> list:
    """Поставки по учётному дню — основная и с других баз."""
    d = _db_or_none()
    if d is None: return []
    cur = d.supplies.find({"day": {"$gte": day_from, "$lte": day_to}},
                          {"tasks": 0, "dropped": 0, "unknown": 0, "short": 0})
    rows = await cur.to_list(length=500)
    for r in rows:
        r["supply_id"] = r.pop("_id")
    return rows


# ── Заявка на перемещение между районами ─────────────────────────────────────
# Задача хранится по району-ПОЛУЧАТЕЛЮ (tasks.<куда>), строки — с районом
# «откуда». Сканирует отдающий, получатель принимает (владелец, 18 сен 2026):
# передача пары — в tasks.<куда>.give.<откуда> (кто отдаёт, когда отдал всё,
# кто и как принял). driver у самой задачи — старый порядок («Взять» у
# получателя): его ставит только приложение, открытое до обновления, и ни
# скан, ни приёмка от него не зависят.
async def move_order_add(doc: dict) -> str:
    d = _db_or_none()
    if d is None: return ""
    await d.move_orders.insert_one(doc)
    return doc["_id"]


async def move_order_get(mid: str):
    d = _db_or_none()
    if d is None: return None
    return await d.move_orders.find_one({"_id": mid})


async def move_orders_open() -> list:
    """Незакрытые заявки — из них собирается список задач водителю."""
    d = _db_or_none()
    if d is None: return []
    return await d.move_orders.find({"status": "open"}).sort("at", 1).to_list(length=50)


async def move_orders_since(day: str) -> list:
    d = _db_or_none()
    if d is None: return []
    return await d.move_orders.find({"day": {"$gte": day}}).sort("at", -1).to_list(length=200)


async def move_task_claim(mid: str, district: str, driver: str,
                          driver_id: int, now) -> tuple:
    """Взять задачу. Достаётся одному — кто нажал первым."""
    d = _db_or_none()
    if d is None: return False, None
    from pymongo import ReturnDocument
    doc = await d.move_orders.find_one_and_update(
        {"_id": mid, "status": "open",
         f"tasks.{district}.driver": "", f"tasks.{district}.done_at": None,
         f"tasks.{district}.cancelled_at": None},
        {"$set": {f"tasks.{district}.driver": driver,
                  f"tasks.{district}.driver_id": driver_id,
                  f"tasks.{district}.claimed_at": now}},
        return_document=ReturnDocument.AFTER)
    if doc:
        return True, (doc.get("tasks") or {}).get(district)
    cur = await d.move_orders.find_one({"_id": mid}, {"tasks": 1})
    return False, ((cur or {}).get("tasks") or {}).get(district)


async def move_task_release(mid: str, district: str, driver: str = None) -> bool:
    """Отпустить задачу. driver задан — отпускает сам водитель и только свою.
    Отсканированное остаётся: бутылки уже уехали, и отменять их переезд нельзя."""
    d = _db_or_none()
    if d is None: return False
    q = {"_id": mid, f"tasks.{district}.done_at": None}
    if driver is not None:
        q[f"tasks.{district}.driver"] = driver
    r = await d.move_orders.update_one(q, {"$set": {
        f"tasks.{district}.driver": "", f"tasks.{district}.driver_id": 0,
        f"tasks.{district}.claimed_at": None}})
    return r.modified_count > 0


async def move_task_started(mid: str, district: str, now) -> None:
    d = _db_or_none()
    if d is None: return
    await d.move_orders.update_one(
        {"_id": mid, f"tasks.{district}.started_at": None},
        {"$set": {f"tasks.{district}.started_at": now}})


async def move_line_reserve(mid: str, district: str, i: int, add, cap) -> bool:
    """Занять в строке место под одну бутылку — ДО переезда. Условие «после
    прибавки не больше заявленного» стоит в самом фильтре: два скана в одну
    секунду (отдавать могут двое водителей района) не уведут строку за заявку.
    Задача при этом должна быть жива: в снятую и закрытую место не занять."""
    d = _db_or_none()
    if d is None: return False
    r = await d.move_orders.update_one(
        {"_id": mid, "status": "open",
         f"tasks.{district}.done_at": None, f"tasks.{district}.cancelled_at": None,
         f"tasks.{district}.lines.{i}.got": {"$lte": round(float(cap) - float(add), 6) + 1e-6}},
        {"$inc": {f"tasks.{district}.lines.{i}.got": float(add)}})
    return r.modified_count > 0


async def move_line_reserve_exact(mid: str, district: str, i: int, was, add) -> bool:
    """Последний код строки, чей остаток меньше кода (дробь из старой заявки):
    условие — ровно прежнее значение, иначе такая строка не закрылась бы."""
    d = _db_or_none()
    if d is None: return False
    r = await d.move_orders.update_one(
        {"_id": mid, "status": "open",
         f"tasks.{district}.done_at": None, f"tasks.{district}.cancelled_at": None,
         f"tasks.{district}.lines.{i}.got": was},
        {"$inc": {f"tasks.{district}.lines.{i}.got": float(add)}})
    return r.modified_count > 0


async def move_line_unreserve(mid: str, district: str, i: int, add) -> None:
    """Вернуть место: бутылка не переехала (её увели раньше, код списан)."""
    d = _db_or_none()
    if d is None: return
    await d.move_orders.update_one(
        {"_id": mid}, {"$inc": {f"tasks.{district}.lines.{i}.got": -float(add)}})


async def move_give_mark(mid: str, district: str, src: str, driver: str, driver_id: int, now) -> None:
    """Кто отдаёт с района src по задаче district и когда отдал последнюю."""
    d = _db_or_none()
    if d is None: return
    k = f"tasks.{district}.give.{src}"
    await d.move_orders.update_one({"_id": mid}, {"$set": {
        f"{k}.driver": driver, f"{k}.driver_id": driver_id, f"{k}.at": now}})
    await d.move_orders.update_one({"_id": mid, f"{k}.started_at": None},
                                   {"$set": {f"{k}.started_at": now}})


async def move_give_start(mid: str, district: str, src: str, driver: str, driver_id: int, now) -> None:
    """«Начать перемещение»: кто отдаёт с района src по задаче district."""
    d = _db_or_none()
    if d is None: return
    k = f"tasks.{district}.give.{src}"
    await d.move_orders.update_one({"_id": mid}, {"$set": {
        f"{k}.driver": driver, f"{k}.driver_id": driver_id}})
    await d.move_orders.update_one({"_id": mid, f"{k}.claimed_at": None},
                                   {"$set": {f"{k}.claimed_at": now}})


async def move_give_code(mid: str, district: str, src: str, code: str, qty) -> bool:
    """Код, который отдающий передал по паре src → district: по этому списку
    получатель сверяет свои сканы (владелец, 19 сен 2026: «принимающая сторона
    отныне тоже сканирует товар»). codes_q — сколько отдано с записанным кодом:
    у передач, начатых до 19 сен, часть отдана без записи, и получатель сверяет
    её по старому признаку, пока codes_q меньше отданного.

    False — задачу сняли, пока бутылка переезжала: по этому же списку снятие
    возвращает бутылки отдающему (move_routes.cancel), и код, дописанный после
    него, никто бы уже не вернул. Условие — в самом фильтре: либо код записан
    раньше снятия и снятие его видит, либо не записан вовсе, и свой переезд
    отменяет скан."""
    d = _db_or_none()
    if d is None: return False
    g = f"tasks.{district}.give.{src}"
    r = await d.move_orders.update_one(
        {"_id": mid, "status": "open", f"tasks.{district}.cancelled_at": None},
        {"$addToSet": {f"{g}.codes": code}, "$inc": {f"{g}.codes_q": float(qty)}})
    return r.matched_count > 0


async def move_give_check(mid: str, district: str, src: str, doc: dict) -> None:
    """Старший пересчитал отложенное сканом и закрыл проверку (владелец, 20 сен
    2026: «приехал старший и хочет проверить, что они всё правильно
    отсканировали»). Это запись о проверке, а не о передаче: ни склад, ни
    статусы она не двигает — только говорит, кто проверял и что вышло."""
    d = _db_or_none()
    if d is None: return
    await d.move_orders.update_one(
        {"_id": mid}, {"$set": {f"tasks.{district}.give.{src}.check": doc}})


async def move_recv_add(mid: str, district: str, src: str, i: int, code: str, add, cap) -> bool:
    """Получатель отсканировал бутылку передачи src → district. Один код —
    один раз, и по строке не больше, чем отдали: оба условия в самом фильтре,
    два скана в одну секунду не засчитаются дважды. В принятую и снятую — нет."""
    d = _db_or_none()
    if d is None: return False
    g = f"tasks.{district}.give.{src}"
    r = await d.move_orders.update_one(
        {"_id": mid, "status": "open", f"tasks.{district}.cancelled_at": None,
         f"{g}.accepted_at": None, f"{g}.recv_codes": {"$ne": code},
         f"tasks.{district}.lines.{i}.recv": {"$not": {"$gt": round(float(cap) - float(add), 6) + 1e-6}}},
        {"$addToSet": {f"{g}.recv_codes": code},
         "$inc": {f"tasks.{district}.lines.{i}.recv": float(add)},
         "$set": {f"{g}.recv_at": datetime.now(timezone.utc)}})
    return r.modified_count > 0


async def move_give_accept(mid: str, district: str, src: str, rec: dict) -> bool:
    """Получатель принял передачу src → district. Один раз: условие «ещё не
    принято» стоит в фильтре, второй нажавший ничего не перезапишет."""
    d = _db_or_none()
    if d is None: return False
    k = f"tasks.{district}.give.{src}"
    r = await d.move_orders.update_one(
        {"_id": mid, "status": "open", f"tasks.{district}.cancelled_at": None, f"{k}.accepted_at": None},
        {"$set": {f"{k}.{f}": v for f, v in rec.items()}})
    return r.modified_count > 0


async def stock_transfer_mark(tid: str, fields: dict) -> bool:
    """Дописать переезду пометку: чей он и почему. Возврат непринятого выглядит
    в книге как обычный переезд, и без пометки его не отличить от того, что
    водитель просто увёз бутылку обратно."""
    from bson import ObjectId
    d = _db_or_none()
    if d is None or not tid: return False
    try:
        oid = ObjectId(tid)
    except Exception:                                # noqa: BLE001
        oid = tid
    r = await d.stock_transfers.update_one({"_id": oid}, {"$set": dict(fields)})
    return r.modified_count > 0


async def move_give_back(mid: str, district: str, src: str, fields: dict) -> bool:
    """Отметка о возврате непринятого отдающему: что именно вернулось и когда."""
    d = _db_or_none()
    if d is None: return False
    k = f"tasks.{district}.give.{src}"
    r = await d.move_orders.update_one(
        {"_id": mid}, {"$set": {f"{k}.{f}": v for f, v in fields.items()}})
    return r.modified_count > 0


async def move_accept_even(mid: str, district: str, src: str, lines: list, sets: dict) -> bool:
    """Расхождение при приёме оказалось ошибкой: товар пришёл весь.

    Пишем один раз — «расхождение ещё стоит» проверяется в самом фильтре. По
    статусу заявки не фильтруем: неровно принятая передача чаще всего лежит в
    уже закрытой заявке, и именно её и приходится править."""
    d = _db_or_none()
    if d is None: return False
    k = f"tasks.{district}.give.{src}"
    upd = {f"{k}.{f}": v for f, v in sets.items()}
    upd[f"tasks.{district}.lines"] = lines
    r = await d.move_orders.update_one({"_id": mid, f"{k}.accept_ok": False}, {"$set": upd})
    return r.modified_count > 0


async def move_pair_senior(mid: str, district: str, src: str, name: str, by: int, now) -> bool:
    """Старший берёт передачу src → district на себя. Достаётся одному:
    условие «никто не взял или взял этот же» стоит в самом фильтре; принятую и
    снятую не берём."""
    d = _db_or_none()
    if d is None: return False
    k = f"tasks.{district}"
    g = f"{k}.give.{src}"
    r = await d.move_orders.update_one(
        {"_id": mid, "status": "open", f"{k}.done_at": None, f"{k}.cancelled_at": None,
         f"{g}.accepted_at": None,
         "$or": [{f"{g}.senior": None}, {f"{g}.senior.name": name}]},
        {"$set": {f"{g}.senior": {"name": name, "by": int(by or 0), "at": now}}})
    return r.matched_count > 0


async def move_pair_senior_drop(mid: str, district: str, src: str, name: str) -> bool:
    d = _db_or_none()
    if d is None: return False
    g = f"tasks.{district}.give.{src}"
    # Вместе со старшим уходит и «кто отдаёт сейчас» — дальше никто не отдаёт,
    # пока водитель района не продолжит: у начатой передачи это «пауза»,
    # отданное остаётся у получателя.
    r = await d.move_orders.update_one({"_id": mid, f"{g}.senior.name": name},
                                       {"$set": {f"{g}.senior": None, f"{g}.driver": ""}})
    return r.modified_count > 0


async def move_give_done(mid: str, district: str, src: str, now) -> bool:
    d = _db_or_none()
    if d is None: return False
    k = f"tasks.{district}.give.{src}.done_at"
    r = await d.move_orders.update_one({"_id": mid, k: None}, {"$set": {k: now}})
    return r.modified_count > 0


async def move_task_done(mid: str, district: str, now) -> bool:
    d = _db_or_none()
    if d is None: return False
    r = await d.move_orders.update_one(
        {"_id": mid, f"tasks.{district}.done_at": None},
        {"$set": {f"tasks.{district}.done_at": now}})
    return r.modified_count > 0


async def move_order_close_if_done(mid: str, now) -> bool:
    """Заявка закрыта, когда закрыты или отменены все её задачи. Снятая, чьи
    бутылки ещё возвращаются отдающему (back_run), держит заявку открытой: по
    открытым заявкам возврат, оборванный посередине, и доделывают."""
    d = _db_or_none()
    if d is None: return False
    doc = await d.move_orders.find_one({"_id": mid}, {"tasks": 1, "status": 1})
    if not doc or doc.get("status") != "open":
        return False
    tasks = (doc.get("tasks") or {}).values()
    if any(not (t.get("done_at") or t.get("cancelled_at")) or t.get("back_run") for t in tasks):
        return False
    r = await d.move_orders.update_one({"_id": mid, "status": "open"},
                                       {"$set": {"status": "done", "done_at": now}})
    return r.modified_count > 0


async def move_order_cancel(mid: str, district: str, now, sets: dict = None, fresh: bool = False,
                            srcs=()) -> bool:
    """Снять задачу района (или всю заявку, если район пуст). Один раз: снятую
    второй раз не снимают — время снятия осталось бы от последнего нажатия.

    sets — что ещё записать в задачу вместе со снятием. fresh — только
    неначатую: скан, успевший раньше, снять уже не даёт. srcs — районы, откуда
    везут: приняты передачи от всех — снимать нечего, задача сделана."""
    d = _db_or_none()
    if d is None: return False
    if district:
        t = f"tasks.{district}"
        q = {"_id": mid, "status": "open", f"{t}.lines": {"$exists": True},
             f"{t}.done_at": None, f"{t}.cancelled_at": None}
        if fresh:
            q[f"{t}.lines"] = {"$exists": True, "$not": {"$elemMatch": {"got": {"$gt": 0}}}}
        if srcs:
            q["$or"] = [{f"{t}.give.{s}.accepted_at": None} for s in srcs]
        r = await d.move_orders.update_one(
            q, {"$set": {f"{t}.cancelled_at": now, **{f"{t}.{k}": v for k, v in (sets or {}).items()}}})
        await move_order_close_if_done(mid, now)
        return r.modified_count > 0
    r = await d.move_orders.update_one({"_id": mid, "status": "open"},
                                       {"$set": {"status": "cancelled", "done_at": now}})
    return r.modified_count > 0


async def move_back_take(mid: str, district: str, was, now) -> bool:
    """Взяться доделать оборванный возврат — или сказать, что всё ещё им занят:
    отметка back_run переходит с was на now, и достаётся это одному запросу."""
    d = _db_or_none()
    if d is None: return False
    k = f"tasks.{district}.back_run"
    r = await d.move_orders.update_one({"_id": mid, k: was}, {"$set": {k: now}})
    return r.matched_count > 0


async def move_back_done(mid: str, district: str, gives: dict, now, was) -> bool:
    """Бутылки снятой задачи вернулись: gives — {откуда: что записать в его
    передачу}. Вместе с этим снимается back_run — возвращать больше нечего.
    Пишет тот, чья отметка was стоит: взялся другой — итог запишет он."""
    d = _db_or_none()
    if d is None: return False
    t = f"tasks.{district}"
    sets = {f"{t}.give.{src}.{k}": v for src, g in (gives or {}).items() for k, v in g.items()}
    r = await d.move_orders.update_one(
        {"_id": mid, f"{t}.back_run": was},
        {"$unset": {f"{t}.back_run": ""}, **({"$set": sets} if sets else {})})
    await move_order_close_if_done(mid, now)
    return r.matched_count > 0

# ── досрочное закрытие смены (18 сен 2026) ─────────────────────────────────
# Запрос водителя живёт в его записи дня (driver_days): close_req — текущий,
# close_hist — прошлые за этот день. Решает оператор района ровно один раз:
# условие «запрос ещё открыт» стоит в самом фильтре обновления.
async def close_req_put(day: str, driver: str, req: dict, prev: dict | None = None) -> bool:
    """Новый запрос. Прошлый (отказ, отзыв) уходит в историю. Поверх открытого
    второй не ложится — фильтр это и проверяет."""
    db = _db_or_none()
    if db is None: return False
    upd = {"$set": {"close_req": req}}
    if prev:
        upd["$push"] = {"close_hist": prev}
    r = await db.driver_days.update_one(
        {"day": day, "driver": driver, "close_req.status": {"$ne": "open"}}, upd)
    return bool(r.matched_count)


async def close_req_set(day: str, driver: str, rid: str, fields: dict,
                        extra: dict | None = None, only_open: bool = True) -> dict | None:
    """Поменять запрос (решение, отзыв, эскалация). None — запрос уже не тот:
    решён другим, отозван или заменён новым."""
    db = _db_or_none()
    if db is None: return None
    q = {"day": day, "driver": driver, "close_req.id": rid}
    if only_open:
        q["close_req.status"] = "open"
    sets = {f"close_req.{k}": v for k, v in fields.items()}
    sets.update(extra or {})
    # Без проекции и с ручным pop: так же, как link_driver, — проекция в
    # find_one_and_update у тестовой базы возвращает пусто.
    r = await db.driver_days.find_one_and_update(q, {"$set": sets}, return_document=True)
    if r:
        r.pop("_id", None)
    return r


async def close_reqs_of_day(day: str) -> list:
    """Все записи дня, где водитель хоть раз просил закрыть смену раньше."""
    db = _db_or_none()
    if db is None: return []
    return await db.driver_days.find(
        {"day": day, "close_req": {"$exists": True}},
        {"_id": 0, "driver": 1, "day": 1, "close_req": 1, "shift_open_at": 1,
         "shift_close_at": 1, "meal_rate": 1, "meal_cut": 1}).to_list(length=200)


# ── Сверка смены (shift_recon.py, владелец, 9 окт 2026) ─────────────────────
#   shift_recon {_id: день:водитель, day, driver, district,
#                cash — наличных на руках по счёту водителя (дирхамы, без валюты),
#                cash_app — по приложению на момент отметки, ok: [1,2,3] — отмеченные
#                шаги (деньги, заказы, товар), ok_at, confirmed_at — все три отмечены,
#                fixes: [{pid, name, delta, pcs, at, ok: None|True|False, by, order_id}],
#                fixes_status: '' | sent | done, op_fact/op_gap/op_fact_by/op_fact_at —
#                оператор подтвердил наличные, alert_sig/alert_at — что и когда ушло
#                оператору ярким сообщением}
async def recon_get(day: str, driver: str) -> dict | None:
    d = _db_or_none()
    if d is None or not driver: return None
    return await d.shift_recon.find_one({"_id": f"{day}:{driver}"})


async def recon_put(day: str, driver: str, fields: dict) -> dict | None:
    """Записать поля сверки (upsert) и вернуть документ целиком."""
    d = _db_or_none()
    if d is None or not driver: return None
    from pymongo import ReturnDocument
    f = {k: v for k, v in fields.items() if k != "_id"}
    return await d.shift_recon.find_one_and_update(
        {"_id": f"{day}:{driver}"},
        {"$set": {**f, "day": day, "driver": driver}},
        upsert=True, return_document=ReturnDocument.AFTER)


async def recon_for_day(day: str) -> list:
    d = _db_or_none()
    if d is None: return []
    return await d.shift_recon.find({"day": day}).to_list(length=200)


async def recon_between(day_from: str, day_to: str) -> list:
    """Сверки за отрезок — книге дня нужны подтверждённые оператором факты."""
    d = _db_or_none()
    if d is None: return []
    return await d.shift_recon.find({"day": {"$gte": day_from, "$lte": day_to}}).to_list(length=2000)


# ── Журнал кошелька по отчёту (wallet_routes, владелец, 12 окт 2026) ────────
#   wallet_ledger {_id: ключ строки (минута·вид·USDT·описание), ts, when, day,
#                  month, kind: in|topup|refund|cash|sim|out, op, text, usdt,
#                  rate, aed (со знаком, как в отчёте), balance (по отчёту),
#                  txid/order_id (если сошлось с переводом), matched, report,
#                  by, at, book: ''|entry:<id>|dup:<id>|pending|skip|removed|history,
#                  was — запись, которую завёл отчёт и которую заменила внесённая
#                  рукой (dup): уберут ту — эта вернётся}
# Отчёт владельца кошелька — главный и окончательный: сеть видит только
# переводы на адрес и с адреса, траты с баланса биржи — нет. Строки лежат
# навсегда, повторная загрузка дописывает и обновляет.
async def wallet_ledger_get(keys: list) -> dict:
    d = _db_or_none()
    if d is None or not keys: return {}
    out = {}
    async for r in d.wallet_ledger.find({"_id": {"$in": list(keys)}}):
        out[r["_id"]] = r
    return out


async def wallet_ledger_upsert(doc: dict) -> None:
    d = _db_or_none()
    if d is None: return
    key = doc["_id"]
    await d.wallet_ledger.update_one({"_id": key}, {"$set": {k: v for k, v in doc.items() if k != "_id"},
                                                    "$setOnInsert": {"_id": key}}, upsert=True)


async def wallet_ledger_set(key: str, fields: dict) -> bool:
    d = _db_or_none()
    if d is None: return False
    r = await d.wallet_ledger.update_one({"_id": key}, {"$set": fields})
    return r.matched_count > 0


async def wallet_ledger_list(month: str = "", kinds: list | None = None) -> list:
    d = _db_or_none()
    if d is None: return []
    q: dict = {}
    if month: q["month"] = month
    if kinds: q["kind"] = {"$in": list(kinds)}
    return await d.wallet_ledger.find(q).sort("ts", 1).to_list(length=5000)


async def wallet_ledger_months() -> list:
    """[{month, n, in_aed, out_aed, balance (последний по времени)}]."""
    d = _db_or_none()
    if d is None: return []
    out: dict = {}
    async for r in d.wallet_ledger.find({}, {"month": 1, "aed": 1, "ts": 1, "balance": 1, "kind": 1}).sort("ts", 1):
        m = r.get("month") or ""
        o = out.setdefault(m, {"month": m, "n": 0, "in_aed": 0.0, "out_aed": 0.0, "balance": None, "ts": 0})
        o["n"] += 1
        a = float(r.get("aed") or 0)
        if a >= 0: o["in_aed"] += a
        else: o["out_aed"] += -a
        if int(r.get("ts") or 0) >= o["ts"] and r.get("balance") is not None:
            o["ts"] = int(r.get("ts") or 0); o["balance"] = float(r.get("balance"))
    return [out[m] for m in sorted(out)]


async def wallet_ledger_txids() -> set:
    """Переводы, сошедшиеся со строками отчёта: они уже сидят в его остатке."""
    d = _db_or_none()
    if d is None: return set()
    out = set()
    async for r in d.wallet_ledger.find({"txid": {"$nin": ["", None]}}, {"txid": 1}):
        out.add(r["txid"])
    return out


async def wallet_ledger_tail(before_ts: int = 0) -> list:
    """Строки отчёта с остатком в последнюю его минуту (before_ts — в
    последнюю минуту раньше этого времени). Обычно одна; несколько операций в
    одну минуту — все: какая из них последняя, видно по самим остаткам
    (wallet_ledger.last_of)."""
    d = _db_or_none()
    if d is None: return []
    q: dict = {"balance": {"$ne": None}}
    if before_ts: q["ts"] = {"$lt": int(before_ts)}
    rows = await d.wallet_ledger.find(q).sort("ts", -1).limit(1).to_list(1)
    if not rows: return []
    return await d.wallet_ledger.find({"balance": {"$ne": None}, "ts": rows[0].get("ts")}).to_list(length=100)


async def wallet_ledger_first() -> dict | None:
    """Первая по времени строка отчёта с остатком."""
    d = _db_or_none()
    if d is None: return None
    rows = await d.wallet_ledger.find({"balance": {"$ne": None}}).sort("ts", 1).limit(1).to_list(1)
    return rows[0] if rows else None


async def wallet_ledger_since(day: str) -> list:
    """Строки отчёта с учётного дня day — то, чем живёт сверка (wallet_check)."""
    d = _db_or_none()
    if d is None: return []
    return await d.wallet_ledger.find({"day": {"$gte": day}},
                                      {"day": 1, "ts": 1, "kind": 1, "aed": 1, "balance": 1, "book": 1, "desc": 1,
                                       "op": 1, "at": 1, "line": 1}).sort("ts", 1).to_list(length=50000)


async def wallet_ledger_linked(eid: str) -> list:
    """Строки отчёта, у которых наша запись — вот эта (book = dup:<id>)."""
    d = _db_or_none()
    if d is None or not eid: return []
    return await d.wallet_ledger.find({"book": f"dup:{eid}"}).to_list(length=50)


async def wallet_ledger_unset(key: str, fields: list) -> None:
    d = _db_or_none()
    if d is None or not fields: return
    await d.wallet_ledger.update_one({"_id": key}, {"$unset": {k: "" for k in fields}})


# ── Книжка клиентов (clients.py, владелец, 13 окт 2026) ─────────────────────
async def client_get(cid: str) -> dict | None:
    d = _db_or_none()
    if d is None or not cid: return None
    return await d.clients.find_one({"_id": cid})


async def client_by_phone(key: str) -> dict | None:
    d = _db_or_none()
    if d is None or not key: return None
    return await d.clients.find_one({"phones.key": key})


async def client_put(doc: dict) -> None:
    d = _db_or_none()
    if d is None: return
    await d.clients.update_one({"_id": doc["_id"]}, {"$set": doc}, upsert=True)


async def client_set(cid: str, fields: dict) -> bool:
    d = _db_or_none()
    if d is None or not fields: return False
    r = await d.clients.update_one({"_id": cid}, {"$set": fields})
    return r.matched_count > 0


async def client_del(cid: str) -> bool:
    d = _db_or_none()
    if d is None: return False
    r = await d.clients.delete_one({"_id": cid})
    await d.orders.update_many({"client_id": cid}, {"$unset": {"client_id": ""}})
    return bool(r.deleted_count)


async def clients_find(q: dict, limit: int = 8) -> list:
    """Недавние первыми: last_order_at у кого-то None — такие в конец."""
    d = _db_or_none()
    if d is None: return []
    return await d.clients.find(q).sort([("last_order_at", -1), ("updated_at", -1)]).to_list(length=limit)


async def clients_count() -> int:
    d = _db_or_none()
    if d is None: return 0
    return await d.clients.count_documents({})


async def orders_with_phone() -> list:
    """Все не тестовые заказы с телефоном, старые первыми — для сборки книжки."""
    d = _db_or_none()
    if d is None: return []
    cur = d.orders.find({"phone": {"$nin": ["", "—", None]}, "test": {"$ne": True}},
                        {"order_id": 1, "phone": 1, "customer_name": 1, "customer_id": 1, "address": 1,
                         "total": 1, "status": 1, "timestamp": 1}).sort("timestamp", 1)
    return await cur.to_list(length=100000)


async def orders_set_client(oids: list, cid: str) -> None:
    d = _db_or_none()
    if d is None or not oids: return
    await d.orders.update_many({"order_id": {"$in": list(oids)}, "client_id": {"$exists": False}},
                               {"$set": {"client_id": cid}})


async def orders_by_client(cid: str, limit: int = 30) -> list:
    d = _db_or_none()
    if d is None or not cid: return []
    return await d.orders.find({"client_id": cid, "test": {"$ne": True}}).sort("timestamp", -1).to_list(length=limit)
