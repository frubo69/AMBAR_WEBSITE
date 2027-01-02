'use strict';
/* Сцены для tools/test_hub_ui.py: что делает человек на «Районах» и что он после этого видит.
 * Страница — настоящая (tools/hub_page.js), сервер под ней — настоящий, база — в памяти.
 * Каждая сцена начинается на чистой базе: 17 марта 2027, 20:00 по Дубаю (мир() в test_hub_api.py).
 */
module.exports = я => {
const {ui, tap, put, wait, calm, open, state, posts, other, flash, at, words, plain, view, layer, top, button, has, all, root, doc, win, nav, net, mem, LOG, bad,
  http, send, scroll, feels, timers, seen, label, ok} = я;
const go = async (...names) => { for(const n of names) await tap(n); };
const person = (s, id) => s.people.find(x => x.id === id), car = (s, id) => s.cars.find(x => x.id === id);
const star = k => LOG.filter(x => x[0] === k);
const close = async () => { while(layer()) { ui.back(); await calm(); } };
const field = sel => top().querySelector(sel), val = sel => (field(sel) || {}).value;
// Суть состояния без журнала, версий и времени: «Вернуть» обязано дать ровно прежнее.
const core = s => JSON.stringify({...s, ver: 0, now: 0, history: 0, today: 0, people: s.people.map(p => ({...p, ver: 0}))});
const fresh = async () => { ui.refresh(); await calm(); };
const ROUTES = s => [['home', {}], ['shifts', {}], ['shifts', {area: 'B1'}], ['shifts', {area: 'B4'}], ['areas', {}], ['people', {}], ['access', {}], ['cars', {}], ['garage', {}],
  ['repairs', {}], ['rents', {}], ['contracts', {}], ['carPayments', {}], ['phones', {}], ['phones', {tab: 1}], ['items', {}], ['deadlines', {}], ['visas', {}], ['history', {}],
  ['mileage', {}], ['search', {q: 'ар'}], ['finance', {period: 'today'}], ['orders', {area: 'B1'}], ['result', {id: 'Артём', period: 'month'}], ['result', {id: 'Олеся', period: 'month'}],
  ['repairIn', {id: 'car_1'}], ['repairOut', {id: 'car_5'}]].concat(s.people.map(x => ['person', {id: x.id}]), s.cars.map(x => ['car', {id: x.id}]),
  s.phones.map(x => ['phone', {id: x.id}]), s.rents.map(x => ['rent', {id: x.id}]));
const JUNK = /undefined|NaN|\[object|null|Invalid|�/;

// Каждую кнопку каждой страницы и каждого окна — один раз. Запись при этом не уходит.
async function walk(part, parts){
  ui.show(); await calm();
  const s = await state(), real = я.H.req, junk = [], falls = []; let n = 0;
  я.H.req = (m, p, b) => m === 'GET' ? real(m, p, b) : Promise.resolve({status: 503, data: {error: 'db'}});
  const list = e => all(e, 'button,summary').filter(b => seen(b) && !b.disabled);
  const start = async (r, p) => { await close(); await open(r, JSON.parse(JSON.stringify(p))); };
  const look = how => { const t = words(top()) + ' ' + flash(); if(JUNK.test(t)) junk.push(how + ': ' + t.match(new RegExp('.{0,40}(' + JUNK.source + ').{0,40}'))[0]); };
  const press = async (b, how) => { try{ await tap(b); n++; look(how); return true; }catch(e){ falls.push(how + ': ' + String(e.stack).split('\n').slice(0, 2).join(' | ')); return false; } };
  const routes = ROUTES(s).filter((_, i) => i % parts === part);
  for(const [r, p] of routes){
    const name = r + (p.id || p.area || '');
    try{ await start(r, p); look(name); }catch(e){ falls.push(name + ': ' + e.message); continue; }
    for(let i = 0, k = list(view()).length; i < k; i++){
      await start(r, p);
      const b = list(view())[i]; if(!b) continue;
      const how = name + ' › ' + (plain(b) || label(b));
      if(!await press(b, how) || !layer()) continue;
      for(let j = 0, m = Math.min(14, list(layer()).length); j < m; j++){
        await start(r, p);
        const again = list(view())[i]; if(!again) break;
        await tap(again); if(!layer()) break;
        const c = list(layer())[j]; if(c) await press(c, how + ' › ' + (plain(c) || label(c)));
      }
    }
  }
  я.H.req = real;
  ok(`обход ${part + 1}: страницы и нажатия есть`, routes.length > 5 && n > 100, true);
  ok(`обход ${part + 1}: ни одного сбоя`, falls.slice(0, 5), []);
  ok(`обход ${part + 1}: ни «undefined», ни «NaN» на экране`, [...new Set(junk)].slice(0, 5), []);
}

return {
  обход1: () => walk(0, 6), обход2: () => walk(1, 6), обход3: () => walk(2, 6), обход4: () => walk(3, 6), обход5: () => walk(4, 6), обход6: () => walk(5, 6),

  async вход(){
    net.mode = 'нет сети'; ui.show();
    ok('пока ответа нет — каркас с пятью районами, без людей', [at(), ['B1', 'B2', 'B3', 'B4', 'B5'].every(c => words(view()).includes(c)), view().querySelector('.hb-page').inert, ui.back === undefined],
      ['home', true, true, false]);
    await calm();
    ok('сети нет — так и сказано, есть чем повторить', [has('Попробовать ещё раз'), words(view()).includes('Не удалось загрузить')], [true, true]);
    net.mode = ''; await tap('Попробовать ещё раз');
    ok('сеть вернулась — страница на месте', [words(view()).includes('Команда / 14 / на работе'), words(view()).includes('Не удалось')], [true, false]);
    await go('Машины', 'Все машины');
    ok('зашли глубже', at(), 'garage');
    ui.show(); await calm();
    ok('нажали «Районы» ещё раз — в начало', at(), 'home');
    await go('Машины'); ui.hide();
    ok('ушли на другую вкладку — раздела не видно', root.classList.contains('hb-shown'), false);
    const n = net.calls.length; timers.forEach(f => f()); await calm();
    ok('и в сеть он не ходит', net.calls.length, n);
    ui.show(); await calm();
    ok('вернулись — стоит там, где был', [at(), root.classList.contains('hb-shown')], ['cars', true]);
    const m = net.calls.length; timers.forEach(f => f()); await calm();
    ok('открыт — перечитывает сам', net.calls.slice(m).some(c => c[1] === '/api/owner/hub'), true);
    doc.hidden = true; const k = net.calls.length; timers.forEach(f => f()); await calm(); doc.hidden = false;
    ok('телефон погас — не ходит', net.calls.length, k);
    ok('состояние прочитано', await ui.state(), true);
  },

  async счёт(){
    for(const [op, args] of [['phone.add', {model: 'Galaxy A15', number: '+971000000101'}], ['item.add', {group: 'Ключи', name: 'Ключ от склада', note: ''}],
      ['item.add', {group: 'Базы', name: 'База один', address: 'Дом 1'}]]) ok('завели: ' + op, await other(op, args), 200);
    const s = await state(), home = {}, N = {};
    ui.show(); await calm();
    ok('смены на главной', words(view().querySelector('.hb-thead')), 'Смены / Открыто / 1 / из / 5');
    const num = t => { const e = all(view(), 'button,section').filter(b => plain(b).startsWith(t)).at(-1); return e ? +plain(e.querySelector('.hb-num') || e).replace(/\D/g, '') : null; };
    for(const t of ['Команда', 'Машины']) home[t] = num(t);
    const rows = sel => all(view(), sel).filter(seen).length;
    await open('people'); N['Команда'] = rows('.hb-pp-personRow');
    await open('garage'); N['Машины'] = s.cars.filter(c => words(view()).includes(c.plate.split(' ')[1])).length;
    ok('числа главной — ровно то, что на их страницах', home, N);
    await open('shifts');
    ok('на «Сменах» — тот же счёт', plain(view().querySelector('.hb-top p')), 'Открыто 1 из 5 · закрыто 0');
    const wrong = [];
    for(const [r, p] of ROUTES(s)){
      await open(r, JSON.parse(JSON.stringify(p)));
      for(const c of all(view(), '.hb-card')){
        const h = c.querySelector('.hb-head'), n = h && plain(h.children.at(-1));
        if(!h || h.parentElement !== c || !/^\d+$/.test(n)) continue;
        const list = c.children.filter(x => x !== h && !x.classList.contains('hb-empty'));
        const real = list.length === 1 && list[0].children.length && !/hb-(row|entry|pp-personRow|access-row)/.test(list[0].className) ? list[0].children.filter(x => !x.classList.contains('hb-empty')).length : list.length;
        if(+n !== real) wrong.push(`${r}${p.id || p.area || ''} · ${plain(h)} · строк ${real}`);
      }
    }
    ok('над каждым списком — столько, сколько строк под ним', wrong, []);
  },

  async запись(){
    ui.show(); await calm();
    const было = await state();
    await go('Команда', 'Телефоны', 'Добавить аппарат');
    await put('#hb-modelField', 'Galaxy A15'); await put('#hb-numberField', '+971 00 000 0101');
    await tap(all(layer(), '.hb-sheetFoot .hb-btn').at(-1));
    const p = posts('phone.add').at(-1)[2], стало = await state();
    ok('ушло одно действие с тем, что видел, и своим номером', [posts().length, Object.keys(p).sort(), p.args.model, Object.keys(p.seen).length === Object.keys(было.ver).length, /^[0-9a-f]{24}$/.test(p.op_id)],
      [1, ['args', 'op', 'op_id', 'seen'], 'Galaxy A15', true, true]);
    ok('аппарат записан', стало.phones.length, было.phones.length + 1);
    ok('сказано, что вышло, и есть «Вернуть»', [/Galaxy A15/.test(words(view()) + flash()), has('Вернуть')], [true, true]);
    ok('отклик — «записано»', feels().at(-1), 'success');
    await tap('Вернуть');
    ok('«Вернуть» — всё как было', core(await state()) === core(было), true);
    ok('и об этом сказано', flash().includes('Изменение отменено'), true);
  },

  async повтор(){
    ui.show(); await calm();
    const n = (await state()).items.length, save = () => tap(all(layer(), '.hb-sheetFoot .hb-btn').at(-1));
    await open('items'); await go('Добавить', 'Ключи'); await put('#hb-nameField', 'Ключ от склада');
    net.mode = 'ответ потерян'; await save();
    ok('ответ потерялся — форма стоит, слова целы', [!!layer(), val('#hb-nameField'), flash().includes('Не сохранилось'), feels().at(-1)], [true, 'Ключ от склада', true, 'error']);
    ok('а на сервере уже записано', (await state()).items.length, n + 1);
    net.mode = ''; await save();
    const ids = posts('item.add').map(c => c[2].op_id);
    ok('повтор едет с тем же номером — второй вещи нет', [ids.length, ids[0] === ids[1], (await state()).items.length], [2, true, n + 1]);
    await open('items'); await go('Добавить', 'Ключи'); await put('#hb-nameField', 'Ключ от офиса');
    net.mode = 'сбой'; await save();
    ok('сервер сбоит — форма стоит', [!!layer(), val('#hb-nameField'), flash().includes('Не сохранилось')], [true, 'Ключ от офиса', true]);
    net.mode = ''; await close();
    const k = net.calls.length; nav.onLine = false;
    await open('items'); await go('Добавить', 'Ключи'); await put('#hb-nameField', 'Ключ от базы'); await save();
    ok('телефон без сети — ничего не шлём и говорим об этом', [posts().length, flash().includes('OFFLINE'), !!layer()], [net.calls.slice(0, k).filter(c => c[0] === 'POST').length, true, true]);
    nav.onLine = true;
  },

  async отказ(){
    ui.show(); await calm(); await open('phones'); await tap('Добавить аппарат');
    ok('другой уже завёл этот номер', await other('phone.add', {model: 'Honor X7', number: '+971000000555'}), 200);
    const save = async v => { await put('#hb-numberField', v); await tap(all(layer(), '.hb-sheetFoot .hb-btn').at(-1)); return [flash(), field('#hb-numberField').getAttribute('aria-invalid')]; };
    await put('#hb-modelField', 'Honor X9');
    ok('страница о номере не знает — отказывает сервер, словом и у своего поля', await save('+971 00 000 0555'), ['Такой номер уже есть', 'true']);
    ok('запрос ушёл, слова целы', [posts().length, val('#hb-modelField')], [1, 'Honor X9']);
    await put('#hb-numberField', '+971 00 000 055');
    ok('начал исправлять — поле больше не красное', field('#hb-numberField').getAttribute('aria-invalid') === 'true', false);
    ok('номер с буквами — «Проверьте номер»', await save('номер'), ['Проверьте номер', 'true']);
    await close(); await fresh(); await tap('Добавить аппарат'); await put('#hb-modelField', 'Honor X9');
    ok('знает сама — те же слова, сервер не спрошен', [...await save('+971000000555'), posts().length], ['Такой номер уже есть', 'true', 1]);
    await close(); await tap('Линии районов'); await tap(all(view(), 'button').find(b => /омер/.test(label(b))));
    await put('#hb-lineNum', '+971000000555'); await tap(all(layer(), '.hb-sheetFoot .hb-btn').at(-1));
    ok('и у линии района', [flash(), field('#hb-lineNum').getAttribute('aria-invalid')], ['Такой номер уже есть', 'true']);
  },

  async конфликт(){
    ui.show(); await calm(); await open('person', {id: 'Артём'});
    ok('другой старший успел раньше', await other('person.area', {id: 'Артём', area: 'B3'}), 200);
    await go('Сменить район', 'B5');
    ok('правка другого цела', person(await state(), 'Артём').area, 'B3');
    ok('сказано «Уже поменяли», и на странице уже новое', [flash().includes('Уже поменяли'), plain(view().querySelector('.hb-top p')).includes('B3')], [true, true]);
    await go('Сменить район', 'B5');
    ok('вторая попытка — по свежему', person(await state(), 'Артём').area, 'B5');
    // телефон и машину отдали раньше нас — сказано, кому
    await other('phone.add', {model: 'Honor X7', number: '+971000000555'}); await fresh();
    const review = {state: 'ok', areas: [], broken: false, note: '', pics: []}, give = () => all(layer(), '.hb-sheetFoot button').at(-1);
    const phone = async () => (await state()).phones.find(x => x.model === 'Honor X7'), id = (await phone()).id;
    for(const [to, who] of [['Денис', 'Денис'], ['B2', 'район B2']]){
      await open('phone', {id}); await tap('Выдать'); await tap('Виктор'); await tap('Без дефектов');
      ok('телефон другой старший отдал раньше: ' + who, await other('phone.give', {id, to, review}), 200);
      await tap(give());
      ok('сказано, у кого он теперь, и отдан он один раз', [flash(), (await phone()).holder], ['Уже поменяли: теперь ' + who, to]);
      await close(); await other('phone.take', {id, review}); await fresh();
    }
    await open('car', {id: 'car_7'}); await tap('Назначить водителя'); await tap('Лев');
    ok('и машину отдал', await other('car.driver', {id: 'car_7', to: 'Игнат', swap: false, exams: {}}), 200);
    await tap(give());
    ok('и у кого теперь машина', [flash(), car(await state(), 'car_7').driver], ['Уже поменяли: теперь Игнат', 'Игнат']);
  },

  // Форма открыта, а страница под ней обновилась: чужое не затирать, набранное не терять.
  async открыто(){
    const corolla = {id: 'car_4', model: 'Toyota Corolla', color: 'белый', plate: 'M 51410'}, four = async () => { const c = car(await state(), 'car_4'); return [c.plate, c.color]; };
    ui.show(); await calm(); await open('car', {id: 'car_4'}); await tap('Изменить'); await put('#hb-color', 'синий');
    ok('пока правим цвет, номер сменил другой', await other('car.edit', {...corolla, plate: 'M 51499'}), 200); await fresh();
    ok('форма и слова на месте', [val('#hb-plate'), val('#hb-color')], ['M 51410', 'синий']);
    await tap('Сохранить');
    ok('чужой номер цел', await four(), ['M 51499', 'белый']);
    ok('сказано «Уже поменяли», в форме — свежее', [flash(), val('#hb-plate')], ['Уже поменяли', 'M 51499']);
    await put('#hb-color', 'синий'); await tap('Сохранить');
    ok('вторая попытка — по свежему', await four(), ['M 51499', 'синий']);
    await tap('Изменить'); await put('#hb-color', 'чёрный');
    ok('поменяли не эту машину', await other('car.edit', {id: 'car_7', model: 'Renault Duster', color: 'бежевый', plate: 'T 84108'}), 200); await fresh();
    field('#hb-color').blur(); await wait(90); await calm();
    ok('клавиатуру убрали — набранное на месте', val('#hb-color'), 'чёрный');
    await tap('Сохранить');
    ok('и записано', await four(), ['M 51499', 'чёрный']);
    ok('правка закрыта', val('#hb-color'), undefined); await open('garage');
    ok('и чужая правка на экране', words(view()).includes('T / 84108'), true);
    // то же в окне
    ok('завели аппарат', await other('phone.add', {model: 'Honor X7', number: '+971000000555'}), 200); await fresh();
    const x = async () => (await state()).phones.find(x => x.model === 'Honor X7'), id = (await x()).id, save = () => tap(all(layer(), '.hb-sheetFoot .hb-btn').at(-1));
    await open('phone', {id}); await tap('Изменить'); await put('#hb-assetNote', 'проба');
    ok('пока окно открыто, номер сменил другой', await other('phone.edit', {id, model: 'Honor X7', number: '+971000000556', note: ''}), 200); await fresh();
    ok('окно и слова на месте', [!!layer(), val('#hb-assetNote')], [true, 'проба']);
    await save();
    ok('чужой номер цел, и об этом сказано', [(await x()).number.replace(/\D/g, ''), flash()], ['971000000556', 'Уже поменяли']);
    // запись после обновления — та же, а не «вторая с таким же именем»
    const r = (await state()).rents[0]; await close(); await open('rent', {id: r.id}); await tap('Изменить'); await put('#hb-r-co-note', 'залог 1 000');
    ok('другой правит другое', await other('person.area', {id: 'Артём', area: 'B5'}), 200); await fresh(); await save();
    ok('рентакар сам себе не двойник', [(await state()).rents.find(x => x.id === r.id).note, flash().includes('уже есть')], ['залог 1 000', false]);
    // запись дошла, ответ нет; пока жмут ещё раз, страница обновилась — это всё та же запись
    const n = (await state()).items.length; await close(); await open('items'); await go('Добавить', 'Ключи'); await put('#hb-nameField', 'Ключ от склада');
    net.mode = 'ответ потерян'; await save(); net.mode = '';
    ok('другой поменял своё', await other('person.area', {id: 'Артём', area: 'B3'}), 200); await fresh(); await save();
    const ids = posts('item.add').map(c => c[2].op_id);
    ok('повтор после обновления — с тем же номером, второй вещи нет', [ids.length, ids[0] === ids[1], (await state()).items.length], [2, true, n + 1]);
  },

  // Мир сцены: у «M 51410» цвет не записан.
  async без_цвета(){
    const four = async () => { const c = car(await state(), 'car_4'); return [c.plate, c.color]; };
    ui.show(); await calm(); await open('car', {id: 'car_4'}); await tap('Изменить');
    ok('цвета нет — поле пустое', [val('#hb-plate'), val('#hb-color')], ['M 51410', '']);
    await put('#hb-plate', 'M 51411'); await tap('Сохранить');
    ok('номер сменили, о цвете не спросили', [await four(), flash().includes('Проверьте поле')], [['M 51411', ''], false]);
    await tap('Изменить'); await put('#hb-color', 'белый'); await tap('Сохранить');
    ok('вписали', await four(), ['M 51411', 'белый']);
    const k = posts('car.edit').length; await tap('Изменить'); await put('#hb-color', ''); await tap('Сохранить');
    ok('записанный — пустым не отправить', [posts('car.edit').length, field('#hb-color').getAttribute('aria-invalid')], [k, 'true']);
  },

  async назад(){
    ui.show(); await calm(); await go('Машины', 'Все машины');
    scroll().scrollTop = 140; await tap(button('40218'));
    ok('карточка машины', at(), 'car');
    await tap('Назад');
    ok('«назад» — на шаг и на то же место списка', [at(), scroll().scrollTop], ['garage', 140]);
    await tap('Назад'); ok('ещё шаг', at(), 'cars'); await tap('Назад'); ok('ещё шаг', at(), 'home');
    ui.back(); await calm(); ok('с главной «назад» никуда не ведёт', [at(), star('back').length], ['home', 0]);
    await go('Команда', 'Добавить в команду'); ui.back(); await calm();
    ok('открыто окно — «назад» закрывает его, а не страницу', [!!layer(), at()], [false, 'people']);
    const edge = async (x0, x1) => { send(view(), 'touchstart', {touches: [{clientX: x0, clientY: 400}]}); send(view(), 'touchend', {changedTouches: [{clientX: x1, clientY: 410}]}); await calm(); };
    await edge(120, 300); ok('провели посередине — стоим', at(), 'people');
    await edge(6, 300); ok('провели от левого края — на шаг', at(), 'home');
    await open('deadlines', {}); await tap(button('Артём'));
    ok('из чужого раздела зашли глубже', at(), 'person');
    ui.back(); await calm(); ok('назад — на страницу, с которой открыли', [at(), star('back').length], ['deadlines', 0]);
    ui.back(); await calm(); ok('и ещё раз — в тот раздел, откуда пришли', star('back').map(x => x[1]), ['guest']);
    await open('finance', {period: 'today'}); ui.back(); await calm();
    ok('«По районам» — назад на «Обзор»', star('back').map(x => x[1]), ['guest', 'finance']);
  },

  async удалили(){
    ok('вещь есть', await other('item.add', {group: 'Ключи', name: 'Ключ от склада', note: ''}), 200);
    ui.show(); await calm(); await fresh();
    await tap(view().querySelector('.hb-search')); await put('#hb-query', 'прочее'); await go('Прочее', 'Ключ от склада');
    ok('карточка вещи', at(), 'item');
    await tap('Изменить'); await tap(button('Убрать из списка') || button('Удалить'));
    if(layer()) await tap(all(layer(), 'button').at(-1));
    const rows = () => all(view(), '.hb-row').filter(r => plain(r).includes('Ключ от склада')).length;
    ok('убрали — назад в список, вещи там нет', [at(), rows()], ['items', 0]);
    ok('и это можно вернуть', has('Вернуть'), true); await tap('Вернуть');
    ok('вернули — снова в списке', [(await state()).items.filter(i => !i.removed).length, rows()], [1, 1]);
  },

  async доступ(){
    ui.show(); await calm(); await open('person', {id: 'Игнат'});
    await tap('Выдать ссылку');
    const t = words(layer()), link = plain(layer().querySelector('.hb-invite-url')), code = (link.match(/start=drv_(\w+)/) || [])[1];
    ok('ссылка на бота водителя, один вход, до числа', [!!code, t.includes('Один вход'), t.includes('до 24 марта')], [true, true, true]);
    await tap('Скопировать'); await tap('Отправить в Telegram');
    ok('копируется и уходит ровно она', [star('copy').map(x => x[1]), star('share').map(x => x[1])], [[link], [link]]);
    ok('сказано, что скопировано', words(layer()).includes('Ссылка скопирована'), true);
    await tap('Готово');
    const s = await state(), everywhere = JSON.stringify(s) + JSON.stringify(mem) + root.outerHTML + JSON.stringify(net.calls);
    ok('закрыли — кода нет ни на странице, ни в памяти, ни в журнале, ни в адресах', everywhere.includes(code), false);
    ok('на карточке — до какого числа', words(view()).includes('Ссылка выдана до 24 марта'), true);
    // вошедшему — такая же одноразовая ссылка, а не адрес бота (владелец, 1 янв 2027)
    const fresh = async (from, press) => {
      const n = posts('access.issue').length; await press(); const asked = words(layer());
      const quiet = posts('access.issue').length === n; if(asked.includes('Выдать новую ссылку')) await tap('Выдать новую ссылку');
      return [asked, quiet, plain(layer() && layer().querySelector('.hb-invite-url')), from];
    };
    await open('person', {id: 'Артём'});
    let [asked, quiet, url] = await fresh('карточка', () => tap('Новая ссылка'));
    ok('вошедшему водителю — сперва вопрос: старый телефон потеряет доступ', [quiet, asked.includes('Старый телефон'), asked.includes('сразу потеряет доступ')], [true, true, true]);
    ok('и ссылка с кодом, как у нового', [/^https:\/\/t\.me\/\w+\?start=drv_\w{8}$/.test(url), person(await state(), 'Артём').link.state], [true, 'invited']);
    if(!url) return;
    await tap('Отправить в Telegram'); ok('уходит она же', star('share').at(-1)[1], url); await tap('Готово');
    await open('access');
    const rows = all(view(), '.hb-access-row').filter(r => (person(s, r.getAttribute('data-access')) || {link: {}}).link.state === 'open' && !['Артём', 'Захар'].includes(r.getAttribute('data-access')));
    const said = [...new Set(rows.map(r => plain(r.querySelector('.hb-invite-act'))))];
    ok('в списке у каждого вошедшего — «Новая ссылка», у старшего STAR своё место', [rows.length > 5, said.sort()], [true, ['', 'Новая ссылка']]);
    [asked, quiet, url] = await fresh('список', () => tap(rows.find(r => r.getAttribute('data-access') === 'Олеся').querySelector('.hb-invite-act')));
    ok('оператору — так же', [quiet, asked.includes('Прежний вход'), /^https:\/\/t\.me\/\w+\?start=op_\w{10}$/.test(url)], [true, true, true]); await tap('Готово');
    await go('Богдан'); ok('в его окне — та же кнопка, второй такой рядом нет', [words(layer()).includes('Выдать новую ссылку'), words(layer()).includes('Вход на новом телефоне')], [true, false]); await close();
    await open('person', {id: 'Захар'}); await tap('Открыть доступ');
    ok('закрытый сторожем — открыли', [person(await state(), 'Захар').blocked || '', flash().includes('вход открыт')], ['', true]);
    await open('person', {id: 'Виктор'}); await go('Доступ в приложение', 'Закрыть доступ');
    ok('закрыть доступ — сперва вопрос', [posts('access.close').length, words(layer()).includes('будет закрыт сразу')], [0, true]);
    await tap('Закрыть доступ');
    ok('закрыли', person(await state(), 'Виктор').link.state, 'none');
    await open('person', {id: 'Тимур'});
    ok('ученику приложение не нужно — доступа на карточке нет', words(view()).includes('Доступ в приложение'), false);
    await open('person', {id: 'Остап'});
    ok('уехавшему не выдать', [words(view()).includes('Доступ закрыт · уехал'), has('Выдать ссылку')], [true, false]);
  },

  async старший(){
    net.who = 'старший'; ui.show(); await calm(); await open('person', {id: 'Савва'});
    ok('старшего оператора впускает только владелец', [words(view()).includes('Только владелец'), has('Новая ссылка'), has('Закрыть доступ')], [true, false, false]);
    await open('person', {id: 'Игнат'}); await tap('Выдать ссылку');
    ok('водителю ссылку даёт любой старший', /start=drv_/.test(words(layer())), true);
  },

  async оплаты(){
    const s = await state(), id = n => s.rents.find(r => r.name === n).id;
    await open('carPayments', {filter: 0, bill: id('Рент 2')});
    ok('из чек-листа — сразу окном своего платежа', [at(), words(layer()).includes('Рент 2'), /12 000/.test(words(layer()))], ['carPayments', true, true]);
    ui.back(); await calm();
    ok('закрыли окно — назад в чек-лист, на шаг', star('back').map(x => x[1]), ['guest']);
    await open('carPayments', {filter: 0});
    const rows = all(view(), '.hb-rbill').map(r => [plain(r.querySelector('.hb-name')), /просрочено/.test(plain(r)) || /сегодня/.test(plain(r)), /hb-bad/.test(r.innerHTML)]);
    ok('по сроку: сперва просроченный; красное — просрочено и сегодня', rows, [['Рент 1', true, true], ['Рент 2', true, true], ['Рент 3', false, false], ['Рент 4', false, false]]);
    await tap('Рент 2'); ui.back(); await calm();
    ok('открыли окно сами — закрытие оставляет на странице', [at(), star('back').length], ['carPayments', 1]);
    ui.open('carPayments', {filter: 0, bill: id('Рент 3')});
    ok('другой платёж из чек-листа — окно стоит сразу, без ожидания', words(layer()).includes('Рент 3'), true); await close();
    await open('car', {id: 'car_1'});
    ok('у машины — рентакар и договор, а не свой платёж', [words(view()).includes('Аренда · Рент 1'), /9 000/.test(words(view()))], [true, false]);
  },

  async машины(){
    const было = await state();
    ui.show(); await calm(); await open('car', {id: 'car_2'});
    await tap('Забрать');
    const go1 = all(layer(), '.hb-sheetFoot button').at(-1);
    ok('пробег и осмотр не обязательны — кнопка горит сразу', go1.disabled, false);
    await tap(go1);
    ok('забрали без пробега', [car(await state(), 'car_2').driver, posts('car.take').at(-1)[2].args.exams], ['', {}]);
    await tap('Вернуть'); ok('вернули', core(await state()) === core(было), true);
    await open('car', {id: 'car_2'}); await tap('Забрать'); await put('#hb-exam-km', '12');
    await tap(all(layer(), '.hb-sheetFoot button').at(-1));
    ok('странный пробег — переспросили', [words(layer()).includes('верно?'), car(await state(), 'car_2').driver], [true, 'Богдан']);
    await tap('Исправить'); ok('«Исправить» — осмотр стоит, число на месте', val('#hb-exam-km'), '12'); await put('#hb-exam-km', '51 300'); await tap(all(layer(), '.hb-sheetFoot button').at(-1));
    const c = car(await state(), 'car_2');
    ok('исправили — записано', [c.driver, c.km], ['', 51300]);
    await open('car', {id: 'car_3'}); await go('Сменить водителя'); await tap(button('Артём'));
    ok('у человека уже есть машина — спрашиваем, что с ней', /Поменяться|без машины/.test(words(layer())), true);
    await open('car', {id: 'car_6'});
    ok('машину уехавшего не отдать, пока не вернули', [words(view()).includes('не вернули'), has('Сменить водителя') || has('Назначить водителя')], [true, false]);
  },

  async чьи(){
    ui.show(); await calm(); await open('cars');
    const s = (await state()).cars.filter(c => !c.removed), of = o => s.filter(c => c.own === o).length, none = s.filter(c => !c.own);
    const cells = () => all(view(), '.hb-fb-property button').map(b => words(b).split(' / '));
    ok('свои, в аренде и не указано — вместе весь парк', [cells(), of('own') + of('rent') + none.length, none.length > 0], [[['Свои', '' + of('own')], ['В аренде', '' + of('rent')], ['Не указано', '' + none.length]], s.length, true]);
    await tap('Не указано');
    ok('нажали — ровно они', [at(), all(view(), '.hb-gauto').length, all(view(), '.hb-gauto').every(x => words(x).includes('не указано'))], ['garage', none.length, true]);
    for(const c of none){ await open('car', {id: c.id}); await tap('Своя'); }
    ok('ответили про каждую — записано', (await state()).cars.filter(c => !c.removed && !c.own).length, 0);
    await open('cars'); ok('ячейки больше нет', cells().map(x => x[0]), ['Свои', 'В аренде']);
    await open('garage'); ok('и вкладки', all(view(), '.hb-gowners button').map(b => words(b).split(' / ')[0]), ['Все машины', 'Свои', 'В аренде']);
  },

  async сроки(){
    ui.show(); await calm(); await open('person', {id: 'Игнат'}); await tap('Документы');
    await tap(button('Записать'));
    ok('окно срока', !!layer(), true);
    const было = await state();
    await tap(all(layer(), '.hb-sheetFoot button').at(-1));
    const r = posts('due.set').at(-1)[2].args, стало = await state();
    ok('записан срок этого документа', [r.key.startsWith('person:Игнат:'), /^2027-\d\d-\d\d$/.test(r.date), core(стало) === core(было)], [true, true, false]);
    await tap('Вернуть'); ok('вернули', core(await state()) === core(было), true);
    await open('deadlines');
    ok('в «Сроках» — вышедший первым и красным', [plain(all(view(), '.hb-due')[0]).startsWith('Артём · виза'), /hb-bad/.test(all(view(), '.hb-due')[0].innerHTML)], [true, true]);
    ok('уехавшего в сроках нет', words(view()).includes('Остап'), false);
  },

  async уехавшие(){
    ui.show(); await calm();
    const where = [];
    for(const [r, p] of [['home', {}], ['shifts', {}], ['areas', {}], ['people', {}], ['access', {}], ['garage', {}], ['phones', {}], ['items', {}], ['deadlines', {}], ['visas', {}], ['history', {}], ['mileage', {}]]){
      await open(r, p); if(words(view()).includes('Остап')) where.push(r);
    }
    ok('уехавшего не видно ни в одном списке', where, []);
    await open('car', {id: 'car_6'}); ok('на его машине — «не вернули», без имени', [words(view()).includes('не вернули'), words(view()).includes('Остап')], [true, false]);
    await open('search', {q: ''}); await put('#hb-query', 'остап');
    ok('и поиском не находится', words(view()).includes('ничего не нашлось'), true);
    await put('#hb-query', 'артем'); ok('«е» вместо «ё» находит', words(view()).includes('Артём'), true);
    await put('#hb-query', '40117'); ok('и номер машины', words(view()).includes('K 40117'), true);
  },

  async люди(){
    ui.show(); await calm(); const было = await state();
    await go('Команда', 'Добавить в команду');
    ok('пять ролей, как в пакете', ['Водитель', 'Оператор', 'Старший оператор', 'Старший', 'Ученик'].filter(r => !all(layer(), 'button').some(b => plain(b).includes(r))), []);
    await tap('Водитель'); await put('#hb-new-person-name', 'Роман');
    await go('Выбрать', 'B3'); await tap(all(layer(), '.hb-sheetFoot .hb-btn').at(-1));
    const s = await state(), p = s.people.find(x => x.name === 'Роман');
    ok('водитель добавлен в свой район и сразу без входа', [!!p, p && p.area, p && p.link.state, s.people.length], [true, 'B3', 'none', было.people.length + 1]);
    ok('тут же можно выдать ссылку', has('Выдать ссылку'), true);
    await open('people'); await go('Добавить в команду', 'Водитель'); await put('#hb-new-person-name', 'Роман'); await go('Выбрать', 'B3'); await tap(all(layer(), '.hb-sheetFoot .hb-btn').at(-1));
    ok('второй с тем же именем — спрашиваем, ничего не записав', [words(layer()).includes('Такое имя уже есть'), posts('person.add').length], [true, 1]);
    await tap('Изменить имя');
    ok('форма стоит, как была', [val('#hb-new-person-name'), words(layer()).includes('B3')], ['Роман', true]);
  },

  // Главная (владелец, 1 янв 2027, пакет «Только главная Хаба»): четыре ряда без «Сроков», «Прочего» и «Истории».
  async главная(){
    const real = я.H.req, board = '.hb-board'; let mod = null, count;
    я.H.req = async (m, p, b) => { const r = await real(m, p, b); if(mod && m === 'GET' && p === '/api/owner/hub' && r.data.areas) mod(r.data); return r; };
    я.H.live = () => new Promise(r => { count = r; });
    const s = await state(), area = (d, id) => d.areas.find(a => a.id === id), name = id => area(s, id).name;
    const world = async f => { mod = f; await fresh(); };
    const keys = () => all(view(), '.hb-area-key'), cards = () => keys().map(words), said = () => keys().map(label), bars = () => all(view(), board + ' .hb-ov-note').map(words);
    const stat = () => view().querySelector('.hb-loc-stat'), head = () => words(view().querySelector('.hb-thead'));
    ui.show(); await calm();
    ok('«в сети» ещё не пришло — места не теряем, число не выдумываем', stat().classList.contains('hb-loc-wait'), true);
    count(3); await calm();
    ok('пришло — стоит на том же месте', [stat().classList.contains('hb-loc-wait'), words(stat())], [false, '3 / в сети']);
    ok('четыре ряда и ничего больше', view().querySelector(board).children.map(e => e.className.split(' ')[0]), ['hb-locator', 'hb-turns', 'hb-pair', 'hb-search']);
    ok('район: код, название с сервера и время; кого ждём — только числом', cards(),
      ['B1 / ' + name('B1') + ' / ' + area(s, 'B1').open, 'B2 / ' + name('B2') + ' / Ждём / 1', 'B3 / ' + name('B3') + ' / не открыт', 'B4 / ' + name('B4') + ' / Ждём / 1', 'B5 / ' + name('B5') + ' / не открыт']);
    ok('ни одного имени на главной', s.people.filter(p => words(view().querySelector(board)).includes(p.name)).map(p => p.name), []);
    ok('диктору — код, название и состояние целиком', said().slice(0, 4),
      ['B1 · ' + name('B1') + ' · открыт в ' + area(s, 'B1').open, 'B2 · ' + name('B2') + ' · не открыл Глеб', 'B3 · ' + name('B3') + ' · не открыт', 'B4 · ' + name('B4') + ' · не закрыл Игнат']);
    for(const [i, id, who] of [[1, 'B2', 'Глеб'], [3, 'B4', 'Игнат']]){
      await tap(keys()[i]);
      ok(id + ' — его смена, тот, кого ждём, первым', [at(), plain(keys().find(k => k.getAttribute('aria-pressed') === 'true')).slice(0, 2), plain(view().querySelector('.hb-pp-duty .hb-name'))], ['shifts', id, who]);
      ok('переключатель — так же, числом и без имени', words(keys()[i]), id + ' / Ждём / 1');
      ui.back(); await calm(); ok('назад — на главную', at(), 'home');
    }
    // три, один, никого: ждём считает сервер, страница его только показывает
    const trio = s.people.filter(p => p.role === 'Водитель' && !p.left).slice(0, 3).map(p => p.id);
    await world(d => { area(d, 'B2').late = trio; });
    ok('ждём троих', [cards()[1].split(' / ').slice(2), said()[1], head()], [['Ждём', '3'], 'B2 · ' + name('B2') + ' · не открыли 3', 'Смены / Открыто / 1 / из / 5']);
    await world(d => { for(const a of d.areas){ a.open = a.open || '12:00'; a.closed = ''; a.late = []; a.stay = []; } });
    ok('открыли все — время у каждого и общий счёт', [cards().every(c => /\d\d:\d\d$/.test(c)), head()], [true, 'Смены / Открыто / 5 / из / 5']);
    await world(d => { for(const a of d.areas){ a.open = a.open || '12:00'; a.closed = '02:10'; a.late = []; a.stay = []; } });
    ok('закрыли все — слово, а не время', [cards().map(c => c.split(' / ').at(-1)), head()], [Array(5).fill('закрыт'), 'Смены / Закрыто / 5 / из / 5']);
    await world(d => { for(const a of d.areas){ a.open = ''; a.closed = ''; a.late = []; a.stay = []; } });
    ok('утро — никто не открыл', [cards().map(c => c.split(' / ').at(-1)), head()], [Array(5).fill('не открыт'), 'Смены / Открыто / 0 / из / 5']);
    await world(d => { for(const a of d.areas) a.name = ''; });
    ok('названия нет — остаются код и состояние', [cards()[1], said()[1]], ['B2 / Ждём / 1', 'B2 · не открыл Глеб']);
    // нижние полосы «Команды» и «Машин»
    const shop = (d, n, plate) => { d.cars.forEach((c, i) => { c.repair = i < n ? {start: d.today, note: ''} : null; }); if(plate) d.cars[0].plate = plate; };
    const shut = (d, n) => d.people.forEach((p, i) => { p.blocked = d.people.filter(x => !x.left && !x.test).slice(0, n).includes(p) ? 'Сторож' : ''; });
    await world(d => { shut(d, 2); shop(d, 1, 'K 12345'); });
    ok('вход закрыт — сколько; в ремонте одна — её номер', [bars(), all(view(), board + ' [data-need]').length], [['Вход закрыт / 2', 'В ремонте / K 12345'], 2]);
    await world(d => { shut(d, 1); shop(d, 1, 'DXB 12345'); });
    ok('номер длинный — не режем, пишем число', bars(), ['Вход закрыт / 1', 'В ремонте / 1']);
    await world(d => { shut(d, 1); shop(d, 3); });
    ok('в ремонте несколько — число', bars()[1], 'В ремонте / 3');
    await world(d => { shut(d, 0); shop(d, 0); });
    const d = (await я.H.req('GET', '/api/owner/hub')).data;
    ok('спокойно — водители и свободные машины', [bars(), all(view(), board + ' [data-need]').length],
      [['Водители / ' + d.people.filter(p => p.role === 'Водитель' && !p.left && !p.test).length, 'Свободны / ' + d.cars.filter(c => !c.removed && !c.driver).length], 0]);
    await world(null);
    // верх карточек (владелец, 2 янв 2027, пакет «Только карточки „Команда“ и „Машины“»): слева число, справа рисунок
    const arts = () => all(view(), board + ' .hb-overview-link').map(c => c.querySelector('.hb-ov-art')), boxes = () => all(view(), board + ' .hb-ov-number');
    const paint = a => a ? [all(a, 'linearGradient').map(g => g.id), [...new Set(all(a, 'g,path').flatMap(e => [e.getAttribute('fill'), e.getAttribute('stroke')]).filter(v => /^url/.test(v || '')))].map(v => v.slice(5, -1))] : [[], []];
    ok('рисунок у каждой свой, силуэты и машина; диктор его не читает', arts().map(a => a && [all(a, 'circle').length, a.getAttribute('aria-hidden')]), [[6, 'true'], [2, 'true']]);
    ok('рисунок, число, подпись — в таком порядке', boxes().map(b => b.children.map(e => (e.getAttribute('class') || plain(e)).trim())), [['hb-ov-art', 'hb-num', 'на работе'], ['hb-ov-art', 'hb-num', 'в парке']]);
    const hues = arts().map(paint), ids = hues.flatMap(h => h[0]);
    ok('красится только своими цветами', hues.map(([own, used]) => [own.length, used.every(u => own.includes(u))]), [[3, true], [3, true]]);
    await tap(all(view(), board + ' .hb-overview-link')[0]); ui.back(); await calm(); ids.push(...arts().flatMap(a => paint(a)[0]));
    ok('ушли и вернулись — цвета новые: при переходе на экране два листа сразу', [at(), ids.length, new Set(ids).size], ['home', 12, 12]);
    const crowd = (d, n) => { const p = d.people.find(x => x.role === 'Водитель' && !x.left && !x.test), c = d.cars.find(x => !x.removed); for(const [l, one, live] of [[d.people, p, x => !x.left && !x.test], [d.cars, c, x => !x.removed]]) for(let i = l.filter(live).length; i < n; i++) l.push({...one, id: 'ещё' + i, name: 'Ещё' + i}); };
    const size = () => boxes().map(b => [plain(b.querySelector('.hb-num')).replace(/\s/g, ''), b.getAttribute('data-digits')]);
    for(const [n, mark] of [[99, null], [100, '3'], [999, '3'], [1000, '4']]){ await world(d => crowd(d, n)); ok('число ' + n + ' — своим кеглем', size(), Array(2).fill([String(n), mark])); }
    await world(null);
    for(const [i, to] of [[0, 'people'], [1, 'cars']]){
      await tap(all(view(), board + ' .hb-ov-note')[i]); const where = at(), notes = all(view(), '.hb-ov-note').map(plain), links = all(view(), '.hb-compact-link').map(e => plain(e).replace(/\d+$/, ''));
      ok('полоса — часть своей карточки: ' + to, where, to);
      if(to === 'cars') ok('на «Машинах» подписи на месте, «Рентакары» и «Договоры» тоже', [notes.length, notes.every(Boolean), links], [2, true, ['Рентакары', 'Договоры']]);
      if(to === 'cars') ok('«Пробег» и «Ремонт» — прежние, без рисунка', [all(view(), '.hb-overview-link').length, all(view(), '.hb-ov-art,[data-emblem]').length], [2, 0]);
      ui.back(); await calm();
    }
  },

  // «Сроки», «Прочее» и «История» ушли с главной — их открывает поиск.
  async разделы(){
    ui.show(); await calm(); await tap(view().querySelector('.hb-search'));
    const found = () => view().querySelector('#hb-found'), first = () => { const c = found().querySelector('.hb-card'); return c ? words(c) : ''; };
    ok('пусто — одно поле', [at(), words(found())], ['search', '']);
    for(const q of ['с', 'п', 'и']){ await put('#hb-query', q); ok('одной буквы мало: ' + q, words(found()).includes('Разделы'), false); }
    for(const [q, title, to] of [['ср', 'Сроки', 'deadlines'], ['ПРОЧ', 'Прочее', 'items'], ['история', 'История', 'history']]){
      await put('#hb-query', q); const before = words(found());
      ok('«' + q + '» — раздел первым', first(), 'Разделы / 1 / ' + title);
      await tap(all(found(), '.hb-row').find(r => plain(r) === title)); const where = at();
      ui.back(); await calm();
      ok('открылся, назад — к тому же запросу и ответу: ' + title, [where, at(), val('#hb-query'), words(found())], [to, 'search', q, before]);
    }
    await put('#hb-query', 'роки'); ok('серединой слова раздел не находится', words(found()).includes('Разделы'), false);
    await put('#hb-query', ''); ok('стёрли — снова одно поле', words(found()), '');
  },

  // Офис, водитель и оператор, которых вписали в «Зарплаты», а не завели здесь.
  async руками(){
    const add = async (name, role, district) => (await http('POST', '/api/owner/finance/book/pay/person', {name, role, district})).status;
    const got = [await add('Павел', 'other', ''), await add('Роман', 'driver', 'bbay'), await add('Рустам', 'driver', ''), await add('Инга', 'operator', '')];
    await other('access.unlock', {id: 'Захар'}); ui.show(); await calm(); await fresh();
    const here = (await state()).people.filter(p => !p.left), count = here.length, t = () => words(view());
    const groups = sel => all(view(), '.hb-pp-group').map(g => [plain(g.querySelector('h2')), +plain(g.querySelector('.hb-head .hb-num')), all(g, sel).length]);
    const sum = g => [g.reduce((n, x) => n + x[1], 0), g.every(x => x[1] === x[2])];
    ok('вписали — на главной они в счёте', [got, t().includes('Команда / ' + count + ' / на работе')], [[200, 200, 200, 200], true]);
    ok('водителей на главной — столько же, сколько в «Команде»', t().includes('Водители / ' + here.filter(x => x.role === 'Водитель').length), true);
    await open('people');
    const team = groups('.hb-pp-personRow');
    ok('в «Команде» — все, кто в счёте: по группам и по строкам', [t().includes('На работе · ' + count), ...sum(team)], [true, count, true]);
    ok('офис — своей группой', team.at(-1), ['Офис', 1, 1]);
    const line = n => words(all(view(), '.hb-pp-personRow').find(r => plain(r.querySelector('strong')) === n));
    ok('у водителя не из реестра — район, и ни смены, ни «без машины»', line('Роман').split(' / ').slice(-2), ['Роман', 'B2']);
    await open('access');
    const acc = groups('.hb-access-row'), rowOf = n => all(view(), '.hb-access-row').find(r => r.getAttribute('data-access') === n);
    ok('«Доступ»: та же команда и то же число', [t().includes('Команда · ' + count), ...sum(acc)], [true, count, true]);
    ok('офису выдавать нечего', [words(rowOf('Павел')).includes('Офис'), /ссылк|Только владелец/i.test(words(rowOf('Павел')))], [true, false]);
    await tap(rowOf('Павел').querySelector('button'));
    ok('строка ведёт на его карточку, а на ней только то, что есть', [at(), ['Доступ в приложение', 'Смена', 'Сменить район', 'Машина'].filter(x => t().includes(x))], ['person', []]);
    await tap('Работа'); ok('заказов у офиса нет', t().includes('Результат'), false);
    await open('person', {id: 'Роман'});
    ok('водитель, вписанный руками: ссылку выдать можно, района и машины ещё нет', [has('Выдать ссылку'), ['Смена', 'Сменить район', 'Машина'].filter(x => t().includes(x))], [true, []]);
    await open('shifts'); const shifts = t(); await open('areas'); const places = t();
    ok('в «Сменах» и «Кто на каком районе» его нет', [shifts.includes('Роман'), places.includes('Роман')], [false, false]);
    await open('car', {id: 'car_7'}); await tap('Назначить водителя');
    ok('и машину ему не предлагают', [words(layer()).includes('Артём'), words(layer()).includes('Роман')], [true, false]); await close();
    await open('person', {id: 'Рустам'}); await tap('Выдать ссылку');
    const act = () => all(layer(), '.hb-sheetFoot .hb-btn').at(-1);
    ok('района у него нет — сперва выбрать', [!!layer() && act().disabled, posts('access.issue').length], [true, 0]);
    if(!layer()) return;
    await tap('B5'); await tap(act());
    const p = person(await state(), 'Рустам');
    ok('выдали ссылку — он в реестре и на районе', [/start=drv_/.test(words(layer())), p.roster, p.area, p.link.state], [true, true, 'B5', 'invited']);
    await close();
    ok('и на карточке всё, как у всех', ['Смена', 'Сменить район', 'Закрепить машину'].filter(x => !t().includes(x)), []);
    await open('person', {id: 'Роман'}); await tap('Выдать ссылку'); await tap(act());
    ok('район из ведомости уже выбран', person(await state(), 'Роман').area, 'B2'); await close();
  },

  async тест(){
    const t = () => words(view()), line = n => all(view(), '.hb-row').find(r => plain(r.querySelector('.hb-name')) === n);
    const block = n => { const h = all(view(), '.hb-head h2').find(x => plain(x) === n); return h ? h.parentElement.parentElement : null; };
    ui.show(); await calm(); await open('areas');
    ok('тест-водителей нет — так и сказано', words(block('Тест-район')), 'Тест-район / никого нет');
    await http('POST', '/api/owner/drivers/add', {name: 'Проба', district: 'jvc', test: true});
    await open('home'); await fresh();
    ok('тест-водителя в счёте нет ни на главной, ни в «Команде»', [t().includes('Команда / 14 / на работе'), (await open('people'), t().includes('Проба'))], [true, false]);
    await open('shifts'); ok('и в «Сменах»', t().includes('Проба'), false);
    await open('areas');
    ok('он — в «Тест-районе» на «Кто на каком районе», с кнопкой на карточку', [words(block('Тест-район')), line('Проба').tagName], ['Тест-район / 1 / Пр / Проба / без машины', 'BUTTON']);
    await tap(line('Проба'));
    ok('на карточке — вход и машина, больше ничего', [at(), t().includes('Водитель · Тест-район'), ['Доступ в приложение', 'Машина'].filter(x => t().includes(x)),
      ['Смена', 'Сменить район', 'Рабочий телефон', 'Виза', 'Оклад', 'Сегодня', 'Документы'].filter(x => t().includes(x))], ['person', true, ['Доступ в приложение', 'Машина'], []]);
    await tap('Выдать ссылку');
    ok('ссылка — сразу, без вопроса о районе', [/start=drv_/.test(words(layer())), posts('access.issue').map(x => x[2].args)], [true, [{id: 'Проба'}]]);
    await tap('Готово'); await tap('Закрепить машину'); await tap('Renault Duster'); await tap('Выдать');
    ok('машину ему дают', car(await state(), 'car_7').driver, 'Проба');
    await open('car', {id: 'car_7'}); await tap('Проба');
    ok('с машины — на его карточку', [at(), t().includes('Тест-район')], ['person', true]);
    await open('access');
    const g = all(view(), '.hb-pp-group').at(-1);
    ok('в «Доступе» он отдельной группой, а команда — по-прежнему без него', [plain(g.querySelector('h2')), all(g, '.hb-access-row').map(r => r.getAttribute('data-access')), t().includes('Команда · 14')],
      ['Тест-район', ['Проба'], true]);
  },

  async трекер(){
    ui.show(); await calm(); await open('person', {id: 'Артём'}); await go('Доступ в приложение', 'Трекер');
    ok('трекер — сперва вопрос', [posts('access.tracker').length, words(layer()).includes('Выдать трекер?')], [0, true]);
    await tap('Выдать');
    const text = plain(layer().querySelector('.hb-invite-url'));
    ok('выдали — настройка на экране', [/track\.test/.test(text), person(await state(), 'Артём').tracker], [true, true]);
    await tap('Готово'); await go('Доступ в приложение', 'Трекер');
    ok('выданный открывается той же настройкой, нового не заводит', [plain(layer().querySelector('.hb-invite-url')) === text, posts('access.tracker').length], [true, 1]);
    ok('точек от него ещё не было', words(layer()).includes('Точек ещё не было'), true);
    await tap('Готово'); await http('GET', '/api/track?lat=25.1&lon=55.2&id=' + text.match(/устройства\): (\S+)/)[1]); await go('Трекер');
    ok('телефон прислал точку — видно когда', /Последняя точка (\d+ [а-я]+|сегодня) · \d\d:\d\d/.test(words(layer())), true);
    await tap('Отправить в Telegram');
    ok('отправить её можно ещё раз', star('share').map(x => plain({textContent: x[1]})), [text]);
    await tap('Забрать');
    ok('забрать — с вопросом', [words(layer()).includes('Забрать трекер?'), posts('access.tracker').length], [true, 1]);
    await tap('Забрать');
    ok('забрали', [person(await state(), 'Артём').tracker, flash().includes('трекер забрали')], [false, true]);
    net.who = 'старший'; ui.hide(); ui.show(); await calm(); await fresh(); await open('person', {id: 'Старший'});
    ok('старшему: вход — только владелец', [words(view()).includes('Только владелец'), has('Управлять доступом')], [true, false]);
    await go('Доступ в приложение');
    ok('а трекер выдаёт любой в STAR', [words(layer()).includes('Трекер'), words(layer()).includes('Управлять доступом')], [true, false]);
    await go('Трекер', 'Выдать');
    ok('выдали', [/track\.test/.test(words(layer())), person(await state(), 'Старший').tracker], [true, true]);
  },

  async палец(){
    ui.show(); await calm(); await open('phones'); await tap('Добавить аппарат');
    const f = field('#hb-modelField'); await tap(f);
    ok('поле в фокусе, плавающая «Готово» у него снята', [doc.activeElement === f, f.hasAttribute('data-kb-own')], [true, true]);
    send(f, 'pointerdown'); send(layer().querySelector('.hb-body'), 'click'); await calm();
    ok('палец опустился на поле, а «click» пришёл мимо — клавиатура стоит', doc.activeElement === f, true);
    const body = layer().querySelector('.hb-modalHead h2'); send(body, 'pointerdown'); send(body, 'click'); await calm();
    ok('нажал мимо поля — клавиатура ушла', doc.activeElement === f, false);
    await close(); LOG.length = 0;
    await open('person', {id: 'Глеб'}); await tap('Работа');
    ok('выбор — с откликом', feels(), ['pick']);
    await tap('Сегодня'); await tap('Сменить район'); ok('окно открылось — с откликом', feels().at(-1), 'open');
    await close(); await open('finance', {period: 'today'}); await wait(5); await calm();
    const sum = view().querySelector('.hb-fsum');
    send(sum, 'pointerdown'); await wait(560);
    ok('удержали сводку — меню', words(layer()).includes('Закрепить'), true);
    send(sum, 'pointerup'); send(layer().querySelector('.hb-shade'), 'click'); await calm();
    ok('отпустили палец — меню стоит', !!layer(), true);
    await tap('Закрепить'); ok('закрепили — запомнено', [mem['ambar-hub.pin'], Object.keys(mem)], ['1', ['ambar-hub.pin']]);
  },

  async отчёт(){
    const d = (await http('GET', '/api/owner/hub/districts?from=2027-03-17&to=2027-03-17')).data;
    await open('finance', {period: 'today'}); await wait(5); await calm();
    const t = words(view()).replace(/\s/g, ' ');
    const sp = n => String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
    ok('сводка — числа сервера', [t.includes('Чистыми / ' + sp(d.total.net)), t.includes('Валовая / ' + sp(d.total.gross))], [true, true]);
    ok('пять районов и «без района»', [all(view(), '.hb-fdistrict').length, !!d.lost], [d.districts.length + 1, true]);
    ok('строки районов складываются в итог', d.districts.reduce((a, x) => a + x.gross, 0) + d.lost.gross, d.total.gross);
    await tap('Неделя'); await wait(5); await calm();
    ok('период ушёл на «Обзор»', (star('period').at(-1) || []).slice(1), ['week', ['2027-03-11', '2027-03-17']]);
    const n = net.calls.filter(c => c[1].includes('/districts?')).at(-1)[1];
    ok('и спрошен у сервера им же', n, '/api/owner/hub/districts?from=2027-03-11&to=2027-03-17');
    const heads = () => all(view(), '#hb-forderslist .hb-card').map(c => [words(c).split(' / ')[0], +words(c).split(' / ')[1], all(c, '.hb-forderrow').length]);
    await open('finance', {period: 'custom', range: ['2027-03-16', '2027-03-16']}); await wait(5); await calm();
    await tap('Все заказы', all(view(), '.hb-fdistrict')[0]);
    await wait(5); await calm(); ok('заказы — за тот же прошлый день, счёт — сколько строк', [at(), words(view()).split(' / ')[1], heads()], ['orders', 'B1 · 16 марта 2027', [['Заказы', 1, 1]]]);
    await open('orders', {area: 'B1', period: 'custom', range: ['2027-03-14', '2027-03-17']}); await wait(5); await calm();
    ok('за несколько дней — по дням, новые сверху', heads(), [['17 марта', 3, 3], ['16 марта', 1, 1]]);
    await tap('Доставлены'); ok('отбор — и счёт по нему', heads(), [['17 марта', 2, 2], ['16 марта', 1, 1]]);
    await open('orders', {area: 'B1'}); await wait(5); await calm(); await tap(all(view(), '.hb-forderrow')[0]);
    ok('заказ открывается карточкой STAR', star('open').map(x => x[1]), ['order']);
  },

  async двойное(){
    ui.show(); await calm(); await open('items'); await go('Добавить', 'Ключи'); await put('#hb-nameField', 'Ключ от склада');
    const save = all(layer(), '.hb-sheetFoot .hb-btn').at(-1), body = layer();
    net.slow = 60; send(save, 'pointerdown'); send(save, 'click'); await wait(5);
    ok('пока пишется, видно, что нажали', [save.getAttribute('aria-busy'), !!root.querySelector('.hb-saving')], ['true', true]);
    const second = [await tap(save), await tap(save)];
    send(save, 'click'); ui.back(); await calm(); net.slow = 0;
    ok('нажали ещё дважды — ушло один раз', [second, posts('item.add').length, (await state()).items.length], [[false, false], 1, 1]);
  },

  async тихо(){
    ui.show(); await calm(); await open('phones'); await tap('Добавить аппарат'); await put('#hb-modelField', 'Pixel 8');
    ok('пока пишем, другой поменял', await other('person.area', {id: 'Артём', area: 'B3'}), 200);
    await fresh();
    ok('форма и слова на месте', [!!layer(), val('#hb-modelField')], [true, 'Pixel 8']);
    await close(); await open('person', {id: 'Артём'}); const where = () => plain(view().querySelector('.hb-top p'));
    ok('на странице — уже новое', where().includes('B3'), true);
    await tap('Сменить район'); ok('выбираем, а другой опять поменял', await other('person.area', {id: 'Артём', area: 'B5'}), 200); await fresh();
    ok('окно выбора стоит', [!!layer(), where().includes('B3')], [true, true]);
    ui.back(); await wait(260); await calm();
    ok('закрыли — страница сама показала новое', where().includes('B5'), true);
    await open('garage'); scroll().scrollTop = 90;
    ok('машину забрали с другого телефона', await other('car.take', {id: 'car_1', exams: {}}), 200); const was = words(view()); await fresh();
    ok('перечитал сам — новое на экране, место то же', [at(), words(view()) !== was, scroll().scrollTop], ['garage', true, 90]);
  },
};
};
