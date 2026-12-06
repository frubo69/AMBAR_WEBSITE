"""Излишек ревизии и откат её решений — без двойного счёта (6 дек 2026,
глубокая проверка логики ревизии после B3: «проверь … глубочайшую проверку
логики»).

  • «Внести на район» датирует переезд секундой раньше СНИМКА ревизии (снимок —
    момент последнего скана), а не нажатия «Завершить»: последний скан за
    10 минут до завершения — у района бутылка одна, не две, у отдавшего минус;
  • «Возобновить» возвращает переезд, который внесла эта ревизия, и только его:
    бутылку после этого перевезли дальше — тот переезд не трогаем;
  • два «Возобновить» разом — второй ждёт первого и получает «не завершена»;
    прежний, не ревизионный переезд бутылки цел;
  • «Новая ревизия» оставляет наклейки на ревизии в счёте, как «Возобновить»:
    числится столько же; освобождённая наклейка снова шла приходом, и новая
    ревизия записывала в снимок лишнюю бутылку «без кода» — камера её не
    видит, и ни одна следующая ревизия её не поймала бы.

mongomock + настоящий stock_routes.

    python3 tools/test_audit_undo_exact.py
"""
import asyncio, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.WARNING)
from datetime import datetime, timezone, timedelta                 # noqa: E402
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402
import db, stock_routes as sr                                      # noqa: E402

U = timezone.utc
FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

R, S, Z = sorted(sr.OFFICE_IDS)[:3]      # район ревизии, сосед-отправитель, третий
ДЕНЬ = sr._biz_day()
ПОЗ = "p1"


async def _tell(*a, **k): return 1
sr._writeoff_comp_tell = _tell


def unwrap(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def call(handler, body):
    req = make_mocked_request("POST", "/x")
    req["owner_id"] = 1
    req._read_bytes = json.dumps(body).encode()
    r = await unwrap(handler)(req)
    return r.status, json.loads(r.text)


def now():
    return datetime.now(U)


async def мир(имя):
    db._db = AsyncMongoMockClient()[имя]
    sr.base_drop()


async def снимок(o, at, n):
    await db._db.stock_counts.insert_one({
        "district": o, "day": at.date().isoformat(), "counted_at": at.isoformat(),
        "lines": [{"id": ПОЗ, "actual": n}]})


async def код(c, o, at, src="intake"):
    await db._db.qr_codes.insert_one({
        "_id": c, "status": "active", "product_id": ПОЗ, "district": o, "origin": o,
        "qty": 1, "label": c, "at": at, "src": src})


async def склад(o):
    sr.base_drop()
    have = ((await sr._district_base(ДЕНЬ)).get(o) or {}).get("have_exact") or {}
    return float(have.get(ПОЗ) or 0)


async def где(c):
    return ((await db.qr_get(c)) or {}).get("district")


async def начать():
    st, _ = await sr.audit_start(R, ДЕНЬ, 1, "STAR")
    assert st == 200, st
    await db._db.stock_audits.update_one({"district": R, "day": ДЕНЬ},
                                         {"$set": {"started_at": (now() - timedelta(minutes=30)).isoformat()}})


async def скан(*коды, назад=10):
    """Сканы камерой; потом время сканов — `назад` минут назад: завершают
    позже, чем отсканирована последняя бутылка."""
    for c in коды:
        await sr.audit_scan(R, ДЕНЬ, c, 1, "STAR", "")
        await asyncio.sleep(0.01)
    if назад:
        await db._db.audit_scans.update_many({"district": R, "day": ДЕНЬ},
                                             {"$set": {"at": now() - timedelta(minutes=назад)}})


async def завершить():
    st, rep = await sr.audit_finish(R, ДЕНЬ, 1, "STAR")
    assert st == 200, (st, rep)
    return rep


async def внести():
    st, r = await call(sr.handle_audit_over, {"district": R, "day": ДЕНЬ, "as": "STAR"})
    assert st == 200, (st, r)
    return r


async def возобновить():
    return await call(sr.handle_audit_reopen, {"district": R, "day": ДЕНЬ, "as": "STAR"})


async def main():
    t0 = now() - timedelta(days=5)

    print("── излишек: переезд раньше снимка, не нажатия ─────────────────")
    await мир("ambar_undo_exact_a")
    await снимок(R, t0, 0)
    await снимок(S, t0, 1)
    await код("F1", S, t0 - timedelta(hours=1))
    eq("до ревизии: у района 0, у соседа 1", (await склад(R), await склад(S)), (0.0, 1.0))
    await начать()
    await скан("F1")
    rep = await завершить()
    a = rep.get("audit") or {}
    eq("завершена: излишек 1, ждёт решения", (a.get("state"), (a.get("over") or {}).get("qty")), ("pending", 1))
    cnt = await db.get_stock_count(R, ДЕНЬ) or {}
    edge = sr._dt_of(cnt.get("counted_at"))
    eq("снимок — момент последнего скана, за 10 минут до завершения",
       bool(edge) and 9 * 60 <= (now() - edge).total_seconds() <= 11 * 60, True)
    await внести()
    tr = await db._db.stock_transfers.find_one({"code": "F1"})
    eq("переезд записан раньше снимка", bool(tr) and sr._dt_of(tr.get("at")) < edge, True)
    eq("у района 1 (было 2: снимок + переезд после него), у соседа 0",
       (await склад(R), await склад(S)), (1.0, 0.0))

    print("── «Возобновить» возвращает переезд ревизии ───────────────────")
    st, r = await возобновить()
    eq("возобновлена, переездов возвращено 1", (st, (r.get("undone") or {}).get("moves")), (200, 1))
    eq("бутылка снова у соседа, переезда в книге нет",
       (await где("F1"), await db._db.stock_transfers.count_documents({})), (S, 0))
    eq("склад как до ревизии", (await склад(R), await склад(S)), (0.0, 1.0))

    print("── бутылку перевезли дальше — тот переезд не трогаем ──────────")
    await завершить()
    await внести()
    eq("снова внесена", await где("F1"), R)
    t_now = now().isoformat()
    tid = await db.add_stock_transfer({"day": ДЕНЬ, "from": R, "to": Z, "product_id": ПОЗ, "qty": 1.0,
                                       "src": "qr", "code": "F1", "by": 1, "by_kind": "owner", "at": t_now})
    assert await db.qr_move("F1", R, Z, tid, 1, t_now)
    st, r = await возобновить()
    eq("возобновлена, переездов возвращено 0", (st, (r.get("undone") or {}).get("moves")), (200, 0))
    eq("бутылка там, куда её перевезли потом; тот переезд в книге",
       (await где("F1"), bool(await db.get_stock_transfer(tid))), (Z, True))
    eq("склад: у района 0, у соседа 0, у третьего 1",
       (await склад(R), await склад(S), await склад(Z)), (0.0, 0.0, 1.0))

    print("── два «Возобновить» разом ────────────────────────────────────")
    await мир("ambar_undo_exact_d")
    await снимок(R, t0, 0)
    await код("F1", Z, t0 - timedelta(hours=3))
    t_old = (t0 - timedelta(hours=2)).isoformat()
    t_prev = await db.add_stock_transfer({"day": (t0 - timedelta(hours=2)).date().isoformat(), "from": Z, "to": S,
                                          "product_id": ПОЗ, "qty": 1.0, "src": "qr", "code": "F1", "by": 1,
                                          "by_kind": "owner", "at": t_old})
    assert await db.qr_move("F1", Z, S, t_prev, 1, t_old)
    await снимок(S, t0, 1)
    await начать()
    await скан("F1")
    await завершить()
    await внести()
    eq("внесена на район", await где("F1"), R)
    orig = db.audit_get
    async def медленно(*a, **k):
        r = await orig(*a, **k)
        await asyncio.sleep(0.02)                    # как настоящая база: ответ не мгновенный
        return r
    db.audit_get = медленно
    try:
        (s1, r1), (s2, r2) = await asyncio.gather(возобновить(), возобновить())
    finally:
        db.audit_get = orig
    eq("одно возобновление прошло, второе — «не завершена»",
       sorted([(s1, r1.get("error")), (s2, r2.get("error"))], key=lambda x: x[0]), [(200, None), (409, "not_finished")])
    eq("бутылка у соседа, прежний переезд цел",
       (await где("F1"), bool(await db.get_stock_transfer(t_prev))), (S, True))
    a = await db.audit_get(R, ДЕНЬ)
    eq("возобновлений 1", a.get("reopens"), 1)

    print("── новая ревизия после завершённой: наклейка прежней — не приход ──")
    await мир("ambar_undo_exact_e")
    await снимок(R, t0, 3)                         # три бутылки, у двух коды, третья без
    await код("c0", R, t0 - timedelta(hours=1))
    await код("c1", R, t0 - timedelta(hours=1))
    eq("числится 3", await склад(R), 3.0)
    await начать()
    await код("N1", R, now(), src="new")           # наклейку доклеили по ходу ревизии
    await скан("c0", "c1", "N1", назад=0)
    eq("наклейка на ревизии — не приход", ("found" in (await db.qr_get("N1")), await склад(R)), (True, 3.0))
    sh = await sr.audit_sheet(R, ДЕНЬ)
    eq("лист: недостачи нет", ((sh.get("totals") or {}).get("short_qty"), (sh.get("totals") or {}).get("over_qty")), (0, 0))
    await завершить()
    # Новая ревизия — новая запись на своём ключе (с 7 дек 2026): прежняя с её
    # пересчётом остаётся, наклейка в нём уже посчитана и приходом не идёт.
    st, r = await call(sr.handle_audit_restart, {"district": R, "day": ДЕНЬ, "as": "STAR"})
    НОВАЯ = r.get("day")
    eq("начата новая, на своём ключе", (st, (r.get("audit") or {}).get("state"), НОВАЯ != ДЕНЬ and str(НОВАЯ).startswith(ДЕНЬ)),
       (200, "running", True))
    eq("метка наклейки цела, числится 3 (не 4 — наклейка не приход)",
       ("found" in (await db.qr_get("N1")), await склад(R)), (True, 3.0))
    for c in ("c0", "c1", "N1"):
        await sr.audit_scan(R, НОВАЯ, c, 1, "STAR", "")
        await asyncio.sleep(0.01)
    sh = await sr.audit_sheet(R, НОВАЯ)
    т = sh.get("totals") or {}
    eq("новая ревизия с теми же тремя бутылками: числится 3, без кода 0, недостачи нет",
       (т.get("expected"), т.get("noqr"), т.get("short_qty"), т.get("over_qty")), (3, 0, 0, 0))
    st, rep = await sr.audit_finish(R, НОВАЯ, 1, "STAR")
    eq("завершена и закрыта сама: расхождений нет", (st, (rep.get("audit") or {}).get("state")), (200, "closed"))
    eq("после неё на складе 3", await склад(R), 3.0)

    print(("\nПРОВАЛЫ: " + ", ".join(FAIL)) if FAIL else "\nвсё сошлось")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
