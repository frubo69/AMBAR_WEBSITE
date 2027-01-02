#!/usr/bin/env python3
"""«Районы» в STAR — страница (владелец, 31 дек 2026: «мне нужен хаб в котором можно будет вести учет
всего… с тебя логика кода с гпт визуальчик»; «делай с твоими правками… оставь название районы»).

А. Сборка: файлы пакета целы, модуль и стили совпадают со сборкой, демо пакета не осталось, в сеть — только
   своими ручками, в память телефона — только закреплённая сводка.
Б. STAR: где подключено, что под чем лежит, вкладка — «Районы».
В. Мост STAR — настоящие функции страницы в node: вход, возврат в чек-лист, период «Обзора», отклик, скрытый
   режим, цвета «Оплат аренды» в CHECK.
Г. Сцены: настоящая страница ходит на настоящий сервер (база — в памяти) и делает то, что делает человек.
   Страница — tools/hub_page.js, сами сцены — tools/hub_scenes.js.
П. Порчи: ломаем одно место — должен упасть пункт.

Сервер «Районов» проверяет tools/test_hub_api.py.

Запуск:  python3 tools/test_hub_ui.py [--без-порч] [--порча=слово] [--сцена=имя]
"""
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

КОРЕНЬ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(КОРЕНЬ), str(КОРЕНЬ / "tools")]
import build_hub_ui as B                                                                    # noqa: E402

МОДУЛЬ, СТИЛИ, STAR, СВЯЗКА = "vendor/ambar-hub.js", "vendor/ambar-hub.css", "owner/index.html", "hub_ui/host.css"
СЦЕНЫ = ("обход1", "обход2", "обход3", "обход4", "обход5", "обход6", "вход", "счёт", "главная", "разделы", "запись", "повтор", "отказ", "конфликт", "назад", "удалили", "доступ",
         "старший", "оплаты", "машины", "чьи", "сроки", "уехавшие", "люди", "руками", "тест", "трекер", "палец", "отчёт", "двойное", "тихо", "открыто", "без_цвета")
НЕЛЬЗЯ = ("XMLHttpRequest", "WebSocket", "sendBeacon", "EventSource", "importScripts", "eval(", "new Function", "document.write", "document.cookie", "console.",
          "sessionStorage", "indexedDB", "fetch(", "tel:", "tg://", "https://", "http://", "window.open")
ЭМОДЗИ = re.compile("[\U0001f000-\U0001faff☀-➿⭐]")
ВСЕГО, FAIL, РАБОТ = [0], [], max(2, min(6, (os.cpu_count() or 4) // 2))


def читать(f):
    return (КОРЕНЬ / f).read_text(encoding="utf-8")


def сверка(тихо=False):
    провалы = []

    def eq(имя, дали, ждём):
        if not тихо:
            ВСЕГО[0] += 1
            print(f"  ok   {имя}" if дали == ждём else f"  FAIL {имя}\n         дали {str(дали)[:600]}\n         ждём {str(ждём)[:600]}", flush=True)
        if дали != ждём:
            провалы.append(имя)
    return провалы, eq


# ── А. сборка ──────────────────────────────────────────────────────────────
def сборка(eq, т):
    суммы = [s.split(None, 1) for s in (B.SRC / "pkg.sha256").read_text(encoding="utf-8").splitlines() if s.strip()]
    eq("А1 файл пакета — как прислан", B.manifest().strip(), "\n".join("  ".join(x) for x in суммы))
    js, css = т[МОДУЛЬ], т[СТИЛИ]
    eq("А2 модуль и стили совпадают со сборкой", (js, css) == B.build(), True)
    eq("А3 демо пакета в сборке нет", [w for w in B.DEMO if w in js], [])
    js = re.sub(r"/\*.*?\*/|(?<=\s)//[^\n]*", "", js, flags=re.S).replace("http://www.w3.org/2000/svg", "")     # дальше — без пояснений в коде
    eq("А4 сам никуда не ходит: сеть, звонки и чужие страницы — через мост", [w for w in НЕЛЬЗЯ if w in js], [])
    eq("А5 ручки — только свои и те, что уже были", sorted(set(re.findall(r"/api/[a-z/-]+", js))),
       ["/api/owner/car-intakes/photo", "/api/owner/hub", "/api/owner/hub/", "/api/owner/hub/districts", "/api/owner/hub/history", "/api/owner/hub/mileage",
        "/api/owner/hub/orders", "/api/owner/hub/payments", "/api/owner/hub/photo", "/api/owner/hub/ticket", "/api/owner/stock/shifts"])
    eq("А6 в память телефона — только закреплённая сводка", (re.findall(r"localStorage\.\w+\(([^,)]+)", js), js.count("pinKey='ambar-hub.pin'")), (["pinKey", "pinKey"], 1))
    eq("А7 ни эмодзи, ни слова «Хаб»", (ЭМОДЗИ.findall(js), re.findall(r"Хаб\w*", js)), ([], []))
    eq("А8 год нигде не вписан", [x for x in re.findall(r".{0,30}202[5-9].{0,10}", js) if "2026-01" not in x], [])
    тихие = [s for s in css.split("}") if "@keyframes" not in s and "{" in s and "ambar-hub" not in s.split("{")[0] and "@" not in s and not re.match(r"\s*(?:\d+%|from|to)", s)]
    eq("А9 стили — только внутри своего слоя", [s.strip()[:90] for s in тихие], [])


# ── Б. STAR ────────────────────────────────────────────────────────────────
def страница(eq, т):
    h, css = т[STAR], т[СТИЛИ]
    eq("Б1 стили и модуль подключены по одному разу", (h.count('href="/vendor/ambar-hub.css?v='), h.count('<script src="/vendor/ambar-hub.js?v=')), (1, 1))
    eq("Б2 слой один и стоит перед полосой вкладок", (h.count('<div id="ambar-hub"></div>'), h.find('<div id="ambar-hub"></div>') < h.find('<nav class="tabbar">')), (1, True))
    вкладка = h[h.find('<button class="tb" data-pg="offices">'):]
    вкладка = re.sub(r"<[^>]+>", " ", вкладка[:вкладка.find("</button>")]).split()
    eq("Б3 вкладка называется «Районы»", вкладка, ["Районы"])
    eq("Б4 слова «Хаб» на экране нет", re.findall(r">[^<>{}]*\bХаб\b[^<>{}]*<", h), [])
    z = lambda src, sel: int((re.search(re.escape(sel) + r"\{[^}]*?z-index:(\d+)", src) or [0, -1])[1])
    слои = [z(h, "\n.hdr"), z(css, "\n#ambar-hub"), z(h, "\n.tabbar"), z(h, "\n.stk-ov"), z(h, "\n#ambar-hub.over")]
    eq("Б5 слой — над страницей, под полосой вкладок и разделами; из CHECK — над ним", (-1 not in слои, слои == sorted(слои), len(set(слои)) == 5), (True, True, True))
    eq("Б6 «Обзор» — одна кнопка на «По районам»", h.count('<button class="ov-areas" id="ovAreas" onclick="hubReport()">'), 1)
    правила = "".join(re.findall(r"\.ck-pay[^{}]*\{[^}]*\}", h))
    eq("Б7 оплаты в CHECK — красный и зелёный, золота нет", (("var(--dn)" in правила, "var(--up)" in правила), re.findall(r"var\(--gold\w*\)|#E2C386|#C9AF7D", правила, re.I)), ((True, True), []))
    eq("Б9 главная стоит: листается только там, где четыре ряда уже не сжать", re.findall(r"#ambar-hub \[data-route=home\] \.hb-page\{([^}]*)\}", css)[-1:], ["min-height:372px"])
    eq("Б10 «в сети» ещё не пришло — место есть, нуля не видно", css.count("#ambar-hub .hb-page:not(.hb-loading) .hb-loc-wait{visibility:hidden}"), 1)
    верх = lambda sel, src=css: [x for x in re.findall(re.escape("#ambar-hub " + sel) + r"\{([^}]*)\}", src)]
    низко = css[css.find("@container hb-home (height < 486px){\n #ambar-hub .hb-board [data-emblem]"):].split("\n}", 1)[0]
    тише = css[css.find("@media (prefers-reduced-motion:reduce){\n #ambar-hub .hb-board [data-emblem]"):].split("\n}", 1)[0]
    eq("Б11 рисунок на карточке: палец идёт сквозь него, на низком экране его нет, при загрузке — тоже, «меньше движения» — стоит",
       ("pointer-events:none" in верх(".hb-board .hb-ov-art")[0], верх(".hb-board .hb-ov-art", низко), верх(".hb-board [data-emblem] .hb-ov-title>.hb-icon", низко),
        верх(".hb-loading .hb-board .hb-overview-link>span>*"), верх(".hb-board [data-emblem]:active .hb-ov-art", тише), верх(".hb-board .hb-ov-art", тише)),
       (True, ["display:none"], ["display:block"], ["display:none"], ["transform:none"], ["transition:none"]))
    eq("Б8 под шторой скрытого режима раздел уходит", "  try{ if(HUB.ui) HUB.ui.hide(); }catch(e){}\n" in h, True)


# ── В. мост STAR ───────────────────────────────────────────────────────────
def _функция(src, имя):
    m = re.search(r"^(?:async )?function " + re.escape(имя) + r"\(", src, re.M)
    if not m:
        return ""
    s = src[m.start():]
    первая = s.split("\n", 1)[0]
    return первая if первая.rstrip().endswith("}") else s[:s.index("\n}\n") + 2]


МОСТ = r"""
const {makeDocument} = require(MINI), document = makeDocument(), window = {}, out = [], L = [], Z = [];
const eq = (n, a, b) => out.push([n, a === undefined ? null : a, b]), log = n => (...a) => { L.push([n, ...a]); };
const took = n => { const r = L.filter(x => !n || x[0] === n).map(x => n ? x.slice(1) : x); L.length = 0; return r; };
document.body.innerHTML = '<div id="pg-offices" class="active"><div id="hubMiss"></div></div><div id="ambar-hub"></div><div id="accOv"><div id="accMid"></div></div>'
  + '<div id="periodPicker"><button data-p="today"></button><button data-p="week"></button></div>';
const $ = id => document.getElementById(id);
let HIDE = false, CKL = null, CKL_RETURN = false, ACC_BACK = null, ACC_VIEW = null, RANGE = null, DAY_OFFSET = 0, PERIOD = 'today', CALL = null, TEAM = null, dpTarget, dpSingle, dpFuture, dpPast, dpFrom, dpTo;
const FB = {}, PYS = {}, ICO_CHEV = '', MONTHS_RU_SHORT = ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'];
const escS = s => String(s).replace(/</g, '&lt;'), luc = n => '<i class="lucide" data-i="' + n + '"></i>', cklKey = r => r.id, pluralize = (n, a, b, c) => n % 10 === 1 && n !== 11 ? a : n % 10 > 1 && n % 10 < 5 ? b : c;
const _dayIsoFor = n => new Date(Date.parse('2027-03-17') - n * 864e5).toISOString().slice(0, 10), curPeriod = () => PERIOD;
const applyPeriod = log('applyPeriod'), dpApply = quiet => L.push(['dpApply', quiet, dpTarget, [dpFrom, dpTo].map(d => d.toLocaleDateString('sv-SE'))]), _clearRangeChip = log('chip'), movePill = () => {}, _paintDay = log('paintDay'), loadOperators = log('loadOperators');
const accOpen = (v, f) => { L.push(['accOpen', v]); ACC_VIEW = v; $('accOv').classList.add('show'); if(f) f(); }, accChecklist = log('accChecklist'), _setText = () => {}, chkRender = log('chkRender'), cklLiveTick = log('cklLiveTick');
const loadFail = f => '<b>' + f + '</b>', _toast = log('toast'), _hmDubai = () => '20:00', whereOpen = log('whereOpen'), openMgr = log('openMgr'), openDetail = log('openDetail'), callInit = log('callInit'), teamUi = () => TEAM;
const accClose = log('accClose'), fbMonthNow = () => '2027-03', fbMonthScreen = async () => null, fbRpOutPage = log('rpOut'), fbIsFuel = l => /Бензин/.test(l.name), fbRentPay = log('rentPay'), fbSecPage = log('secPage'), fbLinePay = log('linePay'), fbFuelCars = log('fuelCars');
const Telegram = window.Telegram = {WebApp: {initData: 'ВХОД', openTelegramLink: log('tgLink'), HapticFeedback: {selectionChanged: log('sel'), impactOccurred: log('impact'), notificationOccurred: log('note')}}};
const ownerApi = window.ownerApi = {AMBAR_API: 'https://стенд', ownerBlob: log('blob'), ownerFetch: async () => ({drivers: [{online: true}, {online: false}, {online: true}]})};
const fetch = async (u, o) => { L.push(['fetch', u, o.method, o.headers, o.body]); return {status: 200, json: async () => ({ok: 1})}; };
const ui = {show: log('ui.show'), open: log('ui.open'), hide: log('ui.hide'), refresh: log('ui.refresh')};
const AmbarHub = window.AmbarHub = {mount: (r, H) => { L.push(['mount', r.id]); return ui; }}, navigator = {clipboard: {writeText: async t => { L.push(['clip', t]); }}};
//==КОД
(async () => {
  hubTab('offices'); eq('В1 вкладка «Районы» — раздел встаёт', took(), [['mount', 'ambar-hub'], ['ui.show']]);
  $('pg-offices').classList.remove('active'); hubTab('money'); eq('В2 другая вкладка — уходит', took(), [['ui.hide']]);
  CKL = {day: '2027-03-17', rows: []};
  await hubGo('deadlines', {}, 'check'); eq('В3 чек-листа на экране уже нет — страница поверх не встаёт', [took('ui.open'), $('ambar-hub').classList.contains('over')], [[], false]);
  ACC_VIEW = 'checklist'; $('accOv').classList.add('show'); $('accMid').scrollTop = 340;
  await hubGo('deadlines', {}, 'check'); eq('В4 из чек-листа — поверх него', [took('ui.open'), $('ambar-hub').classList.contains('over')], [[['deadlines', {}]], true]);
  hubBack(); eq('В5 «назад» — чек-лист под ней стоит, только перечитать', [took(), $('ambar-hub').classList.contains('over'), HUB.from], [[['ui.hide'], ['cklLiveTick']], false, '']);
  await hubGo('carPayments', {filter: 0}, 'check'); took(); ACC_VIEW = null; $('accOv').classList.remove('show'); $('accMid').scrollTop = 0;
  hubBack(); eq('В6 чек-лист ушёл вместе с «Финансами» — ставим его на то же место', [took().map(x => x[0]), $('accMid').scrollTop, ACC_VIEW], [['ui.hide', 'accOpen', 'chkRender', 'cklLiveTick'], 340, 'checklist']);
  $('accOv').classList.remove('show'); ACC_VIEW = null;
  hubReport(); await 0; eq('В7 «По районам» — с тем периодом, что на «Обзоре»', took('ui.open'), [['finance', {period: 'today'}]]);
  DAY_OFFSET = 2; hubReport(); await 0; eq('В8 прошлый день — он же', took('ui.open'), [['finance', {period: 'custom', range: ['2027-03-15', '2027-03-15']}]]);
  RANGE = {from: '2027-03-01', to: '2027-03-10'}; hubReport(); await 0; eq('В9 отрезок — он же', took('ui.open'), [['finance', {period: 'custom', range: ['2027-03-01', '2027-03-10']}]]);
  RANGE = null; DAY_OFFSET = 0; hubPeriod('week', ['2027-03-11', '2027-03-17']); hubPeriodPut(); eq('В10 выбрали неделю там — неделя и на «Обзоре»', took(), [['applyPeriod', 'week']]);
  hubPeriod('today', ['2027-03-17', '2027-03-17']); hubPeriodPut(); eq('В11 тот же период — «Обзор» не дёргаем', took(), []);
  hubPeriod('custom', ['2027-03-14', '2027-03-14']); hubPeriodPut(); eq('В12 один прошлый день — листанием от сегодня', [DAY_OFFSET, took('paintDay')], [3, [['today']]]);
  DAY_OFFSET = 0; hubPeriod('custom', ['2027-03-02', '2027-03-09']); hubPeriodPut(); eq('В13 отрезок — отрезком, без окна', took('dpApply'), [[true, 'periodPicker', ['2027-03-02', '2027-03-09']]]);
  ['pick', 'open', 'success', 'error'].forEach(HUB_H.feel); eq('В14 отклик — как на «Финансах»', took(), [['sel'], ['impact', 'light'], ['note', 'success'], ['note', 'error']]);
  const r = await HUB_H.req('POST', '/api/owner/hub/op', {a: 1});
  eq('В15 запрос — со входом телеграма, адрес без лишнего', [r, took()], [{status: 200, data: {ok: 1}}, [['fetch', 'https://стенд/api/owner/hub/op', 'POST', {Authorization: 'tma ВХОД', 'Content-Type': 'application/json'}, '{"a":1}']]]);
  HUB_H.share('https://t.me/b?start=drv_X'); HUB_H.share('настройка 1');
  eq('В16 «Отправить» — через телеграм; настройка — без слов про ссылку', took('tgLink').map(x => [x[0].startsWith('https://t.me/share/url?url=https%3A%2F%2Ft.me%2Fb%3Fstart%3Ddrv_X&text='), x[0].endsWith(encodeURIComponent('настройка 1'))]), [[true, false], [false, true]]);
  eq('В17 «в сети» — тем же счётом, что в локаторе', await HUB_H.live(), 2);
  CALL = {roster: [{key: 'drv:Артём', name: 'Артём', sid: '1'}, {key: 'op:Олеся', name: 'Олеся', sid: '2'}, {key: 'star:3', name: 'Старший', sid: '3'}]};
  const who = (name, kind, state) => (hubReach({name, link: {kind, state}}) || {}).key || null;
  eq('В18 звонить — тем, кто есть в «Связи» и вошёл', [who('Артём', 'driver', 'open'), who('Артём', 'driver', 'invited'), who('Олеся', 'operator', 'open'), who('Старший', 'star', 'open'), who('Игнат', 'driver', 'open')], ['drv:Артём', null, 'op:Олеся', 'star:3', null]);
  HUB_OPEN.order({id: 'A1'}); HUB_OPEN.good({id: 'G'}); HUB_OPEN.where(); HUB_OPEN.managers(); eq('В19 заказ, товар, локатор, руководители — своими страницами STAR', took(), [['openDetail', 'order:A1'], ['openDetail', 'product:G'], ['whereOpen'], ['openMgr']]);
  const bill = (id, due, late, dueTo = due) => ({id, name: 'Рент ' + id, due, dueTo, late, amount: 9000.5, cur: 'AED', plates: id === 1 ? ['K 40117'] : []});
  const html = chkRents({id: 'rents', t: 'Оплаты аренды', till: '2027-03-24', bills: [bill(1, '2027-03-07', true), bill(2, '2027-03-17', false), bill(3, '2027-03-15', false, '2027-03-19'), bill(4, '2027-03-18', false), bill(5, '2027-03-22', false)]});
  const box = document.createElement('div'); box.innerHTML = html;
  eq('В20 оплаты в CHECK: просрочено и сегодня — красные, остальные — зелёные', box.querySelectorAll('.ck-pay').map(b => [b.className.replace('ck-pay ', ''), b.querySelector('u').textContent]),
    [['dn', 'просрочено'], ['dn', 'сегодня'], ['dn', 'до 19 мар.'], ['up', 'завтра'], ['up', 'через 5 дней']]);
  eq('В21 нажатие — на этот платёж, возврат — в чек-лист', box.querySelectorAll('.ck-pay')[1].getAttribute('onclick'), "hubGo('carPayments', {filter: 0, bill: '2'}, 'check')");
  HIDE = true; HUB.ui = null; took(); hubTab('offices'); await hubGo('people', {}, ''); let done = 0; HUB_H.req('GET', '/x').then(() => done++); await new Promise(f => setTimeout(f, 5));
  eq('В22 скрытый режим: раздел не встаёт и в сеть не ходит', [took(), done], [[], 0]);
  HIDE = false; delete window.AmbarHub; hubTab('offices'); eq('В23 модуль не приехал — картинка «не удалось», а не пустота', [$('hubMiss').textContent, took()], ['hubRetry()', []]);
  console.log(JSON.stringify(out)); process.exit(0);
})().catch(e => { console.log(JSON.stringify(out.concat([['мост: сбой', String(e.stack).split('\n').slice(0, 3).join(' | '), '']]))); process.exit(0); });
"""


def мост(eq, т):
    h = т[STAR]
    a = h.find("\nvar HUB = {")
    блок = h[a:h.index("\n};\n", h.index("const HUB_H = {", a)) + 4]
    код = "\n".join([блок] + [_функция(h, n) for n in ("chkRents", "cklOnScreen")])
    js = МОСТ.replace("MINI", json.dumps(str(КОРЕНЬ / "tools" / "mini_dom.js")), 1).replace("//==КОД", код, 1)
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp, "t.js")
        f.write_text(js, encoding="utf-8")
        r = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=60)
    if not r.stdout.strip():
        raise RuntimeError(r.stderr[-400:])
    for имя, дали, ждём in json.loads(r.stdout.strip().splitlines()[-1]):
        eq(имя, дали, ждём)


# ── Г. сцены ───────────────────────────────────────────────────────────────
def сцена(имя, код=None):
    """Чистый мир, настоящий сервер и настоящая страница перед ним. → {пункты, сбои, обрыв}"""
    import test_hub_api as М

    async def _():
        закрыть = await М.мир()
        try:
            if имя == "без_цвета":                                  # у прежних машин цвет записан не везде
                await М.прямо("cars", "car_4", color="")
            вход = json.dumps({"адрес": str(М.КЛ[0].make_url("")).rstrip("/"), "шапки": {k: М.шапка(k) for k in ("владелец", "старший")},
                               "код": код or читать(МОДУЛЬ), "сцена": имя})
            p = await asyncio.create_subprocess_exec("node", str(КОРЕНЬ / "tools" / "hub_page.js"), stdin=-1, stdout=-1, stderr=-1)
            try:
                o, e = await asyncio.wait_for(p.communicate(вход.encode()), 150)
            except asyncio.TimeoutError:
                p.kill()
                return {"пункты": [], "сбои": [], "обрыв": "не кончилась за две с половиной минуты"}
            s = o.decode().strip().splitlines()
            return json.loads(s[-1]) if s else {"пункты": [], "сбои": [], "обрыв": e.decode()[-400:] or "кончилась молча"}
        finally:
            await закрыть()
    return asyncio.run(_())


# ── П. порчи: (что сломали, где, было, стало, чем ловим) ───────────────────
Ж, С, К, Ш = МОДУЛЬ, STAR, СТИЛИ, "страница"
ПОРЧИ = [
    # запись
    ("повтор — с новым номером", Ж, "if(attempt?.key!==key)attempt={key,id:newId()};", "attempt={key,id:newId()};", "повтор"),
    ("обрыв сети форму закрывает", Ж, "catch(e){hold(false);H.feel('error');return flash('Не сохранилось')}\n hold(false);\n const d=", "catch(e){hold(false);H.feel('error');closeModal();return flash('Не сохранилось')}\n hold(false);\n const d=", "повтор"),
    ("без сети всё равно шлём", Ж, " if(!navigator.onLine)return flash('OFFLINE');\n const seen=drawn;", " const seen=drawn;", "повтор"),
    ("под открытой формой чужое затирается", Ж, " const seen=drawn;", " const seen=S.ver;", "открыто"),
    ("набранное в правке машины пропадает", Ж, "||saving||typing()||cur().p.edit)", "||saving||typing())", "открыто"),
    ("после обновления машина — двойник самой себе", Ж, "fleet().some(x=>x.id!==c?.id&&x.plate", "fleet().some(x=>x!==c&&x.plate", "открыто"),
    ("после обновления рентакар — двойник самому себе", Ж, "S.rents.some(r=>r.id!==orig?.id&&r.name", "S.rents.some(r=>r!==orig&&r.name", "открыто"),
    ("без цвета не отправить и прежнюю машину", Ж, "!value[key]&&!(key==='color'&&c&&!c.color)", "!value[key]", "без_цвета"),
    ("записанный цвет уходит пустым", Ж, "!value[key]&&!(key==='color'&&c&&!c.color)", "!value[key]&&key!=='color'", "без_цвета"),
    ("что видел — не говорим", Ж, "args:await uploadAll(args),seen})", "args:await uploadAll(args),seen:{}})", "запись"),
    ("«Вернуть» не предлагаем", Ж, "pairs?.length)flash(o.say||h.text,canUndo(h)?()=>undo(h):null)", "pairs?.length)flash(o.say||h.text)", "удалили"),
    ("записали — отклика нет", Ж, " H.feel(r.status===200?'success':'error');\n if(r.status===409", " if(r.status===409", "запись"),
    ("чужую правку не показали", Ж, "if(r.status===409&&d.error==='changed'){saveScroll();take(d.state);", "if(r.status===409&&d.error==='changed'){saveScroll();", "конфликт"),
    ("о чужой правке молчим", Ж, "render('update');return flash('Уже поменяли'+nowWith(op,args))}\n if(r.status!==200)return refused", "render('update');return}\n if(r.status!==200)return refused", "конфликт"),
    ("отказ — без слов", Ж, " flash(REFUSED[d.error]||(d.error==='base_km'", " if(0)flash(REFUSED[d.error]||(d.error==='base_km'", "отказ"),
    ("отказ — поле не отмечено", Ж, " if(el){el.setAttribute('aria-invalid','true');el.focus({preventScroll:true})}", "", "отказ"),
    ("поле так и остаётся красным", Ж, "phone.addEventListener('input',e=>e.target.removeAttribute('aria-invalid'),true);", "", "отказ"),
    ("занятый номер — «Проверьте номер»", Ж, "?'dup_number':'bad_phone']", "?'bad_phone':'bad_phone']", "отказ"),
    ("номер линии краснеет молча", Ж, "input.focus();numberSays(v);return}", "input.focus();return}", "отказ"),
    ("нажали трижды — записали трижды", Ж, ["async function write(op,args,o={}){\n if(saving)return;", " saving=on;phone.classList.toggle('hb-saving',on);"],
     ["async function write(op,args,o={}){", " saving=on;"], "двойное"),
    ("не видно, что нажали", Ж, "currentEvent.setAttribute('aria-busy','true')", "0", "двойное"),
    # чтение
    ("без сети — вечный каркас", Ж, "if(S===BLANK&&!missed){missed=true;quiet(true)}", "", "вход"),
    ("повтор не перечитывает", Ж, " if(retry){missed=false;", " if(retry)return;if(retry){missed=false;", "вход"),
    ("закрытый раздел ходит в сеть", Ж, " if(!shown||document.hidden||saving)return;\n reload();", " if(document.hidden||saving)return;\n reload();", "вход"),
    ("погасший телефон ходит в сеть", Ж, " if(!shown||document.hidden||saving)return;\n reload();", " if(!shown||saving)return;\n reload();", "вход"),
    ("сам не перечитывает", Ж, "setInterval(awake,45000);", "", "вход"),
    ("«Районы» ещё раз — стоим где стояли", Ж, "return appear()}stack.splice(1)}", "return appear()}}", "вход"),
    ("перечитал — форма пропала", Ж, " if(modalStack.length||saving||typing()||cur().p.edit){later=true;return}", "", "тихо"),
    ("окно закрыли — новое не показали", Ж, "const settled=()=>{if(later&&!modalStack.length&&!typing())quiet()};", "const settled=()=>{};", "тихо"),
    ("перечитал — список прыгнул", Ж, " later=false;saveScroll();\n const said", " later=false;cur().scroll=0;\n const said", "тихо"),
    # назад
    ("«назад» — мимо места в списке", Ж, "const scroll=innerList(el);if(scroll)scroll.scrollTop=r.scroll;", "", "назад"),
    ("«назад» — через два шага", Ж, "if(stack.length>1){stack.pop();render('prev')}", "if(stack.length>1){stack.pop();if(stack.length>1)stack.pop();render('prev')}", "назад"),
    ("окно открыто — уходит страница", Ж, "function back(){if(modalStack.length)return closeModal();", "function back(){while(modalStack.length)closeModal();", "назад"),
    ("из чужого раздела назад не пускает", Ж, "else if(tab!=='home')H.back(tab)}", "}", "назад"),
    ("жест работает с середины экрана", Ж, "ev.touches.length===1&&t.clientX<24?t:null", "ev.touches.length===1?t:null", "назад"),
    ("убрали вещь — стоим на её карточке", Ж, "write(isItemOf(x)+'.remove',{id:x.id},{pop:1})", "write(isItemOf(x)+'.remove',{id:x.id},{})", "удалили"),
    ("платёж из CHECK закрыли — остались на странице", Ж, "if(e&&e===alone){alone=null;back()}", "", "оплаты"),
    ("платёж из CHECK — без окна", Ж, "  enter(route,p);appear();render('init');showAsked()", "  enter(route,p);appear();render('init')", "оплаты"),
    # счёт
    ("район без последнего водителя — «закрыт»", Ж, "const shut=()=>S.areas.filter(a=>a.closed&&areaShift(a).good).length;", "const shut=()=>S.areas.filter(a=>a.closed).length;", "счёт"),
    # главная
    ("ждём — с именем, а не числом", Ж, "const value=pending?'Ждём <b>'+esc(pending)+'</b>':esc(status);", "const value=pending?esc(title):esc(status);", "главная"),
    ("диктору — без полного состояния", Ж, "const label=[id,name,title||status]", "const label=[id,name,status]", "главная"),
    ("район без названия", Ж, "({id:a.id,name:a.name?.trim(),...areaShift(a)", "({id:a.id,...areaShift(a)", "главная"),
    ("кто не закрыл смену — того не ждём", Ж, "const wait=a.closed?a.stay:a.late,did", "const wait=a.closed?[]:a.late,did", "главная"),
    ("кого ждём — не первым", Ж, "a.closed&&a.stay.includes(m.x.id)?2:m.level==='off'?1:0", "0", "главная"),
    ("закрытый район — временем", Ж, "{title:'закрыт в '+a.closed,status:'закрыт',good:true}", "{title:'закрыт в '+a.closed,status:a.closed,good:true}", "главная"),
    ("в «Сменах» ждём по-старому", Ж, "good:a.ok,pending:a.pending,", "good:a.ok,", "главная"),
    ("пустой ряд остался", Ж, "pair(team,garage)+search+'</div>',{header}", "pair(team,garage)+'<div class=\"hb-shortcuts\"></div>'+search+'</div>',{header}", "главная"),
    ("длинный номер режется", Ж, "repairs[0].plate?.length<9?", "repairs[0].plate?.length<10?", "главная"),
    ("закрыт вход — сколько, не видно", Ж, "caption:'Вход закрыт',value:blocked.length", "caption:'Вход закрыт',value:all.length", "главная"),
    ("спокойный день — красным", Ж, "'\" ':'')+(alert?'data-need ':'')+on(()=>go(route))", "'\" ':'')+'data-need '+on(()=>go(route))", "главная"),
    ("на «Машинах» пропали подписи", Ж, "+esc(value)+'</b>':esc(issue))", "+esc(value)+'</b>':'')", "главная"),
    ("на карточке нет рисунка", Ж, "(pairArt?homeEmblem(k==='people'):'')", "''", "главная"),
    ("у «Машин» — силуэты", Ж, "homeEmblem(k==='people')", "homeEmblem(true)", "главная"),
    ("рисунок — и у «Пробега»", Ж, "const pairArt=route==='people'||route==='cars';", "const pairArt=true;", "главная"),
    ("рисунок — после числа", Ж, "'+(pairArt?homeEmblem(k==='people'):'')+num(n)+'<span>'", "'+num(n)+(pairArt?homeEmblem(k==='people'):'')+'<span>'", "главная"),
    ("рисунки красятся друг у друга", Ж, "const id='hb-pair-'+(++uid)+'-';", "const id='hb-pair-';", "главная"),
    ("рисунок читает диктор", Ж, "'<svg class=\"hb-ov-art\" aria-hidden=\"true\" ", "'<svg class=\"hb-ov-art\" ", "главная"),
    ("три цифры — крупно, под рисунок", Ж, "(pairArt&&n>=100?", "(pairArt&&n>=1000?", "главная"),
    ("четыре цифры — как три", Ж, "(n<1000?'3':'4')", "'3'", "главная"),
    ("рисунок ловит палец", К, "height:96%;top:2%;pointer-events:none;", "height:96%;top:2%;", Ш),
    ("на низком экране рисунок налез на число", К, " #ambar-hub .hb-board .hb-ov-art{display:none}\n", "", Ш),
    ("на низком экране заголовок без значка", К, " #ambar-hub .hb-board [data-emblem] .hb-ov-title>.hb-icon{display:block}\n", "", Ш),
    ("грузится — а рисунок уже виден", К, "#ambar-hub .hb-loading .hb-board .hb-overview-link>span>*{display:none}", "", Ш),
    ("«меньше движения» — рисунок всё равно едет", К, " #ambar-hub .hb-board [data-emblem]:active .hb-ov-art{transform:none}\n", "", Ш),
    ("«в сети» ещё не пришло — показываем ноль", Ж, "(live==null?' hb-loc-wait':'')", "''", "главная"),
    ("«в сети» ещё не пришло — ноль виден", К, "#ambar-hub .hb-page:not(.hb-loading) .hb-loc-wait{visibility:hidden}", "", Ш),
    ("главная листается", К, "#ambar-hub [data-route=home] .hb-page{min-height:372px}", "#ambar-hub [data-route=home] .hb-page{min-height:900px}", Ш),
    ("разделов в поиске нет", Ж, "if(v.length>1)hit('Разделы'", "if(0)hit('Разделы'", "разделы"),
    ("раздел — по одной букве", Ж, "if(v.length>1)hit('Разделы'", "if(v.length)hit('Разделы'", "разделы"),
    ("раздел — серединой слова", Ж, "normalize(name).startsWith(v)),\n  ([name,k,route])", "normalize(name).includes(v)),\n  ([name,k,route])", "разделы"),
    ("уехавших считаем", Ж, "active=()=>S.people.filter(x=>!x.left&&!x.test)", "active=()=>S.people.filter(x=>!x.test)", "уехавшие"),
    ("«ё» и «е» — разные буквы", Ж, ".replaceAll('ё','е')", "", "уехавшие"),
    # доступ
    ("когда трекер прислал точку — не видно", Ж, "const text=t.text,seen=t.time?", "const text=t.text,seen=0?", "трекер"),
    ("трекер молчит, а об этом ни слова", Ж, ":t.time===''?'Точек ещё не было':'';", ":'';", "трекер"),
    ("код остаётся на странице", Ж, "function closeModal(){flashes.replaceChildren();const e=modalStack.pop();e?.disposeInspection?.();retire(e);", "function closeModal(){flashes.replaceChildren();const e=modalStack.pop();e?.disposeInspection?.();root.dataset.was=(root.dataset.was||'')+(e?.textContent||'');retire(e);", "доступ"),
    ("код — в памяти телефона", Ж, "    const value=t.link||t.code,codeOnly=!t.link;", "    const value=t.link||t.code,codeOnly=!t.link;localStorage.setItem('ambar-hub.pin',value);", "доступ"),
    ("вошедшему — прежняя ссылка вместо новой", Ж, "invited(x)?showInvite(x):issueAccess(x);", "invited(x)||isBound(x)?showInvite(x):issueAccess(x);", "доступ"),
    ("новая ссылка вошедшему — без вопроса", Ж, "    if(!bound&&!invited(x)){", "    if(!invited(x)){", "доступ"),
    ("не сказано, что старый телефон потеряет доступ", Ж, "driver(x)?['Старый телефон','сразу потеряет доступ']", "driver(x)?['Телефон','новый']", "доступ"),
    ("закрываем доступ без вопроса", Ж, "invited(x)||isBound(x))?row(invited(x)?'Отозвать ссылку':'Закрыть доступ','',()=>disconnect(x)", "invited(x)||isBound(x))?row(invited(x)?'Отозвать ссылку':'Закрыть доступ','',()=>accessWrite('access.close',x,{})", "доступ"),
    ("старшему — доступ старшего оператора", Ж, "&&!(sensitive(x)&&S.accessLimited)", "", "старший"),
    ("ученику — доступ", Ж, "const accessBar=x=>learner(x)||noApp(x)?'':", "const accessBar=x=>noApp(x)&&!learner(x)?'':", "доступ"),
    # машины
    ("без пробега не забрать", Ж, "node('.hb-sheetFoot button:last-child').disabled=wrong||!assessed;", "node('.hb-sheetFoot button:last-child').disabled=wrong||!assessed||!v;", "машины"),
    ("о странном пробеге не переспросили", Ж, " if(d.error!=='km_ask')return false;", " return false;", "машины"),
    ("«Исправить» — осмотр закрыт", Ж, "btn('Исправить',()=>{closeModal();fix?.()},'second')", "btn('Исправить',()=>{closeModal();closeModal()},'second')", "машины"),
    ("чьи — не указано: в счёт не попали", Ж, "+(f.blank?owner('Не указано',f.blank,3):'')", "", "чьи"),
    ("«Не указано» открывает все машины", Ж, ":i===3?!c.own:true)", ":true)", "чьи"),
    ("вкладка «Не указано» — навсегда", Ж, ".concat(owner===3||fleetList.some(c=>!c.own)?'Не указано':[])", ".concat('Не указано')", "чьи"),
    # палец
    ("плавающая «Готово» над кнопкой формы", Ж, "if(e.target.matches('input'))e.target.setAttribute('data-kb-own','')", "", "палец"),
    ("клавиатура мигает на андроиде", Ж, "if(aside&&a?.matches(", "if(a?.matches(", "палец"),
    ("мимо поля — клавиатура стоит", Ж, "&&phone.contains(a))a.blur()", "&&phone.contains(a)){}", "палец"),
    ("меню закрывается, когда отпустил палец", Ж, "pinMenu(el);skipRelease()}", "pinMenu(el)}", "палец"),
    ("выбор — без отклика", Ж, "[aria-pressed],summary'))H.feel('pick')", "[aria-pressed],summary')){}", "палец"),
    ("окно — без отклика", Ж, "function modal(markup){H.feel('open');", "function modal(markup){", "палец"),
    # отчёт
    ("период на «Обзор» не уходит", Ж, "    H.period?.(key,spanOf(p));", "", "отчёт"),
    # мост STAR
    ("вкладку сменили — раздел висит", С, "  if(!hubHome()) HUB.ui.hide(); else if(from) HUB.ui.show();", "  if(from) HUB.ui.show();", "мост"),
    ("чек-листа уже нет — страница встала", С, "    if(!cklOnScreen()) return;                        // пока модуль ехал", "    // пока модуль ехал", "мост"),
    ("из CHECK — под чек-листом", С, "HUB.top = document.getElementById('accMid').scrollTop; hubOver(true);", "HUB.top = document.getElementById('accMid').scrollTop;", "мост"),
    ("вернулись в CHECK — в начало списка", С, "    document.getElementById('accMid').scrollTop = HUB.top;\n", "", "мост"),
    ("период «Обзора» не передан", С, "{period: 'custom', range: [day, day]} : {period: curPeriod()}", "{period: 'today'} : {period: curPeriod()}", "мост"),
    ("тот же период — «Обзор» мигает", С, "if(RANGE || DAY_OFFSET || curPeriod() !== w.key) applyPeriod(w.key);", "applyPeriod(w.key);", "мост"),
    ("отклик — всегда выбор", С, "else if(k === 'open') h.impactOccurred('light'); else h.notificationOccurred(k);", "else h.selectionChanged();", "мост"),
    ("«в сети» — всё, что в локаторе", С, ".filter(r => r.online).length,", ".length,", "мост"),
    ("под шторой раздел ходит в сеть", С, "    if(HIDE) return new Promise(() => {});              // под шторой «Районы» в сеть не ходят\n", "", "мост"),
    ("под шторой раздел встаёт", С, "function hubUi(){\n  if(HIDE) return null;\n", "function hubUi(){\n", "мост"),
    ("звонок — и тому, кто не вошёл", С, "  if(state !== 'open') return null;\n  const key = kind === 'driver'", "  const key = kind === 'driver'", "мост"),
    ("завтрашняя оплата — красная", С, "const red = b.late || b.due <= day, n =", "const red = b.late || b.due <= '2027-03-18', n =", "мост"),
    ("сегодняшняя — зелёная", С, "const red = b.late || b.due <= day, n =", "const red = b.late, n =", "мост"),
    ("платёж в CHECK открывает список", С, "{filter: 0, bill: '${escS(b.id)}'}", "{filter: 0}", "мост"),
    # разметка и стили
    ("вкладка — «Хаб»", С, "<path d=\"M9 10h2M13 10h2M9 14h2M13 14h2\"/></svg>\n    Районы\n", "<path d=\"M9 10h2M13 10h2M9 14h2M13 14h2\"/></svg>\n    Хаб\n", Ш),
    ("раздел — над полосой вкладок", К, "#ambar-hub{position:fixed;inset:0;z-index:45;", "#ambar-hub{position:fixed;inset:0;z-index:60;", Ш),
    ("раздел из CHECK — под чек-листом", С, "#ambar-hub.over{z-index:121}", "#ambar-hub.over{z-index:119}", Ш),
    ("оплаты в CHECK — золотые", С, ".ck-pay.up u{color:var(--up)}", ".ck-pay.up u{color:var(--gold)}", Ш),
    ("значок оплат в CHECK — золотой", С, ".ck-pays-h > .lucide{flex:none;width:19px;height:19px;color:#b4a9c1}", ".ck-pays-h > .lucide{flex:none;width:19px;height:19px;color:#C9AF7D}", Ш),
    ("штора раздел не прячет", С, "  try{ if(HUB.ui) HUB.ui.hide(); }catch(e){}\n", "", Ш),
    ("модуль поправили руками", Ж, "const scale=1;", "const scale=1.0;", "сборка"),
    ("раздел сам ходит в сеть", Ж, "const scale=1;", "const scale=1;fetch('/x');", "сборка"),
    ("в памяти телефона — лишнее", Ж, "const scale=1;", "const scale=1;localStorage.setItem('ambar-hub.s','1');", "сборка"),
    ("стиль вылез наружу", К, "#ambar-hub nav{display:none}", "nav{display:none}", "сборка"),
    # вписанные в ведомость руками
    ("офиса в «Команде» нет, а в счёте он есть", Ж, ",['Офис','Офис']]", "]", "руками"),
    ("на смену ставят и того, кого нет в реестре", Ж, "x.role==='Водитель'&&x.roster&&(!a||x.area===a)", "x.role==='Водитель'&&(!a||x.area===a)", "руками"),
    ("машину — тому, кого нет в реестре", Ж, "const freeDrivers=()=>drivers();", "const freeDrivers=()=>active().filter(x=>x.role==='Водитель');", "руками"),
    ("не в реестре — а на карточке смена и машина", Ж, "const driver = x=>x.role==='Водитель'&&(x.roster||!!x.left||x.test),", "const driver = x=>x.role==='Водитель',", "руками"),
    ("у офиса — строка смены", Ж, "if(lead(x)||manager(x)||outside(x))return '';", "if(lead(x)||manager(x))return '';", "руками"),
    ("у офиса — заказы", Ж, "lead(x)||outside(x)?'':got.load", "lead(x)?'':got.load", "руками"),
    ("без приложения — в «Доступе» пропали", Ж, "+group('Без приложения','user',team.filter(noApp))", "", "руками"),
    ("«Доступ» считает не всю команду", Ж, "{sub:'Команда · '+team.length}", "{sub:'Команда · '+all.length}", "руками"),
    ("офису — «Только владелец»", Ж, "noApp(x)?esc(x.role):'Только владелец'", "'Только владелец'", "руками"),
    ("строка офиса никуда не ведёт", Ж, "noApp(x)?personLink(x):null", "null", "руками"),
    ("первая ссылка без района", Ж, "    if(x.role==='Водитель'&&!driver(x))return firstLink(x);\n", "", "руками"),
    ("район не выбран, а кнопка горит", Ж, "    panel.querySelector('.hb-sheetFoot .hb-btn').disabled=!zone;\n", "", "руками"),
    ("отдали раньше, а кому — не сказано", Ж, "return flash('Уже поменяли'+nowWith(op,args))", "return flash('Уже поменяли')", "конфликт"),
    ("район назван одним кодом", Ж, "(area(id)?'район ':'')+holderName(id)", "holderName(id)", "конфликт"),
    ("тест-водитель — в команде", Ж, "active=()=>S.people.filter(x=>!x.left&&!x.test)", "active=()=>S.people.filter(x=>!x.left)", "тест"),
    ("карточки «Тест-район» нет", Ж, "card(TESTS,testers().map(x=>withCar(x,personLink(x))).join('')||'<div class=\"hb-pp-empty\">никого нет</div>',testers().length||'')", "''", "тест"),
    ("у тест-водителя — карточка команды", Ж, "x.test?testScreen(x,p):", "", "тест"),
    ("тест-водителя спрашивают о районе", Ж, "(x.roster||!!x.left||x.test)", "(x.roster||!!x.left)", "тест"),
    ("в «Доступе» тест-водителя нет", Ж, "+group(TESTS,'steer',testers())", "", "тест"),
    ("выданный трекер — сразу «Забрать?»", Ж, "    if(x.tracker&&!take)return fetchFor(x,'&what=tracker',t=>showTracker(person(t.id),t));\n", "", "трекер"),
    ("трекера у старшего нет", Ж, "const tracked=x=>!x.left&&(driver(x)||manager(x));", "const tracked=x=>!x.left&&driver(x);", "трекер"),
    ("трекер старшего — только владельцу", Ж, "const managed=x=>appReady(x)||manager(x)&&!x.left;", "const managed=x=>appReady(x);", "трекер"),
    ("на главной водителей меньше, чем в «Команде»", Ж, "caption:'Водители',value:active().filter(x=>x.role==='Водитель').length", "caption:'Водители',value:drivers().length", "руками"),
]


def _порча(п):
    имя, где, было, стало, чем = п
    т = {f: читать(f) for f in (МОДУЛЬ, СТИЛИ, STAR)}
    for a, b in zip(*[x if isinstance(x, list) else [x] for x in (было, стало)]):
        if т[где].count(a) != 1:
            return имя, "НЕ СЛОМАНО", f"в {где} найдено {т[где].count(a)}, нужно одно: {a[:70]!r}"
        т[где] = т[где].replace(a, b)
    провалы, eq = сверка(тихо=True)
    try:
        if чем in ("сборка", Ш, "мост"):
            {"сборка": сборка, Ш: страница, "мост": мост}[чем](eq, т)
            обрыв = ""
        else:
            r = сцена(чем, т[МОДУЛЬ])
            for x in r["пункты"]:
                eq(*x)
            обрыв = r["обрыв"] or "; ".join(r["сбои"])[:300]
    except Exception as e:                                                                  # noqa: BLE001
        обрыв = f"{type(e).__name__}: {e}"[:300]
    return имя, "поймана" if провалы else "ОБРЫВ" if обрыв else "ПРОПУЩЕНА", "; ".join(провалы)[:200] or обрыв


def порчи(пул, слово=""):
    print("\nП. Порчи")
    взято, мимо = [п for п in ПОРЧИ if слово.lower() in п[0].lower()], []
    for имя, итог, чем in пул.map(_порча, взято):
        if итог != "поймана":
            мимо.append(имя)
        print(f"  {'ok  ' if итог == 'поймана' else 'FAIL'} {имя}: {итог}" + ("" if итог == "поймана" and not слово else f" — {чем}"), flush=True)
    print(f"порч {len(взято)}, поймано {len(взято) - len(мимо)}")
    return мимо


def main():
    арг = {a.split("=")[0]: a.partition("=")[2] for a in sys.argv[1:]}
    global FAIL
    FAIL, eq = сверка()
    with ProcessPoolExecutor(РАБОТ) as пул:
        if "--порча" not in арг:
            if "--сцена" not in арг:
                т = {f: читать(f) for f in (МОДУЛЬ, СТИЛИ, STAR)}
                for имя, f in (("А. Сборка", сборка), ("Б. STAR", страница), ("В. Мост STAR", мост)):
                    print("\n" + имя)
                    f(eq, т)
            print("\nГ. Сцены")
            какие = [арг["--сцена"]] if "--сцена" in арг else list(СЦЕНЫ)
            for имя, r in zip(какие, пул.map(сцена, какие)):
                print(f" {имя}")
                for x in r["пункты"]:
                    eq(*x)
                eq(f"{имя}: дошла до конца, сбоев нет", (r["обрыв"], r["сбои"][:3]), ("", []))
        мимо = [] if "--без-порч" in арг or "--сцена" in арг else порчи(пул, арг.get("--порча", ""))
    print(f"\nпунктов {ВСЕГО[0]}, провалено {len(FAIL)}" + (f"; порчи мимо: {', '.join(мимо)}" if мимо else ""))
    return 1 if FAIL or мимо else 0


if __name__ == "__main__":
    sys.exit(main())
