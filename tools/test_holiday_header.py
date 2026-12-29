# -*- coding: utf-8 -*-
"""Новогоднее оформление шапки клиента (index-6.html): ветви, шарики, частицы вокруг логотипа и снежинка-переключатель.

Код эффекта — пакет владельца AMBAR-Holiday-Only (29 дек 2026), в шапку он вставлен с отличиями под нашу страницу.
Что держится — на настоящей разметке шапки и настоящих функциях страницы, в node:
  А  место: снежинка сразу перед флагом, правая группа и сам флаг не тронуты, второго переключателя не бывает;
  Б  выбор: первый раз включено, выбор переживает повторный вход, без памяти телефона всё работает;
  В  язык: подпись переключателя за языком страницы; ни язык, ни нажатие рисунок заново не собирают;
  Г  место сверху: телеграм не на весь экран — ни рисунка, ни снежинки, шапка прежняя; появилось место — появились;
  Д  шарики, искры и частицы круглы при любой ширине, на 440 px — ровно как в пакете;
  Е  движение: в фоне, за экраном, в других разделах и под игрой стоит; ветви лежат отдельно от подвижного;
  Ж  снятие возвращает шапку точь-в-точь, наблюдатели отключены, поставить можно снова;
  З  срок: пусто — стоит; прошёл — не ставится, а с открытой страницы снимается само.
Порчи: каждая должна дать провал пунктом при целом сценарии (обрыв — не поимка).
Вид, касания и движение здесь не видны — их смотрели на стенде.

    python3 tools/test_holiday_header.py [--без-порч]
"""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def читать(*путь):
    with open(os.path.join(КОРЕНЬ, *путь), encoding="utf-8") as f:
        return f.read()


ПРОГОН = r"""
const vm = require('vm'), {makeDocument, El} = require(process.argv[1]);
const D = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = [];
const пункт = (имя, дали, ждём = true) => out.push([имя, JSON.stringify(дали) === JSON.stringify(ждём), дали, ждём]);
// Чего нет в малом DOM: соседи, hidden как атрибут, переменные стиля.
const P = El.prototype;
P.before = function(n){ if(n.parentElement) n.parentElement._drop(n); const p = this.parentElement; p.childNodes.splice(p.childNodes.indexOf(this), 0, n); n.parentElement = p; };
P.after = function(n){ if(n.parentElement) n.parentElement._drop(n); const p = this.parentElement; p.childNodes.splice(p.childNodes.indexOf(this) + 1, 0, n); n.parentElement = p; };
P.toggleAttribute = function(k, on){ if(on) this.attrs[k] = ''; else delete this.attrs[k]; return on; };
Object.defineProperty(P, 'hidden', {get(){ return 'hidden' in this.attrs; }, set(v){ this.toggleAttribute('hidden', !!v); }});
Object.defineProperty(P, 'style', {get(){ return this._st; }, set(v){ this._st = Object.assign(v, {setProperty(k, x){ this[k] = x; }}); }});

function страница({ширина = 440, сверху = 100, язык = 'ru', память = {}, нетПамяти = false, срок = null, сейчас = Date.UTC(2026, 11, 29, 12)} = {}){
  const document = makeDocument(), набл = [], слуш = [], таймеры = [], S = {ширина, сверху, сейчас, вибраций: 0, смен: 0};
  document.body.innerHTML = D.шапка;
  document.addEventListener = (t, f) => слуш.push([t, f]);
  document.removeEventListener = (t, f) => { const i = слуш.findIndex(x => x[0] === t && x[1] === f); if(i >= 0) слуш.splice(i, 1); };
  const pg = document.getElementById('pg-catalog'), header = pg.firstElementChild, flag = document.getElementById('lbtn');
  const left = flag.parentElement, row = left.parentElement;
  header.getBoundingClientRect = () => ({top: 0, left: 0, width: S.ширина, height: 152 + S.сверху});
  flag.getBoundingClientRect = () => ({top: 18 + S.сверху, left: 103, width: 30, height: 30});
  Object.defineProperty(row, 'clientWidth', {get: () => S.ширина});
  const Набл = вид => class { constructor(cb){ this.cb = cb; this.вид = вид; this.цели = []; this.жив = true; набл.push(this); }
    observe(e){ this.цели.push(e); } disconnect(){ this.жив = false; } };
  const ctx = {document, console: {warn(){}}, Math, JSON, String, Infinity,
    Date: {now: () => S.сейчас, parse: Date.parse}, setTimeout: (f, t) => таймеры.push([f, t]),
    ResizeObserver: Набл('размер'), IntersectionObserver: Набл('видно'), MutationObserver: Набл('правка'),
    localStorage: нетПамяти ? {getItem(){ throw new Error('нет'); }, setItem(){ throw new Error('нет'); }}
      : {getItem: k => k in память ? память[k] : null, setItem: (k, v) => { память[k] = String(v); }},
    el: id => document.getElementById(id), haptic: {select(){ S.вибраций++; }}, flipLang(){ S.смен++; }};
  vm.createContext(ctx);
  vm.runInContext('var lang=' + JSON.stringify(язык) + ';' + D.модуль + '\n'
    + (срок === null ? D.срок : D.срок.replace(/const HOLIDAY_UNTIL='[^']*'/, "const HOLIDAY_UNTIL='" + срок + "'")), ctx);
  const зови = вид => набл.filter(o => o.вид === вид && o.жив);
  Object.defineProperties(S, {кн: {get: () => header.querySelector('.am26-switch')}, слой: {get: () => header.querySelector('.ambSeason26')}, рис: {get: () => header.querySelector('.am26-art')}});
  return Object.assign(S, {document, header, flag, left, row, right: header.querySelector('.hdr-right'), память, набл, слуш, таймеры,
    ставь: () => vm.runInContext('syncHoliday()', ctx), сними: () => vm.runInContext('_holiday.destroy();_holiday=null', ctx), стоит: () => vm.runInContext('!!_holiday', ctx),
    замер(){ зови('размер').forEach(o => o.cb([])); }, язык(l){ vm.runInContext('lang=' + JSON.stringify(l), ctx); зови('правка').forEach(o => o.cb([])); },
    видно(v){ зови('видно').forEach(o => o.cb([{isIntersecting: v}])); }, фон(v){ document.hidden = v; слуш.slice().forEach(([t, f]) => t === 'visibilitychange' && f()); }});
}
const чисто = s => s.replace(/ class=""/g, '');
const имена = g => g.children.map(e => e.id || e.className);
const живо = f => { try{ f(); return true; }catch(e){ return false; } };
const сцена = (имя, f) => { try{ f(); }catch(e){ out.push([имя + ': сценарий дошёл до конца', false, String(e && e.message || e), 'без сбоя']); } };

сцена('место', () => {
  const s = страница(), справа = чисто(s.right.outerHTML), флаг = чисто(s.flag.outerHTML), былоСправа = [...s.right.children];
  пункт('А флаг и корзина — в двух группах одной строки шапки', s.right.parentElement === s.row && s.header.contains(s.row));
  s.ставь();
  пункт('А порядок слева: адрес, снежинка, флаг', имена(s.left), ['hdr-addr-btn', 'am26-switch', 'lbtn']);
  пункт('А справа те же корзина, поддержка, колокольчик', s.right.children.every((e, i) => e === былоСправа[i]) && чисто(s.right.outerHTML).replace(' am26-right', '') === справа);
  пункт('А флаг тот же, со своим нажатием', чисто(s.flag.outerHTML).replace(' am26-lang', ''), флаг);
  пункт('А рисунок касаний не берёт и читалке не виден', s.рис.getAttribute('aria-hidden'), 'true');
  s.ставь(); s.ставь();
  пункт('А повторный вызов второго не ставит', [s.header.querySelectorAll('.am26-switch').length, s.header.querySelectorAll('.ambSeason26').length], [1, 1]);
});
сцена('выбор', () => {
  const s = страница(); s.ставь();
  пункт('Б первый раз включено, в памяти ещё пусто', [s.кн.getAttribute('aria-checked'), s.слой.dataset.enabled, Object.keys(s.память)], ['true', '1', []]);
  let дальше = 0; s.кн.fire('click', {stopPropagation(){ дальше++; }});
  пункт('Б нажали — выключено и записано', [s.кн.getAttribute('aria-checked'), s.слой.dataset.enabled, s.память], ['false', '0', {ambar_holiday_2026: '0'}]);
  пункт('Б нажатие не идёт дальше в шапку, вибрация одна, язык не тронут', [дальше, s.вибраций, s.смен], [1, 1, 0]);
  const t = страница({память: s.память}); t.ставь();
  пункт('Б повторный вход: выключено, снежинка на месте', [t.кн.getAttribute('aria-checked'), t.слой.dataset.enabled, t.кн.hidden], ['false', '0', false]);
  t.кн.click();
  пункт('Б включили — записано', [t.кн.getAttribute('aria-checked'), t.память], ['true', {ambar_holiday_2026: '1'}]);
});
сцена('память недоступна', () => {
  const s = страница({нетПамяти: true}), встал = живо(s.ставь);
  пункт('Б без памяти телефона оформление ставится и включено', встал && s.кн.getAttribute('aria-checked'), 'true');
  пункт('Б без памяти телефона переключатель работает', встал && живо(() => s.кн.click()) && s.кн.getAttribute('aria-checked'), 'false');
});
сцена('язык', () => {
  const s = страница(); s.ставь(); const рис = s.рис.firstElementChild, было = s.кн.getAttribute('aria-label');
  s.язык('en'); const en = s.кн.getAttribute('aria-label'); s.язык('ru');
  пункт('В подпись за языком страницы', [было, en, s.кн.getAttribute('aria-label')], ['Новогоднее оформление', 'Holiday decorations', 'Новогоднее оформление']);
  s.кн.click(); s.кн.click(); s.замер();
  пункт('В язык, нажатия и замер рисунок заново не собирают', s.рис.firstElementChild === рис);
  s.кн.click(); s.язык('en');
  пункт('В смена языка выбор оформления не меняет', s.кн.getAttribute('aria-checked'), 'false');
});
сцена('место сверху', () => {
  const s = страница({сверху: 0}), было = чисто(s.header.outerHTML); s.ставь();
  const след = () => чисто(s.header.outerHTML).replace(s.кн.outerHTML, '').replace(s.слой.outerHTML, '').replace(' am26-lang', '');
  пункт('Г места сверху нет — снежинки и рисунка нет', [s.кн.hidden, s.слой.hidden], [true, true]);
  пункт('Г места сверху нет — остальная шапка прежняя', след() === было);
  s.сверху = 66; s.замер();
  пункт('Г телефон без выреза (66 pt) — оформление есть', [s.кн.hidden, s.слой.hidden, s.слой._st['--artH'], s.row.classList.contains('am26-row')], [false, false, '69px', true]);
  s.сверху = 100; s.замер();
  пункт('Г телефон владельца (100 pt) — рисунок 103 px', s.слой._st['--artH'], '103px');
  s.сверху = 0; s.замер();
  пункт('Г место пропало — шапка снова прежняя', [s.кн.hidden, s.слой.hidden, след() === было], [true, true, true]);
});
сцена('круглое', () => {
  const вид = (ширина, сверху) => { const s = страница({ширина, сверху}); s.ставь();
    if(s.слой.hidden) return {части: [], подвески: []};
    const x = ширина / 440, y = parseFloat(s.слой._st['--artH']) / 100, f = s.рис.querySelectorAll('.am26-flake'), g = s.рис.querySelectorAll('.am26-pendant,.am26-glint');
    const сж = e => +(/scale\(([\d.]+),1\)/.exec(e.parentElement.getAttribute('transform')) || [0, 1])[1];
    return {части: f.map(e => e.getAttribute('rx') * x / (e.getAttribute('ry') * y)), подвески: g.map(e => сж(e) * x / y), k: сж(g[0]), rx: f[0].getAttribute('rx'), ry: f[0].getAttribute('ry')}; };
  const своё = вид(440, 100), мера = 100 / 103, ровно = v => v.length > 0 && v.every(q => Math.abs(q / мера - 1) < .011);
  пункт('Д 440 px — ровно как в пакете', [своё.k, своё.rx === своё.ry], [1, true]);
  for(const [w, t] of [[440, 100], [390, 100], [375, 66], [320, 100], [820, 100]]){ const v = вид(w, t);
    пункт(`Д ${w} px, сверху ${t}: частицы и шарики той же округлости`, [ровно(v.части), ровно(v.подвески), v.части.length, v.подвески.length], [true, true, 36, 10]); }
  const s = страница(); s.ставь(); s.ширина = 390; s.замер();
  пункт('Д ширина сменилась на открытой странице — шарики снова круглые', /scale\(1\.128/.test(s.рис.innerHTML));
});
сцена('движение', () => {
  const s = страница(); s.ставь(); const стоит = () => s.слой.hasAttribute('data-paused');
  const сразу = стоит(); s.фон(true); const фон = стоит(); s.фон(false); const вернулись = стоит(); s.видно(false); const за = стоит(); s.видно(true);
  пункт('Е движется на виду, стоит в фоне и за экраном', [сразу, фон, вернулись, за, стоит()], [false, true, false, true, false]);
  const [ветви, живое] = s.рис.children, под = '.am26-flake,.am26-pendant,.am26-glint';
  пункт('Е ветви — отдельной картинкой, подвижное — второй', [s.рис.children.length, ветви.querySelectorAll(под).length, живое ? живое.querySelectorAll(под).length : 0], [2, 0, 46]);
});
сцена('снятие', () => {
  const s = страница(), было = чисто(s.header.outerHTML); s.ставь(); const живых = s.набл.filter(o => o.жив).length; s.сними();
  пункт('Ж снятие возвращает шапку точь-в-точь', чисто(s.header.outerHTML) === было);
  пункт('Ж наблюдатели и слушатель сняты', [живых, s.набл.filter(o => o.жив).length, s.слуш.length], [3, 0, 0]);
  s.ставь(); пункт('Ж после снятия ставится снова', имена(s.left), ['hdr-addr-btn', 'am26-switch', 'lbtn']);
});
сцена('срок', () => {
  const дата = '2027-01-15T06:00:00+04:00', T = Date.parse(дата), сутки = 864e5;
  const пусто = страница({срок: ''}); пусто.ставь();
  пункт('З срок не назван — стоит, таймеров нет', [пусто.стоит(), пусто.таймеры.length], [true, 0]);
  const после = страница({срок: дата, сейчас: T}); после.ставь();
  пункт('З срок прошёл — не ставится, шапка без следа', [после.стоит(), !!после.кн, !!после.слой], [false, false, false]);
  const до = страница({срок: дата, сейчас: T - 3 * сутки}), было = чисто(до.header.outerHTML); до.ставь();
  const стоял = до.стоит(), через = до.таймеры.map(t => Math.round(t[1] / сутки)); до.сейчас = T + 50; до.таймеры.forEach(t => t[0]());
  пункт('З на открытой странице снимается само в срок', [стоял, через, до.стоит(), чисто(до.header.outerHTML) === было], [true, [3], false, true]);
  const далеко = страница({срок: дата, сейчас: T - 60 * сутки}); далеко.ставь();
  пункт('З далёкий срок: стоит, а таймера длиннее предела браузера нет', [далеко.стоит(), далеко.таймеры.filter(t => !(t[1] < 2 ** 31)).length], [true, 0]);
});
process.stdout.write(JSON.stringify(out));
"""


def _между(т, а, б, что):
    i = т.find(а)
    j = т.find(б, i + len(а)) if i >= 0 else -1
    if i < 0 or j < 0:
        raise RuntimeError(f"на странице не нашлось: {что}")
    return т[i:j]


def части(т):
    return {"шапка": _между(т, '<div id="pg-catalog"', '<div id="pg-', "страница каталога"), "модуль": _между(т, "function mountAmbarHoliday(", "</script>", "модуль оформления"),
            "срок": _между(т, "const HOLIDAY_UNTIL=", "\n}\n", "срок оформления") + "\n}\n"}


def проверить(т):
    r = subprocess.run(["node", "-e", ПРОГОН, "--", os.path.join(КОРЕНЬ, "tools", "mini_dom.js")], input=json.dumps(части(т)),
                       capture_output=True, text=True, timeout=60)
    if r.returncode or not r.stdout:
        raise RuntimeError((r.stderr or "пусто")[-400:])
    п = [tuple(x) for x in json.loads(r.stdout)]

    def пункт(имя, дали, ждём=True):
        п.append((имя, дали == ждём, дали, ждём))
    стили = _между(т, "/* ── Новогоднее оформление шапки", "/* ── конец новогоднего оформления ── */", "стили оформления")
    пункт("А модуль на странице один и ставится в одном месте", (т.count("function mountAmbarHoliday("), т.count("mountAmbarHoliday({")), (1, 2))
    пункт("А в других приложениях оформления нет", [x for x in ("operator", "owner", "driver") if "am26" in читать(x, "index.html")], [])
    классы = set(re.findall(r"am26-(?:row|left|right|compact|switch|art|flake|pendant|glint|track|lang)\b", части(т)["модуль"]))
    пункт("А все классы модуля описаны в стилях", sorted(к for к in классы if "." + к not in стили and к != "am26-lang"), [])
    пункт("Г спрятанная снежинка действительно спрятана", ".am26-row .am26-switch[hidden]{display:none}" in стили)
    правило = next((s for s in стили.split("}") if "animation-play-state:paused" in s and ".page.hidden" in s or "animation-play-state:paused" in s and ".dr-playing" in s), "")
    пункт("Е в других разделах стоит (разделы прячут классом hidden)", ".page.hidden .ambSeason26 .am26-art *" in правило and ".page.hidden{" in т)
    пункт("Е под игрой стоит (игра ставит dr-playing)", ".dr-playing .ambSeason26 .am26-art *" in правило and "document.body.classList.add('dr-playing')" in читать("delivery-run", "store.mjs"))
    пункт("Е сокращение движения: всё стоит", "prefers-reduced-motion:reduce" in стили and "animation:none!important" in стили)
    срок = re.search(r"const HOLIDAY_UNTIL='([^']*)'", т).group(1)
    пункт("З срок пуст или назван целиком, с поясом", bool(срок == "" or re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d)?[+-]\d\d:\d\d", срок)))
    запуск = т[т.index("// ── BOOT ──"):]
    пункт("З сбой оформления запуск страницы не останавливает", bool(re.search(r"try\{\s*syncHoliday\(\);\s*\}\s*catch", запуск)))
    return п


ОБРЫВ = ": сценарий дошёл до конца"
ПОРЧИ = (
    ("снежинка за флагом", "flag.before(button);", "flag.after(button);"),
    ("второй вызов ставит вторую", " if(header.__am26)return header.__am26;\n", "", "  if(_holiday)return;\n", ""),
    ("первый раз выключено", "cached!=='0'", "cached==='1'"),
    ("выбор не записывается", "try{localStorage.setItem(key,enabled?'1':'0')}catch{}", ""),
    ("выбор записывается наоборот", "setItem(key,enabled?'1':'0')", "setItem(key,enabled?'0':'1')"),
    ("ключ другой, чем читают", "try{cached=localStorage.getItem(key)}catch{}", "try{cached=localStorage.getItem('ambar.holiday')}catch{}"),
    ("без памяти телефона падает", "try{cached=localStorage.getItem(key)}catch{}", "cached=localStorage.getItem(key);"),
    ("нажатие идёт дальше в шапку", "button.addEventListener('click',e=>{\n  e.stopPropagation();\n", "button.addEventListener('click',e=>{\n"),
    ("нажатие без вибрации", ",onToggle:()=>haptic.select()", ""),
    ("подпись только по-русски", "/^en/i.test(lang()||'')?'Holiday decorations':'Новогоднее оформление'", "'Новогоднее оформление'"),
    ("язык запомнен при запуске", "lang:()=>lang,key", "lang:(l=>()=>l)(lang),key"),
    ("за языком не следит", " changes.observe(flag,{childList:true,", " if(0)changes.observe(flag,{childList:true,", "new MutationObserver(layout)", "new MutationObserver(()=>{})"),
    ("рисунок собирается на каждый замер", "if(!(Math.abs(k-drawn)<.01))ornaments(drawn=k);", "ornaments(drawn=k);"),
    ("рисунок собран раз и навсегда", "if(!(Math.abs(k-drawn)<.01))ornaments(drawn=k);", "if(!drawn)ornaments(drawn=k);"),
    ("рисуется и без места", "const fits=artH>=60;", "const fits=true;"),
    ("телефон без выреза остался без оформления", "const fits=artH>=60;", "const fits=artH>=90;"),
    ("без места прячется только рисунок", "layer.hidden=button.hidden=!fits;", "layer.hidden=!fits;"),
    ("без места остаются поля строки", "row.classList.toggle('am26-row',fits);", "row.classList.add('am26-row');"),
    ("спрятанная снежинка видна", ".am26-row .am26-switch[hidden]{display:none}\n", ""),
    ("шарики яйцом", "',0) scale('+k+',1)\"><g class=\"am26-pendant\">", "',0)\"><g class=\"am26-pendant\">"),
    ("искры сплюснуты", "') scale('+k+',1)\"><path class=\"am26-glint\"", "')\"><path class=\"am26-glint\""),
    ("частицы сплюснуты", "rx=\"'+n*k+'\"", "rx=\"'+n+'\""),
    ("на 440 не как в пакете", "k=artH*440/103/width", "k=artH*440/100/width"),
    ("ветви вместе с частицами", "'</g></svg>'+svg+defs+", "'</g>'+defs+"),
    ("в фоне движется", "document.hidden||!visible", "!visible"),
    ("за экраном движется", "document.hidden||!visible", "document.hidden"),
    ("в корзине под ней движется", ".page.hidden .ambSeason26 .am26-art *,", ""),
    ("под игрой движется", ",.dr-playing .ambSeason26 .am26-art *{", "{"),
    ("снятие оставляет рисунок", "button.remove();layer.remove();", "button.remove();"),
    ("снятие оставляет поля строки", "  right.classList.remove('am26-right');\n", ""),
    ("снятие оставляет наблюдателя", "observer.disconnect();io?.disconnect();", "io?.disconnect();"),
    ("снятие оставляет слушатель", "  document.removeEventListener('visibilitychange',pause);\n", ""),
    ("прошедший срок ставит", "if(!(left>0)){", "if(left===1){"),
    ("открытую страницу срок не снимает", "if(left<2**31)setTimeout(syncHoliday,left+50);", ""),
    ("далёкий срок — таймер сверх предела", "if(left<2**31)setTimeout(", "if(HOLIDAY_UNTIL)setTimeout("),
    ("срок без пояса", "const HOLIDAY_UNTIL='", "const HOLIDAY_UNTIL='2027-01-15"),
    ("сбой оформления роняет запуск", "try{syncHoliday();}catch(e){console.warn('holiday',e);}", "syncHoliday();"),
)


def испортить(т, пары):
    for было, стало in zip(пары[::2], пары[1::2]):
        if т.count(было) != 1:
            raise RuntimeError(f"место порчи встречается {т.count(было)} раз: {было[:70]}")
        т = т.replace(было, стало)
    return т


def main():
    т, плохо = читать("index-6.html"), 0
    пункты = проверить(т)
    for имя, ok, дали, ждём in пункты:
        if not ok:
            print(f"  ПРОВАЛ {имя}: {str(дали)[:300]} ≠ {str(ждём)[:300]}")
            плохо += 1
    print(f"  пунктов {len(пункты)}, провалов {плохо}")
    порчи = () if "--без-порч" in sys.argv else ПОРЧИ

    def одна(п):
        try:
            упали = [x for x, ok, _, _ in проверить(испортить(т, п[1:])) if not ok]
            обрыв = [x for x in упали if x.endswith(ОБРЫВ)]
            return п[0], упали, обрыв[0] if обрыв else None
        except Exception as e:                                      # noqa: BLE001
            return п[0], [], str(e)[-200:]
    with ThreadPoolExecutor(4) as x:
        for имя, упали, сбой in x.map(одна, порчи):
            if сбой or not упали:
                print(f"  ПРОВАЛ порча «{имя}» " + (f"оборвала прогон — это не поимка: {сбой}" if сбой else "не поймана"))
                плохо += 1
            else:
                print(f"  ok   порча «{имя}» поймана ({len(упали)}): {упали[0][:110]}")
    print()
    if плохо:
        print(f"ПРОВАЛОВ: {плохо}")
        return 1
    print(f"ВСЁ ВЕРНО — пунктов {len(пункты)}, порч поймано {len(порчи)} из {len(ПОРЧИ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
