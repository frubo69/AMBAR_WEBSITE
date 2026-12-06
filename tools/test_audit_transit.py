"""Заказы в пути и продажа сверх остатка — без выдуманной недостачи и без
двойного списания (владелец, 6 дек 2026: «да, чини» — после глубокой проверки
логики ревизии на B3).

Бутылку снимают с полки, когда заказ приняли (confirmed_at), а склад вычитает
заказ, только когда отметят «доставлен». Пока заказ в пути, камера бутылку не
видит, а склад считает её на полке.

  • в пути во время ревизии — «числится» без этой бутылки, недостачи нет;
    в снимок она возвращается (поле fly), и при доставке склад списывает её
    один раз;
  • довезли после последнего скана, а сняли с полки раньше, чем камера дошла
    до позиции, — снимок не теряет бутылку второй раз;
  • заказ ждал принятия, когда позицию считали, — бутылка стояла на полке:
    момент ухода — принятие, не время заказа (было: излишек);
  • позицию не сканировали вовсе — то же для неё;
  • принят до прошлого пересчёта и в нём не вписан (fly) — склад его не
    числит, «числится» не трогаем, но снимок его вписывает: при доставке
    склад его вычтет; вписан — «числится» без него;
  • уехал, пока позицию считали: камера бутылку не посчитала — ушло, пока
    считали (зачёт), и снимок её возвращает; посчитала — снимок уже с ней;
    довезли после снимка — так же;
  • заказ водителя другого района — не с этой полки, не трогаем;
  • продано сверх остатка после скана (упёрлось в ноль) — отмотка не
    возвращает того, чего склад не вычитал (было: недостача на эту величину).

mongomock + настоящий stock_routes.

    python3 tools/test_audit_transit.py
"""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.WARNING)
from datetime import datetime, timezone, timedelta                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402
import db, stock_routes as sr                                      # noqa: E402

U = timezone.utc
FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

R = sorted(sr.OFFICE_IDS)[0]
ДЕНЬ = sr._biz_day()


def now():
    return datetime.now(U)


def iso(t, aware=False):
    t = t.astimezone(U)
    return t.isoformat() if aware else t.replace(tzinfo=None).isoformat()


async def мир(имя):
    db._db = AsyncMongoMockClient()[имя]
    sr.base_drop()


async def снимок(at, строки: dict, fly=None):
    doc = {"district": R, "day": at.date().isoformat(), "counted_at": at.isoformat(),
           "lines": [{"id": pid, "actual": n} for pid, n in строки.items()]}
    if fly is not None:
        doc["fly"] = fly
    await db._db.stock_counts.insert_one(doc)


async def код(c, pid, at):
    await db._db.qr_codes.insert_one({
        "_id": c, "status": "active", "product_id": pid, "district": R, "origin": R,
        "qty": 1, "label": c, "at": at, "src": "intake"})


async def заказ(номер, pid, принят, создан=None, доставлен=None, n=1):
    doc = {"order_id": номер, "status": "delivered" if доставлен else "approved", "office_id": R,
           "items": [{"id": pid, "qty": n}], "timestamp": iso(создан or принят),
           "confirmed_at": iso(принят, aware=True)}
    if доставлен:
        doc.update(delivered_at=iso(доставлен), stock_office=R)
    await db._db.orders.insert_one(doc)


async def доставить(номер):
    await db._db.orders.update_one({"order_id": номер}, {"$set": {
        "status": "delivered", "delivered_at": iso(now()), "stock_office": R}})


async def база():
    sr.base_drop()
    return (await sr._district_base(ДЕНЬ)).get(R) or {}


async def склад(pid="p1"):
    return float(((await база()).get("have_exact") or {}).get(pid) or 0)


async def начать(назад=30):
    st, _ = await sr.audit_start(R, ДЕНЬ, 1, "STAR")
    assert st == 200, st
    await db._db.stock_audits.update_one({"district": R, "day": ДЕНЬ},
                                         {"$set": {"started_at": (now() - timedelta(minutes=назад)).isoformat()}})


async def скан(*коды, назад=20):
    for c in коды:
        await sr.audit_scan(R, ДЕНЬ, c, 1, "STAR", "")
        await asyncio.sleep(0.01)
    await db._db.audit_scans.update_many({"district": R, "day": ДЕНЬ},
                                         {"$set": {"at": now() - timedelta(minutes=назад)}})


async def скан_в(c, назад):
    """Один скан — `назад` минут назад: позицию считают не разом."""
    await sr.audit_scan(R, ДЕНЬ, c, 1, "STAR", "")
    await db._db.audit_scans.update_many({"district": R, "day": ДЕНЬ, "code": c},
                                         {"$set": {"at": now() - timedelta(minutes=назад)}})


async def строка(pid="p1"):
    sh = await sr.audit_sheet(R, ДЕНЬ)
    r = next((x for x in sh.get("rows") or [] if x["id"] == pid), {})
    return (r.get("expected"), r.get("actual"), r.get("diff"))


async def завершить():
    st, rep = await sr.audit_finish(R, ДЕНЬ, 1, "STAR")
    assert st == 200, (st, rep)
    return (rep.get("audit") or {}).get("state")


async def в_снимке(pid="p1"):
    cnt = await db.get_stock_count(R, ДЕНЬ) or {}
    return (next((l.get("actual") for l in cnt.get("lines") or [] if l.get("id") == pid), None),
            cnt.get("fly", []))


async def main():
    t0 = now() - timedelta(days=5)

    print("── заказ в пути во время ревизии ──────────────────────────────")
    await мир("ambar_transit_a")
    await снимок(t0, {"p1": 3})
    for i in range(3): await код(f"c{i}", "p1", t0 - timedelta(hours=1))
    await заказ("A1", "p1", принят=now() - timedelta(minutes=40), создан=now() - timedelta(minutes=45))
    eq("склад: 3 — в пути ещё не списан", await склад(), 3.0)
    await начать()
    await скан("c0", "c1")                         # третья бутылка у водителя
    eq("лист: числится 2 (3 − в пути), лежит 2, разницы нет", await строка(), (2, 2, 0))
    eq("завершена без недостачи", await завершить(), "closed")
    eq("снимок 3: лежит 2 + в пути 1, заказ вписан", await в_снимке(), (3, ["A1"]))
    await доставить("A1")
    eq("довезли — склад 2 (было 1: списали второй раз)", await склад(), 2.0)

    print("── довезли после последнего скана ─────────────────────────────")
    await мир("ambar_transit_b")
    await снимок(t0, {"p1": 3})
    for i in range(3): await код(f"c{i}", "p1", t0 - timedelta(hours=1))
    await заказ("B1", "p1", принят=now() - timedelta(minutes=40), доставлен=now() - timedelta(minutes=5))
    await начать()
    await скан("c0", "c1")
    eq("лист: числится 2, лежит 2", await строка(), (2, 2, 0))
    eq("завершена", await завершить(), "closed")
    eq("снимок 3: лежит 2 + довезённый после снимка 1", (await в_снимке())[0], 3)
    eq("склад 2 (было 1)", await склад(), 2.0)

    print("── ждал принятия, когда позицию считали ───────────────────────")
    await мир("ambar_transit_c")
    await снимок(t0, {"p1": 3})
    for i in range(3): await код(f"c{i}", "p1", t0 - timedelta(hours=1))
    await заказ("C1", "p1", создан=now() - timedelta(minutes=40), принят=now() - timedelta(minutes=10),
                доставлен=now() - timedelta(minutes=5))
    await начать()
    await скан("c0", "c1", "c2")                   # все три на полке: заказ ещё не приняли
    eq("лист: числится 3, лежит 3 (было 2 — излишек)", await строка(), (3, 3, 0))
    eq("завершена", await завершить(), "closed")
    eq("снимок 3 — камера видела, склад вычтет сам; склад 2", ((await в_снимке())[0], await склад()), (3, 2.0))

    print("── продано сверх остатка после скана ──────────────────────────")
    await мир("ambar_transit_d")
    await снимок(t0, {"p1": 1})
    await код("c0", "p1", t0 - timedelta(hours=1))
    await начать()
    await скан("c0")
    for n, (a, b) in enumerate(((15, 12), (10, 8))):
        await заказ(f"D{n}", "p1", принят=now() - timedelta(minutes=a), доставлен=now() - timedelta(minutes=b))
    б = await база()
    eq("склад 0, сверх остатка 1", (float((б.get("have_exact") or {}).get("p1") or 0), (б.get("zero") or {}).get("p1")), (0.0, 1))
    eq("лист: числится 1, лежит 1 (было 2 — недостача 1)", await строка(), (1, 1, 0))

    print("── позицию не сканировали, заказ в пути ───────────────────────")
    await мир("ambar_transit_e")
    await снимок(t0, {"p1": 2, "p2": 1})
    for i in range(2): await код(f"c{i}", "p1", t0 - timedelta(hours=1))
    await код("d0", "p2", t0 - timedelta(hours=1))
    await заказ("E1", "p2", принят=now() - timedelta(minutes=40))
    await начать()
    await скан("c0", "c1")
    eq("лист p2: числится 0, разницы нет (было 1 — недостача)", await строка("p2"), (0, 0, 0))
    eq("завершена", await завершить(), "closed")
    eq("снимок p2 1 — в пути, заказ вписан", await в_снимке("p2"), (1, ["E1"]))
    await доставить("E1")
    б = await база()
    eq("довезли — p2 0, сверх остатка нет", (float((б.get("have_exact") or {}).get("p2") or 0), (б.get("zero") or {}).get("p2")), (0.0, None))

    print("── принят до прошлого пересчёта, в нём не вписан ──────────────")
    await мир("ambar_transit_f")
    await снимок(t0, {"p1": 2})
    for i in range(2): await код(f"c{i}", "p1", t0 - timedelta(hours=1))
    await заказ("F1", "p1", принят=t0 - timedelta(hours=1))
    await начать()
    await скан("c0", "c1")
    eq("лист: числится 2 — склад этот заказ не числит", await строка(), (2, 2, 0))
    await завершить()
    eq("снимок 3: лежит 2 + в пути 1, заказ вписан", await в_снимке(), (3, ["F1"]))
    await доставить("F1")
    eq("довезли — склад 2 (было бы 1: прошлый пересчёт её уже не видел)", await склад(), 2.0)

    print("── вписан в прошлый пересчёт ──────────────────────────────────")
    await мир("ambar_transit_g")
    await снимок(t0, {"p1": 3}, fly=["G1"])
    for i in range(3): await код(f"c{i}", "p1", t0 - timedelta(hours=1))
    await заказ("G1", "p1", принят=t0 - timedelta(hours=1))
    eq("склад 3 — с бутылкой в пути", await склад(), 3.0)
    await начать()
    await скан("c0", "c1")
    eq("лист: числится 2, разницы нет (было 1 — недостача)", await строка(), (2, 2, 0))
    await завершить()
    eq("снимок 3, заказ снова вписан", await в_снимке(), (3, ["G1"]))

    print("── уехал, пока позицию считали, — камера не посчитала ─────────")
    await мир("ambar_transit_h")
    await снимок(t0, {"p1": 3})
    for i in range(3): await код(f"c{i}", "p1", t0 - timedelta(hours=1))
    await начать(40)
    await скан_в("c0", 30)
    await заказ("H1", "p1", принят=now() - timedelta(minutes=25))
    await скан_в("c1", 20)
    eq("лист: числится 3, лежит 2, ушло пока считали — разницы нет", await строка(), (3, 2, 0))
    eq("завершена без недостачи", await завершить(), "closed")
    eq("снимок 3: лежит 2 + в пути 1", await в_снимке(), (3, ["H1"]))
    await доставить("H1")
    eq("довезли — склад 2", await склад(), 2.0)

    print("── уехал, пока считали, — камера успела посчитать ─────────────")
    await мир("ambar_transit_i")
    await снимок(t0, {"p1": 3})
    for i in range(3): await код(f"c{i}", "p1", t0 - timedelta(hours=1))
    await начать(40)
    await скан_в("c0", 30)
    await скан_в("c2", 28)                       # эту и увезли — после скана
    await заказ("I1", "p1", принят=now() - timedelta(minutes=25))
    await скан_в("c1", 20)
    eq("лист: числится 3, лежит 3", await строка(), (3, 3, 0))
    eq("завершена", await завершить(), "closed")
    eq("снимок 3 — камера её уже посчитала, второй раз не прибавляем", await в_снимке(), (3, ["I1"]))
    await доставить("I1")
    eq("довезли — склад 2", await склад(), 2.0)

    print("── уехал, пока считали, довезли после снимка ──────────────────")
    await мир("ambar_transit_j")
    await снимок(t0, {"p1": 3})
    for i in range(3): await код(f"c{i}", "p1", t0 - timedelta(hours=1))
    await начать(40)
    await скан_в("c0", 30)
    await заказ("J1", "p1", принят=now() - timedelta(minutes=25), доставлен=now() - timedelta(minutes=10))
    await скан_в("c1", 20)
    eq("лист: числится 3, лежит 2, разницы нет", await строка(), (3, 2, 0))
    eq("завершена", await завершить(), "closed")
    eq("снимок 3, склад 2 (было 2 и 1)", ((await в_снимке())[0], await склад()), (3, 2.0))

    print("── заказ водителя другого района и тестовый ───────────────────")
    S = sorted(sr.OFFICE_IDS)[1]
    import config_staff
    было = config_staff.stock_office, config_staff.sync
    async def _sync(*a, **k): return None
    config_staff.sync = _sync
    config_staff.stock_office = lambda d, o: S if d == "водитель-соседа" else str(o or "")
    try:
        await мир("ambar_transit_m")
        await снимок(t0, {"p1": 3})
        for i in range(3): await код(f"c{i}", "p1", t0 - timedelta(hours=1))
        await заказ("M1", "p1", принят=now() - timedelta(minutes=40))
        await db._db.orders.update_one({"order_id": "M1"}, {"$set": {"driver": "водитель-соседа"}})
        await заказ("M2", "p1", принят=now() - timedelta(minutes=40))
        await db._db.orders.update_one({"order_id": "M2"}, {"$set": {"test": True}})
        await начать()
        await скан("c0", "c1", "c2")
        eq("лист: числится 3, лежит 3 — обе бутылки не с этой полки", await строка(), (3, 3, 0))
        await завершить()
        eq("снимок 3, вписанных нет", await в_снимке(), (3, []))
    finally:
        config_staff.stock_office, config_staff.sync = было

    print(("\nПРОВАЛЫ: " + ", ".join(FAIL)) if FAIL else "\nвсё сошлось")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
