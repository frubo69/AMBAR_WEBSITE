"""Ревизия у водителей выключена (владелец, 10 дек 2026: «все что касается
ревизий у водителей сейчас отключаем, просто кнопку делаем неактивной / это
тоже пока мешает … запускают их там не завершают»).

Через настоящие ручки (aiohttp, подпись телеграма) и код страницы водителя:
  • /brief отдаёт off: кнопка «Ревизия» на «Товаре» стоит на месте, но
    неактивна — при любом состоянии ревизии района и пока /brief не ответил;
  • начать ревизию водитель не может (409 audit_off), записи о ревизии нет;
  • скан не пишется и сам ревизию не начинает; отмена скана — отказ;
  • ревизию, начатую старшим в STAR, водитель не сканирует, не отменяет и не
    завершает: отказ приходит вместе с листом (страница, открытая до
    выключения, кладёт ответ на место листа), ревизия идёт дальше, отчётов нет;
  • лист и /brief читаются; без подписи и тест-водителю — как раньше;
  • STAR ведёт ревизию как вела;
  • AMBAR_DRIVER_AUDIT=1 возвращает ревизию водителям целиком."""
import asyncio, hashlib, hmac, json, os, re, subprocess, sys, tempfile, time
from datetime import datetime, timezone
from urllib.parse import urlencode
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("MONGO_URI", ""); os.environ.setdefault("AMBAR_OWNER_IDS", "1")
os.environ.pop("AMBAR_DRIVER_AUDIT", None)          # как на сервере: не задано — выключена
import logging
logging.disable(logging.CRITICAL)
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from mongomock_motor import AsyncMongoMockClient
import db, stock_routes as SR
import config_staff as staff
import driver_routes as DR, owner_auth, driver_audit as DA
import owner_routes, op_route

FAIL = []
def eq(name, got, want):
    ok = got == want
    print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)

D = "2026-12-10"; T0 = datetime(2026, 12, 10, 8, 0, tzinfo=timezone.utc)
SR._biz_day = lambda *a, **k: D
TOKEN = "123456:TEST"
DR.DRIVER_BOT_TOKEN = TOKEN
ROSTER = {201: {"name": "Водитель А", "district": "jvc"}, 202: {"name": "Водитель Б", "district": "bbay"},
          204: {"name": "Тест", "district": "jvc", "test": True}}
async def _nosync(*a, **k): return None
staff.sync = _nosync
staff.driver_by_tg = lambda uid: dict(ROSTER[uid]) if uid in ROSTER else None
staff.test_driver = lambda uid, force=False: None
owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)

SENT = []
async def _owners(kind, text, **k): SENT.append(("owner", kind))
async def _ops(text, district="", **k): SENT.append(("op", district))
owner_routes.notify_owners = _owners
op_route.send = _ops


def init_data(uid):
    pairs = {"auth_date": str(int(time.time())), "query_id": "q",
             "user": json.dumps({"id": uid, "first_name": "x"}, separators=(",", ":"))}
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    pairs["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(pairs)


def page_button():
    """Кнопка «Ревизия» кодом самой страницы водителя: что рисует audBtn при
    разных ответах /brief."""
    src = open(os.path.join(ROOT, "driver", "index.html"), encoding="utf-8").read()
    m = re.search(r"\nfunction audBtn\(\)\{.*?\n\}\n", src, re.S)
    eq("audBtn на странице найдена", bool(m), True)
    if not m:
        return {}
    css = re.search(r"\.wo-btn\.aud:disabled\{([^}]*)\}", src)
    eq("у неактивной кнопки свой вид", bool(css), True)
    eq("неактивная гасится цветом, а не прозрачностью", "opacity" in (css.group(1) if css else "opacity"), False)
    js = """
const svg = () => '<svg/>', ICO = {audit: ''}, ICO_QR = '';
var AUD_BRIEF = null;
%s
const look = b => { AUD_BRIEF = b; const h = audBtn();
  const tag = (h.match(/<button class="wo-btn ghost aud[^>]*>/) || [''])[0];
  return {shown: !!tag, disabled: / disabled/.test(tag), click: /onclick=/.test(tag), run: / run/.test(tag),
          text: (h.match(/<span>([^<]*)<\\/span>/) || [0, ''])[1],
          check: /onclick="ckOpen\\(\\)"/.test(h)}; };
const B = {district_code: 'B1', district_name: 'JVC'};
console.log(JSON.stringify({
  wait: look(null),
  offIdle: look({...B, state: 'idle', off: true}),
  offRunning: look({...B, state: 'running', off: true}),
  offPending: look({...B, state: 'pending', off: true}),
  onIdle: look({...B, state: 'idle', off: false}),
  onRunning: look({...B, state: 'running', off: false}),
  onPending: look({...B, state: 'pending'}),
  none: look({state: 'none', off: true}),
}));
""" % m.group(0)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(js)
    try:
        r = subprocess.run(["node", f.name], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(f.name)
    if r.returncode != 0:
        eq("узел исполнил код страницы", r.stderr.strip()[-600:], "")
        return {}
    return json.loads(r.stdout.strip().splitlines()[-1])


async def main():
    print("── кнопка на странице водителя ──────────────────────────────────")
    o = page_button()
    if o:
        dead = {"shown": True, "disabled": True, "click": False, "run": False, "text": "Ревизия · B1 JVC", "check": True}
        eq("выключена, ревизии нет — кнопка на месте, неактивна", o["offIdle"], dead)
        eq("выключена, ревизия идёт — та же неактивная «Ревизия», не «Продолжить»", o["offRunning"], dead)
        eq("выключена, ревизия завершена — та же неактивная, не «Итог»", o["offPending"], dead)
        eq("сервер ещё не ответил — неактивна", (o["wait"]["shown"], o["wait"]["disabled"], o["wait"]["click"]), (True, True, False))
        eq("включена — кнопка живая", (o["onIdle"]["disabled"], o["onIdle"]["click"], o["onIdle"]["text"]), (False, True, "Ревизия · B1 JVC"))
        eq("включена, идёт — «Продолжить ревизию» золотом",
           (o["onRunning"]["disabled"], o["onRunning"]["run"], o["onRunning"]["text"]), (False, True, "Продолжить ревизию · B1 JVC"))
        eq("включена, завершена — «Итог ревизии»", (o["onPending"]["disabled"], o["onPending"]["text"]), (False, "Итог ревизии · B1 JVC"))
        eq("«Проверить бутылки» рядом остаётся", (o["offIdle"]["check"], o["onIdle"]["check"]), (True, True))
        eq("у водителя без района кнопок нет, как раньше", o["none"]["shown"], False)

    db._db = AsyncMongoMockClient()["ambar_drv_audit_off"]; d = db._db
    for oid in ("jvc", "bbay"):
        await db.save_stock_count(oid, "2026-12-09", {"district": oid, "day": "2026-12-09", "counted_at": T0.isoformat(),
            "first_time": True, "counted_by": 0,
            "lines": [{"id": "p1", "name": "p1", "price": 100, "unit": SR._unit(SR._catalog()["p1"]), "actual": 2,
                       "counted": True}]})
    for cid, oid in (("a0", "jvc"), ("a1", "jvc"), ("b0", "bbay"), ("b1", "bbay")):
        await d.qr_codes.insert_one({"_id": cid, "status": "active", "product_id": "p1", "product_name": "Absolut 1 ltr",
                                     "district": oid, "origin": oid, "src": "cover", "qty": 1, "at": T0})
    SR.base_drop()

    app = web.Application()
    DR.setup(app); SR.setup(app)
    async with TestClient(TestServer(app)) as cl:
        async def drv(uid, method, path, body=None):
            h = {"Authorization": "tma " + init_data(uid)} if uid else {}
            r = await cl.request(method, path, json=body, headers=h)
            return r.status, (await r.json() if r.content_type == "application/json" else await r.text())
        async def own(method, path, body=None, params=None):
            r = await cl.request(method, path, json=body, params=params, headers={"Authorization": "tma 1"})
            return r.status, await r.json()
        async def scans(oid):
            return int((await db.audit_scan_stats(oid, await SR.audit_now(oid))).get("total") or 0)

        print("── выключена: водитель ничего не начинает ───────────────────────")
        eq("по умолчанию выключена", DA.on(), False)
        st, b = await drv(201, "GET", "/api/driver/audit/brief")
        eq("/brief: кнопке сказано off", (st, b), (200, {"state": "idle", "district_code": "B1", "district_name": "JVC",
                                                       "scans": 0, "off": True}))
        st, b = await drv(201, "POST", "/api/driver/audit/start", {})
        eq("начать — отказ", (st, b.get("ok"), b.get("error")), (409, False, "audit_off"))
        eq("ревизии в базе нет", bool((await db.audit_get("jvc", D) or {}).get("started_at")), False)
        st, b = await drv(201, "POST", "/api/driver/audit/scan", {"code": "a0"})
        eq("скан — отказ без повторов (200, ok false)", (st, b), (200, {"ok": False, "error": "audit_off"}))
        eq("скан ревизию сам не начал и не записался",
           (bool((await db.audit_get("jvc", D) or {}).get("started_at")), await scans("jvc")), (False, 0))
        st, b = await drv(201, "POST", "/api/driver/audit/undo", {"code": "a0"})
        eq("отмена скана — отказ", (st, b), (200, {"ok": False, "error": "audit_off"}))
        st, b = await drv(201, "GET", "/api/driver/audit")
        eq("лист читается", (st, b.get("district_code"), b["audit"]["state"]), (200, "B1", "idle"))
        eq("без подписи — 401, как раньше", (await drv(0, "POST", "/api/driver/audit/start", {}))[0], 401)
        st, b = await drv(204, "POST", "/api/driver/audit/start", {})
        eq("тест-водителю — как раньше", (st, b.get("error")), (403, "test_account"))

        print("── выключена: ревизию старшего водитель не трогает ───────────────")
        st, r = await own("POST", "/api/owner/stock/audit/start", {"district": "jvc", "as": "STAR"})
        eq("STAR начал ревизию JVC", st, 200)
        st, r = await own("POST", "/api/owner/stock/audit/scan", {"district": "jvc", "code": "a0"})
        eq("STAR сканирует", (st, await scans("jvc")), (200, 1))
        st, b = await drv(201, "GET", "/api/driver/audit/brief")
        eq("/brief: идёт, но кнопка выключена", (b.get("state"), b.get("off")), ("running", True))
        st, b = await drv(201, "POST", "/api/driver/audit/scan", {"code": "a1"})
        eq("водитель в неё не сканирует", (b, await scans("jvc")), ({"ok": False, "error": "audit_off"}, 1))
        st, b = await drv(201, "POST", "/api/driver/audit/undo", {"code": "a0"})
        eq("и скан старшего не снимает", (b.get("error"), await scans("jvc")), ("audit_off", 1))
        st, b = await drv(201, "POST", "/api/driver/audit/cancel", {})
        eq("отменить — отказ вместе с листом", (st, b.get("ok"), b.get("error"), b.get("district_code"), b["audit"]["state"]),
           (200, False, "audit_off", "B1", "running"))
        st, b = await drv(201, "POST", "/api/driver/audit/finish", {"note": "x"})
        eq("завершить — отказ вместе с листом", (st, b.get("ok"), b.get("error"), b.get("district_code"), b["audit"]["state"]),
           (200, False, "audit_off", "B1", "running"))
        a = await db.audit_get("jvc", await SR.audit_now("jvc")) or {}
        eq("ревизия старшего идёт дальше: не отменена, не завершена",
           (bool(a.get("started_at")), bool(a.get("finished_at")), bool(a.get("dropped_at"))), (True, False, False))
        eq("снимка склада от водителя нет", (await db.get_last_stock_count("jvc") or {}).get("day"), "2026-12-09")
        for _ in range(10):
            await asyncio.sleep(0.01)
        eq("отчётов старшему и операторам не ушло", SENT, [])
        st, r = await own("POST", "/api/owner/stock/audit/scan", {"district": "jvc", "code": "a1"})
        st, r = await own("POST", "/api/owner/stock/audit/finish", {"district": "jvc", "as": "STAR"})
        eq("STAR завершает как раньше", (st, (await db.get_last_stock_count("jvc") or {}).get("day")), (200, D))

        print("── включили обратно ─────────────────────────────────────────────")
        os.environ["AMBAR_DRIVER_AUDIT"] = "1"
        eq("AMBAR_DRIVER_AUDIT=1 — включена", DA.on(), True)
        st, b = await drv(202, "GET", "/api/driver/audit/brief")
        eq("/brief: кнопка живая", (b.get("state"), b.get("off")), ("idle", False))
        st, b = await drv(202, "POST", "/api/driver/audit/start", {})
        eq("водитель начинает", (st, b.get("ok"), b["audit"]["state"]), (200, True, "running"))
        st, b = await drv(202, "POST", "/api/driver/audit/scan", {"code": "b0"})
        eq("сканирует", (b.get("ok"), b.get("verdict"), await scans("bbay")), (True, "ok", 1))
        st, b = await drv(202, "POST", "/api/driver/audit/cancel", {})
        eq("отменяет", (b.get("ok"), b["audit"]["state"]), (True, "idle"))
        os.environ.pop("AMBAR_DRIVER_AUDIT", None)
        st, b = await drv(202, "POST", "/api/driver/audit/start", {})
        eq("сняли признак — снова отказ", (st, b.get("error")), (409, "audit_off"))

    print("\nвсё прошло" if not FAIL else f"\nНЕ ПРОШЛИ: {FAIL}")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
