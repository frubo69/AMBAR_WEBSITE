"""Клавиатура в приложении STAR на айфоне: формы и чат едут за ней, а не прыгают (владелец, 31 дек 2026:
«чтоб все летало максимально плавно было»).

Правило. Клавиатуру ведёт приложение и говорит о ней странице словом `kb`; страница остаётся во весь рост,
а подвал формы, лента и поле чата поднимаются слоями. Слои двигает само приложение: страница подписывает их
ячейками матрицы, от которых картинка не меняется. В телеграме и в браузере всего этого нет — там по-старому.

  А. Договор: страница пишет в те же ячейки, которые читает KeyboardLift.swift; слова `kb` у обеих сторон одни;
     файл клавиатуры подключён тремя приложениями, и номер версии поднят.
  Б. vendor/ambar-kb.js в node, на странице из прямоугольников: шапка, лента с полями, подвал с кнопкой.
     Раскладку считает тест, как считал бы браузер, — и высокую, и примерочную короткую.
  В. team_ui/adapter.js, makeRise: чат из ленты и поля, две раскладки, слова приложению при входе и выходе.
  Г. Чуткость: порчи. Поймана — только провалом пункта, а не тем, что прогон упал.

Как это выглядит на экране, смотрели по кадрам съёмки в симуляторе айфона; здесь — чтобы не разошлось потом.

    python3 tools/test_app_keyboard.py [--порча=<слово>]
"""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ФАЙЛЫ = {"клавиатура": "vendor/ambar-kb.js", "связка": "team_ui/adapter.js", "вид": "team_ui/host.css", "сборка": "vendor/ambar-team.js",
         "STAR": "owner/index.html", "оператор": "operator/index.html", "водитель": "driver/index.html"}
ПРИЛОЖЕНИЕ = {"слои": "ios/STAR/Page/KeyboardLift.swift", "мост": "ios/STAR/Page/Bridge.swift", "экран": "ios/STAR/Page/PageScreen.swift"}
ВСЕГО = [0]

JS = r"""
const vm = require('vm'), D = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {}, БЕДЫ = [];
process.on('unhandledRejection', e => { БЕДЫ.push('обещание: ' + (e && e.message || e)); });
for(const [имя, код] of Object.entries(D)){
  try{ new vm.Script(код); }catch(e){ console.log(JSON.stringify({__разбор: имя + ': ' + e.message})); process.exit(0); }
}
const ЭКРАН = 956, КЛ = 300, круг = x => Math.round(x * 100) / 100;

// Матрица слоя: нам нужны только сдвиг и то, плоская ли она.
class DOMMatrix { constructor(t){ const n = (String(t || '').match(/-?[\d.]+(?:e-?\d+)?/g) || []).map(Number), d3 = /^matrix3d/.test(t || '');
  const m = d3 ? n.slice(1) : n; this.is2D = !d3; this.a = m[0] ?? 1; this.b = m[1] ?? 0; this.c = (d3 ? m[4] : m[2]) ?? 0; this.d = (d3 ? m[5] : m[3]) ?? 1;
  this.e = (d3 ? m[12] : m[4]) ?? 0; this.f = (d3 ? m[13] : m[5]) ?? 0; } }
// Ячейки, как их назовёт Swift: m31 — третья строка, первый столбец.
const ячейки = t => { const n = (String(t || '').match(/-?[\d.]+(?:e-?\d+)?/g) || []).slice(1).map(Number); return n.length === 16 ? {метка: n[8], доля: n[9], было: круг(n[11] * 1e6), вниз: круг(n[13]), поднято: круг(n[14] * 1e6)} : null; };

function мир({мост, поле = 8, дыра = false, рядов = 10, занят = false, своя = '', шторка = false, окноПоверх = false, ужимается = false, прячется = false, полоса = 0, хвост = 0} = {}){
  let окно = ЭКРАН, номер = 0; const LOG = [], слуш = {}, кадры = [], таймеры = new Map(), глаза = [];
  const стиль = () => { const p = {}; return new Proxy({}, {
    get(_, k){ return k === 'setProperty' ? (n, v) => { p[n] = String(v); } : k === 'removeProperty' ? n => { delete p[n]; } : k === 'getPropertyValue' ? n => p[n] || '' : k === '__всё' ? p : p[k] || ''; },
    set(_, k, v){ if(v === '') delete p[k]; else p[k] = String(v); return true; }}); };
  const классы = () => { const s = new Set(); return {add: x => s.add(x), remove: x => s.delete(x), contains: x => s.has(x), toggle(x, on){ if(on) s.add(x); else s.delete(x); return on; }, список: () => [...s]}; };
  class Узел {
    constructor(tag, {место, css = {}, поле: ввод = null, текст = ''} = {}){ this.tagName = tag.toUpperCase(); this.место = место; this.css = css; this.ввод = ввод; this.textContent = текст; this.children = []; this.parentElement = null;
      this.style = стиль(); this.dataset = {}; this.classList = классы(); this.attrs = {...(ввод || {})}; this._прокрутка = 0; this.движется = false; this.type = ввод ? ввод.type || 'text' : ''; this.id = ''; this.isConnected = true; this.value = ''; this.слуш = {}; }
    append(...a){ for(const e of a){ e.parentElement = this; this.children.push(e); } return this; }
    appendChild(e){ this.append(e); return e; }
    getAttribute(k){ return k in this.attrs ? this.attrs[k] : null; } hasAttribute(k){ return k in this.attrs; } setAttribute(k, v){ this.attrs[k] = String(v); }
    matches(s){ return !!this.ввод && s.includes('input'); }
    contains(e){ for(; e; e = e.parentElement) if(e === this) return true; return false; }
    get childElementCount(){ return this.children.length; } get lastElementChild(){ return this.children.at(-1) || null; }
    get низ(){ return parseFloat(this.style.paddingBottom || this.css.paddingBottom || 0); }
    get clientHeight(){ return this === root ? окно : this.место ? this.место()[1] : 0; }
    get scrollHeight(){ return this.рост ? Math.max(this.рост() + this.низ, this.clientHeight) : this.clientHeight; }
    get scrollTop(){ this._прокрутка = Math.min(this._прокрутка, Math.max(0, this.scrollHeight - this.clientHeight)); return this._прокрутка; } set scrollTop(v){ this._прокрутка = Math.max(0, Math.min(v, this.scrollHeight - this.clientHeight)); }
    scrollTo({top, behavior}){ this.scrollTop = top; if(behavior === 'smooth') LOG.push(['плавно', круг(top)]); }
    getBoundingClientRect(){ if(!this.место || this.style.display === 'none') return {top: 0, bottom: 0, left: 0, right: 0, width: 0, height: 0}; const [y, h] = this.место(); let dy = 0;
      for(let e = this; e; e = e.parentElement) if(e !== body) dy += new DOMMatrix(e.style.transform).f || 0;
      return {top: y + dy, bottom: y + h + dy, left: 0, right: 440, width: 440, height: h}; }
    getClientRects(){ return this.getBoundingClientRect().height ? [1] : []; }
    getAnimations(){ return this.движется ? [{playState: 'running'}] : []; }
    checkVisibility(){ return true; } compareDocumentPosition(e){ return body.children.indexOf(this) < body.children.indexOf(e) ? 4 : 2; }
    addEventListener(t, f){ (this.слуш[t] = this.слуш[t] || []).push(f); } scrollIntoView(){ LOG.push(['в середину']); } focus(){} blur(){ уйти(); } remove(){ this.isConnected = false; }
  }
  const root = new Узел('html'), body = new Узел('body'), head = new Узел('head'); root.append(head, body); body._css = ''; Object.defineProperty(body.style, 'cssText', {});
  const телоСтиль = {прежний: '', get cssText(){ return this.прежний; }, set cssText(v){ this.прежний = v; }, paddingBottom: ''}; body.style = телоСтиль;
  // Короткую раскладку страница примеряет матрицей и высотой у body — тогда и считаем её короткой.
  const рост = () => { const m = /height:(\d+(?:\.\d+)?)px!important/.exec(телоСтиль.cssText); if(m) LOG.push(['примерка', +m[1]]); return m ? +m[1] : окно; };
  body.место = () => [0, рост()];
  const ПОДВАЛ = 90, ШАПКА = 100, РЯД = 90, вкладки = () => root.classList.contains('kb') ? 0 : полоса;   // печатают — полосы вкладок нет
  const лист = new Узел('div', {место: () => [0, рост()], css: {position: 'fixed'}}), шапка = new Узел('div', {место: () => [0, ШАПКА], текст: 'Перевод'});
  const лента = new Узел('div', {место: () => [ШАПКА, рост() - ШАПКА - ПОДВАЛ - вкладки()], css: {overflowY: 'auto', paddingBottom: '0px'}}); лента.рост = () => рядов * РЯД + (рост() < окно ? 0 : хвост);   // `хвост` — низ, которого в короткой странице нет
 
  const поля = []; for(let i = 0; i < рядов; i++){ const y = () => ШАПКА + i * РЯД - лента.scrollTop; const ряд = new Узел('div', {место: () => [y(), РЯД]});
    if(i === 0 || i === поле || i === 1){ const п = new Узел('input', {место: () => [y() + 20, 50], поле: {inputmode: i === 1 ? 'text' : 'decimal'}}); ряд.append(п); поля.push(п); } лента.append(ряд); }
  // Кнопка, прижатая к низу ленты: лента короче — кнопка выше, а докручивать нечего. И подсказка, которой в короткой странице нет.
  let прижата = null; if(ужимается){ прижата = new Узел('div', {место: () => [рост() - ПОДВАЛ - 120, 110]}); прижата.append(new Узел('button', {место: () => [рост() - ПОДВАЛ - 70, 60], текст: 'Выдать'})); лента.append(прижата); }
  if(прячется) лента.append(new Узел('p', {место: () => рост() < окно ? [0, 0] : [780, 40], текст: 'Подсказка'}));
  const подвал = new Узел('div', {место: () => [рост() - ПОДВАЛ - вкладки(), ПОДВАЛ]}), кнопка = new Узел('button', {место: () => [рост() - 75 - вкладки(), 60], текст: 'Перевести'}); подвал.append(кнопка); подвал.style.transition = 'opacity .2s'; if(своя) подвал.style.transform = своя; подвал.движется = занят;
  лист.append(шапка, лента, подвал);
  if(дыра) лист.append(new Узел('button', {место: () => [700, 40], текст: 'Кнопка посреди листа'}));   // слоем её не поднять: она держится за верх
  // Окно поверх страницы: подложка во весь лист и лист с полем у нижнего края; страница под ней — та же, с кнопкой посреди.
  let поверх = null; if(окноПоверх){ const подложка = new Узел('div', {место: () => [0, рост()], css: {position: 'absolute'}}), низкий = new Узел('div', {место: () => [рост() - 260, 260]});
    const п = new Узел('input', {место: () => [рост() - 200, 50], поле: {inputmode: 'text'}}), да = new Узел('button', {место: () => [рост() - 80, 60], текст: 'Подтвердить'}); низкий.append(п, да); подложка.append(низкий); лист.append(подложка); поверх = {поле: п, лист: низкий, кнопка: да}; }
  body.append(лист); if(шторка) body.append(new Узел('div', {место: () => [рост() - 60, 60], css: {position: 'fixed', zIndex: '5'}, текст: 'Отменить'}));
  const document = {documentElement: root, body, head, scrollingElement: root, hidden: false, activeElement: body, contains: () => true,
    createElement: t => { const e = new Узел(t); if(t === 'button'){ e.место = () => [рост() - 46, 36]; e.css = {position: 'fixed', zIndex: '9999'}; } return e; },
    addEventListener(t, f, o){ (слуш[t] = слуш[t] || []).push([f, !!(o === true || o && o.capture)]); }, querySelectorAll: s => s === '[data-kb-pad]' ? все().filter(e => e.dataset.kbPad !== undefined) : [],
    elementFromPoint: (x, y) => { let верхний = body, z = 0; const вглубь = (e, слой) => { const r = e.getBoundingClientRect(); if(r.height && y >= r.top && y < r.bottom && x >= r.left && x < r.right && слой >= z){ верхний = e; z = слой; }
      e.children.forEach(c => вглубь(c, слой)); }; body.children.forEach(c => вглубь(c, +c.css.zIndex || 0)); return верхний; }};
  const все = (e = root, a = []) => { a.push(e); e.children.forEach(c => все(c, a)); return a; };
  const шлю = (t, target, extra = {}) => { const e = {type: t, target, preventDefault(){}, ...extra}; [true, false].forEach(ф => (слуш[t] || []).filter(x => x[1] === ф).forEach(x => x[0](e))); if(t === 'click') (слуш['окно:click'] || []).forEach(x => x[0](e)); };
  let слышит = null, сейчас = 5000;
  // Спросили о стиле — браузер раскладывает страницу, и лента, которой стало некуда ехать, теряет прокрутку: отсюда `e.scrollTop`.
  const ctx = {document, console, DOMMatrix, innerWidth: 440, getComputedStyle: e => (e.рост && e.scrollTop, {position: 'static', overflowY: 'visible', zIndex: 'auto', visibility: 'visible', pointerEvents: 'auto', borderBottomWidth: '0px', borderBottomLeftRadius: '0px',
      backgroundColor: 'rgb(10, 20, 30)', ...e.css, transform: e === body ? 'none' : e.style.transform || 'none', paddingBottom: (e === body ? body.style.paddingBottom : e.style.paddingBottom) || e.css.paddingBottom || '0px', display: 'block'}),
    addEventListener(t, f){ (слуш['окно:' + t] = слуш['окно:' + t] || []).push([f, false]); }, performance: {now: () => сейчас},
    setTimeout: (f, ms) => { таймеры.set(++номер, [f, ms || 0]); return номер; }, clearTimeout: id => { таймеры.delete(id); },
    requestAnimationFrame: f => { кадры.push(f); return кадры.length; }, cancelAnimationFrame(){}, MutationObserver: class { constructor(f){ this.f = f; this.жив = true; глаза.push(this); } observe(){} disconnect(){ this.жив = false; } }};
  Object.defineProperty(ctx, 'innerHeight', {get: () => окно}); ctx.window = ctx; ctx.visualViewport = {get height(){ return окно; }, offsetTop: 0, addEventListener(){}};
  if(мост) ctx.AmbarNative = {caps: мост, send: (t, d) => LOG.push([t, d]), on: f => { слышит = f; }};
  vm.createContext(ctx); vm.runInContext(D.клавиатура, ctx); LOG.splice(0, LOG.length, ...LOG.filter(x => x[0] !== 'примерка'));
  const время = async (ms = 0) => { for(const [id, [f, сколько]] of [...таймеры]) if(сколько <= ms){ таймеры.delete(id); f(); } while(кадры.length) кадры.shift()(сейчас); };
  function уйти(){ const было = document.activeElement; if(было === body) return; document.activeElement = body; шлю('focusout', было, {relatedTarget: null}); }
  const стать = async (п, касание = true) => { if(касание) шлю('pointerdown', п); const было = document.activeElement; if(было !== body && было !== п){ document.activeElement = body; шлю('focusout', было, {relatedTarget: п}); LOG.push(['сменил', место(подвал)]); } document.activeElement = п; шлю('focusin', п); };
  const кл = (h, ms = 250) => слышит('kb', {h, ms, curve: ms ? Array.from({length: 61}, (_, i) => i / 60) : []}), стоит = () => слышит('kb', {still: true});
  const место = e => { const r = e.getBoundingClientRect(); return [круг(r.top), круг(r.bottom)]; };
  const подписи = () => все().filter(e => e !== body && ячейки(e.style.transform)), своё = () => LOG.filter(x => x[0] === 'kb').map(x => x[1]);
  return {ctx, LOG, поля, лента, подвал, кнопка, лист, шапка, root, body, head, document, глаза, стать, уйти, кл, стоит, время, подписи, своё, шлю,
    поверх, прижата, тронулась: () => слышит('kb', {at: Date.now()}), часы: ms => { сейчас += ms; }, сжать: h => { окно = ЭКРАН - h; (слуш['окно:resize'] || []).forEach(x => x[0]()); },
    подвалСейчас: () => ячейки(подвал.style.transform), место};
}
const ЧАСТИ = [], часть = (имя, f) => ЧАСТИ.push([имя, f]);

for(const [имя, мост] of [['без моста', null], ['мост без метки', ['calls']]]) часть(имя, async () => { const m = мир({мост}), п = m.поля[1];
  await m.стать(п); const в_поле = [m.root.classList.contains('kb'), m.подписи().length]; await m.время(1000); m.уйти(); await m.время(1000);
  out[имя] = {в_поле, после: m.root.classList.contains('kb'), сказано: m.своё().length, докрутка: m.LOG.some(x => x[0] === 'в середину' || x[0] === 'плавно')}; });
часть('знакомство', async () => { out['знакомство'] = мир({мост: ['kb']}).своё(); });
часть('касание', async () => { const m = мир({мост: ['kb']}), п = m.поля.at(-1); m.root.style.setProperty('--safe-bottom', '34px'); m.шлю('pointerdown', п);
  out['касание'] = {подвал: m.подвалСейчас(), подписано: m.подписи().filter(e => e.parentElement !== m.лента).length, шапка: m.шапка.style.transform, сказано: m.своё().slice(1), тело: m.body.style.cssText, низ: m.root.style.getPropertyValue('--safe-bottom'), класс: m.root.classList.contains('kb'),
    место: m.место(m.подвал)}; });
часть('мимо поля', async () => { const m = мир({мост: ['kb']}); m.шлю('pointerdown', m.поля[0]); await m.время(2000); out['мимо поля'] = [m.подписи().length, m.подвал.style.transition]; });
часть('дорога', async () => { const m = мир({мост: ['kb']}), п = m.поля.at(-1), до = m.место(п); await m.стать(п); m.кл(КЛ); const едет = [m.подвалСейчас(), m.место(m.подвал)]; m.тронулась(); m.часы(400); await m.время(0); m.стоит(); await m.время(0);
  const стоит = {подвал: m.подвалСейчас(), место: m.место(m.подвал), поле: m.место(п), шапка: m.место(m.шапка), конец: m.лента.scrollHeight - m.лента.clientHeight - m.лента.scrollTop, строка: m.head.children.map(x => x.textContent).join('')};
  m.уйти(); const отпустил = [m.подвалСейчас(), m.место(m.подвал)]; m.кл(0); m.тронулась(); m.часы(400); await m.время(100); m.стоит(); await m.время(0);
  out['дорога'] = {до, едет, стоит, отпустил, после: {подписей: m.подписи().length, поле: m.место(п), подвал: m.место(m.подвал), подложка: m.лента.style.paddingBottom, метка: m.лента.dataset.kbPad === undefined, переход: m.подвал.style.transition, строка: m.head.children.map(x => x.textContent).join('')}}; });
часть('лента', async () => { const m = мир({мост: ['kb']}), п = m.поля.at(-1); await m.стать(п); const до = m.место(п)[1]; m.кл(КЛ); const ряд = п.parentElement, я = ячейки(ряд.style.transform);
  out['лента'] = {прокручена: m.лента.scrollTop > 0, доля: круг(я ? я.доля * КЛ : -1), путь: круг(до - m.место(п)[1]), поднято: я && я.поднято}; });
часть('другое поле', async () => { const m = мир({мост: ['kb']}); await m.стать(m.поля[0]); m.кл(КЛ); m.тронулась(); m.часы(400); m.стоит(); await m.стать(m.поля.at(-1)); await m.время(0);
  out['другое поле'] = {посреди: m.LOG.find(x => x[0] === 'сменил')[1], подвал: m.место(m.подвал), плавно: m.LOG.some(x => x[0] === 'плавно'), поле: m.место(m.поля.at(-1))}; });
часть('не хватило', async () => { const m = мир({мост: ['kb'], дыра: true}), п = m.поля[1]; await m.стать(п); const сказано = m.своё().slice(1); m.кл(КЛ); m.стоит(); const до = m.root.classList.contains('kb'); m.сжать(КЛ); await m.время(100);
  const коротко = [m.root.classList.contains('kb'), m.место(m.подвал), m.своё().at(-1)]; m.уйти(); m.сжать(0); await m.время(100); m.кл(0); m.стоит(); await m.время(100);
  out['не хватило'] = {сказано, до, коротко, после: [m.root.classList.contains('kb'), m.подписи().length, m.место(m.подвал)]}; });
часть('своя матрица', async () => { const m = мир({мост: ['kb'], своя: 'matrix(1, 0, 0, 1, 5, -7)'}); await m.стать(m.поля[0]); const t = m.подвал.style.transform; m.кл(КЛ); m.стоит(); const наверху = m.подвалСейчас().вниз; m.уйти(); m.кл(0); m.стоит();
  out['своя матрица'] = [new DOMMatrix(t).e, new DOMMatrix(t).f, наверху, m.подвал.style.transform]; });
часть('сам едет', async () => { const m = мир({мост: ['kb'], занят: true}); await m.стать(m.поля[0]); out['сам едет'] = m.подвал.style.transform; });
часть('кнопка «Готово»', async () => { const m = мир({мост: ['kb']}), п = m.поля[0]; await m.стать(п); m.кл(КЛ); m.стоит(); const б = m.body.children.find(e => e.textContent === 'Готово'); const было = m.место(б); await m.стать(m.поля[1]); out['кнопка «Готово»'] = [было, б.style.display]; });
часть('шторка поверх', async () => { const m = мир({мост: ['kb'], шторка: true}); await m.стать(m.поля[0]); m.кл(КЛ); m.стоит(); out['шторка поверх'] = m.место(m.body.children[1]); });
часть('окно поверх', async () => { const m = мир({мост: ['kb'], дыра: true, окноПоверх: true}), о = m.поверх; await m.стать(о.поле); const сказано = m.своё().slice(1), кто = m.подписи().length; m.кл(КЛ); m.стоит(); const вверху = [m.место(о.лист), m.место(m.подвал)]; m.уйти(); m.кл(0); m.стоит(); await m.время(100);
  out['окно поверх'] = {сказано, кто, вверху, после: [m.место(о.лист), m.подписи().length]}; });
часть('лента ужалась', async () => { const m = мир({мост: ['kb'], рядов: 2, поле: 0, ужимается: true}); await m.стать(m.поля[0]); const едет = ячейки(m.прижата.style.transform), сказано = m.своё().slice(1); m.кл(КЛ); m.стоит(); m.сжать(КЛ); await m.время(100); const внизу = m.место(m.прижата);
  m.уйти(); m.сжать(0); await m.время(16); const везёт = m.подписи().length > 0; m.кл(0); m.стоит(); await m.время(1000); const после = [везёт, m.место(m.прижата), m.подписи().length];
  await m.стать(m.поля[0]); m.кл(КЛ); m.стоит(); m.сжать(КЛ); await m.время(100); m.уйти(); m.сжать(0); m.кл(0); m.стоит(); await m.время(1000); const поздно = [m.место(m.прижата), m.подписи().length]; const т = мир({мост: ['kb'], рядов: 2, поле: 0, прячется: true}); await т.стать(т.поля[0]); out['лента ужалась'] = {сказано, едет, внизу, после, поздно, подсказка: т.своё().slice(1)}; });
часть('без касания', async () => { const m = мир({мост: ['kb']}), п = m.поля.at(-1); await m.стать(п, false); const заранее = [m.подвалСейчас(), m.своё().slice(1)]; m.кл(КЛ); m.стоит(); const стоит = [m.место(m.подвал), m.место(п)];
  await m.стать(m.поля[0], false); await m.время(0); const дальше = [m.LOG.filter(x => x[0] === 'сменил').at(-1)[1], m.место(m.подвал), m.место(m.поля[0])]; m.уйти(); m.кл(0); m.стоит(); await m.время(1000); out['без касания'] = {заранее, стоит, дальше, после: [m.место(m.подвал), m.подписи().length]}; });
часть('чужое поле', async () => { const m = мир({мост: ['kb']}), п = m.поля.at(-1); await m.стать(п); m.кл(КЛ); m.стоит(); m.уйти(); m.кл(0); m.стоит(); await m.время(1000); const прежде = m.своё().at(-1);
  m.шлю('pointerdown', п); m.document.activeElement = п; const подписал = m.подписи().length > 0; m.кл(КЛ); const едет = [m.своё().at(-1), m.подписи().length]; m.стоит(); m.сжать(КЛ); await m.время(100); const коротко = [m.root.classList.contains('kb'), m.лента.style.paddingBottom];
  m.document.activeElement = m.body; m.кл(0); m.сжать(0); m.стоит(); await m.время(1000); await m.стать(m.поля[0]); m.кл(КЛ); m.стоит(); out['чужое поле'] = {прежде, подписал, едет, коротко, своё: [m.своё().at(-1), m.место(m.подвал)]}; });
часть('лента прокручена', async () => { const m = мир({мост: ['kb'], рядов: 8, поле: 3, полоса: 68}), п = m.поля.at(-1), где = () => [m.лента.scrollTop, m.место(п)[0]]; m.лента.scrollTop = 22; const до = где(); await m.стать(п); const коснулся = где(), едет = m.подвалСейчас();
  m.кл(КЛ); m.тронулась(); m.часы(400); await m.время(0); m.стоит(); await m.время(0); const стоит = [где(), m.место(m.подвал)]; m.уйти(); m.кл(0); m.тронулась(); m.часы(400); await m.время(100); m.стоит(); await m.время(1000); out['лента прокручена'] = {до, коснулся, едет, стоит, после: [где(), m.подписи().length]}; });
часть('лента у самого низа', async () => { const m = мир({мост: ['kb'], хвост: 400}); m.лента.scrollTop = 534; m.шлю('pointerdown', m.поля.at(-1)); out['лента у самого низа'] = m.лента.scrollTop; });
// Палец нажал кнопку: `mousedown` снимает фокус, а `click` WebKit отдаёт тому, кто под пальцем в этот миг.
часть('нажал при клавиатуре', async () => { const m = мир({мост: ['kb']}), п = m.поля.at(-1), открыть = async () => { await m.стать(п); m.кл(КЛ); m.стоит(); await m.время(0); }, рядов = () => m.лента.children.filter(e => ячейки(e.style.transform)).length;
  await открыть(); m.шлю('mousedown', m.кнопка); m.уйти(); const жмёт = m.место(m.кнопка); m.шлю('click', m.кнопка); const дошло = m.место(m.кнопка); await m.время(0); m.кл(0); m.стоит(); await m.время(1000);
  await открыть(); m.шлю('mousedown', m.кнопка); m.уйти(); await m.стать(п, false); await m.время(0); const вернул = m.место(m.кнопка); m.уйти(); m.кл(0); m.стоит(); await m.время(1000);
  await открыть(); m.шлю('mousedown', m.кнопка); m.уйти(); await m.время(0); const мимо = m.место(m.кнопка); m.кл(0); m.стоит(); await m.время(1000);
  await открыть(); const обещано = рядов() > 0; m.шлю('mousedown', m.кнопка); m.уйти(); п.isConnected = false; m.лента.scrollTop = 0; await m.время(0); out['нажал при клавиатуре'] = {жмёт, дошло, вернул, мимо, страница: [обещано, рядов()]}; });
часть('отпустил на второй секунде', async () => { const m = мир({мост: ['kb']}); await m.стать(m.поля.at(-1)); m.кл(КЛ); m.стоит(); m.уйти(); m.кл(0); m.тронулась(); await m.время(100); await m.время(2000); const едет = m.подвалСейчас(); m.стоит(); await m.время(0);
  out['отпустил на второй секунде'] = [едет && едет.доля, m.подписи().length]; });
часть('передумал', async () => { const m = мир({мост: ['kb']}); await m.стать(m.поля.at(-1)); m.кл(КЛ); m.уйти(); m.кл(0); m.стоит(); await m.время(100); out['передумал'] = [m.подписи().length, m.место(m.подвал), m.лента.style.paddingBottom, m.root.classList.contains('kb')]; });
часть('подвал сменился', async () => { const m = мир({мост: ['kb']}); await m.стать(m.поля[0]); m.кл(КЛ); m.стоит(); const глаз = m.глаза.filter(x => x.жив).at(-1); глаз.f(); await m.время(0); const новый = new m.подвал.constructor('div', {место: () => [m.document.body.getBoundingClientRect().height - 40, 40], текст: 'Ещё строка'});
  m.лист.append(новый); глаз.f(); await m.время(0); out['подвал сменился'] = m.место(новый); });

// ── чат: лента и поле ──
// Приложение новое — метка `foot`: нижний ряд на 14 точек ниже и над клавиатурой шире. Прежнему ряд стоит по-старому.
for(const [имя, метки] of [['чат', ['kb', 'foot']], ['чат прежний', ['kb']]]) часть(имя, async () => {
  const LOG = [], слуш = {}; let слышит = null, активно = null, номер = 0; const H = 956, НИЗ = 34;
  const css = {}, st = o => ({setProperty(k, v){ o[k] = v; }, removeProperty(k){ delete o[k]; }});
  const классы = (o = new Set()) => ({toggle(x, on){ on ? o.add(x) : o.delete(x); }, remove: x => o.delete(x), contains: x => o.has(x)});
  const отступ = () => css['--team-bottom'] ? parseFloat(css['--team-bottom']) : НИЗ, ЛЕНТА = () => H - 100 - 60 - отступ();
  const строк = {n: 40}, лента = {_s: 0, get scrollHeight(){ return Math.max(строк.n * 50, ЛЕНТА()); }, get clientHeight(){ return ЛЕНТА(); }, get scrollTop(){ this._s = Math.max(0, Math.min(this._s, this.scrollHeight - ЛЕНТА())); return this._s; }, set scrollTop(v){ this._s = Math.max(0, Math.min(v, this.scrollHeight - ЛЕНТА())); },
    get childElementCount(){ return строк.n; }, get lastElementChild(){ return строк.n ? {getBoundingClientRect: () => ({top: 100 + (строк.n - 1) * 50 - лента.scrollTop})} : null; }};
  const ввод = {tagName: 'TEXTAREA', matches: () => true}, чужое = {tagName: 'INPUT', parentElement: null, getBoundingClientRect: () => ({top: 150, bottom: 200})}; 
  // Ряд: у боков 26 точек, над клавиатурой — 8 (foot.css); кнопка «вниз» стоит по его правому краю.
  const ходы = [], едущий = имя => ({style: {}, animate(кадры, как){ const ход = {имя, кадры, мс: как.duration, начало: null, снят: false, cancel(){ this.снят = true; }, finished: new Promise(f => { ход_готов.push(f); })}; ходы.push(ход);
    Object.defineProperty(ход, 'startTime', {set(v){ ход.начало = v; }}); return ход; }}), ход_готов = [], низ = едущий('ряд'), искать = едущий('поиск'), стрелка = едущий('вниз'); let поиск = false;
  const чат = {shadowRoot: {}, style: st(css), classList: классы(), contains: e => e === ввод, getBoundingClientRect: () => ({}), querySelector: s => s === ':scope>.tsBottom' ? поиск ? искать : null : s === ':scope>footer' ? низ : s === '.toBottom.show' ? стрелка : null};
  let есть = true; const box = {style: st({}), classList: классы(), querySelector: s => !есть ? null : s === 'main' ? чат : s === 'main>.feed' ? лента : null, querySelectorAll: () => []}, свойства = new Set();
  const позже = new Map(), потом = () => { for(const [n, f] of [...позже]) if(позже.delete(n)) f(); }, стать = () => { в(ввод); кл(300); слышит('kb', {still: true}); }, нажал = () => { слуш.mousedown.forEach(f => f({})); из(null); }, ушла = () => { кл(0); слышит('kb', {still: true}); };
  const цвет = []; const ctx = {flowTones: (f, a, b, ms) => { цвет.push([f === лента, круг(a), круг(b), ms]); }, stopTones: () => { цвет.push('стоп'); }, window: {innerHeight: H}, document: {hidden: false}, performance: {now: () => 0}, console, getComputedStyle: e => ({paddingBottom: отступ() + 'px', marginLeft: чат.classList.contains('kbUp') ? '8px' : '26px'}), Math, Date: {now: () => 0}, setTimeout: f => { позже.set(++номер, f); return номер; }, clearTimeout: n => { позже.delete(n); }};
  vm.createContext(ctx); vm.runInContext(D.чат + ';globalThis.__f = makeRise;', ctx);
  const rise = ctx.__f({hostEl: {toggleAttribute: (k, on) => { on ? свойства.add(k) : свойства.delete(k); }}, shadow: {get activeElement(){ return активно; }}, box, on: (o, t, f) => { (слуш[t] = слуш[t] || []).push(f); }, typing: e => e === ввод || e === чужое, app: {caps: метки, send: (t, d) => LOG.push(d), on: f => { слышит = f; }}, shown: () => true});
  const вид = () => ({поднято: круг((css['--lifted'] || 0) * 1e6), доля: css['--share'], конец: лента.scrollHeight - ЛЕНТА() - лента.scrollTop, последняя: лента.lastElementChild ? лента.lastElementChild.getBoundingClientRect().top + 50 : null});
  const кривая = Array.from({length: 61}, (_, i) => i / 60), кл = h => слышит('kb', {h, ms: 250, curve: кривая}), в = e => { активно = e; (слуш.focusin || []).forEach(f => f({target: e})); }, из = к => { const e = активно; активно = к || null; (слуш.focusout || []).forEach(f => f({target: e, relatedTarget: к || null})); };
  rise.own(true); const вход = [LOG.slice(), [...свойства]]; лента.scrollTop = 1e9; const было = вид();
  в(ввод); const готово = вид(); кл(300); const едет = вид(), краски = [цвет.splice(0)]; слышит('kb', {still: true}); краски.push(цвет.splice(0)); const стоит = вид(); из(null); краски.push(цвет.splice(0)); const отпустил = вид(); кл(0); краски.push(цвет.splice(0)); слышит('kb', {still: true}); const после = вид();
  строк.n = 4; лента.scrollTop = 0; в(ввод); const короткий = вид(); кл(300); слышит('kb', {still: true}); const короткийСтоит = вид(); из(null); кл(0); слышит('kb', {still: true});
  строк.n = 40; лента.scrollTop = 500; в(ввод); const y0 = 100 + 20 * 50 - лента.scrollTop; кл(300); слышит('kb', {still: true}); const y1 = 100 + 20 * 50 - лента.scrollTop; const середина = [y0, y1, вид().доля]; из(null); кл(0); слышит('kb', {still: true});
  в(чужое); const поверх = чат.classList.contains('kbStay'); кл(300); слышит('kb', {still: true}); const чатСтоит = вид().поднято; из(null); кл(0); слышит('kb', {still: true}); const отпущено = чат.classList.contains('kbStay');
  лента.scrollTop = 1e9; стать(); нажал(); const жмёт = вид().поднято; слуш.click.forEach(f => f({})); const дошло = вид().поднято; потом(); ушла(); стать(); нажал(); потом(); const мимо = вид().поднято; ушла(); стать(); нажал(); в(ввод); потом(); const вернул = вид().поднято; из(null); ушла();
  стать(); нажал(); есть = false; let назад = 'цел'; try{ потом(); }catch(e){ назад = 'упал'; } есть = true; ушла(); const новый = () => { for(const k in css) delete css[k]; }; новый();
  лента.scrollTop = 1e9; стать(); новый(); лента.scrollTop = 700; rise.anew(); из(null); const заново = [лента.scrollTop, вид().поднято]; ушла();
  // Сколько у ряда по бокам в каждом кадре: число из max(calc(var(--foot-side) + Ypx), …) и то, что дал класс.
  const бок = s => { const m = /\+ (-?[\d.]+)px\)/.exec(s || ''); return m ? круг((чат.classList.contains('kbUp') ? 8 : 26) + +m[1]) : null; };
  const путь = ход => ход && [ход.имя, ход.мс, ход.начало, бок(ход.кадры[0].marginLeft || ход.кадры[0].right), бок(ход.кадры.at(-1).marginLeft || ход.кадры.at(-1).right)];
  const проехал = async h => { const с = ходы.length; кл(h); const ждёт = бок(низ.style.marginLeft), класс = чат.classList.contains('kbUp'); слышит('kb', {at: 40}); const едут = ходы.slice(с).map(путь), чисто = !низ.style.marginLeft; слышит('kb', {still: true}); ход_готов.splice(0).forEach(f => f()); await 0; await 0; return {класс, ждёт, едут, чисто}; };
  лента.scrollTop = 1e9; в(ввод); const вверх = await проехал(300); из(null); const вниз = await проехал(0);
  поиск = true; в(ввод); const ищет = (await проехал(300)).едут.map(x => x[0]); из(null); await проехал(0); поиск = false;
  в(чужое); const мимоРяда = await проехал(300); из(null); await проехал(0);
  в(ввод); слышит('kb', {h: 300, ms: 0, curve: кривая}); const сразу = [чат.classList.contains('kbUp'), ходы.length]; из(null); слышит('kb', {h: 0, ms: 0, curve: кривая}); сразу.push(чат.classList.contains('kbUp'), ходы.length); const всегоХодов = ходы.length;
  const ряд = {вверх, вниз, ищет, мимо: [мимоРяда.класс, мимоРяда.едут.length], сразу: [сразу[0], сразу[2], сразу[1] === всегоХодов && сразу[3] === всегоХодов], ходов: всегоХодов};
  rise.own(false); out[имя] = {краски, ряд, нажатие: [жмёт, дошло, вернул, мимо], назад, заново, вход, было, готово, едет, стоит, отпустил, после, короткий, короткийСтоит, середина, окно: [поверх, чатСтоит, отпущено], выход: [LOG.at(-1), [...свойства]]};
});

(async () => { for(const [имя, f] of ЧАСТИ){ try{ await f(); }catch(e){ out[имя] = {сбой: String(e && e.stack || e).slice(0, 400)}; } } out.__беды = БЕДЫ; console.log(JSON.stringify(out)); })();
"""


def читать(путь):
    with open(os.path.join(КОРЕНЬ, путь), encoding="utf-8") as f:
        return f.read()


def чат(связка):
    """Текст makeRise — от объявления до закрывающей скобки в начале строки."""
    s = связка[связка.index("function makeRise("):]
    return s[:s.index("\n}\n") + 3]


def исполнить(тексты):
    вход = {"клавиатура": тексты["клавиатура"], "чат": чат(тексты["связка"])}
    p = subprocess.run(["node", "-e", JS], input=json.dumps(вход), capture_output=True, text=True, timeout=60)
    if p.returncode or not p.stdout.strip():
        return None, (p.stderr or "нет ответа")[-500:]
    o = json.loads(p.stdout.strip().splitlines()[-1])
    return (None, o["__разбор"]) if "__разбор" in o else (o, "")


def договор(eq, т):
    матрица = re.search(r"'matrix3d\(' \+ \[(.*?)\]\.join", т["клавиатура"], re.S)
    ячейки = [x.strip() for x in re.split(r",(?![^()]*\))", re.sub(r"\s+", " ", матрица.group(1)))] if матрица else []
    eq("А1 страница пишет шестнадцать ячеек: метка — девятая, доля — десятая, «было» — двенадцатая, подъём — пятнадцатая",
       (len(ячейки), ячейки[8:9], "share" in "".join(ячейки[9:10]), "rest" in "".join(ячейки[11:12]), "lifted" in "".join(ячейки[14:15])), (16, [".007"], True, True, True))
    знаки = re.findall(r"matrix3d\(((?:[^()]|\([^()]*\))*)\)", т["вид"])
    части = [[x.strip() for x in re.split(r",(?![^()]*\))", s)] for s in знаки]
    eq("А2 чат пишет в те же ячейки: поле — весь путь, лента — свою долю",
       [(len(ч), ч[8], ч[9], ч[11], ч[14]) for ч in части if ч[8] == ".007"], [(16, ".007", "1", "0", "var(--lifted,0)"), (16, ".007", "var(--share,1)", "0", "var(--lifted,0)")])
    if all(os.path.exists(os.path.join(КОРЕНЬ, п)) for п in ПРИЛОЖЕНИЕ.values()):
        слои, мост, экран = (читать(ПРИЛОЖЕНИЕ[k]) for k in ("слои", "мост", "экран"))
        eq("А3 приложение читает ровно их — и тогда, когда чат под открытым фото уменьшен", [x in слои for x in ("matrix.m31 / matrix.m11 - 0.007", "share = matrix.m32 / matrix.m11", "rest = matrix.m34 * 1_000_000", "lifted = matrix.m43 * 1_000_000")], [True] * 4)
        eq("А4 приложение называет метку kb, а страница её ищет", (bool(re.search(r"caps:\s*\[[^\]]*'kb'[^\]]*\]", мост)), "app.caps.includes('kb')" in т["клавиатура"], "caps?.includes?.('kb')" in т["связка"]), (True, True, True))
        eq("А5 слова страницы приложению знакомы", [f'data["{x}"]' in экран for x in ("forms", "under", "hold", "own")], [True] * 4)
        eq("А6 слова приложения страницам — те же три", ([f'"{x}"' in экран for x in ("h", "ms", "curve", "at", "still")], [f"d.{x}" in т["клавиатура"] for x in ("h", "ms", "curve", "at", "still")]), ([True] * 5, [True] * 5))
    версии = {k: re.findall(r"/vendor/ambar-kb\.js\?v=(\d+)", т[k]) for k in ("STAR", "оператор", "водитель")}
    eq("А7 три приложения берут новую клавиатуру, каждое один раз", {k: len(v) == 1 and int(v[0]) >= n for (k, v), n in zip(версии.items(), (5, 4, 4))}, {"STAR": True, "оператор": True, "водитель": True})
    eq("А8 в собранном разделе — тот же код", чат(т["связка"]).strip() in т["сборка"], True)
    глухие = [п for правило in re.findall(r"([^{}]+)\{[^{}]*pointer-events:none[^{}]*\}", т["вид"]) for п in re.findall(r"#amt \.room::part\((\w+)\)", правило)]
    eq("А9 края экрана и распорка палец не ловят: он попадает в поле и скрепку под ними", sorted(set(глухие)), ["down", "haze", "mid", "up"])


def формы(eq, o):
    for имя in ("без моста", "мост без метки"):
        eq(f"Б1 {имя}: по-старому — класс kb по полю, слои не тронуты, приложению ни слова", (o[имя]["в_поле"], o[имя]["после"], o[имя]["сказано"]), ([True, 0], False, 0))
    eq("Б2 страница представилась: клавиатуру знает", o["знакомство"], [{"forms": True}])
    k = o["касание"]
    eq("Б3 палец лёг на поле — подвал уже подписан: весь путь, под ним ничего не было, ещё не поднят", k.get("подвал"), {"метка": .007, "доля": 1, "было": 0, "вниз": 0, "поднято": 0})
    eq("Б4 подписан только он, шапка нет; приложению сказано — держим сами", (k.get("подписано"), k.get("шапка"), k.get("сказано")), (1, "", [{"hold": True}]))
    eq("Б5 примерка следов не оставила", (k.get("тело"), k.get("низ"), k.get("класс"), k.get("место")), ("", "34px", False, [866, 956]))
    eq("Б6 повели пальцем мимо — подписи сняты, переход подвала прежний", o["мимо поля"], [0, "opacity .2s"])
    д = o["дорога"]
    eq("Б7 пока клавиатура едет, раскладка прежняя: везёт приложение", д.get("едет"), [{"метка": .007, "доля": 1, "было": 0, "вниз": 0, "поднято": 0}, [866, 956]])
    с = д.get("стоит", {})
    eq("Б8 встала — подвал ровно на ней, и приложению видно, на сколько поднят", (с.get("подвал"), с.get("место")), ({"метка": .007, "доля": 1, "было": 0, "вниз": -300, "поднято": 300}, [566, 656]))
    eq("Б9 поле видно: ниже шапки и выше подвала", (д["до"][1] > 656, 100 <= (с.get("поле") or [0])[0], (с.get("поле") or [0, 999])[1] <= 566, с.get("шапка")), (True, True, True, [0, 100]))
    eq("Б10 ленту можно докрутить до последней строки: под ней подложка", с.get("конец", -1) >= 0 and с.get("поле", [0, 0])[1] > 0 and "margin-bottom:calc(300px" in с.get("строка", ""), True)
    eq("Б11 поле отпустили — подвал снова в высокой раскладке, но подписан: вниз его повезёт приложение", д.get("отпустил"), [{"метка": .007, "доля": 1, "было": 0, "вниз": 0, "поднято": 0}, [866, 956]])
    п = д.get("после", {})
    eq("Б12 ушла — ни подписей, ни подложек, переход прежний", (п.get("подписей"), п.get("подложка"), п.get("метка"), п.get("переход"), п.get("подвал"), п.get("строка")), (0, "", True, "opacity .2s", [866, 956], ""))
    л = o["лента"]
    eq("Б13 лента встала сразу, а дорогу ей обещали ту же: доля от хода клавиатуры равна прокрутке", (л.get("прокручена"), л.get("путь") > 100 and abs(л["доля"] - л["путь"]) < 1, л.get("поднято")), (True, True, 300))
    д = o["другое поле"]
    eq("Б14 сменили поле при клавиатуре — подвал на месте, к новому полю плавно", (д.get("посреди"), д.get("подвал"), д.get("плавно"), (д.get("поле") or [0, 999])[1] <= 566), ([566, 656], [566, 656], True, True))
    н = o["не хватило"]
    eq("Б15 кнопку посреди листа слоем не поднять — просим сделать страницу короче", (н.get("сказано"), н.get("до")), ([{"hold": False}], False))
    eq("Б16 стала короче — всё по-старому, под углами клавиатуры цвет низа", н.get("коротко"), [True, [566, 656], {"under": [10, 20, 30]}])
    eq("Б17 вернула рост — чисто", н.get("после"), [False, 0, [866, 956]])
    eq("Б18 своя матрица слоя цела: сдвиг прибавлен к ней и потом возвращена она же", o["своя матрица"], [5, -7, -307, "matrix(1, 0, 0, 1, 5, -7)"])
    eq("Б19 слой едет сам — не мешаем", o["сам едет"], "")
    eq("Б20 «Готово» у числового поля — над клавиатурой, у текстового её нет", o["кнопка «Готово»"], [[610, 646], "none"])
    eq("Б21 то, что закреплено внизу поверх листа, тоже поднялось", o["шторка поверх"], [596, 656])
    о_ = o["окно поверх"]
    eq("Б24 поле в окне поверх страницы: едет одно окно, а страница под ним стоит и ничего не решает", (о_.get("сказано"), о_.get("кто"), о_.get("вверху"), о_.get("после")), ([{"hold": True}], 1, [[396, 656], [866, 956]], [[696, 956], 0]))
    у = o["лента ужалась"]
    eq("Б27 лента ужимается сама, до кнопки не докрутить: страница укоротится по-настоящему, а кнопка едет с клавиатурой", (у.get("сказано"), (у.get("едет") or {}).get("доля"), у.get("внизу"), у.get("после")), ([{"hold": False}], 1, [446, 556], [True, [746, 856], 0]))
    eq("Б29 кадр страницы опоздал, клавиатуры уже нет — следов на слоях не остаётся", у.get("поздно"), [[746, 856], 0])
    eq("Б28 то, чего в короткой странице нет вовсе, форму слоями ехать не мешает", у.get("подсказка"), [{"hold": True}])
    н = o["без касания"]
    eq("Б30 фокус поставила сама страница, пальца на поле не было: подвал подписан до клавиатуры", н.get("заранее"), [{"метка": .007, "доля": 1, "было": 0, "вниз": 0, "поднято": 0}, [{"hold": True}]])
    подвал, поле = н.get("стоит") or [None, [0, 9999]]
    eq("Б31 и дальше как всегда: подвал на клавиатуре, поле над ним, после — чисто", (подвал, поле[1] <= 566, н.get("после")), ([566, 656], True, [[866, 956], 0]))
    посреди, потом, другое = н.get("дальше") or [None, None, [0, 0]]
    eq("Б32 «Далее» на клавиатуре перевело в другое поле — подвал не шелохнулся, поле на виду", (посреди, потом, другое[0] >= 100), ([566, 656], [566, 656], True))
    ч = o["чужое поле"]
    eq("Б25 поле чужого модуля (о фокусе он молчит): приложению сказано укоротить страницу, хоть прошлую форму мы держали сами", (ч.get("прежде"), ч.get("подписал"), ч.get("едет")), ({"hold": True}, True, [{"hold": False}, 0]))
    eq("Б26 чужому модулю не мешаем: ни класса kb, ни подложек; своё поле потом — опять слоями", (ч.get("коротко"), ч.get("своё")), ([False, ""], [{"hold": True}, [566, 656]]))
    eq("Б22 быстро открыл и закрыл — всё на прежних местах", o["передумал"], [0, [866, 956], "", False])
    л = o["лента прокручена"]
    eq("Б33 без полосы вкладок лента помещается целиком и прокрутку теряет: после примерки она на прежнем месте", (л.get("до"), л.get("коснулся")), ([22, 368], [22, 368]))
    eq("Б34 подвал стоял на полосе вкладок: тронется, когда клавиатура до него дойдёт", л.get("едет"), {"метка": .007, "доля": 1, "было": 68, "вниз": 0, "поднято": 0})
    eq("Б35 поле и так видно — лента не шелохнулась ни при клавиатуре, ни после", (л.get("стоит"), л.get("после")), ([[22, 368], [566, 656]], [[22, 368], 0]))
    eq("Б37 в короткой странице ленте ехать меньше — после примерки она на прежнем месте", o["лента у самого низа"], 534)
    eq("Б36 отпустил на второй секунде: подписи держатся, пока клавиатура не ушла", o["отпустил на второй секунде"], [1, 0])
    н = o["нажал при клавиатуре"]
    eq("Б38 нажал кнопку подвала при клавиатуре: пока нажатие до неё не дошло, она под пальцем; дошло — тем же кадром внизу", (н.get("жмёт"), н.get("дошло")), ([581, 641], [881, 941]))
    eq("Б41 нажал, а до `click` не дошло — раскладка всё равно сменилась", н.get("мимо"), [881, 941])
    eq("Б39 нажатие вернуло фокус в поле — подвал остался на клавиатуре", н.get("вернул"), [581, 641])
    eq("Б40 нажатие открыло другую страницу в той же ленте — дорога, обещанная прежней, отменена", н.get("страница"), [True, 0])
    eq("Б23 подвал перерисовался во время набора — новая строка тоже над клавиатурой", o["подвал сменился"], [616, 656])


def переписка(eq, o):
    новое_и_прежнее(eq, o)
    for имя, приписка, путь in (("чат", "", 280), ("чат прежний", " — и в прежнем приложении", 266)):
        лента_и_поле(eq, o[имя], приписка, путь)


def новое_и_прежнее(eq, o):
    ч, п = o["чат"], o["чат прежний"]
    eq("В1 раздел открыт — приложение предупреждено, слои подписаны, сказано и насколько ниже ряд", ч.get("вход"), [[{"own": True, "dip": 14}], ["data-rise"]])
    eq("В1 прежнему приложению ряд стоит по-старому", п.get("вход"), [[{"own": True, "dip": 0}], ["data-high", "data-rise"]])
    р, с = ч.get("ряд", {}), п.get("ряд", {})
    eq("В15 над клавиатурой ряд шире: место новое сразу, а бока — от прежних, и ждут начала", [р.get("вверх", {}).get(k) for k in ("класс", "ждёт")], [True, 26])
    eq("В16 ряд и кнопка «вниз» раздвигаются с той же секунды и тем же ходом, что клавиатура", р.get("вверх", {}).get("едут"), [["ряд", 250, 40, 26, 8], ["вниз", 250, 40, 26, 8]])
    eq("В17 ушла — сдвигаются обратно", (р.get("вниз", {}).get("класс"), р.get("вниз", {}).get("ждёт"), р.get("вниз", {}).get("едут")), (False, 8, [["ряд", 250, 40, 8, 26], ["вниз", 250, 40, 8, 26]]))
    eq("В18 поехал — своих отступов на ряду не осталось", [р.get(k, {}).get("чисто") for k in ("вверх", "вниз")], [True, True])
    eq("В19 в поиске по чату едет ряд поиска", р.get("ищет"), ["поиск", "вниз"])
    eq("В20 печатают в окне поверх чата — ряд не трогаем", р.get("мимо"), [False, 0])
    eq("В21 клавиатура встала без движения — и ряд встал сразу", р.get("сразу"), [True, False, True])
    eq("В22 в прежнем приложении ряд не раздвигается", (с.get("ходов"), с.get("вверх", {}).get("класс")), (0, False))


def лента_и_поле(eq, ч, приписка, путь):
    прежний = eq
    eq = lambda имя, вышло, надо: прежний(имя + приписка, вышло, надо)
    eq("В2 нажал в поле — раскладка ещё высокая, лента проедет весь путь", (ч.get("готово", {}).get("поднято"), ч.get("готово", {}).get("доля"), ч.get("готово", {}).get("последняя")), (0, 1, ч.get("было", {}).get("последняя")))
    eq("В3 едет — раскладка не менялась", ч.get("едет"), ч.get("готово"))
    eq("В4 встала — короткая раскладка, последняя строка у поля", (ч.get("стоит", {}).get("поднято"), ч.get("стоит", {}).get("последняя"), ч.get("стоит", {}).get("конец")), (путь, ч["было"]["последняя"] - путь, 0) if "было" in ч else None)
    eq("В5 отпустил — сразу высокая: кадр для дороги вниз готов заранее", (ч.get("отпустил", {}).get("поднято"), ч.get("отпустил", {}).get("последняя"), ч.get("отпустил", {}).get("доля")), (0, ч["было"]["последняя"], 1) if "было" in ч else None)
    eq("В6 ушла — как было", (ч.get("после", {}).get("поднято"), ч.get("после", {}).get("последняя")), (0, ч["было"]["последняя"]) if "было" in ч else None)
    eq("В7 короткой переписке подниматься незачем — доля ноль, строки стоят", (ч.get("короткий", {}).get("доля"), ч.get("короткийСтоит", {}).get("последняя")), (0, 300))
    с = ч.get("середина", [0, 0, 0])
    eq("В8 читал середину — та же строка поднялась вместе с полем", (с[0] - с[1], с[2]), (путь, 1))
    eq("В9 печатают в окне поверх чата — чат стоит и потом отпущен", ч.get("окно"), [True, 0, False])
    eq("В11 чат собран заново — прежний подъём забыт, новая лента не прыгает", ч.get("заново"), [700, 0])
    eq("В12 нажал скрепку при клавиатуре: раскладка дождалась нажатия; вернулся в поле — осталась короткой; `click` не пришёл — сменилась сама", ч.get("нажатие"), [путь, 0, путь, 0])
    eq("В13 нажал «назад» при клавиатуре: чата уже нет, и менять в нём нечего", ч.get("назад"), "цел")
    eq("В14 цвет пузырей течёт вместе с лентой: вверх — пока едет клавиатура, вниз — с той минуты, как поле отпустили; встала — дальше он свой",
       ч.get("краски"), [[[True, 0, путь, 250]], ["стоп"], [[True, путь, 0, 400]], []])
    eq("В10 раздел закрыли — приложению сказано, подписи сняты", ч.get("выход"), [{"own": False, "dip": 0 if приписка else 14}, ["data-high"] if приписка else []])


def порчи():
    К, С = "клавиатура", "связка"
    return [
        ("метка не та", К, ", 0, 0, .007, Math.round(share", ", 0, 0, .006, Math.round(share"),
        ("доля и «было» перепутаны", К, "Math.round(share * 1e4) / 1e4, 1, px(rest) / 1e6", "px(rest) / 1e6, 1, Math.round(share * 1e4) / 1e4"),
        ("подъём не назван", К, "px(m.f - by), lifted / 1e6, 1]", "px(m.f - by), 0, 1]"),
        ("включается и без метки", К, "if(app && app.caps && app.caps.includes('kb')) ride", "if(app) ride"),
        ("не представилась", К, "    app.send('kb', {forms: true});\n", ""),
        ("подпись только по фокусу", К, "if(ride && e.target.matches && e.target.matches(SEL)) ride.touch(e.target);", ""),
        ("примерка оставила страницу короткой", К, "        body.style.cssText = was;\n        if(sc", "        if(sc"),
        ("нижний отступ потерян", К, "if(bottom) root.style.setProperty('--safe-bottom', bottom); else", ""),
        ("класс остался от примерки", К, "        root.classList.remove('kb');\n        spots", "        spots"),
        ("примерка сбила прокрутку", К, "root.classList.remove('kb');\n        spots.forEach(([el, y]) => put(el, y));\n", "root.classList.remove('kb');\n"),
        ("примеряли по сбитой прокрутке", К, "      spots.forEach(([el, y]) => put(el, y));\n      try{", "      try{"),
        ("подписи сняты посреди дороги вниз", К, "      clearTimeout(idle);\n      const before = high;", "      const before = high;"),
        ("подвал ушёл из-под пальца", К, "if(press) late = setTimeout(leave, 0); else leave();", "leave();"),
        ("подвал опустился кадром позже нажатия", К, "if(late) leave();", ""),
        ("нажатие не дошло, а подвал наверху", К, "late = setTimeout(leave, 0);", "late = 1;"),
        ("вернулся в поле, а подвал упал", К, "if(!raised || isField(document.activeElement)) return;", "if(!raised) return;"),
        ("новая страница едет по чужому обещанию", К, "      if(!low.length) aim(page, 0);", "      "),
        ("чат ушёл из-под пальца", С, "if(press)late=setTimeout(leave);else leave()", "leave()"),
        ("чат: раскладка кадром позже нажатия", С, "if(late)leave()", ""),
        ("чат: нажатие не дошло, а раскладка короткая", С, "late=setTimeout(leave)", "late=1"),
        ("чат: вернулся в поле, а раскладка высокая", С, "if(!typing(shadow.activeElement))drop()", "drop()"),
        ("чат закрыли, а раскладку меняем", С, "  if(!main())lift=0 ", "  "),
        ("чат: собран заново, а подъём прежний", С, "anew(){lift=0;share=1}", "anew(){share=1}"),
        ("край снизу накрыл поле", "вид", "{display:none;position:absolute;left:0;right:0;pointer-events:none}", "{display:none;position:absolute;left:0;right:0}"),
        ("распорка накрыла ленту", "вид", "min-height:0;visibility:hidden;pointer-events:none}", "min-height:0;visibility:hidden}"),
        ("подвал не поднят, когда клавиатура встала", К, "if(holds && cur) raise(high);\n      if(holds) home()", "if(holds) home()"),
        ("подвал прыгает раньше клавиатуры", К, "      pad(p);\n      scroll(p.sc, p.to, high - before, high);", "      raise(high); pad(p);\n      scroll(p.sc, p.to, high - before, high);"),
        ("отпустили — подвал ещё наверху", К, "      watch(null);\n      raise(0);\n      keep();", "      watch(null);\n      keep();"),
        ("подписи остались навсегда", К, "[riders, kids].forEach(all => [...all.keys()].forEach(el => unsign(all, el)));", ""),
        ("подложка осталась", К, "      [riders, kids].forEach(all => [...all.keys()].forEach(el => unsign(all, el)));\n      unpad();", "      [riders, kids].forEach(all => [...all.keys()].forEach(el => unsign(all, el)));"),
        ("поле под клавиатурой", К, "const to = x < lo || z > hi - 20 ?", "const to = x < lo ?"),
        ("ленте дорогу не обещали", К, "      aim(sc, lifted ? sc.scrollTop - from : from - sc.scrollTop, h, lifted);", ""),
        ("дорога ленты вдвое длиннее", К, "write(el, kid.own, 0, by / h, 0, lifted)", "write(el, kid.own, 0, 2 * by / h, 0, lifted)"),
        ("кнопка под клавиатурой — не беда", К, "if(own(el) && css.visibility !== 'hidden') odd.push(el);", ""),
        ("своя матрица затёрта", К, "      el.style.transform = transform; el.style.transition = transition;", "      el.style.transform = ''; el.style.transition = '';"),
        ("слой едет сам, а мы поверх", К, "if(!own.is2D || el.getAnimations().some(a => a.playState === 'running')) return null;", "if(!own.is2D) return null;"),
        ("шторка под клавиатурой", К, "return r.width && r.height && r.bottom > short && r.top < full", "return false && r.top < full"),
        ("цвет под углами не назван", К, "      paint();\n      setTimeout(reveal, 60);", "      setTimeout(reveal, 60);"),
        ("сменил поле — подвал упал", К, "if(!field || !field.isConnected || isField(e.relatedTarget)) return;", "if(!field || !field.isConnected) return;"),
        ("за подвалом не следим", К, "          if(was && now !== was){ const p = ready(field, high); if(p) pad(p); }", ""),
        ("строка под клавиатурой", К, "high && holds && !cut ? '.toast", "false ? '.toast"),
        ("закрытое окном решает за форму", К, "p.clean = p.odd.every(behind);", "p.clean = !p.odd.length;"),
        ("закрытый окном подвал тоже едет", К, "      p.up.forEach((by, el) => { if(behind(el)) p.up.delete(el); });\n", ""),
        ("что на виду, тоже не решает", К, "p.clean = p.odd.every(behind);", "p.clean = true;"),
        ("всплывшая строка прячет подвал", К, "          return hit.contains(field);\n", "          return true;\n"),
        ("ужавшуюся ленту сочли обычной", К, "            if(ends(rise, deep(b.bottom, off))) return;\n            odd.push(el);\n", "            return;\n"),
        ("ужавшаяся лента не мешает слоям", К, "            if(ends(rise, deep(b.bottom, off))) return;\n            odd.push(el);\n", "            if(ends(rise, deep(b.bottom, off))) return;\n"),
        ("скрытое в короткой странице считается недоступным", К, "          && el.getClientRects().length && getComputedStyle(el)", "          && getComputedStyle(el)"),
        ("опоздавший кадр подписал слои заново", К, "      if(!high && !move) return clear();", "      "),
        ("без касания страница не готовится", К, "        const p = ready(cur);\n        if(!high", "        const p = plans;\n        if(!high"),
        ("о чужом поле промолчала", К, "        if(holds !== false) app.send('kb', {hold: holds = false});\n", ""),
        ("подписи под чужим полем остались", К, "        clear(); field = null;\n", "        field = null;\n"),
        ("чужому модулю — класс kb", К, "      short: () => ours,", "      short: () => cut > 0,"),
        ("чат не предупредил приложение", С, "   app.send('kb',{own:yes,dip:DIP})\n", ""),
        ("чат: насколько ряд ниже, не сказано", С, "{own:yes,dip:DIP}", "{own:yes}"),
        ("чат: ряд опущен и в прежнем приложении", С, "includes('foot')?14:0", "includes('foot')?14:14"),
        ("чат: раскладка не знает, что ряд ниже", С, "inset()-lift-DIP)", "inset()-lift)"),
        ("чат: прежнему приложению не сказано, что ряд по-старому", С, " hostEl.toggleAttribute('data-high',!DIP)\n", ""),
        ("чат: ряд раздвигается рывком", С, "  if(ms)widen(rides())\n", ""),
        ("чат: без движения ряд остался узким", С, "  widen(rides())\n  stopTones()\n", "  stopTones()\n"),
        ("чат: ряд поехал не от прежнего места", С, "if(!seat.move)Object.assign(el.style,frame(left(seat.list,0)))\n  }\n }\n\n // ── окна", "}\n }\n\n // ── окна"),
        ("чат: ряд едет в другую сторону", С, "from:isUp?flank:-flank", "from:isUp?-flank:flank"),
        ("чат: кнопка «вниз» осталась на месте", С, "[room.querySelector('.toBottom.show'),y=>({right:own(y)})]", "[null,y=>({right:own(y)})]"),
        ("чат: в поиске едет не тот ряд", С, "room?.querySelector(':scope>.tsBottom')||room", "room"),
        ("чат: отступы на ряду остались", С, "   for(const name in seat.frame(0))el.style[name]=''\n   old?.cancel()\n", "   old?.cancel()\n"),
        ("чат: подъём не назван", С, "  room.style.setProperty('--lifted',by/1e6)\n", ""),
        ("чат: короткая сразу, не дождавшись", С, "  if(!ms)settle()\n", "  if(ms>=0)settle()\n"),
        ("чат: высокая с опозданием", С, "if(press)late=setTimeout(leave);else leave()", "if(press)late=setTimeout(leave)"),
        ("чат: лента не довезена", С, "  if(f?.childElementCount)f.scrollTop+=lastTop(f)-y\n", ""),
        ("чат: короткая переписка улетает", С, "  lay(0);part(way)\n", "  lay(0);part(1)\n"),
        ("чат едет под окном", С, "  main().classList.toggle('kbStay',!inChat(e.target))", "  main().classList.toggle('kbStay',false)"),
        ("чат: окно закрыли, а чат заперт", С, "  if(!high)main()?.classList.remove('kbStay')\n", ""),
        ("чат: вверх цвет пузырей перескочил", С, "  if(h&&ms&&rides())flowTones(feed(),0,(h-base())*share,ms)\n", ""),
        ("чат: вниз цвет пузырей перескочил", С, "  if(by)flowTones(feed(),by*share,0,400)\n", ""),
        ("чат: клавиатура встала, а цвет ещё чужой", С, "  stopTones()\n  cover(high)\n", "  cover(high)\n"),
        ("чат: раздел закрыт, подписи остались", С, "   hostEl.toggleAttribute('data-rise',yes)\n", "   if(yes)hostEl.toggleAttribute('data-rise',true)\n"),
    ]


def прогон(тексты, порчен=""):
    провалы = []
    def eq(имя, вышло, надо):
        вышло, надо = json.loads(json.dumps([вышло, надо], ensure_ascii=False))
        if not порчен:
            ВСЕГО[0] += 1
            print(("  ok   " if вышло == надо else "  FAIL ") + имя + ("" if вышло == надо else f"\n         вышло {вышло}\n         надо  {надо}"))
        if вышло != надо:
            провалы.append(имя)
    if порчен != "связка":                       # её порчу А8 поймал бы всегда: в сборке прежний код
        договор(eq, тексты)
    o, ошибка = исполнить(тексты)
    if ошибка:
        return провалы, "прогон упал: " + ошибка
    for f in (формы, переписка):
        try:
            f(eq, o)
        except (KeyError, TypeError, IndexError) as e:
            сбои = {k: v["сбой"][:160] for k, v in o.items() if isinstance(v, dict) and "сбой" in v}
            return провалы, f"прогон упал: {type(e).__name__} {e} {сбои}"
    eq("Б0 ничего не сломалось по дороге", (o["__беды"], [k + ": " + v["сбой"] for k, v in o.items() if isinstance(v, dict) and "сбой" in v]), ([], []))
    return провалы, ""


def main():
    тексты = {k: читать(п) for k, п in ФАЙЛЫ.items()}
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
    print("── Г. порчи ─────────────────────────────────────────────────────")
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
