#!/usr/bin/env python3
"""Турнир «В погоне за Дон Периньон» (Delivery Run) в клиентском приложении: швы между магазином и
пакетом AMBAR-Delivery-Run-Claude-2026-12-20-v3 (20 дек 2026).

Сам пакет — dr_ambar_auth.py, dr_gifts.py и папка delivery-run/ — лежит как прислан и проверен
своими тестами (их в репозитории нет: сервер турнира на node живёт вне публичного каталога). Здесь —
то, что пакет поменял в магазине, настоящими ручками на базе в памяти и настоящим кодом страницы в node:

  А. POST /api/order: на заказе снимок суммы товаров в филсах (dr_goods_fils) — по каталогу, без
     чаевых и подарков, со скидкой по коду предложения; присланные клиентом строки приза отброшены;
     в ответе есть dr_prize.
  Б. GET /api/active-order: dr_pending — только у ждущего подтверждения заказа от 300 AED и только
     пока турнир включён; GET /api/orders служебных полей турнира не отдаёт.
  В. Раздача /delivery-run/: модули, стили, картинки и шрифты — со своим типом и no-cache; исходники
     Python и всё прочее — 404; каждый файл, на который ссылаются модули и стили, отдаётся.
  Г. Закрытые ручки /internal/dr/*: без секрета их нет, с секретом без даты начала приложение не
     собирается; без Bearer — 403; session, orders и cart-prize отвечают как описано в пакете.
  Д. Водитель «Доставил» с точной суммой → оператор подтвердил → турнир видит заказ доставленным и
     оплаченным (настоящие ручки водителя и оператора).
  Е. Призы: до конца турнира заказ пишется по-прежнему и приз не выдаётся; после конца приз
     победителя сам ложится в его следующий заказ, один раз, а чужая строка приза отбрасывается.
  Ж. Страница: стили, слоты, модуль, старые входы в игру спрятаны и ведут в турнир; модули игры
     разбираются node.
  З. placeOrder() — настоящий код страницы в node: одно нажатие — один запрос, корзина и чаевые целы
     до ответа, номер заказа — серверный, без ответа записи о заказе нет, отказ отличён от сбоя.
  И. Сервер турнира (node) с настоящим мостом — только если дан путь набора: AMBAR_DR_KIT=<папка>.
  К. Чуткость: нарочно испорченные правила сервера и страницы; поймана — только провалом пункта.

Турнир привязан к датам (до 31 дек 2026, 12:00 Дубая), поэтому тест живёт в своём времени: часы
магазина и модулей пакета — одни, поставлены на 25 дек 2026 и переводятся за полдень 31 дек.
База в памяти не умеет ни сессий, ни частичных индексов: dr_gifts._within и dr_gifts._ensure_indexes
здесь заменены прямыми — откат при сбое и уникальность orders.dr_prize_ref этот тест не проверяет.

    python3 tools/test_delivery_run.py [--без-порч]
"""
import asyncio, inspect, json, math, os, re, secrets, subprocess, sys, tempfile
import time as _time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""                                         # пусто, но задано: .env такое не перекроет — ни базы, ни телеграма
_ТУРНИР_ENV = ("DR_INTERNAL_TOKEN", "DR_ORDERS_FROM", "DR_GIFTS_ENABLED", "DR_PRIZE_1_SKU", "DR_PRIZE_2_SKU", "DR_PRIZE_3_SKU")
for _k in ("AMBAR_TEST_IDS", "AMBAR_FOUNDER_ID", "AMBAR_GAME_IDS", *_ТУРНИР_ENV):
    os.environ[_k] = ""
os.environ["AMBAR_OWNER_IDS"] = "1"
os.environ["AMBAR_TEST_ORDER_IDS"] = "1"
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timezone                               # noqa: E402
from urllib.parse import urlencode, parse_qsl                         # noqa: E402
from multidict import CIMultiDict                                     # noqa: E402
from aiohttp.test_utils import make_mocked_request                    # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, offers, api_server, op_route, owner_routes as owr          # noqa: E402
import config_offices, config_gift, geo_watch                         # noqa: E402
import driver_routes as dr, operator_routes as op                     # noqa: E402
import dr_ambar_auth, dr_gifts                                        # noqa: E402
for _k in _ТУРНИР_ENV:
    os.environ.pop(_k, None)                                    # настройки турнира ставит сам тест: «не задано» — не пустая строка

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "index-6.html")
ИГРА = os.path.join(ROOT, "delivery-run")
НАБОР = os.environ.get("AMBAR_DR_KIT") or ""
МОДУЛИ = {"api_server": api_server, "driver_routes": dr, "dr_ambar_auth": dr_ambar_auth}

FAIL, ВСЕГО, ТИХО = [], [0], [False]


def eq(имя, дали, ждём):
    ВСЕГО[0] += 1
    ок = дали == ждём
    if not ТИХО[0]:
        print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


# ── одни часы на магазин и на модули пакета ──────────────────────────────────
class _Часы:
    """Настоящее время плюс сдвиг: всё, что магазин и пакет ставят «сейчас», попадает в один день."""
    сдвиг = 0.0

    def time(self):
        return _time.time() + self.сдвиг

    def time_ns(self):
        return _time.time_ns() + int(self.сдвиг * 1e9)

    def __getattr__(self, имя):
        return getattr(_time, имя)


class _МетаВремя(type(datetime)):
    def __instancecheck__(cls, obj):                              # isinstance(x, datetime) в коде магазина — как раньше
        return type.__instancecheck__(datetime, obj)


class _Время(datetime, metaclass=_МетаВремя):
    @classmethod
    def now(cls, tz=None):
        return datetime.fromtimestamp(ЧАСЫ.time(), tz)


ЧАСЫ = _Часы()
dr_ambar_auth.time = ЧАСЫ; dr_gifts.time = ЧАСЫ
api_server.datetime = _Время; op.datetime = _Время; dr.datetime = _Время; offers.datetime = _Время
В_ТУРНИРЕ = datetime(2026, 12, 25, 8, 0, tzinfo=timezone.utc).timestamp()      # 25 дек 2026, 12:00 Дубая
ПОСЛЕ_КОНЦА = dr_ambar_auth.ENDS_MS / 1000 + 3600                                # 31 дек 2026, 13:00 Дубая
КУБОК = dr_ambar_auth.TOURNAMENT
ПОРОГ = dr_ambar_auth.MIN_FILS // 100                                            # 300 AED товаров


def часы_на(момент):
    ЧАСЫ.сдвиг = момент - _time.time()


def мс():
    return int(ЧАСЫ.time() * 1000)


def iso(момент_мс=None):
    return datetime.fromtimestamp((мс() if момент_мс is None else момент_мс) / 1000, timezone.utc).isoformat()


# ── Telegram и соседние службы: заглушки, наружу тест не ходит ─────────────────
SENT, ЗАПИСИ = [], []
async def _none(*a, **k): return None
async def _tg(token, chat_id, text, *a, **k): return {"ok": True, "result": {"message_id": 1}}
async def _ops(text, district="", parse_mode="HTML", reply_markup=None, register=True, test=False, **kw):
    SENT.append(text); return {"7": 1}
async def _owners(*a, **k): return []
api_server.tg_send = _tg; api_server.tg_edit = _tg; api_server.tg_delete = _none
api_server.notify_owners = _owners; api_server.notify_owners_force = _owners
owr.notify_new_order = _none; owr.notify_owners = _owners; owr.notify_owners_force = _owners; owr.tg_send = _tg
op_route.send = _ops
РАЙОН = next(k for k, v in config_offices.OFFICE_CODES.items() if v == "B4")     # район в тесте — по коду
config_offices.resolve_office = lambda src: (РАЙОН, "B4", "form")
geo_watch.geo_bot_link = _none
dr._notify_operators = _none; dr._notify_chat = _none
op._refresh_cards = _none; op._customer_card = _none; op.tell_driver = _none; op._count_delivered = _none

_прежняя_запись = db.save_order
async def _запись(oid, data):                                       # видно, чем записан заказ: прежней db.save_order или вставкой
    ЗАПИСИ.append(oid); return await _прежняя_запись(oid, data)
db.save_order = _запись


def подпись(uid, возраст=0):
    """initData выдуманного аккаунта: подпись принимает заглушка, срок сверяет настоящий мост."""
    u = json.dumps({"id": uid, "first_name": "Т", "username": "t"}, separators=(",", ":"))
    return urlencode({"user": u, "auth_date": str(int(ЧАСЫ.time()) - возраст), "hash": "test"})


def _проверка(raw):
    try:
        d = dict(parse_qsl(raw))
        return json.loads(d["user"]) if d.get("hash") == "test" else None
    except Exception:                                               # noqa: BLE001
        return None


api_server.validate_init_data = _проверка

КАТАЛОГ = api_server._load_catalog_by_id()
ТОВАР = "p1"
ЦЕНА = int(КАТАЛОГ[ТОВАР]["price"])
ШТУК = math.ceil(ПОРОГ / ЦЕНА)                                       # столько штук дают порог турнира
СЕКРЕТ = secrets.token_hex(24)                                      # выдуманный секрет моста, только на время теста
ВОДИТЕЛЬ = {"name": "Тест-водитель", "district": РАЙОН, "district_code": "B4"}
ССЫЛКА = "0123456789abcdef"                                         # номер приза, как его даёт сервер турнира
ПРИЗ_КАТАЛОГ = {"p90": {"id": "p90", "name": "Dom Perignon 0.75", "price": 1600, "stock": True}}


def строка(pid, qty, **правка):
    p = КАТАЛОГ[pid]
    return {"id": pid, "name": p["name"], "qty": qty, "price": p["price"], "line_total": p["price"] * qty, "pcs": None, **правка}


async def заказ(uid, items, **extra):
    if not await db.get_user(uid):
        await db._db.users.insert_one({"telegram_id": uid, "first_name": "Т", "phone_verified": f"97150000{uid:04d}",
                                       "verified": True, "orders_total": 3})
    body = {"initData": подпись(uid), "items": items, "phone": f"+97150000{uid:04d}", "address": "ул. Тест 1",
            "office_id": РАЙОН, "lang": "ru", "subtotal": sum(i.get("line_total", 0) for i in items), **extra}
    req = make_mocked_request("POST", "/api/order"); req._read_bytes = json.dumps(body).encode()
    r = await api_server.handle_create_order(req)
    return r.status, json.loads(r.text)


async def принять(oid):
    """Как operator_routes.handle_accept: статус approved и confirmed_at — UTC ISO со смещением."""
    return await db.claim_order(oid, {"status": "approved", "confirmed_at": iso(), "eta": 30,
                                      "driver": ВОДИТЕЛЬ["name"]})


async def клиент(ручка_, uid):
    req = make_mocked_request("GET", "/x", headers={"Authorization": "tma " + подпись(uid)})
    r = await ручка_(req)
    return json.loads(r.text)


def турнир(включён=True, начало=None, призы=False):
    for k in ("DR_INTERNAL_TOKEN", "DR_ORDERS_FROM", "DR_GIFTS_ENABLED"):
        os.environ.pop(k, None)
    if включён:
        os.environ["DR_INTERNAL_TOKEN"] = СЕКРЕТ
        os.environ["DR_ORDERS_FROM"] = iso(мс() - 2 * 3600 * 1000) if начало is None else начало
    if призы:
        os.environ["DR_GIFTS_ENABLED"] = "1"


def закрытые(app):
    return sorted(str(getattr(r.resource, "canonical", "")) for r in app.router.routes()
                  if str(getattr(r.resource, "canonical", "")).startswith("/internal/dr/"))


async def внутр(app, имя, тело, шапка=None, тип="application/json"):
    """POST /internal/dr/<имя> настоящей ручкой моста. Ручки нет — (None, None), а не падение."""
    путь = "/internal/dr/" + имя
    h = next((r.handler for r in app.router.routes()
              if r.method == "POST" and getattr(r.resource, "canonical", None) == путь), None)
    if h is None:
        return None, None
    сырьё = json.dumps(тело).encode()
    шапки = CIMultiDict({"Content-Type": тип, "Content-Length": str(len(сырьё))})
    for a in ([f"Bearer {СЕКРЕТ}"] if шапка is None else шапка):
        шапки.add("Authorization", a)
    req = make_mocked_request("POST", путь, headers=шапки, app=app)
    req._read_bytes = сырьё
    r = await h(req)
    return r.status, json.loads(r.text)


def собрать():
    try:
        return api_server.build_app(), ""
    except Exception as e:                                          # noqa: BLE001
        return None, type(e).__name__


async def файл(путь):
    req = make_mocked_request("GET", "/" + путь, match_info={"path": путь})
    r = await api_server.handle_static(req)
    return r.status, r.headers.get("Content-Type"), r.headers.get("Cache-Control")


def raw(h):
    while True:
        cl = inspect.getclosurevars(h).nonlocals
        nxt = cl.get("handler") or cl.get("fn") or cl.get("func")
        if not nxt:
            return h
        h = nxt


async def водитель(ручка_, oid, body=None):
    req = make_mocked_request("POST", "/x", match_info={"oid": oid})
    req._read_bytes = json.dumps(body or {}).encode(); req["driver"] = ВОДИТЕЛЬ; req["tg"] = {"id": 1}
    r = await raw(ручка_)(req)
    return r.status, json.loads(r.text)


async def оператор(ручка_, oid, body=None):
    req = make_mocked_request("POST", "/x", match_info={"oid": oid})
    req._read_bytes = json.dumps(body or {}).encode(); req["op_user"] = {"id": 7, "first_name": "Тест-оператор"}
    r = await raw(ручка_)(req)
    return r.status, json.loads(r.text)


async def _без_сессии(mongo, action):
    return await action(None)


async def _индексы(mongo):
    await mongo.dr_gifts.create_index([("cup", 1), ("place", 1)], unique=True)
    await mongo.dr_gifts.create_index([("cup", 1), ("reference", 1)], unique=True)


dr_gifts._within = _без_сессии
dr_gifts._ensure_indexes = _индексы
dr_gifts._read_catalog = lambda: dict(ПРИЗ_КАТАЛОГ)                 # приз первого места — в наличии, что бы ни было в каталоге сегодня


# ── сервер ────────────────────────────────────────────────────────────────────
async def сервер():
    db._db = AsyncMongoMockClient()["delivery_run"]
    api_server._rl_hits.clear(); SENT.clear(); ЗАПИСИ.clear()
    dr_gifts._prepared = None
    часы_на(В_ТУРНИРЕ)
    турнир(True)

    if not ТИХО[0]: print("── А. POST /api/order: снимок суммы товаров и чужие строки приза ──")
    eq("А0 товар теста есть в каталоге и стоит не больше порога", (ЦЕНА > 0, ЦЕНА <= ПОРОГ), (True, True))
    st, r = await заказ(501, [строка(ТОВАР, ШТУК)])
    o = await db.get_order(r.get("order_id")) or {}
    eq("А1 заказ на порог принят; в ответе есть dr_prize, и он пуст", (st, r.get("ok"), "dr_prize" in r, r.get("dr_prize")),
       (200, True, True, None))
    eq("А2 на заказе снимок суммы товаров в филсах", o.get("dr_goods_fils"), ЦЕНА * ШТУК * 100)
    eq("А3 до конца турнира заказ записан прежней db.save_order", ЗАПИСИ, [r.get("order_id")])
    st, r = await заказ(502, [строка(ТОВАР, ШТУК)], tip=50)
    o = await db.get_order(r.get("order_id")) or {}
    eq("А4 чаевые в снимок не входят", (o.get("total"), o.get("tip"), o.get("dr_goods_fils")),
       (ЦЕНА * ШТУК + 50, 50, ЦЕНА * ШТУК * 100))
    st, r = await заказ(503, [строка(ТОВАР, ШТУК, price=1, line_total=ШТУК)], total=ШТУК)
    o = await db.get_order(r.get("order_id")) or {}
    eq("А5 цена из запроса не в счёт: итог и снимок по каталогу", (o.get("total"), o.get("dr_goods_fils")),
       (ЦЕНА * ШТУК, ЦЕНА * ШТУК * 100))
    подделка = [строка(ТОВАР, 1),
                {"id": "p90", "name": "Приз", "qty": 1, "price": 0, "line_total": 0, "dr_prize": True},
                строка(ТОВАР, 1, dr_prize_ref=ССЫЛКА)]
    st, r = await заказ(504, подделка)
    o = await db.get_order(r.get("order_id")) or {}
    eq("А6 присланные строки с dr_prize и dr_prize_ref отброшены",
       ([i.get("id") for i in o.get("items", [])], o.get("dr_prize_ref"), r.get("dr_prize"), o.get("total")),
       ([ТОВАР], None, None, ЦЕНА))
    # тем же входом, что у сторожа крипты: состав берётся из сохранённого счёта, мимо /api/order
    await api_server._finalize_accepted_order(
        {"items": подделка, "phone": "+971500000505", "address": "ул. Тест 1", "lang": "ru", "tip": 0, "total": 0,
         "office_id": РАЙОН}, {"id": 505, "first_name": "Т"}, "AMBТЕСТ505")
    o = await db.get_order("AMBТЕСТ505") or {}
    eq("А7 то же при оформлении мимо /api/order (оплаченный счёт)", [i.get("id") for i in o.get("items", [])], [ТОВАР])
    много = math.ceil(config_gift.MIN_AED / ЦЕНА)
    подарок_магазина = config_gift.gift_line                        # подарок есть при любом каталоге — и тем же товаром: цена у него есть
    config_gift.gift_line = lambda cat: {"id": ТОВАР, "name": "Подарок магазина", "qty": 1, "price": 0, "line_total": 0, "gift": True}
    try:
        st, r = await заказ(506, [строка(ТОВАР, много)])
    finally:
        config_gift.gift_line = подарок_магазина
    o = await db.get_order(r.get("order_id")) or {}
    eq("А8 подарок магазина в заказе есть, а в снимок не входит",
       ([(i.get("id"), i.get("qty"), bool(i.get("gift"))) for i in o.get("items", [])], o.get("total"), o.get("dr_goods_fils")),
       ([(ТОВАР, много, False), (ТОВАР, 1, True)], ЦЕНА * много, ЦЕНА * много * 100))
    st, r = await заказ(507, [{"id": "нет-такого", "name": "Нет в каталоге", "qty": 1, "price": 300, "line_total": 300}])
    o = await db.get_order(r.get("order_id")) or {}
    eq("А9 товара нет в каталоге: заказ принят, а в турнир не идёт (снимок 0)", (st, o.get("dr_goods_fils")), (200, 0))
    await db.offer_create(offers.new_doc([{"id": ТОВАР, "qty": ШТУК + 1}], 50, code="DRTEST01",
                                         now=datetime.fromtimestamp(ЧАСЫ.time(), timezone.utc)))
    st, r = await заказ(508, [строка(ТОВАР, ШТУК + 1)], offer="DRTEST01")
    o = await db.get_order(r.get("order_id")) or {}
    eq("А10 заказ по коду предложения: в снимке сумма со скидкой",
       (st, o.get("total"), [i.get("line_total") for i in o.get("items", []) if i.get("offer")], o.get("dr_goods_fils")),
       (200, ЦЕНА * (ШТУК + 1) - 50, [-50], (ЦЕНА * (ШТУК + 1) - 50) * 100))

    if not ТИХО[0]: print("── Б. GET /api/active-order и GET /api/orders ──")
    st, r = await заказ(511, [строка(ТОВАР, ШТУК)]); oid = r.get("order_id")
    a = await клиент(api_server.handle_active_order, 511)
    eq("Б1 заказ на порог ждёт подтверждения: dr_pending", [(x.get("status"), x.get("dr_pending")) for x in a.get("orders", [])],
       [("pending", True)])
    await принять(oid)
    a = await клиент(api_server.handle_active_order, 511)
    eq("Б2 магазин принял: dr_pending снят", [(x.get("status"), x.get("dr_pending")) for x in a.get("orders", [])],
       [("approved", False)])
    await заказ(512, [строка(ТОВАР, 1)])
    a = await клиент(api_server.handle_active_order, 512)
    eq("Б3 заказ меньше порога: dr_pending нет", [x.get("dr_pending") for x in a.get("orders", [])], [ЦЕНА >= ПОРОГ])
    await заказ(513, [строка(ТОВАР, ШТУК)])
    a = await клиент(api_server.handle_active_order, 513)
    os.environ.pop("DR_INTERNAL_TOKEN")                             # дата начала осталась — турнир всё равно выключен
    b = await клиент(api_server.handle_active_order, 513)
    eq("Б4 турнир не включён (секрета нет, дата начала осталась): dr_pending нет",
       ([x.get("dr_pending") for x in a.get("orders", [])], [x.get("dr_pending") for x in b.get("orders", [])]), ([True], [False]))
    турнир(True)
    st, r = await заказ(516, [строка(ТОВАР, ШТУК)]); oid_ист = r.get("order_id")
    await db._db.orders.update_one({"order_id": oid_ист}, {"$set": {"dr_prize_ref": ССЫЛКА, "dr_refunded_fils": 0,
                                                                     "dr_payment_review": {"total_fils": 1}, "dr_crypto_test": False}})
    hist = (await клиент(api_server.handle_orders, 516)).get("orders", [])
    в_базе = await db.get_order(oid_ист) or {}
    служебные = ("dr_prize_ref", "dr_goods_fils", "dr_refunded_fils", "dr_payment_review", "dr_crypto_test")
    eq("Б5 история клиента: заказ есть, служебных полей турнира нет (в базе они есть)",
       ([x.get("order_id") for x in hist], sorted(k for x in hist for k in x if k in служебные),
        sorted(k for k in в_базе if k in служебные)), ([oid_ист], [], sorted(служебные)))

    if not ТИХО[0]: print("── В. Раздача /delivery-run/ ──")
    eq("В1 модуль", await файл("delivery-run/store.mjs"), (200, "text/javascript", "no-cache"))
    eq("В2 стили", await файл("delivery-run/store.css"), (200, "text/css", "no-cache"))
    eq("В3 картинка", await файл("delivery-run/banner.webp"), (200, "image/webp", "no-cache"))
    шрифт = sorted(n for n in os.listdir(os.path.join(ИГРА, "fonts")) if n.endswith(".woff2"))[0]
    eq("В4 шрифт", await файл("delivery-run/fonts/" + шрифт), (200, "font/woff2", "no-cache"))
    eq("В5 исходники Python наружу не отдаются",
       [(await файл(p))[0] for p in ("dr_gifts.py", "dr_ambar_auth.py", "delivery-run/../dr_gifts.py", "delivery-run/")], [404] * 4)
    eq("В6 в папке игры разрешены только модули, стили, шрифты и картинки",
       [api_server._is_public_asset("delivery-run/" + n) for n in
        ("store.mjs", "game.css", "fonts/a.woff2", "banner.webp", "x.py", "x.js", "x.json", "x.map", ".env.mjs", "server/x.mjs.py")],
       [True, True, True, True, False, False, False, False, False, False])
    ссылки = set()
    for n in sorted(os.listdir(ИГРА)):
        if n.endswith((".mjs", ".css")):
            текст = open(os.path.join(ИГРА, n), encoding="utf-8").read()
            if n.endswith(".mjs"):
                ссылки |= set(re.findall(r"""['"]\./([\w.-]+\.(?:mjs|css|webp|woff2))['"]""", текст))
            else:
                ссылки |= {m.strip("'\"") for m in re.findall(r"url\(([^)]+)\)", текст)
                           if not m.strip("'\"").startswith(("data:", "#"))}
    eq("В7 всё, на что ссылаются модули и стили игры, лежит в папке и отдаётся",
       (len(ссылки) >= 15, sorted(s for s in ссылки if not (os.path.isfile(os.path.join(ИГРА, s))
                                                              and api_server._is_public_asset("delivery-run/" + s)))), (True, []))

    if not ТИХО[0]: print("── Г. Закрытые ручки /internal/dr/* ──")
    турнир(False)
    app, сбой = собрать()
    eq("Г1 без секрета приложение собирается, закрытых ручек нет", (сбой, закрытые(app) if app else None), ("", []))
    турнир(True, начало="вчера")
    eq("Г2 секрет есть, даты начала нет — приложение не собирается", собрать()[1], "RuntimeError")
    турнир(True, начало=iso(dr_ambar_auth.ENDS_MS + 1000))
    eq("Г3 дата начала позже конца турнира — не собирается", собрать()[1], "RuntimeError")
    турнир(True); os.environ["DR_INTERNAL_TOKEN"] = "короткий"
    eq("Г4 секрет не той формы — не собирается", собрать()[1], "RuntimeError")
    турнир(True)
    app, сбой = собрать()
    eq("Г5 с секретом и датой: три закрытые ручки", (сбой, закрытые(app) if app else None),
       ("", ["/internal/dr/cart-prize", "/internal/dr/orders", "/internal/dr/session"]))
    if app is None:
        app = api_server.web.Application()
    вход = {"initData": подпись(511)}
    eq("Г6 без Bearer, с чужим и с двумя — 403",
       [(await внутр(app, "session", вход, шапка=ш))[0] for ш in ([], ["Bearer " + "0" * 48], [f"Bearer {СЕКРЕТ}"] * 2)], [403] * 3)
    eq("Г7 session: аккаунт по подписи Telegram", await внутр(app, "session", вход), (200, {"account": "511"}))
    eq("Г8 session: просроченная подпись, лишнее поле, не JSON",
       [(await внутр(app, "session", {"initData": подпись(511, api_server.INIT_DATA_MAX_AGE + 600)}))[0],
        (await внутр(app, "session", {**вход, "account": "1"}))[0],
        (await внутр(app, "session", вход, тип="text/plain"))[0]], [401, 401, 400])
    await db.ban_user(514, "тест", 1)
    eq("Г9 session: заблокированный клиент — 401", (await внутр(app, "session", {"initData": подпись(514)}))[0], 401)
    st, r = await внутр(app, "orders", {"accounts": ["511", "512", "513"], "tournamentId": КУБОК})
    ряды = {p["account"]: p["orders"] for p in (r or {}).get("players", [])}
    eq("Г10 orders: принятый заказ от порога — есть; меньше порога и не принятый — нет",
       (st, [(x["status"], x["amountFils"], x["paid"], x["cancelled"]) for x in ряды.get("511", [])], ряды.get("512"), ряды.get("513")),
       (200, [("accepted", ЦЕНА * ШТУК * 100, False, False)], [], []))
    eq("Г11 orders: чужой турнир и аккаунт не строкой — 400",
       [(await внутр(app, "orders", {"accounts": ["511"], "tournamentId": "другой"}))[0],
        (await внутр(app, "orders", {"accounts": [511], "tournamentId": КУБОК}))[0]], [400, 400])

    if not ТИХО[0]: print("── Д. Водитель «Доставил» → оператор подтвердил → турнир видит оплату ──")
    st, r = await водитель(dr.handle_delivered, oid, {"settled": True})
    o = await db.get_order(oid) or {}
    eq("Д1 водитель подтвердил точную сумму: она записана в просьбе о доставке",
       (st, (o.get("driver_req") or {}).get("kind"), (o.get("driver_req") or {}).get("dr_cash_fils")),
       (200, "delivered", ЦЕНА * ШТУК * 100))
    st, r = await внутр(app, "orders", {"accounts": ["511"], "tournamentId": КУБОК})
    eq("Д2 пока оператор не подтвердил — заказ принят, но не оплачен",
       [(x["status"], x["paid"]) for p in (r or {}).get("players", []) for x in p["orders"]], [("accepted", False)])
    st, r = await оператор(op.handle_driver_req, oid, {"act": "approve"})
    o = await db.get_order(oid) or {}
    eq("Д3 оператор подтвердил: заказ доставлен, сумма водителя на месте",
       (st, o.get("status"), (o.get("driver_req") or {}).get("status"), (o.get("driver_req") or {}).get("dr_cash_fils")),
       (200, "delivered", "applied", ЦЕНА * ШТУК * 100))
    st, r = await внутр(app, "orders", {"accounts": ["511"], "tournamentId": КУБОК})
    ряд = ((r or {}).get("players") or [{}])[0].get("orders") or [{}]
    eq("Д4 турнир видит заказ доставленным и оплаченным",
       (ряд[0].get("status"), ряд[0].get("paid"), ряд[0].get("paidFils"), bool(ряд[0].get("completedAt"))),
       ("delivered", True, ЦЕНА * ШТУК * 100, True))
    st, r = await заказ(515, [строка(ТОВАР, ШТУК)]); oid2 = r.get("order_id")
    await принять(oid2)
    await db.update_order(oid2, settle={"taken": ЦЕНА * ШТУК, "change": 0})
    st, r = await водитель(dr.handle_delivered, oid2, {})
    o = await db.get_order(oid2) or {}
    eq("Д5 деньги уже записаны расчётом у двери — второй отметки суммы нет",
       (st, "dr_cash_fils" in (o.get("driver_req") or {})), (200, False))

    if not ТИХО[0]: print("── Е. Призы: до конца турнира и после ──")
    турнир(True, призы=True)
    победитель = 541
    st, r = await заказ(победитель, [строка(ТОВАР, ШТУК)]); первый = r.get("order_id")
    await принять(первый)
    старт = мс() + 1                                                # зачётный заезд начат после подтверждения заказа
    await db.update_order(первый, status="delivered", delivered_at=iso(мс() + 2), settle={"taken": ЦЕНА * ШТУК})
    тело = {"tournamentId": КУБОК, "account": str(победитель), "reference": ССЫЛКА, "place": 1, "startedAt": старт,
            "minOrderFils": dr_ambar_auth.MIN_FILS, "action": "ensure", "quantity": 1, "unitPriceFils": 0, "currency": "AED"}
    eq("Е1 до конца турнира приз не выдаётся: cart-prize отвечает review, записи о призе нет",
       (await внутр(app, "cart-prize", тело), await db._db.dr_gifts.count_documents({})),
       ((200, {"reference": ССЫЛКА, "state": "review"}), 0))
    часы_на(ПОСЛЕ_КОНЦА)
    st, r = await внутр(app, "cart-prize", {**тело, "place": 4})
    eq("Е2 после конца: четвёртому месту приза нет — 400", st, 400)
    st, r = await внутр(app, "cart-prize", тело)
    g = await db._db.dr_gifts.find_one({"_id": f"{КУБОК}:{победитель}"}) or {}
    eq("Е3 после конца: приз первого места положен в корзину победителя",
       (st, (r or {}).get("state"), g.get("place"), g.get("sku"), g.get("state")), (200, "added", 1, "p90", "added"))
    st, r = await внутр(app, "cart-prize", {**тело, "account": "542", "reference": "f" * 16})
    eq("Е4 второму аккаунту то же первое место не выдаётся", (st, await db._db.dr_gifts.count_documents({})), (503, 1))
    SENT.clear(); ЗАПИСИ.clear()
    st, r = await заказ(победитель, [строка(ТОВАР, 1)]); второй = r.get("order_id")
    o = await db.get_order(второй) or {}
    приз = r.get("dr_prize") or {}
    eq("Е5 ответ на следующий заказ победителя несёт строку приза",
       (st, приз.get("id"), приз.get("qty"), приз.get("price"), приз.get("gift"), приз.get("dr_prize")),
       (200, "p90", 1, 0, True, True))
    eq("Е6 в заказе товар и приз, итог без приза, ссылка на приз — на заказе",
       ([(i.get("id"), bool(i.get("dr_prize"))) for i in o.get("items", [])], o.get("total"), o.get("dr_prize_ref")),
       ([(ТОВАР, False), ("p90", True)], ЦЕНА, ССЫЛКА))
    g = await db._db.dr_gifts.find_one({"_id": f"{КУБОК}:{победитель}"}) or {}
    eq("Е7 приз закреплён за этим заказом", (g.get("state"), g.get("order_id")), ("reserved", второй))
    eq("Е8 операторам заказ ушёл со строкой приза", "Приз AMBAR" in (SENT[-1] if SENT else o.get("op_text") or ""), True)
    eq("Е9 после конца заказ пишется вставкой: чужой номер заказа приз не перезапишет", второй in ЗАПИСИ, False)
    hist = (await клиент(api_server.handle_orders, победитель)).get("orders", [])
    eq("Е10 в истории клиента приз виден строкой, служебной ссылки нет",
       ([sum(1 for i in x.get("items", []) if i.get("dr_prize")) for x in hist if x.get("order_id") == второй],
        any("dr_prize_ref" in x for x in hist)), ([1], False))
    st, r = await заказ(победитель, [строка(ТОВАР, 1)])
    o = await db.get_order(r.get("order_id")) or {}
    eq("Е11 третий заказ победителя — уже без приза", (r.get("dr_prize"), [i.get("id") for i in o.get("items", [])]), (None, [ТОВАР]))
    st, r = await заказ(543, подделка)
    o = await db.get_order(r.get("order_id")) or {}
    eq("Е12 чужой после конца: заказ принят, присланная строка приза отброшена",
       (st, r.get("dr_prize"), [i.get("id") for i in o.get("items", [])], o.get("dr_prize_ref")), (200, None, [ТОВАР], None))
    st, r = await внутр(app, "cart-prize", тело)
    eq("Е13 повторный запрос сервера турнира: приз в заказе, не в корзине", (st, (r or {}).get("state")), (200, "reserved"))
    часы_на(В_ТУРНИРЕ)
    турнир(True)


# ── страница ──────────────────────────────────────────────────────────────────
JS_ДО = r"""
// Окружение страницы: только то, чего касается placeOrder(). Часы и сеть — в руках сценария.
const ЖУРНАЛ = [], ЗАПРОСЫ = [], ХРАН = new Map(), таймеры = new Map();
let сейчас = 0, ids = 0, АДРЕСА = [], ЖДЁТ_ПРИЗ = false, ЭЛ = {};
globalThis.setTimeout = (f, ms) => { таймеры.set(++ids, {f, at: сейчас + ms}); return ids; };
globalThis.clearTimeout = i => { таймеры.delete(i); };
const время = ms => { сейчас += ms; for (const [i, x] of [...таймеры]) if (x.at <= сейчас) { таймеры.delete(i); x.f(); } };
const тик = () => new Promise(r => setImmediate(r));
const шпион = (имя, ответ) => (...a) => { ЖУРНАЛ.push(a.length && typeof a[0] !== 'object' ? имя + ':' + a[0] : имя); return ответ; };
globalThis.fetch = (url, opt) => new Promise((ok, no) => {
  const z = {url, opt, body: JSON.parse(opt.body), ok, no, прерван: false};
  ЗАПРОСЫ.push(z);
  if (opt.signal) opt.signal.addEventListener('abort', () => { z.прерван = true; no(Object.assign(new Error('aborted'), {name: 'AbortError'})); });
});
const ответ = (status, body) => ({ok: status >= 200 && status < 300, status,
  json: async () => { if (body === undefined) throw new SyntaxError('не JSON'); return body; }});
const el = id => ЭЛ[id] || (ЭЛ[id] = {id, value: '', textContent: '', disabled: false, attrs: {}, cls: new Set(),
  classList: {add(c){ЭЛ[id].cls.add(c)}, remove(c){ЭЛ[id].cls.delete(c)}, contains(c){return ЭЛ[id].cls.has(c)}},
  setAttribute(k, v){this.attrs[k] = v}, removeAttribute(k){delete this.attrs[k]}, focus(){}, scrollIntoView(){}});
const localStorage = {getItem: k => ХРАН.has(k) ? ХРАН.get(k) : null, setItem: (k, v) => { ХРАН.set(k, String(v)); },
  removeItem: k => { ХРАН.delete(k); }};
const window = {ambarDeliveryRun: {expectsGift: () => ЖДЁТ_ПРИЗ,
  accepted: (res, ждал) => { ЖУРНАЛ.push('accepted:' + res.order_id + ':' + ждал); }}};
const P = [{id: 'p1', name: 'Водка', price: 100}, {id: 'p2', name: 'Джин', price: 150}];
const isBeer = p => false, beerPrice = (p, pcs) => p.price;
const OFFICES = [{name: 'B4'}], AMBAR_API = '', tg = {initData: 'user=test'};
const t = k => k, haptic = {success: шпион('haptic.success'), error: шпион('haptic.error')};
let cart, beerPcs, tip, lang, curPg, orders, payMethod, testOrder, activeAddrIdx, PHONE_VERIFIED, FOUNDER, OFFER_CODE,
    CRYPTO_ENABLED, CREMU_ENABLED, FREE_ENABLED, DEBT_ENABLED, TRANSFER_ENABLED, ПО_ОФФЕРУ, ПРОВЕРЕН;
const cartSub = () => Object.entries(cart).reduce((s, [id, q]) => s + P.find(x => x.id === id).price * q, 0);
const cartTotal = () => cartSub() + tip;
const cartSmoke = () => ({blocked: false});
const getSaved = () => АДРЕСА, setSaved = a => { АДРЕСА = a; }, setActiveAddr = i => { activeAddrIdx = i; };
const go = p => { curPg = p; ЖУРНАЛ.push('go:' + p); };
const showToast = (текст, вид) => { ЖУРНАЛ.push('toast:' + текст); };
const offerCovered = () => ПО_ОФФЕРУ, offerStateText = s => 'оффер:' + s, _isVerified = () => ПРОВЕРЕН;
const smokePush = шпион('smokePush'), renderSmokeBar = шпион('renderSmokeBar'), offerClear = шпион('offerClear'),
  syncOrders = шпион('syncOrders'), checkActiveOrder = шпион('checkActiveOrder'), saveCart = шпион('saveCart'),
  syncCtrl = шпион('syncCtrl'), updHdr = шпион('updHdr'), buildTips = шпион('buildTips'), renderOrders = шпион('renderOrders'),
  renderCart = шпион('renderCart'), resetTestOrder = шпион('resetTestOrder'), showVerifyWall = шпион('showVerifyWall'),
  startCryptoPayment = шпион('startCryptoPayment'), cremuSubmit = шпион('cremuSubmit'), renderSavedCards = шпион('renderSavedCards');
const addNotification = (вид, заголовок, текст) => { ЖУРНАЛ.push('notify:' + текст); };
"""

JS_ПОСЛЕ = r"""
function начать(п = {}) {
  ЖУРНАЛ.length = 0; ЗАПРОСЫ.length = 0; таймеры.clear(); сейчас = 0; ЭЛ = {}; ХРАН.clear(); ЖДЁТ_ПРИЗ = false;
  cart = {p1: 3}; beerPcs = {}; tip = 0; lang = 'ru'; curPg = 'checkout'; orders = []; payMethod = 'cash'; testOrder = false;
  activeAddrIdx = 0; PHONE_VERIFIED = true; FOUNDER = false; OFFER_CODE = ''; ПО_ОФФЕРУ = false; ПРОВЕРЕН = true;
  CRYPTO_ENABLED = CREMU_ENABLED = FREE_ENABLED = DEBT_ENABLED = TRANSFER_ENABLED = false;
  АДРЕСА = [{label: 'Дом', address: 'ул. Тест 1', office_id: 'b4'}];
  el('phone-in').value = '971500000001'; el('place-btn-text').textContent = 'Подтвердить заказ';
  if (п.cart) cart = п.cart; if (п.lang) lang = п.lang; if (п.payMethod) payMethod = п.payMethod;
  for (const k of ['testOrder', 'FOUNDER', 'CRYPTO_ENABLED', 'TRANSFER_ENABLED']) if (k in п) eval(k + ' = п[k]');
  if ('PHONE_VERIFIED' in п) PHONE_VERIFIED = п.PHONE_VERIFIED;
  if (п.OFFER_CODE) { OFFER_CODE = п.OFFER_CODE; ПО_ОФФЕРУ = true; }
  if (п.телефон !== undefined) el('phone-in').value = п.телефон;
  if (п.адресов === 0) АДРЕСА = [];
  if (п.pg) curPg = п.pg;
  if (п.ждёт_приз) ЖДЁТ_ПРИЗ = true;
}
const снимок = () => ({pg: curPg, cart: {...cart}, tip, заказы: orders.map(o => o.order_id),
  строки: orders.map(o => o.items.map(i => i.id + (i.dr_prize ? '*' : ''))), запросов: ЗАПРОСЫ.length,
  кнопка: [el('place-btn').disabled, el('place-btn-text').textContent, el('place-btn').attrs['aria-busy'] || ''],
  тосты: ЖУРНАЛ.filter(x => x.startsWith('toast:')).map(x => x.slice(6)), журнал: [...ЖУРНАЛ], адресов: АДРЕСА.length,
  прерван: ЗАПРОСЫ.map(z => z.прерван), в_памяти: JSON.parse(ХРАН.get('ambar_orders') || '[]').map(o => o.order_id)});
async function уборка() {                                 // что бы ни вышло, следующая сцена начинает с чистого листа
  for (const z of ЗАПРОСЫ) z.no(new Error('конец сцены'));
  время(1e9); await тик(); await тик();
}
async function сцена(п, ...шаги) {
  начать(п); placeOrder(); await тик();
  const и = {в_пути: снимок()};
  if (ЗАПРОСЫ[0]) и.запрос = {url: ЗАПРОСЫ[0].url, method: ЗАПРОСЫ[0].opt.method, оплата: ЗАПРОСЫ[0].body.payment_method,
    сумма: ЗАПРОСЫ[0].body.total, строки: ЗАПРОСЫ[0].body.items.map(i => [i.id, i.qty, i.line_total]),
    подпись: ЗАПРОСЫ[0].body.initData, оффер: ЗАПРОСЫ[0].body.offer || '', тест: !!ЗАПРОСЫ[0].body.test};
  for (const ш of шаги) { await ш(); await тик(); }
  и.после = снимок();
  await уборка();
  return и;
}
const ОК = {ok: true, order_id: 'AMBSRV1', needs_verification: false, test: false, dr_prize: null};
const дать = (status, body) => () => { if (ЗАПРОСЫ[0]) ЗАПРОСЫ[0].ok(ответ(status, body)); };
let И_pending = '';
(async () => {
  const И = {};
  try {
    И.успех = await сцена({}, дать(200, ОК));
    И.двойное = await сцена({}, () => { placeOrder(); placeOrder(); }, дать(200, ОК), () => { placeOrder(); });
    И.сбой500 = await сцена({}, дать(500, {error: 'boom'}));
    И.обрыв = await сцена({}, () => { if (ЗАПРОСЫ[0]) ЗАПРОСЫ[0].no(new TypeError('Failed to fetch')); });
    И.не_json = await сцена({}, дать(200, undefined));
    И.без_номера = await сцена({}, дать(200, {ok: true}));
    И.ответ408 = await сцена({}, дать(408, {error: 'timeout'}));
    И.отказ400 = await сцена({}, дать(400, {ok: false, error: 'refused'}));
    И.отказ200 = await сцена({}, дать(200, {ok: false, error: 'refused'}));
    И.табак = await сцена({}, дать(400, {error: 'tobacco_needs_alcohol'}));
    И.оффер = await сцена({OFFER_CODE: 'CODE1'}, дать(409, {error: 'offer_used'}));
    И.таймаут = await сцена({}, () => { время(17999); });
    И.таймаут.до = И.таймаут.после;
    И.таймаут2 = await сцена({}, () => { время(18000); });
    И.приз = await сцена({ждёт_приз: true}, дать(200, {...ОК, order_id: 'AMBSRV2',
      dr_prize: {id: 'p90', name: 'Приз', qty: 1, price: 0, line_total: 0, gift: true, dr_prize: true}}));
    И.дополнили = await сцена({}, () => { cart.p1 = 5; cart.p2 = 1; tip = 50; }, дать(200, ОК));
    начать(); tip = 50; placeOrder(); await тик(); ЗАПРОСЫ[0] && ЗАПРОСЫ[0].ok(ответ(200, ОК)); await тик();
    И.чаевые = {сумма: ЗАПРОСЫ[0] ? ЗАПРОСЫ[0].body.total : null, tip_после: tip}; await уборка();
    И.проверка = await сцена({}, дать(200, {...ОК, needs_verification: true}),
      () => { И_pending = ХРАН.get('ambar_verify_pending') || ''; });
    И.проверка.pending = И_pending;
    И.с_корзины = await сцена({pg: 'cart'}, дать(200, ОК));
    И.ушёл_в_историю = await сцена({}, () => { curPg = 'orders'; ЖУРНАЛ.length = 0; }, дать(500, {error: 'boom'}));
    И.фаундер = await сцена({FOUNDER: true, PHONE_VERIFIED: false}, дать(200, ОК));
    И.фаундер_сбой = await сцена({FOUNDER: true}, дать(500, {error: 'boom'}));
    И.тест = await сцена({testOrder: true}, дать(200, {...ОК, test: true}));
    И.пусто = await сцена({cart: {}});
    И.без_адреса = await сцена({адресов: 0});
    И.без_номера_тг = await сцена({PHONE_VERIFIED: false});
    И.плохой_телефон = await сцена({телефон: '123'});
    И.крипта = await сцена({payMethod: 'crypto', CRYPTO_ENABLED: true}, () => { payMethod = 'cash'; placeOrder(); });
    И.перевод = await сцена({payMethod: 'transfer', TRANSFER_ENABLED: true}, дать(200, ОК));
    И.перевод_выкл = await сцена({payMethod: 'transfer'}, дать(200, ОК));
    И.английский = await сцена({lang: 'en'}, дать(500, {error: 'boom'}));
    И.английский_отказ = await сцена({lang: 'en'}, дать(400, {error: 'refused'}));
  } catch (e) { И.error = String((e && e.stack) || e).slice(0, 900); }
  console.log(JSON.stringify(И));
  process.exit(0);
})();
"""


def узел(код):
    with tempfile.TemporaryDirectory() as tmp:
        js = os.path.join(tmp, "run.js")
        open(js, "w", encoding="utf-8").write(код)
        r = subprocess.run(["node", js], capture_output=True, text=True, timeout=120)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:                                               # noqa: BLE001
        return {"error": (r.stderr or r.stdout or "узел ничего не ответил")[-600:]}


НЕТ_ОТВЕТА_RU = "Нет подтверждения. Перед повтором проверьте заказы."
НЕ_ПРИНЯТ_RU = "Заказ не принят. Корзина сохранена."
КНОПКА = [False, "Подтвердить заказ", ""]
_НЕТ = object()


def страница(S, CSS, полная=True):
    if not ТИХО[0]: print("── Ж. Страница: стили, слоты, модуль, старые входы в игру ──")
    eq("Ж1 стили игры подключены", re.findall(r'<link rel="stylesheet" href="/delivery-run/([\w.]+)">', S),
       ["game.css", "entrypoints.css", "store.css"])
    слоты = ["dr-catalog", "dr-cart", "dr-won-empty", "dr-profile", "dr-checkout", "dr-tracking", "dr-stage", "dr-invite",
             "dr-invite-slot", "dr-dismiss"]
    eq("Ж2 каждый слот турнира на странице один раз", [S.count(f'id="{i}"') for i in слоты], [1] * len(слоты))
    def внутри(слот, родитель):
        a = S.find(f'id="{родитель}"'); b = S.find(f'id="{слот}"')
        return a != -1 and b != -1 and a < b
    eq("Ж3 слоты стоят в своих экранах: витрина, корзина, профиль, оформление, заказ",
       [внутри("dr-catalog", "promo-hero"), внутри("dr-cart", "pg-cart"), внутри("dr-won-empty", "cart-empty"),
        внутри("dr-profile", "pg-profile"), внутри("dr-checkout", "pg-checkout"), внутри("dr-tracking", "aod-ov")], [True] * 6)
    модуль = re.search(r'<script type="module" id="ambar-dr-store-v1">(.*?)</script>', S, re.S)
    код = модуль.group(1) if модуль else ""
    eq("Ж4 модуль витрины: один, грузит store.mjs, кладёт window.ambarDeliveryRun",
       (S.count('id="ambar-dr-store-v1"'), "import {attachStore} from '/delivery-run/store.mjs';" in код,
        "window.ambarDeliveryRun=attachStore({" in код), (1, True, True))
    eq("Ж5 старые входы в игру ведут в турнир",
       [bool(re.search(r"function %s\(\)\{\s*if\(window\.ambarDeliveryRun\)return window\.ambarDeliveryRun\.open\(\);" % f, S))
        for f in ("openGame", "openProfileGame")], [True, True])
    eq("Ж6 прежние кнопки «Игра» спрятаны стилями турнира, сами на странице остались",
       ("#hub-game,#aod-game-wrap{display:none!important}" in CSS, S.count('id="hub-game"'), S.count('id="aod-game-wrap"')), (True, 1, 1))
    eq("Ж7 статус заказов уходит турниру из checkActiveOrder", S.count("window.ambarDeliveryRun?.checkOrders("), 1)
    eq("Ж8 страница зовёт перерисовку карточек турнира", S.count("window.ambarDeliveryRun?.render();") >= 8, True)
    if полная:
        плохие = []
        for n in sorted(os.listdir(ИГРА)):
            if n.endswith(".mjs"):
                r = subprocess.run(["node", "--check", os.path.join(ИГРА, n)], capture_output=True, text=True, timeout=60)
                if r.returncode:
                    плохие.append(n)
        eq("Ж9 модули игры разбираются node", плохие, [])

    if not ТИХО[0]: print("── З. placeOrder(): настоящий код страницы в node ──")
    a = S.find("// AMBAR DR checkout acknowledgement v1"); b = S.find("// ── CRYPTO PAYMENT FLOW", a)
    eq("З0 код оформления найден на странице", a != -1 and b != -1, True)
    И = узел(JS_ДО + (S[a:b] if a != -1 and b != -1 else "function placeOrder(){}") + JS_ПОСЛЕ)
    eq("З0 сценарии в node дошли до конца", И.get("error", ""), "")
    def п(имя, *путь, нет=None):
        x = И.get(имя, _НЕТ)
        for k in путь:
            x = x.get(k, _НЕТ) if isinstance(x, dict) else _НЕТ
        return нет if x is _НЕТ else x
    eq("З1 запрос: POST /api/order наличными, состав и сумма корзины, подпись Telegram",
       п("успех", "запрос"), {"url": "/api/order", "method": "POST", "оплата": "cash", "сумма": 300,
                              "строки": [["p1", 3, 300]], "подпись": "user=test", "оффер": "", "тест": False})
    eq("З2 пока ответа нет: кнопка занята, «Отправляем заказ…», корзина цела, записи о заказе нет, со страницы не ушли",
       (п("успех", "в_пути", "кнопка"), п("успех", "в_пути", "cart"), п("успех", "в_пути", "заказы"), п("успех", "в_пути", "pg")),
       ([True, "Отправляем заказ…", "true"], {"p1": 3}, [], "checkout"))
    eq("З3 ответ пришёл: в истории номер сервера, корзина пуста, открыт каталог, кнопка как была",
       (п("успех", "после", "заказы"), п("успех", "после", "в_памяти"), п("успех", "после", "cart"), п("успех", "после", "pg"),
        п("успех", "после", "кнопка"), п("успех", "после", "тосты")), (["AMBSRV1"], ["AMBSRV1"], {}, "catalog", КНОПКА, []))
    ж = п("успех", "после", "журнал", нет=[])
    eq("З4 после ответа: уведомление с номером сервера, турниру сказано о заказе, статус перечитан",
       (sum(1 for x in ж if x.startswith("notify:") and "#AMBSRV1" in x), ж.count("accepted:AMBSRV1:false"),
        "checkActiveOrder" in ж, "resetTestOrder" in ж, "showVerifyWall" in ж), (1, 1, True, False, False))
    eq("З5 три нажатия подряд и четвёртое после ответа — один запрос и один заказ",
       (п("двойное", "после", "запросов"), п("двойное", "после", "заказы"), п("двойное", "после", "тосты")),
       (1, ["AMBSRV1"], ["emptyCart"]))
    def без_ответа(имя, тост=НЕТ_ОТВЕТА_RU):
        return (п(имя, "после", "cart"), п(имя, "после", "заказы"), п(имя, "после", "в_памяти"), п(имя, "после", "pg"),
                п(имя, "после", "тосты"), п(имя, "после", "кнопка"), п(имя, "после", "запросов"),
                sum(1 for x in п(имя, "после", "журнал", нет=[]) if x.startswith(("accepted", "notify"))))
    цело = ({"p1": 3}, [], [], "orders", [НЕТ_ОТВЕТА_RU], КНОПКА, 1, 0)
    eq("З6 сервер ответил 500: корзина цела, записи о заказе нет, открыта «История», повтора нет", без_ответа("сбой500"), цело)
    eq("З7 обрыв сети — то же", без_ответа("обрыв"), цело)
    eq("З8 ответ не JSON — то же", без_ответа("не_json"), цело)
    eq("З9 ответ «ок» без номера заказа — то же", без_ответа("без_номера"), цело)
    eq("З10 ответ 408 — не отказ, а «нет подтверждения»", без_ответа("ответ408"), цело)
    отказ = ({"p1": 3}, [], [], "cart", [НЕ_ПРИНЯТ_RU], КНОПКА, 1, 0)
    eq("З11 отказ 400: корзина цела, открыта корзина, «Заказ не принят»", без_ответа("отказ400"), отказ)
    eq("З12 отказ в ответе 200 — то же", без_ответа("отказ200"), отказ)
    eq("З13 отказ «только табак»: корзина цела, подсказка магазина, без общего тоста",
       (п("табак", "после", "cart"), п("табак", "после", "pg"), п("табак", "после", "тосты"),
        [x for x in п("табак", "после", "журнал", нет=[]) if x in ("smokePush", "renderSmokeBar")]),
       ({"p1": 3}, "cart", [], ["smokePush", "renderSmokeBar"]))
    eq("З14 отказ по коду предложения: код ушёл с заказом, снят, показана причина",
       (п("оффер", "запрос", "оффер"), п("оффер", "после", "cart"), п("оффер", "после", "pg"), п("оффер", "после", "тосты"),
        "offerClear" in п("оффер", "после", "журнал", нет=[])), ("CODE1", {"p1": 3}, "cart", ["оффер:used"], True))
    eq("З15 без ответа 17,999 с — ещё ждём: запрос не прерван, кнопка занята",
       (п("таймаут", "до", "прерван"), п("таймаут", "до", "кнопка"), п("таймаут", "до", "pg")),
       ([False], [True, "Отправляем заказ…", "true"], "checkout"))
    eq("З16 18 с без ответа: запрос прерван, «нет подтверждения»", (п("таймаут2", "после", "прерван"),) + без_ответа("таймаут2"),
       ([True],) + цело)
    eq("З17 приз из ответа сервера дописан в запись заказа, турниру сказано, что приз ждали",
       (п("приз", "после", "строки"), "accepted:AMBSRV2:true" in п("приз", "после", "журнал", нет=[])), ([["p1", "p90*"]], True))
    eq("З18 пока ждали, в корзину добавили и поставили чаевые: ушедшее снято, добавленное и чаевые остались",
       (п("дополнили", "после", "cart"), п("дополнили", "после", "tip"), п("дополнили", "после", "строки")),
       ({"p1": 2, "p2": 1}, 50, [["p1"]]))
    eq("З19 чаевые ушли в сумме заказа и после ответа сброшены", И.get("чаевые"), {"сумма": 350, "tip_после": 0})
    eq("З20 сервер просит проверку клиента: стена показана после ответа, не до",
       ("showVerifyWall" in п("проверка", "в_пути", "журнал", нет=[]), п("проверка", "после", "журнал", нет=[]).count("showVerifyWall"),
        п("проверка", "pending")), (False, 1, "1"))
    eq("З21 ответ застал клиента в корзине: остаётся в корзине, она перерисована",
       (п("с_корзины", "после", "pg"), "renderCart" in п("с_корзины", "после", "журнал", нет=[])), ("cart", True))
    eq("З22 сбой застал клиента в «Истории»: она перечитана, без перехода",
       (п("ушёл_в_историю", "после", "pg"), [x for x in п("ушёл_в_историю", "после", "журнал", нет=[]) if x in ("syncOrders", "go:orders")]),
       ("orders", ["syncOrders"]))
    eq("З23 разовый адрес фаундера снят только после ответа сервера; при сбое остаётся",
       (п("фаундер", "в_пути", "адресов"), п("фаундер", "после", "адресов"), п("фаундер_сбой", "после", "адресов")), (1, 0, 1))
    eq("З24 тест-заказ: метка ушла, после ответа флажок снят и показано «Тест-заказ оформлен»",
       (п("тест", "запрос", "тест"), "resetTestOrder" in п("тест", "после", "журнал", нет=[]), п("тест", "после", "тосты")),
       (True, True, ["Тест-заказ оформлен"]))
    eq("З25 пустая корзина, нет адреса, номер не подтверждён, короткий телефон — запроса нет",
       [п(k, "после", "запросов") for k in ("пусто", "без_адреса", "без_номера_тг", "плохой_телефон")], [0, 0, 0, 0])
    eq("З26 оплата криптой уходит своей дорогой и замок оформления не держит: следующий заказ наличными отправлен",
       ("startCryptoPayment" in п("крипта", "в_пути", "журнал", нет=[]), п("крипта", "в_пути", "запросов"), п("крипта", "после", "запросов")),
       (True, 0, 1))
    eq("З27 способ оплаты: перевод — только где он включён", (п("перевод", "запрос", "оплата"), п("перевод_выкл", "запрос", "оплата")),
       ("transfer", "cash"))
    eq("З28 английский: кнопка и оба сообщения",
       (п("английский", "в_пути", "кнопка"), п("английский", "после", "тосты"), п("английский_отказ", "после", "тосты")),
       ([True, "Sending order…", "true"], ["No confirmation. Check your orders before trying again."],
        ["Order not accepted. Your cart is saved."]))


# ── сервер турнира на node — только с набором пакета ───────────────────────────
УЗЕЛ_ТУРНИРА = r"""
// Настоящий сервер турнира из набора пакета; часы — те же, что у теста (сдвиг в миллисекундах).
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const kit = resolve(process.argv[2]), port = Number(process.argv[3]), shift = Number(process.argv[4]);
const {createTournamentServer} = await import(pathToFileURL(resolve(kit, 'server/server.mjs')).href);
const adapter = (await import(pathToFileURL(resolve(kit, 'ambar-auth/adapter-telegram.mjs')).href)).default;
const config = JSON.parse(await readFile(resolve(kit, 'server/config.ambar.json'), 'utf8'));
const service = createTournamentServer({config, adapter, filename: process.env.DR_DB, origin: process.env.DR_ORIGIN,
  clock: () => Date.now() + shift});
console.log(await service.listen(port));
"""


async def узел_турнира():
    """Сервер турнира из набора (node) ходит в настоящие закрытые ручки моста по настоящей сети на 127.0.0.1."""
    print("── И. Сервер турнира (node) с настоящим мостом ──")
    if not НАБОР:
        print("  пропущено: набор пакета не указан (AMBAR_DR_KIT=<распакованный набор с server/ и ambar-auth/>)")
        return
    import socket
    import aiohttp
    from aiohttp import web
    db._db = AsyncMongoMockClient()["delivery_run_node"]
    api_server._rl_hits.clear()
    часы_на(В_ТУРНИРЕ); турнир(True)
    мост = web.Application()
    dr_ambar_auth.install_dr_routes(мост, _проверка, api_server.INIT_DATA_MAX_AGE)
    runner = web.AppRunner(мост); await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0); await site.start()
    порт_моста = runner.addresses[0][1]
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0)); порт = sock.getsockname()[1]
    адрес = f"http://127.0.0.1:{порт}"
    proc = None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            js = os.path.join(tmp, "node_cup.mjs")
            open(js, "w", encoding="utf-8").write(УЗЕЛ_ТУРНИРА)
            env = dict(os.environ, DR_DB=os.path.join(tmp, "cup.sqlite"), DR_ORIGIN=адрес,
                       DR_INTERNAL_URL=f"http://127.0.0.1:{порт_моста}", DR_INTERNAL_TOKEN=СЕКРЕТ)
            proc = await asyncio.create_subprocess_exec("node", js, НАБОР, str(порт), str(int(ЧАСЫ.сдвиг * 1000)), env=env,
                                                        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
            try:
                первая = (await asyncio.wait_for(proc.stdout.readline(), 20)).decode().strip()
            except asyncio.TimeoutError:
                первая = "нет ответа за 20 с"
            eq("И1 сервер турнира из набора поднялся", первая, адрес)
            if первая != адрес:
                return
            async with aiohttp.ClientSession() as http:
                async def турниру(путь, uid=None, тело=None):
                    шапки = {"Origin": адрес, **({"Authorization": "tma " + подпись(uid)} if uid else {})}
                    async with http.request("POST" if тело is not None else "GET", адрес + "/api/dr/" + путь,
                                            headers=шапки, json=тело) as r:
                        return r.status, await r.json()
                eq("И2 без подписи Telegram — 401", (await турниру("load"))[0], 401)
                st, d = await турниру("load", 521)
                eq("И3 клиент без заказа: турнир идёт, допуска нет",
                   (st, d.get("tournament", {}).get("status"), d.get("me", {}).get("eligible")), (200, "live", False))
                st, d = await турниру("start", 521, {"mode": "ranked", "requestId": "a" * 32})
                eq("И4 без допуска заезд не зачётный и попытку не тратит",
                   (st, d.get("counted"), d.get("attempts", {}).get("remaining")), (200, False, 10))
                st, r = await заказ(521, [строка(ТОВАР, ШТУК)])
                st, d = await турниру("load", 521)
                eq("И5 заказ ждёт подтверждения магазина — допуска ещё нет", d.get("me", {}).get("eligible"), False)
                await принять(r.get("order_id"))
                st, d = await турниру("load", 521)
                eq("И6 магазин принял заказ — допуск есть", (st, d.get("me", {}).get("eligible")), (200, True))
                st, d = await турниру("start", 521, {"mode": "ranked", "requestId": "b" * 32})
                eq("И7 с допуском заезд зачётный, попытка списана",
                   (st, d.get("counted"), d.get("attempts", {}).get("remaining")), (200, True, 9))
                st, r = await заказ(522, [строка(ТОВАР, 1)])
                await принять(r.get("order_id"))
                st, d = await турниру("load", 522)
                eq("И8 принятый заказ меньше порога допуска не даёт", d.get("me", {}).get("eligible"), False)
    finally:
        if proc and proc.returncode is None:
            proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(), 5)
            except asyncio.TimeoutError:
                proc.kill()
        await runner.cleanup()


# ── прогон ───────────────────────────────────────────────────────────────────
def подменить(mod, имя, было, стало):
    """Нарочно испорченное правило сервера: функция модуля пересобирается из своего текста с правкой."""
    src = inspect.getsource(raw(getattr(mod, имя)))
    assert src.count(было) == 1, (имя, было[:60], src.count(было))
    exec(compile(src.replace(было, стало), mod.__file__, "exec"), mod.__dict__)


async def прогон(порча=None, полная=True):
    FAIL.clear(); ВСЕГО[0] = 0
    S = open(СТРАНИЦА, encoding="utf-8").read()
    CSS = open(os.path.join(ИГРА, "store.css"), encoding="utf-8").read()
    прежние, часть = [], "всё"
    try:
        for где, имя, было, стало in (порча or []):
            if где == "страница":
                assert S.count(было) == 1, (где, было[:60], S.count(было))
                S = S.replace(было, стало); часть = "страница"
            elif где == "стили":
                assert CSS.count(было) == 1, (где, было[:60], CSS.count(было))
                CSS = CSS.replace(было, стало); часть = "страница"
            else:
                mod = МОДУЛИ[где]
                прежние.append((mod, имя, getattr(mod, имя)))
                подменить(mod, имя, было, стало); часть = "сервер"
        if часть != "страница":
            await сервер()
        if часть != "сервер":
            страница(S, CSS, полная)
    except Exception as e:                                          # noqa: BLE001
        FAIL.append(f"упал: {type(e).__name__}: {e}")
    finally:
        for mod, имя, f in прежние:
            setattr(mod, имя, f)
    return list(FAIL)


ФИЛЬТР = ("                     if \"dr_prize\" not in it and \"dr_prize_ref\" not in it]", "                     if True]")
ФИЛЬТР2 = ("             if \"dr_prize\" not in it and \"dr_prize_ref\" not in it]", "             if True]")
СНИМОК = "    order_doc[\"dr_goods_fils\"] = await goods_snapshot(order_doc, _load_catalog_by_id, _catalog_unit_price)\n"
ЗАПИСЬ = "        await _dr_save_order(db, order_doc)\n"
ПОСЛЕ_ЗАПИСИ = "        items = order_doc[\"items\"]\n        item_lines = order_doc[\"item_lines\"]\n"

ПОРЧИ = [
    ("строки приза из запроса не отбрасываются ни на входе, ни при оформлении",
     [("api_server", "handle_create_order", *ФИЛЬТР), ("api_server", "_finalize_accepted_order", *ФИЛЬТР2)]),
    ("при оформлении оплаченного счёта строки приза не отбрасываются",
     [("api_server", "_finalize_accepted_order", *ФИЛЬТР2)]),
    ("снимка суммы товаров на заказе нет",
     [("api_server", "_finalize_accepted_order", СНИМОК, "    order_doc[\"dr_goods_fils\"] = 0\n")]),
    ("снимок — весь итог заказа, с чаевыми",
     [("api_server", "_finalize_accepted_order", СНИМОК, "    order_doc[\"dr_goods_fils\"] = int(round(float(total) * 100))\n")]),
    ("подарок магазина считается в снимке как купленный товар",
     [("dr_ambar_auth", "_goods", "        if item.get(\"gift\") or item.get(\"dr_prize\"):\n", "        if item.get(\"dr_prize\"):\n")]),
    ("скидка по коду предложения в снимке не учтена",
     [("dr_ambar_auth", "_goods", "            cost += discount\n", "            pass\n")]),
    ("ответ на заказ без dr_prize",
     [("api_server", "handle_create_order", "\"test\": test, \"dr_prize\": result.get(\"dr_prize\")},", "\"test\": test},")]),
    ("заказ пишется мимо призов — прежней db.save_order",
     [("api_server", "_finalize_accepted_order", ЗАПИСЬ, "        await db.save_order(oid, order_doc)\n")]),
    ("операторам и в ответ уходит состав, взятый до записи заказа",
     [("api_server", "_finalize_accepted_order", ПОСЛЕ_ЗАПИСИ, "        pass\n")]),
    ("«ждёт подтверждения» — у любого неподтверждённого заказа",
     [("api_server", "handle_active_order", "\"dr_pending\":   _dr_pending(o),", "\"dr_pending\":   o.get(\"status\") == \"pending\",")]),
    ("порог турнира не сверяется",
     [("dr_ambar_auth", "_qualifying_amounts", "    if goods - refunded < MIN_FILS:\n", "    if goods - refunded < 0:\n")]),
    ("«ждёт подтверждения» показан и без включённого турнира",
     [("dr_ambar_auth", "pending_order", "not os.environ.get(\"DR_INTERNAL_TOKEN\") or ", "")]),
    ("история клиента отдаёт служебные поля турнира",
     [("api_server", "handle_orders", "            _dr_hist.pop(_dr_key, None)\n", "            pass\n")]),
    ("из папки игры отдаётся любой файл",
     [("api_server", "_is_public_asset", "        return parts[-1].endswith((\".mjs\", \".css\", \".woff2\", \".webp\"))\n", "        return True\n")]),
    ("файлы игры лежат в кэше сутки",
     [("api_server", "handle_static", "                \".webp\": \"image/webp\"}.get(filepath.suffix, mime)\n        cache_header = \"no-cache\"\n",
       "                \".webp\": \"image/webp\"}.get(filepath.suffix, mime)\n")]),
    ("шрифт и картинка игры — без своего типа",
     [("api_server", "handle_static", "        mime = {\".mjs\": \"text/javascript\", \".css\": \"text/css\", \".woff2\": \"font/woff2\",\n                \".webp\": \"image/webp\"}.get(filepath.suffix, mime)\n",
       "        mime = \"application/octet-stream\"\n")]),
    ("закрытые ручки моста не подключены",
     [("api_server", "build_app", "    install_dr_routes(app, validate_init_data, INIT_DATA_MAX_AGE)\n", "    pass\n")]),
    ("мост не сверяет Bearer",
     [("dr_ambar_auth", "install_dr_routes", "        if len(auth) != 1 or not hmac.compare_digest(auth[0].encode(), expected):\n",
       "        if len(auth) > 1:\n")]),
    ("мост пускает заблокированного клиента",
     [("dr_ambar_auth", "install_dr_routes", "                if await db.is_banned(int(account)):\n", "                if False:\n")]),
    ("мост собирается и без даты начала турнира",
     [("dr_ambar_auth", "install_dr_routes", "    _start()\n", "    pass\n")]),
    ("водитель не записывает подтверждённую сумму",
     [("driver_routes", "handle_delivered", "        req[\"dr_cash_fils\"] = dr_cash\n", "        pass\n")]),
    ("сумма водителя пишется и поверх расчёта у двери",
     [("dr_ambar_auth", "cash_receipt", "    if settled is not True or order.get(\"settle\") or order.get(\"pay_parts\"):\n",
       "    if order.get(\"pay_parts\"):\n")]),
    ("страница: замок от второго нажатия снят",
     [("страница", None, "function placeOrder(){\n  if(_drOrderInFlight)return;\n", "function placeOrder(){\n")]),
    ("страница: ждём ответа три минуты вместо 18 секунд",
     [("страница", None, "const timeout=setTimeout(()=>ac.abort(),18000);", "const timeout=setTimeout(()=>ac.abort(),180000);")]),
    ("страница: без ответа корзина чистится",
     [("страница", None, "      if(curPg==='orders')syncOrders();else go('orders');\n",
       "      cart={};saveCart();if(curPg==='orders')syncOrders();else go('orders');\n")]),
    ("страница: без ответа клиента уводит в каталог",
     [("страница", None, "      if(curPg==='orders')syncOrders();else go('orders');\n", "      go('catalog');\n")]),
    ("страница: запись о заказе появляется до ответа сервера",
     [("страница", None, "  return (async()=>{\n    const ac=new AbortController();",
       "  orders.unshift({order_id:oid,items:[...items],total,status:'pending'});\n  return (async()=>{\n    const ac=new AbortController();")]),
    ("страница: в истории номер телефона, а не сервера",
     [("страница", None, "      const id=res.order_id;\n", "      const id=oid;\n")]),
    ("страница: сбой сервера принят за отказ",
     [("страница", None, "((response.status>=400&&response.status<500&&response.status!==408)||",
       "((response.status>=400&&response.status!==408)||")]),
    ("страница: ответ 408 принят за отказ",
     [("страница", None, "response.status<500&&response.status!==408)||", "response.status<500)||")]),
    ("страница: отказ показан как «нет подтверждения»",
     [("страница", None, "        if(!refused){uncertain();return}\n", "        if(true){uncertain();return}\n")]),
    ("страница: корзина чистится целиком, а не на отправленное",
     [("страница", None, "        if(cart[item.id]>item.qty)cart[item.id]-=item.qty;\n        else {delete cart[item.id];delete beerPcs[item.id]}\n",
       "        {delete cart[item.id];delete beerPcs[item.id]}\n")]),
    ("страница: чаевые сбрасываются, даже если их поменяли, пока ждали",
     [("страница", None, "      if(tip===sentTip)tip=0;\n", "      tip=0;\n")]),
    ("страница: приз из ответа сервера в запись заказа не попадает",
     [("страница", None, "        receipt.items=[...receipt.items,gift];\n", "        receipt.items=[...receipt.items];\n")]),
    ("страница: турниру о принятом заказе не говорят",
     [("страница", None, "      window.ambarDeliveryRun?.accepted(res,drExpected);\n", "")]),
    ("страница: кнопка остаётся занятой после ответа",
     [("страница", None, "      ctl.disabled=priorDisabled;ctl.removeAttribute('aria-busy');\n", "      ctl.removeAttribute('aria-busy');\n")]),
    ("страница: стена проверки клиента — до ответа сервера",
     [("страница", None, "  // The paid and simulated crypto flows branch off above, before this lock.\n",
       "  showVerifyWall();\n")]),
    ("страница: разовый адрес фаундера снимается до ответа",
     [("страница", None, "  // The paid and simulated crypto flows branch off above, before this lock.\n",
       "  if(FOUNDER){const s0=getSaved();s0.splice(activeAddrIdx,1);setSaved(s0);}\n")]),
    ("страница: замок оформления ставится до ветки крипты",
     [("страница", None, "  if(payMethod==='crypto' && CRYPTO_ENABLED){\n", "  if(payMethod==='crypto' && CRYPTO_ENABLED){\n    _drOrderInFlight=true;\n")]),
    ("страница: стили витрины турнира не подключены",
     [("страница", None, "<link rel=\"stylesheet\" href=\"/delivery-run/store.css\">\n", "")]),
    ("страница: слота турнира в оформлении нет",
     [("страница", None, "id=\"dr-checkout\"", "id=\"dr-checkout-x\"")]),
    ("страница: модуль витрины грузит не тот файл",
     [("страница", None, "import {attachStore} from '/delivery-run/store.mjs';", "import {attachStore} from '/delivery-run/store.js';")]),
    ("страница: кнопка «Игра» в профиле открывает старую игру",
     [("страница", None, "function openProfileGame(){\n  if(window.ambarDeliveryRun)return window.ambarDeliveryRun.open();\n", "function openProfileGame(){\n")]),
    ("страница: статус заказов турниру не уходит",
     [("страница", None, "    window.ambarDeliveryRun?.checkOrders(d.active&&Array.isArray(d.orders)?d.orders:[]);\n", "")]),
    ("стили: прежние кнопки «Игра» не спрятаны",
     [("стили", None, "#hub-game,#aod-game-wrap{display:none!important}", "")]),
]


async def main():
    await прогон()
    await узел_турнира()
    провалы, основных = list(FAIL), ВСЕГО[0]
    if "--без-порч" in sys.argv:
        print(("\nВСЁ СОШЛОСЬ — пунктов " + str(основных)) if not провалы else f"\nПРОВАЛЫ ({len(провалы)}): {провалы}")
        return 1 if провалы else 0
    if провалы:
        print(f"\nПРОВАЛЫ ({len(провалы)}): {провалы}")
        return 1
    print("── К. Чуткость: нарочно испорченные правила ──")
    ТИХО[0] = True
    не_пойманы = []
    for имя, порча in ПОРЧИ:
        # Поймана — только провалом пункта: порча, от которой тест упал или страница не исполнилась,
        # ничего не доказывает (так порча могла бы «пройти» любой тест).
        итог = await прогон(порча, полная=False)
        поймали = [f for f in итог if not f.startswith(("упал", "З0 "))]
        print(("  ok  " if поймали else "  FAIL") + f" {имя} — провалов {len(поймали)}"
              + ("" if поймали else f" ({'; '.join(итог)[:200] or 'ни одного'})"))
        if not поймали:
            не_пойманы.append(имя)
    чисто = await прогон(полная=False)
    ТИХО[0] = False
    FAIL.clear()
    for имя in не_пойманы:
        FAIL.append("порча не поймана: " + имя)
    eq(f"К1 все {len(ПОРЧИ)} порч пойманы", не_пойманы, [])
    eq("К2 после возврата правил сценарий снова чистый", чисто, [])
    if FAIL:
        print(f"\nПРОВАЛЫ ({len(FAIL)}): {FAIL}")
        return 1
    print(f"\nВСЁ СОШЛОСЬ — пунктов {основных + 2} (из них порч {len(ПОРЧИ)}, все пойманы)")
    return 0


sys.exit(asyncio.run(main()))
