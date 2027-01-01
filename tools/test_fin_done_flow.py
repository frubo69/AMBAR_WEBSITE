"""Перевод между счетами, «Выдать / Перевести из ЧП», расход «РП−» и возврат
депозита: кнопка ведёт по шагам, после записи на месте формы — итог с отменой,
из историй запись отменяется вопросом, который её называет (владелец, 11 дек
2026: «сделай такие же анимации и исправление логики записи расхода в переводе
между счетами и чп- и везде где мы вот так заполняем / и не записать а внести
расход»; образец — «Доп. РП+», tools/test_rp_extra_flow.py).

До правки: «Перевести» / «Выдать» / «Записать» писали запись с первого нажатия,
после неё оставалась пустая форма (у ЧП — выкидывало на «ЧП») и строка снизу на
полторы секунды; отменить можно было только из истории, где вопрос «Убрать
запись?» запись не называл, а после удаления экран молчал; набранное в форме
статьи стирала любая перерисовка страницы.

Что проверяется:

  А. Сервер, настоящие ручки на базе в памяти (сервер не менялся — здесь
     закреплено то, на что опирается страница): перевод, «забрали из ЧП», расход
     по статье, депозит и его возврат отдают id записи и книгу; DELETE по id
     возвращает всё как было; перевод больше остатка — 409 not_enough, и force
     этого не снимает (27 дек 2026); депозит, у которого есть возврат, убрать нельзя — 409 dep_used.
  Б. Страница, настоящие функции из owner/index.html, исполненные в node, на
     ответах сервера из пункта А, с нажатиями и вводом:
       · перевод — шаг «Далее → Перевести», «Перевожу…», одна запись на двойное
         нажатие, итог «Переведено», «Отменить перевод» возвращает форму с
         набранным, «Готово» ведёт туда, откуда пришли, фоновая перерисовка не
         трогает ни форму с курсором, ни итог;
       · «Выдать из ЧП» и «Перевести из ЧП» — то же, шаги по «Кому» и «За что»;
       · статья «РП−» — «Внести расход» / «Вношу…», обязательные поля («Кому»,
         маршрут, «За что» у «Что-то ещё») кнопка обходит сама, билет
         заполняется сверху вниз («Далее» ведёт по «Кому», «Откуда», «Куда» и
         без суммы, потом ставит курсор в сумму), итог «Расход внесён»,
         «Отменить расход», набранное переживает перерисовку и поход в
         «Историю»; с фишкой — «Внести депозит» и «Депозит внесён»;
       · возврат депозита — «Далее → Вернуть в РП», итог «Возвращено в РП»,
         «Отменить возврат» раскрывает возврат с набранным;
       · отмена из историй — вопрос называет запись, строка уходит, снизу
         сказано, что отменено; отказ сервера сказан словами.

На прежней странице пункт Б падает целиком: общего итога (fdOpen) и шагов
(fbMoveGo, fbLineGo, fbDepRetGo, fbNpNext) на ней нет.

    python3 tools/test_fin_done_flow.py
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


def _стопки(book):
    s = book.get("safe") or {}
    return [s.get("b"), s.get("rp"), s.get("np")]


def _статья(book, lid):
    l = next((x for x in (book.get("budget") or {}).get("lines") or [] if x["id"] == lid), {})
    return [l.get("fact"), l.get("left")]


async def сервер():
    print("── А. сервер ──────────────────────────────────────────────────")
    db, fr = await FF._сервер_готовь()
    import owner_auth
    owner_auth.install_alerter(None)
    СЕГ, МЕС, зови = FF.СЕГОДНЯ, FF.МЕС, FF._зови                     # 2026-09-24, 2026-09
    for имя, группа in (("Хозтовары", ""), ("Что-то ещё", ""), ("Билеты", ""), ("Аренда машины", "car")):
        код, отв = await зови(fr.handle_budget_set, "POST", {"month": МЕС, "name": имя, "plan": 3000, "group": группа, "as": "Т"})
        if код != 200: eq(f"статья «{имя}» заведена", код, 200)
    код, книга = await зови(fr.handle_book, "GET", None)
    линии = {l["name"]: l["id"] for l in книга["budget"]["lines"]}
    eq("четыре статьи месяца заведены", sorted(линии), ["Аренда машины", "Билеты", "Хозтовары", "Что-то ещё"])
    код, старт = await зови(fr.handle_entry_add, "POST", {"day": СЕГ, "book": "in", "amount": 5000, "comment": "Старт", "as": "Т"})
    eq("в РП лежит 5 000", (код, _стопки(старт["book"])), (200, [0, 5000, 0]))
    книга0 = старт["book"]

    # перевод РП → ЧП
    тело = {"day": СЕГ, "book": "mv", "amount": 500, "comment": "На зарплаты", "from": "rp", "to": "np", "as": "Т"}
    код, mv = await зови(fr.handle_entry_add, "POST", тело)
    eq("перевод: 200, id и книга в ответе, 500 переехало из РП в ЧП", (код, bool(mv.get("id")), _стопки(mv.get("book", {}))), (200, True, [0, 4500, 500]))
    eq("перевод лежит в книге дня со счетами и id", [(m["id"], m["from"], m["to"], m["amount"]) for m in _день(mv["book"], СЕГ).get("moves") or []],
       [(mv["id"], "rp", "np", 500)])
    код, много = await зови(fr.handle_entry_add, "POST", {**тело, "amount": 99999})
    eq("перевод больше остатка — 409 not_enough с остатком счёта", (код, много.get("error"), много.get("have"), много.get("from")), (409, "not_enough", 4500, "rp"))
    код, mv_del = await зови(fr.handle_entry_del, "DELETE", {"id": mv["id"], "as": "Т"})
    eq("DELETE перевода по id: 200, стопки как были", (код, _стопки(mv_del.get("book", {})), _день(mv_del["book"], СЕГ).get("moves")), (200, [0, 5000, 0], []))
    код, отв = await зови(fr.handle_entry_del, "DELETE", {"id": mv["id"], "as": "Т"})
    eq("повторный DELETE — 404 not_found", (код, отв.get("error")), (404, "not_found"))
    код, сила = await зови(fr.handle_entry_add, "POST", {**тело, "amount": 6000, "force": True})
    eq("с force — тот же отказ, ничего не записано (27 дек 2026: «никаких минусов»)",
       (код, сила.get("error"), сила.get("have"), _стопки(await fr.build(МЕС)), len(await db.fin_entries_get(МЕС + "-01", МЕС + "-30"))), (409, "not_enough", 5000, [0, 5000, 0], 1))

    # чтобы в ЧП было что брать
    код, mv2 = await зови(fr.handle_entry_add, "POST", тело)
    книга1 = mv2["book"]
    код, np_ = await зови(fr.handle_entry_add, "POST", {"day": СЕГ, "book": "np", "amount": 300, "comment": "Личное", "who": "Тест Тестов", "line": "", "as": "Т"})
    eq("забрали из ЧП: 200, id, в ЧП 200", (код, bool(np_.get("id")), _стопки(np_.get("book", {}))), (200, True, [0, 4500, 200]))
    код, np_del = await зови(fr.handle_entry_del, "DELETE", {"id": np_["id"], "as": "Т"})
    eq("DELETE «забрали»: 200, в ЧП снова 500", (код, _стопки(np_del.get("book", {}))), (200, [0, 4500, 500]))
    код, np_mv = await зови(fr.handle_entry_add, "POST", {**тело, "amount": 200, "comment": "", "from": "np", "to": "rp"})
    eq("перевод из ЧП в РП: 200, id", (код, bool(np_mv.get("id")), _стопки(np_mv.get("book", {}))), (200, True, [0, 4700, 300]))
    код, np_mv_del = await зови(fr.handle_entry_del, "DELETE", {"id": np_mv["id"], "as": "Т"})

    # расход по статье
    код, rp = await зови(fr.handle_entry_add, "POST", {"day": СЕГ, "book": "rp", "amount": 250, "comment": "Губки", "who": "", "line": линии["Хозтовары"], "as": "Т"})
    eq("расход: 200, id, по статье 250 из 3 000", (код, bool(rp.get("id")), _статья(rp.get("book", {}), линии["Хозтовары"]), _стопки(rp.get("book", {}))),
       (200, True, [250, 2750], [0, 4250, 500]))
    код, rp_del = await зови(fr.handle_entry_del, "DELETE", {"id": rp["id"], "as": "Т"})
    eq("DELETE расхода: 200, статья и РП как были", (код, _статья(rp_del.get("book", {}), линии["Хозтовары"]), _стопки(rp_del.get("book", {}))), (200, [0, 3000], [0, 4500, 500]))
    код, tk = await зови(fr.handle_entry_add, "POST", {"day": СЕГ, "book": "rp", "amount": 900, "comment": "", "who": "Тест Тестов", "line": линии["Билеты"],
                                                      "route_from": "Дубай", "route_to": "Ташкент", "as": "Т"})
    e = next((x for x in _день(tk.get("book", {}), СЕГ).get("expenses") or [] if x["id"] == tk.get("id")), {})
    eq("билет: кому и маршрут легли в запись", (код, e.get("who"), e.get("route_from"), e.get("route_to")), (200, "Тест Тестов", "Дубай", "Ташкент"))
    код, tk_del = await зови(fr.handle_entry_del, "DELETE", {"id": tk["id"], "as": "Т"})

    # депозит и его возврат
    код, dep = await зови(fr.handle_entry_add, "POST", {"day": СЕГ, "book": "rp", "amount": 2000, "comment": "", "who": "", "line": линии["Аренда машины"], "deposit": True, "as": "Т"})
    d0 = (dep.get("book", {}).get("deposits") or [{}])[0]
    eq("депозит: 200, лежит у контрагента открытым", (код, d0.get("id") == dep.get("id"), d0.get("left"), d0.get("open")), (200, True, 2000, True))
    код, ret = await зови(fr.handle_entry_add, "POST", {"day": СЕГ, "book": "in", "amount": 1850, "src": "deposit", "dep_of": dep["id"], "lost": 150,
                                                       "comment": "Возврат депозита", "as": "Т"})
    d1 = (ret.get("book", {}).get("deposits") or [{}])[0]
    eq("возврат: 200, id, депозит закрыт — вернули 1 850, удержали 150", (код, bool(ret.get("id")), d1.get("back"), d1.get("lost"), d1.get("left"), d1.get("open")),
       (200, True, 1850, 150, 0, False))
    код, отв = await зови(fr.handle_entry_del, "DELETE", {"id": dep["id"], "as": "Т"})
    eq("депозит с возвратом убрать нельзя — 409 dep_used", (код, отв.get("error")), (409, "dep_used"))
    код, ret_del = await зови(fr.handle_entry_del, "DELETE", {"id": ret["id"], "as": "Т"})
    d2 = (ret_del.get("book", {}).get("deposits") or [{}])[0]
    eq("DELETE возврата: 200, депозит снова лежит целиком", (код, d2.get("left"), d2.get("open"), d2.get("back")), (200, 2000, True, 0))
    книга_деп = ret_del["book"]
    код, dep_del = await зови(fr.handle_entry_del, "DELETE", {"id": dep["id"], "as": "Т"})
    eq("теперь и сам депозит убирается", (код, dep_del.get("book", {}).get("deposits")), (200, []))
    return {"month": МЕС, "today": СЕГ, "lines": линии, "book0": книга0, "book1": книга1, "mv": mv, "mv_del": mv_del, "np": np_, "np_del": np_del,
            "np_mv": np_mv, "np_mv_del": np_mv_del, "rp": rp, "rp_del": rp_del, "tk": tk, "tk_del": tk_del, "dep": dep, "dep_book": книга_деп,
            "ret": ret, "ret_del": ret_del, "dep_id": dep["id"]}


def _fn(src, head):
    """Функция целиком: от заголовка до первой «}» в начале строки."""
    m = re.search(r"^" + re.escape(head) + r".*?\n\}\n", src, re.S | re.M)
    return m.group(0) if m else None


def _line(src, head):
    """Функция или константа в одну строку."""
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


def _const(src, head):
    """Константа в несколько строк: до «;» в конце строки."""
    m = re.search(r"^" + re.escape(head) + r".*?;\n", src, re.S | re.M)
    return m.group(0) if m else None


УЗЕЛ = r"""
const F = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const RealDate = Date;
let NOW = new RealDate(F.today + 'T18:00:00+04:00').getTime();
Date = class extends RealDate { constructor(...a){ if(a.length) super(...a); else super(NOW); } static now(){ return NOW; } };
const TIMERS = [], TOAST = [], SENT = [], ASKED = [], FOCUS = [], MOUNTS = [], PAINTS = [], NAV = [], TEXT = {}, ANSWERS = [], SHOWN = [];
const setTimeout = (f, ms) => { TIMERS.push(ms); f(); return 0; };
const tick = () => new Promise(r => setImmediate(r));
let ACTIVE = null, ASK = true, PAINT = 0, BLURS = 0, LOADS = 0, DOCK = '', DOCKCLS = '', ACC_BACK = null, ACC_VIEW = 'finrp', PAY = 'cash', KB = false;
const EL = {}, ALL = {scroll: [], foot: []};
const unesc = s => String(s).replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
const strip = h => String(h).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
function run(el, code, event){ return (function(){ return eval(code); }).call(el); }
function mk(tag, attrs, text, where){
  const el = {id: attrs.id || '', tagName: tag.toUpperCase(), attrs, _where: where, hidden: 'hidden' in attrs, disabled: 'disabled' in attrs,
    value: tag === 'textarea' ? unesc(text || '') : attrs.value !== undefined ? unesc(attrs.value) : '',
    type: attrs.type || '', checked: 'checked' in attrs, textContent: tag === 'textarea' ? '' : (text || ''), dataset: {}, parentElement: null,
    _cls: new Set(String(attrs.class || '').split(/\s+/).filter(Boolean))};
  Object.keys(attrs).forEach(k => { if(k.startsWith('data-')) el.dataset[k.slice(5).replace(/-(\w)/g, (_, c) => c.toUpperCase())] = unesc(attrs[k]); });
  el.classList = {add: c => el._cls.add(c), remove: c => el._cls.delete(c), contains: c => el._cls.has(c), toggle: (c, on) => { on ? el._cls.add(c) : el._cls.delete(c); }};
  el.focus = () => { ACTIVE = el; FOCUS.push(el.id); if(attrs.onfocus) run(el, attrs.onfocus); };
  el.blur = () => { if(ACTIVE === el) ACTIVE = null; BLURS++; };
  el.select = () => {}; el.setSelectionRange = () => {};
  el.scrollIntoView = o => { SHOWN.push([[...el._cls].join(' '), (o || {}).block || '']); };
  el.closest = () => el._row || null;
  el.contains = a => !!a && a._where === where;
  el.querySelector = () => null; el.hasAttribute = k => k in attrs; el.setAttribute = (k, v) => { attrs[k] = String(v); };
  Object.defineProperty(el, 'innerHTML', {get(){ return el._html || ''; }, set(v){ el._html = v; el.textContent = strip(v); }});
  return el;
}
const tags = html => { const out = [], re = /<([a-z0-9]+)\b([^>]*)>/g; let m;
  while((m = re.exec(html))){ const attrs = {}; m[2].replace(/([\w-]+)(?:="([^"]*)")?/g, (_, k, v) => { attrs[k] = v === undefined ? '' : v; return ''; });
    const rest = html.slice(re.lastIndex), tag = m[1];
    const text = tag === 'button' ? strip(rest.slice(0, rest.indexOf('</button>'))) : tag === 'textarea' ? rest.slice(0, rest.indexOf('</textarea>')) : '';
    out.push({tag, attrs, text}); }
  return out; };
function parse(html, where){
  Object.keys(EL).forEach(k => { if(EL[k]._where === where) delete EL[k]; });
  ALL[where] = tags(html || '').map(t => mk(t.tag, t.attrs, t.text, where));
  ALL[where].forEach(el => { if(el.id) EL[el.id] = el; });
  if(ACTIVE && ACTIVE._where === where && EL[ACTIVE.id] !== ACTIVE) ACTIVE = null;      // поле с курсором ушло со страницы
}
EL.fbPayBody = mk('main', {id: 'fbPayBody'}, '', 'root'); EL.fbPayBody.contains = a => !!a && a._where === 'scroll';
EL.rpScroll = mk('div', {id: 'rpScroll'}, '', 'root'); EL.rpScroll.scrollTop = 77;
const document = {getElementById: id => EL[id] || null, body: {}, contains: () => true,
  // «#fbPayBody .класс» и «#apScroll .класс», с хвостом « > span» — первый span после него (подпись суммы)
  querySelector: sel => { const m = String(sel).match(/^#(?:fbPayBody|apScroll) \.([\w-]+)( > span)?$/), i = m ? ALL.scroll.findIndex(e => e._cls.has(m[1])) : -1;
    return i < 0 ? null : m[2] ? (ALL.scroll.slice(i + 1).find(e => e.tagName === 'SPAN') || null) : ALL.scroll[i]; },
  querySelectorAll: sel => /name="fbNpTo"/.test(sel) ? ALL.scroll.filter(e => e.attrs.name === 'fbNpTo') : [],
  get activeElement(){ return ACTIVE || document.body; }, documentElement: {classList: {contains: c => c === 'kb' && KB}}};
// оболочки: «РП−» (лента и док) и страницы «Сейфа» (лента и подвал) — куда страница кладёт разметку
const rpoDock = (html, cls) => { DOCK = html || ''; DOCKCLS = cls || ''; parse(DOCK, 'foot'); };
const rpoMount = (page, key, content, dock, cls) => { MOUNTS.push({page, key, html: content, back: !!RPO.back, sh: 'rp'}); parse(content, 'scroll'); rpoDock(dock, cls); };
const rpoPaint = (content, dock, cls) => { PAINTS.push({html: content, sh: 'rp'}); parse(content, 'scroll'); rpoDock(dock, cls); };
const apFoot = html => { DOCK = html || ''; DOCKCLS = 'ap'; parse(DOCK, 'foot'); };
const apMount = (html, foot) => { MOUNTS.push({html, sh: 'ap'}); PAINTS.push({html, sh: 'ap'}); parse(html, 'scroll'); apFoot(foot || ''); };
const page = () => (PAINTS.length || MOUNTS.length) ? strip(ALLHTML()) : '';
let LASTHTML = '';
const ALLHTML = () => LASTHTML;
{ const wrap = f => (...a) => { const r = f(...a); return r; }; }
const B = id => EL[id] ? [EL[id].textContent, EL[id].disabled] : null;
const dock = () => ALL.foot.filter(e => e.tagName === 'BUTTON').map(e => e.textContent);
const click = id => { const el = EL[id]; if(!el) return 'нет кнопки ' + id; if(el.disabled) return 'заперта'; return run(el, el.attrs.onclick); };
const pressText = t => { const el = ALL.scroll.concat(ALL.foot).find(e => e.tagName === 'BUTTON' && e.textContent === t); if(!el) return 'нет кнопки «' + t + '»'; if(el.disabled) return 'заперта'; return run(el, el.attrs.onclick); };
const type = (id, v) => { const el = EL[id]; if(ACTIVE !== el) el.focus(); el.value = v; if(el.attrs.oninput) run(el, el.attrs.oninput); };
const enter = id => { const el = EL[id]; let prevented = false; const r = run(el, el.attrs.onkeydown, {key: 'Enter', preventDefault(){ prevented = true; }}); return [prevented, r]; };
const text = () => strip(ALL.scroll.length ? SCROLLHTML : '');
let SCROLLHTML = '';
{ const p0 = parse; parse = undefined; }
"""

# Вторая половина обвязки: parse нельзя переопределить (function-объявление), поэтому разметку ленты
# запоминаем в самих оболочках — отдельной вставкой ниже, после кусков страницы.
УЗЕЛ = УЗЕЛ.replace("{ const p0 = parse; parse = undefined; }\n", "").replace("{ const wrap = f => (...a) => { const r = f(...a); return r; }; }\n", "") \
    .replace("const page = () => (PAINTS.length || MOUNTS.length) ? strip(ALLHTML()) : '';\nlet LASTHTML = '';\nconst ALLHTML = () => LASTHTML;\n", "") \
    .replace("const text = () => strip(ALL.scroll.length ? SCROLLHTML : '');\nlet SCROLLHTML = '';\n", "let SCROLLHTML = '';\nconst text = () => strip(SCROLLHTML);\n") \
    .replace("parse(content, 'scroll'); rpoDock(dock, cls); };\nconst rpoPaint", "SCROLLHTML = content; parse(content, 'scroll'); rpoDock(dock, cls); };\nconst rpoPaint") \
    .replace("PAINTS.push({html: content, sh: 'rp'}); parse(content, 'scroll');", "PAINTS.push({html: content, sh: 'rp'}); SCROLLHTML = content; parse(content, 'scroll');") \
    .replace("PAINTS.push({html, sh: 'ap'}); parse(html, 'scroll');", "PAINTS.push({html, sh: 'ap'}); SCROLLHTML = html; parse(html, 'scroll');")

УЗЕЛ += r"""
// прочее окружение страницы
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}};
const luc = n => '<svg data-i="' + n + '"></svg>';
const rpoMonth = m => '<i>месяц ' + m + '</i>', rpoStat = (l, k, v) => '<i>' + l + ' ' + v + '</i>', rpoSummary = a => '<i>' + a.join('') + '</i>';
const rpoMoney = v => '<i>' + v + '</i>', rpoWide = t => '<i>' + t + '</i>';
const fbMonthT = m => 'Месяц ' + m, fbActSet = () => {}, _setText = (id, t) => { TEXT[id] = t; }, fbAtT = () => 'ЧЧ:ММ', fbMonthNow = () => F.month;
const accFinRP = () => { NAV.push('rp'); }, accFinNP = async () => { NAV.push('np'); }, fbRpOutPage = () => { NAV.push('rpout'); };
const fbWhoPage = id => { NAV.push('who'); }, fbFuelCars = id => { NAV.push('cars'); }, fbSecPage = s => { NAV.push('sec'); };
const nbsp = x => typeof x === 'string' ? x.replace(/\u00a0/g, ' ') : x;     // неразрывный пробел в числах — обычным
const _meName = () => 'Тест', _toast = t => { TOAST.push(nbsp(t)); }, closePinPop = () => {}, fbSelClose = () => false;
const askDialog = async (...a) => { ASKED.push(a.map(nbsp)); return ASK; }, fbAskDay = async () => true, fbAskPay = async () => PAY;
const askChoice = async (...a) => { ASKED.push(a.map(nbsp)); return ASK ? 'ok' : null; };   // «Это он / Это другой» (16 дек 2026)
const accDay = () => F.today, fbShotMark = () => {}, fbBudRepaint = () => {}, fbCrHint = () => {};
const fbRpDayHtml = () => '', fbRpDayBind = () => {}, fbRpDay = () => F.today, fbRpOutDayFit = () => {}, fbHistHtml = () => '<i>история</i>';
const fbHistPaint = () => {}, fbRentPayPaint = () => {}, fbSalPayPaint = () => {}, fbSecPaint = () => {}, fbRpInPaint = () => {}, fbRpOutPaint = () => {},
      fbWhoPaint = () => {}, fbBLoanPaint = () => {}, fbDepPaint = () => {};
const RPO = {busy: false, back: false};
const FB = {month: F.month, months: {[F.month]: F.book0}, inSrc: '', rpPage: null, mv: null};
const fbBook = m => FB.months[m] || null;
const fbApply = book => { FB.months[book.month] = book; }, fbPaint = () => { PAINT++; }, fbLoad = async () => { LOADS++; };
const ownerApi = {ownerFetch: async (url, o) => { SENT.push([o.method, url.split('/').slice(-2).join('/'), o.body]); const a = ANSWERS.shift() || {};
  if(a.wait) await a.wait; if(a.fail){ const e = new Error('http'); e.payload = a.fail; throw e; } return a.res || {}; }};
/*КУСКИ*/
const out = {};
(async () => {
  const card = () => EL.fdCard ? (EL.fdCard.attrs.role + '/' + EL.fdCard.attrs['aria-live']) : null;
  let n, release, p1, p2;
  // ═══ перевод между счетами ═══
  fbMovePage(accFinRP);
  out.mv_open = {title: TEXT.accTitle, btn: B('fbMvGo'), cls: DOCKCLS, own: 'data-kb-own' in EL['fbAmt-mv'].attrs,
                 hint: [EL['fbAmt-mv'].attrs.enterkeyhint, EL['fbCmt-mv'].attrs.enterkeyhint], keep: 'onpointerdown' in EL.fbMvGo.attrs, back: ACC_BACK === accFinRP};
  out.mv_noAmount = [await fbMoveGo(), SENT.length, TOAST.slice()]; TOAST.length = 0;
  type('fbAmt-mv', '500'); out.mv_typed = B('fbMvGo');
  await click('fbMvGo');
  out.mv_next = {focus: ACTIVE && ACTIVE.id, sent: SENT.length, btn: B('fbMvGo'), card: !!EL.fdCard};
  n = PAINTS.length; fbPagePaint(); out.mv_bg = {paints: PAINTS.length - n, amt: EL['fbAmt-mv'].value, focus: ACTIVE && ACTIVE.id};
  fbMoveSwap(); out.mv_swap = {dir: [FB.mv.from, FB.mv.to], amt: EL['fbAmt-mv'].value, focus: ACTIVE && ACTIVE.id, btn: B('fbMvGo'), lack: !!fbMoveLack()}; fbMoveSwap(); out.mv_swap.back = [B('fbMvGo'), !!fbMoveLack()];
  type('fbCmt-mv', 'На зарплаты');
  ANSWERS.push({wait: new Promise(r => { release = r; }), res: F.mv});
  p1 = click('fbMvGo'); p2 = click('fbMvGo'); await tick();
  out.mv_busy = {btn: B('fbMvGo'), sent: SENT.length, second: await p2};
  release(); await p1; await tick();
  out.mv_sent = SENT[0];
  out.mv_done = {card: card(), text: text(), dock: dock(), cls: DOCKCLS, form: !!EL['fbAmt-mv'], toast: TOAST.slice(), back: ACC_BACK === fdLeave,
                 blurred: BLURS > 0, busy: !!FB.mvBusy, nav: NAV.slice(), top: EL.rpScroll.scrollTop, id: FD.x && FD.x.id === F.mv.id,
                 live: /data-f="safe\.rp"/.test(SCROLLHTML) && /data-f="safe\.np"/.test(SCROLLHTML)};
  n = PAINTS.length; fbPagePaint(); out.mv_doneBg = PAINTS.length - n;
  click('fdOkB'); await click('fdUndoB'); out.mv_deaf = {on: !!FD.x, sent: SENT.length, nav: NAV.length};
  NOW += 500;
  ANSWERS.push({wait: new Promise(r => { release = r; }), res: F.mv_del}); p1 = click('fdUndoB'); await tick();
  out.mv_undoBusy = {undo: B('fdUndoB'), ok: B('fdOkB'), second: click('fdUndoB'), okClick: click('fdOkB')};
  release(); await p1; await tick();
  out.mv_undo = {sent: SENT[1], on: !!FD.x, vals: [(EL['fbAmt-mv'] || {}).value, (EL['fbCmt-mv'] || {}).value], btn: B('fbMvGo'), toast: TOAST.slice(),
                 back: ACC_BACK === accFinRP, cls: DOCKCLS, rp: FB.months[F.month].safe.rp}; TOAST.length = 0;
  ANSWERS.push({res: F.mv}); await click('fbMvGo'); NOW += 500; out.mv_okBefore = {card: !!EL.fdCard, nav: NAV.length}; click('fdOkB');
  out.mv_ok = {nav: NAV.slice(), on: !!FD.x, kept: [FB.mv.amt, FB.mv.cmt], back: ACC_BACK};
  // стрелка шапки на странице итога — то же, что «Готово»
  NAV.length = 0; SENT.length = 0; fbMovePage(accFinRP); type('fbAmt-mv', '50'); type('fbCmt-mv', 'ещё'); ANSWERS.push({res: F.mv}); await click('fbMvGo');
  { const f = ACC_BACK; ACC_BACK = null; f(); } out.mv_arrow = {nav: NAV.slice(), on: !!FD.x};
  // Enter: в сумме — к комментарию, в комментарии — перевод
  NAV.length = 0; SENT.length = 0; fbMovePage(accFinRP); type('fbAmt-mv', '75');
  const e1 = enter('fbAmt-mv'); out.mv_enter1 = [ACTIVE && ACTIVE.id, SENT.length, e1[0], B('fbMvGo')];
  ANSWERS.push({res: F.mv}); const e2 = enter('fbCmt-mv'); await e2[1]; await tick();
  out.mv_enter2 = {sent: SENT.map(s => [s[0], s[2].amount, s[2].comment, s[2].from, s[2].to]), card: !!EL.fdCard, text: text()};
  // на счёте столько нет: подпись суммы становится отказом, кнопка заперта, на сервер ничего не уходит (27 дек 2026)
  const cap = sel => { const c = document.querySelector(sel); return c && [nbsp(c.textContent), c.classList.contains('fb-lack')]; }, MVCAP = '#fbPayBody .rp-transfer-amount > span', NPCAP = '#apScroll .ap-amount-field > span';
  SENT.length = 0; ASKED.length = 0; TOAST.length = 0; fbMovePage(accFinRP); type('fbAmt-mv', '4500'); out.mv_full = {cap: cap(MVCAP), btn: B('fbMvGo')};
  type('fbAmt-mv', '4501'); const lk = {cap: cap(MVCAP), btn: B('fbMvGo'), bad: EL['fbAmt-mv'].attrs['aria-invalid'], click: click('fbMvGo')};
  const el1 = enter('fbAmt-mv'), lf1 = ACTIVE && ACTIVE.id; await fbMoveGo(); out.mv_lack = {...lk, enter: [el1[0], lf1], focus: ACTIVE && ACTIVE.id, sent: SENT.length, asked: ASKED.length, toast: TOAST.slice()};
  type('fbAmt-mv', '4500'); out.mv_lackBack = {cap: cap(MVCAP), btn: B('fbMvGo'), bad: EL['fbAmt-mv'].attrs['aria-invalid']};
  // у сервера денег уже меньше, чем в книге на экране: отказ словами, без вопроса «всё равно», форма цела, книга перечитана
  type('fbCmt-mv', 'много'); const ld1 = LOADS;
  ANSWERS.push({fail: {error: 'not_enough', from: 'rp', from_t: 'РП', have: 1200, day: F.today}}); await click('fbMvGo');
  out.mv_stale = {asked: ASKED.length, sent: SENT.map(s => 'force' in s[2]), card: !!EL.fdCard, vals: [EL['fbAmt-mv'].value, EL['fbCmt-mv'].value], btn: B('fbMvGo'), busy: !!FB.mvBusy,
                  toast: TOAST.slice(), loads: LOADS - ld1}; TOAST.length = 0;
  // сервер отказал
  SENT.length = 0; TOAST.length = 0; fbMovePage(accFinRP); type('fbAmt-mv', '10'); type('fbCmt-mv', 'проба');
  ANSWERS.push({fail: {error: 'boom'}}); await click('fbMvGo');
  out.mv_fail = {card: !!EL.fdCard, vals: [EL['fbAmt-mv'].value, EL['fbCmt-mv'].value], btn: B('fbMvGo'), toast: TOAST.slice(), busy: !!FB.mvBusy}; TOAST.length = 0;
  // ═══ «История переводов»: отмена называет перевод ═══
  FB.months[F.month] = F.mv.book; FB.mv = null; fbMovePage(accFinRP); fbMvHistPage();
  const rowBtn = (html, sep, i, label) => { const part = html.split(sep)[i + 1] || ''; const t = tags(part).filter(x => x.tag === 'button').find(x => !label || strip(part.slice(part.indexOf('>', part.indexOf(x.attrs.onclick)) + 1).split('</button>')[0]) === label) || {attrs: {}};
    const b = mk('button', t.attrs, '', 'none'); b._row = {classList: {add: c => { b._out = c; }, contains: c => c === 'ap-row' && /class="ap-row"/.test(sep)}}; return b; };
  const hb = rowBtn(SCROLLHTML, '<div class="rp-history-row">', 0);
  out.mvh = {title: TEXT.accTitle, act: hb.attrs.onclick, aria: hb.attrs['aria-label'], word: /aria-label="Отменить перевод"[^>]*>Отменить<\/button>/.test(SCROLLHTML), old: /Убрать/.test(SCROLLHTML)};
  SENT.length = 0; TOAST.length = 0; ASKED.length = 0; ASK = false; await run(hb, hb.attrs.onclick);
  out.mvh_no = {asked: ASKED[0], sent: SENT.length, toast: TOAST.slice()};
  ASK = true; ASKED.length = 0; ANSWERS.push({res: F.mv_del}); n = PAINTS.length; await run(hb, hb.attrs.onclick);
  out.mvh_yes = {sent: SENT[0], out: hb._out, toast: TOAST.slice(), rows: SCROLLHTML.split('<div class="rp-history-row">').length - 1, busy: FB.delBusy, empty: /Переводов пока нет/.test(SCROLLHTML)};
  TOAST.length = 0; SENT.length = 0;
  ANSWERS.push({fail: {error: 'not_found'}}); const l0 = LOADS; await run(hb, hb.attrs.onclick);
  out.mvh_gone = {toast: TOAST.slice(), loads: LOADS - l0, busy: FB.delBusy, dis: hb.disabled}; TOAST.length = 0; SENT.length = 0;
  // ═══ ЧП: «Выдать» ═══
  FB.months[F.month] = F.book1; ACC_VIEW = 'finnp'; NAV.length = 0; FOCUS.length = 0; fbNpAct('take');
  out.np_open = {title: TEXT.accTitle, btn: B('fbNpGo'), focus: FOCUS.slice(-1)[0], own: 'data-kb-own' in EL.fbNpAmt.attrs, keep: 'onpointerdown' in EL.fbNpGo.attrs, back: ACC_BACK === accFinNP};
  type('fbNpAmt', '300'); out.np_typed = B('fbNpGo');
  const np0 = EL.fbNpGo; await click('fbNpGo'); out.np_s1 = {focus: ACTIVE && ACTIVE.id, btn: B('fbNpGo'), sent: SENT.length, same: EL.fbNpGo === np0};
  type('fbNpWho', 'Тест Тестов'); await click('fbNpGo'); out.np_s2 = {focus: ACTIVE && ACTIVE.id, btn: B('fbNpGo'), sent: SENT.length};
  type('fbNpCmt', 'Личное');
  ANSWERS.push({wait: new Promise(r => { release = r; }), res: F.np}); p1 = click('fbNpGo'); p2 = click('fbNpGo'); await tick();
  out.np_busy = {btn: B('fbNpGo'), sent: SENT.length, second: await p2};
  release(); await p1; await tick();
  out.np_done = {card: card(), text: text(), dock: dock(), sent: SENT[0], npAct: !!FB.npAct, nav: NAV.slice(), toast: TOAST.slice(), sub: TEXT.accSub, form: !!EL.fbNpAmt};
  NOW += 500; ANSWERS.push({res: F.np_del}); const f0 = FOCUS.length; await click('fdUndoB');
  out.np_undo = {sent: SENT[1], vals: [EL.fbNpAmt.value, EL.fbNpWho.value, EL.fbNpCmt.value], btn: B('fbNpGo'), toast: TOAST.slice(), focused: FOCUS.length - f0,
                 back: ACC_BACK === accFinNP, title: TEXT.accTitle}; TOAST.length = 0;
  ANSWERS.push({res: F.np}); await click('fbNpGo'); NOW += 500; click('fdOkB');
  out.np_ok = {nav: NAV.slice(), npAct: FB.npAct, bump: FB.npBump > 0, on: !!FD.x};
  // «Кому» и «За что» пусты, в обоих были — отказ словами, ничего не уходит
  SENT.length = 0; TOAST.length = 0; fbNpAct('take'); type('fbNpAmt', '10'); await click('fbNpGo'); await click('fbNpGo'); out.np_emptyBtn = B('fbNpGo'); await click('fbNpGo');
  out.np_empty = {sent: SENT.length, toast: TOAST.slice(), focus: ACTIVE && ACTIVE.id}; TOAST.length = 0;
  // в ЧП столько нет: то же правило на «Выдать» и «Перевести из ЧП» (27 дек 2026); в ЧП 200
  SENT.length = 0; TOAST.length = 0; ASKED.length = 0; fbNpAct('take'); type('fbNpAmt', '200'); out.np_full = {cap: cap(NPCAP), btn: B('fbNpGo')};
  type('fbNpAmt', '201'); const nl = {cap: cap(NPCAP), btn: B('fbNpGo'), bad: EL.fbNpAmt.attrs['aria-invalid'], click: click('fbNpGo')};
  await fbNpActGo(); out.np_lack = {...nl, sent: SENT.length, focus: ACTIVE && ACTIVE.id};
  fbNpAct('mv'); type('fbNpAmt', '201'); out.np_lackMv = {cap: cap(NPCAP), btn: B('fbNpGo')}; type('fbNpAmt', '200'); out.np_lackMv.back = {cap: cap(NPCAP), btn: B('fbNpGo')};
  const ld2 = LOADS; fbNpAct('take'); type('fbNpAmt', '200'); type('fbNpWho', 'Тест Тестов'); type('fbNpCmt', 'Личное');
  ANSWERS.push({fail: {error: 'not_enough', from: 'np', from_t: 'ЧП', have: 50, day: F.today}}); await click('fbNpGo');
  out.np_stale = {asked: ASKED.length, sent: SENT.map(s => 'force' in s[2]), toast: TOAST.slice(), vals: [EL.fbNpAmt.value, EL.fbNpWho.value], card: !!EL.fdCard, loads: LOADS - ld2, btn: B('fbNpGo')}; TOAST.length = 0;
  FB.months[F.month] = F.book1;
  // ═══ ЧП: «Перевести» ═══
  SENT.length = 0; NAV.length = 0; fbNpAct('mv'); type('fbNpAmt', '200'); out.npm_typed = B('fbNpGo');
  await click('fbNpGo'); out.npm_s1 = {focus: ACTIVE && ACTIVE.id, btn: B('fbNpGo')};
  fbNpActTo('b'); out.npm_to = B('fbNpGo'); fbNpActTo('rp');
  ANSWERS.push({res: F.np_mv}); await click('fbNpGo');
  out.npm_done = {text: text(), dock: dock(), sent: SENT[0]};
  NOW += 500; ANSWERS.push({res: F.np_mv_del}); await click('fdUndoB');
  out.npm_undo = {vals: [EL.fbNpAmt.value, EL.fbNpCmt.value], btn: B('fbNpGo'), toast: TOAST.slice(), sent: SENT[1] && [SENT[1][0], SENT[1][2].id === F.np_mv.id]}; TOAST.length = 0;
  // выписка ЧП: крестик отменяет запись и знает её
  FB.months[F.month] = F.np.book; const npList = fbNpList(F.np.book);
  const nb = rowBtn(npList, '<div class="ap-row">', 0);
  ASKED.length = 0; SENT.length = 0; ANSWERS.push({res: F.np_del}); await run(nb, nb.attrs.onclick);
  out.np_list = {act: nb.attrs.onclick, aria: nb.attrs['aria-label'], asked: ASKED[0] && ASKED[0].slice(0, 3), sent: SENT[0] && [SENT[0][0], SENT[0][2].id === F.np.id], out: nb._out, toast: TOAST.slice()};
  TOAST.length = 0; SENT.length = 0; ACC_VIEW = 'finrp';
  // ═══ «РП−»: статья ═══
  FB.months[F.month] = F.book1; NAV.length = 0; PAY = 'cash';
  fbLinePay(F.lines['Хозтовары']);
  out.ln_open = {title: TEXT.accTitle, btn: B('rpSubmit'), own: 'data-kb-own' in EL['fbAmt-rp'].attrs, keep: 'onpointerdown' in EL.rpSubmit.attrs,
                 page: MOUNTS.slice(-1)[0].page, back: ACC_BACK === fbRpOutPage, act: EL.rpSubmit.attrs.onclick};
  out.ln_noAmount = [await fbLineGo(), SENT.length, TOAST.slice()]; TOAST.length = 0;
  type('fbAmt-rp', '250'); out.ln_typed = B('rpSubmit');
  await click('rpSubmit'); out.ln_next = {focus: ACTIVE && ACTIVE.id, sent: SENT.length, btn: B('rpSubmit')};
  n = PAINTS.length; fbPagePaint(); out.ln_bgTyping = {paints: PAINTS.length - n, amt: EL['fbAmt-rp'].value};
  type('fbCmt-rp', 'Губки');
  type('fbAmt-rp', ''); out.ln_cleared = B('rpSubmit'); type('fbAmt-rp', '250');
  ACTIVE = null; n = PAINTS.length; fbPagePaint();                          // книга дочиталась фоном, курсора в форме нет
  out.ln_bg = {paints: PAINTS.length - n, vals: [EL['fbAmt-rp'].value, EL['fbCmt-rp'].value], btn: B('rpSubmit')};
  ANSWERS.push({wait: new Promise(r => { release = r; }), res: F.rp}); p1 = click('rpSubmit'); p2 = click('rpSubmit'); await tick();
  out.ln_busy = {btn: B('rpSubmit'), sent: SENT.length, second: await p2};
  release(); await p1; await tick();
  out.ln_sent = SENT[0];
  out.ln_done = {card: card(), text: text(), dock: dock(), cls: DOCKCLS, form: !!EL['fbAmt-rp'], keep: FB.lkeep, back: ACC_BACK === fdLeave, toast: TOAST.slice(),
                 busy: RPO.busy, sub: TEXT.accSub};
  n = PAINTS.length; fbPagePaint(); out.ln_doneBg = PAINTS.length - n;
  NOW += 500; ANSWERS.push({res: F.rp_del}); await click('fdUndoB');
  out.ln_undo = {sent: SENT[1], vals: [EL['fbAmt-rp'].value, EL['fbCmt-rp'].value], btn: B('rpSubmit'), toast: TOAST.slice(), back: ACC_BACK === fbRpOutPage, on: !!FD.x}; TOAST.length = 0;
  ANSWERS.push({res: F.rp}); await click('rpSubmit'); NOW += 500; click('fdOkB');
  out.ln_ok = {nav: NAV.slice(), on: !!FD.x};
  // «История» статьи и обратно: набранное на месте
  NAV.length = 0; fbLinePay(F.lines['Хозтовары']); type('fbAmt-rp', '77'); type('fbCmt-rp', 'Тряпки'); ACTIVE = null;
  fbHistOpen(F.lines['Хозтовары']); out.ln_hist = {title: TEXT.accTitle, page: MOUNTS.slice(-1)[0].page};
  { const f = ACC_BACK; ACC_BACK = null; f(); }
  out.ln_histBack = {title: TEXT.accTitle, vals: [EL['fbAmt-rp'].value, EL['fbCmt-rp'].value], btn: B('rpSubmit'), back: ACC_BACK === fbRpOutPage};
  // сервер отказал: форма цела, кнопка снова «Внести расход»
  SENT.length = 0; TOAST.length = 0; ANSWERS.push({fail: {error: 'boom'}}); await click('rpSubmit');
  out.ln_fail = {card: !!EL.fdCard, vals: [EL['fbAmt-rp'].value, EL['fbCmt-rp'].value], btn: B('rpSubmit'), toast: TOAST.slice(), busy: RPO.busy}; TOAST.length = 0;
  // билет: «Кому», «Откуда», «Куда» кнопка обходит сама
  SENT.length = 0; NAV.length = 0; fbLinePay(F.lines['Билеты'], '');
  out.tk_open = {fields: ['fbWho-rp', 'fbFrom-rp', 'fbTo-rp'].map(i => !!EL[i]), back: NAV.slice(), btn: B('rpSubmit')};
  type('fbAmt-rp', '900'); out.tk_typed = B('rpSubmit');
  await click('rpSubmit'); const t1 = ACTIVE && ACTIVE.id; await click('rpSubmit'); out.tk_who = {focus: t1, toast: TOAST.slice(), sent: SENT.length}; TOAST.length = 0;
  type('fbWho-rp', 'Тест Тестов'); await click('rpSubmit'); const t2 = ACTIVE && ACTIVE.id; type('fbFrom-rp', 'Дубай'); await click('rpSubmit'); const t3 = ACTIVE && ACTIVE.id;
  type('fbTo-rp', 'Ташкент'); out.tk_beforeCmt = B('rpSubmit'); await click('rpSubmit'); const t4 = ACTIVE && ACTIVE.id; out.tk_steps = [t2, t3, t4, B('rpSubmit'), SENT.length];
  ANSWERS.push({res: F.tk}); await click('rpSubmit');
  out.tk_done = {sent: SENT[0] && {who: SENT[0][2].who, f: SENT[0][2].route_from, t: SENT[0][2].route_to, c: SENT[0][2].comment, amount: SENT[0][2].amount}, text: text()};
  NOW += 500; ANSWERS.push({res: F.tk_del}); await click('fdUndoB');
  out.tk_undo = {vals: ['fbWho-rp', 'fbFrom-rp', 'fbTo-rp', 'fbAmt-rp'].map(i => (EL[i] || {}).value), btn: B('rpSubmit')}; TOAST.length = 0;
  // билет сверху вниз: сумма ещё пуста, а «Далее» ведёт по полям над ней и ставит курсор в сумму
  SENT.length = 0; TOAST.length = 0; ACTIVE = null; fbLinePay(F.lines['Билеты'], '');
  const w0 = B('rpSubmit'); await click('rpSubmit'); const w1 = ACTIVE && ACTIVE.id;
  type('fbWho-rp', 'Тест Тестов'); const w2 = B('rpSubmit'); await click('rpSubmit'); const w3 = ACTIVE && ACTIVE.id;
  type('fbFrom-rp', 'Дубай'); await click('rpSubmit'); const w4 = ACTIVE && ACTIVE.id;
  type('fbTo-rp', 'Ташкент'); const w5 = B('rpSubmit'); await click('rpSubmit'); const w6 = ACTIVE && ACTIVE.id; const w7 = B('rpSubmit');
  out.tk_walk = {open: w0, steps: [w1, w3, w4, w6], mid: [w2, w5], inAmt: w7, toast: TOAST.slice(), sent: SENT.length};
  type('fbAmt-rp', '900'); out.tk_walkAmt = B('rpSubmit'); await click('rpSubmit'); out.tk_walkEnd = [ACTIVE && ACTIVE.id, B('rpSubmit'), SENT.length];
  // курсор ушёл из полей над суммой, сумма пуста — кнопка снова неактивна
  type('fbAmt-rp', ''); EL['fbAmt-rp'].blur(); fbLineStep(); out.tk_walkOut = B('rpSubmit'); TOAST.length = 0;
  // Enter в полях ведёт дальше по форме
  fbLinePay(F.lines['Билеты'], 'Тест Тестов'); const k1 = enter('fbWho-rp'); const kf1 = ACTIVE && ACTIVE.id; type('fbFrom-rp', 'Дубай'); enter('fbFrom-rp'); const kf2 = ACTIVE && ACTIVE.id;
  type('fbTo-rp', 'Ош'); enter('fbTo-rp'); const kf3 = ACTIVE && ACTIVE.id; type('fbAmt-rp', '5'); enter('fbAmt-rp'); const kf4 = ACTIVE && ACTIVE.id;
  out.tk_enter = [k1[0], kf1, kf2, kf3, kf4];
  // «Что-то ещё»: без «За что» расход не уходит
  SENT.length = 0; TOAST.length = 0; fbLinePay(F.lines['Что-то ещё']); type('fbAmt-rp', '40');
  await click('rpSubmit'); const o1 = [ACTIVE && ACTIVE.id, B('rpSubmit')]; await click('rpSubmit');
  out.other = {first: o1, toast: TOAST.slice(), sent: SENT.length, need: EL['fbCmt-rp'].attrs['data-need']}; TOAST.length = 0;
  // депозит: фишка меняет слово кнопки и итога
  SENT.length = 0; fbLinePay(F.lines['Аренда машины']); type('fbAmt-rp', '2000'); type('fbCmt-rp', 'залог');
  const d0 = B('rpSubmit'); const pr = pressText('Депозит'); out.dep_btn = [d0, B('rpSubmit'), pr === undefined];
  ANSWERS.push({res: F.dep}); await click('rpSubmit');
  out.dep_done = {sent: SENT[0] && SENT[0][2].deposit, text: text(), dock: dock()};
  NOW += 500; ANSWERS.push({res: F.dep_book}); await click('fdUndoB');
  out.dep_undo = {toast: TOAST.slice(), dep: FB.dep, btn: B('rpSubmit'), vals: [EL['fbAmt-rp'].value, EL['fbCmt-rp'].value]}; TOAST.length = 0;
  // ═══ возврат депозита ═══
  FB.months[F.month] = F.dep_book; SENT.length = 0; NAV.length = 0; fbLinePay(F.lines['Аренда машины']);
  out.ret_closed = {btn: B('rpSubmit'), take: /fbDepRetToggle\(this\.dataset\.id\)/.test(SCROLLHTML)};
  fbDepRetToggle(F.dep_id);
  out.ret_open = {btn: B('rpRetGo'), amt: EL.fbDepAmt.value, focus: ACTIVE && ACTIVE.id, own: ['fbDepAmt', 'fbDepLost'].map(i => 'data-kb-own' in EL[i].attrs), main: !!EL.rpSubmit};
  await click('rpRetGo'); out.ret_next = {focus: ACTIVE && ACTIVE.id, btn: B('rpRetGo'), sent: SENT.length};
  type('fbDepLost', '150'); type('fbDepAmt', '1850');
  ACTIVE = null; n = PAINTS.length; fbPagePaint(); out.ret_bg = {paints: PAINTS.length - n, vals: [EL.fbDepAmt.value, EL.fbDepLost.value], btn: B('rpRetGo')};
  ANSWERS.push({wait: new Promise(r => { release = r; }), res: F.ret}); p1 = click('rpRetGo'); p2 = click('rpRetGo'); await tick();
  out.ret_busy = {btn: B('rpRetGo'), sent: SENT.length, second: await p2};
  release(); await p1; await tick();
  out.ret_done = {sent: SENT[0], text: text(), dock: dock(), toast: TOAST.slice(), card: card(), ret: FB.depRet};
  NOW += 500; SHOWN.length = 0; ANSWERS.push({res: F.ret_del}); await click('fdUndoB');
  out.ret_undo = {sent: SENT[1] && [SENT[1][0], SENT[1][2].id === F.ret.id], vals: [(EL.fbDepAmt || {}).value, (EL.fbDepLost || {}).value], btn: B('rpRetGo'), toast: TOAST.slice(), ret: FB.depRet === F.dep_id,
                  shown: SHOWN.slice()}; TOAST.length = 0;
  ANSWERS.push({res: F.ret}); await click('rpRetGo'); NOW += 500; click('fdOkB'); out.ret_ok = NAV.slice();
  // закрыли возврат и раскрыли снова — сумма снова вся, что лежит
  FB.months[F.month] = F.dep_book; fbLinePay(F.lines['Аренда машины']); fbDepRetToggle(F.dep_id); type('fbDepAmt', '5'); fbDepRetToggle(F.dep_id); const closed = !EL.fbDepAmt; fbDepRetToggle(F.dep_id);
  out.ret_again = [closed, EL.fbDepAmt.value, B('rpRetGo')];
  // ═══ «История РП−»: отмена называет расход ═══
  FB.months[F.month] = F.rp.book;
  const e = F.rp.book.days.find(d => d.day === F.today).expenses.find(x => x.id === F.rp.id);
  const hr = fbHistRow({...e, day: F.today}); const rb = rowBtn('<x>' + hr, '<x>', 0, 'Отменить');
  ASKED.length = 0; SENT.length = 0; TOAST.length = 0; ANSWERS.push({res: F.rp_del}); await run(rb, rb.attrs.onclick);
  out.hist = {word: />Отменить<\/button>/.test(hr), old: /Убрать/.test(hr), act: rb.attrs.onclick, asked: ASKED[0], sent: SENT[0] && [SENT[0][0], SENT[0][1], SENT[0][2].id === F.rp.id], out: rb._out, toast: TOAST.slice()};
  TOAST.length = 0;
  // вопросы по видам записей и отказ сервера
  FB.months[F.month] = F.ret.book;
  const ask = id => { const q = fbEntryAsk(fbEntryInfo(id)); return [q.t, q.sub, q.ok, q.done].map(nbsp); };
  out.asks = {dep: ask(F.dep_id), ret: ask(F.ret.id), none: ask('нет-такой')};
  ANSWERS.push({fail: {error: 'dep_used'}}); await fbEntryDel(F.dep_id); out.depUsed = TOAST.slice(); TOAST.length = 0;
  ANSWERS.push({fail: {error: 'spent', from: 'rp', from_t: 'РП', have: 1200, day: F.today}}); await fbEntryDel(F.ret.id); out.spent = TOAST.slice(); TOAST.length = 0;
  return out;
})().then(r => console.log(JSON.stringify(r)), e => console.log(JSON.stringify({...out, error: String(e && e.stack || e).slice(0, 900)})));
"""


def страница(данные):
    print("── Б. страница ────────────────────────────────────────────────")
    src = open(PAGE, encoding="utf-8").read()
    части = {
        "escS": _line(src, "function escS(s){"),
        "MONTHS_GEN": (re.search(r"^const MONTHS_GEN = \[.*?\];\n", src, re.S | re.M) or [None])[0],
        "fbFmt": _fn(src, "function fbFmt(n){"),
        "fbFmtN": _line(src, "function fbFmtN(v, dec){"),
        "fmtUsdt": _fn(src, "function fmtUsdt(n){"),
        "fbDayT": _fn(src, "function fbDayT(day){"),
        "fbCrErr": _fn(src, "function fbCrErr(e){"),
        # сколько лежит на счету и отказ «не хватает средств» (27 дек 2026)
        "SHIFT_START_HOUR": _line(src, "const SHIFT_START_HOUR = "),
        "_bizToday": _fn(src, "function _bizToday(){"),
        "_dayIsoFor": _fn(src, "function _dayIsoFor(off){"),
        "fbLow": _fn(src, "function fbLow(b, k, day){"),
        "fbNoCash": _fn(src, "function fbNoCash(p){"),
        "fbCrHave": _fn(src, "function fbCrHave(c, day, pocket){"),
        "fbMoveLack": _fn(src, "function fbMoveLack(){"),
        "fbLackPaint": _fn(src, "function fbLackPaint(cap, inp, lack, name){"),
        "fbNpLack": _fn(src, "function fbNpLack(){"),
        "fbNpRefused": _fn(src, "async function fbNpRefused(e, t){"),
        # запись с вопросами сервера: «уже есть в отчёте кошелька», «в кармане крипты меньше» (16 дек 2026)
        "walAed": _line(src, "function walAed(v){"),
        "fbCrSend": _fn(src, "async function fbCrSend(path, body, method){"),
        "fbAmt / fbTxt": (_line(src, "function fbAmt(id){") or "") + (_line(src, "function fbTxt(id){") or "") or None,
        "fbLineDay": _line(src, "function fbLineDay(b){"),
        # общий итог записи
        "FD": _line(src, "const FD = {x: null};"),
        "fdOn": _line(src, "function fdOn(page){"),
        "fdKeep": _fn(src, "function fdKeep(page){"),
        "fdOpen": _fn(src, "function fdOpen(x){"),
        "fdAed": _line(src, "function fdAed(v, key){"),
        "fdHtml": _fn(src, "function fdHtml(x, b){"),
        "fdFoot": _fn(src, "function fdFoot(x){"),
        "fdPaint": _fn(src, "function fdPaint(){"),
        "fdBusy": _fn(src, "function fdBusy(on){"),
        "fdLeave": _fn(src, "function fdLeave(){"),
        "fdOk": _fn(src, "function fdOk(){"),
        "fdUndo": _fn(src, "async function fdUndo(){"),
        "fdUndone": _fn(src, "function fdUndone(x, book){"),
        # отмена из списка
        "FB_MV_TO": _line(src, "const FB_MV_TO = {"),
        "fbEntryInfo": _fn(src, "function fbEntryInfo(id){"),
        "fbEntryAsk": _fn(src, "function fbEntryAsk(x){"),
        "fbEntryDel": _fn(src, "async function fbEntryDel(id, btn){"),
        # перевод
        "FB_MV_T / FB_MV_I": (_line(src, "const FB_MV_T = {") or "") + (_line(src, "const FB_MV_I = {") or "") or None,
        "fbMovePage": _fn(src, "function fbMovePage(back){"),
        "fbMovePaint": _fn(src, "function fbMovePaint(force){"),
        "fbMoveKeep": _fn(src, "function fbMoveKeep(){"),
        "fbMoveSwap": _fn(src, "function fbMoveSwap(){"),
        "fbMoveCr": _fn(src, "function fbMoveCr(on){"),             # «Наличными | Криптой» (12 дек 2026)
        "fbMoveRows": _fn(src, "function fbMoveRows(b){"),
        "fbMoveHtml": _fn(src, "function fbMoveHtml(b){"),
        "fbMoveDock": _fn(src, "function fbMoveDock(b){"),
        "fbMoveStepOf": _fn(src, "function fbMoveStepOf(){"),
        "fbMoveStep": _fn(src, "function fbMoveStep(){"),
        "fbMoveNext": _fn(src, "function fbMoveNext(){"),
        "fbMoveGo": _fn(src, "async function fbMoveGo(){"),
        "fbMoveDoneRows": _fn(src, "function fbMoveDoneRows(b, x){"),
        "fbMvHistPage": _fn(src, "function fbMvHistPage(){"),
        "fbMvHistPaint": _line(src, "function fbMvHistPaint(){"),
        "fbMvHistHtml": _fn(src, "function fbMvHistHtml(b){"),
        "fbMoveAdd": _fn(src, "async function fbMoveAdd(day){"),
        # ЧП
        "apAmt": _fn(src, "function apAmt(v, o){"),
        "fbNpRows": _fn(src, "function fbNpRows(b){"),
        "fbNpList": _fn(src, "function fbNpList(b){"),
        "fbNpAct": _fn(src, "function fbNpAct(kind, keep){"),
        "fbNpActHtml": _fn(src, "function fbNpActHtml(b, k){"),
        "fbNpActTo": _fn(src, "function fbNpActTo(k){"),
        "fbNpActPay": _fn(src, "function fbNpActPay(k){"),          # «Чем: Наличными | Криптой» (12 дек 2026)
        "fbNpActSub": _fn(src, "function fbNpActSub(){"),
        "fbNpSeen": _line(src, "function fbNpSeen(f){"),
        "fbNpStepOf": _fn(src, "function fbNpStepOf(){"),
        "fbNpNext": _fn(src, "function fbNpNext(){"),
        "fbNpActFoot": _fn(src, "function fbNpActFoot(){"),
        "fbNpActGo": _fn(src, "async function fbNpActGo(){"),
        "fbNpDoneRows": _fn(src, "function fbNpDoneRows(b, x){"),
        "fbNpTransfer": _fn(src, "async function fbNpTransfer(day, amount, comment, to){"),
        # «РП−»: статья, депозиты, история
        "FB_WHO / FB_CITIES": (_line(src, "const FB_WHO = [") or "") + (_const(src, "const FB_CITIES = [") or "") or None,
        "fbIsTicket / fbNeedsWho": (_line(src, "function fbIsTicket(l){") or "") + (_line(src, "function fbNeedsWho(l){") or "") or None,
        "fbIsFuel / fbNeedsCar": (_line(src, "function fbIsFuel(l){") or "") + (_line(src, "function fbNeedsCar(b, l){") or "") or None,
        "fbIsOther": _line(src, "const fbIsOther = l =>"),
        "FB_DEP_GROUPS": _line(src, "const FB_DEP_GROUPS = ["),
        "fbDepT / fbDepFrom": (_line(src, "function fbDepT(l){") or "") + (_line(src, "function fbDepFrom(l){") or "") or None,
        "fbLineDeps": _fn(src, "function fbLineDeps(b, l){"),
        "fbLineBal": _line(src, "function fbLineBal(b, l){"),
        "fbDepChipHtml": _fn(src, "function fbDepChipHtml(b, l){"),
        "fbDepToggle": _fn(src, "function fbDepToggle(btn){"),
        "fbDepUseToggle": _fn(src, "function fbDepUseToggle(btn){"),
        "fbLineDepsHtml": _fn(src, "function fbLineDepsHtml(b, l, day){"),
        "fbDepRetToggle": _fn(src, "function fbDepRetToggle(id){"),
        "fbDepStepOf": _fn(src, "function fbDepStepOf(){"),
        "fbDepStep": _fn(src, "function fbDepStep(){"),
        "fbDepRetGo": _fn(src, "async function fbDepRetGo(id){"),
        "fbDepDoneRows": _fn(src, "function fbDepDoneRows(b, x){"),
        "fbDepReturn": _fn(src, "async function fbDepReturn(id, day){"),
        "fbEntryAdd": _fn(src, "async function fbEntryAdd(book, day){"),
        "rpoBusy": _fn(src, "function rpoBusy(on){"),
        "fbRootBack": _line(src, "function fbRootBack(key, f){"),
        "fbLinePay": _fn(src, "function fbLinePay(id, who, car, st){"),
        "fbPagePaint": _fn(src, "function fbPagePaint(){"),
        "fbLinePayPaint": _fn(src, "function fbLinePayPaint(force){"),
        "fbLineKeep": _fn(src, "function fbLineKeep(){"),
        "fbLineGoT": _line(src, "function fbLineGoT(l){"),
        "fbLineStepOf": _fn(src, "function fbLineStepOf(noAmt){"),
        "FB_LINE_PRE": _line(src, "const FB_LINE_PRE = ["),
        "fbLineWalk": _line(src, "function fbLineWalk(){"),
        "fbLineStep": _fn(src, "function fbLineStep(){"),
        "FB_LINE_NEED": _const(src, "const FB_LINE_NEED = {"),
        "fbLineNext": _fn(src, "function fbLineNext(){"),
        "fbLineGo": _fn(src, "async function fbLineGo(){"),
        "fbLineDoneRows": _fn(src, "function fbLineDoneRows(b, x){"),
        "fbLineRows": _fn(src, "function fbLineRows(b, l){"),
        "fbLineDock": _fn(src, "function fbLineDock(b, l){"),
        "fbLinePayHtml": _fn(src, "function fbLinePayHtml(b, l){"),
        "fbRcpInner": _fn(src, "function fbRcpInner(){"),
        "fbHistOpen": _fn(src, "function fbHistOpen(line, from){"),
        "fbHistRow": _fn(src, "function fbHistRow(e){"),
        "fbDepBtnRp": _fn(src, "function fbDepBtnRp(e){"),
        # чем платили — словами и кнопкой в строке «Истории» (16 дек 2026)
        "fbPayWayT": _fn(src, "function fbPayWayT(e){"),
        "fbPayBtn": _fn(src, "function fbPayBtn(e){"),
    }
    нет = [k for k, v in части.items() if not v]
    eq("нашли в owner/index.html все куски", нет, [])
    док = части.get("fbLineDock") or ""
    eq("кнопка статьи — «Внести расход», слова «Записать» и «Сохраняю…» с неё ушли",
       ("fbLineGoT(l)" in док, "Записать" in док, "Сохраняю" in док + (части.get("rpoBusy") or ""), "'Внести расход'" in (части.get("fbLineGoT") or "")), (True, False, False, True))
    eq("карточка итога одна на обе оболочки: стили знают и страницы «Сейфа», и «РП−»",
       (":is([data-safe-pages],#ambar-rp-design) .ap-done-row{" in src, "#ambar-rp-design .rp-action-dock .ap-done-b{" in src, "#ambar-rp-design .rp-row-out{" in src), (True, True, True))
    eq("сообщение снизу встаёт выше дока страниц «РП−»", "body:has(#accOv.rpo.show #rpDock:not([hidden])) .toast{" in src, True)
    eq("анимации итога — только сдвиг и прозрачность, появление не от нуля",
       (bool(re.search(r"@keyframes ap-done-pop\{from\{opacity:0;transform:scale\(\.9\)\}", src)),
        bool(re.search(r"@keyframes ap-done-rise\{from\{opacity:0;transform:translateY\(6px\)\}", src))), (True, True))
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
            r = {"error": (p.stderr or p.stdout or "узел ничего не ответил")[-900:]}
    eq("страница исполнилась до конца", "куски не найдены — страница не запускалась" if нет else r.get("error", ""), "")
    g = lambda *path: _путь(r, path)                                 # noqa: E731
    МЕС, СЕГ, Л = данные["month"], данные["today"], данные["lines"]

    print("перевод между счетами: шаги")
    eq("страница «Перевод», док в два ряда, стрелка — откуда пришли", (g("mv_open", "title"), g("mv_open", "cls"), g("mv_open", "back")), ("Перевод", "rp-transfer-dock", True))
    eq("без суммы кнопка неактивна; слово на ней — что сделает следующее нажатие", g("mv_open", "btn"), ["Далее", True])
    eq("у суммы своя кнопка над клавиатурой, Enter — «далее» и «готово», кнопка шага не забирает фокус",
       (g("mv_open", "own"), g("mv_open", "hint"), g("mv_open", "keep")), (True, ["next", "done"], True))
    eq("без суммы ничего не уходит: «Нужна сумма»", g("mv_noAmount"), [None, 0, ["Нужна сумма"]])
    eq("сумма набрана — «Далее»", g("mv_typed"), ["Далее", False])
    eq("«Далее»: курсор в комментарии, перевод не сделан", (g("mv_next", "focus"), g("mv_next", "sent"), g("mv_next", "card")), ("fbCmt-mv", 0, False))
    eq("кнопка стала «Перевести РП → ЧП»", g("mv_next", "btn"), ["Перевести РП → ЧП", False])
    eq("фоновая перерисовка форму с курсором не трогает", (g("mv_bg", "paints"), g("mv_bg", "amt"), g("mv_bg", "focus")), (0, "500", "fbCmt-mv"))
    eq("поменяли счета местами: набранное и курсор на месте, на кнопке новое направление",
       (g("mv_swap", "dir"), g("mv_swap", "amt"), g("mv_swap", "focus"), g("mv_swap", "btn", 0)), (["np", "rp"], "500", "fbCmt-mv", "Перевести ЧП → РП"))
    eq("в ЧП пусто — перевести оттуда нельзя, обратно на РП — снова можно", (g("mv_swap", "btn", 1), g("mv_swap", "lack"), g("mv_swap", "back")),
       (True, True, [["Перевести РП → ЧП", False], False]))
    eq("пока сервер не ответил — «Перевожу…», кнопка заперта", g("mv_busy", "btn"), ["Перевожу…", True])
    eq("двойное нажатие — один запрос", (g("mv_busy", "sent"), g("mv_busy", "second")), (1, "заперта"))
    eq("ушло: POST book/entry, перевод сегодняшним днём",
       (g("mv_sent", 0), g("mv_sent", 1), g("mv_sent", 2)),
       ("POST", "book/entry", {"day": СЕГ, "book": "mv", "amount": 500, "comment": "На зарплаты", "from": "rp", "to": "np", "as": "Тест"}))

    print("перевод: итог, отмена, «Готово»")
    текст = g("mv_done", "text") or ""
    eq("на месте формы — итог: «Переведено», сумма, направление, комментарий, день, остатки обоих счетов с сервера",
       [s in текст for s in ("Переведено", "500 AED", "РП → ЧП", "Комментарий На зарплаты", "День 24 сентября, ЧЧ:ММ", "На счёте РП 4 500 AED", "На счёте ЧП 500 AED")], [True] * 7)
    eq("итог объявляется читалке экрана, формы на странице нет, id записи — из ответа", (g("mv_done", "card"), g("mv_done", "form"), g("mv_done", "id")), ("status/polite", False, True))
    eq("в доке две кнопки одного ряда", (g("mv_done", "dock"), g("mv_done", "cls")), (["Отменить перевод", "Готово"], ""))
    eq("остатки в итоге обновляются на месте (data-f), лента поднята к началу", (g("mv_done", "live"), g("mv_done", "top")), (True, 0))
    eq("никуда не выкинуло, лишних сообщений нет, замок снят, фокус с ушедшего поля снят",
       (g("mv_done", "nav"), g("mv_done", "toast"), g("mv_done", "busy"), g("mv_done", "blurred")), ([], [], False, True))
    eq("стрелка шапки на итоге — то же, что «Готово»", g("mv_done", "back"), True)
    eq("итог на экране — фоновая перерисовка его заново не вставляет", g("mv_doneBg"), 0)
    eq("первые 0,45 с кнопки итога глухие", (g("mv_deaf", "on"), g("mv_deaf", "sent"), g("mv_deaf", "nav")), (True, 1, 0))
    eq("пока отмена едет на сервер — «Отменяю…», обе кнопки заперты, второе нажатие не проходит",
       (g("mv_undoBusy", "undo"), g("mv_undoBusy", "ok"), g("mv_undoBusy", "second"), g("mv_undoBusy", "okClick")), (["Отменяю…", True], ["Готово", True], "заперта", "заперта"))
    eq("отмена: DELETE book/entry с id перевода", (g("mv_undo", "sent", 0), g("mv_undo", "sent", 1), (g("mv_undo", "sent", 2) or {}).get("id")), ("DELETE", "book/entry", данные["mv"]["id"]))
    eq("форма вернулась с набранным, кнопка сразу «Перевести РП → ЧП», док снова в два ряда",
       (g("mv_undo", "on"), g("mv_undo", "vals"), g("mv_undo", "btn"), g("mv_undo", "cls")), (False, ["500", "На зарплаты"], ["Перевести РП → ЧП", False], "rp-transfer-dock"))
    eq("снизу «Перевод отменён», книга — из ответа сервера, стрелка снова ведёт откуда пришли",
       (g("mv_undo", "toast"), g("mv_undo", "rp"), g("mv_undo", "back")), (["Перевод отменён"], 5000, True))
    eq("«Готово»: туда, откуда страницу открыли; форма следующего перевода пустая", (g("mv_okBefore"), g("mv_ok", "nav"), g("mv_ok", "on"), g("mv_ok", "kept")),
       ({"card": True, "nav": 0}, ["rp"], False, ["", ""]))
    eq("стрелка шапки с итога ведёт туда же", (g("mv_arrow", "nav"), g("mv_arrow", "on")), (["rp"], False))
    eq("Enter в сумме: курсор в комментарии, запроса нет, кнопка «Перевести…»", g("mv_enter1"), ["fbCmt-mv", 0, True, ["Перевести РП → ЧП", False]])
    eq("Enter в комментарии переводит (комментарий можно не писать)", (g("mv_enter2", "sent"), g("mv_enter2", "card")), ([["POST", 75, "", "rp", "np"]], True))
    eq("в итоге без комментария строки «Комментарий» нет", "Комментарий" in (g("mv_enter2", "text") or "Комментарий"), False)
    eq("весь остаток РП, 4 500, — можно: подпись обычная, кнопка живая", (g("mv_full", "cap"), g("mv_full", "btn")), (["Сумма перевода", False], ["Далее", False]))
    eq("на дирхам больше — вместо подписи «На счёте не хватает средств», кнопка заперта",
       (g("mv_lack", "cap"), g("mv_lack", "btn"), g("mv_lack", "bad"), g("mv_lack", "click")), (["На счёте не хватает средств", True], ["Далее", True], "true", "заперта"))
    eq("Enter и шаг формы с такой суммой никуда не ведут: курсор в сумме, ничего не ушло, «всё равно» не спрашивают",
       (g("mv_lack", "enter"), g("mv_lack", "focus"), g("mv_lack", "sent"), g("mv_lack", "asked"), g("mv_lack", "toast")), ([True, "fbAmt-mv"], "fbAmt-mv", 0, 0, []))
    eq("исправили сумму — подпись и кнопка прежние", (g("mv_lackBack", "cap"), g("mv_lackBack", "btn"), g("mv_lackBack", "bad")), (["Сумма перевода", False], ["Далее", False], "false"))
    eq("у сервера денег уже меньше: сказано, на каком счёте и сколько есть; вопроса нет, force в запросе нет, книга перечитана",
       (g("mv_stale", "toast"), g("mv_stale", "asked"), g("mv_stale", "sent"), g("mv_stale", "loads")), (["На счёте РП не хватает средств: есть 1 200 AED"], 0, [False], 1))
    eq("…итога нет, набранное цело, кнопка снова живая", (g("mv_stale", "card"), g("mv_stale", "vals"), g("mv_stale", "btn"), g("mv_stale", "busy")),
       (False, ["4500", "много"], ["Перевести РП → ЧП", False], False))
    eq("сервер отказал: итога нет, набранное цело, кнопка снова «Перевести…», причина сказана",
       (g("mv_fail", "card"), g("mv_fail", "vals"), g("mv_fail", "btn"), g("mv_fail", "busy"), g("mv_fail", "toast")),
       (False, ["10", "проба"], ["Перевести РП → ЧП", False], False, ["Не удалось перевести"]))

    print("«История переводов»")
    eq("у строки кнопка «Отменить» (не «Убрать»), она знает строку", (g("mvh", "title"), g("mvh", "act"), g("mvh", "aria"), g("mvh", "word"), g("mvh", "old")),
       ("История переводов", "fbEntryDel(this.dataset.id, this)", "Отменить перевод", True, False))
    eq("вопрос называет перевод: что, сколько, за какой день, куда вернутся деньги", g("mvh_no", "asked"),
       ["Отменить перевод?", "РП → ЧП · 500 AED от 24 сентября. Деньги вернутся в РП.", "Отменить перевод", "Вернуться назад", "bad"])
    eq("«Вернуться назад» — ничего не уходит и не говорится", (g("mvh_no", "sent"), g("mvh_no", "toast")), (0, []))
    eq("отмена: DELETE с id, строка уходит, список пуст, снизу «Перевод отменён», замок снят",
       ((g("mvh_yes", "sent") or [None])[0], ((g("mvh_yes", "sent") or [0, 0, {}])[2]).get("id"), g("mvh_yes", "out"), g("mvh_yes", "rows"), g("mvh_yes", "empty"), g("mvh_yes", "toast"), g("mvh_yes", "busy")),
       ("DELETE", данные["mv"]["id"], "rp-row-out", 0, True, ["Перевод отменён"], ""))
    eq("записи уже нет: «Записи уже нет», книга перечитана, кнопка снова живая",
       (g("mvh_gone", "toast"), g("mvh_gone", "loads"), g("mvh_gone", "busy"), g("mvh_gone", "dis")), (["Записи уже нет"], 1, "", False))

    print("«Выдать из ЧП»")
    eq("страница «Выдать из ЧП», курсор в сумме, без суммы кнопка неактивна", (g("np_open", "title"), g("np_open", "focus"), g("np_open", "btn")), ("Выдать из ЧП", "fbNpAmt", ["Далее", True]))
    eq("у суммы своя кнопка над клавиатурой, кнопка шага не забирает фокус", (g("np_open", "own"), g("np_open", "keep")), (True, True))
    eq("сумма набрана — «Далее»", g("np_typed"), ["Далее", False])
    eq("«Далее»: курсор в «Кому», кнопка та же самая (подвал не пересоздаётся), ничего не ушло",
       (g("np_s1", "focus"), g("np_s1", "btn"), g("np_s1", "sent"), g("np_s1", "same")), ("fbNpWho", ["Далее", False], 0, True))
    eq("ещё «Далее»: курсор в «За что», кнопка — «Выдать 300 AED»", (g("np_s2", "focus"), g("np_s2", "btn"), g("np_s2", "sent")), ("fbNpCmt", ["Выдать 300 AED", False], 0))
    eq("пока сервер не ответил — «Выдаю…», двойное нажатие — один запрос", (g("np_busy", "btn"), g("np_busy", "sent"), g("np_busy", "second")), (["Выдаю…", True], 1, "заперта"))
    eq("ушло: POST book/entry, книга ЧП, кому и за что",
       ((g("np_done", "sent") or [None])[0], {k: ((g("np_done", "sent") or [0, 0, {}])[2]).get(k) for k in ("day", "book", "amount", "who", "comment")}),
       ("POST", {"day": СЕГ, "book": "np", "amount": 300, "who": "Тест Тестов", "comment": "Личное"}))
    текст = g("np_done", "text") or ""
    eq("итог: «Выдано», сумма, кому, за что, день, что осталось в ЧП",
       [s in текст for s in ("Выдано", "300 AED", "Кому Тест Тестов", "За что Личное", "День 24 сентября, ЧЧ:ММ", "На счёте ЧП 200 AED")], [True] * 6)
    eq("на «ЧП» не выкинуло: страница та же, две кнопки, сообщений нет",
       (g("np_done", "card"), g("np_done", "dock"), g("np_done", "nav"), g("np_done", "toast"), g("np_done", "npAct"), g("np_done", "form")),
       ("status/polite", ["Отменить запись", "Готово"], [], [], True, False))
    eq("в шапке — остаток ЧП уже новый", g("np_done", "sub"), "ЧП · 200 AED")
    eq("отмена: DELETE с id, форма с набранным, кнопка сразу «Выдать 300 AED», курсор сам не выскакивает",
       ((g("np_undo", "sent") or [None])[0], ((g("np_undo", "sent") or [0, 0, {}])[2]).get("id"), g("np_undo", "vals"), g("np_undo", "btn"), g("np_undo", "focused")),
       ("DELETE", данные["np"]["id"], ["300", "Тест Тестов", "Личное"], ["Выдать 300 AED", False], 0))
    eq("снизу «Запись отменена», заголовок и стрелка формы на месте", (g("np_undo", "toast"), g("np_undo", "title"), g("np_undo", "back")), (["Запись отменена"], "Выдать из ЧП", True))
    eq("«Готово» ведёт на «ЧП», число остатка там поднимется", (g("np_ok", "nav"), g("np_ok", "npAct"), g("np_ok", "bump"), g("np_ok", "on")), (["np"], None, True, False))
    eq("«Кому» и «За что» пусты: кнопка «Выдать 10 AED» говорит, чего не хватает, и ничего не шлёт",
       (g("np_emptyBtn"), g("np_empty", "sent"), g("np_empty", "toast"), g("np_empty", "focus")), (["Выдать 10 AED", False], 0, ["Кому или за что"], "fbNpWho"))

    eq("весь ЧП, 200, выдать можно; 201 — «На счёте не хватает средств», кнопка заперта, ничего не ушло",
       (g("np_full", "cap"), g("np_full", "btn"), g("np_lack", "cap"), g("np_lack", "btn"), g("np_lack", "bad"), g("np_lack", "click"), g("np_lack", "sent"), g("np_lack", "focus")),
       (["Сумма", False], ["Далее", False], ["На счёте не хватает средств", True], ["Далее", True], "true", "заперта", 0, "fbNpAmt"))
    eq("то же у «Перевести из ЧП»; исправили — подпись прежняя", (g("np_lackMv", "cap"), g("np_lackMv", "btn"), g("np_lackMv", "back")),
       (["На счёте не хватает средств", True], ["Далее", True], {"cap": ["Сумма перевода", False], "btn": ["Далее", False]}))
    eq("у сервера в ЧП уже меньше: отказ словами, набранное цело, книга перечитана",
       (g("np_stale", "toast"), g("np_stale", "asked"), g("np_stale", "sent"), g("np_stale", "vals"), g("np_stale", "card"), g("np_stale", "loads"), g("np_stale", "btn")),
       (["На счёте ЧП не хватает средств: есть 50 AED"], 0, [False], ["200", "Тест Тестов"], False, 1, ["Выдать 200 AED", False]))

    print("«Перевести из ЧП»")
    eq("сумма набрана — «Далее», потом курсор в комментарии и «Перевести 200 AED в РП»",
       (g("npm_typed"), g("npm_s1", "focus"), g("npm_s1", "btn")), (["Далее", False], "fbNpCmt", ["Перевести 200 AED в РП", False]))
    eq("выбрали Барракуду — слово на кнопке то же, счёт другой", g("npm_to"), ["Перевести 200 AED в Барракуда", False])
    текст = g("npm_done", "text") or ""
    eq("итог: «Переведено», сумма, «ЧП → РП», остатки обоих счетов", [s in текст for s in ("Переведено", "200 AED", "ЧП → РП", "На счёте ЧП 300 AED", "На счёте РП 4 700 AED")], [True] * 5)
    eq("ушёл перевод из ЧП в РП; в доке «Отменить перевод» и «Готово»",
       ({k: ((g("npm_done", "sent") or [0, 0, {}])[2]).get(k) for k in ("book", "from", "to", "amount")}, g("npm_done", "dock")),
       ({"book": "mv", "from": "np", "to": "rp", "amount": 200}, ["Отменить перевод", "Готово"]))
    eq("отмена перевода: DELETE с его id, форма с суммой, «Перевод отменён»",
       (g("npm_undo", "sent"), g("npm_undo", "vals"), g("npm_undo", "btn"), g("npm_undo", "toast")), (["DELETE", True], ["200", ""], ["Перевести 200 AED в РП", False], ["Перевод отменён"]))
    eq("выписка ЧП: крестик знает запись, вопрос называет её, строка уходит, снизу «Запись отменена»",
       (g("np_list", "act"), g("np_list", "aria"), g("np_list", "asked"), g("np_list", "sent"), g("np_list", "out"), g("np_list", "toast")),
       ("fbEntryDel(this.dataset.id, this)", "Отменить запись", ["Отменить запись?", "Выдали · Тест Тестов · 300 AED от 24 сентября. Деньги вернутся в ЧП.", "Отменить запись"],
        ["DELETE", True], "ap-row-out", ["Запись отменена"]))

    print("«РП−»: расход по статье")
    eq("страница статьи, без суммы кнопка неактивна", (g("ln_open", "title"), g("ln_open", "page"), g("ln_open", "btn")), ("Хозтовары", "article", ["Далее", True]))
    eq("кнопка ведёт по шагам (fbLineGo), у суммы своя кнопка над клавиатурой, фокус не забирает, стрелка — на «РП−»",
       (g("ln_open", "act"), g("ln_open", "own"), g("ln_open", "keep"), g("ln_open", "back")), ("fbLineGo()", True, True, True))
    eq("без суммы ничего не уходит: «Нужна сумма»", g("ln_noAmount"), [None, 0, ["Нужна сумма"]])
    eq("сумма набрана — «Далее»", g("ln_typed"), ["Далее", False])
    eq("«Далее»: курсор в комментарии, расход не внесён, кнопка — «Внести расход»", (g("ln_next", "focus"), g("ln_next", "sent"), g("ln_next", "btn")), ("fbCmt-rp", 0, ["Внести расход", False]))
    eq("фоновая перерисовка форму с курсором не трогает", (g("ln_bgTyping", "paints"), g("ln_bgTyping", "amt")), (0, "250"))
    eq("сумму стёрли — кнопка неактивна, слово то же («Внести расход»), не скачет", g("ln_cleared"), ["Внести расход", True])
    eq("курсора нет — страница перерисована, набранное стоит как было (раньше стиралось)",
       (g("ln_bg", "paints"), g("ln_bg", "vals"), g("ln_bg", "btn")), (1, ["250", "Губки"], ["Внести расход", False]))
    eq("пока сервер не ответил — «Вношу…», двойное нажатие — один запрос", (g("ln_busy", "btn"), g("ln_busy", "sent"), g("ln_busy", "second")), (["Вношу…", True], 1, "заперта"))
    eq("ушло: POST book/entry, расход по статье сегодняшним днём",
       (g("ln_sent", 0), {k: (g("ln_sent", 2) or {}).get(k) for k in ("day", "book", "amount", "comment", "line")}),
       ("POST", {"day": СЕГ, "book": "rp", "amount": 250, "comment": "Губки", "line": Л["Хозтовары"]}))
    текст = g("ln_done", "text") or ""
    eq("итог: «Расход внесён», сумма, статья, комментарий, день, сколько по статье за месяц",
       [s in текст for s in ("Расход внесён", "250 AED", "Хозтовары", "Комментарий Губки", "День 24 сентября, ЧЧ:ММ", "По статье за месяц 250 AED")], [True] * 6)
    eq("в доке «Отменить расход» и «Готово», формы нет, сообщений нет, замок снят",
       (g("ln_done", "card"), g("ln_done", "dock"), g("ln_done", "cls"), g("ln_done", "form"), g("ln_done", "toast"), g("ln_done", "busy")),
       ("status/polite", ["Отменить расход", "Готово"], "", False, [], False))
    eq("стрелка шапки на итоге — «Готово»; набранное из памяти страницы убрано", (g("ln_done", "back"), g("ln_done", "keep")), (True, None))
    eq("итог на экране — фоновая перерисовка его заново не вставляет", g("ln_doneBg"), 0)
    eq("отмена: DELETE с id расхода, форма с набранным, кнопка сразу «Внести расход»",
       ((g("ln_undo", "sent") or [None])[0], ((g("ln_undo", "sent") or [0, 0, {}])[2]).get("id"), g("ln_undo", "vals"), g("ln_undo", "btn"), g("ln_undo", "on")),
       ("DELETE", данные["rp"]["id"], ["250", "Губки"], ["Внести расход", False], False))
    eq("снизу «Расход отменён», стрелка снова ведёт на «РП−»", (g("ln_undo", "toast"), g("ln_undo", "back")), (["Расход отменён"], True))
    eq("«Готово» ведёт туда, откуда статью открыли", (g("ln_ok", "nav"), g("ln_ok", "on")), (["rpout"], False))
    eq("«История» статьи и обратно: форма с набранным, стрелка на месте",
       (g("ln_hist", "page"), g("ln_histBack", "title"), g("ln_histBack", "vals"), g("ln_histBack", "btn"), g("ln_histBack", "back")),
       ("history", "Хозтовары", ["77", "Тряпки"], ["Внести расход", False], True))
    eq("сервер отказал: итога нет, набранное цело, кнопка снова «Внести расход», сказано «Не удалось внести расход»",
       (g("ln_fail", "card"), g("ln_fail", "vals"), g("ln_fail", "btn"), g("ln_fail", "busy"), g("ln_fail", "toast")),
       (False, ["77", "Тряпки"], ["Внести расход", False], False, ["Не удалось внести расход"]))

    print("«РП−»: обязательные поля и депозит")
    eq("билет «другому человеку»: поля «Кому», «Откуда», «Куда» на форме", g("tk_open", "fields"), [True, True, True])
    eq("сумма набрана — «Далее»", g("tk_typed"), ["Далее", False])
    eq("«Далее» ведёт в пустое «Кому»; второе нажатие там же говорит, чего ждём, и ничего не шлёт",
       (g("tk_who", "focus"), g("tk_who", "toast"), g("tk_who", "sent")), ("fbWho-rp", ["Кому оформляли"], 0))
    eq("дальше по форме: «Откуда», «Куда», комментарий — и только потом «Внести расход»",
       (g("tk_beforeCmt"), g("tk_steps")), (["Далее", False], ["fbFrom-rp", "fbTo-rp", "fbCmt-rp", ["Внести расход", False], 0]))
    eq("ушло с именем и маршрутом, комментарий пустой", g("tk_done", "sent"), {"who": "Тест Тестов", "f": "Дубай", "t": "Ташкент", "c": "", "amount": 900})
    текст = g("tk_done", "text") or ""
    eq("в итоге: кому и маршрут", [s in текст for s in ("Расход внесён", "900 AED", "Билеты", "Кому Тест Тестов", "Маршрут Дубай → Ташкент")], [True] * 5)
    eq("после отмены в форме всё, что набирали", (g("tk_undo", "vals"), g("tk_undo", "btn")), (["Тест Тестов", "Дубай", "Ташкент", "900"], ["Внести расход", False]))
    eq("билет сверху вниз: суммы ещё нет, а «Далее» активна — над суммой пустые поля",
       (g("tk_walk", "open"), g("tk_walk", "mid")), (["Далее", False], [["Далее", False], ["Далее", False]]))
    eq("«Далее» ведёт «Кому» → «Откуда» → «Куда» → сумма, молча и ничего не внося",
       (g("tk_walk", "steps"), g("tk_walk", "toast"), g("tk_walk", "sent")), (["fbWho-rp", "fbFrom-rp", "fbTo-rp", "fbAmt-rp"], [], 0))
    eq("курсор в пустой сумме — кнопка неактивна, как у остальных форм", g("tk_walk", "inAmt"), ["Далее", True])
    eq("сумма набрана — «Далее» в комментарий, потом «Внести расход»",
       (g("tk_walkAmt"), g("tk_walkEnd")), (["Далее", False], ["fbCmt-rp", ["Внести расход", False], 0]))
    eq("сумму стёрли и курсор убрали — кнопка неактивна", (g("tk_walkOut") or [None, None])[1], True)
    eq("Enter в полях ведёт дальше по форме: «Кому» → «Откуда» → «Куда» → сумма → комментарий",
       g("tk_enter"), [True, "fbFrom-rp", "fbTo-rp", "fbAmt-rp", "fbCmt-rp"])
    eq("«Что-то ещё»: «Далее» ведёт в «За что», пока там пусто — кнопка остаётся «Далее» и расход не уходит",
       (g("other", "first"), g("other", "toast"), g("other", "sent"), g("other", "need")), (["fbCmt-rp", ["Далее", False]], ["Впишите, за что"], 0, "1"))
    eq("фишка «Депозит» меняет слово кнопки", g("dep_btn"), [["Внести расход", False], ["Внести депозит", False], True])
    текст = g("dep_done", "text") or ""
    eq("депозит: ушёл с отметкой, итог «Депозит внесён» и сколько лежит у контрагента, в доке «Отменить запись»",
       (g("dep_done", "sent"), [s in текст for s in ("Депозит внесён", "2 000 AED", "Аренда машины", "Лежит у контрагента 2 000 AED")], g("dep_done", "dock")),
       (True, [True] * 4, ["Отменить запись", "Готово"]))
    eq("после отмены фишка и набранное на месте: кнопка снова «Внести депозит»",
       (g("dep_undo", "toast"), g("dep_undo", "dep"), g("dep_undo", "btn"), g("dep_undo", "vals")), (["Запись отменена"], True, ["Внести депозит", False], ["2000", "залог"]))

    print("возврат депозита")
    eq("у лежащего депозита «Забрать», в доке — главная кнопка статьи", (g("ret_closed", "take"), g("ret_closed", "btn")), (True, ["Далее", True]))
    eq("раскрыли возврат: в доке своя кнопка, сумма — всё, что лежит, курсор в ней, у чисел своя кнопка над клавиатурой",
       (g("ret_open", "btn"), g("ret_open", "amt"), g("ret_open", "focus"), g("ret_open", "own"), g("ret_open", "main")), (["Далее", False], "2000", "fbDepAmt", [True, True], False))
    eq("«Далее»: курсор в «Удержали», ничего не ушло, кнопка — «Вернуть в РП»", (g("ret_next", "focus"), g("ret_next", "sent"), g("ret_next", "btn")), ("fbDepLost", 0, ["Вернуть в РП", False]))
    eq("фоновая перерисовка набранное в возврате не стирает", (g("ret_bg", "paints"), g("ret_bg", "vals"), g("ret_bg", "btn")), (1, ["1850", "150"], ["Вернуть в РП", False]))
    eq("пока сервер не ответил — «Возвращаю…», двойное нажатие — один запрос", (g("ret_busy", "btn"), g("ret_busy", "sent"), g("ret_busy", "second")), (["Возвращаю…", True], 1, "заперта"))
    eq("ушло: приход в РП из депозита с удержанием",
       ({k: ((g("ret_done", "sent") or [0, 0, {}])[2]).get(k) for k in ("day", "book", "amount", "src", "dep_of", "lost")}),
       {"day": СЕГ, "book": "in", "amount": 1850, "src": "deposit", "dep_of": данные["dep_id"], "lost": 150})
    текст = g("ret_done", "text") or ""
    eq("итог: «Возвращено в РП», +1 850 AED, чей депозит, сколько удержали, день, что стало в РП",
       [s in текст for s in ("Возвращено в РП", "+1 850 AED", "Депозит", "Удержали 150 AED", "День 24 сентября, ЧЧ:ММ", "На счёте РП")], [True] * 6)
    eq("в доке «Отменить возврат» и «Готово», вместо строки снизу — итог", (g("ret_done", "dock"), g("ret_done", "toast"), g("ret_done", "card")), (["Отменить возврат", "Готово"], [], "status/polite"))
    eq("отмена возврата: DELETE с его id, возврат снова раскрыт с набранным, «Возврат отменён»",
       (g("ret_undo", "sent"), g("ret_undo", "vals"), g("ret_undo", "btn"), g("ret_undo", "toast"), g("ret_undo", "ret")),
       (["DELETE", True], ["1850", "150"], ["Вернуть в РП", False], ["Возврат отменён"], True))
    eq("после отмены на экране сама форма возврата (она под формой расхода), а не верх страницы", g("ret_undo", "shown"), [["rp-return", "center"]])
    eq("«Готово» после возврата — туда, откуда статью открыли", g("ret_ok"), ["rpout"])
    eq("закрыли возврат и раскрыли снова — сумма снова вся, что лежит", g("ret_again"), [True, "2000", ["Далее", False]])

    print("«История РП−» и вопросы отмены")
    eq("у строки расхода кнопка «Отменить» (не «Убрать»), она знает строку", (g("hist", "word"), g("hist", "old"), g("hist", "act")), (True, False, "fbEntryDel(this.dataset.id, this)"))
    eq("вопрос называет расход: статья, сколько, за какой день", g("hist", "asked"),
       ["Отменить расход?", "Хозтовары · 250 AED от 24 сентября уйдёт из расходов.", "Отменить расход", "Вернуться назад", "bad"])
    eq("отмена: DELETE с id, строка уходит, снизу «Расход отменён»", (g("hist", "sent"), g("hist", "out"), g("hist", "toast")), (["DELETE", "book/entry", True], "rp-row-out", ["Расход отменён"]))
    eq("вопрос у депозита: деньги вернутся в РП", g("asks", "dep"),
       ["Отменить запись?", "Аренда машины · депозит · 2 000 AED от 24 сентября. Деньги вернутся в РП.", "Отменить запись", "Запись отменена"])
    eq("вопрос у возврата депозита", g("asks", "ret"), ["Отменить запись?", "Возврат депозита · 1 850 AED от 24 сентября уйдёт из РП+.", "Отменить запись", "Запись отменена"])
    eq("записи в книге не нашлось — вопрос всё равно задан", g("asks", "none"), ["Отменить запись?", "Запись уйдёт из книги.", "Отменить запись", "Запись отменена"])
    eq("депозит с возвратом: сервер отказал — сказано, что сделать", g("depUsed"), ["Сначала отмените возврат этого депозита"])
    eq("отменить приход, который уже потратили, нельзя: сказано, сколько на счёте осталось", g("spent"), ["Отменить нельзя: на счёте РП осталось 1 200 AED"])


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
