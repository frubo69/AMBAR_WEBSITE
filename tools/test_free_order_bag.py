"""Свободная заявка Барракуде, шаг района: над кнопкой — что набрано на этот район.

Владелец, 13 дек 2026, со снимком мастера («Свободная заявка · Барракуда · район
1 из 5», внизу кнопка «На этот район ничего не надо»): «в свободной заявке
сделать так чтобы было видно по каждому району отдельно что мы закупаем иначе
видно только в самом конце че я там насобирал. было бы хорошо если бы прямо над
кнопкой дальше была строчка раскрывающаяся типо в список какой то небольшой
просто сдвигом вверх».

Над кнопкой района — строка: код района и число позиций. Нажал — над ней
раскрывается список набранного на этот район, нажал ещё раз — сворачивается.
Набрал или убрал товар — строка и список меняются сразу; у каждого района свой
список; что стоит в строке и списке, то же стоит в карточке района на итоге.

Исполняется настоящее. Районы и каталог — ответ настоящей ручки заявки
(GET /api/owner/stock/order) на базе в памяти; к каталогу добавлена одна
выдуманная позиция с кавычками и угловыми скобками в названии. Страница —
функции мастера из owner/index.html в node на малом DOM: нажатия идут по
нарисованной разметке (плитки каталога, «−» и «+», строка, кнопка района,
вкладки районов, стрелка назад, «−» и «+» на итоге). Ожидаемое посчитано вторым,
отдельным счётом по списку нажатий.

Тест ничего никуда не шлёт: ключи ботов и адрес базы обнуляются до загрузки кода.

    python3 tools/test_free_order_bag.py
    AMBAR_PAGE=/путь/к/другой/owner/index.html python3 tools/test_free_order_bag.py
"""
import asyncio, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from aiohttp.test_utils import make_mocked_request                    # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, stock_routes as SR                                         # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
ДЕНЬ = "2026-12-13"
FAIL, ВСЕГО = [], [0]


def eq(имя, дали, ждём):
    ок = дали == ждём
    ВСЕГО[0] += 1
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


async def заявка(day):
    r = make_mocked_request("GET", f"/api/owner/stock/order?day={day}")
    r["owner_id"] = 1; r["owner_user"] = {"id": 1}
    h = SR.handle_order
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    resp = await h(r)
    return resp.status, json.loads(resp.text)


# ── второй, отдельный счёт: что набрано, по списку нажатий ─────────────────────
def мн(n, один, два, пять):
    n = abs(int(n)); d, h = n % 10, n % 100
    return один if d == 1 and h != 11 else два if 2 <= d <= 4 and not 12 <= h <= 14 else пять


class Счёт:
    """Мастер заявки, как его видит человек: район, набранное по районам, раскрыт ли список."""

    def __init__(self, каталог, районы, свободная=True):
        self.кат = {r["id"]: r for r in каталог}
        self.районы, self.своб = районы, свободная
        self.ряд, self.шт = [], {}            # товары в порядке первого касания; (товар, район) → сколько
        self.i, self.итог, self.открыт = 0, False, ""

    def o(self):
        return self.районы[self.i]["id"]

    def короб(self, p):
        return (self.кат[p].get("unit") or 1) > 1

    def строки(self, o=None):
        o = o or self.o()
        return [(p, self.шт[(p, o)]) for p in self.ряд if self.шт.get((p, o), 0) > 0]

    def тап(self, p, d=1, o=None):
        o = o or self.o()
        if p not in self.ряд:
            self.ряд.append(p)
        n = max(0, self.шт.get((p, o), 0) + d)
        if n:
            self.шт[(p, o)] = n
        else:
            self.шт.pop((p, o), None)
        if not self.итог and not self.строки():
            self.открыт = ""                  # строки нет — раскрытым быть нечему

    def строка(self):
        if self.своб and not self.итог and self.строки():
            self.открыт = "" if self.открыт == self.o() else self.o()

    def дальше(self):
        if self.i < len(self.районы) - 1:
            self.i += 1
        else:
            self.итог = True
        self.открыт = ""

    def район(self, i):
        if i != self.i:
            self.i, self.открыт = i, ""

    def назад(self):
        if self.итог:
            self.итог, self.i = False, len(self.районы) - 1
        elif self.i > 0:
            self.i -= 1
        self.открыт = ""

    def слова(self, стр):
        бут = sum(n for p, n in стр if not self.короб(p)); кор = sum(n for p, n in стр if self.короб(p))
        return " · ".join(x for x in (f"{бут} {мн(бут, 'бутылка', 'бутылки', 'бутылок')}" if бут else "",
                                         f"{кор} {мн(кор, 'коробка', 'коробки', 'коробок')}" if кор else "") if x)

    def позиций(self, n):
        return f"{n} {мн(n, 'позиция', 'позиции', 'позиций')}"

    def ждём(self):
        """Что на шаге района: подпись шапки, подвал, строка, список, кнопка."""
        o, р, стр = self.o(), self.районы[self.i], self.строки()
        есть = self.своб and bool(стр)
        посл = self.i == len(self.районы) - 1
        return {
            "sub": ("Барракуда · " if self.своб else "") + f"район {self.i + 1} из {len(self.районы)}",
            "bag": self.открыт,
            "foot": (["xsBag"] if есть else []) + ["qb-wrap"],
            "row": {"o": o, "on": self.открыт == o, "aria": "true" if self.открыт == o else "false", "code": р["code"],
                    "n": self.позиций(len(стр)), "text": f"{р['code']} {self.позиций(len(стр))}"} if есть else None,
            "lines": [{"p": p, "q": str(n), "name": self.кат[p]["name"], "qty": f"{n}кор." if self.короб(p) else str(n),
                       "unit": "кор." if self.короб(p) else "", "img": f"/products/{p}.webp"} for p, n in стр] if есть else None,
            "btn": ({"cls": "qb", "click": "xNext()", "text": f"{'К итогу' if посл else 'Дальше'} · {self.слова(стр)}", "off": False, "wrap": "qb-wrap"}
                    if стр else {"cls": "qb qb-skip qb-wide", "click": "xSkip()", "text": "На этот район ничего не надо", "off": False, "wrap": "qb-wrap"})}

    def ждём_итог(self):
        cards, пусто = [], []
        for р in self.районы:
            стр = self.строки(р["id"])
            if not стр:
                пусто.append(р["code"]); continue
            бут = sum(n for p, n in стр if not self.короб(p)); кор = sum(n for p, n in стр if self.короб(p))
            cards.append({"code": р["code"], "name": р["name"], "pos": self.позиций(len(стр)),
                          "n": " ".join(x for x in (f"{бут}бут." if бут else "", f"{кор}кор." if кор else "") if x),
                          "lines": [[self.кат[p]["name"], str(n)] for p, n in стр]})
        return {"step": 3, "bag": "", "foot": ["qb-wrap"], "btn": "Создать заявку", "bagEl": False, "cards": cards,
                "skip": (" · ".join(пусто) + " — ничего не надо") if пусто else None}


def вид(s):
    """Снимок страницы — к тому же виду, что отдаёт второй счёт."""
    if not s:
        return None
    return {"sub": s.get("sub"), "bag": s.get("bag"), "foot": s.get("foot"),
            "row": {k: s["row"].get(k) for k in ("o", "on", "aria", "code", "n", "text")} if s.get("row") else None,
            "lines": [{k: l.get(k) for k in ("p", "q", "name", "qty", "unit", "img")} for l in s["lines"]] if s.get("lines") is not None else None,
            "btn": {k: s["btn"].get(k) for k in ("cls", "click", "text", "off", "wrap")} if s.get("btn") else None}


class Ход:
    """Нажатия по порядку: те же шаги идут странице и второму счёту; на снимках они сверяются."""

    def __init__(self, счёт):
        self.м, self.шаги, self.ждут = счёт, [], []

    def новая(self, mode="free"):
        self.шаги.append(["new", mode]); return self

    def взять(self, *товары):
        for p in товары:
            self.шаги.append(["pick", p]); self.м.тап(p, 1)
        return self

    def плюс(self, p):
        self.шаги.append(["plus", p]); self.м.тап(p, 1); return self

    def минус(self, p):
        self.шаги.append(["minus", p]); self.м.тап(p, -1); return self

    def строка(self):
        self.шаги.append(["row"]); self.м.строка(); return self

    def дальше(self):
        self.шаги.append(["go"]); self.м.дальше(); return self

    def район(self, i):
        self.шаги.append(["tab", i]); self.м.район(i); return self

    def назад(self):
        self.шаги.append(["back"]); self.м.назад(); return self

    def на_итоге(self, карта, строка, d):
        """«−» / «+» в карточке района на итоге: карта и строка — по порядку на экране."""
        районы = [р for р in self.м.районы if self.м.строки(р["id"])]
        o = районы[карта]["id"]; p = self.м.строки(o)[строка][0]
        self.шаги.append(["sum-step", [карта, строка, d]]); self.м.тап(p, d, o); return self

    def шаг(self, *st):
        self.шаги.append(list(st)); return self

    def снимок(self, ключ, имя):
        self.шаги.append(["snap", ключ]); self.ждут.append((ключ, имя, self.м.ждём())); return self

    def итог(self, ключ, имя):
        self.шаги.append(["sum", ключ]); self.ждут.append((ключ, имя, self.м.ждём_итог())); return self

    def сверить(self, P):
        for ключ, имя, ждём in self.ждут:
            дали = P.get(ключ)
            eq(имя, вид(дали) if "cards" not in ждём else {k: (дали or {}).get(k) for k in ждём}, ждём)


# ── страница: настоящие функции в node ─────────────────────────────────────────
def _fn(src, head):
    """Функция целиком: от заголовка до первой «}» в начале строки."""
    m = re.search(r"^" + re.escape(head) + r".*?\n\}\n", src, re.S | re.M)
    return m.group(0) if m else None


def _line(src, head):
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


def _two(src, head):
    """Функция в две строки: заголовок и строка за ним."""
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n[^\n]*\n", src, re.M)
    return m.group(0) if m else None


УЗЕЛ = r"""
const F = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const tick = () => new Promise(r => setImmediate(r));
const settle = async () => { for(let i = 0; i < 8; i++) await tick(); };
const copy = o => o == null ? o : JSON.parse(JSON.stringify(o));
const TOAST = [], SENT = [], WENT = [];
const unesc = s => String(s).replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
// ── маленький DOM: дерево из разметки, выборка «тег#id.класс[атрибут="…"]» через пробел ──
const VOID = new Set(['input', 'br', 'img', 'hr']);
// Геометрия списка набранного: строка 47, видно три строки; hidden — подвал спрятан (клавиатура).
const GEO = {line: 47, cap: 141, hidden: false};
let UID = 0;
function parseSel(sel){
  return sel.trim().split(/\s+/).map(p => ({tag: (/^([a-zA-Z][\w-]*)/.exec(p) || [])[1] || '', id: (/#([\w-]+)/.exec(p) || [])[1] || '',
    cls: [...p.replace(/\[[^\]]*\]/g, '').matchAll(/\.([\w-]+)/g)].map(x => x[1]),
    attrs: [...p.matchAll(/\[([\w-]+)(?:="([^"]*)")?\]/g)].map(x => [x[1], x[2]])}));
}
const okC = (e, c) => (!c.tag || e.tag === c.tag) && (!c.id || e.id === c.id) && c.cls.every(x => e.classList.contains(x))
  && c.attrs.every(([k, v]) => k in e.attrs && (v === undefined || e.attrs[k] === v));
function walk(e, out){ for(const k of e.kids){ if(typeof k === 'string') continue; out.push(k); walk(k, out); } return out; }
function all(root, sel){
  const cs = parseSel(sel);
  return walk(root, []).filter(e => { if(!okC(e, cs[cs.length - 1])) return false;
    let i = cs.length - 2, p = e.parent; while(i >= 0 && p){ if(okC(p, cs[i])) i--; p = p.parent; } return i < 0; });
}
function ser(k){
  if(typeof k === 'string') return esc(k);
  const a = Object.entries(k.attrs).map(([n, v]) => ' ' + n + '="' + esc(v) + '"').join('');
  return '<' + k.tag + a + '>' + (VOID.has(k.tag) ? '' : k.kids.map(ser).join('') + '</' + k.tag + '>');
}
class El {
  constructor(tag, attrs){ this.tag = tag; this.attrs = attrs || {}; this.kids = []; this.parent = null; this.uid = ++UID;
    this.style = {}; this._on = {}; this._st = 0; this.value = this.attrs.value || ''; }
  get id(){ return this.attrs.id || ''; }
  get className(){ return this.attrs.class || ''; }
  get children(){ return this.kids.filter(k => typeof k !== 'string'); }
  get firstElementChild(){ return this.children[0] || null; }
  get nextElementSibling(){ if(!this.parent) return null; const c = this.parent.children; return c[c.indexOf(this) + 1] || null; }
  get textContent(){ return this.kids.map(k => typeof k === 'string' ? k : k.textContent).join(''); }
  set textContent(v){ this._drop(); this.kids = [String(v)]; }
  get innerHTML(){ return this.kids.map(ser).join(''); }
  set innerHTML(h){ this._drop(); build(this, String(h)); }
  get outerHTML(){ return ser(this); }
  set outerHTML(h){
    const p = this.parent; if(!p) throw new Error('outerHTML у узла вне дерева');
    const box = new El('x', {}); build(box, String(h));
    box.kids.forEach(k => { if(typeof k !== 'string') k.parent = p; });
    p.kids.splice(p.kids.indexOf(this), 1, ...box.kids); this.parent = null;
  }
  _drop(){ this.kids.forEach(k => { if(typeof k !== 'string') k.parent = null; }); this.kids = []; }
  get classList(){
    const e = this, get = () => String(e.attrs.class || '').split(/\s+/).filter(Boolean), put = a => { e.attrs.class = a.join(' '); };
    return {contains: c => get().includes(c), add: c => { const a = get(); if(!a.includes(c)){ a.push(c); put(a); } },
            remove: c => { put(get().filter(x => x !== c)); },
            toggle: (c, f) => { const a = get(), has = a.includes(c), want = f === undefined ? !has : !!f;
              if(want && !has){ a.push(c); put(a); } if(!want && has) put(a.filter(x => x !== c)); return want; }};
  }
  get dataset(){
    const e = this;
    return new Proxy({}, {get: (_, k) => e.attrs['data-' + String(k)], set: (_, k, v) => { e.attrs['data-' + String(k)] = String(v); return true; }});
  }
  setAttribute(k, v){ this.attrs[k] = String(v); }
  getAttribute(k){ return k in this.attrs ? this.attrs[k] : null; }
  addEventListener(t, fn, o){ (this._on[t] = this._on[t] || []).push({fn, once: !!(o && o.once)}); }
  emit(t){ const l = this._on[t] || []; this._on[t] = l.filter(x => !x.once); l.forEach(x => x.fn({type: t, target: this})); return l.length; }
  insertBefore(el, ref){
    if(ref && ref.parent !== this) throw new Error('insertBefore: опорный узел не здесь');
    if(el.parent) el.parent.kids.splice(el.parent.kids.indexOf(el), 1);
    el.parent = this;
    if(ref) this.kids.splice(this.kids.indexOf(ref), 0, el); else this.kids.push(el);
    return el;
  }
  remove(){ if(this.parent){ this.parent.kids.splice(this.parent.kids.indexOf(this), 1); this.parent = null; } }
  querySelector(sel){ return all(this, sel)[0] || null; }
  querySelectorAll(sel){ return all(this, sel); }
  closest(sel){ const c = parseSel(sel)[0]; for(let p = this; p; p = p.parent) if(okC(p, c)) return p; return null; }
  focus(){} blur(){} scrollIntoView(){}
  // размеры — только у списка набранного: строки одной высоты, список не выше cap, спрятанный подвал — ноль
  get offsetHeight(){ return this.classList.contains('xbg-l') ? GEO.line : 0; }
  get offsetTop(){ return this.parent ? this.parent.children.indexOf(this) * GEO.line : 0; }
  get scrollHeight(){ return this.children.reduce((a, c) => a + c.offsetHeight, 0); }
  get clientHeight(){ return this.id === 'xsBagList' ? (GEO.hidden ? 0 : Math.min(this.scrollHeight, GEO.cap)) : 0; }
  get scrollTop(){ return this.id === 'xsBagList' ? Math.max(0, Math.min(this._st, this.scrollHeight - this.clientHeight)) : this._st; }
  set scrollTop(v){ this._st = Math.max(0, +v || 0); }
}
function build(root, html){
  const re = /<(\/?)([a-zA-Z][\w-]*)((?:\s+[\w:-]+(?:="[^"]*")?)*)\s*(\/?)>|([^<]+)/g;
  let cur = root, m, last = 0;
  while((m = re.exec(html))){
    if(m.index !== last) throw new Error('разметка не разобрана: ' + html.slice(last, last + 80));
    last = re.lastIndex;
    if(m[5] !== undefined){ cur.kids.push(m[5].trim() ? unesc(m[5]) : ' '); continue; }       // пробелы между тегами — пробел, как в браузере
    const tag = m[2].toLowerCase();
    if(m[1]){ let p = cur; while(p !== root && p.tag !== tag) p = p.parent; if(p !== root) cur = p.parent; continue; }
    const attrs = {}; (m[3] || '').replace(/([\w:-]+)(?:="([^"]*)")?/g, (_, k, v) => { attrs[k] = v === undefined ? '' : unesc(v); return ''; });
    const e = new El(tag, attrs); e.parent = cur; cur.kids.push(e);
    if(!VOID.has(tag) && !m[4]) cur = e;
  }
  if(last !== html.length) throw new Error('разметка не разобрана: ' + html.slice(last, last + 80));
}
const BODY = new El('body', {});
for(const id of ['accTitle', 'accSub', 'accAct', 'accMid', 'accFoot']) BODY.insertBefore(new El('div', {id}), null);
const EL = id => walk(BODY, []).find(e => e.id === id) || null;
const document = {getElementById: EL, querySelector: sel => all(BODY, sel)[0] || null, querySelectorAll: sel => all(BODY, sel),
                  createElement: tag => new El(String(tag).toLowerCase(), {}), body: BODY};
const T = e => !e ? null : e.textContent.replace(/\s+/g, ' ').trim();
// ── окружение страницы ──
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}};
const CSS = {escape: s => String(s)};
const STORE = {};
const localStorage = {getItem: k => (k in STORE ? STORE[k] : null), setItem: (k, v) => { STORE[k] = String(v); }, removeItem: k => { delete STORE[k]; }};
const _toast = t => { TOAST.push(t); };
const closePinPop = () => {};
const _xList = () => [];
const _dayName = d => d;
const ordDay = () => F.day;
let ACC_BACK = null, ACC_ORDER = copy(F.order), ACC_SUP = null, SUP_D = null, ORD = null;
let PRODUCTS = F.products.map(id => ({id}));
// каталог и заявку можно придержать: мастер рисуется раньше, чем они пришли
let GATE = null, OPEN = null;
const loadCatalog = async () => {};
const ownerApi = {ownerFetch: async (url, o) => {
  SENT.push([url, copy((o || {}).params || null)]);
  const g = GATE; if(g) await g;
  if(url === '/api/owner/stock/order') return copy(F.order);
  return {};
}};
async function accFree(){ WENT.push('free'); EL('accFoot').innerHTML = ''; EL('accMid').innerHTML = '<div class="free-list"></div>'; }
async function accExtra(){ WENT.push('extra'); EL('accFoot').innerHTML = ''; EL('accMid').innerHTML = '<div class="extra-list"></div>'; }
/*КУСКИ*/
// ── нажатие как в браузере: обработчик элемента, затем предков (всплытие) ──
async function click(el, what){
  if(!el) throw new Error('нажимать нечего: ' + what);
  let stop = false; const ev = {target: el, stopPropagation(){ stop = true; }, preventDefault(){}}, ps = [];
  for(let p = el; p && !stop; p = p.parent){
    const code = p.attrs && p.attrs.onclick;
    if(code && !('disabled' in p.attrs)) ps.push((function(event){ return eval(code); }).call(p, ev));
  }
  await Promise.all(ps); await settle();
  return ps.length;
}
const tile = (pid, sub) => { const t = document.querySelector('.xt[data-pid="' + pid + '"]'); if(!t) throw new Error('плитки нет: ' + pid); return all(t, sub)[0] || null; };
function snap(){
  const foot = EL('accFoot'), bag = EL('xsBag'), row = EL('xsBagRow'), box = EL('xsBagList'), go = EL('xsGo'), mid = EL('accMid');
  return {step: XS ? XS.step : null, di: XS ? XS.di : null, bag: XS ? XS.bag : null, mode: XS ? XS.mode : null,
    title: T(EL('accTitle')), sub: T(EL('accSub')),
    foot: foot.children.map(c => c.id || c.className),
    row: !bag ? null : {o: bag.dataset.o, on: bag.classList.contains('on'), cls: bag.className, aria: row && row.getAttribute('aria-expanded'),
      ctl: row && row.getAttribute('aria-controls'), tag: row && row.tag, type: row && row.getAttribute('type'), click: row && row.attrs.onclick,
      code: T(all(bag, '.xbg-row .xbg-code')[0]), n: T(EL('xsBagN')), text: T(row), svg: row ? all(row, 'svg').length : 0,
      kids: bag.children.map(c => c.className), uid: bag.uid, rowUid: row && row.uid, boxUid: box && box.uid,
      inFold: !!(box && box.closest('.xbg-fold') && box.closest('.xbg-clip'))},
    lines: !box ? null : box.children.map(l => ({p: l.dataset.p, q: l.dataset.q, name: T(all(l, '.xs-pl-n')[0]), qty: T(all(l, '.xbg-q')[0]),
      unit: T(all(l, '.xbg-q u')[0]) || '', img: (all(l, 'img')[0] || {attrs: {}}).attrs.src, cls: l.className, uid: l.uid, tags: walk(l, []).map(e => e.tag).join(' '),
      acts: walk(l, []).concat([l]).filter(e => e.attrs.onclick || ['button', 'input', 'a', 'select'].includes(e.tag)).length})),
    scroll: box ? box.scrollTop : null,
    btn: !go ? null : {cls: go.className, click: go.attrs.onclick, text: T(go), off: 'disabled' in go.attrs, uid: go.uid, tag: go.tag,
      wrap: go.parent.className, alone: go.parent.children.length},
    tabs: all(mid, '.xs-dtabs .xs-dt').map(t => T(t) + (t.classList.contains('on') ? '*' : '')),
    picked: all(mid, '.xt .xt-q').map(q => q.closest('.xt').dataset.pid + '=' + T(q)),
    gridTop: (EL('xsScroll') || {}).scrollTop, fix: mid.classList.contains('xs-fix'), toasts: TOAST.slice(), went: WENT.slice()};
}
function sum(){
  const mid = EL('accMid');
  return {step: XS.step, bag: XS.bag, sub: T(EL('accSub')), foot: EL('accFoot').children.map(c => c.id || c.className), btn: T(EL('xsGo')),
    bagEl: !!EL('xsBag'), top: T(all(mid, '.xs-top')[0]),
    cards: all(mid, '.xs-dcard').map(c => ({code: T(all(c, '.xs-dc')[0]), name: T(all(c, '.xs-dcard-b b')[0]), pos: T(all(c, '.xs-dcard-b i')[0]),
      n: T(all(c, '.xs-dcard-n')[0]), lines: all(c, '.xs-pl').map(l => [T(all(l, '.xs-pl-n')[0]), T(all(l, '.xs-step b')[0])])})),
    skip: T(all(mid, '.xs-skip')[0])};
}
(async () => {
  const OUT = {};
  for(const st of F.steps){
    const [op, a, b] = st;
    if(op === 'new'){ await xNew('', a); await settle(); }
    else if(op === 'pick') await click(tile(a, '.xt-img'), 'картинка ' + a);
    else if(op === 'plus') await click(tile(a, '.xt-b[data-d="1"]'), 'плюс ' + a);
    else if(op === 'minus') await click(tile(a, '.xt-b[data-d="-1"]'), 'минус ' + a);
    else if(op === 'row') await click(EL('xsBagRow'), 'строка набранного');
    else if(op === 'go') await click(EL('xsGo'), 'кнопка района');
    else if(op === 'tab') await click(all(EL('accMid'), '.xs-dtabs .xs-dt')[a], 'вкладка района ' + a);
    else if(op === 'back'){ ACC_BACK(); await settle(); }
    else if(op === 'base') await click(all(EL('accMid'), '.xs-chips .xs-chip').find(c => c.dataset.b === a), 'база ' + a);
    else if(op === 'cat') await click(all(EL('accMid'), '#xsCats .xs-chip').find(c => T(c).startsWith(a + ' ')), 'полка ' + a);
    else if(op === 'find'){ const i = EL('xsQ'); i.value = a; (function(){ return eval(i.attrs.oninput); }).call(i); await settle(); }
    else if(op === 'sum-step') await click(all(all(all(EL('accMid'), '.xs-dcard')[a[0]], '.xs-pl')[a[1]], '.xs-step button')[a[2] > 0 ? 1 : 0], 'шаг на итоге');
    else if(op === 'geo') Object.assign(GEO, a);
    else if(op === 'anim'){ const l = all(EL('xsBagList'), '.xbg-l').find(x => x.dataset.p === a); OUT['anim:' + a + ':' + b] = l ? l.emit(b) : -1; }
    else if(op === 'save-leave'){ xDraftSave(); XS = null; await accFree(); }
    else if(op === 'draft-open'){ await xDraftOpen(xDrafts()[0].id); await settle(); }
    else if(op === 'uncache'){ ACC_ORDER = null; }
    else if(op === 'gate'){ GATE = new Promise(r => { OPEN = r; }); }
    else if(op === 'open'){ GATE = null; OPEN(); await settle(); }
    else if(op === 'snap') OUT[a] = snap();
    else if(op === 'sum') OUT[a] = sum();
    else if(op === 'drafts') OUT[a] = xDrafts().map(d => Object.keys(d).sort());
    else if(op === 'eval') OUT[a] = copy(eval(b));
    else throw new Error('шаг не знаю: ' + op);
  }
  OUT.sent = SENT;
  process.stdout.write(JSON.stringify(OUT));
})().catch(e => { process.stdout.write(JSON.stringify({error: String(e && e.stack || e)})); });
"""

НУЖНЫ = [("line", "function escS(s){"), ("fn", "function pluralize(n, one, few, many){"), ("two", "function fmtQty(n){"),
         ("line", "function _setText(id, txt){"), ("line", "let XS = null;"), ("fn", "async function xNew(from, mode){"),
         ("line", "const _xFree = "), ("line", "function xEmpty(){"), ("fn", "async function xLoad(){"),
         ("line", "const XS_DRAFTS_KEY = "), ("line", "function xDrafts(){"), ("line", "function xDraftsWrite(list){"),
         ("fn", "function xDraftSave(){"), ("line", "function xDraftDrop(id){"), ("fn", "async function xDraftOpen(id){"),
         ("fn", "function xBack(){"), ("line", "const xQty = "), ("line", "function xTotal(){"), ("line", "function _xCode(o){"),
         ("fn", "function _xBox(pid){"), ("line", "function xStepOf(pid){"), ("line", "const _xHalf = "),
         ("fn", "function xTally(rows, oid){"), ("line", "const _xBoxWord = "), ("fn", "function xSay(t, short){"),
         ("fn", "function xSayBig(t){"), ("fn", "function xRender(){"), ("fn", "function xSub(){"), ("fn", "function xCats(){"),
         ("line", "function xCur(){"), ("line", "function xQtyAt(pid){"), ("line", "function xDistTotal(){"),
         ("fn", "function xDistLines(oid){"), ("line", "function xPosSay(n){"), ("fn", "function xGrid(){"),
         ("fn", "function xTile(r){"), ("fn", "function xGridTap(e){"), ("fn", "function xCat(c){"), ("fn", "function xEnsure(id){"),
         ("fn", "function xPaintGrid(){"), ("fn", "function xSumStep(oid, id, d){"), ("fn", "function xStep(id, d){"),
         ("fn", "function xSearch(v){"), ("fn", "function xGo(i){"), ("fn", "function xSkip(){"), ("line", "const XS_PRESETS = "),
         ("fn", "function xBaseChips(cur, recent, fn){"), ("line", "function xBase(b){"), ("fn", "function xNext(skip){"),
         ("fn", "function xFoot(){"), ("fn", "function xBagQty(id, r, o){"), ("fn", "function xBagLine(o, id, r){"),
         ("fn", "function xBagHtml(o, lines){"), ("fn", "function xBagSee(box, el){"), ("fn", "function xBagPaint(o, lines){"),
         ("fn", "function xBagFoot(btn){"), ("fn", "function xBagToggle(){")]
НОВЫЕ = ("xDistLines", "xPosSay", "xBagQty", "xBagLine", "xBagHtml", "xBagSee", "xBagPaint", "xBagFoot", "xBagToggle")
КУСКИ = None


def куски():
    global КУСКИ
    if КУСКИ is None:
        src = open(PAGE, encoding="utf-8").read()
        взять = {"line": _line, "fn": _fn, "two": _two}
        части = {head: взять[как](src, head) for как, head in НУЖНЫ}
        нет = [k for k, v in части.items() if not v]
        eq("функции мастера заявки и строки набранного найдены на странице", нет, [])
        КУСКИ = "" if нет else "\n".join(части.values())
    return КУСКИ


ДАНО = {}


def страница(шаги):
    """Исполнить шаги на странице; вернуть всё, что она нарисовала."""
    код = куски()
    if not код:
        return {}
    with tempfile.TemporaryDirectory() as tmp:
        js, fx = os.path.join(tmp, "page.js"), os.path.join(tmp, "f.json")
        open(js, "w", encoding="utf-8").write(УЗЕЛ.replace("/*КУСКИ*/", код))
        json.dump(dict(ДАНО, steps=шаги), open(fx, "w", encoding="utf-8"), ensure_ascii=False)
        p = subprocess.run(["node", js, fx], capture_output=True, text=True, timeout=90)
    try:
        r = json.loads(p.stdout)
    except Exception:
        r = {"error": (p.stderr or p.stdout)[-900:]}
    if r.get("error"):
        eq("страница исполнилась", r.get("error"), None)
        return {}
    return r


def уиды(s):
    return {l["p"]: l["uid"] for l in (s or {}).get("lines") or []}


def классы(s):
    return {l["p"]: l["cls"] for l in (s or {}).get("lines") or []}


def dig(d, *путь):
    for k in путь:
        if isinstance(d, dict):
            d = d.get(k)
        elif isinstance(d, list) and isinstance(k, int) and -len(d) <= k < len(d):
            d = d[k]
        else:
            return None
    return d


ЗНАЧКИ = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️]")


async def main():
    db._db = AsyncMongoMockClient()["ambar_free_order_bag"]
    st, зая = await заявка(ДЕНЬ)
    районы = [{k: d.get(k) for k in ("id", "code", "name")} for d in зая.get("districts") or []]
    # Выдуманная позиция: кавычки, угловые скобки и амперсанд в названии — в список должна лечь текстом.
    чудная = {"id": "zz1", "name": 'Тест "А" <b>&amp; Ко', "cat": "Водка", "unit": 1, "unit_name": "бутылка"}
    каталог = [{k: r.get(k) for k in ("id", "name", "cat", "unit", "unit_name")} for r in зая.get("all_rows") or []] + [чудная]
    eq("ручка заявки отдала районы по коду и каталог с бутылками и коробками",
       (st, [d["code"] for d in районы], len(каталог) > 100, any((r["unit"] or 1) > 1 for r in каталог)),
       (200, ["B1", "B2", "B3", "B4", "B5"], True, True))
    if FAIL:
        print(f"\nПРОВАЛЕНО {len(FAIL)} из {ВСЕГО[0]}: {FAIL}"); sys.exit(1)
    ДАНО.update(day=ДЕНЬ, order={"districts": районы, "all_rows": каталог},
                products=[p["id"] for p in json.load(open(os.path.join(ROOT, "catalog.json"), encoding="utf-8"))])
    В = [r["id"] for r in каталог if (r["unit"] or 1) == 1 and r["id"] != "zz1"][:8]      # бутылки
    П = [r["id"] for r in каталог if (r["unit"] or 1) > 1][:3]                              # пиво коробками
    имя = {r["id"]: r["name"] for r in каталог}
    B = [d["id"] for d in районы]
    новый = lambda своб=True: Ход(Счёт(каталог, районы, своб))                             # noqa: E731

    # ── А. Строка над кнопкой ──
    print("А. Строка над кнопкой района")
    х = новый().новая()
    х.снимок("а0", "район пуст — строки над кнопкой нет: в подвале одна кнопка «На этот район ничего не надо»")
    х.взять(В[0]).снимок("а1", "набрали бутылку — над кнопкой строка «B1 · 1 позиция», свёрнута; кнопка «Дальше · 1 бутылка»")
    х.взять(В[0]).снимок("а2", "ещё одну ту же — позиция по-прежнему одна, в кнопке две бутылки")
    х.взять(В[1]).снимок("а3", "вторая позиция — «2 позиции»")
    х.взять(П[0]).снимок("а4", "пиво — третья позиция; в кнопке бутылки и коробка")
    х.взять(В[2], В[3]).снимок("а5", "пять позиций — «5 позиций»")
    х.взять("zz1").снимок("а6", "позиция с кавычками и скобками в названии легла шестой")
    P = страница(х.шаги)
    х.сверить(P)
    eq("строка стоит в подвале первой, кнопка — под ней", dig(P, "а1", "foot"), ["xsBag", "qb-wrap"])
    eq("строка — кнопка: нажимается целиком, раскрывает свой список; в ней код района, число позиций и стрелка",
       {k: dig(P, "а1", "row", k) for k in ("tag", "type", "click", "ctl", "svg", "text")},
       {"tag": "button", "type": "button", "click": "xBagToggle()", "ctl": "xsBagList", "svg": 1, "text": "B1 1 позиция"})
    eq("в карточке строки два этажа: список (в сворачиваемой обёртке) и сама строка под ним",
       (dig(P, "а1", "row", "kids"), dig(P, "а1", "row", "inFold")), (["xbg-fold", "xbg-row"], True))
    eq("кнопка района под строкой — одна в своей обёртке, тем же тегом", (dig(P, "а1", "btn", "tag"), dig(P, "а1", "btn", "alone")), ("button", 1))
    eq("ни одного эмодзи: ни в строке, ни в списке, ни в кнопке", ЗНАЧКИ.findall(json.dumps([P.get(k) for k in ("а1", "а4", "а6")], ensure_ascii=False)), [])
    eq("шапка и вкладки районов те же: «Свободная заявка», пять вкладок, выбрана первая",
       (dig(P, "а1", "title"), [t[:2] for t in dig(P, "а1", "tabs") or []], [t.endswith("*") for t in dig(P, "а1", "tabs") or []]),
       ("Свободная заявка", ["B1", "B2", "B3", "B4", "B5"], [True, False, False, False, False]))

    # ── Б. Список ──
    print("Б. Список: раскрыть и свернуть")
    х = новый().новая().взять(В[0], В[0], В[1], П[0], П[0], "zz1")
    х.снимок("б0", "набрано четыре позиции — строка свёрнута")
    х.строка().снимок("б1", "нажали на строку — список раскрыт: позиции с количеством, у пива «кор.»")
    х.строка().снимок("б2", "нажали ещё раз — свёрнут")
    х.строка().снимок("б3", "и снова раскрыт")
    P = страница(х.шаги)
    х.сверить(P)
    eq("раскрытие ничего не пересоздаёт: карточка, строка и строки списка — те же узлы",
       [(dig(P, k, "row", "uid"), dig(P, k, "row", "rowUid"), уиды(P.get(k))) for k in ("б1", "б2", "б3")],
       [(dig(P, "б0", "row", "uid"), dig(P, "б0", "row", "rowUid"), уиды(P.get("б0")))] * 3)
    eq("раскрытие не трогает кнопку района и каталог: кнопка тот же узел, плитки с числами те же",
       [(dig(P, k, "btn", "uid"), dig(P, k, "picked")) for k in ("б1", "б2")], [(dig(P, "б0", "btn", "uid"), dig(P, "б0", "picked"))] * 2)
    eq("класс раскрытия — только «on» на карточке", (dig(P, "б0", "row", "cls"), dig(P, "б1", "row", "cls"), dig(P, "б2", "row", "cls")), ("xbg", "xbg on", "xbg"))
    eq("список только показывает: в строках нет ни кнопок, ни полей, ни нажатий", [l["acts"] for l in dig(P, "б1", "lines") or [{"acts": -1}]], [0, 0, 0, 0])
    eq("строка списка — картинка, название и число; название со скобками и кавычками легло текстом, а не разметкой",
       ([l["tags"] for l in dig(P, "б1", "lines") or []], dig(P, "б1", "lines", 3, "name")),
       (["img span span", "img span span", "img span span u", "img span span"], чудная["name"]))
    eq("число в списке = число на плитке каталога у этого района", sorted(l["p"] + "=" + l["q"] for l in dig(P, "б1", "lines") or []), sorted(dig(P, "б1", "picked") or []))

    # ── В. Правка на месте ──
    print("В. Набрал или убрал — строка и список меняются сразу, на месте")
    х = новый().новая().взять(В[0], В[1], В[2]).строка()
    х.снимок("в0", "три позиции, список раскрыт")
    х.взять(В[3]).снимок("в1", "набрали четвёртую при раскрытом списке — она в списке последней, строка «4 позиции», кнопка «4 бутылки»")
    х.шаг("anim", В[3], "animationend").снимок("в2", "въезд новой строки закончился — список тот же")
    х.плюс(В[1]).снимок("в3", "«+» у второй — в её строке 2")
    х.минус(В[0]).снимок("в4", "«−» у первой до нуля — её строки в списке нет, «3 позиции»")
    х.взять(В[0]).снимок("в5", "набрали её снова — встала на своё прежнее место, первой (порядок — как в заявке и на итоге)")
    х.шаг("anim", В[0], "animationcancel").снимок("в6", "въезд оборвался (подвал спрятали) — список тот же")
    х.строка().взять(В[4]).снимок("в7", "свернули и набрали пятую — строка «5 позиций», список остался свёрнутым")
    х.строка().шаг("geo", {"hidden": True}).взять(В[5]).снимок("в8", "раскрыли; подвал спрятан клавиатурой — набранное всё равно легло в список")
    х.шаг("geo", {"hidden": False}).снимок("в9", "подвал вернулся — шесть позиций, список раскрыт, как был")
    for p in (В[0], В[1], В[1], В[2], В[3], В[4]):
        х.минус(p)
    х.снимок("в10", "убрали всё, кроме одной, — в списке одна строка, «1 позиция»")
    х.минус(В[5]).снимок("в11", "убрали последнюю — строки над кнопкой нет, кнопка «На этот район ничего не надо»")
    х.взять(В[2]).снимок("в12", "набрали снова — строка появилась свёрнутой, хотя до опустошения список был раскрыт")
    P = страница(х.шаги)
    х.сверить(P)
    у = {k: уиды(P.get(k)) for k in ("в0", "в1", "в3", "в4", "в5", "в7", "в8")}
    eq("новая позиция — новая строка, прежние строки списка не пересозданы",
       ({p: у["в1"].get(p) for p in В[:3]}, В[3] in у["в0"], bool(у["в1"].get(В[3]))), (у["в0"], False, True))
    eq("карточка строки, сама строка и список при правке — те же узлы; кнопка района перерисована",
       ([dig(P, k, "row", "uid") for k in ("в1", "в3", "в4", "в5", "в7", "в8")], [dig(P, k, "row", "rowUid") for k in ("в1", "в3", "в4")],
        [dig(P, k, "row", "boxUid") for k in ("в1", "в3", "в4")], dig(P, "в1", "btn", "uid") != dig(P, "в0", "btn", "uid")),
       ([dig(P, "в0", "row", "uid")] * 6, [dig(P, "в0", "row", "rowUid")] * 3, [dig(P, "в0", "row", "boxUid")] * 3, True))
    eq("новая строка въезжает (класс «new»), остальные стоят; после въезда класс снят",
       (классы(P.get("в1")), P.get(f"anim:{В[3]}:animationend"), set(классы(P.get("в2")).values())),
       ({В[0]: "xs-pl xbg-l", В[1]: "xs-pl xbg-l", В[2]: "xs-pl xbg-l", В[3]: "xs-pl xbg-l new"}, 1, {"xs-pl xbg-l"}))
    eq("изменилось число — строка та же, без въезда", (у["в3"], set(классы(P.get("в3")).values())), (у["в1"], {"xs-pl xbg-l"}))
    eq("убрали позицию — остальные строки те же узлы", у["в4"], {p: у["в3"].get(p) for p in В[1:4]})
    eq("вернули позицию — прежние строки не тронуты, вернувшаяся — новый узел с въездом",
       ({p: у["в5"].get(p) for p in В[1:4]}, у["в5"].get(В[0]) not in (None, у["в3"].get(В[0])), классы(P.get("в5")).get(В[0])),
       ({p: у["в4"].get(p) for p in В[1:4]}, True, "xs-pl xbg-l new"))
    eq("оборванный въезд тоже снимает класс", (P.get(f"anim:{В[0]}:animationcancel"), set(классы(P.get("в6")).values())), (1, {"xs-pl xbg-l"}))
    eq("список свёрнут — новая строка без въезда: раскроют — въезжать нечему", (классы(P.get("в7")).get(В[4]), bool(у["в7"].get(В[4]))), ("xs-pl xbg-l", True))
    eq("список раскрыт, но подвал спрятан клавиатурой — новая строка без въезда: вернувшись, подвал его не сыграет",
       (классы(P.get("в8")).get(В[5]), {p: у["в8"].get(p) for p in у["в7"]}), ("xs-pl xbg-l", у["в7"]))
    eq("строка появилась заново — это новая карточка, список в ней свёрнут", (dig(P, "в12", "row", "uid") != dig(P, "в0", "row", "uid"), dig(P, "в12", "row", "cls")), (True, "xbg"))

    # ── Г. Прокрутка списка ──
    print("Г. Список листается сам: изменившаяся строка видна")
    Л, ВИД = 47, 141                                           # строка и окно списка на малом DOM: видно три строки
    х = новый().новая().взять(*В[:5]).строка().шаг("snap", "г0")
    х.взять(В[5]).шаг("snap", "г1").плюс(В[0]).шаг("snap", "г2").плюс(В[2]).шаг("snap", "г3")
    х.плюс(В[5]).шаг("snap", "г4").плюс(В[3]).шаг("snap", "г5").плюс(В[0]).строка().шаг("snap", "г6").строка().шаг("snap", "г7")
    х.шаг("eval", "г8", "(() => { const m = EL('xsScroll'); m.scrollTop = 333; return 1; })()").плюс(В[1]).шаг("snap", "г9").строка().шаг("snap", "г10")
    P = страница(х.шаги)

    def крутим(было, i):
        """Куда встанет прокрутка, чтобы строка i была видна целиком: второй счёт."""
        верх, низ = i * Л, (i + 1) * Л
        return верх if верх < было else низ - ВИД if низ > было + ВИД else было
    ж0 = 5 * Л - ВИД
    ж1 = крутим(ж0, 5); ж2 = крутим(ж1, 0); ж3 = крутим(ж2, 2); ж4 = крутим(ж3, 5); ж5 = крутим(ж4, 3)
    eq("раскрыли список из пяти строк при окне в три — видно последнее набранное (низ списка)", dig(P, "г0", "scroll"), ж0)
    eq("набрали шестую — список докрутился до неё", dig(P, "г1", "scroll"), ж1)
    eq("изменили первую, она выше окна — список открутился к ней", dig(P, "г2", "scroll"), ж2)
    eq("изменили строку, что и так видна, — список не шелохнулся", dig(P, "г3", "scroll"), ж3)
    eq("изменили последнюю, она ниже окна — список докрутился", dig(P, "г4", "scroll"), ж4)
    eq("изменили видимую у верхнего края окна — на месте", dig(P, "г5", "scroll"), ж5)
    eq("список стоял на первой строке; свернули и раскрыли — снова видно последнее набранное (низ списка)",
       (dig(P, "г6", "row", "on"), dig(P, "г6", "scroll"), dig(P, "г7", "row", "on"), dig(P, "г7", "scroll")), (False, крутим(ж5, 0), True, 6 * Л - ВИД))
    eq("каталог при правке и при раскрытии не прыгает: его прокрутка та же", (dig(P, "г9", "gridTop"), dig(P, "г10", "gridTop")), (333, 333))

    # ── Д. По районам ──
    print("Д. У каждого района свой список")
    х = новый().новая().взять(В[0], В[0], В[1]).строка()
    х.снимок("д0", "B1: две позиции, список раскрыт")
    х.дальше().снимок("д1", "«Дальше» — B2: на район ещё ничего не набрано, строки нет")
    х.взять(В[1], В[1], В[1], П[0]).снимок("д2", "B2: свои позиции со своими числами (тот же товар, что в B1, — здесь 3), строка свёрнута")
    х.строка().снимок("д3", "B2: раскрыли — в списке только набранное на B2")
    х.район(0).снимок("д4", "вкладка B1 — прежний список B1, свёрнут")
    х.строка().район(1).снимок("д5", "раскрыли на B1 и ушли на B2 вкладкой — на B2 свёрнут")
    х.строка().назад().снимок("д6", "раскрыли на B2, стрелка назад — B1 (на шаг), свёрнут")
    х.строка().дальше().снимок("д7", "раскрыли на B1, «Дальше» — B2, свёрнут")
    х.район(2).снимок("д8", "B3 пуст — строки нет")
    х.дальше().снимок("д9", "«На этот район ничего не надо» — B4, строки нет")
    х.район(4).взять(В[2]).снимок("д10", "B5, последний район: строка «B5 · 1 позиция», кнопка «К итогу · 1 бутылка»")
    х.строка().снимок("д11", "B5: список раскрыт")
    х.дальше().итог("и0", "итог: карточки районов — те же позиции и числа, что стояли в строках и списках; подвал — одна «Создать заявку»")
    х.шаг("eval", "и0т", "(xBagToggle(), [XS.bag, !!EL('xsBag')])")
    х.на_итоге(0, 0, 1).итог("и1", "на итоге «+» у первой строки B1 — в карточке на одну больше")
    х.назад().снимок("д12", "стрелка назад с итога — последний район (на шаг), строка свёрнута")
    х.район(0).строка().снимок("д13", "B1 после правки на итоге — в списке то же число, что на итоге")
    х.район(1).строка().снимок("д14", "B2 — прежний")
    P = страница(х.шаги)
    х.сверить(P)
    по_коду = {c["code"]: c for c in dig(P, "и0", "cards") or []}
    for ключ, код in (("д4", "B1"), ("д3", "B2"), ("д11", "B5")):
        eq(f"{код}: «N позиций» в строке района = «N позиций» в его карточке на итоге; строки списка = строки карточки",
           (dig(P, ключ, "row", "n"), [[l["name"], l["q"]] for l in dig(P, ключ, "lines") or []]),
           (dig(по_коду, код, "pos"), dig(по_коду, код, "lines")))
    eq("на итоге строки набранного нет, и раскрывать нечего", P.get("и0т"), ["", False])
    eq("после правки на итоге: список B1 = карточка B1", [[l["name"], l["q"]] for l in dig(P, "д13", "lines") or []], dig(P, "и1", "cards", 0, "lines"))
    eq("переходы между районами списка каталога не портят: на каждом районе на плитках — его числа",
       (sorted(dig(P, "д4", "picked") or []), sorted(dig(P, "д3", "picked") or [])),
       (sorted([f"{В[0]}=2", f"{В[1]}=1"]), sorted([f"{В[1]}=3", f"{П[0]}=1"])))

    # ── Е. Заявка на другую базу ──
    print("Е. Только у свободной заявки Барракуде")
    х = новый(False).шаг("new", "").шаг("base", "Не знаем").шаг("go")
    х.снимок("е0", "заявка на другую базу, район пуст — подвал как был")
    х.взять(В[0], В[1]).снимок("е1", "набрано — строки над кнопкой нет, в подвале одна кнопка «Дальше · 2 бутылки»")
    х.шаг("eval", "е2", "(xBagToggle(), [XS.bag, !!EL('xsBag'), _xFree()])")
    P = страница(х.шаги)
    х.сверить(P)
    eq("это мастер «Новая заявка», и раскрывать в нём нечего", (dig(P, "е1", "title"), dig(P, "е1", "mode"), P.get("е2")), ("Новая заявка", "", ["", False, False]))
    P = страница([["new", "free"], ["pick", В[0]], ["row"],
                  ["eval", "е3", "(() => { const x = XS; XS = null; try{ xBagToggle(); return 'тихо'; }catch(e){ return String(e); } finally{ XS = x; } })()"],
                  ["snap", "е4"]])
    eq("мастер закрыт, а нажатие на строку опоздало — ничего не падает и не меняется", (P.get("е3"), dig(P, "е4", "row", "on"), dig(P, "е4", "bag")), ("тихо", True, B[0]))

    # ── Ж. Черновик ──
    print("Ж. Черновик и каталог, который ещё грузится")
    х = новый().новая().взять(В[0], П[0], П[0]).дальше().взять(В[1]).строка()
    х.снимок("ж0", "B2: набрано, список раскрыт")
    х.шаг("save-leave").шаг("drafts", "ж1")
    х.шаг("draft-open"); х.м.открыт = ""
    х.снимок("ж2", "черновик открыт на том же районе — строка на месте, свёрнута")
    х.район(0).строка().снимок("ж3", "B1 из черновика — его позиции, пиво коробками")
    P = страница(х.шаги)
    х.сверить(P)
    eq("в черновик «раскрыт ли список» не пишется", [k for k in dig(P, "ж1", 0) or ["нет черновика"] if k not in
       ("at", "base", "di", "from", "id", "label", "mode", "rows", "src", "step")], [])
    х = новый().новая().взять(В[0], В[1]).шаг("save-leave").шаг("uncache").шаг("gate").шаг("draft-open").шаг("snap", "з0").шаг("open")
    х.снимок("з1", "каталог и районы пришли — строка «B1 · 2 позиции» на месте")
    P = страница(х.шаги)
    х.сверить(P)
    eq("черновик открыт, районы ещё не пришли — строки нет, мастер не упал", (dig(P, "з0", "row"), dig(P, "з0", "foot"), dig(P, "з0", "step")), (None, ["qb-wrap"], 2))

    # ── З. По тексту страницы ──
    print("З. По тексту страницы")
    src = open(PAGE, encoding="utf-8").read()
    eq("имена новых функций не повторяются", [n for n in НОВЫЕ if len(re.findall(r"function " + n + r"\(", src)) != 1], [])
    итог_код = (_fn(src, "function xRender(){") or "").split("// Итог — по районам", 1)[-1]
    eq("карточка района на итоге берёт позиции и слова той же функцией, что строка и список",
       ("xDistLines(x.id)" in итог_код, "xPosSay(lines.length)" in итог_код, "Object.entries(XS.rows).filter(" in итог_код), (True, True, False))
    код = "".join(_fn(src, "function " + n + "(") or "" for n in НОВЫЕ[2:])
    eq("в коде строки и списка — ни эмодзи, ни записи на сервер", (ЗНАЧКИ.findall(код), [s for s in ("ownerFetch", "fetch(", "method:") if s in код]), ([], []))
    стили = "".join(re.findall(r"^\.(?:xbg|stk-foot \.xbg)[^\n]*\n(?:  [^\n]*\n)*", src, re.M)) + "".join(re.findall(r"^@keyframes xbgIn[^\n]*\n", src, re.M))
    eq("стили: список раскрывается ростом своей обёртки (сетка 0fr → 1fr), не выше потолка и листается сам; строка — фиксированной высоты",
       [s for s in (".xbg-fold{display:grid;grid-template-rows:0fr", ".xbg.on .xbg-fold{grid-template-rows:1fr", ".xbg-clip{min-height:0;overflow:hidden}",
                    "max-height:clamp(", "overflow-y:auto", ".xbg-row{display:flex;align-items:center;gap:10px;width:100%;height:46px",
                    "@keyframes xbgIn") if s not in стили], [])
    eq("стили: ничего не висит поверх экрана — список толкает подвал вверх, а не накрывает кнопку", [s for s in ("position:fixed", "position:absolute", "z-index") if s in стили], [])
    eq("свёрнутый список скрыт и от чтения с экрана", ".xbg-fold{display:grid;grid-template-rows:0fr;visibility:hidden" in стили, True)
    eq("класс карточки строки заведён один раз", len(re.findall(r"^\.xbg\{", src, re.M)), 1)
    eq("подвал при открытой клавиатуре прячется целиком, как и раньше, — вместе со строкой", "html.kb .stk-foot{display:none}" in src.replace(" !important", ""), True)

    print(f"\nВСЁ СОШЛОСЬ ({ВСЕГО[0]})" if not FAIL else f"\nПРОВАЛЕНО {len(FAIL)} из {ВСЕГО[0]}: {FAIL}")
    sys.exit(1 if FAIL else 0)


asyncio.run(main())
