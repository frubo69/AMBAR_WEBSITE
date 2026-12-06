"""Списания, ждущие решения, — без выдуманной недостачи в ревизии и без
двойного списания (владелец, 6 дек 2026: «да, чини бой» — после глубокой
проверки логики ревизии на B3).

Бой, брак, потерю водитель заявляет сразу, а со склада бутылка уходит, только
когда владелец согласует. Пока списание ждёт решения, склад считает бутылку
на полке, а камера ревизии её не видит.

  • разбили до того, как камера дошла до позиции (или пока её считали), —
    недостачи нет: ушло, пока считали; снимок держит бутылку (wo_wait),
    согласовали — склад вычитает её один раз, отклонили — бутылка числится
    и выходит недостачей в следующей ревизии;
  • то же сканом кода; камера видела код до списания — снимок с ней,
    согласование её снимает;
  • разбили после последнего скана позиции — камера её посчитала, как было;
  • позицию не сканировали — «числится» без бутылки, снимок её держит;
  • списание раньше прошлого пересчёта — тот пересчёт бутылку уже не видел,
    склад её не числит: не трогаем;
  • отмена после «На месте»: бутылка ушла с полки, когда заказ приняли, а
    запись — моментом отмены; недостачи нет, «не вернулась» — склад минус
    один раз; заказ вернули в доставку и довезли — тоже один раз;
  • списание ждёт решения и через следующий пересчёт — снова без недостачи.

mongomock + настоящий stock_routes.

    python3 tools/test_audit_wo_wait.py
"""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.WARNING)
from datetime import date, datetime, timezone, timedelta           # noqa: E402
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
ДЕНЬ2 = (date.fromisoformat(ДЕНЬ) + timedelta(days=1)).isoformat()   # следующая ревизия


def now():
    return datetime.now(U)


def мин(n):
    return now() - timedelta(minutes=n)


def iso(t, aware=False):
    t = t.astimezone(U)
    return t.isoformat() if aware else t.replace(tzinfo=None).isoformat()


async def мир(имя):
    db._db = AsyncMongoMockClient()[имя]
    sr.base_drop()


async def снимок(at, строки: dict):
    await db._db.stock_counts.insert_one({
        "district": R, "day": at.date().isoformat(), "counted_at": at.isoformat(),
        "lines": [{"id": pid, "actual": n} for pid, n in строки.items()]})


async def код(c, pid, at):
    await db._db.qr_codes.insert_one({
        "_id": c, "status": "active", "product_id": pid, "district": R, "origin": R,
        "qty": 1, "label": c, "at": at, "src": "intake"})


async def полка(pid="p1", n=3, t0=None):
    for i in range(n):
        await код(f"c{i}" if pid == "p1" else f"{pid}-{i}", pid, t0 - timedelta(hours=1))


async def списание(pid, at, q=1, code="", order=""):
    """Как заводит водитель (или отмена после «На месте»): ждёт решения."""
    doc = {"at": at, "day": ДЕНЬ, "item": pid, "name": pid, "qty": q,
           "kind": "отмена" if order else "бой", "district": R, "by": "водитель"}
    if code:
        doc["code"] = code
    if order:
        doc.update(src="cancel", order_id=order)
    return await db.writeoff_add(doc)


async def решить(wid, ok):
    """Решение владельца — как в STAR и в боте: запись, затем доводка снимка."""
    doc = await db.writeoff_decide(wid, ok, 1, "STAR")
    assert doc, wid
    if ok:
        f = getattr(sr, "writeoff_snapshot", None)
        if f is not None:
            await f(doc)
        else:                                      # код до правки
            await sr.snapshot_late(str(doc.get("district") or ""), str(doc.get("item") or ""),
                                   doc.get("at"), doc.get("qty"), str(doc.get("code") or ""), "тест")
    sr.base_drop()


async def заказ(номер, pid, принят, статус="approved", n=1):
    await db._db.orders.insert_one({
        "order_id": номер, "status": статус, "office_id": R,
        "items": [{"id": pid, "qty": n}], "timestamp": iso(принят),
        "confirmed_at": iso(принят, aware=True), "driver_arrived_at": iso(принят)})


async def вернуть_в_доставку(номер):
    """operator_routes.handle_undeliver: заказ снова едет, вопрос по отмене снят."""
    await db._db.orders.update_one({"order_id": номер}, {"$set": {"status": "approved"}})
    await db.writeoff_cancel_drop(номер)


async def доставить(номер):
    await db._db.orders.update_one({"order_id": номер}, {"$set": {
        "status": "delivered", "delivered_at": iso(now()), "stock_office": R}})


async def склад(pid="p1"):
    sr.base_drop()
    b = (await sr._district_base(ДЕНЬ)).get(R) or {}
    return float((b.get("have_exact") or {}).get(pid) or 0)


async def начать(назад=30, день=ДЕНЬ):
    st, _ = await sr.audit_start(R, день, 1, "STAR")
    assert st == 200, st
    await db._db.stock_audits.update_one({"district": R, "day": день},
                                         {"$set": {"started_at": мин(назад).isoformat()}})


async def скан(*коды, назад=20, день=ДЕНЬ):
    for c in коды:
        await sr.audit_scan(R, день, c, 1, "STAR", "")
        await asyncio.sleep(0.01)
    await db._db.audit_scans.update_many({"district": R, "day": день}, {"$set": {"at": мин(назад)}})


async def скан_в(c, назад, день=ДЕНЬ):
    """Один скан — `назад` минут назад: позицию считают не разом."""
    await sr.audit_scan(R, день, c, 1, "STAR", "")
    await db._db.audit_scans.update_many({"district": R, "day": день, "code": c},
                                         {"$set": {"at": мин(назад)}})


async def строка(pid="p1", день=ДЕНЬ):
    sh = await sr.audit_sheet(R, день)
    r = next((x for x in sh.get("rows") or [] if x["id"] == pid), {})
    return (r.get("expected"), r.get("actual"), r.get("diff"))


async def завершить(день=ДЕНЬ):
    st, rep = await sr.audit_finish(R, день, 1, "STAR")
    assert st == 200, (st, rep)
    return (rep.get("audit") or {}).get("state")


async def в_снимке(pid="p1", день=ДЕНЬ):
    cnt = await db.get_stock_count(R, день) or {}
    return (next((l.get("actual") for l in cnt.get("lines") or [] if l.get("id") == pid), None),
            cnt.get("fly", []))


async def main():
    t0 = now() - timedelta(days=5)

    print("── бой без кода до скана, согласовали ─────────────────────────")
    await мир("ambar_wo_a")
    await снимок(t0, {"p1": 3}); await полка(t0=t0)
    w = await списание("p1", мин(40))
    eq("склад 3 — бой ждёт решения", await склад(), 3.0)
    await начать()
    await скан("c0", "c1")
    eq("лист: числится 3, лежит 2, разницы нет (было 1 — недостача)", await строка(), (3, 2, 0))
    eq("завершена без недостачи", await завершить(), "closed")
    eq("снимок 3: лежит 2 + разбитая, ждущая решения", (await в_снимке())[0], 3)
    await решить(w, True)
    eq("согласовали — склад 2", await склад(), 2.0)

    print("── бой отклонили — недостача в следующей ревизии ──────────────")
    await мир("ambar_wo_b")
    await снимок(t0, {"p1": 3}); await полка(t0=t0)
    w = await списание("p1", мин(40))
    await начать()
    await скан("c0", "c1")
    await завершить()
    await решить(w, False)
    eq("отклонили — склад 3: бутылка числится на полке", await склад(), 3.0)
    await начать(10, ДЕНЬ2)
    await скан("c0", "c1", назад=5, день=ДЕНЬ2)
    eq("следующая ревизия: числится 3, лежит 2 — недостача 1", await строка(день=ДЕНЬ2), (3, 2, 1))

    print("── бой сканом кода до скана ───────────────────────────────────")
    await мир("ambar_wo_c")
    await снимок(t0, {"p1": 3}); await полка(t0=t0)
    w = await списание("p1", мин(40), code="c2")
    await начать()
    await скан("c0", "c1")
    eq("лист: числится 3, лежит 2, разницы нет", await строка(), (3, 2, 0))
    eq("завершена без недостачи", await завершить(), "closed")
    await решить(w, True)
    eq("согласовали — склад 2, код списан", (await склад(), (await db.qr_get("c2") or {}).get("status")),
       (2.0, "written"))

    print("── камера видела код, потом разбили ───────────────────────────")
    await мир("ambar_wo_d")
    await снимок(t0, {"p1": 3}); await полка(t0=t0)
    await начать(40)
    await скан_в("c2", 30)
    await скан_в("c0", 28)
    w = await списание("p1", мин(25), code="c2")
    await скан_в("c1", 20)
    eq("лист: числится 3, лежит 3", await строка(), (3, 3, 0))
    eq("завершена", await завершить(), "closed")
    eq("снимок 3 — камера её посчитала", (await в_снимке())[0], 3)
    await решить(w, True)
    eq("согласовали — склад 2", await склад(), 2.0)

    print("── разбили после последнего скана позиции ─────────────────────")
    await мир("ambar_wo_j")
    await снимок(t0, {"p1": 3, "p2": 1}); await полка(t0=t0); await полка("p2", 1, t0)
    await начать(40)
    for c, n in (("c0", 30), ("c1", 29), ("c2", 28)):
        await скан_в(c, n)
    w = await списание("p1", мин(20))
    await скан_в("p2-0", 10)
    eq("лист: числится 3, лежит 3", await строка(), (3, 3, 0))
    eq("завершена", await завершить(), "closed")
    eq("снимок 3", (await в_снимке())[0], 3)
    await решить(w, True)
    eq("согласовали — склад 2", await склад(), 2.0)

    print("── позицию не сканировали ─────────────────────────────────────")
    await мир("ambar_wo_e")
    await снимок(t0, {"p1": 2, "p2": 1}); await полка(n=2, t0=t0); await полка("p2", 1, t0)
    w = await списание("p2", мин(40))
    await начать()
    await скан("c0", "c1")
    eq("лист p2: числится 0, разницы нет (было 1 — недостача)", await строка("p2"), (0, 0, 0))
    eq("завершена без недостачи", await завершить(), "closed")
    eq("снимок p2 1 — разбитая ждёт решения", (await в_снимке("p2"))[0], 1)
    await решить(w, True)
    eq("согласовали — p2 0", await склад("p2"), 0.0)

    print("── под камерой лишняя бутылка той же позиции ──────────────────")
    await мир("ambar_wo_k")
    await снимок(t0, {"p1": 2}); await полка(t0=t0)        # c2 склад не числит
    w = await списание("p1", мин(40))
    await начать()
    await скан("c0", "c1", "c2")
    eq("лист: числится 2, лежит 3 — излишек, зачёта нет", await строка(), (2, 3, -1))
    await завершить()
    eq("снимок 3 — как увидела камера", (await в_снимке())[0], 3)
    await решить(w, True)
    eq("согласовали — склад 3: снимок разбитую не вписывал, отдавать нечего", await склад(), 3.0)

    print("── списание старше прошлого пересчёта ─────────────────────────")
    await мир("ambar_wo_f")
    await снимок(t0, {"p1": 2}); await полка(n=2, t0=t0)
    await списание("p1", t0 - timedelta(hours=1))
    await начать()
    await скан("c0")
    eq("лист: числится 2, лежит 1 — недостача 1, списание не в счёт", await строка(), (2, 1, 1))

    print("── отмена после «На месте», вернули в доставку и довезли ─────")
    await мир("ambar_wo_g")
    await снимок(t0, {"p1": 3}); await полка(t0=t0)
    await заказ("G1", "p1", принят=мин(50), статус="cancelled")
    await списание("p1", мин(10), order="G1")
    await начать()
    await скан("c0", "c1")
    eq("лист: числится 3, лежит 2, разницы нет (было 1 — недостача)", await строка(), (3, 2, 0))
    eq("завершена без недостачи", await завершить(), "closed")
    eq("снимок 3, заказ вписан", await в_снимке(), (3, ["G1"]))
    await вернуть_в_доставку("G1")
    await доставить("G1")
    eq("довезли — склад 2 (было 1: списали второй раз)", await склад(), 2.0)

    print("── отмена после «На месте», «не вернулась» ────────────────────")
    await мир("ambar_wo_h")
    await снимок(t0, {"p1": 3}); await полка(t0=t0)
    await заказ("H1", "p1", принят=мин(50), статус="cancelled")
    w = await списание("p1", мин(10), order="H1")
    await начать()
    await скан("c0", "c1")
    eq("завершена без недостачи", await завершить(), "closed")
    await решить(w, True)
    eq("«не вернулась» — склад 2 (было 1)", await склад(), 2.0)

    print("── ждёт решения и через следующий пересчёт ────────────────────")
    await мир("ambar_wo_i")
    await снимок(t0, {"p1": 3}); await полка(t0=t0)
    w = await списание("p1", мин(40))
    await начать()
    await скан("c0", "c1")
    await завершить()
    await начать(10, ДЕНЬ2)
    await скан("c0", "c1", назад=5, день=ДЕНЬ2)
    eq("следующая ревизия: числится 3, лежит 2, разницы нет", await строка(день=ДЕНЬ2), (3, 2, 0))
    eq("завершена без недостачи", await завершить(ДЕНЬ2), "closed")
    await решить(w, True)
    eq("согласовали — склад 2", await склад(), 2.0)

    print(("\nПРОВАЛЫ: " + ", ".join(FAIL)) if FAIL else "\nвсё сошлось")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
