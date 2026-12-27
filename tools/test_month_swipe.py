"""STAR: полоса месяца листается и пальцем, а не только стрелками (владелец, 27 дек 2026, снимок «Сейфа»
с полосой «Декабрь 2026»: «почему слайдер по месяцам сверху не двигается когда я слайд делаю / только
стрелки»; 7 дек 2026 то же про «Зарплаты»: «почему не листается сверху декабрь ноябрь и тд свайпов
пальца» — тогда жест повесили только на «Зарплаты»).

Правило. Где над числами стоит месяц со стрелками, там он листается и пальцем: вправо — месяц назад,
влево — вперёд, дальше текущего хода нет. Жест везде один (fbMonthSwipe), шаг — тот же, что у стрелок.

  А. Разметка: у каждой стрелки месяца на странице есть и жест. Новая полоса без жеста — провал.
  Б. Настоящие функции owner/index.html в node, касания — события, часы — свои: полоса «Сейфа»,
     страниц внутри него (apMount) и «РП−» (rpoMount, rpoPaint), «Зарплат». Полоса идёт за пальцем,
     улетает и прилетает с другой стороны; надпись меняется, только пока полосы не видно; коротко,
     вверх-вниз, двумя пальцами и вперёд текущего — не листает. Страница перерисовалась посреди
     жеста — палец ведёт ту же полосу; книга пришла, пока полоса прилетает, — долетает с того же места.
  В. Книги месяца в памяти нет: на полосе сразу новый месяц, числа прежнего закрыты (.mon-wait), кнопки
     страницы заперты; пришла — числа нового; не пришла — назад прежний месяц со своими числами.
  Г. Чуткость: порчи страницы. Поймана — только провалом пункта, а не тем, что прогон упал.

Как это выглядит под настоящим пальцем (ничего не прокрутилось вбок, полоски той же высоты, что строки),
смотрели в браузере; здесь — чтобы не разошлось потом.

    python3 tools/test_month_swipe.py
"""
import json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
СТРАНИЦА = os.path.join(КОРЕНЬ, "owner", "index.html")


def _функция(src, имя):
    m = re.search(r"^(?:async )?function " + re.escape(имя) + r"\(", src, re.M)
    if not m:
        raise ValueError("нет функции " + имя)
    s = src[m.start():]
    первая = s.split("\n", 1)[0]
    if первая.rstrip().endswith("}"):
        return первая
    return s[:s.index("\n}\n") + 2]


ФУНКЦИИ = ("daySwipe", "_heroFlip", "escS", "fbMonthNow", "fbMonthT", "fbMonthAdd", "fbBook", "fbStale", "fbLoad", "fbApply",
           "fbMonthStep", "fbMonthSwipe", "fbMonthHeld", "fbMonthBind", "fbMonthSay", "fbMonthOn", "fbMonthWait", "fbMonthBack",
           "apMount", "apFoot", "apMonth", "rpoMount", "rpoPaint", "rpoDock", "rpoMonth",
           "sfyMonth", "sfyMonthBar", "sfyBind", "pyrMonthSwipe", "pyrMonthBar", "pyrMonth")

JS = r"""
const {makeDocument, El} = require(process.argv[2]);
const document = makeDocument(), window = {addEventListener(){}};
Object.defineProperty(El.prototype, 'offsetWidth', {get(){ return 412; }});
document.body.innerHTML = '<div id="finBook"></div><div class="show" id="accOv"><div id="accTitle"></div><div id="accSub"></div><div id="accMid"></div><div id="accFoot"></div></div>';

// ── часы свои: таймеры идут по порядку, между ними — всё, что ждало ответа
let ЧАС = 0, _n = 0; const ТАЙМЕРЫ = new Map();
const setTimeout = (f, ms) => { ТАЙМЕРЫ.set(++_n, {t: ЧАС + (ms || 0), f}); return _n; };
const clearTimeout = id => { ТАЙМЕРЫ.delete(id); };
const тихо = async () => { for(let i = 0; i < 25; i++) await null; };
async function ждать(ms){
  const до = ЧАС + ms; await тихо();
  for(;;){
    const n = [...ТАЙМЕРЫ].filter(([, x]) => x.t <= до).sort((a, b) => a[1].t - b[1].t || a[0] - b[0])[0];
    if(!n) break;
    ТАЙМЕРЫ.delete(n[0]); ЧАС = n[1].t; n[1].f(); await тихо();
  }
  ЧАС = до;
}

// ── вокруг страницы
const FB_TTL = 60000; let _flipTimer = null, DAY_OFFSET = 0, ACC_VIEW = 'finsafe', _sfyRO = null, _sfyWin = true;
const FB = {months: {}, at: {}, flight: {}, seq: 0, applied: 0, month: '2026-12'}, RPO = {pos: {}, key: null, back: false, fail: null}, SFY = {pos: {}, view: 'home'};
const _dayIsoFor = () => '2026-12-27', dayStep = () => false, _flipTarget = () => null, luc = n => `<i class="${n}"></i>`;
const barSync = () => {}, walStale = () => {}, fbSelClose = () => {}, fbPaySumDrop = () => {}, rpoFit = () => {}, rpoKbOut = () => {}, apKbOut = () => {}, sfyDensitySoon = () => {};
const sfyRecountRows = () => '', sfyOpeningRows = () => '';
let подсказки = [], карточка = [], отдача = 0, запросов = 0, сеть = 400, отказ = false, X_ПОЛОСЫ = null;
const Telegram = {WebApp: {HapticFeedback: {selectionChanged(){ отдача++; }, impactOccurred(){}}}};
const _toast = s => подсказки.push(s), _setText = (id, t) => { const e = document.getElementById(id); if(e) e.textContent = t; };
const fbHubPaint = b => карточка.push(b ? b.month : null);
const getComputedStyle = () => ({transform: X_ПОЛОСЫ === null ? 'none' : `matrix(1, 0, 0, 1, ${X_ПОЛОСЫ}, 0)`});
const ownerApi = {ownerFetch: (url, o) => { запросов++; const плохо = отказ, m = o.params.month;
  return new Promise((ok, no) => setTimeout(() => плохо ? no(new Error('сеть')) : ok({month: m, число: 'числа ' + m}), сеть)); }};
const FB_VIEWS = {finsafe: () => accFinSafe(), finpayroll: () => зарплаты()};
/*КУСКИ*/

// ── страницы: полоса, оболочка и привязка — настоящие, вокруг — одно число
let ТЕЛО = null;
const число = () => `<p id="ч">${fbBook(FB.month) ? fbBook(FB.month).число : ''}</p><button id="к" onclick="1">Дальше</button>`;
const СТРАНИЦЫ = {
  ap: () => apMount(apMonth(FB.month) + число()), rpo: () => rpoMount('p', 'k', rpoMonth(FB.month) + число()),
  rpo_на_месте: () => document.getElementById('fbPayBody') ? rpoPaint(rpoMonth(FB.month) + число()) : СТРАНИЦЫ.rpo(),
  без_полосы: () => apMount('<p id="ч">без месяца</p>'),
};
function fbRepaint(){ if(ТЕЛО) СТРАНИЦЫ[ТЕЛО](); else FB_VIEWS[ACC_VIEW](); }
function fbMvHistPaint(){ fbRepaint(); }
const сейф_полоса = `/*СЕЙФ*/`, зп_полоса = `/*ЗАРПЛАТЫ*/`;
async function accFinSafe(){ const m = FB.month; if(!document.getElementById('ambar-safe')) return; sfyMonthBar(m); await fbLoad(m); if(FB.month === m) _setText('ч', fbBook(m).число); }
async function зарплаты(){ const m = FB.month; await fbLoad(m); if(FB.month === m) _setText('ч', fbBook(m).число); }
async function открыть(что){
  ТАЙМЕРЫ.clear(); Object.assign(FB, {months: {}, at: {}, flight: {}, seq: 0, applied: 0, month: '2026-12', mvHist: false}); RPO.fail = null; RPO.key = null;
  подсказки = []; карточка = []; отдача = 0; сеть = 400; отказ = false; X_ПОЛОСЫ = null;
  document.getElementById('accMid').innerHTML = ''; _setText('accSub', 'Декабрь 2026');
  FB.months['2026-12'] = {month: '2026-12', число: 'числа 2026-12'}; FB.at['2026-12'] = Date.now();
  ТЕЛО = СТРАНИЦЫ[что] ? что : null;
  if(ТЕЛО){ СТРАНИЦЫ[что](); return; }
  ACC_VIEW = что === 'сейф' ? 'finsafe' : 'finpayroll';
  document.getElementById('accMid').innerHTML = (что === 'сейф' ? `<div id="ambar-safe"><div class="sf-app"><div id="sfScroll"></div>${сейф_полоса}` : `<div>${зп_полоса}`) + '<p id="ч">числа 2026-12</p></div>';
  if(что === 'сейф'){ sfyBind(); sfyMonthBar('2026-12'); } else { pyrMonthBar('2026-12'); pyrMonthSwipe(document.getElementById('pyMonth')); }
}
const полоса = () => document.querySelector('[data-month-bar]') || document.getElementById('pyMonth');
const надпись = () => { const b = полоса(); return b ? (b.querySelector('span') || b.querySelector('strong')).textContent : 'нет'; };
const стрелки = () => полоса().querySelectorAll('button').map(b => b.disabled ? 'заперта' : 'жива');
const где = () => { const m = /translateX\((-?[\d.]+)px\)/.exec(полоса().style.transform || ''); return m ? +m[1] : 0; };
const вид = () => ({месяц: надпись(), FB: FB.month, подпись: document.getElementById('accSub').textContent, число: document.getElementById('ч').textContent,
                    закрыто: !!document.querySelector('.mon-wait'), стрелки: стрелки(), где: где()});
// ── палец
let съел = 0; const T = (x, y) => ({clientX: x, clientY: y});
const лёг = (x = 200, y = 100, n = 1) => { съел = 0; полоса().fire('touchstart', {touches: Array.from({length: n}, () => T(x, y))}); };
const ведёт = (x, y = 100) => полоса().fire('touchmove', {touches: [T(x, y)], preventDefault(){ съел++; }});
const убрал = (x, y = 100) => полоса().fire('touchend', {touches: [], changedTouches: [T(x, y)]});
const взмах = (dx, dy = 0) => { лёг(); ведёт(200 + dx / 2, 100 + dy / 2); ведёт(200 + dx, 100 + dy); убрал(200 + dx, 100 + dy); };

(async () => {
  const out = {};
  for(const что of ['сейф', 'зарплаты', 'ap', 'rpo', 'rpo_на_месте']){
    const o = out[что] = {}; await открыть(что); await ждать(0);
    const узел = полоса();
    лёг(); ведёт(204); o.порог = где(); ведёт(290); o.за_пальцем = [где(), съел, узел.classList.contains('day-drag'), надпись()];
    убрал(290); await ждать(100); o.улетает = [где(), надпись(), узел.classList.contains('day-move')];
    await ждать(50); o.на_краю = [надпись(), где(), узел.classList.contains('day-back')];
    await ждать(500); o.назад = вид(); o.тот_же = полоса() === узел; o.отдача = отдача; o.класс = узел.className.includes('day-');
    взмах(-90); await ждать(800); o.вперёд = вид();
    лёг(); ведёт(40); o.упор = где(); убрал(40); await ждать(800); o.дальше_нет = вид();
    взмах(40); await ждать(800); o.коротко = вид(); взмах(20, 90); await ждать(800); o.вниз = [вид(), съел]; взмах(70, 65); await ждать(800); o.наискось = вид().месяц;
    лёг(200, 100, 2); ведёт(300); убрал(300); await ждать(800); o.двумя = вид().месяц;
    взмах(90); await ждать(300); взмах(90); await ждать(1200); o.дважды = вид();
    лёг(); ведёт(230); o.слушателей = съел; убрал(230); await ждать(800);
    отдача = 0; o.подсказки = подсказки;
  }
  // стрелка: тот же шаг и то же ожидание, что у пальца
  for(const что of ['ap', 'rpo']){ const o = out['стрелка_' + что] = {}; await открыть(что); fbMonthStep(-1); await тихо(); o.едет = вид(); o.карточка = карточка.slice(); await ждать(400); o.пришла = вид(); }
  // книга в памяти: чисел не закрываем
  { const o = out.в_памяти = {}; await открыть('ap'); FB.months['2026-11'] = {month: '2026-11', число: 'числа 2026-11'}; FB.at['2026-11'] = Date.now(); запросов = 0;
    X_ПОЛОСЫ = -330.5; взмах(90); await ждать(150); o.прилетает = [надпись(), где(), полоса().classList.contains('day-back'), !!document.querySelector('.mon-wait')]; o.запросов = запросов;
    await ждать(400); o.итог = вид(); o.класс = полоса().className.includes('day-'); }
  // книга пришла, пока полоса ещё летит с края: узел прежний, место то же
  { const o = out.долетает = {}; await открыть('ap'); сеть = 60; const узел = полоса(), следы = []; взмах(90); await ждать(150);
    X_ПОЛОСЫ = -120; const st = узел.style; let v = st.transform; Object.defineProperty(st, 'transform', {configurable: true, get: () => v, set: x => { v = x; следы.push(x); }});
    await ждать(60); o.следы = следы.slice(); o.узел = полоса() === узел; o.летит = узел.classList.contains('day-back'); await ждать(300); o.итог = вид(); }
  // страница перерисовалась посреди жеста
  for(const что of ['ap', 'rpo', 'rpo_на_месте']){ const o = out['посреди_' + что] = {}; await открыть(что); const узел = полоса();
    лёг(); ведёт(230); ведёт(260); fbRepaint(); o.под_пальцем = [где(), полоса() === узел]; узел.fire('touchmove', {touches: [T(275, 100)], preventDefault(){}}); o.дальше = где();
    узел.fire('touchend', {touches: [], changedTouches: [T(275, 100)]}); await ждать(900); o.итог = вид(); }
  // книга не пришла
  for(const что of ['ap', 'rpo']){ const o = out['отказ_' + что] = {}; await открыть(что); отказ = true; взмах(90); await ждать(300); o.едет = вид(); await ждать(600); o.вернулся = вид(); o.подсказки = подсказки.slice(); o.карточка = карточка.slice();
    отказ = false; взмах(90); await ждать(900); o.ещё_раз = вид();
    отказ = true; взмах(90); await ждать(900); o.с_ноября = вид(); }
  { const o = out.отказ_и_пусто = {}; await открыть('ap'); отказ = true; взмах(90); await ждать(300); отказ = false; FB.months = {}; FB.at = {}; await ждать(300); o.вернулся = вид().месяц; await ждать(500); o.итог = вид(); o.в_памяти = !!FB.months['2026-12']; }
  // пока ждали, листнули дальше: чужая книга и чужой отказ ничего не рисуют
  { const o = out.обогнал = {}; await открыть('ap'); сеть = 900; взмах(90); await ждать(300); отказ = false; взмах(90); await ждать(700); o.первая_пришла = вид(); await ждать(1200); o.итог = вид(); }
  { const o = out.чужой_отказ = {}; await открыть('ap'); сеть = 900; отказ = true; взмах(90); await ждать(300); отказ = false; взмах(90); await ждать(700); o.посреди = вид(); await ждать(1200); o.итог = вид(); }
  // ушли на страницу без месяца, пока книга ехала: полосок нет
  { const o = out.ушли = {}; await открыть('ap'); взмах(90); await ждать(200); o.было = !!document.querySelector('.mon-wait'); ТЕЛО = 'без_полосы'; fbRepaint(); o.закрыто = !!document.querySelector('.mon-wait'); await ждать(900); o.число = document.getElementById('ч').textContent; }
  { const o = out.не_дошли = {}; await открыть('без_полосы'); отказ = true; fbMonthStep(-1); await ждать(900); o.закрыто = !!document.querySelector('.mon-wait'); o.подсказки = подсказки.slice(); }
  // «История переводов» ждёт и падает по-своему
  { const o = out.переводы = {}; await открыть('rpo'); FB.mvHist = true; отказ = true; fbMonthStep(-1); await тихо(); o.едет = [вид().месяц, вид().закрыто]; await ждать(900); o.сбой = [RPO.fail, FB.month]; }
  process.stdout.write(JSON.stringify(out));
})().catch(e => { process.stderr.write(String(e && e.stack || e)); process.exit(3); });
"""


def исполнить(src):
    """→ (что вышло, ошибка)."""
    try:
        мес = re.search(r"^const MONTHS_RU = \[.*?\];", src, re.M).group(0)
        код = JS.replace("/*КУСКИ*/", мес + "\n" + "\n".join(_функция(src, f) for f in ФУНКЦИИ))
        сейф = re.search(r'<div class="sf-month"[\s\S]*?</div>', src).group(0)
        зп = re.search(r'<div id="pyMonth"[\s\S]*?</div>', src).group(0)
        код = код.replace("/*СЕЙФ*/", re.sub(r"\$\{[^}]*\}", "", сейф)).replace("/*ЗАРПЛАТЫ*/", re.sub(r"\$\{[^}]*\}", "", зп))
    except (ValueError, AttributeError) as e:
        return None, f"куски страницы не найдены: {e}"
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "t.js")
        open(f, "w", encoding="utf-8").write(код)
        r = subprocess.run(["node", f, os.path.join(КОРЕНЬ, "tools", "mini_dom.js")], capture_output=True, text=True, timeout=60)
    if r.returncode:
        return None, r.stderr[-700:]
    return json.loads(r.stdout), ""


# ── что должно быть ───────────────────────────────────────────────────────
FAIL, ВСЕГО = [], [0]


def сверка(тихо=False):
    """→ (провалы, проверить): свой список провалов на каждый прогон — порчи идут разом."""
    провалы = []

    def eq(имя, дали, ждём):
        ок = дали == ждём
        ВСЕГО[0] += not тихо
        if not тихо:
            print(("  ok  " if ок else "  FAIL") + f" {имя}" + ("" if ок else f": {дали!r} ≠ {ждём!r}"))
        if not ок:
            провалы.append(имя)
    return провалы, eq


# Стрелки месяца без жеста — только там, куда из приложения не попасть, и у календаря выбора дат.
БЕЗ_ЖЕСТА = {"fbCap": 2, "dpStep": 2}
ЖЕСТ = {  # откуда стрелки → чем к полосе привязан жест
    "apMonth": 'class="ap-month" data-month-bar="${month}"', "rpoMonth": 'class="rp-month" data-month-bar="${month}"',
    "sfyShell": "fbMonthSwipe(document.getElementById('sfMonthBar'), sfyMonth);", "pyrMonthHtml": "pyrMonthSwipe(document.getElementById('pyMonth'));",
    "оклад": "pyrMonthSwipe(root.querySelector('.salary-month'));", "аванс": "pyrMonthSwipe(host.querySelector('.pya-month'));",
    "аналитика": "daySwipe(an, {день: () => (FB.month || fbMonthNow()) >= fbMonthNow() ? 0 : 1, шаг: d => fhMonthSwipe(d)});",
    "карточка РП−": "daySwipe(card, {день: () => FB.rpoMode !== 'month'"}


def разметка(src, eq):
    """А. Сколько на странице стрелок месяца и все ли они с жестом."""
    стрелки = re.findall(r'<button[^\n]*?(?:onclick="(fbMonthStep|sfyMonth|pyrMonth|dpStep)\((?:-?1)\)"|data-month-step="-?1")', src)
    eq("А1 стрелок месяца на странице столько, сколько знает эта проверка: появились новые — повесить на их полосу fbMonthSwipe и дописать сюда",
       {к: стрелки.count(к) for к in sorted(set(стрелки))},
       {"": 4, "dpStep": 2, "fbMonthStep": 8, "pyrMonth": 2, "sfyMonth": 2})
    for откуда, привязка in ЖЕСТ.items():
        eq(f"А2 жест: {откуда}", src.count(привязка), 1)
    eq("А3 календарь «Доп. РП+», «Депозитов» и прочих форм книги — полосы ap-month и rp-month только эти",
       (len(re.findall(r'class="ap-month"', src)), len(re.findall(r'class="rp-month"', src))), (1, 1))
    тело = _функция(src, "fbMonthSwipe")
    eq("А4 жест общий, своей копии нет", ("daySwipe(bar," in тело, "_heroFlip(d, bar).then(() => go(-d))" in тело, "touch" in тело), (True, True, False))
    eq("А5 вертикальная прокрутка с полосы остаётся за страницей", "[data-month-bar]{position:relative;touch-action:pan-y}" in src, True)
    eq("А6 запертая стрелка не съедает касание", "[data-month-bar]>button:disabled{pointer-events:none}" in src, True)
    маска = re.search(r"\.mon-wait button\{pointer-events:none\}\n\.mon-wait \[data-month-bar\]>button:not\(:disabled\)\{pointer-events:auto\}", src)
    eq("А7 пока книга едет, жива только полоса", bool(маска), True)


def поведение(o, eq):
    в = lambda m, **k: {"месяц": {"2026-12": "Декабрь 2026", "2026-11": "Ноябрь 2026", "2026-10": "Октябрь 2026"}[m], "FB": m, "число": "числа " + m,
                        "закрыто": False, "стрелки": ["жива", "заперта" if m == "2026-12" else "жива"], "где": 0, **k}
    без = lambda x: {k: v for k, v in x.items() if k != "подпись"}
    дек, ноя, окт = в("2026-12"), в("2026-11"), в("2026-10")
    for что in ("сейф", "зарплаты", "ap", "rpo", "rpo_на_месте"):
        x = o[что]; Б = f"Б {что}: "
        eq(Б + "полоса идёт за пальцем, страница под ней не едет, надпись прежняя", (x["порог"], x["за_пальцем"]), (0, [90, 1, True, "Декабрь 2026"]))
        eq(Б + "отпустил — улетает вправо ещё со старым месяцем", x["улетает"], [436, "Декабрь 2026", True])
        eq(Б + "с края возвращается уже новый", x["на_краю"], ["Ноябрь 2026", 0, True])
        eq(Б + "вправо — месяц назад, числа его", без(x["назад"]), ноя)
        eq(Б + "полоса та же, следов жеста нет, отдача одна", (x["тот_же"], x["класс"], x["отдача"]), (True, False, 1))
        eq(Б + "влево — вперёд", без(x["вперёд"]), дек)
        eq(Б + "дальше текущего хода нет: упор и на место", (x["упор"], без(x["дальше_нет"])), (-40, дек))
        eq(Б + "коротко, вверх-вниз, наискось, двумя пальцами — месяц тот же", (без(x["коротко"]), без(x["вниз"][0]), x["вниз"][1], x["наискось"], x["двумя"]), (дек, дек, 0, "Декабрь 2026", "Декабрь 2026"))
        eq(Б + "два взмаха — два месяца", без(x["дважды"]), окт)
        eq(Б + "после всех перерисовок жест на полосе один", x["слушателей"], 1)
        eq(Б + "подсказок нет", x["подсказки"], [])
        if что not in ("сейф", "зарплаты"):
            eq(Б + "месяц и в шапке", (x["назад"]["подпись"], x["вперёд"]["подпись"], x["дважды"]["подпись"]), ("Ноябрь 2026", "Декабрь 2026", "Октябрь 2026"))
    едет = в("2026-11", число="числа 2026-12", закрыто=True)
    for что in ("ap", "rpo"):
        x = o["стрелка_" + что]
        eq(f"В стрелка {что}: сразу новый месяц, числа прежнего закрыты", (x["едет"], x["карточка"]), ({**едет, "подпись": "Ноябрь 2026"}, [None]))
        eq(f"В стрелка {что}: книга пришла — числа нового", x["пришла"], {**ноя, "подпись": "Ноябрь 2026"})
        x = o["отказ_" + что]
        eq(f"В не пришла {что}: пока едет", x["едет"], {**едет, "подпись": "Ноябрь 2026"})
        eq(f"В не пришла {что}: назад прежний месяц со своими числами", (x["вернулся"], x["подсказки"], x["карточка"]), ({**дек, "подпись": "Декабрь 2026"}, ["Не удалось загрузить"], [None, "2026-12"]))
        eq(f"В не пришла {что}: ещё раз — листается", без(x["ещё_раз"]), ноя)
        eq(f"В не пришла {что}: возвращается тот месяц, чьи числа на экране, а не первый", x["с_ноября"], {**ноя, "подпись": "Ноябрь 2026"})
    x = o["отказ_и_пусто"]
    eq("В не пришла, а прежней книги в памяти уже нет — спросили и её", (x["вернулся"], без(x["итог"]), x["в_памяти"]), ("Декабрь 2026", дек, True))
    x = o["в_памяти"]
    eq("В книга в памяти: чисел не закрываем, в сеть не ходим", (x["прилетает"], x["запросов"], без(x["итог"]), x["класс"]), (["Ноябрь 2026", 0, True, False], 0, ноя, False))
    x = o["долетает"]
    eq("Б книга пришла, пока полоса прилетает, — долетает с того же места", (x["следы"], x["узел"], x["летит"], без(x["итог"])), (["translateX(-120px)", ""], True, True, ноя))
    for что in ("ap", "rpo", "rpo_на_месте"):
        x = o["посреди_" + что]
        eq(f"Б {что}: страница перерисовалась посреди жеста — палец ведёт ту же полосу", (x["под_пальцем"], x["дальше"], без(x["итог"])), ([60, True], 75, ноя))
    ещё = в("2026-10", число="числа 2026-12", закрыто=True)
    eq("В листнули дальше, пока ехала первая: её книга ничего не рисует", (без(o["обогнал"]["первая_пришла"]), без(o["обогнал"]["итог"])), (ещё, окт))
    eq("В и её отказ месяц не возвращает", (без(o["чужой_отказ"]["посреди"]), без(o["чужой_отказ"]["итог"])), (ещё, окт))
    eq("В ушли на страницу без месяца, пока ехала: ничего не закрыто", o["ушли"], {"было": True, "закрыто": False, "число": "без месяца"})
    eq("В на странице без полосы ждать нечего", o["не_дошли"], {"закрыто": False, "подсказки": ["Не удалось загрузить"]})
    eq("В «История переводов» ждёт и падает по-своему", o["переводы"], {"едет": ["Ноябрь 2026", False], "сбой": ["2026-11", "2026-11"]})


ПОРЧИ = [
    ("«Сейф» без жеста — как до 27 дек", "  fbMonthSwipe(document.getElementById('sfMonthBar'), sfyMonth);", "  //"),
    ("страницы внутри «Сейфа» и «РП−» без жеста", "  fbMonthSwipe(bar, fbMonthStep);\n", ""),
    ("«Зарплаты» без жеста", "function pyrMonthSwipe(bar){ fbMonthSwipe(bar, pyrMonth); }", "function pyrMonthSwipe(bar){}"),
    ("жест листает в другую сторону", "_heroFlip(d, bar).then(() => go(-d));", "_heroFlip(d, bar).then(() => go(d));"),
    ("полоса улетает не туда, куда вели", "_heroFlip(d, bar).then(() => go(-d));", "_heroFlip(-d, bar).then(() => go(-d));"),
    ("надпись меняется сразу, под пальцем", "_heroFlip(d, bar).then(() => go(-d));", "go(-d); _heroFlip(d, bar);"),
    ("вперёд текущего есть ход", "  daySwipe(bar, {день: () => (FB.month || fbMonthNow()) >= fbMonthNow() ? 0 : 1, шаг: d => {", "  daySwipe(bar, {день: () => 1, шаг: d => {"),
    ("жест вешается при каждой перерисовке", "  if(!bar || bar._swipe) return;\n  bar._swipe = true;\n  daySwipe(bar,", "  if(!bar) return;\n  daySwipe(bar,"),
    ("после перерисовки полоса новая", "    bar.replaceWith(old); bar = old;\n", "    bar = bar;\n"),
    ("полоса прежняя, а месяц на ней старый", "    bar.dataset.monthBar = m; fbMonthSay(bar, m);\n", "    bar.dataset.monthBar = m;\n"),
    ("полоса не помнит, чьи числа на экране", "    bar.dataset.monthBar = m; fbMonthSay(bar, m);\n", "    fbMonthSay(bar, m);\n"),
    ("долетает не с того места", "translateX(${held.x}px)", "translateX(0px)"),
    ("apMount не держит полосу", "held = fbMonthHeld(sc);\n", "held = null;\n"),
    ("rpoMount не держит полосу", "  const held = fbMonthHeld(body);\n  body.innerHTML = content;\n  fbMonthBind(body, held);\n  rpoDock(dock, dockCls);\n  RPO.key", "  const held = null;\n  body.innerHTML = content;\n  fbMonthBind(body, held);\n  rpoDock(dock, dockCls);\n  RPO.key"),
    ("rpoPaint не держит полосу", "  const held = fbMonthHeld(body);\n  body.innerHTML = content;\n  fbMonthBind(body, held);\n  rpoDock(dock, dockCls);\n}", "  const held = null;\n  body.innerHTML = content;\n  fbMonthBind(body, held);\n  rpoDock(dock, dockCls);\n}"),
    ("новый месяц над числами прежнего", "  bar.closest('#apRoot, #ambar-rp-design').classList.add('mon-wait');\n", ""),
    ("пока едет, на полосе старый месяц", "  fbMonthSay(bar, m); _setText('accSub', fbMonthT(m));\n  bar.closest('#apRoot, #ambar-rp-design').classList.add('mon-wait');", "  bar.closest('#apRoot, #ambar-rp-design').classList.add('mon-wait');"),
    ("закрыто и после того, как книга пришла", "if(shell) shell.classList.remove('mon-wait');", ""),
    ("не пришла — остаётся новый месяц", " else fbMonthBack(); }\n", " }\n"),
    ("не пришла — вернулась надпись, а не месяц", "  FB.month = m;\n  fbMonthSay(bar, m); _setText('accSub', fbMonthT(m));\n  bar.closest('#apRoot, #ambar-rp-design').classList.remove('mon-wait');", "  fbMonthSay(bar, m); _setText('accSub', fbMonthT(m));\n  bar.closest('#apRoot, #ambar-rp-design').classList.remove('mon-wait');"),
    ("не пришла — полоски остались", "  bar.closest('#apRoot, #ambar-rp-design').classList.remove('mon-wait');\n", ""),
    ("не пришла — карточка «Финансы» так и ждёт", "  if(document.getElementById('finBook')) fbHubPaint(fbBook(m));\n  if(!fbBook(m))", "  if(!fbBook(m))"),
    ("прежней книги нет — не спросили", "  if(!fbBook(m)) fbLoad(m).then(() => { if(FB.month === m) fbRepaint(); }).catch(() => {});\n}", "}"),
    ("чужой отказ возвращает месяц", "    if(FB.month === m){ if(FB.mvHist)", "    { if(FB.mvHist)"),
    ("стрелка вперёд жива у текущего", "  bar.lastElementChild.disabled = m >= fbMonthNow();\n", "  bar.lastElementChild.disabled = false;\n"),
    ("новая полоса со стрелками и без жеста", "function apEmpty(", "const _x = `<div class=\"zz\"><button type=\"button\" onclick=\"fbMonthStep(-1)\"></button></div>`;\nfunction apEmpty("),
]


def прогон(src, тихо=False):
    провалы, eq = сверка(тихо)
    разметка(src, eq)
    o, ошибка = исполнить(src)
    if ошибка:
        eq("Б0 страница исполнилась", ошибка, "")
        return провалы, False
    поведение(o, eq)
    return провалы, True


def main():
    src = open(СТРАНИЦА, encoding="utf-8").read()
    провалы, _ = прогон(src)
    if провалы:
        print(f"\nПРОВАЛЫ ({len(провалы)}): {провалы}")
        return 1
    print("── Г. чуткость: нарочно испорченная страница ─────────────────────")
    for имя, было, _ in ПОРЧИ:
        assert src.count(было) == 1, (имя, src.count(было))
    with ThreadPoolExecutor(6) as ex:
        вышло = list(ex.map(lambda п: прогон(src.replace(п[1], п[2]), True), ПОРЧИ))
    не_пойманы = []
    for (имя, _, _), (провалы, целая) in zip(ПОРЧИ, вышло):
        поймана = bool(провалы) and целая
        print(("  ok  " if поймана else "  FAIL") + f" {имя}: " + (f"пунктов {len(провалы)}" if целая else "страница не исполнилась"))
        if not поймана:
            не_пойманы.append(имя)
    if не_пойманы:
        print(f"\nНЕ ПОЙМАНЫ ({len(не_пойманы)}): {не_пойманы}")
        return 1
    print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов, порч {len(ПОРЧИ)}, все пойманы")
    return 0


if __name__ == "__main__":
    sys.exit(main())
