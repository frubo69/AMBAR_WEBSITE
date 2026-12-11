"""Нормы у оператора: видеть по каждому району и править (владелец, 11 дек 2026:
«добавь в операторский миниапп нормы, чтобы они могли их видеть на каждом
районе, и могли их редактировать»).

Сервер — mongomock + настоящие operator_routes и stock_routes; окно — настоящий
operator/norms.js в node (страница подменена: разметку окно пишет само, по ней
и сверяемся; время и сеть — по сценарию). Люди выдуманы. Проверяем:

  • оператор видит нормы ВСЕХ районов по всему каталогу — те же числа, что
    экран «Нормы» в STAR, и что сейчас на полке; денег в ответе нет;
  • правка оператора — та же норма, что у старшего: STAR читает её у себя,
    заявка считается от неё;
  • в истории норм запись с именем оператора и отметкой how="op";
  • пиво — полкоробками; нечисло и пустое число нормой не становятся;
  • имя не из списка операторов, чужой район, чужая позиция — отказ, в базе
    ничего; в тест-режиме нормы только видны;
  • путь записи один на STAR и на панель (stock_routes.norm_set), ручки под
    охраной оператора и зарегистрированы; окно ходит только в свои две ручки;
  • окно: серия нажатий уходит одним запросом после паузы; «было» у строки;
    шаг пива; ввод числа; район, поиск; отказ сервера — числа с сервера и
    «Норма не сохранилась»; нажатия во время отправки не теряются; чужие
    правки подтягиваются, только когда свои ушли; «закрыл и сразу открыл» —
    недосланное уходит до чтения; тест-режим — без кнопок.

    python3 tools/test_op_norms.py
"""
import asyncio, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN", "AMBAR_MANAGER_IDS", "AMBAR_DRIVER_IDS", "AMBAR_OPERATOR_IDS",
           "AMBAR_SENIOR_STAR_IDS", "AMBAR_DEVICE_IDS"):
    os.environ[_k] = ""                              # пусто, но задано: .env такое не перекроет
os.environ["AMBAR_OWNER_IDS"] = "1"
os.environ["OPERATOR_IDS"] = "501"
import logging
logging.disable(logging.CRITICAL)
from datetime import datetime, timezone                            # noqa: E402
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402

# Состав — выдуманный, до того как его прочтёт кто-то ещё.
import config_staff as staff                                       # noqa: E402
СОСТАВ = [
    {"district": "jvc",     "operator": "Олеся", "drivers": ["Артём"]},
    {"district": "tecom",   "operator": "Олеся", "drivers": ["Виктор"]},
    {"district": "bbay",    "operator": "Жанна", "drivers": ["Денис"]},
    {"district": "silicon", "operator": "Мирон", "drivers": ["Игнат"]},
    {"district": "alguses", "operator": "Мирон", "drivers": ["Лев"]},
]
staff.DISTRICT_STAFF[:] = СОСТАВ
staff.SENIOR_OPERATORS[:] = [{"id": "savva", "name": "Савва", "telegram_id": 0}]
staff.DEVICES[:] = []
staff.DEVICE_BY_TG.clear()
staff.DISPLAY_NAMES.clear()
staff._BASE_OPERATOR = {s["district"]: s["operator"] for s in СОСТАВ}
staff._BASE_DRIVERS = {s["district"]: list(s["drivers"]) for s in СОСТАВ}
staff._BASE_DRIVER_AT = {n: s["district"] for s in СОСТАВ for n in s["drivers"]}
staff._CODE_DRIVERS = {d: list(v) for d, v in staff._BASE_DRIVERS.items()}
staff._CODE_DRIVER_AT = dict(staff._BASE_DRIVER_AT)
for _d, _v in ((staff.DISTRICT_OPERATOR, staff._BASE_OPERATOR), (staff.DISTRICT_DRIVERS, staff._BASE_DRIVERS),
               (staff._ALL_DRIVERS, staff._BASE_DRIVERS)):
    _d.clear(); _d.update({k: (list(v) if isinstance(v, list) else v) for k, v in _v.items()})
staff.SENIOR_BY_TG = {}
staff.SENIOR_IDS = ()

import db, operator_routes as OP, stock_routes as SR               # noqa: E402

FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

D = "2026-12-11"; T0 = datetime(2026, 12, 11, 0, 0, tzinfo=timezone.utc)
ПИВО, БУТЫЛКА, ДРУГАЯ, ПУСТАЯ = "p43", "p1", "p5", "p7"


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def оператор(кто="Олеся", body=None, тест=False):
    """GET норм (body=None) или POST одной клетки — мимо подписи телеграма."""
    r = make_mocked_request("POST" if body is not None else "GET",
                            "/api/operator/stock/norm" + ("" if body is not None else "s?as=" + кто))
    r["op_id"] = 501; r["op_user"] = {"id": 501}; r["op_test"] = тест
    if body is not None:
        r._read_bytes = body if isinstance(body, bytes) else json.dumps(body).encode()
    resp = await голый(OP.handle_op_norm_set if body is not None else OP.handle_op_norms)(r)
    return resp.status, json.loads(resp.text)


async def старший(path, body=None):
    r = make_mocked_request("POST" if body is not None else "GET", path)
    r["owner_id"] = 1
    if body is not None:
        r._read_bytes = body if isinstance(body, bytes) else json.dumps(body).encode()
    h = SR.handle_set_norm if body is not None else SR.handle_norms
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


async def нормы(кто="Олеся"):
    return {r["id"]: r for r in (await оператор(кто))[1]["items"]}


async def сервер():
    db._db = AsyncMongoMockClient()["ambar_op_norms"]
    cat = SR._catalog()
    eq("каталог: пиво коробкой, бутылка штукой", (SR._unit(cat[ПИВО]), SR._unit(cat[БУТЫЛКА])), (24, 1))
    SR._biz_day = lambda *a, **k: D
    # Полка — настоящим путём: пересчёт района, дальше её считает сам склад.
    for oid in SR.OFFICE_IDS:
        await db.save_stock_count(oid, D, {"district": oid, "day": D, "counted_at": T0.isoformat(),
            "first_time": True, "counted_by": 0,
            "lines": [{"id": p, "name": cat[p]["name"], "price": 100, "unit": SR._unit(cat[p]),
                       "actual": q, "counted": True} for p, q in ((БУТЫЛКА, 7), (ПИВО, 4.5), (ПУСТАЯ, 0))]})
    # Расчёт по продажам подставлен (здесь проверяется норма, а не он) — один и
    # тот же и основе склада, и экрану «Нормы» в STAR: они зовут одну функцию.
    РАСЧЁТ = {БУТЫЛКА: 3, ДРУГАЯ: 2}
    async def _sug(district, day, detail=False):
        return {p: ({"norm": n, "expect": 0, "safety": 0, "base": 0, "cls": "tail"} if detail else n)
                for p, n in РАСЧЁТ.items()}
    SR._suggested_norms = _sug
    SR.base_drop()
    await db.set_stock_norm("jvc", БУТЫЛКА, 12, 1)
    await db.set_stock_norm("jvc", ПИВО, 2.5, 1)
    await db.set_stock_norm("bbay", БУТЫЛКА, 0, 1)                  # ноль — тоже норма

    print("── видит нормы каждого района ─────────────────────────────────")
    st, v = await оператор()
    eq("ручка ответила", st, 200)
    eq("районы — все пять, в порядке системы", [x["id"] for x in v["districts"]], list(SR.OFFICE_IDS))
    eq("у районов код и название", all(x["code"] and x["name"] for x in v["districts"]), True)
    eq("каталог целиком", len(v["items"]), len(cat))
    eq("в порядке листа", [r["no"] for r in v["items"]] == sorted(r["no"] for r in v["items"]), True)
    by = {r["id"]: r for r in v["items"]}
    eq("у каждой позиции норма и остаток в каждом районе",
       all(set(r["norm"]) == set(SR.OFFICE_IDS) == set(r["have"]) for r in v["items"]), True)
    eq("ручная норма — как записана", (by[БУТЫЛКА]["norm"]["jvc"], by[ПИВО]["norm"]["jvc"]), (12, 2.5))
    eq("ноль — норма, расчётом не подменяется", by[БУТЫЛКА]["norm"]["bbay"], 0)
    eq("нормы не задавали — расчёт по продажам", (by[БУТЫЛКА]["norm"]["tecom"], by[ДРУГАЯ]["norm"]["jvc"]), (3, 2))
    eq("ни нормы, ни расчёта — ноль", by[ПИВО]["norm"]["tecom"], 0)
    eq("на полке — точный остаток, полкоробки не теряется", (by[БУТЫЛКА]["have"]["jvc"], by[ПИВО]["have"]["jvc"]), (7, 4.5))
    eq("посчитали и нет — ноль; в район не вносили — None", (by[ПУСТАЯ]["have"]["jvc"], by[ДРУГАЯ]["have"]["jvc"]), (0, None))
    eq("итог района — сумма его норм", {o: v["by_district"][o]["norm"] for o in SR.OFFICE_IDS},
       {o: SR._num(sum(r["norm"][o] for r in v["items"])) for o in SR.OFFICE_IDS})
    eq("свои районы оператора", sorted(v["mine"]), ["jvc", "tecom"])
    eq("у старшего оператора свои — все", sorted((await оператор("Савва"))[1]["mine"]), sorted(SR.OFFICE_IDS))
    eq("править можно", v["can_edit"], True)
    # Со STAR сверяем каждый район: что он показывает — то же и у оператора; чего
    # не показывает (ни нормы, ни расчёта, ни остатка) — у оператора нули.
    расход = []
    for o in SR.OFFICE_IDS:
        _, звезда = await старший("/api/owner/stock/norms?district=" + o)
        есть = {r["id"]: (r["norm"], r["have"]) for r in звезда["rows"]}
        for pid, r in by.items():
            наше = (r["norm"][o], r["have"][o] or 0)
            if наше != есть.get(pid, (0, 0)):
                расход.append((o, pid, наше, есть.get(pid)))
        if o == "jvc":
            eq("STAR показывает в районе три строки (где есть норма, расчёт или остаток)", sorted(есть), sorted([БУТЫЛКА, ДРУГАЯ, ПИВО]))
    eq("числа те же, что на экране «Нормы» в STAR, — во всех пяти районах", расход, [])
    сырой = json.dumps(v, ensure_ascii=False)
    for чужое in ("price", "aed", "cost", "suggested", "frozen", "expect", "manual"):
        eq(f"в ответе нет «{чужое}»", чужое in сырой, False)

    print("── правит — и это та же норма, что у старшего ─────────────────")
    st, res = await оператор(body={"as": "Олеся", "district": "jvc", "product_id": БУТЫЛКА, "norm": 20, "was": 12})
    eq("сервер принял", (st, res), (200, {"ok": True, "district": "jvc", "product_id": БУТЫЛКА, "norm": 20}))
    eq("в базе стоит наша клетка", (await db.get_stock_norms())[f"jvc:{БУТЫЛКА}"], 20)
    _, звезда = await старший("/api/owner/stock/norms?district=jvc")
    eq("STAR видит её у себя", next(r["norm"] for r in звезда["rows"] if r["id"] == БУТЫЛКА), 20)
    eq("и оператор при следующем чтении", (await нормы())[БУТЫЛКА]["norm"]["jvc"], 20)
    eq("другой оператор видит её тоже", (await нормы("Жанна"))[БУТЫЛКА]["norm"]["jvc"], 20)
    клетка = next(r for r in (await SR.order_rows(D, live=True))["rows"] if r["id"] == БУТЫЛКА)["cells"]["jvc"]
    eq("заявка считается от неё: норма 20, на полке 7 — просит 13",
       (клетка["norm"], клетка["have"], клетка["calc"], клетка["need"]), (20, 7, 13, 13))
    st, res = await оператор("Жанна", body={"as": "Жанна", "district": "tecom", "product_id": ДРУГАЯ, "norm": 6, "was": 2})
    eq("чужой район править можно — как клетку заявки", (st, res.get("norm")), (200, 6))
    st, res = await оператор(body={"as": "Олеся", "district": "jvc", "product_id": ПИВО, "norm": "3,4"})
    eq("пиво — к ближайшей половине, запятая годится", (st, res.get("norm")), (200, 3.5))
    st, res = await оператор(body={"as": "Олеся", "district": "jvc", "product_id": ПИВО, "norm": 0})
    eq("ноль записать можно: «не держим»", (st, res.get("norm"), (await db.get_stock_norms())[f"jvc:{ПИВО}"]), (200, 0, 0))
    eq("записавший — в самой норме", (await db._db.stock_norms.find_one({"district": "jvc", "product_id": ПИВО}) or {}).get("by"), 501)

    print("── история норм называет оператора ────────────────────────────")
    лог = await db.stock_changes("norm")
    строка = next(r for r in лог if r["product_id"] == БУТЫЛКА)
    eq("было → стало, кто и как", (строка["old"], строка["new"], строка["by"], строка["how"], строка["district"]),
       (12, 20, "Олеся", "op", "jvc"))
    строка = next(r for r in лог if r["product_id"] == ДРУГАЯ)
    eq("нормы не было — «было» с экрана оператора", (строка["old"], строка["new"], строка["by"]), (2, 6, "Жанна"))
    строка = next(r for r in лог if r["product_id"] == ПИВО)
    eq("серия по одной клетке — одна запись", (строка["old"], строка["new"], строка["n"]), (2.5, 0, 2))

    print("── чего нельзя ────────────────────────────────────────────────")
    до = dict(await db.get_stock_norms()); записей = len(await db.stock_changes("norm"))
    for имя, body, ждём in (
            ("нечисло", {"as": "Олеся", "district": "jvc", "product_id": БУТЫЛКА, "norm": "много"}, (400, "bad_args")),
            ("числа нет вовсе", {"as": "Олеся", "district": "jvc", "product_id": БУТЫЛКА}, (400, "bad_args")),
            ("пустая строка", {"as": "Олеся", "district": "jvc", "product_id": БУТЫЛКА, "norm": ""}, (400, "bad_args")),
            ("бесконечность", {"as": "Олеся", "district": "jvc", "product_id": БУТЫЛКА, "norm": "inf"}, (400, "bad_args")),
            ("не число, а «да»", {"as": "Олеся", "district": "jvc", "product_id": БУТЫЛКА, "norm": True}, (400, "bad_args")),
            ("список вместо числа", {"as": "Олеся", "district": "jvc", "product_id": БУТЫЛКА, "norm": [5]}, (400, "bad_args")),
            ("несуществующий район", {"as": "Олеся", "district": "марс", "product_id": БУТЫЛКА, "norm": 5}, (400, "bad_args")),
            ("несуществующая позиция", {"as": "Олеся", "district": "jvc", "product_id": "нет-такой", "norm": 5}, (400, "bad_args")),
            ("имя не из списка операторов", {"as": "Прохожий", "district": "jvc", "product_id": БУТЫЛКА, "norm": 5}, (403, "not_yours")),
            ("имя водителя", {"as": "Артём", "district": "jvc", "product_id": БУТЫЛКА, "norm": 5}, (403, "not_yours")),
            ("без имени", {"district": "jvc", "product_id": БУТЫЛКА, "norm": 5}, (403, "not_yours")),
            ("не объект", [1, 2], (400, "invalid_json")),
            ("не JSON", b"{", (400, "invalid_json"))):
        st, res = await оператор(body=body)
        eq(имя, (st, res.get("error")), ждём)
    eq("ни одна из этих попыток в базу не попала", (dict(await db.get_stock_norms()), len(await db.stock_changes("norm"))), (до, записей))
    st, res = await оператор("Тест", body={"as": "Тест", "district": "jvc", "product_id": БУТЫЛКА, "norm": 5}, тест=True)
    eq("тест-режим: нормы не меняются", (st, res.get("error"), (await db.get_stock_norms())[f"jvc:{БУТЫЛКА}"]),
       (403, "test_mode", 20))
    st, res = await оператор(body={"as": "Олеся", "district": "jvc", "product_id": БУТЫЛКА, "norm": 5}, тест=True)
    eq("тест-режим: и под настоящим именем", (st, res.get("error")), (403, "test_mode"))
    st, v = await оператор("Тест", тест=True)
    eq("тест-режим: видны, но без правки", (st, v["can_edit"], len(v["items"])), (200, False, len(cat)))
    st, res = await оператор(body={"as": "Олеся", "district": "jvc", "product_id": БУТЫЛКА, "norm": 99999})
    eq("потолок 9999", (st, res.get("norm")), (200, 9999))
    st, res = await оператор(body={"as": "Олеся", "district": "jvc", "product_id": БУТЫЛКА, "norm": -3})
    eq("ниже нуля — ноль", (st, res.get("norm")), (200, 0))

    print("── старший правит по-прежнему ─────────────────────────────────")
    st, res = await старший("/api/owner/stock/norm", {"district": "jvc", "product_id": БУТЫЛКА, "norm": 14, "as": "Савва"})
    eq("STAR записал", (st, res), (200, {"ok": True, "district": "jvc", "product_id": БУТЫЛКА, "norm": 14}))
    eq("оператор видит правку старшего", (await нормы())[БУТЫЛКА]["norm"]["jvc"], 14)
    строка = next(r for r in await db.stock_changes("norm") if r["product_id"] == БУТЫЛКА and r["by"] == "Савва")
    eq("в истории — своей записью, how=hand", (строка["new"], строка["how"]), (14, "hand"))
    eq("записавший — старший", (await db._db.stock_norms.find_one({"district": "jvc", "product_id": БУТЫЛКА}) or {}).get("by"), 1)
    st, res = await старший("/api/owner/stock/norm", {"district": "bbay", "product_id": ПИВО, "norm": 2.5})
    eq("полкоробки у старшего — как было", (st, res.get("norm")), (200, 2.5))
    st, res = await старший("/api/owner/stock/norm", {"district": "bbay", "product_id": ПИВО})
    eq("без числа у старшего — ноль, как было", (st, res.get("norm")), (200, 0))
    st, res = await старший("/api/owner/stock/norm", {"district": "bbay", "product_id": ПИВО, "norm": "много"})
    eq("нечисло у старшего — ноль, как было", (st, res.get("norm")), (200, 0))
    st, res = await старший("/api/owner/stock/norm", {"district": "марс", "product_id": ПИВО, "norm": 1})
    eq("чужой район у старшего — отказ, как было", (st, res.get("error")), (400, "bad_args"))
    st, res = await старший("/api/owner/stock/norm", b"{")
    eq("не JSON у старшего — отказ, как было", (st, res.get("error")), (400, "invalid_json"))

    print("── один путь, охрана, свои ручки ──────────────────────────────")
    src = open(os.path.join(ROOT, "operator_routes.py"), encoding="utf-8").read()
    sr = open(os.path.join(ROOT, "stock_routes.py"), encoding="utf-8").read()
    i = src.index("async def handle_op_norm_set")
    eq("оператор пишет тем же путём, что STAR", "stock_routes.norm_set(" in src[i:i + 1400], True)
    i = sr.index("async def handle_set_norm")
    eq("и STAR — им же", "await norm_set(" in sr[i:i + 800], True)
    eq("обе ручки под охраной оператора",
       len(re.findall(r"@require_operator\s+async def handle_op_norm", src)), 2)
    eq("ручки зарегистрированы",
       ('r.add_get("/api/operator/stock/norms", handle_op_norms)' in src
        and 'r.add_post("/api/operator/stock/norm", handle_op_norm_set)' in src), True)
    eq("«вернуть расчёт» оператору не дан", "norm/reset" in src or "del_stock_norm" in src, False)
    js = open(os.path.join(ROOT, "operator", "norms.js"), encoding="utf-8").read()
    eq("окно ходит только в свои две ручки", sorted(set(re.findall(r"/api/[a-z/]+", js))),
       ["/api/operator/stock/norm", "/api/operator/stock/norms"])
    html = open(os.path.join(ROOT, "operator", "index.html"), encoding="utf-8").read()
    eq("окно подключено к панели", '<script src="norms.js?v=' in html, True)
    eq("кнопка «Нормы» есть и живёт в меню",
       ('id="normBtn" onclick="opNorms.open()"' in html, "{id:'normBtn',  t:'Нормы'" in html,
        "#normBtn," in html.split("{display:none}")[0].rsplit("\n", 1)[-1]), (True, True, True))
    eq("в окне нет ни эмодзи, ни полупрозрачных заливок кнопок",
       (bool(re.search("[\U0001F300-\U0001FAFF☀-➿]", js)),
        bool(re.search(r"\.nrm-(?:st button|d)\{[^}]*background:rgba", js))), (False, False))


# ── окно в node ──────────────────────────────────────────────────────────────
УЗЕЛ = r"""
const fs = require('fs');
const SRC = fs.readFileSync(process.argv[2], 'utf8');
const o = {};
(async () => {
try{
  // время — по сценарию
  let now = 0, seq = 0; const timers = new Map(), intervals = new Map();
  globalThis.setTimeout = (fn, ms) => { const id = ++seq; timers.set(id, {fn, at: now + (ms || 0)}); return id; };
  globalThis.clearTimeout = id => { timers.delete(id); };
  globalThis.setInterval = (fn, ms) => { const id = ++seq; intervals.set(id, {fn, ms}); return id; };
  globalThis.clearInterval = id => { intervals.delete(id); };
  const micro = () => new Promise(r => setImmediate(r));
  async function advance(ms){
    const end = now + ms;
    for(;;){
      await micro();
      let next = null;
      for(const [id, t] of timers) if(t.at <= end && (!next || t.at < next.t.at)) next = {id, t};
      if(!next) break;
      timers.delete(next.id); now = Math.max(now, next.t.at); next.t.fn();
    }
    now = end; await micro();
  }

  // страница: окно пишет разметку само — её и читаем
  const strip = s => String(s).replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim();
  function rowsOf(html){
    return String(html).split('<div class="nrm-r').slice(1).map(ch => ({
      cls: ('nrm-r' + ch.slice(0, ch.indexOf('"'))).trim(),
      id: (ch.match(/id="nrm-([^"]+)"/) || [])[1],
      metaHtml: (ch.match(/<div class="nrm-b"><b>[^<]*<\/b><i>(.*?)<\/i><\/div>/s) || [])[1] || '',
      val: (ch.match(/value="([^"]*)"/) || ch.match(/<span class="nrm-v">([^<]*)</) || [])[1],
      mode: (ch.match(/inputmode="([^"]*)"/) || [])[1] || null,
      edit: ch.includes('class="nrm-st"')}));
  }
  let paints = 0;
  const els = {}; let rowStubs = {}, chipStubs = {}, topStubs = {};
  function mk(id, onHtml){
    let html = '', cls = new Set();
    const e = {id: id || '', value: '', dataset: {}, scrollTop: 0, _kids: {}, tagName: 'DIV',
      classList: {add: c => cls.add(c), remove: c => cls.delete(c), contains: c => cls.has(c)},
      addEventListener(){}, appendChild(c){ if(c && c.id) els[c.id] = c; return c; },
      querySelector(sel){ return sel in e._kids ? e._kids[sel] : null; },
      blur(){}, closest(){ return null; }, parentElement: null, nextElementSibling: null};
    Object.defineProperty(e, 'className', {get: () => [...cls].join(' '),
      set: v => { cls = new Set(String(v).split(/\s+/).filter(Boolean)); }});
    Object.defineProperty(e, 'innerHTML', {get: () => html, set: v => { html = String(v); if(onHtml) onHtml(); }});
    Object.defineProperty(e, 'textContent', {get: () => strip(html), set: v => { html = String(v); if(onHtml) onHtml(); }});
    return e;
  }
  const document = {hidden: false, activeElement: null, head: mk('head'), body: mk('body'),
    createElement: () => mk(''), querySelectorAll: () => [],
    getElementById(id){
      if(id === 'nrmOv') return els.nrmOv || null;
      if(!els.nrmOv) return null;
      if(id === 'nrmSub' || id === 'nrmTop' || id === 'nrmBody'){
        if(!els[id]) els[id] = mk(id, id === 'nrmBody' ? () => { paints++; rowStubs = {}; }
                                     : id === 'nrmTop' ? () => { topStubs = {}; chipStubs = {}; } : null);
        return els[id];
      }
      const top = els.nrmTop ? els.nrmTop.innerHTML : '';
      if(id === 'nrmStrip' || id === 'nrmQ'){
        if(!top.includes('id="' + id + '"')) return null;
        return topStubs[id] || (topStubs[id] = mk(id, id === 'nrmStrip' ? () => { chipStubs = {}; } : null));
      }
      if(id.startsWith('nrmT-')){
        const sh = topStubs.nrmStrip ? topStubs.nrmStrip.innerHTML : '';
        const m = sh.match(new RegExp('id="' + id + '">([^<]*)<'));
        if(!m) return null;
        if(!chipStubs[id]){ chipStubs[id] = mk(id); chipStubs[id].textContent = m[1]; }
        return chipStubs[id];
      }
      if(id.startsWith('nrm-')){
        const r = rowsOf(els.nrmBody ? els.nrmBody.innerHTML : '').find(x => x.id === id.slice(4));
        if(!r) return null;
        if(!rowStubs[id]){
          const e = mk(id); e.className = r.cls;
          const meta = mk(''); meta.innerHTML = r.metaHtml; e._kids['.nrm-b i'] = meta;
          if(r.edit){ const inp = mk(''); inp.value = r.val; inp.tagName = 'INPUT'; e._kids['.nrm-st input'] = inp; }
          rowStubs[id] = e;
        }
        return rowStubs[id];
      }
      return null;
    }};
  const toasts = [], pickers = [];
  globalThis.window = globalThis; globalThis.document = document; globalThis.curOp = 'Олеся';
  window.toast = t => toasts.push(t); window.haptic = () => {}; window.showOv = id => pickers.push(id);
  window.loadFail = fn => '<div class="lf" data-retry="' + fn + '"></div>';

  // сервер — по сценарию
  const DIST = [['jvc', 'B1'], ['bbay', 'B2'], ['silicon', 'B3'], ['alguses', 'B4'], ['tecom', 'B5']];
  const ITEMS = [{id: 'p1', no: 1, name: 'Absolut 1 ltr', cat: 'Водка', unit: 1},
                 {id: 'p5', no: 46, name: 'Smirnoff Vodka 1 ltr', cat: 'Водка', unit: 1},
                 {id: 'p43', no: 31, name: 'Heineken 0.33 can', cat: 'Пиво', unit: 24}];
  const srv = {p1: {jvc: 3, bbay: 0, silicon: 5, alguses: 1, tecom: 2},
               p5: {jvc: 0, bbay: 4, silicon: 0, alguses: 0, tecom: 0},
               p43: {jvc: 2.5, bbay: 1, silicon: 0, alguses: 0, tecom: 0.5}};
  const HAVE = {p1: {jvc: 7, bbay: 2, silicon: 0, alguses: 1, tecom: 3},
                p5: {jvc: null, bbay: 8, silicon: null, alguses: null, tecom: null},
                p43: {jvc: 4.5, bbay: 0, silicon: 0, alguses: 0, tecom: 0}};
  let canEdit = true, mode = 'ok';
  const view = () => JSON.parse(JSON.stringify({day: '2026-12-11',
    districts: DIST.map(([id, code]) => ({id, code, name: code})),
    items: ITEMS.map(r => ({...r, norm: srv[r.id], have: HAVE[r.id]})),
    mine: ['jvc', 'tecom'], can_edit: canEdit}));
  const calls = [], waiting = []; let from = 0;
  const boom = () => Promise.reject(Object.assign(new Error('x'), {status: 500}));
  window.opApi = {opFetch(path, opt){
    opt = opt || {};
    if((opt.method || 'GET') === 'GET'){
      calls.push(['GET', path, (opt.params || {}).as]);
      return mode === 'getfail' ? boom() : Promise.resolve(view());
    }
    const b = opt.body || {};
    calls.push(['POST', path, b.as, b.district, b.product_id, b.norm === undefined ? 'нет числа' : b.norm,
                b.was === undefined ? null : b.was]);
    const apply = () => { srv[b.product_id][b.district] = b.norm;
      return {ok: true, district: b.district, product_id: b.product_id, norm: b.norm}; };
    if(mode === 'fail') return boom();
    if(mode === 'slow') return new Promise(res => waiting.push(() => res(apply())));
    return Promise.resolve(apply());
  }};
  const since = () => { const x = calls.slice(from); from = calls.length; return x; };
  const G = ['GET', '/api/operator/stock/norms', 'Олеся'];
  const P = (d, pid, n, was) => ['POST', '/api/operator/stock/norm', 'Олеся', d, pid, n, was];
  o.G = G; o.P = [P('d', 'p', 1, 2)];

  (0, eval)(SRC);
  const N = window.opNorms;
  const body = () => els.nrmBody.innerHTML;
  const sub = () => strip(els.nrmSub.innerHTML);
  const chip = id => { const e = document.getElementById('nrmT-' + id); return e ? e.textContent : null; };
  const chips = () => [...(topStubs.nrmStrip ? topStubs.nrmStrip.innerHTML : '')
    .matchAll(/class="nrm-d([^"]*)"\s+onclick="opNorms\.pick\('([^']+)'\)"/g)].map(m => [m[2], m[1].trim()]);
  const cats = () => [...body().matchAll(/<div class="nrm-cat"><span>([^<]*)<\/span><b data-cat="[^"]*">([^<]*)<\/b>/g)]
    .map(m => [m[1], m[2]]);
  const list = () => rowsOf(body()).map(r => [r.id, r.cls, r.val, strip(r.metaHtml), r.mode, r.edit]);
  const row = pid => { const e = document.getElementById('nrm-' + pid); if(!e) return null;
    const inp = e.querySelector('.nrm-st input');
    return [e.className, inp ? inp.value : null, strip(e.querySelector('.nrm-b i').innerHTML)]; };
  const shown = () => els.nrmOv.classList.contains('show');
  const poll = () => [...intervals.values()][0].fn();
  const f = v => ({value: v});

  // ── открыли ──
  await N.open(); await micro();
  o.open = {calls: since(), shown: shown(), sub: sub(), rows: list(), cats: cats(), chips: chips(),
            totals: DIST.map(([id]) => chip(id)), polls: [...intervals.values()].map(t => t.ms),
            search: !!document.getElementById('nrmQ')};

  // ── три нажатия — один запрос после паузы ──
  N.step('p1', 1); N.step('p1', 1); N.step('p1', 1);
  o.taps = {row: row('p1'), sub: sub(), chip: chip('jvc'), calls: since()};
  await advance(499); o.taps.early = since();
  await advance(1); o.taps.sent = since(); o.taps.subSent = sub(); o.taps.rowSent = row('p1');
  await advance(1800); o.taps.later = sub();

  // ── вернули, как было ──
  N.step('p1', -1); N.step('p1', -1); N.step('p1', -1);
  o.back = {row: row('p1')}; await advance(500); o.back.calls = since();

  // ── пиво полкоробками; ниже нуля не уходит ──
  N.step('p43', 1); const plus = row('p43')[1]; N.step('p43', -1); N.step('p43', -1);
  o.beer = {plus, row: row('p43')};
  N.step('p5', -1); o.beer.zero = row('p5');
  await advance(500); o.beer.calls = since();

  // ── число набрали ──
  let el = f('12'); N.type('p5', el); const t1 = [el.value, row('p5')];
  el = f('абв'); N.type('p5', el); const t2 = el.value;
  el = f('7,4'); N.type('p5', el); const t3 = el.value;
  el = f('99999'); N.type('p1', el); const t4 = el.value;
  el = f('3,3'); N.type('p43', el); const t5 = el.value;
  await advance(500); o.typed = {t1, t2, t3, t4, t5, calls: since()};
  N.type('p1', f('3')); await advance(500); o.typed.reset = since();
  await advance(2000);

  // ── другой район ──
  els.nrmBody.scrollTop = 250; N.pick('bbay');
  o.pick = {chips: chips(), rows: list().map(r => r.slice(0, 4)), cats: cats(), scroll: els.nrmBody.scrollTop, calls: since()};
  N.step('p1', 1); await advance(500); o.pick.sent = since(); o.pick.chip = chip('bbay');
  N.pick('jvc'); o.pick.back = row('p1'); await advance(2000);

  // ── поиск ──
  N.find('heine'); const g1 = list().map(r => r[0]), g1c = cats();
  N.find('46'); const g2 = list().map(r => r[0]);
  N.find('zzz'); const g3 = strip(body());
  N.find(''); const g4 = list().map(r => r[0]);
  o.find = {g1, g1c, g2, g3, g4, calls: since()};

  // ── сервер отказал ──
  mode = 'fail'; N.step('p1', 1); N.step('p5', 1);
  const before = [row('p1'), row('p5')];
  els.nrmBody.scrollTop = 140;
  await advance(500);
  o.fail = {before, calls: since(), toasts: toasts.splice(0), sub: sub(), bad: /class="bad"/.test(els.nrmSub.innerHTML),
            rows: [row('p1'), row('p5')], scroll: els.nrmBody.scrollTop};
  mode = 'ok'; await advance(4000); o.fail.later = sub();

  // ── нажали ещё, пока прошлое в пути ──
  mode = 'slow'; N.step('p1', 1); await advance(500); const i1 = since();
  N.step('p1', 1); await advance(500); const i2 = since();
  waiting.shift()(); await advance(80); const i3 = since();
  waiting.shift()(); await advance(0);
  o.flight = {i1, i2, i3, sub: sub(), row: row('p1'), left: waiting.length}; mode = 'ok';
  await advance(2000);

  // ── чужие правки ──
  srv.p5.jvc = 8; N.step('p1', 1); poll(); await micro();
  const j1 = {calls: since(), p1: row('p1'), p5: row('p5')};
  await advance(500); const j1b = since(); await advance(2000);
  els.nrmBody.scrollTop = 333; let was = paints; poll(); await micro();
  const j2 = {calls: since(), p5: row('p5'), p1: row('p1'), scroll: els.nrmBody.scrollTop, painted: paints - was};
  was = paints; poll(); await micro(); const j3 = {calls: since(), painted: paints - was};
  srv.p5.jvc = 9; document.activeElement = {tagName: 'INPUT', closest: s => s === '#nrmBody' ? {} : null, blur(){}};
  was = paints; poll(); await micro(); const j4 = {calls: since(), painted: paints - was, p5: row('p5')};
  document.activeElement = null;
  document.hidden = true; poll(); await micro(); const j5 = since(); document.hidden = false;
  mode = 'getfail'; was = paints; poll(); await micro();
  const j6 = {calls: since(), painted: paints - was, sub: sub(), rows: list().length}; mode = 'ok';
  poll(); await micro(); const j7 = {calls: since(), p5: row('p5')};
  o.poll = {j1, j1b, j2, j3, j4, j5, j6, j7};

  // ── закрыли с неушедшей правкой ──
  N.step('p43', 1); N.close(); await micro();
  o.close = {calls: since(), shown: shown(), polls: intervals.size};
  await advance(2000);

  // ── закрыли и сразу открыли: две правки в очереди ──
  await N.open(); await micro(); since(); mode = 'slow';
  N.step('p1', 1); N.step('p5', 1); N.close(); await micro(); const l1 = since();
  const opened = N.open(); await micro(); const l2 = {calls: since(), shown: shown(), rows: list().length};
  waiting.shift()(); await advance(60); const l3 = since();
  waiting.shift()(); await advance(60); await opened; await micro(); const l4 = since();
  o.reopen = {l1, l2, l3, l4, rows: [row('p1'), row('p5')], toasts: toasts.splice(0), left: waiting.length,
              polls: intervals.size};
  mode = 'ok'; await advance(2000);

  // ── тест-режим ──
  N.close(); await micro(); since();
  canEdit = false; await N.open(); await micro();
  const n1 = list().map(r => [r[0], r[2], r[5]]);
  N.step('p1', 1); el = f('50'); N.type('p1', el); await advance(600);
  o.test = {rows: n1, calls: since(), after: list().map(r => r[2]), field: el.value}; canEdit = true;

  // ── оператор не выбран ──
  N.close(); await micro(); since();
  globalThis.curOp = ''; await N.open(); await micro();
  o.noop = {calls: since(), shown: shown(), pickers: pickers.splice(0)}; globalThis.curOp = 'Олеся';

  // ── нормы не прочитались ──
  mode = 'getfail'; await N.open(); await micro();
  o.loadfail = {calls: since(), body: body(), sub: sub(), top: els.nrmTop.innerHTML, shown: shown()};
  mode = 'ok'; await N.open(); await micro();
  o.retry = {calls: since(), rows: list().length, sub: sub()};
}catch(e){ o.crash = String(e && e.stack || e); }
console.log(JSON.stringify(o));
})();
"""


def окно():
    print("── окно «Нормы» (operator/norms.js в node) ────────────────────")
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(УЗЕЛ); path = f.name
    try:
        p = subprocess.run(["node", path, os.path.join(ROOT, "operator", "norms.js")],
                           capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(path)
    if p.returncode or not p.stdout.strip():
        eq("node исполнил окно", (p.returncode, p.stderr[-1500:]), (0, ""))
        return
    o = json.loads(p.stdout.strip().splitlines()[-1])
    if "crash" in o:
        eq("сценарий окна дошёл до конца", o["crash"][:1500], "")
        return
    G = o["G"]
    P = lambda d, pid, n, was: ["POST", "/api/operator/stock/norm", "Олеся", d, pid, n, was]   # noqa: E731

    a = o["open"]
    eq("открыли — одно чтение, с именем оператора", (a["calls"], a["shown"]), ([G], True))
    eq("шапка — итог всех районов", a["sub"], "Всего 19")
    eq("районы — все пять с итогом нормы; выбран первый свой, свои отмечены",
       (a["chips"], a["totals"]),
       ([["jvc", "on mine"], ["bbay", ""], ["silicon", ""], ["alguses", ""], ["tecom", "mine"]], ["5,5", "5", "5", "1", "2,5"]))
    eq("строки выбранного района: норма в поле, «на полке», ноль серым, не вносили — прочерк",
       a["rows"], [["p1", "nrm-r", "3", "на полке 7", "numeric", True],
                   ["p5", "nrm-r z", "0", "на полке —", "numeric", True],
                   ["p43", "nrm-r", "2,5", "на полке 4,5", "decimal", True]])
    eq("категории в порядке полки, с итогом", a["cats"], [["Водка", "3"], ["Пиво", "2,5"]])
    eq("поиск на месте; чужие правки спрашиваем каждые 20 секунд", (a["search"], a["polls"]), (True, [20000]))

    t = o["taps"]
    eq("три нажатия — строка отвечает сразу: число, «было», итог района, «сохраняю…»",
       (t["row"], t["chip"], t["sub"]), (["nrm-r ed", "6", "на полке 7 · было 3"], "8,5", "Всего 22 · сохраняю…"))
    eq("запроса ещё нет — ни сразу, ни через 499 мс", (t["calls"], t["early"]), ([], []))
    eq("через полсекунды — один запрос: итог серии и что было до неё", t["sent"], [P("jvc", "p1", 6, 3)])
    eq("«сохранено», строка как стояла; через пару секунд отметка уходит",
       (t["subSent"], t["rowSent"], t["later"]), ("Всего 22 · сохранено", ["nrm-r ed", "6", "на полке 7 · было 3"], "Всего 22"))
    eq("вернули, как было, — «было» уходит, запрос ушёл", (o["back"]["row"], o["back"]["calls"]),
       (["nrm-r", "3", "на полке 7"], [P("jvc", "p1", 3, 6)]))

    b = o["beer"]
    eq("пиво: шаг — полкоробки", (b["plus"], b["row"], b["calls"]),
       ("3", ["nrm-r ed", "2", "на полке 4,5 · было 2,5"], [P("jvc", "p43", 2, 2.5)]))
    eq("ниже нуля не уходит и запроса не шлёт", b["zero"], ["nrm-r z", "0", "на полке —"])

    t = o["typed"]
    eq("набрали 12 — в поле и в строке", t["t1"], ["12", ["nrm-r ed", "12", "на полке — · было 0"]])
    eq("нечисло — поле возвращается к норме; «7,4» у бутылки — 7; потолок 9 999; «3,3» у пива — 3,5",
       (t["t2"], t["t3"], t["t4"], t["t5"]), ("12", "7", "9\u202f999", "3,5"))
    eq("ушло по одному запросу на клетку — последним числом",
       t["calls"], [P("jvc", "p5", 7, 0), P("jvc", "p1", 9999, 3), P("jvc", "p43", 3.5, 2)])

    k = o["pick"]
    eq("другой район: выбран он, список его, прокрутка в начало, запросов нет",
       (k["chips"][:2], k["rows"], k["cats"], k["scroll"], k["calls"]),
       ([["jvc", "mine"], ["bbay", "on"]],
        [["p1", "nrm-r z", "0", "на полке 2"], ["p5", "nrm-r", "4", "на полке 8"], ["p43", "nrm-r", "1", "на полке 0"]],
        [["Водка", "4"], ["Пиво", "1"]], 0, []))
    eq("правка чужого района уходит с его кодом, итог района растёт", (k["sent"], k["chip"]), ([P("bbay", "p1", 1, 0)], "6"))
    eq("вернулись в свой — его числа", k["back"], ["nrm-r", "3", "на полке 7"])

    g = o["find"]
    eq("поиск: по названию, по номеру листа, пусто, сброс — без запросов",
       (g["g1"], g["g1c"], g["g2"], g["g3"], g["g4"], g["calls"]),
       (["p43"], [["Пиво", "3,5"]], ["p5"], "Ничего не нашли", ["p1", "p5", "p43"], []))

    x = o["fail"]
    eq("сервер отказал: до ответа строки показывали нажатое",
       x["before"], [["nrm-r ed", "4", "на полке 7 · было 3"], ["nrm-r ed", "8", "на полке — · было 0"]])
    eq("после отказа остальное не шлём, а перечитываем", x["calls"], [P("jvc", "p1", 4, 3), G])
    eq("всплыло «Норма не сохранилась», в шапке «не сохранилось» красным", (x["toasts"], x["sub"], x["bad"]),
       (["Норма не сохранилась"], "Всего 28 · не сохранилось", True))
    eq("строки — как на сервере, без «было»; список не прыгнул", (x["rows"], x["scroll"], x["later"]),
       ([["nrm-r", "3", "на полке 7"], ["nrm-r", "7", "на полке —"]], 140, "Всего 28"))

    x = o["flight"]
    eq("нажали, пока прошлое в пути: второй запрос ждёт ответа на первый",
       (x["i1"], x["i2"], x["i3"]), ([P("jvc", "p1", 4, 3)], [], [P("jvc", "p1", 5, 3)]))
    eq("оба ушли, строка — последнее нажатие", (x["sub"], x["row"], x["left"]),
       ("Всего 30 · сохранено", ["nrm-r ed", "5", "на полке 7 · было 3"], 0))

    j = o["poll"]
    eq("своя правка в очереди — чужие числа экран не трогают",
       (j["j1"]["calls"], j["j1"]["p1"], j["j1"]["p5"], j["j1b"]),
       ([G], ["nrm-r ed", "6", "на полке 7 · было 3"], ["nrm-r", "7", "на полке —"], [P("jvc", "p1", 6, 5)]))
    eq("свои ушли — чужая правка подтянулась, прокрутка на месте, «было» своей строки цело",
       (j["j2"]["calls"], j["j2"]["p5"], j["j2"]["p1"], j["j2"]["scroll"], j["j2"]["painted"]),
       ([G], ["nrm-r", "8", "на полке —"], ["nrm-r ed", "6", "на полке 7 · было 3"], 333, 1))
    eq("ничего не изменилось — список не перерисован", (j["j3"]["calls"], j["j3"]["painted"]), ([G], 0))
    eq("набирают число — список не трогаем", (j["j4"]["painted"], j["j4"]["p5"]), (0, ["nrm-r", "8", "на полке —"]))
    eq("панель свернута — не спрашиваем", j["j5"], [])
    eq("сеть пропала — молча, экран как был", (j["j6"]["calls"], j["j6"]["painted"], j["j6"]["sub"], j["j6"]["rows"]),
       ([G], 0, "Всего 32", 3))
    eq("сеть вернулась — чужая правка на экране", (j["j7"]["calls"], j["j7"]["p5"]), ([G], ["nrm-r", "9", "на полке —"]))

    c = o["close"]
    eq("закрыли с неушедшей правкой — она уходит сразу, опрос остановлен",
       (c["calls"], c["shown"], c["polls"]), ([P("jvc", "p43", 4, 3.5)], False, 0))

    r = o["reopen"]
    eq("закрыли с двумя правками: первая ушла", r["l1"], [P("jvc", "p1", 7, 6)])
    eq("сразу открыли: окно на экране, читать рано — ждём свои правки", (r["l2"]["calls"], r["l2"]["shown"], r["l2"]["rows"]), ([], True, 0))
    eq("вторая ушла числом, а не пустой", r["l3"], [P("jvc", "p5", 10, 9)])
    eq("и только потом чтение — на экране обе", (r["l4"], r["rows"], r["toasts"], r["left"], r["polls"]),
       ([G], [["nrm-r", "7", "на полке 7"], ["nrm-r", "10", "на полке —"]], [], 0, 1))

    t = o["test"]
    eq("тест-режим: числа без кнопок и полей", t["rows"], [["p1", "7", False], ["p5", "10", False], ["p43", "4", False]])
    eq("и нажатие, и ввод мимо: запросов нет, числа прежние", (t["calls"], t["after"], t["field"]), ([G], ["7", "10", "4"], "7"))
    eq("оператор не выбран — вместо окна выбор оператора", (o["noop"]["calls"], o["noop"]["shown"], o["noop"]["pickers"]),
       ([], False, ["opOv"]))
    x = o["loadfail"]
    eq("нормы не прочитались — картинка с «повторить», шапка и районы пусты",
       (x["calls"], x["body"], x["sub"], x["top"], x["shown"]),
       ([G], '<div class="lf" data-retry="opNorms.open()"></div>', "", "", True))
    eq("повтор — список на месте", (o["retry"]["calls"], o["retry"]["rows"], o["retry"]["sub"]), ([G], 3, "Всего 35,5"))


async def main():
    await сервер()
    окно()
    print("\nИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
