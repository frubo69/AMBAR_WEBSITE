"""Открытый чек-лист STAR обновляется сам (владелец, 11 дек 2026, на вопрос
«Сделать, чтобы открытый чек-лист в STAR сам обновлялся?» — «да»).

Раньше чек-лист читался только при входе: оператор поправил заявку, водитель
закрыл смену — строка на открытой странице горела дальше, пока с неё не уйдёшь
и не вернёшься. Теперь, пока страница на экране, сервер спрашивают раз в
полминуты и сразу при возврате в приложение, а ответ ложится на месте: шапка и
строки остаются теми же элементами, ушедшая строка складывается, новая
раскрывается, под пальцем ничего не двигается.

Проверяется настоящий код страницы, исполненный в node. Страницу никто не
дёргает за внутренности: время идёт своим ходом (часы и таймеры подменены),
события приходят так же, как в браузере, — таймером, visibilitychange,
событием телеграма, касанием; сеть отвечает, молчит, виснет и падает.

  А. Что страница завела: таймер на 30 с, слушатели возврата и касаний.
  Б. Когда читает и когда молчит: тот же вопрос, что при входе; на другом
     экране, в свёрнутом приложении, при загрузке — ни одного запроса.
  В. Ответ на месте: те же элементы, слова и класс меняются, ушедшие строки
     уходят, новые встают на своё место, порядок сменился — рисуем заново.
  Г. Гонки: полная загрузка обогнала чтение, ушли со страницы, «Отложить до
     завтра» у виз, возврат в приложение, зависшее чтение.
  Д. Палец на экране: ответ ждёт отпускания.
  Е. Сбой сети: «Не удалось загрузить» оживает само, нарисованное не трогаем.
  Ж. Счётчики вкладки: рядом с открытым чек-листом второго запроса нет.
  З. Движение: уход быстрее входа, кривая страницы, «меньше движения».

На прежней странице падает всё, что про обновление: таймера и слушателей нет,
страница после входа сервер не спрашивает.

    python3 tools/test_chk_live.py
"""
import json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "owner", "index.html")
FAIL = []
ВСЕГО = [0]


def eq(имя, дали, ждём):
    ВСЕГО[0] += 1
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


# ── Обвязка: маленький DOM с разбором разметки, часы, таймеры, сеть ──────────
ОБВЯЗКА = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const DATA = JSON.parse(process.argv[3]);
const scenario = fs.readFileSync(process.argv[4], 'utf8');
const say = o => console.log(JSON.stringify(o));
const need = (re, what) => { const m = src.match(re);
  if(!m){ say({error: 'на странице нет: ' + what}); process.exit(0); }
  return m[0]; };
const opt = re => { const m = src.match(re); return m ? m[0] : ''; };
const page = [
  need(/\nfunction escS\(s\)\{[^\n]*\n/, 'escS'),
  need(/\nfunction _setText\(id, txt\)\{[^\n]*\n/, '_setText'),
  need(/\nfunction pluralize\(n, one, few, many\)\{[\s\S]*?\n\}\n/, 'pluralize'),
  need(/\nconst ICO_CHEV\s+= [^\n]*\n/, 'ICO_CHEV'),
  need(/\nfunction cklMark\(c\)\{[\s\S]*?\n\}\n/, 'cklMark'),
  need(/\nasync function cklRefresh\(\)\{[\s\S]*?\n\}\n/, 'cklRefresh'),
  need(/\nlet CKL = null[^\n]*\n/, 'CKL'),
  opt(/\nlet CKL_SEQ = 0[^\n]*\n/),
  need(/\nasync function accChecklist\((?:keepDay|keep)\)\{[\s\S]*?\n\}\n/, 'accChecklist'),
  need(/\nconst CK_ST = \{[\s\S]*?\n\};\n/, 'CK_ST'),
  opt(/\nfunction cklHeadHtml\(d\)\{[\s\S]*?\n\}\n/),
  opt(/\nfunction cklSeen\(d\)\{[\s\S]*?\n\}\n/),
  need(/\nfunction chkRender\(\)\{[\s\S]*?\n\}\n/, 'chkRender'),
  need(/\nconst CK_ALWAYS = new Set\([^\n]*\n/, 'CK_ALWAYS'),
  need(/\nfunction chkRow\(r, i\)\{[\s\S]*?\n\}\n/, 'chkRow'),
  need(/\nfunction chkRowAct\(r\)\{[\s\S]*?\n\}\n/, 'chkRowAct'),
  need(/\nconst CKL_TTR = [\s\S]*?\n(?=\/\/ «Отложить до завтра» на карточке виз)/, 'карточки просьб'),   // сами карточки — tools/test_tetris_ui.py
  need(/\nfunction cklList\(d\)\{[^\n]*\n/, 'cklList'),
  need(/\nasync function chkVisasLater\(\)\{[\s\S]*?\n\}\n/, 'chkVisasLater'),
  opt(/\nconst CKL_LIVE_MS = [\s\S]*?\n(?=\/\/ Каждая строка ведёт туда)/),
].join('\n');

// Что страница записала в документ (W) и какие движения запустила (ANIMS).
// Запись в оторванный от документа элемент записью в страницу не считается.
const W = [], ANIMS = [];
const ST = {net: 'ok', mark: 'ok', ans: null, calm: false, noanim: false, aborted: 0};
let ROOT = null;
const wr = (n, what) => { let p = n; while(p && p !== ROOT) p = p.parentNode; if(p) W.push(what); };
const dec = s => s.replace(/&(amp|lt|gt|quot|#39);/g, (m, k) => ({amp: '&', lt: '<', gt: '>', quot: '"', '#39': "'"}[k]));
const enc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const ser = n => n.nodeType === 3 ? enc(n._v)
  : '<' + n.tag + [...n.attrs].map(([k, v]) => ' ' + k + '="' + v.replace(/&/g, '&amp;').replace(/"/g, '&quot;') + '"').join('')
    + '>' + n.childNodes.map(ser).join('') + '</' + n.tag + '>';
const next = n => { const p = n.parentNode; return p ? p.childNodes[p.childNodes.indexOf(n) + 1] || null : null; };
class Txt {
  constructor(v){ this.nodeType = 3; this.nodeName = '#text'; this.parentNode = null; this._v = v; }
  get nodeValue(){ return this._v; }
  set nodeValue(v){ this._v = String(v); wr(this, 'text'); }
  get textContent(){ return this._v; }
  get nextSibling(){ return next(this); }
}
class El {
  constructor(tag){ this.nodeType = 1; this.tag = tag.toLowerCase(); this.nodeName = this.tag.toUpperCase();
    this.parentNode = null; this.attrs = new Map(); this.childNodes = []; }
  get id(){ return this.attrs.get('id') || ''; }
  set id(v){ this.attrs.set('id', String(v)); }
  get className(){ return this.attrs.get('class') || ''; }
  get attributes(){ return [...this.attrs].map(([name, value]) => ({name, value})); }
  getAttribute(n){ return this.attrs.has(n) ? this.attrs.get(n) : null; }
  hasAttribute(n){ return this.attrs.has(n); }
  setAttribute(n, v){ this.attrs.set(n, String(v)); wr(this, 'attr:' + n); }
  removeAttribute(n){ if(this.attrs.delete(n)) wr(this, 'rmattr:' + n); }
  get classList(){
    const el = this, get = () => el.className.split(/\s+/).filter(Boolean);
    const set = l => { el.attrs.set('class', l.join(' ')); wr(el, 'class'); };
    return {contains: c => get().includes(c),
      add: c => { if(!get().includes(c)) set([...get(), c]); },
      remove: c => { if(get().includes(c)) set(get().filter(x => x !== c)); },
      toggle: (c, on) => { const has = get().includes(c), want = on === undefined ? !has : !!on;
        if(want && !has) set([...get(), c]); if(!want && has) set(get().filter(x => x !== c)); return want; }};
  }
  get children(){ return this.childNodes.filter(n => n.nodeType === 1); }
  get firstChild(){ return this.childNodes[0] || null; }
  get firstElementChild(){ return this.children[0] || null; }
  get nextSibling(){ return next(this); }
  insertBefore(n, ref){
    if(n.parentNode){ const q = n.parentNode; q.childNodes.splice(q.childNodes.indexOf(n), 1); }
    const i = ref ? this.childNodes.indexOf(ref) : -1;
    if(i < 0) this.childNodes.push(n); else this.childNodes.splice(i, 0, n);
    n.parentNode = this; wr(this, 'insert'); return n;
  }
  appendChild(n){ return this.insertBefore(n, null); }
  remove(){ const p = this.parentNode; if(!p) return; wr(this, 'remove');
    p.childNodes.splice(p.childNodes.indexOf(this), 1); this.parentNode = null; }
  get innerHTML(){ return this.childNodes.map(ser).join(''); }
  set innerHTML(h){ this.childNodes.forEach(c => { c.parentNode = null; });
    this.childNodes = parseHTML(String(h)); this.childNodes.forEach(c => { c.parentNode = this; });
    wr(this, 'innerHTML:' + (this.id || this.tag)); }
  get textContent(){ return this.childNodes.map(c => c.textContent).join(''); }
  set textContent(v){ this.childNodes.forEach(c => { c.parentNode = null; });
    const t = new Txt(String(v)); t.parentNode = this; this.childNodes = [t];
    wr(this, 'textContent:' + (this.id || this.tag)); }
  querySelectorAll(sel){ return all(this, sel); }
  querySelector(sel){ return all(this, sel)[0] || null; }
  get offsetHeight(){ return this.classList.contains('acts') ? 116 : 66; }
  get animate(){ if(ST.noanim) return undefined;
    const el = this; return (keys, opts) => { ANIMS.push({el, keys, opts}); return {cancel(){}, finish(){}}; }; }
}
const VOID = new Set(['br', 'img', 'input', 'hr']);
function parseHTML(html){
  const root = new El('root'), stack = [root];
  const re = /<!--[\s\S]*?-->|<\/([a-zA-Z][\w-]*)\s*>|<([a-zA-Z][\w-]*)((?:\s+[^\s=>\/]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+))?)*)\s*(\/?)>|([^<]+)/g;
  let m;
  while((m = re.exec(html))){
    const top = stack[stack.length - 1];
    if(m[1]){ const i = stack.map(e => e.tag).lastIndexOf(m[1].toLowerCase()); if(i > 0) stack.length = i; }
    else if(m[2]){
      const el = new El(m[2]);
      const ar = /([^\s=>\/]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g; let a;
      while((a = ar.exec(m[3]))) el.attrs.set(a[1], dec(a[2] ?? a[3] ?? a[4] ?? ''));
      top.childNodes.push(el); el.parentNode = top;
      if(!m[4] && !VOID.has(el.tag)) stack.push(el);
    }else if(m[5] !== undefined){ const t = new Txt(dec(m[5])); top.childNodes.push(t); t.parentNode = top; }
  }
  root.childNodes.forEach(c => { c.parentNode = null; });
  return root.childNodes;
}
// Селекторы: тег, #id, .класс и потомок через пробел — больше странице не нужно.
function all(root, sel){
  const parts = sel.trim().split(/\s+/).map(s => ({tag: (s.match(/^[a-zA-Z][\w-]*/) || [''])[0].toLowerCase(),
    id: (s.match(/#([\w-]+)/) || [])[1] || '', cls: [...s.matchAll(/\.([\w-]+)/g)].map(x => x[1])}));
  const hit = (el, c) => (!c.tag || el.tag === c.tag) && (!c.id || el.id === c.id) && c.cls.every(k => el.classList.contains(k));
  const out = [];
  const walk = (el, i) => { for(const ch of el.children){
    if(hit(ch, parts[i])){ if(i === parts.length - 1) out.push(ch); else walk(ch, i + 1); }
    walk(ch, i); } };
  walk(root, 0);
  return [...new Set(out)];
}

// Документ: оболочка раздела, её середина, подпись, значок вкладки.
ROOT = new El('body');
const BYID = {};
const mk = (id, cls, into) => { const e = new El('div'); e.attrs.set('id', id); if(cls) e.attrs.set('class', cls);
  (into || ROOT).appendChild(e); BYID[id] = e; return e; };
const ov = mk('accOv', 'show ckl-bar');
for(const id of ['accTitle', 'accSub', 'accAct', 'accMid', 'accFoot']) mk(id, '', ov);
mk('tbCkl', 'tb');
const LISTEN = {}, TG = {};
const document = {hidden: false, getElementById: id => BYID[id] || null, createElement: tag => new El(tag),
  querySelector: sel => ROOT.querySelector(sel),
  addEventListener: (type, fn) => { (LISTEN[type] = LISTEN[type] || []).push(fn); }};
const Telegram = {WebApp: {onEvent: (name, fn) => { (TG[name] = TG[name] || []).push(fn); },
  HapticFeedback: {notificationOccurred: () => {}}}};

// Часы и таймеры: время идёт только в pass().
const CLOCK = {t: 1e6};
const timers = []; let tid = 0;
const fakeTimeout = (f, ms) => { const id = ++tid; timers.push({id, f, at: CLOCK.t + (+ms || 0), every: 0}); return id; };
const fakeInterval = (f, ms) => { const id = ++tid; timers.push({id, f, at: CLOCK.t + ms, every: ms}); return id; };
const fakeClear = id => { const i = timers.findIndex(x => x.id === id); if(i >= 0) timers.splice(i, 1); };
const S = () => new Promise(r => setImmediate(r));
async function pass(ms){
  const end = CLOCK.t + ms;
  for(;;){
    const due = timers.filter(x => x.at <= end).sort((a, b) => a.at - b.at || a.id - b.id)[0];
    if(!due) break;
    CLOCK.t = Math.max(CLOCK.t, due.at);
    if(due.every) due.at += due.every; else timers.splice(timers.indexOf(due), 1);
    due.f(); await S();
  }
  CLOCK.t = Math.max(CLOCK.t, end); await S();
}
// До ближайшего срабатывания таймера на полминуты; нет такого — просто полминуты.
const tickIn = () => { const iv = timers.find(x => x.every === 30000); return iv ? iv.at - CLOCK.t : 30000; };
const toTick = () => pass(tickIn());
const nearTick = () => pass(Math.max(0, tickIn() - 1000));

// Сеть: отвечает (ok), падает (fail), держит ответ до команды (hold), молчит, пока не оборвут (hang).
const calls = [], held = [], heldMark = [], TOASTS = [];
const clone = o => JSON.parse(JSON.stringify(o));
const ownerApi = {ownerFetch: (path, o = {}) => {
  calls.push([path, o]);
  if(path === '/api/owner/checklist/mark'){
    if(ST.mark === 'fail') return Promise.reject(new Error('нет сети'));
    if(ST.mark === 'hold') return new Promise((ok, no) => heldMark.push({ok, no}));
    return Promise.resolve({ok: true});
  }
  if(ST.net === 'fail') return Promise.reject(new Error('нет сети'));
  if(ST.net === 'hold') return new Promise((ok, no) => held.push({ok, no}));
  if(ST.net === 'hang') return new Promise((ok, no) => {
    if(o.signal) o.signal.addEventListener('abort', () => { ST.aborted++; no(new Error('оборвано')); }); });
  return Promise.resolve(clone(ST.ans));
}};
const ENV = {document, window: {ownerApi}, ownerApi, Telegram, setTimeout: fakeTimeout, clearTimeout: fakeClear,
  setInterval: fakeInterval, performance: {now: () => CLOCK.t}, Date: {now: () => CLOCK.t},
  matchMedia: () => ({matches: ST.calm}),
  getComputedStyle: el => ({opacity: el.classList.contains('done') ? '0.72' : '1'}),
  location: {search: ''},
  loadFail: fn => '<div class="lf"><div class="lf-t">Не удалось загрузить</div><button class="lf-b" type="button" onclick="' + fn + '">Попробовать ещё раз</button></div>',
  _toast: t => { TOASTS.push(t); },
  ST, calls, held, heldMark, TOASTS, W, ANIMS, BYID, LISTEN, TG, timers, pass, toTick, nearTick, tickIn, S, all, clone};
let run;
try{ run = new Function('ENV', 'DATA', scenario.replace('/*PAGE*/', () => page)); }
catch(e){ say({error: 'страница не собралась: ' + String(e).slice(0, 300)}); process.exit(0); }
Promise.resolve().then(() => run(ENV, DATA)).then(say, e => say({error: String(e && e.stack || e).slice(0, 600)}));
"""

# ── Сценарий: исполняется в одной области видимости с кодом страницы ─────────
СЦЕНАРИЙ = r"""
const {document, window, ownerApi, Telegram, setTimeout, clearTimeout, setInterval, performance, Date, matchMedia,
       getComputedStyle, location, loadFail, _toast, ST, calls, held, heldMark, TOASTS, W, ANIMS, BYID, LISTEN, TG,
       timers, pass, toTick, nearTick, tickIn, S, all, clone} = ENV;
let ACC_BACK = null, CKL_RETURN = false, ACC_VIEW = '', CKL_CNT = null, HIDE = false;
const cklSkin = () => {}, daySkel = () => {};
/*PAGE*/
return (async () => {
  const R = {};
  const mid = BYID.accMid;
  const txt = (root, sel) => { const e = root && root.querySelector(sel); return e ? e.textContent.trim() : null; };
  const rowsEl = () => all(mid, '.ck-r');
  const live = () => rowsEl().filter(e => !e.classList.contains('ck-out'));
  const keyOf = e => e.getAttribute('data-k') || txt(e, '.ck-t');
  const keys = l => l.map(keyOf);
  const head = () => txt(mid, '.ck-h-v');
  const gets = () => calls.filter(c => c[0] === '/api/owner/checklist').length;
  const lastGet = () => (calls.filter(c => c[0] === '/api/owner/checklist').pop() || [0, {}])[1];
  const hasVisas = () => live().some(e => txt(e, '.ck-t') === 'Визы');
  const need = () => BYID.tbCkl.classList.contains('need');
  const fire = (type, ev) => (LISTEN[type] || []).slice().forEach(f => f(ev || {}));
  const tg = name => (TG[name] || []).slice().forEach(f => f());
  const open = async ans => { ST.net = 'ok'; ST.ans = ans; await accChecklist(); await pass(0); };
  const away = () => { ACC_VIEW = 'expenses'; mid.innerHTML = '<div class="exp-list">расходы</div>'; };
  const props = a => [...new Set(a.keys.flatMap(k => Object.keys(k)))].join(',');
  try{
    // ── А. Вход и то, что страница завела
    await open(DATA.A);
    R.start = [head(), BYID.accSub.textContent, live().length, need()];
    R.reg = {iv: timers.filter(x => x.every).map(x => [x.f.name, x.every]),
             doc: Object.keys(LISTEN).sort().map(k => k + ':' + LISTEN[k].map(f => f.name).join('+')),
             tg: Object.keys(TG).sort().map(k => k + ':' + TG[k].map(f => f.name).join('+'))};

    // ── Б. Когда читает и когда молчит
    calls.length = 0; W.length = 0; ANIMS.length = 0;
    await toTick();
    R.same = {gets: gets(), day: gets() ? 'day' in (lastGet().params || {}) : null,
              signal: gets() ? !!lastGet().signal : null, writes: W.slice(0, 6), anims: ANIMS.length};
    location.search = '?case=demo'; calls.length = 0; await toTick();
    R.caseParam = gets() ? (lastGet().params || {}).case || '' : null; location.search = '';
    const quiet = async (on, off) => { on(); calls.length = 0; await toTick(); const n = gets(); off(); return n; };
    R.quiet = [
      await quiet(() => { ACC_VIEW = 'expenses'; }, () => { ACC_VIEW = 'checklist'; }),
      await quiet(() => BYID.accOv.classList.remove('show'), () => BYID.accOv.classList.add('show')),
      await quiet(() => { document.hidden = true; }, () => { document.hidden = false; }),
      await quiet(() => { HIDE = true; }, () => { HIDE = false; }),
      await quiet(() => { mid.innerHTML = '<div class="exp-empty">Загрузка…</div>'; }, () => {}),
    ];
    await open(DATA.A);
    if(typeof cklLiveTick === 'function'){
      ST.net = 'hold'; calls.length = 0; cklLiveTick(); cklLiveTick(); await S();
      R.oneAtATime = gets();
      held.splice(0).forEach(h => h.ok(clone(DATA.A))); await S(); ST.net = 'ok';
    }

    // ── В. Ответ ложится на месте
    let head0 = mid.querySelector('.ck-head'), bar0 = mid.querySelector('.ck-track i');
    const el0 = {}; live().forEach(e => { el0[keyOf(e)] = e; });
    const cur = k => live().find(e => keyOf(e) === k) || null;
    ST.ans = DATA.B; calls.length = 0; W.length = 0; ANIMS.length = 0;
    await toTick();
    R.put = {
      gets: gets(), head: head(), sub: BYID.accSub.textContent, left: txt(mid, '.ck-h-s'),
      sameHead: mid.querySelector('.ck-head') === head0, sameBar: mid.querySelector('.ck-track i') === bar0,
      bar: bar0 ? bar0.getAttribute('style') : null,
      kept: ['shift', 'expenses', 'visas', 'order_sent', 'supply_in:s-2', 'cash', 'recon'].filter(k => el0[k] && cur(k) === el0[k]),
      shiftSub: txt(el0.shift, '.ck-s'),
      sent: el0.order_sent ? [el0.order_sent.className, txt(el0.order_sent, '.ck-s'), all(el0.order_sent, '.ck-act').map(a => a.textContent)] : null,
      sentIcon: el0.order_sent ? ((el0.order_sent.querySelector('.ck-dot path') || {getAttribute: () => ''}).getAttribute('d') || '') : null,
      onclick: ['supply_in:s-2', 'cash', 'recon'].map(k => el0[k] ? el0[k].getAttribute('onclick') : null),
      dom: keys(rowsEl()),
      out: keys(rowsEl().filter(e => e.classList.contains('ck-out'))),
      inn: keys(rowsEl().filter(e => e.classList.contains('ck-in'))),
      anims: ANIMS.map(a => ({k: keyOf(a.el), ms: a.opts.duration, fill: a.opts.fill || '', ease: a.opts.easing || '',
                              from: a.keys[0], to: a.keys[1]})),
      badge: need(), wroteAll: W.includes('innerHTML:accMid'),
    };
    await pass(300);
    R.settled = [keys(rowsEl()), all(mid, '.ck-out').length, all(mid, '.ck-in').length];

    // всё сделано — шапка «смена закрыта» в том же элементе, и обратно
    ST.ans = DATA.E; await toTick(); await pass(300);
    const hd = () => mid.querySelector('.ck-head') || {className: ''};
    R.allDone = [hd() === head0, hd().className, head(), txt(mid, '.ck-h-w'), txt(mid, '.ck-h-s'), keys(rowsEl()), need()];
    ST.ans = DATA.B; await toTick(); await pass(300);
    R.backFromDone = [hd() === head0, hd().className, txt(mid, '.ck-h-s'), !!mid.querySelector('.ck-h-s b'), keys(rowsEl())];

    // порядок оставшихся строк сменился — на месте нельзя, рисуем заново
    ST.ans = DATA.C; W.length = 0; await toTick();
    R.swap = [live().map(e => txt(e, '.ck-t')).slice(-2), hd() !== head0, W.includes('innerHTML:accMid')];
    await pass(300);

    // сбой посреди обновления на месте — страница всё равно показывает ответ
    await open(DATA.B);
    if(typeof htmlEl === 'function'){
      const keep = htmlEl; htmlEl = () => { throw new Error('сбой'); };
      ST.ans = DATA.A; W.length = 0; await toTick();
      R.crash = [head(), live().length, W.includes('innerHTML:accMid')];
      htmlEl = keep; await pass(300);
    }

    // ── Г. Гонки
    await open(DATA.A);
    ST.net = 'hold'; await toTick(); const h1 = held.splice(0);
    ST.net = 'ok'; ST.ans = DATA.B; await accChecklist();
    h1.forEach(h => h.ok(clone(DATA.A))); await S();
    R.raceLoad = [h1.length, head()];

    ST.net = 'hold'; await toTick(); const h2 = held.splice(0); ST.net = 'ok';
    away();
    h2.forEach(h => h.ok(clone(DATA.A))); await S();
    R.raceLeft = [h2.length, mid.textContent, CKL ? CKL.time : null];

    await open(DATA.A);
    ST.net = 'hold'; await toTick(); const h3 = held.splice(0); ST.net = 'ok';
    ST.mark = 'hold'; const pV = chkVisasLater(); await S();
    R.visasLocal = [hasVisas(), head()];
    h3.forEach(h => h.ok(clone(DATA.A))); await S();
    R.visasStale = [h3.length, hasVisas()];
    ST.ans = DATA.A; calls.length = 0; await toTick();
    R.visasBusy = [gets(), hasVisas()];
    const hm = heldMark.splice(0); ST.mark = 'ok'; hm.forEach(h => h.ok({ok: true})); await pV; await S();
    ST.ans = DATA.A2; calls.length = 0; await toTick();
    R.visasAfter = [hm.length, gets(), hasVisas(), head(), TOASTS[TOASTS.length - 1] || ''];

    await open(DATA.A);
    ST.mark = 'fail'; calls.length = 0; await chkVisasLater(); await S();
    R.visasFail = [TOASTS[TOASTS.length - 1] || '', hasVisas(), gets()];
    ST.mark = 'ok'; calls.length = 0; await toTick();
    R.visasFailTick = gets();

    // вернулись в приложение
    document.hidden = true; fire('visibilitychange'); calls.length = 0; await pass(600000);
    const hg = gets();
    document.hidden = false; ST.ans = DATA.B; fire('visibilitychange'); await S();
    R.wake = [hg, gets(), head()]; await pass(300);
    tg('activated'); await S(); R.wakeSoon = gets();
    await pass(6000); ST.ans = DATA.A; tg('activated'); await S();
    R.wakeLater = [gets(), head()]; await pass(300);

    // чтение повисло — возврат в приложение его обрывает и читает заново
    ST.net = 'hang'; calls.length = 0; await toTick();
    const ab0 = ST.aborted; await pass(6000);
    ST.net = 'ok'; ST.ans = DATA.B; fire('visibilitychange'); await S();
    R.wakeHung = [ST.aborted - ab0, gets(), head()]; await pass(300);

    // чтение повисло — через 20 с страница обрывает его сама
    ST.net = 'hang'; calls.length = 0; await toTick();
    const ab1 = ST.aborted; await pass(19000); const at19 = ST.aborted - ab1; await pass(1500); const at20 = ST.aborted - ab1;
    ST.net = 'ok'; ST.ans = DATA.A; await toTick();
    R.timeout = [at19, at20, gets(), head()]; await pass(300);
    ST.net = 'hold'; await toTick(); const h5 = held.splice(0); await pass(20500);
    ST.net = 'ok'; h5.forEach(h => h.ok(clone(DATA.B))); await S();
    R.lateAfterStop = [h5.length, head()];

    // ── Д. Палец на экране
    await open(DATA.A); await nearTick();
    fire('touchstart', {touches: [1]}); ST.ans = DATA.B; calls.length = 0; W.length = 0; await toTick();
    const f1 = [gets(), W.length, head(), CKL ? CKL.time : null];
    fire('touchend', {touches: []}); await S(); const f2 = head();
    await pass(329); const f3 = head(); await pass(2);
    R.finger = [f1, f2, f3, head()]; await pass(300);

    // ответ пришёл через 0,1 с после отпускания — нажатие ещё может быть в пути, он тоже ждёт
    await open(DATA.A); await pass(Math.max(0, tickIn() - 100));
    fire('touchstart', {touches: [1]}); fire('touchend', {touches: []});
    ST.ans = DATA.B; calls.length = 0; await toTick();
    const a1 = [gets(), head()]; await pass(229); const a2 = head(); await pass(2);
    R.tapTail = [a1, a2, head()]; await pass(300);

    await open(DATA.A); await nearTick();
    fire('touchstart', {touches: [1]}); ST.ans = DATA.B; calls.length = 0; await toTick();
    fire('touchend', {touches: []}); away(); await pass(400);
    R.fingerLeft = [gets(), mid.textContent, CKL ? CKL.time : null];

    await open(DATA.A); await nearTick();
    fire('touchstart', {touches: [1]}); fire('touchstart', {touches: [1, 2]}); ST.ans = DATA.B; await toTick();
    fire('touchend', {touches: [1]}); await pass(400); const t3 = head();
    fire('touchend', {touches: []}); await pass(331);
    R.twoFingers = [t3, head()]; await pass(300);

    await open(DATA.A); await nearTick();
    fire('touchstart', {touches: [1]}); await pass(10001); ST.ans = DATA.B; await toTick();
    R.stuck = head(); await pass(300);

    ST.net = 'ok'; ST.ans = DATA.A; ACC_VIEW = 'expenses'; await nearTick();
    fire('touchstart', {touches: [1]}); await accChecklist(); ST.ans = DATA.B; await toTick();
    R.touchElsewhere = head(); await pass(300);

    await open(DATA.A); await nearTick();
    fire('mousedown', {}); ST.ans = DATA.B; await toTick(); const m1 = head();
    fire('mouseup', {}); await pass(331);
    R.mouse = [m1, head()]; await pass(300);

    await open(DATA.A); await nearTick();
    fire('touchstart', {touches: [1]}); ST.ans = DATA.B; await toTick();
    document.hidden = true; fire('visibilitychange'); await pass(60000);
    document.hidden = false; ST.ans = DATA.E; calls.length = 0; fire('visibilitychange'); await S();
    R.wakeAfterHold = [gets(), head()]; await pass(300);

    // ── Е. Сбой сети
    ST.net = 'fail'; await accChecklist();
    const n1 = [!!mid.querySelector('.lf'), !!mid.querySelector('.ck-list')];
    calls.length = 0; await toTick(); const n2 = [gets(), !!mid.querySelector('.lf')];
    ST.net = 'ok'; ST.ans = DATA.A; await toTick();
    R.revive = [n1, n2, !!mid.querySelector('.lf'), head(), BYID.accSub.textContent, live().length];
    ST.net = 'fail'; W.length = 0; calls.length = 0; await toTick();
    R.failQuiet = [gets(), W.length, head()]; ST.net = 'ok';

    // ── Ж. Счётчики вкладки
    ST.ans = DATA.A; calls.length = 0; await cklRefresh(); const c1 = gets();
    ACC_VIEW = 'expenses'; ST.ans = DATA.E; await cklRefresh();
    R.refresh = [c1, gets(), need()]; ACC_VIEW = 'checklist';

    // ── З. Меньше движения и браузер без анимаций
    await open(DATA.A); ST.calm = true; ST.ans = DATA.B; ANIMS.length = 0; await toTick();
    R.calm = [ANIMS.map(a => [a.opts.duration, props(a)]), all(mid, '.ck-out').length];
    await pass(200); R.calmDone = [all(mid, '.ck-out').length, all(mid, '.ck-in').length, live().length]; ST.calm = false;
    await open(DATA.A); ST.noanim = true; ST.ans = DATA.B; ANIMS.length = 0; await toTick();
    R.noWaapi = [ANIMS.length, all(mid, '.ck-out').length, all(mid, '.ck-in').length, keys(live())]; ST.noanim = false;
  }catch(e){ R.error = String(e && e.stack || e).slice(0, 600); }
  return R;
})();
"""


def строка(id, t, s, state, go, **ещё):
    r = {"id": id, "t": t, "s": s, "state": state, "go": go}
    r.update(ещё)
    return r


def ответ(time, rows, **ещё):
    counts = {k: sum(1 for r in rows if r["state"] == k) for k in ("late", "now", "soon", "done")}
    d = {"day": "2026-12-10", "time": time, "rows": rows, "counts": counts,
         "order_sent": False, "order_skip": False, "order_answered": False}
    d.update(ещё)
    return d


СТРОКИ_А = [
    строка("shift", "Смена открыта / закрыта", "открыто 0 из 5", "now", "shifts"),
    строка("expenses", "Расходы водителей", "4 ждут решения", "now", "expenses"),
    строка("visas", "Визы", "2 истекают", "now", "visas"),
    строка("order_ops", "Заявку не редактировали", "операторы · на 11 декабря", "late", "order"),
    строка("order_sent", "Заявка в магазин", "не отправлена", "late", "order"),
    строка("supply_in", "Принятие поставки", "Барракуда · Силикон", "now", "supply", sid="s-1"),
    строка("supply_in", "Принятие поставки", "Барракуда · свободная", "now", "supply", sid="s-2"),
    строка("audit", "Ревизия", "проведена", "done", "stock"),
    строка("cash", "Сбор выручки", "собрал 0 из 5 районов", "late", "cash"),
    строка("recon", "Сверка смены", "ждёт оператора", "late", "cash"),
]
# Минутой позже: операторы поправили заявку, старший решил не заказывать, первую
# поставку приняли, появилась свободная заявка, две смены открылись.
СТРОКИ_Б = [
    строка("shift", "Смена открыта / закрыта", "открыто 2 из 5", "now", "shifts"),
    строка("expenses", "Расходы водителей", "4 ждут решения", "now", "expenses"),
    строка("visas", "Визы", "2 истекают", "now", "visas"),
    строка("order_ops", "Заявку не редактировали", "операторы · правили в 21:26", "done", "order"),
    строка("order_sent", "Заявка в магазин", "сегодня заявки нет", "done", "order"),
    строка("free_order", "Свободная заявка", "ждём ответ магазина", "now", "supply", sid="f-9"),
    строка("supply_in", "Принятие поставки", "Барракуда · Силикон", "done", "supply", sid="s-1"),
    строка("supply_in", "Принятие поставки", "Барракуда · свободная", "now", "supply", sid="s-2"),
    строка("audit", "Ревизия", "проведена", "done", "stock"),
    строка("cash", "Сбор выручки", "собрал 0 из 5 районов", "late", "cash"),
    строка("recon", "Сверка смены", "ждёт оператора", "late", "cash"),
]
А = ответ("21:26", СТРОКИ_А)
Б = ответ("21:27", СТРОКИ_Б, order_skip=True)
В = ответ("21:27", СТРОКИ_Б[:9] + [СТРОКИ_Б[10], СТРОКИ_Б[9]], order_skip=True)      # две последние поменялись местами
А2 = ответ("21:26", [r for r in СТРОКИ_А if r["id"] != "visas"])                      # визы отложены
Е = ответ("21:28", [                                                                   # всё сделано
    строка("shift", "Смена открыта / закрыта", "закрыта", "done", "shifts"),
    строка("expenses", "Расходы водителей", "решены", "done", "expenses"),
    строка("order_sent", "Заявка в магазин", "сегодня заявки нет", "done", "order"),
    строка("cash", "Сбор выручки", "собрал 5 из 5 районов", "done", "cash"),
], order_skip=True)

ОСТАЛИСЬ = ["shift", "expenses", "visas", "order_sent", "supply_in:s-2", "cash", "recon"]
ПОСЛЕ_Б = ["shift", "expenses", "visas", "order_sent", "free_order:f-9", "supply_in:s-2", "cash", "recon"]


def страница():
    пути = []
    for текст in (ОБВЯЗКА, СЦЕНАРИЙ):
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
            f.write(текст); пути.append(f.name)
    try:
        данные = json.dumps({"A": А, "B": Б, "C": В, "A2": А2, "E": Е}, ensure_ascii=False)
        r = subprocess.run(["node", пути[0], PAGE, данные, пути[1]], capture_output=True, text=True, timeout=120)
    finally:
        for п in пути:
            os.unlink(п)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stderr or r.stdout or "узел ничего не ответил")[-600:]}


def main():
    src = open(PAGE, encoding="utf-8").read()
    r = страница()
    if r.get("error"):
        eq("сценарий прошёл до конца", r["error"], "")
    g = r.get

    # Счёт в шапке — по строкам на экране (владелец, 11 дек 2026: «писать надо ровно то что
    # вижу на экране … 3/4 но точно никак не 8/9»): у А сделана одна «Ревизия», и она убрана
    # из списка — 0 из 9; у Б на экране восемь строк, сделана из них «Заявка в магазин» — 1 из 8.
    print("А. Вход и то, что страница завела")
    eq("вход: счёт, «сейчас», девять строк, значок вкладки горит", g("start"), ["0/9", "сейчас 21:26", 9, True])
    reg = g("reg") or {}
    eq("таймер: cklLiveTick раз в 30 с", reg.get("iv"), [["cklLiveTick", 30000]])
    eq("слушатели: возврат в приложение и касания",
       reg.get("doc"), ["mousedown:cklTouchOn", "mouseup:cklTouchOff", "touchcancel:cklTouchOff",
                        "touchend:cklTouchOff", "touchstart:cklTouchOn", "visibilitychange:cklLiveWake"])
    eq("телеграм: событие activated", reg.get("tg"), ["activated:cklLiveWake"])

    print("Б. Когда читает и когда молчит")
    same = g("same") or {}
    eq("через полминуты — один запрос ручки чек-листа", same.get("gets"), 1)
    eq("дня в запросе нет, запрос можно оборвать", (same.get("day"), same.get("signal")), (False, True))
    eq("ответ тот же — в страницу не записано ничего, движения нет", (same.get("writes"), same.get("anims")), ([], 0))
    eq("?case= из адреса уходит и в фоновый запрос", g("caseParam"), "demo")
    eq("молчит: другой экран, раздел закрыт, приложение свёрнуто, скрытый режим, идёт загрузка",
       g("quiet"), [0, 0, 0, 0, 0])
    eq("пока одно чтение идёт, второе не начинается", g("oneAtATime"), 1)

    print("В. Ответ ложится на месте")
    put = g("put") or {}
    eq("запрос один, счёт и «сейчас» новые", (put.get("gets"), put.get("head"), put.get("sub")), (1, "1/8", "сейчас 21:27"))
    eq("осталось", put.get("left"), "7 задач не выполнено")
    eq("шапка и полоса — те же элементы, страницу целиком не переписывали",
       (put.get("sameHead"), put.get("sameBar"), put.get("wroteAll")), (True, True, False))
    eq("полоса доезжает до новой ширины", put.get("bar"), "width:13%")
    eq("оставшиеся строки — те же элементы", put.get("kept"), ОСТАЛИСЬ)
    eq("подпись строки сменилась на месте", put.get("shiftSub"), "открыто 2 из 5")
    eq("строка сменила состояние на месте: класс, подпись, действие",
       put.get("sent"), ["ck-r done acts", "сегодня заявки нет", ["Вернуть заявку"]])
    eq("значок строки — галочка", put.get("sentIcon"), "M20 6 9 17l-5-5")
    eq("нажатие ведёт в свою строку нового ответа",
       put.get("onclick"), ["chkGo('supply', 7)", "chkGo('cash', 9)", "chkGo('cash', 10)"])
    eq("уходят: «Заявку не редактировали» и первая из двух поставок", put.get("out"), ["order_ops", "supply_in:s-1"])
    eq("встаёт: свободная заявка", put.get("inn"), ["free_order:f-9"])
    eq("новая строка — на своём месте по плану, уходящие ещё на экране",
       put.get("dom"), ["shift", "expenses", "visas", "order_ops", "order_sent", "free_order:f-9",
                        "supply_in:s-1", "supply_in:s-2", "cash", "recon"])
    eq("значок вкладки по новому счёту", put.get("badge"), True)
    eq("движение кончилось: уходящих нет, классы сняты", g("settled"), [ПОСЛЕ_Б, 0, 0])
    eq("всё сделано: шапка та же, «смена закрыта», остались четыре постоянные строки, значок погас",
       g("allDone"), [True, "ck-head all", "4/4", "смена закрыта", "все задачи выполнены",
                      ["shift", "expenses", "order_sent", "cash"], False])
    eq("и обратно: шапка та же, счёт несделанного вернулся, строки встали по плану",
       g("backFromDone"), [True, "ck-head", "7 задач не выполнено", True, ПОСЛЕ_Б])
    eq("строки поменялись местами — страница нарисована заново, в новом порядке",
       g("swap"), [["Сверка смены", "Сбор выручки"], True, True])
    eq("сбой посреди обновления — страница нарисована заново по ответу", g("crash"), ["0/9", 9, True])

    print("Г. Гонки")
    eq("полная загрузка обогнала фоновое чтение — его ответ не лёг", g("raceLoad"), [1, "1/8"])
    eq("ушли со страницы, пока ответ ехал, — чужой экран и данные не тронуты", g("raceLeft"), [1, "расходы", "21:27"])
    eq("визы: карточка уходит сразу", g("visasLocal"), [False, "0/8"])
    eq("визы: ответ, начатый до отметки, карточку не возвращает", g("visasStale"), [1, False])
    eq("визы: пока отметка едет, фоновое чтение не начинается", g("visasBusy"), [0, False])
    eq("визы: отметка дошла — чтение идёт снова", g("visasAfter"), [1, 1, False, "0/8", "Сроки отложены до завтра"])
    eq("визы: сервер не принял — карточка на месте", g("visasFail"), ["Не удалось отложить", True, 1])
    eq("визы: после отказа чтение не застряло", g("visasFailTick"), 1)
    eq("свёрнуто десять минут — ни запроса; вернулись — читаем сразу", g("wake"), [0, 1, "1/8"])
    eq("второе событие возврата следом — без второго запроса", g("wakeSoon"), 1)
    eq("через шесть секунд — читаем", g("wakeLater"), [2, "0/9"])
    eq("чтение висит — возврат в приложение обрывает его и читает заново", g("wakeHung"), [1, 2, "1/8"])
    eq("чтение висит — через 20 с оборвано, следующее идёт в свой срок", g("timeout"), [0, 1, 2, "0/9"])
    eq("ответ оборванного чтения на страницу не ложится", g("lateAfterStop"), [1, "0/9"])

    print("Д. Палец на экране")
    eq("под пальцем ничего не меняется; отпустили — через треть секунды ответ на месте",
       g("finger"), [[1, 0, "0/9", "21:26"], "0/9", "0/9", "1/8"])
    eq("ответ пришёл сразу после отпускания — ждёт ту же треть секунды", g("tapTail"), [[1, "0/9"], "0/9", "1/8"])
    eq("нажатие увело со страницы — отложенный ответ выброшен", g("fingerLeft"), [1, "расходы", "21:26"])
    eq("два пальца: ждём, пока отпустят оба", g("twoFingers"), ["0/9", "1/8"])
    eq("отпускание не дошло — через десять секунд страница снова обновляется", g("stuck"), "1/8")
    eq("касание началось на другом экране — чек-лист не держит", g("touchElsewhere"), "1/8")
    eq("мышь — как палец", g("mouse"), ["0/9", "1/8"])
    eq("ушли из приложения с пальцем на экране — по возврате читаем заново, старое не кладём",
       g("wakeAfterHold"), [1, "4/4"])

    print("Е. Сбой сети")
    eq("«Не удалось загрузить» оживает само, как только сеть вернулась",
       g("revive"), [[True, False], [1, True], False, "0/9", "сейчас 21:26", 9])
    eq("чтение не удалось — нарисованное не тронуто", g("failQuiet"), [1, 0, "0/9"])

    print("Ж. Счётчики вкладки")
    eq("чек-лист открыт — второго запроса нет; закрыт — счётчики читаются как раньше", g("refresh"), [0, 1, False])

    print("З. Движение")
    движения = put.get("anims") or []
    уход = [a for a in движения if a.get("fill") == "forwards"]
    вход = [a for a in движения if a.get("fill") != "forwards"]
    eq("уходят две строки, встаёт одна", ([a["k"] for a in уход], [a["k"] for a in вход]),
       (["order_ops", "supply_in:s-1"], ["free_order:f-9"]))
    у, в = (уход or [{}])[0], (вход or [{}])[0]
    eq("уход: высота и прозрачность до нуля, зазор списка съеден",
       (у.get("from"), у.get("to")),
       ({"height": "66px", "minHeight": "0px", "opacity": "1", "marginBottom": "0px"},
        {"height": "0px", "minHeight": "0px", "opacity": 0, "marginBottom": "-12px"}))
    eq("вход: из нуля до своего роста",
       (в.get("from"), в.get("to")),
       ({"height": "0px", "minHeight": "0px", "opacity": 0, "marginBottom": "-12px"},
        {"height": "66px", "minHeight": "0px", "opacity": "1", "marginBottom": "0px"}))
    eq("уход быстрее входа, оба не дольше 0,3 с", (у.get("ms"), в.get("ms")), (220, 280))
    кривая = (re.search(r"--e1:\s*([^;]+);", src) or [None, ""])[1].strip()
    eq("кривая — та же, что у переходов страницы (--e1)", (у.get("ease"), в.get("ease")), (кривая, кривая))
    eq("«меньше движения»: одна прозрачность, 0,15 с, строки не ездят",
       g("calm"), [[[150, "opacity"], [150, "opacity"], [150, "opacity"]], 2])
    eq("и после неё уходящих нет, классы сняты", g("calmDone"), [0, 0, 8])
    eq("браузер без анимаций: строки меняются сразу", g("noWaapi"), [0, 0, 0, ПОСЛЕ_Б])
    eq("на время движения строка обрезана по высоте и нажатий не принимает",
       ".ck-r.ck-in,.ck-r.ck-out,.ck-pays.ck-in,.ck-pays.ck-out{overflow:hidden;pointer-events:none}" in src, True)
    правила = re.findall(r"^[^\n{}]*\.ck-dot[^\n{}]*\{[^}]*\}", src, re.M)
    eq("квадрат меняет цвет сразу: перехода между красным и зелёным нет",
       (len(правила) > 0, [п[:40] for п in правила if "transition" in п]), (True, []))

    print(f"ИТОГ: проверок {ВСЕГО[0]},", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(main())
