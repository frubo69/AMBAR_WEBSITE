"""«Курсы валют» — полная страница пакета «Курсы валют · Полная страница для Claude» (19 дек 2026), встроенная в
STAR: модуль пакета owner/rates.mjs с owner/rates-model.mjs и owner/rates.css (байт в байт как в пакете) и
переходник страницы (RTS, rts* в owner/index.html): снимок для модуля — из той же ручки, что у прежней страницы
(GET /api/owner/rates: курс обменника и наш курс для клиентов), запись нашего курса — та же ручка (POST
/api/owner/rates/take) со сверкой «курс тот же, что был на экране» (was).

Владелец, 19 дек 2026: файл пакета AMBAR-Курсы-валют-для-Claude-2026-12-19.txt; слово 17–19 дек — «выкладывай
все изменения сразу, не спрашивай».

Исполняется настоящее: ручки курса через настоящее приложение aiohttp на базе в памяти (rates.setup — GET
/api/owner/rates и POST /api/owner/rates/take; fx_take — курс для клиентов и журнал) с настоящей проверкой
владельца (owner_auth.require_owner); переходник страницы из owner/index.html в node — его запросы идут к этим
ручкам настоящим HTTP; каждый снимок проходит normalized модуля (из owner/rates.mjs) — то, чем модуль проверяет
ответ перед показом; числа экрана — quote, parseClient и rateStamp пакета (owner/rates-model.mjs); раздача
файлов — api_server.handle_static. Ожидаемое — вторым счётом: курс обменника, что тест положил в кеш, и курсы,
что тест сам записал.

  А. Снимок: обменник, время курса и «молчит», валюты (покупает — cash_aed, продаёт — cash_buy_aed, у главных),
     наш курс и кто менял (имя, не id), мелкое число без экспоненты, курса обменника нет, ответа нет.
  Б. Запись на настоящих ручках: в ответе — записанное сервером, точно как набрано (без округления до 4
     знаков); курс уже поменяли с другого телефона — 409, ничего не записано, список — заново; ответ оборвался
     после записи — перечитали, записано, в журнале одна запись; связь оборвалась до записи — отказ, курс
     прежний; отмена — без перечитывания; повтор того же курса второй раз не пишет; два телефона разом —
     пишет один; прежняя страница без was — пишет, как раньше; плохие числа и коды — 400; курс не прочитан —
     503, не пишет.
  В. Связка страницы с модулем (в node на заглушках): вход и мост (права, размеры, полоса вкладок, область);
     фокус полей модуля — мимо сторожа клавиатуры STAR; шаг назад — ровно один; назад с главной — туда, откуда
     пришли; ушли, пока грузился модуль, — не встаёт; новые сутки и возврат из свёрнутого — снимок заново;
     уход; модуль не загрузился — «Не удалось загрузить», повтор — с меткой.
  Г. Раздача и страница: файлы модуля — 200, .mjs — text/javascript без кэша, стиль — с меткой своего хеша;
     файлы — как в пакете; модуль и стиль подключены по разу; оболочка раздела, полоса вкладок и шрифты
     проекта; прежняя страница курсов убрана; стиль STAR на узлы модуля не ложится.
  Д. Чуткость: порчи сервера и страницы ловятся пунктами (упавший прогон поимкой не считается).

    python3 tools/test_rates_module.py           (RTS_FAST=1 — без порч, RTS_ONLY=<часть имени> — эти порчи)
"""
import asyncio, contextlib, hashlib, inspect, json, os, pathlib, re, sys, tempfile, time, traceback
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN", "PROMO_BOT_TOKEN", "AMBAR_GEO_BOT_TOKEN", "AMBAR_DEVICE_BOT_TOKEN", "FX_RELAY_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
os.environ["TZ"] = "Asia/Dubai"
time.tzset()
import logging; logging.disable(logging.CRITICAL)                     # noqa: E702
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import api_server as A                                                # noqa: E402
import db, owner_auth, rates, fx_take                                 # noqa: E402

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
МОДУЛЬ = os.path.join(ROOT, "owner", "rates.mjs")
МОДЕЛЬ = os.path.join(ROOT, "owner", "rates-model.mjs")
СТИЛЬ = os.path.join(ROOT, "owner", "rates.css")
# Файлы пакета (19 дек 2026) — sha256, как в пакете.
ХЕШИ = {МОДУЛЬ: "3ad51e02861a7f32ff8db2bce980f6f75a38c3ba2fa7cf10b6383248e182078a",
        МОДЕЛЬ: "7f286250309a0573324d6f82ff2fd6c97dbdef59ea862abe797f284717cb3991",
        СТИЛЬ: "495d09b73de3c4dc42b392a66c1f06289da108b7ae28a672b3f864113692d05e"}

FAIL, ВСЕГО, ТИХО = [], [0], [False]


def eq(имя, дали, ждём):
    ок = дали == ждём
    ВСЕГО[0] += not ТИХО[0]
    if not ТИХО[0]:
        print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


def раздел(t):
    if not ТИХО[0]:
        print(t)


# ── Ничего наружу: проверка владельца — настоящая, подпись — номер; в сеть ни шагу ──────────
owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
if hasattr(owner_auth, "install_alerter"):
    owner_auth.install_alerter(None)


async def _нет_сети(*a, **k):
    return None
rates._get = _нет_сети

# Обменник (выдуманный, в духе примера пакета): sell — почём он покупает у нас (cash_aed), buy — почём
# продаёт (cash_buy_aed), второе — только у главных.
КЭШ = {"USD": {"sell": 3.655, "buy": 3.6725}, "EUR": {"sell": 3.9411, "buy": 3.9712}, "GBP": {"sell": 4.702, "buy": 4.7466},
       "RUB": {"sell": 0.0418, "buy": 0.046}, "TRY": {"sell": 0.0744, "buy": 0.0781}, "CNY": {"sell": 0.548, "buy": 0.565},
       "AMD": {"sell": 0.0097}, "AUD": {"sell": 2.29}, "BHD": {"sell": 9.68}, "QAR": {"sell": 0.985}, "SAR": {"sell": 0.9754},
       "THB": {"sell": 0.1051}, "UAH": {"sell": 0.0845}, "INR": {"sell": 0.0412}}
ГЛАВНЫЕ = ["USD", "EUR", "GBP", "RUB", "TRY", "CNY"]
КОГДА = [0.0]                                     # момент курса обменника, что положен в кеш


def засев_курса(вид="fresh"):
    """Кеш курса обменника: fresh — 3 часа назад; silent — последняя попытка позже удачной; none — курса нет."""
    now = time.time()
    if вид == "none":
        rates._CACHE.update(data=None, at=0.0, fail_at=now - 60, src="", restored=True, cash_n=0)
        КОГДА[0] = 0.0
        return
    rows = rates._rows({k: dict(v, at="") for k, v in КЭШ.items()}, {})
    at = now - 3 * 3600
    rates._CACHE.update(data=rows, at=at, fail_at=(now - 600 if вид == "silent" else 0.0), src="relay",
                        restored=True, cash_n=len(rows))
    КОГДА[0] = at


def js(v):
    """Число так, как его напечатает JS (String(число) из JSON)."""
    return str(int(v)) if float(v).is_integer() else repr(float(v))


_N = [0]


@contextlib.asynccontextmanager
async def сервер():
    _N[0] += 1
    db._db = AsyncMongoMockClient()[f"rts_{_N[0]}"]
    fx_take.drop()
    засев_курса()
    app = web.Application()
    rates.setup(app)
    async with TestClient(TestServer(app)) as cl:
        yield cl


async def журнал():
    return [(r.get("code"), r.get("was"), r.get("rate"), r.get("by_name")) async for r in db._db.fx_take_log.find({})]


# ── Узел: переходник страницы в node, запросы — к настоящим ручкам ───────────
def _fn(src, name):
    m = re.search(r"^(?:async )?function " + re.escape(name) + r"\([^\n]*\}[ \t]*\n", src, re.M)
    if m and m.group(0).count("{") == m.group(0).count("}"):
        return m.group(0)
    m = re.search(r"^(?:async )?function " + re.escape(name) + r"\(.*?\n\}\n", src, re.S | re.M)
    return m.group(0) if m else None


def _line(src, head):
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


КУСКИ = (("const RTS = {", _line), ("const RTS_CODES = ", _line),
         ("rtsMod", _fn), ("rtsDec", _fn), ("rtsSame", _fn), ("rtsSnap", _fn), ("rtsLoad", _fn), ("rtsSave", _fn),
         ("rtsLater", _fn), ("rtsMeasure", _fn), ("rtsDock", _fn), ("rtsViewport", _fn), ("rtsLeave", _fn),
         ("rtsBridge", _fn), ("rtsFocusIn", _fn), ("accFinRates", _fn), ("rtsDay", _fn), ("rtsBack", _fn),
         ("rtsDayTick", _fn), ("rtsWake", _fn), ("rtsUnmount", _fn))


def _нормализация():
    """normalized модуля с его списком наших валют — как в owner/rates.mjs."""
    m = open(МОДУЛЬ, encoding="utf-8").read()
    st = re.search(r"^ const state=.*\n", m, re.M)
    fn = re.search(r"^function normalized\(input\)\{.*?\n\}\n", m, re.S | re.M)
    return (st.group(0) + fn.group(0)) if st and fn else None


УЗЕЛ = r"""
import fs from 'node:fs';
import path from 'node:path';
import {rateDecimal, quote, parseClient, rateStamp} from '__MODEL__';
const IN = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const BASE = IN.base || '', DIR = path.dirname(process.argv[1]);
/*НОРМАЛИЗАЦИЯ*/
globalThis.window = globalThis;
// оболочка STAR — заглушки
let ACC_VIEW = 'finrates', ACC_BACK = null, CKL_RETURN = false, CLOSED = 0, CHECKLIST = 0;
function accClose(){ CLOSED++; ACC_VIEW = null; return true; }
function accChecklist(){ CHECKLIST++; }
const TEXT = {}; function _setText(id, t){ TEXT[id] = t; }
function loadFail(s){ return '<fail ' + s + '>'; }
function _meName(){ return 'Тест'; }
const NET = []; let NETFAIL = null;
const ownerApi = {async ownerFetch(p, o = {}){
  const method = o.method || 'GET';
  NET.push([method, p, o.body !== undefined ? JSON.parse(JSON.stringify(o.body)) : null]);
  if(o.signal && o.signal.aborted){ const e = new Error('The operation was aborted.'); e.name = 'AbortError'; throw e; }
  if(NETFAIL === 'before' && method !== 'GET'){ NETFAIL = null; throw new TypeError('Failed to fetch'); }
  const r = await fetch(BASE + p, {method, headers: {'Content-Type': 'application/json', 'Authorization': 'tma 1'},
                                  body: o.body !== undefined ? JSON.stringify(o.body) : undefined});
  const j = await r.json().catch(() => null);
  if(NETFAIL === 'after' && method !== 'GET'){ NETFAIL = null; throw new TypeError('Failed to fetch'); }
  if(!r.ok){ const e = new Error('owner api ' + r.status); e.status = r.status; e.payload = j; throw e; }
  return j;
}};
function cls(){ return {s: new Set(), add(...a){ a.forEach(x => this.s.add(x)); }, remove(...a){ a.forEach(x => this.s.delete(x)); },
  contains(x){ return this.s.has(x); }, toggle(x, on){ if(on === undefined) on = !this.s.has(x); if(on) this.s.add(x); else this.s.delete(x); return on; }}; }
const ELS = {};
function el(id){ return ELS[id] || (ELS[id] = {id, _h: '', classList: cls(), ls: [],
  addEventListener(t, f){ this.ls.push([t, f]); }, removeEventListener(){},
  get innerHTML(){ return this._h; }, set innerHTML(v){ this._h = v; delete ELS['rts-host']; }}); }
const TABBAR = {h: 66, hidden: false, getBoundingClientRect(){ return {height: this.hidden ? 0 : this.h}; }};
const HTML = {classList: cls()};
const document = {getElementById: id => (id === 'rts-host' && !el('accMid').innerHTML.includes('id="rts-host"')) ? null : el(id),
                  querySelector: s => s === '.tabbar' ? TABBAR : null, documentElement: HTML};
const TG = {ev: [], onEvent(n, f){ this.ev.push(['on', n, f]); }, offEvent(n, f){ this.ev.push(['off', n, f]); }};
globalThis.Telegram = {WebApp: TG};
const ROS = [];
globalThis.ResizeObserver = class { constructor(f){ this.f = f; this.t = null; this.off = false; ROS.push(this); }
  observe(x){ this.t = x; } disconnect(){ this.off = true; } };
const MOD = {mounts: [], backs: 0, refreshes: 0, destroyed: 0, throwMount: false, urls: []};
globalThis.MOD = MOD;
el('accOv').classList.add('show');
/*КУСКИ*/
const R = [];
const err = e => ({status: (e && e.status) || null, name: (e && e.name) || '', msg: String(e && e.message || e)});
function norm(s){
  try{ const n = normalized(s); return {ok: true, currencies: n.currencies, clients: n.clients.map(c => [c.code, c.rate, c.by]),
    stamp: rateStamp(n.received, n.stale), name: n.name}; }
  catch(e){ return {ok: false, err: String(e && e.message || e)}; }
}
for(const st of IN.steps){
  try{
    if(st.op === 'snap'){
      NET.length = 0; let snap = null, e = null;
      try{ snap = await rtsBridge().load({signal: new AbortController().signal}); }catch(x){ e = err(x); }
      R.push({snap, err: e, norm: snap ? norm(snap) : null, net: NET.map(x => [x[0], x[1]]),
              quotes: snap ? Object.fromEntries(snap.currencies.map(c => [c.code, [quote(c.buy), quote(c.sell)]])) : null});
      continue;
    }
    if(st.op === 'raw'){
      let snap = null, e = null;
      try{ snap = rtsSnap(st.d); }catch(x){ e = err(x); }
      R.push({snap, err: e, norm: snap ? norm(snap) : null}); continue;
    }
    if(st.op === 'save'){
      NET.length = 0; NETFAIL = st.netfail || null;
      RTS.api = RTS.api || {refresh(){ MOD.refreshes++; }};
      const r0 = MOD.refreshes, ac = new AbortController();
      if(st.abort) ac.abort();
      let row = null, e = null;
      try{ row = await rtsBridge().saveClientRate({code: st.code, rate: st.rate, previous: st.previous, signal: ac.signal}); }
      catch(x){ e = err(x); }
      R.push({row, err: e, net: NET.slice(), refreshes: MOD.refreshes - r0,
              same: row ? parseClient(row.rate, st.rate).kind : null}); continue;
    }
    if(st.op === 'post'){
      const r = await fetch(BASE + '/api/owner/rates/take', {method: 'POST', headers: {'Content-Type': 'application/json',
        'Authorization': 'tma 1'}, body: JSON.stringify(st.body)});
      await r.text().catch(() => '');
      R.push({status: r.status}); continue;
    }
    if(st.op === 'glue'){ R.push(await glue()); continue; }
    R.push({crash: 'нет шага ' + st.op});
  }catch(e){ R.push({crash: String(e && e.stack || e).slice(0, 600)}); }
}
async function glue(){
  const G = {}, wait = ms => new Promise(r => setTimeout(r, ms));
  RTS.api = null;
  // модуль не загрузился (файла ещё нет) — «Не удалось загрузить» с повтором; повтор — с меткой ?r=
  ACC_VIEW = 'finrates'; const f0 = () => 'ведомость'; ACC_BACK = f0;
  await accFinRates();
  G.fail = [el('accMid').innerHTML, el('accOv').classList.contains('rts'), RTS.tries, RTS.mod === null, TEXT.accTitle, TEXT.accSub,
            ACC_BACK === f0];
  fs.writeFileSync(path.join(DIR, 'rates.mjs'), "globalThis.MOD.urls.push(import.meta.url);\n" +
    "export function mountRates(host, bridge){ const M = globalThis.MOD; if(M.throwMount) throw new Error('mount');\n" +
    "  M.mounts.push([host && host.id, bridge]);\n" +
    "  return {ready: Promise.resolve(true), back(){ M.backs++; }, refresh(){ M.refreshes++; }, destroy(){ M.destroyed++; }}; }\n");
  // вход: модуль на месте середины, класс раздела, шапка оболочки; возврат в ведомость не тронут
  await accFinRates();
  const host = el('rts-host'), br = MOD.mounts[0] && MOD.mounts[0][1];
  G.mount = [MOD.mounts.length, MOD.mounts[0] && MOD.mounts[0][0], el('accOv').classList.contains('rts'), el('accMid').innerHTML,
             !!RTS.api, ACC_BACK === f0, MOD.urls.map(u => u.replace(/^.*\//, ''))];
  G.bridge = br ? ['load', 'canEdit', 'saveClientRate', 'measure', 'setDockHidden', 'onViewportChange', 'back'].map(k => typeof br[k]) : null;
  G.can = br ? ['USD', 'EUR', 'GBP', 'SAR', 'RUB', 'usd', '', undefined].map(c => br.canEdit(c)) : null;
  // фокус в модуле до сторожа клавиатуры не доходит
  let stopped = 0;
  const fi = host.ls.filter(x => x[0] === 'focusin').map(x => x[1]);
  fi.forEach(f => f({stopPropagation(){ stopped++; }}));
  G.focus = [fi.length, stopped];
  // размеры: полоса вкладок над разделом — её высота; спрятал модуль — последняя виденная; не над разделом — ноль
  const ov = el('accOv'); ov.classList.add('bar-on'); TABBAR.h = 66; TABBAR.hidden = false;
  const m1 = br.measure();
  br.setDockHidden(true); const d1 = HTML.classList.contains('rts-nodock'); TABBAR.hidden = true;
  const m2 = br.measure();
  br.setDockHidden(false); const d2 = HTML.classList.contains('rts-nodock');
  const m3 = br.measure();                                 // спрятана не модулем (клавиатура STAR) — ноль
  TABBAR.hidden = false; ov.classList.remove('bar-on');
  const m4 = br.measure();                                 // полосы над разделом нет (подвал раздела) — ноль
  ov.classList.add('bar-on');
  ACC_VIEW = 'finsafe'; br.setDockHidden(true); const d3 = HTML.classList.contains('rts-nodock'); ACC_VIEW = 'finrates';
  G.measure = [m1, m2, m3, m4, d1, d2, d3];
  // область: телеграм (высота и безопасные края) и высота полосы вкладок — модуль пересчитывает; отписка снимает всё
  let calls = 0; TG.ev.length = 0; ROS.length = 0;
  const un = br.onViewportChange(() => { calls++; });
  const ons = TG.ev.filter(x => x[0] === 'on');
  ons.forEach(x => x[2]()); ROS.forEach(r => r.f());
  const before = calls; un();
  const offs = TG.ev.filter(x => x[0] === 'off');
  G.viewport = [ons.map(x => x[1]).sort(), before, ROS.length, ROS[0] && ROS[0].t === TABBAR, offs.map(x => x[1]).sort(),
                offs.every((x, i) => x[2] === ons.find(o => o[1] === x[1])[2]), ROS.every(r => r.off)];
  // шаг назад — ровно один api.back(), только в «Курсах валют»
  const b1 = rtsBack(); ACC_VIEW = 'finsafe'; const b2 = rtsBack(); ACC_VIEW = 'finrates';
  G.back = [b1, b2, MOD.backs];
  // назад с главной модуля (мост back): в ведомость (ACC_BACK), в чек-лист, иначе «Финансы»; вне раздела — ничего
  let B = 0; ACC_BACK = () => { B++; }; CLOSED = 0; CHECKLIST = 0;
  br.back(); const l1 = [B, ACC_BACK, CLOSED, CHECKLIST];
  CKL_RETURN = true; br.back(); const l2 = [B, CKL_RETURN, CLOSED, CHECKLIST]; ACC_VIEW = 'finrates';
  br.back(); const l3 = [B, CLOSED, CHECKLIST]; ACC_VIEW = 'finsafe';
  br.back(); const l4 = [B, CLOSED, CHECKLIST];
  ACC_VIEW = 'finrates';
  G.leave = [l1, l2, l3, l4];
  // новые сутки по Дубаю — снимок заново, тот же день — нет; телеграм вернул из свёрнутого — заново
  MOD.refreshes = 0; RTS.day = rtsDay(); rtsDayTick(); const t1 = MOD.refreshes;
  RTS.day = '2000-01-01'; rtsDayTick(); const t2 = MOD.refreshes; rtsDayTick(); const t3 = MOD.refreshes;
  rtsWake(); const t4 = MOD.refreshes;
  G.tick = [t1, t2, t3, t4, RTS.day === rtsDay(), /^\d{4}-\d\d-\d\d$/.test(rtsDay())];
  // уход: модуль снят, полоса вкладок снова видна, запоздалый ответ входа не встанет
  HTML.classList.add('rts-nodock');
  const d0 = MOD.destroyed, s0 = RTS.seq; rtsUnmount();
  G.unmount = [MOD.destroyed - d0, RTS.api, RTS.seq - s0, HTML.classList.contains('rts-nodock')];
  // ушли, пока грузился модуль, — не встаёт
  el('accMid').innerHTML = 'X'; ov.classList.remove('rts'); MOD.mounts.length = 0;
  const p1 = accFinRates(); ACC_VIEW = 'finsafe'; await p1; ACC_VIEW = 'finrates';
  const p2 = accFinRates(); rtsUnmount(); await p2;
  G.gone = [MOD.mounts.length, el('accMid').innerHTML, ov.classList.contains('rts'), RTS.api];
  // модуль упал при показе — «Не удалось загрузить», раздел без модуля
  MOD.throwMount = true; HTML.classList.add('rts-nodock');
  await accFinRates();
  G.mountFail = [el('accMid').innerHTML, ov.classList.contains('rts'), RTS.api, HTML.classList.contains('rts-nodock')];
  MOD.throwMount = false;
  return G;
}
process.stdout.write(JSON.stringify(R) + '\n', () => process.exit(0));
"""


def узел_код(src):
    куски, нет = [], []
    for имя, f in КУСКИ:
        кусок = f(src, имя)
        if not кусок:
            нет.append(имя)
        куски.append(кусок or "")
    норм = _нормализация()
    if not норм:
        нет.append("normalized модуля")
    if нет:
        return None, нет
    return (УЗЕЛ.replace("__MODEL__", pathlib.Path(МОДЕЛЬ).resolve().as_uri())
            .replace("/*НОРМАЛИЗАЦИЯ*/", норм).replace("/*КУСКИ*/", "\n".join(куски))), None


async def узел(src, base, шаги):
    код, нет = узел_код(src)
    if нет:
        return {"нет": нет}
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "t.mjs"), "w", encoding="utf-8") as f:
            f.write(код)
        with open(os.path.join(tmp, "in.json"), "w", encoding="utf-8") as f:
            json.dump({"base": base, "steps": шаги}, f, ensure_ascii=False)
        p = await asyncio.create_subprocess_exec("node", os.path.join(tmp, "t.mjs"), os.path.join(tmp, "in.json"),
                                                 stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        out, err = await asyncio.wait_for(p.communicate(), 60)
    if p.returncode:
        return {"упал": err.decode()[-600:]}
    return {"R": json.loads(out)}


def _R(r, n):
    """Ответы узла или пустые (переходника нет, узел упал) — пункты проваливаются, прогон не падает."""
    return r.get("R") if isinstance(r.get("R"), list) and len(r["R"]) == n else [{}] * n


# ── Сценарии ─────────────────────────────────────────────────────────────────
ШАГИ = (
    {"op": "snap"},                                                                      # 0
    {"op": "save", "code": "USD", "rate": "3.55", "previous": "3.5"},                    # 1
    {"op": "save", "code": "EUR", "rate": "4.12345", "previous": "4"},                   # 2
    {"op": "post", "body": {"code": "USD", "rate": "3.6", "was": "3.55", "as": "Тест Другой"}},   # 3
    {"op": "save", "code": "USD", "rate": "3.7", "previous": "3.55"},                    # 4 конфликт
    {"op": "snap"},                                                                      # 5
    {"op": "save", "code": "GBP", "rate": "4.8", "previous": "4.5", "netfail": "after"},  # 6
    {"op": "save", "code": "SAR", "rate": "1.1", "previous": "1", "netfail": "before"},   # 7
    {"op": "save", "code": "SAR", "rate": "1.2", "previous": "1", "abort": True},         # 8
    {"op": "save", "code": "USD", "rate": "3.650", "previous": "3.6"},                   # 9
    {"op": "save", "code": "USD", "rate": "3.65", "previous": "3.6"},                    # 10 повтор
    {"op": "post", "body": {"code": "SAR", "rate": "0.0000001", "was": "1", "as": "Тест"}},  # 11
    {"op": "snap"},                                                                      # 12
)


async def сценарий_запись(src):
    async with сервер() as cl:
        base = str(cl.make_url("")).rstrip("/")
        r = await узел(src, base, list(ШАГИ))
        rec = {"узел": r, "журнал": await журнал(), "база": await db.fx_take_all(), "когда": КОГДА[0]}
    return rec


async def сценарий_снимки(src):
    """Молчит; курса обменника нет; ответ без списка."""
    out = {}
    async with сервер() as cl:
        base = str(cl.make_url("")).rstrip("/")
        засев_курса("silent")
        out["молчит"] = await узел(src, base, [{"op": "snap"}])
        out["молчит_когда"] = КОГДА[0]
        засев_курса("none")
        out["нет"] = await узел(src, base, [{"op": "snap"}])
        out["сырой"] = await узел(src, base, [{"op": "raw", "d": {}}, {"op": "raw", "d": {"rates": "x"}},
                                              {"op": "raw", "d": {"rates": [], "take": None, "fetched_at": 0}}])
    return out


async def сценарий_сервер():
    """Ручка записи напрямую: плохие значения, прежняя страница, два телефона разом, курс не прочитан."""
    out = {}
    async with сервер() as cl:
        H = {"Authorization": "tma 1"}

        async def post(body, raw=None):
            if raw is not None:
                r = await cl.post("/api/owner/rates/take", data=raw, headers={**H, "Content-Type": "application/json"})
            else:
                r = await cl.post("/api/owner/rates/take", json=body, headers=H)
            try:
                j = await r.json()
            except Exception:                                    # noqa: BLE001
                j = {}
            return r.status, j
        плохие = {}
        for rate in ("0", "-1", "50.01", "abc", "", "1e400", "nan", "inf", "3.1234567890123456789", "3,1415926535897932"):
            плохие[rate] = (await post({"code": "USD", "rate": rate, "was": "3.5", "as": "Тест"}))[0]
        плохие["код XXX"] = (await post({"code": "XXX", "rate": "3.6", "was": "3.5", "as": "Тест"}))[0]
        плохие["тело — список"] = (await post(None, raw="[1, 2]"))[0]
        плохие["тело — не JSON"] = (await post(None, raw="{"))[0]
        out["плохие"] = плохие
        out["после плохих"] = (await db.fx_take_all()).get("USD")
        # граница и запятая — принимаются, точно как набраны
        s, j = await post({"code": "GBP", "rate": "50", "was": "4.5", "as": "Тест"})
        out["50"] = (s, (j.get("row") or {}).get("rate"))
        s, j = await post({"code": "GBP", "rate": "4,75", "was": "50", "as": "Тест"})
        out["запятая"] = (s, (j.get("row") or {}).get("rate"))
        s, j = await post({"code": "GBP", "rate": "0.00001", "was": "4.75", "as": "Тест"})
        out["мелкое"] = (s, (j.get("row") or {}).get("rate"))
        # прежняя страница (без was) — пишет, как раньше
        s, j = await post({"code": "SAR", "rate": "1.05", "as": "Тест"})
        out["без was"] = (s, (j.get("row") or {}).get("rate"), (j.get("row") or {}).get("was"))
        # курс поменяли — 409 со списком курсов, ничего не записано
        s, j = await post({"code": "SAR", "rate": "1.07", "was": "1", "as": "Тест"})
        out["конфликт"] = (s, j.get("error"), [(x["code"], x["rate"]) for x in (j.get("take") or [])])
        # два телефона разом с одним и тем же «было» — пишет один (пауза между чтением и записью: оба успевают
        # прочитать прежний курс, пока ни один не записал)
        настоящее = db.fx_take_all

        async def медленно():
            r = await настоящее()
            await asyncio.sleep(0.03)
            return r
        db.fx_take_all = медленно
        try:
            r1, r2 = await asyncio.gather(post({"code": "EUR", "rate": "4.2", "was": "4", "as": "Тест А"}),
                                          post({"code": "EUR", "rate": "4.3", "was": "4", "as": "Тест Б"}))
        finally:
            db.fx_take_all = настоящее
        out["разом"] = sorted([r1[0], r2[0]])
        out["разом база"] = (await db.fx_take_all()).get("EUR", {}).get("rate")
        # курс из базы не прочитан — 503, не пишет
        async def сломано():
            raise RuntimeError("база молчит")
        db.fx_take_all = сломано
        try:
            out["не прочитан"] = (await post({"code": "USD", "rate": "3.8", "was": "3.5", "as": "Тест"}))[0]
        finally:
            db.fx_take_all = настоящее
        out["не прочитан база"] = (await db.fx_take_all()).get("USD")
        # без подписи владельца — отказ
        r = await cl.post("/api/owner/rates/take", json={"code": "USD", "rate": "3.9", "was": "3.5"})
        out["без подписи"] = r.status
        r = await cl.post("/api/owner/rates/take", json={"code": "USD", "rate": "3.9", "was": "3.5"}, headers={"Authorization": "tma 7"})
        out["чужой"] = r.status
        out["журнал"] = await журнал()
    return out


async def раздача():
    app = web.Application()
    app.router.add_get("/{path:.*}", A.handle_static)
    out = {}
    async with TestClient(TestServer(app)) as cl:
        for p in ("/owner/rates.mjs", "/owner/rates-model.mjs", "/owner/rates.css", "/owner/rates.css?v=495d09b7",
                  "/owner/qa/index.html", "/owner/fonts.css"):
            r = await cl.get(p)
            out[p] = (r.status, (r.headers.get("Content-Type") or "").split(";")[0], r.headers.get("Cache-Control"),
                      hashlib.sha256(await r.read()).hexdigest() if r.status == 200 else "")
    return out


async def сценарии(src):
    связка = await узел(src, "", [{"op": "glue"}])
    return {"запись": await сценарий_запись(src), "снимки": await сценарий_снимки(src), "сервер": await сценарий_сервер(),
            "связка": связка, "раздача": await раздача()}


# ── Проверки ─────────────────────────────────────────────────────────────────
def проверки_снимка(Ф):
    раздел("── А. Снимок для модуля ──")
    r = Ф["запись"]["узел"]
    if r.get("нет") or r.get("упал"):
        eq("переходник на месте и узел не упал", r.get("нет") or r.get("упал"), None)
    R = _R(r, len(ШАГИ))
    s0 = R[0].get("snap") or {}
    want_at = datetime.fromtimestamp(int(Ф["запись"]["когда"] * 1000) / 1000, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    eq("обменник, момент курса (UTC), не молчит", [s0.get("name"), s0.get("received"), s0.get("stale")],
       ["Al Ansari Exchange", want_at, False])
    eq("один запрос — GET /api/owner/rates", R[0].get("net"), [["GET", "/api/owner/rates"]])
    cur = {c["code"]: c for c in s0.get("currencies") or []}
    eq("валюты — все, что меняет обменник", sorted(cur), sorted(КЭШ))
    eq("покупает — cash_aed, продаёт — cash_buy_aed (у главных), строками",
       {k: [c.get("buy"), c.get("sell")] for k, c in cur.items()},
       {k: [js(round(v["sell"], 4)), js(round(v["buy"], 4)) if v.get("buy") else None] for k, v in КЭШ.items()})
    eq("названия — по-русски", [cur.get(k, {}).get("name") for k in ("USD", "RUB", "UAH")], ["Доллар США", "Рубль", "Гривна"])
    n0 = R[0].get("norm") or {}
    eq("снимок проходит проверку модуля (normalized)", n0.get("ok"), True)
    eq("у модуля — главные первыми, дальше по коду; «продаёт» — только у главных",
       [(c["code"], c["sell"] is not None) for c in n0.get("currencies") or []],
       [(k, True) for k in ГЛАВНЫЕ] + [(k, False) for k in sorted(set(КЭШ) - set(ГЛАВНЫЕ))])
    q = R[0].get("quotes") or {}
    eq("на экране: доллар покупает 3.65 / продаёт 3.67, рубль продаёт 0.0460, риял покупает 0.9754",
       [q.get("USD"), q.get("RUB", [None, None])[1], q.get("SAR", [None])[0]], [["3.65", "3.67"], "0.0460", "0.9754"])
    eq("наш курс — четыре валюты, как записан, кто менял — пусто", n0.get("clients"),
       [["USD", "3.5", ""], ["EUR", "4", ""], ["GBP", "4.5", ""], ["SAR", "1", ""]])
    eq("время курса на экране — «сегодня в …» по Дубаю",
       (n0.get("stamp") or "").startswith("сегодня в ") or (n0.get("stamp") or "")[:2].isdigit(), True)
    n5 = R[5].get("norm") or {}
    eq("после записи с другого телефона — его курс и его имя", (n5.get("clients") or [[None]])[0], ["USD", "3.6", "Тест Другой"])
    n12 = R[12].get("norm") or {}
    eq("мелкий курс (1e-7) — без экспоненты, у модуля — число, не прочерк",
       [((R[12].get("snap") or {}).get("clients") or [{}] * 4)[3].get("rate"), (n12.get("clients") or [[]] * 4)[3][1:2]],
       ["0.0000001", ["0.0000001"]])
    eq("имя меняющего — из подписи (не id)", [c[2] for c in (n12.get("clients") or [])],
       ["Тест", "Тест", "Тест", "Тест"])
    С = Ф["снимки"]
    m = _R(С["молчит"], 1)[0]
    eq("обменник молчит — stale, время прежнего курса", [(m.get("snap") or {}).get("stale"), (m.get("snap") or {}).get("received")],
       [True, datetime.fromtimestamp(int(С["молчит_когда"] * 1000) / 1000, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")])
    eq("на экране — «молчит · последнее …»", ((m.get("norm") or {}).get("stamp") or "").startswith("молчит · последнее "), True)
    n = _R(С["нет"], 1)[0]
    eq("курса обменника нет: валют нет, время — пусто, молчит; наш курс — на месте",
       [(n.get("snap") or {}).get("currencies"), (n.get("snap") or {}).get("received"), (n.get("snap") or {}).get("stale"),
        (n.get("norm") or {}).get("ok"), len((n.get("norm") or {}).get("clients") or [])], [[], None, True, True, 4])
    eq("…на экране — «не удалось загрузить»", (n.get("norm") or {}).get("stamp"), "не удалось загрузить")
    s = _R(С["сырой"], 3)
    eq("ответ без списка курсов — отказ снимка (модуль покажет ошибку)", [bool(x.get("err")) for x in s[:2]], [True, True])
    eq("пустой ответ — пустые списки, без падения", [(s[2].get("snap") or {}).get("currencies"), (s[2].get("snap") or {}).get("clients"),
                                                    (s[2].get("norm") or {}).get("err")], [[], [], "No rates"])


def проверки_записи(Ф):
    раздел("── Б. Запись нашего курса ──")
    R = _R(Ф["запись"]["узел"], len(ШАГИ))
    s1 = R[1]
    eq("сохранить 3.55: в ответе — записанное сервером, имя — из подписи", s1.get("row"), {"code": "USD", "rate": "3.55", "by": "Тест"})
    eq("…запрос один: POST take с курсом, что был на экране (was), и именем",
       s1.get("net"), [["POST", "/api/owner/rates/take", {"code": "USD", "rate": "3.55", "was": "3.5", "as": "Тест"}]])
    eq("…модуль сочтёт записанным (то же число)", s1.get("same"), "same")
    eq("пять знаков (4.12345) — записано и отдано точно как набрано", [R[2].get("row", {}) and R[2]["row"].get("rate"), R[2].get("same")],
       ["4.12345", "same"])
    eq("другой телефон успел — 200", R[3].get("status"), 200)
    s4 = R[4]
    eq("курс уже поменяли: отказ 409, ничего не вернули, перечитывания нет", [s4.get("row"), (s4.get("err") or {}).get("status"),
                                                                           [x[0] for x in s4.get("net") or []]], [None, 409, ["POST"]])
    eq("…список — заново (refresh, модуль сделает его, освободившись)", s4.get("refreshes"), 1)
    s6 = R[6]
    eq("ответ оборвался после записи: перечитали — курс новый, записано", [s6.get("row"), [x[0] for x in s6.get("net") or []], s6.get("refreshes")],
       [{"code": "GBP", "rate": "4.8", "by": "Тест"}, ["POST", "GET"], 0])
    s7 = R[7]
    eq("связь оборвалась до записи: перечитали — курс прежний, отказ, список — заново",
       [s7.get("row"), (s7.get("err") or {}).get("status"), [x[0] for x in s7.get("net") or []], s7.get("refreshes")],
       [None, None, ["POST", "GET"], 1])
    s8 = R[8]
    eq("отмена: отказ AbortError, не перечитываем, список не трогаем",
       [s8.get("row"), (s8.get("err") or {}).get("name"), [x[0] for x in s8.get("net") or []], s8.get("refreshes")],
       [None, "AbortError", ["POST"], 0])
    eq("3.650 → в ответе записанное сервером (3.65), не отправленное", (R[9].get("row") or {}).get("rate"), "3.65")
    eq("повтор того же курса (экран отстал) — ответ тот же, без ошибки", [(R[10].get("row") or {}).get("rate"), R[10].get("err")], ["3.65", None])
    eq("курс в базе — последнее записанное", {k: v.get("rate") for k, v in Ф["запись"]["база"].items()},
       {"USD": 3.65, "EUR": 4.12345, "GBP": 4.8, "SAR": 1e-07})
    eq("журнал — по записи на каждое изменение: кто, с какого, на какое (повтор и отказы — не пишутся)", Ф["запись"]["журнал"],
       [("USD", 3.5, 3.55, "Тест"), ("EUR", 4.0, 4.12345, "Тест"), ("USD", 3.55, 3.6, "Тест Другой"), ("GBP", 4.5, 4.8, "Тест"),
        ("USD", 3.6, 3.65, "Тест"), ("SAR", 1.0, 1e-07, "Тест")])
    С = Ф["сервер"]
    eq("плохие курсы и коды — 400 (не число, ноль, больше 50, не встанет в базу таким, как набран)", С["плохие"],
       {"0": 400, "-1": 400, "50.01": 400, "abc": 400, "": 400, "1e400": 400, "nan": 400, "inf": 400,
        "3.1234567890123456789": 400, "3,1415926535897932": 400, "код XXX": 400, "тело — список": 400, "тело — не JSON": 400})
    eq("…после них курс не тронут", С["после плохих"], None)
    eq("50, «4,75» и 0.00001 — приняты, точно как набраны", [С["50"], С["запятая"], С["мелкое"]], [(200, 50.0), (200, 4.75), (200, 1e-05)])
    eq("прежняя страница без was — пишет, как раньше", С["без was"], (200, 1.05, 1.0))
    eq("курс уже другой — 409 со списком курсов", С["конфликт"],
       (409, "conflict", [("USD", 3.5), ("EUR", 4.0), ("GBP", 1e-05), ("SAR", 1.05)]))
    eq("два телефона разом с одним «было» — пишет один, второму 409", [С["разом"], С["разом база"] in (4.2, 4.3)], [[200, 409], True])
    eq("курс из базы не прочитан — 503, не пишет", [С["не прочитан"], С["не прочитан база"]], [503, None])
    eq("без подписи и чужой — отказ", [С["без подписи"], С["чужой"]], [401, 401])
    eq("журнал ручки: запись на каждое принятое изменение, один из двух разом",
       [(c, w, r) for c, w, r, _ in С["журнал"]][:5] + [len(С["журнал"])],
       [("GBP", 4.5, 50.0), ("GBP", 50.0, 4.75), ("GBP", 4.75, 1e-05), ("SAR", 1.0, 1.05),
        ("EUR", 4.0, С["разом база"]), 5])


def проверки_связки(Ф):
    раздел("── В. Связка страницы с модулем ──")
    r = Ф["связка"]
    if r.get("нет") or r.get("упал"):
        eq("связка: переходник на месте и узел не упал", r.get("нет") or r.get("упал"), None)
    G = _R(r, 1)[0]
    eq("модуль не загрузился — «Не удалось загрузить» с повтором, раздел без модуля, шапка — «Курсы валют», возврат цел",
       G.get("fail"), ["<fail accOpen('finrates')>", False, 1, True, "Курсы валют", "Финансы", True])
    eq("повтор: модуль загружен с меткой ?r=1, показан в середине раздела, возврат в ведомость не тронут", G.get("mount"),
       [1, "rts-host", True, '<div id="rts-host"></div>', True, True, ["rates.mjs?r=1"]])
    eq("мост: все обработчики", G.get("bridge"), ["function"] * 7)
    eq("права: наш курс — доллар, евро, фунт, риял — строго true; остальное — false", G.get("can"),
       [True, True, True, True, False, False, False, False])
    eq("фокус в полях модуля: слушатель на контейнере, до сторожа клавиатуры не доходит", G.get("focus"), [1, 1])
    eq("размеры: высота полосы вкладок (без height); спрятал модуль — прежняя; спрятана не им — 0; полосы над разделом нет — 0; "
       "прячет только в «Курсах»", G.get("measure"),
       [{"dockHeight": 66}, {"dockHeight": 66}, {"dockHeight": 0}, {"dockHeight": 0}, True, False, False])
    eq("область: высота вебвью, безопасные края и высота полосы вкладок — пересчёт; отписка снимает всё", G.get("viewport"),
       [["contentSafeAreaChanged", "safeAreaChanged", "viewportChanged"], 4, 1, True,
        ["contentSafeAreaChanged", "safeAreaChanged", "viewportChanged"], True, True])
    eq("стрелка назад — ровно один шаг модуля и только в «Курсах валют»", G.get("back"), [True, False, 1])
    eq("назад с главной: в ведомость (возврат снят), в чек-лист, иначе «Финансы»; вне раздела — ничего", G.get("leave"),
       [[1, None, 0, 0], [1, False, 0, 1], [1, 1, 1], [1, 1, 1]])
    eq("новые сутки — снимок заново, тот же день — нет; вернулись из свёрнутого — заново", G.get("tick"), [0, 1, 1, 2, True, True])
    eq("уход: модуль снят, полоса вкладок снова видна", G.get("unmount"), [1, None, 1, False])
    eq("ушли, пока грузился модуль, — не встаёт", G.get("gone"), [0, "X", False, None])
    eq("модуль упал при показе — «Не удалось загрузить», раздел без модуля, полоса видна", G.get("mountFail"),
       ["<fail accOpen('finrates')>", False, None, False])


def _селекторы(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [s.strip() for s in re.findall(r"([^{}]+)\{", css) if not s.strip().startswith("@")]


def проверки_раздачи(Ф, src):
    раздел("── Г. Раздача и страница ──")
    Р_ = Ф["раздача"]
    for p, f in (("/owner/rates.mjs", МОДУЛЬ), ("/owner/rates-model.mjs", МОДЕЛЬ)):
        eq(f"{p}: 200, text/javascript, с перепроверкой, файл пакета", Р_[p], (200, "text/javascript", "no-cache", ХЕШИ[f]))
    eq("стиль: 200, text/css, файл пакета (метка ?v= — тот же файл)", [Р_["/owner/rates.css"][:2], Р_["/owner/rates.css"][3],
                                                                    Р_["/owner/rates.css?v=495d09b7"][3]],
       [(200, "text/css"), ХЕШИ[СТИЛЬ], ХЕШИ[СТИЛЬ]])
    eq("стенд проверок и шрифты пакета в STAR не легли", [Р_["/owner/qa/index.html"][0], Р_["/owner/fonts.css"][0]], [404, 404])
    for f in (МОДУЛЬ, МОДЕЛЬ, СТИЛЬ):
        eq(f"{os.path.basename(f)} — байт в байт как в пакете", hashlib.sha256(open(f, "rb").read()).hexdigest(), ХЕШИ[f])
    eq("стиль подключён один раз, метка — начало его хеша",
       re.findall(r'<link rel="stylesheet" href="rates\.css\?v=([0-9a-f]+)">', src), [ХЕШИ[СТИЛЬ][:8]])
    eq("модуль подключается один раз — import('./rates.mjs'…)", len(re.findall(r"import\('\./rates\.mjs'", src)), 1)
    css_need = ("#accOv.rts .stk-top,#accOv.rts #accRail,#accOv.rts .stk-foot{display:none}",
                "html.rts-nodock .tabbar{display:none}",
                "#accOv.rts.bar-on #accMid{padding-bottom:0}",
                '#accOv #am-rates{--numeric:"AB Space Grotesk","AB Manrope",-apple-system,sans-serif}',
                '#accOv #am-rates .rf-phone{font-family:"AB Manrope"',
                "#accOv #am-rates .rf-item small,#accOv #am-rates .rf-buy small,#accOv #am-rates .rf-extra button small,#accOv #am-rates .rf-more h3,\n"
                '#accOv #am-rates .rf-editor .rf-for small.rf-author{font-family:"AB Manrope"')
    eq("оболочка раздела: шапка, рейка и подвал спрятаны; полоса вкладок прячется по слову модуля; шрифты — проекта",
       [src.count(x) for x in css_need], [1] * len(css_need))
    # каждое правило rates.css, где семейство названо прямо, перекрыто шрифтом проекта
    mod_css = open(СТИЛЬ, encoding="utf-8").read()
    прямо = sorted({m for m in re.findall(r"(Manrope|Space Grotesk)", re.sub(r"/\*.*?\*/", "", mod_css, flags=re.S))})
    eq("в стиле модуля семейства названы прямо (их и перекрывает страница)", прямо, ["Manrope", "Space Grotesk"])
    eq("шрифты проекта 'AB Manrope' и 'AB Space Grotesk' объявлены на странице",
       [bool(re.search(r"@font-face\{[^}]*font-family:'AB Manrope'", src)), bool(re.search(r"@font-face\{[^}]*font-family:'AB Space Grotesk'", src))],
       [True, True])
    # шаги назад и снятие модуля — в оболочке
    acc_open = _fn(src, "accOpen") or ""
    acc_close = _fn(src, "_accClose") or ""
    acc_back = _fn(src, "accBack") or ""
    eq("вход в раздел и уход: класс rts снимается, модуль снимается",
       ["'rts'" in acc_open, "rtsUnmount();" in acc_open, "'rts'" in acc_close, "rtsUnmount();" in acc_close], [True] * 4)
    eq("стрелка назад оболочки сначала спрашивает модуль — после «Бюджета»",
       acc_back.find("if(rtsBack()) return;") > acc_back.find("if(budBack()) return;") > 0, True)
    eq("раздел finrates — модуль", bool(re.search(r"if\(id === 'finrates'\) +accFinRates\(\);", acc_open)), True)
    eq("новые сутки — раз в минуту, возврат из свёрнутого — снимок заново",
       [src.count("setInterval(rtsDayTick, 60000);"), src.count("Telegram.WebApp.onEvent('activated', rtsWake);")], [1, 1])
    eq("вход из ведомости: «Курс доллара» → «Курсы валют», возврат — в ведомость",
       "accOpen('finrates');\n  ACC_BACK = () => { FB.payBack = !!FB.payPos; accOpen('finpay'); };" in (_fn(src, "pyrRatesGo") or ""), True)
    старое = ("let FX = null", "function fxLoad", "function fxRender", "function fxTakeGo", "function fxTakeSave", "function fhRatesHtml",
              "fxTakeRender", ".fhr-", "fv-market", ".fx-take", "if(!FX) fxLoad();", "FX_TAKE_NAME")
    eq("прежняя страница курсов убрана (код и стиль)", [x for x in старое if x in src], [])
    eq(".fin-strip.four (сводка «Прайса») осталась", ".fin-strip.four{" in src and "opr-sum" in src, True)
    # стиль STAR на узлы модуля не ложится: правил STAR с классами модуля (rf-*) и #am-rates — только оболочка «Курсов»
    чужие = [s for s in _селекторы(re.sub(r"<script.*?</script>", "", src, flags=re.S))
             if re.search(r"\.rf-|#am-rates", s) and not s.startswith("#accOv #am-rates")]
    eq("стиль STAR не задевает узлы модуля (правила с .rf-*/#am-rates — только перекрытие шрифтов)", чужие, [])
    eq("имена rts*/RTS на странице — только переходник «Курсов»",
       sorted(set(re.findall(r"\bfunction (rts\w+)\(", src))),
       sorted(["rtsMod", "rtsDec", "rtsSame", "rtsSnap", "rtsLoad", "rtsSave", "rtsLater", "rtsMeasure", "rtsDock", "rtsViewport",
               "rtsLeave", "rtsBridge", "rtsFocusIn", "rtsDay", "rtsBack", "rtsDayTick", "rtsWake", "rtsUnmount"]))


# ── Д. Чуткость ──────────────────────────────────────────────────────────────
def _подмена(mod, имя, a, b):
    было = getattr(mod, имя)
    src = inspect.getsource(было)
    assert src.count(a) == 1, (имя, a, src.count(a))
    exec(compile(src.replace(a, b), имя + "_mut", "exec"), mod.__dict__)
    return было


ПОРЧИ = (   # имя, модуль, функция, было, стало (или атрибут модуля: имя, модуль, атрибут, None, значение)
    ("курс на экране не сверяется (was)", fx_take, "set_rate", '            if _value(was) != cur:\n                return False, "conflict"\n', ""),
    ("повтор того же курса пишет второй раз", fx_take, "set_rate", "            if cur == v:\n", "            if False:\n"),
    ("курс округляется до 4 знаков", fx_take, "_value", "    v = float(d)\n", "    v = round(float(d), 4)\n    d = Decimal(repr(v))\n"),
    ("число, что не встанет в базу таким, как набрано, принимается", fx_take, "_value",
     "    if not (0 < v <= RATE_MAX) or Decimal(repr(v)) != d:", "    if not (0 < v <= RATE_MAX):"),
    ("без замка: два телефона разом — пишут оба", fx_take, "_LOCK", None, contextlib.nullcontext()),
    ("курс не прочитан — пишет по умолчанию", fx_take, "set_rate", '                return False, "unavailable"\n',
     "                cur = _rate_of({}, code)\n"),
    ("в ответе — курс до записи (кеш не сброшен)", fx_take, "set_rate", "        drop()\n    log.info", "    log.info"),
    ("конфликт — 400, а не 409", rates, "handle_take_set", "status=409", "status=400"),
    ("тело не объект — сервер падает", rates, "handle_take_set", "    if not isinstance(body, dict):\n        body = {}\n", ""),
    ("was — всегда, и у прежней страницы", rates, "handle_take_set", '**({"was": body["was"]} if "was" in body else {})',
     'was=body.get("was")'),
)

ПОРЧИ_СТРАНИЦЫ = (   # имя, было, стало — на странице ровно один раз
    ("покупает и продаёт перепутаны", "buy: rtsDec(r.cash_aed), sell: rtsDec(r.cash_buy_aed)",
     "buy: rtsDec(r.cash_buy_aed), sell: rtsDec(r.cash_aed)"),
    ("мелкое число — с экспонентой", "return /e/i.test(s) ? v.toFixed(20).replace(/\\.?0+$/, '') : s;", "return s;"),
    ("время курса не передаётся", "received: d.fetched_at ? new Date(d.fetched_at).toISOString() : null,", "received: null,"),
    ("«молчит» не передаётся", "stale: d.silent === true,", "stale: false,"),
    ("кто менял — не передаётся", "rate: rtsDec(t.rate) || '', by: t.by_name || null}))", "rate: rtsDec(t.rate) || '', by: null}))"),
    ("ответа без списка курсов — пустой снимок", "if(!d || !Array.isArray(d.rates)) throw new Error('rates: нет ответа');",
     "if(!d || !Array.isArray(d.rates)) d = {rates: []};"),
    ("запись без курса экрана (was)", "body: {code, rate, was: previous, as: _meName()}", "body: {code, rate, as: _meName()}"),
    ("ответ оборвался — без перечитывания", "    if(!(e && e.status)){\n", "    if(false){\n"),
    ("отмена — с перечитыванием", "    if(signal && signal.aborted) throw e;\n", ""),
    ("сбой записи — список не перечитывается", "    rtsLater();\n    throw e;\n", "    throw e;\n"),
    ("в ответе — отправленное, а не записанное", "return {code: r.code, rate: rtsDec(r.rate) || '', by: r.by_name || null};",
     "return {code, rate, by: _meName()};"),
    ("перечитали — другое число принято за записанное", "if(row && rtsSame(row.rate, rate)) return row;", "if(row) return row;"),
    ("размеры: и высота области", "if(h > 0){ RTS.dock = h; return {dockHeight: h}; }", "if(h > 0){ RTS.dock = h; return {dockHeight: h, height: 700}; }"),
    ("размеры: полоса спрятана модулем — ноль", "return {dockHeight: document.documentElement.classList.contains('rts-nodock') ? RTS.dock : 0};",
     "return {dockHeight: 0};"),
    ("размеры: полоса не над разделом — всё равно её высота", "if(!ov || !bar || !ov.classList.contains('bar-on')) return {dockHeight: 0};",
     "if(!ov || !bar) return {dockHeight: 0};"),
    ("полоса прячется и вне «Курсов»", "!!hidden && ACC_VIEW === 'finrates'", "!!hidden"),
    ("область: отписка не снимает телеграм", "    try{ if(tg && tg.offEvent) ev.forEach(n => tg.offEvent(n, on)); }catch(e){}\n", ""),
    ("область: высота полосы вкладок не слушается", "  if(ro) ro.observe(bar);\n", ""),
    ("назад с главной — всегда «Финансы»", "  if(ACC_VIEW !== 'finrates') return;\n  if(ACC_BACK){ const f = ACC_BACK; ACC_BACK = null; f(); return; }\n",
     "  if(ACC_VIEW !== 'finrates') return;\n"),
    ("назад с главной — мимо чек-листа",
     "  if(ACC_VIEW !== 'finrates') return;\n  if(ACC_BACK){ const f = ACC_BACK; ACC_BACK = null; f(); return; }\n  if(CKL_RETURN){ CKL_RETURN = false; accChecklist(); return; }\n",
     "  if(ACC_VIEW !== 'finrates') return;\n  if(ACC_BACK){ const f = ACC_BACK; ACC_BACK = null; f(); return; }\n"),
    ("назад — и вне «Курсов»", "if(!RTS.api || ACC_VIEW !== 'finrates') return false;", "if(!RTS.api) return false;"),
    ("фокус модуля доходит до сторожа клавиатуры", "function rtsFocusIn(e){ e.stopPropagation(); }", "function rtsFocusIn(e){}"),
    ("слушатель фокуса не повешен", "  host.addEventListener('focusin', rtsFocusIn);\n", ""),
    ("вход сбрасывает возврат в ведомость", "_setText('accTitle', 'Курсы валют'); _setText('accSub', 'Финансы');",
     "ACC_BACK = null; _setText('accTitle', 'Курсы валют'); _setText('accSub', 'Финансы');"),
    ("класса раздела нет", "  ov.classList.add('rts');\n  mid.innerHTML = '<div id=\"rts-host\"></div>';",
     "  mid.innerHTML = '<div id=\"rts-host\"></div>';"),
    ("ушли, пока грузился модуль, — всё равно встаёт", "  if(gone()) return;\n  ov.classList.add('rts');", "  ov.classList.add('rts');"),
    ("модуль упал при показе — раздел с классом", "    ov.classList.remove('rts'); rtsDock(false);\n", "    rtsDock(false);\n"),
    ("новые сутки — перечитывает каждую минуту", "  if(!RTS.day || t === RTS.day) return;\n", "  if(!RTS.day) return;\n"),
    ("новые сутки — не перечитывает", "  RTS.day = t;\n  RTS.api.refresh();\n}", "  RTS.day = t;\n}"),
    ("уход — модуль не снимается", "if(RTS.api){ try{ RTS.api.destroy(); }catch(e){} RTS.api = null; }", "RTS.api = null;"),
    ("уход — полоса вкладок остаётся спрятанной", "  document.documentElement.classList.remove('rts-nodock');\n}", "}"),
    ("модуль не загрузился — повтор без метки", "import('./rates.mjs' + (RTS.tries ? '?r=' + RTS.tries : ''))", "import('./rates.mjs')"),
    ("модуль не загрузился — насовсем", "RTS.mod = null; RTS.tries++; throw e;", "RTS.tries++; throw e;"),
    ("права: можно всё", "canEdit: code => RTS_CODES.has(code),", "canEdit: code => true,"),
    ("права: не строго логическое", "canEdit: code => RTS_CODES.has(code),", "canEdit: code => RTS_CODES.has(code) ? 'да' : '',"),
    ("стиль: без метки своего хеша", '<link rel="stylesheet" href="rates.css?v=495d09b7">', '<link rel="stylesheet" href="rates.css">'),
    ("шрифт чисел — пакета, не проекта", '#accOv #am-rates{--numeric:"AB Space Grotesk","AB Manrope",-apple-system,sans-serif}\n', ""),
    ("полоса вкладок не прячется по слову модуля", "html.rts-nodock .tabbar{display:none}\n", ""),
    ("шапка и подвал оболочки не спрятаны", "#accOv.rts .stk-top,#accOv.rts #accRail,#accOv.rts .stk-foot{display:none}\n", ""),
    ("стрелка оболочки — мимо модуля", "  if(rtsBack()) return;\n", ""),
    ("вход в раздел — модуль прошлого захода не снимается",
     "  rtsUnmount();                                        // «Курсы валют» (модуль пакета) — тоже\n", ""),
    ("уход из раздела — модуль не снимается",
     "  rtsUnmount();                                        // «Курсы валют» сняты; следующий вход — с главной\n", ""),
    ("класс раздела остаётся при входе в другой", "'bud', 'rts', 'anl', 'cdy', 'sfe', 'pyr'", "'bud', 'anl', 'cdy', 'sfe', 'pyr'"),
)


async def _тихо(f):
    до = len(FAIL); ТИХО[0] = True
    упал = ""
    try:
        try:
            await f()
        except Exception as e:                       # noqa: BLE001 — упавший прогон поимкой не считается
            tb = [x for x in traceback.extract_tb(e.__traceback__) if x.filename.endswith("test_rates_module.py")]
            упал = (f"{type(e).__name__}: {e}"[:160] + (f" (строка {tb[-1].lineno})" if tb else ""))
        return len(FAIL) - до, упал
    finally:
        del FAIL[до:]; ТИХО[0] = False


async def проверки(src):
    Ф = await сценарии(src)
    проверки_снимка(Ф)
    проверки_записи(Ф)
    проверки_связки(Ф)
    проверки_раздачи(Ф, src)


def _нужна(имя):
    return not (os.environ.get("RTS_ONLY") and os.environ["RTS_ONLY"] not in имя)


async def поломки():
    чистая = open(СТРАНИЦА, encoding="utf-8").read()
    раздел("── Д. Порчи сервера: каждую ловят пункты ──")
    for имя, mod, функция, a, b in ПОРЧИ:
        if not _нужна(имя):
            continue
        if a is None:
            было = getattr(mod, функция)
            setattr(mod, функция, b)
        else:
            было = _подмена(mod, функция, a, b)
        try:
            поймано, упал = await _тихо(lambda: проверки(чистая))
        finally:
            setattr(mod, функция, было)
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)
    раздел("── Д2. Порчи страницы: каждую ловят пункты ──")
    for имя, a, b in ПОРЧИ_СТРАНИЦЫ:
        if not _нужна(имя):
            continue
        if чистая.count(a) != 1:
            eq(f"образец порчи встречается на странице один раз: {имя}", чистая.count(a), 1)
            continue
        поймано, упал = await _тихо(lambda: проверки(чистая.replace(a, b)))
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)
    после, упал = await _тихо(lambda: проверки(чистая))
    eq("после возврата правил сценарий снова чистый", (после, упал), (0, ""))


async def main():
    await проверки(open(СТРАНИЦА, encoding="utf-8").read())
    if FAIL or os.environ.get("RTS_FAST"):
        print("── Д. порчи не гонялись" + (": сценарий не прошёл ──" if FAIL else " (RTS_FAST) ──"))
    else:
        await поломки()
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
