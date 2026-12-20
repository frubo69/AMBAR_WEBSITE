"""Страница водителя → «Товар» → «Ревизия»: экран как у старшего (владелец, 20 дек
2026: «приведи интерфейсы поведения программы к тому состоянию, которое сейчас у
старшего… экран такой же большой, со сканом, те же самые реакции, тот же самый
прицел… у неё точно так же должна быть опция «Отменить ревизию»… точно так же они
смогут просматривать свои подходы»).

Исполняем настоящий код driver/index.html (всё про ревизию и очередь сканов) под
node: вместо сервера — ответы по команде, вместо часов и таймеров — свои.

  A. Кнопка на «Товаре»: пока сервер не ответил и когда ревизия выключена —
     неактивна; идёт — «Продолжить ревизию», завершена — «Итог ревизии». Запрос
     называет номер листа (v=2): без него сервер кнопку не включает.
  B. Лист: кнопки по состояниям; «Подходы» — три последних, все, раскрытый;
     денег нет, даже если сервер их прислал; чужое название не разметка.
  C. Сканер: слой во весь экран с прицелом; сканы одного захода — с одной
     меткой, следующего — с другой; у каждого запроса ключ этой ревизии.
  D. Реакции: посчитана, уже посчитана, числился за B3, нет в реестре; пятая
     подряд с чужого района — вопрос, «Убрать и выйти» снимает их.
  E. Скан не дошёл — «не сохранилось»; навели снова — отправлен заново, а не
     «уже посчитана».
  F. Ревизию завершили с другого телефона — сканер закрывается и говорит об этом.
  G. «Отменить ревизию» спрашивает: «Вернуться назад» — запроса нет; отменили —
     «не начата». Пустой заход не завершить; комментарий уходит старшему.
  H. Назад — на шаг: отчёт → лист → «Товар».

    python3 tools/test_driver_audit_page.py
"""
import json, os, re, subprocess, sys, tempfile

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
  if(!m){ console.log(JSON.stringify({нет: что})); process.exit(0); } return m[0]; };

// ── часы и таймеры по команде ──
let NOW = Date.UTC(2026, 11, 20, 14, 0), TID = 0; const TIMERS = new Map();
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
let DOM = {}, ВОПРОС = null;
function el(id){
  let html = '', s = new Set();
  const e = {id, style: {}, value: '', offsetWidth: 10, scrollTop: 0, kids: [], кнопки: [],
    get className(){ return [...s].join(' '); }, set className(v){ s = new Set(String(v).split(/\s+/).filter(Boolean)); },
    get innerHTML(){ return html; },
    set innerHTML(v){
      html = String(v);
      e.kids = [...html.matchAll(/\bid="([^"]+)"/g)].map(m => m[1]);
      e.кнопки = [...html.matchAll(/<button[^>]*>([\s\S]*?)<\/button>/g)].map(m => ({t: m[1], onclick: null}));
      e.поле = /<textarea/.test(html) ? {value: ''} : null;
    },
    get textContent(){ return html.replace(/<[^>]*>/g, ''); }, set textContent(v){ html = String(v); },
    classList: {add: (...c) => c.forEach(x => s.add(x)), remove: (...c) => c.forEach(x => s.delete(x)), contains: c => s.has(c),
      toggle: (c, on) => { (on === undefined ? !s.has(c) : on) ? s.add(c) : s.delete(c); }},
    setAttribute(){}, querySelectorAll: () => e.кнопки, querySelector: () => e.поле,
    append(...x){ x.forEach(e.appendChild); },
    appendChild(c){ if(c.id) DOM[c.id] = c; c.kids.forEach(k => { DOM[k] = el(k); });
      if(c.classList.contains('crw-ask')) ВОПРОС = c; },
    remove(){ if(ВОПРОС === e) ВОПРОС = null; if(DOM[e.id] === e) delete DOM[e.id]; e.kids.forEach(k => delete DOM[k]); }};
  return e;
}
['audScr', 'audT', 'audS', 'audMid', 'audBot', 'audInfo', 'audInfoScrim', 'audInfoBody', 'supScr', '_t'].forEach(id => { DOM[id] = el(id); });
const document = {getElementById: id => DOM[id] || null, createElement: () => el(''), querySelector: () => null,
  querySelectorAll: q => /crw-ask/.test(q) && ВОПРОС ? [ВОПРОС] : []};

// ── сервер: что отвечает ручка, решает пункт ──
const ПОШЛО = [], СКАЗАНО = [];
let отвечает = () => ({});
const drvApi = {drvFetch(path, o){
  o = o || {};
  const имя = path.replace('/api/driver/audit', ''); ПОШЛО.push({имя, м: o.method || 'GET', ...(o.params || {}), ...(o.body || {})});
  return Promise.resolve().then(() => отвечает(имя, o.body || o.params || {}, o.method || 'GET'));
}};
const SCAN = {seen: new Set(), seenAt: new Map(), GAP_MS: 900, torchOn: false, работает: false,
  async start(v, код, пусто, снова, держат){ Object.assign(this, {v, код, пусто, снова, держат, работает: true, seen: new Set(), seenAt: new Map()}); },
  stop(){ this.работает = false; }};
// Бутылка перед камерой: новую сканер отдаёт один раз, знакомую — как повтор.
const навести = c => { if(SCAN.seen.has(c)) SCAN.снова(c); else{ SCAN.seen.add(c); SCAN.код(c); } };

const a = src.indexOf('\nvar AUDS = null;'), b = src.indexOf('\nasync function supClaim(');
if(a < 0 || b < a){ console.log(JSON.stringify({нет: 'раздел ревизии'})); process.exit(0); }
const код = [
  need(/const ICO = \{[\s\S]*?\n\};/, 'ICO'), need(/const ICO_QR = [\s\S]*?;\n/, 'ICO_QR'),
  need(/const svg = [\s\S]*?;\n/, 'svg'), need(/const esc = [\s\S]*?\]\)\);\n/, 'esc'), need(/const fmt = [^\n]*\n/, 'fmt'),
  need(/const fmtQty = [\s\S]*?\};?\n/, 'fmtQty'), need(/const _d = [\s\S]*?\};\n/, '_d'), need(/const hhmm = [\s\S]*?;\n/, 'hhmm'),
  need(/const plural = [\s\S]*?\n\};/, 'plural'), need(/const PROF_MG = [\s\S]*?\];/, 'PROF_MG'), need(/const _setText = [^\n]*\n/, '_setText'),
  need(/\nconst SCANQ = \{[\s\S]*?\n\};/, 'SCANQ'), src.slice(a, b)].join('\n');
const S = new Function('document', 'drvApi', 'SCAN', 'toast', 'setTimeout', 'clearTimeout', 'Date', 'requestAnimationFrame', `
  let _fOn = false, _fAt = 0, _hAt = 0, _fT = null, TAB = 'supply';
  const tg = {HapticFeedback: {notificationOccurred(){}, impactOccurred(){}, selectionChanged(){}}}, SFX = {ok(){}, err(){}, warn(){}};
  const _hap = () => {}, camHold = () => { _hAt = Date.now(); }, camTorchShow = () => {}, camGlare = () => 'Блик', renderSupply = () => {};
  const blank = (i, t) => 'ПУСТО ' + t, loadFail = (f, t) => 'СБОЙ ' + t;
  ${код}
  return {audBriefLoad, audBtn, audOpen, audBack, audStart, audCancel, audFinish, audReopen, audRestart, audReport, audScanOpen, audScanClose,
          audSesToggle, audSesAll, brief: v => { AUD_BRIEF = v; }, вид: () => AUD_VIEW, лента: () => AUD.rows.map(r => r.state)};`)(
  document, drvApi, SCAN, t => СКАЗАНО.push(t), setT, id => TIMERS.delete(id), Часы, () => 0);

// ── лист ──
const ДЕНЬ = '2026-12-20.d01', ЗАЛ = [
  {id: 'p1', no: 1, name: 'Absolut <b>1 ltr', unit: 1, expected: 3, coded: 3, actual: 2, diff: 1, noqr: 0, other: 0, zero: 0, loss: 777, missing: [{code: 'x', label: 'abs#1'}]},
  {id: 'p2', no: 2, name: 'Bombay', unit: 1, expected: 2, coded: 2, actual: 3, diff: 0, noqr: 0, other: 1, other_from: 'B3', zero: 0, missing: []}];
const подход = n => ({id: 's' + n, no: n, from: '2026-12-20T1' + n + ':00:00Z', to: '2026-12-20T1' + n + ':12:00Z', by_name: 'Водитель А', n: n, odd: 0,
  items: [{id: 'p1', name: 'Absolut <b>1 ltr', qty: n}, {id: 'p2', name: 'Bombay', qty: 1, home_code: 'B3'}]});
const лист = (state, o) => ({ok: true, district_code: 'B4', district_name: 'Алгусес', day: ДЕНЬ, coded: 5, rows: state === 'idle' ? ЗАЛ.map(r => ({...r, actual: 0, other: 0})) : ЗАЛ,
  totals: {positions: 2, scan_qty: 5}, scan: {total: state === 'idle' ? 0 : 5, odd: 1}, sessions: state === 'idle' ? [] : [5, 4, 3, 2, 1].map(подход),
  audit: {state, date: '2026-12-20', started_at: '2026-12-20T10:00:00Z', started_by: 'Водитель А', finished_at: '2026-12-20T11:00:00Z', finished_by: 'Водитель А',
    closed_at: '2026-12-20T12:00:00Z', note: 'разбили <i>', alien: 1, alien_codes: [{code: 'ЧУЖОЙ', done: false}],
    short: [{id: 'p1', name: 'Absolut <b>1 ltr', qty: 1, unit: 1, loss: 777}],
    over: [{id: 'p2', name: 'Bombay', qty: 1, unit: 1, codes: [{verdict: 'other', home_code: 'B3', qty: 1, ses: 2}]}]}, ...(o || {})});
const O = {}, низ = () => [...DOM.audBot.innerHTML.matchAll(/<button class="([^"]*)" onclick="([^"]*)">([^<]*)</g)].map(m => [m[3], m[2], m[1]]);
const текст = () => DOM.audMid.innerHTML.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
const на_рамке = () => [(DOM.audF || {className: '—'}).className.replace('scan-frame', '').trim(), (DOM.audB || {}).textContent];
const ответить = async i => { const q = ВОПРОС; if(!q) return 'вопроса нет'; const t = q.textContent.replace(/\s+/g, ' ').trim(); q.кнопки[i].onclick(); await flush(); return t; };

(async () => {
  // A
  S.brief(null); O.молчит = S.audBtn();
  отвечает = () => ({state: 'idle', district_code: 'B4', district_name: 'Алгусес', scans: 0, off: true}); await S.audBriefLoad(true);
  O.выключена = S.audBtn(); O.запрос = ПОШЛО.pop();
  for(const st of ['none', 'idle', 'running', 'pending', 'closed']){ S.brief({state: st, district_code: 'B4', district_name: 'Алгусес', off: false}); O['кнопка_' + st] = S.audBtn(); }

  // B
  for(const st of ['idle', 'running', 'pending', 'closed']){
    отвечает = () => лист(st); await S.audOpen(); O['лист_' + st] = {шапка: [DOM.audT.textContent, DOM.audS.textContent], низ: низ(), текст: текст(), html: DOM.audMid.innerHTML}; }
  отвечает = () => лист('running'); await S.audOpen();
  const строк = () => (DOM.audMid.innerHTML.match(/<b>Подход \d<\/b>/g) || []).map(x => +x.match(/\d/)[0]);
  O.подходы = [строк()]; S.audSesAll(); O.подходы.push(строк()); S.audSesAll(); O.подходы.push(строк());
  S.audSesToggle('s4'); O.раскрыт = текст().match(/Подход 4.*?(?=3 Подход)/)[0]; S.audSesToggle('s4'); O.свёрнут = /числился за B3 1/.test(текст().split('Подход 4')[1].split('Подход 3')[0]);
  отвечает = () => { throw new Error('сеть'); }; await S.audOpen(); O.сбой = DOM.audMid.innerHTML;

  // C и D: ответы по коду
  const КНИГА = {a: {verdict: 'ok', product_id: 'p1', name: 'Absolut 1 ltr', home_code: 'B4', home_name: 'Алгусес'}, b: {verdict: 'ok', product_id: 'p1', name: 'Absolut 1 ltr'},
    z: {verdict: 'alien'}, o: {verdict: 'other', product_id: 'p2', name: 'Bombay', home: 'bbay', home_code: 'B3', home_name: 'Марина'}};
  let подряд = 0, нет_сети = false, закрыта = false; const был = new Set();
  отвечает = (имя, т, м) => {
    if(имя === '/scan' && м === 'GET') return {counts: {}, total: 0, odd: []};
    if(имя === '/scan'){
      if(нет_сети) throw new Error('сеть'); if(закрыта) return {ok: false, error: 'finished'};
      const v = КНИГА[т.code[0]]; подряд = v.verdict === 'other' ? подряд + 1 : 0; const ново = !был.has(т.code); был.add(т.code);
      return {ok: true, new: ново, code: т.code, count: 1, unit: 1, foreign_run: подряд, foreign_stop: 5, label: 'abs#1', ...v}; }
    if(имя === '/foreign-drop') return {ok: true, removed: 5};
    return лист('running'); };
  await S.audOpen(); ПОШЛО.length = 0; S.audScanOpen(); await tick(50);
  O.слой = [DOM.audCam.className, /<div class="scan-cam aim">\s*<video id="audVid"/.test(DOM.audCam.innerHTML), SCAN.работает, DOM.audScr.classList.contains('scan-live')];
  навести('a1'); O.сразу = на_рамке(); await flush(); SCAN.держат('a1'); O.название = DOM.audHint.textContent;
  навести('a1'); O.повтор = на_рамке();
  навести('z1'); await flush(); O.чужой_код = на_рамке(); навести('o1'); await flush(); O.с_другого = на_рамке();
  await S.audScanClose(); await tick(1000); S.audScanOpen(); await tick(50); навести('b1'); await flush();
  const сканы = ПОШЛО.filter(x => x.имя === '/scan' && x.м === 'POST');
  O.метки = [сканы.map(x => x.code), сканы.slice(0, 3).every(x => x.ses && x.ses === сканы[0].ses), сканы[3].ses !== сканы[0].ses];
  for(const c of ['o2', 'o3', 'o4', 'o5']){ навести(c); await flush(); } O.до_пятой = !!ВОПРОС; навести('o6'); await flush();
  const n = ПОШЛО.length; навести('a9'); await flush(); O.ждёт = ПОШЛО.length - n;       // открыт вопрос — сканы не берём
  O.не_та_полка = await ответить(0); await tick(7000);
  O.убрали = [ПОШЛО.filter(x => x.имя === '/foreign-drop'), S.вид(), SCAN.работает, СКАЗАНО.slice(-1)[0]];

  // E
  S.audScanOpen(); await tick(50); нет_сети = true; навести('b7'); await tick(9000); O.не_дошёл = [на_рамке(), S.лента()];
  нет_сети = false; const до = ПОШЛО.length; навести('b7'); O.заново = на_рамке(); await flush(); O.заново_ушло = [ПОШЛО.slice(до).map(x => x.code), S.лента()];
  // F
  const мой = ПОШЛО[ПОШЛО.length - 1].ses, было = отвечает;                          // в листе уже есть подход этого захода
  отвечает = (имя, т, м) => имя === '' ? лист('pending', {sessions: [{...подход(6), id: мой}]}) : было(имя, т, м);
  СКАЗАНО.length = 0; закрыта = true; навести('b8'); await tick(7000); O.закрыта = [S.вид(), SCAN.работает, СКАЗАНО.slice()]; закрыта = false;

  // G
  ПОШЛО.length = 0; let p = S.audCancel(); await flush(); O.отмена = await ответить(1); await p; O.передумал = [ПОШЛО.length, S.вид()];
  отвечает = имя => имя === '/cancel' ? лист('idle') : лист('running');
  p = S.audCancel(); await flush(); await ответить(0); await p; await flush(); O.отменил = [ПОШЛО.filter(x => x.м === 'POST'), низ().map(x => x[0]), СКАЗАНО.slice(-1)[0]];
  отвечает = () => лист('running', {rows: ЗАЛ.map(r => ({...r, actual: 0, other: 0})), sessions: []}); await S.audOpen(); ПОШЛО.length = 0;
  O.пустой = /aud-fin" onclick="audFinish\(\)" disabled/.test(DOM.audMid.innerHTML); p = S.audFinish(); await flush(); O.пустой_запросов = ПОШЛО.length + (ВОПРОС ? 1 : 0); if(ВОПРОС) await ответить(1); await p;
  отвечает = имя => имя === '/finish' ? лист('pending') : лист('running'); await S.audOpen(); ПОШЛО.length = 0;
  p = S.audFinish(); await flush(); if(ВОПРОС && ВОПРОС.поле) ВОПРОС.поле.value = ' две разбились '; O.завершить = await ответить(0); await p; await flush();
  O.завершил = [ПОШЛО.filter(x => x.м === 'POST'), S.вид(), DOM.audS.textContent]; O.отчёт = текст(); O.отчёт_html = DOM.audMid.innerHTML;
  // H
  S.audBack(); O.назад = [S.вид(), низ().map(x => x[0])]; S.audBack(); O.назад.push(S.вид(), DOM.audScr.classList.contains('show'));
  отвечает = имя => лист(имя === '/restart' ? 'running' : 'pending', имя === '/restart' ? {day: '2026-12-20.d02'} : {}); await S.audOpen(); ПОШЛО.length = 0;
  p = S.audRestart(); await flush(); await ответить(0); await p; await tick(50); O.новая = [ПОШЛО.filter(x => x.м === 'POST'), S.вид()];
  навести('a5'); await flush(); O.новая.push(ПОШЛО.filter(x => x.имя === '/scan' && x.м === 'POST').map(x => x.day));
  console.log(JSON.stringify(O));
})().catch(e => { console.error(e); process.exit(1); });
"""

with tempfile.TemporaryDirectory() as d:
    js = os.path.join(d, "p.js")
    open(js, "w", encoding="utf-8").write(УЗЕЛ)
    r = subprocess.run(["node", js, PAGE], capture_output=True, text=True, timeout=60)
if r.returncode or not r.stdout.strip():
    print(r.stderr[-2500:])
    print("НЕ ПРОШЛИ: node")
    sys.exit(1)
O = json.loads(r.stdout.strip().splitlines()[-1])
if "нет" in O:
    print("НЕ ПРОШЛИ: на странице нет: " + O["нет"])
    sys.exit(1)


def кнопка(h):
    """Первая кнопка «Товара»: подпись, активна ли, вид «идёт»."""
    if not h:
        return None
    b = re.search(r'<button class="([^"]*)"([^>]*)>.*?<span>([^<]*)</span>', h, re.S)
    return b.group(3), "audOpen()" in b.group(2) and " disabled" not in b.group(2), " run" in b.group(1)


КЛЮЧ = "2026-12-20.d01"
print("A. Кнопка на «Товаре»")
eq("сервер ещё не ответил — неактивна", кнопка(O["молчит"]), ("Ревизия", False, False))
eq("запрос называет номер листа", O["запрос"], {"имя": "/brief", "м": "GET", "v": 2})
eq("выключена — на месте, но неактивна", кнопка(O["выключена"]), ("Ревизия B4\u00a0Алгусес", False, False))
eq("включена, не начата / идёт / завершена / проверена / нет района",
   [кнопка(O["кнопка_" + s]) for s in ("idle", "running", "pending", "closed", "none")],
   [("Ревизия B4\u00a0Алгусес", True, False), ("Продолжить ревизию", True, True), ("Итог ревизии", True, False),
    ("Итог ревизии", True, False), None])

print("B. Лист")
л = {s: O["лист_" + s] for s in ("idle", "running", "pending", "closed")}
eq("шапка: район и состояние", [л[s]["шапка"] for s in л],
   [["B4 Алгусес", "ревизия"], ["B4 Алгусес", "идёт с 14:00 · Водитель А"], ["B4 Алгусес", "завершена 15:00"],
    ["B4 Алгусес", "проверена 16:00"]])
eq("не начата — «Начать ревизию»", [b[:2] for b in л["idle"]["низ"]], [["Начать ревизию", "audStart()"]])
eq("идёт — «Продолжить сканирование» и «Отменить ревизию»", [b[:2] for b in л["running"]["низ"]],
   [["Продолжить сканирование", "audScanOpen()"], ["Отменить ревизию", "audCancel()"]])
for s in ("pending", "closed"):
    eq(f"{s} — «Возобновить» и «Новая ревизия»", [b[:2] for b in л[s]["низ"]],
       [["Возобновить", "audReopen()"], ["Новая ревизия", "audRestart()"]])
eq("подходы: три последних → все → три", O["подходы"], [[5, 4, 3], [5, 4, 3, 2, 1], [5, 4, 3]])
eq("раскрытый подход — что в нём сняли, чужая с районом", " ".join(O["раскрыт"].split()),
   "Подход 4 18:00 – 18:12 · 12 мин · Водитель А 4 бутылки Absolut &lt;b&gt;1 ltr 4 Bombay числился за B3 1")
eq("нажали ещё раз — свёрнут", O["свёрнут"], False)
eq("чего камера не видела и чья чужая — в строках", ["не поднесли к камере · 1" in л["running"]["текст"],
   "числился за B3 · 1" in л["running"]["текст"]], [True, True])
eq("денег нет, хотя сервер их прислал", [x for x in [*л.values(), {"html": O["отчёт_html"]}] if "AED" in x["html"] or "777" in x["html"]], [])
eq("название и комментарий — не разметка", [x for x in [л["running"]["html"], O["отчёт_html"]] if "<b>1 ltr" in x or "разбили <i>" in x], [])
eq("не загрузилось — экран сбоя", O["сбой"], "СБОЙ Ревизия не загрузилась")

print("C. Сканер")
eq("слой во весь экран, камера с прицелом, работает", O["слой"], ["aud-cam", True, True, True])
eq("один заход — одна метка, следующий — другая", O["метки"], [["a1", "z1", "o1", "b1"], True, True])

print("D. Реакции")
eq("посчитана — сразу, не дожидаясь сервера", O["сразу"], ["ok", "посчитана"])
eq("под рамкой — название и район", O["название"], "Absolut 1 ltrB4 Алгусес")
eq("та же ещё раз", O["повтор"], ["again", "уже посчитана"])
eq("не из реестра", O["чужой_код"], ["err", "нет в реестре"])
eq("с другого района", O["с_другого"], ["dup", "числился за B3"])
eq("пятая подряд чужая — вопрос, до неё — нет; пока он открыт, сканы не берём", (O["до_пятой"], O["ждёт"]), (False, 0))
eq("вопрос называет чужую полку и свою", O["не_та_полка"],
   "Это полка B3 Марина Ревизия B4 Алгусес · подряд 5 с B3 Убрать и выйти Продолжить")
eq("«Убрать и выйти»: сняли, сканер закрыт", O["убрали"],
   [[{"имя": "/foreign-drop", "м": "POST", "day": КЛЮЧ, "home": "bbay"}], "sheet", False, "Убрано 5 сканов с B3"])

print("E. Скан не дошёл")
eq("не сохранилась", O["не_дошёл"], [["err", "не сохранилось"], ["fail"]])
eq("навели снова — считается, а не «уже посчитана»", O["заново"], ["ok", "посчитана"])
eq("и ушла на сервер", O["заново_ушло"], [["b7"], ["new"]])

print("F. Завершили с другого телефона")
eq("сканер закрыт, сказано почему, итогом подхода не перекрыто", O["закрыта"], ["sheet", False, ["Ревизию уже завершили"]])

print("G. Отменить, завершить")
eq("вопрос про отмену", O["отмена"], "Отменить ревизию? Отсканировано 5 — результат уйдёт старшему. Склад не изменится, "
   "недостач не будет. Район можно будет посчитать заново. Отменить ревизию Вернуться назад")
eq("«Вернуться назад» — ничего не ушло", O["передумал"], [0, "sheet"])
eq("отменил: запрос с ключом ревизии, на экране «не начата», сказано", O["отменил"],
   [[{"имя": "/cancel", "м": "POST", "day": КЛЮЧ}], ["Начать ревизию"], "Ревизия отменена · отчёт у старшего"])
eq("пустой заход не завершить", (O["пустой"], O["пустой_запросов"]), (True, 0))
eq("вопрос перед завершением: увидели, недостача, излишки", O["завершить"],
   "Завершить ревизию? 5 из 5 · недостача 1 · излишки 1 Завершить Не сейчас")
eq("завершил: комментарий ушёл, открыт отчёт", O["завершил"],
   [[{"имя": "/finish", "м": "POST", "day": КЛЮЧ, "note": "две разбились"}], "report", "ревизия · завершена 15:00"])
eq("в отчёте — итог, подходы, недостача, излишек, чужой код",
   [x for x in ("Есть расхождения", "Провёл водитель Водитель А", "Подходы", "Недостача", "числился за B3 · подход 2", "кода нет в реестре")
    if x not in O["отчёт"]], [])

print("H. Назад и новая ревизия")
eq("отчёт → лист → «Товар»", O["назад"], ["sheet", ["Возобновить", "Новая ревизия"], "", False])
eq("«Новая ревизия» — сразу камера, сканы уходят в неё", O["новая"],
   [[{"имя": "/restart", "м": "POST", "day": КЛЮЧ}], "scan", ["2026-12-20.d02"]])

print("\nвсё прошло" if not FAIL else "\nНЕ ПРОШЛИ: " + repr(FAIL))
sys.exit(1 if FAIL else 0)
