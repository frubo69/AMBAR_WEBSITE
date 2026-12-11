"""Удержание за списание, внесённое в STAR своей рукой: учётка STAR — не плательщик
(владелец, 11 дек 2026: «за 8 число там удержание 29 29 с водителя и с амбара /
это как вообще … / амбар вообще к этому причастен быть не должен / удержание
было только с водитлея»).

Что было. Окно «Удержать за списание» ставило плательщиком по умолчанию того,
кто записал списание. У заявки водителя это верно: кто разбил, тот и внёс. У
списания, внесённого в STAR своей рукой, автор — подпись учётки STAR. Человеком
команды она не является, поэтому её фишка вставала последней, под «Старшими», и
уже выбранной. Нажали водителя — выбранных стало двое, окно спросило «Кто
сколько платит» и разложило сумму поровну: 58 AED за полкоробки пива легли 29 на
водителя и 29 на учётку. В «Зарплатах» под именем учётки появилась строка с
удержанием, в «Расходах» и «Долгах» — второй плательщик.

А. Сервер, настоящие ручки на базе в памяти (mongomock) и настоящем реестре:
   • строка списания для STAR говорит, своей ли рукой оно внесено (own);
   • как это лежало: удержание 29 + 29 на водителя и на учётку — что показывают
     «Зарплаты» и «Расходы»;
   • POST …/compensate: с подписи учётки STAR, записавшей это списание, удержать
     нельзя — ни долей, ни целиком (400 own_author), запись при отказе не
     меняется; с водителя — можно, снять удержание — можно;
   • старший, внёсший списание со своей учётки под именем из расписания, и
     человек «Зарплат» — люди команды, с них удержать можно;
   • заявка водителя: автор — плательщик, как и был; двое водителей — как было;
     согласование с виной без названного человека ставит удержание на автора.
Б. Страница, настоящие функции окна из owner/index.html в node на маленьком DOM
   с разбором разметки, на ответах ручек из А, с нажатиями:
   • своё списание: никто не выбран, фишки учётки нет; «Удержать» без человека
     ничего не шлёт; выбрали водителя — один запрос на всю сумму, без шага
     «Кто сколько платит»;
   • запись, как она лежит на бою (29 + 29): фишки учётки нет; выбрали
     водителя — «Удержать» переписывает удержание на него целиком;
   • своё списание старшего: его фишка одна и не выбрана;
   • заявка водителя: автор выбран; уехавший автор — фишкой под «Старшими»,
     выбран; согласование — автор выбран; двое водителей — доли поровну.
В. Запросы страницы из Б уходят в настоящие ручки: удержание встаёт на одного
   водителя, строки учётки в «Зарплатах» нет; запрос прежней страницы (водитель
   + учётка) сервер не принимает.

Имена выдуманные, район настоящий. Тест ничего никуда не шлёт: ключи ботов
обнуляются до загрузки кода.

    python3 tools/test_wo_comp_own.py
    AMBAR_PAGE=/путь/к/прежней/owner/index.html python3 tools/test_wo_comp_own.py
"""
import asyncio, base64, json, os, re, subprocess, sys, tempfile, types
from datetime import datetime, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from aiohttp.test_utils import make_mocked_request                     # noqa: E402
from mongomock_motor import AsyncMongoMockClient                       # noqa: E402
import bizday, db, backdate                                            # noqa: E402
import stock_routes as SR, stock_value as SV                           # noqa: E402
import driver_routes as DR, expense_routes as ER, finance_routes as FR  # noqa: E402
import owner_routes, pay_notify, config_staff as staff                 # noqa: E402
from config_offices import OFFICE_IDS, OFFICE_CODES                    # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL = []
D, M = "2026-12-06", "2026-12"
РАЙОН = next(i for i in OFFICE_IDS if OFFICE_CODES.get(i) == "B3")
ПИВО = "p43"
ВОД, ВОД2, УШЁЛ = "Тест-водитель", "Тест-водитель 2", "Тест-уехавший"
СТАРШИЙ, КЛАД, ОПЕР = "Тест-старший", "Тест-кладовщик", "Тест-оператор"
STAR = "STAR Тест"                      # подпись учётки STAR: в команде такого человека нет
КАДР = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8" + b"x" * 2400).decode()
СВОИ = (ВОД, ВОД2, УШЁЛ, СТАРШИЙ, КЛАД, ОПЕР, STAR)


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


def req(метод, path, body=None, match=None, **поля):
    r = make_mocked_request(метод, path, match_info=match or {})
    r._read_bytes = json.dumps(body or {}).encode()
    for k, v in поля.items(): r[k] = v
    return r


async def call(h, r):
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


async def своё(кто, cid):
    """Списание своей рукой в STAR: полкоробки пива, бой, B3."""
    st, r = await call(SR.handle_writeoff_add, req("POST", "/api/owner/stock/writeoff", {
        "item": ПИВО, "qty": 0.5, "kind": "бой", "district": РАЙОН, "photo": КАДР, "day": D,
        "as": кто, "cid": cid}, owner_id=1))
    return r.get("id") if st == 200 else None


async def заявка(кто, решить=True):
    """Заявка водителя; решить — согласовать без вопроса о вине."""
    я = {"name": кто, "district": РАЙОН, "district_code": "B3", "telegram_id": 0}
    st, r = await call(DR.handle_writeoff_add, req("POST", "/api/driver/writeoff",
                       {"item": ПИВО, "qty": 0.5, "kind": "бой", "photo": КАДР}, driver=я))
    wid = r.get("id") if st == 200 else None
    if wid and решить:
        await call(SR.handle_writeoff_decide, req("POST", f"/api/owner/stock/writeoff/{wid}/decide",
                   {"ok": True, "as": STAR}, match={"wid": wid}, owner_id=1))
    return wid


async def удержать(wid, body):
    return await call(SR.handle_writeoff_compensate, req("POST", f"/api/owner/stock/writeoff/{wid}/compensate",
                      {"as": STAR, **body}, match={"wid": wid}, owner_id=1))


async def comp(wid):
    c = (await db.writeoff_get(wid) or {}).get("comp") or {}
    if not c: return None
    return (c.get("who"), c.get("amount"), [(x["who"], x["amount"]) for x in c.get("split") or []])


async def список():
    st, L = await call(SR.handle_writeoffs, req("GET", f"/api/owner/stock/writeoffs?days=30&day={D}", owner_id=1))
    return L


async def картина(wid):
    """Что о списании wid видно в деньгах: удержания «Зарплат», «Расходы» дня и
    строки ведомости на выдуманные имена."""
    book = await FR.build(M)
    pay = book.get("pay") or {}
    hist = sorted((h["name"], h["amount"]) for h in pay.get("history") or [] if h.get("wid") == wid)
    held = sorted((h["who"], sum(i["amount"] for i in h["items"] if i["id"] == wid))
                  for h in await ER._held(D, D) if any(i["id"] == wid for i in h["items"]))
    люди = sorted(p["name"] for p in pay.get("people") or [] if p["name"] in (ВОД, STAR))
    return {"зарплаты": hist, "расходы": held, "ведомость": люди}


async def сервер():
    print("── А. сервер ──────────────────────────────────────────────────")
    db._db = AsyncMongoMockClient()["ambar_wo_comp_own"]
    for m in (SR, DR, ER, FR):
        m._biz_day = lambda *a, **k: D
    bizday.biz_day = lambda *a, **k: D
    async def cost_map(): return {ПИВО: 116.0}                 # полкоробки по закупке — 58
    SV.cost_map = cost_map
    async def _nop(*a, **k): return None
    async def _photo(*a, **k): return [{"chat_id": 1, "message_id": 1}]
    owner_routes.notify_owners = _nop; owner_routes.notify_owners_photo = _photo
    owner_routes.tg_edit_caption = _nop; pay_notify.tell_safe = _nop
    backdate.notify = _nop; SR.backdate = types.SimpleNamespace(notify=_nop)
    for n in (ВОД, ВОД2):
        await db.driver_add(n, РАЙОН, 1)
    await staff.sync(force=True)
    staff.SENIOR_OPERATORS.append({"id": "test-senior", "name": СТАРШИЙ, "telegram_id": 0})
    await db.fin_person_set(КЛАД, {"role": "other"})
    await db.fin_person_set(f"{ОПЕР} · оператор", {"role": "operator"})
    await db.save_stock_count(РАЙОН, D, {"district": РАЙОН, "day": D,
        "counted_at": datetime(2026, 12, 6, 6, 0, tzinfo=timezone.utc).isoformat(), "first_time": True, "counted_by": 0,
        "lines": [{"id": ПИВО, "name": "Пиво", "price": 100, "unit": 24, "actual": 20, "counted": True}]})

    ID = {"own": await своё(STAR, "t-own"), "bad": await своё(STAR, "t-bad"), "old": await своё(STAR, "t-old"),
          "sen": await своё(СТАРШИЙ, "t-sen"), "klad": await своё(КЛАД, "t-klad"), "oper": await своё(ОПЕР, "t-oper"),
          "drv": await заявка(ВОД), "gone": await заявка(УШЁЛ), "two": await заявка(ВОД), "pend": await заявка(ВОД, решить=False),
          "blame": await заявка(ВОД, решить=False)}
    eq("записи заведены", [k for k, v in ID.items() if not v], [])
    # Запись, как она лежит на бою: удержание 58, доли 29 водителю и 29 учётке.
    await db.writeoff_compensate(ID["bad"], f"{ВОД}, {STAR}", 58, "", 1, STAR,
                                 [{"who": ВОД, "amount": 29}, {"who": STAR, "amount": 29}])

    L = await список()
    R = {r["id"]: r for r in (L.get("rows") or []) + (L.get("pending") or [])}
    eq("строка списания: внесено в STAR своей рукой — own, заявка водителя — нет",
       [R[ID[k]].get("own") for k in ("own", "bad", "sen", "drv", "gone", "pend")], [True, True, True, False, False, False])
    eq("сумма по правилу у полкоробки — закупка 58", (R[ID["own"]].get("due"), R[ID["own"]].get("qty"), R[ID["own"]].get("by")), (58, 0.5, STAR))

    print("  · как это лежало")
    eq("29 + 29: в «Зарплатах» и «Расходах» два плательщика, в ведомости строка с именем учётки",
       await картина(ID["bad"]), {"зарплаты": [(STAR, 29), (ВОД, 29)], "расходы": [(STAR, 29), (ВОД, 29)], "ведомость": [STAR, ВОД]})

    print("  · своё списание: учётка STAR — не плательщик")
    st, r = await удержать(ID["old"], {"who": f"{ВОД}, {STAR}", "amount": 58,
                                      "split": [{"who": ВОД, "amount": 29}, {"who": STAR, "amount": 29}]})
    eq("ВОДИТЕЛЬ + УЧЁТКА ДОЛЯМИ — ОТКАЗ, ЗАПИСЬ НЕ ТРОНУТА", (st, r.get("error"), await comp(ID["old"])), (400, "own_author", None))
    st, r = await удержать(ID["old"], {"who": STAR, "amount": 58})
    eq("УЧЁТКА ОДНА — ОТКАЗ", (st, r.get("error"), await comp(ID["old"])), (400, "own_author", None))
    st, r = await удержать(ID["old"], {"who": ВОД, "amount": 58})
    eq("с водителя — удержано целиком", (st, await comp(ID["old"])), (200, (ВОД, 58, [])))
    st, r = await удержать(ID["old"], {"who": f"{ВОД}, {STAR}", "amount": 58,
                                      "split": [{"who": ВОД, "amount": 29}, {"who": STAR, "amount": 29}]})
    eq("отказ поверх стоящего удержания его не меняет", (st, await comp(ID["old"])), (400, (ВОД, 58, [])))
    st, r = await удержать(ID["old"], {"who": "", "amount": 0})
    eq("снять удержание — как было", (st, await comp(ID["old"])), (200, None))

    print("  · люди команды, внёсшие списание сами")
    st, _ = await удержать(ID["sen"], {"who": СТАРШИЙ, "amount": 58})
    eq("старший под именем из расписания — с него можно", (st, await comp(ID["sen"])), (200, (СТАРШИЙ, 58, [])))
    st, _ = await удержать(ID["sen"], {"who": f"{ВОД}, {СТАРШИЙ}", "amount": 58,
                                      "split": [{"who": ВОД, "amount": 29}, {"who": СТАРШИЙ, "amount": 29}]})
    eq("водитель и старший долями — можно", (st, await comp(ID["sen"])), (200, (f"{ВОД}, {СТАРШИЙ}", 58, [(ВОД, 29), (СТАРШИЙ, 29)])))
    st, _ = await удержать(ID["klad"], {"who": КЛАД, "amount": 58})
    st2, _ = await удержать(ID["oper"], {"who": ОПЕР, "amount": 58})
    eq("человек «Зарплат» (и под ключом с ролью) — можно", (st, st2, await comp(ID["klad"]), await comp(ID["oper"])),
       (200, 200, (КЛАД, 58, []), (ОПЕР, 58, [])))

    print("  · заявка водителя — как было")
    st, _ = await удержать(ID["drv"], {"who": ВОД, "amount": 58})
    eq("автор заявки — плательщик", (st, await comp(ID["drv"])), (200, (ВОД, 58, [])))
    st, _ = await удержать(ID["gone"], {"who": УШЁЛ, "amount": 58})
    eq("автор, которого нет в реестре, — плательщик", (st, await comp(ID["gone"])), (200, (УШЁЛ, 58, [])))
    st, _ = await удержать(ID["two"], {"who": f"{ВОД}, {ВОД2}", "amount": 58,
                                      "split": [{"who": ВОД, "amount": 29}, {"who": ВОД2, "amount": 29}]})
    eq("двое водителей долями", (st, await comp(ID["two"])), (200, (f"{ВОД}, {ВОД2}", 58, [(ВОД, 29), (ВОД2, 29)])))
    st, r = await call(SR.handle_writeoff_decide, req("POST", f"/api/owner/stock/writeoff/{ID['blame']}/decide",
                       {"ok": True, "blame": True, "as": STAR}, match={"wid": ID["blame"]}, owner_id=1))
    eq("согласование с виной без названного человека — удержание на авторе", (st, await comp(ID["blame"])), (200, (ВОД, 58, [])))

    return {"ids": ID, "rows": L.get("rows") or [], "pending": L.get("pending") or [], "staff": await owner_routes._staff_payload(),
            "names": {"vod": ВОД, "vod2": ВОД2, "gone": УШЁЛ, "sen": СТАРШИЙ, "star": STAR}, "mine": list(СВОИ)}


def _fn(src, head):
    """Функция целиком: от заголовка до первой «}» в начале строки."""
    m = re.search(r"^" + re.escape(head) + r".*?\n\}\n", src, re.S | re.M)
    return m.group(0) if m else None


def _line(src, head):
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


УЗЕЛ = r"""
const F = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const tick = () => new Promise(r => setImmediate(r));
const TOAST = [], SENT = [];
let RELOADS = 0, CREW = null, ACC_WO = null;
const unesc = s => String(s).replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
// ── маленький DOM: дерево из разметки, innerHTML у любого узла, выборка «#id .класс.класс» ──
const VOID = new Set(['input', 'br', 'img', 'hr']);
function node(tag, attrs){
  const cls = new Set(String(attrs.class || '').split(/\s+/).filter(Boolean));
  const e = {tag, attrs, kids: [], parent: null, id: attrs.id || '', dataset: {},
    value: attrs.value !== undefined ? unesc(attrs.value) : '', disabled: 'disabled' in attrs, has: c => cls.has(c),
    classList: {add: c => { cls.add(c); }, remove: c => { cls.delete(c); }, contains: c => cls.has(c),
      toggle: (c, f) => { const on = f === undefined ? !cls.has(c) : !!f; if(on) cls.add(c); else cls.delete(c); return on; }}};
  Object.keys(attrs).forEach(k => { if(k.startsWith('data-')) e.dataset[k.slice(5)] = unesc(attrs[k]); });
  Object.defineProperty(e, 'className', {get: () => [...cls].join(' '), set: v => { cls.clear(); String(v).split(/\s+/).filter(Boolean).forEach(c => cls.add(c)); }});
  Object.defineProperty(e, 'innerHTML', {set: h => { e.kids = []; build(e, String(h)); }, get: () => ''});
  Object.defineProperty(e, 'textContent', {get: () => text(e), set: v => { e.kids = [String(v)]; }});
  e.querySelectorAll = sel => all(e, sel); e.focus = () => {}; e.select = () => {};
  return e;
}
function build(root, html){
  const re = /<(\/?)([a-zA-Z][\w-]*)((?:\s+[\w:-]+(?:="[^"]*")?)*)\s*(\/?)>|([^<]+)/g;
  let cur = root, m;
  while((m = re.exec(html))){
    if(m[5] !== undefined){ if(m[5].trim()) cur.kids.push(unesc(m[5])); continue; }
    const tag = m[2].toLowerCase();
    if(m[1]){ let p = cur; while(p !== root && p.tag !== tag) p = p.parent; if(p !== root) cur = p.parent; continue; }
    const attrs = {}; (m[3] || '').replace(/([\w:-]+)(?:="([^"]*)")?/g, (_, k, v) => { attrs[k] = v === undefined ? '' : v; return ''; });
    const e = node(tag, attrs); e.parent = cur; cur.kids.push(e);
    if(!VOID.has(tag) && !m[4]) cur = e;
  }
}
const text = e => !e ? null : e.kids.map(k => typeof k === 'string' ? k : text(k)).join(' ').replace(/\s+/g, ' ').trim();
function walk(e, out){ for(const k of e.kids){ if(typeof k === 'string') continue; out.push(k); walk(k, out); } return out; }
function all(root, sel){
  const comps = sel.trim().split(/\s+/).map(p => ({id: (/#([\w-]+)/.exec(p) || [])[1] || '', tag: (/^([a-zA-Z][\w-]*)/.exec(p) || [])[1] || '',
    cls: [...p.matchAll(/\.([\w-]+)/g)].map(x => x[1])}));
  const ok = (e, c) => (!c.id || e.id === c.id) && (!c.tag || e.tag === c.tag) && c.cls.every(x => e.has(x));
  return walk(root, []).filter(e => { if(!ok(e, comps[comps.length - 1])) return false;
    let i = comps.length - 2, p = e.parent; while(i >= 0 && p && p.tag){ if(ok(p, comps[i])) i--; p = p.parent; } return i < 0; });
}
const BODY = node('body', {}); build(BODY, '<div id="woCompOv"></div>');
const document = {getElementById: id => walk(BODY, []).find(e => e.id === id) || null, querySelectorAll: sel => all(BODY, sel)};
// ── окружение страницы ──
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}};
const IC = n => '<svg data-i="' + n + '"></svg>';
const fmt = v => String(Math.round(v)), fmtQty = n => String(n).replace('.', ',');
const _toast = t => { TOAST.push(t); }, _meName = () => F.names.star, confirm = () => true;
const woReload = async () => { RELOADS++; };
const ownerApi = {ownerFetch: async (url, o) => { o = o || {}; SENT.push([o.method || 'GET', url, o.body || null]);
  return url === '/api/owner/staff' ? F.staff : {ok: true}; }};
function run(el, code){ return (function(){ return eval(code); }).call(el); }
/*КУСКИ*/
(async () => {
  const out = {}, N = F.names, ID = F.ids, OV = document.getElementById('woCompOv');
  const mine = n => F.mine.includes(n) ? n : '(не тестовое имя)';
  const chips = () => document.querySelectorAll('#woCompWho .wo-who');
  const chip = n => chips().find(b => b.dataset.n === n);
  const btn = t => document.querySelectorAll('#woCompActs button').find(b => text(b) === t);
  const click = el => el ? run(el, unesc(el.attrs.onclick || '')) : 'нет такой кнопки';
  const posts = () => SENT.filter(s => s[0] === 'POST');
  const view = () => ({title: text(document.querySelectorAll('.wo-c-t')[0]), on: chips().filter(b => b.has('on')).map(b => mine(b.dataset.n)),
    amount: (document.getElementById('woCompAmt') || {}).value, acts: document.querySelectorAll('#woCompActs button').map(b => text(b)), shown: OV.has('show')});
  const has = n => chips().filter(b => b.dataset.n === n).length;
  const parts = () => document.querySelectorAll('.wo-sp-a').map(i => [mine(i.dataset.n), i.value]);
  const reset = () => { woCompClose(); SENT.length = 0; TOAST.length = 0; };
  ACC_WO = {rows: F.rows, pending: F.pending};

  // ── своё списание без удержания ──
  await woCompOpen(null, ID.own);
  out.own = {...view(), star: has(N.star), vod: has(N.vod), staff: SENT.filter(s => s[1] === '/api/owner/staff').length};
  SENT.length = 0;
  await click(btn('Удержать')); await tick();
  out.ownEmpty = {toast: TOAST.slice(), sent: posts().length, shown: OV.has('show'), title: text(document.querySelectorAll('.wo-c-t')[0])};
  reset(); await woCompOpen(null, ID.own); SENT.length = 0;
  click(chip(N.vod)); out.ownPicked = view().on;
  await click(btn('Удержать')); await tick();
  out.ownSave = {sent: posts(), toast: TOAST.slice(), shown: OV.has('show'), reloads: RELOADS};

  // ── запись, как она лежит на бою: 29 водителю + 29 учётке ──
  reset(); await woCompOpen(null, ID.bad); SENT.length = 0;
  out.bad = {...view(), star: has(N.star)};
  click(chip(N.vod));
  await click(btn('Удержать')); await tick();
  out.badSave = {sent: posts(), toast: TOAST.slice(), title: text(document.querySelectorAll('.wo-c-t')[0]), parts: parts()};

  // ── своё списание старшего ──
  reset(); await woCompOpen(null, ID.sen);
  out.sen = {on: view().on, chips: has(N.sen)};

  // ── заявки водителей — как было ──
  reset(); await woCompOpen(null, ID.drv); out.drv = view().on;
  reset(); await woCompOpen(null, ID.gone); out.gone = {on: view().on, chips: has(N.gone)};
  reset(); await woCompOpen(null, ID.pend, 'approve'); out.pend = view();

  // ── двое водителей: доли ──
  reset(); await woCompOpen(null, ID.own); SENT.length = 0;
  click(chip(N.vod)); click(chip(N.vod2));
  await click(btn('Удержать')); await tick();
  out.two = {title: text(document.querySelectorAll('.wo-c-t')[0]), parts: parts(), hint: text(document.getElementById('woSplitHint')),
    go: (document.getElementById('woSplitGo') || {}).disabled, acts: document.querySelectorAll('#woCompActs button').map(b => text(b)), sent: posts().length};
  await click(btn('Удержать')); await tick();
  out.twoSave = {sent: posts(), toast: TOAST.slice(), shown: OV.has('show')};
  process.stdout.write(JSON.stringify(out));
})().catch(e => { process.stdout.write(JSON.stringify({error: String(e && e.stack || e)})); });
"""


def страница(F):
    print("── Б. страница ────────────────────────────────────────────────")
    src = open(PAGE, encoding="utf-8").read()
    части = {
        "escS": _line(src, "function escS(s){"),
        "WO_COMP": _line(src, "let WO_COMP = null"),
        "WO_SPLIT": _line(src, "let WO_SPLIT = null"),
        "woCompOpen": _fn(src, "async function woCompOpen(ev, id, режим){"),
        "woCompPick": _fn(src, "function woCompPick(b){"),
        "woCompNames": _fn(src, "function woCompNames(){"),
        "woSplitOpen": _fn(src, "function woSplitOpen(names, total, note){"),
        "woSplitParts": _fn(src, "function woSplitParts(){"),
        "woSplitTyped": _fn(src, "function woSplitTyped(){"),
        "woSplitEven": _fn(src, "function woSplitEven(){"),
        "woSplitBack": _fn(src, "function woSplitBack(){"),
        "woSplitSave": _fn(src, "async function woSplitSave(){"),
        "woCompClose": _fn(src, "function woCompClose(){"),
        "woCompSave": _fn(src, "async function woCompSave(on){"),
    }
    нет = [k for k, v in части.items() if not v]
    eq("функции окна удержания найдены на странице", нет, [])
    if нет:
        return {}
    with tempfile.TemporaryDirectory() as tmp:
        js, fx = os.path.join(tmp, "page.js"), os.path.join(tmp, "f.json")
        open(js, "w", encoding="utf-8").write(УЗЕЛ.replace("/*КУСКИ*/", "\n".join(части.values())))
        json.dump(F, open(fx, "w", encoding="utf-8"), ensure_ascii=False)
        p = subprocess.run(["node", js, fx], capture_output=True, text=True, timeout=60)
    try:
        r = json.loads(p.stdout)
    except Exception:
        r = {"error": (p.stderr or p.stdout)[-600:]}
    eq("страница исполнилась", r.get("error"), None)
    if r.get("error"):
        return {}
    ID, путь = F["ids"], lambda k: f"/api/owner/stock/writeoff/{F['ids'][k]}/compensate"
    кнопки = ["Отмена", "Удержать"]

    print("  · своё списание")
    eq("НИКТО НЕ ВЫБРАН, ФИШКИ УЧЁТКИ НЕТ, сумма по правилу стоит; штат прочитан один раз",
       r["own"], {"title": "Удержать за списание", "on": [], "amount": "58", "acts": кнопки, "shown": True, "star": 0, "vod": 1, "staff": 1})
    eq("«УДЕРЖАТЬ» БЕЗ ЧЕЛОВЕКА — НИЧЕГО НЕ УШЛО, окно на месте",
       r["ownEmpty"], {"toast": ["Выберите, с кого"], "sent": 0, "shown": True, "title": "Удержать за списание"})
    eq("нажали водителя — выбран он один", r["ownPicked"], [ВОД])
    eq("ОДИН ЗАПРОС НА ВСЮ СУММУ С ВОДИТЕЛЯ, без шага «Кто сколько платит»; окно закрыто, список перечитан",
       r["ownSave"], {"sent": [["POST", путь("own"), {"who": ВОД, "amount": 58, "note": "", "as": STAR}]],
                      "toast": [f"Удержано 58 AED · {ВОД}"], "shown": False, "reloads": 1})

    print("  · запись, как она лежит на бою")
    eq("ФИШКИ УЧЁТКИ НЕТ, сумма прежняя — 58, «Снять удержание» на месте",
       r["bad"], {"title": "Удержать за списание", "on": [], "amount": "58", "acts": ["Снять удержание"] + кнопки, "shown": True, "star": 0})
    eq("ВЫБРАЛИ ВОДИТЕЛЯ — «УДЕРЖАТЬ» ПЕРЕПИСЫВАЕТ УДЕРЖАНИЕ НА НЕГО ЦЕЛИКОМ, долей нет",
       r["badSave"], {"sent": [["POST", путь("bad"), {"who": ВОД, "amount": 58, "note": "", "as": STAR}]],
                      "toast": [f"Удержано 58 AED · {ВОД}"], "title": "Удержать за списание", "parts": []})

    print("  · своё списание старшего")
    eq("ЕГО ФИШКА ОДНА, ПОД «СТАРШИМИ», И НЕ ВЫБРАНА", r["sen"], {"on": [], "chips": 1})

    print("  · заявки водителей — как было")
    eq("автор заявки выбран", r["drv"], [ВОД])
    eq("автор, которого нет в команде, — своей фишкой, выбран", r["gone"], {"on": [УШЁЛ], "chips": 1})
    eq("согласование: автор выбран, «Без виновного» на месте",
       r["pend"], {"title": "Согласовать: кто платит", "on": [ВОД], "amount": "58", "acts": ["Без виновного"] + кнопки, "shown": True})

    print("  · двое водителей")
    eq("шаг «Кто сколько платит»: поровну, сходится, до отправки ничего не ушло",
       r["two"], {"title": "Кто сколько платит", "parts": [[ВОД, "29"], [ВОД2, "29"]], "hint": "Сходится: 58 из 58 AED", "go": False,
                  "acts": ["Поровну", "Назад", "Удержать"], "sent": 0})
    eq("доли уходят одним запросом",
       r["twoSave"], {"sent": [["POST", путь("own"), {"who": f"{ВОД}, {ВОД2}", "amount": 58, "note": "",
                                                    "split": [{"who": ВОД, "amount": 29}, {"who": ВОД2, "amount": 29}], "as": STAR}]],
                      "toast": [f"Удержано 58 AED · {ВОД} 29, {ВОД2} 29"], "shown": False})
    return r


async def по_кругу(F, r):
    print("── В. запросы страницы — в настоящие ручки ────────────────────")
    ID = F["ids"]
    for ключ, имя in (("ownSave", "own"), ("badSave", "bad")):
        sent = (r.get(ключ) or {}).get("sent") or []
        if len(sent) != 1:
            eq(f"запрос страницы по записи «{имя}»", len(sent), 1)
            continue
        st, _ = await call(SR.handle_writeoff_compensate, req("POST", sent[0][1], sent[0][2], match={"wid": ID[имя]}, owner_id=1))
        eq(f"«{имя}»: сервер принял, удержание на одном водителе", (st, await comp(ID[имя])), (200, (ВОД, 58, [])))
    eq("ЗАПИСЬ, ЛЕЖАВШАЯ 29 + 29: в «Зарплатах» и «Расходах» один водитель с 58, строки учётки в ведомости нет",
       await картина(ID["bad"]), {"зарплаты": [(ВОД, 58)], "расходы": [(ВОД, 58)], "ведомость": [ВОД]})
    L = await список()
    R = {x["id"]: x for x in L.get("rows") or []}
    eq("строка списания в STAR: удержано 58 с водителя",
       ((R[ID["bad"]].get("comp") or {}).get("who"), (R[ID["bad"]].get("comp") or {}).get("amount")), (ВОД, 58))
    wid = await своё(STAR, "t-prev")
    st, e = await удержать(wid, {"who": f"{ВОД}, {STAR}", "amount": 58,
                                "split": [{"who": ВОД, "amount": 29}, {"who": STAR, "amount": 29}]})
    eq("ЗАПРОС ПРЕЖНЕЙ СТРАНИЦЫ (водитель + учётка) сервер не принимает", (st, e.get("error"), await comp(wid)), (400, "own_author", None))


def main():
    F = asyncio.new_event_loop()
    asyncio.set_event_loop(F)
    данные = F.run_until_complete(сервер())
    r = страница(данные)
    F.run_until_complete(по_кругу(данные, r))
    print()
    if FAIL:
        print(f"ПРОВАЛЕНО: {len(FAIL)}")
        for f in FAIL: print("  ·", f)
        sys.exit(1)
    print("ВСЁ СОШЛОСЬ")


if __name__ == "__main__":
    main()
