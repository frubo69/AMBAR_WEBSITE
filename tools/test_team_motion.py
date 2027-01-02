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
  И. Проезд по переписке (letters.js и Trip.swift): стрелка вниз, закрепы, отправка издалека — дорога, а не прыжок.
  К. Список под прозрачной шапкой (reel.js, fold.js): поиск складывается, плеер едет в списке, шапка — цвета закреплённых.
  Л. Карточка человека раскрывается из плашки в шапке чата, складывается обратно и слушается пальца (unfold.js).
  М. Кнопка записи (kind.js): микрофон перетекает в камеру, под пальцем кнопка набухает.
  Н. Сообщение меняет размер: расшифровка, кружок и его малый двойник (react.js, voice.js, round.js).
  О. Вопрос посреди экрана и меню сообщения: пришли, слушаются пальца, ушли (ask.js, menu.js).
  П. Фото во весь экран (viewer.js): вылетает из пузыря и возвращается в него, чат под ним отходит вглубь.
  Р. Собеседник пишет: строка списка и её счётчик (rows.js), новое сообщение в ленте.
  С. Ответ свайпом: тянут за всю строку, от края до края экрана (gestures.js пакета с нашими заменами).
  Т. Чуткость: порчи. Поймана — только провалом пункта, а не тем, что прогон упал.

Как это выглядит, смотрели по кадрам съёмки в симуляторе айфона; здесь — чтобы не разошлось потом.

    python3 tools/test_team_motion.py [--без-порч] [--порча=<слово>]
"""
import json, math, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ФАЙЛЫ = {"ход": "team_ui/glide.js", "переход": "team_ui/passage.js", "связка": "team_ui/adapter.js", "буквы": "team_ui/letters.js", "низ": "team_ui/foot.js", "знак": "team_ui/kind.js", "перо": "team_ui/pen.js",
         "плеер": "team_ui/deck.js", "складка": "team_ui/fold.js", "список": "team_ui/reel.js", "карточка": "team_ui/unfold.js", "меню": "team_ui/menu.js", "вопрос": "team_ui/ask.js",
         "просмотр": "team_ui/viewer.js", "строки": "team_ui/rows.js", "кружок": "team_ui/round.js", "речь": "team_ui/voice.js", "реакции": "team_ui/react.js", "вид": "team_ui/host.css", "сборщик": "tools/build_team_ui.py"}
ПРИЛОЖЕНИЕ = {"лист": "ios/STAR/Page/Passage.swift", "подъём": "ios/STAR/Page/KeyboardLift.swift", "экран": "ios/STAR/Page/PageScreen.swift",
              "мост": "ios/STAR/Page/Bridge.swift", "проезд": "ios/STAR/Page/Trip.swift", "запись": "ios/STAR/Record/Recorder.swift", "почта": "ios/STAR/Record/Mail.swift"}
ВСЕГО = [0]

JS = r"""
const vm = require('vm'), {коды: D, числа: Ч, нажатие: НАЖАТИЕ} = ВХОД, out = {}, БЕДЫ = [];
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
function мир({спокойно = false, есть = true, скрыта = false, полёт = false} = {}){
  let сейчас = 1000, номер = 0, вКадре = false; const кадры = new Map(), таймеры = new Map(), ходы = [], глаза = [], размеры = [], катнулись = new Set();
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
    play(){ if(this.playState === 'finished') this.было = 0; this.с = сейчас; this.playState = 'running'; this.изКадра = вКадре; }
    reverse(){ this.было = this.currentTime; this.playbackRate *= -1; this.с = сейчас; this.playState = 'running'; }
    cancel(){ if(this.playState === 'idle') return; const шёл = this.playState !== 'finished'; this.playState = 'idle'; if(шёл) this.нет(Error('снята')); }
    тик(){ if(this.playState !== 'running') return; const t = this.currentTime; if(this.playbackRate > 0 ? t < this.конец : t > 0) return; this.было = t; this.playState = 'finished'; this.да(this); this.onfinish?.({target: this}); }
    get effect(){ return {getComputedTiming: () => { const d = this.o.delay || 0, t = this.currentTime, x = Math.max(0, Math.min(1, (t - d) / (this.o.duration || 1))), держит = сторона => ['both', сторона].includes(this.o.fill);
      return {progress: this.playState === 'idle' || t < d && !держит('backwards') || t >= this.конец && !держит('forwards') ? null : кривая(this.o.easing)(this.o.direction === 'reverse' ? 1 - x : x)}; },
      setKeyframes: f => { this.frames = f; }}; }
  }
  class Узел {
    constructor(tag, cls = '', {w, h, x = 0, y = 0, css = {}, текст = ''} = {}){ this.children = []; this.parentElement = null; Object.assign(this, {tag, w, h, x, y, css, слуш: {}, _текст: текст, attrs: new Map(), value: ''}); this.style = стиль(this); if(cls) this.attrs.set('class', cls);
      const я = this; this.dataset = new Proxy({}, {get: (_, k) => я.attrs.get('data-' + k), set: (_, k, v) => { я.setAttribute('data-' + k, v); return true; }, has: (_, k) => я.attrs.has('data-' + k), deleteProperty: (_, k) => { я.removeAttribute('data-' + k); return true; }});
      this.classList = {contains: c => я.className.split(/\s+/).includes(c), add: (...c) => { я.className = [...new Set([...я.className.split(/\s+/), ...c])].filter(Boolean).join(' '); }, remove: (...c) => { я.className = я.className.split(/\s+/).filter(x => x && !c.includes(x)).join(' '); },
        toggle: (c, on = !я.classList.contains(c)) => { я.classList[on ? 'add' : 'remove'](c); return on; }, replace: (a, b) => { const был = я.classList.contains(a); if(был) я.className = я.className.split(/\s+/).map(x => x === a ? b : x).join(' '); return был; }}; }
    get tagName(){ return this.tag.toUpperCase(); } get id(){ return this.attrs.get('id') || ''; } set id(v){ this.setAttribute('id', v); }
    get className(){ return this.attrs.get('class') || ''; } set className(v){ this.setAttribute('class', v); }
    get hidden(){ return this.attrs.has('hidden'); } set hidden(v){ if(v) this.setAttribute('hidden', ''); else this.removeAttribute('hidden'); } get inert(){ return this.attrs.has('inert'); } set inert(v){ if(v) this.setAttribute('inert', ''); else this.removeAttribute('inert'); }
    getAttribute(k){ return this.attrs.has(k) ? this.attrs.get(k) : null; } hasAttribute(k){ return this.attrs.has(k); } setAttribute(k, v){ if(this.attrs.get(k) === String(v)) return; this.attrs.set(k, String(v)); весть(this, k); } removeAttribute(k){ if(this.attrs.delete(k)) весть(this, k); } toggleAttribute(k, да = !this.attrs.has(k)){ да ? this.setAttribute(k, '') : this.removeAttribute(k); return да; }
    get childNodes(){ return this.children; } get firstElementChild(){ return this.children[0] || null; } get firstChild(){ return this.children[0] || null; } get lastElementChild(){ return this.children.at(-1) || null; } get lastChild(){ return this.children.at(-1) || null; }
    get nextElementSibling(){ const a = this.parentElement?.children || []; return a[a.indexOf(this) + 1] || null; } get previousElementSibling(){ const a = this.parentElement?.children || []; return a[a.indexOf(this) - 1] || null; }
    get isConnected(){ let e = this; while(e.parentElement) e = e.parentElement; return e === body; } get textContent(){ return this._текст + this.children.map(x => x.textContent).join(''); } set textContent(v){ this.replaceChildren(); this._текст = String(v); }
    get innerHTML(){ return this.children.map(x => x.tag + '.' + x.className + '<' + x._текст + x.innerHTML + '>').join(''); } set innerHTML(v){ const из = разметка(String(v)); this.replaceChildren(...из.children); this._текст = из._текст; }
    // Место: своё или по потоку — под теми строками, что выше и видны. Лента сама не длиннее своего содержимого, и о прокрутке говорит со следующим кадром.
    get y(){ const p = this.parentElement; return p?.поток ? p.поток(this) : this._y; } set y(v){ this._y = v; } get scrollHeight(){ return this.длина?.() ?? this.offsetHeight; } get clientHeight(){ return this.offsetHeight; } get offsetParent(){ return this.виден ? this.parentElement : null; }
    get scrollTop(){ return this._верх || 0; } set scrollTop(v){ if(this.катится){ v = Math.max(0, Math.min(this.scrollHeight - this.clientHeight, v)); if(v === this.scrollTop) return; катнулись.add(this); } this._верх = v; } scrollTo(o){ LOG.push(['прокрутить', o.top, o.behavior]); this.scrollTop = o.top; }
    вынуть(){ const p = this.parentElement; if(p){ p.children.splice(p.children.indexOf(this), 1); for(const e of [this, ...this.потомки()]) if(e.scrollTop) e.scrollTop = 0; } this.parentElement = null; } remove(){ this.вынуть(); }
    вставить(i, ...дети){ for(const e of дети.flat()){ e.вынуть(); e.parentElement = this; this.children.splice(i++, 0, e); } } append(...a){ for(const e of a.flat()) this.вставить(this.children.length, e); } prepend(...a){ this.вставить(0, ...a); }
    before(...a){ for(const e of a){ e.вынуть(); this.parentElement.вставить(this.parentElement.children.indexOf(this), e); } } after(...a){ for(const e of a.reverse()){ e.вынуть(); this.parentElement.вставить(this.parentElement.children.indexOf(this) + 1, e); } }
    replaceChildren(...a){ for(const e of [...this.children]) e.вынуть(); this.append(...a); } replaceWith(...a){ this.before(...a); this.вынуть(); } insertBefore(e, где){ if(где) где.before(e); else this.append(e); return e; }
    cloneNode(глубоко){ const e = new Узел(this.tag, '', {w: this.w, h: this.h, x: this.x, y: this.y, css: this.css, текст: this._текст}); for(const [k, v] of this.attrs) e.attrs.set(k, v); e.style.cssText = this.style.cssText; if(глубоко) e.append(...this.children.map(x => x.cloneNode(true))); return e; }
    потомки(){ return this.children.flatMap(x => [x, ...x.потомки()]); } contains(e){ for(; e; e = e.parentElement) if(e === this) return true; return false; }
    matches(s){ return подходит(this, s, this); } closest(s){ for(let e = this; e; e = e.parentElement) if(подходит(e, s, this)) return e; return null; } querySelectorAll(s){ return this.потомки().filter(x => подходит(x, s, this)); } querySelector(s){ return this.querySelectorAll(s)[0] || null; }
    get виден(){ for(let e = this; e; e = e.parentElement) if(e.hidden || e.classList.contains('folded') || (e.style.display || e.css.display) === 'none') return false; return true; }
    get ширина(){ return this.w ?? this.parentElement?.ширина ?? 0; } get offsetWidth(){ return this.виден ? this.ширина : 0; } get clientWidth(){ return this.offsetWidth; } get offsetHeight(){ return this.виден ? this.h ?? this.parentElement?.offsetHeight ?? 0 : 0; } get offsetLeft(){ return this.x; } get offsetTop(){ return this.y; }
    getBoundingClientRect(){ if(!this.виден) return {left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0}; let left = 0, top = 0; for(let e = this; e; e = e.parentElement){ const [dx, dy] = String(e.style.translate || '').split(' ').map(x => parseFloat(x) || 0); left += e.x + dx; const y = e.y + (dy || 0) - (e.parentElement?.катится ? e.parentElement.scrollTop : 0); top += e.липнет === undefined ? y : Math.max(y, e.липнет); } const width = this.offsetWidth, height = this.offsetHeight; return {left, top, width, height, right: left + width, bottom: top + height}; }
    addEventListener(t, f, o = {}){ if(o.signal?.aborted) return; (this.слуш[t] = this.слуш[t] || []).push([f, o]); o.signal?.addEventListener('abort', () => this.removeEventListener(t, f)); } removeEventListener(t, f){ this.слуш[t] = (this.слуш[t] || []).filter(x => x[0] !== f); } getRootNode(){ return корень; } getAnimations(){ return ходы.filter(a => a.el === this && !['idle', 'finished'].includes(a.playState)); } animate(frames, o){ return new Ход(this, frames, o); }
    послать(t, o = {}){ const e = {type: t, target: this, isPrimary: true, button: 0, pointerId: 1, clientX: 0, clientY: 0, preventDefault(){ this.отменено = true; }, stopPropagation(){ this.стоп = true; }, ...o};
      for(let x = this; x && !e.стоп; x = x.parentElement) for(const з of [...x.слуш[t] || []]){ if(з[1].once) x.слуш[t].splice(x.слуш[t].indexOf(з), 1); з[0](e); } return e; }
    // Палец лёг на кнопку — она его и держит; карточка забирает его себе, и об этом сообщает кнопка.
    setPointerCapture(id){ const был = this.потомки().find(x => x.держит === id); this.держит = id; if(был){ был.держит = null; queueMicrotask(() => был.послать('lostpointercapture', {pointerId: id})); } }
    pause(){ LOG.push(['стоит', this.tag]); } click(){ LOG.push(['нажато', this.className]); this.послать('click'); } focus(){ корень.activeElement = this; } blur(){ if(корень.activeElement !== this) return; корень.activeElement = null; LOG.push(['поле отпущено']); }
  }
  const разметка = html => { const верх = new Узел('div'), стопка = [верх]; for(const м of html.matchAll(/<\/([\w-]+)>|<([\w-]+)((?:\s+[^\s=>\/]+(?:="[^"]*")?)*)\s*(\/?)>|([^<]+)/g)){ const где = стопка.at(-1);
      if(м[1]){ while(стопка.length > 1 && стопка.pop().tag !== м[1]); } else if(м[5]) где._текст += м[5];
      else{ const e = new Узел(м[2]); for(const [, имя, что = ''] of м[3].matchAll(/([^\s=]+)(?:="([^"]*)")?/g)) if(имя === 'style') e.style.cssText = что; else e.setAttribute(имя, что); где.append(e); if(!м[4] && !/^(?:input|img|br|hr)$/.test(м[2])) стопка.push(e); } } return верх; };
  const LOG = [], окно = new Узел('window'), body = new Узел('body', '', {w: 400, h: 900}), корень = {activeElement: null, elementsFromPoint: () => корень.подПальцем || []};
  const document = {body, get hidden(){ return скрыта; }, createElement: t => new Узел(t), createRange: () => ({selectNodeContents(el){ this.на = el; }, getBoundingClientRect(){ return this.на.getBoundingClientRect(); }})};
  const ctx = {document, window: окно, console, MutationObserver, ResizeObserver, AbortController, queueMicrotask, performance: {now: () => сейчас}, matchMedia: () => ({matches: спокойно}), CSS: {supports: () => есть},
    DOMMatrixReadOnly: class { constructor(s){ this.m42 = +(/translateY\((-?[\d.]+)px\)/.exec(s) || [0, 0])[1]; } },
    getComputedStyle: (el, часть) => часть ? {opacity: el.css.затемнение ?? '1'} : new Proxy({}, {get: (_, k) => k === 'getPropertyValue' ? n => el.style.getPropertyValue(n) || el.css[n] || '' : el.style[k] || (el.css[k] ?? (k === 'zIndex' ? 'auto' : k === 'opacity' ? '1' : ''))}),
    requestAnimationFrame: f => { кадры.set(++номер, f); return номер; }, cancelAnimationFrame: id => { кадры.delete(id); }, setTimeout: (f, ms = 0) => { таймеры.set(++номер, [f, сейчас + ms]); return номер; }, clearTimeout: id => { таймеры.delete(id); },
    settleProfile: el => LOG.push(['полёт доведён', el.className]), holdProfile: () => null, editFades: new WeakMap(), teamPageMotion: () => null, DOMRect: class { constructor(x, y, width, height){ Object.assign(this, {x, y, left: x, top: y, width, height, right: x + width, bottom: y + height}); } }, File: class { constructor(из, name, {type}){ Object.assign(this, {из, name, type}); } }};
  ctx.SHADOW = корень; ctx.globalThis = ctx; vm.createContext(ctx);
  vm.runInContext([D.связка, D.ход, полёт ? D.карточка + '\n;Object.assign(globalThis,{UNFOLD,ticks,teamProfileMotion,profileFlights})' : '', D.плеер, D.складка, D.список, D.знак].join('\n') + `\n;globalThis.Г={GLIDE,glideRoad,glideSpot,makeGlide,playerOf,slotOf,sheetOf,makeSheet,coverWith,uncover,putAway,sheetMotion,partTabs,clearOut,twinOut,whenSeen,squeeze,flowTones,stopTones,slideOf,riseOf,recorderOf,penCurtain,
    DECK,deckPages,FOLD,makeFold,REEL,REELS,makeReel,reelUp,reelRest,REC_SIGN,recLines,turnSign,armKey,makeRise,openPart,
    get COVER(){return COVER},get SLIDE(){return SLIDE},set SLIDE(v){SLIDE=v},get номер(){return glides}}`, ctx);
  const пора = () => { for(const [id, [f, когда]] of [...таймеры]) if(таймеры.has(id) && когда <= сейчас + .001){ таймеры.delete(id); f(); } };
  const кадр = async (ms = 1000 / 60) => { сейчас += ms; пора(); for(const a of [...ходы]) a.тик(); await миг(); for(const el of [...катнулись]){ катнулись.delete(el); el.послать('scroll'); } вКадре = true; for(const id of [...кадры.keys()]){ const f = кадры.get(id); кадры.delete(id); f?.(сейчас); } вКадре = false; await миг(); пора(); await миг(); };
  return {ctx, Г: ctx.Г, Узел, body, окно, document, корень, LOG, ходы, кадр, ждать: async ms => { for(let до = сейчас + ms; сейчас < до - .001;) await кадр(Math.min(1000 / 60, до - сейчас)); }, время: () => сейчас, глаза,
    переверстать: async () => { for(const r of размеры) if(r.на.length) r.f(); await миг(); }, сейчасИдут: el => ходы.filter(a => a.el === el && a.playState === 'running')};
}
// Подпись слоя, как её читает приложение: делители — из Passage.swift, числа — с одинарной точностью, как хранит их браузер.
const клетки = t => { const n = (String(t || '').replace('translateX(-50%) ', '').match(/-?[\d.]+(?:e-?\d+)?/g) || []).slice(1).map(Number); return n.length === 16 ? n.map(Math.fround) : null; };
const подпись = el => { const n = клетки(el.style.transform); if(!n) return null; const код = Math.round(n[8] * Ч.метка);
  return {лист: код < Ч.граница, как: Math.floor(код / 10) % 10, номер: код % 10, откуда: круг(n[14] * Ч.откуда), куда: круг(n[9] * Ч.куда), скорость: круг((n[10] - 1) * Ч.скорость), плоская: [0, 5, 15].every(i => n[i] === 1) && [1, 2, 3, 4, 6, 7, 11, 12, 13].every(i => n[i] === 0)}; };
const ХОД = {hand: 'рука', press: 'нажали', loose: 'отпустил', rest: 'стоит'}, ездит = (...как) => как.map(x => x && [x.лист ? 'лист' : 'под ним', ХОД[Ч.ход[x.как]], x.откуда, x.куда]);
const место = (...слои) => слои.map(x => x.style.translate ? круг(parseFloat(x.style.translate)) : x.style.translate);
const ЧАСТИ = [], часть = (имя, f) => ЧАСТИ.push([имя, f]);
// Что в мире движется сейчас; что началось с прошлого раза, как спросили; кто это.
const живые = м => м.ходы.filter(a => !['idle', 'finished'].includes(a.playState)), новые = м => { const от = м.видел || 0; м.видел = м.ходы.length; return м.ходы.slice(от); }, чей = a => (a.el.className.split(' ')[0] || a.el.tag) + (a.o.pseudoElement || '');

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
// Список под прозрачной шапкой (reel.js): место под ряд кнопок, поиск, вкладки, строки. Вкладки доезжают до ряда кнопок и там стоят.
function рулон(у, w, строки, {вкладки = ['все']} = {}){
  const бар = у('div', 'reelBar', {h: вкладки.length ? 50 : 0, w}, ...(вкладки.length ? [у('div', 'reelKinds', {h: 40, w: w - 32, x: 16}, у('div', 'tabItems', {}, ...вкладки.map(имя => у('button', '', {w: 90}, у('span', '', {w: 30, текст: имя})))))] : []), у('i', 'deckSeat', {h: 0}));
  const r = у('div', 'scroll reel', {h: 900, w}, у('i', 'reelTop', {h: 64}), у('div', 'foldSeat', {h: 54}, у('div', '', {}, у('label', 'find', {h: 44, w: w - 32, x: 16}, у('svg', '', {w: 18, x: 12}), у('input', '', {w: 200, x: 40})))), бар, строки);
  бар.липнет = 64; return поток(r); }
// Дети стоят друг под другом, и всё вместе катится.
const поток = (лента, сверху = () => 0, снизу = () => 0) => Object.assign(лента, {катится: true, поток: el => { let y = сверху(); for(const x of лента.children){ if(x === el) break; y += x.offsetHeight; } return y; }, длина: () => Math.max(лента.offsetHeight, лента.поток(null) + снизу())});
function раздел(м, {чат = false, тема = '', плеер = false, w = 400, список = w, приложение = true, вкладка = 'contacts', закреп = true, рулить = {}} = {}){
  const {Узел, body, Г} = м, у = (tag, cls, o, ...дети) => { const e = new Узел(tag, cls, o); e.append(...дети); return e; }, amt = у('div', '', {w, h: 900}); amt.id = 'amt';
  const бар = у('div', 'playBar', {w: w - 32, h: 40, css: {zIndex: '5'}}, у('div', 'pbRow', {}, у('button', 'pbToggle'), у('div', 'pbTrack', {}, у('div', 'pbLine')))); бар.hidden = !плеер;
  const layout = у('div', 'layout' + (чат ? ' inside' : ''), {w}); layout.dataset.view = чат ? 'chats' : вкладка;
  const шапкаСписка = у('div', 'ibhead', {h: 64}, у('h1'), у('button', 'ic exitTeam', {w: 44}, у('svg')), у('button', 'newChat', {w: 44, x: 340}, у('svg'))), строка = у('button', 'chatRow', {h: 74}); строка.dataset.action = 'room';
  const inbox = у('section', 'inbox', {w: список}, шапкаСписка, рулон(у, список, у('div', 'rows', {h: 1400}, строка))), док = у('nav', 'hubDock', {w: 380}), контакты = у('section', 'hubPane', {w: список}, у('div', 'hubHead', {h: 64}), у('div', 'hubFind'), у('div', 'hubScroll'));
  const назад = у('button', 'ic glass back', {w: 44}, у('svg')), имя = у('button', 'identity glass', {w: 120, x: 140}, у('span')), фото = у('button', 'chatAvatar glass', {w: 44, x: 340}, у('span')), поле = у('textarea', 'entry');
  const main = у('main', 'room', {w: список < w ? w - список : w, css: {zIndex: '4'}}, у('header', '', {h: 64}, назад, имя, фото), у('div', 'feed', {h: 700}), у('div', 'pinBar', {h: 40}), у('footer', '', {h: 65}, поле)); main.dataset.wallpaper = 'default' + тема;
  const край = (...имена) => имена.map(n => { const e = у('div'); e.setAttribute('part', n); return e; }); main.shadowRoot = у('div', '', {}, ...край('mid', 'haze', 'up', 'down')); Object.assign(main.shadowRoot, {w, h: 900});
  layout.append(вкладка === 'chats' || чат ? inbox : контакты, док); if(чат) layout.append(main); amt.append(бар, layout); body.append(amt); if(!закреп) main.querySelector('.pinBar').hidden = true;
  const конец = new AbortController(), рул = inbox.isConnected ? Г.makeReel({pane: inbox, icon: () => '', signal: конец.signal, ...рулить}) : null;
  const LOG = м.LOG, slide = приложение ? {isOn: true, go: (n, k) => LOG.push(['поехали', k]), end: k => LOG.push(['кончили', k])} : null; Г.SLIDE = slide;
  const карточка = (cls = 'profileScreen', {кто = amt, ширина} = {}) => { const e = у('section', cls, {w: ширина, css: {zIndex: cls === 'groupProfile' ? '6' : '12'}}, у('button', 'profileBack', {w: 44}), у('div', 'profileScroll', {}, у('div', 'profileWrap', {}, у('div', 'строка'), у('input', 'имя'))), (() => { const t = у('div', 'вкладки'); t.setAttribute('role', 'tablist'); return t; })());
    (cls === 'groupProfile' ? layout : кто).append(e); let можно = true; const ход = Г.makeSheet(e, {may: () => можно, away(){ LOG.push(['убрал пакет']); e.убрал?.(); }}); return {e, ход, нельзя(){ можно = false; }, строка: e.querySelector('.строка'), тень: e.previousElementSibling}; };
  const палец = async (на, путь, конец = 'pointerup') => { на.держит = 1; const [x0, y0] = путь[0]; на.послать('pointerdown', {clientX: x0, clientY: y0}); for(const [x, y, ms = 20] of путь.slice(1)){ await м.ждать(ms); на.послать('pointermove', {clientX: x, clientY: y}); await миг(); } if(конец) на.послать(конец, {clientX: путь.at(-1)[0], clientY: путь.at(-1)[1]}); await миг(); };
  return {amt, бар, layout, inbox, рул, конец, док, контакты, main, поле, назад, имя, фото, строка, шапкаСписка, LOG, slide, карточка, палец, плееры: () => amt.querySelectorAll('.playBar'), у};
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
часть('плеер проступает', async () => { const м = мир(), р = раздел(м, {чат: true, плеер: true}), к = р.карточка(), вид = a => [a.el === р.бар, a.o.duration, a.frames.map(x => x.opacity)], своё = м.Г.sheetMotion(к.e, false); к.ход.fade(false); const o = {своё, чей: чейПлеер(р), проступает: вид(м.ходы.at(-1))}; await м.ждать(600); o.стоит = чейПлеер(р); к.ход.fade(true); o.гаснет = [вид(м.ходы.at(-1)), чейПлеер(р)[0][1]];
  const м2 = мир(), р2 = раздел(м2, {чат: true, плеер: true}), к2 = р2.карточка(); к2.ход.fade(false); await м2.ждать(200); const c = м2.ходы.at(-1), было = c.currentTime; к2.ход.fade(true); o.сПолпути = [м2.ходы.at(-1) === c, c.playbackRate, Math.abs(c.currentTime - было) < 1]; await м2.ждать(500); o.ждёт = чейПлеер(р2).length; к2.ход.drop(); o.убрано = чейПлеер(р2);
  const м3 = мир({спокойно: true}), р3 = раздел(м3, {чат: true, плеер: true}), к3 = р3.карточка(); к3.ход.fade(false); o.спокойно = [м3.ходы.length, р3.плееры().length]; out['плеер проступает'] = o; });
const МЕСТО = /--pb-slot/, сдвиг = a => a.frames.map(k => +/\*(-?[\d.]+)\)/.exec(k.transform)[1]), кто = a => (a.el.getAttribute('part') || a.el.className.split(' ')[0]) + (a.o.pseudoElement || '');
часть('место под плеер', async () => { const o = {}; for(const [имя, опции, карта] of [['чат', {чат: true, закреп: false}], ['закреп', {чат: true}], ['список', {вкладка: 'chats'}], ['карточка', {чат: true}, true], ['чат на карточке', {чат: true, закреп: false}, true], ['две колонки', {w: 1000, список: 340, чат: true, закреп: false}], ['две колонки, список', {w: 1000, список: 340, вкладка: 'chats'}]]){
    const м = мир(), р = раздел(м, опции), сигнал = {addEventListener: (_, f) => { сигнал.f = f; }}; if(карта){ const к = р.карточка(); if(имя === 'чат на карточке') м.Г.coverWith(к.e); } м.Г.slotOf(р.amt, р.бар, сигнал); р.бар.hidden = false; await миг(); const едут = м.ходы.filter(a => МЕСТО.test(a.frames[0].transform)), сам = м.ходы.filter(a => !едут.includes(a));
    o[имя] = {кто: едут.map(кто), путь: едут[0] && сдвиг(едут[0]), сам: сам.map(a => [кто(a), ...a.frames]), срок: [...new Set(м.ходы.map(a => a.o.duration + a.o.easing + a.o.fill))], ждёт: р.бар.dataset.wait === ''};
    await м.ждать(460); o[имя].приехал = [р.бар.dataset.wait ?? null, м.ходы.filter(a => a.playState !== 'idle').length]; р.бар.hidden = true; await миг(); const назад = м.ходы.filter(a => a.playState !== 'idle'), сдвиги = назад.filter(a => МЕСТО.test(a.frames[0].transform)); o[имя].уходит = [назад.length, сдвиги.length && сдвиг(сдвиги.at(-1)), р.бар.dataset.wait ?? null]; }
  const м = мир(), р = раздел(м, {чат: true}), сигнал = {addEventListener: (_, f) => { сигнал.f = f; }}; м.Г.slotOf(р.amt, р.бар, сигнал); р.бар.hidden = false; await миг(); await м.ждать(190); р.бар.hidden = true; await миг(); const пол = сдвиг(м.ходы.at(-1)), снято = м.ходы.filter(a => a.playState !== 'idle').length; o.сПолпути = [пол[0] > .5 && пол[0] < 1, пол[1], снято === м.ходы.length / 2];
  await м.ждать(500); const было = м.ходы.length; р.бар.hidden = false; р.бар.hidden = true; await миг(); o.моргнул = м.ходы.length - было; сигнал.f(); р.бар.hidden = false; await миг(); o.раздел_закрыт = м.ходы.length - было; const м2 = мир({спокойно: true}), р2 = раздел(м2, {чат: true}); м2.Г.slotOf(р2.amt, р2.бар, {addEventListener(){}}); р2.бар.hidden = false; await миг(); o.спокойно = [м2.ходы.length, р2.бар.dataset.wait ?? null]; out['место под плеер'] = o; });
часть('картинка под чатом', async () => { const м = мир(), р = раздел(м, {вкладка: 'contacts'}), к = р.карточка(), да = м.Г.coverWith(к.e), [пол, , тень] = [к.e.previousElementSibling, к.e, к.e.nextElementSibling], o = {да, вокруг: [пол.className, тень.className], высота: [пол, к.e, тень].map(x => x.style.zIndex), нажатия: тень.style.pointerEvents, хода: !!м.Г.sheetOf(к.e), ещё: [м.Г.coverWith(к.e), р.amt.querySelectorAll('.passFloor').length]};
  м.Г.putAway(к.e, () => р.LOG.push(['последнее'])); const движение = м.Г.sheetMotion(к.e, true); let конец = false; движение?.finished.then(() => { конец = true; }); await м.ждать(300); o.лежит = [к.e.isConnected, р.LOG.length, конец]; м.Г.uncover(); await миг(); o.убрана = [к.e.isConnected, словом(р.LOG), конец, р.amt.querySelectorAll('.passFloor,.passShade').length, м.Г.COVER]; for(const [имя, миру, опции] of [['спокойно', {спокойно: true}, {}], ['скрыта', {скрыта: true}, {}], ['колонки', {}, {w: 1000, список: 340}]]){ const м2 = мир(миру), р2 = раздел(м2, опции), к2 = р2.карточка('profileScreen', опции.w ? {ширина: 660} : {}); o[имя] = м2.Г.coverWith(к2.e); м2.Г.putAway(к2.e); o[имя] = [o[имя], к2.e.isConnected]; } out['картинка под чатом'] = o; });

// ── Г. лента, поле и пузыри ──
const число = s => String(s || '').replace(/var\(--[\w-]+,(-?[\d.]+)\)/g, '$1');
const подъём = el => { const n = клетки(число(el.style.transform)); if(!n) return null; const код = Math.round((n[10] - 1) * Ч.ноль), размер = Math.abs(код); return [Math.round(n[8] * 1000), (Math.floor(размер / Ч.шаг) - 1) / Ч.доли * (код < 0 ? -1 : 1), Ч.кривые[Math.floor(размер / 10) % Ч.кривые.length], размер % 10]; };
const доля = el => { const n = клетки(el.matches('.write') ? el.style.getPropertyValue('--fold') : el.style.transform); return n && [Math.round(n[8] * 1000), Ч.роли[Math.round(n[9])], круг(n[14] * Ч.путь), Math.round((n[10] - 1) * 1000)]; };
function чат(м, {тема = '', слово = 'rise'} = {}){ const {Узел, body, LOG} = м, у = (tag, cls, o, ...дети) => { const e = new Узел(tag, cls, o); e.append(...дети); return e; }; let слышит = () => {};
  const лента = у('div', 'feed', {h: 700}), источник = у('button', 'refSource', {css: {color: 'rgb(4, 5, 6)'}}, у('strong', '', {текст: 'Имя', css: {color: 'rgb(1, 2, 3)'}}), у('span', '', {текст: 'Привет'})), цитата = у('div', 'ref', {}, источник, у('button', 'refClose')), над = у('div', 'refSpace', {w: 280, h: 51, x: 14, y: 0}, цитата), текст = у('textarea', 'entry', {h: 22}), стекло = у('div', 'write', {w: 308, h: 46, x: 54, y: 4}, над, текст); цитата.hidden = true;
  const кнопка = у('button', 'mic', {w: 46, h: 46, x: 370, y: 4}), место = у('div', 'recordArea'), набор = у('div', 'compose', {w: 416, h: 46, x: 12, y: 862, css: {'--blue': ' #609cff'}}, у('button', 'plus', {w: 46, h: 46, x: 0, y: 4}), стекло, кнопка, у('button', 'send', {css: {backgroundColor: 'rgb(119, 74, 234)'}}), место), room = у('main', 'room', {w: 440, h: 956}, лента, набор); room.dataset.wallpaper = 'default' + тема; body.append(room);
  const app = {caps: [слово], send: (t, d) => LOG.push([t, d]), on: f => { слышит = f; }}; const строка = (y, {своя = false, h = 50, внутри = [], cls = '', пузырь = ''} = {}) => { const e = у('div', 'line' + (своя ? ' self' : '') + cls, {h, y}, у('div', 'miniav', {w: 30}), у('div', 'bub' + пузырь, {w: 200, h, x: своя ? 220 : 20}, у('time'), ...внутри)); лента.append(e); return e; };
  return {лента, цитата, над, текст, стекло, кнопка, место, набор, room, app, строка, у, скажи: (t, d) => слышит(t, d)}; }
часть('подъём ленты', async () => { const м = мир(), ч = чат(м), r = м.Г.riseOf(ч.app), {лента} = ч, o = {безСлова: м.Г.riseOf({caps: ['kb']}), рано: r.go(лента, 40, 0) ?? null}; r.meet(лента); await м.кадр(); o.просит = [м.LOG.length]; await м.кадр(); o.просит.push(...м.LOG); o.неНашли = r.go(лента, 40, 0) ?? null; ч.скажи('rise', {on: true});
  o.своё = [r.go(лента, 51, 0), подъём(лента)]; o.пути = []; for(const [путь, кривая] of [[0, 1], [-73.3, 2], [810.5, 3]]){ await м.ждать(50); r.go(лента, путь, кривая); o.пути.push(подъём(лента)); } o.номера = []; for(let i = 0; i < 7; i++){ await м.ждать(50); r.go(лента, 10, 0); o.номера.push(подъём(лента)[3]); }
  await м.ждать(50); r.go(лента, 30, 2, 51, [[ч.стекло, 0], [ч.цитата, 1]]); o.поле = [доля(ч.стекло), доля(ч.цитата), ч.цитата.style.transition]; r.go(лента, 20.5, 0, -51, [[ч.текст, 6, 9]]); o.разом = [подъём(лента), доля(ч.стекло), доля(ч.цитата), доля(ч.текст)]; await м.ждать(50); r.go(лента, 5, 3, 22, [[ч.стекло, 0]]); o.прежние = [доля(ч.стекло)?.slice(1, 3), доля(ч.цитата), ч.цитата.style.transition]; await м.ждать(950); o.снято = [лента.style.transform, ч.стекло.style.getPropertyValue('--fold')];
  ч.room.classList.add('kbStay'); o.окно = r.go(лента, 40, 0) ?? null; ч.room.classList.remove('kbStay'); ч.room.classList.add('themeEditing'); o.тема = r.go(лента, 40, 0) ?? null; ч.room.classList.remove('themeEditing'); r.forget(); o.забыли = r.go(лента, 40, 0) ?? null; const было = м.LOG.length; r.meet(лента); r.forget(); await м.ждать(60); o.ушли = м.LOG.length - было; out['подъём ленты'] = o; });
const буквы = (м, ч, {rise = true, спокойно = false} = {}) => { const LOG = м.LOG; return vm.runInContext("(function(root,host,reduced,bottom,motion,paint){const $=(s,el=root)=>el.querySelector(s),$$=(s,el=root)=>Array.from(el.querySelectorAll(s));let destroyed=false,oldFeed=1;" + D.буквы + "\n;return {foldField,trimGone,holdRow,seatCaret,letGo,liftFeed,aloft,get oldFeed(){return oldFeed},set stale(v){stale=v}}})", м.ctx)(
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
часть('цвет пузырей', async () => { const краски = a => a.frames.map(k => k.backgroundColor.replace(/([\d.]+)%/, (_, x) => Math.round(x) + '%').replace('color-mix(in srgb,', '').replace(/var\(--t|\)/g, '')), o = {}; const набор = м => { const ч = чат(м); ч.строка(-400); ч.строка(100); ч.строка(200, {cls: ' blink'}); ч.строка(300, {пузырь: ' orb', внутри: [ч.у('div', 'roundNote')]}); ч.строка(600, {своя: true}); return ч; };
  const м = мир(), ч = набор(м); м.Г.flowTones(ч.лента, 0, 300, 250); o.вверх = м.ходы.map(a => [a.el.parentElement.y, a.o.duration, a.o.fill, ...краски(a)]); м.Г.flowTones(ч.лента, -300, 0, 400); o.прежние = м.ходы.slice(0, 2).map(a => a.playState); o.вниз = м.ходы.slice(2).map(a => [a.el.parentElement.y, a.o.fill]); м.Г.stopTones(); o.стоп = м.ходы.every(a => a.playState === 'idle'); const было = м.ходы.length; м.Г.flowTones(ч.лента, -59, 0, 400); o.чуть = м.ходы.length - было; const м2 = мир({спокойно: true}), ч2 = набор(м2); м2.Г.flowTones(ч2.лента, 0, 300, 250); o.спокойно = м2.ходы.length; const м3 = мир({есть: false}), ч3 = набор(м3); м3.Г.flowTones(ч3.лента, 0, 300, 250); o.браузер_не_умеет = м3.ходы.length; out['цвет пузырей'] = o; });
часть('с первого кадра', async () => { const o = {}; for(const [имя, долгий] of [['быстро', 16], ['долго', 90]]){ const м = мир(), e = new м.Узел('div'), a = м.Г.whenSeen(e.animate([], 200)), b = м.Г.whenSeen(e.animate([], 200)), ряд = [a.playState]; await м.кадр(16); const c = м.Г.whenSeen(e.animate([], 200)); ряд.push(a.playState); await м.кадр(долгий); ряд.push(a.playState); await м.кадр(16); ряд.push(a.playState); o[имя] = {ряд, вместе: a.с === b.с, отдельно: c.с > a.с, время: a.currentTime <= 16.1, изКадра: a.изКадра ?? 'не ждало'}; }
  const м = мир(), e = new м.Узел('div'), a = м.Г.whenSeen(e.animate([], 200)); a.cancel(); await м.кадр(); await м.кадр(); o.снятая = a.playState; const м2 = мир({скрыта: true}), b = м2.Г.whenSeen(new м2.Узел('div').animate([], 200)); o.скрыта = b.playState; o.ничего = м.Г.whenSeen(null); out['с первого кадра'] = o; });
часть('под пальцем', async () => { const o = {}; for(const w of [300, 40]){ const м = мир(), e = new м.Узел('div', '', {w}); м.body.append(e); м.Г.squeeze(e); await м.ждать(80); const рано = м.ходы.length; await м.ждать(20); o[w] = [рано, м.ходы.length, м.ходы[0].frames[1].scale, м.ходы[0].o.delay + 90, м.ходы[0].o.duration]; }
  const м = мир(), e = new м.Узел('div', '', {w: 300}); м.body.append(e); const рано = м.Г.squeeze(e); await м.ждать(40); рано.drop(); await м.ждать(200); o.тронул = м.ходы.length; const ж = м.Г.squeeze(e); await м.ждать(200); e.css.scale = '.97'; ж.drop(); const a = м.ходы.at(-1); o.отпустил = [м.ходы[0].playState, a.frames.map(k => k.scale), a.o.duration, a.o.easing]; const ж2 = м.Г.squeeze(e); await м.ждать(200); o.меню = [ж2.take(), м.ходы.at(-1).playState]; out['под пальцем'] = o; });
часть('чей подъём клавиатуры', async () => { const o = {}; for(const [имя, слова] of [['нынешнее', ['kb', 'foot']], ['постарше', ['kb']]]){ const м = мир(), хозяин = new м.Узел('div'), r = м.Г.makeRise({hostEl: хозяин, shadow: new м.Узел('div'), box: new м.Узел('div'), on(){}, typing: () => false, app: {caps: слова, send: (...a) => м.LOG.push(a), on(){}}, shown: () => true}), высокий = хозяин.hasAttribute('data-high'); r.own(true); const ведёт = хозяин.hasAttribute('data-rise'); r.own(false); o[имя] = [высокий, м.LOG, ведёт, хозяин.hasAttribute('data-rise')]; } out['чей подъём клавиатуры'] = o; });
часть('приложение везёт ленту', async () => { const м = мир(), ч = чат(м), {app, лента} = ч, r = м.Г.riseOf(app), было = () => м.LOG.splice(0), o = {}; app.caps.push('trip'); o.не_нашли = r.ride(лента, 100); r.meet(лента); await м.ждать(40); ч.скажи('rise', {on: true}); было(); const взялось = [r.ride(лента, 100), r.ride(лента, 250)], сразу = было().length; await м.ждать(40); o.едет = [взялось, сразу, было()]; r.ride(лента, 300); r.ride(лента); o.встать = было(); await м.ждать(40); o.встать.push(было().length); r.grab(); o.палец = [было().length]; app.caps.push('grab'); r.grab(); o.палец.push(было()); app.caps.splice(app.caps.indexOf('trip'), 1); o.не_умеет = [r.ride(лента, 100), было().length]; out['приложение везёт ленту'] = o; });
часть('конец поля ждёт кадра', async () => { const м = мир(), ч = чат(м), ход = () => ({playState: 'running', pause(){ this.playState = 'paused'; }, play(){ this.playState = 'running'; }}), свой = ход(), чужой = ход(); м.ctx.CSSTransition = class { static [Symbol.hasInstance](a){ return a === свой; } }; const б = буквы(м, ч), спросили = []; ч.набор.getAnimations = o => { спросили.push(o?.subtree); return [свой, чужой]; }; б.holdRow(); const сразу = [свой.playState, чужой.playState]; await м.кадр(); await м.кадр(); await м.кадр(); out['конец поля ждёт кадра'] = [спросили, сразу, свой.playState]; });
часть('курсор за полем', () => { const м = мир(), ч = чат(м), б = буквы(м, ч), цвета = []; for(const el of [null, ч.текст, ч.текст]){ м.корень.activeElement = el; б.seatCaret(); цвета.push(ч.текст.style.caretColor || ''); } out['курсор за полем'] = цвета; });
часть('пока ведут в сторону', () => { const o = {}; for(const [имя, ход] of [['браузер', null], ['приложение', {isOn: true}]]){ let слышит = null, меню = false; const как = [], веди = vm.runInNewContext('(function(SLIDE,root,listen){let drag=null;' + D.держим + '\n;return d=>{drag=d}})')(ход, {querySelector: s => s === '.msgMenu' && меню || null}, (_, что, f, о) => { слышит = f; как.push(что, о.passive); });
  const стоит = (d, вМеню = false) => { let стоп = 0; веди(d); for(const cancelable of [true, false]) слышит({cancelable, target: {closest: s => s === '.msgMenu' && вМеню || null}, preventDefault(){ стоп++; }}); return стоп; };
  o[имя] = [как, слышит && [null, {}, {mode: 'ignore'}, {mode: 'reply'}, {mode: 'back'}].map(d => стоит(d))]; if(слышит){ меню = true; o.меню = [стоит(null), стоит(null, true)]; } } out['пока ведут в сторону'] = o; });
часть('тень цитаты', async () => { const o = {}; for(const [имя, классы, ширина] of [['пусто', [], 240], ['набран текст', ['isFull'], 240], ['та же', ['isFull'], 294]]){ const м = мир(), ч = чат(м), б = буквы(м, ч), тень = ч.у('div', 'refGone', {w: ширина, x: 14}); ч.набор.classList.add(...классы); ч.стекло.append(тень); б.trimGone(); const a = м.ходы.at(-1); o[имя] = a ? [a.frames.map(k => k.width), a.o.duration] : null; if(имя === 'пусто'){ ч.набор.classList.add('isFull'); б.trimGone(); o.снова = [a.playState, живые(м).length, м.ходы.at(-1).frames.at(-1).width]; } } out['тень цитаты'] = o; });

// ── Д. запись в приложении ──
function запись(м, опции = {}){ const ч = чат(м, {тема: '-day', слово: 'record', ...опции}), LOG = м.LOG, создать = м.document.createElement; let выбор = null; const занавес = м.Г.penCurtain(ч.набор); м.document.createElement = t => { const e = создать(t); if(t === 'input'){ выбор = e; e.files = []; } return e; };
  const сделать = м.Г.recorderOf(ч.app); let режим = false, номер = 0;
  const r = сделать({button: ч.кнопка, host: ч.место, curtain: занавес, video: () => режим, toggle: () => LOG.push(['переключить']), bin: (...a) => LOG.push(['корзина', a[0], a[1] ? a[1].left : null]), onMode: (...a) => LOG.push(['режим', ...a]),
    onReady(файл, с, видео, откуда, что){ LOG.push(['в ленту', файл, с, видео, откуда.rect ? откуда.rect.left : null, что]); Object.assign(откуда, ч.ответ || {}); const чьё = ++номер; return {round: видео, ready: f => LOG.push(['файл', чьё, f && [f.name, f.type]])}; }});
  return {ч, r, LOG, сделать, занавес, видео: on => { режим = on; }, слово: d => ч.скажи('record', d), выбор, отдать: имя => { выбор.files = имя ? [{name: имя}] : []; выбор.value = имя || ''; выбор.onchange(); }, было: () => LOG.splice(0)}; }
часть('запись', async () => { const м = мир(), з = запись(м), {ч, r} = з, o = {без: !!мир().Г.recorderOf({caps: ['rise']}), один: м.Г.recorderOf(ч.app) === з.сделать}; ч.цитата.hidden = false; Object.assign(ч.стекло, {h: 97, y: -47}); r.press(); o.нажал = [з.было()[0], ч.кнопка.classList.contains('recArming')]; Object.assign(ч.стекло, {h: 46, y: 4}); Object.assign(ч.над, {h: 0}); ч.кнопка.послать('pointerup'); o.отпустил = ч.кнопка.classList.contains('recArming'); ч.цитата.hidden = true; r.click(); const щелчок = з.было()[0][1]; o.щелчок = [щелчок.op, щелчок.quote];
  ч.кнопка.classList.add('recArming'); з.слово({t: 'tap'}); o.касание = [з.было(), ч.кнопка.classList.contains('recArming')]; await м.переверстать(); o.молчит = з.было().length; const ходов = м.ходы.length; з.слово({t: 'on', video: false}); з.слово({t: 'on', video: false}); o.пишет = [з.было(), ч.набор.className, м.ходы.slice(ходов).map(a => [a.el.className.split(' ')[0], a.frames.at(-1).scale, a.frames.at(-1).opacity]), r.active()]; await м.переверстать(); o.сдвинулось = з.было().map(x => x[1].op); з.слово({t: 'still'}); o.пауза = з.было(); з.слово({t: 'quote'}); o.крестик = з.было();
  з.слово({t: 'sent', id: 1, video: false, seconds: 3.4567, bars: [1, 2], from: {x: 300, y: 800, w: 99, h: 99}}); o.отправил = [з.было(), ч.набор.className, r.active()]; з.слово({t: 'file', id: 1}); o.просит = з.было(); з.отдать(''); o.пусто = з.было(); з.отдать('1.m4a'); o.файл = [з.было(), з.выбор.value]; з.слово({t: 'file', id: 1}); з.слово({t: 'lost', id: 1}); o.лишнее = з.было();
  ч.ответ = {to: {left: 250, top: 600, width: 44, height: 44}, paint: 'белый', ink: 'синий', rides: true}; з.слово({t: 'sent', id: 2, video: true, seconds: 5, shot: 'кадр', from: null}); o.кружок = з.было(); з.слово({t: 'lost', id: 2}); o.пропал = з.было(); з.слово({t: 'sent', id: 3, video: true, seconds: 5, shot: 'кадр', from: null}); з.слово({t: 'file', id: 3}); з.было(); з.отдать('3.mp4'); o.кино = з.было()[0]; ч.ответ = {move: {ready: new Promise(да => { o.пустить = да; })}}; з.слово({t: 'sent', id: 4, video: false, seconds: 1, bars: [], from: null}); await миг(); const ждёт = словом(з.было()); o.пустить(); await миг(); o.страница = [ждёт, з.было()]; delete o.пустить; ч.ответ = null; з.слово({t: 'sent', id: 5, video: true, seconds: 5, shot: 'кадр', from: null}); з.было();
  o.конец = []; for(const how of ['cancel', 'delete', 'drop']){ з.слово({t: 'on'}); з.было(); з.слово({t: 'off', how, from: {x: 7, y: 1, w: 2, h: 2}}); o.конец.push(з.было()); } з.слово({t: 'on'}); з.было(); r.cancel(); r.destroy(); з.слово({t: 'sent', seconds: 1}); await м.переверстать(); o.закрыли = з.было();
  з.слово({t: 'file', id: 4}); з.отдать('4.m4a'); з.слово({t: 'file', id: 5}); з.отдать('5.mp4'); o.вышли = з.было().filter(x => x[0] !== 'нажато'); з.слово({t: 'file', id: 9}); o.чужой = з.было(); out['запись'] = o; });
часть('место для записи', async () => { const o = {}; for(const [имя, сперва] of [['снимок', ''], ['кружок', ' isRound'], ['набран текст', null]]){ const м = мир(), {ч, r, было} = запись(м); ч.цитата.hidden = false; Object.assign(ч.стекло, {h: 97, y: -47}); if(сперва === null) ч.набор.classList.add('isFull'); else ч.цитата.querySelector('.refSource').append(ч.у('span', 'refPic' + сперва, {}, Object.assign(ч.у('canvas'), {toDataURL: (...a) => a.join()}))); r.press(); const d = было()[0][1]; o[имя] = [d.quote.shot ?? null, d.quote.round ?? null, d.field.w, d.high]; if(имя === 'снимок') o.слова = [Object.keys(d).sort(), Object.keys(d.quote).sort()]; } out['место для записи'] = o; });

// ── Е. чат над списком ──
function переход(м, р, {спокойно = false} = {}){ const т = vm.runInContext("(function(root,host,reduced,finishBack,inboxReel){const $=(s,el=root)=>el.querySelector(s),$$=(s,el=root)=>Array.from(el.querySelectorAll(s));let destroyed=false,leaving=null;" + D.переход + "\n;return {passage,get leaving(){return leaving}}})", м.ctx)(р.amt, {slide: р.slide}, () => спокойно, () => { р.LOG.push(['чат убран']); т.passage.bare(); }, р.рул);
  const верх = () => р.amt.querySelector('.passHead'), виден = s => { const e = верх()?.querySelector(s); return e ? круг(+e.style.opacity) : null; };
  return {passage: т.passage, уходит: () => !!т.leaving, верх, вид: () => ({назад: виден('.back svg'), выход: виден('.exitTeam svg'), имя: виден('.identity span'), фото: виден('.chatAvatar span'), новый: виден('.newChat'), знак: виден('.newChat svg')}), шапки: () => [верх()?.style.translate, р.main.children[0].style.translate], кнопки: () => [р.шапкаСписка.querySelector('.exitTeam').style.visibility, р.inbox.getAttribute('aria-hidden'), р.док.getAttribute('aria-hidden')]}; }
часть('открыли чат из поиска', async () => { const м = мир(), р = раздел(м, {чат: true}), п = переход(м, р), вид = () => { const a = п.верх().children[0]; return [a.classList.contains('isSeeking'), a.querySelectorAll('.reelRest').length, a.querySelectorAll('.exitTeam').length]; }; р.рул.roll.querySelector('input').послать('focus'); п.passage.soon(); await м.ждать(400); const крестик = р.inbox.querySelector('.reelRest'), o = {ищут: вид(), свой: [крестик.style.visibility]}; р.рул.close(); п.passage.soon(); await м.ждать(400); o.закончили = вид(); п.passage.bare(); o.свой.push(крестик.style.visibility); out['открыли чат из поиска'] = o; });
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
  const решает = vm.runInContext('(function(destroyed,busy,sending,leaving,db,passage,node,a){' + НАЖАТИЕ + '\nreturn true})', м.ctx), можно = (node, {уходит = true, ушёл = true, мешает = false, дела = [], a = ''} = {}) => решает(false, ...['busy', 'sending'].map(x => дела.includes(x)), уходит, !дела.includes('db'), {bars: () => мешает, land: () => { р.LOG.push(['чат дошёл']); return ушёл; }}, node, a) ?? false;
  const o = {уходит: {вкладка: можно(кнопка), строка: можно(р.строка), чат: можно(р.назад), нигде: можно(null), не_дошёл: можно(кнопка, {ушёл: false})}, стоит: [можно(р.назад, {уходит: false}), можно(р.строка, {уходит: false, мешает: true})], занят: ['busy', 'sending', 'db'].map(x => можно(р.назад, {уходит: false, дела: [x]})), отмена: ['busy', 'sending', 'db'].map(x => можно(р.назад, {уходит: false, дела: [x], a: 'undoBack'}))}; o.доходит = словом(р.LOG).length;
  passage.leave(); await м.ждать(180); м.корень.подПальцем = [р.main, значок, кнопка, р.строка]; passage.press({clientX: 50, clientY: 850, target: р.main}); passage.lift({clientX: 52, clientY: 851}); o.нажато = р.LOG.filter(x => x[0] === 'нажато').map(x => x[1]); out['нажали по вкладке под чатом'] = o; });

// ── Ж. вкладки ──
function вкладки(м, {вид = 'chats', w = 400, список = w, спокойно = false, чужие = false} = {}){
  const р = раздел(м, {вкладка: 'chats', w, список}), {layout, inbox, док, контакты: pane, у, LOG} = р; inbox.after(pane);
  const имя = v => ({chats: 'чаты', contacts: 'контакты', calls: 'звонки'})[v];
  const собрать = v => { const r = рулон(у, список, у('div', 'hubRows', {h: 1400}, у('div', v === 'calls' ? 'callRows' : 'contactRows', {текст: v}))); r.className = 'scroll hubScroll reel'; pane.replaceChildren(у('div', 'hubHead', {h: 64}, у('span'), у('h1'), у('button', 'listAction', {w: 44}, у('svg'))), r); };
  layout.dataset.view = вид; pane.hidden = вид === 'chats'; if(вид !== 'chats') собрать(вид);
  const т = vm.runInContext("(function(amt,layout,inbox,pane,dock,nav,detail,motion,fill,LOG,reducedTabs,чужие){const $=(s,el=amt)=>el.querySelector(s),$$=(s,el=amt)=>Array.from(el.querySelectorAll(s)),tabs=[['contacts'],['calls'],['chats']],scroll={},host={onView:()=>LOG.push(['на экране',view])},teamPageEase='ease-out',teamPlaceholder=()=>'',icon=()=>'',thumb={select(){}},filterThumb={reset(){}},contactThumb={reset(){}},конец=new AbortController(),signal=конец.signal,external=null;let view='" + вид + "',displayed=view==='chats'?'':view,search='',last='';function render(){if(view==='chats'||displayed===view)return;displayed=чужие?'external':view;fill(view);mountReel()}\n" + D.вкладки + "\n;if(displayed)mountReel();return {showTab,scroll,конец,get sheet(){return part.sheet},get moving(){return moving.length}}})", м.ctx)(
    р.amt, layout, inbox, pane, док, док, у('div'), (el, frames, ms = 265, extra = {}) => спокойно || !el ? null : м.Г.whenSeen(el.animate(frames, {duration: ms, ...extra})), собрать, LOG, {matches: спокойно, addEventListener(){}}, чужие);
  const кто = el => el === inbox ? 'чаты' : el.querySelector('.callRows,.contactRows') ? имя(el.querySelector('.callRows,.contactRows')._текст) : el.className || el.tag;
  const видно = () => ({тает: layout.children.filter(x => x.classList.contains('parting')).map(кто), раздел: layout.dataset.view, спрятан: pane.hidden, внутри: pane.children.length ? кто(pane) : '', слоёв: layout.children.length});
  return {...р, pane, т, видно, кто, ходы: () => м.ходы.map(a => [кто(a.el), a.o.duration, a.o.easing, a.o.fill ?? null, a.frames.map(x => x.opacity)])};
}
часть('вкладки сменяются', async () => { const o = {}; for(const [откуда, куда] of [['chats', 'contacts'], ['contacts', 'chats'], ['contacts', 'calls']]){ const м = мир(), в = вкладки(м, {вид: откуда}), слоёв = в.видно().слоёв; в.т.showTab(куда); const p = {сразу: в.видно(), ходы: в.ходы(), ждёт: м.ходы[0].playState}; p.лишних = p.сразу.слоёв - слоёв;
    await м.кадр(); await м.кадр(); p.пошла = м.ходы[0].playState; await м.ждать(120); p.растаяла = в.видно().тает; await м.ждать(320); p.после = в.видно(); p.движений = в.т.moving; o[откуда + ' → ' + куда] = p; } out['вкладки сменяются'] = o; });
часть('прежняя вкладка на своём месте', async () => { const м = мир(), в = вкладки(м, {вид: 'contacts'}), лист = в.pane.querySelector('.hubScroll'), поле = в.pane.querySelector('input'); await м.кадр(); лист.scrollTop = 240; await м.кадр(); м.корень.activeElement = поле; в.т.showTab('calls'); const тает = в.т.sheet, o = {рядом: в.pane.nextElementSibling === тает, класс: тает?.className ?? null, свой: !!тает?.contains(лист), место: лист.scrollTop, помнит: в.т.scroll.contacts, отпущено: !м.корень.activeElement};
  const м2 = мир(), в2 = вкладки(м2, {вид: 'contacts'}), чужое = в2.поле; м2.корень.activeElement = чужое; в2.т.showTab('calls'); o.чужое = м2.корень.activeElement === чужое; out['прежняя вкладка на своём месте'] = o; });
часть('вкладки подряд', async () => { const o = {}; for(const путь of [['chats', 'contacts', 'calls'], ['contacts', 'calls', 'contacts'], ['chats', 'contacts', 'chats']]){ const м = мир(), в = вкладки(м, {вид: путь[0]}), ряд = []; for(const v of путь.slice(1)){ в.т.showTab(v); ряд.push(в.видно()); await м.ждать(60); } await м.ждать(500); o[путь.join(' ')] = [ряд.map(x => x.тает), ряд.at(-1).раздел, в.видно()]; } out['вкладки подряд'] = o; });
часть('вкладки и палец', async () => { const o = {}; for(const [имя, где, t, scrollTop] of [['чаты докручиваются', 'чаты', 'scroll', 300], ['прежняя докручивается', 'прежняя', 'scroll', 300], ['новая встала на место', 'новая', 'scroll', 0], ['новую листают', 'новая', 'scroll', 30], ['новую нажали', 'новая', 'pointerdown'], ['нажали на полосу', 'док', 'pointerdown']]){
    const м = мир(), в = вкладки(м, {вид: где === 'чаты' ? 'chats' : 'contacts'}), прежний = (где === 'чаты' ? в.inbox : в.pane).querySelector('.rows,.hubScroll'); в.т.showTab('calls'); await м.ждать(60); const el = где === 'прежняя' || где === 'чаты' ? прежний : где === 'новая' ? в.pane.querySelector('.hubScroll') : в.док; if(scrollTop !== undefined) el.scrollTop = scrollTop; el.послать(t); o[имя] = в.видно().тает.length; } out['вкладки и палец'] = o; });
часть('вкладки без таяния', async () => { const o = {}; const ш = мир(), шв = вкладки(ш, {вид: 'contacts', w: 1000, список: 340}); шв.т.showTab('calls'); o.широко = [шв.видно().тает, шв.видно().раздел, ш.ходы.map(a => a.frames[0].opacity)]; const с = мир({спокойно: true}), св = вкладки(с, {вид: 'contacts', спокойно: true}); св.т.showTab('chats'); o.спокойно = [св.видно(), с.ходы.length];
  const ч = мир(), чв = вкладки(ч, {чужие: true}); чв.т.showTab('calls'); o.чужой_журнал = [чв.видно().тает, чв.видно().раздел, ч.ходы.length]; out['вкладки без таяния'] = o; });
часть('прокрутка у каждой вкладки своя', async () => { const м = мир(), в = вкладки(м), o = {было: м.Г.REELS.size}; for(const v of ['contacts', 'calls', 'contacts']) в.т.showTab(v); o.стало = м.Г.REELS.size; в.т.конец.abort(); o.закрыли = м.Г.REELS.size; out['прокрутка у каждой вкладки своя'] = o; });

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
    let modal='',destroyed=false,menuId=null,attachment=null,eraseIntent=null,query='',roundLift=null,inviteExit=null;let tall=null;const свой=имя=>()=>L.push(имя),shutMenu=свой('меню'),shutTall=свой('крупно'),shutErase=свой('удаление'),dropAsk=()=>{if($('.ask'))L.push('вопрос')};${D.окно}\n${D.закрыть}\nreturn {dialog,closeOverlay}})`, м.ctx)(с.layout, (el, кадры, ms, o = {}) => { L.push([el.className.trim() + (o.pseudoElement || ''), ms, кадры.map(x => x.opacity)]); }, (el, to, o = {}) => { L.push(['уходит', el.children.length, !!o.bare]); }, 'П', L);
  const шаг = f => { L.length = 0; f(); return [...L]; }; out['окна чата'] = {первое: шаг(() => т.dialog('new', 'Новый чат', '')), следующее: шаг(() => т.dialog('group', 'Новая группа', '')), закрыли: шаг(() => т.closeOverlay()), закрыто: с.подложка.hidden, снова: шаг(() => т.closeOverlay()),
    свои: [['options', 'Меню'], ['erase', 'Удалить'], ['ask', 'Вопрос'], ['confirm', 'Вопрос']].map(([имя, что]) => шаг(() => { т.dialog(имя, что, ''); const пришло = L.splice(0); т.closeOverlay(); L.unshift(пришло.length); }))}; });
часть('окно под пальцем', async () => { const o = {}; for(const [имя, сдвиг, отказ] of [['смахнули', 100, 0], ['чуть', 50, 0], ['занято', 100, 1]]){ const м = мир(), с = стол(м), L = [];
  const т = vm.runInContext(`(function(closePanel,L,setTimeout){let finishing=null,settle,wheelBlock=0;const release=()=>{},reduced=()=>false,translate=(el,x,y)=>L.push(['едет',y]),stopTransition=()=>{finishing=null},showList=()=>{},allowBack=()=>true;${D.палец}\nreturn finish})`, м.ctx)(() => { L.push('закрыть'); if(!отказ) м.Г.clearOut(с.подложка); }, L, м.ctx.setTimeout);
  т({mode: 'dismiss', delta: сдвиг, panel: с.лист}); const сразу = [...L]; await м.ждать(300); o[имя] = [сразу, L.slice(сразу.length)]; } out['окно под пальцем'] = o; });
часть('меню карточек', async () => { const м = мир(), L = [], с = стол(м, {слой: 'profileShade more', окно: 'profileMenu'}), у = с.у; const уходит = (что, el, to) => L.push([что, el.className, el.hidden, to]);
  const scroll = у('div', 'profileScroll'), назад = у('button', 'profileBack'), править = у('button', 'profileEdit'); м.body.append(scroll, назад, править);
  const т = vm.runInContext(`(function($,clearOut,page){let layer='more';${D.ещё}\nreturn dismiss})`, м.ctx)(s => м.body.querySelector(s), (el, to) => уходит('окно', el, to), {}); т(); const г = стол(м, {слой: 'gpMenu', окно: 'x'}), знак = у('button'); знак.setAttribute('data-action', 'groupMore'); м.body.append(знак);
  const группа = vm.runInContext(`(function($,twinOut){${D.ещё_группы}\nreturn dismissMenu})`, м.ctx)(s => м.body.querySelector(s), (el, to) => уходит('меню', el, to)); группа(); группа(); out['меню карточек'] = [L, с.подложка.hidden, с.подложка.children.length, г.подложка.hidden]; });
// Сообщение нажали, пока печатали: сначала раскрывается меню, потом из-под него уезжает клавиатура.
часть('меню над клавиатурой', async () => { const o = {}; for(const [имя, typing, закрыть] of [['печатали', true, false], ['не печатали', false, false], ['закрыли раньше', true, true]]){ const м = мир(), L = []; let закрой;
  vm.runInContext(`(function($,typing,дай){let destroyed=false;const mine={},scene={};let menu=mine;дай(()=>{menu=null});${D.фокус_меню}})`, м.ctx)(() => ({focus(){ L.push('фокус'); }}), typing, f => { закрой = f; });
  const сразу = L.length; await м.кадр(); await м.кадр(); await м.ждать(50); const раскрывается = L.length; if(закрыть) закрой(); await м.ждать(120); o[имя] = [сразу, раскрывается, L.length]; }
  out['меню над клавиатурой'] = o; });

// ── И. проезд по переписке ──
// Лента, как на странице: строки друг под другом, сложенные места не занимают, над первой — место --road. Чем оно сделано,
// говорит host.css. Поле больше самой ленты её раздувает: прокручивать остаётся меньше, и раскладка прижимает прокрутку.
function переписка(м, {строк = 40, высота = 60, приложение = null, спокойно = false} = {}){
  const {Узел, body, LOG} = м, у = (tag, cls, o, ...дети) => { const e = new Узел(tag, cls, o); e.append(...дети); return e; }, лента = у('div', 'feed', {w: 400, h: 700}), room = у('main', 'room', {w: 400, h: 900}, лента); body.append(room);
  const сложенное = () => (Ч.место.поле || Ч.место.распорка) && parseFloat(лента.style.getPropertyValue('--road')) || 0; поток(лента, () => 8 + сложенное(), () => 60);
  Object.defineProperty(лента, 'offsetHeight', {get: () => Ч.место.поле ? Math.max(700, 68 + сложенное()) : 700}); const ровное = лента.поток; лента.поток = el => { const конец = ровное(null) + 60 - лента.offsetHeight; if(лента._верх > конец) лента._верх = Math.max(0, конец); return ровное(el); };
  const добавить = (h = высота, ...внутри) => { const e = у('div', 'line', {h, w: 400}, у('div', 'bub', {h}, ...внутри)); лента.append(e); return e; }; for(let i = 0; i < строк; i++) добавить();
  const т = vm.runInContext("(function(root,host,reduced,LOG,добавить){const $=(s,el=root)=>el.querySelector(s),$$=(s,el=root)=>Array.from(el.querySelectorAll(s));let destroyed=false,sendOrigin=null,fileDraft=null,reply=null,haul=null,nonce='',letterSerial=0;const id='a',presence={idle(){}},storage={delete(){}},room=()=>({}),remember=()=>{},renderRef=()=>{},fit=()=>{},haptic=()=>{},holdRow=()=>LOG.push(['поле ждёт']),rememberSend=()=>null,ship=()=>{},letterTo=()=>LOG.push(['письмо']),refreshList=()=>{},mailAll=()=>{},aimPins=()=>LOG.push(['закреп']),previewRound=(key,isSeen)=>LOG.push(['кружок',isSeen]);function paint(...a){if(isBusy($('.feed'),a[2]))return;LOG.push(['нарисовать']);добавить()}\n" + D.край + "\n" + D.отправить + "\n" + D.проезд + "\n;return {travel,endTrip,watchRoll,spotOf,paint,post,gap,get trip(){return trip}}})", м.ctx)(room, {rise: приложение && {ride: (...a) => { LOG.push(['приложению', a[0] === лента, ...a.slice(1)]); return приложение.берёт; }}}, () => спокойно, LOG, добавить);
  т.watchRoll(лента); const строки = лента.children, верх = e => круг(e.getBoundingClientRect().top), подТочкой = y => строки.find(e => { const b = e.getBoundingClientRect(); return b.height && b.top <= y && b.bottom > y; });
  // Едем по кадрам: где лента после каждого и когда встала.
  const ехать = async (ms, раз = 1000 / 60) => { const путь = []; for(const до = м.время() + ms; м.время() < до - .001;){ await м.кадр(раз); путь.push(лента.scrollTop); } return путь; };
  return {...т, т, лента, room, строки, верх, подТочкой, добавить, ехать, едет: () => т.trip && 'едет', низ: () => лента.scrollHeight - 700, сложено: () => строки.filter(e => e.classList.contains('folded')).length, дорога: () => лента.style.getPropertyValue('--road'), видно: () => строки.filter(e => { const b = e.getBoundingClientRect(); return b.height && b.bottom > 0 && b.top < 700; }).map(e => [строки.indexOf(e), верх(e)])}; }
const ровно = путь => путь.every((y, i) => !i || y >= путь[i - 1] - .01);
часть('ход проезда', async () => { const м = мир(), {т} = переписка(м), дорога = [0, 50, 115, 200, 350, 500].map(past => круг(т.spotOf({left: 1000, speed: 0, past}).left)), c = т.spotOf({left: 1000, speed: 3, past: 40}); out['ход проезда'] = {дорога, сХоду: [круг(c.left), круг(c.speed)], мимо: Array.from({length: 200}, (_, i) => т.spotOf({left: 1000, speed: 1000 * .01457, past: i * 5}).left).some(x => x < 0)}; });
часть('дальний проезд', async () => { const м = мир(), п = переписка(м), {т, лента} = п, было = п.видно(), полный = п.низ(); т.travel(Infinity); const o = {было, стало: п.видно(), сложено: п.сложено(), дорога: п.дорога(), короче: [т.trip.left < полный, т.trip.left > 600], закреп: словом(м.LOG).includes('закреп')}; const путь = await п.ехать(250); o.едет = [ровно(путь), !!т.trip, п.сложено() > 0]; путь.push(...await п.ехать(500)); o.ровно = ровно(путь); o.после = [п.едет(), п.сложено(), п.дорога(), круг(п.низ() - лента.scrollTop), полный === п.низ()];
  const м2 = мир(), п2 = переписка(м2); п2.лента.scrollTop = п2.низ(); await м2.кадр(); const до = п2.видно(); п2.т.travel(() => 300); o.вверх = [JSON.stringify(до) === JSON.stringify(п2.видно()), п2.сложено() > 0]; await п2.ехать(900); o.вверх.push(п2.лента.scrollTop, п2.сложено()); const м3 = мир(), п3 = переписка(м3, {строк: 20}); п3.т.travel(() => 200); o.рядом = [п3.сложено(), !!п3.т.trip]; await п3.ехать(800); o.рядом.push(п3.лента.scrollTop); out['дальний проезд'] = o; });
часть('взялись посреди дороги', async () => { const м = мир(), п = переписка(м), {т, лента} = п; т.travel(Infinity); let граница = 1e9; for(let i = 0; i < 60 && граница >= 300; i++){ await м.кадр(); граница = п.верх(п.строки.at(-11)); } const e = п.подТочкой(450), где = п.верх(e); лента.послать('pointerdown', {clientY: 450, pointerType: 'touch'}); const o = {дальняя: п.строки.indexOf(e) > 20, граница: граница > 0 && граница < 300}; await м.кадр(); await м.кадр(); await м.кадр(); o.стоит = [п.едет(), п.сложено(), п.дорога(), п.верх(e) - где]; const y = лента.scrollTop; await п.ехать(300); o.дальше = лента.scrollTop - y; out['взялись посреди дороги'] = o; });
часть('новая цель посреди дороги', async () => { const o = {}; for(const [имя, откуда, сперва, потом] of [['обратно', 2400, Infinity, () => 100], ['дальше', 0, () => 1500, Infinity]]){ const м = мир(), п = переписка(м, {строк: 80}), {т, лента} = п; лента.scrollTop = откуда; await м.кадр(); т.travel(сперва); await п.ехать(100); const e = п.строки[п.видно()[2][0]], путь = [п.верх(e)]; await м.кадр(); путь.push(п.верх(e)); const до = JSON.stringify(п.видно()); т.travel(потом); const стоит = до === JSON.stringify(п.видно()); await м.кадр(); путь.push(п.верх(e)); await п.ехать(900); o[имя] = [стоит, круг(путь[0] - путь[1]), круг(путь[1] - путь[2]), лента.scrollTop, п.сложено(), п.дорога(), п.едет()]; }
  const м = мир(), п = переписка(м, {строк: 20}), {т, лента} = п; т.travel(() => 400); await п.ехать(100); const y = лента.scrollTop; т.travel(() => y + 40); o.близко = круг(Math.max(...await п.ехать(600)) - y); out['новая цель посреди дороги'] = o; });
часть('в дороге не перерисовывают', async () => { const м = мир(), п = переписка(м), {т} = п; т.travel(Infinity); м.LOG.length = 0; await п.ехать(100); т.paint(); т.paint(false, false, new Map()); const вДороге = словом(м.LOG); await п.ехать(900); out['в дороге не перерисовывают'] = [вДороге, словом(м.LOG).filter(x => x === 'нарисовать').length]; });
часть('везёт приложение', async () => { const o = {}; for(const [имя, берёт, доехало] of [['взялось', true, true], ['молчит', true, false], ['отказалось', false, false]]){ const м = мир(), п = переписка(м, {приложение: {берёт}}), {т, лента} = п; т.travel(Infinity); const цель = т.trip.end, путь = await п.ехать(200), вызов = м.LOG.find(x => x[0] === 'приложению'); if(доехало){ лента.scrollTop = цель; await п.ехать(50); } const рано = !!т.trip; await п.ехать(1100); o[имя] = [вызов[1] && вызов[2] === цель, путь.at(-1) > 0, рано, п.едет(), п.сложено(), круг(п.низ() - лента.scrollTop)]; }
  // Телефон занят: лента трогается только через секунду. Доезжает — или застревает на полпути.
  for(const [имя, доля] of [['опоздало', 1], ['застряло', .5]]){ const м = мир(), п = переписка(м, {приложение: {берёт: true}}), {т, лента} = п; т.travel(Infinity); const {left} = т.trip, от = лента.scrollTop; await п.ехать(1000); let едет = null; for(let i = 1; i <= 40 * доля; i++){ лента.scrollTop = от + left * i / 40; await м.кадр(); if(м.время() > 1240 && !едет) едет = [!!т.trip, п.сложено() > 0]; } await п.ехать(700); o[имя] = [...едет, п.едет(), п.сложено(), круг(п.низ() - лента.scrollTop)]; }
  const м = мир(), п = переписка(м, {приложение: {берёт: true}}); п.т.travel(Infinity); await п.ехать(100); м.LOG.length = 0; п.лента.послать('pointerdown', {clientY: 300, pointerType: 'touch'}); o.взялись = м.LOG.filter(x => x[0] === 'приложению').map(x => x.slice(1)); out['везёт приложение'] = o; });
часть('кадр задержался', async () => { const м = мир(), п = переписка(м), {т, лента} = п; т.travel(Infinity); const всего = т.trip.left; await м.кадр(); await м.кадр(); await м.кадр(300); out['кадр задержался'] = [всего, круг(т.trip.end - лента.scrollTop)]; });
часть('ехать незачем', async () => { const o = {}; for(const [имя, миру, опции, y] of [['спокойно', {}, {спокойно: true}, 0], ['скрыта', {скрыта: true}, {}, 0], ['уже внизу', {}, {}, 1.5]]){ const м = мир(миру), п = переписка(м, опции); if(y){ п.лента.scrollTop = п.низ() - y; await м.кадр(); } п.т.travel(Infinity); o[имя] = [п.едет(), п.низ() - п.лента.scrollTop, п.сложено()]; } out['ехать незачем'] = o; });
часть('отправили', async () => { const o = {}; for(const [имя, выше] of [['рядом', 94], ['издалека', 95], ['из дороги', 900]]){ const м = мир(), п = переписка(м), {т, лента} = п; лента.scrollTop = п.низ() - выше; await м.кадр(); if(имя === 'из дороги'){ т.travel(() => 100); await п.ехать(60); } м.LOG.length = 0; const поле = {value: 'текст'}; т.post(поле, 'текст'); o[имя] = [!!т.trip, т.trip ? null : п.низ() - лента.scrollTop, поле.value, словом(м.LOG).filter(x => x !== 'закреп')]; await п.ехать(900); o[имя].push(п.низ() - лента.scrollTop); } out['отправили'] = o; });
часть('кружки в дороге', async () => { const o = {}; for(const [имя, isJump] of [['вниз', false], ['к закреплённому', true]]){ const м = мир(), п = переписка(м), {т} = п, ролик = new м.Узел('video'), стоит = new м.Узел('video'); стоит.paused = true; ролик.paused = false; for(const v of [ролик, стоит]){ const note = new м.Узел('div', 'roundNote', {h: 60}); note.append(v); п.добавить(60, note); } м.LOG.length = 0; т.travel(isJump ? () => 1500 : Infinity, isJump); const встал = словом(м.LOG).filter(x => x === 'стоит').length; let приехал = 0, проснулся = 0; for(const до = м.время() + 2400; м.время() < до;){ await м.кадр(); if(!приехал && !т.trip) приехал = м.время(); if(!проснулся && словом(м.LOG).includes('кружок')) проснулся = м.время(); } o[имя] = [встал, Math.round((проснулся - приехал) / 50) * 50, м.LOG.filter(x => x[0] === 'кружок').length]; } out['кружки в дороге'] = o; });
часть('пришло с сервера', async () => { const o = {}, свежее = new Map(), рисовал = м => словом(м.LOG).filter(x => x === 'нарисовать').length; for(const [имя, палец, до] of [['стоит', null, 0], ['катится', null, 200], ['держат', 'touch', 1e9], ['мышью', 'mouse', 0]]){ const м = мир(), п = переписка(м), {т, лента} = п; await м.ждать(200); if(палец) лента.послать('pointerdown', {clientY: 300, pointerType: палец}); let катили = 0; if(до === 200){ лента.scrollTop = 40; await м.кадр(); катили = 1; } т.paint(false, false, свежее); const сразу = рисовал(м); let когда = 0; for(const с = м.время(); м.время() < с + 1500;){ if(катили && м.время() < с + 200) лента.scrollTop += 2; await м.кадр(); if(!когда && рисовал(м)) когда = Math.round(м.время() - с); } o[имя] = [сразу, когда]; }
  const м = мир(), п = переписка(м); await м.ждать(200); п.лента.послать('pointerdown', {clientY: 300, pointerType: 'touch'}); п.т.paint(false, false, свежее); await м.ждать(150); const ждёт = рисовал(м); м.окно.послать('pointerup'); await м.ждать(260); o.отпустили = [ждёт, рисовал(м)]; out['пришло с сервера'] = o; });

// ── К. список под прозрачной шапкой ──
const катнуть = async (м, roll, y) => { roll.scrollTop = y; await м.кадр(); }, двойников = р => р.плееры().length - 1;
часть('список катят', async () => { const м = мир(), р = раздел(м, {вкладка: 'chats', плеер: true}), {roll, bar} = р.рул, вид = () => [р.плееры().map(b => [b.parentElement === bar ? 'в списке' : 'над ним', b.dataset.seat || '']), р.бар.classList.contains('isLent')], где = () => р.бар.style.getPropertyValue('--seat'); р.рул.mark();
  const o = {место: [где()]}; await катнуть(м, roll, 20); o.место.push(где()); await катнуть(м, roll, 300); o.место.push(где()); o.едет = вид(); await м.ждать(140); o.рано = двойников(р); await м.ждать(40); o.встал = вид();
  roll.послать('touchstart', {touches: [1]}); await катнуть(м, roll, 200); await м.ждать(500); o.палец = [двойников(р)]; roll.послать('touchend', {touches: []}); await м.ждать(140); o.палец.push(двойников(р)); await м.ждать(40); o.палец.push(двойников(р)); out['список катят'] = o; });
часть('двойнику не место', async () => { const o = {}; for(const [имя, опции, сперва] of [['список', {}], ['плеера нет', {плеер: false}], ['плеер занят карточкой', {}, р => { р.бар.dataset.seat = 'card'; }], ['место ещё едет', {}, р => { р.бар.dataset.wait = ''; }], ['список — колонкой', {w: 1000, список: 340}], ['раздел уходит', {}, р => р.inbox.classList.add('parting')]]){
  const м = мир(), р = раздел(м, {вкладка: 'chats', плеер: true, ...опции}); сперва?.(р); await катнуть(м, р.рул.roll, 100); o[имя] = [двойников(р), р.бар.classList.contains('isLent')]; } out['двойнику не место'] = o; });
часть('поиск складывается', async () => { const o = {}, прокрутки = м => м.LOG.splice(0).filter(x => x[0] === 'прокрутить').map(x => x.slice(1)); for(const [имя, y, опции] of [['чуть', 26], ['половина', 27], ['спокойно', 26, {спокойно: true}], ['сложен', 54], ['развёрнут', 0]]){ const м = мир(опции), р = раздел(м, {вкладка: 'chats'}), {roll} = р.рул, find = roll.querySelector('.find'); await катнуть(м, roll, 80); await катнуть(м, roll, y); const вид = [find.style.getPropertyValue('--fold'), find.classList.contains('isFolded')]; await м.ждать(100); const рано = прокрутки(м).length; await м.ждать(40); o[имя] = [...вид, рано, прокрутки(м)]; }
  const палец = async (путь, вести = true) => { const м = мир(), р = раздел(м, {вкладка: 'chats'}), {roll} = р.рул; if(вести) roll.послать('touchstart', {touches: [1]}); for(const [y, ms] of путь){ await катнуть(м, roll, y); if(ms) await м.ждать(ms); } return {м, р, roll, было: () => прокрутки(м).map(x => x[0])}; };
  { const {м, roll, было} = await палец([[20, 400]]), держат = было(); roll.послать('touchend', {touches: []}); o.держали = [держат, было()]; } { const {м, roll, было} = await палец([[30, 0], [33, 0]]); roll.послать('touchend', {touches: []}); o.вели = было(); } { const {м, roll, было} = await палец([[10, 0], [35, 0]]); roll.послать('touchend', {touches: []}); const сразу = было(); await м.ждать(140); o.бросили = [сразу, было()]; }
  { const {м, р, roll, было} = await палец([], false); roll.querySelector('input').послать('focus'); await катнуть(м, roll, 20); await м.ждать(300); o.ищут = [было(), roll.querySelector('.find').style.getPropertyValue('--fold')]; } out['поиск складывается'] = o; });
часть('ищут', async () => { const чисто = [], м = мир(), р = раздел(м, {вкладка: 'chats', плеер: true, рулить: {clean: () => чисто.push('чисто')}}), {roll} = р.рул, поле = roll.querySelector('input'), find = roll.querySelector('.find'), вид = () => [р.inbox.classList.contains('isSeeking'), find.classList.contains('isOpen'), р.рул.isSeeking, roll.scrollTop], ходы = () => Object.fromEntries(новые(м).map(a => [чей(a), [a.o.duration, ...a.frames.map(k => [k.translate?.split(' ')[1], k.opacity].filter(x => x !== undefined).join(' '))]]));
  Object.defineProperty(р.бар, '_y', {get: () => parseFloat(р.бар.style.getPropertyValue('--seat')) || 0, set(){}}); await катнуть(м, roll, 30); await м.ждать(200); новые(м); м.корень.activeElement = поле; поле.послать('focus'); const o = {открыли: [вид(), ходы()]}; поле.послать('focus'); o.ещё = новые(м).length; await м.ждать(500); поле.value = 'имя'; const крестик = р.inbox.querySelector('.reelRest'), ждёт = [...чисто]; крестик.послать('click'); o.закрыли = [ждёт, чисто.splice(0), вид(), поле.value, м.корень.activeElement === null, ходы()]; await м.ждать(500);
  поле.послать('focus'); const e = поле.послать('keydown', {key: 'Escape'}); o.escape = [!!e.отменено, чисто.splice(0), р.рул.isSeeking]; await м.ждать(500); поле.послать('focus'); await м.ждать(500); новые(м); р.рул.drop(); o.сбросили = [вид().slice(0, 3), новые(м).length, чисто.length]; const м2 = мир({спокойно: true}), р2 = раздел(м2, {вкладка: 'chats'}); р2.рул.roll.querySelector('input').послать('focus'); o.спокойно = [р2.рул.isSeeking, м2.ходы.length]; out['ищут'] = o; });
часть('тон шапки', async () => { const м = мир(); let три = []; const р = раздел(м, {вкладка: 'chats', рулить: {last: () => три.at(-1)}}), {roll} = р.рул, тон = () => roll.style.getPropertyValue('--tone'), rows = roll.querySelector('.rows'); rows.append(...три = [0, 80, 160].map(y => р.у('div', 'swipeRow', {h: 80, y}, р.у('button', 'chatRow pinned')))); р.рул.mark(); const o = {катят: [тон()]};
  for(const y of [240, 324, 408]){ await катнуть(м, roll, y); o.катят.push(тон()); } await катнуть(м, roll, 0); roll.querySelector('input').послать('focus'); o.ищут = [тон()]; await м.ждать(200); o.ищут.push(тон().split(' ').map(Number)[0]); await м.ждать(250); o.ищут.push(тон()); р.рул.drop();
  const рядом = р.у('div', 'rows fdAdjacent', {h: 900, y: 0}, р.у('div', 'swipeRow', {h: 80, y: 0}, р.у('button', 'chatRow'))); roll.append(рядом); р.рул.lean(рядом, 0); o.папка = [тон()]; р.рул.lean(рядом, .5); o.папка.push(тон()); р.рул.lean(рядом, 1); o.папка.push(тон()); р.рул.lean(null); o.папка.push(тон()); out['тон шапки'] = o; });
часть('другая папка', async () => { const м = мир(), р = раздел(м, {вкладка: 'chats'}), {Г} = м, верх = () => м.LOG.splice(0).filter(x => x[0] === 'прокрутить').map(x => x.slice(1)); const o = {чья: [[0, 300], [60, 300], [60, 10], [0, 10]].map(([a, b]) => Г.reelRest(a, b))}; await катнуть(м, р.рул.roll, 500); await м.ждать(200); м.LOG.length = 0; Г.reelUp(р.inbox); o.вверх = верх(); р.рул.roll.querySelector('input').послать('focus'); м.LOG.length = 0; Г.reelUp(р.inbox); o.ищут = [верх(), р.рул.isSeeking]; р.конец.abort(); o.ушли = [Г.REELS.size, р.inbox.querySelectorAll('.reelRest').length]; out['другая папка'] = o; });

// ── Л. карточка из шапки чата ──
// Карточка во весь экран над чатом: фото, имя, строка под ним, кнопки. Плашка в шапке — 120 на 64 у левого края 140.
function карта(м, опции = {}){ const р = раздел(м, {чат: true, ...опции}), к = р.карточка(), {у, LOG} = р, {e} = к, шапка = р.main.querySelector('header');
  р.имя.append(у('strong', '', {w: 60, h: 20, x: 30, y: 12, текст: 'имя'}), у('small', '', {w: 80, h: 14, x: 20, y: 34, текст: 'строка'})); р.фото.append(у('span', 'ava', {w: 40, h: 40, x: 2, y: 12})); e.append(у('button', 'profileEdit', {w: 60, h: 44, x: 330}));
  e.querySelector('.profileWrap').append(у('div', '', {w: 120, h: 120, x: 140, y: 80}, у('div', 'personPhoto', {w: 120, h: 120})), у('h2', 'profileName', {w: 160, h: 30, x: 120, y: 210}), у('p', 'profileSeen', {w: 120, h: 16, x: 140, y: 244}), у('div', 'profileActions', {w: 360, h: 60, x: 20, y: 280}, у('button', '', {w: 80, h: 60}), у('button', '', {w: 80, h: 60, x: 90})), у('div', 'profileData', {h: 200, y: 360}));
  const ход = назад => м.ctx.teamProfileMotion((el, frames, ms, o) => el && м.ctx.whenSeen(el.animate(frames, {duration: ms, ...o})), e, р.main, назад), слои = () => [...e.querySelectorAll('.unPane'), e.querySelector('.unSeat')], последний = el => м.ходы.findLast(a => a.el === el && a.id === 'team-page');
  // Что видно от карточки в кадре i: слева, сверху, ширина, высота. И стоит ли при этом содержимое: сдвиги слоёв в сумме — ноль.
  const окно = i => { const с = слои().map(el => последний(el).frames.at(i).translate.split(' ').map(parseFloat)), l = с[0][0], t = с[0][1], r = -с[1][0] - l, b = -с[2][1] - t; return {видно: [l, t, 400 - l - r, 900 - t - b].map(Math.round), стоит: [0, 1].every(k => Math.abs(с.reduce((a, x) => a + x[k], 0)) < 1e-6)}; };
  const кадров = () => последний(слои()[0]).frames.length, миг2 = () => Math.min(кадров() - 1, Math.round(последний(слои()[0]).currentTime / (1000 / 60)));
  // Закрывает пакет: карточку убирает, когда её движение кончилось.
  const закрыть = () => { e.inert = true; const a = ход(true), убрать = () => { м.ctx.settleProfile(e); м.Г.putAway(e, () => LOG.push(['карточки нет'])); }; a ? a.finished.then(убрать, убрать) : убрать(); return a; }; e.убрал = закрыть;
  return {...р, ...к, шапка, ход, закрыть, окно, кадров, сейчас: миг2, последний, слои, в_руке: o => м.ctx.holdProfile(e, р.main, o), классы: () => [e.classList.contains('unfolding'), шапка.classList.contains('lent')], двойники: () => e.querySelectorAll('.unText').length + e.querySelectorAll('.unPhoto').length}; }
часть('карточка раскрылась', async () => { const м = мир({полёт: true}), к = карта(м), ход = к.ход(false), ряд = Array.from({length: к.кадров()}, (_, i) => к.окно(i)), {way} = м.ctx.profileFlights.get(к.e);
  const o = {есть: !!ход, начало: ряд[0].видно, конец: ряд.at(-1).видно, стоит: ряд.every(x => x.стоит), дошла: way.findIndex(t => t >= 1), дальше: круг(Math.max(...way)), в_дороге: [к.классы(), к.двойники(), к.main.inert]}; await м.ждать(2000); o.после = [к.классы(), к.двойники(), к.main.inert, живые(м).length]; const м2 = мир({полёт: true}), к2 = карта(м2); к2.main.classList.add('tsActive'); o.не_из_чего = [к2.ход(false), к2.классы()]; out['карточка раскрылась'] = o; });
часть('назад с полпути', async () => { const м = мир({полёт: true}), к = карта(м); к.ход(false); await м.ждать(150); const {way, surface} = м.ctx.profileFlights.get(к.e), at = (surface.currentTime + 30) / (1000 / 60), i = Math.floor(at), t = way[i] + (way[i + 1] - way[i]) * (at - i), ведут = живые(м).length; к.закрыть(); const новая = м.ctx.profileFlights.get(к.e).way; await м.кадр();
  const o = {оттуда: Math.abs(новая[0] - t) < 1e-9, с_ходу: новая[1] > новая[0], прежнее: [surface.playState, живые(м).length === ведут], куда: к.окно(-1).видно, дольше: новая.length * 1000 / 60 > 400}; await м.ждать(1500); o.после = [к.шапка.classList.contains('lent'), к.e.isConnected, к.main.inert, живые(м).length, словом(к.LOG).at(-1)]; out['назад с полпути'] = o; });
часть('карточка в руке', async () => { const м = мир({полёт: true}), к = карта(м), h = к.в_руке({x: 60, y: 500}), вид = () => { const a = к.e.querySelector('.unCard').style.transform.match(/-?[\d.e-]+/g).map(Number); return {s: a[0], точка: [круг(a[0] * 60 + a[4]), круг(a[0] * 500 + a[5])]}; }; const o = {классы: к.классы(), спрятано: живые(м).length}; h.drag(8, 0); await м.ждать(600); h.drag(108, 20); const a = вид(); o.ведут = [круг(a.s), a.точка, круг(h.fade), круг(+к.e.querySelector('.profileBack').style.opacity)]; h.drag(390, 0); o.меньше_нельзя = круг(вид().s); h.drag(-40, 0); o.влево = [круг(вид().s), вид().точка[0]]; out['карточка в руке'] = o; });
часть('карточку отпустили', async () => { const o = {}; for(const [имя, путь, как] of [['медленно за порог', [[60, 60], [121, 60], [121, 100]]], ['медленно, не дошла', [[60, 60], [119, 60], [119, 100]]], ['бросок', [[20, 30], [60, 80]]], ['слабый бросок', [[86, 30], [110, 83]]], ['короткий бросок', [[6, 30], [20, 40]]], ['отняли палец', [[60, 60], [300, 60], [300, 100]], false]]){ const м = мир({полёт: true}), к = карта(м), h = к.в_руке({x: 60, y: 500}); h.drag(0, 0); for(const [x, ms] of путь){ await м.ждать(ms); h.drag(x, 0); } const да = h.free(как ?? true); o[имя] = да; if(!да){ const a = м.ходы.findLast(a => a.el.className === 'unCard'); o.срок ??= [a.o.duration > 400, a.frames.at(-1).transform]; await м.ждать(1500); (o.вернулись ??= []).push([...к.классы(), к.e.querySelector('.unCard').style.transform, живые(м).length]); } } out['карточку отпустили'] = o; });
часть('карточку смахнули из руки', async () => { const o = {}; for(const [имя, x] of [['ушла', 190], ['осталась', 110]]){ const м = мир({полёт: true}), к = карта(м); await к.палец(к.строка, [[60, 500], [70, 500], [120, 500], [x, 500], [x, 500, 200]], null); const card = к.e.querySelector('.unCard'), было = card.style.transform, лист = место(к.e)[0]; к.строка.послать('pointerup', {clientX: x, clientY: 500}); const a = м.ходы.findLast(a => a.el === card); o[имя] = [было === a.frames[0].transform, a.frames.at(-1).transform, лист]; await м.ждать(1500); o[имя].push(к.e.isConnected, словом(к.LOG), к.шапка.classList.contains('lent')); } out['карточку смахнули из руки'] = o; });

// ── М. кнопка записи ──
часть('знак записи', async () => { const м = мир(), {Г} = м, b = new м.Узел('button'); м.body.append(b); const p = () => b.querySelector('.recSign')._p, рисунок = () => b.querySelector('path').getAttribute('d'); Г.turnSign(b, true); const o = {сразу: [p(), м.ходы.length, рисунок() === Г.recLines(1)]};
  Г.turnSign(b, false); const путь = [p()]; for(let i = 0; i < 6; i++){ await м.кадр(); путь.push(p()); } Г.turnSign(b, true); const назад = [p()]; for(let i = 0; i < 14; i++){ await м.кадр(); назад.push(p()); } const r = [];
  o.туда = [путь[0], путь.every((x, i) => !i || x <= путь[i - 1]), путь.at(-1) > .1 && путь.at(-1) < .9]; o.обратно = [назад[0] === путь.at(-1), назад.every((x, i) => !i || x >= назад[i - 1]), назад.at(-1), рисунок() === Г.recLines(1)]; o.срок = м.ходы.map(a => [a.o.duration, a.playState]); await м.кадр(); await м.кадр(); o.стоит = [p(), живые(м).length];
  const м2 = мир({спокойно: true}), b2 = new м2.Узел('button'); м2.body.append(b2); м2.Г.turnSign(b2, false); м2.Г.turnSign(b2, true); o.спокойно = [b2.querySelector('.recSign')._p, м2.ходы.length]; out['знак записи'] = o; });
часть('кнопка под пальцем', async () => { const м = мир(), {Г} = м, b = new м.Узел('button'), вид = () => { const a = м.ходы.at(-1); return [a.o.duration, ...a.frames.map(k => круг(k.scale))]; }; м.body.append(b); Г.armKey(b, true); const o = {нажали: [вид(), м.ходы[0].o.fill, b.classList.contains('recArming')]}; Г.armKey(b, true); o.ещё = м.ходы.length; await м.ждать(200); b.css.scale = '1.37'; Г.armKey(b, false); o.отпустили = [вид(), м.ходы[0].playState, b.classList.contains('recArming'), м.ходы[1].frames.map(k => k.offset ?? null)]; b.css.scale = '1.1'; Г.armKey(b, true); o.снова = [вид(), м.ходы[1].playState];
  const м2 = мир({спокойно: true}), b2 = new м2.Узел('button'); м2.body.append(b2); м2.Г.armKey(b2, true); o.спокойно = [b2.classList.contains('recArming'), м2.ходы.length]; out['кнопка под пальцем'] = o; });

// ── Н. сообщение меняет размер ──
// Лента: простые строки по 60, голосовые — 60, с раскрытым текстом 100, кружки — 216, а играющий — 316.
function письма(м, {спокойно = false} = {}){
  const {Узел, body, LOG} = м, у = (tag, cls, o, ...дети) => { const e = new Узел(tag, cls, o); e.append(...дети); return e; }, сам = (e, поле, f) => Object.defineProperty(e, поле, {get: f, set(){}}), лента = у('div', 'feed', {w: 400, h: 700}), room = у('main', 'room', {w: 400, h: 900}, лента); body.append(room); поток(лента, () => 8, () => 60);
  const простые = n => { for(let i = 0; i < n; i++) лента.append(у('div', 'line', {h: 60, w: 400}, у('div', 'bub', {h: 60, w: 200, x: 12}))); };
  const голосовое = (время = true) => { const речь = у('div', 'speech', {x: 10, y: 40, w: 200}, у('div', '', {h: 40})), ключ = у('button', 'letters', {w: 30, h: 30, x: 200, y: 8}), bub = у('div', 'bub', {w: 260, x: 12}, ключ, речь), time = у('time', '', {w: 29.2, h: 14, x: 215}), e = у('div', 'line', {w: 400}, bub, ...(время ? [] : [time])); if(время) bub.append(time); речь.setAttribute('aria-hidden', 'true');
    сам(речь, 'h', () => речь.getAttribute('aria-hidden') === 'false' ? 40 : 0); сам(bub, 'h', () => bub.matches('.isTold') ? 100 : 60); сам(e, 'h', () => bub.h); сам(time, '_y', () => bub.h - 18); лента.append(e); return {e, bub, речь, ключ}; };
  const кружок = (свой = false) => { const note = у('button', 'roundNote'), bub = у('div', 'bub orb', {}, у('div', 'roundFrame', {}, note, у('small', '', {w: 30, h: 14, x: 8}), у('button', 'letters', {w: 30, h: 30})), у('time', '', {w: 30, h: 14})), e = у('div', 'line' + (свой ? ' self' : ''), {w: 400}, bub), размер = () => bub.matches('.isLive') ? 300 : 200; for(const k of ['w', 'h']) сам(note, k, размер); сам(bub, 'w', размер); сам(bub, 'x', () => свой ? 388 - размер() : 12); сам(bub, 'h', () => размер() + 16); сам(e, 'h', () => размер() + 16);
    сам(e.querySelector('small'), '_y', () => размер() - 20); сам(e.querySelector('.letters'), 'x', () => размер() - 30); сам(e.querySelector('time'), 'x', () => размер() - 34); сам(e.querySelector('time'), '_y', () => размер()); лента.append(e); return {e, bub, note}; };
  const мини = (x = 'right', y = 'top') => { const e = у('div', 'roundMini', {w: 100, h: 100}); сам(e, 'x', () => e.dataset.x === 'left' ? 10 : 290); сам(e, '_y', () => e.dataset.y === 'top' ? 80 : 700); Object.assign(e.dataset, {x, y}); room.append(e); т.wireMini(e); return e; };
  const т = vm.runInContext("(function(root,reduced,stopTrack,turnRound){const $=(s,el=root)=>el.querySelector(s),$$=(s,el=root)=>Array.from(el.querySelectorAll(s)),threadSearch={active:()=>false},rowOf=()=>null,motion=(el,frames,duration=265,extra={})=>{if(el&&!reduced())return whenSeen(el.animate(frames,{duration,...extra}))};let moodCue=null,moodStage=[];" + D.сообщение + "\n;return {setTranscript,swell,wireMini,leaveMini,corner}})", м.ctx)(room, () => спокойно, () => LOG.push(['выключили']), () => LOG.push(['нажали на него']));
  // Сделать — и проверить, что в первый кадр всё видно там же, где было: новое место строки и начало её движения в сумме дают прежнее.
  const края = () => лента.children.map(e => [e, e.getBoundingClientRect()]), последний = el => м.ходы.findLast(a => a.el === el && a.playState !== 'idle' && !a.o.pseudoElement), откуда = el => (м.ходы.findLast(a => a.el === el && a.playState !== 'idle' && !a.o.pseudoElement && a.frames[0].translate)?.frames[0].translate || '0px 0px').split(' ').map(parseFloat);
  const ровно = сделать => { const было = края(); сделать(); return было.every(([e, b]) => Math.abs(e.getBoundingClientRect().bottom + откуда(e)[1] - b.bottom) < .01); };
  return {...т, лента, room, простые, голосовое, кружок, мини, последний, откуда, ровно, у}; }
часть('раскрыли расшифровку', async () => { const o = {}, вид = (п, г) => { const b = г.e.getBoundingClientRect(); return [круг(b.top), круг(b.bottom)]; }; for(const [имя, сверху, снизу, y] of [['посреди', 4, 9, 20], ['в самом низу', 12, 0, 1e6]]){ const м = мир(), п = письма(м); п.простые(сверху); const г = п.голосовое(); п.простые(снизу); п.лента.scrollTop = y; await м.кадр();
    const до = вид(п, г), ровно = п.ровно(() => п.setTranscript(г.ключ, true, true)), после = вид(п, г), внутри = г.речь.firstElementChild, один = м.ходы.filter(a => a.el === внутри && a.frames[0].opacity !== undefined).map(a => [a.o.duration, a.frames[0].opacity])[0]; o[имя] = {ровно, стоит: [до[0] === после[0], до[1] === после[1]], высота: после[1] - после[0], сроки: [...new Set(живые(м).filter(a => a.frames[0].translate).map(a => a.o.duration + a.o.easing))]};
    if(имя === 'посреди'){ o.текст = [п.откуда(г.речь), п.откуда(внутри).concat(один), г.речь.className]; o.время = [г.речь.style.getPropertyValue('--stamp'), г.речь.style.getPropertyValue('--sink')]; } await м.ждать(500); o[имя].после = [г.речь.className, живые(м).length];
    o[имя].назад = [п.ровно(() => п.setTranscript(г.ключ, false, true)), ...вид(п, г).map((x, i) => x === до[i])]; if(имя === 'посреди'){ const копия = г.bub.querySelector('.isLeaving'); o.уходит = [копия.className, копия.inert, п.последний(копия).frames.at(-1).translate, м.ходы.findLast(a => a.el === копия.firstElementChild).o.duration]; } await м.ждать(500); o[имя].назад.push(г.bub.querySelectorAll('.speech').length, живые(м).length); }
  const м = мир(), п = письма(м); п.простые(3); const г = п.голосовое(false); п.простые(3); for(const да of [true, false, true]){ п.setTranscript(г.ключ, да, true); await м.ждать(120); } o.передумали = [г.bub.querySelectorAll('.speech').length, г.bub.querySelectorAll('.isLeaving').length]; await м.ждать(500); o.передумали.push(г.речь.className, г.bub.matches('.isTold'), живые(м).length); o.без_времени = [г.речь.style.getPropertyValue('--stamp'), г.речь.style.getPropertyValue('--sink')];
  const м2 = мир(), п2 = письма(м2, {спокойно: true}), г2 = п2.голосовое(); п2.setTranscript(г2.ключ, true, true); o.спокойно = [г2.bub.matches('.isTold'), м2.ходы.length]; out['раскрыли расшифровку'] = o; });
часть('кружок растёт', async () => { const o = {}; for(const свой of [false, true]){ const м = мир(), п = письма(м); п.простые(8); const к = п.кружок(свой); п.простые(8); п.лента.scrollTop = 300; await м.кадр(); const a = к.note.getBoundingClientRect(), ровно = п.ровно(() => п.swell(к.note, true, true)), b = к.note.getBoundingClientRect(), ход = п.последний(к.note), сдвиг = п.откуда(к.note), строка = п.откуда(к.e)[1];
    o[свой ? 'свой' : 'чужой'] = {ровно, вырос: [a.width, b.width], посреди: круг((b.top + b.bottom) / 2), масштаб: ход.frames.map(k => круг(k.scale)), угол: к.note.style.transformOrigin, край: [круг((свой ? b.right - a.right : b.left - a.left) + сдвиг[0]), круг(b.bottom + сдвиг[1] + строка - a.bottom)], ход: [ход.o.duration, ход.o.easing], классы: [к.bub.className, к.e.className]}; await м.ждать(500); o[свой ? 'свой' : 'чужой'].после = [к.note.style.transformOrigin, живые(м).length];
    const низ = к.e.getBoundingClientRect().bottom, сел = п.ровно(() => п.swell(к.note, false)), c = к.note.getBoundingClientRect(), назад = п.последний(к.note); o[свой ? 'свой' : 'чужой'].сел = [сел, к.e.getBoundingClientRect().bottom - низ, назад.frames.map(k => круг(k.scale)), круг(свой ? c.right - b.right : c.left - b.left) + п.откуда(к.note)[0], к.bub.className]; await м.ждать(500); }
  const м = мир(), п = письма(м); п.простые(4); const а = п.кружок(), б = п.кружок(); п.простые(6); п.swell(а.note, true, true); await м.ждать(500); п.swell(а.note, false); await м.ждать(100); const садится = п.последний(а.note); п.swell(б.note, true, true); o.другой = [садится.playState, п.последний(б.note).playState !== 'idle']; п.swell(б.note, false); o.передумали = живые(м).filter(a => a.el === б.note).length; await м.ждать(500); o.сели = [а.bub.className, б.bub.className, живые(м).length]; out['кружок растёт'] = o; });
часть('малый кружок', async () => { const o = {}; for(const [имя, путь, конец = 'up'] of [['рядом', [[-100, 50, 40], [-100, 50, 200]]], ['в ближний угол', [[-200, 400, 40], [-200, 400, 200]]], ['бросили влево', [[-60, 0, 50]]], ['бросили вниз', [[0, 60, 50]]], ['бросили наискосок', [[-60, 40, 50]]], ['бросили слабо', [[-20, 0, 50]]], ['за край', [[60, 0, 50]]], ['нажали', [[2, 1, 50]]], ['отняли', [[-200, 400, 20]], 'cancel']]){
    const м = мир(), п = письма(м), e = п.мини(); let t = 1000; const слово = (что, x, y) => e['onpointer' + что]({isPrimary: true, button: 0, pointerId: 1, clientX: 340 + x, clientY: 130 + y, timeStamp: t, preventDefault(){}}); слово('down', 0, 0); for(const [x, y, ms] of путь){ t += ms; слово('move', x, y); } const [x, y] = путь.at(-1), вёл = e.style.translate; слово(конец, x, y); const a = м.ходы.at(-1);
    o[имя] = [e.dataset.x + ' ' + e.dataset.y, п.corner.x + ' ' + п.corner.y, a ? a.frames[0].translate : e.style.translate, словом(м.LOG)]; if(имя === 'рядом') o.ведёт = вёл; if(имя === 'в ближний угол') o.ход = [a.frames[1].translate, a.o.duration, a.o.easing]; }
  const м = мир(), п = письма(м), e = п.мини('left', 'bottom'), it = {small: {el: e}}; п.leaveMini(it); const a = м.ходы.at(-1); o.уходит = [it.small, a.frames.map(k => k.translate), e.inert]; await м.ждать(350); o.уходит.push(e.isConnected); out['малый кружок'] = o; });

// ── О. вопрос и меню ──
function вопрос(м, {спокойно = false} = {}){ const {Узел, body, LOG} = м, у = (tag, cls, o, ...дети) => { const e = new Узел(tag, cls, o); e.append(...дети); return e; }, слой = у('div', 'overlay', {w: 400, h: 900}), amt = у('div', '', {w: 400, h: 900}, у('main', 'room', {w: 400}), слой); слой.hidden = true; body.append(amt);
  const т = vm.runInContext("(function(root,reduced,LOG){const $=(s,el=root)=>el.querySelector(s),$$=(s,el=root)=>Array.from(el.querySelectorAll(s)),id='a',esc=x=>x,haptic=(x='чуть')=>LOG.push(['толчок',x]),motion=(el,frames,duration=265,extra={})=>{if(el&&!reduced())return whenSeen(el.animate(frames,{duration,...extra}))},btn=(act,label,text,cls)=>'<button class=\"'+cls+'\" data-action=\"'+act+'\"><span>'+text+'</span></button>',dialog=(name,label,html)=>{const layer=$('.overlay');layer.hidden=false;layer.innerHTML='<section class=\"ask\">'+html+'</section>'};" + D.вопрос + "\n;return {ask,confirm,dropAsk}})", м.ctx)(amt, () => спокойно, LOG);
  // Кнопки — одна под другой: первая с 100 до 150, вторая с 150 до 200.
  const кнопки = () => { const a = слой.querySelectorAll('button'); a.forEach((e, i) => Object.assign(e, {w: 300, h: 50, x: 50, y: 100 + 50 * i})); return a; }, светится = () => слой.querySelectorAll('.on').map(e => e.dataset.action);
  return {...т, слой, amt, кнопки, светится, карточка: () => amt.querySelector('.ask')}; }
часть('вопрос', async () => { const м = мир(), в = вопрос(м), ходы = () => новые(м).map(a => [чей(a), a.o.duration, ...a.frames.map(k => k.opacity ?? k.scale)]); в.ask({title: 'Убрать?', text: 'Совсем', keys: [['del', 'Убрать', 'bad'], ['close', 'Отмена']]}); const o = {пришёл: ходы(), фокус: [м.корень.activeElement.dataset.action]}; в.ask({title: 'Сохранить?', keys: [['save', 'Сохранить', 'main'], ['close', 'Отмена']]}); o.фокус.push(м.корень.activeElement.dataset.action);
  const ключ = (key, shiftKey = false) => { const e = {key, shiftKey, preventDefault(){ this.отменено = true; }}; в.карточка().onkeydown(e); return м.корень.activeElement.dataset.action + (e.отменено ? '' : '?'); }; o.клавиши = [ключ('Tab'), ключ('ArrowDown'), ключ('ArrowUp'), ключ('Tab', true), ключ('a')]; await м.ждать(500); новые(м);
  в.слой.css.затемнение = '.8'; в.карточка().css.затемнение = '.6'; const к = в.карточка(); в.dropAsk(); const тень = в.amt.querySelector('.askOut'); o.ушёл = [к.parentElement === тень, в.слой.children.length, тень.inert, тень.querySelectorAll('[data-action]').length, ходы()]; await м.ждать(150); const рано = тень.isConnected; await м.ждать(120); o.ушёл.push([рано, тень.isConnected]); в.confirm('Удалить?', 'erase'); o.толчки = м.LOG.filter(x => x[0] === 'толчок').map(x => x[1]);
  const м2 = мир(), в2 = вопрос(м2, {спокойно: true}); в2.ask({text: 'Да?', keys: [['yes', 'Да', 'main']]}); в2.dropAsk(); o.спокойно = [м2.ходы.length, !!в2.amt.querySelector('.askOut')]; out['вопрос'] = o; });
часть('вид вопроса', async () => { const o = {}; for(const [имя, обои, карта, ширина] of [['ночной чат', 'default'], ['дневной чат', 'default-day'], ['карточка над дневным', 'default-day', 'groupProfile', 400], ['профиль над дневным', 'default-day', 'profileScreen', 400], ['звонок над дневным', 'default-day', 'callProfile', 400], ['карточка закрыта', 'default-day', 'groupProfile', 0]]){ const м = мир(), в = вопрос(м), main = в.amt.querySelector('main'); main.dataset.wallpaper = обои; if(карта) в.amt.append(new м.Узел('div', карта, {w: ширина, h: 900})); в.ask({text: 'Да?', keys: [['yes', 'Да', 'main']]}); o[имя] = в.карточка().classList.contains('askDay'); } out['вид вопроса'] = o; });
часть('палец по вопросу', async () => { const o = {}; for(const [имя, путь, конец = 'pointerup'] of [['повёл на вторую', [[200, 175]]], ['увёл мимо', [[200, 175], [200, 400]]], ['чуть сдвинул', [[205, 128]]], ['отняли', [[200, 175]], 'pointercancel']]){ const м = мир(), в = вопрос(м); в.ask({title: 'Убрать?', keys: [['del', 'Убрать', 'bad'], ['close', 'Отмена']]}); const [первая, вторая] = в.кнопки(), карточка = в.карточка(); м.LOG.length = 0; карточка.onpointerdown({pointerId: 1, button: 0, clientX: 200, clientY: 125}); const горит = [в.светится()];
    for(const [x, y] of путь){ м.окно.послать('pointermove', {clientX: x, clientY: y}); горит.push(в.светится()); } м.окно.послать('pointermove', {pointerId: 2, clientX: 200, clientY: 125}); const чужой = в.светится().join() === горит.at(-1).join(); м.окно.послать(конец, {clientX: путь.at(-1)[0], clientY: путь.at(-1)[1]}); const своё = м.окно.послать('click', {detail: 1}); await м.ждать(420); const потом = м.окно.послать('click', {detail: 1});
    o[имя] = [горит, чужой, м.LOG.map(x => x[0] === 'нажато' ? 'нажата ' + (x[1] === 'bad' ? 'первая' : 'вторая') : x[0]), в.светится(), !!своё.стоп, !!потом.стоп]; } out['палец по вопросу'] = o; });
// Меню над сообщением: само сообщение сейчас на 300, а его место в чате — на 400.
function менюНад(м, {спокойно = false, печатали = false} = {}){ const {Узел, body, LOG} = м, у = (tag, cls, o, ...дети) => { const e = new Узел(tag, cls, o); e.append(...дети); return e; }, сообщение = у('div', 'bub', {w: 200, h: 60, x: 100, y: 300}), полоса = у('div', 'mmStrip', {w: 300, h: 46, x: 50, y: 240}, у('i', 'mmBar'), у('div', 'mmSet', {}, у('button', ''))), список = у('div', 'mmRows', {w: 250, h: 200, x: 100, y: 370}), сцена = у('section', 'msgMenu', {w: 400, h: 900}, у('div', 'mmVeil', {css: {opacity: '.9'}}), сообщение, полоса, список), строка = у('div', 'line', {h: 60}), поле = у('textarea', 'entry'), amt = у('div', '', {w: 400, h: 900}, у('div', 'feed', {h: 700}, строка), поле, сцена); body.append(amt);
  const место = {left: 100, top: 400}, t0 = м.время(), когда = () => Math.round(м.время() - t0), it = {scene: сцена, opt: список, strip: полоса, body: сообщение, row: строка, height: 60, typing: печатали, lift: {slot: () => ({...место}), home: () => LOG.push(['дома', когда()])}}; сцена.finish = () => LOG.push(['кончено', когда()]);
  const т = vm.runInContext("(function(root,reduced,it){const $=(s,el=root)=>el.querySelector(s),$$=(s,el=root)=>Array.from(el.querySelectorAll(s)),motion=(el,frames,duration=265,extra={})=>{if(el&&!reduced())return whenSeen(el.animate(frames,{duration,...extra}))};let menu=it,menuExit='',destroyed=false;" + D.уход_меню + "\n;return {seatMenu,farewell,закрыть(как){menuExit=как;shutMenu();return [menu,menuExit]}}})", м.ctx)(amt, () => спокойно, it);
  return {...т, it, место, поле, сообщение, список, сцена, полёт: () => м.ходы.find(a => a.el === сообщение)}; }
// Строки меню: первая с 380 до 424, вторая до 468. Нажатие, которое браузер шлёт вдогонку, приходит, когда меню уже нет.
часть('палец по меню', async () => { const o = {}; for(const [имя, путь, конец = 'pointerup'] of [['нажал', []], ['повёл на вторую', [[200, 440]]], ['увёл мимо', [[200, 440], [200, 800]]], ['отняли', [[200, 440]], 'pointercancel']]){ const м = мир(), {Узел, LOG} = м, плашка = new Узел('i', 'mmMark'), строки = ['раз', 'два'].map((c, i) => new Узел('button', 'mmRow ' + c, {w: 250, h: 44, x: 100, y: 380 + 44 * i})), список = new Узел('div', 'mmRows', {w: 250, h: 88}), полоса = new Узел('div', 'mmStrip'), сцена = new Узел('section', 'msgMenu', {w: 400, h: 900}); список.append(...строки); сцена.append(плашка, список, полоса); м.body.append(сцена);
    const т = vm.runInContext("(function(root,it,LOG){const $=(s,el=root)=>el.querySelector(s),$$=(s,el=root)=>Array.from(el.querySelectorAll(s)),haptic=()=>LOG.push(['толчок']);let menu=it;" + D.палец_меню + "\n;return {followFinger}})", м.ctx)(м.body, {scene: сцена, opt: список, strip: полоса}, LOG), где = {clientX: 200, clientY: 400};
    т.followFinger(1, где); const видно = [плашка.style.opacity]; for(const [x, y] of путь){ м.окно.послать('pointermove', {clientX: x, clientY: y}); видно.push(плашка.style.opacity); } const [x, y] = путь.at(-1) || [200, 400]; м.окно.послать(конец, {clientX: x, clientY: y}); сцена.remove();
    const вдогонку = м.окно.послать('click', {detail: 1}), ключом = м.окно.послать('click', {detail: 0}); if(имя === 'нажал') м.окно.послать('pointerdown'); else await м.ждать(420); const потом = м.окно.послать('click', {detail: 1});
    o[имя] = [видно.map(Number), LOG.map(x => x[0] === 'нажато' ? x[1].split(' ')[1] : x[0]), !!вдогонку.стоп && !!вдогонку.отменено, !!ключом.стоп, !!потом.стоп]; } out['палец по меню'] = o; });
часть('меню закрыли', async () => { const o = {}; for(const как of ['', 'respond', 'edit', 'pick', 'react', 'forward', 'erase']){ const м = мир(), с = менюНад(м, {печатали: true}), забыто = с.закрыть(как), фон = м.ходы.find(x => x.el.className === 'mmVeil'); await м.ждать(900); const a = с.полёт(); o[как || 'мимо'] = [a && a.frames.at(-1).transform ? [a.o.duration, a.o.delay, a.o.easing, a.frames.at(-1).transform] : a ? [a.o.duration, 'проступает'] : null, м.корень.activeElement === с.поле, м.LOG.filter(x => x[0] !== 'толчок').map(x => x[0]), фон.o.duration]; if(!как) o.забыто = [...забыто, фон.frames.map(k => k.opacity)]; if(как === 'forward') o.сцена = с.сцена.isConnected; if(!как) o.осталось = с.сцена.children.filter(e => e.style.display !== 'none').map(e => e.className); }
  const м = мир(), с = менюНад(м); с.закрыть(''); o.не_печатали = м.корень.activeElement === с.поле; const м2 = мир(), с2 = менюНад(м2, {спокойно: true}); с2.закрыть('respond'); o.спокойно = [м2.ходы.length, словом(м2.LOG)]; out['меню закрыли'] = o; });
часть('место сдвинулось, пока летит', async () => { const o = {}; { const м = мир(), с = менюНад(м); с.закрыть('respond'); await м.ждать(40); с.место.top = 350; await м.ждать(40); o.до_взлёта = [м.ходы.filter(a => a.el === с.сообщение).length, с.полёт().frames.at(-1).transform]; } { const м = мир(), с = менюНад(м); с.закрыть('respond'); await м.ждать(250); с.место.top = 350; await м.ждать(34); const a = м.ходы.findLast(a => a.el === с.сообщение); o.в_пути = [м.ходы.filter(a => a.el === с.сообщение).length, с.полёт().frames.at(-1).transform, a.frames.at(-1).translate, a.o.duration > 150 && a.o.duration < 300]; }
  { const м = мир(), с = менюНад(м); с.закрыть('respond'); await м.ждать(60); с.it.row.remove(); await м.ждать(40); o.строки_нет = словом(м.LOG); } out['место сдвинулось, пока летит'] = o; });
часть('удалённое улетает', async () => { const м = мир(), с = менюНад(м), {сообщение} = с, п = с.farewell(с.it), лист = new м.Узел('canvas'); const полёт = п.fly({sheet: лист, box: {left: 95, top: 290, width: 210, height: 80}}), a = м.ходы.at(-1); out['удалённое улетает'] = {путь: [п.x, п.y], снимок: [лист.className, лист.parentElement === с.сцена, лист.style.left, лист.style.top, лист.style.width], дома: словом(м.LOG), ход: [a.el === лист, a.o.duration, a.frames.at(-1).transform], обещание: typeof полёт.then}; });
часть('где встать меню', async () => { const м = мир(), {seatMenu} = менюНад(м), место = (y, height = 60, own = false) => { const s = seatMenu({w: 400, h: 900, top: 50, bottom: 34, b: {left: own ? 188 : 12, right: own ? 388 : 212, top: y, height}, own, menu: {w: 250, h: 300}, bar: 340}); return [s.y, s.rest, s.menu.x, s.menu.y, s.strip.x, s.strip.y]; }; out['где встать меню'] = {хватает: место(200), своё: место(200, 60, true), внизу: место(800), вверху: место(20), высокое: место(200, 900)}; });

// ── П. фото во весь экран ──
// Чат 400×900, снимки 800×600 лежат в нём пузырями 200×150, один под другим. Место пузыря считается вместе с глубиной, в которую отошла лента.
function фото(м, {сколько = 5, открыть = 1, альбом = [], подписи = {}, обрезан = [], может, битые = [], сбой, спокойно = false, мера = [800, 600]} = {}){ const {ctx, LOG, Узел} = м, у = (tag, cls, o, ...дети) => { const e = new Узел(tag, cls, o); e.append(...дети); return e; }, конец = new AbortController();
  const лента = у('div', 'feed', {w: 400, h: 900}), воздух = у('div', 'roomAir', {w: 400, h: 900}), layout = у('div', 'layout', {w: 400, h: 900}, у('main', 'room', {w: 400, h: 900}, лента, воздух)), stage = у('div', '', {w: 400, h: 900}), меню = [], клавиши = [], грузим = [], пузыри = new Map(); м.body.append(layout, stage); лента.scrollLeft = воздух.scrollLeft = 0; Узел.prototype.insertAdjacentHTML = function(_, html){ const t = new Узел('div'); t.innerHTML = html; this.append(...t.children); };
  const глубже = e => { e.getBoundingClientRect = () => { const b = Узел.prototype.getBoundingClientRect.call(e), k = +лента.style.scale || 1, x = v => 200 + (v - 200) * k, y = v => 450 + (v - 450) * k; return {left: x(b.left), right: x(b.right), top: y(b.top), bottom: y(b.bottom), width: b.width * k, height: b.height * k}; }; return e; };
  const пузырь = i => { const h = обрезан.includes(i) ? 200 : 150, img = глубже(Object.assign(у('img', '', {w: 200, h}), {naturalWidth: мера[0], naturalHeight: мера[1], complete: true, currentSrc: 'чат:' + i, src: 'чат:' + i})), время = у('time', '', {}), ряд = у('div', 'line', {w: 400, h, y: 60 + 160 * (i - 1)}, глубже(у('div', 'bub over', {w: 200, h, x: 12, css: {overflowX: 'hidden', borderTopLeftRadius: '18px', borderTopRightRadius: '18px', borderBottomRightRadius: '18px', borderBottomLeftRadius: '6px'}}, глубже(у('div', 'media', {w: 200, h}, img)), время))); пузыри.set(i, img); return ряд; };
  лента.append(...Array.from({length: сколько}, (_, i) => пузырь(i + 1))); const снимок = i => ({id: i, file: {id: 'ф' + i, name: 'ф' + i + '.jpg'}, name: i % 2 ? 'Жанна' : 'Вы', ts: new Date(2027, 0, 2, 12, i).getTime(), caption: подписи[i] || '', album: альбом.includes(i) ? 'общий' : ''}), все = Array.from({length: сколько}, (_, i) => снимок(i + 1));
  ctx.FEEL = k => { LOG.push(['отклик', k]); };
  ctx.Image = class extends Узел { constructor(){ super('img'); this.naturalWidth = this.naturalHeight = 0; } async decode(){ if(битые.includes(this.src)) throw Error('битый'); [this.naturalWidth, this.naturalHeight] = мера; this.complete = true; } };
  ctx.DOMMatrix = class { constructor(s){ const [, x = 0, y = 0] = /translate\((-?[\d.]+)px,(-?[\d.]+)px\)/.exec(s) || []; this.a = +(/scale\(([\d.]+)\)/.exec(s) || [0, 1])[1]; this.e = +x; this.f = +y; } };
  const создать = м.document.createElement; м.document.createElement = tag => { const e = создать(tag); if(tag === 'canvas') e.getContext = () => ({drawImage: pic => { e.с = pic.src; }});
    // Рамка снимка стоит по своим размерам и едет вместе с листом снимков.
    e.getBoundingClientRect = () => { if(!e.classList.contains('pvFrame')) return Узел.prototype.getBoundingClientRect.call(e); const [left, top, width, height] = ['left', 'top', 'width', 'height'].map(k => parseFloat(e.style[k])), dy = parseFloat((t.deck?.style.translate || '0 0').split(' ')[1]) || 0; return {left, top: top + dy, width, height, right: left + width, bottom: top + dy + height}; }; return e; }; м.document.addEventListener = (t, f, o) => { клавиши.push(f); o.signal.addEventListener('abort', () => { клавиши.splice(клавиши.indexOf(f), 1); }); };
  const {wirePhotoViewer, viewRibbon, viewDate, VIEW} = vm.runInContext(D.просмотр + '\n;({wirePhotoViewer,viewRibbon,viewDate,VIEW})', ctx);
  const v = wirePhotoViewer({signal: конец.signal, icon: n => '[' + n + ']', motion: (el, frames, duration = 265, как = {}) => спокойно ? undefined : ctx.whenSeen(el.animate(frames, {duration, easing: 'пакета', ...как})), reduced: () => спокойно, seat: item => пузыри.get(item.id) || null, home: () => воздух, area: () => лента, behind: () => лента,
    load: async item => { грузим.push(item.id); return 'файл:' + item.id; }, save: async item => { if(сбой) throw сбой; LOG.push(['сохранить', item.id]); }, can: item => может ? может(item) : {find: true, reply: true, forward: true, erase: [['eraseAll', 'Удалить у всех'], ['eraseMine', 'Удалить у меня']]}, act: (name, ids) => { LOG.push([name, ids]); },
    grow: plan => { const it = {isOpen: true, shut(act){ if(!it.isOpen) return; it.isOpen = false; if(act) plan.pick(act); }}; меню.push({key: plan.key.dataset.pv, label: plan.label, строки: [...plan.rows.matchAll(/data-row="(\w+)".*?<span>(.*?)<\/span>/g)].map(x => x[1] + ' · ' + x[2]), выбрать: act => it.shut(act), it}); return it; }, leave: () => { LOG.push(['полетел обратно']); }, close: () => { LOG.push(['просмотра нет']); }});
  const $ = s => stage.querySelector(s), t = {м, v, LOG, лента, воздух, stage, пузыри, все, меню, клавиши, грузим, $, viewRibbon, viewDate, VIEW, конец, снимок, пузырь, у};
  t.открыть = async (i = открыть) => { v.open({stage, items: все, index: i}); const deck = t.deck = $('.pvDeck'); if(!deck) return; t.лист = 0; deck.scrollTo = o => { LOG.push(['листать', o.left / 440, o.behavior]); deck.scrollLeft = o.left; if(o.behavior === 'smooth') deck.послать('scroll'); }; await миг(); };
  t.номер = () => Math.round(t.deck.scrollLeft / 440); t.рамка = () => t.deck.children[t.номер()]?.querySelector('.pvFrame') || new Узел('div'); t.долетел = async () => { await м.ждать(700); новые(м); LOG.length = 0; };
  // Что поехало: кто, что меняется, откуда и докуда, сколько, кривая. Пружина ленты — по своим отрезкам.
  t.поехало = () => новые(м).map(a => { const f = a.frames, что = Object.keys(f[0]).filter(k => k !== 'offset' && k !== 'easing'); return [чей(a), что.join(), что.map(k => f[0][k]).join(), что.map(k => f.at(-1)[k]).join(), a.o.duration, f.length === 4 && f[1].offset === .12 ? 'пружина' : a.o.easing === VIEW.ease ? 'телеграма' : a.o.easing, a.o.fill || '']; });
  t.вокруг = ходы => [...new Set(ходы.filter(x => /pv(Key|Pill|Words|Edge|Tag|Note)/.test(x[0])).map(x => x.slice(1, 6).join(' ')))]; t.само = ходы => ходы.filter(x => !/pv(Key|Pill|Words|Edge|Tag|Note)/.test(x[0]));
  let когда = 0; const палец = (type, x, y, через = 20, о = {}) => t.deck.послать(type, {clientX: x, clientY: y, timeStamp: когда += через, ...о}); t.палец = палец;
  t.тянуть = (ys, через = 20) => { палец('pointerdown', 200, 450, 500); for(const y of ys) палец('pointermove', 200, 450 + y, через); }; t.отпустить = (y, через = 20, type = 'pointerup') => палец(type, 200, 450 + y, через); t.тык = (x, y, через = 500) => { палец('pointerdown', x, y, через); палец('pointerup', x, y, 30); };
  t.чат = () => +(+(лента.style.scale || 1)).toFixed(4); t.вид = () => ({чёрный: +круг(+($('.pvShade').style.opacity || 1)), кнопки: +круг(+($('.pvViewer').style.getPropertyValue('--pv-on') || 1)), снимок: t.deck.style.translate || '', чат: t.чат()}); t.нажать = async pv => { $('.pv' + pv).послать('click'); await миг(); await м.кадр(); };
  t.пусто = () => [...пузыри].filter(([, img]) => img.closest('.media').classList.contains('pvAway')).map(([i, img]) => i + (img.closest('.bub').classList.contains('pvGone') ? ' без времени' : '')); t.видно = () => [t.номер() + 1, $('.pvTag').textContent, $('.pvPill b').textContent, t.deck.children.map(x => x.children.length).join('')]; return t; }
часть('фото открыли', async () => { const м = мир({полёт: true}), ф = фото(м, {подписи: {2: 'У входа'}}); await ф.открыть(); const o = {сразу: [ф.v.active(), ф.$('.pvViewer').classList.contains('isEarly'), ф.$('.pvPill b').textContent, ф.пусто(), ф.видно()[3]], поехало: ф.поехало(), копия: ['left', 'top', 'width', 'height', 'borderRadius'].map(k => ф.$('.pvTwin') === null && ф.воздух.querySelector('.pvTwin').style[k]), чат: ф.чат()};
  await м.ждать(90); o.кнопки = [ф.$('.pvViewer').classList.contains('isEarly'), ф.$('.pvPill b').textContent, ф.$('.pvPill small').textContent, ф.$('.pvWords').textContent, [...new Set(ф.поехало().filter(x => x[1] === 'opacity').map(x => x[0] + ' ' + x[4] + ' ' + x[5]))]]; await м.ждать(150); o.летит = [ф.видно()[3], ф.deck.children[1].querySelector('.pvSlide').classList.contains('isReady')]; await м.ждать(250); o.сел = [ф.видно(), ф.deck.children[1].querySelector('.pvSlide').classList.contains('isReady'), ф.воздух.querySelector('.pvTwin').classList.contains('isOut'), ф.грузим];
  const к = фото(мир({полёт: true}), {обрезан: [2]}); await к.открыть(); o.обрезанный = к.поехало().filter(x => x[0] === 'pvFrame' && x[1] !== 'opacity').map(x => x.slice(1, 5)); const з = фото(мир({полёт: true}), {сколько: 9}); await з.открыть(8); o['пузыря не видно'] = з.поехало().map(x => x.slice(0, 6)); out['фото открыли'] = o; });
часть('фото: клавиатура', async () => { const o = {}; for(const [имя, спокойно, раньше] of [['писали', false], ['меньше движения', true], ['закрыли сразу', false, 'сразу'], ['закрыли, едва встали кнопки', false, 'кнопки']]){ const м = мир({полёт: true, спокойно}), ф = фото(м, {спокойно}), поле = ф.у('div', 'entry'), ход = []; поле.focus(); const у_кого = () => { const e = м.корень.activeElement; return e === поле ? 'поле' : e?.classList?.contains('pvViewer') ? 'фото' : 'никто'; }, вид = () => у_кого() + (ф.$('.pvViewer')?.classList.contains('isEarly') ? ' · кнопок нет' : '');
    await ф.открыть(); ход.push(вид()); let когда = раньше; if(когда === 'сразу') ф.v.dismiss(); for(let i = 0; i < 12; i++){ await м.ждать(5); if(ход.at(-1) !== вид()) ход.push(вид()); if(когда === 'кнопки' && !ф.$('.pvViewer').classList.contains('isEarly')){ когда = ''; ф.v.dismiss(); } } o[имя] = ход; } out['фото: клавиатура'] = o; });
часть('фото ведут вниз', async () => { const o = {}; { const м = мир({полёт: true}), ф = фото(м); await ф.открыть(); await ф.долетел(); ф.тянуть([10, 10]); const виды = {}; for(const y of [35, 60, 85, 160, 250]){ ф.палец('pointermove', 200, 450 + y); виды[y - 10] = ф.вид(); } o.ведут = виды; }
  for(const [имя, ys, y, через, type, темп] of [['рано', [10, 60], 60, 300], ['не спеша', [10, 40, 70], 70, 20, 'pointerup', 60], ['четверть', [10, 100, 236], 236, 300], ['бросил', [10, 40, 70], 100, 20], ['вверх', [-10, -60, -250], -250, 300], ['бросил, но остановился', [10, 40, 90], 90, 200], ['сорвалось', [10, 100, 260], 260, 300, 'pointercancel'], ['вбок', [], 0, 20]]){ const м = мир({полёт: true}), ф = фото(м); await ф.открыть(); await ф.долетел(); ф.тянуть(ys, темп); ф.отпустить(y, через, type); o[имя] = ф.v.active() ? 'остался' : 'ушёл'; }
  { const м = мир({полёт: true}), ф = фото(м); await ф.открыть(); await ф.долетел(); ф.тянуть([10, 50]); ф.отпустить(50, 300); const ходы = ф.поехало(); o.вернулся = {вид: ф.вид(), ходы: ф.само(ходы), вокруг: ф.вокруг(ходы).map(x => x.replace(/0\.1999+\d/, '.2')), середина: (м.ходы.filter(a => a.o.id === 'pv-back' && a.el === ф.deck)[0]?.frames || []).map(f => круг(parseFloat(f.translate.split(' ')[1])))};
    await м.ждать(100); ф.deck.css.translate = '0px 20px'; ф.палец('pointerdown', 200, 450, 500); o.поймали = [ф.вид().снимок, м.ходы.filter(a => a.o.id === 'pv-back' && a.playState === 'running').length]; } out['фото ведут вниз'] = o; });
часть('фото закрыли', async () => { const o = {}; const пузыри = ф => [ф.пусто(), ф.чат(), !!ф.воздух.querySelector('.pvTwin')];
  { const м = мир({полёт: true}), ф = фото(м); await ф.открыть(); await ф.долетел(); ф.$('.pvBack').послать('pointerdown', {clientX: 30, clientY: 80}); ф.$('.pvBack').послать('click'); const сразу = [ф.v.active(), словом(ф.LOG), ф.$('.pvViewer') !== null, ф.чат()]; const ходы = ф.поехало(); await м.ждать(240); const летит = пузыри(ф); await м.ждать(60); o.кнопкой = {сразу, ходы: ф.само(ходы), вокруг: ф.вокруг(ходы), летит, сел: [...пузыри(ф), словом(ф.LOG), ф.$('.pvViewer') === null, ф.клавиши.length]}; }
  { const м = мир({полёт: true}), ф = фото(м); await ф.открыть(); await ф.долетел(); ф.тянуть([10, 60, 120]); ф.поехало(); ф.отпустить(170, 20); o.смахнули = ф.само(ф.поехало()); }
  for(const [имя, как, сперва] of [['пузырь уехал за край', {}, ф => { ф.пузыри.get(2).closest('.line').y = 1200; }], ['пузыря уже нет', {}, ф => { ф.пузыри.get(2).closest('.line').remove(); }], ['в чат незачем', {isAway: true}, () => {}]]){ const м = мир({полёт: true}), ф = фото(м); await ф.открыть(); await ф.долетел(); сперва(ф); ф.v.dismiss(как); o[имя] = [ф.поехало().filter(x => /pvDeck|feed|pvShade|pvTwin|pvFrame/.test(x[0])), ф.чат(), ф.пусто()]; await м.ждать(300); o[имя].push(словом(ф.LOG)); }
  { const м = мир({полёт: true}), ф = фото(м); await ф.открыть(); await ф.долетел(); ф.пузыри.get(2).closest('.line').y = 1200; ф.тянуть([10, 60]); ф.отпустить(130, 20); o['смахнули, а пузыря не видно'] = ф.поехало().filter(x => x[0] === 'pvDeck').map(x => x.slice(1, 6)); }
  { const м = мир({полёт: true}), ф = фото(м); await ф.открыть(); await ф.долетел(); ф.конец.abort(); o['раздел закрыли'] = [пузыри(ф), словом(ф.LOG), ф.v.active()]; } out['фото закрыли'] = o; });
часть('фото листают', async () => { const м = мир({полёт: true}), ф = фото(м, {сколько: 7, альбом: [3, 4, 5]}), {deck} = (await ф.открыть(), ф), o = {}; await ф.долетел(); const ехать = x => { deck.scrollLeft = x * 440; deck.послать('scroll'); };
  ехать(1.3); o.чуть = [ф.видно(), ф.пусто(), ф.$('.pvTag').classList.contains('isOn'), !!ф.$('.pvRail')]; ехать(1.6); o['за половину'] = [ф.видно(), ф.пусто(), !!ф.$('.pvRail')]; ехать(2); await м.ждать(1900); const ещё = ф.$('.pvTag').classList.contains('isOn'); await м.ждать(200); o.счёт = [ещё, ф.$('.pvTag').classList.contains('isOn')];
  ехать(4); ехать(5); o.дальше = [ф.видно()[3], !!deck.children[1].children.length]; await м.ждать(300); o['лента ушла'] = !!ф.$('.pvRail'); await ф.нажать('Prev'); o.кнопкой = [ф.LOG.splice(0), ф.видно()[0], ф.$('.pvPrev').hidden, ф.$('.pvNext').hidden]; ехать(0); o.первый = [ф.$('.pvPrev').hidden, ф.$('.pvNext').hidden]; ехать(6); o.последний = [ф.$('.pvPrev').hidden, ф.$('.pvNext').hidden];
  for(const f of ф.клавиши.slice()) f({key: 'ArrowLeft', preventDefault(){}, stopPropagation(){}}); o.стрелкой = ф.видно()[0]; out['фото листают'] = o; });
часть('фото: касания', async () => { const o = {}, стол = async (опции) => { const ф = фото(мир({полёт: true}), опции); await ф.открыть(); await ф.долетел(); return ф; }, масштаб = ф => ф.рамка().style.transform || '';
  { const ф = await стол(), пусто = () => ф.$('.pvViewer').classList.contains('isBare'), ряд = []; ф.тык(200, 450); await ф.м.ждать(150); ряд.push(пусто()); await ф.м.ждать(20); ряд.push(пусто(), ф.$('.pvTop').inert); ф.тык(200, 450); await ф.м.ждать(200); ряд.push(пусто()); ф.тык(30, 450); ф.тык(380, 450); await ф.м.ждать(400); ряд.push(пусто()); o.одно = ряд; }
  { const ф = await стол(); ф.тык(300, 500); ф.тык(304, 503, 120); const едет = ф.поехало().filter(x => x[0] === 'pvFrame'); await ф.м.ждать(400); const встал = [масштаб(ф), ф.$('.pvViewer').classList.contains('isBare'), ф.deck.classList.contains('isNear'), ф.deck.children[1].querySelector('.pvBox').classList.contains('isRolled')]; ф.тянуть([10, 90]); const вниз = ф.вид().снимок; ф.отпустить(200, 20); ф.тык(200, 450); ф.тык(200, 450, 100); await ф.м.ждать(400); o.двойное = {едет, встал, вниз, обратно: [масштаб(ф), ф.deck.classList.contains('isNear')]}; }
  for(const [имя, мера] of [['высокий', [600, 1200]], ['широкий', [1600, 300]]]){ const ф = await стол({мера}); ф.тык(200, 450); ф.тык(200, 450, 120); await ф.м.ждать(400); o['двойное, ' + имя] = масштаб(ф); }
  { const ф = await стол(), п = (type, id, x, y) => ф.палец(type, x, y, 20, {pointerId: id}); п('pointerdown', 1, 150, 450); п('pointerdown', 2, 250, 450); п('pointermove', 2, 350, 450); const вдвое = масштаб(ф); п('pointermove', 2, 180, 450); const мало = масштаб(ф); п('pointermove', 2, 1150, 450); const много = масштаб(ф); п('pointerup', 2, 1150, 450); п('pointerup', 1, 150, 450); ф.поехало(); await ф.м.ждать(300); o.щипком = [вдвое, мало, много, масштаб(ф), ф.v.active()]; }
  { const ф = await стол(), п = (type, id, x, y) => ф.палец(type, x, y, 20, {pointerId: id}); п('pointerdown', 1, 150, 450); п('pointerdown', 2, 250, 450); п('pointermove', 2, 180, 450); п('pointerup', 2, 180, 450); п('pointerup', 1, 150, 450); await ф.м.ждать(300); o['щипком меньше целого'] = [масштаб(ф), ф.deck.classList.contains('isNear'), ф.v.active()]; } out['фото: касания'] = o; });
часть('фото: кнопки', async () => { const o = {}, стол = async (опции, i) => { const ф = фото(мир({полёт: true}), опции); await ф.открыть(i); await ф.долетел(); return ф; };
  { const ф = await стол(); await ф.нажать('More'); o.меню = [ф.меню[0].key, ф.меню[0].строки]; ф.меню[0].выбрать('reply'); await ф.нажать('Pill'); o.действия = ф.LOG.splice(0); await ф.нажать('More'); ф.меню[1].выбрать('save'); await миг(); o.сохранить = ф.LOG.splice(0); await ф.нажать('More'); await ф.нажать('More'); o['меню одно'] = ф.меню.length; ф.v.back(); o['назад при меню'] = [ф.меню.at(-1).it.isOpen, ф.v.active()]; ф.v.back(); o['и ещё раз'] = ф.v.active(); }
  for(const [имя, опции] of [['один', {}], ['из альбома', {альбом: [2, 3, 4]}]]){ const ф = await стол(опции); await ф.нажать('Erase'); await миг(); await ф.м.кадр(); const первое = ф.меню.at(-1)?.строки; if(имя === 'из альбома'){ ф.меню.at(-1).выбрать('all'); await ф.м.кадр(); await ф.м.кадр(); } const второе = ф.меню.at(-1)?.строки; ф.меню.at(-1).выбрать('eraseAll'); o['корзина, ' + имя] = [первое, второе, ф.LOG.splice(0)]; await ф.нажать('Forward'); if(имя === 'из альбома'){ const спросили = ф.меню.at(-1).строки; ф.меню.at(-1).выбрать('one'); await ф.м.кадр(); await ф.м.кадр(); o['переслать, ' + имя] = [спросили, ф.LOG.splice(0)]; } else o['переслать, ' + имя] = ф.LOG.splice(0); }
  { const ф = await стол({может: () => ({find: false})}); o.нельзя = [ф.$('.pvForward').hidden, ф.$('.pvErase').hidden, ф.$('.pvPill').disabled]; await ф.нажать('More'); o['нельзя: меню'] = ф.меню[0].строки; }
  for(const [имя, сбой] of [['не вышло', Error('Failed to fetch')], ['не вышло, и сказано чем', Error('Файл удалён')]]){ const ф = await стол({сбой}); await ф.нажать('More'); ф.меню[0].выбрать('save'); await миг(); await миг(); const note = ф.$('.pvNote'), сразу = [note.textContent, note.classList.contains('isOn'), ...ф.LOG.splice(0).flat()]; await ф.м.ждать(2700); o[имя] = [...сразу, note.classList.contains('isOn')]; }
  { const ф = фото(мир({полёт: true}), {сколько: 9, битые: ['чат:9', 'файл:9']}); await ф.открыть(8); await ф.долетел(); const ещё = ф.$('.pvRetry'); o['не загрузилось'] = [!!ещё, ф.грузим.slice()]; ещё.послать('click'); await ф.м.ждать(50); o['ещё раз'] = ф.грузим.slice(); }
  { const ф = фото(мир({полёт: true}), {битые: ['чат:2']}); await ф.открыть(); await ф.долетел(); o['адрес из чата умер'] = [ф.грузим.slice(0, 1), ф.deck.children[1].querySelector('.pvSlide').classList.contains('isReady')]; } out['фото: кнопки'] = o; });
часть('фото: лента альбома и подпись', async () => { const м = мир({полёт: true}), ф = фото(м, {альбом: [2, 3, 4], подписи: {2: 'Первая', 3: 'Вторая', 4: 'Вторая'}}), o = {}; o.ряд = ф.viewRibbon([40, 40, 40], 1).map(x => [круг(x.x), круг(x.w)]); o.между = ф.viewRibbon([40, 40, 40], .5).map(x => [круг(x.x), круг(x.w)]); o.пальцем = ф.viewRibbon([40, 40, 40], 1, true).map(x => [круг(x.x), круг(x.w)]);
  await ф.открыть(); await ф.долетел(); const ячейки = () => ф.$('.pvRail').children.map(x => x.getAttribute('aria-current')).join(); o.открыт = [ячейки(), ф.$('.pvViewer').classList.contains('hasRail')]; ф.$('.pvRail').children[2].послать('click', {detail: 0}); o.нажали = [ф.видно()[0], ячейки()];
  const слова = () => ф.$('.pvWords').children.map(x => x.textContent + (x.classList.contains('isOld') ? ' уходит' : '')); await м.ждать(500); ф.поехало(); ф.$('.pvRail').children[1].послать('click', {detail: 0}); o['та же подпись'] = [слова(), ф.поехало().filter(x => x[0] === 'p').length]; ф.$('.pvRail').children[0].послать('click', {detail: 0}); o.другая = [слова(), ф.поехало().filter(x => x[0] === 'p' || x[0] === 'isOld').map(x => [x[1], x[4], x[5]])]; await м.ждать(450); o.потом = слова();
  const рельс = ф.$('.pvRail'), п = (type, x) => рельс.послать(type, {clientX: x, clientY: 850}); п('pointerdown', 200); п('pointermove', 190); п('pointermove', 172); o.ведут = [ф.видно()[0], new Set(рельс.children.map(x => x.style.width)).size]; п('pointerup', 172); o.отпустили = [ф.видно()[0], new Set(рельс.children.map(x => x.style.width)).size]; out['фото: лента альбома и подпись'] = o; });
часть('фото: список меняется', async () => { const o = {}, стол = async (i) => { const ф = фото(мир({полёт: true})); await ф.открыть(i); await ф.долетел(); return ф; };
  { const ф = await стол(); ф.v.sync([ф.снимок(0), ...ф.все]); o.прибавилось = [ф.видно(), ф.пусто(), ф.поехало().length]; } { const ф = await стол(); ф.пузыри.get(2).closest('.media').classList.remove('pvAway'); ф.пузыри.get(2).closest('.bub').classList.remove('pvGone'); ф.v.sync(ф.все.slice()); o.перерисовали = ф.пусто(); }
  { const ф = await стол(); ф.v.sync(ф.все.filter(x => x.id !== 2)); o['удалили его'] = [ф.видно(), ф.v.active()]; } { const ф = await стол(4); ф.v.sync(ф.все.filter(x => x.id !== 5)); o['удалили последний'] = [ф.видно(), ф.v.active()]; } { const ф = await стол(); ф.v.sync([]); o['не осталось'] = [ф.v.active(), ф.поехало().filter(x => x[0] === 'pvDeck').map(x => x.slice(1, 5))]; }
  { const ф = await стол(); ф.stage.h = 400; ф.stage.w = 900; ф.$('.pvViewer').w = 900; await ф.м.переверстать(); o.повернули = [ф.рамка().style.width, ф.рамка().style.height, ф.deck.scrollLeft, ф.поехало().filter(x => x[0] === 'pvFrame').map(x => x.slice(1, 5))]; } out['фото: список меняется'] = o; });
часть('фото: меньше движения', async () => { const ф = фото(мир({полёт: true, спокойно: true}), {спокойно: true}); await ф.открыть(); const открыт = [ф.v.active(), ф.$('.pvViewer').classList.contains('isEarly'), ф.чат(), ф.поехало().length]; ф.$('.pvBack').послать('click'); out['фото: меньше движения'] = [открыт, ф.v.active(), словом(ф.LOG), ф.поехало().length];
  const день = (...x) => new Date(2027, 0, ...x), {viewDate} = ф; out['фото: день'] = [viewDate(день(2, 9, 5).getTime(), день(2, 18)), viewDate(день(1, 23, 59).getTime(), день(2, 0, 1)), viewDate(new Date(2026, 11, 31, 23, 59).getTime(), день(2, 0, 1))]; });

// ── Р. собеседник пишет: список и лента ──
const ПРУЖИНА = f => f.length === 4 && f[1].offset === .12 && f[2].offset === .4 ? 'пружина' : 'нет';
function строки(м, {спокойно = false} = {}){ const {Узел, ctx} = м, у = (tag, cls, o, ...дети) => { const e = new Узел(tag, cls, o); e.append(...дети); return e; }, roll = у('div', 'rows', {w: 400, h: 600}), $ = (s, el = roll) => el?.querySelector(s) || null; м.body.append(roll);
  const п = vm.runInContext('(function($,motion,reduced,inboxReel){' + D.строки + '\nreturn {rideRows,rideAt,popCount}})', ctx)($, (el, frames, duration = 265, как = {}) => { if(el && !спокойно) return ctx.whenSeen(el.animate(frames, {duration, easing: 'пакета', ...как})); }, () => спокойно, {roll: {clientHeight: 600}});
  const ряд = (key, {счёт, тихо = false} = {}) => { const место = у('div', 'rowState'); if(тихо) место.append(у('i', 'rowMuted')); if(счёт !== undefined) место.append(у('span', 'rowUnread', {текст: счёт})); const e = у('div', 'swipeRow', {w: 400, h: 80}, место); e.dataset.key = key; return e; };
  const стоят = rows => { roll.replaceChildren(...rows); rows.forEach((e, i) => { e.y = 80 * i; }); return rows; };
  // Был один порядок, стал другой: строки новые, а места прежних известны.
  const сменить = (было, стало, {места = {}, свои = {}} = {}) => { const prev = new Map(), places = new Map(); стоят(было.map(k => ряд(k, свои[k]?.было))).forEach(e => { prev.set(e.dataset.key, e); places.set(e.dataset.key, места[e.dataset.key] ?? п.rideAt(e)); }); const rows = стоят(стало.map(k => ряд(k, свои[k]?.стало))); новые(м); п.rideRows(rows, prev, places); return rows; };
  const едут = () => новые(м).map(a => [a.el.dataset.key || a.el.className || a.el.tag, ...[a.frames[0], a.frames.at(-1)].map(f => f.transform ?? f.opacity), a.o.duration, ПРУЖИНА(a.frames) === 'нет' ? a.o.easing : 'пружина', a.el.classList.contains('isRiding')]); return {п, ряд, стоят, сменить, едут, roll}; }
часть('строка едет', async () => { const o = {}, стол = () => { const м = мир(); return {м, ...строки(м)}; }, АБВГ = ['А', 'Б', 'В', 'Г'];
  { const т = стол(), rows = т.сменить(АБВГ, ['Г', 'А', 'Б', 'В']); o.написали = т.едут(); await т.м.ждать(300); const в_пути = rows[0].classList.contains('isRiding'); await т.м.ждать(200); o.доехала = [в_пути, rows[0].classList.contains('isRiding')]; }
  { const т = стол(); т.сменить(АБВГ, ['Б', 'В', 'А', 'Г']); o.открепили = т.едут(); } { const т = стол(); т.сменить(АБВГ, ['новый', ...АБВГ]); o['новый чат'] = т.едут().slice(0, 2); } { const т = стол(); т.сменить([], АБВГ); o['список только пришёл'] = т.едут().length; } { const т = стол(); т.сменить(АБВГ, ['Г', 'А', 'Б', 'В'], {места: {Г: 4000}}); o.издалека = т.едут()[0].slice(0, 3); }
  { const т = стол(), rows = т.сменить(АБВГ, ['Г', 'А', 'Б', 'В']); await т.м.ждать(100); rows[0].css.transform = 'translateY(150px)'; o['перебили на ходу'] = [т.п.rideAt(rows[0]), т.п.rideAt(rows[3])]; await т.м.ждать(500); o['перебили на ходу'].push(т.п.rideAt(rows[0])); }
  { const м = мир({спокойно: true}), т = строки(м, {спокойно: true}), rows = т.сменить(АБВГ, ['Г', 'А', 'Б', 'В']); await миг(); o.спокойно = [т.едут().length, rows[0].classList.contains('isRiding')]; } out['строка едет'] = o; });
часть('счётчик чата', async () => { const o = {}; for(const [имя, было, стало] of [['появился', {}, {счёт: '1'}], ['появился, чат без звука', {тихо: true}, {счёт: '1', тихо: true}], ['прибавилось', {счёт: '2'}, {счёт: '3'}], ['прибавилось, чат без звука', {счёт: '2', тихо: true}, {счёт: '3', тихо: true}], ['убавилось', {счёт: '3'}, {счёт: '1'}], ['была точка', {счёт: ''}, {счёт: '1'}], ['то же', {счёт: '3'}, {счёт: '3'}], ['прочитали', {счёт: '3'}, {}]]){
    const м = мир(), т = строки(м), [row] = т.сменить(['А'], ['А'], {свои: {А: {было, стало}}}), ходы = новые(м).map(a => [a.el.tag + ' ' + a.el.textContent, a.frames.map(f => f.scale ?? [f.opacity, f.translate].join(' ')).join(' → '), a.frames.map(f => f.offset).filter(Boolean).join(), a.o.duration]), внутри = () => row.querySelectorAll('.rowState>*').map(e => e.className + ' ' + (e.children.length ? '[' + e.children.map(x => x.textContent) + ']' : e.textContent)); const сразу = внутри(); await м.ждать(400); o[имя] = [ходы, сразу, внутри()]; } out['счётчик чата'] = o; });
часть('пришло сообщение', async () => { const o = {}; for(const [имя, {было, место = 680, h = 80, выше = false}] of [['внизу', {было: 760}], ['читают выше', {было: 680}], ['первое в чате', {было: null}], ['длиннее экрана', {было: 680, h: 1200}]]){ const м = мир(), {Узел, ctx} = м, feed = new Узел('div', 'feed', {w: 400, h: 900}), ряд = (mid, y, h) => { const e = new Узел('div', 'line', {w: 400, h, y}); e.dataset.mid = mid; e.append(new Узел('div', 'bub', {w: 200, h})); e.compareDocumentPosition = x => feed.children.indexOf(x) < feed.children.indexOf(e) ? 2 : 4; return e; }; м.body.append(new Узел('main', 'room', {w: 400, h: 900})); м.body.children[0].append(feed);
    feed.append(...(было === null ? [] : [ряд('m1', место - 60, 60)]), ряд('m2', место, h)); ctx.Node = {DOCUMENT_POSITION_PRECEDING: 2};
    vm.runInContext('(function($,$$,motion,liftFeed){' + D.приход + '\nreturn animateAppend})', ctx)((s, el) => el.querySelector(s), (s, el) => el.querySelectorAll(s), (el, frames, duration, как) => ctx.whenSeen(el.animate(frames, {duration, ...как})), () => false)(feed, new Set(было === null ? [] : ['m1']), было, было === null ? undefined : 'm1', null);
    o[имя] = новые(м).map(a => [a.el.dataset.mid, a.o.id, a.frames.map(f => [f.translate, f.opacity].filter(x => x !== undefined).join(' ')), a.o.duration, ПРУЖИНА(a.frames)]); } out['пришло сообщение'] = o; });

// ── С. ответ за всю строку ──
// Переписка 400×900: дата, чужое слева, своё справа, ссылка, включённое голосовое. Палец — настоящими событиями, жест — целиком из пакета с нашими заменами.
function жесты(м, {телефон = true, можно = () => true, играет = false} = {}){
  const {Узел, ctx, LOG, окно} = м, у = (tag, cls, o, ...дети) => { const e = new Узел(tag, cls, o); e.append(...дети); return e; }, строки = {};
  const строка = (mid, y, h, свой, x, w, ...внутри) => { const e = у('div', 'line' + (свой ? ' self' : ''), {w: 372, h, x: 14, y}, у('div', 'bub', {w, h, x, css: {transform: 'none'}}, ...внутри)); e.dataset.mid = mid; строки[mid] = e; return e; };
  const дата = у('div', 'day', {w: 80, h: 24, x: 160, y: 112}), ссылка = у('a', '', {w: 60, h: 20, x: 10, y: 10}), дорожка = у('div', 'rail', {w: 120, h: 20, x: 50, y: 10}), лицо = у('span', 'miniav', {w: 28, h: 28}), реакции = у('div', 'reactions', {w: 90, h: 20, x: 5, y: 35});
  const feed = у('div', 'scroll feed', {w: 400, h: 900}, дата, строка(1, 148, 40, false, 0, 100), строка(2, 195, 40, true, 250, 122), строка(3, 242, 60, false, 34, 160, ссылка, реакции), строка(4, 304, 40, false, 34, 220, у('div', 'letters', {w: 200, h: 40}, дорожка)), строка(5, 346, 60, true, 200, 172, у('button', 'media', {w: 172, h: 60})));
  строки[3].append(лицо); const root = у('div', 'amt', {w: 400, h: 900}, у('main', 'room', {w: 400}, feed)); м.body.append(root); м.document.addEventListener = () => {}; root.hasPointerCapture = () => false; root.releasePointerCapture = () => {};
  const скажи = имя => (...a) => { LOG.push([имя, ...a]); return true; }, стоп = new AbortController();
  const ж = vm.runInContext('(function(){' + D.жесты + '\nreturn wireChatGestures})()', ctx)({root, signal: стоп.signal, icon: () => '', reduced: () => true, haptic: k => LOG.push(['стук', k]), rails: {start: () => false, close: () => false, end(){}, move(){}}, pager: () => null, selectRoom(){}, selectRange: null, allowReply: можно, allowBack: () => true,
    passage: {fits: () => телефон, warm(){}, grab: скажи('назад'), drag(){}, free(){}, back(){}}, letGo: () => false, mayHold: () => false, scrub: {start: () => играет, move: скажи('перемотка'), end(){}}, reply: mid => LOG.push(['ответ', mid]), stopEntry(){}, showList: скажи('список'), options: mid => LOG.push(['меню', mid]), heart: mid => LOG.push(['сердце', mid]), closePanel(){}});
  const кто = (x, y) => { let лучший = root; for(const e of root.потомки()){ const r = e.getBoundingClientRect(); if(x >= r.left && x < r.right && y >= r.top && y < r.bottom) лучший = e; } return лучший; };
  const палец = async (x, y, путь, {отпустить = true, шаг = 16} = {}) => { const где = {pointerType: 'touch', stopImmediatePropagation(){ this.стоп = true; }, cancelable: true}; кто(x, y).послать('pointerdown', {...где, clientX: x, clientY: y}); for(const [dx, dy = 0] of путь){ await м.ждать(шаг); окно.послать('pointermove', {...где, clientX: x + dx, clientY: y + dy}); } const тянут = Object.keys(строки).filter(k => строки[k].classList.contains('tugging')).map(Number);
    if(отпустить){ const [dx, dy = 0] = путь.at(-1) || [0]; окно.послать('pointerup', {...где, clientX: x + dx, clientY: y + dy}); await м.кадр(); } return тянут; };
  return {ж, root, feed, строки, LOG, палец, кто, было: () => LOG.splice(0).filter(x => x[0] !== 'стук')};
}
const ВЛЕВО = [[-9], [-30], [-70]], ВПРАВО = [[9], [30], [70]];
часть('ответ за всю строку', async () => { const o = {};
  { const т = жесты(мир()); o.где = {}; for(const [имя, x, y] of [['за само чужое', 50, 168], ['справа от чужого', 380, 168], ['у самого края', 398, 168], ['слева от своего', 30, 215], ['за ссылку', 75, 262], ['за реакции', 80, 285], ['за лицо', 20, 250], ['за дорожку', 120, 324], ['за снимок', 300, 376], ['между строками', 200, 191], ['рядом с датой', 30, 124], ['на дате', 200, 124], ['над датой', 200, 60], ['под последней', 200, 500]]){ const тянут = await т.палец(x, y, ВЛЕВО); o.где[имя] = [тянут.join(), т.было().map(x => x.join(' ')).join()]; } }
  { const т = жесты(мир()); o.порог = []; for(const [x, y, путь] of [[380, 168, [[-9], [-44]]], [380, 168, [[-9], [-45]]], [30, 215, [[-9], [-59]]], [30, 215, [[-9], [-60]]], [380, 168, [[-9], [-70], [-20]]]]){ await т.палец(x, y, путь); o.порог.push([т.LOG.filter(x => x[0] === 'стук').map(x => x[1]).join(), т.было().map(x => x.join(' ')).join()]); } }
  { const т = жесты(мир()); o.мимо = {}; await т.палец(380, 168, ВПРАВО); o.мимо.вправо = т.было().map(x => x[0]); o.мимо.вниз = [await т.палец(380, 168, [[-3, 12], [-60, 90]]), т.было()]; }
  for(const [имя, x] of [['держат пустое', 380], ['держат сообщение', 50]]){ const м = мир(), т = жесты(м); await т.палец(x, 168, [], {отпустить: false}); await м.ждать(600); o[имя] = т.было(); }
  { const т = жесты(мир(), {можно: () => false}); o['ответить нельзя'] = [await т.палец(380, 168, ВЛЕВО), т.было()]; }
  { const т = жесты(мир(), {играет: true}); await т.палец(120, 324, ВЛЕВО); o['играет голосовое'] = [...new Set(т.было().map(x => x[0]))]; }
  { const м = мир(), т = жесты(м), где = {pointerType: 'touch', clientX: 50, clientY: 168}; т.кто(50, 168).послать('pointerdown', где); т.строки[1].remove(); for(const dx of [-9, -30, -70]){ await м.ждать(16); м.окно.послать('pointermove', {...где, clientX: 50 + dx}); } м.окно.послать('pointerup', {...где, clientX: -20}); o['сообщение убрали'] = т.было(); }
  for(const [имя, x, deltaX, телефон] of [['тачпад влево', 380, 14, false], ['тачпад вправо', 380, -14, false], ['тачпад вправо по сообщению', 50, -14, false]]){ const м = мир(), т = жесты(м, {телефон}); for(let i = 0; i < 10; i++){ т.кто(x, 168).послать('wheel', {deltaX, deltaY: 0, clientX: x, clientY: 168, cancelable: true}); await м.ждать(16); } await м.ждать(700); o[имя] = т.было().map(x => x.join(' ')); }
  out['ответ за всю строку'] = o; });
(async () => { for(const [имя, f] of ЧАСТИ){ try{ await f(); await миг(); }catch(e){ out[имя] = {сбой: String(e && e.stack || e)}; } } for(const имя in out) try{ JSON.stringify(out[имя]); }catch(e){ out[имя] = {сбой: String(e)}; } out.__беды = БЕДЫ; console.log(JSON.stringify(out)); })();
"""


def читать(путь):
    with open(os.path.join(КОРЕНЬ, путь), encoding="utf-8") as f:
        return f.read()


def из_пакета():
    """Код пакета с нашими заменами — такой, какой уходит в сборку."""
    sys.path.insert(0, os.path.join(КОРЕНЬ, "tools"))
    import build_team_ui as B
    вкладки, чат, жесты, человек, группа = (B.patch(n, B._read(B.PKG / f"{n}.js")) for n in ("hub", "chat", "gestures", "profile", "group-profile"))
    return {"жесты": жесты, "вкладки": кусок(вкладки, " let moving=[]", " function update(unread){"), "нажатие": строка(чат, "  if(destroyed||(busy||sending)&&a!=='undoBack'||!db||passage.bars(node)"),
            "окно": функция(чат, "dialog"), "приход": функция(чат, "animateAppend"), "закрыть": функция(чат, "closeOverlay"), "палец": функция(жесты, "finish"), "ещё": функция(человек, "dismiss"), "ещё_группы": функция(группа, "dismissMenu"),
            "нет_чата": строка(чат, "  if(!r){id=null"), "съехал": функция(жесты, "setMode"), "держим": кусок(жесты, " const isHeld=e=>", "\n listen(") , "край": строка(чат, "function gap()") + "\n" + строка(чат, "function bottom()"),
            "размер": кусок(чат, " let atEnd=true,lastW=0,lastH=0\n", " observer.observe(root)\n")}


def кусок(код, начало, конец=""):
    """От одних слов до других; без конца — до конца файла."""
    i = код.index(начало)
    return код[i:код.index(конец, i) if конец else None]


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
            "ход": имена(л, "Pull"), "кривые": имена(к, "Curve"), "роли": имена(к, "Role"),
            "место": {"поле": bool(re.search(r"\.room>\.feed\{[^}]*padding-top:[^;}]*--road", п["вид"])),
                      "распорка": "#amt .room>.feed::after{content:\"\";order:-1;flex:none;height:var(--road,0px)}" in п["вид"]}}


def исполнить(т):
    связка = "\n".join([строка(т["связка"], "const focusedNode="), кусок(т["связка"], "let setOff=null", "// ── сообщение под пальцем ──"), строка(т["связка"], "const PRESS="), функция(т["связка"], "squeeze"),
                        функция(т["связка"], "openPart"), строка(т["связка"], "let tones=[]"), строка(т["связка"], "function stopTones()"), функция(т["связка"], "flowTones"), функция(т["связка"], "makeRise"),
                        функция(т["связка"], "slideOf"), функция(т["связка"], "riseOf"), строка(т["связка"], "let PEN=null"), функция(т["связка"], "recorderOf"), строка(т["перо"], "const penStill="), функция(т["перо"], "penCurtain")])
    кривая, проезд, отправить = строка(т["реакции"], "const CALM="), кусок(т["буквы"], " const LONG=", " const mailAll="), функция(т["буквы"], "post")
    буквы = "\n".join([кривая, строка(т["буквы"], "const flyTime="), функция(т["буквы"], "foldField"), функция(т["низ"], "trimGone"), строка(т["низ"], "const holdRow="), функция(т["низ"], "seatCaret"), функция(т["буквы"], "letGo"), строка(т["буквы"], "const aloft="),
                       строка(т["буквы"], "let stale="), функция(т["буквы"], "ground"), функция(т["буквы"], "liftFeed")])
    все = lambda где, *кто: "\n".join(функция(т[где], имя) for имя in кто)
    размер = "\n".join([кривая, строка(т["меню"], "const CLEAR="), кусок(т["реакции"], " const still=(x,y)", " function partsOf(row){"), кусок(т["реакции"], " const stopper=(a,then)=>{", " // Сообщение из прежнего вида"), все("реакции", "partsOf", "restage", "grow", "widen"),
                        все("речь", "setTranscript", "stampRoom", "resettle", "reshape"), строка(т["речь"], "const glideTo="), строка(т["кружок"], "const wordsOf="), строка(т["кружок"], "const calmRound="), все("кружок", "swell"),
                        строка(т["кружок"], "const corner="), кусок(т["кружок"], " const awayFrom=el=>{", " // ── перемотка ──")])
    уход = "\n".join([кривая, строка(т["меню"], "const CLEAR="), строка(т["меню"], "const soft="), функция(т["меню"], "seatMenu"), кусок(т["меню"], " const clearing=fn=>")])
    вход = {"коды": {"связка": связка, "сообщение": размер, "уход_меню": уход, "вопрос": кривая + "\n" + функция(т["меню"], "dropClick") + "\n" + т["вопрос"], "палец_меню": все("меню", "followFinger", "dropClick"), "буквы": буквы, "проезд": проезд, "отправить": отправить, "край": т["край"], "жесты": функция(т["связка"], "feelEdge") + "\n" + т["жесты"], "фокус_меню": строка(т["меню"], "  afterSeen(()=>setTimeout(()=>{if(!destroyed"),
                     **{k: т[k] for k in ("просмотр", "строки", "приход", "ход", "переход", "вкладки", "плеер", "складка", "список", "знак", "карточка", "окно", "закрыть", "палец", "ещё", "ещё_группы", "съехал", "держим", "размер")}}, "нажатие": т["нажатие"], "числа": числа(т)}
    r = subprocess.run(["node", "-"], input=f"const ВХОД = {json.dumps(вход)};\n{JS}", capture_output=True, text=True, timeout=180)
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


def по_отрезкам(отрезки, t):
    """Докуда дошло к доле срока t: отрезки с обычными кривыми, как их читает браузер."""
    с, было = 0, 0
    for до, стало, (x1, y1, x2, y2) in отрезки:
        if t <= до:
            x, н, в = (t - с) / (до - с), 0, 1
            дуга = lambda p, a, b: 3 * a * p * (1 - p) ** 2 + 3 * b * p * p * (1 - p) + p ** 3
            for _ in range(40):
                н, в = ((н + в) / 2, в) if дуга((н + в) / 2, x1, x2) < x else (н, (н + в) / 2)
            return было + (стало - было) * дуга((н + в) / 2, y1, y2)
        с, было = до, стало
    return 1


def договор(eq, т, o):
    л = т["лист"]
    наша, его = o["дорога"]["пружины"]["нажали"], [1 - x for x in пружина(л, "press")]
    eq("А1 нажали — дорога страницы и приложения одна, шаг в шаг", (len(наша), max(abs(a - b) for a, b in zip(наша, его)) < 1e-9), (len(его), True))
    наша, его = o["дорога"]["пружины"]["отпустил"], [1 - .5 * x for x in пружина(л, "loose", -4)]
    eq("А2 отпустил палец — та же пружина с отскоком и с той же скорости", (abs(len(наша) - len(его)) < 5, max(abs(a - b) for a, b in list(zip(наша, его))[:-5]) < 1e-9), (True, True))
    eq("А3 ход, кривые и части поля названы в приложении в том же порядке, что и числа страницы", (имена(л, "Pull"), имена(т["подъём"], "Curve"), имена(т["подъём"], "Role")),
       (["hand", "press", "loose", "rest"], ["sent", "came", "fold", "line"], ["glass", "came", "gone", "same", "back", "cue", "text"]))
    темп, отрезки = число(т["подъём"], r"spring = Spring\(speed: ([\d.]+), calm: 1\)"), json.loads(re.sub(r"(?<![\d])\.", "0.", строка(т["связка"], "const SETTLE=").split("=", 1)[1]))
    eq("А2а пружина ленты у страницы — отрезками, у приложения — формулой: ход один", max(abs(по_отрезкам(отрезки, t / 40) - (1 - (1 + темп * t / 100) * math.exp(-темп * t / 100))) for t in range(41)) < .012, True)
    в = т["вид"]
    eq("А4 слои подписаны заранее: лента и подвал — своей меткой, поле — своей, и все стоят", (в.count(",0,0,.007,1,1,0,0,0,var(--lifted,0),1)"), в.count(",0,0,.007,var(--share,1),1,0,0,0,var(--lifted,0),1)"), в.count("var(--fold,matrix3d(1,0,0,0,0,1,0,0,.005,0,1,0,0,0,0,1))"),
        len(re.findall(r"\.compose :is\(\.refSpace,\.ref:not\(\[hidden\]\),\.entry\)\{transform:matrix3d\(1,0,0,0,0,1,0,0,\.005,3,1,0,0,0,0,1\)\}", в))), (1, 1, 1, 1))
    eq("А5 у каждого экрана свой слой, пол и тень стоят на своих местах", [bool(re.search(x, в)) for x in (r"\.layout>:is\(\.room,\.inbox,\.hubDock,\.hubPane,\.groupProfile\),#amt>:is\(\.profileScreen,\.callProfile\)\{will-change:transform\}",
        r"\.passShade\{position:absolute;inset:0;z-index:3;background:#000;opacity:0;pointer-events:none\}", r"\.passFloor\{display:none;position:absolute;inset:0;background:var\(--page\)\}", r"\n #amt \.passFloor\{display:block\}")], [True] * 4)
    мост, экран = т["мост"], т["экран"]
    слова = ("slide", "rise", "keys", "record", "trip", "grab", "kb")
    eq("А6 приложение обещает слова, по которым страница отдаёт ему движение, и разбирает каждое", ([x for x in (*слова, "foot") if f"'{x}'" not in мост], [x for x in слова if f'case "{x}"' not in экран]), ([], []))
    ход = re.search(r"private func slide\(.*?\n    \}", экран, re.S)[0]
    eq("А7 ход: о чём говорит страница, то приложение и читает", (sorted(set(re.findall(r'data\["(\w+)"\]', ход))), 'push("slide", ["no": true])' in экран), (["end", "gone", "keys", "turn"], True))
    запись = re.search(r"func record\(_ data: JSON\).*?\n    \}", экран, re.S)[0]
    eq("А8 запись: слова страницы приложение знает все", sorted(re.findall(r'case "(\w+)"', запись)), sorted(set(re.findall(r"say\('(\w+)'", функция(т["связка"], "recorderOf")))))
    eq("А9 запись: слова приложения страница слышит все", sorted(set(re.findall(r'tell\(\["t": "(\w+)"', т["запись"] + т["почта"] + экран))), sorted(set(re.findall(r"\bt[!=]=='(\w+)'", функция(т["связка"], "recorderOf")))))

    клавиатура = re.search(r'case "kb":.*?\n        case "typing"', экран, re.S)[0]
    eq("А10 поле над клавиатурой ведёт приложение: страница говорит, её ли это дело и насколько поле ближе к низу; прежнему приложению — по-старому", ([x for x in ("own", "dip") if f'data["{x}"]' not in клавиатура], "safeAreaInsets.bottom - dip" in экран, o["чей подъём клавиатуры"]),
       ([], True, {имя: [высокий, [["kb", {"own": да, "dip": ближе}] for да in (True, False)], True, False] for имя, высокий, ближе in (("нынешнее", False, 14), ("постарше", True, 0))}))
    место = re.search(r"private func seat\(.*?\n    \}", экран, re.S)[0]
    eq("А11 место записи: что говорит страница, то приложение и читает", [sorted({*re.findall(r'data\["(\w+)"\]', место), "op", "video"}), sorted(set(re.findall(r'data\["quote"\]\["(\w+)"\]', место)))], o["место для записи"]["слова"])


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
    eq("В5 над чатом карточка раскрывается из его шапки, сама не едет; под чатом — пол, чтобы сбоку не светил список", (ч["своя"], ч["назад"], ч["пол"], ч["после"]), (None, False, ["3", True], [0, ""]))
    eq("В6 над чатом «Поиск» — вбок, и пакет убирает её в том же нажатии: полю поиска нужен фокус", (ч["поиск"], ч["уходит"]), ([True, True], [["лист", "нажали", 0, 400], ["под ним", "нажали", -120, 0]]))
    eq("В7 карточка человека над карточкой группы: едут они, а чат под ними стоит", o["карточка над группой"], {"высота": ["6", "12"], "едет": [["лист", "нажали", 400, 0], ["под ним", "нажали", 0, -120]], "чат": 3, "полы": ["3", "5"]})
    с = o["карточку смахнули"]
    eq("В8 смахнули — ушла, не дотянули или отняли палец — вернулась", [с[x] for x in ("ушла", "вернулась", "отняли")], [[227.89, True], [39.92, False], [243.59, False]])
    eq("В9 вниз, влево, по полю и по вкладкам карточка не едет; занятую не смахнуть", [с[x] for x in ("вниз", "влево", "по полю", "по вкладкам", "занята")], [["", False]] * 4 + [["", 0]])
    eq("В10 рядом со списком карточка не ездит, второй палец её не ведёт, прежнее раскрытие доведено", (с["в две колонки"], с["второй палец"], с["полёт доведён"]), ([False, "", False, None], [93.59, 0], "полёт доведён"))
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
    п = o["плеер проступает"]
    eq("В16 карточка из шапки чата, а полёта нет — плеер над ней проступает вместе с ней, чатовый остаётся под ней", (п["своё"], п["чей"], п["проступает"], п["стоит"]), (None, [["сам", "card", "13"], ["двойник", "chat", "11"]], [True, 325, [0, 1]], [["сам", "", ""]]))
    eq("В17 обратно — гаснет; с полпути — оттуда, где виден, и пока карточка не ушла, их двое; движение убрано — не двоится", (п["гаснет"], п["сПолпути"], п["ждёт"], п["убрано"], п["спокойно"]), ([[True, 225, [1, 0]], "card"], [True, -1, True], 2, [["сам", "", ""]], [0, 1]))
    м = o["место под плеер"]
    растёт = [["playBar", {"opacity": 1, "scale": "0.001"}, {"opacity": 1, "scale": "1"}], ["playBar::before", {"opacity": 0}, {"opacity": 1}], ["pbRow", {"opacity": 0}, {"opacity": 1}]]
    for где, кто, всего in (("чат", ["haze", "up"], 5), ("список", ["reelBar::before", "rows"], 6), ("карточка", ["profileBack", "profileWrap"], 5), ("чат на карточке", ["haze", "up"], 5), ("две колонки", ["haze", "up"], 5)):
        eq(f"В18 {где}: плеер появился — экран едет вниз сдвигом, место под него — когда доехал", (м[где]["кто"], м[где]["путь"], м[где]["ждёт"], м[где]["приехал"]), (кто, [0, 1], True, [None, 0]))
        eq(f"В19 {где}: плеер ушёл — место забрали сразу, экран едет вверх", м[где]["уходит"], [всего, [1, 0], None])
    eq("В20 в две колонки список места плееру не отдаёт: растёт он один", (м["две колонки, список"]["кто"], м["две колонки, список"]["сам"], м["две колонки, список"]["приехал"]), ([], растёт, [None, 0]))
    eq("В21 плеер вырастает из своей середины, и всё это одним ходом", (м["чат"]["сам"], [м[x]["срок"] for x in ("чат", "закреп", "список", "карточка")]), (растёт, [["400cubic-bezier(.38,.7,.125,1)both"]] * 4))
    eq("В22 передумали на полпути — экран едет оттуда, где он, а прежний ход снят; моргнул за один миг — не едет вовсе", (м["сПолпути"], м["моргнул"]), ([True, 0, True], 0))
    eq("В30 закреплённое в чате: плеер встаёт строкой над ним, и стекло у них одно — растёт с обоих концов вровень", (м["закреп"]["кто"], м["закреп"]["сам"]), (["haze", "up"],
       [["pinBar", {"top": "0px", "borderRadius": "25px"}, {"top": "40px", "borderRadius": "20px"}], ["pinBar::before", {"top": "0px"}, {"top": "-40px"}], ["pinBar::after", {"opacity": 0}, {"opacity": 0.16}],
        ["playBar", {"opacity": 1, "clipPath": "inset(0 0 40px 0)"}, {"opacity": 1, "clipPath": "inset(0 0 0px 0)"}], ["pbRow", {"opacity": 0}, {"opacity": 1}]]))
    eq("В31 в списке он встаёт под вкладками, на их же стекле: край стекла и край плеера опускаются вместе", м["список"]["сам"],
       [["reelKinds::before", {"bottom": "0px"}, {"bottom": "-40px"}], ["reelKinds::after", {"opacity": 0}, {"opacity": 0.16}],
        ["playBar", {"opacity": 1, "clipPath": "inset(0 0 40px 0 round 0 0 20px 20px)"}, {"opacity": 1, "clipPath": "inset(0 0 0px 0 round 0 0 20px 20px)"}], ["pbRow", {"opacity": 0}, {"opacity": 1}]])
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
    eq("Г28а трогается сразу за кадром, а не в нём самом: пущенное из кадра айфон начинал ещё двумя кадрами позже", (к["быстро"]["изКадра"], к["долго"]["изКадра"]), (False, False))
    eq("Г29 первый кадр рисовался долго — ждёт ещё один", (к["долго"]["ряд"], к["долго"]["время"]), (["paused", "paused", "paused", "running"], True))
    eq("Г30 снятое не оживает, на скрытой странице не ждём", (к["снятая"], к["скрыта"], к["ничего"]), ("idle", "running", None))
    п = o["под пальцем"]
    eq("Г31 держат сообщение: с 0,12 с сжимается 0,2 с на 15 точек, но не больше трети", (п["300"], п["40"]), ([0, 1, 0.95, 120, 200], [0, 1, 0.7, 120, 200]))
    eq("Г32 отпустили раньше — не дрогнуло, позже — расправляется оттуда, где сжалось; меню берёт его таким же", (п["тронул"], п["отпустил"], п["меню"]), (0, ["idle", [0.97, 1], 200, "ease-out"], [0.97, "idle"]))
    eq("Г33 ленту по переписке везёт приложение: куда — скажут через два кадра и только последнее, встать — сразу; взялись пальцем — отдельным словом", o["приложение везёт ленту"],
       {"не_нашли": False, "едет": [[True, True], 0, [["trip", {"y": 250}]]], "встать": [["trip", {}], 0], "палец": [0, [["grab", None]]], "не_умеет": [False, 0]})
    eq("Г34 тень цитаты складывается вместе с полем — до кнопки записи или до «Отправить», и с каждой переменой заново", o["тень цитаты"], {"пусто": [["240px", "248px"], 400], "снова": ["idle", 1, "294px"], "набран текст": [["240px", "294px"], 400], "та же": None})
    eq("Г34а плашка раскрылась — курсору в поле сказано встать на место; курсора в нём нет — поле не трогаем", o["курсор за полем"], ["", "color-mix(in srgb,var(--blue) 99%,#000)", ""])
    eq("Г34б ведут сообщение или чат в сторону, открыли пальцем меню — лента под ним стоит, а само меню листается; в приложении её держит оно само", o["пока ведут в сторону"], {"браузер": [["touchmove", False], [0, 0, 0, 1, 1]], "меню": [1, 0], "приложение": [[], None]})
    eq("Г35 отправили — конец поля стоит, пока новое сообщение не нарисовано, и только потом трогается; остальное не ждёт", o["конец поля ждёт кадра"], [[True], ["paused", "running"], "running"])


def запись(eq, o):
    з = o["запись"]
    куб = lambda x, y, w, h: {"x": x, "y": y, "w": w, "h": h}
    eq("Д1 нет слова — пишет страница; нажали — приложению места кнопки, поля и скрепки, цитата и цвета", (з["без"], з["нажал"]), (False, [["record", {"op": "press", "video": False, "key": куб(382, 866, 46, 46), "field": куб(66, 815, 310, 97), "high": 46, "clip": куб(12, 866, 46, 46),
       "quote": {"name": "Имя", "text": "Привет", "tint": "rgb(1, 2, 3)", "ink": "rgb(4, 5, 6)"}, "accent": "rgb(119, 74, 234)", "line": "#609cff", "day": True}], True]))
    eq("Д2 кнопка набухает, пока палец на ней; без пальца — `start`, без ответа цитаты нет", (з["отпустил"], з["щелчок"]), (False, ["start", None]))
    eq("Д3 коснулся — сменил микрофон на камеру; полосы нет — о местах молчит", (з["касание"], з["молчит"]), ([[["переключить"]], False], 0))
    eq("Д4 пишет: скрепка, поле и кнопка спрятаны — один раз, о новых местах сказано", (з["пишет"], з["сдвинулось"]), ([[["режим", "recording", False]] * 2, "compose taken", [["plus", 0.3, 0], ["write", 1, 0], ["mic", 0.3, 0]], True], ["place"]))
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
    м = o["место для записи"]
    eq("Д15 в цитате снимок — приложению он уходит картинкой, у кружка — круглой; поле для записи — до её кнопки", [м[k] for k in ("снимок", "кружок", "набран текст")], [["image/jpeg,0.85", False, 310, 46], ["image/jpeg,0.85", True, 310, 46], [None, None, 308, 46]])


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
    eq("Е23 чат открыли из поиска — в двойнике шапки списка крестик, а не кнопки; закончили искать — снова кнопки", o["открыли чат из поиска"], {"ищут": [True, 1, 0], "свой": ["hidden", ""], "закончили": [False, 0, 1]})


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
       ([[], "calls", [0.18, 0.18, 0.18, 0.24]], [{"тает": [], "раздел": "chats", "спрятан": True, "внутри": "контакты", "слоёв": 3}, 0], [[], "calls", 0]))
    eq("Ж11 у каждой вкладки своя прокрутка, и прежняя отпущена: плеер держит одна; раздел закрыли — ни одной", o["прокрутка у каждой вкладки своя"], {"было": 1, "стало": 2, "закрыли": 1})
    н = o["нажали по вкладке под чатом"]
    eq("Ж12 чат уезжает, а вкладку под ним нажали — нажата вкладка, а не строка под полосой", н["нажато"], ["hubTab"])
    eq("Ж13 пока уезжает, работают вкладки и список; сам чат — нет", (н["уходит"], н["доходит"]), ({"вкладка": True, "строка": True, "чат": False, "нигде": False, "не_дошёл": False}, 3))
    eq("Ж14 стоит — работает всё; приезжает — список под ним нет; занят — ничего", (н["стоит"], н["занят"]), ([True, False], [False] * 3))
    eq("Ж14а чат занят, а «Отмена» на плашке нажимается: удалённое ждёт её недолго", н["отмена"], [True, True, False])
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
    eq("З11 меню сообщения, удаление и вопрос приходят и уходят каждый по-своему", ч["свои"], [[2, "меню", ["уходит", 1, False]], [2, "удаление", ["уходит", 1, False]], [0, "вопрос"], [0, "вопрос"]])
    п = o["окно под пальцем"]
    eq("З12 смахнули — закрыто сразу, один раз; чуть потянули — встало на место; раздел занят — попробует ещё раз", п,
       {"смахнули": [["закрыть"], []], "чуть": [[["едет", 0]], []], "занято": [["закрыть", ["едет", 150]], ["закрыть"]]})
    eq("З13 «Ещё» у человека и у группы тает, пока меню ещё на экране, и второй раз не тает", o["меню карточек"],
       [[["окно", "profileShade more", False, "scale(.88)"], ["меню", "gpMenu", False, "scale(.88)"]], True, 0, True])
    вид = т["вид"]
    eq("З14 затемнение — слоем ::before у всех окон, у самого слоя его нет; входа из пакета у окна нет, уходящее нажатий не ловит",
       (len(re.findall(r"#amt :is\(\.overlay:has\(>\.panel\),\.sheetOut:has\(>\.panel\),\.profileShade,\.fd-sheet\)(?:\{background:none;animation:none\}|::before\{background:var\(--glass-veil\)\})", вид)),
        "#amt .overlay>.panel{animation:none}" in вид, "#amt .seenOff{pointer-events:none}" in вид), (2, True, True))
    eq("З15 меню нажали, пока печатали: фокус заберёт, когда раскрывается; закрыли раньше — не тронет; без клавиатуры не ждёт; места клавиатуре меню не отдаёт",
       (o["меню над клавиатурой"], [".msgMenu" in x for x in re.findall(r"\.kbOver #amt ([^{}]*)\{--team-bottom:var\(--kb\)\}", вид)]), ({"печатали": [0, 0, 1], "не печатали": [0, 1, 1], "закрыли раньше": [0, 0, 0]}, [False]))


def ход_проезда(п):
    """Проезд, как его считает приложение (Trip.swift): сколько точек останется и с какой скоростью, в секундах."""
    тело = re.search(r"static func next\(.*?\{\n(.*?)\n    \}", п, re.S)[1]
    счёт = compile("\n".join(x.strip().replace("let ", "").replace(", push =", "; push =").replace(", rest =", "; rest =").replace("return ", "вышло = ") for x in тело.split("\n")), "Trip.swift", "exec")
    def дальше(left, speed, time):
        d = {"exp": math.exp, "pace": число(п, r"static let pace = ([\d.]+)"), "left": left, "speed": speed, "time": time}
        exec(счёт, d)
        return d["вышло"]
    return дальше


def проезд(eq, т, o):
    п, х = т["проезд"], o["ход проезда"]
    дальше, шаг = ход_проезда(п), число(п, r"static let step = ([\d.]+)")
    осталось, скорость = дальше(1000, 3000, .04)
    всего, видно = o["кадр задержался"]
    eq("И1 страница и приложение ведут ленту одним ходом: пружина без отскока, половина дороги — за 0,12 с, а задержавшийся кадр не навёрстывают рывком",
       ([round(дальше(1000, 0, ms / 1000)[0], 2) for ms in (0, 50, 115, 200, 350, 500)], [round(осталось, 2), round(скорость / 1000, 2)], abs(х["дорога"][2] - 500) < 5, х["мимо"], abs(дальше(всего, 0, 1 / 60 + шаг)[0] - видно) < .01), (х["дорога"], х["сХоду"], True, False, True))
    наш, его = (re.search(x, код)[1].replace(" ", "") for x, код in ((r"speed:(speed\*left<0\?[^\n]*),\n", т["буквы"]), (r"static func safe\(.*?\{\n\s*(.*?)\n", п)))
    н = o["новая цель посреди дороги"]
    eq("И2 цель сменилась на ходу: видимое стоит, лента едет дальше с той же скорости, а слишком близкую цель не проскакивает", (наш.replace("Math.", ""), [[н[k][0], н[k][2] > 20, н[k][3:]] for k in ("обратно", "дальше")], н["близко"]),
       (его.replace("pace*left", "limit"), [[True, True, [100, 0, "", None]], [True, True, [4168, 0, "", None]]], 40))
    д = o["дальний проезд"]
    eq("И3 издалека: середина переписки сложена, видимое не шелохнулось, едет без рывков назад; приехал куда просили — переписка снова вся", (д["было"] == д["стало"], len(д["было"]), д["сложено"], д["короче"], д["закреп"], д["едет"], д["ровно"], д["после"], д["вверх"], д["рядом"]),
       (True, 12, 17, [True, True], True, [True] * 3, True, [None, 0, "", 0, True], [True, True, 300, 0], [0, True, 200]))
    eq("И4 взялись посреди дороги: лента осталась под пальцем, сложенное вернулось, и дальше она не едет", o["взялись посреди дороги"], {"дальняя": True, "граница": True, "стоит": [None, 0, "", 0], "дальше": 0})
    в = o["везёт приложение"]
    eq("И5 везёт приложение: страница ленту не трогает и ждёт, пока та встанет; молчит 1,2 с — ставит её на место сама; отказалось — сама и ведёт; взялись — сказано встать", {k: в[k] for k in в if k not in ("опоздало", "застряло")},
       {"взялось": [True, False, False, None, 0, 0], "молчит": [True, False, True, None, 0, 0], "отказалось": [True, True, True, None, 0, 0], "взялись": [[True]]})
    eq("И9 телефон занят: пока лента движется, переписка сложена — и через 1,2 с тоже; доехала или застряла на полпути — она там, куда просили", (в["опоздало"], в["застряло"]), ([True, True, None, 0, 0],) * 2)
    с = o["пришло с сервера"]
    eq("И6 в дороге и под пальцем страница не перерисовывает: в дороге — до приезда, под пальцем и на ходу — пока лента не встанет, но не дольше 1,2 с", (o["в дороге не перерисовывают"], с["стоит"][0], [с["катится"][0], 280 < с["катится"][1] < 400], [с["держат"][0], 1000 < с["держат"][1] < 1300], с["мышью"][0], с["отпустили"]),
       ([[], 1], 1, [0, True], [0, True], 1, [0, 1]))
    о = o["отправили"]
    eq("И7 отправил издалека — чат едет вниз; до низа меньше 95 точек — ленту поднимет само сообщение", ({k: о[k][0] for k in о}, [о[k][2:] for k in о]), ({"рядом": False, "издалека": True, "из дороги": True}, [["", ["письмо", "поле ждёт", "нарисовать"], 0]] * 3))
    eq("И8 в дороге кружки стоят, а проснутся через четверть секунды, на закрепах — через 0,9; ехать некуда или незачем — встаёт сразу", (o["кружки в дороге"], o["ехать незачем"]), ({"вниз": [1, 250, 1], "к закреплённому": [1, 900, 1]}, {k: [None, 0, 0] for k in ("спокойно", "скрыта", "уже внизу")}))


def список(eq, o):
    к = o["список катят"]
    eq("К1 место плеера говорит список: под вкладками, и складывается поиск — поднимается вместе с ними", к["место"], ["158px", "138px", "104px"])
    eq("К2 список катится — плеер едет в нём самом, двойником, если и правда стоит в нём; встал или отпустили — через 0,16 с снова настоящий", (к["едет"], к["рано"], к["встал"], к["палец"], o["двойнику не место"]),
       ([[["над ним", ""], ["в списке", "list"]], True], 1, [[["над ним", ""]], False], [1, 1, 0], {"список": [1, True], **{k: [0, False] for k in ("плеера нет", "плеер занят карточкой", "место ещё едет", "список — колонкой", "раздел уходит")}}))
    п = o["поиск складывается"]
    eq("К3 поиск сложили меньше чем наполовину — возвращается, иначе складывается до конца: отпустили — сразу, бросили — через 0,12 с, как встанет; держат или ищут — ждёт", п,
       {"чуть": ["0.481", True, 0, [[0, "smooth"]]], "половина": ["0.5", True, 0, [[54, "smooth"]]], "спокойно": ["0.481", True, 0, [[0, "instant"]]], "сложен": ["1", True, 0, []], "развёрнут": ["0", False, 0, []],
        "держали": [[], [0]], "вели": [54], "бросили": [[], [54]], "ищут": [[], "0"]})
    и = o["ищут"]
    вместе = lambda y: {k: [400, y, "0px"] for k in ("find", "rows", "reelBar::before", "reelBar::after")}
    eq("К4 поиск открыли: поле встаёт на место кнопок, строки и плеер поднимаются с ним одним ходом, вкладки гаснут, крестик проступает", (и["открыли"], и["ещё"], и["спокойно"]),
       ([[True, True, True, 0], {**вместе("-54px"), "svg": [400, "0px", "0px"], "input": [400, "0px", "0px"], "playBar": [400, "-14px", "0px"], "reelKinds": [200, "-54px 1", "0px 0"], "ibhead": [400, "0px 1", "-58px 0"], "reelRest": [400, "0", "1"]}], 0, [True, 0]))
    eq("К5 закончили крестиком или клавишей — слова нет, клавиатура убрана, страница показывает прежнее; раздел закрыли — без движения", ([и["закрыли"][i] for i in (0, 1, 2, 3, 4)], {k: и["закрыли"][5][k] for k in ("reelKinds", "ibhead", "reelRest")}, и["escape"], и["сбросили"]),
       ([[], ["чисто"], [False, False, False, 0], "", True], {"reelKinds": [400, "0px 0", "0px 1"], "ibhead": [400, "-58px 0", "0px 1"], "reelRest": [200, "1", "0"]}, [True, ["чисто"], False], [[False] * 3, 0, 0]))
    тон, было, нет = o["тон шапки"], "26 25 28", "0 0 0"
    eq("К6 шапка — цвета закреплённых, пока они под ней; ищут — тает, листают папку — между двумя", (тон["катят"], [тон["ищут"][0], 0 < тон["ищут"][1] < 26, тон["ищут"][2]], тон["папка"]), ([было, было, "13 13 14", нет], [было, True, нет], [было, "13 13 14", нет, было]))
    eq("К7 другая папка: сложенный поиск остаётся сложенным, раскрытый — раскрытым; вкладку нажали ещё раз — список едет к началу, а поиск заканчивается", o["другая папка"], {"чья": [0, 300, 54, 10], "вверх": [[0, "smooth"]], "ищут": [[], False], "ушли": [0, 0]})


def из_шапки(eq, o):
    р, плашка = o["карточка раскрылась"], [141, 1, 118, 62]
    eq("Л1 карточка человека раскрывается из плашки в шапке чата за четверть секунды и чуть проскакивает, а то, что в ней, стоит; раскрылась — двойников нет, чат под ней молчит",
       (р["есть"], р["начало"], р["конец"], р["стоит"], 14 <= р["дошла"] <= 16, 1.02 < р["дальше"] < 1.06, р["в_дороге"], р["после"], р["не_из_чего"]), (True, плашка, [0, 0, 400, 900], True, True, True, [[True, True], 4, False], [[False, False], 0, True, 0], [None, [False, False]]))
    н = o["назад с полпути"]
    eq("Л2 закрыли, пока раскрывалась, — складывается в плашку оттуда, где видна, и с той же скорости", н, {"оттуда": True, "с_ходу": True, "прежнее": ["idle", True], "куда": плашка, "дольше": True, "после": [False, False, False, 0, "карточки нет"]})
    eq("Л3 в руке карточка сжимается, а точка под пальцем остаётся под пальцем; меньше 0,45 не бывает, влево подаётся вчетверо туже", o["карточка в руке"], {"классы": [True, True], "спрятано": 4, "ведут": [.81, [168, 520], .77, .23], "меньше_нельзя": .45, "влево": [1, 50]})
    о = o["карточку отпустили"]
    eq("Л4 увёл дальше трёх десятых экрана или бросил — складывается, нет — возвращается пружиной, и то и другое оттуда, где отпустили; следа не остаётся", ({k: о[k] for k in о if k not in ("срок", "вернулись")}, о["срок"], о["вернулись"], o["карточку смахнули из руки"]),
       ({"медленно за порог": True, "медленно, не дошла": False, "бросок": True, "слабый бросок": False, "короткий бросок": False, "отняли палец": False}, [True, "matrix(1,0,0,1,0,0)"], [[False, False, "", 0]] * 4,
        {"ушла": [True, "matrix(1,0,0,1,0,0)", "", False, ["убрал пакет", "карточки нет"], False], "осталась": [True, "matrix(1,0,0,1,0,0)", "", True, [], False]}))


def знак(eq, o):
    eq("М1 микрофон перетекает в камеру за 0,17 с, а нажали посреди — обратно с того, что видно; сразу — только в первый раз", o["знак записи"],
       {"сразу": [1, 0, True], "туда": [1, True, True], "обратно": [True, True, 1, True], "срок": [[170, "idle"], [170, "finished"]], "стоит": [1, 0], "спокойно": [1, 0]})
    eq("М2 кнопка под пальцем набухает, отпустили — садится пружиной, и каждый раз с того, что видно", o["кнопка под пальцем"],
       {"нажали": [[115, 1, 1.37], "forwards", True], "ещё": 1, "отпустили": [[570, 1.37, .9, 1.03, 1], "idle", False, [None, .42, .78, None]], "снова": [[115, 1.1, 1.37], "idle"], "спокойно": [True, 0]})


def размер(eq, o):
    р, срок = o["раскрыли расшифровку"], ["400cubic-bezier(.38,.7,.125,1)"]
    общее = {"ровно": True, "высота": 100, "сроки": срок, "после": ["speech", 0], "назад": [True, True, True, 1, 0]}
    eq("Н1 расшифровку раскрыли: посреди чата стоит верх сообщения, в самом низу — его низ, а соседи едут с прежних мест и обратно", (р["посреди"], р["в самом низу"]), ({**общее, "стоит": [True, False]}, {**общее, "стоит": [False, True]}))
    eq("Н2 слова открываются, не сдвигаясь, проступают за 0,2 с, и время отходит к их последней строке; свернули — так же гаснут, передумали на ходу — второй расшифровки нет", (р["текст"], р["время"], р["без_времени"], р["уходит"], р["передумали"], р["спокойно"]),
       ([[0, -40], [0, 40, 200, 0], "speech rolling"], ["33px", "-11.5px"], ["0px", "0px"], ["speech rolling isLeaving", True, "0px -40px", 200], [1, 0, "speech", True, 0], [True, 0]))
    к = o["кружок растёт"]
    свой = lambda угол, строка: {"ровно": True, "вырос": [200, 300], "посреди": 350, "масштаб": [.67, 1], "угол": угол, "край": [0, 0], "ход": [400, "cubic-bezier(.38,.7,.125,1)"], "классы": ["bub orb isLive", строка], "после": ["", 0], "сел": [True, 0, [1.5, 1], 0, "bub orb"]}
    eq("Н3 кружок включили — растёт от своего края и встаёт посреди экрана, соседи расступаются с прежних мест; доиграл — садится, и низ его стоит; включили другой — этот садится сам по себе", (к["чужой"], к["свой"], к["другой"], к["передумали"], к["сели"]),
       (свой("0 100%", "line roundLive"), свой("100% 100%", "line self roundLive"), ["running", True], 1, ["bub orb", "bub orb", 0]))
    м = o["малый кружок"]
    eq("Н4 малый кружок идёт за пальцем и встаёт в ближний угол, а бросили — в тот, куда бросили, и угол запомнен; за край — выключен; большой снова на экране — малый уезжает",
       ({k: м[k][:2] for k in ("рядом", "в ближний угол", "бросили влево", "бросили вниз", "бросили наискосок", "бросили слабо", "отняли")}, м["ведёт"], м["ход"], [м[k] for k in ("за край", "нажали")], м["уходит"]),
       ({k: [угол] * 2 for k, угол in (("рядом", "right top"), ("в ближний угол", "left bottom"), ("бросили влево", "left top"), ("бросили вниз", "right bottom"), ("бросили наискосок", "left bottom"), ("бросили слабо", "right top"), ("отняли", "left bottom"))}, "-100px 50px", ["0px 0px", 300, "cubic-bezier(.38,.7,.125,1)"],
        [["right top", "right top", "60px 0px", ["выключили"]], ["right top", "right top", "", ["нажали на него"]]], [None, ["0px 0px", "-114px 0px"], True, False]))


def вопросы(eq, o):
    в, части = o["вопрос"], lambda *кто: [[к, 200, 0, 1] for к in кто]
    eq("О1 вопрос проступает за 0,2 с и садится с 1,15 до своего размера за 0,4, затемнение — само по себе; об удалении телефон предупреждает", (в["пришёл"], в["толчки"]),
       ([*части("overlay::before", "ask::before", "askTitle", "p", "bad", "button"), ["ask", 400, 1.15, 1]], ["warning"]))
    eq("О2 фокус — на главной кнопке, а без неё — на последней; дальше он ходит по кругу", (в["фокус"], в["клавиши"]), (["close", "save"], ["close", "save", "close", "save", "save?"]))
    eq("О3 ушёл — раздел свободен сразу, а вопрос гаснет с того, что видно, и нажать его нельзя", (в["ушёл"], в["спокойно"]),
       ([True, 0, True, 0, [["ask::before", 200, .6, 0], ["askTitle", 200, .6, 0], ["main", 200, .6, 0], ["button", 200, .6, 0], ["overlay::before", 200, .8, 0]], [True, False]], [0, False]))
    eq("О4 палец по кнопкам ведут: горит та, что под ним, на ней и отпускают; увёл мимо — ничего, а второго нажатия вдогонку нет", o["палец по вопросу"],
       {"повёл на вторую": [[["del"], ["close"]], True, ["толчок", "нажата вторая"], [], True, False], "увёл мимо": [[["del"], ["close"], []], True, ["толчок"], [], True, False],
        "чуть сдвинул": [[["del"], ["del"]], True, [], [], False, False], "отняли": [[["del"], ["close"]], True, ["толчок"], [], True, False]})
    eq("О4а палец по строкам меню: телефон щёлкает на каждой новой строке, а сработала та, на которой отпустили, и один раз; нажатие вдогонку не достаётся тому, что под меню, а новое касание и клавиша — слышны", o["палец по меню"],
       {"нажал": [[1], ["раз"], True, False, False], "повёл на вторую": [[1, 1], ["толчок", "два"], True, False, False], "увёл мимо": [[1, 1, 0], ["толчок"] * 2, True, False, False], "отняли": [[1, 1], ["толчок"], True, False, False]})
    м, едет = o["меню закрыли"], lambda ms, ждёт, как: [ms, ждёт, как, "translate(0px,100px)"]
    поле = едет(400, 100, "cubic-bezier(.38,.7,.125,1)")
    eq("О5 меню сообщения закрыли: оно едет на своё место в чате, а с ответом, правкой и выбором — вместе с полем", ([м[k][0] for k in ("мимо", "react", "respond", "edit", "pick")], [м[k][3] for k in ("мимо", "react", "respond")], м["забыто"], м["осталось"]),
       ([едет(200, 0, "ease-in-out"), едет(250, 0, "ease-in-out"), поле, поле, поле], [200] * 3, [None, "", [".9", 0]], ["bub"]))
    eq("О6 пересылают — сообщение в чате сразу, стирают — его уносит пыль; печатали — клавиатура вернётся, только если просто закрыли", ([м[k][0] and м[k][0][1] for k in ("forward", "erase")], м["сцена"], {k: м[k][1:3] for k in ("мимо", "react", "respond", "forward", "erase")}, м["не_печатали"], м["спокойно"]),
       (["проступает", None], False, {"мимо": [True, ["кончено"]], "react": [True, ["кончено"]], "respond": [False, ["кончено"]], "forward": [False, ["дома"]], "erase": [False, []]}, False, [0, ["кончено"]]))
    eq("О7 место в чате сдвинулось, пока сообщение летит, — садится на новое; удалённое возвращается снимком и рассыпается уже там", (o["место сдвинулось, пока летит"], o["удалённое улетает"]),
       ({"до_взлёта": [1, "translate(0px,50px)"], "в_пути": [2, "translate(0px,100px)", "0px -50px", True], "строки_нет": ["кончено"]}, {"путь": [0, 100], "снимок": ["mmPrint", True, "95px", "290px", "210px"], "дома": ["дома"], "ход": [True, 200, "translate(0px,100px)"], "обещание": "function"}))
    eq("О10 вопрос светлый только над дневным чатом; над карточкой, а она всегда тёмная, — тёмный", o["вид вопроса"],
       {"ночной чат": False, "дневной чат": True, "карточка над дневным": False, "профиль над дневным": False, "звонок над дневным": False, "карточка закрыта": True})
    eq("О8 меню и полоса реакций встают у сообщения, не выходя за шапку и низ; высокое сообщение показано низом", o["где встать меню"],
       {"хватает": [200, 0, 12, 268, 17, 146], "своё": [200, 0, 137, 268, 43, 146], "внизу": [502, 0, 12, 570, 17, 448], "вверху": [114, 0, 12, 182, 17, 67], "высокое": [-338, 452, 12, 570, 17, 67]})


ПРУЖИНОЙ, ЗА_ПАЛЬЦЕМ = [400, "пружина"], ["eraseAll · Удалить у всех", "eraseMine · Удалить у меня"]


def просмотр(eq, o):
    ф = o["фото открыли"]
    eq("П1 нажали на снимок — он уже открыт: на его месте в пузыре пусто, времени на нём нет; кнопок ещё нет, соседних снимков тоже", ф["сразу"], [True, True, "", ["2 без времени"], "01000"])
    eq("П2 снимок вылетает из пузыря: середина за 0,21 с, стороны за 0,25 с, проступает за 0,1 с; копия в чате летит с ним и тает; чёрный — 0,15 с, чат отходит вглубь до 94 % за 0,45 с", ф["поехало"],
       [["pvShade", "opacity", "0", "1", 150, "linear", ""], ["feed", "scale", "1", "0.94", 450, "пружина", ""], ["pvFrame", "translate", "-88px -155px", "0px 0px", 210, "телеграма", "none"], ["pvFrame", "scale", "0.5 0.5", "1 1", 250, "телеграма", "none"],
        ["pvFrame", "opacity", "0", "1", 100, "linear", ""], ["pvTwin", "translate", "0px 0px", "88px 155px", 210, "телеграма", "forwards"], ["pvTwin", "scale", "1 1", "2 2", 250, "телеграма", "forwards"], ["pvTwin", "opacity", "1", "0", 250, "linear", "forwards"]])
    eq("П3 копия стоит ровно на пузыре и с его углами", (ф["копия"], ф["чат"]), (["12px", "220px", "200px", "150px", "18px 18px 18px 6px"], 0.94))
    eq("П4 кнопки, имя с днём и подпись проступают в пути, за 0,15 с", ф["кнопки"], [False, "Вы", "сегодня в 12:02", "У входа", ["pvKey 150 linear", "pvPill 150 linear", "pvWords 150 linear", "pvEdge 150 ease-in-out"]])
    eq("П5 соседние снимки и целый файл встают, когда этот долетел; адреса — те, что уже в чате, заново ничего не грузим", (ф["летит"], ф["сел"]), (["01000", False], [[2, "2 из 5", "Вы", "11100"], True, False, []]))
    eq("П6 обрезанный в пузыре вытягивается в целый: ширина и высота растут порознь", ф["обрезанный"], [["translate", "-88px -130px", "0px 0px", 210], ["scale", "0.5 0.6666666666666666", "1 1", 250]])
    eq("П7 пузыря не видно — снимок проступает на месте за 0,3 с", ф["пузыря не видно"][:3], [["pvShade", "opacity", "0", "1", 150, "linear"], ["feed", "scale", "1", "0.94", 450, "пружина"], ["pvDeck", "opacity", "0", "1", 300, "ease-in-out"]])
    в = o["фото ведут вниз"]
    eq("П8 тянут — чёрный тает на 80 точках, кнопки на 50, чат выходит вперёд на 150", в["ведут"],
       {"25": {"чёрный": .69, "кнопки": .5, "снимок": "0px 25px", "чат": .95}, "50": {"чёрный": .38, "кнопки": 0, "снимок": "0px 50px", "чат": .96}, "75": {"чёрный": .06, "кнопки": 0, "снимок": "0px 75px", "чат": .97},
        "150": {"чёрный": 0, "кнопки": 0, "снимок": "0px 150px", "чат": 1}, "240": {"чёрный": 0, "кнопки": 0, "снимок": "0px 240px", "чат": 1}})
    eq("П9 дальше четверти экрана или броском — ушёл, вверх тоже; рано, вбок, сорвалось или палец успел остановиться — остался", {k: в[k] for k in ("рано", "не спеша", "четверть", "бросил", "вверх", "бросил, но остановился", "сорвалось", "вбок")},
       {"рано": "остался", "не спеша": "остался", "четверть": "ушёл", "бросил": "ушёл", "вверх": "ушёл", "бросил, но остановился": "остался", "сорвалось": "остался", "вбок": "остался"})
    eq("П10 отпустили рано — за 0,3 с вернулся, и всё вокруг вместе с ним, а чат снова отошёл", в["вернулся"],
       {"вид": {"чёрный": 1, "кнопки": 1, "снимок": "", "чат": .94}, "ходы": [["feed", "scale", "0.956", "0.94", 450, "пружина", ""], ["pvDeck", "translate", "0px 40px", "0px 0px", 300, "linear", ""], ["pvShade", "opacity", "0.5", "1", 300, "linear", ""]],
        "вокруг": ["opacity .2 1 300 linear"], "середина": [40, 39.44, 37.78, 35, 31.11, 26.11, 20, 13.89, 8.89, 5, 2.22, .56, 0]})
    eq("П11 взяли, пока возвращается, — остался под пальцем там, где виден", в["поймали"], ["0px 20px", 0])
    з = o["фото закрыли"]
    обратно = lambda y, чёрный, чат, ms: [["pvShade", "opacity", чёрный, "0", ms, "linear", "forwards"], ["feed", "scale", чат, "1", 450, "пружина", ""], ["pvTwin", "translate", f"88px {155 + y}px", "0px 0px", 250, "телеграма", "none"], ["pvTwin", "scale", "2 2", "1 1", 250, "телеграма", "none"],
        ["pvFrame", "translate", f"0px {y}px", "-88px -155px", 250, "телеграма", "forwards"], ["pvFrame", "scale", "1 1", "0.5 0.5", 250, "телеграма", "forwards"], ["pvTwin", "opacity", "0", "1", 25, "linear", ""], ["pvFrame", "opacity", "1", "0", 80, "linear", "forwards"]]
    к = з["кнопкой"]
    eq("П12 «назад» — снимок сразу летит в пузырь, туда, где тот будет, когда чат выйдет из глубины; чат уже можно трогать", (к["сразу"], к["ходы"], к["вокруг"]), ([False, ["полетел обратно"], True, 1], обратно(0, "1", "0.94", 100), ["opacity 1 0 100 ease-in-out"]))
    eq("П13 сел — в пузыре снова он сам, копии нет, за собой всё убрано", (к["летит"], к["сел"]), ([["2 без времени"], 1, True], [[], 1, False, ["полетел обратно", "просмотра нет"], True, 0]))
    eq("П14 смахнули — летит из-под пальца, чёрный тает вдвое дольше", [[*x[:2], *[" ".join(f"{round(float(ч.rstrip('px')), 3):g}" + ("px" if ч.endswith("px") else "") for ч in str(v).split()) for v in x[2:4]], *x[4:]] for x in з["смахнули"]], обратно(110, "0", "0.984", 200))
    вниз = [["pvShade", "opacity", "1", "0", 100, "linear", "forwards"], ["feed", "scale", "0.94", "1", 450, "пружина", ""], ["pvDeck", "translate", "0px 0px", "0px 900px", 250, "linear", "forwards"]]
    eq("П15 пузырь за краем или его уже нет — снимок уезжает вниз за 0,25 с", (з["пузырь уехал за край"], з["пузыря уже нет"]), ([вниз, 1, ["2 без времени"], ["полетел обратно", "просмотра нет"]],) * 2)
    eq("П16 «Показать в чате», «Ответить», «Удалить» — уезжает вниз, а чат сразу на месте и со своим снимком", з["в чат незачем"], [[вниз[0], вниз[2]], 1, [], ["полетел обратно", "просмотра нет"]])
    eq("П17 смахнули, а пузыря не видно, — летит дальше, куда бросили", з["смахнули, а пузыря не видно"], [["translate", "0px 50px", "0px 950px", 200, "linear"]])
    eq("П18 раздел закрыли — просмотра нет сразу, чат не остаётся в глубине", з["раздел закрыли"], [[[], 1, False], ["просмотра нет"], False])
    л = o["фото листают"]
    eq("П19 листают: до половины — тот же снимок, за половиной — следующий, со своим именем; пусто в чате уже на его месте", (л["чуть"], л["за половину"]), ([[2, "2 из 7", "Вы", "1110000"], ["2 без времени"], True, False], [[3, "3 из 7", "Жанна", "1111000"], ["3 без времени"], True]))
    eq("П20 «3 из 7» видно, пока листают, и ещё две секунды", л["счёт"], [True, False])
    eq("П21 держим по два соседних снимка, дальние убраны; альбом кончился — его ленты нет", (л["дальше"], л["лента ушла"]), (["0001111", False], False))
    eq("П22 кнопки и клавиши листают плавно; у первого нет «назад», у последнего — «дальше»", (л["кнопкой"], л["первый"], л["последний"], л["стрелкой"]), ([[["листать", 4, "smooth"]], 5, False, False], [True, False], [False, True], 6))
    т = o["фото: касания"]
    eq("П23 нажали раз — через 0,16 с кнопок нет, ещё раз — есть; у самого края нажатие ничего не значит", т["одно"], [False, True, True, False, False])
    д = т["двойное"]
    eq("П24 нажали дважды — втрое крупнее, и точка осталась под пальцем; кнопки на месте", (д["едет"], д["встал"]), ([["pvFrame", "transform", "none", "translate(-208px,0px) scale(3)", 350, "ease-in-out", ""]], ["translate(400px,0px) scale(3)", False, True, True]))
    eq("П24а крупнее — втрое или до краёв экрана, смотря что больше", (т["двойное, высокий"], т["двойное, широкий"]), ("translate(400px,750px) scale(3)", "translate(2200px,0px) scale(12)"))
    eq("П25 крупный снимок вниз не закрывают; ещё два нажатия — снова целый", (д["вниз"], д["обратно"]), ("", ["", False]))
    eq("П26 щипком: за пальцами, дальше края — туже, отпустили — в пределах", т["щипком"], ["translate(50px,0px) scale(2)", "translate(-35px,0px) scale(0.5477225575051661)", "translate(450px,0px) scale(4.572237861056495)", "translate(400px,0px) scale(3)", True])
    eq("П27 сжали меньше целого — вернулся целым и не закрылся", т["щипком меньше целого"], ["", False, True])
    к = o["фото: кнопки"]
    eq("П28 «Ещё»: показать, сохранить, ответить, удалить; имя наверху — тоже «показать»", (к["меню"], к["действия"], к["сохранить"]), (["More", ["find · Показать в чате", "save · Сохранить фото", "reply · Ответить", "erase · Удалить"]], [["reply", [2]], ["find", [2]]], [["сохранить", 2]]))
    eq("П29 меню одно; «назад» закрывает сперва его, потом фото", (к["меню одно"], к["назад при меню"], к["и ещё раз"]), (3, [False, True], False))
    eq("П30 корзина: у одного сразу «у всех» и «у меня», у альбома сначала — эту или все", (к["корзина, один"], к["корзина, из альбома"]), ([ЗА_ПАЛЬЦЕМ, ЗА_ПАЛЬЦЕМ, [["eraseAll", [2]]]], [["one · Эту фотографию", "all · Все 3 фотографии"], ЗА_ПАЛЬЦЕМ, [["eraseAll", [2, 3, 4]]]]))
    eq("П31 «Переслать»: из альбома тоже спросит", (к["переслать, один"], к["переслать, из альбома"]), ([["forward", [2]]], [["one · Эту фотографию", "all · Все 3 фотографии"], [["forward", [2]]]]))
    eq("П32 чего со снимком нельзя, того и нет", (к["нельзя"], к["нельзя: меню"]), ([True, True, True], ["save · Сохранить фото"]))
    eq("П33 не сохранилось — стукнуло, сказано по-русски и на 2,6 с", (к["не вышло"], к["не вышло, и сказано чем"]), (["Не удалось сохранить фото", True, "отклик", "error", False], ["Файл удалён", True, "отклик", "error", False]))
    eq("П34 адрес из чата умер — грузим сами; и это не вышло — «Загрузить ещё раз»", (к["адрес из чата умер"], к["не загрузилось"], к["ещё раз"]), ([[2], True], [True, [9]], [9, 9]))
    а = o["фото: лента альбома и подпись"]
    eq("П35 лента альбома: открытый шире и посередине, в пути ширина перетекает, под пальцем все одинаковые", (а["ряд"], а["между"], а["пальцем"]), ([[-40, 15], [-20, 40], [25, 15]], [[-30, 27.5], [2.5, 27.5], [33.5, 15]], [[-24.5, 15], [-7.5, 15], [9.5, 15]]))
    eq("П36 нажали в ленте — открыт тот снимок; повели — листает, отпустили — открытый снова шире", (а["открыт"], а["нажали"], а["ведут"], а["отпустили"]), (["true,false,false", True], [4, "false,false,true"], [3, 1], [3, 2]))
    eq("П37 подпись та же — стоит; другая — прежняя уходит, новая приходит, обе на пружине ленты", (а["та же подпись"], а["другая"], а["потом"]), ([["Вторая"], 0], [["Вторая уходит", "Первая"], [["opacity,translate", *ПРУЖИНОЙ]] * 2], ["Первая"]))
    с = o["фото: список меняется"]
    eq("П38 прислали ещё одно или чат перерисовали — открыт тот же снимок, и в чате на его месте пусто", (с["прибавилось"], с["перерисовали"]), ([[3, "3 из 6", "Вы", "011100"], ["2 без времени"], 0], ["2 без времени"]))
    eq("П39 удалили открытый — на его месте следующий, у последнего — предыдущий; не осталось ни одного — закрылось", (с["удалили его"], с["удалили последний"], с["не осталось"]), ([[2, "2 из 4", "Жанна", "1110"], True], [[4, "4 из 4", "Вы", "0011"], True], [False, [["translate", "0px 0px", "0px 900px", 250]]]))
    eq("П40 повернули телефон — тот же снимок, по новому размеру", [round(float(с["повернули"][0][:-2] or 0), 2), *с["повернули"][1:3], с["повернули"][3][0][3]], [533.33, "400px", 940, 250])
    eq("П41 «Меньше движения» — открыт и закрыт сразу, чат не уходит вглубь", o["фото: меньше движения"], [[True, False, 1, 0], False, ["полетел обратно", "просмотра нет"], 0])
    eq("П41а писали — курсор остаётся у поля, пока снимок трогается и встают кнопки, и только потом уходит к фото; закрыли раньше — не уходит", o["фото: клавиатура"],
       {"писали": ["поле · кнопок нет", "поле", "фото"], "меньше движения": ["поле", "фото"], "закрыли сразу": ["поле · кнопок нет"], "закрыли, едва встали кнопки": ["поле · кнопок нет", "поле"]})
    eq("П42 день снимка: сегодня и вчера — с часом, раньше — числом", o["фото: день"], ["сегодня в 09:05", "вчера в 23:59", "31.12.26"])


def собеседник(eq, o):
    с = o["строка едет"]
    едет = lambda кто, на, верх=False: [кто, f"translateY({на}px)", "translateY(0px)", *ПРУЖИНОЙ, верх]
    eq("Р1 написали — строка едет наверх поверх остальных, те уступают место, все одной пружиной за 0,4 с; доехала — снова как все", (с["написали"], с["доехала"]), ([едет("Г", 240, True), едет("А", -80), едет("Б", -80), едет("В", -80)], [True, False]))
    eq("Р2 открепили — поверх едет та, что уходит вниз", с["открепили"], [едет("Б", 80), едет("В", 80), едет("А", -160, True)])
    eq("Р3 новый чат проступает за 0,25 с, остальные расступаются; весь список пришёл впервые — стоит", (с["новый чат"], с["список только пришёл"]), ([["новый", 0, 1, 250, "ease-in-out", False], едет("А", -80)], 0))
    eq("Р4 издалека строка едет не больше экрана; перебили на ходу — дальше с того места, где видна", (с["издалека"], с["перебили на ходу"]), (["Г", "translateY(600px)", "translateY(0px)"], [150, 240, 0]))
    eq("Р5 «Меньше движения» — строки сразу на местах и ничем не помечены", с["спокойно"], [0, False])
    ч, цифры = o["счётчик чата"], lambda было, стало: [[f"span {было}", "1 0 0 → 0 0 -8px", "", 150], [f"span {стало}", "0 0 8px → 1 0 0", "", 150]]
    eq("Р6 счётчик появился — выскакивает чуть больше себя; у чата без звука — просто вырастает", (ч["появился"], ч["появился, чат без звука"]), ([[["span 1", "0 → 1.2 → 1", "0.625", 320]], ["rowUnread 1"], ["rowUnread 1"]], [[["span 1", "0 → 1", "", 200]], *[["rowMuted ", "rowUnread 1"]] * 2]))
    eq("Р7 прибавилось — вздрагивает, и новое число приезжает снизу; без звука и когда убавилось — только число", [ч[k] for k in ("прибавилось", "прибавилось, чат без звука", "убавилось")],
       [[[["span 23", "1 → 1.2 → 1", "", 240], *цифры(2, 3)], ["rowUnread [2,3]"], ["rowUnread 3"]], [цифры(2, 3), ["rowMuted ", "rowUnread [2,3]"], ["rowMuted ", "rowUnread 3"]], [цифры(3, 1), ["rowUnread [3,1]"], ["rowUnread 1"]]])
    eq("Р7а прочитали — сжимается и пропадает; число то же или была точка — стоит", [ч[k] for k in ("прочитали", "то же", "была точка")], [[[["span 3", "1 → 0", "", 120]], ["rowUnread isGoing 3"], []], [[], *[["rowUnread 3"]] * 2], [[], *[["rowUnread 1"]] * 2]])
    п = o["пришло сообщение"]
    приходит = lambda на: ["m2", "message-arrive", [f"0px {круглое(на)}px 0", f"0px {круглое(на * .6875)}px 0.3125", f"0px {круглое(на * .1092)}px 0.8908", "0px 0px 1"], *ПРУЖИНОЙ]
    ровно = lambda ходы: [[*x[:2], [re.sub(r"-?[\d.]+(?=px)", lambda m: круглое(float(m[0])), f) for f in x[2]], *x[3:]] for x in ходы]
    eq("Р8 пришло сообщение — поднимается снизу на всю свою высоту и проступает, прежние едут с ним; всё одной пружиной", ровно(п["внизу"]), [["m1", "history-rise", ["0px 80px", "0px 55px", "0px 8.74px", "0px 0px"], *ПРУЖИНОЙ], приходит(80)])
    eq("Р8а лента стоит: читают выше или чат был пуст — поднимается одно оно; длиннее экрана — на пол-экрана", [ровно(п[k]) for k in ("читают выше", "первое в чате", "длиннее экрана")], [[приходит(80)], [приходит(80)], [приходит(450)]])


круглое = lambda x: f"{round(x + 0.0, 2):g}"


def ответ(eq, o):
    о = o["ответ за всю строку"]
    чей = lambda **на: {k.replace("_", " "): [str(mid), f"ответ {mid}"] if mid else ["", ""] for k, mid in на.items()}
    за, мимо = чей(за_само_чужое=1, справа_от_чужого=1, у_самого_края=1, слева_от_своего=2, за_ссылку=3, за_реакции=3, за_лицо=3, за_дорожку=4, за_снимок=5), чей(между_строками=2, рядом_с_датой=1, на_дате=0, над_датой=0, под_последней=0)
    eq("С1 ответ тянут за всю строку, от края до края экрана: за сообщение, пустое место с обеих сторон, ссылку, реакции, лицо, дорожку и снимок", {k: о["где"][k] for k in за}, за)
    eq("С2 между строками и рядом с датой тянется та, что ниже; за дату, выше первой и ниже последней — никакая", {k: о["где"][k] for k in мимо}, мимо)
    eq("С3 чужое — от 45 точек, своё — от 60; на пороге стучит, вернул — мягче, и ответа нет", о["порог"], [["", ""], ["medium", "ответ 1"], ["", ""], ["medium", "ответ 2"], ["medium,soft", ""]])
    eq("С4 вправо с пустого места — назад в список; вниз — лента листается", о["мимо"], {"вправо": ["назад"], "вниз": [[], []]})
    eq("С5 меню — у самого сообщения: пустое место сколько ни держи", (о["держат пустое"], о["держат сообщение"]), ([], [["меню", 1]]))
    eq("С6 ответить нельзя (выбирают, правят, пишут голосовое) — строка стоит", о["ответить нельзя"], [[], []])
    eq("С7 дорожка включённого голосового — перемотка, а сообщение под пальцем удалили — ничего", (о["играет голосовое"], о["сообщение убрали"]), (["перемотка"], []))
    eq("С8 тачпадом на компьютере то же: влево за всю строку; вправо с пустого места — назад, по сообщению — ответ", [о[k] for k in ("тачпад влево", "тачпад вправо", "тачпад вправо по сообщению")], [["ответ 1"], ["список"], ["ответ 1"]])


def порчи():
    Х, П, С, Б, В, Л, К, Т, Ф, Р = "ход", "переход", "связка", "буквы", "вид", "лист", "подъём", "вкладки", "просмотр", "строки"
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
        ("двойник под карточкой", Х, "[upper,sheet,level+1]", "[upper,sheet,level-2]"),
        ("двойника читают вслух", Х, " el.inert=true;el.setAttribute('aria-hidden','true')\n", " el.inert=true\n"),
        ("полоска двойника стоит", Х, " same.observe(part(real,'.pbLine'),{attributes:true,attributeFilter:['style']})\n", ""),
        ("двойник остался", Х, "   twin?.drop();twin=null\n", "   twin=null\n"),
        ("плеер чата в одежде карточки", Х, "[lower,below,level-1]", "[lower,sheet,level-1]"),
        ("в светлом чате плеер тёмный", Х, "/-day$/.test(el.dataset.wallpaper)?'day':'chat'", "'chat'"),
        ("обратно — с самого начала", Х, "     if(isBack&&fading?.playState==='running')return fading.reverse()\n", ""),
        ("плеер гаснет так же долго, как проступал", Х, "duration:isBack?225:325", "duration:325"),
        ("плеер проступил, а двойник остался", Х, "if(fading===mine&&mine.playbackRate>0&&!isBack)join()", "if(0)join()"),
        ("карточка уходит, а плеер уже один", Х, "if(fading===mine&&mine.playbackRate>0&&!isBack)join()", "if(fading===mine)join()"),
        ("проступает плеер чата", Х, "     split(sheet,below,level,true)\n     if(!twin)return\n", "     split(sheet,below,level)\n     if(!twin)return\n"),
        ("после полёта плееров два", Х, "mine.playbackRate>0&&!isBack)join()", "mine.playbackRate>0&&!isBack)0"),
        ("место отдано до езды", Х, "   if(isOn)bar.dataset.wait=''\n", ""),
        ("места так и не дали", Х, "   delete bar.dataset.wait\n", ""),
        ("передумали — экран прыгнул", Х, "const from=ride?ride.from+(ride.to-ride.from)*done:isOn?0:1", "const from=isOn?0:1"),
        ("плеер растёт, а содержимое уже стоит", Х, "     run(bar,fade,'::before'),\n     run(row,fade)\n", "     run(bar,fade,'::before')\n"),
        ("плеер выскочил", Х, "scale:String(Math.max(.001,p))", "scale:'1'"),
        ("стекло закреплённого стоит, а плеер едет", Х, "     run(pin,p=>({top:-high*p+'px'}),'::before'),\n", ""),
        ("у плеера над закреплённым свой край", Х, "run(bar,p=>({opacity:1,clipPath:'inset(0 0 '+high*(1-p)+'px 0)'}))", "run(bar,p=>({opacity:1,clipPath:'inset(0 0 '+high*p+'px 0)'}))"),
        ("вкладки не растут вместе с плеером", Х, "     run(tabs,p=>({bottom:-high*p+'px'}),'::before'),\n", ""),
        ("над закреплённым плеер встаёт сам по себе", Х, "pin=cardOf()?null:all.find(x=>x.matches('.pinBar'))", "pin=null"),
        ("закреплённое едет ещё и сдвигом", Х, "...all.filter(x=>x!==pin).map(el=>run(el,at))", "...all.map(el=>run(el,at))"),
        ("в две колонки список прыгает", Х, "x.roll.offsetWidth>=amt.clientWidth-2&&", ""),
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
        ("палец отняли, а карточка ушла", Х, "isUp?glide.free():glide.back()", "glide.free()"),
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
        ("у двойника плеера своё меню", Х, " for(const x of el.querySelectorAll('.seenOff'))x.remove()", " "),
        ("мышь отпустили за окном, а карточка едет", Х, "   if(!d.isOn&&e.pointerType==='mouse'&&!e.buttons){d=null;return}", "   "),
        ("первый кадр долгий — начало пропало", С, "requestAnimationFrame(now=>now-first>40?requestAnimationFrame(run):run())", "requestAnimationFrame(run)"),
        ("движение трогается в самом кадре", С, " const run=()=>setTimeout(fn)\n", " const run=fn\n"),
        ("пружина ленты круче, чем у приложения", С, "const SETTLE=[[.12,.3125,", "const SETTLE=[[.12,.4125,"),
        ("движение не ждёт первого кадра", С, " a.pause()\n if(setOff)", " if(setOff)"),
        ("снятое движение ожило", С, "if(x.playState==='paused')x.play()", "x.play()"),
        ("сжалось вдвое сильнее", С, "inset:15}", "inset:30}"),
        ("сжалось до нити", С, "Math.max(.7,1-PRESS.inset/el.offsetWidth)", "1-PRESS.inset/el.offsetWidth"),
        ("короткое касание дёрнуло сообщение", С, "  if(now<1)el.animate(", "  el.animate("),
        ("красим и чуть сдвинувшееся", С, "Math.abs(to-from)<60", "Math.abs(to-from)<6"),
        ("два течения цвета сразу", С, " stopTones()\n const box=feed", " const box=feed"),
        ("свои и чужие цвета перепутаны", С, "turn=mine?.48:.54", "turn=mine?.54:.48"),
        ("цвет так и остался чужим", С, "fill:to?'both':'backwards'", "fill:'both'"),
        ("кружок перекрашен", С, "||bub.matches('.photoOnly,.orb'))continue", ")continue"),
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
        ("запись: о местах говорим без нужды", С, "if(curtain.isOn)say('place',seat())", "say('place',seat())"),
        ("запись: вместо кадра — волна", С, "d.video?d.shot:d.bars", "d.bars"),
        ("запись: кружок назван голосовым", С, "item.round?'round.mp4':'voice.m4a'", "'voice.m4a'"),
        ("запись: своё поле не спрятано", "перо", "   compose.classList.add('taken')\n", ""),
        ("запись: поле прячут дважды", "перо", "   if(this.isOn)return\n", ""),
        ("запись: скрепка и кнопка гаснут на месте, не сжимаясь", "перо", "look(name==='write'?1:.3)", "look(1)"),
        ("курсор: прежний оттенок — Сафари его не переставит", "низ", "t.style.caretColor?'':'color-mix", "true?'':'color-mix"),
        ("курсор: трогаем поле, где его нет", "низ", "if(t&&t===focusedNode())t.style", "if(t)t.style"),
        ("жест: ведут в сторону, а лента едет", "держим", "e.cancelable&&isHeld(e)", "false"),
        ("жест: лента стоит и без жеста", "держим", "drag?.mode?drag.mode!=='ignore':", "drag?true:"),
        ("жест: открыли меню, а лента под пальцем едет", "держим", "root.querySelector('.msgMenu')&&", "false&&"),
        ("жест: меню не листается", "держим", "&&!e.target.closest('.msgMenu')", ""),
        ("жест: в приложении ленту держат двое", "держим", "if(!SLIDE?.isOn)", ""),
        ("запись: отпустил, а кнопка набухла", С, "for(const name of ['pointerup','pointercancel','lostpointercapture'])button", "for(const name of ['pointercancel','lostpointercapture'])button"),
        ("запись: закрытый чат ещё слушает", С, "if(scene===hear)scene=null;", ""),
        ("запись: закрыли, а приложение пишет", С, "if(curtain.isOn)say('drop')", "0"),
        ("запись: отмена и удаление — в одну корзину", С, "if(d.how==='cancel')bin(false,from)", "if(d.how==='cancel')bin(true)"),
        ("строка при ответе — цитата проступает заново", Б, "if(ref)parts.push(row?[ref,1]:[space,3])", "if(ref)parts.push([ref,1])"),
        ("пустой текст поехал", Б, "if(!row&&text.value)parts.push", "if(!row)parts.push"),
        ("складываем то, что не менялось", Б, "     if(!by)return false\n", ""),
        ("отправили: начало пути кнопки пропало", Б, "renderRef();fit();holdRow()\n", "renderRef();fit()\n"),
        ("конец поля кадра не ждёт", "низ", "if(a instanceof CSSTransition)whenSeen(a)", "if(a instanceof CSSTransition)a.play()"),
        ("конец поля: ждёт и чужое", "низ", "if(a instanceof CSSTransition)whenSeen(a)", "whenSeen(a)"),
        ("тень цитаты осталась", Б, "{write.append(gone);trimGone();setTimeout(()=>gone.remove(),400)}", "{write.append(gone);trimGone()}"),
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
        ("что изменилось в полёте — потеряно", Б, "   if(stale&&!aloft.size&&!destroyed){stale=false;oldFeed=null;paint()}\n", ""),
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
        ("вкладка: тает вся страница пакета", Т, "return end(play(part.sheet,", "return end(play(pane,"),
        ("вкладка: тает вдвое дольше", Т, "[{opacity:1},{opacity:0}],100,", "[{opacity:1},{opacity:0}],200,"),
        ("вкладка: новая проступает из темноты", Т, "   if(part.sheet)return end(", "   if(part.sheet)end("),
        ("вкладка: прежняя не тает", Т, "     if(glide)part.take(before,next)\n", ""),
        ("вкладка: раздел назван раньше времени", Т, "if(part.sheet!==inbox)layout.dataset.view=view", "layout.dataset.view=view"),
        ("вкладка: прежняя спрятана сразу", Т, "view==='chats'&&part.sheet!==pane", "view==='chats'"),
        ("вкладка: слой прежней остался", Т, "if(moving.includes(a))settleSection()", "if(moving.includes(a))0"),
        ("вкладка: убрана на полдороге", Т, "fill:'both'}),300)", "fill:'both'}),0)"),
        ("вкладка: прежняя прокрутка держит плеер", Т, "pageEnd?.abort();pageEnd=new AbortController()", "pageEnd=new AbortController()"),
        ("вкладка: раздел закрыли, а прокрутка жива", Т, " signal.addEventListener('abort',()=>pageEnd?.abort(),{once:true})\n", ""),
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
        ("«Отмена» ждёт, пока чат освободится", "нажатие", "(busy||sending)&&a!=='undoBack'", "busy||sending"),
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
        ("окно: клавиатура и меню трогаются разом", "меню", "typing?80:0))", "0))"),
        ("окно: меню ещё не показали, а время идёт", С, "const afterSeen=fn=>requestAnimationFrame(first=>{\n", "const afterSeen=fn=>fn(),нет=fn=>requestAnimationFrame(first=>{\n"),
        ("окно: меню закрыли, а фокус забрало", "меню", "if(!destroyed&&menu===mine)$('.mmRow',scene)", "if(!destroyed)$('.mmRow',scene)"),
        ("окно: меню ждёт и без клавиатуры", "меню", "typing?80:0))", "80))"),
        ("окно: меню жмётся над клавиатурой", В, ".tmBox.kbOver #amt :is(.overlay,.fdLayer,", ".tmBox.kbOver #amt :is(.overlay,.msgMenu,.fdLayer,"),
        ("окно: меню сообщения уходит вместе с окнами", "закрыть", "   if(modal==='options')shutMenu()\n", ""),
        ("окно: удаление пропадает разом", "закрыть", "   if(modal==='erase')shutErase()\n", ""),
        ("окно: вопрос пропадает разом", "закрыть", "   dropAsk()\n", ""),
        # Договор, поле и запись: слова, которых раньше не было.
        ("приложение: о проезде не обещано", "мост", "'trip', ", ""),
        ("приложение: «взялись пальцем» не разбирает", "экран", 'case "grab": touch.seize()', 'case "hold": touch.seize()'),
        ("приложение: край поля не сдвинут", "экран", "view.safeAreaInsets.bottom - dip)", "view.safeAreaInsets.bottom)"),
        ("приложение: круглую цитату не узнаёт", "экран", 'quote.isRound = data["quote"]["round"].isTrue', "quote.isRound = false"),
        ("поле: прежнему приложению — новый край", С, "app.caps.includes('foot')?14:0", "14"),
        ("поле: чей подъём — сказано, а на сколько — нет", С, "app.send('kb',{own:yes,dip:DIP})", "app.send('kb',{own:yes})"),
        ("поле: тень цитаты доезжает до края, а не до кнопки", "низ", "classList.contains('isFull')?0:46)", "classList.contains('isFull')?0:0)"),
        ("поле: тень цитаты складывают двое", "низ", "   gone._trim?.cancel()\n", ""),
        ("запись: снимка в цитате нет", С, "...(shot?{shot:", "...(false?{shot:"),
        ("запись: кружок в цитате квадратный", С, "shot.parentElement.matches('.isRound')", "false"),
        ("запись: поле заходит под кнопку", С, "   if(!compose.classList.contains('isFull'))field.w=button.offsetLeft-6-part('write').offsetLeft\n", ""),
        ("чат из поиска: в двойнике шапки не поиск", П, "     kit.list.classList.toggle('isSeeking',isSeeking)\n", ""),
        ("чат из поиска: вместо крестика кнопки списка", П, "(isSeeking?$('.reelRest',$('.inbox')):bar)", "(bar)"),
        # Проезд.
        ("проезд: слово уходит раньше раскладки", С, "if(top===undefined)go();else requestAnimationFrame(()=>requestAnimationFrame(go))", "go()"),
        ("проезд: едут к обоим местам по очереди", С, "go=()=>{if(mine===rides)app.send('trip',{y:top})}", "go=()=>app.send('trip',{y:top})"),
        ("проезд: чужую ленту тоже везёт приложение", С, "if(feed!==met||!app.caps.includes('trip'))return false", "if(!app.caps.includes('trip'))return false"),
        ("проезд: пружина страницы своя", Б, "PACE=.01457", "PACE=.01"),
        ("проезд: пружина приложения своя", "проезд", "static let pace = 14.57", "static let pace = 10"),
        ("проезд: страница навёрстывает кадр рывком", Б, "job.past+=Math.min(25,now-(job.last??now))", "job.past+=now-(job.last??now)"),
        ("проезд: приложение навёрстывает кадр рывком", "проезд", "static let step = 0.025", "static let step = 0.25"),
        ("проезд: новая цель — снова с места", Б, "const {speed}=was?spotOf(was):{speed:0}", "const {speed}={speed:0}"),
        ("проезд: близкую цель страница проскакивает", Б, "Math.min(speed,limit)", "speed"),
        ("проезд: близкую цель приложение проскакивает", "проезд", "min(speed, pace * left)", "speed"),
        ("проезд: середина не сложена", Б, "   fold(feed,rows,road)\n", ""),
        ("проезд: место сложенного — полем, и лента раздулась", В, "#amt .room>.feed::after{content:\"\";order:-1;flex:none;height:var(--road,0px)}", "#amt#amt .room>.feed{padding-top:calc(8px + var(--up) + var(--road,0px))}"),
        ("проезд: место сложенного ничем не занято", В, "#amt .room>.feed::after{content:\"\";order:-1;flex:none;height:var(--road,0px)}\n", ""),
        ("проезд: приехал — переписка прыгнула", Б, "     if(mark)feed.scrollTop+=mark.getBoundingClientRect().top-y\n", ""),
        ("проезд: взялись — под пальцем другое", Б, "const line=spot??feed.getBoundingClientRect().top", "const line=feed.getBoundingClientRect().top"),
        ("проезд: палец его не останавливает", Б, "     haltTrip(e)\n", ""),
        ("проезд: посреди дороги перерисовали", Б, "if(trip?.feed===feed){trip.again=true;return true}", ""),
        ("проезд: пришедшее в дороге не показано", Б, "   if(again)paint()\n", ""),
        ("проезд: приложение молчит — страница ждёт вечно", Б, "   job.timer=setTimeout(late,1200)\n", ""),
        ("проезд: приложение молчит — лента осталась где была", Б, "if(now===seen)return endTrip(true)", "if(now===seen)return endTrip()"),
        ("проезд: телефон занят — строки вернулись посреди дороги", Б, "if(now===seen)return endTrip(true)", "return endTrip()"),
        ("проезд: телефон занят — чат прыгнул, не доехав", Б, "if(now===seen)return endTrip(true)", "return endTrip(true)"),
        ("проезд: лента застряла — страница ждёт вечно", Б, "seen=now;job.timer=setTimeout(late,250)", "seen=now"),
        ("проезд: везут оба", Б, "if(!host.rise?.ride(feed,end))drive(job)", "host.rise?.ride(feed,end);drive(job)"),
        ("проезд: отправил издалека — чат прыгнул", Б, "far?travel(Infinity):bottom()", "bottom()"),
        ("проезд: отправил у самого низа — чат поехал", Б, "gap()>=95", "gap()>=5"),
        ("проезд: кружки в дороге играют", Б, "     film.pause();lulled.set(key,true)\n", ""),
        ("проезд: кружки просыпаются между закрепами", Б, "wakeRounds(isJump?900:250)", "wakeRounds(250)"),
        ("проезд: лента под пальцем, а её перерисовали", Б, "!held&&performance.now()-rolled>90", "performance.now()-rolled>90"),
        ("проезд: лента катится, а её перерисовали", Б, "!held&&performance.now()-rolled>90", "!held"),
        ("проезд: держат — новое так и не показано", Б, "waits>11||", ""),
        ("проезд: «меньше движения» — едет", Б, "if(reduced()||document.hidden||", "if(document.hidden||"),
        ("проезд: едет и на скрытой странице", Б, "if(reduced()||document.hidden||", "if(reduced()||"),
        # Список под шапкой.
        ("список: плеер отстаёт от него", "список", "()=>{lend();draw()}", "()=>{draw()}"),
        ("список: двойник плеера остался", "список", "if(!isHeld)idle=setTimeout(home,160)", ""),
        ("список: под пальцем плеер отстаёт", "список", "if(!isHeld)idle=", "idle="),
        ("список: двойник у плеера из карточки", "список", "deck.dataset.seat||'wait' in deck.dataset||", "'wait' in deck.dataset||"),
        ("список: плеер лёг на вкладки", "список", ".top+kinds+'px'", ".top+'px'"),
        ("список: шапка цвета закреплённых всегда", "список", "share((low-roll.scrollTop)/high)*full", "full"),
        ("список: цвет пропадает рывком", "список", "   if(!calm)fade()\n", ""),
        ("список: закончили искать, а показано найденное", "список", "const close=()=>seek(false,clean)", "const close=()=>seek(false)"),
        ("список: найденное показано с середины", "список", "   roll.scrollTop=0;mark()\n", "   mark()\n"),
        ("список: клавиатура осталась", "список", "input.value='';input.blur()", "input.value=''"),
        ("список: строки под поиском прыгают", "список", "from(was[i].top,now[i].top)", "from(0,0)"),
        ("список: в соседней папке поиск раскрылся", "список", "return isShut(now)===isShut(saved)?saved:isShut(now)?FOLD.high:0", "return saved"),
        ("список: поиск остался на полпути", "складка", "timer=setTimeout(rest,120)", "timer=0"),
        ("список: поиск не вернуть", "складка", "top:y<FOLD.high/2?0:FOLD.high", "top:FOLD.high"),
        ("список: поиск вырывается из-под пальца", "складка", "if(isHeld||isOff()||", "if(isOff()||"),
        ("список: отпустили, а поиск ждёт", "складка", "performance.now()-last.at>90||Math.abs(speed)<=FOLD.slow?rest():0", "0"),
        ("список: бросили, а поиск его тормозит", "складка", "performance.now()-last.at>90||Math.abs(speed)<=FOLD.slow?rest():0", "rest()"),
        ("список: ищут, а поле складывается", "складка", "const k=isOff()?0:", "const k="),
        # Карточка из шапки чата.
        ("карточка из шапки: оголяет чат", "карточка", "open:{ms:440,bounce:.28}", "open:{ms:440,bounce:.6}"),
        ("карточка из шапки: содержимое едет с её краем", "карточка", "(l,t,r,b)=>[r,b]]", "(l,t,r,b)=>[0,0]]"),
        ("карточка из шапки: «назад» — рывком от края", "карточка", "const way=ticks(t,0,UNFOLD.shut,speed)", "const way=ticks(1,0,UNFOLD.shut)"),
        ("карточка из шапки: «назад» — с места", "карточка", "const way=ticks(t,0,UNFOLD.shut,speed)", "const way=ticks(t,0,UNFOLD.shut)"),
        ("карточка из шапки: плашка не вернулась", "карточка", " head.classList.remove('lent')\n", ""),
        ("карточка из шапки: двойники остались", "карточка", " for(const el of flight.twins)el.remove()\n", ""),
        ("карточка в руке: уходит из-под пальца", "карточка", "x:anchor.x*(1-s)+", "x:"),
        ("карточка в руке: сжимается в точку", "карточка", "Math.max(UNFOLD.least,1-UNFOLD.shrink*far/W)", "(1-UNFOLD.shrink*far/W)"),
        ("карточка в руке: не отпустить до половины", "карточка", "enough:.3,", "enough:.5,"),
        ("карточка в руке: не бросить", "карточка", "fling:300}", "fling:3000}"),
        ("карточка в руке: палец отняли, а она ушла", "карточка", "if(isUp&&(x>", "if((x>"),
        ("карточка в руке: вернулась рывком", "карточка", "films=way.map(w=>looks(partOf(at,w),fade*w))", "films=way.map(w=>looks(still,0))"),
        # Кнопка записи.
        ("знак записи: нажали посреди — рывок", "знак", "from=svg._p", "from=1-to"),
        ("знак записи: прежний ход не снят", "знак", "cancelAnimationFrame(svg._turn);svg._clock?.cancel()", ""),
        ("кнопка записи: набухает рывком", "знак", "const now=parseFloat(getComputedStyle(button).scale)||1", "const now=1"),
        ("кнопка записи: два движения разом", "знак", " button._swell?.cancel()\n", ""),
        ("кнопка записи: садится без пружины", "знак", "{scale:1+.07*by,offset:.78", "{scale:1,offset:.78"),
        # Сообщение меняет размер.
        ("расшифровка: в конце чата ушла вниз", "речь", "if(isEnd)feed.scrollTop=feed.scrollHeight", "if(isEnd);"),
        ("расшифровка: соседи прыгают", "речь", "if(Math.abs(by)>.5)moodStage.push(stopper(motion(el,[{translate:still(0,by)}", "if(false)moodStage.push(stopper(motion(el,[{translate:still(0,by)}"),
        ("расшифровка: слова съезжают", "речь", "     glideTo(text.firstElementChild,0,down)\n", ""),
        ("расшифровка: слова под временем", "речь", "Math.ceil(time.offsetWidth)+3+'px'", "'0px'"),
        ("расшифровка: время не отошло вниз", "речь", "time?'-11.5px':'0px'", "'0px'"),
        ("расшифровка: свернули, а она осталась", "речь", "()=>copy.remove()))", "()=>{}))"),
        ("кружок: сел, а чат прыгнул", "речь", "   else if(Math.abs(hold)>.3)feed.scrollTop+=hold\n", ""),
        ("кружок: растёт из середины", "кружок", "note.style.transformOrigin=own?'100% 100%':'0 100%'", "note.style.transformOrigin='50% 50%'"),
        ("кружок: прыгает к своему размеру", "кружок", "scale:a.width/b.width", "scale:1"),
        ("кружок: играет у края экрана", "кружок", "centre:isCentred&&note,", ""),
        ("кружок: другой обрывает этот", "кружок", "   note._moves.push(stopper(motion(note,", "   moodStage.push(stopper(motion(note,"),
        ("кружок: два движения разом", "кружок", "{for(const stop of (note._moves||=[]).splice(0))stop()}", "{(note._moves||=[]).splice(0)}"),
        ("малый кружок: не бросить", "кружок", "Math.hypot(vx,vy)>=500", "false"),
        ("малый кружок: летит от лёгкого толчка", "кружок", "Math.hypot(vx,vy)>=500", "Math.hypot(vx,vy)>=100"),
        ("малый кружок: углы перепутаны", "кружок", "Math.atan2(-vy,vx)", "Math.atan2(vy,vx)"),
        ("малый кружок: за край не выбросить", "кружок", "stopTrack();return}", "return}"),
        ("малый кружок: угол забыт", "кружок", "   Object.assign(corner,{x:(to||side)", "   Object.assign({...corner},{x:(to||side)"),
        ("малый кружок: нажатие его двигает", "кружок", "e.clientY-hand.from[1])>6", "e.clientY-hand.from[1])>0"),
        ("малый кружок: пропадает", "кружок", "{translate:awayFrom(el)}],300,{easing:CALM,fill:'both'}", "{translate:still(x,y)}],300,{easing:CALM,fill:'both'}"),
        # Вопрос и меню сообщения.
        ("вопрос: фокус мимо главной кнопки", "вопрос", "($('.main',card)||all.at(-1))", "all.at(-1)"),
        ("вопрос: фокус не ходит по кругу", "вопрос", "all[(all.indexOf(focusedNode())+way+all.length)%all.length]", "all[Math.max(0,Math.min(all.length-1,all.indexOf(focusedNode())+way))]"),
        ("вопрос: увёл палец, а нажалось", "вопрос", "const key=e.type==='pointerup'?under(e):null", "const key=e.type==='pointerup'?under(e)||all[0]:null"),
        ("вопрос: палец отняли, а нажалось", "вопрос", "const key=e.type==='pointerup'?under(e):null", "const key=under(e)"),
        ("вопрос: нажалось дважды", "вопрос", "     dropClick()\n", ""),
        ("меню: нажатие вдогонку досталось сообщению под ним", "меню", "     dropClick()\n", ""),
        ("меню: новое касание сразу после — не слышно", "меню", "window.addEventListener('pointerdown',done,true);", ""),
        ("меню: после него не нажать клавишей", "меню", "if(e.detail){e.preventDefault();e.stopPropagation()}", "{e.preventDefault();e.stopPropagation()}"),
        ("меню: лишнее нажатие глотается и через минуту", "меню", ";setTimeout(done,400)\n", "\n"),
        ("меню: отпустили строку — телефон щёлкнул ещё раз", "меню", "light(null,true)", "light(null)"),
        ("меню: палец отняли, а строка сработала", "меню", "const el=e.type==='pointerup'&&isOn()?on:null", "const el=isOn()?on:null"),
        ("вопрос: уходящий можно нажать", "вопрос", "   for(const key of $$('button',card))key.removeAttribute('data-action')\n", ""),
        ("вопрос: гаснет с полной яркости", "вопрос", "askGlow(card,shown,0,", "askGlow(card,1,0,"),
        ("вопрос: светлый поверх тёмной карточки", "вопрос", "!$$('.groupProfile,.profileScreen,.callProfile').some(x=>x.offsetWidth)&&", ""),
        ("вопрос: закрытая карточка держит его тёмным", "вопрос", ".some(x=>x.offsetWidth)", ".length"),
        ("вопрос: тёмный над дневным чатом", "вопрос", ".endsWith('-day'))", ".endsWith('-noch'))"),
        ("вопрос: остался висеть", "вопрос", "const done=()=>ghost.remove()", "const done=()=>{}"),
        ("вопрос: садится без движения", "вопрос", "[{scale:ASK.from},{scale:1}]", "[{scale:1},{scale:1}]"),
        ("меню: ответили — сообщение обгоняет поле", "меню", "EXITS={respond:'ride',", "EXITS={"),
        ("меню: пересылают, а сообщение ещё летит", "меню", "forward:'drop'}", "forward:'ride'}"),
        ("меню: клавиатура не вернулась", "меню", "   if(it.typing&&(!how||how==='react'))$('.entry')?.focus({preventScroll:true})\n", ""),
        ("меню: клавиатура выскочила сама", "меню", "if(it.typing&&(!how||how==='react'))", "if(!how||how==='react')"),
        ("меню: сообщение село на прежнее место", "меню", "aim={x:aim.x+x,y:aim.y+y}", "aim={...aim}"),
        ("меню: сдвиг в пути не заметило", "меню", "if(Math.abs(x-off.x)+Math.abs(y-off.y)>.5){", "if(!flight.currentTime&&Math.abs(x-off.x)+Math.abs(y-off.y)>.5){"),
        ("меню: сообщения нет, а оно летит", "меню", "     if(!row.isConnected)return end()\n", ""),
        ("меню: уходит за низ экрана", "меню", "   y-=Math.max(0,y+b.height+8+menu.h-low)\n", ""),
        ("меню: полоса реакций заехала под шапку", "меню", "let y=Math.max(b.top,high)", "let y=b.top"),
        ("удалённое рассыпается не на своём месте", "меню", "{transform:'translate('+x+'px,'+y+'px)'}]:[{},{}]", "{transform:'none'}]:[{},{}]"),
        ("фото: чат стоит, пока смотрят", Ф, "   sink(1)\n   // Сперва", "   // Сперва"),
        ("фото: клавиатура уходит раньше снимка", Ф, "   reduced()?lead():onTheWay(lead)\n", "   view.focus({preventScroll:true});reduced()?lead():onTheWay(lead)\n"),
        ("фото: клавиатура уходит вместе с кнопками", Ф, "    requestAnimationFrame(()=>setTimeout(()=>{if(!closing&&!life.signal.aborted)view.focus({preventScroll:true})}))", "    view.focus({preventScroll:true})"),
        ("фото: закрыли, а курсор забрало", Ф, "{if(!closing&&!life.signal.aborted)view.focus(", "{if(!life.signal.aborted)view.focus("),
        ("фото: чат отходит слишком глубоко", Ф, "deep:.06", "deep:.12"),
        ("фото: середина едет не быстрее сторон", Ф, "move:210", "move:250"),
        ("фото: обрезанный растёт ровно", Ф, "scale:r.w/base.w+' '+r.h/base.h", "scale:r.w/base.w+' '+r.w/base.w"),
        ("фото: копия в чате тает слишком долго", Ф, "after(run(el,[{opacity:1},{opacity:0}],VIEW.grow,", "after(run(el,[{opacity:1},{opacity:0}],900,"),
        ("фото: копия без углов пузыря", Ф, "if(off<3)out[i]=", "if(off<0)out[i]="),
        ("фото: летит туда, где пузырь стоит в глубине", Ф, "   if(k!==1){\n", "   if(false){\n"),
        ("фото: открыли, а снимок виден и в чате", Ф, "   away?.classList.add('pvAway');", "   "),
        ("фото: время осталось над пустым местом", Ф, "away?.closest('.bub.over')?.classList.add('pvGone')", ""),
        ("фото: соседние встают, пока этот летит", Ф, "   hide()\n   if(isFirst)return\n", "   hide()\n   if(isFirst)return sides()\n"),
        ("фото: целый раскрывается в полёте", Ф, "    await landed  ", "    await 0  "),
        ("фото: кнопки раньше снимка", Ф, "   reduced()?lead():onTheWay(lead)", "   lead()"),
        ("фото: то, что уже в чате, грузим заново", Ф, "const img=!isOwn&&shown(item),src=", "const img=null,src="),
        ("фото: адрес умер — и всё", Ф, "show().catch(()=>valid()&&show(true)).catch(", "show().catch("),
        ("фото: «Загрузить ещё раз» молчит", Ф, "   case 'Retry':unmount(items[index].id);return mount(index)\n", ""),
        ("фото: чёрный отстаёт от пальца", Ф, "shade:80", "shade:160"),
        ("фото: кнопки тают вместе с чёрным", Ф, "keys:50", "keys:80"),
        ("фото: тянут, а чат стоит", Ф, "   sink(1-Math.min(1,a/VIEW.pull.chat),0)\n", ""),
        ("фото: закрывается и не спеша", Ф, "speed:1,back", "speed:.3,back"),
        ("фото: палец остановился, а снимок улетел", Ф, "past.filter(([t])=>now-t<100)", "past.filter(()=>true)"),
        ("фото: сорванное касание закрывает", Ф, "||!isLost&&Math.abs(drop)>h/4", "||Math.abs(drop)>h/4"),
        ("фото: тянуть надо до половины", Ф, "Math.abs(drop)>h/4?", "Math.abs(drop)>h/2?"),
        ("фото: вернулся, а чат остался впереди", Ф, "view.style.removeProperty('--pv-on');sink(1)\n", "view.style.removeProperty('--pv-on')\n"),
        ("фото: взяли на возврате — прыгнул", Ф, "   if(back){\n", "   if(false){\n"),
        ("фото: летит обратно, а чат ещё занят", Ф, "   leave()\n  }\n\n  // ── снимки", "  }\n\n  // ── снимки"),
        ("фото: летит обратно, а «назад» ещё его", Ф, "active:()=>!!session&&!session.isLeaving", "active:()=>!!session"),
        ("фото: смахнули — чёрный пропал разом", Ф, "ms=speed?200:100", "ms=100"),
        ("фото: смахнули — прыгнул на середину", Ф, "middle(it.frame.getBoundingClientRect())", "full(it)"),
        ("фото: удалённый летит в пузырь", Ф, "spot=!isAway&&now?spotOf(index):null", "spot=now?spotOf(index):null"),
        ("фото: летит в пузырь за краем экрана", Ф, "||spot.y-spot.h/2>=seen.bottom||spot.y+spot.h/2<=seen.top)", ")"),
        ("фото: раздел закрыли, а чат в глубине", Ф, "if(!closing)sink(0,0)", ""),
        ("фото: копия осталась в чате", Ф, "   reveal();twin?.remove();", "   reveal();"),
        ("фото: листают, а имя прежнее", Ф, "   sides();dress(i>from)\n", "   sides()\n"),
        ("фото: пусто у прежнего снимка", Ф, "   if(!it)mount(i)\n   hide()\n", "   if(!it)mount(i)\n   if(isFirst)hide()\n"),
        ("фото: счёт висит всегда", Ф, "tagTimer=setTimeout(()=>tag.classList.remove('isOn'),VIEW.tag)", ""),
        ("фото: дальние снимки копятся", Ф, "if(!near.has(id))unmount(id)", "{}"),
        ("фото: лента чужого альбома осталась", Ф, "   if(old){\n    old.inert=true\n", "   if(false){\n    old.inert=true\n"),
        ("фото: стрелка листает не туда", Ф, "(e.key==='ArrowLeft'?-1:1)", "(e.key==='ArrowLeft'?1:-1)"),
        ("фото: нажали у края — кнопки пропали", Ф, "isSide=p.x<VIEW.edge||p.x>w-VIEW.edge", "isSide=false"),
        ("фото: второго нажатия не ждут", Ф, "tap:160", "tap:20"),
        ("фото: два нажатия — только вдвое", Ф, "zoom:3,near", "zoom:2,near"),
        ("фото: крупнее от середины, а не от пальца", Ф, "zoomTo(z,p.x-(p.x-zoom.x)*k,p.y-(p.y-zoom.y)*k,ms)", "zoomTo(z,0,0,ms)"),
        ("фото: крупный закрывается вниз", Ф, "    if(zoom.z>1)hold={", "    if(false)hold={"),
        ("фото: щипок без предела", Ф, "z>top?top*(z/top)**.35:z", "z"),
        ("фото: отпустили крупнее предела", Ф, "z=limit(zoom.z,1,most(it))", "z=zoom.z"),
        ("фото: меню поверх меню", Ф, "if(closing||menu?.isOpen||!rows.length)return", "if(closing||!rows.length)return"),
        ("фото: «назад» закрывает всё разом", Ф, "menu?.isOpen?menu.shut():dismiss()", "dismiss()"),
        ("фото: альбом уходит без вопроса", Ф, "   if(n<2)return then(mine)\n", "   return then(n?ids:mine)\n"),
        ("фото: «Эту фотографию», а берёт все", Ф, "then(name==='all'?ids:mine)", "then(ids)"),
        ("фото: «Переслать» там, где нельзя", Ф, "$('.pvForward').hidden=!may.forward;", ""),
        ("фото: не сохранилось — и не стукнуло", Ф, "FEEL('error');", ""),
        ("фото: сбой чужими словами", Ф, "/[а-яё]/i.test(e?.message||'')?e.message:'Не удалось сохранить фото'", "e.message"),
        ("фото: в ленте все одинаковые", Ф, "near=isFlat?0:Math.max(0,1-Math.abs(i-p))", "near=0"),
        ("фото: та же подпись уходит и приходит", Ф, "   if(!isFirst&&was===text)return\n", ""),
        ("фото: прежняя подпись остаётся", Ф, "fill:'forwards'}),()=>old?.remove())\n   if(text)", "fill:'forwards'}),()=>{})\n   if(text)"),
        ("фото: прислали новое — открыт другой", Ф, "   const at=ids.indexOf(id)\n", "   const at=-1\n"),
        ("фото: чат перерисовали — снимок там снова виден", Ф, "caption(items[index].caption||'');return hide()}", "caption(items[index].caption||'');return}"),
        ("фото: не осталось снимков, а чёрный экран стоит", Ф, "   if(!fresh.length)return dismiss({isAway:true})\n", "   if(!fresh.length)return\n"),
        ("фото: повернули, а размер прежний", Ф, "   for(const one of cards.values())size(one)\n", ""),
        ("фото: «Меньше движения», а чат уходит вглубь", Ф, "   if(!el||reduced())return\n", "   if(!el)return\n"),
        ("фото: вчерашнее без часа", Ф, "ago(1)?'вчера':''", "''"),
        ("список: строка едет под остальными", Р, "!!ride&&way>0===isUp", "false"),
        ("список: открепили — поверх едут остальные", Р, "const isUp=ways.filter(y=>y>0).length<=ways.filter(y=>y<0).length", "const isUp=true"),
        ("список: едет через сто экранов", Р, "Math.max(-far,Math.min(far,places.get(row.dataset.key)-row.offsetTop))||0", "places.get(row.dataset.key)-row.offsetTop||0"),
        ("список: новый чат выскакивает", Р, "return void(prev.size&&motion(row,[{opacity:0},{opacity:1}],250,{easing:'ease-in-out'}))", "return"),
        ("список: пришёл впервые — и весь проступает", Р, "void(prev.size&&motion(", "void(motion("),
        ("список: перебили на ходу — прыгнула", Р, "(row._ride?.playState==='running'?", "(false?"),
        ("список: доехала, а лежит поверх", Р, "     ride?.finished.then(over,over)\n", ""),
        ("список: движение убрано, а строка помечена", Р, "!!ride&&way>0===isUp", "!!way&&way>0===isUp"),
        ("список: счётчик появился без прыжка", Р, "grow(320,[0],[1.2,.625],[1])", "grow(320,[0],[1])"),
        ("список: чат без звука прыгает", Р, "const isLoud=!$('.rowMuted',row)", "const isLoud=true"),
        ("список: убавилось, а вздрогнул", Р, "if(isLoud&&parseInt(now.textContent)>parseInt(was.textContent))", "if(isLoud)"),
        ("список: прочитали — счётчик пропал разом", Р, "   if(!now){\n", "   if(!now)return\n   if(!now){\n"),
        ("список: сжавшийся счётчик остался", Р, "const over=()=>was.remove()", "const over=()=>{}"),
        ("список: число то же, а цифры поехали", Р, "||was?.textContent===now?.textContent", ""),
        ("список: два числа друг на друге", Р, "const over=()=>{now.textContent=text}", "const over=()=>{}"),
        ("лента: пришедшее поднимается чуть-чуть", "приход", "const way=offset>1&&offset<boundary.height?offset:Math.min(rect.height,boundary.height/2)", "const way=48"),
        ("лента: пришедшее не проступает", "приход", ",opacity:k}", "}"),
        ("лента: длинное едет через весь экран", "приход", "Math.min(rect.height,boundary.height/2)", "rect.height"),
        ("лента: прежние едут своей кривой", "приход", ":motion(node,stages(SETTLE,k=>({translate:'0px '+offset*(1-k)+'px'})),400", ":motion(node,[{translate:'0px '+offset+'px'},{translate:'0px 0px'}],400"),
        ("ответ: тянется только само сообщение", "жесты", "if(!d.b&&x<0&&d.isRow){", "if(false){"),
        ("ответ: за ссылку не тянется", "жесты", ":is(a,video,audio):not(.feed *)", "a,video,audio"),
        ("ответ: за дату тянется соседняя", "жесты", "!el.closest('.day,.older')", "true"),
        ("ответ: место у даты ничьё", "жесты", "box(day?.matches('.day')?day:row).top-12<=d.startY", "box(row).top-12<=d.startY"),
        ("ответ: тянется из пустоты над перепиской", "жесты", "box(day?.matches('.day')?day:row).top-12<=d.startY", "true"),
        ("ответ: номер не той строки", "жесты", "d.mid=+row.dataset.mid", "d.mid=1"),
        ("ответ: держат пустое место — меню", "жесты", "const b=feed&&(bubbleAt(el)||", "const b=feed&&(bubbleAt(el)||el.closest('.line')?.querySelector('.bub')||"),
        ("ответ: отвечать нельзя, а строка едет", "жесты", "takeRow(d,x)&&allowReply(d.mid)", "takeRow(d,x)"),
        ("ответ: тачпадом за пустое место не тянется", "жесты", "(horizontal<0?hit.edge||hit.plain:hit.isRow)", "(horizontal<0&&(hit.edge||hit.plain))"),
        ("ответ: дорожка голосового тянет ответ", "жесты", "if(d.rail&&scrub.start(d.mid)){", "if(false){"),
        ("ответ: своё срывается раньше", "жесты", "d.threshold=own?60:45", "d.threshold=45"),
        ("ответ: вернул, а ответ поставлен", "жесты", "if(d.delta>=d.threshold&&d.b.isConnected&&allowReply(d.mid))", "if(d.b.isConnected&&allowReply(d.mid))"),
        ("ответ: вправо с пустого места — ответ, а не назад", "жесты", "}else if(d.pass&&x>0){", "}else if(false){"),
        ("ответ: на пороге не стучит", "жесты", "feelEdge(d,d.delta,d.threshold,haptic,'medium')", "")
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
                      ("З. окна и меню", lambda eq, o: окна(eq, тексты, o)), ("И. проезд по переписке", lambda eq, o: проезд(eq, тексты, o)), ("К. список под прозрачной шапкой", список), ("Л. карточка из шапки чата", из_шапки), ("М. кнопка записи", знак),
                      ("Н. сообщение меняет размер", размер), ("О. вопрос и меню сообщения", вопросы), ("П. фото во весь экран", просмотр), ("Р. собеседник пишет", собеседник), ("С. ответ свайпом", ответ)):
        if not порчен:
            print(f"── {глава} " + "─" * (60 - len(глава)))
        try:
            f(eq, o)
        except (KeyError, TypeError, IndexError, AttributeError) as e:
            return провалы, f"прогон упал: {type(e).__name__} {e} {сбои}"
    eq("С9 ничего не сломалось по дороге", (o["__беды"], сбои), ([], {}))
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
    print("── Т. порчи ─────────────────────────────────────────────────────")
    with ThreadPoolExecutor(4) as ex:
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
