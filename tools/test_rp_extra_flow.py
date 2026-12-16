"""«Доп. РП+»: шаг «Далее → Внести», итог записи и отмена — сразу и из истории
(владелец, 10 дек 2026: «почему когда я захожу в историю доп рп+ там нет
возможности его отменить? все? это типо навсегда? и когда заполняешь доп рп+
нажимаю заполнить он не переключает на комментарий, а просто заполняет его и
сразу выкидывает на основную страницу. и в целом нет какой то внятной анимации
чтобы было понятно что расход вписан… чтобы после каждого действия у человека не
возникло вопроса типо: а я вообще сделал че то или нет»).

До правки: кнопка формы сразу писала запись (с пустым «Откуда») и молча
сворачивала форму; в «Истории Доп. РП+» у строк не было ни одной кнопки, хотя
убирать запись прихода сервер умел всегда (DELETE book/entry).

Что проверяется:

  А. Сервер, настоящие ручки на базе в памяти (сервер не менялся — здесь
     закреплено то, на что опирается страница): запись прихода отдаёт id и
     книгу; DELETE убирает её, итог «Доп. РП+» месяца возвращается; повторный
     DELETE — 404 not_found; вписанное числом снимается полем дня (value null);
     день раньше начала учёта: добавить нельзя (409 before_start), запись такого
     дня в итог месяца не входит, но в книге видна и убрать её можно.
  Б. Страница, настоящие функции из owner/index.html, исполненные в node, на
     ответах сервера из пункта А: вход с плитки — заголовок «Доп. РП+», кнопка
     без суммы неактивна; «Далее» ставит курсор в «Откуда» и ничего не пишет;
     «Внести» пишет один раз даже при двойном нажатии; после записи — итог
     «Внесено» с суммой и двумя кнопками, на экран «РП» никто не выкидывает;
     «Отменить запись» шлёт DELETE с id и возвращает форму с набранным; «Готово»
     ведёт на «РП»; на странице «РП+» (левая плитка) формы нет — с 15 дек 2026
     там числа месяца и список по дням (владелец: «убери доп рп+ здесь внутри и
     вместо кнопки истории показывай сразу историю списком»; сам список проверяет
     tools/test_rp_in_page.py), запись — только с плитки «Доп РП+»; «История Доп.
     РП+» из-под формы возвращает к форме с набранным; фоновая перерисовка набранное не
     стирает; в истории у каждой строки крестик, отмена — с вопросом, запись
     убирает DELETE, вписанное числом — поле дня; запись дня до начала учёта
     помечена и без плюса; клавиатура ушла — высота таббара перемеряется.

На прежней странице пункт Б падает целиком: apRpGo, apRpDoneHtml, fbRpExtraUndo
и apKbOut на ней нет.

С 11 дек 2026 кнопка формы — «Внести» («Вношу…», пока пишется), итог — «Внесено»
(владелец: «и не записать а внести расход»; здесь приход, поэтому без слова
«расход»); до того были «Записать», «Записываю…» и «Записано».

    python3 tools/test_rp_extra_flow.py
"""
import asyncio, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("MONGO_URI", ""); os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging
logging.disable(logging.CRITICAL)
import fuzz_finance as FF                                          # noqa: E402

PAGE = os.path.join(ROOT, "owner", "index.html")
FAIL = []


def eq(name, got, want):
    ok = got == want
    print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)


def _день(book, day):
    return next((d for d in book.get("days") or [] if d["day"] == day), {})


def _приходы(book):
    """(день, сумма, пояснение) всех записей прихода месяца."""
    return sorted((d["day"], i["amount"], i.get("comment") or "") for d in book.get("days") or [] for i in d.get("ins") or [])


async def сервер():
    print("── А. сервер ──────────────────────────────────────────────────")
    from datetime import datetime, timezone
    db, fr = await FF._сервер_готовь()
    import owner_auth, fin_start
    owner_auth.install_alerter(None)
    СЕГ, МЕС, зови = FF.СЕГОДНЯ, FF.МЕС, FF._зови                     # 2026-09-24, 2026-09
    ДО = МЕС + "-05"
    await fin_start.set_day(МЕС + "-10", "Т")
    try:
        # запись дня до начала учёта — такие остались в бою от дней до старта
        await db.fin_entry_add({"_id": "до-старта", "day": ДО, "book": "in", "amount": 270, "comment": "", "who": "", "line": "",
                                "kind": "", "by": "Т", "at": datetime(2026, 9, 5, 13, 0, tzinfo=timezone.utc), "photo": False})
        тело = {"day": СЕГ, "book": "in", "amount": 500, "comment": "Продали стеллаж", "as": "Т"}
        код, a = await зови(fr.handle_entry_add, "POST", {**тело, "day": МЕС + "-22", "amount": 1200, "comment": "Продали холодильник"})
        eq("приход с пояснением прошедшим днём — принят, id отдан", (код, bool(a.get("id"))), (200, True))
        код, b = await зови(fr.handle_entry_add, "POST", {**тело, "day": МЕС + "-23", "amount": 450, "comment": ""})
        eq("приход без пояснения — принят: «Откуда» по-прежнему не обязательно", (код, bool(b.get("id"))), (200, True))
        код, отв = await зови(fr.handle_day_set, "POST", {"day": МЕС + "-21", "field": "extra_rp", "value": 700, "as": "Т"})
        eq("вписанное числом в день — принято", код, 200)
        код, книга = await зови(fr.handle_book, "GET", None)
        eq("книга месяца: «Доп. РП+» = 1200 + 450 + 700, запись до начала учёта не в счёт", (код, книга["rp"]["extra"]), (200, 2350))
        eq("день до начала учёта помечен, его запись в книге видна",
           (_день(книга, ДО).get("before"), [i["amount"] for i in _день(книга, ДО).get("ins") or []]), (True, [270]))
        eq("вписанное числом лежит отдельным полем дня", _день(книга, МЕС + "-21").get("extra_manual"), 700)
        eq("у каждой записи прихода в книге есть id", all(i.get("id") for d in книга["days"] for i in d.get("ins") or []), True)

        код, запись = await зови(fr.handle_entry_add, "POST", тело)
        eq("запись сегодня: 200, id и книга в ответе", (код, bool(запись.get("id")), запись.get("book", {}).get("rp", {}).get("extra")), (200, True, 2850))
        код, отмена = await зови(fr.handle_entry_del, "DELETE", {"id": запись["id"], "as": "Т"})
        eq("DELETE по id: 200, итог месяца вернулся", (код, отмена.get("book", {}).get("rp", {}).get("extra")), (200, 2350))
        eq("записи в книге больше нет", ("Продали стеллаж" in [c for _, _, c in _приходы(отмена["book"])]), False)
        код, отв = await зови(fr.handle_entry_del, "DELETE", {"id": запись["id"], "as": "Т"})
        eq("повторный DELETE — 404 not_found", (код, отв.get("error")), (404, "not_found"))

        код, без_б = await зови(fr.handle_entry_del, "DELETE", {"id": b["id"], "as": "Т"})
        eq("запись без пояснения убрана из истории: 200, итог 1900", (код, без_б.get("book", {}).get("rp", {}).get("extra")), (200, 1900))
        код, без_числа = await зови(fr.handle_day_set, "POST", {"day": МЕС + "-21", "field": "extra_rp", "value": None, "as": "Т"})
        eq("вписанное числом снято полем дня (value null): итог 1200",
           (код, без_числа.get("book", {}).get("rp", {}).get("extra"), _день(без_числа.get("book", {}), МЕС + "-21").get("extra_manual")), (200, 1200, None))

        код, отв = await зови(fr.handle_entry_add, "POST", {**тело, "day": ДО})
        eq("добавить приход днём до начала учёта нельзя — 409 before_start", (код, отв.get("error"), отв.get("from")), (409, "before_start", МЕС + "-10"))
        код, отв = await зови(fr.handle_day_set, "POST", {"day": ДО, "field": "extra_rp", "value": None, "as": "Т"})
        eq("поле дня до начала учёта сервер менять не даёт — 409 before_start", (код, отв.get("error")), (409, "before_start"))
        код, без_до = await зови(fr.handle_entry_del, "DELETE", {"id": "до-старта", "as": "Т"})
        eq("а убрать запись такого дня можно: 200, итог тот же", (код, без_до.get("book", {}).get("rp", {}).get("extra"), _день(без_до.get("book", {}), ДО).get("ins")), (200, 1200, []))
    finally:
        await fin_start.set_day(None, "Т")
    return {"book": книга, "add": запись, "del": отмена, "del_b": без_б, "day": без_числа, "del_x": без_до,
            "ids": {"a": a["id"], "b": b["id"]}, "month": МЕС, "today": СЕГ}


def _fn(src, head):
    """Функция целиком: от заголовка до первой «}» в начале строки."""
    m = re.search(r"^" + re.escape(head) + r".*?\n\}\n", src, re.S | re.M)
    return m.group(0) if m else None


def _line(src, head):
    """Функция в одну строку."""
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


УЗЕЛ = r"""
const F = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const RealDate = Date;
let NOW = new RealDate(F.today + 'T18:00:00+04:00').getTime();
Date = class extends RealDate { constructor(...a){ if(a.length) super(...a); else super(NOW); } static now(){ return NOW; } };
const TIMERS = [], TOAST = [], SENT = [], ASKED = [], FOCUS = [], MOUNTS = [], TEXT = {}, ANSWERS = [];
const setTimeout = (f, ms) => { TIMERS.push(ms); f(); return 0; };
const tick = () => new Promise(r => setImmediate(r));
let KB = false, CKL = 0, ACTIVE = null, ASK = true, PAINT = 0, HINTS = 0, FINRP = 0, BLURS = 0, LOADS = 0, FOOT = '', ACC_BACK = null;
const EL = {};
const unesc = s => String(s).replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
function run(el, code, event){ return (function(){ return eval(code); }).call(el); }
function mk(id, attrs, text, where){
  const el = {id, attrs, _where: where, value: attrs.value !== undefined ? unesc(attrs.value) : '', hidden: 'hidden' in attrs, disabled: 'disabled' in attrs,
    type: attrs.type || '', checked: 'checked' in attrs, textContent: text || '', dataset: {}, previousElementSibling: null,
    _cls: new Set(String(attrs.class || '').split(/\s+/).filter(Boolean))};
  Object.keys(attrs).forEach(k => { if(k.startsWith('data-')) el.dataset[k.slice(5)] = unesc(attrs[k]); });
  el.classList = {add: c => el._cls.add(c), remove: c => el._cls.delete(c), contains: c => el._cls.has(c), toggle: (c, on) => { on ? el._cls.add(c) : el._cls.delete(c); }};
  el.focus = () => { ACTIVE = el; FOCUS.push(id); if(attrs.onfocus) run(el, attrs.onfocus); };
  el.blur = () => { if(ACTIVE === el) ACTIVE = null; BLURS++; };
  el.closest = () => el._row || null;
  el.querySelector = () => null; el.hasAttribute = () => false; el.setAttribute = () => {};
  return el;
}
const tags = html => { const out = [], re = /<([a-z0-9]+)\b([^>]*)>/g; let m;
  while((m = re.exec(html))){ const attrs = {}; m[2].replace(/([\w-]+)(?:="([^"]*)")?/g, (_, k, v) => { attrs[k] = v === undefined ? '' : v; return ''; });
    const rest = html.slice(re.lastIndex); out.push({tag: m[1], attrs, text: m[1] === 'button' ? rest.slice(0, rest.indexOf('</button>')).replace(/<[^>]*>/g, '').trim() : ''}); }
  return out; };
function parse(html, where){
  Object.keys(EL).forEach(k => { if(EL[k]._where === where) delete EL[k]; });
  tags(html).forEach(t => { if(t.attrs.id) EL[t.attrs.id] = mk(t.attrs.id, t.attrs, t.text, where); });
  if(ACTIVE && EL[ACTIVE.id] !== ACTIVE) ACTIVE = null;      // поле с курсором ушло со страницы
}
const document = {getElementById: id => EL[id] || null, body: {}, contains: () => true, querySelector: () => null,
  get activeElement(){ return ACTIVE || document.body; }, documentElement: {classList: {contains: c => c === 'kb' && KB}}};
// оболочка страниц «Сейфа»: лента и подвал — куда страница кладёт разметку
const apFoot = html => { FOOT = html || ''; parse(FOOT, 'foot'); };
const apMount = (html, foot, o) => { MOUNTS.push({html, keep: !!(o && o.keep)}); EL.apScroll = EL.apScroll || mk('apScroll', {}, '', 'root'); parse(html, 'scroll'); apFoot(foot || ''); };
const last = () => (MOUNTS[MOUNTS.length - 1] || {}).html || '';
const strip = h => h.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
const head = h => strip((h.match(/<h2[^>]*>([\s\S]*?)<\/h2>/) || ['', ''])[1]);
const click = id => { const el = EL[id]; if(!el) return 'нет кнопки ' + id; if(el.disabled) return 'заперта'; return run(el, el.attrs.onclick); };
const type = (id, v) => { const el = EL[id]; ACTIVE = el; el.value = v; if(el.attrs.oninput) run(el, el.attrs.oninput); };
const enter = id => { const el = EL[id]; let prevented = false; const r = run(el, el.attrs.onkeydown, {key: 'Enter', preventDefault(){ prevented = true; }}); return [prevented, r]; };
const btn = () => EL.apRpGo ? [EL.apRpGo.textContent, EL.apRpGo.disabled] : null;
const foot = () => tags(FOOT).filter(t => t.tag === 'button').map(t => t.text);
// прочее окружение страницы
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}};
const luc = n => '<svg data-i="' + n + '"></svg>';
const apStat = (l, v) => '<i>' + l + ' ' + v + '</i>', apMonth = m => '<i>месяц ' + m + '</i>', pluralize = (n, a, b, c) => c;
const fbMonthT = m => 'Месяц ' + m, fbActSet = () => {}, _setText = (id, t) => { TEXT[id] = t; }, fbAtT = () => 'ЧЧ:ММ';
const accFinRP = () => { FINRP++; TEXT.accTitle = 'РП'; }, _meName = () => 'Тест', _toast = t => { TOAST.push(t); };
const askDialog = async (...a) => { ASKED.push(a); return ASK; }, fbAskDay = async () => true;
const accDay = () => F.today, RPO = {busy: false}, rpoBusy = () => {}, fbShotMark = () => {}, fbIsOther = () => false, fbLineBal = () => 0, fbAskPay = async () => '';
const fbCr = () => ({ready: true, rp: 9610.79, np: 0, rate: 3.5});
const fbCrHint = () => { HINTS++; }, cklBar = () => { CKL++; };
const FB = {month: F.month, months: {[F.month]: F.book}, inSrc: '', rpPage: null};
const fbBook = m => FB.months[m] || null;
const fbApply = book => { FB.months[book.month] = book; }, fbPaint = () => { PAINT++; }, fbLoad = async () => { LOADS++; };
const fbPagePaint = () => { if(FB.rpPage) fbRpInPaint(); };       // ветка общего fbPagePaint для страницы «РП+»
const ownerApi = {ownerFetch: async (url, o) => { SENT.push([o.method, url.split('/').slice(-2).join('/'), o.body]); const a = ANSWERS.shift() || {};
  if(a.wait) await a.wait; if(a.fail){ const e = new Error('http'); e.payload = a.fail; throw e; } return a.res || {}; }};
/*КУСКИ*/
(async () => {
  const out = {};
  // ── вход с плитки «Доп РП+» ──
  fbRpExtra();
  out.open = {title: TEXT.accTitle, form: !!EL['fbAdd-in'] && !EL['fbAdd-in'].hidden, focus: FOCUS[FOCUS.length - 1], btn: btn(),
              own: [('data-kb-own' in EL['fbAmt-in'].attrs), ('data-kb-own' in EL['fbFee-in'].attrs)], hint: [EL['fbAmt-in'].attrs.enterkeyhint, EL['fbCmt-in'].attrs.enterkeyhint],
              hist: /onclick="fbRpExtraHist\('form'\)"/.test(last()) && /История Доп\. РП\+/.test(last()), back: ACC_BACK === accFinRP};
  // без суммы — ничего не уходит
  out.noAmount = [await apRpGo(), SENT.length, TOAST.slice(), FOCUS[FOCUS.length - 1]]; TOAST.length = 0;
  // сумма набрана — «Далее»
  type('fbAmt-in', '500'); out.typed = btn();
  await click('apRpGo');
  out.next = {focus: ACTIVE && ACTIVE.id, sent: SENT.length, btn: btn(), done: !!FB.rpDone, finrp: FINRP};
  // фоновая перерисовка (книга дочиталась) набранное не трогает
  let n = MOUNTS.length; fbPagePaint();
  out.repaint = {mounts: MOUNTS.length - n, amt: EL['fbAmt-in'].value, focus: ACTIVE && ACTIVE.id};
  // «Внести» дважды подряд — одна запись
  type('fbCmt-in', 'Продали стеллаж');
  let release; ANSWERS.push({wait: new Promise(r => { release = r; }), res: F.add});
  const p1 = click('apRpGo'), p2 = click('apRpGo'); await tick();
  out.busy = {btn: btn(), sent: SENT.length, second: await p2};
  release(); await p1; await tick();
  out.sentAdd = SENT[0];
  out.done = {id: FB.rpDone && FB.rpDone.id === F.add.id, amount: FB.rpDone && FB.rpDone.amount, card: !!EL.apRpDone, text: strip(last()),
              live: (EL.apRpDone || {attrs: {}}).attrs.role + '/' + (EL.apRpDone || {attrs: {}}).attrs['aria-live'], foot: foot(), form: !!EL['fbAdd-in'],
              finrp: FINRP, title: TEXT.accTitle, blurred: BLURS > 0, toast: TOAST.slice(), busy: !!FB.inBusy};
  // итог на экране — фоновая перерисовка его не вставляет заново (анимация не повторяется)
  n = MOUNTS.length; fbPagePaint(); out.doneRepaint = MOUNTS.length - n;
  // первые 0,45 с кнопки итога глухие
  click('apRpOkB'); await click('apRpUndoB');
  out.deaf = {done: !!FB.rpDone, sent: SENT.length, finrp: FINRP};
  NOW += 500;
  // «Отменить запись»
  ANSWERS.push({res: F.del}); await click('apRpUndoB');
  out.undo = {sent: SENT[1], done: !!FB.rpDone, form: !!EL['fbAdd-in'] && !EL['fbAdd-in'].hidden, vals: [EL['fbAmt-in'].value, EL['fbCmt-in'].value], btn: btn(),
              toast: TOAST.slice(-1)[0], bump: FB.rpBump, extra: FB.months[F.month].rp.extra}; TOAST.length = 0;
  // записали снова → «Готово» → экран «РП»
  ANSWERS.push({res: F.add}); await click('apRpGo'); NOW += 500; click('apRpOkB');
  out.ok = {finrp: FINRP, done: !!FB.rpDone, bump: FB.rpBump > 0, title: TEXT.accTitle};
  // «Откуда» можно не заполнять: «Далее», затем «Внести» с пустым пояснением
  SENT.length = 0; fbRpExtra(); type('fbAmt-in', '120');
  await click('apRpGo'); const step2 = btn(); ANSWERS.push({res: F.add}); await click('apRpGo');
  out.empty = {step2, sent: SENT.map(s => [s[0], s[2].amount, s[2].comment]), done: !!FB.rpDone, text: strip(last())};
  // Enter в сумме ведёт в «Откуда», Enter в «Откуда» записывает
  SENT.length = 0; fbRpExtra(); type('fbAmt-in', '75');
  const e1 = enter('fbAmt-in'); const afterE1 = [ACTIVE && ACTIVE.id, SENT.length, e1[0]];
  type('fbCmt-in', 'Сдали тару'); ANSWERS.push({res: F.add}); const e2 = enter('fbCmt-in'); await e2[1]; await tick();
  out.enter = {afterE1, sent: SENT.map(s => [s[0], s[2].amount, s[2].comment]), done: !!FB.rpDone};
  // ошибка сервера: форма цела, итога нет, кнопка снова «Внести»
  SENT.length = 0; TOAST.length = 0; fbRpExtra(); type('fbAmt-in', '300'); type('fbCmt-in', 'Проба');
  ANSWERS.push({fail: {error: 'before_start', from: F.month + '-10'}}); await click('apRpGo');
  out.fail = {done: !!FB.rpDone, vals: [EL['fbAmt-in'].value, EL['fbCmt-in'].value], btn: btn(), toast: TOAST.slice(), busy: !!FB.inBusy};
  // страница «РП+» с левой плитки (с 15 дек 2026): числа месяца и список по дням — формы «Доп. РП+» на ней нет
  SENT.length = 0; TOAST.length = 0; const finrp0 = FINRP; fbRpInPage();
  out.rpPage = {title: TEXT.accTitle, form: !!EL['fbAdd-in'], foot: foot(), list: last().includes('<i>история РП+</i>'),
                row: /apRpToggle\(|Доп\. РП\+/.test(last()), hist: /fbRpInHist\(/.test(last()), back: ACC_BACK === accFinRP};
  const m0 = MOUNTS.length; apRpToggle(); out.rpPage.toggled = [MOUNTS.length - m0, !!EL['fbAdd-in'], btn(), foot()];     // раскрывать нечего
  // после «РП+» запись идёт со своей плитки «Доп РП+»: тот же итог, «Готово» — на экран «РП»
  fbRpExtra(); type('fbAmt-in', '40'); await click('apRpGo'); ANSWERS.push({res: F.add}); await click('apRpGo');
  out.rpPage.done = [!!FB.rpDone, foot()]; NOW += 500; click('apRpOkB');
  out.rpPage.after = [TEXT.accTitle, !!FB.rpDone, FINRP - finrp0];
  // «История Доп. РП+» из-под формы: назад — к форме с набранным, курсор не выскакивает
  fbRpExtra(); type('fbAmt-in', '777'); type('fbCmt-in', 'Аванс вернули'); const f0 = FOCUS.length;
  fbRpExtraHist('form');                                       // действие кнопки под формой, как в разметке
  out.histFromForm = {title: TEXT.accTitle, foot: foot(), back: typeof ACC_BACK === 'function' && ACC_BACK !== accFinRP};
  ACC_BACK();
  out.histBack = {title: TEXT.accTitle, vals: [EL['fbAmt-in'].value, EL['fbCmt-in'].value], form: !EL['fbAdd-in'].hidden, btn: btn(), focused: FOCUS.length - f0, back: ACC_BACK === accFinRP};
  // ── история: строки и крестики ──
  FB.months[F.month] = F.book; fbRpExtraHist();
  const rows = html => html.split('<div class="ap-row">').slice(1).map(r => { const b = tags(r).find(t => t.tag === 'button') || {attrs: {}};
    return {text: strip(r.split('<button')[0]), id: b.attrs['data-id'], day: b.attrs['data-day'], amount: b.attrs['data-amount'], off: b.attrs['data-off'] || '',
            act: b.attrs.onclick, aria: b.attrs['aria-label'], plus: /\+\d/.test(strip(r.split('<button')[0])), muted: /ap-value ap-muted/.test(r), dis: 'disabled' in b.attrs}; });
  const R = rows(last());
  out.hist = {title: TEXT.accTitle, back: ACC_BACK === accFinRP, head: head(last()), rows: R, ids: [F.ids.b, F.ids.a]};
  const press = (i, html) => { const t = tags((html || last()).split('<div class="ap-row">')[i + 1]).find(x => x.tag === 'button'); const b = mk('', t.attrs, '', 'none');
    b._row = {classList: {add: c => { b._out = c; }}}; return [b, run(b, t.attrs.onclick)]; };
  // «Вернуться назад» — ничего не уходит
  SENT.length = 0; TOAST.length = 0; ASKED.length = 0; ASK = false; let [b0, pr] = press(0); await pr;
  out.undoNo = {asked: ASKED[0], sent: SENT.length, toast: TOAST.slice()};
  // запись без пояснения: вопрос → DELETE по id → строка уходит → итог меньше
  ASK = true; ASKED.length = 0; ANSWERS.push({res: F.del_b}); [b0, pr] = press(0); await pr;
  const R2 = rows(last());
  out.undoYes = {asked: ASKED[0] && ASKED[0].slice(0, 2), sent: SENT[0], out: b0._out, rows: R2.length, head: head(last()),
                 toast: TOAST.slice(), busy: FB.rpXBusy, paint: PAINT > 0}; TOAST.length = 0; SENT.length = 0;
  // вписанное числом: id нет — пустое поле дня
  const iM = R2.findIndex(r => r.text.startsWith('Вписан руками')); ANSWERS.push({res: F.day}); ASKED.length = 0; [b0, pr] = press(iM); await pr;
  const R3 = rows(last());
  out.undoManual = {asked: ASKED[0] && ASKED[0][1], sent: SENT[0], rows: R3.length, head: head(last())}; SENT.length = 0;
  // запись дня до начала учёта: в вопросе сказано, что в РП+ она не входит
  const iX = R3.findIndex(r => r.off); ANSWERS.push({res: F.del_x}); ASKED.length = 0; [b0, pr] = press(iX); await pr;
  out.undoOff = {asked: ASKED[0] && ASKED[0][1], sent: SENT[0], rows: rows(last()).length}; SENT.length = 0; TOAST.length = 0;
  // записи уже нет (убрали с другого телефона) — так и сказано, книга перечитана
  const loads = LOADS; ANSWERS.push({fail: {error: 'not_found'}}); [b0, pr] = press(0); await pr;
  out.undoGone = {toast: TOAST.slice(), loads: LOADS - loads, busy: FB.rpXBusy};
  // вписанное числом в день до начала учёта: поле такого дня сервер не меняет — крестика нет
  const B2 = JSON.parse(JSON.stringify(F.book)); B2.days.find(d => d.before && (d.ins || []).length).extra_manual = 300;
  FB.months[F.month] = B2; FB.rpXBusy = ''; fbRpExtraHist();
  out.offManual = last().split('<div class="ap-row">').slice(1).map(r => [strip(r.split('<button')[0].split('<span class="ap-rowgap"')[0]), /<button/.test(r), /class="ap-rowgap"/.test(r)])
    .filter(x => /до начала учёта/.test(x[0]));
  // ── клавиатура ушла ──
  KB = true; CKL = 0; TIMERS.length = 0; apKbOut(); const kbOn = CKL; KB = false; apKbOut();
  out.kb = {whileKb: kbOn, after: CKL, ms: TIMERS.slice()};
  // ── строка-отказ карточки крипты: числа не рвутся между строками ──
  const h = apCrHintHtml(F.today, 12500, 2);
  out.nbsp = [h.includes('12&nbsp;503,50'), h.includes('9&nbsp;610,79&nbsp;AED'), /Столько крипты нет/.test(h)];
  return out;
})().then(r => console.log(JSON.stringify(r)), e => console.log(JSON.stringify({error: String(e && e.stack || e).slice(0, 600)})));
"""


def страница(данные):
    print("── Б. страница ────────────────────────────────────────────────")
    src = open(PAGE, encoding="utf-8").read()
    части = {
        "escS": _line(src, "function escS(s){"),
        "MONTHS_GEN": (re.search(r"^const MONTHS_GEN = \[.*?\];\n", src, re.S | re.M) or [None])[0],
        "fbFmt": _fn(src, "function fbFmt(n){"),
        "fmtUsdt": _fn(src, "function fmtUsdt(n){"),
        "walAed": _line(src, "function walAed(v){"),
        "fbDayT": _fn(src, "function fbDayT(day){"),
        "fbCrErr": _fn(src, "function fbCrErr(e){"),
        "fbAmt / fbTxt": (_line(src, "function fbAmt(id){") or "") + (_line(src, "function fbTxt(id){") or "") or None,
        "apAmt": _fn(src, "function apAmt(v, o){"),
        "apEmpty": _line(src, "function apEmpty(icon, text, card){"),
        "fbCrHave": _fn(src, "function fbCrHave(c, day, pocket){"),   # крипта кармана на день записи (12 дек 2026)
        "apCrHintHtml": _fn(src, "function apCrHintHtml(day, amount, feeUsdt){"),
        "apKbOut": _fn(src, "function apKbOut(){"),
        "fbAddToggle": _fn(src, "function fbAddToggle(book){"),
        "fbInSrc": _fn(src, "function fbInSrc(btn){"),
        "fbEntryAdd": _fn(src, "async function fbEntryAdd(book, day){"),
        "fbCrSend": _fn(src, "async function fbCrSend(path, body, method){"),   # запись с вопросами сервера (16 дек 2026)
        "fbRpInPage": _fn(src, "function fbRpInPage(mode, o){"),
        "fbRpInHist / fbRpExtra": (_line(src, "function fbRpInHist(){") or "") + (_line(src, "function fbRpExtra(){") or "") or None,
        "fbRpExtraHist": _fn(src, "function fbRpExtraHist(from){"),
        "fbRpInPaint": _fn(src, "function fbRpInPaint(force){"),
        "apRpToggle": _fn(src, "function apRpToggle(){"),
        "apRpSync": _fn(src, "function apRpSync(){"),
        "apRpStepOf": _fn(src, "function apRpStepOf(){"),
        "apRpStep": _fn(src, "function apRpStep(){"),
        "apRpNext": _fn(src, "function apRpNext(){"),
        "apRpGo": _fn(src, "async function apRpGo(){"),
        "apRpFormGet": _fn(src, "function apRpFormGet(){"),
        "apRpDoneHtml": _fn(src, "function apRpDoneHtml(b){"),
        "apRpDoneOk": _fn(src, "function apRpDoneOk(){"),
        "apRpDoneBusy": _fn(src, "function apRpDoneBusy(on){"),
        "apRpUndo": _fn(src, "async function apRpUndo(){"),
        "apRpUndone": _fn(src, "function apRpUndone(x, book){"),
        "apRpExtraForm": _fn(src, "function apRpExtraForm(day){"),
        "fbRpInHtml": _fn(src, "function fbRpInHtml(b){"),
        "fbRpExtraRows": _fn(src, "function fbRpExtraRows(b){"),
        "fbRpExtraUndo": _fn(src, "async function fbRpExtraUndo(btn){"),
        "fbRpInRows": "function fbRpInRows(b){ return '<i>история РП+</i>'; }\n",      # список РП+ по дням здесь не проверяется
    }
    нет = [k for k, v in части.items() if not v]
    eq("нашли в owner/index.html все куски", нет, [])
    eq("оболочка страниц «Сейфа» слушает уход фокуса один раз — при создании корня", src.count("addEventListener('focusout', apKbOut)"), 1)
    eq("в истории у строки есть действие «Отменить запись»", 'onclick="fbRpExtraUndo(this)" aria-label="Отменить запись"' in src, True)
    eq("сообщение снизу встаёт выше подвала страниц «Сейфа»", "body:has(#accOv.apg.show #apFoot:not([hidden])) .toast{" in src, True)
    eq("анимации итога — только сдвиг и прозрачность, появление не от нуля",
       (bool(re.search(r"@keyframes ap-done-pop\{from\{opacity:0;transform:scale\(\.9\)\}", src)),
        bool(re.search(r"@keyframes ap-done-rise\{from\{opacity:0;transform:translateY\(6px\)\}", src)),
        "prefers-reduced-motion:reduce" in src[src.find("@keyframes ap-done-fade"):src.find("@keyframes ap-done-fade") + 700]), (True, True, True))
    r = {}
    if not нет:
        with tempfile.TemporaryDirectory() as tmp:
            js, data = os.path.join(tmp, "page.js"), os.path.join(tmp, "data.json")
            open(js, "w", encoding="utf-8").write(УЗЕЛ.replace("/*КУСКИ*/", "\n".join(части.values())))
            json.dump(данные, open(data, "w", encoding="utf-8"), ensure_ascii=False, default=str)
            p = subprocess.run(["node", js, data], capture_output=True, text=True, timeout=60)
        try:
            r = json.loads(p.stdout.strip().splitlines()[-1])
        except Exception:                                            # noqa: BLE001
            r = {"error": (p.stderr or p.stdout or "узел ничего не ответил")[-600:]}
    if r.get("error"):
        eq("страница исполнилась", r["error"], "")
        r = {}
    g = lambda *path: _путь(r, path)                                 # noqa: E731
    МЕС, СЕГ = данные["month"], данные["today"]
    add_id = данные["add"]["id"]

    print("вход с плитки «Доп РП+»")
    eq("заголовок «Доп. РП+», форма раскрыта, курсор в сумме", (g("open", "title"), g("open", "form"), g("open", "focus")), ("Доп. РП+", True, "fbAmt-in"))
    eq("без суммы кнопка «Далее» неактивна", g("open", "btn"), ["Далее", True])
    eq("у чисел своя кнопка над клавиатурой (плавающая «Готово» на подвал не ложится)", g("open", "own"), [True, True])
    eq("Enter в сумме — «далее», в «Откуда» — «готово»", g("open", "hint"), ["next", "done"])
    eq("под формой — «История Доп. РП+», стрелка ведёт на «РП»", (g("open", "hist"), g("open", "back")), (True, True))
    eq("без суммы ничего не уходит: «Нужна сумма», курсор в сумме", g("noAmount"), [None, 0, ["Нужна сумма"], "fbAmt-in"])

    print("шаг «Далее → Внести»")
    eq("сумма набрана — «Далее» активна", g("typed"), ["Далее", False])
    eq("«Далее»: курсор в «Откуда», запись не сделана, на «РП» не выкинуло",
       (g("next", "focus"), g("next", "sent"), g("next", "done"), g("next", "finrp")), ("fbCmt-in", 0, False, 0))
    eq("кнопка стала «Внести»", g("next", "btn"), ["Внести", False])
    eq("фоновая перерисовка раскрытую форму не трогает: сумма и курсор на месте",
       (g("repaint", "mounts"), g("repaint", "amt"), g("repaint", "focus")), (0, "500", "fbCmt-in"))
    eq("пока сервер не ответил — «Вношу…», кнопка заперта", g("busy", "btn"), ["Вношу…", True])
    eq("двойное нажатие — один запрос, второе нажатие по запертой кнопке", (g("busy", "sent"), g("busy", "second")), (1, "заперта"))
    eq("ушло: POST book/entry, приход сегодняшним днём с суммой и пояснением",
       (g("sentAdd", 0), g("sentAdd", 1), {k: (g("sentAdd", 2) or {}).get(k) for k in ("day", "book", "amount", "comment")}),
       ("POST", "book/entry", {"day": СЕГ, "book": "in", "amount": 500, "comment": "Продали стеллаж"}))

    print("итог записи")
    eq("на месте формы — итог: id из ответа, сумма", (g("done", "id"), g("done", "amount"), g("done", "card"), g("done", "form")), (True, 500, True, False))
    текст = g("done", "text") or ""
    eq("в итоге: «Внесено», +500 AED, откуда, день с временем, итог месяца с сервера",
       [s in текст for s in ("Внесено", "+500 AED", "Откуда Продали стеллаж", "День 24 сентября, ЧЧ:ММ", "Доп. РП+ за месяц 2 850 AED")], [True] * 5)
    eq("итог объявляется читалке экрана", g("done", "live"), "status/polite")
    eq("в подвале две кнопки одного ряда", g("done", "foot"), ["Отменить запись", "Готово"])
    eq("на экран «РП» никто не выкинул: страница та же", (g("done", "finrp"), g("done", "title")), (0, "Доп. РП+"))
    eq("фокус с ушедшего поля снят (клавиатура закрывается, таббар возвращается)", g("done", "blurred"), True)
    eq("замок записи снят, лишних сообщений нет", (g("done", "busy"), g("done", "toast")), (False, []))
    eq("итог на экране — фоновая перерисовка его заново не вставляет", g("doneRepaint"), 0)
    eq("первые 0,45 с кнопки итога глухие (второе нажатие по «Внести» приходится на них)",
       (g("deaf", "done"), g("deaf", "sent"), g("deaf", "finrp")), (True, 1, 0))

    print("«Отменить запись» и «Готово»")
    eq("отмена: DELETE book/entry с id записи", (g("undo", "sent", 0), g("undo", "sent", 1), (g("undo", "sent", 2) or {}).get("id")), ("DELETE", "book/entry", add_id))
    eq("форма вернулась раскрытой, с набранным, кнопка сразу «Внести»",
       (g("undo", "done"), g("undo", "form"), g("undo", "vals"), g("undo", "btn")), (False, True, ["500", "Продали стеллаж"], ["Внести", False]))
    eq("снизу «Запись отменена», книга — из ответа сервера, плитке расти не с чего", (g("undo", "toast"), g("undo", "extra"), g("undo", "bump")), ("Запись отменена", 2350, 0))
    eq("«Готово» после записи с плитки — экран «РП», число плитки поднимется", (g("ok", "finrp"), g("ok", "done"), g("ok", "bump"), g("ok", "title")), (1, False, True, "РП"))
    eq("«Откуда» можно не заполнять: «Далее», затем «Внести» — один запрос с пустым пояснением",
       (g("empty", "step2"), g("empty", "sent"), g("empty", "done")), (["Внести", False], [["POST", 120, ""]], True))
    eq("в итоге без пояснения строки «Откуда» нет", "Откуда" in (g("empty", "text") or "Откуда"), False)
    eq("Enter в сумме: курсор в «Откуда», запроса нет, своё действие клавиши отменено", g("enter", "afterE1"), ["fbCmt-in", 0, True])
    eq("Enter в «Откуда» записывает", (g("enter", "sent"), g("enter", "done")), ([["POST", 75, "Сдали тару"]], True))
    eq("сервер отказал: итога нет, набранное цело, кнопка снова «Внести», причина сказана",
       (g("fail", "done"), g("fail", "vals"), g("fail", "btn"), g("fail", "busy"), g("fail", "toast")),
       (False, ["300", "Проба"], ["Внести", False], False, ["До начала учёта · учёт с 10 сентября"]))

    print("страница «РП+» без формы и история из-под формы")
    eq("страница «РП+» после «Доп. РП+»: под числами месяца — список по дням, формы и подвала нет, стрелка — на «РП»",
       (g("rpPage", "title"), g("rpPage", "list"), g("rpPage", "form"), g("rpPage", "foot"), g("rpPage", "back")), ("РП+", True, False, [], True))
    eq("на «РП+» нет ни строки «Доп. РП+», ни кнопки «История РП+»", (g("rpPage", "row"), g("rpPage", "hist")), (False, False))
    eq("раскрывать на «РП+» нечего: страница не перерисована, формы и кнопки записи не появляется", g("rpPage", "toggled"), [0, False, None, []])
    eq("после «РП+» запись с плитки «Доп РП+» — тот же итог, «Готово» ведёт на «РП»",
       (g("rpPage", "done"), g("rpPage", "after")), ([True, ["Отменить запись", "Готово"]], ["РП", False, 1]))
    eq("«История Доп. РП+» из-под формы: своя страница без подвала, стрелка — к форме",
       (g("histFromForm", "title"), g("histFromForm", "foot"), g("histFromForm", "back")), ("История Доп. РП+", [], True))
    eq("назад: форма с набранным, курсор сам не выскакивает, дальше стрелка — на «РП»",
       (g("histBack", "title"), g("histBack", "vals"), g("histBack", "form"), g("histBack", "btn"), g("histBack", "focused"), g("histBack", "back")),
       ("Доп. РП+", ["777", "Аванс вернули"], True, ["Внести", False], 0, True))

    print("«История Доп. РП+»: строки и отмена")
    строки = g("hist", "rows") or []
    ids = g("hist", "ids") or ["", ""]
    eq("заголовок страницы и стрелка", (g("hist", "title"), g("hist", "back")), ("История Доп. РП+", True))
    eq("в заголовке списка — итог месяца с сервера", g("hist", "head"), "Дополнительные поступления 2 350 AED")
    eq("строк четыре, новые сверху", [s.get("day") for s in строки], [МЕС + "-23", МЕС + "-22", МЕС + "-21", МЕС + "-05"])
    eq("у каждой строки крестик «Отменить запись»", [(s.get("act"), s.get("aria"), s.get("dis")) for s in строки], [("fbRpExtraUndo(this)", "Отменить запись", False)] * 4)
    eq("крестик знает запись: id у записей, у вписанного числом id нет", [s.get("id") for s in строки], [ids[0], ids[1], "", "до-старта"])
    eq("суммы строк", [s.get("amount") for s in строки], ["450", "1200", "700", "270"])
    eq("слова строк: без пояснения — «Приход в фонд», вписанное — «Вписан руками»",
       [(s.get("text") or "").startswith(w) for s, w in zip(строки + [{}] * 3, ("Приход в фонд 23 сентября, ЧЧ:ММ записал Т", "Продали холодильник 22 сентября", "Вписан руками 21 сентября"))],
       [True, True, True])
    eq("запись дня до начала учёта: пометка, серым, без плюса — в итог она не входит",
       [(("до начала учёта" in (s.get("text") or "")), s.get("off"), s.get("plus"), s.get("muted")) for s in строки],
       [(False, "", True, False)] * 3 + [(True, "1", False, True)])
    eq("«Вернуться назад» в вопросе — ничего не уходит и не говорится", (g("undoNo", "sent"), g("undoNo", "toast")), (0, []))
    eq("вопрос называет запись: что, сколько, за какой день", (g("undoYes", "asked") or [None, None]),
       ["Отменить запись?", "Приход в фонд · 450 AED от 23 сентября уйдёт из РП+."])
    eq("кнопки вопроса: красная «Отменить запись» и «Вернуться назад»", (g("undoNo", "asked") or [None] * 5)[2:], ["Отменить запись", "Вернуться назад", "bad"])
    eq("отмена записи: DELETE book/entry с её id", (g("undoYes", "sent", 0), g("undoYes", "sent", 1), (g("undoYes", "sent", 2) or {}).get("id")), ("DELETE", "book/entry", ids[0]))
    eq("строка уходит, список короче, итог месяца в заголовке меньше, снизу «Запись отменена»",
       (g("undoYes", "out"), g("undoYes", "rows"), g("undoYes", "head"), g("undoYes", "toast"), g("undoYes", "busy"), g("undoYes", "paint")),
       ("ap-row-out", 3, "Дополнительные поступления 1 900 AED", ["Запись отменена"], "", True))
    eq("вписанное числом: в вопросе «Вписан руками», уходит пустое поле дня",
       (g("undoManual", "asked"), g("undoManual", "sent", 0), g("undoManual", "sent", 1),
        {k: (g("undoManual", "sent", 2) or {"value": "нет"}).get(k) for k in ("day", "field", "value")}),
       ("Вписан руками · 700 AED от 21 сентября уйдёт из РП+.", "POST", "book/day", {"day": МЕС + "-21", "field": "extra_rp", "value": None}))
    eq("строк две, итог 1 200", (g("undoManual", "rows"), g("undoManual", "head")), (2, "Дополнительные поступления 1 200 AED"))
    eq("запись до начала учёта: в вопросе сказано, что в РП+ она не входит; уходит DELETE",
       (g("undoOff", "asked"), g("undoOff", "sent", 0), (g("undoOff", "sent", 2) or {}).get("id"), g("undoOff", "rows")),
       ("Приход в фонд · 270 AED от 5 сентября — до начала учёта, в РП+ не входит.", "DELETE", "до-старта", 1))
    eq("вписанное числом в день до начала учёта — без крестика (сервер такой день не меняет), запись того же дня — с крестиком",
       [(t.split(" ")[0], кнопка, отступ) for t, кнопка, отступ in (g("offManual") or [])], [("Вписан", False, True), ("Приход", True, False)])
    eq("записи уже нет: «Записи уже нет», книга перечитана, замок снят", (g("undoGone", "toast"), g("undoGone", "loads"), g("undoGone", "busy")), (["Записи уже нет"], 1, ""))

    print("клавиатура и карточка крипты")
    eq("клавиатура ушла: высота таббара перемеряется через 160 мс; фокус ещё в поле — нет",
       (g("kb", "whileKb"), g("kb", "after"), g("kb", "ms")), (0, 1, [160, 160]))
    eq("в строке-отказе карточки крипты числа с неразрывными пробелами", g("nbsp"), [True, True, True])


def _путь(r, path):
    for k in path:
        if isinstance(r, dict): r = r.get(k)
        elif isinstance(r, list) and isinstance(k, int) and k < len(r): r = r[k]
        else: return None
    return r


def main():
    данные = asyncio.run(сервер())
    страница(данные)
    print()
    if FAIL:
        print(f"ПРОВАЛЕНО: {len(FAIL)}")
        for f in FAIL: print("  ·", f)
        sys.exit(1)
    print("ВСЁ СОШЛОСЬ")


if __name__ == "__main__":
    main()
