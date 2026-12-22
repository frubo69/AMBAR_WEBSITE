"""Страница водителя: саморевизия перед открытием смены (владелец, 20 дек 2026: «у него
должна быть на экране одна кнопка… придумай нормально, чтобы это выглядело, что смену
открыть пока что нельзя. Нужно сделать ревизию для этого… И как только он эту ревизию
проводит, смену можно открыть, если все остальные требования тоже соблюдены. То есть
это должен быть один из пунктов»).

Исполняем настоящий код driver/index.html под node, ответы сервера — по команде
(экран ревизии в пункте D — на стенде tools/aud_lens_stand.js: с 22 дек 2026 лист
и отчёт рисует общий модуль vendor/ambar-rev.js, и там он настоящий):
  A. Замок: пункта нет — экран прежний; не проведена — «Смену пока не открыть», среди
     шагов «Саморевизия», большая кнопка ведёт в ревизию, а не в открытие; идёт —
     «Продолжить»; проведена — снова «Открыть смену». Остальные требования держат.
  B. Вкладка «Смена» — те же слова и та же кнопка.
  C. Сервер отказал (need_audit) — сказано почему, смена перечитана.
  D. Ревизия со смены: экран поднят над замком, после «Завершить» под отчётом
     «К открытию смены», нажали — замок перечитан, смену можно открыть. С «Товара» —
     не поднят, под отчётом пусто, смену не перечитываем.
  E. Имя водителя — не разметка.

    python3 tools/test_self_audit_page.py
"""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "driver", "index.html")
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


УЗЕЛ = r"""
const fs = require('fs'), src = fs.readFileSync(process.argv[2], 'utf8');
const need = (re, что) => { const m = src.match(re);
  if(!m){ console.log(JSON.stringify({нет: что})); process.exit(0); } return m[0]; };
const fn = имя => need(new RegExp('\\n(?:async )?function ' + имя + '\\([\\s\\S]*?\\n\\}\\n'), имя);
const flush = () => new Promise(r => setImmediate(r));
let DOM = {};
function el(id){
  let html = '', s = new Set();
  const e = {id, style: {}, disabled: false, hidden: false, onclick: null, scrollTop: 0, value: '',
    get innerHTML(){ return html; }, set innerHTML(v){ html = String(v); },
    get textContent(){ return html.replace(/<[^>]*>/g, ''); }, set textContent(v){ html = String(v); },
    classList: {add: (...c) => c.forEach(x => s.add(x)), remove: (...c) => c.forEach(x => s.delete(x)), contains: c => s.has(c),
      toggle: (c, on) => { (on === undefined ? !s.has(c) : on) ? s.add(c) : s.delete(c); }},
    setAttribute(){}, querySelector: () => null, querySelectorAll: () => [], remove(){}, appendChild(){}, append(){}};
  return e;
}
['shScr', 'shT', 'shS', 'shIco', 'shList', 'shGo', 'shAlt', 'shMore', 'tbShIc', 'body',
 'audScr', 'audT', 'audS', 'audMid', 'audBot', 'audInfo', 'audInfoScrim', 'audInfoBody', 'supScr'].forEach(i => { DOM[i] = el(i); });
const document = {getElementById: i => DOM[i] || null, createElement: () => el(''), querySelector: () => null,
  querySelectorAll: () => [], body: {style: {}}};
const ПОШЛО = [], СКАЗАНО = [];
let отвечает = () => ({});
const drvApi = {drvFetch(path, o){ ПОШЛО.push(((o || {}).method || 'GET') + ' ' + path.replace('/api/driver/', ''));
  return Promise.resolve().then(() => отвечает(path.replace('/api/driver/', ''), (o || {}).method || 'GET')); }};
const a = src.indexOf('\nvar AUDS = null;'), b = src.indexOf('\nasync function supClaim(');
const код = [
  need(/const ICO = \{[\s\S]*?\n\};/, 'ICO'), need(/const ICO_QR = [\s\S]*?;\n/, 'ICO_QR'), need(/const SH_ICO = \{[\s\S]*?\n\};/, 'SH_ICO'),
  need(/const TUT_ICO = \{[\s\S]*?\n\};/, 'TUT_ICO'), need(/const LOCK_ICO = \{[\s\S]*?\n\};/, 'LOCK_ICO'), need(/const GEO_WAY = [\s\S]*?'\];/, 'GEO_WAY'),
  need(/const svg = [\s\S]*?;\n/, 'svg'), need(/const svgThin = [\s\S]*?;\n/, 'svgThin'), need(/const esc = [\s\S]*?\]\)\);\n/, 'esc'),
  need(/const fmt = [^\n]*\n/, 'fmt'), need(/const fmtQty = [\s\S]*?\};?\n/, 'fmtQty'), need(/const _d = [\s\S]*?\};\n/, '_d'),
  need(/const hhmm = [\s\S]*?;\n/, 'hhmm'), need(/const plural = [\s\S]*?\n\};/, 'plural'), need(/const PROF_MG = [\s\S]*?\];/, 'PROF_MG'),
  need(/const _setText = [^\n]*\n/, '_setText'), need(/\nconst SCANQ = \{[\s\S]*?\n\};/, 'SCANQ'),
  ...['profDayT', '_geoWay', '_gsNum', '_hleft', '_stepsWord', 'odoW', 'shPaint', 'shOpen', 'renderShift'].map(fn),
  (src.match(/\nconst shAuditWhere = [\s\S]*?const shAuditGo = [^\n]*\n/) || [''])[0], src.slice(a, b)].join('\n');
const S = new Function('document', 'drvApi', 'toast', `
  let SH = null, TAB = 'orders', PANIC = false, ORDERS = {}, _hAt = 0;
  const tg = {HapticFeedback: {notificationOccurred(){}, impactOccurred(){}, selectionChanged(){}}}, SFX = {ok(){}, err(){}, warn(){}};
  const SCAN = {stop(){}}, _hap = () => {}, camHold = () => {}, renderSupply = () => {}, load = async () => {}, render = () => renderShift();
  const tutOpen = () => {}, drvChat = () => {}, shsOpen = () => {}, odoStart = () => {};
  const blank = (i, t) => 'ПУСТО ' + t, loadFail = (f, t) => 'СБОЙ ' + t;
  const requestAnimationFrame = () => 0;
  async function shLoad(){ SH = await drvApi.drvFetch('/api/driver/shift'); shPaint(); }
  ${код}
  return {shLoad, shPaint, shOpen, audOpen, audClose, audReport, shAudit: typeof shAudit === 'function' ? shAudit : null,
          tab: t => { TAB = t; }, sh: v => { SH = v; }, вид: () => AUD_VIEW};`)(document, drvApi, t => СКАЗАНО.push(t));

const чисто = h => h.replace(/<svg[\s\S]*?<\/svg>/g, '').replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
const СМЕНА = o => ({day: '2026-12-21', working: true, opened: false, closed: false, after_close: false, district_open: true, late_hour: 18,
  geo: {ok: true, stream: true, watch_ok: true, left_min: 60}, must: [], car_need: false, car_plate: '', car_why: '', ...(o || {})});
const САМО = o => ({self_audit: {code: 'B1', name: 'Первый', need: true, state: 'idle', by: '', at: '', ...(o || {})}});
const ИДЁТ = {state: 'running', by: 'Водитель Б', at: '2026-12-21T08:20:00+00:00'}, ЕСТЬ = {state: 'done', need: false, by: 'Водитель Б', at: '2026-12-21T08:55:00+00:00'};
// Замок: что на нём написано, какие шаги и что делает большая кнопка.
const замок = sh => { S.tab('orders'); S.sh(sh); S.shPaint(); const go = DOM.shGo, l = DOM.shList.innerHTML;
  return {виден: DOM.shScr.classList.contains('show'), t: DOM.shT.textContent, s: DOM.shS.textContent,
    шаги: [...l.matchAll(/<div class="gs-r([^"]*)">[\s\S]*?<b>([\s\S]*?)<\/b><i>([\s\S]*?)<\/i>/g)].map(m => [/ ok/.test(m[1]), m[2], чисто(m[3])]),
    шапка: чисто((l.match(/<div class="gh">[\s\S]*?<\/div>/) || [''])[0]), плашка: чисто((l.match(/<div class="gn">[\s\S]*?<\/div>/) || [''])[0]),
    кнопка: [go.textContent, !go.disabled, (go.onclick || {}).name]}; };
const вкладка = sh => { S.tab('shift'); S.sh(sh); S.shPaint(); const h = DOM.body.innerHTML, k = h.match(/<button class="st-go"([^>]*)>([^<]*)</);
  return {замок: DOM.shScr.classList.contains('show'),
    шаги: [...h.matchAll(/<div class="st ([^"]*)">[\s\S]*?<b class="st-t">([^<]*)<\/b><i class="st-s">([^<]*)<\/i>[\s\S]*?<span class="st-k [^"]*">([\s\S]*?)<\/span>[\s\S]*?<(button|div) class="st-r[^"]*"([^>]*)>([\s\S]*?)<\/\5>/g)]
      .map(m => [m[1], m[2], m[3], чисто(m[4]), чисто(m[7]), (m[6].match(/onclick="([^"]*)"/) || [0, ''])[1]]),
    кнопка: [k[2], !/ disabled/.test(k[1]), (k[1].match(/onclick="([^"]*)"/) || [])[1]]}; };
const лист = state => ({ok: true, district_code: 'B1', district_name: 'Первый', day: '2026-12-21.d01', coded: 1, totals: {positions: 1, scan_qty: 1}, scan: {total: 1, odd: 0},
  rows: [{id: 'p1', no: 1, name: 'Absolut', unit: 1, expected: 1, coded: 1, actual: 1, diff: 0, noqr: 0, other: 0, zero: 0, missing: []}], sessions: [],
  audit: {state, date: '2026-12-21', started_at: ИДЁТ.at, started_by: 'Водитель Б', finished_at: ЕСТЬ.at, finished_by: 'Водитель Б', note: '', alien: 0, alien_codes: [], short: [], over: []}});

(async () => {
  const O = {};
  // A, B
  const ВИДЫ = {нет: СМЕНА(), null: СМЕНА({self_audit: null}), не_проведена: СМЕНА(САМО()), идёт: СМЕНА(САМО(ИДЁТ)), проведена: СМЕНА(САМО(ЕСТЬ)),
    без_гео: СМЕНА({...САМО(), geo: {ok: false}}), без_отметки: СМЕНА({...САМО(), working: null, district_open: false}),
    ни_того_ни_другого: СМЕНА({...САМО(), working: null, district_open: false, geo: {ok: false}}),
    с_машиной: СМЕНА({...САМО(), car_need: true, car_plate: 'A 1'}), проведена_без_гео: СМЕНА({...САМО(ЕСТЬ), geo: {ok: false}}),
    проведена_с_машиной: СМЕНА({...САМО(ЕСТЬ), car_need: true, car_plate: 'A 1'}), закрыта: СМЕНА({...САМО(), closed: true, closed_at: ЕСТЬ.at})};
  O.замок = {}; O.вкладка = {}; O.html = {};
  for(const [k, v] of Object.entries(ВИДЫ)){ O.замок[k] = замок(v); O.html[k] = [DOM.shList.innerHTML]; O.вкладка[k] = вкладка(v); O.html[k].push(DOM.body.innerHTML); }
  // E
  замок(СМЕНА(САМО({...ИДЁТ, by: 'А <b>Б</b>'}))); O.имя = DOM.shList.innerHTML.includes('А &lt;b&gt;Б'); вкладка(СМЕНА(САМО({...ИДЁТ, by: 'А <b>Б</b>'}))); O.имя2 = DOM.body.innerHTML.includes('А &lt;b&gt;Б');
  if(!S.shAudit){ console.log(JSON.stringify(O)); return; }
  // C
  замок(СМЕНА()); ПОШЛО.length = 0; СКАЗАНО.length = 0;
  отвечает = (p, м) => { if(p === 'shift/open') throw Object.assign(new Error('409'), {payload: {error: 'need_audit'}}); return СМЕНА(САМО()); };
  await S.shOpen(); O.отказ = [СКАЗАНО.slice(), ПОШЛО.slice(), DOM.shT.textContent, DOM.shGo.textContent, DOM.shGo.disabled];
  // D. Замок — тот же, что выше; экран ревизии — на стенде страниц (настоящие раздел
  // ревизии и модуль). Их связывают две дороги: кнопка замка зовёт shAudit, а экран
  // ревизии, закрываясь, зовёт shLoad — здесь это shLoad замка.
  let провели = false;
  отвечает = p => СМЕНА(САМО(провели ? ЕСТЬ : {}));
  await S.shLoad(); ПОШЛО.length = 0;
  O.замок_ведёт = [DOM.shGo.textContent, (DOM.shGo.onclick || {}).name];
  const {makeStand} = require(process.argv[3]);
  const R = makeStand({root: process.argv[4], role: 'driver', page: process.argv[2], T0: Date.UTC(2026, 11, 21, 9, 0),
    respond: (имя, т, м) => { if(имя === '/finish') провели = true;
      return имя === '/brief' ? {state: провели ? 'pending' : 'running', district_code: 'B1', district_name: 'Первый', off: false} : лист(провели ? 'pending' : 'running'); }});
  R.G.shLoad = () => { R.said.push('shLoad'); return S.shLoad(); };
  const экран = () => [R.view(), R.one('#audScr').classList.contains('show'), R.one('#audScr').classList.contains('lift')];
  await R.openSheet({shift: true});
  O.вошли = [...экран(), R.sent().map(x => x.m + ' ' + x.name), R.head(), R.foot()];
  R.go('finish'); await R.run(100); R.answer(true, ''); await R.run(400); await flush();
  O.внизу = [R.page(), R.foot(), R.gos().filter(x => x !== 'back' && !/^tab\./.test(x)), ПОШЛО.slice()];
  ПОШЛО.length = 0; R.tapSheet('К открытию смены'); await R.run(100); await flush(); await flush();
  O.вышли = [...экран(), ПОШЛО.includes('GET shift'), DOM.shGo.textContent, DOM.shGo.disabled];
  ПОШЛО.length = 0; await R.openSheet(); O.с_товара = [экран()[2], R.go('report')]; await R.run(400);
  O.с_товара.push(R.page(), R.foot(), R.gos().includes('shift')); R.eval('audClose()'); await R.run(100); await flush();
  O.с_товара.push(ПОШЛО.includes('GET shift'));
  console.log(JSON.stringify(O));
})().catch(e => { console.error(e); process.exit(1); });
"""


def прогон(page):
    with tempfile.TemporaryDirectory() as d:
        js = os.path.join(d, "p.js")
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        r = subprocess.run(["node", js, page, os.path.join(ROOT, "tools", "aud_lens_stand.js"), ROOT], capture_output=True, text=True, timeout=120)
    if r.returncode or not r.stdout.strip():
        print(r.stderr[-2500:]); print("НЕ ПРОШЛИ: node"); sys.exit(1)
    o = json.loads(r.stdout.strip().splitlines()[-1])
    if "нет" in o:
        print("НЕ ПРОШЛИ: на странице нет: " + o["нет"]); sys.exit(1)
    return o


if __name__ == "__main__":
    O = прогон(PAGE)
    З, В = O["замок"], O["вкладка"]
    САМ = lambda o, k: [s for s in o[k]["шаги"] if "Саморевизия" in s[1]]                          # noqa: E731
    ОТКРЫТЬ, ПРОВЕСТИ = ["Открыть смену", True, "shOpen"], ["Провести саморевизию", True, "shAudit"]

    print("A. Замок")
    eq("пункта нет — экран прежний, о саморевизии ни слова",
       (З["нет"]["t"], З["нет"]["s"], [s[1] for s in З["нет"]["шаги"]], З["нет"]["кнопка"], "аморевиз" in json.dumps(О := O["html"]["нет"], ensure_ascii=False)),
       ("Смена не открыта", "Пока смена закрыта, заказы не приходят и отметить ничего нельзя", ["Отметка оператора"], ОТКРЫТЬ, False))
    eq("пустое поле — то же самое", (З["null"], O["html"]["null"]), (З["нет"], О))
    н = З["не_проведена"]
    eq("не проведена: заголовок", (н["виден"], н["t"], н["s"]), (True, "Смену пока не открыть", "Сначала саморевизия района"))
    eq("шаг: район и «ещё не проведена»", н["шаги"],
       [[True, "Отметка оператора", "Отмечено — питание за рабочий день."], [False, "Саморевизия", "B1 Первый Ещё не проведена"]])
    eq("осталась одна она", (н["шапка"].endswith("Осталась саморевизия."), н["плашка"]), (True, "Проведёте саморевизию — смену можно будет открыть."))
    eq("большая кнопка — в ревизию, «Открыть смену» на экране нет", н["кнопка"], ПРОВЕСТИ)
    eq("идёт: с какого времени и кто", (САМ(З, "идёт"), З["идёт"]["кнопка"]),
       ([[False, "Саморевизия", "B1 Первый Идёт с 12:20 · Водитель Б"]], ["Продолжить саморевизию", True, "shAudit"]))
    п = З["проведена"]
    eq("проведена: галочка, кто и когда, снова «Открыть смену»", (п["t"], САМ(З, "проведена"), п["шапка"].endswith("Всё готово."), п["кнопка"]),
       ("Смена не открыта", [[True, "Саморевизия", "B1 Первый Проведена в 12:55 · Водитель Б"]], True, ОТКРЫТЬ))
    eq("без трансляции и без отметки: сколько осталось; провести можно уже сейчас",
       [(З[k]["шапка"].split("Осталось ")[-1], З[k]["кнопка"]) for k in ("без_гео", "без_отметки", "ни_того_ни_другого")],
       [("два шага.", ПРОВЕСТИ), ("два шага.", ПРОВЕСТИ), ("три шага.", ПРОВЕСТИ)])
    eq("порядок шагов: машина, отметка, саморевизия", [s[1] for s in З["с_машиной"]["шаги"]], ["Приём машины", "Отметка оператора", "Саморевизия"])
    eq("проведена, но нет трансляции или машина не принята — открыть нельзя",
       [З[k]["кнопка"][:2] for k in ("проведена_без_гео", "проведена_с_машиной")], [["Открыть смену", False]] * 2)

    print("B. Вкладка «Смена»")
    eq("пункта нет — шаги прежние", ([s[1] for s in В["нет"]["шаги"]], В["нет"]["кнопка"]),
       (["1. Отметка оператора", "2. Геопозиция", "3. Открыть смену"], ["Открыть смену", True, "shOpen()"]))
    eq("пустое поле — то же самое", В["null"], В["нет"])
    eq("не проведена: шаг ведёт в ревизию", САМ(В, "не_проведена"),
       [["now", "3. Саморевизия", "Без неё смену не открыть", "Ожидание", "B1 Первый Ещё не проведена", "shAudit()"]])
    eq("после неё — «Открыть смену», ещё не сейчас", (В["не_проведена"]["шаги"][-1][:3], В["не_проведена"]["кнопка"]),
       (["", "4. Открыть смену", "Когда район открыт, саморевизия проведена и трансляция идёт. Открывать — до 18:00"],
        ["Провести саморевизию", True, "shAudit()"]))
    eq("идёт", (САМ(В, "идёт")[0][3:], В["идёт"]["кнопка"][0]), (["Идёт", "B1 Первый Идёт с 12:20 · Водитель Б", "shAudit()"], "Продолжить саморевизию"))
    eq("проведена: готово, никуда не ведёт, смену можно открыть", (САМ(В, "проведена")[0], В["проведена"]["шаги"][-1][0], В["проведена"]["кнопка"]),
       (["ok", "3. Саморевизия", "Без неё смену не открыть", "Готово", "B1 Первый Проведена в 12:55 · Водитель Б", ""], "now", ["Открыть смену", True, "shOpen()"]))
    eq("проведена, но нет трансляции — «Открыть смену» неактивна", В["проведена_без_гео"]["кнопка"][:2], ["Открыть смену", False])

    print("C. Отказ сервера")
    eq("сказано почему, смена перечитана, на экране уже пункт", O.get("отказ"),
       [["Сначала саморевизия района"], ["POST shift/open", "GET shift"], "Смену пока не открыть", "Провести саморевизию", False])

    print("D. Ревизия со смены")
    eq("кнопка замка ведёт в ревизию", O.get("замок_ведёт"), ["Провести саморевизию", "shAudit"])
    eq("открылась над замком: лист района одним запросом, идёт — «Завершить» и «Продолжить»", O.get("вошли"),
       ["sheet", True, True, ["GET "], ["B1 · Первый", "Идёт с 12:20 · Водитель Б"], ["Завершить", "Продолжить"]])
    eq("после «Завершить» — отчёт, под ним одна кнопка «К открытию смены»; замок перечитан уже сейчас", O.get("внизу"),
       ["report", ["К открытию смены"], ["shift"], ["GET shift"]])
    eq("«К открытию смены» — экран закрыт и опущен, замок перечитан, смену можно открыть", O.get("вышли"),
       ["", False, False, True, "Открыть смену", False])
    eq("с «Товара»: не поднята, отчёт открыт, под ним пусто, смену не перечитываем", O.get("с_товара"),
       [False, True, "report", [], False, False])

    print("E. Имя")
    eq("имя — не разметка: замок и вкладка", (O["имя"], O["имя2"]), (True, True))

    print("\nвсё прошло" if not FAIL else "\nНЕ ПРОШЛИ: " + repr(FAIL))
    sys.exit(1 if FAIL else 0)
