"""Собрали новую заявку магазину — чек-лист и «Закупка» в STAR говорят о ней, а не о вчерашней
(владелец, 11 дек 2026: «у нас глюк с заявкой объективно / смену все закрыли, новая заявка
составилась и ее уже отредактировали опервторы / но она нкуда не отправлена еще, а в чек листе
пишет галочкой / … с какого хуя я когда начинаю возвразаться назад из новой заявки он
подтягивает старую и вообще пишет что все уже отработано / походу отттуда и в чек листе ноги
растут»).

Что было. Заявка собирается при закрытии смены, под утро, — ещё в сутках самой смены, а закупают
по ней назавтра; её отметки («Отправил в магазин», «Сегодня не заказываем») лежат под днём
закупки. Чек-лист до десяти утра живёт сутками смены, и строка «Заявка в магазин» читала отметки
и поставку этих суток — то есть вчерашней заявки: новая собрана в 06:24 и не отправлена, а
строка стоит с галочкой «магазин ответил · заявки у всех районов». На странице «Закупка» вход
спрашивал заявку сегодняшним днём, а возврат стрелкой из заявки и обновление раз в 30 секунд —
днём, выбранным стрелками в другом разделе: после вчерашних «Расходов смены» «назад» из новой
заявки показывал вчерашнюю, «Полностью отработана».

mongomock + настоящие owner_routes (чек-лист, отметки) и stock_routes (заявка); страница —
исполнением её настоящих функций в node.

  A. Утро как 11 декабря: вчерашняя заявка отправлена, магазин ответил, приём закрыт — строка
     с галочкой. Собрали новую — строка уже про неё: «не отправлена», без галочки, срок от дня
     её закупки (с 14 дек 2026 красная сразу, пока не отправлена); прежней «приём закрыт» в списке нет. Отметка
     «отправлена» ложится под день закупки и снимается оттуда же, вчерашнюю не трогает;
     «Сегодня не заказываем» — тоже; строка и страница заявки говорят одно; «Заявку не
     редактировали» — про ту же заявку. Чек-лист прошедшего дня — о заявке, собранной в его
     конце. Магазин ответил на новую — «магазин ответил», приёмка своей строкой.
  B. Приёмку по вчерашней заявке ещё не закрыли, а новую уже собрали: «Заявка в магазин» про
     новую, незакрытая приёмка — своей строкой.
  C. После десяти утра строка говорит о той же заявке теми же отметками; пока новую не собрали —
     о вчерашней, как раньше; заявок нет вовсе — «не отправлена».
  D. Страница. В другом разделе день пролистан на вчера: вход в «Закупку», возврат стрелкой в
     «Барракуду» и в «Другие базы», обновление открытой страницы, «Другие базы» и плитка
     «Закупка» на «Учёте» спрашивают сегодняшнюю заявку — после «назад» на экране та же новая,
     а не «Приняли всё»; чек-лист шлёт отметки под день, названный сервером.

    python3 tools/test_order_fresh.py
"""
import asyncio, json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timedelta, timezone                    # noqa: E402
from aiohttp.test_utils import make_mocked_request                    # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, stock_routes as SR, owner_routes as orr                    # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL = []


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


async def лист():
    return (await зови(orr.handle_checklist, "/api/owner/checklist"))[1]


async def заявка(day):
    return (await зови(SR.handle_order, f"/api/owner/stock/order?day={day}"))[1]


async def отметь(d, item, done):
    """Как страница: отметка уходит под день, который назвал сервер; прежний сервер дня не
    называл — тогда под сутки чек-листа, как шла раньше."""
    return (await зови(orr.handle_checklist_mark, "/api/owner/checklist/mark",
                       {"day": d.get("order_mark_day") or d["day"], "item": item, "done": done}))[0]


def сутки(day, n):
    return (datetime.strptime(day, "%Y-%m-%d") + timedelta(days=n)).strftime("%Y-%m-%d")


def одна(d, iid):
    return next((r for r in d["rows"] if r["id"] == iid), None) or {}


def все(d, iid):
    return [r for r in d["rows"] if r["id"] == iid]


def сделано(mark):
    return bool((mark or {}).get("done"))


def задача(driver="", done=False):
    return {"qty": 10, "positions": 1, "scanned": 0, "driver": driver, "driver_id": 1 if driver else 0,
            "claimed_at": None, "started_at": None, "done_at": datetime.now(timezone.utc) if done else None,
            "last_at": None, "undo": 0, "note": "", "gaps": [], "flags": [], "cancelled_at": None}


async def собери(day, когда, pid):
    """Собранная заявка смены day: закупка назавтра."""
    await db.zayavka_freeze_set(day, {pid: {orr.OFFICE_IDS[0]: {"have": 1, "norm": 3, "calc": 2, "suggested": 3}}},
                                сутки(day, 1))
    await db._db.zayavki.update_one({"_id": day}, {"$set": {"frozen_at": когда}})


УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const DATA = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const нет = [];
const взять = re => { const m = src.match(re); return m ? m[0] : ''; };
const надо = (re, что) => { const s = взять(re); if(!s) нет.push(что); return s; };
const код = [
  надо(/\nconst SHIFT_START_HOUR *= *\d+;/, 'SHIFT_START_HOUR'),
  надо(/\nfunction _bizToday\(\)\{[\s\S]*?\n\}\n/, '_bizToday'),
  надо(/\nfunction _dayIsoFor\(off\)\{[\s\S]*?\n\}\n/, '_dayIsoFor'),
  надо(/\nfunction accDay\(\)\{[^\n]*\}\n/, 'accDay'),
  взять(/\nfunction ordDay\(\)\{[^\n]*\}\n/),              // на прежней странице её нет — сценарии упадут сами
  надо(/\nasync function accOrder\(\)\{[\s\S]*?\n\}\n/, 'accOrder'),
  надо(/\nasync function _ordEnsure\(\)\{[\s\S]*?\n\}\n/, '_ordEnsure'),
  надо(/\nlet _ordTickBusy = false;\nasync function ordLiveTick\(\)\{[\s\S]*?\n\}\n/, 'ordLiveTick'),
  надо(/\nasync function xLoad\(\)\{[\s\S]*?\n\}\n/, 'xLoad'),
  надо(/\nlet ACC_LOADED_DAY = null;\nasync function accLoadSummaries\(\)\{[\s\S]*?\n\}\n/, 'accLoadSummaries'),
  взять(/\nfunction chkOrderDay\(\)\{[^\n]*\}\n/),
  надо(/\nfunction chkRowAct\(r\)\{[\s\S]*?\n\}\n/, 'chkRowAct'),
  надо(/\nasync function chkOrderSent\(on\)\{[\s\S]*?\n\}\n/, 'chkOrderSent'),
  надо(/\nasync function chkOrderSkip\(on\)\{[\s\S]*?\n\}\n/, 'chkOrderSkip'),
  надо(/\nfunction _utcDate\(iso\)\{[\s\S]*?\n\}\n/, '_utcDate'),
  надо(/\nconst _hm = iso => \{[\s\S]*?\};\n/, '_hm'),
  надо(/\nfunction _ordCap\(s\)\{[^\n]*\}\n/, '_ordCap'),
  // С 12 дек 2026 состояние заявки спрашивает, не собирается ли она по районам
  // (_ordParts); на прежней странице функции нет — и _ordPhase её не зовёт.
  взять(/\nfunction _ordParts\(d\)\{[\s\S]*?\n\}\n/),
  надо(/\nfunction _ordPhase\(d\)\{[\s\S]*?\n\}\n/, '_ordPhase'),
].join('\n');
if(нет.length){ console.log(JSON.stringify({error: 'на странице нет: ' + нет.join(', ')})); process.exit(0); }

const обвязка = `
let DAY_OFFSET = 0, ORD = null, ORD_BRANCH = null, ACC_ORDER = null, ACC_SUP = null, ACC_BACK = null,
    PR_N = 0, XS = null, CKL = null, экран = '', бросить_XS = false,
    ACC_WAL_BUSY = false, ACC_WAL = null, ACC_PERIOD = null, ACC_STOCK = null, ACC_PROMO = null,
    ACC_GIFT = null, ACC_QR = null, ACC_CHK = null;
const EXP = {data: null, day: null};
const accRender = () => {}, mktRender = () => {}, promoBlockRender = () => {}, giftBlockRender = () => {},
      walBlockRender = () => {};
const запросы = [], видели = [];
const el = {innerHTML: '', classList: {toggle(){}, add(){}, remove(){}, contains(){ return false; }}};
const document = {hidden: false, getElementById: () => el,
  querySelector: q => ((q === '#accMid .ohub' && экран === 'hub') || (q === '#accMid #ordRows' && экран === 'list')) ? el : null};
const Telegram = {WebApp: {HapticFeedback: {notificationOccurred(){}, impactOccurred(){}, selectionChanged(){}}}};
const ownerApi = {ownerFetch: async (path, o) => {
  o = o || {};
  const p = o.params || {};
  запросы.push({path, day: p.day === undefined ? null : p.day, method: o.method || 'GET', body: o.body || null});
  if(path === '/api/owner/stock/order'){
    if(бросить_XS) XS = null;
    return (!p.day || p.day === _dayIsoFor(0)) ? DATA.today : p.day === _dayIsoFor(1) ? DATA.yesterday : {day: 'другой'};
  }
  if(path === '/api/owner/supply') return {supplies: [], proposals: 0};
  return {ok: true};
}};
const window = {ownerApi, scrollY: 0, scrollTo(){}};
const _setText = () => {}, prLoad = () => {}, loadFail = () => '', _supMain = () => null,
      _toast = t => видели.push('toast:' + t), accChecklist = () => видели.push('checklist'),
      loadCatalog = async () => {}, accExtra = () => видели.push('extra'), ordHub = () => видели.push('hub'),
      ordPick = () => видели.push('pick'), ordRenderKeep = () => видели.push('list'),
      pluralize = (n, a, b, c) => c, fmtQty = n => String(n), _normRuleText = () => '', escS = s => String(s);
`;
const сценарии = `
async function прогон(){
  const out = {};
  const какой = d => d === _dayIsoFor(0) ? 'сегодня' : d === _dayIsoFor(1) ? 'вчера' : String(d);
  const последний = () => { const q = запросы.filter(x => x.path === '/api/owner/stock/order').pop(); return q ? какой(q.day) : 'не спрашивали'; };
  const на_экране = () => ORD && ORD.d ? [ORD.d.day === DATA.today.day ? 'новая' : ORD.d.day === DATA.yesterday.day ? 'вчерашняя' : 'другая', _ordPhase(ORD.d).t] : null;
  const сброс = () => { запросы.length = 0; видели.length = 0; ORD = null; ACC_ORDER = null; ACC_SUP = null; экран = ''; бросить_XS = false; XS = null; };

  // Путь владельца: в «Расходах смены» смотрели вчера, потом «Закупка» → «Барракуда» → «Заявка» → назад.
  for(const off of [1, 0]){
    const k = off ? 'вчера_в_другом_разделе' : 'день_не_трогали';
    DAY_OFFSET = off; сброс(); ORD_BRANCH = null;
    await accOrder();
    out[k + ':вход'] = [последний(), видели[видели.length - 1], на_экране()];
    ORD_BRANCH = 'bar';                        // открыли «Барракуду»: ordHub ставит ветку
    await accOrder();                          // «назад» со страницы «Заявка» (ACC_BACK = accOrder)
    out[k + ':назад в Барракуду'] = [последний(), видели[видели.length - 1], на_экране()];
    ORD_BRANCH = 'extra';
    await accOrder();                          // «назад» в «Другие базы»
    out[k + ':назад в Другие базы'] = [последний(), видели[видели.length - 1], на_экране()];
    // Обновление открытой страницы раз в 30 с: «Барракуда» на экране.
    сброс(); ORD_BRANCH = 'bar'; await accOrder(); запросы.length = 0; экран = 'hub';
    ORD.d = DATA.today; ACC_ORDER = DATA.today;
    await ordLiveTick();
    out[k + ':обновление открытой'] = [последний(), на_экране()];
    // «Другие базы», открытые раньше хаба: расчёт спрашивают сами.
    сброс(); await _ordEnsure();
    out[k + ':Другие базы без хаба'] = [последний(), на_экране()];
    сброс(); XS = {mode: 'free'}; бросить_XS = true; await xLoad();
    out[k + ':свободная заявка'] = [последний(), ACC_ORDER ? (ACC_ORDER.day === DATA.today.day ? 'новая' : 'вчерашняя') : null];
    // Плитки «Учёта»: расходы — за день в окошке, число на плитке «Закупка» — сегодняшней заявки.
    сброс(); await accLoadSummaries();
    const дни = p => запросы.filter(x => x.path === p).map(x => какой(x.day));
    out[k + ':плитка'] = [дни('/api/owner/stock/order'), дни('/api/owner/expenses'),
                          ACC_ORDER ? (ACC_ORDER.day === DATA.today.day ? 'новая' : 'вчерашняя') : null];
  }

  // Чек-лист: отметки заявки — под день, который назвал сервер.
  const отметка = async (ckl, fn, on) => { запросы.length = 0; CKL = ckl; await fn(on);
    const q = запросы.find(x => x.path === '/api/owner/checklist/mark'); return q ? q.body : null; };
  const A = {day: 'D0', order_mark_day: 'D1', rows: []}, B = {day: 'D0', rows: []};
  out['чек:снять отметку'] = await отметка({...A, order_sent: true}, chkOrderSent, false);
  out['чек:отправил'] = await отметка(A, chkOrderSent, true);
  out['чек:не заказываем'] = await отметка(A, chkOrderSkip, true);
  out['чек:прежний сервер'] = await отметка(B, chkOrderSent, true);
  const кнопки = ckl => { CKL = ckl; return chkRowAct({id: 'order_sent'}).split('<' + '/span>')
    .map(s => s.slice(s.lastIndexOf('>') + 1)).filter(Boolean); };
  out['чек:кнопки не отправлена'] = кнопки(A);
  out['чек:кнопки отправлена'] = кнопки({...A, order_sent: true});
  out['чек:кнопки магазин ответил'] = кнопки({...A, order_sent: true, order_answered: true});
  out['чек:кнопки не заказываем'] = кнопки({...A, order_skip: true});
  return out;
}
return прогон();
`;
new Function('DATA', обвязка + код + сценарии)(DATA)
  .then(out => console.log(JSON.stringify(out)))
  .catch(e => console.log(JSON.stringify({error: String(e && e.stack || e).slice(0, 400)})));
"""


def страница(ответы):
    with tempfile.TemporaryDirectory() as tmp:
        js, data = os.path.join(tmp, "page.js"), os.path.join(tmp, "data.json")
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        open(data, "w", encoding="utf-8").write(json.dumps(ответы, ensure_ascii=False))
        r = subprocess.run(["node", js, PAGE, data], capture_output=True, text=True, timeout=90)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stderr or r.stdout or "узел ничего не ответил")[-400:]}


async def main():
    now = datetime.now(orr.DUBAI_TZ)
    day = orr._biz_day_start(now).date().isoformat()
    вчера, завтра = сутки(day, -1), сутки(day, 1)
    oid = list(orr.OFFICE_IDS)
    C = lambda o: orr.OFFICE_CODES.get(o, o)
    H = orr._day_human
    # Вчерашнюю собрали под утро этих суток, новую — две минуты назад; ответ магазина на
    # вчерашнюю — между ними, на новую — минуту назад.
    утром = (orr._biz_day_start(now) - timedelta(hours=4)).astimezone(timezone.utc)
    сейчас = datetime.now(timezone.utc)
    только_что = сейчас - timedelta(minutes=2)
    SR.base_drop()
    pid = next(iter(SR._catalog()))

    print("── A. утро: вчерашняя заявка отработана, собрали новую ─────────")
    db._db = AsyncMongoMockClient()["ambar_order_fresh_a"]
    await собери(вчера, утром, pid)
    await db.checklist_set(day, "order_sent", True, "1")
    await db._db.supplies.insert_one(
        {"_id": "S-old", "at": утром + timedelta(minutes=1), "status": "done", "day": day, "kind": "main",
         "items": [], "tasks": {oid[0]: задача("Водитель А", done=True)}})
    d = await лист(); r = одна(d, "order_sent")
    eq("A1 новую ещё не собрали — строка про вчерашнюю: магазин ответил, сделано",
       (r.get("s"), r.get("state")), ("магазин ответил · заявки у всех районов", "done"))
    eq("A1a и приёмка по ней закрыта", [(x["s"], x["state"], x.get("sid")) for x in все(d, "supply_in")],
       [("приём закрыт", "done", "S-old")])
    eq("A1b её отметки — под этими сутками",
       (d.get("order_sent"), d.get("order_answered"), d.get("order_mark_day")), (True, True, day))

    await собери(day, только_что, pid)
    d = await лист(); r = одна(d, "order_sent")
    eq("A2 собрали новую — строка про неё: не отправлена, без галочки, ведёт в заявку",
       (r.get("t"), r.get("s"), r.get("state") == "done", r.get("go")),
       ("Заявка в магазин", "не отправлена", False, "order"))
    # С 14 дек 2026 собранная и не отправленная заявка красная сразу, а не с полудня дня
    # закупки (tools/test_chk_order_built.py); срок строки — прежний.
    eq("A2a срок — от дня её закупки; собрана и не отправлена — красная «пора» сразу",
       (r.get("state"), (r.get("due_at") or "")[:16]), ("now", f"{завтра}T15:00"))
    eq("A2b «приём закрыт» вчерашней в списке больше нет", все(d, "supply_in"), [])
    eq("A2c кнопки строки — про новую: не отправлена, магазин не отвечал, отметки под днём закупки",
       (d.get("order_sent"), d.get("order_answered"), d.get("order_skip"), d.get("order_mark_day")),
       (False, False, False, завтра))
    eq("A2d в счёте шапки она не сделанная",
       d["counts"]["done"] == sum(1 for x in d["rows"] if x["state"] == "done") and r in
       [x for x in d["rows"] if x["state"] != "done"], True)
    ответы = {"today": await заявка(day), "yesterday": await заявка(вчера)}
    eq("A2e страница заявки говорит то же: новая собрана и не отправлена, вчерашняя отработана",
       [(x.get("day"), x.get("buy_day"), x.get("phase"), x.get("sent")) for x in ответы.values()],
       [(day, завтра, "asked", False), (вчера, day, "done", True)])

    st = await отметь(d, "order_sent", True)
    d = await лист(); r = одна(d, "order_sent")
    eq("A3 «Отправил в магазин» — строка: отправлена, ждём ответ магазина",
       (st, r.get("s"), r.get("state"), d.get("order_sent")),
       (200, "отправлена · ждём ответ магазина", "soon", True))
    eq("A3a отметка легла под день закупки новой заявки",
       сделано((await db.checklist_get(завтра)).get("order_sent")), True)
    z = await заявка(day)
    eq("A3b страница заявки: ожидает ответа магазина", (z.get("phase"), z.get("sent")), ("asked", True))
    o = одна(d, "order_ops")
    eq("A3c «Заявку не редактировали» — про ту же заявку и ту же отметку",
       (o.get("order_day"), o.get("s"), o.get("state")),
       (day, f"операторы · на {H(завтра)} · отправлена в магазин", "late"))

    st = await отметь(d, "order_sent", False)
    d = await лист(); r = одна(d, "order_sent")
    eq("A4 «Снять отметку» — снова не отправлена", (st, r.get("s"), d.get("order_sent")),
       (200, "не отправлена", False))
    eq("A4a снята у новой, у вчерашней отметка на месте",
       (сделано((await db.checklist_get(завтра)).get("order_sent")),
        сделано((await db.checklist_get(day)).get("order_sent"))), (False, True))

    st = await отметь(d, "order_skip", True)
    d = await лист(); r = одна(d, "order_sent")
    eq("A5 «Сегодня не заказываем» по новой — зелёная «сегодня заявки нет»",
       (st, r.get("s"), r.get("state"), d.get("order_skip")), (200, "сегодня заявки нет", "done", True))
    eq("A5a отметка под днём закупки, под сутками чек-листа её нет; строки операторов нет",
       (сделано((await db.checklist_get(завтра)).get("order_skip")),
        сделано((await db.checklist_get(day)).get("order_skip")), одна(d, "order_ops")), (True, False, {}))
    await отметь(d, "order_skip", False)
    eq("A5b «Вернуть заявку» — снова не отправлена", одна(await лист(), "order_sent").get("s"), "не отправлена")

    dv = (await зови(orr.handle_checklist, f"/api/owner/checklist?day={вчера}"))[1]
    eq("A5c чек-лист прошедшего дня — о заявке, собранной в его конце: её отметки, её приёмка",
       (dv.get("day"), одна(dv, "order_sent").get("s"), dv.get("order_mark_day"),
        [(x["s"], x.get("sid")) for x in все(dv, "supply_in")]),
       (вчера, "магазин ответил · заявки у всех районов", day, [("приём закрыт", "S-old")]))

    await db._db.supplies.insert_one(
        {"_id": "S-new", "at": сейчас - timedelta(minutes=1), "status": "open", "day": завтра, "kind": "main",
         "items": [], "tasks": {oid[0]: задача("Водитель А"), oid[1]: задача()}})
    d = await лист(); r = одна(d, "order_sent")
    eq("A6 магазин ответил на новую — строка зелёная, кнопок больше нет",
       (r.get("s"), r.get("state"), d.get("order_answered")),
       ("магазин ответил · заявки у всех районов", "done", True))
    eq("A6a приёмка по ней — своей строкой, по сроку своего дня",
       [(x["s"], x.get("sid"), x["state"]) for x in все(d, "supply_in")],
       [(f"Барракуда {H(завтра)} · не закрыты {C(oid[0])}, {C(oid[1])} · без водителя 1", "S-new", "soon")])
    eq("A6b страница заявки: магазин ответил", (await заявка(day)).get("phase"), "answered")

    print("── B. приёмка по вчерашней ещё идёт, а новую уже собрали ───────")
    db._db = AsyncMongoMockClient()["ambar_order_fresh_b"]
    await собери(вчера, утром, pid)
    await db.checklist_set(day, "order_sent", True, "1")
    await db._db.supplies.insert_one(
        {"_id": "S-old", "at": утром + timedelta(minutes=1), "status": "open", "day": day, "kind": "main",
         "items": [], "tasks": {oid[0]: задача("Водитель А", done=True), oid[1]: задача("Водитель Б")}})
    await собери(day, только_что, pid)
    d = await лист()
    eq("B1 «Заявка в магазин» — про новую", (одна(d, "order_sent").get("s"), d.get("order_mark_day")),
       ("не отправлена", завтра))
    eq("B2 незакрытая приёмка вчерашней — своей строкой",
       [(x["s"], x.get("sid")) for x in все(d, "supply_in")],
       [(f"Барракуда {H(day)} · не закрыт {C(oid[1])}", "S-old")])

    print("── C. до сборки и после десяти утра ────────────────────────────")
    ход = getattr(orr, "_chk_order", None)        # на прежнем коде её нет — пункты упадут, а не тест
    после = await ход(завтра, await db.checklist_get(завтра)) if ход else {}
    eq("C1 с десяти утра сутки — день закупки: заявка та же, отметки под тем же днём",
       (после.get("oday"), после.get("buy"), после.get("fresh")), (day, завтра, False))
    await db._db.zayavki.delete_one({"_id": day})
    d = await лист()
    eq("C2 новую ещё не собрали — строка про вчерашнюю, отметки под этими сутками",
       (одна(d, "order_sent").get("s"), d.get("order_sent"), d.get("order_mark_day")),
       (f"магазин ответил · заявки у всех районов", True, day))
    db._db = AsyncMongoMockClient()["ambar_order_fresh_c"]
    d = await лист()
    eq("C3 заявок не было вовсе — не отправлена, отметки под этими сутками",
       (одна(d, "order_sent").get("s"), d.get("order_sent"), d.get("order_mark_day")), ("не отправлена", False, day))

    print("── D. страница ─────────────────────────────────────────────────")
    out = страница(ответы)
    eq("D0 страница исполняется", out.get("error"), None)
    новая, ждёт = "новая", "Ожидает отправки в магазин"
    for k, слова in (("вчера_в_другом_разделе", "в другом разделе день пролистан на вчера"),
                     ("день_не_трогали", "день нигде не трогали")):
        eq(f"D1 {слова}: вход в «Закупку» спрашивает сегодняшнюю заявку — новая, ждёт отправки",
           out.get(k + ":вход"), ["сегодня", "pick", [новая, ждёт]])
        eq(f"D2 {слова}: «назад» из заявки в «Барракуду» — та же новая",
           out.get(k + ":назад в Барракуду"), ["сегодня", "hub", [новая, ждёт]])
        eq(f"D3 {слова}: «назад» в «Другие базы» — та же новая",
           out.get(k + ":назад в Другие базы"), ["сегодня", "extra", [новая, ждёт]])
        eq(f"D4 {слова}: открытая «Барракуда» обновляется сегодняшней заявкой",
           out.get(k + ":обновление открытой"), ["сегодня", [новая, ждёт]])
        eq(f"D5 {слова}: «Другие базы» без хаба считают от сегодняшней",
           out.get(k + ":Другие базы без хаба"), ["сегодня", [новая, ждёт]])
        eq(f"D6 {слова}: свободная заявка берёт каталог сегодняшней",
           out.get(k + ":свободная заявка"), ["сегодня", новая])
        eq(f"D6a {слова}: плитка «Закупка» на «Учёте» — сегодняшняя заявка, расходы — за день в окошке",
           out.get(k + ":плитка"), [["сегодня"], ["вчера" if k.startswith("вчера") else "сегодня"], новая])
    eq("D7 «Снять отметку» уходит под день, названный сервером",
       out.get("чек:снять отметку"), {"day": "D1", "item": "order_sent", "done": False})
    eq("D7a «Отправил в магазин» — туда же", out.get("чек:отправил"), {"day": "D1", "item": "order_sent", "done": True})
    eq("D7b «Сегодня не заказываем» — туда же", out.get("чек:не заказываем"),
       {"day": "D1", "item": "order_skip", "done": True})
    eq("D7c сервер дня не назвал — под сутки чек-листа, как раньше",
       out.get("чек:прежний сервер"), {"day": "D0", "item": "order_sent", "done": True})
    eq("D8 кнопки строки: не отправлена / отправлена / магазин ответил / не заказываем",
       [out.get("чек:кнопки " + k) for k in ("не отправлена", "отправлена", "магазин ответил", "не заказываем")],
       [["Отправил в магазин", "Сегодня не заказываем"], ["Снять отметку"], [], ["Вернуть заявку"]])

    print("ИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
