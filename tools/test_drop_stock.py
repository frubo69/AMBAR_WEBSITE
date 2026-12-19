"""«Удалить товар» снимает бутылку со склада, «Внести товар» ставит её на склад.

Владелец, 20 дек 2026: «а сейчас почему удалить qr код бутылки не списывает
бутылку со склада???!!!» и следом «а внести товар добавлял на склад, все как и
должно быть». До этого удаление меняло только статус кода, а остаток держал
бутылку до ревизии.

Настоящие ручки STAR (aiohttp, qr_routes), приёмка (supply_routes), ревизия и
расчёт склада (stock_routes) на базе в памяти; время — своё, по минуте на шаг.

  А. Удалил — минус, внёс — плюс: то же название, другое, другой район, пиво
     полкоробки, приёмка, переезд, обе отмены, ноль на полке, склад на
     прошедший момент, район без пересчёта.
  Б. Бутылки на складе не числилось (последняя ревизия её не видела, списана) —
     остаток прежний, и ответ это говорит.
  В. Удаление, возврат и отмены до, во время и после ревизии, возобновление.
  Г. Списание на решении: бутылка уходит один раз.
  Д. Приёмка занимает удалённый код и отпускает его.
  Е. Лента движений: начало + события = конец; сообщение владельцу.
  И. Экран «Удалить товар» (функции страницы в node): что снялось со склада,
     «на складе не числилась», возврат крестиком.
  Ж. Случайная жизнь районов против настоящей полки: склад, ревизии и ленты
     сходятся после каждого шага (сколько историй — DROP_SEEDS, 240).
  З. Чуткость: каждую порчу правила ловит провал пункта.

    python3 tools/test_drop_stock.py            (--без-порч — только сценарии)
"""
import asyncio, json, os, random, subprocess, sys, tempfile
from datetime import datetime as _Дата, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
if os.environ.get("DROP_PATCH"):                       # прогон испорченной копии (З)
    sys.path.insert(0, os.environ["DROP_PATCH"])
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ["AMBAR_OWNER_IDS"] = "1"
import logging; logging.disable(logging.CRITICAL)                # noqa: E402
from types import SimpleNamespace                                # noqa: E402
from aiohttp import web                                          # noqa: E402
from aiohttp.test_utils import TestClient, TestServer, make_mocked_request   # noqa: E402
from mongomock_motor import AsyncMongoMockClient                 # noqa: E402
import db, owner_auth, owner_routes                              # noqa: E402
import qr_routes as QR, stock_routes as SR, supply_routes as SUP # noqa: E402

U = timezone.utc
ЧАСЫ = [_Дата(2026, 12, 1, 6, 5, tzinfo=U)]
ДЕНЬ = ["2026-12-01"]


class _Вид(type):
    def __instancecheck__(cls, x): return isinstance(x, _Дата)


class Часы(_Дата, metaclass=_Вид):
    """Свои часы: каждый шаг сценария — минутой позже."""
    @classmethod
    def now(cls, tz=None):
        return ЧАСЫ[0].astimezone(tz) if tz else ЧАСЫ[0].replace(tzinfo=None)


for _m in (db, SR, QR, SUP):
    _m.datetime = Часы
SR._biz_day = lambda *a, **k: ДЕНЬ[0]
owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
УШЛО = []


async def _тихо(*a, **k): return None
async def _письмо(kind, text, *a, **k): УШЛО.append((kind, text))
SR.backdate = SimpleNamespace(notify=_тихо)
SR._writeoff_comp_tell = _тихо
SUP._notify_done = _тихо
owner_routes.notify_owners_force = _письмо
owner_routes.notify_owners = _тихо

FAIL, ПУНКТОВ, ТИХО = [], [0], [False]
B1, B2, B3, B4, B5 = "jvc", "bbay", "silicon", "alguses", "tecom"
ВИНО, ВИСКИ, ВОДКА, ПИВО = "p105", "p13", "p1", "p31"
КОД = {B1: "B1", B2: "B2", B3: "B3", B4: "B4", B5: "B5"}


def eq(имя, дали, ждём):
    ПУНКТОВ[0] += 1
    ок = дали == ждём
    if not ок:
        FAIL.append(имя)
    if not ТИХО[0]:
        print(("  ok  " if ок else "  FAIL") + f" {имя}" + ("" if ок else f": {дали!r} ≠ {ждём!r}"), flush=True)
    return ок


def шапка(s):
    if not ТИХО[0]:
        print(s, flush=True)


def шаг(минут=1):
    ЧАСЫ[0] += timedelta(minutes=минут)


def ч(v):
    v = float(v or 0)
    return int(v) if v == int(v) else v


def основа(**k):
    """Расчёт склада всех районов сейчас (until — на момент); у кода до 20 дек 2026 флага norms нет."""
    if "norms" in SR._base_calc.__code__.co_varnames:
        k["norms"] = False
    return SR._base_calc(ДЕНЬ[0], **k)


class Мир:
    """Чистая база, настоящие ручки и действия людей."""
    _n = 0

    async def __aenter__(self):
        Мир._n += 1
        db._db = AsyncMongoMockClient()[f"drop_{os.getpid()}_{Мир._n}"]
        ЧАСЫ[0] = _Дата(2026, 12, 1, 6, 5, tzinfo=U); ДЕНЬ[0] = "2026-12-01"
        SR.base_drop(); SR._BASE_AT.clear(); QR._DROPS.clear(); УШЛО.clear()
        app = web.Application(); QR.setup(app)
        self.cl = TestClient(TestServer(app)); await self.cl.start_server()
        self.сид = 0
        return self

    async def __aexit__(self, *a):
        for st in QR._DROPS.values():
            if st.get("task"): st["task"].cancel()
        await self.cl.close()

    async def _post(self, path, body):
        шаг()
        r = await self.cl.post(path, json=body, headers={"Authorization": "tma 1"})
        return r.status, await r.json()

    # ── люди
    async def внести(self, code, pid, oid, mode="new"):
        return (await self._post("/api/owner/qr/scan", {"code": code, "product_id": pid, "district": oid,
                                                        "mode": mode, "as": "Старший"}))[1]
    async def удалить(self, code):
        st, r = await self._post("/api/owner/qr/drop", {"code": code, "as": "Старший"})
        return {**r, "http": st}
    async def вернуть(self, code): return (await self._post("/api/owner/qr/drop/undo", {"code": code}))[1]
    async def отменить(self, code): return (await self._post("/api/owner/qr/undo", {"code": code}))[1]

    async def лист(self, oid, строки, день="2026-11-30", at=None):
        """Пересчёт листом: количества без кодов."""
        at = at or _Дата(2026, 12, 1, 5, 0, tzinfo=U)
        await db.save_stock_count(oid, день, {
            "district": oid, "day": день, "counted_at": at.isoformat(), "first_time": False, "counted_by": 0,
            "lines": [{"id": p, "name": p, "price": 100, "unit": SR._unit(SR._catalog()[p]), "actual": q,
                       "counted": True} for p, q in строки.items()]})
        SR.base_drop()

    async def приёмка(self, oid, pid):
        self.сид += 1
        sid = f"S{self.сид}"
        await db._db.supplies.insert_one({
            "_id": sid, "status": "open", "at": ЧАСЫ[0], "day": ДЕНЬ[0],
            "items": [{"id": pid, "name": SR._catalog()[pid]["name"], "qty": 50, "by_district": {oid: 50},
                       "got": {oid: 0}}],
            "tasks": {oid: {"driver": "Водитель", "driver_id": 201, "claimed_at": ЧАСЫ[0], "started_at": None,
                            "noscan_at": None, "done_at": None, "cancelled_at": None, "erev": 0, "scanned": 0,
                            "qty": 50, "positions": 1}}})
        return sid

    async def принять(self, sid, oid, pid, code):
        шаг(); return await SUP.task_scan(sid, oid, pid, code, "Водитель", 201)
    async def из_приёмки(self, sid, oid, code):
        шаг(); return await SUP.task_undo(sid, oid, code, "Водитель")
    async def везти(self, code, oid):
        шаг(); return (await SR.move_by_code(code, oid, 1, "Старший"))["verdict"]
    async def везти_назад(self, code):
        шаг(); return (await SR.move_undo_by_code(code))[0]

    async def продать(self, oid, pid, n=1):
        шаг()
        at = ЧАСЫ[0].astimezone(U).replace(tzinfo=None).isoformat()
        пиво = SR._unit(SR._catalog()[pid]) > 1
        await db._db.orders.insert_one({
            "order_id": f"O{ЧАСЫ[0].timestamp():.0f}", "status": "delivered", "office_id": oid, "stock_office": oid,
            "driver": "Водитель", "timestamp": at, "accepted_at": at, "delivered_at": at,
            "items": [{"id": pid, "qty": n, "price": 100, **({"pcs": 12} if пиво else {})}]})
        SR.base_drop()

    async def списать(self, code):
        """Водитель списал бутылку сканом — ждёт решения старшего."""
        шаг()
        d = await db.qr_get(code)
        wid = await db.writeoff_add({
            "at": ЧАСЫ[0], "day": ДЕНЬ[0], "item": d["product_id"], "thumb": "", "name": d["product_id"],
            "qty": SR.code_units(d, SR._catalog()[d["product_id"]]), "kind": "бой", "note": "",
            "district": d["district"], "by": "Водитель", "by_id": 201, "code": code, "label": ""}, b"")
        SR.base_drop()
        return wid

    async def решить(self, wid, ok=True):
        шаг()
        doc = await db.writeoff_decide(wid, ok, 1, "Старший")
        if doc and ok:
            await SR.writeoff_snapshot(doc)
        SR.base_drop()

    # ── ревизия
    async def начать(self, oid):
        шаг()
        ключ = await SR.audit_now(oid)
        a = await db.audit_get(oid, ключ) or {}
        if a.get("finished_at"):
            st, r = await SR.audit_restart(oid, ключ, 1, "Старший")
            return r["day"]
        st, r = await SR.audit_start(oid, ключ, 1, "Старший")
        assert st == 200, r
        return ключ
    async def скан(self, oid, ключ, code):
        шаг(); return (await SR.audit_scan(oid, ключ, code, 1, "Старший"))["verdict"]
    async def завершить(self, oid, ключ):
        шаг(); st, r = await SR.audit_finish(oid, ключ, 1, "Старший")
        assert st == 200, r
        return await db.audit_get(oid, ключ)
    async def возобновить(self, oid, ключ):
        шаг(); st, r = await SR.audit_reopen(oid, ключ, "Старший")
        assert st == 200, r
    async def ревизия(self, oid, коды):
        """Ревизия целиком: камера видит эти коды."""
        ключ = await self.начать(oid)
        for c in коды:
            await self.скан(oid, ключ, c)
        return ключ, await self.завершить(oid, ключ)

    # ── что показывает программа
    async def склад(self, oid, pid, *ещё):
        SR.base_drop()
        b = (await основа())[oid]["have_exact"]
        return ч(b.get(pid)) if not ещё else tuple(ч(b.get(p)) for p in (pid, *ещё))
    async def на_момент(self, oid, pid, t):
        return ч((await основа(until=t))[oid]["have_exact"].get(pid))
    async def лента(self, oid, pid):
        шаг()                                            # окно ленты — до этой минуты, не включая её
        h = SR.handle_flow
        while hasattr(h, "__wrapped__"): h = h.__wrapped__
        r = json.loads((await h(make_mocked_request(
            "GET", f"/api/owner/stock/flow?day={ДЕНЬ[0]}&product={pid}&district={oid}"))).body)["districts"][0]
        return r
    async def виды(self, oid, pid):
        return [(e["kind"], ч(e["qty"])) for e in (await self.лента(oid, pid))["events"]]
    async def строка(self, oid, ключ, pid):
        """Лист идущей ревизии: (числится, увидели, не хватает)."""
        SR.base_drop()
        l = next((r for r in (await SR.audit_sheet(oid, ключ))["rows"] if r["id"] == pid), None)
        return (ч(l["expected"]), ч(l["actual"]), ч(l["diff"])) if l else None


def разошлось(a):
    """Недостача и излишек завершённой ревизии: {позиция: ±единиц}."""
    out = {l["id"]: ч(l["qty"]) for l in (a.get("short") or {}).get("lines") or []}
    out.update({l["id"]: -ч(l["qty"]) for l in (a.get("over") or {}).get("lines") or []})
    return out


# ── А ──────────────────────────────────────────────────────────────────────
async def часть_а():
    шапка("── А. удалил — минус, внёс — плюс ────────────────────────────────")
    async with Мир() as м:
        await м.лист(B5, {ВИНО: 5, ВИСКИ: 2, ПИВО: 2})
        await м.лист(B3, {ВИНО: 1}); await м.лист(B4, {})
        await м.внести("c1", ВИНО, B5, "cover")
        eq("А код к посчитанной бутылке остаток не меняет: 5", await м.склад(B5, ВИНО), 5)
        r = await м.удалить("c1")
        eq("А удалили — 4", await м.склад(B5, ВИНО), 4)
        eq("А в ответе остаток до и после, район кодом", (r["http"], r["ok"], r["stock"], r["product_id"]),
           (200, True, {"code": "B5", "was": 5, "now": 4}, ВИНО))
        eq("А отменили удаление — снова 5", ((await м.вернуть("c1"))["ok"], await м.склад(B5, ВИНО)), (True, 5))
        await м.удалить("c1")
        r = await м.внести("c1", ВИНО, B5)
        eq("А внесли тот же код заново — 5", (r["new"], await м.склад(B5, ВИНО)), (True, 5))
        r = await м.отменить("c1")
        eq("А отменили внесение — снова 4", (r["ok"], r["restored"], await м.склад(B5, ВИНО)), (True, True, 4))
        r = await м.внести("c1", ВИСКИ, B5)
        eq("А внесли под другим названием: вино 4, виски 3", (r["new"], await м.склад(B5, ВИНО, ВИСКИ)), (True, (4, 3)))
        await м.удалить("c1")
        eq("А удалили — виски 2, вино по-прежнему 4", await м.склад(B5, ВИНО, ВИСКИ), (4, 2))
        r = await м.внести("c1", ВИНО, B3)
        eq("А внесли на другой район: B3 2, B5 4", (r["new"], await м.склад(B3, ВИНО), await м.склад(B5, ВИНО)), (True, 2, 4))
        await м.удалить("c1")
        eq("А удалили там: B3 1, B5 4", (await м.склад(B3, ВИНО), await м.склад(B5, ВИНО)), (1, 4))
        await м.внести("n1", ВИНО, B5)
        eq("А новый товар: +1", await м.склад(B5, ВИНО), 5)
        await м.удалить("n1")
        eq("А удалили новый — 4", await м.склад(B5, ВИНО), 4)
        eq("А ещё раз тот же — «уже убрана», остаток тот же",
           ((await м.удалить("n1"))["error"], await м.склад(B5, ВИНО)), ("already_deleted", 4))
        eq("А незнакомый код", (await м.удалить("нет"))["error"], "unknown_code")
        x = await м.лента(B5, ВИНО)
        eq("А лента B5: начали с 5, −1, +1, −1 — кончили на 4",
           ([(e["kind"], ч(e["qty"])) for e in x["events"]], ч(x["open"]), ч(x["close"])),
           ([("rescan", 0), ("drop", -1), ("manual", 1), ("drop", -1)], 5, 4))

    async with Мир() as м:
        await м.лист(B5, {ПИВО: 2, ВОДКА: 0})
        s = await м.приёмка(B5, ПИВО)
        for c in ("b1", "b2"): await м.принять(s, B5, ПИВО, c)
        eq("А пиво: приёмка двух кодов — коробка, 3", await м.склад(B5, ПИВО), 3)
        r = await м.удалить("b1")
        eq("А пиво: код — полкоробки, 2,5", (r["stock"], await м.склад(B5, ПИВО)), ({"code": "B5", "was": 3, "now": 2.5}, 2.5))
        await м.внести("b1", ПИВО, B5, "cover")
        eq("А пиво: внесли «QR код не внесён» — снятое возвращается, 3", await м.склад(B5, ПИВО), 3)
        await м.удалить("b1"); await м.внести("b1", ВОДКА, B5)
        eq("А код пива внесли бутылкой: пиво 2,5, водка 1", await м.склад(B5, ПИВО, ВОДКА), (2.5, 1))
        t0 = ЧАСЫ[0]
        await м.удалить("b2"); t1 = ЧАСЫ[0]
        await м.внести("b2", ПИВО, B5); t2 = ЧАСЫ[0]
        eq("А на прошедший момент: до удаления 2,5, между 2, после 2,5",
           (await м.на_момент(B5, ПИВО, t0), await м.на_момент(B5, ПИВО, t1), await м.на_момент(B5, ПИВО, t2)), (2.5, 2, 2.5))

    async with Мир() as м:
        await м.лист(B5, {ВИНО: 2}); await м.лист(B3, {ВИНО: 0})
        s = await м.приёмка(B5, ВИНО)
        await м.принять(s, B5, ВИНО, "m1")
        eq("А переезд B5 → B3", (await м.везти("m1", B3), await м.склад(B5, ВИНО), await м.склад(B3, ВИНО)), ("ok", 2, 1))
        await м.удалить("m1")
        eq("А удалили на новом месте: B3 0, B5 прежние 2", (await м.склад(B5, ВИНО), await м.склад(B3, ВИНО)), (2, 0))
        await м.внести("m1", ВИНО, B5)
        eq("А внесли обратно на B5: 3 и 0", (await м.склад(B5, ВИНО), await м.склад(B3, ВИНО)), (3, 0))
        eq("А переезд до удаления отменить нельзя", (await м.везти_назад("m1"), await м.склад(B5, ВИНО)), (404, 3))
        eq("А новый переезд — можно", (await м.везти("m1", B3), await м.везти_назад("m1"), await м.склад(B5, ВИНО)), ("ok", 200, 3))
        await м.везти("m1", B3); await м.удалить("m1"); await м.внести("m1", ВИНО, B3)
        eq("А внесли там же, куда увезли: прежний переезд отменить нельзя",
           (await м.везти_назад("m1"), await м.склад(B5, ВИНО), await м.склад(B3, ВИНО)), (404, 2, 1))
        await м.удалить("m1"); await м.внести("m1", ВИНО, B5)
        eq("А и снова на B5: 3 и 0", (await м.склад(B5, ВИНО), await м.склад(B3, ВИНО)), (3, 0))

        for _ in range(3): await м.продать(B5, ВИНО)
        eq("А продали три — 0", await м.склад(B5, ВИНО), 0)
        r = await м.удалить("m1")
        eq("А на нуле удалять нечего: 0, не минус", (await м.склад(B5, ВИНО), r["stock"]), (0, {"code": "B5", "was": 0, "now": 0}))
        await м.внести("m1", ВИНО, B5)
        eq("А внесли после нуля — видно: 1", await м.склад(B5, ВИНО), 1)
        base = await основа()
        eq("А удаление на нуле — не «сверх остатка»", base[B5]["zero"], {})

    async with Мир() as м:                                  # код пива до 17 сен 2026: один на коробку
        await м.лист(B5, {ПИВО: 1})
        шаг()
        await db._db.qr_codes.insert_one({"_id": "o1", "status": "active", "product_id": ПИВО, "product_name": "пиво",
                                          "district": B5, "origin": B5, "src": "intake", "qty": 0.5, "intake_extra": 0.5,
                                          "label": "o1", "at": ЧАСЫ[0], "by": 1})
        eq("А старый код пива пришёл коробкой: 2", await м.склад(B5, ПИВО), 2)
        t0 = ЧАСЫ[0]
        await м.удалить("o1")
        eq("А … коробкой и ушёл: 1; а до удаления было 2", (await м.склад(B5, ПИВО), await м.на_момент(B5, ПИВО, t0)), (1, 2))
        await м.вернуть("o1")
        ключ, a = await м.ревизия(B5, ["o1"])
        eq("А … ревизия видит в нём полкоробки, остальное — без кодов: 2", (разошлось(a), await м.склад(B5, ПИВО)), ({}, 2))
        await м.удалить("o1")
        eq("А … и после неё он уходит полкоробкой: 1,5", await м.склад(B5, ПИВО), 1.5)

    async with Мир() as м:                                  # район ни разу не считали
        await м.внести("z1", ВИНО, B2)
        eq("А район без пересчёта: внесли 1", await м.склад(B2, ВИНО), 1)
        await м.удалить("z1")
        eq("А … удалили 0", await м.склад(B2, ВИНО), 0)
        await м.внести("z1", ВИСКИ, B2)
        eq("А … внесли другим названием", await м.склад(B2, ВИНО, ВИСКИ), (0, 1))


# ── Б ──────────────────────────────────────────────────────────────────────
async def часть_б():
    шапка("── Б. бутылки на складе не числилось ─────────────────────────────")
    async with Мир() as м:
        await м.лист(B5, {ВИНО: 0}, "2026-11-29", _Дата(2026, 11, 30, 5, 0, tzinfo=U))
        for i in range(6): await м.внести(f"v{i}", ВИНО, B5)
        await м.продать(B5, ВИНО)                           # v5 ушла, её код так и стоит в реестре
        ключ, a = await м.ревизия(B5, [f"v{i}" for i in range(5)])
        eq("Б ревизия увидела пять — сошлось", (разошлось(a), await м.склад(B5, ВИНО)), ({}, 5))
        r = await м.удалить("v5")
        eq("Б код, которого ревизия не видела: остаток прежний, 5", await м.склад(B5, ВИНО), 5)
        eq("Б … и ответ это говорит: было 5, стало 5", r["stock"], {"code": "B5", "was": 5, "now": 5})
        await м.внести("v5", ВИНО, B5)
        eq("Б внесли её — на складе 6", await м.склад(B5, ВИНО), 6)
        await м.удалить("v5")
        eq("Б удалили — снова 5", await м.склад(B5, ВИНО), 5)
        await м.удалить("v0")
        eq("Б удалили ту, что ревизия видела, — 4", await м.склад(B5, ВИНО), 4)

        w = await м.списать("v1"); await м.решить(w)
        eq("Б списали — 3", await м.склад(B5, ВИНО), 3)
        r = await м.удалить("v1")
        eq("Б удалили списанную — второй раз не снимается", (await м.склад(B5, ВИНО), r["stock"]["now"]), (3, 3))
        eq("Б вернули её — списана, как была", ((await м.вернуть("v1"))["ok"], (await db.qr_get("v1"))["status"],
           await м.склад(B5, ВИНО)), (True, "written", 3))
        ключ, a = await м.ревизия(B5, ["v1", "v2", "v3", "v4"])
        eq("Б списанную нашли на полке — излишек, на складе 4", (разошлось(a), await м.склад(B5, ВИНО)), ({ВИНО: -1}, 4))
        await м.удалить("v1")
        eq("Б удалили и её — 3", await м.склад(B5, ВИНО), 3)

    async with Мир() as м:                                  # код не числившейся наклеили на посчитанную без кода
        await м.лист(B5, {ВИНО: 2})
        await м.внести("q0", ВИНО, B5); await м.внести("q1", ВИНО, B5); await м.продать(B5, ВИНО)
        await м.ревизия(B5, ["q1"])
        было = await м.склад(B5, ВИНО)
        await м.удалить("q0")
        eq("Б код проданной удалили — остаток прежний", await м.склад(B5, ВИНО), было)
        await м.внести("q0", ВИНО, B5, "cover")
        eq("Б наклеили его на посчитанную бутылку — не приход", await м.склад(B5, ВИНО), было)
        await м.удалить("q0")
        eq("Б удалили — теперь это та бутылка: −1", await м.склад(B5, ВИНО), было - 1)

    async with Мир() as м:                                  # район пересчитали листом — без камеры
        await м.внести("s1", ВИНО, B5); await м.внести("s2", ВИНО, B5)
        await м.везти("s2", B3)
        шаг()
        await м.лист(B5, {ВИНО: 4}, "2026-12-01", ЧАСЫ[0]); await м.лист(B3, {ВИНО: 2}, "2026-12-01", ЧАСЫ[0])
        await м.удалить("s1")
        eq("Б лист 4, удалили бутылку из его числа — 3", await м.склад(B5, ВИНО), 3)
        await м.удалить("s2")
        eq("Б приехавшую до листа удалили там, где она стоит: B3 1, B5 3",
           (await м.склад(B3, ВИНО), await м.склад(B5, ВИНО)), (1, 3))
        шаг(); await м.лист(B5, {ВИНО: 7}, "2026-12-01", ЧАСЫ[0])
        eq("Б снова пересчитали листом — прежнее удаление уже в нём: 7", await м.склад(B5, ВИНО), 7)

    for все in (False, True):                               # убранный код без даты: поставить его некуда
        async with Мир() as м:
            for o in (B1, B2, B3, B4, B5) if все else (B5,): await м.лист(o, {ВИНО: 4})
            await db._db.qr_codes.insert_one({"_id": "z1", "status": "deleted", "product_id": ВИНО, "district": B5,
                                              "origin": B5, "src": "cover", "qty": 1, "at": ЧАСЫ[0]})
            SR.base_drop()
            eq(f"Б удаление без даты остатка не трогает{' и когда посчитаны все районы' if все else ''}: 4",
               await м.склад(B5, ВИНО), 4)

    async with Мир() as м:                                  # чужая бутылка в снимке района
        await м.лист(B5, {ВИНО: 0}); await м.лист(B3, {ВИНО: 0})
        await м.внести("f1", ВИНО, B3); await м.внести("f2", ВИНО, B5)
        ключ, a = await м.ревизия(B5, ["f1", "f2"])
        eq("Б бутылку B3 нашли на B5: она в снимке B5", (разошлось(a), await м.склад(B5, ВИНО), await м.склад(B3, ВИНО)),
           ({ВИНО: -1}, 2, 1))
        await м.удалить("f1")
        eq("Б удалили её — ушла и там, и там", (await м.склад(B5, ВИНО), await м.склад(B3, ВИНО)), (1, 0))


# ── В ──────────────────────────────────────────────────────────────────────
async def _полка(м, n=5):
    """B5: прежний пересчёт, n бутылок вина с кодами на полке."""
    await м.лист(B5, {ВИНО: 0, ВИСКИ: 0}); await м.лист(B3, {ВИНО: 0})
    for i in range(n): await м.внести(f"v{i}", ВИНО, B5)
    return [f"v{i}" for i in range(n)]


async def часть_в():
    шапка("── В. ревизия ────────────────────────────────────────────────────")
    async with Мир() as м:
        коды = await _полка(м)
        await м.удалить("v0")
        ключ = await м.начать(B5)
        eq("В удалили до ревизии: ждёт 4", await м.строка(B5, ключ, ВИНО), (4, 0, 4))
        eq("В удалённая под камерой — код не из реестра", await м.скан(B5, ключ, "v0"), "alien")
        for c in коды[1:]: await м.скан(B5, ключ, c)
        a = await м.завершить(B5, ключ)
        eq("В сошлось, на складе 4, один код не из реестра", (разошлось(a), await м.склад(B5, ВИНО), a["alien"]), ({}, 4, 1))

    async with Мир() as м:                                  # вернули код, который камера видела неизвестным
        коды = await _полка(м)
        await м.удалить("v0")
        ключ = await м.начать(B5)
        for c in коды: await м.скан(B5, ключ, c)
        await м.вернуть("v0")
        eq("В вернули после скана — в счёте сразу, без открытия листа",
           ((await db.audit_scan_marks(B5, ключ))["v0"]["pid"], await м.склад(B5, ВИНО)), (ВИНО, 5))
        await м.удалить("v0"); await м.внести("v0", ВИНО, B5)
        eq("В удалили и внесли заново — 5 и 5", await м.строка(B5, ключ, ВИНО), (5, 5, 0))
        a = await м.завершить(B5, ключ)
        eq("В завершили: сошлось, 5", (разошлось(a), await м.склад(B5, ВИНО)), ({}, 5))

    async with Мир() as м:                                  # ушла с B5 раньше, чем её удалили
        коды = await _полка(м)
        ключ = await м.начать(B5)
        for c in коды: await м.скан(B5, ключ, c)
        await м.везти("v0", B3); await м.удалить("v0")
        eq("В увезли отсканированную и удалили там: здесь её скан остаётся, недостачи нет",
           (await м.строка(B5, ключ, ВИНО), await м.склад(B5, ВИНО), await м.склад(B3, ВИНО)), ((5, 5, 0), 4, 0))
        a = await м.завершить(B5, ключ)
        eq("В завершили: сошлось, 4", (разошлось(a), await м.склад(B5, ВИНО)), ({}, 4))

    async with Мир() as м:                                  # встали на район по ходу ревизии, камера их не видела
        коды = await _полка(м, 2)
        await м.внести("w0", ВИНО, B3); await м.везти("w0", B5); await м.удалить("w0")
        ключ = await м.начать(B5)
        await м.скан(B5, ключ, "v0")
        await м.внести("n1", ВИНО, B5); await м.внести("w0", ВИНО, B5)
        await м.скан(B5, ключ, "v1")
        a = await м.завершить(B5, ключ)
        eq("В внесли две по ходу, мимо камеры: они в снимке — 4", (разошлось(a), await м.склад(B5, ВИНО)), ({}, 4))
        await м.удалить("n1")
        eq("В удалили внесённую впервые — 3", await м.склад(B5, ВИНО), 3)
        await м.удалить("w0")
        eq("В удалили внесённую заново — 2", await м.склад(B5, ВИНО), 2)

    async with Мир() as м:                                  # между последним сканом и «Завершить»
        коды = await _полка(м, 2); await м.внести("w0", ВИНО, B3)
        ключ = await м.начать(B5)
        for c in коды: await м.скан(B5, ключ, c)
        await м.везти("w0", B5); await м.удалить("w0")
        a = await м.завершить(B5, ключ)
        eq("В привезли после последнего скана и удалили: 2 и 0",
           (разошлось(a), await м.склад(B5, ВИНО), await м.склад(B3, ВИНО)), ({}, 2, 0))

    async with Мир() as м:                                  # приёмочный код, которого на складе не числилось
        await м.лист(B5, {ВИНО: 0}); s = await м.приёмка(B5, ВИНО)
        for c in ("k1", "k2"): await м.принять(s, B5, ВИНО, c)
        await м.продать(B5, ВИНО); await м.ревизия(B5, ["k1"]); await м.удалить("k2")
        ключ = await м.начать(B5)
        for c in ("k1", "k2"): await м.скан(B5, ключ, c)
        r = await м.внести("k2", ВИНО, B5)
        eq("В нашли его под камерой и внесли руками — наклейка: на складе 1, увидели 2",
           ((r["found"] or {}).get("state"), await м.склад(B5, ВИНО), await м.строка(B5, ключ, ВИНО)), ("running", 1, (1, 2, -1)))
        a = await м.завершить(B5, ключ)
        eq("В завершили: излишек, 2", (разошлось(a), await м.склад(B5, ВИНО)), ({ВИНО: -1}, 2))

    async with Мир() as м:                                  # внесение отменили, запись кода стёрта
        коды = await _полка(м, 2); await м.внести("n1", ВИНО, B5)
        ключ = await м.начать(B5)
        for c in (*коды, "n1"): await м.скан(B5, ключ, c)
        await м.отменить("n1")
        eq("В отменили внесение отсканированной: она снова не из реестра",
           ((await db.audit_scan_marks(B5, ключ))["n1"]["verdict"], await м.строка(B5, ключ, ВИНО)), ("alien", (2, 2, 0)))
        a = await м.завершить(B5, ключ)
        eq("В завершили: сошлось, 2", (разошлось(a), await м.склад(B5, ВИНО)), ({}, 2))

    async with Мир() as м:                                  # удалили на B3, а ревизия B5 её увидела
        коды = await _полка(м, 2); await м.внести("w0", ВИНО, B3); await м.удалить("w0")
        ключ, a = await м.ревизия(B5, [*коды, "w0"])
        r = await м.внести("w0", ВИНО, B5)
        eq("В внесли на B5 — обычный плюс, а не излишек той ревизии",
           (r["found"], await м.склад(B5, ВИНО), разошлось(await db.audit_get(B5, ключ))), (None, 3, {}))

    async with Мир() as м:                                  # внесли на соседний район, привезли под камеру
        await _полка(м, 2); await м.внести("w0", ВИНО, B3)
        ключ = await м.начать(B5)
        await м.внести("w1", ВИНО, B3)
        eq("В внесли на B3 по ходу ревизии B5: там 2", await м.склад(B3, ВИНО), 2)
        await м.скан(B5, ключ, "w1"); await м.везти("w1", B5)
        for c in ("v0", "v1"): await м.скан(B5, ключ, c)
        a = await м.завершить(B5, ключ)
        eq("В привезли под камеру B5: B5 3, а B3 своей не теряет — 1",
           (await м.склад(B5, ВИНО), await м.склад(B3, ВИНО), (await db.qr_get("w1")).get("found")), (3, 1, None))

    async with Мир() as м:                                  # неизвестным видела прежняя ревизия, а не последняя
        await _полка(м, 1)
        await м.ревизия(B5, ["v0", "x"]); await м.ревизия(B5, ["v0"])
        r = await м.внести("x", ВИНО, B5)
        eq("В внесли код, который видела позапрошлая ревизия, — обычный плюс: 2",
           (r["found"], await м.склад(B5, ВИНО)), (None, 2))

    async with Мир() as м:
        коды = await _полка(м)
        ключ = await м.начать(B5)
        for c in коды: await м.скан(B5, ключ, c)
        eq("В все пять под камерой", await м.строка(B5, ключ, ВИНО), (5, 5, 0))
        await м.удалить("v0")
        eq("В удалили отсканированную: ждёт 4, увидели 4", await м.строка(B5, ключ, ВИНО), (4, 4, 0))
        eq("В … и её скан ушёл из прохода", sorted(await db.audit_scan_marks(B5, ключ)), ["v1", "v2", "v3", "v4"])
        await м.вернуть("v0")
        eq("В отменили — скан снова в проходе сразу", (await db.audit_scan_marks(B5, ключ))["v0"]["verdict"], "ok")
        eq("В отменили удаление: 5 и 5", await м.строка(B5, ключ, ВИНО), (5, 5, 0))
        await м.удалить("v0"); await м.внести("v0", ВИСКИ, B5)
        eq("В внесли другим названием: вино 4 и 4, виски 1 и 1",
           (await м.строка(B5, ключ, ВИНО), await м.строка(B5, ключ, ВИСКИ)), ((4, 4, 0), (1, 1, 0)))
        await м.удалить("v1")
        a = await м.завершить(B5, ключ)
        eq("В завершили: сошлось, вино 3, виски 1", (разошлось(a), await м.склад(B5, ВИНО, ВИСКИ)), ({}, (3, 1)))
        await м.удалить("v2")
        eq("В удалили после ревизии — 2", await м.склад(B5, ВИНО), 2)
        await м.вернуть("v2")
        eq("В вернули — 3", await м.склад(B5, ВИНО), 3)
        await м.удалить("v2")
        await м.возобновить(B5, ключ)
        eq("В возобновили: ждёт 2, увидели 2", await м.строка(B5, ключ, ВИНО), (2, 2, 0))
        await м.внести("v2", ВИНО, B5)
        eq("В внесли заново по ходу: 3 и 3", await м.строка(B5, ключ, ВИНО), (3, 3, 0))
        a = await м.завершить(B5, ключ)
        eq("В снова завершили: сошлось, 3 и 1", (разошлось(a), await м.склад(B5, ВИНО, ВИСКИ)), ({}, (3, 1)))

    async with Мир() as м:                                  # отмена через завершённую ревизию
        коды = await _полка(м)
        ключ = await м.начать(B5)
        for c in коды: await м.скан(B5, ключ, c)
        await м.удалить("v0"); await м.внести("n9", ВИНО, B5); await м.скан(B5, ключ, "n9")
        a = await м.завершить(B5, ключ)
        # внесённая по ходу и отсканированная — наклейка на ревизии (4 ноя 2026): она сверх числящегося
        eq("В удалили одну, внесли другую: излишек, на складе 5", (разошлось(a), await м.склад(B5, ВИНО)), ({ВИНО: -1}, 5))
        r = await м.вернуть("v0")
        eq("В отмена удаления после ревизии — бутылка встаёт сейчас: 6", (r["ok"], await м.склад(B5, ВИНО)), (True, 6))
        r = await м.отменить("n9")
        eq("В отмена внесения после ревизии — уходит и из снимка: 5",
           (r["ok"], await м.склад(B5, ВИНО), (await db.qr_get("n9") or {}).get("status")), (True, 5, "deleted"))

    async with Мир() as м:                                  # наклейка на ревизии
        await м.лист(B5, {ВИНО: 3})
        for c in ("v0", "v1"): await м.внести(c, ВИНО, B5, "cover")
        ключ = await м.начать(B5)
        for c in ("v0", "v1", "new"): await м.скан(B5, ключ, c)
        r = await м.внести("new", ВИНО, B5)
        eq("В наклеили и внесли по ходу — наклейка, не приход: 3 и 3",
           ((r["found"] or {}).get("state"), await м.строка(B5, ключ, ВИНО)), ("running", (3, 3, 0)))
        await м.удалить("new")
        eq("В удалили наклейку по ходу — бутылка под ней снова без кода: числится 3, увидели 2, недостачи нет",
           await м.строка(B5, ключ, ВИНО), (3, 2, 0))
        r = await м.внести("new", ВИНО, B5)
        eq("В внесли снова — та же наклейка: 3 и 3", ((r["found"] or {}).get("state"), await м.строка(B5, ключ, ВИНО)),
           ("running", (3, 3, 0)))
        a = await м.завершить(B5, ключ)
        eq("В завершили: 3", (разошлось(a), await м.склад(B5, ВИНО)), ({}, 3))
        await м.удалить("new")
        eq("В удалили после ревизии — 2", await м.склад(B5, ВИНО), 2)
        await м.внести("new", ВИНО, B5)
        eq("В внесли — обычный плюс: 3", (await м.склад(B5, ВИНО), (await db.qr_get("new")).get("found")), (3, None))

    async with Мир() as м:                                  # унесли на другой район без записи
        коды = await _полка(м)
        ключ = await м.начать(B5)
        for c in коды: await м.скан(B5, ключ, c)
        await м.удалить("v0"); await м.внести("v0", ВИНО, B3)
        eq("В удалили здесь, внесли на B3: B5 4 и 4, B3 1",
           (await м.строка(B5, ключ, ВИНО), await м.склад(B3, ВИНО)), ((4, 4, 0), 1))
        a = await м.завершить(B5, ключ)
        eq("В завершили B5: 4, B3: 1", (разошлось(a), await м.склад(B5, ВИНО), await м.склад(B3, ВИНО)), ({}, 4, 1))


# ── Г ──────────────────────────────────────────────────────────────────────
async def часть_г():
    шапка("── Г. списание на решении ────────────────────────────────────────")
    async with Мир() as м:
        коды = await _полка(м)
        w = await м.списать("v0")
        eq("Г списание ждёт — на складе 5", await м.склад(B5, ВИНО), 5)
        await м.удалить("v0")
        eq("Г удалили — 4", await м.склад(B5, ВИНО), 4)
        await м.решить(w)
        eq("Г списание согласовали — всё равно 4", await м.склад(B5, ВИНО), 4)
        w = await м.списать("v1"); await м.удалить("v1"); await м.решить(w, False)
        eq("Г отклонили — бутылки всё равно нет: 3", await м.склад(B5, ВИНО), 3)
        w = await м.списать("v2")
        ключ, a = await м.ревизия(B5, ["v3", "v4"])
        eq("Г ревизия держит списание на решении: сошлось, 3", (разошлось(a), await м.склад(B5, ВИНО)), ({}, 3))
        await м.удалить("v2")
        eq("Г удалили её — 2", await м.склад(B5, ВИНО), 2)
        await м.решить(w)
        eq("Г согласовали — по-прежнему 2", await м.склад(B5, ВИНО), 2)
    async with Мир() as м:
        коды = await _полка(м, 3)
        w = await м.списать("v0"); await м.удалить("v0")
        ключ, a = await м.ревизия(B5, ["v1", "v2"])
        eq("Г удалили, пока ждало, — ревизия её не ждёт: 2", (разошлось(a), await м.склад(B5, ВИНО)), ({}, 2))
        await м.решить(w)
        eq("Г согласовали после ревизии — 2", await м.склад(B5, ВИНО), 2)
    async with Мир() as м:
        коды = await _полка(м, 3)
        w = await м.списать("v0"); await м.удалить("v0")
        ключ, a = await м.ревизия(B5, ["v2"])
        eq("Г удалённая чужую недостачу не прикрывает: не хватает одной, 1", (разошлось(a), await м.склад(B5, ВИНО)), ({ВИНО: 1}, 1))


# ── Д ──────────────────────────────────────────────────────────────────────
async def часть_д():
    шапка("── Д. приёмка занимает удалённый код ─────────────────────────────")
    async with Мир() as м:
        коды = await _полка(м)
        ключ, a = await м.ревизия(B5, коды)
        await м.удалить("v0")
        s = await м.приёмка(B5, ВИСКИ)
        r = await м.принять(s, B5, ВИСКИ, "v0")
        eq("Д приняли удалённый код другим товаром: вино 4, виски 1",
           (r["verdict"], await м.склад(B5, ВИНО, ВИСКИ)), ("taken", (4, 1)))
        eq("Д убрали из приёмки — код снова удалён, история цела",
           ((await м.из_приёмки(s, B5, "v0"))["ok"], (await db.qr_get("v0") or {}).get("status"),
            (await db.qr_get("v0") or {}).get("product_id")), (True, "deleted", ВИНО))
        eq("Д … виски 0, вино по-прежнему 4", await м.склад(B5, ВИНО, ВИСКИ), (4, 0))
        s3 = await м.приёмка(B3, ВИНО)
        await м.принять(s3, B3, ВИНО, "v0")
        eq("Д приняли на B3: там 1, здесь 4", (await м.склад(B3, ВИНО), await м.склад(B5, ВИНО)), (1, 4))
        await м.удалить("v0")
        eq("Д удалили там — 0 и 4", (await м.склад(B3, ВИНО), await м.склад(B5, ВИНО)), (0, 4))
        await м.принять(s3, B3, ВИНО, "v0")
        eq("Д приняли ещё раз — 1 и 4", (await м.склад(B3, ВИНО), await м.склад(B5, ВИНО)), (1, 4))
        жизни = (await db.qr_lives()).get("v0") or []
        eq("Д все жизни кода на месте", [(L["pid"], L["home"], bool(L["end"])) for L in жизни],
           [(ВИНО, B5, True), (ВИНО, B3, True), (ВИНО, B3, False)])
    async with Мир() as м:
        коды = await _полка(м)
        ключ = await м.начать(B5)
        for c in коды: await м.скан(B5, ключ, c)
        await м.удалить("v0")
        s = await м.приёмка(B5, ВИСКИ); await м.принять(s, B5, ВИСКИ, "v0")
        скан = (await db.audit_scan_marks(B5, ключ)).get("v0") or {}
        eq("Д заняли по ходу ревизии — скан вернулся новым названием", (скан.get("verdict"), скан.get("pid")), ("ok", ВИСКИ))
        await м.из_приёмки(s, B5, "v0")
        eq("Д убрали из приёмки — скан снова ушёл", "v0" in await db.audit_scan_marks(B5, ключ), False)
        a = await м.завершить(B5, ключ)
        eq("Д завершили: сошлось, вино 4, виски 0", (разошлось(a), await м.склад(B5, ВИНО, ВИСКИ)), ({}, (4, 0)))


# ── Е ──────────────────────────────────────────────────────────────────────
async def часть_е():
    шапка("── Е. лента и сообщение владельцу ────────────────────────────────")
    async with Мир() as м:
        await м.лист(B5, {ВИНО: 5, ВИСКИ: 0}); await м.лист(B3, {ВИНО: 0})
        s = await м.приёмка(B5, ВИНО)
        await м.принять(s, B5, ВИНО, "k1")
        await м.удалить("k1"); await м.внести("k1", ВИСКИ, B5); await м.удалить("k1")
        await м.внести("k1", ВИНО, B3)
        x = await м.лента(B5, ВИНО)
        eq("Е вино B5: приёмка +1, удалено −1", ([(e["kind"], e["qty"]) for e in x["events"]], x["open"], x["close"]),
           ([("intake", 1), ("drop", -1)], 5, 5))
        x = await м.лента(B5, ВИСКИ)
        eq("Е виски B5: внесено заново +1, удалено −1", ([(e["kind"], e["qty"]) for e in x["events"]], x["open"], x["close"]),
           ([("back", 1), ("drop", -1)], 0, 0))
        eq("Е вино B3: внесено заново +1", await м.виды(B3, ВИНО), [("back", 1)])
        # чего на складе не числилось — в ленте нулём
        await м.внести("g1", ВИНО, B3); await м.продать(B3, ВИНО)
        await м.ревизия(B3, ["k1"]); await м.удалить("g1")
        eq("Е удаление не числившейся — нулём", (await м.виды(B3, ВИНО))[-1], ("drop", 0))
        # продали всё, потом удалили код — снимать нечего
        for _ in range(5): await м.продать(B5, ВИНО)
        await м.внести("g2", ВИНО, B5); await м.продать(B5, ВИНО); await м.удалить("g2")
        x = await м.лента(B5, ВИНО)
        eq("Е на нуле — нулём и без «сверх остатка»", (x["events"][-1]["kind"], ч(x["events"][-1]["qty"]),
           x["events"][-1].get("zero"), ч(x["close"])), ("drop", 0, None, 0))

    async with Мир() as м:
        коды = await _полка(м, 3)
        await м.продать(B5, ВИНО); await м.ревизия(B5, коды[:2])
        await м.удалить("v0"); await м.удалить("v2")
        s = await м.приёмка(B5, ПИВО); await м.принять(s, B5, ПИВО, "b1"); await м.удалить("b1")
        await м.удалить("v1"); await м.вернуть("v1")
        st = QR._DROPS[1]
        st["task"].cancel(); st["task"] = None
        QR.DROP_QUIET, было = 0, QR.DROP_QUIET
        try:
            await QR._drop_send(1)
        finally:
            QR.DROP_QUIET = было
        eq("Е письмо одно", [k for k, _ in УШЛО], ["qr.dropped"])
        строки = [s for s in УШЛО[0][1].splitlines() if s.startswith("•")]
        eq("Е в письме: что снято со склада, что не числилось, возвращённой нет",
           [s.rsplit(" · ", 1)[1] for s in строки], ["со склада −1", "на складе не числилась", "со склада −0,5"])


# ── Ж ──────────────────────────────────────────────────────────────────────
class Полка:
    """Настоящая полка: где бутылка стоит, чем записана, есть ли на ней код."""

    def __init__(self, зерно):
        self.зерно, self.rnd = зерно, random.Random(зерно)
        self.b, self.n, self.ревизия, self.ждут = [], 0, None, []

    # Чего люди за одну ревизию здесь не делают: не её предмет, а правила ревизии
    # на такой случай старше этого теста.
    def под_камерой(self, x, oid):
        """Камера района уже видела код, а бутылку вносят на другой район."""
        a = self.ревизия
        return bool(a and x["code"] in a["сканы"] and oid != a["где"])

    def привезли(self, x, pid):
        """Скан убранного кода лежит раньше, чем эту позицию привезли под ту же
        камеру: вернись код ею, и счёт позиции начался бы до переезда."""
        a = self.ревизия
        return bool(a and x["code"] in a["сканы"] and pid in a["привезли"])

    def мимо_камеры(self, x, oid=None):
        """Позицию уже считают, а бутылка уходит с полки неотсканированной или
        (oid — район, куда везут) приезжает."""
        a = self.ревизия
        if not a or a["где"] not in (x["где"], oid):
            return False
        return x["code"] not in a["сканы"] and (x["pid"] in a["позиции"] or x["где"] == a["где"])

    def новая(self, **k):
        self.n += 1
        x = {"code": f"c{self.n}", "pid": None, "где": None, "есть": True, "ждёт": None, "было": None, "шаг": "",
             # внесена руками: (когда, где); снята: (когда, где) удаление, пока район не пересчитали
             "внесена": None, "снята": None, "прежде": None, "наклейка": False, "была_наклейкой": None,
             # убранной её видела последняя ревизия района; внесли снова — встала в её снимок
             "видели": None, "в_снимке": False, "ездила": False,
             # списанную, ждущую решения, последняя ревизия района зачла: позицию считали, а её не видели
             "зачёт": None, **k}
        self.b.append(x)
        return x

    def единиц(self, pid): return float(SR.code_qty(SR._catalog()[pid]))

    def правда(self):
        """{(район, позиция): единиц} — что обязан показывать склад. Списанная
        стоит, пока старший не решил; наклейка идущей ревизии (внесли руками
        по ходу, и камера её видела) встаёт на склад с её завершением."""
        out = {}
        for x in self.b:
            if x["есть"] and (x["где"] or x["ждёт"]) and not x["наклейка"]:
                k = (x["ждёт"][0] if x["ждёт"] else x["где"], x["pid"])
                out[k] = out.get(k, 0) + self.единиц(x["pid"])
        return out

    def увидела(self, x, внесли=False):
        """Камера видела код, внесённый руками по ходу этой ревизии: бутылка в её
        счёте, а не приход (владелец, 4 ноя 2026). Кроме возвращённой: минус
        её удаления ещё в остатке, и возврат — плюс."""
        a = self.ревизия
        под_ней = bool(a and a["где"] == x["где"] and x["code"] in a["сканы"])
        if под_ней:
            a["позиции"].add(x["pid"])
        if x["внесена"] and x["внесена"][1] == x["где"] and not x["снята"] and not x["в_снимке"]:
            if под_ней and x["внесена"][0] > a["начата"]:
                x["наклейка"] = True
            elif внесли and x["видели"] == x["где"]:
                x["в_снимке"] = True
                нет = next((y for y in self.ждут if y["есть"] and y["зачёт"] == (x["где"], x["pid"])), None)
                if нет: нет["есть"] = False              # одной нет, одна лишняя


ТОВАРЫ = (ВИНО, ВИСКИ, ПИВО)


async def _ход(м, п, вид):
    """Один случайный шаг. False — шагать этим видом сейчас нечем."""
    r, районы, a = п.rnd, (B1, B3, B5), п.ревизия
    стоят = [x for x in п.b if x["где"] and x["есть"]]
    убраны = [x for x in п.b if not x["есть"] and x["где"] and not п.под_камерой(x, x["где"])]
    oid, pid = r.choice(районы), r.choice(ТОВАРЫ)
    # Вторую наклейку початой коробки ревизия за товар не считает (16 ноя 2026),
    # поэтому пиво по ходу ревизии в её район руками не вносят.
    руками = lambda p, o: ВИНО if a and o == a["где"] and p == ПИВО else p
    if вид == "внести":
        pid = руками(pid, oid)
        x = п.новая(pid=pid, где=oid, шаг="внесена")
        assert (await м.внести(x["code"], pid, oid))["new"]
        x["внесена"], x["встала"] = (ЧАСЫ[0], oid), ЧАСЫ[0]
    elif вид == "принять":
        # у каждой бутылки своя поставка: лента складывает коды одной поставки в одну строку
        sid = await м.приёмка(oid, pid)
        # ездившую между районами приёмка не берёт
        ничьи = [x for x in убраны if not x["ездила"] and not п.под_камерой(x, oid) and not п.привезли(x, pid)]
        if ничьи and r.random() < .3:                    # приёмка занимает удалённый код
            x = r.choice(ничьи)
            x.update(pid=pid, где=oid, есть=True, шаг="принята", внесена=None, снята=None, прежде=None, была_наклейкой=None,
                     в_снимке=False)
        else:
            x = п.новая(pid=pid, где=oid, шаг="принята")
        assert (await м.принять(sid, oid, pid, x["code"]))["verdict"] == "taken"
        x["встала"] = ЧАСЫ[0]
        п.увидела(x)
    elif вид == "удалить":
        if not стоят: return False
        x = r.choice(стоят)
        о = await м.удалить(x["code"])
        assert о["ok"], о
        eq(f"Ж зерно {п.зерно}: ответ на удаление — про эту бутылку",
           round(о["stock"]["was"] - о["stock"]["now"], 2), 0 if x["наклейка"] else п.единиц(x["pid"]))
        x["прежде"], x["снята"] = x["снята"], None if x["наклейка"] else (ЧАСЫ[0], x["где"], x["встала"])
        x["была_наклейкой"] = (a["где"], a["ключ"]) if x["наклейка"] else None
        x["есть"], x["шаг"], x["наклейка"] = False, "удалена", False
        if a: a["неизвестные"].discard(x["code"])        # её скан ушёл из прохода вместе с кодом
    elif вид == "вернуть":
        ряд = [x for x in убраны if x["шаг"] == "удалена" and not п.привезли(x, x["pid"])
               and (x["снята"] or руками(x["pid"], x["где"]) == x["pid"])]
        if not ряд: return False
        x = r.choice(ряд)
        assert (await м.вернуть(x["code"]))["ok"]
        x["есть"], x["шаг"] = True, "возвращена"
        x["наклейка"] = bool(a and x["была_наклейкой"] == (a["где"], a["ключ"]))
        if not x["снята"] and not x["наклейка"]:         # район пересчитали без неё — вернули сейчас, руками
            x["внесена"], x["встала"], x["в_снимке"] = (ЧАСЫ[0], x["где"]), ЧАСЫ[0], False
            x["прежде"] = None
        x["снята"], x["прежде"] = x["прежде"], None
        п.увидела(x)
    elif вид == "заново":
        if not убраны: return False
        x = r.choice(убраны)
        x["было"] = {k: x[k] for k in ("pid", "где", "внесена", "встала", "снята", "была_наклейкой", "в_снимке")}
        if r.random() < .6: x["pid"] = pid
        if r.random() < .5 and not п.под_камерой(x, oid): x["где"] = oid
        x["pid"], x["в_снимке"] = руками(x["pid"], x["где"]), False
        if п.привезли(x, x["pid"]):
            x.update(x["было"]); return False
        assert (await м.внести(x["code"], x["pid"], x["где"]))["new"]
        x["есть"], x["шаг"], x["внесена"], x["встала"] = True, "заново", (ЧАСЫ[0], x["где"]), ЧАСЫ[0]
        if a and x["была_наклейкой"] == (a["где"], a["ключ"]) and x["где"] == a["где"]:
            x["наклейка"] = True
        п.увидела(x, внесли=True)
    elif вид == "отменить":
        ряд = [x for x in стоят if x["шаг"] in ("внесена", "заново")]
        if not ряд: return False
        x = r.choice(ряд)
        о = await м.отменить(x["code"])
        assert о["ok"], о
        x["есть"], x["наклейка"] = False, False
        if x["шаг"] == "заново" and о["restored"]:       # код снова удалён, как до внесения
            x.update(x["было"])
            x["шаг"] = "отменена"
        elif await db.qr_get(x["code"]):                 # район пересчитали — отмена стала удалением
            x["шаг"], x["снята"] = "отменена", (ЧАСЫ[0], x["где"], x["встала"])
        else:
            x["где"] = None
    elif вид == "везти":
        ряд = [x for x in стоят if x["где"] != oid and not x["наклейка"]
               and not п.мимо_камеры(x, oid) and not (a and oid == a["где"] and x["code"] in a["сканы"])]
        if not ряд: return False
        x = r.choice(ряд)
        assert await м.везти(x["code"], oid) == "ok"
        x["где"], x["шаг"], x["ездила"], x["встала"] = oid, "переехала", True, ЧАСЫ[0]
        if a and oid == a["где"]: a["привезли"].add(x["pid"])
    elif вид == "продать":
        ряд = [x for x in стоят if x["pid"] != ПИВО and not (a and x["где"] == a["где"])]
        if not ряд: return False
        x = r.choice(ряд)
        await м.продать(x["где"], x["pid"])
        x["где"], x["шаг"] = None, "продана"
    elif вид == "списать":
        ряд = [x for x in стоят if not x["наклейка"] and not п.мимо_камеры(x)]
        if not ряд: return False
        x = r.choice(ряд)
        x["ждёт"] = (x["где"], await м.списать(x["code"]))
        x["где"], x["шаг"] = None, "списана"
        п.ждут.append(x)
    elif вид == "решить":
        if not п.ждут: return False
        x = п.ждут.pop(r.randrange(len(п.ждут)))
        await м.решить(x["ждёт"][1])
        x["ждёт"] = None
    elif вид == "ревизия":
        if a: return False
        ключ = await м.начать(oid)
        п.ревизия = {"где": oid, "ключ": ключ, "начата": ЧАСЫ[0], "сканы": set(), "позиции": set(), "привезли": set(),
                     "неизвестные": set()}
    elif вид in ("скан", "завершить"):
        if not a: return False
        ряд = [x for x in п.b if x["где"] == a["где"] and x["code"] not in a["сканы"]]
        if not ряд and вид == "скан": return False
        for x in ([r.choice(ряд)] if вид == "скан" else ряд):
            await м.скан(a["где"], a["ключ"], x["code"])
            a["сканы"].add(x["code"])
            if x["есть"]: п.увидела(x)
            else: a["неизвестные"].add(x["code"])
        if вид == "скан": return True
        if not a["сканы"]: return False
        сверх = {}
        for x in п.b:
            if x["наклейка"]:
                сверх[x["pid"]] = ч(сверх.get(x["pid"], 0) - п.единиц(x["pid"]))
                x["наклейка"] = False
        # Списанная и не решённая, которой камера не видела, закрывается
        # наклейкой той же позиции: одной нет, одна лишняя.
        for x in п.ждут:
            if x["ждёт"][0] == a["где"] and x["code"] not in a["сканы"] and сверх.get(x["pid"]):
                сверх[x["pid"]] = ч(сверх[x["pid"]] + п.единиц(x["pid"]))
                if not сверх[x["pid"]]: del сверх[x["pid"]]
                x["есть"] = False
        for x in п.ждут:
            if x["ждёт"][0] == a["где"]:
                x["зачёт"] = (a["где"], x["pid"]) if x["pid"] in a["позиции"] and x["code"] not in a["сканы"] else None
        итог = await м.завершить(a["где"], a["ключ"])
        п.ревизия = None
        # Минус удаления теперь в снимке — кроме бутылки, вставшей после его
        # момента: у неё и плюс, и минус считаются от снимка.
        S = SR._dt_of((await db.get_last_stock_count(a["где"], before_day=None))["counted_at"])
        for x in п.b:
            for где, f in ((x, "снята"), (x, "прежде"), (x["было"] or {}, "снята")):
                if где.get(f) and где[f][1] == a["где"] and где[f][2] <= S: где[f] = None
            if x["видели"] == a["где"]: x["видели"] = None
            if x["code"] in a["неизвестные"] and not x["есть"] and x["где"]: x["видели"] = a["где"]
        eq(f"Ж зерно {п.зерно}: ревизия {КОД[a['где']]} сошлась", разошлось(итог), сверх)
    return True


ХОДЫ = (("внести", 5), ("принять", 4), ("удалить", 9), ("вернуть", 3), ("заново", 7), ("отменить", 3), ("везти", 4),
        ("продать", 4), ("списать", 2), ("решить", 2), ("ревизия", 3), ("скан", 14), ("завершить", 2))


async def зерно(k, шагов=60):
    п = Полка(k)
    async with Мир() as м:
        for o in (B1, B3, B5): await м.лист(o, {t: 0 for t in ТОВАРЫ})
        for i in range(шагов):
            вид = п.rnd.choices([v for v, _ in ХОДЫ], [w for _, w in ХОДЫ])[0]
            if not await _ход(м, п, вид):
                continue
            SR.base_drop()
            b = await основа()
            есть = {(o, t): float(b[o]["have_exact"].get(t) or 0) for o in (B1, B3, B5) for t in ТОВАРЫ}
            if not eq(f"Ж зерно {k}, шаг {i} ({вид}): склад = полка", {q: v for q, v in есть.items() if v}, п.правда()):
                return
        for o in (B1, B3, B5):
            for t in ТОВАРЫ:
                x = await м.лента(o, t)
                if not eq(f"Ж зерно {k}: лента {КОД[o]} {t} сходится с остатком",
                          (ч(x["open"] + sum(e["qty"] for e in x["events"] if e["kind"] != "rescan")), ч(x["close"])),
                          (ч(x["close"]), ч(п.правда().get((o, t))))):
                    return


# ── И. страница ────────────────────────────────────────────────────────────
СТРАНИЦА = os.environ.get("DROP_PAGE") or os.path.join(ROOT, "owner", "index.html")


def _кусок(txt, начало):
    """Функция страницы (или const с объектом) целиком — от начала до парной скобки."""
    i = txt.index(начало)
    j, глубина = txt.index("{", txt.index(")", i) if "function" in начало else i), 0
    for k in range(j, len(txt)):
        глубина += {"{": 1, "}": -1}.get(txt[k], 0)
        if not глубина:
            return txt[i:k + 1] + ";\n"
    raise ValueError(начало)


НОДА = r"""
const вышло = [], зов = [], узлы = {qrFeed: {}, qrAdded: {}, qrGo: {}};
let ответы = [], флаг = [], тост = [], карточка = null;
const ownerApi = {ownerFetch: async (u, o) => { зов.push([u, o.body.code]);
  const r = ответы.shift(); if(r && r.__err) throw {payload: r.__err}; return r; }};
const _meName = () => 'Старший', scanRoll = () => {}, escS = s => String(s);
const _distName = d => ({tecom: 'B5', silicon: 'B3'}[d] || d), _placeName = x => x, _when = x => x;
const qrFlash = (k, t) => флаг.push([k, t || '']), _toast = t => тост.push(t);
const _siRow = (a, b) => [a, b], scanInfo = (n, st, c, rows) => { карточка = rows; };
const document = {getElementById: id => узлы[id] || null};
const SCAN = {seen: new Set(['c1', 'c2', 'c3', 'c4', 'c5', 'c6']), seenAt: new Map()};
let QDEL_ROWS = [];
//КОД
const ряд = () => QDEL_ROWS.map(r => [r.code, qrDelStock(r)]);
const бут = (pid, name, was, now, district = 'tecom') => ({ok: true, label: 'L', product_id: pid, product_name: name, district,
  stock: was == null ? null : {code: 'B5', was, now}});
(async () => {
  const убрать = async (c, r) => { ответы = [r]; флаг = []; await qrDelSave(c); return флаг; };
  const вернуть = async (c, r) => { ответы = [r]; тост = []; await qrDelDrop(QDEL_ROWS.findIndex(x => x.code === c)); return тост; };
  вышло.push(await убрать('c1', бут('p1', 'Вино', 5, 4)));
  вышло.push(узлы.qrFeed.innerHTML.includes('Вино · B5 · 5 → 4'));
  вышло.push(await убрать('c2', бут('p1', 'Вино', 4, 3)));
  вышло.push(await убрать('c3', бут('p2', 'Виски', 2, 1)));
  вышло.push(await убрать('c4', бут('p1', 'Вино', 3, 3)));
  вышло.push(узлы.qrFeed.innerHTML.includes('Вино · B5 · на складе не числилась'));
  вышло.push(await убрать('c5', бут('p1', 'Вино', 3, 2, 'silicon')));
  вышло.push(await убрать('c6', бут('p3', 'Пиво', 3, 2.5)));
  вышло.push(ряд());
  вышло.push(await вернуть('c1', {ok: true, code: 'c1'}));
  вышло.push(ряд());
  вышло.push([SCAN.seen.has('c1'), SCAN.seen.has('c2')]);
  вышло.push(await вернуть('c2', {ok: false, code: 'c2'}));
  вышло.push(ряд().length);
  вышло.push(await вернуть('c2', {__err: {error: 'x'}}));
  вышло.push(ряд().length);
  вышло.push(await вернуть('c2', {ok: true}));
  вышло.push(ряд());
  вышло.push(await убрать('c7', бут('p1', 'Вино', null)));
  вышло.push(узлы.qrFeed.innerHTML.includes('>Вино · B5<'));
  вышло.push(await убрать('c8', {__err: {error: 'already_deleted'}}));
  qrDelRowInfo(QDEL_ROWS.findIndex(r => r.code === 'c6'));
  вышло.push(карточка.find(r => r[0] === 'Остаток'));
  вышло.push(зов.map(x => x[0].split('/').pop()).join(' '));
  console.log(JSON.stringify(вышло));
})().catch(e => { console.error(e); process.exit(1); });
"""


async def часть_и():
    шапка("── И. экран «Удалить товар» ──────────────────────────────────────")
    txt = open(СТРАНИЦА, encoding="utf-8").read()
    код = "".join(_кусок(txt, н) for н in (
        "function fmtQty(", "function qrDelStock(", "const QDEL_STATE = {", "async function qrDelSave(",
        "function qrDelRenderFeed(", "async function qrDelDrop(", "function qrDelRowInfo("))
    r = subprocess.run(["node", "-e", НОДА.replace("//КОД", код)], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout)[-500:])
    о = iter(json.loads(r.stdout.splitlines()[-1]))
    for имя, ждём in (
            ("И удалили: «со склада · 5 → 4»", [["ok", "со склада · 5 → 4"]]),
            ("И в строке — позиция, район, остаток до и после", True),
            ("И следующая той же позиции: 4 → 3", [["ok", "со склада · 4 → 3"]]),
            ("И другая позиция: 2 → 1", [["ok", "со склада · 2 → 1"]]),
            ("И которой на складе не было — так и сказано", [["dup", "на складе не числилась"]]),
            ("И … и в строке тоже", True),
            ("И та же позиция на другом районе", [["ok", "со склада · 3 → 2"]]),
            ("И пиво полкоробкой", [["ok", "со склада · 3 → 2,5"]]),
            ("И весь список", [["c6", "3 → 2,5"], ["c5", "3 → 2"], ["c4", "на складе не числилась"], ["c3", "2 → 1"],
                               ["c2", "4 → 3"], ["c1", "5 → 4"]]),
            ("И вернули первую — без слов", []),
            ("И у удалённых после неё остаток на бутылку больше; другие позиции и районы — как были",
             [["c6", "3 → 2,5"], ["c5", "3 → 2"], ["c4", "на складе не числилась"], ["c3", "2 → 1"], ["c2", "5 → 4"]]),
            ("И её код сканер забыл, остальные помнит", [False, True]),
            ("И сервер не вернул — «Не удалось вернуть»", ["Не удалось вернуть"]),
            ("И … строка на месте", 5),
            ("И связь оборвалась — тоже", ["Не удалось вернуть"]),
            ("И … строка на месте", 5),
            ("И вернули", []),
            ("И строки нет", [["c6", "3 → 2,5"], ["c5", "3 → 2"], ["c4", "на складе не числилась"], ["c3", "2 → 1"]]),
            ("И остаток не посчитался — «убрана из реестра»", [["ok", "убрана из реестра"]]),
            ("И … в строке без остатка", True),
            ("И уже убранная", [["dup", "уже убрана"]]),
            ("И в карточке — остаток", ["Остаток", "3 → 2,5"]),
            ("И запросы: удаления и возвраты", "drop drop drop drop drop drop undo undo undo undo drop drop")):
        eq(имя, next(о), ждём)


async def сценарии():
    for часть in (часть_а, часть_б, часть_в, часть_г, часть_д, часть_е, часть_и):
        try:
            await часть()
        except Exception as e:                               # noqa: BLE001
            import traceback
            if not ТИХО[0]: traceback.print_exc()
            FAIL.append(f"упал: {часть.__name__}: {type(e).__name__}: {e}")


async def зёрна(a, b, до_первого=False):
    for k in range(a, b):
        try:
            await зерно(k)
        except Exception as e:                               # noqa: BLE001
            FAIL.append(f"упал: зерно {k}: {type(e).__name__}: {e}")
        if до_первого and any(not f.startswith("упал") for f in FAIL):
            return


# ── З. чуткость ────────────────────────────────────────────────────────────
# (имя, файл, что, на что[, сколько раз встречается]) — испорченное правило. Поймана — только провалом пункта:
# упавший прогон поимкой не считается.
ПОРЧИ = (
    ("удалённые и внесённые заново — и в простых суммах прихода", "db.py",
     '{"status": {"$ne": "deleted"}, "re_at": {"$exists": False},\n           "reused": {"$exists": False}}', "{}"),
    ("внесённые заново — и в простых суммах", "db.py",
     '{"status": {"$ne": "deleted"}, "re_at": {"$exists": False},', '{"status": {"$ne": "deleted"},'),
    ("занятые приёмкой — и в простых суммах", "db.py",
     '"re_at": {"$exists": False},\n           "reused": {"$exists": False}}', '"re_at": {"$exists": False}}'),
    ("приёмка удалённым кодом — второй раз в приходе", "db.py",
     '{"origin": {"$exists": False}, "district": district}],\n                    **QR_CALM}},',
     '{"origin": {"$exists": False}, "district": district}]}},'),
    ("внесённый руками и удалённый — второй раз в приходе", "db.py",
     'q = {"src": "new", "found": {"$exists": False}, **QR_CALM,', 'q = {"src": "new", "found": {"$exists": False},'),
    ("ревизия: приход удалённым кодом — дважды", "db.py", '{"at": {"$gt": since}, **QR_CALM,', '{"at": {"$gt": since},'),
    ("лента: приход удалённым кодом — дважды", "db.py", '"src": {"$in": ["intake", "cover", "new"]}, **QR_CALM},',
     '"src": {"$in": ["intake", "cover", "new"]}},'),
    ("жизнь после возврата — со старыми переездами", "db.py", '[int((snap or {}).get("moves") or 0):]]', ']'),
    ("жизнь после возврата — на районе первого прихода", "db.py", '((snap.get("district") if snap else d.get("origin"))',
     '(d.get("origin")'),
    ("жизнь после возврата — с первого прихода", "db.py", 'start = _dt_utc(d.get("re_at") if snap else d.get("at"))',
     'start = _dt_utc(d.get("at"))'),
    ("старый код пива — полкоробки и в приходе", "db.py",
     '"qty": float(q + (_qn(d.get("intake_extra") or 0) if src == "intake" else 0)),', '"qty": float(q),'),
    ("списание после возврата — и за прежнюю жизнь", "db.py", 'a["next"] = b["start"]', 'a["next"] = None'),
    ("занятые приёмкой — без прежней жизни", "db.py",
     'cur = snap.get("prev") if snap else (cur.get("reused") or {}).get("prev")', 'cur = snap.get("prev") if snap else None'),
    ("отмена внесения после ревизии — запись стирается", "db.py", "if drop_by is not None:", "if False:", 2),
    ("удаление без даты — в минус", "db.py",
     'был = [{"status": "deleted", "del_at": {"$ne": None}},', 'был = [{"status": "deleted"},'),
    ("переезд до удаления можно отменить", "db.py",
     'if len(d["moves"]) <= int((snap or {}).get("moves") or 0): return None', "pass"),
    ("ревизия завершена — а коды её прохода ещё правятся", "db.py",
     '{"started_at": {"$nin": [None, ""]}, "finished_at": {"$exists": False},', '{"started_at": {"$nin": [None, ""]},'),
    ("отклонённое списание — как учтённое", "db.py", '"counted": (w.get("state") or "") not in ("pending", "no")})',
     '"counted": True})'),
    ("возврат удалённой — с прежней наклейкой", "db.py",
     'unset = {"was": "", "del_at": "", "del_by": "", "found": ""}', 'unset = {"was": "", "del_at": "", "del_by": ""}'),

    ("удаление склад не трогает", "stock_routes.py",
     '            if L["out"].get(oid):\n                drops.setdefault(L["pid"], []).append((L["end"], L["out"][oid]))', "            pass"),
    ("внесение заново склад не трогает", "stock_routes.py",
     'manual.setdefault(L["pid"], []).append((L["start"], L["in"]))', "pass"),
    ("приёмка удалённым кодом — не приход", "stock_routes.py",
     'came[L["pid"]] = _num((came.get(L["pid"]) or 0) + L["in"])', "pass"),
    ("удаление на нуле — «сверх остатка»", "stock_routes.py", 'ev += [(at, -q, False) for at, q in (drops.get(pid) or [])]',
     'ev += [(at, -q, True) for at, q in (drops.get(pid) or [])]'),
    ("удаление снимает и то, чего на складе нет", "stock_routes.py",
     'if await _life_held(L, o, e, scans.get((o, e["day"], code)), wos.get(code) or ()):', 'if o == L["at_end"]:'),
    ("удалённая после ревизии — всегда с нынешнего района и только", "stock_routes.py",
     '        return bool(видела and scan["verdict"] == "other" and scan["at"] and scan["at"] >= L["start"]\n'
     '                    and end > F and not any(m["from"] == o and m["at"] and m["at"] > S for m in L["moves"]))',
     "        return False"),
    ("списание согласовали после удаления — сняли дважды", "stock_routes.py",
     '    if any(w["counted"] and w["decided"] and w["decided"] >= end', '    if False and any(w["counted"] and w["decided"] and w["decided"] >= end'),
    ("удалили списанную — снялась второй раз", "stock_routes.py", 'if L["was"] in ("written", "sold"):', "if False:"),
    ("списанная, найденная ревизией, не снимается", "stock_routes.py",
     'return bool(видела and scan["verdict"] in ("written", "sold") and end > F)', "return False"),
    ("пересчитали уже без неё — а минус остался", "stock_routes.py",
     "    if end <= S:\n        return False                                 # пересчитали уже без неё\n", ""),
    ("удалили по ходу ревизии — минус и после завершения", "stock_routes.py",
     "    if end <= F:\n        return False                                 # снимок записан уже без неё (_audit_recode)\n", ""),
    ("приехавшая после пересчёта — не на складе", "stock_routes.py", 'приехала = bool(last and last["at"] and last["at"] > S)',
     "приехала = False"),
    ("пересчёт листом — бутылки в нём нет", "stock_routes.py",
     "        return True                                  # пересчёт листом: бутылка в его числе", "        return False"),
    ("встала на район по ходу ревизии — не на складе", "stock_routes.py",
     'if встала > (sp[0] if sp else e["started"]):', "if False:"),
    ("списание ждёт решения — ревизия её не держит", "stock_routes.py",
     'return any(w["wid"] in e["wait"] for w in wos)', "return False"),
    ("наклейка на ревизии — приход", "stock_routes.py", 'if L["home"] in eyes and not L["found"] and (S is None or L["start"] > S):',
     'if L["home"] in eyes and (S is None or L["start"] > S):'),
    ("внесённая до пересчёта — ещё раз приход", "stock_routes.py",
     'and not L["found"] and (S is None or L["start"] > S):', 'and not L["found"]:'),
    ("код к посчитанной бутылке после удаления — не возвращает", "stock_routes.py",
     'elif L["re_src"] != "cover" or (prev and prev["out"].get(L["home"])):', 'elif L["re_src"] != "cover":'),
    ("код к посчитанной бутылке после удаления — всегда плюс", "stock_routes.py",
     'elif L["re_src"] != "cover" or (prev and prev["out"].get(L["home"])):', "else:"),
    ("старый код пива после ревизии — коробкой", "stock_routes.py",
     'L["out"][o] = (L["in"] if o == L["home"] else 0) or L["unit"]', 'L["out"][o] = L["qty"]'),
    ("старый код пива до ревизии — полкоробкой", "stock_routes.py",
     'L["out"][o] = (L["in"] if o == L["home"] else 0) or L["unit"]', 'L["out"][o] = L["unit"]'),
    ("прошедший момент: удалённое позже — уже удалено", "stock_routes.py",
     '{**L, "end": None, "was": ""} if L["end"] and L["end"] > until else dict(L)', "dict(L)"),
    ("прошедший момент: внесённое позже — уже внесено", "stock_routes.py", "for L in chain if L[\"start\"] <= until]", "for L in chain]"),
    ("пересчитали после — а отмена задним числом", "stock_routes.py",
     "return bool(записан and at and записан > at)", "return False"),
    ("не пересчитывали — а отмена как после пересчёта", "stock_routes.py",
     "return bool(записан and at and записан > at)", "return True"),
    ("дом кода — с первого прихода", "stock_routes.py", '    снова = _aware(d.get("re_at"))\n', "    снова = None\n"),
    ("скан удалённого остаётся в проходе", "stock_routes.py",
     'n += await db.audit_scans_archive_codes(district, day, убрать, now_iso, "deleted")', "pass"),
    ("скан вернувшегося не возвращается", "stock_routes.py",
     'n += bool(await db.audit_scan_back(rec, _scan_fields(doc, district)))', "pass"),
    ("скан после удаления — тоже долой", "stock_routes.py", '        if m["at"] > снят:\n', "        if False:\n"),
    ("увезли до удаления — скан всё равно долой", "stock_routes.py",
     'elif (d.get("district") or "") == district or (m.get("verdict") == "other" and not уехал(d, m["at"])):', "else:"),
    ("стёртый отменой код — скан с прежней позицией", "stock_routes.py",
     'if code in marks and marks[code].get("verdict") != "alien" and not await db.qr_get(code):', "if False:"),
    ("ревизии об удалении и возврате не узнают", "stock_routes.py",
     "            await _audit_recode(где, ключ, [code])\n            await _audit_refresh_alien(где, ключ, a, [code])", "            pass"),
    ("вернули код, который камера видела неизвестным, — ждёт листа", "stock_routes.py",
     "            await _audit_refresh_alien(где, ключ, a, [code])", "            pass"),
    ("внесённый заново приёмочный код — не «внесли руками»", "stock_routes.py",
     'return (doc.get("re_src") if doc.get("re_at") else doc.get("src")) == "new"', 'return doc.get("src") == "new"'),
    ("возврат снятого — наклейка, а не плюс", "stock_routes.py",
     'return len(ряд) > 1 and ряд[-1]["back"] and bool(ряд[-2]["out"])', "return False"),
    ("внесли на другой район, привезли под камеру — наклейка", "stock_routes.py",
     'if not _in_audit(когда, a) or где != (a.get("district") or ""):', "if not _in_audit(когда, a):"),
    ("ревизия отматывает переезд удалённой", "stock_routes.py", 'мимо |= {m["tid"] for m in L["moves"] if m["tid"]}', "pass"),
    ("ревизия отматывает приход удалённой", "stock_routes.py",
     'if L["home"] == district and L["in"] and not снята and L["start"] > since:',
     'if L["home"] == district and L["in"] and L["start"] > since:'),
    ("ревизия не знает прихода внесённых заново", "stock_routes.py",
     'return sorted(await db.income_codes(district, since) + приход, key=lambda c: c["at"]), мимо',
     "return await db.income_codes(district, since), мимо"),
    ("ревизия ждёт удалённую, чьё списание на решении", "stock_routes.py",
     'if r["qty"] <= 0 or any(L["out"].get(district) and L["start"] <= r["at"] <= L["end"]\n'
     '                                for L in снятые.get(r["code"]) or ()):', 'if r["qty"] <= 0:'),
    ("возобновили — сканы удалённых на месте", "stock_routes.py",
     "        await _audit_recode(district, day)\n        base_drop()\n        log.info(f\"[audit] {district} {day}: возобновлена",
     "        base_drop()\n        log.info(f\"[audit] {district} {day}: возобновлена"),
    ("наклейка: минус ещё вычтен — а возврат без плюса", "stock_routes.py",
     '        if было.get("out"):\n            return None\n', ""),
    ("наклейка, убранная и внесённая снова, — приход", "stock_routes.py",
     'if наклейка.get("district") == district and any(', "if False and any("),
    ("наклейка позапрошлой ревизии — в её снимок", "stock_routes.py",
     'if fin and str((await db.get_last_stock_count(district, before_day=None) or {}).get("day") or "") != day:', "if False:"),
    ("лента: удаление ниже нуля", "stock_routes.py", 'if nb < 0 and e["kind"] == "drop":', "if False:"),
    ("лента: приёмка удалённого кода не видна", "stock_routes.py", 'жизни.append({**было, "_at": at})', "pass"),
    ("лента: внесение заново — без плюса", "stock_routes.py", 'kind="back", at=at, qty=было["in"]', 'kind="back", at=at, qty=0.0'),
    ("лента: удаление — без минуса", "stock_routes.py", 'qty=-float(было["out"].get(o) or 0)', "qty=0.0"),
    ("лента: под нынешним названием", "stock_routes.py", 'if L["pid"] != pid:\n                    continue\n                for at, чем',
     'if ряд[-1]["pid"] != pid:\n                    continue\n                for at, чем'),

    ("ответ на удаление — без остатка", "qr_routes.py",
     'склад = {"code": OFFICE_CODES.get(район, ""), "was": было, "now": стало}', "pass"),
    ("ревизии об удалении не узнают", "qr_routes.py",
     '    район, pid = doc.get("district") or "", doc.get("product_id") or ""\n    await _st.audit_code_sync(code)',
     '    район, pid = doc.get("district") or "", doc.get("product_id") or ""'),
    ("ревизии об отмене удаления не узнают", "qr_routes.py",
     "        _drop_forget(me, code)\n        await _st.audit_code_sync(code)", "        _drop_forget(me, code)"),
    ("отмена удаления после ревизии — задним числом", "qr_routes.py",
     'and await _st.counted_since(район, old.get("del_at"))):', "and False):"),
    ("отмена внесения после ревизии — запись стирается", "qr_routes.py", "drop_by=me if позже else None)", "drop_by=None)"),
    ("письмо — без остатка", "qr_routes.py", '"off": round(было - стало, 2) if склад else None})', '"off": None})'),
    ("возвращённая остаётся в письме", "qr_routes.py", "        _drop_forget(me, code)\n", ""),

    ("убрали из приёмки — прежняя история стёрта", "supply_routes.py",
     "    if await db.qr_reuse_undo(code):\n        await _recoded(code)\n    else:\n        await db.qr_remove(code)\n"
     "    now = datetime.now(timezone.utc)", "    await db.qr_remove(code)\n    now = datetime.now(timezone.utc)"),
    ("ревизии о занятом приёмкой коде не узнают", "supply_routes.py",
     "        await _st.audit_code_sync(code)", "        pass"),

    ("остаток — наоборот", "страница", "`${fmtQty(s.was)} → ${fmtQty(s.now)}`", "`${fmtQty(s.now)} → ${fmtQty(s.was)}`"),
    ("«не числилась» не говорится", "страница", "return +s.now < +s.was ? `${fmtQty(s.was)} → ${fmtQty(s.now)}` : 'на складе не числилась';",
     "return `${fmtQty(s.was)} → ${fmtQty(s.now)}`;"),
    ("вспышка — всегда «со склада»", "страница", "if(s && +s.now >= +s.was) qrFlash('dup', 'на складе не числилась');\n    else ", ""),
    ("в строке остатка нет", "страница", "qrDelStock(r)].filter(Boolean).join(' · ') : raw;", "''].filter(Boolean).join(' · ') : raw;"),
    ("вернули — а у следующих остаток прежний", "страница", "    if(d > 0) QDEL_ROWS.slice(0, i)", "    if(d < 0) QDEL_ROWS.slice(0, i)"),
    ("вернули — остаток сдвинут и у другой позиции", "страница", "if(x.stock && x.pid === row.pid && x.district === row.district)",
     "if(x.stock && x.district === row.district)"),
    ("вернули — остаток сдвинут и на другом районе", "страница", "if(x.stock && x.pid === row.pid && x.district === row.district)",
     "if(x.stock && x.pid === row.pid)"),
    ("сервер не вернул — а строка пропала", "страница", "if(r && r.ok === false){ _toast('Не удалось вернуть'); return; }\n    // Бутылка снова",
     "// Бутылка снова"),
    ("в карточке остатка нет", "страница", "    _siRow('Остаток', escS(qrDelStock(r))),\n", ""),
)
ДОЛЕЙ = max(2, min(8, (os.cpu_count() or 4) - 2))


def _процесс(**env):
    """Тихий прогон в своём процессе: {пунктов, провалы}."""
    r = subprocess.run([sys.executable, os.path.abspath(__file__)], capture_output=True, text=True, timeout=300,
                       env={**os.environ, **env})
    try:
        return json.loads(r.stdout.splitlines()[-1])
    except (IndexError, ValueError):
        return {"пунктов": 0, "провалы": [f"упал: процесс кончился без ответа: {(r.stderr or r.stdout)[-300:]}"]}


def _испорченный(папка, порча):
    """Прогон с одним испорченным файлом: сценарии, а не поймали они — случайные истории."""
    имя, файл, было, стало, *раз = порча
    путь = os.path.join(ROOT, *(("owner", "index.html") if файл == "страница" else (файл,)))
    txt = open(путь, encoding="utf-8").read()
    if txt.count(было) != (раз[0] if раз else 1):
        return имя, None, f"образец встречается {txt.count(было)} раз"
    txt = txt.replace(было, стало)
    где = tempfile.mkdtemp(dir=папка)
    цель = os.path.join(где, "index.html" if файл == "страница" else файл)
    with open(цель, "w", encoding="utf-8") as f: f.write(txt)
    if файл == "страница":
        return имя, _процесс(DROP_QUIET="1", DROP_PAGE=цель), ""
    try:
        compile(txt, файл, "exec")
    except SyntaxError as e:
        return имя, None, f"испорченный код не разбирается: {e}"
    os.symlink(os.path.join(ROOT, "catalog.json"), os.path.join(где, "catalog.json"))
    return имя, _процесс(DROP_QUIET="1", DROP_PATCH=где), ""


def порчи():
    шапка(f"── З. чуткость: {len(ПОРЧИ)} порч, долями по {ДОЛЕЙ} ──────────────────────")
    with tempfile.TemporaryDirectory() as папка, ThreadPoolExecutor(ДОЛЕЙ) as ex:
        for имя, о, беда in ex.map(lambda p: _испорченный(папка, p), ПОРЧИ):
            if о is None:
                eq(f"З порча годится: {имя}", беда, "")
                continue
            пунктом = [f for f in о["провалы"] if not f.startswith("упал")]
            eq(f"З поймана ({len(пунктом)}): {имя}", bool(пунктом) or о["провалы"][:2], True)
    о = _процесс(DROP_QUIET="1")
    eq("З без порчи — чисто", о["провалы"], [])


async def main():
    if os.environ.get("DROP_SEED_RANGE"):                    # доля зёрен в своём процессе
        ТИХО[0] = True
        await зёрна(*map(int, os.environ["DROP_SEED_RANGE"].split("-")))
        print(json.dumps({"пунктов": ПУНКТОВ[0], "провалы": FAIL}, ensure_ascii=False))
        return 1 if FAIL else 0
    if os.environ.get("DROP_QUIET"):                         # прогон испорченной копии
        ТИХО[0] = True
        await сценарии()
        if not FAIL:
            await зёрна(0, 40, до_первого=True)
        print(json.dumps({"пунктов": ПУНКТОВ[0], "провалы": FAIL}, ensure_ascii=False))
        return 1 if FAIL else 0
    await сценарии()
    n = int(os.environ.get("DROP_SEEDS") or 240)
    шапка(f"── Ж. случайная жизнь пяти районов: {n} историй ───────────────────")
    шагом = -(-n // ДОЛЕЙ)
    with ThreadPoolExecutor(ДОЛЕЙ) as ex:
        for о in ex.map(lambda a: _процесс(DROP_SEED_RANGE=f"{a}-{min(n, a + шагом)}"), range(0, n, шагом)):
            ПУНКТОВ[0] += о["пунктов"]
            for f in о["провалы"]:
                eq(f, False, True)
    eq(f"Ж склад, ревизии и ленты сошлись после каждого шага во всех {n}", [f for f in FAIL if "зерно" in f], [])
    if "--без-порч" not in sys.argv[1:] and not FAIL:
        порчи()
    print(f"\nИТОГ: {'все прошли' if not FAIL else f'провалено {len(FAIL)}: {FAIL[:12]}'} — пунктов {ПУНКТОВ[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
