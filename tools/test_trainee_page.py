"""Категория «ученик» в STAR: страница (владелец, 11 дек 2026: «надо везде такую
категорию добавить где у нас учет команды есть - ученик… 40 дирхам он получает
в любом случае каждый день… нужно продумать ручку чтоб эти 40 можно было ему
отключить за какой то отдельный день… как только он становится водителем…
одной кнопкой его можно было везде добавлять и до кучи выдавалась ссылка на
приложение»).

Сервер проверяет tools/test_trainee.py. Здесь — страница:

  А. Ответы настоящих ручек на базе в памяти (mongomock) и настоящем реестре
     водителей: завели двух учеников (с наставником и без), прошли сутки,
     выключили и вернули день, сменили наставника и район, отправили в архив,
     повысили. Эти ответы и ложатся на страницу в пункте Б.
  Б. Настоящие функции из owner/index.html, исполненные в node на маленьком
     DOM, с нажатиями и вводом: раздел «Ученики» ведомости; страница ученика
     (сводка питания, наставник, район, приезд, дни с выключателем); день
     выключается и возвращается одним запросом на нажатие; наставник и район —
     окном выбора, после смены сказано, что стало; «В архив уехавших» — день из
     календаря; «Новый ученик» — кнопка заперта без имени и района, имя не
     теряется при перерисовке, занятое имя сказано словами; «Сделать
     водителем» — район и свободная машина, один запрос при двойном нажатии,
     итог со ссылкой («Скопировать», «Отправить в Telegram», «Готово»), стрелка
     с формы ведёт на страницу ученика; ученики в «Кто на каком районе»; строка
     ученика в «Расходах смены» и в «Сборе»; страница его дня в «Сборе».

На прежней странице пункт Б падает целиком: блока учеников на ней нет.

Имена выдуманные, районы настоящие. Тест ничего никуда не шлёт: ключи ботов и
списки id обнуляются до загрузки кода.

    python3 tools/test_trainee_page.py
    AMBAR_PAGE=/путь/к/прежней/owner/index.html python3 tools/test_trainee_page.py
"""
import asyncio, json, os, re, subprocess, sys, tempfile
from datetime import datetime, timedelta
from urllib.parse import quote
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
os.environ["DRIVER_BOT_USERNAME"] = "test_driver_bot"
import logging; logging.disable(logging.CRITICAL)
from aiohttp.test_utils import make_mocked_request                     # noqa: E402
from mongomock_motor import AsyncMongoMockClient                       # noqa: E402
import bizday, db, backdate                                            # noqa: E402
import finance_routes as fr, expense_routes as er                      # noqa: E402
import owner_routes as own, cash_driver, config_staff as staff         # noqa: E402
from config_offices import OFFICE_IDS, OFFICE_CODES                    # noqa: E402
try:
    import trainee, trainee_routes as tr                               # noqa: E402
except ImportError:                                                    # прежний код: модулей ученика нет
    trainee = tr = None

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL = []
D1, D2, D3 = OFFICE_IDS[0], OFFICE_IDS[1], OFFICE_IDS[2]
К1, К2, К3 = OFFICE_CODES[D1], OFFICE_CODES[D2], OFFICE_CODES[D3]
НАСТ, НАСТ2, ВОД3 = "Тест-наставник", "Тест-наставник 2", "Тест-водитель 3"
У1, У2, НОВ = "Тест-ученик", "Тест-ученик 2", "Тест-новый"
КТО = "Тест-старший"
ВЧЕРА, M = "2026-12-10", "2026-12"
NOW = {"day": ВЧЕРА}


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)


def сдвиг(day, n):
    return (datetime.strptime(day, "%Y-%m-%d") + timedelta(days=n)).strftime("%Y-%m-%d")


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def post(h, body):
    r = make_mocked_request("POST", "/x"); r["owner_id"] = 1
    r._read_bytes = json.dumps({"as": КТО, **body}).encode()
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


async def get(h, q=""):
    r = make_mocked_request("GET", "/x" + (("?" + q) if q else "")); r["owner_id"] = 1
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


def свои(rows, key="name"):
    """Только выдуманные имена: реестр из кода может принести и другие."""
    return [r for r in rows if str((r.get(key) if isinstance(r, dict) else r) or "").startswith("Тест-")]


async def сервер():
    print("── А. ответы настоящих ручек ──────────────────────────────────")
    db._db = AsyncMongoMockClient()["ambar_trainee_page"]
    bizday.biz_day = lambda *a, **k: NOW["day"]
    fr._biz_day = lambda *a, **k: NOW["day"]
    er._biz_day = lambda *a, **k: NOW["day"]
    async def _note(*a, **k): pass
    backdate.notify = _note
    for n, d in ((НАСТ, D1), (НАСТ2, D2), (ВОД3, D3)):
        await db.driver_add(n, d, 1)
    await staff.sync(force=True)
    своб = await db.car_add("Тест-машина", "белая", "T 00001", 1)
    занята = await db.car_add("Тест-машина 2", "серая", "T 00002", 1)
    await db.car_set_driver(занята, НАСТ, 1)
    F = {"month": M, "yesterday": ВЧЕРА, "d": [D1, D2, D3], "codes": [К1, К2, К3], "car_free": своб, "car_taken": занята,
         "names": {"u1": У1, "u2": У2, "nast": НАСТ, "nast2": НАСТ2, "vod3": ВОД3, "new1": НОВ}}
    st1, _ = await post(tr.handle_add, {"name": У1, "day": сдвиг(ВЧЕРА, -2), "mentor": НАСТ, "month": M})
    st2, _ = await post(tr.handle_add, {"name": У2, "district": D2, "month": M})
    NOW["day"] = T = сдвиг(ВЧЕРА, 1)
    F["today"], F["day_m3"] = T, сдвиг(ВЧЕРА, -3)
    await trainee.sync()
    await db.save_driver_day(T, НАСТ, {"working": True})
    _, r = await get(tr.handle_card, "name=" + quote(У1)); F["card"] = r["trainee"]
    _, r = await get(tr.handle_card, "name=" + quote(У2)); F["card2"] = r["trainee"]
    F["book"] = await fr.build(M)
    F["staff"] = await own._staff_payload()
    _, F["meal_off"] = await post(tr.handle_meal, {"name": У1, "day": ВЧЕРА, "on": False})
    _, r = await get(er.handle_day, f"day={ВЧЕРА}"); F["exp_off"] = next(x for x in r["drivers"] if x["name"] == У1)
    _, F["meal_on"] = await post(tr.handle_meal, {"name": У1, "day": ВЧЕРА, "on": True})
    st3, F["no_day"] = await post(tr.handle_meal, {"name": У1, "day": сдвиг(ВЧЕРА, -1), "on": False})
    _, F["set_mentor"] = await post(tr.handle_set, {"name": У1, "mentor": НАСТ2, "month": M})
    _, F["set_none"] = await post(tr.handle_set, {"name": У1, "mentor": "", "district": D2, "month": M})
    _, F["set_district"] = await post(tr.handle_set, {"name": У1, "mentor": "", "district": D3, "month": M})
    _, F["set_day"] = await post(tr.handle_set, {"name": У1, "day": F["day_m3"], "month": M})
    await post(tr.handle_set, {"name": У1, "day": сдвиг(ВЧЕРА, -2), "month": M})
    await post(tr.handle_set, {"name": У1, "mentor": НАСТ, "month": M})
    _, r = await get(er.handle_day, f"day={T}"); F["exp"] = next(x for x in r["drivers"] if x["name"] == У1)
    заказ = {"order_id": "1", "status": "delivered", "total": 700, "tip": 0, "payment_method": "cash",
             "office_id": D1, "driver": НАСТ, "day": T, "items": []}
    F["cash_rows"] = свои((await cash_driver.rows(T, [заказ])).get(D1) or [])
    _, F["cash_tr"] = await get(own.handle_cash_driver, f"day={T}&name={quote(У1)}")
    _, F["cash_drv"] = await get(own.handle_cash_driver, f"day={T}&name={quote(НАСТ)}")
    st4, F["taken"] = await post(tr.handle_add, {"name": НАСТ, "district": D2})
    _, F["add_new"] = await post(tr.handle_add, {"name": НОВ, "mentor": НАСТ, "month": M})
    await post(fr.handle_pay_archive, {"name": ВОД3, "day": T, "month": M})
    st5, F["archive"] = await post(fr.handle_pay_archive, {"name": У2, "day": T, "month": M})
    F["archive"]["archive"] = свои(F["archive"].get("archive") or [])
    _, r = await get(tr.handle_card, "name=" + quote(У2)); F["card_gone"] = r["trainee"]
    st6, F["promote"] = await post(tr.handle_promote, {"name": У1, "district": D1, "car": своб, "month": M})
    st7, F["not_trainee"] = await post(tr.handle_promote, {"name": У1, "district": D1})
    st8, F["code"] = await post(own.handle_drivers_code, {"name": У1, "force": False})
    eq("ученики заведены, отказы и повышение — с теми кодами, на которые рассчитана страница",
       (st1, st2, st3, st4, st5, st6, st7, st8), (200, 200, 404, 409, 200, 200, 409, 200))
    eq("страница ученика: два дня по 40, наставник и район",
       (F["card"]["total"], F["card"]["n_on"], F["card"]["mentor"], F["card"]["district_code"],
        [(d["day"], d["on"], d["amount"]) for d in F["card"]["days"]]), (80, 2, НАСТ, К1, [(T, True, 40), (ВЧЕРА, True, 40)]))
    eq("отказы названы кодами", (F["no_day"].get("error"), F["taken"].get("error"), F["not_trainee"].get("error")),
       ("no_day", "name_taken", "not_trainee"))
    eq("в ответе повышения — район, машина, ссылка, книга и штат",
       (F["promote"]["name"], F["promote"]["district_code"], F["promote"]["car"], F["promote"]["link"].startswith("https://t.me/test_driver_bot?start=drv_"),
        bool(F["promote"].get("book")), У1 in [x["name"] for x in F["promote"]["staff"]["drivers"]]), (У1, К1, своб, True, True, True))
    return F


def _fn(src, head):
    """Функция целиком: от заголовка до первой «}» в начале строки."""
    m = re.search(r"^" + re.escape(head) + r".*?\n\}\n", src, re.S | re.M)
    return m.group(0) if m else None


def _line(src, head):
    """Функция или объявление в одну строку."""
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


УЗЕЛ = r"""
const F = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const RealDate = Date;
let NOW = new RealDate(F.today + 'T18:00:00+04:00').getTime();
Date = class extends RealDate { constructor(...a){ if(a.length) super(...a); else super(NOW); } static now(){ return NOW; } };
const tick = () => new Promise(r => setImmediate(r));
const TOAST = [], SENT = [], ANSWERS = [], OPENED = [], DATES = [], APPLIED = [], CLIP = [], SHARED = [], FAILS = [], ASKED = [], EXP_LOADS = [], TEXT = {};
let ACC_VIEW = 'finpay', ACC_BACK = null, CREW = null, CREW_LINK = null, PYR_ARCH = null, TEN = {x: 1}, _tenAt = 5, CRV = {open: false};
let POP = null, CLOSED = 0, CREW_LOADS = 0, CREW_OPENS = 0, LEFT = 0, DIRTY = false, ASK = true, EXP_RENDERS = 0, SHELL = null, CLIP_FAIL = false, SELECTED = 0, STAFF = F.staff;
const unesc = s => String(s).replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
const strip = h => String(h == null ? '' : h).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
function run(el, code, event){ return (function(){ return eval(code); }).call(el); }
function elem(tag, attrs, text){
  const el = {tag, id: attrs.id || '', attrs, text, textContent: text, value: attrs.value !== undefined ? unesc(attrs.value) : '', disabled: 'disabled' in attrs,
    dataset: {}, _cls: new Set(String(attrs.class || '').split(/\s+/).filter(Boolean))};
  Object.keys(attrs).forEach(k => { if(k.startsWith('data-')) el.dataset[k.slice(5)] = unesc(attrs[k]); });
  el.setAttribute = (k, v) => { el.attrs[k] = String(v); }; el.removeAttribute = k => { delete el.attrs[k]; };
  el.getAttribute = k => k in el.attrs ? el.attrs[k] : null; el.getBoundingClientRect = () => ({top: 0});
  return el;
}
function parse(html){
  const out = [], re = /<([a-z0-9]+)\b([^>]*)>/g; let m;
  while((m = re.exec(html))){
    const attrs = {}; m[2].replace(/([\w-]+)(?:="([^"]*)")?/g, (_, k, v) => { attrs[k] = v === undefined ? '' : v; return ''; });
    let text = '';
    if(m[1] === 'button' || attrs.id){ const rest = html.slice(re.lastIndex), end = rest.indexOf('</' + m[1] + '>'); text = strip(end < 0 ? '' : rest.slice(0, end)); }
    out.push(elem(m[1], attrs, text));
  }
  return out;
}
function q(els, sel){
  const m = /^\.([\w-]+)(?:\[([\w-]+)\])?$/.exec(sel.trim().split(/\s+/).pop()); if(!m) return [];
  return els.filter(e => e._cls.has(m[1]) && (!m[2] || m[2] in e.attrs));
}
// лента оболочки «Зарплат» — куда страница ученика кладёт разметку
const MAIN = {scrollTop: 0, _html: '', _els: [], set innerHTML(h){ this._html = h; this._els = parse(h); }, get innerHTML(){ return this._html; },
  querySelectorAll(sel){ return q(this._els, sel); }, getBoundingClientRect(){ return {top: 0}; }};
const ACCMID = {scrollTop: 0, innerHTML: ''};
const document = {body: {}, getElementById(id){ return id === 'ambar-payroll' ? (SHELL ? {} : null) : id === 'accMid' ? ACCMID : MAIN._els.find(e => e.id === id) || null; },
  querySelectorAll(sel){ return q(MAIN._els, sel); }, createRange(){ return {selectNodeContents(){}}; }};
const window = {getSelection(){ return {removeAllRanges(){}, addRange(){ SELECTED++; }}; }};
const navigator = {clipboard: {writeText: async v => { if(CLIP_FAIL) throw new Error('нет'); CLIP.push(v); }}};
const page = () => MAIN._html;
const buttons = () => MAIN._els.filter(e => e.tag === 'button');
const B = t => buttons().find(b => b.text.includes(t));
const P = t => POP && POP.els.find(b => b.tag === 'button' && b.text.includes(t));
const click = el => { if(!el) return 'нет кнопки'; if(el.disabled) return 'заперта'; return run(el, unesc(el.attrs.onclick || '')); };
const fact = id => { const m = new RegExp('<(button|div)[^>]*id="' + id + '"[^>]*>([\\s\\S]*?)</\\1>').exec(page());
  return m ? [m[1], strip(m[2]), (/onclick="([^"]*)"/.exec(m[0].slice(0, m[0].indexOf('>'))) || [])[1] || ''] : null; };
const metrics = () => [...page().matchAll(/<dt>([^<]*)<\/dt><dd[^>]*>([^<]*)<\/dd>/g)].map(m => m[1] + ' ' + m[2]);
const days = () => q(MAIN._els, '.pyt-day').map(d => [d.dataset.day, d.attrs['aria-pressed'], d._cls.has('off'), d.text]);
const test = n => !n || String(n).startsWith('Тест-');
// окружение страницы
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}};
const luc = n => '<svg data-i="' + n + '"></svg>', IC = n => '<svg data-i="' + n + '"></svg>', _SC_CHEV = '';
const _toast = t => { TOAST.push(t); }, _setText = (id, t) => { TEXT[id] = t; }, _meName = () => 'Тест-старший';
const _dayIsoFor = () => F.today, fbMonthNow = () => F.month, fmt = v => String(Math.round(v)), _hm = () => 'ЧЧ:ММ', crDrvDay = () => 'сегодня';
const FB = {month: F.month, at: {[F.month]: 7}, payPos: null, payBack: false, workPick: null};
const FB_WK_ERR = {}, CR_DRV_OPEN = new Set(), EXP = {day: F.today};
const fbApply = b => { APPLIED.push(b && b.month); };
const fbDupesHtml = () => '', fbPersonRow = p => '<button class="py-person" data-row="person" data-n="' + escS(p.name) + '">' + escS(p.name) + '</button>';
const pyrBody = () => SHELL ? MAIN : null;
const pyrOpen = (pg, title, sub) => { SHELL = {page: pg}; TEXT.accTitle = title; TEXT.accSub = sub; };
const pyrLeave = () => { LEFT++; SHELL = null; };
const pyrState = t => '<div class="py-state">' + t + '</div>';
const pyrFail = code => { FAILS.push(code); }, pyrDensitySoon = () => {}, pyrArchiveGo = () => { OPENED.push('архив'); };
const accOpen = id => { OPENED.push(id); ACC_VIEW = id; if(id === 'fintrainee') return void accFinTrainee(); SHELL = id === 'finpay' || id === 'finarchive' ? {page: id} : null; };
const crewLoad = async () => { CREW_LOADS++; CREW = STAFF; return CREW; };
const crewOpen = async () => { CREW_OPENS++; ACC_VIEW = 'crew'; };
const crewDirty = () => DIRTY;
const _crewPop = (anchor, html) => { POP = {anchor, html, els: parse(html)}; };
const closePinPop = () => { CLOSED++; POP = null; };
const openDate = k => { DATES.push(k); };
const crewLinkShare = () => { SHARED.push({...CREW_LINK}); };
const accAskBack = async t => { ASKED.push(t); return ASK; };
const loadExpenses = async d => { EXP_LOADS.push(d); }, renderExpenses = () => { EXP_RENDERS++; };
const ownerApi = {ownerFetch: async (url, o) => { o = o || {}; SENT.push([o.method || 'GET', url, o.body || o.params || null]); const a = ANSWERS.shift() || {};
  if(a.wait) await a.wait; if(a.fail){ const e = new Error('http'); e.payload = a.fail; throw e; } return a.res || {}; }};
/*КУСКИ*/
(async () => {
  const out = {}, N = F.names, [D1, D2, D3] = F.d;
  const popNames = () => POP ? POP.els.filter(e => e.tag === 'button' && test(e.dataset.n)).map(b => [b.dataset.n, /✓/.test(b.text)]) : null;
  const pick = async id => { await run(null, fact(id)[2]); };

  // ── ведомость: раздел «Ученики» ──
  const list = fbPeopleHtml(F.book);
  const groups = list.split('<section').slice(1).map(s => [(/data-group="([^"]*)"/.exec(s) || [])[1], strip((/<h2>([\s\S]*?)<\/h2>/.exec(s) || [])[1] || '')]);
  out.list = {last: groups[groups.length - 1], rows: parse(list).filter(e => e.tag === 'button' && e.dataset.action === 'open-trainee').map(e => [e.dataset.n, e.text, e.attrs.onclick, e.attrs['aria-label']]),
    plain: parse(list).filter(e => e.dataset.row === 'person' && test(e.dataset.n)).map(e => e.dataset.n).sort(),
    sal: fbSalPayCount(F.book) === F.book.pay.people.filter(p => p.role !== 'trainee').length, people: F.book.pay.people.filter(p => p.role === 'trainee').length};

  // ── страница ученика: вход из ведомости ──
  ACC_VIEW = 'finpay'; SHELL = {page: 'finpay'}; MAIN.innerHTML = list; MAIN.scrollTop = 140;
  ANSWERS.push({res: {trainee: F.card}});
  click(MAIN._els.find(e => e.tag === 'button' && e.dataset.action === 'open-trainee' && e.dataset.n === N.u1));
  out.open0 = {view: ACC_VIEW, title: TEXT.accTitle, sub: TEXT.accSub, loading: /Загрузка/.test(page()), pos: FB.payPos && [FB.payPos.name, FB.payPos.top, FB.payPos.month], back: ACC_BACK === pytBack};
  await tick(); await tick();
  out.open = {sent: SENT.slice(), sub: TEXT.accSub, metrics: metrics(), mentor: fact('pytFactMentor'), district: fact('pytFactDistrict'), from: fact('pytFactFrom'), days: days(),
    aria: q(MAIN._els, '.pyt-day').map(d => d.attrs['aria-label']), acts: buttons().filter(b => /py-(primary|secondary)/.test(b.attrs.class)).map(b => [b.text, b.attrs.onclick]), crew: CREW_LOADS};

  // ── день: выключить и вернуть ──
  const dayBtn = () => q(MAIN._els, '.pyt-day').find(d => d.dataset.day === F.yesterday);
  SENT.length = 0; TOAST.length = 0; MAIN.scrollTop = 222;
  let release; ANSWERS.push({wait: new Promise(r => { release = r; }), res: F.meal_off});
  const b1 = dayBtn(), p1 = click(b1), p2 = click(b1); await tick();
  out.mealBusy = {sent: SENT.length, attr: b1.attrs['aria-busy'], busy: PYT.busy};
  release(); await p1; await p2; await tick();
  out.mealOff = {sent: SENT[0], n: SENT.length, days: days(), metrics: metrics(), toast: TOAST.slice(), at: FB.at[F.month], top: MAIN.scrollTop, busy: PYT.busy};
  TOAST.length = 0; SENT.length = 0; ANSWERS.push({res: F.meal_on});
  await click(dayBtn());
  out.mealOn = {sent: SENT[0], days: days(), metrics: metrics(), toast: TOAST.slice()};
  TOAST.length = 0; SENT.length = 0; ANSWERS.push({fail: F.no_day}); const before = page(), bf = dayBtn();
  await click(bf);
  out.mealFail = {toast: TOAST.slice(), same: page() === before, attr: 'aria-busy' in bf.attrs, busy: PYT.busy};

  // ── наставник и район ──
  SENT.length = 0; TOAST.length = 0; let loads = CREW_LOADS;
  await pick('pytFactMentor');
  out.mentorPop = {anchor: POP && POP.anchor, head: POP && strip(POP.html.split('<button')[0]), items: popNames(), last: POP && POP.els.filter(e => e.tag === 'button').pop().text};
  ANSWERS.push({res: F.set_mentor});
  click(P(N.nast2)); await tick(); await tick();
  out.mentorSet = {sent: SENT[0], mentor: fact('pytFactMentor'), district: fact('pytFactDistrict'), today: days()[0], toast: TOAST.slice(), pop: POP, loads: CREW_LOADS - loads, applied: APPLIED.slice(-1)[0]};
  SENT.length = 0; await pick('pytFactMentor'); click(P(N.nast2)); await tick();
  out.mentorSame = {sent: SENT.length, pop: POP};
  TOAST.length = 0; await pick('pytFactMentor'); ANSWERS.push({res: F.set_none});
  click(P('Без наставника')); await tick(); await tick();
  out.mentorNone = {sent: SENT[0], mentor: fact('pytFactMentor'), district: fact('pytFactDistrict'), toast: TOAST.slice()};
  SENT.length = 0; TOAST.length = 0; await pick('pytFactDistrict');
  out.districtPop = {anchor: POP && POP.anchor, ids: POP && POP.els.filter(e => e.tag === 'button').map(b => b.dataset.d), all: STAFF.districts.map(d => d.id),
    cur: POP && POP.els.filter(e => e.tag === 'button' && /✓/.test(b_text(e))).map(b => b.dataset.d)};
  ANSWERS.push({res: F.set_district});
  click(POP.els.find(e => e.tag === 'button' && e.dataset.d === D3)); await tick(); await tick();
  out.districtSet = {sent: SENT[0], district: fact('pytFactDistrict'), toast: TOAST.slice()};

  // ── день приезда ──
  SENT.length = 0; TOAST.length = 0; DATES.length = 0;
  run(null, fact('pytFactFrom')[2]);
  out.fromPick = {pick: FB.workPick, dates: DATES.slice()};
  ANSWERS.push({res: F.set_day});
  await pytPicked('trFrom', F.day_m3); await tick();
  out.fromSet = {sent: SENT[0], from: fact('pytFactFrom'), toast: TOAST.slice()};

  // ── сделать водителем ──
  PYT.card = F.card; pytPaint();
  SENT.length = 0; TOAST.length = 0; loads = CREW_LOADS;
  click(B('Сделать водителем')); await tick();
  const opts = () => q(MAIN._els, '.pyt-opt').map(o => [o.dataset.d, o.text, o.attrs['aria-pressed']]);
  const cars = () => q(MAIN._els, '.pyt-pick').map(c => [c.dataset.car, c.text, c.attrs['aria-pressed']]);
  const dhead = () => (/<h2>Район<\/h2><span>([^<]*)<\/span>/.exec(page()) || [])[1];
  const pro = () => document.getElementById('pytProBtn');
  out.proOpen = {sub: PYT.sub, shell: TEXT.accSub, view: ACC_VIEW, loads: CREW_LOADS - loads, sent: SENT.length, opts: opts(), head: dhead(), cars: cars(),
    free: (/<h2>Машина<\/h2><span>([^<]*)<\/span>/.exec(page()) || [])[1], btn: pro() && [pro().text, pro().disabled]};
  click(q(MAIN._els, '.pyt-opt').find(o => o.dataset.d === D2)); click(q(MAIN._els, '.pyt-pick').find(c => c.dataset.car === F.car_free));
  out.proPick = {pro: {...PYT.pro}, pressed: opts().filter(o => o[2] === 'true').map(o => o[0]), head: dhead(), car: cars().filter(c => c[2] === 'true').map(c => c[0])};
  let o0 = OPENED.length; ANSWERS.push({res: {trainee: F.card}}); ACC_BACK(); await tick(); await tick();
  out.proBack = {sub: PYT.sub, view: ACC_VIEW, opened: OPENED.slice(o0), card: /data-pyt="card"/.test(page()), shell: TEXT.accSub};
  click(B('Сделать водителем')); await tick();
  click(q(MAIN._els, '.pyt-pick').find(c => c.dataset.car === F.car_free));
  SENT.length = 0; let rel2; ANSWERS.push({wait: new Promise(r => { rel2 = r; }), res: F.promote});
  const pb = pro(), s1 = click(pb), s2 = pytPromoteSend(); await tick();
  out.proBusy = {sent: SENT.length, btn: [pb.textContent, pb.disabled], busy: PYT.busy};
  rel2(); await s1; await s2; await tick();
  out.proDone = {sent: SENT[0], n: SENT.length, sub: PYT.sub, shell: TEXT.accSub, text: strip(page()), link: (document.getElementById('pytLinkUrl') || {}).text, buttons: buttons().map(b => b.text),
    crew: CREW === F.promote.staff, applied: APPLIED.slice(-1)[0], ten: TEN, tenAt: _tenAt, card: PYT.card, role: (/role="([^"]*)"/.exec(page()) || [])[1], busy: PYT.busy};
  TOAST.length = 0; await click(B('Скопировать')); out.copy = {clip: CLIP.slice(), toast: TOAST.slice()};
  CLIP_FAIL = true; TOAST.length = 0; await click(B('Скопировать')); CLIP_FAIL = false; out.copyFail = {toast: TOAST.slice(), selected: SELECTED};
  click(B('Отправить в Telegram')); out.share = SHARED.slice();
  o0 = OPENED.length; click(B('Готово')); out.doneOk = {opened: OPENED.slice(o0), payBack: FB.payBack, sub: PYT.sub, res: PYT.res};
  // отказ сервера: кнопка возвращается, форма на месте
  PYT.name = N.u1; PYT.card = F.card; PYT.from = 'finpay'; PYT.sub = null; ANSWERS.push({res: {trainee: F.card}}); accOpen('fintrainee'); await tick(); await tick();
  click(B('Сделать водителем')); await tick(); TOAST.length = 0; SENT.length = 0;
  ANSWERS.push({fail: F.not_trainee}); const pb2 = pro(); await click(pb2);
  out.proFail = {toast: TOAST.slice(), btn: [pb2.textContent, pb2.disabled], sub: PYT.sub, busy: PYT.busy, form: /data-pyt="promote"/.test(page())};
  // ссылка при повышении не выдалась — «Выдать ссылку»
  PYT.res = {...F.promote, link: '', code: '', until: ''}; PYT.sub = 'done'; PYT.card = null; accOpen('fintrainee'); await tick();
  out.noLink = {text: /Ссылка не выдана/.test(page()), buttons: buttons().map(b => b.text), shell: TEXT.accSub};
  SENT.length = 0; ANSWERS.push({res: F.code}); await click(B('Выдать ссылку'));
  out.issued = {sent: SENT[0], link: (document.getElementById('pytLinkUrl') || {}).text, buttons: buttons().map(b => b.text)};

  // ── новый ученик ──
  ACC_VIEW = 'finpay'; SHELL = {page: 'finpay'}; MAIN.innerHTML = list; MAIN.scrollTop = 60; SENT.length = 0; TOAST.length = 0; FB.payBack = false; CREW = null; loads = CREW_LOADS;
  pytNewGo(); await tick();
  const inp = () => document.getElementById('pytName'), add = () => document.getElementById('pytAddBtn');
  const typ = v => { const i = inp(); i.value = v; run(i, i.attrs.oninput); };
  out.newOpen = {title: TEXT.accTitle, sub: PYT.sub, view: ACC_VIEW, input: inp() && [inp().attrs.class, inp().attrs.maxlength, inp().attrs.enterkeyhint, inp().value], btn: add() && [add().text, add().disabled],
    mentor: fact('pytFactMentor'), district: fact('pytFactDistrict'), from: fact('pytFactFrom'), pos: FB.payPos && [FB.payPos.name, FB.payPos.top], loads: CREW_LOADS - loads, back: ACC_BACK === pytBack};
  typ('  ' + N.new1 + ' ');
  out.newTyped = [add().disabled, PYT.draft.name];
  await pick('pytFactMentor');
  out.newMentorPop = popNames();
  click(P(N.nast));
  out.newMentor = {draft: {...PYT.draft}, value: inp().value, locked: add().disabled, mentor: fact('pytFactMentor'), district: fact('pytFactDistrict'), sent: SENT.length};
  DATES.length = 0; run(null, fact('pytFactFrom')[2]);
  out.newFromPick = {pick: FB.workPick, dates: DATES.slice()};
  pytPicked('trNew', F.day_m3);
  out.newFrom = {from: fact('pytFactFrom'), value: inp().value};
  let rel3; ANSWERS.push({wait: new Promise(r => { rel3 = r; }), res: F.add_new}); ANSWERS.push({res: {trainee: F.add_new.trainee}});
  const ab = add(), a1 = click(ab), a2 = pytAddSend(); await tick();
  out.addBusy = {sent: SENT.length, btn: [ab.textContent, ab.disabled]};
  rel3(); await a1; await a2; await tick(); await tick();
  out.addDone = {sent: SENT[0], next: SENT[1] && [SENT[1][0], SENT[1][1], SENT[1][2]], n: SENT.length, toast: TOAST.slice(), title: TEXT.accTitle, sub: PYT.sub, card: /data-pyt="card"/.test(page()), name: PYT.name, draft: PYT.draft, busy: PYT.busy};
  // занятое имя; район без наставника
  ACC_VIEW = 'finpay'; SHELL = {page: 'finpay'}; MAIN.innerHTML = list; SENT.length = 0; TOAST.length = 0;
  pytNewGo(); await tick(); typ(N.nast);
  await pick('pytFactDistrict'); click(POP.els.find(e => e.tag === 'button' && e.dataset.d === D2));
  out.newDistrict = {draft: {...PYT.draft}, value: inp().value, locked: add().disabled, district: fact('pytFactDistrict')};
  ANSWERS.push({fail: F.taken}); const ab2 = add(); await click(ab2);
  out.addFail = {sent: SENT[0], toast: TOAST.slice(), btn: [ab2.textContent, ab2.disabled], sub: PYT.sub, draft: {...PYT.draft}, busy: PYT.busy};
  o0 = OPENED.length; ACC_BACK(); out.newBack = {opened: OPENED.slice(o0), payBack: FB.payBack, draft: PYT.draft};

  // ── в архив уехавших ──
  PYT.name = N.u2; PYT.card = F.card2; PYT.from = 'finpay'; PYT.sub = null; ANSWERS.push({res: {trainee: F.card2}}); accOpen('fintrainee'); await tick(); await tick();
  out.card2 = {mentor: fact('pytFactMentor'), district: fact('pytFactDistrict')};
  DATES.length = 0; click(B('В архив уехавших'));
  out.archAsk = {pick: FB.workPick, dates: DATES.slice()};
  SENT.length = 0; TOAST.length = 0; ANSWERS.push({res: F.archive}); o0 = OPENED.length;
  await pytPicked('trArch', F.today); await tick();
  out.archDone = {sent: SENT[0], toast: TOAST.slice(), opened: OPENED.slice(o0), card: PYT.card, arch: PYR_ARCH === F.archive.archive, applied: APPLIED.slice(-1)[0]};
  out.archRows = F.archive.archive.map(p => { const who = parse(pyrArchRow(p)).find(e => e.tag === 'button' && e._cls.has('pyr-arch-who')); return [p.name, who.dataset.action, who.attrs.onclick, who.text]; });
  // страница уехавшего ученика из архива: только смотреть, назад — в архив
  ACC_VIEW = 'finarchive'; ANSWERS.push({res: {trainee: F.card_gone}});
  run({dataset: {n: N.u2}}, "pytOpen(this.dataset.n, 'finarchive')"); await tick(); await tick();
  out.gone = {sub: TEXT.accSub, mentor: fact('pytFactMentor'), district: fact('pytFactDistrict'), from: fact('pytFactFrom'), acts: buttons().filter(b => /py-(primary|secondary)/.test(b.attrs.class)).map(b => b.text),
    link: buttons().filter(b => /py-inline-link/.test(b.attrs.class) && !b.id).map(b => [b.text, b.attrs.onclick])};
  o0 = OPENED.length; ACC_BACK(); out.goneBack = OPENED.slice(o0);

  // ── страницу перезагрузили / ученика уже нет / сеть упала ──
  PYT.name = ''; PYT.sub = null; PYT.card = null; o0 = OPENED.length; accOpen('fintrainee'); await tick();
  out.noName = {opened: OPENED.slice(o0), back: ACC_BACK};
  PYT.name = 'Тест-кто'; PYT.from = 'finpay'; TOAST.length = 0; o0 = OPENED.length; ANSWERS.push({fail: {error: 'unknown_trainee'}}); accOpen('fintrainee'); await tick(); await tick();
  out.unknown = {toast: TOAST.slice(), opened: OPENED.slice(o0)};
  PYT.name = N.u1; PYT.card = null; PYT.sub = null; ANSWERS.push({fail: {}}); accOpen('fintrainee'); await tick(); await tick();
  out.netFail = FAILS.slice();

  // ── «Кто на каком районе» ──
  const S = F.staff, dd = id => S.districts.find(d => d.id === id), tr = S.trainees.filter(t => test(t.name));
  const S1 = {...S, trainees: tr};
  out.crew = {n1: (dd(D1).drivers || []).length, count1: strip(crewTrCount(S1, dd(D1))), base1: strip(crewDrvCount(dd(D1))), same3: crewTrCount(S1, dd(D3)) === crewDrvCount(dd(D3)),
    one: (crewTrCount(S1, dd(D1)).match(/\(/g) || []).length, under: crewTrOf(S1, dd(D1), N.nast).map(t => t.name), loose1: crewTrOf(S1, dd(D1), null).map(t => t.name), loose2: crewTrOf(S1, dd(D2), null).map(t => t.name),
    chip: (h => [strip(h), (/onclick="([^"]*)"/.exec(h) || [])[1], (/data-n="([^"]*)"/.exec(h) || [])[1]])(crewTrChip(tr.find(t => t.name === N.u1))),
    card: (h => ({head: strip(h.split('<div class="crw-ln-l">')[0]), add: (parse(h).find(e => e.tag === 'button' && e._cls.has('crw-op')) || {attrs: {}}).attrs.onclick,
                  rows: parse(h).filter(e => e.tag === 'button' && e._cls.has('crw-ln')).map(b => [b.dataset.n, b.attrs.onclick, b.text])}))(crewTraineesHtml(S1)),
    empty: strip(crewTraineesHtml({trainees: []}))};
  ACC_VIEW = 'crew'; SHELL = null; DIRTY = true; TOAST.length = 0; o0 = OPENED.length; ACCMID.scrollTop = 520; PYT.crewTop = 0;
  crewTrainee(N.u1); crewTraineeAdd();
  out.crewDirty = {toast: TOAST.slice(), opened: OPENED.slice(o0), top: PYT.crewTop};
  DIRTY = false; ANSWERS.push({res: {trainee: F.card}}); crewTrainee(N.u1); await tick(); await tick();
  out.crewGo = {opened: OPENED.slice(o0), from: PYT.from, top: PYT.crewTop, view: ACC_VIEW, title: TEXT.accTitle};
  ACCMID.scrollTop = 0; const left0 = LEFT, co0 = CREW_OPENS; o0 = OPENED.length; ACC_BACK(); await tick();
  out.crewBack = {left: LEFT - left0, opens: CREW_OPENS - co0, top: ACCMID.scrollTop, view: ACC_VIEW, opened: OPENED.slice(o0)};
  ACCMID.scrollTop = 300; crewTraineeAdd(); await tick();
  out.crewAdd = {sub: PYT.sub, from: PYT.from, title: TEXT.accTitle, top: PYT.crewTop};
  PYT.sub = null; PYT.draft = null;

  // ── «Расходы смены» ──
  const row = h => { const b = parse(h).find(e => e.tag === 'button'); return {id: (/id="([^"]*)"/.exec(h) || [])[1], text: strip(h), aria: b.attrs['aria-label'], pressed: b.attrs['aria-pressed'], go: b.attrs.onclick, n: b.dataset.n, b}; };
  const eOn = row(expTrRow(F.exp)), eOff = row(expTrRow(F.exp_off));
  out.exp = {on: [eOn.id, eOn.text, eOn.aria, eOn.pressed, eOn.go, eOn.n], off: [eOff.text, eOff.aria, eOff.pressed, eOff.go]};
  SENT.length = 0; ASK = false; await run(eOn.b, eOn.go); out.expNo = {sent: SENT.length, asked: ASKED.slice(-1)[0]};
  ASK = true; FB.at[F.month] = 9; PYT.card = F.card; TOAST.length = 0; ANSWERS.push({res: {}}); await run(eOn.b, eOn.go);
  out.expYes = {sent: SENT[0], loads: EXP_LOADS.slice(), renders: EXP_RENDERS, at: FB.at[F.month], card: PYT.card};
  ANSWERS.push({fail: F.no_day}); await run(eOn.b, eOn.go); out.expFail = TOAST.slice();

  // ── «Сбор»: строки района и страница дня ──
  const sum = h => strip((/<summary>([\s\S]*?)<\/summary>/.exec(h) || [])[1] || '');
  const h1 = sdcDrivers({id: D1}, {day: F.today}, F.cash_rows, 0);
  out.sdc = {sum: sum(h1), tr: h1.split(/<div class="sc-driver(?: sc-driver-attention)?">/).slice(1).map(strip).filter(x => x.includes(N.u1)),
    go: (parse(h1).filter(e => e.tag === 'button' && e.text === N.u1)[0] || {attrs: {}}).attrs.onclick, plain: sum(sdcDrivers({id: D1}, {day: F.today}, F.cash_rows.filter(r => !r.trainee), 0))};
  CRV = {open: true, data: F.cash_tr}; crDriverRender(); const t1 = strip(ACCMID.innerHTML);
  CRV = {open: true, data: F.cash_drv}; crDriverRender(); const t2 = strip(ACCMID.innerHTML);
  const has = t => ['Сверка', 'Чаевые операторам', 'Заказы', 'Расходы', 'Остаётся у него'].filter(x => t.includes(x));
  out.day = {tr: has(t1), head: t1.includes('ученик · ' + N.nast), meal: t1.includes('Питание · ученик'), drv: has(t2), drvMeal: t2.includes('Питание · на смене')};
  return out;
  function b_text(e){ return e.text; }
})().then(r => console.log(JSON.stringify(r)), e => console.log(JSON.stringify({error: String(e && e.stack || e).slice(0, 900)})));
"""


def _путь(r, path):
    for k in path:
        if isinstance(r, dict): r = r.get(k)
        elif isinstance(r, list) and isinstance(k, int) and k < len(r): r = r[k]
        else: return None
    return r


def страница(F):
    print("── Б. страница ────────────────────────────────────────────────")
    src = open(PAGE, encoding="utf-8").read()
    блок = re.search(r"^// ── Ученики ──.*?(?=^// ── Экран человека ──)", src, re.S | re.M)
    части = {
        "escS": _line(src, "function escS(s){"),
        "MONTHS_GEN": (re.search(r"^const MONTHS_GEN = \[.*?\];\n", src, re.S | re.M) or [None])[0],
        "fbFmt": _fn(src, "function fbFmt(n){"),
        "fbWorkDay": _fn(src, "function fbWorkDay(ymd){"),
        "fbIni": _line(src, "function fbIni(name){"),
        "fbCur": _line(src, "function fbCur(b){"),
        "pluralize": _fn(src, "function pluralize(n, one, few, many){"),
        "_crewCarsOf": _line(src, "function _crewCarsOf(S){"),
        "crewCarLine": _fn(src, "function crewCarLine(c){"),
        "crewWhen": _fn(src, "function crewWhen(iso){"),
        "crewDrvCount": _fn(src, "function crewDrvCount(d){"),
        "pyrGoneDay": _fn(src, "function pyrGoneDay(res, name){"),
        "PYR_ARCH_ROLE": _line(src, "const PYR_ARCH_ROLE = {"),
        "pyrArchRow": _fn(src, "function pyrArchRow(p){"),
        "fbPeopleHtml": _fn(src, "function fbPeopleHtml(b){"),
        "fbSalPayCount": _fn(src, "function fbSalPayCount(b){"),
        "sdcMoney / sdcAed": (_line(src, "function sdcMoney(v){") or "") + (_line(src, "function sdcAed(v, cls){") or "") or None,
        "sdcDrivers": _fn(src, "function sdcDrivers(x, dd, rows, bad){"),
        "sdcDriver": _fn(src, "function sdcDriver(r, day){"),
        "crItem": _fn(src, "function crItem(e){"),
        "crDriverRender": _fn(src, "function crDriverRender(){"),
        "expTrRow": _fn(src, "function expTrRow(r){"),
        "блок «Ученики»": блок.group(0) if блок else None,
    }
    нет = [k for k, v in части.items() if not v]
    eq("нашли в owner/index.html все куски", нет, [])
    eq("страница ученика открывается общим входом раздела и перерисовывается из книги",
       ("if(id === 'fintrainee') accFinTrainee();" in src, "fintrainee: () => { if(!PYT.sub && !PYT.busy) accFinTrainee(); }" in src), (True, True))
    eq("календарь отдаёт день странице ученика",
       "if(k.field === 'trNew' || k.field === 'trFrom' || k.field === 'trArch') return pytPicked(k.field, ymd);" in src, True)
    eq("под ведомостью — «Добавить ученика»", 'data-action="add-trainee" onclick="pytNewGo()"' in src, True)
    eq("в «Зарплатах» из «РП−» учеников нет", "pay.roles || []).filter(r => r.id !== 'trainee')" in src, True)
    eq("«Кто на каком районе» снимает оболочки других разделов (после «Зарплат» карточки районов сжимались)",
       bool(re.search(r"async function crewOpen\(\)\{[^}]*?classList\.remove\('pen-ui', 'sdc', 'cfd', 'cdy', 'sfe', 'pyr'", src, re.S)), True)
    eq("в «Кто на каком районе» ученик стоит за наставником, счёт района — одной скобкой, ниже — карточка «Ученики»",
       ("crewTrOf(S, d, n).map(crewTrChip)" in src, "${crewTrCount(S, d)}" in src, "${crewTraineesHtml(S)}" in src), (True, True, True))
    eq("строка ученика в «Расходах смены» — своя", "if(r.trainee) return expTrRow(r);" in src, True)
    r = {}
    if not нет:
        with tempfile.TemporaryDirectory() as tmp:
            js, data = os.path.join(tmp, "page.js"), os.path.join(tmp, "data.json")
            open(js, "w", encoding="utf-8").write(УЗЕЛ.replace("/*КУСКИ*/", "\n".join(части.values())))
            json.dump(F, open(data, "w", encoding="utf-8"), ensure_ascii=False, default=str)
            p = subprocess.run(["node", js, data], capture_output=True, text=True, timeout=60)
        try:
            r = json.loads(p.stdout.strip().splitlines()[-1])
        except Exception:                                            # noqa: BLE001
            r = {"error": (p.stderr or p.stdout or "узел ничего не ответил")[-900:]}
    if r.get("error"):
        eq("страница исполнилась", r["error"], "")
        r = {}
    g = lambda *path: _путь(r, path)                                 # noqa: E731
    T, c = F["today"], F["card"]
    Р1, Р2, Р3 = (next(d["name"] for d in F["staff"]["districts"] if d["id"] == x) for x in (D1, D2, D3))
    тело = lambda **k: {**k, "name": У1, "month": M, "as": КТО}     # noqa: E731

    print("  · ведомость")
    eq("раздел «Ученики» — последним", g("list", "last"), ["trainee", "Ученики"])
    eq("строки учеников: наставник, район, дни, питание за месяц; нажатие — страница ученика",
       g("list", "rows"),
       [[У1, f"Те {У1} наставник {НАСТ} · {К1} · 2 дн 80 питание", "pytOpen(this.dataset.n)", f"{У1} — ученик"],
        [У2, f"Те {У2} {К2} · 2 дн 80 питание", "pytOpen(this.dataset.n)", f"{У2} — ученик"]])
    eq("обычной строкой с окладом ученик не стоит", g("list", "plain"), sorted([НАСТ, НАСТ2, ВОД3]))
    eq("в счёте «Зарплат» из «РП−» учеников нет (их двое)", (g("list", "sal"), g("list", "people")), (True, 2))

    print("  · страница ученика")
    eq("вход: своя страница, имя в шапке, идёт загрузка, место в списке запомнено, стрелка своя",
       g("open0"), {"view": "fintrainee", "title": У1, "sub": "", "loading": True, "pos": [У1, 140, M], "back": True})
    eq("страницу читают одной ручкой", g("open", "sent"), [["GET", "/api/owner/trainee", {"name": У1}]])
    eq("под именем — который день он ученик", g("open", "sub"), f"ученик · день {c['day_n']}")
    eq("сводка питания", g("open", "metrics"), ["В день 40", "Дней 2", "Всего 80"])
    eq("наставник — кнопкой; район при наставнике не выбирают; приезд — кнопкой",
       (g("open", "mentor"), g("open", "district"), g("open", "from")),
       (["button", f"Наставник {НАСТ}", "pytMentorPick()"], ["div", f"Район {К1} · {Р1}", ""], ["button", "Приехал 8 декабря", "pytFromPick()"]))
    eq("дни с питанием: сегодня и вчера, оба идут",
       g("open", "days"), [[T, "true", False, f"Сегодня {К1} · {НАСТ} 40"], [ВЧЕРА, "true", False, f"10 декабря {К1} · {НАСТ} 40"]])
    eq("дни названы и для чтения с экрана", g("open", "aria"), ["Сегодня — питание идёт", "10 декабря — питание идёт"])
    eq("внизу две кнопки", g("open", "acts"), [["В архив уехавших", "pytArchiveAsk()"], ["Сделать водителем", "pytPromoteGo()"]])
    eq("водители и машины дочитаны один раз", g("open", "crew"), 1)

    print("  · выключить день и вернуть")
    eq("два нажатия подряд — один запрос, строка занята", g("mealBusy"), {"sent": 1, "attr": "true", "busy": True})
    eq("ушло: кто, за какой день, выключить", (g("mealOff", "sent"), g("mealOff", "n")),
       (["POST", "/api/owner/trainee/meal", {"name": У1, "day": ВЧЕРА, "on": False, "as": КТО}], 1))
    eq("вчера выключено, сегодня идёт", g("mealOff", "days"),
       [[T, "true", False, f"Сегодня {К1} · {НАСТ} 40"], [ВЧЕРА, "false", True, f"10 декабря {К1} · {НАСТ} 0"]])
    eq("сводка пересчитана", g("mealOff", "metrics"), ["В день 40", "Дней 1", "Всего 40"])
    eq("сказано, что сделано; книга месяца перечитается; лента стоит, где стояла; замок снят",
       (g("mealOff", "toast"), g("mealOff", "at"), g("mealOff", "top"), g("mealOff", "busy")),
       (["10 декабря — питание выключено"], 0, 222, False))
    eq("второе нажатие возвращает", (g("mealOn", "sent"), g("mealOn", "days", 1), g("mealOn", "metrics"), g("mealOn", "toast")),
       (["POST", "/api/owner/trainee/meal", {"name": У1, "day": ВЧЕРА, "on": True, "as": КТО}],
        [ВЧЕРА, "true", False, f"10 декабря {К1} · {НАСТ} 40"], ["В день 40", "Дней 2", "Всего 80"], ["10 декабря — питание возвращено"]))
    eq("отказ сервера: сказано словами, страница прежняя, строка свободна",
       g("mealFail"), {"toast": ["За этот день записи нет"], "same": True, "attr": False, "busy": False})

    print("  · наставник и район")
    eq("окно выбора у строки «Наставник»: водители, нынешний отмечен, последним — «Без наставника»",
       (g("mentorPop", "anchor"), g("mentorPop", "head"), g("mentorPop", "items"), g("mentorPop", "last")),
       ("#pytFactMentor", "Наставник", [[НАСТ, True], [НАСТ2, False], [ВОД3, False], ["", False]], "Без наставника"))
    eq("сменили наставника: ушло имя", g("mentorSet", "sent"), ["POST", "/api/owner/trainee/set", тело(mentor=НАСТ2)])
    eq("на странице новый наставник и его район, сегодняшний день — за ним",
       (g("mentorSet", "mentor"), g("mentorSet", "district"), g("mentorSet", "today")),
       (["button", f"Наставник {НАСТ2}", "pytMentorPick()"], ["div", f"Район {К2} · {Р2}", ""], [T, "true", False, f"Сегодня {К2} · {НАСТ2} 40"]))
    eq("сказано, что стало; окно закрыто; команда и книга перечитаны",
       (g("mentorSet", "toast"), g("mentorSet", "pop"), g("mentorSet", "loads"), g("mentorSet", "applied")),
       ([f"{У1} — наставник {НАСТ2}"], None, 1, M))
    eq("тот же наставник — в сеть не ходим", g("mentorSame"), {"sent": 0, "pop": None})
    eq("без наставника: район остаётся прежним", g("mentorNone", "sent"), ["POST", "/api/owner/trainee/set", тело(mentor="", district=D2)])
    eq("…и район теперь выбирают", (g("mentorNone", "mentor"), g("mentorNone", "district"), g("mentorNone", "toast")),
       (["button", "Наставник нет", "pytMentorPick()"], ["button", f"Район {К2} · {Р2}", "pytDistrictPick()"], [f"{У1} — без наставника"]))
    eq("окно районов: все районы, нынешний отмечен",
       (g("districtPop", "anchor"), g("districtPop", "ids") == g("districtPop", "all"), g("districtPop", "cur")), ("#pytFactDistrict", True, [D2]))
    eq("район руками", (g("districtSet", "sent"), g("districtSet", "district"), g("districtSet", "toast")),
       (["POST", "/api/owner/trainee/set", тело(mentor="", district=D3)], ["button", f"Район {К3} · {Р3}", "pytDistrictPick()"], [f"{У1} — район {К3}"]))
    eq("день приезда — общим календарём", (g("fromPick", "pick"), g("fromPick", "dates")),
       ({"field": "trFrom", "i": -1, "has": False, "day": сдвиг(ВЧЕРА, -2), "lbl": f"{У1} — приехал"}, ["fbWork"]))
    eq("выбрали день — ушёл, на странице новый", (g("fromSet", "sent"), g("fromSet", "from"), g("fromSet", "toast")),
       (["POST", "/api/owner/trainee/set", тело(day=F["day_m3"])], ["button", "Приехал 7 декабря", "pytFromPick()"], [f"{У1} — приехал 7 декабря"]))

    print("  · сделать водителем")
    машина = "Тест-машина T 00001 · белая"
    eq("форма на месте страницы: в шапке «в водители», команда перечитана, в сеть за учеником не ходим",
       (g("proOpen", "sub"), g("proOpen", "shell"), g("proOpen", "view"), g("proOpen", "loads"), g("proOpen", "sent")),
       ("promote", "в водители", "fintrainee", 1, 0))
    eq("районы плитками с кодом, выбран нынешний, название выбранного — в шапке",
       (g("proOpen", "opts") == [[d["id"], d["code"], "true" if d["id"] == D1 else "false"] for d in F["staff"]["districts"]], g("proOpen", "head")), (True, Р1))
    eq("машины — только свободные, по умолчанию «Без машины»", (g("proOpen", "cars"), g("proOpen", "free")),
       ([[F["car_free"], машина, "false"], ["", "Без машины", "true"]], "свободных 1"))
    eq("кнопка активна", g("proOpen", "btn"), ["Сделать водителем", False])
    eq("выбрали другой район и машину", g("proPick"),
       {"pro": {"district": D2, "car": F["car_free"]}, "pressed": [D2], "head": Р2, "car": [F["car_free"]]})
    eq("стрелка с формы — на страницу ученика, не в список",
       g("proBack"), {"sub": None, "view": "fintrainee", "opened": ["fintrainee"], "card": True, "shell": f"ученик · день {c['day_n']}"})
    eq("два нажатия подряд — один запрос, кнопка «Сохраняю…»", g("proBusy"), {"sent": 1, "btn": ["Сохраняю…", True], "busy": True})
    eq("ушло: кто, район, машина", (g("proDone", "sent"), g("proDone", "n")),
       (["POST", "/api/owner/trainee/promote", {"name": У1, "district": D1, "car": F["car_free"], "month": M, "as": КТО}], 1))
    eq("итог на месте формы: кто, район, машина, с какого дня",
       (g("proDone", "sub"), g("proDone", "shell"), g("proDone", "role"),
        (g("proDone", "text") or "").startswith(f"{У1} — водитель Район {К1} · {Р1} Машина Тест-машина · белая · T 00001 Водитель с 11 декабря Ссылка для входа")),
       ("done", "водитель", "status", True))
    eq("ссылка для входа — на странице, под ней две кнопки и «Готово»",
       (g("proDone", "link"), g("proDone", "buttons")), (F["promote"]["link"], ["Скопировать", "Отправить в Telegram", "Готово"]))
    eq("команда и книга — из ответа, лист премий перечитается, страница ученика забыта, замок снят",
       (g("proDone", "crew"), g("proDone", "applied"), g("proDone", "ten"), g("proDone", "tenAt"), g("proDone", "card"), g("proDone", "busy")),
       (True, M, None, 0, None, False))
    eq("«Скопировать» кладёт ссылку в буфер", g("copy"), {"clip": [F["promote"]["link"]], "toast": ["Скопировано"]})
    eq("буфер недоступен — ссылка выделена", g("copyFail"), {"toast": ["Выделено — скопируйте"], "selected": 1})
    eq("«Отправить в Telegram» — тем же окном, что ссылка водителя",
       g("share"), [{"name": У1, "link": F["promote"]["link"], "code": F["promote"]["code"], "until": F["promote"]["until"]}])
    eq("«Готово» — в ведомость, на прежнее место", g("doneOk"), {"opened": ["finpay"], "payBack": True, "sub": None, "res": None})
    eq("отказ сервера: сказано словами, кнопка вернулась, форма на месте",
       g("proFail"), {"toast": ["Он уже не ученик"], "btn": ["Сделать водителем", False], "sub": "promote", "busy": False, "form": True})
    eq("ссылка не выдалась — так и сказано, кнопка «Выдать ссылку»",
       g("noLink"), {"text": True, "buttons": ["Выдать ссылку", "Готово"], "shell": "водитель"})
    eq("«Выдать ссылку» — прежней ручкой водителей, ссылка встаёт на место",
       (g("issued", "sent"), g("issued", "link"), g("issued", "buttons")),
       (["POST", "/api/owner/drivers/code", {"name": У1, "force": False, "as": КТО}], F["code"]["link"], ["Скопировать", "Отправить в Telegram", "Готово"]))

    print("  · новый ученик")
    eq("форма: имя, наставник, район, приезд; кнопка заперта",
       g("newOpen"),
       {"title": "Новый ученик", "sub": "new", "view": "fintrainee", "input": ["py-field", "40", "done", ""], "btn": ["Добавить ученика", True],
        "mentor": ["button", "Наставник нет", "pytMentorPick()"], "district": ["button", "Район не выбран", "pytDistrictPick()"],
        "from": ["button", "Приехал сегодня", "pytFromPick()"], "pos": ["", 60], "loads": 1, "back": True})
    eq("одного имени мало: нужен наставник или район", g("newTyped"), [True, f"  {НОВ} "])
    eq("наставника выбирают из водителей", g("newMentorPop"), [[НАСТ, False], [НАСТ2, False], [ВОД3, False], ["", True]])
    eq("выбрали наставника: район — его, имя в поле осталось, кнопка открыта, в сеть не ходили",
       g("newMentor"),
       {"draft": {"name": f"  {НОВ} ", "mentor": НАСТ, "district": D1, "day": ""}, "value": f"  {НОВ} ", "locked": False,
        "mentor": ["button", f"Наставник {НАСТ}", "pytMentorPick()"], "district": ["div", f"Район {К1} · {Р1}", ""], "sent": 0})
    eq("день приезда — тем же календарём", (g("newFromPick", "pick", "field"), g("newFromPick", "pick", "lbl"), g("newFromPick", "dates")),
       ("trNew", f"{НОВ} — приехал", ["fbWork"]))
    eq("выбранный день стоит в строке, имя на месте", g("newFrom"), {"from": ["button", "Приехал 7 декабря", "pytFromPick()"], "value": f"  {НОВ} "})
    eq("два нажатия подряд — один запрос, кнопка «Добавляю…»", g("addBusy"), {"sent": 1, "btn": ["Добавляю…", True]})
    eq("ушло: имя без пробелов по краям, день, наставник; район — по наставнику",
       g("addDone", "sent"), ["POST", "/api/owner/trainee/add", {"name": НОВ, "day": F["day_m3"], "mentor": НАСТ, "district": "", "month": M, "as": КТО}])
    eq("после записи — страница нового ученика, сказано, что он ученик",
       (g("addDone", "toast"), g("addDone", "title"), g("addDone", "sub"), g("addDone", "card"), g("addDone", "name"), g("addDone", "draft"), g("addDone", "busy")),
       ([f"{НОВ} — ученик"], НОВ, None, True, НОВ, None, False))
    eq("следом страница перечитана — и больше запросов нет", (g("addDone", "next"), g("addDone", "n")), (["GET", "/api/owner/trainee", {"name": НОВ}], 2))
    eq("без наставника: район из списка, кнопка открыта",
       g("newDistrict"), {"draft": {"name": НАСТ, "mentor": "", "district": D2, "day": ""}, "value": НАСТ, "locked": False,
                          "district": ["button", f"Район {К2} · {Р2}", "pytDistrictPick()"]})
    eq("занятое имя: ушло с районом, отказ сказан словами, форма и набранное на месте",
       g("addFail"),
       {"sent": ["POST", "/api/owner/trainee/add", {"name": НАСТ, "day": "", "mentor": "", "district": D2, "month": M, "as": КТО}],
        "toast": ["Такое имя уже есть в команде"], "btn": ["Добавить ученика", False], "sub": "new",
        "draft": {"name": НАСТ, "mentor": "", "district": D2, "day": ""}, "busy": False})
    eq("стрелка с формы — в ведомость, на прежнее место", g("newBack"), {"opened": ["finpay"], "payBack": True, "draft": None})

    print("  · архив уехавших")
    eq("ученик без наставника: район — кнопкой", g("card2"),
       {"mentor": ["button", "Наставник нет", "pytMentorPick()"], "district": ["button", f"Район {К2} · {Р2}", "pytDistrictPick()"]})
    eq("«В архив уехавших» спрашивает день отъезда", (g("archAsk", "pick"), g("archAsk", "dates")),
       ({"field": "trArch", "i": -1, "has": False, "day": T, "lbl": f"{У2} — день отъезда, в архив"}, ["fbWork"]))
    eq("день выбран — прежняя ручка «Зарплат»", g("archDone", "sent"),
       ["POST", "/api/owner/finance/book/pay/archive", {"name": У2, "day": T, "month": M, "as": КТО}])
    eq("сказано, что он в архиве; назад — в ведомость; список архива и книга — из ответа",
       (g("archDone", "toast"), g("archDone", "opened"), g("archDone", "card"), g("archDone", "arch"), g("archDone", "applied")),
       ([f"{У2} — в архиве"], ["finpay"], None, True, M))
    eq("в «Архиве уехавших»: ученик — с районом, без «с выплатой / без», нажатие ведёт на его страницу; водитель — как был",
       sorted(g("archRows") or []),
       sorted([[ВОД3, "pay", "pyrArchPayAsk(this.dataset.n)", f"ТЕ {ВОД3} водитель · {К3} · уехал 11 декабря"],
               [У2, "trainee", "pytOpen(this.dataset.n, 'finarchive')", f"ТЕ {У2} ученик · {К2} · уехал 11 декабря"]]))
    eq("страница уехавшего: только смотреть, ниже — дверь в архив",
       g("gone"), {"sub": "в архиве уехавших · уехал 11 декабря", "mentor": ["div", "Наставник нет", ""], "district": ["div", f"Район {К2} · {Р2}", ""],
                   "from": ["div", "Приехал 10 декабря", ""], "acts": [], "link": [["Архив уехавших", "pyrArchiveGo()"]]})
    eq("стрелка с неё — в архив", g("goneBack"), ["finarchive"])

    print("  · сбои")
    eq("страницу перезагрузили — имени нет, уходим в ведомость", g("noName"), {"opened": ["fintrainee", "finpay"], "back": None})
    eq("ученика уже нет — сказано, назад", g("unknown"), {"toast": ["Ученика нет в списке"], "opened": ["fintrainee", "finpay"]})
    eq("сеть упала — экран «Не удалось загрузить» с повтором", g("netFail"), ["accFinTrainee()"])

    print("  · «Кто на каком районе»")
    n1 = g("crew", "n1") or 0
    слово = "водитель" if n1 % 10 == 1 and n1 % 100 != 11 else "водителя" if 2 <= n1 % 10 <= 4 and not 12 <= n1 % 100 <= 14 else "водителей"
    eq("счёт района — одной скобкой, ученик после водителей; без учеников — прежняя подпись",
       (g("crew", "count1"), g("crew", "one"), g("crew", "same3")), (f"({n1} {слово} · 1 ученик)", 1, True))
    eq("ученик стоит за наставником; без наставника — в конце района",
       (g("crew", "under"), g("crew", "loose1"), g("crew", "loose2")), ([У1], [], [У2]))
    eq("фишка ученика", g("crew", "chip"), [f"{У1} ученик · {НАСТ}", "crewTrainee(this.dataset.n)", У1])
    eq("карточка «Ученики»: все сразу и «Добавить»",
       g("crew", "card"), {"head": "Ученики Добавить", "add": "crewTraineeAdd()",
                           "rows": [[У1, "crewTrainee(this.dataset.n)", f"{У1} {К1} наставник {НАСТ}"], [У2, "crewTrainee(this.dataset.n)", f"{У2} {К2} без наставника"]]})
    eq("учеников нет — так и написано", g("crew", "empty"), "Ученики Добавить учеников нет")
    eq("с несохранённой перестановкой со страницы не уходим",
       g("crewDirty"), {"toast": ["Сначала сохраните перестановку", "Сначала сохраните перестановку"], "opened": [], "top": 0})
    eq("нажатие на ученика — его страница, место ленты запомнено",
       g("crewGo"), {"opened": ["fintrainee"], "from": "crew", "top": 520, "view": "fintrainee", "title": У1})
    eq("стрелка — обратно в «Кто на каком районе», на то же место", g("crewBack"), {"left": 1, "opens": 1, "top": 520, "view": "crew", "opened": []})
    eq("«Добавить» — форма нового ученика, назад вернёт сюда же", g("crewAdd"), {"sub": "new", "from": "crew", "title": "Новый ученик", "top": 300})

    print("  · «Расходы смены»")
    eq("строка ученика: наставник, питание, один квадрат — выключить",
       g("exp", "on"), [f"exp-tr-{У1}", f"{У1} ученик · {НАСТ} · питание 40 40 AED", "Выключить питание за день", "false", "expTrMeal(this.dataset.n, false)", У1])
    eq("выключенный день: квадрат возвращает",
       g("exp", "off"), [f"{У1} ученик · {НАСТ} · питание выключено — AED", "Вернуть питание за день", "true", "expTrMeal(this.dataset.n, true)"])
    eq("на вопрос о прошедшем дне ответили «нет» — ничего не ушло", g("expNo"), {"sent": 0, "asked": f"Питание «{У1}»"})
    eq("квадрат шлёт тот же запрос, что страница ученика; день перечитан, книга месяца устарела, страница ученика — заново",
       g("expYes"), {"sent": ["POST", "/api/owner/trainee/meal", {"name": У1, "day": T, "on": False, "as": КТО}], "loads": [T], "renders": 1, "at": 0, "card": None})
    eq("отказ сервера сказан словами", g("expFail"), ["За этот день записи нет"])

    print("  · «Сбор»")
    eq("в районе: водители и ученики считаются порознь", (g("sdc", "sum"), g("sdc", "plain")), ("Водители 1 · ученики 1 Не сверяли", "Водители 1 Не сверяли"))
    eq("строка ученика: наставник и питание минусом; нажатие — страница его дня",
       (g("sdc", "tr"), g("sdc", "go")), ([f"{У1} Ученик · {НАСТ} Питание −40 AED"], f"crDriver('{У1}', '{T}')"))
    eq("страница дня ученика: расход и что остаётся у него — без сверки, чая и заказов",
       g("day"), {"tr": ["Расходы", "Остаётся у него"], "head": True, "meal": True,
                  "drv": ["Сверка", "Чаевые операторам", "Заказы", "Расходы", "Остаётся у него"], "drvMeal": True})


def main():
    if trainee is None:
        print("  FAIL на этом коде не проверить — нет модуля ученика")
        sys.exit(1)
    F = asyncio.run(сервер())
    страница(F)
    print()
    if FAIL:
        print(f"ПРОВАЛЕНО: {len(FAIL)}")
        for f in FAIL: print("  ·", f)
        sys.exit(1)
    print("ВСЁ СОШЛОСЬ")


if __name__ == "__main__":
    main()
