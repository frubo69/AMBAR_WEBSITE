"""Сканер ревизии, STAR и водитель: очередь подхода, ответы сервера и то, что
человек при этом видит и слышит.

История. 21 дек 2026 при описании скана ревизии для ChatGPT нашлись огрехи
старой камеры (владелец: «и чини ещё что нашёл»), этот тест их держал:
  1. Скан не сохранился; навели на бутылку снова — «уже посчитана», а она не
     посчитана: повторно её было не отправить.
  2. Зелёное «посчитана» у кода не из реестра, списанной, ушедшей с заказом.
  3. После «Убрать и выйти» бутылка, оставшаяся в окне, записывалась в ревизию.
  4. Скан принимался в уже завершённую ревизию; сканер говорил «посчитана».
  6. Слово на рамке гасло, хотя бутылку держали перед камерой.
  7. После крестика пропадали плашки ленты, счёт оставался старым.
  10. «Подход N» ложилось на кнопку листа; после «Убрать и выйти» его
      перекрывало «Убрано…».
  12. Пока открыт вопрос «не та полка», камера молча не брала бутылки.
  14. Запрос скана завис — «отправляю…» навсегда, следующие за ним.

22 дек 2026 сканер ревизии заменён новым экраном (пакет владельца «Сканер V2»):
один модуль в обеих страницах, своя очередь подхода, зелёного до ответа сервера
нет вовсе. Те же огрехи проверяются на нём — в STAR и у водителя одним
сценарием: настоящий блок сканера страницы, её SCAN и api.js исполняются на
стенде tools/aud_lens_stand.js (камера, сеть, часы, звук и вибрация — по
команде теста).

  А. Не сохранилось → навели снова (или «Повторить»): скан уходит заново, тем
     же rid; «Посчитана», а не «Уже посчитана».
  Б. Запрос завис: через 8 с оборван и ушёл заново тем же rid; сервер, уже
     получивший его, узнаёт тот же скан — «Посчитана».
  В. Слово, цвет и сигнал — по вердикту сервера; зелёное только у своей.
  Г. До ответа сервера зелёного нет: ни слова, ни цвета, ни звука, ни счёта.
     Отказ, кривой ответ, чужой код в ответе — «Не сохранилось».
  Д. Крестик: скан снят на сервере, счёт пересчитан, остальные плашки на месте.
  Е. Бутылку держат — карточка стоит, запрос один, сигнал один.
  Ж. Пятая подряд с одного чужого района — вопрос «Проверьте полку»; пока он
     открыт, сканы не берутся и кнопки под ним не нажимаются.
  З. «Убрать и выйти»: серия снята одним запросом, бутылка в окне после
     нажатия не записана, на листе одно «Убрано сканов · N».
  И. Выход: на листе «Подход N · кодов K · учтено M» в потоке листа; скан в
     пути — «Сохраняю сканы», после ответа выход сам; не сохранился — окно с
     «Повторить» и «Выйти без подтверждения».
  К. Ревизию завершили / отменили с другого телефона: один запрос без
     повторов, камера гаснет, сказано почему — на карточке и на листе.
  М. Счёт подхода: пока не загружен, бутылки не берутся; не загрузился —
     «Счёт не загружен» и «Повторить»; новый заход помнит прошлые.
  Н. Остальные сканеры: у общей очереди SCANQ срока ответа нет, запрос без
     signal; сканер ревизии к ней не обращается.
  О. Один слой, одна камера, один набор слушателей — после входов и выходов.
  Р. Камеру не дали: окно с «Разрешить» и «Отмена», само не закрывается.
  П. Вёрстка: строка о подходе живёт в потоке листа.

    python3 tools/test_aud_scan_fixes.py
"""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
СТРАНИЦА = {"star": os.environ.get("AMBAR_OWNER_PAGE") or os.path.join(ROOT, "owner", "index.html"),
            "driver": os.environ.get("AMBAR_DRIVER_PAGE") or os.path.join(ROOT, "driver", "index.html")}
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


УЗЕЛ = r"""
const {makeStand} = require(process.argv[2]);
const ROOT = process.argv[3], role = process.argv[4], page = process.argv[5], star = role === 'star';
const O = {}, СБОЙ = [];
const пункт = async (имя, fn) => { try{ await fn(); }catch(e){ СБОЙ.push(имя + ': ' + String(e && e.stack || e).split('\n').slice(0, 3).join(' | ')); } };
const новый = async o => { const S = makeStand({root: ROOT, role, page, ...(o || {})}); await S.open(); S.cues(); return S; };
// Поднесли бутылку к окну прицела, подержали, убрали.
const навести = async (S, c, ms) => { S.show(c); await S.run(ms || 500); S.away(); await S.run(1000); };
const только_сканы = S => { S.net.only = c => c.m === 'POST' && c.name === '/scan'; };
const имена = S => S.sent().map(x => x.m + ' ' + x.name);

(async () => {
  await пункт('А', async () => {
    const S = await новый(); только_сканы(S); S.net.down = 6;
    S.show('r1'); await S.run(250);
    O.А_идёт = [S.card(), S.reading(), S.cues(), S.total()];
    await S.run(7250);
    O.А_не = [S.card(), S.film(), S.cues(), S.total(), S.srv.scans.size, S.scans().length];
    S.away(); await S.run(1200); O.А_отвели = S.card();
    S.show('r1'); await S.run(300);
    O.А_снова = [S.card(), S.film(), S.cues(), S.total(), S.srv.scans.size];
    const rid = S.scans().map(x => x.rid);
    S.show('r2'); await S.run(300);
    O.А_rid = [new Set(rid).size, rid.length, /^[A-Za-z0-9_-]{1,24}$/.test(rid[0]), S.scans().at(-1).rid !== rid[0], S.scans().every(x => !x.без_срока)];
    S.away(); await S.run(1200); S.cues(); S.show('r1'); await S.run(300);
    O.А_повтор = [S.card(), S.cues(), S.scans().length];
    // то же кнопкой «Повторить» на карточке
    const T = await новый(); только_сканы(T); T.net.down = 6; T.show('a1'); await T.run(7500); T.cues();
    const было = T.scans().length; O.А_кнопка = [T.press('Повторить')]; await T.run(300);
    O.А_кнопка.push(T.card(), T.cues(), T.scans().length - было, new Set(T.scans().map(x => x.rid)).size);
  });

  await пункт('Б', async () => {
    let S = await новый(); только_сканы(S); S.net.hang = 1;
    S.show('r1'); await S.run(4000);
    O.Б_ждёт = [S.card(), S.cues(), S.srv.scans.size, S.scans().length, S.total()];
    await S.run(4300);
    O.Б_оборван = [S.card(), S.scans().map(x => [x.rid === S.scans()[0].rid, !!x.оборван, !x.без_срока])];
    await S.run(1300);
    O.Б_дошёл = [S.card(), S.film(), S.cues(), S.total(), S.srv.scans.size];
    S = await новый(); только_сканы(S); S.net.deaf = 1; S.show('r1'); await S.run(7900);
    O.Б_глухо = [S.card()[1], S.srv.scans.size]; await S.run(1800);
    O.Б_глухо.push(S.card()[1], S.srv.scans.size, S.scans().length, S.cues());
    S = await новый(); только_сканы(S); S.net.lost = 1; S.show('r1'); await S.run(200);
    O.Б_потерян = [S.card()[1], S.srv.scans.size, S.cues()]; await S.run(1300);
    O.Б_потерян.push(S.card()[1], S.cues(), S.scans().length, new Set(S.scans().map(x => x.rid)).size);
  });

  await пункт('В', async () => {
    const S = await новый(); O.В = {};
    for(const c of ['r1', 'x1', 'zz', 'w1', 's1', 'c1', 'c2', 'n1']){
      S.show(c); await S.run(700); O.В[c] = [S.card(), S.cues(), S.total()]; S.away(); await S.run(1000); }
    O.В_лента = S.film();
    S.srv.scan({code: 'r2', ses: 'другой', rid: 'другой'});          // посчитал другой телефон
    S.show('r2'); await S.run(500); O.В_другой = [S.card(), S.cues(), S.film()[0], S.total()];
    O.В_старое = S.log.concat(S.cues()).filter(x => /^old:|^page:/.test(x));
    O.В_предупреждения = S.warnings.slice();
  });

  await пункт('Г', async () => {
    let S = await новый(); S.net.lag = 1600;
    S.show('r1'); await S.run(1500);
    O.Г_до = [S.card(), S.film(), S.total(), S.totalColor(), S.cues(), S.scans().length, S.reading()];
    await S.run(400);
    O.Г_после = [S.card(), S.film(), S.total(), S.cues()];
    // всё посчитано — счёт района зеленеет только теперь
    S = makeStand({root: ROOT, role, page}); S.srv.lines = S.srv.lines.slice(0, 1); await S.open(); S.cues();
    for(const c of ['r1', 'r2']) await навести(S, c);
    S.cues(); S.net.lag = 1000; S.show('r3'); await S.run(700); O.Г_все_до = [S.card()[1], S.totalColor(), S.total()];
    await S.run(1100); O.Г_все = [S.card(), S.totalColor(), S.total(), S.cues()];
    // сервер ответил не так, как положено: зелёного нет, скан не сохранён
    const кривые = {
      отказ_200: () => ({status: 200, body: {ok: false, error: 'empty_code'}}),
      без_вердикта: a => ({status: 200, body: {...a.body, verdict: undefined}}),
      чужой_код: a => ({status: 200, body: {...a.body, code: 'другой'}}),
      не_объект: () => ({status: 200, body: 'ok'}),
      http_400: () => ({status: 400, body: {error: 'empty_code'}}),
    };
    O.Г_кривые = {};
    for(const [имя, ответ] of Object.entries(кривые)){
      const T = await новый(); только_сканы(T); T.net.next.push(ответ);
      T.show('r1'); await T.run(600);
      O.Г_кривые[имя] = [T.card().slice(0, 3), T.cues().filter(x => /success/.test(x)).length, T.scans().length, T.total()];
    }
    // сервер не справился шесть раз подряд
    const T = await новый(); только_сканы(T); for(let i = 0; i < 6; i++) T.net.next.push(() => ({status: 500, body: {error: 'boom'}}));
    T.show('r1'); await T.run(7500); O.Г_500 = [T.card().slice(0, 3), T.scans().length, T.total()];
  });

  await пункт('Д', async () => {
    const S = await новый();
    for(const c of ['r1', 'r2', 'zz', 'a1']) await навести(S, c);
    S.cues(); O.Д_до = [S.total(), S.film()];
    const n = S.sent().length;
    O.Д_нажали = S.pressChip(2, 'x'); await S.run(300);
    O.Д_после = [S.total(), S.film(), S.cues(), имена(S).slice(n), S.sent()[n].code, S.srv.scans.has('r2')];
    S.show('r2'); await S.run(400); O.Д_снова = [S.card(), S.total(), S.cues()];
    // крестик не из ленты, а из окна бутылки
    S.away(); await S.run(1000); S.cues();
    O.Д_окно = [S.pressChip(1, 'd'), S.panel()]; S.cues();
    const под = S.sent().length; S.show('r3'); await S.run(900); S.away(); await S.run(300);
    O.Д_под_окном = [S.sent().length - под, S.film().length, S.cues()];
    O.Д_убрать = [S.press('Убрать скан')]; await S.run(300);
    O.Д_убрать.push(S.panel(), S.total(), S.film().length, S.cues(), S.srv.scans.has('a1'));
    // сервер скан не нашёл (сняли с другого телефона) — не «убрано»
    S.srv.scans.delete('r1'); const m = S.sent().length;
    S.pressChip(S.film().length - 1, 'x'); await S.run(300);
    O.Д_нет = [S.panel(), S.cues(), имена(S).slice(m), S.film().length];
    O.Д_понятно = [S.press('Понятно'), S.panel()];
  });

  await пункт('Е', async () => {
    const S = await новый();
    S.show('r1'); await S.run(7000);
    O.Е_держат = [S.card(), S.cues(), S.scans().length];
    S.frames = false; await S.run(20000);                              // камера замерла
    O.Е_замерла = [S.card(), S.cues(), S.scans().length];
  });

  await пункт('Ж', async () => {
    let S = await новый();
    for(const c of ['x1', 'x2', 'x3', 'x4']) await навести(S, c);
    S.cues(); O.Ж_до = [S.panel(), S.total()];
    S.show('x5'); await S.run(300); O.Ж_пятая = [S.panel(), S.card().slice(0, 2), S.cues()];
    await S.run(500); O.Ж_вопрос = [S.panel(), S.cues()];
    const n = S.sent().length;
    S.show('r1'); await S.run(700); S.show('r2'); await S.run(300); S.show('r1'); await S.run(300);
    O.Ж_ждёт = [S.sent().length - n, S.film().length, S.cues(), S.press('Вернуться к результату'), S.pressChip(0, 'x'), S.press('Звук')];
    // З. «Убрать и выйти»; в окне прицела в это время своя бутылка
    S.show('r3'); O.З_нажали = S.press('Убрать и выйти'); await S.run(100);
    O.З_сразу = [S.view(), S.live(), S.cues(), имена(S).slice(n), S.sent()[n].home, Object.keys(S.sent()[n]).sort()];
    await S.run(1500);
    O.З_после = [S.lens(), S.note(), S.srv.scans.size, S.scans().length, S.cues()];
    await S.run(4000); O.З_потом = S.note();
    // «Продолжить»: сканы остаются, про этот район больше не спрашивают, про другой — спросят
    S = await новый();
    for(const c of ['x1', 'x2', 'x3', 'x4', 'x5']) await навести(S, c, 900);
    S.cues(); O.Ж_продолжить = [S.press('Продолжить')]; await S.run(200);
    O.Ж_продолжить.push(S.panel(), S.cues(), S.total(), S.srv.scans.size);
    await навести(S, 'x6'); O.Ж_шестая = [S.panel(), S.total()];
    for(const c of ['y1', 'y2', 'y3', 'y4', 'y5']) await навести(S, c, 900);
    O.Ж_другой = S.panel() && S.panel().lines;
    // серию успели поменять с другого телефона: сервер снял не всё, что назвал
    S = await новый();
    for(const c of ['x1', 'x2', 'x3', 'x4', 'x5']) await навести(S, c, 900);
    S.cues(); S.net.only = c => /foreign-drop/.test(c.name); S.net.next.push(a => ({status: 200, body: {...a.body, removed: 3}}));
    S.press('Убрать и выйти'); await S.run(300);
    O.З_не_всё = [S.panel(), S.view(), S.cues()];
  });

  await пункт('И', async () => {
    let S = await новый();
    for(const c of ['r1', 'c1', 'zz']) await навести(S, c);
    S.cues(); const листов = S.srv.sheets;
    O.И_нажали = [S.press('Вернуться к результату'), S.press('Вернуться к результату')]; await S.run(100);
    O.И_сразу = [S.view(), S.live(), S.note(), S.cues(), S.srv.sheets - листов];
    await S.run(600); O.И_лист = [S.lens(), S.note(), !!S.one('.ses-r.fresh'), S.srv.sheets - листов];
    // строка стоит в потоке листа, прямо перед свежим подходом
    const mid = S.one(star ? '#stkMid' : '#audMid'), строка = S.one('.rs-audit-summary');
    const ряд = строка.parentElement.children;
    O.И_место = [mid.contains(строка), строка.getAttribute('role'), ряд[ряд.indexOf(строка) + 1] === S.one('.ses-r.fresh')];
    await S.run(4000); O.И_потом = S.note();
    S = await новый(); S.press('Вернуться к результату'); await S.run(700);
    O.И_пустой = [S.lens(), S.view(), S.note(), S.cues()];
    // скан ещё в пути
    S = await новый(); S.net.lag = 3000; S.show('r1'); await S.run(300); S.away();
    O.И_в_пути = [S.press('Вернуться к результату')]; await S.run(100);
    O.И_в_пути.push(S.panel(), S.view(), S.press('К результату'), S.cues());
    S.net.lag = 0; await S.run(2500); O.И_ждём = [S.panel() && S.panel().title, S.view()];
    await S.run(300); O.И_дошёл = [S.view(), S.live(), S.srv.scans.size, S.cues()];
    await S.run(700); O.И_дошёл.push(S.lens(), S.note());
    // «Назад» из этого окна — остаёмся в сканере и после ответа
    S = await новый(); S.net.lag = 3000; S.show('r1'); await S.run(300); S.away(); S.press('Вернуться к результату'); await S.run(100);
    O.И_назад = [S.press('Назад')]; S.net.lag = 0; await S.run(3500); O.И_назад.push(S.lens(), S.view(), S.panel(), S.total());
    // скан не сохранился
    S = await новый(); только_сканы(S); S.net.down = 6; S.show('r1'); await S.run(300); S.away();
    S.press('Вернуться к результату'); await S.run(7200); S.cues();
    O.И_не_сохранён = [S.panel(), S.view()];
    const было = S.scans().length; O.И_повторить = [S.press('Повторить')]; await S.run(500);
    O.И_повторить.push(S.panel(), S.view(), S.film(), S.scans().length - было, S.cues());
    S.net.down = 6; S.show('r2'); await S.run(7500); S.away(); await S.run(1000); S.cues();
    S.press('Вернуться к результату'); await S.run(100);
    O.И_без = [S.panel(), S.press('Выйти без подтверждения')]; await S.run(700);
    O.И_без.push(S.lens(), S.view(), S.note(), S.cues());
  });

  await пункт('К', async () => {
    O.К = {};
    for(const почему of ['finished', 'not_started', 'audit_off']){
      const S = await новый(); await навести(S, 'r1'); S.cues();
      S.srv.closed = почему; S.show('r2'); await S.run(600);
      const о = O.К[почему] = {закрыт: [S.card(), S.cues(), S.scans().length, S.live(), S.film(), S.panel(), S.srv.scans.has('r2')]};
      const n = S.sent().length; S.show('r3'); await S.run(1500); о.дальше = S.sent().length - n;
      о.выход = [S.press('Вернуться к результату')]; await S.run(700); о.выход.push(S.lens(), S.view(), S.note(), S.cues());
    }
    const S = await новый(); await навести(S, 'r1'); S.cues(); S.srv.closed = 'finished';
    O.К_крестик = [S.pressChip(0, 'x')]; await S.run(400);
    O.К_крестик.push(S.card().slice(0, 2), S.cues(), S.srv.scans.has('r1'), S.live(), S.panel());
  });

  await пункт('М', async () => {
    let S = makeStand({root: ROOT, role, page}); S.net.only = c => c.name === '/scan' && c.m === 'GET'; S.net.down = 1;
    await S.open(); S.cues();
    O.М_нет = [S.card(), S.total()];
    S.show('r1'); await S.run(1500); O.М_не_берёт = [S.scans().length, S.film().length, S.cues()];
    O.М_повторить = [S.press('Повторить')]; await S.run(400); O.М_повторить.push(S.card(), S.total(), S.scans().length, S.cues());
    S = makeStand({root: ROOT, role, page}); S.net.only = c => c.name === '/scan' && c.m === 'GET'; S.net.lag = 2000; S.show('r1');
    await S.open(); await S.run(1500); O.М_грузится = [S.card(), S.total(), S.scans().length];
    S.net.lag = 0; await S.run(1000); O.М_загрузился = [S.card(), S.total(), S.scans().length];
    // новый заход в тот же подсчёт: счёт продолжается, странные бутылки прошлого захода — в ленте, без крестика
    S = await новый(); for(const c of ['r1', 'x1', 'zz']) await навести(S, c);
    const ses = S.scans()[0].ses;
    S.press('Вернуться к результату'); await S.run(800);
    S.eval('audScanOpen()'); await S.run(200); S.cues();
    O.М_заход = [S.card(), S.total(), S.film()];
    S.show('r1'); await S.run(400); O.М_прошлая = [S.card(), S.cues(), S.scans().at(-1).ses !== ses, S.scans().at(-1).ses.length > 0];
  });

  await пункт('Н', async () => {
    const S = await новый();
    S.eval(S.need(/\nconst SCANQ = \{[\s\S]*?\n\};/, 'SCANQ') + '\nSCANQ.push({path: "' + (star ? '/api/owner/qr/add' : '/api/driver/supply/scan') + '", body: {code: "X"}});');
    await S.run(100);
    const q = S.sent().at(-1);
    O.Н = [q.m, !!q.без_срока, S.eval('"ms" in SCANQ || "timeout" in SCANQ'), /SCANQ\./.test(S.lensSrc), /AbortController|signal/.test(S.need(/\nconst SCANQ = \{[\s\S]*?\n\};/, 'SCANQ'))];
    S.show('r1'); await S.run(300); O.Н.push(!S.scans()[0].без_срока);
  });

  await пункт('О', async () => {
    const S = await новый();
    for(let i = 0; i < 3; i++){ S.press('Вернуться к результату'); await S.run(50); S.eval('audScanOpen()'); await S.run(50); }
    await S.run(1500); S.cues();
    O.О = [S.document.querySelectorAll('#audCam').length, S.document.querySelectorAll('video').length, S.live(), S.listeners()];
    S.show('r1'); await S.run(400); O.О.push(S.scans().length, S.cues().filter(x => !/^page:/.test(x)));
    // вход, пока сканер уже открыт или ещё уезжает, второго слоя не даёт
    S.eval('audScanOpen()'); S.eval('audScanOpen()'); await S.run(100); O.О.push(S.document.querySelectorAll('#audCam').length);
    // экран закрыли снаружи посреди запроса
    S.away(); await S.run(1000); S.net.lag = 3000; S.show('r2'); await S.run(300);
    S.eval(star ? 'audDisposeLens()' : 'audClose()'); await S.run(100);
    O.О_снаружи = [S.live(), S.eval('revisionLens'), S.listeners(), !!S.scans().at(-1).оборван];
    S.cues(); await S.run(4000); O.О_снаружи.push(S.cues().filter(x => !/^page:/.test(x)), S.note());
    // приложение свернули: камера ничего не шлёт; развернули — работает
    const T = await новый(); T.hide(); T.show('a1'); await T.run(1500); O.О_свернули = [T.scans().length, T.cues()];
    T.unhide(); await T.run(400); O.О_свернули.push(T.card()[1], T.cues(), T.live());
  });

  await пункт('Р', async () => {
    // камеру не дали; счёт подхода доезжает уже при открытом окне
    let S = makeStand({root: ROOT, role, page}); S.media.deny = true; S.net.only = c => c.name === '/scan' && c.m === 'GET'; S.net.lag = 1500;
    await S.open(); await S.run(300);
    O.Р_нет = [S.panel(), S.live(), S.total()];
    S.net.lag = 0; await S.run(1800);
    O.Р_счёт = [S.panel() && S.panel().title, S.view(), S.lens(), S.total(), S.cues().filter(x => !/^page:/.test(x))];
    S.media.deny = false; O.Р_разрешить = [S.press('Разрешить')]; await S.run(400);
    O.Р_разрешить.push(S.panel(), S.live(), S.card());
    S.show('r1'); await S.run(400); O.Р_разрешить.push(S.card()[1]);
    S = makeStand({root: ROOT, role, page}); S.media.deny = true; await S.open(); S.cues();
    O.Р_отмена = [S.press('Отмена')]; await S.run(700); O.Р_отмена.push(S.lens(), S.view(), S.live(), S.note(), S.cues());
    O.Р_предупреждения = S.warnings.length;
  });

  console.log(JSON.stringify({O, СБОЙ}));
})().catch(e => { console.error(e); process.exit(1); });
"""


def узел(роль):
    with tempfile.TemporaryDirectory() as d:
        js = os.path.join(d, "s.js")
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        r = subprocess.run(["node", js, os.path.join(ROOT, "tools", "aud_lens_stand.js"), ROOT, роль, СТРАНИЦА[роль]],
                           capture_output=True, text=True, timeout=180)
    if r.returncode or not r.stdout.strip():
        print(r.stderr[-2500:])
        return None
    return json.loads(r.stdout.strip().splitlines()[-1])


НЕТ = ["neutral", "Наведите на код", "B4 Четвёртый", "Сканер ревизии", ""]
RED = "Red Label"
ABS = "Absolut <1 ltr> & Co"
СВОЯ = ["hap:success", "tone:740"]
ПОВТОР = ["hap:light", "tone:523", "tone:523", "hap:light"]
ЧУЖАЯ = ["hap:medium", "tone:784", "tone:1175", "hap:rigid"]
НЕ_СОХР = ["hap:heavy", "tone:330", "tone:330", "hap:soft"]
ЗАКРЫТА = ["hap:heavy", "tone:523", "tone:262", "hap:heavy"]
УБРАН = ["hap:light", "tone:880"]
МАРШРУТ = "Числилась B3 Третий → Найдена B4 Четвёртый"


def проверить(роль, R):
    star = роль == "star"
    O = R["O"]
    g = O.get
    кто = "STAR" if star else "водитель"
    print(f"\n══ {кто} ══")
    eq("сценарий дошёл до конца, ни один пункт не оборвался", R["СБОЙ"], [])

    print("А. Не сохранилось → навели снова")
    eq("сеть пропала: «Нет ответа», повторная отправка; зелёного и сигнала нет, счёт прежний", g("А_идёт"),
       [["neutral", "Нет ответа", "Повторная отправка…", "QR · r1", "2 / 6"], True, [], "0 / 9"])
    eq("шесть попыток не дошли: «Не сохранилось» с «Повторить», в ленте без крестика, на сервере бутылки нет", g("А_не"),
       [["offline", "Не сохранилось", "Счёт не изменён", "QR · r1", "Повторить"], [["offline", "QR · r1", "Не сохранилось", False]],
        НЕ_СОХР, "0 / 9", 0, 6])
    eq("камеру отвели — подсказка", g("А_отвели"), НЕТ)
    eq("навели снова — «Посчитана», а не «Уже посчитана»: плашка с названием и крестиком, бутылка на сервере", g("А_снова"),
       [["ok", "Посчитана", "B4 Четвёртый", RED, "1 / 3"], [["ok", RED, "Посчитана", True]], СВОЯ, "1 / 9", 1])
    eq("все семь запросов — один скан: rid один, по форме сервера; у другой бутылки другой; у каждого запроса срок",
       g("А_rid"), [1, 7, True, True, True])
    eq("на посчитанную навели ещё раз — «Уже посчитана», запроса нет", g("А_повтор"),
       [["duplicate", "Уже посчитана", "Счёт не изменён", RED, "2 / 3"], ПОВТОР, 8])
    eq("кнопка «Повторить» на карточке — то же: один запрос тем же rid, «Посчитана»", g("А_кнопка"),
       [True, ["ok", "Посчитана", "B4 Четвёртый", ABS, "1 / 2"], СВОЯ, 1, 1])

    print("Б. Запрос завис")
    eq("ответа нет 4 с: «Проверяю…», ни сигнала, ни счёта; сервер бутылку уже записал", g("Б_ждёт"),
       [["neutral", "Проверяю…", "Жду ответа", "QR · r1", "В очереди"], [], 1, 1, "0 / 9"])
    eq("через 8 с запрос оборван, человеку сказано «Нет ответа»", g("Б_оборван"),
       [["neutral", "Нет ответа", "Повторная отправка…", "QR · r1", "2 / 6"], [[True, True, True]]])
    eq("повтор тем же rid сервер узнал: «Посчитана» с крестиком, бутылка одна", g("Б_дошёл"),
       [["ok", "Посчитана", "B4 Четвёртый", RED, "1 / 3"], [["ok", RED, "Посчитана", True]], СВОЯ, "1 / 9", 1])
    eq("до сервера не дошло вовсе — после срока дошло повтором", g("Б_глухо"), ["Проверяю…", 0, "Посчитана", 1, 2, СВОЯ])
    eq("ответ потерялся — повтор тем же rid: «Посчитана»", g("Б_потерян"), ["Нет ответа", 1, [], "Посчитана", СВОЯ, 2, 1])

    print("В. Слово, цвет и сигнал — по вердикту")
    в = g("В") or {}
    eq("своя", в.get("r1"), [["ok", "Посчитана", "B4 Четвёртый", RED, "1 / 3"], СВОЯ, "1 / 9"])
    eq("с другого района: откуда и где найдена, в счёт идёт", в.get("x1"), [["other", "Другой район", МАРШРУТ, RED, "2 / 3"], ЧУЖАЯ, "2 / 9"])
    eq("не из реестра: счёт не тронут, названия нет", в.get("zz"),
       [["unknown", "Нет в реестре", "Счёт не изменён", "QR · zz", ""], ["hap:error", "tone:831", "tone:622", "tone:415"], "2 / 9"])
    eq("списанная — не зелёным, своими словами", в.get("w1"),
       [["other", "Была списана", "Посчитана в B4", RED, "3 / 3"], ["hap:rigid", "tone:740", "tone:494", "hap:light"], "3 / 9"])
    eq("ушедшая с заказом — не зелёным, своими словами", в.get("s1"),
       [["other", "Ушла с заказом", "Посчитана в B4", ABS, "1 / 2"], ["hap:light", "tone:659", "tone:880", "tone:659", "hap:medium"], "4 / 9"])
    eq("код пива — полкоробки в счёте позиции и района", [в.get("c1"), в.get("c2")],
       [[["ok", "Посчитана", "B4 Четвёртый", "Corona", "0,5 / 3"], СВОЯ, "4,5 / 9"],
        [["ok", "Посчитана", "B4 Четвёртый", "Corona", "1 / 3"], СВОЯ, "5 / 9"]])
    eq("нет названия позиции — метка; позиция закрыта целиком — вторая нота", в.get("n1"),
       [["ok", "Посчитана", "Позиция целиком", "lbl#7", "1 / 1"], ["hap:success", "tone:740", "tone:1109"], "6 / 9"])
    eq("лента: новая слева, у каждой своё слово, зелёные только свои", g("В_лента"),
       [["ok", "lbl#7", "Посчитана", True], ["ok", "Corona", "Посчитана", True], ["ok", "Corona", "Посчитана", True],
        ["other", ABS, "Ушла с заказом", True], ["other", RED, "Была списана", True], ["unknown", "QR · zz", "Нет в реестре", True],
        ["other", RED, "B3 → B4", True], ["ok", RED, "Посчитана", True]])
    eq("посчитана другим телефоном: «Уже посчитана · Учтена ранее», в ленте без крестика", g("В_другой"),
       [["duplicate", "Уже посчитана", "Учтена ранее", RED, "4 / 3"], ПОВТОР, ["duplicate", RED, "Уже посчитана", False], "7 / 9"])
    eq("прежних звуков, вспышек и вибраций этой камеры нет; предупреждений нет", [g("В_старое"), g("В_предупреждения")], [[], []])

    print("Г. До ответа сервера зелёного нет")
    eq("ответ едет 1,6 с: «Проверяю…» серым, плашка без крестика, счёт и его цвет прежние, сигнала нет, запрос один", g("Г_до"),
       [["neutral", "Проверяю…", "Жду ответа", "QR · r1", "В очереди"], [["neutral", "QR · r1", "Проверяю…", False]], "0 / 9", "", [], 1, True])
    eq("ответил — тогда и слово, и цвет, и сигнал", g("Г_после"),
       [["ok", "Посчитана", "B4 Четвёртый", RED, "1 / 3"], [["ok", RED, "Посчитана", True]], "1 / 9", СВОЯ])
    eq("последняя бутылка района в пути — счёт района ещё не зелёный", g("Г_все_до"), ["Проверяю…", "", "2 / 3"])
    eq("дошла — «Все QR найдены», счёт района зелёный", g("Г_все"),
       [["ok", "Все QR найдены", "Все коды района", RED, "3 / 3"], "#78dbad", "3 / 3",
        ["hap:success", "tone:659", "tone:831", "tone:988", "tone:1319", "hap:medium"]])
    НЕ = [["offline", "Не сохранилось", "Счёт не изменён"], 0, 1, "0 / 9"]
    eq("отказ с кодом 200, ответ без вердикта, с чужим кодом, не объектом, HTTP 400 — «Не сохранилось», один запрос, не зелёным",
       g("Г_кривые"), {k: НЕ for k in ("отказ_200", "без_вердикта", "чужой_код", "не_объект", "http_400")})
    eq("сервер шесть раз ответил 500 — шесть попыток и «Не сохранилось»", g("Г_500"),
       [["offline", "Не сохранилось", "Счёт не изменён"], 6, "0 / 9"])

    print("Д. Крестик")
    eq("до: 3 из 9, четыре плашки", g("Д_до"),
       ["3 / 9", [["ok", ABS, "Посчитана", True], ["unknown", "QR · zz", "Нет в реестре", True], ["ok", RED, "Посчитана", True],
                  ["ok", RED, "Посчитана", True]]])
    eq("после: скан снят на сервере, счёт перечитан — 2 из 9; остальные три плашки на месте, с крестиками", [g("Д_нажали"), g("Д_после")],
       [True, ["2 / 9", [["ok", ABS, "Посчитана", True], ["unknown", "QR · zz", "Нет в реестре", True], ["ok", RED, "Посчитана", True]],
               УБРАН, ["POST /scan/undo" if star else "POST /undo", "GET /scan"], "r2", False]])
    eq("снятую бутылку камера берёт снова", g("Д_снова"), [["ok", "Посчитана", "B4 Четвёртый", RED, "2 / 3"], "3 / 9", СВОЯ])
    eq("окно бутылки: слово, метка, код и «Убрать скан»", g("Д_окно"),
       [True, {"title": ABS, "lines": ["Посчитана", "Метка A1", "Код a1"], "buttons": ["Убрать скан"]}])
    eq("пока окно открыто, бутылка под камерой не берётся: ни запроса, ни плашки, ни сигнала", g("Д_под_окном"), [0, 4, []])
    eq("«Убрать скан» из окна: окно закрыто, скан снят", g("Д_убрать"), [True, None, "2 / 9", 3, УБРАН, False])
    eq("сервер скан не нашёл — «Не удалось убрать», без сигнала «убрано», плашка на месте", g("Д_нет"),
       [{"title": "Не удалось убрать", "lines": [], "buttons": ["Понятно"]}, [], ["POST /scan/undo" if star else "POST /undo"], 3])
    eq("«Понятно» закрывает окно", g("Д_понятно"), [True, None])

    print("Е. Бутылку держат")
    eq("7 с перед камерой: карточка стоит, запрос один, сигнал один", g("Е_держат"),
       [["ok", "Посчитана", "B4 Четвёртый", RED, "1 / 3"], СВОЯ, 1])
    eq("камера замерла на 20 с: новых запросов и сигналов нет", g("Е_замерла"), [["ok", "Посчитана", "B4 Четвёртый", RED, "1 / 3"], [], 1])

    print("Ж. Не та полка")
    ВОПРОС = {"title": "Проверьте полку", "lines": ["Сканирование на паузе", "Ревизия B4 Четвёртый", "5 подряд B3 Третий"],
              "buttons": ["Убрать и выйти", "Продолжить"]}
    eq("до пятой чужой подряд вопроса нет", g("Ж_до"), [None, "4 / 9"])
    eq("пятая: сигнал сразу, вопрос — через две трети секунды", g("Ж_пятая"),
       [None, ["other", "Другой район"], ["hap:warning", "tone:784", "tone:784", "tone:1175"]])
    eq("вопрос называет свою полку и чужую", g("Ж_вопрос"), [ВОПРОС, ["hap:rigid"]])
    eq("пока вопрос открыт: бутылки под камерой не берутся — ни запроса, ни плашки, ни сигнала; кнопки под окном не нажимаются",
       g("Ж_ждёт"), [0, 5, [], False, False, False])

    print("З. «Убрать и выйти»")
    сняли = ["POST /scan/foreign-drop", "GET /sheet"] if star else ["POST /foreign-drop", "GET "]
    поля = ["as", "day", "district", "home", "m", "name", "started_at"] if star else ["day", "home", "m", "name", "started_at"]
    eq("один запрос с районом серии, камера выключена, сигнал один, бутылка в окне не записана", [g("З_нажали"), g("З_сразу")],
       [True, ["sheet", 0, УБРАН, сняли, "d3", поля]])
    eq("на листе одно «Убрано сканов · 5» — без «Подход N»; на сервере серии нет, сканов не прибавилось", g("З_после"),
       [False, "Убрано сканов · 5", 0, 5, []])
    eq("строка сама уходит", g("З_потом"), None)
    eq("«Продолжить»: окно закрыто, сканы на месте", g("Ж_продолжить"), [True, None, ["hap:light"], "5 / 9", 5])
    eq("шестая с того же района — уже без вопроса", g("Ж_шестая"), [None, "6 / 9"])
    eq("пять подряд с другого чужого района — вопрос снова, про него", g("Ж_другой"),
       ["Сканирование на паузе", "Ревизия B4 Четвёртый", "5 подряд B5 Пятый"])
    eq("сервер снял не всё, что назвал: сканер стоит на паузе и просит сверить, «Убрать и выйти» больше не нажать", g("З_не_всё"),
       [{"title": "Проверьте полку", "lines": ["Сканирование на паузе", "Ревизия B4 Четвёртый", "5 подряд B3 Третий",
                                               "Серия изменилась. Проверьте сканы на листе."],
         "buttons": ["Убрать и выйти (нельзя)", "Продолжить"]}, "scan", []])

    print("И. Выход")
    eq("второе нажатие, пока слой уезжает, не проходит", g("И_нажали"), [True, False])
    eq("лист открыт сразу, камера выключена, сказано про подход, звука нет, лист перечитан один раз", g("И_сразу"),
       ["sheet", 0, "Подход 1 · кодов 3 · учтено 1,5", [], 1])
    eq("слой убран; три кода — это бутылка, полкоробки и код не из реестра: «кодов 3 · учтено 1,5»", g("И_лист"),
       [False, "Подход 1 · кодов 3 · учтено 1,5", True, 1])
    eq("строка — в потоке листа, перед свежим подходом; для чтения с экрана это статус", g("И_место"), [True, "status", True])
    eq("через несколько секунд строки нет", g("И_потом"), None)
    eq("пустой заход — на листе ничего не сказано", g("И_пустой"), [False, "sheet", None, []])
    ЖДЁМ = {"title": "Сохраняю сканы", "lines": ["Дождитесь ответа перед выходом."], "buttons": ["Назад", "К результату (нельзя)"]}
    eq("скан в пути: «Сохраняю сканы», выйти нельзя, лист не открыт", g("И_в_пути"), [True, ЖДЁМ, "scan", False, []])
    eq("пока ответа нет — ждём", g("И_ждём"), ["Сохраняю сканы", "scan"])
    eq("ответ пришёл — выход сам: лист, камера выключена, бутылка на сервере, сказано про подход", g("И_дошёл"),
       ["sheet", 0, 1, [], False, "Подход 1 · кодов 1 · учтено 1"])
    eq("«Назад» из окна ожидания — остались в сканере и после ответа", g("И_назад"), [True, True, "scan", None, "1 / 9"])
    НЕПОДТВ = {"title": "Есть неподтверждённые сканы", "lines": ["Без подтверждения · 1"],
               "buttons": ["Назад", "Повторить", "Выйти без подтверждения"]}
    eq("скан не сохранился — выхода самого нет: окно с числом несохранённых", g("И_не_сохранён"), [НЕПОДТВ, "scan"])
    eq("«Повторить»: один запрос, скан сохранён, остаёмся в сканере", g("И_повторить"),
       [True, None, "scan", [["ok", RED, "Посчитана", True]], 1, СВОЯ])
    eq("«Выйти без подтверждения» — на листе «Без подтверждения · 1»", g("И_без"),
       [НЕПОДТВ, True, False, "sheet", "Без подтверждения · 1", []])

    print("К. Ревизию закрыли с другого телефона")
    слова = ({"finished": "Ревизия закрыта", "not_started": "Ревизия отменена", "audit_off": "Ревизия выключена"} if star else
             {"finished": "Ревизию уже завершили", "not_started": "Ревизию отменили", "audit_off": "Ревизия сейчас выключена"})
    к = g("К") or {}
    for почему, слово in слова.items():
        о = к.get(почему) or {}
        eq(f"{почему}: один запрос без повторов, «{слово}», сигнал закрытия, камера выключена, крестиков нет, бутылки на сервере нет",
           о.get("закрыт"),
           [["unknown", слово, "Сканирование остановлено", "B4 Четвёртый", ""], ЗАКРЫТА, 2, 0,
            [["unknown", "QR · r2", "Ревизия закрыта", False], ["ok", RED, "Посчитана", False]], None, False])
        eq(f"{почему}: дальше ни одного запроса; на листе — та же причина", [о.get("дальше"), о.get("выход")],
           [0, [True, False, "sheet", слово, []]])
    eq("крестик в завершённой — то же, скан на сервере остался", g("К_крестик"),
       [True, ["unknown", слова["finished"]], ЗАКРЫТА, True, 0, None])

    print("М. Счёт подхода")
    eq("счёт не загрузился: «Счёт не загружен» и «Повторить», вместо числа прочерк", g("М_нет"),
       [["neutral", "Счёт не загружен", "B4 Четвёртый", "Сканер ревизии", "Повторить"], "— / 9"])
    eq("бутылки при этом не берутся", g("М_не_берёт"), [0, 0, []])
    eq("«Повторить» — счёт загружен, бутылка под камерой посчитана", g("М_повторить"),
       [True, ["ok", "Посчитана", "B4 Четвёртый", RED, "1 / 3"], "1 / 9", 1, СВОЯ])
    eq("счёт ещё едет: бутылка под камерой ждёт", g("М_грузится"),
       [["neutral", "Загружаю счёт…", "B4 Четвёртый", "Сканер ревизии", ""], "— / 9", 0])
    eq("приехал — бутылка посчитана, лента не стёрта", g("М_загрузился"), [["ok", "Посчитана", "B4 Четвёртый", RED, "1 / 3"], "1 / 9", 1])
    eq("новый заход: счёт продолжается; странные бутылки прошлого захода в ленте, без крестика", g("М_заход"),
       [НЕТ, "2 / 9", [["other", RED, "С другой точки", False], ["unknown", "QR · zz", "Нет в реестре", False]]])
    eq("бутылка прошлого захода — «Уже посчитана · Учтена ранее»; у нового захода своя метка", g("М_прошлая"),
       [["duplicate", "Уже посчитана", "Учтена ранее", RED, "2 / 3"], ПОВТОР, True, True])

    print("Н. Остальные сканеры")
    eq("общая очередь: запрос без срока и без signal, сканер ревизии к ней не обращается; у скана ревизии срок есть", g("Н"),
       ["POST", True, False, False, False, True])

    print("О. Один слой, одна камера")
    слушатели = {"document": {"visibilitychange": 1}, "window": {"pagehide": 1, "pageshow": 1}}
    eq("три выхода-входа подряд: один слой, одно видео, один поток, один набор слушателей; один скан — один запрос и один сигнал",
       g("О"), [1, 1, 1, слушатели, 1, СВОЯ, 1])
    eq("экран закрыли снаружи посреди запроса: камера выключена, слушатели сняты, запрос оборван, поздний ответ молчит",
       g("О_снаружи"), [0, None, {"document": {"visibilitychange": 0}, "window": {"pagehide": 0, "pageshow": 0}}, True, [], None])
    eq("приложение свернули — сканы не уходят; развернули — бутылка посчитана", g("О_свернули"), [0, [], "Посчитана", СВОЯ, 1])

    print("Р. Доступ к камере")
    ДОСТУП = {"title": "Нужен доступ к камере", "lines": [], "buttons": ["Отмена", "Разрешить"]}
    eq("камеру не дали: окно с «Отмена» и «Разрешить», потока нет", g("Р_нет"), [ДОСТУП, 0, "— / 9"])
    eq("счёт подхода доехал — окно на месте, сканер не закрылся сам, сигналов нет", g("Р_счёт"),
       ["Нужен доступ к камере", "scan", True, "0 / 9", []])
    eq("«Разрешить»: окно закрыто, камера идёт, бутылка считается", g("Р_разрешить"), [True, None, 1, НЕТ, "Посчитана"])
    eq("«Отмена»: лист, камера выключена, на листе ничего не сказано", g("Р_отмена"), [True, False, "sheet", 0, None, []])


def main():
    for роль in ("star", "driver"):
        R = узел(роль)
        if R is None:
            FAIL.append(f"{роль}: узел не отработал")
            continue
        проверить(роль, R)

    print("\nП. Вёрстка")
    for роль, путь in СТРАНИЦА.items():
        src = open(путь, encoding="utf-8").read()
        m = re.search(r"\.rs-audit-summary\{([^}]*)\}", src)
        eq(f"{роль}: строка о подходе — обычный блок листа, не поверх кнопок", bool(m) and not re.search(r"position\s*:|z-index", m.group(1)), True)
        # Айфон в Telegram во весь экран: нижний отступ телефона отнимал место у нижнего
        # блока, и карточка «Другой район» резалась. Подгонка стоит после стилей сканера:
        # на высоком экране ужимает ленту и отступ кнопки ровно на съеденное (снято в
        # браузере на 19 размерах, 22 дек 2026).
        a, b = src.find("<style data-revision-lens>"), src.find("<style data-revision-fit>")
        блок = src[b:src.find("</style>", b)] if b > 0 else ""
        eq(f"{роль}: подгонка нижнего блока под высокий экран с отступом телефона — одна, после стилей сканера",
           (src.count("<style data-revision-fit>"), 0 < a < b, "@container rs (min-height:830.01px)" in блок,
            "--rs-lost:max(0px,calc(var(--safe-bottom,env(safe-area-inset-bottom,0px)) - clamp(11px,2.1cqh,20px)))" in блок,
            ".rs-logbar{height:max(38px,calc(clamp(37px,5.7cqh,53px) - var(--rs-lost)*.55))}" in блок,
            ".rs-back{margin-top:max(7px,calc(clamp(11px,1.9cqh,18px) - var(--rs-lost)*.6))}" in блок), (1, True, True, True, True, True))
    src = open(СТРАНИЦА["star"], encoding="utf-8").read()
    m = re.search(r"body:has\(#stkOv\.show:not\(\.scan-live\) #stkFoot \.qb-ghost\) \.toast\{bottom:calc\((\d+)px \+ var\(--safe-bottom\)\)\}", src)
    eq("STAR: прочие сообщения листа идущей ревизии — над подвалом (подвал в две кнопки ≈ 145 px)", bool(m) and int(m.group(1)) >= 150, True)
    # Спрятанная шторка «Бутылка» стоит под нижним краем экрана поверх всего и тенью
    # (22 px вверх, размытие 50) ложится на нижние ~70 px. На золотой кнопке сканера это
    # было тёмным пятном (снято в браузере 22 дек 2026: STAR и водитель расходились
    # только этим). У водителя своя шторка спрятана вместе с тенью (visibility:hidden).
    eq("STAR: пока открыт сканер ревизии, спрятанная шторка «Бутылка» не бросает тень на его низ; открытая — как была",
       (src.count("body:has(#audCam.rs-live) .scan-info:not(.on){box-shadow:none}"),
        bool(re.search(r"\n\.scan-info\{[^}]*z-index:601;[^}]*box-shadow:[^;}]*0 -22px 50px rgba\(0,0,0,\.6\)[^}]*transform:translateY\(101%\)", src)),
        bool(re.search(r"#audScr \.scan-info\{[^}]*visibility:hidden;transform:translateY\(101%\)", open(СТРАНИЦА["driver"], encoding="utf-8").read()))),
       (1, True, True))
    eq("STAR: идущая ревизия — единственный лист склада с серой кнопкой в подвале",
       re.findall(r'<button class="qb qb-ghost" onclick="(aud\w+)\(\)"', src), ["audCancel"])

    print()
    if FAIL:
        print("НЕ ПРОШЛИ:", len(FAIL))
        for f in FAIL:
            print("  ·", f)
        sys.exit(1)
    print("всё прошло")


if __name__ == "__main__":
    main()
