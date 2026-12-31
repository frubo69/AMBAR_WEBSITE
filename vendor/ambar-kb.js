/* Клавиатура и поля ввода — одно правило на все три приложения.
 *
 * Беда одна и та же везде: человек нажал в поле, снизу выехала клавиатура, а
 * над ней остались наши же фиксированные полосы — вкладки, итог смены, кнопка
 * действия, — и поле оказалось под ними: пишешь и не видишь, что пишешь.
 *
 * Пока в поле стоит фокус, на <html> висит класс `kb`. Каждое приложение своим
 * CSS прячет по нему нижние полосы (кроме тех, где само поле, — строка чата) и
 * подкладывает воздух снизу, чтобы поле можно было докрутить до середины
 * экрана. Само докручивание — здесь: после фокуса и при каждом изменении
 * visualViewport поле, оказавшееся вне видимой части, подтягивается в центр.
 *
 * Заодно то, что телефон делает не так по умолчанию:
 *   • Enter в однострочном поле = «Готово»: клавиатура закрывается, если поле
 *     само не решило иначе (preventDefault) и не просит «Далее»;
 *   • у поиска выключены автозамена и заглавные, у чисел — клавиша «Готово».
 *
 * Высота клавиатуры в --kb (px) — для тех, кому нужно встать ровно над ней.
 */
(function(){
  const SEL = 'input:not([type=checkbox]):not([type=radio]):not([type=file]):not([type=range])'
            + ':not([type=button]):not([type=submit]):not([type=color]),textarea,[contenteditable="true"]';
  const root = document.documentElement;
  const vv = window.visualViewport;
  let cur = null, timers = [], ride = null;

  function kbHeight(){
    if(!vv) return 0;
    return Math.max(0, Math.round(window.innerHeight - vv.height - vv.offsetTop));
  }
  let apply = function(){
    const h = kbHeight();
    root.style.setProperty('--kb', h + 'px');
    // Класс — по фокусу, а не по высоте: в телеграме на айфоне вебвью сам
    // уменьшается под клавиатуру, и visualViewport про неё не знает.
    root.classList.toggle('kb', ride ? ride.short() : !!cur);
    root.classList.toggle('kb-up', h > 40);
  };
  function reveal(){
    if(!cur || !document.contains(cur) || document.activeElement !== cur) return;
    const r = cur.getBoundingClientRect();
    const top = vv ? vv.offsetTop : 0, h = vv ? vv.height : window.innerHeight;
    const lo = top + 64, hi = top + h - 20;
    if(r.top < lo || r.bottom > hi){
      try{ cur.scrollIntoView({block: 'center', behavior: 'smooth'}); }
      catch(e){ try{ cur.scrollIntoView(); }catch(e2){} }
    }
  }
  function schedule(){
    if(ride) return;
    timers.forEach(clearTimeout);
    timers = [120, 380, 760].map(t => setTimeout(() => { apply(); reveal(); }, t));
  }

  // То, что телефон делает не так по умолчанию, — поправить до фокуса:
  // тип клавиатуры и её кнопка выбираются в момент, когда поле его получает.
  function prep(el){
    if(!el || !el.matches || !el.matches(SEL)) return;
    const ph = (el.getAttribute('placeholder') || '').toLowerCase();
    const search = el.type === 'search' || /^(поиск|найти|начните вводить)/.test(ph)
                || /(^|\s)(q|search|find)(\s|$)/i.test(el.id || '');
    if(search){
      if(!el.hasAttribute('autocorrect')) el.setAttribute('autocorrect', 'off');
      if(!el.hasAttribute('autocapitalize')) el.setAttribute('autocapitalize', 'off');
      if(!el.hasAttribute('spellcheck')) el.setAttribute('spellcheck', 'false');
      if(!el.hasAttribute('enterkeyhint')) el.setAttribute('enterkeyhint', 'search');
    }
    const im = el.getAttribute('inputmode') || '';
    if((im === 'numeric' || im === 'decimal' || im === 'tel' || el.type === 'number')
       && !el.hasAttribute('enterkeyhint')) el.setAttribute('enterkeyhint', 'done');
  }
  document.addEventListener('pointerdown', e => {
    prep(e.target);
    if(ride && e.target.matches && e.target.matches(SEL)) ride.touch(e.target);
  }, true);
  document.addEventListener('DOMContentLoaded', () => {
    try{ document.querySelectorAll(SEL).forEach(prep); }catch(e){}
  });

  document.addEventListener('focusin', e => {
    const el = e.target;
    if(!el || !el.matches || !el.matches(SEL)) return;
    prep(el);
    cur = el; apply(); schedule();
    if(ride) ride.focus();
  });
  document.addEventListener('focusout', () => {
    setTimeout(() => {
      const a = document.activeElement;
      if(!a || a === document.body || !a.matches || !a.matches(SEL)){
        cur = null; timers.forEach(clearTimeout); apply();
      }
    }, 80);
  });
  if(vv){
    vv.addEventListener('resize', () => { apply(); if(cur) schedule(); });
    vv.addEventListener('scroll', apply);
  }

  // Enter = «Готово» в однострочном поле: закрыть клавиатуру. Поле, у которого
  // Enter значит своё (отправить, дальше), останавливает событие само.
  document.addEventListener('keydown', e => {
    if(e.key !== 'Enter' || e.defaultPrevented) return;
    const el = e.target;
    if(!el || !el.matches || !el.matches('input') || el.form) return;
    const hint = el.getAttribute('enterkeyhint');
    if(hint === 'next' || hint === 'send' || hint === 'go') return;
    setTimeout(() => { try{ if(document.activeElement === el) el.blur(); }catch(x){} }, 0);
  });

  // Цифровая клавиатура айфона без «Готово»: закрыть её можно только тапом
  // мимо поля, и человек ищет, куда бы ткнуть. Над клавиатурой — своя
  // маленькая «Готово» для числовых полей. Панель пересчёта у владельца
  // (.stk-bar) сама умеет то же — там кнопку не показываем.
  let done = null;
  function doneBtn(){
    if(done) return done;
    done = document.createElement('button');
    done.type = 'button'; done.textContent = 'Готово'; done.setAttribute('aria-label', 'Готово');
    Object.assign(done.style, {
      position: 'fixed', right: '12px', bottom: 'calc(var(--kb, 0px) + 10px)', zIndex: '9999',
      display: 'none', height: '36px', padding: '0 16px', borderRadius: '999px', border: '0',
      fontFamily: 'inherit', fontSize: '13px', fontWeight: '700', letterSpacing: '.2px',
      color: '#1a1408', background: 'linear-gradient(135deg,#C9A96E,#E8C98A)',
      boxShadow: '0 8px 24px rgba(0,0,0,.45)', cursor: 'pointer',
    });
    // pointerdown, не click: к клику фокус уже ушёл бы с поля и кнопка
    // пряталась бы раньше, чем сработает.
    done.addEventListener('pointerdown', e => {
      e.preventDefault();
      try{ if(cur) cur.blur(); }catch(x){}
      try{ if(document.activeElement && document.activeElement.blur) document.activeElement.blur(); }catch(x){}
    });
    document.body.appendChild(done);
    return done;
  }
  function doneShow(){
    const im = cur ? (cur.getAttribute('inputmode') || '') : '';
    const numeric = cur && (im === 'numeric' || im === 'decimal' || im === 'tel' || cur.type === 'number');
    // data-kb-own — поле в окне со своими кнопками прямо над клавиатурой (окно премии на
    // странице «Оклад» у владельца): плавающая «Готово» легла бы на них.
    const own = cur && ((cur.classList && cur.classList.contains('stk-qty')) || (cur.hasAttribute && cur.hasAttribute('data-kb-own')));
    doneBtn().style.display = numeric && !own ? 'block' : 'none';
  }
  const _apply = apply;
  apply = function(){ _apply(); doneShow(); };

  // ── Приложение STAR на айфоне (в телеграме и в браузере этого куска нет) ──
  // Клавиатуру там ведёт приложение и говорит о ней тремя словами `kb`: {h, ms, curve} — куда едет, сколько и по какой
  // кривой, {at} — с какой секунды, {still} — доехала. Страница при этом остаётся во весь рост: клавиатура ложится
  // поверх неё и закрывает, например, полосу вкладок. Что в короткой странице стояло бы выше — подвал формы, лист, —
  // встаёт выше само; поле, которое оказалось бы под клавиатурой, подкручиваем по её же кривой.
  // Дорогу до нового места проезжает приложение, одним кадром с клавиатурой: такие слои подписаны ячейками своей
  // матрицы, от которых картинка не меняется (KeyboardLift.swift).
  // Не всякую страницу можно подвинуть слоями: бывает, что в короткой что-то сжимается или прячется. Тогда приложение
  // делает её короче по-настоящему, когда клавиатура уже стоит, и возвращает рост, как только поле отпустили.
  const app = window.AmbarNative;
  function riding(){
    let high = 0, move = null;                // высота клавиатуры — где стоит или куда едет; её движение
    let full = window.innerHeight, cut = 0;   // полный рост страницы; на сколько она сейчас короче
    let ours = false;                         // короче она ради поля, за которым следим мы, а не модуль
    let holds = null, raised = 0;             // двигаем слоями; на какой высоте клавиатуры они уже стоят
    let field = null, plans = null;           // последнее поле; что для него примерили
    let at = 0, low = null;                   // где стояла лента, когда поле отпустили; кому и куда ехать вниз
    let ways = [], frame = 0;                 // что прокручиваем вместе с клавиатурой сами: {sc, from, to}
    let idle = 0;                             // поля коснулись, а клавиатуры всё нет: снять подписи
    const riders = new Map(), kids = new Map();   // что поднимается само; что едет внутри ленты: слой → его прежний стиль
    const seen = {};                          // высоты клавиатур по виду поля
    const px = x => Math.round(x * 100) / 100;
    const isField = el => !!(el && el.matches && el.matches(SEL));
    const kind = el => /^(numeric|decimal|tel)$/.test(el.getAttribute('inputmode') || '') || /^(number|tel)$/.test(el.type) ? 'pad' : 'text';
    const page = document.scrollingElement || root;
    const put = (sc, y) => sc.scrollTo({top: y, behavior: 'instant'});
    const reachOf = sc => Math.max(0, sc.scrollHeight - sc.clientHeight);

    // ── две раскладки ──
    // Короткую примеряем, не меняя высоты страницы: пока у body есть матрица, закреплённые слои живут внутри него.
    // Ленты при этом меняют рост, и прокрутка у них сбивается: `spots` — где они стояли, туда и возвращаем.
    function tryShort(h, spots, look){
      const body = document.body, was = body.style.cssText, bottom = root.style.getPropertyValue('--safe-bottom');
      const sc = scroller(field), mine = sc.style.paddingBottom, short = full - h;
      root.classList.add('kb');
      root.style.setProperty('--safe-bottom', '0px');
      if(sc !== page){                                                   // 50vh короткой страницы, а не длинной
        sc.style.paddingBottom = sc.dataset.kbPad || '';
        if(parseFloat(getComputedStyle(sc).paddingBottom) > short / 2) sc.style.paddingBottom = short / 2 + 'px';
      }
      body.style.cssText = was + ';transform:translateZ(0)!important;box-sizing:border-box!important;height:' + short + 'px!important;min-height:0!important;max-height:none!important';
      spots.forEach(([el, y]) => put(el, y));
      try{ return look(sc, short, body.getBoundingClientRect().top); }
      finally{
        body.style.cssText = was;
        if(sc !== page) sc.style.paddingBottom = mine;
        if(bottom) root.style.setProperty('--safe-bottom', bottom); else root.style.removeProperty('--safe-bottom');
        root.classList.remove('kb');
        spots.forEach(([el, y]) => put(el, y));
      }
    }
    // Лента, в которой стоит поле; нет своей — вся страница.
    function scroller(el){
      for(let p = el.parentElement; p && p !== document.body; p = p.parentElement){
        const css = getComputedStyle(p);
        if(rolls(p, css) || css.position === 'fixed') return p;
      }
      return page;
    }
    function rolls(el, css){ return /auto|scroll/.test(css.overflowY) && el.clientHeight > 0; }
    // Слой, на котором стоит поле, и закреплённые у нижнего края поверх него.
    function roots(short){
      let top = field;
      while(top.parentElement && top.parentElement !== document.body) top = top.parentElement;
      const z = el => +getComputedStyle(el).zIndex || 0, own = z(top);
      return [top, ...[...document.body.children].filter(el => {
        if(el === top || z(el) < own || z(el) === own && !(top.compareDocumentPosition(el) & 4)) return false;
        const r = el.getBoundingClientRect(), css = getComputedStyle(el);
        return r.width && r.height && r.bottom > short && r.top < full && css.position === 'fixed' && css.pointerEvents !== 'none'
          && (!el.checkVisibility || el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true}));
      })];
    }
    // Что и на сколько поднимется над клавиатурой высотой h, куда прокрутить ленту, хватит ли для этого одних слоёв.
    function plan(h){
      if(!field || !field.isConnected || cut || h < 80 || h > full * .7) return null;
      const from = roots(full - h), tall = new Map(), add = el => {
        const r = el.getBoundingClientRect();
        if(!r.width || !r.height ? !el.getClientRects().length : r.top >= full || r.bottom <= 0) return;
        tall.set(el, r);
        if(el.tagName !== 'svg') for(const c of el.children) add(c);
      };
      from.forEach(add);
      const spots = [page, ...tall.keys()].filter(el => el.scrollTop > 0).map(el => [el, el.scrollTop]);
      const p = tryShort(h, spots, (sc, short, zero) => {
        const up = new Map(), pads = [], odd = [];                           // `odd` — чего слоями не повторить
        const own = el => !el.children.length && (el.textContent.trim() || /^(img|input|textarea|canvas|video)$/i.test(el.tagName));
        const here = sc.scrollTop, deep = (bottom, off) => reachOf(sc) + Math.max(0, bottom - zero + off - short);   // докуда докрутится лента с полем
        // Докрутят ли её до самого низа. Нет — значит, в короткой странице она ужимается сама, как «Аванс».
        const ends = (rise, reach) => ![...tall].some(([el, a]) => a.height > 1 && a.bottom - rise - reach + here > short + 1 && sc.contains(el) && own(el)
          && el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden');
        let aside = 0;
        // `shift` — на сколько уже учтённое раздвинуло раскладки, `rise` — на сколько слой поднимут вместе с внешним,
        // `off` — на сколько примерка зря сдвинула внешний: он останется на месте.
        const look = (el, shift, rise, off) => {
          const a = tall.get(el); if(!a) return;
          const b = el.getBoundingClientRect(), css = getComputedStyle(el);
          if(!b.width && !b.height){ if(a.top < short - 2) odd.push(el); return; }           // в короткой его нет, а в этой останется на виду
          if(css.position === 'fixed') shift = zero;
          const by = a.top - b.top + shift;
          if(Math.abs(by) > 1){
            // Уехал бы за верх — значит, ростом он не со страницу, а с экран: стоит, где стоял, и уходит под клавиатуру.
            if(b.top - zero + off >= 40){ up.set(el, by); rise += by; } else off += by;
            shift -= by;
          }
          if(Math.abs(a.width - b.width) > 1) odd.push(el);
          const bottom = a.bottom - rise, under = bottom - short;                              // сколько его под клавиатурой
          if(el === sc) aside = off;
          if(rolls(el, css)){
            if(el !== sc) return void (under > 1 && pads.push([el, under]));                   // список докрутят
            if(ends(rise, deep(b.bottom, off))) return;
            odd.push(el);
          }
          if(under > 1){ if(own(el) && css.visibility !== 'hidden') odd.push(el); }            // кнопку или надпись под клавиатурой не оставляем
          else if(Math.abs(a.bottom - b.bottom + shift) <= 1) return;
          else if(own(el) || parseFloat(css.borderBottomWidth) || parseFloat(css.borderBottomLeftRadius)) odd.push(el);    // на виду, а слоем не сожмёшь
          for(const c of el.children) look(c, shift, rise, off);
        };
        if(sc === page) tall.forEach((a, el) => { if(getComputedStyle(el).position === 'fixed') look(el, 0, 0, 0); });
        else from.forEach(el => look(el, 0, 0, 0));
        const f = field.getBoundingClientRect(), s = sc === page ? {top: 0, bottom: short} : sc.getBoundingClientRect();
        const y = sc !== page || getComputedStyle(from[0]).position === 'fixed' ? zero - aside : 0;
        const lo = Math.max(64, s.top - y), hi = Math.min(short, s.bottom - y), x = f.top - y, z = f.bottom - y;
        const reach = sc === page ? here + 1e4 : rolls(sc, getComputedStyle(sc)) ? deep(s.bottom, aside) : here;
        const to = x < lo || z > hi - 20 ? Math.max(0, Math.min(here + (x + z - lo - hi) / 2, reach)) : here;
        return {h, field, from, up, sc, to, pads, reach: sc === page ? to + short / 2 : reach, odd};
      });
      // Страница под окном, в котором стоит поле, остаётся как была: решает и поднимается только то, что на виду.
      const behind = el => {
        const r = tall.get(el), y = (Math.max(r.top, 0) + Math.min(r.bottom, full)) / 2;
        return [.1, .5, .9].every(k => {
          let hit = document.elementFromPoint(r.left + r.width * k, y);
          if(!hit || el.contains(hit) || hit.contains(el)) return false;
          while(hit.parentElement && !hit.parentElement.contains(el)) hit = hit.parentElement;
          return hit.contains(field);
        });
      };
      p.up.forEach((by, el) => { if(behind(el)) p.up.delete(el); });
      p.clean = p.odd.every(behind);
      return plans = p;
    }

    // ── подпись слоя ──
    // Метка, доля пути, сколько под слоем было без клавиатуры, насколько раскладка уже поднята.
    function sign({up, h}){
      [...riders.keys()].forEach(el => { if(!up.has(el)) unsign(riders, el); });
      up.forEach((by, el) => {
        const r = take(riders, el), whole = by > h * .6;
        if(r) Object.assign(r, {by, share: whole ? 1 : by / h, rest: whole ? h - by : 0});
      });
      lay();
    }
    function take(all, el){
      if(!all.has(el)){
        const css = getComputedStyle(el).transform, own = new DOMMatrix(css === 'none' ? '' : css);
        if(!own.is2D || el.getAnimations().some(a => a.playState === 'running')) return null;   // сам сейчас едет — не мешаем
        all.set(el, {own, transform: el.style.transform, transition: el.style.transition});
      }
      return all.get(el);
    }
    function lay(){ riders.forEach((r, el) => write(el, r.own, raised ? r.by : 0, r.share, r.rest, cut || raised)); }
    function write(el, m, by, share, rest, lifted){
      el.style.setProperty('transition', 'none', 'important');
      el.style.setProperty('transform', 'matrix3d(' + [m.a, m.b, 0, 0, m.c, m.d, 0, 0, .007, Math.round(share * 1e4) / 1e4, 1, px(rest) / 1e6,
        m.e, px(m.f - by), lifted / 1e6, 1].join(',') + ')', 'important');
    }
    function unsign(all, el){
      const {transform, transition} = all.get(el);
      all.delete(el);
      el.style.transform = transform; el.style.transition = transition;
    }
    function raise(h){ if(raised !== h){ raised = h; lay(); } }

    // ── прокрутка вместе с клавиатурой ──
    function passed(t){
      if(!move) return 1;
      if(move.at === undefined) return 0;
      const n = move.curve.length - 1, x = (t - move.at) / move.ms * n, i = Math.floor(x);
      return x <= 0 ? 0 : i >= n ? 1 : move.curve[i] + (move.curve[i + 1] - move.curve[i]) * (x - i);
    }
    // Чтобы докрутить до места, ленте может не хватать низа: подкладываем, а клавиатура ушла — убираем.
    function stretch(sc, to){
      const el = sc === page ? document.body : sc;
      for(let i = 0; i < 2; i++){                                          // второй раз — если и своё ещё не доходило до низа
        const lack = to - reachOf(sc);
        if(lack < 1) return;
        more(el, lack);
      }
    }
    function more(el, by){
      if(el.dataset.kbPad === undefined) el.dataset.kbPad = el.style.paddingBottom;
      el.style.paddingBottom = Math.ceil(parseFloat(getComputedStyle(el).paddingBottom) + by) + 'px';
    }
    function unpad(){
      document.querySelectorAll('[data-kb-pad]').forEach(el => { el.style.paddingBottom = el.dataset.kbPad; delete el.dataset.kbPad; });
    }
    // Списку, конец которого в короткой странице был бы над клавиатурой, даём докрутиться туда же.
    function pad(p){
      const was = padded().map(sc => [sc, sc.scrollTop]);
      unpad();
      stretch(p.sc, holds ? p.reach : p.to);
      if(holds) p.pads.forEach(([el, under]) => more(el, under));
      was.forEach(([sc, y]) => put(sc, y));
    }
    function padded(){ return [...document.querySelectorAll('[data-kb-pad]')].map(el => el === document.body ? page : el); }
    function roll(){
      cancelAnimationFrame(frame);
      if(!ways.length) return;
      const x = passed(performance.now());
      ways.forEach(w => { put(w.sc, w.from + (w.to - w.from) * x); });
      if(x < 1) frame = requestAnimationFrame(roll); else ways = [];
    }
    // Лента встаёт на место сразу, а дорогу до него, как и у подвала, проезжает приложение: пока система занята
    // клавиатурой, странице не дают кадров. `h` — на сколько при этом сдвинется клавиатура, `lifted` — где она встанет.
    function scroll(sc, to, h, lifted){
      if(sc === page){
        if(Math.abs(to - sc.scrollTop) >= 1) ways.push({sc, from: sc.scrollTop, to});
        return roll();
      }
      const from = sc.scrollTop;
      put(sc, to);
      aim(sc, lifted ? sc.scrollTop - from : from - sc.scrollTop, h, lifted);
    }
    // Пообещать ленте дорогу: клавиатура пройдёт `h` — лента `by`. Подписываем то, что видно в начале и в конце пути.
    function aim(sc, by, h, lifted){
      const box = sc.getBoundingClientRect(), next = new Set(), shift = lifted ? by : -by;
      const on = (a, b) => b > box.top && a < box.bottom;
      if(sc !== page && Math.abs(by) >= 1 && h) for(const el of sc.children){
        const r = el.getBoundingClientRect();
        if(!r.height || !on(r.top, r.bottom) && !on(r.top + shift, r.bottom + shift) || getComputedStyle(el).position === 'sticky') continue;
        const kid = take(kids, el);
        if(kid){ write(el, kid.own, 0, by / h, 0, lifted); next.add(el); }
      }
      [...kids.keys()].forEach(el => { if(!next.has(el)) unsign(kids, el); });
    }
    // Клавиатура стоит — ленте обещана дорога домой. Подвинули пальцем — дорога другая.
    function home(){
      if(!high || move || cut || !holds || !field || !field.isConnected) return;
      const sc = scroller(field), was = padded().map(sc => { const el = sc === page ? document.body : sc; return [sc, sc.scrollTop, el, el.style.paddingBottom, el.dataset.kbPad]; });
      const y = sc.scrollTop;
      unpad();
      const by = Math.max(0, y - reachOf(sc));
      was.forEach(([sc, y, el, now, own]) => { el.dataset.kbPad = own; el.style.paddingBottom = now; put(sc, y); });
      aim(sc, by, high, high);
    }
    let rest = 0;
    document.addEventListener('scroll', () => { clearTimeout(rest); if(high && !move) rest = setTimeout(home, 150); }, {passive: true, capture: true});
    // Без клавиатуры лента встала бы ниже, чем стоит: пока держим её на месте, а потом везём вниз вместе с клавиатурой.
    function keep(y){
      const own = field && field.isConnected ? scroller(field) : null;
      const was = [...new Set([...own ? [own] : [], ...padded()])].map(sc => [sc, sc === own && y !== undefined ? y : sc.scrollTop]);
      unpad();
      low = [];
      was.forEach(([sc, y]) => {
        const most = reachOf(sc);
        if(y > most + 1){ stretch(sc, y); low.push([sc, most]); }
        put(sc, y);
      });
      if(!low.length) aim(page, 0);                                        // везти нечего (открылась другая страница): дорога отменяется
    }
    function sink(){
      (low || []).forEach(([sc, to]) => scroll(sc, to, seen.last, 0));
      low = null;
    }

    // Всплывающая строка внизу появляется и посреди набора: ей место над клавиатурой.
    const tip = document.head.appendChild(document.createElement('style'));
    function lift(){
      const css = high && holds && !cut ? '.toast{margin-bottom:calc(' + high + 'px - var(--safe-bottom,0px))!important}' : '';
      if(tip.textContent !== css) tip.textContent = css;
    }

    // ── слова приложения ──
    function ready(el, h){
      field = el;
      const was = raised;
      raise(0);
      const p = plan(h || high || seen[kind(el)] || seen.last || Math.round(full * .35));
      if(p){
        sign(p);
        if(holds !== p.clean) app.send('kb', {hold: holds = p.clean});
      }
      if(was) raise(holds ? high : 0);
      else if(p && !high) aim(p.sc, p.to - p.sc.scrollTop, p.h, 0);
      lift();
      watch(p);
      return p;
    }
    function go(d){
      clearTimeout(idle);
      const before = high;
      high = d.h || 0;
      move = d.ms && d.curve && d.curve.length > 8 && !document.hidden ? {ms: d.ms, curve: d.curve} : null;
      ways = [];
      lift();
      if(!high){
        if(!cut && !low){ raise(0); keep(); }                              // не доехала или поле не отпустили
        return cut || sink();
      }
      low = null;
      seen.last = high;
      clearTimeout(rest);
      if(!cur){                                                            // поле чужое: модуль сам встаёт над клавиатурой
        clear(); field = null;
        if(holds !== false) app.send('kb', {hold: holds = false});
        return;
      }
      seen[kind(cur)] = high;
      if(cut) return;
      const p = plans && plans.h === high && plans.field === cur ? plans : ready(cur, high);
      if(!p) return;
      pad(p);
      scroll(p.sc, p.to, high - before, high);
    }
    app.on((type, d) => {
      if(type !== 'kb') return;
      if(d.at){ if(move) move.at = d.at - Date.now() + performance.now(); return; }
      if(!d.still) return go(d);
      move = null;
      roll();
      if(!high) return clear();
      if(holds && cur) raise(high);
      if(holds) home(); else aim(page, 0);
    });
    function clear(){
      watch(null);
      raised = 0;
      [riders, kids].forEach(all => [...all.keys()].forEach(el => unsign(all, el)));
      unpad();
    }
    document.addEventListener('touchmove', () => { ways = []; }, {passive: true, capture: true});
    // Поле отпустили: клавиатура сейчас поедет, и слои повезёт приложение.
    function leave(){
      clearTimeout(late); late = 0;
      if(!raised || isField(document.activeElement)) return;
      watch(null);
      raise(0);
      keep();
    }
    // Если фокус снял палец, нажавший кнопку, ждём, пока нажатие до неё дойдёт: сдвинься она раньше, WebKit отдал бы его
    // тому, кто окажется под пальцем. Опускаем слои в том же `click`, после всех: лишнего кадра между ними нет.
    let press = false, late = 0;
    document.addEventListener('mousedown', () => { press = true; setTimeout(() => { press = false; }, 0); }, true);
    window.addEventListener('click', () => { if(late) leave(); });
    document.addEventListener('focusout', e => {
      if(!field || !field.isConnected || isField(e.relatedTarget)) return;
      at = scroller(field).scrollTop;
      if(press) late = setTimeout(leave, 0); else leave();
    }, true);

    // Пока печатают, страница может перерисовать подвал или показать новый: ему тоже стоять над клавиатурой.
    let eye = null, look = 0, was = '';
    function mark(){
      const short = full - high; let text = '';
      const add = el => {
        if(el === plans.sc) return;
        const r = el.getBoundingClientRect();
        if(!r.width || !r.height) return;
        if(riders.has(el)) text += '•' + Math.round(r.height);
        else if(r.bottom > short + 1){ text += el.tagName + Math.round(r.top); for(const c of el.children) add(c); }
      };
      plans.from.forEach(add);
      return text;
    }
    function watch(p){
      if(eye) eye.disconnect();
      eye = null;
      if(!p || !holds) return;
      eye = new MutationObserver(() => {
        if(!look) look = requestAnimationFrame(() => {
          look = 0;
          if(!eye || !raised || !field.isConnected) return;
          const now = mark();
          if(was && now !== was){ const p = ready(field, high); if(p) pad(p); }
          was = mark();
        });
      });
      was = '';
      eye.observe(p.from[0], {childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'hidden', 'style']});
    }

    // ── запасной путь: страница стала короче или вернула рост ──
    // Класс ставим сразу: остальные мерят уже готовое. А сами мерим после всех, тем же кадром.
    window.addEventListener('resize', () => {
      const now = window.innerHeight, before = cut;
      if(now > full || !high && !cut && !cur) full = now;
      cut = full - now > 80 ? full - now : 0;
      if(cut === before) return;
      ours = !!(cut && (cur || before && ours));
      const sc = cut && field && field.isConnected ? scroller(field) : null, on = ways.find(w => w.sc === sc), y = on ? on.to : sc && sc.scrollTop;
      ways = [];
      apply();
      requestAnimationFrame(() => { if(cut) short(sc, y); else tall(); });
    });
    function short(sc, y){
      unpad(); lay();
      if(sc){ stretch(sc, y); put(sc, y); }
      paint();
      setTimeout(reveal, 60);
    }
    function tall(){
      if(!high && !move) return clear();                                   // клавиатуры уже и след простыл: кадр опоздал
      unpad(); lay();
      const p = plan(high || seen.last);
      if(p) sign(p);
      keep(at);
      if(!high) sink();
    }
    // Скруглённые углы клавиатуры: под ними цвет низа страницы.
    function paint(){
      for(let el = document.elementFromPoint(3, window.innerHeight - 3); el; el = el.parentElement){
        const c = getComputedStyle(el).backgroundColor.match(/[\d.]+/g);
        if(c && (c.length < 4 || +c[3] > .95)) return app.send('kb', {under: c.slice(0, 3).map(Number)});
      }
    }
    app.send('kb', {forms: true});
    return {
      short: () => ours,
      // Палец лёг на поле: клавиатура поедет через мгновение, подписи к тому времени должны стоять.
      touch(el){
        if(high || cut) return;
        ready(el);
        clearTimeout(idle);
        idle = setTimeout(() => { if(!cur) clear(); }, 1500);              // повели пальцем мимо — клавиатуры не будет
      },
      focus(){
        if(cut){ field = cur; setTimeout(reveal, 60); return; }
        const p = ready(cur);
        if(!high || move || !p) return;                                    // клавиатура уже стоит, сменилось поле
        if(holds) raise(high);
        aim(page, 0);                                                      // клавиатура может сменить рост, лента за ней не едет
        pad(p);
        ways = [];
        p.sc.scrollTo({top: p.to, behavior: 'smooth'});
        rest = setTimeout(home, 450);
      },
    };
  }
  if(app && app.caps && app.caps.includes('kb')) ride = riding();

  window.AMBAR_KB = {height: kbHeight, reveal, current: () => cur};
})();
