'use strict';
/* Живая страница для тестов в node: малый DOM (mini_dom.js) и то, без чего не работают экраны с жестами и движением, —
 * свои часы, кадры, анимации, события с погружением и всплытием, захват пальца, теневое дерево, холст.
 *
 * Не браузер: стилей нет. Размер у элемента — из его style (left, top, width, height, translate), из таблицы «размеры»
 * (селектор → [ширина, высота, слева, сверху] или функция от элемента), иначе — как у родителя. Холст принимает всё и ничего не рисует.
 *
 *   const м = страница({ширина: 440, высота: 956, размеры: {'.tt-knob': [58, 58, 5, 5]}});
 *   м.исполнить(код)     — скрипт страницы
 *   await м.идут(1800)   — столько прошло: таймеры, кадры и ответы — по своим местам
 *   м.вниз(el, x, y); м.веди(x, y); м.вверх()        — палец; м.тап(el) — коротко, с click
 *   м.клавиша('ArrowRight', el)
 *   м.отдача             — что сказал вибромотор
 *   м.ошибки             — брошенное обработчиками и таймерами: страница при этом живёт дальше, как в браузере
 */
const vm = require('vm');
const {makeDocument, El, Text} = require('./mini_dom.js');

// ── чего малому DOM не хватает ─────────────────────────────────────────
class Style {
  setProperty(k, v){ this[k] = String(v); }
  removeProperty(k){ const was = this[k]; delete this[k]; return was || ''; }
  getPropertyValue(k){ return this[k] === undefined ? '' : String(this[k]); }
  set cssText(v){ for(const x of String(v).split(';')){ const i = x.indexOf(':'); if(i > 0) this[x.slice(0, i).trim()] = x.slice(i + 1).trim(); } }
}
const P = El.prototype, свойство = (имя, get, set) => Object.defineProperty(P, имя, {configurable: true, get, set});
свойство('style', function(){ return this._style; }, function(v){ this._style = new Style(); if(typeof v === 'string') this._style.cssText = v; });
свойство('parentNode', function(){ return this.parentElement; });
const сосед = (n, шаг, свой) => { const p = n.parentElement; if(!p) return null; const л = свой ? p.children : p.childNodes; return л[л.indexOf(n) + шаг] || null; };
свойство('nextSibling', function(){ return сосед(this, 1); });
свойство('previousSibling', function(){ return сосед(this, -1); });
свойство('nextElementSibling', function(){ return сосед(this, 1, true); });
свойство('previousElementSibling', function(){ return сосед(this, -1, true); });
свойство('firstChild', function(){ return this.childNodes[0] || null; });
свойство('lastChild', function(){ return this.childNodes.at(-1) || null; });
свойство('childElementCount', function(){ return this.children.length; });
for(const имя of ['hidden', 'inert']) свойство(имя, function(){ return имя in this.attrs; }, function(v){ if(v) this.attrs[имя] = ''; else delete this.attrs[имя]; });
for(const имя of ['type', 'title', 'href', 'src', 'alt']) свойство(имя, function(){ return this.attrs[имя] || ''; }, function(v){ this.attrs[имя] = String(v); });
свойство('innerText', function(){ return this.textContent; }, function(v){ this.textContent = v; });
свойство('isConnected', function(){ return корень(this) === this.ownerDocument.documentElement; });
свойство('clientWidth', function(){ return this._мир().размер(this, 0); });
свойство('clientHeight', function(){ return this._мир().размер(this, 1); });
свойство('offsetWidth', function(){ return this._мир().размер(this, 0); });
свойство('offsetHeight', function(){ return this._мир().размер(this, 1); });
свойство('offsetLeft', function(){ return this._мир().место(this)[0]; });
свойство('offsetTop', function(){ return this._мир().место(this)[1]; });
свойство('scrollHeight', function(){ return this._мир().размер(this, 1); });
свойство('scrollWidth', function(){ return this._мир().размер(this, 0); });
свойство('nodeName', function(){ return this.tagName; });
свойство('content', function(){ return this.tagName === 'TEMPLATE' ? this : undefined; }, function(v){ this.attrs.content = String(v); });
Object.defineProperty(Text.prototype, 'nodeName', {get(){ return '#text'; }});
for(const имя of ['nodeValue', 'data']) Object.defineProperty(Text.prototype, имя, {get(){ return this.text; }, set(v){ this.text = String(v); }});
const выше = n => n.parentElement || n.host || null;
// «:active» малый разбор селекторов не знает: нажатое помечает палец (м.вниз / м.вверх)
for(const имя of ['querySelector', 'querySelectorAll', 'matches', 'closest']){ const было = P[имя]; P[имя] = function(s){ return было.call(this, String(s).replace(/:active\b/g, '[active-now]')); }; }
const можно_в = n => { if(!n.isConnected || 'disabled' in n.attrs) return false; for(; n; n = выше(n)) if(n.hidden || n.inert) return false; return true; };
свойство('tabIndex', function(){ return this.attrs.tabindex != null ? +this.attrs.tabindex : /^(BUTTON|INPUT|TEXTAREA|A)$/.test(this.tagName) ? 0 : -1; }, function(v){ this.attrs.tabindex = String(v); });
const убрать = P._drop; P._drop = function(n){ const д = n.ownerDocument; if(д?.activeElement && n instanceof El && n.contains(д.activeElement)) д.activeElement = null; return убрать.call(this, n); };   // убрали — фокус ушёл
const корень = n => { while(выше(n)) n = выше(n); return n; };
const узел = (x, док) => x instanceof El || x instanceof Text ? x : Object.assign(new Text(String(x)), {ownerDocument: док});
Object.assign(P, {
  _мир(){ return this.ownerDocument.мир; },
  insertBefore(n, ref){
    if(!ref) return this.appendChild(n);
    if(n.parentElement) n.parentElement._drop(n);
    this.childNodes.splice(this.childNodes.indexOf(ref), 0, n); n.parentElement = this; return n; },
  append(...n){ n.forEach(x => this.appendChild(узел(x, this.ownerDocument))); },
  prepend(...n){ n.reverse().forEach(x => this.insertBefore(узел(x, this.ownerDocument), this.childNodes[0] || null)); },
  before(...n){ n.forEach(x => this.parentElement.insertBefore(узел(x), this)); },
  after(...n){ const д = this.nextSibling; n.forEach(x => this.parentElement.insertBefore(узел(x), д)); },
  removeChild(n){ this._drop(n); return n; },
  toggleAttribute(k, on){ on = on === undefined ? !this.hasAttribute(k) : !!on; if(on) this.setAttribute(k, ''); else this.removeAttribute(k); return on; },
  cloneNode(deep){
    const e = new this.constructor(this.ownerDocument, this.tagName); e.attrs = {...this.attrs}; Object.assign(e.style, this.style);
    if(deep) this.childNodes.forEach(x => e.appendChild(x instanceof El ? x.cloneNode(true) : new Text(x.text)));
    return e; },
  attachShadow(){
    const r = new El(this.ownerDocument, 'shadow-root'); r.host = this; this.shadowRoot = r;
    r.getElementById = id => r.querySelector('#' + id);
    Object.defineProperty(r, 'activeElement', {get(){ const a = this.ownerDocument.activeElement; return a && r.contains(a) ? a : null; }}); return r; },
  getRootNode(){ let n = this; while(n.parentElement) n = n.parentElement; return n; },
  getBoundingClientRect(){ const [x, y] = this._мир().место(this), w = this.clientWidth, h = this.clientHeight; return {x, y, left: x, top: y, width: w, height: h, right: x + w, bottom: y + h}; },
  getClientRects(){ for(let n = this; n; n = выше(n)) if(n.hidden) return []; return this.isConnected ? [this.getBoundingClientRect()] : []; },
  addEventListener(type, fn, o){
    o = typeof o === 'object' && o ? o : {capture: !!o};
    if(!fn || o.signal?.aborted) return;
    const л = this._listeners[type] = this._listeners[type] || [];
    if(!л.some(x => x.fn === fn && x.capture === !!o.capture)) л.push({fn, capture: !!o.capture, once: !!o.once});
    o.signal?.addEventListener('abort', () => P.removeEventListener.call(this, type, fn, o)); },
  removeEventListener(type, fn, o){
    const к = typeof o === 'object' && o ? !!o.capture : !!o;
    this._listeners[type] = (this._listeners[type] || []).filter(x => x.fn !== fn || x.capture !== к); },
  dispatchEvent(e){ return this._мир().событие(this, e.type, e); },
  animate(кадры, о){ return this._мир().движение(this, кадры, о); },
  getAnimations(){ return this._мир().движения.filter(д => д.el === this && д.playState === 'running'); },
  setPointerCapture(id){ this._мир().захват.set(id, this); },
  releasePointerCapture(id){ this._мир().отпустить(id, this); },
  hasPointerCapture(id){ return this._мир().захват.get(id) === this; },
  // спрятанное, выключенное и inert фокус не берут
  focus(){ const д = this.ownerDocument; if(д.activeElement === this || !можно_в(this)) return; д.activeElement?.blur(); д.activeElement = this; this._мир().событие(this, 'focus', {bubbles: false}); },
  blur(){ const д = this.ownerDocument; if(д.activeElement !== this) return; д.activeElement = null; this._мир().событие(this, 'blur', {bubbles: false}); },
  click(){ this._мир().тап(this); },
  scrollIntoView(){ this._мир().докрутили.push(this); },
  scrollTo(x, y){ this.scrollTop = typeof x === 'object' ? x.top || 0 : y || 0; },
  getContext(){ return this._холст = this._холст || холст(this); },
});

// Холст: принимает всё; написанное словами — в «надписи».
function холст(el){
  const c = {canvas: el, надписи: [], линий: 0}, краска = {addColorStop(){}};      // линий — сколько проведено с последней чистки
  return new Proxy(c, {
    get(o, k){
      if(k in o) return o[k];
      if(k === 'measureText') return s => ({width: String(s).length * 7, actualBoundingBoxAscent: 9, actualBoundingBoxDescent: 3});
      if(k === 'fillText') return s => { o.надписи.push(String(s)); };
      if(k === 'stroke') return () => { o.линий++; };
      if(k === 'clearRect') return () => { o.линий = 0; };
      if(/^create/.test(String(k))) return () => краска;
      if(k === 'getImageData') return (x, y, w, h) => ({data: new Uint8ClampedArray(w * h * 4), width: w, height: h});
      if(k === 'getTransform') return () => ({a: 1, b: 0, c: 0, d: 1, e: 0, f: 0});
      return typeof k === 'symbol' ? undefined : () => {};
    },
    set(o, k, v){ o[k] = v; return true; }});
}

const тихо = async () => { for(let i = 0; i < 3; i++) await new Promise(р => setImmediate(р)); };

function страница(о = {}){
  const doc = makeDocument(), размеры = Object.entries(о.размеры || {}), м = {doc, ошибки: [], отдача: [], докрутили: [], движения: [], захват: new Map(), память: {...(о.память || {})}};
  doc.мир = м; м.ширина = о.ширина || 440; м.высота = о.высота || 956;
  const зов = (f, ...а) => { try{ const r = f(...а); if(r && r.catch) r.catch(e => м.ошибки.push(String(e && e.message || e))); return r; }catch(e){ м.ошибки.push(String(e && e.message || e)); } };

  // ── часы ──
  let t = 0, счёт = 0; const дела = new Map(), начало = о.начало || Date.parse('2026-12-31T17:20:00Z');
  const завести = (f, ms, круг, ...а) => { дела.set(++счёт, {at: t + Math.max(0, +ms || 0), f, круг, а}); return счёт; };
  м.идут = async ms => {
    const конец = t + ms; await тихо();
    for(;;){
      const б = [...дела].filter(x => x[1].at <= конец).sort((a, b) => a[1].at - b[1].at || a[0] - b[0])[0];
      if(!б) break;
      const д = б[1]; t = Math.max(t, д.at); if(д.круг) д.at += д.круг; else дела.delete(б[0]);
      зов(д.f, ...д.а); await тихо();
    }
    t = конец; await тихо();
  };
  м.сейчас = () => начало + t;
  м.дел = () => [...дела.values()].filter(д => !д.движение).length;      // таймеры и кадры, без идущих анимаций
  class Дата extends Date{ constructor(...a){ if(a.length) super(...a); else super(начало + t); } static now(){ return начало + t; } }

  // ── место и размер ──
  const из_таблицы = el => { for(const [s, v] of размеры) if(el.matches(s)) return typeof v === 'function' ? v(el) : v; return null; };
  м.размер = (el, ось) => {
    const s = el.style[ось ? 'height' : 'width']; if(/^-?[\d.]+px$/.test(s || '')) return parseFloat(s);
    const v = из_таблицы(el); if(v && v[ось] != null) return v[ось];
    const п = выше(el); return п ? м.размер(п, ось) : ось ? м.высота : м.ширина;
  };
  м.место = el => {
    const п = выше(el), [x, y] = п ? м.место(п) : [0, 0], v = из_таблицы(el) || [], s = el.style, сдвиг = /translate(?:3d)?\((-?[\d.e-]+)px(?:,\s*(-?[\d.e-]+)px)?/.exec(s.transform || '') || [];
    return [x + (parseFloat(s.left) || v[2] || 0) + (+сдвиг[1] || 0), y + (parseFloat(s.top) || v[3] || 0) + (+сдвиг[2] || 0)];
  };

  // ── события: погружение, цель, всплытие ──
  const окно = {_listeners: {}}; for(const k of ['addEventListener', 'removeEventListener']) окно[k] = P[k];
  const док = {_listeners: {}};
  doc.elementFromPoint = () => м.сверху || null;                        // сверху — чужой экран поверх страницы, если проверке он нужен
  doc.addEventListener = P.addEventListener.bind(док); doc.removeEventListener = P.removeEventListener.bind(док);
  м.событие = (цель, type, поля) => {
    const путь = []; if(цель instanceof El) for(let n = цель; n; n = выше(n)) путь.push(n);
    if(цель !== окно) путь.push(док); путь.push(окно);
    const e = Object.assign({type, target: цель, button: 0, isPrimary: true, bubbles: true, timeStamp: t, detail: 0}, поля, {defaultPrevented: false});
    let стоп = false, сразу = false;
    e.preventDefault = () => { e.defaultPrevented = true; }; e.stopPropagation = () => { стоп = true; }; e.stopImmediatePropagation = () => { стоп = сразу = true; }; e.composedPath = () => путь.slice();
    const зовём = (n, фаза) => {
      e.currentTarget = n;
      for(const x of [...(n._listeners[type] || [])]) if(!сразу && (фаза === 'цель' || x.capture === (фаза === 'вниз'))){ if(x.once) n._listeners[type] = n._listeners[type].filter(y => y !== x); зов(x.fn.handleEvent ? x.fn.handleEvent.bind(x.fn) : x.fn.bind(n), e); }
      if(фаза !== 'вниз' && !сразу){ if(typeof n['on' + type] === 'function') зов(n['on' + type].bind(n), e); else if(n.attrs && n.attrs['on' + type]) зов(() => vm.runInContext('(function(event){' + n.attrs['on' + type] + '})', м.ctx).call(n, e)); }
    };
    // цель внутри теневого дерева снаружи видна как его хозяин
    const видна = n => { let x = цель; while(x instanceof El && n.getRootNode?.() !== x.getRootNode() && выше(x.getRootNode())) x = x.getRootNode().host; return x; };
    for(let i = путь.length - 1; i > 0 && !стоп; i--){ e.target = видна(путь[i]); зовём(путь[i], 'вниз'); }
    if(!стоп){ e.target = цель; зовём(путь[0], 'цель'); }
    for(let i = 1; i < путь.length && !стоп && e.bubbles; i++){ e.target = видна(путь[i]); зовём(путь[i], 'вверх'); }
    return !e.defaultPrevented;
  };
  м.окну = (type, поля) => м.событие(окно, type, поля);
  м.документу = (type, поля) => м.событие(док, type, поля);

  // ── палец ──
  const жив = el => { for(let n = el; n; n = выше(n)) if(n.attrs && ('inert' in n.attrs || ('disabled' in n.attrs && n === el))) return false; return true; };
  const пальцы = new Map();
  м.отпустить = (id, el) => { if(м.захват.get(id) !== el) return; м.захват.delete(id); м.событие(el, 'lostpointercapture', {pointerId: id}); };
  м.вниз = (el, x, y, id = 1) => { const r = el.getBoundingClientRect(); x ??= r.left + r.width / 2; y ??= r.top + r.height / 2; пальцы.set(id, {el, x, y}); for(let n = el; n; n = выше(n)) if(n.attrs) n.attrs['active-now'] = ''; if(жив(el)) м.событие(el, 'pointerdown', {pointerId: id, clientX: x, clientY: y, pointerType: 'touch'}); };
  const пальцем = (type, x, y, id) => { const п = пальцы.get(id); Object.assign(п, {x: x ?? п.x, y: y ?? п.y}); м.событие(м.захват.get(id) || п.el, type, {pointerId: id, clientX: п.x, clientY: п.y, pointerType: 'touch'}); return п; };
  м.веди = (x, y, id = 1) => { пальцем('pointermove', x, y, id); };
  м.вверх = (x, y, id = 1, type = 'pointerup') => { const п = пальцы.get(id); for(let n = п?.el; n; n = выше(n)) if(n.attrs) delete n.attrs['active-now']; пальцем(type, x, y, id); const к = м.захват.get(id); if(к) м.отпустить(id, к); пальцы.delete(id); };
  м.тап = (el, поля) => { const d = жив(el); м.вниз(el); м.вверх(); if(d && el.isConnected) м.событие(el, 'click', {detail: 1, pointerId: 1, ...поля}); };
  м.клавиша = (key, el, поля) => { const к = {key, code: key, repeat: false, ...поля}; м.событие(el || doc.activeElement || doc.body, 'keydown', к); м.событие(el || doc.activeElement || doc.body, 'keyup', к); };
  // Tab: не взяла страница сама — фокус идёт дальше по разметке, как в браузере: сквозь тени, мимо спрятанного и inert
  м.таб = назад => {
    const был = doc.activeElement; if(!м.событие(был || doc.body, 'keydown', {key: 'Tab', code: 'Tab', repeat: false, shiftKey: !!назад})) return;
    const все = [], иди = n => { все.push(n); if(n.shadowRoot) n.shadowRoot.children.forEach(иди); n.children.forEach(иди); }; иди(doc.documentElement);
    const i = все.indexOf(был), дальше = (назад ? все.slice(0, Math.max(0, i)).reverse() : все.slice(i + 1)).find(n => n.tabIndex >= 0 && можно_в(n));
    if(дальше) дальше.focus(); else был?.blur(); };

  // ── движение ──
  м.движение = (el, кадры, о) => {
    const мс = typeof о === 'number' ? о : (+о?.duration || 0) + (+о?.delay || 0);
    const д = {el, кадры, playState: 'running', onfinish: null, oncancel: null, currentTime: 0, effect: {getTiming: () => о, getComputedTiming: () => ({progress: 0})},
      cancel(){ if(д.playState === 'running'){ clearTimeout_(таймер); д.playState = 'idle'; нет(new Error('cancel')); д.oncancel?.(); } }, finish(){ clearTimeout_(таймер); кончить(); }, commitStyles(){}, pause(){}, play(){}, reverse(){}, updatePlaybackRate(){},
      addEventListener(т, f){ if(т === 'finish') д.onfinish = f; if(т === 'cancel') д.oncancel = f; }};
    let да, нет; д.finished = new Promise((a, b) => { да = a; нет = b; }); д.finished.catch(() => {});
    const кончить = () => { if(д.playState !== 'running') return; д.playState = 'finished'; да(д); if(д.onfinish) зов(д.onfinish.bind(д), {}); };
    const таймер = завести(кончить, мс); дела.get(таймер).движение = true; м.движения.push(д); return д;
  };
  const clearTimeout_ = id => { дела.delete(id); };

  class Картинка extends El{
    constructor(){ super(doc, 'img'); this.complete = false; this.naturalWidth = this.naturalHeight = 256; }
    set src(v){ this.attrs.src = String(v); м.картинки.push(String(v)); завести(() => { this.complete = true; м.событие(this, 'load'); }, 5); }
    get src(){ return this.attrs.src || ''; }
    async decode(){}
  }
  м.картинки = [];
  const вибро = {impactOccurred: x => { м.отдача.push(x); }, notificationOccurred: x => { м.отдача.push(x); }, selectionChanged: () => { м.отдача.push('выбор'); }};
  const стили = {paddingTop: '0px', paddingRight: '0px', paddingBottom: '0px', paddingLeft: '0px', opacity: '1', ...(о.стили || {})};
  const ctx = м.ctx = Object.assign(окно, {console, JSON, Math, Promise, Object, Array, String, Number, Boolean, Error, TypeError, RangeError, Map, Set, WeakMap, WeakSet, Symbol, RegExp, Proxy, Reflect, Intl, URL, URLSearchParams, Uint8Array, Uint8ClampedArray, Float32Array, Float64Array, parseInt, parseFloat, isNaN, isFinite, encodeURIComponent, decodeURIComponent, AbortController, structuredClone, queueMicrotask,
    Date: Дата, performance: {now: () => t}, setTimeout: (f, ms, ...а) => завести(f, ms, 0, ...а), setInterval: (f, ms, ...а) => завести(f, ms, Math.max(1, ms), ...а), clearTimeout: clearTimeout_, clearInterval: clearTimeout_,
    requestAnimationFrame: f => завести(() => f(t), 16), cancelAnimationFrame: clearTimeout_,
    document: doc, HTMLElement: El, Element: El, Node: El, HTMLCanvasElement: El, Image: Картинка, Path2D: class { constructor(d){ this.d = d; } addPath(){} moveTo(){} lineTo(){} arc(){} closePath(){} rect(){} roundRect(){} bezierCurveTo(){} quadraticCurveTo(){} },
    DOMMatrix: class { translate(){ return this; } scale(){ return this; } rotate(){ return this; } multiply(){ return this; } }, DOMRect: class { constructor(x, y, w, h){ Object.assign(this, {x, y, left: x, top: y, width: w, height: h, right: x + w, bottom: y + h}); } },
    innerWidth: м.ширина, innerHeight: м.высота, devicePixelRatio: 2, navigator: {userAgent: о.агент || 'iPhone', deviceMemory: о.гигабайт, vibrate(){ м.отдача.push('вибрация'); }}, location: {search: '', hash: '', origin: 'https://стенд', reload(){ м.заново = (м.заново || 0) + 1; }},
    localStorage: {getItem: k => k in м.память ? м.память[k] : null, setItem(k, v){ м.память[k] = String(v); }, removeItem(k){ delete м.память[k]; }},
    getComputedStyle: el => new Proxy({}, {get: (x, k) => k === 'getPropertyValue' ? s => el.style.getPropertyValue(s) || стили[s] || '' : el.style[k] !== undefined ? String(el.style[k]) : стили[k] ?? ''}),
    matchMedia: q => ({matches: !!(о.медиа || []).some(x => q.includes(x)), media: q, addEventListener(){}, removeEventListener(){}, addListener(){}, removeListener(){}}),
    ResizeObserver: class { constructor(f){ this.f = f; } observe(){ м.наблюдают = (м.наблюдают || []).concat(this.f); } unobserve(){} disconnect(){ м.наблюдают = (м.наблюдают || []).filter(f => f !== this.f); } },
    createImageBitmap: async x => x, CSS: {supports: () => true, escape: s => String(s)}, Telegram: {WebApp: {initDataUnsafe: {user: {id: о.кто || 1}}, HapticFeedback: вибро, onEvent(){}}}});
  Object.assign(ctx, о.вещи || {}); ctx.window = ctx.self = ctx.globalThis = ctx;
  doc.createElementNS = (ns, tag) => doc.createElement(tag); doc.createTextNode = s => new Text(String(s)); doc.defaultView = ctx; doc.fonts = {ready: Promise.resolve(), load: async () => [], add(){}};
  if(о.тело) doc.body.innerHTML = о.тело;
  vm.createContext(ctx);
  м.исполнить = код => vm.runInContext(код, ctx);
  м.зов = зов; м.тихо = тихо; м.$ = s => doc.querySelector(s); м.$$ = s => doc.querySelectorAll(s);
  // экран стал другим: повернули планшет, сузили окно
  м.экран = async (w, h) => { м.ширина = ctx.innerWidth = w; м.высота = ctx.innerHeight = h; м.окну('resize'); (м.наблюдают || []).forEach(f => зов(f, [])); await м.идут(400); };
  // приложение свернули и вернули
  м.свернуть = async да => { doc.hidden = !!да; doc.visibilityState = да ? 'hidden' : 'visible'; м.документу('visibilitychange'); await тихо(); };
  return м;
}

module.exports = {страница, тихо, El, Text};
