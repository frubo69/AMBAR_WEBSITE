# -*- coding: utf-8 -*-
"""Кнопка «Визы» в самом низу «Районов» STAR (владелец, 23 дек 2026: «давай лучше в районы в
самый низ пока»). До неё страница виз открывалась только строкой чек-листа, а та есть, лишь пока
у кого-то подходит срок.

Что проверяется:
  разметка — кнопка стоит последней на странице «Районы» (после подписи «Нажми на район…»),
             вида двух верхних кнопок, без текста-заглушки под названием, открывает accOpen('visas');
  счёт     — vsSoonTxt: одна строка на кнопку и под заголовок страницы (кто за пределами ОАЭ, уехал
             или без срока — не в счёте; истёкшая и «сегодня» — в счёте; склонение);
  заход    — вкладка «Районы» и navTo('offices') тянут строку кнопки, прочие вкладки — нет;
  гонка    — ответ, запоздавший за правкой срока на самой странице, строку не портит;
  страница — открыли «Визы», сохранили срок: под заголовком и на кнопке одно и то же.
Код страницы — настоящий, из owner/index.html: функции и обработчик вкладок вырезаются и
исполняются в node. Порчи: каждая должна дать провал пунктом при целом сценарии (обрыв — не поимка).

    python3 tools/test_visas_entry.py
"""
import json, os, re, subprocess, sys, tempfile
from html.parser import HTMLParser

ЗДЕСЬ = os.path.dirname(os.path.abspath(__file__))
СТРАНИЦА = os.path.join(os.path.dirname(ЗДЕСЬ), "owner", "index.html")

ПУСТЫЕ = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class _Стоп(Exception):
    pass


class _Районы(HTMLParser):
    """Прямые дети #pg-offices по порядку и всё, что внутри кнопки #visEntry."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.глубина, self.дети = 0, []
        self.в_кнопке, self.кнопка = 0, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.глубина == 1:
            self.дети.append((tag, a.get("id"), a.get("class")))
        if self.в_кнопке:
            self.кнопка["внутри"].append((tag, a.get("id"), a.get("class")))
            if tag not in ПУСТЫЕ:
                self.в_кнопке += 1
        elif a.get("id") == "visEntry":
            self.кнопка = {"tag": tag, "attrs": a, "внутри": [], "текст": [], "под": None}
            self.в_кнопке = 1
        if tag not in ПУСТЫЕ:
            self.глубина += 1
        self._в_под = bool(self.в_кнопке and a.get("id") == "visEntryS")
        if self._в_под:
            self.кнопка["под"] = ""

    def handle_startendtag(self, tag, attrs):
        a = dict(attrs)
        if self.глубина == 1:
            self.дети.append((tag, a.get("id"), a.get("class")))
        if self.в_кнопке:
            self.кнопка["внутри"].append((tag, a.get("id"), a.get("class")))

    def handle_endtag(self, tag):
        if tag in ПУСТЫЕ:
            return
        self._в_под = False
        if self.в_кнопке:
            self.в_кнопке -= 1
        self.глубина -= 1
        if self.глубина == 0:
            raise _Стоп()

    def handle_data(self, data):
        if self.в_кнопке:
            if getattr(self, "_в_под", False):
                self.кнопка["под"] += data
            elif data.strip():
                self.кнопка["текст"].append(data.strip())


def разметка(src):
    начало = '<div class="page" id="pg-offices">'
    if src.count(начало) != 1:
        return None
    p = _Районы()
    хвост = src[src.index(начало):]
    try:
        p.feed(хвост[:400000])
    except _Стоп:
        pass
    return p


def _функция(src, имя):
    """Текст функции страницы целиком, с «async», если она такая."""
    i = src.index(f"function {имя}(")
    if src[max(0, i - 6):i] == "async ":
        i -= 6
    j = src.index("{", src.index(")", i)); depth = 0
    for k in range(j, len(src)):
        depth += src[k] == "{"; depth -= src[k] == "}"
        if depth == 0:
            return src[i:k + 1]
    raise ValueError(имя)


def _вкладки(src):
    """Блок «Tab switching»: document.querySelectorAll('.tb').forEach(btn=>{ … });"""
    метка = "document.querySelectorAll('.tb').forEach(btn=>{"
    assert src.count(метка) == 1, "обработчик вкладок не найден"
    i = src.index(метка); j = i + len(метка) - 1; depth = 0
    for k in range(j, len(src)):
        depth += src[k] == "{"; depth -= src[k] == "}"
        if depth == 0:
            assert src[k:k + 3] == "});", "конец обработчика вкладок не разобран"
            return src[i:k + 3]
    raise ValueError("обработчик вкладок")


ФУНКЦИИ = ("pluralize", "_setText", "vsDays", "vsSoonTxt", "vsEntryLoad", "vsPaint", "accVisas", "vsSave", "navTo")

# Среда страницы: всё, чего в вырезанном коде нет, — пустая функция (прокси), document — узлы по id.
ДО = r'''
const __inp = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const __noop = function(){};
const __els = {};
const __mk = () => ({textContent: '', innerHTML: '', value: '', dataset: {}, fn: null,
  classList: {add(){}, remove(){}, toggle(){}, contains(){ return false; }},
  querySelectorAll(){ return []; }, addEventListener(t, f){ this.fn = f; }, focus(){}});
const __tabs = ['overview', 'offices', 'checklist', 'money', 'finance'].map(pg => Object.assign(__mk(), {dataset: {pg}}));
const __calls = [];
let __next = null;                 // что ответит сервер на GET /api/owner/visas: значение, {fail: true} или обещание
const __api = {ownerFetch(path, opts){
  const m = (opts || {}).method || 'GET';
  __calls.push({path, m, body: (opts || {}).body || null});
  if(path !== '/api/owner/visas') return Promise.resolve(null);
  if(m === 'POST') return Promise.resolve(__inp.saved);
  const r = __next;
  if(r && typeof r.then === 'function') return r;
  if(r && r.fail) return Promise.reject(new Error('сеть'));
  return Promise.resolve(r);
}};
const __base = {
  __inp, __els, __tabs, __calls, __out: {},
  __set(v){ __next = v; },
  __gets(){ return __calls.filter(c => c.path === '/api/owner/visas' && c.m === 'GET').length; },
  __tick: () => new Promise(r => setImmediate(r)),
  document: {
    getElementById(id){ return __els[id] || (__els[id] = __mk()); },
    querySelectorAll(sel){ return sel === '.tb' ? __tabs : []; },
    querySelector(sel){ const m = /^\[data-pg=(\w+)\]$/.exec(sel); return m ? (__tabs.find(t => t.dataset.pg === m[1]) || null) : null; },
  },
  window: {ownerApi: __api, scrollTo(){}},
  ownerApi: __api,
  setTimeout(){ return 0; },
  escS: s => String(s),
  ACC_BACK: 'прежнее',
};
const __env = new Proxy(__base, {
  has(){ return true; },
  get(t, k){ if(k === Symbol.unscopables) return undefined; return k in t ? t[k] : k in globalThis ? globalThis[k] : __noop; },
});
with(__env){
let VS = null, VS_OPEN = null;
'''

ПОСЛЕ = r'''
(async () => {
  const txt = id => document.getElementById(id).textContent;
  const клик = pg => __tabs.find(t => t.dataset.pg === pg).fn();
  const шаг = async (имя, f) => { try{ await f(); }catch(e){ __out[имя + '!'] = 'ошибка: ' + ((e && e.message) || e); } };
  const P2 = __inp.two, P1 = __inp.one, P0 = __inp.none, P3 = __inp.three;

  await шаг('счёт', async () => { __out.счёт = __inp.table.map(c => vsSoonTxt(c)); });

  // вкладки: «Районы» тянет строку кнопки, остальные — нет; второй заход — новый запрос
  await шаг('вкладки', async () => {
    __set(P2);
    const было = [];
    for(const pg of ['overview', 'checklist', 'money', 'finance']){ const n = __gets(); клик(pg); await __tick(); было.push(__gets() - n); }
    __out.прочие = было;
    let n = __gets(); клик('offices'); await __tick();
    __out.районы = [__gets() - n, txt('visEntryS')];
    __set(P1); n = __gets(); клик('offices'); await __tick();
    __out.районы2 = [__gets() - n, txt('visEntryS')];
  });

  // на «Районы» пришли не вкладкой
  await шаг('navTo', async () => {
    document.getElementById('visEntryS').textContent = '';
    __set(P2);
    let n = __gets(); navTo('overview'); await __tick();
    const мимо = __gets() - n;
    n = __gets(); navTo('offices'); await __tick();
    __out.navTo = [мимо, __gets() - n, txt('visEntryS')];
  });

  // запрос не прошёл: строка остаётся прежней, ничего не падает
  await шаг('сбой', async () => {
    document.getElementById('visEntryS').textContent = 'как было';
    __set({fail: true});
    let упало = false;
    try{ await vsEntryLoad(); }catch(e){ упало = true; }
    __out.сбой = [упало, txt('visEntryS')];
  });

  // страница: открыли — под заголовком и на кнопке одно и то же; «назад» — закрыть раздел
  await шаг('страница', async () => {
    document.getElementById('visEntryS').textContent = '';
    __set(P2);
    await accVisas();
    __out.страница = [txt('accTitle'), txt('accSub'), txt('visEntryS'), ACC_BACK === null];
  });

  // гонка: строку кнопки запросили, ответ идёт; на странице продлили визу — её число свежее
  await шаг('гонка', async () => {
    let дать; __set(new Promise(r => { дать = r; }));
    const ждём = vsEntryLoad();
    document.getElementById('vsUntil').value = '2027-06-01';
    const n = __calls.length;
    await vsSave('Тест-водитель 1');
    const пост = __calls.slice(n).find(c => c.m === 'POST') || {};
    __out.сохранил = [пост.path || '', (пост.body || {}).name || '', (пост.body || {}).until || '', txt('accSub'), txt('visEntryS')];
    дать(P3); await ждём; await __tick();
    __out.гонка = [txt('accSub'), txt('visEntryS')];
  });

  // страницу не трогали — ответ берём
  await шаг('свежий', async () => {
    __set(P3);
    await vsEntryLoad();
    __out.свежий = txt('visEntryS');
  });

  // сроки ни у кого не подходят: обе строки пусты
  await шаг('пусто', async () => {
    __set(P0);
    await accVisas();
    __out.пусто = [txt('accSub'), txt('visEntryS')];
  });

  // приложение без ручек владельца (ownerApi нет): запроса нет, ничего не падает
  await шаг('без ручек', async () => {
    window.ownerApi = undefined;
    const n = __gets(); клик('offices'); navTo('offices'); await __tick();
    __out.без_ручек = __gets() - n;
  });

  process.stdout.write(JSON.stringify(__out));
})();
}
'''


def _люди(*дни, **ещё):
    return {"horizon": 14, "remind_min": 3, "today": "2026-12-26", **ещё,
            "people": [{"name": f"Тест-водитель {i + 1}", "role": "driver", "code": f"B{i % 5 + 1}", "until": "",
                        "days": д, "abroad": False, "note": "", "away": False} for i, д in enumerate(дни)]}


def _чел(days, **k):
    return {"name": "Тест", "days": days, "abroad": False, "away": False, **k}


# vsSoonTxt: ответ сервера → строка
ТАБЛИЦА = (
    ({"horizon": 14, "people": []}, ""),
    ({"horizon": 14}, ""),                                                       # людей нет вовсе
    ({"horizon": 14, "people": [_чел(14)]}, "1 срок в ближайшие 14 дней"),       # ровно на границе — в счёте
    ({"horizon": 14, "people": [_чел(15)]}, ""),                                 # днём дальше — нет
    ({"horizon": 14, "people": [_чел(0)]}, "1 срок в ближайшие 14 дней"),        # истекает сегодня
    ({"horizon": 14, "people": [_чел(-3)]}, "1 срок в ближайшие 14 дней"),       # истекла, человек в ОАЭ
    ({"horizon": 14, "people": [_чел(None)]}, ""),                               # срок не записан
    ({"horizon": 14, "people": [_чел(1, abroad=True)]}, ""),                     # за пределами ОАЭ
    ({"horizon": 14, "people": [_чел(1, away=True)]}, ""),                       # уехал
    ({"horizon": 14, "people": [_чел(2), _чел(9), _чел(40), _чел(None), _чел(-5, abroad=True), _чел(3, away=True)]},
     "2 срока в ближайшие 14 дней"),
    ({"horizon": 14, "people": [_чел(1)] * 4}, "4 срока в ближайшие 14 дней"),
    ({"horizon": 14, "people": [_чел(1)] * 5}, "5 сроков в ближайшие 14 дней"),
    ({"horizon": 14, "people": [_чел(1)] * 11}, "11 сроков в ближайшие 14 дней"),
    ({"horizon": 14, "people": [_чел(1)] * 21}, "21 срок в ближайшие 14 дней"),
    ({"horizon": 14, "people": [_чел(1)] * 22}, "22 срока в ближайшие 14 дней"),
    ({"people": [_чел(14)]}, "1 срок в ближайшие 14 дней"),                      # общий срок не пришёл — 14
    ({"people": [_чел(15)]}, ""),
    ({"horizon": 10, "people": [_чел(10)]}, "1 срок в ближайшие 10 дней"),       # общий срок — с сервера
    ({"horizon": 10, "people": [_чел(11)]}, ""),
)

ДВА = "2 срока в ближайшие 14 дней"
ОДИН = "1 срок в ближайшие 14 дней"


def node(src):
    данные = {"table": [c for c, _ in ТАБЛИЦА],
              "two": _люди(2, 9, 40, None), "one": _люди(9, 40, 120, None), "none": _люди(40, 61, 90, None),
              "three": _люди(1, 2, 9, 40), "saved": _люди(9, 40, 160, None)}
    js = ДО + "\n".join(_функция(src, f) for f in ФУНКЦИИ) + "\n" + _вкладки(src) + "\n" + ПОСЛЕ
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "t.js"), "w", encoding="utf-8").write(js)
        json.dump(данные, open(os.path.join(tmp, "c.json"), "w", encoding="utf-8"), ensure_ascii=False)
        r = subprocess.run(["node", os.path.join(tmp, "t.js"), os.path.join(tmp, "c.json")], capture_output=True, text=True, timeout=60)
    if r.returncode or not r.stdout.strip():
        raise RuntimeError("node упал: " + (r.stderr or r.stdout)[-800:])
    return json.loads(r.stdout)


def проверить(src):
    """Все пункты по тексту страницы: [(имя, сошлось, что вышло, что ждали)]."""
    п = []

    def eq(имя, дали, ждём):
        п.append((имя, дали == ждём, дали, ждём))

    # ── разметка ──
    r = разметка(src)
    к = (r.кнопка if r else None) or {"tag": None, "attrs": {}, "внутри": [], "текст": [], "под": None}
    дети = r.дети if r else []
    eq("кнопка «Визы» есть на странице «Районы», одна", (src.count('id="visEntry"'), к["tag"]), (1, "button"))
    eq("кнопка — последняя на странице, сразу под подписью «Нажми на район…»",
       [(t, i or c) for t, i, c in дети[-2:]], [("div", "foot"), ("button", "visEntry")])
    eq("вид — как у «Локатора» и «Кто на каком районе» (crew-entry: значок, название, стрелка)",
       (к["attrs"].get("class"), [c for t, i, c in к["внутри"] if t == "span"], sum(1 for t, i, c in к["внутри"] if t == "svg")),
       ("crew-entry", ["crew-e-ico", "crew-e-b", "crew-e-go"], 2))
    eq("нажатие открывает раздел «Визы»", к["attrs"].get("onclick"), "accOpen('visas')")
    eq("раздел visas в accOpen ведёт на страницу виз",
       bool(re.search(r"if\(id === 'visas'\)\s+accVisas\(\);", _функция(src, "accOpen"))), True)
    eq("на кнопке одно слово — «Визы», под ним в разметке пусто (ни заглушки, ни пояснения)", (к["текст"], к["под"]), (["Визы"], ""))
    eq("пустая подпись места не занимает", src.count("#visEntryS:empty{display:none}"), 1)

    # ── поведение ──
    o = node(src)
    for имя in sorted(k for k in o if k.endswith("!")):
        eq(f"шаг «{имя[:-1]}» прошёл", o[имя], None)
    счёт = o.get("счёт") or []
    for i, (c, ждём) in enumerate(ТАБЛИЦА):
        дни = [("ОАЭ-нет" if p.get("abroad") else "уехал" if p.get("away") else p.get("days")) for p in c.get("people", [])]
        eq(f"счёт: срок {c.get('horizon', '—')}, дни {дни if len(дни) < 7 else str(len(дни)) + ' по 1'}", счёт[i] if i < len(счёт) else None, ждём)
    eq("«Обзор», Check, «Учёт», «Финансы» строку кнопки не запрашивают", o.get("прочие"), [0, 0, 0, 0])
    eq("вкладка «Районы»: один запрос, на кнопке — сколько сроков подходит", o.get("районы"), [1, ДВА])
    eq("второй заход на «Районы» — запрос заново, число новое", o.get("районы2"), [1, ОДИН])
    eq("navTo: на «Обзор» — без запроса, на «Районы» — запрос и строка", o.get("navTo"), [0, 1, ДВА])
    eq("запрос не прошёл — ничего не падает, строка прежняя", o.get("сбой"), [False, "как было"])
    eq("страница «Визы»: под заголовком и на кнопке одна строка, «назад» закрывает раздел", o.get("страница"), ["Визы", ДВА, ДВА, True])
    eq("сохранили срок на странице — число сразу и под заголовком, и на кнопке",
       o.get("сохранил"), ["/api/owner/visas", "Тест-водитель 1", "2027-06-01", ОДИН, ОДИН])
    eq("запоздавший ответ (ушёл до правки) число не портит", o.get("гонка"), [ОДИН, ОДИН])
    eq("страницу не трогали — ответ на кнопку берём", o.get("свежий"), "3 срока в ближайшие 14 дней")
    eq("сроки не подходят — пусто и под заголовком, и на кнопке", o.get("пусто"), ["", ""])
    eq("без ручек владельца — ни запроса, ни падения", o.get("без_ручек"), 0)
    return п


def _раз(src, было, стало):
    assert src.count(было) == 1, f"порча не встала: «{было[:60]}» встречается {src.count(было)} раз"
    return src.replace(было, стало)


ПОДПИСЬ = '  <div class="foot">Нажми на район, чтобы раскрыть детали</div>\n'
КОНЕЦ = '  </button>\n</div>\n\n<!-- ============ PEOPLE ============ -->'
ФИЛЬТР = "!p.abroad && !p.away && p.days != null && p.days <= h"
ВКЛАДКА = "    if(pg === 'offices' && window.ownerApi) vsEntryLoad();          // «Визы» внизу страницы\n"

ПОРЧИ = (
    ("под названием — заглушка «загрузка…»", lambda s: _раз(s, '<i id="visEntryS"></i>', '<i id="visEntryS">загрузка…</i>')),
    ("кнопка открывает не тот раздел", lambda s: _раз(s, """id="visEntry" onclick="accOpen('visas')">""", """id="visEntry" onclick="accOpen('visa')">""")),
    ("кнопка — не последняя: подпись уехала под неё", lambda s: _раз(_раз(s, ПОДПИСЬ, ""), КОНЕЦ, КОНЕЦ.replace("</div>", ПОДПИСЬ + "</div>", 1))),
    ("кнопка без вида двух верхних (crew-entry)", lambda s: _раз(s, '<button class="crew-entry" id="visEntry"', '<button class="foot" id="visEntry"')),
    ("пустая подпись занимает место", lambda s: _раз(s, "#visEntryS:empty{display:none}\n", "")),
    ("вкладка «Районы» строку не тянет", lambda s: _раз(s, ВКЛАДКА, "")),
    ("строку тянет «Учёт», а не «Районы»", lambda s: _раз(s, ВКЛАДКА, ВКЛАДКА.replace("'offices'", "'money'"))),
    ("navTo строку не тянет", lambda s: _раз(s, "  if(pg === 'offices' && window.ownerApi) vsEntryLoad();           // «Визы» внизу «Районов» — и когда сюда пришли не вкладкой\n", "")),
    ("граница срока не в счёте", lambda s: _раз(s, ФИЛЬТР, ФИЛЬТР.replace("p.days <= h", "p.days < h"))),
    ("кто за пределами ОАЭ — в счёте", lambda s: _раз(s, ФИЛЬТР, ФИЛЬТР.replace("!p.abroad && ", ""))),
    ("уехавший — в счёте", lambda s: _раз(s, ФИЛЬТР, ФИЛЬТР.replace("!p.away && ", ""))),
    ("без срока — в счёте", lambda s: _раз(s, ФИЛЬТР, ФИЛЬТР.replace("p.days != null && ", ""))),
    ("склонение перепутано", lambda s: _раз(s, "${n} ${pluralize(n, 'срок', 'срока', 'сроков')} в ближайшие ${h} дней", "${n} ${pluralize(n, 'срок', 'сроков', 'срока')} в ближайшие ${h} дней")),
    ("общий срок — всегда 14", lambda s: _раз(s, "  const h = d.horizon || 14;\n  const n = (d.people", "  const h = 14;\n  const n = (d.people")),
    ("запоздавший ответ берём", lambda s: _раз(s, "if(VS === was) _setText('visEntryS', vsSoonTxt(d));", "_setText('visEntryS', vsSoonTxt(d));")),
    ("ответ пишется не на кнопку", lambda s: _раз(s, "if(VS === was) _setText('visEntryS', vsSoonTxt(d));", "if(VS === was) _setText('accSub', vsSoonTxt(d));")),
    ("строку просят не у той ручки", lambda s: _раз(s, "const d = await ownerApi.ownerFetch('/api/owner/visas');\n    if(VS === was)", "const d = await ownerApi.ownerFetch('/api/owner/visa');\n    if(VS === was)")),
    ("сбой запроса роняет заход на «Районы»", lambda s: _раз(s, "  }catch(e){}\n}\nfunction vsPaint(){", "  }catch(e){ throw e; }\n}\nfunction vsPaint(){")),
    ("страница не обновляет кнопку", lambda s: _раз(s, "  _setText('visEntryS', vsSoonTxt(d));\n  const row = p => {", "  const row = p => {")),
    ("под заголовком страницы — не та строка", lambda s: _раз(s, "  _setText('accSub', vsSoonTxt(d));\n  _setText('visEntryS', vsSoonTxt(d));", "  _setText('accSub', '');\n  _setText('visEntryS', vsSoonTxt(d));")),
)


def main():
    src = open(СТРАНИЦА, encoding="utf-8").read()
    пункты = проверить(src)
    плохо = 0
    for имя, ok, дали, ждём in пункты:
        print(("  ok   " if ok else "  ПРОВАЛ ") + имя + ("" if ok else f": {дали!r} ≠ {ждём!r}"))
        плохо += not ok
    print()
    пойманы = 0
    for имя, порча in ПОРЧИ:
        try:
            упали = [n for n, ok, _, _ in проверить(порча(src)) if not ok]
        except AssertionError as e:
            print(f"  ПРОВАЛ порча «{имя}»: {e}"); плохо += 1; continue
        except Exception as e:
            print(f"  ПРОВАЛ порча «{имя}» оборвала сценарий — это не поимка: {str(e)[:200]}"); плохо += 1; continue
        if упали:
            пойманы += 1
            print(f"  ok   порча «{имя}» поймана пунктом: {упали[0]}" + (f" (+{len(упали) - 1})" if len(упали) > 1 else ""))
        else:
            print(f"  ПРОВАЛ порча «{имя}» не поймана"); плохо += 1
    print()
    if плохо:
        print(f"ПРОВАЛОВ: {плохо}")
        return 1
    print(f"ВСЁ ВЕРНО — пунктов {len(пункты)}, порч поймано {пойманы} из {len(ПОРЧИ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
