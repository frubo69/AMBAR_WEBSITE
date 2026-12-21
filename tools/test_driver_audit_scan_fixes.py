"""Страница водителя → «Товар» → «Ревизия», сканер: огрехи, найденные при описании
скана ревизии для ChatGPT (21 дек 2026), — что с ними стало. Владелец: «и чини
ещё что нашёл». То же у старшего — tools/test_aud_scan_fixes.py.

Было (каждое — со стенда, 21 дек 2026):
  6. Слово на рамке гасло через 6 с, хотя бутылку держали перед камерой.
  7. После крестика плашка слева показывала старый счёт.
  8. У кода не из реестра в ленте стояло «…», плашка слева оставалась от
     прошлой бутылки.
  10. После «Убрать и выйти» строку «Подход N» сразу перекрывало «Убрано…».
  11. После «Убрать и выйти» вибрации не было; «Ревизию уже завершили»
      приходило без вибрации ошибки.
  12. Пока открыт вопрос «не та полка», камера молча не брала бутылки.
  14. Запрос скана завис — плашка «отправляю…» навсегда, следующие за ней.
  И по дороге: скан, не сохранившийся уже после выхода из сканера, пропадал
  молча, а дошедший после перечитанного листа в лист не попадал.

Исполняем настоящий код driver/index.html под node (как
tools/test_driver_audit_page.py): SCAN с его _loop, очередь SCANQ, весь раздел
ревизии; вместо jsQR — «что в кадре», вместо сервера — ответы по команде
(принял, нет сети, завис, принял-но-ответ-потерян, отказ), вместо часов и
таймеров — свои. Каждый пункт начинает с чистого листа.

  А. Не сохранилось → навели снова: скан уходит заново, тем же rid; «посчитана».
  Б. Запрос завис: через 8 с обрывается и уходит заново, тем же rid; сервер,
     уже получивший его, узнаёт тот же скан — «посчитана», не «уже посчитана».
  Г. Лента и плашка слева: «Нет в реестре», «Не сохранилось»; плашка слева у
     кода не из реестра убрана, со следующей бутылкой возвращается.
  Д. Крестик: счёт на плашке слева поправлен, плашки ленты на месте.
  Е. Слово на рамке стоит, пока бутылку держат; кадры перестали идти — гаснет
     через 6 с.
  Ж. Открыт вопрос «не та полка»: новая бутылка — «внимание» по разу на
     бутылку, запроса нет.
  З. «Убрать и выйти»: вибрация, сказано одно «Убрано…», без «Подход N».
  И. Обычный выход говорит «Подход N» и ждёт сканы в пути.
  К. Ревизию завершили / отменили с другого телефона: сканер закрывается,
     говорит почему, вибрация ошибки, запрос не повторяется.
  Л. Скан не сохранился уже после выхода — «Не сохранилось · 1 скан» вместо
     «Подход N»; дошёл после перечитанного листа — лист перечитывается; отказ,
     пришедший после выхода, — словом отказа.
  Н. Приёмка товара: у общей очереди срока ответа нет, запрос без signal.

    python3 tools/test_driver_audit_scan_fixes.py
"""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "driver", "index.html")
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


УЗЕЛ = r"""
const fs = require('fs'), src = fs.readFileSync(process.argv[2], 'utf8');
const need = (re, что) => { const m = src.match(re);
  if(!m){ console.log(JSON.stringify({error: 'на странице нет: ' + что})); process.exit(0); } return m[0]; };

// ── часы и таймеры по команде ──
let NOW = Date.UTC(2026, 11, 21, 10, 0), TID = 0; const TIMERS = new Map();
class Часы extends Date { constructor(...a){ a.length ? super(...a) : super(NOW); } static now(){ return NOW; } }
const setT = (fn, ms) => { TIMERS.set(++TID, {at: NOW + (ms || 0), fn}); return TID; };
const flush = () => new Promise(r => setImmediate(r));
async function tick(ms){
  const end = NOW + ms;
  for(;;){
    await flush();
    let next = null;
    for(const [id, t] of TIMERS) if(t.at <= end && (!next || t.at < next.t.at)) next = {id, t};
    if(!next) break;
    NOW = Math.max(NOW, next.t.at); TIMERS.delete(next.id); next.t.fn();
  }
  NOW = end; await flush();
}

// ── экран ──
const plain = h => h.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&amp;/g, '&');
let DOM = {}, ВОПРОС = null;
function el(id){
  let html = '', s = new Set();
  const e = {id, style: {}, value: '', offsetWidth: 10, scrollTop: 0, kids: [], свои: {}, кнопки: [],
    get className(){ return [...s].join(' '); }, set className(v){ s = new Set(String(v).split(/\s+/).filter(Boolean)); },
    get innerHTML(){ return html; },
    set innerHTML(v){
      html = String(v);
      // Что в разметке с id: класс и текст — как стоят в ней.
      e.kids = [...html.matchAll(/\bid="([^"]+)"/g)].map(m => {
        const tag = html.match(new RegExp('<\\w+[^>]*\\bid="' + m[1] + '"[^>]*>([^<]*)')) || ['', ''];
        return {id: m[1], cls: (tag[0].match(/\bclass="([^"]*)"/) || [])[1] || '', txt: tag[1].trim()}; });
      e.кнопки = [...html.matchAll(/<button[^>]*>([\s\S]*?)<\/button>/g)].map(m => ({t: m[1], onclick: null}));
      e.поле = /<textarea/.test(html) ? {value: ''} : null;
    },
    get textContent(){ return plain(html.replace(/<[^>]*>/g, '')); }, set textContent(v){ html = String(v); },
    classList: {add: (...c) => c.forEach(x => s.add(x)), remove: (...c) => c.forEach(x => s.delete(x)), contains: c => s.has(c),
      toggle: (c, on) => { (on === undefined ? !s.has(c) : on) ? s.add(c) : s.delete(c); }},
    setAttribute(){}, querySelectorAll: () => e.кнопки, querySelector: () => e.поле,
    append(...x){ x.forEach(e.appendChild); },
    appendChild(c){ if(c.id) DOM[c.id] = c;
      c.kids.forEach(k => { const x = el(k.id); x.className = k.cls; x.textContent = k.txt; c.свои[k.id] = DOM[k.id] = x; });
      if(c.classList.contains('crw-ask')) ВОПРОС = c; },
    // Убрать со страницы: только своё. Слой, которого на странице уже нет, чужих детей не уносит.
    remove(){ if(ВОПРОС === e) ВОПРОС = null; if(DOM[e.id] === e) delete DOM[e.id];
      for(const k in e.свои) if(DOM[k] === e.свои[k]) delete DOM[k]; }};
  return e;
}
['audScr', 'audT', 'audS', 'audMid', 'audBot', 'audInfo', 'audInfoScrim', 'audInfoBody', 'supScr', '_t'].forEach(id => { DOM[id] = el(id); });
const document = {getElementById: id => DOM[id] || null, createElement: () => el(''), querySelector: () => null,
  querySelectorAll: q => /crw-ask/.test(q) && ВОПРОС ? [ВОПРОС] : []};

// ── сервер ──
// Что за бутылка — по первой букве кода.
const B4 = {home: 'alguses', home_code: 'B4', home_name: 'Алгусес'};
const КНИГА = {
  A: {verdict: 'ok', label: 'abs#', name: 'Absolut 1 ltr', product_id: 'p1', ...B4},
  R: {verdict: 'ok', label: 'red#', name: 'Red Label 1 ltr', product_id: 'p10', ...B4},
  Z: {verdict: 'alien', label: '', name: '', product_id: '', home: '', home_code: '', home_name: ''},
  F: {verdict: 'other', label: 'red#5', name: 'Red Label 1 ltr', product_id: 'p10',
      home: 'tecom', home_code: 'B5', home_name: 'Тиком'},
};
const ДЕНЬ = '2026-12-21.d01', ЗАЛ = [
  {id: 'p1', no: 1, name: 'Absolut 1 ltr', unit: 1, expected: 6, coded: 6, actual: 0, diff: 0, noqr: 0, other: 0, zero: 0, loss: 0, missing: []},
  {id: 'p10', no: 2, name: 'Red Label 1 ltr', unit: 1, expected: 5, coded: 5, actual: 0, diff: 0, noqr: 0, other: 0, zero: 0, loss: 0, missing: []}];
// Лист под сканером: в нём подход этого захода — выходу есть что сказать.
const лист = () => ({ok: true, district_code: 'B4', district_name: 'Алгусес', day: ДЕНЬ, coded: 11, rows: ЗАЛ,
  totals: {positions: 2, scan_qty: 3}, scan: {total: 3, odd: 0},
  sessions: [{id: S.ses(), no: 1, from: '2026-12-21T10:00:00Z', to: '2026-12-21T10:12:00Z', by_name: 'Водитель А', n: 3, odd: 0,
              items: [{id: 'p1', name: 'Absolut 1 ltr', qty: 3}]}],
  audit: {state: 'running', date: '2026-12-21', started_at: '2026-12-21T10:00:00Z', started_by: 'Водитель А',
          finished_at: '', finished_by: '', closed_at: '', note: '', alien: 0, alien_codes: [], short: [], over: []}});
const SCANS = new Map();                 // что в проходе: код → {rid, pid, verdict}
let РЕЖИМ = 'ok', РЯД = 0, КРЕСТИК = 'ok';
const ЖДУТ = [], ПОШЛО = [], ОБОРВАНО = [], ПРОЧЕЕ = [], ЛИСТ = {читан: 0, держать: false, ждут: []};
const счёт = () => { const c = {};
  for(const s of SCANS.values()) if(s.pid && (s.verdict === 'ok' || s.verdict === 'other')) c[s.pid] = (c[s.pid] || 0) + 1;
  return c; };
// Как сервер: бутылка уже в проходе — «не новая», кроме повтора того же скана (rid).
function принять(body){
  const code = body.code, b = КНИГА[code[0]], был = SCANS.get(code);
  if(!был){ SCANS.set(code, {rid: body.rid || '', pid: b.product_id, verdict: b.verdict});
            РЯД = b.verdict === 'other' ? РЯД + 1 : 0; }
  return {ok: true, new: !был || (!!body.rid && был.rid === body.rid), code, count: счёт()[b.product_id] || 0, unit: 1,
          total: SCANS.size, positions: 1, foreign_run: b.verdict === 'other' ? РЯД : 0, foreign_stop: 5,
          ...b, label: b.label ? b.label + code.slice(1) : ''};
}
const drvApi = {drvFetch(path, o){
  o = o || {};
  if(!path.startsWith('/api/driver/audit')){ ПРОЧЕЕ.push({path, signal: !!o.signal}); return Promise.resolve({ok: true}); }
  const имя = path.replace('/api/driver/audit', ''), м = o.method || 'GET';
  if(имя === ''){ ЛИСТ.читан++;
    if(ЛИСТ.держать) return new Promise(res => ЛИСТ.ждут.push(() => res(лист())));   // лист едет, пока не отпустят
    return Promise.resolve().then(лист); }
  if(имя === '/brief') return Promise.resolve({state: 'running', district_code: 'B4', district_name: 'Алгусес', off: false});
  if(имя === '/scan' && м === 'GET') return Promise.resolve().then(() => ({counts: счёт(), total: SCANS.size,
    odd: [...SCANS].filter(([, s]) => s.verdict !== 'ok').map(([code, s]) =>
      ({code, verdict: s.verdict, label: КНИГА[code[0]].label, name: КНИГА[code[0]].name}))}));
  if(имя === '/undo'){
    if(КРЕСТИК !== 'ok') return Promise.resolve({ok: false, error: КРЕСТИК});
    SCANS.delete(o.body.code);
    return Promise.resolve({ok: true, code: o.body.code, total: SCANS.size});
  }
  if(имя === '/foreign-drop'){
    // как сервер: снимает хвост — чужие, что шли подряд
    const codes = [...SCANS].filter(([, s]) => s.verdict === 'other').map(([c]) => c).slice(-РЯД);
    codes.forEach(c => SCANS.delete(c)); РЯД = 0;
    return Promise.resolve({ok: true, removed: codes.length});
  }
  if(имя !== '/scan') return Promise.resolve({ok: true});
  const з = {body: o.body, готов: false, принят: false};
  ПОШЛО.push({code: o.body.code, rid: o.body.rid || '', ses: o.body.ses || '', срок: !!o.signal});
  return new Promise((res, rej) => {
    з.res = res; з.rej = rej;
    if(o.signal) o.signal.addEventListener('abort', () => {
      if(з.готов) return; з.готов = true;
      const i = ЖДУТ.indexOf(з); if(i >= 0) ЖДУТ.splice(i, 1);
      ОБОРВАНО.push(o.body.code); rej(Object.assign(new Error('aborted'), {name: 'AbortError'})); });
    ЖДУТ.push(з);
  });
}};
// Ответить на всё, что ждёт, — как велит РЕЖИМ. Отказ водителю сервер шлёт ответом, не ошибкой.
async function ответ(){
  for(const з of ЖДУТ.splice(0)){
    if(з.готов) continue;
    if(РЕЖИМ === 'нет_сети'){ з.готов = true; з.rej(new TypeError('Failed to fetch')); }
    else if(РЕЖИМ === 'завис') ЖДУТ.push(з);                            // до сервера не дошло, ответа нет
    else if(РЕЖИМ === 'потерян'){ if(!з.принят){ з.принят = true; принять(з.body); } ЖДУТ.push(з); }   // дошло, ответ потерян
    else if(РЕЖИМ.startsWith('отказ:')){ з.готов = true; з.res({ok: false, error: РЕЖИМ.slice(6)}); }
    else { з.готов = true; з.res(принять(з.body)); }
  }
  await flush(); await flush();
}

// ── настоящий код страницы ──
let FRAME = null;
const jsQR = () => FRAME ? {data: FRAME} : null;
const СКАЗАНО = [], ВИБРО = [], ЗВУК = [];
const a = src.indexOf('\nvar AUDS = null;'), b = src.indexOf('\nasync function supClaim(');
if(a < 0 || b < a){ console.log(JSON.stringify({error: 'на странице нет: раздел ревизии'})); process.exit(0); }
const код = [
  need(/const ICO = \{[\s\S]*?\n\};/, 'ICO'), need(/const ICO_QR = [\s\S]*?;\n/, 'ICO_QR'),
  need(/const svg = [\s\S]*?;\n/, 'svg'), need(/const esc = [\s\S]*?\]\)\);\n/, 'esc'), need(/const fmt = [^\n]*\n/, 'fmt'),
  need(/const fmtQty = [\s\S]*?\};?\n/, 'fmtQty'), need(/const _d = [\s\S]*?\};\n/, '_d'), need(/const hhmm = [\s\S]*?;\n/, 'hhmm'),
  need(/const plural = [\s\S]*?\n\};/, 'plural'), need(/const PROF_MG = [\s\S]*?\];/, 'PROF_MG'), need(/const _setText = [^\n]*\n/, '_setText'),
  need(/\nfunction _hap\(вид\)\{[\s\S]*?\n\}\n/, '_hap'),
  need(/\nlet _fOn = false, _fAt = 0, _hAt = 0, _fT = null;\n/, 'состояние слова на рамке'),
  need(/\nfunction camHold\(\)\{[^\n]*\}\n/, 'camHold'),
  need(/const SCAN = \{[\s\S]*?\n\};/, 'SCAN'), need(/\nconst SCANQ = \{[\s\S]*?\n\};/, 'SCANQ'), src.slice(a, b)].join('\n');
const S = new Function('document', 'drvApi', 'toast', 'setTimeout', 'clearTimeout', 'Date', 'requestAnimationFrame',
  'cancelAnimationFrame', 'jsQR', 'navigator', 'window', 'tg', 'SFX', 'AmbarTorch', 'AbortController', `
  let TAB = 'supply';
  const camTorchShow = () => {}, camGlare = () => 'Блик', renderSupply = () => {};
  const blank = (i, t) => 'ПУСТО ' + t, loadFail = (f, t) => 'СБОЙ ' + t;
  ${код}
  return {SCAN, SCANQ, AUDQ, audOpen, audScanOpen, audScanClose, audDrop, audRowInfo,
          aud: () => AUD, вид: () => AUD_VIEW, ses: () => AUD_SES};`)(
  document, drvApi, (t, k) => СКАЗАНО.push([t, k || '']), setT, id => TIMERS.delete(id), Часы, () => 0,
  () => {}, jsQR, {}, {jsQR},
  {HapticFeedback: {notificationOccurred: k => ВИБРО.push(k), impactOccurred: k => ВИБРО.push(k),
                    selectionChanged: () => ВИБРО.push('sel')}},
  {wake(){}, ok: () => ЗВУК.push('ok'), err: () => ЗВУК.push('err'), warn: () => ЗВУК.push('warn')},
  {screen(){}, has(){ return false; }, dimmable(){ return false; }}, AbortController);
const {SCAN} = S;
// Камеру не открываем: start принимает то, что сканер ревизии ему даёт, дальше
// работает настоящий _loop.
SCAN.start = async function(v, onCode, onIdle, onRepeat, onHold){
  Object.assign(this, {video: {readyState: 4, HAVE_ENOUGH_DATA: 4, isConnected: true, videoWidth: 1080, videoHeight: 1920,
      clientWidth: 430, clientHeight: 932, parentElement: {classList: {contains: () => false}}},
    onCode, onIdle, onRepeat, onHold, stream: {getTracks: () => []},
    seen: new Set(), seenAt: new Map(), lastCode: null, missed: true, frames: 0, t0: NOW, lastHit: NOW,
    lastDecode: -1e9, blind: 0, alt: false, cv: {width: 0, height: 0},
    ctx: {drawImage(){}, getImageData(){ return {data: new Uint8ClampedArray(4)}; }}});
  return true; };
SCAN.stop = function(){ this.stream = null; };

let TS = 0;
// Кадр: прошло 100 мс, в окне рамки code (или пусто).
async function frame(code){ await tick(100); FRAME = code || null; TS += 100; if(SCAN.stream) SCAN._loop(TS); await flush(); }
async function frames(code, n){ for(let i = 0; i < n; i++) await frame(code); }
const прочь = () => frames(null, 15);                       // камеру отвели на полторы секунды
// Навели на бутылку и дождались ответа сервера.
async function скан(code){ await frame(code); await ответ(); }
const рамка = () => !DOM.audF ? null : [DOM.audF.className.replace('scan-frame', '').trim(), DOM.audB.textContent];
// Лента: вид плашки, что на ней написано, есть ли крестик.
const лента = () => !DOM.audFeed ? null
  : [...DOM.audFeed.innerHTML.matchAll(/<div class="scan-row (\w+)"[\s\S]*?<span class="scan-code">([^<]*)<\/span>(<button class="scan-del")?/g)]
      .map(m => [m[1], plain(m[2]), m[3] ? '✕' : '']);
const плашка = () => { const c = DOM.audChip; if(!c) return null;
  return c.classList.contains('off') ? 'нет' : DOM.audChipN.textContent + ' ' + DOM.audChipC.textContent; };
const строка = code => S.aud().rows.findIndex(r => r.code === code);
// Карточка плашки: слово и его цвет.
const карточка = code => { DOM.audInfoBody.innerHTML = ''; S.audRowInfo(строка(code));
  const m = DOM.audInfoBody.innerHTML.match(/<span class="si-tag (\w*)">([^<]*)<\/span>/); return m ? [plain(m[2]), m[1]] : null; };
const посылки = code => ПОШЛО.filter(p => p.code === code);
const вопрос = () => ВОПРОС ? ВОПРОС.textContent.replace(/\s+/g, ' ').trim() : null;

const O = {};
let напечатано = false;
// Ждали то, что не случилось, — печатаем, что успели: остальные пункты провалятся словами.
process.on('beforeExit', () => { if(!напечатано){ напечатано = true;
  console.log(JSON.stringify({...O, error: 'сценарий повис: ждали то, что не случилось'})); } });
// Дать времени идти, пока дело не сделано. Не сделано за срок — идём дальше.
async function дождаться(p, мс, отвечать){
  let готов = false; Promise.resolve(p).then(() => { готов = true; }, () => { готов = true; });
  for(let t = 0; t < (мс || 20000) && !готов; t += 100){ await tick(100); if(отвечать) await ответ(); }
  return готов; }
// Каждый пункт — с чистого листа: сервер пуст, сканер открыт заново, что бы ни осталось от прошлого.
async function чисто(){
  РЕЖИМ = 'ok'; КРЕСТИК = 'ok';
  ЛИСТ.держать = false; ЛИСТ.ждут.splice(0).forEach(f => f());
  if(ВОПРОС) ВОПРОС.кнопки[1].onclick();
  await ответ();
  if(S.вид() === 'scan') await дождаться(S.audScanClose(true), 20000, true);
  for(let i = 0; i < 150 && (S.AUDQ.busy || S.AUDQ.items.length); i++){ await tick(200); await ответ(); }
  await tick(1000);
  SCANS.clear(); РЯД = 0; ПОШЛО.length = 0; ОБОРВАНО.length = 0;
  await S.audOpen(); await S.audScanOpen(); await flush();
  СКАЗАНО.length = 0; ВИБРО.length = 0; ЗВУК.length = 0;
}
async function пункт(имя, f){
  try{ await чисто(); await f(); }catch(e){ O['сбой_' + имя] = String(e && e.stack || e).slice(0, 400); } }

(async () => {
  await пункт('А', async () => {                                           // не сохранилось → навели снова
    await скан('A1');
    РЕЖИМ = 'нет_сети';
    for(let i = 0; i < 80; i++){ await frame('R1'); await ответ(); }       // шесть попыток, камера на бутылке
    O.А_не_дошёл = [рамка(), лента()[0], посылки('R1').length, SCANS.has('R1')];
    O.А_карточка = карточка('R1');
    РЕЖИМ = 'ok';
    await прочь(); await frame('R1');                                      // навели на неё снова
    O.А_снова_сразу = рамка();
    await ответ();
    O.А_снова = [рамка(), лента()[0], посылки('R1').length, SCANS.has('R1')];
    const r1 = посылки('R1').map(p => p.rid), a1 = посылки('A1').map(p => p.rid);
    O.А_тот_же_скан = [new Set(r1).size, (r1[0] || '').length >= 8, r1[0] !== a1[0]];
    await прочь(); await frame('R1'); await ответ();                       // а на посчитанную — как раньше
    O.А_посчитанная = [рамка(), посылки('R1').length];
  });

  await пункт('Б', async () => {                                           // запрос завис
    РЕЖИМ = 'потерян';                                                     // сервер получил, ответ не дошёл
    await frame('R2'); await ответ();
    await frames('R2', 40);
    O.Б_ждём = [лента()[0], карточка('R2'), ОБОРВАНО.slice(), SCANS.has('R2')];
    await frames('R2', 55);                                                // 9,6 с: срок вышел на восьмой, повтор ушёл
    O.Б_оборван = [ОБОРВАНО.slice(), посылки('R2').length, посылки('R2').every(p => p.срок)];
    РЕЖИМ = 'ok'; await ответ();
    O.Б = [рамка(), лента()[0], new Set(посылки('R2').map(p => p.rid)).size, плашка()];
    РЕЖИМ = 'завис';                                                       // до сервера не дошло вовсе
    await прочь(); await frame('R3'); await ответ(); await frames('R3', 95);
    РЕЖИМ = 'ok'; await ответ();
    O.Б_не_дошло = [рамка(), лента()[0], посылки('R3').length, ОБОРВАНО.slice(), плашка()];
  });

  await пункт('Г', async () => {                                           // лента и плашка слева
    await скан('A1');
    O.Г_своя = плашка();
    await прочь(); await скан('Z1');
    O.Г_не_из_реестра = [рамка(), лента()[0], плашка()];
    await прочь(); await скан('R1');
    O.Г_следующая = плашка();
  });

  await пункт('Д', async () => {                                           // крестик
    for(const c of ['A1', 'Z1', 'R1', 'A2']){ await прочь(); await скан(c); }
    O.Д_до = [плашка(), лента().map(x => x[1] + x[2])];
    ВИБРО.length = 0;
    await дождаться(S.audDrop(строка('A2')), 3000); await flush();
    O.Д = [плашка(), лента().map(x => x[0] + ' ' + x[1] + x[2]), SCANS.has('A2'), ВИБРО.slice()];
    await frame('A2'); await ответ();                                      // снятую камера берёт снова
    O.Д_снова = [рамка(), плашка()];
  });

  await пункт('Е', async () => {                                           // слово на рамке
    await скан('A3');
    await frames('A3', 70);                                                // 7 с на бутылке
    O.Е_держат = рамка();
    await tick(5800); O.Е_кадров_нет = рамка();                            // кадры перестали идти
    await tick(400); O.Е_погасло = рамка();
  });

  await пункт('Ж', async () => {                                           // вопрос «не та полка» и «Убрать и выйти»
    await скан('A1');
    for(const c of ['F1', 'F2', 'F3', 'F4']){ await прочь(); await скан(c); }
    O.Ж_до_пятой = !!ВОПРОС;
    await прочь(); await скан('F5');
    O.Ж_вопрос = вопрос();
    let n = ПОШЛО.length; ВИБРО.length = 0; ЗВУК.length = 0;
    await прочь(); await frames('A4', 6);                                  // новая бутылка под камерой, вопрос открыт
    O.Ж_новая = [ПОШЛО.length - n, ВИБРО.slice(), ЗВУК.slice(), строка('A4')];
    await прочь(); await frames('R4', 3); await frames('A4', 3);
    O.Ж_ещё = [ПОШЛО.length - n, ВИБРО.slice(), ЗВУК.slice()];
    n = ПОШЛО.length; ВИБРО.length = 0; СКАЗАНО.length = 0;
    const было = ЛИСТ.читан;
    if(ВОПРОС) ВОПРОС.кнопки[0].onclick(); await flush();                  // «Убрать и выйти»
    await frames('A4', 2); await tick(1000);
    O.З = [ПОШЛО.length - n, S.вид(), !DOM.audCam, !!SCAN.stream, СКАЗАНО.slice(), ВИБРО.slice(),
           [...SCANS.keys()].filter(c => c[0] === 'F').length, ЛИСТ.читан - было];
  });

  await пункт('И', async () => {                                           // обычный выход
    for(const c of ['Z1', 'A1', 'A2']){ await прочь(); await скан(c); }
    await дождаться(S.audScanClose(), 3000); await tick(1000);
    O.И_сказано = СКАЗАНО.slice();
    await S.audScanOpen(); await flush();
    СКАЗАНО.length = 0; const было = ЛИСТ.читан; РЕЖИМ = 'завис';
    await frame('A5'); await ответ();                                      // скан в пути
    const выход = S.audScanClose(), ещё = S.audScanClose();                // и второе нажатие, пока слой уезжает
    await tick(1500);
    O.И_ждёт = [ЛИСТ.читан - было, СКАЗАНО.slice()];
    РЕЖИМ = 'ok'; await ответ(); await дождаться(Promise.all([выход, ещё]), 3000);
    O.И = [ЛИСТ.читан - было, СКАЗАНО.slice(), SCANS.has('A5')];
  });

  await пункт('И2', async () => {                                          // скан дошёл, пока лист ехал
    РЕЖИМ = 'завис';
    await frame('A5'); await ответ();
    const было = ЛИСТ.читан; ЛИСТ.держать = true;
    const выход = S.audScanClose();
    await tick(9400);                                                      // очередь не дождались, лист запрошен; срок вышел, повтор ушёл
    O.И2_едет = [ЛИСТ.читан - было, ЛИСТ.ждут.length, SCANS.has('A5')];
    РЕЖИМ = 'ok'; await ответ();                                           // скан дошёл, лист ещё едет
    ЛИСТ.держать = false; ЛИСТ.ждут.splice(0).forEach(f => f());
    await дождаться(выход, 3000);
    O.И2 = [ЛИСТ.читан - было, SCANS.has('A5'), СКАЗАНО.slice()];
  });

  await пункт('К', async () => {                                           // ревизию завершили с другого телефона
    await скан('A6');
    РЕЖИМ = 'отказ:finished'; const n = ПОШЛО.length; ВИБРО.length = 0; СКАЗАНО.length = 0;
    await прочь(); await frame('A7');
    O.К_сразу = рамка();
    for(let i = 0; i < 100; i++){ await ответ(); await tick(100); }        // 10 с: повторов быть не должно
    O.К = [ПОШЛО.length - n, S.вид(), !DOM.audCam, !!SCAN.stream, СКАЗАНО.slice(), ВИБРО.slice(-1), SCANS.has('A7')];
  });
  await пункт('К2', async () => {                                          // …отменили
    await скан('A8');
    РЕЖИМ = 'отказ:not_started'; СКАЗАНО.length = 0;
    await прочь(); await frame('R5'); await ответ(); await tick(1000);
    O.К_отменили = [S.вид(), СКАЗАНО.slice()];
  });

  await пункт('Л', async () => {                                           // скан не сохранился уже после выхода
    РЕЖИМ = 'нет_сети';
    await frame('R7');
    const выход = S.audScanClose();
    for(let i = 0; i < 90; i++){ await tick(100); await ответ(); }         // шесть попыток за 6,6 с
    await дождаться(выход, 3000);
    O.Л = [СКАЗАНО.slice(), ВИБРО.slice(-1), SCANS.has('R7'), посылки('R7').length];
  });
  await пункт('Л2', async () => {                                          // …а этот дошёл, когда лист уже перечитали
    const было = ЛИСТ.читан;
    РЕЖИМ = 'завис';
    await frame('R8'); await ответ();
    const выход = S.audScanClose();
    await tick(7700); await дождаться(выход, 1000);                        // очередь не дождались
    O.Л_поздно_до = [СКАЗАНО.slice(), ЛИСТ.читан - было, SCANS.has('R8')];
    await tick(1700); РЕЖИМ = 'ok'; await ответ(); await tick(200);        // срок вышел, повтор дошёл
    O.Л_поздно = [СКАЗАНО.slice(), ЛИСТ.читан - было, SCANS.has('R8')];
  });
  await пункт('Л3', async () => {                                          // …а эти два не сохранились: сказать раз, про оба
    const было = ЛИСТ.читан;
    РЕЖИМ = 'завис';
    await frame('R0'); await прочь(); await frame('A0');
    const выход = S.audScanClose();
    await tick(7700); await дождаться(выход, 1000);
    РЕЖИМ = 'нет_сети';
    for(let i = 0; i < 220; i++){ await tick(100); await ответ(); }
    O.Л_два = [СКАЗАНО.slice(), ЛИСТ.читан - было, ВИБРО.filter(x => x === 'error').length];
  });
  await пункт('Л4', async () => {                                          // …а на этот пришёл отказ: ревизию завершили
    РЕЖИМ = 'завис';
    await frame('R6'); await ответ();
    const выход = S.audScanClose();
    await tick(1000);
    РЕЖИМ = 'отказ:finished'; await ответ();
    await дождаться(выход, 3000);
    O.Л_отказ = [СКАЗАНО.slice(), ВИБРО.slice(-1), посылки('R6').length];
  });

  await пункт('Л5', async () => {                                          // вышли и сразу вернулись в сканер, а скан прошлого захода не сохранился
    РЕЖИМ = 'нет_сети';
    await frame('R7');
    const выход = S.audScanClose();
    await tick(600);                                                       // слой уехал
    await S.audScanOpen(); await flush();                                  // вернулись
    for(let i = 0; i < 90; i++){ await tick(100); await ответ(); }
    await дождаться(выход, 3000);
    O.Л_вернулись = [СКАЗАНО.slice(), ВИБРО.filter(x => x === 'error').length, S.вид(), лента()];
  });

  await пункт('Н', async () => {                                           // общая очередь приёмки товара
    S.SCANQ.push({path: '/api/driver/supply/scan', body: {code: 'X'}}); await flush();
    O.Н = [S.SCANQ.ms, S.AUDQ.ms, ПРОЧЕЕ.slice()];
  });

  напечатано = true;
  console.log(JSON.stringify(O));
})().catch(e => { напечатано = true; console.log(JSON.stringify({...O, error: String(e && e.stack || e)})); });
"""


def сцена():
    with tempfile.TemporaryDirectory() as t:
        js = os.path.join(t, "run.js")
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        r = subprocess.run(["node", js, PAGE], capture_output=True, text=True, timeout=180)
    try:
        v = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        v = {"error": f"узел ничего не напечатал (код {r.returncode}): {r.stderr.strip()[-600:]}"}
    # Оборвался посередине — пункты до обрыва сверяем как есть, остальные провалятся словами.
    eq("сценарий дошёл до конца", (v.get("error") or "")[:800], "")
    eq("ни один пункт не оборвался", {k: v[k] for k in v if k.startswith("сбой_")}, {})
    return v


def main():
    O = сцена()
    g = lambda k: O.get(k)                                   # нет пункта — None, и сравнение провалится словами
    ЗЕЛ, ЖЁЛТ, КРАСН = ["ok", "посчитана"], ["again", "уже посчитана"], ["err", "не сохранилось"]
    RED, ABS = "Red Label 1 ltr", "Absolut 1 ltr"
    ПОДХОД = ["Подход 1 · 3 бутылки", ""]

    print("А. Не сохранилось → навели снова")
    eq("шесть попыток не дошли: «не сохранилось», плашка красная, на сервере бутылки нет",
       g("А_не_дошёл"), [КРАСН, ["fail", "Не сохранилось", ""], 6, False])
    eq("карточка такой плашки", g("А_карточка"), ["не сохранилось", "bad"])
    eq("навели снова — сразу «посчитана», а не «уже посчитана»", g("А_снова_сразу"), ЗЕЛ)
    eq("ушла седьмым запросом и записана: плашка с названием и крестиком", g("А_снова"), [ЗЕЛ, ["new", RED, "✕"], 7, True])
    eq("все семь запросов — один скан (rid один, не пустой, у другой бутылки другой)", g("А_тот_же_скан"), [1, True, True])
    eq("на посчитанную навели ещё раз — «уже посчитана», запроса нет", g("А_посчитанная"), [ЖЁЛТ, 7])

    print("Б. Запрос завис")
    eq("ответа нет 4 с: плашка «отправляю…», сервер бутылку уже записал",
       g("Б_ждём"), [["sending", "…", ""], ["отправляю…", "warn"], [], True])
    eq("через 8 с запрос оборван и ушёл заново, оба — со сроком", g("Б_оборван"), [["R2"], 2, True])
    eq("повтор сервер узнал: «посчитана», плашка с крестиком, счёт на плашке слева",
       g("Б"), [ЗЕЛ, ["new", RED, "✕"], 1, RED + " 1/5"])
    eq("до сервера не дошло вовсе — после срока дошло повтором",
       g("Б_не_дошло"), [ЗЕЛ, ["new", RED, "✕"], 2, ["R2", "R3"], RED + " 2/5"])

    print("Г. Лента и плашка слева")
    eq("своя бутылка — плашка слева со счётом", g("Г_своя"), ABS + " 1/6")
    eq("не из реестра: в ленте «Нет в реестре», плашки слева нет",
       g("Г_не_из_реестра"), [["err", "нет в реестре"], ["new", "Нет в реестре", "✕"], "нет"])
    eq("следующая бутылка — плашка слева снова на месте", g("Г_следующая"), RED + " 1/5")

    print("Д. Крестик")
    eq("до крестика: на плашке слева 2 из 6, в ленте четыре плашки",
       g("Д_до"), [ABS + " 2/6", [ABS + "✕", RED + "✕", "Нет в реестре✕", ABS + "✕"]])
    eq("после: на плашке 1 из 6; остальные три плашки на месте, с крестиками; на сервере снятой нет",
       g("Д"), [ABS + " 1/6", ["new " + RED + "✕", "new Нет в реестре✕", "new " + ABS + "✕"], False, ["light"]])
    eq("снятую бутылку камера берёт снова", g("Д_снова"), [ЗЕЛ, ABS + " 2/6"])

    print("Е. Слово на рамке")
    eq("бутылку держат 7 с — слово стоит", g("Е_держат"), ЗЕЛ)
    eq("кадры перестали идти: 5,8 с — ещё стоит", g("Е_кадров_нет"), ЗЕЛ)
    eq("…через 6 с — погасло", g("Е_погасло"), ["", ""])

    print("Ж. Открыт вопрос «не та полка»")
    eq("до пятой чужой подряд вопроса нет", g("Ж_до_пятой"), False)
    eq("на пятой — вопрос", g("Ж_вопрос"), "Это полка B5 Тиком Ревизия B4 Алгусес · подряд 5 с B5 Убрать и выйти Продолжить")
    eq("новая бутылка под камерой шесть кадров: запроса нет, плашки нет, «внимание» один раз",
       g("Ж_новая"), [0, ["warning"], ["warn"], -1])
    eq("другая бутылка и снова первая — по разу на каждую смену", g("Ж_ещё"),
       [0, ["warning", "warning", "warning"], ["warn", "warn", "warn"]])

    print("З. «Убрать и выйти»")
    eq("запросов скана нет; сканер закрыт, камера выключена; сказано одно «Убрано…»; вибрация; чужие сняты; лист перечитан раз",
       g("З"), [0, "sheet", True, False, [["Убрано 5 сканов с B5", ""]], ["warning"], 0, 1])

    print("И. Обычный выход")
    eq("выход говорит, что дал подход", g("И_сказано"), [ПОДХОД])
    eq("скан в пути: лист ещё не перечитан, ничего не сказано", g("И_ждёт"), [0, []])
    eq("дошёл — лист перечитан один раз (второе нажатие не в счёт), сказано один раз", g("И"), [1, [ПОДХОД], True])

    eq("скан в пути, лист уже запрошен и едет", g("И2_едет"), [1, 1, False])
    eq("скан дошёл, пока лист ехал, — лист перечитан ещё раз, сказано один раз", g("И2"), [2, True, [ПОДХОД]])

    print("К. Ревизию завершили или отменили с другого телефона")
    eq("скан уходит как обычно — зелёным", g("К_сразу"), ЗЕЛ)
    eq("отказ: один запрос без повторов, сканер закрыт, «Ревизию уже завершили», вибрация ошибки, на сервере бутылки нет",
       g("К"), [1, "sheet", True, False, [["Ревизию уже завершили", "err"]], ["error"], False])
    eq("отменили — «Ревизию отменили»", g("К_отменили"), ["sheet", [["Ревизию отменили", "err"]]])

    print("Л. Скан не сохранился уже после выхода")
    eq("сказано одно «Не сохранилось · 1 скан», вибрация ошибки",
       g("Л"), [[["Не сохранилось · 1 скан", "err"]], ["error"], False, 6])
    eq("очередь не дождались: лист перечитан, «Подход 1 · 3 бутылки»", g("Л_поздно_до"), [[ПОДХОД], 1, False])
    eq("скан дошёл позже — лист перечитан ещё раз, нового не сказано", g("Л_поздно"), [[ПОДХОД], 2, True])
    eq("два скана не сохранились после перечитанного листа — сказано один раз про оба, лист перечитан ещё раз",
       g("Л_два"), [[ПОДХОД, ["Не сохранилось · 2 скана", "err"]], 2, 1])
    eq("после выхода пришёл отказ — сказано его слово, не «Не сохранилось»; запрос один",
       g("Л_отказ"), [[["Ревизию уже завершили", "err"]], ["error"], 1])

    eq("вышли и сразу вернулись в сканер: про несохранённый скан сказано один раз, сканер открыт, лента нового захода пуста",
       g("Л_вернулись"), [[["Не сохранилось · 1 скан", "err"]], 1, "scan", []])

    print("Н. Приёмка товара")
    eq("у общей очереди срока ответа нет, у ревизии — 8 с; запрос приёмки без signal",
       g("Н"), [0, 8000, [{"path": "/api/driver/supply/scan", "signal": False}]])

    print()
    if FAIL:
        print("НЕ ПРОШЛИ:", len(FAIL))
        for f in FAIL:
            print("  ·", f)
        sys.exit(1)
    print("всё прошло")


if __name__ == "__main__":
    main()
