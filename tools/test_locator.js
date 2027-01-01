'use strict';
/* Прогон для tools/test_locator.py: настоящий vendor/ambar-locator.js в живой странице (live_dom.js). На входе —
 * исходник (JSON из stdin), на выходе — пункты: [имя, вышло]. Что должно выйти, знает test_locator.py. */
const {страница} = require('./live_dom.js');
const вход = JSON.parse(require('fs').readFileSync(0, 'utf8')), ПУНКТЫ = [];
const копия = x => x === undefined ? null : JSON.parse(JSON.stringify(x));
const п = (имя, вышло) => ПУНКТЫ.push([имя, копия(вышло)]);
const часть = async (имя, f) => { try{ await f(); }catch(e){ п(имя + ': упала', String(e && e.stack || e).slice(0, 500)); } };
const НАЧАЛО = Date.parse('2026-12-31T17:20:00Z');      // 21:20 в Дубае
const т = (чч, день = '2026-12-31') => new Date(Date.parse(день + 'T' + чч + ':00Z') - 4 * 36e5).toISOString();   // часы Дубая → как отдаёт сервер

// ── ответ сервера ──
const режим = (о = {}) => ({rev: 1, period: '', req: '', since: '', asked: '', by: '', ...о});
const В_РЕЖИМЕ = (о = {}) => режим({rev: 2, period: 'п1', since: т('21:02'), by: 'Олеся', ...о});
const ПРОСИТ = (о = {}) => В_РЕЖИМЕ({rev: 3, req: 'р1', asked: т('21:14'), ...о});
let место = 0;
const водитель = (driver, code, name, о = {}) => { место++; const age = о.age ?? 20, still = о.still ?? 30; return {driver, code, name, has: true, lat: 25.18 + место * .006, lon: 55.24 + место * .004, at: new Date(НАЧАЛО - age * 1000).toISOString(), age, still,
  since: new Date(НАЧАЛО - still * 1000).toISOString(), live: true, stream: true, online: true, off_at: '', off_why: '', left: 120, day: '2026-12-31', orders: 0, done: 3, mode: режим(), ...о}; };
const молчит = (driver, code, name, о = {}) => водитель(driver, code, name, {online: false, stream: false, left: 0, ...о});
const без_точки = (driver, code, name, о = {}) => ({driver, code, name, has: false, online: false, orders: 0, done: 0, mode: режим(), ...о});
const состав = () => { место = 0; return [
  {driver: 'iPad Star', senior: true, ...водитель('iPad Star', '', '', {mode: undefined}), driver: 'iPad Star', orders: undefined, done: undefined},
  водитель('Артём', 'B1', 'Первый', {orders: 2, done: 5, left: 37}),
  водитель('Борис', 'B1', 'Первый', {still: 47 * 60}),
  водитель('Виктор', 'B2', 'Второй', {orders: 1, done: 0, mode: В_РЕЖИМЕ()}),
  молчит('Глеб', 'B2', 'Второй', {off_at: т('19:40'), off_why: 'self', age: 6000}),
  молчит('Игнат', 'B3', 'Третий', {off_at: т('18:12'), off_why: 'expired', age: 11000, mode: ПРОСИТ({period: 'п9', req: 'р9'})}),
  молчит('Лев', 'B3', 'Третий', {age: 3120, at: т('20:28')}),
  без_точки('Кирилл', 'B4', 'Четвёртый'),
  {driver: 'Планшет операторов', device: true, ...водитель('Планшет операторов', '', '', {mode: undefined, still: 7500, age: 20}), driver: 'Планшет операторов', orders: undefined, done: undefined},
].map(x => { const y = {...x}; if(y.mode === undefined) delete y.mode; return y; }); };

const ОШИБКА = (status, payload) => Object.assign(new Error(String(status)), {status, payload});
const СЕТЬ = () => new Error('Failed to fetch');

// отрезок полосы: доля по минутам, как делит её flex-grow
const доля = e => { const все = [...e.parentElement.children], n = x => +(/flex-grow:([\d.]+)/.exec(x.getAttribute('style') || '') || [])[1] || 0, всего = все.reduce((s, x) => s + n(x), 0), i = все.indexOf(e); return [400 * n(e) / всего, 20, 400 * все.slice(0, i).reduce((s, x) => s + n(x), 0) / всего, 0]; };
async function лок(роль = 'star', о = {}){
  const {данные, who, ждать = 1500, ширина = 440, высота = 956, светло, ...стр} = о;
  const м = страница({ширина, высота, начало: НАЧАЛО, тело: '<button id="from"></button><div id="host"></div>', размеры: {
    '.lc-slide': [392, 52], '.lc-knob': [44, 44, 4, 4], '#tabs': [392, 50, 20, 860], '#grip': [440, 70], '#scroll': [424, 300], '#personBody': [440, 300], '#routeBody': [440, 420], '.lc-rtBar': [400, 20, 20, 300], '.lc-rtStrip i': доля,
    '#from': [60, 40, 20, 700], '.lc-pin': [44, 44], '.lc-rtViewport': [400, 300], '.lc-rtTrack': [400, 300], '#districts': [380, 50]}, ...стр});
  Object.assign(м, {ответ: {drivers: данные || состав(), day: '2026-12-31'}, беда: null, маршруты: {}, загрузок: 0, дней: [], команды: [], решения: [], доска: [], закрыт: 0, ждут: []});
  const отдать = x => x instanceof Error ? Promise.reject(x) : Promise.resolve(копия(x));
  // «висит» — ответ придёт, когда его отпустит сама проверка
  const руками = (вид, x) => м.висит === вид ? new Promise((да, нет) => м.ждут.push({да: y => да(копия(y === undefined ? x : y)), нет})) : отдать(typeof x === 'function' ? x() : x);
  м.ctx.о_ = {host: м.$('#host'), role: роль, who: who || '', light: () => !!м.светло, from: м.$('#from'),
    // у тех, кто в сети, точка свежая к каждому ответу: часы страницы и сервера идут вместе
    load: () => { м.загрузок++; const прошло = м.сейчас() - НАЧАЛО, о = копия(м.ответ); о.drivers.forEach(x => { if(x.online && x.at) x.at = new Date(Date.parse(x.at) + прошло).toISOString(); }); return руками('точки', м.беда || о); },
    route: (...а) => { м.дней.push(а); return руками('маршрут', м.маршруты[а[0] + '|' + (а[1] || '')] ?? {timeline: [], summary: {}}); },
    command: (...а) => { м.команды.push(а); return руками('команда', м.наКоманду); },
    decide: (...а) => { м.решения.push(а); return руками('решение', м.наРешение); },
    board: t => м.доска.push(t), closed: () => { м.закрыт++; }};
  м.светло = светло; if(о.беда) м.беда = о.беда; if(о.висит) м.висит = о.висит;
  м.исполнить(вход.код); м.исполнить('var L = AmbarLocator.open(о_)');
  const хозяин = м.$('.ambar-loc'); м.$ = s => (хозяин.shadowRoot || хозяин).querySelector(s); м.$$ = s => хозяин.shadowRoot.querySelectorAll(s); м.хозяин = хозяин;
  const текст = e => e ? [...e.childNodes].map(n => n.nodeType === 3 ? n.text : n.tagName === 'SVG' ? '' : n.hidden ? '' : текст(n)).filter(Boolean).join('|') : '';
  м.текст = s => текст(typeof s === 'string' ? м.$(s) : s).replace(/\s+/g, ' ');
  м.вид = () => м.$('#phone').dataset.view;
  м.имя = () => м.текст('.lc-title');
  м.строки = () => м.$$('#groups .lc-row[data-id]').map(e => м.текст(e));
  м.имена = () => м.$$('#groups .lc-row[data-id] .lc-focus').map(e => e.textContent);
  м.группы = () => м.$$('#groups .lc-head').map(e => м.текст(e));
  м.строка = имя => м.$$('#groups .lc-row[data-id]').find(e => e.querySelector('.lc-focus').textContent === имя);
  м.открой = async имя => { const с = м.строка(имя); if(!с) return false; м.тап(с); await м.идут(900); return true; };
  м.раздел = async i => { const r = м.$('#tabs').getBoundingClientRect(); м.вниз(м.$('#tabs'), r.left + 4 + 128 * (i + .5), r.top + 20); м.вверх(); await м.идут(600); };
  м.кнопка = async s => { const b = м.$(s); if(!b) return false; м.тап(b); await м.идут(900); return true; };
  м.назад = async () => { const к = м.$('#back'); if(!к) return; м.тап(к); await м.идут(900); };
  м.потяни = async (доля, {отпустить = true, ждать = 400} = {}) => { const k = м.$('.lc-knob'); if(!k) return; const r = k.getBoundingClientRect(), x = r.left + 22, y = r.top + 22; м.вниз(k, x, y); for(let i = 1; i <= 8; i++){ await м.идут(16); м.веди(x + 340 * доля * i / 8, y); } if(отпустить) м.вверх(); await м.идут(ждать); };
  м.действия = () => м.текст('#modeActions');
  м.ползунок = () => { const s = м.$('.lc-slide'); return s ? [s.getAttribute('aria-label'), +s.getAttribute('aria-valuenow')] : null; };
  м.счётчики = () => м.$('#modeCounts').hidden ? null : м.$$('#modeCounts button').map(b => b.hidden ? '' : b.getAttribute('aria-label'));
  м.метки = () => м.$$('.lc-pin').map(b => b.getAttribute('aria-label')).filter(Boolean);
  м.человек = имя => м.ответ.drivers.find(x => x.driver === имя);
  // где на экране чья метка: [x, y], целыми точками
  м.где = кто => { const e = м.$$('.lc-map-anchor').find(a => !a.hidden && a.querySelector('button')?.getAttribute('aria-label')?.startsWith(кто)), x = e && /translate3d\(([-\d.]+)px,([-\d.]+)px/.exec(e.style.transform); return x ? [Math.round(x[1]), Math.round(x[2])] : null; };
  м.до_опроса = async () => { const n = м.загрузок; for(let i = 0; i < 220 && м.загрузок === n; i++) await м.идут(50); await м.идут(250); };   // и четверть секунды сверх
  м.верх = () => Math.round(parseFloat(м.$('#panel').style.top));       // верхний край шторки
  м.сдвинь = async (dx, dy) => { const к = м.$('#geography'); м.вниз(к, 200, 200); for(let i = 1; i <= 5; i++){ await м.идут(20); м.веди(200 + dx * i / 5, 200 + dy * i / 5); } await м.идут(200); м.вверх(); await м.идут(600); };
  м.пальцем = async (x, y) => { м.вниз(м.$('#geography'), x, y); м.вверх(); await м.идут(900); };
  м.метка = async кто => { const b = м.$$('.lc-map-anchor button').find(x => x.getAttribute('aria-label')?.startsWith(кто)); if(!b) return false; const r = b.getBoundingClientRect(); м.вниз(b, r.left + 5, r.top + 5); м.вверх(); await м.идут(900); return true; };
  await м.идут(ждать);
  return м;
}

async function открытие(){
  const м = await лок('star', {висит: 'точки', ждать: 300});
  п('А до ответа: карта, имя и заготовка списка сразу', [м.вид(), м.имя(), м.$$('#groups .lc-skeleton').length > 5, м.$('#scroll').getAttribute('aria-busy'), м.$$('#tabs b').map(b => b.textContent)]);
  п('А до ответа режимов не считает', м.счётчики());
  м.ждут.shift().да(); м.висит = ''; await м.идут(800);
  п('А ответ пришёл — список', [м.$$('#groups .lc-skeleton').length, м.имена().length, м.загрузок]);
  await м.идут(30000); п('А точки — раз в десять секунд', м.загрузок);
  await м.свернуть(true); await м.идут(60000); const спал = м.загрузок; await м.свернуть(false); await м.идут(100); п('А свёрнут — не спрашивает, вернулись — сразу', [спал, м.загрузок]);
  // пропал один опрос
  м.беда = СЕТЬ(); await м.идут(10000); п('А опрос пропал — всё на месте и «Нет связи» с часами последнего', [м.имена().length, м.$('#signal').hidden, м.$('#signal').textContent]);
  м.беда = null; await м.идут(10000); п('А связь вернулась — надпись ушла', м.$('#signal').hidden);
  п('А опрос не вибрирует', (м.отдача.length = 0, await м.идут(30000), м.отдача));
  // старый ответ позже нового
  м.висит = 'точки'; м.исполнить('L.refresh()'); await м.идут(50); const старый = копия(м.ответ); м.ответ.drivers[1].orders = 7; const раньше = м.ждут.shift(), уже_ушло = м.загрузок; м.висит = '';
  await м.свернуть(true); await м.свернуть(false); м.исполнить('L.refresh()'); await м.идут(100);
  п('А пока прежний запрос в пути, второго не шлёт', м.загрузок - уже_ушло); раньше.да(старый); await м.идут(10200); п('А дальше — как есть', /7\|в пути/.test(м.строки()[1]));
  // закрыли
  const б = м.загрузок; await м.назад(); п('А «назад» из списка закрывает', [м.закрыт, м.doc.querySelectorAll('.ambar-loc').length]);
  await м.идут(60000); м.исполнить('L.close(); L.back(); L.refresh(); L.theme()'); await м.идут(100); п('А закрыт — ни опроса, ни часов, второй раз не закрывается', [м.загрузок - б, м.дел(), м.закрыт, м.наблюдают.length]);
  п('А ошибок нет', м.ошибки);

  const о = await лок('star', {беда: СЕТЬ()});
  п('А не открылось: картинка, слова, «Повторить»', [м.текст.call(м, о.$('.lc-error')), !!о.$('.lc-error svg'), о.$('#tabs').hidden, о.счётчики(), о.метки()]);
  о.беда = null; await о.кнопка('#retry'); п('А «Повторить» — список', [о.имена().length, !!о.$('.lc-error')]); о.ошибки.length && п('А ошибки повтора', о.ошибки);
  const д = await лок('star', {висит: 'точки', ждать: 12500}); п('А сервер молчит двенадцать секунд — то же', д.текст('.lc-error'));
  // доступ отобрали
  for(const [код, чем] of [[401, {}], [403, {error: 'forbidden'}]]){
    const х = await лок('oper'); await х.открой('Артём'); х.беда = ОШИБКА(код, чем); await х.идут(10200); const было = х.загрузок; await х.идут(60000);
    п(`А доступ отобрали (${код}) — на экране никого, опрос стоит`, [х.вид(), х.текст('.lc-error'), х.$$('.lc-focus').length, х.метки(), х.загрузок - было]);
  }
  const тест = await лок('oper'); тест.беда = ОШИБКА(403, {error: 'test_mode'}); await тест.идут(10200); п('А «тест-режим» — не отобранный доступ', [тест.имена().length > 0, тест.$('#signal').hidden]);
  const два = await лок('star'); два.исполнить('var L2 = AmbarLocator.open(о_)'); await два.идут(1500); п('А открыли второй раз — первый закрыт', [два.закрыт, два.doc.querySelectorAll('.ambar-loc').length, два.ошибки]);
  const уже = await лок('star', {висит: 'точки', ждать: 300}); уже.исполнить('L.close()'); уже.ждут[0].да(); await уже.идут(500); п('А закрыли до ответа — поздний ответ никому не мешает', [уже.закрыт, уже.ошибки, уже.дел()]);
}

async function список(){
  const м = await лок('star');
  п('Б STAR: строки — словами словаря', м.строки());
  п('Б STAR: шапки групп', м.группы());
  п('Б STAR: разделы — числом своих строк', м.$$('#tabs button').map(b => b.textContent));
  const строк = []; for(const i of [0, 1, 2]){ await м.раздел(i); строк.push([м.$$('#tabs button').map(b => b.getAttribute('aria-selected')).indexOf('true'), м.имена().length]); } п('Б STAR: в разделе столько строк, сколько в его числе', строк);
  п('Б STAR: режим — счётчики по всем, и с выключенной геопозицией', м.счётчики());
  const о = await лок('oper', {данные: состав().filter(x => !x.senior && !x.device)});
  п('Б оператор: только водители, разделов нет, сверху три числа', [о.имена(), о.$('#tabs').hidden, о.текст('#summary')]);
  const ч = await лок('oper'); п('Б оператор: старших и устройств не видит, даже если пришли', [ч.имена(), ч.текст('#summary')]);
  // стоит
  const с = []; for(const still of [299, 300, 3600, 5520]){ const x = await лок('oper', {данные: [водитель('Артём', 'B1', 'Первый', {still, left: 90})]}); с.push(x.строки()[0].split('|')[2]); }
  п('Б стоянка видна с пяти минут', с);
  п('Б нет числа — нет и столбца; ноль — виден', (await Promise.all([{}, {orders: undefined, done: 0}, {orders: undefined, done: undefined}, {orders: 0, done: undefined}].map(async x => (await лок('oper', {данные: [водитель('Артём', 'B1', 'Первый', x)]})).строки()[0].split('|').slice(-2)))));
  const неизв = {orders: null, done: null}, н = await лок('oper', {данные: [водитель('Артём', 'B1', 'Первый', неизв), водитель('Борис', 'B1', 'Первый', неизв)]}); п('Б оператор: заказы не прочитались — прочерк, а не ноль', [н.текст('#summary'), н.строки()[0], н.группы()]);
  // пусто
  const е = await лок('star', {данные: []}); const пусто = []; for(const i of [0, 1, 2]){ await е.раздел(i); пусто.push(е.текст('#groups')); } п('Б пусто — словами каждого раздела', пусто);
  const никого = await лок('oper', {данные: [молчит('Глеб', 'B2', 'Второй'), без_точки('Кирилл', 'B2', 'Второй')]}); п('Б никого в сети: надпись и «2 водителя»', [никого.$('.lc-offline-label').textContent, никого.группы()]);
  const уст = await лок('star', {данные: [{...молчит('Планшет', '', ''), device: true}]}); await уст.раздел(2); п('Б устройства есть, но молчат', уст.$('.lc-offline-label').textContent);
  const ч2 = await лок('star', {данные: [водитель('<img src=x onerror=1>', '"B1"', '<b>Р</b>')]}); await ч2.открой('<img src=x onerror=1>'); п('Б чужой текст — текстом', [ч2.$$('img').length, ч2.$$('#heading b').length, ч2.имя()]);
  const однофамильцы = await лок('star', {данные: [водитель('Артём', 'B1', 'Первый', {orders: 1}), водитель('Артём', 'B2', 'Второй', {orders: 4})]}); п('Б два человека с одним именем — две строки', однофамильцы.строки().map(s => s.split('|').slice(-2).join(' ')));
  // опрос не трогает то, что не менялось
  const места = м.$$('#groups .lc-row'); await м.раздел(0); const стр = м.$$('#groups .lc-row'); м.$('#scroll').scrollTop = 120; await м.идут(10200); п('Б опрос без новостей список не перерисовывает', [м.$$('#groups .lc-row').every((x, i) => x === стр[i]), м.$('#scroll').scrollTop, места.length > 0]);
  м.человек('Кирилл').orders = 4; await м.идут(10200); п('Б новость — строка другая, место прежнее', [м.строки().at(-1), м.$('#scroll').scrollTop]);
  const до = м.$$('#groups .lc-row'), под = м.строка('Артём'); м.вниз(под); м.человек('Артём').orders = 9; м.человек('Борис').done = 8; await м.до_опроса();
  п('Б опрос, а палец на строке: строки те же самые, новое — внутри них', [м.$$('#groups .lc-row').every((x, i) => x === до[i]), м.строка('Артём') === под, м.строки().slice(1, 3).map(s => s.split('|').slice(-2))]); м.вверх(); await м.идут(600);
  const виктор = м.строка('Виктор'), было = м.ответ.drivers; м.ответ.drivers = было.filter(x => x.driver !== 'Борис' && x.driver !== 'Кирилл'); await м.до_опроса();
  п('Б двоих в ответе нет — ушли только их строки', [м.имена(), м.строка('Виктор') === виктор, м.группы().length]); м.ответ.drivers = было; await м.до_опроса();
  п('Б метки на карте: имя, режим и связь, без точки — нет', м.метки().flatMap(x => x.replace(/^Группа, \d+\. /, '').split('. ')).sort());
  const тема = await лок('oper', {светло: true}); п('Б тема оператора — со страницы и на ходу', [тема.$('#phone').dataset.theme, (тема.светло = false, тема.исполнить('L.theme()'), тема.$('#phone').dataset.theme)]);
  п('Б ошибок нет', [м.ошибки, о.ошибки, ч.ошибки, е.ошибки, никого.ошибки, тема.ошибки]);
}

async function карточка(){
  const м = await лок('star');
  await м.открой('Артём'); п('В карточка: кто, где, что с ним, числа', [м.вид(), м.имя(), м.текст('.lc-caption'), м.текст('#personFacts')]);
  п('В с точкой — «Маршрут» и «Приблизить»', м.$$('#personTools button').map(b => b.textContent)); await м.назад(); п('В назад — список', м.вид());
  await м.открой('Кирилл'); п('В без точки — прочерк, кнопок карты нет, режим есть', [м.текст('#personFacts'), м.$$('#personTools button').length, м.ползунок()]); await м.назад();
  await м.открой('iPad Star'); п('В старший: режима нет', [м.текст('.lc-caption'), м.действия()]); await м.назад();
  await м.раздел(2); await м.открой('Планшет операторов'); п('В устройство: режима нет', [м.текст('.lc-caption'), м.действия(), м.текст('#personFacts')]); await м.назад(); await м.раздел(0);
  await м.открой('Лев'); п('В возраст точки — в карточке', м.текст('#personFacts')); await м.назад();
  // ввести
  await м.открой('Борис'); п('В обычный водитель — ползунок «ввести»', м.ползунок());
  await м.потяни(.75); п('В отпустили на 75 % — ничего', [м.ползунок()[1], м.команды]);
  м.наКоманду = {ok: true, mode: В_РЕЖИМЕ({period: 'п5'}), tetris: {open: [], closed: []}}; м.отдача.length = 0; await м.потяни(.9, {ждать: 900});
  п('В за чертой — одна команда, имя получает метку, ползунок — «снять»', [м.команды, м.имя(), м.ползунок(), м.отдача.filter(x => x === 'warning').length, м.доска.length]);
  м.наКоманду = {ok: true, mode: режим({rev: 9})}; м.отдача.length = 0; await м.потяни(.9, {ждать: 900}); п('В снять — с ключом того включения, которое видел', [м.команды.at(-1), м.имя(), м.ползунок()[0], м.отдача.at(-1)]);
  п('В счётчик вернулся', м.счётчики()); await м.назад();
  // клавиши
  await м.открой('Артём'); const ползун = м.$('.lc-slide'); м.команды.length = 0; м.клавиша('Enter', ползун); await м.идут(300); const рано = м.команды.length; for(let i = 0; i < 9; i++) м.клавиша('ArrowRight', ползун); м.наКоманду = {ok: true, mode: В_РЕЖИМЕ({period: 'п6', rev: 5})}; м.клавиша('Enter', ползун); await м.идут(600); п('В то же клавишами', [рано, м.команды]);
  п('В ошибок нет', м.ошибки);

  // отказ, обрыв, опередили
  const о = await лок('oper'); await о.открой('Борис');
  о.наКоманду = ОШИБКА(400, {error: 'bad'}); await о.потяни(.9, {ждать: 900}); п('В отказ — «Не получилось», ползунок на месте', [о.$('#modeError').hidden, о.$('#modeError').textContent, о.ползунок(), о.имя()]);
  о.наКоманду = {ok: true, mode: В_РЕЖИМЕ({period: 'п7'})}; await о.потяни(.9, {ждать: 900}); п('В повторили — вышло, надписи нет', [о.имя(), о.$('#modeError').hidden, о.команды.length]);
  const з = о.загрузок; о.человек('Борис').mode = режим({rev: 7}); о.наКоманду = СЕТЬ(); await о.потяни(.9, {ждать: 900}); п('В ответ потерялся, а сервер снял — сначала спросили, потом показали снятым', [о.загрузок - з, о.имя(), о.ползунок()[0], о.$('#modeError').hidden]);
  о.наКоманду = СЕТЬ(); await о.потяни(.9, {ждать: 900}); п('В ответ потерялся, и сервер прежний — «Не получилось»', [о.имя(), о.$('#modeError').hidden]);
  о.наКоманду = ОШИБКА(409, {error: 'changed', mode: В_РЕЖИМЕ({rev: 8, period: 'п8'})}); о.отдача.length = 0; await о.потяни(.9, {ждать: 900}); п('В и отклика принятой команды нет', о.отдача.filter(x => x === 'success' || x === 'warning')); п('В с тех пор включили другие — показано как есть, не ошибка', [о.имя(), о.ползунок()[0], о.$('#modeError').hidden]);
  о.висит = 'команда'; await о.потяни(.9, {ждать: 500}); п('В ответ едет — ползунок заперт', [о.$('#modeActions').getAttribute('aria-busy'), (await о.потяни(0, {ждать: 300}), о.команды.length)]);
  // поздний ответ — своему водителю
  о.висит = ''; await о.назад(); await о.открой('Артём'); о.ждут[0].да({ok: true, mode: режим({rev: 12})}); await о.идут(900);
  п('В поздний ответ меняет только своего', [о.имя(), о.ползунок()[0]]); await о.назад(); п('В и в списке — его строку', [о.строка('Борис').querySelector('.lc-tag') === null, о.строка('Виктор').querySelector('.lc-tag') !== null]);
  п('В ошибок нет у оператора', о.ошибки);
  // снаружи
  const н = await лок('star'); await н.открой('Артём'); н.человек('Артём').mode = В_РЕЖИМЕ({rev: 4}); await н.идут(10200); п('В ввели снаружи — карточка и метка сами', [н.имя(), н.ползунок()[0]]);
  н.человек('Артём').mode = null; await н.идут(10200); п('В режим не прочитался — остаётся, что знали', [н.имя(), н.счётчики()]);
  н.человек('Артём').mode = режим({rev: 2}); await н.идут(10200); п('В прежняя запись новую не перебивает', н.имя());
  н.ответ.drivers = н.ответ.drivers.filter(x => x.driver !== 'Артём'); await н.идут(10200); п('В человека в ответе не стало — список', [н.вид(), н.имена().includes('Артём')]);
}

async function просьба(){
  const м = await лок('star'); await м.открой('Игнат');
  п('Г просьба: с какого времени, когда попросил, две кнопки', [м.имя(), м.действия(), м.$$('#modeActions button').map(b => b.dataset.decision)]);
  const н = await лок('star'); н.тап(н.строка('Игнат')); await н.идут(500); const рано = н.$$('#modeActions button').map(b => b.disabled); await н.идут(400); п('Г первые 0,6 с не нажимается', [рано, н.$$('#modeActions button').map(b => b.disabled)]);
  const е = await лок('star'), живые = () => е.$$('#modeActions button').map(b => !b.disabled); е.тап(е.строка('Игнат')); await е.идут(100); е.вниз(е.$('#personFacts'), 200, 600); await е.идут(900); const держит = живые(); е.вверх(); await е.идут(280); const отпустил = живые(); await е.идут(120); п('Г палец на экране — ждут, пока поднимет, и ещё треть секунды', [держит, отпустил, живые()]);
  м.наРешение = {ok: true, mode: В_РЕЖИМЕ({rev: 4, period: 'п9'}), tetris: {open: [], closed: [1]}}; м.тап(м.$('[data-decision="leave"]')); await м.идут(500);
  п('Г «Оставить» — итог на месте, просьб меньше, режим прежний', [м.решения, м.текст('#modeResult'), м.счётчики(), м.доска]); await м.идут(1800); п('Г через 1,6 с — ползунок «снять»', [м.ползунок(), !!м.$('#modeResult')]);
  м.человек('Игнат').mode = ПРОСИТ({rev: 5, period: 'п9', req: 'р10'}); await м.идут(11000); м.наРешение = {ok: true, mode: режим({rev: 6})}; м.тап(м.$('[data-decision="lift"]')); await м.идут(500);
  п('Г попросил снова, «Снять режим» — оба числа меньше', [м.решения.at(-1), м.текст('#modeResult'), м.счётчики(), м.имя()]); await м.идут(1800); п('Г и ползунок «ввести»', м.ползунок());
  п('Г ошибок нет', м.ошибки);
  const о = await лок('oper'); await о.открой('Игнат'); о.наРешение = ОШИБКА(409, {error: 'decided', by: 'Мирон', lifted: true, mode: режим({rev: 9}), tetris: {open: [], closed: []}}); о.тап(о.$('[data-decision="leave"]')); await о.идут(500);
  п('Г решили раньше — что и кто', [о.текст('#modeResult'), о.доска.length]); await о.идут(1800); п('Г дальше — как есть', о.ползунок());
  const т2 = await лок('oper'); await т2.открой('Игнат'); т2.наРешение = ОШИБКА(500, {}); т2.тап(т2.$('[data-decision="lift"]')); await т2.идут(900); п('Г сервер не смог — «Не получилось», кнопки живые', [т2.$('#modeError').hidden, т2.$$('#modeActions button').map(b => b.disabled)]);
  const ж = await лок('oper'); await ж.открой('Игнат'); ж.висит = 'решение'; ж.тап(ж.$('[data-decision="lift"]')); await ж.идут(100); ж.тап(ж.$('[data-decision="leave"]')); await ж.идут(100); п('Г ответ едет — второе нажатие не уходит', [ж.решения.length, ж.$$('#modeActions button').map(b => b.disabled)]);
}

async function фильтры(){
  const м = await лок('star'); const все = м.имена().length; м.$('#scroll').scrollTop = 140; await м.раздел(1); м.$('#scroll').scrollTop = 60;
  м.тап(м.$('#modeActive')); await м.идут(600); п('Д «в режиме» — все, кто в нём, и без связи', [м.имена(), м.$('#filterBar').hidden, м.текст('#filterBar'), м.$('#modeActive').getAttribute('aria-pressed'), м.$('#tabs').hidden]);
  м.тап(м.$('#clearMode')); await м.идут(600); п('Д крестик — прежний раздел и место', [м.$$('#tabs button')[1].getAttribute('aria-selected'), м.$('#scroll').scrollTop, м.$('#filterBar').hidden]);
  м.тап(м.$('#modeExits')); await м.идут(600); п('Д «запросы» — только просящие', [м.имена(), м.текст('#filterBar')]);
  м.тап(м.$('#modeExits')); await м.идут(600); п('Д повторное нажатие закрывает', [м.$('#filterBar').hidden, м.$('#scroll').scrollTop]);
  м.тап(м.$('#modeExits')); await м.идут(600); await м.назад(); п('Д «назад» закрывает выборку, а не экран', [м.$('#filterBar').hidden, м.закрыт]);
  м.тап(м.$('#modeExits')); await м.идут(600); м.тап(м.$('#modeActive')); await м.идут(600); п('Д из одной в другую', м.текст('#filterBar')); м.тап(м.$('#clearMode')); await м.идут(600); п('Д и обратно — туда, откуда начали', м.$$('#tabs button')[1].getAttribute('aria-selected'));
  // выборка опустела
  м.тап(м.$('#modeExits')); await м.идут(600); м.человек('Игнат').mode = В_РЕЖИМЕ({rev: 4, period: 'п9'}); await м.идут(10300); п('Д просьб не стало — выборка закрылась сама', [м.$('#filterBar').hidden, м.счётчики()]);
  for(const x of ['Игнат', 'Виктор']) м.человек(x).mode = режим({rev: 20}); await м.идут(10300); п('Д никого в режиме — счётчиков нет', м.счётчики());
  м.человек('Виктор').mode = В_РЕЖИМЕ({rev: 21, period: 'п21'}); await м.идут(10300); м.тап(м.$('#modeActive')); await м.идут(600); await м.открой('Виктор'); м.человек('Виктор').mode = режим({rev: 22}); await м.идут(10300);
  п('Д сняли, пока открыта карточка, — карточка остаётся', [м.вид(), м.имя(), м.$('#modeCounts').hidden]); await м.назад(); п('Д назад — обычный список', [м.вид(), м.$('#filterBar').hidden, м.имена().length > 1]);
  // режим у старшего и устройства не считается
  const с = состав(); с[0].mode = В_РЕЖИМЕ(); с.at(-1).mode = ПРОСИТ(); const х = await лок('star', {данные: с}); п('Д старшие и устройства в счёт не идут', х.счётчики());
  п('Д ошибок нет', [м.ошибки, х.ошибки, все > 7]);
  // планшет: районы
  const пл = await лок('oper', {ширина: 1408, высота: 880}); п('Д планшет: районы рядом с картой', [пл.$('#districts').hidden, пл.$$('#districts button').map(b => b.textContent)]);
  const район = async i => { пл.тап(пл.$$('#districts button')[i]); await пл.идут(600); return [пл.$$('#districts button').map(b => b.getAttribute('aria-pressed')).indexOf('true'), пл.имена()]; };
  п('Д планшет: район — только его люди', await район(2)); п('Д планшет: числа режима — по всем районам', пл.счётчики());
  пл.тап(пл.$('#modeActive')); await пл.идут(600); п('Д планшет: выборка — по всем районам', пл.имена()); пл.тап(пл.$('#clearMode')); await пл.идут(600); п('Д планшет: крестик возвращает район', [пл.$$('#districts button').map(b => b.getAttribute('aria-pressed')).indexOf('true'), пл.имена()]);
  пл.тап(пл.$('#modeActive')); await пл.идут(600); п('Д планшет: район при выборке закрывает её', [await район(1), пл.$('#filterBar').hidden]);
  await район(0); await пл.открой('Артём'); п('Д планшет: карточка и список вместе', [пл.вид(), пл.$('#listBody').hidden, пл.строка('Артём').getAttribute('aria-current')]); await пл.открой('Лев'); п('Д планшет: другая строка — другая карточка', [пл.имя(), пл.строка('Артём').getAttribute('aria-current')]);
  await пл.экран(880, 1408); п('Д планшет повернули — карточка та же', [пл.имя(), пл.вид(), пл.ошибки]);
}

// ── маршрут ──
const точка = (i, о = {}) => ({lat: 25.2 + i * .003, lon: 55.26 + i * .004, ...о});
const отрезки = () => [
  {kind: 'base', no: 1, label: 'База', order_id: '', address: '', ...точка(0), from: т('22:03', '2026-12-30'), to: т('22:30', '2026-12-30'), min: 27, ongoing: false},
  {kind: 'move', from: т('22:30', '2026-12-30'), to: т('23:10', '2026-12-30'), min: 40, dist_km: 12.4, pts: [[25.2, 55.26], [25.203, 55.264], [25.206, 55.268]], ongoing: false},
  {kind: 'order', no: 2, label: 'Заказ #1207', order_id: '1207', address: 'Башня A, кв. 1204', ...точка(2), from: т('23:10', '2026-12-30'), to: т('00:20', '2026-12-31'), min: 70, ongoing: false},
  {kind: 'gap', from: т('00:20', '2026-12-31'), to: т('00:50', '2026-12-31'), min: 30, a: [25.206, 55.268], b: [25.21, 55.27], ongoing: false},
  {kind: 'stop', no: 3, label: '', order_id: '', address: '', ...точка(4), from: т('00:50', '2026-12-31'), to: т('01:20', '2026-12-31'), min: 30, ongoing: true}];
const ДЕНЬ = (о = {}) => ({timeline: отрезки(), summary: {dist_km: 44.2, moving_min: 140, stops: 8, from: т('22:03', '2026-12-30'), to: т('01:20', '2026-12-31')}, today: true, end: {state: 'standing'}, ...о});

async function маршрут(){
  const м = await лок('star'); м.маршруты = {'Артём|': ДЕНЬ(), 'Артём|2026-12-30': ДЕНЬ({today: false, summary: {dist_km: 39.6, moving_min: 96, stops: 5, from: т('15:57', '2026-12-30'), to: т('21:19', '2026-12-30')}})};
  await м.открой('Артём'); м.висит = 'маршрут'; м.тап(м.$('#routeBtn')); await м.идут(400); п('Е пока сервер считает', [м.вид(), м.текст('#routeBody')]); м.висит = ''; м.ждут.shift().да(); await м.идут(900);
  п('Е STAR: день — числа, где он, с какого по какое', [м.дней[0], м.текст('#routeBody')]);
  п('Е полоса: через полночь подряд', [м.$('.lc-rtBar').getAttribute('aria-valuemax'), м.$$('.lc-rtStrip i').map(e => e.className)]);
  const полоса = () => м.$('.lc-rtBar'); const шаг = async k => { м.клавиша(k, полоса()); await м.идут(400); return [полоса().getAttribute('aria-valuetext'), м.текст('.lc-rtReadout')]; };
  п('Е стрелкой — к первому отрезку', await шаг('ArrowRight')); п('Е дальше — дорога с километрами', await шаг('ArrowRight')); п('Е заказ — с номером и адресом', await шаг('ArrowRight')); п('Е разрыв', await шаг('ArrowRight'));
  п('Е последний идёт сейчас', await шаг('ArrowRight'));
  await м.кнопка('[data-rt="intervals"]'); п('Е «Интервалы» — списком по порядку', м.$$('.lc-rtIntervals li').map(e => м.текст(e))); м.тап(м.$$('.lc-rtIntervals button')[1]); await м.идут(500); п('Е строка списка — тот же отрезок', [м.$$('.lc-rtIntervals button').map(b => b.getAttribute('aria-pressed')).indexOf('true'), м.текст('.lc-rtReadout')]);
  // линия дополнилась под выбранным
  м.маршруты['Артём|'].timeline.unshift({...отрезки()[0], from: т('21:00', '2026-12-30'), to: т('22:03', '2026-12-30'), no: 0}); await м.идут(20500); п('Е день дополнился — выбран тот же отрезок', [м.$('.lc-rtBar').getAttribute('aria-valuemax'), м.текст('.lc-rtReadout')]);
  // дни
  await м.кнопка('[data-rt="older"]'); п('Е вчера — спросили тот день, последняя точка и «день закончился»', [м.дней.at(-1), м.текст('.lc-rtDate'), м.текст('.lc-rtReadout'), !!м.$('[data-rt="today"]')]);
  await м.кнопка('[data-rt="older"]'); п('Е пустой день — словами, без нулей', м.текст('#routeBody')); п('Е слова «финиш» нет нигде', /финиш/i.test(м.$('#phone').textContent));
  await м.кнопка('[data-rt="today"]'); п('Е «Сегодня» возвращает', [м.текст('.lc-rtDate'), !!м.$('[data-rt="today"]'), м.$('[data-rt="newer"]').disabled]);
  const числа = () => /44,2|39,6/.test(м.текст('#routeBody')), раскрыт = числа(); await м.кнопка('[data-rt="intervals"]'); п('Е список раскрыт — трёх чисел нет, закрыт — на месте', [раскрыт, числа()]);
  // календарь
  await м.кнопка('[data-rt="calendar"]'); const дни = () => м.$$('[data-rt="date"]'); п('Е календарь: месяц, завтра закрыто', [м.текст('.lc-rtCalHead strong'), дни().length, дни().filter(b => b.disabled).length, дни().filter(b => b.classList.contains('lc-rtMuted')).length, м.$('[data-rt="nextMonth"]').disabled]);
  await м.кнопка('[data-rt="lastMonth"]'); п('Е месяц назад: старше тридцати дней приглушены', [м.текст('.lc-rtCalHead strong'), дни().filter(b => b.classList.contains('lc-rtMuted')).length]);
  for(let i = 0; i < 14; i++) await м.кнопка('[data-rt="lastMonth"]'); п('Е дальше года не пускает', [м.текст('.lc-rtCalHead strong'), дни().filter(b => !b.disabled).length, м.$('[data-rt="lastMonth"]').disabled]);
  await м.назад(); п('Е назад из календаря — маршрут', [м.вид(), !!м.$('.lc-rtCalHead')]); await м.кнопка('[data-rt="calendar"]'); м.тап(дни().find(b => b.dataset.day === '1')); await м.идут(900); п('Е день из календаря', [м.текст('.lc-rtDate'), /39,6/.test(м.текст('#routeBody'))]);
  await м.назад(); п('Е назад с маршрута — карточка', м.вид()); await м.назад(); п('Е и список', м.вид()); п('Е ошибок нет', м.ошибки);

  const с = await лок('star'); await с.открой('Борис'); await с.кнопка('#routeBtn'); п('Е сегодня ещё не ездил', с.текст('#routeBody'));
  с.маршруты['Борис|2026-12-30'] = СЕТЬ(); await с.кнопка('[data-rt="older"]'); п('Е день не загрузился', с.текст('#routeBody')); с.маршруты['Борис|2026-12-30'] = ДЕНЬ({today: false}); await с.кнопка('[data-rt="retry"]'); п('Е «Повторить» — загрузился', /44,2/.test(с.текст('#routeBody')));
  // поздний ответ другого дня
  с.висит = 'маршрут'; await с.кнопка('[data-rt="older"]'); await с.кнопка('[data-rt="older"]'); const [d2, d3] = с.ждут; d2.да(ДЕНЬ({summary: {dist_km: 99.9, moving_min: 1, stops: 1}})); await с.идут(600); п('Е ответ за другой день на экран не ложится', [с.текст('.lc-rtDate'), /99,9/.test(с.текст('#routeBody')), /Считаю/.test(с.текст('#routeBody'))]); d3.да(); await с.идут(600); п('Е а свой — ложится', с.текст('#routeBody'));
  с.висит = ''; с.ответ.day = '2026-12-20'; await с.идут(11000); await с.кнопка('[data-rt="today"]'); await с.кнопка('[data-rt="calendar"]'); п('Е дни после сегодняшнего закрыты', с.$$('[data-rt="date"]').filter(b => b.disabled).map(b => b.textContent).join(' '));
  п('Е ошибок нет в сбоях', с.ошибки);
}

async function маршрут_оператора(){
  const день = ДЕНЬ(); день.timeline.forEach(x => { delete x.order_id; delete x.address; delete x.label; });     // так отдаёт сервер оператору
  const м = await лок('oper'); м.маршруты = {'Артём|': день}; await м.открой('Артём');
  п('Ж до нажатия — только «Маршрут» и «Приблизить»', [м.$$('#personTools button').map(b => b.textContent), м.$('#routeBtn').getAttribute('aria-pressed'), м.дней.length]);
  await м.кнопка('#routeBtn'); п('Ж «Маршрут» включает линию, карточка на месте', [м.вид(), м.$('#routeBtn').getAttribute('aria-pressed'), м.$$('#personTools button').map(b => b.textContent), м.дней]);
  await м.назад(); п('Ж в списке — «маршрут на карте»', /маршрут на карте/.test(м.текст(м.строка('Артём'))));
  await м.открой('Артём'); await м.кнопка('#shiftTimes'); п('Ж «Интервалы» — маршрут с открытым списком, без дней', [м.вид(), м.$$('.lc-rtIntervals li').map(e => м.текст(e)), ['calendar', 'older', 'newer', 'today'].filter(x => м.$(`[data-rt="${x}"]`))]);
  п('Ж номеров, адресов и дат нет нигде', /#|\d{4}|кв\.|Башня|декабр/.test(м.$('#phone').textContent.replace(/\d\d:\d\d/g, '')));
  const л = await лок('oper'); л.маршруты = {'Артём|': ДЕНЬ()}; await л.открой('Артём'); await л.кнопка('#routeBtn'); await л.кнопка('#shiftTimes'); await л.кнопка('[data-index="2"]'); п('Ж и пришли их сервер — на экране нет', [л.текст('.lc-rtReadout'), /#|кв\.|Башня/.test(л.$('#phone').textContent)]);
  const б = await лок('oper'); б.маршруты = {'Артём|': {timeline: [{kind: 'move', pts: ДЕНЬ().timeline[1].pts}], summary: {}}}; await б.открой('Артём'); await б.кнопка('#routeBtn'); п('Ж пришла одна линия, без времени — линия есть, «Интервалов» нет', [б.$('#routeBtn').getAttribute('aria-pressed'), б.$$('#personTools button').map(b => b.textContent), б.ошибки]);
  await м.назад(); п('Ж назад — карточка с линией', [м.вид(), м.$('#routeBtn').getAttribute('aria-pressed')]); await м.кнопка('#routeBtn'); п('Ж повторно — линия ушла', [м.$('#routeBtn').getAttribute('aria-pressed'), !!м.$('#shiftTimes')]);
  await м.кнопка('#routeBtn'); await м.назад(); await м.открой('Борис'); await м.назад(); п('Ж другой водитель — прежней линии нет', /маршрут на карте/.test(м.текст('#groups')));
  await м.открой('Борис'); await м.кнопка('#routeBtn'); п('Ж маршрута нет — сказано, линии нет', [м.текст('#notice'), м.$('#routeBtn').getAttribute('aria-pressed')]); м.маршруты['Борис|'] = СЕТЬ(); await м.идут(11000); м.маршруты = {'Виктор|': СЕТЬ()}; await м.назад(); await м.открой('Виктор'); await м.кнопка('#routeBtn'); п('Ж не загрузился — сказано', м.текст('#notice'));
  п('Ж дня у оператора не спрашивают', м.дней.every(x => !x[1])); п('Ж ошибок нет', м.ошибки);
}

async function из_чеклиста(){
  const м = await лок('star', {who: 'Игнат', висит: 'точки', ждать: 300}); п('З из чек-листа: имя сразу, остальное заготовкой', [м.вид(), м.имя(), м.$$('#personFacts .lc-skeleton').length > 0, м.$$('#modeActions button').length]);
  м.ждут.shift().да(); м.висит = ''; await м.идут(1200); п('З доехало — карточка с просьбой', [м.вид(), м.имя(), м.действия()]); await м.назад(); п('З «назад» закрывает локатор, а не ведёт в список', [м.закрыт, м.doc.querySelectorAll('.ambar-loc').length]);
  const н = await лок('star', {who: 'Не тот'}); п('З такого водителя нет — список', [н.вид(), н.имена().length > 5]);
  const б = await лок('star', {who: 'Игнат', беда: СЕТЬ()}); п('З не загрузилось — общий отказ с «Повторить»', [б.вид(), б.текст('.lc-error')]);
  const к = await лок('star', {who: 'Игнат'}); к.маршруты['Игнат|'] = ДЕНЬ(); await к.кнопка('#routeBtn'); await к.назад(); п('З с маршрута — в ту же карточку', [к.вид(), к.закрыт]); await к.назад(); п('З и наружу', к.закрыт);
  // меню карты
  const к2 = await лок('star'); await к2.открой('Артём'); await к2.кнопка('#layers'); п('З меню карты: слой отмечен', [к2.$('#layers').getAttribute('aria-expanded'), к2.$$('#mapMenu button').map(b => b.getAttribute('aria-pressed'))]); const меню = () => [к2.$('#layers').getAttribute('aria-expanded'), к2.вид()];
  await к2.назад(); п('З назад закрывает меню, карточка на месте', меню());
  await к2.кнопка('#layers'); к2.тап(к2.$('#back'), {pointerId: undefined}); await к2.идут(900); п('З то же, где у нажатия нет номера пальца', меню());
  await к2.кнопка('#layers'); к2.вниз(к2.$('#back')); await к2.идут(700); к2.вверх(); к2.событие(к2.$('#back'), 'click', {detail: 1, pointerId: 1}); await к2.идут(900); п('З и при долгом нажатии', меню());
  await к2.кнопка('#layers'); к2.клавиша('Escape', к2.хозяин); await к2.идут(900); п('З Escape при открытом меню — только меню', меню());
  await к2.кнопка('#layers'); к2.вниз(к2.$('#back')); await к2.идут(40); к2.вверх(); await к2.идут(700); const повёл = меню();
  await к2.назад(); п('З следующее нажатие — уже шаг назад', [повёл, меню()]); await к2.открой('Артём');
  await к2.кнопка('#layers'); к2.тап(к2.$$('#mapMenu button')[1]); await к2.идут(600); п('З спутник — и при следующем открытии', [к2.$('#phone').dataset.map, (к2.исполнить('L.close(); var L3 = AmbarLocator.open(о_)'), await к2.идут(900), к2.doc.querySelector('.ambar-loc').shadowRoot.querySelector('#phone').dataset.map)]);
  п('З плитки — только карты гугла', [к2.картинки.length > 0, к2.картинки.every(x => /^https:\/\/mt[0-3]\.google\.com\//.test(x))]);
  const лёг = await лок('star', {агент: 'Mozilla/5.0 (Linux; Android 11)', гигабайт: 3}); п('З слабый андроид — облегчённое стекло', лёг.$('#ambar-locator').classList.contains('is-lite')); const айф = await лок('star'); п('З айфон — обычное', айф.$('#ambar-locator').classList.contains('is-lite'));
  const esc = await лок('star'); await esc.открой('Артём'); esc.клавиша('Escape', esc.хозяин); await esc.идут(900); п('З Escape — на шаг назад', esc.вид());
  // под локатором своя страница («Районы») и свой Escape: её шага быть не должно, где бы ни стоял фокус
  let чужих = 0; esc.doc.addEventListener('keydown', e => { if(e.key === 'Escape') чужих++; }); await esc.открой('Артём'); esc.клавиша('Escape', esc.хозяин); await esc.идут(900); const изнутри = [esc.вид(), чужих];
  await esc.открой('Артём'); esc.хозяин.shadowRoot.activeElement?.blur(); esc.клавиша('Escape'); await esc.идут(900); п('З Escape — шаг один, страница под локатором его не слышит', [изнутри, [esc.вид(), чужих]]);
  const тихо = await лок('star', {медиа: ['reduce']}); await тихо.открой('Артём'); await тихо.назад(); п('З «уменьшение движения» — те же шаги', [тихо.вид(), тихо.ошибки]);
  п('З ошибок нет', [м.ошибки, н.ошибки, б.ошибки, к.ошибки, к2.ошибки, лёг.ошибки]);
}

// ── пальцем: высота шторки, полоса дня, листание ──
async function пальцем(){
  const м = await лок('star'), грип = м.$('#grip'), веди = async (el, x, y, dx, dy, {мс = 16, конец = 120} = {}) => { м.вниз(el, x, y); for(let i = 1; i <= 8; i++){ await м.идут(мс); м.веди(x + dx * i / 8, y + dy * i / 8); } if(конец) await м.идут(конец); м.вверх(); await м.идут(900); };
  const вид = () => [м.верх(), м.$('#scroll').inert, м.$('#back').style.visibility];
  п('Л три высоты: начало — на 52 %', вид()); await веди(грип, 220, 500, 0, -330); п('Л вверх — во весь рост, кнопок карты нет', вид()); м.отдача.length = 0; await веди(грип, 220, 30, 0, 460); п('Л вниз — снова середина, один щелчок', [вид(), м.отдача]);
  await веди(грип, 220, 500, 0, 300); п('Л ещё ниже — свёрнута, список не нажимается', вид()); await веди(грип, 220, 830, 0, -60, {мс: 8, конец: 0}); п('Л короткий бросок вверх — на одну высоту', вид());
  м.вниз(грип, 220, 500); м.вверх(); await м.идут(900); п('Л касание ручки — во весь рост', м.верх()); м.клавиша('ArrowDown', грип); await м.идут(900); п('Л стрелкой вниз — середина', м.верх());
  // поймали на ходу
  м.вниз(грип, 220, 500); for(let i = 1; i <= 8; i++){ await м.идут(16); м.веди(220, 500 - 40 * i); } м.вверх(); await м.идут(60); const лету = м.верх(); м.вниз(грип, 220, лету + 20); await м.идут(200); п('Л поймали на ходу — стоит под пальцем', [лету > 16 && лету < 497, м.верх() === лету]); м.вверх(); await м.идут(900);
  await м.назад(); const н = await лок('star'); const с = н.строка('Борис'); н.вниз(с, 200, 600); for(let i = 1; i <= 8; i++){ await н.идут(16); н.веди(200, 600 - 20 * i); } н.вверх(); н.событие(с, 'click', {detail: 1, pointerId: 1}); await н.идут(900); п('Л потянули за строку — шторка, а не карточка', [н.вид(), н.верх()]);

  const д = await лок('star'); д.маршруты = {'Артём|': ДЕНЬ(), 'Артём|2026-12-30': ДЕНЬ({today: false})}; await д.открой('Артём'); await д.кнопка('#routeBtn'); const полоса = () => д.$('.lc-rtBar');
  д.отдача.length = 0; const левый = полоса().getBoundingClientRect().left; д.вниз(полоса(), левый + 20, 400); await д.идут(50); const первый = [д.текст('.lc-rtReadout'), д.$('#timePop').textContent, д.$('#timePop').hidden]; for(const x of [40, 60, 90, 110, 140, 170, 200, 230]){ await д.идут(20); д.веди(левый + x, 400); }
  п('Л палец по полосе: отрезок и время под пальцем', [первый, д.текст('.lc-rtReadout'), д.$('#timePop').textContent]); п('Л граница отрезка — один щелчок', д.отдача); д.вверх(); await д.идут(500); п('Л отпустили — отрезок выбран, пузыря нет', [д.текст('.lc-rtReadout'), д.$('#timePop').hidden]);
  д.вниз(полоса(), левый + 399, 400); await д.идут(30); п('Л самый конец полосы — последний', д.$('#timePop').textContent); д.вверх(); await д.идут(500); const коснись = async x => { д.вниз(полоса(), левый + x, 400); await д.идут(30); д.вверх(); await д.идут(500); return д.$('.lc-rtReadout strong').textContent; }; п('Л коснулись отрезка — он; его же ещё раз — весь день', [await коснись(150), await коснись(150)]);
  await веди2(д, '[data-rt-swipe="card"]', -160); п('Л смахнули карточку — следующий отрезок', д.текст('.lc-rtReadout')); await веди2(д, '[data-rt-swipe="card"]', -50); п('Л чуть-чуть — на месте', д.текст('.lc-rtReadout')); await веди2(д, '[data-rt-swipe="day"]', 160); п('Л смахнули день вправо — вчера', д.текст('.lc-rtDate')); await веди2(д, '[data-rt-swipe="day"]', -160); п('Л обратно — сегодня', д.текст('.lc-rtDate')); const под_пальцем = async dx => { const e = д.$('[data-rt-swipe="day"]'), r = e.getBoundingClientRect(); д.вниз(e, r.left + 200, r.top + 20); for(let i = 1; i <= 8; i++){ await д.идут(16); д.веди(r.left + 200 + dx * i / 8, r.top + 20); } const n = д.$$('.lc-rtGuest').length; await д.идут(120); д.вверх(); await д.идут(1200); return n; };
  п('Л завтра нет: ни под пальцем, ни потом', [await под_пальцем(-160), д.текст('.lc-rtDate')]); п('Л вчерашний день виден уже под пальцем', [await под_пальцем(60), д.текст('.lc-rtDate')]);
  // под пальцем ничего не меняется
  д.вниз(полоса(), левый + 20, 400); const з = д.загрузок; await д.идут(11000); const во_время = [д.загрузок > з, д.$('.lc-rtStrip').children.length]; д.вверх(); await д.идут(600); п('Л опрос под пальцем ничего не сбивает', [во_время, д.вид()]); п('Л ошибок нет', [м.ошибки, н.ошибки, д.ошибки]);
}
const веди2 = async (м, s, dx) => { const e = м.$(s); if(!e) return; const r = e.getBoundingClientRect(), x = r.left + 200, y = r.top + 20; м.вниз(e, x, y); for(let i = 1; i <= 8; i++){ await м.идут(16); м.веди(x + dx * i / 8, y); } await м.идут(120); м.вверх(); await м.идут(1200); };

// ── карта ──
const сдвиг = (a, b) => a && b ? [b[0] - a[0], b[1] - a[1]] : null, рядом = (a, b, на = 2) => !!a && !!b && Math.abs(a[0] - b[0]) <= на && Math.abs(a[1] - b[1]) <= на;
async function карта(){
  const м = await лок('star'); const все = ['Артём', 'Борис', 'Виктор', 'Глеб', 'Игнат', 'Лев', 'Планшет', 'iPad Star'];
  const в_кадре = () => все.filter(x => { const т = м.где(x); return !т || т[0] < 10 || т[0] > 430 || т[1] < 16 || т[1] > м.верх(); });
  п('И в начале все точки над шторкой', в_кадре());
  const было = м.где('Глеб'); м.человек('Артём').orders = 9; await м.идут(20500); п('И опрос карту не двигает', рядом(было, м.где('Глеб'), 0));
  // едет один — остальные на месте, метка доезжает за 1,2 с и даёт одно кольцо
  const Артём = м.где('Артём'); м.человек('Артём').lat += .004; await м.до_опроса(); const кольца = м.$$('.lc-map-echo').length, в_пути = м.где('Артём'); await м.идут(1300);
  п('И новая точка: кольцо одно, едет, потом на месте', [кольца, сдвиг(Артём, в_пути)[1] < 0, сдвиг(в_пути, м.где('Артём'))[1] < 0, м.$$('.lc-map-echo').length, рядом(было, м.где('Глеб'), 0)]);
  const стоит = м.где('Артём'); await м.идут(3000); п('И дальше стоит', рядом(стоит, м.где('Артём'), 0));
  // рукой
  const до = м.где('Глеб'); await м.сдвинь(60, 40); п('И сдвинули рукой — на столько же', рядом([до[0] + 60, до[1] + 40], м.где('Глеб'), 1)); const рукой = м.где('Глеб');
  м.человек('Артём').lat += .004; await м.идут(20500); п('И два опроса карту не возвращают', рядом(рукой, м.где('Глеб'), 0));
  await м.сдвинь(190, 170); const ушли = в_кадре().length > 0; await м.кнопка('#fit'); п('И «Показать всех» — снова все в кадре', [ушли, в_кадре()]);
  // человек
  await м.открой('Глеб'); const x = м.где('Глеб'); п('И выбранный — посреди свободного места', [Math.abs(x[0] - 220) <= 6, x[1] > 40 && x[1] < м.верх()]);
  await м.назад(); await м.открой('Артём'); const д = м.где('Артём'); м.человек('Артём').lat += .003; await м.идут(12000); п('И едет — карта за ним', рядом(д, м.где('Артём'), 1));
  await м.сдвинь(50, 30); const р = м.где('Артём'); м.человек('Артём').lat += .003; await м.идут(12000); п('И карту взяли рукой — больше не за ним', [сдвиг(р, м.где('Артём'))[1] < -2]);
  const к = м.где('Артём'); await м.кнопка('#closer'); п('И «Приблизить» — ближе и снова посреди', [Math.abs(м.где('Артём')[0] - 220) <= 6, рядом(к, м.где('Артём'), 1)]);
  await м.пальцем(20, 30); п('И касание пустой карты в карточке — шаг назад', [м.вид(), м.закрыт]); await м.пальцем(20, 30); п('И в списке — ничего', [м.вид(), м.закрыт]);
  await м.метка('Лев'); п('И метка открывает карточку', [м.вид(), м.имя()]); await м.назад(); п('И ошибок нет', м.ошибки);

  // пятеро в одной точке
  const одна = ['Артём', 'Борис', 'Денис', 'Егор', 'Захар'].map((имя, i) => водитель(имя, 'B1', 'Первый', {lat: 25.2, lon: 55.27, mode: i === 3 ? ПРОСИТ() : режим()})); const г = await лок('oper', {данные: [...одна, водитель('Лев', 'B3', 'Третий', {lat: 25.1, lon: 55.2})]});
  п('И пятеро в одной точке — одна метка с числом', [г.метки().find(x => x.startsWith('Группа')), г.$('.lc-pin-group .lc-pin-icon').textContent, !!г.$('.lc-pin-group .lc-pin-exit'), !!г.$('.lc-pin-group .lc-pin-game')]);
  г.отдача.length = 0; await г.метка('Группа'); п('И на группу — лёгкий отклик, один', [...г.отдача]); await г.идут(600); const имена = одна.map(x => x.driver), места = имена.map(x => String(г.где(x))); п('И нажали — веером, каждый отдельно', [г.вид(), г.метки().filter(x => x.startsWith('Группа')).length, new Set(места).size]);
  await г.метка('Егор'); п('И любого можно открыть', [г.вид(), г.имя()]); await г.назад(); await г.идут(600); await г.метка('Группа'); await г.идут(600); await г.пальцем(20, 30); await г.идут(600); п('И мимо — веер складывается', [г.вид(), г.метки().filter(x => x.startsWith('Группа')).length]); п('И ошибок нет в группе', г.ошибки);
  // выбран один, рядом в той же точке — кто просит: от него к точке линия, и камера едет
  const чернила = г.$$('.lc-map-canvas').find(e => e.tagName === 'CANVAS').getContext('2d'); let линий = 0; г.тап(г.строка('Артём')); for(let i = 0; i < 70; i++){ await г.идут(16); линий = Math.max(линий, чернила.линий); } const встала = чернила.линий;
  await г.назад(); п('И линия к точке едет без следа, в списке её нет', [линий, встала, чернила.линий]);
  const пара = await лок('oper', {данные: [водитель('Артём', 'B1', 'Первый', {lat: 25.2, lon: 55.27, mode: ПРОСИТ()})]}); п('И просит снять — кружок на метке', [!!пара.$('.lc-pin-request .lc-pin-exit'), !!пара.$('.lc-pin-hidden')]);
}

// ── страницы: настоящие whereOpen и whereClose ──
async function страницы(){
  for(const роль of ['star', 'oper']){
    const star = роль === 'star', ов = star ? '#whOv' : '#whereOv', м = страница({начало: НАЧАЛО, тело: `<button id="from"></button><button id="hdrMore"></button><div id="ambar-hub"><button class="hb-locator"></button></div><div id="${ов.slice(1)}"></div>`, размеры: {'.lc-slide': [392, 52], '.lc-knob': [44, 44, 4, 4], '#from': [60, 40, 20, 700], '.hb-locator': [412, 120, 14, 90]}});
    const ушло = [], доска = []; место = 0; const люди = {drivers: [водитель('Артём', 'B1', 'Первый'), водитель('Борис', 'B1', 'Первый', {mode: ПРОСИТ()})], day: '2026-12-31'};
    const сеть = (путь, o = {}) => { ушло.push([o.method || 'GET', путь, o.params || o.body || {}]); return Promise.resolve(копия(/route/.test(путь) ? ДЕНЬ() : /where$/.test(путь) ? люди : {ok: true, mode: режим({rev: 9, period: 'п4'}), tetris: {open: [1], closed: [2]}})); };
    Object.assign(м.ctx, {HIDE: false, PANIC: false, curOp: 'Олеся', ownerApi: {ownerFetch: сеть}, opApi: {opFetch: сеть}, $: id => м.$('#' + id), showOv: id => м.$('#' + id).classList.add('show'), hideOv: id => м.$('#' + id).classList.remove('show'), TTR: {put: (...a) => доска.push(a), next: () => 77}});
    м.исполнить(вход.код); м.исполнить(вход.страницы[роль]);
    const открыть = (имя = '') => м.исполнить(star ? `whereOpen(${JSON.stringify(имя)}, document.getElementById('from'))` : 'whereOpen(document.getElementById("from"))'), т = () => м.$('.ambar-loc')?.shadowRoot, вид = () => [м.$(ов).classList.contains('show'), м.$$('.ambar-loc').length, м.исполнить('!!LOC')];
    м.ctx.HIDE = м.ctx.PANIC = true; открыть(); п(`К ${роль}: под шторой локатор не открывается`, вид()); м.ctx.HIDE = м.ctx.PANIC = false;
    открыть(); открыть(); await м.идут(1500); п(`К ${роль}: открыт один, спросил точки`, [вид(), ушло]); ушло.length = 0;
    const нажать = async s => { const b = т().querySelector(s); if(b){ м.тап(b); await м.идут(900); } }, строка = имя => [...т().querySelectorAll('.lc-row[data-id]')].find(e => e.querySelector('.lc-focus').textContent === имя);
    м.тап(строка('Артём')); await м.идут(900); await нажать('#routeBtn'); п(`К ${роль}: маршрут — чей и за какой день`, ушло.filter(x => /route/.test(x[1]))); ушло.length = 0; if(star) await нажать('#back');
    const k = т().querySelector('.lc-knob'), r = k.getBoundingClientRect(); м.вниз(k, r.left + 22, r.top + 22); for(let i = 1; i < 9; i++){ await м.идут(16); м.веди(r.left + 22 + 340 * i / 8, r.top + 22); } м.вверх(); await м.идут(900);
    п(`К ${роль}: ввести — водитель, да, прежний ключ`, ушло.filter(x => x[0] === 'POST')); п(`К ${роль}: свежие просьбы — странице`, доска); ушло.length = 0;
    await нажать('#back'); м.тап(строка('Борис')); await м.идут(900); await нажать('[data-decision="lift"]'); п(`К ${роль}: ответ на просьбу`, ушло.filter(x => x[0] === 'POST'));
    м.исполнить('whereClose(); whereClose()'); п(`К ${роль}: закрыт страницей — не осталось ничего`, [вид(), м.дел()]);
    if(star){ открыть('Борис'); await м.идут(1500); п('К star: из чек-листа — сразу его карточка', [т().querySelector('#phone').dataset.view, т().querySelector('.lc-focus').textContent]); м.исполнить('whereClose()');
      // пока локатор открыт, «Районы» под ним рисуют себя заново: складывается он в их новую кнопку, туда же и фокус
      const кнопка = () => м.$('#ambar-hub .hb-locator'), складка = () => м.движения.filter(д => д.el.id === 'stage').at(-1).кадры.map(к => к.clipPath || '').at(-1);
      const закрыть = async () => { await нажать('#back'); await м.идут(600); return [м.$$('.ambar-loc').length, складка(), м.doc.activeElement === кнопка()]; };
      м.исполнить(`whereOpen('', document.querySelector('#ambar-hub .hb-locator'))`); await м.идут(900); const та = await закрыть();
      м.исполнить(`whereOpen('', document.querySelector('#ambar-hub .hb-locator'))`); await м.идут(900); м.$('#ambar-hub').innerHTML = '<button class="hb-locator"></button>'; п('К star: «Районы» под локатором перерисовались — складывается в новую кнопку', [та, await закрыть()]);
      м.$('#ambar-hub').insertAdjacentHTML('beforebegin', '<button id="row"></button>'); м.исполнить(`whereOpen('Борис', document.querySelector('#row'))`); await м.идут(1500); м.$('#row').remove(); кнопка().blur(); п('К star: строки чек-листа уже нет — на «Районы» не уводит', await закрыть()); }
    else { м.doc.body.classList.add('light'); открыть(); await м.идут(900); const было = т().querySelector('#phone').dataset.theme; м.doc.body.classList.remove('light'); м.исполнить('LOC.theme()'); п('К oper: тема — со страницы', [было, т().querySelector('#phone').dataset.theme]); м.исполнить('whereClose()'); }
    п(`К ${роль}: ошибок нет`, м.ошибки);
  }
}

async function фокус(){
  const м = await лок('star'), a = () => м.хозяин.shadowRoot.activeElement, нажми = async s => { const b = typeof s === 'string' ? м.$(s) : s; b.focus(); м.тап(b, {detail: 0}); await м.идут(900); return кто(); };
  const кто = (e = a()) => !e ? м.doc.activeElement?.id || null : e.id ? '#' + e.id : e.dataset.rt ? 'rt=' + e.dataset.rt + (e.dataset.day ? ' ' + e.dataset.day : '') : e.dataset.layer ? 'слой ' + e.dataset.layer : e.dataset.id != null ? e.querySelector('.lc-focus').textContent : e.getAttribute('aria-label') || м.текст(e) || e.className;
  м.маршруты['Артём|'] = м.маршруты['Артём|2026-12-30'] = ДЕНЬ();
  п('Ф открыли — фокус внутри, для чтения это окно', [кто(), ...['role', 'aria-modal', 'aria-label'].map(k => м.$('#phone').getAttribute(k)), м.$('#panel').getAttribute('aria-labelledby'), м.$('#grip').getAttribute('aria-label')]);
  const круг = []; for(let i = 0; i < 80; i++){ м.таб(); if(круг.includes(кто())) break; круг.push(кто()); }
  п('Ф Tab ходит по кругу и под локатор не уходит', [круг[0], круг.length > 20, круг.includes('from'), ['#back', '#fit', '#layers', '#grip', 'Артём', 'Кирилл'].map(x => круг.includes(x)), кто() === круг[0]]);
  м.таб(true); п('Ф назад с первой — на последнюю', [кто() === круг.at(-1), круг.at(-1)]);
  м.$('#phone').focus(); м.таб(true); п('Ф назад с самого окна — тоже', кто() === круг.at(-1));
  a().blur(); м.таб(); п('Ф фокус потерялся — первый Tab вернёт внутрь', кто());
  м.сверху = м.doc.querySelector('#from'); a().blur(); м.клавиша('Escape'); await м.идут(600); м.таб(); п('Ф поверх звонок — его клавиши не наши', [м.вид(), a() && кто(), м.закрыт]); м.сверху = null;
  п('Ф строка открыла карточку — фокус на ней', await нажми(м.строка('Артём'))); м.таб(); п('Ф дальше по порядку', кто());
  const свой = []; for(let i = 0; i < 40; i++){ if(свой.includes(кто())) break; свой.push(кто()); м.таб(); } п('Ф в карточке — только то, что видно', свой.filter(x => !/сети/.test(x)));
  п('Ф меню карты — на нынешней', await нажми('#layers')); п('Ф выбрали — снова на кнопке меню', await нажми('[data-layer="1"]')); п('Ф открыли ещё раз — на новой', await нажми('#layers'));
  м.клавиша('Escape'); await м.идут(600); п('Ф Escape закрыл меню — на кнопке меню', [кто(), м.вид()]); await нажми('#layers'); await нажми('[data-layer="0"]');
  п('Ф маршрут — фокус на нём', [await нажми('#routeBtn'), м.вид()]);
  п('Ф календарь — на выбранном дне', await нажми('[data-rt=calendar]')); п('Ф другой месяц — на той же стрелке', await нажми('[data-rt=lastMonth]')); п('Ф закрыли календарь — на дате', await нажми('[data-rt=close]'));
  п('Ф прошлый день — на той же стрелке', await нажми('[data-rt=older]')); п('Ф снова сегодня, дальше некуда — на дате', [await нажми('[data-rt=newer]'), м.$('[data-rt=newer]').hasAttribute('disabled')]);
  await нажми('[data-rt=calendar]'); п('Ф выбрали день — на дате', await нажми('[data-rt=date][data-day="1"]')); п('Ф отрезки открыты — на той же кнопке', await нажми('[data-rt=intervals]'));
  await м.до_опроса(); п('Ф опрос фокус не сдвинул', кто());
  м.клавиша('Escape'); await м.идут(900); п('Ф назад к карточке — на «Маршрут»', [кто(), м.вид()]); м.клавиша('Escape'); await м.идут(900); п('Ф назад к списку — на ту же строку', [кто(), м.вид()]);
  п('Ф счётчик остался на месте — и фокус', await нажми('#modeExits')); п('Ф крестик ушёл — на счётчик, с которого пришли', await нажми('#clearMode')); await нажми('#modeActive'); п('Ф то же со вторым', await нажми('#clearMode'));
  await нажми(м.строка('Артём')); м.наКоманду = {ok: true, mode: В_РЕЖИМЕ({rev: 9, period: 'п9'})}; м.$('.lc-slide').focus(); м.клавиша('Enter'); await м.идут(300); const рано = м.команды.length; for(let i = 0; i < 9; i++) м.клавиша('ArrowRight'); м.клавиша('Enter'); await м.идут(500); п('Ф ползунок сработал — фокус на следующем; Enter без сдвига ничего не шлёт', [кто(), рано, м.команды.length]);
  await м.назад(); await м.открой('Игнат'); м.наРешение = {ok: true, mode: В_РЕЖИМЕ({rev: 9, period: 'п9'})}; await м.идут(1200); м.$('[data-decision=leave]').focus(); м.тап(м.$('[data-decision=leave]'), {detail: 0}); await м.идут(500); п('Ф решили — кнопок нет, фокус на карточке', [кто(), м.действия()]);
  await м.назад(); м.$('#scroll').focus(); м.клавиша('Escape'); await м.идут(900); п('Ф закрыли — фокус там, откуда открывали', [м.закрыт, м.doc.activeElement?.id, м.doc.activeElement?.style.outline || '']);
  const р = await лок('star'); р.таб(); await р.назад(); const к = р.doc.querySelector('#from'); п('Ф закрыли пальцем — рамки на кнопке нет, ушёл с неё — как было', [р.doc.activeElement === к, к.style.outline || '', (к.blur(), к.style.outline || '')]);
  const о = await лок('oper', {ширина: 1408, высота: 881, данные: состав().filter(x => !x.senior && !x.device)}); о.маршруты['Артём|'] = ДЕНЬ();
  const б = () => { const e = о.хозяин.shadowRoot.activeElement; return e && (e.id || e.dataset.rt || e.querySelector('.lc-focus')?.textContent || e.getAttribute('aria-label') || о.текст(e)); };
  const путь = []; for(let i = 0; i < 80; i++){ о.таб(); if(путь.includes(б())) break; путь.push(б()); } п('Ф планшет: шторки нет — и в круге её нет, районы есть', [путь.includes('grip'), путь.includes('B2'), путь.includes('back')]);
  const с = о.строка('Артём'); с.focus(); о.тап(с, {detail: 0}); await о.идут(900); п('Ф планшет: список на месте — фокус остаётся на строке', б());
  о.$('#routeBtn').focus(); о.тап(о.$('#routeBtn'), {detail: 0}); await о.идут(900); п('Ф планшет оператора: линия показана — фокус там же', [б(), о.$('#routeBtn').getAttribute('aria-pressed'), !!о.$('#shiftTimes')]);
  const у = await лок('star'); у.строка('Артём').focus(); у.ответ.drivers = у.ответ.drivers.filter(x => x.driver !== 'Артём'); await у.до_опроса(); п('Ф человек ушёл из списка — фокус не переехал на соседа', [у.имена().includes('Артём'), у.хозяин.shadowRoot.activeElement?.className || '']);
  const стиль = м2 => м2.doc.querySelectorAll('.ambar-loc')[0].shadowRoot.querySelector('style').textContent, ш = стиль(у);
  п('Ф рамка с клавиш — у всего, у карты и списка тоже', [/#ambar-locator :focus-visible\{outline:2px solid/.test(ш), /:is\(\.lc-map,\.lc-scroll\):focus-visible\{outline:2px solid/.test(ш)]);
  п('Ф ошибок нет', [м.ошибки, о.ошибки, у.ошибки]);
}

(async () => {
  const части = {А: открытие, Б: список, В: карточка, Г: просьба, Д: фильтры, Е: маршрут, Ж: маршрут_оператора, З: из_чеклиста, И: карта, К: страницы, Л: пальцем, Ф: фокус};
  for(const [имя, f] of Object.entries(части)) if(!вход.части || вход.части.includes(имя)) await часть(имя, f);
  process.stdout.write(JSON.stringify(ПУНКТЫ));
})();
