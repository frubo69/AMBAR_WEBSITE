"""Список свободных машин перед открытием смены (владелец, 1 янв 2027: «почему / я же назначил
за ним сейчас … и он сдал пробег только что по ней» — поверх открытой смены у водителя стояло
«За вами машина не закреплена — выберите свободную»).

Что было. Список открывался ПОД экраном «Смена не открыта»: шторка — слой 90, экран — 95.
Нажатие «Принять машину» выглядело пустым. Машину назначили, водитель её принял, открыл смену —
экран ушёл, и всплыл старый список.

  А. Слои: список выше экрана смены, но ниже камеры и экрана пробега.
  Б. Страница — настоящие odoStart / odoPick / odoTake / shLoad / shPaint под node, ответы
     сервера по команде: своей машины нет — список открыт и стоит, пока её нет; машину дали —
     закрылся сам, дальше сразу камера; приём прошёл и смена открыта — закрыт; последнюю
     свободную забрали — закрыт; на вкладке «Смена» — так же; выбрал сам — камера на неё.
  В. Порчи: каждую обязан поймать пункт, дойдя до конца сценария.

    python3 tools/test_car_pick.py [--без-порч]
"""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "driver", "index.html")
FAIL, ВСЕГО = [], [0]


def eq(имя, дали, ждём):
    ВСЕГО[0] += 1
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


УЗЕЛ = r"""
const fs = require('fs'), src = fs.readFileSync(process.argv[2], 'utf8');
const need = (re, что) => { const m = src.match(re);
  if(!m){ console.log(JSON.stringify({нет: что})); process.exit(0); } return m[0]; };
const fn = имя => need(new RegExp('\\n(?:async )?function ' + имя + '\\([\\s\\S]*?\\n\\}\\n'), имя);
function el(id){
  let html = ''; const s = new Set();
  return {id, style: {}, disabled: false, hidden: false, onclick: null,
    get innerHTML(){ return html; }, set innerHTML(v){ html = String(v); },
    get textContent(){ return html.replace(/<[^>]*>/g, ''); }, set textContent(v){ html = String(v); },
    classList: {add: (...c) => c.forEach(x => s.add(x)), remove: (...c) => c.forEach(x => s.delete(x)), contains: c => s.has(c),
      toggle: (c, on) => { (on === undefined ? !s.has(c) : on) ? s.add(c) : s.delete(c); }}};
}
const DOM = {};
['shScr', 'shT', 'shS', 'shIco', 'shList', 'shGo', 'shAlt', 'shMore', 'tbShIc', 'odoCars', 'odoCarsList'].forEach(i => { DOM[i] = el(i); });
const document = {getElementById: i => DOM[i] || null, body: {style: {}}};
let СЕРВЕР = {}; const КАМЕРА = [], СКАЗАНО = [];
const drvApi = {drvFetch: async path => JSON.parse(JSON.stringify(СЕРВЕР[path.replace('/api/driver/', '')]))};
const S = new Function('document', 'drvApi', 'toast', 'carOpen', `
  let SH = null, TAB = 'orders', PANIC = false, ODO = {};
  const tg = {HapticFeedback: {selectionChanged(){}}};
  const render = () => {}, expPulse = () => {}, isGone = () => false, isLockOut = () => false, drvChat = () => {}, shsOpen = () => {}, shOpen = () => {};
  ${[need(/const ICO = \{[\s\S]*?\n\};/, 'ICO'), need(/const SH_ICO = \{[\s\S]*?\n\};/, 'SH_ICO'), need(/const TUT_ICO = \{[\s\S]*?\n\};/, 'TUT_ICO'),
     need(/const LOCK_ICO = \{[\s\S]*?\n\};/, 'LOCK_ICO'), need(/const GEO_WAY = [\s\S]*?'\];/, 'GEO_WAY'), need(/const svg = [\s\S]*?;\n/, 'svg'),
     need(/const svgThin = [\s\S]*?;\n/, 'svgThin'), need(/const esc = [\s\S]*?\]\)\);\n/, 'esc'), need(/const hhmm = [\s\S]*?;\n/, 'hhmm'),
     ...['_geoWay', '_gsNum', 'odoW', 'odoLoad', 'odoStart', 'odoPick', 'odoTake', 'shLoad', 'shPaint'].map(fn)].join('\n')}
  return {shLoad, odoStart, odoTake, tab: t => { TAB = t; }, odo: () => ODO};`)(document, drvApi, t => СКАЗАНО.push(t), (k, what) => КАМЕРА.push(what));

const СМЕНА = o => ({day: '2027-01-01', working: true, opened: false, closed: false, after_close: false, district_open: true, late_hour: 18,
  geo: {ok: true, stream: true, watch_ok: true, left_min: 60}, must: [], car_need: true, car_plate: '', car_why: 'month', ...o});
const СВОЯ = {id: 'c1', plate: '11111', model: 'Своя'}, A = {id: 'c2', plate: '22222', model: 'Вторая'}, B = {id: 'c3', plate: '33333', model: 'Третья'};
const НЕТ = {shift: СМЕНА({}), car: {need: true, car: null, free: [СВОЯ, A, B], last_km: 0}};
const открыт = () => DOM.odoCars.classList.contains('show');
const замок = () => DOM.shScr.classList.contains('show');
// Дошёл до списка: машины нет, нажал «Принять машину».
const дошёл = async (tab = 'orders') => { DOM.odoCars.classList.remove('show'); S.tab(tab); СЕРВЕР = НЕТ; КАМЕРА.length = 0; await S.shLoad(); await S.odoStart(); };

(async () => {
  const R = {};
  await дошёл(); R.список = [открыт(), (DOM.odoCarsList.innerHTML.match(/<button/g) || []).length, замок(), КАМЕРА.length];
  await S.shLoad(); await S.shLoad(); R.стоит = открыт();
  СЕРВЕР = {shift: СМЕНА({car_plate: '11111', car_why: 'car'}), car: {need: true, car: СВОЯ, free: [], last_km: 500}};
  await S.shLoad(); R.дали = [открыт(), замок()];
  await S.odoStart(); R.своя = [открыт(), КАМЕРА.slice(), S.odo().car.id, S.odo().last];
  await дошёл(); СЕРВЕР = {shift: СМЕНА({car_need: false, car_plate: '11111'}), car: {}};
  await S.shLoad(); R.принял = [открыт(), замок()];
  await дошёл(); СЕРВЕР = {shift: СМЕНА({car_need: false, car_plate: '11111', opened: true}), car: {}};
  await S.shLoad(); R.смена = [открыт(), замок()];
  await дошёл(); СЕРВЕР = {shift: СМЕНА({car_need: false}), car: {}};
  await S.shLoad(); R.разобрали = открыт();
  await дошёл('shift'); const был = открыт(); СЕРВЕР = {shift: СМЕНА({car_plate: '11111'}), car: {}};
  await S.shLoad(); R.вкладка = [был, открыт()];
  await дошёл(); S.odoTake('c3', '33333'); R.выбрал = [открыт(), КАМЕРА.slice(), S.odo().car.id];
  R.сказано = СКАЗАНО;
  console.log(JSON.stringify(R));
})().catch(e => console.log(JSON.stringify({упал: String(e && e.stack || e).slice(0, 400)})));
"""


def слой(src, sel):
    """z-index правила, написанного с начала строки; нет своего — None."""
    m = re.search(r"^" + re.escape(sel) + r"\{[^}]*?z-index:\s*(\d+)", src, re.M)
    return int(m.group(1)) if m else None


def проверка(путь):
    src = open(путь, encoding="utf-8").read()
    print("А. Слои")
    список = слой(src, "#odoCars") or слой(src, ".sheet")
    смена, камера, пробег = слой(src, ".shscr"), слой(src, ".car-scr"), слой(src, ".odo")
    eq("слои нашлись", None not in (список, смена, камера, пробег), True)
    eq("список выше экрана «Смена не открыта»", список > смена, True)
    eq("список ниже камеры", список < камера, True)
    eq("и ниже экрана пробега", список < пробег, True)

    print("Б. Страница")
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(УЗЕЛ)
    try:
        p = subprocess.run(["node", f.name, путь], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(f.name)
    try:
        R = json.loads(p.stdout.strip().split("\n")[-1])
    except Exception:                                              # noqa: BLE001
        R = {"упал": (p.stderr or p.stdout)[-400:]}
    eq("сценарий дошёл до конца", R.get("упал") or R.get("нет") or "да", "да")
    if R.get("упал") or R.get("нет"):
        return False
    eq("машины нет — список открыт, в нём все свободные, камеры ещё нет", R["список"], [True, 3, True, 0])
    eq("машины всё нет — смену перечитали дважды, список стоит", R["стоит"], True)
    eq("машину дали — список закрылся сам, экран смены на месте", R["дали"], [False, True])
    eq("дальше — сразу камера на свою машину", R["своя"], [False, ["odo"], "c1", 500])
    eq("приём прошёл — списка нет", R["принял"], [False, True])
    eq("смена открыта — поверх неё ничего", R["смена"], [False, False])
    eq("последнюю свободную забрали — списка нет", R["разобрали"], False)
    eq("вкладка «Смена»: был открыт, машину дали — закрылся", R["вкладка"], [True, False])
    eq("выбрал сам — список закрыт, камера на выбранную", R["выбрал"], [False, ["odo"], "c3"])
    eq("ошибок водителю не показали", R["сказано"], [])
    return True


ПРАВИЛО = "#odoCars{z-index:96}\n"
ЗАКРЫТЬ = "  if(!SH.car_need || SH.car_plate) document.getElementById('odoCars')?.classList.remove('show');\n"
РАНО = "  if(!blocked || TAB === 'shift'){ render(); return; }\n"
ПОРЧИ = [
    ("слоя нет — список снова под экраном смены", [(ПРАВИЛО, "")]),
    ("слой вровень с экраном смены", [(ПРАВИЛО, "#odoCars{z-index:95}\n")]),
    ("слой вровень с камерой", [(ПРАВИЛО, "#odoCars{z-index:97}\n")]),
    ("слой выше экрана пробега", [(ПРАВИЛО, "#odoCars{z-index:99}\n")]),
    ("список никто не закрывает", [(ЗАКРЫТЬ, "")]),
    ("машину дали — не закрываем", [(ЗАКРЫТЬ, ЗАКРЫТЬ.replace(" || SH.car_plate", ""))]),
    ("выбирать больше нечего — не закрываем", [(ЗАКРЫТЬ, ЗАКРЫТЬ.replace("!SH.car_need || ", ""))]),
    ("закрываем, пока машины нет", [(ЗАКРЫТЬ, ЗАКРЫТЬ.replace("!SH.car_need || SH.car_plate", "SH.car_need && !SH.car_plate"))]),
    ("закрываем всегда", [(ЗАКРЫТЬ, ЗАКРЫТЬ.replace("!SH.car_need || SH.car_plate", "true"))]),
    ("закрываем только под экраном смены", [(ЗАКРЫТЬ, ""), (РАНО, РАНО + ЗАКРЫТЬ)]),
]


def порчи():
    print("В. Порчи")
    src = open(PAGE, encoding="utf-8").read()
    for имя, правки in ПОРЧИ:
        s = src
        for было, стало in правки:
            if s.count(было) != 1:
                eq(f"место порчи «{имя}» одно", s.count(было), 1)
                break
            s = s.replace(было, стало)
        else:
            with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
                f.write(s)
            p = subprocess.run([sys.executable, os.path.abspath(__file__), "--без-порч"], capture_output=True, text=True,
                               env={**os.environ, "AMBAR_PAGE": f.name}, timeout=90)
            os.unlink(f.name)
            упали = re.findall(r"^  FAIL (.+?): ", p.stdout, re.M)
            # Оборвавшийся сценарий — не поимка: считаем, только если дошёл до конца.
            цел = "сценарий дошёл до конца: 'да'" in p.stdout and "ошибок водителю не показали" in p.stdout
            eq(f"порча «{имя}» поймана", bool(упали) and цел, True)


if __name__ == "__main__":
    проверка(PAGE)
    if "--без-порч" not in sys.argv:
        порчи()
    print()
    print("ПРОВАЛЫ: " + "; ".join(FAIL) if FAIL else f"ВСЁ ВЕРНО — пунктов {ВСЕГО[0]}")
    sys.exit(1 if FAIL else 0)
