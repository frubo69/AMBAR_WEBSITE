'use strict';
/* Страница «Районов» без браузера — для tools/test_hub_ui.py.
 *
 * Настоящий модуль (vendor/ambar-hub.js) стоит на малом DOM (tools/mini_dom.js) и ходит по HTTP
 * на настоящий сервер, который поднял тест. Здесь то, чего малому DOM не хватает: касание
 * (палец опустился → фокус → click, со всплытием и перехватом), поля, сеть с обрывами и мост STAR,
 * который всё записывает. Раскладки и движения нет: модуль видит «меньше движения».
 * Сами сцены — в tools/hub_scenes.js.
 */
const fs = require('fs'), path = require('path');
const D = JSON.parse(fs.readFileSync(0, 'utf8'));          // {адрес, шапки, код, сцена}
const {makeDocument, El} = require(path.join(__dirname, 'mini_dom.js'));
const doc = makeDocument(), win = {_ev: {}}, P = El.prototype;
const def = (k, d) => Object.defineProperty(P, k, {configurable: true, ...d});

// ── чего нет в малом DOM ───────────────────────────────────────────────────
for(const k of ['hidden', 'inert', 'checked'])
  def(k, {get(){ return k in this.attrs; }, set(v){ if(v) this.attrs[k] = ''; else delete this.attrs[k]; }});
for(const k of ['offsetWidth', 'offsetHeight', 'offsetLeft', 'offsetTop', 'clientWidth', 'clientHeight', 'scrollHeight', 'scrollWidth'])
  def(k, {get(){ return 0; }, set(){}});
const sib = (e, d) => { const c = e.parentElement ? e.parentElement.children : []; return c[c.indexOf(e) + d] || null; };
def('nextElementSibling', {get(){ return sib(this, 1); }});
def('previousElementSibling', {get(){ return sib(this, -1); }});
def('parentNode', {get(){ return this.parentElement; }});
def('isConnected', {get(){ return doc.documentElement.contains(this); }});
def('innerText', {get(){ return this.textContent; }, set(v){ this.textContent = v; }});
def('src', {get(){ return this.attrs.src || ''; }, set(v){ this.attrs.src = String(v); }});
def('type', {get(){ return this.attrs.type || (this.tagName === 'INPUT' ? 'text' : ''); }, set(v){ this.attrs.type = String(v); }});
def('style', {get(){ return this._st = this._st || {setProperty(k, v){ this[k] = v; }, removeProperty(k){ delete this[k]; }}; }, set(){}});
def('value', {get(){ return this._value !== undefined ? this._value : this.tagName === 'TEXTAREA' ? this.textContent : this.attrs.value || ''; },
              set(v){ this._value = String(v); }});
P.insertBefore = function(n, ref){
  if(n === ref) return n;
  if(n.parentElement) n.parentElement._drop(n);
  const i = ref ? this.childNodes.indexOf(ref) : this.childNodes.length;
  if(i < 0) throw new Error('insertBefore: соседа здесь нет');
  n.parentElement = this; this.childNodes.splice(i, 0, n); return n;
};
P.before = function(...n){ n.forEach(x => this.parentElement.insertBefore(x, this)); };
P.after = function(...n){ const c = this.parentElement.childNodes, ref = c[c.indexOf(this) + 1] || null; n.forEach(x => this.parentElement.insertBefore(x, ref)); };
P.prepend = function(...n){ const ref = this.childNodes[0] || null; n.forEach(x => this.insertBefore(x, ref)); };
P.toggleAttribute = function(k, on){ if(on === undefined ? !this.hasAttribute(k) : on) this.attrs[k] = ''; else delete this.attrs[k]; };
P.animate = function(){ const a = {onfinish: null, oncancel: null, cancel(){}, play(){}, finish(){}, reverse(){}, finished: Promise.resolve()};
  setTimeout(() => a.onfinish && a.onfinish({})); return a; };
P.getAnimations = () => [];
P.setPointerCapture = P.releasePointerCapture = P.setSelectionRange = P.scrollIntoView = () => {};
P.hasPointerCapture = () => false;
P.scrollTo = function(a, b){ this.scrollTop = a && typeof a === 'object' ? a.top : b; };
const QA = P.querySelectorAll, Q1 = P.querySelector, LAST = /:last-child$/;
P.querySelectorAll = function(s){ return LAST.test(s) ? QA.call(this, s.replace(LAST, '')).filter(e => !e.nextElementSibling) : QA.call(this, s); };
P.querySelector = function(s){ return LAST.test(s) ? this.querySelectorAll(s)[0] || null : Q1.call(this, s); };

// ── события: перехват сверху вниз, потом всплытие ──────────────────────────
const listen = o => {
  o.addEventListener = function(t, fn, opt){ const E = this._ev = this._ev || {}; (E[t] = E[t] || []).push({fn, cap: opt === true || !!(opt && opt.capture)}); };
  o.removeEventListener = function(t, fn){ if(this._ev && this._ev[t]) this._ev[t] = this._ev[t].filter(h => h.fn !== fn); };
};
listen(P); listen(doc); listen(win);
function send(el, type, extra){
  const way = []; for(let e = el; e; e = e.parentElement) way.push(e);
  way.push(doc, win);
  const ev = {type, target: el, touches: [], changedTouches: [], clientX: 200, clientY: 300, pointerId: 1, key: '', stop: false, defaultPrevented: false,
    preventDefault(){ this.defaultPrevented = true; }, stopPropagation(){ this.stop = true; }, ...extra};
  const run = (e, cap) => {
    ev.currentTarget = e;
    for(const h of ((e._ev || {})[type] || []).slice()) if(h.cap === cap) h.fn.call(e, ev);
    if(!cap && Object.prototype.hasOwnProperty.call(e, 'on' + type) && typeof e['on' + type] === 'function') e['on' + type].call(e, ev);   // el.oninput = …
  };
  for(const e of way.slice().reverse()){ if(ev.stop) return ev; run(e, true); }
  for(const e of way){ if(ev.stop) return ev; run(e, false); }
  return ev;
}
P.focus = function(){ const a = doc.activeElement; if(a === this) return; if(a && a.blur) a.blur(); doc.activeElement = this; send(this, 'focus'); send(this, 'focusin'); };
P.blur = function(){ if(doc.activeElement !== this) return; doc.activeElement = doc.body; send(this, 'blur'); send(this, 'focusout'); };

// ── мост STAR: всё, что ушло наружу, — в журнал ────────────────────────────
const LOG = [], bad = [], mem = {};
const net = {mode: '', slow: 0, calls: [], fly: 0, who: 'владелец'};
const said = k => (...a) => { LOG.push([k, ...a]); };
const http = async (method, p, body, who) => {
  const r = await fetch(D['адрес'] + p, {method, body: body ? JSON.stringify(body) : undefined,
    headers: {...D['шапки'][who || net.who], ...(body ? {'Content-Type': 'application/json'} : {})}});
  return {status: r.status, data: await r.json().catch(() => null)};
};
const H = {
  async req(method, p, body){
    net.calls.push([method, p, body]);
    if(net.mode === 'нет сети') throw new Error('сеть');
    net.fly++;
    try{
      if(net.slow) await wait(net.slow);
      const r = await http(method, p, body);
      if(net.mode === 'ответ потерян' && method === 'POST') throw new Error('сеть');
      if(net.mode === 'сбой' && method === 'POST') return {status: 500, data: null};
      return r;
    }finally{ net.fly--; }
  },
  blob: async p => 'blob:' + p,
  shrink: async () => 'data:image/jpeg;base64,' + Buffer.concat([Buffer.from([255, 216, 255]), Buffer.alloc(4000, 48)]).toString('base64'),
  copy: async t => { LOG.push(['copy', t]); return net.copy !== false; },
  feel: said('feel'), share: said('share'), dial: said('dial'), back: said('back'), period: said('period'), call: said('call'), chat: said('chat'),
  open: (n, p) => { LOG.push(['open', n, p]); }, salary: said('salary'), clock: () => '20:00', live: async () => 3,
  reach: x => x.link && x.link.state === 'open' && x.link.kind !== 'star' ? {key: x.name, sid: 's' + x.name} : null,
};
const root = doc.body.appendChild(doc.createElement('div')); root.id = 'ambar-hub';
const nav = {onLine: true};
const timers = [];
const AmbarHub = new Function('window', 'document', 'navigator', 'localStorage', 'matchMedia', 'CSS', 'requestAnimationFrame', 'addEventListener', 'removeEventListener',
  'getSelection', 'setInterval', 'URL', D['код'] + '\nreturn window.AmbarHub')(
  win, doc, nav, {getItem: k => (k in mem ? mem[k] : null), setItem: (k, v) => { mem[k] = String(v); }, removeItem: k => { delete mem[k]; }},
  q => ({matches: /reduce/.test(q), addEventListener(){}}), {escape: s => s}, f => setTimeout(f), win.addEventListener.bind(win), win.removeEventListener.bind(win),
  () => ({removeAllRanges(){}, addRange(){}}), f => timers.push(f), {createObjectURL: () => 'blob:' + Math.random(), revokeObjectURL(){}});
doc.createRange = () => ({selectNodeContents(){}});
process.on('unhandledRejection', e => bad.push('обещание: ' + String(e && e.stack || e).split('\n').slice(0, 3).join(' | ')));
process.on('uncaughtException', e => bad.push('сбой: ' + String(e && e.stack || e).split('\n').slice(0, 3).join(' | ')));
const ui = AmbarHub.mount(root, H);

// ── человек перед экраном ──────────────────────────────────────────────────
const wait = ms => new Promise(r => setTimeout(r, ms));
async function calm(){ for(let quiet = 0; quiet < 3;){ await wait(1); quiet = net.fly ? 0 : quiet + 1; } }
const all = (e, s) => e.querySelectorAll(s);
const seen = e => { for(let x = e; x; x = x.parentElement) if('hidden' in x.attrs || x.classList.contains('hb-retired')) return false; return true; };
const locked = e => { if(e.disabled || all(root, '.hb-saving').length) return true; for(let x = e; x; x = x.parentElement) if('inert' in x.attrs) return true; return false; };
const layer = () => all(root, '.hb-layer').filter(seen).at(-1) || null;
const view = () => root.querySelector('.hb-view');
const top = () => layer() || view();
const plain = e => (e ? e.textContent : '').replace(/[\s\u00a0]+/g, ' ').trim();
const words = e => { const out = []; const go = n => { for(const c of n.childNodes) if(c.text !== undefined){ const t = c.text.replace(/[\s\u00a0]+/g, ' ').trim(); if(t) out.push(t); } else if(c.tagName !== 'SVG' && !('hidden' in c.attrs)) go(c); }; if(e) go(e); return out.join(' / '); };
const label = b => b.getAttribute('aria-label') || '';
const button = (text, where) => { const a = all(where || top(), 'button,summary').filter(seen);
  return a.find(b => plain(b) === text) || a.find(b => label(b) === text) || a.find(b => plain(b).startsWith(text)) || a.find(b => plain(b).includes(text) || label(b).includes(text)) || null; };
const has = (text, where) => !!button(text, where);
async function tap(what, where){
  const b = typeof what === 'string' ? button(what, where) : what;
  if(!b) throw new Error('нет кнопки «' + what + '» · ' + view().dataset.route + ' · ' + words(top()).slice(0, 300));
  if(locked(b)) return false;
  send(b, 'pointerdown'); send(b, 'pointerup');
  if(/^(INPUT|TEXTAREA)$/.test(b.tagName)) b.focus(); else if(doc.activeElement && doc.activeElement !== doc.body && doc.activeElement.blur) doc.activeElement.blur();
  send(b, 'click'); await calm(); return true;
}
async function put(sel, text){
  const e = top().querySelector(sel); if(!e) throw new Error('нет поля ' + sel + ' · ' + words(top()).slice(0, 200));
  e.focus(); e.value = text; send(e, 'input'); send(e, 'change'); await wait(1); return e;
}
const flash = () => words(root.querySelector('.hb-flashes'));
const at = () => view().dataset.route;
const open = async (r, p, chain) => { ui.open(r, p || {}, chain || []); await calm(); };
const state = async who => (await http('GET', '/api/owner/hub', null, who)).data;
const posts = op => net.calls.filter(c => c[0] === 'POST' && (!op || (c[2] || {}).op === op));
const other = async (op, args) => { const s = await state('старший'); return (await http('POST', '/api/owner/hub/op', {op, args, seen: s.ver, op_id: 'x'.repeat(8) + Math.random().toString(36).slice(2, 12)}, 'старший')).status; };
const scroll = () => view().querySelector('.hb-pane') || view().querySelector('.hb-scroll');
const feels = () => LOG.filter(x => x[0] === 'feel').map(x => x[1]);

const checks = [], ok = (name, got, want) => { checks.push([name, got === undefined ? null : got, want]); };
const scenes = require(path.join(__dirname, 'hub_scenes.js'))({ui, tap, put, wait, calm, open, state, posts, other, flash, at, words, plain, view, layer, top, button, has, all, root, doc,
  win, nav, net, mem, LOG, bad, H, http, send, scroll, feels, timers, locked, seen, label, ok});
(async () => {
  let fall = '';
  try{ await scenes[D['сцена']](); await calm(); }catch(e){ fall = String(e && e.stack || e).split('\n').slice(0, 4).join(' | '); }
  fs.writeSync(1, '\n' + JSON.stringify({'пункты': checks, 'сбои': bad, 'обрыв': fall}) + '\n');
  process.exit(0);
})();
