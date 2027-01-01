"""STAR → CHECK → «Чек-лист смены»: строка «Загрузить отчёт крипты» — каждый день с девяти утра,
пока отчёт кошелька не загружен (владелец, 15 дек 2026: «Сделай алерт в 9 часов утра каждый день,
чтобы напоминал в чек-листе, что нужно загрузить отчет по криптокошельку в бот. Назови его что-то
по типу загрузить отчет крипты. Ну что-то такое. Вот. И не убирай, пока отчет не загружен»).

Правило. Строка встаёт в 9:00 по Дубаю и стоит, пока за этот календарный день отчёт не загружен
(STAR → «Кошелёк» → «Загрузить отчёт», wallet_routes.handle_report → db.wallet_reports). Не
загрузили — стоит и назавтра, одна; смена рабочих суток чек-листа её не гасит. Загрузка того же
дня до девяти утра считается. Красная с первой минуты, ведёт в «Кошелёк».

  A. Правило по минутам — настоящая owner_routes._wallet_report_wait против двух отдельных счётов
     в тесте: формулой («наступило ли 9:00 дня после дня последнего отчёта») и прогоном по минутам
     («в 9:00 напоминание встаёт, загрузка его снимает»), на нескольких расписаниях загрузок.
  B. Ручки на базе в памяти: чек-лист без отчётов, со старым, со вчерашним и с сегодняшним
     отчётом; загрузка настоящей ручкой кошелька гасит строку, а отказанная — нет; время из базы
     без пояса; сутки чек-листа другого дня; база не ответила; место строки в списке; счёт.
  C. Страница — настоящие chkRow, cklSeen, cklHeadHtml, CK_GO, chkGo, walReportSend, accBack и
     accChecklist в node: вид строки, счёт шапки, куда ведёт нажатие, что делает страница после
     принятого отчёта, и возврат стрелкой из «Кошелька» — чек-лист без оболочки его страницы.

    python3 tools/test_chk_wallet_report.py
"""
import asyncio, base64, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN", "AMBAR_MANAGER_IDS", "AMBAR_DRIVER_IDS", "AMBAR_OPERATOR_IDS",
           "AMBAR_SENIOR_STAR_IDS", "AMBAR_DEVICE_IDS"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timedelta, timezone                    # noqa: E402
from aiohttp.test_utils import make_mocked_request                    # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, tron, owner_routes as orr, wallet_routes as W              # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL = []
TZ = timezone(timedelta(hours=4))                                     # Дубай — свой, не из сервера
ID, ИМЯ = "wallet_report", "Загрузить отчёт крипты"
МЕСЯЦЫ = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября",
          "октября", "ноября", "декабря"]


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def зови(h, path, body=None):
    r = make_mocked_request("POST" if body is not None else "GET", path)
    r["owner_id"] = 1; r["owner_user"] = {"id": 1}
    if body is not None:
        r._read_bytes = json.dumps(body).encode()
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


async def лист(day=""):
    return (await зови(orr.handle_checklist, "/api/owner/checklist" + (f"?day={day}" if day else "")))[1]


def строка(d):
    return next((r for r in d["rows"] if r["id"] == ID), None)


def правило(now, last):
    """Настоящее правило. На прежнем сервере его нет — тест падает пунктами, а не целиком."""
    f = getattr(orr, "_wallet_report_wait", None)
    return f(now, last) if f else "нет правила"


def в(day, hm):
    h, m = hm.split(":")
    return datetime.strptime(day, "%Y-%m-%d").replace(hour=int(h), minute=int(m), tzinfo=TZ)


def девять(d):
    return datetime(d.year, d.month, d.day, 9, tzinfo=TZ)


def формулой(now, last):
    """Второй счёт: ждём, если уже наступило 9:00 дня, следующего за днём последнего отчёта."""
    now = now.astimezone(TZ)
    if last is None:
        return девять(now.date() if now >= девять(now.date()) else now.date() - timedelta(days=1))
    первый = девять(last.astimezone(TZ).date() + timedelta(days=1))
    return первый if первый <= now else None


def по_минутам(начало, конец, загрузки):
    """Третий счёт — рассказом: каждую минуту. В 9:00 напоминание встаёт, если за этот день
    отчёта ещё нет; загрузка снимает то, что стоит. Отдаёт {минута: с какой минуты стоит | None}."""
    out, стоит, t = {}, None, начало
    грузили = sorted(загрузки)
    while t <= конец:
        if any(t <= x < t + timedelta(minutes=1) for x in грузили):
            стоит = None
        if t.hour == 9 and t.minute == 0 and стоит is None:
            полночь = t.replace(hour=0)
            if not any(полночь <= x <= t for x in грузили):
                стоит = t
        out[t] = стоит
        t += timedelta(minutes=1)
    return out


УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const DATA = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const нет = [];
const взять = re => { const m = src.match(re); return m ? m[0] : ''; };
const надо = (re, что) => { const s = взять(re); if(!s) нет.push(что); return s; };
const код = [
  надо(/\nfunction escS\(s\)\{[^\n]*\}\n/, 'escS'),
  надо(/\nfunction pluralize\(n, one, few, many\)\{[\s\S]*?\n\}\n/, 'pluralize'),
  надо(/\nconst ICO_CHEV *= *'[^\n]*';\n/, 'ICO_CHEV'),
  надо(/\nconst CK_ST = \{[\s\S]*?\n\};\n/, 'CK_ST'),
  надо(/\nfunction cklHeadHtml\(d\)\{[\s\S]*?\n\}\n/, 'cklHeadHtml'),
  надо(/\nfunction cklSeen\(d\)\{[\s\S]*?\n\}\n/, 'cklSeen'),
  надо(/\nconst CK_ALWAYS = new Set\([^\n]*\);\n/, 'CK_ALWAYS'),
  надо(/\nfunction chkRow\(r, i\)\{[\s\S]*?\n\}\n/, 'chkRow'),
  надо(/\nfunction chkRowAct\(r\)\{[\s\S]*?\n\}\n/, 'chkRowAct'),
  надо(/\nfunction cklKey\(r\)\{[^\n]*\}\n/, 'cklKey'),
  надо(/\nconst CK_GO = \{[\s\S]*?\n\};\n/, 'CK_GO'),
  надо(/\nfunction chkGo\(id, i\)\{[\s\S]*?\n\}\n/, 'chkGo'),
  надо(/\nasync function walReportSend\(file\)\{[\s\S]*?\n\}\n/, 'walReportSend'),
  надо(/\nasync function accChecklist\(keep\)\{[\s\S]*?\n\}\n/, 'accChecklist'),
  надо(/\nfunction accBack\(\)\{[\s\S]*?\n\}\n/, 'accBack'),
].join('\n');
if(нет.length){ console.log(JSON.stringify({error: 'на странице нет: ' + нет.join(', ')})); process.exit(0); }
const обвязка = `
let CKL = null, CKL_CNT = null, CKL_RETURN = false;
const зов = [];
const accOpen = id => зов.push('accOpen:' + id);
const cklRefresh = () => зов.push('cklRefresh');
const walRefresh = async () => { зов.push('walRefresh'); };
const walReportDone = (r, name) => зов.push('walReportDone:' + name);
const _toast = t => зов.push('toast:' + t);
const _meName = () => 'Старший';
let ОТВЕТ = null;
const ownerApi = {ownerFetch: async (url, o) => { зов.push((o && o.method || 'GET') + ' ' + url);
  if(ОТВЕТ && ОТВЕТ.error){ const e = new Error('x'); e.payload = {error: ОТВЕТ.error}; throw e; }
  return ОТВЕТ || {}; }};
class FileReader{ readAsDataURL(f){ setTimeout(() => { this.result = 'data:text/csv;base64,QUJD'; this.onload(); }, 0); } }
// Раздел (#accOv) со своими классами и то, что зовут настоящие accBack и accChecklist.
const УЗЛЫ = {};
const узел = id => УЗЛЫ[id] || (УЗЛЫ[id] = {id, innerHTML: '', textContent: '', _к: new Set(),
  classList: {add(...a){ a.forEach(x => УЗЛЫ[id]._к.add(x)); }, remove(...a){ a.forEach(x => УЗЛЫ[id]._к.delete(x)); },
              contains(x){ return УЗЛЫ[id]._к.has(x); }, toggle(x, on){ on ? УЗЛЫ[id]._к.add(x) : УЗЛЫ[id]._к.delete(x); }}});
const document = {getElementById: узел};
const location = {search: ''};
let ACC_BACK = null, ACC_VIEW = '', CKL_SEQ = 0, СЕРВЕР = null;
const SCAN = {stop(){}}, RPO = {back: false};
const qrnBack = () => false, zpdBack = () => false, ddsBack = () => false, budBack = () => false, rtsBack = () => false, anlBack = () => false, fbSelClose = () => false, pyqBack = () => false, pysBack = () => false, pyrAddBack = () => false, pyaBack = () => false;
const navFlow = () => false, navGo = () => {}, accClose = () => зов.push('accClose');
const _setText = (id, t) => { узел(id).textContent = t; };
const cklSkin = on => { узел('accOv').classList.toggle('ckl-bar', !!on); };
const daySkel = () => {}, loadFail = () => 'сбой';
const TTR = null, cklTtrTake = () => {};   // карточки просьб — tools/test_tetris_ui.py
const cklMark = c => зов.push('cklMark');
const chkRender = () => { узел('accMid').innerHTML = cklSeen(CKL).map((r, i) => chkRow(r, i)).join(''); };
`;
const сценарии = `
const голо = s => String(s).replace(/<[^>]*>/g, '').replace(/\\s+/g, ' ').trim();
const out = {};
for(const k of Object.keys(DATA)){
  const d = DATA[k]; CKL = d;
  const r = (d.rows || []).find(x => x.id === 'wallet_report');
  const i = r ? d.rows.indexOf(r) : -1;
  const h = r ? chkRow(r, i) : '';
  const кл = ((h.match(/<button class="([^"]*)"/) || [])[1] || '').split(/\\s+/).filter(Boolean);
  out[k] = {
    есть: !!r,
    классы: кл.filter(c => ['late', 'now', 'soon', 'done'].includes(c)),
    значок: /M20 6 9 17l-5-5/.test(h) ? 'галочка' : /M6 6l12 12M18 6L6 18/.test(h) ? 'крестик' : '?',
    название: голо((h.match(/<span class="ck-t">([\\s\\S]*?)<\\/span>/) || [])[1] || ''),
    подпись: голо((h.match(/<span class="ck-s">([\\s\\S]*?)<\\/span>/) || [])[1] || ''),
    кнопки: (h.match(/<span class="ck-act[^>]*>[^<]*<\\/span>/g) || []).map(голо),
    нажатие: (h.match(/onclick="([^"]*)"/) || [])[1] || '',
    место: i,
    на_экране: cklSeen(d).some(x => x.id === 'wallet_report'),
    строк_на_экране: cklSeen(d).length,
    шапка: голо(cklHeadHtml(d)),
  };
}
// Нажатие по строке: настоящие chkGo и CK_GO.
const d0 = DATA['без отчётов']; CKL = d0; CKL_RETURN = false; зов.length = 0;
const r0 = (d0.rows || []).find(x => x.id === 'wallet_report');
if(r0) chkGo(r0.go, d0.rows.indexOf(r0));
out['нажатие'] = {зов: зов.slice(), назад_в_чеклист: CKL_RETURN, go: r0 ? r0.go : null, в_карте: typeof CK_GO.wallet};
// Отчёт принят: чек-лист в памяти сброшен, значок вкладки перечитывается, дальше — как было.
return (async () => {
  CKL = d0; CKL_CNT = d0.counts; зов.length = 0; ОТВЕТ = {ok: true, rows: 3};
  await walReportSend({size: 100, name: 'r.csv'});
  out['принят'] = {зов: зов.slice(), CKL: CKL, CKL_CNT: CKL_CNT};
  // Отказ сервера: ничего не сброшено — строка должна остаться.
  CKL = d0; CKL_CNT = d0.counts; зов.length = 0; ОТВЕТ = {error: 'no_rows'};
  await walReportSend({size: 100, name: 'r.csv'});
  out['отказ'] = {зов: зов.slice(), CKL_цел: CKL === d0, CKL_CNT_цел: CKL_CNT === d0.counts};
  // Файл больше 8 МБ — на сервер не уходит.
  CKL = d0; зов.length = 0; ОТВЕТ = {ok: true};
  await walReportSend({size: 9 * 1024 * 1024, name: 'big.csv'});
  out['большой'] = {зов: зов.slice(), CKL_цел: CKL === d0};
  // Стрелка назад из «Кошелька», куда привела строка: настоящие chkGo, accBack и accChecklist.
  // У «Кошелька» своя оболочка страницы — класс apg на разделе; чек-лист должен встать без неё.
  const классы = () => [...узел('accOv')._к].sort();
  const вход = async оболочка => {
    Object.keys(УЗЛЫ).forEach(k => delete УЗЛЫ[k]);
    узел('accOv').classList.add('show', 'ckl-bar');
    CKL = d0; ACC_VIEW = 'checklist'; ACC_BACK = null; CKL_RETURN = false; зов.length = 0;
    let в_пути = null;                                       // классы раздела в минуту, когда чек-лист запрошен
    ownerApi.ownerFetch = async url => { зов.push('GET ' + url); в_пути = классы(); return СЕРВЕР; };
    chkGo(r0.go, d0.rows.indexOf(r0));                       // строка → accOpen('wallet') (здесь — заглушка)
    ACC_VIEW = 'wallet'; узел('accOv').classList.remove('ckl-bar'); узел('accOv').classList.add(...оболочка);
    узел('accAct').innerHTML = 'кнопка кошелька';
    const до = классы();
    СЕРВЕР = DATA['загружен'];
    accBack();
    await new Promise(r => setTimeout(r, 0));
    return {до, в_пути, после: классы(), вид: ACC_VIEW, зов: зов.slice(), назад_ещё: CKL_RETURN,
            шапка: узел('accTitle').textContent, действие: узел('accAct').innerHTML,
            строка_на_экране: /Загрузить отчёт крипты/.test(узел('accMid').innerHTML),
            строк: (узел('accMid').innerHTML.match(/<button class="ck-r/g) || []).length};
  };
  out['назад из кошелька'] = r0 ? await вход(['apg']) : {};       // строки нет — нажимать нечего
  const стиль = sel => { const m = src.match(new RegExp(sel.replace(/[.*+?^$()|[\\]\\\\]/g, '\\\\$&') + '\\\\{color:var\\\\((--[a-z]+)\\\\)')); return m ? m[1] : null; };
  out['цвет:пора и опаздывает'] = стиль('.ck-r.late .ck-dot,.ck-r.now .ck-dot');
  return out;
})();
`;
(async () => {
  try{
    console.log(JSON.stringify(await new Function('DATA', 'src', обвязка + код + сценарии)(DATA, src)));
  }catch(e){ console.log(JSON.stringify({error: String(e && e.stack || e).slice(0, 500)})); }
})();
"""


def страница(случаи):
    with tempfile.TemporaryDirectory() as tmp:
        js, data = os.path.join(tmp, "page.js"), os.path.join(tmp, "data.json")
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        open(data, "w", encoding="utf-8").write(json.dumps(случаи, ensure_ascii=False, default=str))
        r = subprocess.run(["node", js, PAGE, data], capture_output=True, text=True, timeout=90)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stderr or r.stdout or "узел ничего не ответил")[-500:]}


async def отчёт(имя, raw, who="Держатель"):
    return await зови(W.handle_report, "/api/owner/wallet/report",
                      {"name": имя, "data": base64.b64encode(raw).decode(), "as": who})


async def main():
    print("── A. правило по минутам ───────────────────────────────────────")
    Д14, Д15, Д16, Д17, Д18 = "2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18"
    # Как у владельца: отчёт загружен 15 декабря в 15:14, просьба — тем же вечером.
    ПОСЛ = в(Д15, "15:14")
    eq("A1 вечером 15-го, отчёт загружен сегодня в 15:14 — строки нет",
       правило(в(Д15, "19:30"), ПОСЛ), None)
    eq("A2 ночью и утром 16-го до девяти — ещё нет",
       [правило(в(Д16, x), ПОСЛ) for x in ("00:00", "03:00", "08:59")], [None, None, None])
    eq("A3 16-го ровно в 9:00 встаёт и стоит весь день",
       [правило(в(Д16, x), ПОСЛ) for x in ("09:00", "09:01", "11:59", "12:00", "18:00", "23:59")],
       [в(Д16, "09:00")] * 6)
    eq("A4 не загрузили — стоит и ночью, и 17-го, и 18-го, с той же минуты: 9:00 16-го",
       [правило(в(d, x), ПОСЛ) for d, x in ((Д17, "00:00"), (Д17, "08:59"), (Д17, "09:00"), (Д17, "15:00"),
                                             (Д18, "09:00"), (Д18, "23:00"))],
       [в(Д16, "09:00")] * 6)
    eq("A5 загрузили 16-го в 10:20 — строки нет до девяти утра 17-го",
       [правило(в(d, x), в(Д16, "10:20")) for d, x in ((Д16, "10:20"), (Д16, "23:59"), (Д17, "08:59"), (Д17, "09:00"))],
       [None, None, None, в(Д17, "09:00")])
    eq("A6 загрузка того же дня до девяти считается: в 08:30 и в 00:10 — в 9:00 строки нет",
       [правило(в(Д16, "09:00"), в(Д16, "08:30")), правило(в(Д16, "13:00"), в(Д16, "00:10"))], [None, None])
    eq("A7 а загруженный вчера в 23:59 — нет: в 9:00 строка встаёт",
       правило(в(Д16, "09:00"), в(Д15, "23:59")), в(Д16, "09:00"))
    eq("A8 долго не грузили (последний 14-го) — ждём с 9:00 15-го",
       правило(в(Д18, "10:00"), в(Д14, "11:00")), в(Д15, "09:00"))
    eq("A9 отчётов не было вовсе — ждём с последних девяти утра: до девяти — со вчерашних",
       [правило(в(Д16, "08:00"), None), правило(в(Д16, "09:00"), None), правило(в(Д16, "22:00"), None)],
       [в(Д15, "09:00"), в(Д16, "09:00"), в(Д16, "09:00")])
    # Время из базы приходит в UTC: 15 декабря 20:30 UTC — это уже 16-е, 00:30 по Дубаю.
    utc = lambda y, m, d, h, mi: datetime(y, m, d, h, mi, tzinfo=timezone.utc)
    eq("A10 день считается по Дубаю: загруженный 15-го в 20:30 UTC (16-го 00:30) — отчёт 16-го",
       [правило(в(Д16, "09:00"), utc(2026, 12, 15, 20, 30)), правило(в(Д16, "09:00"), utc(2026, 12, 15, 19, 59))],
       [None, в(Д16, "09:00")])
    eq("A10a и «сейчас» в UTC читается так же: 05:00 UTC — это 9:00",
       [правило(utc(2026, 12, 16, 5, 0), ПОСЛ), правило(utc(2026, 12, 16, 4, 59), ПОСЛ)], [в(Д16, "09:00"), None])
    # Сетка: несколько расписаний загрузок, каждая минута шести суток — три счёта сходятся.
    расписания = {
        "утром после девяти": [в(Д15, "09:40"), в(Д16, "10:05"), в(Д17, "09:00"), в(Д18, "11:30")],
        "до девяти": [в(Д15, "08:30"), в(Д16, "06:10"), в(Д17, "08:59")],
        "ночью после полуночи": [в(Д15, "00:20"), в(Д16, "01:45"), в(Д18, "00:00")],
        "через день": [в(Д15, "15:14"), в(Д17, "20:00")],
        "поздно вечером": [в(Д15, "23:59"), в(Д16, "23:10")],
        "дважды в день": [в(Д15, "09:10"), в(Д15, "21:00"), в(Д16, "08:00"), в(Д16, "09:30")],
        "один раз и тишина": [в(Д15, "12:00")],
    }
    начало, конец = в(Д15, "00:00"), в(Д18, "23:59") + timedelta(days=2)
    расход, минут = [], 0
    for имя, грузили in расписания.items():
        до = в(Д14, "10:00")                               # до сетки отчёт уже был — 14-го в 10:00
        рассказ = по_минутам(начало, конец, [до] + грузили)
        # 14-го отчёт был: к началу сетки (15-го 00:00) ничего не стоит — рассказ с этим согласен.
        t = начало
        while t <= конец:
            минут += 1
            last = max([x for x in [до] + грузили if x <= t])
            a, b, c = правило(t, last), формулой(t, last), рассказ[t]
            if not (a == b == c):
                расход.append((имя, t.strftime("%d %H:%M"), str(a)[5:16], str(b)[5:16], str(c)[5:16]))
            t += timedelta(minutes=1)
    eq(f"A11 сетка: {len(расписания)} расписаний, {минут} минут — правило, формула и прогон по минутам сходятся",
       расход[:5], [])
    # С 16 дек 2026 сразу под «Сбором выручки» — «Распределение» (test_chk_dist.py), за ним эта строка.
    eq("A12 строка стоит в плане чек-листа за «Сбором выручки» и «Распределением»",
       [p[0] for p in orr.CHK_PLAN][[p[0] for p in orr.CHK_PLAN].index("cash") + 1:][:2], ["dist", ID])

    print("── B. ручки на базе в памяти ───────────────────────────────────")
    async def transfers(addr): return []
    async def balance(addr): return {"usdt": 0, "trx": 0}
    tron.get_transfers, tron.get_balance = transfers, balance
    W.old_addresses = lambda: asyncio.sleep(0, result=[])
    # У девяти утра и у полуночи ответ правила меняется. Раздел идёт на настоящих часах: попади он
    # на саму границу, «сейчас» теста было бы до неё, а «сейчас» ручки — после. Переждать её.
    def у_границы(t):
        грани = (девять(t.date()), datetime(t.year, t.month, t.day, tzinfo=TZ) + timedelta(days=1))
        return any(0 <= (g - t).total_seconds() < 10 for g in грани)
    while у_границы(datetime.now(TZ)):
        await asyncio.sleep(1)
    now = datetime.now(TZ)
    сегодня = now.date()
    day = orr._biz_day_start(now).date().isoformat()

    async def база(имя, *когда):
        db._db = AsyncMongoMockClient()[имя]
        for i, t in enumerate(когда):
            await db.wallet_report_add({"at": t, "by_name": "Держатель", "name": f"r{i}.csv", "rows": 3})

    def подпись(t):
        t = t.astimezone(TZ)
        return f"последний загружен {t.day} {МЕСЯЦЫ[t.month - 1]} в {t.strftime('%H:%M')}"

    await база("ambar_chk_wal_0")
    d = await лист(); r = строка(d) or {}
    с = формулой(now, None)
    eq("B1 отчётов не было — строка есть: название, подпись, красная, ведёт в «Кошелёк»",
       (r.get("t"), r.get("s"), r.get("state"), r.get("go"), r.get("n")),
       (ИМЯ, "отчёт ещё не загружали", "late", "wallet", 1))
    eq("B1a срок — девять утра, опоздание — минуты с тех девяти",
       (r.get("due"), (r.get("due_at") or "")[:16], abs((r.get("late_min") or 0) - int((now - с).total_seconds() // 60)) <= 1),
       ("09:00", с.isoformat()[:16], True))
    eq("B1b счёт чек-листа сходится со строками, строка — среди «опаздывает»",
       (sum(d["counts"].values()) == len(d["rows"]), d["counts"]["late"] == sum(1 for x in d["rows"] if x["state"] == "late")),
       (True, True))
    ids = [x["id"] for x in d["rows"]]
    eq("B1c в списке она сразу после «Сбора выручки» (распределять нечего — строки «Распределение» нет)",
       (ids[ids.index("cash") + 1] if ID in ids else None, "dist" in ids), (ID, False))
    eq("B1d строка одна", ids.count(ID), 1)
    случаи = {"без отчётов": d}

    старый = (now - timedelta(days=3)).replace(hour=10, minute=14, second=0, microsecond=0)
    await база("ambar_chk_wal_old", старый.astimezone(timezone.utc))
    d = await лист(); r = строка(d) or {}
    eq("B2 последний отчёт три дня назад — строка есть, в подписи его день и час",
       (r.get("t"), r.get("s"), r.get("state")), (ИМЯ, подпись(старый), "late"))
    eq("B2a ждём с девяти утра следующего за ним дня",
       (r.get("due_at") or "")[:16], девять(старый.date() + timedelta(days=1)).isoformat()[:16])
    случаи["старый отчёт"] = d

    # Вчерашний отчёт: после девяти утра строка есть; до девяти — ещё нет (идёт вчерашний день).
    вчера = (now - timedelta(days=1)).replace(hour=15, minute=14, second=0, microsecond=0)
    await база("ambar_chk_wal_yday", вчера.astimezone(timezone.utc))
    d = await лист(); r = строка(d)
    ждём = формулой(now, вчера)
    eq(f"B3 отчёт вчера в 15:14, сейчас {now.strftime('%H:%M')} — строка {'есть' if ждём else 'не встала: девяти ещё не было'}",
       (bool(r), (r or {}).get("s")), (bool(ждём), подпись(вчера) if ждём else None))

    await база("ambar_chk_wal_today", вчера.astimezone(timezone.utc), now.astimezone(timezone.utc) - timedelta(minutes=1))
    d = await лист()
    eq("B4 отчёт загружен минуту назад — строки нет", строка(d), None)
    eq("B4a и счёт без неё сходится", sum(d["counts"].values()), len(d["rows"]))
    случаи["загружен"] = d

    полночь = datetime(сегодня.year, сегодня.month, сегодня.day, 0, 0, tzinfo=TZ)
    await база("ambar_chk_wal_0001", (полночь + timedelta(minutes=1)).astimezone(timezone.utc))
    d = await лист()
    eq("B5 отчёт сегодня в 00:01 — за сегодня он есть, строки нет", строка(d), None)

    # Без пояса, как отдаёт настоящая база: время в UTC.
    await база("ambar_chk_wal_naive")
    await db._db.wallet_reports.insert_one({"at": старый.astimezone(timezone.utc).replace(tzinfo=None), "name": "n.csv"})
    d = await лист(); r = строка(d) or {}
    eq("B6 время отчёта из базы без пояса читается как UTC", r.get("s"), подпись(старый))
    await db._db.wallet_reports.insert_one({"at": datetime.now(timezone.utc).replace(tzinfo=None), "name": "n2.csv"})
    eq("B6a и свежий без пояса гасит строку", строка(await лист()), None)

    # Настоящая загрузка: принятая гасит, отказанная — нет.
    await база("ambar_chk_wal_real", старый.astimezone(timezone.utc))
    eq("B7 перед загрузкой строка стоит", bool(строка(await лист())), True)
    st, _ = await отчёт("empty.csv", b"")
    eq("B7a пустой файл — отказ, строка стоит", (st, bool(строка(await лист()))), (400, True))
    st, _ = await отчёт("junk.csv", "просто слова без чисел и дат\n".encode())
    eq("B7b файл без строк отчёта — отказ, строка стоит", (st, bool(строка(await лист()))), (400, True))
    st, x = await отчёт("report.csv", ("Дата;Сумма;Назначение платежа\n"
                                        "14.12.2026;500;Оплата поставки\n15.12.2026;120;Реклама\n").encode())
    eq("B7c отчёт принят настоящей ручкой кошелька", (st, x.get("ok"), x.get("rows")), (200, True, 2))
    eq("B7d и строки в чек-листе больше нет", строка(await лист()), None)
    eq("B7e в истории загрузок — две записи, последняя с этим именем",
       [x.get("name") for x in await db.wallet_reports()][:1] + [len(await db.wallet_reports())], ["report.csv", 2])

    # Сутки чек-листа другого дня: строка — про «сейчас», как остальные горящие.
    await база("ambar_chk_wal_day", старый.astimezone(timezone.utc))
    вчера_сутки = (datetime.strptime(day, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
    d = await лист(вчера_сутки); r = строка(d) or {}
    eq("B8 чек-лист за прошлые сутки — строка та же", (d.get("day"), r.get("s"), r.get("state")),
       (вчера_сутки, подпись(старый), "late"))

    # База не ответила: строки нет, чек-лист цел.
    настоящее = db.wallet_reports
    async def упала(limit=20): raise RuntimeError("нет связи")
    db.wallet_reports = упала
    try:
        d = await лист()
    finally:
        db.wallet_reports = настоящее
    eq("B9 история загрузок не прочиталась — чек-лист отвечает, строки нет",
       (строка(d), "cash" in [x["id"] for x in d["rows"]]), (None, True))

    print("── C. страница ─────────────────────────────────────────────────")
    out = страница(случаи)
    eq("C0 страница исполняется", out.get("error"), None)
    v = out.get("без отчётов") or {}
    eq("C1 строка на экране: красная, крестик, название и подпись, кнопок под ней нет",
       (v.get("на_экране"), v.get("классы"), v.get("значок"), v.get("название"), v.get("подпись"), v.get("кнопки")),
       (True, ["late"], "крестик", ИМЯ, "отчёт ещё не загружали", []))
    eq("C1a «опаздывает» на странице красная — из её стилей", out.get("цвет:пора и опаздывает"), "--dn")
    eq("C1b нажатие зовёт chkGo со своим местом в списке", v.get("нажатие"), f"chkGo('wallet', {v.get('место')})")
    v2 = out.get("старый отчёт") or {}
    eq("C2 подпись со днём последнего отчёта доходит до экрана", v2.get("подпись"), подпись(старый))
    v3 = out.get("загружен") or {}
    eq("C3 отчёт загружен — строки на экране нет, строк на одну меньше",
       (v3.get("есть"), v3.get("на_экране"), (v.get("строк_на_экране") or 0) - (v3.get("строк_на_экране") or 0)), (False, False, 1))
    n = lambda s: [int(x) for x in re.findall(r"\d+", s or "")][:3]
    a, b = n(v.get("шапка")), n(v3.get("шапка"))
    eq("C3a шапка: со строкой — на одну задачу больше и на одну несделанную больше",
       (len(a) == 3 and len(b) == 3, a[1] - b[1] if len(a) == 3 and len(b) == 3 else None,
        a[2] - b[2] if len(a) == 3 and len(b) == 3 else None, a[0] == b[0] if a and b else None), (True, 1, 1, True))
    g = out.get("нажатие") or {}
    eq("C4 нажатие открывает «Кошелёк», стрелка назад вернёт в чек-лист",
       (g.get("go"), g.get("в_карте"), g.get("зов"), g.get("назад_в_чеклист")), ("wallet", "function", ["accOpen:wallet"], True))
    p = out.get("принят") or {}
    eq("C5 отчёт принят — чек-лист в памяти сброшен, значок вкладки перечитывается, итог загрузки показан",
       (p.get("CKL"), p.get("CKL_CNT"), p.get("зов")),
       (None, None, ["toast:Читаю отчёт…", "POST /api/owner/wallet/report", "cklRefresh", "walRefresh", "walReportDone:r.csv"]))
    o = out.get("отказ") or {}
    eq("C6 сервер отказал — чек-лист в памяти цел, значок не перечитывается",
       (o.get("CKL_цел"), o.get("CKL_CNT_цел"), o.get("зов")),
       (True, True, ["toast:Читаю отчёт…", "POST /api/owner/wallet/report", "toast:В файле не нашлось строк с назначениями"]))
    big = out.get("большой") or {}
    eq("C7 файл больше 8 МБ на сервер не уходит", (big.get("CKL_цел"), big.get("зов")), (True, ["toast:Файл больше 8 МБ"]))
    b = out.get("назад из кошелька") or {}
    eq("C9 стрелка назад из «Кошелька» — чек-лист, перечитанный с сервера, без оболочки его страницы",
       (b.get("до"), b.get("после"), b.get("вид"), b.get("шапка"), b.get("зов"), b.get("назад_ещё"), b.get("действие")),
       (["apg", "show"], ["ckl-bar", "show"], "checklist", "Чек-лист смены",
        ["accOpen:wallet", "GET /api/owner/checklist", "cklMark"], False, ""))
    eq("C9a отчёт загружен, вернулись — строки на экране нет, остальные на месте",
       (b.get("строка_на_экране"), b.get("строк")), (False, v3.get("строк_на_экране")))
    eq("C9b оболочка снята сразу — пока чек-лист читается с сервера, её на разделе уже нет",
       b.get("в_пути"), ["ckl-bar", "show"])
    эмодзи = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️]")
    eq("C8 в названии и подписях строки эмодзи нет",
       [bool(эмодзи.search(x)) for x in (ИМЯ, v.get("подпись") or "", v2.get("подпись") or "")], [False, False, False])

    print("ИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
