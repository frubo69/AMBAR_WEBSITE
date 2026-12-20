"""Ревизия водителя: самопроверка района, которая склад не меняет, а старшего
оповещает (владелец, 20 дек 2026: «приведи интерфейсы, поведение программы к тому
состоянию, которое сейчас у старшего… Ревизия водителей не должна влиять на склад
никаким образом. Она просто должна оповещать старшего, что ревизия была проведена,
и ее нужно просто проверить, посмотреть. На это должен быть отдельный алерт в
чек-листе… опция „Отменить ревизию“. Точно так же они смогут просматривать свои
подходы»).

Настоящие ручки водителя и STAR (aiohttp, driver_routes и stock_routes), подпись
водителя — как у телеграма, база в памяти:
  А. Вход: район — только из подписи; без подписи, тест-водителю и без района —
     отказ; странице, открытой до 20 дек 2026, кнопка не включается.
  Б. Склад. Вокруг КАЖДОГО действия водителя сверяется вся база, кроме самих ревизий
     водителей: остатки, снимки, коды, метки «наклейка на ревизии», списания,
     ревизии старшего. Остаток районов до и после — один и тот же.
  В. Проход: вердикты, повтор, полкоробки, отмена скана, подходы, двое водителей в
     одной ревизии, чужая полка.
  Г. Ревизия старшего в том же районе в то же время: две записи, друг друга не видят.
  Д. Завершение: отчёт без денег, старшему одно сообщение с кнопкой, оператору ничего.
  Е. Чек-лист STAR: строка «Проверить саморевизию», «Проверено» её снимает; «Решения по
     ревизиям» и история ревизий её не знают; ручки старшего с её ключом — отказ.
  Ж. Возобновить, новая, отменить; двое нажали разом; учётные сутки.
  З. Маршрут «только оператор района» (op_route.own_chats) и кнопка под сообщением.

    python3 tools/test_driver_audit.py
"""
import asyncio, hashlib, hmac, importlib, json, os, sys, time
from datetime import datetime, timezone
from urllib.parse import urlencode
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""                              # пусто, но задано: .env такое не перекроет
os.environ["AMBAR_OWNER_IDS"] = "1"
os.environ["AMBAR_DRIVER_AUDIT"] = "1"               # выключенную проверяет test_driver_audit_off.py
os.environ["OWNER_WEBAPP_URL"] = "https://stand.example/owner/"
import logging
logging.disable(logging.CRITICAL)
from aiohttp import web                                                  # noqa: E402
from aiohttp.test_utils import TestClient, TestServer, make_mocked_request   # noqa: E402
from mongomock_motor import AsyncMongoMockClient                         # noqa: E402
import db, stock_routes as SR                                            # noqa: E402
import config_staff as staff                                             # noqa: E402
import driver_routes as DR, owner_auth, driver_audit as DA               # noqa: E402
import owner_routes, op_route, qr_routes                                 # noqa: E402

FAIL = []
def eq(name, got, want):
    ok = got == want
    print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)

ДЕНЬ = ["2026-09-19"]
T0 = datetime(2026, 9, 19, 6, 0, tzinfo=timezone.utc)
SR._biz_day = lambda *a, **k: ДЕНЬ[0]
TOKEN = "123456:TEST"
DR.DRIVER_BOT_TOKEN = TOKEN
ROSTER = {101: {"name": "Водитель А", "district": "jvc"}, 105: {"name": "Водитель Б", "district": "jvc"},
          102: {"name": "Водитель В", "district": "bbay"}, 107: {"name": "Водитель Г", "district": "bbay"}, 104: {"name": "Тест", "district": "jvc", "test": True},
          106: {"name": "Без района", "district": ""}}
async def _nosync(*a, **k): return None
staff.sync = _nosync
staff.driver_by_tg = lambda uid: dict(ROSTER[uid]) if uid in ROSTER else None
staff.test_driver = lambda uid, force=False: None
owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)

СТАРШЕМУ, ОПЕРАТОРАМ = [], []
async def _owners(kind, text, **k): СТАРШЕМУ.append({"kind": kind, "text": text, **k})
async def _ops(text, district="", **k): ОПЕРАТОРАМ.append((district, text))
owner_routes.notify_owners = _owners
op_route.send = _ops


class Ответ(dict):
    """Ответ ручки. Нет поля — пустой ответ, а не обрыв: сломанное ядро обязано
    провалить пункт, а не уронить тест посередине."""
    def __missing__(self, k): return Ответ()


async def _ответ(r):
    return json.loads(await r.text(), object_hook=Ответ) if r.content_type == "application/json" else Ответ()


def init_data(uid):
    pairs = {"auth_date": str(int(time.time())), "query_id": "q",
             "user": json.dumps({"id": uid, "first_name": "x"}, separators=(",", ":"))}
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    pairs["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(pairs)


def money_keys(o, path=""):
    """Где в ответе водителю лежат деньги."""
    bad = []
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("loss", "due", "price", "aed", "cost", "short_aed", "amount"):
                bad.append(path + "." + k)
            bad += money_keys(v, path + "." + k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            bad += money_keys(v, f"{path}[{i}]")
    return bad


async def отпечаток():
    """Вся база, кроме самих ревизий водителей."""
    out = {}
    for name in sorted(await db._db.list_collection_names()):
        if name.startswith("driver_audit"):
            continue
        rows = sorted(json.dumps(r, default=str, sort_keys=True, ensure_ascii=False)
                      for r in await db._db[name].find({}).to_list(length=100000))
        if rows:
            out[name] = rows
    return out


async def остаток():
    """Склад всех районов расчётом программы — тем же, что на экранах старшего."""
    SR.base_drop()
    return json.dumps(await SR._base_calc(ДЕНЬ[0]), default=str, sort_keys=True, ensure_ascii=False)


async def settle():
    for _ in range(100):
        if not DA._TELLS:
            return
        await asyncio.sleep(0.02)


async def чек():
    """Строки чек-листа STAR про ревизии."""
    r = make_mocked_request("GET", "/api/owner/checklist"); r["owner_id"] = 1; r["owner_user"] = {"id": 1}
    h = owner_routes.handle_checklist
    while hasattr(h, "__wrapped__"): h = h.__wrapped__
    rows = json.loads((await h(r)).text)["rows"]
    return [x for x in rows if x["id"] == "audit_drv"], [x for x in rows if x["id"] == "audit"]


async def посеять():
    """JVC: Absolut 5 (3 с кодами), Heineken 2 коробки (одна кодами — два по полкоробки);
    Бизнес Бей: Absolut 7; Силикон: Absolut 1."""
    d = db._db
    for oid, per in {"jvc": {"p1": 5, "p31": 2}, "bbay": {"p1": 7}, "silicon": {"p1": 1}}.items():
        await db.save_stock_count(oid, "2026-09-18", {"district": oid, "day": "2026-09-18",
            "counted_at": T0.isoformat(), "first_time": True, "counted_by": 0,
            "lines": [{"id": p, "name": p, "price": 100, "unit": SR._unit(SR._catalog()[p]), "actual": q,
                       "counted": True} for p, q in per.items()]})
    async def code(cid, pid, name, oid, qty=1, status="active", **k):
        await d.qr_codes.insert_one({"_id": cid, "status": status, "product_id": pid, "product_name": name,
            "label": f"{pid}#{cid}", "district": oid, "origin": oid, "src": "cover", "qty": qty, "at": T0, **k})
    for i in range(3):
        await code(f"a{i}", "p1", "Absolut 1 ltr", "jvc")
    await code("h0", "p31", "Heineken 0.33 can", "jvc", 0.5)
    await code("h1", "p31", "Heineken 0.33 can", "jvc", 0.5)
    for i in range(7):
        await code(f"bb{i}", "p1", "Absolut 1 ltr", "bbay")
    await code("wr0", "p1", "Absolut 1 ltr", "jvc", status="written")
    await code("so0", "p1", "Absolut 1 ltr", "jvc", status="sold")
    await code("si0", "p1", "Absolut 1 ltr", "silicon")
    # Метка «наклейка на ревизии» от ревизии старшего: ревизия водителя её не ставит и не снимает.
    await code("fnd", "p1", "Absolut 1 ltr", "jvc", status="written",
               found={"district": "jvc", "day": "2026-09-18", "at": T0})
    SR.base_drop()


async def main():
    db._db = AsyncMongoMockClient()["ambar_drv_audit"]
    await посеять()
    app = web.Application()
    DR.setup(app); SR.setup(app); qr_routes.setup(app)
    ТРОНУЛО, ПРОВЕРЕНО = [], []
    async with TestClient(TestServer(app)) as cl:
        async def drv(uid, method, path, body=None):
            """Запрос водителя. Вокруг каждого — сверка всей базы, кроме ревизий водителей."""
            до = await отпечаток()
            h = {"Authorization": "tma " + init_data(uid)} if uid else {}
            r = await cl.request(method, "/api/driver/audit" + path, json=body, headers=h)
            res = r.status, await _ответ(r)
            ПРОВЕРЕНО.append(path)
            if await отпечаток() != до: ТРОНУЛО.append((method, path, body))
            return res
        async def own(method, path, body=None, params=None):
            r = await cl.request(method, "/api/owner/stock" + path, json=body, params=params,
                                 headers={"Authorization": "tma 1"})
            return r.status, await _ответ(r)
        async def действие(uid, что, **body):
            return (await drv(uid, "POST", "/" + что, body))[1]
        async def скан(uid, c, **k):
            return await действие(uid, "scan", code=c, **k)
        async def разом(что, *кто):
            до = await отпечаток()
            rs = await asyncio.gather(*(cl.post("/api/driver/audit/" + что, json={}, headers={"Authorization": "tma " + init_data(u)})
                                        for u in кто))
            if await отпечаток() != до: ТРОНУЛО.append(("разом", что, кто))
            return [await _ответ(q) for q in rs]
        async def brief(uid): return (await drv(uid, "GET", "/brief?v=2"))[1]

        print("── А. вход и район ─────────────────────────────────────────────")
        eq("без подписи — 401", (await drv(0, "GET", ""))[0], 401)
        st, b = await drv(104, "GET", "")
        eq("тест-водителю ревизии нет", (st, b.get("error")), (403, "test_account"))
        st, b = await drv(106, "GET", "")
        eq("без района — no_district", (st, b.get("error")), (409, "no_district"))
        eq("без района — кнопки нет (brief none)", (await brief(106)).get("state"), "none")
        eq("кнопка: не начата, живая", await brief(101),
           {"state": "idle", "district_code": "B1", "district_name": "JVC", "scans": 0, "off": False})
        eq("страница, открытая до 20 дек 2026, номера листа не называет — кнопка неактивна",
           (await drv(101, "GET", "/brief"))[1]["off"], True)
        st, b = await drv(101, "GET", "?district=bbay")
        eq("район из подписи, не из запроса", (st, b["district"], b["district_code"]), (200, "jvc", "B1"))
        ключ = b["day"]
        eq("ключ ревизии водителя — день и номер через d", ключ, "2026-09-19.d01")
        rows = {r["id"]: r for r in b["rows"]}
        eq("Absolut: числится 5, с кодом 3, без кода 2, нашли 0",
           tuple(rows["p1"][k] for k in ("expected", "coded", "noqr", "actual")), (5, 3, 2, 0))
        eq("Heineken — коробками: числится 2, с кодом 1",
           tuple(rows["p31"][k] for k in ("expected", "coded", "noqr", "unit")), (2, 1, 1, 24))
        eq("лист до начала: не начата, подходов нет, денег нет",
           (b["audit"]["state"], b["sessions"], money_keys(b)), ("idle", [], []))
        eq("скан до начала ничего не начинает", (await скан(101, "a0"))["error"], "not_started")
        eq("завершать нечего", (await действие(101, "finish"))["error"], "not_started")
        eq("отменять нечего", (await действие(101, "cancel"))["ok"], False)

        был_остаток, была_база = await остаток(), await отпечаток()

        print("── В. проход ───────────────────────────────────────────────────")
        b = await действие(101, "start", district="bbay")
        eq("начал водитель А — идёт, подписано именем, район свой",
           (b["ok"], b["district"], b["audit"]["state"], b["audit"]["started_by"]), (True, "jvc", "running", "Водитель А"))
        eq("начать ещё раз — та же ревизия", (await действие(105, "start"))["day"], ключ)
        eq("у водителя другого района своя — не начата", (await brief(102))["state"], "idle")
        eq("завершить пустую при полной полке — отказ", (await действие(101, "finish"))["error"], "no_scans")
        r = await скан(101, "a0", ses="s1", day=ключ)
        eq("наша", (r["ok"], r["new"], r["verdict"], r["count"], r["total"], r["home_code"]), (True, True, "ok", 1, 1, "B1"))
        eq("в ответе скана денег нет", money_keys(r), [])
        r = await скан(101, "a0", ses="s1")
        eq("повтор — не второй раз", (r["ok"], r["new"], r["total"]), (True, False, 1))
        r = await скан(101, "bb0", ses="s1")
        eq("бутылка Бизнес Бея — числится за B2", (r["verdict"], r["home_code"], r["home_name"]), ("other", "B2", "Бизнес Бей"))
        eq("списанная", (await скан(101, "wr0", ses="s1"))["verdict"], "written")
        eq("ушла с заказом", (await скан(101, "so0", ses="s1"))["verdict"], "sold")
        r = await скан(101, "ЧУЖОЙ-КОД", ses="s1")
        eq("кода нет в реестре", (r["verdict"], r["product_id"]), ("alien", ""))
        r = await скан(105, "h0", ses="s2")
        eq("второй водитель — в ту же ревизию; пиво — полкоробки на код",
           (r["verdict"], r["count"], r["unit"]), ("ok", 0.5, 24))
        eq("помеченную «наклейка на ревизии» — как списанную", (await скан(105, "fnd", ses="s2"))["verdict"], "written")
        r = await скан(102, "bb1")
        eq("водитель другого района в неё не попадает", r["error"], "not_started")
        eq("кнопка: идёт", await brief(105),
           {"state": "running", "district_code": "B1", "district_name": "JVC", "scans": 7, "off": False})
        b = (await drv(105, "GET", ""))[1]
        eq("подходы: последний сверху, чей, сколько, сколько с вопросом",
           [(s["no"], s["id"], s["by_name"], s["n"], s["odd"]) for s in b["sessions"]],
           [(2, "s2", "Водитель Б", 2, 1), (1, "s1", "Водитель А", 5, 4)])
        eq("в подходе видно чужую бутылку", [i.get("home_code") for i in b["sessions"][1]["items"] if "home_code" in i], ["B2"])
        eq("счёт прохода при возврате в сканер", (await drv(101, "GET", "/scan"))[1]["counts"], {"p1": 5, "p31": 0.5})
        r = await действие(101, "undo", code="so0")
        eq("убрали скан", (r["ok"], r["total"]), (True, 4.5))
        eq("подход похудел", [s["n"] for s in (await drv(101, "GET", ""))[1]["sessions"]], [2, 4])
        for i in range(1, 6):
            r = await скан(101, f"bb{i}", ses="s3")
        eq("пять чужих подряд — сканер встаёт и спрашивает", (r["foreign_run"], r["foreign_stop"], r["home"]), (5, 5, "bbay"))
        r = await действие(101, "foreign-drop", home="bbay")
        eq("«Убрать и выйти» сняло хвост чужой полки", (r["ok"], r["removed"], sorted(r["codes"])),
           (True, 5, [f"bb{i}" for i in range(1, 6)]))
        eq("прежняя чужая бутылка осталась", (await drv(101, "GET", ""))[1]["scan"], {"total": 6, "odd": 4})

        print("── Г. ревизия старшего в то же время ───────────────────────────")
        st, sh = await own("GET", "/audit/sheet", params={"district": "jvc"})
        eq("старший не видит ревизию водителя своей идущей", (sh["audit"]["state"], sh["day"]), ("idle", ДЕНЬ[0]))
        st, r = await own("POST", "/audit/start", {"district": "jvc", "as": "Старший"})
        eq("старший начинает свою", (st, r["audit"]["state"], r["audit"]["started_by"]), (200, "running", "Старший"))
        await own("POST", "/audit/scan", {"district": "jvc", "code": "a1"})
        st, r = await own("GET", "/audit/scan", params={"district": "jvc"})
        eq("в его проходе только его скан", (r["counts"], r["total"]), ({"p1": 1}, 1))
        b = (await drv(101, "GET", ""))[1]
        eq("у водителя — по-прежнему свои", (b["day"], b["scan"]["total"], b["audit"]["started_by"]), (ключ, 6, "Водитель А"))
        r = await скан(101, "a1", ses="s4", day=ДЕНЬ[0])
        eq("ключ ревизии старшего водителю не открывается — скан ушёл в свою", (r["new"], r["total"]), (True, 5.5))
        st, r = await own("GET", "/audit/scan", params={"district": "jvc"})
        eq("у старшего от него ничего не прибавилось", r["total"], 1)
        db_старшего = await db.audit_get("jvc", ДЕНЬ[0])
        eq("«Отменить» и «Завершить» водителя ревизию старшего не трогают (ключ старшего в запросе)",
           (await действие(102, "cancel", day=ДЕНЬ[0]))["ok"], False)
        eq("запись старшего прежняя", await db.audit_get("jvc", ДЕНЬ[0]), db_старшего)
        st, r = await own("POST", "/audit/drop", {"district": "jvc", "as": "Старший"})
        eq("старший свою отменил — у водителя идёт", (st, (await brief(101))["state"]), (200, "running"))
        СТАРШЕМУ.clear()

        print("── Д. завершение ───────────────────────────────────────────────")
        b = await действие(101, "finish", day=ключ, note="Две бутылки <b>разбились</b>")
        await settle()
        a = b["audit"]
        eq("завершена, подписана, с комментарием", (b["ok"], a["state"], a["finished_by"], a["note"]),
           (True, "pending", "Водитель А", "Две бутылки <b>разбились</b>"))
        # Absolut: своих с кодом три, под камерой были две свои и две списанные — счётом
        # своих не меньше, недостачи нет; лишняя своя и чужая — в излишках.
        eq("недостача — по строкам", [(l["id"], l["qty"], l["unit"]) for l in a["short"]], [("p31", 0.5, 24)])
        eq("излишек: сколько, из них списанных, чужая — с районом и подходом", [(l["id"], l["qty"], l["written"], [
            (c["home_code"], c["ses"]) for c in l["codes"] if c["verdict"] == "other"]) for l in a["over"]],
           [("p1", 2, 2, [("B2", 1)])])
        eq("коды не из реестра — счёт и сами коды", (a["alien"], [(c["code"], c["done"]) for c in a["alien_codes"]]),
           (1, [("ЧУЖОЙ-КОД", False)]))
        eq("денег в отчёте водителю нет", money_keys(b), [])
        eq("подходы в отчёте на месте", [s["id"] for s in b["sessions"]], ["s4", "s2", "s1"])
        eq("старшему — одно сообщение события stock.audit", [x["kind"] for x in СТАРШЕМУ], ["stock.audit"])
        eq("операторам — ничего", ОПЕРАТОРАМ, [])
        x = СТАРШЕМУ[0] if СТАРШЕМУ else {"text": ""}
        for want in ("Саморевизия — B1 JVC", "Провёл Водитель А", "*Недостача:*", "Heineken 0.33 can — 0,5 кор",
                     "*Излишки:*", "числился за B2", "было списано 2", "Не из реестра: 1 код", "разбились",
                     "Склад не менялся. Посмотреть: STAR → Чек-лист смены → «Проверить саморевизию»"):
            eq(f"старшему: «{want}»", want in x["text"], True)
        eq("в сообщении нет сумм", "AED" in x["text"], False)
        eq("в ленту STAR — район и ключ (строка «Алертов» откроет отчёт)", x.get("meta"), {"district": "jvc", "day": ключ})
        btn = ((x.get("reply_markup") or {}).get("inline_keyboard") or [[{}]])[0][0]
        eq("кнопка «Открыть отчёт» — STAR сразу на отчёте", (btn.get("text"), (btn.get("web_app") or {}).get("url")),
           ("Открыть отчёт", f"https://stand.example/owner/?go=audit&d=jvc&day={ключ}"))
        eq("второе завершение — отказ", (await действие(101, "finish"))["error"], "finished")
        await settle()
        eq("и второго сообщения нет", len(СТАРШЕМУ), 1)
        for что, body in (("scan", {"code": "a2"}), ("undo", {"code": "a0"}), ("foreign-drop", {"home": "bbay"})):
            r = await действие(101, что, day=ключ, **body)
            eq(f"{что} после завершения — отказ", (r["ok"], r["error"]), (False, "finished"))
        eq("начать поверх завершённой — отказ, итог на экране",
           (lambda q: (q["ok"], q["error"], q["audit"]["state"]))(await действие(101, "start")), (False, "finished", "pending"))
        eq("отменить завершённую — отказ", (await действие(101, "cancel"))["error"], "already_finished")

        print("── Б. склад после завершения ───────────────────────────────────")
        eq("снимка склада от ревизии водителя нет",
           sorted({(c["district"], c["day"]) for c in await db._db.stock_counts.find({}).to_list(length=100)}),
           [("bbay", "2026-09-18"), ("jvc", "2026-09-18"), ("silicon", "2026-09-18")])
        стало = {k: v for k, v in (await отпечаток()).items() if not k.startswith(("audit_scans_dropped", "stock_audits"))}
        eq("база та же, что до начала (кроме отменённой ревизии самого старшего)", стало == была_база, True)
        eq("остаток всех районов тот же", await остаток() == был_остаток, True)
        метка = await db.qr_get("fnd")
        eq("метка «наклейка на ревизии» на месте", метка["found"]["day"], "2026-09-18")
        eq("прямая запись снимка под ключом водителя невозможна",
           (await db.save_stock_count("jvc", ключ, {"district": "jvc", "day": ключ, "lines": []}),
            await db._db.stock_counts.count_documents({"day": ключ})), (None, 0))
        eq("и метка под ключом водителя не ставится",
           (await db.qr_mark_found("a0", "jvc", ключ, T0), "found" in await db.qr_get("a0")), (False, False))

        print("── Е. чек-лист и ручки старшего ────────────────────────────────")
        св, реш = await чек()
        eq("в чек-листе одна строка «Проверить саморевизию»: красная, ведёт в отчёт",
           [(r["t"], r["go"], r["state"], r["n"]) for r in св], [("Проверить саморевизию", "audit_drv", "late", 1)])
        eq("подпись — район и главное, без единиц и имён", св[0]["s"], "B1 JVC · недостача 0,5 · излишки 2")
        eq("по нажатию — этот отчёт", св[0]["tasks"], [{"district": "jvc", "day": ключ, "code": "B1", "name": "JVC"}])
        eq("«Решения по ревизиям» её не видят", [(r["n"], "jvc" in json.dumps(r)) for r in реш], [(0, False)])
        st, r = await own("GET", "/audits")
        eq("в истории ревизий её нет", ключ in json.dumps(r), False)
        st, rep = await own("GET", "/audit/report", params={"district": "jvc", "day": ключ})
        eq("отчёт старшему: ревизия водителя, кто, комментарий, подходы",
           (st, rep.get("driver"), rep["audit"]["finished_by"], rep["audit"]["note"], len(rep["sessions"])),
           (200, True, "Водитель А", "Две бутылки <b>разбились</b>", 3))
        запись = await db.audit_get("jvc", ключ); база = await отпечаток()
        for путь in ("scan", "scan/undo", "scan/reset", "scan/foreign-drop", "start", "drop", "alien/drop", "finish",
                     "short", "over", "reopen", "restart", "short/undo", "over/undo"):
            st, r = await own("POST", "/audit/" + путь, {"district": "jvc", "day": ключ, "code": "a2", "as": "Старший",
                                                         "home": "bbay", "decision": "ignore", "verdict": "ignore"})
            eq(f"старший: {путь} с ключом водителя — отказ", (st, r.get("error")), (409, "driver_audit"))
        eq("и ничего не изменилось", (await db.audit_get("jvc", ключ) == запись, await отпечаток() == база), (True, True))
        st, r = await own("POST", "/audit/seen", {"district": "jvc", "day": ДЕНЬ[0]})
        eq("«Проверено» — только ревизии водителя", (st, r["error"]), (400, "unknown_audit"))
        st, r = await own("POST", "/audit/seen", {"district": "jvc", "day": ключ, "as": "Старший"})
        eq("«Проверено»", (st, r["ok"], r["audit"]["state"]), (200, True, "closed"))
        eq("строка из чек-листа ушла", (await чек())[0], [])
        eq("у водителя — «проверена»", ((await brief(101))["state"], (await drv(101, "GET", ""))[1]["audit"]["state"]), ("closed", "closed"))
        когда = (await db.audit_get("jvc", ключ))["closed_at"]
        st, r = await own("POST", "/audit/seen", {"district": "jvc", "day": ключ, "as": "Другой"})
        eq("повтор — не ошибка и отметку не переписывает", (st, (await db.audit_get("jvc", ключ))["closed_at"] == когда), (200, True))
        eq("«Проверено» склад не трогает", await остаток() == был_остаток, True)

        print("── Ж. возобновить, новая, отменить ─────────────────────────────")
        СТАРШЕМУ.clear()
        b = await действие(105, "reopen", day=ключ)
        eq("возобновил другой водитель: идёт, сканы на месте", (b["ok"], b["audit"]["state"], b["scan"]["total"]), (True, "running", 7))
        st, r = await own("POST", "/audit/seen", {"district": "jvc", "day": ключ})
        eq("«Проверено» у идущей — отказ", (st, r["error"]), (409, "not_finished"))
        st, r = await own("GET", "/audit/report", params={"district": "jvc", "day": ключ})
        eq("отчёта у идущей нет", (st, r["error"]), (404, "not_found"))
        eq("строки в чек-листе нет, пока идёт", (await чек())[0], [])
        eq("вторая, пока идёт первая, не начинается", (await действие(101, "restart"))["error"], "not_finished")
        await скан(105, "a2", ses="s5"); await скан(105, "h1", ses="s5")
        b1, b2 = await разом("finish", 101, 105); await settle()
        eq("двое завершили разом: одно прошло, сообщение одно",
           (sorted([b1["ok"], b2["ok"]]), sorted(str(q.get("error")) for q in (b1, b2)), len(СТАРШЕМУ)),
           ([False, True], ["None", "finished"], 1))
        eq("строка в чек-листе встала снова", len((await чек())[0]), 1)
        b = await действие(101, "restart")
        второй = b["day"]
        eq("новая — новой записью, с нуля", (b["ok"], второй, b["audit"]["state"], b["scan"]["total"], b["sessions"]),
           (True, "2026-09-19.d02", "running", 0, []))
        eq("прежняя ждёт старшего со своим отчётом", ((await db.audit_get("jvc", ключ)).get("finished_by_name") is not None, len((await чек())[0])), (True, 1))
        eq("прежнюю уже не возобновить", (await действие(101, "reopen", day=ключ))["error"], "not_last")
        r = await скан(101, "a2", day=ключ)
        eq("скан со старого экрана в новую не попал", (r["error"], (await drv(101, "GET", ""))[1]["scan"]["total"]), ("finished", 0))
        await скан(101, "a0", ses="n1", day=второй); await скан(101, "a1", ses="n1", day=второй)
        СТАРШЕМУ.clear()
        b = await действие(101, "cancel", day=второй)
        for _ in range(50):
            if СТАРШЕМУ: break
            await asyncio.sleep(0.02)
        eq("отменил вторую за сутки: на экране снова прежняя, как у старшего", (b["ok"], b["day"], b["audit"]["state"]), (True, ключ, "pending"))
        eq("старшему — что отменена", [("Саморевизия отменена" in q["text"], "Водитель А" in q["text"]) for q in СТАРШЕМУ], [(True, True)])
        eq("отменённая в чек-листе не стоит", [r["tasks"][0]["day"] for r in (await чек())[0]], [ключ])
        eq("её сканы — в архиве", (await db._db.driver_audit_scans.count_documents({"day": второй}),
                                   await db._db.driver_audit_scans_dropped.count_documents({"day": второй})), (0, 2))
        b1, b2 = await разом("start", 102, 107)
        eq("двое начали разом — одна ревизия на двоих", (b1["ok"], b2["ok"], b1["day"] == b2["day"],
           await db._db.driver_audits.count_documents({"district": "bbay"})), (True, True, True, 1))
        await скан(102, "bb1")
        b = await действие(107, "cancel")
        eq("первую за сутки отменили — «не начата», подходов нет", (b["ok"], b["audit"]["state"], b["scan"]["total"], b["sessions"]),
           (True, "idle", 0, []))
        b = await действие(107, "start")
        eq("и начать её можно снова, с нуля", (b["ok"], b["audit"]["state"], b["scan"]["total"]), (True, "running", 0))
        b1, b2 = await разом("restart", 101, 105)
        eq("двое начали новую разом — вторая та же, а не третья",
           (sorted([b1["ok"], b2["ok"]]), {b1["day"], b2["day"]}), ([False, True], {второй}))
        третий = второй
        eq("номер отменённой занят заново, с нуля", (await drv(101, "GET", ""))[1]["scan"]["total"], 0)
        await скан(101, "a0", ses="m1")

        print("── Б. бутылку внесли руками посреди ревизии водителя ───────────")
        async def p1_jvc():
            SR.base_drop()
            return float((await SR._base_calc(ДЕНЬ[0]))["jvc"]["have_exact"]["p1"])
        до = await p1_jvc()
        eq("на складе JVC Absolut — сколько и было в пересчёте старшего", до, 5.0)
        eq("наклейка ещё не в реестре", (await скан(101, "НОВЫЙ", ses="m1"))["verdict"], "alien")
        r = await cl.post("/api/owner/qr/scan", json={"code": "НОВЫЙ", "product_id": "p1", "district": "jvc", "mode": "new",
                                                      "as": "Старший"}, headers={"Authorization": "tma 1"})
        eq("старший внёс её — склад вырос на одну, как от любого прихода", (r.status, await p1_jvc() - до), (200, 1.0))
        b = (await drv(101, "GET", ""))[1]
        eq("в ревизии водителя она узнана", (b["scan"]["odd"], [x["verdict"] for x in (await drv(101, "GET", "/scan"))[1]["odd"]]), (0, []))
        await действие(101, "undo", code="НОВЫЙ"); r = await скан(101, "НОВЫЙ", ses="m1")
        eq("водитель поднёс её снова — приход остался приходом, метки «наклейка на ревизии» нет",
           (r["verdict"], await p1_jvc() - до, "found" in await db.qr_get("НОВЫЙ")), ("ok", 1.0, False))
        было_с_новой = await остаток()

        print("── Ж. учётные сутки ────────────────────────────────────────────")
        ДЕНЬ[0] = "2026-09-20"
        b = (await drv(101, "GET", ""))[1]
        eq("незавершённая с экрана не пропадает", (b["day"], b["audit"]["state"], b["scan"]["total"]), (третий, "running", 2))
        await действие(101, "finish", day=третий)
        b = (await drv(101, "GET", ""))[1]
        eq("завершённая вчерашняя уступает место: «не начата», новый ключ", (b["day"], b["audit"]["state"]), ("2026-09-20.d01", "idle"))
        eq("но старший её ещё не видел — строка стоит", третий in [r["tasks"][0]["day"] for r in (await чек())[0]], True)
        await settle()
        ДЕНЬ[0] = "2026-09-19"

        print("── Б. итог: склад ──────────────────────────────────────────────")
        eq(f"ни один из {len(ПРОВЕРЕНО)} запросов водителя ничего, кроме своей ревизии, не изменил", ТРОНУЛО, [])
        eq("проверены все действия", {"/start", "/scan", "/undo", "/foreign-drop", "/finish", "/cancel", "/reopen", "/restart"}
           - set(ПРОВЕРЕНО), set())
        eq("остаток всех районов прежний и после завершения", await остаток() == было_с_новой, True)
        eq("операторам за всё время ничего не ушло", ОПЕРАТОРАМ, [])
        # Старший считает сам — его ревизия склад меняет, как и меняла.
        await own("POST", "/audit/start", {"district": "silicon", "as": "Старший"})
        await own("POST", "/audit/scan", {"district": "silicon", "code": "si0"})
        st, r = await own("POST", "/audit/finish", {"district": "silicon", "as": "Старший"})
        eq("ревизия старшего снимок пишет, как писала", (st, r["audit"]["state"],
           await db._db.stock_counts.count_documents({"district": "silicon", "day": ДЕНЬ[0]})), (200, "closed", 1))

    print("── З. маршрут: только оператор района ──────────────────────────")
    OR = importlib.reload(op_route)            # настоящий send/own_chats, без подмены из начала
    ops = {501: "Оператор А", 502: "Оператор А", 503: "Оператор Б", 504: "Оператор В"}
    staff.operator_chats = lambda name: [t for t, n in ops.items() if n == name]
    был = dict(staff.DISTRICT_OPERATOR)
    staff.DISTRICT_OPERATOR["jvc"] = "Оператор А"
    hid = set()
    async def _hid(name): return name in hid
    OR.hidden = _hid
    eq("JVC — оба устройства его оператора, и только они", sorted(c["chat_id"] for c in await OR.own_chats("jvc")), [501, 502])
    eq("без приставки «подмена»", {c["prefix"] for c in await OR.own_chats("jvc")}, {""})
    hid.add("Оператор А")
    eq("оператор в скрытом режиме — никому (и не соседу)", await OR.own_chats("jvc"), [])
    hid.clear()
    staff.DISTRICT_OPERATOR["jvc"] = "Оператор В"           # перестановка на сегодня
    eq("перестановка: сегодняшний оператор района", [c["chat_id"] for c in await OR.own_chats("jvc")], [504])
    staff.DISTRICT_OPERATOR["jvc"] = "Оператор А"
    eq("неизвестный район — никому", await OR.own_chats("nowhere"), [])
    import api_server
    got = []
    async def _tg(token, chat, text, **k):
        got.append(chat); return {"ok": True, "result": {"message_id": 7}}
    api_server.tg_send = _tg; api_server.OPERATOR_BOT_TOKEN = "x"
    async def _reg(*a, **k): return None
    db.drv_msg_add = _reg
    await OR.send("текст", district="jvc", own_only=True)
    eq("send(own_only) — только устройства оператора района", sorted(got), [501, 502])
    staff.DISTRICT_OPERATOR.clear(); staff.DISTRICT_OPERATOR.update(был)

    print("── З. кнопка под сообщением старшему ───────────────────────────")
    calls = []
    async def _tg2(token, chat, text, parse_mode="Markdown", reply_markup=None, **k):
        calls.append(bool(reply_markup))
        if reply_markup: return {"ok": False, "description": "Bad Request: BUTTON_TYPE_INVALID"}
        return {"ok": True, "result": {"message_id": 9}}
    owner_routes.tg_send = _tg2
    r = await owner_routes._send_md("t", 1, "*Ревизия*", reply_markup=DA.open_button("jvc", ключ))
    eq("не приняли с кнопкой — ушло без неё", (r.get("ok"), calls), (True, [True, False]))
    os.environ["OWNER_WEBAPP_URL"] = ""
    eq("нет адреса STAR — нет и кнопки (свой домен людям не даём)", DA.open_button("jvc", ключ), None)

    print("\nвсё прошло" if not FAIL else f"\nНЕ ПРОШЛИ: {FAIL}")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
