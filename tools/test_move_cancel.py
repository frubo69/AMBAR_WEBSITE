"""Снять начатое перемещение из STAR — отсканированное возвращается отдающему.

31 дек 2026: оператор завёл B1 → B5 на 19 единиц, где одной позиции было 9
вместо 6; водитель отсканировал 16 и дальше не мог. «Снять заявку района» только
помечала задачу: бутылки оставались за B5, и новая заявка их не принимала —
«уже отдали». Возвращали скриптом на сервере, второй раз за месяц.

Настоящие ручки STAR и водителя (aiohttp), приёмка сканом, списания, ревизия и
расчёт склада на базе в памяти; время — своё, по минуте на шаг.

  А. Тот самый случай ручками: окно, снятие, новая заявка теми же бутылками,
     история, повторное нажатие.
  Б. Кто принял и кто отдавал: принятое по одной и целиком, неровно, несколько
     отдающих, старший, вся заявка, прежний запрет оператору.
  Т. Бутылка с тех пор ушла: продали, списали, отдали охране, увезли, убрали из
     реестра, внесли заново; сканы, сделанные до 31 дек 2026.
  Г. В ту же секунду: скан, приём, второй старший, списание, увоз; всё разом
     вразнобой; обрыв на каждой записи в базу; медленная база.
  В. Ревизия между сканом и снятием — у отдающего, у получателя, у обоих,
     завершённая и идущая: склад — как в той же истории без перемещения
     (CANCEL_ALL=1 — все 1040 сочетаний).
  Д. Экран STAR и оператора (функции страниц в node на настоящих ответах): окно,
     итог, карточка, история.
  Е. Чуткость: каждую порчу ловит провал пункта.

    python3 tools/test_move_cancel.py [--без-порч]
"""
import asyncio, hashlib, hmac, itertools, json, os, random, subprocess, sys, tempfile, time
from datetime import datetime as _Дата, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
if os.environ.get("CANCEL_PATCH"):                     # прогон испорченной копии (Е)
    sys.path.insert(0, os.environ["CANCEL_PATCH"])
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ["AMBAR_OWNER_IDS"] = "1"
import logging; logging.disable(logging.CRITICAL)                # noqa: E402
from types import SimpleNamespace                                # noqa: E402
from aiohttp import web                                          # noqa: E402
from aiohttp.test_utils import TestClient, TestServer, make_mocked_request   # noqa: E402
from mongomock_motor import AsyncCursor, AsyncMongoMockClient, AsyncMongoMockCollection   # noqa: E402
import db, owner_auth, owner_routes                              # noqa: E402
import config_staff as staff                                     # noqa: E402
import driver_routes as DR, move_routes as MV                    # noqa: E402
import qr_routes as QR, stock_routes as SR, supply_routes as SUP # noqa: E402

U = timezone.utc
НАЧАЛО = _Дата(2026, 12, 1, 6, 5, tzinfo=U)
ЧАСЫ, ТИК = [НАЧАЛО], [timedelta(0)]                   # ТИК — на сколько уходит время от каждого взгляда на часы
ДЕНЬ = "2026-12-01"


class _Вид(type):
    def __instancecheck__(cls, x): return isinstance(x, _Дата)


class Часы(_Дата, metaclass=_Вид):
    """Свои часы: каждый шаг сценария — минутой позже."""
    @classmethod
    def now(cls, tz=None):
        ЧАСЫ[0] += ТИК[0]
        return ЧАСЫ[0].astimezone(tz) if tz else ЧАСЫ[0].replace(tzinfo=None)


for _m in (db, SR, QR, SUP, MV):
    _m.datetime = Часы
SR._biz_day = lambda *a, **k: ДЕНЬ
owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)


async def _тихо(*a, **k): return None
SR.backdate = SimpleNamespace(notify=_тихо)
SR._writeoff_comp_tell = _тихо
owner_routes.notify_owners_force = owner_routes.notify_owners = _тихо
B1, B2, B3, B4, B5 = "jvc", "bbay", "silicon", "alguses", "tecom"
КОД = {B1: "B1", B2: "B2", B3: "B3", B4: "B4", B5: "B5"}
MV.OFFICE_NAMES = {o: "Район " + k[1] for o, k in КОД.items()}
ВИНО, ВИСКИ, ВОДКА, ПИВО = "p105", "p13", "p1", "p31"
ТОКЕН = "123456:TEST"
DR.DRIVER_BOT_TOKEN = ТОКЕН
ЛЮДИ = {101: ("Водитель B1", B1), 102: ("Второй B1", B1), 105: ("Водитель B5", B5), 103: ("Водитель B3", B3),
        104: ("Водитель B4", B4)}
staff.sync = _тихо
staff.driver_by_tg = lambda uid: {"name": ЛЮДИ[uid][0], "district": ЛЮДИ[uid][1]} if uid in ЛЮДИ else None
staff.test_driver = lambda uid, force=False: None
FAIL, ПУНКТОВ, ТИХО = [], [0], [bool(os.environ.get("CANCEL_QUIET"))]


class Хватит(BaseException):
    """Порчу уже поймали — дальше не идём."""


def eq(имя, дали, ждём):
    ПУНКТОВ[0] += 1
    ок = дали == ждём
    if not ок:
        FAIL.append(имя)
        if ТИХО[0] and os.environ.get("CANCEL_PARTS"):
            raise Хватит
    if not ТИХО[0]:
        print(("  ok  " if ок else "  FAIL") + f" {имя}" + ("" if ок else f": {дали!r} ≠ {ждём!r}"), flush=True)
    return ок


def шапка(s):
    if not ТИХО[0]:
        print(s, flush=True)


def ч(v):
    v = float(v or 0)
    return int(v) if v == int(v) else v


def подпись(uid):
    """initData так, как его подписывает телеграм."""
    pairs = {"auth_date": str(int(time.time())), "query_id": "q",
             "user": json.dumps({"id": uid, "first_name": "x"}, separators=(",", ":"))}
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", ТОКЕН.encode(), hashlib.sha256).digest()
    pairs["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(pairs)


class Мир:
    """Чистая база, настоящие ручки и действия людей. едет = False — та же
    история без перемещения: сканы и снятие пропускаются, время идёт так же."""
    _n = 0

    def __init__(self, едет=True):
        self.едет = едет

    async def __aenter__(self):
        Мир._n += 1
        db._db = AsyncMongoMockClient()[f"cancel_{os.getpid()}_{Мир._n}"]
        ЧАСЫ[0] = НАЧАЛО
        SR.base_drop(); SR._BASE_AT.clear()
        app = web.Application(); DR.setup(app); SUP.setup(app); QR.setup(app)
        self.cl = TestClient(TestServer(app)); await self.cl.start_server()
        return self

    async def __aexit__(self, *a):
        for st in QR._DROPS.values():
            if st.get("task"): st["task"].cancel()
        QR._DROPS.clear()
        await self.cl.close()

    def шаг(self, минут=1):
        ЧАСЫ[0] += timedelta(minutes=минут)

    async def star(self, method, path, body=None):
        r = await self.cl.request(method, path, json=body, headers={"Authorization": "tma 1"})
        return await r.json() if r.status < 500 else {"ok": False, "error": r.status}

    async def drv(self, uid, method, path, body=None):
        r = await self.cl.request(method, path, json=body, headers={"Authorization": "tma " + подпись(uid)})
        return await r.json()

    # ── полки
    async def лист(self, oid, строки, коды=None, at=None, день="2026-11-30"):
        """Пересчёт листом и наклейки на том, что посчитали: {позиция: [коды]}."""
        at = at or _Дата(2026, 12, 1, 5, 0, tzinfo=U)
        await db.save_stock_count(oid, день, {
            "district": oid, "day": день, "counted_at": at.isoformat(), "first_time": False, "counted_by": 0,
            "lines": [{"id": p, "name": p, "price": 100, "unit": SR._unit(SR._catalog()[p]), "actual": q,
                       "counted": True} for p, q in строки.items()]})
        await self.наклейки(oid, коды or {})
        SR.base_drop()

    async def наклейки(self, oid, коды):
        for pid, ряд in коды.items():
            for c in ряд:
                await db._db.qr_codes.insert_one({
                    "_id": c, "status": "active", "product_id": pid, "product_name": SR._catalog()[pid]["name"],
                    "district": oid, "origin": oid, "src": "cover", "qty": SR.code_qty(SR._catalog()[pid]),
                    "at": _Дата(2026, 12, 1, 4, 0, tzinfo=U)})

    async def склад(self, oid, *pids):
        SR.base_drop()
        b = (await SR._base_calc(ДЕНЬ, norms=False))[oid]["have_exact"]
        ряд = tuple(ч(b.get(p)) for p in pids)
        return ряд[0] if len(ряд) == 1 else ряд

    async def весь_склад(self):
        SR.base_drop()
        b = await SR._base_calc(ДЕНЬ, norms=False)
        return {КОД[o]: {p: ч(q) for p, q in sorted(x["have_exact"].items()) if q} for o, x in b.items()
                if any(x["have_exact"].values())}

    async def ручка(self, h, path):
        """GET-ручка склада: в этом приложении её нет, зовём саму, без проверки входа."""
        while hasattr(h, "__wrapped__"): h = h.__wrapped__
        return json.loads((await h(make_mocked_request("GET", path))).body)

    async def лента(self, oid, pid):
        """Лента позиции сходится: начало и события дают остаток склада."""
        self.шаг()                                       # окно ленты — до этой минуты, не включая её
        x = (await self.ручка(SR.handle_flow, f"/api/owner/stock/flow?day={ДЕНЬ}&product={pid}&district={oid}"))["districts"][0]
        итог = x["open"] + sum(e["qty"] for e in x["events"] if e["kind"] != "rescan")
        return ч(итог) == ч(x["close"]) == await self.склад(oid, pid), [
            (e["kind"], e.get("ref"), ч(e["qty"])) for e in x["events"] if e["kind"].startswith("move")]

    async def где(self, *коды):
        """На каком районе числится каждый код."""
        return " ".join([КОД.get(((await db.qr_get(c)) or {}).get("district"), "—") for c in коды])

    # ── перемещение
    async def заявка(self, *строки):
        """(откуда, куда, позиция, сколько) … → номер заявки."""
        self.шаг()
        if not self.едет:
            return ""
        r = await MV.create([{"from": f, "to": t, "id": p, "qty": q} for f, t, p, q in строки], "Старший")
        assert r["ok"], r
        return r["move_id"]

    async def отдать(self, mid, dst, *коды, uid=101):
        """Водитель отдающего сканирует — настоящей ручкой."""
        out = []
        for c in коды:
            self.шаг()
            if self.едет:
                out.append((await self.drv(uid, "POST", f"/api/driver/move/{mid}/scan",
                                           {"district": dst, "code": c})).get("verdict"))
        return " ".join(str(x) for x in out)

    async def принять(self, mid, dst, src, *коды):
        """Получатель сверяет сканом то, что ему отдали."""
        out = []
        for c in коды:
            self.шаг()
            out.append((await MV.receive(mid, dst, src, c, "Водитель B5", 105, dst)).get("verdict"))
        return " ".join(str(x) for x in out)

    async def снять(self, mid, dst, dry=False, шаг=True, **ещё):
        if шаг:
            self.шаг()
        if not self.едет:
            return {}
        if dry:
            return await self.star("GET", f"/api/owner/move/{mid}/cancel/plan?district={dst}")
        return await self.star("POST", f"/api/owner/move/{mid}/cancel", {"district": dst, "as": "Старший", **ещё})

    async def live(self, mid, dst):
        return next((t for t in (await self.star("GET", "/api/owner/move/live"))["tasks"]
                     if t["move_id"] == mid and t["district"] == dst), None)

    async def история(self):
        """{район: (привезли, [передачи])}"""
        return {r["code"]: (r["qty"], r["pairs"]) for r in
                (await self.star("GET", "/api/owner/move/history?days=30"))["districts"]}

    async def задача(self, mid, dst):
        return ((await db.move_order_get(mid)) or {}).get("tasks", {}).get(dst) or {}

    async def книга(self, mid=None):
        """Строки книги переездов: (откуда, куда, код, обратно ли)."""
        return [(КОД.get(r.get("from"), ""), КОД.get(r.get("to"), ""), r.get("code") or "", bool(r.get("move_back")))
                for r in await db._db.stock_transfers.find({}).sort("at", 1).to_list(length=1000)]

    # ── что ещё бывает с бутылками
    async def продать(self, oid, pid, n=1):
        self.шаг()
        at = ЧАСЫ[0].astimezone(U).replace(tzinfo=None).isoformat()
        пиво = SR._unit(SR._catalog()[pid]) > 1
        await db._db.orders.insert_one({
            "order_id": f"O{ЧАСЫ[0].timestamp():.0f}", "status": "delivered", "office_id": oid, "stock_office": oid,
            "driver": "Водитель", "timestamp": at, "accepted_at": at, "delivered_at": at,
            "items": [{"id": pid, "qty": n, "price": 100, **({"pcs": 12} if пиво else {})}]})
        SR.base_drop()

    async def списать(self, code):
        """Водитель списал бутылку сканом — ждёт решения старшего."""
        self.шаг()
        d = await db.qr_get(code)
        wid = await db.writeoff_add({
            "at": ЧАСЫ[0], "day": ДЕНЬ, "item": d["product_id"], "thumb": "", "name": d["product_id"],
            "qty": SR.code_units(d, SR._catalog()[d["product_id"]]), "kind": "бой", "note": "",
            "district": d["district"], "by": "Водитель", "by_id": 201, "code": code, "label": ""}, b"")
        SR.base_drop()
        return wid

    async def решить(self, wid, ok=True):
        self.шаг()
        doc = await db.writeoff_decide(wid, ok, 1, "Старший")
        if doc and ok:
            await SR.writeoff_snapshot(doc)
        SR.base_drop()

    async def _qr(self, path, body):
        self.шаг()
        return await self.star("POST", path, body)

    async def удалить(self, code): return await self._qr("/api/owner/qr/drop", {"code": code, "as": "Старший"})
    async def внести(self, code, pid, oid):
        return await self._qr("/api/owner/qr/scan", {"code": code, "product_id": pid, "district": oid,
                                                     "mode": "new", "as": "Старший"})
    async def везти(self, code, oid):
        self.шаг(); return (await SR.move_by_code(code, oid, 1, "Старший"))["verdict"]

    # ── ревизия
    async def начать(self, oid):
        self.шаг()
        ключ = await SR.audit_now(oid)
        a = await db.audit_get(oid, ключ) or {}
        if a.get("finished_at"):
            return (await SR.audit_restart(oid, ключ, 1, "Старший"))[1]["day"]
        st, r = await SR.audit_start(oid, ключ, 1, "Старший")
        assert st == 200, r
        return ключ
    async def камера(self, oid, ключ, *коды):
        for c in коды:
            self.шаг(); await SR.audit_scan(oid, ключ, c, 1, "Старший")
    async def завершить(self, oid, ключ):
        self.шаг(); st, r = await SR.audit_finish(oid, ключ, 1, "Старший")
        assert st == 200, r
        return разошлось(await db.audit_get(oid, ключ))


def разошлось(a):
    """Недостача (+) и излишек (−) завершённой ревизии по позициям."""
    out = {l["id"]: ч(l["qty"]) for l in (a.get("short") or {}).get("lines") or []}
    out.update({l["id"]: -ч(l["qty"]) for l in (a.get("over") or {}).get("lines") or []})
    return out


# ── В. ревизия между сканом и снятием ──────────────────────────────────────
# Фазы: 1 — до скана отдающего, 2 — между сканом и снятием, 3 — после снятия.
# Ревизия района — (начата, свои: первый и последний скан, везомая под камерой,
# завершена); везомую камера может и не увидеть (0).
def _ревизии(отдающий: bool) -> list:
    out = []
    for s, f in ((1, 2), (1, 3), (2, 2), (2, 3)):
        for a, b in itertools.combinations_with_replacement(range(s, f + 1), 2):
            for x in ((*range(s, f + 1), 0) if отдающий else (0, 2)):
                # Стоит на полке отдающего до скана и после снятия: пока там
                # считали позицию, камера её не пропустит.
                if отдающий and not x and (b == 1 or a == 3):
                    continue
                out.append((s, a, b, x, f))
    return out


async def _история(едет: bool, рев: dict, нет_кода=(1, 1)) -> tuple:
    """Две бутылки B1 → B5, перемещение сняли; по пути — ревизии рев
    ({район: ревизия}). Ответ: (склад, что разошлось в следующих ревизиях, не
    сдвинули ли они склад, что разошлось в самих рев, сходятся ли ленты)."""
    свои, везут = {B1: ["a1", "a2"], B5: ["e1", "e2"]}, ["m1", "m2"]
    ключи, итоги = {}, {}
    async with Мир(едет) as м:
        await м.лист(B1, {ВИНО: 4 + нет_кода[0], ВИСКИ: 2}, {ВИНО: свои[B1] + везут, ВИСКИ: ["w1", "w2"]})
        await м.лист(B5, {ВИНО: 2 + нет_кода[1]}, {ВИНО: свои[B5]})
        mid = await м.заявка((B1, B5, ВИНО, 3))
        for фаза in (1, 2, 3):
            for oid, (s, a, b, x, f) in рев.items():
                if фаза == s:
                    ключи[oid] = await м.начать(oid)
                видно = [c for c, где in zip(свои[oid], (a, b)) if где == фаза]
                # Никуда не ездила — стоит у отдающего, и камера её видит.
                когда = x if едет or oid == B5 else x or b
                if когда == фаза and (едет or oid == B1):
                    видно += везут
                if oid == B1 and фаза == s:
                    видно += ["w1", "w2"]
                await м.камера(oid, ключи.get(oid), *видно)
                for _ in range(8 - len(видно)): м.шаг()
                if фаза == f:
                    итоги[КОД[oid]] = await м.завершить(oid, ключи[oid])
            if фаза == 1:
                await м.отдать(mid, B5, *везут)
            elif фаза == 2:
                r = await м.снять(mid, B5)
                if едет:
                    assert r["sources"][0]["back"] == 2 and not r["sources"][0]["back_left"], r
        склад = await м.весь_склад()
        ленты = [(await м.лента(o, ВИНО))[0] for o in (B1, B5)]
        # Следующая ревизия видит полку как есть: снятое перемещение не должно
        # всплыть в ней ни недостачей, ни излишком.
        потом = {}
        for oid, полка in ((B1, свои[B1] + везут + ["w1", "w2"]), (B5, свои[B5])):
            ключ = await м.начать(oid)
            await м.камера(oid, ключ, *полка)
            потом[КОД[oid]] = await м.завершить(oid, ключ)
        return склад, {k: v for k, v in потом.items() if v}, await м.весь_склад() == склад, итоги, ленты


# Дальше — сценарии. Общее правило для каждого: окно (dry) обещает ровно то, что
# выйдет, и само ничего не двигает.
def итог(r):
    """Ответ ручки коротко: {откуда: (вернулось, {причина: сколько})}."""
    if not r.get("ok"):
        return r.get("error")
    return {s["code"]: (s["back"], {" ".join(filter(None, (l["why"], l.get("at")))): l["qty"] for l in s["back_left"]})
            for s in r["sources"]}


async def снимок(м):
    """Всё, что снятие могло бы тронуть: склад, книга, реестр, задачи."""
    return (await м.весь_склад(), await м.книга(),
            {d["_id"]: (d.get("district"), d.get("status"), len(d.get("moves") or []))
             async for d in db._db.qr_codes.find({})},
            json.dumps([d async for d in db._db.move_orders.find({})], default=str, sort_keys=True))


async def сняли(имя, м, mid, dst, ждём, склад=None, где=None):
    """Окно, снятие, склад {район: {позиция: сколько}} и где лежат коды."""
    до = await снимок(м)
    окно = await м.снять(mid, dst, dry=True)
    eq(f"{имя}: окно обещает", итог(окно), ждём)
    eq(f"{имя}: окно ничего не двигает", await снимок(м) == до, True)
    r = await м.снять(mid, dst)
    eq(f"{имя}: вышло то же", (итог(r), r.get("back_run")), (ждём, False))
    дано = {КОД[o]: sum(float(l["got"]) for l in (await м.задача(mid, dst))["lines"] if l["from"] == o)
            for o in {l["from"] for l in (await м.задача(mid, dst))["lines"]}}
    eq(f"{имя}: вернулось и нет — вместе всё отданное",
       {k: ч(b + sum(l.values())) for k, (b, l) in итог(r).items()}, {k: ч(v) for k, v in дано.items()})
    eq(f"{имя}: по позициям — те же числа",
       all(ч(sum(l["qty"] for l in s["back_lines"])) == ч(s["back"])
           and all(ч(sum(x["qty"] for x in l["lines"])) == ч(l["qty"]) for l in s["back_left"]) for s in r["sources"]), True)
    for oid, строки in (склад or {}).items():
        eq(f"{имя}: склад {КОД[oid]}", {p: await м.склад(oid, p) for p in строки}, строки)
    for коды, районы in (где or {}).items():
        eq(f"{имя}: {коды} — на", await м.где(*коды.split()), районы)
    return r


# ── А. тот самый случай ────────────────────────────────────────────────────
async def часть_а():
    шапка("── А. 31 декабря ручками ─────────────────────────────────────────")
    ряд = {ВИНО: [f"v{i}" for i in range(9)], ВИСКИ: [f"w{i}" for i in range(6)],
           ВОДКА: [f"d{i}" for i in range(6)], ПИВО: [f"b{i}" for i in range(10)]}
    отдали = ряд[ВИНО][:6] + ряд[ВИСКИ][:4] + ряд[ВОДКА][:4] + ряд[ПИВО][:4]
    async with Мир() as м:
        await м.лист(B1, {ВИНО: 9, ВИСКИ: 6, ВОДКА: 6, ПИВО: 5}, ряд)
        await м.лист(B5, {ВИСКИ: 1, ПИВО: 1}, {ВИСКИ: ["x1"]})
        было = await м.весь_склад()
        mid = await м.заявка((B1, B5, ВИНО, 9), (B1, B5, ВИСКИ, 4), (B1, B5, ВОДКА, 4), (B1, B5, ПИВО, 2))
        eq("А водитель отсканировал 16 единиц из 19", await м.отдать(mid, B5, *отдали), " ".join(["ok"] * 18))
        t = await м.live(mid, B5)
        eq("А в STAR — отдают 16 из 19", (t["status"], t["got"], t["need"], t["back"], t["back_run"]),
           ("live", 16, 19, 0, False))
        eq("А по нынешней заявке те же бутылки ещё раз — «уже отдали»", await м.отдать(mid, B5, "v0"), "given")
        r = await сняли("А", м, mid, B5, {"B1": (16, {})}, где={" ".join(отдали): " ".join(["B1"] * 18)})
        eq("А в ответе — чего сколько вернулось",
           {l["id"]: (l["qty"], l["unit"]) for l in r["sources"][0]["back_lines"]},
           {ВИНО: (6, 1), ВИСКИ: (4, 1), ВОДКА: (4, 1), ПИВО: (2, 24)})
        eq("А куда везли", (r["to"], r["to_code"]), (B5, "B5"))
        eq("А склад — как до перемещения", await м.весь_склад(), было)
        eq("А книга переездов пуста", await м.книга(), [])
        t = await м.live(mid, B5)
        eq("А в списке — снято, вернулось 16 из 16",
           (t["status"], t["back"], t["got"], t["back_run"], [(s["status"], s["back"], s["back_left"]) for s in t["sources"]]),
           ("cancelled", 16, 16, False, [("cancelled", 16, [])]))
        eq("А заявка закрыта", (await db.move_order_get(mid))["status"], "done")
        eq("А … и в «открытых» её нет", mid in {d["_id"] for d in await db.move_orders_open()}, False)
        привезли, пары = (await м.история())["B5"]
        eq("А в истории район не «привезли 16»", (привезли, [(p["status"], p["got"], p["back"]) for p in пары]),
           (0, [("cancelled", 16, 16)]))
        з = await м.задача(mid, B5)
        eq("А записано, кто снял", з["cancelled_by"], {"name": "Старший", "id": 1})
        наружу = json.dumps([await м.star("GET", "/api/owner/move/live"), await м.star("GET", "/api/owner/move/history"), r],
                            ensure_ascii=False)
        eq("А … наружу его номер не уходит", "cancelled_by" in наружу, False)
        до = await снимок(м)
        eq("А нажали второй раз — тот же ответ", итог(await м.снять(mid, B5)), {"B1": (16, {})})
        eq("А … и ничего не сдвинулось", await снимок(м) == до, True)
        eq("А окно по снятой — «уже снято»", (await м.снять(mid, B5, dry=True)).get("error"), "cancelled")
        eq("А скан по снятой — «закрыта»", await м.отдать(mid, B5, "v0"), "gone")
        # Новая заявка теми же бутылками.
        m2 = await м.заявка((B1, B5, ВИНО, 6), (B1, B5, ВИСКИ, 4), (B1, B5, ВОДКА, 4), (B1, B5, ПИВО, 2))
        eq("А новая заявка принимает те же бутылки", await м.отдать(m2, B5, *отдали), " ".join(["ok"] * 18))
        eq("А … получатель их принял", await м.принять(m2, B5, B1, *отдали), " ".join(["ok"] * 18))
        eq("А склад — как после одного перемещения",
           ((await м.склад(B1, ВИНО, ВИСКИ, ВОДКА, ПИВО)), (await м.склад(B5, ВИНО, ВИСКИ, ВОДКА, ПИВО))),
           ((3, 2, 2, 3), (6, 5, 4, 3)))
        привезли, пары = (await м.история())["B5"]
        eq("А в истории привезли 16, а не 32", (привезли, sorted(p["status"] for p in пары)), (16, ["cancelled", "done"]))
        до = await снимок(м)
        eq("А прежнюю снять ещё раз — ответ тот же, а бутылки уже не её", (итог(await м.снять(mid, B5)), await снимок(м) == до),
           ({"B1": (16, {})}, True))
        eq("А принятую заявку снять нельзя", (await м.снять(m2, B5)).get("error"), "done")
        eq("А … и окна у неё нет", (await м.снять(m2, B5, dry=True)).get("error"), "done")
        eq("А чужой район и чужая заявка", ((await м.снять(m2, B4)).get("error"), (await м.снять("MV0", B5)).get("error")),
           ("gone", "gone"))
        eq("А … склад на месте", await снимок(м) == до, True)
        for o in (B1, B5):
            eq(f"А лента вина {КОД[o]} сходится, снятого в ней нет", await м.лента(o, ВИНО),
               (True, [("move_out" if o == B1 else "move_in", "B5" if o == B1 else "B1", -1 if o == B1 else 1)] * 6))


# ── Б. что не возвращается ─────────────────────────────────────────────────
async def полки(м):
    """B1: вино 6 и пиво 4; B5: вино 2; B3: вино 3 и виски 2; B4: водка 2 — всё под наклейками."""
    await м.лист(B1, {ВИНО: 6, ПИВО: 4}, {ВИНО: [f"v{i}" for i in range(1, 7)], ПИВО: [f"b{i}" for i in range(1, 9)]})
    await м.лист(B5, {ВИНО: 2}, {ВИНО: ["t1", "t2"]})
    await м.лист(B3, {ВИНО: 3, ВИСКИ: 2}, {ВИНО: ["s1", "s2", "s3"], ВИСКИ: ["k1", "k2"]})
    await м.лист(B4, {ВОДКА: 2}, {ВОДКА: ["z1", "z2"]})


async def часть_б():
    шапка("── Б. кто принял, кто отдавал ────────────────────────────────────")
    async with Мир() as м:
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 3))
        await м.отдать(mid, B5, "v1", "v2", "v3")
        eq("Б получатель отсканировал одну", await м.принять(mid, B5, B1, "v2"), "ok")
        await сняли("Б принятая сканом остаётся", м, mid, B5, {"B1": (2, {"recv": 1})},
                    {B1: {ВИНО: 5}, B5: {ВИНО: 3}}, {"v1 v2 v3": "B1 B5 B1"})
        eq("Б … привезли одну", (await м.история())["B5"][0], 1)
        eq("Б … принять остальное уже нельзя", await м.принять(mid, B5, B1, "v1"), "gone")

    async with Мир() as м:
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 2), (B3, B5, ВИСКИ, 2), (B4, B5, ВОДКА, 1), (B3, B4, ВИНО, 1))
        await м.отдать(mid, B5, "v1", "v2")
        eq("Б B1 приняли целиком", await м.принять(mid, B5, B1, "v1", "v2"), "ok ok")
        eq("Б B3 отдал одну из двух", await м.отдать(mid, B5, "k1", uid=103), "ok")
        await м.отдать(mid, B4, "s1", uid=103)
        await сняли("Б несколько отдающих", м, mid, B5, {"B1": (0, {"recv": 2}), "B3": (1, {}), "B4": (0, {})},
                    {B1: {ВИНО: 4}, B3: {ВИСКИ: 2, ВИНО: 2}, B4: {ВОДКА: 2, ВИНО: 1}, B5: {ВИНО: 4, ВИСКИ: 0}},
                    {"v1 v2 k1 s1": "B5 B5 B3 B4"})
        t = await м.live(mid, B5)
        eq("Б … принятая пара так и стоит принятой", {s["code"]: (s["status"], s["back"]) for s in t["sources"]},
           {"B1": ("done", 0), "B3": ("cancelled", 1), "B4": ("cancelled", 0)})
        eq("Б … по району — вернулось 1 из 3", (t["status"], t["back"], t["got"]), ("cancelled", 1, 3))
        и = await м.история()
        eq("Б … в истории привезли две", (и["B5"][0], sorted((p["from_code"], p["status"]) for p in и["B5"][1])),
           (2, [("B1", "done"), ("B3", "cancelled")]))
        eq("Б … соседний получатель живёт дальше", ((await м.live(mid, B4))["status"], (await db.move_order_get(mid))["status"]),
           ("given", "open"))
        eq("Б … и принимает своё", await м.принять(mid, B4, B3, "s1"), "ok")
        eq("Б … после него заявка закрыта", (await db.move_order_get(mid))["status"], "done")

    async with Мир() as м:
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 3), (B3, B5, ВИСКИ, 2))
        await м.отдать(mid, B5, "v1", "v2", "v3"); await м.принять(mid, B5, B1, "v1")
        м.шаг()
        r = await м.drv(105, "POST", f"/api/driver/move/{mid}/accept",
                        {"district": B5, "from": B1, "ok": False, "kept": [{"id": ВИНО, "qty": 1}]})
        eq("Б приняли неровно: одну отсканировали, одна без кода, одна не пришла", r["ok"], True)
        await м.отдать(mid, B5, "k1", uid=103)
        окно = await м.снять(mid, B5, dry=True)
        eq("Б … в окне: у B1 осталось две, B3 вернётся", итог(окно), {"B1": (0, {"recv": 2}), "B3": (1, {})})
        await м.снять(mid, B5)
        eq("Б принятая неровно второй раз не возвращается: склад", ((await м.склад(B1, ВИНО)), (await м.склад(B5, ВИНО)), (await м.склад(B3, ВИСКИ))), (4, 4, 2))
        eq("Б … недошедшая ушла на B1 один раз", await м.где("v1", "v2", "v3", "k1"), "B5 B1 B5 B3")

    async with Мир() as м:
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 2))
        м.шаг()
        r = await м.star("POST", "/api/owner/move/take", {"from": B1, "to": B5, "move_id": mid, "as": "Старший"})
        eq("Б старший взял передачу на себя", r.get("ok"), True)
        r = await м.star("POST", f"/api/owner/move/{mid}/scan", {"district": B5, "from": B1, "code": "v1", "as": "Старший"})
        eq("Б … и отсканировал сам", r["verdict"], "ok")
        await сняли("Б снятое у старшего — тоже домой", м, mid, B5, {"B1": (1, {})}, {B1: {ВИНО: 6}, B5: {ВИНО: 2}}, {"v1": "B1"})
        eq("Б … в истории — за старшего", [(p["senior"], p["back"]) for p in (await м.история())["B5"][1]], [("Старший", 1)])

    async with Мир() as м:
        await полки(м)
        было = await м.весь_склад()
        mid = await м.заявка((B1, B5, ВИНО, 2), (B3, B5, ВИСКИ, 1))
        await сняли("Б не начатая", м, mid, B5, {"B1": (0, {}), "B3": (0, {})})
        eq("Б … склад не тронут, истории нет", (await м.весь_склад(), await м.история()), (было, {}))
        t = await м.live(mid, B5)
        eq("Б … в списке — снято", (t["status"], t["back"], [s["back_left"] for s in t["sources"]]), ("cancelled", 0, [[], []]))
        eq("Б … и заявка закрыта", (await db.move_order_get(mid))["status"], "done")

    async with Мир() as м:                                       # вся заявка разом, без района
        await полки(м)
        было = await м.весь_склад()
        mid = await м.заявка((B1, B5, ВИНО, 2), (B1, B3, ВИНО, 1), (B3, B4, ВИСКИ, 1))
        await м.отдать(mid, B5, "v1", "v2"); await м.отдать(mid, B3, "v3"); await м.отдать(mid, B4, "k1", uid=103)
        await м.принять(mid, B4, B3, "k1")
        r = await м.star("GET", f"/api/owner/move/{mid}/cancel/plan")
        eq("Б без района — окно по всем живым", (r["ok"], {x.get("to_code"): итог(x) for x in r["tasks"]}),
           (True, {"B5": {"B1": (2, {})}, "B3": {"B1": (1, {})}}))
        r = await м.star("POST", f"/api/owner/move/{mid}/cancel", {"as": "Старший"})
        eq("Б без района — сняты все живые", (r["ok"], {x.get("to_code"): итог(x) for x in r["tasks"]}),
           (True, {"B5": {"B1": (2, {})}, "B3": {"B1": (1, {})}}))
        eq("Б … склад без них, принятое на месте", (await м.склад(B1, ВИНО), await м.склад(B5, ВИНО), await м.склад(B3, ВИНО),
                                                    await м.склад(B4, ВИСКИ)), (6, 2, 3, 1))
        eq("Б … второй раз снимать нечего", (await м.star("POST", f"/api/owner/move/{mid}/cancel", {"as": "Старший"})),
           {"ok": False, "tasks": []})

    async with Мир() as м:                                       # заявку закрыли целиком ещё прежним снятием
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 1)); await db.move_order_cancel(mid, "", ЧАСЫ[0])
        eq("Б снятую целиком снять нельзя", ((await м.снять(mid, B5)).get("error"), (await м.снять(mid, B5, dry=True)).get("error")),
           ("gone", "gone"))

    async with Мир() as м:                                       # оператор: прежний запрет
        await полки(м)
        mid = (await MV.create([{"from": B1, "to": B5, "id": ВИНО, "qty": 2}], "Первый · оператор"))["move_id"]
        await м.отдать(mid, B5, "v1")
        до = await снимок(м)
        r = await MV.cancel_by_operator(mid, B5, {B5})
        eq("Б оператор начатую не снимает", (r["ok"], r["error"], r["driver"], await снимок(м) == до),
           (False, "started", "Водитель B1", True))
        m2 = (await MV.create([{"from": B1, "to": B4, "id": ВИНО, "qty": 1}], "Первый · оператор"))["move_id"]
        eq("Б … не начатую снимает", ((await MV.cancel_by_operator(m2, B4, {B4})).get("ok"), (await м.live(m2, B4))["status"]),
           (True, "cancelled"))
        # Скан успел между проверкой оператора и снятием.
        m3 = (await MV.create([{"from": B1, "to": B4, "id": ВИНО, "qty": 1}], "Первый · оператор"))["move_id"]
        прежняя = db.move_order_cancel
        async def со_сканом(*a, **k):
            await м.отдать(m3, B4, "v5")
            return await прежняя(*a, **k)
        db.move_order_cancel = со_сканом
        try:
            r = await MV.cancel_by_operator(m3, B4, {B4})
        finally:
            db.move_order_cancel = прежняя
        eq("Б … а начали в ту же секунду — не снял, бутылка едет", (r["ok"], (await м.live(m3, B4))["status"], await м.где("v5")),
           (False, "given", "B4"))


async def часть_т():
    """Бутылка с тех пор ушла: продали, списали, увезли, убрали из реестра."""
    шапка("── Т. бутылка с тех пор ушла ─────────────────────────────────────")
    ТРИ = ("v1", "v2", "v3")
    async def отдано(м, *коды, pid=ВИНО, n=3):
        await полки(м)
        mid = await м.заявка((B1, B5, pid, n)); await м.отдать(mid, B5, *(коды or ТРИ))
        return mid

    for продали, вернётся, нет, у_b5 in ((1, 3, {}, 1), (2, 3, {}, 0), (4, 1, {"sold": 2}, 0), (5, 0, {"sold": 3}, 0)):
        async with Мир() as м:
            mid = await отдано(м)
            await м.продать(B5, ВИНО, продали)
            await сняли(f"Т у B5 было 2, привезли 3, продали {продали}", м, mid, B5, {"B1": (вернётся, нет)},
                        {B1: {ВИНО: 3 + вернётся}, B5: {ВИНО: у_b5}},
                        {"v1 v2 v3": " ".join(["B5"] * (3 - вернётся) + ["B1"] * вернётся)})
            eq("Т … привезли проданное", (await м.история())["B5"][0], 3 - вернётся)
    async with Мир() as м:
        mid = await отдано(м)
        await м.продать(B5, ВИНО, 4)
        await м.везти("s1", B5); await м.везти("s2", B5)
        await сняли("Т после продажи завезли ещё — проданное тем не вернуть", м, mid, B5, {"B1": (1, {"sold": 2})},
                    {B1: {ВИНО: 4}, B5: {ВИНО: 2}, B3: {ВИНО: 1}}, {"v1 v2 v3 s1 s2": "B5 B5 B1 B5 B5"})
    async with Мир() as м:
        mid = await отдано(м, "b1", "b2", "b3", "b4", pid=ПИВО, n=2)
        await м.продать(B5, ПИВО)                                 # двенадцать банок — полкоробки
        await сняли("Т пиво: код — полкоробки", м, mid, B5, {"B1": (1.5, {"sold": 0.5})},
                    {B1: {ПИВО: 3.5}, B5: {ПИВО: 0}}, {"b1 b2 b3 b4": "B5 B1 B1 B1"})
    async with Мир() as м:
        mid = await отдано(м)
        await м.продать(B5, ВИНО, 4)
        await м.лист(B5, {ВИНО: 1}, at=ЧАСЫ[0] + timedelta(minutes=1), день=ДЕНЬ); м.шаг(2)
        await сняли("Т продали, а потом пересчитали листом", м, mid, B5, {"B1": (1, {"sold": 2})},
                    {B1: {ВИНО: 4}, B5: {ВИНО: 0}}, {"v1 v2 v3": "B5 B5 B1"})
    for имя, продали, видно, вернётся, нет, склад5 in (
            ("Т продали до ревизии: камера видела одну", 4, ("v3",), 1, {"sold": 2}, 0),
            ("Т до B5 не доехали: ревизия их не видела, продаж нет", 0, ("t1", "t2"), 3, {}, 2),
            ("Т не доехали две, одну камера видела", 0, ("t1", "t2", "v1"), 3, {}, 2),
            ("Т продали одну, ревизия не видела ни одной", 3, (), 2, {"sold": 1}, 0)):
        async with Мир() as м:
            mid = await отдано(м)
            if продали: await м.продать(B5, ВИНО, продали)
            ключ = await м.начать(B5); await м.камера(B5, ключ, *видно)
            if not видно:                                         # пустая полка — тоже ответ камеры
                await м.наклейки(B5, {ВИСКИ: ["q1"]}); await м.камера(B5, ключ, "q1")
            await м.завершить(B5, ключ)
            await сняли(имя, м, mid, B5, {"B1": (вернётся, нет)}, {B1: {ВИНО: 3 + вернётся}, B5: {ВИНО: склад5}})

    for имя, решение, вернётся, нет, склад5 in (
            ("Т списали, ждёт решения", None, 2, {"written": 1}, 3),
            ("Т списание согласовали", True, 2, {"written": 1}, 2),
            ("Т списание отклонили — бутылка цела", False, 3, {}, 2)):
        async with Мир() as м:
            mid = await отдано(м)
            wid = await м.списать("v2")
            if решение is not None: await м.решить(wid, решение)
            await сняли(имя, м, mid, B5, {"B1": (вернётся, нет)}, {B1: {ВИНО: 3 + вернётся}, B5: {ВИНО: склад5}},
                        {"v1 v2 v3": "B1 " + ("B1" if решение is False else "B5") + " B1"})
    async with Мир() as м:
        mid = await отдано(м)
        await db._db.driver_days.insert_one({"driver": "Водитель B5", "day": ДЕНЬ, "extras": [
            {"id": "x1", "kind": "guard", "status": "pending", "code": "v1", "district": B5, "at": ЧАСЫ[0].isoformat()}]})
        await сняли("Т отдали охране, ждёт решения", м, mid, B5, {"B1": (2, {"written": 1})},
                    {B1: {ВИНО: 5}, B5: {ВИНО: 3}}, {"v1 v2 v3": "B5 B1 B1"})

    async with Мир() as м:
        mid = await отдано(м)
        eq("Т одну увезли на B3, другую туда и обратно, третью вернули сами",
           (await м.везти("v1", B3), await м.везти("v2", B3), await м.везти("v2", B5), await м.везти("v3", B1)), ("ok",) * 4)
        await сняли("Т увезённую не трогаем, вернувшуюся не везём второй раз", м, mid, B5,
                    {"B1": (1, {"moved": 1, "moved B3": 1})},
                    {B1: {ВИНО: 4}, B3: {ВИНО: 4}, B5: {ВИНО: 3}}, {"v1 v2 v3": "B3 B5 B1"})
        eq("Т … у B1 она одна", len([r for r in await м.книга() if r[2] == "v3"]), 2)
    async with Мир() as м:
        mid = await отдано(м)
        await м.удалить("v1")
        await м.удалить("v2"); await м.внести("v2", ВИНО, B5)
        await сняли("Т убранная из реестра не вернётся, внесённая заново — вернётся", м, mid, B5, {"B1": (2, {"gone": 1})},
                    {B1: {ВИНО: 5}, B5: {ВИНО: 2}}, {"v2 v3": "B1 B1"})
        for o in (B1, B5):
            eq(f"Т … лента {КОД[o]} сходится", (await м.лента(o, ВИНО))[0], True)
    async with Мир() as м:
        mid = await отдано(м)
        await м.удалить("v1"); await м.внести("v1", ВИНО, B1)
        await сняли("Т убрали и внесли уже у отдающего — она дома", м, mid, B5, {"B1": (3, {})},
                    {B1: {ВИНО: 6}, B5: {ВИНО: 2}}, {"v1 v2 v3": "B1 B1 B1"})

    async with Мир() as м:                                       # ту же бутылку отдали по другой заявке
        mid = await отдано(м, "v1", n=1)
        await м.везти("v1", B1)
        m2 = await м.заявка((B1, B5, ВИНО, 1))
        eq("Т вернули сами и отдали по новой заявке", await м.отдать(m2, B5, "v1"), "ok")
        await сняли("Т прежнюю сняли — чужой переезд не её", м, mid, B5, {"B1": (0, {"moved": 1})},
                    {B1: {ВИНО: 5}, B5: {ВИНО: 3}}, {"v1": "B5"})
        await сняли("Т сняли новую — вернулась", м, m2, B5, {"B1": (1, {})}, {B1: {ВИНО: 6}, B5: {ВИНО: 2}}, {"v1": "B1"})
    async with Мир() as м:                                       # сканы до 31 дек 2026: номера заявки в книге нет
        mid = await отдано(м)
        await db._db.stock_transfers.update_many({}, {"$unset": {"move_id": ""}})
        await сняли("Т отданное до выкладки — тоже возвращается", м, mid, B5, {"B1": (3, {})},
                    {B1: {ВИНО: 6}, B5: {ВИНО: 2}}, {"v1 v2 v3": "B1 B1 B1"})
    async with Мир() as м:                                       # вернулась от B5 — и отдана B3 по той же заявке
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 1), (B1, B3, ВИНО, 1)); await м.отдать(mid, B5, "v1"); await м.снять(mid, B5)
        eq("Т вернувшуюся отдали другому району той же заявки", await м.отдать(mid, B3, "v1"), "ok")
        await сняли("Т … сняли и его", м, mid, B3, {"B1": (1, {})}, {B1: {ВИНО: 6}, B3: {ВИНО: 3}}, {"v1": "B1"})
    async with Мир() as м:                                       # туда и обратно одной заявкой, обратно приняли неровно
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 1), (B5, B1, ВИНО, 1))
        await м.отдать(mid, B5, "v1"); await м.отдать(mid, B1, "v1", uid=105)
        м.шаг(); await MV.accept(mid, B1, B5, "Водитель B1", 101, B1, ok=False)
        await сняли("Т у B5 она возвратом, а не отдачей", м, mid, B5, {"B1": (0, {"moved": 1})}, {B1: {ВИНО: 5}, B5: {ВИНО: 3}},
                    {"v1": "B5"})
    async with Мир() as м:                                       # получателя ни разу не считали: проданного не видно
        await м.лист(B1, {ВИНО: 3}, {ВИНО: list(ТРИ)})
        mid = await м.заявка((B1, B5, ВИНО, 3)); await м.отдать(mid, B5, *ТРИ)
        await сняли("Т B5 ни разу не считали", м, mid, B5, {"B1": (3, {})}, {B1: {ВИНО: 3}, B5: {ВИНО: 0}},
                    {"v1 v2 v3": "B1 B1 B1"})
    # B1 пересчитали без них — обратно приходом сейчас; видно это и в ленте, и в списке переездов.
    async with Мир() as м:
        mid = await отдано(м)
        ключ = await м.начать(B1); await м.камера(B1, ключ, "v4", "v5", "v6", *(f"b{i}" for i in range(1, 9)))
        eq("Т B1 пересчитали без них — недостачи нет", await м.завершить(B1, ключ), {})
        await сняли("Т после пересчёта B1", м, mid, B5, {"B1": (3, {})}, {B1: {ВИНО: 6}, B5: {ВИНО: 2}}, {"v1 v2 v3": "B1 B1 B1"})
        eq("Т … в ленте B1: отдали B5 и получили от B5", await м.лента(B1, ВИНО),
           (True, [("move_out", "B5", -1)] * 3 + [("move_in", "B5", 1)] * 3))
        eq("Т … у B5 — ничего", await м.лента(B5, ВИНО), (True, []))
        ряд = (await м.ручка(SR.handle_transfers, f"/api/owner/stock/transfers?day={ДЕНЬ}"))["transfers"]
        eq("Т … в списке переездов обе дороги, без прочерков", sorted((r["from_code"], r["to_code"], ч(r["qty"])) for r in ряд),
           [("B1", "B5", 3), ("B5", "B1", 3)])
        m2 = await м.заявка((B1, B5, ВИНО, 3))
        eq("Т … и отдаются по новой", (await м.отдать(m2, B5, *ТРИ), await м.склад(B1, ВИНО), await м.склад(B5, ВИНО)),
           ("ok ok ok", 3, 5))
    async with Мир() as м:                                       # свободный переезд той же дорогой — не наш
        mid = await отдано(м, "v1", n=1)
        await м.везти("v1", B1); await м.везти("v1", B5)
        await сняли("Т увезли заново мимо заявки", м, mid, B5, {"B1": (0, {"moved": 1})},
                    {B1: {ВИНО: 5}, B5: {ВИНО: 3}}, {"v1": "B5"})


# ── Г. в ту же секунду и обрыв ─────────────────────────────────────────────
class Вклинить:
    """Перед N-м (первым) вызовом db.<имя> успевает случиться дело. запись —
    вместо функции запрос к базе: перед первым, где есть этот оператор."""
    def __init__(self, имя, дело, N=1, запись=""):
        self.имя, self.дело, self.ждать, self.было, self.запись = имя, дело, N, False, запись
        self.где = AsyncMongoMockCollection if запись else db
    def __enter__(self):
        self.прежняя = getattr(self.где, self.имя)
        async def f(*a, **k):
            self.ждать -= not self.запись or self.запись in a[2]
            if not self.ждать and not self.было:
                self.было = True
                await self.дело()
            return await self.прежняя(*a, **k)
        setattr(self.где, self.имя, f)
        return self
    def __exit__(self, *a): setattr(self.где, self.имя, self.прежняя)


ЗАПИСИ = ("update_one", "update_many", "insert_one", "insert_many", "delete_one", "delete_many", "replace_one",
          "find_one_and_update")


class База:
    """Подмена на уровне запросов: rnd — отвечает вразнобой, и запросы разных
    людей перемешиваются; обрыв = N — падает на N-й записи (насмерть — и дальше
    не отвечает вовсе, как при перезапуске сервера)."""
    def __init__(self, rnd=None, обрыв=0, насмерть=False):
        self.rnd, self.обрыв, self.насмерть, self.записей, self.мертва = rnd, обрыв, насмерть, 0, False

    def _обёртка(self, f, пишет):
        async def g(кто, *a, **k):
            if self.rnd:
                for _ in range(self.rnd.randrange(5)): await asyncio.sleep(0)
            self.записей += пишет
            if self.мертва or пишет and self.записей == self.обрыв:
                self.мертва = self.насмерть
                raise RuntimeError("обрыв")
            r = await f(кто, *a, **k)
            if self.rnd:
                for _ in range(self.rnd.randrange(3)): await asyncio.sleep(0)
            return r
        return g

    def __enter__(self):
        self.было = [(cls, n, getattr(cls, n)) for cls, имена in (
            (AsyncMongoMockCollection, (*ЗАПИСИ, "find_one")), (AsyncCursor, ("to_list",))) for n in имена]
        for cls, n, f in self.было: setattr(cls, n, self._обёртка(f, n in ЗАПИСИ))
        return self

    def __exit__(self, *a):
        for cls, n, f in self.было: setattr(cls, n, f)


async def по_местам(м, pid=ВИНО):
    """Каждая бутылка под наклейкой: склад района — сколько кодов на нём числится."""
    есть = {o: 0 for o in (B1, B3, B4, B5)}
    async for d in db._db.qr_codes.find({"product_id": pid, "status": "active"}):
        есть[d["district"]] += 1
    return {КОД[o]: await м.склад(o, pid) for o in есть} == {КОД[o]: n for o, n in есть.items()}


async def запись(mid, dst=B5):
    """Чем снятие кончилось — как записано в заявке."""
    t = (await db.move_order_get(mid))["tasks"][dst]
    return {КОД[s]: (g.get("back_q"), sorted(g.get("back_codes") or []),
                     {" ".join(filter(None, (l["why"], l.get("at")))): l["qty"] for l in g.get("back_left") or []})
            for s, g in (t.get("give") or {}).items()}, t.get("back_run")


async def часть_г():
    шапка("── Г. в ту же секунду ────────────────────────────────────────────")
    # Снятие успевает вклиниться в скан второй бутылки — в каждом его месте.
    for имя, успела in (("move_order_get", False), ("qr_get", False), ("move_line_reserve", False),
                        ("add_stock_transfer", False), ("qr_move", False), ("move_give_code", False),
                        ("move_task_started", True), ("move_give_mark", True), ("move_give_done", True)):
        async with Мир() as м:
            await полки(м); было = await м.весь_склад()
            mid = await м.заявка((B1, B5, ВИНО, 2)); await м.отдать(mid, B5, "v1")
            ответ = {}
            async def снять(): ответ.update(await м.снять(mid, B5, шаг=False))
            with Вклинить(имя, снять) as в:
                слово = await м.отдать(mid, B5, "v2")
            eq(f"Г снятие посреди скана ({имя}): ответ водителю и что вернулось", (в.было, слово, итог(ответ)),
               (True, "ok" if успела else "gone", {"B1": (2 if успела else 1, {})}))
            t = await м.задача(mid, B5)
            eq(f"Г … ({имя}) обе у B1, склад прежний, книга пуста, в строке — записанные",
               (await м.где("v1", "v2"), await м.весь_склад() == было, await м.книга(), ч(t["lines"][0]["got"]), t["give"][B1]["codes"]),
               ("B1 B1", True, [], 2 if успела else 1, ["v1", "v2"] if успела else ["v1"]))
            m2 = await м.заявка((B1, B5, ВИНО, 2))
            eq(f"Г … ({имя}) обе отдаются по новой", await м.отдать(m2, B5, "v1", "v2"), "ok ok")

    # Снятие — посреди приёмки последней бутылки.
    for имя, слово, вернулось, нет in (("qr_get", "gone", 1, {"recv": 1}), ("move_recv_add", "gone", 1, {"recv": 1}),
                                       ("move_give_accept", None, 0, {"recv": 2})):
        async with Мир() as м:
            await полки(м)
            mid = await м.заявка((B1, B5, ВИНО, 2)); await м.отдать(mid, B5, "v1", "v2"); await м.принять(mid, B5, B1, "v1")
            ответ = {}
            async def снять(): ответ.update(await м.снять(mid, B5, шаг=False))
            with Вклинить(имя, снять) as в:
                r = await м.принять(mid, B5, B1, "v2")
            eq(f"Г снятие посреди приёмки ({имя})", (в.было, слово is None or r == слово, итог(ответ)),
               (True, True, {"B1": (вернулось, нет)}))
            eq(f"Г … ({имя}) по местам, принятое — у B5", (await по_местам(м), await м.где("v1", "v2"),
                                                          (await м.история())["B5"][0]),
               (True, "B5 B1" if вернулось else "B5 B5", 2 - вернулось))
    async with Мир() as м:                                       # приняли всё, пока старший смотрел на окно
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 1)); await м.отдать(mid, B5, "v1")
        async def принять(): await м.принять(mid, B5, B1, "v1")
        with Вклинить("move_order_cancel", принять):
            r = await м.снять(mid, B5)
        eq("Г приняли раньше нажатия — снимать нечего", (r.get("error"), await м.где("v1"), (await м.live(mid, B5))["status"]),
           ("done", "B5", "done"))
    async with Мир() as м:                                       # отдали ещё одну, пока старший смотрел на окно
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 3)); await м.отдать(mid, B5, "v1")
        eq("Г в окне — одна", итог(await м.снять(mid, B5, dry=True)), {"B1": (1, {})})
        async def ещё(): await м.отдать(mid, B5, "v2")
        with Вклинить("move_order_cancel", ещё):
            r = await м.снять(mid, B5)
        eq("Г отдали ещё одну — вернулись обе", (итог(r), await м.где("v1", "v2")), ({"B1": (2, {})}, "B1 B1"))
    async with Мир() as м:                                       # бутылку увезли между расчётом и возвратом
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 3)); await м.отдать(mid, B5, "v1", "v2", "v3")
        async def увезти(): await м.везти("v2", B3)
        with Вклинить("qr_move_undo", увезти):
            r = await м.снять(mid, B5)
        eq("Г увезли, пока возвращали", (итог(r), await м.где("v1", "v2", "v3"), await по_местам(м)),
           ({"B1": (2, {"moved B3": 1})}, "B1 B3 B1", True))
    async with Мир() as м:                                       # то же, когда у отдающего погашена сторона
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 3)); await м.отдать(mid, B5, "v1", "v2", "v3")
        ключ = await м.начать(B1); await м.камера(B1, ключ, "v4", "v5", "v6", *(f"b{i}" for i in range(1, 9)))
        await м.завершить(B1, ключ)
        async def увезти(): await м.везти("v2", B3)
        with Вклинить("add_stock_transfer", увезти):
            r = await м.снять(mid, B5)
        eq("Г … и после пересчёта B1", (итог(r), await м.где("v1", "v2", "v3"), await по_местам(м)),
           ({"B1": (2, {"moved B3": 1})}, "B1 B3 B1", True))


async def часть_г2():
    шапка("── Г. в ту же секунду — ещё ──────────────────────────────────────")
    for имя, считали in (("qr_move_undo", False), ("add_stock_transfer", True)):
        async with Мир() as м:                                   # списали и согласовали между расчётом и возвратом
            await полки(м)
            mid = await м.заявка((B1, B5, ВИНО, 3)); await м.отдать(mid, B5, "v1", "v2", "v3")
            if считали:
                ключ = await м.начать(B1); await м.камера(B1, ключ, "v4", "v5", "v6", *(f"b{i}" for i in range(1, 9)))
                await м.завершить(B1, ключ)
            async def списать(): await м.решить(await м.списать("v2"))
            with Вклинить(имя, списать):
                r = await м.снять(mid, B5)
            eq(f"Г списали, пока возвращали ({имя})", (итог(r), await м.где("v1", "v2", "v3"), await м.склад(B1, ВИНО), await м.склад(B5, ВИНО)),
               ({"B1": (2, {"written": 1})}, "B1 B5 B1", 5, 2))
        async with Мир() as м:                                   # увезли в саму минуту возврата; бутылку когда-то вносили заново
            await полки(м)
            await м.удалить("v2"); await м.внести("v2", ВИНО, B1)
            mid = await м.заявка((B1, B5, ВИНО, 3)); await м.отдать(mid, B5, "v1", "v2", "v3")
            if считали:
                ключ = await м.начать(B1); await м.камера(B1, ключ, "v4", "v5", "v6", *(f"b{i}" for i in range(1, 9)))
                await м.завершить(B1, ключ)
            async def увезти(): await м.везти("v2", B3)
            with (Вклинить("qr_move", увезти) if считали else Вклинить("update_one", увезти, запись="$pop")) as в:
                r = await м.снять(mid, B5)
            eq(f"Г увезли в саму минуту возврата ({имя})", (в.было, итог(r), await м.где("v1", "v2", "v3"), await по_местам(м)),
               (True, {"B1": (2, {"moved B3": 1})}, "B1 B3 B1", True))
        # Одиннадцать: десять уже вернулись, и одну из них увезли, пока едет последняя.
        async with Мир() as м:
            ряд = [f"v{i:02}" for i in range(11)]
            await м.лист(B1, {ВИНО: 11, ВИСКИ: 1}, {ВИНО: ряд, ВИСКИ: ["w1"]}); await м.лист(B5, {ВИНО: 1}, {ВИНО: ["t1"]})
            await м.лист(B3, {ВИНО: 0})
            mid = await м.заявка((B1, B5, ВИНО, 11)); await м.отдать(mid, B5, *ряд)
            if считали:
                ключ = await м.начать(B1); await м.камера(B1, ключ, "w1"); await м.завершить(B1, ключ)
            async def увезти(): await м.везти("v00", B3)
            with Вклинить("move_back_take", увезти, 2) as в:
                r = await м.снять(mid, B5)
            eq(f"Г вернувшуюся увезли дальше ({имя}) — она вернулась", (в.было, итог(r), await м.где("v00", "v10"), await по_местам(м)),
               (True, {"B1": (11, {})}, "B3 B1", True))

    async with Мир() as м:                                       # склад открыли, пока лишняя строка ещё в книге
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 2)); await м.отдать(mid, B5, "v1", "v2")
        ключ = await м.начать(B1); await м.камера(B1, ключ, "v3", "v4", "v5", "v6", *(f"b{i}" for i in range(1, 9)))
        await м.завершить(B1, ключ)
        async def увезти(): await м.везти("v2", B3)
        async def смотрят(): await SR._district_base(ДЕНЬ)
        with Вклинить("qr_move", увезти), Вклинить("stock_transfers_of_move", смотрят, 2) as в:
            await м.снять(mid, B5)
        видно = {КОД[o]: ч((await SR._district_base(ДЕНЬ))[o]["have_exact"].get(ВИНО)) for o in (B1, B3, B5)}
        eq("Г … и запомнили верный", (в.было, видно), (True, {КОД[o]: await м.склад(o, ВИНО) for o in (B1, B3, B5)}))

    async with Мир() as м:                                       # два старших нажали разом
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 2), (B1, B3, ВИНО, 1)); await м.отдать(mid, B5, "v1", "v2")
        второй = {}
        async def другой(): второй.update(await м.снять(mid, B5, шаг=False, **{"as": "Другой"}))
        with Вклинить("move_order_cancel", другой):
            r = await м.снять(mid, B5)
        t = await м.задача(mid, B5)
        eq("Г сняли двое: итог у обоих один, записан первый", (итог(r), итог(второй), t["cancelled_by"]["name"], t.get("back_run")),
           ({"B1": (2, {})}, {"B1": (2, {})}, "Другой", None))
        eq("Г … вернулись один раз", (await м.где("v1", "v2"), await м.книга(), await по_местам(м)), ("B1 B1", [], True))

    async with Мир() as м:                                       # последнюю пару приняли, задача ещё не отмечена
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 1)); await м.отдать(mid, B5, "v1")
        ответ = {}
        async def снять(): ответ.update(await м.снять(mid, B5, шаг=False))
        with Вклинить("move_task_done", снять) as в:
            await м.принять(mid, B5, B1, "v1")
        eq("Г принята последняя — снимать нечего", (в.было, ответ.get("error"), (await м.live(mid, B5))["status"], await м.где("v1")),
           (True, "done", "done", "B5"))

    async with Мир() as м:                                       # B5 снимают, а для B3 в эту секунду сканируют
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 1), (B1, B3, ВИНО, 1)); await м.отдать(mid, B5, "v1")
        async def снять(): await м.снять(mid, B5, шаг=False)
        with Вклинить("qr_move", снять):
            слово = await м.отдать(mid, B3, "v2")
        eq("Г соседнему району отдают — его строку не тронули", (слово, await м.где("v1", "v2"), await по_местам(м),
                                                                [r[:3] for r in await м.книга()]),
           ("ok", "B1 B3", True, [("B1", "B3", "v2")]))

    async with Мир() as м:                                       # вчерашняя заявка, возврат оборвался
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 2)); await м.отдать(mid, B5, "v1", "v2")
        await db._db.move_orders.update_one({"_id": mid}, {"$set": {"day": "2026-11-30"}})
        with База(обрыв=4, насмерть=True):
            await м.снять(mid, B5)
        eq("Г вчерашняя, оборвалось: держится открытой", (await db.move_order_get(mid))["status"], "open")
        ЧАСЫ[0] += timedelta(seconds=90); await м.live(mid, B5)
        eq("Г … доделана и закрыта", (await запись(mid), await м.где("v1", "v2"), await по_местам(м), (await db.move_order_get(mid))["status"]),
           (({"B1": (2, ["v1", "v2"], {})}, None), "B1 B1", True, "done"))


async def буря(k):
    """Сканируют двое, принимают, двое снимают, список опрашивают, одну бутылку
    увозят — всё разом, а база отвечает вразнобой."""
    rnd = random.Random(k)
    async with Мир() as м:
        n, свои = rnd.randrange(2, 9), [f"v{i}" for i in range(12)]
        await м.лист(B1, {ВИНО: 12}, {ВИНО: свои}); await м.лист(B5, {ВИНО: 2}, {ВИНО: ["t1", "t2"]})
        await м.лист(B3, {ВИНО: 1}, {ВИНО: ["s1"]})
        mid = await м.заявка((B1, B5, ВИНО, n))
        заранее = rnd.choice((0, n // 2, n, n)); await м.отдать(mid, B5, *свои[:заранее])
        слова = {}
        async def потом(шагов, дело):
            for _ in range(rnd.randrange(шагов)): await asyncio.sleep(0)
            return await дело
        async def скан(кто, c):
            r = await MV.scan(mid, B5, c, ЛЮДИ[кто][0], кто, B1)
            слова.setdefault(c, []).append(r["verdict"])
        дела = [потом(160, скан(кто, c)) for c in свои[заранее:заранее + n - заранее + 1] for кто in (101, 102)]
        if заранее == n:
            дела += [потом(200, MV.receive(mid, B5, B1, c, "Водитель B5", 105, B5)) for c in свои[:rnd.choice((n - 1, n))]]
        снимут = rnd.choice((160, 160, 900))
        дела += [потом(снимут, MV.cancel(mid, B5, "Старший", 1)) for _ in range(2)]
        дела += [потом(260, MV.live()) for _ in range(3)] + [потом(160, MV.cancel(mid, B5, "Старший", 1, dry=True))]
        if заранее and rnd.random() < 0.4:
            дела.append(потом(200, SR.move_by_code(свои[0], B3, 1, "Старший")))
        прежний = MV.BACK_WAIT
        MV.BACK_WAIT, ТИК[0] = rnd.choice((прежний, 0)), timedelta(milliseconds=1)     # 0 — берутся доделывать сразу
        try:
            with База(rnd):
                вышло = await asyncio.gather(*дела, return_exceptions=True)
        finally:
            MV.BACK_WAIT, ТИК[0] = прежний, timedelta(0)
        м.шаг(2); await м.live(mid, B5)                           # что не успели — доделает список
        t = await м.задача(mid, B5); g = (t.get("give") or {}).get(B1) or {}
        коды, принято = g.get("codes") or [], g.get("recv_codes") or []
        где = {c: await м.где(c) for c in свои}
        снята = bool(t.get("cancelled_at"))
        # Увезти могли и до возврата, и уже вернувшуюся — тогда она вернулась.
        увезли = [c for c in коды if где[c] == "B3" and c not in принято and (await db.qr_get(c))["moves"][-1]["from"] == B5]
        дома = [c for c in коды if c not in принято and c not in увезли]
        eq(f"Г буря {k}: без ошибок", [repr(x) for x in вышло if isinstance(x, Exception)], [])
        eq(f"Г буря {k}: «ok» — у записанных, и каждая записана раз",
           ({c for c, ряд in слова.items() if "ok" in ряд}, len(коды), max([ряд.count("ok") for ряд in слова.values()] or [0]) <= 1),
           ({c for c in коды if c not in свои[:заранее]}, len(set(коды)), True))
        eq(f"Г буря {k}: в строке — сколько записано", ч(t["lines"][0]["got"]), len(коды))
        eq(f"Г буря {k}: незаписанные — у B1", {где[c] for c in свои if c not in коды} <= {"B1"}, True)
        eq(f"Г буря {k}: принятые не вернулись, прочие не остались", снята and any(
            где[c] == ("B1" if c in принято else "B5") for c in коды), False)
        eq(f"Г буря {k}: склад по местам", await по_местам(м), True)
        if снята:
            eq(f"Г буря {k}: записано, как вышло", await запись(mid) if коды and set(коды) != set(принято) else ({}, None),
               ({"B1": (len(дома), sorted(дома), {**({"recv": len(принято)} if принято else {}),
                                                  **({"moved B3": 1} if увезли else {})})}, None)
               if коды and set(коды) != set(принято) else ({}, None))
        else:
            eq(f"Г буря {k}: не снята — значит, принята вся", (len(принято), t.get("done_at") is not None), (n, True))
        return снята, len(дома), len(принято)


async def часть_бури(a=0, b=120):
    шапка(f"── Г. всё разом, {b - a} раз ─────────────────────────────────────")
    вышло = [await буря(k) for k in range(a, b)]
    eq("Г бури были разные: снимали, успевали принять, возвращали часть",
       (any(not x[0] for x in вышло), any(x[0] and x[1] and x[2] for x in вышло), any(x[1] > 3 for x in вышло)), (True,) * 3)


# Обрыв: сервер перезапустили или база не ответила — на каждой записи возврата.
# Физически везде одно: v1…v3 уехали с B1 на B5, перемещение сняли, полки верны.
ДО_ОБРЫВА = {
    "без ревизий": (),
    "B1 пересчитали без них": (("B1", "v4"),),
    "B5 пересчитали с ними": (("B5", "t1", "t2", "v1", "v2", "v3"),),
    "пересчитали обоих": (("B1", "v4"), ("B5", "t1", "t2", "v1", "v2", "v3")),
    "B1 считают, их видели до скана": (("B1…", "v1", "v2", "v3", "v4"),),
    "B5 считают, их видели": (("B5…", "t1", "t2", "v1", "v2", "v3"),),
    "B5 пересчитали: одну видели, две проданы": (("продали", 4), ("B5", "v3")),
    "B1 пересчитали, номера заявки в книге нет": (("B1", "v4"), ("прежние",)),
}


async def оборвали(как, обрыв=0, насмерть=False, увезли=False):
    """Снятие, упавшее на N-й записи, и доделка списком через минуту с лишним.
    Ответ: (сколько записей было, что вышло)."""
    код = {v: k for k, v in КОД.items()}
    async with Мир() as м:
        await м.лист(B1, {ВИНО: 4}, {ВИНО: ["v1", "v2", "v3", "v4"]}); await м.лист(B5, {ВИНО: 2}, {ВИНО: ["t1", "t2"]})
        await м.лист(B3, {ВИНО: 0})
        mid = await м.заявка((B1, B5, ВИНО, 4))
        идут = {}
        for что, *коды in ДО_ОБРЫВА[как]:
            if что == "B1…":                                      # начали до скана: стояла на полке
                идут[B1] = await м.начать(B1); await м.камера(B1, идут[B1], *коды)
        await м.отдать(mid, B5, "v1", "v2", "v3")
        for что, *коды in ДО_ОБРЫВА[как]:
            if что == "продали":
                await м.продать(B5, ВИНО, *коды)
            elif что == "прежние":                                # отдавали до 31 дек 2026
                await db._db.stock_transfers.update_many({}, {"$unset": {"move_id": ""}})
            elif что != "B1…":
                o = код[что[:2]]
                ключ = await м.начать(o); await м.камера(o, ключ, *коды)
                if что.endswith("…"): идут[o] = ключ
                else: await м.завершить(o, ключ)
        with База(обрыв=обрыв, насмерть=насмерть) as б:
            r = await м.снять(mid, B5)
            for _ in range(40): await asyncio.sleep(0)            # соседние записи, если живы, доходят сами
        t, посреди = await м.задача(mid, B5), await м.история()
        # Что сейчас скажет история: ещё не сняли — едут три, возвращают — ноль.
        ждём = 3 if not t.get("cancelled_at") else 0 if t.get("back_run") else None
        if увезли and await м.где("v3") == "B5":
            await м.везти("v3", B3)
        ЧАСЫ[0] += timedelta(seconds=40)
        t = await м.live(mid, B5)
        рано = bool(обрыв) and t["back_run"]                      # за сорок секунд никто не берётся
        ЧАСЫ[0] += timedelta(seconds=70)
        if обрыв and not t["back_run"] and t["status"] != "cancelled":
            await м.снять(mid, B5)                                # упало раньше, чем заявку сняли: нажали ещё раз
        await asyncio.gather(м.live(mid, B5), м.live(mid, B5))
        итоги = {КОД[o]: await м.завершить(o, ключ) for o, ключ in идут.items()}
        return б.записей, {
            "склад": await м.весь_склад(), "где": await м.где("v1", "v2", "v3", "v4"), "записано": await запись(mid),
            "ревизии": итоги, "ленты": [(await м.лента(o, ВИНО))[0] for o in (B1, B5)],
            "ответ": итог(await м.снять(mid, B5)), "привезли": (await м.история())["B5"][0]}, (
            r.get("ok"), рано, ждём is None or посреди["B5"][0] == ждём), await по_местам(м)


async def часть_обрыва(какие=None):
    шапка("── Г. обрыв на каждой записи ─────────────────────────────────────")
    for как in какие or ДО_ОБРЫВА:
        n, цело, (ок, _, _), места = await оборвали(как)
        нет = {"sold": 2} if "проданы" in как else {}
        ушло = " ".join(["B1"] * 4) if not нет else "B5 B5 B1 B1"
        eq(f"Г {как}: вернулись", (ок, цело["где"], цело["ответ"], цело["записано"][1], цело["привезли"]),
           (True, ушло, {"B1": (3 - sum(нет.values()), нет)}, None, sum(нет.values())))
        eq(f"Г {как}: склад прежний", цело["склад"], {"B1": {ВИНО: 4}, "B5": {ВИНО: 2}} if not нет else {"B1": {ВИНО: 2}})
        eq(f"Г {как}: идущая ревизия вышла без расхождений", [v for v in цело["ревизии"].values() if v], [])
        плохо, рано, места_не_те = [], set(), []
        for k in range(1, n + 1):
            for насмерть in (False, True):
                _, вышло, (ок, рань, посреди_верно), _ = await оборвали(как, k, насмерть)
                рано.add(рань)
                if вышло != цело or not посреди_верно:
                    плохо.append((k, насмерть, посреди_верно, {q: v for q, v in вышло.items() if v != цело[q]}))
            _, вышло, _, места = await оборвали(как, k, True, увезли=True)
            if not нет and (not места or вышло["записано"][1]):
                места_не_те.append((k, вышло))
        eq(f"Г {как}: обрыв на любой из {n} записей — кончилось тем же, «привезли» посреди — ноль", плохо, [])
        eq(f"Г {как}: … а одну за это время увезли — склад по местам", места_не_те, [])
        eq(f"Г {как}: … раньше минуты никто не берётся", True in рано, True)


async def часть_аренды():
    шапка("── Г. база отвечает медленно ─────────────────────────────────────")
    ряд = [f"v{i}" for i in range(25)]
    for пауза, взялись in ((50, 1), (70, 2)):
        async with Мир() as м:
            await м.лист(B1, {ВИНО: 25}, {ВИНО: ряд}); await м.лист(B5, {ВИНО: 1}, {ВИНО: ["t1"]})
            mid = await м.заявка((B1, B5, ВИНО, 25)); await м.отдать(mid, B5, *ряд)
            прежняя, вернуть, звали, n = MV._give_back, SR.back_by_code, [], [0]
            async def считать(*a): звали.append(1); return await прежняя(*a)
            async def медленно(*a):                                # каждые десять бутылок проходит пауза, и список опрашивают
                n[0] += 1
                if n[0] in (5, 15, 25):
                    ЧАСЫ[0] += timedelta(seconds=пауза); await MV.live()
                return await вернуть(*a)
            MV._give_back, SR.back_by_code = считать, медленно
            try:
                await м.снять(mid, B5)
            finally:
                MV._give_back, SR.back_by_code = прежняя, вернуть
            ЧАСЫ[0] += timedelta(seconds=90); await м.live(mid, B5)
            eq(f"Г по {пауза} секунд на десять бутылок: {'доделывать никто не взялся' if взялись == 1 else 'взялся другой'}",
               min(len(звали), 2), взялись)
            eq("Г … вернулись все, один раз", (await запись(mid), await м.весь_склад(), await м.книга()),
               (({"B1": (25, sorted(ряд), {})}, None), {"B1": {ВИНО: 25}, "B5": {ВИНО: 1}}, []))
    async with Мир() as м:                                       # оборванный возврат увидели двое разом
        await полки(м)
        mid = await м.заявка((B1, B5, ВИНО, 2)); await м.отдать(mid, B5, "v1", "v2")
        with База(обрыв=4, насмерть=True):
            await м.снять(mid, B5)
        ЧАСЫ[0] += timedelta(seconds=90)
        прежняя, звали = MV._give_back, []
        async def считать(*a): звали.append(1); return await прежняя(*a)
        MV._give_back = считать
        try:
            with Вклинить("move_back_take", MV.live):
                await MV.live()
        finally:
            MV._give_back = прежняя
        eq("Г доделывает один из двоих", (len(звали), await запись(mid), await по_местам(м)),
           (1, ({"B1": (2, ["v1", "v2"], {})}, None), True))


# ── В, продолжение: сравнение с той же историей без перемещения ────────────
def _сочетания(все=False) -> list:
    """Ревизия только у отдающего и только у получателя — каждая; у обоих —
    каждое двадцать девятое сочетание (все — все 1040)."""
    a, b = _ревизии(True), _ревизии(False)
    оба = [{B1: x, B5: y} for x in a for y in b]
    return [{}] + [{B1: x} for x in a] + [{B5: y} for y in b] + (оба if все else оба[::29])


async def часть_в(доля=0, долей=1, ряд=None):
    ряд = (ряд or _сочетания(bool(os.environ.get("CANCEL_ALL"))))[доля::долей]
    шапка(f"── В. ревизия по пути: {len(ряд)} историй, каждая — с перемещением и без ──")
    for рев in ряд:
        имя = "В " + ("ревизий не было" if not рев else ", ".join(
            f"{КОД[o]}: начата {s}, скан {a}–{b}, везомые {x or 'не видела'}, завершена {f}" for o, (s, a, b, x, f) in рев.items()))
        с, следующие, сдвиг, итоги, ленты = await _история(True, рев)
        без, _, _, итоги0, ленты0 = await _история(False, рев)
        eq(f"{имя} — склад как без перемещения", с, без)
        eq(f"{имя} — следующие ревизии сошлись и склад не сдвинули", (следующие, сдвиг), ({}, True))
        eq(f"{имя} — ленты сходятся", ленты, ленты0)
        if рев.get(B1, (0,) * 5)[3:] == (2, 3):                  # стояла отложенной под камерой, вернулась до конца ревизии
            eq(f"{имя} — излишком B1 она не вышла", итоги["B1"], итоги0["B1"])


# ── Д. экран ───────────────────────────────────────────────────────────────
STAR_СТРАНИЦА = os.environ.get("CANCEL_PAGE") or os.path.join(ROOT, "owner", "index.html")
ОПЕРАТОР_СТРАНИЦА = os.environ.get("CANCEL_OP") or os.path.join(ROOT, "operator", "index.html")


def _кусок(txt, начало):
    """Функция страницы (или const с объектом) целиком — от начала до парной
    скобки; const без объекта — до конца строки."""
    i = txt.index(начало)
    if начало.startswith("const ") and not начало.endswith("{"):
        return txt[i:txt.index("\n", i)] + "\n"
    j, глубина = txt.index("{", txt.index(")", i) if "function" in начало else i), 0
    for k in range(j, len(txt)):
        глубина += {"{": 1, "}": -1}.get(txt[k], 0)
        if not глубина:
            return txt[i:k + 1] + ";\n"
    raise ValueError(начало)


НОДА = r"""
const вход = JSON.parse(require('fs').readFileSync(0, 'utf8')), вышло = {};
const текст = h => String(h).replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0\u202f]+/g, ' ').trim();
const ICO_CHEV = '', _SC_CHEV = '', _mvhSpan = () => '', _mvhAt = () => '', _rcvMe = () => 'Старший';
const MVO = {tasks: [], busy: false, fold: new Set()}, MVH = {open: new Set()}, MVB = {sure: ''}, _mvMine = () => true;
let окно = null, тост = [], зов = [], ответы = [], грузили = 0, ждём = null;
const closePinPop = () => { окно = null; }, _toast = (t, ms) => тост.push([текст(t), /\d /.test(t) ? 'рвётся' : '', ms]);
const mvoLoad = () => { грузили++; };
globalThis.Telegram = {WebApp: {HapticFeedback: {notificationOccurred(){}}}};
const ownerApi = {ownerFetch: async (u, o) => { зов.push([decodeURIComponent(u), o.method || 'GET', o.body || o.params]); const r = ответы.shift();
  if(ждём) await ждём; if(!r || r.__err) throw new Error('сеть'); return r; }};
const узел = () => ({innerHTML: '', disabled: false, id: {}, querySelector(s){
  const m = this.innerHTML.match(new RegExp(`<button class="([^"]*)" id="${s.slice(1)}">([^<]*)<`));
  return m ? (this.id[s] = this.id[s] || {textContent: m[2], disabled: false, className: m[1]}) : null; }});
const document = {createElement: узел, body: {append(back, box){ окно = {back, box}; }}};
//КОД
const снова = () => { тост = []; зов = []; грузили = 0; };
// Окна может не быть, а тоста — не появиться: это ответ проверке, а не падение.
const жми = s => окно ? s ? окно.box.querySelector(s).onclick() : окно.back.onclick() : null, сказано = () => (тост[0] || [''])[0];
const видно = () => окно && [текст(окно.box.innerHTML.split('<button')[0]), ...['#mvxGo', '#mvxNo'].map(s => {
  const b = окно.box.querySelector(s); return [b.textContent, b.className, b.disabled]; })];
(async () => {
  for(const [имя, x] of Object.entries(вход.миры)){
    const в = вышло[имя] = {}, t = x.до;
    MVO.tasks = [t]; снова(); ответы = [x.окно, x.снятие];
    const кнопка = {disabled: false};
    await mvoCancel(t.move_id, t.district, кнопка);
    в.окно = видно(); в.зовОкна = зов; в.кнопка = кнопка.disabled;
    if(окно){
      зов = []; await жми('#mvxGo');
      в.послеЗов = зов; в.закрыто = !окно; в.тост = тост; в.грузили = грузили;
    }
    if(x.после){
      MVO.fold = new Set((x.после.sources || []).map(s => `${x.после.move_id}|${x.после.district}|${s.district}`));
      в.карточка = текст(_mvoTakeHtml([x.после], 'Старший'));
      в.полоса = _mvoTakeHtml([x.после], 'Старший').match(/width:(\d+)%/)[1];
      MVO.fold = new Set(); в.свёрнуто = текст(_mvoTakeHtml([x.после], 'Старший'));
      в.оператор = текст(_mvbTasks([x.после]));
    }
    в.история = (x.история || []).map(p => { MVH.open = new Set([`${p.mid}:${p.to}:${p.from}`]); return текст(mvhPair(p, '')); });
  }
  // Ответы, которых сценарием не получить, — на той же заявке.
  const x = вход.миры[вход.ошибки], в = вышло.ошибки = {}, t = x.до;
  MVO.tasks = [t];
  for(const e of ['done', 'cancelled', 'gone', 'x', null]){
    снова(); окно = null; ответы = [e ? {ok: false, error: e} : {__err: 1}];
    try{ await mvoCancel(t.move_id, t.district, null); }catch(x){ тост.push(['упало']); } в['окно ' + e] = [!!окно, сказано(), грузили];
    снова(); ответы = [x.окно, e ? {ok: false, error: e} : {__err: 1}, x.снятие];
    await mvoCancel(t.move_id, t.district, null); await жми('#mvxGo');
    в['снятие ' + e] = [!!окно, сказано(), окно ? видно().slice(1) : null];
    if(окно){ тост = []; await жми('#mvxGo'); в.сноваНажал = [!!окно, сказано()]; }
  }
  снова(); ответы = [x.окно, {...x.снятие, back_run: true, sources: x.снятие.sources.map(s => ({...s, back: 0, back_lines: [], back_left: []}))}];
  await mvoCancel(t.move_id, t.district, null); await жми('#mvxGo'); в.возвращается = сказано();
  // Пока сервер возвращает: окно не закрыть и второй раз не нажать.
  снова(); ответы = [x.окно, x.снятие]; await mvoCancel(t.move_id, t.district, null);
  let пустить; ждём = new Promise(r => { пустить = r; }); зов = [];
  const жмём = [жми('#mvxGo'), жми('#mvxGo')]; жми(); жми('#mvxNo');
  в.идёт = [(видно() || []).slice(1), зов.length]; пустить(); ждём = null; await Promise.all(жмём); в.кончилось = !окно;
  снова(); ответы = [x.окно]; await mvoCancel(t.move_id, t.district, null); жми('#mvxNo'); в.оставить = [!окно, зов.length];
  снова(); ответы = [x.окно]; await mvoCancel(t.move_id, t.district, null); жми(); в.мимо = [!окно, зов.length];
  снова(); MVO.busy = true; await mvoCancel(t.move_id, t.district, null); в.занято = зов.length; MVO.busy = false;
  // Страница новая, а сервер ещё прежний: на неначатую отвечает одним ok.
  снова(); const н = вход.миры['новая'].до; MVO.tasks = [н]; ответы = [{ok: true}];
  try{ await mvoCancel(н.move_id, н.district, null); await жми('#mvxGo'); }catch(e){} в.прежний = [сказано(), грузили];
  console.log(JSON.stringify(вышло));
})().catch(e => { console.error(e); process.exit(1); });
"""


async def _мир_экрана(дело, dst=B5, давно=False) -> dict:
    """Ответы сервера по заявке: до снятия, окно, снятие, после, история.
    давно — сняли до 31 дек 2026: заявку закрыли, а про бутылки не записано."""
    async with Мир() as м:
        mid = await дело(м)
        до = await м.live(mid, dst)
        окно, снятие = await м.снять(mid, dst, dry=True), await м.снять(mid, dst) if not давно else {}
        if давно:
            await db.move_order_cancel(mid, dst, ЧАСЫ[0])
        return {"до": до, "окно": окно, "снятие": снятие, "после": await м.live(mid, dst),
                "история": (await м.история()).get(КОД[dst], (0, []))[1]}


def _страницы(вход):
    txt, оп = open(STAR_СТРАНИЦА, encoding="utf-8").read(), open(ОПЕРАТОР_СТРАНИЦА, encoding="utf-8").read()
    код = "".join(_кусок(txt, н) for н in (
        "function fmtQty(", "function pluralize(", "function escS(", "function _mvoСостав(", "const MVO_ST = {",
        "const MVO_SRC = {", "const MVX_WHY = {", "const _mvxWhy =", "const _mvxHas =", "function _mvxLeft(",
        "function _mvxRows(", "async function mvoCancel(", "function _mvxNo(", "function _mvxDone(", "function _mvoLines(",
        "const _mvxLow =", "function _mvxBlock(", "function _mvxLine(", "function _mvoDiff(", "function _mvoRecv(",
        "function _mvoTakeHtml(", "const MVH_ST = {", "function mvhPair("))
    код += "".join(_кусок(оп, н) for н in ("function plural(", "function _mvR(", "function _mvN(", "function _mvbTasks("))
    код += "const _esc = escS;\n"
    r = subprocess.run(["node", "-e", НОДА.replace("//КОД", код)], input=json.dumps(вход), capture_output=True, text=True,
                       timeout=60)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout)[-700:])
    return json.loads(r.stdout.splitlines()[-1])


async def _декабрь(м):
    ряд = {ВИНО: [f"v{i}" for i in range(9)], ВИСКИ: [f"w{i}" for i in range(6)], ВОДКА: [f"d{i}" for i in range(6)],
           ПИВО: [f"b{i}" for i in range(10)]}
    await м.лист(B1, {ВИНО: 9, ВИСКИ: 6, ВОДКА: 6, ПИВО: 5}, ряд); await м.лист(B5, {ВИСКИ: 1})
    mid = await м.заявка((B1, B5, ВИНО, 9), (B1, B5, ВИСКИ, 4), (B1, B5, ВОДКА, 4), (B1, B5, ПИВО, 2))
    await м.отдать(mid, B5, *ряд[ВИНО][:6], *ряд[ВИСКИ][:4], *ряд[ВОДКА][:4], *ряд[ПИВО][:4])
    return mid


async def _разные(м):
    await полки(м)
    mid = await м.заявка((B1, B5, ВИНО, 4), (B3, B5, ВИСКИ, 2), (B4, B5, ВОДКА, 2))
    await м.отдать(mid, B5, "z1", "z2", uid=104); await м.принять(mid, B5, B4, "z1", "z2")
    await м.отдать(mid, B5, "k1", uid=103)
    await м.отдать(mid, B5, "v1", "v2", "v3", "v4"); await м.принять(mid, B5, B1, "v1")
    await м.везти("v2", B3); await м.списать("v3")
    return mid


async def _пиво(м):
    await полки(м)
    mid = await м.заявка((B1, B5, ПИВО, 2), (B1, B5, ВИНО, 1))
    await м.отдать(mid, B5, "b1", "b2", "b3", "b4", "v1"); await м.продать(B5, ПИВО)
    return mid


async def _увезли(м):
    """Ничего не вернётся: одну увезли, другую перевезли заново, третью убрали."""
    await полки(м)
    mid = await м.заявка((B1, B5, ВИНО, 3)); await м.отдать(mid, B5, "v1", "v2", "v3")
    await м.везти("v1", B3); await м.везти("v2", B1); await м.везти("v2", B5); await м.удалить("v3")
    return mid


async def _новая(м):
    await полки(м)
    return await м.заявка((B1, B5, ВИНО, 2), (B3, B5, ВИСКИ, 1))


async def _одна(м):
    await полки(м)
    mid = await м.заявка((B1, B5, ВИНО, 2)); await м.отдать(mid, B5, "v1")
    return mid


async def часть_д():
    шапка("── Д. экран ─────────────────────────────────────────────────────")
    миры = {имя: await _мир_экрана(f, давно=имя == "давняя") for имя, f in (
        ("декабрь", _декабрь), ("разные", _разные), ("пиво", _пиво), ("увезли", _увезли), ("новая", _новая),
        ("давняя", _одна))}
    в = _страницы({"миры": миры, "ошибки": "декабрь"})
    ДВЕ = [["Снять", "crw-ask-b go", False], ["Оставить", "crw-ask-b no", False]]
    for имя, слова in (
            ("декабрь", "Вернётся на B1 14 бутылок и 2 коробки"),
            ("разные", "Вернётся на B1 1 бутылка Вернётся на B3 1 бутылка Не вернётся Приняли на B5 3 бутылки "
                       "Увезли на B3 1 бутылка Списали 1 бутылка"),
            ("пиво", "Вернётся на B1 1 бутылка и 1,5 коробки Не вернётся Продали 0,5 коробки"),
            ("увезли", "Не вернётся Убрали из реестра 1 бутылка Увезли на B3 1 бутылка Перевезли заново 1 бутылка"),
            ("новая", "Задача района исчезнет у водителей"),
            ("давняя", "Вернётся на B1 1 бутылка")):
        eq(f"Д окно ({имя}): что вернётся и что нет", в[имя]["окно"], ["Снять перемещение? " + слова, *ДВЕ])
        eq(f"Д окно ({имя}): спросили сервер, ничего не снимая", [("/".join(z[0].split("/")[-2:]), *z[1:]) for z in в[имя]["зовОкна"]],
           [] if имя == "новая" else [("cancel/plan", "GET", {"district": B5})])
        eq(f"Д нажали «Снять» ({имя}): один запрос, окно закрыто, список обновлён",
           ([(z[0].split("/")[-1], z[1], z[2]) for z in в[имя]["послеЗов"]], в[имя]["закрыто"], в[имя]["кнопка"]),
           ([("cancel", "POST", {"district": B5, "as": "Старший"})], True, False))
    for имя, слова in (
            ("декабрь", "Снято · вернулось на B1: 14 бутылок и 2 коробки"),
            ("разные", "Снято · вернулось: 2 бутылки · не вернулось: 5 бутылок"),
            ("пиво", "Снято · вернулось на B1: 1 бутылка и 1,5 коробки · не вернулось: 0,5 коробки"),
            ("увезли", "Снято · не вернулось: 3 бутылки"),
            ("новая", "Снято")):
        eq(f"Д итог ({имя}); число от слова не отрывается", ([t[:2] for t in в[имя]["тост"]], в[имя]["грузили"]),
           ([[слова, ""]], 1))
    eq("Д итог висит тем дольше, чем он длиннее", [в[i]["тост"][0][2] for i in ("новая", "декабрь", "разные")], [1600, 2600, 3600])
    for имя, слова, полоса in (
            ("декабрь", "снято Старший B5 Район 5 · вернулось 16 из 16 ед 100% из B1 Район 1 4 позиции · 17 бутылок и 2 коробки · "
                        "вернулось 16 из 16 16 / 19", "100"),
            ("разные", "снято Старший B5 Район 5 · вернулось 2 из 7 ед 29% "
                       "из B1 Район 1 1 позиция · 4 бутылки · вернулось 1 из 4 4 / 4 Приняли на B5 1 бутылка Увезли на B3 1 бутылка Списали 1 бутылка "
                       "из B3 Район 3 1 позиция · 2 бутылки · вернулось 1 из 1 1 / 2 "
                       "из B4 Район 4 1 позиция · 2 бутылки · принял Водитель B5 2 / 2", "29"),
            ("пиво", "снято Старший B5 Район 5 · вернулось 2,5 из 3 ед 83% из B1 Район 1 2 позиции · 1 бутылка и 2 коробки · "
                     "вернулось 2,5 из 3 3 / 3 Продали 0,5 коробки", "83"),
            ("увезли", "снято Старший B5 Район 5 · вернулось 0 из 3 ед 0% из B1 Район 1 1 позиция · 3 бутылки · вернулось 0 из 3 3 / 3 "
                       "Убрали из реестра 1 бутылка Увезли на B3 1 бутылка Перевезли заново 1 бутылка", "0"),
            ("новая", "снято Старший B5 Район 5 · приняли 0 из 3 ед 0% из B1 Район 1 1 позиция · 2 бутылки · снято 0 / 2 "
                      "из B3 Район 3 1 позиция · 1 бутылка · снято 0 / 1", "0"),
            ("давняя", "снято Старший B5 Район 5 · приняли 1 из 2 ед 50% из B1 Район 1 1 позиция · 2 бутылки · снято 1 / 2", "50")):
        eq(f"Д карточка снятой ({имя})", (в[имя]["свёрнуто"], в[имя]["полоса"]), (слова, полоса))
    eq("Д в позиции — сколько вернулось и почему не вся", [t in в["разные"]["карточка"] for t in (
        "бутылки · вернулось 1 · приняли на B5 1 · увезли на B3 1 · списали 1 4 / 4", "Chivas Regal 12Y 1 ltr бутылки 1 / 2")], [True, True])
    eq("Д … причина — только у своей позиции", [t in в["пиво"]["карточка"] for t in (
        "Heineken 0.33 can коробки · вернулось 1,5 · продали 0,5 2 / 2", "Jacob Creek Shiraz 0.75 бутылки · вернулось 1 1 / 1")], [True, True])
    eq("Д … а вернулись все — лишнего не пишем", "бутылки 6 / 9" in в["декабрь"]["карточка"], True)
    СТОРОНЫ = "Отсканировал Водитель B{} Передачу сняли"
    for имя, слова in (
            ("декабрь", ["B1 → B5 Район 1 → Район 5 вернулось 16 из 16 · 4 позиции снято " + СТОРОНЫ.format(1) + " Jacob Creek Shiraz 0.75 6 из 9 бут "
                         "Chivas Regal 12Y 1 ltr 4 бут Absolut 1 ltr 4 бут Heineken 0.33 can 2 кор"]),
            ("разные", ["B1 → B5 Район 1 → Район 5 вернулось 1 из 4 · 1 позиция снято " + СТОРОНЫ.format(1) + " Приняли на B5 1 бутылка Увезли на B3 1 бутылка "
                        "Списали 1 бутылка Jacob Creek Shiraz 0.75 вернулось 1 · приняли на B5 1 · увезли на B3 1 · списали 1 4 бут",
                        "B3 → B5 Район 3 → Район 5 вернулось 1 из 1 · 1 позиция снято " + СТОРОНЫ.format(3) + " Chivas Regal 12Y 1 ltr 1 из 2 бут",
                        "B4 → B5 Район 4 → Район 5 2 единицы · 1 позиция принято Отсканировал Водитель B4 Принял Водитель B5 Absolut 1 ltr 2 бут"]),
            ("новая", []),
            ("давняя", ["B1 → B5 Район 1 → Район 5 1 единица · 1 позиция снято " + СТОРОНЫ.format(1) + " Jacob Creek Shiraz 0.75 1 из 2 бут"])):
        eq(f"Д история ({имя})", sorted(в[имя]["история"]), слова)
    for имя, слова in (("декабрь", "B1 → B5 снята 4 позиции · вернулось 16 из 16 ед. · Старший"),
                       ("пиво", "B1 → B5 снята 2 позиции · вернулось 2,5 из 3 ед. · Старший"),
                       ("новая", "B1, B3 → B5 снята 2 позиции · отдали 0 из 3 ед. · Старший"),
                       ("давняя", "B1 → B5 снята 1 позиция · отдали 1 из 2 ед. · Старший")):
        eq(f"Д у оператора ({имя})", в[имя]["оператор"], слова)
    о = в["ошибки"]
    for e, слова in (("done", "Уже приняли"), ("cancelled", "Уже снято"), ("gone", "Заявки уже нет"), ("x", "Не удалось снять"),
                     ("null", "Не удалось снять")):
        eq(f"Д сервер отказал до окна ({e}): окна нет, список обновлён", о[f"окно {e}"], [False, слова, 1])
        eq(f"Д сервер отказал при снятии ({e})", о[f"снятие {e}"], [e == "null", слова, ДВЕ if e == "null" else None])
    eq("Д связь оборвалась: окно осталось, со второго раза сняли", о["сноваНажал"],
       [False, "Снято · вернулось на B1: 14 бутылок и 2 коробки"])
    eq("Д возврат ещё идёт — числа не выдумываем", о["возвращается"], "Снято · бутылки возвращаются")
    eq("Д пока снимает: «Снимаю…», второй раз не нажать, окно не закрыть", (о["идёт"], о["кончилось"]),
       ([[["Снимаю…", "crw-ask-b go", True], ["Оставить", "crw-ask-b no", True]], 1], True))
    eq("Д сервер ещё прежний: снял — так и сказано", о["прежний"], ["Снято", 1])
    eq("Д «Оставить» и мимо окна — закрыто, не снято", (о["оставить"], о["мимо"], о["занято"]), ([True, 1], [True, 1], 0))


# ── Е. чуткость ────────────────────────────────────────────────────────────
ЧАСТИ = {"а": часть_а, "б": часть_б, "т": часть_т, "г": часть_г, "г2": часть_г2, "р": часть_аренды, "д": часть_д,
         "в": lambda: часть_в(ряд=[r for r in _сочетания() if len(r) < 2]), "о": часть_обрыва, "у": lambda: часть_бури(0, 60)}
# (имя, части, файл, что, на что[, сколько раз встречается]) — испорченное правило и
# какие части его ловят. Поймана — только провалом пункта: упавший прогон не в счёт.
D, S, M, СТР, ОП = "db.py", "stock_routes.py", "move_routes.py", "owner/index.html", "operator/index.html"
ПОРЧИ = (
    # ── заявка и реестр
    ("списание ждёт решения — а бутылку возвращают", "т", D, '"pending": w.get("state") == "pending",', '"pending": False,'),
    ("списанную в эту же секунду везут (приход)", "г2", D, '**(QR_LIVE if back_of else {})},\n        {"$set": {"district": to', '},\n        {"$set": {"district": to'),
    ("списанную в эту же секунду везут (вычёркивание)", "г2", D, '{"$exists": False}, **(QR_LIVE if back_of else {})},', '{"$exists": False}},'),
    ("вернувшаяся приходом не помечена", "г2", D, '"$set": {"district": to, **({"back_of": back_of} if back_of else {})},', '"$set": {"district": to},'),
    ("вернувшаяся вычёркиванием не помечена", "г2", D, 'last.get("from") or "", **({"back_of": back_of} if back_of else {})},', 'last.get("from") or ""},'),
    ("отменяли переезд, которого уже нет, — а сказано «отменили»", "г2", D, "return last if r.matched_count else None", "return last"),
    ("код записали в уже снятую задачу", "г", D, '{"_id": mid, "status": "open", f"tasks.{district}.cancelled_at": None},\n        {"$addToSet": {f"{g}.codes"', '{"_id": mid},\n        {"$addToSet": {f"{g}.codes"'),
    ("код не записался, а скан об этом не знает", "г", D, '"$inc": {f"{g}.codes_q": float(qty)}})\n    return r.matched_count > 0', '"$inc": {f"{g}.codes_q": float(qty)}})\n    return True'),
    ("заявка закрылась, пока бутылки возвращаются", "г2", D, ' or t.get("back_run") for t in tasks):', " for t in tasks):"),
    ("сняли двое: записан второй", "г2", D, 'f"{t}.done_at": None, f"{t}.cancelled_at": None}\n        if fresh:', 'f"{t}.done_at": None}\n        if fresh:'),
    ("оператор снял начатую в эту же секунду", "б", D, "        if fresh:\n", "        if False:\n"),
    ("сняли, хотя последнюю пару приняли", "г2", D, "        if srcs:\n", "        if False:\n"),
    ("принята одна пара — и всю задачу уже не снять", "б", D, 'q["$or"] = [{f"{t}.give.{s}.accepted_at": None} for s in srcs]', 'q["$and"] = [{f"{t}.give.{s}.accepted_at": None} for s in srcs]'),
    ("за оборванный возврат берётся каждый", "р", D, '{"_id": mid, k: was}, {"$set": {k: now}}', '{"_id": mid}, {"$set": {k: now}}'),
    ("вернулись, а «возвращается» осталось", "а", D, '{"$unset": {f"{t}.back_run": ""}, **({"$set": sets} if sets else {})}', '{"$set": sets}'),
    ("что вышло — не записано", "а", D, '**({"$set": sets} if sets else {})}', "}"),
    # ── что вернётся
    ("переезд без номера заявки", "т", S, '**({"move_id": move_id} if move_id else {})})', "})"),
    ("в списке переездов у возврата нет второй стороны", "т", S, 'r.update(r.pop("pair", None) or {})', 'r.pop("pair", None)'),
    ("в ленте у возврата нет второй стороны", "т", S, 'путь = {**m, **(m.get("pair") or {})}', "путь = m"),
    ("вернули сами — а она «увезена»", "т", S, '"home" if at == src or d.get("back_of")', '"home" if d.get("back_of")'),
    ("вернувшуюся увезли — «не вернулась»", "г2", S, ' or d.get("back_of") == f"{mid}/{dst}"', ""),
    ("у другой задачи этой же заявки — тоже «вернулась»", "т", S, 'd.get("back_of") == f"{mid}/{dst}"', 'str(d.get("back_of")).startswith(mid)'),
    ("убранную из реестра возвращают", "т", S, '               else "gone" if st == "deleted"\n', ""),
    ("списанную возвращают", "т", S, '"written" if st != "active" or code in ждут', '"written" if code in ждут'),
    ("ждущую решения возвращают", "т", S, '"written" if st != "active" or code in ждут', '"written" if st != "active"'),
    ("отданную охране возвращают", "т", S, '            | {e["code"] for e in await db.guard_pending_codes()}) if docs else set()', "            ) if docs else set()"),
    ("увезённую возвращают", "т", S, '"moved" if at != dst or not наш', '"moved" if False'),
    ("чужой переезд той же дорогой — за свой", "т", S, '"moved" if at != dst or not наш', '"moved" if at != dst'),
    ("возврат непринятого — за отдачу", "т", S, ' and not row.get("move_back")\n               and (not row', "\n               and (not row"),
    ("переезд другой заявки — за свой", "т", S, ' and (row.get("move_id") or mid) == mid)))', ")))"),
    ("сканы до 31 дек — чужие", "т", S, '(row.get("move_id") or mid) == mid', 'row.get("move_id") == mid'),
    ("свободный переезд — за перемещение", "т", S, '(row.get("by_kind") == "move" and (row.get("move_id") or mid) == mid)', '((row.get("move_id") or mid) == mid)'),
    ("окно обещало одно, вышло другое: вернувшиеся не в счёте", "т", S, "await _back_sides(едут, docs, dst), уже)", "await _back_sides(едут, docs, dst))"),
    # ── продано
    ("проданное возвращают", "т", S, 'v.update(why="sold", plus=False, minus=False, sync=[])', "pass"),
    ("продано — судим по остатку: завезли после — и снова «цело»", "т", S, 'можно[(pid, "row")], можно[(pid, "count")] = есть[pid] - без[pid], без[pid]', 'можно[(pid, "row")], можно[(pid, "count")] = есть[pid], есть[pid]'),
    ("в снимке: цело — сколько было, а не сколько осталось", "т", S, 'есть[pid] - без[pid], без[pid]', "есть[pid] - без[pid], 99"),
    ("не увидели на ревизии — значит, цела", "т", S, "есть[pid] - без[pid] - sum(", "99 - sum("),
    ("увиденные ревизией — ещё и вместо проданных", "т", S, '                v["qty"] for v in те if v["pid"] == pid and v["has"] == "count")', "                0 for v in те)"),
    ("не увидели на ревизии: судим по нынешнему остатку", "т", S, "есть = await on_stock_many(dst, pids, until=до) if мимо else {}", "есть = await on_stock_many(dst, pids) if мимо else {}"),
    ("проданы поздние, а не ранние", "т", S, "for v in reversed(стоят + мимо):", "for v in стоят + мимо:"),
    # ── как вернуть на склад
    ("отдающего пересчитали без неё — прихода нет", "т", S, '(снят[src] and not держит[src])', "False"),
    ("отдающего пересчитали с нею — приход второй раз", "в", S, '(снят[src] and not держит[src])', "снят[src]"),
    ("отдающего считают без неё — вычеркнули", "в", S, " or bool(идут.get(src) and not видели[src])", ""),
    ("получателя пересчитали с нею — расхода нет", "в", S, 'v["minus"] = держит[dst] or bool(видели[dst])', 'v["minus"] = bool(видели[dst])'),
    ("получателя считают с нею — осталась в его снимке", "в", S, 'v["minus"] = держит[dst] or bool(видели[dst])', 'v["minus"] = держит[dst]'),
    ("получателя пересчитали без неё — расход лёг на другую", "в", S, "держит[o] = снят[o] and await _life_held(L, o, глаз[o], сканы.get((o, глаз[o][\"day\"], code)), ())", "держит[o] = снят[o]"),
    ("скан идущей ревизии остался «чужим»", "в", S, '[] if v["plus"] else видели[src]', "[]"),
    ("внесённую заново вычеркнули из прежней жизни", "т", S, 'again=bool(снова and t and снова > t)', "again=False"),
    ("бутылка вернулась, а строка книги осталась", "а", S, 'if row and not await db.delete_stock_transfer(v["tid"]):', "if False:"),
    ("склад, открытый до правки книги, так и остался", "г2", S, "    if n:\n        base_drop()\n        log.warning(f\"[stock] {mid}/{dst}: строк", "    if n:\n        log.warning(f\"[stock] {mid}/{dst}: строк"),
    ("строка не удалилась — и ладно", "о", S, 'if row and not await db.delete_stock_transfer(v["tid"]):\n            return False', 'if row and not await db.delete_stock_transfer(v["tid"]):\n            pass'),
    ("двинули обе стороны, когда пересчитана одна", "т", S, 'гасим = "" if обе or not row else "to" if v["plus"] else "from"', 'гасим = ""'),
    ("погасили не ту сторону", "т", S, 'гасим = "" if обе or not row else "to" if v["plus"] else "from"', 'гасим = "" if обе or not row else "from" if v["plus"] else "to"'),
    ("у прежней строки без номера заявки номер не появился", "о", S, '"pair": {"from": src, "to": dst}, "move_id": mid})', '"pair": {"from": src, "to": dst}})'),
    # ── обрыв
    ("строка, которой реестр не знает, осталась", "г2", S, '        if str(r["_id"]) not in ездила:\n', "        if False:\n"),
    ("погашенную сторону не вернули", "г", S, '        elif r.get("pair") and not r.get("move_back")', "        elif False"),
    ("погашенную вернули и у вернувшихся", "о г2", S, ' and not any(\n                b.get("move_back") and b["code"] == r["code"] and str(b["_id"]) in ездила for b in свои):', ":"),
    ("строку соседнего района убрали посреди его скана", "г2", S, '.get("from" if r.get("move_back") else "to") == dst]', "]"),
    # ── снятие
    ("принятая пара после снятия — «снято»", "б", M, '    if g.get("accepted_at"):\n        return "done" if g.get("accept_ok", True) else "diff"\n    if task.get("cancelled_at"):\n        return "cancelled"\n', '    if task.get("cancelled_at"):\n        return "cancelled"\n    if g.get("accepted_at"):\n        return "done" if g.get("accept_ok", True) else "diff"\n'),
    ("скан не заметил, что задачу сняли", "г", M, "    if not await db.move_give_code(mid, oid, src, code, add):", "    await db.move_give_code(mid, oid, src, code, add)\n    if False:"),
    ("скан не вернул место в строке", "г", M, "        await db.move_line_unreserve(mid, oid, idx, add)\n        log.info(", "        log.info("),
    ("оборванное некому доделать", "о", M, "            if await _back_resume(mid, oid, t):", "            if False:"),
    ("в истории снятое — привезённое", "а", M, 'p["got"] if сняли and p["back_run"] else p["back"] if сняли else 0', "0"),
    ("пока возвращают, в истории «привезли»", "о", M, 'p["got"] if сняли and p["back_run"] else p["back"] if сняли else 0', 'p["back"] if сняли else 0'),
    ("оператор снимает и начатую", "б", M, "await db.move_order_cancel(mid, district, _now(), fresh=True)", "await db.move_order_cancel(mid, district, _now())"),
    ("принятая неровно: пришедшее без скана — не принято", "б", M, " + без.get(l.get(\"id\"), 0.0)", ""),
    ("принятая неровно — принята вся", "б", M, 'if ровно else float(l.get("recv") or 0)', 'if g.get("accepted_at") else float(l.get("recv") or 0)'),
    ("принятую пару возвращают", "б", M, '        if not g.get("accepted_at"):\n            принято', "        if True:\n            принято"),
    ("принятую сканом бутылку возвращают", "б", M, 'if str(c) not in принято]', "]"),
    ("не сказано, на какой район увезли", "т", M, '**({"at": OFFICE_CODES.get(at, "")} if at and at != oid else {}),', ""),
    ("после неудачи книгу к реестру не приводят", "г о", M, "            сошлось &= all(await", "            all(await"),
    ("отметка по ходу возврата не обновляется", "р", M, "            if not await db.move_back_take(mid, oid, взяли, сейчас):\n                return\n            взяли = сейчас\n", ""),
    ("доделывать берутся сразу", "о", M, "BACK_WAIT = 60 ", "BACK_WAIT = 0 "),
    ("окно само снимает", "а", M, '        if dry:\n            return {"ok": True, "dry": True,', '        if False:\n            return {"ok": True, "dry": True,'),
    ("принятую целиком задачу снимают", "а", M, '        if task.get("done_at"):\n            return {"ok": False, "error": "done"}\n', ""),
    ("приняли раньше нажатия — «снято»", "г", M, '        if not взяли and not task.get("cancelled_at"):', "        if False:"),
    ("окно по снятой показывает возврат снова", "а", M, '    elif dry:\n', "    elif False:\n"),
    ("заявку, закрытую целиком, снимают", "б", M, 'if not task or doc.get("status") == "cancelled":', "if not task:"),
    ("кто снял — не записано", "а", M, '{"name": by, "id": int(tgid or 0)}, "back_run"', '{"name": "", "id": 0}, "back_run"'),
    ("ручка не слышит «только посмотреть»", "а", M, "r = await cancel(mid, район, by, tgid, dry=dry)", "r = await cancel(mid, район, by, tgid)"),
    ("без района — снимают и принятое", "б", M, "               if not t.get(\"done_at\") and not t.get(\"cancelled_at\")]\n        r = {", "               ]\n        r = {"),
    # ── экран STAR
    ("окно не спросило, сколько вернётся", "д", СТР, "  if(+x.got > 0){\n    MVO.busy = true; if(btn)", "  if(false){\n    MVO.busy = true; if(btn)"),
    ("не начатую — тоже с запросом", "д", СТР, "  if(+x.got > 0){\n    MVO.busy = true; if(btn)", "  if(true){\n    MVO.busy = true; if(btn)"),
    ("сервер отказал, а окно открылось", "д", СТР, "    if(!d || !d.ok) return _mvxNo(d);\n", ""),
    ("не вернётся — не сказано", "д", СТР, '`<div class="crw-ask-g">Не вернётся</div>${нет.map(([k, ls]) => row(k, ls)).join(\'\')}`', "''"),
    ("район, куда ничего не вернётся, — строкой с пустотой", "д", СТР, "return d.sources.filter(s => s.back > 0).map(s => row(", "return d.sources.map(s => row("),
    ("второе нажатие ушло на сервер", "д", СТР, "    if(да.disabled) return;\n    да.disabled = нет.disabled = true; да.textContent = 'Снимаю…';", "    нет.disabled = true; да.textContent = 'Снимаю…';"),
    ("окно закрывается посреди возврата", "д", СТР, "() => { if(!да.disabled) closePinPop(); };\n  да.onclick", "() => { closePinPop(); };\n  да.onclick"),
    ("связь оборвалась — кнопки остались мёртвыми", "д", СТР, "if(!r){ да.disabled = нет.disabled = false; да.textContent = 'Снять';", "if(!r){"),
    ("связь оборвалась — окно закрыто", "д", СТР, "if(!r){ да.disabled = нет.disabled = false;", "if(!r){ closePinPop();"),
    ("итога не видно", "д", СТР, "    _mvxDone(r);\n    mvoLoad();", "    mvoLoad();"),
    ("список после снятия прежний", "д", СТР, "    _mvxDone(r);\n    mvoLoad();", "    _mvxDone(r);"),
    ("итог: возврат ещё идёт, а числа названы", "д", СТР, "const части = r.back_run ? ['бутылки возвращаются']\n    : [", "const части = ["),
    ("итог: у двоих отдающих назван первый", "д", СТР, "да.length > 1 ? '' : ` на ${да[0].code}`", "` на ${да[0].code}`"),
    ("итог: не вернулось — не сказано", "д", СТР, "       нет.length ? `не вернулось: ${_mvoСостав(нет)}` : ''].filter(Boolean);", "       ''].filter(Boolean);"),
    ("итог: число оторвалось от слова", "д", СТР, ".replace(/(\\d) /g, '$1\\u00a0'), 1600 + 1000 * части.length)", ", 1600 + 1000 * части.length)"),
    ("«Уже приняли» — «Не удалось снять»", "д", СТР, "{done: 'Уже приняли', cancelled: 'Уже снято', gone: 'Заявки уже нет'}", "{}"),
    ("полкоробки — «1,5 коробка»", "д", СТР, "${кор % 1 ? 'коробки' : pluralize(кор,'коробка','коробки','коробок')}", "${pluralize(кор,'коробка','коробки','коробок')}"),
    ("карточка снятой считает принятое", "д", СТР, "const [стало, из] = возврат ? [+x.back || 0, x.got] : [x.got, x.need];", "const [стало, из] = [x.got, x.need];"),
    ("снятая давно — «вернулось 0»", "д", СТР, "const _mvxHas = s => +s.back > 0 || (s.back_left || []).length > 0;", "const _mvxHas = s => true;"),
    ("ничего не вернулось — «снято», будто и нечего было", "д", СТР, "const _mvxHas = s => +s.back > 0 || (s.back_left || []).length > 0;", "const _mvxHas = s => +s.back > 0;"),
    ("на карточке нет, что не вернулось", "д", СТР, "_mvoRecv(x, s) + _mvoDiff(s) + _mvxBlock(s, x.district_code)", "_mvoRecv(x, s) + _mvoDiff(s)"),
    ("сервер ещё прежний: снял — а экран упал", "д", СТР, "const src = r.sources || [];", "const src = r.sources;"),
    ("в позиции — чужие причины", "д", СТР, "const q = ls => ls.filter(v => v.id === l.id)", "const q = ls => ls"),
    ("вернулось всё, а у каждой позиции — приписка", "д", СТР, "       + _mvoLines(key, s.lines, (s.back_left || []).length\n", "       + _mvoLines(key, s.lines, true\n"),
    ("в истории снятое — «16 единиц»", "д", СТР, "${возврат ? escS(MVO_SRC.cancelled(p))\n            : `", "${false ? ''\n            : `"),
    ("в истории нет, что не вернулось", "д", СТР, "${возврат ? _mvxLeft([p], p.to_code).map(", "${false ? [].map("),
    ("в истории у каждой позиции — приписка", "д", СТР, "${возврат && (p.back_left || []).length\n", "${возврат\n"),
    ("поле ответа названо иначе", "д", СТР, "sources.forEach(s => (s.back_left || []).forEach(l => {", "sources.forEach(s => (s.left_lines || []).forEach(l => {"),
    # ── экран оператора
    ("у оператора снятое — «отдали»", "д", ОП, "t.status === 'cancelled' && (+t.back || t.back_run) ?", "false ?"),
    ("у оператора не начатая — «вернулось 0»", "д", ОП, "t.status === 'cancelled' && (+t.back || t.back_run) ?", "t.status === 'cancelled' ?"),
)
ДОЛЕЙ = max(2, min(8, (os.cpu_count() or 4) - 2))


async def сценарии(имена):
    for имя in имена:
        try:
            await ЧАСТИ[имя]()
        except Хватит:
            return
        except Exception as e:                               # noqa: BLE001
            import traceback
            if not ТИХО[0]: traceback.print_exc()
            FAIL.append(f"упал: {имя}: {type(e).__name__}: {e}")


def _процесс(**env):
    """Тихий прогон в своём процессе: {пунктов, провалы}."""
    r = subprocess.run([sys.executable, os.path.abspath(__file__)], capture_output=True, text=True, timeout=300,
                       env={**os.environ, "CANCEL_QUIET": "1", **env})
    try:
        return json.loads(r.stdout.splitlines()[-1])
    except (IndexError, ValueError):
        return {"пунктов": 0, "провалы": [f"упал: процесс кончился без ответа: {(r.stderr or r.stdout)[-300:]}"]}


def _испорченный(папка, порча):
    """Прогон с одним испорченным файлом — те части, которым это правило видно."""
    имя, части, файл, было, стало, *раз = порча
    txt = open(os.path.join(ROOT, *файл.split("/")), encoding="utf-8").read()
    if txt.count(было) != (раз[0] if раз else 1):
        return имя, None, f"образец встречается {txt.count(было)} раз"
    txt = txt.replace(было, стало)
    где = tempfile.mkdtemp(dir=папка)
    цель = os.path.join(где, os.path.basename(файл))
    with open(цель, "w", encoding="utf-8") as f: f.write(txt)
    if файл in (СТР, ОП):
        return имя, _процесс(CANCEL_PARTS=части, **{"CANCEL_PAGE" if файл == СТР else "CANCEL_OP": цель}), ""
    try:
        compile(txt, файл, "exec")
    except SyntaxError as e:
        return имя, None, f"испорченный код не разбирается: {e}"
    os.symlink(os.path.join(ROOT, "catalog.json"), os.path.join(где, "catalog.json"))
    return имя, _процесс(CANCEL_PARTS=части, CANCEL_PATCH=где), ""


def порчи(ряд=None):
    ряд = ряд or ПОРЧИ
    шапка(f"── Е. чуткость: {len(ряд)} порч, долями по {ДОЛЕЙ} ──────────────────────")
    with tempfile.TemporaryDirectory() as папка, ThreadPoolExecutor(ДОЛЕЙ) as ex:
        for имя, о, беда in ex.map(lambda p: _испорченный(папка, p), ряд):
            if о is None:
                eq(f"Е порча годится: {имя}", беда, "")
                continue
            пунктом = [f for f in о["провалы"] if not f.startswith("упал")]
            eq(f"Е поймана: {имя} — {(пунктом or ['—'])[0][:90]}", bool(пунктом) or о["провалы"][:2], True)


async def main():
    if ТИХО[0]:                                              # прогон доли или испорченной копии
        if os.environ.get("CANCEL_SHARE"):
            await eval(os.environ["CANCEL_SHARE"], globals())    # noqa: S307 — строку пишет main ниже
        else:
            await сценарии(os.environ["CANCEL_PARTS"].split())
        print(json.dumps({"пунктов": ПУНКТОВ[0], "провалы": FAIL}, ensure_ascii=False))
        return 1 if FAIL else 0
    await сценарии(("а", "б", "т", "г", "г2", "р", "д"))
    # Долгое — долями в своих процессах: ревизии, обрывы, бури.
    доли = ([(f"В ревизии по пути, доля {i + 1}", f"часть_в({i}, {ДОЛЕЙ})") for i in range(ДОЛЕЙ)]
            + [(f"Г обрыв на каждой записи — {как}", f"часть_обрыва([{как!r}])") for как in ДО_ОБРЫВА]
            + [(f"Г всё разом, бури {a}–{a + 59}", f"часть_бури({a}, {a + 60})") for a in range(0, 120, 60)])
    шапка(f"── В, Г. {len(доли)} долей, по {ДОЛЕЙ} разом ──────────────────────────────")
    with ThreadPoolExecutor(ДОЛЕЙ) as ex:
        for (имя, _), о in zip(доли, ex.map(lambda д: _процесс(CANCEL_SHARE=д[1]), доли)):
            ПУНКТОВ[0] += о["пунктов"]
            eq(f"{имя}: {о['пунктов']} пунктов", о["провалы"], [])
    if "--без-порч" not in sys.argv[1:] and not FAIL:
        порчи()
    print(f"\nИТОГ: {'все прошли' if not FAIL else f'провалено {len(FAIL)}: {FAIL[:12]}'} — пунктов {ПУНКТОВ[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
