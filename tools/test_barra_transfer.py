"""«Барракуда»: «Переведено из РП / из ЧП» одной строкой и плюс, который ведёт в перевод и обратно
(владелец, 27 дек 2026, со снимком страницы: «видишь там написано переведено в стопку / вместе этого
должно быть написано, переведено из рп(или из чп если взяли из чп) / а ещё добавь там плюсик чтобы
если свои можно было докинуть на него нажав и сразу переместиться на меню перевода между счетами с
заранее выбранной барракудой как куда / а откуда рп по умолчанию но можно выбрать и чп / после
перевела возвращай на ту страницу откуда начали и там уже пиши общую сумму сколько перевели в общем
не надо много разных сумм писать / вот эту фразу перевели в стопку вообще забудь»).

Что проверяется:

  А. Сервер, настоящие ручки на базе в памяти, числа — со снимка: переводы за вчера ложатся во
     вчерашний день; оплата берёт с Барракуды и переведённое в тот же день; недостающее при оплате —
     из РП; в уведомлении владельцу — «из Барракуды», а не «из стопки».
  Б. Строка: счёт в названии, одна строка и одна сумма на сколько угодно переводов; без переводов — ноль
     и тот же плюс; ушло из Барракуды — своей строкой; недостающее взяли при оплате — счёта не называет.
  В. Плюс: форма перевода за день страницы, РП → Барракуда, без «Криптой» и без листания месяца;
     стрелка — на ту же страницу, день и прокрутку; каждый раз форма с начала.
  Г. Перевод: запись за день страницы, один на двойное нажатие, вопрос про прошедший день; после него —
     сразу «Барракуда» того же дня с общей суммой, без карточки итога; отказ, «не хватает», «нет» на
     вопрос — форма цела; ушли раньше ответа — сумма встаёт на место сама; открыли форму снова —
     чужой ответ её не трогает.
  Д. «Последние переводы» из этой формы: листали месяц — назад к форме того же дня с набранным.
  Е. Общая форма «Перевода» — прежняя: РП → ЧП, месяц, «Криптой», карточка итога; набранное и счета
     из формы дня в неё не попадают.
  Ж. «Не хватает в Барракуде» при оплате считает и переведённое за день (прежде не считало: докинули
     недостающее, а окно всё равно выходило).
  З. Слова «стопка» нет ни в одной строке STAR и сервера финансов, только в пояснениях к коду.
  И. Порчи: каждое испорченное правило страницы пункты обязаны поймать, дойдя до конца сценария.

На прежнем коде падают уведомление, слова и сами куски плюса — дальше сценарий не идёт.

    python3 tools/test_barra_transfer.py [--без-порч]
"""
import ast, asyncio, json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("MONGO_URI", ""); os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging
logging.disable(logging.CRITICAL)
import fuzz_finance as FF                                          # noqa: E402
import test_fin_done_flow as DF                                    # noqa: E402 — обвязка страницы: DOM, оболочки, сеть

PAGE = os.path.join(ROOT, "owner", "index.html")
СЕГ, ВЧЕРА, МЕС, ПРОШЛЫЙ = "2026-09-24", "2026-09-23", "2026-09", "2026-08"
FAIL, ВСЕГО, ТИХО = [], [0], [False]


def eq(name, got, want):
    ВСЕГО[0] += 1
    ok = got == want
    if not ТИХО[0]:
        print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)


def раздел(t):
    if not ТИХО[0]: print(t)


def _день(book, day=ВЧЕРА):
    return next((d for d in (book or {}).get("days") or [] if d["day"] == day), {})


def _стопки(book, day=ВЧЕРА):
    d = _день(book, day)
    return [d.get("stack_b"), d.get("stack_rp"), d.get("stack_np")]


# ── А. Сервер ───────────────────────────────────────────────────────────────
async def сервер():
    db, fr = await FF._сервер_готовь()
    import backdate, fin_start, owner_auth
    owner_auth.install_alerter(None)
    зови, уведомления = FF._зови, []

    async def _запомнить(*a, **k): уведомления.append([str(x) for x in a])
    backdate.notify = _запомнить
    fin_start._cache.update(day=None, at=0.0, loaded=False)
    # на снимке: на начало дня 45 000 на Барракуду, заявка 25 913, долг до дня 97 260
    await db.fin_month_set(МЕС, {"norm": 8700, "safe_b_open": 45000, "debt_b_open": 97260, "rp_open": 21300, "np_open": 8450})
    await fin_start.set_day("2026-09-22", "Т")
    await db.fin_day_set(ВЧЕРА, {"ordered_fact": 25913, "by": "Т"})
    _, b0 = await зови(fr.handle_book, "GET", None)
    if not isinstance(b0, dict) or not b0.get("days"): _, b0 = 0, await fr.build(МЕС)
    Ф = {"b0": b0, "код": {}, "res": {}}

    async def перевод(имя, сумма, откуда, куда, **k):
        код, r = await зови(fr.handle_entry_add, "POST", {"day": ВЧЕРА, "book": "mv", "amount": сумма, "comment": "", "from": откуда, "to": куда,
                                                         "as": "Т", **k})
        Ф["код"][имя], Ф["res"][имя] = код, r
        return r

    async def убрать(*имена):
        for имя in имена: await зови(fr.handle_entry_del, "DELETE", {"id": Ф["res"][имя]["id"], "as": "Т"})
    await перевод("рп", 4139, "rp", "b")
    await перевод("рп+рп", 300, "rp", "b")
    await перевод("рп+рп+чп", 861, "np", "b")
    await убрать("рп+рп", "рп")
    Ф["только чп"] = await fr.build(МЕС)
    await убрать("рп+рп+чп")
    await перевод("из барракуды", 700, "b", "rp")
    await убрать("из барракуды")
    await перевод("мимо", 500, "rp", "np")
    await убрать("мимо")
    Ф["код"]["много"], Ф["много"] = await зови(fr.handle_entry_add, "POST", {"day": ВЧЕРА, "book": "mv", "amount": 30000, "from": "rp", "to": "b", "as": "Т"})
    # недостающее взяли прямо при оплате — перевода нет
    Ф["код"]["оплата с рп"], Ф["оплата с рп"] = await зови(fr.handle_pay_b, "POST", {"day": ВЧЕРА, "pay": 49139, "src": "rp", "as": "Т"})
    await зови(fr.handle_pay_b, "POST", {"day": ВЧЕРА, "pay": None, "src": "", "as": "Т"})
    # докинули переводом — оплата целиком с Барракуды, хотя «откуда недостающее» названо
    await перевод("снова рп", 4139, "rp", "b")
    уведомления.clear()
    Ф["код"]["оплата"], Ф["оплата"] = await зови(fr.handle_pay_b, "POST", {"day": ВЧЕРА, "pay": 49139, "src": "np", "as": "Т"})
    Ф["уведомления"] = [list(x) for x in уведомления]
    Ф["прошлый"] = await fr.build(ПРОШЛЫЙ)
    return Ф


def сверка_сервера(Ф):
    раздел("── А. Сервер ──────────────────────────────────────────────────────────────")
    eq("переводы за вчера приняты", [Ф["код"][k] for k in ("рп", "рп+рп", "рп+рп+чп", "из барракуды", "мимо", "снова рп")], [200] * 6)
    eq("до перевода: на Барракуду 45 000, в РП 21 300, в ЧП 8 450", _стопки(Ф["b0"]), [45000, 21300, 8450])
    д = _день(Ф["res"]["рп"]["book"])
    eq("перевод лёг во вчерашний день: +4 139 на Барракуду, из РП ушло столько же",
       (д.get("mv_b_in"), [(m["from"], m["to"], m["amount"]) for m in д.get("moves") or []], _стопки(Ф["res"]["рп"]["book"])),
       (4139, [("rp", "b", 4139)], [49139, 17161, 8450]))
    eq("в сегодняшнем дне перевода нет", (_день(Ф["res"]["рп"]["book"], СЕГ).get("mv_b_in"), _день(Ф["res"]["рп"]["book"], СЕГ).get("moves")), (0, []))
    eq("два из РП и один из ЧП — общая сумма дня 5 300", _день(Ф["res"]["рп+рп+чп"]["book"]).get("mv_b_in"), 5300)
    eq("больше, чем в РП, — 409 с остатком", (Ф["код"]["много"], Ф["много"].get("error"), Ф["много"].get("have")), (409, "not_enough", 21300))
    eq("недостающее при оплате — из РП 4 139", (Ф["код"]["оплата с рп"], [Ф["оплата с рп"].get(k) for k in ("from_b", "from_rp", "from_np")]), (200, [45000, 4139, 0]))
    о = Ф["оплата"]
    eq("докинули переводом — оплата 49 139 целиком с Барракуды, из ЧП ничего", (Ф["код"]["оплата"], [о.get(k) for k in ("from_b", "from_rp", "from_np")]), (200, [49139, 0, 0]))
    eq("после оплаты — как на снимке: на Барракуде 0, долг 74 034", (_стопки(о.get("book"))[0], _день(о.get("book")).get("debt_b")), (0, 74034))
    eq("в уведомлении — «из Барракуды», без «стопки»", [x[2:] for x in Ф["уведомления"]], [["финансы: оплата Барракуде", "49139 AED · из Барракуды 49139"]])


# ── Страница ────────────────────────────────────────────────────────────────
ПРЕЖДЕ = DF.УЗЕЛ.split("/*КУСКИ*/")[0]
for _было, _стало in (
    # вопрос про прошедший день — с ответом; учётный день — от полосы дня, как на странице
    ("fbAskDay = async () => true", "fbAskDay = async (d, t) => { if(d >= F.today) return true; ASKD.push([d, t]); return ASKDAY; }"),
    ("const accDay = () => F.today, ", "const accDay = () => _dayIsoFor(DAY_OFFSET), "),
    # книга в памяти: как fbApply — месяцы позже пришедшего выбрасываются
    ("const fbApply = book => { FB.months[book.month] = book; }, fbPaint = () => { PAINT++; }, fbLoad = async () => { LOADS++; };",
     "const fbApply = book => { FB.months[book.month] = book; Object.keys(FB.months).forEach(m => { if(m > book.month) delete FB.months[m]; }); },\n"
     "      fbPaint = () => { PAINT++; if(FB.movePage || FB.mvHist) fbPagePaint(); },\n"
     "      fbLoad = async m => { LOADS++; await tick(); if(NOLOAD) throw new Error('нет сети'); fbApply(F.books[m]); return F.books[m]; };"),
    # узлы страницы «Барракуда»: лента, тело дня, сумма в строке
    ("querySelector: sel => { const m = ", "querySelector: sel => { if(sel === '#fbBMvRow .ap-value') return /id=\"fbBMvRow\"/.test(BODY()) ? {classList: {add: c => { BUMP.push(c); }}} : null;\n    const m = "),
    ("const apMount = (html, foot) => {", "const apMount = (html, foot) => { EL.apScroll = mk('div', {id: 'apScroll'}, '', 'root'); EL.apScroll.scrollTop = 0;"),
):
    assert ПРЕЖДЕ.count(_было) == 1, (ПРЕЖДЕ.count(_было), _было[:70])
    ПРЕЖДЕ = ПРЕЖДЕ.replace(_было, _стало)

УЗЕЛ = "const ASKD = [], BUMP = [], OPENS = []; let ASKDAY = true, NOLOAD = false, DAY_OFFSET = 1;\nconst BODY = () => (EL.finDayBody && EL.finDayBody.innerHTML) || '';\n" + ПРЕЖДЕ + r"""
const requestAnimationFrame = () => 0, bindDayBars = () => {}, dayBarPaint = () => {}, fbFillFocus = () => {}, cdyDatePaint = () => {}, loadFail = t => '<i>' + t + '</i>';
const _dayNav = () => '<i>полоса дня</i>', fbStale = m => !FB.months[m], apMonth = m => '<i>' + m + '</i>', fbBDebtHtml = () => '<i>долг</i>', fbBRepHtml = () => '<i>отчёт</i>';
// вход в раздел: своя страница (own) или корень; что было с откликом и стрелкой в эту минуту
function accOpen(id, own){ OPENS.push({id, own: !!own, plain: !!NAV.plain, back: ACC_BACK === null}); ACC_VIEW = id; if(id === 'finb'){ own ? own() : accFinB(); } }
/*КУСКИ*/
const N = s => String(s == null ? '' : s).replace(/[  ]/g, ' ');
const out = {};
(async () => {
  const back = () => { const f = ACC_BACK; ACC_BACK = null; return f && f(); };       // стрелка в шапке — как accBack
  // строка переводов и всё вокруг — как их видит человек
  const rowOf = html => { const i = html.indexOf('id="fbBMvRow"'); if(i < 0) return null;
    const h = html.slice(html.lastIndexOf('<div', i)), end = h.indexOf('</button>'), r = h.slice(0, end), b = tags(h).find(t => t.tag === 'button');
    return {name: N(strip((r.match(/<p class="ap-name">(.*?)<\/p>/) || [])[1] || '')), val: N(strip((r.match(/<span class="ap-value[^"]*">(.*?)<\/small><\/span>/) || [])[1] || '')),
            cls: ((r.match(/class="(ap-value[^"]*)"/) || [])[1] || ''), go: b && b.attrs.onclick, aria: b && b.attrs['aria-label'], btn: b && b.attrs.class, svg: /<svg data-i="plus">/.test(r)}; };
  const row = () => { const r = rowOf(BODY()); return r && [r.name, r.val]; };
  const all = () => N(strip(BODY()));
  const head = () => [TEXT.accTitle, TEXT.accSub];
  // чего на экране нет, читается как null — порчу должен поймать пункт, а не обрыв сценария
  const pair = () => FB.mv ? [FB.mv.from, FB.mv.to] : null;
  const val = id => EL[id] ? EL[id].value : null, put = (id, v) => { if(EL[id]) type(id, v); };
  const pick = (side, k) => { if(FB.mv) fbMovePick(side, k); }, swap = () => { if(FB.mv) fbMoveSwap(); };
  const sentPair = () => SENT[0] ? [SENT[0][2].from, SENT[0][2].to] : null;
  const go = () => click('fbMvGo');
  const plus = () => { const r = rowOf(BODY()); return r && r.go ? run({}, r.go) : null; };
  const fresh = async (book, off) => { FB.months = {[F.month]: book || F.books.b0}; FB.month = F.month; FB.mv = null; FB.mvBack = null; FB.movePage = false; FB.mvHist = false; FB.mvBusy = false; FD.x = null; FB.stackFrom = 'finsafe';
    DAY_OFFSET = off === undefined ? 1 : off; ACTIVE = null; ASK = true; ASKDAY = true; NOLOAD = false; ACC_BACK = null;
    accOpen('finb'); await tick(); [SENT, TOAST, ASKED, ASKD, BUMP, OPENS, ANSWERS].forEach(a => { a.length = 0; }); PAINTS.length = 0; LOADS = 0; BLURS = 0; };
  // ═══ Б. строка ═══
  const see = async (name, book, off) => { await fresh(book, off); out['row ' + name] = {row: rowOf(BODY()), all: all(), n: (all().match(/Переведено/g) || []).length}; };
  await see('нет', F.books.b0); await see('рп', F.books.rp); await see('чп', F.books.np); await see('оба', F.books.both); await see('ушло', F.books.out);
  await see('оплата с рп', F.books.payrp); await see('оплачено', F.books.paid); await see('сегодня', F.books.rp, 0); await see('до учёта', F.books.b0, 5);
  // ═══ В. плюс и стрелка ═══
  await fresh(); EL.apScroll.scrollTop = 120; FB.month = F.prev;                         // «Финансы» стояли на прошлом месяце
  await plus();
  out.form = {head: head(), pair: pair(), day: N(strip((SCROLLHTML.match(/<div class="rp-month rp-mv-day">(.*?)<\/div>/) || [])[1] || '')), crypto: /Криптой/.test(SCROLLHTML), month: /месяц /.test(SCROLLHTML), amt: val('fbAmt-mv'),
              shell: MOUNTS.slice(-1)[0].page, sent: SENT.length, fbMonth: FB.month, view: ACC_VIEW};
  await back(); await tick();
  out.arrow = {head: head(), row: row(), top: EL.apScroll.scrollTop, open: OPENS.slice(-1)[0], month: FB.month, off: DAY_OFFSET, form: FB.movePage, mvBack: FB.mvBack, bump: BUMP.slice(), plainAfter: !!NAV.plain};
  OPENS.length = 0; await back(); out.arrow2 = OPENS.map(o => o.id);
  // набрали и ушли — следующий плюс с начала
  await fresh(); await plus(); put('fbAmt-mv', '77'); pick('from', 'np'); await back(); await tick(); await plus();
  out.again = {amt: val('fbAmt-mv'), pair: pair()};
  // учётные сутки сменились, пока форма стояла открытой: возвращаемся на тот же день
  await fresh(); await plus(); NOW += 24 * 3600e3; await back(); await tick(); out.roll = {off: DAY_OFFSET, day: accDay(), row: row()}; NOW -= 24 * 3600e3;
  // ═══ Г. перевод ═══
  let release, p1, p2;
  await fresh(); EL.apScroll.scrollTop = 90; await plus(); put('fbAmt-mv', '4139'); const b1 = B('fbMvGo'); await go(); out.next = {focus: ACTIVE && ACTIVE.id, sent: SENT.length, btn: [b1, B('fbMvGo')]};
  ANSWERS.push({wait: new Promise(r => { release = r; }), res: F.res.rp}); BLURS = 0; p1 = go(); p2 = go(); await tick(); await tick();
  out.busy = {btn: B('fbMvGo'), sent: SENT.length, second: await p2}; release(); await p1; await tick();
  out.done = {sent: SENT.slice(), asked: ASKD.slice(), head: head(), row: rowOf(BODY()), n: (all().match(/Переведено/g) || []).length, toast: TOAST.slice(), card: !!FD.x, open: OPENS.slice(-1)[0], top: EL.apScroll.scrollTop, bump: BUMP.slice(),
              blurred: BLURS > 0, plainAfter: !!NAV.plain, busy: !!FB.mvBusy, form: FB.movePage, mvBack: FB.mvBack, left: FB.mv && [FB.mv.amt, FB.mv.cmt]};
  // второй — из ЧП: та же строка, общая сумма
  TOAST.length = 0; SENT.length = 0; await plus(); pick('from', 'np'); out.np = {pair: pair(), btn: null}; put('fbAmt-mv', '861'); await go(); out.np.btn = B('fbMvGo');
  ANSWERS.push({res: F.res.both}); await go(); await tick(); out.np2 = {sent: SENT.map(s => [s[2].day, s[2].amount, s[2].from, s[2].to]), row: row(), n: (all().match(/Переведено/g) || []).length, toast: TOAST.slice()};
  // на вопрос про прошедший день — «нет»
  await fresh(); await plus(); put('fbAmt-mv', '5'); put('fbCmt-mv', 'проба'); ASKDAY = false; await go(); await tick();
  out.dayNo = {asked: ASKD.length, sent: SENT.length, head: head(), vals: [val('fbAmt-mv'), val('fbCmt-mv')], btn: B('fbMvGo')};
  // сегодня — без вопроса, запись сегодняшним днём
  await fresh(F.books.b0, 0); await plus(); put('fbAmt-mv', '5'); put('fbCmt-mv', 'проба'); ANSWERS.push({res: F.res.rp}); await go(); await tick();
  out.today = {asked: ASKD.length, day: SENT[0] && SENT[0][2].day, head: head()};
  // в РП столько нет: подпись суммы — отказ, кнопка заперта, ничего не ушло; весь остаток — можно (27 дек 2026)
  const cap = () => { const c = document.querySelector('#fbPayBody .rp-transfer-amount > span'); return c && [c.textContent, c.classList.contains('fb-lack')]; };
  await fresh(); await plus(); put('fbCmt-mv', 'много'); put('fbAmt-mv', '21301'); const shut = await go(); await tick();
  out.much = {cap: cap(), btn: B('fbMvGo'), go: shut, sent: SENT.length, asked: [ASKED.length, ASKD.length], head: head()};
  put('fbAmt-mv', '21300'); out.muchFit = [cap(), B('fbMvGo')];
  // у сервера денег уже меньше, чем в книге на экране: отказ словами, форма цела, книга перечитана
  ANSWERS.push({fail: {...F.much, have: 1200}}); await go(); await tick(); await tick();
  out.muchSrv = {toast: TOAST.slice(), asked: ASKED.length, force: SENT.map(s => 'force' in s[2]), head: head(), vals: [val('fbAmt-mv'), val('fbCmt-mv')], btn: B('fbMvGo'), loads: LOADS};
  // отказ сервера
  await fresh(); await plus(); put('fbAmt-mv', '5'); put('fbCmt-mv', 'проба'); ANSWERS.push({fail: {error: 'boom'}}); await go(); await tick();
  out.fail = {toast: TOAST.slice(), head: head(), vals: [val('fbAmt-mv'), val('fbCmt-mv')], btn: B('fbMvGo'), busy: !!FB.mvBusy};
  // ушли стрелкой раньше ответа
  await fresh(); await plus(); put('fbAmt-mv', '4139'); put('fbCmt-mv', ' '); if(FB.mv) FB.mv.seen = true; ANSWERS.push({wait: new Promise(r => { release = r; }), res: F.res.rp}); p1 = go(); await tick(); await tick(); await back(); await tick();
  const early = row(), opens = OPENS.length; release(); await p1; await tick(); out.early = {before: early, after: row(), head: head(), toast: TOAST.slice(), again: OPENS.length - opens};
  // ушли раньше ответа и открыли форму снова: ответ её не трогает
  await fresh(); await plus(); put('fbAmt-mv', '4139'); put('fbCmt-mv', ' '); if(FB.mv) FB.mv.seen = true; ANSWERS.push({wait: new Promise(r => { release = r; }), res: F.res.rp}); p1 = go(); await tick(); await tick(); await back(); await tick();
  await plus(); put('fbAmt-mv', '55'); ACTIVE = null; release(); await p1; await tick(); out.reopened = {head: head(), amt: val('fbAmt-mv'), form: FB.movePage}; await back(); await tick(); out.reopened.row = row();
  // поменяли счета местами; пара без Барракуды
  await fresh(); await plus(); put('fbAmt-mv', '700'); put('fbCmt-mv', 'назад'); swap(); ANSWERS.push({res: F.res.out}); await go(); await tick();
  out.swap = {sent: sentPair(), toast: TOAST.slice(), head: head(), row: row(), all: all()};
  await fresh(); await plus(); put('fbAmt-mv', '500'); put('fbCmt-mv', 'мимо'); pick('to', 'np'); ANSWERS.push({res: F.res.past}); await go(); await tick();
  out.past = {sent: sentPair(), toast: TOAST.slice(), head: head(), row: row()};
  // ═══ Д. «Последние переводы» и обратно ═══
  await fresh(F.books.rp); await plus(); put('fbAmt-mv', '123'); ACTIVE = null; fbMvHistPage(); out.hist = {head: head(), rows: SCROLLHTML.split('<div class="rp-history-row">').length - 1};
  await back(); await tick(); out.histBack = {head: head(), amt: val('fbAmt-mv'), pair: pair(), loads: LOADS, day: /rp-mv-day/.test(SCROLLHTML)};
  fbMvHistPage(); FB.month = F.prev; fbApply(F.books[F.prev]); fbPagePaint(); out.histPrev = {head: head(), dropped: !FB.months[F.month]};
  NOLOAD = true; await back(); await tick(); await tick(); out.histNoNet = {toast: TOAST.slice(), head: head(), arrow: typeof ACC_BACK}; TOAST.length = 0; NOLOAD = false;
  await back(); await tick(); await tick(); out.histLoad = {head: head(), amt: val('fbAmt-mv'), pair: pair(), loads: LOADS, month: FB.month};
  fbPagePaint(); out.bg = {sub: TEXT.accSub, amt: val('fbAmt-mv')};
  // ═══ Е. общая форма — прежняя ═══
  put('fbAmt-mv', '999'); ACTIVE = null; ACC_VIEW = 'finrp'; NAV.length = 0; fbMovePage(accFinRP);
  out.common = {head: head(), pair: pair(), amt: val('fbAmt-mv'), crypto: /Криптой/.test(SCROLLHTML), month: /месяц /.test(SCROLLHTML), day: /rp-mv-day/.test(SCROLLHTML)};
  SENT.length = 0; ASKD.length = 0; put('fbAmt-mv', '500'); put('fbCmt-mv', 'обычный'); ANSWERS.push({res: F.res.past}); await go(); await tick();
  out.commonDone = {card: !!FD.x && FD.x.title, day: SENT[0] && SENT[0][2].day, nav: NAV.slice(), dock: dock()};
  // счета и набранное общей формы — как раньше: через «Последние переводы» и новый вход; плюс их себе не берёт
  fdLeave(); fbMovePage(accFinRP); pick('from', 'np'); put('fbAmt-mv', '41'); ACTIVE = null; fbMvHistPage(); await back(); const kept = [val('fbAmt-mv'), pair(), TEXT.accSub];
  await back(); fbMovePage(accFinRP); out.commonKeep = [kept, [val('fbAmt-mv'), pair(), TEXT.accSub]];
  await back(); FB.movePage = false; accOpen('finb'); await tick(); await plus(); out.fromCommon = [val('fbAmt-mv'), pair(), TEXT.accSub];
  // ═══ Ж. «Не хватает в Барракуде» ═══
  const short = (book, sum) => { FB.months = {[F.month]: book}; const s = fbBShort(F.day, sum); return [s.bHave, s.short]; };
  out.short = {before: short(F.books.b0, 49139), after: short(F.books.rp, 49139), part: short(F.books.rp, 50000), out: short(F.books.out, 45000), paid: short(F.books.paid, 49139)};
  return out;
})().then(r => console.log(JSON.stringify(r, (k, v) => v === undefined ? null : typeof v === 'function' ? 'функция' : v)), e => console.log(JSON.stringify({...out, error: String(e && e.stack || e).slice(0, 900)})));
"""


def части(src):
    f, l = DF._fn, DF._line
    ч = {
        "escS": l(src, "function escS(s){"),
        "MONTHS_GEN": (re.search(r"^const MONTHS_GEN = \[.*?\];\n", src, re.S | re.M) or [None])[0],
        "ACC_WDF": (re.search(r"^const ACC_WDF = \[.*?\];\n", src, re.S | re.M) or [None])[0],
        "SHIFT_START_HOUR": l(src, "const SHIFT_START_HOUR = "),
        "_bizToday": f(src, "function _bizToday(){"),
        "_dayIsoFor": f(src, "function _dayIsoFor(off){"),
        "accDayWord": f(src, "function accDayWord(){"),
        "fbFmt": f(src, "function fbFmt(n){"),
        "fbFmtN": l(src, "function fbFmtN(v, dec){"),
        "fbDayT": f(src, "function fbDayT(day){"),
        "fbDayOf": l(src, "function fbDayOf(book, day){"),
        "fbCrErr": f(src, "function fbCrErr(e){"),
        "fbLow": f(src, "function fbLow(b, k, day){"),
        "fbNoCash": f(src, "function fbNoCash(p){"),
        "fbCrHave": f(src, "function fbCrHave(c, day, pocket){"),
        "fbMoveLack": f(src, "function fbMoveLack(){"),
        "fbLackPaint": f(src, "function fbLackPaint(cap, inp, lack, name){"),
        "fbAmt / fbTxt": (l(src, "function fbAmt(id){") or "") + (l(src, "function fbTxt(id){") or "") or None,
        "fbLineDay": l(src, "function fbLineDay(b){"),
        "FD": l(src, "const FD = {x: null};"),
        "fdOn": l(src, "function fdOn(page){"),
        "fdKeep": f(src, "function fdKeep(page){"),
        "fdOpen": f(src, "function fdOpen(x){"),
        "fdAed": l(src, "function fdAed(v, key){"),
        "fdHtml": f(src, "function fdHtml(x, b){"),
        "fdFoot": f(src, "function fdFoot(x){"),
        "fdPaint": f(src, "function fdPaint(){"),
        "fdBusy": f(src, "function fdBusy(on){"),
        "fdLeave": f(src, "function fdLeave(){"),
        "apAmt": f(src, "function apAmt(v, o){"),
        "apEmpty": l(src, "function apEmpty(icon, text, card){"),
        "apRow": f(src, "function apRow(name, v, o){"),
        "accFinB": f(src, "async function accFinB(){"),
        "fbBCardInner": f(src, "function fbBCardInner(d){"),
        "fbDayReload": f(src, "async function fbDayReload(){"),
        "fbBParts": f(src, "function fbBParts(d, b){"),
        "fbBBodyHtml": f(src, "function fbBBodyHtml(d){"),
        "fbBShort": f(src, "function fbBShort(day, amount){"),
        "FB_MV_T / FB_MV_I": (l(src, "const FB_MV_T = {") or "") + (l(src, "const FB_MV_I = {") or "") or None,
        "fbMovePage": f(src, "function fbMovePage(back){"),
        "fbMovePaint": f(src, "function fbMovePaint(force){"),
        "fbMoveKeep": f(src, "function fbMoveKeep(){"),
        "fbMovePick": f(src, "function fbMovePick(side, k){"),
        "fbMoveSwap": f(src, "function fbMoveSwap(){"),
        "fbMoveRows": f(src, "function fbMoveRows(b){"),
        "fbMoveHtml": f(src, "function fbMoveHtml(b){"),
        "fbMoveDock": f(src, "function fbMoveDock(b){"),
        "fbMoveStepOf": f(src, "function fbMoveStepOf(){"),
        "fbMoveStep": f(src, "function fbMoveStep(){"),
        "fbMoveNext": f(src, "function fbMoveNext(){"),
        "fbMoveGo": f(src, "async function fbMoveGo(){"),
        "fbMoveDoneRows": f(src, "function fbMoveDoneRows(b, x){"),
        "fbMvHistPage": f(src, "function fbMvHistPage(){"),
        "fbMvHistPaint": l(src, "function fbMvHistPaint(){"),
        "fbMvHistHtml": f(src, "function fbMvHistHtml(b){"),
        "fbMoveAdd": f(src, "async function fbMoveAdd(day){"),
        "fbPagePaint": f(src, "function fbPagePaint(){"),
        # строка и плюс (27 дек 2026)
        "fbBMvOf": f(src, "function fbBMvOf(d, side){"),
        "fbBMove": f(src, "function fbBMove(day){"),
        "fbBMoveForm": f(src, "async function fbBMoveForm(back){"),
        "fbBMoveBack": f(src, "function fbBMoveBack(day, month, top, made){"),
    }
    return ч


ДЕНЬ_Т = "23 сентября, среда"
ФОРМА, ТУТ = ["Перевод", "вчера"], ["Барракуда", "вчера"]


def сверка(o):
    раздел("── Б. Строка «Переведено из …» ─────────────────────────────────────────────")
    р = lambda имя: o["row " + имя]
    ряд = lambda имя: р(имя)["row"] or {}                          # строки на экране нет — пусто, а не обрыв
    стр = lambda имя: tuple(ряд(имя).get(k) for k in ("name", "val", "cls"))
    eq("не переводили — «Переведено из РП», приглушённый ноль", стр("нет"), ("Переведено из РП", "0 AED", "ap-value ap-muted"))
    eq("взяли из РП", стр("рп"), ("Переведено из РП", "+4 139 AED", "ap-value ap-good"))
    eq("взяли из ЧП", стр("чп"), ("Переведено из ЧП", "+861 AED", "ap-value ap-good"))
    eq("из обоих, три перевода — одна строка, одна общая сумма", (стр("оба"), р("оба")["n"]), (("Переведено из РП и ЧП", "+5 300 AED", "ap-value ap-good"), 1))
    eq("ушло из Барракуды — своей строкой", (стр("ушло")[:2], "Переведено в РП −700 AED" in р("ушло")["all"], р("ушло")["n"]), (("Переведено из РП", "0 AED"), True, 2))
    eq("недостающее взяли при оплате: счёта у строки нет, под оплатой — «Из Барракуды» и «Из РП»",
       (стр("оплата с рп")[:2], "Из Барракуды −45 000 AED Из РП −4 139 AED" in р("оплата с рп")["all"]), (("Переведено", "0 AED"), True))
    eq("докинули и оплатили — как на снимке владельца", [x in р("оплачено")["all"] for x in
       ("Переведено из РП +4 139 AED", "Заплатили Барракуде −49 139 AED Исправить", "Остаётся в сейфе на Барракуду 0 AED", "долг уменьшился на 23 226 74 034 AED")], [True] * 4)
    eq("оплата целиком с Барракуды — раскладки под ней нет", "Из Барракуды" in р("оплачено")["all"], False)
    eq("сегодня — свой день: вчерашний перевод в него не попал", стр("сегодня")[:2], ("Переведено из РП", "0 AED"))
    eq("день до учёта — таблицы нет, плюса тоже", (р("до учёта")["row"], р("до учёта")["all"]), (None, "До учёта"))
    eq("плюс: зовёт перевод за день страницы, назван, той же кнопкой, что «Исправить»",
       [ряд("нет").get(k) for k in ("go", "aria", "btn", "svg")], [f"fbBMove('{ВЧЕРА}')", "Перевести Барракуде", "ap-button ap-b-add", True])
    eq("плюс стоит и когда уже переводили, и сегодня", [ряд(и).get("go") for и in ("рп", "оба", "оплачено", "сегодня")], [f"fbBMove('{ВЧЕРА}')"] * 3 + [f"fbBMove('{СЕГ}')"])

    раздел("── В. Плюс и стрелка ───────────────────────────────────────────────────────")
    ф = o["form"]
    eq("форма перевода за этот день: РП → Барракуда, пусто", (ф["head"], ф["pair"], ф["amt"], ф["shell"], ф["sent"]), (ФОРМА, ["rp", "b"], "", "transfer", 0))
    eq("вместо месяца — день; «Криптой» нет", (ф["day"], ф["month"], ф["crypto"]), (ДЕНЬ_Т, False, False))
    eq("форма стоит на книге месяца этого дня", ф["fbMonth"], МЕС)
    а = o["arrow"]
    eq("стрелка — на ту же страницу, день и прокрутку", (а["head"], а["row"], а["top"], а["off"]), (ТУТ, ["Переведено из РП", "0 AED"], 120, 1))
    eq("месяц «Финансов» — какой был; форма забыта; число не подпрыгивает", (а["month"], а["form"], а["mvBack"], а["bump"]), (ПРОШЛЫЙ, False, None, []))
    eq("вход своей страницей, отклик обычный", (а["open"], а["plainAfter"]), ({"id": "finb", "own": True, "plain": False, "back": True}, False))
    eq("ещё раз стрелка — в «Сейф»", o["arrow2"], ["finsafe"])
    eq("следующий плюс — с начала: из РП, суммы нет", o["again"], {"amt": "", "pair": ["rp", "b"]})
    eq("сутки сменились, пока форма стояла, — всё равно тот же день", o["roll"], {"off": 2, "day": ВЧЕРА, "row": ["Переведено из РП", "0 AED"]})

    раздел("── Г. Перевод и возврат ────────────────────────────────────────────────────")
    eq("«Далее» ведёт к комментарию, потом кнопка называет перевод", (o["next"]["focus"], o["next"]["sent"], o["next"]["btn"]),
       ("fbCmt-mv", 0, [["Далее", False], ["Перевести РП → Барракуда", False]]))
    eq("«Перевожу…», второе нажатие второй перевод не делает", (o["busy"]["btn"], o["busy"]["sent"]), (["Перевожу…", True], 1))
    д = o["done"]
    eq("запись — за день страницы, РП → Барракуда", [(s[0], s[1], s[2]["day"], s[2]["book"], s[2]["amount"], s[2]["from"], s[2]["to"], s[2].get("pay")) for s in д["sent"]],
       [("POST", "book/entry", ВЧЕРА, "mv", 4139, "rp", "b", None)])
    eq("про прошедший день спросили один раз", д["asked"], [[ВЧЕРА, "Перевод между счетами"]])
    eq("сразу назад: та же страница и прокрутка, в строке — сумма", (д["head"], [(д["row"] or {}).get(k) for k in ("name", "val")], д["n"], д["top"]), (ТУТ, ["Переведено из РП", "+4 139 AED"], 1, 90))
    eq("снизу — что сделано, без ещё одного числа; карточки итога нет", (д["toast"], д["card"]), (["Переведено из РП"], False))
    eq("число приподнялось; второго отклика нет", (д["bump"], (д["open"] or {}).get("plain"), д["plainAfter"]), (["ap-bump"], True, False))
    eq("фокус с поля снят — таббар вернётся", д["blurred"], True)
    eq("форма забыта целиком", (д["busy"], д["form"], д["mvBack"], д["left"]), (False, False, None, ["", ""]))
    eq("«Откуда» можно сменить на ЧП", (o["np"]["pair"], o["np"]["btn"]), (["np", "b"], ["Перевести ЧП → Барракуда", False]))
    eq("второй перевод, из ЧП: та же строка, общая сумма", o["np2"],
       {"sent": [[ВЧЕРА, 861, "np", "b"]], "row": ["Переведено из РП и ЧП", "+5 300 AED"], "n": 1, "toast": ["Переведено из ЧП"]})
    eq("«нет» на вопрос про прошедший день: ничего не записано, форма цела", o["dayNo"],
       {"asked": 1, "sent": 0, "head": ФОРМА, "vals": ["5", "проба"], "btn": ["Перевести РП → Барракуда", False]})
    eq("сегодняшний день — без вопроса, запись сегодняшним, назад на сегодня", o["today"], {"asked": 0, "day": СЕГ, "head": ["Барракуда", "сегодня"]})
    eq("в РП 21 300, набрали 21 301: «На счёте не хватает средств», кнопка заперта, ни вопроса, ни запроса", o["much"],
       {"cap": ["На счёте не хватает средств", True], "btn": ["Перевести РП → Барракуда", True], "go": "заперта", "sent": 0, "asked": [0, 0], "head": ФОРМА})
    eq("ровно 21 300 — можно", o["muchFit"], [["Сумма перевода", False], ["Перевести РП → Барракуда", False]])
    eq("у сервера денег уже меньше: сказано, где и сколько есть, форма цела, книга перечитана", o["muchSrv"],
       {"toast": ["На счёте РП не хватает средств: есть 1 200 AED"], "asked": 0, "force": [False], "head": ФОРМА, "vals": ["21300", "много"],
        "btn": ["Перевести РП → Барракуда", False], "loads": 1})
    eq("сервер отказал: сказано, форма цела", o["fail"], {"toast": ["Не удалось перевести"], "head": ФОРМА, "vals": ["5", "проба"], "btn": ["Перевести РП → Барракуда", False], "busy": False})
    eq("ушли раньше ответа: сумма встала на место сама, без нового входа", o["early"],
       {"before": ["Переведено из РП", "0 AED"], "after": ["Переведено из РП", "+4 139 AED"], "head": ТУТ, "toast": ["Переведено из РП"], "again": 0})
    eq("ушли раньше ответа и открыли форму снова: набранное цело, из формы не выкинуло", o["reopened"],
       {"head": ФОРМА, "amt": "55", "form": True, "row": ["Переведено из РП", "+4 139 AED"]})
    eq("поменяли счета местами: ушло в РП", (o["swap"]["sent"], o["swap"]["toast"], o["swap"]["head"], "Переведено в РП −700 AED" in o["swap"]["all"]), (["b", "rp"], ["Переведено в РП"], ТУТ, True))
    eq("пара без Барракуды: назад, строка не тронута, снизу — направление и сумма", o["past"],
       {"sent": ["rp", "np"], "toast": ["РП → ЧП · 500 AED"], "head": ТУТ, "row": ["Переведено из РП", "0 AED"]})

    раздел("── Д. «Последние переводы» и обратно к форме ───────────────────────────────")
    eq("история месяца открыта", (o["hist"]["head"][0], o["hist"]["rows"]), ("История переводов", 1))
    eq("назад — форма того же дня с набранным, без загрузки", o["histBack"], {"head": ФОРМА, "amt": "123", "pair": ["rp", "b"], "loads": 0, "day": True})
    eq("ушли в прошлый месяц — книга этого из памяти выброшена", (o["histPrev"]["head"][0], o["histPrev"]["dropped"]), ("История переводов", True))
    eq("книга не пришла: сказано, остались в истории, стрелка живая", (o["histNoNet"]["toast"], o["histNoNet"]["head"][0], o["histNoNet"]["arrow"]), (["Не удалось загрузить"], "История переводов", "function"))
    eq("пришла — форма того же дня с набранным", o["histLoad"], {"head": ФОРМА, "amt": "123", "pair": ["rp", "b"], "loads": 2, "month": МЕС})
    eq("книга дочиталась фоном: под заголовком день, а не месяц", o["bg"], {"sub": "вчера", "amt": "123"})

    раздел("── Е. Общая форма «Перевода» ────────────────────────────────────────────────")
    eq("РП → ЧП, пусто, месяц и «Криптой» на месте", o["common"], {"head": ["Перевод", "Месяц " + МЕС], "pair": ["rp", "np"], "amt": "", "crypto": True, "month": True, "day": False})
    eq("после перевода — прежняя карточка итога, запись сегодняшним днём", o["commonDone"],
       {"card": "Переведено", "day": СЕГ, "nav": [], "dock": ["Отменить перевод", "Готово"]})
    eq("через «Последние переводы» и новый вход счета и набранное на месте, как и было", o["commonKeep"], [["41", ["np", "rp"], "Месяц " + МЕС]] * 2)
    eq("плюс после неё — с начала: РП → Барракуда, пусто", o["fromCommon"], ["", ["rp", "b"], "вчера"])

    раздел("── Ж. «Не хватает в Барракуде» при оплате ──────────────────────────────────")
    eq("до перевода на 49 139 не хватает 4 139", o["short"]["before"], [45000, 4139])
    eq("докинули 4 139 — хватает, вопроса не будет", o["short"]["after"], [49139, 0])
    eq("докинули меньше, чем надо, — не хватает только разницы", o["short"]["part"], [49139, 861])
    eq("ушло из Барракуды — считается и это", o["short"]["out"], [44300, 700])
    eq("оплаченный день пересчитывают без его же оплаты", o["short"]["paid"], [49139, 0])


def без_пояснений(src):
    """Строки страницы, где слово стоит не в пояснении (// …, /* … */, <!-- … -->)."""
    out, блок = [], ""
    for i, line in enumerate(src.split("\n"), 1):
        s, j, текст, q = line, 0, "", ""
        while j < len(s):
            if блок:
                k = s.find(блок, j)
                if k < 0: j = len(s)
                else: j, блок = k + len(блок), ""
                continue
            c = s[j]
            if q:
                текст += c
                if c == "\\": текст += s[j + 1:j + 2]; j += 2; continue
                if c == q: q = ""
                j += 1; continue
            if s.startswith("<!--", j): блок = "-->"; j += 4; continue
            if s.startswith("/*", j): блок = "*/"; j += 2; continue
            if s.startswith("//", j) and (j == 0 or s[j - 1] in " \t;,{}()[]"): break
            if c in "'\"`": q = c
            текст += c; j += 1
        if "стопк" in текст.lower(): out.append((i, line.strip()[:120]))
    return out


def слова():
    раздел("── З. Слова «стопка» человек не видит ───────────────────────────────────────")
    src = open(PAGE, encoding="utf-8").read()
    eq("в STAR — ни в одной строке, кроме пояснений к коду", без_пояснений(src), [])
    eq("проверка слов сама их видит", [bool(без_пояснений(x)) for x in ("a = 'Из стопки'; // пояснение", "// из стопки", "x(); // про стопку", "/* стопка\n стопка */ b()", "`В стопку ${v}`")],
       [True, False, False, False, True])
    py = open(os.path.join(ROOT, "finance_routes.py"), encoding="utf-8").read()
    дерево = ast.parse(py)
    пояснения = {id(n.body[0].value) for n in ast.walk(дерево) if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                 and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    eq("на сервере финансов — тоже", [n.lineno for n in ast.walk(дерево) if isinstance(n, ast.Constant) and isinstance(n.value, str)
                                     and "стопк" in n.value.lower() and id(n) not in пояснения], [])
    eq("функции плюса объявлены по одному разу", [len(re.findall(rf"^(?:async )?function {f}\(", src, re.M)) for f in ("fbBMvOf", "fbBMove", "fbBMoveForm", "fbBMoveBack")], [1] * 4)
    вид = re.findall(r"\.ap-b-add\{([^}]*)\}", src)
    eq("плюс — квадрат 48 с заливкой «Исправить» (своей заливки и прозрачности нет)", (вид, bool(re.search(r"\.ap-button\{[^}]*min-height:48px[^}]*background:var\(--ap-button\)", src))), (["width:48px;padding:0"], True))


# ── И. Порчи: каждое испорченное правило страницы пункты обязаны поймать ───────
ПОРЧИ = (
    ("счёт в названии всегда РП", "const mvSrc = mvIn ? fbBMvOf(d, 'from')", "const mvSrc = mvIn ? 'РП'"),
    ("из обоих — назван один", ".map(k => FB_MV_T[k]).join(' и ');", ".map(k => FB_MV_T[k])[0] || '';"),
    ("счёт взят не с той стороны", "const b = side === 'from' ? 'to' : 'from', ks", "const b = side === 'from' ? 'from' : 'to', ks"),
    ("без переводов счёт не назван", "payX || payR ? '' : FB_MV_T.rp;", "'';"),
    ("взяли при оплате — строка спорит с раскладкой", "payX || payR ? '' : FB_MV_T.rp;", "FB_MV_T.rp;"),
    ("строка — за вычетом ушедшего", "${apAmt(mvIn, mvIn ? {sign: '+', cls: 'ap-good'}", "${apAmt(mvIn - mvOut, mvIn ? {sign: '+', cls: 'ap-good'}"),
    ("ноль — зелёным", ": {cls: 'ap-muted'})}</div>\n        <button type=\"button\" class=\"ap-button ap-b-add\"", ": {cls: 'ap-good'})}</div>\n        <button type=\"button\" class=\"ap-button ap-b-add\""),
    ("плюса нет, пока не переводили", "<button type=\"button\" class=\"ap-button ap-b-add\" onclick=\"fbBMove('${day}')\"", "<button type=\"button\" class=\"ap-button ap-b-add\" onclick=\"${mvIn ? `fbBMove('${day}')` : ''}\""),
    ("ушедшее из Барракуды не показано", "${mvOut ? apRow('Переведено в ' + fbBMvOf(d, 'to'), mvOut, {sign: '−'}) : ''}`;", "`;"),
    ("под оплатой прежние слова", "src('Из Барракуды', payB)", "src('Из стопки Барракуды', payB)"),
    ("«Куда» — ЧП, как в общей форме", "to: day ? 'b' : 'np', amt: ''", "to: 'np', amt: ''"),
    ("«Откуда» — ЧП по умолчанию", "FB.mv = {from: 'rp', to: day ? 'b' : 'np'", "FB.mv = {from: day ? 'np' : 'rp', to: day ? 'b' : 'np'"),
    ("в форме дня остаётся листание месяца", "return (mv.day ? `<div class=\"rp-month rp-mv-day\">", "return (false ? `<div class=\"rp-month rp-mv-day\">"),
    ("под заголовком формы — месяц", "_setText('accSub', day ? accDayWord() : fbMonthT(b.month));", "_setText('accSub', fbMonthT(b.month));"),
    ("фоновое обновление возвращает под заголовок месяц", "if(FB.mv && FB.mv.day) _setText('accSub', accDayWord());", "if(false) _setText('accSub', accDayWord());"),
    ("перевод пишется сегодняшним днём", "await fbMoveAdd(FB.mv.day || fbLineDay(b));", "await fbMoveAdd(fbLineDay(b));"),
    ("после перевода остаётся карточка итога", "    if(mv.day){\n      if(FB.mv === mv", "    if(false){\n      if(FB.mv === mv"),
    ("после перевода остаёмся в форме", "querySelector('#fbPayBody .rp-transfer-form')) FB.mvBack(true);", "querySelector('#fbPayBody .rp-transfer-form')) {}"),
    ("ушли раньше ответа — сумма сама не встаёт", "else if(ACC_VIEW === 'finb' && document.getElementById('finDayBody')) fbDayReload();", "else if(false) fbDayReload();"),
    ("ответ старой формы выкидывает из новой", "if(FB.mv === mv && FB.movePage && document.querySelector('#fbPayBody .rp-transfer-form')) FB.mvBack(true);", "if(FB.movePage && document.querySelector('#fbPayBody .rp-transfer-form')) FB.mvBack(true);"),
    ("ответ старой формы стирает набранное в новой", "if(FB.mv === mv) ['fbAmt-mv', 'fbCmt-mv'].forEach(", "if(true) ['fbAmt-mv', 'fbCmt-mv'].forEach("),
    ("снизу — без счёта", "_toast(to === 'b' ? `Переведено из ${FB_MV_T[from]}`", "_toast(to === 'b' ? 'Переведено'"),
    ("«в РП» названо «из Барракуды»", "from === 'b' ? `Переведено в ${FB_MV_T[to]}`", "from === 'b' ? `Переведено из ${FB_MV_T[from]}`"),
    ("назад — без прокрутки", "const sc = document.getElementById('apScroll'); if(sc) sc.scrollTop = top;", "const sc = document.getElementById('apScroll'); if(sc) sc.scrollTop = 0;"),
    ("назад — на сегодня", "if(off >= 0) DAY_OFFSET = off;", "DAY_OFFSET = 0;"),
    ("сменились сутки — назад на соседний день", "if(off >= 0) DAY_OFFSET = off;", ""),
    ("месяц «Финансов» после формы сбит", "FB.mvBack = null; FB.month = month;\n  const off", "FB.mvBack = null;\n  const off"),
    ("форма не забыта — следующая перерисовка ляжет поверх", "FB.movePage = false; FB.mvHist = false; FB.mvBack = null; FB.month = month;", "FB.mvHist = false; FB.mvBack = null; FB.month = month;"),
    ("после возврата стрелка — снова в форму", "  ACC_BACK = null;\n  const plain = NAV.plain;", "  FB.stackFrom = ''; ACC_BACK = () => fbBMove(day);\n  const plain = NAV.plain;"),
    ("фокус с поля не снят", "const a = document.activeElement; if(a && a !== document.body && a.blur) try{ a.blur(); }catch(e){}\n  FB.movePage = false;", "FB.movePage = false;"),
    ("второй отклик после перевода", "if(made) NAV.plain = true;", ""),
    ("отклика нет и после обычной стрелки", "if(made) NAV.plain = true;", "NAV.plain = true;"),
    ("«без отклика» остаётся навсегда", "}finally{ NAV.plain = plain; }\n}\n", "}finally{ }\n}\n"),
    ("число подпрыгивает и без перевода", "const v = made && document.querySelector('#fbBMvRow .ap-value');", "const v = document.querySelector('#fbBMvRow .ap-value');"),
    ("число после перевода не приподнимается", "if(v) v.classList.add('ap-bump');\n    }));", "\n    }));"),
    ("общая форма каждый раз с начала", "if(!FB.mv || (FB.mv.day || '') !== day) FB.mv = {", "if(true) FB.mv = {"),
    ("плюс продолжает прошлую форму", "  FB.mv = null;                                     // каждый раз с начала", "                                     // каждый раз с начала"),
    ("форма — на книге месяца «Финансов», а не дня", "  FB.month = m;\n  fbMovePage(back);", "  fbMovePage(back);"),
    ("из истории — общая форма вместо формы дня", "ACC_BACK = () => FB.mvBack && FB.mvBack.day ? fbBMoveForm(FB.mvBack) : fbMovePage(FB.mvBack);", "ACC_BACK = () => fbMovePage(FB.mvBack);"),
    ("книга не пришла — молчим", "catch(e){ _toast('Не удалось загрузить'); return; }\n    if(ACC_VIEW !== 'finb'", "catch(e){ return; }\n    if(ACC_VIEW !== 'finb'"),
    ("книга не пришла — стрелка мертва", "    if(hist) ACC_BACK = () => fbBMoveForm(back);\n", ""),
    ("общая форма продолжает форму дня", "if(!FB.mv || (FB.mv.day || '') !== day) FB.mv = {", "if(!FB.mv) FB.mv = {"),
    ("«Не хватает» не видит перевода", "Math.max(0, P.from + P.aside + P.mvB)", "Math.max(0, P.from + P.aside)"),
    ("больше остатка переводить дают", "!(fbAmt('fbAmt-mv') > 0) || !!lack;", "!(fbAmt('fbAmt-mv') > 0);"),
    ("отказа над суммой нет", "cap.textContent = lack || name;", "cap.textContent = name;"),
)


def порчи(Ф):
    раздел("── И. Испорченное правило страницы пункты ловят ─────────────────────────────")
    чистая = open(PAGE, encoding="utf-8").read()
    пары = []
    for имя, a, b in ПОРЧИ:
        n = чистая.count(a)
        if n != 1: eq(f"образец порчи встречается на странице один раз: {имя}", n, 1)
        else: пары.append((имя, чистая.replace(a, b)))

    def _исполнить(x):                                             # node — отдельный процесс: порчи идут разом
        try: return x[0], _тихо_страница(Ф, x[1])
        except Exception as e: return x[0], f"не исполнилась: {e!r}"[:200]      # noqa: BLE001
    with ThreadPoolExecutor(6) as ex:
        ответы = list(ex.map(_исполнить, пары))
    for имя, o in ответы:
        if not isinstance(o, dict):
            eq(f"порча оборвала сценарий — это не поимка: {имя}", o, "дошёл до конца")
            continue
        до, ТИХО[0], было = len(FAIL), True, ВСЕГО[0]
        try: сверка(o)
        finally:
            поймано = len(FAIL) - до
            del FAIL[до:]
            ТИХО[0], ВСЕГО[0] = False, было
        eq(f"пойман ({поймано}): {имя}", поймано > 0, True)


def _тихо_страница(Ф, src):
    ч = части(src)
    if [k for k, v in ч.items() if not v]: return "кусок не вырезался"
    return _узел(Ф, ч)


def _узел(Ф, ч):
    """Исполнить сценарий на кусках страницы: ответы сценария или строка — почему не дошёл до конца."""
    данные = _данные(Ф)
    with tempfile.TemporaryDirectory() as t:
        js, dj = os.path.join(t, "t.js"), os.path.join(t, "d.json")
        open(js, "w", encoding="utf-8").write(УЗЕЛ.replace("/*КУСКИ*/", "".join(ч.values())))
        open(dj, "w", encoding="utf-8").write(json.dumps(данные, ensure_ascii=False, default=str))
        r = subprocess.run(["node", js, dj], capture_output=True, text=True, env={**os.environ, "TZ": "Asia/Dubai"}, timeout=60)
    try: res = json.loads(r.stdout)
    except Exception: return (r.stderr or r.stdout or "пусто")[-600:]            # noqa: BLE001
    return res["error"] if res.get("error") else res


def _данные(Ф):
    R = Ф["res"]
    return {"today": СЕГ, "day": ВЧЕРА, "month": МЕС, "prev": ПРОШЛЫЙ, "much": Ф["много"], "book0": Ф["b0"],
            "books": {"b0": Ф["b0"], "rp": R["рп"]["book"], "np": Ф["только чп"], "both": R["рп+рп+чп"]["book"], "out": R["из барракуды"]["book"],
                      "payrp": Ф["оплата с рп"]["book"], "paid": Ф["оплата"]["book"], МЕС: Ф["b0"], ПРОШЛЫЙ: Ф["прошлый"]},
            "res": {"rp": R["рп"], "both": R["рп+рп+чп"], "out": R["из барракуды"], "past": R["мимо"]}}


async def main():
    Ф = await сервер()
    сверка_сервера(Ф)
    src = open(PAGE, encoding="utf-8").read()
    нет = [k for k, v in части(src).items() if not v]
    eq("нашли в owner/index.html все куски", нет, [])
    o = _узел(Ф, части(src)) if not нет else None
    if isinstance(o, dict): сверка(o)
    elif o is not None: eq("сценарий дошёл до конца", o, "")
    слова()
    if not FAIL and "--без-порч" not in sys.argv: порчи(Ф)
    elif FAIL: print("── И. порчи не гонялись: сценарий не прошёл ──")
    print(f"\n{'ВСЁ СОШЛОСЬ' if not FAIL else 'ПРОВАЛЫ (' + str(len(FAIL)) + '): ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
