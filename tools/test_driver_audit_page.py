"""Страница водителя → «Товар» → «Ревизия»: экран как у старшего (владелец, 20 дек
2026: «приведи интерфейсы поведения программы к тому состоянию, которое сейчас у
старшего… экран такой же большой, со сканом, те же самые реакции, тот же самый
прицел… у неё точно так же должна быть опция «Отменить ревизию»… точно так же они
смогут просматривать свои подходы»). С 22 дек 2026 сканер — новый экран (пакет
владельца «Сканер V2»), один в обеих страницах; с того же дня лист и отчёт —
страницы нового вида (пакет владельца «Ревизия · STAR и приложение водителя»,
общий модуль vendor/ambar-rev.js).

Исполняем настоящий код driver/index.html и vendor/ambar-rev.js на стенде
tools/aud_lens_stand.js: весь раздел ревизии, страницы нового вида, блок
сканера, SCAN и driver/api.js; вместо сервера — ответы по команде, вместо
часов, камеры, звука и вибрации — свои. Кнопки листа и сканера нажимаются
настоящие.

  A. Кнопка на «Товаре»: пока сервер не ответил и когда ревизия выключена —
     неактивна; идёт — «Продолжить ревизию», завершена — «Итог ревизии». Запрос
     называет номер листа (v=2): без него сервер кнопку не включает.
  B. Лист: шапка и нижняя панель по состояниям; «Подходы» — три последних, все,
     раскрытый; «Не хватает» — страницей, коды только показаны; денег нет, даже
     если сервер их прислал; чужое название не разметка; не загрузилось —
     «Не удалось загрузить» с «Повторить», и он перечитывает лист.
  C. Сканер: новый экран во весь экран с окном прицела — уже до первого кода;
     сканы одного захода — с одной меткой, следующего — с другой; у каждого
     запроса ключ этой ревизии.
  D. Реакции — после ответа сервера: «Посчитана», «Уже посчитана», «Другой
     район» с B3, «Нет в реестре»; пятая подряд с чужого района — вопрос,
     «Убрать и выйти» снимает их.
  E. Скан не дошёл — «Не сохранилось»; навели снова — отправлен заново, а не
     «Уже посчитана».
  F. Ревизию завершили с другого телефона — сканер останавливается и говорит об
     этом, на листе то же слово.
  G. «Отменить ревизию» — в меню листа и спрашивает: «Оставить» — запроса нет;
     отменили — экран закрыт, сказано. Пустой заход не завершить; комментарий
     уходит старшему; пока сервер не ответил, второе нажатие ничего не шлёт.
  H. Назад — на шаг: отчёт → лист → «Товар». «Возобновить» и «Новая ревизия»
     спрашивают и сразу открывают сканер; на отказ сервера — его слово, сканера нет.

    python3 tools/test_driver_audit_page.py
"""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.environ.get("AMBAR_DRIVER_PAGE") or os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "driver", "index.html")
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


УЗЕЛ = r"""
const {makeStand} = require(process.argv[2]);
const ROOT = process.argv[3], page = process.argv[4];
let отвечает = () => ({});
const S = makeStand({root: ROOT, role: 'driver', page, T0: Date.UTC(2026, 11, 20, 14, 0), respond: (имя, т, м) => отвечает(имя, т, м)});
const O = {}, СБОЙ = [];
const пункт = async (имя, fn) => { try{ await fn(); }catch(e){ СБОЙ.push(имя + ': ' + String(e && e.stack || e).split('\n').slice(0, 3).join(' | ')); } };

// ── лист ──
const ДЕНЬ = '2026-12-20.d01', ЗАЛ = [
  {id: 'p1', no: 1, name: 'Absolut <b>1 ltr', unit: 1, expected: 3, coded: 3, actual: 2, diff: 1, noqr: 0, other: 0, zero: 0, loss: 777, missing: [{code: 'x', label: 'abs#1'}]},
  {id: 'p2', no: 2, name: 'Bombay', unit: 1, expected: 2, coded: 2, actual: 3, diff: 0, noqr: 0, other: 1, other_from: 'B3', zero: 0, missing: []}];
const подход = n => ({id: 's' + n, no: n, from: '2026-12-20T1' + n + ':00:00Z', to: '2026-12-20T1' + n + ':12:00Z', by_name: 'Водитель А', n: n, odd: 0,
  items: [{id: 'p1', name: 'Absolut <b>1 ltr', qty: n}, {id: 'p2', name: 'Bombay', qty: 1, home_code: 'B3'}]});
const лист = (state, o) => ({ok: true, district_code: 'B4', district_name: 'Четвёртый', day: ДЕНЬ, coded: 5, rows: state === 'idle' ? ЗАЛ.map(r => ({...r, actual: 0, other: 0})) : ЗАЛ,
  totals: {positions: 2, scan_qty: 5}, scan: {total: state === 'idle' ? 0 : 5, odd: 1}, sessions: state === 'idle' ? [] : [5, 4, 3, 2, 1].map(подход),
  audit: {state, date: '2026-12-20', started_at: '2026-12-20T10:00:00Z', started_by: 'Водитель А', finished_at: '2026-12-20T11:00:00Z', finished_by: 'Водитель А',
    closed_at: '2026-12-20T12:00:00Z', note: 'разбили <i>', alien: 1, alien_codes: [{code: 'ЧУЖОЙ', done: false}],
    short: [{id: 'p1', name: 'Absolut <b>1 ltr', qty: 1, unit: 1, loss: 777}],
    over: [{id: 'p2', name: 'Bombay', qty: 1, unit: 1, codes: [{verdict: 'other', home_code: 'B3', qty: 1, ses: 2}]}]}, ...(o || {})});
const низ = () => S.foot();
const html = () => S.one('#audMid').innerHTML;
const подходы = () => S.document.querySelectorAll('#rv-ambar .session').filter(x => S.shown(x) !== null).map(x => +S.txt(x.querySelector('strong')).replace('Подход ', ''));
const ушло = (с, f) => S.sent().slice(с || 0).filter(f || (() => true)).map(x => { const y = {...x}; delete y.без_срока; return y; });
const навести = async (c, ms) => { S.show(c); await S.run(ms || 500); const k = S.card(); S.away(); await S.run(1000); return k; };

(async () => {
  await пункт('A', async () => {
    S.eval('AUD_BRIEF = null'); O.молчит = S.eval('audBtn()');
    отвечает = () => ({state: 'idle', district_code: 'B4', district_name: 'Четвёртый', scans: 0, off: true});
    S.eval('audBriefLoad(true)'); await S.run(50);
    O.выключена = S.eval('audBtn()'); O.запрос = ушло().pop();
    for(const st of ['none', 'idle', 'running', 'pending', 'closed']){
      S.G.__b = {state: st, district_code: 'B4', district_name: 'Четвёртый', off: false}; S.eval('AUD_BRIEF = __b'); O['кнопка_' + st] = S.eval('audBtn()'); }
  });

  await пункт('B', async () => {
    for(const st of ['idle', 'running', 'pending', 'closed']){
      отвечает = () => лист(st); await S.openSheet();
      O['лист_' + st] = {шапка: S.head(), низ: низ(), текст: S.sheetText(), html: html(), кнопки: S.gos()}; }
    отвечает = () => лист('running'); await S.openSheet();
    O.вкладка = [S.go('tab.1')]; await S.run(300); O.вкладка.push(S.sheetText().includes('Всего 5 сканов'));
    O.подходы = [подходы()]; S.go('more'); await S.run(100); O.подходы.push(подходы()); S.go('more'); await S.run(100); O.подходы.push(подходы());
    const четвёртый = () => S.shown(S.document.querySelectorAll('#rv-ambar .session')[1]);
    O.свёрнут_сначала = четвёртый(); S.go('fold.s4'); await S.run(100); O.раскрыт = четвёртый(); S.go('fold.s4'); await S.run(100); O.свёрнут = четвёртый();
    // «Не хватает»: страница позиции; у водителя коды только показаны
    S.go('tab.0'); await S.run(300); const n = S.sent().length;
    O.не_хватает = [S.go('find.0')]; await S.run(300);
    O.не_хватает.push(S.page(), S.view(), S.head(), S.body(), S.gos(), S.sent().length - n);
    O.кандидаты = S.document.querySelectorAll('#rv-ambar .rv-body .scroll .entry').map(x => x.tagName);
    S.go('back'); await S.run(300); O.не_хватает_назад = [S.page(), S.view(), низ()];
    // не загрузилось → «Повторить»
    отвечает = () => { throw new Error('сеть'); }; await S.openSheet(); O.сбой = [S.page(), S.body(), S.gos()];
    отвечает = () => лист('running'); O.повторить = [S.go('retry')]; await S.run(300); O.повторить.push(S.head(), низ());
    // позиция с недостачей не первой строкой: страница — её, а не первой
    отвечает = () => лист('running', {rows: [{...ЗАЛ[1], no: 1}, {...ЗАЛ[0], no: 2}]}); await S.openSheet();
    O.не_хватает_вторая = [S.gos().filter(x => /^find\./.test(x)), S.go('find.1')]; await S.run(300);
    O.не_хватает_вторая.push(S.page(), (S.body() || '').includes('Absolut <b>1 ltr Не хватает · 1 бутылка'));
    // у водителя нет своего района: не сбой, а так и сказано
    отвечает = () => ({status: 409, body: {error: 'no_district'}}); await S.openSheet(); await S.run(300);
    O.нет_района = [S.page(), S.body(), S.gos(), низ()];
  });

  // ── сканер: ответы по коду ──
  const КНИГА = {a: {verdict: 'ok', product_id: 'p1', name: 'Absolut 1 ltr', home: 'd4', home_code: 'B4', home_name: 'Четвёртый'},
    b: {verdict: 'ok', product_id: 'p1', name: 'Absolut 1 ltr'}, z: {verdict: 'alien'},
    o: {verdict: 'other', product_id: 'p2', name: 'Bombay', home: 'd3', home_code: 'B3', home_name: 'Третий'}};
  let подряд = 0, нет_сети = false, закрыта = false; const был = new Map(), счёт = {};
  const сервер = (имя, т, м) => {
    if(имя === '/scan' && м === 'GET') return {counts: {...счёт}, total: был.size, odd: []};
    if(имя === '/scan'){
      if(нет_сети) throw new Error('сеть'); if(закрыта) return {ok: false, error: 'finished'};
      const v = КНИГА[т.code[0]]; const ново = !был.has(т.code) || был.get(т.code) === т.rid;
      if(!был.has(т.code)){ был.set(т.code, т.rid); подряд = v.verdict === 'other' ? подряд + 1 : 0; if(v.product_id) счёт[v.product_id] = (счёт[v.product_id] || 0) + 1; }
      return {ok: true, new: ново, code: т.code, count: v.product_id ? счёт[v.product_id] : 0, unit: 1, foreign_run: v.verdict === 'other' ? подряд : 0, foreign_stop: 5, label: 'abs#1', ...v}; }
    if(имя === '/foreign-drop'){ const codes = [...был.keys()].filter(c => c[0] === 'o').slice(-5); codes.forEach(c => { был.delete(c); счёт.p2--; }); подряд = 0;
      return {ok: true, removed: codes.length, codes, total: был.size, positions: 2}; }
    if(имя === '/brief') return {state: 'running', district_code: 'B4', district_name: 'Четвёртый', off: false};
    return лист('running'); };

  await пункт('C', async () => {
    отвечает = сервер; await S.openSheet(); const с = S.sent().length;
    O.кнопка_скана = S.tapSheet('Продолжить'); await S.run(100);
    const слой = S.one('#audCam');
    O.слой = [слой.className, !!S.one('#audCam #am-revision .rs-view.aim video#audVid'), !!S.one('#audCam .rs-view.aim [data-revision-aim]'),
      S.live(), S.one('#audScr').classList.contains('scan-live'), слой.parentElement.id];
    O.до_первого = [S.card(), S.total(), S.film(), ушло(с).map(x => x.m + ' ' + x.name), S.txt('.rs-bid'), S.txt('.rs-name strong')];
    S.cues();
    // ответ сервера едет полторы секунды: до него — ни слова «Посчитана», ни цвета, ни сигнала, ни счёта
    S.net.only = c => c.m === 'POST'; S.net.lag = 1500; S.show('a1'); await S.run(1000);
    O.до_ответа = [S.card(), S.film(), S.total(), S.cues()];
    await S.run(800); S.net.lag = 0; S.net.only = null;
    O.своя = S.card(); O.своя_сигнал = S.cues(); O.своя_счёт = S.total(); S.away(); await S.run(1000);
    S.show('a1'); await S.run(400); O.повтор = S.card(); O.повтор_сигнал = S.cues(); S.away(); await S.run(1000);
    O.нет_в_реестре = await навести('z1'); O.с_другого = await навести('o1'); S.cues();
    O.лента = S.film();
    S.press('Вернуться к результату'); await S.run(900); O.вышли = [S.view(), S.lens()];
    S.tapSheet('Продолжить'); await S.run(100); await навести('b1');
    const сканы = ушло(с, x => x.name === '/scan' && x.m === 'POST');
    O.метки = [сканы.map(x => x.code), сканы.slice(0, 3).every(x => x.ses && x.ses === сканы[0].ses), сканы[3].ses !== сканы[0].ses,
      [...new Set(ушло(с, x => x.day).map(x => x.day))]];
  });

  await пункт('D', async () => {
    for(const c of ['o2', 'o3', 'o4', 'o5']) await навести(c, 900);
    O.до_пятой = S.panel(); await навести('o6', 900); O.не_та_полка = S.panel();
    const n = S.sent().length; S.show('a9'); await S.run(900); S.away(); await S.run(300); O.ждёт = S.sent().length - n;
    S.cues(); S.said.length = 0; O.убрать = S.press('Убрать и выйти'); await S.run(900);
    O.убрали = [ушло(n, x => x.name === '/foreign-drop'), S.view(), S.live(), S.said2(), S.note(), S.said.filter(x => x !== 'renderSupply'), S.cues()];
  });

  await пункт('E', async () => {
    S.tapSheet('Продолжить'); await S.run(100); S.cues();
    нет_сети = true; S.show('b7'); await S.run(9000); O.не_дошёл = [S.card(), S.film()[0], S.cues()]; S.away(); await S.run(1200);
    нет_сети = false; const до = S.sent().length; S.show('b7'); await S.run(400);
    O.заново = [S.card(), S.film()[0], ушло(до).map(x => x.code), S.cues()]; S.away(); await S.run(1000);
  });

  await пункт('F', async () => {
    const мой = S.scans().at(-1).ses;                                    // в листе уже есть подход этого захода
    отвечает = (имя, т, м) => имя === '' ? лист('pending', {sessions: [{...подход(6), id: мой}]}) : сервер(имя, т, м);
    S.said.length = 0; S.cues(); закрыта = true; const n = S.scans().length;
    S.show('b8'); await S.run(900); O.закрыта = [S.card(), S.live(), S.scans().length - n, S.cues()]; S.away();
    S.press('Вернуться к результату'); await S.run(900);
    O.закрыта_лист = [S.view(), S.lens(), S.said2(), S.note(), S.said.filter(x => x !== 'renderSupply'), низ(), S.head()]; закрыта = false;
  });

  await пункт('G', async () => {
    отвечает = () => лист('running'); await S.openSheet(); let n = S.sent().length;
    S.go('cancel'); await S.run(50); O.меню = S.ask(); S.go('removeAudit'); await S.run(50); O.отмена = S.ask();
    S.answer(false); await S.run(100); O.передумал = [S.sent().length - n, S.view(), S.ask(), низ()];
    отвечает = имя => имя === '/cancel' ? лист('idle') : имя === '/brief' ? {state: 'idle'} : лист('running');
    S.said.length = 0; S.go('cancel'); await S.run(50); S.go('removeAudit'); await S.run(50); S.answer(true); await S.run(100);
    O.отменил = [ушло(n, x => x.m === 'POST'), S.view(), S.one('#audScr').classList.contains('show'), S.page(), S.said.filter(x => x !== 'renderSupply')];
    отвечает = () => лист('running', {rows: ЗАЛ.map(r => ({...r, actual: 0, other: 0})), sessions: [], scan: {total: 0, odd: 0}}); await S.openSheet(); n = S.sent().length;
    O.пустой = [низ(), S.go('finish')];
    S.said.length = 0; S.eval("AUDRV.command('finish')"); await S.run(50); O.пустой.push(S.sent().length - n, S.ask(), S.said2());
    // завершить: вопрос с числами и полем; пока ответа нет — второе нажатие ничего не шлёт
    let сост = 'running';                                               // после «Завершить» сервер и лист отдаёт завершённым
    отвечает = имя => { if(имя === '/finish') сост = 'pending'; return имя === '/brief' ? {state: сост} : лист(сост); }; await S.openSheet(); n = S.sent().length;
    S.go('finish'); await S.run(50); O.завершить = S.ask(); O.поле = (t => t ? [t.getAttribute('maxlength'), t.getAttribute('placeholder')] : null)(S.one('#rv-ambar .popup textarea'));
    S.net.only = c => c.name === '/finish'; S.net.lag = 800; S.answer(true, ' две разбились '); await S.run(100);
    O.ждёт_ответа = [S.one('#rv-ambar').classList.contains('rv-wait'), S.go('finish'), S.go('scan')]; await S.run(100); O.ждёт_ответа.push(ушло(n, x => x.m === 'POST').length, S.ask(), S.lens());
    await S.run(900); S.net.lag = 0; S.net.only = null;
    O.завершил = [ушло(n, x => x.m === 'POST'), S.view(), S.page(), S.head(), низ(), S.one('#rv-ambar').classList.contains('rv-wait')]; O.отчёт = S.sheetText(); O.отчёт_html = html();
    S.go('tab.1'); await S.run(300); O.отчёт_подходы = [подходы(), S.sheetText().includes('Всего 5 сканов')];
  });

  await пункт('H', async () => {
    S.go('back'); await S.run(300); O.назад = [S.view(), S.page(), низ()]; S.go('back'); await S.run(300); O.назад.push(S.view(), S.one('#audScr').classList.contains('show'), S.page());
    // «Возобновить»: вопрос; «Назад» — ничего; сервер отказал — его слово, сканера нет
    отвечает = (имя, т, м) => имя === '/reopen' ? {...лист('pending'), ok: false, error: 'not_last'} : имя === '/brief' ? {state: 'pending'} : лист('pending');
    await S.openSheet(); let n = S.sent().length;
    S.tapSheet('Возобновить'); await S.run(50); O.возобновить_вопрос = S.ask(); S.answer(false); await S.run(100); O.возобновить_нет = [S.sent().length - n, S.view(), S.ask()];
    S.tapSheet('Возобновить'); await S.run(50); S.answer(true); await S.run(200);
    O.отказ = [ушло(n, x => x.m === 'POST'), S.view(), S.lens(), S.said2(), низ()];
    отвечает = (имя, т, м) => имя === '/reopen' ? лист('running') : имя === '/scan' ? сервер(имя, т, м) : имя === '/brief' ? {state: 'running'} : лист('pending');
    n = S.sent().length; S.tapSheet('Возобновить'); await S.run(50); S.answer(true); await S.run(200);
    O.возобновил = [ушло(n, x => x.m === 'POST'), S.view(), S.lens()];
    S.press('Вернуться к результату'); await S.run(900);
    отвечает = (имя, т, м) => имя === '/restart' ? лист('running', {day: '2026-12-20.d02'}) : имя === '/scan' ? сервер(имя, т, м) : имя === '/brief' ? {state: 'running'} : лист('pending');
    await S.openSheet(); n = S.sent().length;
    S.tapSheet('Новая ревизия'); await S.run(50); O.новая_вопрос = S.ask(); S.answer(true); await S.run(200);
    O.новая = [ушло(n, x => x.m === 'POST'), S.view(), S.lens(), S.card()];
    S.show('a5'); await S.run(400); O.новая.push(ушло(n, x => x.name === '/scan').map(x => x.m + ' ' + x.day));
    S.away(); S.press('Вернуться к результату'); await S.run(1500);
    // пока смотрели окно, ревизию завершил другой водитель района: сервер отказал — его слово, на экране лист с её итогом, а не отчёт
    отвечает = имя => имя === '/finish' ? {...лист('pending'), ok: false, error: 'already_finished'} : имя === '/brief' ? {state: 'pending'} : лист('running');
    await S.openSheet(); n = S.sent().length;
    S.go('finish'); await S.run(50); S.answer(true); await S.run(300);
    O.уже_завершили = [ушло(n, x => x.m === 'POST').map(x => x.name), S.page(), S.view(), S.said2(), низ()];
  });
  O.предупреждения = S.warnings.slice();
  console.log(JSON.stringify({O, СБОЙ}));
})().catch(e => { console.error(e); process.exit(1); });
"""

with tempfile.TemporaryDirectory() as d:
    js = os.path.join(d, "p.js")
    open(js, "w", encoding="utf-8").write(УЗЕЛ)
    r = subprocess.run(["node", js, os.path.join(ROOT, "tools", "aud_lens_stand.js"), ROOT, PAGE], capture_output=True, text=True, timeout=120)
if r.returncode or not r.stdout.strip():
    print(r.stderr[-2500:])
    print("НЕ ПРОШЛИ: node")
    sys.exit(1)
R = json.loads(r.stdout.strip().splitlines()[-1])
O = R["O"]
g = O.get


def кнопка(h):
    """Первая кнопка «Товара»: подпись, активна ли, вид «идёт»."""
    if not h:
        return None
    b = re.search(r'<button class="([^"]*)"([^>]*)>.*?<span>([^<]*)</span>', h, re.S)
    return b.group(3), "audOpen()" in b.group(2) and " disabled" not in b.group(2), " run" in b.group(1)


КЛЮЧ = "2026-12-20.d01"
НЕТ = ["neutral", "Наведите на код", "B4 Четвёртый", "Сканер ревизии", ""]
eq("сценарий дошёл до конца, ни один пункт не оборвался; предупреждений нет", [R["СБОЙ"], g("предупреждения")], [[], []])

print("A. Кнопка на «Товаре»")
eq("сервер ещё не ответил — неактивна", кнопка(g("молчит")), ("Ревизия", False, False))
eq("запрос называет номер листа", g("запрос"), {"m": "GET", "name": "/brief", "v": "2"})
eq("выключена — на месте, но неактивна", кнопка(g("выключена")), ("Ревизия B4\u00a0Четвёртый", False, False))
eq("включена, не начата / идёт / завершена / проверена / нет района",
   [кнопка(g("кнопка_" + s)) for s in ("idle", "running", "pending", "closed", "none")],
   [("Ревизия B4\u00a0Четвёртый", True, False), ("Продолжить ревизию", True, True), ("Итог ревизии", True, False),
    ("Итог ревизии", True, False), None])

print("B. Лист")
л = {s: g("лист_" + s) or {"шапка": None, "низ": [], "текст": "", "html": "", "кнопки": []} for s in ("idle", "running", "pending", "closed")}
eq("шапка: район и состояние", [л[s]["шапка"] for s in л],
   [["B4 · Четвёртый", "Не начата"], ["B4 · Четвёртый", "Идёт с 14:00 · Водитель А"], ["B4 · Четвёртый", "Завершена · 15:00"],
    ["B4 · Четвёртый", "Проверена · 16:00"]])
eq("не начата — «Начать ревизию», больше нажимать нечего", [л["idle"]["низ"], л["idle"]["кнопки"]], [["Начать ревизию"], ["back", "seek", "start"]])
eq("идёт — «Завершить» и «Продолжить», в шапке меню листа", [л["running"]["низ"], [x for x in л["running"]["кнопки"] if x in ("cancel", "finish", "scan", "report", "reopen", "new")]],
   [["Завершить", "Продолжить"], ["cancel", "finish", "scan"]])
for s in ("pending", "closed"):
    eq(f"{s} — «Открыть отчёт», «Возобновить» и «Новая ревизия»; меню с отменой нет",
       [л[s]["низ"], [x for x in л[s]["кнопки"] if x in ("cancel", "finish", "scan", "report", "reopen", "new")]],
       [["Возобновить", "Новая ревизия"], ["report", "reopen", "new"]])
eq("район водителю не сменить, «Без QR» — число, а не кнопка", [[x for x in л[s]["кнопки"] if x in ("picker", "filter.bare")] for s in л], [[], [], [], []])
eq("«Подходы» — вкладка листа, над списком счёт сканов", g("вкладка"), [True, True])
eq("подходы: три последних → все → три", g("подходы"), [[5, 4, 3], [5, 4, 3, 2, 1], [5, 4, 3]])
eq("подход свёрнут — одна строка; раскрыт — что в нём сняли, чужая с районом; нажали ещё раз — свёрнут",
   [g("свёрнут_сначала"), g("раскрыт"), g("свёрнут")],
   ["Подход 4 18:00 – 18:12 · 12 мин · Водитель А 4 скана",
    "Подход 4 18:00 – 18:12 · 12 мин · Водитель А 4 скана Absolut <b>1 ltr 4 Bombay Числилась за B3 1",
    "Подход 4 18:00 – 18:12 · 12 мин · Водитель А 4 скана"])
eq("чего камера не видела и чья чужая — в строках", ["Не хватает · 1" in л["running"]["текст"],
   "Числилась за B3 · 1" in л["running"]["текст"]], [True, True])
eq("«Не хватает» — страницей: позиция, сколько и какие коды; запроса нет; отсюда же — сканировать", g("не_хватает"),
   [True, "find", "find", ["Не хватает", "B4 · Четвёртый"],
    "Не хватает B4 · Четвёртый Absolut <b>1 ltr Не хватает · 1 бутылка Не нашли именно эти 1 QR abs#1 Продолжить сканирование",
    ["back", "scan"], 0])
eq("коды водителю только показаны — не кнопки; назад — лист", [g("кандидаты"), g("не_хватает_назад")],
   [["SPAN"], ["sheet", "sheet", ["Завершить", "Продолжить"]]])
eq("денег нет, хотя сервер их прислал", [k for k, x in [*л.items(), ("отчёт", {"html": g("отчёт_html") or ""})] if "AED" in x["html"] or "777" in x["html"]], [])
eq("листы и отчёт показаны", [len(x["html"]) > 500 for x in [*л.values(), {"html": g("отчёт_html") or ""}]], [True] * 5)
eq("название и комментарий — не разметка", [k for k, x in (("лист", л["running"]["html"]), ("отчёт", g("отчёт_html") or "")) if "<b>1 ltr" in x or "разбили <i>" in x], [])
eq("не загрузилось — «Не удалось загрузить» с «Повторить»", g("сбой"),
   ["sheet", "Ревизия B4 · Четвёртый Не удалось загрузить Проверьте подключение к сети. Повторить", ["back", "retry"]])
eq("«Повторить» перечитал лист", g("повторить"), [True, ["B4 · Четвёртый", "Идёт с 14:00 · Водитель А"], ["Завершить", "Продолжить"]])
eq("позиция с недостачей не первой строкой — страница её, а не первой строки", g("не_хватает_вторая"), [["find.1"], True, "find", True])
eq("у водителя нет своего района — не сбой, а так и сказано; действий нет", g("нет_района"),
   ["none", "Ревизия Нет своего района Ревизию проводят водители района.", ["back"], []])

print("C. Сканер")
eq("«Продолжить» открывает новый экран: слой во весь экран раздела, видео в окне прицела, камера идёт", [g("кнопка_скана"), g("слой")],
   [True, ["aud-cam rs-live on", True, True, 1, True, "audScr"]])
eq("до первого кода: подсказка, счёт района загружен, лента пуста, ушёл один запрос счёта, в шапке район", g("до_первого"),
   [НЕТ, "0 / 5", [], ["GET /scan"], "B4", "Четвёртый"])
eq("один заход — одна метка, следующий — другая; у каждого запроса ключ этой ревизии", g("метки"),
   [["a1", "z1", "o1", "b1"], True, True, [КЛЮЧ]])

print("D. Реакции")
eq("пока сервер не ответил — «Проверяю…» без цвета, плашка без крестика, счёт прежний, сигнала нет", g("до_ответа"),
   [["neutral", "Проверяю…", "Жду ответа", "QR · a1", "В очереди"], [["neutral", "QR · a1", "Проверяю…", False]], "0 / 5", []])
eq("ответил — посчитана: название, район, счёт позиции и района; сигнал один", [g("своя"), g("своя_сигнал"), g("своя_счёт")],
   [["ok", "Посчитана", "B4 Четвёртый", "Absolut 1 ltr", "1 / 3"], ["hap:success", "tone:740"], "1 / 5"])
eq("та же ещё раз", [g("повтор"), g("повтор_сигнал")],
   [["duplicate", "Уже посчитана", "Счёт не изменён", "Absolut 1 ltr", "1 / 3"], ["hap:light", "tone:523", "tone:523", "hap:light"]])
eq("не из реестра", g("нет_в_реестре"), ["unknown", "Нет в реестре", "Счёт не изменён", "QR · z1", ""])
eq("с другого района: откуда и где найдена", g("с_другого"),
   ["other", "Другой район", "Числилась B3 Третий → Найдена B4 Четвёртый", "Bombay", "1 / 2"])
eq("лента: новая слева, у каждой своё слово", g("лента"),
   [["other", "Bombay", "B3 → B4", True], ["unknown", "QR · z1", "Нет в реестре", True], ["ok", "Absolut 1 ltr", "Посчитана", True]])
eq("«Вернуться к результату» — лист, сканера нет", g("вышли"), ["sheet", False])
eq("пятая подряд чужая — вопрос, до неё — нет; пока он открыт, сканы не берём", [g("до_пятой"), g("ждёт")], [None, 0])
eq("вопрос называет свою полку и чужую", g("не_та_полка"),
   {"title": "Проверьте полку", "lines": ["Сканирование на паузе", "Ревизия B4 Четвёртый", "5 подряд B3 Третий"],
    "buttons": ["Убрать и выйти", "Продолжить"]})
eq("«Убрать и выйти»: сняли одним запросом с ключом и районом серии, сканер закрыт, сказано над нижней панелью листа — строки сканера в листе и всплывающего приложения нет",
   [g("убрать"), g("убрали")],
   [True, [[{"m": "POST", "name": "/foreign-drop", "day": КЛЮЧ, "started_at": "2026-12-20T10:00:00Z", "home": "d3"}], "sheet", 0,
           "Убрано сканов · 5", None, [], ["hap:light", "tone:880"]]])

print("E. Скан не дошёл")
eq("не сохранилась: «Повторить» на карточке, в ленте без крестика, свой сигнал", g("не_дошёл"),
   [["offline", "Не сохранилось", "Счёт не изменён", "QR · b7", "Повторить"], ["offline", "QR · b7", "Не сохранилось", False],
    ["hap:heavy", "tone:330", "tone:330", "hap:soft"]])
eq("навели снова — ушла на сервер и посчитана, а не «Уже посчитана»", g("заново"),
   [["ok", "Посчитана", "Позиция целиком", "Absolut 1 ltr", "3 / 3"], ["ok", "Absolut 1 ltr", "Посчитана", True], ["b7"],
    ["hap:success", "tone:740", "tone:1109"]])

print("F. Завершили с другого телефона")
eq("сканер остановлен: сказано почему, камера выключена, запрос один, сигнал закрытия", g("закрыта"),
   [["unknown", "Ревизию уже завершили", "Сканирование остановлено", "B4 Четвёртый", ""], 0, 1,
    ["hap:heavy", "tone:523", "tone:262", "hap:heavy"]])
eq("на листе — то же слово над нижней панелью, итогом подхода не перекрыто; лист уже завершённой ревизии", g("закрыта_лист"),
   ["sheet", False, "Ревизию уже завершили", None, [], ["Возобновить", "Новая ревизия"], ["B4 · Четвёртый", "Завершена · 15:00"]])

print("G. Отменить, завершить")
eq("меню листа: «Отменить ревизию» с районом и днём", g("меню"), "Ревизия Отменить ревизию B4 · Четвёртый · 20 декабря")
eq("вопрос про отмену: сколько сканов, куда уйдёт итог", g("отмена"),
   "Отменить ревизию? 5 сканов · 20 декабря Итог уйдёт старшему. Склад не изменится. Оставить Отменить ревизию")
eq("«Оставить» — ничего не ушло, лист на месте", g("передумал"), [0, "sheet", None, ["Завершить", "Продолжить"]])
eq("отменил: запрос с ключом ревизии, экран ревизии закрыт, сказано", g("отменил"),
   [[{"m": "POST", "name": "/cancel", "day": КЛЮЧ}], "", False, None, ["Ревизия отменена · отчёт старшему"]])
eq("пустой заход не завершить: кнопка неактивна, запроса и вопроса нет, на команду — слово", g("пустой"),
   [["Завершить (нельзя)", "Продолжить"], False, 0, None, "Не отсканировано ни одной бутылки"])
eq("вопрос перед завершением: учтено, недостача, излишки, неизвестные коды; поле комментария до 300 знаков", [g("завершить"), g("поле")],
   ["Завершить ревизию? Учтено / На складе 5 / 5 Недостача 1 бутылка Излишки 1 бутылка Неизвестные QR 1 Комментарий старшему Не сейчас Завершить",
    ["300", "Необязательно"]])
eq("пока сервер не ответил: экран занят; второе «Завершить» и «Продолжить» нажаты, но запрос один, вопроса и сканера нет", g("ждёт_ответа"),
   [True, True, True, 1, None, False])
eq("завершил: комментарий ушёл без пробелов по краям, открыт отчёт, экран свободен", g("завершил"),
   [[{"m": "POST", "name": "/finish", "day": КЛЮЧ, "note": "две разбились"}], "report", "report",
    ["B4 · Четвёртый", "Саморевизия · Завершена 15:00"], [], False])
eq("в отчёте — итог, день, кто провёл, комментарий, недостача, излишек с районом и подходом, чужой код",
   [x for x in ("Есть расхождения", "20 декабря · 2 позиции · 5 сканов", "Водитель · Водитель А", "«разбили <i>»", "Неизвестные QR Осталось 1 ЧУЖОЙ Нет в реестре +1",
                "Недостача 1 бутылка Absolut <b>1 ltr −1", "Излишки 1 бутылка Bombay Числилась за B3 · подход 2 +1")
    if x not in (g("отчёт") or "")], [])
eq("решений и денег водителю в отчёте нет", [x for x in ("Решить", "Удержать", "Без виновного", "Убрать", "Внести", "Проверено", "AED") if x in (g("отчёт") or "")], [])
eq("«Подходы» в отчёте: три последних, счёт сканов", g("отчёт_подходы"), [[5, 4, 3], True])
eq("ревизию тем временем завершил другой водитель: слово сервера, на экране её лист, а не отчёт", g("уже_завершили"),
   [["/finish"], "sheet", "sheet", "Ревизию уже завершили", ["Возобновить", "Новая ревизия"]])

print("H. Назад и новая ревизия")
eq("отчёт → лист (уже завершённой) → «Товар»", g("назад"), ["sheet", "sheet", ["Возобновить", "Новая ревизия"], "", False, None])
eq("«Возобновить» спрашивает; «Назад» — ничего не ушло", [g("возобновить_вопрос"), g("возобновить_нет")],
   ["Возобновить ревизию? Старший увидит новый итог после завершения. Назад Возобновить", [0, "sheet", None]])
eq("сервер отказал — его слово над нижней панелью, сканера нет, лист прежний", g("отказ"),
   [[{"m": "POST", "name": "/reopen", "day": КЛЮЧ}], "sheet", False, "После этой ревизии уже была другая", ["Возобновить", "Новая ревизия"]])
eq("возобновил — сразу сканер", g("возобновил"), [[{"m": "POST", "name": "/reopen", "day": КЛЮЧ}], "scan", True])
eq("«Новая ревизия» спрашивает и сразу открывает сканер; сканы уходят в неё", [g("новая_вопрос"), g("новая")],
   ["Новая ревизия? Предыдущий итог останется в отчёте. Назад Начать",
    [[{"m": "POST", "name": "/restart", "day": КЛЮЧ}], "scan", True, НЕТ, ["GET 2026-12-20.d02", "POST 2026-12-20.d02"]]])

print("\nвсё прошло" if not FAIL else "\nНЕ ПРОШЛИ: " + repr(FAIL))
sys.exit(1 if FAIL else 0)
