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
     собирается; без Bearer — 403; session, orders и cart-prize отвечают как описано в пакете
     (четвёртая, notices, — своя, см. С).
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
  Л. Отбор (владелец, 20 дек 2026: «выкладывай сначала мне и владельцу у которого эмуляция крипты»):
     /api/me → game и сессия у моста турнира — одно правило: аккаунт из списка владельца и аккаунт
     с «Эмуляцией»; остальным мост отказывает.
  М. Одна попытка — один заказ: повтор POST /api/order с тем же ключом попытки (client_req) отдаёт
     уже записанный заказ; два одновременных запроса пишут один заказ; отменённый заказ, другой ключ,
     другой клиент и запрос без ключа — новый заказ; через полчаса ключ не действует.
  Н. Страница, настоящий код в node: турнир (стили, модули, витрина) подключается только при «да» от
     сервера, иначе на странице ничего турнирного и прежняя мини-игра грузит своё; ключ попытки в
     placeOrder() — тот же при повторе той же корзины в 15 минут, новый после принятого заказа,
     смены корзины и по сроку.
  О. Подсказка-рука у флажка «Акции» (promo.mjs как он есть) и приглашение «Турнир открыт» (кусок
     store.mjs как он есть) в node на своих часах: под заставкой магазина рука не выходит, а после её
     ухода выходит через 2,5 с; приглашение ждёт, пока уйдёт верхнее уведомление магазина, и ни в
     одном сценарии не видно вместе с ним. Экран здесь — заглушки; на настоящем экране то же
     пройдено нажатиями на стенде.
  П. Репетиция (владелец, 21 дек 2026, на вопрос «засчитывать вашим аккаунтам тестовый заказ и заказ
     по „Эмуляции“ как допуск к зачётным заездам?» — «Засчитывать»): пока турнир открыт только отбору,
     аккаунту из отбора тест-заказ и «Эмуляция» идут в допуск, как обычный заказ, — от 300 AED и
     принятые магазином; оплаченными они не считаются (права на приз нет); пробная оплата криптой,
     «в долг», «без оплаты» и отменённый — не в счёт; чужим и после открытия турнира всем репетиции нет.
     Путь владельца целиком: тест-заказ принимает панель оператора в тест-режиме — настоящая ручка
     operator_routes.handle_accept со своим входом и своими воротами, — и мост отдаёт допуск.
  Р. Допуск без заказа (владелец, 26 дек 2026: «сделай так чтоб мой аккаунт тоже в турнире мог
     учавствовать», «я заказ на 300 дирхам не делал а все равно хочу»): аккаунтам владельца
     (config.DR_FREE_IDS) зачётные заезды открыты без единого заказа — и под отбором, и когда турнир
     открыт всем; права на приз это не даёт; остальным клиентам по-прежнему нужен заказ.
  С. Друзья и сообщения в бот (владелец, 26 дек 2026: «за каждого приглашенного в бот друга который
     запустил приложение выдавать +5 попыток», «присылать сообщения в бот если их кто то обогнал»;
     тексты согласованы с ним в тот же день — «Да, делай», здесь они дословно): друг — новый человек,
     пришедший в бот по ссылке клиента (настоящая команда /start) и открывший приложение
     (настоящий /api/me), один раз; мост отдаёт турниру попытки за друзей и принимает от него
     новости; каждому — на его языке, одна новость — одно сообщение, повтор — только если точно не ушло.
     Telegram здесь — заглушка на месте api.telegram.org.
  Т. Страница: «Пригласить друга» из турнира (текст и ссылка — те же, что в сообщении), кнопка из
     сообщения (?startapp=cup) открывает турнир; кнопки и счётчик попыток — настоящий кусок game.mjs.
  Я. Наружу тест не ходит: карточка заказа виджетом (widget_card) заглушена, а любой запрос не на
     этот компьютер обрывается и проваливает пункт — и в основном прогоне, и в прогонах порч.

Турнир привязан к датам (до 31 дек 2026, 12:00 Дубая), поэтому тест живёт в своём времени: часы
магазина и модулей пакета — одни, поставлены на 25 дек 2026 и переводятся за полдень 31 дек.
База в памяти не умеет ни сессий, ни частичных индексов: dr_gifts._within и dr_gifts._ensure_indexes
здесь заменены прямыми — откат при сбое и уникальность orders.dr_prize_ref этот тест не проверяет.
Ещё она иначе, чем MongoDB, отвечает на find_one_and_update с документом «после» (см. _как_монго ниже):
ответ подогнан под настоящую базу, сами db.claim_order и ручка панели — как есть.

    python3 tools/test_delivery_run.py [--без-порч]
"""
import asyncio, inspect, json, math, os, pathlib, re, secrets, subprocess, sys, tempfile
import time as _time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN",
           "BOT_USERNAME", "WEBAPP_URL"):
    os.environ[_k] = ""                                         # пусто, но задано: .env такое не перекроет — ни базы, ни телеграма
_ТУРНИР_ENV = ("DR_INTERNAL_TOKEN", "DR_ORDERS_FROM", "DR_GIFTS_ENABLED", "DR_PRIZE_1_SKU", "DR_PRIZE_2_SKU", "DR_PRIZE_3_SKU")
for _k in ("AMBAR_TEST_IDS", "AMBAR_FOUNDER_ID", "AMBAR_GAME_IDS", "AMBAR_WIDGET_IDS", "AMBAR_DR_FREE_IDS", *_ТУРНИР_ENV):
    os.environ[_k] = ""
os.environ["AMBAR_OWNER_IDS"] = "1"
os.environ["AMBAR_TEST_ORDER_IDS"] = "1"
os.environ["AMBAR_TEST_OPERATOR_IDS"] = "1"                       # он же тест-оператор панели (пункт П13)
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timezone                               # noqa: E402
from types import SimpleNamespace                                     # noqa: E402
from urllib.parse import urlencode, parse_qsl                         # noqa: E402
from multidict import CIMultiDict                                     # noqa: E402
from aiohttp.test_utils import make_mocked_request                    # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, offers, api_server, op_route, owner_routes as owr          # noqa: E402
import config, config_offices, config_gift, geo_watch                 # noqa: E402
import driver_routes as dr, operator_routes as op                     # noqa: E402
import dr_ambar_auth, dr_gifts, dr_notices, bot                       # noqa: E402
import aiohttp, widget_card                                           # noqa: E402
from yarl import URL                                                  # noqa: E402
for _k in _ТУРНИР_ENV:
    os.environ.pop(_k, None)                                    # настройки турнира ставит сам тест: «не задано» — не пустая строка

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "index-6.html")
ИГРА = os.path.join(ROOT, "delivery-run")
НАБОР = os.environ.get("AMBAR_DR_KIT") or ""
МОДУЛИ = {"api_server": api_server, "driver_routes": dr, "operator_routes": op, "dr_ambar_auth": dr_ambar_auth, "db": db,
          "bot": bot, "dr_notices": dr_notices}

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
dr_ambar_auth.time = ЧАСЫ; dr_gifts.time = ЧАСЫ; dr_notices.time = ЧАСЫ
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
# Карточка заказа виджетом (widget_card, аккаунтам config.WIDGET_IDS — без списка это тестеры, то
# есть клиент 1 этого теста) ходит в Telegram сама, мимо tg_send: без заглушки тест слал запросы на
# api.telegram.org (с пустым токеном они никому не доходили). Ответ — как у Telegram без токена.
async def _виджет(method, **kw): return {"ok": False, "description": "тест: в телеграм не ходим"}
widget_card._call = _виджет
# База в памяти (mongomock 4.3) на find_one_and_update с return_document=AFTER и проекцией без _id ищет
# документ после правки заново по исходному фильтру — и не находит, если правка сняла его условие. Так
# db.claim_order (status: pending → approved) возвращал бы None, и панель оператора отвечала бы «уже взят»
# на только что принятый ею заказ. Настоящая MongoDB отдаёт документ после правки — здесь так же.
from pymongo import ReturnDocument                                    # noqa: E402
from mongomock_motor import AsyncMongoMockCollection as _Коллекция    # noqa: E402
_найти_и_править = _Коллекция.find_one_and_update
async def _как_монго(self, filter, update, *a, **kw):
    проекция = kw.get("projection")
    if kw.get("return_document") is ReturnDocument.AFTER and isinstance(проекция, dict) and проекция.get("_id") == 0:
        doc = await _найти_и_править(self, filter, update, *a, **{**kw, "projection": None})
        if doc is not None:
            показать = {k for k, v in проекция.items() if v}
            doc = {k: v for k, v in doc.items() if (k in показать if показать else проекция.get(k, 1))}
        return doc
    return await _найти_и_править(self, filter, update, *a, **kw)
_Коллекция.find_one_and_update = _как_монго
# И сторож на всё остальное: запрос через aiohttp не на этот компьютер обрывается и попадает в НАРУЖУ
# (пункты Я1 и К3 ждут, что список пуст). Свой сервер турнира на 127.0.0.1 (раздел И) — можно.
НАРУЖУ = []
ТЕЛЕГРАМ = [None]                                                   # заглушка Telegram для сообщений турнира (раздел С); None — нельзя
class _Ответ:
    """Ответ Telegram, каким его видит aiohttp-клиент: только то, что от него берут."""
    def __init__(self, тело): self.тело = тело
    async def json(self, **k): return self.тело
    async def __aenter__(self): return self
    async def __aexit__(self, *a): return None
_запрос_aiohttp = aiohttp.ClientSession._request
async def _только_свои(self, method, str_or_url, **kw):
    хост = URL(str(str_or_url)).host
    if хост == "api.telegram.org" and ТЕЛЕГРАМ[0]:
        return _Ответ(await ТЕЛЕГРАМ[0](URL(str(str_or_url)).name, kw.get("json")))
    if хост not in ("127.0.0.1", "localhost", "::1"):
        НАРУЖУ.append(хост)
        raise aiohttp.ClientConnectionError("тест наружу не ходит")
    return await _запрос_aiohttp(self, method, str_or_url, **kw)
aiohttp.ClientSession._request = _только_свои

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


async def человек(uid, **поля):
    """Выдуманный клиент: проверенный, с подтверждённым номером. поля — что у него иначе."""
    if not await db.get_user(uid):
        await db._db.users.insert_one({"telegram_id": uid, "first_name": "Т", "phone_verified": f"97150000{uid:04d}",
                                       "verified": True, "orders_total": 3})
    if поля:
        await db._db.users.update_one({"telegram_id": uid}, {"$set": поля})


async def открыть(uid):
    """Аккаунт с «Эмуляцией» — ему открыта «Игра», а с ней турнир."""
    await человек(uid, crypto_emu_allowed=True)


async def заказ(uid, items, **extra):
    await человек(uid)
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
async def старт(uid, аргумент=None):
    """/start настоящей командой бота (bot.cmd_start); Telegram — заглушка. Отвечает запись клиента."""
    async def ответить(*a, **k): return SimpleNamespace(message_id=1)
    кто = SimpleNamespace(id=uid, first_name="Т", last_name="", username="t", language_code="ru")
    await bot.cmd_start(SimpleNamespace(effective_user=кто, message=SimpleNamespace(reply_text=ответить)),
                        SimpleNamespace(args=[аргумент] if аргумент else [], bot=SimpleNamespace(
                            set_chat_menu_button=_none, unpin_all_chat_messages=_none, pin_chat_message=_none)))
    return await db.get_user(uid) or {}


# Тексты, которые владелец одобрил 26 дек 2026. Менять — только вместе с ним.
ССЫЛКА_В_ТУРНИР = "https://t.me/AmBarDelivery_bot?startapp=cup"
ПОЗВАТЬ = {"ru": "Гоняю в AMBAR за бутылку Dom Pérignon 🍾 Обгонишь меня?",
           "en": "I'm racing for a bottle of Dom Pérignon on AMBAR 🍾 Think you can beat me?"}
def новость(kind, uid=641, key=None, **поля):
    общее = {"account": str(uid), "remaining": 6, "last": False, "kind": kind, "key": key or f"{kind}:1"}
    return {**общее, **{"passed": dict(place=5, was=4, count=1, nick="Speedy", score=1240, gap=85),
                        "spent": dict(remaining=0), "friends": dict(added=5, remaining=11)}[kind], **поля}
ТЕКСТЫ = [
    ("обогнали", новость("passed"),
     "<b>🏍 Вас обогнали</b>\nИгрок Speedy набрал 1\u00a0240 очков и обошёл вас на 85. Вы теперь на 5-м месте.\nПопыток на сегодня: 6.",
     "Вернуть место",
     "<b>🏍 You've been overtaken</b>\nSpeedy scored 1,240 and beat you by 85. You're now 5th.\nRuns left today: 6.", "Take it back"),
    ("обогнали, попыток нет", новость("passed", remaining=0),
     "<b>🏍 Вас обогнали</b>\nИгрок Speedy набрал 1\u00a0240 очков и обошёл вас на 85. Вы теперь на 5-м месте.\n"
     "Попытки на сегодня закончились. Пригласите друга: он откроет приложение, а вы получите +5 попыток.", "Пригласить друга",
     "<b>🏍 You've been overtaken</b>\nSpeedy scored 1,240 and beat you by 85. You're now 5th.\n"
     "You're out of runs for today. Invite a friend: once they open the app, you get +5 runs.", "Invite a friend"),
    ("был первым", новость("passed", place=2, was=1),
     "<b>🍾 Дон Периньон ускользает</b>\nИгрок Speedy набрал 1\u00a0240 очков и обошёл вас на 85. Вы теперь на 2-м месте.\nПопыток на сегодня: 6.",
     "Вернуть место",
     "<b>🍾 Dom Pérignon is slipping away</b>\nSpeedy scored 1,240 and beat you by 85. You're now 2nd.\nRuns left today: 6.", "Take it back"),
    ("выпал из тройки", новость("passed", place=4, was=3),
     "<b>🎁 Вы больше не в призовой тройке</b>\nИгрок Speedy набрал 1\u00a0240 очков и обошёл вас на 85. Вы теперь на 4-м месте.\nПопыток на сегодня: 6.",
     "Вернуть место",
     "<b>🎁 You're out of the top three</b>\nSpeedy scored 1,240 and beat you by 85. You're now 4th.\nRuns left today: 6.", "Take it back"),
    ("второй стал третьим — ещё в тройке", новость("passed", place=3, was=2),
     "<b>🏍 Вас обогнали</b>\nИгрок Speedy набрал 1\u00a0240 очков и обошёл вас на 85. Вы теперь на 3-м месте.\nПопыток на сегодня: 6.", "Вернуть место",
     "<b>🏍 You've been overtaken</b>\nSpeedy scored 1,240 and beat you by 85. You're now 3rd.\nRuns left today: 6.", "Take it back"),
    ("обошли трое", новость("passed", place=7, was=4, count=3),
     "<b>🏍 Вас обогнали</b>\nВас обошли 3 игрока. Вы теперь на 7-м месте.\nПопыток на сегодня: 6.", "Вернуть место",
     "<b>🏍 You've been overtaken</b>\n3 players passed you. You're now 7th.\nRuns left today: 6.", "Take it back"),
    ("первого обошли сразу пятеро — «тройка», а не «Дон Периньон»; ника нет, счёт меньше тысячи", новость("passed", place=6, was=1, count=5, nick=None),
     "<b>🎁 Вы больше не в призовой тройке</b>\nВас обошли 5 игроков. Вы теперь на 6-м месте.\nПопыток на сегодня: 6.", "Вернуть место",
     "<b>🎁 You're out of the top three</b>\n5 players passed you. You're now 6th.\nRuns left today: 6.", "Take it back"),
    ("без ника", новость("passed", place=23, was=22, nick=None, score=901, gap=1, remaining=1),
     "<b>🏍 Вас обогнали</b>\nДругой игрок набрал 901 очко и обошёл вас на 1. Вы теперь на 23-м месте.\nПопыток на сегодня: 1.", "Вернуть место",
     "<b>🏍 You've been overtaken</b>\nAnother player scored 901 and beat you by 1. You're now 23rd.\nRuns left today: 1.", "Take it back"),
    ("21 игрок и 11-е место", новость("passed", place=111, was=90, count=21),
     "<b>🏍 Вас обогнали</b>\nВас обошёл 21 игрок. Вы теперь на 111-м месте.\nПопыток на сегодня: 6.", "Вернуть место",
     "<b>🏍 You've been overtaken</b>\n21 players passed you. You're now 111th.\nRuns left today: 6.", "Take it back"),
    ("попытки кончились", новость("spent"),
     "<b>🏁 Попытки на сегодня закончились</b>\nНовые 10 будут в 00:00 по Дубаю. Не хотите ждать? Пригласите друга: он откроет приложение, "
     "а вы получите +5 попыток. И так за каждого друга.", "Пригласить друга",
     "<b>🏁 No runs left today</b>\n10 new ones at midnight, Dubai time. Can't wait? Invite a friend: once they open the app, "
     "you get +5 runs. Same for every friend.", "Invite a friend"),
    ("попытки кончились 31 декабря", новость("spent", last=True),
     "<b>🏁 Попытки на сегодня закончились</b>\nТурнир закрывается сегодня в 12:00. Пригласите друга: он откроет приложение, "
     "а вы получите +5 попыток. И так за каждого друга.", "Пригласить друга",
     "<b>🏁 No runs left today</b>\nThe cup closes today at 12:00. Invite a friend: once they open the app, "
     "you get +5 runs. Same for every friend.", "Invite a friend"),
    ("друг открыл приложение", новость("friends"),
     "<b>🎉 +5 попыток</b>\nДруг открыл AMBAR по вашему приглашению. Теперь у вас 11 попыток.", "В турнир",
     "<b>🎉 +5 runs</b>\nYour friend opened AMBAR with your invite. You now have 11 runs.", "Play"),
    ("два друга сразу", новость("friends", added=10, remaining=21),
     "<b>🎉 +10 попыток</b>\nДрузья открыли AMBAR по вашему приглашению. Теперь у вас 21 попытка.", "В турнир",
     "<b>🎉 +10 runs</b>\nYour friends opened AMBAR with your invite. You now have 21 runs.", "Play"),
]


async def друзья(app):
    """С. Приглашённый друг → +5 попыток у моста; новости турнира → сообщения клиентам в бот."""
    if not ТИХО[0]: print("── С. Друзья: +5 попыток и сообщения в бот ──")
    api_server._rl_hits.clear()
    открыл = lambda uid: клиент(api_server.handle_me, uid)          # так приложение начинает каждый запуск
    async def отметки(uid):
        u = await db.get_user(uid) or {}
        return u.get("referred_by"), bool(u.get("referred_new")), bool(u.get("ref_opened_at"))
    async def мост(*кто, у=None):
        st, r = await внутр(у or app, "orders", {"accounts": [str(u) for u in кто], "tournamentId": КУБОК})
        return st, {int(p["account"]): (len(p["orders"]), p.get("bonus", "нет")) for p in (r or {}).get("players", [])}
    зовёт, другой = 601, 607
    await человек(зовёт); await человек(другой); await человек(603)  # 603 — давний клиент
    for uid, ссылка in ((602, "ref_601"), (603, "ref_601"), (604, None), (605, "op_5"), (зовёт, "ref_601")):
        await старт(uid, ссылка)
    eq("С1 /start: новый в боте человек по ссылке клиента — друг; давний клиент по той же ссылке — нет, "
       "как и пришедший сам, по ссылке оператора или по своей же",
       [(await отметки(u))[:2] for u in (602, 603, 604, 605, зовёт)],
       [(601, True), (601, False), (None, False), (None, False), (None, False)])
    await старт(602, "ref_607"); await старт(604, "ref_601")
    eq("С2 второй /start по чужой ссылке пригласившего не меняет, а пришедшего сам другом не делает",
       [(await отметки(u))[:2] for u in (602, 604)], [(601, True), (601, False)])
    до = await мост(зовёт, другой)
    for uid in (602, 603, 604, 605):
        await открыл(uid)
    eq("С3 друг открыл приложение — мост отдаёт турниру +5 пригласившему; в боте, но не открывал, — ещё нет; остальным ноль",
       (до, await мост(зовёт, другой), [(await отметки(u))[2] for u in (602, 603, 604, 605)]),
       ((200, {601: (0, 0), 607: (0, 0)}), (200, {601: (0, 5), 607: (0, 0)}), [True, False, False, False]))
    когда = (await db.get_user(602)).get("ref_opened_at")
    часы_на(ЧАСЫ.time() + 3600); await открыл(602)
    ещё = await db.friend_opened(602)
    часы_на(В_ТУРНИРЕ)
    eq("С4 второй запуск того же друга попыток не прибавляет", (ещё, (await db.get_user(602)).get("ref_opened_at") == когда, await мост(зовёт)),
       (False, True, (200, {601: (0, 5)})))
    await старт(606, "ref_601"); await db.ban_user(606, "тест", 1); await открыл(606)
    без_бана = await мост(зовёт)
    await старт(608, "ref_601"); await открыл(608)
    eq("С5 заблокированный не считается; второй друг — ещё +5", (без_бана, await мост(зовёт)),
       ((200, {601: (0, 5)}), (200, {601: (0, 10)})))
    await старт(609, "ref_601")
    настоящая = db.friend_opened
    async def _сбой(*a, **k): raise RuntimeError("тест")
    db.friend_opened = _сбой
    try:
        r = await открыл(609)
    except RuntimeError:
        r = {"banned": "ответа нет"}
    finally:
        db.friend_opened = настоящая
    eq("С6 сбой записи запуска ответа приложению не роняет", (r.get("banned"), "game" in r), (False, True))
    _, r = await заказ(зовёт, [строка(ТОВАР, ШТУК)]); await принять(r.get("order_id"))
    счёт = db.friends_opened
    db.friends_opened = _сбой
    try:
        сбой = await мост(зовёт, другой)
    finally:
        db.friends_opened = счёт
    пакетный = api_server.web.Application()
    dr_ambar_auth.install_dr_routes(пакетный, _проверка, api_server.INIT_DATA_MAX_AGE, allow=api_server._dr_allowed)
    eq("С7 друзей не посчитали — допуск отдан без них (турнир оставит прежнее число), нулём не подменён; "
       "мост как в пакете о друзьях не говорит и новостей не берёт",
       (сбой, await мост(зовёт, у=пакетный), (await внутр(пакетный, "notices", {"items": [новость("spent")]}))[0]),
       ((200, {601: (1, "нет"), 607: (0, "нет")}), (200, {601: (1, "нет")}), None))

    # ── сообщения ──
    УШЛО, ответ, стоп = [], {"ok": True}, []
    async def телеграм(метод, тело):
        УШЛО.append((метод, тело))
        x = ответ if not callable(ответ) else ответ(тело)
        if isinstance(x, BaseException):
            raise x
        return x
    async def послать(*items, как={"ok": True}):
        """Новости мосту так, как их шлёт сервер турнира. (код, ответ, что ушло в Telegram)."""
        nonlocal ответ
        ответ = как; УШЛО.clear()
        st, r = await внутр(app, "notices", {"items": list(items)})
        return st, (r or {}).get("done"), [т["chat_id"] for _, т in УШЛО]
    async def сказано(uid):
        return ((await db.get_user(uid) or {}).get("dr_told") or {})
    прежний, ТЕЛЕГРАМ[0] = ТЕЛЕГРАМ[0], телеграм
    try:
        await человек(641, language_code="ru"); await человек(642, language_code="en"); await человек(643)
        def ссылка_другу(uid, язык):
            return "https://t.me/share/url?" + urlencode({"url": f"https://t.me/AmBarDelivery_bot?start=ref_{uid}", "text": ПОЗВАТЬ[язык]}).replace("+", "%20")
        for i, (имя, что, ru, кн_ru, en, кн_en) in enumerate(ТЕКСТЫ):
            вышло = []
            for uid, язык in ((641, "ru"), (642, "en")):
                st, done, _ = await послать({**что, "account": str(uid), "key": f"{что['kind']}:{100 + i}"})
                т = УШЛО[0][1] if len(УШЛО) == 1 else {}
                кн = ((т.get("reply_markup") or {}).get("inline_keyboard") or [[{}]])[0][0]
                вышло.append((st, done, т.get("chat_id"), т.get("parse_mode"), т.get("text"), кн.get("text"), кн.get("url")))
            зовём = кн_ru == "Пригласить друга"
            eq(f"С8.{i + 1} текст и кнопка — {имя}", вышло,
               [(200, [True], 641, "HTML", ru, кн_ru, ссылка_другу(641, "ru") if зовём else ССЫЛКА_В_ТУРНИР),
                (200, [True], 642, "HTML", en, кн_en, ссылка_другу(642, "en") if зовём else ССЫЛКА_В_ТУРНИР)])
        await послать(новость("passed", 643, nick="<b>A&B</b>"))
        eq("С9 язык телефона неизвестен — по-английски, как рассылка; знаки разметки в нике текст не ломают",
           [т["text"].split("\n")[1] for _, т in УШЛО], ["&lt;b&gt;A&amp;B&lt;/b&gt; scored 1,240 and beat you by 85. You're now 5th."])
        раз, два = await послать(новость("spent", key="spent:7")), await послать(новость("spent", key="spent:7"))
        три = await послать(новость("spent", key="spent:8")), await послать(новость("friends", key="friends:8"))
        eq("С10 одна новость — одно сообщение: повтор того же ключа принят, но второй раз не ушёл; новая и другого вида — ушли",
           (раз, два, *три), ((200, [True], [641]), (200, [True], []), (200, [True], [641]), (200, [True], [641])))
        нет_бота = {"ok": False, "error_code": 403, "description": "Forbidden: bot was blocked by the user"}
        нет_чата = {"ok": False, "error_code": 400, "description": "Bad Request: chat not found"}
        await человек(644); await db.ban_user(644, "тест", 1)
        eq("С11 остановил бота, чата нет, заблокирован у нас, в боте не был — писать некому: больше не присылать",
           (await послать(новость("spent", key="spent:20"), как=нет_бота), await послать(новость("spent", key="spent:21"), как=нет_чата),
            await послать(новость("spent", 644)), await послать(новость("spent", 699)), bool(await db.get_user(699))),
           ((200, [True], [641]), (200, [True], [641]), (200, [True], []), (200, [True], []), False))
        много = {"ok": False, "error_code": 429, "description": "Too Many Requests: retry after 5"}
        for имя, сбой in (("просит подождать", много), ("внутренняя ошибка", {"ok": False, "error_code": 502, "description": "Bad Gateway"}),
                          ("нет связи", aiohttp.ClientConnectorError(SimpleNamespace(host="x", port=1, ssl=None, is_ssl=False), OSError("тест")))):
            ключ_ = f"spent:{30 + len(стоп)}"; стоп.append(имя)
            не_ушло = await послать(новость("spent", key=ключ_), новость("spent", 642, key=ключ_), как=сбой)
            осталось = [(await сказано(u)).get("spent") for u in (641, 642)]
            снова = await послать(новость("spent", key=ключ_), новость("spent", 642, key=ключ_))
            eq(f"С12 Telegram: {имя} — сообщение не ушло, остальных в этот раз не трогаем; в следующий раз ушли оба",
               (не_ушло, ключ_ in осталось, снова), ((200, [False, False], [641]), False, (200, [True, True], [641, 642])))
        for имя, сбой in (("ответа не дождались", asyncio.TimeoutError()), ("связь оборвалась после отправки", aiohttp.ServerDisconnectedError()),
                          ("ответ не разобрать", ValueError("тест")), ("ответ — не то", ["нет"])):
            ключ_ = f"spent:{40 + len(стоп)}"; стоп.append(имя)
            eq(f"С13 {имя} — сообщение могло дойти, второго не шлём",
               (await послать(новость("spent", key=ключ_), как=сбой), await послать(новость("spent", key=ключ_))),
               ((200, [True], [641]), (200, [True], [])))
        class _Ход:                                                 # каждое сообщение занимает семь секунд
            t = 0.0
            time = staticmethod(ЧАСЫ.time)
            monotonic = staticmethod(lambda: _Ход.t)
        def долго(тело): _Ход.t += 7; return {"ok": True}
        for u in range(651, 656): await человек(u)
        пять = [новость("spent", u) for u in range(651, 656)]
        dr_notices.time = _Ход
        try:
            первый = await послать(*пять, как=долго); _Ход.t = 0.0
            второй = await послать(*пять, как=долго)
        finally:
            dr_notices.time = ЧАСЫ
        eq("С14 Telegram медленный: за раз — сколько успели за 18 секунд, остальные — следующим разом и без повторов",
           (первый, второй), ((200, [True] * 3 + [False] * 2, [651, 652, 653]), (200, [True] * 5, [654, 655])))
        тихо = []
        for час in ("2026-12-27T00:59", "2026-12-27T01:00", "2026-12-27T09:59", "2026-12-27T10:00"):
            часы_на(datetime.fromisoformat(час + ":00+04:00").timestamp())
            await послать(новость("friends", key=f"friends:{int(ЧАСЫ.time())}"))
            тихо += [т["disable_notification"] for _, т in УШЛО]
        часы_на(В_ТУРНИРЕ)
        eq("С15 с 01:00 до 10:00 по Дубаю — без звука", тихо, [False, True, True, False])
        ок = новость("passed")
        кривые = [{**ок, "account": 641}, {**ок, "account": "0641"}, {**ок, "account": "641 "}, {**ок, "kind": "sale"}, {**ок, "key": "x"},
                  {**ок, "place": 0}, {**ок, "place": "5"}, {**ок, "score": True}, {**ок, "gap": -1}, {**ок, "nick": ""}, {**ок, "nick": "я" * 65},
                  {**ок, "nick": 5}, {**ок, "last": 1}, {k: v for k, v in ок.items() if k != "was"}, {**новость("friends"), "added": 0}, "нет"]
        УШЛО.clear()
        eq("С16 кривая новость — 400, и из всей пачки не уходит ничего",
           ([(await внутр(app, "notices", {"items": [новость("spent", key="spent:90"), x]}))[0] for x in кривые],
            [(await внутр(app, "notices", x))[0] for x in ({}, {"items": []}, {"items": "нет"}, {"items": [ок], "text": "x"},
                                                          {"items": [новость("spent", key=f"spent:{i}") for i in range(51)]}, [ок])], УШЛО),
           ([400] * len(кривые), [400] * 6, []))
        eq("С17 без ключа, с чужим и с двумя — 403, никому не ушло",
           ([(await внутр(app, "notices", {"items": [ок]}, шапка=ш))[0] for ш in ([], ["Bearer " + "0" * 48], [f"Bearer {СЕКРЕТ}"] * 2)], УШЛО),
           ([403] * 3, []))
        база, db._db = db._db, None
        try:
            без_базы = await послать(новость("spent", key="spent:91"))
        finally:
            db._db = база
        eq("С18 база не отвечает — 503: турнир пришлёт новость снова", (без_базы, await послать(новость("spent", key="spent:91"))),
           ((503, None, []), (200, [True], [641])))
    finally:
        ТЕЛЕГРАМ[0] = прежний
        часы_на(В_ТУРНИРЕ)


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
    eq("Г5 с секретом и датой: четыре закрытые ручки", (сбой, закрытые(app) if app else None),
       ("", ["/internal/dr/cart-prize", "/internal/dr/notices", "/internal/dr/orders", "/internal/dr/session"]))
    if app is None:
        app = api_server.web.Application()
    await открыть(511)                                              # сессию мост даёт только тому, кому открыта «Игра» (раздел Л)
    вход = {"initData": подпись(511)}
    eq("Г6 без Bearer, с чужим и с двумя — 403",
       [(await внутр(app, "session", вход, шапка=ш))[0] for ш in ([], ["Bearer " + "0" * 48], [f"Bearer {СЕКРЕТ}"] * 2)], [403] * 3)
    eq("Г7 session: аккаунт по подписи Telegram", await внутр(app, "session", вход), (200, {"account": "511"}))
    eq("Г8 session: просроченная подпись, лишнее поле, не JSON",
       [(await внутр(app, "session", {"initData": подпись(511, api_server.INIT_DATA_MAX_AGE + 600)}))[0],
        (await внутр(app, "session", {**вход, "account": "1"}))[0],
        (await внутр(app, "session", вход, тип="text/plain"))[0]], [401, 401, 400])
    await открыть(514); await db.ban_user(514, "тест", 1)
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

    if not ТИХО[0]: print("── Л. Отбор: турнир — только тем, кому открыта «Игра» ──")
    app, _ = собрать()
    if app is None:
        app = api_server.web.Application()
    await открыть(552); await человек(553)                           # 552 — с «Эмуляцией», 553 — обычный клиент, 554 — в базе его нет
    async def игра(uid):
        return (await клиент(api_server.handle_me, uid)).get("game")
    async def сессия(uid):
        return await внутр(app, "session", {"initData": подпись(uid)})
    eq("Л1 /api/me → game: аккаунт владельца из списка и аккаунт с «Эмуляцией» — да; обычный клиент и новый — нет",
       [await игра(u) for u in (1, 552, 553, 554)], [True, True, False, False])
    eq("Л2 мост турнира даёт сессию тем же двоим",
       [await сессия(u) for u in (1, 552)], [(200, {"account": "1"}), (200, {"account": "552"})])
    eq("Л3 обычному клиенту и новому аккаунту мост отказывает — 401", [(await сессия(u))[0] for u in (553, 554)], [401, 401])
    await человек(552, crypto_emu_allowed=False)
    eq("Л4 «Эмуляцию» сняли — ни игры, ни сессии", (await игра(552), (await сессия(552))[0]), (False, 401))
    всем = api_server._GAME_ALL
    api_server._GAME_ALL = True                                     # AMBAR_GAME_IDS=* — открыть всем
    try:
        eq("Л5 открыто всем (AMBAR_GAME_IDS=*): обычный клиент видит игру и получает сессию",
           (await игра(553), (await сессия(553))[0]), (True, 200))
    finally:
        api_server._GAME_ALL = всем
    eq("Л6 вернули список — обычному клиенту снова отказ", (await игра(553), (await сессия(553))[0]), (False, 401))

    if not ТИХО[0]: print("── П. Репетиция: аккаунтам отбора тест-заказ и «Эмуляция» дают допуск ──")
    api_server._rl_hits.clear()
    app, _ = собрать()
    if app is None:
        app = api_server.web.Application()
    СУММА = ЦЕНА * ШТУК * 100
    на_порог = [строка(ТОВАР, ШТУК)]
    принят, доставлен = [("accepted", СУММА, False, 0)], [("delivered", СУММА, False, 0)]
    тестеры = (581, 582, 583, 584)                                  # как аккаунты владельца: флажок «Тестовый заказ» и место в списке «Игры»
    api_server._TEST_ORDER_IDS.update(тестеры); api_server._GAME_IDS.update(тестеры)
    async def в_счёт(*кто, мост=None):
        """Что мост отдаёт серверу турнира: по каждому аккаунту — (статус, сумма товаров, оплачен, оплачено)."""
        st, r = await внутр(мост or app, "orders", {"accounts": [str(a) for a in кто], "tournamentId": КУБОК})
        if st != 200:
            return st
        return {int(p["account"]): [(x["status"], x["amountFils"], x["paid"], x["paidFils"]) for x in p["orders"]]
                for p in r.get("players", [])}
    async def ждущие(uid):
        try:
            a = await клиент(api_server.handle_active_order, uid)
        except Exception as e:                                      # noqa: BLE001 — упавшая ручка — провал пункта, а не теста
            return "упало: " + type(e).__name__
        return [(x.get("status"), x.get("dr_pending")) for x in a.get("orders", [])]
    async def пометить(oid, **поля):
        await db._db.orders.update_one({"order_id": oid}, {"$set": поля})
    async def снять(oid, поле):
        await db._db.orders.update_one({"order_id": oid}, {"$unset": {поле: ""}})
    try:
        st, r = await заказ(581, на_порог, test=True); т1 = r.get("order_id")
        o = await db.get_order(т1) or {}
        eq("П1 тест-заказ аккаунта из списка на порог: записан с меткой теста и снимком суммы; ждёт — dr_pending есть, допуска ещё нет",
           (st, r.get("test"), o.get("test"), o.get("dr_goods_fils"), await ждущие(581), await в_счёт(581)),
           (200, True, True, СУММА, [("pending", True)], {581: []}))
        await принять(т1)
        eq("П2 магазин принял тест-заказ — он в счёт, допуск есть; dr_pending снят",
           (await в_счёт(581), await ждущие(581)), ({581: принят}, [("approved", False)]))
        await открыть(586)
        st, r = await заказ(586, на_порог, payment_method="crypto_emu"); э1 = r.get("order_id")
        o = await db.get_order(э1) or {}
        до = (await ждущие(586), await в_счёт(586))
        await принять(э1)
        eq("П3 заказ по «Эмуляции» у аккаунта с «Эмуляцией»: ждёт — dr_pending есть, принят — в счёт",
           (st, o.get("crypto_emu"), o.get("payment_method"), o.get("dr_goods_fils"), до, await в_счёт(586)),
           (200, True, "crypto", СУММА, ([("pending", True)], {586: []}), {586: принят}))
        await db.update_order(т1, status="delivered", delivered_at=iso(), settle={"taken": ЦЕНА * ШТУК})
        await открыть(587)
        st, r = await заказ(587, на_порог); н1 = r.get("order_id")     # тот же отбор, но заказ настоящий
        await принять(н1)
        await db.update_order(н1, status="delivered", delivered_at=iso(), settle={"taken": ЦЕНА * ШТУК})
        настоящий = [("delivered", СУММА, True, СУММА)]
        приз = [await dr_ambar_auth.has_fulfilled_order(str(u), dr_ambar_auth.MIN_FILS, мс()) for u in (581, 587)]
        eq("П4 доставленный и рассчитанный тест-заказ: допуск есть, оплаченным не считается, права на приз нет; настоящий заказ того же отбора — оплачен и право даёт",
           (await в_счёт(581, 587), приз), ({581: доставлен, 587: настоящий}, [False, True]))
        st, r = await заказ(582, [строка(ТОВАР, 1)], test=True)
        await принять(r.get("order_id"))
        eq("П5 тест-заказ меньше порога допуска не даёт", await в_счёт(582),
           {582: [("accepted", ЦЕНА * 100, False, 0)] if ЦЕНА >= ПОРОГ else []})
        st, r = await заказ(583, на_порог, test=True); т3 = r.get("order_id")
        await принять(т3)
        цел, было, мимо = await db._db.orders.find_one({"order_id": т3}), await в_счёт(583), []
        for поля in ({"crypto_test": True}, {"dr_crypto_test": True}, {"payment_method": "free"}, {"payment_method": "debt"},
                     {"cancelled_at": iso()}, {"cancelled": True}, {"status": "cancelled"}):
            await пометить(т3, **поля)
            мимо.append(await в_счёт(583))
            await db._db.orders.replace_one({"order_id": т3}, цел)
        eq("П6 и на репетиции не в счёт: пробная оплата криптой (обе метки), «без оплаты», «в долг», отменённый (три вида); тот же заказ без пометок — в счёт",
           (было, мимо, await в_счёт(583)), ({583: принят}, [{583: []}] * 7, {583: принят}))
        await человек(588)                                           # обычный клиент: ни списка, ни «Эмуляции»
        st, r = await заказ(588, на_порог, test=True); ч1 = r.get("order_id")
        o = await db.get_order(ч1) or {}
        await пометить(ч1, test=True)
        ждёт_чужой = await ждущие(588)
        await принять(ч1)
        с_тестом = await в_счёт(581, 588)
        await снять(ч1, "test"); await пометить(ч1, crypto_emu=True)
        с_эмуляцией = await в_счёт(581, 588)
        await снять(ч1, "crypto_emu")
        eq("П7 чужим репетиции нет: флажок теста у обычного клиента сервер не слушает, а его заказ с меткой теста или «Эмуляции» не в счёт — и в одном запросе с аккаунтом из отбора; без меток — в счёт",
           (r.get("test"), bool(o.get("test")), ждёт_чужой, с_тестом, с_эмуляцией, await в_счёт(581, 588)),
           (False, False, [("pending", False)], {581: доставлен, 588: []}, {581: доставлен, 588: []}, {581: доставлен, 588: принят}))
        await человек(586, crypto_emu_allowed=False)
        сняли = await в_счёт(586)
        await человек(586, crypto_emu_allowed=True)
        eq("П8 «Эмуляцию» сняли — её заказ больше не в счёт; вернули — снова в счёт",
           (сняли, await в_счёт(586)), ({586: []}, {586: принят}))
        await заказ(584, на_порог, test=True)                        # ждущий тест-заказ ещё одного аккаунта из списка
        до, всем = await ждущие(584), api_server._GAME_ALL
        api_server._GAME_ALL = True                                 # AMBAR_GAME_IDS=* — турнир открыт всем
        try:
            открыто = (await ждущие(584), await в_счёт(581, 586, 587))
        finally:
            api_server._GAME_ALL = всем
        eq("П9 турнир открыли всем — репетиция кончилась: тест-заказ и «Эмуляция» не в счёт и не «ждут», настоящий заказ в счёт; вернули отбор — всё как было",
           (до, открыто, await ждущие(584), await в_счёт(581, 586)),
           ([("pending", True)], ([("pending", False)], {581: [], 586: [], 587: настоящий}), [("pending", True)], {581: доставлен, 586: принят}))
        пакетный = api_server.web.Application()                     # мост, как его ставит пакет: про репетицию магазин ему не сказал
        dr_ambar_auth.install_dr_routes(пакетный, _проверка, api_server.INIT_DATA_MAX_AGE, allow=api_server._dr_allowed)
        eq("П10 мост без репетиции (как в пакете) тест-заказ и «Эмуляцию» не считает",
           await в_счёт(581, 586, 587, мост=пакетный), {581: [], 586: [], 587: настоящий})
        await человек(589); await заказ(589, на_порог)                # обычный клиент с обычным ждущим заказом
        спросили, отбор = [], api_server._dr_rehearsal
        async def _счёт(uid):
            спросили.append(uid); return await отбор(uid)
        api_server._dr_rehearsal = _счёт
        try:
            обычный, свой = await ждущие(589), await ждущие(584)
        finally:
            api_server._dr_rehearsal = отбор
        eq("П11 отбор ради dr_pending читается только при ждущем тест-заказе или «Эмуляции»: обычному клиенту лишнего чтения базы нет",
           (обычный, свой, спросили), ([("pending", True)], [("pending", True)], [584]))
        async def _сбой(uid):
            raise RuntimeError("база недоступна")
        api_server._dr_rehearsal = _сбой
        try:
            при_сбое = await ждущие(584)
        finally:
            api_server._dr_rehearsal = отбор
        eq("П12 отбор не прочитался — ответ о заказах цел, dr_pending просто нет", при_сбое, [("pending", False)])
        # Путь владельца целиком: ждущий тест-заказ принимает панель оператора в тест-режиме — настоящая ручка
        # со своим входом (require_operator) и воротами смены (needs_open), а не прямая запись в базу.
        т4 = (await db._db.orders.find_one({"customer_id": 584, "status": "pending", "test": True}) or {}).get("order_id")
        н9 = (await db._db.orders.find_one({"customer_id": 589, "status": "pending"}) or {}).get("order_id")
        вход = op._validate_operator_init_data
        op._validate_operator_init_data = lambda s: {"id": 1, "first_name": "Т"}     # клиент 1 этого теста — владелец: тест-оператор
        async def панель(oid):
            req = make_mocked_request("POST", "/x", headers={"Authorization": "tma x"}, match_info={"oid": oid})
            req._read_bytes = json.dumps({"as": config.TEST_PERSON, "driver": config.TEST_DRIVER_NAME, "eta": 30}).encode()
            try:
                r = await op.handle_accept(req)
            except Exception as e:                                  # noqa: BLE001 — упавшая ручка — провал пункта, а не теста
                return "упало: " + type(e).__name__, None
            return r.status, json.loads(r.text).get("error")
        try:
            чужой, свой = await панель(н9), await панель(т4)
        finally:
            op._validate_operator_init_data = вход
        o = await db.get_order(т4) or {}
        eq("П13 путь владельца: тест-оператор в тест-режиме настоящий заказ принять не может, а тест-заказ принимает ручкой панели — "
           "тест-водителю, с временем приёма; мост отдаёт допуск, «ждёт» снято",
           (чужой, свой, o.get("status"), o.get("driver"), bool(o.get("confirmed_at")), o.get("accepted_via"),
            await в_счёт(584), await ждущие(584)),
           ((403, "test_mismatch"), (200, None), "approved", config.TEST_DRIVER_NAME, True, "pos", {584: принят}, [("approved", False)]))
    finally:
        api_server._TEST_ORDER_IDS.difference_update(тестеры); api_server._GAME_IDS.difference_update(тестеры)

    if not ТИХО[0]: print("── Р. Допуск без заказа: аккаунты владельца ──")
    api_server._rl_hits.clear()
    хозяин, гость = 591, 592                                         # 591 — как аккаунт владельца, 592 — обычный клиент; заказов нет у обоих
    await человек(хозяин); await человек(гость)
    допуск = ("accepted", dr_ambar_auth.MIN_FILS, False, 0)
    async def с_какого(uid):
        """Время допуска (мс), как его видит сервер турнира."""
        _, r = await внутр(app, "orders", {"accounts": [str(uid)], "tournamentId": КУБОК})
        return [x["acceptedAt"] for x in ((r or {}).get("players") or [{}])[0].get("orders", [])]
    async def право_на_приз(uid):
        return await dr_ambar_auth.has_fulfilled_order(str(uid), dr_ambar_auth.MIN_FILS, мс())
    eq("Р1 списка в .env нет — допуск без заказа у тест-заказчиков, то есть у аккаунтов владельца", api_server._DR_FREE_IDS, {1})
    до, всем = await в_счёт(хозяин, гость), api_server._GAME_ALL
    api_server._DR_FREE_IDS.add(хозяин)
    try:
        под_отбором = await в_счёт(хозяин, гость)
        api_server._GAME_ALL = True                                 # AMBAR_GAME_IDS=* — турнир открыт всем, как на сервере
        eq("Р2 заказов нет: аккаунту из списка мост отдаёт допуск — и под отбором, и когда турнир открыт всем; "
           "обычному клиенту в том же запросе — ничего",
           (до, под_отбором, await в_счёт(хозяин, гость)),
           ({хозяин: [], гость: []}, {хозяин: [допуск], гость: []}, {хозяин: [допуск], гость: []}))
        начало, сейчас = dr_ambar_auth._ms(os.environ["DR_ORDERS_FROM"]), await с_какого(хозяин)
        часы_на(В_ТУРНИРЕ + 3600)
        через_час = await с_какого(хозяин)
        часы_на(В_ТУРНИРЕ)
        eq("Р3 допуск — с начала турнира и на месте стоит: через час то же время, заезды не пересчитываются",
           (сейчас, через_час), ([начало], [начало]))
        eq("Р4 права на приз допуск без заказа не даёт", await право_на_приз(хозяин), False)
        пакетный = api_server.web.Application()                     # мост, как его ставит пакет: про допуск без заказа магазин ему не сказал
        dr_ambar_auth.install_dr_routes(пакетный, _проверка, api_server.INIT_DATA_MAX_AGE, allow=api_server._dr_allowed)
        eq("Р5 мост без этого списка (как в пакете) без заказа не пускает никого", await в_счёт(хозяин, гость, мост=пакетный),
           {хозяин: [], гость: []})
        st, r = await заказ(хозяин, на_порог); х1 = r.get("order_id")
        await принять(х1)
        await db.update_order(х1, status="delivered", delivered_at=iso(), settle={"taken": ЦЕНА * ШТУК})
        свой = ("delivered", СУММА, True, СУММА)
        eq("Р6 настоящий заказ того же аккаунта считается как у всех: оплачен и доставлен — право на приз есть",
           (st, await в_счёт(хозяин), await право_на_приз(хозяин)), (200, {хозяин: [свой, допуск]}, True))
        api_server._DR_FREE_IDS.discard(хозяин)
        eq("Р7 убрали из списка — допуска без заказа нет, настоящий заказ остался", await в_счёт(хозяин), {хозяин: [свой]})
    finally:
        api_server._GAME_ALL = всем
        api_server._DR_FREE_IDS.discard(хозяин)
        часы_на(В_ТУРНИРЕ)

    await друзья(app)

    if not ТИХО[0]: print("── М. Одна попытка — один заказ ──")
    api_server._rl_hits.clear(); api_server._order_try_locks.clear()
    ключ = lambda: secrets.token_hex(16)                             # так его делает страница: 32 знака
    товар = [строка(ТОВАР, 1)]
    async def всего(uid):
        return await db._db.orders.count_documents({"customer_id": uid})
    async def с_ключом(uid):
        return [o.get("client_req") async for o in db._db.orders.find({"customer_id": uid})]
    к1 = ключ()
    st1, r1 = await заказ(561, товар, client_req=к1)
    писем, записей = len(SENT), len(ЗАПИСИ)
    st2, r2 = await заказ(561, товар, client_req=к1)
    eq("М1 повтор с тем же ключом: отдан тот же заказ, второго нет, операторам второй раз не писали",
       (st1, r1.get("ok"), r1.get("repeat"), st2, r2.get("ok"), r2.get("order_id") == r1.get("order_id"), r2.get("repeat"),
        await всего(561), len(SENT) - писем, len(ЗАПИСИ) - записей), (200, True, None, 200, True, True, True, 1, 0, 0))
    eq("М2 ключ попытки записан на заказе; клиенту в истории он не отдаётся",
       (await с_ключом(561), ["client_req" in x for x in (await клиент(api_server.handle_orders, 561)).get("orders", [])]),
       ([к1], [False]))
    st3, r3 = await заказ(561, товар, client_req=ключ())
    eq("М3 другой ключ — другой заказ", (st3, r3.get("repeat"), r3.get("order_id") != r1.get("order_id"), await всего(561)),
       (200, None, True, 2))
    a = await заказ(562, товар); b = await заказ(562, товар)
    eq("М4 без ключа — как раньше: два запроса, два заказа, ключа на заказах нет",
       (a[0], b[0], a[1].get("order_id") != b[1].get("order_id"), a[1].get("repeat"), b[1].get("repeat"), await с_ключом(562)),
       (200, 200, True, None, None, [None, None]))
    for плохой in ("короткий", "короткий", "с пробелом и длинный", "я" * 20, 12345678901234567890, "a" * 65):
        await заказ(563, товар, client_req=плохой)
    eq("М5 ключ не той формы ключом не считается: каждый запрос — заказ, на заказе его нет",
       (await всего(563), set(await с_ключом(563))), (6, {None}))
    st, r = await заказ(564, товар, client_req=к1)
    eq("М6 тот же ключ у другого клиента — его собственный заказ",
       (st, r.get("repeat"), r.get("order_id") != r1.get("order_id"), await всего(564), await всего(561)), (200, None, True, 1, 2))
    await человек(565)
    к2, бан = ключ(), db.is_banned
    async def _медленно(uid):                                       # настоящая пауза между «такой попытки ещё не было» и записью заказа
        await asyncio.sleep(0.03)
        return False
    db.is_banned = _медленно
    try:
        пара = await asyncio.gather(заказ(565, товар, client_req=к2), заказ(565, товар, client_req=к2))
    finally:
        db.is_banned = бан
    eq("М7 два одновременных запроса с одним ключом: заказ один, второй запрос получил его же",
       (sorted(x[0] for x in пара), len({x[1].get("order_id") for x in пара}), sorted(str(x[1].get("repeat")) for x in пара),
        await всего(565)), ([200, 200], 1, ["None", "True"], 1))
    к3 = ключ()
    _, x1 = await заказ(566, товар, client_req=к3)
    await db.update_order(x1.get("order_id"), status="cancelled")
    _, x2 = await заказ(566, товар, client_req=к3)
    _, x3 = await заказ(566, товар, client_req=к3)
    eq("М8 заказ отменён — тот же ключ оформляет новый; дальше повтор отдаёт уже новый",
       (x2.get("repeat"), x2.get("order_id") != x1.get("order_id"), x3.get("repeat"), x3.get("order_id") == x2.get("order_id"),
        await всего(566)), (None, True, True, True, 2))
    к4 = ключ()
    _, y1 = await заказ(567, товар, client_req=к4)
    часы_на(ЧАСЫ.time() + 29 * 60)
    _, y2 = await заказ(567, товар, client_req=к4)
    часы_на(ЧАСЫ.time() + 2 * 60)
    _, y3 = await заказ(567, товар, client_req=к4)
    часы_на(В_ТУРНИРЕ)
    eq("М9 через 29 минут повтор ещё узнаётся, через 31 — это новый заказ",
       (y2.get("repeat"), y2.get("order_id") == y1.get("order_id"), y3.get("repeat"), y3.get("order_id") != y1.get("order_id"),
        await всего(567)), (True, True, None, True, 2))
    await человек(568, verified=False, orders_total=0)
    к5 = ключ()
    _, z1 = await заказ(568, товар, client_req=к5)
    _, z2 = await заказ(568, товар, client_req=к5)
    eq("М10 повтор несёт признак первого ответа «нужна проверка клиента»",
       (z1.get("needs_verification"), z2.get("needs_verification"), z2.get("repeat"), await всего(568)), (True, True, True, 1))
    к6 = ключ()
    _, t1 = await заказ(1, товар, client_req=к6, test=True)
    _, t2 = await заказ(1, товар, client_req=к6, test=True)
    eq("М11 повтор тест-заказа остаётся тест-заказом",
       (t1.get("test"), t2.get("test"), t2.get("repeat"), t2.get("order_id") == t1.get("order_id")), (True, True, True, True))
    await человек(569, phone_verified="")
    к7 = ключ()
    отказ = await заказ(569, товар, client_req=к7)
    await человек(569, phone_verified="971500000569")
    st, r = await заказ(569, товар, client_req=к7)
    eq("М12 отказ ключа не занимает: после отказа тот же ключ оформляет заказ",
       (отказ[0], отказ[1].get("error"), st, r.get("ok"), r.get("repeat"), await всего(569)),
       (403, "phone_not_verified", 200, True, None, 1))
    eq("М13 замки попыток не копятся", api_server._order_try_locks, {})


# ── страница ──────────────────────────────────────────────────────────────────
JS_ДО = r"""
// Окружение страницы: только то, чего касается placeOrder(). Часы и сеть — в руках сценария.
const ЖУРНАЛ = [], ЗАПРОСЫ = [], ХРАН = new Map(), таймеры = new Map();
let сейчас = 0, ids = 0, АДРЕСА = [], ЖДЁТ_ПРИЗ = false, ЭЛ = {};
const _ПУСК = Date.now(), ЭМУ = [], КРИПТА = [];
Date.now = () => _ПУСК + сейчас;                             // срок ключа попытки идёт по часам сценария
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
  renderSavedCards = шпион('renderSavedCards');
const startCryptoPayment = ctx => { ЖУРНАЛ.push('startCryptoPayment'); КРИПТА.push(ctx.payload); };
const cremuSubmit = ctx => { ЖУРНАЛ.push('cremuSubmit'); ЭМУ.push(ctx.payload); };
const addNotification = (вид, заголовок, текст) => { ЖУРНАЛ.push('notify:' + текст); };
"""

JS_ПОСЛЕ = r"""
function начать(п = {}) {
  ЖУРНАЛ.length = 0; ЗАПРОСЫ.length = 0; таймеры.clear(); сейчас = 0; ЭЛ = {}; ХРАН.clear(); ЖДЁТ_ПРИЗ = false;
  ЭМУ.length = 0; КРИПТА.length = 0; _orderTry = null;
  cart = {p1: 3}; beerPcs = {}; tip = 0; lang = 'ru'; curPg = 'checkout'; orders = []; payMethod = 'cash'; testOrder = false;
  activeAddrIdx = 0; PHONE_VERIFIED = true; FOUNDER = false; OFFER_CODE = ''; ПО_ОФФЕРУ = false; ПРОВЕРЕН = true;
  CRYPTO_ENABLED = CREMU_ENABLED = FREE_ENABLED = DEBT_ENABLED = TRANSFER_ENABLED = false;
  АДРЕСА = [{label: 'Дом', address: 'ул. Тест 1', office_id: 'b4'}];
  el('phone-in').value = '971500000001'; el('place-btn-text').textContent = 'Подтвердить заказ';
  if (п.cart) cart = п.cart; if (п.lang) lang = п.lang; if (п.payMethod) payMethod = п.payMethod;
  for (const k of ['testOrder', 'FOUNDER', 'CRYPTO_ENABLED', 'CREMU_ENABLED', 'TRANSFER_ENABLED']) if (k in п) eval(k + ' = п[k]');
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
    // ── ключ попытки ──
    const ключ = i => (ЗАПРОСЫ[i] ? ЗАПРОСЫ[i].body.client_req : null);
    const оборвать = async i => { ЗАПРОСЫ[i].no(new TypeError('Failed to fetch')); await тик(); await тик(); };
    const ещё = async () => { placeOrder(); await тик(); };
    начать(); await ещё();
    И.ключ = {первый: ключ(0), в_телефоне: (JSON.parse(ХРАН.get('ambar_order_try') || '{}').key || '') === ключ(0)};
    await оборвать(0); await ещё();
    И.ключ.повтор_тот_же = ключ(1) === ключ(0);
    ЗАПРОСЫ[1].ok(ответ(200, {...ОК, repeat: true})); await тик(); await тик();
    И.ключ.после_ответа = {в_телефоне: ХРАН.has('ambar_order_try'), cart: {...cart}, заказы: orders.map(o => o.order_id)};
    cart = {p1: 3}; await ещё();
    И.ключ.следующий_тот_же = ключ(2) === ключ(0); И.ключ.следующий = ключ(2);
    await уборка();
    И.ключ_смена = {};
    for (const [имя, правка] of [['ничего', () => {}], ['корзина', () => { cart = {p1: 4}; }], ['чаевые', () => { tip = 20; }],
        ['адрес', () => { АДРЕСА[0].address = 'ул. Тест 2'; }], ['телефон', () => { el('phone-in').value = '971500000002'; }],
        ['оплата', () => { TRANSFER_ENABLED = true; payMethod = 'transfer'; }]]) {
      начать(); await ещё(); await оборвать(0); правка(); await ещё();
      И.ключ_смена[имя] = ключ(1) === ключ(0);
      await уборка();
    }
    начать(); await ещё(); await оборвать(0);
    время(14 * 60000); await ещё(); await оборвать(1);
    время(60001); await ещё();
    И.ключ_срок = {через14: ключ(1) === ключ(0), через15: ключ(2) === ключ(0)};
    await уборка();
    начать(); await ещё(); await оборвать(0);
    _orderTry = null; await ещё(); await оборвать(1);
    _orderTry = null; ХРАН.delete('ambar_order_try'); await ещё();
    И.ключ_перезапуск = {память_телефона_цела: ключ(1) === ключ(0), стёрта: ключ(2) === ключ(0)};
    await уборка();
    начать(); await ещё(); ЗАПРОСЫ[0].ok(ответ(400, {ok: false, error: 'refused'})); await тик(); await тик(); await ещё();
    И.ключ_отказ = ключ(1) === ключ(0);
    await уборка();
    начать({payMethod: 'cremu', CREMU_ENABLED: true}); await ещё();
    И.ключ_эму = {ключ: ЭМУ[0] ? ЭМУ[0].client_req : null, оплата: ЭМУ[0] ? ЭМУ[0].payment_method : null, запросов: ЗАПРОСЫ.length};
    await уборка();
    начать({payMethod: 'crypto', CRYPTO_ENABLED: true}); await ещё();
    И.ключ_крипта = КРИПТА[0] ? 'client_req' in КРИПТА[0] : null;
    await уборка();
  } catch (e) { И.error = String((e && e.stack) || e).slice(0, 900); }
  console.log(JSON.stringify(И));
  process.exit(0);
})();
"""


JS_ОТБОР = r"""
// Модуль витрины (script#ambar-dr-store-v1) как он есть; подменён только import() — на заглушку.
const тик = () => new Promise(r => setImmediate(r));
async function сцена({да, тёплый = false, плохой_стиль = '', сбой_импорта = false, сбой_витрины = false, пришёл, стена = 'none'}) {
  const ЖУРНАЛ = [], ХРАН = new Map(), ССЫЛКИ = [], ЭЛ = {'verify-wall': {id: 'verify-wall', style: {display: стена}}};
  if (тёплый) ХРАН.set('ambar_dr_on', '1');
  let открыть; const _drGate = new Promise(r => { открыть = r; });
  const localStorage = {getItem: k => (ХРАН.has(k) ? ХРАН.get(k) : null), setItem: (k, v) => { ХРАН.set(k, String(v)); },
    removeItem: k => { ХРАН.delete(k); }};
  const document = {
    createElement: tag => ({tag, dataset: {}, remove() { const i = ССЫЛКИ.indexOf(this); if (i >= 0) ССЫЛКИ.splice(i, 1); }}),
    head: {append(l) { ССЫЛКИ.push(l); ЖУРНАЛ.push('стиль:' + l.href);
      setImmediate(() => (l.href === плохой_стиль ? l.onerror() : l.onload())); }},
    querySelectorAll: sel => (sel === 'link[data-dr]' ? ССЫЛКИ.filter(l => l.dataset.dr) : [])};
  const window = {};
  const el = id => ЭЛ[id] || (ЭЛ[id] = {id, hidden: false});
  const ИМПОРТ = путь => { ЖУРНАЛ.push('импорт:' + путь);
    return сбой_импорта ? Promise.reject(new Error('сеть')) : Promise.resolve({attachStore: shop => {
      if (сбой_витрины) throw new Error('витрина');
      магазин = shop; ЖУРНАЛ.push('витрина:' + Object.keys(shop).sort().join(','));
      return {витрина: true, open() { ЖУРНАЛ.push('турнир открыт'); }}; }}); };
  const checkActiveOrder = () => { ЖУРНАЛ.push('checkActiveOrder'); }, _preloadGameAssets = () => { ЖУРНАЛ.push('старая игра'); };
  const tg = пришёл === undefined ? {} : {initDataUnsafe: {start_param: пришёл}}, haptic = {}, ПОЗВАЛИ = [];
  let магазин = null; const shareInvite = (...a) => { ПОЗВАЛИ.push(a); };
  /*МОДУЛЬ*/
  await тик(); await тик();
  const до = {импортов: ЖУРНАЛ.filter(x => x.startsWith('импорт:')).length, стилей: ССЫЛКИ.length, витрина: !!window.ambarDeliveryRun};
  открыть(да);
  for (let i = 0; i < 10; i++) await тик();
  if (магазин && магазин.invite) магазин.invite();
  return {до, позвали: ПОЗВАЛИ, журнал: ЖУРНАЛ, стили: ССЫЛКИ.map(l => l.href), витрина: !!window.ambarDeliveryRun, метка: ХРАН.get('ambar_dr_on') || '',
          скрыты: Object.values(ЭЛ).filter(e => e.hidden).map(e => e.id).sort()};
}
(async () => {
  const И = {};
  try {
    И.нет = await сцена({да: false});
    И.да = await сцена({да: true});
    И.тёплый_да = await сцена({да: true, тёплый: true});
    И.тёплый_нет = await сцена({да: false, тёплый: true});
    И.плохой_стиль = await сцена({да: true, плохой_стиль: '/delivery-run/store.css'});
    И.сбой_импорта = await сцена({да: true, сбой_импорта: true});
    И.сбой_витрины = await сцена({да: true, сбой_витрины: true});
    И.из_сообщения = await сцена({да: true, пришёл: 'cup'});
    И.из_сообщения_закрыт = await сцена({да: false, пришёл: 'cup'});
    И.из_сообщения_стена = await сцена({да: true, пришёл: 'cup', стена: 'flex'});
    И.домой = await сцена({да: true, пришёл: 'home'});
    И.оффер = await сцена({да: true, пришёл: 'offer_cup'});
  } catch (e) { И.error = String((e && e.stack) || e).slice(0, 900); }
  console.log(JSON.stringify(И));
  process.exit(0);
})();
"""

JS_ВХОД = r"""
// checkBanStatus() страницы как он есть: что он отвечает обещанию «турнир открыт» на каждый ответ /api/me.
const тик = () => new Promise(r => setImmediate(r));
async function сцена({uid = 7, ответ = {}, статус = 200, обрыв = false}) {
  const ЖУРНАЛ = [], ХРАН = new Map(), ЭЛ = {};
  const localStorage = {getItem: k => (ХРАН.has(k) ? ХРАН.get(k) : null), setItem: (k, v) => { ХРАН.set(k, String(v)); },
    removeItem: k => { ХРАН.delete(k); }, get length() { return ХРАН.size; }, key: i => [...ХРАН.keys()][i]};
  const el = id => ЭЛ[id] || (ЭЛ[id] = {id, hidden: false});
  const document = {getElementById: () => null};
  const tg = {initData: 'user=test', initDataUnsafe: uid ? {user: {id: uid, language_code: 'ru'}} : {}};
  const AMBAR_API = '';
  const fetch = async url => { ЖУРНАЛ.push('запрос:' + url.split('?')[0]);
    if (обрыв) throw new TypeError('Failed to fetch');
    return {ok: статус >= 200 && статус < 300, status: статус, json: async () => ответ}; };
  const шпион = имя => () => { ЖУРНАЛ.push(имя); };
  const _showBanWall = шпион('стена блокировки'), refreshPayMethodUI = шпион('refreshPayMethodUI'),
    resetTestOrder = шпион('resetTestOrder'), showVerifyWall = шпион('showVerifyWall'), _isVerified = () => true;
  let orders = [], CRYPTO_ENABLED, DEBT_ENABLED, FREE_ENABLED, CREMU_ENABLED, DEBT_BALANCE, TEST_ORDERS, CRYPTO_SIM;
  /*ВХОД*/
  let решено = 'ждёт';
  _drGate.then(v => { решено = v; });
  await тик();
  const до = решено;
  await checkBanStatus();
  await тик(); await тик();
  return {до, решено, игра_скрыта: el('hub-game').hidden, журнал: ЖУРНАЛ};
}
(async () => {
  const И = {};
  try {
    И.да = await сцена({ответ: {game: true}});
    И.нет = await сцена({ответ: {game: false}});
    И.старый_сервер = await сцена({ответ: {}});
    И.бан = await сцена({ответ: {banned: true, game: true}});
    И.без_аккаунта = await сцена({uid: 0, ответ: {game: true}});
    И.обрыв = await сцена({обрыв: true});
    И.сбой500 = await сцена({статус: 500, ответ: {game: true}});
  } catch (e) { И.error = String((e && e.stack) || e).slice(0, 900); }
  console.log(JSON.stringify(И));
  process.exit(0);
})();
"""


JS_ПОДСКАЗКА = r"""
// promo.mjs как он есть (import из его же папки): подсказка-рука у флажка «Акции» и заставка магазина.
// Экран — заглушки ровно того, чего модуль касается; часы — свои.
let сейчас = 0, ids = 0; const таймеры = new Map();
globalThis.setTimeout = (fn, ms = 0) => { const id = ++ids; таймеры.set(id, {в: сейчас + ms, fn}); return id; };
globalThis.clearTimeout = id => { таймеры.delete(id); };
function время(ms) { const до = сейчас + ms;
  for (;;) { let ближний = null;
    for (const [id, t] of таймеры) if (t.в <= до && (!ближний || t.в < ближний[1].в)) ближний = [id, t];
    if (!ближний) break; таймеры.delete(ближний[0]); сейчас = ближний[1].в; ближний[1].fn(); }
  сейчас = до; }
const узел = (id = '') => { const кл = new Set(), атр = new Map();
  return {id, hidden: false, inert: false, dataset: {}, innerHTML: '', isConnected: true, parentNode: null,
    classList: {add: (...a) => a.forEach(x => кл.add(x)), remove: (...a) => a.forEach(x => кл.delete(x)), contains: x => кл.has(x),
      toggle: (x, on) => { (on === undefined ? !кл.has(x) : on) ? кл.add(x) : кл.delete(x); }},
    setAttribute: (k, v) => { атр.set(k, String(v)); }, removeAttribute: k => { атр.delete(k); },
    toggleAttribute: (k, on) => { on ? атр.set(k, '') : атр.delete(k); },
    addEventListener() {}, append() {}, remove() {}, insertAdjacentHTML() {}, contains(x) { return x === this; },
    matches: () => false, getClientRects: () => [], getBoundingClientRect: () => ({left: 0, top: 0, width: 100, height: 40}),
    querySelector: () => узел()}; };
async function сцена({заставка}) {
  таймеры.clear(); сейчас = 0;
  const наблюдатели = [];
  globalThis.MutationObserver = class { constructor(cb) { this.cb = cb; this.цели = []; наблюдатели.push(this); }
    observe(цель, что) { this.цели.push([цель, что]); } disconnect() { this.цели = []; } };
  const корень = узел('корень'), щит = заставка ? узел('ban-check-blocker') : null;
  if (щит) щит.parentNode = корень;
  let кнопка = null;
  globalThis.document = {hidden: false, addEventListener() {},
    createElement: () => (кнопка = узел('dr-promo-flag')),
    getElementById: id => (id === 'ban-check-blocker' && щит && щит.isConnected ? щит : null),
    elementFromPoint: () => (щит && щит.isConnected ? щит : кнопка)};      // пока заставка стоит, под пальцем она
  globalThis.window = {addEventListener() {}};
  globalThis.matchMedia = () => ({matches: false, addEventListener() {}});
  globalThis.localStorage = {getItem: () => null, setItem() {}};
  const {mountPromos} = await import(МОДУЛЬ + '?' + Math.random());
  const hero = узел('promo-hero'); hero.querySelector = () => узел();
  const ход = [];
  const витрина = mountPromos(hero, узел('dr-catalog'), {lang: 'ru', startAds() {}, stopAds() {}, hasAds: () => true});
  const рука = () => кнопка.classList.contains('dr-tap-demo');
  const шаг = (имя, ms) => { время(ms); ход.push([имя, сейчас, рука()]); };
  if (щит) {
    шаг('под заставкой, 2,6 с', 2600); шаг('под заставкой, 3,45 с', 850);
    щит.isConnected = false;                                                // заставка ушла: её узел удалён
    for (const н of наблюдатели) if (н.цели.some(([ц, что]) => ц === корень && что.childList)) н.cb([]);
    шаг('заставка ушла, +2,4 с', 2400); шаг('заставка ушла, +2,6 с', 200);
  } else { шаг('без заставки, 2,4 с', 2400); шаг('без заставки, 2,6 с', 200); }
  витрина.destroy();
  return ход.map(([имя, , есть]) => [имя, есть]);
}
(async () => {
  const И = {};
  try { И.с_заставкой = await сцена({заставка: true}); И.без_заставки = await сцена({заставка: false}); }
  catch (e) { И.error = String((e && e.stack) || e).slice(0, 900); }
  console.log(JSON.stringify(И));
  process.exit(0);
})();
"""

JS_ПРИГЛАШЕНИЕ = r"""
// Кусок store.mjs как он есть (от dismiss() до render()): приглашение «Турнир открыт» и верхнее уведомление магазина.
let сейчас = 0, ids = 0; const таймеры = new Map();
const setTimeout = (fn, ms = 0) => { const id = ++ids; таймеры.set(id, {в: сейчас + ms, fn}); return id; };
const clearTimeout = id => { таймеры.delete(id); };
function время(ms) { const до = сейчас + ms;
  for (;;) { let ближний = null;
    for (const [id, t] of таймеры) if (t.в <= до && (!ближний || t.в < ближний[1].в)) ближний = [id, t];
    if (!ближний) break; таймеры.delete(ближний[0]); сейчас = ближний[1].в; ближний[1].fn(); }
  сейчас = до; }
function сцена(ход) {
  таймеры.clear(); сейчас = 0;
  const notice = {hidden: true}, показ = new Set(); let следит = null, убрано = 0;
  const уведомление = {classList: {contains: x => показ.has(x)}};
  const el = id => (id === 'push-toast' ? уведомление : id === 'aod-ov' ? {classList: {contains: () => false}} : {id});
  class MutationObserver { constructor(cb) { следит = cb; } observe() {} disconnect() {} }
  const document = {hidden: false}, shop = {page: () => 'catalog'}, open = () => {}, lang = 'ru', data = {me: {eligible: true}};
  const mountCupEntry = () => ({update() {}, destroy() { убрано++; }});
  let invitation = null, noticeTimer, noticeGap, noticeHeld = false, game = null, previous = true;   // previous: допуск уже открыт
  /*КУСОК*/
  const тост = on => { on ? показ.add('show') : показ.delete('show'); if (следит) следит([]); };
  const след = [];
  for (const [что, ms] of ход) {
    if (что === 'позвать') invite(); else if (что === 'тост') тост(true); else if (что === 'тост ушёл') тост(false);
    else if (что === 'закрыть') dismiss();
    время(ms || 0);
    след.push([что, сейчас, !notice.hidden, !!(показ.has('show') && !notice.hidden)]);
  }
  return {след: след.map(x => x.slice(2)), убрано, следит: !!следит};
}
const И = {};
try {
  // уведомление уже на экране, приглашение зовут под ним
  И.под_уведомлением = сцена([['тост', 100], ['позвать', 3000], ['тост ушёл', 300], ['ждать', 100], ['ждать', 8400], ['ждать', 200]]);
  // уведомления нет
  И.без_уведомления = сцена([['позвать', 0], ['ждать', 8400], ['ждать', 200]]);
  // приглашение уже висит, приходит уведомление
  И.уведомление_позже = сцена([['позвать', 2000], ['тост', 3200], ['тост ушёл', 300], ['ждать', 100], ['ждать', 8000], ['ждать', 600]]);
  // закрыли, пока ждало своей очереди
  И.закрыли_в_ожидании = сцена([['тост', 100], ['позвать', 500], ['закрыть', 0], ['тост ушёл', 1000]]);
  // закрыли в ту треть секунды, пока уведомление уезжает
  И.закрыли_в_паузе = сцена([['тост', 100], ['позвать', 100], ['тост ушёл', 100], ['закрыть', 0], ['ждать', 400]]);
  // второе уведомление пришло, пока приглашение ждёт ухода первого
  И.два_уведомления = сцена([['тост', 100], ['позвать', 100], ['тост ушёл', 200], ['тост', 500], ['тост ушёл', 300], ['ждать', 100]]);
} catch (e) { И.error = String((e && e.stack) || e).slice(0, 900); }
console.log(JSON.stringify(И));
"""


JS_ПОЗВАТЬ = r"""
// shareInvite() страницы как она есть: что уходит в «Поделиться» Telegram из профиля и из турнира.
const И = {};
try {
  for (const lang of ['ru', 'en']) for (const [откуда, арг] of [['турнир', [true]], ['профиль', []]]) {
    const ссылки = [], tg = {initDataUnsafe: {user: {id: 641}}, openTelegramLink: u => { ссылки.push(u); }};
    const f = new Function('tg', 'lang', 'navigator', 'showToast', КОД + '\nreturn shareInvite;')(tg, lang, {}, () => {});
    f(...арг);
    const u = new URL(ссылки[0]);
    И[lang + ' ' + откуда] = [ссылки.length, u.origin + u.pathname, u.searchParams.get('url'), u.searchParams.get('text')];
  }
} catch (e) { И.error = String((e && e.stack) || e).slice(0, 900); }
console.log(JSON.stringify(И));
"""

JS_ПОПЫТКИ = r"""
// Кнопки и счётчик попыток — куски game.mjs как они есть; разметка сведена к тому, что видит человек.
const слова = x => String(x).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
function сцена({lang = 'ru', попыток, друзья = 0, лимит = 10, допуск = true, звать = true, последний = false, статус = 'live'}) {
  const t = (ru, en) => (lang === 'ru' ? ru : en), icon = n => '', bridge = звать ? {invite() {}} : {};
  const tour = {status: статус}, me = {eligible: допуск, attempts: {limit: лимит, remaining: попыток, ...(друзья ? {bonus: друзья} : {})}};
  const isOpen = () => tour.status === 'live', canPlay = () => isOpen() && me.eligible !== false, finalDay = () => последний;
  const btn = (act, ic, label, main = false) => [act, слова(label), main ? 'главная' : 'вторая'].join(':') + ';';
  const pair = (a, b) => a + b, boardBtn = () => btn('board', 'board', t('Таблица', 'Standings'));
  /*КНОПКИ*/
  /*СЧЁТЧИК*/
  const m = quotaMeter();
  return {кнопки: modeBtns().split(';').filter(Boolean), ещё_раз: freeBtn(true).slice(0, -1),
    число: слова((m.match(/<strong>(.*?)<\/strong>/s) || [])[1] || ''), текст: слова((m.match(/<p>(.*?)<\/p>/s) || [])[1] || ''),
    горит: (m.match(/class="dr-lit/g) || []).length, друзей: (m.match(/dr-pal/g) || []).length, всего: (m.match(/<i /g) || []).length};
}
const И = {};
try {
  И.девять = сцена({попыток: 9}); И.девять_en = сцена({попыток: 9, lang: 'en'});
  И.кончились = сцена({попыток: 0}); И.кончились_en = сцена({попыток: 0, lang: 'en'});
  И.кончились_в_последний = сцена({попыток: 0, последний: true});
  И.звать_некому = сцена({попыток: 0, звать: false});
  И.друг = сцена({попыток: 13, друзья: 5}); И.друг_en = сцена({попыток: 13, друзья: 5, lang: 'en'});
  И.только_друзья = сцена({попыток: 2, друзья: 2}); И.последняя = сцена({попыток: 1, друзья: 1});
  И.двадцать_одна = сцена({попыток: 21, друзья: 15});
  И.сто = сцена({попыток: 110, друзья: 100});
  И.без_заказа = сцена({попыток: 10, допуск: false}); И.без_заказа_с_другом = сцена({попыток: 15, друзья: 5, допуск: false});
  И.заказ_сняли = сцена({попыток: 12, друзья: 5, допуск: false});
  И.закрыт = сцена({попыток: 0, статус: 'ended'});
} catch (e) { И.error = String((e && e.stack) || e).slice(0, 900); }
console.log(JSON.stringify(И));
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


def страница(S, CSS, полная=True, МОД=None):
    МОД = МОД or модули_игры()
    if not ТИХО[0]: print("── Ж. Страница: стили, слоты, модуль, старые входы в игру ──")
    модуль = re.search(r'<script type="module" id="ambar-dr-store-v1">(.*?)</script>', S, re.S)
    код = модуль.group(1) if модуль else ""
    eq("Ж1 стили игры в страницу не вшиты: их подключает модуль витрины, три файла по порядку",
       (re.findall(r'<link rel="stylesheet" href="/delivery-run/([\w.]+)">', S), "['game','entrypoints','store'].map(drCss)" in код),
       ([], True))
    слоты = ["dr-catalog", "dr-cart", "dr-won-empty", "dr-profile", "dr-checkout", "dr-tracking", "dr-stage", "dr-invite",
             "dr-invite-slot", "dr-dismiss"]
    eq("Ж2 каждый слот турнира на странице один раз", [S.count(f'id="{i}"') for i in слоты], [1] * len(слоты))
    def внутри(слот, родитель):
        a = S.find(f'id="{родитель}"'); b = S.find(f'id="{слот}"')
        return a != -1 and b != -1 and a < b
    eq("Ж3 слоты стоят в своих экранах: витрина, корзина, профиль, оформление, заказ",
       [внутри("dr-catalog", "promo-hero"), внутри("dr-cart", "pg-cart"), внутри("dr-won-empty", "cart-empty"),
        внутри("dr-profile", "pg-profile"), внутри("dr-checkout", "pg-checkout"), внутри("dr-tracking", "aod-ov")], [True] * 6)
    eq("Ж4 модуль витрины: один, грузит /delivery-run/store.mjs, кладёт window.ambarDeliveryRun",
       (S.count('id="ambar-dr-store-v1"'), "const drBase='/delivery-run/';" in код, код.count("import(drBase+'store.mjs')"),
        "window.ambarDeliveryRun=mod.attachStore({" in код), (1, True, 2, True))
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
    eq("Ж10 без стилей игры слоты турнира не видны: правило на самой странице",
       (S.count('[id^="dr-"][hidden]{display:none!important}'), S.count("#dr-won-empty{display:none}")), (1, 1))
    eq("Ж11 прежняя мини-игра грузит своё, только когда турнир не открыт",
       (S.count("_drGate.then(on=>{if(!on)_preloadGameAssets();});"), S.count("_preloadGameAssets();")), (1, 2))
    п_ = МОД.get("promo.mjs", "")
    в_ = МОД.get("store.mjs", "")
    eq("Ж12 наблюдатели за заставкой и за уведомлением магазина при разборе витрины снимаются",
       ("overlays.disconnect();splashGone?.disconnect();" in п_, "listeners.abort();toastWatch?.disconnect();" in в_), (True, True))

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

    if not ТИХО[0]: print("── Н. Страница: турнир по «да» сервера и ключ попытки заказа ──")
    a = S.find("let _drGateOpen;"); b = S.find("// ── VERIFICATION WALL", a)
    В = узел(JS_ВХОД.replace("/*ВХОД*/", S[a:b] if a != -1 and b != -1 else "async function checkBanStatus(){} const _drGate=new Promise(()=>{});"))
    eq("Н0 ответ /api/me: сценарии в node дошли до конца", (a != -1 and b != -1, В.get("error", "")), (True, ""))
    def в(имя, ключ_):
        return (В.get(имя) or {}).get(ключ_, _НЕТ)
    eq("Н1 пока сервер не ответил, турнир не решён; «да» — только при game: true",
       ([в(k, "до") for k in ("да", "нет")], в("да", "решено"), в("нет", "решено"), в("старый_сервер", "решено")),
       (["ждёт", "ждёт"], True, False, False))
    eq("Н2 заблокирован, нет аккаунта, обрыв связи, сбой сервера — турнира нет, и ответ на это дан",
       [в(k, "решено") for k in ("бан", "без_аккаунта", "обрыв", "сбой500")], [False] * 4)
    eq("Н3 кнопка «Игра» в профиле по-прежнему слушает тот же флаг; заблокированному показана стена",
       (в("да", "игра_скрыта"), в("нет", "игра_скрыта"), "стена блокировки" in (в("бан", "журнал") or [])), (False, True, True))
    О = узел(JS_ОТБОР.replace("/*МОДУЛЬ*/", код.replace("import(drBase+'store.mjs')", "ИМПОРТ(drBase+'store.mjs')")))
    eq("Н4 модуль витрины: сценарии в node дошли до конца", О.get("error", ""), "")
    def о(имя, ключ_):
        return (О.get(имя) or {}).get(ключ_, _НЕТ)
    стили = ["/delivery-run/game.css", "/delivery-run/entrypoints.css", "/delivery-run/store.css"]
    def чужое(имя):
        return [x for x in (о(имя, "журнал") or []) if x.startswith(("стиль:", "витрина", "checkActiveOrder"))]
    eq("Н5 «нет»: ни стилей, ни модулей, ни витрины турнира; пометки в телефоне нет",
       (о("нет", "журнал"), о("нет", "стили"), о("нет", "витрина"), о("нет", "метка")), ([], [], False, ""))
    eq("Н6 до ответа сервера на странице ничего турнирного", [о(k, "до") for k in ("да", "нет")],
       [{"импортов": 0, "стилей": 0, "витрина": False}] * 2)
    ж = о("да", "журнал") or []
    eq("Н7 «да»: три стиля по порядку, потом модуль витрины, витрина встала, статус заказов перечитан",
       (о("да", "стили"), ж[:3], ж[3:4], [x.split(":")[0] for x in ж[4:]], о("да", "витрина"), о("да", "метка")),
       (стили, ["стиль:" + x for x in стили], ["импорт:/delivery-run/store.mjs"], ["витрина", "checkActiveOrder"], True, "1"))
    eq("Н8 витрине переданы все привязки магазина",
       next((x.split(":", 1)[1] for x in ж if x.startswith("витрина:")), ""),
       "browse,canAttach,cart,closeDetails,filtered,goodsFils,haptic,hasAds,invite,lang,markGift,page,startAds,stopAds,telegram,warn")
    eq("Н9 кому турнир уже открывали: модуль грузится сразу, один раз; стили и витрина — только после «да»",
       (о("тёплый_да", "до"), sum(1 for x in (о("тёплый_да", "журнал") or []) if x.startswith("импорт:")), о("тёплый_да", "витрина")),
       ({"импортов": 1, "стилей": 0, "витрина": False}, 1, True))
    eq("Н10 открывали раньше, а теперь «нет»: витрины и стилей нет, пометка снята",
       (чужое("тёплый_нет"), о("тёплый_нет", "стили"), о("тёплый_нет", "витрина"), о("тёплый_нет", "метка")), ([], [], False, ""))
    слоты_ = sorted(["dr-catalog", "dr-cart", "dr-profile", "dr-checkout", "dr-tracking", "dr-stage", "dr-invite"])
    def откат(имя):
        return (о(имя, "стили"), о(имя, "витрина"), "старая игра" in (о(имя, "журнал") or []), о(имя, "скрыты"),
                "checkActiveOrder" in (о(имя, "журнал") or []))
    как_без = ([], False, True, слоты_, False)
    eq("Н11 стиль не загрузился: страница остаётся как без турнира, прежняя мини-игра грузит своё", откат("плохой_стиль"), как_без)
    eq("Н12 модуль не загрузился — то же", откат("сбой_импорта"), как_без)
    eq("Н13 витрина не встала — то же", откат("сбой_витрины"), как_без)
    eq("Н14 ключ попытки уходит с заказом: 32 знака, он же в памяти телефона",
       (bool(re.fullmatch(r"[0-9a-f]{32}", п("ключ", "первый") or "")), п("ключ", "в_телефоне")), (True, True))
    eq("Н15 ответа не было — повтор той же корзины несёт тот же ключ", п("ключ", "повтор_тот_же"), True)
    eq("Н16 сервер ответил уже записанным заказом: корзина снята, заказ в истории один, ключ снят",
       (п("ключ", "после_ответа", "cart"), п("ключ", "после_ответа", "заказы"), п("ключ", "после_ответа", "в_телефоне")),
       ({}, ["AMBSRV1"], False))
    eq("Н17 следующий заказ — уже с новым ключом",
       (п("ключ", "следующий_тот_же"), bool(re.fullmatch(r"[0-9a-f]{32}", п("ключ", "следующий") or ""))), (False, True))
    eq("Н18 ключ тот же, только пока заказ тот же: корзина, чаевые, адрес, телефон или оплата сменились — ключ новый",
       И.get("ключ_смена"), {"ничего": True, "корзина": False, "чаевые": False, "адрес": False, "телефон": False, "оплата": False})
    eq("Н19 ключ живёт 15 минут", И.get("ключ_срок"), {"через14": True, "через15": False})
    eq("Н20 приложение закрыли и открыли: ключ взят из памяти телефона; стёрта — ключ новый",
       И.get("ключ_перезапуск"), {"память_телефона_цела": True, "стёрта": False})
    eq("Н21 отказ сервера ключ не меняет", И.get("ключ_отказ"), True)
    eq("Н22 «Эмуляция» уходит своей дорогой с ключом; настоящая крипта — без него",
       (bool(re.fullmatch(r"[0-9a-f]{32}", п("ключ_эму", "ключ") or "")), п("ключ_эму", "оплата"), п("ключ_эму", "запросов"),
        И.get("ключ_крипта")), (True, "crypto_emu", 0, False))
    eq("Н23 принятый заказ «Эмуляции» ключ снимает",
       S.count("      const oid=res.order_id||ctx.oid;\n      _orderTryDone();\n"), 1)

    if not ТИХО[0]: print("── О. Подсказка у флажка и приглашение: настоящий код модулей в node ──")
    with tempfile.TemporaryDirectory() as tmp:                       # испорченный текст модуля — в свою папку рядом с его соседями
        for имя_ in os.listdir(ИГРА):
            if имя_.endswith(".mjs") and имя_ != "promo.mjs":
                os.symlink(os.path.join(ИГРА, имя_), os.path.join(tmp, имя_))
        open(os.path.join(tmp, "promo.mjs"), "w", encoding="utf-8").write(МОД.get("promo.mjs", ""))
        П = узел("const МОДУЛЬ = " + json.dumps("file://" + os.path.join(tmp, "promo.mjs")) + ";\n" + JS_ПОДСКАЗКА)
    eq("О1 подсказка: сценарии в node дошли до конца", П.get("error", ""), "")
    eq("О2 пока стоит заставка магазина, рука не выходит; ушла — рука через 2,5 с",
       П.get("с_заставкой"), [["под заставкой, 2,6 с", False], ["под заставкой, 3,45 с", False],
                              ["заставка ушла, +2,4 с", False], ["заставка ушла, +2,6 с", True]])
    eq("О3 заставки уже нет — рука через 2,5 с после появления флажка",
       П.get("без_заставки"), [["без заставки, 2,4 с", False], ["без заставки, 2,6 с", True]])
    a = в_.find("  function dismiss(){"); b = в_.find("  function render(){", a)
    Г = узел(JS_ПРИГЛАШЕНИЕ.replace("/*КУСОК*/", в_[a:b] if a != -1 and b != -1 else "function invite(){} function dismiss(){}"))
    eq("О4 приглашение: сценарии в node дошли до конца", (a != -1 and b != -1, Г.get("error", "")), (True, ""))
    def г(имя, ключ_="след"):
        return (Г.get(имя) or {}).get(ключ_, _НЕТ)
    ВМЕСТЕ = lambda имя: any(x[1] for x in (г(имя) if isinstance(г(имя), list) else [[0, True]]))
    eq("О5 за уведомлением магазина приглашение следит", [г(k, "следит") for k in ("под_уведомлением", "без_уведомления")], [True, True])
    eq("О6 уведомление на экране — приглашение ждёт; ушло — выходит следом через треть секунды и висит 8,5 с",
       [x[0] for x in г("под_уведомлением")], [False, False, False, True, True, False])
    eq("О7 уведомления нет — приглашение выходит сразу и висит 8,5 с", [x[0] for x in г("без_уведомления")], [True, True, False])
    eq("О8 уведомление пришло позже — приглашение уступает место и возвращается на свои 8,5 с",
       [x[0] for x in г("уведомление_позже")], [True, False, False, True, True, False])
    eq("О9 закрыли, пока ждало, — после ухода уведомления не появляется",
       ([x[0] for x in г("закрыли_в_ожидании")], г("закрыли_в_ожидании", "убрано")), ([False, False, False, False], 1))
    eq("О10 второе уведомление подряд — приглашение ждёт и его", [x[0] for x in г("два_уведомления")], [False, False, False, False, False, True])
    eq("О12 закрыли, пока уведомление уезжает, — пустое приглашение не выходит",
       ([x[0] for x in г("закрыли_в_паузе")], г("закрыли_в_паузе", "убрано")), ([False] * 5, 1))
    eq("О11 приглашение и уведомление ни в одном сценарии не видны вместе",
       [ВМЕСТЕ(k) for k in ("под_уведомлением", "без_уведомления", "уведомление_позже", "закрыли_в_ожидании", "два_уведомления",
                            "закрыли_в_паузе")], [False] * 6)

    if not ТИХО[0]: print("── Т. «Пригласить друга» в игре и вход в турнир из сообщения ──")
    a = S.find("function shareInvite("); b = S.find("function openAboutSheet(", a)
    З = узел("const КОД = " + json.dumps(S[a:b] if a != -1 and b != -1 else "") + ";\n" + JS_ПОЗВАТЬ)
    eq("Т1 «Поделиться»: сценарии в node дошли до конца", (a != -1 and b != -1, З.get("error", "")), (True, ""))
    адрес_, моя = "https://t.me/share/url", "https://t.me/AmBarDelivery_bot?start=ref_641"
    eq("Т2 из турнира уходит одобренный текст и своя ссылка — та же, что в сообщении бота; из профиля — прежний текст",
       ([З.get(f"{я} турнир") for я in ("ru", "en")], [(З.get(f"{я} профиль") or [""] * 4)[2:] for я in ("ru", "en")],
        [dict(parse_qsl(URL(dr_notices.message(новость("spent"), я)[2]).raw_query_string)) for я in ("ru", "en")]),
       ([[1, адрес_, моя, ПОЗВАТЬ[я]] for я in ("ru", "en")],
        [[моя, "Заказывай экспресс-доставку алкогольных напитков в Дубае через AMBAR🥃"], [моя, "Order premium spirits delivered in UAE via AMBAR 🥃"]],
        [{"url": моя, "text": ПОЗВАТЬ[я]} for я in ("ru", "en")]))
    eq("Т3 витрина отдаёт игре приглашение магазина — с текстом турнира",
       (о("да", "позвали"), "mountGame(region,{...bridge,invite:shop.invite," in в_), ([[True]], True))
    eq("Т4 кнопка сообщения (?startapp=cup) открывает турнир, когда витрина встала; обычный запуск и ссылка предложения — нет; "
       "на экране верификации — не открывает поверх него; кому турнир не открыт — страница как без него; заставка доигрывает поверх турнира",
       ([(о(k, "журнал") or []).count("турнир открыт") for k in ("из_сообщения", "да", "домой", "оффер", "из_сообщения_закрыт", "из_сообщения_стена")],
        (о("из_сообщения", "журнал") or [])[-1:], о("из_сообщения_закрыт", "витрина"), о("из_сообщения_стена", "витрина"),
        "#ban-check-blocker~#dr-stage{z-index:99997}" in CSS,
        0 < S.find('<div id="ban-check-blocker" style="position:fixed;inset:0;z-index:99999;') < S.find('<div id="dr-stage"')),
       ([1, 0, 0, 0, 0, 0], ["турнир открыт"], False, True, True, True))
    г_ = МОД.get("game.mjs", "")
    def кусок(от, до):
        i = г_.find(от); j = г_.find(до, i)
        return г_[i:j] if i != -1 and j != -1 else ""
    Б = узел(JS_ПОПЫТКИ.replace("/*КНОПКИ*/", кусок(" const outOfRuns=", " const cupName=")).replace("/*СЧЁТЧИК*/", кусок(" function quotaMeter(){", " function ruleRows(){")))
    eq("Т5 кнопки и счётчик: сценарии в node дошли до конца", Б.get("error", ""), "")
    def б(имя, *ключи):
        x = Б.get(имя) or {}
        return x.get(ключи[0], _НЕТ) if len(ключи) == 1 else tuple(x.get(k, _НЕТ) for k in ключи)
    eq("Т6 попытки есть — кнопки, как были, звать не предлагаем", (б("девять", "кнопки"), б("девять_en", "кнопки")),
       (["play:Просто играть:вторая", "ranked:В турнир Осталось 9 из 10:главная"], ["play:Free play:second".replace("second", "вторая"), "ranked:Tournament 9 of 10 left:главная"]))
    eq("Т7 попытки кончились: сверху золотая «Пригласить друга · +5 попыток», остальные — вторые; и в последний день",
       (б("кончились", "кнопки"), б("кончились_en", "кнопки"), б("кончились_в_последний", "кнопки"), б("кончились", "ещё_раз")),
       (["invite:Пригласить друга · +5 попыток:главная", "play:Просто играть:вторая", "quota:В турнир С 00:00 по Дубаю:вторая"],
        ["invite:Invite a friend · +5 runs:главная", "play:Free play:вторая", "quota:Tournament Midnight in Dubai:вторая"],
        ["invite:Пригласить друга · +5 попыток:главная", "play:Просто играть:вторая", "quota:В турнир Попытки исчерпаны:вторая"],
        "play:Ещё раз:вторая"))
    eq("Т8 без заказа, турнир закрыт или звать нечем — кнопки «Пригласить» нет, главная — «Просто играть»",
       [б(k, "кнопки")[0] for k in ("звать_некому", "без_заказа", "без_заказа_с_другом", "закрыт")], ["play:Просто играть:главная"] * 4)
    eq("Т9 с попытками за друзей кнопка говорит, сколько всего осталось, без «из 10»",
       [б(k, "кнопки")[1] for k in ("друг", "друг_en", "только_друзья", "последняя", "двадцать_одна", "сто")],
       [f"ranked:{x}:главная" for x in ("В турнир Ещё 13 попыток", "Tournament 13 runs left", "В турнир Ещё 2 попытки",
                                       "В турнир Осталась 1 попытка", "В турнир Ещё 21 попытка", "В турнир Ещё 110 попыток")])
    eq("Т10 счётчик в правилах: число, сколько делений горит, сколько из них за друзей, сколько всего",
       {k: б(k, "число", "горит", "друзей", "всего") for k in ("девять", "друг", "только_друзья", "кончились", "сто", "без_заказа", "без_заказа_с_другом", "заказ_сняли")},
       {"девять": ("9 из 10", 9, 0, 10), "друг": ("13", 13, 5, 15), "только_друзья": ("2", 2, 2, 12), "кончились": ("0 из 10", 0, 0, 10),
        "сто": ("110", 40, 30, 40), "без_заказа": ("10 в день", 10, 0, 10), "без_заказа_с_другом": ("10 в день", 10, 0, 10),
        "заказ_сняли": ("12", 12, 5, 15)})
    eq("Т11 «из них за друзей» — словом у самого числа; без них строки нет; сгорает в полночь только дневное",
       ([б(k, "текст").split(". ")[0] for k in ("друг", "друг_en", "девять", "без_заказа_с_другом")], "Остаток дневных не копится" in б("друг", "текст")),
       (["Из них 5 за друзей", "5 of them from friends", "Один старт в турнире — одна попытка", "Один старт в турнире — одна попытка"], True))
    eq("Т12 строка о друзьях есть в правилах турнира, и число за друга на странице и в сообщениях одно",
       (кусок(" function ruleRows(){", " function ruleDetails(").count("t('+5 попыток за друга','+5 runs for a friend')"),
        sorted(set(re.findall(r"\+(\d+) (?:попыток|runs)", г_))), dr_notices.RUNS_PER_FRIEND), (1, ["5"], 5))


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
// «tell» на вход — то, что сервер турнира сам делает раз в полминуты: сверить допуски и разослать новости.
process.stdin.on('data', async () => {
  try { await service.refreshOrders(); await service.tell(); console.log('сказано'); }
  catch (e) { console.log('сбой ' + e.message); }
});
console.log(await service.listen(port));
"""


async def проехать(зерно, цель=-1):
    """Заезд до столкновения тем же ядром, что у сервера турнира из набора. С целью — прыгаем через
    препятствия, пока счёт её не превысит; без цели — ни одного прыжка."""
    js = """const {createRun, step} = await import(process.argv[1]), цель = Number(process.argv[3]);
        const доехать = jumps => { const s = createRun(Number(process.argv[2])); let i = 0;
          while (!s.dead && s.ticks < 20000) { const j = jumps[i] === s.ticks + 1; if (j) i++; step(s, j); } return s; };
        let jumps = [], s = доехать(jumps);
        while (s.score <= цель) {                       // прыжок, после которого уедем дальше всего
          let лучше = null;
          for (let t = s.ticks - 1; t > Math.max(jumps.at(-1) || 0, s.ticks - 45); t--) {
            const далее = доехать([...jumps, t]);
            if (далее.ticks > (лучше?.s.ticks ?? s.ticks)) лучше = {s: далее, jumps: [...jumps, t]};
          }
          if (!лучше) break;
          ({s, jumps} = лучше);
        }
        console.log(JSON.stringify({ticks: s.ticks, score: s.score, jumps}));"""
    ядро = pathlib.Path(НАБОР, "public", "core.mjs").resolve().as_uri()
    p = await asyncio.create_subprocess_exec("node", "--input-type=module", "-e", js, ядро, str(зерно), str(цель), stdout=asyncio.subprocess.PIPE)
    return json.loads((await p.communicate())[0])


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
    dr_ambar_auth.install_dr_routes(мост, _проверка, api_server.INIT_DATA_MAX_AGE, allow=api_server._dr_allowed,
                                    rehearsal=api_server._dr_rehearsal, free=api_server._dr_free,
                                    friends=api_server._dr_bonus, notices=dr_notices.deliver)
    await открыть(521); await открыть(522); await человек(523)       # 523 — обычный клиент, «Игра» ему не открыта
    тестер = 524                                                    # в списках «Игры» и тест-заказов, но без допуска без заказа
    api_server._TEST_ORDER_IDS.add(тестер); api_server._GAME_IDS.add(тестер)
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
                                                        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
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
                st, r = await заказ(523, [строка(ТОВАР, ШТУК)])
                await принять(r.get("order_id"))
                eq("И9 клиент без «Игры», даже с принятым заказом от порога: сервер турнира отвечает 401",
                   [(await турниру(путь, 523, тело))[0] for путь, тело in (("load", None), ("start", {"mode": "ranked", "requestId": "c" * 32}))],
                   [401, 401])
                # ── репетиция: тест-заказ и «Эмуляция» аккаунта из отбора ──
                st, r = await заказ(тестер, [строка(ТОВАР, ШТУК)], test=True)
                st, d0 = await турниру("load", тестер)
                await принять(r.get("order_id"))
                st, d = await турниру("load", тестер)
                eq("И10 репетиция: тест-заказ аккаунта из списка — пока ждёт, допуска нет; магазин принял — допуск есть",
                   (d0.get("me", {}).get("eligible"), st, d.get("me", {}).get("eligible")), (False, 200, True))
                st, d = await турниру("start", тестер, {"mode": "ranked", "requestId": "d" * 32})
                eq("И11 репетиция: с тест-заказом заезд зачётный, попытка списана",
                   (st, d.get("counted"), d.get("attempts", {}).get("remaining")), (200, True, 9))
                st, r = await заказ(522, [строка(ТОВАР, ШТУК)], payment_method="crypto_emu")
                await принять(r.get("order_id"))
                st, d = await турниру("load", 522)
                eq("И12 репетиция: принятый заказ по «Эмуляции» даёт допуск (обычный заказ этого аккаунта был меньше порога)",
                   (st, d.get("me", {}).get("eligible")), (200, True))
                всем = api_server._GAME_ALL
                api_server._GAME_ALL = True                         # AMBAR_GAME_IDS=* — турнир открыт всем
                try:
                    _, d = await турниру("load", тестер)
                    _, d2 = await турниру("start", тестер, {"mode": "ranked", "requestId": "e" * 32})
                    _, d3 = await турниру("load", 521)
                    eq("И13 турнир открыли всем — репетиция кончилась: с тест-заказом допуска нет и заезд не зачётный; у настоящего заказа допуск остался",
                       (d.get("me", {}).get("eligible"), d2.get("counted"), d3.get("me", {}).get("eligible")), (False, False, True))
                    # ── допуск без заказа: клиент 1 — аккаунт владельца, заказов у него нет ни одного ──
                    await человек(1); await человек(525)
                    _, чужой = await турниру("load", 525)
                    _, витрина = await турниру("load?view=store", 1)
                    st, d = await турниру("load", 1)
                    eq("И14 турнир открыт всем: владелец без единого заказа допущен сразу — и на витрине, и в игре; обычному клиенту без заказа отказ",
                       (await db._db.orders.count_documents({"customer_id": 1}), витрина.get("me", {}).get("eligible"),
                        st, d.get("me", {}).get("eligible"), d.get("me", {}).get("place"), чужой.get("me", {}).get("eligible")),
                       (0, True, 200, True, None, False))
                    st, t = await турниру("start", 1, {"mode": "ranked", "requestId": "f" * 32})
                    eq("И15 его заезд зачётный, попытка списана",
                       (st, t.get("counted"), t.get("attempts", {}).get("remaining")), (200, True, 9))
                    заезд = await проехать(t.get("seed") or 0)
                    await asyncio.sleep(заезд["ticks"] / 60 + 0.3)   # сервер сверяет, что заезд не быстрее часов
                    st, f = await турниру("finish", 1, {"run": t.get("run"), "score": заезд["score"], "ticks": заезд["ticks"], "jumps": []})
                    _, d = await турниру("load", 1)                  # каждый вход сверяет допуск с магазином заново
                    _, доска = await турниру("board", 521)
                    eq("И16 заезд доигран: сервер турнира его засчитал, владелец в таблице — и у себя, и у другого игрока",
                       (st, f.get("accepted"), f.get("counted"), d.get("me", {}).get("place"), d.get("me", {}).get("best"),
                        [(x.get("place"), x.get("score")) for x in доска.get("rows", [])]),
                       (200, True, True, 1, заезд["score"], [(1, заезд["score"])]))
                    # ── друзья и сообщения: от ссылки клиента до текста в боте ──
                    УШЛО = []
                    async def телеграм(метод, тело):
                        УШЛО.append((тело["chat_id"], тело["text"], тело["reply_markup"]["inline_keyboard"][0][0]["text"]))
                        return {"ok": True}
                    ТЕЛЕГРАМ[0] = телеграм
                    async def сказать():
                        УШЛО.clear(); proc.stdin.write(b"tell\n"); await proc.stdin.drain()
                        return (await asyncio.wait_for(proc.stdout.readline(), 30)).decode().strip(), list(УШЛО)
                    await человек(521, language_code="ru"); await человек(1, language_code="en")
                    тихо = await сказать()
                    await старт(526, "ref_521"); await клиент(api_server.handle_me, 526)       # друг пришёл по ссылке и открыл приложение
                    await старт(527, "ref_525"); await клиент(api_server.handle_me, 527)       # 525 — без заказа
                    _, d = await турниру("load", 521)
                    _, d2 = await турниру("load", 525)
                    _, t2 = await турниру("start", 525, {"mode": "ranked", "requestId": "1" * 32})
                    eq("И17 друг открыл приложение: у клиента с заказом 9 попыток стали 14; у клиента без заказа попытки в запасе, "
                       "но заезд по-прежнему не зачётный",
                       (тихо, [(x.get("me", {}).get("attempts", {}).get("remaining"), x.get("me", {}).get("attempts", {}).get("bonus")) for x in (d, d2)],
                        d2.get("me", {}).get("eligible"), t2.get("counted")), (("сказано", []), [(14, 5), (15, 5)], False, False))
                    eq("И18 о друге написали тому, кто его позвал, один раз; клиенту без заказа не писали", (await сказать(), await сказать()),
                       (("сказано", [(521, "<b>🎉 +5 попыток</b>\nДруг открыл AMBAR по вашему приглашению. Теперь у вас 14 попыток.", "В турнир")]),
                        ("сказано", [])))
                    st, t = await турниру("start", 521, {"mode": "ranked", "requestId": "2" * 32})
                    обгон = await проехать(t.get("seed") or 0, заезд["score"])
                    await asyncio.sleep(обгон["ticks"] / 60 + 0.3)
                    st, f = await турниру("finish", 521, {"run": t.get("run"), **обгон})
                    первый, повтор = await сказать(), await сказать()
                    eq("И19 обогнали лидера настоящим заездом: ему — кто, сколько и какое место теперь, на его языке и один раз; обогнавшему — ничего",
                       (st, f.get("counted"), обгон["score"] > заезд["score"], первый, повтор),
                       (200, True, True, ("сказано", [(1, "<b>🍾 Dom Pérignon is slipping away</b>\nAnother player scored "
                        f"{обгон['score']:,} and beat you by {обгон['score'] - заезд['score']:,}. You're now 2nd.\nRuns left today: 9.", "Take it back")]),
                        ("сказано", [])))
                finally:
                    api_server._GAME_ALL = всем
    finally:
        if proc and proc.returncode is None:
            proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(), 5)
            except asyncio.TimeoutError:
                proc.kill()
        ТЕЛЕГРАМ[0] = None
        await runner.cleanup()
        api_server._TEST_ORDER_IDS.discard(тестер); api_server._GAME_IDS.discard(тестер)


# ── прогон ───────────────────────────────────────────────────────────────────
def модули_игры():
    return {n: open(os.path.join(ИГРА, n), encoding="utf-8").read() for n in ("promo.mjs", "store.mjs", "game.mjs")}


def подменить(mod, имя, было, стало):
    """Нарочно испорченное правило сервера: функция модуля пересобирается из своего текста с правкой."""
    src = inspect.getsource(raw(getattr(mod, имя)))
    assert src.count(было) == 1, (имя, было[:60], src.count(было))
    exec(compile(src.replace(было, стало), mod.__file__, "exec"), mod.__dict__)


async def прогон(порча=None, полная=True):
    FAIL.clear(); ВСЕГО[0] = 0
    S = open(СТРАНИЦА, encoding="utf-8").read()
    CSS = open(os.path.join(ИГРА, "store.css"), encoding="utf-8").read()
    МОД = модули_игры()
    прежние, часть = [], "всё"
    try:
        for где, имя, было, стало in (порча or []):
            if где == "страница":
                assert S.count(было) == 1, (где, было[:60], S.count(было))
                S = S.replace(было, стало); часть = "страница"
            elif где == "стили":
                assert CSS.count(было) == 1, (где, было[:60], CSS.count(было))
                CSS = CSS.replace(было, стало); часть = "страница"
            elif где.startswith("модуль:"):
                файл_ = где.split(":", 1)[1]
                assert МОД[файл_].count(было) == 1, (где, было[:60], МОД[файл_].count(было))
                МОД[файл_] = МОД[файл_].replace(было, стало); часть = "страница"
            else:
                mod = МОДУЛИ[где]
                прежние.append((mod, имя, getattr(mod, имя)))
                подменить(mod, имя, было, стало); часть = "сервер"
        if часть != "страница":
            await сервер()
        if часть != "сервер":
            страница(S, CSS, полная, МОД)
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
     [("api_server", "_create_order", *ФИЛЬТР), ("api_server", "_finalize_accepted_order", *ФИЛЬТР2)]),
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
     [("api_server", "_create_order", "\"test\": test, \"dr_prize\": result.get(\"dr_prize\")},", "\"test\": test},")]),
    ("заказ пишется мимо призов — прежней db.save_order",
     [("api_server", "_finalize_accepted_order", ЗАПИСЬ, "        await db.save_order(oid, order_doc)\n")]),
    ("операторам и в ответ уходит состав, взятый до записи заказа",
     [("api_server", "_finalize_accepted_order", ПОСЛЕ_ЗАПИСИ, "        pass\n")]),
    ("«ждёт подтверждения» — у любого неподтверждённого заказа",
     [("api_server", "handle_active_order", "\"dr_pending\":   _dr_pending(o, rehearsal),", "\"dr_pending\":   o.get(\"status\") == \"pending\",")]),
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
     [("api_server", "build_app",
       "    install_dr_routes(app, validate_init_data, INIT_DATA_MAX_AGE, allow=_dr_allowed, rehearsal=_dr_rehearsal, free=_dr_free,\n"
       "                      friends=_dr_bonus, notices=dr_notices.deliver)\n",
       "    pass\n")]),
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
     [("страница", None, "['game','entrypoints','store'].map(drCss)", "['game','entrypoints'].map(drCss)")]),
    ("страница: слота турнира в оформлении нет",
     [("страница", None, "id=\"dr-checkout\"", "id=\"dr-checkout-x\"")]),
    ("страница: модуль витрины грузит не тот файл",
     [("страница", None, "const mod=await drWarm||await import(drBase+'store.mjs');", "const mod=await drWarm||await import(drBase+'store.js');")]),
    ("страница: кнопка «Игра» в профиле открывает старую игру",
     [("страница", None, "function openProfileGame(){\n  if(window.ambarDeliveryRun)return window.ambarDeliveryRun.open();\n", "function openProfileGame(){\n")]),
    ("страница: статус заказов турниру не уходит",
     [("страница", None, "    window.ambarDeliveryRun?.checkOrders(d.active&&Array.isArray(d.orders)?d.orders:[]);\n", "")]),
    ("стили: прежние кнопки «Игра» не спрятаны",
     [("стили", None, "#hub-game,#aod-game-wrap{display:none!important}", "")]),
    # ── отбор ──
    ("отбор: мост турнира пускает всех",
     [("api_server", "_dr_allowed", "    return _game_open(uid, await db.get_user(uid))\n", "    return True\n")]),
    ("отбор: мост магазин не спрашивает",
     [("dr_ambar_auth", "install_dr_routes",
       "                if allow is not None and not await allow(int(account)):\n                    return fail(401)\n", "")]),
    ("отбор: «Эмуляция» игру не открывает",
     [("api_server", "_game_open", " or (user_doc or {}).get(\"crypto_emu_allowed\"))", ")")]),
    ("отбор: список владельца не действует",
     [("api_server", "_game_open", "_GAME_ALL or uid in _GAME_IDS or ", "_GAME_ALL or ")]),
    ("отбор: /api/me открывает игру всем",
     [("api_server", "handle_me", "\"game\": _game_open(uid, user_doc),", "\"game\": True,")]),
    ("страница: турнир подключается, не дожидаясь «да» сервера",
     [("страница", None, "  if(!on)return;\n  // Не загрузилось", "  // Не загрузилось")]),
    ("страница: «да» турниру при любом ответе сервера",
     [("страница", None, "_drGateOpen(!!d.game);", "_drGateOpen(true);")]),
    ("страница: без ответа сервера вопрос о турнире остаётся открытым",
     [("страница", None, "  _drGateOpen(false);   // до сюда", "  // до сюда")]),
    ("страница: заблокированному ответа о турнире нет",
     [("страница", None, "if(d.banned){_drGateOpen(false);_showBanWall();return;}", "if(d.banned){_showBanWall();return;}")]),
    ("страница: без аккаунта ответа о турнире нет",
     [("страница", None, "if(!uid){_drGateOpen(false);_hideBanBlocker();return;}", "if(!uid){_hideBanBlocker();return;}")]),
    ("страница: прежняя мини-игра своё не грузит",
     [("страница", None, "  _drGate.then(on=>{if(!on)_preloadGameAssets();});\n", "")]),
    ("страница: правило скрытых слотов снято",
     [("страница", None, "[id^=\"dr-\"][hidden]{display:none!important}\n", "")]),
    ("страница: при сбое стили турнира остаются",
     [("страница", None, "    document.querySelectorAll('link[data-dr]').forEach(l=>l.remove());\n", "")]),
    ("страница: при сбое прежняя мини-игра своё не грузит",
     [("страница", None, "el(id).hidden=true;\n    _preloadGameAssets();\n", "el(id).hidden=true;\n")]),
    ("страница: статус заказов после подключения турнира не перечитан",
     [("страница", None, "  });\n  checkActiveOrder();\n", "  });\n")]),
    ("страница: кому открывали, модуль заранее не грузится",
     [("страница", None, "if(localStorage.getItem('ambar_dr_on')==='1')drWarm=import(drBase+'store.mjs').catch(()=>null);", "")]),
    # ── репетиция ──
    ("репетиция: тест-заказ и «Эмуляция» в счёт не идут никому",
     [("dr_ambar_auth", "_qualifying_amounts", "            or not rehearsal and any(o.get(k) for k in _TRIAL)):\n",
       "            or any(o.get(k) for k in _TRIAL)):\n")]),
    ("репетиция: метки теста и «Эмуляции» не смотрит никто — в счёт идут у всех",
     [("dr_ambar_auth", "_qualifying_amounts", "            or not rehearsal and any(o.get(k) for k in _TRIAL)):\n", "            or False):\n")]),
    ("репетиция: пробная оплата криптой идёт в счёт",
     [("dr_ambar_auth", "_qualifying_amounts", "for k in (\"crypto_test\", \"dr_crypto_test\", \"cancelled\", \"cancelled_at\"))",
       "for k in (\"cancelled\", \"cancelled_at\"))")]),
    ("репетиция: выборка заказов тест-заказы аккаунта из отбора не достаёт",
     [("dr_ambar_auth", "orders_for", "    if trial:\n", "    if False:\n")]),
    ("репетиция одного аккаунта открывает счёт всем в том же запросе",
     [("dr_ambar_auth", "orders_for", "        row = normalize(doc, start, now, key in trial)\n",
       "        row = normalize(doc, start, now, bool(trial))\n")]),
    ("репетиция: тест-заказ считается оплаченным — право на приз",
     [("dr_ambar_auth", "normalize", "        if completed is not None and not any(o.get(k) for k in _TRIAL):\n",
       "        if completed is not None:\n")]),
    ("мост без репетиции считает тест-заказ и «Эмуляцию»",
     [("dr_ambar_auth", "orders_for", "if rehearsal is not None else []\n", "if rehearsal is not None else list(accounts)\n")]),
    ("мост про репетицию магазин не спрашивает",
     [("dr_ambar_auth", "install_dr_routes", "(await orders_for(body[\"accounts\"], rehearsal=rehearsal, free=free)).items()]}",
       "(await orders_for(body[\"accounts\"], free=free)).items()]}")]),
    ("магазин репетицию мосту не передаёт",
     [("api_server", "build_app", "allow=_dr_allowed, rehearsal=_dr_rehearsal, free=_dr_free,", "allow=_dr_allowed, free=_dr_free,")]),
    ("репетиция не кончается, когда турнир открыт всем",
     [("api_server", "_dr_rehearsal", "    return not _GAME_ALL and await _dr_allowed(uid)\n", "    return await _dr_allowed(uid)\n")]),
    ("репетиция у любого аккаунта, а не только из отбора",
     [("api_server", "_dr_rehearsal", "    return not _GAME_ALL and await _dr_allowed(uid)\n", "    return not _GAME_ALL\n")]),
    ("ждущий тест-заказ на репетиции не показан ждущим",
     [("api_server", "handle_active_order", "\"dr_pending\":   _dr_pending(o, rehearsal),", "\"dr_pending\":   _dr_pending(o),")]),
    ("отбор ради dr_pending читается у каждого клиента",
     [("api_server", "handle_active_order",
       "    if any(o.get(\"status\") == \"pending\" and (o.get(\"test\") or o.get(\"crypto_emu\")) for o in orders):\n", "    if True:\n")]),
    ("панель оператора принимает заказ без времени приёма — мост такой заказ не видит",
     [("operator_routes", "handle_accept", "        \"confirmed_at\": now.isoformat(), \"updated_at\": now.isoformat(),\n",
       "        \"updated_at\": now.isoformat(),\n")]),
    ("сбой чтения отбора роняет ответ о заказах",
     [("api_server", "handle_active_order", "        except Exception as e:                     # noqa: BLE001\n",
       "        except ZeroDivisionError as e:\n")]),
    # ── допуск без заказа ──
    ("допуск без заказа: мост магазин не спрашивает",
     [("dr_ambar_auth", "install_dr_routes", "(await orders_for(body[\"accounts\"], rehearsal=rehearsal, free=free)).items()]}",
       "(await orders_for(body[\"accounts\"], rehearsal=rehearsal)).items()]}")]),
    ("допуск без заказа: магазин его мосту не передаёт",
     [("api_server", "build_app", "allow=_dr_allowed, rehearsal=_dr_rehearsal, free=_dr_free,", "allow=_dr_allowed, rehearsal=_dr_rehearsal,")]),
    ("допуск без заказа — у всех клиентов",
     [("api_server", "_dr_free", "    return uid in _DR_FREE_IDS\n", "    return True\n")]),
    ("допуск без заказа пропадает, когда турнир открыт всем",
     [("api_server", "_dr_free", "    return uid in _DR_FREE_IDS\n", "    return not _GAME_ALL and uid in _DR_FREE_IDS\n")]),
    ("допуск без заказа сдвигается на каждой сверке",
     [("dr_ambar_auth", "orders_for", "result[key].append(_free_row(start))", "result[key].append(_free_row(now))")]),
    ("допуск без заказа даёт право на приз",
     [("dr_ambar_auth", "_free_row",
       "\"completedAt\": None,\n            \"amountFils\": MIN_FILS, \"paid\": False, \"paidFils\": 0,",
       "\"completedAt\": start,\n            \"amountFils\": MIN_FILS, \"paid\": True, \"paidFils\": MIN_FILS,"),
      ("dr_ambar_auth", "has_fulfilled_order", "orders_for([account], session=session)",
       "orders_for([account], session=session, free=lambda a: asyncio.sleep(0, True))")]),
    # ── одна попытка — один заказ ──
    ("повтор попытки не узнаётся",
     [("api_server", "handle_create_order", "            again = await _order_try_seen(*key)\n", "            again = None\n")]),
    ("ключ попытки на заказ не пишется",
     [("api_server", "_finalize_accepted_order", "    if _order_try_ok(src.get(\"client_req\")):\n", "    if False:\n")]),
    ("одновременные запросы с одним ключом идут не по одному",
     [("api_server", "handle_create_order", "    slot = _order_try_locks.setdefault(key, [asyncio.Lock(), 0])\n",
       "    slot = [asyncio.Lock(), 0]\n")]),
    ("отменённый заказ считается повтором",
     [("api_server", "_order_try_seen", "    if not o or o.get(\"status\") in _ORDER_TRY_GONE:\n", "    if not o:\n")]),
    ("ключ попытки действует без срока",
     [("api_server", "_order_try_seen", "    if not -60 <= age <= _ORDER_TRY_TTL:\n", "    if False:\n")]),
    ("по чужому ключу отдаётся чужой заказ",
     [("db", "get_order_by_client_req", "{\"customer_id\": customer_id, \"client_req\": client_req}", "{\"client_req\": client_req}")]),
    ("ключом считается что угодно",
     [("api_server", "_order_try_ok", "bool(_ORDER_TRY_RE.fullmatch(key))", "bool(key)")]),
    ("повтор теряет «нужна проверка клиента»",
     [("api_server", "_order_try_seen", "bool(o.get(\"pending_verification\"))", "False")]),
    ("повтор тест-заказа отвечает как обычный",
     [("api_server", "_order_try_seen", "\"test\": bool(o.get(\"test\")),", "\"test\": False,")]),
    ("история клиента отдаёт ключ попытки",
     [("api_server", "handle_orders", "\"dr_payment_review\", \"dr_crypto_test\", \"client_req\"):", "\"dr_payment_review\", \"dr_crypto_test\"):")]),
    ("замки попыток копятся",
     [("api_server", "handle_create_order", "            _order_try_locks.pop(key, None)\n", "            pass\n")]),
    ("страница: ключ попытки с заказом не уходит",
     [("страница", None, "  payload.client_req=_orderTryKey(payload);\n\n  // The paid", "\n  // The paid")]),
    ("страница: принятый заказ ключ не снимает",
     [("страница", None, "      const id=res.order_id;\n      _orderTryDone();\n", "      const id=res.order_id;\n")]),
    ("страница: ключ не зависит от заказа",
     [("страница", None, "if(!t||t.sig!==sig||typeof", "if(!t||typeof")]),
    ("страница: ключ без срока",
     [("страница", None, "||!(age>=0&&age<900000)){", "){")]),
    ("страница: ключ в память телефона не пишется",
     [("страница", None, "    try{localStorage.setItem('ambar_order_try',JSON.stringify(t));}catch(e){}\n", "")]),
    ("страница: «Эмуляция» уходит без ключа",
     [("страница", None, "    payload.client_req=_orderTryKey(payload);\n    cremuSubmit(", "    cremuSubmit(")]),
    ("страница: принятый заказ «Эмуляции» ключ не снимает",
     [("страница", None, "      const oid=res.order_id||ctx.oid;\n      _orderTryDone();\n", "      const oid=res.order_id||ctx.oid;\n")]),
    # ── подсказка и приглашение: правила модулей (поведение проверено проходом на стенде) ──
    ("подсказка: заставка магазина накрытием не считается",
     [("модуль:promo.mjs", None, "covered=!!splash?.isConnected||blockers.some(", "covered=blockers.some(")]),
    ("подсказка: уход заставки отсчёт не будит",
     [("модуль:promo.mjs", None, "  splashGone?.observe(splash.parentNode,{childList:true});\n", "")]),
    ("приглашение ложится поверх уведомления магазина",
     [("модуль:store.mjs", None, "if(toast?.classList.contains('show')){noticeHeld=true;notice.hidden=true;return}", "")]),
    ("приглашение за уведомлением магазина не следит",
     [("модуль:store.mjs", None, "  const toastWatch=toast?new MutationObserver(present):null;\n", "  const toastWatch=null;\n")]),
    ("приглашение выходит, не дожидаясь ухода уведомления",
     [("модуль:store.mjs", None, "if(noticeHeld)noticeGap=setTimeout(show,340);else show();", "show();")]),
    ("приглашение, закрытое пока уведомление уезжает, всё равно выходит",
     [("модуль:store.mjs", None, "clearTimeout(noticeTimer);clearTimeout(noticeGap);noticeHeld=false;notice.hidden=true;invitation?.destroy();",
       "clearTimeout(noticeTimer);noticeHeld=false;notice.hidden=true;invitation?.destroy();")]),
    ("приглашение после уведомления висит без срока",
     [("модуль:store.mjs", None, "notice.hidden=false;noticeTimer=setTimeout(dismiss,8500)};", "notice.hidden=false};")]),
    ("наблюдатели при разборе витрины остаются",
     [("модуль:store.mjs", None, "listeners.abort();toastWatch?.disconnect();", "listeners.abort();")]),
    # ── друзья ──
    ("друг: засчитан и давний клиент, пришедший по ссылке",
     [("bot", "cmd_start", "            if existing is None:\n                user_fields[\"referred_new\"] = True\n",
       "            user_fields[\"referred_new\"] = True\n")]),
    ("друг: метки нового человека нет", [("bot", "cmd_start", "                user_fields[\"referred_new\"] = True\n", "                pass\n")]),
    ("друг: запуск приложения не отмечен", [("api_server", "handle_me", "            await db.friend_opened(uid)\n", "            pass\n")]),
    ("друг: заблокированный засчитан",
     [("api_server", "handle_me", " and not user_doc.get(\"ref_opened_at\") and not banned:", " and not user_doc.get(\"ref_opened_at\"):")]),
    ("друг: сбой записи запуска роняет ответ приложению",
     [("api_server", "handle_me", "    except Exception as e:                               # noqa: BLE001\n        log.warning(f\"[турнир]",
       "    except ZeroDivisionError as e:\n        log.warning(f\"[турнир]")]),
    ("друг: засчитан, не открыв приложение",
     [("db", "friends_opened", "\"referred_new\": True,\n                                  \"ref_opened_at\": {\"$exists\": True}}", "\"referred_new\": True}")]),
    ("друг: каждый запуск — как первый",
     [("db", "friend_opened", "\"referred_new\": True, \"ref_opened_at\": {\"$exists\": False}}", "\"referred_new\": True}")]),
    ("друг: одна попытка вместо пяти", [("api_server", "_dr_bonus", "n * RUNS_PER_FRIEND", "n")]),
    ("друзья: мост их турниру не отдаёт", [("dr_ambar_auth", "install_dr_routes", "                if friends is not None:\n", "                if False:\n")]),
    ("друзья: сбой счёта роняет допуск",
     [("dr_ambar_auth", "install_dr_routes", "                    except Exception as exc:\n                        LOG.warning(\"Tournament invites",
       "                    except ZeroDivisionError as exc:\n                        LOG.warning(\"Tournament invites")]),
    ("друзья: сбой счёта выдан за ноль",
     [("dr_ambar_auth", "install_dr_routes", "                        LOG.warning(\"Tournament invites unavailable (%s)\", type(exc).__name__)\n",
       "                        for p in result[\"players\"]: p[\"bonus\"] = 0\n")]),
    ("друзья: магазин мосту их не считает",
     [("api_server", "build_app", "friends=_dr_bonus, notices=dr_notices.deliver)", "notices=dr_notices.deliver)")]),
    # ── сообщения: текст, язык, кнопка ──
    ("сообщения: магазин новостей от турнира не берёт",
     [("api_server", "build_app", "friends=_dr_bonus, notices=dr_notices.deliver)", "friends=_dr_bonus)")]),
    ("сообщения: первый, вылетевший из тройки, — «Дон Периньон ускользает»",
     [("dr_notices", "message", "        if item[\"was\"] <= 3 < place:\n", "        if 1 < item[\"was\"] <= 3 < place:\n")]),
    ("сообщения: четвёртый «выпал из тройки»",
     [("dr_notices", "message", "        if item[\"was\"] <= 3 < place:\n", "        if item[\"was\"] <= 4 < place:\n")]),
    ("сообщения: второму — как первому", [("dr_notices", "message", "        elif item[\"was\"] == 1:\n", "        elif item[\"was\"] <= 2:\n")]),
    ("сообщения: ник уходит разметкой",
     [("dr_notices", "message", "f\"{escape(nick) if nick else 'Another player'} scored", "f\"{nick if nick else 'Another player'} scored")]),
    ("сообщения: «111st»", [("dr_notices", "_th", "\"th\" if 10 < n % 100 < 20 else ", "")]),
    ("сообщения: «21 игроков»", [("dr_notices", "_ru", "one if n % 10 == 1 else", "one if n == 1 else")]),
    ("сообщения: последний день не узнан", [("dr_notices", "message", "        if item[\"last\"]:\n", "        if False:\n")]),
    ("сообщения: попыток нет, а кнопка — «Вернуть место»", [("dr_notices", "message", "        if left:\n", "        if True:\n")]),
    ("сообщения: ссылка другу без имени пригласившего",
     [("dr_notices", "message", "?start=ref_' + item['account'], safe='')", "?start=ref_', safe='')")]),
    ("сообщения: кнопка турнир не открывает",
     [("dr_notices", "message", "\"Take it back\", CUP_LINK)", "\"Take it back\", f\"https://t.me/{BOT}\")")]),
    ("сообщения: всем по-русски", [("dr_notices", "deliver", "message(item, _bucket(user))", "message(item, \"ru\")")]),
    # ── сообщения: отправка ──
    ("отправка: повтор новости уходит второй раз",
     [("dr_notices", "deliver", " or not await _claim(uid, kind, key):", " or not await _claim(uid, kind, key) and False:")]),
    ("отправка: не ушло — и больше не пробуем",
     [("dr_notices", "deliver", "{\"$unset\": {f\"dr_told.{kind}\": \"\"}}", "{\"$set\": {f\"dr_told.{kind}\": key}}")]),
    ("отправка: Telegram просит подождать, а мы шлём дальше", [("dr_notices", "deliver", "                wait = True\n", "                wait = False\n")]),
    ("отправка: заблокированному у нас", [("dr_notices", "deliver", "if not user or await db.is_banned(uid) or", "if not user or")]),
    ("отправка: ночью со звуком", [("dr_notices", "deliver", "\"disable_notification\": silent,", "\"disable_notification\": False,")]),
    ("отправка: ночь не по Дубаю", [("dr_notices", "deliver", "(time.time() + 4 * 3600)", "time.time()")]),
    ("отправка: срок на пачку не смотрим", [("dr_notices", "deliver", "if wait or time.monotonic() > till:", "if wait:")]),
    ("отправка: на неушедшее отвечаем «ушло»", [("dr_notices", "deliver", "done.append(how != \"later\")", "done.append(True)")]),
    ("отправка: кривая новость проходит", [("dr_notices", "deliver", "    for item in items:\n        _check(item)\n", "")]),
    ("отправка: базы нет, а отвечаем «ушло»",
     [("dr_notices", "deliver", "        raise RuntimeError(\"User store unavailable\")\n", "        return [True] * len(items)\n")]),
    ("Telegram: бота остановили — шлём вечно", [("dr_notices", "_send", "    return \"gone\"\n", "    return \"later\"\n")]),
    ("Telegram: «подождите» принято за отправленное", [("dr_notices", "_send", "why == \"flood\" or ", "")]),
    ("Telegram: их сбой принят за отправленное", [("dr_notices", "_send", " or int(res.get(\"error_code\") or 0) >= 500:", ":")]),
    ("Telegram: нет связи — принято за отправленное",
     [("dr_notices", "_send", "        return \"later\"\n    except (aiohttp.ClientError", "        return \"lost\"\n    except (aiohttp.ClientError")]),
    ("Telegram: ответа не дождались — шлём второй раз",
     [("dr_notices", "_send", "        return \"lost\"\n    if not isinstance", "        return \"later\"\n    if not isinstance")]),
    # ── «Пригласить друга» на странице и вход из сообщения ──
    ("страница: из турнира уходит текст профиля", [("страница", None, "const text=cup?(lang", "const text=false?(lang")]),
    ("страница: игра зовёт друга текстом профиля", [("страница", None, "invite:()=>shareInvite(true)", "invite:()=>shareInvite()")]),
    ("страница: кнопка сообщения турнир не открывает",
     [("страница", None, "  if(tg?.initDataUnsafe?.start_param==='cup'&&el('verify-wall').style.display!=='flex')window.ambarDeliveryRun.open();\n", "")]),
    ("страница: турнир открывается при каждом запуске",
     [("страница", None, "  if(tg?.initDataUnsafe?.start_param==='cup'&&el('verify-wall').style.display!=='flex')window.ambarDeliveryRun.open();\n", "  window.ambarDeliveryRun.open();\n")]),
    ("страница: турнир из сообщения открывается поверх экрана верификации",
     [("страница", None, "==='cup'&&el('verify-wall').style.display!=='flex')", "==='cup')")]),
    ("страница: турнир из сообщения обрывает заставку", [("стили", None, "#ban-check-blocker~#dr-stage{z-index:99997}", "")]),
    ("витрина приглашение игре не отдаёт", [("модуль:store.mjs", None, "{...bridge,invite:shop.invite,destroy", "{...bridge,destroy")]),
    ("игра: «Пригласить друга» висит всегда", [("модуль:game.mjs", None, "inviteBtn=()=>outOfRuns()&&bridge.invite?", "inviteBtn=()=>bridge.invite?")]),
    ("игра: «Пригласить друга» не выходит", [("модуль:game.mjs", None, "inviteBtn=()=>outOfRuns()&&bridge.invite?", "inviteBtn=()=>false?")]),
    ("игра: золотых кнопок две", [("модуль:game.mjs", None, "!canPlay()||outOfRuns()&&!bridge.invite)", "!canPlay()||outOfRuns())")]),
    ("игра: «Осталось 13 из 10»", [("модуль:game.mjs", None, "q.bonus?t(`Ещё", "false?t(`Ещё")]),
    ("счётчик: попытки за друзей в число не вошли", [("модуль:game.mjs", None, ":extra?count.remaining:", ":extra?left:")]),
    ("счётчик: делений за друзей нет", [("модуль:game.mjs", None, "limit+(active?Math.min(extra,30):0)", "limit")]),
    ("счётчик: не сказано, сколько из них за друзей", [("модуль:game.mjs", None, "const gift=active&&extra?", "const gift=false?")]),
    ("счётчик: потраченные дневные за попытками друзей не видны",
     [("модуль:game.mjs", None, "(canPlay()||count.remaining-extra<limit)", "(canPlay()||count.remaining<limit)")]),
    ("правила: строки о друзьях нет", [("модуль:game.mjs", None, "t('+5 попыток за друга','+5 runs for a friend')", "t('За друга','For a friend')")]),
]


async def main():
    await прогон()
    await узел_турнира()
    eq("Я1 наружу тест не ходил: запросов не на этот компьютер", НАРУЖУ, [])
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
    eq("К3 и в прогонах порч наружу ни одного запроса", НАРУЖУ, [])
    if FAIL:
        print(f"\nПРОВАЛЫ ({len(FAIL)}): {FAIL}")
        return 1
    print(f"\nВСЁ СОШЛОСЬ — пунктов {основных + 3} (из них порч {len(ПОРЧИ)}, все пойманы)")
    return 0


sys.exit(asyncio.run(main()))
