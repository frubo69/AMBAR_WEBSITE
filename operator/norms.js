// Нормы по районам — смотреть и править (владелец, 11 дек 2026: «добавь в
// операторский миниапп нормы, чтобы они могли их видеть на каждом районе, и
// могли их редактировать»).
//
// Нормы те же, что на экране «Нормы» в STAR, и заявка магазину считается от
// них же. Сверху районы с итогом нормы — выбран всегда один; ниже каталог по
// категориям в порядке листа, у строки «− число +»: шаг — бутылка, у пива
// полкоробки; число можно и набрать. Правка уходит на сервер сама, пачкой
// после паузы, и ложится в историю норм с именем оператора. Строка, которую
// правили в этом окне, помнит, что было. Денег здесь нет, как в «Остатках».
// В тест-режиме нормы только видны: они боевые, сервер правку не примет.
//
// Отдельным файлом, как stock.js: окно приносит свою разметку и стили
// (.nrm-*), в панели от него только кнопка.
(function(){
  const N = {d: null, err: '', sel: '', q: '', pend: {}, was: {}, orig: {},
             timer: null, busy: false, poll: null, note: '', noteT: null};
  const $ = id => document.getElementById(id);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g,
    c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
  const me = () => { try{ return curOp || ''; }catch(e){ return ''; } };
  const tap = k => { try{ window.haptic(k || 'light'); }catch(e){} };
  const say = t => { try{ window.toast(t); }catch(e){} };
  // Единицы: бутылка целым, коробка пива бывает половиной.
  const q = v => { v = Math.round((+v || 0) * 2) / 2;
    const [a, b] = String(v).split('.');
    return a.replace(/\B(?=(\d{3})+(?!\d))/g, ' ') + (b ? ',' + b : ''); };
  const X = '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>';
  const FIND = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg>';
  const MINUS = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M6 12h12"/></svg>';
  const PLUS = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M6 12h12M12 6v12"/></svg>';
  // Порядок категорий — как на полке, в «Остатках» и в заявке.
  const CATS = ['Водка', 'Виски', 'Коньяк', 'Джин', 'Ром', 'Текила', 'Ликёр', 'Вермут', 'Арак',
                'Вино', 'Шампанское', 'Просекко', 'Пиво', 'Сигареты'];
  const SAVE_MS = 500;          // пачка правок уходит через эту паузу
  const POLL_MS = 20000;        // чужие правки подтягиваем сами

  function mount(){
    if($('nrmOv')) return;
    const css = document.createElement('style');
    css.textContent = `
.nrm-sheet{width:min(640px,100%);height:min(92vh,92dvh);display:flex;flex-direction:column;padding:18px 16px 0;overflow:hidden;color:var(--text)}
.nrm-hd{display:flex;align-items:center;gap:10px;margin-bottom:12px;flex-shrink:0}
.nrm-hd b{flex:1;min-width:0;font-family:'Space Grotesk',sans-serif;font-size:17px;font-weight:700;letter-spacing:.06em;text-transform:uppercase}
.nrm-hd i{display:block;min-height:16px;font-style:normal;font-size:12.5px;color:var(--sub);font-weight:500;letter-spacing:0;text-transform:none;margin-top:2px}
.nrm-hd i u{text-decoration:none;color:var(--gold2)}
.nrm-hd i u.bad{color:var(--dn)}
.nrm-strip{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;gap:6px;flex-shrink:0}
.nrm-d{display:flex;flex-direction:column;align-items:center;gap:3px;padding:9px 2px;border-radius:13px;background:var(--card);border:1px solid var(--border3);color:var(--text);font-family:inherit;min-width:0;cursor:pointer}
.nrm-d.on{background:var(--gold-soft);border-color:rgba(201,169,110,.55)}
.nrm-d.mine .nrm-dc{color:var(--gold2)}
.nrm-dc{font-family:'Space Grotesk',sans-serif;font-size:12px;font-weight:700;color:var(--sub);max-width:100%;text-align:center;line-height:1.25}
.nrm-dc i{font-style:normal;display:inline-block;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;vertical-align:bottom}
.nrm-dn{margin-top:auto;font-family:'Space Grotesk',sans-serif;font-size:16px;font-weight:700;white-space:nowrap}
.nrm-bar{display:flex;align-items:center;gap:8px;margin:10px 0 0;flex-shrink:0}
.nrm-q{flex:1;min-width:0;display:flex;align-items:center;gap:8px;height:40px;padding:0 12px;border-radius:12px;background:var(--card);border:1px solid var(--border3);color:var(--sub)}
.nrm-q input{flex:1;min-width:0;background:none;border:0;outline:0;color:var(--text);font-family:inherit;font-size:14px;padding:0}
.nrm-body{flex:1;min-height:0;overflow:auto;margin:0 -16px;padding:0 16px 18px;-webkit-overflow-scrolling:touch}
.nrm-cat{display:flex;align-items:baseline;justify-content:space-between;gap:10px;padding:16px 2px 7px;border-bottom:1px solid rgba(201,169,110,.3);font-family:'Space Grotesk',sans-serif;font-size:12px;font-weight:700;color:var(--gold2);letter-spacing:.07em;text-transform:uppercase}
.nrm-cat b{font-weight:700;letter-spacing:0;font-size:13.5px}
.nrm-r{display:flex;align-items:center;gap:10px;min-height:58px;padding:9px 2px;border-bottom:1px solid var(--border3)}
.nrm-r > s{flex:0 0 22px;text-decoration:none;text-align:right;color:var(--sub);font-family:'Space Grotesk',sans-serif;font-size:11.5px;font-weight:600}
.nrm-b{flex:1;min-width:0}
.nrm-b b{display:block;font-size:13.5px;font-weight:500;line-height:1.25}
.nrm-b i{display:block;font-style:normal;font-size:11.5px;color:var(--sub);margin-top:3px;line-height:1.3}
.nrm-b i u{text-decoration:none;color:var(--gold2)}
.nrm-st{display:flex;align-items:center;gap:4px;flex-shrink:0}
.nrm-st button{width:40px;height:40px;border-radius:12px;border:1px solid var(--border3);background:var(--card2);color:var(--text);font-family:inherit;padding:0;cursor:pointer;display:flex;align-items:center;justify-content:center}
.nrm-st button:active{transform:scale(.94);background:var(--card3)}
.nrm-st input{width:56px;height:40px;padding:0;text-align:center;border:1px solid var(--border3);border-radius:12px;background:var(--card);color:var(--text);font-family:'Space Grotesk',sans-serif;font-size:17px;font-weight:700;outline:0;-webkit-appearance:none;appearance:none}
.nrm-st input:focus{border-color:rgba(201,169,110,.55)}
.nrm-v{min-width:56px;text-align:right;font-family:'Space Grotesk',sans-serif;font-size:17px;font-weight:700;padding-right:4px}
.nrm-r.z .nrm-st input,.nrm-r.z .nrm-v{color:var(--sub)}
.nrm-r.ed .nrm-st input,.nrm-r.ed .nrm-v{color:var(--gold2)}
.nrm-empty{padding:40px 10px;text-align:center;color:var(--sub);font-size:13.5px}
.nrm-sk{height:44px;border-radius:10px;background:var(--card);margin-top:8px;opacity:.6}
/* Клавиатура (vendor/ambar-kb.js): под списком воздух, чтобы и последнюю строку
   можно было поднять к середине; где клавиатура ложится поверх страницы, а не
   сжимает её, окно кончается над ней. */
html.kb .nrm-body{padding-bottom:40vh}
html.kb-up #nrmOv{bottom:var(--kb,0px)}
html.kb-up .nrm-sheet{height:auto;max-height:100%;align-self:stretch}
html.kb-up .nrm-body{padding-bottom:calc((100vh - var(--kb,0px)) * .4)}
@media(max-width:520px){
  #nrmOv{padding:0;align-items:stretch;overflow:hidden}
  .nrm-sheet{width:100%;height:auto;max-height:none;margin:0;padding:calc(var(--safe-top) + 14px) 12px 0;border:0;border-radius:0;box-shadow:none}
  .nrm-body{margin:0 -12px;padding:0 12px calc(18px + var(--safe-bottom))}
  .nrm-dn{font-size:14.5px}
  .nrm-dc i{display:block;font-size:10px;font-weight:600;letter-spacing:-.02em;white-space:normal;line-height:1.15}
  .nrm-r{gap:8px}
  .nrm-st button{width:38px;height:38px}
  .nrm-st input{width:50px;height:38px;font-size:16px}
}`;
    document.head.appendChild(css);
    const ov = document.createElement('div');
    ov.className = 'ov'; ov.id = 'nrmOv';
    ov.addEventListener('click', e => { if(e.target === ov) close(); });
    ov.innerHTML = `<div class="sheet nrm-sheet">
      <div class="nrm-hd"><b>Нормы<i id="nrmSub"></i></b>
        <button class="oc-x" onclick="opNorms.close()" aria-label="Закрыть">${X}</button></div>
      <div id="nrmTop"></div>
      <div class="nrm-body" id="nrmBody"></div></div>`;
    document.body.appendChild(ov);
  }

  const shown = () => { const o = $('nrmOv'); return !!o && o.classList.contains('show'); };
  const key = pid => N.sel + '|' + pid;
  const norm = (r, id) => +((r.norm || {})[id || N.sel]) || 0;
  const row = pid => ((N.d || {}).items || []).find(x => x.id === pid);
  const step = r => r.unit > 1 ? 0.5 : 1;         // пиво — полкоробками
  const total = id => ((N.d || {}).items || []).reduce((a, r) => a + norm(r, id), 0);
  const typing = () => { const a = document.activeElement;
    return !!a && a.tagName === 'INPUT' && !!a.closest && !!a.closest('#nrmBody'); };

  function paintSub(){
    const el = $('nrmSub'); if(!el) return;
    const d = N.d;
    if(!d){ el.textContent = N.err ? '' : 'загрузка…'; return; }
    const all = (d.districts || []).reduce((a, x) => a + total(x.id), 0);
    el.innerHTML = `Всего ${q(all)}` + (N.note
      ? ` · <u class="${N.note === 'не сохранилось' ? 'bad' : ''}">${esc(N.note)}</u>` : '');
  }
  function note(t, ms){
    N.note = t || ''; clearTimeout(N.noteT);
    if(t && ms) N.noteT = setTimeout(() => { N.note = ''; paintSub(); }, ms);
    paintSub();
  }

  function paintStrip(){
    const d = N.d, box = $('nrmStrip'); if(!d || !box) return;
    const mine = new Set(d.mine || []);
    box.innerHTML = (d.districts || []).map(x =>
      `<button class="nrm-d${N.sel === x.id ? ' on' : ''}${mine.has(x.id) ? ' mine' : ''}"
          onclick="opNorms.pick('${esc(x.id)}')" aria-label="${esc(x.name)}">
        <span class="nrm-dc">${esc(x.code)}${x.name && x.name !== x.code ? `<i>(${esc(x.name)})</i>` : ''}</span><span class="nrm-dn" id="nrmT-${esc(x.id)}">${q(total(x.id))}</span></button>`).join('');
  }

  function paintTop(){
    if(!N.d){ $('nrmTop').innerHTML = ''; return; }
    // Поле поиска при перерисовке не пересобираем: вместе с ним ушёл бы курсор.
    if(!$('nrmQ')){
      $('nrmTop').innerHTML = `<div class="nrm-strip" id="nrmStrip"></div>
        <div class="nrm-bar"><label class="nrm-q">${FIND}<input id="nrmQ" type="text" placeholder="Поиск по названию"
          autocomplete="off" oninput="opNorms.find(this.value)"></label></div>`;
    }
    paintStrip();
  }

  // «на полке N» — то же слово, что в заявке; прочерк — позицию в район ни
  // разу не вносили. «было N» — что стояло до правки в этом окне.
  function meta(r){
    const h = (r.have || {})[N.sel], k = key(r.id);
    return `на полке ${h == null ? '—' : q(h)}` + (k in N.orig ? ` · <u>было ${q(N.orig[k])}</u>` : '');
  }
  const cls = r => 'nrm-r' + (norm(r) ? '' : ' z') + (key(r.id) in N.orig ? ' ed' : '');

  function rowHtml(r){
    const id = esc(r.id), can = N.d.can_edit !== false;
    return `<div class="${cls(r)}" id="nrm-${id}">
      <s>${r.no || ''}</s>
      <div class="nrm-b"><b>${esc(r.name)}</b><i>${meta(r)}</i></div>
      ${can ? `<div class="nrm-st">
        <button onclick="opNorms.step('${id}',-1)" aria-label="Меньше">${MINUS}</button>
        <input inputmode="${r.unit > 1 ? 'decimal' : 'numeric'}" autocomplete="off" value="${q(norm(r))}"
          aria-label="Норма" onfocus="this.select()" onchange="opNorms.type('${id}',this)">
        <button onclick="opNorms.step('${id}',1)" aria-label="Больше">${PLUS}</button>
      </div>` : `<span class="nrm-v">${q(norm(r))}</span>`}
    </div>`;
  }

  function paint(){
    const box = $('nrmBody'); if(!box) return;
    const d = N.d;
    paintSub();
    if(!d){
      $('nrmTop').innerHTML = '';
      box.innerHTML = N.err
        ? (window.loadFail ? window.loadFail('opNorms.open()') : '<div class="nrm-empty">Не удалось загрузить</div>')
        : Array(9).fill('<div class="nrm-sk"></div>').join('');
      return;
    }
    paintTop();
    const needle = N.q.trim().toLowerCase();
    const rows = (d.items || []).filter(r =>
      !needle || (r.name || '').toLowerCase().includes(needle) || String(r.no) === needle);
    if(!rows.length){ box.innerHTML = '<div class="nrm-empty">Ничего не нашли</div>'; return; }
    const groups = {};
    rows.forEach(r => (groups[r.cat || 'Прочее'] = groups[r.cat || 'Прочее'] || []).push(r));
    const order = Object.keys(groups).sort((a, b) =>
      (CATS.indexOf(a) < 0 ? 99 : CATS.indexOf(a)) - (CATS.indexOf(b) < 0 ? 99 : CATS.indexOf(b)));
    box.innerHTML = order.map(c => `<div class="nrm-cat"><span>${esc(c)}</span><b data-cat="${esc(c)}">${
        q(groups[c].reduce((a, r) => a + norm(r), 0))}</b></div>` + groups[c].map(rowHtml).join('')).join('');
  }

  // Чиним ровно одну строку и итоги: перерисовка всего списка ради одной
  // клетки съедала бы и палец, и прокрутку.
  function patch(r){
    const el = $('nrm-' + r.id);
    if(el){
      el.className = cls(r);
      const v = el.querySelector('.nrm-st input');
      if(v && document.activeElement !== v) v.value = q(norm(r));
      const m = el.querySelector('.nrm-b i'); if(m) m.innerHTML = meta(r);
    }
    const cat = r.cat || 'Прочее';
    document.querySelectorAll('#nrmBody .nrm-cat b').forEach(b => {
      if(b.dataset.cat !== cat) return;
      // Итог категории — по тем же строкам, что стоят на экране.
      let sum = 0, n = b.parentElement.nextElementSibling;
      for(; n && n.classList.contains('nrm-r'); n = n.nextElementSibling){
        const x = row(n.id.slice(4)); if(x) sum += norm(x);
      }
      b.textContent = q(sum);
    });
    const t = $('nrmT-' + N.sel); if(t) t.textContent = q(total(N.sel));
    paintSub();
  }

  // Считаем у себя, сервер узнаёт следом: нажимают сериями, и ждать ответа
  // на каждое нажатие нельзя.
  function set(pid, val){
    const r = row(pid); if(!r || !N.d || N.d.can_edit === false) return;
    const s = step(r), k = key(pid), was = norm(r);
    val = Math.max(0, Math.min(9999, Math.round((+val || 0) / s) * s));
    if(val === was){ patch(r); return; }
    if(!(k in N.was)) N.was[k] = was;            // что стояло до серии нажатий — в историю
    if(!(k in N.orig)) N.orig[k] = was;          // и что стояло, когда окно открыли
    if(N.orig[k] === val) delete N.orig[k];
    (r.norm || (r.norm = {}))[N.sel] = val;
    N.pend[k] = val;
    patch(r);
    note('сохраняю…');
    clearTimeout(N.timer);
    N.timer = setTimeout(flush, SAVE_MS);
  }
  function stepBy(pid, dir){
    const r = row(pid); if(!r) return;
    set(pid, norm(r) + dir * step(r));
    tap('sel');
  }
  function type(pid, el){
    const r = row(pid); if(!r) return;
    const v = parseFloat(String(el.value).replace(',', '.').replace(/[^\d.]/g, ''));
    if(isNaN(v)){ el.value = q(norm(r)); return; }
    set(pid, v);
    el.value = q(norm(r));
  }

  async function flush(){
    if(N.busy) return;
    const keys = Object.keys(N.pend);
    if(!keys.length) return;
    N.busy = true;
    let bad = false;
    for(const k of keys){
      if(!(k in N.pend)) continue;
      const val = N.pend[k], i = k.indexOf('|'), was = N.was[k];
      try{
        await window.opApi.opFetch('/api/operator/stock/norm', {method: 'POST',
          body: {as: me(), district: k.slice(0, i), product_id: k.slice(i + 1), norm: val, was}});
        if(N.pend[k] === val){ delete N.pend[k]; delete N.was[k]; }
      }catch(e){ bad = true; break; }
    }
    N.busy = false;
    if(bad){
      // Что не ушло — не выдаём за сохранённое: показываем то, что на сервере.
      N.pend = {}; N.was = {}; N.orig = {};
      clearTimeout(N.timer);
      say('Норма не сохранилась');
      await load(false);
      note('не сохранилось', 4000);
      return;
    }
    if(Object.keys(N.pend).length){ clearTimeout(N.timer); N.timer = setTimeout(flush, 80); return; }
    note('сохранено', 1800);
  }

  const sig = d => JSON.stringify([(d.items || []).map(r => [r.id, r.norm, r.have]), d.mine, d.can_edit]);

  async function load(тихо){
    let d;
    const был = !!N.d;
    try{ d = await window.opApi.opFetch('/api/operator/stock/norms', {params: {as: me()}}); }
    catch(e){ if(!тихо || !N.d){ N.d = null; N.err = '1'; if(shown()) paint(); } return; }
    // Молча подменяем числа, только когда никто ничего не правит.
    if(тихо && (N.busy || Object.keys(N.pend).length || typing())) return;
    const same = тихо && N.d && sig(N.d) === sig(d);
    N.d = d; N.err = '';
    if(!(d.districts || []).some(x => x.id === N.sel))
      N.sel = (d.mine || [])[0] || ((d.districts || [])[0] || {}).id || '';
    // Норму вернули к прежней — у себя или в STAR, — и помнить «было» незачем.
    Object.keys(N.orig).forEach(k => { const i = k.indexOf('|'), r = row(k.slice(i + 1));
      if(!r || norm(r, k.slice(0, i)) === N.orig[k]) delete N.orig[k]; });
    if(!shown() || same) return;
    const b = $('nrmBody'), y = b ? b.scrollTop : 0;
    paint();
    if(b && (тихо || был)) b.scrollTop = y;
  }

  // Что не успело уйти (окно закрыли и сразу открыли) — досылаем до чтения:
  // иначе список показал бы прежнее число, а правка легла бы следом.
  async function drain(){
    clearTimeout(N.timer);
    for(let i = 0; i < 200 && (N.busy || Object.keys(N.pend).length); i++){
      if(N.busy) await new Promise(r => setTimeout(r, 50));
      else await flush();
    }
  }

  async function open(){
    if(!me()){ try{ window.showOv('opOv'); }catch(e){} return; }
    mount();
    clearTimeout(N.noteT);
    Object.assign(N, {d: null, err: '', sel: '', q: '', orig: {}, note: ''});
    paint(); $('nrmOv').classList.add('show'); tap('light');
    await drain();
    await load(false);
    if(N.poll) clearInterval(N.poll);
    N.poll = setInterval(() => { if(!document.hidden && shown()) load(true); }, POLL_MS);
  }

  function close(){
    // Набранное в поле и ещё не ушедшее — дописываем перед выходом.
    const a = document.activeElement;
    if(a && a.blur && a.closest && a.closest('#nrmBody')) a.blur();
    clearTimeout(N.timer); flush();
    const o = $('nrmOv'); if(o) o.classList.remove('show');
    if(N.poll){ clearInterval(N.poll); N.poll = null; }
  }
  function pick(id){
    if(N.sel === id) return;
    N.sel = id; tap('sel'); paint();
    const b = $('nrmBody'); if(b) b.scrollTop = 0;
  }
  function find(v){ N.q = String(v || ''); paint(); }

  window.opNorms = {open, close, pick, find, step: stepBy, type};
})();
