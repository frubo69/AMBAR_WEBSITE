"""«Районы» как учёт всего: сервер (пакет AMBAR-HUB, 1 янв 2027).

Настоящее приложение (api_server.build_app) на базе в памяти, вход — настоящей
подписью телеграма, всё по HTTP. Часы стоят на вечере 17 марта 2027: сроки и
оплаты считаются от дня, а первого числа просроченного за месяц ещё не бывает.
Люди, машины, номера и деньги выдуманы, наружу не уходит ничего.

  А. вход в раздел, состояние одним ответом, негодные запросы, базы нет;
  Б. журнал: правка и возврат, повтор запроса, чужая правка раньше, всё или ничего;
  В. сроки; Г. телефоны и линии районов; Д. вещи;
  Е. люди: перестановки, пять ролей, занятое имя, возврат нового человека;
  Ж. машины: водитель, обмен, пробег и осмотр по желанию, ремонт, удаление;
  З. аренда: рентакары, договоры, возврат машины, связь со статьями «Финансов»;
  И. вход в приложение: ссылка, отзыв, закрыть, новый телефон, трекер, ученик → водитель;
     кода и ссылки нет ни в журнале, ни в сохранённых ответах, ни в логе;
  К. CHECK: «Сроки» и «Оплаты аренды»; Л. «По районам»: те же деньги, что в «Финансах»;
  М. снимки осмотров; Н. журнал пробега и оплаты рентакарам; О. вписанные в «Зарплаты»
     руками; Р. тест-район и трекер старшего;
  П. порчи: каждая ломает одно правило сервера. Испорченный файл лежит в своей папке и
     подменяет настоящий в отдельном процессе; поймана — только если провален пункт,
     а не упал сам прогон.

    python3 tools/test_hub_api.py [--без-порч] [--часть=АБ] [--порча=слово из названия]
"""
import asyncio, base64, datetime as _время, hashlib, hmac, json, os, re, subprocess, sys, tempfile, time, urllib.parse, uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime as _dt, timedelta, timezone
from pathlib import Path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
if os.environ.get("HUB_TEST_BROKEN"):                              # испорченные файлы — раньше настоящих
    sys.path.insert(0, os.environ["HUB_TEST_BROKEN"])
import dotenv, dotenv.main                                         # noqa: E402
dotenv.load_dotenv = dotenv.main.load_dotenv = lambda *a, **k: False       # имена и ключи из .env тесту не нужны
for _k in ("AMBAR_DEVICE_IDS", "AMBAR_TEST_IDS", "AMBAR_TEST_OPERATOR_IDS", "PROMO_BOT_TOKEN", "AMBAR_GEO_BOT_TOKEN",
           "AMBAR_TEST_DRIVER_IDS", "AMBAR_DRIVER_IDS", "CALL_KEY_ALIASES", "AMBAR_OFFICE_ANCHORS", "AMBAR_ADMIN_IDS"):
    os.environ[_k] = ""
Т_ВОД, Т_ОПЕР, Т_STAR = "333:drv", "444:op", "555:own"
ЛИНИИ = {"jvc": ("001", "+971000000001"), "bbay": ("002_1", "+971000000002"), "silicon": ("003", "+971000000003"),
         "alguses": ("004", "+971000000004"), "tecom": ("005", "+971000000005")}     # кода 00 не бывает
os.environ.update(MONGO_URI="", BOT_TOKEN="111:test", SUPPORT_BOT_TOKEN="222:test", DRIVER_BOT_TOKEN=Т_ВОД,
                  OPERATOR_BOT_TOKEN=Т_ОПЕР, AMBAR_OWNER_BOT_TOKEN=Т_STAR, AMBAR_OWNER_IDS="700001", AMBAR_MANAGER_IDS="700002",
                  AMBAR_STAR_NAMES="700001:AMBAR,700002:Старший", AMBAR_SENIOR_STAR_IDS="Старший:700002",
                  OPERATOR_IDS="700501,700502,700503,700601,700700", AMBAR_OPERATOR_IDS="700501:Олеся,700502:Жанна,700503:Мирон",
                  AMBAR_OFFICE_PHONES="|".join(f"{o}:{lbl}={n}" for o, (lbl, n) in ЛИНИИ.items()), AMBAR_TRACK_HOST="track.test",
                  DRIVER_BOT_USERNAME="test_driver_bot", OPERATOR_BOT_USERNAME="test_op_bot", DRIVER_WEBAPP_URL="https://x.test/driver",
                  OPERATOR_WEBAPP_URL="https://x.test/operator", OWNER_WEBAPP_URL="https://x.test/owner")
import logging                                                     # noqa: E402
from aiohttp.test_utils import TestClient, TestServer              # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402

# ── часы ─────────────────────────────────────────────────────────────
ДУБАЙ = timezone(timedelta(hours=4))
СЕЙЧАС, _СТАРТ = _dt(2027, 3, 17, 20, 0, tzinfo=ДУБАЙ), time.monotonic()
ДЕНЬ, СУТКИ = "2027-03-17", [0]


class _Дата(type):
    def __instancecheck__(cls, x):
        return isinstance(x, _dt)


class Часы(_dt, metaclass=_Дата):
    """Настоящие часы, переставленные на СЕЙЧАС (и на СУТКИ дней вперёд)."""
    @classmethod
    def now(cls, tz=None):
        t = СЕЙЧАС + timedelta(days=СУТКИ[0], seconds=time.monotonic() - _СТАРТ)
        return t.astimezone(tz) if tz else t.astimezone().replace(tzinfo=None)

    @classmethod
    def utcnow(cls):
        return cls.now(timezone.utc).replace(tzinfo=None)


def д(n):
    """День n суток назад."""
    return (_dt.strptime(ДЕНЬ, "%Y-%m-%d") - timedelta(days=n)).strftime("%Y-%m-%d")


_время.datetime = Часы
import config_offices as co                                        # noqa: E402
for _o in co.OFFICES:
    _o["name"] = "•" * 5                                           # названий районов в тестах нет
co.OFFICE_NAMES.update({o["id"]: o["name"] for o in co.OFFICES})
import config_staff as staff                                       # noqa: E402
import api_server, db, drv_gone, hub_core as core, hub_routes, hub_state as state      # noqa: E402
import driver_bot, op_access, operator_bot, operator_routes, owner_routes, stock_alerts     # noqa: E402

СОСТАВ = [{"district": "jvc", "operator": "Олеся", "drivers": ["Артём", "Богдан"]},
          {"district": "bbay", "operator": "Олеся", "drivers": ["Виктор", "Глеб", "Остап"]},
          {"district": "silicon", "operator": "Жанна", "drivers": ["Денис", "Захар"]},
          {"district": "alguses", "operator": "Мирон", "drivers": ["Игнат"]},
          {"district": "tecom", "operator": "Мирон", "drivers": ["Лев"]}]
ЛЮДИ = {"владелец": (700001, Т_STAR), "старший": (700002, Т_STAR), "чужой": (700999, Т_STAR), "олеся": (700501, Т_ОПЕР),
        "артём": (700801, Т_ВОД)}
АККАУНТЫ = [700001, 700002, *range(700501, 700504), 700601, 700700, *range(700801, 700820), 700901, 700902, 700903]
FAIL, ВСЕГО, ТИХО, КЛ, БОТ = [], [0], [False], [None], []


class Пусто(dict):
    """Чего в ответе нет — пусто, а не обрыв: порча должна провалить пункт."""
    def __missing__(self, k):
        return Пусто()


class Ряд(list):
    def __getitem__(self, i):
        try:
            return super().__getitem__(i)
        except IndexError:
            return Пусто()


def мягко(x):
    if isinstance(x, dict):
        return Пусто({k: мягко(v) for k, v in x.items()})
    return Ряд(мягко(v) for v in x) if isinstance(x, list) else x


class _Журнал(logging.Handler):
    def __init__(self):
        super().__init__()
        self.строки = []

    def emit(self, r):
        self.строки.append(r.getMessage())


ЖУРНАЛ = _Журнал()
logging.getLogger().handlers[:] = [ЖУРНАЛ]
logging.getLogger().setLevel(logging.INFO)


def eq(имя, дали, ждём):
    ок = дали == ждём
    if not ТИХО[0]:
        ВСЕГО[0] += 1
        print(("  ok  " if ок else "  FAIL") + f" {имя}" + ("" if ок else f":\n        дали {дали!r}\n        ждём {ждём!r}"))
    if not ок:
        FAIL.append(имя)


def раздел(t):
    if not ТИХО[0]:
        print("\n" + t)


# ── подпись и запросы ─────────────────────────────────────────────────────
def шапка(кто):
    uid, токен = ЛЮДИ[кто]
    p = {"auth_date": str(int(time.time())), "user": json.dumps({"id": uid, "first_name": "Аккаунт " + кто})}
    ключ = hmac.new(b"WebAppData", токен.encode(), hashlib.sha256).digest()
    p["hash"] = hmac.new(ключ, "\n".join(f"{k}={v}" for k, v in sorted(p.items())).encode(), hashlib.sha256).hexdigest()
    return {"Authorization": "tma " + urllib.parse.urlencode(p)}


async def зови(путь, тело=None, кто="владелец", корень="/api/owner/hub"):
    """(код, ответ). тело — POST, без него — GET."""
    h = шапка(кто) if кто else {}
    r = await (КЛ[0].get(корень + путь, headers=h) if тело is None else КЛ[0].post(корень + путь, json=тело, headers=h))
    async with r:
        сырое = await r.read()
        try:
            return r.status, мягко(json.loads(сырое))
        except ValueError:
            return r.status, Пусто(сырое=сырое, вид=r.headers.get("Content-Type"))


async def вид(кто="владелец"):
    return (await зови("", кто=кто))[1]


async def дело(op, *, кто="владелец", видел=None, ключ="", **args):
    """Одно действие. Ответ с кодом в поле «код»."""
    видел = (await вид(кто))["ver"] if видел is None else видел
    код, d = await зови("/op", {"op": op, "args": {k.rstrip("_"): v for k, v in args.items()}, "seen": видел,
                                "op_id": ключ or uuid.uuid4().hex}, кто)
    d["код"] = код
    d["open"] = d["open"] or Ряд()
    return d


async def назад(r, кто="владелец", ключ=""):
    код, d = await зови("/undo", {"id": r["event"]["id"], "op_id": ключ or uuid.uuid4().hex}, кто)
    d["код"] = код
    return d


def отказ(r):
    """Отказ одной строкой: код, причина, поле."""
    return f"{r['код']} {r['error']}" + (f" @{r['at']}" if r.get("at") else "")


# ── что лежит в базе ────────────────────────────────────────────────────────
КОЛЛ = ("cars", "car_repairs", "car_intakes", "staff_visas", "driver_map", "staff_map", "drivers", "fin_people", "hub_phones",
        "hub_items", "hub_docs", "hub_rents", "hub_contracts", "hub_exams", "hub_lines", "hub_cars_off", "hub_drives")
НЕ_СУТЬ = {"_id", "at", "by", "created", "created_at", "created_by", "edited_at", "edited_by", "rent_at", "rent_by",
           "ours_phone_by", "code_by"}


def _чисто(x):
    if isinstance(x, dict):
        d = {str(k): _чисто(v) for k, v in x.items() if k not in НЕ_СУТЬ}
        return {k: v for k, v in sorted(d.items()) if v not in (None, "", False, [], {})}
    return [_чисто(v) for v in x] if isinstance(x, (list, tuple)) else str(x) if isinstance(x, _dt) else x


async def база():
    return {c: {str(x["_id"]) if c != "drivers" else x["name"]: _чисто(x) for x in await db._db[c].find({}).to_list(None)} for c in КОЛЛ}


def разница(a, b):
    return [(c, i, a[c].get(i), b[c].get(i)) for c in КОЛЛ for i in sorted(set(a[c]) | set(b[c])) if a[c].get(i) != b[c].get(i)]


async def круг(имя, op, текст, возврат, **args):
    """Сделать, прочитать строку истории, вернуть — и в базе всё как было."""
    было = await база()
    r = await дело(op, **args)
    eq(имя, (r["event"]["text"] or отказ(r)).replace("\u00a0", " "), текст)
    стало = await база()
    u = await назад(r)
    eq(имя + " · «Вернуть»", (u["event"]["text"] or отказ(u)).replace("\u00a0", " "), "Возврат · " + возврат)
    eq(имя + " · в базе записано и снято", (bool(разница(было, стало)), разница(было, await база())), (True, []))
    return r


async def нельзя(имя, ждём, op, **args):
    """Отказ — и ничего не записано."""
    было = await база()
    r = await дело(op, **args)
    eq(имя, (отказ(r), разница(было, await база())), (ждём, []))
    return r


# ── мир ───────────────────────────────────────────────────────────
async def _tg_send(token, chat_id, text, parse_mode="Markdown", reply_markup=None, reply_to_message_id=None):
    БОТ.append({"bot": token, "chat": chat_id, "text": text})
    return {"ok": True, "result": {"message_id": 9000 + len(БОТ)}}


async def _никому(*a, **k):
    return []


def состав():
    """Расстановка из кода — выдуманная, списки — как после запуска службы."""
    staff.DISTRICT_STAFF[:] = [dict(s, drivers=list(s["drivers"])) for s in СОСТАВ]
    staff.SENIOR_OPERATORS[:] = [{"id": "savva", "name": "Савва", "telegram_id": 700700}]
    staff.SENIOR_BY_TG, staff.SENIOR_IDS = {700700: staff.SENIOR_OPERATORS[0]}, (700700,)
    staff.DEVICES[:] = [{"id": "tablet", "name": "Планшет операторов", "telegram_id": 700601}]
    staff.DEVICE_BY_TG.clear(); staff.DEVICE_BY_TG.update({700601: staff.DEVICES[0]})
    staff.DISPLAY_NAMES.clear(); staff.DISPLAY_NAMES.update({700001: "AMBAR", 700002: "Старший"})
    staff._BASE_OPERATOR = {s["district"]: s["operator"] for s in СОСТАВ}
    staff._BASE_DRIVERS = {s["district"]: list(s["drivers"]) for s in СОСТАВ}
    staff._BASE_DRIVER_AT = {n: s["district"] for s in СОСТАВ for n in s["drivers"]}
    staff._CODE_DRIVERS, staff._CODE_DRIVER_AT = {k: list(v) for k, v in staff._BASE_DRIVERS.items()}, dict(staff._BASE_DRIVER_AT)
    staff._ENV_DRIVER_IDS = {}
    for d, v in ((staff.DISTRICT_OPERATOR, staff._BASE_OPERATOR), (staff.DISTRICT_DRIVERS, staff._BASE_DRIVERS),
                 (staff._ALL_DRIVERS, staff._BASE_DRIVERS)):
        d.clear(); d.update({k: (list(x) if isinstance(x, list) else x) for k, x in v.items()})
    staff.NEW_OPERATORS.clear(); op_access.ADDED.clear(); op_access.CLOSED.clear(); co.LINE_OVER.clear()
    staff.OPERATOR_BY_ID.clear(); staff.OPERATOR_BY_ID.update({700501: "Олеся", 700502: "Жанна", 700503: "Мирон"})
    op_access.IDS[:] = op_access._env()
    operator_routes.OPERATOR_IDS = api_server.OPERATOR_IDS = op_access.IDS


МАШИНЫ = [("car_1", "Kia Sportage", "белый", "K 40117", "Артём", "Рент 1"), ("car_2", "Nissan Kicks", "серый", "K 40218", "Богдан", "Рент 1"),
          ("car_3", "Hyundai Creta", "чёрный", "M 51309", "Виктор", "Рент 2"), ("car_4", "Toyota Corolla", "белый", "M 51410", "Глеб", ""),
          ("car_5", "Mitsubishi ASX", "красный", "R 62501", "Денис", "Рент 2"), ("car_6", "MG ZS", "чёрный", "W 95309", "Остап", ""),
          ("car_7", "Renault Duster", "бежевый", "T 84107", "", "")]


async def мир():
    """Чистая база с одним и тем же вечером и приложение на ней."""
    СУТКИ[0] = 0
    db._db = D = AsyncMongoMockClient()["hub_test"]
    db._ORDERS_WIN.clear()
    db._ORDERS_CACHE["docs"] = None
    core._READY["at"] = None
    состав()
    БОТ.clear(); ЖУРНАЛ.строки.clear()
    now = Часы.now(timezone.utc)
    for i, (oid, n) in enumerate([(s["district"], n) for s in СОСТАВ for n in s["drivers"]]):
        doc = {"name": n, "district": oid, "created_at": now - timedelta(days=200), "code": None, "telegram_id": 700801 + i}
        if n == "Игнат":
            doc["telegram_id"] = None
        if n == "Лев":                                             # ссылка выдана два дня назад, не вошёл
            doc.update(telegram_id=None, code="LEVCODE2", code_at=now - timedelta(days=2))
        if n == "Глеб":
            doc.update(ours_phone=True, ours_phone_at=now - timedelta(days=37), ours_phone_by=700001)
        await D.drivers.insert_one(doc)
    for n, role in (("Старший", "senior"), ("Савва", "senior"), ("Олеся", "operator"), ("Жанна", "operator"), ("Мирон", "operator"),
                    *((n, "driver") for s in СОСТАВ for n in s["drivers"] if n != "Остап")):
        await db.fin_person_set(n, {"role": role, "work": [{"from": "2026-02-10", "to": ""}], "hidden": False, "manual": False})
    await db.fin_person_set("Остап", {"role": "driver", "work": [{"from": "2026-02-10", "to": д(12)}], "hidden": False, "manual": False})
    await db.fin_person_set("Тимур", {"role": "trainee", "work": [{"from": д(4), "to": "", "tr": True}], "hidden": False, "manual": True,
                                      "trainee": {"mentor": "Денис", "district": "", "since": д(4)}})
    for i, (cid, m, c, p, who, rent) in enumerate(МАШИНЫ):
        await D.cars.insert_one({"_id": cid, "model": m, "color": c, "plate": p, "driver": who, "by": 1, "at": now - timedelta(days=40 + i),
                                 "created_at": now - timedelta(days=100), **({"rent": rent} if rent else {}), **({"own": True} if cid == "car_7" else {})})
        if who and who != "Остап":
            for back, km in ((32, 48000), (2, 50000)):
                at = now - timedelta(days=back)
                await D.car_intakes.insert_one({"_id": f"{who}:{cid}:{back}", "driver": who, "at": at, "car_id": cid, "plate": p, "model": m,
                                                "color": c, "km": km + i * 1000, "photo": True, "thumb": "data:x", "why": "month", "day": д(back)})
    out = now - timedelta(days=3)
    await D.car_repairs.insert_one({"_id": "car_5:x", "car_id": "car_5", "plate": "R 62501", "model": "Mitsubishi ASX", "color": "красный",
                                    "driver": "Денис", "out_at": out, "out_by": "Денис", "out_km": 54010, "out_reading": "", "note": "Стук",
                                    "back_at": None})
    await D.cars.update_one({"_id": "car_5"}, {"$set": {"repair": {"at": out.isoformat(), "by": "Денис", "km": 54010, "note": "Стук"}}})
    for n, back, abroad in (("Артём", 2, False), ("Виктор", -3, False), ("Олеся", -9, False), ("Денис", -6, False), ("Богдан", -41, False),
                            ("Захар", -5, True), ("Остап", -1, False)):
        await db.visa_set(n, {"until": д(back), "abroad": abroad, "note": "", "by": "Старший"})
    await D.staff_visas.update_one({"_id": "Денис"}, {"$set": {"remind": 7, "remind_by": "Старший"}})
    for i, (n, план, nxt) in enumerate((("Рент 1", 9000, "2027-03-07"), ("Рент 2", 12000, ДЕНЬ), ("Рент 3", 8000, "2027-03-22"),
                                        ("Рент 4", 7000, "2027-03-10"))):
        await D.fin_budget_lines.insert_one({"_id": f"L{i + 1}", "month": "2027-03", "due": 0, "note": "", "cur": "AED", "period": 1, "next": nxt,
                                             "span": 0, "ord": i, "plan": план, "kind": "", "group": "car", "name": n})
    await D.fin_budget_lines.insert_one({"_id": "LB", "month": "2027-03", "due": 0, "note": "", "cur": "AED", "period": 1, "next": "", "span": 0,
                                         "ord": 9, "plan": 9000, "kind": "", "group": "auto", "name": "Бензин"})
    for eid, lid, сумма, back, ещё in (("e1", "L4", 7000, 7, {"comment": "за март"}), ("e2", "LB", 120, 1, {"car": "car_1"}),
                                       ("e3", "LB", 80, 2, {"car": "car_1"}), ("e4", "LB", 50, 3, {}),
                                       ("e5", "L2", 3000, 6, {"deposit": True, "comment": "залог"})):
        await D.fin_entries.insert_one({"_id": eid, "day": д(back), "book": "rp", "amount": сумма, "who": "", "line": lid, "kind": "",
                                        "by": "Старший", "at": now - timedelta(days=back), "comment": "", **ещё})
    утро = now - timedelta(hours=8)
    await D.shift_opens.insert_one({"_id": "*:gate", "since": д(60), "day": д(60), "district": "*"})
    for oid, op, crew in (("jvc", "Олеся", {"Артём": True, "Богдан": False}), ("bbay", "Олеся", {"Виктор": True, "Глеб": True}),
                          ("alguses", "Мирон", {"Игнат": True})):
        await D.shift_opens.insert_one({"_id": f"{ДЕНЬ}:{oid}", "day": ДЕНЬ, "district": oid, "operator": op, "by_name": op, "opened_at": утро,
                                        "drivers": crew})
    await D.shift_days.insert_one({"_id": f"{ДЕНЬ}:alguses", "day": ДЕНЬ, "district": "alguses", "operator": "Мирон", "by_name": "Мирон",
                                   "closed_at": now - timedelta(minutes=20), "orders": 1, "revenue": 0, "open": 0})
    for n, oid, работает, вышел in (("Артём", "jvc", True, True), ("Богдан", "jvc", False, False), ("Виктор", "bbay", True, True),
                                    ("Глеб", "bbay", True, False), ("Денис", "silicon", True, False), ("Игнат", "alguses", True, True)):
        await D.driver_days.insert_one({"_id": f"{ДЕНЬ}:{n}", "day": ДЕНЬ, "driver": n, "working": работает, "district": oid, "extras": [],
                                        **({"shift_open_at": утро + timedelta(minutes=10)} if вышел else {})})
    await db.geo_lock_set("Захар", now - timedelta(hours=1), "off")
    await заказы(D, now)
    app = api_server.build_app()
    app.on_startup.clear(); app.on_cleanup.clear(); app.on_shutdown.clear()
    app.on_startup.append(hub_routes._start)
    api_server.tg_send = _tg_send
    owner_routes.notify_owners = _никому
    КЛ[0] = TestClient(TestServer(app))
    await КЛ[0].start_server()
    return КЛ[0].close


async def заказы(D, now):
    i = 0
    for oid, водитель, back, сумма, статус, чем, откуда, оценка, чай in (
            ("jvc", "Артём", 0, 400, "delivered", "cash", "app", 5, 20), ("jvc", "Артём", 0, 300, "delivered", "crypto", "manual", 4, 0),
            ("jvc", "Артём", 0, 250, "approved", "cash", "app", 0, 0), ("jvc", "Богдан", 1, 500, "delivered", "cash", "app", 0, 0),
            ("bbay", "Виктор", 0, 600, "delivered", "debt", "manual", 0, 0), ("bbay", "Виктор", 0, 700, "delivered", "free", "manual", 0, 0),
            ("bbay", "Остап", 20, 350, "delivered", "cash", "app", 0, 0), ("alguses", "Игнат", 0, 200, "cancelled", "cash", "app", 0, 0),
            ("", "", 0, 150, "delivered", "cash", "app", 0, 0)):
        i += 1
        at = now - timedelta(days=back, hours=5, minutes=-i)
        o = {"order_id": f"A{i:03d}", "day": д(back), "timestamp": _iso(at), "status": статус, "total": сумма, "office_id": oid,
             "items": [{"id": f"p{i % 3}", "name": f"Товар {i % 3}", "qty": 1, "price": сумма, "line_total": сумма}], "source": откуда,
             "payment_method": чем, "customer_name": "Клиент", "customer_id": 900000 + i, "driver": водитель, "tip": чай,
             "confirmed_at": _iso(at + timedelta(seconds=30)), "operator_id": 700700}
        if статус == "delivered":
            o.update(delivered_at=_iso(at + timedelta(minutes=30 + i)), updated_at=_iso(at + timedelta(minutes=30 + i)))
        if чем == "crypto":
            o.update(paid=True, crypto_amount_usdt=round(сумма / 3.67, 2))
        if оценка:
            o["review_score"] = оценка
        await D.orders.insert_one(o)


def _iso(at):
    return at.astimezone(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")


def где(rows, rid):
    return next((x for x in rows or [] if x["id"] == rid), Пусто())


def поля(x, *имена):
    return tuple(x[k] for k in имена)


async def прямо(coll, rid, **set_):
    """Правка мимо «Районов»: так запись меняет другой экран."""
    await db._db[coll].update_one({"name" if coll == "drivers" else "_id": rid}, {"$set": set_})


# ── А. вход в раздел и состояние ─────────────────────────────────────────────
async def вход():
    раздел("А. Вход в раздел и состояние страницы")
    eq("без подписи, с подписью чужого бота, не из списка STAR — не пускаем ни в одну ручку",
       {(p, (await зови(p, кто=к))[0]) for p in ("", "/history", "/ticket", "/mileage", "/payments", "/districts", "/orders", "/photo")
        for к in ("", "олеся", "чужой")} | {(p, (await зови(p, {}, к))[0]) for p in ("/op", "/undo", "/photo") for к in ("", "олеся", "чужой")},
       {(p, 401) for p in ("", "/history", "/ticket", "/mileage", "/payments", "/districts", "/orders", "/photo", "/op", "/undo")})
    v, w = await вид(), await вид("старший")
    eq("сутки, кто смотрит, ограничен ли доступ", (поля(v, "today", "now", "me", "accessLimited"), поля(w, "me", "accessLimited")),
       ((ДЕНЬ, "20:00", "AMBAR", False), ("Старший", True)))
    eq("роли: ведомость, ученик, старший STAR и уехавший", {p["id"]: p["role"] for p in v["people"]},
       {"Артём": "Водитель", "Богдан": "Водитель", "Виктор": "Водитель", "Глеб": "Водитель", "Остап": "Водитель", "Денис": "Водитель",
        "Захар": "Водитель", "Игнат": "Водитель", "Лев": "Водитель", "Олеся": "Оператор", "Жанна": "Оператор", "Мирон": "Оператор",
        "Савва": "Старший оператор", "Старший": "Старший", "Тимур": "Ученик"})
    eq("уехал один Остап, с датой", {p["id"]: p["left"] for p in v["people"] if p["left"]}, {"Остап": д(12)})
    eq("ученик — в районе наставника", поля(где(v["people"], "Тимур"), "area", "mentor", "start"), ("B3", "Денис", д(4)))
    eq("смены: на смене, дома, не открыл, без отметки", {p["id"]: p["duty"] for p in v["people"] if p["role"] == "Водитель" and not p["left"]},
       {"Артём": "on", "Богдан": "home", "Виктор": "on", "Глеб": "late", "Денис": "late", "Захар": "none", "Игнат": "on", "Лев": "none"})
    eq("районы: кто не открыл и кто остался после закрытия", {a["id"]: поля(a, "op", "open", "closed", "late", "stay") for a in v["areas"]},
       {"B1": ("Олеся", "12:00", "", [], []), "B2": ("Олеся", "12:00", "", ["Глеб"], []), "B3": ("Жанна", "", "", [], []),
        "B4": ("Мирон", "12:00", "19:40", [], ["Игнат"]), "B5": ("Мирон", "", "", [], [])})
    eq("вход: открыт, выдан, не выдан, закрыт сторожем", {p["id"]: (p["link"]["state"], p["link"]["until"], p["blocked"]) for p in v["people"]
                                                          if p["id"] in ("Артём", "Лев", "Игнат", "Захар", "Тимур", "Савва")},
       {"Артём": ("open", "", ""), "Лев": ("invited", "2027-03-22", ""), "Игнат": ("none", "", ""), "Захар": ("open", "", "19:00"),
        "Тимур": ("none", "", ""), "Савва": ("open", "", "")})
    eq("машины: водитель, пробег, чья", {c["id"]: поля(c, "driver", "km", "own") for c in v["cars"]},
       {"car_1": ("Артём", 50000, "rent"), "car_2": ("Богдан", 51000, "rent"), "car_3": ("Виктор", 52000, "rent"), "car_4": ("Глеб", 53000, ""),
        "car_5": ("Денис", 54000, "rent"), "car_6": ("Остап", None, ""), "car_7": ("", None, "own")})
    eq("ремонт виден у машины", поля(где(v["cars"], "car_5")["repair"], "start", "by", "note", "km"), (д(3), "Денис", "Стук", 54010))
    eq("меньше чего пробег быть не может: показание и сдача в ремонт", [где(v["cars"], c)["lowKm"] for c in ("car_1", "car_5", "car_7")],
       [50000, 54010, 0])
    eq("выданный раньше телефон виден как запись без модели", [(p["holder"], p["status"], p["model"], p["since"]) for p in v["phones"]],
       [("Глеб", "на руках", "", д(37))])
    eq("линии: номер с пробелами", {x["id"]: (x["area"], x["number"]) for x in v["lines"] if x["number"]},
       {f"{o}:{lbl}": (co.OFFICE_CODES[o], f"+971 00 000 000{n[-1]}") for o, (lbl, n) in ЛИНИИ.items()})
    eq("рентакары — статьи «Финансов»: срок и просрочка", {r["name"]: (r["linked"], *поля(r["bill"], "amount", "due", "late", "paid")) for r in v["rents"]},
       {"Рент 1": (True, 9000, "2027-03-07", True, ""), "Рент 2": (True, 12000, ДЕНЬ, False, ""), "Рент 3": (True, 8000, "2027-03-22", False, ""),
        "Рент 4": (True, 7000, "2027-04-10", False, "2027-03-10")})
    все = json.dumps([v, w] + [(await зови(p))[1] for p in ("/history", "/mileage", "/payments", "/districts", "/orders?area=B1")], ensure_ascii=False)
    eq("telegram id нет ни в одном ответе", [t for t in АККАУНТЫ if str(t) in все], [])
    eq("состояние в кэш не кладётся", (await КЛ[0].get("/api/owner/hub", headers=шапка("владелец"))).headers.get("Cache-Control"), "private, no-store")
    плохо = []
    for путь, тело, ждём in (("/op", [], "invalid_json"), ("/op", {"op": "phone.add"}, "op_id"), ("/op", {"op": "phone.add", "op_id": "коротк"}, "op_id"),
                             ("/op", {"op": "нет такой", "op_id": "a" * 12}, "unknown_op"),
                             ("/op", {"op": "phone.add", "op_id": "a" * 12, "args": [1]}, "invalid_json"),
                             ("/op", {"op": "phone.add", "op_id": "a" * 12, "seen": [1]}, "invalid_json"),
                             ("/undo", {"id": "ev_1"}, "op_id"), ("/history?month=2027-13", None, "bad_month"), ("/mileage?month=март", None, "bad_month"),
                             (f"/districts?from={д(0)}&to={д(1)}", None, "bad_period"), (f"/districts?from={д(0)}&to={д(-1)}", None, "bad_period"),
                             (f"/districts?from={д(400)}&to={д(0)}", None, "bad_period"), ("/districts?from=2027-02-30", None, "bad_period"),
                             ("/orders?area=B9", None, "bad_area"), ("/photo", {"photo": "ерунда"}, "bad_photo")):
        код, r = await зови(путь, тело)
        if (код, r["error"]) != (400, ждём):
            плохо.append((путь, код, r["error"], ждём))
    eq("негодный запрос — 400 с причиной, а не сбой", плохо, [])
    код, r = await зови("/undo", {"id": "ev_нет", "op_id": "b" * 12})
    eq("вернуть несуществующее и открыть несуществующий снимок — 404", (код, r["error"], (await зови("/photo?id=нет"))[0]), (404, "no_event", 404))
    было, db._db = db._db, None
    eq("базы нет — так и говорим: 503", ({(await зови(p))[0] for p in ("", "/history", "/mileage", "/payments", "/districts", "/orders?area=B1")}
                                         | {(await зови("/op", {"op": "phone.add", "op_id": "c" * 12}))[0]}), {503})
    db._db = было


# ── Б. журнал ──────────────────────────────────────────────────────────────
async def журнал():
    раздел("Б. Журнал: правка, возврат, повтор, чужая правка")
    v = await вид()
    r = await дело("phone.add", model="Honor 90", number="0501234567", ключ="повтор-номер-один")
    ещё = await дело("phone.add", model="Honor 90", number="0501234567", ключ="повтор-номер-один")
    eq("тот же запрос дважды — одна запись и тот же ответ", (r["event"]["id"] == ещё["event"]["id"], ещё["repeat"], ещё["open"] == r["open"],
                                                             ещё["pairs"] == r["pairs"], await db._db.hub_phones.count_documents({})), (True, True, True, True, 1))
    eq("кто записал — по подписи, а не из запроса", (r["event"]["by"], r["event"]["day"], r["event"]["time"], r["event"]["group"]),
       ("AMBAR", ДЕНЬ, "20:00", "Телефоны"))
    pid = r["open"][1]
    a = await дело("phone.edit", id=pid, model="Honor 90", number="0501234567", note="Чехол", кто="старший")
    b = await дело("phone.edit", id=pid, model="Honor X9", number="0501234567", видел=r["state"]["ver"])
    eq("запись поменяли раньше — «changed», свежее состояние, ничего не записано",
       (b["код"], b["error"], b["what"], где(b["state"]["phones"], pid)["note"], где(b["state"]["phones"], pid)["model"]),
       (409, "changed", "phone:" + pid, "Чехол", "Honor 90"))
    eq("чужая правка подписана своим автором", a["event"]["by"], "Старший")
    чужое = await дело("phone.edit", id=pid, model="Honor X9", number="0501234567", видел={k: x for k, x in a["state"]["ver"].items() if k != "person:Лев"})
    eq("правка проверяет только своих участников", чужое["код"], 200)
    h = (await вид())["history"]
    eq("вернуть можно верхнюю правку, нижние — нет", [(e["title"], e["can"]) for e in h],
       [("Аппарат изменён", True), ("Аппарат изменён", False), ("Аппарат добавлен", False)])
    eq("нижнюю не вернуть и запросом", (await назад(a))["код"], 409)
    u = await назад(чужое, ключ="возврат-номер-один")
    u2 = await назад(чужое, ключ="возврат-номер-один")
    eq("возврат повторным запросом — одна запись", (u["event"]["id"] == u2["event"]["id"], await db._db.hub_events.count_documents({"undo_of": {"$exists": True}})), (True, 1))
    eq("возврат в журнале — отдельной строкой, правка — отменённой", [(e["title"], e["undone"], e["returned"], e["can"]) for e in u["state"]["history"]],
       [("Возврат", False, True, False), ("Аппарат изменён", True, False, False), ("Аппарат изменён", False, False, True), ("Аппарат добавлен", False, False, False)])
    eq("второй раз ту же не вернуть", (await назад(чужое))["код"], 409)
    eq("и сам возврат не вернуть", (await назад(u))["код"], 409)
    eq("возврат снял верхнюю — нижняя снова возвращается", (await назад(a))["код"], 200)
    # поле записи поменял другой экран
    r = await дело("car.edit", id="car_4", model="Toyota Corolla", color="синий", plate="M 51410")
    await прямо("cars", "car_4", color="зелёный")
    u = await назад(r)
    eq("после правки машину поменяли в «Финансах» — возврат не затирает", (u["код"], u["error"], где(u["state"]["cars"], "car_4")["color"]),
       (409, "changed", "зелёный"))
    await прямо("cars", "car_4", color="синий")
    eq("а соседнее поле возврату не мешает", ((await прямо("cars", "car_4", rent="")), (await назад(r))["код"], где((await вид())["cars"], "car_4")["color"]), (None, 200, "белый"))
    # всё или ничего
    цел, сбой, сколько = core.write, [2], [0]

    async def падает(ch):
        сколько[0] += 1
        if сколько[0] == сбой[0]:
            raise RuntimeError("связь с базой оборвалась")
        await цел(ch)
    было = await база()
    for n in (2, 3):
        сбой[0], сколько[0], core.write = n, 0, падает
        код = (await дело("roster", draft={"person:Артём": {"base": "B1", "next": "B2"}, "person:Виктор": {"base": "B2", "next": "B1"},
                                           "area:B3": {"base": "Жанна", "next": "Мирон"}}))["код"]
        core.write = цел
        eq(f"оборвалось на изменении {n} из трёх — не записано ничего", (код, разница(было, await база())), (500, []))
    настоящий = core.box

    class Глухая:
        def __init__(self, b): self.b = b
        def __getattr__(self, k): return getattr(self.b, k)
        async def insert_one(self, *a, **k): raise RuntimeError("журнал не записался")
    core.box = lambda coll: Глухая(настоящий(coll)) if coll == "hub_events" else настоящий(coll)
    было = await база()
    коды = [(await дело(имя, **арг))["код"] for имя, арг in (
        ("roster", {"draft": {"person:Артём": {"base": "B1", "next": "B2"}, "person:Виктор": {"base": "B2", "next": "B1"}}}),
        ("access.issue", {"id": "Игнат"}), ("access.close", {"id": "Артём"}))]
    core.box = настоящий
    eq("не легла строка истории — нет ни правки, ни ссылки, и вход не закрыт", (коды, разница(было, await база())), ([500, 500, 500], []))
    связь = db.set_driver_code

    async def нет_связи(*a): raise RuntimeError("связь с базой оборвалась")
    db.set_driver_code = нет_связи
    код = (await дело("access.issue", id="Игнат"))["код"]
    db.set_driver_code = связь
    eq("ссылка не выдалась — и строки о ней нет", (код, разница(было, await база()), await db._db.hub_events.count_documents({"text": {"$regex": "Игнат"}})), (500, [], 0))
    eq("и расстановка прежняя", {p["id"]: p["area"] for p in (await вид())["people"] if p["id"] in ("Артём", "Виктор")}, {"Артём": "B1", "Виктор": "B2"})
    # параллельно
    v = await вид()
    два = await asyncio.gather(дело("car.driver", id="car_7", to="Захар", видел=v["ver"]), дело("car.driver", id="car_7", to="Лев", видел=v["ver"]))
    eq("двое разом отдают одну машину — удаётся одному", (sorted(x["код"] for x in два), len([c for c in await db.cars_all() if c["_id"] == "car_7" and c["driver"]])), ([200, 409], 1))
    # месяцы
    СУТКИ[0] = 20
    await дело("phone.edit", id=pid, model="Honor 90", number="0501234567", note="Апрель")
    код, м = await зови("/history?month=2027-03")
    код, а = await зови("/history?month=2027-04")
    eq("журнал по месяцам: свой месяц и когда начался", (len(а["list"]), а["first"], м["first"], [e["day"][:7] for e in м["list"]] == ["2027-03"] * len(м["list"])),
       (1, "2027-03", "2027-03", True))
    eq("правку прошлого месяца не вернуть, если поверх легла новая", [e["can"] for e in м["list"] if e["title"] == "Аппарат добавлен"], [False])
    код, один = await зови(f"/history?month=2027-03&key=phone:{pid}")
    eq("журнал одной записи — только её строки", {("phone:" + pid) in e["keys"] for e in один["list"]}, {True})
    СУТКИ[0] = 0


# ── В. сроки ───────────────────────────────────────────────────────────────
async def сроки():
    раздел("В. Сроки")
    v = await вид()
    eq("визы на странице: дата, «за пределами», своё «напомнить»", {p["id"]: поля(p["terms"]["Виза"], "date", "outside", "days") for p in v["people"] if p["terms"]["Виза"]["date"]},
       {"Артём": (д(2), False, 14), "Виктор": (д(-3), False, 14), "Олеся": (д(-9), False, 14), "Денис": (д(-6), False, 7), "Богдан": (д(-41), False, 14),
        "Захар": (д(-5), True, 14), "Остап": (д(-1), False, 14)})
    b = await state.load()
    eq("подошли: без уехавших, без «за пределами», по своему порогу", [(r["name"], r["key"], r["n"]) for r in state.due(b)],
       [("Артём", "Виза", -2), ("Виктор", "Виза", 3), ("Денис", "Виза", 6), ("Олеся", "Виза", 9)])
    await круг("виза: новая дата", "due.set", "Виза, Артём · 15 марта → 20 апреля", "Виза, Артём · 20 апреля → 15 марта",
               key="person:Артём:Виза", date="2027-04-20", days=14)
    await круг("паспорт записан впервые: заметка и порог", "due.set", "Паспорт, Глеб · — · за 30 дней → 1 мая 2028 · за 20 дней · У агента",
               "Паспорт, Глеб · 1 мая 2028 · за 20 дней · У агента → — · за 30 дней", key="person:Глеб:Паспорт", date="2028-05-01", days=20, note="У агента")
    await круг("страховка машины", "due.set", "Страховка, K 40117 · — → 22 марта", "Страховка, K 40117 · 22 марта → —", key="car:car_1:Страховка", date="2027-03-22")
    r = await дело("due.set", key="car:car_1:Страховка", date="2027-03-22")
    eq("срок машины подошёл — попал в общий список", [(x["name"], x["key"], x["n"]) for x in state.due(await state.load())][2:4],
       [("K 40117", "Страховка", 5), ("Денис", "Виза", 6)])
    r = await дело("due.set", key="car:car_1:Страховка", date="", days=30)
    eq("убрали дату — срока нет, и записи о нём тоже", (r["event"]["text"], await db._db.hub_docs.count_documents({})), ("Страховка, K 40117 · 22 марта → —", 0))
    r = await дело("due.set", key="person:Денис:Виза", date=д(-60), days=7)
    eq("визу продлили — личный порог сброшен на обычный", (r["event"]["text"], где(r["state"]["people"], "Денис")["terms"]["Виза"]["days"],
                                                         "remind" in await db._db.staff_visas.find_one({"_id": "Денис"})),
       ("Виза, Денис · 23 марта · за 7 дней → 16 мая · за 14 дней", 14, False))
    r = await дело("due.set", key="person:Виктор:Виза", date=д(-3), days=5, outside=True)
    eq("порог и «за пределами» — в строке события", r["event"]["text"], "Виза, Виктор · 20 марта · за 14 дней → 20 марта · за пределами ОАЭ · за 5 дней")
    eq("то же самое второй раз — не правка", (r := await дело("due.set", key="person:Виктор:Виза", date=д(-3), days=5, outside=True))["same"] and r["event"] is None, True)
    await нельзя("прав у оператора нет", "400 bad_key", "due.set", key="person:Олеся:Права", date="2027-05-01")
    await нельзя("виза у машины — нет такой", "400 bad_key", "due.set", key="car:car_1:Виза", date="2027-05-01")
    await нельзя("несуществующий день", "400 bad_date @date", "due.set", key="person:Артём:Виза", date="2027-02-30")
    r = await нельзя("визу напоминать за 15 дней нельзя", "400 bad_days @days", "due.set", key="person:Артём:Виза", date="2027-05-01", days=15)
    eq("и говорим пределы", поля(r, "min", "max"), (3, 14))
    await нельзя("и за два — тоже", "400 bad_days @days", "due.set", key="person:Артём:Виза", date="2027-05-01", days=2)
    await нельзя("уехавшему срок не правим", "409 changed", "due.set", key="person:Остап:Виза", date="2027-05-01")
    v = await вид()
    await db.visa_set("Артём", {"until": "2027-06-01", "abroad": False, "note": "", "by": "Старший"})
    r = await дело("due.set", key="person:Артём:Виза", date="2027-07-01", видел=v["ver"])
    eq("визу поменяли на старой странице — не затираем", (отказ(r), r["what"]), ("409 changed", "due:person:Артём:Виза"))


# ── Г. телефоны и линии ─────────────────────────────────────────────────────
async def телефоны():
    раздел("Г. Телефоны и линии районов")
    ок = {"state": "ok"}
    await круг("аппарат добавлен", "phone.add", "Honor 90 · свободен", "Honor 90 → запись убрана", model="Honor 90", number="+971 50 123 4567")
    r = await дело("phone.add", model=" Honor   90 ", number="00971501234567", note="Чехол")
    pid = r["open"][1]
    eq("номер лежит слитно, на экране — с пробелами", ((await db._db.hub_phones.find_one({"_id": pid}))["number"], где(r["state"]["phones"], pid)["number"],
                                                       r["pairs"]), ("+971501234567", "+971 50 123 4567", [["Модель", "Honor 90"], ["Номер", "+971 50 123 4567"], ["Состояние", "свободен"]]))
    await нельзя("тот же номер второй раз", "409 dup_number @number", "phone.add", model="Honor 8", number="971 50 123-45-67")
    await нельзя("номер линии района — занят", "409 dup_number @number", "phone.add", model="Honor 8", number="+971000000003")
    await нельзя("буквы в номере", "400 bad_phone @number", "phone.add", model="Honor 8", number="позвонить")
    await нельзя("без модели", "400 empty @model", "phone.add", model=" ", number="0501112233")
    await нельзя("без номера", "400 empty @number", "phone.add", model="Honor 8", number="")
    await нельзя("длинная модель", "400 too_long @model", "phone.add", model="я" * 41, number="0501112233")
    await круг("правка номера", "phone.edit", "Honor 90 · +971 50 123 4567 → +971 50 765 4321", "Honor 90 · +971 50 765 4321 → +971 50 123 4567",
               id=pid, model="Honor 90", number="+971 50 765 4321", note="Чехол")
    await нельзя("записанный номер пустым не стереть", "400 empty @number", "phone.edit", id=pid, model="Honor 90", number="")
    # выдача
    await нельзя("без осмотра не выдать", "400 no_review @review", "phone.give", id=pid, to="Артём")
    await нельзя("«есть дефекты» без единого слова о них", "400 empty_review @review", "phone.give", id=pid, to="Артём", review={"state": "issue"})
    await нельзя("машине телефон не выдают", "400 bad_holder @to", "phone.give", id=pid, to="car_1", review=ок)
    await нельзя("уехавшему — тоже", "409 changed", "phone.give", id=pid, to="Остап", review=ок)
    await нельзя("у водителя уже есть аппарат", "409 changed", "phone.give", id=pid, to="Глеб", review=ок)
    await круг("выдан водителю", "phone.give", "Honor 90 · свободен → Артём · Без дефектов", "Honor 90 · Артём → свободен", id=pid, to="Артём", review=ок)
    await круг("выдан району", "phone.give", "Honor 90 · свободен → B2 · Экран", "Honor 90 · B2 → свободен", id=pid, to="B2", review={"state": "issue", "areas": ["Экран", "Борт"]})
    r = await дело("phone.give", id=pid, to="Артём", review=ок)
    eq("отметка «наш телефон» в реестре ходит за аппаратом", ((await db._db.drivers.find_one({"name": "Артём"})).get("ours_phone"), len([p for p in r["state"]["phones"] if p["holder"] == "Артём"])), (True, 1))
    eq("выданный второму не отдать", (await дело("phone.give", id=pid, to="Богдан", review=ок))["код"], 409)
    r = await круг("вернули сломанным", "phone.take", "Honor 90 · Артём → сломан · Экран", "Honor 90 · сломан → Артём", id=pid, review={"state": "issue", "areas": ["Экран"], "broken": True, "note": "Трещина"})
    r = await дело("phone.take", id=pid, review=ок)
    t = где(r["state"]["phones"], pid)
    eq("вернули целым: свободен, прежний держатель — в списке, отметки нет", (t["status"], t["holder"], t["prev"][0]["id"], t["prev"][0]["after"]["same"],
                                                                            "ours_phone" in await db._db.drivers.find_one({"name": "Артём"})), ("свободен", "", "Артём", True, False))
    await круг("потерян", "phone.status", "Honor 90 · свободен → потерян · Забыли в такси", "Honor 90 · потерян → свободен", id=pid, status="потерян", note="Забыли в такси")
    await нельзя("такого состояния нет", "400 bad_status", "phone.status", id=pid, status="на руках")
    await нельзя("уже свободен", "409 changed", "phone.status", id=pid, status="свободен")
    # выданный до «Районов»
    gear = next((p["id"] for p in (await вид())["phones"] if p["holder"] == "Глеб"), "")
    await круг("у выданного раньше записывается и одна модель", "phone.edit", "модель не записана → Honor 90", "Honor 90 → модель не записана", id=gear, model="Honor 90", number="")
    await дело("phone.edit", id=gear, model="Honor 70", number="0507654321")
    код, _ = await зови("/api/owner/staff/gear", {"driver": "Глеб", "phone": False}, корень="")
    v = await вид()
    eq("отметку сняли на старой странице — аппарат свободен и здесь, возврата у записи нет",
       (код, где(v["phones"], gear)["status"], где(v["phones"], gear)["holder"], v["history"][0]["title"], v["history"][0]["can"]), (200, "свободен", "", "Телефон возвращён", False))
    await круг("запись убрана", "phone.remove", "Honor 70 · свободен → убрано из списка", "Honor 70 · убрано из списка → свободен", id=gear)
    await дело("phone.give", id=pid, to="Богдан", review=ок)
    await db.fin_person_set("Богдан", {"work": [{"from": "2026-02-10", "to": д(1)}]})
    v = await вид()
    await круг("забрали у уехавшего", "phone.take", "Honor 90 · Богдан → свободен · Без изменений", "Honor 90 · свободен → Богдан", id=pid, review=ок)
    # линии
    await круг("номер линии", "line.set", "B3 · 003 · +971 00 000 0003 → +971 50 999 8877", "B3 · 003 · +971 50 999 8877 → +971 00 000 0003", id="silicon:003", number="0971 50 999 88 77"[1:])
    eq("возврат вернул номер сервера всем", dict(co._load_phones()["silicon"]), {"003": "+971000000003"})
    await дело("line.set", id="silicon:003", number="+971509998877")
    eq("новый номер видят остальные экраны", dict(co._load_phones()["silicon"]), {"003": "+971509998877"})
    await нельзя("номер аппарата линии не отдать", "409 dup_number @number", "line.set", id="jvc:001", number="+971501234567")
    co.LINE_OVER.clear()
    await hub_routes._start(None)
    eq("служба перезапустилась — номер тот же", dict(co._load_phones()["silicon"]), {"003": "+971509998877"})
    await дело("line.set", id="silicon:003", number="+971 00 000 0003")
    eq("вернули номер сервера — своей записи нет", (await db._db.hub_lines.count_documents({}), co.LINE_OVER), (0, {}))
    await круг("пустая линия получает номер", "line.set", "B2 · 002_2 · — → +971 50 222 3344", "B2 · 002_2 · +971 50 222 3344 → —", id="bbay:002_2", number="+971502223344")


# ── Д. вещи ─────────────────────────────────────────────────────────────────
async def вещи():
    раздел("Д. Вещи: планшеты, ключи, жильё")
    await круг("добавили", "item.add", "iPad B1 · Планшеты · свободно", "iPad B1 → запись убрана", group="планшеты", name="iPad B1")
    ipad = (await дело("item.add", group="Планшеты", name="iPad B1"))["open"][1]
    дом = (await дело("item.add", group="Жильё", name="Квартира 12", address="Дом 7"))["open"][1]
    ключ = (await дело("item.add", group="Ключи", name="Ключ 4"))["open"][1]
    своя = await дело("item.add", group="Рации", name="Рация 1")
    eq("своя группа записывается как есть", где(своя["state"]["items"], своя["open"][1])["group"], "Рации")
    eq("вторая такая же — той же группой", где((r := await дело("item.add", group="РАЦИИ", name="Рация 2"))["state"]["items"], r["open"][1])["group"], "Рации")
    await круг("правка", "item.edit", "iPad B1 · — → Серый чехол", "iPad B1 · Серый чехол → —", id=ipad, name="iPad B1", note="Серый чехол")
    await круг("выдали району", "item.give", "iPad B1 · свободно → B1", "iPad B1 · B1 → свободно", id=ipad, to="B1")
    await дело("item.give", id=ipad, to="Офис")
    await нельзя("планшет у одного", "409 changed", "item.give", id=ipad, to="B2")
    await нельзя("жильё району не выдают", "400 bad_holder @to", "item.give", id=дом, to="B1")
    await дело("item.give", id=дом, to="Артём")
    await круг("в жильё заселили второго", "item.give", "Квартира 12 · Артём → Артём, Глеб", "Квартира 12 · Артём, Глеб → Артём", id=дом, to="Глеб")
    r = await дело("item.give", id=дом, to="Глеб")
    await нельзя("дважды в одно жильё не заселить", "409 changed", "item.give", id=дом, to="Глеб")
    eq("жильцы и с какого дня", (где(r["state"]["items"], дом)["holders"], где(r["state"]["items"], дом)["joined"]), (["Артём", "Глеб"], {"Артём": ДЕНЬ, "Глеб": ДЕНЬ}))
    await круг("один выехал", "item.take", "Квартира 12 · Артём → Глеб", "Квартира 12 · Глеб → Артём", id=дом, from_="Артём")
    await нельзя("забрать у того, у кого её нет", "409 changed", "item.take", id=дом, from_="Лев")
    await круг("договор жилья — срок вещи", "due.set", "Договор, Квартира 12 · — → 1 апреля", "Договор, Квартира 12 · 1 апреля → —", key=f"item:{дом}:Договор", date="2027-04-01")
    await нельзя("у жилья «Договор», а не «Срок»", "400 bad_key", "due.set", key=f"item:{дом}:Срок", date="2027-04-01")
    r = await круг("убрали вещь с держателями", "item.remove", "Квартира 12 · Артём, Глеб → убрано из списка", "Квартира 12 · убрано из списка → Артём, Глеб", id=дом)
    await дело("item.give", id=ключ, to="car_1")
    eq("ключ — в машине, и в истории машины он есть", [(e["text"], "car:car_1" in e["keys"]) for e in (await вид())["history"][:1]], [("Ключ 4 · свободно → K 40117", True)])


# ── Е. люди ─────────────────────────────────────────────────────────────────
async def люди():
    раздел("Е. Люди: перестановки и новые")
    await круг("водитель на другой район", "person.area", "Артём · B1 → B3", "Артём · B3 → B1", id="Артём", area="B3")
    r = await дело("person.area", id="Артём", area="B3")
    eq("переставили — это запись расстановки", (await db._db.driver_map.find_one({"_id": "Артём"}))["district"], "silicon")
    r = await дело("person.area", id="Артём", area="B1")
    eq("вернулся на свой район — перестановки нет", await db._db.driver_map.count_documents({}), 0)
    await нельзя("района нет", "400 bad_area @area", "person.area", id="Артём", area="B9")
    await круг("несколько перестановок одним сохранением", "roster", "Артём · B1 → B2 · Виктор · B2 → B1 · B3 · оператор · Жанна → Савва",
               "Артём · B2 → B1 · Виктор · B1 → B2 · B3 · оператор · Савва → Жанна",
               draft={"person:Артём": {"base": "B1", "next": "B2"}, "person:Виктор": {"base": "B2", "next": "B1"}, "area:B3": {"base": "Жанна", "next": "Савва"}})
    r = await нельзя("на экране было другое — не меняем ничего", "409 changed", "roster",
                     draft={"person:Артём": {"base": "B1", "next": "B2"}, "person:Виктор": {"base": "B5", "next": "B1"}})
    eq("и говорим, что именно", r["what"], "person:Виктор")
    eq("черновик без изменений — не правка", (await дело("roster", draft={"person:Артём": {"base": "B1", "next": "B1"}}))["same"], True)
    await нельзя("водителя оператором не поставить", "409 changed", "roster", draft={"area:B3": {"base": "Жанна", "next": "Артём"}})
    # пять ролей
    r = await круг("новый водитель с машиной и осмотром", "person.add", "Роман · водитель · B5 · T 84107 · 61 000 км · Без повреждений", "Роман → запись убрана",
                   role="Водитель", name=" Роман ", area="B5", car="car_7", exams={"car_7": {"km": "61 000", "state": "ok"}})
    eq("и что показать на «Готово»", r["pairs"], [["Имя", "Роман"], ["Район", "B5"], ["Машина", "T 84107"], ["Осмотр · T 84107", "61\u00a0000 км · Без повреждений"]])
    await круг("новый ученик", "person.add", "Роман · ученик · B3", "Роман → запись убрана", role="Ученик", name="Роман", mentor="Денис", first=д(2))
    r = await дело("person.add", role="Ученик", name="Роман", mentor="Денис", first=д(2))
    дни = lambda: db._db.driver_days.count_documents({"driver": "Роман"})
    eq("питание ученика — с сегодняшнего дня, район наставника", ([x["district"] for x in await db.trainee_days("Роман")], где(r["state"]["people"], "Роман")["start"]), (["silicon"], д(2)))
    u = await назад(r)
    eq("убрали возвратом — записей дня после него нет", (u["код"], await дни()), (200, 0))
    await круг("новый оператор сразу на район", "person.add", "Инга · оператор · B5 · Мирон → Инга", "Инга → запись убрана · B5 · Инга → Мирон", role="Оператор", name="Инга",
               zones=[{"area": "B5", "planned": "Мирон"}])
    eq("после возврата в списках операторов его нет", ("Инга" in staff.NEW_OPERATORS, staff.DISTRICT_OPERATOR["tecom"]), (False, "Мирон"))
    await дело("person.add", role="Оператор", name="Инга")
    eq("новый оператор — в списках, входа ещё нет", (staff.NEW_OPERATORS.get("Инга"), где((await вид())["people"], "Инга")["link"]["state"]), ("operator", "none"))
    r = await дело("person.add", role="Старший оператор", name="Лада")
    eq("новый старший оператор", (r["event"]["text"], где(r["state"]["people"], "Лада")["role"], "Лада" in [s["name"] for s in staff.SENIOR_OPERATORS]), ("Лада · старший оператор · все районы", "Старший оператор", True))
    r = await дело("person.add", role="Старший", name="Павел")
    eq("новый старший STAR: вход в STAR это ещё не открывает", (где(r["state"]["people"], "Павел")["role"], где(r["state"]["people"], "Павел")["link"]["state"], r["open"]), ("Старший", "none", ["person", "Павел"]))
    for роль in ("Старший", "Старший оператор"):
        r = await дело("person.add", role=роль, name="Кто-то", кто="старший")
        eq(f"«{роль}» заводит только владелец", отказ(r), "403 owner_only @role")
    r = await нельзя("имя занято", "409 name_taken @name", "person.add", role="Водитель", name="артем", area="B1")
    eq("и кем", r["id"], "Артём")
    r = await нельзя("такой есть среди уехавших", "409 away @name", "person.add", role="Водитель", name="Остап", area="B1")
    eq("и когда уехал", поля(r, "id", "gone"), ("Остап", д(12)))
    await нельзя("имя из одной буквы", "400 empty @name", "person.add", role="Водитель", name="Я", area="B1")
    await нельзя("роль не выбрана", "400 bad_role @role", "person.add", role="Курьер", name="Роман")
    await нельзя("водитель без района", "400 no_area @area", "person.add", role="Водитель", name="Роман")
    await нельзя("машина занята", "409 car_busy @car", "person.add", role="Водитель", name="Роман", area="B1", car="car_1")
    await нельзя("ученик без наставника", "400 no_mentor @mentor", "person.add", role="Ученик", name="Роман", mentor="Олеся")
    await нельзя("первый день ещё не наступил", "400 future_day @first", "person.add", role="Ученик", name="Роман", mentor="Денис", first=д(-1))
    await нельзя("район уже у другого оператора", "409 zones_changed @zones", "person.add", role="Оператор", name="Роман", zones=[{"area": "B5", "planned": "Жанна"}])
    r = await дело("person.add", role="Водитель", name="Роман", area="B5")
    await db.driver_add("Сверка", "tecom", 700001)
    мой, их = [await db._db.drivers.find_one({"name": n}) for n in ("Роман", "Сверка")]
    eq("запись водителя — того же вида, что и от прежней страницы", {k: type(v) for k, v in мой.items() if k != "_id"}, {k: type(v) for k, v in их.items() if k != "_id"})
    await db._db.driver_days.insert_one({"_id": f"{ДЕНЬ}:Роман", "day": ДЕНЬ, "driver": "Роман", "working": True, "district": "tecom", "extras": []})
    u = await назад(r)
    eq("по человеку уже записана смена — возврат его не убирает", (отказ(u), u["id"], "Роман" in staff._ALL_DRIVERS["tecom"]), ("409 person_used", "Роман", True))


# ── Ж. машины ──────────────────────────────────────────────────────────────
async def машины():
    раздел("Ж. Машины: водитель, осмотр, ремонт")
    цел = {"state": "ok"}
    await круг("добавили", "car.add", "W 11111 · свободна", "W 11111 → запись убрана", model="Kia Rio", color="серый", plate="w 11111")
    await нельзя("такой номер уже есть, пробелы не в счёт", "409 dup_plate @plate", "car.add", model="Kia Rio", color="серый", plate="k-40117")
    await нельзя("без цвета", "400 empty @color", "car.add", model="Kia Rio", color="", plate="W 11111")
    await круг("правка", "car.edit", "M 51410 · Toyota Corolla → Toyota Camry · белый → синий", "M 51410 · Toyota Camry → Toyota Corolla · синий → белый",
               id="car_4", model="Toyota Camry", color="синий", plate="M 51410")
    await круг("сменили номер", "car.edit", "M 51410 → M 51411", "M 51411 → M 51410", id="car_4", model="Toyota Corolla", color="белый", plate="M 51411")
    await нельзя("записанный цвет пустым не стереть", "400 empty @color", "car.edit", id="car_4", model="Toyota Corolla", color="", plate="M 51411")
    for как, убрать in (("пустой", {"$set": {"color": ""}}), ("поля нет вовсе", {"$unset": {"color": ""}})):
        await db._db.cars.update_one({"_id": "car_4"}, убрать)        # у прежних машин цвет записан не везде
        await круг(f"цвет не записан ({как}) — номер меняется и без него", "car.edit", "M 51410 → M 51411", "M 51411 → M 51410",
                   id="car_4", model="Toyota Corolla", color="", plate="M 51411")
        await круг(f"цвет не записан ({как}) — вписали", "car.edit", "M 51410 · — → белый", "M 51410 · белый → —",
                   id="car_4", model="Toyota Corolla", color="белый", plate="M 51410")
    await прямо("cars", "car_4", color="белый")
    await круг("своя", "car.own", "M 51410 · не указано → своя", "M 51410 · своя → не указано", id="car_4")
    await нельзя("машина рентакара своей не бывает", "409 leased", "car.own", id="car_1")
    # водитель
    r = await круг("свободную — водителю без машины", "car.driver", "Захар → T 84107", "T 84107 → свободна", id="car_7", to="Захар")
    eq("осмотр не заполняли — записи об осмотре нет", (r["event"]["title"], await db._db.hub_exams.count_documents({})), ("Водитель назначен", 0))
    await круг("занятую — другому: прежний без машины, его прежняя свободна", "car.driver", "Богдан → K 40117 · Артём → без машины · K 40218 → свободна",
               "K 40117 → Артём · K 40218 → Богдан", id="car_1", to="Богдан")
    было = await вид()
    r = await круг("поменялись машинами", "car.driver", "Богдан → K 40117 · Артём → K 40218", "K 40117 → Артём · K 40218 → Богдан", id="car_1", to="Богдан", swap=True)
    v = await вид()
    eq("обмен и возврат: у каждого снова своя, пробег и дата выдачи прежние", [где(v["cars"], c) == где(было["cars"], c) for c in ("car_1", "car_2")], [True, True])
    eq("название события", r["event"]["title"], "Машины обменяли")
    await круг("его машина в ремонте — остаётся в ремонте без водителя", "car.driver", "Денис → T 84107 · R 62501 → в ремонте", "T 84107 → свободна · R 62501 → Денис", id="car_7", to="Денис")
    r = await дело("car.driver", id="car_1", to="Богдан", swap=True, exams={"car_1": {"km": "50 120", "state": "ok"}, "car_2": {"state": "damage", "areas": ["Колёса", "Крыша"], "note": "Диск"}})
    eq("осмотр двух машин — с номерами", r["event"]["text"].replace("\u00a0", " "), "Богдан → K 40117 · Артём → K 40218 · K 40117 50 120 км · Без повреждений · K 40218 Колёса")
    e = где(где(r["state"]["cars"], "car_2")["exams"], где(r["state"]["cars"], "car_2")["activeExam"])
    eq("осмотр: от кого, кому, что заметили; чужого слова нет", поля(e, "from", "to", "km", "areas", "note", "looked"), ("Богдан", "Артём", None, ["Колёса"], "Диск", True))
    eq("прежние водители — в «Кто ездил»", [поля(x, "driver", "start", "end") for x in где(r["state"]["cars"], "car_2")["prev"]], [("Богдан", д(41), ДЕНЬ)])
    eq("пробег старшего — показание машины", поля(где(r["state"]["cars"], "car_1"), "km", "kmDate", "lowKm"), (50120, ДЕНЬ, 50120))
    eq("без пробега водитель снимет одометр сам, как раньше: сел на машину", поля(где(r["state"]["cars"], "car_2"), "waiting", "waitReason"), (True, "сел на машину"))
    r = await круг("повреждение было и раньше — «без изменений»", "car.take", "K 40218 · Артём → свободна · Без изменений", "K 40218 · свободна → Артём", id="car_2", exams={"car_2": цел})
    r = await дело("car.take", id="car_2", exams={"car_2": {**цел, "km": 51500}})
    eq("прежнее повреждение переходит в новый осмотр", поля(где(r["state"]["cars"], "car_2")["exams"][0], "same", "areas", "note", "km"), (True, ["Колёса"], "Диск", 51500))
    r = await дело("car.driver", id="car_2", to="Захар", exams={"car_2": цел})
    eq("осмотр при выдаче — про эту выдачу", bool(где(r["state"]["cars"], "car_2")["activeExam"]), True)
    await дело("car.take", id="car_2")
    СУТКИ[0] = 0.001                                                 # полторы минуты спустя
    r = await дело("car.driver", id="car_2", to="Захар")
    eq("отдали снова и без осмотра — прежний осмотр уже не про эту выдачу", (где(r["state"]["cars"], "car_2")["activeExam"], len(где(r["state"]["cars"], "car_2")["exams"])), ("", 3))
    await дело("car.take", id="car_2")
    # пробег: переспрос
    r = await нельзя("меньше прошлого — переспрос", "409 km_ask @km", "car.take", id="car_1", exams={"car_1": {"km": 50119}})
    eq("с числами и машиной", поля(r, "why", "km", "last", "car"), ("less", 50119, 50120, "car_1"))
    eq("прыжок и слишком короткое число — тоже", [(r := await дело("car.take", id="car_1", exams={"car_1": {"km": 50120 + 50001}}))["why"],
                                                  (await дело("car.driver", id="car_7", to="Захар", exams={"car_7": {"km": 500}}))["why"]], ["jump", "small"])
    await нельзя("не число", "400 bad_km @km", "car.take", id="car_1", exams={"car_1": {"km": "много"}})
    await круг("подтвердили — записали", "car.take", "K 40117 · Богдан → свободна · 40 000 км", "K 40117 · свободна → Богдан", id="car_1", exams={"car_1": {"km": 40000, "sure": True}})
    await нельзя("«есть повреждения» — без единого слова о них", "400 empty_review @state", "car.take", id="car_1", exams={"car_1": {"state": "damage"}})
    await нельзя("состояние не то", "400 bad_state", "car.take", id="car_1", exams={"car_1": {"state": "так себе"}})
    await нельзя("у уехавшего сначала забрать", "409 not_returned", "car.driver", id="car_6", to="Захар")
    await круг("забрали у уехавшего", "car.take", "W 95309 · Остап → свободна", "W 95309 · свободна → Остап", id="car_6")
    await нельзя("машина в ремонте", "409 in_repair", "car.driver", id="car_5", to="Захар")
    await нельзя("не водителю", "409 changed", "car.driver", id="car_7", to="Олеся")
    await нельзя("и не уехавшему", "409 changed", "car.driver", id="car_7", to="Остап")
    await нельзя("у кого она и так", "409 changed", "car.driver", id="car_4", to="Глеб")
    await нельзя("обмен без своей машины", "409 changed", "car.driver", id="car_4", to="Захар", swap=True)
    await нельзя("свободную не забрать", "409 changed", "car.take", id="car_7")
    # показание водителя
    чит = "Виктор:car_3:2"
    await круг("«Переснять»", "car.km_ask", "M 51309 · ждём пробег", "M 51309 → 52 000 км", id="car_3", reading=чит)
    r = await дело("car.km_ask", id="car_3", reading=чит)
    eq("показание погашено — ждём новое, прежнее число — прошлое", поля(где(r["state"]["cars"], "car_3"), "waiting", "km"), (True, 48000 + 2000))
    await нельзя("погашенное второй раз", "409 changed", "car.km_ask", id="car_3", reading=чит)
    await круг("«Пропустить»", "car.km_skip", "M 51309 · показание пропущено", "M 51309 · ждём пробег", id="car_3")
    await дело("car.km_skip", id="car_3")
    await нельзя("не ждём — и пропускать нечего", "409 changed", "car.km_skip", id="car_3")
    # ремонт
    await нельзя("в ремонт без причины", "400 empty @note", "car.repair_in", id="car_3", note="")
    r = await круг("сдали в ремонт", "car.repair_in", "M 51309 · с водителем → в ремонте", "M 51309 · в ремонте → с водителем", id="car_3", note="Тормоза", km=52300)
    eq("и на «Готово»", r["pairs"], [["Машина", "M 51309 · Hyundai Creta"], ["Состояние", "в ремонте"], ["Водитель", "Виктор"], ["Что с машиной", "Тормоза"], ["Пробег при сдаче", "52\u00a0300 км"]])
    await нельзя("второй раз", "409 changed", "car.repair_in", id="car_5", note="Ещё")
    r = await круг("забрали из ремонта", "car.repair_out", "R 62501 · в ремонте → с водителем", "R 62501 · с водителем → в ремонте", id="car_5", note="Стойки", km=54050)
    eq("простой и километры в сервисе", r["pairs"][-2:], [["Простой", "3 дня"], ["В сервисе", "+40 км"]])
    r = await дело("car.repair_out", id="car_5", note="Стойки", km=54050)
    eq("ремонт — в списке с тем, что было и что чинили", [поля(x, "car", "start", "end", "problem", "note", "km", "kmOut", "delta") for x in r["state"]["repairs"]],
       [("car_5", д(3), ДЕНЬ, "Стук", "Стойки", 54010, 54050, 40)])
    eq("открытых ремонтов в журнале не осталось", await db._db.car_repairs.count_documents({"back_at": None}), 0)
    await нельзя("не в ремонте", "409 changed", "car.repair_out", id="car_5")
    новая = (await дело("car.add", model="Kia Rio", color="серый", plate="W 22222"))["open"][1]
    мой, их = [await db._db.cars.find_one({"_id": i}) for i in (новая, await db.car_add("Kia Rio", "серый", "W 33333", 700001))]
    eq("запись машины — того же вида, что и от прежней страницы (и отметка «своя»)", ({k: type(v) for k, v in мой.items() if k != "own"}, мой["own"]), ({k: type(v) for k, v in их.items()}, True))
    # удаление
    ключ = (await дело("item.add", group="Ключи", name="Ключ 4"))["open"][1]
    await дело("item.give", id=ключ, to="car_4")
    await круг("удалили машину: водитель и вещь от неё свободны", "car.remove", "M 51410 · удалена из списка · 53 100 км · Без повреждений", "M 51410 → снова в списке",
               id="car_4", exams={"car_4": {**цел, "km": 53100}})
    r = await дело("car.remove", id="car_4")
    eq("её нет ни в списке, ни у вещи, ни в «Финансах»", ([c["id"] for c in r["state"]["cars"] if c["id"] == "car_4"], где(r["state"]["items"], ключ)["holders"],
                                                         await db._db.cars.count_documents({"_id": "car_4"}), await db._db.hub_cars_off.count_documents({})), ([], [], 0, 1))


# ── З. аренда ──────────────────────────────────────────────────────────────
async def аренда():
    раздел("З. Рентакары и договоры")
    v = await вид()
    р1, р2 = (next((r["id"] for r in v["rents"] if r["name"] == n), "") for n in ("Рент 1", "Рент 2"))
    await круг("свой рентакар", "rent.add", "Орион · добавлен", "Орион → запись убрана", name="Орион", phone="+971 4 000 0000")
    r = await нельзя("такой уже есть", "409 dup_rent @name", "rent.add", name=" рент  1")
    eq("и какой", r["id"], р1)
    await нельзя("название рента из «Финансов» правят там", "409 linked_name @name", "rent.edit", id=р1, name="Рент Один")
    await круг("контакты рента", "rent.edit", "Рент 1 · Контакт · — → Анна · Условия · — → Залог 3000", "Рент 1 · Контакт · Анна → — · Условия · Залог 3000 → —", id=р1, name="Рент 1", contact="Анна", note="Залог 3000")
    await дело("rent.edit", id=р1, name="Рент 1", contact="Анна")
    день = lambda n: {"start": д(n), "end": д(-30)}
    await круг("договор машины того же рента", "contract.add", "K 40218 · Рент 1 · Д-1", "K 40218 · договор Д-1 → запись убрана", rent=р1, car="car_2", name="Д-1", **день(40), limit=3000, extra="0,75")
    r = await нельзя("машина за другим рентом — сначала спросить", "409 other_rent @rent", "contract.add", rent=р1, car="car_3", name="Д-2", **день(40))
    eq("и за каким", r["rent"], "Рент 2")
    await круг("подтвердили — переехала, и в «Финансах» тоже", "contract.add", "M 51309 · Рент 2 → Рент 1 · Д-2", "M 51309 · договор Д-2 → запись убрана", rent=р1, car="car_3", name="Д-2", confirm=True, **день(40))
    r = await дело("contract.add", rent=р1, car="car_3", name="Д-2", confirm=True, **день(40))
    eq("у машины теперь этот рент — его видит и «Бюджет»", (await db._db.cars.find_one({"_id": "car_3"}))["rent"], "Рент 1")
    await назад(r)
    await круг("новый рентакар и новая машина одной записью", "contract.add", "Z 77 · новая машина → Орион · Д-3", "Z 77 · договор Д-3 → запись убрана",
               rent="new", newRent={"name": "Орион"}, car="new", newCar={"model": "Kia Rio", "color": "серый", "plate": "z 77"}, name="Д-3", **день(0))
    await круг("своя машина стала арендованной", "contract.add", "T 84107 · своя → Рент 1 · Д-4", "T 84107 · договор Д-4 → запись убрана", rent=р1, car="car_7", name="Д-4", **день(0))
    r = await дело("contract.add", rent=р1, car="car_2", name="Д-1", **день(40), limit=3000, extra="0,75")
    дог = r["open"][1]
    eq("цена лишнего километра — с копейками, у машины — договор", (где(r["state"]["contracts"], дог)["extra"], где(r["state"]["cars"], "car_2")["contract"]), (0.75, дог))
    await нельзя("у машины уже есть договор", "409 leased @car", "contract.add", rent=р1, car="car_2", name="Д-9", **день(1))
    await нельзя("номер договора у рента один", "409 dup_contract @name", "contract.add", rent=р1, car="car_1", name="д-1", **день(1))
    await нельзя("начало в будущем", "400 future_start @start", "contract.add", rent=р1, car="car_1", name="Д-9", start=д(-1), end=д(-9))
    await нельзя("возврат раньше начала", "400 early_end @end", "contract.add", rent=р1, car="car_1", name="Д-9", start=д(1), end=д(2))
    await нельзя("цена без лимита", "400 empty @limit", "contract.add", rent=р1, car="car_1", name="Д-9", **день(1), extra=1)
    r = await нельзя("пробег при получении больше того, что машина показала позже", "409 base_km @baseKm", "contract.add", rent=р1, car="car_1", name="Д-9", **день(5), baseKm=60000)
    eq("и сколько она показала", r["km"], 50000)
    await круг("правка договора", "contract.edit", "K 40218 · Лимит · 3 000 км → 3 500 км · Сверх лимита · 0,75 AED → 1 AED", "K 40218 · Лимит · 3 500 км → 3 000 км · Сверх лимита · 1 AED → 0,75 AED",
               id=дог, rent=р1, name="Д-1", **день(40), limit=3500, extra=1)
    await круг("договор переписали на другой рент", "contract.edit", "K 40218 · Рентакар · Рент 1 → Рент 2", "K 40218 · Рентакар · Рент 2 → Рент 1", id=дог, rent=р2, name="Д-1", **день(40), limit=3000, extra="0.75", confirm=True)
    await круг("продлили", "contract.renew", "K 40218 · возврат · 16 апреля → 16 мая · лимит · 3 000 км → 4 000 км", "K 40218 · возврат · 16 мая → 16 апреля · лимит · 4 000 км → 3 000 км", id=дог, end="2027-05-16", limit=4000)
    r = await нельзя("продлить на тот же день", "400 same_end @end", "contract.renew", id=дог, end=д(-30), limit=3000)
    eq("и какой сейчас", r["end"], д(-30))
    await нельзя("лимит убрали, а цена сверх него осталась", "400 empty @limit", "contract.renew", id=дог, end="2027-05-16")
    await нельзя("арендованную машину из списка не удалить", "409 leased", "car.remove", id="car_2")
    ключ = (await дело("item.add", group="Ключи", name="Ключ 2"))["open"][1]
    await дело("item.give", id=ключ, to="car_2")
    await нельзя("вернуть раньше последнего показания", "400 bad_return @day", "contract.return", id=дог, day=д(3))
    await нельзя("и завтрашним днём", "400 bad_return @day", "contract.return", id=дог, day=д(-1))
    r = await круг("машину вернули рентакару", "contract.return", "K 40218 · Рент 1 → возвращена 17 марта · 51 400 км · Без повреждений", "K 40218 · возвращена 17 марта → Рент 1",
                   id=дог, day=ДЕНЬ, exams={"car_2": {"km": 51400, "state": "ok"}})
    eq("на «Готово»: водитель без машины, ключ свободен", r["pairs"], [["Рентакар", "Рент 1"], ["Машина", "K 40218"], ["Водитель", "Богдан → без машины"], ["Ключ 2", "свободно"],
                                                                     ["Возврат", "17 марта"], ["Пробег", "51\u00a0400 км"]])
    r = await дело("contract.return", id=дог, day=ДЕНЬ)
    c, a = где(r["state"]["cars"], "car_2"), где(r["state"]["contracts"], дог)
    eq("из списка ушла, у договора осталась", (c["removed"], c["driver"], a["returned"], await db._db.cars.count_documents({"_id": "car_2"})), (True, "", ДЕНЬ, 0))
    await нельзя("возвращённый договор не правят", "409 changed", "contract.renew", id=дог, end="2027-05-16")
    r5 = (await дело("contract.add", rent=р2, car="car_5", name="Р-5", **день(20)))["open"][1]
    await нельзя("машину из ремонта рентакару не вернуть", "409 in_repair", "contract.return", id=r5, day=ДЕНЬ)
    # связь с «Финансами»
    await прямо("cars", "car_5", rent="Рент 3")
    eq("машину переставили в «Финансах» — договор говорит, куда", где((await вид())["contracts"], r5)["moved"], "Рент 3")
    код, _ = await зови("/api/owner/finance/book/budget", {"month": "2027-03", "id": "L1", "name": "Рент Один", "plan": 9000, "group": "car", "next": "2027-03-07"}, корень="")
    r = где((await вид())["rents"], р1)
    eq("рент переименовали в «Финансах» — контакты остались за ним", (код, r["name"], r["contact"], r["linked"], где((await вид())["cars"], "car_1")["rent"]), (200, "Рент Один", "Анна", True, р1))
    await db._db.fin_budget_lines.delete_one({"_id": "L3"})
    r = next((x for x in (await вид())["rents"] if x["name"] == "Рент 3"), Пусто())
    eq("статьи рента в этом месяце нет — рент виден, оплаты не выдумываем", (r["linked"], r["bill"]), (False, None))


# ── И. вход в приложение ─────────────────────────────────────────────────────
class _Бот:
    def __init__(self): self.сказал = []
    async def send_message(self, chat, text, **k): self.сказал.append((chat, text))


async def старт(код, uid, имя="Инга"):
    """Человек открыл ссылку в боте операторов: настоящий обработчик /start."""
    бот = _Бот()

    class Письмо:
        async def delete(self): pass
        async def reply_text(self, t, **k): бот.сказал.append((uid, t))
    u = type("U", (), {"effective_user": type("P", (), {"id": uid, "first_name": имя, "username": ""})(), "message": Письмо(), "effective_message": Письмо()})()
    await operator_bot.cmd_start(u, type("C", (), {"args": ["op_" + код], "bot": бот})())
    return [t for _, t in бот.сказал]


async def шофёр(ссылка, uid, имя="Игнат"):
    """Водитель открыл ссылку и нажал Start: настоящий обработчик его бота — с тем, что стоит в самой ссылке."""
    сказал = []

    class Письмо:
        chat_id, message_id, text = uid, 1, "/start"
        async def reply_text(self, t, **k): сказал.append(t); return self

    async def мимо(*a, **k): pass
    driver_bot._tell_owners = driver_bot._menu_for = мимо                 # в телеграм тест не ходит
    u = type("U", (), {"effective_user": type("P", (), {"id": uid, "first_name": имя, "username": ""})(), "message": Письмо(), "get_bot": lambda s: None})()
    await driver_bot.cmd_start(u, type("C", (), {"args": [x for x in [ссылка.partition("?start=")[2]] if x], "bot": None})())
    return сказал[0].split(" · ")[0].split(".")[0] if сказал else ""


async def панель(uid):
    """Что ответит панель оператора этому аккаунту."""
    ЛЮДИ["проба"] = (uid, Т_ОПЕР)
    код, r = await зови("/api/operator/ping", кто="проба", корень="")
    return код, r["pinned"]


async def доступ():
    раздел("И. Вход в приложение")
    секреты = []
    # водитель
    r = await дело("access.issue", id="Игнат")
    т = r["ticket"]; секреты += [т["code"]]
    eq("водителю — одноразовая ссылка", (r["event"]["text"], т["link"] == f"https://t.me/test_driver_bot?start=drv_{т['code']}", len(т["code"]), т["until"], r["event"]["can"]),
       ("Вход в приложение · Игнат · доступ не выдан → ссылка выдана до 24 марта", True, 8, "2027-03-24", False))
    eq("возврата у такой записи нет", (await назад(r))["код"], 409)
    v = await вид()
    два = await asyncio.gather(*[дело("access.issue", id="Игнат", видел=v["ver"]) for _ in "12"])
    eq("двое разом выдают новую ссылку — действует одна, второму «Уже поменяли»", sorted(x["код"] for x in два), [200, 409])
    т = next((x["ticket"] for x in два if x["код"] == 200), Пусто()); секреты += [т["code"]]
    код, t = await зови("/ticket?id=" + urllib.parse.quote("Игнат"))
    eq("посмотреть ссылку ещё раз — та же, срок прежний", (код, t["code"], t["until"]), (200, т["code"], т["until"]))
    r2 = await дело("access.issue", id="Игнат"); секреты += [r2["ticket"]["code"]]
    eq("новая ссылка — прежняя не действует", (r2["event"]["text"], await db.link_driver(т["code"], 700850, {"first_name": "И"})),
       ("Вход в приложение · Игнат · ссылка выдана до 24 марта → новая ссылка до 24 марта", None))
    экран = await вид()
    eq("водитель открыл ссылку и нажал Start — вошёл; второму по ней же нельзя", [await шофёр(r2["ticket"]["link"], 700850), await шофёр(r2["ticket"]["link"], 700852)],
       ["Готово: вы подключены как Игнат", "Ссылка недействительна или уже использована"])
    u = await дело("access.revoke", id="Игнат", видел=экран["ver"])
    eq("отозвать не успели — уже вошёл: «Уже поменяли», вход открыт", (отказ(u), где(u["state"]["people"], "Игнат")["link"]["state"]), ("409 changed", "open"))
    код, t = await зови("/ticket?id=" + urllib.parse.quote("Игнат"))
    eq("по ссылке уже вошли — показывать нечего: адреса бота без кода нет, на экране новое состояние", (код, t["error"], "t.me/" in json.dumps(t), где(t["state"]["people"], "Игнат")["link"]["state"]),
       (409, "changed", False, "open"))
    r = await дело("access.issue", id="Игнат"); т = r["ticket"]; секреты += [т["code"]]
    eq("вошедшему — новая ссылка с кодом: прежний телефон уже не внутри, новый входит по ней", (r["event"]["text"], т["link"] == f"https://t.me/test_driver_bot?start=drv_{т['code']}",
        (await db._db.drivers.find_one({"name": "Игнат"})).get("telegram_id"), await шофёр(т["link"], 700853), (await db._db.drivers.find_one({"name": "Игнат"}))["telegram_id"]),
       ("Вход в приложение · Игнат · вход открыт → ссылка выдана до 24 марта", True, None, "Готово: вы подключены как Игнат", 700853))
    r = await дело("access.revoke", id="Лев")
    eq("отозвали невыбранную", (r["event"]["text"], (await db._db.drivers.find_one({"name": "Лев"}))["code"], где(r["state"]["people"], "Лев")["link"]["state"]),
       ("Вход в приложение · Лев · ссылка выдана до 22 марта → доступ не выдан", None, "none"))
    await нельзя("отзывать больше нечего", "409 changed", "access.revoke", id="Лев")
    eq("и показывать нечего", (await зови("/ticket?id=" + urllib.parse.quote("Лев")))[0], 409)
    # вошёл ровно между чтением и записью
    r = await дело("access.issue", id="Лев"); секреты += [r["ticket"]["code"]]
    читает = state.load

    async def успел(*a, **k):
        b = await читает(*a, **k)
        if r["ticket"]["code"]:
            код_, r["ticket"]["code"] = r["ticket"]["code"], ""
            await db.link_driver(код_, 700851, {"first_name": "Л"})
        return b
    v = await вид()
    state.load = успел
    u = await дело("access.revoke", id="Лев", видел=v["ver"])
    state.load = читает
    eq("вошёл в тот же миг, когда отзывали, — вход не закрываем", (отказ(u), (await db._db.drivers.find_one({"name": "Лев"}))["telegram_id"]), ("409 changed", 700851))
    # трекер
    r = await дело("access.tracker", id="Артём", on=True)
    текст = r["tracker"]["text"]
    ключ = re.search(r"\): (\S+)", текст).group(1)
    секреты.append(ключ)
    eq("трекер выдан: настройка — одним ответом", (r["event"]["text"], "https://track.test" in текст, где(r["state"]["people"], "Артём")["tracker"]), ("Трекер · Артём · не выдан → выдан", True, True))
    await нельзя("второй раз", "409 changed", "access.tracker", id="Артём", on=True)
    будил, drv_gone.wake = [0], lambda: будил.__setitem__(0, будил[0] + 1)
    r = await дело("access.close", id="Артём")
    eq("закрыли вход водителю: телефон отвязан, трекер забран, прежний телефон чистим", (r["event"]["text"], где(r["state"]["people"], "Артём")["link"]["state"], где(r["state"]["people"], "Артём")["tracker"],
                                                                                    (await db._db.drivers.find_one({"name": "Артём"})).get("telegram_id"), будил[0]),
       ("Вход в приложение · Артём · вход открыт → доступ не выдан", "none", False, None, 1))
    r = await дело("access.issue", id="Виктор"); секреты += [r["ticket"]["code"]]
    eq("новый телефон: старый теряет доступ сразу", (r["event"]["text"], (await db._db.drivers.find_one({"name": "Виктор"})).get("telegram_id"), будил[0]),
       ("Вход в приложение · Виктор · вход открыт → ссылка выдана до 24 марта", None, 2))
    await нельзя("вход закрыл сторож — ссылка не поможет", "409 blocked", "access.issue", id="Захар")
    r = await дело("access.unlock", id="Захар")
    eq("открыли", (r["event"]["text"], где(r["state"]["people"], "Захар")["blocked"]), ("Доступ · Захар · вход закрыт → вход открыт", ""))
    await нельзя("открывать больше нечего", "409 changed", "access.unlock", id="Захар")
    # у кого приложения нет
    await нельзя("ученику ссылки нет", "400 no_app", "access.issue", id="Тимур")
    await нельзя("старшему STAR доступ выдаёт владелец в своём месте", "400 no_app", "access.issue", id="Старший")
    eq("старшему оператору — только владелец", (отказ(await дело("access.issue", id="Савва", кто="старший")), (await зови("/ticket?id=" + urllib.parse.quote("Савва"), кто="старший"))[0]), ("403 owner_only", 403))
    await нельзя("уехавшему — нет", "409 changed", "access.issue", id="Остап")
    # оператор
    eq("чужого в панель не пускают", await панель(700901), (403, {}))
    await дело("person.add", role="Оператор", name="Инга")
    r = await дело("access.issue", id="Инга"); т = r["ticket"]; секреты += [т["code"]]
    eq("оператору — ссылка его бота", (r["event"]["text"], т["link"] == f"https://t.me/test_op_bot?start=op_{т['code']}", len(т["code"])), ("Вход в приложение · Инга · доступ не выдан → ссылка выдана до 24 марта", True, 10))
    eq("чужой код, общий планшет, водитель — не входят", [(await старт("НЕТТАКОГО", 700901)), (await старт(т["code"], 700601)), (await старт(т["code"], 700802))],
       [["⛔ " + operator_bot.BIND_NO["dead"]], ["⛔ " + operator_bot.BIND_NO["device"]], ["⛔ " + operator_bot.BIND_NO["driver"]]])
    сказал = await старт(т["code"].lower(), 700901)
    eq("открыл ссылку — доступ есть: бот, панель, рассылки", (сказал[0], await панель(700901), 700901 in op_access.ids(), staff.operator_by_tg(700901)),
       ("✅ Инга, доступ открыт.", (200, "Инга"), True, "Инга"))
    eq("второй по той же ссылке не войдёт", (await старт(т["code"], 700902), (await панель(700902))[0]), (["⛔ " + operator_bot.BIND_NO["dead"]], 403))
    r = await дело("access.issue", id="Инга"); т = r["ticket"]; секреты += [т["code"]]
    eq("вошедшему оператору — тоже новая ссылка: прежний вход закрыт сразу", (r["event"]["text"], т["link"] == f"https://t.me/test_op_bot?start=op_{т['code']}", где(r["state"]["people"], "Инга")["link"]["state"],
        (await панель(700901))[0], 700901 in op_access.ids()), ("Вход в приложение · Инга · вход открыт → ссылка выдана до 24 марта", True, "invited", 403, False))
    eq("по ней входят и с того же телефона", ((await старт(т["code"], 700901))[0], await панель(700901)), ("✅ Инга, доступ открыт.", (200, "Инга")))
    r = await дело("access.close", id="Инга")
    eq("закрыли — панель не пускает", (где(r["state"]["people"], "Инга")["link"]["state"], (await панель(700901))[0], 700901 in op_access.ids()), ("none", 403, False))
    r = await дело("access.issue", id="Инга"); секреты += [r["ticket"]["code"]]
    СУТКИ[0] = 8
    eq("через восемь дней ссылка не действует", (await старт(r["ticket"]["code"], 700901), где((await вид())["people"], "Инга")["link"]["state"]), (["⛔ " + operator_bot.BIND_NO["dead"]], "none"))
    СУТКИ[0] = 0
    r = await дело("access.issue", id="Инга"); секреты += [r["ticket"]["code"]]
    u = await дело("access.revoke", id="Инга")
    eq("отозвали ссылку оператора", (u["event"]["text"], await старт(r["ticket"]["code"], 700901)), ("Вход в приложение · Инга · ссылка выдана до 24 марта → доступ не выдан", ["⛔ " + operator_bot.BIND_NO["dead"]]))
    # оператор из настроек сервера
    eq("оператор из настроек сервера — внутри", await панель(700501), (200, "Олеся"))
    r = await дело("access.issue", id="Олеся"); секреты += [r["ticket"]["code"]]
    eq("новая ссылка и ему: прежний вход закрыт, хотя он в настройках", ((await панель(700501))[0], 700501 in op_access.ids(), где(r["state"]["people"], "Олеся")["link"]["state"]), (403, False, "invited"))
    await старт(r["ticket"]["code"], 700501, "Олеся")
    eq("вошла по ней с того же телефона — снова внутри", (await панель(700501), 700501 in op_access.ids()), ((200, "Олеся"), True))
    await дело("access.close", id="Олеся")
    eq("закрыли и ему: панель, рассылки, поддержка", ((await панель(700501))[0], 700501 in op_access.ids(), 700501 in stock_alerts._operator_ids() if hasattr(stock_alerts, "_operator_ids") else False), (403, False, False))
    r = await дело("access.issue", id="Олеся"); секреты += [r["ticket"]["code"]]
    await старт(r["ticket"]["code"], 700903, "Олеся")
    eq("вошла с нового телефона: он работает, прежний — нет", (await панель(700903), (await панель(700501))[0]), ((200, "Олеся"), 403))
    await db.fin_person_set("Олеся", {"work": [{"from": "2026-02-10", "to": д(1)}]})
    await staff.sync(force=True)
    eq("уехала — и входа нет", ((await панель(700903))[0], 700903 in op_access.ids()), (403, False))
    # ученик → водитель
    r = await дело("trainee.promote", id="Тимур", area="B5"); секреты += [r["ticket"]["code"]]
    eq("ученик стал водителем: район, ссылка, роль", (r["event"]["text"], поля(где(r["state"]["people"], "Тимур"), "role", "area", "roster"), где(r["state"]["people"], "Тимур")["link"]["state"]),
       ("Тимур · ученик → водитель · B5 · ссылка выдана до 24 марта", ("Водитель", "B5", True), "invited"))
    всё = json.dumps([await db._db[c].find({}).to_list(None) for c in ("hub_events", "hub_ops")], default=str, ensure_ascii=False)
    код, h = await зови("/history")
    eq("секретов для проверки", len([s for s in секреты if s]), 14)
    eq("кода и ключа нет ни в журнале, ни в сохранённых ответах", [s for s in секреты if s in всё], [])
    eq("ни в ответе истории, ни в логе", [s for s in секреты if s in json.dumps(h, ensure_ascii=False) or any(s in l for l in ЖУРНАЛ.строки)], [])


# ── К. CHECK ───────────────────────────────────────────────────────────────
async def строка(iid, день=""):
    код, r = await зови("/api/owner/checklist" + (f"?day={день}" if день else ""), корень="")
    return next((x for x in r["rows"] if x["id"] == iid), Пусто())


async def чек():
    раздел("К. CHECK: «Сроки» и «Оплаты аренды»")
    r = await строка("visas")
    eq("«Сроки»: сколько, ближайшие три и остаток", поля(r, "t", "s", "n", "state", "go"),
       ("Сроки · 4", "Артём виза 15.03 · Виктор виза 20.03 · Денис виза 23.03 · ещё 1", 4, "late", "visas"))
    eq("то же число, что на странице", r["n"], len(state.due(await state.load())))
    a = await строка("rents")
    eq("«Оплаты аренды»: просрочено, сегодня, скоро", поля(a, "t", "s", "n", "state", "go", "till"),
       ("Оплаты аренды · 3", "Рент 1 просрочено · Рент 2 сегодня · Рент 3 22.03", 3, "late", "rents", "2027-03-24"))
    eq("в строке — сами платежи и чьи машины; оплаченного нет", [(x["name"], x["amount"], x["late"], x["plates"]) for x in a["bills"]],
       [("Рент 1", 9000, True, ["K 40117", "K 40218"]), ("Рент 2", 12000, False, ["M 51309", "R 62501"]), ("Рент 3", 8000, False, [])])
    await дело("due.set", key="car:car_1:Страховка", date=ДЕНЬ)
    await дело("due.set", key="person:Глеб:Emirates ID", date=д(-20))
    eq("страховка и документ — в той же строке", поля(await строка("visas"), "s", "n"), ("Артём виза 15.03 · K 40117 страховка 17.03 · Виктор виза 20.03 · ещё 3", 6))
    код, _ = await зови("/api/owner/checklist/mark", {"day": ДЕНЬ, "item": "visas_later", "done": True}, корень="")
    eq("«Отложить до завтра» убирает сроки, но не оплаты", (код, await строка("visas"), (await строка("rents"))["n"]), (200, {}, 3))
    СУТКИ[0] = 1
    eq("завтра сроки возвращаются сами", (await строка("visas"))["n"], 6)
    СУТКИ[0] = 0
    await зови("/api/owner/checklist/mark", {"day": ДЕНЬ, "item": "visas_later", "done": False}, корень="")
    платёж = lambda i, lid, back=0: db._db.fin_entries.insert_one({"_id": i, "day": д(back), "book": "rp", "amount": 9000, "who": "", "line": lid, "kind": "", "by": "Старший", "at": Часы.now(timezone.utc), "comment": ""})
    await платёж("p1", "L1")
    eq("просроченный оплатили — осталось сегодняшнее", поля(await строка("rents"), "s", "state"), ("Рент 2 сегодня · Рент 3 22.03", "now"))
    await платёж("p2", "L2")
    eq("оплатили и его — зелёная до срока", поля(await строка("rents"), "s", "state", "n"), ("Рент 3 22.03", "soon", 1))
    await платёж("p3", "L3")
    eq("платить нечего — строки нет", await строка("rents"), {})
    for k in ("Артём:Виза", "Виктор:Виза", "Денис:Виза"):
        await дело("due.set", key="person:" + k, date="2027-06-01")
    await дело("due.set", key="car:car_1:Страховка", date="2027-06-01")
    eq("ближайший — через девять дней: не «опаздывает»", поля(await строка("visas"), "s", "state"), ("Олеся виза 26.03 · Глеб Emirates ID 06.04", "now"))
    было = state.due
    state.due = lambda *a: 1 / 0
    код, r = await зови("/api/owner/checklist", корень="")
    state.due = было
    eq("раздел не прочитался — остальной чек-лист на месте", (код, len(r["rows"]) > 5), (200, True))


# ── Л. «По районам» ─────────────────────────────────────────────────────────
async def районы():
    раздел("Л. «По районам»")
    код, r = await зови("/districts")
    d, ничьё = Пусто({x["id"]: x for x in r["districts"]}), r["lost"] or Пусто({k: 0 for k in ("net", "gross", "tips", "spend", "total", "done")})
    eq("итог дня: без «без оплаты», «без района» — отдельно", (поля(r["total"], "gross", "orders", "done"), поля(ничьё, "gross", "total", "done")), ((1450, 6, 4), (150, 1, 1)))
    код, f = await зови("/api/owner/finance?period=today", корень="")
    eq("«чистыми» — то же число, что на «Обзоре»", r["total"]["net"], f["revenue"]["current"] - f["tips_out"]["total"] - f["spend_out"]["total"])
    eq("районы и «без района» вместе — ровно итог", [sum(x[k] for x in r["districts"]) + ничьё[k] for k in ("net", "gross", "tips", "spend")], [r["total"][k] for k in ("net", "gross", "tips", "spend")])
    eq("B1: заказы, оценка, в работе, откуда", поля(d["B1"], "total", "done", "gross", "avg", "rating", "votes", "way", "app", "appN", "call", "callN"), (3, 2, 700, 350, 4.5, 2, 1, 400, 1, 300, 1))
    eq("чем платили — в сумме валовая", [(k, d[k]["cash"], d[k]["crypto"], d[k]["debt"], d[k]["cash"] + d[k]["crypto"] + d[k]["wire"] + d[k]["debt"] == d[k]["gross"]) for k in ("B1", "B2")],
       [("B1", 400, 300, 0, True), ("B2", 0, 0, 600, True)])
    eq("отменённый — только в «отменено»", поля(d["B4"], "total", "done", "cancel", "gross"), (1, 0, 1, 0))
    eq("один день — с прошлым", (r["prevDay"], d["B1"]["prev"]["gross"], d["B2"]["prev"]["gross"]), (д(1), 500, 0))
    eq("операторы и водители района", ([(x["name"], x["done"], x["gross"]) for x in d["B1"]["operators"] if x["kind"] == "operator"], [(x["name"], x["done"], x["gross"]) for x in d["B1"]["drivers"]]),
       ([("Олеся", 2, 700)], [("Артём", 2, 700), ("Богдан", 0, 0)]))
    eq("старший оператор — по принятым им, чаевых ему не считаем", [(x["name"], x["done"], x["tips"]) for x in r["operators"] if x["kind"] == "senior"], [("Савва", 4, None)])
    await db._db.shift_opens.insert_one({"_id": f"{д(1)}:jvc", "day": д(1), "district": "jvc", "operator": "Жанна", "by_name": "Жанна",
                                         "opened_at": Часы.now(timezone.utc) - timedelta(days=1, hours=8), "drivers": {"Богдан": True}})
    код, y = await зови(f"/districts?from={д(1)}")
    eq("заказ — оператору, который вёл район в тот день", [(x["name"], x["gross"]) for x in y["districts"][0]["operators"] if x["gross"] and x["kind"] == "operator"], [("Жанна", 500)])
    код, m = await зови(f"/districts?from={д(25)}&to={д(0)}")
    eq("период: сравнения нет, уехавший помечен", (поля(где(m["districts"], "B1"), "prev"), [(x["name"], x["gone"]) for x in m["drivers"] if x["gone"]], m["total"]["gross"]), ((None,), [("Остап", True)], 1450 + 500 + 350))
    код, o = await зови(f"/orders?area=B2&from={д(25)}&to={д(0)}")
    eq("заказы района: счёт над списком — длина списка, новые сверху", (o["count"], [(x["day"], x["price"], x["status"]) for x in o["list"]], o["gone"]), (2, [(ДЕНЬ, 600, "done"), (д(20), 350, "done")], ["Остап"]))
    код, o = await зови("/orders?area=B1")
    eq("в работе и доставленные — в одном списке", sorted((x["price"], x["status"]) for x in o["list"]), [(250, "way"), (300, "done"), (400, "done")])


# ── М. снимки осмотров ──────────────────────────────────────────────────────
async def снимки():
    раздел("М. Снимки осмотров")
    кадр = b"\xff\xd8\xff" + b"0" * 4000
    код, r = await зови("/photo", {"photo": "data:image/jpeg;base64," + base64.b64encode(кадр).decode()})
    pid = r["id"]
    код, g = await зови("/photo?id=" + pid)
    eq("снимок принят и отдаётся тем же", (код, g["сырое"] == кадр, g["вид"]), (200, True, "image/jpeg"))
    await нельзя("снимок, которого нет", "400 no_photo @pics", "car.take", id="car_1", exams={"car_1": {"state": "ok", "pics": ["pic_нет"]}})
    await нельзя("больше десяти", "400 many_photos @pics", "car.take", id="car_1", exams={"car_1": {"state": "ok", "pics": [pid] * 11}})
    код, r2 = await зови("/photo", {"photo": base64.b64encode(кадр).decode()})
    r = await дело("car.take", id="car_1", exams={"car_1": {"state": "ok", "pics": [pid], "dial": r2["id"]}})
    e = где(r["state"]["cars"], "car_1")["exams"][0]
    eq("снимки и одометр — в осмотре", (e["pics"], e["dial"]), ([pid], r2["id"]))
    код, ничей = await зови("/photo", {"photo": base64.b64encode(кадр).decode()})
    СУТКИ[0] = 3
    await зови("/photo", {"photo": base64.b64encode(кадр).decode()})
    eq("ничей снимок через два дня убран, взятые осмотром — на месте", [(await зови("/photo?id=" + i))[0] for i in (ничей["id"], pid, r2["id"])], [404, 200, 200])
    СУТКИ[0] = 0


# ── Н. журнал пробега и оплаты ────────────────────────────────────────────────
async def книги():
    раздел("Н. Журнал пробега и оплаты рентакарам")
    await дело("car.take", id="car_1", exams={"car_1": {"km": 50200}})
    await дело("car.km_ask", id="car_3", reading="Виктор:car_3:2")
    код, m = await зови("/mileage?month=2027-03")
    eq("погашенного показания в журнале нет", "car_3" in m["cars"], False)
    eq("показания месяца: кто, сколько, разница с прошлым", [поля(x, "by", "km", "delta", "senior", "photo") for x in m["cars"]["car_1"]], [("AMBAR", 50200, 200, True, False), ("Артём", 50000, 2000, False, True)])
    eq("бензин — по машинам, которые назвали", (m["fuel"], m["months"]), ({"car_1": 200}, ["2027-03", "2027-02"]))
    код, p = await зови("/payments")
    имя = {r["id"]: r["name"] for r in (await вид())["rents"]}
    eq("оплачено — без залога", [(имя[x["rent"]], x["amount"], x["day"], x["note"]) for x in p["paid"]], [("Рент 4", 7000, д(7), "за март")])
    eq("залог — отдельно", [(имя[x["rent"]], x["amount"], x["left"], x["open"]) for x in p["deposits"]], [("Рент 2", 3000, 3000, True)])
    eq("и залог срока не закрывает", где((await вид())["rents"], next((r for r, n in имя.items() if n == "Рент 2"), ""))["bill"]["paid"], "")


# ── О. вписанные в ведомость руками ─────────────────────────────────────────
async def руками():
    """Офис, водитель и оператор, которых вписали в «Зарплаты», а не завели в «Районах»."""
    раздел("О. Кого вписали в ведомость руками")
    ВЕД = "/api/owner/finance/book/pay/"
    вписали = []
    for имя, роль, район in (("Павел", "other", ""), ("Роман", "driver", "bbay"), ("Рустам", "driver", ""), ("Инга", "operator", ""), ("Яна", "senior", "")):
        вписали.append((await зови(ВЕД + "person", {"name": имя, "role": роль, "district": район}, корень=""))[0])
    вписали.append((await зови(ВЕД + "month", {"name": "Роман", "month": ДЕНЬ[:7], "field": "rate", "value": 3100}, корень=""))[0])
    eq("вписали пятерых, одному — оклад", вписали, [200] * 6)
    v = await вид()
    кто = lambda s, имя: (*поля(где(s["people"], имя), "role", "area", "roster"), где(s["people"], имя)["link"]["kind"], где(s["people"], имя)["link"]["state"])
    eq("в команде все: офису входа нет, остальным можно выдать", [кто(v, n) for n in ("Павел", "Роман", "Рустам", "Инга", "Яна")],
       [("Офис", "", False, "", "none"), ("Водитель", "B2", False, "driver", "none"), ("Водитель", "", False, "driver", "none"), ("Оператор", "", False, "operator", "none"),
        ("Старший оператор", "", False, "operator", "none")])
    eq("смены и районы о них не знают", ([a["id"] for a in v["areas"] if any(n in json.dumps(a, ensure_ascii=False) for n in ("Роман", "Рустам", "Павел", "Инга"))],
                                         [где(v["people"], n)["duty"] for n in ("Роман", "Рустам", "Павел")]), ([], ["", "", ""]))
    # пока в реестре его нет
    await нельзя("район не меняют", "400 bad_area @area", "person.area", id="Роман", area="B3")
    await нельзя("и перестановкой тоже", "400 bad_area @person:Роман", "roster", draft={"person:Роман": {"base": "B2", "next": "B3"}})
    await нельзя("машину не закрепляют", "409 changed", "car.driver", id="car_7", to="Роман")
    await нельзя("учеников не дают", "400 no_mentor @mentor", "person.add", role="Ученик", name="Кто-то", mentor="Роман")
    await нельзя("трекера нет", "400 no_app", "access.tracker", id="Роман", on=True)
    await нельзя("закрывать нечего", "400 no_app", "access.close", id="Роман")
    await нельзя("офису ссылку не выдать", "400 no_app", "access.issue", id="Павел")
    await нельзя("черновик не того вида — отказ, а не сбой", "400 bad_key", "roster", draft={"Роман": "B2"})
    await нельзя("и у человека", "409 changed", "roster", draft={"person:Артём": "B2"})
    await нельзя("первой ссылке нужен район", "400 no_area @area", "access.issue", id="Роман")
    await нельзя("и настоящий", "400 no_area @area", "access.issue", id="Роман", area="B9")
    # ссылка не вышла — всё как было
    связь, было = db.set_driver_code, await база()

    async def нет_связи(*a, **k):
        raise RuntimeError("нет связи")
    db.set_driver_code = нет_связи
    r = await дело("access.issue", id="Роман", area="B3")
    db.set_driver_code = связь
    eq("код не записался — ни в реестре, ни в ведомости ничего не осталось", (r["код"] >= 500, разница(было, await база())), (True, []))
    # вышла
    r = await дело("access.issue", id="Роман", area="B3")
    eq("первая ссылка ставит водителя на район", (r["event"]["text"], кто(r["state"], "Роман"), "Роман" in staff.DISTRICT_DRIVERS["silicon"], len(r["ticket"]["code"])),
       ("Вход в приложение · Роман · B3 · доступ не выдан → ссылка выдана до 24 марта", ("Водитель", "B3", True, "driver", "invited"), True, 8))
    b = (await зови("/api/owner/finance/book?month=" + ДЕНЬ[:7], корень=""))[1]
    eq("в ведомости он один, оклад прежний", [(p["role"], p["rate"], p["manual"]) for p in b["pay"]["people"] if p["name"] == "Роман"], [("driver", 3100, False)])
    eq("дальше он как все: вошёл, переставили, дали машину", ((await db.link_driver(r["ticket"]["code"], 700860, {"first_name": "Р"}) or {}).get("name"),
                                                             (await дело("person.area", id="Роман", area="B1"))["event"]["text"], (await дело("car.driver", id="car_7", to="Роман"))["event"]["text"]),
       ("Роман", "Роман · B3 → B1", "Роман → T 84107"))
    await db.driver_add("Рустам", "tecom", 700001, test=True)
    await staff.sync(force=True)
    await нельзя("под этим именем в реестре уже есть запись", "409 name_taken @name", "access.issue", id="Рустам", area="B1")
    # операторы
    eq("операторов, вписанных руками, в списках нет", [n for n in ("Инга", "Яна") if n in staff.operator_names()], [])
    await круг("поставили на район — в списках", "roster", "B5 · оператор · Мирон → Инга", "B5 · оператор · Инга → Мирон", draft={"area:B5": {"base": "Мирон", "next": "Инга"}})
    r = await дело("roster", draft={"area:B4": {"base": "Мирон", "next": "Инга"}, "area:B5": {"base": "Мирон", "next": "Инга"}})
    eq("и сразу на два района", (r["код"], [a["op"] for a in r["state"]["areas"]][3:], "Инга" in staff.operator_names()), (200, ["Инга", "Инга"], True))
    т = (await дело("access.issue", id="Инга"))["ticket"]
    eq("вошла по ссылке", ((await старт(т["code"], 700904))[0], await панель(700904)), ("✅ Инга, доступ открыт.", (200, "Инга")))
    eq("перестановку после этого не вернуть: из списков она бы пропала", ((await назад(r))["код"], "Инга" in staff.operator_names()), (409, True))
    await дело("access.issue", id="Яна")
    eq("ссылка без перестановки — тоже в списках", "Яна" in staff.operator_names(), True)


# ── Р. тест-район и трекер старшего ─────────────────────────────────────────
async def тестовый():
    """Тест-водителя видно только в «Тест-районе»: в команде, сменах и сроках его нет."""
    раздел("Р. Тест-район и трекер старшего")
    D, пусто = db._db, {"kind": "driver", "state": "none", "until": ""}
    без = lambda s: json.dumps({**s, "people": [x for x in s["people"] if not x["test"]], "ver": 0, "now": 0}, ensure_ascii=False, sort_keys=True)
    было = без(await вид())
    await db.driver_add("Проба", "jvc", 700001, True)
    await db.visa_set("Проба", {"until": д(-1), "abroad": False, "note": "", "by": "Старший"})
    v = await вид()
    п = где(v["people"], "Проба")
    eq("тест-водитель виден, и помечен только он", ([x["id"] for x in v["people"] if x["test"]], поля(п, "role", "area", "roster", "duty"), п["link"]),
       (["Проба"], ("Водитель", "", False, ""), пусто))
    eq("всё остальное — как без него", без(v) == было, True)
    eq("и в «Сроках» CHECK его нет", "Проба" in {x["name"] for x in state.due(await state.load(light=True))}, False)
    # вход
    r = await дело("access.issue", id="Проба")
    т, запись = r["ticket"], await D.drivers.find_one({"name": "Проба"}) or Пусто()
    eq("ссылка — та же, что у водителей, а он остаётся тестовым", (r["event"]["text"], т["link"] == f"https://t.me/test_driver_bot?start=drv_{т['code']}", запись["code"] == т["code"],
                                                                 запись["test"], запись["district"], await D.fin_people.find_one({"_id": "Проба"})),
       ("Вход в приложение · Проба · доступ не выдан → ссылка выдана до 24 марта", True, True, True, "jvc", None))
    v = await вид()
    два = await asyncio.gather(*[дело("access.issue", id="Проба", видел=v["ver"]) for _ in "12"])
    eq("двое разом выдают новую — действует одна, второму «Уже поменяли»", sorted(x["код"] for x in два), [200, 409])
    т = next((x["ticket"] for x in два if x["код"] == 200), Пусто())
    кто = "/ticket?id=" + urllib.parse.quote("Проба")
    eq("показать её ещё раз", [(await зови(кто))[0], (await зови(кто))[1]["code"] == т["code"]], [200, True])
    r = await дело("access.revoke", id="Проба")
    eq("отозвали", (r["код"], где(r["state"]["people"], "Проба")["link"]), (200, пусто))
    r = await дело("access.issue", id="Проба")
    await db.link_driver(r["ticket"]["code"] or "—", 700860, {"first_name": "П"})
    eq("вошёл — прежней ссылки больше нет", ((await зови(кто))[0], (await зови(кто))[1]["error"]), (409, "changed"))
    # трекер
    r = await дело("access.tracker", id="Проба", on=True)
    т = r["tracker"]["text"]
    eq("трекер ему выдан", (r["event"]["text"], "https://track.test" in str(т)), ("Трекер · Проба · не выдан → выдан", True))
    eq("настройку показать ещё раз — ключ тот же, нового нет", ((await зови(кто + "&what=tracker"))[1]["text"] == т, await D.trackers.count_documents({})), (True, 1))
    eq("точек от него ещё не было", поля((await зови(кто + "&what=tracker"))[1], "day", "time"), ("", ""))
    ключ = (await D.trackers.find_one({}))["_id"]
    for точка, ждём in ((_dt(2027, 3, 17, 8, 20, tzinfo=timezone.utc), ("2027-03-17", "12:20")),
                        (_dt(2027, 3, 16, 22, 10, tzinfo=timezone.utc), ("2027-03-16", "02:10"))):
        await db.tracker_seen(ключ, точка)
        eq(f"последняя точка — часами Дубая, ночь — ещё вчера: {ждём[1]}", поля((await зови(кто + "&what=tracker"))[1], "day", "time"), ждём)
    r = await дело("access.close", id="Проба")
    eq("закрыли вход — и трекер забран", (где(r["state"]["people"], "Проба")["link"]["state"], где(r["state"]["people"], "Проба")["tracker"]), ("none", False))
    eq("трекера нет — и показывать нечего", ((await зови(кто + "&what=tracker"))[0], await D.trackers.count_documents({})), (409, 0))
    # машина
    r = await дело("car.driver", id="car_7", to="Проба", swap=False, exams={})
    eq("машину ему дают, снимка одометра не ждут", (r["event"]["text"], *поля(где(r["state"]["cars"], "car_7"), "driver", "waiting")), ("Проба → T 84107", "Проба", False))
    r = await дело("car.take", id="car_7", exams={})
    eq("и забирают", где(r["state"]["cars"], "car_7")["driver"], "")
    # в команду не входит
    await нельзя("на район его не ставят", "400 bad_area @area", "person.area", id="Проба", area="B2")
    await нельзя("и перестановкой тоже", "400 bad_area @person:Проба", "roster", draft={"person:Проба": {"base": "", "next": "B2"}})
    await нельзя("второго с этим именем не завести", "409 name_taken @name", "person.add", role="Водитель", name="Проба", area="B1")
    # трекер старшего: раньше — кнопка «Трекер STAR», выдавал любой в STAR
    r = await дело("access.tracker", id="Старший", on=True, кто="старший")
    т, ключи = r["tracker"]["text"], await D.trackers.find({}).to_list(None)
    eq("трекер старшему выдаёт любой в STAR", (r["event"]["text"], где(r["state"]["people"], "Старший")["tracker"], [(k["key"], k["label"]) for k in ключи]),
       ("Трекер · Старший · не выдан → выдан", True, [("op:Старший", "Старший (STAR)")]))
    eq("и настройку показывает", (await зови("/ticket?id=" + urllib.parse.quote("Старший") + "&what=tracker", кто="старший"))[1]["text"], т or "—")
    след = json.dumps([await D.hub_events.find({}).to_list(None), await D.hub_ops.find({}).to_list(None), ЖУРНАЛ.строки], default=str, ensure_ascii=False)
    eq("ключа нет ни в журнале, ни в сохранённых ответах, ни в логе", [k["_id"] in след for k in ключи], [False])
    r = await дело("access.tracker", id="Старший", on=False, кто="старший")
    eq("забрали", (r["event"]["text"], где(r["state"]["people"], "Старший")["tracker"]), ("Трекер · Старший · выдан → не выдан", False))
    await нельзя("офису и ученику трекера нет", "400 no_app", "access.tracker", id="Тимур", on=True)


СЦЕНАРИИ = {"А": вход, "Б": журнал, "В": сроки, "Г": телефоны, "Д": вещи, "Е": люди, "Ж": машины, "З": аренда, "И": доступ, "К": чек, "Л": районы,
            "М": снимки, "Н": книги, "О": руками, "Р": тестовый}


async def чисто():
    """После каждой части: ни в состоянии, ни в журнале нет telegram id."""
    все = json.dumps([await вид(), (await зови("/history?month=2027-03"))[1]], ensure_ascii=False)
    eq("telegram id в ответах нет", [t for t in АККАУНТЫ if str(t) in все], [])


async def прогон(какие):
    for k in какие:
        закрыть = await мир()
        try:
            await СЦЕНАРИИ[k]()
            await чисто()
        finally:
            await закрыть()


# ── П. порчи ─────────────────────────────────────────────────────────────
# (что сломано, файл, было, стало, в какой части ловится). Правило, которое держат
# два места сразу, портится в обоих: было и стало — списками.
Я, С, О, Д, Р, Т, П, Ч = ("hub_core.py", "hub_state.py", "hub_ops.py", "hub_access.py", "hub_routes.py", "hub_report.py", "op_access.py", "owner_routes.py")
ПОРЧИ = [
    # вход в раздел
    ("раздел открыт любому", Р, "    @require_owner\n    async def wrapped", "    async def wrapped", "А"),
    ("базы нет — «сбой», а не «базы нет»", Р, "return _j({\"error\": \"db\"}, 503)", "return _j({\"error\": \"db\"}, 500)", "А"),
    ("состояние ложится в кэш", Р, "\"Cache-Control\": \"private, no-store\"", "\"Cache-Control\": \"max-age=60\"", "А"),
    ("без номера запроса тоже пишем", Р, "raise core.Refuse(\"op_id\", status=400)               # без", "pass  # без", "А"),
    ("период из будущего", Р, " or b > core.today()", "", "А"),
    ("период любой длины", Р, " or ops.between(a, b) > 366", "", "А"),
    ("месяц — любая строка", Р, "    if not MONTH.fullmatch(m):\n        raise core.Refuse(\"bad_month\", status=400)\n", "", "А"),
    ("телефоны, выданные раньше, не видны", С, "    _gear(b)\n", "", "А"),
    ("номера без пробелов", С, "\"number\": number_show(x[\"number\"])}", "\"number\": x[\"number\"]}", "А"),
    ("остался после закрытия — и у открытого района", С, "if p[\"duty\"] == \"on\"] if a[\"closed\"] else []", "if p[\"duty\"] == \"on\"]", "А"),
    ("не открыл — и у закрытого ещё района", С, "if p[\"duty\"] == \"late\"] if a[\"open\"] else []", "if p[\"duty\"] == \"late\"]", "А"),
    ("сдача в ремонт пробег не держит", С, "int((a or {}).get(\"baseKm\") or 0), int((c.get(\"repair\") or {}).get(\"km\") or 0), 0)", "int((a or {}).get(\"baseKm\") or 0), 0)", "А"),
    ("оплаченный рент — просрочен", С, "late = bool(s[\"due_day\"]) and not was and", "late = bool(s[\"due_day\"]) and", "А"),
    ("залог — как оплата", С, " and e.get(\"line\") and not e.get(\"deposit\"):", " and e.get(\"line\"):", "Н"),
    ("сторож закрыл — на странице открыт", С, "core.hm(lock.get(\"locked_at\")) if lock else \"\"", "\"\"", "А"),
    ("уехавший — как все", С, "\"left\": gone.get(\"gone\", \"\")", "\"left\": \"\"", "А"),
    # журнал
    ("оборвалось на полпути — сделанное осталось", Я, "        await take_back(done)\n", "", "Б"),
    ("строка истории не легла — правка осталась", Я, "    except Exception:\n        await take_back(ev[\"changes\"])\n        if written:", "    except Exception:\n        if written:", "Б"),
    ("действие вперёд истории", Я, "        await box(\"hub_events\").insert_one(dict(ev))\n        written = True\n        if made.act:\n            await made.act()\n", "        if made.act:\n            await made.act()\n        await box(\"hub_events\").insert_one(dict(ev))\n        written = True\n", "Б"),
    ("действие не вышло — строка о нём осталась", Я, "            await box(\"hub_events\").delete_one({\"_id\": ev[\"_id\"]})\n", "            pass\n", "Б"),
    ("возврат затирает чужую правку", Я, "    if cur is None or not same({f: cur.get(f) for f in was}, was):", "    if cur is None:", "Б"),
    ("вернуть можно и под другой правкой", Я, " and not any(crosses(mine, x) for x in later)", "", "Б"),
    ("возвращённая правка держит нижнюю", Я, "        if ev.get(\"undone\") or ev.get(\"undo_of\"):\n            continue", "        if ev.get(\"undo_of\"):\n            continue", "Б"),
    ("повтор запроса пишет второй раз", Я, "    return await box(\"hub_ops\").find_one({\"_id\": op_id})", "    return None", "Б"),
    ("правка не помечена возвращённой", Я, "{\"$set\": {\"undone\": True, \"undone_at\": at, \"undone_by\": by}}", "{\"$set\": {\"undone_at\": at}}", "Б"),
    ("запертое предлагает «Вернуть»", Я, "if ev.get(\"changes\") and not ev.get(\"locked\") and", "if ev.get(\"changes\") and", "Г"),
    ("в прошлом месяце смотрим только его", С, "        since = await core.events(5000, {\"at\": {\"$gte\": evs[-1][\"at\"]}})", "        since = evs", "Б"),
    ("чужая правка раньше — не проверяем", О, "            if k and self.seen.get(k) != self.b.ver.get(k):", "            if False:", "Б"),
    ("отказ без свежего состояния", Р, "\"what\": str(e), \"state\": await _view(request)}", "\"what\": str(e), \"state\": {}}", "Б"),
    ("подпись — имя аккаунта", Р, "    return staff.display_name(request.get(\"owner_id\"), full)", "    return full", "Б"),
    ("в журнале — номер аккаунта", С, "\"by\": ev.get(\"by\") or \"\",\n            \"group\"", "\"by\": ev.get(\"by_id\") or \"\",\n            \"group\"", "Б"),
    ("версия машины не знает о водителе", С, "(\"model\", \"color\", \"plate\", \"driver\", \"rent\", \"own\")],\n                               c.get(\"at\") if c.get(\"driver\") else None, c.get(\"repair\"))", "(\"model\", \"color\", \"plate\")])", "Б"),
    # сроки
    ("«за пределами» тоже горит", С, "        if not p[\"left\"] and not p[\"terms\"][\"Виза\"][\"outside\"]:", "        if not p[\"left\"]:", "В"),
    ("уехавшие тоже горят", С, "        if not p[\"left\"] and not p[\"terms\"][\"Виза\"][\"outside\"]:", "        if not p[\"terms\"][\"Виза\"][\"outside\"]:", "В"),
    ("порог у всех один", С, "                if n <= t[\"days\"]:", "                if n <= 14:", "К"),
    ("продлили визу — личный порог остался", О, "        new[\"days\"] = usual\n", "        pass\n", "В"),
    ("порог — любой", О, "    if not MIN_DAYS <= days <= usual:", "    if days > 999:", "В"),
    ("пустой срок остаётся записью", О, "None if blank else\n                      {k: new[k]", "\n                      {k: new[k]", "В"),
    ("срок — любой, хоть права оператору", О, "    if name not in allowed:\n        raise Refuse(\"bad_key\", status=400)\n", "", "В"),
    ("дата 30 февраля", О, "    if not state.is_day(v):\n        raise Refuse(\"bad_date\", at=key, status=400)\n", "", "В"),
    # телефоны
    ("номер линии занять можно", О, " \\\n            or any(state.digits(l[\"number\"]) == d for lid, l in x.b.lines.items() if lid != skip):", ":", "Г"),
    ("одинаковые номера сравниваем буквально", О, "    if any(state.digits(t.get(\"number\")) == d for pid", "    if any(t.get(\"number\") == v for pid", "Г"),
    ("номер лежит как ввели", О, "    return state.number_keep(v)\n", "    return v\n", "Г"),
    ("записанный номер можно стереть", О, "    known = t.get(\"number\") or text(x.a, \"number\", 24)", "    known = text(x.a, \"number\", 24)", "Г"),
    ("выдать можно без осмотра", О, "        raise Refuse(\"no_review\", at=\"review\", status=400)", "        r = {\"state\": \"ok\"}", "Г"),
    ("дефект без слова о нём", О, "    if bad and not (areas or note or broken or pics):\n        raise Refuse(\"empty_review\", at=\"review\", status=400)\n", "", "Г"),
    ("второй телефон тому же водителю", О, "    if to.startswith(\"person:\") and any(p.get(\"holder\") == to", "    if False and any(p.get(\"holder\") == to", "Г"),
    ("выдали — отметки «наш телефон» нет", О, "before=rec), _flag(x, to, True)],", "before=rec)],", "Г"),
    ("забрали — отметка осталась", О, "[_phone_put(x, t, **new), _flag(x, t[\"holder\"], False)]", "[_phone_put(x, t, **new)]", "Г"),
    ("вернули сломанным — числится свободным", О, "    to, who, title = BROKEN if rec[\"broken\"] else FREE,", "    to, who, title = FREE,", "Г"),
    ("прежнего держателя не помним", О, "\"prev\": [past] + list(t.get(\"prev\") or [])}", "\"prev\": list(t.get(\"prev\") or [])}", "Г"),
    ("старая отметка аппарат не освобождает", Ч, "            await hub_ops.phone_flag_off(name, _owner_name(request), request.get(\"owner_id\") or 0)", "            pass", "Г"),
    ("новый номер линии видит только страница", О, "    if \"hub_lines\" in colls:\n        await lines_load()\n", "", "Г"),
    ("после перезапуска номер линии прежний", Р, "        await ops.lines_load()\n", "        pass\n", "Г"),
    ("номер сервера записывается как своя правка", О, "    now = None if state.digits(v) == state.digits(l[\"env\"]) else {", "    now = {", "Г"),
    # вещи
    ("планшет сразу у двоих", О, "    if any(h[\"id\"] == to for h in held) or (held and not home):", "    if any(h[\"id\"] == to for h in held):", "Д"),
    ("жильё району", О, "    if home and not to.startswith(\"person:\"):\n        raise Refuse(\"bad_holder\", at=\"to\", status=400)\n", "", "Д"),
    ("дважды в одно жильё", О, "    if any(h[\"id\"] == to for h in held) or (held and not home):", "    if held and not home:", "Д"),
    ("группа «РАЦИИ» — отдельная", О, "    return next((g for g in known if fold(g) == fold(v)), v)", "    return v", "Д"),
    ("машина не знает о выданной ей вещи", О, "\"Прочее\", _item_keys(x, i, x.b.holder_key(to)),", "\"Прочее\", _item_keys(x, i),", "Д"),
    ("у жилья и «Срок»", О, "        return i[\"name\"], (\"Договор\",) if i.get(\"group\") == HOME else (\"Срок\",)", "        return i[\"name\"], (\"Договор\", \"Срок\")", "Д"),
    # люди
    ("на экране было другое — всё равно переставляем", О, "            if p[\"area\"] != base:\n                raise Stale(key)\n", "", "Е"),
    ("вернулся на свой район — перестановка осталась", О, "    now = None if oid == staff.base_district(name) else {", "    now = {", "Е"),
    ("старшего заводит любой старший", О, "    if role in ROLES_BY_OWNER and not x.can_manage:\n        raise Refuse(\"owner_only\", at=\"role\", status=403)\n", "", "Е"),
    ("тёзка уехавшего — просто «имя занято»", О, "    if same and same[\"left\"]:", "    if False:", "Е"),
    ("«артем» и «Артём» — разные", С, ".casefold().replace(\"ё\", \"е\")", ".casefold()", "Е"),
    ("ученик с завтрашнего дня", О, "        if first > today:\n            raise Refuse(\"future_day\", at=\"first\", status=400)\n", "", "Е"),
    ("наставник — кто угодно", О, "        if not mentor or mentor[\"role\"] != DRIVER or not mentor[\"roster\"]:", "        if not mentor:", "Е"),
    ("район у другого оператора — не спросим", О, "            if a[\"op\"] != was:\n                raise Refuse(\"zones_changed\", at=\"zones\")\n", "", "Е"),
    ("новому водителю — чужую машину", О, "            if c.get(\"driver\") or c.get(\"repair\"):\n                raise Refuse(\"car_busy\", at=\"car\")\n", "", "Е"),
    ("ученика убрали — питание осталось", О, "            await db.trainee_days_drop(c[\"id\"],", "            (lambda *a: None)(c[\"id\"],", "Е"),
    ("убрать можно и того, кто уже работал", О, "        await _used(await core.read(\"hub_events\", eid) or {})\n", "", "Е"),
    ("новый оператор в списки не попадает", П, "        if d.get(\"hub\") and d.get(\"role\") in (\"operator\", \"senior\")", "        if False and d.get(\"role\") in (\"operator\", \"senior\")", "Е"),
    ("новый старший STAR — «офис»", С, "(doc.get(\"post\") == \"star\" or p[\"title\"] in staff.SENIOR_STAR_IDS)", "p[\"title\"] in staff.SENIOR_STAR_IDS", "Е"),
    # машины
    ("«K-40117» и «K 40117» — разные номера", О, "    if any(db.car_plate_key(c.get(\"plate\")) == key for cid", "    if any(c.get(\"plate\") == f[\"plate\"] for cid", "Ж"),
    ("цвет требуют и у прежней машины", О, "need=not old or bool(old.get(\"color\"))", "need=True", "Ж"),
    ("записанный цвет можно стереть", О, "need=not old or bool(old.get(\"color\"))", "need=not old", "Ж"),
    ("новая машина — без цвета", О, "need=not old or bool(old.get(\"color\"))", "need=bool(old and old.get(\"color\"))", "Ж"),
    ("арендованную записать своей", О, "    if x.b.lease(cid) or c.get(\"rent\"):\n        raise Refuse(\"leased\")\n", "", "Ж"),
    ("при обмене прежний остаётся без машины", О, "        to = out if swap and y is old else \"\"", "        to = \"\"", "Ж"),
    ("осмотр пишем и пустой", О, "    if km is not None or st or pics or dial:", "    if True:", "Ж"),
    ("прежнее повреждение забыто", О, "\"areas\": list(base[\"areas\"]) if same else [] if st", "\"areas\": [] if same else [] if st", "Ж"),
    ("кто ездил — не пишем", О, "    if frm:\n        changes.append(core.put(\"hub_drives\"", "    if False:\n        changes.append(core.put(\"hub_drives\"", "Ж"),
    ("пробег старшего в журнал не идёт", О, "        if km is not None:\n            changes.append(reading(x, c, km, \"exam\", on, at, exam=rec[\"_id\"]))\n", "", "Ж"),
    ("меньший пробег не переспрашиваем", О, "    if why in ci.ASK and src.get(\"sure\"):", "    if why in ci.ASK:", "Ж"),
    ("подтвердили — переспрашиваем снова", О, "    if why in ci.ASK and src.get(\"sure\"):", "    if False:", "Ж"),
    ("у уехавшего машину не забирали", О, "    if out and not x.b.here(out):\n        raise Refuse(\"not_returned\")", "    if False:\n        raise Refuse(\"not_returned\")", "Ж"),
    ("машина в ремонте — новому водителю", О, "    if c.get(\"repair\"):\n        raise Refuse(\"in_repair\")\n    if out and", "    if out and", "Ж"),
    ("машину — уехавшему", О, "        p = self.b.here(pid)\n", "        p = self.b.person(pid)\n", "Ж"),
    ("прежний осмотр — и у новой выдачи", С, "and (core.when(e.get(\"at\")) or at) >= at - timedelta(seconds=2)), None)", "), None)", "Ж"),
    ("забрали из ремонта — он остался открытым", О, "    if job:\n", "    if False:\n", "Ж"),
    ("машину удалили — ключ остался в ней", О, "                hand.changes + [_item_edit(x, i, **_item_back(x, i, [\"car:\" + cid])) for i in things] + _off(x, c),", "                hand.changes + _off(x, c),", "Ж"),
    ("погашенное показание гасим снова", О, "    if not r or r.get(\"void\") or", "    if not r or", "Ж"),
    ("ремонт без причины", О, "text(x.a, \"note\", 200, need=True), km_read(x, x.a, c)", "text(x.a, \"note\", 200), km_read(x, x.a, c)", "Ж"),
    # аренда
    ("рент с тем же названием", О, "    if same and same[\"id\"] != skip:\n        raise Refuse(\"dup_rent\", at=\"name\", id=same[\"id\"])\n", "", "З"),
    ("рент «Финансов» переименовали здесь", О, "    if r[\"line\"] and f[\"name\"] != r[\"name\"]:", "    if False:", "З"),
    ("чужую машину забираем не спросив", О, "    if was and not x.a.get(\"confirm\"):", "    if False:", "З"),
    ("договор есть — у машины прежний рент", О, "changes + [ch, core.put(\"hub_contracts\", aid, None, doc)]", "changes + [ch if new_car else None, core.put(\"hub_contracts\", aid, None, doc)]", "З"),
    ("вторая аренда той же машины", О, "        if x.b.lease(cid):\n            raise Refuse(\"leased\", at=\"car\")\n", "", "З"),
    ("одинаковые номера договоров", О, "        raise Refuse(\"dup_contract\", at=\"name\")", "        pass", "З"),
    ("аренда с завтрашнего дня", О, "    if start > today:\n        raise Refuse(\"future_start\", at=\"start\", status=400)\n", "", "З"),
    ("возврат раньше начала", О, "    if end < start:\n        raise Refuse(\"early_end\", at=\"end\", status=400)\n", "", "З"),
    ("копейки за километр теряются", О, "    return int(a) * 100 + int((b + \"00\")[:2])", "    return int(a) * 100", "З"),
    ("пробег при получении — любой", О, "        raise Refuse(\"base_km\", at=\"baseKm\", km=int(last[\"km\"]))", "        pass", "З"),
    ("продлили на тот же день", О, "    if end <= a[\"end\"] or end < x.b.day:", "    if end < x.b.day:", "З"),
    ("вернули раньше последнего показания", О, "    if on > x.b.day or on < max(a[\"start\"], since, ci.rec_day(last)):", "    if on > x.b.day:", "З"),
    ("вернули рентакару — машина в списке", О, " + _off(x, c, returned=on),\n", ",\n", "З"),
    ("рент переименовали — контакты потерялись", "finance_routes.py", "            await hub_ops.rent_renamed(was, name)", "            pass", "З"),
    ("машину переставили в «Финансах» — договор молчит", С, "\"moved\": other[\"name\"] if other and other[\"id\"] != rent.get(\"id\") else \"\"", "\"moved\": \"\"", "З"),
    # вход в приложение
    ("двое выдают ссылку разом — второй не узнаёт", С, "p[\"link\"], b.issued.get(p[\"id\"]), bool", "p[\"link\"], bool", "И"),
    ("закрытому сторожем — новая ссылка", Д, "    if p[\"blocked\"]:\n        raise Refuse(\"blocked\")\n", "", "И"),
    ("новая ссылка оператору — прежний вход остался", "op_access.py", "    if anew:\n", "    if False:\n", "И"),
    ("новая ссылка — вход из настроек сервера остался", "op_access.py", "        put[\"$addToSet\"] = {\"closed\": {\"$each\": _listed(name)}}\n", "", "И"),
    ("вошедшему — адрес бота вместо ссылки", Д, "    if p[\"link\"][\"state\"] != \"invited\":\n        raise Stale(\"person:\" + p[\"id\"])\n    driver = ", "    if p[\"link\"][\"state\"] == \"none\":\n        raise Stale(\"person:\" + p[\"id\"])\n    driver = ", "И"),
    ("код в ссылке — не тот, что ждёт бот", "owner_routes.py", "?start=drv_{code}", "?start={code}", "И"),
    ("отозвали и того, кто успел войти", Д, "{\"name\": p[\"id\"], \"telegram_id\": None, \"code\": code}", "{\"name\": p[\"id\"]}", "И"),
    ("закрыли вход — трекер остался", Д, "            await db.tracker_revoke(p[\"id\"])                 # ", "            # ", "И"),
    ("закрыли вход — прежний телефон ещё внутри", Д, "            await staff.sync(force=True)\n            drv_gone.wake()\n", "            await staff.sync(force=True)\n", "И"),
    ("новый телефон — старый ещё внутри", Д, "            if was == \"open\":\n                drv_gone.wake()", "            if False:\n                drv_gone.wake()", "И"),
    ("старшему оператору ссылку даёт любой", Д, ["    if p[\"role\"] in (LEAD, STAR) and not x.can_manage and not anyone:\n        raise Refuse(\"owner_only\", status=403)\n", "    if p[\"role\"] == LEAD and not can_manage:\n        raise Refuse(\"owner_only\", status=403)\n"], ["", ""], "И"),
    ("ученику — ссылка", Д, "    if p[\"role\"] not in roles:\n        raise Refuse(\"no_app\", status=400)\n", "", "И"),
    ("код остаётся в сохранённом ответе", Д, "act=act, extra=extra)\n", "act=act, extra=extra, pairs=[[\"Код\", extra]])\n", "И"),
    ("код попадает в журнал", Д, "            got.update(code=code, link=own._invite_link(await own._driver_bot_username(), code))", "            got.update(code=code, link=own._invite_link(await own._driver_bot_username(), code)); log.info(f\"[hub] код {code}\")", "И"),
    ("оператору из настроек вход не закрыть", П, "\"$addToSet\": {\"closed\": {\"$each\": _listed(name)}}, ", "", "И"),
    ("общий планшет входит по ссылке", П, "        return \"\", \"device\"", "        pass", "И"),
    ("водитель входит оператором", П, "        return \"\", \"driver\"", "        pass", "И"),
    ("ссылка оператора вечная", П, ["    doc = await b.find_one({\"code\": code, \"until\": {\"$gt\": now}})", "    return until if until > datetime.now(timezone.utc) else None"], ["    doc = await b.find_one({\"code\": code})", "    return until"], "И"),
    ("по одной ссылке входят двое", П, "\"$pull\": {\"closed\": tid}, \"$unset\": {\"code\": \"\", \"until\": \"\"}})", "\"$pull\": {\"closed\": tid}})", "И"),
    ("уехал — вход остался", П, "        if staff.is_away(pid) or (docs.get(pid) or {}).get(\"hidden\"):\n            continue", "        if False:\n            continue", "И"),
    ("списки операторов не перечитываем", "config_staff.py", "    await op_access.refresh(люди) ", "    # await op_access.refresh(люди) ", "И"),
    # CHECK
    ("отложили — а строка на месте", Ч, "        сроки = [] if (marks.get(\"visas_later\") or {}).get(\"done\") else hub_state.due(книга, day)", "        сроки = hub_state.due(книга, day)", "К"),
    ("сроки никогда не «опаздывают»", Ч, "\"late\" if сроки[0][\"n\"] <= 3 else \"now\"", "\"now\"", "К"),
    ("оплата до срока — уже «сейчас»", Ч, "else \"now\" if any(x[\"due\"] <= day for x in аренда) else \"soon\"", "else \"now\"", "К"),
    ("оплаты — только сегодняшние", С, "bill[\"due\"] <= plus(day, SOON))]", "bill[\"due\"] <= day)]", "К"),
    ("просроченной оплаты не видно", С, "bill[\"due\"] and (bill[\"late\"] or bill[\"due\"] <= plus(day, SOON))]", "bill[\"due\"] and not bill[\"late\"] and bill[\"due\"] <= plus(day, SOON)]", "К"),
    ("раздел упал — и чек-лист с ним", Ч, "        log.warning(f\"[chk] сроки и оплаты не прочитаны: {type(e).__name__}: {e}\")\n", "        raise\n", "К"),
    # «По районам»
    ("«без оплаты» — в сумме", Т, "if o.get(\"payment_method\") != \"free\" and not", "if not", "Л"),
    ("«без района» потеряли", Т, "    if da.get(\"\") or lost_spend:", "    if False:", "Л"),
    ("наличные — вся сумма", Т, "\"cash\": gross - crypto - wire - debt,", "\"cash\": gross,", "Л"),
    ("старшему считаем чаевые", Т, "\"reaction\": resp[\"avg_sec\"] if resp[\"sample\"] else None, \"tips\": None}", "\"reaction\": resp[\"avg_sec\"] if resp[\"sample\"] else None}", "Л"),
    ("вчерашний заказ — сегодняшнему оператору", Т, "    who = lambda o: op_tea._who(o, order_day(o), opens)", "    who = lambda o: staff.DISTRICT_OPERATOR.get(o.get(\"office_id\")) or \"\"", "Л"),
    ("уехавший — как все", Т, "\"gone\": bool(name) and staff.is_away(name)}", "\"gone\": False}", "Л"),
    ("сравнение и у периода", Т, "                     if single else None),", "                     if True else None),", "Л"),
    ("заказы — только доставленные", Т, "_paid(_own()._all_orders_in_window(got, start, end)) if", "_paid(_own()._orders_in_window(got, start, end)) if", "Л"),
    # снимки, журнал пробега, оплаты
    ("снимки осмотра стираются через два дня", Я, "{\"$set\": {\"used\": True}}", "{\"$set\": {\"used\": False}}", "М"),
    ("ничьи снимки копятся", Я, "    await b.delete_many({\"used\": False, \"at\": {\"$lt\": now() - PHOTO_KEEP}})\n", "", "М"),
    ("снимок, которого нет, — в осмотре", О, "    if not await core.photos_known(ids):\n        raise Refuse(\"no_photo\", at=\"pics\", status=400)\n", "", "М"),
    ("снимков сколько угодно", О, "    if len(ids) > MAX_PICS:\n        raise Refuse(\"many_photos\", at=\"pics\", status=400, max=MAX_PICS)\n", "", "М"),
    ("погашенное показание — в журнале", С, "            if not _live(r):\n                continue\n", "", "Н"),
    ("залог — среди оплат", С, ", \"deposit\": {\"$ne\": True}})", "})", "Н"),
    ("бензин — на все машины", С, "        if e.get(\"car\") and str(e.get(\"line\") or \"\") in lines:", "        if str(e.get(\"line\") or \"\") in lines:", "Н"),
    # вписанные в ведомость руками
    ("водителю, вписанному руками, ссылки не дать", С, "            return {**none, \"kind\": \"driver\"}", "            return none", "О"),
    ("кого нет в реестре — «не отмечен»", С, "        if p[\"left\"] or (p[\"role\"] == DRIVER and not p[\"roster\"]):", "        if p[\"left\"]:", "О"),
    ("черновик не того вида роняет сервер", О, "        d = d if isinstance(d, dict) else {}\n", "", "О"),
    ("имя в реестре занято — «Уже поменяли» без конца", О, "    if any(r.get(\"name\") == name for r in staff.roster_rows()):", "    if False:", "О"),
    ("один оператор на два района — отказ", О, "            joined[new[\"id\"]] = join_operator(x, new)", "            joined[key] = join_operator(x, new)", "О"),
    ("на район поставили — в списках операторов нет", О, "keys, changes + list(joined.values()), back", "keys, changes, back", "О"),
    ("выдали ссылку — в списках операторов нет", Д, "word(p, x.b.day), [join_operator(x, p)]", "word(p, x.b.day), []", "О"),
    ("завели в реестр, а в ведомости он «вписан руками»", Д, "role=\"\", manual=False, district=\"\")", "role=\"\", district=\"\")", "О"),
    ("первая ссылка без района", Д, "        if area not in OID:\n            raise Refuse(\"no_area\", at=\"area\", status=400)\n", "", "О"),
    ("вход закрывают тому, кого нет в реестре", Д, "    if p[\"role\"] == DRIVER and not (p[\"roster\"] or p[\"test\"] or by_hand):\n        raise Refuse(\"no_app\", status=400)\n", "", "О"),
    ("перестановку вернули — оператор с доступом пропал из списков", Д, "for k in (\"access\", \"hub\")]", "for k in (\"access\",)]", "О"),
    ("переставляют того, кого нет в реестре", О, "            if nxt not in OID or not p[\"roster\"]:", "            if nxt not in OID:", "О"),
    ("машину — тому, кого нет в реестре", О, "    if not (p[\"roster\"] or p[\"test\"]) or out == p[\"id\"]:", "    if out == p[\"id\"]:", "О"),
    # тест-район и трекер старшего
    ("тест-водитель — в команде", С, "\"roster\": False, \"test\": True,", "\"roster\": False, \"test\": False,", "Р"),
    ("тест-водителя не видно нигде", С, "        if name not in b.people:\n", "        if False:\n", "Р"),
    ("тест-водителю ссылку — двое разом", С, "                b.issued[name] = row.get(\"code_at\")\n", "                pass\n", "Р"),
    ("код тест-водителя не найти", С, "return self.roster.get(pid) or self.tests.get(pid) or {}", "return self.roster.get(pid) or {}", "Р"),
    ("тест-водителя первая ссылка спрашивает о районе", Д, "    if p[\"role\"] == DRIVER and not (p[\"roster\"] or p[\"test\"]):", "    if p[\"role\"] == DRIVER and not p[\"roster\"]:", "Р"),
    ("тест-водителю вход не закрыть", Д, "not (p[\"roster\"] or p[\"test\"] or by_hand)", "not (p[\"roster\"] or by_hand)", "Р"),
    ("тест-водителю машину не дать", О, "    if not (p[\"roster\"] or p[\"test\"]) or out", "    if not p[\"roster\"] or out", "Р"),
    ("трекер старшему — только владелец", Д, "_one(x, DRIVER, STAR, anyone=True)", "_one(x, DRIVER, STAR)", "Р"),
    ("трекер старшего — под ключом водителя", Д, "    return (geo_watch.SENIOR_PREFIX if p[\"role\"] == STAR else \"\") + p[\"name\"]", "    return p[\"name\"]", "Р"),
    ("когда была точка — не говорим", Д, "    at = core.when(got.get(\"last_at\"))\n", "    at = None\n", "Р"),
    ("трекера нет, а настройку показываем", Д, "    if not got:\n        raise Stale(f\"person:{pid}\")\n", "    got = got or {\"token\": \"—\"}\n", "Р"),
]


def _испортить(файл, было, стало):
    код = Path(ROOT, файл).read_text(encoding="utf-8")
    for a, b in zip(*[x if isinstance(x, list) else [x] for x in (было, стало)]):
        if код.count(a) != 1:
            raise ValueError(f"в {файл} найдено {код.count(a)}, нужно одно: {a[:70]!r}")
        код = код.replace(a, b)
    compile(код, файл, "exec")
    return код


def _порча(п):
    имя, файл, было, стало, часть = п
    with tempfile.TemporaryDirectory() as папка:
        try:
            Path(папка, файл).write_text(_испортить(файл, было, стало), encoding="utf-8")
        except (ValueError, SyntaxError) as e:
            return имя, "НЕ СЛОМАНО", str(e)
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "--итог", "--часть=" + часть], capture_output=True, text=True,
                           env={**os.environ, "HUB_TEST_BROKEN": папка}, timeout=600)
    хвост = (r.stdout.strip().splitlines() or [""])[-1]
    if not хвост.startswith("ИТОГ "):
        return имя, "ОБРЫВ", (r.stderr.strip().splitlines() or [""])[-1][:300]
    провал = json.loads(хвост[5:])
    return имя, "поймана" if провал else "ПРОПУЩЕНА", "; ".join(провал)[:160]


def порчи(слово=""):
    print("\nП. Порчи")
    взято = [п for п in ПОРЧИ if слово.lower() in п[0].lower()]
    плохо = []
    with ThreadPoolExecutor(int(os.environ.get("HUB_TEST_JOBS") or max(2, min(6, (os.cpu_count() or 4) // 2)))) as пул:
        for имя, итог, чем in пул.map(_порча, взято):
            if итог != "поймана":
                плохо.append(имя)
            print(f"  {'ok  ' if итог == 'поймана' else 'FAIL'} {имя}: {итог}" + ("" if итог == "поймана" and not слово else f" — {чем}"), flush=True)
    print(f"порч {len(взято)}, поймано {len(взято) - len(плохо)}")
    return плохо


if __name__ == "__main__":
    арг = {a.split("=")[0]: a.partition("=")[2] for a in sys.argv[1:]}
    ТИХО[0] = "--итог" in арг
    try:
        if "--порча" not in арг:
            asyncio.run(прогон(арг.get("--часть") or "".join(СЦЕНАРИИ)))
    except Exception:                                              # noqa: BLE001
        import traceback
        traceback.print_exc()
        if not (ТИХО[0] and FAIL):                                 # порчу пункт уже поймал — обрыв после него не важен
            sys.exit(2)
    if ТИХО[0]:
        print("ИТОГ " + json.dumps(FAIL, ensure_ascii=False))
        sys.exit(1 if FAIL else 0)
    мимо = [] if "--без-порч" in арг or "--часть" in арг else порчи(арг.get("--порча", ""))
    print(f"\nпунктов {ВСЕГО[0]}, провалено {len(FAIL)}" + (f"; порчи мимо: {', '.join(мимо)}" if мимо else ""))
    sys.exit(1 if FAIL or мимо else 0)
