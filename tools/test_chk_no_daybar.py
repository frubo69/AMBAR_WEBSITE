"""Чек-лист STAR без слайдера дней (владелец, 10 дек 2026: «в чек листе убери
слайдер по дням пусть теперь это будет просто индикатор прям текущей ситуации»).

До правки над карточкой «Статус смены» стояла полоса дня — стрелки, окошко
«Сегодня», календарь: чек-лист можно было листать назад и смотреть, что не
сделали вчера. Теперь страница всегда про идущие сутки: полосы нет, первым
стоит статус смены, под названием — «сейчас ЧЧ:ММ», сервер спрашивают без дня.

Проверяется настоящий код страницы, исполненный в node:

  А. В тексте страницы не осталось ни полосы чек-листа, ни его своего дня.
  Б. accChecklist() и chkRender(): запрос без day, в разметке нет полосы,
     первым идёт «Статус смены», подзаголовок «сейчас …», значок вкладки
     пересчитан, строки и действие у виз на месте.
  В. Общая полоса дня, из которой чек-лист вынут, работает у остальных:
     история перемещений листает свой день, расходы и склад — общий.

На прежней странице падает: полоса в разметке, ckDaySet и CKL_OFF на месте.

    python3 tools/test_chk_no_daybar.py
"""
import json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "owner", "index.html")
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const need = (re, what) => { const m = src.match(re);
  if(!m){ console.log(JSON.stringify({error: 'на странице нет: ' + what})); process.exit(0); }
  return m[0]; };
const opt = re => { const m = src.match(re); return m ? m[0] : ''; };
const page = [
  opt(/\nlet CKL_OFF = 0;\n/),
  need(/\nfunction escS\(s\)\{[^\n]*\n/, 'escS'),
  need(/\nasync function accChecklist\((?:keepDay|keep)\)\{[\s\S]*?\n\}\n/, 'accChecklist'),
  need(/\nconst CK_ST = \{[\s\S]*?\n\};\n/, 'CK_ST'),
  opt(/\nfunction cklHeadHtml\(d\)\{[\s\S]*?\n\}\n/),
  opt(/\nfunction cklSeen\(d\)\{[\s\S]*?\n\}\n/),
  opt(/\nfunction cklList\(d\)\{[^\n]*\n/),
  opt(/\nfunction cklKey\(r\)\{[^\n]*\n/),
  need(/\nfunction chkRender\(\)\{[\s\S]*?\n\}\n/, 'chkRender'),
  need(/\nconst CK_ALWAYS = new Set\([^\n]*\n/, 'CK_ALWAYS'),
  opt(/\nfunction ckDayBar\(\)\{[^\n]*\n/),
  opt(/\nfunction ckDaySet\(off\)\{[\s\S]*?\n\}\n/),
  need(/\nfunction chkRow\(r, i\)\{[\s\S]*?\n\}\n/, 'chkRow'),
  need(/\nfunction chkRowAct\(r\)\{[\s\S]*?\n\}\n/, 'chkRowAct'),
  need(/\nfunction dayBarOff\(el\)\{[\s\S]*?\n\}\n/, 'dayBarOff'),
  need(/\nfunction dayBarHtml\(id\)\{[\s\S]*?\n\}\n/, 'dayBarHtml'),
].join('\n');
const ANSWER = JSON.parse(process.argv[3]);
const prelude = `
  // classList — вход в чек-лист снимает с раздела оболочку страницы «Кошелька» (15 дек 2026).
  const els = {}; const document = {querySelector: () => null, getElementById: id => els[id] || (els[id] = {innerHTML: '', id,
    classList: {add(){}, remove(){}, toggle(){}, contains: () => false}})};
  const texts = {}; const _setText = (id, t) => { texts[id] = t; };
  let ACC_BACK = 1, CKL_RETURN = true, ACC_VIEW = '', CKL = null, CKL_CNT = null, CKL_SEQ = 0, _dayDir = 0;
  let DAY_OFFSET = 5; const MVH = {off: 3};
  const cklSkin = () => {}, daySkel = () => {}, loadFail = () => 'не загрузилось', bindDayBars = () => {};
  const TTR = null, cklTtrTake = () => {}, cklTtrPlace = () => {};   // карточки просьб — tools/test_tetris_ui.py
  const requestAnimationFrame = () => {}, ICO_CHEV = '', Telegram = undefined;
  const dayBarLabels = off => ({имя: off ? 'Вчера' : 'Сегодня', дата: ''});
  const _dayName = d => d, _dayIsoFor = off => 'день-' + off;
  const pluralize = (n, a, b, c) => (n % 10 === 1 && n % 100 !== 11) ? a : (n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20)) ? b : c;
  const marks = []; const cklMark = c => marks.push(c);
  const location = {search: ''};
  const calls = []; const ownerApi = {ownerFetch: async (path, o) => { calls.push([path, o || {}]); return ANSWER; }};
`;
const run = new Function('ANSWER', prelude + page + `
  return (async () => {
    await accChecklist();
    const mid = els.accMid.innerHTML;
    return {
      calls, sub: texts.accSub, title: texts.accTitle, marks: marks.length,
      daybar: /ck-daybar|dayslide/.test(mid),
      first: (mid.match(/^\s*<div class="([^"]+)"/) || [])[1] || '',
      rows: (mid.match(/class="ck-r /g) || []).length,
      visas: mid.includes('Отложить до завтра'),
      ownDaySet: typeof ckDaySet !== 'undefined', ownDayBar: typeof ckDayBar !== 'undefined',
      mvh: dayBarHtml('mvhDay'), exp: dayBarHtml('expDay'),
      off: [dayBarOff({dataset: {day: 'mvh'}}), dayBarOff({dataset: {day: 'общий'}})],
    };
  })();`);
run(ANSWER).then(r => console.log(JSON.stringify(r)), e => console.log(JSON.stringify({error: String(e && e.stack || e).slice(0, 400)})));
"""

ОТВЕТ = {
    "day": "2026-12-10", "time": "21:26", "counts": {"late": 1, "now": 2, "soon": 0, "done": 1},
    "rows": [
        {"id": "shift", "t": "Смена открыта / закрыта", "s": "открыто 0 из 5", "state": "now", "go": "shift"},
        {"id": "visas", "t": "Визы", "s": "2 истекают", "state": "now", "go": "visas"},
        {"id": "order_ops", "t": "Заявку не редактировали", "s": "операторы · на 11 декабря", "state": "late", "go": "order"},
        {"id": "audit", "t": "Ревизия", "s": "проведена", "state": "done", "go": "stock"},
    ],
}


def страница():
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(УЗЕЛ); путь = f.name
    try:
        r = subprocess.run(["node", путь, PAGE, json.dumps(ОТВЕТ, ensure_ascii=False)],
                           capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(путь)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stderr or r.stdout or "узел ничего не ответил")[-400:]}


def main():
    src = open(PAGE, encoding="utf-8").read()
    print("А. В тексте страницы")
    eq("своего дня у чек-листа нет (CKL_OFF)", src.count("CKL_OFF"), 0)
    eq("полосы дня чек-листа нет (ckDayBar, ckDaySet, 'ckDay')",
       (src.count("ckDayBar"), src.count("ckDaySet"), src.count("'ckDay'")), (0, 0, 0))
    eq("в общей полосе нет хозяина дня 'ckl'", src.count("'ckl'"), 0)

    print("Б. Настоящие accChecklist и chkRender")
    r = страница()
    if r.get("error"):
        eq("страница исполнилась", r["error"], "")
        r = {}
    вызовы = r.get("calls") or [["", {}]]
    eq("сервер спрашивают один раз, ручку чек-листа", [c[0] for c in вызовы], ["/api/owner/checklist"])
    eq("дня в запросе нет", "day" in ((вызовы[0][1] or {}).get("params") or {}), False)
    eq("листать день нечем", (r.get("ownDaySet"), r.get("ownDayBar")), (False, False))
    eq("полосы дня в разметке нет", r.get("daybar"), False)
    eq("первым стоит «Статус смены»", (r.get("first") or "").split(" ")[0], "ck-head")
    eq("под названием — «сейчас»", (r.get("title"), r.get("sub")), ("Чек-лист смены", "сейчас 21:26"))
    eq("значок вкладки пересчитан", r.get("marks"), 1)
    eq("строки на месте: три требуют внимания, сделанная событийная ушла", r.get("rows"), 3)
    eq("у виз есть «Отложить до завтра»", r.get("visas"), True)

    print("В. Общая полоса дня у остальных разделов")
    eq("история перемещений — свой день", ('id="mvhDay"' in (r.get("mvh") or ""), 'data-day="mvh"' in (r.get("mvh") or "")),
       (True, True))
    eq("расходы — общий день", 'data-day="общий"' in (r.get("exp") or ""), True)
    eq("чей день листает полоса: история, общий", r.get("off"), [3, 5])

    print("ИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(main())
