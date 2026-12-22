'use strict';
/* Стенд сканера ревизии под node (экран сканера с 22 дек 2026).
 *
 * Сканер ревизии в STAR и у водителя — один модуль, вшитый в обе страницы
 * (блок «// Скан ревизии · star | driver»): мост к ручкам, очередь подхода,
 * сигналы, экран. Здесь он исполняется настоящим — тем текстом, что лежит в
 * странице, — вместе с её настоящими SCAN (его _loop решает, новый это код,
 * тот же или к нему вернулись, и читает только окно прицела), SFX и
 * транспортом (owner/api.js, driver/api.js). У водителя исполняется весь раздел
 * ревизии и настоящие страницы нового вида (vendor/ambar-rev.js, с 22 дек 2026):
 * лист, подходы, вопросы, отчёт. У старшего лист по умолчанию подменён (он сидит
 * в общем экране склада); с pages: true исполняется и его настоящий блок
 * «Ревизия · новый вид (STAR)» с теми же страницами — тогда S.srv отвечает и на
 * ручки листа, отчёта, истории и решений старшего (см. «страницы старшего»).
 *
 * Подменено то, чего в node нет: камера и распознавание («что в кадре» ставит
 * тест), сеть (ответы по команде), часы и таймеры (секунды идут по команде),
 * звук и вибрация (пишутся в журнал). Экран — малый DOM (tools/mini_dom.js):
 * разметку сканер пишет сам, нажатия идут по настоящим кнопкам этой разметки.
 *
 *   const {makeStand} = require('…/tools/aud_lens_stand.js');
 *   const S = makeStand({root, role: 'star' | 'driver'});
 *   await S.open();                      — «Продолжить сканирование»
 *   S.show('r1'); await S.run(300);      — бутылка в окне прицела, идут кадры
 *   S.card() S.film() S.total() S.cues() S.sent() S.panel() S.press('Продолжить')
 *
 * Страницы нового вида (корень #rv-ambar): S.page() — какая открыта, S.head() —
 * шапка, S.body() — видимый текст страницы (S.shown(узел) — любого узла),
 * S.foot() — кнопки нижней панели, S.gos() —
 * что можно нажать (data-go), S.go('finish') — нажать, S.ask() — окно поверх
 * страницы, S.answer(true | false, комментарий), S.said2() — сообщение над
 * нижней панелью, S.type(поле, текст) — набрать в поле.
 *
 * Полка стенда (S.srv): позиции p1…p4 и реестр кодов по первой букве —
 *   r → p1 своего района, a → p2, c → p3 (пиво, код — полкоробки), n → p4 (без
 *   названия, с меткой), x → p1 района d3, y → p2 района d5, w → p1 списанная,
 *   s → p2 ушедшая с заказом, остальное — не из реестра.
 */
const fs = require('fs'), path = require('path'), vm = require('vm');
const {makeDocument, El, Text} = require('./mini_dom.js');

// ── малый DOM: чего сканеру в нём не хватает ───────────────────────────────
const P = El.prototype, def = (k, d) => Object.defineProperty(P, k, {configurable: true, ...d});
const stand = el => el.ownerDocument._stand || {};
for(const a of ['hidden', 'inert'])
  def(a, {get(){ return a in this.attrs; }, set(v){ if(v) this.attrs[a] = ''; else delete this.attrs[a]; }});
def('isConnected', {get(){ for(let n = this; n; n = n.parentElement) if(n === this.ownerDocument.documentElement) return true; return false; }});
def('nextElementSibling', {get(){ const c = this.parentElement ? this.parentElement.children : []; return c[c.indexOf(this) + 1] || null; }});
def('style', {get(){ return this._style; },
  set(v){ this._style = Object.defineProperties(v, {setProperty: {value(k, x){ this[k] = x; }}, removeProperty: {value(k){ delete this[k]; }}}); }});
// Наблюдатель за детьми узла (MutationObserver, только childList): лист ревизии
// так убирает строку итога, которую сканер кладёт в него после выхода, и говорит
// её своим сообщением. Как в браузере, узнаёт не сразу, а следующим шагом.
class Watch { constructor(fn){ this.fn = fn; } observe(el){ (el._watch = el._watch || []).push(this); } disconnect(){} }
const added = (parent, n) => { for(const w of (parent && parent._watch) || []) Promise.resolve().then(() => w.fn([{addedNodes: [n]}])); };
P.prepend = function(n){ n.remove(); n.parentElement = this; this.childNodes.unshift(n); added(this, n); };
P.before = function(n){ const p = this.parentElement; n.remove(); n.parentElement = p; p.childNodes.splice(p.childNodes.indexOf(this), 0, n); added(p, n); };
const appendChild = P.appendChild;
P.appendChild = function(n){ const r = appendChild.call(this, n); added(this, n); return r; };
P.append = function(...n){ n.forEach(x => this.appendChild(x)); };
P.play = async function(){};
// Нажатие всплывает к предкам, как в браузере: сканер слушает его на корне своего
// слоя, лист водителя пишет onclick="…" в разметке, его окно-вопрос — свойством.
function bubble(b){ if(!b || b.disabled) return false;
  const S = stand(b), ev = {type: 'click', target: b, preventDefault(){}, stopPropagation(){ ev.stopped = true; }};
  for(let n = b; n && !ev.stopped; n = n.parentElement){
    if(n.attrs.onclick && S.inline) S.inline(n.attrs.onclick, n, ev);
    if(typeof n.onclick === 'function') n.onclick.call(n, ev);
    (n._listeners.click || []).slice().forEach(f => f.call(n, ev));
  }
  return true; }
P.click = function(){ bubble(this); };
// Раскладка: мерить умеют только видео и окно прицела — их берёт SCAN._aimZone.
const lay = el => { const L = stand(el).layout; if(!L) return null;
  return el.tagName === 'VIDEO' ? L.video : 'data-revision-aim' in el.attrs ? L.aim : null; };
P.getBoundingClientRect = function(){ const b = lay(this) || {left: 0, top: 0, width: 0, height: 0};
  return {left: b.left, top: b.top, width: b.width, height: b.height, right: b.left + b.width, bottom: b.top + b.height}; };
def('offsetWidth', {get(){ const b = lay(this); return b ? b.width : 68; }});
def('offsetHeight', {get(){ const b = lay(this); return b ? b.height : 20; }});
def('readyState', {get(){ return this.srcObject ? 4 : 0; }});
def('HAVE_ENOUGH_DATA', {get(){ return 4; }});
def('videoWidth', {get(){ return this.srcObject ? stand(this).layout.frame.w : 0; }});
def('videoHeight', {get(){ return this.srcObject ? stand(this).layout.frame.h : 0; }});
P.getContext = function(){ const S = stand(this);
  return {drawImage(v, sx, sy, sw, sh){ S.crop = {sx, sy, sw, sh}; }, getImageData: () => ({data: null})}; };
// Движение. У сканера оно только записывается. Страницы нового вида по концу
// движения убирают остаток заготовки — у них оно кончается по часам стенда.
P.animate = function(frames, o){ const S = stand(this), a = {cancel(){}, onfinish: null};
  if(this.closest('#rv-ambar')){ if(S.setT) S.setT(() => { if(a.onfinish) a.onfinish(); }, (o.duration || 0) + (o.delay || 0)); }
  else S.motion.push([(this.className || this.tagName.toLowerCase()).split(' ')[0], o.duration]);
  return a; };

const flush = () => new Promise(r => setImmediate(r));
const num = n => Math.round(n * 100) / 100;

function makeStand({root, role, page, rev, pages = false, reduced = false, T0 = Date.UTC(2026, 11, 22, 10, 0, 0), respond = null}){
  const star = role === 'star';
  page = page || path.join(root, star ? 'owner' : 'driver', 'index.html');
  // Модуль страниц нового вида: свой файл можно подставить (проверка чуткости).
  rev = rev || process.env.AMBAR_REV_JS || path.join(root, 'vendor', 'ambar-rev.js');
  const src = fs.readFileSync(page, 'utf8');
  const need = (re, what) => { const m = src.match(re); if(!m) throw new Error('на странице нет: ' + what); return m[0]; };
  const S = {role, star, src, motion: [], warnings: [], said: [], crop: null, scene: null, frames: true, reads: 0,
    // Экран 430×932, окно прицела 264×264 — как на стенде в браузере; кадр камеры 1080×1920.
    layout: {video: {left: 0, top: 0, width: 430, height: 932}, aim: {left: 83, top: 250, width: 264, height: 264}, frame: {w: 1080, h: 1920}}};

  // ── часы, таймеры, кадры ──
  let now = T0, tid = 0, nextFrame = T0;
  const timers = new Map(), rafs = new Map(), FRAME = 100;
  class Clock extends Date { constructor(...a){ if(a.length) super(...a); else super(now); } static now(){ return now; } }
  S.now = () => now - T0;
  S.run = async ms => {
    const end = now + (ms || 0);
    for(;;){
      await flush();
      let at = Infinity, id = null;
      for(const [k, t] of timers) if(t.at < at){ at = t.at; id = k; }
      const fr = S.frames && rafs.size ? Math.max(nextFrame, now) : Infinity;
      if(Math.min(at, fr) > end) break;
      if(fr <= at){
        now = fr; nextFrame = now + FRAME;
        const q = [...rafs.values()]; rafs.clear();
        for(const f of q) f(now - T0);
      }else{ now = Math.max(now, at); const t = timers.get(id); timers.delete(id); t.fn(); }
    }
    now = end; await flush();
  };

  // ── экран ──
  const document = makeDocument(); document._stand = S; S.document = document;
  const onDoc = {}, onWin = {};
  document.addEventListener = (t, f) => { (onDoc[t] = onDoc[t] || []).push(f); };
  document.removeEventListener = (t, f) => { onDoc[t] = (onDoc[t] || []).filter(x => x !== f); };
  document.body.innerHTML = star
    ? pages ? '<div id="stkOv" class="show"><div class="stk-top"><button id="stkBackBtn"></button></div><div id="stkRail"></div>'
              + '<div class="stk-mid" id="stkMid"></div><div id="stkFoot"></div></div><div id="accOv"></div>'
            : '<div id="stkOv"><button id="stkBackBtn"></button><div id="stkRail"></div><div id="stkMid"></div><div id="stkBot"></div></div>'
    : '<div class="sup-scr" id="audScr"><div class="stk-mid" id="audMid"></div></div><div id="supScr"></div><div id="_t"></div>';
  S.listeners = () => ({document: Object.fromEntries(Object.entries(onDoc).map(([k, v]) => [k, v.length])),
                        window: Object.fromEntries(Object.entries(onWin).map(([k, v]) => [k, v.length]))});

  // ── сигналы: что прозвучало и чем отдало в руку ──
  S.log = [];
  S.cues = () => S.log.splice(0);
  S.audioState = 'running'; S.audio = [];
  const param = () => ({setValueAtTime(){}, linearRampToValueAtTime(){}, exponentialRampToValueAtTime(){}, setTargetAtTime(){}});
  class Audio {
    constructor(){ this.state = S.audioState; this.sampleRate = 44100; this.destination = {}; S.audio.push(this); }
    get currentTime(){ return (now - T0) / 1000; }
    resume(){ this.state = S.audioState === 'dead' ? this.state : 'running'; return Promise.resolve(); }
    close(){ this.state = 'closed'; return Promise.resolve(); }
    createGain(){ return {gain: param(), connect(){}, disconnect(){}}; }
    createPeriodicWave(){ return {}; }
    createBuffer(){ return {}; }
    createBufferSource(){ return {connect(){}, disconnect(){}, start(){}}; }
    createOscillator(){ return {type: '', frequency: {setValueAtTime(hz){ S.log.push('tone:' + hz); }, exponentialRampToValueAtTime(){}},
      setPeriodicWave(){}, connect(){}, disconnect(){}, start(){}, stop(){}}; }
  }
  const tap = k => { S.log.push('hap:' + k); };
  const Telegram = {WebApp: {initData: 'stand', isVersionAtLeast: () => S.tgHaptics !== false,
    HapticFeedback: {impactOccurred: tap, notificationOccurred: tap, selectionChanged: () => tap('selection')}}};

  // ── камера: что в кадре, решает тест ──
  S.media = {issued: 0, deny: false, delay: 0, tracks: []};
  S.live = () => S.media.tracks.filter(t => t.live).length;
  const getUserMedia = async () => {
    if(S.media.delay) await new Promise(r => setT(r, S.media.delay));
    if(S.media.deny) throw Object.assign(new Error('denied'), {name: 'NotAllowedError'});
    const t = {live: true, label: 'Back Camera', stop(){ t.live = false; }, getSettings: () => ({deviceId: 'cam'}), getCapabilities: () => ({})};
    S.media.issued++; S.media.tracks.push(t);
    return {getTracks: () => [t], getVideoTracks: () => [t]};
  };
  // Точка экрана → точка кадра: видео растянуто до краёв и обрезано (object-fit: cover).
  const toFrame = (x, y) => { const {video: v, frame: f} = S.layout, k = Math.max(v.width / f.w, v.height / f.h);
    return {fx: (x - v.left + (f.w * k - v.width) / 2) / k, fy: (y - v.top + (f.h * k - v.height) / 2) / k}; };
  S.showAt = (code, x, y) => { S.scene = {code, ...toFrame(x, y)}; };
  S.show = code => { const a = S.layout.aim; S.showAt(code, a.left + a.width / 2, a.top + a.height / 2); };
  S.away = () => { S.scene = null; };
  const jsQR = () => { S.reads++; const c = S.scene, z = S.crop;
    return c && z && c.fx >= z.sx && c.fx <= z.sx + z.sw && c.fy >= z.sy && c.fy <= z.sy + z.sh ? {data: c.code} : null; };

  // ── сервер ──
  const here = 'd4';
  const srv = S.srv = {
    day: '2026-12-22' + (star ? '' : '.d01'), district: here, code: 'B4', name: 'Четвёртый', started: '2026-12-22T09:00:00+00:00',
    homes: {d3: {code: 'B3', name: 'Третий'}, d5: {code: 'B5', name: 'Пятый'}},
    lines: [{id: 'p1', name: 'Red Label', expected: 3, coded: 3, noqr: 0, unit: 1},
            {id: 'p2', name: 'Absolut <1 ltr> & Co', expected: 2, coded: 2, noqr: 0, unit: 1},
            {id: 'p3', name: 'Corona', expected: 3, coded: 3, noqr: 0, unit: 24},
            {id: 'p4', name: '', expected: 1, coded: 1, noqr: 0, unit: 1}],
    reg: code => ({r: {pid: 'p1', home: here}, a: {pid: 'p2', home: here}, c: {pid: 'p3', home: here, qty: .5},
                   n: {pid: 'p4', home: here, label: 'lbl#7'}, x: {pid: 'p1', home: 'd3'}, y: {pid: 'p2', home: 'd5'},
                   w: {pid: 'p1', home: here, verdict: 'written'}, s: {pid: 'p2', home: here, verdict: 'sold'}})[code[0]] || null,
    scans: new Map(), order: 0, state: 'running', closed: '', sheets: 0,
    counts(){ const c = {}; for(const s of srv.scans.values()) if(s.verdict !== 'alien') c[s.pid] = num((c[s.pid] || 0) + s.qty); return c; },
    total(){ return num(Object.values(srv.counts()).reduce((a, b) => a + b, 0)); },
    tail(home){ let n = 0; for(const s of [...srv.scans.values()].sort((a, b) => b.no - a.no)){ if(s.verdict !== 'other' || s.home !== home) break; n++; } return n; },
    scan(b){
      const d = srv.reg(b.code), had = srv.scans.get(b.code), line = d && srv.lines.find(l => l.id === d.pid) || {};
      const verdict = !d ? 'alien' : d.verdict || (d.home === here ? 'ok' : 'other');
      const fresh = !had || !!(b.rid && had.rid === b.rid);
      if(!had) srv.scans.set(b.code, {no: ++srv.order, code: b.code, ses: b.ses || '', rid: b.rid || '', verdict, pid: d ? d.pid : '',
        qty: d && d.qty || 1, home: d ? d.home : '', name: line.name || '', label: d && d.label || b.code.toUpperCase()});
      const c = srv.counts(), h = d && d.home !== here ? srv.homes[d.home] || {} : {code: d ? srv.code : '', name: d ? srv.name : ''};
      return {ok: true, new: fresh, code: b.code, verdict, product_id: d ? d.pid : '', name: line.name || '',
        label: d ? d.label || b.code.toUpperCase() : '', home: d ? d.home : '', home_code: h.code || '', home_name: h.name || '',
        foreign_run: verdict === 'other' ? srv.tail(d.home) : 0, foreign_stop: 5,
        count: num(c[d ? d.pid : ''] || 0), unit: line.unit || 1, total: srv.total(), positions: Object.keys(c).length};
    },
    view(){ const c = srv.counts(), all = [...srv.scans.values()];
      return {district: here, day: srv.day, total: all.length, at: '', counts: c, positions: Object.keys(c).length,
        odd: all.filter(s => s.verdict !== 'ok').map(s => ({code: s.code, verdict: s.verdict, label: s.label, name: s.name, at: ''}))}; },
    undo(b){ const ok = srv.scans.delete(b.code); return {ok, code: b.code, total: srv.total(), positions: Object.keys(srv.counts()).length}; },
    drop(b){ const codes = []; for(const s of [...srv.scans.values()].sort((a, c) => c.no - a.no)){ if(s.verdict !== 'other' || s.home !== b.home) break; codes.push(s.code); }
      codes.forEach(c => srv.scans.delete(c));
      return {ok: true, removed: codes.length, codes, total: srv.total(), positions: Object.keys(srv.counts()).length}; },
    sessions(){ const by = new Map();
      for(const s of [...srv.scans.values()].sort((a, b) => a.no - b.no)){
        const x = by.get(s.ses) || {id: s.ses, n: 0, qty: 0, odd: 0, items: []}; by.set(s.ses, x);
        x.n++; if(s.verdict !== 'alien') x.qty = num(x.qty + s.qty); if(s.verdict !== 'ok') x.odd++;
        // Что сняли в подходе: позиция, а у бутылки другого района — ещё и чей код.
        if(s.verdict !== 'alien'){ const hc = s.verdict === 'other' ? (srv.homes[s.home] || {}).code || '' : null;
          const it = x.items.find(i => i.id === s.pid && (i.home_code ?? null) === hc) || x.items[x.items.push({id: s.pid, name: s.name, qty: 0, ...(hc === null ? {} : {home_code: hc})}) - 1];
          it.qty = num(it.qty + s.qty); } }
      return [...by.values()].map((x, i) => ({...x, no: i + 1, from: srv.started, to: srv.started, by_name: 'Проверяющий'})).reverse(); },
    sheet(){ srv.sheets++; return srv.body(); },
    body(){ const c = srv.counts();
      return {ok: true, district: here, district_code: srv.code, district_name: srv.name, day: srv.day, coded: srv.lines.reduce((a, l) => a + l.coded, 0),
        rows: srv.lines.map((l, i) => ({...l, no: i + 1, actual: c[l.id] || 0, diff: 0, other: 0, zero: 0, missing: []})),
        totals: {positions: srv.lines.length, scan_qty: srv.total()}, scan: {total: srv.scans.size, odd: 0}, sessions: srv.sessions(),
        audit: {state: srv.state, date: srv.day.slice(0, 10), started_at: srv.started, started_by: 'Проверяющий',
          finished_at: srv.started, finished_by: 'Проверяющий', closed_at: srv.started, short: [], over: [], alien_codes: []}}; },
    // Действия водителя с ревизией: в ответе всегда свежий лист.
    act(name){
      const st = srv.state, no = error => ({...srv.sheet(), ok: false, error});
      if(name === '/start'){ if(st !== 'idle') return no('not_finished'); srv.state = 'running'; }
      else if(name === '/cancel'){ if(st !== 'running') return no('not_started'); srv.state = 'idle'; srv.scans.clear(); }
      else if(name === '/finish'){ if(st !== 'running') return no('already_finished'); if(!srv.scans.size) return no('no_scans'); srv.state = 'pending'; }
      else if(name === '/reopen'){ if(st !== 'pending') return no('not_finished'); srv.state = 'running'; }
      else if(name === '/restart'){ if(st === 'running') return no('not_finished');
        srv.state = 'running'; srv.scans.clear(); srv.day = srv.day.slice(0, 12) + String(+srv.day.slice(12) + 1).padStart(2, '0'); }
      else return null;
      return srv.sheet();
    },
    // ── страницы старшего (pages: true) ──
    // Районы «Склада», история ревизий и действия с ревизией: начать, завершить
    // (в ответе отчёт), отменить, возобновить, начать новую, «Проверено».
    audits: [], crew: {districts: [], seniors: []},
    areas(){ return [{id: 'd3', code: 'B3', name: 'Третий', audit: 'idle'}, {id: here, code: srv.code, name: srv.name, audit: srv.state},
                     {id: 'd5', code: 'B5', name: 'Пятый', audit: 'idle'}]; },
    ownerAct(name){
      const st = srv.state, no = error => ({status: 409, body: {error}}), ok = body => ({status: 200, body});
      if(name === '/start'){ if(st !== 'idle') return no('finished'); srv.state = 'running'; return ok({ok: true, audit: srv.body().audit}); }
      if(name === '/finish'){ if(st !== 'running') return no(st === 'idle' ? 'not_started' : 'finished'); if(!srv.scans.size) return no('no_scans');
        srv.state = 'pending'; return ok(srv.body()); }
      if(name === '/drop'){ if(st !== 'running') return no(st === 'idle' ? 'no_audit' : 'already_finished'); srv.state = 'idle'; srv.scans.clear(); return ok({ok: true}); }
      if(name === '/reopen'){ if(st !== 'pending' && st !== 'closed') return no('not_finished'); srv.state = 'running'; return ok({ok: true}); }
      if(name === '/restart'){ if(st === 'running') return no('not_finished');
        srv.state = 'running'; srv.scans.clear(); srv.day = srv.day.slice(0, 10) + '.' + String((+srv.day.slice(11) || 1) + 1).padStart(2, '0'); return ok({ok: true, day: srv.day}); }
      if(name === '/seen') return ok({ok: true});
      return null;
    },
  };
  // Отказ: у старшего — 409 с причиной, у водителя — 200 с ok: false.
  const refuse = error => star ? {status: 409, body: {error}} : {status: 200, body: {ok: false, error}};
  srv.answer = (m, name, b) => {
    if(name === '/scan' && m === 'GET') return {status: 200, body: srv.view()};
    if(name === (star ? '/sheet' : '') && m === 'GET') return {status: 200, body: srv.sheet()};
    if(star && pages){
      if(m === 'GET'){
        if(name === '/report') return srv.state === 'pending' || srv.state === 'closed' ? {status: 200, body: srv.body()} : {status: 404, body: {error: 'not_found'}};
        if(name === '/api/owner/stock/status') return {status: 200, body: {districts: srv.areas()}};
        if(name === '/api/owner/qr') return {status: 200, body: {unscanned: {}}};
        if(name === '/api/owner/stock/audits') return {status: 200, body: {audits: srv.audits}};
        if(name === '/api/owner/staff') return {status: 200, body: srv.crew};
      }else{ const r = srv.ownerAct(name); if(r) return r; }
    }
    if(!star && name === '/brief' && m === 'GET') return {status: 200, body: {state: srv.state, district_code: srv.code, district_name: srv.name,
      scans: srv.scans.size, off: false, v: b.v}};
    if(m !== 'POST') return {status: 404, body: {error: 'not_found'}};
    if(!star && ['/start', '/cancel', '/finish', '/reopen', '/restart'].includes(name)) return {status: 200, body: srv.act(name)};
    if(srv.closed) return refuse(srv.closed);
    if(name === '/scan') return {status: 200, body: srv.scan(b)};
    if(name === (star ? '/scan/undo' : '/undo')) return {status: 200, body: srv.undo(b)};
    if(name === (star ? '/scan/foreign-drop' : '/foreign-drop')) return {status: 200, body: srv.drop(b)};
    return {status: 404, body: {error: 'not_found'}};
  };
  // Сеть по команде. Числа — на сколько ближайших запросов: down — не дошёл,
  // lost — дошёл, ответ потерян, hang — дошёл, ответа нет, deaf — не дошёл и
  // ответа нет; lag — ответ через столько миллисекунд; only — к каким запросам;
  // next — свои ответы ближайшим запросам вместо ответа полки: {status, body}
  // или функция от того, что ответила бы полка.
  const net = S.net = {down: 0, lost: 0, hang: 0, deaf: 0, lag: 0, only: null, next: [], calls: []};
  const base = star ? '/api/owner/stock/audit' : '/api/driver/audit';
  S.sent = f => net.calls.filter(f || (() => true)).map(c => c.view);
  S.scans = () => S.sent(c => c.m === 'POST' && c.name === '/scan');
  const fetch = (url, init = {}) => new Promise((resolve, reject) => {
    // Имя ручки — хвост после ручек ревизии («/sheet», «/scan», у водителя лист — ''); прочие — путём целиком.
    const u = new URL(url), m = init.method || 'GET', p = u.pathname, name = p === base || p.startsWith(base + '/') ? p.slice(base.length) : p;
    const b = init.body ? JSON.parse(init.body) : Object.fromEntries(u.searchParams);
    const call = {m, name, body: b, signal: init.signal || null, auth: (init.headers || {}).Authorization || '',
      view: {m, name, ...b, ...(init.signal ? {} : {без_срока: true})}};
    net.calls.push(call);
    let done = false;
    const fail = e => { if(!done){ done = true; reject(e); } };
    if(init.signal) init.signal.addEventListener('abort', () => { call.view.оборван = true; fail(Object.assign(new Error('aborted'), {name: 'AbortError'})); });
    const hit = k => (!net.only || net.only(call)) && net[k] > 0 && net[k]--;
    if(hit('down')) return fail(new TypeError('Failed to fetch'));
    if(hit('deaf')) return;
    const own = (!net.only || net.only(call)) && net.next.length ? net.next.shift() : null;
    // respond теста может не ответить (undefined) — тогда отвечает полка стенда.
    const a = typeof own === 'function' ? own(srv.answer(m, name, b), call) : own || (respond && respond(name, b, m, call)) || srv.answer(m, name, b);
    if(hit('lost')) return fail(new TypeError('Failed to fetch'));
    if(hit('hang')) return;
    const send = () => { if(done) return; done = true;
      const r = a && a.status ? a : {status: 200, body: a};
      resolve({ok: r.status >= 200 && r.status < 300, status: r.status, json: async () => JSON.parse(JSON.stringify(r.body))}); };
    if(net.lag) setT(send, net.lag); else send();
  });

  // ── страница ──
  const setT = (fn, ms) => { timers.set(++tid, {at: now + (ms || 0), fn}); return tid; };
  S.setT = setT;
  const store = {};
  const G = S.G = {
    console: {warn: (...a) => S.warnings.push(a.map(String).join(' ')), error: (...a) => S.warnings.push(a.map(String).join(' ')), log(){}},
    setTimeout: setT, clearTimeout: id => { timers.delete(id); },
    requestAnimationFrame: fn => { rafs.set(++tid, fn); return tid; }, cancelAnimationFrame: id => { rafs.delete(id); },
    Date: Clock, performance: {now: () => now - T0}, AbortController, URLSearchParams, URL,
    document, fetch, jsQR, Telegram, tg: Telegram.WebApp,
    localStorage: {getItem: k => k in store ? store[k] : null, setItem: (k, v) => { store[k] = String(v); }, removeItem: k => { delete store[k]; }},
    navigator: {mediaDevices: {getUserMedia, enumerateDevices: async () => []}, vibrate: p => { S.log.push('vib:' + JSON.stringify(p)); return true; }},
    matchMedia: () => ({matches: reduced, addEventListener(){}, removeEventListener(){}}),
    MutationObserver: Watch,
    AudioContext: Audio, location: {search: '', origin: 'http://stand'},
    addEventListener: (t, f) => { (onWin[t] = onWin[t] || []).push(f); },
    removeEventListener: (t, f) => { onWin[t] = (onWin[t] || []).filter(x => x !== f); },
    AmbarTorch: {screen(){}, has: () => false, apply: async () => true},
    TGCAM: {denied: false, check: async () => {}}, scanDiag(){},
    __stand: S,
  };
  G.window = G;
  const ctx = vm.createContext(G);
  const runJs = (code, name) => vm.runInContext(code, ctx, {filename: name});
  S.eval = code => vm.runInContext(code, ctx);
  S.inline = (code, el, ev) => vm.runInContext('(function(event){' + code + '\n})', ctx).call(el, ev);
  S.need = need;
  runJs(fs.readFileSync(path.join(root, star ? 'owner' : 'driver', 'api.js'), 'utf8'), 'api.js');
  runJs(need(/\nconst SFX = \{[\s\S]*?\n\};/, 'SFX'), 'SFX');
  // Прежние звуки этой камеры (до 22 дек 2026) в сканере ревизии звучать не должны.
  runJs(`for(const k of ['ok', 'warn', 'err']) SFX[k] = () => { __stand.log.push('old:SFX.' + k); };`, 'SFX-old');
  runJs(need(/const SCAN = \{[\s\S]*?\n\};/, 'SCAN'), 'SCAN');
  const a = src.indexOf('\n// Скан ревизии · ' + role);
  const z = src.indexOf('\nfunction audDisposeLens(){', a);
  if(a < 0 || z < 0) throw new Error('на странице нет: блок сканера ревизии (' + role + ')');
  // Блок пакета кончается строкой audDisposeLens; за ней — добавка «выход после сохранения».
  const add = src.indexOf('\n// Скан ревизии · выход после сохранения', z), addEnd = add < 0 ? -1 : src.indexOf('\n}\n', add);
  S.lensSrc = src.slice(a, add > 0 && add - z < 200 && addEnd > 0 ? addEnd + 3 : src.indexOf('\n', z + 1) + 1);
  if(star && pages){
    // Настоящие страницы старшего: блок «Ревизия · новый вид (STAR)» целиком и входы в
    // него (выбор района, история, отчёт одним нажатием) — тем текстом, что в странице,
    // на настоящем модуле. Вокруг — то, что блок зовёт у остального приложения: куда
    // ушли (S.went), что сказали всплывающим сообщением (S.said), вибрация (журнал).
    const from = src.indexOf('\n// ── Ревизия · новый вид (STAR) ──'), to = src.indexOf('\n// ── /Ревизия · новый вид (STAR) ──');
    if(from < 0 || to < from) throw new Error('на странице нет: блок страниц ревизии старшего');
    S.went = [];
    runJs(fs.readFileSync(rev, 'utf8'), 'ambar-rev.js');
    runJs([need(/\nfunction scanLive\(id\)\{[\s\S]*?\n\}/, 'scanLive'), need(/\nfunction _calIso\(off\)\{[\s\S]*?\n\}/, '_calIso'),
      need(/\nfunction _hmDubai\(iso\)\{[\s\S]*?\n\}/, '_hmDubai'), need(/\nconst _audOfDriver = [^\n]*/, '_audOfDriver'),
      need(/\nasync function stkLoadContext\(\)\{[\s\S]*?\n\}/, 'stkLoadContext'), need(/\nfunction stkAuditPick\(\)\{[\s\S]*?\n\}/, 'stkAuditPick'),
      need(/\nfunction stkAudits\(district, from\)\{[\s\S]*?\n\}/, 'stkAudits'), need(/\nfunction stkAuditOpen\(i\)\{[\s\S]*?\n\}/, 'stkAuditOpen'),
      need(/\nasync function audReportOpen\(district, day, from\)\{[\s\S]*?\n\}/, 'audReportOpen'),
      `var STK = {district: null, sheet: null, report: null, view: '', ses: '', sesFresh: '', audit: true, districts: null, reg: null, audits: null, auditDay: ''};
       var CREW = null, QR_WANT = null, QR_WANT_NEW = false, ACC_VIEW = null, CKL_RETURN = false;
       function _setRail(){} function _navSave(){} function barSync(){} function _meName(){ return 'Старший'; }
       function qrGlare(){ return 'Блик — отведите'; } function qrTorch(){} function qrTorchShow(){}
       function camAsk(retry){ __stand.said.push('camAsk'); retry(); }
       function qrFlash(){ __stand.log.push('old:qrFlash'); }
       function _audHap(k){ __stand.log.push('page:_audHap:' + k); } function _toast(t){ __stand.said.push(t); }
       function accOpen(x){ __stand.went.push('accOpen:' + x); } function distRemember(k, id){ __stand.went.push('район:' + k + ':' + (id || '')); }
       function stkHistory(){ STK.view = 'hist'; __stand.went.push('stkHistory'); } function stkPicker(){ STK.view = 'pick'; __stand.went.push('stkPicker'); }
       function closeStock(){ audDisposeLens(); rvnOff(); document.getElementById('stkOv').classList.remove('show'); STK.view = ''; __stand.went.push('closeStock'); }
       // Учётные сутки: до десяти утра по Дубаю идёт вчерашний день.
       function _dayIsoFor(off){ return new Date(Date.now() - 6 * 3600e3 - (off || 0) * 864e5).toISOString().slice(0, 10); }`,
      src.slice(from, to)].join('\n'), 'star-audit');
    runJs(S.lensSrc, 'lens-star');
  }else if(star){
    runJs(need(/\nfunction scanLive\(id\)\{[\s\S]*?\n\}/, 'scanLive') + need(/\nfunction _audU\(r\)\{[^\n]*/, '_audU')
      + need(/\nfunction _audCoded\(r\)\{[^\n]*/, '_audCoded') + need(/\nfunction audUnits\(rows\)\{[\s\S]*?\n\}/, 'audUnits'), 'star-helpers');
    // Лист ревизии старшего живёт в экране склада; здесь от него — запрос листа
    // и строки подходов, перед которыми сканер ставит своё сообщение.
    runJs(`var STK = {district: '${here}', sheet: null, view: 'sheet', ses: '', sesFresh: '', audit: true};
      function _setRail(){} function _meName(){ return 'Старший'; }
      function qrGlare(){ return 'Блик — отведите'; } function qrTorch(){} function qrTorchShow(){}
      function camAsk(retry){ __stand.said.push('camAsk'); retry(); }
      function qrFlash(){ __stand.log.push('old:qrFlash'); }
      function audPage(){ document.getElementById('stkMid').innerHTML = (STK.sheet.sessions || []).map(s =>
        '<div class="ses-r' + (STK.sesFresh === s.id ? ' fresh' : '') + '"><b>Подход ' + s.no + '</b></div>').join(''); }
      async function audOpen(district, тихо, day){
        STK.district = district; STK.view = 'sheet';
        const sh = await ownerApi.ownerFetch('/api/owner/stock/audit/sheet', {params: {district, day}});
        if(STK.view !== 'sheet' || STK.district !== district) return;
        STK.sheet = sh; audPage(); }`, 'star-sheet');
    runJs(S.lensSrc, 'lens-star');
  }else{
    const from = src.indexOf('\nvar AUDS = null;'), to = src.indexOf('\nasync function supClaim(');
    if(from < 0 || to < from) throw new Error('на странице нет: раздел ревизии водителя');
    runJs(fs.readFileSync(rev, 'utf8'), 'ambar-rev.js');
    runJs([need(/const ICO = \{[\s\S]*?\n\};/, 'ICO'), need(/const ICO_QR = [\s\S]*?;\n/, 'ICO_QR'),
      need(/const svg = [\s\S]*?;\n/, 'svg'), need(/const esc = [\s\S]*?\]\)\);\n/, 'esc'), need(/const fmt = [^\n]*\n/, 'fmt'),
      need(/const fmtQty = [\s\S]*?\};?\n/, 'fmtQty'), need(/const _d = [\s\S]*?\};\n/, '_d'), need(/const hhmm = [\s\S]*?;\n/, 'hhmm'),
      need(/const plural = [\s\S]*?\n\};/, 'plural'), need(/const PROF_MG = [\s\S]*?\];/, 'PROF_MG'), need(/const _setText = [^\n]*\n/, '_setText'),
      `var TAB = 'supply'; function _hap(k){ __stand.log.push('page:_hap:' + k); } function toast(t){ __stand.said.push(t); }
       function camTorch(){} function camTorchShow(){} function camGlare(){ return 'Блик — отведите'; } function renderSupply(){ __stand.said.push('renderSupply'); }
       function blank(i, t){ return 'ПУСТО ' + t; } function loadFail(f, t){ return 'СБОЙ ' + t; }
       function shLoad(){ __stand.said.push('shLoad'); }
       function audFlash(){ __stand.log.push('old:audFlash'); }`,
      src.slice(from, to)].join('\n'), 'driver-audit');
  }

  // ── что на экране ──
  const one = s => document.querySelector(s);
  // Текст по словам: «<b>B4</b><span>Четвёртый</span>» читается «B4 Четвёртый».
  const words = (e, out) => { for(const n of e.childNodes){ if(n instanceof Text){ const t = n.text.replace(/\s+/g, ' ').trim(); if(t) out.push(t); } else words(n, out); } return out; };
  const txt = e => e ? words(e, []).join(' ') : null;
  const seen = e => { for(let n = e; n; n = n.parentElement) if(n.hidden || n.inert) return false; return e.isConnected; };
  S.one = one; S.txt = s => txt(typeof s === 'string' ? one(s) : s);
  S.lens = () => !!one('#audCam.rs-live #am-revision');
  // Карточка под рамкой: [цвет, слово, пояснение, товар, счёт или кнопка]
  S.card = () => { const v = one('.rs-verdict'); if(!v) return null;
    const line = one('.rs-verdict .rs-line'), route = one('.rs-verdict .rs-route');
    const body = route ? route.children.map(txt).filter(Boolean).join(' → ') : txt(one('.rs-verdict .rs-result > .rs-note'));
    const tail = line ? line.children.filter(c => c.tagName !== 'SVG' && c !== line.querySelector('span')).map(txt).join(' ') : '';
    return [one('.rs-phone').dataset.tone, txt(one('.rs-verdict .rs-status strong')) + (one('.rs-verdict .rs-amount') ? ' ' + txt(one('.rs-verdict .rs-amount')) : ''),
            body, line ? txt(line.querySelector('span')) : null, tail]; };
  S.reading = () => one('.rs-phone').dataset.reading === 'true';
  // Лента: [цвет, название, слово, есть ли крестик]
  S.film = () => document.querySelectorAll('.rs-film .rs-chip').map(c =>
    [c.dataset.tone, txt(c.querySelector('span b')), txt(c.querySelector('span small')), !!c.querySelector('.rs-remove')]);
  S.total = () => txt(one('#rs-total')) + ' ' + txt(one('#rs-total').nextElementSibling);
  S.totalColor = () => one('#rs-total').style.color || '';
  // Окно поверх сканера: заголовок, строки, кнопки («(нельзя)» — неактивная)
  S.panel = () => { const sh = one('.rs-shade'); if(!sh || sh.hidden) return null; const d = one('.rs-dialog');
    return {title: txt(d.querySelector('#rs-title')),
      lines: d.querySelectorAll('.rs-banner, .rs-row, .rs-note, .rs-route, .rs-history').map(txt),
      buttons: d.querySelectorAll('.rs-ops button').map(b => txt(b) + (b.disabled ? ' (нельзя)' : ''))}; };
  const click = b => !!b && seen(b) && bubble(b);
  // Нажать кнопку сканера по надписи (или по подписи для незрячих) — только ту, что видна и не под окном.
  S.press = label => click(document.querySelectorAll('#am-revision button').find(b =>
    seen(b) && (txt(b) === label || b.getAttribute('aria-label') === label)));
  S.pressChip = (i, what) => click((document.querySelectorAll('.rs-film .rs-chip')[i] || {querySelector: () => null})
    .querySelector(what === 'x' ? '.rs-remove' : '[data-action=details]'));
  S.pressRow = i => click(document.querySelectorAll('.rs-dialog .rs-history')[i]);
  S.hide = () => { document.hidden = true; (onDoc.visibilitychange || []).slice().forEach(f => f()); };
  S.unhide = () => { document.hidden = false; (onDoc.visibilitychange || []).slice().forEach(f => f()); };
  S.pagehide = persisted => { (onWin.pagehide || []).slice().forEach(f => f({persisted})); };

  // ── страницы нового вида: лист, отчёт и остальные (vendor/ambar-rev.js) ──
  const real = !star || pages;                    // на экране настоящие страницы, а не подмена листа
  const over = () => { const o = one('#rv-ambar .rv-overlay'); return o && !o.hidden ? o : null; };
  const gos = () => document.querySelectorAll('#rv-ambar [data-go]').filter(b => seen(b) && (!over() || !!b.closest('.rv-overlay')));
  S.page = () => { const r = one('#rv-ambar'); return r ? r.dataset.page || '' : null; };
  S.head = () => { const h = one('#rv-ambar .rv-body > header'); return h ? [txt(h.querySelector('h2')), txt(h.querySelector('small'))] : null; };
  // Текст страницы — то, что видно: свёрнутое (inert) и спрятанное (hidden) не читается
  const shown = (e, out) => { for(const n of e.childNodes){
    if(n instanceof Text){ const t = n.text.replace(/\s+/g, ' ').trim(); if(t) out.push(t); }
    else if(!n.hidden && !n.inert) shown(n, out); } return out; };
  S.shown = s => { const e = typeof s === 'string' ? one(s) : s; return e && seen(e) ? shown(e, []).join(' ') : null; };
  S.body = () => S.shown('#rv-ambar .rv-body');
  // Нижняя панель страницы: подписи кнопок (неактивная — с «(нельзя)»)
  S.foot = () => document.querySelectorAll('#rv-ambar .rv-body > .rvfoot button').filter(seen).map(b => txt(b) + (b.disabled ? ' (нельзя)' : ''));
  // Что можно нажать: команды видимых кнопок; при открытом окне — только его
  S.gos = () => gos().map(b => b.dataset.go + (b.disabled ? ' (нельзя)' : ''));
  S.go = cmd => click(gos().find(b => b.dataset.go === cmd));
  // Окно поверх страницы: его текст; ответить — «да» (ok) или «нет» (dismiss), с комментарием
  S.ask = () => { const o = over(); return o ? txt(o) : null; };
  S.answer = (yes, note) => { const o = over(); if(!o) return false;
    if(note !== undefined && o.querySelector('textarea')) o.querySelector('textarea').value = note;
    return click(o.querySelector(yes ? '[data-go="ok"]' : '[data-go="dismiss"]')); };
  // Сообщение над нижней панелью (пока оно на экране)
  S.said2 = () => { const t = one('#rv-ambar .rv-toast'); return t && !t.hidden ? txt(t) : null; };
  // Набрать в поле: значение и событие input, которое всплывает к корню страниц
  S.type = (sel, text) => { const el = typeof sel === 'string' ? one(sel) : sel; if(!el) return false; el.value = text;
    const ev = {type: 'input', target: el}; for(let n = el; n; n = n.parentElement) (n._listeners.input || []).slice().forEach(f => f.call(n, ev)); return true; };

  // ── лист под сканером ──
  const scr = star ? '#stkOv' : '#audScr';
  const outside = b => !b.closest('#audCam');
  // Кнопки листа: у настоящих страниц — нижняя панель; у подмены — все видимые
  S.sheetButtons = () => real ? S.foot()
    : document.querySelectorAll(scr + ' button').filter(b => outside(b) && seen(b)).map(b => txt(b) + (b.disabled ? ' (нельзя)' : ''));
  S.tapSheet = label => click(document.querySelectorAll(scr + ' button').find(b => outside(b) && seen(b) && txt(b) === label
    && (!real || !over() || !!b.closest('.rv-overlay'))));
  S.tap = sel => click(typeof sel === 'string' ? one(sel) : sel);
  S.sheetText = () => real ? S.body() : txt(one('#stkMid'));

  // ── вход в сканер ──
  // Лист едет по часам стенда. shift — дорога с закрытой смены (shAudit).
  // Дождаться того, что страница начала (ответов и движения), — по часам стенда.
  S.wait = async p => { let ok = false; Promise.resolve(p).then(() => { ok = true; }, () => { ok = true; });
    for(let i = 0; i < 400 && !ok; i++) await S.run(50); };
  S.openSheet = o => S.wait(star ? G.audOpen((o && o.district) || srv.district, false, (o && o.day) || '') : o && o.shift ? G.shAudit() : G.audOpen());
  S.open = async o => {
    if(star && !pages){ G.STK.sheet = srv.sheet(); G.STK.view = 'sheet'; }
    else if(star ? !G.STK.sheet : !G.AUDS) await S.openSheet(o);
    G.audScanOpen(); await S.run(0);
    return S.lens();
  };
  S.view = () => star ? G.STK.view : S.eval('AUD_VIEW');
  // Строка, которую сканер оставил на листе после выхода
  S.note = () => txt(one((star ? '#stkMid' : '#audMid') + ' .rs-audit-summary'));
  return S;
}

module.exports = {makeStand, flush};
