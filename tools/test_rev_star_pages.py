"""Страницы ревизии в STAR — новый вид (пакет владельца «Ревизия · STAR и
приложение водителя», 22 дек 2026): выбор района, лист, отчёт, решения,
удержание, история. Рисует их общий модуль vendor/ambar-rev.js, а что звать на
сервере, что сказать на отказ и куда ведёт «назад», знает блок «Ревизия · новый
вид (STAR)» в owner/index.html. Сервер не менялся — здесь проверяется, что
страницы шлют ему то же, что и раньше, и говорят то, что он ответил.

Исполняются настоящие блок страницы и модуль — на стенде tools/aud_lens_stand.js
(pages: true); сервер стенда отвечает тем, что назначил сценарий, и записывает,
что ему прислали. Кнопки нажимаются настоящие (по их командам data-go), окна
отвечаются их кнопками, форма удержания заполняется как человеком.

  А. Выбор района: состояние и результат каждого района, число ревизий в
     истории, «Не завершена вчера» открывается своим днём, история района —
     раскрытой, «назад» — на «Склад».
  Б. Лист: «Начать ревизию» шлёт start и открывает сканер, «Продолжить» —
     тоже сканер; пока он открыт, экран — его; без сканов «Завершить» не
     нажимается; окно завершения — числа листа, «Пересчёт за …»,
     когда сканировали не сегодня; «Не сейчас» ничего не шлёт; «Завершить» —
     finish и отчёт; отказ сервера — словом, лист перечитан; нет сети — словом.
  В. Отмена ревизии: меню листа, вопрос, «Оставить» ничего не шлёт, «Отменить
     ревизию» — drop, выбор района и «Ревизия отменена · отчёт в бот».
  Г. Решения: коды вне реестра первыми — пока они есть, недостачу не решают;
     «Убрать» — вопрос и alien/drop; «Внести товар» ведёт вносить на тот же
     район; «Без виновного» — вопрос и short без виновного; «Внести на район» —
     over; последним решением ревизия закрыта; «Изменить решение» — short/undo
     и over/undo; сервер ответил alien_first — отчёт перечитан, сказано, с чего
     начать; нет сети — словом, решение не записано.
  Д. Удержание: сумма по прайсу, один человек — who и amount; двое — доли
     поровну, правка доли, «Сходится», split; отказ — «Не удалось сохранить»,
     форма на месте; «Отмена» ничего не шлёт; люди других районов — по выбору.
  Е. «Назад» — ровно на шаг: решения → отчёт → лист → выбор района → «Склад»;
     отчёт из чек-листа закрывает склад.
  Ж. Саморевизия водителя: кто и что написал, «Проверено» — seen и назад с
     сообщением; водитель успел возобновить — так и сказано.
  З. Завершённая ревизия: «Возобновить» и «Новая ревизия» — вопросы, reopen и
     restart, сканер; решения приняты — вопрос говорит, что они снимутся;
     отказ not_last — словом; у ревизии прошлого дня «Новой ревизии» нет.
  И. Отчёта нет: из чек-листа — лист района и «Отчёта нет — ревизия идёт», из
     истории — «Отчёт не найден» и история на месте.
  К. Нет сети на загрузке: «Не удалось загрузить», «Повторить» открывает.
  Л. Смена района из шапки листа: окно «Районы», выбранный район — на месте
     прежнего, «назад» — к выбору района.
  М. Чуткость: каждую порчу блока страницы и модуля ловит провал пункта
     (упавший прогон — не поимка).

    python3 tools/test_rev_star_pages.py            # всё
    python3 tools/test_rev_star_pages.py --без-порч
"""
import json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.environ.get("AMBAR_OWNER_PAGE") or os.path.join(ROOT, "owner", "index.html")
ТИХО = bool(os.environ.get("REV_STAR_QUIET"))
FAIL, N = [], [0]


def скажи(s):
    if not ТИХО:
        print(s)


def eq(имя, дали, ждём):
    N[0] += 1
    ок = дали == ждём
    скажи(("  ok  " if ок else "  FAIL") + f" {имя}" + ("" if ок else f": {дали!r} ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


УЗЕЛ = r"""
const {makeStand} = require(process.argv[2]);
const ROOT = process.argv[3], page = process.argv[4];
const копия = x => JSON.parse(JSON.stringify(x));
const AT = '2026-12-22T09:20:00+00:00';
const ЛЮДИ = {districts: [{code: 'B4', name: 'Четвёртый', operator: 'Оператор Б', drivers: ['Водитель А', {name: 'Водитель В'}]},
                          {code: 'B3', name: 'Третий', operator: 'Оператор Д', drivers: ['Водитель Е']}], seniors: ['Старший Г']};
// Отчёт завершённой ревизии B4: недостача трёх бутылок на 700, одна лишняя, один код вне реестра.
const отчёт = o => ({district: 'd4', district_code: 'B4', district_name: 'Четвёртый', day: '2026-12-22',
  audit: {state: 'pending', date: '2026-12-22', started_at: '2026-12-22T09:00:00+00:00', finished_at: AT, finished_by: 'Проверяющий',
    short: {qty: 3, aed: 700, lines: [{id: 'p1', name: 'Red Label', qty: 2, loss: 400}, {id: 'p2', name: 'Absolut', qty: 1, loss: 300}]},
    over: {qty: 1, lines: [{id: 'p3', name: 'Corona', qty: 1, unit: 1, codes: []}]}},
  totals: {positions: 4, scan_qty: 6, short_qty: 3, short_aed: 700}, rows: [],
  alien: {codes: [{code: 'zz9', done: false}]}, sessions: [], ...(o || {})});
// Стенд со своим сервером: X.ОТЧЁТ / X.ЛИСТ / X.РАЙОНЫ / X.ИСТОРИЯ — что отдавать (не заданы — полка
// стенда), X.ОТКАЗ[ручка] — ответить этим один раз, X.ПОСТ — что прислали, X.пост — свои ответы на действия.
const стенд = () => {
  const X = {РАЙОНЫ: null, ИСТОРИЯ: null, QR: null, ОТЧЁТ: undefined, ЛИСТ: null, ОТКАЗ: {}, ПОСТ: [], пост: null};
  X.S = makeStand({root: ROOT, role: 'star', page, pages: true, T0: Date.UTC(2026, 11, 22, 9, 30), respond: (имя, т, м) => {
    if(м === 'POST' && имя !== '/scan') X.ПОСТ.push([имя, т]);
    if(X.ОТКАЗ[имя]){ const x = X.ОТКАЗ[имя]; delete X.ОТКАЗ[имя]; return x; }
    if(м === 'GET'){
      if(имя === '/api/owner/stock/status' && X.РАЙОНЫ) return {districts: X.РАЙОНЫ};
      if(имя === '/api/owner/stock/audits' && X.ИСТОРИЯ) return {audits: X.ИСТОРИЯ};
      if(имя === '/api/owner/qr' && X.QR) return X.QR;
      if(имя === '/api/owner/staff') return ЛЮДИ;
      if(имя === '/report' && X.ОТЧЁТ !== undefined) return X.ОТЧЁТ ? копия(X.ОТЧЁТ) : {status: 404, body: {error: 'not_found'}};
      if(имя === '/sheet' && X.ЛИСТ) return копия(X.ЛИСТ);
      return undefined; }
    return X.пост ? X.пост(имя, т) : undefined; }});
  // Сервер решений над X.ОТЧЁТ: последнее решение закрывает ревизию.
  X.решения = () => { X.пост = (имя, т) => { const R = X.ОТЧЁТ, a = R && R.audit; if(!a) return undefined;
    const итог = () => { const open = (a.short && !a.short.resolved_at) || (a.over && !a.over.resolved_at) || R.alien.codes.some(c => !c.done);
      a.state = open ? 'pending' : 'closed'; if(open) delete a.closed_at; else a.closed_at = AT; return копия(R); };
    if(имя === '/short'){ if(R.alien.codes.some(c => !c.done)) return {status: 409, body: {error: 'alien_first', left: 1}};
      Object.assign(a.short, {resolved_at: AT, blame: !!т.blame, who: т.split ? т.split.map(x => x.who).join(', ') : т.who || '',
        amount: т.split ? т.split.reduce((s, x) => s + x.amount, 0) : т.amount || 0, split: т.split || null}); return итог(); }
    if(имя === '/over'){ Object.assign(a.over, {resolved_at: AT, moved: 1, restored: 0}); return итог(); }
    if(имя === '/short/undo'){ a.short = {qty: a.short.qty, aed: a.short.aed, lines: a.short.lines}; return итог(); }
    if(имя === '/over/undo'){ a.over = {qty: a.over.qty, lines: a.over.lines}; return итог(); }
    if(имя === '/alien/drop'){ R.alien.codes = R.alien.codes.filter(c => c.code !== т.code); итог();
      return {ok: true, code: т.code, alien_left: R.alien.codes.length, closed: a.state === 'closed'}; }
    return undefined; }; return X; };
  return X;
};
const R = {}, СБОЙ = [], ШУМ = [];
const пункт = async (имя, fn) => { try{ await fn(); }catch(e){ СБОЙ.push(имя + ': ' + String(e && e.stack || e).split('\n').slice(0, 3).join(' | ')); } };

(async () => {
  // ── А. выбор района ──
  await пункт('А', async () => {
    const X = стенд(), S = X.S;
    X.РАЙОНЫ = [{id: 'd1', code: 'B1', name: 'Первый', audit: 'closed', short_qty: 2, short_aed: 500},
                {id: 'd2', code: 'B2', name: 'Второй', audit: 'closed', short_qty: 0, short_aed: 0},
                {id: 'd3', code: 'B3', name: 'Третий', audit: 'idle', audit_open: {day: '2026-12-21', date: '2026-12-21', scans: 12}},
                {id: 'd4', code: 'B4', name: 'Четвёртый', audit: 'running'},
                {id: 'd5', code: 'B5', name: 'Пятый', audit: 'pending'}];
    X.ИСТОРИЯ = [{district: 'd2', district_code: 'B2', district_name: 'Второй', day: '2026-12-22', date: '2026-12-22', state: 'closed', short_qty: 0, over_qty: 0, scan_qty: 30},
                 {district: 'd2', district_code: 'B2', district_name: 'Второй', day: '2026-12-15', date: '2026-12-15', state: 'closed', short_qty: 0, over_qty: 2, scan_qty: 31, over_resolved: true, over_moved: 2}];
    X.QR = {unscanned: {d3: 4}};
    S.G.stkAuditPick(); await S.run(600);
    R.А_открыт = [S.page(), S.view(), S.head(), S.foot()];
    R.А_районы = S.document.querySelectorAll('#rv-ambar .district').map(d => [S.txt(d.querySelector('.choose')), S.txt(d.querySelector('.archive')),
      d.querySelector('.yesterday') ? S.txt(d.querySelector('.yesterday')) : null]);
    R.А_цвета = S.document.querySelectorAll('#rv-ambar .district .flag').map(f => f.className.replace('flag ', ''));
    const n = S.sent().length; R.А_вчера_нажали = S.go('old.2'); await S.run(600);
    R.А_вчера = [S.page(), S.sent().slice(n).filter(x => x.name === '/sheet').map(x => [x.district, x.day]), S.went.slice()];
    S.go('back'); await S.run(400); R.А_назад = S.page();
    const m = S.sent().length; S.go('sheet.3'); await S.run(600);
    R.А_сегодня = [S.page(), S.sent().slice(m).filter(x => x.name === '/sheet').map(x => [x.district, x.day || ''])];
    S.go('back'); await S.run(400);
    S.go('history.1'); await S.run(600);
    R.А_история = [S.page(), S.view(), S.head(),
      S.document.querySelectorAll('#rv-ambar [data-hist] button.entry').map(b => [S.txt(b.querySelector('.grow strong')), b.getAttribute('aria-expanded')]),
      S.document.querySelectorAll('#rv-ambar .hrow').filter(x => S.shown(x) !== null).map(b => S.shown(b))];
    S.go('back'); await S.run(400); R.А_из_истории = S.page();
    S.go('back'); await S.run(400); R.А_на_склад = [S.page(), S.went.slice(-1)[0]];
    ШУМ.push(...S.warnings, ...S.said);
  });

  // ── Б. лист и завершение ──
  await пункт('Б', async () => {
    const X = стенд(), S = X.S, srv = S.srv;
    srv.state = 'idle';
    await S.openSheet();
    R.Б_не_начата = [S.page(), S.head(), S.foot()];
    R.Б_начали = S.go('start'); await S.run(600);
    R.Б_start = [X.ПОСТ.slice(), S.lens(), srv.state];
    S.G.audPage(); await S.run(50); R.Б_под_сканером = S.view();       // лист перерисовали под открытым сканером
    S.press('Вернуться к результату'); await S.run(900);
    R.Б_пусто = [S.page(), S.foot(), S.said2()];
    R.Б_продолжить = [S.go('scan')]; await S.run(100); R.Б_продолжить.push(S.lens(), S.view());
    S.press('Вернуться к результату'); await S.run(900); await S.run(4000);
    for(const c of ['r1', 'r2', 'a1']) srv.scan({code: c, ses: 'h1', rid: c});
    await S.wait(S.G.audRefresh());
    R.Б_идёт = [S.head(), S.foot()];
    const n = X.ПОСТ.length;
    S.go('finish'); await S.run(100); R.Б_окно = S.ask();
    S.answer(false); await S.run(300); R.Б_не_сейчас = [X.ПОСТ.length - n, S.page(), S.ask()];
    // отказ сервера: слово и свежий лист
    X.ОТКАЗ['/finish'] = {status: 409, body: {error: 'no_scans'}};
    let листов = srv.sheets;
    S.go('finish'); await S.run(100); S.answer(true); await S.run(600);
    R.Б_отказ = [X.ПОСТ.slice(n).map(x => x[0]), S.page(), S.said2(), srv.sheets - листов, srv.state];
    // нет сети: слово, лист не перечитывали
    await S.run(5000); S.net.only = c => c.m === 'POST' && c.name === '/finish'; S.net.down = 1; листов = srv.sheets;
    S.go('finish'); await S.run(100); S.answer(true); await S.run(600);
    R.Б_нет_сети = [S.page(), S.said2(), srv.sheets - листов, srv.state]; S.net.only = null;
    // завершили: отчёт
    await S.run(5000); X.пост = имя => имя === '/finish' ? (srv.state = 'pending', X.ОТЧЁТ = отчёт(), копия(X.ОТЧЁТ)) : undefined;
    const k = X.ПОСТ.length;
    S.go('finish'); await S.run(100); S.answer(true); await S.run(700);
    R.Б_завершили = [X.ПОСТ.slice(k), S.page(), S.view(), S.head(), S.foot()];
    R.Б_отчёт = S.body();
    // сканировали вчера — окно называет день пересчёта
    const Y = стенд(), T = Y.S; for(const c of ['r1', 'r2']) T.srv.scan({code: c, ses: 'h1', rid: c});
    Y.ЛИСТ = {...T.srv.body(), scan: {total: 2, odd: 0, at: '2026-12-21 16:00:00'}};
    await T.openSheet(); T.go('finish'); await T.run(100);
    R.Б_пересчёт = T.ask();
    ШУМ.push(...S.warnings, ...S.said, ...T.warnings, ...T.said);
  });

  // ── В. отмена ревизии ──
  await пункт('В', async () => {
    const X = стенд(), S = X.S, srv = S.srv;
    for(const c of ['r1', 'r2', 'a1']) srv.scan({code: c, ses: 'h1', rid: c});
    await S.openSheet();
    S.go('cancel'); await S.run(100);
    R.В_меню = [S.ask(), S.gos()];
    S.go('removeAudit'); await S.run(100); R.В_вопрос = S.ask();
    S.answer(false); await S.run(300); R.В_оставить = [X.ПОСТ.length, S.page(), srv.state];
    // отказ: ревизию уже завершили
    X.ОТКАЗ['/drop'] = {status: 409, body: {error: 'already_finished'}};
    const листов = srv.sheets;
    S.go('cancel'); await S.run(100); S.go('removeAudit'); await S.run(100); S.answer(true); await S.run(600);
    R.В_отказ = [X.ПОСТ.map(x => x[0]), S.page(), S.said2(), srv.sheets - листов];
    await S.run(5000);
    S.go('cancel'); await S.run(100); S.go('removeAudit'); await S.run(100); S.answer(true); await S.run(700);
    R.В_отменили = [X.ПОСТ.slice(-1)[0], S.page(), S.view(), S.said2(), srv.state];
    ШУМ.push(...S.warnings, ...S.said);
  });

  // ── Г. решения ──
  await пункт('Г', async () => {
    const X = стенд().решения(), S = X.S;
    X.ОТЧЁТ = отчёт();
    await S.wait(S.G.audReportOpen('d4', '2026-12-22', 'stock'));
    R.Г_отчёт = [S.page(), S.view(), S.head(), S.foot()];
    S.go('decide'); await S.run(400);
    R.Г_решения = [S.page(), S.view(), S.head(), S.foot(), S.gos(), S.body()];
    // код вне реестра: «Убрать»
    S.go('remove.0'); await S.run(100); R.Г_убрать_вопрос = S.ask();
    S.answer(false); await S.run(300); R.Г_убрать_оставить = [X.ПОСТ.length, S.page()];
    S.go('remove.0'); await S.run(100); S.answer(true); await S.run(500);
    R.Г_убрали = [X.ПОСТ.slice(), S.page(), S.said2(), S.gos(), S.body()];
    // «Без виновного»
    await S.run(5000);
    S.go('company'); await S.run(100); R.Г_списать_вопрос = S.ask();
    S.answer(false); await S.run(300); R.Г_списать_назад = [X.ПОСТ.length, S.page()];
    S.go('company'); await S.run(100); S.answer(true); await S.run(600);
    R.Г_списали = [X.ПОСТ.slice(-1)[0], S.page(), S.head(), S.foot(), S.said2()];
    R.Г_списали_отчёт = S.body();
    // «Внести на B4» — последнее решение: закрыта
    await S.run(5000);
    S.go('decide'); await S.run(400); R.Г_осталось = [S.gos(), S.body()];
    S.go('move'); await S.run(100); R.Г_внести_вопрос = S.ask();
    S.answer(true); await S.run(600);
    R.Г_внесли = [X.ПОСТ.slice(-1)[0], S.page(), S.head(), S.foot(), S.said2(), S.gos().filter(g => /^revert/.test(g))];
    R.Г_закрыта = S.body();
    // «Изменить решение»
    await S.run(5000);
    S.go('undo'); await S.run(400); R.Г_изменить = [S.page(), S.view(), S.head(), S.foot(), S.gos(), S.body()];
    S.go('revert.over'); await S.run(100); R.Г_вернуть_вопрос = S.ask();
    S.answer(false); await S.run(300); R.Г_вернуть_оставить = [X.ПОСТ.slice(-1)[0][0], S.page()];
    S.go('revert.over'); await S.run(100); S.answer(true); await S.run(700);
    R.Г_вернули = [X.ПОСТ.slice(-1)[0], S.page(), S.said2(), S.gos()];
    await S.run(5000);
    // одно решение принято, другое ждёт — внизу отчёта снова «Принять решение»
    S.go('back'); await S.run(400); R.Г_снова_ждёт = [S.page(), S.head(), S.foot()];
    S.go('decide'); await S.run(400); S.go('move'); await S.run(100); S.answer(true); await S.run(600); await S.run(5000);
    S.go('undo'); await S.run(400); S.go('revert.short'); await S.run(100); R.Г_снять_вопрос = S.ask();
    S.answer(true); await S.run(700);
    R.Г_сняли = [X.ПОСТ.slice(-1)[0], S.page(), S.said2(), S.gos()];
    // нет сети на решении: слово, решение не записано, страница та же
    await S.run(5000); S.net.only = c => c.m === 'POST'; S.net.down = 1;
    S.go('company'); await S.run(100); S.answer(true); await S.run(600);
    R.Г_нет_сети = [S.page(), S.said2(), !!X.ОТЧЁТ.audit.short.resolved_at]; S.net.only = null;
    // «Внести товар» — вносить на тот же район
    const Y = стенд().решения(), T = Y.S; Y.ОТЧЁТ = отчёт();
    await T.wait(T.G.audReportOpen('d4', '2026-12-22', 'stock')); T.go('decide'); await T.run(400);
    T.go('register'); await T.run(200);
    R.Г_внести_товар = [T.went.slice(), T.eval('QR_WANT'), T.eval('QR_WANT_NEW')];
    // сервер: сначала коды (страница открыта раньше, чем код появился)
    const Z = стенд().решения(), U = Z.S; Z.ОТЧЁТ = отчёт({alien: {codes: []}});
    await U.wait(U.G.audReportOpen('d4', '2026-12-22', 'stock')); U.go('decide'); await U.run(400);
    R.Г_до_кода = U.gos();
    Z.ОТЧЁТ.alien.codes.push({code: 'zz9', done: false});
    U.go('company'); await U.run(100); U.answer(true); await U.run(700);
    R.Г_сначала_коды = [Z.ПОСТ.map(x => x[0]), U.page(), U.said2(), U.gos(), !!Z.ОТЧЁТ.audit.short.resolved_at];
    ШУМ.push(...S.warnings, ...S.said, ...T.warnings, ...T.said, ...U.warnings, ...U.said);
  });

  // ── Д. удержание ──
  await пункт('Д', async () => {
    const X = стенд().решения(), S = X.S;
    X.ОТЧЁТ = отчёт({alien: {codes: []}});
    X.ОТЧЁТ.audit.over = null;
    const dh = (k, кто) => S.document.querySelectorAll('#rv-ambar [data-dh="' + k + '"]').filter(b => !кто || b.getAttribute('data-person') === кто);
    const форма = () => ({кнопка: (b => S.txt(b) + (b.disabled ? ' (нельзя)' : ''))(S.one('#rv-ambar .dh-submit')),
      слово: (f => f.hidden ? null : S.txt(f))(S.one('#rv-ambar .dh-feedback')), выбрано: S.txt(S.one('#rv-ambar .dh-people .dh-top small')),
      сумма: S.one('#rv-ambar .dh-total input').value, подсказка: S.txt(S.one('#rv-ambar .dh-tip')),
      люди: S.document.querySelectorAll('#rv-ambar .dh-members [data-dh="person"]').map(b => S.txt(b) + (b.getAttribute('aria-pressed') === 'true' ? ' ✓' : '')),
      доли: S.document.querySelectorAll('#rv-ambar .dh-line input').map(i => i.getAttribute('data-share') + ' = ' + i.value)});
    await S.wait(S.G.audReportOpen('d4', '2026-12-22', 'stock'));
    S.go('decide'); await S.run(400); S.go('deduct'); await S.run(600);
    R.Д_форма = [S.page(), S.view(), S.head(), форма()];
    S.tap(dh('person', 'Водитель А')[0]); await S.run(50); R.Д_один = форма();
    S.tap(dh('submit')[0]); await S.run(600);
    R.Д_удержали = [X.ПОСТ.slice(), S.page(), S.head(), S.foot(), S.said2()];
    R.Д_удержали_отчёт = S.body();
    // снять («Изменить» в сообщении) и удержать с двоих
    S.go('revert.short'); await S.run(100); R.Д_снять_вопрос = S.ask(); S.answer(true); await S.run(700);
    await S.run(5000);
    S.go('deduct'); await S.run(600);
    S.tap(dh('person', 'Водитель А')[0]); await S.run(50); S.tap(dh('person', 'Водитель В')[0]); await S.run(50);
    R.Д_двое = форма();
    S.type('#rv-ambar .dh-total input', '601'); await S.run(50); R.Д_сумма = форма();
    S.type(S.document.querySelectorAll('#rv-ambar .dh-line input')[0], '400'); await S.run(50); R.Д_лишние = форма();
    S.type(S.document.querySelectorAll('#rv-ambar .dh-line input')[1], '201'); await S.run(50); R.Д_сходится = форма();
    S.type('#rv-ambar .dh-note input', 'смена 21 декабря'); await S.run(50);
    X.ОТКАЗ['/short'] = {status: 500, body: {error: 'boom'}};
    const n = X.ПОСТ.length;
    S.tap(dh('submit')[0]); await S.run(600);
    R.Д_отказ = [X.ПОСТ.length - n, S.page(), форма().слово, форма().кнопка, !!X.ОТЧЁТ.audit.short.resolved_at];
    S.tap(dh('submit')[0]); await S.run(600);
    R.Д_с_двоих = [X.ПОСТ.slice(-1)[0], S.page(), S.head(), S.said2()];
    R.Д_с_двоих_отчёт = S.body();
    // «Отмена» ничего не шлёт
    S.go('revert.short'); await S.run(100); S.answer(true); await S.run(700); await S.run(5000);
    S.go('deduct'); await S.run(600); const k = X.ПОСТ.length;
    S.tap(dh('cancel')[0]); await S.run(400); R.Д_отмена = [X.ПОСТ.length - k, S.page()];
    // люди другого района и старшие — по выбору
    S.go('deduct'); await S.run(600); S.tap(dh('groups')[0]); await S.run(50);
    R.Д_группы = dh('district').map(b => S.txt(b));
    S.tap(dh('district')[1]); await S.run(50); R.Д_другой_район = форма().люди;
    ШУМ.push(...S.warnings, ...S.said);
  });

  // ── Е. «назад» — ровно на шаг ──
  await пункт('Е', async () => {
    const X = стенд().решения(), S = X.S, srv = S.srv;
    srv.state = 'pending'; X.ОТЧЁТ = отчёт();
    X.РАЙОНЫ = srv.areas();
    S.G.stkAuditPick(); await S.run(600);
    const путь = [S.page()];
    S.go('sheet.1'); await S.run(600); путь.push(S.page());
    S.go('report'); await S.run(600); путь.push(S.page());
    S.go('decide'); await S.run(400); путь.push(S.page());
    for(let i = 0; i < 3; i++){ S.go('back'); await S.run(500); путь.push(S.page()); }
    R.Е_путь = путь; R.Е_до_склада = S.went.filter(x => !/^район:/.test(x));
    S.go('back'); await S.run(500); R.Е_склад = [S.page(), S.went.filter(x => !/^район:/.test(x)), !!S.one('#stkOv.rvn')];
    // из чек-листа: «назад» с отчёта закрывает склад
    const Y = стенд(), T = Y.S; Y.ОТЧЁТ = отчёт();
    await T.wait(T.G.audReportOpen('d4', '2026-12-22', 'checklist'));
    R.Е_из_чеклиста = [T.page(), T.gos().includes('back')];
    T.go('back'); await T.run(500); R.Е_закрыли = T.went.filter(x => !/^район:/.test(x));
    ШУМ.push(...S.warnings, ...S.said, ...T.warnings, ...T.said);
  });

  // ── Ж. саморевизия водителя ──
  await пункт('Ж', async () => {
    const свой = () => отчёт({day: '2026-12-22.d01', driver: true, alien: {codes: []},
      audit: {state: 'pending', date: '2026-12-22', started_at: '2026-12-22T09:00:00+00:00', finished_at: AT, finished_by: 'Водитель А', finished_kind: 'driver',
              note: 'Две коробки <в машине>', short: {qty: 2, aed: 400, lines: [{id: 'p1', name: 'Red Label', qty: 2, loss: 400}]}, over: null}});
    const X = стенд(), S = X.S; X.ОТЧЁТ = свой(); X.пост = имя => имя === '/seen' ? {ok: true} : undefined;
    await S.wait(S.G.audReportOpen('d4', '2026-12-22.d01', 'checklist'));
    R.Ж_отчёт = [S.page(), S.head(), S.foot(), S.gos().filter(g => /decide|company|deduct|move/.test(g)), S.body()];
    R.Ж_разметка = S.one('#stkMid').innerHTML.includes('<в машине>');
    S.go('checked'); await S.run(600);
    R.Ж_проверено = [X.ПОСТ.slice(), S.said.slice(), S.went.filter(x => !/^район:/.test(x))];
    // водитель успел возобновить
    const Y = стенд(), T = Y.S; Y.ОТЧЁТ = свой(); Y.ОТКАЗ['/seen'] = {status: 409, body: {error: 'not_finished'}};
    await T.wait(T.G.audReportOpen('d4', '2026-12-22.d01', 'checklist'));
    T.go('checked'); await T.run(600);
    R.Ж_возобновил = [Y.ПОСТ.map(x => x[0]), T.said.slice(), T.went.filter(x => !/^район:/.test(x))];
    ШУМ.push(...S.warnings, ...T.warnings);
  });

  // ── З. завершённая ревизия: возобновить и новая ──
  await пункт('З', async () => {
    const X = стенд(), S = X.S, srv = S.srv;
    for(const c of ['r1', 'r2', 'a1']) srv.scan({code: c, ses: 'h1', rid: c});
    srv.state = 'pending';
    await S.openSheet();
    R.З_лист = [S.head(), S.foot(), S.gos().includes('report')];
    S.go('reopen'); await S.run(100); R.З_возобновить_вопрос = S.ask();
    S.answer(false); await S.run(300); R.З_назад = [X.ПОСТ.length, S.page(), srv.state];
    X.ОТКАЗ['/reopen'] = {status: 409, body: {error: 'not_last'}};
    S.go('reopen'); await S.run(100); S.answer(true); await S.run(600);
    R.З_отказ = [X.ПОСТ.map(x => x[0]), S.page(), S.said2(), S.lens(), srv.state];
    await S.run(5000);
    S.go('reopen'); await S.run(100); S.answer(true); await S.run(900);
    R.З_возобновили = [X.ПОСТ.slice(-1)[0], srv.state, S.lens()];
    S.press('Вернуться к результату'); await S.run(900);
    R.З_идёт = [S.page(), S.foot()];
    // новая: прежняя остаётся, ключ новой называет сервер
    srv.state = 'pending'; await S.wait(S.G.audRefresh());
    const n = X.ПОСТ.length, m = S.sent().length;
    S.go('new'); await S.run(100); R.З_новая_вопрос = S.ask();
    S.answer(true); await S.run(900);
    R.З_новая = [X.ПОСТ.slice(n), srv.state, srv.day, S.lens(), S.sent().slice(m).filter(x => x.name === '/sheet').map(x => x.day || '')];
    // решения приняты — вопрос говорит, что они снимутся
    const Y = стенд(), T = Y.S; T.srv.state = 'closed';
    Y.ЛИСТ = {...T.srv.body()}; Y.ЛИСТ.audit = {...Y.ЛИСТ.audit, state: 'closed', short: {qty: 1, lines: [], resolved_at: AT}};
    await T.openSheet(); T.go('reopen'); await T.run(100); R.З_решённая_вопрос = T.ask();
    // ревизия прошлого дня: «Новой ревизии» нет
    const Z = стенд(), U = Z.S; U.srv.state = 'pending'; U.srv.day = '2026-12-20';
    await U.openSheet({day: '2026-12-20'});
    R.З_прошлый_день = [U.foot(), U.gos().includes('new')];
    ШУМ.push(...S.warnings, ...S.said, ...T.warnings, ...T.said, ...U.warnings, ...U.said);
  });

  // ── И. отчёта нет ──
  await пункт('И', async () => {
    const X = стенд(), S = X.S; X.ОТЧЁТ = null;                 // сервер: отчёта нет, ревизия района идёт
    await S.wait(S.G.audReportOpen('d4', '2026-12-22', 'checklist')); await S.run(600);
    R.И_из_чеклиста = [S.page(), S.view(), S.head(), S.said2(), S.said.slice()];
    S.go('back'); await S.run(500); R.И_назад = S.went.filter(x => !/^район:/.test(x));
    const Y = стенд(), T = Y.S; Y.ОТЧЁТ = null;
    Y.ИСТОРИЯ = [{district: 'd4', district_code: 'B4', district_name: 'Четвёртый', day: '2026-12-15', date: '2026-12-15', state: 'closed', short_qty: 0, over_qty: 0, scan_qty: 30}];
    await T.wait(T.G.stkAudits()); T.go('fold.d4'); await T.run(300);
    T.go('report.0'); await T.run(700);
    R.И_из_истории = [T.page(), T.said2(), T.sent().filter(x => x.name === '/report').map(x => [x.district, x.day])];
    ШУМ.push(...S.warnings, ...T.warnings, ...T.said);
  });

  // ── К. нет сети на загрузке ──
  await пункт('К', async () => {
    const X = стенд(), S = X.S;
    S.net.down = 9;
    S.G.stkAuditPick(); await S.run(900);
    R.К_сбой = [S.page(), S.body(), S.gos()];
    S.net.down = 0; S.go('retry'); await S.run(900);
    R.К_повторили = [S.page(), S.document.querySelectorAll('#rv-ambar .district').length];
    // остаток без QR и история не пришли — районы всё равно на экране, неизвестных чисел на них нет
    const Y = стенд(), T = Y.S;
    Y.РАЙОНЫ = [{id: 'd3', code: 'B3', name: 'Третий', audit: 'idle'}];
    Y.ОТКАЗ['/api/owner/qr'] = {status: 500, body: {error: 'boom'}}; Y.ОТКАЗ['/api/owner/stock/audits'] = {status: 500, body: {error: 'boom'}};
    T.G.stkAuditPick(); await T.run(900);
    R.К_без_остатка = [T.page(), T.document.querySelectorAll('#rv-ambar .district').map(d => [T.txt(d.querySelector('.choose')), T.txt(d.querySelector('.archive'))])];
    ШУМ.push(...S.warnings, ...S.said, ...T.warnings, ...T.said);
  });

  // ── Л. смена района из шапки ──
  await пункт('Л', async () => {
    const X = стенд(), S = X.S;
    S.G.stkAuditPick(); await S.run(600); S.go('sheet.1'); await S.run(600);
    S.go('picker'); await S.run(200);
    R.Л_окно = [S.ask(), S.gos()];
    const n = S.sent().length; S.go('pick.2'); await S.run(700);
    R.Л_выбрали = [S.page(), S.sent().slice(n).filter(x => x.name === '/sheet').map(x => [x.district, x.day || '']), S.went.slice(-1)[0]];
    S.go('back'); await S.run(500); R.Л_назад = S.page();
    // тот же район — окно закрыто, запроса нет
    S.go('sheet.1'); await S.run(600); S.go('picker'); await S.run(200);
    const k = S.sent().length; S.go('pick.1'); await S.run(500);
    R.Л_тот_же = [S.page(), S.sent().length - k, S.ask()];
    // из отчёта: под листом нового района — выбор района, а не прежний район
    S.srv.state = 'pending'; await S.wait(S.G.audRefresh());
    S.go('report'); await S.run(600); S.go('picker'); await S.run(200); S.go('pick.0'); await S.run(700);
    const стр = [S.page()]; S.go('back'); await S.run(500); стр.push(S.page());
    R.Л_из_отчёта = стр;
    S.go('sheet.1'); await S.run(600); S.go('picker'); await S.run(200); S.go('allAreas'); await S.run(300);
    R.Л_все_районы = [S.page(), S.went.filter(x => !/^район:stk:d/.test(x)), !!S.one('#stkOv.rvn')];
    ШУМ.push(...S.warnings, ...S.said);
  });

  R.СБОЙ = СБОЙ; R.ШУМ = ШУМ;
  console.log(JSON.stringify(R));
})().catch(e => { console.error(e); process.exit(1); });
"""


def сценарий():
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(УЗЕЛ); js = f.name
    try:
        p = subprocess.run(["node", js, os.path.join(ROOT, "tools", "aud_lens_stand.js"), ROOT, PAGE], capture_output=True, text=True, timeout=240)
    finally:
        os.unlink(js)
    if p.returncode != 0 or not p.stdout.strip():
        скажи("  FAIL узел не отработал: " + (p.stderr or p.stdout).strip()[-900:]); FAIL.append("упал: узел"); return None
    return json.loads(p.stdout.strip().splitlines()[-1])


def проверки(R):
    if os.environ.get("REV_STAR_DUMP"):
        for key, v in R.items(): print("   ", key, "=", json.dumps(v, ensure_ascii=False)[:1600])
    g = R.get
    B4 = ["B4 · Четвёртый", "Отчёт · Ждёт решения"]
    ключ = {"district": "d4", "day": "2026-12-22", "as": "Старший"}
    eq("сценарий дошёл до конца; предупреждений и сообщений мимо страниц нет", (R["СБОЙ"], R["ШУМ"]), ([], []))

    скажи("А. Выбор района")
    eq("открыт выбор района, нижней панели нет", g("А_открыт"), ["areas", "audit-pick", ["Ревизия", "Склад"], []])
    eq("у района — состояние и результат; у не начатой — сколько без QR; история — числом, пустая — прочерком", g("А_районы"),
       [["B1 Первый Закрыта Недостача 500 AED", "—", None], ["B2 Второй Закрыта Всё сошлось", "2", None],
        ["B3 Третий Не начата Без QR · 4", "—", "Не завершена вчера 12 сканов"], ["B4 Четвёртый Идёт", "—", None],
        ["B5 Пятый Ждёт решения", "—", None]])
    eq("цвет состояния: закрыта — зелёным, не начата — серым, идёт — золотым, ждёт решения — красным", g("А_цвета"),
       ["green", "green", "dim", "gold", "red"])
    eq("«Не завершена вчера» открывает лист её днём, район запомнен", (g("А_вчера_нажали"), g("А_вчера")),
       (True, ["sheet", [["d3", "2026-12-21"]], ["район:stk:d3"]]))
    eq("«назад» с листа — к выбору района; район открывается без дня — сегодняшняя ревизия", (g("А_назад"), g("А_сегодня")),
       ("areas", ["sheet", [["d4", ""]]]))
    eq("история района из выбора: его район раскрыт, остальные свёрнуты; строки — день, итог, сканы", g("А_история"),
       ["history", "audits", ["История ревизий", "С 15 декабря"],
        [["Первый", "false"], ["Второй", "true"], ["Третий", "false"], ["Четвёртый", "false"], ["Пятый", "false"]],
        ["Сегодня Всё сошлось 30 сканов", "15 декабря Излишки 2 Внесено на B2 · перевезено 2 · возвращено 0 31 скан"]])
    eq("«назад» из истории — к выбору района, оттуда — на «Склад»", (g("А_из_истории"), g("А_на_склад")), ("areas", [None, "stkPicker"]))

    скажи("Б. Лист и завершение")
    eq("не начата: одна кнопка", g("Б_не_начата"), ["sheet", ["B4 · Четвёртый", "Не начата"], ["Начать ревизию"]])
    eq("«Начать ревизию»: start с районом и днём листа, открыт сканер", (g("Б_начали"), g("Б_start")),
       (True, [[["/start", ключ]], True, "running"]))
    eq("пока открыт сканер, экран — его, даже если лист под ним перерисован", g("Б_под_сканером"), "scan")
    eq("вышли без сканов: «Завершить» не нажимается, сказано «Новых сканов нет»", g("Б_пусто"),
       ["sheet", ["Завершить (нельзя)", "Продолжить"], "Новых сканов нет"])
    eq("«Продолжить» открывает сканер", g("Б_продолжить"), [True, True, "scan"])
    eq("сканы есть: шапка листа и обе кнопки", g("Б_идёт"), [["B4 · Четвёртый", "Идёт с 13:00 · Проверяющий"], ["Завершить", "Продолжить"]])
    eq("окно завершения — числа листа", g("Б_окно"),
       "Завершить ревизию? Учтено / На складе 3 / 9 Недостача 6 ед. Излишки 0 бутылок Не сейчас Завершить")
    eq("«Не сейчас» ничего не шлёт, лист на месте", g("Б_не_сейчас"), [0, "sheet", None])
    eq("отказ сервера: причина словом, лист перечитан, ревизия идёт", g("Б_отказ"),
       [["/finish"], "sheet", "Не отсканировано ни одной бутылки", 1, "running"])
    eq("нет сети: «Не удалось завершить», лист не трогали", g("Б_нет_сети"), ["sheet", "Не удалось завершить", 0, "running"])
    eq("«Завершить»: finish с районом и днём листа — и сразу отчёт", g("Б_завершили"),
       [[["/finish", ключ]], "report", "report", B4, ["Принять решение"]])
    eq("отчёт: коды вне реестра первыми, недостача с ценами, излишки", g("Б_отчёт"),
       "B4 · Четвёртый Отчёт · Ждёт решения Есть расхождения 22 декабря · 4 позиции · 6 сканов Недостача 3 700 AED Излишки 1 бутылка "
       "Неизвестные QR 1 вне реестра Итог Подходы 0 Неизвестные QR Осталось 1 zz9 Нет в реестре Убрать Недостача 3 бутылки "
       "Red Label −2 400 AED Absolut −1 300 AED Излишки 1 бутылка Corona +1 Принять решение")
    eq("сканировали вчера — окно называет день пересчёта", g("Б_пересчёт"),
       "Завершить ревизию? Пересчёт за 21 декабря Учтено / На складе 2 / 9 Недостача 7 ед. Излишки 0 бутылок Не сейчас Завершить")

    скажи("В. Отмена ревизии")
    eq("меню листа: одно действие", g("В_меню"), ["Ревизия Отменить ревизию B4 · Четвёртый · 22 декабря", ["dismiss", "removeAudit"]])
    eq("вопрос: сколько сканов пропадёт и что будет", g("В_вопрос"),
       "Отменить ревизию? 3 скана · 22 декабря Итог уйдёт в бот. Склад не изменится. Оставить Отменить ревизию")
    eq("«Оставить» ничего не шлёт", g("В_оставить"), [0, "sheet", "running"])
    eq("отказ сервера: причина словом, лист перечитан", g("В_отказ"), [["/drop"], "sheet", "Эта ревизия уже завершена", 1])
    eq("«Отменить ревизию»: drop — и выбор района с сообщением", g("В_отменили"),
       [["/drop", ключ], "areas", "audit-pick", "Ревизия отменена · отчёт в бот", "idle"])

    скажи("Г. Решения")
    eq("отчёт ждёт решения", g("Г_отчёт"), ["report", "report", B4, ["Принять решение"]])
    eq("решения: коды вне реестра первыми; пока они есть, недостачу не решают — так и сказано; излишки решать можно", g("Г_решения"),
       ["decide", "aud-decide", ["Решения", "B4 · Четвёртый · 22 декабря"], ["Позже"],
        ["back", "remove.0", "register", "fold.over", "move", "back"],
        "Решения B4 · Четвёртый · 22 декабря Неизвестные QR Осталось 1 zz9 Нет в реестре Убрать Внести товар "
        "Излишки 1 бутылка Corona +1 Внести на B4 Недостача Сначала разберите неизвестные QR. Позже"])
    eq("«Убрать» — вопрос с кодом", g("Г_убрать_вопрос"),
       "Убрать код из итога? zz9 · нет в реестре Если бутылка на полке, выберите «Внести товар». Оставить Убрать")
    eq("«Оставить» ничего не шлёт", g("Г_убрать_оставить"), [0, "decide"])
    eq("«Убрать»: alien/drop с кодом; страница решений на месте, недостачу теперь решают", g("Г_убрали"),
       [[["/alien/drop", {**ключ, "code": "zz9"}]], "decide", "Код убран из итога",
        ["back", "fold.short", "company", "deduct", "fold.over", "move", "back"],
        "Решения B4 · Четвёртый · 22 декабря Недостача 3 бутылки Red Label −2 400 AED Absolut −1 300 AED По прайсу 700 AED "
        "Без виновного Удержать с виновного Излишки 1 бутылка Corona +1 Внести на B4 Позже"])
    eq("«Без виновного» — вопрос: сколько и на сколько", g("Г_списать_вопрос"), "Списать без виновного? 3 бутылки · 700 AED за счёт компании Назад Списать")
    eq("«Назад» ничего не шлёт", g("Г_списать_назад"), [1, "decide"])
    eq("«Списать»: short без виновного; назад в отчёт, сказано, что сделано, «Изменить» под рукой; излишки ещё ждут", g("Г_списали"),
       [["/short", {**ключ, "blame": False}], "report", B4, ["Принять решение"], "Списано за счёт компании Изменить"])
    eq("в отчёте у недостачи — решение", "Absolut −1 300 AED Без виновного · за счёт компании Излишки 1 бутылка" in (g("Г_списали_отчёт") or ""), True)
    eq("на «Решениях» остались только излишки", g("Г_осталось"),
       [["back", "fold.over", "move", "back"], "Решения B4 · Четвёртый · 22 декабря Излишки 1 бутылка Corona +1 Внести на B4 Позже"])
    eq("«Внести на B4» — вопрос", g("Г_внести_вопрос"), "Внести излишки? 1 бутылка · B4 · Четвёртый Назад Внести")
    eq("«Внести»: over; последнее решение — ревизия закрыта, внизу «Изменить решение», «Изменить» снимает это решение", g("Г_внесли"),
       [["/over", ключ], "report", ["B4 · Четвёртый", "Отчёт · Закрыта 13:20"], ["Изменить решение"], "Внесено на B4 · Закрыта Изменить", ["revert.over"]])
    eq("в закрытом отчёте — оба решения", "Без виновного · за счёт компании Излишки 1 бутылка Corona +1 Внесено на B4 · перевезено 1 · возвращено 0" in (g("Г_закрыта") or ""), True)
    eq("«Изменить решение»: оба решения строками", g("Г_изменить"),
       ["undo", "aud-undo", ["Изменить решение", "B4 · Четвёртый"], ["Оставить"], ["back", "revert.short", "revert.over", "back"],
        "Изменить решение B4 · Четвёртый Недостача Без виновного · за счёт компании Излишки Внесено на B4 · перевезено 1 · возвращено 0 Оставить"])
    eq("«Вернуть излишки?» — вопрос; «Оставить» ничего не шлёт", (g("Г_вернуть_вопрос"), g("Г_вернуть_оставить")),
       ("Вернуть излишки? Бутылки вернутся на прежние районы, списания восстановятся. Оставить Вернуть", ["/over", "undo"]))
    eq("«Вернуть»: over/undo; открыты решения — излишки снова решают", g("Г_вернули"),
       [["/over/undo", ключ], "decide", "Излишки возвращены", ["back", "fold.over", "move", "back"]])
    eq("одно решение принято, другое ждёт — отчёт снова «Ждёт решения»", g("Г_снова_ждёт"), ["report", B4, ["Принять решение"]])
    eq("«Снять решение?» по списанию за счёт компании", g("Г_снять_вопрос"), "Снять решение? Списание за счёт компании отменится. Оставить Снять")
    eq("«Снять»: short/undo; открыты решения — недостачу снова решают", g("Г_сняли"),
       [["/short/undo", ключ], "decide", "Решение снято", ["back", "fold.short", "company", "deduct", "back"]])
    eq("нет сети: сказано, решение не записано, страница та же", g("Г_нет_сети"), ["decide", "Не удалось — попробуйте ещё раз", False])
    eq("«Внести товар»: вносить новым товаром на тот же район", g("Г_внести_товар"), [["район:qr:d4", "accOpen:qr"], "d4", True])
    eq("код вне реестра появился, пока страница была открыта: сервер отказал — отчёт перечитан, коды первыми, сказано, с чего начать",
       (g("Г_до_кода"), g("Г_сначала_коды")),
       (["back", "fold.short", "company", "deduct", "fold.over", "move", "back"],
        [["/short"], "decide", "Сначала разберите неизвестные QR", ["back", "remove.0", "register", "fold.over", "move", "back"], False]))

    скажи("Д. Удержание")
    пусто = {"кнопка": "Удержать (нельзя)", "слово": None, "выбрано": "Можно нескольких", "сумма": "700",
             "подсказка": "3 бутылки · по прайсу 700 AED", "люди": ["Оператор Б", "Водитель А", "Водитель В"], "доли": []}
    eq("форма: сумма по прайсу, люди района ревизии, пока никого — «Удержать» не нажимается", g("Д_форма"),
       ["hold", "aud-hold", ["Удержание", "B4 · Четвёртый"], пусто])
    eq("выбран один — можно удержать", g("Д_один"), {**пусто, "кнопка": "Удержать", "выбрано": "Выбрано · 1", "люди": ["Оператор Б", "Водитель А ✓", "Водитель В"]})
    eq("«Удержать»: short с виновным и суммой; отчёт закрыт, сказано, сколько и с кого", g("Д_удержали"),
       [[["/short", {**ключ, "blame": True, "who": "Водитель А", "amount": 700, "note": ""}]], "report",
        ["B4 · Четвёртый", "Отчёт · Закрыта 13:20"], ["Изменить решение"], "Удержано 700 AED · Водитель А · Закрыта Изменить"])
    eq("в отчёте у недостачи — удержание", "Absolut −1 300 AED Удержано 700 AED · Водитель А Изменить решение" in (g("Д_удержали_отчёт") or ""), True)
    eq("«Изменить» в сообщении — вопрос про это удержание", g("Д_снять_вопрос"),
       "Снять решение? Удержано 700 AED · Водитель А. Удержание снимется. Водитель получит уведомление. Оставить Снять")
    двое = {**пусто, "кнопка": "Удержать", "выбрано": "Выбрано · 2", "люди": ["Оператор Б", "Водитель А ✓", "Водитель В ✓"]}
    eq("двое — доли поровну, «Сходится»", g("Д_двое"), {**двое, "слово": "Сходится · 700 из 700 AED", "доли": ["Водитель А = 350", "Водитель В = 350"]})
    eq("сумму поменяли — доли пересчитаны, остаток первому", g("Д_сумма"),
       {**двое, "сумма": "601", "слово": "Сходится · 601 из 601 AED", "доли": ["Водитель А = 301", "Водитель В = 300"]})
    eq("доли больше суммы — «Лишние», удержать нельзя", g("Д_лишние"),
       {**двое, "сумма": "601", "кнопка": "Удержать (нельзя)", "слово": "Лишние 99 AED", "доли": ["Водитель А = 400", "Водитель В = 300"]})
    eq("доли сошлись — можно", g("Д_сходится"), {**двое, "сумма": "601", "слово": "Сходится · 601 из 601 AED", "доли": ["Водитель А = 400", "Водитель В = 201"]})
    eq("отказ сервера: «Не удалось сохранить», форма на месте, кнопка снова нажимается, решение не записано", g("Д_отказ"),
       [1, "hold", "Не удалось сохранить", "Удержать", False])
    eq("с двоих: who — первый, amount — вся сумма, split — доли, комментарий", g("Д_с_двоих"),
       [["/short", {**ключ, "blame": True, "who": "Водитель А", "amount": 601, "note": "смена 21 декабря",
                    "split": [{"who": "Водитель А", "amount": 400}, {"who": "Водитель В", "amount": 201}]}],
        "report", ["B4 · Четвёртый", "Отчёт · Закрыта 13:20"], "Удержано 601 AED · Водитель А, Водитель В · Закрыта Изменить"])
    eq("в отчёте — кто сколько", "Удержано 601 AED · Водитель А 400, Водитель В 201" in (g("Д_с_двоих_отчёт") or ""), True)
    eq("«Отмена» ничего не шлёт и возвращает к решениям", g("Д_отмена"), [0, "decide"])
    eq("люди другого района и старшие — по выбору", (g("Д_группы"), g("Д_другой_район")),
       (["B4 Четвёртый", "B3 Третий", "Старшие"], ["Оператор Д", "Водитель Е"]))

    скажи("Е. «Назад» — ровно на шаг")
    eq("решения → отчёт → лист → выбор района, склад под ними не трогали", (g("Е_путь"), g("Е_до_склада")),
       (["areas", "sheet", "report", "decide", "report", "sheet", "areas"], []))
    eq("с выбора района — на «Склад», новый вид снят", g("Е_склад"), [None, ["stkPicker"], False])
    eq("отчёт из чек-листа: «назад» закрывает склад (он вернёт в чек-лист)", (g("Е_из_чеклиста"), g("Е_закрыли")), (["report", True], ["closeStock"]))

    скажи("Ж. Саморевизия водителя")
    eq("отчёт: кто завершил и что написал, решений нет, внизу «Проверено»", g("Ж_отчёт"),
       ["report", ["B4 · Четвёртый", "Саморевизия · Завершена 13:20"], ["Проверено"], [],
        "B4 · Четвёртый Саморевизия · Завершена 13:20 Есть расхождения 22 декабря · 4 позиции · 6 сканов Водитель · Водитель А "
        "«Две коробки <в машине>» Недостача 2 400 AED Излишки 0 бутылок Итог Подходы 0 Недостача 2 бутылки Red Label −2 400 AED Проверено"])
    eq("комментарий водителя — текстом, не разметкой", g("Ж_разметка"), False)
    eq("«Проверено»: seen с ключом ревизии водителя; назад в чек-лист с сообщением", g("Ж_проверено"),
       [[["/seen", {"district": "d4", "day": "2026-12-22.d01", "as": "Старший"}]], ["Саморевизия проверена"], ["closeStock"]])
    eq("водитель успел возобновить: так и сказано, отчёт закрыт", g("Ж_возобновил"), [["/seen"], ["Водитель возобновил ревизию"], ["closeStock"]])

    скажи("З. Завершённая ревизия: возобновить и новая")
    eq("лист завершённой: «Возобновить» и «Новая ревизия», отчёт — кнопкой", g("З_лист"),
       [["B4 · Четвёртый", "Ждёт решения"], ["Возобновить", "Новая ревизия"], True])
    eq("«Возобновить» — вопрос; «Назад» ничего не шлёт", (g("З_возобновить_вопрос"), g("З_назад")),
       ("Возобновить ревизию? Пересчёт запишется заново при завершении. Назад Возобновить", [0, "sheet", "pending"]))
    eq("отказ: после этой ревизии была другая — словом, сканер не открыт", g("З_отказ"),
       [["/reopen"], "sheet", "После этой ревизии уже была другая", False, "pending"])
    eq("«Возобновить»: reopen — и сканер", g("З_возобновили"), [["/reopen", ключ], "running", True])
    eq("вышли из сканера — лист идущей ревизии", g("З_идёт"), ["sheet", ["Завершить", "Продолжить"]])
    eq("«Новая ревизия» — вопрос; restart, лист перечитан без дня (ключ новой называет сервер), сканер", (g("З_новая_вопрос"), g("З_новая")),
       ("Новая ревизия? Предыдущий итог останется в отчёте. Назад Начать", [[["/restart", ключ]], "running", "2026-12-22.02", True, [""]]))
    eq("решения приняты — вопрос говорит, что они снимутся", g("З_решённая_вопрос"),
       "Возобновить ревизию? Удержания снимутся, перемещения вернутся. Пересчёт запишется заново. Назад Возобновить")
    eq("у ревизии прошлого дня «Новой ревизии» нет", g("З_прошлый_день"), [["Возобновить"], False])

    скажи("И. Отчёта нет")
    eq("из чек-листа: открыт лист района и сказано, что ревизия идёт", g("И_из_чеклиста"),
       ["sheet", "sheet", ["B4 · Четвёртый", "Идёт с 13:00 · Проверяющий"], "Отчёта нет — ревизия идёт", []])
    eq("«назад» с него — туда же, откуда пришли", g("И_назад"), ["closeStock"])
    eq("из истории: история на месте, «Отчёт не найден»; отчёт просили по дню строки", g("И_из_истории"),
       ["history", "Отчёт не найден", [["d4", "2026-12-15"]]])

    скажи("К. Нет сети на загрузке")
    eq("«Не удалось загрузить» с «Повторить»", g("К_сбой"),
       ["areas", "Ревизия Не удалось загрузить Проверьте подключение к сети. Повторить", ["back", "retry"]])
    eq("«Повторить» открывает районы", g("К_повторили"), ["areas", 3])
    eq("остаток без QR и история не пришли — район на экране, неизвестных чисел нет", g("К_без_остатка"), ["areas", [["B3 Третий Не начата", "—"]]])

    скажи("Л. Смена района из шапки листа")
    eq("окно «Районы»: где какая ревизия и «Все районы»", g("Л_окно"),
       ["Районы B3 Третий Не начата B4 Четвёртый Идёт B5 Пятый Не начата Все районы Обзор и перемещения",
        ["dismiss", "pick.0", "pick.1", "pick.2", "allAreas"]])
    eq("выбрали район: его лист, район запомнен; «назад» — к выбору района", (g("Л_выбрали"), g("Л_назад")),
       (["sheet", [["d5", ""]], "район:stk:d5"], "areas"))
    eq("тот же район — окно закрыто, запроса нет", g("Л_тот_же"), ["sheet", 0, None])
    eq("район сменили из отчёта: под новым листом — выбор района, а не прежний район", g("Л_из_отчёта"), ["sheet", "areas"])
    eq("«Все районы» — на «Склад», новый вид снят", g("Л_все_районы"), [None, ["район:stk:", "stkPicker"], False])


# ── М. чуткость ──────────────────────────────────────────────────────────────
# (имя, файл, было, стало): «страница» — owner/index.html, «модуль» — vendor/ambar-rev.js.
# Поймана — только провалом пункта: упавший прогон не в счёт.
ПОРЧИ = (
    ("вчерашняя открыта сегодняшним днём", "страница", "day: k === 'old' ? d.old.day : '', head: _rvnHead(d, 'Лист ревизии'),", "day: '', head: _rvnHead(d, 'Лист ревизии'),"),
    ("история района открыта свёрнутой", "страница", "return rv.go({p: 'history', open: id ? {[id]: true} : {}, jump: id || null});",
     "return rv.go({p: 'history', open: {}, jump: id || null});"),
    ("start без дня листа", "страница", "try{ r = await post('start', {district: sp.district, day: sp.raw.day}); }", "try{ r = await post('start', {district: sp.district, day: ''}); }"),
    ("после start сканер не открыт", "страница", "        rv.stale();\n        rv.paint('stay');\n        audScanOpen();\n      });\n    }\n    case 'scan':",
     "        rv.stale();\n        rv.paint('stay');\n      });\n    }\n    case 'scan':"),
    ("лист под сканером считает себя на экране", "страница", "if(!revisionLens) STK.view = RVN_VIEW[p.p] || STK.view;", "STK.view = RVN_VIEW[p.p] || STK.view;"),
    ("«Продолжить» не открывает сканер", "страница", "    case 'scan':\n      audScanOpen();                         // читает STK.sheet — лист открытой страницы\n      return;",
     "    case 'scan':\n      return;"),
    ("«Не сейчас» завершает", "страница", "      if(!ok) return;\n      return rv.run(async () => {\n        let rep;", "      if(false) return;\n      return rv.run(async () => {\n        let rep;"),
    ("день пересчёта не назван", "страница", "const ok = await rv.askFinish(now, sd && sd !== _calIso(0) ? 'Пересчёт за ' + F.dateText(sd) : '');", "const ok = await rv.askFinish(now, '');"),
    ("после отказа finish лист не перечитан", "страница", ": 'Не удалось завершить');\n          if(c) await rvnSheetRefresh(sp);", ": 'Не удалось завершить');"),
    ("отказ finish — без причины", "страница", ": c === 'no_scans' ? 'Не отсканировано ни одной бутылки' : 'Не удалось завершить');", ": 'Не удалось завершить');"),
    ("после finish отчёт не открыт", "страница", "        _audHap('ok');\n        await rvnReportGo(rep);", "        _audHap('ok');"),
    ("«Оставить» отменяет ревизию", "страница", "'Отменить ревизию', 'trash', true, 'Оставить');\n      if(!ok) return;", "'Отменить ревизию', 'trash', true, 'Оставить');\n      if(false) return;"),
    ("после отмены — прежний лист", "страница", "        await rv.reset({p: 'areas', origin}, []);\n        if(RVN === rv) rv.toast('Ревизия отменена · отчёт в бот');",
     "        if(RVN === rv) rv.toast('Ревизия отменена · отчёт в бот');"),
    ("об отмене не сказано", "страница", "if(RVN === rv) rv.toast('Ревизия отменена · отчёт в бот');", ""),
    ("отказ drop — без причины", "страница", "say(c === 'already_finished' ? 'Эта ревизия уже завершена' : c === 'no_audit'", "say(c === 'x' ? 'Эта ревизия уже завершена' : c === 'no_audit'"),
    ("«Оставить» убирает код", "страница", "'Убрать', 'qr', true, 'Оставить');\n      if(!ok) return;", "'Убрать', 'qr', true, 'Оставить');\n      if(false) return;"),
    ("alien/drop без кода", "страница", "post('alien/drop', {district: rp.district, day: rp.day, code: c.code})", "post('alien/drop', {district: rp.district, day: rp.day})"),
    ("после «Убрать» страница прежняя", "страница", "        if(rep) rvnReportSet(rp, rep); else rp.stale = true;\n", "        rp.stale = true;\n"),
    ("«Внести товар» — не новым товаром", "страница", "QR_WANT = rp.district; QR_WANT_NEW = true;", "QR_WANT = rp.district; QR_WANT_NEW = false;"),
    ("«Назад» списывает", "страница", "' за счёт компании'), 'Списать', 'money');\n      if(!ok) return;", "' за счёт компании'), 'Списать', 'money');\n      if(false) return;"),
    ("«Без виновного» шлёт виновного", "страница", "post('short', {district: rp.district, day: rp.day, blame: false})", "post('short', {district: rp.district, day: rp.day, blame: true})"),
    ("о списании — без «Изменить»", "страница", "rvnDecided(rp, r, 'Списано за счёт компании', 'short');", "rvnDecided(rp, r, 'Списано за счёт компании');"),
    ("о закрытии не сказано", "страница", "rv.toast(msg + (rp.vm.pending ? '' : ' · Закрыта'), 'circle', 3800, key ? 'revert.' + key : '');",
     "rv.toast(msg, 'circle', 3800, key ? 'revert.' + key : '');"),
    ("после решения — страница решений", "страница", "  rv.exitTo('report');\n  rp.y = 0; rp.tab = 0;", "  rp.y = 0; rp.tab = 0;"),
    ("сервер: сначала коды — не разобрано", "страница", "catch(e){ if(await rvnAlienFirst(e, rp)) return; say('Не удалось — попробуйте ещё раз'); return; }\n        _audHap('ok');\n        rvnDecided(rp, r, 'Списано",
     "catch(e){ say('Не удалось — попробуйте ещё раз'); return; }\n        _audHap('ok');\n        rvnDecided(rp, r, 'Списано"),
    ("сначала коды: с чего начать — не сказано", "страница", "if(RVN === rv) rv.toast('Сначала разберите неизвестные QR', 'qr');", ""),
    ("излишки: «Изменить» снимает недостачу", "страница", "rvnDecided(rp, r, 'Внесено на ' + (t.a.code || 'район'), 'over');", "rvnDecided(rp, r, 'Внесено на ' + (t.a.code || 'район'), 'short');"),
    ("«Вернуть» и «Снять» перепутаны", "страница", "try{ r = await post(s ? 'short/undo' : 'over/undo', {district: rp.district, day: rp.day}); }",
     "try{ r = await post(s ? 'over/undo' : 'short/undo', {district: rp.district, day: rp.day}); }"),
    ("«Оставить» снимает решение", "страница", "s ? 'Снять' : 'Вернуть', 'undo', true, 'Оставить');\n      if(!ok) return;", "s ? 'Снять' : 'Вернуть', 'undo', true, 'Оставить');\n      if(false) return;"),
    ("после снятия решения — отчёт, а не решения", "страница", "        rv.exitTo('report');\n        await rv.go(_rvnDecide(rp), 'in');\n        if(RVN === rv) rv.toast(s ? 'Решение снято' : 'Излишки возвращены');",
     "        rv.exitTo('report'); rv.show('back');\n        if(RVN === rv) rv.toast(s ? 'Решение снято' : 'Излишки возвращены');"),
    ("удержание: сумма не ушла", "страница", "blame: true, who: names[0], amount: data.amount, note: data.note || ''};", "blame: true, who: names[0], amount: 0, note: data.note || ''};"),
    ("удержание: комментарий потерян", "страница", "blame: true, who: names[0], amount: data.amount, note: data.note || ''};", "blame: true, who: names[0], amount: data.amount, note: ''};"),
    ("удержание с двоих — без долей", "страница", "if(names.length > 1) body.split = data.split.map(x => ({who: x.name, amount: x.amount}));", ""),
    ("доли — всей суммой", "страница", "body.split = data.split.map(x => ({who: x.name, amount: x.amount}));", "body.split = data.split.map(x => ({who: x.name, amount: data.amount}));"),
    ("об удержании — без имён", "страница", "`Удержано ${F.money(data.amount)} · ${names.join(', ')}`", "`Удержано ${F.money(data.amount)}`"),
    ("из чек-листа «назад» — на «Склад»", "страница", "if(o === 'checklist' || o === 'link'){ closeStock(); return; }", "if(o === 'link'){ closeStock(); return; }"),
    ("seen без ключа ревизии", "страница", "try{ await post('seen', {district: rp.district, day: rp.day}); }", "try{ await post('seen', {district: rp.district, day: ''}); }"),
    ("«Проверено»: остались на отчёте", "страница", "        const out = !rv.trail.length;\n        rv.back(true);\n        if(out || !_rvnAlive()) _toast('Саморевизия проверена');",
     "        const out = !rv.trail.length;\n        if(out || !_rvnAlive()) _toast('Саморевизия проверена');"),
    ("водитель возобновил — не сказано", "страница", "if(_rvnErr(e) === 'not_finished'){ rvnGone('Водитель возобновил ревизию'); return; }", ""),
    ("«Назад» возобновляет", "страница", "fresh ? 'Начать' : 'Возобновить', 'scan');\n      if(!ok) return;", "fresh ? 'Начать' : 'Возобновить', 'scan');\n      if(false) return;"),
    ("reopen и restart перепутаны", "страница", "try{ await post(fresh ? 'restart' : 'reopen', {district: sp.district, day: sp.raw.day}); }",
     "try{ await post(fresh ? 'reopen' : 'restart', {district: sp.district, day: sp.raw.day}); }"),
    ("not_last — без причины", "страница", ": (c === 'not_last' ? 'После этой ревизии уже была другая' : 'Не удалось возобновить'));", ": 'Не удалось возобновить');"),
    ("после reopen сканер не открыт", "страница", "if(await rvnSheetRefresh(sp)) audScanOpen();", "await rvnSheetRefresh(sp);"),
    ("новая ревизия читает прежний день", "страница", "if(fresh){ sp.day = ''; STK.auditDay = ''; }", ""),
    ("решённая: о снятии решений не сказано", "страница", ": decided ? 'Удержания снимутся, перемещения вернутся. Пересчёт запишется заново.'", ": false ? 'Удержания снимутся, перемещения вернутся. Пересчёт запишется заново.'"),
    ("«Новая ревизия» у прошлого дня", "страница", "canNew: !p.day || String((p.raw || {}).day || '').slice(0, 10) === _dayIsoFor(0)});", "canNew: true});"),
    ("отчёта нет из истории — лист района", "страница", "if(!p.direct){ rvnGone('Отчёт не найден'); return null; }", ""),
    ("отчёта нет из чек-листа — не сказано", "страница", "if(RVN === rv) rv.toast('Отчёта нет — ревизия идёт', 'info');", ""),
    ("районы не открылись без остатка без QR", "страница", "ownerApi.ownerFetch('/api/owner/qr').catch(() => null),\n      ownerApi.ownerFetch('/api/owner/stock/audits', {params:{limit: 120}}).catch(() => null)]);",
     "ownerApi.ownerFetch('/api/owner/qr'),\n      ownerApi.ownerFetch('/api/owner/stock/audits', {params:{limit: 120}}).catch(() => null)]);"),
    ("районы не открылись без истории", "страница", "ownerApi.ownerFetch('/api/owner/stock/audits', {params:{limit: 120}}).catch(() => null)]);",
     "ownerApi.ownerFetch('/api/owner/stock/audits', {params:{limit: 120}})]);"),
    ("тот же район перечитан", "страница", "if(sp && p.p === 'sheet' && d.id === sp.district && !sp.day) return;", ""),
    ("под новым районом остался прежний", "страница", "n < 0 ? tr.slice() : tr.slice(0, n));", "tr.slice());"),
    ("«Все районы» оставляет новый вид", "страница", "      distRemember('stk', '');\n      rvnOff(); stkPicker();", "      distRemember('stk', '');\n      stkPicker();"),

    ("модуль: решённую не изменить", "модуль", "t.pending?'decide':(t.shortDone||t.overDone)?'undo':''", "t.pending?'decide':''"),
    ("модуль: недостачу решают при кодах вне реестра", "модуль", "(unknown.length||t.shortDone?'':s)", "(t.shortDone?'':s)"),
    ("модуль: о кодах перед недостачей не сказано", "модуль", "(unknown.length&&missing&&!t.shortDone?notice('Недостача','Сначала разберите неизвестные QR.','qr'):'')", "''"),
    ("модуль: «Проверено» у закрытой саморевизии и решения у водительской", "модуль", "t.a.self?(star&&!t.closed?'checked':''):", "false?'':"),
    ("модуль: состояние района — не тем словом", "модуль", "status:idle?'Не начата':live?'Идёт':pend?'Ждёт решения':'Закрыта',", "status:idle?'Не начата':live?'Идёт':pend?'Закрыта':'Ждёт решения',"),
    ("модуль: остаток без QR не показан", "модуль", "if(idle){const n=bare?bare[d.id]:0;if(n>0){detail='Без QR · '+num(n);tone='gold'}}", "if(idle){}"),
    ("модуль: история района — нулём вместо прочерка", "модуль", "fig(d.hist?num(d.hist):'—')", "fig(num(d.hist||0))"),
    ("модуль: незавершённая вчерашняя не показана", "модуль", "old:o?{day:o.day,label:", "old:false?{day:o.day,label:"),
    ("модуль: окно завершения — числа наоборот", "модуль", "pair('Учтено / На складе',num(t.actual)+' / '+num(t.expected))", "pair('Учтено / На складе',num(t.expected)+' / '+num(t.actual))"),
    ("модуль: доли — без остатка первому", "модуль", "selected.set(n,base+(first?value%size:0));", "selected.set(n,base);"),
    ("модуль: «Удержать» при несошедшихся долях", "модуль", "const ready=count>0&&sum>0&&diff===0&&values.every(v=>v>0);", "const ready=count>0&&sum>0&&values.every(v=>v>0);"),
    ("модуль: решение без суммы по строкам", "модуль", "(star&&edit?pair('По прайсу',tag(money(amount),'red')):'')", "''"),
)


def _прогон(**env):
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "--без-порч"], capture_output=True, text=True, timeout=400,
                       env={**os.environ, "REV_STAR_QUIET": "1", **env})
    try:
        return json.loads(r.stdout.splitlines()[-1])
    except (IndexError, ValueError):
        return [f"упал: {(r.stderr or r.stdout).strip()[-200:]}"]


def _порча(папка, порча):
    имя, файл, было, стало = порча
    путь = os.path.join(ROOT, *(("owner", "index.html") if файл == "страница" else ("vendor", "ambar-rev.js")))
    txt = open(путь, encoding="utf-8").read()
    if txt.count(было) != 1:
        return имя, [f"упал: образец встречается {txt.count(было)} раз"]
    цель = os.path.join(tempfile.mkdtemp(dir=папка), "index.html" if файл == "страница" else "ambar-rev.js")
    with open(цель, "w", encoding="utf-8") as f:
        f.write(txt.replace(было, стало))
    return имя, _прогон(**({"AMBAR_OWNER_PAGE": цель} if файл == "страница" else {"AMBAR_REV_JS": цель}))


def порчи():
    скажи(f"М. Чуткость: {len(ПОРЧИ)} порч")
    with tempfile.TemporaryDirectory() as папка, ThreadPoolExecutor(max(2, min(6, (os.cpu_count() or 4) - 2))) as ex:
        for имя, провалы in ex.map(lambda x: _порча(папка, x), ПОРЧИ):
            пунктом = [f for f in провалы if not f.startswith("упал")]
            eq(f"поймана ({len(пунктом)}): {имя}", bool(пунктом) or провалы[:2], True)
    eq("без порчи — чисто", _прогон(), [])


def main():
    R = сценарий()
    if R is not None:
        проверки(R)
    if ТИХО:
        print(json.dumps(FAIL, ensure_ascii=False))
        return 1 if FAIL else 0
    if "--без-порч" not in sys.argv[1:] and not FAIL:
        порчи()
    print("\nИТОГ:", f"все прошли — пунктов {N[0]}" if not FAIL else f"провалено {len(FAIL)} из {N[0]}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(main())
