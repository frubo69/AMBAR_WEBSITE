/* Заявка магазину у оператора — полный инструмент правки.
 *
 * Владелец, 21 сен 2026: «могут ли операторы увидеть эту заявку и
 * отредактировать её». 12 дек 2026: «мне надо чтобы у них в руках теперь был
 * полноценный инструмент … с утра, когда смена закрывается, старший еще спит,
 * операторы должны видеть заявку, которая поступает на барракуду, и
 * редактировать ее, добавлять/отбавлять товар, редактировать их количество,
 * иметь возможность предложить не везти на определенные районы … нажал
 * оператор, что везти на тиком не надо, тогда в стар заявка редактируется уже
 * с этим условием, хотя старший может и вернуть любой район обратно».
 *
 * Сверху плитки: «Все» и пять районов с числом единиц. «Все» — позиции заявки
 * строками, строка раскрывается в клетки районов; район — его позиции со
 * счётчиком прямо в строке и кнопкой «Не везём сюда» (у выключенного —
 * «Вернуть в заявку»). Поиск идёт по всему каталогу. «Добавить позицию»
 * показывает то, чего в заявке нет, — по категориям; число больше нуля кладёт
 * позицию в заявку. «Убрать из заявки» обнуляет позицию во всех районах.
 *
 * Клетки и выключенные районы — те же, что в STAR: старший видит правку и
 * снятый район у себя и может вернуть. Правка уходит сама, пачкой после паузы;
 * на экране меняются только та строка и итоги, список не перерисовывается и
 * не прыгает. Чужие правки подтягиваются раз в 20 с.
 *
 * Править можно заявку, по которой закупают сегодня. Вчерашняя отработана: до
 * закрытия смены окно говорит «Заявка ещё не собрана» и само покажет новую,
 * когда та соберётся. В тест-режиме заявка только видна.
 *
 * Заявка открывается по районам (владелец, 12 дек 2026: «один район закрыл
 * кто-то … открывай тогда заявку хотя бы частично на теком, чтобы оператор с
 * текома уже мог редактировать свою часть … чтобы не ждать, пока последний
 * район закроет смену … чтобы каждый отвечал за свой район»): район закрыл
 * смену — его часть уже в окне и правится, остальные плитки говорят «смена
 * идёт» и не нажимаются. Правит район тот, чей он (сервер присылает can —
 * свои районы с открытой частью; старший оператор — все): у своих счётчики и
 * «Не везём сюда», чужой район виден числами. Окно открывается на своём
 * районе. Строки района стоят по расчёту этого района и пронумерованы по
 * порядку: итог всей заявки меняется с каждым закрывшимся районом, и список,
 * стоящий по нему, перемешивался бы под рукой.
 *
 * Согласование (владелец, 12 дек 2026: в STAR «на каждом районе по отдельности
 * … должно будет писать — согласовали ли они эту заявку или редактировали —
 * согласовали значит оставили ровно в том виде как она была сформирована
 * ботом, отредактировали значит вносили изменения; если еще не редактировали
 * или не согласовывали тоже должно показывать»). В своём районе рядом с
 * «Добавить позицию» стоит «Согласовать»: оператор оставляет часть района как
 * она собрана. Нажатая кнопка — «Согласовано», второе нажатие согласование
 * снимает. Поправил хоть одну позицию — часть «отредактирована», кнопки нет;
 * вернул расчёт — можно согласовать. Под названием района — его состояние с
 * именем и временем; у чужого района оно тоже видно.
 *
 * Чего здесь нет намеренно: отправки в магазин и загрузки того, что магазин
 * прислал в ответ, — это работа старшего.
 *
 * Отдельным файлом, как norms.js: окно приносит свою разметку и стили (.ozv-*).
 */
(function(){
  // pend — неушедшие правки «позиция|район» → число, pday — день заявки, в
  // которую они идут: очередь переживает закрытие и повторное открытие окна, а
  // S.d при открытии обнуляется.
  const S = {d: null, err: '', sel: 'all', q: '', add: false, addIds: null, open: '',
             pend: {}, pday: '', timer: null, busy: false, tog: false, poll: null, note: '', noteT: null,
             first: false,
             // touch — районы, которые правили в этом окне после последнего
             // чтения заявки (район → время): их состояние до ответа сервера
             // подписано своим именем; footH — что стоит в подвале.
             touch: {}, footH: null};
  const $ = id => document.getElementById(id);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g,
    c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
  const me = () => { try{ return curOp || ''; }catch(e){ return ''; } };
  const tap = k => { try{ window.haptic(k || 'light'); }catch(e){} };
  const say = (t, c) => { try{ window.toast(t, c); }catch(e){} };
  const api = (path, opts) => window.opApi.opFetch(path, opts);
  // Заявка — в целых единицах: полкоробки пива магазин не отгружает. Ниже
  // нуля — ноль: «−» у пустой клетки её не трогает.
  const int = v => { const n = parseFloat(String(v).replace(',', '.').replace(/[^\d.\-]/g, ''));
    return Math.max(0, Math.min(9999, Math.round(n || 0))); };
  const q = v => { v = Math.round((+v || 0) * 2) / 2;
    const [a, b] = String(v).split('.');
    return a.replace(/\B(?=(\d{3})+(?!\d))/g, ' ') + (b ? ',' + b : ''); };
  const plural = (n, a, b, c) => { n = Math.abs(Math.round(n)) % 100;
    if(n > 10 && n < 20) return c;
    n %= 10; return n === 1 ? a : (n > 1 && n < 5) ? b : c; };
  const MON = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля',
               'августа', 'сентября', 'октября', 'ноября', 'декабря'];
  const dayName = iso => { const d = new Date(String(iso || '') + 'T12:00:00');
    return isNaN(d) ? String(iso || '') : `${d.getDate()} ${MON[d.getMonth()]}`; };
  // Время с сервера — UTC, часто без пояса и с микросекундами (их режем до
  // тысячных: не всякий браузер разбирает шесть знаков); на экране — Дубай.
  const hm = iso => { if(!iso) return '';
    const t = String(iso).trim().replace(' ', 'T').replace(/(\.\d{3})\d+/, '$1');
    const d = new Date(/[zZ]$|[+-]\d\d:?\d\d$/.test(t) ? t : t + 'Z');
    if(isNaN(d)) return '';
    try{ return d.toLocaleTimeString('ru-RU', {hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Dubai'}); }
    catch(e){ return ''; } };
  const X = '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>';
  const FIND = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg>';
  const MINUS = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M6 12h12"/></svg>';
  const PLUS = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M6 12h12M12 6v12"/></svg>';
  const CHEV = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg>';
  const CHECK = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';
  // Порядок категорий — как на полке, в «Остатках» и в «Нормах».
  const CATS = ['Водка', 'Виски', 'Коньяк', 'Джин', 'Ром', 'Текила', 'Ликёр', 'Вермут', 'Арак',
                'Вино', 'Шампанское', 'Просекко', 'Пиво'];
  const SAVE_MS = 400;          // пачка правок уходит через эту паузу
  const POLL_MS = 20000;        // чужие правки подтягиваем сами

  function mount(){
    if($('ozvOv')) return;
    const css = document.createElement('style');
    css.textContent = `
.ozv-sheet{width:min(720px,100%);height:min(92vh,92dvh);display:flex;flex-direction:column;padding:18px 16px 0;overflow:hidden;color:var(--text)}
.ozv-hd{display:flex;align-items:center;gap:10px;margin-bottom:12px;flex-shrink:0}
.ozv-hd b{flex:1;min-width:0;font-family:'Space Grotesk',sans-serif;font-size:17px;font-weight:700;letter-spacing:.06em;text-transform:uppercase}
.ozv-hd i{display:block;min-height:16px;font-style:normal;font-size:12.5px;color:var(--sub);font-weight:500;letter-spacing:0;text-transform:none;margin-top:2px}
.ozv-hd i u{text-decoration:none;color:var(--gold2)}
.ozv-hd i u.bad{color:var(--dn)}
.ozv-strip{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:6px;flex-shrink:0}
.ozv-d{display:flex;flex-direction:column;align-items:center;gap:3px;padding:9px 2px;border-radius:13px;background:var(--card);border:1px solid var(--border3);color:var(--text);font-family:inherit;min-width:0;cursor:pointer}
.ozv-d.on{background:var(--gold-soft);border-color:rgba(201,169,110,.55)}
.ozv-d.mine .ozv-dc{color:var(--gold2)}
.ozv-dc{font-family:'Space Grotesk',sans-serif;font-size:12px;font-weight:700;color:var(--sub);max-width:100%;text-align:center;line-height:1.25}
.ozv-dc i{font-style:normal;display:inline-block;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;vertical-align:bottom}
.ozv-dc i::before{content:'('}
.ozv-dc i::after{content:')'}
.ozv-dn{margin-top:auto;font-family:'Space Grotesk',sans-serif;font-size:16px;font-weight:700;white-space:nowrap}
.ozv-d.off .ozv-dn{font-family:inherit;font-size:11px;font-weight:700;color:var(--dn);line-height:20px}
.ozv-d.wait{cursor:default}
.ozv-d.wait .ozv-dc{color:var(--sub);opacity:.6}
.ozv-d.mine.wait .ozv-dc{color:var(--gold2)}
.ozv-d.wait .ozv-dn{font-family:inherit;font-size:11px;font-weight:600;color:var(--sub);line-height:20px;opacity:.75}
.ozv-bar{display:flex;align-items:center;gap:8px;margin:10px 0 0;flex-shrink:0}
.ozv-q{flex:1;min-width:0;display:flex;align-items:center;gap:8px;height:40px;padding:0 12px;border-radius:12px;background:var(--card);border:1px solid var(--border3);color:var(--sub)}
.ozv-q input{flex:1;min-width:0;background:none;border:0;outline:0;color:var(--text);font-family:inherit;font-size:14px;padding:0}
.ozv-db{display:flex;flex-wrap:wrap;align-items:center;gap:3px 12px;margin:10px 0 0;padding:10px 10px 10px 14px;border-radius:14px;background:var(--card);border:1px solid var(--border3);flex-shrink:0}
.ozv-db.off{border-color:rgba(224,85,85,.4)}
.ozv-dbt{flex:1;min-width:0}
.ozv-dbt b{display:block;font-family:'Space Grotesk',sans-serif;font-size:14px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ozv-dbt i{display:block;font-style:normal;font-size:12px;color:var(--sub);margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ozv-db.off .ozv-dbt i{color:var(--dn)}
/* Состояние части района: согласована — зелёным, отредактирована — золотом,
   не согласована — как подпись. Своей строкой во всю ширину полосы, под
   названием и кнопкой: рядом с «Не везём сюда» имя и время на телефоне не
   вставали (при ширине 320 время уходило под многоточие). */
.ozv-db em{flex:0 0 100%;min-width:0;font-style:normal;font-size:12px;font-weight:700;color:var(--sub);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ozv-db em:empty{display:none}
.ozv-db em.ok{color:var(--up)}
.ozv-db em.ed{color:var(--gold2)}
.ozv-btn{height:44px;padding:0 16px;border-radius:13px;border:1px solid var(--border3);background:var(--card3);color:var(--text);font-family:inherit;font-size:14px;font-weight:700;display:flex;align-items:center;justify-content:center;gap:7px;cursor:pointer;white-space:nowrap;flex-shrink:0}
.ozv-btn.go{border:0;background:linear-gradient(90deg,#E8C98A,#C9A96E);color:#1a1408}
.ozv-btn.done{border:0;background:var(--up);color:#0c1a12}
.ozv-btn:active{transform:scale(.98)}
.ozv-btn:disabled{opacity:.45}
.ozv-body{flex:1;min-height:0;overflow:auto;margin:10px -16px 0;padding:0 16px 14px;-webkit-overflow-scrolling:touch}
.ozv-cat{padding:16px 2px 7px;border-bottom:1px solid rgba(201,169,110,.3);font-family:'Space Grotesk',sans-serif;font-size:12px;font-weight:700;color:var(--gold2);letter-spacing:.07em;text-transform:uppercase}
.ozv-cat:first-child{padding-top:6px}
.ozv-r,.ozv-ah{display:flex;align-items:center;gap:10px;min-height:58px;padding:9px 2px}
.ozv-r,.ozv-a{border-bottom:1px solid var(--border3)}
.ozv-ah{width:100%;border:0;background:none;color:var(--text);font-family:inherit;text-align:left;cursor:pointer}
.ozv-r > s,.ozv-ah > s{flex:0 0 22px;text-decoration:none;text-align:right;color:var(--sub);font-family:'Space Grotesk',sans-serif;font-size:11.5px;font-weight:600}
.ozv-img{flex:0 0 auto;width:32px;height:32px;border-radius:9px;overflow:hidden;background:var(--card2);border:1px solid var(--border2)}
.ozv-img img{width:100%;height:100%;object-fit:cover;display:block}
.ozv-b{flex:1;min-width:0}
.ozv-b b{display:block;font-size:13.5px;font-weight:500;line-height:1.25}
.ozv-b i{display:block;font-style:normal;font-size:11.5px;color:var(--sub);margin-top:3px;line-height:1.3}
.ozv-b i:empty{display:none}
.ozv-b i u{text-decoration:none;color:var(--gold2)}
.ozv-v{min-width:44px;text-align:right;font-family:'Space Grotesk',sans-serif;font-size:17px;font-weight:700;padding-right:4px;flex-shrink:0}
.ozv-ch{display:flex;color:var(--sub);flex-shrink:0;transition:transform .18s var(--e1)}
.ozv-a.open .ozv-ch{transform:rotate(90deg)}
.ozv-st{display:flex;align-items:center;gap:4px;flex-shrink:0}
.ozv-st button{width:40px;height:40px;border-radius:12px;border:1px solid var(--border3);background:var(--card2);color:var(--text);font-family:inherit;padding:0;cursor:pointer;display:flex;align-items:center;justify-content:center}
.ozv-st button:active{transform:scale(.94);background:var(--card3)}
.ozv-st input{width:56px;height:40px;padding:0;text-align:center;border:1px solid var(--border3);border-radius:12px;background:var(--card);color:var(--text);font-family:'Space Grotesk',sans-serif;font-size:17px;font-weight:700;outline:0;-webkit-appearance:none;appearance:none}
.ozv-st input:focus{border-color:rgba(201,169,110,.55)}
.ozv-st.ed input{color:var(--gold2)}
.ozv-r.z .ozv-st input,.ozv-r.z .ozv-v,.ozv-a.z .ozv-ah .ozv-v,.ozv-c.z .ozv-st input{color:var(--sub)}
.ozv-r.z .ozv-b b,.ozv-a.z .ozv-ah .ozv-b b{color:var(--sub)}
.ozv-a.ed .ozv-ah .ozv-v{color:var(--gold2)}
.ozv-r.crit .ozv-b b,.ozv-a.crit .ozv-ah .ozv-b b,.ozv-c.crit .ozv-cn b{color:var(--dn)}
.ozv-p{padding:0 2px 12px 34px}
.ozv-c{display:flex;align-items:center;gap:10px;min-height:52px;padding:6px 0;border-top:1px solid var(--border2)}
.ozv-cn{flex:1;min-width:0;font-size:13px;color:var(--text);line-height:1.25}
.ozv-cn b{font-family:'Space Grotesk',sans-serif;font-weight:700;color:var(--gold2);margin-right:6px}
.ozv-cn i{display:block;font-style:normal;font-size:11.5px;color:var(--sub);margin-top:2px}
.ozv-c.off .ozv-cn i{color:var(--dn)}
.ozv-c.off .ozv-v,.ozv-c.wait .ozv-v{color:var(--sub)}
.ozv-c.wait .ozv-cn{color:var(--sub)}
.ozv-c.wait .ozv-cn b{color:var(--sub)}
.ozv-acts{display:flex;gap:8px;margin-top:10px}
.ozv-acts:empty{display:none}
.ozv-acts .ozv-btn{flex:1;min-width:0;padding:0 8px}
/* В светлой теме --card3 совпадает с фоном окна: кнопка выходила одним контуром.
   Там она белая, как плитки и поле поиска на этом же окне. */
body.light .ozv-acts .ozv-btn{background:var(--card)}
.ozv-ft{flex-shrink:0;margin:0 -16px;padding:10px 16px calc(14px + var(--safe-bottom,0px));border-top:1px solid var(--border3);background:var(--bg3);display:flex;gap:8px}
.ozv-ft:empty{display:none}
/* Две кнопки подвала — ровно одной ширины: рамка в размер не идёт (у золотой
   её нет вовсе), контур второй кнопки — внутренней тенью. */
.ozv-ft .ozv-btn{flex:1;min-width:0;height:48px;font-size:14.5px;border-radius:14px;border:0}
.ozv-ft .ozv-btn:not(.go):not(.done){box-shadow:inset 0 0 0 1px var(--border3)}
/* Вторая кнопка подвала в светлой теме — белая: --card3 там совпадает с подвалом. */
body.light .ozv-ft .ozv-btn:not(.go):not(.done){background:var(--card)}
.ozv-empty{padding:40px 10px;text-align:center;color:var(--sub);font-size:13.5px}
.ozv-wait{display:flex;align-items:center;justify-content:center;min-height:60%;padding:40px 16px;text-align:center}
.ozv-wait b{font-family:'Space Grotesk',sans-serif;font-size:17px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--sub)}
.ozv-sk{height:44px;border-radius:10px;background:var(--card);margin-top:8px;opacity:.6}
/* Клавиатура (vendor/ambar-kb.js): под списком воздух, чтобы и последнюю строку
   можно было поднять к середине; где клавиатура ложится поверх страницы, а не
   сжимает её, окно кончается над ней, а подвал с кнопкой уходит. */
html.kb .ozv-body{padding-bottom:40vh}
html.kb .ozv-ft{display:none}
html.kb-up #ozvOv{bottom:var(--kb,0px)}
html.kb-up .ozv-sheet{height:auto;max-height:100%;align-self:stretch}
html.kb-up .ozv-body{padding-bottom:calc((100vh - var(--kb,0px)) * .4)}
@media(max-width:520px){
  #ozvOv{padding:0;align-items:stretch;overflow:hidden}
  .ozv-sheet{width:100%;height:auto;max-height:none;margin:0;padding:calc(var(--safe-top) + 14px) 12px 0;border:0;border-radius:0;box-shadow:none}
  .ozv-body{margin:10px -12px 0;padding:0 12px 14px}
  .ozv-ft{margin:0 -12px;padding:10px 12px calc(14px + var(--safe-bottom,0px))}
  .ozv-strip{gap:4px}
  .ozv-dn{font-size:14.5px}
  .ozv-d.off .ozv-dn{font-size:9.5px;letter-spacing:-.02em}
  /* «смена идёт» в плитку шириной 52 px одной строкой не встаёт — в две */
  .ozv-d.wait .ozv-dn{font-size:9.5px;letter-spacing:-.02em;white-space:normal;line-height:10px;text-align:center;padding:0 1px}
  .ozv-dc i{display:block;font-size:9.5px;font-weight:600;letter-spacing:-.03em;white-space:normal;line-height:1.15;overflow:visible}
  .ozv-dc i::before,.ozv-dc i::after{content:none}
  .ozv-r,.ozv-ah{gap:8px}
  .ozv-st button{width:38px;height:38px}
  .ozv-st input{width:48px;height:38px;font-size:16px}
  .ozv-p{padding-left:6px}
  .ozv-db{gap:3px 8px;padding-left:12px}
  /* «не везём · оператор Имя · 06:31» рядом с кнопкой в строку не встаёт — в две, время не режем */
  .ozv-db.off .ozv-dbt i{white-space:normal;overflow:visible;line-height:1.3}
  .ozv-btn{padding:0 12px;font-size:13.5px}
  /* две кнопки подвала на телефоне: «Добавить позицию» и «Согласовать» поровну */
  .ozv-ft .ozv-btn{padding:0 8px;font-size:13.5px}
}`;
    document.head.appendChild(css);
    const ov = document.createElement('div');
    ov.className = 'ov'; ov.id = 'ozvOv';
    ov.addEventListener('click', e => { if(e.target === ov) close(); });
    ov.innerHTML = `<div class="sheet ozv-sheet">
      <div class="ozv-hd"><b>Заявка магазину<i id="ozvSub"></i></b>
        <button class="oc-x" onclick="opOrd.close()" aria-label="Закрыть">${X}</button></div>
      <div id="ozvTop"></div>
      <div class="ozv-body" id="ozvBody"></div>
      <div class="ozv-ft" id="ozvFt"></div></div>`;
    document.body.appendChild(ov);
  }

  // ── что лежит в заявке ───────────────────────────────────────────────────
  const shown = () => { const o = $('ozvOv'); return !!o && o.classList.contains('show'); };
  const rowsAll = () => (S.d && (S.d.all_rows || S.d.rows)) || [];
  const dists = () => (S.d && S.d.districts) || [];
  const dist = id => dists().find(x => x.id === id);
  const isOff = id => !!(dist(id) || {}).off;
  const cell = (r, id) => (r.cells || {})[id] || {};
  const row = pid => rowsAll().find(r => r.id === pid);
  const can = () => !!S.d && !S.d.wait && S.d.can_edit !== false;
  // Смена района ещё идёт — его части в заявке нет (заявка собирается по
  // районам). Свой ли район и открыта ли его часть — говорит сервер (can);
  // прежний сервер этого поля не знал — тогда правятся все, как раньше.
  const isWait = id => !!(dist(id) || {}).wait;
  const canD = id => can() && !isWait(id) && (!Array.isArray(S.d.can) || S.d.can.indexOf(id) >= 0);
  const canAny = () => can() && dists().some(x => canD(x.id));
  // Сколько районов закрыли смену, пока заявка собирается: [закрыто, всего].
  const parts = () => { const p = S.d && S.d.parts;
    return p ? [(p.ready || []).length, (p.ready || []).length + (p.wait || []).length] : null; };
  // Итог района и заявки — по тем же клеткам, что на экране; выключенный
  // район в итог не идёт (сервер держит в его клетках ноль).
  const total = id => rowsAll().reduce((a, r) => a + (id === 'all' ? (+r.need_total || 0) : (+cell(r, id).need || 0)), 0);
  const count = id => rowsAll().filter(r => (id === 'all' ? +r.need_total : +cell(r, id).need) > 0).length;
  // Что клетка выключенного района вернёт в заявку вместе с районом: ручное
  // число (fix), а где руками не правили — расчёт. В самой клетке у такого
  // района ноль.
  const back = c => c.fix != null ? (+c.fix || 0) : (+c.calc || 0);
  // Стоит ли позиция в выбранном виде. У выключенного района показываем то,
  // от чего отказались, — то, что вернётся с ним.
  const inOrder = r => S.sel === 'all' ? (+r.need_total || 0) > 0
    : (isOff(S.sel) ? back(cell(r, S.sel)) : (+cell(r, S.sel).need || 0)) > 0;
  // Строки района стоят по расчёту ЭТОГО района (что больше просит — выше), а
  // не по итогу всей заявки, как «Все». Итог заявки меняется с каждым
  // закрывшимся районом и с каждой чужой правкой — список под рукой оператора
  // перемешивался бы; расчёт района не зависит ни от чужих районов, ни от
  // своих же правок. Добавленное руками (расчёта нет) — в конце, по названию.
  const byDist = (a, b) => ((+cell(b, S.sel).calc || 0) - (+cell(a, S.sel).calc || 0))
    || String(a.name || '').localeCompare(String(b.name || ''), 'ru');
  const distRows = () => rowsAll().filter(inOrder).sort(byDist);
  // Что оператор сделал со своей частью заявки: согласовал (оставил как
  // собрана), отредактировал или ещё не трогал. Считает сервер (review у
  // района); после своих нажатий, пока ответа нет, — по клеткам: правка
  // оператора (op) сильнее согласования, вернули расчёт — согласование, если
  // оно было, снова в силе. Прежний сервер состояния не присылает — null.
  const opN = id => rowsAll().reduce((a, r) => a + (cell(r, id).op ? 1 : 0), 0);
  function rev(x){
    const r = x && !x.wait ? x.review : null;
    if(!r) return null;
    if(opN(x.id) || (x.off && (x.off_by || {}).op)){
      const t = S.touch[x.id], o = x.op_edit || {};
      return t ? {state: 'edited', by: me(), at: t}
        : r.state === 'edited' ? {state: 'edited', by: r.by, at: r.at}
        : {state: 'edited', by: o.by || '', at: o.at || ''};
    }
    return r.ok ? {state: 'agreed', by: r.ok.by, at: r.ok.at} : {state: 'none', by: '', at: ''};
  }
  const REV = {agreed: ['согласована', 'ok'], edited: ['отредактирована', 'ed'], none: ['не согласована', '']};
  // [подпись под названием района, её класс]; у выключенного района её нет —
  // там написано, кто и когда его выключил.
  function revLine(x){
    const r = x && !x.off ? rev(x) : null;
    if(!r) return ['', ''];
    return [[REV[r.state][0]].concat(r.state === 'none' ? [] : [r.by, hm(r.at)]).filter(Boolean).join(' · '),
            REV[r.state][1]];
  }
  const typing = () => { const a = document.activeElement;
    return !!a && a.tagName === 'INPUT' && !!a.closest && !!a.closest('#ozvBody'); };

  function paintSub(){
    const el = $('ozvSub'); if(!el) return;
    const d = S.d;
    if(!d){ el.textContent = S.err ? '' : 'загрузка…'; return; }
    if(d.wait){ el.textContent = ''; return; }
    const n = count('all'), pt = parts();
    // Собирается по районам — вместо числа позиций говорим, сколько районов
    // уже закрылось: это и есть состояние заявки.
    el.innerHTML = `на ${esc(dayName(d.buy_day || d.day))} · ${pt ? `закрыты ${pt[0]} из ${pt[1]}`
        : `${n} ${plural(n, 'позиция', 'позиции', 'позиций')}`}`
      + (S.note ? ` · <u class="${S.note === 'не сохранилось' ? 'bad' : ''}">${esc(S.note)}</u>` : '');
  }
  function note(t, ms){
    S.note = t || ''; clearTimeout(S.noteT);
    if(t && ms) S.noteT = setTimeout(() => { S.note = ''; paintSub(); }, ms);
    paintSub();
  }

  // ── плитки районов и полоса выбранного района ────────────────────────────
  // Район, чья смена ещё идёт, — без числа и не нажимается: заявки по нему нет.
  const tileVal = id => id === 'all' ? q(total(id)) : isWait(id) ? 'смена идёт'
    : isOff(id) ? 'не везём' : q(total(id));
  function paintStrip(){
    const box = $('ozvStrip'); if(!box) return;
    const mine = new Set(S.d.mine || []);
    const tile = (id, code, name, off, wait) =>
      `<button class="ozv-d${S.sel === id ? ' on' : ''}${mine.has(id) ? ' mine' : ''}${wait ? ' wait' : off ? ' off' : ''}"
          onclick="opOrd.pick('${esc(id)}')" aria-label="${esc(name || code)}"${wait ? ' disabled' : ''}>
        <span class="ozv-dc">${esc(code)}${name && name !== code ? `<i>${esc(name)}</i>` : ''}</span><span class="ozv-dn" id="ozvT-${esc(id)}">${tileVal(id)}</span></button>`;
    box.innerHTML = tile('all', 'Все', '', false, false)
      + dists().map(x => tile(x.id, x.code || x.id, x.name, x.off, !!x.wait)).join('');
  }
  // Под названием района — сколько в нём заявлено; у выключенного — кто и
  // когда его выключил: оператор по имени, старший просто временем.
  // У чужого района — чей он: оператор, который за него отвечает.
  function barSub(x){
    if(x.wait) return 'смена идёт';
    if(!x.off){ const k = count(x.id);
      return `${q(total(x.id))} ед · ${k} ${plural(k, 'позиция', 'позиции', 'позиций')}`
        + ((S.d.mine || []).indexOf(x.id) < 0 && x.operator ? ` · оператор ${x.operator}` : ''); }
    const by = x.off_by || {};
    return ['не везём', by.op ? ('оператор' + (by.by ? ' ' + by.by : '')) : (by.by || ''), hm(by.at)]
      .filter(Boolean).join(' · ');
  }
  function paintBar(){
    const box = $('ozvBar'); if(!box) return;
    const x = S.sel === 'all' ? null : dist(S.sel);
    if(!x){ box.innerHTML = ''; return; }
    const [rt, rc] = revLine(x);
    box.innerHTML = `<div class="ozv-db${x.off ? ' off' : ''}">
      <div class="ozv-dbt"><b>${esc(x.code || '')} · ${esc(x.name || x.id)}</b><i id="ozvBarSub">${esc(barSub(x))}</i></div>
      ${canD(x.id) ? `<button class="ozv-btn${x.off ? ' go' : ''}" id="ozvTog" onclick="opOrd.toggle()"${S.tog ? ' disabled' : ''}>${
        x.off ? 'Вернуть в заявку' : 'Не везём сюда'}</button>` : ''}<em id="ozvBarRev" class="${rc}">${esc(rt)}</em></div>`;
  }
  function paintTop(){
    const top = $('ozvTop');
    if(!S.d || S.d.wait){ top.innerHTML = ''; return; }
    // Поле поиска при перерисовке не пересобираем: вместе с ним ушёл бы курсор.
    if(!$('ozvQ')){
      top.innerHTML = `<div class="ozv-strip" id="ozvStrip"></div>
        <div class="ozv-bar"><label class="ozv-q">${FIND}<input id="ozvQ" type="text" placeholder="Найти позицию"
          autocomplete="off" oninput="opOrd.find(this.value)"></label></div>
        <div id="ozvBar"></div>`;
      $('ozvQ').value = S.q;
    }
    paintStrip(); paintBar();
  }

  // ── строки ───────────────────────────────────────────────────────────────
  const img = r => `<span class="ozv-img"><img src="/products/${esc(r.id)}.webp" alt="" loading="lazy"
    onerror="this.style.visibility='hidden'"></span>`;
  const stepper = (pid, did, v, ed) => `<div class="ozv-st${ed ? ' ed' : ''}">
    <button onclick="opOrd.step('${esc(pid)}','${esc(did)}',-1)" aria-label="Меньше">${MINUS}</button>
    <input inputmode="numeric" autocomplete="off" value="${q(v)}" aria-label="Количество"
      onfocus="this.select()" onchange="opOrd.type('${esc(pid)}','${esc(did)}',this)">
    <button onclick="opOrd.step('${esc(pid)}','${esc(did)}',1)" aria-label="Больше">${PLUS}</button></div>`;

  // Район: счётчик прямо в строке. «на полке N» — то же слово, что в «Нормах»;
  // у правленой клетки рядом расчёт программы — видно, от чего отступили.
  const metaD = r => { const c = cell(r, S.sel);
    return `на полке ${q(c.have || 0)}`
      + (c.edited && !isOff(S.sel) ? ` · <u>расчёт ${q(c.calc || 0)}</u>` : ''); };
  // У выключенного района строки тусклые: это то, от чего отказались.
  const clsD = r => { const c = cell(r, S.sel), off = isOff(S.sel);
    return 'ozv-r' + (off || !(+c.need || 0) ? ' z' : '') + (c.crit ? ' crit' : ''); };
  function rowD(r, num){
    const c = cell(r, S.sel), off = isOff(S.sel);
    return `<div class="${clsD(r)}" id="ozv-r-${esc(r.id)}">
      <s>${num || ''}</s>${img(r)}
      <div class="ozv-b"><b>${esc(r.name)}</b><i>${metaD(r)}</i></div>
      ${canD(S.sel) && !off ? stepper(r.id, S.sel, c.need || 0, c.edited)
                            : `<span class="ozv-v">${q(off ? back(c) : c.need)}</span>`}
    </div>`;
  }

  // «Все»: строка — позиция с итогом и кодами районов, раскрывается в клетки.
  const codes = r => [dists().filter(x => (+cell(r, x.id).need || 0) > 0)
      .map(x => `${x.code || x.id} · ${q(cell(r, x.id).need)}`).join(' / '),
    r.edited ? 'изменено' : ''].filter(Boolean).join(' · ');
  const cellMeta = (x, c) => x.wait ? 'смена идёт' : x.off ? 'не везём'
    : c.edited ? `расчёт ${q(c.calc || 0)}` : `на полке ${q(c.have || 0)}`;
  const clsA = r => 'ozv-a' + (S.open === r.id ? ' open' : '') + ((+r.need_total || 0) ? '' : ' z')
    + (r.edited ? ' ed' : '') + (r.crit ? ' crit' : '');
  // Что станет с итогом позиции после «Вернуть расчёт»: в своих районах —
  // расчёт программы, в чужих — что стоит сейчас (их правки не наши), район,
  // чья смена идёт, в заявке не участвует.
  const afterReset = r => dists().reduce((a, x) => { const c = cell(r, x.id);
    return a + (x.wait ? 0 : (canD(x.id) || x.off) ? (+c.calc || 0) : (+c.need || 0)); }, 0);
  // Две кнопки одного размера; каждая стоит, только когда ей есть что делать —
  // и только в своих районах. «Вернуть расчёт» — когда правлена своя клетка.
  // «Убрать из заявки» — когда позиция стоит только в своих районах: иначе она
  // осталась бы в заявке, и кнопка говорила бы неправду (свою клетку и так
  // обнуляют счётчиком).
  function acts(r){
    if(!canAny()) return '';
    const id = esc(r.id);
    const моя = dists().some(x => canD(x.id) && cell(r, x.id).edited);
    const стоит = dists().filter(x => (+cell(r, x.id).need || 0) > 0);
    return (моя ? `<button class="ozv-btn" onclick="opOrd.reset('${id}')">Вернуть расчёт · ${q(afterReset(r))}</button>` : '')
      + (стоит.length && стоит.every(x => canD(x.id))
          ? `<button class="ozv-btn" onclick="opOrd.drop('${id}')">Убрать из заявки</button>` : '');
  }
  function panel(r){
    return `<div class="ozv-p">${dists().map(x => { const c = cell(r, x.id);
      return `<div class="ozv-c${x.wait ? ' wait' : x.off ? ' off' : ''}${(+c.need || 0) ? '' : ' z'}${c.crit ? ' crit' : ''}" data-d="${esc(x.id)}">
        <span class="ozv-cn"><b>${esc(x.code || '')}</b>${esc(x.name || x.id)}<i>${esc(cellMeta(x, c))}</i></span>
        ${canD(x.id) && !x.off ? stepper(r.id, x.id, c.need || 0, c.edited)
                               : `<span class="ozv-v">${x.off || x.wait ? '—' : q(c.need || 0)}</span>`}</div>`; }).join('')}
      <div class="ozv-acts">${acts(r)}</div></div>`;
  }
  function rowA(r, num){
    const open = S.open === r.id;
    return `<div class="${clsA(r)}" id="ozv-r-${esc(r.id)}">
      <button class="ozv-ah" onclick="opOrd.row('${esc(r.id)}')" aria-expanded="${open ? 'true' : 'false'}">
        <s>${num || ''}</s>${img(r)}
        <span class="ozv-b"><b>${esc(r.name)}</b><i>${esc(codes(r))}</i></span>
        <span class="ozv-v">${q(r.need_total)}</span><span class="ozv-ch">${CHEV}</span></button>
      ${open ? panel(r) : ''}</div>`;
  }

  // Что в списке: поиск — весь каталог, сперва то, что уже в заявке; «Добавить
  // позицию» — то, чего в заявке не было, когда кнопку нажали (строка не
  // уходит из-под пальца, пока ей набирают число); иначе — сама заявка.
  function listRows(){
    const all = rowsAll(), needle = S.q.trim().toLowerCase();
    if(needle) return {mode: 'find', rows: all.filter(r => (r.name || '').toLowerCase().includes(needle))
      .sort((a, b) => inOrder(b) - inOrder(a))};
    if(S.add) return {mode: 'add', rows: all.filter(r => S.addIds && S.addIds.has(r.id))};
    return {mode: 'order', rows: S.sel === 'all' ? all.filter(inOrder) : distRows()};
  }
  const snapAdd = () => { S.addIds = new Set(rowsAll().filter(r => !inOrder(r)).map(r => r.id)); };

  function paintBody(){
    const box = $('ozvBody'); if(!box) return;
    const d = S.d;
    if(!d){
      box.innerHTML = S.err
        ? (window.loadFail ? window.loadFail('opOrdOpen()') : '<div class="ozv-empty">Не удалось загрузить</div>')
        : Array(9).fill('<div class="ozv-sk"></div>').join('');
      return;
    }
    if(d.wait){ box.innerHTML = '<div class="ozv-wait"><b>Заявка ещё не собрана</b></div>'; return; }
    // Выбранный район открыли заново — его часть заявки снова закрыта.
    if(S.sel !== 'all' && isWait(S.sel)){ box.innerHTML = '<div class="ozv-wait"><b>Смена идёт</b></div>'; return; }
    const L = listRows();
    if(!L.rows.length){
      box.innerHTML = `<div class="ozv-empty">${L.mode === 'find' ? 'Ничего не нашли'
        : L.mode === 'add' ? 'Весь каталог уже в заявке' : 'Позиций нет'}</div>`;
      return;
    }
    // Номер строки: во «Все» — место позиции в заявке, то же, что у старшего;
    // в районе — место в списке района.
    const num = {}; (S.sel === 'all' ? rowsAll() : distRows()).forEach((r, i) => { num[r.id] = i + 1; });
    const one = S.sel === 'all' ? rowA : rowD;
    if(L.mode !== 'add'){ box.innerHTML = L.rows.map(r => one(r, num[r.id])).join(''); return; }
    const groups = {};
    L.rows.forEach(r => (groups[r.cat || 'Прочее'] = groups[r.cat || 'Прочее'] || []).push(r));
    const order = Object.keys(groups).sort((a, b) =>
      (CATS.indexOf(a) < 0 ? 99 : CATS.indexOf(a)) - (CATS.indexOf(b) < 0 ? 99 : CATS.indexOf(b)));
    box.innerHTML = order.map(c => `<div class="ozv-cat">${esc(c)}</div>`
      + groups[c].sort((a, b) => String(a.name).localeCompare(String(b.name), 'ru'))
                 .map(r => one(r, num[r.id])).join('')).join('');
  }

  // Подвал: «Добавить позицию», в подборе — «Готово». У выключенного района
  // добавлять некуда; в чужом районе — не нам. В своём районе рядом —
  // «Согласовать»: оператор оставляет часть района как она собрана; нажатая
  // («Согласовано») снимает согласование. У части с правкой оператора второй
  // кнопки нет: она уже «отредактирована». Обе кнопки — одного размера.
  function footHtml(){
    if(S.sel === 'all' ? !canAny() : (!canD(S.sel) || isOff(S.sel))) return '';
    if(S.add) return '<button class="ozv-btn go" onclick="opOrd.add(false)">Готово</button>';
    const r = S.sel === 'all' ? null : rev(dist(S.sel));
    if(!r || r.state === 'edited')
      return `<button class="ozv-btn go" onclick="opOrd.add(true)">${PLUS}Добавить позицию</button>`;
    return '<button class="ozv-btn" onclick="opOrd.add(true)">Добавить позицию</button>'
      + (r.state === 'agreed'
        ? `<button class="ozv-btn done" id="ozvOk" aria-pressed="true" onclick="opOrd.agree()"${S.tog ? ' disabled' : ''}>${CHECK}Согласовано</button>`
        : `<button class="ozv-btn go" id="ozvOk" aria-pressed="false" onclick="opOrd.agree()"${S.tog ? ' disabled' : ''}>Согласовать</button>`);
  }
  // Подвал пересобираем, только когда он стал другим: его зовут и с каждым
  // нажатием по клетке (первая правка убирает «Согласовать»).
  function paintFoot(){
    const f = $('ozvFt'); if(!f) return;
    const h = footHtml();
    if(S.footH === h) return;
    S.footH = h; f.innerHTML = h;
  }

  function paint(){
    if(!$('ozvOv')) return;
    paintSub(); paintTop(); paintBody(); paintFoot();
  }

  // Чиним ровно одну строку и итоги: перерисовка всего списка ради одной
  // клетки съедала бы и палец, и прокрутку.
  function patch(r){
    const el = $('ozv-r-' + r.id);
    if(el && S.sel === 'all'){
      el.className = clsA(r);
      const v = el.querySelector('.ozv-ah .ozv-v'); if(v) v.textContent = q(r.need_total);
      const m = el.querySelector('.ozv-ah .ozv-b i'); if(m) m.textContent = codes(r);
      el.querySelectorAll('.ozv-c[data-d]').forEach(cl => {
        const x = dist(cl.dataset.d) || {}, c = cell(r, cl.dataset.d);
        cl.classList.toggle('z', !(+c.need || 0));
        const i = cl.querySelector('input');
        if(i && document.activeElement !== i) i.value = q(c.need || 0);
        const st = cl.querySelector('.ozv-st'); if(st) st.classList.toggle('ed', !!c.edited);
        const meta = cl.querySelector('.ozv-cn i'); if(meta) meta.textContent = cellMeta(x, c);
      });
      const a = el.querySelector('.ozv-acts'); if(a) a.innerHTML = acts(r);
    }else if(el){
      const c = cell(r, S.sel);
      el.className = clsD(r);
      const i = el.querySelector('.ozv-st input');
      if(i && document.activeElement !== i) i.value = q(c.need || 0);
      const st = el.querySelector('.ozv-st'); if(st) st.classList.toggle('ed', !!c.edited);
      const m = el.querySelector('.ozv-b i'); if(m) m.innerHTML = metaD(r);
    }
    paintTotals();
  }
  function paintTotals(){
    ['all'].concat(dists().map(x => x.id)).forEach(id => {
      const t = $('ozvT-' + id); if(t) t.textContent = tileVal(id); });
    const x = S.sel === 'all' ? null : dist(S.sel), b = $('ozvBarSub');
    if(x && b) b.textContent = barSub(x);
    const e = $('ozvBarRev');
    if(x && e){ const [rt, rc] = revLine(x); e.textContent = rt; e.className = rc; }
    paintFoot();
    paintSub();
  }

  // ── правка: сначала у себя, сервер узнаёт следом ─────────────────────────
  // Нажимают сериями, и ждать ответа на каждое нажатие нельзя.
  function recount(r){
    r.need_total = dists().reduce((a, x) => a + (x.off ? 0 : (+cell(r, x.id).need || 0)), 0);
    r.edited = Object.keys(r.cells || {}).some(k => r.cells[k].edited);
  }
  function set(pid, did, val){
    const r = row(pid); if(!r || !canD(did) || isOff(did) || !dist(did)) return;
    const c = (r.cells || (r.cells = {}))[did] || (r.cells[did] = {});
    val = int(val);
    if(val === (+c.need || 0)){ patch(r); return; }
    c.need = val; c.fix = val; c.edited = val !== (+c.calc || 0);
    // Число оператора, которое отступает от расчёта, — его правка: часть
    // района с этой минуты «отредактирована».
    c.op = c.edited; S.touch[did] = new Date().toISOString();
    recount(r);
    S.pend[pid + '|' + did] = val; S.pday = S.d.day;
    patch(r);
    note('сохраняю…');
    clearTimeout(S.timer);
    S.timer = setTimeout(flush, SAVE_MS);
  }
  function stepBy(pid, did, dir){
    const r = row(pid); if(!r) return;
    set(pid, did, (+cell(r, did).need || 0) + dir);
    tap('sel');
  }
  function type(pid, did, el){
    const r = row(pid); if(!r) return;
    if(!/\d/.test(String(el.value))){ el.value = q(cell(r, did).need || 0); return; }
    set(pid, did, el.value);
    el.value = q(cell(r, did).need || 0);
  }

  // Ответ сервера ложится поверх наших чисел — кроме клеток, которые успели
  // нажать ещё раз, пока запрос летел. Пометку критического остатка ответ
  // правки не несёт — оставляем ту, что пришла с заявкой.
  function sync(res){
    if(!res || !res.row) return;
    const cur = row(res.row.id); if(!cur) return;
    Object.keys(res.row.cells || {}).forEach(o => {
      if(S.pend[cur.id + '|' + o] !== undefined) return;
      const was = (cur.cells || (cur.cells = {}))[o] || {};
      cur.cells[o] = Object.assign({}, res.row.cells[o], was.crit ? {crit: was.crit} : {});
    });
    cur.calc_total = res.row.calc_total;
    recount(cur);
    patch(cur);
  }

  async function flush(){
    if(S.busy) return;
    const keys = Object.keys(S.pend);
    if(!keys.length) return;
    S.busy = true;
    let bad = false;
    for(const k of keys){
      if(!(k in S.pend)) continue;
      const val = S.pend[k], i = k.indexOf('|');
      try{
        const res = await api('/api/operator/stock/order/edit', {method: 'POST',
          body: {day: S.pday, id: k.slice(0, i), district: k.slice(i + 1), qty: String(val), as: me()}});
        if(S.pend[k] === val) delete S.pend[k];
        sync(res);
      }catch(e){ bad = true; break; }
    }
    S.busy = false;
    if(bad){
      // Что не ушло — не выдаём за сохранённое: показываем то, что на сервере.
      S.pend = {}; clearTimeout(S.timer);
      say('Заявка не сохранилась', 'err');
      await load(false, true);
      note('не сохранилось', 4000);
      return;
    }
    if(Object.keys(S.pend).length){ clearTimeout(S.timer); S.timer = setTimeout(flush, 80); return; }
    note('сохранено', 1800);
  }

  // Что не успело уйти — досылаем до следующего действия с сервером.
  async function drain(){
    clearTimeout(S.timer);
    for(let i = 0; i < 200 && (S.busy || Object.keys(S.pend).length); i++){
      if(S.busy) await new Promise(r => setTimeout(r, 50));
      else await flush();
    }
  }

  // «Убрать из заявки» — ноль во всех районах, и в выключенных тоже: вернут
  // район — позиция в него не вернётся. «Вернуть расчёт» всё возвращает.
  // У выключенного района гасим то, что вернулось бы с ним (back). Где не
  // вернулось бы ничего — ноль не шлём: в хронологии заявки не должно быть
  // правки района, которого никто не трогал.
  function drop(pid){
    const r = row(pid); if(!r || !canAny()) return;
    let n = 0;
    dists().forEach(x => {
      if(!canD(x.id)) return;                    // чужой район и район, чья смена идёт, не трогаем
      const c = (r.cells || (r.cells = {}))[x.id] || (r.cells[x.id] = {});
      if((x.off ? back(c) : (+c.need || 0)) <= 0) return;
      c.need = 0; c.fix = 0; c.edited = (+c.calc || 0) !== 0;
      c.op = c.edited; S.touch[x.id] = new Date().toISOString();
      S.pend[pid + '|' + x.id] = 0; n++;
    });
    if(!n) return;
    S.pday = S.d.day;
    recount(r); patch(r); tap('medium');
    note('сохраняю…');
    clearTimeout(S.timer);
    S.timer = setTimeout(flush, SAVE_MS);
  }

  // Сервер снимает правки позиции только в своих районах оператора.
  async function reset(pid){
    if(!canAny() || S.tog) return;
    const day = S.d.day;
    S.tog = true;
    Object.keys(S.pend).forEach(k => { if(k.startsWith(pid + '|')) delete S.pend[k]; });
    await drain();
    note('сохраняю…');
    let ok = true;
    try{ await api('/api/operator/stock/order/reset', {method: 'POST', body: {day, id: pid, as: me()}}); }
    catch(e){ ok = false; say('Заявка не сохранилась', 'err'); }
    S.tog = false;
    await load(false, true);
    note(ok ? 'сохранено' : 'не сохранилось', ok ? 1800 : 4000);
    if(ok) tap('medium');
  }

  // Район снимают и возвращают одной кнопкой; старший видит это у себя и
  // может вернуть. Последний район сервер снять не даст.
  async function toggle(){
    const x = S.sel === 'all' ? null : dist(S.sel);
    if(!x || !canD(x.id) || S.tog) return;
    const off = !x.off, day = S.d.day;
    S.tog = true; paintBar(); paintFoot();
    await drain();
    try{
      await api('/api/operator/stock/order/district', {method: 'POST',
        body: {day, district: x.id, off, as: me()}});
      say(off ? `${x.name || x.id} — не везём` : `${x.name || x.id} снова в заявке`, 'ok');
      tap('medium');
    }catch(e){
      const why = ((e && e.payload) || {}).error;
      say(why === 'last_district' ? 'Нельзя выключить все районы'
        : why === 'not_yours' ? 'Район не ваш'
        : why === 'shift_open' ? 'Смена района ещё идёт'
        : 'Не получилось — повторите', 'err');
    }
    S.tog = false;
    await load(false, true);
  }

  // «Согласовать» — оператор оставляет часть своего района как она собрана;
  // нажатая кнопка согласование снимает. Шлём само состояние («да» / «нет»),
  // а не «переключи». Часть с правкой сервер согласовать не даст.
  async function agree(){
    const x = S.sel === 'all' ? null : dist(S.sel), r = x ? rev(x) : null;
    if(!x || !r || !canD(x.id) || x.off || r.state === 'edited' || S.tog) return;
    const on = r.state !== 'agreed', day = S.d.day;
    S.tog = true; paintBar(); paintFoot();
    await drain();
    try{
      await api('/api/operator/stock/order/agree', {method: 'POST',
        body: {day, district: x.id, on, as: me()}});
      say(on ? `${x.name || x.id} — согласовано` : `${x.name || x.id} — согласование снято`, 'ok');
      tap('medium');
    }catch(e){
      const why = ((e && e.payload) || {}).error;
      say(why === 'edited' ? 'В районе есть правки'
        : why === 'district_off' ? 'Район снят с заявки'
        : why === 'not_yours' ? 'Район не ваш'
        : why === 'shift_open' ? 'Смена района ещё идёт'
        : 'Не получилось — повторите', 'err');
    }
    S.tog = false;
    await load(false, true);
  }

  // ── загрузка ─────────────────────────────────────────────────────────────
  const sig = d => JSON.stringify([d.day, !!d.wait, d.can_edit, d.mine, d.can || null,
    (d.districts || []).map(x => [x.id, !!x.off, (x.off_by || {}).at || '', !!x.wait,
                                  (x.review || {}).state || '', (x.review || {}).at || '']),
    (d.all_rows || []).map(r => [r.id, Object.keys(r.cells || {}).map(k =>
      [k, r.cells[k].need, r.cells[k].calc, r.cells[k].fix])])]);

  async function load(quiet, keep){
    let d;
    try{ d = await api('/api/operator/stock/order', {params: {as: me()}}); }
    catch(e){ if(!quiet || !S.d){ S.d = null; S.err = '1'; if(shown()) paint(); } return; }
    // Молча подменяем числа, только когда никто ничего не правит.
    if(quiet && (S.busy || S.tog || Object.keys(S.pend).length || typing())) return;
    const same = quiet && S.d && sig(S.d) === sig(d);
    const day = (S.d || {}).day;
    S.d = d; S.err = ''; S.touch = {};
    // Окно открывается на своём районе: районный оператор отвечает за свою
    // часть заявки, и счётчики должны быть под рукой сразу. Старший оператор
    // (все районы) начинает с общей заявки. Открыли раньше, чем закрылся
    // первый район («ещё не собрана»), — выбор делается, когда заявка появится.
    if(S.first && !d.wait){ S.first = false;
      const свои = Array.isArray(d.can) ? d.can : [];
      if(свои.length && (d.mine || []).length < dists().length) S.sel = свои[0]; }
    if(S.sel !== 'all' && !dist(S.sel)) S.sel = 'all';
    if(d.wait || d.day !== day){ S.add = false; S.addIds = null; S.open = ''; }
    if(d.wait && S.q){ S.q = ''; }
    if(S.sel !== 'all' && (isOff(S.sel) || !canD(S.sel))){ S.add = false; S.addIds = null; }
    if(S.sel === 'all' && !canAny()){ S.add = false; S.addIds = null; }
    if(!shown() || same) return;
    const b = $('ozvBody'), y = b ? b.scrollTop : 0;
    paint();
    if(b && (quiet || keep)) b.scrollTop = y;
  }

  // ── вход, выход, выбор ───────────────────────────────────────────────────
  async function open(){
    if(!me()){ try{ window.showOv('opOv'); }catch(e){} return; }
    mount();
    clearTimeout(S.noteT);
    Object.assign(S, {d: null, err: '', sel: 'all', q: '', add: false, addIds: null, open: '', note: '', first: true,
                      touch: {}, footH: null});
    $('ozvTop').innerHTML = '';
    paint(); $('ozvOv').classList.add('show'); tap('light');
    await drain();
    await load(false);
    if(S.poll) clearInterval(S.poll);
    S.poll = setInterval(() => { if(!document.hidden && shown()) load(true); }, POLL_MS);
  }
  function close(){
    // Набранное в поле и ещё не ушедшее — дописываем перед выходом.
    const a = document.activeElement;
    if(a && a.blur && a.closest && a.closest('#ozvBody')) a.blur();
    clearTimeout(S.timer); flush();
    const o = $('ozvOv'); if(o) o.classList.remove('show');
    if(S.poll){ clearInterval(S.poll); S.poll = null; }
  }
  function pick(id){
    if(S.sel === id || !S.d || S.d.wait) return;
    if(id !== 'all' && isWait(id)) return;         // смена района идёт — открывать нечего
    S.sel = id; S.open = '';
    if(id === 'all' ? !canAny() : (isOff(id) || !canD(id))){ S.add = false; S.addIds = null; }
    if(S.add) snapAdd();
    tap('sel'); paint();
    const b = $('ozvBody'); if(b) b.scrollTop = 0;
  }
  function find(v){
    S.q = String(v || ''); S.open = '';
    paintBody();
    const b = $('ozvBody'); if(b) b.scrollTop = 0;
  }
  // Раскрыть строку в «Все»: список собирается заново, но листается тот же
  // блок — человек остаётся там, где нажал.
  function openRow(pid){
    S.open = S.open === pid ? '' : pid;
    tap('sel');
    const b = $('ozvBody'), y = b ? b.scrollTop : 0;
    paintBody();
    if(b) b.scrollTop = y;
  }
  function add(on){
    if(S.sel === 'all' ? !canAny() : !canD(S.sel)) return;
    S.add = !!on; S.open = '';
    if(on) snapAdd(); else S.addIds = null;
    if(S.q){ S.q = ''; const i = $('ozvQ'); if(i) i.value = ''; }
    tap('light');
    paintBody(); paintFoot();
    const b = $('ozvBody'); if(b) b.scrollTop = 0;
  }

  window.opOrd = {open, close, pick, find, row: openRow, add, step: stepBy, type, reset, drop, toggle, agree};
  window.opOrdOpen = open;
  window.opOrdClose = close;
})();
