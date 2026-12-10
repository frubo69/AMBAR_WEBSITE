"""STAR → «Проверка бутылки»: пока камера стоит на коде, под рамкой видно
название этой бутылки (владелец, 10 дек 2026: «у функции свободной проверки
бутылки не очень удобно, что для того чтобы просмотреть, что это за бутылка,
надо заходить смотреть на qr именно нажимать / может быть мы сделаем так,
чтобы пока камера наведена на qr код, было видно внизу под сканером название
бутылки этой», следом: «снизу названия еще пиши b1/b2... и название тип силикон
или тиком и тд»).

Было: под рамкой всегда стояло «Наведите на код», в ленте внизу — только метка
(«cas_barr#000057»), название — в карточке по нажатию на плашку.

Проверяем исполнением настоящего кода страницы: из owner/index.html вынимаются
SCAN (его _loop решает, новый это код, тот же или к нему вернулись), chkCam,
chkScan, chkFlash и всё, что рисует название. Камеры и распознавания нет:
вместо jsQR — расписание «что в кадре», вместо сервера — ответы по коду,
вместо часов и таймеров — свои, чтобы секунды шли по команде.

  A. До первого скана под рамкой «Наведите на код».
  B. Навели на нашу бутылку: пока сервер не ответил — плашка пустая; ответил —
     под рамкой название, на рамке «наша».
  C. Камеру держат 3 секунды: слово на рамке погасло, название стоит.
  D. Код читается не в каждом кадре — название не мигает.
  E. Камеру отвели: название держится, пока не прошло SCAN.GAP_MS без кода,
     потом снова «Наведите на код».
  F. Навели снова на проверенную: «уже проверена» и её название.
  G. Не из реестра: «Не наша» красным; названия у неё нет.
  H. Ответ пришёл, когда камеру уже отвели: чужое название не всплывает; навели
     на ту же ещё раз — название сразу.
  I. С одной бутылки сразу на другую: пока про вторую нет ответа, название
     первой не стоит.
  J. Сервер говорит «уже есть в этой проверке» (камеру перезапускали): название
     всё равно видно.
  K. Запрос не дошёл: «не сохранилось», названия нет.
  L. Нет названия позиции — стоит метка.
  M. Новая проверка начинает с чистой памяти: бутылку прошлой проверки без
     ответа сервера не называет.
  N. «Готово» посреди показа: название не всплывает на следующем экране.
  O. Вёрстка: название стоит на месте подсказки под рамкой, не режется
     точками, гасится не прозрачностью.
  P. Под названием — район бутылки кодом и названием («B5 Тиком»), тот же, что
     в её карточке; у бутылки другого района — её район; у не нашей и у
     подсказки района нет; название с «&» и «<» не становится разметкой.

    python3 tools/test_chk_aim_name.py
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

// ── экран: рамка, слово на рамке, плашка под рамкой ────────────────────────
const plain = h => h.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&amp;/g, '&');
const el = (cls, txt) => { const e = {className: cls || '', html: txt || '', offsetWidth: 1,
  style: {}, querySelector: () => null};
  // textContent — как у настоящего узла: буквы без разметки; район лежит в <i>.
  Object.defineProperty(e, 'innerHTML', {get: () => e.html, set: v => { e.html = String(v); }});
  Object.defineProperty(e, 'textContent', {get: () => plain(e.html.replace(/<[^>]*>/g, '')),
    set: v => { e.html = String(v).replace(/&/g, '&amp;').replace(/</g, '&lt;'); }});
  e.classList = {
    add: (...k) => { const s = new Set(e.className.split(/\s+/).filter(Boolean)); k.forEach(x => s.add(x)); e.className = [...s].join(' '); },
    remove: (...k) => { const s = new Set(e.className.split(/\s+/).filter(Boolean)); k.forEach(x => s.delete(x)); e.className = [...s].join(' '); },
    contains: k => e.className.split(/\s+/).includes(k)};
  return e; };
let DOM = {};
const screen = () => { DOM = {chkHint: el('scan-tip', 'Наведите на код'), chkFrame: el('scan-frame'),
  chkBadge: el('scan-badge'), chkVideo: el(''), chkDeny: el('scan-deny'), chkTorch: el(''),
  chkFeed: el(''), chkN: el(''), chkBad: el(''), accMid: el(''), accFoot: el('')}; };
const document = {getElementById: id => DOM[id] || null};

// ── сервер: что он знает про код ───────────────────────────────────────────
const BOOK = {
  A: {verdict: 'ok', label: 'cas_barr#000057', product_name: 'Castel Barreyres 0.75', district: 'tecom'},
  B: {verdict: 'alien', label: '', product_name: '', district: ''},
  C: {verdict: 'ok', label: 'jack#000012', product_name: "Jack Daniel's 1.0", district: 'tecom'},
  D: {verdict: 'other_district', label: 'abs#000003', product_name: 'Absolut 0.7', district: 'jvc'},
  L: {verdict: 'ok', label: 'old#000009', product_name: '', district: 'tecom'},
  P: {verdict: 'ok', label: 'moe#000002', product_name: 'Moet & Chandon <Brut> 0.75', district: 'silicon'},
  K: {verdict: 'ok', label: 'cor#000001', product_name: 'Corona 0.33 bottle', district: 'tecom'},
};
const INCHECK = new Set(); const PENDING = []; let FAILNEXT = false; const CALLS = [];
const ownerApi = {ownerFetch(path, o){
  CALLS.push(path);
  if(path.endsWith('/check/start')) return Promise.resolve({ok: true, check_id: 'chk' + CALLS.length});
  if(path.endsWith('/check/end')) return Promise.resolve({ok: true, total: INCHECK.size, bad: 0, warn: 0});
  if(path.endsWith('/qr/checks')) return Promise.resolve({checks: []});
  const code = o.body.code;
  return new Promise((res, rej) => PENDING.push(() => {
    if(FAILNEXT){ FAILNEXT = false; return rej(new Error('сеть')); }
    const fresh = !INCHECK.has(code); INCHECK.add(code);
    res({ok: true, new: fresh, code, at: '', added_at: '', ...BOOK[code]}); }));
}};
async function answer(){ while(PENDING.length) PENDING.shift()(); await flush(); await flush(); }

// ── настоящий код страницы ─────────────────────────────────────────────────
let FRAME = null;                        // что сейчас в окне рамки
const jsQR = () => FRAME ? {data: FRAME} : null;
const page = [
  need(/const SCAN = \{[\s\S]*?\n\};/, 'SCAN'),
  need(/\nlet CHK = null;[^\n]*\nlet CHK_FEED = \[\];[^\n]*\n/, 'состояние проверки'),
  opt(/\nlet CHK_SEEN = [^\n]*\n/), opt(/\nlet CHK_AIM = [^\n]*\n/),
  need(/\nlet CHK_DRV = null;[^\n]*\n/, 'CHK_DRV'),
  need(/\nconst CHK_V = \{[\s\S]*?\n\};/, 'CHK_V'),
  need(/\nfunction _distName\(id\)\{[\s\S]*?\n\}\n/, '_distName'),
  need(/\nfunction bchDist\(id\)\{[\s\S]*?\n\}\n/, 'bchDist'),
  need(/\nfunction escS\(s\)\{[^\n]*\}\n/, 'escS'),
  need(/\nasync function chkStart\(driver\)\{[\s\S]*?\n\}\n/, 'chkStart'),
  need(/\nasync function chkCam\(\)\{[\s\S]*?\n\}\n/, 'chkCam'),
  opt(/\nlet _chkAimT = null;\n/), opt(/\nfunction chkAim\(code\)\{[\s\S]*?\n\}\n/),
  opt(/\nfunction chkRepeat\(code\)\{[^\n]*\}\n/), opt(/\nfunction chkAimPaint\(\)\{[\s\S]*?\n\}\n/),
  need(/\nasync function chkScan\(code\)\{[\s\S]*?\n\}\n/, 'chkScan'),
  need(/\nconst CHK_FLASH = \{[\s\S]*?\n\};/, 'CHK_FLASH'),
  need(/\nlet _chkT = null;\nfunction chkFlash\(kind\)\{[\s\S]*?\n\}\n/, 'chkFlash'),
  need(/\nasync function chkDone\(\)\{[\s\S]*?\n\}\n/, 'chkDone'),
].join('\n');
const api = new Function('jsQR', 'requestAnimationFrame', 'cancelAnimationFrame', 'navigator', 'document',
  'SFX', 'AmbarTorch', 'Telegram', 'ownerApi', 'setTimeout', 'clearTimeout', 'Date', 'alert',
  'chkScreen', 'chkFeed', 'chkHome', 'qrTorchShow', '_meName', '_setText', 'TGCAM', 'pluralize', 'accRender',
  page + `
  let ACC_BACK = null, ACC_CHK = null;
  CHK_DRV = {districts: [{id: 'jvc', code: 'B1', name: 'JVC'}, {id: 'silicon', code: 'B3', name: 'Силикон'},
                         {id: 'tecom', code: 'B5', name: 'Тиком'}]};
  return {SCAN, chkStart, chkDone, chkScan,
          aim: () => (typeof CHK_AIM === 'undefined' ? undefined : CHK_AIM),
          feed: () => CHK_FEED.length};`)(
  jsQR, () => 0, () => {}, {}, document, {wake(){}}, {screen(){}, has(){ return false; }},
  {WebApp: {HapticFeedback: {notificationOccurred(){}, impactOccurred(){}}}}, ownerApi, setT, clearT, fakeDate,
  () => {}, screen, () => {}, () => {}, () => {}, () => 'Тест', () => {}, {st: ''}, () => '', () => {});
const {SCAN} = api;
// Камеру не открываем: start только принимает то, что экран проверки ему даёт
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
const see = () => { const h = DOM.chkHint.innerHTML, m = h.match(/<i>([\s\S]*?)<\/i>/);
  return {под_рамкой: plain(h.replace(/<i>[\s\S]*?<\/i>/, '').replace(/<[^>]*>/g, '')), вид: DOM.chkHint.className,
          на_рамке: DOM.chkBadge.textContent, район: m ? plain(m[1]) : ''}; };
const out = {};

(async () => {
  await api.chkStart('');
  out.A = see();

  await frame('A'); out.B_ждём = see();
  await answer(); out.B = see();

  await frames('A', 30); out.C = see();                  // 3 секунды на той же бутылке

  const d = [];                                          // читается через кадр: 1 из 3
  for(let i = 0; i < 12; i++){ await frame(i % 3 ? null : 'A'); d.push(see().под_рамкой); }
  out.D = [...new Set(d)];

  await frames('A', 2);
  await frames(null, 8); out.E_ещё = see();              // 0,8 с без кода
  await frames(null, 3); out.E_ушла = see();             // 1,1 с без кода

  await frame('A'); out.F = see();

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
  SCAN.seen = new Set(); SCAN.seenAt = new Map(); SCAN.lastCode = null; SCAN.missed = true;   // камеру перезапустили
  await frame('C'); await answer(); out.J = see();

  await frames(null, 15);
  const было = api.feed(); FAILNEXT = true;
  await frame('K'); await answer(); out.K = see();        // бутылку видят впервые, запрос не дошёл
  out.K_лента_та_же = api.feed() === было;
  await frames(null, 15); out.K_ушла = see();

  await frames(null, 15);
  await frame('L'); await answer(); out.L = see();

  await frames(null, 15);
  await frame('P'); await answer(); out.P = see(); out.P_сырьё = DOM.chkHint.innerHTML;

  await frames(null, 15);
  await api.chkStart('Тест-водитель 1');                 // новая проверка, у машины
  out.M_пусто = see();
  FAILNEXT = true;
  await frame('A'); await answer(); out.M = see();        // сервер молчит — помнить нечего
  await frames(null, 15);
  SCAN.seen.delete('A'); SCAN.seenAt.delete('A');
  await frame('A'); await answer(); out.M_у_машины = see();

  await frame('A');
  await api.chkDone();
  DOM.chkHint = el('scan-tip', 'Наведите на код');       // следующий экран со своей подсказкой
  await tick(3000); out.N = see();
  out.N_камера = api.aim();

  console.log(JSON.stringify(out));
})().catch(e => { console.log(JSON.stringify({error: String(e && e.stack || e)})); });
"""


def сцена():
    with tempfile.TemporaryDirectory() as t:
        js = os.path.join(t, "run.js")
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        r = subprocess.run(["node", js, PAGE], capture_output=True, text=True, timeout=120)
    if r.returncode or not r.stdout.strip():
        eq("узел выполнил экран проверки", (r.returncode, r.stderr.strip()[-600:]), (0, ""))
        return {}
    v = json.loads(r.stdout.strip().splitlines()[-1])
    if "error" in v:
        eq("экран проверки исполнился", v["error"][:600], "")
        return {}
    return v


def вёрстка():
    src = open(PAGE, encoding="utf-8").read()
    # Плашка под рамкой — та же, что подсказка: место одно.
    m = re.search(r'<div class="scan-tip" id="chkHint">([^<]*)</div>', src)
    eq("O. под рамкой одна плашка, до скана в ней подсказка", m.group(1) if m else None, "Наведите на код")
    tip = re.search(r"\n\.scan-tip\{([^}]*)\}", src)
    eq("O. плашка стоит под рамкой: её верх считается от рамки",
       bool(tip and "top:calc(46% + min(64vw,264px) / 2" in tip.group(1)), True)
    css = re.search(r"\n\.scan-tip\.chk-name\{([^}]*)\}", src)
    eq("O. у названия есть свой вид", bool(css), True)
    правило = css.group(1) if css else ""
    eq("O. название переносится, а не режется точками", "white-space:normal" in правило, True)
    eq("O. название не гасится прозрачностью", "opacity" in правило, False)
    размер = re.search(r"font-size:(\d+)px", правило)
    eq("O. название крупнее подсказки (12 px)", bool(размер and int(размер.group(1)) >= 15), True)
    eq("O. не из реестра — красным", bool(re.search(r"\n\.scan-tip\.chk-name\.alien\{[^}]*color:#FF8A8A", src)), True)
    район = re.search(r"\n\.scan-tip\.chk-name i\{([^}]*)\}", src)
    eq("P. у района под названием есть свой вид", bool(район), True)
    правило_района = район.group(1) if район else ""
    eq("P. район стоит своей строкой под названием", "display:block" in правило_района, True)
    размер_района = re.search(r"font-size:(\d+)px", правило_района)
    eq("P. район мельче названия, но не мельче подсказки",
       bool(размер and размер_района and 12 <= int(размер_района.group(1)) < int(размер.group(1))), True)
    eq("P. район не гасится прозрачностью слоя", "opacity" in правило_района, False)


def main():
    v = сцена()
    if v:
        подсказка = {"под_рамкой": "Наведите на код", "вид": "scan-tip", "район": ""}
        пусто = {"под_рамкой": "", "вид": "scan-tip", "район": ""}
        g = lambda k: {x: v.get(k, {}).get(x) for x in ("под_рамкой", "вид", "район")}
        castel = {"под_рамкой": "Castel Barreyres 0.75", "вид": "scan-tip chk-name", "район": "B5 Тиком"}
        eq("A. до первого скана — подсказка", g("A"), подсказка)
        eq("B. сервер ещё не ответил — плашка пустая", g("B_ждём"), пусто)
        eq("B. навели на нашу — название под рамкой и «наша» на рамке", v.get("B"), {**castel, "на_рамке": "наша"})
        eq("C. держат 3 секунды — слово погасло, название стоит", v.get("C"), {**castel, "на_рамке": ""})
        eq("D. код читается в одном кадре из трёх — название не мигает", v.get("D"), ["Castel Barreyres 0.75"])
        eq("E. камеру отвели на 0,8 с — название ещё стоит", g("E_ещё"), castel)
        eq("E. кода нет дольше 0,9 с — снова подсказка", g("E_ушла"), подсказка)
        eq("F. навели снова на проверенную — «уже проверена» и название", v.get("F"), {**castel, "на_рамке": "уже проверена"})
        eq("G. не из реестра — «Не наша» красным, района нет", v.get("G"),
           {"под_рамкой": "Не наша", "вид": "scan-tip chk-name alien", "на_рамке": "НЕ НАША", "район": ""})
        eq("H. ответ пришёл, когда камеру отвели, — название не всплывает", g("H_поздно"), подсказка)
        eq("H. навели на неё ещё раз — название сразу", v.get("H_снова"),
           {"под_рамкой": "Jack Daniel's 1.0", "вид": "scan-tip chk-name", "на_рамке": "уже проверена", "район": "B5 Тиком"})
        eq("I. с одной сразу на другую — пока нет ответа, названия первой нет", g("I_ждём"), пусто)
        eq("I. ответ пришёл — название второй, её район и слово о другом районе", v.get("I"),
           {"под_рамкой": "Absolut 0.7", "вид": "scan-tip chk-name", "на_рамке": "другой район", "район": "B1 JVC"})
        eq("J. сервер: уже есть в этой проверке — название видно", v.get("J"),
           {"под_рамкой": "Jack Daniel's 1.0", "вид": "scan-tip chk-name", "на_рамке": "уже проверена", "район": "B5 Тиком"})
        eq("K. запрос не дошёл — «не сохранилось», названия нет", v.get("K"), {**пусто, "на_рамке": "не сохранилось"})
        eq("K. в ленту такая бутылка не легла", v.get("K_лента_та_же"), True)
        eq("K. камеру отвели — снова подсказка", g("K_ушла"), подсказка)
        eq("L. нет названия позиции — метка", g("L"), {"под_рамкой": "old#000009", "вид": "scan-tip chk-name", "район": "B5 Тиком"})
        eq("P. под названием район бутылки, «&» и «<» остались буквами", g("P"),
           {"под_рамкой": "Moet & Chandon <Brut> 0.75", "вид": "scan-tip chk-name", "район": "B3 Силикон"})
        eq("P. в разметку название ушло экранированным, район — отдельной строкой", v.get("P_сырьё"),
           "Moet &amp; Chandon &lt;Brut&gt; 0.75<i>B3 Силикон</i>")
        eq("M. новая проверка открывается с подсказкой", g("M_пусто"), подсказка)
        eq("M. бутылку прошлой проверки без ответа сервера не называет", g("M"), пусто)
        eq("M. у машины водителя название и район видны так же", g("M_у_машины"), castel)
        eq("N. «Готово» посреди показа — название не всплывает на следующем экране", g("N"), подсказка)
        eq("N. после «Готово» камера ни на чём не стоит", v.get("N_камера"), None)
    вёрстка()
    if FAIL:
        print(f"\nПРОВАЛ: {len(FAIL)}"); sys.exit(1)
    print("\nвсё прошло")


if __name__ == "__main__":
    main()
