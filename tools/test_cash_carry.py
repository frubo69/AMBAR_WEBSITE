"""Несобранная выручка переезжает на следующий день (владелец, 19 сен 2026:
«пусть в сборе выручки будет кнопка „соберу завтра“, и программа аккумулирует
всю выручку, что он вчера не забрал — на следующий день он забирает выручку за
два дня»; «даже если не нажал, но за всю смену не нажал, что забрал, — всё
равно на следующий день писать, что надо собрать то, что вчера не собрал»).

mongomock + настоящие ручки STAR (/api/owner/cash-round, /cash-round/later,
/checklist/mark) и настоящая строка чек-листа:
  • не отмечено «Получил» — едет на завтра само, без кнопки; копится, пока не
    получат; пустые дни пропускаются, цепочка не рвётся;
  • «Получил» закрывает и перенесённые дни (via), в самом дне они остаются
    видны; «снять отметку» возвращает их в перенос;
  • получено в свой день — дальше не едет;
  • раньше начала переноса (CASH_CARRY_FROM) не смотрим;
  • старая отметка на весь день обрывает цепочку;
  • «Соберу завтра» — на всех неполученных; строка чек-листа за день не
    горит; снять — горит снова; полученный и пустой район не трогает."""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MONGO_URI", ""); os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging
logging.disable(logging.CRITICAL)
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from mongomock_motor import AsyncMongoMockClient
import db, owner_routes as own, config_staff as staff, owner_auth
import cash_math as cm

FAIL = []
def eq(name, got, want):
    ok = got == want
    print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)

owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
TEA = next(iter(cm.tea_rates()))
D0, D1, D2, D3 = "2026-09-17", "2026-09-18", "2026-09-19", "2026-09-20"
own.CASH_CARRY_FROM = D1                     # 17-е — до начала переноса
ORDERS = {}
def order(oid, day, office, total, **kw):
    ORDERS[oid] = {"order_id": oid, "office_id": office, "status": "delivered", "total": total,
                   "payment_method": "cash", "_day": day, **kw}
async def orders_from(since): return dict(ORDERS)
own.db.orders_from = orders_from
own._order_day = lambda o: o.get("_day")
staff.drivers = lambda: [{"name": "Водитель А", "district": "jvc", "operator": "Оператор"},
                         {"name": "Водитель Б", "district": "bbay", "operator": "Оператор"}]
own._biz_date = lambda *_: __import__("datetime").date.fromisoformat(D3)


async def main():
    db._db = AsyncMongoMockClient()["ambar_cash_carry"]
    # JVC: 17-го 500 (до переноса), 18-го 1000 + чай, 19-го ничего, 20-го 300.
    order("a", D0, "jvc", 500)
    order("b", D1, "jvc", 1050, items=[{"id": TEA, "qty": 1}])
    order("c", D3, "jvc", 300)
    # Бизнес Бей: 18-го 700, получено в тот же день; 19-го 400; 20-го пусто.
    order("d", D1, "bbay", 700)
    order("e", D2, "bbay", 400)
    await db.checklist_set(D1, "cash:bbay", True, "1")
    app = web.Application(); own.setup(app)
    async with TestClient(TestServer(app)) as cl:
        async def get(path, **params):
            r = await cl.get(path, params=params, headers={"Authorization": "tma 1"})
            return await r.json()
        async def post(path, body):
            r = await cl.post(path, json=body, headers={"Authorization": "tma 1"})
            return await r.json()
        dist = lambda cr, oid: next(x for x in cr["districts"] if x["id"] == oid)

        print("── перенос без кнопки ───────────────────────────────────────")
        cr = await get("/api/owner/cash-round", day=D3)
        j, b = dist(cr, "jvc"), dist(cr, "bbay")
        eq("JVC 20-го: своё 300 + несобранное 18-го 1000 (чай 50 отдельно), 17-е — до переноса",
           (j["net"], [(c["day"], c["net"], c["tips"]) for c in j["carry"]], j["net_all"], j["tips_all"]),
           (300, [(D1, 1000, 50)], 1300, 50))
        eq("пустое 19-е у JVC пропущено, цепочка дошла до 18-го", [c["day"] for c in j["carry"]], [D1])
        eq("Бизнес Бей 20-го пуст сам, но везёт 400 за 19-е — в сборе", (b["net"], b["net_all"], b["empty"]), (0, 400, False))
        eq("18-е Бизнес Бея получено в свой день — дальше не едет", [c["day"] for c in b["carry"]], [D2])
        eq("итог дня — со всем перенесённым", (cr["net_total"], cr["carry_total"], cr["need"]), (1700, 1400, 2))
        # Готовность по дням (владелец, 20 окт 2026: распределять любые собранные суммы)
        JVC, BB = own.OFFICE_CODES["jvc"], own.OFFICE_CODES["bbay"]
        дни = {x["day"]: x for x in cr["days"]}
        eq("по дням: 18-е ждёт JVC (Бизнес Бей сдал в свой день), 19-е ждёт Бизнес Бей, 20-е ждёт JVC — ни один не готов",
           [(d, x["ready"], x["wait"], x["got"]) for d, x in sorted(дни.items())],
           [(D1, False, [JVC], [BB]), (D2, False, [BB], []), (D3, False, [JVC], [])])

        print("── «Получил» закрывает и перенесённое ───────────────────────")
        await post("/api/owner/checklist/mark", {"day": D3, "item": "cash:jvc", "done": True})
        cr = await get("/api/owner/cash-round", day=D3)
        j = dist(cr, "jvc")
        eq("JVC получил 20-го — перенесённое остаётся видно в этом дне", (j["done"], j["net_all"], [c["day"] for c in j["carry"]]),
           (True, 1300, [D1]))
        дни = {x["day"]: x for x in cr["days"]}
        eq("по дням: 18-е готово (JVC через 20-е, Бизнес Бей в свой день) и 20-е готово, 19-е всё ещё ждёт Бизнес Бей",
           [(d, x["ready"], x["wait"]) for d, x in sorted(дни.items())], [(D1, True, []), (D2, False, [BB]), (D3, True, [])])
        eq("готовый день знает свою выручку: 18-е 1000 + 700", дни[D1]["net"], 1700)
        c18 = await get("/api/owner/cash-round", day=D1)
        eq("18-е JVC теперь «получил» (через 20-е)", dist(c18, "jvc")["done"], True)
        m = (await db.checklist_get(D1)).get("cash:jvc") or {}
        eq("отметка 18-го — via 20-го", (m.get("done"), m.get("via")), (True, D3))
        c21 = await get("/api/owner/cash-round", day="2026-09-21")
        eq("на 21-е JVC уже ничего не везёт", dist(c21, "jvc")["carry"], [])

        await post("/api/owner/checklist/mark", {"day": D3, "item": "cash:jvc", "done": False})
        cr = await get("/api/owner/cash-round", day=D3)
        eq("снял отметку — 18-е снова в переносе, не получено", (dist(cr, "jvc")["done"], [c["day"] for c in dist(cr, "jvc")["carry"]],
           dist(await get("/api/owner/cash-round", day=D1), "jvc")["done"]), (False, [D1], False))
        eq("и по дням 18-е снова ждёт JVC", [(x["day"], x["ready"]) for x in cr["days"]], [(D1, False), (D2, False), (D3, False)])

        print("── «Соберу завтра» ──────────────────────────────────────────")
        r = await post("/api/owner/cash-round/later", {"day": D3})
        eq("отложены оба неполученных района", sorted(r["changed"]), ["bbay", "jvc"])
        eq("решено по всем — строка чек-листа не горит", (r["later"], r["settled"], r["all_done"]), (2, True, False))
        c21 = await get("/api/owner/cash-round", day="2026-09-21")
        eq("21-го JVC везёт 18-е и 20-е, Бизнес Бей — 19-е",
           ([c["day"] for c in dist(c21, "jvc")["carry"]], [c["day"] for c in dist(c21, "bbay")["carry"]],
            dist(c21, "jvc")["net_all"]), ([D3, D1], [D2], 1300))
        await post("/api/owner/checklist/mark", {"day": D3, "item": "cash:bbay", "done": True})
        cr = await get("/api/owner/cash-round", day=D3)
        eq("получил после «Соберу завтра» — получено, не отложено", (dist(cr, "bbay")["done"], dist(cr, "bbay")["later"], cr["later"]),
           (True, False, 1))
        r = await post("/api/owner/cash-round/later", {"day": D3, "on": False})
        eq("снять «Соберу завтра» — только у отложенных", (r["changed"], r["later"], r["settled"]), (["jvc"], 0, False))

        print("── чек-лист ─────────────────────────────────────────────────")
        # Чек-лист не берёт день из будущего — проверяем на 19-м: JVC везёт
        # 18-е и не получен, Бизнес Бей получен (через 20-е).
        chk = await get("/api/owner/checklist", day=D2)
        row = next(x for x in chk.get("rows", []) if x.get("id") == "cash")
        eq("19-е: не решено, в подписи — прошлые дни", (row["state"] != "done", row["s"]),
           (True, "собрал 1 из 2 районов · выручка 1 400 AED · из них за прошлые дни 1 000"))
        await post("/api/owner/cash-round/later", {"day": D2})
        chk = await get("/api/owner/checklist", day=D2)
        row = next(x for x in chk.get("rows", []) if x.get("id") == "cash")
        eq("«Соберу завтра» на 19-е — строка решена, в подписи «соберу завтра 1»",
           (row["state"], "соберу завтра 1" in row["s"], row["n"]), ("done", True, 0))

        print("── старая отметка на весь день ──────────────────────────────")
        await db.checklist_set(D2, "cash", True, "1")
        c21 = await get("/api/owner/cash-round", day="2026-09-21")
        eq("отметка на весь 19-е обрывает цепочку Бизнес Бея", [c["day"] for c in dist(c21, "bbay")["carry"]], [])

        # Владелец, 19 сен 2026: «соберу завтра должна быть отдельно по каждому
        # району — вдруг он с какого-то забрал, а где-то просто не успевает».
        print("── «Соберу завтра» по одному району ─────────────────────────")
        order("f", D3, "silicon", 200)
        r = await post("/api/owner/cash-round/later", {"day": D3, "districts": ["silicon"]})
        eq("отложен только названный район", (r["changed"], dist(r, "silicon")["later"], dist(r, "jvc")["later"]),
           (["silicon"], True, False))
        eq("JVC не решён — строка чек-листа ещё горит", r["settled"], False)
        r = await post("/api/owner/cash-round/later", {"day": D3, "districts": ["jvc"]})
        eq("JVC — своей кнопкой; теперь решено по всем", (r["changed"], r["later"], r["settled"]), (["jvc"], 2, True))
        r = await post("/api/owner/cash-round/later", {"day": D3, "on": False, "districts": ["silicon"]})
        eq("снять у одного — второй остаётся отложенным",
           (r["changed"], dist(r, "silicon")["later"], dist(r, "jvc")["later"]), (["silicon"], False, True))
        r = await post("/api/owner/cash-round/later", {"day": D3, "districts": ["bbay"]})
        eq("полученный район не откладывается", (r["changed"], dist(r, "bbay")["done"], dist(r, "bbay")["later"]),
           ([], True, False))

        # Владелец, 24 окт 2026: «по каждому району за каждый день указать,
        # сколько денег реально сдали, и видеть остаток» — факт пишется в день
        # строки, страница сбора остаётся своя, книга того дня берёт его же.
        print("── «Сдали по факту» по дням ─────────────────────────────────")
        import shift_recon as R
        await db.checklist_set(D2, "cash", False, "1")          # цепочка JVC снова до 18-го
        cr = await get("/api/owner/cash-round", day=D3)
        eq("JVC 20-го везёт 18-е, факта ещё нет", [(c["day"], c["fact"]) for c in dist(cr, "jvc")["carry"]], [(D1, None)])
        # «Сдали по факту» сверяется с суммой дня — что сдали водители, обе пачки:
        # 1 000 выручки + 50 чая (владелец, 8 дек 2026: «это же простое а+б»).
        r = await post("/api/owner/cash-round/fact", {"day": D1, "page": D3, "district": "jvc", "fact": 990})
        j = dist(r, "jvc")
        eq("ответ — страница 20-го; факт лёг в строку 18-го, сегодняшний пуст",
           (r["day"], [(c["day"], c["hand"], c["fact"]) for c in j["carry"]], j["fact"]), (D3, [(D1, 1050, 990)], None))
        eq("отметка — в дне 18-го, с разницей", {k: v for k, v in (await db.checklist_get(D1))["cashfact:jvc"].items() if k in ("fact", "gap")},
           {"fact": 990, "gap": -60})
        eq("книга: разница 18-го из факта, 20-е не тронуто", (await R.book_gaps(D1, D1), await R.book_gaps(D3, D3)), ({D1: -60}, {}))
        order("g", D1, "jvc", 100)                              # заказ 18-го появился после того, как вписали
        cr = await get("/api/owner/cash-round", day=D3)
        eq("заказы 18-го поменялись — разница в отметке освежилась на экране 20-го",
           (dist(cr, "jvc")["carry"][0]["net"], (await db.checklist_get(D1))["cashfact:jvc"]["gap"], await R.book_gaps(D1, D1)),
           (1100, -160, {D1: -160}))
        r = await post("/api/owner/cash-round/fact", {"day": D3, "page": D3, "district": "jvc", "fact": 300})
        eq("факт за сегодня — в сегодняшней отметке, сошлось", (dist(r, "jvc")["fact"], dist(r, "jvc")["gap"]), (300, 0))
        r = await post("/api/owner/cash-round/fact", {"day": D1, "page": D3, "district": "jvc", "fact": None})
        eq("снять факт 18-го — строка пуста, книга 18-го без разницы",
           ([(c["day"], c["fact"]) for c in dist(r, "jvc")["carry"]], await R.book_gaps(D1, D1)), ([(D1, None)], {}))
        r = await post("/api/owner/cash-round/fact", {"day": "2026-13-01", "page": D3, "district": "jvc", "fact": 1})
        eq("кривой день — отказ", r.get("error"), "bad_day")
    print("\nвсё прошло" if not FAIL else f"\nНЕ ПРОШЛИ: {FAIL}")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
