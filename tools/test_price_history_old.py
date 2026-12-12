"""STAR → «Склад» → «Прайс» → «История»: у закупочной цены, поставленной до
появления истории, стоит «было → стало», а не «— → стало».

Владелец, 12 дек 2026, со снимком «Истории прайса» (25, 24, 20 и 14 ноября; у
каждой строки закупки «ЗАК … вручную   — → 649 AED»; на снимке чужая подпись
«Здесь должно быть Было - Стало»): «это должно быть было стало почему там
прочерк вместо цифры».

Откуда прочерк. История появилась 30 ноя 2026. Цены, стоявшие рукой к тому дню,
легли в неё засевом без «было»: ручная цена хранит только себя. Что стояло до
неё, сервер знает из принятого предложения магазина («наша» цена на тот момент)
и из прайса магазина с листа, поверх которого легла ручная цена.

  А. Как на снимке: шесть цен магазина, принятых до появления истории (по
     журналу сервера 20, 24 и 25 ноя 2026 — все шесть правок такие), и одна
     цена рукой; настоящими ручками, потом — состояние, какое оставил прежний
     засев. История отдаёт «было» у каждой строки; цена, дата, автор и счёт на
     плитке «Склада» те же.
  Б. Правила по одному: лист; лист говорит ту же цену; позиции нет в листе;
     предложение ждёт, оставлено (и до, и после ручной правки), принято раньше
     ручной правки, принято без нашей цены; от принятой цены ушли и вернулись;
     правка старше листа; копейки.
  В. Один раз: второй взгляд ничего не меняет, поменявшиеся потом лист и
     предложения историю не трогают; нормы, продажа, настоящие записи и записи
     с «было» не тронуты; свежий засев ставит «было» сразу; сбой чтения — без
     потерь, со следующего раза дописано.
  Г. При старте сервера: «было» дописано до первого взгляда в историю; базы
     нет — старт не падает.
  Д. Новые правки пишут «было» как раньше (с листом): рукой, принятая цена
     магазина, снятая правка.
  Е. Страница: настоящая строка истории из owner/index.html рисует числа.

    python3 tools/test_price_history_old.py
"""
import asyncio, json, os, re, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""                              # пусто, но задано: .env такое не перекроет
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402
from aiohttp import web                                            # noqa: E402
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
import db, stock_routes as stk, stock_value as sv                  # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL = []
WHO = "STAR"                                         # так подписан автор на снимке; не имя человека
СТАРЫЙ_КЛЮЧ, НОВЫЙ_КЛЮЧ = "stock_changes_seed", "stock_changes_seed_old"
ЛИСТ = {}                                            # прайс магазина с листа — свой у каждого случая
sv._sheet_cost = lambda: dict(ЛИСТ)
СЕЙЧАС = datetime.now(timezone.utc).replace(microsecond=0)


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


async def call(h, method, body=None, path="/x"):
    req = make_mocked_request(method, path)
    req["owner_id"] = 1; req["owner_user"] = {"id": 1}
    async def js(): return body or {}
    req.json = js
    while hasattr(h, "__wrapped__"): h = h.__wrapped__
    res = await h(req)
    return res.status, json.loads(res.body)


async def clean(лист=None):
    for c in ("stock_changes", "stock_norms", "cost_prices", "app_settings"):
        await db._db[c].delete_many({})
    sv._COST["at"] = 0.0; sv._COST["map"] = {}
    ЛИСТ.clear(); ЛИСТ.update(лист or {})


def назад(дней, сек=0):
    return СЕЙЧАС - timedelta(days=дней) + timedelta(seconds=сек)


# ── шаги: настоящие ручки, потом дата шага — в прошлое ─────────────────────────
async def рука(pid, цена, дней, сек=0):
    """Цена закупки рукой (POST /api/owner/stock/cost) — дней назад."""
    st, r = await call(sv.handle_cost_set, "POST", {"id": pid, "price": цена, "as": WHO})
    assert st == 200, r
    if цена:
        await db._db.cost_prices.update_one({"_id": pid}, {"$set": {"at": назад(дней, сек)}})


async def магазин(pid, цена, дней=None, сек=0, принять=None):
    """Файл магазина принёс другую цену (настоящее сравнение с нашей и запись
    предложения); принять=True/False — решение настоящей ручкой дней назад.
    Возвращает «нашу» цену, как её записало предложение."""
    cat = stk._catalog()
    ch = await sv.price_changes({pid: цена})
    assert ch, f"разницы цен нет: {pid} {цена}"
    await sv.price_proposals_add(ch, "стенд")
    if принять is not None:
        st, r = await call(sv.handle_proposal, "POST", {"id": pid, "accept": принять, "as": WHO})
        assert st == 200, r
        doc = await db.setting_get(sv.PROPOSALS_KEY)
        когда = назад(дней, сек)
        doc["rows"][pid]["decided_at"] = (когда + timedelta(milliseconds=400)).isoformat()
        await db.setting_set(sv.PROPOSALS_KEY, doc)
        if принять:                                  # ручная цена пишется за миг до решения
            await db._db.cost_prices.update_one({"_id": pid}, {"$set": {"at": когда}})
    return ch[0]["ours"]


async def старый_засев(ещё=()):
    """Состояние, какое оставил прежний засев (30 ноя 2026, e6633da): история —
    только записи засева из ручных цен, «было» пустое, отметка засева стоит,
    отметки о «было» нет. Записи — слово в слово как писал прежний код."""
    cat = stk._catalog()
    await db._db.stock_changes.delete_many({})
    await db._db.app_settings.delete_many({"_id": {"$in": [СТАРЫЙ_КЛЮЧ, НОВЫЙ_КЛЮЧ]}})
    for pid, v in (await db.cost_overrides()).items():
        p = cat.get(pid) or {}
        await db._db.stock_changes.insert_one({
            "kind": "cost", "product_id": pid, "name": p.get("name", pid),
            "unit": stk._unit(p) if p else 1, "old": None, "new": (v or {}).get("price"),
            "by": (v or {}).get("by_name") or "старший", "how": "hand",
            "district": "", "field": "", "at": stk._at_of((v or {}).get("at")) or СЕЙЧАС,
            "n": 1, "seed": True})
    for doc in ещё:
        await db._db.stock_changes.insert_one(dict(doc))
    await db.setting_set(СТАРЫЙ_КЛЮЧ, {"at": СЕЙЧАС.isoformat()})


async def в_базе(**q):
    """Записи истории из базы, новые сверху: (позиция, было, стало, откуда «было»)."""
    rows = await db._db.stock_changes.find(q or {}).sort("at", -1).to_list(length=1000)
    return [(r.get("product_id"), r.get("old"), r.get("new"), r.get("old_src")) for r in rows]


async def слепок():
    rows = await db._db.stock_changes.find({}).to_list(length=1000)
    return sorted((str(r["_id"]), json.dumps({k: (v.isoformat() if isinstance(v, datetime) else v)
                                              for k, v in r.items() if k != "_id"}, sort_keys=True, ensure_ascii=False))
                  for r in rows)


async def история(days=90):
    st, r = await call(stk.handle_changes, "GET", path=f"/api/owner/stock/changes?kind=price&days={days}")
    assert st == 200, r
    return r["changes"]


async def счёт(days=90):
    st, r = await call(stk.handle_changes, "GET", path=f"/api/owner/stock/changes?days={days}")
    return r


class Журнал:
    """Вместо журнала модуля: что сервер сказал бы в journalctl."""
    def __init__(self): self.info_, self.warn_ = [], []
    def info(self, m, *a, **k): self.info_.append(str(m))
    def warning(self, m, *a, **k): self.warn_.append(str(m))
    def error(self, m, *a, **k): self.warn_.append(str(m))
    def debug(self, *a, **k): pass


# ── А: как на снимке владельца ────────────────────────────────────────────────
# Позиции и цены «стало» — с его снимка и из журнала сервера; прайс с листа —
# как в config_cost. «Наша» цена до принятия у двух позиций, где лист говорит
# ту же цену, что приняли (Don Julio 649, Drostdy Hof 59), выдумана: принять
# цену магазина можно, только когда наша другая, — значит, стояла ручная.
СНИМОК_ЛИСТ = {"p21": 850, "p95": 37, "p67": 144, "p44": 135, "p72": 649, "p121": 59, "p47": 100}
# (позиция, было, стало) — новые сверху, как на экране
СНИМОК_ЖДЁМ = [("p72", 700, 649), ("p44", 135, 175), ("p21", 850, 799), ("p95", 37, 42),
               ("p67", 144, 130), ("p121", 62, 59), ("p47", 100, 105)]


async def как_на_снимке():
    """Настоящими ручками: две ранние ручные цены, шесть принятых цен магазина
    (20 ноя четыре подряд, 24 и 25 ноя), одна цена рукой 14 ноя — и даты в
    прошлое. Возвращает «наши» цены, какие записали предложения."""
    await clean(СНИМОК_ЛИСТ)
    await рука("p121", 62, 40)
    await рука("p72", 700, 40)
    наши = {}
    for i, (pid, цена) in enumerate([("p121", 59), ("p67", 130), ("p95", 42), ("p21", 799)]):
        наши[pid] = await магазин(pid, цена, 22, i, принять=True)
    наши["p44"] = await магазин("p44", 175, 18, принять=True)
    наши["p72"] = await магазин("p72", 649, 17, принять=True)
    await рука("p47", 105, 28)
    return наши


async def раздел_а():
    print("А. Как на снимке: шесть принятых цен магазина и одна цена рукой — до появления истории")
    наши = await как_на_снимке()
    eq("«наша» цена в предложениях — что стояло до принятия (лист или ранняя ручная)", наши,
       {"p121": 62, "p67": 144, "p95": 37, "p21": 850, "p44": 135, "p72": 700})
    await старый_засев()
    до = await в_базе()
    eq("прежний засев: семь записей, у каждой «было» пустое — прочерк на снимке", [(p, o, n) for p, o, n, _ in до],
       [(p, None, n) for p, _, n in СНИМОК_ЖДЁМ])
    было_полей = {r["product_id"]: (r["how"], r["by"], r["n"], stk._at_of(r["at"]).isoformat(), r["name"], r["unit"], r.get("seed"))
                  for r in await db._db.stock_changes.find({}).to_list(length=100)}
    журнал = Журнал(); родной, stk.log = stk.log, журнал
    try:
        n = await счёт(90)
        ch = await история(90)
    finally:
        stk.log = родной
    eq("счёт на плитке «Прайс» тот же — семь", n, {"days": 90, "norm": 0, "price": 7})
    eq("история: у каждой строки «было → стало»", [(c["product_id"], c["old"], c["new"]) for c in ch], СНИМОК_ЖДЁМ)
    eq("ни одного прочерка", [c["product_id"] for c in ch if c["old"] is None], [])
    eq("Don Julio 1942: лист говорит 649, а было 700 — из предложения, не с листа",
       next((c["old"], c["new"]) for c in ch if c["product_id"] == "p72"), (700, 649))
    eq("Drostdy Hof: лист говорит 59, а было 62 — из предложения",
       next((c["old"], c["new"]) for c in ch if c["product_id"] == "p121"), (62, 59))
    eq("Carlsberg, цена рукой без предложения: было — прайс магазина с листа",
       next((c["old"], c["new"]) for c in ch if c["product_id"] == "p47"), (100, 105))
    стало_полей = {r["product_id"]: (r["how"], r["by"], r["n"], stk._at_of(r["at"]).isoformat(), r["name"], r["unit"], r.get("seed"))
                   for r in await db._db.stock_changes.find({}).to_list(length=100)}
    eq("подпись, автор, число нажатий, дата, название и единица записей не тронуты", стало_полей, было_полей)
    eq("все семь по-прежнему «вручную» от STAR", sorted({(c["how"], c["by"], c["kind"]) for c in ch}), [("hand", WHO, "cost")])
    eq("откуда «было»: шесть — из предложений магазина, одна — с листа", [s for _, _, _, s in await в_базе()],
       ["proposal"] * 6 + ["sheet"])
    отметка = await db.setting_get(НОВЫЙ_КЛЮЧ) or {}
    eq("отметка о дописанном: всего 7, из предложений 6, с листа 1, без «было» никого",
       {k: отметка.get(k) for k in ("total", "proposal", "accepted", "sheet", "none", "miss")},
       {"total": 7, "proposal": 6, "accepted": 0, "sheet": 1, "none": [], "miss": []})
    строка = " | ".join(журнал.info_)
    eq("в журнал сервера — одна строка со счётом", (len(журнал.info_),
       all(x in строка for x in ("без «было» — 7", "дописано 7", "из предложений магазина 6", "по прайсу магазина 1", "не нашлось — 0"))),
       (1, True))
    eq("предупреждений нет", журнал.warn_, [])
    eq("ручные цены не тронуты", {k: v["price"] for k, v in (await db.cost_overrides()).items()},
       {"p121": 59, "p67": 130, "p95": 42, "p21": 799, "p44": 175, "p72": 649, "p47": 105})
    return ch


# ── Б: правила по одному ──────────────────────────────────────────────────────
async def случай(имя, лист, шаги, ждём, pid="p10"):
    """Свежая база; шаги настоящими ручками; прежний засев; взгляд в историю.
    ждём — (было, откуда) единственной записи закупки."""
    await clean({pid: лист} if лист else {})
    for ш in шаги:
        if ш[0] == "рука":
            await рука(pid, ш[1], ш[2])
        else:
            await магазин(pid, ш[1], ш[2] if len(ш) > 2 else None, принять=ш[3] if len(ш) > 3 else None)
    await старый_засев()
    ch = await история(400)
    eq(имя, ([(c["old"],) for c in ch], [s for _, _, _, s in await в_базе()]), ([(ждём[0],)], [ждём[1]]))
    return await db.setting_get(НОВЫЙ_КЛЮЧ) or {}


async def раздел_б():
    print("\nБ. Правила по одному")
    await случай("цена рукой поверх листа: было — цена листа", 100, [("рука", 105, 20)], (100, "sheet"))
    await случай("лист говорит ту же цену, что стала (до неё стояла другая ручная) — «было» пустое",
                 105, [("рука", 99, 30), ("рука", 105, 20)], (None, None))
    о = await случай("позиции нет в листе — «было» пустое", None, [("рука", 40, 20)], (None, None))
    eq("в отметке она — «не нашлось», а не «цены не было»", (о.get("miss"), о.get("none"), о.get("total")), (["p10"], [], 1))
    await случай("предложение магазина ждёт решения — не в счёт, было с листа",
                 100, [("рука", 105, 20), ("магазин", 110)], (100, "sheet"))
    await случай("предложение оставлено без принятия — не в счёт, было с листа",
                 100, [("рука", 105, 20), ("магазин", 110, 10, False)], (100, "sheet"))
    await случай("предложение оставили без принятия, потом поправили цену рукой — цена магазина в «было» не идёт, было с листа",
                 100, [("магазин", 110, 30, False), ("рука", 120, 20)], (100, "sheet"))
    await случай("цену магазина приняли, потом поправили рукой: было — принятая цена магазина",
                 100, [("магазин", 110, 30, True), ("рука", 120, 20)], (110, "accepted"))
    о = await случай("цену магазина приняли, когда своей не было: «было» пустое, но известно почему",
                     None, [("магазин", 50, 20, True)], (None, "proposal"))
    eq("в отметке она — «цены не было», а не «не нашлось»", (о.get("none"), о.get("miss"), о.get("proposal")), (["p10"], [], 0))
    await случай("цену магазина приняли, ушли от неё рукой и вернулись: с какой вернулись — не записано, «было» пустое",
                 100, [("магазин", 110, 30, True), ("рука", 120, 25), ("рука", 110, 20)], (None, None))
    await случай("копейки листа доходят как есть: 85.05 → 142", 85.05, [("рука", 142, 20)], (85.05, "sheet"))
    await случай("лист отличается на полкопейки — это та же цена, «было» пустое",
                 59.004, [("рука", 61, 30), ("рука", 59, 20)], (None, None))
    await случай("принята цена магазина поверх ручной: было — ручная, а не лист",
                 649, [("рука", 700, 40), ("магазин", 649, 17, True)], (700, "proposal"))
    # правка старше листа: лист config_cost действует с 25 сен 2026
    await clean({"p10": 100})
    await рука("p10", 105, 0)
    await db._db.cost_prices.update_one({"_id": "p10"}, {"$set": {"at": datetime(2026, 9, 20, 10, 0, tzinfo=timezone.utc)}})
    await старый_засев()
    await история(400)
    eq("правка 20 сен 2026, раньше нынешнего листа: по листу «было» не ставится", await в_базе(), [("p10", None, 105, None)])
    await clean({"p10": 100})
    await рука("p10", 105, 0)
    await db._db.cost_prices.update_one({"_id": "p10"}, {"$set": {"at": datetime(2026, 9, 26, 10, 0, tzinfo=timezone.utc)}})
    await старый_засев()
    await история(400)
    eq("правка 26 сен 2026, уже при нынешнем листе: было с листа", await в_базе(), [("p10", 100, 105, "sheet")])
    # решение по предложению позже самой записи — к этой записи не относится
    await clean({"p10": 100})
    await рука("p10", 105, 20)
    await старый_засев()
    await db.setting_set(sv.PROPOSALS_KEY, {"rows": {"p10": {"id": "p10", "ours": 105, "theirs": 110, "state": "accepted",
                                                               "decided_at": назад(5).isoformat()}}})
    await история(400)
    eq("предложение принято позже записи — к ней не относится, было с листа", await в_базе(), [("p10", 100, 105, "sheet")])


# ── В: один раз ───────────────────────────────────────────────────────────────
async def раздел_в():
    print("\nВ. Один раз, остальное не тронуто")
    await как_на_снимке()
    await старый_засев()
    await история(90)
    раз = await слепок()
    await счёт(30); await история(90); await история(400)
    eq("второй и третий взгляд записи не меняют", await слепок(), раз)
    ЛИСТ.update({k: v + 1000 for k, v in СНИМОК_ЛИСТ.items()})
    doc = await db.setting_get(sv.PROPOSALS_KEY)
    for r in doc["rows"].values(): r["ours"] = 1
    await db.setting_set(sv.PROPOSALS_KEY, doc)
    sv._COST["at"] = 0.0
    ch = await история(90)
    eq("лист и предложения потом поменялись — история та же", ([(c["product_id"], c["old"], c["new"]) for c in ch], await слепок() == раз),
       (СНИМОК_ЖДЁМ, True))

    await как_на_снимке()
    ЛИСТ["p10"] = 77
    чужие = [
        {"kind": "norm", "product_id": "p21", "name": "x", "unit": 1, "old": None, "new": 7, "by": "старший", "how": "hand",
         "district": stk.OFFICE_IDS[0], "field": "", "at": назад(9), "n": 1, "seed": True},
        {"kind": "price", "product_id": "p21", "name": "x", "unit": 1, "old": None, "new": 990, "by": WHO, "how": "hand",
         "district": "", "field": "price_full", "at": назад(8), "n": 1},
        {"kind": "cost", "product_id": "p10", "name": "x", "unit": 1, "old": None, "new": 80, "by": WHO, "how": "hand",
         "district": "", "field": "", "at": назад(7), "n": 1},                       # настоящая запись: цены не было
        {"kind": "cost", "product_id": "p10", "name": "x", "unit": 1, "old": 5, "new": 6, "by": WHO, "how": "hand",
         "district": "", "field": "", "at": назад(6), "n": 1, "seed": True},         # засев, у которого «было» уже есть
    ]
    await старый_засев(чужие)
    await история(90)
    eq("норма из засева не тронута — «расчёт → 7»", await в_базе(kind="norm"), [("p21", None, 7, None)])
    eq("цена продажи не тронута", await в_базе(kind="price"), [("p21", None, 990, None)])
    eq("настоящая запись закупки без «было» (цены не было) не тронута, хотя лист теперь знает цену",
       [r for r in await в_базе(kind="cost", product_id="p10") if r[2] == 80], [("p10", None, 80, None)])
    eq("запись засева, где «было» уже стоит, не тронута", [r for r in await в_базе(kind="cost", product_id="p10") if r[2] == 6],
       [("p10", 5, 6, None)])
    eq("а семь записей со снимка дописаны", [(p, o, n) for p, o, n, _ in await в_базе(kind="cost", seed=True) if p != "p10"], СНИМОК_ЖДЁМ)

    # свежий засев: истории ещё нет вовсе
    await как_на_снимке()
    await db._db.stock_changes.delete_many({})
    await db._db.app_settings.delete_many({"_id": {"$in": [СТАРЫЙ_КЛЮЧ, НОВЫЙ_КЛЮЧ]}})
    ch = await история(90)
    eq("свежий засев ставит «было» сразу", [(c["product_id"], c["old"], c["new"]) for c in ch], СНИМОК_ЖДЁМ)
    eq("и обе отметки", (bool(await db.setting_get(СТАРЫЙ_КЛЮЧ)), bool(await db.setting_get(НОВЫЙ_КЛЮЧ))), (True, True))
    раз = await слепок()
    await история(90); await счёт(30)
    eq("повторный взгляд после свежего засева ничего не добавляет", await слепок(), раз)

    # сбой чтения источников
    await как_на_снимке()
    await старый_засев()
    def _сбой(): raise RuntimeError("лист не прочитался")
    sv._sheet_cost = _сбой
    журнал = Журнал(); родной, stk.log = stk.log, журнал
    try:
        st, r = await call(stk.handle_changes, "GET", path="/api/owner/stock/changes?kind=price&days=90")
    finally:
        stk.log = родной; sv._sheet_cost = lambda: dict(ЛИСТ)
    eq("лист не прочитался — история открывается, как была: семь строк без «было», отметки нет, в журнале предупреждение",
       (st, [c["old"] for c in r.get("changes", [])], bool(await db.setting_get(НОВЫЙ_КЛЮЧ)), len(журнал.warn_)),
       (200, [None] * 7, False, 1))
    ch = await история(90)
    eq("со следующего раза дописано", [(c["product_id"], c["old"], c["new"]) for c in ch], СНИМОК_ЖДЁМ)
    # тот же сбой при свежем засеве: засев проходит без «было», нормы не задваиваются
    await как_на_снимке()
    await db._db.stock_changes.delete_many({})
    await db._db.app_settings.delete_many({"_id": {"$in": [СТАРЫЙ_КЛЮЧ, НОВЫЙ_КЛЮЧ]}})
    await db._db.stock_norms.insert_one({"district": stk.OFFICE_IDS[0], "product_id": "p21", "norm": 7, "by": 1, "at": назад(5).isoformat()})
    sv._sheet_cost = _сбой
    try:
        st, r = await call(stk.handle_changes, "GET", path="/api/owner/stock/changes?kind=price&days=90")
    finally:
        sv._sheet_cost = lambda: dict(ЛИСТ)
    eq("свежий засев при сбое: записи легли без «было», засев отмечен, «было» — нет",
       (st, [c["old"] for c in r.get("changes", [])], bool(await db.setting_get(СТАРЫЙ_КЛЮЧ)), bool(await db.setting_get(НОВЫЙ_КЛЮЧ))),
       (200, [None] * 7, True, False))
    ch = await история(90)
    eq("следующий взгляд дописывает «было», норма одна",
       ([(c["product_id"], c["old"], c["new"]) for c in ch], len(await в_базе(kind="norm"))), (СНИМОК_ЖДЁМ, 1))


# ── Г: при старте сервера ─────────────────────────────────────────────────────
async def раздел_г():
    print("\nГ. При старте сервера")
    await как_на_снимке()
    await старый_засев()
    app = web.Application()
    stk.setup(app)
    for h in list(app.on_startup):
        await h(app)
    eq("после старта, до первого взгляда в историю, «было» уже в базе",
       [(p, o, n) for p, o, n, _ in await в_базе()], СНИМОК_ЖДЁМ)
    eq("отметка стоит", bool(await db.setting_get(НОВЫЙ_КЛЮЧ)), True)
    раз = await слепок()
    for h in list(app.on_startup):
        await h(app)
    await история(90)
    eq("второй старт и взгляд в историю ничего не меняют", await слепок(), раз)
    # истории ещё не открывали (засева нет) — старт ничего не пишет
    await как_на_снимке()
    await db._db.stock_changes.delete_many({})
    await db._db.app_settings.delete_many({"_id": {"$in": [СТАРЫЙ_КЛЮЧ, НОВЫЙ_КЛЮЧ]}})
    for h in list(app.on_startup):
        await h(app)
    eq("засева ещё не было — старт историю не трогает и отметок не ставит",
       (await в_базе(), bool(await db.setting_get(СТАРЫЙ_КЛЮЧ)), bool(await db.setting_get(НОВЫЙ_КЛЮЧ))), ([], False, False))
    база, db._db = db._db, None
    try:
        упал = None
        for h in list(app.on_startup):
            try:
                await h(app)
            except Exception as e:                   # noqa: BLE001
                упал = repr(e)
    finally:
        db._db = база
    eq("базы нет — старт не падает", упал, None)


# ── Д: новые правки ───────────────────────────────────────────────────────────
async def раздел_д():
    print("\nД. Новые правки пишут «было» как раньше")
    await clean({"p10": 100, "p11": 200})
    await счёт(30)                                   # история открыта: засев пустой, отметки стоят
    await рука("p10", 105, 0)
    eq("цена рукой поверх листа: 100 → 105", await в_базе(), [("p10", 100, 105, None)])
    await db._db.stock_changes.update_many({}, {"$set": {"at": назад(0) - timedelta(minutes=40)}})   # окно склейки позади
    наша = await магазин("p10", 110, 0, принять=True)
    eq("принятая цена магазина: 105 → 110", (наша, (await в_базе())[0]), (105, ("p10", 105, 110, None)))
    await db._db.stock_changes.update_many({"how": "file"}, {"$set": {"at": назад(0) - timedelta(minutes=20)}})
    await рука("p10", 0, 0)
    r = await db._db.stock_changes.find_one({}, sort=[("at", -1)])
    eq("правку сняли: 110 → цена листа 100, «правка снята»", (r["old"], r["new"], r["how"]), (110, 100, "reset"))
    ch = await история(30)
    eq("в истории три строки с числами, прочерков нет", [(c["old"], c["new"], c["how"]) for c in ch],
       [(110, 100, "reset"), (105, 110, "file"), (100, 105, "hand")])


# ── Е: страница ───────────────────────────────────────────────────────────────
def _fn(src, head):
    m = re.search(r"^" + re.escape(head) + r".*?\n\}\n", src, re.S | re.M)
    return m.group(0) if m else None


def _line(src, head):
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


УЗЕЛ = r"""
const F = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
let curCur = 'AED', CUR_RATE = 3.67;
//FUNCS//
const strip = h => h.replace(/<[^>]*>/g, ' ').replace(/[\s  ]+/g, ' ').trim();
console.log(JSON.stringify(F.rows.map(c => {
  const h = _chgRow('price', c);
  const m = h.match(/<span class="stk-dr-v">([\s\S]*?)<\/span>\s*<span class="stk-dr-go">/);
  return {val: strip(m ? m[1] : ''), all: strip(h)};
})));
"""


def страница(rows):
    src = open(PAGE, encoding="utf-8").read()
    части = [_line(src, "function conv(aed)"), _line(src, "function fmt(aed)"), _fn(src, "function fmtQty(n)") or _line(src, "function fmtQty(n)"),
             _line(src, "const fmtP = "), _line(src, "function _dtParse(iso)"), _line(src, "function fmtHM(iso)"),
             _line(src, "function escS(s)"), _fn(src, "function _chgRow(kind, c)")]
    if not all(части):
        return None, [i for i, x in enumerate(части) if not x]
    with tempfile.TemporaryDirectory() as tmp:
        js, fx = os.path.join(tmp, "t.js"), os.path.join(tmp, "f.json")
        open(js, "w", encoding="utf-8").write(УЗЕЛ.replace("//FUNCS//", "\n".join(части)))
        json.dump({"rows": rows}, open(fx, "w", encoding="utf-8"), ensure_ascii=False)
        r = subprocess.run(["node", js, fx], capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        return None, r.stderr[-600:]
    return json.loads(r.stdout), None


async def раздел_е(ch):
    print("\nЕ. Страница: настоящая строка «Истории прайса» на ответе сервера")
    out, err = страница(ch + [{"kind": "cost", "product_id": "p10", "name": "Тест", "unit": 1, "old": None, "new": 33,
                               "by": WHO, "how": "hand", "at": назад(1).isoformat(), "district": "", "field": "", "n": 1},
                              {"kind": "cost", "product_id": "p10", "name": "Тест", "unit": 1, "old": 85.05, "new": 142,
                               "by": WHO, "how": "hand", "at": назад(1).isoformat(), "district": "", "field": "", "n": 1}])
    eq("функции страницы нашлись и исполнились", err, None)
    if not out:
        return
    eq("семь строк со снимка: справа «было → стало»", [o["val"] for o in out[:7]],
       ["700 → 649 AED", "135 → 175 AED", "850 → 799 AED", "37 → 42 AED", "144 → 130 AED", "62 → 59 AED", "100 → 105 AED"])
    eq("прочерка нет ни в одной из семи", [o["val"] for o in out[:7] if "—" in o["val"]], [])
    eq("слева «ЗАК», под названием автор и «вручную» — как было",
       all(o["all"].startswith("ЗАК ") and f"· {WHO} · вручную" in o["all"] for o in out[:7]), True)
    eq("запись без «было» страница рисует прочерком, как раньше", out[7]["val"], "— → 33 AED")
    eq("копейки — через запятую", out[8]["val"], "85,05 → 142 AED")


async def main():
    db._db = AsyncMongoMockClient()["price_history_old"]
    cat = stk._catalog()
    eq("позиции со снимка и p10, p11 есть в каталоге", [p for p in list(СНИМОК_ЛИСТ) + ["p10", "p11"] if p not in cat], [])
    ch = await раздел_а()
    await раздел_б()
    await раздел_в()
    await раздел_г()
    await раздел_д()
    await раздел_е(ch)
    print("\nИТОГ:", "ВСЁ СОШЛОСЬ" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
