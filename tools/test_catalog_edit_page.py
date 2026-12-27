"""Состав каталога из STAR: экраны («Склад» → «Прайс»).

Владелец, 26 дек 2026: «чтобы я сам мог добавлять, удалять товар из каталога из
STAR… чтобы при добавлении всё везде правильно заводилось», и следом: «и чай
оператору тоже, да, галочку делай».

Настоящий код страницы (блок «Прайса» и «Состав каталога» из owner/index.html,
owner/api.js, vendor/ambar-fail.js, её же вопрос askDialog и сообщение _toast)
исполняется в node на малом DOM (tools/mini_dom.js) и ходит настоящими
запросами в настоящие ручки сервера — мир теста tools/test_catalog_edit.py
(база в памяти, каталог — копия во временной папке). Сеть по команде теста
придерживается, обрывается и отвечает отказом.

  А. «Прайс»: у владельца — «Добавить позицию», переход со строки, «Убранные»;
     у старшего — ничего этого, и страницы не открываются.
  Б. Форма: загрузка, поля, «Далее» ведёт в пустое поле, слово о негодном
     значении, пиво — цены за 12 и за 24.
  В. Добавление: тело запроса, пока идёт — ничего не нажать; итог; прайс
     перечитан.
  Г. «Готово»: строка в прайсе на виду; следующая форма — чистая; недописанная
     форма ждёт.
  Д. «Отменить»: вопрос, отказ от вопроса, отмена, форма возвращается
     заполненной; отказ сервера.
  Е. Отказы добавления: «уже есть», нет сети — повтор тем же запросом.
  З. Фото: в форме (квадрат по центру, ужатие), на странице позиции.
  И. Страница позиции: шапка сразу, данные следом; что держит; сбой загрузки.
  К. «Чай оператору».
  М. «Убрать из каталога»: вопрос, запрос, страница убранной; отказ сервера.
  Н. «Убранные»: список, «Вернуть в каталог», «Удалить совсем», сбой списка.
  О. «Назад» — ровно на шаг.
  П. Разметка и стили страницы; витрина клиента без позиций без фото, поиск
     клиента находит новую позицию по её названию, а не по чужим словам.
  С. Чуткость: каждую порчу ловит провал пункта при целом сценарии.

    python3 tools/test_catalog_edit_page.py            (--без-порч — без «С»)
"""
import asyncio, json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import test_catalog_edit as S                                    # noqa: E402  мир и ручки сервера
from test_catalog_edit import Склад, B1, B2, B3, B4, B5, БАЗА, CE, db, SR   # noqa: E402
from aiohttp import web                                          # noqa: E402

СТРАНИЦА = os.environ.get("AMBAR_OWNER_PAGE") or os.path.join(ROOT, "owner", "index.html")
КЛИЕНТ = os.environ.get("AMBAR_CLIENT_PAGE") or os.path.join(ROOT, "index-6.html")
ТИХО = bool(os.environ.get("CATALOG_PAGE_QUIET"))
ДОЛЕЙ = int(os.environ.get("CATALOG_JOBS") or 6)
FAIL, ПУНКТОВ = [], [0]


def eq(имя, дали, ждём):
    ПУНКТОВ[0] += 1
    ок = дали == ждём
    if not ок:
        FAIL.append(имя)
    if not ТИХО:
        print(("  ok  " if ок else "  FAIL") + f" {имя}" + ("" if ок else f": {дали!r} ≠ {ждём!r}"), flush=True)


def шапка(t):
    if not ТИХО:
        print(t, flush=True)


class Стенд(Склад):
    """Мир сервера плюс адреса, которыми сценарий страницы готовит склад и читает итог."""

    def ручки(self, app):
        async def stock(request):                        # пересчёт листом: остаток позиции на районе
            b = await request.json()
            await self.лист(b["district"], {b["id"]: b["qty"]}, день="2026-12-01", at=S.ЧАСЫ[0])
            S.шаг()
            return web.json_response({"ok": True})

        async def order(request):                        # заказ с позицией (след)
            b = await request.json()
            await db._db.orders.insert_one({"order_id": "O" + b["id"], "status": b.get("status") or "delivered",
                                            "items": [{"id": b["id"], "qty": 1}]})
            return web.json_response({"ok": True})

        async def state(request):
            cat, arch = self.каталог(), self.архив()
            return web.json_response({
                "districts": [B1, B2, B3, B4, B5],
                "n": len(cat), "ids": [p["id"] for p in cat if CE._num_of(p["id"]) > 126],
                "arch": [a["id"] for a in arch], "files": self.файлы(),
                "items": {p["id"]: p for p in cat + arch if CE._num_of(p["id"]) > 126 or p["id"] in ("p1", "p5", "p6")},
                "norms": {d["product_id"] + "/" + d["district"]: d.get("norm")
                          async for d in db._db.stock_norms.find({})},
                "cost": {k: v.get("price") for k, v in (await db.cost_overrides()).items()}})

        app.router.add_post("/stand/stock", stock)
        app.router.add_post("/stand/order", order)
        app.router.add_get("/stand/state", state)


# ── стенд страницы в node ─────────────────────────────────────────────────────
УЗЕЛ = r"""
const fs = require('fs'), path = require('path'), vm = require('vm');
const [ROOT, PAGE, API] = process.argv.slice(2);
const {makeDocument} = require(path.join(ROOT, 'tools', 'mini_dom.js'));
const src = fs.readFileSync(PAGE, 'utf8');

// ── что берём со страницы
const между = (a, b) => { const i = src.indexOf(a), j = src.indexOf(b, i + 1);
  if(i < 0 || j < 0) throw new Error('на странице нет куска: ' + a.slice(0, 40)); return src.slice(i, j); };
const функция = имя => { let i = src.indexOf('\nfunction ' + имя + '(');
  if(i < 0) throw new Error('на странице нет функции ' + имя);
  const j = src.indexOf('{', src.indexOf(')', i)); let d = 0;
  for(let k = j; k < src.length; k++){ if(src[k] === '{') d++; if(src[k] === '}'){ d--; if(!d) return src.slice(i, k + 1); } }
  throw new Error(имя); };
const слой = id => { const a = src.indexOf('<div class="pg-ov" id="' + id + '">');
  if(a < 0) throw new Error('на странице нет слоя ' + id);
  const re = /<div\b|<\/div>/g; re.lastIndex = a; let d = 0, m;
  while((m = re.exec(src))){ d += m[0] === '</div>' ? -1 : 1; if(!d) return src.slice(a, m.index + 6); }
  throw new Error(id); };

// ── среда страницы
const document = makeDocument();
Object.assign(globalThis, {document, window: globalThis, location: {search: '?api=' + encodeURIComponent(API), origin: API},
  localStorage: {getItem: () => null, setItem(){}}, NAME_BY_ID: {}, PR_D: null, STK: {val: 1}, catLoaded: true,
  curCur: 'AED', CUR_RATE: 3.67, prPaint(){}, stkChgPaint(){}});
const buzz = [];
// Нажатие мимо (кнопки или поля нет) сценарий не обрывает: записываем и идём дальше — что экран
// не тот, покажут пункты. В целом прогоне таких записей быть не должно.
const НЕТ = []; let ЧАСТЬ = '';
globalThis.Telegram = {WebApp: {initData: '1', initDataUnsafe: {user: {id: 1, first_name: 'Тест', last_name: 'Владелец'}},
  HapticFeedback: {notificationOccurred: k => buzz.push(k), impactOccurred: k => buzz.push(k), selectionChanged(){}}}};
globalThis.requestAnimationFrame = fn => { fn(); return 0; };
// часы страницы — по команде теста
const timers = []; let now = 0, tid = 0;
const realImmediate = setImmediate, realST = setTimeout, realCT = clearTimeout;
// свои часы — только у кода страницы: сеть node (undici) ставит таймеры тем же setTimeout,
// ей — настоящие
globalThis.setTimeout = (fn, ms, ...a) => {
  if(/node:internal/.test((new Error().stack.split('\n')[2]) || '')) return realST(fn, ms, ...a);
  timers.push({id: ++tid, at: now + (ms || 0), fn}); return tid; };
globalThis.clearTimeout = id => { if(id && typeof id === 'object') return realCT(id);
  const i = timers.findIndex(t => t.id === id); if(i >= 0) timers.splice(i, 1); };
const run = ms => { now += ms; for(;;){ timers.sort((a, b) => a.at - b.at);
  if(!timers.length || timers[0].at > now) break; timers.shift().fn(); } };

// сеть: настоящие запросы; по правилу — придержать, оборвать, ответить отказом
const realFetch = globalThis.fetch;
const calls = [], rules = [], inflight = new Set();
const читать = (url, opts) => realFetch(url, opts).then(async res => {
  const text = await res.text();
  return {ok: res.ok, status: res.status, json: async () => JSON.parse(text)}; });
globalThis.fetch = (url, opts = {}) => {
  const u = new URL(url), p = u.pathname, m = opts.method || 'GET';
  calls.push({p, m, q: Object.fromEntries(u.searchParams), body: opts.body ? JSON.parse(opts.body) : null,
              auth: (opts.headers || {}).Authorization});
  const i = rules.findIndex(r => r.p === p);
  const r = i >= 0 ? rules.splice(i, 1)[0] : null;
  let pr;
  if(r && r.fail) pr = Promise.reject(new TypeError('fetch failed'));
  else if(r && r.reply) pr = Promise.resolve({ok: true, status: 200, json: async () => r.reply});
  else if(r && r.status) pr = Promise.resolve({ok: false, status: r.status, json: async () => r.body || {}});
  else if(r && r.hold){ pr = new Promise((res, rej) => { r.go = () => { pr.held = false; читать(url, opts).then(res, rej); }; });
    pr.held = true; held.push(r); }
  else pr = читать(url, opts);
  inflight.add(pr);
  const done = () => inflight.delete(pr);
  pr.then(done, done);
  return pr;
};
const held = [];
const правило = r => rules.push(r);
const пустить = async () => { const r = held.shift(); if(r) r.go(); else НЕТ.push(ЧАСТЬ + ': нечего пускать'); await тихо(); };
const тик = () => new Promise(r => realImmediate(r));
// ждём, пока страница и сеть успокоятся (придержанные запросы не в счёт)
const тихо = async () => {
  for(let n = 0; n < 400; n++){
    const live = [...inflight].filter(p => !p.held);
    if(live.length){ await Promise.allSettled(live); continue; }
    await тик(); await тик(); await тик();
    if(![...inflight].some(p => !p.held)) return;
  }
  throw new Error('сеть не успокоилась');
};
// свои адреса стенда; при порче страницы сценарий может спросить о позиции, которой нет, —
// отказ стенда его не обрывает (в целом прогоне отказов нет: иначе не сошлись бы пункты)
const ПУСТО = {districts: [], ids: [], arch: [], files: [], items: {}, norms: {}, cost: {}};
const стенд = async (p, body) => { try{ const r = await realFetch(API + '/stand/' + p,
    body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {});
    return r.ok ? await r.json() : (НЕТ.push(ЧАСТЬ + ': стенд отказал — ' + p), ПУСТО); }
  catch(e){ НЕТ.push(ЧАСТЬ + ': стенд не ответил — ' + p); return ПУСТО; } };

// фото: файл, картинка и холст — по команде
const shots = {draw: [], q: [], big: false};
globalThis.FileReader = class { readAsDataURL(f){ if(f.bad === 'read'){ this.onerror(); return; }
  this.result = 'data:image/jpeg;base64,AAAA'; this.file = f; globalThis.__f = f; this.onload(); } };
globalThis.Image = class { set src(v){ const f = globalThis.__f || {};
  if(f.bad === 'image'){ this.onerror(); return; } this.width = f.w || 0; this.height = f.h || 0; this.onload(); } };
const JPG = n => 'data:image/jpeg;base64,' + Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.alloc(n, 7)]).toString('base64');
const _mk = document.createElement;
document.createElement = tag => tag !== 'canvas' ? _mk(tag) : {width: 0, height: 0,
  getContext: () => ({fillRect(){}, drawImage(img, ...a){ shots.draw.push(a); }}),
  toDataURL(type, q){ shots.q.push(Math.round(q * 100)); return shots.big && q > .7 ? 'data:image/jpeg;base64,' + 'A'.repeat(1300004) : JPG(shots.n || 60); }};

// ── страница
document.body.innerHTML = слой('oprOv') + слой('ctgOv');
const глобально = (код, имя) => vm.runInThisContext(код, {filename: имя});
глобально(fs.readFileSync(path.join(ROOT, 'owner', 'api.js'), 'utf8'), 'api.js');
глобально(fs.readFileSync(path.join(ROOT, 'vendor', 'ambar-fail.js'), 'utf8'), 'ambar-fail.js');
for(const f of ['escS', 'pluralize', '_setText', '_toast', 'closePinPop', 'askDialog', '_meName', 'conv', 'fmt', 'fmtQty'])
  глобально(функция(f), f);
глобально(между('\nlet OPR = {rows: [], q: \'\', only: false, busy: false};', '\nfunction ordSearch(v){'), 'прайс и состав каталога');
const toasts = [];
{ const t = globalThis._toast; globalThis._toast = m => { toasts.push(m); t(m); }; }
const scrolls = [];
{ const proto = Object.getPrototypeOf(document.body);
  proto.scrollIntoView = function(){ scrolls.push(this.id || this.className); }; }
let выбор = 0;
document.getElementById('ctgFile').addEventListener('click', () => { выбор++; });

// ── чем читать экран
const $ = s => document.querySelector(s), $$ = s => document.querySelectorAll(s), id = s => document.getElementById(s);
// текст узла: куски соседних элементов — через пробел («Фото» + «нет» → «Фото нет»)
const куски = el => el.childNodes.flatMap(n => n.nodeType === 3 ? [n.textContent] : куски(n));
const txt = el => el ? куски(el).map(s => s.replace(/\s+/g, ' ').trim()).filter(Boolean).join(' ') : null;
const есть = (el, c) => !!el && el.classList.contains(c);
const кнопки = s => $$(s + ' button').map(b => txt(b) + (b.disabled ? ' ·выкл' : ''));
const строки = () => $$('#ctgMid .ctg-row').map(r => [txt(r.children[0]), txt(r.children[1])]);
const шапка = () => [txt(id('ctgTtl')), txt(id('ctgSub'))];
const стопка = () => CTG.stack.map(x => x.v + (x.id ? ':' + x.id : ''));
const слойОткрыт = () => [есть(id('ctgOv'), 'show'), есть(id('ctgOv'), 'in')];
const тык = el => { if(el) el.click(); else НЕТ.push(ЧАСТЬ + ': кнопки нет'); };
const жму = async el => { тык(el); await тихо(); };
const атр = (el, a) => el ? el.getAttribute(a) : null;
const знач = i => (id(i) || {}).value;
let РАЙОНЫ = [];                                         // id пяти районов — от стенда
const район = i => РАЙОНЫ[i];
const форм = k => (CTG.f || {})[k];
const готовая = () => ((((CTG.done || {}).res || {}).item) || {}).id;
const поНазванию = (s, t) => $$(s + ' button').find(b => txt(b) === t);
const ввожу = (i, v) => { const el = id(i); if(!el){ НЕТ.push(ЧАСТЬ + ': поля ' + i + ' нет'); return; } el.value = v; el.fire('input'); };
const был = (p, m) => calls.filter(c => c.p === p && (!m || c.m === m)).length;
const последний = p => [...calls].reverse().find(c => c.p === p) || {};
const слова = () => toasts.splice(0);
const E = '/api/owner/catalog/edit/', PRICES = '/api/owner/stock/prices';
const вопрос = () => { const b = $('.pin-pop.crw-ask'); return b ? [txt(b.querySelector('.crw-ask-t')), txt(b.querySelector('.crw-ask-s')),
  txt(b.querySelector('#askOk')), txt(b.querySelector('#askNo'))] : null; };
const да = async () => жму($('.pin-pop.crw-ask #askOk')), нет = async () => жму($('.pin-pop.crw-ask #askNo'));
const прайс = async () => { await ordPrices(); await тихо(); };
const чип = t => $$('#ctgChips .ctg-chip').find(b => txt(b) === t);
const форма = async () => { await жму($('#ctgDock button')); };
const снять = async имя => { await жму(поНазванию('#ctgFoot', имя)); };
const файл = f => { globalThis.__f = null; ctgShot({files: f ? [f] : [], value: 'x'}); };

const O = {}, СБОЙ = [];
const часть = async (имя, fn, дальше) => { ЧАСТЬ = имя; try{ await fn(); await тихо(); if(дальше) return; }
  catch(e){ СБОЙ.push(имя + ': ' + ((e && e.stack) || e).toString().split('\n').slice(0, 3).join(' | ')); }
  // к следующей части — с чистого листа: слой закрыт, правил и придержанных запросов нет
  rules.length = 0; while(held.length){ try{ held.shift().go(); }catch(e){} }
  try{ await тихо(); }catch(e){}
  closePinPop(); CTG.busy = false; for(let i = 0; i < 9 && CTG.stack.length; i++) ctgBack();
  CTG.stack.length = 0; run(3000); toasts.length = 0; };

(async () => {
  РАЙОНЫ = (await стенд('state')).districts;
  // ── А. «Прайс»
  await часть('А', async () => {
    await прайс();
    const h = $('#opr-p1 .oprx-h');
    O.А_владелец = [кнопки('#ctgDock'), $$('#oprMid .oprx-r').length, есть(h, 'go'), атр(h, 'onclick'), !!$('#opr-p1 .oprx-h .oprx-go svg'),
      !!id('ctgArchEntry'), txt(id('oprSub'))];
    // тот же телефон, другой человек: пока его прайс грузится, прежней кнопки под списком уже нет
    Telegram.WebApp.initData = '2';
    правило({p: PRICES, hold: true});
    ordPrices(); await тихо();
    O.А_грузится = id('ctgDock').innerHTML;
    await пустить();
    const h2 = $('#opr-p1 .oprx-h'), n = calls.length;
    ctgNew(); ctgPos('p1'); ctgArchive(); await тихо();
    O.А_старший = [id('ctgDock').innerHTML, $$('#oprMid .oprx-r').length, есть(h2, 'go'), атр(h2, 'onclick'), !!$('#opr-p1 .oprx-h .oprx-go'),
      слойОткрыт(), calls.slice(n).filter(c => c.p.startsWith(E)).length, стопка()];
    Telegram.WebApp.initData = '1';
    await прайс();
  });

  // ── Б. форма
  await часть('Б', async () => {
    правило({p: E + 'form', fail: true});
    await форма();
    const again = $('#ctgMid .lf-b');
    O.Б_сбой = [слойОткрыт(), шапка(), txt($('#ctgMid .lf-t')), атр(again, 'onclick'), id('ctgFoot').innerHTML];
    правило({p: E + 'form', hold: true});
    await жму(again);
    O.Б_загрузка = [слойОткрыт(), шапка(), $$('#ctgMid .ctg-card .sk').length > 0, !!$('#ctgMid .lf'), id('ctgFoot').innerHTML, buzz.length > 0];
    await пустить();
    O.Б_форма = [шапка(), $$('#ctgChips .ctg-chip').map(txt), $$('#ctgMid .ctg-nc b').map(txt), $$('#ctgMid .ctg-l').map(txt),
      txt(id('ctgPhRow')), txt(id('ctgTipRow')), есть(id('ctgTipRow'), 'on'), кнопки('#ctgFoot'),
      $$('#ctgMid input, #ctgMid textarea').map(e => e.id + '=' + e.value)];
    const n = был(E + 'add');
    await снять('Далее');
    O.Б_пусто = [(document.activeElement || {}).id, есть(id('ctgName'), 'bad'), слова(), был(E + 'add') - n];
    ввожу('ctgName', 'Stoli  Elit');
    O.Б_имя = [есть(id('ctgName'), 'bad'), кнопки('#ctgFoot')];
    scrolls.length = 0;
    await снять('Далее');
    O.Б_категория = [есть(id('ctgCatCard'), 'bad'), scrolls.slice(), слова()];
    await жму(чип('Водка'));
    O.Б_водка = [есть(id('ctgCatCard'), 'bad'), есть(чип('Водка'), 'on'), $$('#ctgChips .ctg-chip.on').length,
      $$('#ctgPrCard .ctg-l').map(txt), $$('#ctgPrCard input').map(e => e.id), кнопки('#ctgFoot')];
    await снять('Далее');
    O.Б_цена = [(document.activeElement || {}).id, есть(id('ctg_price'), 'bad'), слова()];
    ввожу('ctg_price', '220');
    O.Б_готова = [есть(id('ctg_price'), 'bad'), кнопки('#ctgFoot')];
    const негодные = {};
    const проба = async (имя, поле, значение, назад) => { ввожу(поле, значение); const k = был(E + 'add');
      await снять('Добавить позицию');
      негодные[имя] = [слова(), есть(id(поле), 'bad'), был(E + 'add') - k]; ввожу(поле, назад); };
    await проба('цена ноль', 'ctg_price', '0', '220');
    await проба('цена дробью', 'ctg_price', '99.5', '220');
    await проба('цена больше ста тысяч', 'ctg_price', '100001', '220');
    await проба('закупка буквами', 'ctg_cost', 'abc', '');
    await проба('закупка ноль', 'ctg_cost', '0', '');
    await проба('норма минус', 'ctgNorm_' + район(0), '-1', '');
    await проба('норма велика', 'ctgNorm_' + район(4), '10000', '');
    await проба('название с кавычкой', 'ctgName', 'Jack "Honey"', 'Stoli Elit');
    await проба('название из цифр', 'ctgName', '12345', 'Stoli Elit');
    await проба('описание с тегом', 'ctgDesc', 'текст <b>', '');
    O.Б_негодные = негодные;
    await жму(чип('Пиво'));
    O.Б_пиво = [$$('#ctgPrCard .ctg-l').map(txt), $$('#ctgPrCard input').map(e => e.id + '=' + e.value), кнопки('#ctgFoot'), знач('ctgName')];
    ввожу('ctg_p12', '70');
    O.Б_пиво12 = кнопки('#ctgFoot');
    ввожу('ctg_p24', '130');
    O.Б_пиво24 = кнопки('#ctgFoot');
    await жму(чип('Водка'));
    O.Б_обратно = [$$('#ctgPrCard input').map(e => e.id + '=' + e.value), кнопки('#ctgFoot')];
  });

  // ── В. добавление бутылки
  let rid1 = '';
  await часть('В', async () => {
    CTG.f = null; CTG.meta = null;
    await форма();
    const d = (CTG.meta || {}).districts || [];
    ввожу('ctgName', '  Stolichnaya   Elit 1 ltr '); await жму(чип('Водка'));
    ввожу('ctg_price', '220'); ввожу('ctg_cost', '95,5');
    ввожу('ctgNorm_' + район(0), '4'); ввожу('ctgNorm_' + район(4), '2'); ввожу('ctgNorm_' + район(2), '  ');
    await жму(id('ctgTipRow'));
    O.В_чай = [есть(id('ctgTipRow'), 'on'), форм('tip')];
    ввожу('ctgDesc', ' Водка   премиум ');
    const цен = был(PRICES);
    правило({p: E + 'add', hold: true});
    buzz.length = 0;
    await снять('Добавить позицию');
    const n = был(E + 'add');
    // и кнопкой (она выключена), и самим действием — второе нажатие могло уйти до перерисовки
    тык(id('ctgGoBtn')); ctgSubmit(); тык($('#ctgOv .stk-x')); тык(чип('Пиво')); тык(id('ctgTipRow')); await тихо();
    O.В_идёт = [кнопки('#ctgFoot'), был(E + 'add') - n, стопка(), форм('cat'), форм('tip'), шапка()[0]];
    await пустить();
    const b = последний(E + 'add').body || {}; rid1 = b.rid;
    O.В_тело = [Object.keys(b).sort(), b.name, b.cat, b.price, b.cost, b.norms, b.tip, b.desc, b.as, typeof b.rid === 'string' && b.rid.length > 8,
      d.map(x => x.code), d.map(x => x.id)];
    O.В_итог = [шапка(), txt($('#ctgMid .ctg-done-h b')), txt($('#ctgMid .ctg-done-h i')), строки(), есть($$('#ctgMid .ctg-row b')[4], 'dn'),
      кнопки('#ctgFoot'), слова(), buzz.includes('success'), стопка()];
    O.В_прайс = [был(PRICES) - цен, !!id('opr-p127'), txt($('#opr-p127 .oprx-i')), txt($('#opr-p127 .oprx-n')), txt(id('oprSub')).replace(/\s+/g, ' '),
      catLoaded, STK.val];
    O.В_сервер = await стенд('state');
  }, true);                                              // итог остаётся открытым — «Готово» жмёт часть Г

  // ── Г. «Готово», следующая форма, недописанная форма
  await часть('Г', async () => {
    scrolls.length = 0;
    await снять('Готово');
    const row = id('opr-p127');
    O.Г_готово = [слойОткрыт(), стопка(), есть(row, 'ctg-new'), scrolls.includes('opr-p127')];
    run(300);
    O.Г_закрыт = [слойОткрыт(), есть(row, 'ctg-new')];
    run(1900);
    O.Г_погасла = есть(id('opr-p127'), 'ctg-new');
    const n = был(E + 'form');
    правило({p: E + 'form', hold: true});
    await форма();
    O.Г_грузится = [шапка(), $$('#ctgMid .ctg-card .sk').length > 0, id('ctgFoot').innerHTML];
    await пустить();
    O.Г_новая = [шапка(), был(E + 'form') - n, $$('#ctgMid input, #ctgMid textarea').map(e => e.value).join('|'), есть(id('ctgTipRow'), 'on'),
      $$('#ctgChips .ctg-chip.on').length, !!форм('rid') && форм('rid') !== rid1, кнопки('#ctgFoot')];
    ввожу('ctgName', 'Half Written'); await жму(чип('Виски')); ввожу('ctg_price', '300');
    await жму($('#ctgOv .stk-x'));
    O.Г_ушли = [слойОткрыт()[1], стопка()];
    run(300);
    const k = был(E + 'form');
    await форма();
    O.Г_ждёт = [знач('ctgName'), txt($('#ctgChips .ctg-chip.on')), знач('ctg_price'), кнопки('#ctgFoot'), был(E + 'form') - k];
  });

  // ── Д. «Отменить»
  await часть('Д', async () => {
    CTG.f = null; CTG.meta = null;
    await форма();
    ввожу('ctgName', 'Undo One'); await жму(чип('Виски')); ввожу('ctg_price', '100'); ввожу('ctg_cost', '40');
    ввожу('ctgNorm_' + район(1), '3'); await жму(id('ctgTipRow'));
    await снять('Добавить позицию');
    const rid = (последний(E + 'add').body || {}).rid, pid = готовая();
    O.Д_заведена = [pid, шапка()[0], (await стенд('state')).ids];
    let n = был(E + 'remove');
    await снять('Отменить');
    O.Д_вопрос = вопрос();
    await нет();
    O.Д_передумал = [вопрос(), был(E + 'remove') - n, шапка()[0], кнопки('#ctgFoot')];
    await снять('Отменить');
    правило({p: E + 'remove', hold: true});
    await да();
    тык($('#ctgOv .stk-x')); await тихо();
    O.Д_идёт = [кнопки('#ctgFoot'), стопка(), вопрос()];
    await пустить();
    const b = последний(E + 'remove').body || {};
    O.Д_отменено = [[b.id, b.purge, b.as], шапка()[0], знач('ctgName'), txt($('#ctgChips .ctg-chip.on')), знач('ctg_price'), знач('ctg_cost'),
      знач('ctgNorm_' + район(1)), есть(id('ctgTipRow'), 'on'), !!форм('rid') && форм('rid') !== rid, слова(), кнопки('#ctgFoot'), стопка(), шапка()[1]];
    const st = await стенд('state');
    O.Д_сервер = [st.ids, st.arch, Object.keys(st.norms).filter(k => k.startsWith(pid + '/')), st.cost[pid] || null, !!id('opr-' + pid)];
    // её уже внесли на склад — отмены нет
    await снять('Добавить позицию');
    const pid2 = готовая() || 'p128', куда = район(0);
    await стенд('stock', {id: pid2, district: куда, qty: 2});
    await снять('Отменить'); await да();
    O.Д_держат = [pid2 === pid, слова(), шапка()[0], кнопки('#ctgFoot'), (await стенд('state')).ids.includes(pid2)];
    await стенд('stock', {id: pid2, district: куда, qty: 0});
  });

  // ── Е. отказы добавления
  await часть('Е', async () => {
    CTG.f = null; CTG.meta = null;
    await форма();
    ввожу('ctgName', 'absolut  1 LTR'); await жму(чип('Водка')); ввожу('ctg_price', '100');
    await снять('Добавить позицию');
    O.Е_есть = [слова(), шапка()[0], кнопки('#ctgFoot'), знач('ctgName'), стопка()];
    ввожу('ctgName', 'Net Fail One');
    правило({p: E + 'add', fail: true});
    await снять('Добавить позицию');
    const r1 = (последний(E + 'add').body || {}).rid;
    O.Е_сети_нет = [слова(), шапка()[0], кнопки('#ctgFoot'), (await стенд('state')).ids.length];
    правило({p: E + 'add', status: 400, body: {error: 'bad_price'}});
    await снять('Добавить позицию');
    O.Е_отказ_сервера = [слова(), шапка()[0]];
    правило({p: E + 'add', status: 403, body: {error: 'forbidden'}});
    await снять('Добавить позицию');
    O.Е_нет_доступа = слова();
    правило({p: PRICES, fail: true});                 // позиция заведена, а прайс перечитать не вышло
    await снять('Добавить позицию');
    O.Е_повтор = [(последний(E + 'add').body || {}).rid === r1, шапка()[0], txt($('#ctgMid .ctg-done-h b'))];
    const pid = готовая();
    O.Е_прайс_сбой = [pid, !!id('opr-' + pid)];
    run(1600); await тихо();
    O.Е_прайс_повтор = !!id('opr-' + pid);
    await снять('Готово'); run(3000);
  });

  // ── З. фото в форме
  await часть('З', async () => {
    CTG.f = null; CTG.meta = null;
    await форма();
    выбор = 0;
    await жму(id('ctgPhRow'));
    O.З_выбор = [выбор, txt(id('ctgPhRow'))];
    shots.draw.length = 0; shots.q.length = 0;
    файл({w: 1200, h: 1600});
    const вес = () => { const ph = форм('photo') || ''; return ph.length > 30 && ph.length < 1300000; };
    O.З_снимок = [shots.draw[0], shots.q.slice(), txt(id('ctgPhRow')), (($('#ctgPhRow img') || {attrs: {}}).attrs.src || '').slice(0, 23), вес()];
    shots.big = true; shots.q.length = 0;
    файл({w: 900, h: 900});
    O.З_большой = [shots.q.slice(), вес()];
    shots.big = false;
    const было = форм('photo');
    файл({bad: 'read'}); const с1 = слова();
    файл({bad: 'image'}); const с2 = слова();
    файл({w: 0, h: 0}); const с3 = слова();
    файл(null);
    O.З_негодные = [с1, с2, с3, слова(), !!было && форм('photo') === было];
    ввожу('ctgName', 'Photo One'); await жму(чип('Ликёр')); ввожу('ctg_price', '150');
    await снять('Добавить позицию');
    const b = последний(E + 'add').body || {}, pid = готовая(), st = await стенд('state');
    O.З_добавлена = [(b.photo || '').slice(0, 23), строки().slice(-1)[0], есть($$('#ctgMid .ctg-row b').slice(-1)[0], 'dn'),
      /^\/products\/p\d+_[0-9a-f]{10}\.jpg$/.test((st.items[pid] || {}).img || ''), st.files.length];
    await снять('Готово'); run(3000);
  });

  // ── И. страница позиции
  await часть('И', async () => {
    правило({p: E + 'pos', hold: true});
    await жму($('#opr-p1 .oprx-h'));
    O.И_сразу = [слойОткрыт(), шапка(), есть($('#ctgMid .ctg-shot'), 'sk'), строки().map(r => r[0]), $$('#ctgMid .ctg-row .sk').length,
      id('ctgFoot').innerHTML, !!id('ctgPhBtn'), последний(E + 'pos').q];
    await пустить();
    const img = $('#ctgShotBox img');
    O.И_позиция = [шапка(), img && img.attrs.src === API + '/products/p1.webp', txt(id('ctgPhBtn')), есть(id('ctgPhBtn'), 'ctg-b2'), строки(),
      txt(id('ctgTipRow')), есть(id('ctgTipRow'), 'on'), !!id('ctgHold'), кнопки('#ctgFoot'), есть($('#ctgFoot button'), 'ctg-rm')];
    await жму($('#ctgOv .stk-x')); run(300);
    O.И_назад = [слойОткрыт(), стопка()];
    // без фото
    await жму($('#opr-p127 .oprx-h'));
    O.И_без_фото = [шапка(), txt(id('ctgShotBox')), txt(id('ctgPhBtn')), есть(id('ctgPhBtn'), 'ctg-go'), строки(), есть($$('#ctgMid .ctg-row b')[2], 'dn'),
      есть(id('ctgTipRow'), 'on'), кнопки('#ctgFoot')];
    await жму($('#ctgOv .stk-x')); run(300);
    // сбой загрузки
    правило({p: E + 'pos', fail: true});
    await жму($('#opr-p5 .oprx-h'));
    const again = $('#ctgMid .lf-b');
    O.И_сбой = [шапка(), txt($('#ctgMid .lf-t')), атр(again, 'onclick'), id('ctgFoot').innerHTML];
    await жму(again);
    O.И_повтор = [!!$('#ctgMid .lf'), кнопки('#ctgFoot')];
    await жму($('#ctgOv .stk-x')); run(300);
    // что держит
    await стенд('stock', {id: 'p5', district: район(4), qty: 3}); await стенд('stock', {id: 'p5', district: район(1), qty: 1});
    await стенд('order', {id: 'p5', status: 'pending'});
    await жму($('#opr-p5 .oprx-h'));
    O.И_держат = [txt($('#ctgHold .ctg-l')), $$('#ctgHold .ctg-row').map(r => [txt(r.children[0]), txt(r.children[1])]), id('ctgFoot').innerHTML,
      !!id('ctgPhBtn'), !!id('ctgTipRow')];
    await стенд('stock', {id: 'p5', district: район(4), qty: 0}); await стенд('stock', {id: 'p5', district: район(1), qty: 0});
    await жму($('#ctgOv .stk-x')); run(300);
    // приз турнира за первое место
    await жму($('#opr-p90 .oprx-h'));
    O.И_приз = [$$('#ctgHold .ctg-row').map(r => [txt(r.children[0]), txt(r.children[1])]), id('ctgFoot').innerHTML];
  });

  // ── К. чай оператору
  await часть('К', async () => {
    await жму($('#opr-p127 .oprx-h'));
    const было = есть(id('ctgTipRow'), 'on');
    правило({p: E + 'tip', hold: true});
    let n = был(E + 'tip');
    await жму(id('ctgTipRow'));
    const сразу = есть(id('ctgTipRow'), 'on');
    тык(id('ctgTipRow')); await тихо();
    O.К_идёт = [было, сразу, был(E + 'tip') - n, есть(id('ctgTipRow'), 'on')];
    await пустить();
    O.К_снят = [последний(E + 'tip').body, есть(id('ctgTipRow'), 'on'), ((await стенд('state')).items.p127 || {}).tip || null, слова(), catLoaded];
    await жму(id('ctgTipRow'));
    O.К_поставлен = [последний(E + 'tip').body, есть(id('ctgTipRow'), 'on'), ((await стенд('state')).items.p127 || {}).tip || null];
    правило({p: E + 'tip', status: 500, body: {error: 'failed'}});
    await жму(id('ctgTipRow'));
    O.К_отказ = [есть(id('ctgTipRow'), 'on'), слова(), ((await стенд('state')).items.p127 || {}).tip || null];
    правило({p: E + 'tip', fail: true});
    await жму(id('ctgTipRow'));
    O.К_сети_нет = [есть(id('ctgTipRow'), 'on'), слова()];
  });

  // ── Л. фото на странице позиции
  await часть('Л', async () => {
    await жму($('#opr-p127 .oprx-h'));
    выбор = 0;
    await жму(id('ctgPhBtn'));
    правило({p: E + 'photo', hold: true});
    shots.n = 80;
    файл({w: 1000, h: 800}); await тихо();
    const n = был(E + 'photo');
    тык(id('ctgPhBtn')); ctgPick(); await тихо();            // и кнопкой (она выключена), и самим действием
    O.Л_идёт = [выбор, txt(id('ctgPhBtn')), (id('ctgPhBtn') || {}).disabled, был(E + 'photo') - n, shots.draw.slice(-1)[0]];
    await пустить();
    const b = последний(E + 'photo').body || {}, src1 = ($('#ctgShotBox img') || {attrs: {}}).attrs.src || '';
    const st = await стенд('state');
    O.Л_сохранено = [b.id, (b.photo || '').slice(0, 23), src1 === API + ((st.items.p127 || {}).img || '?'), /\/products\/p127_[0-9a-f]{10}\.jpg$/.test(src1),
      txt(id('ctgPhBtn')), есть(id('ctgPhBtn'), 'ctg-b2'), слова(), строки()[2], catLoaded];
    правило({p: E + 'photo', status: 400, body: {error: 'bad_photo'}});
    файл({w: 900, h: 900}); await тихо();
    O.Л_отказ = [слова(), !!src1 && (($('#ctgShotBox img') || {attrs: {}}).attrs.src || '') === src1, txt(id('ctgPhBtn')), (id('ctgPhBtn') || {}).disabled];
    правило({p: E + 'photo', status: 400, body: {error: 'photo_big'}});
    файл({w: 900, h: 900}); await тихо();
    O.Л_велик = слова();
    shots.n = 0;
  });

  // ── М. убрать из каталога
  await часть('М', async () => {
    await жму($('#opr-p127 .oprx-h'));
    let n = был(E + 'remove');
    await снять('Убрать из каталога');
    O.М_вопрос = вопрос();
    await нет();
    O.М_передумал = [вопрос(), был(E + 'remove') - n, кнопки('#ctgFoot'), стопка()];
    await снять('Убрать из каталога');
    правило({p: E + 'remove', hold: true});
    const цен = был(PRICES), чаёв = был(E + 'tip');
    await да();
    тык($('#ctgOv .stk-x')); тык(id('ctgTipRow')); await тихо();
    O.М_идёт = [кнопки('#ctgFoot'), стопка(), был(E + 'tip') - чаёв];
    await пустить();
    const b = последний(E + 'remove').body || {};
    O.М_убрана = [[b.id, b.purge === undefined, b.as], слова(), стопка(), шапка(), строки(), !!id('ctgPhBtn'), !!id('ctgTipRow'), !!id('ctgHold'),
      кнопки('#ctgFoot'), есть(поНазванию('#ctgFoot', 'Удалить совсем'), 'ctg-rm'), есть(поНазванию('#ctgFoot', 'Вернуть в каталог'), 'ctg-go')];
    const ent = id('ctgArchEntry'), mid = id('oprMid');
    O.М_прайс = [был(PRICES) - цен, !!id('opr-p127'), txt(ent), !!ent && mid.children[mid.children.length - 1] === ent, атр(ent, 'onclick'),
      txt(id('oprSub'))];
    const st = await стенд('state');
    O.М_сервер = [st.ids.includes('p127'), st.arch];
    await жму($('#ctgOv .stk-x')); run(300);
    O.М_назад = [слойОткрыт(), стопка()];
    // кнопка была, а сервер отказал: позицию успели занять
    await жму($('#opr-p6 .oprx-h'));
    await стенд('stock', {id: 'p6', district: район(2), qty: 1.5});
    await снять('Убрать из каталога'); await да();
    O.М_заняли = [слова(), $$('#ctgHold .ctg-row').map(r => [txt(r.children[0]), txt(r.children[1])]), id('ctgFoot').innerHTML, стопка(),
      !!id('opr-p6')];
    await стенд('stock', {id: 'p6', district: район(2), qty: 0});
    await жму($('#ctgOv .stk-x')); run(300);
    await жму($('#opr-p6 .oprx-h'));
    правило({p: E + 'remove', fail: true});
    await снять('Убрать из каталога'); await да();
    O.М_сети_нет = [слова(), кнопки('#ctgFoot'), стопка()];
  });

  // ── Н. «Убранные»
  await часть('Н', async () => {
    CTG.arch = null;                                   // STAR открыли заново: списка убранных ещё нет
    правило({p: E + 'archive', hold: true});
    await жму(id('ctgArchEntry'));
    O.Н_загрузка = [слойОткрыт(), шапка(), $$('#ctgMid .ctg-ar.sk-r').length, id('ctgFoot').innerHTML];
    await пустить();
    O.Н_список = [шапка(), $$('#ctgMid .ctg-ar').map(r => [txt(r.querySelector('.oprx-i')), txt(r.querySelector('.ctg-ar-b b')), txt(r.querySelector('.ctg-ar-b i')),
      r.getAttribute('onclick')]), id('ctgFoot').innerHTML];
    let n = был(E + 'archive');
    await жму($('#ctgMid .ctg-ar'));
    O.Н_убранная = [стопка(), шапка(), строки(), кнопки('#ctgFoot'), был(E + 'archive') - n];
    правило({p: E + 'restore', hold: true});
    const цен = был(PRICES);
    await снять('Вернуть в каталог');
    тык($('#ctgOv .stk-x')); await тихо();
    O.Н_идёт = [кнопки('#ctgFoot'), стопка()];
    await пустить();
    O.Н_возвращена = [последний(E + 'restore').body, слова(), стопка(), шапка(), кнопки('#ctgFoot'), строки()[2], был(PRICES) - цен, !!id('opr-p127'),
      !!id('ctgArchEntry'), (await стенд('state')).arch];
    правило({p: E + 'archive', hold: true});             // список убранных после возврата — заново, а не прежний
    await жму($('#ctgOv .stk-x'));
    O.Н_назад_сразу = [стопка(), шапка(), $$('#ctgMid .ctg-ar').map(r => атр(r, 'onclick'))];
    await пустить();
    O.Н_назад_к_списку = [стопка(), шапка(), txt($('#ctgMid .opr-none')), $$('#ctgMid .ctg-ar').length];
    scrolls.length = 0;
    await жму($('#ctgOv .stk-x'));
    O.Н_назад_в_прайс = [слойОткрыт()[1], стопка(), есть(id('opr-p127'), 'ctg-new'), scrolls.includes('opr-p127')];
    run(3000);
    // удалить совсем
    await жму($('#opr-p127 .oprx-h')); await снять('Убрать из каталога'); await да(); слова();
    n = был(E + 'purge');
    await снять('Удалить совсем');
    O.Н_вопрос = вопрос();
    await нет();
    O.Н_передумал = [был(E + 'purge') - n, кнопки('#ctgFoot')];
    await снять('Удалить совсем');
    правило({p: E + 'purge', hold: true});
    await да();
    O.Н_удаляю = кнопки('#ctgFoot');
    await пустить();
    const st = await стенд('state');
    O.Н_удалена = [последний(E + 'purge').body, слова(), слойОткрыт()[1], стопка(), st.ids.includes('p127'), st.arch, !!id('ctgArchEntry'), !!id('opr-p127')];
    run(300);
    // ею пользовались — «Удалить совсем» нет
    const pid = (st.ids.find(x => (st.items[x] || {}).name === 'Net Fail One'));
    await стенд('order', {id: pid});
    await жму($('#opr-' + pid + ' .oprx-h')); await снять('Убрать из каталога'); await да();
    O.Н_пользовались = [кнопки('#ctgFoot'), слова()];
    await жму($('#ctgOv .stk-x')); run(300);
    // след появился, пока страница открыта
    const pid2 = st.ids.find(x => (st.items[x] || {}).name === 'Photo One');
    await жму($('#opr-' + pid2 + ' .oprx-h')); await снять('Убрать из каталога'); await да();
    const до = кнопки('#ctgFoot');
    await стенд('order', {id: pid2});
    await снять('Удалить совсем'); await да();
    O.Н_гонка = [до, слова(), кнопки('#ctgFoot'), стопка(), (await стенд('state')).arch.includes(pid2)];
    await жму($('#ctgOv .stk-x')); run(300);
    // имя убранной при добавлении
    CTG.f = null; CTG.meta = null;
    await форма();
    ввожу('ctgName', 'photo one'); await жму(чип('Ликёр')); ввожу('ctg_price', '150');
    await снять('Добавить позицию');
    O.Н_имя_убранной = [слова(), шапка()[0]];
    await жму($('#ctgOv .stk-x')); run(300);
    // убранные: две, новые сверху; сбой списка
    CTG.arch = null;
    правило({p: E + 'archive', fail: true});
    await жму(id('ctgArchEntry'));
    const again = $('#ctgMid .lf-b');
    O.Н_сбой = [txt(id('ctgArchEntry')), шапка(), txt($('#ctgMid .lf-t')), атр(again, 'onclick')];
    правило({p: E + 'archive', hold: true});
    await жму(again);
    O.Н_повтор_идёт = [!!$('#ctgMid .lf'), $$('#ctgMid .ctg-ar.sk-r').length];
    await пустить();
    O.Н_после_сбоя = [шапка(), $$('#ctgMid .ctg-ar').map(r => txt(r.querySelector('.ctg-ar-b b')))];
    // возврат, которому мешает позиция с тем же названием — отказ сервера словом
    await жму($$('#ctgMid .ctg-ar')[0]);
    правило({p: E + 'restore', status: 409, body: {error: 'exists', where: 'catalog', id: 'p1'}});
    await снять('Вернуть в каталог');
    O.Н_возврат_отказ = [слова(), кнопки('#ctgFoot'), стопка()];
  });

  // ── Р. позицию убрали, а в убранных её уже нет (вернули с другого телефона) — страница уходит в «Прайс»
  await часть('Р', async () => {
    await жму($('#opr-p128 .oprx-h'));
    await снять('Убрать из каталога');
    правило({p: E + 'archive', reply: {ok: true, rows: []}});
    await да();
    O.Р_нет_в_убранных = [слова(), стопка(), слойОткрыт()[1]];
  });

  // ── О. «назад» — ровно на шаг
  await часть('О', async () => {
    await жму(id('ctgArchEntry'));
    await жму($$('#ctgMid .ctg-ar')[1]);
    const a = стопка();
    await жму($('#ctgOv .stk-x'));
    const b = [стопка(), шапка()[0]];
    await жму($('#ctgOv .stk-x'));
    const c = [стопка(), слойОткрыт()];
    run(300);
    O.О_убранные = [a, b, c, слойОткрыт()];
    await жму($('#opr-p1 .oprx-h'));
    await жму($('#ctgOv .stk-x')); run(300);
    O.О_позиция = [стопка(), слойОткрыт(), есть(id('oprOv'), 'show')];
    // прайс открыли заново — кнопка и «Убранные» на месте; закрыли — слой прайса ушёл
    await прайс();
    O.О_прайс_снова = [кнопки('#ctgDock'), txt(id('ctgArchEntry'))];
    ordPricesClose(); run(300);
    O.О_прайс_закрыт = [есть(id('oprOv'), 'in'), есть(id('oprOv'), 'show')];
  });

  console.log(JSON.stringify({O, СБОЙ, НЕТ}));
})().catch(e => { console.error(e); process.exit(1); });
"""


async def узел(м):
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "s.js")
        open(f, "w", encoding="utf-8").write(УЗЕЛ)
        url = str(м.cl.make_url("")).rstrip("/")
        p = await asyncio.create_subprocess_exec("node", f, ROOT, СТРАНИЦА, url, stdout=asyncio.subprocess.PIPE,
                                                 stderr=asyncio.subprocess.PIPE)
        try:
            out, err = await asyncio.wait_for(p.communicate(), 240)
        except asyncio.TimeoutError:
            p.kill()
            return None, "сценарий не уложился в 240 с"
    if p.returncode or not out.strip():
        return None, err.decode("utf-8", "replace")[-2500:]
    return json.loads(out.decode("utf-8").strip().splitlines()[-1]), ""


КАТЕГОРИИ = list(dict.fromkeys(p["cat"] for p in БАЗА))
ЧАЙ_P1 = bool(next(p for p in БАЗА if p["id"] == "p1").get("tip"))
ЦЕНА = lambda pid: f'{next(p for p in БАЗА if p["id"] == pid)["price_full"]:,}'.replace(",", " ")
ИМЯ = lambda pid: next(p for p in БАЗА if p["id"] == pid)["name"]
КАТ = lambda pid: next(p for p in БАЗА if p["id"] == pid)["cat"]
НОМЕР = lambda pid: f"№ {S.CSO.own_no(pid)} · {КАТ(pid)}"     # строка под названием позиции
ВОПРОС_НЕТ = "Вернуться назад"
ДОБАВИТЬ, ДАЛЕЕ = ["Добавить позицию"], ["Далее"]
НЕ_УДАЛОСЬ = ["Не удалось — попробуйте ещё раз"]


def проверить(R):
    O = R["O"]
    g = lambda k: O.get(k)
    eq("сценарий прошёл без падений", R["СБОЙ"], [])
    eq("сценарий: каждое нажатие попало в свою кнопку", R["НЕТ"], [])

    шапка("А. «Прайс»")
    eq("А владелец: «Добавить позицию» под списком, строка ведёт на страницу позиции (одна стрелка), убранных нет",
       (g("А_владелец") or [None] * 7)[:6], [ДОБАВИТЬ, 126, True, "ctgPos('p1')", True, False])
    eq("А под заголовком прайса — число позиций", str((g("А_владелец") or [""] * 7)[6]).startswith("126 позиций · закупка у "), True)
    eq("А другой человек открыл прайс: пока грузится, кнопки под списком нет", g("А_грузится"), "")
    eq("А старший: кнопки нет, строка не ведёт, страницы не открываются, запросов состава нет",
       g("А_старший"), ["", 126, False, None, False, [False, False], 0, []])

    шапка("Б. форма")
    eq("Б сбой загрузки формы: «Не удалось загрузить» с повтором, подвала нет", g("Б_сбой"),
       [[True, True], ["Новая позиция", ""], "Не удалось загрузить", "ctgFormLoad()", ""])
    eq("Б повтор, пока грузится: скелет вместо картинки сбоя, подвала нет", g("Б_загрузка"),
       [[True, True], ["Новая позиция", ""], True, False, "", True])
    eq("Б форма: номер, категории как на витрине, районы кодами, поля, фото «нет», чай выключен, кнопка «Далее», поля пусты",
       g("Б_форма"), [["Новая позиция", "№ 127"], КАТЕГОРИИ, ["B1", "B2", "B3", "B4", "B5"],
                      ["Название", "Категория", "Продажа", "Закупка", "Норма", "Описание"], "Фото нет", "Чай оператору 50", False, ДАЛЕЕ,
                      ["ctgName=", "ctg_price=", "ctg_cost="] + [f"ctgNorm_{o}=" for o in (B1, B2, B3, B4, B5)] + ["ctgDesc="]])
    eq("Б «Далее» у пустой формы: курсор в названии, без слова и без запроса", g("Б_пусто"), ["ctgName", True, [], 0])
    eq("Б ввели название: отметка снята, кнопка всё ещё «Далее»", g("Б_имя"), [False, ДАЛЕЕ])
    eq("Б «Далее»: к категории — отмечена и докручена", g("Б_категория"), [True, ["ctgCatCard"], []])
    eq("Б выбрали «Водка»: отметка снята, выбрана одна, поля «Продажа» и «Закупка», кнопка «Далее»", g("Б_водка"),
       [False, True, 1, ["Продажа", "Закупка"], ["ctg_price", "ctg_cost"], ДАЛЕЕ])
    eq("Б «Далее»: курсор в цене", g("Б_цена"), ["ctg_price", True, []])
    eq("Б цена введена: кнопка «Добавить позицию»", g("Б_готова"), [False, ДОБАВИТЬ])
    цена, закупка, норма = ["Цена от 1 до 100 000"], ["Закупка от 0 до 100 000"], ["Норма от 0 до 9 999"]
    имя = ["В названии — буквы, цифры и . , & + - / ( ) %"]
    eq("Б негодное значение: слово, поле отмечено, запроса нет", g("Б_негодные"),
       {"цена ноль": [цена, True, 0], "цена дробью": [цена, True, 0], "цена больше ста тысяч": [цена, True, 0],
        "закупка буквами": [закупка, True, 0], "закупка ноль": [закупка, True, 0], "норма минус": [норма, True, 0],
        "норма велика": [норма, True, 0], "название с кавычкой": [имя, True, 0], "название из цифр": [имя, True, 0],
        "описание с тегом": [["Описание — до 300 знаков, без < и >"], True, 0]})
    eq("Б пиво: цены за 12 и за 24, закупка за коробку; название на месте; кнопка «Далее»", g("Б_пиво"),
       [["Продажа за 12", "Продажа за 24", "Закупка за коробку"], ["ctg_p12=", "ctg_p24=", "ctg_cost="], ДАЛЕЕ, "Stoli Elit"])
    eq("Б пиво: одной цены мало, с двумя — «Добавить позицию»", [g("Б_пиво12"), g("Б_пиво24")], [ДАЛЕЕ, ДОБАВИТЬ])
    eq("Б вернули «Водка»: её цена на месте", g("Б_обратно"), [["ctg_price=220", "ctg_cost="], ДОБАВИТЬ])

    шапка("В. добавление")
    eq("В «Чай оператору» в форме включается", g("В_чай"), [True, True])
    eq("В пока идёт: «Добавляю…» выключена, второй запрос не уходит, «назад», категория и чай не нажимаются",
       g("В_идёт"), [["Добавляю… ·выкл"], 0, ["form"], "Водка", True, "Новая позиция"])
    eq("В тело запроса: название без лишних пробелов, цена числом, закупка с запятой, нормы только заполненные, чай, описание, кто",
       g("В_тело"), [["as", "cat", "cost", "desc", "name", "norms", "price", "rid", "tip"], "Stolichnaya Elit 1 ltr", "Водка", 220, 95.5,
                     {B1: 4, B5: 2}, True, "Водка премиум", "Тест Владелец", True, ["B1", "B2", "B3", "B4", "B5"], [B1, B2, B3, B4, B5]])
    eq("В итог: «Позиция добавлена», номер и категория, что записано, «Скрыта · нет фото», «Отменить» и «Готово»", g("В_итог"),
       [["Позиция добавлена", ""], "Stolichnaya Elit 1 ltr", "№ 127 · Водка",
        [["Продажа", "220"], ["Закупка", "95,50"], ["Норма", "B1 4 · B5 2"], ["Чай оператору", "50"], ["Витрина", "Скрыта · нет фото"]], True,
        ["Отменить", "Готово"], [], True, ["done"]])
    eq("В «Прайс» перечитан: строка № 127 стоит в списке, счёт позиций новый, каталог и оценка склада перечитаются",
       (g("В_прайс") or [None] * 7)[:4] + (g("В_прайс") or [None] * 7)[5:], [1, True, "127", "Stolichnaya Elit 1 ltr", False, None])
    eq("В под заголовком прайса — 127 позиций", str((g("В_прайс") or [""] * 5)[4]).startswith("127 позиций · закупка у "), True)
    st = g("В_сервер") or {}
    eq("В на сервере: позиция в каталоге, нормы и закупка записаны",
       (st.get("ids"), (st.get("items") or {}).get("p127", {}).get("name"), st.get("norms"), (st.get("cost") or {}).get("p127")),
       (["p127"], "Stolichnaya Elit 1 ltr", {f"p127/{B1}": 4, f"p127/{B5}": 2}, 95.5))

    шапка("Г. «Готово»")
    eq("Г «Готово»: слой уходит, новая строка докручена и подсвечена", g("Г_готово"), [[True, False], [], True, True])
    eq("Г слой закрыт; подсветка гаснет", [g("Г_закрыт"), g("Г_погасла")], [[[False, False], True], False])
    eq("Г следующая форма, пока грузится: скелет, подвала нет", g("Г_грузится"), [["Новая позиция", ""], True, ""])
    eq("Г следующая форма: № 128, запрошена заново, пустая, чай выключен, свой номер запроса", g("Г_новая"),
       [["Новая позиция", "№ 128"], 1, "|" * 8, False, 0, True, ДАЛЕЕ])
    eq("Г ушли из недописанной формы — слой закрылся", g("Г_ушли"), [False, []])
    eq("Г открыли снова — написанное на месте", g("Г_ждёт"), ["Half Written", "Виски", "300", ДОБАВИТЬ, 0])

    шапка("Д. «Отменить»")
    eq("Д позиция заведена", g("Д_заведена"), ["p128", "Позиция добавлена", ["p127", "p128"]])
    eq("Д вопрос с названием позиции", g("Д_вопрос"), ["Отменить добавление?", "Undo One", "Отменить добавление", ВОПРОС_НЕТ])
    eq("Д «Вернуться назад»: запроса нет, итог на месте", g("Д_передумал"), [None, 0, "Позиция добавлена", ["Отменить", "Готово"]])
    eq("Д пока отменяется: обе кнопки выключены, «назад» не уводит, вопрос закрыт", g("Д_идёт"),
       [["Отменяю… ·выкл", "Готово ·выкл"], ["done"], None])
    eq("Д отменено: запрос «убрать совсем», форма вернулась заполненной, номер запроса новый, слово об итоге, номер позиции прежний",
       g("Д_отменено"), [["p128", True, "Тест Владелец"], "Новая позиция", "Undo One", "Виски", "100", "40", "3", True, True,
                         ["Добавление отменено"], ДОБАВИТЬ, ["form"], "№ 128"])
    eq("Д на сервере её нет: ни в каталоге, ни в убранных, ни норм, ни закупки, ни строки прайса", g("Д_сервер"),
       [["p127"], [], [], None, False])
    eq("Д её уже внесли на склад: «Позицией уже пользуются», итог на месте, позиция в каталоге", g("Д_держат"),
       [True, ["Позицией уже пользуются"], "Позиция добавлена", ["Отменить", "Готово"], True])

    шапка("Е. отказы добавления")
    eq("Е такое название уже есть: слово, форма на месте с введённым", g("Е_есть"),
       [["Такая позиция уже есть"], "Новая позиция", ДОБАВИТЬ, "absolut  1 LTR", ["form"]])
    eq("Е сети нет: слово, форма на месте, позиция не заведена", g("Е_сети_нет"), [НЕ_УДАЛОСЬ, "Новая позиция", ДОБАВИТЬ, 2])
    eq("Е отказ сервера — его словом", [g("Е_отказ_сервера"), g("Е_нет_доступа")], [[["Цена от 1 до 100 000"], "Новая позиция"], ["Нет доступа"]])
    eq("Е повтор идёт тем же запросом и заводит позицию", g("Е_повтор"), [True, "Позиция добавлена", "Net Fail One"])
    eq("Е прайс перечитать не вышло — строки пока нет; через 1,6 с перечитан сам", [g("Е_прайс_сбой"), g("Е_прайс_повтор")],
       [["p129", False], True])

    шапка("З. фото в форме")
    eq("З строка «Фото» открывает выбор снимка", g("З_выбор"), [1, "Фото нет"])
    eq("З снимок 1200×1600: квадрат по центру в 900, качество 0,86, «Фото выбрано», в строке картинка", g("З_снимок"),
       [[0, 200, 1200, 1200, 0, 0, 900, 900], [86], "Фото выбрано", "data:image/jpeg;base64,", True])
    eq("З большой снимок ужимается сильнее, пока не уложится", g("З_большой"), [[86, 74, 62], True])
    eq("З не читается файл или картинка — слово, прежний снимок на месте; ничего не выбрали — тишина", g("З_негодные"),
       [["Не смогли прочитать снимок"]] * 3 + [[], True])
    eq("З добавлена с фото: снимок ушёл в запросе, «Витрина · Показана», файл лежит на сервере", g("З_добавлена"),
       ["data:image/jpeg;base64,", ["Витрина", "Показана"], False, True, 1])

    шапка("И. страница позиции")
    eq("И сразу — шапка из строки прайса и скелет, подвала и кнопок нет; запрос — по id", g("И_сразу"),
       [[True, True], [ИМЯ("p1"), НОМЕР("p1")], True, ["Единица", "Продажа", "Витрина"], 1, "", False, {"id": "p1"}])
    eq("И позиция: снимок с сервера, «Заменить фото», строки, чай, «Убрать из каталога»", g("И_позиция"),
       [[ИМЯ("p1"), НОМЕР("p1")], True, "Заменить фото", True,
        [["Единица", "бутылка"], ["Продажа", ЦЕНА("p1")], ["Витрина", "Показана"]], "Чай оператору 50", ЧАЙ_P1, False,
        ["Убрать из каталога"], True])
    eq("И «назад» со страницы позиции — в «Прайс»", g("И_назад"), [[False, False], []])
    eq("И позиция без фото: «Нет фото», «Добавить фото» главной кнопкой, «Скрыта · нет фото», чай включён", g("И_без_фото"),
       [["Stolichnaya Elit 1 ltr", "№ 127 · Водка"], "Нет фото", "Добавить фото", True,
        [["Единица", "бутылка"], ["Продажа", "220"], ["Витрина", "Скрыта · нет фото"]], True, True, ["Убрать из каталога"]])
    eq("И сбой загрузки: картинка «Не удалось загрузить» с повтором, шапка на месте, подвала нет", g("И_сбой"),
       [[ИМЯ("p5"), НОМЕР("p5")], "Не удалось загрузить", "ctgPosLoad()", ""])
    eq("И повтор загрузил страницу", g("И_повтор"), [False, ["Убрать из каталога"]])
    eq("И позицию держат: причины строками, кнопки «Убрать» нет, фото и чай доступны", g("И_держат"),
       ["Убрать из каталога нельзя", [["B2 · остаток", "1"], ["B5 · остаток", "3"], ["Заказы в работе", "1"]], "", True, True])

    eq("И приз турнира — своей строкой", g("И_приз"), [[["Приз турнира", "да"]], ""])

    шапка("К. чай оператору")
    eq("К нажали: переключатель сразу, второй раз, пока идёт, — не шлём", g("К_идёт"), [True, False, 1, False])
    eq("К снят: запрос, каталог без ставки, без слова", g("К_снят"), [{"id": "p127", "on": False}, False, None, [], False])
    eq("К поставлен: ставка в каталоге", g("К_поставлен"), [{"id": "p127", "on": True}, True, 50])
    eq("К отказ: переключатель вернулся, слово, каталог прежний", g("К_отказ"), [True, НЕ_УДАЛОСЬ, 50])
    eq("К сети нет: то же", g("К_сети_нет"), [True, НЕ_УДАЛОСЬ])

    шапка("Л. фото на странице позиции")
    eq("Л выбрали снимок: «Сохраняю…» выключена, второй выбор не открывается, запрос один, квадрат по центру", g("Л_идёт"),
       [1, "Сохраняю…", True, 0, [100, 0, 800, 800, 0, 0, 900, 900]])
    eq("Л сохранено: снимок с сервера, «Заменить фото», слово, «Витрина · Показана»", g("Л_сохранено"),
       ["p127", "data:image/jpeg;base64,", True, True, "Заменить фото", True, ["Фото сохранено"], ["Витрина", "Показана"], False])
    eq("Л отказ: слово, прежний снимок, кнопка снова работает", g("Л_отказ"), [["Не смогли прочитать снимок"], True, "Заменить фото", False])
    eq("Л слишком большой — своим словом", g("Л_велик"), ["Снимок слишком большой"])

    шапка("М. убрать из каталога")
    eq("М вопрос с названием позиции", g("М_вопрос"), ["Убрать из каталога?", "Stolichnaya Elit 1 ltr", "Убрать", ВОПРОС_НЕТ])
    eq("М «Вернуться назад»: запроса нет", g("М_передумал"), [None, 0, ["Убрать из каталога"], ["pos:p127"]])
    eq("М пока убирается: «Убираю…» выключена, «назад» и чай не нажимаются", g("М_идёт"), [["Убираю… ·выкл"], ["pos:p127"], 0])
    eq("М убрана: запрос без «совсем», слово, страница убранной — день, без фото и чая, «Удалить совсем» и «Вернуть в каталог»",
       g("М_убрана"), [["p127", True, "Тест Владелец"], ["Убрана из каталога"], ["apos:p127"], ["Stolichnaya Elit 1 ltr", "№ 127 · Водка"],
                       [["Единица", "бутылка"], ["Продажа", "220"], ["Убрана", "1 дек"]], False, False, False,
                       ["Удалить совсем", "Вернуть в каталог"], True, True])
    eq("М «Прайс» перечитан: строки нет, «Убранные · 1» — последней в списке",
       (g("М_прайс") or [None] * 6)[:5], [1, False, "Убранные 1", True, "ctgArchive()"])
    eq("М под заголовком прайса — на одну позицию меньше", str((g("М_прайс") or [""] * 6)[5]).startswith("129 позиций"), True)
    eq("М на сервере: в каталоге нет, в убранных есть", g("М_сервер"), [False, ["p127"]])
    eq("М «назад» со страницы убранной — в «Прайс»", g("М_назад"), [[False, False], []])
    eq("М позицию заняли, пока страница была открыта: «Убрать нельзя», причина строкой, кнопки больше нет, позиция в прайсе",
       g("М_заняли"), [["Убрать нельзя"], [["B3 · остаток", "1,5"]], "", ["pos:p6"], True])
    eq("М сети нет: слово, кнопка на месте", g("М_сети_нет"), [НЕ_УДАЛОСЬ, ["Убрать из каталога"], ["pos:p6"]])

    шапка("Н. «Убранные»")
    eq("Н пока грузится: заголовок без счёта, скелет строк, подвала нет", g("Н_загрузка"), [[True, True], ["Убранные", ""], 3, ""])
    eq("Н список: счёт под заголовком, строка — номер, название, «категория · день», ведёт на страницу убранной", g("Н_список"),
       [["Убранные", "1 позиция"], [["127", "Stolichnaya Elit 1 ltr", "Водка · 1 дек", "ctgApos('p127')"]], ""])
    eq("Н страница убранной — из списка, без нового запроса", g("Н_убранная"),
       [["arch", "apos:p127"], ["Stolichnaya Elit 1 ltr", "№ 127 · Водка"], [["Единица", "бутылка"], ["Продажа", "220"], ["Убрана", "1 дек"]],
        ["Удалить совсем", "Вернуть в каталог"], 0])
    eq("Н пока возвращается: кнопки выключены, «назад» не уводит", g("Н_идёт"),
       [["Удалить совсем ·выкл", "Вернуть в каталог ·выкл"], ["arch", "apos:p127"]])
    eq("Н возвращена: слово, страница позиции с «Убрать из каталога», прайс перечитан, «Убранных» в нём нет", g("Н_возвращена"),
       [{"id": "p127"}, ["Возвращена в каталог"], ["arch", "pos:p127"], ["Stolichnaya Elit 1 ltr", "№ 127 · Водка"], ["Убрать из каталога"],
        ["Витрина", "Показана"], 1, True, False, []])
    eq("Н «назад» — к списку убранных: прежнего списка нет, скелет", g("Н_назад_сразу"), [["arch"], ["Убранные", ""], [None, None, None]])
    eq("Н список перечитан и пуст", g("Н_назад_к_списку"), [["arch"], ["Убранные", "0 позиций"], "Убранных нет", 0])
    eq("Н «назад» — в «Прайс»: возвращённая строка докручена и подсвечена", g("Н_назад_в_прайс"), [False, [], True, True])
    eq("Н «Удалить совсем»: вопрос", g("Н_вопрос"), ["Удалить совсем?", "Stolichnaya Elit 1 ltr", "Удалить", ВОПРОС_НЕТ])
    eq("Н «Вернуться назад»: запроса нет", g("Н_передумал"), [0, ["Удалить совсем", "Вернуть в каталог"]])
    eq("Н пока удаляется — кнопки выключены", g("Н_удаляю"), ["Удалить совсем ·выкл", "Вернуть в каталог ·выкл"])
    eq("Н удалена: слово, слой закрыт, на сервере её нет нигде, «Убранных» и строки в прайсе нет", g("Н_удалена"),
       [{"id": "p127"}, ["Удалена"], False, [], False, [], False, False])
    eq("Н позицией пользовались: «Удалить совсем» нет, только «Вернуть в каталог»", g("Н_пользовались"),
       [["Вернуть в каталог"], ["Убрана из каталога"]])
    eq("Н след появился, пока страница открыта: «Позицией пользовались», кнопка «Удалить совсем» ушла, позиция в убранных",
       g("Н_гонка"), [["Удалить совсем", "Вернуть в каталог"], ["Убрана из каталога", "Позицией пользовались"], ["Вернуть в каталог"],
                      ["apos:p130"], True])
    eq("Н название убранной при добавлении — «есть в убранных»", g("Н_имя_убранной"), [["Такая позиция есть в убранных"], "Новая позиция"])
    eq("Н сбой списка: в прайсе «Убранные · 2», на странице — «Не удалось загрузить» с повтором", g("Н_сбой"),
       ["Убранные 2", ["Убранные", ""], "Не удалось загрузить", "ctgArchLoad()"])
    eq("Н повтор, пока грузится: скелет вместо картинки сбоя", g("Н_повтор_идёт"), [False, 3])
    eq("Н повтор загрузил: две позиции, убранная позже — сверху", g("Н_после_сбоя"), [["Убранные", "2 позиции"], ["Photo One", "Net Fail One"]])
    eq("Н возврату мешает позиция с тем же названием — слово, кнопки на месте", g("Н_возврат_отказ"),
       [["Такая позиция уже есть"], ["Вернуть в каталог"], ["arch", "apos:p130"]])

    шапка("Р. убранной в списке уже нет")
    eq("Р позицию убрали, а в убранных её нет: слово об итоге, страница ушла в «Прайс»", g("Р_нет_в_убранных"),
       [["Убрана из каталога"], [], False])

    шапка("О. «назад» — ровно на шаг")
    eq("О убранная → список → «Прайс»", (g("О_убранные") or [None] * 4)[1:], [[["arch"], "Убранные"], [[], [True, False]], [False, False]])
    eq("О на странице убранной стопка — список и она", len((g("О_убранные") or [[]])[0]), 2)
    eq("О позиция → «Прайс»: слой состава закрыт, прайс открыт", g("О_позиция"), [[], [False, False], True])
    eq("О «Прайс» открыли заново: кнопка и «Убранные» на месте", g("О_прайс_снова"), [ДОБАВИТЬ, "Убранные 3"])
    eq("О «Прайс» закрыли", g("О_прайс_закрыт"), [False, False])


# Настоящий поиск клиентской страницы: синонимы и счёт совпадений.
ПОИСК = r"""
const h = require('fs').readFileSync(0, 'utf8'), a = h.indexOf('const SEARCH_RU={'), b = h.indexOf('function onSearch(val){');
if(a < 0 || b < a) throw new Error('блок поиска не найден');
require('vm').runInThisContext(h.slice(a, b).replace(/^const /gm, 'var '));
const поз = (id, name, cat) => ({id, name, nameE: name, cat: cat || '', catE: '', desc: '', descE: ''});
const новые = Array.from({length: 74}, (_, i) => поз('p' + (127 + i), 'Zq 0.5'));
const слова = Object.entries(SEARCH_RU).flatMap(([k, v]) => [k].concat(v.split(' ')));
const чужие = слова.concat(['мальбек', 'whispering angel', 'дростди хоф']).filter(q => srchList(новые, q).length);
console.log(JSON.stringify({слов: слова.length, чужие, своя: ['peroni', 'перони', 'пер'].map(q => srchList(новые.concat([поз('p201', 'Peroni 0.33 bottle', 'Пиво')]), q).map(p => p.id).join())}));
"""


def разметка():
    """П. Что видно без запуска: слой, стили, витрина клиента."""
    шапка("П. разметка и стили")
    src = open(СТРАНИЦА, encoding="utf-8").read()
    i, j = src.find('<div class="pg-ov" id="oprOv">'), src.find('<div class="pg-ov" id="ctgOv">')
    eq("П слой состава — один и стоит сразу за слоем «Прайса»", (src.count('id="ctgOv"'), 0 < i < j, j - i < 1600), (1, True, True))
    сл = src[j:j + 1400]
    eq("П в слое: «назад» шагом, заголовок, лента, подвал и скрытый выбор снимка",
       [x in сл for x in ('onclick="ctgBack()"', 'id="ctgTtl"', 'id="ctgSub"', 'class="stk-mid" id="ctgMid"', 'class="ctg-dock" id="ctgFoot"',
                          '<input type="file" id="ctgFile" accept="image/*" style="display:none" onchange="ctgShot(this)">')], [True] * 6)
    eq("П кнопка «Добавить позицию» — в слое «Прайса», своим подвалом", 'id="ctgDock"' in src[i:j] and src.count('id="ctgDock"') == 1, True)
    a, z = src.find("/* ── Состав каталога из «Прайса»"), src.find("/* Шапка раздела «Клиенты» */")
    css = src[a:z] if 0 < a < z else ""
    eq("П стили состава — одним блоком", bool(css) and len(css) < 20000, True)
    eq("П подвал с кнопкой прячется под клавиатурой", "html.kb .ctg-dock{display:none}" in css, True)
    eq("П вопрос встаёт над слоем", ("#ctgOv.show ~ .pin-back.ask{z-index:211}" in css, "#ctgOv.show ~ .pin-pop.crw-ask{z-index:212}" in css),
       (True, True))
    правила = dict(re.findall(r"(\.ctg-(?:go|b2|rm))\{([^}]*)\}", css))
    eq("П кнопки сплошные: у каждой свой фон без прозрачности", {k: bool(re.search(r"background:(?!transparent)[^;]*", v))
                                                                and "rgba(" not in re.search(r"background:([^;]*)", v).group(1)
                                                                for k, v in правила.items()},
       {".ctg-go": True, ".ctg-b2": True, ".ctg-rm": True})
    eq("П парные кнопки — одной ширины", bool(re.search(r"\.ctg-pair\s*>\s*\*\{[^}]*flex:1 1 0", css)), True)
    a, z = src.find("\n// ── Состав каталога из «Прайса» ──"), src.find("\nfunction ordSearch(v){")
    js = src[a:z] if 0 < a < z else ""
    эмодзи = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]")
    eq("П в стилях и коде экранов нет эмодзи", (bool(js), эмодзи.findall(css + js)), (True, []))
    eq("П названия в обработчики нажатий не подставляются — только id", re.findall(r"onclick=\"[^\"]*\$\{escS\((?!r\.id|d\.id)[^)]*\)", js), [])
    кл = open(КЛИЕНТ, encoding="utf-8").read()
    eq("П витрина клиента не берёт позиции без фото", кл.count("P=(await r.json()).filter(p=>p&&p.img);"), 1)
    r = subprocess.run(["node", "-e", ПОИСК], input=кл, capture_output=True, text=True, timeout=120)
    о = json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else {"сбой": (r.stderr or "")[-300:]}
    eq("П поиск клиента: новые позиции не всплывают по чужим словам", (о.get("сбой"), о.get("слов", 0) > 150, о.get("чужие")), (None, True, []))
    eq("П поиск клиента: новая позиция находится по названию — латиницей и кириллицей", о.get("своя"), ["p201"] * 3)


# ── С. чуткость ───────────────────────────────────────────────────────────────
# (имя, что, на что) — испорченное правило страницы. Поймана — только провалом пункта.
ПОРЧИ = (
    ("кнопка «Добавить позицию» есть и у старшего", "function ctgCan(){ return !!(OPR.d && OPR.d.catalog && OPR.d.catalog.can); }",
     "function ctgCan(){ return true; }"),
    ("кнопки «Добавить позицию» нет", "? `<button class=\"ctg-go\" onclick=\"ctgNew()\">${CTG_IC.plus}<span>Добавить позицию</span></button>` : '';",
     "? '' : '';"),
    ("строка прайса не ведёт на страницу позиции", "<div class=\"oprx-h${can ? ' go' : ''}\"${can ? ` onclick=\"ctgPos('${escS(r.id)}')\"` : ''}>",
     "<div class=\"oprx-h${can ? ' go' : ''}\">"),
    ("«Убранные» не выводятся в прайсе", "    ${ctgArchEntry()}`;", "    `;"),
    ("форма не грузит категории заново", "    CTG.f = null; CTG.meta = null;        // следующей позиции — чистая форма и свой номер",
     "    CTG.f = null;"),
    ("следующая форма остаётся заполненной", "    CTG.f = null; CTG.meta = null;        // следующей позиции — чистая форма и свой номер",
     "    CTG.meta = null;"),
    ("при повторе загрузки формы остаётся картинка сбоя", "  document.getElementById('ctgMid').innerHTML = ctgSkel(5);\n  document.getElementById('ctgFoot').innerHTML = '';\n  let m;",
     "  let m;"),
    ("сбой формы — пустой экран", "    if(ctgTop() === t) document.getElementById('ctgMid').innerHTML = loadFail('ctgFormLoad()');", ""),
    ("после сбоя прайс сам не перечитывается", "  catch(e){ if(n < 2) setTimeout(() => ctgPricesReload(n + 1), 1600); return; }", "  catch(e){ return; }"),
    ("убранной в списке нет — страница остаётся", "      if(!p.d){ if(ctgTop() === t) ctgBack(); return; }       // её уже вернули или удалили",
     "      if(!p.d){ return; }"),
    ("кнопка всегда «Добавить позицию»", "      CTG.busy ? 'Добавляю…' : st && !st[1] ? 'Далее' : 'Добавить позицию'}</button>`;",
     "      CTG.busy ? 'Добавляю…' : 'Добавить позицию'}</button>`;"),
    ("кнопка не меняется по мере ввода", "  if(b && !CTG.busy) b.textContent = st && !st[1] ? 'Далее' : 'Добавить позицию';", ""),
    ("пустое поле не получает курсор", "      if(/^(INPUT|TEXTAREA)$/.test(el.tagName)){ try{ el.focus(); }catch(e){} }", ""),
    ("пустое поле не отмечается", "      el.classList.add('bad');\n      try{ el.scrollIntoView({block: 'center', behavior: 'smooth'}); }catch(e){}",
     "      try{ el.scrollIntoView({block: 'center', behavior: 'smooth'}); }catch(e){}"),
    ("о негодном значении молчим", "    if(st[1]) _toast(st[1]);", ""),
    ("отметка поля не снимается при вводе", "  CTG.f[k] = el.value;\n  el.classList.remove('bad');", "  CTG.f[k] = el.value;"),
    ("категория не обязательна", "  if(!f.cat) return ['ctgCatCard', ''];", ""),
    ("цена не проверяется", "    if(!(v >= 1 && v <= 100000)) return ['ctg_' + k, CTG_ERR.bad_price];", ""),
    ("цена дробью проходит", "function ctgInt(v){ const s = String(v == null ? '' : v).replace(/\\s/g, ''); return /^\\d+$/.test(s) ? parseInt(s, 10) : NaN; }",
     "function ctgInt(v){ const s = String(v == null ? '' : v).replace(/\\s/g, ''); return parseInt(s, 10); }"),
    ("закупка не проверяется", "    if(!(c > 0 && c <= 100000)) return ['ctg_cost', CTG_ERR.bad_cost];", ""),
    ("норма не проверяется", "if(!(n >= 0 && n <= 9999)) return ['ctgNorm_' + d.id, CTG_ERR.bad_norm];", ""),
    ("название не проверяется", "  if(!ctgNameOk(f.name)) return ['ctgName', CTG_ERR.bad_name];", ""),
    ("описание с тегом проходит", "  if(/[<>]/.test(f.desc || '')) return ['ctgDesc', CTG_ERR.bad_desc];", ""),
    ("у пива одна цена", "  for(const k of (ctgBeer() ? ['p12', 'p24'] : ['price'])){", "  for(const k of (ctgBeer() ? ['p12'] : ['price'])){"),
    ("у пива поля как у бутылки", "  return `<div class=\"ctg-cols\">${beer\n", "  return `<div class=\"ctg-cols\">${false\n"),
    ("смена категории не перерисовывает цены", "  document.getElementById('ctgPrCard').innerHTML = ctgPrices();\n", ""),
    ("отметка категории не снимается", "  document.getElementById('ctgCatCard').classList.remove('bad');\n", ""),
    ("чай в форме не переключается", "  CTG.f.tip = !CTG.f.tip;\n  document.getElementById('ctgTipRow').classList.toggle('on', CTG.f.tip);",
     "  document.getElementById('ctgTipRow').classList.toggle('on', CTG.f.tip);"),
    ("название уходит с лишними пробелами", "  const body = {rid: f.rid, name: ctgNameOf(f.name), cat: f.cat, tip: !!f.tip,",
     "  const body = {rid: f.rid, name: f.name, cat: f.cat, tip: !!f.tip,"),
    ("номер запроса не шлётся", "  const body = {rid: f.rid, name: ctgNameOf(f.name), cat: f.cat, tip: !!f.tip,",
     "  const body = {name: ctgNameOf(f.name), cat: f.cat, tip: !!f.tip,"),
    ("закупка не шлётся", "  if(String(f.cost || '').trim()) body.cost = ctgDec(f.cost);", ""),
    ("закупка с запятой не читается", "  const s = String(v == null ? '' : v).replace(/\\s/g, '').replace(',', '.');",
     "  const s = String(v == null ? '' : v).replace(/\\s/g, '');"),
    ("нормы не шлются", "    if(raw) norms[d.id] = ctgDec(raw);", ""),
    ("снимок не шлётся", "  if(f.photo) body.photo = f.photo;", ""),
    ("чай уходит всегда выключенным", "cat: f.cat, tip: !!f.tip,", "cat: f.cat, tip: false,"),
    ("пока добавляется, кнопка работает", "async function ctgSubmit(){\n  if(CTG.busy) return;", "async function ctgSubmit(){"),
    ("пока идёт запрос, «назад» уводит", "function ctgBack(){\n  if(CTG.busy) return;", "function ctgBack(){"),
    ("пока идёт запрос, категория меняется", "  const c = CTG.meta.cats[i]; if(!c || CTG.busy) return;", "  const c = CTG.meta.cats[i]; if(!c) return;"),
    ("пока идёт запрос, чай в форме переключается", "function ctgTipForm(){\n  if(CTG.busy) return;", "function ctgTipForm(){"),
    ("после добавления прайс не перечитывается", "    ctgChanged(res.item.id);", "    CTG.flash = res.item.id;"),
    ("новая строка не подсвечивается", "    ctgChanged(res.item.id);", "    ctgChanged();"),
    ("подсветка не гаснет", "  setTimeout(() => row.classList.remove('ctg-new'), 1900);", ""),
    ("итог не показывает закупку", "      ${ctgRow(beer ? 'Закупка за коробку' : 'Закупка', d.res.cost != null ? fmtP(d.res.cost) : '—')}", ""),
    ("итог не показывает нормы", "      ${ctgRow('Норма', norms || '—')}", ""),
    ("без фото итог говорит «Показана»", "  return !it.img ? 'Скрыта · нет фото' : it.stock === false ? 'Показана · нет в наличии' : 'Показана';",
     "  return it.stock === false ? 'Показана · нет в наличии' : 'Показана';"),
    ("«Отменить» без вопроса", "  if(!await askDialog('Отменить добавление?', d.res.item.name, 'Отменить добавление', 'Вернуться назад', 'bad')) return;\n", ""),
    ("«Отменить» убирает в архив, а не совсем", "{method: 'POST', body: {id: d.res.item.id, purge: true, as: _meName()}});",
     "{method: 'POST', body: {id: d.res.item.id, as: _meName()}});"),
    ("после отмены форма пустая", "    CTG.f = Object.assign(d.f, {rid: ctgBlank().rid});", "    CTG.f = ctgBlank();"),
    ("после отмены номер запроса прежний", "    CTG.f = Object.assign(d.f, {rid: ctgBlank().rid});", "    CTG.f = d.f;"),
    ("об отмене молчим", "    _toast('Добавление отменено');", ""),
    ("отказ отмены — без слова", "    _toast(ctgErr(e) === 'busy' ? 'Позицией уже пользуются' : 'Не удалось — попробуйте ещё раз');", ""),
    ("недописанная форма не ждёт", "  if(!CTG.f) CTG.f = ctgBlank();          // недописанная форма ждёт, пока STAR открыт", "  CTG.f = ctgBlank();"),
    ("«уже есть» — общим словом", "    _toast(p.error === 'exists' ? (p.where === 'archive' ? 'Такая позиция есть в убранных' : 'Такая позиция уже есть')\n           : CTG_ERR[p.error] || 'Не удалось — попробуйте ещё раз');",
     "    _toast(CTG_ERR[p.error] || 'Не удалось — попробуйте ещё раз');"),
    ("«есть в убранных» не отличается", "p.where === 'archive' ? 'Такая позиция есть в убранных' : 'Такая позиция уже есть'", "'Такая позиция уже есть'"),
    ("после отказа кнопка остаётся «Добавляю…»", "    if(ctgTop() === t) ctgFormFoot();\n  }\n}", "  }\n}"),
    ("снимок не режется квадратом по центру", "    g.drawImage(img, (img.width - side) / 2, (img.height - side) / 2, side, side, 0, 0, CTG_PX, CTG_PX);",
     "    g.drawImage(img, 0, 0, img.width, img.height, 0, 0, CTG_PX, CTG_PX);"),
    ("большой снимок не ужимается", "    while(url.length > 1300000 && q > .5){ q -= .12; url = c.toDataURL('image/jpeg', q); }", ""),
    ("о негодном снимке молчим", "  const bad = () => _toast(CTG_ERR.bad_photo);", "  const bad = () => {};"),
    ("строка «Фото» не обновляется", "    if(row) row.innerHTML = ctgPhLine();", ""),
    ("шапка позиции ждёт загрузки", "    const row = (arch ? ((CTG.arch || {}).rows || []) : (OPR.rows || [])).find(r => r.id === t.id) || had || null;",
     "    const row = (arch ? ((CTG.arch || {}).rows || []) : []).find(r => r.id === t.id) || had || null;"),
    ("сбой позиции — пустой экран", "    mid.innerHTML = loadFail('ctgPosLoad()');", "    mid.innerHTML = '';"),
    ("сбой позиции — без повтора", "    mid.innerHTML = loadFail('ctgPosLoad()');", "    mid.innerHTML = loadFail();"),
    ("при причинах кнопка «Убрать» остаётся", "  foot.innerHTML = (d.blocks || []).length ? ''\n    : `<button", "  foot.innerHTML = false ? ''\n    : `<button"),
    ("приз турнира — без своих слов", "  prize: () => ['Приз турнира', 'да'],\n", ""),
    ("витрина клиента берёт позиции без фото", "P=(await r.json()).filter(p=>p&&p.img);", "P=await r.json();", КЛИЕНТ),
    ("чужое слово поднимает новую позицию", "beer:'пивко',", "beer:'пивко',zq:'шато',", КЛИЕНТ),
    ("поиск клиента не читает кириллицу", ".replace(/[а-я]/g,c=>SRCH_LAT[c])", "", КЛИЕНТ),
    ("причины не показываются", "    ${blocks.length ? `<div class=\"ctg-card ctg-rows ctg-hold\" id=\"ctgHold\">", "    ${false ? `<div class=\"ctg-card ctg-rows ctg-hold\" id=\"ctgHold\">"),
    ("у остатка нет кода района", "  stock: b => [`${escS(b.code || b.name || '')} · остаток`, fmtQty(b.qty)],", "  stock: b => ['Остаток', fmtQty(b.qty)],"),
    ("без фото кнопка «Заменить фото»", "${p.phBusy ? 'Сохраняю…' : img ? 'Заменить фото' : 'Добавить фото'}</button>`}", "${p.phBusy ? 'Сохраняю…' : 'Заменить фото'}</button>`}"),
    ("чай на странице шлёт прежнее значение", "    await ownerApi.ownerFetch('/api/owner/catalog/edit/tip', {method: 'POST', body: {id: p.id, on}});",
     "    await ownerApi.ownerFetch('/api/owner/catalog/edit/tip', {method: 'POST', body: {id: p.id, on: !on}});"),
    ("чай: пока идёт запрос, шлём второй", "  if(!p || !p.d || p.arch || p.tipBusy || CTG.busy) return;", "  if(!p || !p.d || p.arch || CTG.busy) return;"),
    ("чай: отказ не откатывает переключатель", "    if(r2 && CTG.pos === p) r2.classList.toggle('on', !on);", ""),
    ("чай: отказ без слова", "    p.d.tip = !on;\n    _toast(CTG_ERR[ctgErr(e)] || 'Не удалось — попробуйте ещё раз');", "    p.d.tip = !on;"),
    ("чай нажимается, пока позицию убирают", "  if(!p || !p.d || p.arch || p.tipBusy || CTG.busy) return;", "  if(!p || !p.d || p.arch || p.tipBusy) return;"),
    ("фото: пока сохраняется, выбор открыт", "  if(!t || CTG.busy || (t.v === 'pos' && (!CTG.pos || !CTG.pos.d || CTG.pos.phBusy))) return;",
     "  if(!t || CTG.busy || (t.v === 'pos' && (!CTG.pos || !CTG.pos.d))) return;"),
    ("фото: сохранённый снимок не показывается", "    p.d.img = r.img;", ""),
    ("фото: об итоге молчим", "    _toast('Фото сохранено');", ""),
    ("фото: отказ без слова", "  }catch(e){ _toast(CTG_ERR[ctgErr(e)] || 'Не удалось — попробуйте ещё раз'); }\n  p.phBusy = false;", "  }catch(e){}\n  p.phBusy = false;"),
    ("фото: после отказа кнопка выключена", "  p.phBusy = false;\n  if(ctgTop() === t && CTG.pos === p) ctgPosDraw();", "  if(ctgTop() === t && CTG.pos === p) ctgPosDraw();"),
    ("«Убрать» без вопроса", "  if(!await askDialog('Убрать из каталога?', p.d.name, 'Убрать', 'Вернуться назад', 'bad')) return;\n", ""),
    ("после убирания остаёмся на странице позиции", "    if(ctgTop() === t) ctgSwap('apos', p.id);        // там же — «Вернуть в каталог»", ""),
    ("после убирания прайс не перечитывается", "    CTG.busy = false; CTG.arch = null;\n    ctgChanged();\n    _toast('Убрана из каталога');",
     "    CTG.busy = false; CTG.arch = null;\n    _toast('Убрана из каталога');"),
    ("об убирании молчим", "    _toast('Убрана из каталога');", ""),
    ("отказ «держат» не показывает причины", "    if(pl.error === 'busy'){ p.d.blocks = pl.blocks || [{k: 'unknown'}]; _toast('Убрать нельзя'); }",
     "    if(pl.error === 'busy'){ _toast('Убрать нельзя'); }"),
    ("отказ «держат» без слова", "p.d.blocks = pl.blocks || [{k: 'unknown'}]; _toast('Убрать нельзя'); }", "p.d.blocks = pl.blocks || [{k: 'unknown'}]; }"),
    ("у убранной есть «Убрать из каталога»", "  if(p.arch){\n    foot.innerHTML = `<div class=\"ctg-pair\">", "  if(false){\n    foot.innerHTML = `<div class=\"ctg-pair\">"),
    ("«Удалить совсем» есть у всякой убранной", "      ${d.clean ? `<button class=\"ctg-rm\" onclick=\"ctgPurge()\"${off}>Удалить совсем</button>` : ''}",
     "      ${true ? `<button class=\"ctg-rm\" onclick=\"ctgPurge()\"${off}>Удалить совсем</button>` : ''}"),
    ("у убранной нет дня", "      ${p.arch ? ctgRow('Убрана', d ? escS(ctgDay(d.at)) || '—' : sk)", "      ${p.arch ? ctgRow('Убрана', '—')"),
    ("убранная открывается новым запросом", "d: arch && row && row.at ? row : null, fail: false", "d: null, fail: false"),
    ("после возврата остаёмся на странице убранной", "    if(ctgTop() === t) ctgSwap('pos', p.id);", ""),
    ("после возврата прайс не перечитывается", "    ctgChanged(p.id);\n    _toast('Возвращена в каталог');", "    _toast('Возвращена в каталог');"),
    ("возвращённая строка не подсвечивается", "    ctgChanged(p.id);\n    _toast('Возвращена в каталог');", "    ctgChanged();\n    _toast('Возвращена в каталог');"),
    ("после возврата список убранных старый", "    CTG.busy = false; CTG.arch = null;\n    ctgChanged(p.id);", "    CTG.busy = false;\n    ctgChanged(p.id);"),
    ("о возврате молчим", "    _toast('Возвращена в каталог');", ""),
    ("отказ возврата — общим словом", "    _toast(ctgErr(e) === 'exists' ? 'Такая позиция уже есть' : CTG_ERR[ctgErr(e)] || 'Не удалось — попробуйте ещё раз');",
     "    _toast('Не удалось — попробуйте ещё раз');"),
    ("«Удалить совсем» без вопроса", "  if(!await askDialog('Удалить совсем?', p.d.name, 'Удалить', 'Вернуться назад', 'bad')) return;\n", ""),
    ("после удаления остаёмся на странице", "    _toast('Удалена');\n    ctgBuzz('ok');\n    if(ctgTop() === t) ctgBack();", "    _toast('Удалена');\n    ctgBuzz('ok');"),
    ("отказ «пользовались» оставляет кнопку", "    if(ctgErr(e) === 'used'){ p.d.clean = false; _toast('Позицией пользовались'); }",
     "    if(ctgErr(e) === 'used'){ _toast('Позицией пользовались'); }"),
    ("при повторе списка убранных остаётся картинка сбоя", "  if(!CTG.arch) ctgArchDraw();\n  try{ CTG.arch = await", "  try{ CTG.arch = await"),
    ("сбой списка — пустой экран", "  if(CTG.archFail && !a){ mid.innerHTML = loadFail('ctgArchLoad()'); return; }", "  if(CTG.archFail && !a){ mid.innerHTML = ''; return; }"),
    ("пустой список без слова", "    : '<div class=\"opr-none\">Убранных нет</div>';", "    : '';"),
    ("строка убранных без дня", "<i>${escS(r.cat)}${ctgDay(r.at) ? ' · ' + escS(ctgDay(r.at)) : ''}</i>", "<i>${escS(r.cat)}</i>"),
    ("счёта убранных под заголовком нет", "  _setText('ctgSub', a ? `${rows.length} ${pluralize(rows.length, 'позиция', 'позиции', 'позиций')}` : '');", "  _setText('ctgSub', '');"),
    ("«назад» закрывает весь слой", "  CTG.stack.pop();\n  if(!CTG.stack.length){ ctgClose(); return; }", "  CTG.stack = [];\n  if(!CTG.stack.length){ ctgClose(); return; }"),
    ("слой не закрывается", "  setTimeout(() => { if(!CTG.stack.length) ov.classList.remove('show'); }, 260);", ""),
    ("кнопка «Добавить позицию» остаётся при новой загрузке прайса у другого человека", "  document.getElementById('ctgDock').innerHTML = '';\n  let d;", "  let d;"),
    ("вопрос рисуется под слоем", "#ctgOv.show ~ .pin-pop.crw-ask{z-index:212}", "#ctgOv.show ~ .pin-pop.crw-ask{z-index:112}"),
    ("кнопка не прячется под клавиатурой", "html.kb .ctg-dock{display:none}", "html.kb .ctg-dock{display:flex}"),
)


СБОИ = []                       # чем оборвался сценарий — к ответу тихого прогона


async def прогон():
    async with Стенд() as м:
        R, беда = await узел(м)
    if R is None:
        eq("сценарий исполнился", беда, "")
        СБОИ.append(беда[-400:])
        return
    СБОИ.extend(R["СБОЙ"])
    проверить(R)
    разметка()


СЦЕНАРНЫЕ = ("сценарий исполнился", "сценарий прошёл без падений", "сценарий: каждое нажатие попало в свою кнопку")


def _процесс(**env):
    r = subprocess.run([sys.executable, os.path.abspath(__file__)], capture_output=True, text=True, timeout=600,
                       env={**os.environ, **env})
    try:
        return json.loads(r.stdout.splitlines()[-1])
    except (IndexError, ValueError):
        return {"пунктов": 0, "провалы": [f"упал: процесс кончился без ответа: {(r.stderr or r.stdout)[-300:]}"]}


def _испорченный(папка, порча):
    имя, было, стало, *где = порча                       # четвёртым — КЛИЕНТ: порча клиентской страницы
    txt = open(где[0] if где else СТРАНИЦА, encoding="utf-8").read()
    if txt.count(было) != 1:
        return имя, None, f"образец встречается {txt.count(было)} раз"
    f = tempfile.mkstemp(dir=папка, suffix=".html")[1]
    open(f, "w", encoding="utf-8").write(txt.replace(было, стало))
    return имя, _процесс(CATALOG_PAGE_QUIET="1", **{"AMBAR_CLIENT_PAGE" if где else "AMBAR_OWNER_PAGE": f}), ""


def порчи():
    шапка(f"С. чуткость: {len(ПОРЧИ)} порч, долями по {ДОЛЕЙ}")
    with tempfile.TemporaryDirectory() as папка, ThreadPoolExecutor(ДОЛЕЙ) as ex:
        for имя, о, беда in ex.map(lambda p: _испорченный(папка, p), ПОРЧИ):
            if о is None:
                eq(f"С порча годится: {имя}", беда, "")
                continue
            пунктом = [f for f in о["провалы"] if not f.startswith("упал") and f not in СЦЕНАРНЫЕ]
            eq(f"С поймана ({len(пунктом)}): {имя}", bool(пунктом) or о["провалы"][:2], True)
            eq(f"С сценарий при порче цел: {имя}",
               [x[:300] for x in (о.get("сбой") or [f for f in о["провалы"] if f.startswith("упал") or f in СЦЕНАРНЫЕ[:2]])[:1]], [])


def main():
    S.ТИХО[0] = True
    asyncio.run(прогон())
    if ТИХО:
        print(json.dumps({"пунктов": ПУНКТОВ[0], "провалы": FAIL, "сбой": СБОИ}, ensure_ascii=False))
        return 1 if FAIL else 0
    if "--без-порч" not in sys.argv[1:] and not FAIL:
        порчи()
    print(f"\nИТОГ: {'ВСЁ ВЕРНО' if not FAIL else f'провалено {len(FAIL)}: {FAIL[:12]}'} — пунктов {ПУНКТОВ[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
