"""STAR → склад → ревизия, сканер: огрехи, найденные при описании скана ревизии
для ChatGPT (21 дек 2026), — что с ними стало. Владелец: «и чини ещё что нашёл».

Было (каждое — со стенда, 21 дек 2026):
  1. Скан не сохранился; навели на бутылку снова — «уже посчитана», а она не
     посчитана: повторно её было не отправить.
  2. Карточка плашки писала зелёное «посчитана» коду не из реестра, списанной,
     ушедшей с заказом.
  3. После «Убрать и выйти» слой уезжает полсекунды, камера читает: бутылка,
     оставшаяся в окне, записывалась в ревизию.
  4. Скан принимался в уже завершённую ревизию; сканер говорил «посчитана».
  6. Слово на рамке гасло через 6 с, хотя бутылку держали перед камерой.
  7. После крестика из ленты пропадали все обычные плашки; плашка слева
     показывала старый счёт.
  8. У кода не из реестра в ленте стояло «…», плашка слева оставалась от
     прошлой бутылки.
  10. «Подход N · K бутылок» ложилось на кнопку «Продолжить сканирование»;
      после «Убрать и выйти» эту строку сразу перекрывало «Убрано…».
  12. Пока открыт вопрос «не та полка», камера молча не брала бутылки.
  14. Запрос скана завис — плашка «отправляю…» навсегда, следующие за ней.

Проверяем исполнением настоящего кода страницы (как tools/test_aud_aim_name.py):
из owner/index.html вынимаются SCAN с его _loop, очередь SCANQ и всё про сканер
ревизии; вместо jsQR — «что в кадре», вместо сервера — ответы по команде
(принял, нет сети, завис, принял-но-ответ-потерян, отказ 409), вместо часов и
таймеров — свои.

  А. Не сохранилось → навели снова: скан уходит заново, тем же rid; «посчитана».
  Б. Запрос завис: через 8 с обрывается и уходит заново, тем же rid; сервер,
     уже получивший его, узнаёт тот же скан — «посчитана», не «уже посчитана».
  В. Карточка плашки: слово и цвет по вердикту.
  Г. Лента и плашка слева: «Нет в реестре», «Не сохранилось»; плашка слева у
     кода не из реестра убрана, со следующей бутылкой возвращается.
  Д. Крестик: обычные плашки на месте, счёт на плашке слева поправлен.
  Е. Слово на рамке стоит, пока бутылку держат; кадры перестали идти — гаснет
     через 6 с.
  Ж. Открыт вопрос «не та полка»: новая бутылка — «внимание» по разу на
     бутылку, запроса нет.
  З. «Убрать и выйти»: бутылка в окне после нажатия не записывается, на давно
     посчитанную сканер уже не отзывается; сказано одно «Убрано…», без «Подход N».
  И. Обычный выход говорит «Подход N»; ждёт сканы в пути; второе нажатие, пока
     слой уезжает, ничего не делает.
  К. Ревизию завершили / отменили с другого телефона: сканер закрывается и
     говорит почему, запрос не повторяется; то же по крестику.
  Л. Скан не сохранился уже после выхода — «Не сохранилось · 1 скан» вместо
     «Подход N»; дошёл после того, как лист перечитали, — лист перечитывается.
  М. Состояние прохода приехало позже первых сканов — лента не стёрта.
  Н. Остальные сканеры: у общей очереди срока ответа нет, запрос без signal.
  О. Вёрстка: сообщение над подвалом идущей ревизии.

    python3 tools/test_aud_scan_fixes.py
"""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const need = (re, what) => { const m = src.match(re);
  if(!m){ console.log(JSON.stringify({error: 'на странице нет: ' + what})); process.exit(0); }
  return m[0]; };

// ── часы и таймеры по команде ──────────────────────────────────────────────
let NOW = 1700000000000, TID = 0; const TIMERS = new Map();
const fakeDate = {now: () => NOW};
const setT = (fn, ms) => { TIMERS.set(++TID, {at: NOW + (ms || 0), fn}); return TID; };
const clearT = id => { TIMERS.delete(id); };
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

// ── экран: слой камеры со своей разметкой ──────────────────────────────────
const plain = h => h.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&amp;/g, '&');
let DOM = {};
const el = (cls, txt) => { const e = {className: cls || '', html: txt || '', offsetWidth: 1, style: {}, kids: {}, id: ''};
  Object.defineProperty(e, 'innerHTML', {get: () => e.html, set: v => { e.html = String(v); e.kids = {};
    const re = /<(\w+)((?:\s+[\w-]+(?:="[^"]*")?)*)\s*\/?>([^<]*)/g; let m;
    while((m = re.exec(e.html))){
      const id = (m[2].match(/\bid="([^"]*)"/) || [])[1]; if(!id) continue;
      e.kids[id] = el((m[2].match(/\bclass="([^"]*)"/) || [])[1] || '', m[3].trim()); } }});
  Object.defineProperty(e, 'textContent', {get: () => plain(e.html.replace(/<[^>]*>/g, '')),
    set: v => { e.html = String(v).replace(/&/g, '&amp;').replace(/</g, '&lt;'); }});
  const set = () => new Set(e.className.split(/\s+/).filter(Boolean));
  e.classList = {
    add: (...k) => { const s = set(); k.forEach(x => s.add(x)); e.className = [...s].join(' '); },
    remove: (...k) => { const s = set(); k.forEach(x => s.delete(x)); e.className = [...s].join(' '); },
    toggle: (k, on) => { const s = set(); (on === undefined ? !s.has(k) : on) ? s.add(k) : s.delete(k); e.className = [...s].join(' '); },
    contains: k => set().has(k)};
  e.appendChild = c => { DOM[c.id] = c; Object.assign(DOM, c.kids); };
  e.remove = () => { if(DOM[e.id] === e) delete DOM[e.id];
    for(const k in e.kids) if(DOM[k] === e.kids[k]) delete DOM[k]; };
  return e; };
const page0 = () => { DOM = {stkOv: el('ov'), stkBackBtn: el(''), stkMid: el(''), stkFoot: el('')}; };
const document = {
  getElementById: id => DOM[id] || null,
  createElement: () => el(''),
  querySelector: sel => { const [a, b] = String(sel).split(/\s+/).map(s => s.replace(/^#/, ''));
    return (DOM[a] && DOM[a].kids && DOM[a].kids[b]) || null; }};

// ── сервер ─────────────────────────────────────────────────────────────────
// Что за бутылка — по первой букве кода.
const B4 = {home: 'alguses', home_code: 'B4', home_name: 'Алгусес'};
const КНИГА = {
  A: {verdict: 'ok', label: 'abs#', name: 'Absolut 1 ltr', product_id: 'p1', ...B4},
  R: {verdict: 'ok', label: 'red#', name: 'Red Label 1 ltr', product_id: 'p10', ...B4},
  Z: {verdict: 'alien', label: '', name: '', product_id: '', home: '', home_code: '', home_name: ''},
  W: {verdict: 'written', label: 'abs#9', name: 'Absolut 1 ltr', product_id: 'p1', ...B4},
  S: {verdict: 'sold', label: 'red#9', name: 'Red Label 1 ltr', product_id: 'p10', ...B4},
  F: {verdict: 'other', label: 'red#5', name: 'Red Label 1 ltr', product_id: 'p10',
      home: 'tecom', home_code: 'B5', home_name: 'Тиком'},
};
const SCANS = new Map();                 // что в проходе: код → {rid, pid, verdict}
let РЕЖИМ = 'ok', РЯД = 0, ДЕРЖАТЬ_СОСТОЯНИЕ = '', КРЕСТИК = 'ok';
const ЖДУТ = [], ПОШЛО = [], ОБОРВАНО = [], СОСТОЯНИЯ = [], ПРОЧЕЕ = [];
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
const отказ = код => Object.assign(new Error('HTTP 409'), {status: 409, payload: {error: код}});
const ownerApi = {ownerFetch(path, o){
  o = o || {};
  if(o.method !== 'POST'){               // состояние прохода при входе в сканер и после крестика
    const ответ = () => ({counts: счёт(), total: SCANS.size,
      odd: [...SCANS].filter(([, s]) => s.verdict !== 'ok').map(([code, s]) =>
        ({code, verdict: s.verdict, label: КНИГА[code[0]].label, name: КНИГА[code[0]].name}))});
    // придержать: 'ответ' — что сервер знает, когда ответ дойдёт; 'снимок' — что знал, когда спросили
    if(ДЕРЖАТЬ_СОСТОЯНИЕ){ const снимок = ДЕРЖАТЬ_СОСТОЯНИЕ === 'снимок' ? ответ() : null;
      return new Promise(res => СОСТОЯНИЯ.push(() => res(снимок || ответ()))); }
    return Promise.resolve().then(ответ);
  }
  if(path.endsWith('/scan/undo')){
    if(КРЕСТИК !== 'ok') return Promise.reject(отказ(КРЕСТИК));
    SCANS.delete(o.body.code);
    return Promise.resolve({ok: true, code: o.body.code, total: SCANS.size, positions: 1});
  }
  if(path.endsWith('/scan/foreign-drop')){
    // как сервер: снимает хвост — чужие, что шли подряд
    const codes = [...SCANS].filter(([, s]) => s.verdict === 'other').map(([c]) => c).slice(-РЯД);
    codes.forEach(c => SCANS.delete(c)); РЯД = 0;
    return Promise.resolve({ok: true, removed: codes.length, codes});
  }
  if(!path.endsWith('/audit/scan')){ ПРОЧЕЕ.push({path, signal: !!o.signal}); return Promise.resolve({ok: true}); }
  const з = {body: o.body, готов: false, принят: false};
  ПОШЛО.push({code: o.body.code, rid: o.body.rid || '', срок: !!o.signal});
  return new Promise((res, rej) => {
    з.res = res; з.rej = rej;
    if(o.signal) o.signal.addEventListener('abort', () => {
      if(з.готов) return; з.готов = true;
      const i = ЖДУТ.indexOf(з); if(i >= 0) ЖДУТ.splice(i, 1);
      ОБОРВАНО.push(o.body.code); rej(Object.assign(new Error('aborted'), {name: 'AbortError'})); });
    ЖДУТ.push(з);
  });
}};
// Ответить на всё, что ждёт, — как велит РЕЖИМ.
async function ответ(){
  for(const з of ЖДУТ.splice(0)){
    if(з.готов) continue;
    if(РЕЖИМ === 'нет_сети'){ з.готов = true; з.rej(new TypeError('Failed to fetch')); }
    else if(РЕЖИМ === 'завис') ЖДУТ.push(з);                            // до сервера не дошло, ответа нет
    else if(РЕЖИМ === 'потерян'){ if(!з.принят){ з.принят = true; принять(з.body); } ЖДУТ.push(з); }   // дошло, ответ потерян
    else if(РЕЖИМ.startsWith('отказ:')){ з.готов = true; з.rej(отказ(РЕЖИМ.slice(6))); }
    else { з.готов = true; з.res(принять(з.body)); }
  }
  await flush(); await flush();
}

// ── настоящий код страницы ─────────────────────────────────────────────────
let FRAME = null;
const jsQR = () => FRAME ? {data: FRAME} : null;
const СКАЗАНО = [], ВИБРО = [], ЗВУК = [];
let ВОПРОС = null, КАРТОЧКА = null;
const ЛИСТ = {открыт: 0, обновлён: 0, подходы: ses => [{id: ses, no: 1, n: 3}], держать: false, ждут: []};
const page = [
  need(/const SCAN = \{[\s\S]*?\n\};/, 'SCAN'),
  need(/\nconst SCANQ = \{[\s\S]*?\n\};/, 'SCANQ'),
  need(/\nlet AUD = \{[^\n]*\n/, 'AUD'), need(/\nlet AUDQ = null;[^\n]*\n/, 'AUDQ'),
  need(/\nfunction audQ\(\)\{[\s\S]*?\n\}\n/, 'audQ'),
  need(/\nconst AUD_V = \{[\s\S]*?\n\};/, 'AUD_V'),
  need(/\nconst AUD_NO = \{[^\n]*\n/, 'AUD_NO'), need(/\nfunction _audHap\(k\)\{[\s\S]*?\n\}\n/, '_audHap'),
  need(/\nfunction escS\(s\)\{[^\n]*\}\n/, 'escS'),
  need(/\nfunction _setText\(id, txt\)\{[^\n]*\}\n/, '_setText'),
  need(/\nfunction pluralize\(n, one, few, many\)\{[\s\S]*?\n\}\n/, 'pluralize'),
  need(/\nconst FLASH = \{[\s\S]*?\n\};/, 'FLASH'),
  need(/\nlet _flashT = null, _flashAt = 0, _holdAt = 0, _flashOn = false;\n/, 'состояние слова на рамке'),
  need(/\nfunction qrFlashClear\(\)\{[\s\S]*?\n\}\n/, 'qrFlashClear'),
  need(/\nfunction qrFlash\(kind, say\)\{[\s\S]*?\n\}\n/, 'qrFlash'),
  need(/\nfunction qrHold\(\)\{[^\n]*\}\n/, 'qrHold'),
  need(/\nfunction qrFlashFade\(\)\{[\s\S]*?\n\}\n/, 'qrFlashFade'),
  need(/\nfunction qrIdle\(sinceMs, frames, fps\)\{[\s\S]*?\n\}\n/, 'qrIdle'),
  need(/\nasync function audScanOpen\(\)\{[\s\S]*?\n\}\n/, 'audScanOpen'),
  need(/\nasync function audScanClose\(молча\)\{[\s\S]*?\n\}\n/, 'audScanClose'),
  need(/\nasync function audDrain\(мс\)\{[\s\S]*?\n\}\n/, 'audDrain'),
  need(/\nfunction audLate\(err, проход\)\{[\s\S]*?\n\}\n/, 'audLate'),
  need(/\nfunction audLostSay\(проход\)\{[\s\S]*?\n\}\n/, 'audLostSay'),
  need(/\nfunction audChipSet\(name, n, exp\)\{[\s\S]*?\n\}\n/, 'audChipSet'),
  need(/\nlet _audAimT = null;\n/, '_audAimT'), need(/\nfunction audAim\(code\)\{[\s\S]*?\n\}\n/, 'audAim'),
  need(/\nfunction audRepeat\(code\)\{[\s\S]*?\n\}\n/, 'audRepeat'),
  need(/\nfunction audIdle\(sinceMs, frames, fps\)\{[\s\S]*?\n\}\n/, 'audIdle'),
  need(/\nfunction audAimPaint\(\)\{[\s\S]*?\n\}\n/, 'audAimPaint'),
  need(/\nasync function audLoadState\(\)\{[\s\S]*?\n\}\n/, 'audLoadState'),
  need(/\nfunction audSave\(code, rid\)\{[\s\S]*?\n\}\n/, 'audSave'),
  need(/\nfunction audDone\(err, r, job\)\{[\s\S]*?\n\}\n/, 'audDone'),
  need(/\nasync function audForeign\(r\)\{[\s\S]*?\n\}\n/, 'audForeign'),
  need(/\nfunction audPaint\(\)\{[\s\S]*?\n\}\n/, 'audPaint'),
  need(/\nasync function audDrop\(i\)\{[\s\S]*?\n\}\n/, 'audDrop'),
  need(/\nfunction audChipSync\(\)\{[\s\S]*?\n\}\n/, 'audChipSync'),
  need(/\nfunction audRowInfo\(i\)\{[\s\S]*?\n\}\n/, 'audRowInfo'),
].join('\n');
const api = new Function('jsQR', 'requestAnimationFrame', 'cancelAnimationFrame', 'navigator', 'document',
  'SFX', 'AmbarTorch', 'Telegram', 'ownerApi', 'setTimeout', 'clearTimeout', 'Date', 'AbortController',
  '_setRail', 'scanLive', '_stkHead', 'qrTorchShow', '_meName', '_audU', 'audUnits', 'scanDeny', '_toast', 'fmt', 'fmtQty',
  'audPage', 'qrGlare', 'audRefresh', 'askChoice', 'scanInfo', '_siRow', 'ЛИСТ',
  page + `
  let STK = {view: 'sheet', district: 'alguses',
             sheet: {district: 'alguses', district_code: 'B4', district_name: 'Алгусес', day: '2026-12-21',
                     rows: [{id: 'p1', name: 'Absolut 1 ltr', expected: 6}, {id: 'p10', name: 'Red Label 1 ltr', expected: 5}],
                     sessions: []}};
  // Лист под сканером. Настоящий audOpen ходит за ним на сервер; здесь — счёт
  // открытий и подход этого захода, чтобы выходу было что сказать.
  async function audOpen(district, тихо){ ЛИСТ.открыт++; await null;
    if(ЛИСТ.держать) await new Promise(res => ЛИСТ.ждут.push(res));      // лист едет, пока не отпустят
    STK.sheet.sessions = ЛИСТ.подходы(STK.ses); }
  return {SCAN, SCANQ, audScanOpen, audScanClose, audDrop, audRowInfo,
          aud: () => AUD, вид: () => STK.view, q: () => audQ()};`)(
  jsQR, () => 0, () => {}, {}, document,
  {wake(){}, ok: () => ЗВУК.push('ok'), err: () => ЗВУК.push('err'), warn: () => ЗВУК.push('warn')},
  {screen(){}, has(){ return false; }, dimmable(){ return false; }},
  {WebApp: {HapticFeedback: {notificationOccurred: k => ВИБРО.push(k), impactOccurred: k => ВИБРО.push(k),
                             selectionChanged: () => ВИБРО.push('sel')}}},
  ownerApi, setT, clearT, fakeDate, AbortController,
  () => {}, () => {}, () => {}, () => {}, () => 'Тест-старший', () => 1, () => ({expected: 11, coded: 11}), () => {},
  m => СКАЗАНО.push(m), n => String(n), n => String(n),
  () => {}, () => 'Блик', () => { ЛИСТ.обновлён++; },
  (...a) => new Promise(res => { ВОПРОС = {текст: a, res}; }),
  (имя, слово, цвет) => { КАРТОЧКА = [слово, цвет]; }, () => '', ЛИСТ);
const {SCAN} = api;
// Камеру не открываем: start принимает то, что сканер ревизии ему даёт, дальше
// работает настоящий _loop.
SCAN.start = async function(v, onCode, onIdle, onRepeat, onHold){
  Object.assign(this, {video: {readyState: 4, HAVE_ENOUGH_DATA: 4, isConnected: true, videoWidth: 1080, videoHeight: 1920,
      clientWidth: 430, clientHeight: 932, parentElement: {classList: {contains: () => false}}},
    onCode, onIdle, onRepeat, onHold, onLost: null, stream: {getTracks: () => []},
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
const рамка = () => { const c = DOM.audCam; if(!c) return null;
  return [c.kids.qrFrame.className.replace('scan-frame', '').trim(), c.kids.qrBadge.textContent]; };
// Лента: вид плашки, что на ней написано, есть ли крестик.
const лента = () => !DOM.audFeed ? null
  : [...DOM.audFeed.innerHTML.matchAll(/<div class="scan-row (\w+)"[\s\S]*?<span class="scan-code">([^<]*)<\/span>[\s\S]*?<\/span>\s*<span class="scan-state"[^>]*>[^<]*<\/span>(<button class="scan-del")?/g)]
      .map(m => [m[1], plain(m[2]), m[3] ? '✕' : '']);
const плашка = () => { const c = DOM.audChip; if(!c) return null;
  return c.classList.contains('off') ? 'нет' : DOM.audChipN.textContent + ' ' + DOM.audChipC.textContent; };
const строка = code => api.aud().rows.findIndex(r => r.code === code);
const карточка = code => { КАРТОЧКА = null; api.audRowInfo(строка(code)); return КАРТОЧКА; };
const посылки = code => ПОШЛО.filter(p => p.code === code);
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
  РЕЖИМ = 'ok'; КРЕСТИК = 'ok'; ДЕРЖАТЬ_СОСТОЯНИЕ = '';
  ЛИСТ.держать = false; ЛИСТ.ждут.splice(0).forEach(f => f());
  СОСТОЯНИЯ.splice(0).forEach(f => f());
  if(ВОПРОС){ ВОПРОС.res('no'); ВОПРОС = null; }
  await ответ();
  if(api.вид() === 'scan') await дождаться(api.audScanClose(true), 20000, true);
  for(let i = 0; i < 150 && (api.q().busy || api.q().items.length); i++){ await tick(200); await ответ(); }
  await tick(1000);
  SCANS.clear(); РЯД = 0; ПОШЛО.length = 0; ОБОРВАНО.length = 0;
  await api.audScanOpen(); await flush();
  СКАЗАНО.length = 0; ВИБРО.length = 0; ЗВУК.length = 0;
}
async function пункт(имя, f){
  try{ await чисто(); await f(); }catch(e){ O['сбой_' + имя] = String(e && e.stack || e).slice(0, 400); } }

(async () => {
  page0();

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

  await пункт('В', async () => {                                           // карточка, лента, плашка слева
    await скан('A1');
    await прочь(); await скан('Z1');
    O.Г_не_из_реестра = [рамка(), лента()[0], плашка()];
    await прочь(); await скан('W1'); O.В_списана = рамка();
    await прочь(); await скан('S1');
    await прочь(); await скан('F1');
    O.Г_следующая = плашка();
    O.В = {своя: карточка('A1'), не_из_реестра: карточка('Z1'), списана: карточка('W1'), с_заказом: карточка('S1'),
           чужая: карточка('F1')};
    SCANS.set('A9', {rid: '', pid: 'p1', verdict: 'ok'});                  // её посчитал второй телефон
    await прочь(); await скан('A9');
    O.В_уже = [рамка(), лента()[0], карточка('A9')];
  });

  await пункт('Д', async () => {                                           // крестик
    for(const c of ['A1', 'Z1', 'R1', 'A2']){ await прочь(); await скан(c); }
    O.Д_до = [плашка(), лента().map(x => x[1] + x[2])];
    ВИБРО.length = 0;
    await дождаться(api.audDrop(строка('A2')), 3000); await flush();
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
    O.Ж_вопрос = ВОПРОС ? ВОПРОС.текст.slice(0, 4) : null;
    let n = ПОШЛО.length; ВИБРО.length = 0; ЗВУК.length = 0;
    await прочь(); await frames('A4', 6);                                  // новая бутылка под камерой, вопрос открыт
    O.Ж_новая = [ПОШЛО.length - n, ВИБРО.slice(), ЗВУК.slice(), строка('A4')];
    await прочь(); await frames('R4', 3); await frames('A4', 3);
    O.Ж_ещё = [ПОШЛО.length - n, ВИБРО.slice(), ЗВУК.slice()];
    n = ПОШЛО.length; ВИБРО.length = 0; СКАЗАНО.length = 0;
    const было = ЛИСТ.открыт;
    if(ВОПРОС){ ВОПРОС.res('ok'); ВОПРОС = null; } await flush();          // «Убрать и выйти»
    await frames('A4', 2);                                                 // слой уезжает, камера читает: новая бутылка…
    await frames('A1', 2);                                                 // …и давно посчитанная
    await tick(1000);
    O.З = [ПОШЛО.length - n, SCANS.has('A4'), api.вид(), !DOM.audCam, !!SCAN.stream, СКАЗАНО.slice(), ВИБРО.slice(),
           [...SCANS.keys()].filter(c => c[0] === 'F').length, ЛИСТ.открыт - было];
  });

  await пункт('И', async () => {                                           // обычный выход
    for(const c of ['Z1', 'W1', 'A1']){ await прочь(); await скан(c); }
    await дождаться(api.audScanClose(), 3000); await tick(1000);
    O.И_сказано = СКАЗАНО.slice();
    await api.audScanOpen(); await flush();
    O.И_лента_нового_захода = лента();
    СКАЗАНО.length = 0; const было = ЛИСТ.открыт, обновлён = ЛИСТ.обновлён; РЕЖИМ = 'завис';
    await frame('A5'); await ответ();                                      // скан в пути
    const выход = api.audScanClose(), ещё = api.audScanClose();            // и второе нажатие, пока слой уезжает
    await tick(1500);
    O.И_ждёт = [ЛИСТ.открыт - было, СКАЗАНО.slice()];
    РЕЖИМ = 'ok'; await ответ(); await дождаться(Promise.all([выход, ещё]), 3000);
    O.И = [ЛИСТ.открыт - было, СКАЗАНО.slice(), SCANS.has('A5'), ЛИСТ.обновлён - обновлён];
  });

  await пункт('И2', async () => {                                          // скан дошёл, пока лист ехал
    РЕЖИМ = 'завис';
    await frame('A5'); await ответ();
    const было = ЛИСТ.открыт; ЛИСТ.держать = true;
    const выход = api.audScanClose();
    await tick(9400);                                                      // очередь не дождались, лист запрошен; срок вышел, повтор ушёл
    O.И2_едет = [ЛИСТ.открыт - было, ЛИСТ.ждут.length, SCANS.has('A5')];
    РЕЖИМ = 'ok'; await ответ();                                           // скан дошёл, лист ещё едет
    ЛИСТ.держать = false; ЛИСТ.ждут.splice(0).forEach(f => f());
    await дождаться(выход, 3000);
    O.И2 = [ЛИСТ.открыт - было, SCANS.has('A5'), СКАЗАНО.slice()];
  });

  await пункт('К', async () => {                                           // ревизию завершили с другого телефона
    await скан('A6');
    РЕЖИМ = 'отказ:finished'; const n = ПОШЛО.length; ВИБРО.length = 0; СКАЗАНО.length = 0;
    await прочь(); await frame('A7');
    O.К_сразу = рамка();
    for(let i = 0; i < 100; i++){ await ответ(); await tick(100); }        // 10 с: повторов быть не должно
    O.К = [ПОШЛО.length - n, api.вид(), !DOM.audCam, !!SCAN.stream, СКАЗАНО.slice(), ВИБРО.slice(-1), SCANS.has('A7')];
  });
  await пункт('К2', async () => {                                          // …отменили
    await скан('A8');
    РЕЖИМ = 'отказ:not_started'; СКАЗАНО.length = 0;
    await прочь(); await frame('R5'); await ответ(); await tick(1000);
    O.К_отменили = [api.вид(), СКАЗАНО.slice()];
  });
  await пункт('К3', async () => {                                          // …и нажали крестик
    await скан('R6');
    КРЕСТИК = 'finished'; СКАЗАНО.length = 0; ВИБРО.length = 0;
    await дождаться(api.audDrop(строка('R6')), 3000); await tick(1000);
    O.К_крестик = [api.вид(), СКАЗАНО.slice(), ВИБРО.slice(-1), SCANS.has('R6')];
  });

  await пункт('Л', async () => {                                           // скан не сохранился уже после выхода
    РЕЖИМ = 'нет_сети';
    await frame('R7');
    const выход = api.audScanClose();
    for(let i = 0; i < 90; i++){ await tick(100); await ответ(); }         // шесть попыток за 6,6 с
    await дождаться(выход, 3000);
    O.Л = [СКАЗАНО.slice(), ВИБРО.slice(-1), SCANS.has('R7'), посылки('R7').length];
  });
  await пункт('Л2', async () => {                                          // …а этот дошёл, когда лист уже перечитали
    const было = ЛИСТ.обновлён;
    РЕЖИМ = 'завис';
    await frame('R8'); await ответ();
    const выход = api.audScanClose();
    await tick(7700); await дождаться(выход, 1000);                        // очередь не дождались
    O.Л_поздно_до = [СКАЗАНО.slice(), ЛИСТ.обновлён - было, SCANS.has('R8')];
    await tick(1700); РЕЖИМ = 'ok'; await ответ(); await tick(200);        // срок вышел, повтор дошёл
    O.Л_поздно = [СКАЗАНО.slice(), ЛИСТ.обновлён - было, SCANS.has('R8')];
  });
  await пункт('Л3', async () => {                                          // …а эти два не сохранились: сказать раз, про оба
    const было = ЛИСТ.обновлён;
    РЕЖИМ = 'завис';
    await frame('R0'); await прочь(); await frame('A0');
    const выход = api.audScanClose();
    await tick(7700); await дождаться(выход, 1000);
    РЕЖИМ = 'нет_сети';
    for(let i = 0; i < 220; i++){ await tick(100); await ответ(); }
    O.Л_два = [СКАЗАНО.slice(), ЛИСТ.обновлён - было, ВИБРО.filter(x => x === 'error').length];
  });

  await пункт('Л4', async () => {                                          // …а на этот пришёл отказ: ревизию завершили
    РЕЖИМ = 'завис';
    await frame('R6'); await ответ();
    const выход = api.audScanClose();
    await tick(1000);
    РЕЖИМ = 'отказ:finished'; await ответ();
    await дождаться(выход, 3000);
    O.Л_отказ = [СКАЗАНО.slice(), ВИБРО.slice(-1), посылки('R6').length];
  });

  await пункт('Л5', async () => {                                          // вышли и сразу вернулись в сканер, а скан прошлого захода не сохранился
    РЕЖИМ = 'нет_сети';
    await frame('R7');
    const выход = api.audScanClose();
    await tick(600);                                                       // слой уехал
    await api.audScanOpen(); await flush();                                // вернулись
    const было = ЛИСТ.открыт;
    for(let i = 0; i < 90; i++){ await tick(100); await ответ(); }
    await дождаться(выход, 3000);
    O.Л_вернулись = [СКАЗАНО.slice(), ВИБРО.filter(x => x === 'error').length, api.вид(), ЛИСТ.открыт - было, лента()];
  });

  await пункт('М', async () => {                                           // состояние прохода приехало позже
    await скан('Z1');
    await дождаться(api.audScanClose(true), 3000); await tick(1000);
    ДЕРЖАТЬ_СОСТОЯНИЕ = 'ответ';
    await api.audScanOpen(); await flush();
    await скан('R9');
    O.М_до = лента().map(x => x[1]);
    ДЕРЖАТЬ_СОСТОЯНИЕ = ''; СОСТОЯНИЯ.splice(0).forEach(f => f()); await flush(); await flush();
    O.М = лента().map(x => x[0] + ' ' + x[1] + x[2]);
    // ответ про состояние прошлого захода приезжает в следующий — его счёт не трогает
    await дождаться(api.audScanClose(true), 3000); await tick(1000);
    ДЕРЖАТЬ_СОСТОЯНИЕ = 'снимок';
    await api.audScanOpen(); await flush();                                // заход: состояние снято сейчас и в пути
    ДЕРЖАТЬ_СОСТОЯНИЕ = '';
    await скан('A1');
    await дождаться(api.audScanClose(true), 3000); await tick(1000);
    await api.audScanOpen(); await flush();                                // следующий заход
    const до = DOM.audTotN.textContent;
    СОСТОЯНИЯ.splice(0).forEach(f => f()); await flush(); await flush();   // старое состояние доехало
    O.М_чужой = [до, DOM.audTotN.textContent];
  });

  await пункт('Н', async () => {                                           // общая очередь остальных сканеров
    api.SCANQ.push({path: '/api/owner/qr/add', body: {code: 'X'}}); await flush();
    O.Н = [api.SCANQ.ms, api.SCANQ.stop, ПРОЧЕЕ.slice()];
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

    print("В. Карточка плашки")
    eq("слово и цвет — по вердикту", g("В"),
       {"своя": ["посчитана", "ok"], "не_из_реестра": ["нет в реестре", "bad"], "списана": ["была списана", "warn"],
        "с_заказом": ["ушла с заказом", "warn"], "чужая": ["числился за B5", "warn"]})
    eq("списанная на рамке — жёлтым, своими словами", g("В_списана"), ["dup", "была списана"])
    eq("посчитана другим телефоном: «уже посчитана» на рамке, в ленте без крестика и в карточке",
       g("В_уже"), [ЖЁЛТ, ["dup", ABS, ""], ["уже посчитана", "warn"]])

    print("Г. Лента и плашка слева")
    eq("не из реестра: в ленте «Нет в реестре», плашки слева нет",
       g("Г_не_из_реестра"), [["err", "нет в реестре"], ["new", "Нет в реестре", "✕"], "нет"])
    eq("следующая бутылка — плашка слева снова на месте", g("Г_следующая"), RED + " 1/5")

    print("Д. Крестик")
    eq("до крестика: на плашке слева 2 из 6, в ленте четыре плашки",
       g("Д_до"), [ABS + " 2/6", [ABS + "✕", RED + "✕", "Нет в реестре✕", ABS + "✕"]])
    eq("после: на плашке 1 из 6; остальные три плашки на месте, с крестиками; бутылка с вопросом вторым разом "
       "не добавлена; на сервере снятой нет",
       g("Д"), [ABS + " 1/6", ["new " + RED + "✕", "new Нет в реестре✕", "new " + ABS + "✕"], False, ["light"]])
    eq("снятую бутылку камера берёт снова", g("Д_снова"), [ЗЕЛ, ABS + " 2/6"])

    print("Е. Слово на рамке")
    eq("бутылку держат 7 с — слово стоит", g("Е_держат"), ЗЕЛ)
    eq("кадры перестали идти: 5,8 с — ещё стоит", g("Е_кадров_нет"), ЗЕЛ)
    eq("…через 6 с — погасло", g("Е_погасло"), ["", ""])

    print("Ж. Открыт вопрос «не та полка»")
    eq("до пятой чужой подряд вопроса нет", g("Ж_до_пятой"), False)
    eq("на пятой — вопрос", g("Ж_вопрос"),
       ["Это полка B5 Тиком", "Ревизия B4 Алгусес · подряд 5 с B5", "Убрать и выйти", "Продолжить"])
    eq("новая бутылка под камерой шесть кадров: запроса нет, плашки нет, «внимание» один раз",
       g("Ж_новая"), [0, ["warning"], ["warn"], -1])
    eq("другая бутылка и снова первая — по разу на каждую смену", g("Ж_ещё"),
       [0, ["warning", "warning", "warning"], ["warn", "warn", "warn"]])

    print("З. «Убрать и выйти», бутылка в окне")
    eq("после нажатия не записано ничего, на давно посчитанную сканер не отозвался; сканер закрыт; сказано одно "
       "«Убрано…»; чужие сняты; лист перечитан раз",
       g("З"), [0, False, "sheet", True, False, ["Убрано 5 сканов с B5"], ["warning"], 0, 1])

    print("И. Обычный выход")
    eq("выход говорит, что дал подход", g("И_сказано"), ["Подход 1 · 3 бутылки"])
    eq("новый заход: в ленте бутылки с вопросом прошлых заходов, без крестика",
       g("И_лента_нового_захода"), [["old", "Нет в реестре", ""], ["old", ABS, ""]])
    eq("скан в пути: лист ещё не перечитан, ничего не сказано", g("И_ждёт"), [0, []])
    eq("дошёл — лист перечитан один раз (второе нажатие не в счёт), сказано один раз",
       g("И"), [1, ["Подход 1 · 3 бутылки"], True, 0])

    eq("скан в пути, лист уже запрошен и едет", g("И2_едет"), [1, 1, False])
    eq("скан дошёл, пока лист ехал, — лист перечитан ещё раз, сказано один раз", g("И2"), [2, True, ["Подход 1 · 3 бутылки"]])

    print("К. Ревизию завершили или отменили с другого телефона")
    eq("скан уходит как обычно — зелёным", g("К_сразу"), ЗЕЛ)
    eq("отказ: один запрос без повторов, сканер закрыт, «Ревизию уже завершили», вибрация ошибки, на сервере бутылки нет",
       g("К"), [1, "sheet", True, False, ["Ревизию уже завершили"], ["error"], False])
    eq("отменили — «Ревизию отменили»", g("К_отменили"), ["sheet", ["Ревизию отменили"]])
    eq("крестик в завершённой — то же, скан на сервере остался", g("К_крестик"),
       ["sheet", ["Ревизию уже завершили"], ["error"], True])

    print("Л. Скан не сохранился уже после выхода")
    eq("сказано одно «Не сохранилось · 1 скан», вибрация ошибки", g("Л"), [["Не сохранилось · 1 скан"], ["error"], False, 6])
    eq("очередь не дождались: лист перечитан, «Подход 1 · 3 бутылки»", g("Л_поздно_до"), [["Подход 1 · 3 бутылки"], 0, False])
    eq("скан дошёл позже — лист перечитан ещё раз, нового не сказано", g("Л_поздно"), [["Подход 1 · 3 бутылки"], 1, True])
    eq("два скана не сохранились после перечитанного листа — сказано один раз про оба, лист перечитан раз",
       g("Л_два"), [["Подход 1 · 3 бутылки", "Не сохранилось · 2 скана"], 1, 1])

    eq("после выхода пришёл отказ — сказано его слово, не «Не сохранилось»; запрос один",
       g("Л_отказ"), [["Ревизию уже завершили"], ["error"], 1])

    eq("вышли и сразу вернулись в сканер: про несохранённый скан сказано один раз, лист поверх сканера не открыт, лента нового захода пуста",
       g("Л_вернулись"), [["Не сохранилось · 1 скан"], 1, "scan", 0, []])

    print("М. Состояние прохода приехало позже первых сканов")
    eq("до ответа — в ленте бутылка этого захода", g("М_до"), [RED])
    eq("после — она на месте, бутылка с вопросом добавлена ниже", g("М"), ["new " + RED + "✕", "old Нет в реестре"])
    eq("состояние прошлого захода доехало в следующий — его счёт не тронут", g("М_чужой"), ["2", "2"])

    print("Н. Остальные сканеры")
    eq("у общей очереди срока ответа и «не повторять» нет; запрос без signal",
       g("Н"), [0, None, [{"path": "/api/owner/qr/add", "signal": False}]])

    print("О. Вёрстка")
    src = open(PAGE, encoding="utf-8").read()
    m = re.search(r"body:has\(#stkOv\.show:not\(\.scan-live\) #stkFoot \.qb-ghost\) \.toast\{bottom:calc\((\d+)px \+ var\(--safe-bottom\)\)\}", src)
    eq("сообщение над подвалом идущей ревизии (подвал в две кнопки ≈ 145 px)", bool(m) and int(m.group(1)) >= 150, True)
    eq("идущая ревизия — единственный лист склада с серой кнопкой в подвале",
       re.findall(r'<button class="qb qb-ghost" onclick="(aud\w+)\(\)"', src), ["audCancel"])

    print()
    if FAIL:
        print("НЕ ПРОШЛИ:", len(FAIL))
        for f in FAIL:
            print("  ·", f)
        sys.exit(1)
    print("всё прошло")


if __name__ == "__main__":
    main()
