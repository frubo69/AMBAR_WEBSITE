#!/usr/bin/env python3
"""«Эмуляция» (владелец, 5 дек 2026: «чтобы когда он выбирал эмуляцию оплаты
криптой заказ проходил РОВНО ТОЧНО ТАК ЖЕ КАК если бы он правда оплатил
криптой, просто оформлялся по факту без оплаты … в приложении операторам и
водителям должно быть все исключительно так же … единственное не добавляй
этот заказ к выручке … сделай это отдельным видом оплаты не трогай логику
оплаты криптой настоящую»). mongomock + настоящие обработчики, Telegram —
заглушки:

  • способ закрыт → 403 crypto_emu_not_allowed, заказа нет; открыт → заказ
    payment_method=crypto, paid, сумма в USDT как у счёта, клиент
    верифицирован, как после настоящей оплаты; на заказе скрытая метка;
  • настоящий крипто-заказ (промоушен счёта сторожем) на тот же состав —
    сообщение операторам и уведомление владельцу слово в слово;
  • всё, что видят водитель и оператор (карточка в приложениях, карточка в
    боте, итоги смены, две пачки, сверка, доска дня), с меткой и без неё
    одинаково, а у «Эмуляции» — как у настоящей крипты; кроме чая;
  • выручка владельца (обзор, столбики, район, книга дня, кошелёк, люди) —
    без «Эмуляции»;
  • чая с «Эмуляции» нет нигде — ни бутылочного, ни клиентского: обе пачки и
    итоги смены водителя, сбор выручки, книга дня, чай операторов, «Люди»
    (владелец, 9 дек 2026: «сделай так чтобы по эмуляции оплаты криптой чай
    не считался для всех аккаунтов»; до того чай с неё водитель отдавал);
  • флаг клиента видит и меняет только владелец, не менеджер;
  • оффер и тест-заказ «Эмуляцией» не оформить — как и криптой.

    python3 tools/test_crypto_emu.py
"""
import asyncio, copy, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
for k in ("OPERATOR_BOT_TOKEN", "DRIVER_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "BOT_TOKEN"):
    os.environ[k] = "x"
import logging; logging.disable(logging.CRITICAL)
from aiohttp.test_utils import make_mocked_request                  # noqa: E402
from mongomock_motor import AsyncMongoMockClient                     # noqa: E402
import db, api_server, op_route, owner_routes as owr                 # noqa: E402
import tobacco, config_offices, geo_watch, bizday, cash_math          # noqa: E402
import driver_routes as dr, operator_routes as opr, operator_bot     # noqa: E402
import shift_recon, finance_routes as fr, wallet_routes as wr        # noqa: E402

FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    вид = repr(дали)
    if ок and len(вид) > 100:                       # длинное совпало — без содержимого (там районы и люди из .env)
        вид = f"<{type(дали).__name__}, {len(дали) if hasattr(дали, '__len__') else '?'}>"
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {вид}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

def unwrap(h):
    while hasattr(h, "__wrapped__"): h = h.__wrapped__
    return h

SENT, OWNER = [], []
async def _none(*a, **k): return None
async def _tg(token, chat_id, text, *a, **k): return {"ok": True, "result": {"message_id": 1}}
async def _ops(text, district="", parse_mode="HTML", reply_markup=None, register=True, test=False, **kw):
    SENT.append(text); return {"7": 1}
async def _owner_new(*a, **k): OWNER.append((a, k))
async def _owners(*a, **k): return []
api_server.tg_send = _tg; api_server.tg_edit = _tg; api_server.tg_delete = _none
api_server.notify_owners = _owners; api_server.notify_owners_force = _owners
owr.notify_new_order = _owner_new; owr.notify_owners = _owners; owr.tg_send = _tg
op_route.send = _ops
tobacco.order_blocked = lambda *a, **k: False
D0 = opr._districts()[0]
config_offices.resolve_office = lambda src: (D0["id"], D0["name"], "form")
geo_watch.geo_bot_link = _none

CAT = api_server._load_catalog_by_id()
def line(pid, qty):
    p = CAT[pid]
    return {"id": pid, "name": p["name"], "qty": qty, "price": p["price"], "line_total": p["price"] * qty, "pcs": None}
CART = [line("p1", 2), line("p6", 1), line("p63", 1)]   # p63 — «чайная» бутылка
TOTAL = sum(l["line_total"] for l in CART)
USDT = round(math.ceil(TOTAL / api_server.CRYPTO_AED_PER_USDT / 0.01) * 0.01, 6)
REAL, EMU, SHUT = 21, 22, 23

def who(uid): return {"id": uid, "first_name": "Т", "username": "t", "language_code": "ru"}
def body(**extra):
    return {"initData": "x", "items": CART, "phone": "+971500000000", "address": "ул. Тест 1",
            "office_id": D0["id"], "lang": "ru", "subtotal": TOTAL, "total": TOTAL, **extra}

async def order(uid, **extra):
    api_server.validate_init_data = lambda s: who(uid)
    req = make_mocked_request("POST", "/api/order"); req._read_bytes = json.dumps(body(**extra)).encode()
    r = await api_server.handle_create_order(req)
    return r.status, json.loads(r.text)

def strip(o):
    o = copy.deepcopy(o); o.pop("crypto_emu", None); return o

# чем два заказа обязаны отличаться и так: номер, время, клиент, txid
OWN = ("order_id", "timestamp", "confirmed_at", "delivered_at", "updated_at", "customer_id")
def same_view(v):
    return {k: v[k] for k in v if k not in OWN}

async def main():
    db._db = AsyncMongoMockClient()["ambar_emu"]
    for uid in (REAL, EMU, SHUT):
        await db._db.users.insert_one({"telegram_id": uid, "first_name": "Т", "username": "t",
                                       "phone_verified": "+971500000000", "verified": False,
                                       "orders_total": 3, "orders_done": 0})
    await db.set_crypto_emu_allowed(EMU, True, by=1)

    print("способ закрыт")
    eq("чужому — 403", await order(SHUT, payment_method="crypto_emu"), (403, {"error": "crypto_emu_not_allowed"}))
    eq("заказа нет", await db._db.orders.count_documents({}), 0)

    print("\nзаказ «Эмуляцией»")
    SENT.clear(); OWNER.clear()
    st, r = await order(EMU, payment_method="crypto_emu")
    eq("200, не ждёт верификации", (st, r.get("ok"), r.get("needs_verification")), (200, True, False))
    ob = await db.get_order(r["order_id"])
    eq("для всех — крипта, оплачено", (ob["payment_method"], ob["paid"], ob["status"]), ("crypto", True, "pending"))
    eq("сумма в USDT как у счёта, перевода нет", (ob["crypto_amount_usdt"], ob.get("crypto_txid")), (USDT, None))
    eq("итог по каталогу", ob["total"], TOTAL)
    eq("скрытая метка на заказе", ob.get("crypto_emu"), True)
    eq("клиент верифицирован, как после оплаты", (await db.get_user(EMU)).get("verified"), True)
    emu_text, emu_owner = SENT[-1], OWNER[-1]

    print("\nнастоящая крипта — счёт, оплаченный в сети")
    SENT.clear(); OWNER.clear()
    p = api_server._crypto_order_payload(body(), REAL, who(REAL), "AMBREAL001", TOTAL)
    await api_server._crypto_promote_invoice({"order_id": "AMBREAL001", "customer_id": REAL,
                                              "amount_usdt": USDT, "order_payload": p}, "f" * 64, USDT)
    oa = await db.get_order("AMBREAL001")
    eq("настоящий заказ — крипта, оплачено", (oa["payment_method"], oa["paid"], oa.get("crypto_emu")), ("crypto", True, None))
    real_text, real_owner = SENT[-1], OWNER[-1]
    eq("операторам — слово в слово", emu_text.replace(ob["order_id"], "#"), real_text.replace("AMBREAL001", "#"))
    eq("в тексте нет ни слова об эмуляции", any(w in emu_text.lower() for w in ("эмул", "emu", "тест-заказ")), False)
    eq("банер крипты на месте", "ОПЛАЧЕНО ОНЛАЙН — КРИПТА" in emu_text and f"{USDT} USDT" in emu_text, True)
    ka, kb = dict(real_owner[1]), dict(emu_owner[1])
    pa, pb = dict(ka.pop("prepaid")), dict(kb.pop("prepaid"))
    pa.pop("txid"); pb.pop("txid")
    eq("владельцу — то же уведомление", (kb, pb, emu_owner[0][1:6]), (ka, pa, real_owner[0][1:6]))

    print("\nчто видят водитель и оператор")
    for o in (oa, ob):
        await db.update_order(o["order_id"], status="delivered", driver="Тест-водитель 1",
                              day=bizday.order_day(o), confirmed_at=o["timestamp"])
    oa, ob = await db.get_order("AMBREAL001"), await db.get_order(ob["order_id"])
    eq("карточка водителя: с меткой = без", dr._order_view(ob), dr._order_view(strip(ob)))
    eq("карточка водителя: как у настоящей", same_view(dr._order_view(ob)), same_view(dr._order_view(oa)))
    eq("водителю — оплачено, наличных 0", (dr._order_view(ob)["prepaid"], dr._order_view(ob)["cash_due"]), (True, 0))
    eq("карточка оператора: с меткой = без", opr._summary(ob), opr._summary(strip(ob)))
    eq("карточка оператора: как у настоящей", same_view(opr._summary(ob)), same_view(opr._summary(oa)))
    eq("в ответах приложений метки нет", ("crypto_emu" in dr._order_view(ob), "crypto_emu" in opr._summary(ob)), (False, False))
    card_b, card_a = await operator_bot.order_card(ob), await operator_bot.order_card(oa)
    tb = card_b[0] if isinstance(card_b, tuple) else card_b
    ta = card_a[0] if isinstance(card_a, tuple) else card_a
    eq("карточка в боте: как у настоящей", str(tb).replace(ob["order_id"], "#"), str(ta).replace("AMBREAL001", "#"))
    tea_a, tea_b = cash_math.order_tea(oa), cash_math.order_tea(strip(ob))
    eq("без метки у заказа есть чай (иначе проверки чая пустые)", (tea_a > 0, tea_b > 0), (True, True))
    eq("чай «Эмуляции» — 0, и клиентский тоже", (cash_math.order_tea(ob), cash_math.order_tea({**ob, "tip": 20})), (0, 0))
    eq("две пачки водителя: «Эмуляция» чая не добавляет", cash_math.piles([oa, ob], []), cash_math.piles([oa], []))
    eq("две пачки водителя: без метки тот же заказ дал бы чай", cash_math.piles([oa, strip(ob)], [])["tea"], tea_a + tea_b)
    eq("сверка смены: «крипта»", [r["pay"] for r in shift_recon.order_rows([oa, ob])], ["крипта", "крипта"])

    saved = (dr.db.get_orders_in_range, dr.db.get_driver_day, dr.db.writeoff_list, dr._biz_day)
    day = bizday.order_day(ob)
    async def _day(d, name): return {"shift_open_at": None, "extras": []}
    async def _wo(**kw): return []
    dr.db.get_driver_day = _day; dr.db.writeoff_list = _wo; dr._biz_day = lambda: day
    async def _rng_a(a, b, *x, **k): return [oa, ob]
    async def _rng_b(a, b, *x, **k): return [oa, strip(ob)]
    dr.db.get_orders_in_range = _rng_a
    m1 = await dr._shift_summary({"name": "Тест-водитель 1", "district": D0["id"]}, day)
    dr.db.get_orders_in_range = _rng_b
    m2 = await dr._shift_summary({"name": "Тест-водитель 1", "district": D0["id"]}, day)
    (dr.db.get_orders_in_range, dr.db.get_driver_day, dr.db.writeoff_list, dr._biz_day) = saved
    TEA_KEYS = ("hand", "tips", "tips_cash", "tips_other", "tips_by")
    rest = lambda m: {k: v for k, v in m.items() if k not in TEA_KEYS}
    eq("итоги смены водителя: всё, кроме чая, с меткой = без", rest(m1), rest(m2))
    eq("итоги смены водителя: чай только с настоящей", (m1["hand"]["tea"], m2["hand"]["tea"]), (tea_a, tea_a + tea_b))
    eq("итоги смены водителя: сдать столько же, чай ушёл в выручку",
       (m1["hand"]["in_hand"], m1["hand"]["revenue"] - m2["hand"]["revenue"]), (m2["hand"]["in_hand"], tea_b))
    eq("у водителя оба — крипта", (m1["pay"]["crypto"]["n"], m1["pay"]["crypto"]["aed"]), (2, 2 * TOTAL))

    async def scope(request, w): return set(), [D0["id"]]
    opr._op_scope = scope
    async def fresh(): return opr._districts()
    opr._fresh_districts = fresh
    class Req:
        def __init__(self, **q): self.query = q
        def get(self, k, d=None): return d
    async def board():
        db._ORDERS_WIN.clear()
        return json.loads((await unwrap(opr.handle_day_board)(Req())).body)
    b1 = await board()
    await db._db.orders.update_one({"order_id": ob["order_id"]}, {"$unset": {"crypto_emu": ""}})
    b2 = await board()
    await db._db.orders.update_one({"order_id": ob["order_id"]}, {"$set": {"crypto_emu": True}})
    b1.pop("at", None); b2.pop("at", None)                 # время сборки ответа
    eq("доска дня оператора: с меткой = без", b1, b2)

    print("\nвыручка владельца")
    s = (await fr._sales([day]))[day]
    tea = tea_a - int(oa.get("tip") or 0)
    eq("книга: выручка и крипта — только настоящий", (s["gross"], s["crypto"], s["orders"]), (TOTAL, TOTAL, 1))
    eq("книга: «без оплаты» не тронута", s["free"], 0)
    eq("книга: чай только с настоящего", (s["tea"], tea > 0), (tea, True))
    w = await wr._crypto_orders(set(), day[:7])
    eq("кошелёк: ждёт перевод только по настоящему", (w["n"], w["aed"], [x["order_id"] for x in w["free"]]),
       (1, TOTAL, ["AMBREAL001"]))
    allo = await db.get_all_orders()
    eq("столбики 7 дней — без «Эмуляции»", owr._last_7_days(allo)[-1], TOTAL)
    rq = make_mocked_request("GET", "/api/owner/finance?period=today"); rq["owner_id"] = 1; rq["is_owner"] = True
    fin = json.loads((await unwrap(owr.handle_finance)(rq)).text)
    eq("обзор: выручка — только настоящий", fin["revenue"]["current"], TOTAL)
    eq("обзор: крипта — один заказ", (fin["by_method"]["crypto"]["aed"], fin["by_method"]["crypto"]["count"]), (TOTAL, 1))
    eq("обзор: «без оплаты» пусто", (fin["by_method"].get("free") or {}).get("aed", 0), 0)
    rq = make_mocked_request("GET", f"/api/owner/office?id={D0['id']}&period=today"); rq["owner_id"] = 1
    off = json.loads((await unwrap(owr.handle_office)(rq)).text)
    eq("район: выручка и крипта — только настоящий", (off["revenue"]["current"], off["by_method"]["crypto"]["aed"]), (TOTAL, TOTAL))

    print("\nчай «Эмуляции» не считается нигде")
    bottles_a = tea_a - int(oa.get("tip") or 0)              # чай по каталогу, без клиентского
    eq("обзор: чай операторам — только с настоящего", fin["tips_out"]["total"], bottles_a)
    ca = (await owr._cash_amounts(day, [oa, ob]))[D0["id"]]
    eq("сбор выручки: чай района — только с настоящего", ca["tips"], tea_a)
    eq("сбор выручки: без метки было бы с обоих", (await owr._cash_amounts(day, [oa, strip(ob)]))[D0["id"]]["tips"], tea_a + tea_b)
    import op_tea
    op_tea._CACHE.clear()
    mt = await op_tea.month(day[:7])
    eq("чай операторов: только с настоящего", ([r["id"] for r in mt["rows"]], sum(r["aed"] for r in mt["rows"])),
       (["AMBREAL001"], tea_a))
    eq("«Люди»: чай по каталогу — только с настоящего",
       (owr._tips_by_driver([(None, oa), (None, ob)])[0], owr._tips_for([oa, ob])["total"]), (bottles_a, bottles_a))
    eq("«Люди»: без метки было бы с обоих", owr._tips_by_driver([(None, oa), (None, strip(ob))])[0],
       bottles_a + tea_b - int(ob.get("tip") or 0))

    print("\nфлаг клиента — только владельцу")
    u = await db.get_user(EMU)
    eq("владельцу виден", owr._serialize_user(u, owner=True).get("crypto_emu_allowed"), True)
    eq("менеджеру нет поля", "crypto_emu_allowed" in owr._serialize_user(u), False)
    async def debt(is_owner, b):
        rq = make_mocked_request("POST", f"/api/owner/customers/{EMU}/debt", match_info={"telegram_id": str(EMU)})
        rq["owner_id"] = 7; rq["is_owner"] = is_owner
        async def _j(): return b
        rq.json = _j
        resp = await unwrap(owr.handle_customer_debt)(rq)
        return resp.status, json.loads(resp.text)
    st, r = await debt(False, {"crypto_emu_allowed": False})
    eq("менеджер не выключит", (st, (await db.get_user(EMU)).get("crypto_emu_allowed")), (400, True))
    st, r = await debt(True, {"crypto_emu_allowed": False})
    eq("владелец выключит", (st, r["customer"].get("crypto_emu_allowed"), await db.is_crypto_emu_allowed(EMU)), (200, False, False))
    eq("выключено — заказ не пройдёт", (await order(EMU, payment_method="crypto_emu"))[1], {"error": "crypto_emu_not_allowed"})
    st, r = await debt(True, {"crypto_emu_allowed": True})
    eq("включена снова", (st, await db.is_crypto_emu_allowed(EMU)), (200, True))

    print("\nкак у крипты: оффер, тест, бан")
    eq("с оффером — нельзя", (await order(EMU, payment_method="crypto_emu", offer="TESTCODE"))[1], {"error": "offer_no_crypto"})
    api_server._TEST_ORDER_IDS = {EMU}
    eq("тест-заказом — нельзя", (await order(EMU, payment_method="crypto_emu", test=True))[1], {"error": "test_no_crypto"})
    await db._db.users.update_one({"telegram_id": EMU}, {"$set": {"is_banned": True}})
    eq("забаненному — нельзя", (await order(EMU, payment_method="crypto_emu"))[0], 403)
    eq("и флаг для него не действует", await db.is_crypto_emu_allowed(EMU), False)

    print("\nИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    sys.exit(1 if FAIL else 0)

asyncio.run(main())
