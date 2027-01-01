"""«РП−» → «Зарплаты» → человек: из чего сложилась сумма, и пересмотр записи из расчёта — страницы STAR.

Владелец, 1 янв 2027: «когда он заходит в рп минус там не видно из чего собственно сложилась та сумма которую
он выплачивает человеку … может раскрывая окно новое нажимая на конкретного человека, смотреть как сложилась
выплачиваемая зп из чего». Вид — пакет AMBAR-SALARY-DETAILS. Сервер и снимок выплаты проверяет
tools/test_pay_sheet.py, здесь — страница: настоящие функции из owner/index.html исполняются в node на малом
DOM (live_dom.js) нажатиями и вводом.

  А. «Что станет с зарплатой» на странице записи: остаток после амнистии и после правки, посчитанный страницей,
     равен тому, что посчитает сервер, — на случайных месяцах; слагаемые под записью сходятся с числом рядом.
  Б. Строка списка и страница «Зарплата» у всех видов людей пакета: подписи, суммы, кнопки; что нажимается, а
     что нет; неразрывные куски подписей; пока грузится и когда не загрузилось.
  В. Ход против настоящих ручек на базе в памяти: строка → расчёт → запись → назад на то же место; правка на
     месте (один комментарий график не трогает, неверная сумма не сохраняется, крестик и стрелка бросают
     набранное); вопрос и ровно один запрос при двойном нажатии; второй старший поправил, снял, выплатил;
     ответ потерялся, сеть пропала, сервер молчит; книга обновилась под набранным; доля списания; отмена
     выплаты чужого месяца; прежний сервер без расклада.
  Г. Порчи страницы: каждую ловят пункты.

    python3 tools/test_salary_page.py            (SALARY_PAGE_FAST=1 — без порч)
    AMBAR_PAGE=/путь/к/другой/owner/index.html python3 tools/test_salary_page.py
"""
import asyncio, functools, json, os, random, re, sys, tempfile
ЗДЕСЬ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ЗДЕСЬ)
import test_pay_sheet as T                                            # noqa: E402 — люди пакета, база в памяти и ручки
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(T.ROOT, "owner", "index.html")
М, ПМ = T.М, T.ПМ
FAIL, ВСЕГО, ТИХО = [], [0], [False]
НЕ_ДОШЛИ = [False]                                                    # пункт спросил то, до чего сценарий не дошёл


def eq(имя, дали, ждём):
    ок = дали == ждём; пропуск, НЕ_ДОШЛИ[0] = НЕ_ДОШЛИ[0], False
    ВСЕГО[0] += not ТИХО[0]
    if not ТИХО[0]:
        print(("  ok  " if ок else "  FAIL") + f" {имя}" + ("" if ок else f":\n        дали {дали!r}\n        ждём {ждём!r}"))
    if not ок:
        FAIL.append("· " + имя if пропуск else имя)


def раздел(t):
    if not ТИХО[0]:
        print(t)


# ── Код страницы ─────────────────────────────────────────────────────────────
ИМЕНА = ("MONTHS_RU", "MONTHS_GEN", "escS", "_setText", "FB", "FB_TTL", "fbMonthT", "fbMonthAdd", "fbFmt", "fbFmtN", "fbDayT", "fbCls", "fbBook", "fbStale", "fbLoad",
         "fbApply", "fbDropFrom", "fbCur", "fbRepaint", "fbPagePaint", "fbMonthScreen",
         # список «Зарплаты»
         "RPO", "rpoStat", "rpoSummary", "rpoMoney", "fbSalPay", "fbSalPayPaint", "fbActSet", "fbStaffPill", "fbSalPayCount", "fbSalPayHtml", "fbSalLast", "fbSalRow",
         "fbSalFrom", "fbSalOpen", "fbSalCalcBack", "fbSalBack", "fbSalUndo", "fbReread",
         # страница записи и шаги назад
         "FB_PH_ST", "fbPenHistDay", "fbPenOn", "fbPenExit", "fbPenFoot", "fbPenUi", "fbPenCatOf", "fbPenStale", "fbPenReview", "PYR_SUB_T", "accFinPerson",
         "navFlow", "navStill", "accBack", "pysTick")


@functools.lru_cache(maxsize=2)
def указатель(src):
    """{имя: место} объявлений верхнего уровня — страница в пять мегабайт, искать по ней каждое имя заново долго."""
    out = {}
    for m in re.finditer(r"^(?:(?:async )?function (\w+)\(|(?:const|let) (\w+)\b)", src, re.M):
        out.setdefault(m[1] or m[2], m.start())
    return out


def вырезать(src, имя):
    """Объявление верхнего уровня целиком: функция — до «}» в начале строки (или вся в одной), const — до «;»."""
    if имя not in указатель(src):
        raise ValueError(имя)
    i = указатель(src)[имя]; строка = src[i:src.index("\n", i)]
    if "function" not in строка[:16]:
        return i, src[i:re.compile(r";[ \t]*(?://[^\n]*)?\n").search(src, i).start() + 1]
    if строка.count("{") == строка.count("}"):
        return i, строка
    return i, src[i:src.index("\n}", i) + 2]


def код(src):
    имена = list(ИМЕНА) + [n for n in указатель(src) if re.match(r"zpd[A-Z]|ZPD", n)]
    return "\n".join(t for _, t in sorted(вырезать(src, n) for n in имена))


# Чужие экраны и окна — пустышками: что с ними сделали, записано
ВОКРУГ = r"""
let ACC_VIEW = '', ACC_BACK = null, ACC_WO = null, TEN = {}, _tenBusy = false, _tenAt = 1, RULES = null, DISC = null, CKL_RETURN = false;
const LOG = {open: [], nav: [], toast: [], ask: [], adv: [], pay: [], hist: [], closed: 0};
let ANSWER = [];
const NAV = {inGo: false, under: [], plain: false}, PYS = {off: [], extra: false, histTop: 0};
const askDialog = async (...a) => { LOG.ask.push(a); return ANSWER.length ? ANSWER.shift() : true; };
const _toast = t => { LOG.toast.push(t); }, _meName = () => 'Тест-старший', walStale = () => {}, fbPaint = () => {}, fbMonthNow = () => TODAY.slice(0, 7);
const loadFail = go => `<div class="load-fail"><svg class="lf-pic" viewBox="0 0 9 9"><path d="M1 1"/></svg><button onclick="${go || ''}">Ещё раз</button></div>`;
const IC = k => `<svg data-ic="${k}"></svg>`, fbPenList = () => [{id: 'auto', t: 'Превышение скорости', items: []}, {id: 'disc', t: 'Дисциплина', items: []}];
const fbSalAdv = n => { LOG.adv.push(n); }, fbPayOut = n => { LOG.pay.push(n); }, fbRpOutPage = () => { LOG.open.push('rpout'); }, fbDiscOpen = (d, top) => { LOG.open.push('disc:' + top); };
const pysOpen = () => {}, pysHistOpen = who => { LOG.hist.push([who, PYS.histTop]); }, pyaOpen = () => {}, pysUnmount = () => { PYS.off = []; }, pysLeave = () => {}, cklBar = () => {}, rpoKbOut = () => {};
const fbItemOn = () => false, fbSalSum = 0, accClose = () => { LOG.closed++; }, SCAN = {stop(){}};
const qrnBack = () => false, ddsBack = qrnBack, budBack = qrnBack, rtsBack = qrnBack, anlBack = qrnBack, fbSelClose = qrnBack, pyqBack = qrnBack, pysBack = qrnBack, pyrAddBack = qrnBack, pyaBack = qrnBack;
const FB_VIEWS = {finperson: () => accFinPerson(), finrpout: () => fbSalPay(true), finhist: () => { LOG.open.push('hist-paint'); }};
function rpoMount(page, key, html){
  const ov = document.getElementById('accOv'), mid = document.getElementById('accMid'); ov.classList.remove('zpd'); ov.classList.add('rpo');
  mid.innerHTML = `<div id="ambar-rp-design"><div class="rp-scroll" id="rpScroll"><main id="fbPayBody" class="rp-page-content rp-fwd">${html}</main></div></div>`;
}
function rpoPaint(html){ const b = document.getElementById('fbPayBody'); if(b) b.innerHTML = html; }
function accOpen(id, own){
  LOG.open.push(id); ACC_VIEW = id;
  if(id !== 'finperson'){ FB.advFrom = null; FB.calcFrom = null; }
  document.getElementById('accOv').classList.remove('zpd', 'rpo', 'pen-ui');
  document.getElementById('accMid').innerHTML = '<div class="exp-empty">Загрузка…</div>'; document.getElementById('accFoot').innerHTML = '';
  (own || FB_VIEWS[id] || (() => {}))();
}
function navGo(dir, fn){ LOG.nav.push(dir); NAV.inGo = true; try{ fn(); }finally{ NAV.inGo = false; } }
"""

НОД = r"""
'use strict';
const fs = require('fs'), F = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')), {страница, El} = require(F.dom);
const N = s => String(s == null ? '' : s).replace(/[\u00a0\u202f]/g, ' ').replace(/\s+/g, ' ').trim();
// слова узла как на экране: у соседних узлов — через пробел, значки не в счёт
const слова = el => { const out = [], иди = n => { if(n.nodeType === 3) out.push(n.textContent); else if(n.tagName !== 'SVG' && !n.hidden){ out.push(' '); n.childNodes.forEach(иди); out.push(' '); } }; if(el) иди(el); return N(out.join('')); };
El.prototype.select = function(){ м.выделено = this.attrs.name; };
let PENDING = 0; const SENT = [], NET = [];      // NET — что случится со следующим запросом: cut — не ушёл, lost — ушёл, ответа нет, hang — молчит, 500
const сеть = async (url, o = {}) => {
  const путь = String(url).replace(F.api || '', ''), метод = o.method || 'GET', k = NET.findIndex(x => x.rx.test(метод + ' ' + путь)), как = k < 0 ? '' : NET.splice(k, 1)[0].как;
  SENT.push([метод, путь.replace(/^\/api\/owner\//, '').split('?')[0], o.body ? JSON.parse(o.body) : null]);
  if(как === 'cut') throw new TypeError('Failed to fetch');
  if(как === 'hang') return new Promise((_, no) => o.signal.addEventListener('abort', () => no(new Error('aborted'))));
  if(как === '500') return {ok: false, status: 500, json: async () => ({})};
  PENDING++;
  try{ const r = await fetch(url, {...o, signal: undefined}), t = await r.text(); if(как === 'lost') throw new TypeError('Failed to fetch'); return {ok: r.ok, status: r.status, json: async () => JSON.parse(t)}; }
  finally{ PENDING--; }
};
const м = страница({начало: Date.parse(F.today + 'T14:00:00Z'), медиа: ['reduce'], вещи: {fetch: сеть, location: {search: '', origin: F.api || ''}},
  размеры: {'.rp-payment[data-n]': el => {      // строка выше на 20 за каждую подпись
    const sc = el.closest('.rp-scroll'), h = x => 76 + 20 * x.querySelectorAll('.rp-payment-meta > span').length; let top = 200 - (sc.scrollTop || 0);
    for(const x of sc.querySelectorAll('.rp-payment[data-n]')){ if(x === el) break; top += h(x); } return [400, h(el), 0, top]; }},
  тело: '<div id="accOv" class="show"><button id="bk" onclick="accBack()"></button><b id="accTitle"></b><i id="accSub"></i><div id="accAct"></div><div id="accMid"></div><div id="accFoot"></div></div>'});
м.ctx.Telegram.WebApp.initData = '1';
м.исполнить(fs.readFileSync(F.apijs, 'utf8'));
м.исполнить(`const TODAY = ${JSON.stringify(F.today)};` + F.around + F.page);
const P = x => м.исполнить(x), $ = м.$, $$ = s => [...м.$$(s)], LOG = P('LOG'), FB = P('FB'), ZPD = P('ZPD');
const ждать = async () => { for(let i = 0; i < 900; i++){ await new Promise(r => setTimeout(r, 3)); await м.тихо(); if(!PENDING){ await м.тихо(); if(!PENDING) break; } } await м.идут(0); };
const число = s => { s = N(s); return s === '—' ? null : +s.replace(/ /g, '').replace('−', '-').replace('+', ''); };
const книга = (people, more) => ({month: F.month, pay: {roles: [{id: 'driver', t: 'Водители'}, {id: 'trainee', t: 'Ученики'}], totals: {}, history: [], people, ...more}});
const из = html => { const e = м.doc.createElement('div'); e.innerHTML = html; return e; };
const out = {};

// ── А ──
function прогноз(){
  FB.month = F.month;
  return F.cases.map(c => {
    FB.months[F.month] = книга([c.p]); FB.at[F.month] = P('Date.now()');
    const h = {...c.h, name: c.p.name}, e = из(P('zpdImpact')({item: h}, c.upd || undefined)), nums = s => [...e.querySelectorAll(s)].map(x => число(x.textContent));
    const facts = nums('.zpd-factor .zpd-num'), same = nums('.zpd-same .zpd-num'), pair = same.length ? [same[0], same[0]] : nums('.zpd-compare .zpd-num');
    return [P('zpdNext')(c.p, h, c.upd || undefined), pair, facts.includes(null) || !facts.length ? null : facts.reduce((a, b) => a + b, 0)];
  });
}

// ── Б ──
const строка = e => ({имя: слова(e.querySelector('.rp-payment-name')), подписи: [...e.querySelectorAll('.rp-payment-meta > span')].map(слова), сумма: слова(e.querySelector('.rp-money')),
  кнопки: [...e.querySelectorAll('.rp-pay-pair button')].map(слова), paid: e.querySelector('.rp-payment').dataset.paid === 'true',
  врозь: !e.querySelector('.rp-pay-open button, .rp-pay-open .rp-pay-pair')});
const расчёт = e => ({шапка: слова(e.querySelector('.zpd-kicker')), число: слова(e.querySelector('.zpd-main')), тон: e.querySelector('.zpd-hero').dataset.tone,
  полоска: !!e.querySelector('.zpd-share'), нет: слова(e.querySelector('.zpd-none')), крупно: слова(e.querySelector('.zpd-convert')),
  блоки: [...e.querySelectorAll('.zpd-block')].map(b => [слова(b.querySelector('.zpd-cap')), ...[...b.querySelectorAll('.zpd-line')].map(r => (r.tagName === 'BUTTON' ? '› ' : '') + слова(r))]),
  итог: слова(e.querySelector('.zpd-result')), карточек: e.querySelectorAll('.zpd-card').length});
function виды(){
  FB.month = F.month;
  return {строки: F.people.map(p => строка(из(P('fbSalRow')(p)))), расчёты: F.people.map(p => расчёт(из(P('zpdBreak')(p.sheet, F.month)))),
    голый: расчёт(из(P('zpdBreak')(P('zpdBare')({...F.people[0], left: 0, paid: 700, payouts: [{id: 'x', day: '2026-12-28', amount: 700}]}), F.month))),
    куски: F.glue.map(s => из(P('zpdWords')(s)).innerHTML.replace(/\u00a0/g, '_'))};
}

// ── В ──
const экран = () => `${N($('#accTitle').textContent)} / ${N($('#accSub').textContent)} / ${слова($('#accMid'))}`;
const кн = k => $(`#accMid [data-cmd="${k}"]`), тап = async el => { if(!el) return 'нет'; м.тап(el); await ждать(); return 'inert' in (el.attrs || {}) ? 'заперто' : ''; };
const строкаЧеловека = n => $$('.rp-payment[data-n]').find(x => x.dataset.n === n), открыть = n => тап(строкаЧеловека(n).querySelector('.rp-pay-open'));
const строкаЗаписи = k => $$('#accMid .zpd-line[data-cmd]').find(x => слова(x).startsWith(k)), ввод = async (name, v) => { const i = $(`#accMid [name=${name}]`); i.value = v; м.событие(i, 'input'); await ждать(); };
const назад = async () => { м.тап($('#bk')); await ждать(); };
const запись = () => SENT.filter(s => s[0] !== 'GET').map(s => [s[0], s[1].replace(/writeoff\/[^/]+/, 'writeoff/…').replace('finance/book/', ''), s[2]]);
const чисто = () => { SENT.length = 0; LOG.toast.length = 0; LOG.nav.length = 0; LOG.ask.length = 0; LOG.open.length = 0; };
const итог = () => ({послали: запись(), сказали: LOG.toast.map(N), экран: экран()});
const поля = () => { const i = n => $(`#accMid [name=${n}]`); return i('total') && {сумма: N(i('total').value), слово: i('comment').value, верно: i('total').getAttribute('aria-invalid') === 'false', способ: $$('#accMid [aria-pressed="true"]').map(слова),
  месяц: слова($('#accMid .zpd-per')), сохранить: !кн('save').disabled, станет: слова($('#accMid .zpd-effect')), срок: !$('#accMid .zpd-period').inert}; };
const чужой = async (метод, путь, body) => { const r = await fetch(F.api + '/api/owner/' + путь, {method: метод, headers: {Authorization: 'tma 1', 'Content-Type': 'application/json'}, body: body ? JSON.stringify({as: 'Тест-второй', month: F.month, ...body}) : undefined}); return r.status; };
const запишет = (rx, как) => NET.push({rx, как});

async function ход(){
  const Ч = F.who, O = out;
  P('ACC_VIEW = "finrpout"'); FB.month = F.month; await P('fbLoad')(F.month, true); P('fbSalPay()');
  O.список = {заголовок: `${N($('#accTitle').textContent)} / ${N($('#accSub').textContent)} / ${слова($('#accAct'))}`, сводка: слова($('.rp-summary')), строка: слова(строкаЧеловека(Ч.а))};
  // соседние кнопки — сами по себе: расчёт не открывают
  await тап(строкаЧеловека(Ч.а).querySelectorAll('.rp-pay-pair button')[0]); await тап(строкаЧеловека(Ч.а).querySelectorAll('.rp-pay-pair button')[1]);
  O.соседи = {аванс: LOG.adv.slice(), оплатил: LOG.pay.slice(), ход: LOG.nav.slice(), заголовок: N($('#accTitle').textContent)};

  // строка → расчёт → запись → назад, назад, назад
  $('#rpScroll').scrollTop = 150; чисто();
  await открыть(Ч.а); O.расчёт = {экран: экран(), ход: LOG.nav.slice(), класс: $('#accOv').classList.contains('zpd')};
  $('#accMid .zpd-scroll').scrollTop = 120;
  await тап(строкаЗаписи('Штраф')); O.запись = {экран: экран(), ход: LOG.nav.slice()};
  await назад(); O.назад1 = {заголовок: N($('#accTitle').textContent), место: $('#accMid .zpd-scroll').scrollTop, ход: LOG.nav.slice()};
  await назад(); O.назад2 = {заголовок: N($('#accTitle').textContent), место: $('#rpScroll').scrollTop, вид: P('ACC_VIEW'), ход: LOG.nav.slice()};

  // правка на месте: поля, крестик, стрелка, неверная сумма
  await открыть(Ч.а); await тап(строкаЗаписи('Штраф')); чисто();
  await тап(кн('edit')); O.правка = {...поля(), фокус: м.doc.activeElement && м.doc.activeElement.attrs.name, выделено: м.выделено};
  await ввод('comment', 'временно'); await тап(кн('discard')); O.крестик = {экран: экран(), фокус: слова(м.doc.activeElement) || м.doc.activeElement.dataset.cmd};
  await тап(кн('edit')); await ввод('total', '700'); O.сумма700 = поля(); await назад(); O.стрелка = {поля: поля(), заголовок: N($('#accTitle').textContent), послали: запись()};
  await тап(кн('edit')); O.неверно = [];
  for(const v of ['', '0', '12а', '-5', '1000000', '2']){ await ввод('total', v); const п = поля(); O.неверно.push([v, п.верно, п.сохранить]); }
  O.неверно_станет = поля().станет;
  await ввод('total', '1 000'); O.прежняя = поля().сохранить;
  await тап(кн('once')); O.разово = поля();
  await тап(кн('split')); await тап($('#accMid [data-months="4"]')); O.четыре = поля();
  // один комментарий: сумма и платёж уходят прежними до копейки
  await тап($('#accMid [data-months="3"]')); await ввод('comment', '  договорились  '); O.слово = поля(); await тап(кн('save')); O.слово_после = итог();
  // правка суммы и способа: сказанное заранее равно тому, что стало
  await тап(строкаЗаписи('Штраф')); await тап(кн('edit')); await ввод('total', '1201'); await тап($('#accMid [data-months="2"]')); O.два = поля(); чисто(); await тап(кн('save')); O.два_после = итог();

  // вопрос: «Назад», потом да; два нажатия подряд — один запрос
  await назад(); await открыть(Ч.б); await тап(строкаЗаписи('Штраф')); чисто();
  await тап(кн('forgive')); O.вопрос = {экран: слова($('#accMid .zpd-record-foot')), заперто: $('#accMid .zpd-scroll').inert, послали: запись()};
  await тап(кн('decline')); O.вопрос_нет = {экран: слова($('#accMid .zpd-record-foot')), заперто: $('#accMid .zpd-scroll').inert};
  await тап(кн('forgive')); await назад(); O.вопрос_стрелка = {экран: слова($('#accMid .zpd-record-foot')), заголовок: N($('#accTitle').textContent)};
  await тап(кн('forgive')); { const b = кн('approve'); м.тап(b); м.тап(b); P('zpdPenCmd')('approve', b); м.тап($('#bk')); O.ждём = {кнопки: $$('#accMid .zpd-record-foot button').map(x => x.disabled), заперто: $('#accMid .zpd-scroll').inert}; await ждать(); } O.амнистия = {...итог(), ход: LOG.nav.slice()};
  await назад(); O.список2 = слова(строкаЧеловека(Ч.б));

  // удержание по списанию: правки нет, снимаем только его долю. Тем временем строка выше в списке подросла на подпись
  $('#rpScroll').scrollTop = 130; await открыть(Ч.в); await чужой('POST', 'finance/book/pay/item', {name: Ч.б, kind: 'hold', amount: 10, day: '2026-12-30'}); await тап(строкаЗаписи('Удержание')); O.списание = {экран: экран(), карандаш: !!кн('edit')}; чисто();
  P('ACC_WO = {old: true}'); await тап(кн('forgive')); await тап(кн('approve')); O.списание_после = {...итог(), прежний: P('ACC_WO')};
  await назад(); O.место3 = [слова(строкаЧеловека(Ч.б)), $('#rpScroll').scrollTop];

  // второй старший успел раньше
  await открыть(Ч.д); await тап(строкаЗаписи('Штраф')); await тап(кн('edit')); await ввод('total', '100'); чисто();
  O.поправил = [await чужой('POST', 'finance/book/pay/item/edit', {id: F.ids.д, amount: 280, per_month: 0, note: 'по-другому'})]; await тап(кн('save')); O.поправил.push(итог());
  await назад(); await назад(); await открыть(Ч.е); await тап(строкаЗаписи('Штраф')); await тап(кн('edit')); await ввод('total', '100'); чисто();
  O.снял = [await чужой('DELETE', 'finance/book/pay/item', {id: F.ids.е})]; await тап(кн('save')); O.снял.push(итог());
  await назад(); await открыть(Ч.ж); await тап(строкаЗаписи('Штраф')); чисто();
  O.выплатил = [await чужой('POST', 'finance/book/pay/out', {name: Ч.ж, amount: 4180, day: '2026-12-29', pay: 'cash'})]; await тап(кн('forgive')); await тап(кн('approve')); O.выплатил.push(итог());
  await назад(); O.выплатил.push(слова(строкаЧеловека(Ч.ж)));

  // сеть: не ушло — набранное цело; сервер молчит 20 с; ушло, а ответ потерялся
  await открыть(Ч.з); await тап(строкаЗаписи('Штраф')); await тап(кн('edit')); await ввод('total', '230'); await ввод('comment', 'набрано'); чисто();
  запишет(/^POST .*item\/edit/, 'cut'); await тап(кн('save')); O.не_ушло = {...поля(), сказали: LOG.toast.map(N), послали: запись().length};
  запишет(/^POST .*item\/edit/, '500'); await тап(кн('save')); O.пятьсот = {...поля(), сказали: LOG.toast.map(N).slice(1), послали: запись().length};
  запишет(/^POST .*item\/edit/, 'hang'); м.тап(кн('save')); await м.идут(19000); O.молчит = {заперто: кн('save').disabled}; await м.идут(1500); await ждать(); O.молчит.после = поля(); O.молчит.сказали = LOG.toast.map(N).slice(2);
  чисто(); запишет(/^POST .*item\/edit/, 'lost'); await тап(кн('save')); O.потерялся = итог();
  await тап(строкаЗаписи('Штраф')); чисто(); запишет(/^DELETE .*pay\/item/, 'lost'); запишет(/^GET .*finance\/book/, 'cut'); await тап(кн('forgive')); await тап(кн('approve')); O.вслепую = {...итог(), вопрос: слова($('#accMid .zpd-record-foot'))};
  чисто(); await тап(кн('approve')); O.вслепую_ещё = итог();      // первая попытка прошла: вторая это видит и ничего не ломает

  // книга обновилась под открытой записью: набранное цело, «что станет» — по новой книге; ничего не начато — запись свежей
  await назад(); await открыть(Ч.и); await тап(строкаЗаписи('Штраф')); await чужой('POST', 'finance/book/pay/item', {name: Ч.и, kind: 'hold', amount: 55, day: '2026-12-30'});
  await P('fbLoad')(F.month, true); P('fbRepaint()'); O.свежая = экран();
  await тап(кн('edit')); await ввод('total', '190'); await ввод('comment', 'печатаю'); await чужой('POST', 'finance/book/pay/item', {name: Ч.и, kind: 'hold', amount: 45, day: '2026-12-30'});
  await P('fbLoad')(F.month, true); P('fbRepaint()'); P('fbPagePaint()'); O.печатаю = поля();
  // и под расчётом: лента под пальцем не едет, список поверх не встаёт
  await назад(); await назад(); $('#accMid .zpd-scroll').scrollTop = 64; await чужой('POST', 'finance/book/pay/item', {name: Ч.и, kind: 'bonus', amount: 100, day: '2026-12-30'});
  await P('fbLoad')(F.month, true); P('fbRepaint()'); O.под_расчётом = {экран: экран(), место: $('#accMid .zpd-scroll').scrollTop, вид: P('ACC_VIEW')};
  await назад();

  // закрытая выплата: строки не нажимаются; отменили выплату — снова живые. Выплата за ноябрь сделана в декабре: ноябрь перечитан
  await открыть(Ч.г); O.закрыта = {экран: экран(), живых: $$('#accMid .zpd-line[data-cmd]').length}; await назад();
  чисто(); await тап($$('.rp-payment[data-n]').find(x => x.dataset.n === Ч.г).querySelectorAll('.rp-pay-pair button')[1]); O.отменили = {...итог(), экран: слова(строкаЧеловека(Ч.г)), спросили: LOG.ask.map(a => a.map(N))};
  FB.month = F.prev; await P('fbLoad')(F.prev, true); P('fbSalPay()'); O.ноябрь = слова(строкаЧеловека(Ч.к));
  чисто(); await тап(строкаЧеловека(Ч.к).querySelectorAll('.rp-pay-pair button')[1]); O.ноябрь_после = {строка: слова(строкаЧеловека(Ч.к)), чтений: SENT.filter(s => s[0] === 'GET').length};
  FB.month = F.month; await P('fbLoad')(F.month, true); P('fbSalPay()');

  // пришли из «Истории штрафов» и ленты человека — назад туда же; вернуть амнистию
  const x = P('fbCur')(P('fbBook')(F.month)).history.find(h => h.id === F.ids.б); чисто();
  P('ACC_VIEW = "finhist"'); P('navGo')(1, () => P('fbPenReview')(x, 'finhist')); O.из_истории = {экран: экран(), кнопка: слова($('#accMid .zpd-record-foot'))};
  м.тап(кн('restore')); м.тап($('#bk')); O.вернуть_ждём = [N($('#accTitle').textContent), LOG.nav.slice()]; await ждать(); O.вернули = {послали: запись(), сказали: LOG.toast.map(N), открыли: LOG.open.slice(0, 1), ход: LOG.nav.slice()};
  P('FB.personSub = "hist"'); P('fbPenReview')(P('fbCur')(P('fbBook')(F.month)).history.find(h => h.id === F.ids.б), 'personhist', 333); чисто(); await назад(); O.из_ленты = {открыли: LOG.open.slice(), лента: LOG.hist.slice(-1)};

  // «Зарплаты» открыли со страницы «РП»: назад — туда же, а не на «РП−»
  P('ACC_VIEW = "finrp"'); P('fbSalPay()'); await открыть(Ч.д); чисто(); await назад(); O.из_рп = {открыли: LOG.open.slice(), строка: !!строкаЧеловека(Ч.д)};

  // книги нет: серая страница, сбой, повтор
  P('accOpen("finrpout")'); чисто(); delete FB.months[F.month]; FB.person = Ч.а; FB.personSub = 'calc'; P('PYR_SUB_T'); запишет(/^GET .*finance\/book/, 'cut');
  P('accOpen("finperson")'); O.ждёт = {заперто: $('#accMid .zpd-loading').inert, заголовок: `${N($('#accTitle').textContent)} / ${N($('#accSub').textContent)}`}; await ждать();
  O.сбой = {экран: экран(), картинка: !!$('#accMid .zpd-failed svg.lf-pic')}; await тап(кн('retry')); O.повтор = слова($('#accMid .zpd-hero'));
  O.ошибки = м.ошибки;
}

(async () => {
  if(F.cases) out.прогноз = прогноз();
  if(F.people) out.виды = виды();
  if(F.api) await ход();
  out.ошибки = м.ошибки;
  fs.writeFileSync(process.argv[3], JSON.stringify(out)); process.exit(0);
})().catch(e => { out.упал = String(e && e.stack || e).slice(0, 900); out.ошибки = м.ошибки; fs.writeFileSync(process.argv[3], JSON.stringify(out)); process.exit(0); });
"""


async def узел(src, F):
    F = {"today": T.СЕГОДНЯ, "month": М, "prev": ПМ, "dom": os.path.join(ЗДЕСЬ, "live_dom.js"), "apijs": os.path.join(T.ROOT, "owner", "api.js"), "around": ВОКРУГ, "page": код(src), **F}
    with tempfile.TemporaryDirectory() as tmp:
        js, data, ответ = (os.path.join(tmp, n) for n in ("run.js", "data.json", "out.json"))
        open(js, "w", encoding="utf-8").write(НОД)
        json.dump(F, open(data, "w", encoding="utf-8"), ensure_ascii=False)
        p = await asyncio.create_subprocess_exec("node", js, data, ответ, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, env={**os.environ, "TZ": "Asia/Dubai"})
        try:
            so, se = await asyncio.wait_for(p.communicate(), 90)
        except asyncio.TimeoutError:
            p.kill(); await p.wait()
            return {"упал": "не дождались"}
        return json.load(open(ответ, encoding="utf-8")) if os.path.exists(ответ) else {"упал": (se or so).decode()[-900:]}


def снимок(дело, вещи, п):
    """Расклад, каким он ложится в выплату п: человек — до неё."""
    return {п["id"]: T.ps.snap(T.месяц(items=вещи, **дело)[0], T.ps.index(вещи, "Х"), М, {**п, "_id": п["id"]})}


# ── А. Прогноз против сервера ────────────────────────────────────────────────
def случаи(n):
    """Случайные месяцы: запись, правка или амнистия — и остаток, каким его посчитает сервер, когда это запишут."""
    rnd, дано, ждём = random.Random(20270101), [], []
    while len(дано) < n:
        дело = dict(rate=rnd.choice([4500, 5000, 1300, 3333.33, None, 200]), cur=rnd.choice(["AED", "AED", "USD"]), unit=rnd.choice(["month", "month", "month", "day"]),
                    bonus=rnd.choice([None, None, 333, 500.5]), days=rnd.choice([None, 11, 24]), usd=rnd.choice([3.67, 3.68]),
                    work=rnd.choice([[], [], [{"from": "2026-12-09", "to": ""}], [{"from": "2026-10-01", "to": "2026-12-12", "nopay": True}],
                                     [{"from": "2026-10-01", "to": "2026-12-21", "nopay": True}], [{"from": "2026-12-02", "to": "2026-12-07"}, {"from": "2026-12-18", "to": ""}]]))
        вещи = [T.вещь(f"i{k}", rnd.choice(["fine", "fine", "hold", "advance", "loan", "bonus"]), rnd.choice([100, 250.5, 1000, 99.99, 1500, 2700]), f"2026-12-{rnd.randint(1, 31):02d}",
                       per=rnd.choice([0, 0, 125, 333, 700.5]), frm=rnd.choice([М, М, ПМ, "2026-09", "2026-01"])) for k in range(rnd.randint(1, 5))]
        было, _ = T.месяц(items=вещи, **дело)
        платы, снимки, жребий = [], {}, rnd.random() if было["left"] > 300 else 1
        if жребий < .3:
            платы = [T.плата("p", round(было["left"] * rnd.choice([.3, .6])), "2026-12-15")]
        elif жребий < .5:                                     # рассчитались, а потом начислили и удержали ещё
            платы = [T.плата("p", T.ps.whole(было["left"]), "2026-12-15")]; снимки = снимок(дело, вещи, платы[0])
            вещи += [T.вещь(f"l{k}", вид, rnd.choice([100, 250.5, 400, 900]), "2026-12-30", at=T.в("2026-12-30")) for k, вид in enumerate(["bonus", rnd.choice(["fine", "hold"]), rnd.choice(["bonus", "fine"])])]
        p, s = T.месяц(items=вещи, pays=платы, snaps=снимки, **дело)
        можно = [x for x in s["withheld"] + s["after"] if x.get("rec")] if s["state"] != "paid" else []
        if not можно:
            continue
        h = rnd.choice(можно)["rec"]
        вид, upd = rnd.choice(["амнистия", "правка", "правка", "слово"]), None
        if вид == "слово":
            upd = {"amount": h["amount"], "per": h["per_month"]}
        elif вид == "правка":
            сумма, мес = rnd.randint(1, 3000), rnd.choice([1, 2, 3, 4, 6])
            per = -(-сумма // мес) if мес > 1 else 0
            if per * (мес - 1) >= сумма:
                continue
            upd = {"amount": сумма, "per": per}
        after = [dict(i) for i in вещи]
        it = next(i for i in after if i["_id"] == h["id"])
        it.update({"cancelled_at": T.в("2026-12-31")} if upd is None else {"amount": upd["amount"], "per_month": upd["per"] if 0 < upd["per"] < upd["amount"] else 0})
        стало = T.ps.whole(T.месяц(items=after, pays=платы, snaps=снимки, **дело)[0]["left"])
        дано.append({"p": dict(p, name=f"Тест-{len(дано)}", sheet=s), "h": h, "upd": upd})
        ждём.append([стало, [s["head"], стало], None if upd or all(r["v"] is None for r in s["earned"]) else s["head"]])
    return json.loads(json.dumps(дано, default=str)), ждём



# ── Б. Виды ──────────────────────────────────────────────────────────────────
def люди():
    """Люди пакета (T.ЛЮДИ) и то, чего в нём нет, — тем же путём, что в книге."""
    вещь, плата, штраф = T.вещь, T.плата, T.вещь("f", "fine", 105, "2026-12-09", reason="Дисциплина · опоздание")
    дело, п = dict(rate=1500, cur="USD"), плата("p1", 5400, "2026-12-29")
    лист = [(что, как) for что, как, *_ in T.ЛЮДИ]
    лист += [("выплачено", dict(дело, items=[штраф], pays=[п], snaps=снимок(дело, [штраф], п))),
             ("выплачено, а потом штраф", dict(дело, items=[штраф, вещь("g", "fine", 300, "2026-12-30", at=T.в("2026-12-30"), reason="Превышение скорости · Более 70 км/ч")], pays=[п], snaps=снимок(дело, [штраф], п))),
             ("выплачено, а потом премия и удержание", dict(дело, items=[штраф, вещь("b", "bonus", 900, "2026-12-30", at=T.в("2026-12-30")), вещь("g", "hold", 100, "2026-12-31", at=T.в("2026-12-31"))],
                                                            pays=[п], snaps=снимок(дело, [штраф], п))),
             ("выплачено, а потом амнистия", dict(дело, items=[dict(штраф, cancelled_at=T.в("2026-12-30"), cancelled_by="Тест")], pays=[п], snaps=снимок(дело, [штраф], п))),
             ("уехал «без выплаты», ничего не выдали", dict(work=[{"from": "2026-10-01", "to": "2026-12-12", "nopay": True}])),
             ("выплачено двумя частями", dict(pays=[плата("p1", 2000, "2026-12-20"), плата("p2", 2500, "2026-12-28")])),
             ("старая выплата сходится с книгой", dict(rate=5000, pays=[плата("p1", 4700, "2026-12-29")], items=[вещь("f", "fine", 200, "2026-12-09"), вещь("a", "advance", 100, "2026-12-10")])),
             ("старая выплата: состав не сохранён", dict(rate=5000, pays=[плата("p1", 4900, "2026-12-29")], items=[вещь("f", "fine", 200, "2026-12-09"), вещь("a", "advance", 100, "2026-12-10")]))]
    out = []
    for что, как in лист:
        r, s = T.месяц(**как)
        out.append((что, dict(r, name="Тест", title="Тест", sheet=s)))
    return out


# Ожидаемое — руками по пакету: «подписи | сумма | кнопки» у строки списка и «шапка | число тон | блоки | итог» у
# страницы; «›» — строка нажимается.
ВИДЫ = {
    "оклад в дирхамах": ("10 050 AED в месяц | 10 050 AED | Аванс, Оплатил", "К выплате Декабрь 2026 | 10 050 AED gold | Начислено: Оклад 10 050"),
    "оклад в долларах": ("2 500 $ в месяц | 9 175 AED | Аванс, Оплатил",
                         "К выплате Декабрь 2026 | 9 175 AED gold | Начислено: Оклад 9 175 Ставка в месяц 2 500 $ × Курс 3,67"),
    "неполный месяц в долларах": ("3 000 $ в месяц · 17 из 31 дн | 6 038 AED | Аванс, Оплатил",
                                  "К выплате Декабрь 2026 | 6 038 AED gold | Начислено: Оклад 6 038 Ставка в месяц 3 000 $ × Курс 3,67 17 из 31 дн · с 15 декабря"),
    "премия за месяц и разовая": ("9 000 AED в месяц / премия 800 | 9 800 AED | Аванс, Оплатил",
                                  "К выплате Декабрь 2026 | 9 800 AED gold | Начислено 9 800: Оклад 9 000; Премия за месяц +500; Премия +300 Смена в праздник · 31 декабря"),
    "штраф и удержание": ("5 500 AED в месяц / удержано 350 | 5 150 AED | Аванс, Оплатил",
                          "К выплате Декабрь 2026 | 5 150 AED gold полоска | Начислено: Оклад 5 500 | Удержано −350: › Штраф −200 Дисциплина · 9 декабря; "
                          "› Удержание −150 Ошибка в сверке · 17 декабря | К выплате 5 150"),
    "штраф по частям, аванс и премия за стаж": ("4 500 AED в месяц / удержано 1 500 · премия 1 000 | 4 000 AED | Аванс, Оплатил",
        "К выплате Декабрь 2026 | 4 000 AED gold полоска | Начислено 5 500: Оклад 4 500; Премия за стаж +1 000 6 месяцев · 12 декабря | Удержано −1 500: "
        "› Штраф −500 Превышение скорости · 51 – 70 км/ч · 18 ноября · 500 из 1 500; Аванс −1 000 на телефон · 5 декабря | К выплате 4 000"),
    "ставка в день": ("200 AED в день · 24 дн | 4 800 AED | Аванс, Оплатил", "К выплате Декабрь 2026 | 4 800 AED gold | Начислено: Оклад 4 800 Дни работы 24 × Ставка в день 200 AED"),
    "зарплата выдана наперёд — ноль": ("4 500 AED в месяц / удержано 4 500 | — | Аванс",
                                       "К выплате Декабрь 2026 | 0 AED quiet полоска | Начислено: Оклад 4 500 | Удержано: Аванс −4 500 зарплата наперёд · 28 ноября | К выплате 0"),
    "минус": ("4 500 AED в месяц · 6 из 31 дн / удержано 1 300 | — | Аванс",
              "К выплате Декабрь 2026 | −429 AED minus | Начислено: Оклад 871 4 500 · 6 из 31 дн · с 26 декабря | Удержано −1 300: › Штраф −1 000 29 декабря; "
              "› Удержание −300 30 декабря | К выплате −429"),
    "долг частями и удержание по списанию": ("4 500 AED в месяц / удержано 620 | 3 880 AED | Аванс, Оплатил",
        "К выплате Декабрь 2026 | 3 880 AED gold полоска | Начислено: Оклад 4 500 | Удержано −620: Долг −500 на билет · 10 ноября · 500 из 2 000; "
        "› Удержание −120 Бой · Тест-водка × 1 · 19 декабря | К выплате 3 880"),
    "оклад не задан": ("оклад не задан | — | Аванс", "К выплате Декабрь 2026 | — AED quiet | Начислено: Оклад не задан"),
    "оклад не задан, а премия есть": ("оклад не задан / премия 300 | 300 AED | Аванс, Оплатил",
                                      "К выплате Декабрь 2026 | 300 AED gold | Начислено 300: Оклад не задан; Премия +300 31 декабря"),
    "выплачена часть": ("5 000 AED в месяц / выплачено 2 000 | 3 000 AED | Аванс, Оплатил",
                        "Осталось Декабрь 2026 | 3 000 AED gold | Начислено: Оклад 5 000 | Выплачено: 28 декабря −2 000 | Осталось 3 000"),
    "копейки штрафа берёт на себя оклад": ("1 300 $ в месяц · 10 из 31 дн / удержано 100 · премия 107 | 1 547 AED | Аванс, Оплатил",
        "К выплате Декабрь 2026 | 1 547 AED gold полоска | Начислено 1 647: Оклад 1 540 1 300 $ × 3,67 · 10 из 31 дн · с 22 декабря; Премия за месяц +107 333 · 10 из 31 дн | "
        "Удержано: › Штраф −100 28 декабря | К выплате 1 547"),
    "уехал «без выплаты»": ("Выплачено 10 декабря | 500 AED | Аванс, Отменить | выплачено",
        "Выплачено 10 декабря Декабрь 2026 | 500 AED paid полоска | Начислено: Оклад 1 597 4 500 · 11 из 31 дн · до 11 декабря | Удержано: Без выплаты −1 097 уехал 12 декабря | Выплачено 500"),
    "выплачено": ("Выплачено 29 декабря | 5 400 AED | Аванс, Отменить | выплачено",
                  "Выплачено 29 декабря Декабрь 2026 | 5 400 AED paid полоска | Начислено: Оклад 5 505 1 500 $ × 3,67 | Удержано: Штраф −105 Дисциплина · опоздание · 9 декабря | Выплачено 5 400"),
    "выплачено, а потом штраф": ("Выплачено 29 декабря | 5 400 AED | Аванс, Отменить | выплачено",
        "Выплачено 29 декабря Декабрь 2026 | 5 400 AED paid полоска | Начислено: Оклад 5 505 1 500 $ × 3,67 | Удержано: Штраф −105 Дисциплина · опоздание · 9 декабря | Выплачено 5 400 | "
        "отдельной карточкой — После выплаты: › Штраф −300 Превышение скорости · Более 70 км/ч · 30 декабря"),
    "выплачено, а потом премия и удержание": ("1 500 $ в месяц / удержано 205 · премия 900 · выплачено 5 400 | 800 AED | Аванс, Оплатил",
        "Осталось Декабрь 2026 | 800 AED gold полоска | Начислено: Оклад 5 505 1 500 $ × 3,67 | Удержано: Штраф −105 Дисциплина · опоздание · 9 декабря | Выплачено: 29 декабря −5 400 | "
        "После выплаты +800: Премия +900 30 декабря; › Удержание −100 31 декабря | Осталось 800"),
    "выплачено, а потом амнистия": ("1 500 $ в месяц / выплачено 5 400 | 105 AED | Аванс, Оплатил",
        "Осталось Декабрь 2026 | 105 AED gold полоска | Начислено: Оклад 5 505 1 500 $ × 3,67 | Удержано: Штраф −105 Дисциплина · опоздание · 9 декабря | Выплачено: 29 декабря −5 400 | "
        "После выплаты: Амнистия +105 Дисциплина · опоздание · 30 декабря | Осталось 105"),
    "уехал «без выплаты», ничего не выдали": ("4 500 AED в месяц · 11 из 31 дн / удержано 1 597 | — | Аванс",
        "К выплате Декабрь 2026 | 0 AED quiet полоска | Начислено: Оклад 1 597 4 500 · 11 из 31 дн · до 11 декабря | Удержано: Без выплаты −1 597 уехал 12 декабря | К выплате 0"),
    "выплачено двумя частями": ("Выплачено 28 декабря | 4 500 AED | Аванс, Отменить | выплачено",
                                "Выплачено 28 декабря Декабрь 2026 | 4 500 AED paid | Начислено: Оклад 4 500 | Выплачено 4 500 20 декабря 2 000 · 28 декабря 2 500"),
    "старая выплата сходится с книгой": ("Выплачено 29 декабря | 4 700 AED | Аванс, Отменить | выплачено",
        "Выплачено 29 декабря Декабрь 2026 | 4 700 AED paid полоска | Начислено: Оклад 5 000 | Удержано −300: Штраф −200 9 декабря; Аванс −100 10 декабря | Выплачено 4 700"),
    "старая выплата: состав не сохранён": ("Выплачено 29 декабря | 4 900 AED | Аванс, Отменить | выплачено", "Выплачено 29 декабря Декабрь 2026 | 4 900 AED paid | Состав не сохранён"),
}
КУСКИ = {      # «_» — пробел, который не рвётся; «[…]» — целиком на одной строке
    "3 000 $ × 3,67 · 17 из 31 дн · с 15 декабря": "3_000_$_×_3,67_· 17_из_31_дн_· с_15_декабря", "24 дн × 200": "24_дн_×_200", "30 октября 2025": "30_октября_2025",
    "Бой · Absolut 1 ltr × 1 · 12 декабря": "Бой_· Absolut 1_ltr_×_1_· 12_декабря",
    "Превышение скорости · 51 – 70 км/ч · 18 ноября · 500 из 1 500": "Превышение скорости_· [51 – 70 км/ч]_· 18_ноября_· 500_из_1_500",
    "Превышение скорости · Более 70 км/ч": "Превышение скорости_· [Более 70 км/ч]", "4 500 · 6 из 31 дн · 5 – 10 декабря": "4_500_· 6_из_31_дн_· [5 – 10_декабря]",
    "<b>Бой</b> · 5 дн": "&lt;b&gt;Бой&lt;/b&gt;_· 5_дн"}


def строкой(r):
    return " | ".join([" / ".join(r["подписи"]), r["сумма"], ", ".join(r["кнопки"])] + (["выплачено"] if r["paid"] else []))


def страницей(r):
    блоки = [("отдельной карточкой — " if r["карточек"] > 1 and k == len(r["блоки"]) - 1 else "") + f"{b[0]}: " + "; ".join(b[1:]) for k, b in enumerate(r["блоки"])]
    if r["итог"]:
        блоки.insert(len(блоки) - (r["карточек"] > 1), r["итог"])
    return " | ".join([r["шапка"], f"{r['число']} {r['тон']}" + (" полоска" if r["полоска"] else "")] + ([r["нет"]] if r["нет"] else []) + блоки)


def статика():
    """Данные для А и Б: считаются один раз, порчи гоняют по ним же."""
    л = люди()
    дано, ждём = случаи(1500)
    return {"cases": дано, "people": json.loads(json.dumps([p for _, p in л], default=str)), "glue": list(КУСКИ)}, ждём, [что for что, _ in л]


def сверить_статику(r, ждём, кто):
    раздел("── А. Что станет с зарплатой: страница против сервера ─────────")
    дали = r.get("прогноз") or []
    плохо = [(k, a, b) for k, (a, b) in enumerate(zip(дали, ждём)) if a != b]
    eq(f"{len(ждём)} случайных месяцев: остаток после амнистии и правки — как посчитает сервер, слагаемые сходятся с числом рядом", (len(дали), плохо[:3]), (len(ждём), []))
    eq("среди них прогноз двигается, а не стоит", sum(1 for x in ждём if x[1][0] != x[1][1]) > len(ждём) // 3, True)
    раздел("── Б. Строка списка и страница «Зарплата» ─────────────────────")
    в = r.get("виды") or {"строки": [], "расчёты": [], "голый": None, "куски": []}
    eq("у каждого вида людей есть ожидание", (sorted(кто), len(в["строки"])), (sorted(ВИДЫ), len(ВИДЫ)))
    for что, с, р in zip(кто, в["строки"], в["расчёты"]):
        eq(f"{что}: строка списка", строкой(с), ВИДЫ[что][0])
        eq(f"{что}: страница", страницей(р), ВИДЫ[что][1])
    eq("кнопки стоят рядом с нажимаемой строкой, а не внутри неё", [с["врозь"] for с in в["строки"]], [True] * len(кто))
    eq("прежний сервер, расклада нет: число, день и «Состав не сохранён»", в["голый"] and страницей(в["голый"]), "Выплачено 28 декабря Декабрь 2026 | 700 AED paid | Состав не сохранён")
    eq("подписи не рвутся в середине куска", [x.replace('<span class="fb-nw">', "[").replace("</span>", "]") for x in в["куски"]], list(КУСКИ.values()))


# ── В. Ход ───────────────────────────────────────────────────────────────────
async def засев(S):
    """Десять человек на базе в памяти, у каждого свой случай. Сумма — от оклада 4 500, у первого — 5 500."""
    В = T.ВОД
    кто = dict(zip("абвгдежзик", В))
    await S.оклад(В[0], 5500)
    ids = {"а": await S.вещь(В[0], "fine", 1000, "2026-11-18", per_month=375, reason="Превышение скорости · 51 – 70 км/ч", **{"from": ПМ}),
           "а2": await S.вещь(В[0], "hold", 150, "2026-12-17", note="Ошибка в сверке"),
           "б": await S.вещь(В[1], "fine", 250, "2026-12-09", reason="Дисциплина · опоздание")}
    wid = await T.db.writeoff_add({"day": "2026-12-19", "kind": "бой", "name": "Тест-джин", "item": "", "qty": 2, "by": В[2], "own": False, "district": "", "district_code": "", "note": "",
                                   "state": "ok", "at": T.datetime(2026, 12, 19, 18, 0, tzinfo=T.U)})
    st, r = await S.зови("POST", f"/api/owner/stock/writeoff/{wid}/compensate", {"as": T.СТАРШИЙ, "who": f"{В[2]}, {В[3]}", "amount": 300, "split": [{"who": В[2], "amount": 200}, {"who": В[3], "amount": 100}]})
    assert st == 200, (st, r)
    st, r = await S.платить(В[3], 4400)
    assert st == 200, (st, r)
    for к, сумма in (("д", 300), ("е", 310), ("ж", 320), ("з", 330), ("и", 340)):
        ids[к] = await S.вещь(кто[к], "fine", сумма, "2026-12-11", reason="Дисциплина · опоздание")
    st, r = await S.зови("POST", "/api/owner/finance/book/pay/out", {"name": кто["к"], "amount": 4500, "day": "2026-12-05", "month": ПМ, "pay": "cash", "as": T.СТАРШИЙ})
    assert st == 200, (st, r)
    return {"who": кто, "ids": ids, "wid": wid}


async def ход(src):
    await T.база()
    app = web.Application(); T.fr.setup(app); T.SR.setup(app)
    async with TestClient(TestServer(app)) as cl:
        S = T.Сервер(cl)
        F = await засев(S)
        r = await узел(src, {**F, "api": str(cl.make_url("")).rstrip("/")})
        доли = [(x["who"], x["amount"]) for x in T.db.writeoff_comp_parts(await T.db.writeoff_get(F["wid"]))]
        записи = {к: await T.db._db.fin_pay_items.find_one({"_id": i}) for к, i in F["ids"].items()}
        return r, F, доли, записи


ЗАРПЛАТА = "Зарплата Декабрь 2026 "
ЗАП_А = ("Превышение скорости 51 – 70 км/ч Весь штраф 18 ноября 1 000 AED По частям · 3 мес. 375 AED в месяц " + ЗАРПЛАТА +
         "Начислено 5 500 Часть штрафа −375 Удержание −150 К выплате 4 975 AED После амнистии 5 350 AED Амнистия на штраф")


def сверить_ход(r, F, доли, записи):
    """Ожидаемое — руками: оклад 5 500, штраф 1 000 по 375 с ноября (в декабре 375), удержание 150 — и так далее."""
    Н = lambda k: f"Тест-водитель {'абвгдежзик'.index(k) + 1}"                                          # noqa: E731

    def g(*путь):
        x = r; НЕ_ДОШЛИ[0] |= путь[0] not in r
        for k in путь:
            x = x.get(k) if isinstance(x, dict) else x[k] if isinstance(x, list) and k < len(x) else None
        return x
    пост = lambda k, rev, **b: ["POST", "pay/item/edit", {"id": F["ids"][k], "month": М, "as": T.СТАРШИЙ, "rev": rev, "calc": 1, **b}]      # noqa: E731
    версии = lambda где: [bool(re.fullmatch(r"[0-9a-f]{12}", str((x[2] or {}).get("rev")))) for x in где or []]      # noqa: E731
    без = lambda где: [[x[0], x[1], {k: v for k, v in (x[2] or {}).items() if k != "rev"}] for x in где or []]      # noqa: E731
    раздел("── В. Ход ─────────────────────────────────────────────────────")
    eq("сценарий дошёл до конца, обработчики не падали", (r.get("упал"), r.get("ошибки")), (None, []))
    eq("список: заголовок, сколько в команде, сводка и строка", (g("список", "заголовок"), g("список", "сводка"), g("список", "строка")),
       ("Зарплаты / Декабрь 2026 / Команда · 14", "К выплате 61 325 AED Выплачено 4 400 AED Осталось 56 925 AED", f"{Н('а')} 5 500 AED в месяц удержано 525 4 975 AED Аванс Оплатил"))
    eq("«Аванс» и «Оплатил» — каждая своё, расчёт не открывают", g("соседи"), {"аванс": [Н("а")], "оплатил": [Н("а")], "ход": [], "заголовок": "Зарплаты"})
    eq("нажали на строку — расчёт человека, одним сдвигом, в своей оболочке", g("расчёт"),
       {"экран": f"Зарплата / {Н('а')} / К выплате Декабрь 2026 4 975 AED Начислено Оклад 5 500 Удержано −525 Штраф −375 Превышение скорости · 51 – 70 км/ч · 18 ноября · 375 из 1 000 "
                 "Удержание −150 Ошибка в сверке · 17 декабря К выплате 4 975", "ход": [1], "класс": True})
    eq("нажали на штраф — запись: вся сумма, график и что станет с зарплатой", g("запись"), {"экран": f"Пересмотреть штраф / {Н('а')} / {ЗАП_А}", "ход": [1, 1]})
    eq("назад — расчёт того же человека на том же месте", g("назад1"), {"заголовок": "Зарплата", "место": 120, "ход": [1, 1, -1]})
    eq("ещё назад — его строка в списке на том же месте", g("назад2"), {"заголовок": "Зарплаты", "место": 150, "вид": "finrpout", "ход": [1, 1, -1, -1]})

    раздел("  · правка на месте")
    стоит = {"верно": True, "месяц": "по 375 AED в месяц", "срок": True}
    eq("карандаш раскрыл поля: сумма выделена, способ и срок — как у записи, сохранять пока нечего", g("правка"),
       {**стоит, "сумма": "1 000", "слово": "", "способ": ["По частям", "3 мес"], "сохранить": False, "станет": ЗАРПЛАТА + "К выплате 4 975 AED", "фокус": "total", "выделено": "total"})
    eq("крестик бросил набранное: запись прежняя, фокус на карандаше", g("крестик"), {"экран": f"Пересмотреть штраф / {Н('а')} / {ЗАП_А}", "фокус": "edit"})
    eq("700 на три месяца: по 234, в декабре снимут 234 — останется 5 116", g("сумма700"),
       {**стоит, "сумма": "700", "слово": "", "способ": ["По частям", "3 мес"], "месяц": "по 234 AED в месяц", "сохранить": True, "станет": ЗАРПЛАТА + "К выплате 4 975 AED После правки 5 116 AED"})
    eq("стрелка из правки закрывает правку, а не страницу; ничего не послано", g("стрелка"), {"поля": None, "заголовок": "Пересмотреть штраф", "послали": []})
    eq("пусто, ноль, буква, минус, больше 999 999, два дирхама на три месяца — неверно, сохранить нельзя", g("неверно"), [[v, False, False] for v in ("", "0", "12а", "-5", "1000000", "2")])
    eq("пока сумма неверна, зарплата под ней стоит прежней", g("неверно_станет"), ЗАРПЛАТА + "К выплате 4 975 AED")
    eq("вернули прежнюю сумму — сохранять снова нечего", g("прежняя"), False)
    eq("«Разово»: сняли бы всю сумму ещё в ноябре — в декабре ничего", (g("разово", "способ"), g("разово", "срок"), g("разово", "сохранить"), g("разово", "станет")),
       (["Разово"], False, True, ЗАРПЛАТА + "К выплате 4 975 AED После правки 5 350 AED"))
    eq("четыре месяца: по 250", (g("четыре", "способ"), g("четыре", "месяц"), g("четыре", "станет")),
       (["По частям", "4 мес"], "по 250 AED в месяц", ЗАРПЛАТА + "К выплате 4 975 AED После правки 5 100 AED"))
    eq("поменяли только слово: платёж прежние 375, а не 334; зарплата та же", (g("слово", "месяц"), g("слово", "сохранить"), g("слово", "станет")), ("по 375 AED в месяц", True, ЗАРПЛАТА + "К выплате 4 975 AED"))
    eq("ушло ровно это: сумма и платёж прежние, слово без пробелов по краям, с версией записи", (без(g("слово_после", "послали")), версии(g("слово_после", "послали"))),
       (без([пост("а", "", amount=1000, per_month=375, note="договорились")]), [True]))
    eq("сказано, что вышло, и снова расчёт — со словом в подписи", (g("слово_после", "сказали"), g("слово_после", "экран")),
       ([f"Штраф пересмотрен · {Н('а')}"], f"Зарплата / {Н('а')} / К выплате Декабрь 2026 4 975 AED Начислено Оклад 5 500 Удержано −525 Штраф −375 Превышение скорости · 51 – 70 км/ч · "
        "договорились · 18 ноября · 375 из 1 000 Удержание −150 Ошибка в сверке · 17 декабря К выплате 4 975"))
    eq("1 201 на два месяца: по 601, в декабре останется снять 600 — обещали 4 750", (g("два", "месяц"), g("два", "станет")), ("по 601 AED в месяц", ЗАРПЛАТА + "К выплате 4 975 AED После правки 4 750 AED"))
    eq("и стало 4 750", (без(g("два_после", "послали")), g("два_после", "экран")),
       (без([пост("а", "", amount=1201, per_month=601, note="договорились")]),
        f"Зарплата / {Н('а')} / К выплате Декабрь 2026 4 750 AED Начислено Оклад 5 500 Удержано −750 Штраф −600 Превышение скорости · 51 – 70 км/ч · договорились · 18 ноября · 600 из 1 201 "
        "Удержание −150 Ошибка в сверке · 17 декабря К выплате 4 750"))

    раздел("  · вопрос и запись")
    eq("«Амнистия» сначала спрашивает — на месте кнопки; карточки под вопросом не нажимаются", g("вопрос"), {"экран": f"Амнистия на штраф? {Н('б')} · 250 AED Назад Амнистия", "заперто": True, "послали": []})
    eq("«Назад» — снова кнопка", g("вопрос_нет"), {"экран": "Амнистия на штраф", "заперто": False})
    eq("стрелка закрывает вопрос, а не страницу", g("вопрос_стрелка"), {"экран": "Амнистия на штраф", "заголовок": "Пересмотреть штраф"})
    eq("пока пишется — кнопки заперты, карточки тоже", g("ждём"), {"кнопки": [True, True], "заперто": True})
    eq("два нажатия подряд и стрелка поверх — один запрос, с версией и «из расчёта»", (без(g("амнистия", "послали")), версии(g("амнистия", "послали"))),
       ([["DELETE", "pay/item", {"id": F["ids"]["б"], "month": М, "as": T.СТАРШИЙ, "calc": 1}]], [True]))
    eq("амнистия: штрафа в расчёте нет, один шаг назад", (g("амнистия", "сказали"), g("амнистия", "экран"), g("амнистия", "ход")),
       ([f"Амнистия · {Н('б')}"], f"Зарплата / {Н('б')} / К выплате Декабрь 2026 4 500 AED Начислено Оклад 4 500", [-1]))
    eq("и в строке списка — новая сумма", g("список2"), f"{Н('б')} 4 500 AED в месяц 4 500 AED Аванс Оплатил")
    eq("удержание по списанию: что списали и сколько с него; карандаша нет", g("списание"),
       {"экран": f"Удержание по списанию / {Н('в')} / Бой Тест-джин × 2 Списание 19 декабря 200 AED {ЗАРПЛАТА}Начислено 4 500 Списание −200 К выплате 4 300 AED После отмены 4 500 AED Снять удержание", "карандаш": False})
    eq("сняли только его долю: ушли имя, доля с экрана и месяц расчёта; у второго доля цела; прежний список списаний выброшен",
       (g("списание_после", "послали"), g("списание_после", "сказали"), g("списание_после", "экран"), g("списание_после", "прежний"), доли),
       ([["POST", "stock/writeoff/…/compensate", {"drop": Н("в"), "seen": 200, "as": T.СТАРШИЙ, "calc": М}]], [f"Удержание снято · {Н('в')} · 200 AED"],
        f"Зарплата / {Н('в')} / К выплате Декабрь 2026 4 500 AED Начислено Оклад 4 500", None, [(Н("г"), 100)]))

    eq("пока смотрели расчёт, строка выше подросла на подпись: своя строка стоит там же, лента сдвинулась сама", g("место3"), [f"{Н('б')} 4 500 AED в месяц удержано 10 4 490 AED Аванс Оплатил", 150])

    раздел("  · второй старший успел раньше")
    eq("поправил: его правка цела, сказано «Запись уже изменили», запись показана новой", (g("поправил", 0), len(g("поправил", 1, "послали") or []), g("поправил", 1, "сказали"), g("поправил", 1, "экран"), записи["д"]["amount"]),
       (200, 1, ["Запись уже изменили"], f"Пересмотреть штраф / {Н('д')} / Дисциплина опоздание Штраф 11 декабря 280 AED по-другому {ЗАРПЛАТА}Начислено 4 500 Штраф −280 К выплате 4 220 AED "
        "После амнистии 4 500 AED Амнистия на штраф", 280))
    eq("снял: «Уже отменено», назад в расчёт без штрафа, сумма в записи прежняя", (g("снял", 0), g("снял", 1, "сказали"), g("снял", 1, "экран"), записи["е"]["amount"]),
       (200, ["Уже отменено"], f"Зарплата / {Н('е')} / К выплате Декабрь 2026 4 500 AED Начислено Оклад 4 500", 310))
    eq("выплатил: «Расчёт уже закрыт», в расчёте выплата со штрафом, амнистии в книге нет", (g("выплатил", 0), g("выплатил", 1, "сказали"), g("выплатил", 1, "экран"), g("выплатил", 2), записи["ж"].get("cancelled_by")),
       (200, ["Расчёт уже закрыт"], f"Зарплата / {Н('ж')} / Выплачено 29 декабря Декабрь 2026 4 180 AED Начислено Оклад 4 500 Удержано Штраф −320 Дисциплина · опоздание · 11 декабря Выплачено 4 180",
        f"{Н('ж')} Выплачено 29 декабря 4 180 AED Аванс Отменить", None))

    раздел("  · сеть")
    цело = {"сумма": "230", "слово": "набрано", "верно": True, "способ": ["Разово"], "месяц": "", "сохранить": True, "станет": ЗАРПЛАТА + "К выплате 4 170 AED После правки 4 270 AED", "срок": False}
    eq("запрос не ушёл: «Не удалось сохранить», набранное цело, сумма прежняя", g("не_ушло"), {**цело, "сказали": ["Не удалось сохранить"], "послали": 1})
    eq("сервер ответил сбоем — то же", g("пятьсот"), {**цело, "сказали": ["Не удалось сохранить"], "послали": 2})
    eq("сервер молчит: ждём двадцать секунд запертыми, потом — то же", g("молчит"), {"заперто": True, "после": цело, "сказали": ["Не удалось сохранить"]})
    eq("записалось, а ответ потерялся: это видно по книге — сказано, что пересмотрен, запрос один", (len(g("потерялся", "послали") or []), g("потерялся", "сказали"), g("потерялся", "экран"), записи["з"]["amount"], записи["з"]["note"]),
       (1, [f"Штраф пересмотрен · {Н('з')}"], f"Зарплата / {Н('з')} / К выплате Декабрь 2026 4 270 AED Начислено Оклад 4 500 Удержано Штраф −230 Дисциплина · опоздание · набрано · 11 декабря К выплате 4 270", 230, "набрано"))
    eq("и книга не пришла: «Не удалось отменить», вопрос на месте", (g("вслепую", "сказали"), g("вслепую", "вопрос")), (["Не удалось отменить"], f"Амнистия на штраф? {Н('з')} · 230 AED Назад Амнистия"))
    eq("нажали ещё раз — первая попытка уже прошла: «Амнистия», без отказа", (g("вслепую_ещё", "сказали"), g("вслепую_ещё", "экран")),
       ([f"Амнистия · {Н('з')}"], f"Зарплата / {Н('з')} / К выплате Декабрь 2026 4 500 AED Начислено Оклад 4 500"))

    раздел("  · книга обновилась")
    eq("под открытой записью — она и зарплата свежие", g("свежая"), f"Пересмотреть штраф / {Н('и')} / Дисциплина опоздание Штраф 11 декабря 340 AED {ЗАРПЛАТА}Начислено 4 500 Штраф −340 Удержание −55 К выплате 4 105 AED "
       "После амнистии 4 445 AED Амнистия на штраф")
    eq("под правкой — набранное цело, зарплата по новой книге", g("печатаю"),
       {"сумма": "190", "слово": "печатаю", "верно": True, "способ": ["Разово"], "месяц": "", "сохранить": True, "станет": ЗАРПЛАТА + "К выплате 4 060 AED После правки 4 210 AED", "срок": False})
    eq("под расчётом — числа новые, лента на месте, список поверх не встал", g("под_расчётом"),
       {"экран": f"Зарплата / {Н('и')} / К выплате Декабрь 2026 4 160 AED Начислено 4 600 Оклад 4 500 Премия +100 30 декабря Удержано −440 Штраф −340 Дисциплина · опоздание · 11 декабря "
                 "Удержание −55 30 декабря Удержание −45 30 декабря К выплате 4 160", "место": 64, "вид": "finperson"})

    раздел("  · выплата и её отмена, другие входы, сбой")
    eq("закрытая выплата: строки на месте, нажимать нечего", g("закрыта"),
       {"экран": f"Зарплата / {Н('г')} / Выплачено 29 декабря Декабрь 2026 4 400 AED Начислено Оклад 4 500 Удержано Удержание −100 Бой · Тест-джин × 2 · 19 декабря Выплачено 4 400", "живых": 0})
    eq("отменили выплату — снова к выплате 4 400", (g("отменили", "спросили"), [x[:2] for x in g("отменили", "послали") or []], g("отменили", "экран")),
       ([["Отменить выплату?", f"{Н('г')} · 4 400 AED от 29 декабря уйдёт из книги.", "Отменить выплату", "Вернуться назад", "bad"]], [["DELETE", "entry"]], f"{Н('г')} 4 500 AED в месяц удержано 100 4 400 AED Аванс Оплатил"))
    eq("зарплату за ноябрь выдали в декабре: отменили — ноябрь перечитан, строка снова к выплате", (g("ноябрь"), g("ноябрь_после", "строка"), g("ноябрь_после", "чтений")),
       (f"{Н('к')} Выплачено 5 декабря 4 500 AED Аванс Отменить", f"{Н('к')} 4 500 AED в месяц 4 500 AED Аванс Оплатил", 1))
    eq("из «Истории штрафов» амнистия открыта записью с прошлым, зарплаты под ней нет", (re.sub(r"Амнистия · \d+ \S+ \d{4} ·", "Амнистия · … ·", g("из_истории", "экран") or ""), g("из_истории", "кнопка")),
       (f"Амнистия на штраф / {Н('б')} / Дисциплина опоздание Штраф 9 декабря 250 AED записал {T.СТАРШИЙ} Амнистия · … · {T.СТАРШИЙ} Вернуть штраф", "Вернуть штраф"))
    eq("пока возвращается, стрелка со страницы не уводит", g("вернуть_ждём"), ["Амнистия на штраф", [1]])
    eq("вернули штраф — без «из расчёта», назад в историю тем же сдвигом", (без(g("вернули", "послали")), g("вернули", "сказали"), g("вернули", "открыли"), g("вернули", "ход"), записи["б"].get("cancelled_at")),
       ([["POST", "pay/item/restore", {"id": F["ids"]["б"], "month": М, "as": T.СТАРШИЙ}]], [f"Штраф возвращён · {Н('б')}"], ["finhist"], [1, -1], None))
    eq("из ленты человека — назад в ленту, на то же место", (g("из_ленты", "открыли"), (g("из_ленты", "лента") or [[None, None]])[0][1]), (["finperson"], 333))
    eq("«Зарплаты» открыли со страницы «РП» — назад из расчёта туда же", g("из_рп"), {"открыли": ["finrp"], "строка": True})
    eq("книги ещё нет: та же страница серой, не нажимается", g("ждёт"), {"заперто": True, "заголовок": f"Зарплата / {Н('а')}"})
    eq("не загрузилось: наша картинка и «Попробовать ещё раз»", g("сбой"), {"экран": f"Зарплата / {Н('а')} / Не удалось загрузить Проверьте подключение к интернету и попробуйте ещё раз. Попробовать ещё раз", "картинка": True})
    eq("повторили — расчёт", g("повтор"), "К выплате Декабрь 2026 4 750 AED")


# ── Г. Порчи ─────────────────────────────────────────────────────────────────
# (что испорчено, функция, было, стало); С — ловят А и Б, Х — ход
С = (
    ("этот месяц снимает и себя", "zpdDue", "m < month && left > 0", "m <= month && left > 0"),
    ("график при прогнозе не учтён", "zpdNext", "zpdDue(h.amount, h.per_month, h.start, FB.month)", "h.amount"),
    ("«без выплаты» при прогнозе забыто", "zpdLeft", "c.keep !== null && pay > p.paid", "false"),
    ("округление вниз", "zpdWhole", "/ 100 + .5)", "/ 100)"),
    ("«Другие удержания» без новых после выплаты", "zpdImpact", "[...s.withheld, ...(part ? s.after : [])]", "[...s.withheld]"),
    ("выплаченное под записью не видно", "zpdImpact", "(p.paid ? line('Выплачено', -p.paid) : '')", "''"),
    ("доля месяца в строке пропала", "fbSalRow", "(s.share ? ` · ${s.share}` : '')", "''"),
    ("у месячного оклада — «0 дн»", "fbSalRow", "p.unit === 'day'", "true"),
    ("удержано — без строк расклада", "fbSalRow", "const minus = lines ?", "const minus = !lines ?"),
    ("снятый после выплаты штраф — ещё удержан", "fbSalRow", " && !(s.after || []).length", ""),
    ("выплаченное — остатком", "fbSalRow", "const sum = done ? p.paid", "const sum = done ? p.left"),
    ("выплачено, а «Отменить» нет", "fbSalRow", "undo = done || (p.left <= 0 && p.paid > 0)", "undo = false"),
    ("нажимается всё подряд", "zpdSection", "r.rec ? 'button' : 'div'", "'button'"),
    ("не нажимается ничего", "zpdSection", "r.rec ? 'button' : 'div'", "'div'"),
    ("позднее — внутрь закрытого расчёта", "zpdBreak", "!part && s.after.length", "false"),
    ("оклад крупно и там, где есть удержания", "zpdBreak", "!s.withheld.length && !part", "!part"),
    ("часть выплаты не показана", "zpdBreak", "part ? zpdSection('paid'", "false ? zpdSection('paid'"),
    ("две выплаты без дней", "zpdBreak", "split = closed && s.paid.length > 1", "split = false"),
    ("состав потерян, а страница молчит", "zpdBreak", "s.full === false && s.state !== 'due'", "false"),
    ("«Осталось» зовётся «К выплате»", "zpdHeadT", "s.state === 'part' ? 'Осталось'", "false ? 'Осталось'"),
    ("подписи рвутся где попало", "zpdWords", "y.replace(/ /g, '\\u00a0')", "y"),
    ("имя в разметку как есть", "zpdWords", "let t = escS(s);", "let t = String(s);"),
)
Х = (
    ("правка слова пересчитывает платёж", "zpdDraft", "per: kept ? h.per_month || 0 : per", "per: n > 1 ? Math.ceil(total / n) : 0"),
    ("неверную сумму можно сохранить", "zpdDraft", "P.draft = ok && ", "P.draft = "),
    ("нетронутое можно сохранить", "zpdDraft", "(!kept || note !== (h.note || ''))", "true"),
    ("версия записи не уходит", "zpdSend", "rev: h.rev, ", ""),
    ("сервер не знает, что из расчёта", "zpdSend", "calc = FB.penFrom === 'calc'", "calc = false"),
    ("второе нажатие — второй запрос", "zpdSend", "P.busy = on;", ""),
    ("стрелка уводит из правки", "zpdBack", "if(!fbPenOn() || !P.item || !(P.busy || P.ask || P.edit)) return false;", "return false;"),
    ("стрелка уводит, пока пишется", "zpdBack", "!(P.busy || P.ask || P.edit)", "!(P.ask || P.edit)"),
    ("вопрос не запирает карточки", "zpdAsk", "sc.inert = on;", ""),
    ("обновление книги стирает набранное", "zpdSync", "if(P.edit){ zpdDraft(); return; }", "if(P.edit){ zpdPenShow(); return; }"),
    ("открытая запись книгу не видит", "fbRepaint", "if(fbPenOn()){ zpdSync(); return; }", "if(fbPenOn()) return;"),
    ("потерянный ответ — всегда отказ", "zpdWas", "const now = zpdFresh(P.item);", "return false; const now = null;"),
    ("отказ принят за успех", "zpdWas", "const now = zpdFresh(P.item);", "return true; const now = null;"),
    ("сомнение после сбоя забыто", "zpdSend", "P.doubt = true;", ""),
    ("после сбоя правка закрыта", "zpdSend", "if(here() && P.edit) zpdDraft();", "if(here() && P.edit) zpdEdit(false);"),
    ("ждём сервер вечно", "zpdSend", "setTimeout(() => stop.abort(), 20000)", "0"),
    ("чужая правка: запись прежняя", "zpdSend", "{ P.item = now; zpdAt", "{ zpdAt"),
    ("чужую отмену зовём правкой", "zpdSend", "now && now.cancelled && !h.cancelled ? ZPD_NO.cancelled : no", "no"),
    ("доля с экрана не уходит", "zpdSend", "seen: h.amount, ", ""),
    ("список списаний остался прежним", "zpdSend", "fbPenStale(); if(kind === 'drop') ACC_WO = null;            //", "fbPenStale();            //"),
    ("у списания есть карандаш", "zpdSource", "wo || h.cancelled ? ''", "h.cancelled ? ''"),
    ("назад — в начало расчёта", "fbPenExit", "ZPD.top = top;", "ZPD.top = 0;"),
    ("назад — в начало списка", "fbSalBack", "row && from.off != null ?", "false ?"),
    ("назад — всегда на «РП−»", "fbSalBack", "from.view === 'finrp' ? 'finrp' : 'finrpout'", "'finrpout'"),
    ("из ленты — в её начало", "fbPenExit", "PYS.histTop = top;", ""),
    ("расчёт при обновлении едет в начало", "zpdPut", "el.firstElementChild.scrollTop = top;", ""),
    ("чужой месяц после отмены не перечитан", "fbSalUndo", "if(!res.book || res.book.month !== m)", "if(false)"),
    ("серую страницу можно нажать", "zpdOpen", 'aria-busy="true" inert', 'aria-busy="true"'),
    ("повтор не читает книгу", "zpdClick", "pysTick('light'); zpdOpen(FB.person);", "pysTick('light');"),
)


ПРОЦЕССОВ = 4


def испортить(src, функция, было, стало):
    i, текст = вырезать(src, функция)
    assert текст.count(было) == 1, (функция, было, текст.count(было))
    return src[:i] + текст.replace(было, стало) + src[i + len(текст):]


async def поломка(src, п, ход_ли, данные):
    """Пойман — только если провалился пункт, до которого сценарий дошёл: обрыв поимкой не считается."""
    порча = испортить(src, *п[1:])
    if ход_ли:
        r, F, доли, записи = await ход(порча)
        сверка = lambda: сверить_ход(r, F, доли, записи)      # noqa: E731
    else:
        r = await узел(порча, данные[0])
        сверка = lambda: сверить_статику(r, *данные[1:])      # noqa: E731
    до, ТИХО[0] = len(FAIL), True
    try:
        сверка()
        return [x for x in FAIL[до:] if not x.startswith(("· ", "сценарий дошёл"))], r.get("упал")
    finally:
        del FAIL[до:]; ТИХО[0] = False


async def порчи_хода(k):
    """Своя четверть порч: [имя, сколько пунктов поймало, упал ли сценарий] — строкой для старшего процесса."""
    src, out = open(PAGE, encoding="utf-8").read(), []
    for п in Х[k::ПРОЦЕССОВ]:
        поймано, упал = await поломка(src, п, True, None)
        out.append([п[0], len(поймано), упал or ""])
    print(json.dumps(out, ensure_ascii=False))
    return 0


async def main():
    src = open(PAGE, encoding="utf-8").read()
    данные = статика()
    r, (хр, F, доли, записи) = await asyncio.gather(узел(src, данные[0]), ход(src))
    eq("страница исполнилась", (r.get("упал"), r.get("ошибки")), (None, []))
    сверить_статику(r, *данные[1:])
    сверить_ход(хр, F, доли, записи)
    if FAIL or os.environ.get("SALARY_PAGE_FAST"):
        раздел("── Г. порчи не гонялись" + (": сценарий не прошёл ──" if FAIL else " (SALARY_PAGE_FAST) ──"))
    else:
        раздел("── Г. Порчи: каждую ловят пункты ──────────────────────────────")
        # А и Б — только node: по четыре разом. Ходу нужна своя база, а она на процесс одна: порчи хода — четырьмя процессами
        for k in range(0, len(С), 4):
            for п, (поймано, упал) in zip(С[k:k + 4], await asyncio.gather(*(поломка(src, п, False, данные) for п in С[k:k + 4]))):
                eq(f"пойман ({len(поймано)}{', упал: ' + упал[:80] if упал else ''}): {п[0]}", bool(поймано), True)
        части = [await asyncio.create_subprocess_exec(sys.executable, os.path.abspath(__file__), f"--порчи={k}", stdout=asyncio.subprocess.PIPE) for k in range(ПРОЦЕССОВ)]
        итоги = {имя: (поймано, упал) for p in части for имя, поймано, упал in json.loads((await p.communicate())[0].decode().splitlines()[-1])}
        for имя, *_ in Х:
            поймано, упал = итоги.get(имя, (0, "не прогнан"))
            eq(f"пойман ({поймано}{', упал: ' + упал[:80] if упал else ''}): {имя}", bool(поймано), True)
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    часть = next((a.split("=")[1] for a in sys.argv[1:] if a.startswith("--порчи=")), None)
    sys.exit(asyncio.run(main() if часть is None else порчи_хода(int(часть))))
