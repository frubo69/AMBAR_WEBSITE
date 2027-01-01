"""Движение в «Связи», как в телеграме (владелец, 31 дек 2026: «озузении максимально проработанного дизайна и анимаций…
и экран за чатом не просто на есте тупо стоит»).

Правило. Верхний экран едет листом, нижний под ним — втрое медленнее и чуть темнее; палец ведёт тот же ход, что и нажатие, и
ловит его на полпути. Плеер едет со своим экраном, место под него меняется одним махом. Из карточки чат выезжает поверх неё.
Ленту за новым сообщением, поле и смахнутое сообщение везёт приложение: страница пишет, чему сколько ехать, в ячейки матрицы,
от которых картинка не меняется. В браузере всё то же делает страница.

  А. Договор с приложением: пружина и числа подписей — те же, что читают Passage.swift и KeyboardLift.swift; слова обеих сторон.
  Б. team_ui/glide.js — ход листа: дорога, нажатие, палец, поимка на ходу, уйдёт или вернётся.
  В. Карточки: что под ними, кто их уносит, плеер и его двойник, место под плеер, чат поверх карточки.
  Г. team_ui/adapter.js и letters.js: подъём ленты, складывание поля, ответ смахиванием, цвет пузырей, первый кадр движения.
  Д. Запись в приложении: что говорит страница и что слышит.
  Е. team_ui/passage.js — чат над списком: шапка стоит, а её кнопки перетекают в кнопки списка.
  Ж. Вкладки: прежняя тает поверх новой, и темноты между ними нет.
  З. Окна и меню: уходят, а не пропадают; раздел при этом свободен сразу.
  И. Чуткость: порчи. Поймана — только провалом пункта, а не тем, что прогон упал.

Как это выглядит, смотрели по кадрам съёмки в симуляторе айфона; здесь — чтобы не разошлось потом.

    python3 tools/test_team_motion.py [--без-порч] [--порча=<слово>]
"""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ФАЙЛЫ = {"ход": "team_ui/glide.js", "переход": "team_ui/passage.js", "связка": "team_ui/adapter.js", "буквы": "team_ui/letters.js",
         "вид": "team_ui/host.css", "сборщик": "tools/build_team_ui.py"}
ПРИЛОЖЕНИЕ = {"лист": "ios/STAR/Page/Passage.swift", "подъём": "ios/STAR/Page/KeyboardLift.swift", "экран": "ios/STAR/Page/PageScreen.swift",
              "мост": "ios/STAR/Page/Bridge.swift", "запись": "ios/STAR/Record/Recorder.swift", "почта": "ios/STAR/Record/Mail.swift"}
ВСЕГО = [0]

JS = r"""
const vm = require('vm'), {коды: D, числа: Ч, нажатие: НАЖАТИЕ} = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {}, БЕДЫ = [];
process.on('unhandledRejection', e => { БЕДЫ.push('обещание: ' + (e && e.message || e)); });
for(const [имя, код] of Object.entries(D)){
  try{ new vm.Script(код); }catch(e){ console.log(JSON.stringify({__разбор: имя + ': ' + e.message})); process.exit(0); }
}
const круг = x => Math.round(x * 100) / 100, миг = () => new Promise(r => setImmediate(r));

// ── выборка: столько CSS, сколько понимают проверяемые файлы ──
const делить = (s, знак) => { const a = []; let г = 0, н = 0; for(let i = 0; i < s.length; i++){ if('(['.includes(s[i])) г++; else if(')]'.includes(s[i])) г--; else if(!г && s[i] === знак){ a.push(s.slice(н, i)); н = i + 1; } }
  a.push(s.slice(н)); return a.map(x => x.trim()); };
const шаги = s => { const a = []; let г = 0, т = '', связь = ''; for(const c of s.trim()){ if('(['.includes(c)) г++; if(')]'.includes(c)) г--;
    if(!г && (c === ' ' || c === '>')){ if(т){ a.push([связь, т]); т = ''; связь = ' '; } if(c === '>') связь = '>'; } else т += c; } if(т) a.push([связь, т]); return a; };
const ПРОСТОЕ = /^(?::(is|not|has|where)\(|(:scope|:first-child)|\[([\w-]+)(?:="?([^\]"]*)"?)?\]|\.([\p{L}\w-]+)|#([\w-]+)|(\*)|([\w-]+))/u;
function простое(el, s, корень){
  while(s){ const м = ПРОСТОЕ.exec(s); if(!м) throw Error('не разобрал «' + s + '»'); let длина = м[0].length, да;
    if(м[1]){ let г = 1, i = длина; for(; г; i++){ if(s[i] === '(') г++; if(s[i] === ')') г--; } const внутри = s.slice(длина, i - 1); длина = i;
      да = м[1] === 'has' ? el.потомки().some(x => подходит(x, внутри, корень)) : подходит(el, внутри, корень) !== (м[1] === 'not'); }
    else да = м[2] ? (м[2] === ':scope' ? el === корень : !el.previousElementSibling) : м[3] ? el.attrs.has(м[3]) && (м[4] === undefined || el.attrs.get(м[3]) === м[4]) : м[5] ? el.classList.contains(м[5]) : м[6] ? el.id === м[6] : м[7] ? true : el.tag === м[8];
    if(!да) return false; s = s.slice(длина); }
  return true;
}
function подходит(el, s, корень){ return делить(s, ',').some(один => { const ш = шаги(один);
  const иду = (e, i) => { if(!e || !простое(e, ш[i][1], корень)) return false; if(!i) return true; if(ш[i][0] === '>') return иду(e.parentElement, i - 1);
    for(let p = e.parentElement; p; p = p.parentElement) if(иду(p, i - 1)) return true; return false; };
  return иду(el, ш.length - 1); }); }

// ── страница, часы и анимации ──
function мир({спокойно = false, есть = true, скрыта = false} = {}){
  let сейчас = 1000, номер = 0; const кадры = [], таймеры = new Map(), ходы = [], глаза = [], размеры = [];
  const весть = (el, имя) => { for(const г of глаза) if(г.пары.some(([e, o]) => e === el && (!o.attributeFilter || o.attributeFilter.includes(имя)))) г.позвать(); };
  class MutationObserver { constructor(f){ this.f = f; this.пары = []; глаза.push(this); } observe(el, o){ this.пары.push([el, o]); } disconnect(){ this.пары = []; this.ждёт = false; }
    позвать(){ if(this.ждёт) return; this.ждёт = true; queueMicrotask(() => { if(this.ждёт){ this.ждёт = false; this.f(); } }); } }
  class ResizeObserver { constructor(f){ this.f = f; this.на = []; размеры.push(this); } observe(el){ this.на.push(el); } disconnect(){ this.на = []; } }
  const стиль = el => { const p = new Map(), set = (k, v) => { v = v === undefined || v === null ? '' : String(v); if((p.get(k) || '') === v) return; if(v) p.set(k, v); else p.delete(k); весть(el, 'style'); };
    return new Proxy({}, {get: (_, k) => k === 'setProperty' ? set : k === 'removeProperty' ? n => set(n, '') : k === 'getPropertyValue' ? n => p.get(n) || '' : k === 'cssText' ? [...p].map(x => x.join(':')).join(';') : p.get(k) || '',
      set: (_, k, v) => { if(k === 'cssText'){ p.clear(); for(const x of String(v).split(';')){ const i = x.indexOf(':'); if(i > 0) p.set(x.slice(0, i), x.slice(i + 1)); } весть(el, 'style'); } else if(!(k === 'zIndex' && Number.isNaN(v))) set(k, v); return true; }}); };
  // Кривая CSS: ход от времени.
  const кривая = s => { const м = /cubic-bezier\(([^)]+)\)/.exec(s || ''); if(!м) return s === 'ease-out' ? кривая('cubic-bezier(0,0,.58,1)') : x => x; const [x1, y1, x2, y2] = м[1].split(',').map(Number), b = (t, a, c) => 3 * a * t * (1 - t) ** 2 + 3 * c * t * t * (1 - t) + t ** 3;
    return x => { if(x <= 0 || x >= 1) return x; let н = 0, в = 1; for(let i = 0; i < 40; i++){ const t = (н + в) / 2; if(b(t, x1, x2) < x) н = t; else в = t; } return b((н + в) / 2, y1, y2); }; };
  class Ход {
    constructor(el, frames, o){ Object.assign(this, {el, frames, o: typeof o === 'number' ? {duration: o} : o || {}, playbackRate: 1, playState: 'running', с: сейчас, было: 0}); this.id = this.o.id || ''; this.ждать(); ходы.push(this); }
    ждать(){ this.finished = new Promise((да, нет) => { this.да = да; this.нет = нет; }); this.finished.catch(() => {}); }
    get конец(){ return (this.o.delay || 0) + (this.o.duration || 0); }
    get currentTime(){ return this.playState === 'running' ? Math.max(0, Math.min(this.конец, this.было + (сейчас - this.с) * this.playbackRate)) : this.было; }
    pause(){ this.было = this.currentTime; this.playState = 'paused'; }
    play(){ if(this.playState === 'finished') this.было = 0; this.с = сейчас; this.playState = 'running'; }
    reverse(){ this.было = this.currentTime; this.playbackRate *= -1; this.с = сейчас; this.playState = 'running'; }
    cancel(){ if(this.playState === 'idle') return; const шёл = this.playState !== 'finished'; this.playState = 'idle'; if(шёл) this.нет(Error('снята')); }
    тик(){ if(this.playState !== 'running') return; const t = this.currentTime; if(this.playbackRate > 0 ? t < this.конец : t > 0) return; this.было = t; this.playState = 'finished'; this.да(this); this.onfinish?.({target: this}); }
    get effect(){ return {getComputedTiming: () => { const d = this.o.delay || 0, x = Math.max(0, Math.min(1, (this.currentTime - d) / (this.o.duration || 1))); return {progress: кривая(this.o.easing)(this.o.direction === 'reverse' ? 1 - x : x)}; }}; }
  }
  class Узел {
    constructor(tag, cls = '', {w, h, x = 0, y = 0, css = {}, текст = ''} = {}){ Object.assign(this, {tag, w, h, x, y, css, children: [], parentElement: null, слуш: {}, _текст: текст, attrs: new Map(), value: ''}); this.style = стиль(this); if(cls) this.attrs.set('class', cls);
      const я = this; this.dataset = new Proxy({}, {get: (_, k) => я.attrs.get('data-' + k), set: (_, k, v) => { я.setAttribute('data-' + k, v); return true; }, deleteProperty: (_, k) => { я.removeAttribute('data-' + k); return true; }});
      this.classList = {contains: c => я.className.split(/\s+/).includes(c), add: (...c) => { я.className = [...new Set([...я.className.split(/\s+/), ...c])].filter(Boolean).join(' '); }, remove: (...c) => { я.className = я.className.split(/\s+/).filter(x => x && !c.includes(x)).join(' '); },
        toggle: (c, on = !я.classList.contains(c)) => { я.classList[on ? 'add' : 'remove'](c); return on; }, replace: (a, b) => { const был = я.classList.contains(a); if(был) я.className = я.className.split(/\s+/).map(x => x === a ? b : x).join(' '); return был; }}; }
    get tagName(){ return this.tag.toUpperCase(); } get id(){ return this.attrs.get('id') || ''; } set id(v){ this.setAttribute('id', v); }
    get className(){ return this.attrs.get('class') || ''; } set className(v){ this.setAttribute('class', v); }
    get hidden(){ return this.attrs.has('hidden'); } set hidden(v){ if(v) this.setAttribute('hidden', ''); else this.removeAttribute('hidden'); } get inert(){ return this.attrs.has('inert'); } set inert(v){ if(v) this.setAttribute('inert', ''); else this.removeAttribute('inert'); }
    getAttribute(k){ return this.attrs.has(k) ? this.attrs.get(k) : null; } hasAttribute(k){ return this.attrs.has(k); } setAttribute(k, v){ if(this.attrs.get(k) === String(v)) return; this.attrs.set(k, String(v)); весть(this, k); } removeAttribute(k){ if(this.attrs.delete(k)) весть(this, k); }
    get childNodes(){ return this.children; } get firstElementChild(){ return this.children[0] || null; } get firstChild(){ return this.children[0] || null; } get lastElementChild(){ return this.children.at(-1) || null; }
    get nextElementSibling(){ const a = this.parentElement?.children || []; return a[a.indexOf(this) + 1] || null; } get previousElementSibling(){ const a = this.parentElement?.children || []; return a[a.indexOf(this) - 1] || null; }
    get isConnected(){ let e = this; while(e.parentElement) e = e.parentElement; return e === body; } get textContent(){ return this._текст + this.children.map(x => x.textContent).join(''); } get innerHTML(){ return this.children.map(x => x.tag + '.' + x.className + '<' + x._текст + x.innerHTML + '>').join(''); }
    вынуть(){ const p = this.parentElement; if(p){ p.children.splice(p.children.indexOf(this), 1); for(const e of [this, ...this.потомки()]) if(e.scrollTop) e.scrollTop = 0; } this.parentElement = null; } remove(){ this.вынуть(); }
    вставить(i, ...дети){ for(const e of дети.flat()){ e.вынуть(); e.parentElement = this; this.children.splice(i++, 0, e); } } append(...a){ for(const e of a.flat()) this.вставить(this.children.length, e); } prepend(...a){ this.вставить(0, ...a); }
    before(...a){ for(const e of a){ e.вынуть(); this.parentElement.вставить(this.parentElement.children.indexOf(this), e); } } after(...a){ for(const e of a.reverse()){ e.вынуть(); this.parentElement.вставить(this.parentElement.children.indexOf(this) + 1, e); } }
    replaceChildren(...a){ for(const e of [...this.children]) e.вынуть(); this.append(...a); }
    cloneNode(глубоко){ const e = new Узел(this.tag, '', {w: this.w, h: this.h, x: this.x, y: this.y, css: this.css, текст: this._текст}); for(const [k, v] of this.attrs) e.attrs.set(k, v); e.style.cssText = this.style.cssText; if(глубоко) e.append(...this.children.map(x => x.cloneNode(true))); return e; }
    потомки(){ return this.children.flatMap(x => [x, ...x.потомки()]); } contains(e){ for(; e; e = e.parentElement) if(e === this) return true; return false; }
    matches(s){ return подходит(this, s, this); } closest(s){ for(let e = this; e; e = e.parentElement) if(подходит(e, s, this)) return e; return null; } querySelectorAll(s){ return this.потомки().filter(x => подходит(x, s, this)); } querySelector(s){ return this.querySelectorAll(s)[0] || null; }
    get виден(){ for(let e = this; e; e = e.parentElement) if(e.hidden || (e.style.display || e.css.display) === 'none') return false; return true; }
    get ширина(){ return this.w ?? this.parentElement?.ширина ?? 0; } get offsetWidth(){ return this.виден ? this.ширина : 0; } get clientWidth(){ return this.offsetWidth; } get offsetHeight(){ return this.виден ? this.h ?? this.parentElement?.offsetHeight ?? 0 : 0; } get offsetLeft(){ return this.x; } get offsetTop(){ return this.y; }
    getBoundingClientRect(){ if(!this.виден) return {left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0}; let left = 0, top = 0; for(let e = this; e; e = e.parentElement){ left += e.x + (parseFloat(e.style.translate) || 0); top += e.y; } const width = this.offsetWidth, height = this.offsetHeight; return {left, top, width, height, right: left + width, bottom: top + height}; }
    addEventListener(t, f, o = {}){ (this.слуш[t] = this.слуш[t] || []).push([f, o]); } getRootNode(){ return корень; } getAnimations(){ return ходы.filter(a => a.el === this && !['idle', 'finished'].includes(a.playState)); } animate(frames, o){ return new Ход(this, frames, o); }
    послать(t, o = {}){ const e = {type: t, target: this, isPrimary: true, button: 0, pointerId: 1, clientX: 0, clientY: 0, preventDefault(){ this.отменено = true; }, stopPropagation(){ this.стоп = true; }, ...o};
      for(let x = this; x && !e.стоп; x = x.parentElement) for(const з of [...x.слуш[t] || []]){ if(з[1].once) x.слуш[t].splice(x.слуш[t].indexOf(з), 1); з[0](e); } return e; }
    // Палец лёг на кнопку — она его и держит; карточка забирает его себе, и об этом сообщает кнопка.
    setPointerCapture(id){ const был = this.потомки().find(x => x.держит === id); this.держит = id; if(был){ был.держит = null; queueMicrotask(() => был.послать('lostpointercapture', {pointerId: id})); } }
    pause(){ LOG.push(['стоит', this.tag]); } click(){ LOG.push(['нажато', this.className]); this.послать('click'); } focus(){ корень.activeElement = this; } blur(){ if(корень.activeElement === this) корень.activeElement = null; LOG.push(['поле отпущено']); }
  }
  const LOG = [], body = new Узел('body', '', {w: 400, h: 900}), корень = {activeElement: null, elementsFromPoint: () => корень.подПальцем || []};
  const document = {body, get hidden(){ return скрыта; }, createElement: t => new Узел(t)};
  const ctx = {document, console, MutationObserver, ResizeObserver, queueMicrotask, performance: {now: () => сейчас}, matchMedia: () => ({matches: спокойно}), CSS: {supports: () => есть},
    DOMMatrixReadOnly: class { constructor(s){ this.m42 = +(/translateY\((-?[\d.]+)px\)/.exec(s) || [0, 0])[1]; } },
    getComputedStyle: (el, часть) => часть ? {opacity: el.css.затемнение ?? '1'} : new Proxy({}, {get: (_, k) => k === 'getPropertyValue' ? n => el.style.getPropertyValue(n) || el.css[n] || '' : el.style[k] || (el.css[k] ?? (k === 'zIndex' ? 'auto' : k === 'opacity' ? '1' : ''))}),
    requestAnimationFrame: f => { кадры.push(f); return кадры.length; }, setTimeout: (f, ms = 0) => { таймеры.set(++номер, [f, сейчас + ms]); return номер; }, clearTimeout: id => { таймеры.delete(id); },
    settleProfile: el => LOG.push(['полёт доведён', el.className]), DOMRect: class { constructor(x, y, width, height){ Object.assign(this, {x, y, left: x, top: y, width, height, right: x + width, bottom: y + height}); } }, File: class { constructor(из, name, {type}){ Object.assign(this, {из, name, type}); } }};
  ctx.SHADOW = корень; ctx.globalThis = ctx; vm.createContext(ctx);
  vm.runInContext(D.связка + '\n' + D.ход + `\n;globalThis.Г={GLIDE,glideRoad,glideSpot,makeGlide,playerOf,slotOf,sheetOf,makeSheet,coverWith,uncover,putAway,sheetMotion,partTabs,clearOut,twinOut,whenSeen,squeeze,flowTones,stopTones,slideOf,riseOf,recorderOf,
    get COVER(){return COVER},get SLIDE(){return SLIDE},set SLIDE(v){SLIDE=v},get номер(){return glides}}`, ctx);
  const кадр = async (ms = 1000 / 60) => { сейчас += ms; for(const [id, [f, когда]] of [...таймеры]) if(когда <= сейчас + .001){ таймеры.delete(id); f(); } for(const a of [...ходы]) a.тик(); await миг(); for(const f of кадры.splice(0)) f(сейчас); await миг(); };
  return {ctx, Г: ctx.Г, Узел, body, document, корень, LOG, ходы, кадр, ждать: async ms => { for(let до = сейчас + ms; сейчас < до - .001;) await кадр(Math.min(1000 / 60, до - сейчас)); }, время: () => сейчас, глаза,
    переверстать: async () => { for(const r of размеры) if(r.на.length) r.f(); await миг(); }, сейчасИдут: el => ходы.filter(a => a.el === el && a.playState === 'running')};
}
// Подпись слоя, как её читает приложение: делители — из Passage.swift, числа — с одинарной точностью, как хранит их браузер.
const клетки = t => { const n = (String(t || '').replace('translateX(-50%) ', '').match(/-?[\d.]+(?:e-?\d+)?/g) || []).slice(1).map(Number); return n.length === 16 ? n.map(Math.fround) : null; };
const подпись = el => { const n = клетки(el.style.transform); if(!n) return null; const код = Math.round(n[8] * Ч.метка);
  return {лист: код < Ч.граница, как: Math.floor(код / 10) % 10, номер: код % 10, откуда: круг(n[14] * Ч.откуда), куда: круг(n[9] * Ч.куда), скорость: круг((n[10] - 1) * Ч.скорость), плоская: [0, 5, 15].every(i => n[i] === 1) && [1, 2, 3, 4, 6, 7, 11, 12, 13].every(i => n[i] === 0)}; };
const ХОД = {hand: 'рука', press: 'нажали', loose: 'отпустил', rest: 'стоит'}, ездит = (...как) => как.map(x => x && [x.лист ? 'лист' : 'под ним', ХОД[Ч.ход[x.как]], x.откуда, x.куда]);
const место = (...слои) => слои.map(x => x.style.translate ? круг(parseFloat(x.style.translate)) : x.style.translate);
const ЧАСТИ = [], часть = (имя, f) => ЧАСТИ.push([имя, f]);

// ── Б. ход листа ──
function лист(м, {приложение = false, спутник = null, ...o} = {}){
  const {Узел, body, Г} = м, верх = new Узел('main', 'room', {w: 400}), низ = new Узел('section', 'inbox', {w: 400}), док = new Узел('nav', 'hubDock', {w: 380}), тень = new Узел('i', 'passShade'), LOG = м.LOG;
  body.append(низ, док, тень, верх); if(спутник) body.append(спутник);
  const g = Г.makeGlide({parts: () => [верх, низ, док], mates: () => спутник ? [спутник] : [], shade: () => тень, slide: приложение ? {isOn: true, go: (n, k) => LOG.push(['поехали', k]), end: k => LOG.push(['кончили', k])} : null, reduced: () => false,
    still: () => LOG.push(['взяли']), arrived(){ g.clear(); LOG.push(['на месте']); }, gone(v, пружина, с){ LOG.push(['уходит', круг(v), пружина === Г.GLIDE.loose]); g.leave(v, пружина, с).then(() => LOG.push(['ушёл']), () => {}); }, ...o});
  g.rest();
  return {g, верх, низ, док, тень, LOG};
}
// Палец: [сколько прошёл, через сколько мс].
const вести = async (м, g, путь) => { for(const [x, ms] of путь){ if(ms) await м.ждать(ms); g.drag(x); } };
часть('дорога', async () => { const {Г} = мир(), {press, loose} = Г.GLIDE, п = Г.glideRoad(0, 1, 0, press), w = press.speed;
  const мимо = Math.max(...п.slice(0, -1).map((x, i) => { const t = i / 120; return Math.abs(x - (1 - (1 + w * t) * Math.exp(-w * t))); }));
  const дальше = Г.glideRoad(.3, 0, 2.5, loose), бросок = Г.glideRoad(.9, 1, 12, loose), все = [п, дальше, бросок, Г.glideRoad(1, 0, -3, loose), Г.glideRoad(.995, 0, 12, loose)];
  out['дорога'] = {мимо: мимо < .02, концы: все.map(x => x.at(-1)), вперёд: п.every((x, i) => !i || x >= п[i - 1]), внутри: все.every(a => a.every(x => x >= 0 && x <= 1)), проехал: Math.max(...дальше) > .31, коротко: бросок.length < п.length / 3, стоя: Г.glideRoad(0, 0, 0, press),
    пружины: {нажали: Г.glideRoad(0, 1, 0, press), отпустил: Г.glideRoad(.5, 1, 2, loose)}}; });
часть('браузер: нажали', async () => { const м = мир(), с = лист(м), {g} = с; g.enter(); const ждёт = [...место(с.верх, с.низ, с.док), м.ходы.length]; await м.кадр(); await м.кадр();
  const [тень, верх, низ] = м.ходы, путь = a => [a.frames[0], a.frames.at(-1)].map(k => круг(parseFloat(k.translate ?? k.opacity))); const o = {ждёт, верх: путь(верх), низ: путь(низ), тень: путь(тень), пауза: [верх.o.delay, тень.o.delay], подписи: с.верх.style.transform};
  await м.ждать(700); out['браузер: нажали'] = {...o, после: [...место(с.верх, с.низ), с.тень.style.opacity], LOG: с.LOG, остались: м.ходы.filter(a => a.playState !== 'idle').length}; });
часть('браузер: палец', async () => { const м = мир(), с = лист(м), {g} = с; g.grab(10); const взял = место(с.верх, с.низ); await вести(м, g, [[60, 60], [120, 60], [200, 60]]); const ведёт = [...место(с.верх, с.низ), круг(+с.тень.style.opacity)]; g.free();
  const сам = м.ходы.length; await м.кадр(); await м.кадр(); const едет = parseFloat(с.верх.style.translate); await м.ждать(700); const ушёл = место(с.верх, с.низ); g.clear(); out['браузер: палец'] = {взял, ведёт, сам, дальше: едет > ведёт[0], ушёл, LOG: с.LOG, после: место(с.верх, с.низ)}; });
часть('приложение: приехал', async () => { const м = мир(), с = лист(м, {приложение: true}), {g} = с, ждал = подпись(с.верх); g.enter(); const п = [с.верх, с.низ, с.док].map(подпись);
  const o = {ждал: ездит(ждал)[0], едет: ездит(...п), номера: п.every(x => x.номер === м.Г.номер && x.плоская), док: с.док.style.transform.startsWith('translateX(-50%) '), место: место(с.верх, с.низ, с.док), виден: [с.верх.style.opacity, с.низ.style.opacity], тень: м.ходы.map(a => [a.el === с.тень, a.o.delay, круг(a.frames[0].opacity), круг(a.frames.at(-1).opacity)])};
  await м.ждать(700); out['приложение: приехал'] = {...o, LOG: с.LOG, после: [...место(с.верх, с.низ), с.верх.style.opacity, с.тень.style.opacity], стоит: ездит(подпись(с.верх), подпись(с.низ)), тень2: м.ходы[0].playState}; });
часть('приложение: смахнули', async () => { const м = мир(), с = лист(м, {приложение: true}), {g} = с; g.grab(0); await вести(м, g, [[40, 50], [80, 50], [200, 50]]); const рука = ездит(подпись(с.верх), подпись(с.низ)); g.free();
  const п = [с.верх, с.низ].map(подпись), o = {рука, едет: ездит(...п), скорость: п.map(x => x.скорость), место: место(с.верх, с.низ)}; await м.ждать(200); const вДороге = место(с.верх, с.низ); await м.ждать(600); const конец = место(с.верх); g.clear(); out['приложение: смахнули'] = {...o, вДороге, конец, LOG: с.LOG, после: место(с.верх, с.низ)}; });
часть('уйдёт или вернётся', async () => { const o = {}; for(const [имя, ширина, путь, может] of [['чуть не дотянул', 400, [[184, 100], [184, 100]], true], ['дотянул', 400, [[190, 100], [190, 100]], true], ['узкий: половина', 300, [[147, 100], [147, 100]], true], ['узкий: за половину', 300, [[153, 100], [153, 100]], true],
    ['повёл быстро', 400, [[40, 100], [80, 50]], true], ['повёл обратно', 400, [[330, 100], [300, 50]], true], ['бросил', 400, [[20, 100], [70, 50]], true], ['нельзя', 400, [[300, 100], [390, 50]], false]]){
    const м = мир(), с = лист(м); с.верх.w = ширина; с.g.grab(0); await вести(м, с.g, путь); с.g.free(может); o[имя] = с.LOG.filter(x => x[0] === 'уходит').map(x => x.slice(1))[0] || 'вернулся'; } out['уйдёт или вернётся'] = o; });
часть('разгон пальца', async () => { const м = мир(), с = лист(м), {g} = с; g.grab(24); const сразу = место(с.верх)[0]; await вести(м, g, [[40, 20]]); const потом = место(с.верх)[0]; await вести(м, g, [[124, 250]]); out['разгон пальца'] = [сразу, потом > 16 && потом < 30, Math.round(место(с.верх)[0])];
  const м2 = мир(), с2 = лист(м2); с2.g.grab(0); await вести(м2, с2.g, [[20, 100], [80, 40]]); await м2.ждать(200); с2.g.free(); out['старые точки'] = с2.LOG.filter(x => x[0] === 'уходит').length; });
часть('поймали', async () => { const o = {}; for(const [имя, приложение] of [['браузер', false], ['приложение', true]]){ const м = мир(), с = лист(м, {приложение}), {g} = с; g.enter(); await м.кадр(); await м.кадр(); await м.ждать(приложение ? 100 : 134); const t = приложение ? 100 : 100, путь = м.Г.glideRoad(приложение ? 1 : 1 - 1 / 400, 0, 0, м.Г.GLIDE.press);
    const v = g.take(), где = место(с.верх)[0] / 400, надо = м.Г.glideSpot(путь, t); o[имя] = {там: Math.abs(где - надо) < .045, быстро: v < -2 && v > -9, тень: м.ходы.filter(a => a.playState !== 'idle').length, LOG: с.LOG.filter(x => x[0] === 'взяли').length, рука: ездит(подпись(с.верх))[0]?.[1]};
    g.grab(0); await м.ждать(300); o[имя].держит = [Math.abs(место(с.верх)[0] / 400 - где) < .01, с.LOG.some(x => x[0] === 'на месте')]; g.back(); await м.ждать(700); o[имя].вернулся = [...место(с.верх), с.LOG.filter(x => x[0] === 'на месте').length]; } out['поймали'] = o; });
часть('слова хода', async () => { const м = мир(); let слышит; const слова = [], app = {caps: ['slide'], send: (...a) => слова.push(a), on: f => { слышит = f; }}, s = м.Г.slideOf(app); s.go(4, true); s.end(false); const было = s.isOn; слышит('slide', {}); слышит('kb', {no: true}); const ещё = s.isOn; слышит('slide', {no: true}); out['слова хода'] = [м.Г.slideOf({caps: ['kb']}), слова, было, ещё, s.isOn, м.Г.SLIDE === s]; });
часть('номера', async () => { const м = мир(), с = лист(м, {приложение: true}), n = []; for(let i = 0; i < 12; i++){ с.g.take(); n.push(подпись(с.верх).номер); с.g.clear(); n.push(подпись(с.верх).как); } out['номера'] = n; });
часть('сбросили на ходу', async () => { const м = мир(), с = лист(м, {приложение: true}), {g} = с; g.enter(); await м.ждать(60); const было = !!g.trip; g.clear(); const сразу = [...место(с.верх, с.низ), с.верх.style.opacity, с.тень.style.opacity, м.ходы[0].playState, g.trip]; await м.ждать(600); out['сбросили на ходу'] = {было, сразу, LOG: с.LOG.map(x => x[0])}; });
часть('спутник', async () => { const м = мир(), плеер = new м.Узел('div', 'playBar', {w: 368}), с = лист(м, {приложение: true, спутник: плеер}), {g} = с; g.enter(); const п = [с.верх, плеер, с.низ].map(подпись), o = {едет: ездит(...п), виден: [плеер.style.opacity, с.низ.style.opacity]}; g.take(); g.grab(0); g.drag(100); out['спутник'] = {...o, рядом: место(с.верх)[0] === место(плеер)[0], виден2: плеер.style.opacity}; g.clear(); out['спутник'].после = [плеер.style.opacity, ...место(плеер)]; });
часть('движение сняли', async () => { const м = мир(), с = лист(м); с.g.enter(); await м.ждать(120); м.ходы.filter(a => a.el === с.низ).forEach(a => a.cancel()); await м.ждать(700); out['движение сняли'] = с.LOG.map(x => x[0]); });
часть('спокойно', async () => { const м = мир(), с = лист(м, {приложение: true, reduced: () => true}); с.g.enter(); await миг(); out['спокойно'] = {ходы: м.ходы.length, LOG: с.LOG.map(x => x[0]), виден: с.верх.style.opacity, стоит: ездит(подпись(с.верх))[0][1]}; });
часть('по списку сквозь чат', async () => { const м = мир(), с = лист(м, {приложение: true}), {g} = с; g.take(); g.leave(0, м.Г.GLIDE.press).catch(() => {}); await м.ждать(120); const край = 400 * м.Г.glideSpot(м.Г.glideRoad(0, 1, 0, м.Г.GLIDE.press), 120); out['по списку сквозь чат'] = [g.isPast(край / 2), g.isPast(край + 60)]; g.clear(); g.enter(); await м.ждать(120); out['по списку сквозь чат'].push(g.isPast(10)); });

// ── В. карточки и плеер ──
function раздел(м, {чат = false, тема = '', плеер = false, w = 400, список = w, приложение = true, вкладка = 'contacts'} = {}){
  const {Узел, body, Г} = м, у = (tag, cls, o, ...дети) => { const e = new Узел(tag, cls, o); e.append(...дети); return e; }, amt = у('div', '', {w, h: 900}); amt.id = 'amt';
  const бар = у('div', 'playBar', {w: w - 32, h: 40, css: {zIndex: '5'}}, у('button', 'pbToggle'), у('i', 'pbLine')); бар.hidden = !плеер;
  const layout = у('div', 'layout' + (чат ? ' inside' : ''), {w}); layout.dataset.view = чат ? 'chats' : вкладка;
  const шапкаСписка = у('div', 'ibhead', {h: 64}, у('h1'), у('button', 'ic exitTeam', {w: 44}, у('svg')), у('button', 'newChat', {w: 44, x: 340}, у('svg'))), строка = у('button', 'chatRow', {h: 74}); строка.dataset.action = 'room';
  const inbox = у('section', 'inbox', {w: список}, шапкаСписка, у('div', 'find', {h: 44}), у('div', 'rows', {h: 700}, строка)), док = у('nav', 'hubDock', {w: 380}), контакты = у('section', 'hubPane', {w: список}, у('div', 'hubHead', {h: 64}), у('div', 'hubFind'), у('div', 'hubScroll'));
  const назад = у('button', 'ic glass back', {w: 44}, у('svg')), имя = у('button', 'identity glass', {w: 120, x: 140}, у('span')), фото = у('button', 'chatAvatar glass', {w: 44, x: 340}, у('span')), поле = у('textarea', 'entry');
  const main = у('main', 'room', {w: список < w ? w - список : w, css: {zIndex: '4'}}, у('header', '', {h: 64}, назад, имя, фото), у('div', 'feed', {h: 700}), у('div', 'pinBar', {h: 40}), у('footer', '', {h: 65}, поле)); main.dataset.wallpaper = 'default' + тема;
  const край = (...имена) => имена.map(n => { const e = у('div'); e.setAttribute('part', n); return e; }); main.shadowRoot = у('div', '', {}, ...край('mid', 'haze', 'up', 'down')); Object.assign(main.shadowRoot, {w, h: 900});
  layout.append(вкладка === 'chats' || чат ? inbox : контакты, док); if(чат) layout.append(main); amt.append(бар, layout); body.append(amt);
  const LOG = м.LOG, slide = приложение ? {isOn: true, go: (n, k) => LOG.push(['поехали', k]), end: k => LOG.push(['кончили', k])} : null; Г.SLIDE = slide;
  const карточка = (cls = 'profileScreen', {кто = amt, ширина} = {}) => { const e = у('section', cls, {w: ширина, css: {zIndex: cls === 'groupProfile' ? '6' : '12'}}, у('button', 'profileBack', {w: 44}), у('div', 'profileScroll', {}, у('div', 'profileWrap', {}, у('div', 'строка'), у('input', 'имя'))), (() => { const t = у('div', 'вкладки'); t.setAttribute('role', 'tablist'); return t; })());
    (cls === 'groupProfile' ? layout : кто).append(e); let можно = true; const ход = Г.makeSheet(e, {may: () => можно, away(){ LOG.push(['убрал пакет']); e.убрал?.(); }}); return {e, ход, нельзя(){ можно = false; }, строка: e.querySelector('.строка'), тень: e.previousElementSibling}; };
  const палец = async (на, путь, конец = 'pointerup') => { на.держит = 1; const [x0, y0] = путь[0]; на.послать('pointerdown', {clientX: x0, clientY: y0}); for(const [x, y, ms = 20] of путь.slice(1)){ await м.ждать(ms); на.послать('pointermove', {clientX: x, clientY: y}); await миг(); } if(конец) на.послать(конец, {clientX: путь.at(-1)[0], clientY: путь.at(-1)[1]}); await миг(); };
  return {amt, бар, layout, inbox, док, контакты, main, поле, назад, имя, фото, строка, шапкаСписка, LOG, slide, карточка, палец, плееры: () => amt.querySelectorAll('.playBar'), у};
}
const чейПлеер = р => р.плееры().map(b => [b.inert ? 'двойник' : 'сам', b.dataset.seat || '', b.style.zIndex]), словом = LOG => LOG.map(x => x[0]);
часть('карточка со списка', async () => { const м = мир(), р = раздел(м), к = р.карточка(), ход = м.Г.sheetMotion(к.e, false), o = {своя: !!ход, высота: к.тень.style.zIndex, пол: р.amt.querySelectorAll('.passFloor').length, едет: ездит(подпись(к.e), подпись(р.контакты), подпись(р.док)), плеер: р.плееры().length};
  await м.ждать(700); o.стоит = ездит(подпись(к.e))[0][1]; o.ушла = [к.ход.leave(), р.LOG.some(x => x[0] === 'убрал пакет')]; await м.кадр(); o.рано = р.LOG.some(x => x[0] === 'убрал пакет'); await м.кадр(); o.убрал = р.LOG.filter(x => x[0] === 'убрал пакет').length; o.ещё = к.ход.leave(); o.уходит = ездит(подпись(к.e), подпись(р.контакты)); const закрытие = м.Г.sheetMotion(к.e, true); o.закрытие = !!закрытие;
  let конец = false; закрытие.finished.then(() => { конец = true; }); await м.ждать(60); const рано = конец; await м.ждать(600); o.конец = [рано, конец]; м.Г.putAway(к.e, () => р.LOG.push(['последнее'])); out['карточка со списка'] = {...o, после: [р.amt.querySelectorAll('.passShade').length, !!м.Г.sheetOf(к.e), к.e.isConnected, словом(р.LOG).at(-1)], низ: [р.контакты.style.translate, ездит(подпись(р.контакты))[0][1]]}; });
часть('карточка в браузере', async () => { const м = мир(), р = раздел(м, {приложение: false}), к = р.карточка(); м.Г.sheetMotion(к.e, false); await м.ждать(800); const углы = к.e.style.borderRadius; к.ход.leave(); const вПути = к.e.style.borderRadius; await м.ждать(120); const рано = р.LOG.length; await м.ждать(700); out['карточка в браузере'] = {углы: [углы, вПути], рано, LOG: словом(р.LOG), подпись: к.e.style.transform}; });
часть('карточка над чатом', async () => { const м = мир(), р = раздел(м, {чат: true}), к = р.карточка(), пол = р.layout.querySelector('.passFloor'), o = {своя: м.Г.sheetMotion(к.e, false), пол: [пол?.style.zIndex ?? null, р.layout.lastElementChild === пол], назад: к.ход.leave()};
  к.e.убрал = () => { o.сразу = р.LOG.length; }; const всего = р.LOG.length; o.поиск = [к.ход.leave(true), o.сразу > всего]; o.уходит = ездит(подпись(к.e), подпись(р.main)); await м.ждать(700); м.Г.putAway(к.e); out['карточка над чатом'] = {...o, сразу: undefined, после: [р.layout.querySelectorAll('.passFloor').length, р.main.style.translate]}; });
часть('карточка над группой', async () => { const м = мир(), р = раздел(м, {чат: true}), г = р.карточка('groupProfile'), ч = р.карточка('profileScreen'); м.Г.sheetMotion(ч.e, false); out['карточка над группой'] = {высота: [г.тень.style.zIndex, ч.тень.style.zIndex], едет: ездит(подпись(ч.e), подпись(г.e)), чат: подпись(р.main)?.как ?? null, полы: р.layout.querySelectorAll('.passFloor').map(x => x.style.zIndex)}; });
часть('карточку смахнули', async () => { const o = {}; for(const [имя, путь, конец, на] of [['ушла', [[50, 500], [58, 500], [120, 502], [200, 504], [280, 506]], 'pointerup', 'строка'], ['вернулась', [[50, 500], [60, 500], [90, 500], [90, 500, 200]], 'pointerup', 'строка'], ['отняли', [[50, 500], [60, 500], [300, 500]], 'pointercancel', 'строка'], ['вниз', [[50, 500], [52, 540], [200, 560]], 'pointerup', 'строка'],
    ['влево', [[200, 500], [150, 500], [90, 500]], 'pointerup', 'строка'], ['по полю', [[50, 500], [120, 500], [280, 500]], 'pointerup', 'input'], ['по вкладкам', [[50, 500], [120, 500], [280, 500]], 'pointerup', '[role=tablist]']]){
    const м = мир(), р = раздел(м), к = р.карточка(); await р.палец(на === 'строка' ? к.строка : к.e.querySelector(на), путь, null); const ведёт = место(к.e)[0]; (на === 'строка' ? к.строка : к.e.querySelector(на)).послать(конец, {clientX: путь.at(-1)[0]}); await м.ждать(800); o[имя] = [ведёт, р.LOG.some(x => x[0] === 'убрал пакет')]; }
  const м = мир(), р = раздел(м), к = р.карточка(); к.нельзя(); await р.палец(к.строка, [[50, 500], [120, 500], [280, 500]]); o['занята'] = [место(к.e)[0], словом(р.LOG).length]; const м2 = мир(), р2 = раздел(м2, {w: 1000, список: 340}), к2 = р2.карточка('profileScreen', {ширина: 660}); await р2.палец(к2.строка, [[50, 500], [120, 500], [280, 500]]); o['в две колонки'] = [к2.ход.fits(), место(к2.e)[0], к2.ход.leave(), м2.Г.sheetMotion(к2.e, false)];
  const м3 = мир(), р3 = раздел(м3), к3 = р3.карточка(); await р3.палец(к3.строка, [[50, 500], [60, 500], [150, 500]], null); к3.строка.послать('pointerdown', {pointerId: 2, clientX: 300}); к3.строка.послать('pointermove', {pointerId: 2, clientX: 390}); const до = место(к3.e)[0]; к3.строка.послать('pointerup', {pointerId: 2}); o['второй палец'] = [до, !!подпись(к3.e) && подпись(к3.e).как]; o['полёт доведён'] = словом(р3.LOG)[0];
  for(const [имя, buttons] of [['мышь ведёт', 1], ['мышь отпустили за окном', 0]]){ const м4 = мир(), р4 = раздел(м4), к4 = р4.карточка(), e = {pointerType: 'mouse'}; к4.строка.держит = 1; к4.строка.послать('pointerdown', {...e, buttons: 1, clientX: 50, clientY: 500}); await м4.ждать(20); for(const x of [90, 150]) к4.строка.послать('pointermove', {...e, buttons, clientX: x, clientY: 500}); o[имя] = место(к4.e)[0] > 0; } out['карточку смахнули'] = o; });
часть('плеер у карточки', async () => { const м = мир(), р = раздел(м, {чат: true, плеер: true, тема: '-day'}), к = р.карточка(), прежний = р.amt.querySelectorAll('.playBar').length; р.бар.append(р.у('div', 'pbMenu seenOff')); await р.палец(к.строка, [[50, 500], [60, 500], [150, 500], [150, 500, 200]], null); const [сам, двойник] = р.плееры();
  const o = {прежний, чей: чейПлеер(р), последний: р.amt.lastElementChild === двойник, тает: р.плееры().map(b => b.querySelectorAll('.seenOff').length), вслух: двойник?.getAttribute('aria-hidden') ?? null, вместе: [!!двойник && место(к.e)[0] === место(двойник)[0], место(р.main)[0] === место(сам)[0]], подписи: ездит(двойник && подпись(двойник), подпись(сам)).map(x => x?.[0])};
  const видно = () => [двойник?.querySelector('.pbToggle').className, двойник?.querySelector('.pbLine').style.transform]; сам.querySelector('.pbToggle').className = 'pbToggle идёт'; await миг(); o.зеркало = видно(); сам.querySelector('.pbLine').style.transform = 'scaleX(.4)'; await миг(); o.зеркало.push(...видно()); сам.hidden = true; await миг(); o.погас = двойник?.hidden ?? null; к.строка.послать('pointerup', {clientX: 150}); await м.ждать(800); out['плеер у карточки'] = {...o, после: чейПлеер(р), место: место(сам)}; });
часть('плеер приезжает с карточкой', async () => { const м = мир(), р = раздел(м, {плеер: true}), к = р.карточка(); м.Г.sheetMotion(к.e, false); const д = р.плееры()[1]; out['плеер приезжает с карточкой'] = {чей: чейПлеер(р), виден: [к.e.style.opacity, д.style.opacity, р.бар.style.opacity], едет: ездит(подпись(к.e), подпись(д), подпись(р.контакты), подпись(р.бар))}; await м.ждать(700); out['плеер приезжает с карточкой'].после = чейПлеер(р); });
часть('плеер и полёт фото', async () => { const м = мир(), р = раздел(м, {чат: true, плеер: true}), к = р.карточка(); м.Г.sheetMotion(к.e, false); const a = м.ходы.at(-1), o = {чей: чейПлеер(р), проступает: [a.el === р.бар, a.o.duration, a.o.direction, a.frames.map(x => [x.opacity, x.offset ?? null])]}; await м.ждать(600); o.стоит = чейПлеер(р); м.Г.sheetMotion(к.e, true); const b = м.ходы.at(-1); o.гаснет = [b.o.duration, b.o.direction, b.o.easing === м.Г.GLIDE.home]; await м.ждать(50);
  const м2 = мир(), р2 = раздел(м2, {чат: true, плеер: true}), к2 = р2.карточка(); м2.Г.sheetMotion(к2.e, false); await м2.ждать(250); const c = м2.ходы.at(-1), было = c.currentTime; м2.Г.sheetMotion(к2.e, true); o.сПолпути = [м2.ходы.at(-1) === c, c.playbackRate, Math.abs(c.currentTime - было) < 1]; await м2.ждать(500); к2.ход.drop(); o.убрано = чейПлеер(р2); out['плеер и полёт фото'] = o; });
часть('место под плеер', async () => { const куда = a => [a.frames[0], a.frames.at(-1)].map(k => k.transform), o = {}; for(const [имя, опции, карта] of [['чат', {чат: true}], ['список', {вкладка: 'chats'}], ['карточка', {чат: true}, true], ['чат на карточке', {чат: true}, true], ['две колонки', {w: 1000, список: 340, чат: true}], ['две колонки, список', {w: 1000, список: 340, вкладка: 'chats'}]]){
    const м = мир(), р = раздел(м, опции), сигнал = {addEventListener: (_, f) => { сигнал.f = f; }}; if(карта){ const к = р.карточка(); if(имя === 'чат на карточке') м.Г.coverWith(к.e); } м.Г.slotOf(р.amt, р.бар, сигнал); р.бар.hidden = false; await миг(); const едут = м.ходы.filter(a => a.el !== р.бар); o[имя] = {кто: едут.map(a => a.el.getAttribute('part') || a.el.className), путь: едут[0] && куда(едут[0]), ждёт: р.бар.dataset.wait === ''};
    await м.ждать(400); o[имя].приехал = [р.бар.dataset.wait ?? null, м.ходы.filter(a => a.el !== р.бар && a.playState !== 'idle').length]; р.бар.hidden = true; await миг(); const назад = м.ходы.filter(a => a.el !== р.бар).at(-1); o[имя].уходит = назад && назад.playState !== 'idle' ? [куда(назад), р.бар.dataset.wait ?? null] : null; }
  const м = мир(), р = раздел(м, {чат: true}), сигнал = {addEventListener: (_, f) => { сигнал.f = f; }}; м.Г.slotOf(р.amt, р.бар, сигнал); const свой = р.бар.animate([{}, {}], 150), показ = р.бар.animate([{}, {}], 150), вход = р.бар.animate([{}, {}], 150), везут = р.бар.animate([{}, {}], 150); свой.transitionProperty = 'opacity'; показ.transitionProperty = 'display'; вход.animationName = 'pbIn'; р.бар.hidden = false; await миг(); o.проступает = [свой, вход, показ, везут].map(a => a.playState).concat(м.сейчасИдут(р.бар).length + м.ходы.filter(a => a.el === р.бар && a.playState === 'paused').length); await м.ждать(150); р.бар.hidden = true; await миг(); const пол = м.ходы.at(-1).frames[0].transform; o.сПолпути = /\*0\.\d+/.test(пол);
  await м.ждать(400); const было = м.ходы.length; р.бар.hidden = false; р.бар.hidden = true; await миг(); o.моргнул = м.ходы.length - было; сигнал.f(); р.бар.hidden = false; await миг(); o.раздел_закрыт = м.ходы.length - было; const м2 = мир({спокойно: true}), р2 = раздел(м2, {чат: true}); м2.Г.slotOf(р2.amt, р2.бар, {addEventListener(){}}); р2.бар.hidden = false; await миг(); o.спокойно = [м2.ходы.length, р2.бар.dataset.wait ?? null]; out['место под плеер'] = o; });
часть('картинка под чатом', async () => { const м = мир(), р = раздел(м, {вкладка: 'contacts'}), к = р.карточка(), да = м.Г.coverWith(к.e), [пол, , тень] = [к.e.previousElementSibling, к.e, к.e.nextElementSibling], o = {да, вокруг: [пол.className, тень.className], высота: [пол, к.e, тень].map(x => x.style.zIndex), нажатия: тень.style.pointerEvents, хода: !!м.Г.sheetOf(к.e), ещё: [м.Г.coverWith(к.e), р.amt.querySelectorAll('.passFloor').length]};
  м.Г.putAway(к.e, () => р.LOG.push(['последнее'])); const движение = м.Г.sheetMotion(к.e, true); let конец = false; движение?.finished.then(() => { конец = true; }); await м.ждать(300); o.лежит = [к.e.isConnected, р.LOG.length, конец]; м.Г.uncover(); await миг(); o.убрана = [к.e.isConnected, словом(р.LOG), конец, р.amt.querySelectorAll('.passFloor,.passShade').length, м.Г.COVER]; for(const [имя, миру, опции] of [['спокойно', {спокойно: true}, {}], ['скрыта', {скрыта: true}, {}], ['колонки', {}, {w: 1000, список: 340}]]){ const м2 = мир(миру), р2 = раздел(м2, опции), к2 = р2.карточка('profileScreen', опции.w ? {ширина: 660} : {}); o[имя] = м2.Г.coverWith(к2.e); м2.Г.putAway(к2.e); o[имя] = [o[имя], к2.e.isConnected]; } out['картинка под чатом'] = o; });

// ── Г. лента, поле и пузыри ──
const число = s => String(s || '').replace(/var\(--[\w-]+,(-?[\d.]+)\)/g, '$1');
const подъём = el => { const n = клетки(число(el.style.transform)); if(!n) return null; const код = Math.round((n[10] - 1) * Ч.ноль), размер = Math.abs(код); return [Math.round(n[8] * 1000), (Math.floor(размер / Ч.шаг) - 1) / Ч.доли * (код < 0 ? -1 : 1), Ч.кривые[Math.floor(размер / 10) % Ч.кривые.length], размер % 10]; };
const доля = el => { const n = клетки(el.matches('.write') ? el.style.getPropertyValue('--fold') : el.style.transform); return n && [Math.round(n[8] * 1000), Ч.роли[Math.round(n[9])], круг(n[14] * Ч.путь), Math.round((n[10] - 1) * 1000)]; };
function чат(м, {тема = '', слово = 'rise'} = {}){ const {Узел, body, LOG} = м, у = (tag, cls, o, ...дети) => { const e = new Узел(tag, cls, o); e.append(...дети); return e; }; let слышит = () => {};
  const лента = у('div', 'feed', {h: 700}), источник = у('button', 'refSource', {css: {color: 'rgb(4, 5, 6)'}}, у('strong', '', {текст: 'Олеся', css: {color: 'rgb(1, 2, 3)'}}), у('span', '', {текст: 'Привет'})), цитата = у('div', 'ref', {}, источник, у('button', 'refClose')), над = у('div', 'refSpace', {w: 280, h: 51, x: 14, y: 0}, цитата), текст = у('textarea', 'entry', {h: 22}), стекло = у('div', 'write', {w: 308, h: 46, x: 54, y: 4}, над, текст); цитата.hidden = true;
  const кнопка = у('button', 'mic', {w: 46, h: 46, x: 370, y: 4}), место = у('div', 'recordArea'), набор = у('div', 'compose', {w: 416, h: 46, x: 12, y: 862, css: {'--blue': ' #609cff'}}, у('button', 'plus', {w: 46, h: 46, x: 0, y: 4}), стекло, кнопка, у('button', 'send', {css: {backgroundColor: 'rgb(119, 74, 234)'}}), место), room = у('main', 'room', {w: 440, h: 956}, лента, набор); room.dataset.wallpaper = 'default' + тема; body.append(room);
  const app = {caps: [слово], send: (t, d) => LOG.push([t, d]), on: f => { слышит = f; }}; const строка = (y, {своя = false, h = 50, внутри = [], cls = ''} = {}) => { const e = у('div', 'line' + (своя ? ' self' : '') + cls, {h, y}, у('div', 'miniav', {w: 30}), у('div', 'bub', {w: 200, h, x: своя ? 220 : 20}, у('time'), ...внутри)); лента.append(e); return e; };
  return {лента, цитата, над, текст, стекло, кнопка, место, набор, room, app, строка, у, скажи: (t, d) => слышит(t, d)}; }
часть('подъём ленты', async () => { const м = мир(), ч = чат(м), r = м.Г.riseOf(ч.app), {лента} = ч, o = {безСлова: м.Г.riseOf({caps: ['kb']}), рано: r.go(лента, 40, 0) ?? null}; r.meet(лента); await м.кадр(); o.просит = [м.LOG.length]; await м.кадр(); o.просит.push(...м.LOG); o.неНашли = r.go(лента, 40, 0) ?? null; ч.скажи('rise', {on: true});
  o.своё = [r.go(лента, 51, 0), подъём(лента)]; o.пути = []; for(const [путь, кривая] of [[0, 1], [-73.3, 2], [810.5, 3]]){ await м.ждать(50); r.go(лента, путь, кривая); o.пути.push(подъём(лента)); } o.номера = []; for(let i = 0; i < 7; i++){ await м.ждать(50); r.go(лента, 10, 0); o.номера.push(подъём(лента)[3]); }
  await м.ждать(50); r.go(лента, 30, 2, 51, [[ч.стекло, 0], [ч.цитата, 1]]); o.поле = [доля(ч.стекло), доля(ч.цитата), ч.цитата.style.transition]; r.go(лента, 20.5, 0, -51, [[ч.текст, 6, 9]]); o.разом = [подъём(лента), доля(ч.стекло), доля(ч.цитата), доля(ч.текст)]; await м.ждать(50); r.go(лента, 5, 3, 22, [[ч.стекло, 0]]); o.прежние = [доля(ч.стекло)?.slice(1, 3), доля(ч.цитата), ч.цитата.style.transition]; await м.ждать(950); o.снято = [лента.style.transform, ч.стекло.style.getPropertyValue('--fold')];
  ч.room.classList.add('kbStay'); o.окно = r.go(лента, 40, 0) ?? null; ч.room.classList.remove('kbStay'); ч.room.classList.add('themeEditing'); o.тема = r.go(лента, 40, 0) ?? null; ч.room.classList.remove('themeEditing'); r.forget(); o.забыли = r.go(лента, 40, 0) ?? null; const было = м.LOG.length; r.meet(лента); r.forget(); await м.ждать(60); o.ушли = м.LOG.length - было; out['подъём ленты'] = o; });
const буквы = (м, ч, {rise = true, спокойно = false} = {}) => { const LOG = м.LOG; return vm.runInContext("(function(root,host,reduced,bottom,motion,paint){const $=(s,el=root)=>el.querySelector(s),$$=(s,el=root)=>Array.from(el.querySelectorAll(s));let destroyed=false,oldFeed=1;" + D.буквы + "\n;return {foldField,letGo,liftFeed,aloft,get oldFeed(){return oldFeed},set stale(v){stale=v}}})", м.ctx)(
  ч.room, {rise: rise && {go: (...a) => { LOG.push(['везёт', ...a]); return ч.отказ ? undefined : {turn: 4, way: a[1]}; }}, fitRoom: () => LOG.push(['мерка'])}, () => спокойно, () => LOG.push(['вниз']), (el, frames, ms, extra) => { LOG.push(['движение', el?.tag, ms, extra?.delay ?? 0]); return null; }, () => LOG.push(['перерисовать'])); };
const везёт = (м, ч) => { const a = м.LOG.find(x => x[0] === 'везёт'); return a && {лента: a[1] === ч.лента, путь: a[2], кривая: Ч.кривые[a[3]], поле: a[4], кто: (a[5] || []).map(([el, что, свой]) => [el.className.split(' ')[0] || el.tag, Ч.роли[что], ...(свой === undefined ? [] : [свой])])}; };
часть('поле складывается', async () => { const o = {}; for(const [имя, было, стало, поле, сдвиг, текст] of [['ответ открыли', true, false, 97, -51, 'да'], ['ответ закрыли', false, true, 46, 51, ''], ['строка при ответе', null, false, 119, -22, 'раз'], ['строка', null, true, 68, -22, 'раз'], ['стёрли всё', null, true, 40, 6, ''], ['ничего', null, true, 46, 0, 'раз']]){
    const м = мир(), ч = чат(м), б = буквы(м, ч), строка = ч.строка(600), смена = было !== null; ч.цитата.hidden = смена ? было : стало; ч.стекло.h = имя === 'ответ закрыли' ? 97 : имя === 'строка при ответе' ? 97 : 46; ч.текст.value = текст; const готово = б.foldField(смена ? 2 : 3, смена ? ч.цитата : undefined); ч.цитата.hidden = стало; ч.стекло.h = поле; строка.y += сдвиг; const вышло = готово(true), тень = ч.стекло.querySelector('.refGone');
    o[имя] = {вышло, везёт: везёт(м, ч) ?? null, порядок: словом(м.LOG).join(' '), тень: тень && [тень.style.left, тень.style.width, тень.style.height, тень.style.bottom, тень.firstElementChild.children.length]}; await м.ждать(450); o[имя].убрана = !ч.стекло.querySelector('.refGone'); }
  const м = мир(), ч = чат(м), пусто = буквы(м, ч).foldField(2, ч.цитата)(true); o.пустой = [пусто, словом(м.LOG).join(' ')]; ч.строка(600); o.никто = [буквы(м, ч, {rise: false}).foldField(3), буквы(м, ч, {спокойно: true}).foldField(3)]; ч.отказ = true; ч.цитата.hidden = false; const ф = буквы(м, ч).foldField(2, ч.цитата); ч.стекло.h = 30; o.отказ = [ф(false), !!ч.стекло.querySelector('.refGone')]; out['поле складывается'] = o; });
часть('ответ смахиванием', async () => { const м = мир(), ч = чат(м), б = буквы(м, ч), строка = ч.строка(600, {cls: ' tugging'}), стрелка = ч.у('i', 'swipeMark'); ч.лента.append(стрелка); строка.style.setProperty('--shift', '-70px'); const да = б.letGo(строка, стрелка), o = {да, везёт: везёт(м, ч), дома: [строка.style.getPropertyValue('--shift'), строка.classList.contains('tugging')], стрелка: [стрелка.style.opacity, стрелка.isConnected]}; await м.ждать(380); o.потом = стрелка.isConnected;
  const м2 = мир(), ч2 = чат(м2), с2 = ч2.строка(600, {cls: ' tugging'}), i2 = ч2.у('i'); ч2.лента.append(i2); ч2.отказ = true; с2.style.setProperty('--shift', '-70px'); o.отказ = [буквы(м2, ч2).letGo(с2, i2), с2.style.getPropertyValue('--shift'), i2.style.opacity]; out['ответ смахиванием'] = o; });
часть('сообщение летит', async () => { const ключ = el => { const n = клетки(el.style.transform); return n && [Math.round(n[8] * 1000), круг(n[9] * Ч.путь), круг(n[14] * Ч.путь), Math.round((n[10] - 1) * 1000), el.style.transition]; }, o = {};
  { const м = мир(), ч = чат(м), б = буквы(м, ч), старая = ч.строка(500), своя = ч.строка(600, {своя: true}); старая.dataset.mid = 'm1'; const пузырь = своя.querySelector('.bub'), да = б.liftFeed(ч.лента, [старая, своя], new Set(['m1']), своя, 58, {source: {left: 78, bottom: 900}}); o.текст = {да, кривая: везёт(м, ч).кривая, путь: ключ(пузырь), старая: ключ(старая), класс: своя.className, время: м.LOG.find(x => x[0] === 'движение')?.slice(1), полёт: б.aloft.has(своя)}; б.stale = true; await м.ждать(400); o.текст.сел = [пузырь.style.transform, пузырь.style.transition, своя.className, б.aloft.size, б.oldFeed, словом(м.LOG).at(-1)]; }
  { const м = мир(), ч = чат(м), б = буквы(м, ч), а = ч.строка(500), новая = ч.строка(600); а.dataset.mid = 'm1'; новая.dataset.mid = 'm2'; б.liftFeed(ч.лента, [а, новая], new Set(['m1']), null, 58, {}); o.чужое = [везёт(м, ч).кривая, ключ(а), ключ(новая)]; }
  for(const [имя, внутри] of [['голосовое', 'play'], ['кружок', 'roundNote']]){ const м = мир(), ч = чат(м), б = буквы(м, ч), ключ2 = ч.у('button', внутри, {w: 44, h: 44, x: 10, y: 5, css: {backgroundColor: 'белый', color: 'синий'}}), своя = ч.строка(600, {своя: true, внутри: [ключ2]}), откуда = {voice: true, rect: {left: 300, top: 800, width: 99}}; б.liftFeed(ч.лента, [своя], new Set(['m1']), своя, 58, откуда); const o1 = {едет: откуда.rides, куда: [откуда.to.left, откуда.to.top, откуда.to.width], цвета: [откуда.paint, откуда.ink], класс: своя.className, пузырь: ключ(своя.querySelector('.bub'))}; await м.ждать(400); o[имя] = {...o1, сел: своя.className}; }
  const пробы = []; for(const [старых, путь] of [[1, 1], [1, 0], [0, 0], [1, 700], [1, 699]]){ const м = мир(), ч = чат(м), с = ч.строка(600, {своя: true}); пробы.push(буквы(м, ч).liftFeed(ч.лента, [с], new Set(старых ? ['m1'] : []), с, путь, {source: {left: 78, bottom: 900}})); } o.когда = пробы; out['сообщение летит'] = o; });
часть('цвет пузырей', async () => { const краски = a => a.frames.map(k => k.backgroundColor.replace(/([\d.]+)%/, (_, x) => Math.round(x) + '%').replace('color-mix(in srgb,', '').replace(/var\(--t|\)/g, '')), o = {}; const набор = м => { const ч = чат(м); ч.строка(-400); ч.строка(100); ч.строка(200, {cls: ' blink'}); ч.строка(300, {внутри: [ч.у('div', 'roundNote')]}); ч.строка(600, {своя: true}); return ч; };
  const м = мир(), ч = набор(м); м.Г.flowTones(ч.лента, 0, 300, 250); o.вверх = м.ходы.map(a => [a.el.parentElement.y, a.o.duration, a.o.fill, ...краски(a)]); м.Г.flowTones(ч.лента, -300, 0, 400); o.прежние = м.ходы.slice(0, 2).map(a => a.playState); o.вниз = м.ходы.slice(2).map(a => [a.el.parentElement.y, a.o.fill]); м.Г.stopTones(); o.стоп = м.ходы.every(a => a.playState === 'idle'); const было = м.ходы.length; м.Г.flowTones(ч.лента, -59, 0, 400); o.чуть = м.ходы.length - было; const м2 = мир({спокойно: true}), ч2 = набор(м2); м2.Г.flowTones(ч2.лента, 0, 300, 250); o.спокойно = м2.ходы.length; const м3 = мир({есть: false}), ч3 = набор(м3); м3.Г.flowTones(ч3.лента, 0, 300, 250); o.браузер_не_умеет = м3.ходы.length; out['цвет пузырей'] = o; });
часть('с первого кадра', async () => { const o = {}; for(const [имя, долгий] of [['быстро', 16], ['долго', 90]]){ const м = мир(), e = new м.Узел('div'), a = м.Г.whenSeen(e.animate([], 200)), b = м.Г.whenSeen(e.animate([], 200)), ряд = [a.playState]; await м.кадр(16); const c = м.Г.whenSeen(e.animate([], 200)); ряд.push(a.playState); await м.кадр(долгий); ряд.push(a.playState); await м.кадр(16); ряд.push(a.playState); o[имя] = {ряд, вместе: a.с === b.с, отдельно: c.с > a.с, время: a.currentTime <= 16.1}; }
  const м = мир(), e = new м.Узел('div'), a = м.Г.whenSeen(e.animate([], 200)); a.cancel(); await м.кадр(); await м.кадр(); o.снятая = a.playState; const м2 = мир({скрыта: true}), b = м2.Г.whenSeen(new м2.Узел('div').animate([], 200)); o.скрыта = b.playState; o.ничего = м.Г.whenSeen(null); out['с первого кадра'] = o; });
часть('под пальцем', async () => { const o = {}; for(const w of [300, 40]){ const м = мир(), e = new м.Узел('div', '', {w}); м.body.append(e); м.Г.squeeze(e); await м.ждать(80); const рано = м.ходы.length; await м.ждать(20); o[w] = [рано, м.ходы.length, м.ходы[0].frames[1].scale, м.ходы[0].o.delay + 90, м.ходы[0].o.duration]; }
  const м = мир(), e = new м.Узел('div', '', {w: 300}); м.body.append(e); const рано = м.Г.squeeze(e); await м.ждать(40); рано.drop(); await м.ждать(200); o.тронул = м.ходы.length; const ж = м.Г.squeeze(e); await м.ждать(200); e.css.scale = '.97'; ж.drop(); const a = м.ходы.at(-1); o.отпустил = [м.ходы[0].playState, a.frames.map(k => k.scale), a.o.duration, a.o.easing]; const ж2 = м.Г.squeeze(e); await м.ждать(200); o.меню = [ж2.take(), м.ходы.at(-1).playState]; out['под пальцем'] = o; });

// ── Д. запись в приложении ──
function запись(м, опции = {}){ const ч = чат(м, {тема: '-day', слово: 'record', ...опции}), LOG = м.LOG, создать = м.document.createElement; let выбор = null; м.document.createElement = t => { const e = создать(t); if(t === 'input'){ выбор = e; e.files = []; } return e; };
  const сделать = м.Г.recorderOf(ч.app); let режим = false, номер = 0;
  const r = сделать({button: ч.кнопка, host: ч.место, video: () => режим, toggle: () => LOG.push(['переключить']), bin: (...a) => LOG.push(['корзина', a[0], a[1] ? a[1].left : null]), onMode: (...a) => LOG.push(['режим', ...a]),
    onReady(файл, с, видео, откуда, что){ LOG.push(['в ленту', файл, с, видео, откуда.rect ? откуда.rect.left : null, что]); Object.assign(откуда, ч.ответ || {}); const чьё = ++номер; return {round: видео, ready: f => LOG.push(['файл', чьё, f && [f.name, f.type]])}; }});
  return {ч, r, LOG, сделать, видео: on => { режим = on; }, слово: d => ч.скажи('record', d), выбор, отдать: имя => { выбор.files = имя ? [{name: имя}] : []; выбор.value = имя || ''; выбор.onchange(); }, было: () => LOG.splice(0)}; }
часть('запись', async () => { const м = мир(), з = запись(м), {ч, r} = з, o = {без: !!мир().Г.recorderOf({caps: ['rise']}), один: м.Г.recorderOf(ч.app) === з.сделать}; ч.цитата.hidden = false; r.press(); o.нажал = [з.было()[0], ч.кнопка.classList.contains('recArming')]; ч.кнопка.послать('pointerup'); o.отпустил = ч.кнопка.classList.contains('recArming'); ч.цитата.hidden = true; r.click(); const щелчок = з.было()[0][1]; o.щелчок = [щелчок.op, щелчок.quote];
  ч.кнопка.classList.add('recArming'); з.слово({t: 'tap'}); o.касание = [з.было(), ч.кнопка.classList.contains('recArming')]; await м.переверстать(); o.молчит = з.было().length; ч.набор.classList.add('recording'); з.слово({t: 'on', video: false}); o.пишет = [з.было(), ч.набор.className, ч.место.hidden, r.active()]; await м.переверстать(); o.сдвинулось = з.было().map(x => x[1].op); з.слово({t: 'still'}); o.пауза = з.было(); з.слово({t: 'quote'}); o.крестик = з.было();
  з.слово({t: 'sent', id: 1, video: false, seconds: 3.4567, bars: [1, 2], from: {x: 300, y: 800, w: 99, h: 99}}); o.отправил = [з.было(), ч.набор.className, r.active()]; з.слово({t: 'file', id: 1}); o.просит = з.было(); з.отдать(''); o.пусто = з.было(); з.отдать('1.m4a'); o.файл = [з.было(), з.выбор.value]; з.слово({t: 'file', id: 1}); з.слово({t: 'lost', id: 1}); o.лишнее = з.было();
  ч.ответ = {to: {left: 250, top: 600, width: 44, height: 44}, paint: 'белый', ink: 'синий', rides: true}; з.слово({t: 'sent', id: 2, video: true, seconds: 5, shot: 'кадр', from: null}); o.кружок = з.было(); з.слово({t: 'lost', id: 2}); o.пропал = з.было(); з.слово({t: 'sent', id: 3, video: true, seconds: 5, shot: 'кадр', from: null}); з.слово({t: 'file', id: 3}); з.было(); з.отдать('3.mp4'); o.кино = з.было()[0]; ч.ответ = {move: {ready: new Promise(да => { o.пустить = да; })}}; з.слово({t: 'sent', id: 4, video: false, seconds: 1, bars: [], from: null}); await миг(); const ждёт = словом(з.было()); o.пустить(); await миг(); o.страница = [ждёт, з.было()]; delete o.пустить; ч.ответ = null; з.слово({t: 'sent', id: 5, video: true, seconds: 5, shot: 'кадр', from: null}); з.было();
  o.конец = []; for(const how of ['cancel', 'delete', 'drop']){ з.слово({t: 'on'}); з.было(); з.слово({t: 'off', how, from: {x: 7, y: 1, w: 2, h: 2}}); o.конец.push(з.было()); } з.слово({t: 'on'}); з.было(); r.cancel(); r.destroy(); з.слово({t: 'sent', seconds: 1}); await м.переверстать(); o.закрыли = з.было();
  з.слово({t: 'file', id: 4}); з.отдать('4.m4a'); з.слово({t: 'file', id: 5}); з.отдать('5.mp4'); o.вышли = з.было().filter(x => x[0] !== 'нажато'); з.слово({t: 'file', id: 9}); o.чужой = з.было(); out['запись'] = o; });

// ── Е. чат над списком ──
function переход(м, р, {спокойно = false} = {}){ const т = vm.runInContext("(function(root,host,reduced,finishBack){const $=(s,el=root)=>el.querySelector(s),$$=(s,el=root)=>Array.from(el.querySelectorAll(s));let destroyed=false,leaving=null;" + D.переход + "\n;return {passage,get leaving(){return leaving}}})", м.ctx)(р.amt, {slide: р.slide}, () => спокойно, () => { р.LOG.push(['чат убран']); т.passage.bare(); });
  const верх = () => р.amt.querySelector('.passHead'), виден = s => { const e = верх()?.querySelector(s); return e ? круг(+e.style.opacity) : null; };
  return {passage: т.passage, уходит: () => !!т.leaving, верх, вид: () => ({назад: виден('.back svg'), выход: виден('.exitTeam'), имя: виден('.identity span'), фото: виден('.chatAvatar span'), новый: виден('.newChat'), знак: виден('.newChat svg')}), шапки: () => [верх()?.style.translate, р.main.children[0].style.translate], кнопки: () => [р.шапкаСписка.querySelector('.exitTeam').style.visibility, р.inbox.getAttribute('aria-hidden'), р.док.getAttribute('aria-hidden')]}; }
часть('чат приезжает', async () => { const м = мир(), р = раздел(м, {чат: true, плеер: true}), п = переход(м, р), {passage} = п; passage.soon(); passage.enter(); const o = {едет: ездит(подпись(р.main), подпись(р.inbox), подпись(р.док), подпись(р.плееры()[1]), подпись(р.бар)), шапки: п.шапки(), кнопки: п.кнопки(), вид: п.вид(), чей: чейПлеер(р), список: [passage.bars(р.строка), passage.bars(р.назад)], LOG: [...р.LOG]}; await м.ждать(75); o.рано = п.вид(); await м.ждать(75); o.посреди = п.вид(); await м.ждать(700);
  out['чат приезжает'] = {...o, после: {шапки: п.шапки(), кнопки: п.кнопки(), вид: п.вид(), чей: чейПлеер(р), список: passage.bars(р.строка), LOG: словом(р.LOG), тень: р.amt.querySelectorAll('.passShade').length}}; });
часть('чат уходит', async () => { const м = мир(), р = раздел(м, {чат: true}), п = переход(м, р), {passage} = п; passage.soon(); await м.ждать(400); const o = {готов: [...п.шапки(), ...п.кнопки()], вид: п.вид()}; passage.leave(); o.едет = ездит(подпись(р.main), подпись(р.inbox)); o.уходит = п.уходит(); o.список = passage.bars(р.строка); await м.ждать(85); o.посреди = п.вид(); await м.ждать(100); o.рано = словом(р.LOG).includes('чат убран'); await м.ждать(600); out['чат уходит'] = {...o, LOG: словом(р.LOG), после: [...п.кнопки(), р.main.style.translate, п.верх().querySelectorAll('.newChat').length, п.уходит()]}; });
часть('клавиатура едет с чатом', async () => { const o = {}; for(const приложение of [true, false]){ const м = мир(), р = раздел(м, {чат: true, приложение}), п = переход(м, р); м.корень.activeElement = р.поле; п.passage.leave(); await м.ждать(900); o[приложение ? 'приложение' : 'браузер'] = р.LOG; } const м = мир(), р = раздел(м, {чат: true}), п = переход(м, р); м.корень.activeElement = р.поле; п.passage.grab(0); await м.ждать(50); п.passage.drag(60); await м.ждать(200); п.passage.free(); await м.ждать(900); o.вернулся = р.LOG;
  for(const [имя, докуда] of [['палец вернул', 120], ['палец увёл', 320]]){ const м = мир(), р = раздел(м, {чат: true, приложение: false}), п = переход(м, р); м.корень.activeElement = р.поле; п.passage.grab(0); await м.ждать(50); п.passage.drag(докуда); await м.ждать(200); const ведёт = словом(р.LOG); п.passage.free(); await м.ждать(900); o[имя] = [ведёт, словом(р.LOG)]; } out['клавиатура едет с чатом'] = o; });
часть('чата не стало', async () => { const o = {}; { const м = мир(), р = раздел(м, {чат: true}), п = переход(м, р); п.passage.soon(); await м.ждать(400); o.было = п.кнопки(); п.passage.bare(); o.стало = [...п.кнопки(), п.верх().querySelectorAll('.newChat').length]; }
  { const м = мир(), р = раздел(м, {чат: true}), п = переход(м, р); п.passage.enter(); await м.ждать(60); п.passage.bare(); o.вДороге = [...п.кнопки(), ...п.шапки(), ...место(р.main, р.inbox), словом(р.LOG)]; }
  { const м = мир(), р = раздел(м, {чат: true}), п = переход(м, р); п.passage.enter(); await м.ждать(60); р.amt.w = р.layout.w = 1000; р.main.w = 660; await м.переверстать(); await м.ждать(700); o.повернули = [...п.кнопки(), п.верх().querySelectorAll('.newChat').length]; } out['чата не стало'] = o; });
часть('палец чуть съехал', async () => { const м = мир(), тронул = (d, x, y, можно = true) => { let да = false; vm.runInContext('(function(passage,allowBack,d,x,y){' + D.съехал + '\nsetMode(d,x,y)})', м.ctx)({warm(){ да = true; }}, () => можно, d, x, y); return да; }, лента = {pass: true, scroll: {}};
  out['палец чуть съехал'] = {лента: тронул(лента, 5, 1), шапка: тронул({pass: true}, 5, 1), вниз: тронул(лента, 3, 5), нельзя: тронул(лента, 5, 1, false)}; });
часть('меню и клавиатура', async () => { const o = {}; for(const [имя, width, height] of [['клавиатура ушла', 400, 900], ['повернули', 900, 400]]){ const м = мир(), LOG = []; let зов; const ничего = {reset(){}, resize(){}, dismissMenu(){}};
    vm.runInContext("(function(ResizeObserver,gestures,hub,groupProfile,fitInvites,fit,bottom,closeOverlay){let modal='options',id='x',destroyed=false;" + D.размер + "})", м.ctx)(class { constructor(f){ зов = f; } }, ничего, ничего, ничего, () => {}, () => LOG.push('мерка'), () => LOG.push('вниз'), () => LOG.push('меню закрыто'));
    зов([{contentRect: {width: 400, height: 600}}]); LOG.length = 0; зов([{contentRect: {width, height}}]); зов([{contentRect: {width, height}}]); o[имя] = LOG; } out['меню и клавиатура'] = o; });
часть('палец только пошёл', async () => { const м = мир(), р = раздел(м, {чат: true, плеер: true}), п = переход(м, р), {passage} = п; passage.warm(); const o = {сразу: [...п.шапки(), ...место(р.main, р.inbox, р.док, р.бар)]}; await м.ждать(750); o.передумал = [...п.шапки(), ...место(р.inbox, р.бар), чейПлеер(р).length]; passage.warm(); passage.grab(10); await м.ждать(20); passage.drag(200); o.ведёт = [место(р.main)[0] > 150, ...п.шапки()]; await м.ждать(750); o.держит = п.шапки(); passage.free(); await м.ждать(900); o.ушёл = словом(р.LOG).includes('чат убран'); out['палец только пошёл'] = o; });
часть('нажали по списку', async () => { const o = {}; for(const [имя, ход, палец] of [['строка', 180, [50, 50]], ['увёл палец', 180, [50, 70]], ['рано', 0, [350, 350]]]){ const м = мир(), р = раздел(м, {чат: true}), п = переход(м, р), {passage} = п; passage.leave(); await м.ждать(ход); м.корень.подПальцем = [р.main, р.строка]; const e = {clientX: палец[0], clientY: 400, target: р.main}; passage.press(e); passage.lift({clientX: палец[1], clientY: 400}); o[имя] = р.LOG.some(x => x[0] === 'нажато' && x[1] === 'chatRow'); if(имя === 'строка'){ o.дождались = [passage.land(), словом(р.LOG).at(-1) === 'кончили' && словом(р.LOG).includes('чат убран'), passage.land()]; } } out['нажали по списку'] = o; });
часть('чат поверх карточки', async () => { const м = мир(), р = раздел(м, {чат: true, плеер: true}), к = р.карточка(), п = переход(м, р), {passage} = п; const да = passage.keep(); м.Г.putAway(к.e, () => р.LOG.push(['карточки нет'])); passage.enter(); const o = {да, едет: ездит(подпись(р.main), подпись(к.e), подпись(р.inbox)), высота: к.e.style.zIndex, шапка: р.main.children[0].style.translate, чей: чейПлеер(р), двойник: п.верх()?.style.translate ?? null}; passage.grab(0); passage.drag(200); o.палец = место(р.main)[0]; await м.ждать(200); o.посреди = к.e.isConnected; await м.ждать(600); out['чат поверх карточки'] = {...o, после: [к.e.isConnected, словом(р.LOG), чейПлеер(р), место(р.main)[0]]};
  const м2 = мир(), р2 = раздел(м2, {чат: true}), к2 = р2.карточка(), п2 = переход(м2, р2); п2.passage.keep(); м2.Г.putAway(к2.e); п2.passage.enter(); await м2.ждать(100); const виден = 400 * м2.Г.glideSpot(м2.Г.glideRoad(1, 0, 0, м2.Г.GLIDE.press), 67); п2.passage.leave(); const [чат2, список2] = ездит(подпись(р2.main), подпись(р2.inbox)); out['чат поверх карточки'].назад = [к2.e.isConnected, Math.abs(400 - чат2[3] - виден) < 8, Math.abs(список2[2] + (400 - виден) * .3) < 3, место(р2.main)[0] === круг(400 - чат2[3])]; });
часть('окно стало широким', async () => { const м = мир(), р = раздел(м, {чат: true}), п = переход(м, р); п.passage.soon(); await м.ждать(400); const узкое = п.passage.fits(); р.amt.w = р.layout.w = 1000; р.main.w = 660; await м.переверстать(); out['окно стало широким'] = [узкое, п.passage.fits(), ...п.кнопки(), п.верх().querySelectorAll('.newChat').length]; });
часть('нажали по вкладке под чатом', async () => { const м = мир(), р = раздел(м, {чат: true}), п = переход(м, р), {passage} = п, кнопка = р.у('button', 'hubTab', {w: 120}), значок = р.у('span', 'tabIcon'); кнопка.dataset.action = 'tab:contacts'; кнопка.append(значок); р.док.append(кнопка);
  const решает = vm.runInContext('(function(destroyed,busy,sending,leaving,db,passage,node){' + НАЖАТИЕ + '\nreturn true})', м.ctx), можно = (node, {уходит = true, ушёл = true, мешает = false, дела = []} = {}) => решает(false, ...['busy', 'sending'].map(x => дела.includes(x)), уходит, !дела.includes('db'), {bars: () => мешает, land: () => { р.LOG.push(['чат дошёл']); return ушёл; }}, node) ?? false;
  const o = {уходит: {вкладка: можно(кнопка), строка: можно(р.строка), чат: можно(р.назад), нигде: можно(null), не_дошёл: можно(кнопка, {ушёл: false})}, стоит: [можно(р.назад, {уходит: false}), можно(р.строка, {уходит: false, мешает: true})], занят: ['busy', 'sending', 'db'].map(x => можно(р.назад, {уходит: false, дела: [x]}))}; o.доходит = словом(р.LOG).length;
  passage.leave(); await м.ждать(180); м.корень.подПальцем = [р.main, значок, кнопка, р.строка]; passage.press({clientX: 50, clientY: 850, target: р.main}); passage.lift({clientX: 52, clientY: 851}); o.нажато = р.LOG.filter(x => x[0] === 'нажато').map(x => x[1]); out['нажали по вкладке под чатом'] = o; });

// ── Ж. вкладки ──
function вкладки(м, {вид = 'chats', w = 400, список = w, спокойно = false, полоса = false, чужие = false} = {}){
  const р = раздел(м, {вкладка: 'chats', w, список}), {layout, inbox, док, контакты: pane, у, LOG} = р; inbox.after(pane);
  const рельс = cls => { const b = у('button', '', {w: 90}, у('span', '', {w: 30}), у('b')); b.setAttribute('aria-pressed', 'true'); return у('div', cls, {h: 44, y: 180}, у('div', 'tabItems', {}, b)); }, имя = v => ({chats: 'чаты', contacts: 'контакты', calls: 'звонки'})[v];
  const собрать = v => pane.replaceChildren(у('div', 'hubHead', {h: 64}, у('h1')), у('div', 'hubFind', {}, у('input')), ...(полоса ? [рельс(v === 'calls' ? 'callFilter' : 'contactFilter')] : []), у('div', 'hubScroll', {h: 600}, у('div', v === 'calls' ? 'callRows' : 'contactRows', {текст: v})));
  if(полоса) inbox.children[0].after(рельс('folderScroll')); layout.dataset.view = вид; pane.hidden = вид === 'chats'; if(вид !== 'chats') собрать(вид);
  const т = vm.runInContext("(function(amt,layout,inbox,pane,dock,nav,detail,motion,fill,LOG,reducedTabs,чужие){const $=(s,el=amt)=>el.querySelector(s),$$=(s,el=amt)=>Array.from(el.querySelectorAll(s)),tabs=[['contacts'],['calls'],['chats']],scroll={},host={onView:()=>LOG.push(['на экране',view])},teamPageEase='ease-out',teamPlaceholder=()=>'',icon=()=>'',thumb={select(){}},filterThumb={reset(){}},contactThumb={reset(){}},signal=null,external=null;let view='" + вид + "',displayed=view==='chats'?'':view,search='',last='';function render(){if(view==='chats'||displayed===view)return;displayed=чужие?'external':view;fill(view)}\n" + D.вкладки + "\n;return {showTab,scroll,get sheet(){return part.sheet},get moving(){return moving.length}}})", м.ctx)(
    р.amt, layout, inbox, pane, док, док, у('div'), (el, frames, ms = 265, extra = {}) => спокойно || !el ? null : м.Г.whenSeen(el.animate(frames, {duration: ms, ...extra})), собрать, LOG, {matches: спокойно, addEventListener(){}}, чужие);
  const кто = el => el === inbox ? 'чаты' : el.querySelector('.callRows,.contactRows') ? имя(el.querySelector('.callRows,.contactRows')._текст) : el.className || el.tag;
  const видно = () => ({тает: layout.children.filter(x => x.classList.contains('parting')).map(кто), раздел: layout.dataset.view, спрятан: pane.hidden, внутри: pane.children.length ? кто(pane) : '', слоёв: layout.children.length});
  return {...р, pane, т, видно, кто, ходы: () => м.ходы.map(a => [кто(a.el), a.o.duration, a.o.easing, a.o.fill ?? null, a.frames.map(x => x.opacity)])};
}
часть('вкладки сменяются', async () => { const o = {}; for(const [откуда, куда] of [['chats', 'contacts'], ['contacts', 'chats'], ['contacts', 'calls']]){ const м = мир(), в = вкладки(м, {вид: откуда}), слоёв = в.видно().слоёв; в.т.showTab(куда); const p = {сразу: в.видно(), ходы: в.ходы(), ждёт: м.ходы[0].playState}; p.лишних = p.сразу.слоёв - слоёв;
    await м.кадр(); await м.кадр(); p.пошла = м.ходы[0].playState; await м.ждать(120); p.растаяла = в.видно().тает; await м.ждать(320); p.после = в.видно(); p.движений = в.т.moving; o[откуда + ' → ' + куда] = p; } out['вкладки сменяются'] = o; });
часть('прежняя вкладка на своём месте', async () => { const м = мир(), в = вкладки(м, {вид: 'contacts'}), лист = в.pane.querySelector('.hubScroll'), поле = в.pane.querySelector('input'); лист.scrollTop = 240; м.корень.activeElement = поле; в.т.showTab('calls'); const тает = в.т.sheet, o = {рядом: в.pane.nextElementSibling === тает, класс: тает?.className ?? null, свой: !!тает?.contains(лист), место: лист.scrollTop, помнит: в.т.scroll.contacts, отпущено: !м.корень.activeElement};
  const м2 = мир(), в2 = вкладки(м2, {вид: 'contacts'}), чужое = в2.поле; м2.корень.activeElement = чужое; в2.т.showTab('calls'); o.чужое = м2.корень.activeElement === чужое; out['прежняя вкладка на своём месте'] = o; });
часть('вкладки подряд', async () => { const o = {}; for(const путь of [['chats', 'contacts', 'calls'], ['contacts', 'calls', 'contacts'], ['chats', 'contacts', 'chats']]){ const м = мир(), в = вкладки(м, {вид: путь[0]}), ряд = []; for(const v of путь.slice(1)){ в.т.showTab(v); ряд.push(в.видно()); await м.ждать(60); } await м.ждать(500); o[путь.join(' ')] = [ряд.map(x => x.тает), ряд.at(-1).раздел, в.видно()]; } out['вкладки подряд'] = o; });
часть('вкладки и палец', async () => { const o = {}; for(const [имя, где, t, scrollTop] of [['чаты докручиваются', 'чаты', 'scroll', 300], ['прежняя докручивается', 'прежняя', 'scroll', 300], ['новая встала на место', 'новая', 'scroll', 0], ['новую листают', 'новая', 'scroll', 30], ['новую нажали', 'новая', 'pointerdown'], ['нажали на полосу', 'док', 'pointerdown']]){
    const м = мир(), в = вкладки(м, {вид: где === 'чаты' ? 'chats' : 'contacts'}), прежний = (где === 'чаты' ? в.inbox : в.pane).querySelector('.rows,.hubScroll'); в.т.showTab('calls'); await м.ждать(60); const el = где === 'прежняя' || где === 'чаты' ? прежний : где === 'новая' ? в.pane.querySelector('.hubScroll') : в.док; if(scrollTop !== undefined) el.scrollTop = scrollTop; el.послать(t); o[имя] = в.видно().тает.length; } out['вкладки и палец'] = o; });
часть('вкладки без таяния', async () => { const o = {}; const ш = мир(), шв = вкладки(ш, {вид: 'contacts', w: 1000, список: 340}); шв.т.showTab('calls'); o.широко = [шв.видно().тает, шв.видно().раздел, ш.ходы.map(a => a.frames[0].opacity)]; const с = мир({спокойно: true}), св = вкладки(с, {вид: 'contacts', спокойно: true}); св.т.showTab('chats'); o.спокойно = [св.видно(), с.ходы.length];
  const ч = мир(), чв = вкладки(ч, {чужие: true}); чв.т.showTab('calls'); o.чужой_журнал = [чв.видно().тает, чв.видно().раздел, ч.ходы.length]; out['вкладки без таяния'] = o; });
часть('вкладки с полосой', async () => { const м = мир(), в = вкладки(м, {полоса: true}); в.т.showTab('contacts'); const o = {полоса: в.pane.querySelectorAll('.railSkin').length, тает: в.видно().тает, проступает: м.ходы.filter(a => a.frames[0].opacity === .18 || a.frames[0].opacity === .24).length}; await м.ждать(300); o.едет = в.pane.querySelectorAll('.railSkin').length; await м.ждать(150); out['вкладки с полосой'] = {...o, после: [в.pane.querySelectorAll('.railSkin').length, в.видно()]}; });

// ── З. окна и меню ──
function стол(м, {слой = 'overlay small', окно = 'panel', спрятан = false, css = {}, вид = {}} = {}){
  const у = (tag, cls, o, ...дети) => { const e = new м.Узел(tag, cls, o); e.append(...дети); return e; };
  const список = у('div', 'people scroll', {h: 300}), кнопка = у('button', '', {w: 40}), видео = у('video'); кнопка.setAttribute('data-action', 'dm:7');
  const лист = у('section', окно, {w: 340, h: 500, x: 15, y: 62, css: {opacity: '1', transform: 'none', ...вид}}, кнопка, список, видео), подложка = у('div', слой, {w: 400, h: 900, css: {'--team-bottom': '34px', ...css}}, лист);
  подложка.setAttribute('role', 'dialog'); подложка.hidden = спрятан; const layout = у('div', 'layout', {}, подложка); м.body.append(layout); список.scrollTop = 120;
  const кто = el => el === лист ? 'окно' : el === layout.children[1] || el === подложка ? 'слой' : el.className || el.tag;
  const ходы = () => м.ходы.map(a => [кто(a.el) + (a.o.pseudoElement || ''), a.o.duration, a.o.fill || '', a.frames, a.playState]);
  return {layout, подложка, лист, список, кнопка, видео, ходы, у, слои: () => layout.children.map(x => [x.className, x.children.length, x.inert]), место: () => ['position', 'left', 'top', 'width', 'height', 'maxHeight', 'animation'].map(k => лист.style[k])};
}
часть('окно уходит', async () => { const м = мир(), с = стол(м, {css: {затемнение: '.9'}, вид: {opacity: '.8'}}); м.Г.clearOut(с.подложка);
  const o = {слои: с.слои(), роль: с.layout.children[1].getAttribute('role'), место: с.место(), прокрутка: с.список.scrollTop, нажать: с.layout.querySelectorAll('[data-action]').length, видео: м.LOG.length, ходы: с.ходы()};
  await м.кадр(); await м.кадр(); o.пошло = м.ходы.map(a => a.playState); await м.ждать(150); o.ещё = с.layout.children.length; await м.ждать(60); o.после = с.слои(); out['окно уходит'] = o; });
часть('окно смахнули', async () => { const м = мир(), с = стол(м, {вид: {opacity: '.6', transform: 'translateY(100px)'}}); м.Г.clearOut(с.подложка); const м2 = мир(), с2 = стол(м2, {вид: {transform: 'translateY(6px)'}}); м2.Г.clearOut(с2.подложка);
  out['окно смахнули'] = [с.ходы(), с2.ходы()].map(x => x.filter(y => y[0] === 'окно').flatMap(y => y.slice(3))); });
часть('следующее окно', async () => { const м = мир(), с = стол(м); м.Г.clearOut(с.подложка, 'scale(.9)', {bare: true}); out['следующее окно'] = с.ходы().map(x => [x[0], x[3]]); });
часть('слой уходит весь', async () => { const o = {}; for(const [имя, сам] of [['лист', false], ['страница', true]]){ const м = мир(), с = стол(м, {слой: 'fdLayer', окно: 'fdSheet'}); м.Г.clearOut(с.подложка, 'translateY(45px)', {own: true, body: сам ? с.подложка : с.лист});
    const p = [с.слои(), с.ходы().map(x => [x[0], x[3][1]]), с.место()[0], с.подложка.style.getPropertyValue('--team-bottom')]; await м.ждать(260); o[имя] = [...p, с.layout.children.length]; } out['слой уходит весь'] = o; });
часть('уходить нечему', async () => { const o = {}; for(const [имя, сп, спрятан, own] of [['меньше движения', true, false, false], ['меньше движения, весь слой', true, false, true], ['уже закрыто', false, true, false]]){ const м = мир({спокойно: сп}), с = стол(м, {спрятан}); м.Г.clearOut(с.подложка, undefined, {own}); o[имя] = [с.слои().map(x => x.slice(0, 2)), м.ходы.length]; }
  const м = мир(), с = стол(м); с.подложка.replaceChildren(); м.Г.clearOut(с.подложка); o.пусто = [с.слои().length, м.ходы.length]; out['уходить нечему'] = o; });
часть('меню тает двойником', async () => { const м = мир(), с = стол(м, {слой: 'gpMenu', css: {opacity: '.7', transform: 'translateX(-50%)'}}); м.Г.twinOut(с.подложка, 'scale(.88)'); с.подложка.hidden = true;
  const o = {слои: с.слои(), своё: [с.кнопка.hasAttribute('data-action'), с.подложка.inert, с.подложка.style.animation], двойник: [с.layout.children[1].style.animation, с.layout.children[1].querySelectorAll('[data-action]').length], ходы: с.ходы()}; await м.ждать(260); o.после = с.layout.children.length;
  м.Г.twinOut(с.подложка, 'scale(.88)'); o.спрятано = с.layout.children.length; const т = мир({спокойно: true}), ст = стол(т, {слой: 'gpMenu'}); т.Г.twinOut(ст.подложка, 'scale(.88)'); o.спокойно = ст.layout.children.length;
  const п = мир(), сп = стол(п, {слой: 'pbOptions', css: {opacity: '.5', transform: 'none'}}); п.Г.twinOut(сп.подложка, 'scale(.92)', true); o.порознь = сп.ходы().map(x => [x[0], x[3]]); out['меню тает двойником'] = o; });
часть('окна чата', async () => { const м = мир(), с = стол(м, {спрятан: true}), L = []; с.подложка.replaceChildren(); let html = ''; Object.defineProperty(с.подложка, 'innerHTML', {set(v){ html = v; const л = с.у('section', /class="(\w+)/.exec(v)[1]); this.replaceChildren(л); }});
  for(const cls of ['inbox', 'room', 'hubPane', 'hubDock']) с.layout.append(с.у(cls === 'room' ? 'main' : 'div', cls));
  const т = vm.runInContext(`(function(layout,motion,clearOut,POPPED,L){const $=(s,el=layout)=>el.querySelector(s),gestures={reset(){}},groupProfile={active:()=>false,editing:()=>false,restore(){}},esc=x=>x,ib=()=>'',endPreview=()=>{},gallery={reset(){}},keepVideo=()=>{},reduced=()=>false;
    let modal='',destroyed=false,menuId=null,attachment=null,eraseIntent=null,query='',roundLift=null,inviteExit=null;const retireSheet=()=>L.push('лист удаления');${D.окно}\n${D.закрыть}\nreturn {dialog,closeOverlay}})`, м.ctx)(с.layout, (el, кадры, ms, o = {}) => { L.push([el.className.trim() + (o.pseudoElement || ''), ms, кадры.map(x => x.opacity)]); }, (el, to, o = {}) => { L.push(['уходит', el.children.length, !!o.bare]); }, 'П', L);
  const шаг = f => { L.length = 0; f(); return [...L]; }; out['окна чата'] = {первое: шаг(() => т.dialog('new', 'Новый чат', '')), следующее: шаг(() => т.dialog('group', 'Новая группа', '')), закрыли: шаг(() => т.closeOverlay()), закрыто: с.подложка.hidden, снова: шаг(() => т.closeOverlay()),
    удаление: шаг(() => { т.dialog('erase', 'Удалить', ''); т.closeOverlay(); })}; });
часть('окно под пальцем', async () => { const o = {}; for(const [имя, сдвиг, отказ] of [['смахнули', 100, 0], ['чуть', 50, 0], ['занято', 100, 1]]){ const м = мир(), с = стол(м), L = [];
  const т = vm.runInContext(`(function(closePanel,L,setTimeout){let finishing=null,settle,wheelBlock=0;const release=()=>{},reduced=()=>false,translate=(el,x,y)=>L.push(['едет',y]),stopTransition=()=>{finishing=null},showList=()=>{},allowBack=()=>true;${D.палец}\nreturn finish})`, м.ctx)(() => { L.push('закрыть'); if(!отказ) м.Г.clearOut(с.подложка); }, L, м.ctx.setTimeout);
  т({mode: 'dismiss', delta: сдвиг, panel: с.лист}); const сразу = [...L]; await м.ждать(300); o[имя] = [сразу, L.slice(сразу.length)]; } out['окно под пальцем'] = o; });
часть('меню карточек', async () => { const м = мир(), L = [], с = стол(м, {слой: 'profileShade more', окно: 'profileMenu'}), у = с.у; const уходит = (что, el, to) => L.push([что, el.className, el.hidden, to]);
  const scroll = у('div', 'profileScroll'), назад = у('button', 'profileBack'), править = у('button', 'profileEdit'); м.body.append(scroll, назад, править);
  const т = vm.runInContext(`(function($,clearOut,page){let layer='more';${D.ещё}\nreturn dismiss})`, м.ctx)(s => м.body.querySelector(s), (el, to) => уходит('окно', el, to), {}); т(); const г = стол(м, {слой: 'gpMenu', окно: 'x'}), знак = у('button'); знак.setAttribute('data-action', 'groupMore'); м.body.append(знак);
  const группа = vm.runInContext(`(function($,twinOut){${D.ещё_группы}\nreturn dismissMenu})`, м.ctx)(s => м.body.querySelector(s), (el, to) => уходит('меню', el, to)); группа(); группа(); out['меню карточек'] = [L, с.подложка.hidden, с.подложка.children.length, г.подложка.hidden]; });
// Сообщение нажали, пока печатали: сначала раскрывается меню, потом из-под него уезжает клавиатура.
часть('меню над клавиатурой', async () => { const o = {}; for(const [имя, где, закрыть] of [['печатали', 'textarea', false], ['не печатали', 'button', false], ['закрыли раньше', 'textarea', true]]){ const м = мир(), у = {}, L = []; let закрой;
  vm.runInContext(`(function($,focusedNode,дай){let modal='options',menuId=7,destroyed=false;const mid=7;дай(()=>{modal='';menuId=null});${D.фокус_меню}})`, м.ctx)(s => у[s] ??= {focus(){ L.push('фокус'); }}, () => ({matches: s => s.split(',').includes(где)}), f => { закрой = f; });
  const вид = () => [['.inbox', 'main', '.hubPane', '.hubDock'].every(s => у[s]?.inert), L.length], сразу = вид(); await м.кадр(); await м.кадр(); await м.ждать(60); const раскрывается = вид(); if(закрыть) закрой(); await м.ждать(120); o[имя] = [сразу, раскрывается, вид()]; }
  out['меню над клавиатурой'] = o; });

(async () => { for(const [имя, f] of ЧАСТИ){ try{ await f(); await миг(); }catch(e){ out[имя] = {сбой: String(e && e.stack || e)}; } } out.__беды = БЕДЫ; console.log(JSON.stringify(out)); })();
"""


def читать(путь):
    with open(os.path.join(КОРЕНЬ, путь), encoding="utf-8") as f:
        return f.read()


def из_пакета():
    """Код пакета с нашими заменами — такой, какой уходит в сборку."""
    sys.path.insert(0, os.path.join(КОРЕНЬ, "tools"))
    import build_team_ui as B
    вкладки, чат, жесты, человек, группа = (B.patch(n, B._read(B.PKG / f"{n}.js")) for n in ("hub", "chat", "gestures", "profile", "group-profile"))
    return {"вкладки": вкладки[вкладки.index(" let moving=[]"):вкладки.index(" function update(unread){")], "нажатие": строка(чат, "  if(destroyed||busy||sending||!db||passage.bars(node)"),
            "окно": функция(чат, "dialog"), "закрыть": функция(чат, "closeOverlay"), "палец": функция(жесты, "finish"), "ещё": функция(человек, "dismiss"), "ещё_группы": функция(группа, "dismissMenu"),
            "вход_окна": строка(чат, "  motion($('.overlay'),[{opacity:0}"), "нет_чата": строка(чат, "  if(!r){id=null"), "съехал": функция(жесты, "setMode"),
            "размер": чат[чат.index(" let atEnd=true,lastW=0,lastH=0\n"):чат.index(" observer.observe(root)\n")],
            "фокус_меню": чат[чат.index("   const seize=()=>{"):чат.index("else seize()\n") + len("else seize()\n")]}


def функция(код, имя):
    """Функция целиком: от своего `function` до скобки на том же отступе."""
    м = re.search(r"^( ?)(?:async )?function %s\(.*?^\1\}$" % re.escape(имя), код, re.S | re.M)
    return м[0]


def строка(код, начало):
    """Одна строка кода, которая начинается с этих слов."""
    return re.search(r"^ ?%s.*$" % re.escape(начало), код, re.M)[0]


def число(код, образец):
    """Число из кода приложения: `1_000_000`, `1e5`, `0x1p23`."""
    м = re.search(образец, код)[1].replace("_", "")
    return float.fromhex(м) if м.startswith("0x") else float(м)


def имена(код, перечень):
    """Имена перечисления Swift по порядку: чему равны 0, 1, 2…"""
    тело = re.search(r"enum %s: Int \{(.*?)\n\s*\}" % перечень, код, re.S)[1]
    return [и.strip() for ряд in re.findall(r"^\s*case ([\w, ]+)$", тело, re.M) for и in ряд.split(",")]


def числа(п):
    """Чем приложение читает матрицу. Отсюда же их берёт и стенд: разойдутся стороны — упадут пункты."""
    л, к = п["лист"], п["подъём"]
    return {"метка": число(л, r"matrix\.m31 \* ([\d_]+)"), "граница": число(л, r"isChat = code < (\d+)"), "откуда": число(л, r"from = matrix\.m43 \* ([\d_]+)"),
            "куда": число(л, r"to = matrix\.m32 \* ([\d_]+)"), "скорость": число(л, r"speed = \(matrix\.m33 - 1\) \* (\d+)"), "ноль": число(к, r"\(\(cell - 1\) \* (0x1p23)\)"),
            "шаг": число(к, r"way = Double\(size / (\d+) - 1\)"), "доли": число(к, r"way = Double\(size / \d+ - 1\) / (\d+)"), "путь": число(к, r"by = matrix\.m43 \* ([\de]+)"),
            "ход": имена(л, "Pull"), "кривые": имена(к, "Curve"), "роли": имена(к, "Role")}


def исполнить(т):
    связка = "\n".join([строка(т["связка"], "const focusedNode="), строка(т["связка"], "let setOff=null"), функция(т["связка"], "whenSeen"), строка(т["связка"], "const afterSeen="), строка(т["связка"], "const PRESS="), функция(т["связка"], "squeeze"),
                        строка(т["связка"], "let tones=[]"), строка(т["связка"], "function stopTones()"), функция(т["связка"], "flowTones"), функция(т["связка"], "slideOf"),
                        функция(т["связка"], "riseOf"), строка(т["связка"], "let PEN=null"), функция(т["связка"], "recorderOf")])
    буквы = "\n".join([строка(т["буквы"], "const flyTime="), функция(т["буквы"], "foldField"), функция(т["буквы"], "letGo"), строка(т["буквы"], "const aloft="),
                       строка(т["буквы"], "let stale="), функция(т["буквы"], "liftFeed")])
    вход = {"коды": {"связка": связка, "ход": т["ход"], "буквы": буквы, "переход": т["переход"], "вкладки": т["вкладки"], **{k: т[k] for k in ("окно", "закрыть", "палец", "ещё", "ещё_группы", "фокус_меню", "съехал", "размер")}}, "нажатие": т["нажатие"], "числа": числа(т)}
    r = subprocess.run(["node", "-e", JS], input=json.dumps(вход), capture_output=True, text=True, timeout=180)
    if r.returncode or not r.stdout.strip():
        return {}, (r.stderr or "пусто")[-1500:]
    o = json.loads(r.stdout)
    return o, o.get("__разбор", "")


def пружина(л, ход, скорость=0.0):
    """Дорога, как её считает приложение (Passage.swift, Way.spring): какая доля пути осталась."""
    темп, тихо = число(л, r"let pace = ([\d.]+)"), число(л, r"self == \.loose \? ([\d.]+) : 1") if ход == "loose" else 1
    миг = число(л, r"static let step = 1\.0 / (\d+)") ** -1 / число(л, r"tick = step / (\d+)")
    вехи, осталось = [1.0], 1.0
    while len(вехи) < число(л, r"while marks\.count < (\d+)"):
        for _ in range(4):
            скорость -= (темп * темп * осталось + 2 * тихо * темп * скорость) * миг
            осталось += скорость * миг
        if осталось <= 0 or осталось < 0.001 and abs(скорость) < 0.03:
            break
        вехи.append(осталось)
    return вехи + [0]


def договор(eq, т, o):
    л = т["лист"]
    наша, его = o["дорога"]["пружины"]["нажали"], [1 - x for x in пружина(л, "press")]
    eq("А1 нажали — дорога страницы и приложения одна, шаг в шаг", (len(наша), max(abs(a - b) for a, b in zip(наша, его)) < 1e-9), (len(его), True))
    наша, его = o["дорога"]["пружины"]["отпустил"], [1 - .5 * x for x in пружина(л, "loose", -4)]
    eq("А2 отпустил палец — та же пружина с отскоком и с той же скорости", (abs(len(наша) - len(его)) < 5, max(abs(a - b) for a, b in list(zip(наша, его))[:-5]) < 1e-9), (True, True))
    eq("А3 ход, кривые и части поля названы в приложении в том же порядке, что и числа страницы", (имена(л, "Pull"), имена(т["подъём"], "Curve"), имена(т["подъём"], "Role")),
       (["hand", "press", "loose", "rest"], ["sent", "came", "fold", "line"], ["glass", "came", "gone", "same", "back", "cue", "text"]))
    в = т["вид"]
    eq("А4 слои подписаны заранее: лента и подвал — своей меткой, поле — своей, и все стоят", (в.count(",0,0,.007,1,1,0,0,0,var(--lifted,0),1)"), в.count(",0,0,.007,var(--share,1),1,0,0,0,var(--lifted,0),1)"), в.count("var(--fold,matrix3d(1,0,0,0,0,1,0,0,.005,0,1,0,0,0,0,1))"),
        len(re.findall(r"\.compose :is\(\.refSpace,\.ref:not\(\[hidden\]\),\.entry\)\{transform:matrix3d\(1,0,0,0,0,1,0,0,\.005,3,1,0,0,0,0,1\)\}", в))), (1, 1, 1, 1))
    eq("А5 у каждого экрана свой слой, пол и тень стоят на своих местах", [bool(re.search(x, в)) for x in (r"\.layout>:is\(\.room,\.inbox,\.hubDock,\.hubPane,\.groupProfile\),#amt>:is\(\.profileScreen,\.callProfile\)\{will-change:transform\}",
        r"\.passShade\{position:absolute;inset:0;z-index:3;background:#000;opacity:0;pointer-events:none\}", r"\.passFloor\{display:none;position:absolute;inset:0;background:var\(--page\)\}", r"\n #amt \.passFloor\{display:block\}")], [True] * 4)
    мост, экран = т["мост"], т["экран"]
    eq("А6 приложение обещает слова `slide`, `rise`, `keys` и `record` и разбирает их", ([f"'{x}'" in мост for x in ("slide", "rise", "keys", "record")], [f'case "{x}"' in экран for x in ("slide", "rise", "keys", "record")]), ([True] * 4, [True] * 4))
    ход = re.search(r"private func slide\(.*?\n    \}", экран, re.S)[0]
    eq("А7 ход: о чём говорит страница, то приложение и читает", (sorted(set(re.findall(r'data\["(\w+)"\]', ход))), 'push("slide", ["no": true])' in экран), (["end", "gone", "keys", "turn"], True))
    запись = re.search(r"func record\(_ data: JSON\).*?\n    \}", экран, re.S)[0]
    eq("А8 запись: слова страницы приложение знает все", sorted(re.findall(r'case "(\w+)"', запись)), sorted(set(re.findall(r"say\('(\w+)'", функция(т["связка"], "recorderOf")))))
    eq("А9 запись: слова приложения страница слышит все", sorted(set(re.findall(r'tell\(\["t": "(\w+)"', т["запись"] + т["почта"] + экран))), sorted(set(re.findall(r"\bt[!=]=='(\w+)'", функция(т["связка"], "recorderOf")))))


def ход(eq, o):
    д = o["дорога"]
    eq("Б1 дорога — пружина системы без отскока: вперёд и ровно до места", (д["мимо"], д["концы"], д["вперёд"], д["внутри"], д["стоя"]), (True, [1, 0, 1, 0, 0], True, True, [0, 0]))
    eq("Б2 отпустили на бегу — лист сперва едет дальше, а брошенный доезжает втрое быстрее", (д["проехал"], д["коротко"]), (True, True))
    б = o["браузер: нажали"]
    eq("Б3 браузер: лист рисуется у самого края, под ним — страница почти на месте, и ничего ещё не едет", б["ждёт"], [399, -0.3, -0.3, 0])
    eq("Б4 браузер: через два кадра лист едет к месту, нижний — втрое медленнее, тень — до десятой", (б["верх"], б["низ"], б["тень"], б["пауза"], б["подписи"]), ([399, 0], [-0.3, -120], [0, 0.1], [34, 34], ""))
    eq("Б5 браузер: приехал — стили сняты, анимаций не осталось", (б["после"], б["LOG"], б["остались"]), (["", "", ""], [["на месте"]], 0))
    п = o["браузер: палец"]
    eq("Б6 палец ведёт: лист за ним, нижний — на 0,3 остатка, тень светлеет", (п["взял"], п["ведёт"]), ([0, -120], [199.82, -60.05, 0.05]))
    eq("Б7 браузер: из-под пальца лист трогается сразу, без анимаций, и доезжает за край", (п["сам"], п["дальше"], п["ушёл"], п["LOG"], п["после"]), (0, True, [400, 0], [["уходит", 14.17, True], ["ушёл"]], ["", ""]))
    а = o["приложение: приехал"]
    eq("Б8 приложение: слои подписаны и до хода", а["ждал"], ["лист", "стоит", 0, 0])
    eq("Б9 приложение: в подписи — от края к месту, нижнему — влево на треть", (а["едет"], а["номера"], а["док"]), ([["лист", "нажали", 400, 0], ["под ним", "нажали", 0, -120], ["под ним", "нажали", 0, -120]], True, True))
    eq("Б10 приложение: лист стоит на месте невидимым, пока его не найдут; тень темнеет сама и без задержки", (а["место"], а["виден"], а["тень"]), ([0, 0, 0], ["0.001", ""], [[True, 0, 0, 0.1]]))
    eq("Б11 приложение: приехал — виден, стили сняты, подпись «стоит», о конце сказано", (а["после"], а["стоит"], а["тень2"], а["LOG"]), (["", "", "", ""], [["лист", "стоит", 0, 0], ["под ним", "стоит", 0, 0]], "idle", [["поехали", False], ["кончили", False], ["на месте"]]))
    с = o["приложение: смахнули"]
    eq("Б12 приложение: пока лист в руке, так и подписан; места ставит страница", с["рука"], [["лист", "рука", 0, 0], ["под ним", "рука", 0, 0]])
    eq("Б13 приложение: отпустили — каждому остаток пути и скорость пальца в его долях", (с["едет"], с["скорость"], с["LOG"][1]), ([["лист", "отпустил", 0, 200], ["под ним", "отпустил", -60, 0]], [-51, -51], ["уходит", 25.5, True]))
    eq("Б14 приложение: уезжающий стоит где был, пока ход не кончился: за краем браузер его бы не рисовал", (с["место"], с["вДороге"], с["конец"], с["после"]), ([200, 0], [200, 0], [200], ["", ""]))
    eq("Б15 уходит, если через треть секунды был бы за 187,5 точки — или за половиной узкого экрана", o["уйдёт или вернётся"],
       {"чуть не дотянул": "вернулся", "дотянул": [0, True], "узкий: половина": "вернулся", "узкий: за половину": [0, True], "повёл быстро": [8.5, True], "повёл обратно": "вернулся", "бросил": [10.63, True], "нельзя": "вернулся"})
    eq("Б16 что палец прошёл до того, как стало ясно куда, лист нагоняет незаметно", o["разгон пальца"], [0, True, 124])
    eq("Б17 постоял и отпустил — старая скорость забыта", o["старые точки"], 0)
    for где in ("браузер", "приложение"):
        к = o["поймали"][где]
        eq(f"Б18 {где}: поймали на ходу — лист там, где виден, и помнит скорость", (к["там"], к["быстро"], к["тень"], к["LOG"]), (True, True, 0, 1))
        eq(f"Б19 {где}: держат — стоит, отпустили — доехал один раз", (к["держит"], к["вернулся"]), ([True, False], ["", 1]))
    eq("Б20 приложение: пойманный снова в руке", o["поймали"]["приложение"]["рука"], "рука")
    eq("Б26 приложению — номер хода и стоит ли клавиатура, потом — ушёл ли с ней; не нашло слоёв — дальше ездит страница", o["слова хода"], [None, [["slide", {"turn": 4, "keys": True}], ["slide", {"end": True, "gone": False}]], True, True, False, True])
    eq("Б21 номер хода растёт по кругу 0–9, между ходами — «стоит»", o["номера"], [x for n in (1, 2, 3, 4, 5, 6, 7, 8, 9, 0, 1, 2) for x in (n, 3)])
    eq("Б22 сбросили на ходу — всё на местах, и конец хода уже не придёт", (o["сбросили на ходу"]["было"], o["сбросили на ходу"]["сразу"], o["сбросили на ходу"]["LOG"]), (True, ["", "", "", "", "idle", None], ["поехали", "кончили"]))
    с = o["спутник"]
    eq("Б23 кто едет вместе с листом, едет его же дорогой и так же невидим, пока не нашли", (с["едет"], с["виден"], с["рядом"], с["виден2"], с["после"]),
       ([["лист", "нажали", 400, 0], ["под ним", "нажали", 400, 0], ["под ним", "нажали", 0, -120]], ["0.001", ""], True, "0.001", ["", ""]))
    eq("Б24 движение убрано в настройках — встаёт сразу и видимым", o["спокойно"], {"ходы": 0, "LOG": ["поехали", "кончили", "на месте"], "виден": "", "стоит": "стоит"})
    eq("Б27 с одного из слоёв движение сняли на ходу — лист всё равно доехал, и раздел не заперт", o["движение сняли"], ["на месте"])
    eq("Б25 лист уходит, а по списку под ним уже можно нажать: слева от края — да, правее и на приезде — нет", o["по списку сквозь чат"], [True, False, False])


def карточки(eq, o):
    к = o["карточка со списка"]
    eq("В1 карточка со списка едет листом над страницей с вкладками", (к["своя"], к["едет"], к["высота"], к["пол"], к["плеер"], к["стоит"]),
       (True, [["лист", "нажали", 400, 0], ["под ним", "нажали", 0, -120], ["под ним", "нажали", 0, -120]], "12", 0, 1, "стоит"))
    eq("В2 «назад»: сперва тронулась, через два кадра пакет убирает — и один раз", (к["ушла"], к["рано"], к["убрал"], к["ещё"], к["уходит"]), ([True, False], False, 1, False, [["лист", "нажали", 0, 400], ["под ним", "нажали", -120, 0]]))
    eq("В3 пакет ждёт конца хода и снимает её, не раньше", (к["закрытие"], к["конец"], к["после"], к["низ"]), (True, [False, True], [0, False, False, "последнее"], ["", "стоит"]))
    eq("В4 браузер: углы листа круглые только в дороге, пакет убирает карточку после неё", o["карточка в браузере"], {"углы": ["", "var(--corner,0px)"], "рано": 0, "LOG": ["убрал пакет"], "подпись": ""})
    ч = o["карточка над чатом"]
    eq("В5 над чатом: открывает и закрывает полёт фото, под чатом — пол, чтобы сбоку не светил список", (ч["своя"], ч["назад"], ч["пол"], ч["после"]), (None, False, ["3", True], [0, ""]))
    eq("В6 над чатом «Поиск» — вбок, и пакет убирает её в том же нажатии: полю поиска нужен фокус", (ч["поиск"], ч["уходит"]), ([True, True], [["лист", "нажали", 0, 400], ["под ним", "нажали", -120, 0]]))
    eq("В7 карточка человека над карточкой группы: едут они, а чат под ними стоит", o["карточка над группой"], {"высота": ["6", "12"], "едет": [["лист", "нажали", 400, 0], ["под ним", "нажали", 0, -120]], "чат": 3, "полы": ["3", "5"]})
    с = o["карточку смахнули"]
    eq("В8 смахнули — ушла, не дотянули или отняли палец — вернулась", [с[x] for x in ("ушла", "вернулась", "отняли")], [[227.89, True], [39.92, False], [243.59, False]])
    eq("В9 вниз, влево, по полю и по вкладкам карточка не едет; занятую не смахнуть", [с[x] for x in ("вниз", "влево", "по полю", "по вкладкам", "занята")], [["", False]] * 4 + [["", 0]])
    eq("В10 рядом со списком карточка не ездит, второй палец её не ведёт, прежний полёт доведён", (с["в две колонки"], с["второй палец"], с["полёт доведён"]), ([False, "", False, None], [93.59, 0], "полёт доведён"))
    п = o["плеер у карточки"]
    eq("В28 мышь: ведёт, пока кнопка нажата; отпустили за окном — карточка стоит", (с["мышь ведёт"], с["мышь отпустили за окном"]), (True, False))
    eq("В29 меню скорости ещё тает, а плеера уже два — второго меню нет", п["тает"], [1, 0])
    eq("В11 плеер в дороге у каждого свой: двойник у карточки, сам — у чата, и высота у них своя", (п["прежний"], п["чей"], п["последний"], п["вслух"]), (1, [["сам", "day", "11"], ["двойник", "card", "13"]], True, "true"))
    eq("В12 едут со своими экранами", (п["вместе"], п["подписи"]), ([True, True], ["под ним", "под ним"]))
    eq("В13 двойник живёт той же минутой: пауза, полоска, кончилось", (п["зеркало"], п["погас"]), (["pbToggle идёт", "", "pbToggle идёт", "scaleX(.4)"], True))
    eq("В14 вернулась — плеер снова один", (п["после"], п["место"]), ([["сам", "", ""]], [""]))
    п = o["плеер приезжает с карточкой"]
    eq("В15 приезжает карточка — плеер едет с ней и не виден раньше неё", (п["чей"], п["виден"], п["едет"], п["после"]), ([["сам", "list", "11"], ["двойник", "card", "13"]], ["0.001", "0.001", ""],
       [["лист", "нажали", 400, 0], ["под ним", "нажали", 400, 0], ["под ним", "нажали", 0, -120], ["под ним", "нажали", 0, -120]], [["сам", "", ""]]))
    п = o["плеер и полёт фото"]
    eq("В16 фото летит — плеер карточки проступает ко второй половине пути, чатовый остаётся под ней", (п["чей"], п["проступает"], п["стоит"]), ([["сам", "card", "13"], ["двойник", "chat", "11"]], [True, 425, "normal", [[0, None], [0, 0.46], [1, None]]], [["сам", "", ""]]))
    eq("В17 обратно — гаснет кривой пружины; с полпути — оттуда, где виден", (п["гаснет"], п["сПолпути"], п["убрано"]), ([310, "reverse", True], [True, -1, True], [["сам", "", ""]]))
    м = o["место под плеер"]
    едет, обратно = ["translateY(calc(var(--pb-slot)*0))", "translateY(calc(var(--pb-slot)*1))"], ["translateY(calc(var(--pb-slot)*1))", "translateY(calc(var(--pb-slot)*0))"]
    for где, кто in (("чат", ["haze", "up", "pinBar"]), ("список", ["find", "rows"]), ("карточка", ["profileBack", "profileWrap"]), ("чат на карточке", ["haze", "up", "pinBar"]), ("две колонки", ["haze", "up", "pinBar"])):
        eq(f"В18 {где}: плеер появился — экран едет вниз сдвигом, место под него — когда доехал", (м[где]["кто"], м[где]["путь"], м[где]["ждёт"], м[где]["приехал"]), (кто, едет, True, [None, 0]))
        eq(f"В19 {где}: плеер ушёл — место забрали сразу, экран едет вверх", м[где]["уходит"], [обратно, None])
    eq("В20 в две колонки список места плееру не отдаёт", м["две колонки, список"], {"кто": [], "ждёт": False, "приехал": [None, 0], "уходит": None})
    eq("В21 проявляет плеер одно движение: плавность пакета снята, показ и ход страницы остались", м["проступает"], ["idle", "idle", "running", "running", 3])
    eq("В22 передумали на полпути — экран едет оттуда, где он; моргнул за один миг — не едет вовсе", (м["сПолпути"], м["моргнул"]), (True, 0))
    eq("В23 раздел закрыт или движение убрано — ничего не едет", (м["раздел_закрыт"], м["спокойно"]), (0, [0, None]))
    к = o["картинка под чатом"]
    eq("В24 открывают чат — карточка остаётся картинкой: под ней пол, над ней тень, нажать сквозь неё нельзя", (к["да"], к["вокруг"], к["высота"], к["нажатия"], к["хода"], к["ещё"]), (True, ["passFloor", "passShade"], ["12", "12", "12"], "auto", False, [True, 1]))
    eq("В25 пакет убрал карточку — она ещё лежит, и его последнее дело ждёт", к["лежит"], [True, 0, False])
    eq("В26 чат приехал — убрана вместе с полом и тенью, последнее дело сделано", к["убрана"], [False, ["последнее"], True, 0, None])
    eq("В27 движение убрано, страница скрыта или две колонки — картинки нет, пакет убирает сразу", [к[x] for x in ("спокойно", "скрыта", "колонки")], [[False, False]] * 3)


def лента(eq, o):
    п = o["подъём ленты"]
    eq("Г1 без слова `rise`, до ответа приложения и для чужой ленты везёт страница", (п["безСлова"], п["рано"], п["неНашли"]), (None, None, None))
    eq("Г2 чат показан — через два кадра просит приложение найти его ленту", п["просит"], [0, ["rise", {}]])
    eq("Г3 подъём в матрице ленты: на сколько, какой кривой, который по счёту", п["своё"], [{"turn": 1, "way": 51}, [7, 51, "sent", 1]])
    eq("Г4 доходит без потерь: ноль, вниз и больше экрана", п["пути"], [[7, 0, "came", 2], [7, -73.3125, "fold", 3], [7, 810.5, "line", 4]])
    eq("Г5 номера идут по кругу 1–9: ноль занят теми, кто просто ждёт", п["номера"], [5, 6, 7, 8, 9, 1, 2])
    eq("Г6 части поля: что это и на сколько верх поля поднялся; плавность пакета подписи не портит", п["поле"], [[5, "glass", 51, 3], [5, "came", 51, 3], "none"])
    eq("Г7 две перемены в одном кадре едут одним подъёмом", п["разом"], [[7, 50.5, "sent", 4], [5, "glass", 0, 4], [5, "came", 0, 4], [5, "text", 9, 4]])
    eq("Г8 новый подъём снимает прежние подписи, а через 0,9 с не остаётся ни одной", (п["прежние"], п["снято"]), ([["glass", 22], None, ""], ["", ""]))
    eq("Г9 печатают в окне поверх чата, меняют оформление или раздел закрыт — везёт страница", (п["окно"], п["тема"], п["забыли"], п["ушли"]), (None, None, None, 0))
    с = o["поле складывается"]
    def складка(имя, путь, кривая, кто):
        return (с[имя]["вышло"], с[имя]["везёт"], с[имя]["порядок"]), (True, {"лента": True, "путь": путь, "кривая": кривая, "поле": путь, "кто": кто}, "мерка вниз везёт")
    eq("Г10 открыли ответ: раскладка сразу окончательная, едут стекло и цитата", *складка("ответ открыли", 51, "fold", [["write", "glass"], ["ref", "came"]]))
    eq("Г11 закрыли: вместо цитаты уезжает её тень", *складка("ответ закрыли", -51, "fold", [["write", "glass"], ["ref", "gone"]]))
    eq("Г12 тень цитаты стоит там же, где та стояла, с её же содержимым, и через 0,4 с убрана", (с["ответ закрыли"]["тень"], с["ответ закрыли"]["убрана"]), (["14px", "280px", "51px", "46px", 2], True))
    eq("Г13 прибавилась строка при ответе: цитата едет вся, текст — на свою строку", *складка("строка при ответе", 22, "line", [["write", "glass"], ["refSpace", "same"], ["entry", "text", 22]]))
    eq("Г14 прибавилась строка без ответа", *складка("строка", 22, "line", [["write", "glass"], ["entry", "text", 22]]))
    eq("Г15 текст стёрли — едет одно стекло", *складка("стёрли всё", -6, "line", [["write", "glass"]]))
    eq("Г16 высота не изменилась — везти нечего, пустой чат складывается не на глазах", ((с["ничего"]["вышло"], с["ничего"]["везёт"], с["ничего"]["порядок"]), с["пустой"]), ((False, None, ""), [True, "мерка вниз"]))
    eq("Г17 браузер и убранное движение — по-старому; приложение отказалось — тени нет", (с["никто"], с["отказ"]), ([None, None], [False, False]))
    р = o["ответ смахиванием"]
    eq("Г18 смахнутое отпустили: оно дома, а везёт его приложение оттуда, где видно, и стрелку с ним", (р["да"], р["везёт"], р["дома"]), (True, {"лента": True, "путь": 0, "кривая": "fold", "поле": 0, "кто": [["miniav", "back", -70], ["bub", "back", -70], ["swipeMark", "cue", -70]]}, ["", False]))
    eq("Г19 стрелка гаснет у приложения, у страницы её уже не видно; отказалось — всё ведёт страница", (р["стрелка"], р["потом"], р["отказ"]), (["0.001", True], False, [False, "-70px", ""]))
    л = o["сообщение летит"]
    eq("Г20 свой текст летит из поля: вбок и вниз от своего места, за вычетом пути ленты", {k: л["текст"][k] for k in ("да", "кривая", "путь", "старая", "класс", "время", "полёт")},
       {"да": True, "кривая": "sent", "путь": [6, -153, 198, 4, "none"], "старая": None, "класс": "line self textArriving", "время": ["time", 150, 150], "полёт": True})
    eq("Г21 сел — подписи сняты, а что изменилось в полёте, дорисовано", л["текст"]["сел"], ["", "", "line self", 0, None, "перерисовать"])
    eq("Г22 чужое проступает на месте, прежнее не трогаем", л["чужое"], ["came", None, [6, 0, 0, 4, "none"]])
    for что, класс in (("голосовое", "keyArriving"), ("кружок", "roundLanding")):
        eq(f"Г23 {что}: приложению сказано, куда лететь его кругу, а место под него пусто, пока не сел", л[что], {"едет": True, "куда": [230, 605, 44], "цвета": ["белый", "синий"], "класс": "line self " + класс, "пузырь": None, "сел": "line self"})
    eq("Г24 везёт приложение, только если есть что поднимать и не больше экрана; первое в пустом чате летит одно", л["когда"], [False, False, True, False, True])
    ц = o["цвет пузырей"]
    eq("Г25 цвет пузыря течёт от прежнего места к новому — у своих и чужих по-своему; кружки, вспышка и невидимые не тронуты", ц["вверх"], [[600, 250, "both", "End,Mid 28%", "Mid,Start 10%"], [100, 250, "both", "Bubble,Top 57%", "Bubble,Top 100%"]])
    eq("Г26 новое течение снимает прежнее; доехало до места — цвет снова свой", (ц["прежние"], ц["вниз"], ц["стоп"]), (["idle", "idle"], [[600, "backwards"], [100, "backwards"]], True))
    eq("Г27 чуть сдвинулось, движение убрано или браузер не умеет — не красим", (ц["чуть"], ц["спокойно"], ц["браузер_не_умеет"]), (0, 0, 0))
    к = o["с первого кадра"]
    eq("Г28 движение ждёт, пока его первый кадр на экране, и начатое вместе едет вместе", (к["быстро"]["ряд"], к["быстро"]["вместе"], к["быстро"]["отдельно"], к["быстро"]["время"]), (["paused", "paused", "running", "running"], True, True, True))
    eq("Г29 первый кадр рисовался долго — ждёт ещё один", (к["долго"]["ряд"], к["долго"]["время"]), (["paused", "paused", "paused", "running"], True))
    eq("Г30 снятое не оживает, на скрытой странице не ждём", (к["снятая"], к["скрыта"], к["ничего"]), ("idle", "running", None))
    п = o["под пальцем"]
    eq("Г31 держат сообщение: с 0,12 с сжимается 0,2 с на 15 точек, но не больше трети", (п["300"], п["40"]), ([0, 1, 0.95, 120, 200], [0, 1, 0.7, 120, 200]))
    eq("Г32 отпустили раньше — не дрогнуло, позже — расправляется оттуда, где сжалось; меню берёт его таким же", (п["тронул"], п["отпустил"], п["меню"]), (0, ["idle", [0.97, 1], 200, "ease-out"], [0.97, "idle"]))


def запись(eq, o):
    з = o["запись"]
    куб = lambda x, y, w, h: {"x": x, "y": y, "w": w, "h": h}
    eq("Д1 нет слова — пишет страница; нажали — приложению места кнопки, поля и скрепки, цитата и цвета", (з["без"], з["нажал"]), (False, [["record", {"op": "press", "video": False, "key": куб(382, 866, 46, 46), "field": куб(66, 866, 308, 46), "clip": куб(12, 866, 46, 46),
       "quote": {"name": "Олеся", "text": "Привет", "tint": "rgb(1, 2, 3)", "ink": "rgb(4, 5, 6)"}, "accent": "rgb(119, 74, 234)", "line": "#609cff", "day": True}], True]))
    eq("Д2 кнопка набухает, пока палец на ней; без пальца — `start`, без ответа цитаты нет", (з["отпустил"], з["щелчок"]), (False, ["start", None]))
    eq("Д3 коснулся — сменил микрофон на камеру; полосы нет — о местах молчит", (з["касание"], з["молчит"]), ([[["переключить"]], False], 0))
    eq("Д4 пишет: своё спрятано, раздел записи пуст, о новых местах сказано", (з["пишет"], з["сдвинулось"]), ([[["режим", "recording", False]], "compose taken", True, True], ["place"]))
    eq("Д5 пауза и крестик цитаты", (з["пауза"], з["крестик"]), ([["режим", "paused", False]], [["нажато", "refClose"]]))
    eq("Д6 отпустили — сообщение сразу в ленте, без файла; приложение знает, куда лететь", з["отправил"], [[["режим", "idle", False], ["в ленту", None, 3.46, False, 300, [1, 2]], ["record", {"op": "seen", "rides": False}]], "compose", False])
    пик, взял = (lambda н: ["record", {"op": "pick", "id": н}]), (lambda н: ["record", {"op": "took", "id": н}])
    eq("Д7 файл доезжает следом: назван приложению по номеру, отдан один раз, забранное подтверждено", (з["просит"], з["пусто"], з["файл"], з["лишнее"]),
       ([пик(1), ["нажато", ""]], [], [[["файл", 1, ["voice.m4a", "audio/mp4"]], взял(1)], ""], [взял(1)]))
    eq("Д8 кружок: вместо волны — кадр, место и цвета его круга", з["кружок"], [["режим", "idle", True], ["в ленту", None, 5, True, None, "кадр"], ["record", {"op": "seen", "rides": True, "to": куб(250, 600, 44, 44), "paint": "белый", "ink": "синий"}]])
    eq("Д12 файл кружка назван кружком: по имени и виду сервер решает, что с ним делать", з["кино"], ["файл", 3, ["round.mp4", "video/mp4"]])
    eq("Д9 запись пропала — сообщение узнаёт; везёт страница — ответ с её первым кадром", (з["пропал"], з["страница"]), ([["файл", 2, None]], [["режим", "в ленту"], [["record", {"op": "seen", "rides": False}]]]))
    eq("Д10 отмена и удаление — в корзину, каждая в свою; сброс — молча", з["конец"], [[["режим", "idle", False], ["корзина", False, 7]], [["режим", "idle", False], ["корзина", True, None]], [["режим", "idle", False]]])
    eq("Д11 чат закрыли посреди записи — приложению сказано, и дальше его не слушаем", з["закрыли"], [["record", {"op": "cancel"}], ["record", {"op": "drop"}]])
    eq("Д13 из чата уже вышли, а ждут двое — каждый файл находит своё сообщение", з["вышли"], [пик(4), ["файл", 4, ["voice.m4a", "audio/mp4"]], взял(4), пик(5), ["файл", 5, ["round.mp4", "video/mp4"]], взял(5)])
    eq("Д14 номера никто не ждёт — приложение не держит файл и очередь за ним; раздел собрали заново — с приложением говорит один", (з["чужой"], з["один"]), ([взял(9)], True))


def переходы(eq, т, o):
    ч, список, чат = o["чат приезжает"], {"назад": 0, "выход": 1, "имя": 0, "фото": 0, "новый": 1, "знак": 1}, {"назад": 1, "выход": 0, "имя": 1, "фото": 1, "новый": 0, "знак": 0}
    eq("Е1 чат приезжает листом, список с вкладками под ним — влево, у каждого свой плеер", (ч["едет"], ч["чей"], ч["LOG"]), ([["лист", "нажали", 400, 0], ["под ним", "нажали", 0, -120], ["под ним", "нажали", 0, -120], ["под ним", "нажали", 400, 0], ["под ним", "нажали", 0, -120]], [["сам", "list", "3"], ["двойник", "chat", "5"]], [["поехали", False]]))
    eq("Е2 шапка стоит: вместо настоящих — двойник с кнопками списка, сам список спрятан от чтения вслух", (ч["шапки"], ч["кнопки"], ч["вид"]), (["", "0 -130px"], ["hidden", "true", "true"], список))
    eq("Е3 кнопки перетекают: фото проступает первым, имя и «назад» — следом, синяя гаснет последней", (ч["рано"], ч["посреди"]), ({"назад": 0.89, "выход": 1, "имя": 0, "фото": 0.49, "новый": 1, "знак": 0.17}, {"назад": 1, "выход": 0.27, "имя": 0.66, "фото": 0.94, "новый": 0.79, "знак": 0}))
    eq("Е4 пока едет, по списку не нажать", (ч["список"], ч["после"]["список"]), ([True, False], False))
    п = ч["после"]
    eq("Е5 приехал — шапка своя, двойник ждёт над экраном, список остался спрятан", (п["шапки"], п["кнопки"], п["вид"], п["чей"], п["LOG"], п["тень"]), (["0 -130px", ""], ["hidden", "true", "true"], чат, [["сам", "", ""]], ["поехали", "кончили"], 1))
    у = o["чат уходит"]
    eq("Е6 чат открыт — всё готово заранее", (у["готов"], у["вид"]), (["0 -130px", "", "hidden", "true", "true"], чат))
    eq("Е7 уходит: лист — за край, список — на место, и по нему уже можно нажать", (у["едет"], у["уходит"], у["список"]), ([["лист", "нажали", 0, 400], ["под ним", "нажали", -120, 0]], True, False))
    eq("Е8 имя гаснет раньше фото, синяя кнопка уже есть, а знак на ней — позже", у["посреди"], {"назад": 1, "выход": 0.96, "имя": 0.13, "фото": 0.36, "новый": 1, "знак": 0})
    eq("Е9 пакет закрывает чат, только когда тот за краем; кнопки списка вернулись, двойник пуст", (у["рано"], у["LOG"], у["после"]), (False, ["поехали", "чат убран", "кончили"], ["", None, None, "", 0, False]))
    eq("Е10 клавиатура: в приложении уезжает с чатом, в браузере поле отпускают, когда чат уходит, — а не под пальцем", o["клавиатура едет с чатом"], {"палец вернул": [[], []], "палец увёл": [[], ["поле отпущено", "чат убран"]], "приложение": [["поехали", True], ["чат убран"], ["кончили", True]], "браузер": [["поле отпущено"], ["чат убран"]], "вернулся": [["поехали", True], ["кончили", False]]})
    п = o["палец только пошёл"]
    eq("Е11 палец только пошёл — шапку подменили и список отвели, а чат ещё стоит; передумал — вернули", (п["сразу"], п["передумал"]), (["", "0 -130px", "", -120, -120, -120], ["0 -130px", "", "", "", 1]))
    eq("Е12 повёл — держим, сколько бы ни вёл; отпустил — ушёл", (п["ведёт"], п["держит"], п["ушёл"]), ([True, "", "0 -130px"], ["", "0 -130px"], True))
    eq("Е13 чат уезжает, а по списку под ним нажали — открывается строка; увёл палец или рано — нет", o["нажали по списку"], {"строка": True, "дождались": [True, True, False], "увёл палец": False, "рано": False})
    к = o["чат поверх карточки"]
    eq("Е14 из карточки чат едет на неё, со своей шапкой, и плеер у каждой свой", (к["да"], к["едет"], к["высота"], к["шапка"], к["чей"], к["двойник"]), (True, [["лист", "нажали", 400, 0], ["под ним", "нажали", 0, -120], None], "3", "", [["сам", "card", "4"], ["двойник", "chat", "6"]], None))
    eq("Е15 пальцем его по дороге не взять; приехал — карточки нет, и пакет закончил своё", (к["палец"], к["посреди"], к["после"]), (0, True, [False, ["поехали", "кончили", "карточки нет"], [["сам", "", ""]], ""]))
    eq("Е16 «назад» на полпути: под чатом уже список, а уходит он оттуда, где виден", к["назад"], [False, True, True, True])
    eq("Е17 окно стало широким — список снова сам по себе", o["окно стало широким"], [True, False, "", None, None, 0])
    н, пусто = o["чата не стало"], ["", None, None, 0]
    eq("Е18 чата не стало без перехода — кнопки списка на месте, двойник пуст", (н["было"], н["стало"]), (["hidden", "true", "true"], пусто))
    eq("Е19 не стало посреди дороги — ход снят; повернули в дороге — список снова сам по себе", (н["вДороге"], н["повернули"]), (["", None, None, "0 -130px", "", "", "", ["поехали", "кончили"]], пусто))
    eq("Е20 палец чуть съехал: шапку подменяем, только если он на ленте, — иначе пропало бы нажатие на её кнопку", o["палец чуть съехал"], {"лента": True, "шапка": False, "вниз": False, "нельзя": False})
    eq("Е21 меню сообщения открыто: клавиатура ушла — оно стоит, повернули телефон — закрылось", o["меню и клавиатура"], {"клавиатура ушла": ["мерка", "вниз"], "повернули": ["мерка", "вниз", "меню закрыто"]})
    eq("Е22 о том, что чата нет, пакет говорит переходу сам", "passage.bare();" in т["нет_чата"], True)


def вкладки(eq, т, o):
    в, имя = o["вкладки сменяются"], {"chats": "чаты", "contacts": "контакты", "calls": "звонки"}
    ряд = [("chats", "contacts"), ("contacts", "chats"), ("contacts", "calls")]
    for номер, (откуда, куда) in enumerate(ряд, 1):
        п = в[f"{откуда} → {куда}"]
        eq(f"Ж{номер} {имя[откуда]} → {имя[куда]}: прежняя тает поверх новой за 0,1 с, а новая под ней уже стоит",
           (п["ходы"], п["ждёт"], п["пошла"], п["сразу"]["тает"], п["сразу"]["спрятан"], п["сразу"]["внутри"] if куда != "chats" else "контакты", п["растаяла"]),
           ([[имя[откуда], 100, "ease-in-out", "both", [1, 0]]], "paused", "running", [имя[откуда]], False, имя[куда] if куда != "chats" else "контакты", [имя[откуда]]))
    eq("Ж4 растаяла — от неё ничего не осталось, и раздел назван новым", [[(п := в[f"{a} → {b}"])["после"]["тает"], п["после"]["раздел"], п["после"]["спрятан"], п["после"]["слоёв"], п["движений"]] for a, b in ряд],
       [[[], "contacts", False, 3, 0], [[], "chats", True, 3, 0], [[], "calls", False, 3, 0]])
    eq("Ж5 список чатов виден, пока тает, а лишний слой нужен только контактам и звонкам", [[в[f"{a} → {b}"]["сразу"]["раздел"], в[f"{a} → {b}"]["лишних"]] for a, b in ряд], [["chats", 0], ["chats", 0], ["calls", 1]])
    м = o["прежняя вкладка на своём месте"]
    eq("Ж6 прежний список тает там, где его листали, и место его запомнено", (м["рядом"], м["класс"], м["свой"], м["место"], м["помнит"]), (True, "hubPane parting", True, 240, 240))
    eq("Ж7 печатали в поиске — поле отпущено; чужое поле не трогаем", (м["отпущено"], м["чужое"]), (True, True))
    eq("Ж8 нажимают подряд — тает одна, и ни одна не застряла", list(o["вкладки подряд"].values()),
       [[[["чаты"], ["контакты"]], "calls", {"тает": [], "раздел": "calls", "спрятан": False, "внутри": "звонки", "слоёв": 3}],
        [[["контакты"], ["звонки"]], "contacts", {"тает": [], "раздел": "contacts", "спрятан": False, "внутри": "контакты", "слоёв": 3}],
        [[["чаты"], ["контакты"]], "chats", {"тает": [], "раздел": "chats", "спрятан": True, "внутри": "контакты", "слоёв": 3}]])
    eq("Ж9 новую листают или нажали — прежней сразу нет; сам список встал на место или докручивается прежний — не мешает", o["вкладки и палец"],
       {"чаты докручиваются": 1, "прежняя докручивается": 1, "новая встала на место": 1, "новую листают": 0, "новую нажали": 0, "нажали на полосу": 1})
    б = o["вкладки без таяния"]
    eq("Ж10 в две колонки — движения пакета; «меньше движения» и чужой журнал звонков — сразу", (б["широко"], б["спокойно"], б["чужой_журнал"]),
       ([[], "calls", [0.18, 0.24]], [{"тает": [], "раздел": "chats", "спрятан": True, "внутри": "контакты", "слоёв": 3}, 0], [[], "calls", 0]))
    п = o["вкладки с полосой"]
    eq("Ж11 полоса «Все» едет между вкладками, пока прежняя тает, и убирается вместе с ней", (п["полоса"], п["тает"], п["едет"], п["проступает"], п["после"]),
       (1, ["чаты"], 1, 0, [0, {"тает": [], "раздел": "contacts", "спрятан": False, "внутри": "контакты", "слоёв": 3}]))
    н = o["нажали по вкладке под чатом"]
    eq("Ж12 чат уезжает, а вкладку под ним нажали — нажата вкладка, а не строка под полосой", н["нажато"], ["hubTab"])
    eq("Ж13 пока уезжает, работают вкладки и список; сам чат — нет", (н["уходит"], н["доходит"]), ({"вкладка": True, "строка": True, "чат": False, "нигде": False, "не_дошёл": False}, 3))
    eq("Ж14 стоит — работает всё; приезжает — список под ним нет; занят — ничего", (н["стоит"], н["занят"]), ([True, False], [False] * 3))
    вид = т["вид"]
    eq("Ж15 тающая лежит поверх новой и нажатий не берёт, а полосу под уходящим чатом никто не запирает",
       (len(re.findall(r"#amt#amt \.layout>\.parting\{position:absolute;inset:0;z-index:2;pointer-events:none\}", вид)), re.findall(r"[^{}\n]*hubDock[^{}]*\{[^{}]*pointer-events:none", вид)), (1, []))


def окна(eq, т, o):
    П = "translateY(7px) scale(.972)"
    у = o["окно уходит"]
    eq("З1 окно закрыли: раздел свободен сразу, а окно тает там же, где стояло, с той же прокруткой", (у["слои"], у["роль"], у["место"], у["прокрутка"], у["нажать"], у["видео"]),
       ([["overlay small", 0, False], ["sheetOut small seenOff", 1, True]], None, ["absolute", "15px", "62px", "340px", "500px", "none", "none"], 120, 0, 1))
    eq("З2 затемнение гаснет отдельно от окна, и оба — с того, что было видно; 0,18 с, и следа нет", (у["ходы"], у["пошло"], у["ещё"], у["после"]),
       ([["слой::before", 180, "forwards", [{"opacity": ".9"}, {"opacity": 0}], "paused"], ["окно", 180, "forwards", [{"opacity": ".8", "transform": "none"}, {"opacity": 0, "transform": П}], "paused"]],
        ["running", "running"], 2, [["overlay small", 0, False]]))
    с = o["окно смахнули"]
    eq("З3 смахнули вниз — едет дальше вниз оттуда, где отпустили, и не замирая", с[0], [[{"opacity": ".6", "transform": "translateY(100px)"}, {"opacity": 0, "transform": "translateY(150px)"}], "running"])
    eq("З4 закрыли, пока окно ещё входило, — уходит туда же, откуда шло", с[1], [[{"opacity": "1", "transform": "translateY(6px)"}, {"opacity": 0, "transform": П}], "paused"])
    eq("З5 следом другое окно — затемнение остаётся ему, второго поверх нет", o["следующее окно"], [["слой::before", [{"opacity": 0}, {"opacity": 0}]], ["окно", [{"opacity": "1", "transform": "none"}, {"opacity": 0, "transform": "scale(.9)"}]]])
    в = o["слой уходит весь"]
    eq("З6 лист папок уходит сам, без двойника; страница — целиком, и раскладка под ней не дёргается вслед за клавиатурой", (в["лист"], в["страница"]),
       ([[["fdLayer seenOff", 1, True]], [["слой::before", {"opacity": 0}], ["окно", {"opacity": 0, "transform": "translateY(45px)"}]], "absolute", "", 0],
        [[["fdLayer seenOff", 1, True]], [["слой", {"opacity": 0, "transform": "translateY(45px)"}]], "", "34px", 0]))
    eq("З7 «меньше движения» — исчезает сразу; закрытое и пустое второй раз не тает", o["уходить нечему"],
       {"меньше движения": [[["overlay small", 1]], 0], "меньше движения, весь слой": [[], 0], "уже закрыто": [[["overlay small", 1]], 0], "пусто": [1, 0]})
    м = o["меню тает двойником"]
    eq("З8 меню остаётся в странице целым, а тает двойник: оттуда, где стояло, без входа и без нажатий", (м["слои"], м["своё"], м["двойник"], м["ходы"]),
       ([["gpMenu", 1, False], ["gpMenu seenOff", 1, True]], [True, False, ""], ["none", 0], [["слой", 180, "forwards", [{"opacity": ".7", "transform": "translateX(-50%)"}, {"opacity": 0, "transform": "scale(.88)"}], "paused"]]))
    eq("З9 двойник убран; спрятанное меню и «меньше движения» — без двойника", (м["после"], м["спрятано"], м["спокойно"]), (1, 1, 1))
    eq("З9а два стекла едут вместе, а тают порознь: под общей прозрачностью они не размывают", м["порознь"],
       [["panel", [{"opacity": ".5"}, {"opacity": 0}]], ["слой", [{"transform": "none"}, {"transform": "scale(.92)"}]]])
    ч = o["окна чата"]
    eq("З10 окно проявляется вместе с затемнением, следующее встаёт на том же; закрыли — уходит, и один раз", (ч["первое"], ч["следующее"], ч["закрыли"], ч["закрыто"], ч["снова"]),
       ([["panel", 230, [0, 1]], ["overlay::before", 200, [0, 1]]], [["уходит", 1, True], ["panel", 230, [0, 1]]], [["уходит", 1, False]], True, []))
    eq("З11 вопрос об удалении уходит по-своему, снизу", ч["удаление"], ["лист удаления"])
    п = o["окно под пальцем"]
    eq("З12 смахнули — закрыто сразу, один раз; чуть потянули — встало на место; раздел занят — попробует ещё раз", п,
       {"смахнули": [["закрыть"], []], "чуть": [[["едет", 0]], []], "занято": [["закрыть", ["едет", 150]], ["закрыть"]]})
    eq("З13 «Ещё» у человека и у группы тает, пока меню ещё на экране, и второй раз не тает", o["меню карточек"],
       [[["окно", "profileShade more", False, "scale(.88)"], ["меню", "gpMenu", False, "scale(.88)"]], True, 0, True])
    вид = т["вид"]
    eq("З14 затемнение — слоем ::before у всех окон, у самого слоя его нет; входа из пакета у окна нет, уходящее нажатий не ловит",
       (len(re.findall(r"#amt :is\(\.overlay\.anchored,\.overlay:has\(>:is\(\.panel,\.eraseSheet\)\),\.reactionAway,\.sheetOut:has\(>\.panel\),\.profileShade,\.fd-sheet\)(?:\{background:none;animation:none\}|::before\{background:var\(--glass-veil\)\})", вид)),
        "#amt .overlay>.panel{animation:none}" in вид, "#amt .seenOff{pointer-events:none}" in вид), (2, True, True))
    eq("З15 под вопросом об удалении проявляется только затемнение: под общей прозрачностью стекло не размывает", "pseudoElement:'::before'" in т["вход_окна"], True)

    eq("З16 меню нажали, пока печатали: фокус заберёт, когда раскрывается; закрыли раньше — не тронет; без клавиатуры не ждёт; место — на весь экран",
       (o["меню над клавиатурой"], ".tmBox.kbOver #amt .overlay.anchored{--team-bottom:var(--safe-bottom,0px)}" in вид),
       ({"печатали": [[False, 0], [False, 0], [True, 1]], "не печатали": [[True, 1]] * 3, "закрыли раньше": [[False, 0]] * 3}, True))


def порчи():
    Х, П, С, Б, В, Л, К, Т = "ход", "переход", "связка", "буквы", "вид", "лист", "подъём", "вкладки"
    return [
        ("нижний едет вровень", Х, "behind:.3,", "behind:.6,"),
        ("тень гуще", Х, "dim:.1,", "dim:.3,"),
        ("пружина не системная", Х, "press:{speed:20.94,calm:1}", "press:{speed:14,calm:1}"),
        ("отпустил — без отскока", Х, "loose:{speed:20.94,calm:.85}", "loose:{speed:20.94,calm:1}"),
        ("дорога качается у места", Х, "   if((to-x)*(to-from)<=0||Math.abs(to-x)<.001", "   if(Math.abs(to-x)<.001"),
        ("лист оторвался от края", Х, "out.push(Math.max(0,Math.min(1,x)))", "out.push(x)"),
        ("спутник едет с нижними", Х, "i>s.mates?(p-1)", "i>0?(p-1)"),
        ("спутник виден раньше листа", Х, "s.moving.slice(0,1+s.mates)", "s.moving.slice(0,1)"),
        ("док потерял свой сдвиг", Х, "(el.matches('.hubDock')?'translateX(-50%) ':'')", "''"),
        ("метки листа и нижних перепутаны", Х, "(i?.009:.008)", "(i?.008:.009)"),
        ("откуда и куда перепутаны", Х, "${to(i)/1e6},${1+speed/1e3},0,0,0,${from(i)/1e6}", "${from(i)/1e6},${1+speed/1e3},0,0,0,${to(i)/1e6}"),
        ("скорость не названа", Х, "${1+speed/1e3}", "1"),
        ("номер хода больше девяти", Х, "glides=(glides+1)%10", "glides=(glides+1)%12"),
        ("приложению о ходе не сказано", Х, "   app?.go(glides,hasKeys)\n", ""),
        ("лист остался невидимым", Х, "   for(const el of sheets(s))el.style.opacity=''\n", ""),
        ("тень осталась", Х, "   shade().style.opacity=''\n", ""),
        ("о конце хода не сказано", Х, "   s.app?.end(!!s.isLeaving&&s.hasKeys)\n", ""),
        ("вернулся, а клавиатуру спрятали", Х, "s.app?.end(!!s.isLeaving&&s.hasKeys)", "s.app?.end(s.hasKeys)"),
        ("браузер: начало пути пропало", Х, "const how={delay:s.app?0:GLIDE.lag,", "const how={delay:0,"),
        ("приложение: тень опоздала", Х, "const how={delay:s.app?0:GLIDE.lag,", "const how={delay:GLIDE.lag,"),
        ("браузер: из-под пальца лист прыгнул", Х, "       if(isByPage)put(glideSpot(way,t))\n", ""),
        ("уезжающий сразу за краем", Х, "if(!end[i])el.style.translate='0px'", "el.style.translate=end[i]+'px'"),
        ("приезжающий так и стоит за краем", Х, "   s.moving.forEach((el,i)=>{if(!end[i])el.style.translate='0px'})\n", ""),
        ("скорость не в долях пути", Х, "s.p===to?0:v/(s.p-to)", "v"),
        ("отпустил — едет как нажали", Х, "sign(spring===GLIDE.press?1:2,", "sign(1,"),
        ("поймали — лист прыгнул", Х, "put(way?glideSpot(way,t):s.p);stop(s)", "put(s.p);stop(s)"),
        ("поймали — скорость забыта", Х, "const i=Math.floor(t/GLIDE.step),v=way&&i+1<way.length?", "const i=Math.floor(t/GLIDE.step),v=way&&i+1<0?"),
        ("поймали — никому не сказано", Х, "stop(s);sign(0);still()", "stop(s);sign(0)"),
        ("браузер: лист рисуется за краем", Х, "   put(1-1/s.wide)\n", "   put(1)\n"),
        ("новый лист мелькнул на месте", Х, "   if(s.app&&!reduced())for(const el of sheets(s))el.style.opacity=GLIDE.faint\n", ""),
        ("лист так и отстаёт от пальца", Х, "   if(last)slack*=Math.exp((last[0]-at)/45)\n", ""),
        ("лист прыгнул под палец", Х, "from=trip.p*trip.wide;slack=x;past=[]", "from=trip.p*trip.wide;slack=0;past=[]"),
        ("помнит скорость, которой уже нет", Х, "fresh=past.filter(([t])=>at-t<90),a=fresh[0]", "fresh=past,a=fresh[0]"),
        ("широкий экран: тянуть до половины", Х, "Math.min(187.5/trip.wide,.5)", ".5"),
        ("узкий экран: тянуть дальше половины", Х, "Math.min(187.5/trip.wide,.5)", "187.5/trip.wide"),
        ("брошенный ползёт", Х, "gone(v>1.5?v*4.25:v,", "gone(v,"),
        ("нельзя, а ушёл", Х, "if(may&&trip.p+v*.35", "if(trip.p+v*.35"),
        ("нажатие по чату ушло в список", Х, "&&x<trip.wide*glideSpot(trip.way,performance.now()-trip.since)", ""),
        ("двойник под карточкой", Х, "upper.style.zIndex=level+1", "upper.style.zIndex=level-1"),
        ("двойника читают вслух", Х, "twin.inert=true;twin.setAttribute('aria-hidden','true')", "twin.inert=true"),
        ("полоска двойника стоит", Х, "   same.observe(real.querySelector('.pbLine'),{attributes:true,attributeFilter:['style']})\n", ""),
        ("двойник остался", Х, "   twin?.remove();twin=null\n", "   twin=null\n"),
        ("плеер чата в одежде карточки", Х, "lower.dataset.seat=look(below)", "lower.dataset.seat=look(sheet)"),
        ("в светлом чате плеер тёмный", Х, "/-day$/.test(el.dataset.wallpaper)?'day':'chat'", "'chat'"),
        ("обратно — с самого начала", Х, "     if(isBack&&fading?.playState==='running')return fading.reverse()\n", ""),
        ("плеер врезался", Х, "easing:isBack?GLIDE.home:", "easing:isBack?'linear':"),
        ("после полёта плееров два", Х, "mine.playbackRate>0&&!isBack)join()", "mine.playbackRate>0&&!isBack)0"),
        ("место отдано до езды", Х, "   if(isOn)bar.dataset.wait=''\n", ""),
        ("места так и не дали", Х, "   delete bar.dataset.wait\n", ""),
        ("передумали — экран прыгнул", Х, "const from=ride?ride.from+(ride.to-ride.from)*done:isOn?0:1", "const from=isOn?0:1"),
        ("плеер мигает дважды", Х, "a.transitionProperty!=='display')a.cancel()", "a.transitionProperty!=='display')0"),
        ("в две колонки список прыгает", Х, ".find(x=>x.offsetWidth>=wide)", ".find(x=>x.offsetWidth)"),
        ("плеер двигает картинку, а не чат", Х, ".filter(x=>x.offsetWidth&&!COVERS.has(x)).at(-1)", ".filter(x=>x.offsetWidth).at(-1)"),
        ("раздел закрыт, а плеер под присмотром", Х, "()=>{eye.disconnect();land()}", "()=>{land()}"),
        ("под карточкой человека едет чат, а не группа", Х, "return card.length?card:chat.length?chat:", "return chat.length?chat:card.length?card:"),
        ("сбоку от чата светит список", Х, "const floor=under[0]?.matches('main,.groupProfile')", "const floor=under[0]?.matches('.groupProfile')"),
        ("углы остались круглыми", Х, "on?'var(--corner,0px)':''", "'var(--corner,0px)'"),
        ("карточку убрали до хода", Х, "   else if(SLIDE?.isOn)requestAnimationFrame(()=>requestAnimationFrame(away))\n", "   else if(SLIDE?.isOn)away()\n"),
        ("браузер: карточку убрали в начале", Х, "   else exit.then(away)\n", "   else away()\n"),
        ("«Поиск»: чат ещё заперт", Х, "   if(isAtOnce)away()\n   else if", "   if"),
        ("из чата карточка ушла вбок", Х, "if(!fits()||exit||!isPush&&!glide.trip&&!forSearch)return false", "if(!fits()||exit)return false"),
        ("карточка уходит дважды", Х, "if(!fits()||exit||!isPush", "if(!fits()||!isPush"),
        ("по полю карточка едет", Х, "const own='input,textarea,", "const own='textarea,"),
        ("по вкладкам карточка едет", Х, "[contenteditable],[role=tablist],.gpMenu", "[contenteditable],.gpMenu"),
        ("занятую карточку смахнули", Х, "&&fits()&&may()&&", "&&fits()&&"),
        ("листают вниз, а карточка едет", Х, "if(x<=1.24*Math.abs(y)){d=null;return}", "if(x<=0){d=null;return}"),
        ("палец забрали у кнопки — карточка бросила его", Х, "||e.type==='lostpointercapture'&&e.target!==el)return", ")return"),
        ("палец отняли, а карточка ушла", Х, "e.type==='pointerup'?glide.free():glide.back()", "glide.free()"),
        ("прежний полёт не доведён", Х, "   settleProfile(el)\n   glide.grab(x)\n", "   glide.grab(x)\n"),
        ("второй палец перехватил карточку", Х, "if(!d&&!exit&&e.isPrimary", "if(!exit&&e.isPrimary"),
        ("нажали сквозь картинку", Х, "shade.style.pointerEvents='auto'", "shade.style.pointerEvents=''"),
        ("картинку убрали до чата", Х, " if(cover)return void cover.last.push(last)\n", ""),
        ("последнее дело пакета забыто", Х, " for(const run of cover.last)run()\n", ""),
        ("пол картинки остался", Х, "for(const x of [cover.floor,cover.shade,cover.el])x.remove()", "for(const x of [cover.shade,cover.el])x.remove()"),
        ("движение убрано, а картинка лежит", Х, "||matchMedia('(prefers-reduced-motion: reduce)').matches)return !!COVER", ")return !!COVER"),
        ("конца картинки пакет не дождался", Х, " if(COVERS.has(page))return {finished:COVERS.get(page).gone,cancel(){}}\n", ""),
        ("список под чатом читают вслух", П, "el?.setAttribute('aria-hidden','true')", "0"),
        ("кнопки списка видны сквозь шапку", П, "el.style.visibility=on?'hidden':''", "el.style.visibility=''"),
        ("шапка уехала с чатом", П, "     if(head)head.style.translate=on?ASIDE:''\n", ""),
        ("двойник шапки остался", П, "kit.top.style.translate=on?'':ASIDE", "kit.top.style.translate=''"),
        ("о клавиатуре не сказано", П, "     return isApp&&!p&&!!typing()\n", "     return false\n"),
        ("пакет закрыл чат посреди пути", П, "try{await glide.leave(v,spring,since)}catch{return}", "glide.leave(v,spring,since).catch(()=>{});await 0"),
        ("повернули в дороге, а двойник прежний", П, "if(s.isLeaving||!fits()){hide(false);empty()}", "if(s.isLeaving||!fits())hide(false)"),
        ("имя гаснет вместе с фото", П, "text:[90,0,130,70]", "text:[150,0,170,0]"),
        ("знак на синей кнопке раньше неё", П, "sign:[130,70,80,0]", "sign:[130,0,80,0]"),
        ("два «назад» гаснут разом", П, "kit.left?{...TURNS,...BACKS}:TURNS", "TURNS"),
        ("передумал, а шапка чужая", П, "     rest=setTimeout(()=>{if(!glide.trip)cool()},700)\n", ""),
        ("список не отведён заранее", П, "     under(-GLIDE.behind*$('.layout').clientWidth+'px')\n", ""),
        ("увёл палец, а строка открылась", П, "<10)was.node.click()", "<100)was.node.click()"),
        ("по приезжающему чату нажали в список", П, "const node=glide.isPast(e.clientX)&&e.target", "const node=e.target"),
        ("по списку под приезжающим нажали", П, "&&!glide.trip.isLeaving&&!!node?.closest(", "&&glide.trip.isLeaving&&!!node?.closest("),
        ("чат из карточки едет над списком", П, "     cover=COVER;COVER=null\n", "     COVER=null\n"),
        ("палец взял чат на пути с карточки", П, "if(!cover)run(...how)", "run(...how)"),
        ("карточка под чатом осталась", П, "edge(false);player.join();uncover(was)}", "edge(false);player.join()}"),
        ("«назад» с карточки — чат прыгнул", П, "return out(glide.take(p),GLIDE.press)", "return out(glide.take(),GLIDE.press)"),
        ("широкое окно, а список спрятан", П, "if(!glide.trip&&$('main')&&!fits()){cool();hide(false);empty()}", "if(!glide.trip&&$('main')&&!fits()){cool();empty()}"),
        ("чата не стало, а кнопок списка нет", П, "const bare=()=>{clear();hide(false);empty()}", "const bare=()=>{clear();empty()}"),
        ("чата не стало, а двойник прежний", П, "const bare=()=>{clear();hide(false);empty()}", "const bare=()=>{clear();hide(false)}"),
        ("чата не стало, а лист едет", П, "const bare=()=>{clear();", "const bare=()=>{"),
        ("пакет не сказал, что чата нет", "нет_чата", "passage.bare();", ""),
        ("повернули в дороге — список без кнопок", П, "if(s.isLeaving||!fits())", "if(s.isLeaving)"),
        ("браузер: поле отпущено под пальцем", П, "     return isApp&&!p&&!!typing()\n", "     if(!isApp)typing()?.blur()\n     return isApp&&!p&&!!typing()\n"),
        ("браузер: чат ушёл, а клавиатура осталась", П, "     if(!glide.trip.app)typing()?.blur()\n", ""),
        ("палец съехал на кнопке шапки — нажатие пропало", "съехал", "d.pass&&d.scroll&&x>2", "d.pass&&x>2"),
        ("меню закрылось вместе с клавиатурой", "размер", "modal==='options'&&isTurned", "modal==='options'"),
        ("повернули, а меню висит", "размер", "const isTurned=lastW!==width", "const isTurned=false"),
        ("движение сняли — лист застрял", Х, "||a.playState==='idle'", ""),
        ("плеер появился — ход страницы снят", Х, "if(a.animationName||a.transitionProperty&&a.transitionProperty!=='display')", "if(a.transitionProperty!=='display')"),
        ("у двойника плеера своё меню", Х, "   for(const el of twin.querySelectorAll('.seenOff'))el.remove()", "   "),
        ("мышь отпустили за окном, а карточка едет", Х, "   if(!d.isOn&&e.pointerType==='mouse'&&!e.buttons){d=null;return}", "   "),
        ("первый кадр долгий — начало пропало", С, "requestAnimationFrame(now=>now-first>40?requestAnimationFrame(go):go())", "requestAnimationFrame(go)"),
        ("движение не ждёт первого кадра", С, " a.pause()\n if(setOff)", " if(setOff)"),
        ("снятое движение ожило", С, "if(x.playState==='paused')x.play()", "x.play()"),
        ("сжалось вдвое сильнее", С, "inset:15}", "inset:30}"),
        ("сжалось до нити", С, "Math.max(.7,1-PRESS.inset/el.offsetWidth)", "1-PRESS.inset/el.offsetWidth"),
        ("короткое касание дёрнуло сообщение", С, "  if(now<1)el.animate(", "  el.animate("),
        ("красим и чуть сдвинувшееся", С, "Math.abs(to-from)<60", "Math.abs(to-from)<6"),
        ("два течения цвета сразу", С, " stopTones()\n const box=feed", " const box=feed"),
        ("свои и чужие цвета перепутаны", С, "turn=mine?.48:.54", "turn=mine?.54:.48"),
        ("цвет так и остался чужим", С, "fill:to?'both':'backwards'", "fill:'both'"),
        ("кружок перекрашен", С, "||bub.matches('.photoOnly,:has(.roundNote)'))continue", ")continue"),
        ("ход не узнал отказа", С, "if(type==='slide'&&data?.no)slide.isOn=false", "if(type==='slide'&&data?.no)0"),
        ("чужое слово остановило ход", С, "if(type==='slide'&&data?.no)slide.isOn=false", "if(data?.no)slide.isOn=false"),
        ("номер подъёма — ноль", С, "turn=turn%9+1", "turn=(turn+1)%10"),
        ("нулевой подъём не дошёл", С, "(Math.round(Math.abs(way)*16)+1)*40", "Math.round(Math.abs(way)*16)*40"),
        ("лента опустилась, а поехала вверх", С, "(way<0?1-code:1+code)", "(1+code)"),
        ("два подъёма в кадре — виден один", С, "   way=fresh.way+=way;by=fresh.by+=by\n", ""),
        ("плавность пакета съела подпись поля", С, "el.style.transition=sign&&'none';el.style.transform=sign", "el.style.transform=sign"),
        ("прежние подписи остались", С, "   for(const el of dressed)if(!fresh.parts.has(el)){dressed.delete(el);seat(el,'')}\n", ""),
        ("подписи не снимаются", С, "rest=setTimeout(()=>{feed.style.transform='';for(const el of dressed)seat(el,'');dressed.clear()},900)", "rest=0"),
        ("о закрытом чате спросили", С, "if(asked===feed)app.send('rise',{})", "app.send('rise',{})"),
        ("оформление меняют, а лента едет", С, ":not(.kbStay,.themeEditing)", ":not(.kbStay)"),
        ("части поля без своего пути", С, "[what,own=by]", "[what,own=0]"),
        ("запись: цитаты нет, а она названа", С, ".refSpace>.ref:not([hidden]) .refSource", ".refSpace>.ref .refSource"),
        ("запись: приложение тронулось раньше ленты", С, "if(move)move.ready.then(tell,tell);else tell()", "tell()"),
        ("запись: файл ушёл дважды", С, "  owed.delete(id)\n", ""),
        ("запись: файл чужому сообщению", С, "id=parseInt(file?.name)", "id=[...owed.keys()].at(-1)"),
        ("запись: приложению не сказано, какой файл", С, "{say('pick',{id});pick.click()}", "pick.click()"),
        ("запись: файл взяли и промолчали", С, "{give(id,file);took(id)}", "give(id,file)"),
        ("запись: забранное не подтвердили", С, "  else took(id)                 // файл", "  // файл"),
        ("запись: выбор помнит прежний файл", С, "  pick.value=''\n", ""),
        ("запись: о пропаже промолчали", С, "  if(t==='lost')give(id)\n  else if(t!=='file')", "  if(t!=='file')"),
        ("запись: раздел собрали заново — отвечают двое", С, "if(PEN||!app", "if(!app"),
        ("запись: о местах говорим без нужды", С, "if(on)say('place',seat())", "say('place',seat())"),
        ("запись: вместо кадра — волна", С, "d.video?d.shot:d.bars", "d.bars"),
        ("запись: кружок назван голосовым", С, "item.round?'round.mp4':'voice.m4a'", "'voice.m4a'"),
        ("запись: своё поле не спрятано", С, "on=true;compose.classList.add('taken')", "on=true"),
        ("запись: отпустил, а кнопка набухла", С, "for(const name of ['pointerup','pointercancel','lostpointercapture'])button", "for(const name of ['pointercancel','lostpointercapture'])button"),
        ("запись: закрытый чат ещё слушает", С, "if(scene===hear)scene=null;", ""),
        ("запись: закрыли, а приложение пишет", С, "if(on)say('drop')", "0"),
        ("запись: отмена и удаление — в одну корзину", С, "if(d.how==='cancel')bin(false,from)", "if(d.how==='cancel')bin(true)"),
        ("строка при ответе — цитата проступает заново", Б, "if(ref)parts.push(row?[ref,1]:[space,3])", "if(ref)parts.push([ref,1])"),
        ("пустой текст поехал", Б, "if(!row&&text.value)parts.push", "if(!row)parts.push"),
        ("складываем то, что не менялось", Б, "     if(!by)return false\n", ""),
        ("тень цитаты осталась", Б, "{write.append(gone);setTimeout(()=>gone.remove(),400)}", "{write.append(gone)}"),
        ("тень цитаты не на месте", Б, "bottom:high-top-height+'px'", "bottom:top+'px'"),
        ("лента не у конца", Б, "     if(follow)bottom()\n     const parts", "     const parts"),
        ("смахнутое осталось в стороне", Б, "   row.style.removeProperty('--shift');row.classList.remove('tugging')\n   mark.style", "   mark.style"),
        ("стрелка не гаснет", Б, "[mark,5,x]", "[mark,4,x]"),
        ("первое сообщение не летит", Б, "(way>1||!way&&!oldIds.size)", "way>1"),
        ("везём больше экрана", Б, "&&way<feed.offsetHeight&&host.rise", "&&host.rise"),
        ("чужое летит как своё", Б, "host.rise?.go(feed,way,local?0:1)", "host.rise?.go(feed,way,0)"),
        ("текст летит не из поля", Б, "source.bottom-to.bottom+6-led.way", "source.bottom-to.bottom+6"),
        ("плавность пакета съела полёт", Б, "signed.push(el);el.style.transition='none';el.style.transform=", "signed.push(el);el.style.transform="),
        ("прежние сообщения проступают заново", Б, "rows.filter(row=>!oldIds.has(row.dataset.mid))", "rows"),
        ("что изменилось в полёте — потеряно", Б, "     if(stale&&!aloft.size&&!destroyed){stale=false;oldFeed=null;paint()}\n", ""),
        ("круг виден дважды", Б, "   if(name)local.classList.add(name)\n", ""),
        ("подпись полёта осталась", Б, "     for(const el of signed)el.style.transform=el.style.transition=''\n", ""),
        ("приложение: другая точность места", Л, "from = matrix.m43 * 1_000_000", "from = matrix.m43 * 100_000"),
        ("приложение: ходы в другом порядке", Л, "case hand, press, loose, rest", "case rest, press, loose, hand"),
        ("приложение: своя пружина", Л, "let pace = 20.94,", "let pace = 18.0,"),
        ("приложение: свой отскок", Л, "self == .loose ? 0.85 : 1", "self == .loose ? 0.7 : 1"),
        ("приложение: лист не узнаёт", Л, "isChat = code < 900", "isChat = code < 800"),
        ("приложение: кривые в другом порядке", К, "case sent, came, fold, line", "case came, sent, fold, line"),
        ("приложение: части поля в другом порядке", К, "case glass, came, gone, same", "case glass, gone, came, same"),
        ("приложение: путь в других долях", К, "way = Double(size / 40 - 1) / 16", "way = Double(size / 40 - 1) / 8"),
        ("приложение не разбирает слова", "экран", '        case "rise": return low', '        case "raise": return low'),
        ("приложение не обещает слова", "мост", "'slide', 'rise', 'keys'", "'rise', 'keys'"),
        ("приложение: запись сданной не считает", "экран", '        case "took": recorder.mail.took(data["id"].int ?? 0)\n', ""),
        ("приложение: почта говорит незнакомое", "почта", 'tell(["t": "lost"', 'tell(["t": "gone"'),
        ("приложение: незнакомое слово записи", "запись", 'tell(["t": "still"])', 'tell(["t": "pause"])'),
        ("поле подписано не стеклом", В, ".005,3,1,0,0,0,0,1)}", ".005,0,1,0,0,0,0,1)}"),
        ("пола на телефоне нет", В, " #amt .passFloor{display:block}\n", ""),
        ("вкладка: тает вся страница пакета", Т, "part.sheet&&play(part.sheet,", "play(pane,"),
        ("вкладка: тает вдвое дольше", Т, "[{opacity:1},{opacity:0}],100,", "[{opacity:1},{opacity:0}],200,"),
        ("вкладка: новая проступает из темноты", Т, "opacity=.18)=>!part.sheet&&play(el,", "opacity=.18)=>play(el,"),
        ("вкладка: прежняя не тает", Т, "     if(glide)part.take(before,next)\n", ""),
        ("вкладка: раздел назван раньше времени", Т, "if(part.sheet!==inbox)layout.dataset.view=view", "layout.dataset.view=view"),
        ("вкладка: прежняя спрятана сразу", Т, "view==='chats'&&part.sheet!==pane", "view==='chats'"),
        ("вкладка: слой прежней остался", Т, "   if(melt)melt.onfinish=()=>setTimeout(()=>tidy(melt),300)\n", ""),
        ("вкладка: убрана на полдороге", Т, "tidy(melt),300)", "tidy(melt),0)"),
        ("вкладка: нажали другую, а тают обе", Т, "   part.end()\n   for(const a of moving)", "   for(const a of moving)"),
        ("вкладка: чужой журнал — застряла", Т, "return part.end()", "return"),
        ("вкладка: докрутка прежнего мешает", Т, "part.sheet?.contains(e.target)||", ""),
        ("вкладка: свой же сдвиг мешает", Т, "||e.target.scrollTop===restTop", ""),
        ("вкладка: новую листают, а прежняя тает", Т, "e.type==='scroll'&&(part.sheet?.contains(e.target)||e.target.scrollTop===restTop)", "e.type==='scroll'"),
        ("вкладка: в две колонки тоже тает", Х, "     if(old.offsetWidth<layout.clientWidth-2)return\n", ""),
        ("вкладка: прежний список отскочил наверх", Х, "      if(y)list.scrollTop=y\n", ""),
        ("вкладка: слой под новой", Х, "      old.after(sheet)\n", "      old.before(sheet)\n"),
        ("вкладка: лишний слой остался", Х, "     else sheet.remove()\n", ""),
        ("вкладка: метка осталась", Х, "sheet.classList.remove('parting')", "0"),
        ("вкладка: поле не отпущено", Х, "     if(old.contains(focusedNode()))focusedNode().blur()\n", ""),
        ("вкладка: отпущено чужое поле", Х, "if(old.contains(focusedNode()))focusedNode()", "if(focusedNode())focusedNode()"),
        ("вкладка: о конце не сказано", Х, "     sheet=null\n     settle()\n", "     sheet=null\n"),
        ("вкладка: тающая берёт нажатия", В, "z-index:2;pointer-events:none}", "z-index:2}"),
        ("вкладка: полоса под чатом заперта", В, "#amt#amt .layout>.parting{", "#amt .layout.inside>.hubDock{pointer-events:none}\n#amt#amt .layout>.parting{"),
        ("вкладка: нажатие под чатом не считается", "нажатие", "'.inbox,.hubDock'", "'.inbox'"),
        ("вкладка: нажат уходящий чат", "нажатие", "leaving&&!(node?.closest('.inbox,.hubDock')&&passage.land())", "leaving&&!passage.land()"),
        ("вкладка: чат не дошёл, а нажатие прошло", "нажатие", "&&passage.land())", ")"),
        ("вкладка: нажат список под чатом, который приезжает", "нажатие", "||passage.bars(node)", ""),
        ("окно: двойник ловит нажатия", Х, "ghost.classList.add('seenOff');ghost.inert=true;", "ghost.classList.add('seenOff');"),
        ("окно: у двойника прежние кнопки", Х, " for(const el of ghost.querySelectorAll('[data-action]'))el.removeAttribute('data-action')\n", ""),
        ("окно: ролик в уходящем играет", Х, " for(const el of ghost.querySelectorAll('audio,video'))el.pause()\n", ""),
        ("окно: двойник остался", Х, ".finished.then(gone,gone)", ""),
        ("окно: затемнение уходит разом", Х, " if(ghost!==body)start(ghost.animate([{opacity:veil},{opacity:0}],{...how,easing:'ease-in-out',pseudoElement:'::before'}))\n", ""),
        ("окно: слой гаснет вместе со стеклом", Х, "easing:'ease-in-out',pseudoElement:'::before'}", "easing:'ease-in-out'}"),
        ("окно: мигнуло полным", Х, "const pose=poseOf(body),veil", "const pose={opacity:'1',transform:'none'},veil"),
        ("окно: затемнение мигнуло полным", Х, "bare?0:getComputedStyle(layer,'::before').opacity", "bare?0:1"),
        ("окно: два затемнения разом", Х, "veil=bare?0:", "veil="),
        ("окно: съехало вслед за клавиатурой", Х, " if(seat)Object.assign(body.style,seat);else", " if(!seat)"),
        ("окно: список отскочил наверх", Х, " for(const [el,y] of rolled)el.scrollTop=y\n", ""),
        ("окно: смахнули, а оно вернулось", Х, " if(fall>8)seeOff", " if(fall>800)seeOff"),
        ("окно: смахнутое замирает", Х, "'translateY('+(fall+50)+'px)',veil,a=>a)", "'translateY('+(fall+50)+'px)',veil)"),
        ("окно: едва вошло — считается смахнутым", Х, " if(fall>8)seeOff", " if(fall>1)seeOff"),
        ("окно: двойник зовётся окном", Х, "ghost.classList.replace('overlay','sheetOut');", ""),
        ("окно: лист папок остался", Х, "if(layer.hidden||!body||isCalm()){if(own)layer.remove();return}", "if(layer.hidden||!body||isCalm())return"),
        ("окно: движется, хотя просили меньше", Х, "if(layer.hidden||!body||isCalm())", "if(layer.hidden||!body)"),
        ("окно: закрытое тает ещё раз", Х, "if(layer.hidden||!body||isCalm())", "if(!body||isCalm())"),
        ("окно: страница папки дёргается", Х, "else ghost.style.setProperty('--team-bottom',low)", "else 0"),
        ("окно: стёкла тают под общей прозрачностью", Х, "apart?[...twin.children]:[]", "[]"),
        ("окно: стёкла едут, не тая", Х, " for(const el of panes)start(el.animate([{opacity:pose.opacity},{opacity:0}],how))\n", ""),
        ("окно: двойник меню входит заново", Х, " twin.style.animation='none';el.after(twin)\n", " el.after(twin)\n"),
        ("окно: спрятанное меню тает", Х, " if(el.hidden||isCalm())return\n const twin", " if(isCalm())return\n const twin"),
        ("окно: меню тает, хотя просили меньше", Х, " if(el.hidden||isCalm())return\n const twin", " if(el.hidden)return\n const twin"),
        ("окно: следующее — через темноту", "окно", "{bare:true}", "{}"),
        ("окно: затемнение второй раз", "окно", "if(pane&&!shown)", "if(pane)"),
        ("окно: прежнее пропало разом", "окно", "   if(shown)clearOut(layer,POPPED,{bare:true})\n", ""),
        ("окно: встаёт разом", "окно", "   if(pane)motion(pane,[{opacity:0,transform:POPPED},{opacity:1,transform:'none'}],230,{easing:'ease-out'})\n", ""),
        ("окно: пропадает разом", "закрыть", "   if($('.overlay>.panel'))clearOut(layer)\n", ""),
        ("окно: смахнутое ждёт конца движения", "палец", "{closePanel();if(!d.panel.closest('.overlay'))return}", "{}"),
        ("окно: чуть потянули — закрылось", "палец", "d.mode==='dismiss'&&d.delta>=72)", "d.mode==='dismiss')"),
        ("окно: раздел занят — окно зависло", "палец", "if(!d.panel.closest('.overlay'))return}", "return}"),
        ("окно: «Ещё» у человека пропадает", "ещё", "   clearOut(menu,'scale(.88)')\n", ""),
        ("окно: «Ещё» у группы пропадает", "ещё_группы", "   twinOut(menu,'scale(.88)')\n", ""),
        ("окно: затемнение под общей прозрачностью", В, ".profileShade,.fd-sheet)::before{background:var(--glass-veil)}", ".profileShade,.fd-sheet){background:var(--glass-veil)}"),
        ("окно: вход из пакета поверх нашего", В, "#amt .overlay>.panel{animation:none}\n", ""),
        ("окно: уходящее берёт нажатия", В, "#amt .seenOff{pointer-events:none}\n", ""),
        ("окно: вопрос об удалении — под общей прозрачностью", "вход_окна", "{pseudoElement:'::before',easing:'ease-in-out'}", "{}"),
        ("окно: клавиатура уезжает раньше меню", "фокус_меню", "afterSeen(()=>setTimeout(seize,80))", "seize()"),
        ("окно: клавиатура и меню трогаются разом", "фокус_меню", "setTimeout(seize,80)", "seize()"),
        ("окно: меню ещё не показали, а время идёт", С, "const afterSeen=fn=>requestAnimationFrame(first=>requestAnimationFrame(now=>now-first>40?requestAnimationFrame(fn):fn()))", "const afterSeen=fn=>fn()"),
        ("окно: меню закрыли, а чат заперт", "фокус_меню", "if(destroyed||modal!=='options'||menuId!==mid)return", ""),
        ("окно: меню ждёт и без клавиатуры", "фокус_меню", "if(focusedNode()?.matches?.('input,textarea'))", "if(true)"),
        ("окно: меню жмётся над клавиатурой", В, ".tmBox.kbOver #amt .overlay.anchored{--team-bottom:var(--safe-bottom,0px)}\n", ""),
    ]


def прогон(тексты, порчен=""):
    провалы = []
    def eq(имя, вышло, надо):
        вышло, надо = json.loads(json.dumps([вышло, надо], ensure_ascii=False))
        if not порчен:
            ВСЕГО[0] += 1
            print(("  ok   " if вышло == надо else "  FAIL ") + имя + ("" if вышло == надо else f"\n         вышло {json.dumps(вышло, ensure_ascii=False)}\n         надо  {json.dumps(надо, ensure_ascii=False)}"))
        if вышло != надо:
            провалы.append(имя)
    o, ошибка = исполнить(тексты)
    if ошибка:
        return провалы, "прогон упал: " + ошибка
    сбои = {k: v["сбой"][:200] for k, v in o.items() if isinstance(v, dict) and "сбой" in v}
    for глава, f in (("А. договор с приложением", lambda eq, o: договор(eq, тексты, o)), ("Б. ход листа", ход), ("В. карточки и плеер", карточки), ("Г. лента, поле, пузыри", лента), ("Д. запись", запись), ("Е. чат над списком", lambda eq, o: переходы(eq, тексты, o)), ("Ж. вкладки", lambda eq, o: вкладки(eq, тексты, o)),
                      ("З. окна и меню", lambda eq, o: окна(eq, тексты, o))):
        if not порчен:
            print(f"── {глава} " + "─" * (60 - len(глава)))
        try:
            f(eq, o)
        except (KeyError, TypeError, IndexError, AttributeError) as e:
            return провалы, f"прогон упал: {type(e).__name__} {e} {сбои}"
    eq("З17 ничего не сломалось по дороге", (o["__беды"], сбои), ([], {}))
    return провалы, ""


def main():
    тексты = {**{k: читать(п) for k, п in {**ФАЙЛЫ, **ПРИЛОЖЕНИЕ}.items()}, **из_пакета()}
    провалы, упал = прогон(тексты)
    if провалы or упал:
        print(f"\nПРОВАЛЫ ({len(провалы)}): {провалы} {упал}")
        return 1
    if "--без-порч" in sys.argv:
        print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов (порчи не прогонялись)")
        return 0
    слово = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--порча=")), "")
    ПОРЧИ = [п for п in порчи() if слово in п[0]]
    for имя, где, было, _ in ПОРЧИ:
        assert тексты[где].count(было) == 1, (имя, тексты[где].count(было))
    print("── И. порчи ─────────────────────────────────────────────────────")
    with ThreadPoolExecutor(6) as ex:
        вышло = list(ex.map(lambda п: прогон({**тексты, п[1]: тексты[п[1]].replace(п[2], п[3])}, п[1]), ПОРЧИ))
    мимо = []
    for (имя, *_), (пр, упал) in zip(ПОРЧИ, вышло):
        поймана = bool(пр) and not упал
        print(("  ok  " if поймана else "  FAIL") + f" {имя}: " + (упал[:300] if упал else f"«{пр[0]}»" + (f" и ещё {len(пр) - 1}" if len(пр) > 1 else "") if пр else "не поймана"))
        if not поймана:
            мимо.append(имя)
    print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов, порч {len(ПОРЧИ)}, все пойманы" if not мимо else f"\nНЕ ПОЙМАНЫ ({len(мимо)} из {len(ПОРЧИ)}): {мимо}")
    return 1 if мимо else 0


if __name__ == "__main__":
    sys.exit(main())
