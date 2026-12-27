'use strict';
/* Малый DOM для тестов окон в node.
 *
 * Окна панели оператора пишут разметку сами (innerHTML) и потом чинят её на
 * месте: querySelector, classList, value поля. Чтобы гонять настоящий файл окна
 * нажатиями, а не подделывать под него элементы по одному, здесь разбор
 * разметки в дерево и поиск по простым селекторам. Не браузер: раскладки,
 * стилей и всплытия событий нет.
 *
 *   const {makeDocument} = require('./mini_dom.js');
 *   const document = makeDocument();
 *   el.click()        — исполняет встроенный onclick="…" (this — сам элемент)
 *                       и обработчик, поставленный свойством (el.onclick = fn)
 *   el.fire('change') — то же для любого on<событие>
 *   el.focus() / el.blur() — document.activeElement
 *   document.paints[id] — сколько раз элементу с этим id писали innerHTML
 *   el.scrollTop      — запись innerHTML сбрасывает его в ноль: строже браузера
 *                       (тот держит прокрутку, пока содержимому хватает высоты),
 *                       зато окно, которое перерисовало список и не вернуло
 *                       прокрутку само, здесь видно
 *
 * Селекторы: тег, #id, .класс, [атрибут], [атрибут="значение"] (и ^= $= *=),
 * их сочетания, потомок (пробел) и ребёнок (>), перечисление через запятую,
 * :not(простой селектор) и :scope (элемент, у которого спросили).
 *
 * Правка узлов на месте (так перерисовывают себя страницы ревизии,
 * vendor/ambar-rev.js): nodeType, attributes, isEqualNode, replaceWith,
 * replaceChildren, insertAdjacentHTML — у элементов и у текста.
 */
const VOID = new Set(['input', 'img', 'br', 'hr', 'meta', 'link', 'path', 'circle', 'rect', 'line',
                      'ellipse', 'polyline', 'polygon', 'stop', 'use']);
const ENT = {amp: '&', lt: '<', gt: '>', quot: '"', '#39': "'", nbsp: ' '};
const decode = s => String(s).replace(/&(amp|lt|gt|quot|#39|nbsp);/g, (m, k) => ENT[k]);
const encode = s => String(s).replace(/[&<>]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;'}[c]));
const encodeAttr = s => String(s).replace(/[&"]/g, c => ({'&': '&amp;', '"': '&quot;'}[c]));

class Text {
  constructor(t){ this.text = t; this.parentElement = null; }
  get nodeType(){ return 3; }
  get textContent(){ return this.text; }
  isEqualNode(o){ return o instanceof Text && o.text === this.text; }
  remove(){ if(this.parentElement) this.parentElement._drop(this); }
  replaceWith(n){ swap(this, n); }
}
// Поставить узел n на место узла old.
function swap(old, n){
  const p = old.parentElement; if(!p || old === n) return;
  if(n.parentElement) n.parentElement._drop(n);
  p.childNodes[p.childNodes.indexOf(old)] = n; n.parentElement = p; old.parentElement = null;
}
let SCOPE = null;            // у кого спросили: его и значит :scope

// ── селекторы ──────────────────────────────────────────────────────────────
function splitChain(s){
  const out = []; let cur = '', depth = 0, quote = '', comb = ' ';
  const push = () => { if(cur){ out.push({comb, m: compile(cur)}); cur = ''; comb = ' '; } };
  for(const ch of s.trim()){
    if(quote){ cur += ch; if(ch === quote) quote = ''; continue; }
    if(ch === '"' || ch === "'"){ quote = ch; cur += ch; continue; }
    if(ch === '[' || ch === '('){ depth++; cur += ch; continue; }
    if(ch === ']' || ch === ')'){ depth--; cur += ch; continue; }
    if(depth){ cur += ch; continue; }
    if(ch === '>'){ push(); comb = '>'; continue; }
    if(/\s/.test(ch)){ push(); continue; }
    cur += ch;
  }
  push();
  return out;
}
function splitList(sel){
  const out = []; let cur = '', depth = 0, quote = '';
  for(const ch of String(sel)){
    if(quote){ cur += ch; if(ch === quote) quote = ''; continue; }
    if(ch === '"' || ch === "'"){ quote = ch; cur += ch; continue; }
    if(ch === '[' || ch === '(') depth++;
    if(ch === ']' || ch === ')') depth--;
    if(ch === ',' && !depth){ out.push(cur); cur = ''; continue; }
    cur += ch;
  }
  if(cur.trim()) out.push(cur);
  return out.map(splitChain).filter(c => c.length);
}
function compile(comp){
  const m = {tag: null, id: null, cls: [], attrs: [], not: [], scope: false};
  const re = /([a-zA-Z][\w-]*|\*)|#([\w-]+)|\.([\w-]+)|\[([\w-]+)(?:([\^$*]?=)(?:"([^"]*)"|'([^']*)'|([^\]]*)))?\]|:not\(([^()]*)\)|:(scope)/y;
  let i = 0;
  while(i < comp.length){
    re.lastIndex = i;
    const x = re.exec(comp);
    if(!x) throw new Error('mini_dom: селектор не разобран: ' + comp);
    if(x[1]){ if(x[1] !== '*') m.tag = x[1].toUpperCase(); }
    else if(x[2]) m.id = x[2];
    else if(x[3]) m.cls.push(x[3]);
    else if(x[9] !== undefined) m.not.push(compile(x[9].trim()));
    else if(x[10]) m.scope = true;
    else m.attrs.push({name: x[4].toLowerCase(), op: x[5] || '',
                       val: x[6] !== undefined ? x[6] : x[7] !== undefined ? x[7] : x[8] !== undefined ? x[8] : ''});
    i = re.lastIndex;
  }
  return m;
}
function matchComp(el, m){
  if(m.scope && el !== SCOPE) return false;
  if(m.not.length && m.not.some(n => matchComp(el, n))) return false;
  if(m.tag && el.tagName !== m.tag) return false;
  if(m.id && el.attrs.id !== m.id) return false;
  if(m.cls.length){ const have = el._classes(); if(!m.cls.every(c => have.includes(c))) return false; }
  for(const a of m.attrs){
    if(!(a.name in el.attrs)) return false;
    const v = String(el.attrs[a.name]);
    if(a.op === '=' && v !== a.val) return false;
    if(a.op === '^=' && !v.startsWith(a.val)) return false;
    if(a.op === '$=' && !v.endsWith(a.val)) return false;
    if(a.op === '*=' && !v.includes(a.val)) return false;
  }
  return true;
}
function matchChain(el, chain, i){
  if(!matchComp(el, chain[i].m)) return false;
  if(i === 0) return true;
  let p = el.parentElement;
  if(chain[i].comb === '>') return !!p && matchChain(p, chain, i - 1);
  for(; p; p = p.parentElement) if(matchChain(p, chain, i - 1)) return true;
  return false;
}
const matchAny = (el, list) => list.some(chain => matchChain(el, chain, chain.length - 1));
const scoped = (el, fn) => { const was = SCOPE; SCOPE = el; try{ return fn(); } finally{ SCOPE = was; } };

// ── элемент ────────────────────────────────────────────────────────────────
class El {
  constructor(doc, tag){
    this.ownerDocument = doc; this.tagName = String(tag).toUpperCase(); this.attrs = {};
    this.childNodes = []; this.parentElement = null; this.scrollTop = 0; this.style = {};
    this._value = undefined; this._listeners = {};
    const el = this;
    this.classList = {
      add(...c){ const s = new Set(el._classes()); c.forEach(x => s.add(x)); el.attrs.class = [...s].join(' '); },
      remove(...c){ el.attrs.class = el._classes().filter(x => !c.includes(x)).join(' '); },
      contains: c => el._classes().includes(c),
      toggle(c, force){ const on = force === undefined ? !this.contains(c) : !!force;
        if(on) this.add(c); else this.remove(c); return on; }};
    this.dataset = new Proxy({}, {
      get: (t, k) => typeof k === 'string' ? el.attrs['data-' + k.replace(/[A-Z]/g, c => '-' + c.toLowerCase())] : undefined,
      set: (t, k, v) => { el.attrs['data-' + String(k).replace(/[A-Z]/g, c => '-' + c.toLowerCase())] = String(v); return true; },
      // «delete el.dataset.x» убирает атрибут, как в браузере
      deleteProperty: (t, k) => { delete el.attrs['data-' + String(k).replace(/[A-Z]/g, c => '-' + c.toLowerCase())]; return true; }});
  }
  _classes(){ return String(this.attrs.class || '').split(/\s+/).filter(Boolean); }
  get id(){ return this.attrs.id || ''; }
  set id(v){ this.attrs.id = String(v); }
  get className(){ return this.attrs.class || ''; }
  set className(v){ this.attrs.class = String(v); }
  get disabled(){ return 'disabled' in this.attrs; }
  set disabled(v){ if(v) this.attrs.disabled = ''; else delete this.attrs.disabled; }
  get value(){ return this._value !== undefined ? this._value : (this.attrs.value || ''); }
  set value(v){ this._value = String(v); }
  getAttribute(k){ k = String(k).toLowerCase(); return k in this.attrs ? this.attrs[k] : null; }
  setAttribute(k, v){ this.attrs[String(k).toLowerCase()] = String(v); }
  hasAttribute(k){ return String(k).toLowerCase() in this.attrs; }
  removeAttribute(k){ delete this.attrs[String(k).toLowerCase()]; }
  get children(){ return this.childNodes.filter(n => n instanceof El); }
  get firstElementChild(){ return this.children[0] || null; }
  get lastElementChild(){ const c = this.children; return c[c.length - 1] || null; }
  appendChild(n){ if(n.parentElement) n.parentElement._drop(n); n.parentElement = this; this.childNodes.push(n); return n; }
  append(...n){ n.forEach(x => this.appendChild(x)); }
  _drop(n){ this.childNodes = this.childNodes.filter(x => x !== n); n.parentElement = null; }
  remove(){ if(this.parentElement) this.parentElement._drop(this); }
  contains(n){ for(; n; n = n.parentElement) if(n === this) return true; return false; }
  _clear(){
    const a = this.ownerDocument.activeElement;
    if(a && a !== this && this.contains(a)) this.ownerDocument.activeElement = null;
    this.childNodes.forEach(n => { n.parentElement = null; });
    this.childNodes = [];
  }
  get innerHTML(){ return this.childNodes.map(n => n instanceof Text ? encode(n.text) : n.outerHTML).join(''); }
  set innerHTML(html){
    this._clear();
    parseInto(this.ownerDocument, this, String(html));
    this.scrollTop = 0;
    if(this.id) this.ownerDocument.paints[this.id] = (this.ownerDocument.paints[this.id] || 0) + 1;
  }
  get outerHTML(){
    const t = this.tagName.toLowerCase();
    const a = Object.entries(this.attrs).map(([k, v]) => ` ${k}="${encodeAttr(v)}"`).join('');
    return VOID.has(t) ? `<${t}${a}>` : `<${t}${a}>${this.innerHTML}</${t}>`;
  }
  get textContent(){ return this.childNodes.map(n => n instanceof Text ? n.text : n.textContent).join(''); }
  set textContent(v){ this._clear(); const t = new Text(String(v)); t.parentElement = this; this.childNodes.push(t); }
  _walk(fn){ for(const c of this.children){ if(fn(c) === false) return false; if(c._walk(fn) === false) return false; } return true; }
  querySelectorAll(sel){ const list = splitList(sel), out = [];
    scoped(this, () => this._walk(e => { if(matchAny(e, list)) out.push(e); })); return out; }
  querySelector(sel){ const list = splitList(sel); let hit = null;
    scoped(this, () => this._walk(e => { if(matchAny(e, list)){ hit = e; return false; } })); return hit; }
  matches(sel){ return scoped(this, () => matchAny(this, splitList(sel))); }
  closest(sel){ const list = splitList(sel);
    return scoped(this, () => { for(let e = this; e; e = e.parentElement) if(matchAny(e, list)) return e; return null; }); }
  get nodeType(){ return 1; }
  get attributes(){ return Object.entries(this.attrs).map(([name, value]) => ({name, value})); }
  isEqualNode(o){ return o instanceof El && o.outerHTML === this.outerHTML; }
  replaceWith(n){ swap(this, n); }
  replaceChildren(...n){ this._clear(); n.forEach(x => this.appendChild(x)); }
  insertAdjacentHTML(pos, html){
    const tmp = new El(this.ownerDocument, 'div'); parseInto(this.ownerDocument, tmp, String(html));
    const nodes = tmp.childNodes; tmp.childNodes = [];
    const into = pos === 'beforeend' || pos === 'afterbegin' ? this : this.parentElement;
    const at = pos === 'beforeend' ? this.childNodes.length : pos === 'afterbegin' ? 0
      : into.childNodes.indexOf(this) + (pos === 'afterend' ? 1 : 0);
    nodes.forEach(x => { x.parentElement = into; });
    into.childNodes.splice(at, 0, ...nodes);
  }
  addEventListener(type, fn){ (this._listeners[type] = this._listeners[type] || []).push(fn); }
  removeEventListener(type, fn){ this._listeners[type] = (this._listeners[type] || []).filter(f => f !== fn); }
  fire(type, extra){
    const ev = Object.assign({type, target: this, currentTarget: this, preventDefault(){}, stopPropagation(){}}, extra || {});
    const code = this.attrs['on' + type];
    let res;
    if(code) res = new Function('event', code).call(this, ev);
    // обработчик, поставленный свойством: el.onclick = () => …
    if(Object.prototype.hasOwnProperty.call(this, 'on' + type) && typeof this['on' + type] === 'function')
      res = this['on' + type].call(this, ev);
    (this._listeners[type] || []).slice().forEach(f => f.call(this, ev));
    return res;
  }
  click(){ if(this.disabled) return; return this.fire('click'); }
  focus(){ const d = this.ownerDocument;
    if(d.activeElement === this) return;
    if(d.activeElement) d.activeElement.blur();
    d.activeElement = this; this.fire('focus'); }
  blur(){ const d = this.ownerDocument; if(d.activeElement !== this) return; d.activeElement = null; this.fire('blur'); }
  select(){}
  scrollIntoView(){}
  getBoundingClientRect(){ return {left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0}; }
}

// ── разбор разметки ────────────────────────────────────────────────────────
function parseInto(doc, parent, html){
  const re = /<!--[\s\S]*?-->|<\/([a-zA-Z][\w-]*)\s*>|<([a-zA-Z][\w-]*)((?:\s+[^\s"'<>\/=]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'=<>`]+))?)*)\s*(\/?)>|([^<]+|<)/g;
  const stack = [parent]; let m;
  while((m = re.exec(html))){
    const top = stack[stack.length - 1];
    if(m[1]){
      const tag = m[1].toUpperCase();
      for(let i = stack.length - 1; i > 0; i--) if(stack[i].tagName === tag){ stack.length = i; break; }
    }else if(m[2]){
      const el = new El(doc, m[2]);
      const are = /([^\s"'<>\/=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?/g; let a;
      while((a = are.exec(m[3])))
        el.attrs[a[1].toLowerCase()] = decode(a[2] !== undefined ? a[2] : a[3] !== undefined ? a[3] : a[4] !== undefined ? a[4] : '');
      top.appendChild(el);
      if(!m[4] && !VOID.has(m[2].toLowerCase())) stack.push(el);
    }else if(m[5] !== undefined){
      const t = new Text(decode(m[5])); t.parentElement = top; top.childNodes.push(t);
    }
  }
}

function makeDocument(){
  const doc = {activeElement: null, hidden: false, paints: {}};
  doc.documentElement = new El(doc, 'html');
  doc.head = doc.documentElement.appendChild(new El(doc, 'head'));
  doc.body = doc.documentElement.appendChild(new El(doc, 'body'));
  doc.createElement = tag => new El(doc, tag);
  doc.getElementById = id => { let hit = null;
    doc.documentElement._walk(e => { if(e.attrs.id === String(id)){ hit = e; return false; } }); return hit; };
  doc.querySelector = sel => doc.documentElement.querySelector(sel);
  doc.querySelectorAll = sel => doc.documentElement.querySelectorAll(sel);
  doc.addEventListener = () => {};
  doc.removeEventListener = () => {};
  return doc;
}

module.exports = {makeDocument, El, Text};
