"""STAR → склад → ревизия, сканер: пока камера стоит на коде, под рамкой видно
название этой бутылки и район, на котором она числится, — как в «Проверке
бутылки» (владелец, 10 дек 2026: «сделай еще чтобы во время ревизии я так же
видел название и район»).

Было: под рамкой стояла только подсказка («Наведите на код», «Ищу код…»),
название последней бутылки — в плашке слева сверху, района не было нигде.

Проверяем исполнением настоящего кода страницы: из owner/index.html вынимаются
SCAN (его _loop решает, новый это код, тот же или к нему вернулись), очередь
отправки SCANQ, audScanOpen, audScanClose, audSave, audDone и всё, что рисует
плашку и слово на рамке. Камеры и распознавания нет: вместо jsQR — расписание
«что в кадре», вместо сервера — ответы по коду, вместо часов и таймеров —
свои, чтобы секунды шли по команде.

  A. До первого кадра под рамкой «Наведите на код»; кода нет — подсказки как
     раньше: пусто, через 3,5 с «Ищу код…», через 7 с «Не вижу код».
  B. Навели на бутылку района: пока сервер не ответил — плашка пустая, на рамке
     «посчитана»; ответил — под рамкой название и район.
  C. Камеру держат: название стоит, слово на рамке держится, пока код перед
     камерой (с 21 дек 2026: раньше оно гасло через 6 с, хотя бутылку держали).
  D. Код читается не в каждом кадре — название не мигает.
  E. Камеру отвели: название держится, пока не прошло SCAN.GAP_MS без кода,
     потом уходит.
  F. Навели снова на посчитанную: «уже посчитана» и её название с районом
     сразу; отвели — слово гаснет раньше названия.
  G. Не из реестра: «Нет в реестре» красным, района нет.
  H. Ответ пришёл, когда камеру уже отвели: название не всплывает; навели на ту
     же ещё раз — название сразу.
  I. С одной бутылки сразу на бутылку другого района: пока про вторую нет
     ответа, названия первой нет; ответ — её название и её район.
  J. Бутылка посчитана в прошлом подходе: название и район видны.
  K. Запрос не дошёл: «не сохранилось», названия нет.
  L. Нет названия позиции — стоит метка.
  M. Новый заход в сканер начинает с чистой памяти.
  N. «Вернуться к результату» посреди показа и ответ после выхода: подсказку
     другого сканера не трогают. Выход ждёт, пока сервер получит сканы подхода
     (с 21 дек 2026), — лист под сканером перечитывается после них.
  V. Подсказка стёрла название, а камера снова на той же бутылке — название
     рисуется заново, а не считается «уже стоящим».
  P. Название с «&» и «<» не становится разметкой; район — своей строкой.
  Q. Списанная — название и район; убранная из реестра — «Нет в реестре».
  S. Подсказка «Ищу код…» не ложится поверх названия.
  T. Остальные сканеры: общий qrIdle гасит слово на рамке и ведёт подсказку,
     как прежде.
  O. Вёрстка: плашка одна, вид названия общий с «Проверкой бутылки».

    python3 tools/test_aud_aim_name.py
"""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "owner", "index.html")
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)


УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const need = (re, what) => { const m = src.match(re);
  if(!m){ console.log(JSON.stringify({error: 'на странице нет: ' + what})); process.exit(0); }
  return m[0]; };
const opt = re => { const m = src.match(re); return m ? m[0] : ''; };

// ── часы и таймеры по команде ──────────────────────────────────────────────
let NOW = 1700000000000, TID = 0; const TIMERS = new Map();
const fakeDate = {now: () => NOW};
const setT = (fn, ms) => { TIMERS.set(++TID, {at: NOW + (ms || 0), fn}); return TID; };
const clearT = id => { TIMERS.delete(id); };
const flush = () => new Promise(r => setImmediate(r));
async function tick(ms){
  const end = NOW + ms;
  for(;;){
    let next = null;
    for(const [id, t] of TIMERS) if(t.at <= end && (!next || t.at < next.t.at)) next = {id, t};
    if(!next) break;
    NOW = Math.max(NOW, next.t.at); TIMERS.delete(next.id); next.t.fn(); await flush();
  }
  NOW = end;
}

// ── экран: слой камеры со своей разметкой ──────────────────────────────────
const plain = h => h.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&amp;/g, '&');
let DOM = {};
const el = (cls, txt) => { const e = {className: cls || '', html: txt || '', offsetWidth: 1, style: {}, kids: {}, id: ''};
  // innerHTML слоя: каждому узлу разметки с id — свой элемент (kids).
  Object.defineProperty(e, 'innerHTML', {get: () => e.html, set: v => { e.html = String(v); e.kids = {};
    const re = /<(\w+)((?:\s+[\w-]+(?:="[^"]*")?)*)\s*\/?>([^<]*)/g; let m;
    while((m = re.exec(e.html))){
      const id = (m[2].match(/\bid="([^"]*)"/) || [])[1]; if(!id) continue;
      e.kids[id] = el((m[2].match(/\bclass="([^"]*)"/) || [])[1] || '', m[3].trim()); } }});
  // textContent — как у настоящего узла: буквы без разметки; район лежит в <i>.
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
  // на странице плашку ищут внутри слоя камеры ревизии: «#audCam #qrHint»
  querySelector: sel => { const [a, b] = String(sel).split(/\s+/).map(s => s.replace(/^#/, ''));
    return (DOM[a] && DOM[a].kids && DOM[a].kids[b]) || null; }};

// ── сервер: что он знает про код ───────────────────────────────────────────
const B2 = {home: 'bbay', home_code: 'B2', home_name: 'Бизнес Бей'};
const BOOK = {
  A: {verdict: 'ok', label: 'tan#000002', name: 'Tanqueray 1 ltr', product_id: 'p59', ...B2},
  B: {verdict: 'alien', label: '', name: '', product_id: '', home: '', home_code: '', home_name: ''},
  C: {verdict: 'ok', label: 'abs#000004', name: 'Absolut 1 ltr', product_id: 'p1', ...B2},
  C2: {verdict: 'ok', label: 'abs#000005', name: 'Absolut 1 ltr', product_id: 'p1', ...B2},
  D: {verdict: 'other', label: 'abs#000011', name: 'Absolut 1 ltr', product_id: 'p1',
      home: 'tecom', home_code: 'B5', home_name: 'Тиком', foreign_run: 1, foreign_stop: 5},
  J: {verdict: 'ok', label: 'red#000001', name: 'Red Label 1 ltr', product_id: 'p10', ...B2},
  K: {verdict: 'ok', label: 'cor#000001', name: 'Corona 0.33 bottle', product_id: 'p43', ...B2},
  L: {verdict: 'ok', label: 'old#000009', name: '', product_id: 'p97', ...B2},
  P: {verdict: 'ok', label: 'moe#000002', name: 'Moet & Chandon <Brut> 0.75', product_id: 'p77', ...B2},
  W: {verdict: 'written', label: 'red#000003', name: 'Red Label 1 ltr', product_id: 'p10', ...B2},
  X: {verdict: 'alien', label: 'dru#000001', name: 'Drumshanbo 0.7', product_id: 'p63', ...B2},
};
const INAUDIT = new Set(['J']);          // J посчитана в прошлом подходе
const PENDING = []; let FAILALL = false; const POSTS = [];
const ownerApi = {ownerFetch(path, o){
  if(!o || o.method !== 'POST') return Promise.resolve({counts: {}, total: INAUDIT.size, odd: []});
  const code = o.body.code; POSTS.push(code);
  return new Promise((res, rej) => PENDING.push(() => {
    if(FAILALL) return rej(new Error('сеть'));
    const fresh = !INAUDIT.has(code); INAUDIT.add(code);
    res({ok: true, new: fresh, code, count: 1, unit: 1, total: INAUDIT.size, positions: 1,
         foreign_run: 0, foreign_stop: 5, ...BOOK[code]}); }));
}};
async function answer(){ while(PENDING.length) PENDING.shift()(); await flush(); await flush(); }

// ── настоящий код страницы ─────────────────────────────────────────────────
let FRAME = null;                        // что сейчас в окне рамки
const jsQR = () => FRAME ? {data: FRAME} : null;
const page = [
  need(/const SCAN = \{[\s\S]*?\n\};/, 'SCAN'),
  need(/\nconst SCANQ = \{[\s\S]*?\n\};/, 'SCANQ'),
  need(/\nlet AUD = \{[^\n]*\n/, 'AUD'), need(/\nlet AUDQ = null;[^\n]*\n/, 'AUDQ'),
  need(/\nfunction audQ\(\)\{[\s\S]*?\n\}\n/, 'audQ'),
  need(/\nconst AUD_V = \{[\s\S]*?\n\};/, 'AUD_V'),
  need(/\nconst AUD_NO = \{[^\n]*\n/, 'AUD_NO'), need(/\nfunction _audHap\(k\)\{[\s\S]*?\n\}\n/, '_audHap'),
  need(/\nfunction escS\(s\)\{[^\n]*\}\n/, 'escS'),
  need(/\nconst FLASH = \{[\s\S]*?\n\};/, 'FLASH'),
  need(/\nlet _flashT = null, _flashAt = 0, _holdAt = 0, _flashOn = false;\n/, 'состояние слова на рамке'),
  need(/\nfunction qrFlashClear\(\)\{[\s\S]*?\n\}\n/, 'qrFlashClear'),
  need(/\nfunction qrFlash\(kind, say\)\{[\s\S]*?\n\}\n/, 'qrFlash'),
  need(/\nfunction qrHold\(\)\{[^\n]*\}\n/, 'qrHold'),
  opt(/\nfunction qrFlashFade\(\)\{[\s\S]*?\n\}\n/),
  need(/\nfunction qrIdle\(sinceMs, frames, fps\)\{[\s\S]*?\n\}\n/, 'qrIdle'),
  need(/\nasync function audScanOpen\(\)\{[\s\S]*?\n\}\n/, 'audScanOpen'),
  need(/\nasync function audScanClose\(молча\)\{[\s\S]*?\n\}\n/, 'audScanClose'),
  need(/\nasync function audDrain\(мс\)\{[\s\S]*?\n\}\n/, 'audDrain'),
  need(/\nfunction audLate\(err, проход\)\{[\s\S]*?\n\}\n/, 'audLate'),
  need(/\nfunction audLostSay\(проход\)\{[\s\S]*?\n\}\n/, 'audLostSay'),
  opt(/\nlet _audAimT = null;\n/), opt(/\nfunction audAim\(code\)\{[\s\S]*?\n\}\n/),
  opt(/\nfunction audRepeat\(code\)\{[\s\S]*?\n\}\n/),
  opt(/\nfunction audIdle\(sinceMs, frames, fps\)\{[\s\S]*?\n\}\n/),
  opt(/\nfunction audAimPaint\(\)\{[\s\S]*?\n\}\n/),
  need(/\nasync function audLoadState\(\)\{[\s\S]*?\n\}\n/, 'audLoadState'),
  need(/\nfunction audSave\(code, rid\)\{[\s\S]*?\n\}\n/, 'audSave'),
  need(/\nfunction audDone\(err, r, job\)\{[\s\S]*?\n\}\n/, 'audDone'),
].join('\n');
const api = new Function('jsQR', 'requestAnimationFrame', 'cancelAnimationFrame', 'navigator', 'document',
  'SFX', 'AmbarTorch', 'Telegram', 'ownerApi', 'setTimeout', 'clearTimeout', 'Date',
  '_setRail', 'scanLive', '_stkHead', 'qrTorchShow', '_meName', 'audPaint', 'audChipSet', 'audForeign', '_audU',
  'scanDeny', 'audOpen', '_toast', 'fmt', 'pluralize', 'audPage', 'qrGlare', 'audRefresh',
  page + `
  let STK = {view: 'sheet', district: 'bbay',
             sheet: {district: 'bbay', district_code: 'B2', district_name: 'Бизнес Бей', day: '2026-12-10', rows: [], sessions: []}};
  return {SCAN, audScanOpen, audScanClose, qrFlash, qrIdle,
          aim: () => (AUD.aim === undefined ? undefined : AUD.aim),
          rows: () => AUD.rows.map(r => r.state)};`)(
  jsQR, () => 0, () => {}, {}, document, {wake(){}, ok(){}, err(){}, warn(){}},
  {screen(){}, has(){ return false; }, dimmable(){ return false; }},
  {WebApp: {HapticFeedback: {notificationOccurred(){}, impactOccurred(){}, selectionChanged(){}}}},
  ownerApi, setT, clearT, fakeDate,
  () => {}, () => {}, () => {}, () => {}, () => 'Тест-старший', () => {}, () => {}, () => {}, () => 1,
  () => {}, async () => {}, () => {}, n => String(n), (n, a) => a, () => {}, () => 'Блик', () => {});
const {SCAN} = api;
// Камеру не открываем: start только принимает то, что сканер ревизии ему даёт
// (те же поля, что настоящий start), дальше работает настоящий _loop.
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
// Название — буквы плашки без строки района; район — то, что в <i> под названием.
const hint = () => (DOM.audCam && DOM.audCam.kids.qrHint) || null;
const see = () => { const e = hint(); if(!e) return null;
  const h = e.innerHTML, m = h.match(/<i>([\s\S]*?)<\/i>/);
  return {под_рамкой: plain(h.replace(/<i>[\s\S]*?<\/i>/, '').replace(/<[^>]*>/g, '')), вид: e.className,
          на_рамке: DOM.audCam.kids.qrBadge.textContent, район: m ? plain(m[1]) : ''}; };
const out = {};

(async () => {
  page0();
  await api.audScanOpen();
  out.A = see();
  await frames(null, 5); out.A_пусто = see();
  await frames(null, 32); out.A_ищу = see();             // 3,7 с без кода
  await frames(null, 36); out.A_не_вижу = see();         // 7,3 с без кода

  await frame('A'); out.B_ждём = see();
  await answer(); out.B = see();

  await frames('A', 30); out.C = see();                  // 3 секунды на той же бутылке
  await frames('A', 35); out.C_долго = see();            // 6,5 с на бутылке: слово всё ещё стоит

  const d = [];                                          // читается через кадр: 1 из 3
  for(let i = 0; i < 12; i++){ await frame(i % 3 ? null : 'A'); d.push(see().под_рамкой); }
  out.D = [...new Set(d)];

  await frames('A', 2);
  await frames(null, 8); out.E_ещё = see();              // 0,8 с без кода
  await frames(null, 3); out.E_ушла = see();             // 1,1 с без кода

  await frames(null, 15);
  await frame('A'); out.F = see();
  await frames(null, 8); out.F_отвели = see();           // слово погасло, название ещё стоит

  await frames(null, 15);
  await frame('B'); await answer(); out.G = see();

  await frames(null, 15);
  await frame('C'); await frames(null, 14);              // ответа нет, камеру отвели
  await answer(); out.H_поздно = see();
  await frames(null, 15);
  await frame('C'); out.H_снова = see();

  await frames(null, 15);
  await frame('A'); await frame('D'); out.I_ждём = see();   // с A сразу на D
  await answer(); out.I = see();

  await frames(null, 15);
  await frame('J'); await answer(); out.J = see();

  await frames(null, 15);
  FAILALL = true;
  for(let i = 0; i < 80; i++){ await frame('K'); await answer(); }   // шесть попыток, камера на бутылке
  FAILALL = false; out.K = see(); out.K_строка = api.rows()[0];

  await frames(null, 15);
  await frame('L'); await answer(); out.L = see();

  await frames(null, 15);
  await frame('P'); await answer(); out.P = see(); out.P_сырьё = hint().innerHTML;

  await frames(null, 15);
  await frame('W'); await answer(); out.Q_списана = see();
  await frames(null, 15);
  await frame('X'); await answer(); out.Q_убрана = see();

  await frames(null, 40); out.S_ищу = see();              // 4 с без кода
  await frame('A'); out.S_название = see();
  await frames(null, 8); out.S_держится = see();
  await frames(null, 3); out.S_ушло = see();

  out.запросов = POSTS.length; out.бутылок_впервые = new Set(POSTS).size;

  // новый заход в сканер
  await api.audScanClose(); await tick(600);
  out.M_слой_убран = !DOM.audCam;
  await api.audScanOpen();
  out.M_открыт = see();
  await frame('A'); out.M_ждём = see();
  await answer(); out.M = see();

  // выход посреди показа; ответ про новую бутылку приходит уже после выхода
  await frames(null, 15);
  await frame('C2');
  await frame('A');
  const выход = api.audScanClose();                      // ждёт, пока сервер получит C2
  await flush();
  out.N_камера = api.aim();
  // слой ещё уезжает (0,48 с), камера работает: кадр без кода, потом та же бутылка
  await frame(null); out.V_подсказка = see();
  await frame('A'); out.V = see();
  await tick(600);
  DOM.qrHint = el('scan-tip', 'Наведите на QR-код');       // подсказка другого сканера
  DOM.qrFrame = el('scan-frame'); DOM.qrBadge = el('scan-badge');
  await answer(); await tick(3000);
  await выход;
  out.N = {html: DOM.qrHint.innerHTML, вид: DOM.qrHint.className};

  // другой сканер на общем qrIdle
  api.qrFlash('ok'); out.T_слово = DOM.qrBadge.textContent;
  await tick(800); api.qrIdle(800, 8, 10);
  out.T_погасло = {на_рамке: DOM.qrBadge.textContent, под_рамкой: DOM.qrHint.textContent, вид: DOM.qrHint.className};
  api.qrIdle(4000, 40, 10); out.T_ищу = {под_рамкой: DOM.qrHint.textContent, вид: DOM.qrHint.className};
  api.qrIdle(8000, 80, 10); out.T_не_вижу = {под_рамкой: DOM.qrHint.textContent, вид: DOM.qrHint.className};

  console.log(JSON.stringify(out));
})().catch(e => { console.log(JSON.stringify({error: String(e && e.stack || e)})); });
"""


def сцена():
    with tempfile.TemporaryDirectory() as t:
        js = os.path.join(t, "run.js")
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        r = subprocess.run(["node", js, PAGE], capture_output=True, text=True, timeout=120)
    if r.returncode or not r.stdout.strip():
        eq("узел выполнил сканер ревизии", (r.returncode, r.stderr.strip()[-600:]), (0, ""))
        return {}
    v = json.loads(r.stdout.strip().splitlines()[-1])
    if "error" in v:
        eq("сканер ревизии исполнился", v["error"][:600], "")
        return {}
    return v


def вёрстка():
    src = open(PAGE, encoding="utf-8").read()
    m = re.search(r"\nasync function audScanOpen\(\)\{[\s\S]*?\n\}\n", src)
    слой = m.group(0) if m else ""
    eq("O. под рамкой сканера ревизии одна плашка, до скана в ней подсказка",
       re.findall(r'<div class="scan-tip" id="qrHint">([^<]*)</div>', слой), ["Наведите на код"])
    css = re.search(r"\n\.scan-tip\.chk-name\{([^}]*)\}", src)
    eq("O. вид названия — общий с «Проверкой бутылки»", bool(css), True)
    правило = css.group(1) if css else ""
    eq("O. название переносится, а не режется точками", "white-space:normal" in правило, True)
    eq("O. название не гасится прозрачностью", "opacity" in правило, False)
    eq("O. не из реестра — красным", bool(re.search(r"\n\.scan-tip\.chk-name\.alien\{[^}]*color:#FF8A8A", src)), True)
    район = re.search(r"\n\.scan-tip\.chk-name i\{([^}]*)\}", src)
    eq("O. район стоит своей строкой под названием", bool(район and "display:block" in район.group(1)), True)


def main():
    v = сцена()
    if v:
        g = lambda k: {x: (v.get(k) or {}).get(x) for x in ("под_рамкой", "вид", "район")}
        пусто = {"под_рамкой": "", "вид": "scan-tip", "район": ""}
        ищу = {"под_рамкой": "Ищу код…", "вид": "scan-tip", "район": ""}
        tanq = {"под_рамкой": "Tanqueray 1 ltr", "вид": "scan-tip chk-name", "район": "B2 Бизнес Бей"}
        absolut = {"под_рамкой": "Absolut 1 ltr", "вид": "scan-tip chk-name", "район": "B2 Бизнес Бей"}
        eq("A. до первого кадра — подсказка", g("A"), {"под_рамкой": "Наведите на код", "вид": "scan-tip", "район": ""})
        eq("A. камера работает, кода нет — пусто", g("A_пусто"), пусто)
        eq("A. кода нет 3,7 с — «Ищу код…»", g("A_ищу"), ищу)
        eq("A. кода нет 7,3 с — «Не вижу код»", g("A_не_вижу"), {"под_рамкой": "Не вижу код", "вид": "scan-tip warn", "район": ""})
        eq("B. сервер ещё не ответил — плашка пустая, на рамке «посчитана»", v.get("B_ждём"), {**пусто, "на_рамке": "посчитана"})
        eq("B. ответил — под рамкой название и район", v.get("B"), {**tanq, "на_рамке": "посчитана"})
        eq("C. держат 3 секунды — название и слово на рамке стоят", v.get("C"), {**tanq, "на_рамке": "посчитана"})
        eq("C. держат 6,5 секунды — слово и название стоят", v.get("C_долго"), {**tanq, "на_рамке": "посчитана"})
        eq("D. код читается в одном кадре из трёх — название не мигает", v.get("D"), ["Tanqueray 1 ltr"])
        eq("E. камеру отвели на 0,8 с — название ещё стоит", g("E_ещё"), tanq)
        eq("E. кода нет дольше 0,9 с — названия нет", g("E_ушла"), пусто)
        eq("F. навели снова на посчитанную — «уже посчитана» и название с районом", v.get("F"), {**tanq, "на_рамке": "уже посчитана"})
        eq("F. отвели на 0,8 с — слово погасло, название ещё стоит", v.get("F_отвели"), {**tanq, "на_рамке": ""})
        eq("G. не из реестра — «Нет в реестре» красным, района нет", v.get("G"),
           {"под_рамкой": "Нет в реестре", "вид": "scan-tip chk-name alien", "на_рамке": "нет в реестре", "район": ""})
        eq("H. ответ пришёл, когда камеру отвели, — название не всплывает", g("H_поздно"), пусто)
        eq("H. навели на неё ещё раз — название сразу", v.get("H_снова"), {**absolut, "на_рамке": "уже посчитана"})
        eq("I. с одной сразу на другую — пока нет ответа, названия первой нет", g("I_ждём"), пусто)
        eq("I. ответ пришёл — название второй и район, где она числится", v.get("I"),
           {"под_рамкой": "Absolut 1 ltr", "вид": "scan-tip chk-name", "на_рамке": "числился за B5", "район": "B5 Тиком"})
        eq("J. посчитана в прошлом подходе — название и район видны", v.get("J"),
           {"под_рамкой": "Red Label 1 ltr", "вид": "scan-tip chk-name", "на_рамке": "уже посчитана", "район": "B2 Бизнес Бей"})
        eq("K. запрос не дошёл — «не сохранилось», названия нет", v.get("K"), {**пусто, "на_рамке": "не сохранилось"})
        eq("K. в ленте такая бутылка помечена несохранённой", v.get("K_строка"), "fail")
        eq("L. нет названия позиции — метка", g("L"), {"под_рамкой": "old#000009", "вид": "scan-tip chk-name", "район": "B2 Бизнес Бей"})
        eq("P. «&» и «<» в названии остались буквами", g("P"),
           {"под_рамкой": "Moet & Chandon <Brut> 0.75", "вид": "scan-tip chk-name", "район": "B2 Бизнес Бей"})
        eq("P. в разметку название ушло экранированным, район — отдельной строкой", v.get("P_сырьё"),
           "Moet &amp; Chandon &lt;Brut&gt; 0.75<i>B2 Бизнес Бей</i>")
        eq("Q. списанная — название и район, на рамке «была списана»", v.get("Q_списана"),
           {"под_рамкой": "Red Label 1 ltr", "вид": "scan-tip chk-name", "на_рамке": "была списана", "район": "B2 Бизнес Бей"})
        eq("Q. убранная из реестра — «Нет в реестре», района нет", g("Q_убрана"),
           {"под_рамкой": "Нет в реестре", "вид": "scan-tip chk-name alien", "район": ""})
        eq("S. кода нет 4 с — «Ищу код…»", g("S_ищу"), ищу)
        eq("S. навели на бутылку — название вместо подсказки", g("S_название"), tanq)
        eq("S. отвели на 0,8 с — название стоит, подсказка поверх не легла", g("S_держится"), tanq)
        eq("S. название ушло — под рамкой пусто", g("S_ушло"), пусто)
        eq("запросов на сервер столько же, сколько бутылок навели впервые (без повторов «не дошло»)",
           v.get("запросов", 0) - 5, v.get("бутылок_впервые"))
        eq("M. слой прошлого захода убран", v.get("M_слой_убран"), True)
        eq("M. новый заход открывается с подсказкой", g("M_открыт"), {"под_рамкой": "Наведите на код", "вид": "scan-tip", "район": ""})
        eq("M. память чистая: до ответа сервера бутылку прошлого захода не называет", g("M_ждём"), пусто)
        eq("M. ответил — название и район, «уже посчитана»", v.get("M"), {**tanq, "на_рамке": "уже посчитана"})
        eq("N. после «Вернуться к результату» камера ни на чём не стоит", v.get("N_камера"), None)
        eq("V. слой уезжает, кадр без кода — названия нет", g("V_подсказка"), пусто)
        eq("V. камера снова на той же бутылке — название нарисовано заново", g("V"), tanq)
        eq("N. подсказку другого сканера выход и поздний ответ не трогают", v.get("N"),
           {"html": "Наведите на QR-код", "вид": "scan-tip"})
        eq("T. у другого сканера слово на рамке появляется", v.get("T_слово"), "записана")
        eq("T. …и гаснет общим qrIdle, подсказка пустая", v.get("T_погасло"), {"на_рамке": "", "под_рамкой": "", "вид": "scan-tip"})
        eq("T. «Ищу код…» у другого сканера", v.get("T_ищу"), {"под_рамкой": "Ищу код…", "вид": "scan-tip"})
        eq("T. «Не вижу код» у другого сканера", v.get("T_не_вижу"), {"под_рамкой": "Не вижу код", "вид": "scan-tip warn"})
    вёрстка()
    if FAIL:
        print(f"\nПРОВАЛ: {len(FAIL)}"); sys.exit(1)
    print("\nвсё прошло")


if __name__ == "__main__":
    main()
