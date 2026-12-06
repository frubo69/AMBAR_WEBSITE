"""Бутылка с кодом другого района: не повторять недостачу и не вычитать у
района-хозяина дважды (владелец, 7 дек 2026, на вопрос после глубокой проверки
«Чинить наклейку чужого района: повтор недостачи и двойное вычитание у
района-хозяина?» — «да»).

Две дыры, обе сработали на проде:

1. Повтор недостачи. Ревизия видела на полке бутылку с кодом другого района
   и посчитала её в снимок; «Внести на район» не нажали — в реестре она так
   и осталась за другим районом. Следующая ревизия сравнивала «числится» (с
   этой бутылкой) со своими кодами (без неё) и писала ту же позицию
   недостачей заново. B3, 25 ноя 2026: Don Julio 1942 и Clase Azul — 3 400 из
   4 200 AED недостачи были повтором 19 ноября; пара выходила недостачей
   трижды. Там, где своя бутылка на месте, снимок рос на лишнюю единицу «без
   кода» с каждой ревизией.
   Теперь чужая бутылка, уже стоящая в снимке района, сравнивается наравне со
   своими, излишком второй раз не идёт и «без кода» не считается.

2. Двойное вычитание. «Внести на район» вычитало бутылку у района-хозяина,
   даже если тот уже пересчитали без неё: B4 числил Don Julio 1942 и Clase
   Azul по 1 вместо 2. Теперь не вычитает, если снимок хозяина — ревизия
   камерой, которая этой бутылки не видела, и код не появлялся там после.

mongomock + настоящий stock_routes.

    python3 tools/test_audit_other_held.py
"""
import asyncio, json, os, sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                  # noqa: E402
import db, stock_routes as SR, driver_audit as DA                  # noqa: E402
import owner_routes, pay_notify, backdate                          # noqa: E402
from config_offices import OFFICE_CODES                            # noqa: E402

U = timezone.utc
DAY = "2026-11-15"
K2, K3 = DAY + ".02", DAY + ".03"
O, O2 = sorted(OFFICE_CODES)[:2]
NAME = "Absolut 1 ltr"
P = "p1"
FAIL = []
OLD = None


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


def now():
    return datetime.now(U)


async def tick():
    await asyncio.sleep(0.02)


def unwrap(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def call(handler, body):
    req = make_mocked_request("POST", "/x")
    req["owner_id"] = 1
    async def _json(): return body
    req.json = _json
    r = await unwrap(handler)(req)
    return r.status, json.loads(r.body)


async def reg(code, district, at=None):
    await db._db.qr_codes.insert_one({
        "_id": code, "status": "active", "product_id": P, "product_name": NAME,
        "district": district, "origin": district, "at": at or now(), "src": "intake", "qty": 1,
        "label": code})
    SR.base_drop()


async def count(o, q):
    cat = SR._catalog()
    await db.save_stock_count(o, "2026-11-04", {
        "district": o, "day": "2026-11-04", "counted_at": (OLD + timedelta(hours=1)).isoformat(),
        "first_time": False, "counted_by": 0,
        "lines": [{"id": P, "name": NAME, "price": 100, "unit": SR._unit(cat[P]), "actual": q, "counted": True}]})
    SR.base_drop()


async def stock(o):
    SR.base_drop()
    have = ((await SR._district_base(DAY)).get(o) or {}).get("have_exact") or {}
    return float(have.get(P, 0))


async def base(own, other):
    """Прошлый пересчёт листом 9 дней назад: own — у района O, other — у O2."""
    global OLD
    for c in ("qr_codes", "qr_found", "qr_locks", "stock_counts", "stock_audits", "audit_scans",
              "audit_scans_dropped", "orders", "writeoffs", "stock_transfers", "supplies"):
        await db._db[c].delete_many({})
    OLD = now() - timedelta(days=9)
    await count(O, own)
    await count(O2, other)


async def audit(o, key, *codes):
    """Ревизия района o на ключе key: начать, отсканировать, завершить. Отчёт."""
    st, _ = await SR.audit_start(o, key, 1, "Старший"); assert st == 200, st
    await tick()
    for c in codes:
        await SR.audit_scan(o, key, c, 1, "Старший", "")
        await tick()
    st, rep = await SR.audit_finish(o, key, 1, "Старший"); assert st == 200, (st, rep)
    await tick()
    return rep


async def раньше(o, key, минут=60):
    """Ревизия района прошла час назад: её пересчёт и сканы — тем временем.
    Переезд излишка датируется секундой раньше пересчёта принимающего района,
    и в тесте, где всё идёт за доли секунды, лёг бы раньше пересчёта хозяина."""
    c = await db.get_stock_count(o, key)
    at = datetime.fromisoformat(c["counted_at"]) - timedelta(minutes=минут)
    await db._db.stock_counts.update_one({"district": o, "day": key}, {"$set": {"counted_at": at.isoformat()}})
    await db._db.audit_scans.update_many({"district": o, "day": key}, {"$set": {"at": at}})
    SR.base_drop()


async def snap(o, key):
    return next((l["actual"] for l in (await db.get_stock_count(o, key) or {}).get("lines") or []
                 if l["id"] == P), None)


def short(rep):
    return [(l["id"], l["qty"]) for l in (rep["audit"]["short"] or {}).get("lines") or []]


def over(rep):
    return [(l["id"], l["qty"], l.get("other") or 0, [c["code"] for c in l["codes"]])
            for l in (rep["audit"]["over"] or {}).get("lines") or []]


def row(rep_or_sheet):
    r = next((r for r in rep_or_sheet.get("rows") or [] if r["id"] == P), None)
    return r and (r["expected"], r["actual"], r["diff"], r.get("other") or 0, r.get("noqr") or 0)


async def внести(key=DAY):
    st, r = await call(SR.handle_audit_over, {"district": O, "day": key, "as": "Старший"})
    assert st == 200, (st, r)
    return r


async def main():
    db._db = AsyncMongoMockClient()["ambar_audit_other_held"]
    d = db._db
    async def _say(*a, **k): return []
    async def _tell(*a, **k): return 1
    pay_notify.tell_safe = _tell
    owner_routes.notify_owners = _say
    owner_routes.notify_owners_force = _say
    backdate.notify = _say
    SR._biz_day = lambda *a, **k: DAY

    print("A. Своей нет, чужая стоит: недостача один раз, а не в каждой ревизии")
    await base(1, 1)
    await reg("OWN", O, OLD)                           # своя — её на полке нет
    await reg("FOR", O2, OLD)                          # с кодом соседнего района — стоит здесь
    rep = await audit(O, DAY, "FOR")
    eq("первая: недостача 1 своей, излишек 1 чужая, снимок 1", (short(rep), over(rep), await snap(O, DAY)),
       ([(P, 1)], [(P, 1, 1, ["FOR"])], 1))
    st, r = await call(SR.handle_audit_short, {"district": O, "day": DAY, "blame": False, "as": "Старший"})
    eq("недостачу решили; «Внести на район» не нажали — ревизия ждёт", (r["audit"]["state"], await d.writeoffs.count_documents({})), ("pending", 1))
    st, r = await call(SR.handle_audit_restart, {"district": O, "day": DAY, "as": "Старший"})
    st, _ = await SR.audit_start(O, K2, 1, "Старший"); await tick()
    await SR.audit_scan(O, K2, "FOR", 1, "Старший", ""); await tick()
    sheet = await SR.audit_sheet(O, K2)
    eq("вторая, лист: числится 1, лежит 1, сошлось, чужих 0 (было: не хватает 1, чужая 1)", row(sheet), (1, 1, 0, 0, 0))
    eq("лист водителя: недостачи и лишних нет",
       (lambda t: (t["short"], t["over"]))(DA._sheet(sheet, await db.audit_get(O, K2) or {})["totals"]), (0, 0))
    st, rep = await SR.audit_finish(O, K2, 1, "Старший")
    eq("вторая: недостачи нет (было: та же 1 заново), излишка нет (было: тот же заново), закрыта сама",
       (short(rep), over(rep), rep["audit"]["state"]), ([], [], "closed"))
    eq("снимок 1, склад 1, списание одно", (await snap(O, K2), await stock(O), await d.writeoffs.count_documents({})), (1, 1.0, 1))
    eq("в ревизии записано, какой чужой код стоял в прежнем снимке", (await db.audit_get(O, K2)).get("held"), ["FOR"])

    print("B. «Внести на район» по первой ревизии — после второй")
    r = await внести(DAY)
    eq("перевезена 1, код теперь свой", ((r["audit"]["over"] or {}).get("moved"), (await db.qr_get("FOR"))["district"]), (1, O))
    eq("здесь по-прежнему 1 (не 2); у соседа — пересчёт листом — вычли: 0", (await stock(O), await stock(O2)), (1.0, 0.0))
    rep = await audit(O, K3, "FOR")
    eq("третья: бутылка уже своя — сошлось, чужих кодов в снимке нет",
       (row(rep) or (1, 1, 0, 0, 0), short(rep), over(rep), (await db.audit_get(O, K3)).get("held")), ((1, 1, 0, 0, 0), [], [], None))

    print("C. Своя на месте и чужая стоит: снимок не растёт")
    await base(1, 1)
    await reg("OWN", O, OLD)
    await reg("FOR", O2, OLD)
    rep = await audit(O, DAY, "OWN", "FOR")
    eq("первая: недостачи нет, излишек 1 чужая, снимок 2", (short(rep), over(rep), await snap(O, DAY), await stock(O)),
       ([], [(P, 1, 1, ["FOR"])], 2, 2.0))
    await call(SR.handle_audit_restart, {"district": O, "day": DAY, "as": "Старший"})
    await SR.audit_scan(O, K2, "OWN", 1, "Старший", ""); await tick()
    await SR.audit_scan(O, K2, "FOR", 1, "Старший", ""); await tick()
    eq("вторая, лист: числится 2, лежит 2, «без кода» 0 (было 1)", row(await SR.audit_sheet(O, K2)), (2, 2, 0, 0, 0))
    st, rep = await SR.audit_finish(O, K2, 1, "Старший")
    eq("вторая: ничего не расходится, снимок 2 (было 3 — лишняя «без кода»)",
       (short(rep), over(rep), await snap(O, K2), await stock(O)), ([], [], 2, 2.0))

    print("D. Чужая из снимка пропала — недостача здесь")
    rep = await audit(O, K3, "OWN")
    eq("третья: не хватает 1, снимок 1", (short(rep), over(rep), await snap(O, K3)), ([(P, 1)], [], 1))

    print("E. Хозяина пересчитали камерой без этой бутылки — второй раз не вычитаем")
    await base(0, 2)
    await reg("FOR", O2, OLD)                          # числится у соседа, стоит здесь
    await reg("HOME", O2, OLD)                         # бутылка соседа, которая у него на месте
    rep2 = await audit(O2, DAY, "HOME")
    await раньше(O2, DAY)
    eq("сосед: не хватает 1, снимок 1, склад 1", ([(l["id"], l["qty"]) for l in (rep2["audit"]["short"] or {}).get("lines") or []],
                                                   await snap(O2, DAY), await stock(O2)), ([(P, 1)], 1, 1.0))
    rep = await audit(O, DAY, "FOR")
    eq("здесь: излишек 1 чужая, снимок 1", (over(rep), await snap(O, DAY)), ([(P, 1, 1, ["FOR"])], 1))
    await внести(DAY)
    eq("внесли: здесь 1, у соседа по-прежнему 1 (было 0 — вычли второй раз)", (await stock(O), await stock(O2)), (1.0, 1.0))

    print("F. Хозяин видел бутылку в своей ревизии — вычитаем")
    await base(0, 2)
    await reg("FOR", O2, OLD)
    await reg("HOME", O2, OLD)
    await audit(O2, DAY, "HOME", "FOR")                # тогда обе стояли у соседа
    await раньше(O2, DAY)
    eq("сосед: снимок 2", (await snap(O2, DAY), await stock(O2)), (2, 2.0))
    rep = await audit(O, DAY, "FOR")                   # потом одну привезли сюда без переезда
    await внести(DAY)
    eq("внесли: здесь 1, у соседа 1", (await stock(O), await stock(O2)), (1.0, 1.0))

    print("G. Бутылку завели у хозяина после его ревизии — вычитаем")
    await base(0, 1)
    await reg("HOME", O2, OLD)
    await audit(O2, DAY, "HOME")
    await раньше(O2, DAY)
    await reg("FOR", O2)                               # приход у соседа уже после его пересчёта
    eq("сосед: снимок 1 + приход 1", (await snap(O2, DAY), await stock(O2)), (1, 2.0))
    rep = await audit(O, DAY, "FOR")
    await внести(DAY)
    eq("внесли: здесь 1, у соседа 1", (await stock(O), await stock(O2)), (1.0, 1.0))

    print("H. Обычный переезд от ревизии не зависит")
    await base(0, 1)
    await reg("HOME", O2, OLD)
    await audit(O2, DAY, "HOME")
    await раньше(O2, DAY)
    eq("сосед после ревизии: 1", await stock(O2), 1.0)
    await db.add_stock_transfer({"day": DAY, "from": O2, "to": O, "product_id": P, "qty": 1.0, "src": "hand",
                                 "by": 1, "by_kind": "owner", "at": now().isoformat()})
    eq("переезд руками: у соседа 0, здесь 1", (await stock(O2), await stock(O)), (0.0, 1.0))

    print(("\nПРОВАЛЫ: " + ", ".join(FAIL)) if FAIL else "\nвсё сошлось")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
