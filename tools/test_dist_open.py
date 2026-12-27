"""STAR → «Выручка»: вкладка «Распределение» открывается всегда (владелец, 27 дек 2026, снимок
«0 из 5 районов» с подсказкой «Сначала получите выручку»: «я же просил чтобы туда все равно можно
было зайти и было написано просто нечего на распределять / там же даже … картинку мы делали / щас че
… снова не пускает»).

Правило. Распределять есть что или нет — нажатие на вкладку открывает этап «Распределение». Готовых
дней нет — на нём картинка и «Пока нечего распределять»; на самой вкладке — «Нечего распределять», без
замка. Распределить несобранное по-прежнему нельзя: такого дня на этапе нет, и сервер его не
подтверждает.

  А. Настоящие ручки на базе в памяти, шесть состояний: вчера не сдал ни один район, а сегодняшняя
     смена идёт (случай владельца), сдал один из пяти, сдали все, день распределён и ждём
     сегодняшний, распределено всё, выручки нет совсем. Несобранный день сервер не подтверждает
     (409 not_collected).
  Б. Страница — настоящие функции owner/index.html в node на этих ответах: вид вкладки, нажатие, что
     на этапе, сводка сверху, подсказки, назад на «Сбор»; вход сразу на этап (из чек-листа, «Кассы
     дня», «Истории»); книга молчит или упала — картинка всё равно сразу, раз распределять нечего.
     И обратное: собрано — «нечего» не сказано ни на миг. Вкладку нажали, пока «Получил» последнего
     района ещё пишется; книгу сервер считал ещё до «Получил»; последний район отметили с другого
     телефона; книга не пришла; день через первое число месяца. И два «назад» подряд, пока страница
     перечитывается: она не встаёт поверх того, куда ушли.
  В. Чуткость: порчи страницы. Поймана — только провалом пункта, а не тем, что прогон упал.

Люди и деньги выдуманы, районы настоящие.

    python3 tools/test_dist_open.py
"""
import asyncio, json, os, re, subprocess, sys, tempfile, time
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_chk_dist as T                                           # noqa: E402  (глушит токены и базу, ставит выдуманный состав)
from aiohttp import web                                             # noqa: E402
from aiohttp.test_utils import TestClient, TestServer               # noqa: E402
from mongomock_motor import AsyncMongoMockClient                    # noqa: E402

db, own, fr = T.db, T.own, T.fr
КАРТИНКА = "/owner/distribution-empty-v4.webp"
FAIL: list = []
ТИХО = [False]
N = [0]


def eq(имя, дали, ждём):
    ок = дали == ждём
    N[0] += 1
    if not ТИХО[0]:
        print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


# ── А. сервер ────────────────────────────────────────────────────────────────
ВЧЕРА = [("jvc", "Артём", 4100), ("bbay", "Денис", 9300), ("silicon", "Игнат", 2700),
         ("alguses", "Лев", 1600), ("tecom", "Виктор", 2200)]


async def сервер():
    while T.у_границы():
        await asyncio.sleep(5)
    fx = {}
    if not ТИХО[0]:
        print("── А. сервер ─────────────────────────────────────────────────────")
    await цепочка(fx, смена_идёт=True)
    await цепочка(fx, смена_идёт=False)
    return fx


async def цепочка(fx, смена_идёт):
    """Вечер владельца: вчерашняя выручка у пяти районов, сегодняшняя смена идёт и первый заказ уже
    есть. Без смены — тот же вчерашний день и ничего больше."""
    db._db = AsyncMongoMockClient()[f"ambar_dist_open_{time.time_ns()}"]
    db._ORDERS_WIN.clear()
    import fin_start
    ДЕНЬ = fr._biz_day()
    D1 = (datetime.strptime(ДЕНЬ, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
    fx.update(day=ДЕНЬ, D1=D1)
    await fin_start.set_day((datetime.strptime(ДЕНЬ, "%Y-%m-%d") - timedelta(days=5)).strftime("%Y-%m-%d"), "тест")
    for s in T.СОСТАВ:
        for n in s["drivers"]:
            await db.driver_add(n, s["district"], 1)
    await T.staff.sync(force=True)
    app = web.Application()
    fr.setup(app); own.setup(app)
    async with TestClient(TestServer(app)) as cl:
        H = {"Authorization": "tma 1"}

        async def get(p, **q):
            r = await cl.get(p, params=q, headers=H)
            return await r.json()

        async def post(p, b):
            r = await cl.post(p, json=b, headers=H)
            return r.status, await r.json()

        async def снять(имя):
            книги = {}
            for m in {ДЕНЬ[:7], D1[:7]}:
                книги[m] = await get(T.BOOK, month=m)
            fx[имя] = {"cr": await get(T.ROUND, day=ДЕНЬ), "books": книги}

        async def получил(oid):
            st, r = await post(T.MARK, {"day": ДЕНЬ, "item": f"cash:{oid}", "done": True, "as": "Савва"})
            assert st == 200, (st, r)

        async def подтвердить():
            b = next((x for x in (await get(T.BOOK, month=D1[:7])).get("days") or [] if x.get("day") == D1), {})
            return await post(T.OK, {"day": D1, "aside": b.get("aside") or 0, "collected": b.get("collected") or 0, "as": "Савва"})

        дни = lambda имя: [(x["day"], x["ready"], len(x["wait"])) for x in fx[имя]["cr"]["days"]]
        if not смена_идёт:
            await снять("пусто")
            eq("А1 без единого заказа дней нет", дни("пусто"), [])
        for i, (oid, кто, сумма) in enumerate(ВЧЕРА):
            await T.заказ(i + 1, D1, oid, кто, сумма)
        if not смена_идёт:
            for oid, *_ in ВЧЕРА:
                await получил(oid)
            st, r = await подтвердить()
            await снять("распределено_всё")
            eq("А2 собрали и распределили вчерашний день, больше ничего нет", (st, bool(r.get("ok")), дни("распределено_всё")),
               (200, True, [(D1, True, 0)]))
            return
        for s in T.СОСТАВ:                               # операторы открыли сегодняшнюю смену
            await db._db.shift_opens.insert_one({"day": ДЕНЬ, "district": s["district"], "at": datetime.now(timezone.utc),
                                                 "drivers": {n: True for n in s["drivers"]}})
        await T.заказ(9, ДЕНЬ, "jvc", "Богдан", 700)
        await снять("не_сдали")
        cr = fx["не_сдали"]["cr"]
        eq("А3 случай владельца: сдали 0 из 5 районов, вчерашний день ждёт всех пятерых, сегодняшний — идёт",
           (cr["done"], cr["need"], дни("не_сдали")), (0, 5, [(D1, False, 5), (ДЕНЬ, False, 1)]))
        st, r = await подтвердить()
        eq("А4 несобранный день сервер не распределяет", (st, r.get("error"), len(r.get("wait") or [])), (409, "not_collected", 5))
        await получил("jvc")
        await снять("сдал_один")
        eq("А5 сдал один из пяти — вчерашний день ждёт четверых", дни("сдал_один"), [(D1, False, 4), (ДЕНЬ, False, 1)])
        for oid, *_ in ВЧЕРА[1:-1]:
            await получил(oid)
        await снять("сдали_почти_все")
        await получил(ВЧЕРА[-1][0])
        await снять("сдали_все")
        eq("А6 сдали все — вчерашний день готов", дни("сдали_все"), [(D1, True, 0), (ДЕНЬ, False, 1)])
        st, r = await подтвердить()
        await снять("распределён")
        eq("А7 распределили вчерашний — сегодняшний ждёт", (st, bool(r.get("ok")), дни("распределён")),
           (200, True, [(D1, True, 0), (ДЕНЬ, False, 1)]))


# ── Б. страница ──────────────────────────────────────────────────────────────
УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const DATA = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const нет = [];
const надо = (re, что) => { const m = src.match(re); if(!m) нет.push(что); return m ? m[0] : ''; };
const fn = (имя, async_) => надо(new RegExp('\\n' + (async_ ? 'async ' : '') + 'function ' + имя + '\\([^)]*\\)\\{[\\s\\S]*?\\n\\}\\n'), имя);
const fn1 = имя => надо(new RegExp('\\nfunction ' + имя + '\\([^)]*\\)\\{[^\\n]*\\}\\n'), имя);
const код = [
  fn1('escS'), fn('pluralize'), надо(/\nconst LUC = \{[\s\S]*?\n\};\n/, 'LUC'), fn('luc'),
  надо(/\nconst SDC_GOT = [^\n]*\n/, 'SDC_GOT'),
  надо(/\nlet CR = null[^\n]*\n/, 'CR'), надо(/\nlet CRD = \{[^\n]*\n/, 'CRD'), надо(/\nlet CR_GO = 0;\n/, 'CR_GO'),
  надо(/\nlet CR_DIRECT = false;\n/, 'CR_DIRECT'), надо(/\nlet CR_POS = 0;\n/, 'CR_POS'),
  fn('crHistBlank'), надо(/\nlet CRH = crHistBlank\(\);\n/, 'CRH'),
  fn('accCashRound', true), fn('crSteps'), fn('crStepsPaint'), fn('crStage'), fn('crDist', true), fn('crDistBack'), fn('crDistRender'),
  fn('crDistState'), fn('crDistDays'), fn1('crWait'), fn1('crDayInfo'), fn1('crDayReady'), fn1('crDistBook'),
  fn1('crDayBookWait'), fn1('crDayOpen'), fn('sdcStage'), fn('sdcDock'), fn('sdcEdge'), fn1('sdcMoney'),
  fn('crRender'), fn('sdcOrder'), fn('crBookDrop'), fn('crToggle', true), fn('fbLoad', true), fn('fbApply'),
  fn1('fbBook'), fn1('fbDayOf'), fn1('fbStale'),
  // Своё у прежней страницы (подсказка «Сначала получите выручку») и своё у нынешней (книга по сбору): чего нет —
  // того и не берём, тогда на прежней странице проваливаются сами пункты, а не прогон.
  ...['crWaitTxt', 'crDayWait', 'crDayCodes', 'crBookMonths', 'crDistPrefetch', 'crBookOld', 'crBookGet', 'crBookLoad'].map(имя =>
    (src.match(new RegExp('\\n(?:async )?function ' + имя + '\\([^)]*\\)\\{[^\\n]*\\}\\n')) || src.match(new RegExp('\\n(?:async )?function ' + имя + '\\([^)]*\\)\\{[\\s\\S]*?\\n\\}\\n')) || [''])[0]),
  (src.match(/\nlet CR_BOOK = 0;[^\n]*\n/) || ['\nlet CR_BOOK = 0;\n'])[0],
].join('\n');
if(нет.length){ console.log(JSON.stringify({error: 'на странице нет: ' + нет.join(', ')})); process.exit(0); }

const обвязка = `
const тик = async () => { for(let i = 0; i < 25; i++) await new Promise(r => setImmediate(r)); };
let CRV = {open: false}, страниц = 0;
let элементы = {}, подсказки = [], сбой = 0, КНИГА = 'есть', ответ = null, ПОСЛЕ = null, запросов = 0;
function элемент(id){
  if(!элементы[id]){
    const cls = new Set();
    элементы[id] = {id, innerHTML: '', textContent: '', hidden: false, scrollTop: 0, dataset: {}, isConnected: true,
      classList: {add: (...a) => a.forEach(x => cls.add(x)), remove: (...a) => a.forEach(x => cls.delete(x)), contains: x => cls.has(x),
                  toggle: (x, on) => { if(on === undefined ? !cls.has(x) : on) cls.add(x); else cls.delete(x); }}};
  }
  return элементы[id];
}
const document = {getElementById: элемент, querySelector: () => null, querySelectorAll: () => []};
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, selectionChanged(){}, notificationOccurred(){}}}};
let ACC_VIEW = 'cashround', ACC_BACK = null, CKL = null, CRB = {open: false}, SDC = {stage: 0};
const FB = {months: {}, at: {}, flight: {}, seq: 0, applied: 0, month: ''}, FB_TTL = 60000, ДЕНЬ = DATA.day;
function walStale(){} function fbMonthNow(){ return ДЕНЬ.slice(0, 7); }
const fmt = n => String(Math.round(n)).replace(/\\B(?=(\\d{3})+(?!\\d))/g, ' '), fbFmt = fmt;
function _setText(){} function _toast(t){ подсказки.push(t); } function _dayName(d){ return d; } function accDay(){ return ДЕНЬ; }
function loadFail(){ сбой++; return '<div class="lf"></div>'; }
function sdcMount(){ страниц++; } function crDistBind(){}
function sfyPendRow(b){ return '<article data-pend="' + b.day + '"></article>'; }
function sdcNoneRow(x){ return '<article data-none="' + x.day + '"></article>'; }
// вид районов здесь не нужен (он — в test_collection_order.py)
function sdcDistrict(){ return ''; } function sdcLaterAll(){ return ''; } function sdcEven(){} function _dayIsoFor(){ return '0000-00-00'; }
let ЖДЁМ = {};
// запрос, ответ на который придёт, когда скажем: ворота('сбор') → … → открыть('сбор')
function ворота(имя){ let ок; const p = new Promise(r => { ок = r; }); ЖДЁМ[имя] = {p, ок}; }
function открыть(имя){ const w = ЖДЁМ[имя]; delete ЖДЁМ[имя]; w.ок(); }
// Сервер: ответ — каким он был в минуту запроса, приходит — когда откроют ворота. «Получил» легло — дальше отвечает по-новому.
const копия = v => JSON.parse(JSON.stringify(v));
const ownerApi = {async ownerFetch(path, opt){
  if(path === '/api/owner/checklist/mark'){ ответ = ПОСЛЕ || ответ; return {ok: true}; }
  if(path === '/api/owner/cash-round'){
    const r = копия(ответ.cr); if(ЖДЁМ.сбор) await ЖДЁМ.сбор.p;
    if(КНИГА === 'нет сети') throw new Error('сеть');
    return r;
  }
  if(path !== '/api/owner/finance/book') throw new Error(path);
  запросов++;
  const m = opt.params.month, r = копия(ответ.books[m] || {month: m, days: []}), как = КНИГА;
  if(ЖДЁМ.книга) await ЖДЁМ.книга.p;
  if(как === 'молчит') return new Promise(() => {});
  if(как === 'упала') throw new Error('книга');
  return r;
}};
const текст = h => h.replace(/<[^>]+>/g, ' ').replace(/\\s+/g, ' ').trim();
function вкладка(){
  const b = (элемент('sdcSteps').innerHTML.match(/<button id="sc-tab-distribution"[\\s\\S]*?<\\/button>/) || [''])[0];
  return {номер: текст((b.match(/<span class="sc-step-number">([\\s\\S]*?)<\\/span>/) || ['', '?'])[1]) || (b.includes('lucide-check') ? 'галочка' : 'значок'),
          подпись: текст((b.match(/<small>([\\s\\S]*?)<\\/small>/) || ['', '?'])[1]),
          заперта: /aria-disabled|disabled/.test(b) || b.includes('lucide-lock'), выбрана: b.includes('aria-selected="true"')};
}
function этап(){
  const h = элемент('sc-distribution').innerHTML, с = элемент('sdcDock');
  return {открыт: !!CRD.open && SDC.stage === 2 && !элемент('sc-distribution').hidden && элемент('sc-collection').hidden,
          картинка: (h.match(/<img src="([^"]*)"/) || ['', ''])[1], заголовок: текст((h.match(/<h2>([\\s\\S]*?)<\\/h2>/) || ['', ''])[1]),
          подпись: текст((h.match(/<\\/h2><p>([\\s\\S]*?)<\\/p>/) || ['', ''])[1]), загрузка: h.includes('Загрузка'), сбой,
          к_подтверждению: (h.match(/data-pend=/g) || []).length, сводка: с.hidden ? '' : элемент('sdcDockSum').textContent, подсказки: подсказки.slice()};
}
async function страница(имя, книга, сразу){
  элементы = {}; подсказки = []; сбой = 0; КНИГА = книга || 'есть'; ответ = DATA[имя];
  CR = null; CRD = {open: false, edit: null, busy: false, back: null}; SDC = {stage: 0}; CR_POS = 0; ACC_BACK = null; CR_GO = 0; CR_DIRECT = false;
  Object.assign(FB, {months: {}, at: {}, flight: {}, seq: 0, applied: 0}); ACC_VIEW = 'cashround'; CR_BUSY = false; CR_BOOK = 0; ЖДЁМ = {}; ПОСЛЕ = null; запросов = 0;
  if(книга === 'придержать'){ КНИГА = 'есть'; ворота('книга'); }
  if(сразу){ CR_GO = 2; CR_DIRECT = сразу === 'чек-лист'; }
  accCashRound(); await тик();
}
`;
const сценарии = `
const out = {};
for(const имя of ['не_сдали', 'сдал_один', 'сдали_все', 'распределён', 'распределено_всё', 'пусто']){
  await страница(имя);
  const o = out[имя] = {до: вкладка(), был_сбор: SDC.stage === 1 && !CRD.open};
  crStage(2); await тик();
  o.этап = этап(); o.после = вкладка();
  crStage(2); await тик(); o.ещё_раз = этап();
  crStage(1); await тик(); o.назад = {сбор: !CRD.open && SDC.stage === 1 && !элемент('sc-collection').hidden, вкладка: вкладка(), сводка: !элемент('sdcDock').hidden};
  crStage(2); await тик(); o.снова = этап().открыт;
}
await страница('не_сдали', 'молчит'); crStage(2); await тик(); out.книга_молчит = этап();
await страница('не_сдали', 'упала'); crStage(2); await тик(); out.книга_упала = этап();
await страница('сдали_все', 'молчит'); crStage(2); await тик(); out.ждём_книгу = этап();
await страница('не_сдали', '', 'чек-лист'); out.сразу = {этап: этап(), назад_в_чек_лист: ACC_BACK === null, помнит: !!CRD.direct};
await страница('не_сдали', '', 'касса'); out.из_кассы = {этап: этап().открыт, назад: ACC_BACK ? ACC_BACK.name : null};
// Остался последний район: «Получил» нажали, и сразу — «Распределение».
const последний = () => CR.districts.find(x => !x.empty && !x.done).id;
{ // запись ещё в пути; потом легла, а книга — в пути; потом пришла
  await страница('сдали_почти_все'); ПОСЛЕ = DATA.сдали_все; const o = out.получил = {};
  ворота('сбор'); ворота('книга'); запросов = 0;
  crToggle(последний()); await тик(); crStage(2); await тик(); o.нажали = этап(); o.вкладка0 = вкладка();
  открыть('сбор'); await тик(); o.записано = этап(); o.вкладка1 = вкладка();
  открыть('книга'); await тик(); o.пришла = этап(); o.вкладка2 = вкладка(); o.запросов = запросов;
}
{ // то же, а смотрят на «Сбор»: подпись второй вкладки
  await страница('сдали_почти_все'); ПОСЛЕ = DATA.сдали_все; const o = out.на_сборе = {до: вкладка()};
  ворота('книга'); crToggle(последний()); await тик(); o.записано = вкладка();
  crStage(2); await тик(); o.зашли = этап();
  открыть('книга'); await тик(); o.пришла = этап(); o.вкладка = вкладка();
}
{ // страницу только открыли, книга ещё считается по-старому, а «Получил» уже легло
  ответ = DATA.сдали_почти_все; await страница('сдали_почти_все', 'придержать'); ПОСЛЕ = DATA.сдали_все; const o = out.старый_ответ = {};
  crToggle(последний()); await тик(); crStage(2); await тик(); o.записано = этап();
  открыть('книга'); await тик(); o.пришла = этап(); o.вкладка = вкладка(); o.запросов = запросов;
}
{ // пока смотрели «Распределение», последний район отметили с другого телефона: «Сбор» и сразу назад
  await страница('сдали_почти_все'); crStage(2); await тик(); const o = out.с_другого = {};
  ответ = DATA.сдали_все; ворота('сбор'); crStage(1); await тик(); crStage(2); await тик(); o.до = этап();
  открыть('сбор'); await тик(); o.потом = этап(); o.вкладка = вкладка();
}
{ // собрано, а книга не пришла: экран сбоя, «Повторить» — день на месте
  await страница('сдали_почти_все'); ПОСЛЕ = DATA.сдали_все; crStage(2); await тик(); crStage(1); await тик(); const o = out.не_пришла = {};
  ворота('сбор'); crToggle(последний()); await тик(); crStage(2); await тик(); КНИГА = 'упала';
  открыть('сбор'); await тик(); o.сбой = этап(); КНИГА = 'есть'; сбой = 0;
  crDist(); await тик(); o.повторили = этап();
}
{ // сбор говорит «сдали», книга и во второй раз — «ждём» (выручку тут же вернули): верим книге, по кругу не спрашиваем
  await страница('сдали_почти_все'); запросов = 0; ответ = {cr: DATA.сдали_все.cr, books: DATA.сдали_почти_все.books};
  crStage(2); await тик(); crStage(1); await тик(); out.разошлись = {запросов, вкладка: вкладка()};
}
{ // «назад» с этапа и сразу ещё куда-то, пока «Сбор» перечитывается: страница не встаёт поверх
  const уйти = {чек_лист: () => { ACC_VIEW = 'checklist'; }, история: () => { CRH = {...crHistBlank(), open: true}; }, водитель: () => { CRV = {open: true, name: 'Лев'}; }};
  out.ушли = {};
  for(const [куда, f] of Object.entries(уйти)) for(const сеть of ['есть', 'нет сети']){
    CRV = {open: false}; await страница('не_сдали'); crStage(2); await тик(); ворота('сбор'); crStage(1); await тик();
    f(); страниц = 0; сбой = 0; элемент('accMid').innerHTML = 'чужая'; КНИГА = сеть; открыть('сбор'); await тик();
    out.ушли[куда + ', ' + сеть] = [страниц, сбой, элемент('accMid').innerHTML];
  }
  // остались — страница перечиталась; водитель, открытый и закрытый раньше, не мешает
  CRV = {open: true, name: 'Лев'}; страниц = 0; await страница('не_сдали'); out.остались = [страниц > 0, SDC.stage]; CRV = {open: false};
}
{ // из «Расходов смены» возвращаются мимо accOpen: дальше — как обычно
  await страница('сдали_почти_все'); ПОСЛЕ = DATA.сдали_все; ACC_VIEW = 'expenses'; accCashRound(); await тик();
  ворота('книга'); crToggle(последний()); await тик(); const o = out.из_расходов = {записано: вкладка()};
  открыть('книга'); await тик(); o.пришла = вкладка();
}
{ // 1 января: в руках 31 декабря и 1 января, книги двух месяцев
  const день = (day, base) => ({day, base, ok: false, cash_ready: true});
  DATA.новый_год = {cr: {day: '2027-01-01', today: '2027-01-01', need: 1, done: 1, districts: [], days: [
      {day: '2026-12-31', ready: true, wait: [], got: ['B1']}, {day: '2027-01-01', ready: true, wait: [], got: ['B1']}]},
    books: {'2026-12': {month: '2026-12', days: [день('2026-12-31', 4000)]}, '2027-01': {month: '2027-01', days: [день('2027-01-01', 3000)]}}};
  await страница('новый_год'); const o = out.новый_год = {вкладка: вкладка(), запросов};
  crStage(2); await тик(); o.этап = этап();
}
return out;
`;
(async () => {
  try{
    const f = new (Object.getPrototypeOf(async function(){}).constructor)('DATA', обвязка + код + сценарии);
    console.log(JSON.stringify(await f(DATA)));
  }catch(e){ console.log(JSON.stringify({error: String(e && e.stack || e).slice(0, 700)})); }
})();
"""


def узел(fx, src):
    with tempfile.TemporaryDirectory() as tmp:
        js, data, page = (os.path.join(tmp, x) for x in ("page.js", "data.json", "index.html"))
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        open(page, "w", encoding="utf-8").write(src)
        open(data, "w", encoding="utf-8").write(json.dumps(fx, ensure_ascii=False, default=str))
        r = subprocess.run(["node", js, page, data], capture_output=True, text=True, timeout=60)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:                                               # noqa: BLE001
        return {"error": (r.stderr or r.stdout or "узел ничего не ответил")[-600:]}


def страница(fx, src):
    if not ТИХО[0]:
        print("── Б. страница ───────────────────────────────────────────────────")
    out = узел(fx, src)
    eq("Б0 страница исполняется", out.get("error"), None)
    if out.get("error"):
        return
    всего = sum(x[2] for x in ВЧЕРА)
    пусто = lambda подпись: {"открыт": True, "картинка": КАРТИНКА, "заголовок": "Пока нечего распределять", "подпись": подпись,
                             "загрузка": False, "сбой": 0, "к_подтверждению": 0, "сводка": "", "подсказки": []}
    вкл = lambda номер, подпись, выбрана=False: {"номер": номер, "подпись": подпись, "заперта": False, "выбрана": выбрана}
    for имя, слова in (("не_сдали", "ни один район не сдал (случай владельца)"), ("сдал_один", "сдал один из пяти")):
        o = out[имя]
        eq(f"Б1 {слова}: на вкладке «Нечего распределять», без замка", (o["был_сбор"], o["до"]), (True, вкл("2", "Нечего распределять")))
        eq(f"Б2 {слова}: нажали — этап открыт, картинка и «Пока нечего распределять», подсказок нет", o["этап"], пусто("Ждём выручку"))
        eq(f"Б3 {слова}: вкладка выбрана, второе нажатие ничего не меняет", (o["после"], o["ещё_раз"]),
           (вкл("2", "Нечего распределять", True), o["этап"]))
        eq(f"Б4 {слова}: вкладка «Сбор» возвращает к районам, сводки там нет, зайти можно снова", (o["назад"], o["снова"]),
           ({"сбор": True, "вкладка": вкл("2", "Нечего распределять"), "сводка": False}, True))
    o = out["сдали_все"]
    eq("Б5 сдали все: на вкладке сумма дня, на этапе день к подтверждению и сводка, картинки нет",
       (o["до"], o["этап"]["открыт"], o["этап"]["картинка"], o["этап"]["заголовок"], o["этап"]["к_подтверждению"], o["этап"]["сводка"]),
       (вкл("2", f"{T.деньги(всего)}"), True, "", "", 1, T.деньги(всего)[:-4]))
    o = out["распределён"]
    eq("Б6 вчерашний распределён, сегодняшняя смена идёт: «Ждём ещё 1 день», на этапе картинка и «Ждём выручку»", (o["до"], o["этап"]),
       (вкл("2", "Ждём ещё 1 день"), пусто("Ждём выручку")))
    o = out["распределено_всё"]
    eq("Б7 распределено всё: вкладка с галочкой «Подтверждено», на этапе картинка и «Выручка в сейфе»", (o["до"], o["этап"]),
       (вкл("галочка", "Подтверждено"), пусто("Выручка в сейфе")))
    o = out["пусто"]
    eq("Б8 выручки нет совсем: тоже открывается, «Выручки пока нет»", (o["до"], o["этап"]),
       (вкл("2", "Нечего распределять"), пусто("Выручки пока нет")))
    eq("Б9 книга молчит, а сдавать ещё не начали — картинка сразу, без «Загрузка…»", out["книга_молчит"], пусто("Ждём выручку"))
    eq("Б10 книга не загрузилась — то же, без экрана сбоя", out["книга_упала"], пусто("Ждём выручку"))
    o = out["ждём_книгу"]
    eq("Б11 а когда день готов, книгу ждём: «Загрузка…», не картинка", (o["открыт"], o["загрузка"], o["картинка"]), (True, True, ""))
    o = out["сразу"]
    eq("Б12 вход сразу на этап из чек-листа, распределять уже нечего: картинка, назад — в чек-лист",
       (o["этап"], o["назад_в_чек_лист"], o["помнит"]), (пусто("Ждём выручку"), True, True))
    eq("Б13 возврат из «Кассы дня» — на этап, назад оттуда — на «Сбор»", (out["из_кассы"]["этап"], out["из_кассы"]["назад"]), (True, "crDistBack"))
    день = lambda o: (o["открыт"], o["картинка"], o["к_подтверждению"], o["сводка"])
    готов, сумма = (True, "", 1, T.деньги(всего)[:-4]), вкл("2", T.деньги(всего), True)
    ждём = lambda o: (o["открыт"], o["загрузка"], o["картинка"], o["сводка"])
    в_пути = (True, True, "", "—")
    o = out["получил"]
    eq("Б14 «Получил» последнего района ещё пишется, а вкладку уже нажали: картинка", (o["нажали"], o["вкладка0"]),
       (пусто("Ждём выручку"), вкл("2", "Нечего распределять", True)))
    eq("Б15 записалось, книга в пути: на этапе «Загрузка…», на вкладке «Выручка дня» — не «нечего»", (ждём(o["записано"]), o["вкладка1"]),
       (в_пути, вкл("2", "Выручка дня", True)))
    eq("Б16 книга пришла: на том же этапе сам встал день, сводка и сумма на вкладке; запрос один", (день(o["пришла"]), o["вкладка2"], o["запросов"]),
       (готов, сумма, 1))
    o = out["на_сборе"]
    eq("Б17 то же, пока смотрят «Сбор»: подпись второй вкладки — «Нечего распределять», «Выручка дня», сумма; зашли в середине — «Загрузка…»",
       (o["до"], o["записано"], ждём(o["зашли"]), день(o["пришла"]), o["вкладка"]),
       (вкл("2", "Нечего распределять"), вкл("2", "Выручка дня"), в_пути, готов, сумма))
    o = out["старый_ответ"]
    eq("Б18 книгу сервер считал ещё до «Получил»: такой ответ не годится, спросили ещё раз — день на месте",
       (ждём(o["записано"]), день(o["пришла"]), o["вкладка"], o["запросов"]), (в_пути, готов, сумма, 2))
    o = out["с_другого"]
    eq("Б19 последний район отметили с другого телефона, книга в памяти свежая, но старая по сути: картинка сама сменилась днём",
       (o["до"], день(o["потом"]), o["вкладка"]), (пусто("Ждём выручку"), готов, сумма))
    o = out["не_пришла"]
    eq("Б20 собрано, а книга не пришла: экран сбоя, не картинка и не вечная «Загрузка…»; повторили — день",
       (o["сбой"]["сбой"] > 0, o["сбой"]["картинка"], o["сбой"]["загрузка"], день(o["повторили"])), (True, "", False, готов))
    o = out["разошлись"]
    eq("Б21 сбор и книга расходятся и после второго ответа: верим книге, запросов два, по кругу не идёт", (o["запросов"], o["вкладка"]["подпись"]),
       (2, "Нечего распределять"))
    eq("Б22 «назад» и сразу ещё куда-то на медленной сети: «Выручка» не встаёт поверх — ни страницей, ни экраном сбоя", out["ушли"],
       {f"{куда}, {сеть}": [0, 0, "чужая"] for куда in ("чек_лист", "история", "водитель") for сеть in ("есть", "нет сети")})
    eq("Б22a водителя открывали раньше и ушли с него по полосе вкладок — «Выручка» открывается", out["остались"], [True, 1])
    o = out["из_расходов"]
    eq("Б23 вернулись из «Расходов смены» и собрали последний район: подпись вкладки сама дошла до суммы", (o["записано"], o["пришла"]),
       (вкл("2", "Выручка дня"), вкл("2", T.деньги(всего))))
    o = out["новый_год"]
    eq("Б24 день через первое число: обе книги на месте, два дня и общая сумма, по одному запросу на месяц",
       (o["вкладка"], день(o["этап"]), o["запросов"]), (вкл("2", "7 000 AED"), (True, "", 2, "7 000"), 2))
    f = os.path.join(T.ROOT, КАРТИНКА.lstrip("/"))
    b = open(f, "rb").read(16) if os.path.exists(f) else b""
    eq("Б25 картинка лежит там, откуда её берёт страница", (b[:4], b[8:12]), (b"RIFF", b"WEBP"))
    eq("Б26 подсказки «Сначала получите выручку» на странице нет", "Сначала получите выручку: ${" in src, False)


# ── В. порчи ─────────────────────────────────────────────────────────────────
НАЖАЛИ = "  if(CRD.open) return;\n  crDist();\n}\n"
ПОДПИСЬ = "  const s2 = !CR ? '' : !st.known ? 'Выручка дня' : !st.ready.length ? 'Нечего распределять'\n"
КНОПКА = "aria-controls=\"sc-distribution\" data-stage=\"distribution\""
НОМЕР = "      st.done && stage !== 2 ? luc('check') : '2'}</span><span><strong>Распределение</strong>"
КНИГИ = "  try{ if(crDistDays().some(crDayReady)) await crBookGet(); }\n"
ЦИКЛ = "for(const m of crBookMonths()) for(let i = 0; i < 2 && crBookOld(m); i++) await fbLoad(m, true);"
СРОК = "  return fbStale(m) || crDistDays().some(d => d.slice(0, 7) === m && crDayReady(d) && crDayBookWait(d));\n"
ПУСТО = "  const empty = known && !st.pend.length\n"
ПОРЧИ = [
    ("вкладка снова не пускает, пока не сдали: подсказка вместо этапа",
     НАЖАЛИ, "  if(CRD.open) return;\n  if(!crDistState().ready.length){ _toast('Сначала получите выручку'); return; }\n  crDist();\n}\n"),
    ("не пускает молча", НАЖАЛИ, "  if(CRD.open || !crDistState().ready.length) return;\n  crDist();\n}\n"),
    ("вход сразу на этап остаётся на «Сборе»", "  if(go === 2){\n", "  if(go === 2 && crDistState().ready.length){\n"),
    ("на вкладке «После сбора»", ПОДПИСЬ, ПОДПИСЬ.replace("'Нечего распределять'", "'После сбора'")),
    ("на вкладке замок вместо номера", НОМЕР, НОМЕР.replace("st.done &&", "!st.ready.length ? luc('lock-keyhole') : st.done &&")),
    ("вкладка помечена недоступной", КНОПКА, "aria-controls=\"sc-distribution\"${st.ready.length ? '' : ' aria-disabled=\"true\"'} data-stage=\"distribution\""),
    ("картинки нет — одна «Загрузка…»", ПУСТО, "  const empty = false\n"),
    ("картинка и тогда, когда есть что подтверждать", ПУСТО, "  const empty = known\n"),
    ("без готовых дней ждём книгу", КНИГИ, "  try{ await crBookGet(); }\n"),
    ("«Получил» дописался, а открытый этап остался с картинкой", "  if(CRD.open) crDistRender();           //", "  //"),
    ("книга в пути, а вкладка говорит «нечего»", "  const coming = CR_BOOK > 0 && all.some(", "  const coming = false && all.some("),
    ("подписи раньше, чем книга пошла", "  crDistPrefetch();                      // до подписей: пока книга в пути, вкладка и этап знают, что она в пути\n  crStepsPaint();\n",
     "  crStepsPaint();\n  if(CRD.open) sdcStage(2);\n  setTimeout(crDistPrefetch, 0);\n"),
    ("ответ, посчитанный до «Получил», принят как есть", ЦИКЛ, ЦИКЛ.replace("i < 2 &&", "i < 1 &&")),
    ("книга не старая, если моложе минуты", СРОК, "  return fbStale(m);\n"),
    ("книга не пришла — вечная «Загрузка…»", "      p.innerHTML = loadFail('crDist()');\n  });\n}\n", "      void p;\n  });\n}\n"),
    ("ушли, а страница встала поверх", "  if(gone()) return;\n  crRender();\n", "  crRender();\n"),
    ("ушли, а экран сбоя встал поверх", "    if(gone()) return;\n    document", "    document"),
    ("уход в «Историю» не замечен", "gone = () => ACC_VIEW !== 'cashround' || CRH.open || ", "gone = () => ACC_VIEW !== 'cashround' || "),
    ("открытый когда-то водитель не пускает на страницу", "(CRV !== drv && CRV.open)", "CRV.open"),
    ("после «Расходов смены» страница не своя", "  ACC_VIEW = 'cashround';                // из", "  // из"),
    ("поздний месяц раньше раннего", ЦИКЛ, ЦИКЛ.replace("crBookMonths()", "crBookMonths().reverse()")),
    ("подпись под картинкой всегда «Выручка в сейфе»", "st.waiting.length ? 'Ждём выручку' : st.confirmed ? 'Выручка в сейфе' : 'Выручки пока нет'", "'Выручка в сейфе'"),
    ("сводка «0 AED» над картинкой", "  dk.hidden = SDC.stage !== 2 || (known && !n);\n", "  dk.hidden = SDC.stage !== 2;\n"),
    ("сумма дня на вкладке пропала", ПОДПИСЬ, "  const s2 = true ? 'Нечего распределять' : !st.known ? ''\n"),
]


async def main():
    fx = await сервер()
    src = open(T.PAGE, encoding="utf-8").read()
    страница(fx, src)
    if FAIL:
        print(f"\nПРОВАЛЫ ({len(FAIL)}): {FAIL}")
        return 1
    print("── В. чуткость: нарочно испорченная страница ─────────────────────")
    пунктов, не_пойманы = N[0], []
    ТИХО[0] = True
    for имя, было, стало in ПОРЧИ:
        assert src.count(было) == 1, (имя, src.count(было))
        FAIL.clear()
        страница(fx, src.replace(было, стало))
        упала = any(f.startswith("Б0 ") for f in FAIL)
        поймана = bool(FAIL) and not упала
        print(("  ok  " if поймана else "  FAIL") + f" {имя}: " + ("страница не исполнилась" if упала else ", ".join(sorted({f.split(' ')[0] for f in FAIL}))))
        if not поймана:
            не_пойманы.append(имя)
    FAIL.clear()
    if не_пойманы:
        print(f"\nНЕ ПОЙМАНЫ ({len(не_пойманы)}): {не_пойманы}")
        return 1
    print(f"\nВСЁ СОШЛОСЬ: {пунктов} пунктов, порч {len(ПОРЧИ)}, все пойманы")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
