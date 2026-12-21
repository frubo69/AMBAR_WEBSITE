"""Страница водителя → «Товар» → «Ревизия», сканер: то, что у водителя своё.

История. 21 дек 2026 при описании скана ревизии для ChatGPT нашлись огрехи
прежней камеры (владелец: «и чини ещё что нашёл»), этот тест держал их у
водителя. 22 дек 2026 сканер ревизии заменён новым экраном (пакет владельца
«Сканер V2») — один модуль в обеих страницах. Общее со старшим поведение
(очередь подхода, ответы сервера, слова, сигналы, полка, выход) теперь
проверяется одним сценарием на обе страницы: tools/test_aud_scan_fixes.py.
Здесь — только водительское.

Исполняем настоящий код driver/index.html на стенде tools/aud_lens_stand.js:
весь раздел ревизии (лист, вопросы, отчёт), блок сканера, SCAN и driver/api.js;
камера, сеть, часы, звук и вибрация — по команде теста. Кнопки листа и
сканера нажимаются настоящие.

  А. Дороги в сканер: «Начать ревизию», «Продолжить сканирование»,
     «Возобновить», «Новая ревизия» — новый экран открыт ещё до первого кода;
     не начатую и завершённую сканировать нельзя.
  Б. Запросы водителя: ключ ревизии с номером (.dNN) как есть, без района и
     без имени старшего.
  В. Отказ сервера приходит с кодом 200 и ok: false: один запрос, камера
     гаснет, слово — то же, что говорит лист (AUD_NO).
  Г. Лист после выхода: «Подход N · кодов K · учтено M» строкой листа перед
     свежим подходом, кнопки листа свободны, всплывающего сообщения нет.
  Д. Дорога с закрытой смены (shAudit): экран поднят над замком и в сканере,
     и после него; шаги смены перечитаны после завершения и после закрытия.
  Е. Экран ревизии закрыли (audClose) посреди скана: сканер снят целиком.
     Назад со сканера — то же, что «Вернуться к результату».
  Ж. Лист перечитали, пока идёт скан, — сканер на месте.
  З. Прежней камеры ревизии в странице нет; «Проверить бутылки» на месте.
  И. Демо водителя (demo_page.py + driver/demo.js) собирается из этой же
     страницы и подменяет камеру: распознаватель там не грузится, коды даёт
     таймер демо. Сканер ревизии в демо открывается и считает их (22 дек 2026
     новый экран встал в демо с «Сканер не загрузился» — он ждёт jsQR).

    python3 tools/test_driver_audit_scan_fixes.py
"""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.environ.get("AMBAR_DRIVER_PAGE") or os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "driver", "index.html")
DEMO = os.environ.get("AMBAR_DRIVER_DEMO") or os.path.join(ROOT, "driver", "demo.js")
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


УЗЕЛ = r"""
const {makeStand} = require(process.argv[2]);
const ROOT = process.argv[3], page = process.argv[4], role = 'driver';
const O = {}, СБОЙ = [];
const пункт = async (имя, fn) => { try{ await fn(); }catch(e){ СБОЙ.push(имя + ': ' + String(e && e.stack || e).split('\n').slice(0, 3).join(' | ')); } };
const стенд = st => { const S = makeStand({root: ROOT, role, page}); if(st) S.srv.state = st; return S; };
const навести = async (S, c, ms) => { S.show(c); await S.run(ms || 500); S.away(); await S.run(1000); };
const имена = (S, с) => S.sent().slice(с || 0).map(x => x.m + ' ' + x.name);
const сканер = S => [S.lens(), S.view(), S.card(), S.one('#audScr').classList.contains('scan-live'), S.live()];
const ключи = x => Object.keys(x).filter(k => !['m', 'name', 'без_срока', 'оборван'].includes(k)).sort();

(async () => {
  await пункт('А', async () => {
    // не начата: «Начать ревизию»
    let S = стенд('idle'); await S.openSheet();
    O.А_не_начата = [S.sheetButtons(), S.eval('audScanOpen()'), S.lens()];
    let n = S.sent().length; O.А_начать = [S.tapSheet('Начать ревизию')]; await S.run(300);
    O.А_начать.push(сканер(S), имена(S, n), S.film(), S.total(), S.scans().length);
    // идёт: «Продолжить сканирование»
    S = стенд(); await S.openSheet(); n = S.sent().length;
    O.А_продолжить = [S.sheetButtons(), S.tapSheet('Продолжить сканирование')]; await S.run(300);
    O.А_продолжить.push(сканер(S), имена(S, n));
    // завершена: сканер не открыть; «Возобновить» спрашивает и открывает
    S = стенд('pending'); await S.openSheet();
    O.А_завершена = [S.sheetButtons(), S.eval('audScanOpen()'), S.lens()];
    n = S.sent().length; S.tapSheet('Возобновить'); await S.run(100);
    O.А_возобновить = [S.ask(), S.lens(), S.answer(1)]; await S.run(200);
    O.А_возобновить.push(S.sent().length - n, S.lens());
    S.tapSheet('Возобновить'); await S.run(100); S.answer(0); await S.run(400);
    O.А_возобновить.push(сканер(S), имена(S, n).filter(x => !/brief/.test(x)));
    // завершена: «Новая ревизия» — новый ключ, сканы уходят в неё
    S = стенд('pending'); await S.openSheet(); n = S.sent().length;
    S.tapSheet('Новая ревизия'); await S.run(100); O.А_новая = [S.ask(), S.answer(0)]; await S.run(400);
    O.А_новая.push(сканер(S), имена(S, n).filter(x => !/brief/.test(x)));
    S.show('r1'); await S.run(500); O.А_новая.push(S.sent().filter(x => x.name === '/scan').map(x => x.m + ' ' + x.day), S.card()[1]);
  });

  await пункт('Б', async () => {
    const S = стенд(); await S.open(); S.cues();
    for(const c of ['r1', 'x1', 'x2', 'x3', 'x4', 'x5']) await навести(S, c, 900);
    S.press('Продолжить'); await S.run(200);
    S.pressChip(S.film().length - 1, 'x'); await S.run(300);
    for(const c of ['y1', 'y2', 'y3', 'y4', 'y5']) await навести(S, c, 900);
    S.press('Убрать и выйти'); await S.run(800);
    const все = S.sent(), вид = f => все.filter(f).map(ключи).map(k => k.join(','));
    O.Б_поля = {
      лист: [...new Set(вид(x => x.m === 'GET' && x.name === ''))],
      счёт: [...new Set(вид(x => x.m === 'GET' && x.name === '/scan'))],
      скан: [...new Set(вид(x => x.m === 'POST' && x.name === '/scan'))],
      крестик: [...new Set(вид(x => x.name === '/undo'))],
      серия: [...new Set(вид(x => x.name === '/foreign-drop'))]};
    O.Б_ключ = [...new Set(все.filter(x => x.day).map(x => x.day))];
    O.Б_срок = [...new Set(все.filter(x => x.started_at).map(x => x.started_at))];
    O.Б_чужое = все.filter(x => 'district' in x || 'as' in x).length;
    O.Б_пути = [...new Set(все.map(x => x.m + ' ' + x.name))].sort();
    O.Б_кто = [...new Set(S.net.calls.map(c => c.auth))];
    O.Б_серия = все.find(x => x.name === '/foreign-drop').home;
  });

  await пункт('В', async () => {
    O.В = {};
    for(const почему of ['finished', 'already_finished', 'not_started', 'no_audit', 'not_last', 'audit_off', 'audit_changed', 'no_district']){
      const S = стенд(); await S.open(); await навести(S, 'r1'); S.cues();
      S.srv.closed = почему; S.show('r2'); await S.run(700);
      const о = O.В[почему] = [S.card().slice(0, 3), S.cues(), S.scans().length, S.live(), S.srv.scans.has('r2')];
      S.press('Вернуться к результату'); await S.run(700);
      о.push(S.view(), S.note(), S.eval('typeof AUD_NO === "object" && Object.hasOwn(AUD_NO, ' + JSON.stringify(почему) + ') ? AUD_NO[' + JSON.stringify(почему) + '] : null'));
    }
    // тот же отказ на крестик и на «Убрать и выйти»
    let S = стенд(); await S.open(); await навести(S, 'r1'); S.cues(); S.srv.closed = 'finished';
    S.pressChip(0, 'x'); await S.run(400); O.В_крестик = [S.card().slice(0, 2), S.cues(), S.live(), S.srv.scans.has('r1')];
    S = стенд(); await S.open(); for(const c of ['x1', 'x2', 'x3', 'x4', 'x5']) await навести(S, c, 900);
    S.cues(); S.srv.closed = 'not_started'; S.press('Убрать и выйти'); await S.run(500);
    O.В_серия = [S.card().slice(0, 2), S.cues(), S.live(), S.srv.scans.size, S.panel()];
    // отказ, которого сканер не знает, — не закрытие: «Не сохранилось», один запрос
    S = стенд(); await S.open(); S.cues(); S.net.only = c => c.m === 'POST' && c.name === '/scan';
    S.net.next.push(() => ({status: 200, body: {ok: false, error: 'too_many'}}));
    S.show('r1'); await S.run(600); O.В_прочий = [S.card().slice(0, 3), S.scans().length, S.live()];
  });

  await пункт('Г', async () => {
    const S = стенд(); await S.open(); S.cues();
    for(const c of ['r1', 'c1', 'zz']) await навести(S, c);
    S.cues(); S.said.length = 0; const листов = S.srv.sheets;
    S.press('Вернуться к результату'); await S.run(700);
    const mid = S.one('#audMid'), строка = S.one('.rs-audit-summary'), свежий = S.one('#audMid .ses-r.fresh');
    O.Г_лист = [S.view(), S.lens(), S.note(), S.srv.sheets - листов, S.said.filter(x => x !== 'renderSupply'), S.cues()];
    O.Г_место = [!!строка && mid.contains(строка), !!строка && строка.nextElementSibling === свежий, !!S.one('#audBot .rs-audit-summary'),
      S.one('#audScr').classList.contains('scan-live'), !!S.one('#audCam')];
    O.Г_кнопки = S.sheetButtons().filter(x => !/^\d/.test(x));
    O.Г_подход = S.txt(свежий);
    O.Г_потом = [S.eval('AUD_UI.fresh') === S.scans()[0].ses]; await S.run(2500);
    O.Г_потом.push(S.eval('AUD_UI.fresh'), S.note());
    await S.run(2000); O.Г_потом.push(S.note(), S.sheetText().includes('Подход 1'));
    S.eval('audPage()'); O.Г_потом.push(!!S.one('#audMid .ses-r.fresh'));
    // снова в сканер с листа — счёт продолжается
    O.Г_снова = [S.tapSheet('Продолжить сканирование')]; await S.run(300); O.Г_снова.push(S.lens(), S.total(), S.film().map(x => x[2]));
  });

  await пункт('Д', async () => {
    const S = стенд('idle'); await S.openSheet({shift: true});
    const поднят = () => S.one('#audScr').classList.contains('lift');
    O.Д_лист = [поднят(), S.eval('AUD_SHIFT'), S.sheetButtons()];
    S.tapSheet('Начать ревизию'); await S.run(300);
    O.Д_сканер = [S.lens(), поднят(), S.one('#audScr').classList.contains('scan-live')];
    await навести(S, 'r1'); S.said.length = 0;
    S.press('Вернуться к результату'); await S.run(800);
    O.Д_после = [S.view(), поднят(), S.note(), S.said.filter(x => x === 'shLoad').length];
    S.tap('#audMid .aud-fin'); await S.run(100); O.Д_вопрос = S.ask(); S.answer(0, ''); await S.run(300);
    O.Д_отчёт = [S.view(), поднят(), S.sheetButtons().filter(x => !/^\d/.test(x)), S.said.filter(x => x === 'shLoad').length];
    S.tapSheet('К открытию смены'); await S.run(100);
    O.Д_закрыт = [S.view(), S.one('#audScr').className, S.eval('AUD_SHIFT'), S.said.filter(x => x === 'shLoad').length];
    // с «Товара» замок не трогаем
    const T = стенд(); await T.open(); T.said.length = 0; T.press('Вернуться к результату'); await T.run(700);
    T.eval('audClose()'); await T.run(100);
    O.Д_товар = [T.one('#audScr').classList.contains('lift'), T.said.filter(x => x === 'shLoad').length];
  });

  await пункт('Е', async () => {
    let S = стенд(); await S.open(); S.cues();
    S.net.lag = 3000; S.show('r1'); await S.run(300);
    S.eval('audClose()'); await S.run(100);
    O.Е_закрыли = [S.view(), S.live(), S.eval('revisionLens'), !!S.one('#audCam'), S.one('#audScr').className, S.listeners(), !!S.scans().at(-1).оборван];
    S.cues(); await S.run(4000); O.Е_закрыли.push(S.cues().filter(x => !/^page:/.test(x)), S.note(), S.warnings.length);
    // после закрытия экран открывается и сканирует заново
    S.net.lag = 0; S.away(); await S.openSheet(); S.tapSheet('Продолжить сканирование'); await S.run(300);
    S.show('a1'); await S.run(400); O.Е_снова = [S.lens(), S.live(), S.card()[1], S.document.querySelectorAll('#audCam').length];
    // стрелка «назад» на сканере
    S = стенд(); await S.open(); await навести(S, 'r1'); S.cues();
    S.eval('audBack()'); await S.run(700); O.Е_назад = [S.view(), S.lens(), S.note(), S.one('#audScr').classList.contains('show')];
    S.eval('audBack()'); await S.run(100); O.Е_назад.push(S.view(), S.one('#audScr').classList.contains('show'));
    // «назад» со сканом в пути — окно ожидания, не выход
    S = стенд(); await S.open(); S.net.lag = 3000; S.show('r1'); await S.run(300); S.away();
    S.eval('audBack()'); await S.run(100); O.Е_в_пути = [S.view(), S.panel() && S.panel().title];
  });

  await пункт('Ж', async () => {
    const S = стенд(); await S.open(); await навести(S, 'r1'); S.cues();
    S.show('r2'); await S.run(400); S.cues(); const до = [S.card(), S.film(), S.total()];
    const листов = S.srv.sheets; S.eval('audReload()'); await S.run(300);
    O.Ж = [S.srv.sheets - листов, S.lens(), S.view(), JSON.stringify([S.card(), S.film(), S.total()]) === JSON.stringify(до), S.live(), S.cues(), S.warnings.length];
    S.away(); await S.run(1000); S.show('a1'); await S.run(400); O.Ж.push(S.card()[1], S.total());
  });

  await пункт('З', async () => {
    const src = require('fs').readFileSync(page, 'utf8');
    const a = src.indexOf('\nvar AUDS = null;'), b = src.indexOf('\nasync function supClaim('), раздел = src.slice(a, b);
    const S = стенд();
    O.З_нет = ['AUDQ.', 'const AUDQ', 'audDrain', 'audFlash(', 'audSave(', 'audDrop(', 'audChip', 'audForeign(', 'var AUD =', 'AUD.rows'].filter(x => раздел.includes(x));
    O.З_сканер = ['SCANQ.', '_hap(', 'toast(', 'SFX.ok', 'SFX.warn', 'SFX.err', 'audFlash', 'qrFlash'].filter(x => S.lensSrc.includes(x));
    O.З_на_месте = ['function ckOpen(', 'async function ckStart(', 'async function ckCode(', 'function audBtn(', 'function shAudit(', 'function audClose(',
      'function audPage(', 'function audReport(', 'async function audCancel(', 'async function audFinish('].filter(x => !раздел.includes(x));
    O.З_закрытие = /function audClose\(\)\{\s*audDisposeLens\(\);\s*SCAN\.stop\(\);/.test(раздел);
    O.З_один = [(src.match(/function audScanOpen\(/g) || []).length, (src.match(/function openRevisionLens\(/g) || []).length,
      (src.match(/createRevisionSession\s*=/g) || []).length, (src.match(/id=\\?"am-revision\\?"/g) || []).length];
    O.З_скрипт = /<\/script/i.test(S.lensSrc);
  });

  await пункт('И', async () => {
    // patchScan — настоящий, из driver/demo.js. Вокруг него от демо нужны две вещи: рисованный
    // кадр (demoStream) и «что сейчас в кадре» (nextCode) — здесь это три кода стенда и конец полки.
    const demo = require('fs').readFileSync(process.argv[5], 'utf8');
    const m = demo.match(/\nfunction patchScan\(\)\{[\s\S]*?\n\}\n/);
    if(!m) throw new Error('в demo.js нет patchScan');
    const S = стенд(), G = S.G;
    delete G.jsQR;                                   // в демо распознаватель не загружен
    G.setInterval = (fn, ms) => { const id = {}; const tick = () => { id.t = G.setTimeout(() => { fn(); tick(); }, ms); }; tick(); return id; };
    G.clearInterval = id => { if(id) G.clearTimeout(id.t); };
    S.eval(`var __demoCodes = ['r1', 'r2', 'a1'];
      function demoStream(){ return {clone(){ return {getTracks(){ return []; }, getVideoTracks(){ return []; }}; }}; }
      function nextCode(id){ return id === 'audVid' ? (__demoCodes.shift() || null) : null; }` + m[0] + 'patchScan();');
    O.И_требует = [S.lensSrc.split("if(!globalThis.jsQR)throw new Error('decode')").length - 1, S.eval('typeof jsQR')];
    await S.open(); await S.run(300);
    O.И_открыт = [S.lens(), S.card().slice(0, 2), S.panel() && S.panel().title, S.eval('SCAN.video && SCAN.video.id')];
    await S.run(1700); O.И_первый = [S.card()[1], S.total(), S.scans().map(x => x.code)];
    await S.run(3300); O.И_три = [S.total(), S.scans().map(x => x.code), S.film().length];
    await S.run(3300); O.И_полка_кончилась = [S.card()[1], S.scans().length, S.panel() && S.panel().title, S.warnings.length];
    S.press('Вернуться к результату'); await S.run(700);
    O.И_выход = [S.lens(), S.view(), S.note(), S.eval('SCAN._t')];
  });

  console.log(JSON.stringify({O, СБОЙ}));
})().catch(e => { console.error(e); process.exit(1); });
"""


def узел():
    with tempfile.TemporaryDirectory() as d:
        js = os.path.join(d, "s.js")
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        r = subprocess.run(["node", js, os.path.join(ROOT, "tools", "aud_lens_stand.js"), ROOT, PAGE, DEMO],
                           capture_output=True, text=True, timeout=180)
    if r.returncode or not r.stdout.strip():
        print(r.stderr[-2500:])
        return None
    return json.loads(r.stdout.strip().splitlines()[-1])


НЕТ = ["neutral", "Наведите на код", "B4 Четвёртый", "Сканер ревизии", ""]
СКАНЕР = [True, "scan", НЕТ, True, 1]
ЗАКРЫТА = ["hap:heavy", "tone:523", "tone:262", "hap:heavy"]
КЛЮЧ = "2026-12-22.d01"


def main():
    R = узел()
    if R is None:
        print("НЕ ПРОШЛИ: node")
        sys.exit(1)
    O = R["O"]
    g = O.get
    eq("сценарий дошёл до конца, ни один пункт не оборвался", R["СБОЙ"], [])

    print("А. Дороги в сканер")
    eq("не начата: на листе «Начать ревизию», сканер сам не открыть", g("А_не_начата"),
       [["Завершить ревизию (нельзя)", "Начать ревизию"], None, False])
    eq("«Начать ревизию»: ревизия начата на сервере, открыт новый экран — подсказка, камера идёт, счёт загружен, лента пуста, ни одного скана",
       g("А_начать"), [True, СКАНЕР, ["POST /start", "GET /brief", "GET /scan"], [], "0 / 9", 0])
    eq("идёт: «Продолжить сканирование» открывает тот же экран", g("А_продолжить"),
       [["Завершить ревизию (нельзя)", "Продолжить сканирование", "Отменить ревизию"], True, СКАНЕР, ["GET /scan"]])
    eq("завершена: на листе «Отчёт», «Возобновить» и «Новая ревизия», сканер сам не открыть", g("А_завершена"),
       [["Отчёт", "Возобновить", "Новая ревизия"], None, False])
    eq("«Возобновить» спрашивает; «Вернуться назад» — ни запроса, ни сканера; «Возобновить» — сканер", g("А_возобновить"),
       ["Возобновить ревизию? Возобновить Вернуться назад", False, True, 0, False, СКАНЕР, ["POST /reopen", "GET /scan"]])
    eq("«Новая ревизия»: вопрос, новая запись, сканер; счёт и скан идут уже с её ключом", g("А_новая"),
       ["Начать новую ревизию? Начать Вернуться назад", True, СКАНЕР, ["POST /restart", "GET /scan"],
        ["GET 2026-12-22.d02", "POST 2026-12-22.d02"], "Посчитана"])

    print("Б. Запросы водителя")
    eq("поля запросов: ключ ревизии и время её начала; у скана ещё код, метка захода и rid; района и имени старшего нет нигде",
       g("Б_поля"), {"лист": [""], "счёт": ["day,started_at"], "скан": ["code,day,rid,ses,started_at"],
                     "крестик": ["code,day,started_at"], "серия": ["day,home,started_at"]})
    eq("ключ — с номером ревизии, как пришёл с листа; время начала — строкой листа", [g("Б_ключ"), g("Б_срок")],
       [[КЛЮЧ], ["2026-12-22T09:00:00+00:00"]])
    eq("ни в одном запросе нет района и «as»", g("Б_чужое"), 0)
    eq("ручки — только водительские", g("Б_пути"), ["GET ", "GET /scan", "POST /foreign-drop", "POST /scan", "POST /undo"])
    eq("каждый запрос подписан данными телеграма", g("Б_кто"), ["tma stand"])
    eq("«Убрать и выйти» называет район серии", g("Б_серия"), "d5")

    print("В. Отказ сервера: код 200, ok: false")
    слова = {"finished": "Ревизию уже завершили", "already_finished": "Ревизию уже завершили", "not_started": "Ревизию отменили",
             "no_audit": "Ревизию отменили", "not_last": "После этой ревизии уже была другая", "audit_off": "Ревизия сейчас выключена",
             "audit_changed": "Ревизия изменилась", "no_district": "Район недоступен"}
    в = g("В") or {}
    for почему, слово in слова.items():
        лист = слово if почему not in ("audit_changed", "no_district") else None
        eq(f"{почему}: «{слово}», один запрос, сигнал закрытия, камера выключена, бутылка не записана; на листе то же слово",
           в.get(почему), [["unknown", слово, "Сканирование остановлено"], ЗАКРЫТА, 2, 0, False, "sheet", слово, лист])
    eq("крестик в завершённой — то же, скан остался", g("В_крестик"), [["unknown", "Ревизию уже завершили"], ЗАКРЫТА, 0, True])
    eq("«Убрать и выйти» в отменённой — то же, вопрос снят, сканы не тронуты", g("В_серия"),
       [["unknown", "Ревизию отменили"], ЗАКРЫТА, 0, 5, None])
    eq("незнакомый отказ — не закрытие: «Не сохранилось», один запрос, камера идёт", g("В_прочий"),
       [["offline", "Не сохранилось", "Счёт не изменён"], 1, 1])

    print("Г. Лист после выхода")
    eq("лист открыт и перечитан раз, сказано про подход строкой листа; всплывающего сообщения и сигнала нет", g("Г_лист"),
       ["sheet", False, "Подход 1 · кодов 3 · учтено 1,5", 1, [], []])
    eq("строка — внутри листа, прямо перед свежим подходом, не в подвале; слой сканера убран", g("Г_место"),
       [True, True, False, False, False])
    eq("кнопки листа на месте", g("Г_кнопки"), ["Завершить ревизию", "Продолжить сканирование", "Отменить ревизию"])
    eq("свежий подход в листе подсвечен", g("Г_подход"), "1 Подход 1 13:00 · Проверяющий · 1 с вопросом 3 бутылки")
    eq("подсветка подхода и строка сами уходят, подход остаётся", g("Г_потом"),
       [True, "", "Подход 1 · кодов 3 · учтено 1,5", None, True, False])
    eq("снова в сканер: счёт продолжается, странная бутылка прошлого захода в ленте", g("Г_снова"),
       [True, True, "1,5 / 9", ["Нет в реестре"]])

    print("Д. Дорога с закрытой смены")
    eq("лист поднят над замком", g("Д_лист"), [True, True, ["Завершить ревизию (нельзя)", "Начать ревизию"]])
    eq("сканер открыт, экран по-прежнему над замком", g("Д_сканер"), [True, True, True])
    eq("после выхода — лист над замком, шаги смены не трогали", g("Д_после"), ["sheet", True, "Подход 1 · кодов 1 · учтено 1", 0])
    eq("завершили: отчёт, под ним «К открытию смены», шаги смены перечитаны", [g("Д_вопрос"), g("Д_отчёт")],
       ["Завершить ревизию? 1 из 9 · недостача 8 · излишки 0 Завершить Не сейчас", ["report", True, ["К открытию смены"], 1]])
    eq("«К открытию смены»: экран закрыт и опущен, шаги перечитаны ещё раз", g("Д_закрыт"), ["", "", False, 2])
    eq("с «Товара» замок не трогаем", g("Д_товар"), [False, 0])

    print("Е. Экран закрыли посреди скана")
    eq("audClose: камера выключена, сканер и слой сняты, слушателей нет, запрос оборван; поздний ответ молчит", g("Е_закрыли"),
       ["", 0, None, False, "", {"document": {"visibilitychange": 0}, "window": {"pagehide": 0, "pageshow": 0}}, True, [], None, 0])
    eq("открыли заново — один слой, одна камера, бутылка считается", g("Е_снова"), [True, 1, "Посчитана", 1])
    eq("«назад» на сканере — лист с «Подход N»; ещё раз — «Товар»", g("Е_назад"),
       ["sheet", False, "Подход 1 · кодов 1 · учтено 1", True, "", False])
    eq("«назад» со сканом в пути — «Сохраняю сканы», не выход", g("Е_в_пути"), ["scan", "Сохраняю сканы"])

    print("Ж. Лист перечитали во время скана")
    eq("сканер на месте, карточка, лента и счёт те же, камера идёт, сигналов нет; сканирование продолжается", g("Ж"),
       [1, True, "scan", True, 1, [], 0, "Посчитана", "3 / 9"])

    print("З. Прежней камеры нет")
    eq("в разделе ревизии нет прежней очереди, вспышек и ленты", g("З_нет"), [])
    eq("сканер не зовёт общую очередь, прежние звуки, вибрацию страницы и всплывающие сообщения", g("З_сканер"), [])
    eq("лист, отчёт, смена и «Проверить бутылки» на месте", g("З_на_месте"), [])
    eq("audClose первым делом снимает сканер, потом камеру", g("З_закрытие"), True)
    eq("в странице один вход в сканер, один экран, одна очередь подхода, одна разметка", g("З_один"), [1, 1, 2, 1])
    eq("в тексте сканера нет закрывающего тега script", g("З_скрипт"), False)

    print("И. Демо водителя")
    eq("сканер после запуска камеры ждёт распознаватель; в демо его нет", g("И_требует"), [1, "undefined"])
    eq("в демо сканер открыт: подсказка, окна «Сканер не загрузился» нет, камера демо отдана сканеру", g("И_открыт"),
       [True, ["neutral", "Наведите на код"], None, "audVid"])
    eq("первый код демо посчитан", g("И_первый"), ["Посчитана", "1 / 9", ["r1"]])
    eq("три кода демо — три запроса, счёт 3, лента 3", g("И_три"), ["3 / 9", ["r1", "r2", "a1"], 3])
    eq("полка демо кончилась — сканер ждёт, лишних запросов и окон нет", g("И_полка_кончилась"), ["Наведите на код", 3, None, 0])
    eq("«Вернуться к результату» в демо: лист с «Подход N», таймер демо остановлен", g("И_выход"),
       [False, "sheet", "Подход 1 · кодов 3 · учтено 3", None])

    print()
    if FAIL:
        print("НЕ ПРОШЛИ:", len(FAIL))
        for f in FAIL:
            print("  ·", f)
        sys.exit(1)
    print("всё прошло")


if __name__ == "__main__":
    main()
