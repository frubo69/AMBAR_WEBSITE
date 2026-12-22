"""«Поменять наименование» в STAR → «Внести / удалить товар»: экран.

Владелец, 22 дек 2026: «во внести удалить товар ещё опцию поменять
наименование… чтобы когда я сканировал товар, он предлагал выбрать, что это на
самом деле за товар, и вносил под правильным наименованием… какой-то отдельной
кнопкой, а сканер вида того, который сейчас у нас новый… с логикой чисто замены
наименования», и следом: «она должна сразу менять позицию на складе».

Настоящий блок экрана из owner/index.html («Смена наименования (STAR)»), её SCAN,
api.js и сигналы сканера ревизии исполняются на стенде tools/aud_lens_stand.js:
камера, сеть, часы, звук и вибрация — по команде теста. Сервер здесь — полка
стенда с теми же ответами, что у настоящих ручек (их держит
tools/test_qr_relabel.py).

  А. Вход: кнопка раздела, один слой, шапка, «Смен пока нет», камера.
  Б. Скан: «Проверяю…» без слова, цвета и сигнала до ответа; затем «Что в
     бутылке?» — под чем записана, список без неё самой и без служебных.
  В. Поиск: название, объём («1 литр» = «1 ltr»), категория по-русски, метка;
     «Ничего не нашлось»; знаки в названии не ломают разметку.
  Г. «Проверить позицию» → «Сохранить»: пока ответа нет — ничего не нажать и
     не уйти; «Сохранено» с остатками обеих позиций; один запрос.
  Д. Пиво: код — полкоробки («−0,5», «+0,5»), значок коробки.
  Е. Остаток не изменился: «на складе не числилась», «наклейка на ревизии».
  Ж. Отказ на первом шаге: слово на карточке, «Склад не изменён»; нет ответа —
     «Повторить»; запрос висит — через 11 с оборван.
  З. Отказ при сохранении: «Не сохранено» и почему; «Сканировать заново».
  И. Ответ на сохранение не дошёл: «Статус не подтверждён», смена в счёт не
     идёт, выйти молча нельзя, проверка — тем же запросом.
  К. «Вернуть как было»: у итога, крестиком плашки, в её окне; отказ, нет
     ответа, повтор; пока возврат идёт — другое не нажать.
  Л. Камера: пока открыта панель или окно, другую бутылку не берёт; закрыли —
     берёт; ту же — только когда убрали и поднесли снова.
  М. «Назад» — ровно на шаг: окно → выбор → прицел → раздел; слово об итоге.
  Н. Камеру не дали; распознаватель не загрузился.
  О. Один слой, одна камера, свои слушатели сняты; раздел закрыли целиком;
     запросы — только каталог и три ручки смены.
  Р. Каталог грузится / не загрузился.
  Т. Звук выключен — сигнал только в руку; «меньше движения».
  У. Страница: кнопка в разделе, шаг назад и закрытие раздела, история, стили.
  Ф. Чуткость: каждую порчу ловит провал пункта.

    python3 tools/test_qr_relabel_page.py            (--без-порч — без «Ф»)
"""
import json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
СТРАНИЦА = os.environ.get("AMBAR_OWNER_PAGE") or os.path.join(ROOT, "owner", "index.html")
ТИХО = bool(os.environ.get("RELABEL_PAGE_QUIET"))
FAIL, ПУНКТОВ, СБОЙ = [], [0], []


def eq(имя, дали, ждём):
    ПУНКТОВ[0] += 1
    ок = дали == ждём
    if not ок:
        FAIL.append(имя)
    if not ТИХО:
        print(("  ok  " if ок else "  FAIL") + f" {имя}" + ("" if ок else f": {дали!r} ≠ {ждём!r}"), flush=True)


def шапка(t):
    if not ТИХО:
        print(t, flush=True)


# Стенд экрана: полка (район B4 «Четвёртый», остатки, коды), ответы трёх ручек и каталога,
# чем читать экран. Коды: w1…w3 — вино, b1 — пиво (полкоробки), v1 — водка, x1 убран,
# y1 списан, z1 продан, q1 — район не наш, u1 — не из реестра, n1 — на складе не
# числится, f1 — наклейка идущей ревизии, k1 — остаток обеих позиций не меняется.
СТЕНД = r"""
// Стенд экрана «Смена наименования»: настоящий блок страницы на стенде сканера.
const fs = require('fs');
module.exports = function({makeStand, ROOT, page}){
  const src = fs.readFileSync(page, 'utf8');
  const a = src.indexOf('\n// ── Смена наименования (STAR) ──'), z = src.indexOf('\n// ── /Смена наименования (STAR) ──');
  if(a < 0 || z < a) throw new Error('на странице нет блока «Смена наименования (STAR)»');
  const блок = src.slice(a, z);
  const fmt = (src.match(/\nfunction fmtQty\(n\)\{[^\n]*\n[^\n]*\}/) || [''])[0];
  const КАТАЛОГ = [
    {no: 1, id: 'p1', cat: 'Водка', name: 'Absolut 1 ltr'}, {no: 2, id: 'p2', cat: 'Водка', name: 'Absolut 0.7'},
    {no: 3, id: 'p13', cat: 'Виски', name: 'Chivas Regal 12Y 1 ltr'}, {no: 4, id: 'p31', cat: 'Пиво', name: 'Heineken 0.33 can'},
    {no: 5, id: 'p105', cat: 'Вино', name: 'Jacob Creek Shiraz 0.75'}, {no: 6, id: 'p50', cat: 'Шампанское', name: 'Moet <Brut> & Co 0.75'},
    {no: 7, id: '_x', cat: 'Служебное', name: 'Служебная позиция'},
    ...Array.from({length: 45}, (_, i) => ({no: 10 + i, id: 'f' + i, cat: 'Ликёр', name: 'Liqueur ' + (i + 1) + ' 0.5'})),
  ];
  const имя = Object.fromEntries(КАТАЛОГ.map(p => [p.id, p.name]));
  const half = ['p31'];
  return function новый(o = {}){
    // Полка стенда: район d4 (B4 «Четвёртый»), остатки и коды.
    const M = {склад: {p105: 6, p1: 2, p2: 0, p13: 0, p31: 7.5, p50: 1}, ops: {}, сделано: 0, возвращено: 0,
      коды: {w1: {pid: 'p105'}, w2: {pid: 'p105'}, w3: {pid: 'p105'}, b1: {pid: 'p31'}, v1: {pid: 'p1'},
             x1: {pid: 'p105', status: 'deleted'}, y1: {pid: 'p105', status: 'written'}, z1: {pid: 'p105', status: 'sold'},
             q1: {pid: 'p105', status: 'active', nowhere: true},
             n1: {pid: 'p105', off: true}, f1: {pid: 'p105', off: true, found: true}, k1: {pid: 'p105', keep: true}},
      отказ: null,          // отказ ближайшей смены: {status, body}
      отказ_назад: null};
    const единица = pid => half.includes(pid) ? .5 : 1;
    const вид = (code, d) => ({ok: true, code, label: (d.label || d.pid + '#' + code), district: 'd4', district_code: 'B4', district_name: 'Четвёртый',
      from: {id: d.pid, name: имя[d.pid]}});
    const нет = (code, error, status, more) => ({status: status || 409, body: {ok: false, error, code, ...(more || {})}});
    const respond = (name, b, m) => {
      if(o.respond){ const r = o.respond(name, b, m, M); if(r) return r; }
      if(name === '/api/owner/catalog') return {status: 200, body: {items: КАТАЛОГ}};
      if(!name.startsWith('/api/owner/qr/relabel')) return {status: 404, body: {error: 'not_found'}};
      const code = b.code, d = M.коды[code];
      if(!d) return нет(code, 'unknown_code', 404);
      if(name.endsWith('/preview')){
        if(d.status && d.status !== 'active') return нет(code, d.status);
        if(d.nowhere) return нет(code, 'no_district');
        return {status: 200, body: {...вид(code, d), qty: единица(d.pid), halves: half}};
      }
      if(name.endsWith('/undo')){
        if(M.отказ_назад){ const r = M.отказ_назад; M.отказ_назад = null; return r; }
        const op = M.ops[b.op];
        if(!op || op.code !== code || d.op !== b.op) return d.pid === b.to_id ? {status: 200, body: {...вид(code, d), again: true, undone: 'done', op: b.op}} : нет(code, 'stale');
        const было = {from: M.склад[d.pid] || 0, to: M.склад[op.from] || 0};
        if(!d.off){ M.склад[d.pid] = было.from - единица(d.pid); M.склад[op.from] = было.to + единица(op.from); }
        const стало = {from: M.склад[d.pid] || 0, to: M.склад[op.from] || 0};
        const прежняя = {id: d.pid, name: имя[d.pid]};
        d.pid = op.from; d.op = ''; M.возвращено++;
        return {status: 200, body: {...вид(code, d), from: прежняя, to: {id: d.pid, name: имя[d.pid]},
          stock: {from: {was: было.from, now: стало.from}, to: {was: было.to, now: стало.to}}, undone: 'exact', op: b.op}};
      }
      // смена
      if(d.status && d.status !== 'active') return нет(code, d.status);
      if(M.ops[b.op] && d.op === b.op && d.pid === b.to_id) return {status: 200, body: {...M.ops[b.op].ответ, again: true}};
      if(M.отказ){ const r = M.отказ; M.отказ = null; return r; }
      if(!имя[b.to_id]) return нет(code, 'invalid_product', 400);
      if(d.pid === b.to_id) return нет(code, 'same_product');
      if(b.from_id && b.from_id !== d.pid) return нет(code, 'stale', 409, {from: {id: d.pid, name: имя[d.pid]}});
      const было = {from: M.склад[d.pid] || 0, to: M.склад[b.to_id] || 0}, старый = d.pid;
      if(!d.off) M.склад[d.pid] = было.from - единица(d.pid);
      if(!d.found && !d.keep) M.склад[b.to_id] = было.to + единица(b.to_id);
      if(d.keep) M.склад[d.pid] = было.from;
      const ответ = {...вид(code, {...d, pid: b.to_id}), label: b.to_id + '#' + code, from: {id: старый, name: имя[старый]}, to: {id: b.to_id, name: имя[b.to_id]},
        stock: {from: {was: было.from, now: M.склад[старый] || 0}, to: {was: было.to, now: M.склад[b.to_id] || 0}},
        intake: '', found: d.found ? {day: '2026-12-22', state: 'running'} : null, op: b.op};
      d.pid = b.to_id; d.op = b.op; M.ops[b.op] = {code, from: старый, ответ}; M.сделано++;
      return {status: 200, body: ответ};
    };
    const S = makeStand({root: ROOT, role: 'star', page, respond, reduced: !!o.reduced});
    S.M = M; S.КАТАЛОГ = КАТАЛОГ;
    S.eval(`document.body.insertAdjacentHTML('beforeend', '<div id="accOv" class="stk-ov"><div id="accMid"></div><div id="accFoot"></div></div>');`);
    S.eval(fmt + `
      var QR_CAT = null, ACC_QR = {slugs: {p13: 'wk12', p50: 'moe_brut'}};
      function qrPollStop(){ __stand.said.push('qrPollStop'); }
      function qrHome(){ __stand.said.push('qrHome'); }
      function _toast(t){ __stand.said.push(t); }` + блок);
    const D = S.document, all = s => D.querySelectorAll(s), one = s => D.querySelector(s), txt = e => S.txt(e);
    S.экран = () => !!one('#accOv > #qrnCam.rs-live #am-revision');
    S.слоёв = () => all('#qrnCam').length;
    S.шапка = () => [txt('.rs-name strong'), txt('.rs-name span'), txt('.rs-count span'), txt('.rn-total')];
    S.лента = () => all('.rs-film .rs-chip').length ? S.film() : txt('.rs-film');
    S.режим = () => (one('.rs-phone') || {dataset: {}}).dataset.rn || '';
    // Панель выбора: заголовок, карточки позиций [подпись, название, хвост], кнопки, текст сообщения
    S.панель = () => { const b = one('.rn-box'); if(!b || b.hidden) return null;
      return {заголовок: txt(b.querySelector('.rn-head h2')) || txt(b.querySelector('h2')),
        позиции: b.querySelectorAll('.rn-prod').map(p => [txt(p.querySelector('small')), txt(p.querySelector('strong')), p.children.filter(c => !['I', 'DIV'].includes(c.tagName)).map(txt).join(' ')]),
        кнопки: b.querySelectorAll('.rn-ops button').map(x => txt(x) + (x.disabled ? ' (нельзя)' : '')),
        слова: b.querySelectorAll('.rn-msg, .rn-none').map(txt), мета: txt(b.querySelector('.rn-meta')),
        шапка: b.querySelectorAll('.rn-head button').map(x => x.getAttribute('aria-label'))}; };
    S.список = () => all('.rn-items .rn-item').map(x => txt(x.querySelector('span')));
    S.ещё = () => { const b = one('.rn-items [data-action=more]'); return b ? txt(b) : null; };
    S.набрать = t => { const i = one('.rn-search input'); if(!i) return false; i.value = t; i.oninput({target: i}); return true; };
    S.выбрать = name => { const b = all('.rn-items .rn-item').find(x => txt(x.querySelector('span')) === name); return !!b && S.tap(b); };
    S.назад = () => S.eval('qrnBack()');
    S.открыть = async () => { S.eval('qrNameStart()'); await S.run(300); S.cues(); };
    S.навести = async (c, ms) => { S.show(c); await S.run(ms || 400); };
    S.запросы = () => S.sent().map(x => x.m + ' ' + x.name.replace('/api/owner/', ''));
    S.смены = () => S.sent(c => c.name === '/api/owner/qr/relabel');
    S.возвраты = () => S.sent(c => c.name === '/api/owner/qr/relabel/undo');
    S.проверки = () => S.sent(c => c.name === '/api/owner/qr/relabel/preview').map(x => x.code);
    S.сигнал = () => { const c = S.cues(); return [c.filter(x => x.startsWith('tone:')).length > 0, c.filter(x => x.startsWith('hap:') || x.startsWith('vib:')).length > 0, c.filter(x => x.startsWith('old:'))]; };
    S.клавиша = k => { const r = one('#am-revision'); (r && r._listeners.keydown || []).slice().forEach(f => f.call(r, {key: k, preventDefault(){}})); };
    S.окно = () => { const p = S.panel(); if(!p) return null; const d = one('.rs-dialog'); return {...p, слова: d.querySelectorAll('.rn-say').map(txt)}; };
    return S;
  };
};
"""

СЦЕНАРИЙ = r"""
const {makeStand} = require(process.argv[2]);
const ROOT = process.argv[3], page = process.argv[4];
const новый = require(process.argv[5])({makeStand, ROOT, page});
const O = {}, СБОЙ = [];
const пункт = async (имя, fn) => { try{ await fn(); }catch(e){ СБОЙ.push(имя + ': ' + String(e && e.stack || e).split('\n').slice(0, 3).join(' | ')); } };
// Экран читается так, чтобы порча страницы давала другой ответ пункта, а не падение раздела.
const П = S => S.панель() || {}, Ок = S => S.окно() || {};
const столбец = (S, i) => { const l = S.лента(); return Array.isArray(l) ? l.map(c => c[i]) : l; };   // лента — плашки или «Смен пока нет»
const без = fn => { try{ const v = fn(); return v === undefined ? null : v; }catch(e){ return 'НЕТ'; } };
const СМЕНА = c => c.name === '/api/owner/qr/relabel', НАЗАД = c => c.name === '/api/owner/qr/relabel/undo', ШАГ1 = c => c.name === '/api/owner/qr/relabel/preview';
// Скан → выбор → «Проверить позицию».
const до_проверки = async (S, code, name) => { S.show(code); await S.run(400); S.выбрать(name); };
// …и «Сохранить» с ответом.
const сменить = async (S, code, name) => { await до_проверки(S, code, name); S.press('Сохранить'); await S.run(50); S.cues(); };
const слуш = S => { const l = S.listeners(), f = o => Object.fromEntries(Object.entries(o).filter(([, n]) => n)); return [f(l.document), f(l.window)]; };

(async () => {
  await пункт('А', async () => {
    const S = новый();
    O.А_до = [S.экран(), S.назад(), S.live(), слуш(S)];
    S.eval('qrNameStart()'); S.eval('qrNameStart()');
    await S.run(300);
    O.А_открыт = [S.экран(), S.слоёв(), S.шапка(), S.лента(), S.card(), S.live(), S.said.slice(), S.запросы(), S.режим()];
    O.А_тихо = S.cues().filter(x => x.startsWith('tone:'));
    O.А_виден = [без(() => S.one('#qrnCam').classList.contains('on')), S.eval('!!QRN'), слуш(S)];
    O.А_кнопки = без(() => [без(() => S.one('[data-action=sound]').getAttribute('aria-pressed')), S.one('[data-action=light]').hidden, S.txt('.rs-back')]);
  });

  await пункт('Б', async () => {
    const S = новый(); await S.открыть();
    S.net.lag = 400; S.show('w1'); await S.run(250);
    O.Б_идёт = [S.card(), S.reading(), S.cues(), S.панель(), S.режим()];
    await S.run(450);
    O.Б_выбор = [S.режим(), S.панель(), S.список().length, S.список().slice(0, 6), S.ещё(), S.сигнал(), S.sent(c => c.m === 'POST')];
    O.Б_нет = [S.список().includes('Jacob Creek Shiraz 0.75'), S.список().includes('Служебная позиция')];
    O.Б_ещё = [S.press('Показать ещё'), S.список().length, S.ещё(), S.список().slice(-1)];
    O.Б_поле = без(() => { const i = S.one('.rn-search input');
      return [i.getAttribute('type'), i.getAttribute('placeholder'), i.getAttribute('aria-label'), i.getAttribute('autocomplete'), i.getAttribute('enterkeyhint')]; });
    O.Б_значки = [без(() => S.one('.rn-source .rn-prod i').innerHTML.includes('M10 3h4')), без(() => S.выбрать('Heineken 0.33 can')), без(() => S.one('.rn-new i').innerHTML.includes('m3 7 9-5'))];
    O.Б_под_панелью = [S.press('Звук'), S.press('Вернуться назад'), S.экран(), S.режим()];
  });

  await пункт('В', async () => {
    const S = новый(); await S.открыть(); await S.навести('w1');
    const ищу = t => { S.набрать(t); return S.список(); };
    O.В_поиск = {absolut: ищу('absolut'), 'ABSOLUT 1': ищу('ABSOLUT  1'), водка: ищу('водка'), шампанское: ищу('шампанское'), пиво: ищу('пиво'),
      '0,7': ищу('0,7'), '1 литр': ищу('1 литр'), '1л': ищу('1л'), '1 ltr': ищу('1 ltr'), метка: ищу('WK12'), 'ликёр 45': ищу('ликёр 45')};
    O.В_пусто = [ищу('zzz'), П(S).слова, S.ещё()];
    S.набрать('moet');
    O.В_знаки = [S.список(), без(() => S.one('.rn-items').innerHTML.includes('Moet &lt;Brut&gt; &amp; Co 0.75')), S.document.querySelectorAll('.rn-items brut').length];
    O.В_всё = [ищу('').length, S.ещё()];
    // выбор по найденному: номер в списке — тот, что на экране
    S.набрать('chivas'); S.выбрать('Chivas Regal 12Y 1 ltr');
    O.В_выбрана = [S.режим(), П(S).позиции];
    O.В_изменить = [S.press('Изменить выбор'), S.режим(), без(() => S.one('.rn-search input').value), S.список()];
    O.В_запросов = S.sent(c => c.m === 'POST').length;
  });

  await пункт('Г', async () => {
    const S = новый(); await S.открыть(); await S.навести('w1'); S.cues();
    O.Г_выбрал = [S.выбрать('Absolut 1 ltr'), S.режим(), S.панель(), S.сигнал()];
    S.net.lag = 300; O.Г_нажал = S.press('Сохранить'); await S.run(100);
    S.show('w2'); await S.run(100);
    O.Г_сохраняю = [S.режим(), S.панель(), S.press('Изменить выбор'), S.press('Сохраняю…'), S.назад(), S.режим(), S.cues(), S.шапка()[3], S.лента(), S.проверки()];
    await S.run(300);
    O.Г_сохранено = [S.режим(), S.панель(), S.шапка(), S.лента(), S.сигнал(), S.M.склад.p105, S.M.склад.p1, S.M.сделано];
    const [x] = S.смены();
    O.Г_запрос = [S.смены().length, x && [x.m, x.code, x.to_id, x.from_id, x.as, /^rn[a-z0-9]{8,}$/.test(x.op || '')]];
    S.net.lag = 0; S.away();
    O.Г_готово = [S.press('Готово'), S.режим(), S.card(), S.панель()];
    await S.run(1000); O.Г_держится = S.card()[1];
    await S.run(3000); O.Г_снова_прицел = S.card();
    O.Г_запросы = S.запросы();
  });

  await пункт('Д', async () => {
    const S = новый(); await S.открыть();
    await до_проверки(S, 'b1', 'Jacob Creek Shiraz 0.75');
    O.Д_пиво_в_вино = [П(S).позиции];
    S.press('Сохранить'); await S.run(50);
    O.Д_сохранено = [П(S).позиции, S.M.склад.p31, S.M.склад.p105];
    S.press('Готово'); S.away(); await S.run(1500);
    await до_проверки(S, 'w2', 'Heineken 0.33 can');
    O.Д_вино_в_пиво = [П(S).позиции];
    S.press('Сохранить'); await S.run(50);
    O.Д_сохранено2 = [П(S).позиции, столбец(S, 1), без(() => S.one('.rs-film .rs-chip [data-action=details]').innerHTML.includes('m3 7 9-5'))];
  });

  await пункт('Е', async () => {
    const S = новый(); await S.открыть();
    await сменить(S, 'n1', 'Absolut 1 ltr');
    O.Е_не_числилась = [П(S).позиции, без(() => S.one('.rn-old b').classList.contains('rn-word'))];
    S.press('Готово'); O.Е_карточка = S.card(); S.pressChip(0); O.Е_окно = S.окно(); S.press('Закрыть');
    S.away(); await S.run(1500);
    await сменить(S, 'f1', 'Absolut 1 ltr');
    O.Е_наклейка = [П(S).позиции];
    S.press('Готово'); O.Е_карточка2 = S.card(); S.pressChip(0); O.Е_окно2 = Ок(S).lines; S.press('Закрыть');
    S.away(); await S.run(1500);
    await сменить(S, 'k1', 'Absolut 1 ltr');
    O.Е_прежний = [П(S).позиции];
  });

  await пункт('Ж', async () => {
    const S = новый(); await S.открыть();
    O.Ж = {};
    for(const c of ['u1', 'x1', 'y1', 'z1', 'q1']){ S.show(c); await S.run(400); O.Ж[c] = [S.card(), S.сигнал(), S.режим(), S.панель(), S.шапка()[3]]; S.away(); await S.run(1500); }
    S.net.down = 1; S.show('w2'); await S.run(400);
    O.Ж_нет_сети = [S.card(), S.сигнал(), S.режим()];
    O.Ж_повторить = [S.press('Повторить')]; await S.run(100); O.Ж_повторить.push(S.режим(), S.проверки().slice(-2), (S.панель() || {}).заголовок);
    S.press('Закрыть'); S.away(); await S.run(1500);
    S.net.hang = 1; S.show('w3'); await S.run(400); O.Ж_завис = [S.card()[1]]; await S.run(10500); O.Ж_завис.push(S.card()[1]); await S.run(300);
    O.Ж_завис.push(S.card(), S.sent(ШАГ1).slice(-1)[0].оборван === true);
    S.away(); await S.run(1500);
    // 403 — «нет доступа» не бывает на первом шаге особым словом: отказ как отказ
    S.net.next.push({status: 403, body: {error: 'forbidden'}}); S.show('w3'); await S.run(400);
    O.Ж_403 = S.card();
    O.Ж_смен = [S.смены().length, S.M.сделано];
  });

  await пункт('З', async () => {
    const S = новый(); await S.открыть();
    O.З = {};
    const отказы = {stale: {status: 409, body: {ok: false, error: 'stale'}}, busy: {status: 409, body: {ok: false, error: 'busy', by: 'Водитель А'}},
      same_product: {status: 409, body: {ok: false, error: 'same_product'}}, invalid_product: {status: 400, body: {ok: false, error: 'invalid_product'}},
      deleted: {status: 409, body: {ok: false, error: 'deleted'}}, иное: {status: 409, body: {ok: false, error: 'unavailable'}},
      доступ: {status: 403, body: {error: 'forbidden'}}, криво: {status: 200, body: {code: 'w1'}}};
    let первый = true;
    for(const [k, r] of Object.entries(отказы)){
      if(первый){ await до_проверки(S, 'w1', 'Absolut 1 ltr'); первый = false; }
      else{ S.away(); await S.run(1500); await до_проверки(S, 'w1', 'Absolut 1 ltr'); }
      S.cues(); S.M.отказ = r; if(k === 'доступ' || k === 'криво'){ S.M.отказ = null; S.net.only = СМЕНА; S.net.next.push(r); }
      S.press('Сохранить'); await S.run(50);
      O.З[k] = [S.режим(), S.панель(), S.сигнал(), S.шапка()[3], S.лента()];
      if(k === 'криво'){ O.З_криво_дальше = [S.press('Закрыть'), S.лента(), S.press('Вернуться назад'), (S.окно() || {}).title]; S.press('Выйти'); }
      else if(k === 'stale'){
        // «Сканировать заново»: бутылка так и стоит в окне — читается сразу
        O.З_заново = [S.press('Сканировать заново'), S.режим(), S.card()[1]]; await S.run(400);
        O.З_заново.push(S.проверки(), S.режим(), (S.панель() || {}).заголовок); S.press('Закрыть'); }
      else if(k === 'busy'){
        // «Закрыть»: та же бутылка в окне сама заново не читается
        const n = S.проверки().length; S.press('Закрыть'); await S.run(3000); O.З_закрыть = [S.режим(), S.проверки().length - n]; }
      else S.press('Закрыть');
    }
    O.З_склад = [S.M.склад.p105, S.M.склад.p1, S.M.сделано];
  });

  await пункт('И', async () => {
    // Запрос дошёл, ответ потерян: на сервере смена сделана, экран этого не знает.
    const S = новый(); await S.открыть(); await до_проверки(S, 'w1', 'Absolut 1 ltr'); S.cues();
    S.net.only = СМЕНА; S.net.lost = 1; S.press('Сохранить'); await S.run(50);
    O.И_нет_ответа = [S.режим(), S.панель(), S.сигнал(), S.шапка()[3], S.лента(), S.M.сделано];
    O.И_закрыть = [S.press('Закрыть'), S.режим(), S.card()[1], S.лента()];
    S.away(); await S.run(500);
    O.И_выход = [S.press('Вернуться назад'), S.окно(), S.экран(), S.said.includes('qrHome')];
    O.И_под_окном = [S.pressChip(0), S.press('Звук')];
    O.И_проверить = [S.press('Проверить'), S.окно(), S.режим(), S.панель()];
    O.И_результат = [S.press('Проверить результат')]; await S.run(50);
    const ops = S.смены().map(x => x.op);
    O.И_результат.push(S.режим(), П(S).позиции, S.шапка()[3], S.лента(), S.M.сделано, ops.length, ops[0] === ops[1], S.M.склад.p105, S.M.склад.p1);
    S.press('Готово');
    O.И_теперь_выход = [S.press('Вернуться назад'), S.окно(), S.said.slice(-2)];
    // Запрос не дошёл вовсе: проверка тем же запросом делает смену сейчас.
    const T = новый(); await T.открыть(); await до_проверки(T, 'w1', 'Absolut 1 ltr');
    T.net.only = СМЕНА; T.net.down = 1; T.press('Сохранить'); await T.run(50);
    O.И_не_дошёл = [T.режим(), T.M.сделано, T.лента()];
    T.press('Проверить результат'); await T.run(50);
    O.И_не_дошёл.push(T.режим(), T.M.сделано, T.лента(), T.шапка()[3]);
    // Не подтверждено — и с экрана уходят: «Выйти» — без слова «изменено».
    const U = новый(); await U.открыть(); await до_проверки(U, 'w1', 'Absolut 1 ltr');
    U.net.only = СМЕНА; U.net.lost = 1; U.press('Сохранить'); await U.run(50); U.press('Закрыть');
    O.И_назад_стрелкой = [U.назад(), (U.окно() || {}).title, U.назад(), U.окно(), U.экран()];
    U.назад();
    O.И_выйти = [U.press('Выйти'), U.said.slice(1)]; await U.run(500); O.И_выйти.push(U.слоёв(), U.live());
    // Вторая неподтверждённая: счёт в окне
    const V = новый(); await V.открыть();
    for(const c of ['w1', 'w2']){ await до_проверки(V, c, 'Absolut 1 ltr'); V.net.only = СМЕНА; V.net.lost = 1; V.press('Сохранить'); await V.run(50); V.press('Закрыть'); V.away(); await V.run(1500); }
    V.press('Вернуться назад'); O.И_две = [Ок(V).слова, столбец(V, 2)];
  });

  await пункт('К', async () => {
    const S = новый(); await S.открыть(); await сменить(S, 'w1', 'Absolut 1 ltr');
    S.net.lag = 300; O.К_итог = [S.press('Вернуть как было')]; await S.run(100);
    O.К_итог.push(П(S).кнопки, S.лента(), S.назад(), S.режим(), S.cues().filter(x => x.startsWith('tone:')));
    await S.run(300);
    O.К_возвращено = [S.режим(), S.панель(), S.card(), S.лента(), S.шапка()[3], S.сигнал(), S.M.склад.p105, S.M.склад.p1];
    const [u] = S.возвраты(), [x] = S.смены();
    O.К_запрос = [S.возвраты().length, u && [u.code, u.to_id, u.as, u.op === x.op]];
    S.net.lag = 0; S.away(); await S.run(1500);
    // крестик у плашки
    await сменить(S, 'w2', 'Absolut 0.7'); S.press('Готово'); S.away(); await S.run(300);
    O.К_крестик = [S.лента(), S.pressChip(0, 'x')]; await S.run(50);
    O.К_крестик.push(S.лента(), S.card(), S.шапка()[3], S.M.склад.p105, S.M.склад.p2);
    // окно плашки
    await S.run(1500); await сменить(S, 'w3', 'Chivas Regal 12Y 1 ltr'); S.press('Готово'); S.away(); await S.run(300);
    O.К_окно = [S.pressChip(0), S.окно()];
    O.К_окно_вернуть = [S.press('Вернуть как было')]; await S.run(50);
    O.К_окно_вернуть.push(S.окно(), S.лента(), S.card().slice(0, 4), S.M.возвращено);
    // отказ возврата и нет ответа
    await S.run(1500); await сменить(S, 'w1', 'Absolut 1 ltr'); S.press('Готово'); S.away(); await S.run(300); S.cues();
    S.M.отказ_назад = {status: 409, body: {ok: false, error: 'stale'}};
    S.pressChip(0, 'x'); await S.run(50);
    O.К_отказ = [S.окно(), S.лента(), S.шапка()[3], S.сигнал()];
    O.К_отказ_закрыть = [S.press('Закрыть'), S.окно()];
    S.net.only = НАЗАД; S.net.down = 1; S.pressChip(0, 'x'); await S.run(50);
    O.К_нет_ответа = [S.окно()];
    O.К_повторить = [S.press('Повторить')]; await S.run(50);
    O.К_повторить.push(S.окно(), S.лента(), S.card()[1], S.возвраты().length);
    // возврат идёт — другую плашку не открыть
    S.net.only = null; await S.run(1500);
    await сменить(S, 'w1', 'Absolut 1 ltr'); S.press('Готово'); S.away(); await S.run(1500);
    await сменить(S, 'w2', 'Absolut 0.7'); S.press('Готово'); S.away(); await S.run(300);
    S.net.lag = 300; S.pressChip(0, 'x'); await S.run(100);
    const шло = S.возвраты().length;
    S.pressChip(1); S.pressChip(1, 'x'); S.press('Вернуться назад');
    O.К_идёт = [S.окно(), S.возвраты().length - шло, S.экран(), без(() => S.one('.rs-film .rs-chip').classList.contains('rn-busy')),
      без(() => S.document.querySelectorAll('.rs-film .rs-chip')[0].querySelectorAll('button').map(b => b.disabled))];
    await S.run(300); O.К_идёт.push(столбец(S, 1), S.возвраты().length - шло);
    // возврат «уже сделан» (ответ на прошлый не дошёл): без чисел, но возвращено
    S.net.lag = 0; S.net.only = НАЗАД; S.net.lost = 1; S.pressChip(0, 'x'); await S.run(50);
    O.К_потерян = [Ок(S).title, Ок(S).buttons]; S.press('Повторить'); await S.run(50);
    O.К_потерян.push(S.окно(), S.лента(), S.card());
    // отказ возврата у самого итога: окно поверх «Сохранено», кнопки панели под ним не нажать
    const P = новый(); await P.открыть(); await сменить(P, 'w1', 'Absolut 1 ltr');
    P.M.отказ_назад = {status: 409, body: {ok: false, error: 'stale'}};
    P.press('Вернуть как было'); await P.run(50);
    O.К_у_итога = [P.окно(), P.режим(), P.press('Готово'), P.press('Вернуть как было'), P.режим(), P.возвраты().length];
    O.К_у_итога_закрыть = [P.press('Закрыть'), P.окно(), P.режим(), П(P).кнопки, P.шапка()[3], P.press('Готово'), P.режим() || 'прицел', P.card()[1]];
  });

  await пункт('Л', async () => {
    const S = новый(); await S.открыть(); await S.навести('w1');
    S.show('w2'); await S.run(700);
    O.Л_панель = [S.режим(), S.проверки(), без(() => S.панель().позиции[0][1])];
    S.press('Закрыть'); await S.run(400);
    O.Л_закрыли = [S.режим(), S.проверки()];
    S.выбрать('Absolut 1 ltr'); S.press('Сохранить'); await S.run(50);
    S.show('w3'); await S.run(700);
    O.Л_итог = [S.режим(), S.проверки()];
    S.press('Готово'); await S.run(400);
    O.Л_после_итога = [S.режим(), S.проверки()];
    S.press('Закрыть'); S.away(); await S.run(1500);
    // окно плашки открыто
    S.pressChip(0); S.show('v1'); await S.run(700);
    O.Л_окно = [!!S.окно(), S.проверки().includes('v1')];
    S.press('Закрыть'); await S.run(400);
    O.Л_окно_закрыли = [S.режим(), S.проверки().slice(-1), без(() => S.панель().позиции[0][1])];
    S.press('Закрыть'); S.away(); await S.run(1500);
    // приложение свернули: бутылку не берём; вернулись — берём
    const n = S.проверки().length;
    S.cues(); S.hide(); S.show('b1'); await S.run(700); O.Л_свернули = [S.проверки().length - n, S.cues()];
    S.unhide(); await S.run(700); O.Л_свернули.push(S.проверки().slice(n), S.live(), S.режим());
    // та же бутылка в окне после закрытия выбора — не читается, пока её не убрали и не поднесли снова
    S.press('Закрыть'); await S.run(3000); O.Л_та_же = [S.проверки().length - n];
    S.away(); await S.run(1500); S.show('b1'); await S.run(500); O.Л_та_же.push(S.проверки().length - n, S.режим());
  });

  await пункт('М', async () => {
    const S = новый(); await S.открыть(); await до_проверки(S, 'w1', 'Absolut 1 ltr');
    O.М = [S.режим()];
    for(let i = 0; i < 2; i++){ O.М.push(S.назад()); O.М.push(S.режим() || 'прицел'); }
    O.М.push(S.экран(), S.said.includes('qrHome'));
    O.М_выход = [S.назад(), S.eval('!!QRN'), S.said.slice(1), S.live()]; await S.run(500);
    O.М_выход.push(S.слоёв(), слуш(S), S.назад(), S.audio.filter(a => a.state !== 'closed').length);
    // с итогом и окном
    const T = новый(); await T.открыть(); await сменить(T, 'w1', 'Absolut 1 ltr');
    O.М_итог = [T.назад(), T.режим() || 'прицел', T.card()];
    T.pressChip(0); O.М_окно = [!!T.окно(), T.назад(), T.окно(), T.экран(), T.режим() || 'прицел'];
    T.away(); await T.run(1500); await сменить(T, 'w2', 'Absolut 0.7'); T.press('Готово');
    O.М_слово = [T.press('Вернуться назад'), T.said.slice(1)];
    // стрелка в шапке панели и Escape
    const U = новый(); await U.открыть(); await до_проверки(U, 'w1', 'Absolut 1 ltr');
    O.М_стрелка = [U.press('Назад'), U.режим()];
    U.клавиша('Escape'); O.М_esc = [U.режим() || 'прицел']; U.клавиша('Enter'); O.М_esc.push(U.экран());
    U.клавиша('Escape'); O.М_esc.push(U.said.includes('qrHome'));
  });

  await пункт('Н', async () => {
    const S = новый(); S.media.deny = true; await S.открыть();
    O.Н_нет = [S.экран(), S.окно(), S.card(), S.live()];
    await S.run(5000); O.Н_стоит = [(S.окно() || {}).title, S.card()[1]];
    S.media.deny = false; O.Н_разрешить = [S.press('Разрешить')]; await S.run(300);
    O.Н_разрешить.push(S.окно(), S.said.includes('camAsk'), S.live(), S.card()[1]);
    await S.навести('w1'); O.Н_читает = S.режим();
    const T = новый(); T.media.deny = true; await T.открыть();
    O.Н_отмена = [T.press('Отмена'), T.said.slice(1)]; await T.run(500); O.Н_отмена.push(T.слоёв(), T.live());
    const U = новый(); U.media.deny = true; await U.открыть();
    O.Н_назад = [U.назад(), U.said.slice(1)];
    // Распознаватель не загрузился: камера его догружает сама (SCAN.start) — и не смогла.
    const V = новый(); delete V.G.jsQR; V.eval('qrNameStart()'); await V.run(300);
    const sc = V.document.head.querySelector('script'); O.Н_распознаватель = [!!sc && /^jsQR\.js/.test(sc.attrs.src || sc.src || '')];
    let цикл = 'цел';
    try{ if(sc && sc.onerror) sc.onerror(); await V.run(100); }catch(e){ цикл = 'упал'; }
    O.Н_распознаватель.push(цикл, V.окно(), V.card()[1], V.live());
  });

  await пункт('О', async () => {
    const S = новый();
    const было = слуш(S);
    for(let i = 0; i < 3; i++){ await S.открыть(); await S.навести('w' + (i + 1)); S.назад(); S.назад(); await S.run(600); S.away(); }
    O.О = [S.слоёв(), S.live(), JSON.stringify(слуш(S)) === JSON.stringify(было), S.media.issued, S.said.filter(x => x === 'qrHome').length, S.eval('!!QRN'),
      S.audio.length, S.audio.filter(a => a.state !== 'closed').length];
    // раздел закрыли целиком: без слова и без возврата на первый экран
    await S.открыть(); await сменить(S, 'w1', 'Absolut 1 ltr'); const n = S.said.length;
    S.eval('qrnDispose()'); await S.run(600);
    O.О_целиком = [S.слоёв(), S.live(), S.said.slice(n), S.eval('!!QRN'), S.eval('qrnDispose()') === undefined];
    // ответ пришёл после выхода — экран не оживает
    const T = новый(); await T.открыть(); T.net.lag = 500; T.show('w1'); await T.run(250);
    O.О_шаг = [T.card()[1], T.назад(), T.card()[1], T.экран(), T.sent(ШАГ1)[0].оборван === true];
    T.show('w2'); await T.run(250); T.назад(); T.назад(); await T.run(1500);
    O.О_после_выхода = [T.слоёв(), T.live(), T.said.slice(1), T.cues().filter(x => x.startsWith('tone:')), T.eval('!!QRN')];
    O.О_запросы = [...new Set([...S.запросы(), ...T.запросы()])].sort();
  });

  await пункт('Р', async () => {
    let падать = 2;
    const S = новый({respond: name => name === '/api/owner/catalog' && падать-- > 0 ? {status: 500, body: {}} : null});
    await S.открыть(); await S.навести('w1');
    O.Р_сбой = [S.режим(), П(S).слова, S.список().length, без(() => S.one('.rn-items').querySelectorAll('button').map(b => S.txt(b)))];
    O.Р_повторить = [S.press('Повторить')]; await S.run(50); O.Р_повторить.push(П(S).слова, S.список().length);
    const T = новый(); T.net.lag = 2000;
    T.eval('qrNameStart()'); await T.run(50); T.net.lag = 0; T.show('w1'); await T.run(500);
    O.Р_грузится = [T.режим(), (T.панель() || {}).слова, T.список().length]; await T.run(2000); O.Р_грузится.push((T.панель() || {}).слова, T.список().length, T.запросы());
  });

  await пункт('Т', async () => {
    const S = новый(); await S.открыть();
    O.Т = [S.press('Звук'), без(() => S.one('[data-action=sound]').getAttribute('aria-pressed')), S.G.localStorage.getItem('ambar_scan_sound'), S.eval('SFX.on')];
    S.cues(); await S.навести('w1'); O.Т.push(S.сигнал());
    S.press('Закрыть'); O.Т.push(S.press('Звук'), без(() => S.one('[data-action=sound]').getAttribute('aria-pressed')), S.G.localStorage.getItem('ambar_scan_sound'));
    S.away(); await S.run(1500); S.cues(); await S.навести('w2'); O.Т.push(S.сигнал());
    const R = новый({reduced: true}); await R.открыть(); await сменить(R, 'w1', 'Absolut 1 ltr');
    O.Т_покой = [без(() => R.one('#qrnCam').classList.contains('rs-calm')), R.motion.length, R.режим()];
  });

  console.log(JSON.stringify({O, СБОЙ}));
})().catch(e => { console.error(e); process.exit(1); });
"""


def узел():
    with tempfile.TemporaryDirectory() as d:
        for имя, текст in (("stand.js", СТЕНД), ("s.js", СЦЕНАРИЙ)):
            open(os.path.join(d, имя), "w", encoding="utf-8").write(текст)
        r = subprocess.run(["node", os.path.join(d, "s.js"), os.path.join(ROOT, "tools", "aud_lens_stand.js"), ROOT, СТРАНИЦА,
                            os.path.join(d, "stand.js")], capture_output=True, text=True, timeout=240)
    if r.returncode or not r.stdout.strip():
        if not ТИХО:
            print(r.stderr[-2500:])
        return None
    return json.loads(r.stdout.strip().splitlines()[-1])


ВИНО, ВОДКА, ВОДКА7, ВИСКИ, ПИВО = "Jacob Creek Shiraz 0.75", "Absolut 1 ltr", "Absolut 0.7", "Chivas Regal 12Y 1 ltr", "Heineken 0.33 can"
ШАМП = "Moet <Brut> & Co 0.75"
ПРИЦЕЛ = ["neutral", "Наведите на код", "Внести / удалить товар", "Смена наименования", ""]
ЗВУК_И_РУКА, РУКА = [True, True, []], [False, True, []]
ПЛАШКА = lambda стало, было=ВИНО: ["ok", стало, "была " + было, True]
НЕ_ПОДТВ = ["offline", ВОДКА, "Не подтверждено", False]


def панель(заголовок, позиции=(), кнопки=(), слова=(), мета=None, шапка=("Закрыть",)):
    return {"заголовок": заголовок, "позиции": [list(p) for p in позиции], "кнопки": list(кнопки), "слова": list(слова),
            "мета": мета, "шапка": list(шапка)}


def окно(title, buttons, слова=(), lines=()):
    return {"title": title, "lines": list(lines), "buttons": list(buttons), "слова": list(слова)}


def проверить(R):
    O, g = R["O"], lambda k: R["O"].get(k)
    СБОЙ.extend(R["СБОЙ"])
    eq("сценарий прошёл без падений", R["СБОЙ"], [])

    шапка("А. Вход")
    eq("А до нажатия: экрана нет, «назад» не его, камера выключена, слушателей нет", g("А_до"), [False, False, 0, [{}, {}]])
    eq("А открыт (и по двойному нажатию — один слой): шапка, «Изменено 0», «Смен пока нет», прицел, камера одна, запрошен каталог",
       g("А_открыт"), [True, 1, ["Смена наименования", "Внести / удалить товар", "Изменено", "0"], "Смен пока нет", ПРИЦЕЛ, 1,
                       ["qrPollStop"], ["GET catalog"], ""])
    eq("А вход — без звука", g("А_тихо"), [])
    eq("А слой выехал, экран запомнен, слушатели — видимость и уход со страницы", g("А_виден"),
       [True, True, [{"visibilitychange": 1}, {"pagehide": 1, "pageshow": 1}]])
    eq("А звук включён, фонарика у камеры нет — кнопки нет, внизу «Вернуться назад»", g("А_кнопки"), ["true", True, "Вернуться назад"])

    шапка("Б. Скан и выбор")
    eq("Б до ответа: «Проверяю…», без цвета, без сигнала, панели нет", g("Б_идёт"),
       [["neutral", "Проверяю…", "Жду ответа", "QR · w1", ""], True, [], None, ""])
    eq("Б ответ: «Что в бутылке?», под чем записана, первые 40 позиций и «Показать ещё», один сигнал, один запрос",
       g("Б_выбор"), ["choose", панель("Что в бутылке?", [["Сейчас по QR", ВИНО, "QR · w1"]]), 40,
                      [ВОДКА, ВОДКА7, ВИСКИ, ПИВО, ШАМП, "Liqueur 1 0.5"], "Показать ещё", ЗВУК_И_РУКА,
                      [{"m": "POST", "name": "/api/owner/qr/relabel/preview", "code": "w1"}]])
    eq("Б под панелью ничего не нажать: ни звук, ни выход — экран и шаг на месте", g("Б_под_панелью"), [False, False, True, "confirm"])
    eq("Б в списке нет ни её самой, ни служебной позиции", g("Б_нет"), [False, False])
    eq("Б «Показать ещё» — остальные", g("Б_ещё"), [True, 50, None, ["Liqueur 45 0.5"]])
    eq("Б поле поиска", g("Б_поле"), ["search", "Название или объём", "Поиск по названию или объёму", "off", "search"])
    eq("Б у бутылки значок бутылки, у пива — коробки", g("Б_значки"), [True, True, True])

    шапка("В. Поиск")
    eq("В поиск: название, без регистра, категория по-русски, объём с запятой, «1 литр» = «1л» = «1 ltr», метка, «ё»",
       g("В_поиск"), {"absolut": [ВОДКА, ВОДКА7], "ABSOLUT 1": [ВОДКА], "водка": [ВОДКА, ВОДКА7], "шампанское": [ШАМП], "пиво": [ПИВО],
                      "0,7": [ВОДКА7, ШАМП], "1 литр": [ВОДКА, ВИСКИ], "1л": [ВОДКА, ВИСКИ], "1 ltr": [ВОДКА, ВИСКИ],
                      "метка": [ВИСКИ], "ликёр 45": ["Liqueur 45 0.5"]})
    eq("В ничего нет — «Ничего не нашлось»", g("В_пусто"), [[], ["Ничего не нашлось"], None])
    eq("В знаки в названии — текстом, разметку не ломают", g("В_знаки"), [[ШАМП], True, 0])
    eq("В пустой поиск — снова все", g("В_всё"), [40, "Показать ещё"])
    eq("В выбрана найденная", g("В_выбрана"), ["confirm", [["По коду", ВИНО, "−1"], ["По факту", ВИСКИ, "+1"]]])
    eq("В «Изменить выбор» — обратно к списку с тем же поиском", g("В_изменить"), [True, "choose", "chivas", [ВИСКИ]])
    eq("В поиск и выбор на сервер не ходят", g("В_запросов"), 1)

    шапка("Г. Сохранение")
    пара = [["По коду", ВИНО, "−1"], ["По факту", ВОДКА, "+1"]]
    eq("Г «Проверить позицию»: код и район, по коду −1, по факту +1, две кнопки; выбор — отклик в руку без звука",
       g("Г_выбрал"), [True, "confirm", панель("Проверить позицию", пара, ["Сохранить", "Изменить выбор"], мета="QR · w1 B4 Четвёртый",
                                               шапка=["Назад", "Закрыть"]), РУКА])
    eq("Г пока ответа нет: «Сохраняю…», кнопки не нажать, «назад» не уводит, сигнала и счёта нет, другую бутылку камера не берёт",
       [g("Г_нажал")] + (g("Г_сохраняю") or []),
       [True, "saving", панель("Проверить позицию", пара, ["Сохраняю… (нельзя)", "Изменить выбор (нельзя)"], мета="QR · w1 B4 Четвёртый", шапка=[]),
        False, False, True, "saving", [], "0", "Смен пока нет", ["w1"]])
    eq("Г «Сохранено»: со склада 6 → 5, на склад 2 → 3; «Изменено 1»; плашка; сигнал; на сервере одна смена",
       g("Г_сохранено"), ["done", панель("Сохранено", [["Со склада", ВИНО, "6 → 5"], ["На склад", ВОДКА, "2 → 3"]], ["Готово", "Вернуть как было"], шапка=[]),
                          ["Смена наименования", "Внести / удалить товар", "Изменено", "1"], [ПЛАШКА(ВОДКА)], ЗВУК_И_РУКА, 5, 3, 1])
    eq("Г запрос один: код, что стало, что было, кто, своя метка", g("Г_запрос"), [1, ["POST", "w1", "p1", "p105", "Старший", True]])
    eq("Г «Готово»: панель закрыта, итог остался на карточке", g("Г_готово"), [True, "", ["ok", "Сохранено", "Было " + ВИНО, ВОДКА, "2 → 3"], None])
    eq("Г итог на карточке держится, потом снова прицел", [g("Г_держится"), g("Г_снова_прицел")],
       ["Сохранено", ["neutral", "Ищу код…", "Внести / удалить товар", "Смена наименования", ""]])
    eq("Г всего запросов три: каталог, первый шаг, смена", g("Г_запросы"), ["GET catalog", "POST qr/relabel/preview", "POST qr/relabel"])

    шапка("Д. Пиво")
    eq("Д пиво → вино: по коду −0,5, по факту +1; склад 7,5 → 7 и 6 → 7", [g("Д_пиво_в_вино"), g("Д_сохранено")],
       [[[["По коду", ПИВО, "−0,5"], ["По факту", ВИНО, "+1"]]], [[["Со склада", ПИВО, "7,5 → 7"], ["На склад", ВИНО, "6 → 7"]], 7, 7]])
    eq("Д вино → пиво: по коду −1, по факту +0,5; в ленте у пива значок коробки", [g("Д_вино_в_пиво"), g("Д_сохранено2")],
       [[[["По коду", ВИНО, "−1"], ["По факту", ПИВО, "+0,5"]]],
        [[["Со склада", ВИНО, "7 → 6"], ["На склад", ПИВО, "7 → 7,5"]], [ПИВО, ВИНО], True]])

    шапка("Е. Остаток не изменился")
    eq("Е бутылка на складе не числилась: словами, не «5 → 5»; выбранная +1", g("Е_не_числилась"),
       [[["Со склада", ВИНО, "на складе не числилась"], ["На склад", ВОДКА, "2 → 3"]], True])
    eq("Е то же на карточке и в окне плашки", [g("Е_карточка"), g("Е_окно")],
       [["ok", "Сохранено", "Было " + ВИНО, ВОДКА, "2 → 3"],
        окно(ВОДКА, ["Вернуть как было"], lines=["Наименование изменено", "Было " + ВИНО, "Район B4 Четвёртый", "Со склада на складе не числилась",
                                                "На склад 2 → 3", "Метка p1#n1", "Код n1"])])
    eq("Е наклейка идущей ревизии: «наклейка на ревизии», на карточке без чисел", [g("Е_наклейка"), g("Е_карточка2"), g("Е_окно2")],
       [[[["Со склада", ВИНО, "на складе не числилась"], ["На склад", ВОДКА, "наклейка на ревизии"]]],
        ["ok", "Сохранено", "Было " + ВИНО, ВОДКА, ""],
        ["Наименование изменено", "Было " + ВИНО, "Район B4 Четвёртый", "Со склада на складе не числилась", "На склад наклейка на ревизии",
         "Метка p1#f1", "Код f1"]])
    eq("Е остаток выбранной не изменился и это не наклейка — числа как есть", g("Е_прежний"),
       [[["Со склада", ВИНО, "на складе не числилась"], ["На склад", ВОДКА, "3 → 3"]]])

    шапка("Ж. Отказ на первом шаге")
    слово = {"u1": ["unknown", "Нет в реестре"], "x1": ["unknown", "Убрана из реестра"], "y1": ["other", "Была списана"],
             "z1": ["other", "Ушла с заказом"], "q1": ["unknown", "Сменить нельзя"]}
    for c, (цвет, что) in слово.items():
        eq(f"Ж {c}: «{что}», «Склад не изменён», один сигнал, выбора нет, счёт 0", (g("Ж") or {}).get(c),
           [[цвет, что, "Склад не изменён", "QR · " + c, ""], ЗВУК_И_РУКА, "", None, "0"])
    eq("Ж нет сети: «Нет ответа» и «Повторить»", g("Ж_нет_сети"), [["offline", "Нет ответа", "Склад не изменён", "QR · w2", "Повторить"], ЗВУК_И_РУКА, ""])
    eq("Ж «Повторить»: тот же код спрошен снова — выбор открыт", g("Ж_повторить"), [True, "choose", ["w2", "w2"], "Что в бутылке?"])
    eq("Ж запрос висит: 10,9 с — ещё «Проверяю…», после 11 с — «Нет ответа», запрос оборван", g("Ж_завис"),
       ["Проверяю…", "Проверяю…", ["offline", "Нет ответа", "Склад не изменён", "QR · w3", "Повторить"], True])
    eq("Ж нет доступа — отказ, не «нет ответа»", g("Ж_403"), ["unknown", "Сменить нельзя", "Склад не изменён", "QR · w3", ""])
    eq("Ж ни одной смены не ушло", g("Ж_смен"), [0, 0])

    шапка("З. Отказ при сохранении")
    почему = {"stale": "Запись изменилась. Считайте QR заново.", "busy": "Позицию сейчас вносит другой. Повторите позже. Водитель А.",
              "same_product": "Выбрана прежняя позиция.", "invalid_product": "Позиции нет в каталоге.", "deleted": "QR убран из реестра.",
              "иное": "Сменить наименование сейчас нельзя.", "доступ": "Сменить наименование сейчас нельзя."}
    for k, t in почему.items():
        eq(f"З {k}: «Не сохранено», почему, две кнопки; сигнал отказа; счёт 0, ленты нет", (g("З") or {}).get(k),
           ["fail", панель("Не сохранено", кнопки=["Сканировать заново", "Закрыть"], слова=[t]), ЗВУК_И_РУКА, "0", "Смен пока нет"])
    eq("З ответ без «ok» — не отказ и не успех: «Статус не подтверждён»", (g("З") or {}).get("криво"),
       ["unsure", панель("Статус не подтверждён", кнопки=["Проверить результат", "Закрыть"], слова=["Ответ не получен."]), ЗВУК_И_РУКА, "0", [НЕ_ПОДТВ]])
    eq("З … и молча с ним не выйти", g("З_криво_дальше"), [True, [НЕ_ПОДТВ], True, "Смена не подтверждена"])
    eq("З «Сканировать заново»: прицел, бутылка из окна читается сразу — снова выбор", g("З_заново"),
       [True, "", "Наведите на код", ["w1", "w1"], "choose", "Что в бутылке?"])
    eq("З «Закрыть»: та же бутылка в окне сама заново не читается", g("З_закрыть"), ["", 0])
    eq("З склад и счёт сервера не тронуты", g("З_склад"), [6, 2, 0])

    шапка("И. Ответ на сохранение не дошёл")
    не_подтв = панель("Статус не подтверждён", кнопки=["Проверить результат", "Закрыть"], слова=["Ответ не получен."])
    eq("И «Статус не подтверждён»: в счёт не идёт, плашка «Не подтверждено» без крестика (на сервере смена уже есть)", g("И_нет_ответа"),
       ["unsure", не_подтв, ЗВУК_И_РУКА, "0", [НЕ_ПОДТВ], 1])
    eq("И «Закрыть» — прицел, плашка остаётся", g("И_закрыть"), [True, "", "Наведите на код", [НЕ_ПОДТВ]])
    eq("И выйти молча нельзя: «Смена не подтверждена», «Без подтверждения · 1», «Выйти» и «Проверить»", g("И_выход"),
       [True, окно("Смена не подтверждена", ["Выйти", "Проверить"], ["Без подтверждения · 1"]), True, False])
    eq("И под окном ничего не нажать", g("И_под_окном"), [False, False])
    eq("И «Проверить» — снова «Статус не подтверждён»", g("И_проверить"), [True, None, "unsure", не_подтв])
    eq("И «Проверить результат» — тем же запросом: «Сохранено», остатки 6 → 5 и 2 → 3, счёт 1; на сервере смена одна",
       g("И_результат"), [True, "done", [["Со склада", ВИНО, "6 → 5"], ["На склад", ВОДКА, "2 → 3"]], "1", [ПЛАШКА(ВОДКА)], 1, 2, True, 5, 3])
    eq("И теперь выход свободен, со словом об итоге", g("И_теперь_выход"), [True, None, ["Наименование изменено · 1", "qrHome"]])
    eq("И запрос не дошёл вовсе — проверка делает смену сейчас", g("И_не_дошёл"),
       ["unsure", 0, [НЕ_ПОДТВ], "done", 1, [ПЛАШКА(ВОДКА)], "1"])
    eq("И «назад» с неподтверждённой: шаг — вопрос, ещё шаг — вопрос закрыт, экран на месте", g("И_назад_стрелкой"),
       [True, "Смена не подтверждена", True, None, True])
    eq("И «Выйти»: ушли без слова «изменено», слоя и камеры нет", g("И_выйти"), [True, ["qrHome"], 0, 0])
    eq("И две неподтверждённые — «Без подтверждения · 2»", g("И_две"), [["Без подтверждения · 2"], ["Не подтверждено", "Не подтверждено"]])

    шапка("К. «Вернуть как было»")
    eq("К у итога: пока ответа нет — «Возвращаю…», плашка на месте, «назад» не уводит, сигнала нет", g("К_итог"),
       [True, ["Готово", "Возвращаю… (нельзя)"], [ПЛАШКА(ВОДКА)], True, "done", []])
    eq("К возвращено: панель закрыта, «Возвращено · Отменено …», остаток 5 → 6, ленты и счёта нет, сигнал, склад прежний",
       g("К_возвращено"), ["", None, ["neutral", "Возвращено", "Отменено " + ВОДКА, ВИНО, "5 → 6"], "Смен пока нет", "0", ЗВУК_И_РУКА, 6, 2])
    eq("К запрос возврата: код, что вернуть, кто, метка той самой смены", g("К_запрос"), [1, ["w1", "p105", "Старший", True]])
    eq("К крестик у плашки", g("К_крестик"),
       [[ПЛАШКА(ВОДКА7)], True, "Смен пока нет", ["neutral", "Возвращено", "Отменено " + ВОДКА7, ВИНО, "5 → 6"], "0", 6, 0])
    eq("К окно плашки: что было, район, остатки, метка, код", g("К_окно"),
       [True, окно(ВИСКИ, ["Вернуть как было"], lines=["Наименование изменено", "Было " + ВИНО, "Район B4 Четвёртый", "Со склада 6 → 5", "На склад 0 → 1",
                                                      "Метка p13#w3", "Код w3"])])
    eq("К возврат из окна: окно закрыто, плашки нет", g("К_окно_вернуть"),
       [True, None, "Смен пока нет", ["neutral", "Возвращено", "Отменено " + ВИСКИ, ВИНО], 3])
    eq("К отказ возврата: «Не возвращено» и почему, плашка и счёт на месте, сигнал отказа", g("К_отказ"),
       [окно("Не возвращено", ["Закрыть"], ["Запись изменилась. Считайте QR заново."]), [ПЛАШКА(ВОДКА)], "1", ЗВУК_И_РУКА])
    eq("К … «Закрыть»", g("К_отказ_закрыть"), [True, None])
    eq("К нет ответа: «Не возвращено», «Закрыть» и «Повторить»", g("К_нет_ответа"),
       [окно("Не возвращено", ["Закрыть", "Повторить"], ["Нет ответа. Проверьте соединение."])])
    eq("К «Повторить» — возвращено", g("К_повторить"), [True, None, "Смен пока нет", "Возвращено", 6])
    eq("К пока возврат идёт: другую плашку не открыть и не вернуть, с экрана не уйти; после — осталась вторая", g("К_идёт"),
       [None, 0, True, True, [True, True], [ВОДКА], 0])
    eq("К отказ возврата у самого итога: окно поверх «Сохранено», кнопки панели под ним не нажать", g("К_у_итога"),
       [окно("Не возвращено", ["Закрыть"], ["Запись изменилась. Считайте QR заново."]), "done", False, False, "done", 1])
    eq("К … «Закрыть» — снова «Сохранено» с обеими кнопками, счёт на месте; «Готово» — прицел с итогом", g("К_у_итога_закрыть"),
       [True, None, "done", ["Готово", "Вернуть как было"], "1", True, "прицел", "Сохранено"])
    eq("К ответ на возврат потерян — «Повторить» узнаёт, что уже возвращено", g("К_потерян"),
       ["Не возвращено", ["Закрыть", "Повторить"], None, "Смен пока нет", ["neutral", "Возвращено", "Отменено " + ВОДКА, ВИНО, ""]])

    шапка("Л. Камера и панель")
    eq("Л выбор открыт — другую бутылку камера не берёт", g("Л_панель"), ["choose", ["w1"], ВИНО])
    eq("Л закрыли — та, что в окне, читается", g("Л_закрыли"), ["choose", ["w1", "w2"]])
    eq("Л «Сохранено» открыто — не берёт; «Готово» — берёт", [g("Л_итог"), g("Л_после_итога")],
       [["done", ["w1", "w2"]], ["choose", ["w1", "w2", "w3"]]])
    eq("Л окно плашки открыто — не берёт; закрыли — берёт", [g("Л_окно"), g("Л_окно_закрыли")], [[True, False], ["choose", ["v1"], ВОДКА]])
    eq("Л приложение свернули — не берёт и молчит; вернулись — берёт, камера одна", g("Л_свернули"), [0, [], ["b1"], 1, "choose"])
    eq("Л та же бутылка после закрытия выбора — только когда убрали и поднесли снова", g("Л_та_же"), [1, 2, "choose"])

    шапка("М. «Назад» — ровно на шаг")
    eq("М проверка → выбор → прицел; экран на месте", g("М"), ["confirm", True, "choose", True, "прицел", True, False])
    eq("М с прицела — в раздел: без слова (смен не было), камера выключена, слой и слушатели убраны, «назад» больше не его",
       g("М_выход"), [True, False, ["qrHome"], 0, 0, [{}, {}], False, 1])
    eq("М с итога — на прицел, итог остаётся на карточке", g("М_итог"), [True, "прицел", ["ok", "Сохранено", "Было " + ВИНО, ВОДКА, "2 → 3"]])
    eq("М с окна плашки — только окно", g("М_окно"), [True, True, None, True, "прицел"])
    eq("М выход после двух смен — слово «Наименование изменено · 2»", g("М_слово"), [True, ["Наименование изменено · 2", "qrHome"]])
    eq("М стрелка в шапке панели и Escape — тот же шаг", [g("М_стрелка"), g("М_esc")], [[True, "choose"], ["прицел", True, True]])

    шапка("Н. Камера недоступна")
    eq("Н камеру не дали: окно с «Отмена» и «Разрешить», «Камера недоступна», само не закрывается", [g("Н_нет"), g("Н_стоит")],
       [[True, окно("Нужен доступ к камере", ["Отмена", "Разрешить"]), ["neutral", "Камера недоступна", "Нужен доступ", "Смена наименования", ""], 0],
        ["Нужен доступ к камере", "Камера недоступна"]])
    eq("Н «Разрешить»: спросили доступ, окно закрыто, камера идёт и читает", [g("Н_разрешить"), g("Н_читает")],
       [[True, None, True, 1, "Наведите на код"], "choose"])
    eq("Н «Отмена» и «назад» — в раздел", [g("Н_отмена"), g("Н_назад")], [[True, ["qrHome"], 0, 0], [True, ["qrHome"]]])
    eq("Н распознаватель не загрузился: «Сканер не загрузился», «Отмена» и «Повторить», камера выключена", g("Н_распознаватель"),
       [True, "цел", окно("Сканер не загрузился", ["Отмена", "Повторить"]), "Камера недоступна", 0])

    шапка("О. Один слой, одна камера")
    eq("О три входа и выхода: слоя нет, камера выключена, слушатели как до входа, камеру брали трижды, звук — один общий",
       g("О"), [0, 0, True, 3, 3, False, 1, 1])
    eq("О раздел закрыли целиком: слоя и камеры нет, без слова и без возврата на первый экран", g("О_целиком"), [0, 0, [], False, True])
    eq("О «назад» при «Проверяю…» — на прицел, запрос оборван", g("О_шаг"), ["Проверяю…", True, "Наведите на код", True, True])
    eq("О ответ пришёл после выхода — экран не оживает, сигнала нет", g("О_после_выхода"), [0, 0, ["qrHome"], [], False])
    eq("О запросы — только каталог и ручки смены", g("О_запросы"), ["GET catalog", "POST qr/relabel", "POST qr/relabel/preview"])

    шапка("Р. Каталог")
    eq("Р не загрузился: «Каталог не загрузился» и «Повторить»; повтор — список", [g("Р_сбой"), g("Р_повторить")],
       [["choose", ["Каталог не загрузился"], 0, ["Повторить"]], [True, [], 40]])
    eq("Р грузится: «Загружаю каталог…», потом список; запрос каталога один", g("Р_грузится"),
       ["choose", ["Загружаю каталог…"], 0, [], 40, ["GET catalog", "POST qr/relabel/preview"]])

    шапка("Т. Звук и движение")
    eq("Т звук выключили: помнится, сигнал только в руку; включили — снова со звуком", g("Т"),
       [True, "false", "0", False, РУКА, True, "true", "1", ЗВУК_И_РУКА])
    eq("Т «меньше движения»: слой без выезда, движений нет, смена проходит", g("Т_покой"), [True, 0, "done"])


def страница():
    шапка("У. Страница")
    src = open(СТРАНИЦА, encoding="utf-8").read()
    a, z = src.find("\n// ── Смена наименования (STAR) ──"), src.find("\n// ── /Смена наименования (STAR) ──")
    блок = src[a:z] if 0 < a < z else ""
    eq("У блок экрана один", (src.count("// ── Смена наименования (STAR) ──"), src.count("// ── /Смена наименования (STAR) ──"), bool(блок)), (1, 1, True))
    # кнопка в разделе
    m = re.search(r"\nasync function qrHome\(тихо\)\{.*?\n\}\n", src, re.S)
    дом = m.group(0) if m else ""
    кн = re.search(r'<button class="sc-r qr-free" onclick="qrNameStart\(\)">(.*?)</button>', дом, re.S)
    eq("У в «Внести / удалить товар» — своя кнопка «Поменять наименование»", (дом.count('onclick="qrNameStart()"'), bool(кн) and "Поменять наименование" in кн.group(1)), (1, True))
    eq("У кнопка стоит в той же карточке сразу под «Внести новый товар»; «Удалить товар» — на месте, внизу",
       0 < дом.find("Внести новый товар") < дом.find('onclick="qrNameStart()"') < дом.find('<div id="qrFound">') < дом.find("Удалить товар"), True)
    # шаг назад и закрытие раздела
    m = re.search(r"\nfunction accBack\(\)\{.*?\n\}\n", src, re.S)
    назад = m.group(0) if m else ""
    eq("У «назад» раздела: шаг делает экран сам — раньше, чем гаснет камера", 0 < назад.find("if(qrnBack()) return;") < назад.find("SCAN.stop()"), True)
    m = re.search(r"\nfunction _accClose\(keepCkl\)\{.*?\n\}\n", src, re.S)
    eq("У раздел закрывают — экран убирается с ним", (m.group(0) if m else "").count("qrnDispose();"), 1)
    # история внесений
    eq("У в истории внесений смена — «смена наименования» и «было → стало»",
       (src.count("relabel: 'смена наименования'"), src.count("(x.kind === 'relabel' && x.from_name ? x.from_name + ' → ' : '')")), (1, 1))
    # сигналы — те же, что у сканера ревизии
    eq("У сигналы — сканера ревизии", (src.count("globalThis.makeRevisionSignals=makeSignals;"), блок.count("makeRevisionSignals(SFX)")), (1, 1))
    # ревизии этот экран не касается
    eq("У ручек ревизии, районов и очереди сканера в блоке нет",
       [w for w in ("stock/audit", "/api/driver", "SCANQ", "foreign", "audOpen", "STK.") if w in блок], [])
    eq("У ручки — три свои и каталог", sorted(set(re.findall(r"'(/api/owner/[a-z/]+)'", блок))),
       ["/api/owner/catalog", "/api/owner/qr/relabel", "/api/owner/qr/relabel/preview", "/api/owner/qr/relabel/undo"])
    # стили
    a = src.find("<style data-rename-lens>")
    css = src[a:src.find("</style>", a)] if a > 0 else ""
    тело = re.sub(r"/\*.*?\*/", "", css.replace("<style data-rename-lens>", ""), flags=re.S)
    правила = [s.strip() for s in re.findall(r"([^{}]+)\{[^{}]*\}", тело)]
    чужие = [s for s in правила if not s.startswith("@") and not all("#qrnCam" in x for x in s.split(","))]
    eq("У стили экрана — один блок, каждое правило — про #qrnCam", (src.count("<style data-rename-lens>"), len(правила) > 40, чужие), (1, True, []))
    m = re.search(r"#qrnCam \.rn-box \.rn-search input\{([^}]*)\}", css)
    размер = re.search(r"font:\d+ (\d+)px", m.group(1)) if m else None
    eq("У поле поиска — 16 px: айфон экран не приближает", bool(размер) and int(размер.group(1)) >= 16, True)
    eq("У клавиатура: панель выбора поднимается над ней, карточка «Сейчас по QR» уходит",
       ("html.kb-up #qrnCam .rs-phone[data-rn=choose] .rn-box{height:calc(100% - var(--kb,0px) - var(--rn-edge) - max(10px,var(--safe-top,0px)))}" in css,
        "html.kb-up #qrnCam .rn-box .rn-source{display:none}" in css, "bottom:calc(var(--rn-edge) + var(--kb,0px))" in css), (True, True, True))
    низкий = re.search(r"@container rs \(max-height:660px\)\{(.*?)\n\}", css, re.S)
    eq("У низкий экран (до 660 в высоту): в окне плашки строки плотнее — «Вернуть как было» видна без прокрутки",
       "#qrnCam .rs-dialog .rs-row{min-height:38px;padding:6px 0}" in (низкий.group(1) if низкий else ""), True)
    eq("У под панелью экран не нажимается и стилями", "#qrnCam .rs-phone[data-rn] .rs-main{opacity:.28;pointer-events:none}" in css, True)
    эмодзи = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]")
    eq("У в экране и его стилях — значки SVG, эмодзи нет", (эмодзи.findall(блок), эмодзи.findall(css)), ([], []))
    eq("У номеров телеграма в блоке нет", re.findall(r"\b\d{8,}\b", блок), [])


# ── Ф. чуткость ───────────────────────────────────────────────────────
# (имя, что, на что) — испорченное место страницы. Поймана — только провалом пункта.
ПОРЧИ = (
    ("сигнал до ответа сервера", "quiet(); asked = code; askedRaw = raw; mode = 'reading'; paint({k: 'reading', code});",
     "quiet(); asked = code; askedRaw = raw; mode = 'reading'; paint({k: 'reading', code}); cue('ok');"),
    ("зелёное до ответа сервера", "head = 'Проверяю…'; note = 'Жду ответа'; item = tag(c.code);",
     "head = 'Проверяю…'; note = 'Жду ответа'; item = tag(c.code); tone = 'ok';"),
    ("в списке — она сама", "list = items.filter(p => p.id !== cur.from.id).filter(p => {", "list = items.filter(p => true).filter(p => {"),
    ("в списке — служебные позиции", "p && p.id && p.name && p.id[0] !== '_'", "p && p.id && p.name"),
    ("поиск не знает категории", "const hay = norm(p.name) + ' ' + norm(p.cat) + ' ' +", "const hay = norm(p.name) + ' ' +"),
    ("«1 литр» находит всё с единицей и буквой l", ".replace(/(\\d)\\s*(?:литр[аов]*|ltr|л|l)(?![a-zа-я0-9])/g, '$1l')", ".replace(/(\\d)\\s*(?:литр[аов]*|ltr|л|l)(?![a-zа-я0-9])/g, '$1 l')"),
    ("поиск не знает меток", " + String(slugs[p.id] || '').toLowerCase();", " + '';"),
    ("пустой поиск — другим словом, чем у соседнего выбора", '<p class="rn-none" role="status">Ничего не нашлось</p>', '<p class="rn-none" role="status">Ничего не найдено</p>'),
    ("название в списке — разметкой", "'<span>' + esc(list[shown].name) + '</span>'", "'<span>' + list[shown].name + '</span>'"),
    ("«Показать ещё» ничего не добавляет", "const cap = Math.min(list.length, shown + 40);", "const cap = Math.min(list.length, shown + (shown ? 0 : 40));"),
    ("под панелью экран нажимается", "main.inert = !shade.hidden || !box.hidden;", "main.inert = !shade.hidden;"),
    ("под окном панель нажимается", "box.inert = !shade.hidden;", "box.inert = false;"),
    ("смена уходит без «что было»", "to_id: job.to.id, from_id: job.from.id, op: job.op", "to_id: job.to.id, from_id: '', op: job.op"),
    ("проверка результата — новым запросом", "if(!cur.op) cur.op = 'rn' +", "cur.op = 'rn' +"),
    ("«назад» уводит, пока идёт запись", "    if(dead || busy) return;\n    if(!shade.hidden){", "    if(dead) return;\n    if(!shade.hidden){"),
    ("пока идёт запись, плашки нажимаются", "if(busy && a !== 'sound' && a !== 'light') return;", "if(false) return;"),
    ("остаток «Со склада» — чужой", "prod(x.from, 'Со склада', !s.from ? '' : _qrnMoved(s.from) ? '<b>' + esc(_qrnStock(s.from)) + '</b>'",
     "prod(x.from, 'Со склада', !s.from ? '' : _qrnMoved(s.from) ? '<b>' + esc(_qrnStock(s.to)) + '</b>'"),
    ("«на складе не числилась» — числами", ": word(_QRN_OFF), 'rn-old'),", ": '<b>' + esc(_qrnStock(s.from)) + '</b>', 'rn-old'),"),
    ("наклейка ревизии — числами", "!s.to ? '' : _qrnMoved(s.to) || !x.found ? '<b>'", "!s.to ? '' : true ? '<b>'"),
    ("в окне плашки наклейка — числами", "const _qrnOn = x => { const s = (x.stock || {}).to; return !s ? '' : _qrnMoved(s) || !x.found ? _qrnStock(s) : _QRN_FOUND; };",
     "const _qrnOn = x => { const s = (x.stock || {}).to; return !s ? '' : _qrnStock(s); };"),
    ("код пива снимает единицу", "'<b>−' + fmtQty(cur.qty || 1) + '</b>'", "'<b>−' + fmtQty(1) + '</b>'"),
    ("пиво встаёт единицей", "const half = id => halves.includes(id) ? .5 : 1;", "const half = id => 1;"),
    ("у пива значок бутылки", "const pic = p => halves.includes((p || {}).id) ? 'box' : 'bottle';", "const pic = p => 'bottle';"),
    ("отказ первого шага открывает выбор", "    if(!r.ok){ mode = ''; paint({k: 'refuse', error: r.error, code}); cue(", "    if(false){ mode = ''; paint({k: 'refuse', error: r.error, code}); cue("),
    ("списанная — словом «Сменить нельзя»", "written: ['Была списана', 'other', 'written'],", ""),
    ("запрос висит дольше 11 секунд", "no(new Error('timeout')); }, 11000);", "no(new Error('timeout')); }, 110000);"),
    ("нет ответа на первом шаге — без «Повторить»", "if(c.error === 'offline') tail = btn('again',", "if(false) tail = btn('again',"),
    ("«Повторить» ничего не спрашивает", "else if(a === 'again'){ if(!mode && asked) preview(asked, askedRaw); }", "else if(a === 'again'){ }"),
    ("нет ответа на сохранение — «Не сохранено»", "    if(r.error === 'offline'){\n      // Дошёл ли запрос", "    if(false){\n      // Дошёл ли запрос"),
    ("неподтверждённая идёт в счёт", "const done = () => rows.filter(x => x.state === 'done');", "const done = () => rows.slice();"),
    ("у неподтверждённой есть крестик", "+ (unsure ? '' : btn('undo', _qrnIco('x', 16), 'rs-remove',", "+ (false ? '' : btn('undo', _qrnIco('x', 16), 'rs-remove',"),
    ("с неподтверждённой выходят молча", "    if(!open.length){ finish(); return; }", "    if(true){ finish(); return; }"),
    ("ответ без «ok» принят за успех", "if(!r || r.ok !== true) r = {ok: false, error: (r && r.error) || 'offline'};", "if(!r) r = {ok: false, error: 'offline'}; else if(r.ok !== false) r.ok = true;"),
    ("отказ сохранения оставляет плашку", "    if(x){ rows.splice(rows.indexOf(x), 1); log(); }\n    fail(r.error, r.by); cue('closed');", "    fail(r.error, r.by); cue('closed'); rows.unshift({id: ++seq, op: job.op, code: job.code, from: job.from, to: job.to, state: 'done'}); log(); counters();"),
    ("«Сканировать заново» не читает бутылку в окне", "leave(); if(raw != null) forget(raw); }", "leave(); }"),
    ("возврат просит не то название", "{code: x.code, op: x.op, to_id: x.from.id, as: _meName()}", "{code: x.code, op: x.op, to_id: x.to.id, as: _meName()}"),
    ("возврат под чужой меткой", "{code: x.code, op: x.op, to_id: x.from.id, as: _meName()}", "{code: x.code, op: 'rn', to_id: x.from.id, as: _meName()}"),
    ("возвращённая остаётся в ленте", "      rows.splice(rows.indexOf(x), 1); if(last === x) last = null;\n      if(!shade.hidden) closePanel();", "      if(!shade.hidden) closePanel();"),
    ("после возврата — слово «Сохранено»", "head = back ? 'Возвращено' : 'Сохранено';", "head = 'Сохранено';"),
    ("отказ возврата убирает плашку", "    log(); if(mode === 'done') saved(x);\n    showPanel('Не возвращено',", "    rows.splice(rows.indexOf(x), 1); counters(); log();\n    showPanel('Не возвращено',"),
    ("нет ответа на возврат — без «Повторить»", "r.error === 'offline' ? btn('undo', 'Повторить', 'rs-primary',", "false ? btn('undo', 'Повторить', 'rs-primary',"),
    ("камера берёт бутылку под панелью", "const blocked = () => dead || busy || !!mode || !shade.hidden || document.hidden;", "const blocked = () => dead || busy || !shade.hidden || document.hidden;"),
    ("камера берёт бутылку под окном", "const blocked = () => dead || busy || !!mode || !shade.hidden || document.hidden;", "const blocked = () => dead || busy || !!mode || document.hidden;"),
    ("камера берёт бутылку у свёрнутого приложения", "const blocked = () => dead || busy || !!mode || !shade.hidden || document.hidden;", "const blocked = () => dead || busy || !!mode || !shade.hidden;"),
    ("бутылка из-под панели потом не читается", "    if(!code || blocked()){ forget(raw); return; }", "    if(!code || blocked()){ return; }"),
    ("с проверки «назад» — сразу на прицел", "    if(mode === 'confirm'){ choose(); return; }\n", ""),
    ("«назад» с итога стирает итог с карточки", "    if(mode){ shut(); return; }", "    if(mode){ leave(); return; }"),
    ("«назад» с окна закрывает и панель", "      if(panelKind === 'camera'){ closePanel(); finish(); } else closePanel();\n      return;\n    }\n    if(mode === 'confirm')", "      if(panelKind === 'camera'){ closePanel(); finish(); } else closePanel();\n    }\n    if(mode === 'confirm')"),
    ("экран не говорит разделу, что шаг сделал сам", "function qrnBack(){ if(!QRN) return false; QRN.back(); return true; }", "function qrnBack(){ if(!QRN) return false; QRN.back(); return false; }"),
    ("выход без слова об итоге", "    if(n) _toast('Наименование изменено · ' + n);", ""),
    ("выход не возвращает в раздел", "    if(n) _toast('Наименование изменено · ' + n);\n    qrHome();", "    if(n) _toast('Наименование изменено · ' + n);"),
    ("камера остаётся включённой после выхода", "    dead = true; cancelCall(); quiet(); stopCamera();", "    dead = true; cancelCall(); quiet();"),
    ("слушатель видимости остаётся после выхода", "    document.removeEventListener('visibilitychange', visibility);", ""),
    ("слой остаётся после выхода", "    setTimeout(() => { fx.close(); layer.remove(); }, 480);", "    setTimeout(() => { fx.close(); }, 480);"),
    ("прерванный запрос рисует свой ответ", "function cancelCall(){ serial++; if(ctrl) ctrl.abort();", "function cancelCall(){ if(ctrl) ctrl.abort();"),
    ("двойное нажатие открывает два слоя", "function qrNameStart(){\n  if(QRN) return;", "function qrNameStart(){"),
    ("закрытие раздела целиком — со словом и первым экраном", "return {back, dispose: () => finish(true)};", "return {back, dispose: () => finish()};"),
    ("камеру не дали — окна нет", "      showPanel(decode ? 'Сканер не загрузился' : 'Нужен доступ к камере',", "      if(0) showPanel(decode ? 'Сканер не загрузился' : 'Нужен доступ к камере',"),
    ("распознавателя нет — экран молчит", "      if(!globalThis.jsQR) throw new Error('decode');", ""),
    ("каталог не загрузился — вечная загрузка", "    }catch(e){ itemsFail = true; }", "    }catch(e){ }"),
    ("звук выключен, а сигнал звучит", "    fx.play(k, {sound: prefs.sound, haptic: true});", "    fx.play(k, {sound: true, haptic: true});"),
    ("выбор звука не помнится", "try{ localStorage.setItem('ambar_scan_sound', prefs.sound ? '1' : '0'); }catch(err){}", ""),
    ("кнопки в разделе нет", '<button class="sc-r qr-free" onclick="qrNameStart()">', '<button class="sc-r qr-free" onclick="">'),
    ("«назад» раздела гасит камеру экрана", "  if(qrnBack()) return;\n  try{ SCAN.stop(); }catch(e){}", "  try{ SCAN.stop(); }catch(e){}\n  if(qrnBack()) return;"),
    ("раздел закрыли — экран остался", "  qrnDispose();                                         // «Смена наименования» — вместе с разделом", ""),
    ("поле поиска — 15 px", "color:#faf3ed;font:540 16px RSMan,system-ui,sans-serif;appearance:none", "color:#faf3ed;font:540 15px RSMan,system-ui,sans-serif;appearance:none"),
    ("панель выбора не поднимается над клавиатурой", "html.kb-up #qrnCam .rs-phone[data-rn=choose] .rn-box{height:calc(100% - var(--kb,0px)", "html.kb-up #qrnCam .rs-phone[data-rn=choose] .rn-box{height:calc(100%"),
    ("на низком экране кнопка окна плашки уходит под прокрутку", "  #qrnCam .rs-dialog .rs-row{min-height:38px;padding:6px 0}\n", ""),
    ("правило стилей — мимо экрана", "#qrnCam .rn-ops{display:flex;flex-direction:column;gap:8px}", ".rn-ops{display:flex;flex-direction:column;gap:8px}"),
)


def _процесс(page):
    r = subprocess.run([sys.executable, os.path.abspath(__file__)], capture_output=True, text=True, timeout=600,
                       env={**os.environ, "AMBAR_OWNER_PAGE": page, "RELABEL_PAGE_QUIET": "1"})
    try:
        return json.loads(r.stdout.splitlines()[-1])
    except (IndexError, ValueError):
        return {"пунктов": 0, "сбой": ["процесс"], "провалы": [f"упал: процесс кончился без ответа: {(r.stderr or r.stdout)[-300:]}"]}


def _испорченная(папка, порча):
    имя, было, стало = порча
    txt = open(СТРАНИЦА, encoding="utf-8").read()
    if txt.count(было) != 1:
        return имя, None, f"образец встречается {txt.count(было)} раз"
    где = tempfile.mkdtemp(dir=папка)
    цель = os.path.join(где, "index.html")
    open(цель, "w", encoding="utf-8").write(txt.replace(было, стало))
    return имя, _процесс(цель), ""


def порчи():
    шапка(f"Ф. Чуткость: {len(ПОРЧИ)} порч")
    with tempfile.TemporaryDirectory() as папка, ThreadPoolExecutor(6) as ex:
        for имя, о, беда in ex.map(lambda p: _испорченная(папка, p), ПОРЧИ):
            if о is None:
                eq(f"Ф порча годится: {имя}", беда, "")
                continue
            # Поймана — провалом пункта при целом сценарии: раздел, упавший на полпути, оставляет
            # пункты без ответа, и такой «провал» ничего не говорит о порче.
            пунктом = [f for f in о["провалы"] if not f.startswith("упал") and not f.startswith("сценарий прошёл")]
            eq(f"Ф поймана ({len(пунктом)}): {имя}", (bool(пунктом) and not о.get("сбой")) or {"сбой": о.get("сбой"), "провалы": о["провалы"][:2]}, True)


def main():
    R = узел()
    if R is None:
        FAIL.append("упал: узел не отработал")
    else:
        проверить(R)
    страница()
    if ТИХО:
        print(json.dumps({"пунктов": ПУНКТОВ[0], "провалы": FAIL, "сбой": [x.split(":")[0] for x in СБОЙ]}, ensure_ascii=False))
        return 1 if FAIL else 0
    if "--без-порч" not in sys.argv[1:] and not FAIL:
        порчи()
    print(f"\nИТОГ: {'все прошли' if not FAIL else f'провалено {len(FAIL)}: {FAIL[:12]}'} — пунктов {ПУНКТОВ[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
