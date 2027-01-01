# -*- coding: utf-8 -*-
"""Телефон («Связь») в новом виде: сборка модуля и связка трёх страниц (пакет ChatGPT «AMBAR · Звонки» и
«Дополнение 02», 29–30 дек 2026).

Экраны рисует общий модуль vendor/ambar-calls-ui.js; страницы STAR, оператора и водителя отдают ему события
движка (vendor/ambar-call.js, прежний) и свои действия. Что здесь держится:

  А. Сборка. Файлы пакета — те самые (контрольные суммы); vendor/ambar-calls-ui.js совпадает со сборкой и
     разбирается; кода стенда в ней нет; сам модуль никуда не ходит и звука не играет (звук — у движка),
     в память телефона пишет только три прежних ключа; корень живёт в теневом дереве и ставится один раз.
  Б. Страницы. Три страницы подключают одну сборку одной версии после движка, каждая — своей ролью и
     своими фразами; вход — прежние кнопки; прежних экранов звонков и их функций на страницах нет; слой
     телефона — где стоял прежний экран; окошко свёрнутого звонка — над нижней полосой страницы; жест
     «тап по шапке — наверх» телефон пропускает; у оператора на узком экране (планшет стоя) ряд кнопок шапки
     листается, а «Связь» и меню стоят на месте.
  В. Связка — настоящие функции страниц в node, движок и вид подставные: одно действие вида — один прежний
     вызов движка с прежними словами; события движка уходят виду по одному, по порядку и тем же предметом.
     Оператор: не выбран — движка нет, вид об этом знает; смена оператора закрывает прежнюю связь и
     сбрасывает журнал; вход «Взять звонок» из бота открывает телефон один раз. Водитель: набор только
     голосом, чужую камеру он не включает; дрожь на входящий; сирена нового заказа глохнет на разговор и
     возвращается; смена закрыта — вид знает; страница под телефоном стоит и возвращается на место.
     STAR: связь под именем старшего; страница под телефоном стоит.
  Г. Правила модуля: каждое действие зовёт страницу из одного места; слово о выключенной камере; две
     колонки — оператору от 700×515; колонка журнала 34 % в пределах 318–452; окошко свёрнутого звонка —
     над нижней полосой; «Перезвонить» водителю — только при открытой смене; итог сам уходит через 3,2 с.
  Д. Чуткость: порчи страниц и связки. Поймана — только провалом пункта, а не тем, что прогон упал.

Чего здесь нет и что смотрели в браузере на стенде: вид, движение, размеры экрана, планшет и его поворот,
настоящий разговор двух движков.

    python3 tools/test_calls_ui.py [--без-порч]
"""
import json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(КОРЕНЬ, "tools"))
import build_calls_ui as B                                           # noqa: E402

ФАЙЛЫ = {"star": os.path.join("owner", "index.html"), "оператор": os.path.join("operator", "index.html"),
         "водитель": os.path.join("driver", "index.html"), "связка": os.path.join("calls_ui", "adapter.js"),
         "стили": os.path.join("calls_ui", "host.css"), "модуль": os.path.join("vendor", "ambar-calls-ui.js")}
СТРАНИЦЫ = ("star", "оператор", "водитель")
РОЛЬ = {"star": "star", "оператор": "op", "водитель": "driver"}
ФРАЗЫ = {"star": ["Перезвоню", "Занят"], "оператор": ["Перезвоню", "Занят", "Пишите в заказ"],
         "водитель": ["Перезвоню", "За рулём", "Я на адресе"]}
КНОПКА = {"star": 'id="callBtn" aria-label="Связь" onclick="callOpen()"',
          "оператор": 'id="callBtn" onclick="callOpen()"', "водитель": 'id="hdrCall" onclick="callOpen()"'}
API = {"star": "API STAR", "оператор": "API оператора", "водитель": "API водителя"}
# Код стенда: в коде сборки (стили не в счёт — там остался неиспользуемый .cameraChoice) его быть не должно.
СТЕНД = ("Демо", "демо", "стенда", "demoIncoming", "verifiedSample", "AirPods", "scenario(", "Рингтон",
         "presentTone", "paintWave", "recoverCallLink", "data:image/webp", "Отправить запрос",
         "Запросить камеру", "Отменить запрос", "localPic(", "offerCamera", "cameraDecision", "cameraChoice",
         "people.webp", "supply.webp", "Сценарии", "location.search", "location.hash", "PORTRAITS")
НАРУЖУ = ("fetch(", "XMLHttpRequest", "WebSocket", "sendBeacon", "EventSource", "importScripts", "http://",
          "https://", "new Audio", "AudioContext")
ОПАСНОЕ = ("document.write", "currentScript", "eval(", "new Function", "console.log", "sessionStorage",
           "indexedDB", "document.cookie")
КЛЮЧИ = ["ambar_call_fav", "ambar_call_quick", "ambar_call_seen"]
НАРУЖНЕЕ = ["askMic", "back", "can", "close", "dial", "el", "event", "favs", "isOpen", "log", "mark", "mode", "open",
            "perm", "quick", "reset", "resume", "see", "state", "unread"]
# Действия вида: у каждого в связке модуля одно место вызова (свет гасится ещё и при сбросе звонка).
ДЕЙСТВИЯ = {"dial": 1, "accept": 1, "reject": 1, "hangup": 1, "mute": 1, "camera": 1, "grantCam": 1, "flip": 1,
            "warm": 1, "retry": 1, "cover": 1, "closed": 1, "badge": 1, "haptic": 1, "torch": 2}
# Прежние экраны звонков: этих вызовов на страницах больше нет.
БЫЛО = {"star": ("callPaint(", "callAccept(", "callHangup(", "callDial(", "callMini(", "callTab(", "callPage(",
                 "pipMeasure(", "lampPaint(", "safeToggle(", "caSheet(", "favPaint(", "quickPaint(", "cardPaint("),
        "оператор": ("callPaint(", "callAccept(", "callHangup(", "callDial(", "callMini(", "callTab(", "callPage(",
                     "pipMeasure(", "lampPaint(", "safeToggle(", "caPerson(", "callPaintGrant(", 'id="callOv"',
                     'id="callBar"', "call-lock"),
        "водитель": ("callRender(", "callAccept(", "callHangup(", "callDial(", "callMini(", "callTab(", "callBar(",
                     "callTick(", "pipMeasure(", "lampPaint(", "safeToggle(", "heroHtml(", 'id="callScr"',
                     'id="callBarWrap"', "callbar-on", "call-lock")}
ТАП = "'.tog,.tab,.chip,.cmd-close,.off-card,.dt-row,.lrow,#ambarCalls,#ambarTeam,'"
ЗАМОК_CSS = "body.ca-lock{position:fixed;left:0;right:0;width:100%;overflow:hidden}"

ВСЕГО = [0]


def читать(путь):
    with open(os.path.join(КОРЕНЬ, путь), encoding="utf-8") as f:
        return f.read()


def сверка(тихо=False):
    """→ (провалы, eq): свой список провалов на каждый прогон — порчи идут разом."""
    провалы = []

    def eq(имя, дали, ждём):
        ок = дали == ждём
        ВСЕГО[0] += not тихо
        if not тихо:
            print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
        if not ок:
            провалы.append(имя)
    return провалы, eq


# ── А. сборка ──────────────────────────────────────────────────────────
def сборка(eq, модуль):
    eq("А1 файлы пакета — те самые, все 26", (B.manifest() == B._manifest_file(), len(B.manifest())), (True, 26))
    try:
        js = B.build()
        B.node_check(js)
        ошибка = ""
    except B.BuildError as e:
        js, ошибка = "", str(e)
    eq("А2 сборка собирается и разбирается", ошибка, "")
    eq("А3 vendor/ambar-calls-ui.js совпадает со сборкой", js == модуль, True)
    код = модуль[модуль.index("function instance("):] if "function instance(" in модуль else ""
    eq("А4 кода стенда в сборке нет", [w for w in СТЕНД if w in код], [])
    eq("А5 сам модуль никуда не ходит и звука не играет", [w for w in НАРУЖУ if w in модуль], [])
    eq("А6 опасного в модуле нет", [w for w in ОПАСНОЕ if w in модуль], [])
    eq("А7 в память телефона — только три прежних ключа", sorted(set(re.findall(r"ambar_[a-z_]+", код))), КЛЮЧИ)
    eq("А8 корень — в теневом дереве, ставится один раз",
       ("hostEl.id='ambarCalls'" in модуль, "attachShadow({mode:'open'})" in модуль, "if(made)return made;" in модуль),
       (True, True, True))
    eq("А9 наружу — одно имя с меткой сборки",
       len(re.findall(r"window\.AmbarCallsUI=\{mount:mount,build:'[0-9a-f]{12}'\};", модуль)), 1)
    eq("А10 наружу больше ничего не выставлено", sorted(set(re.findall(r"\bwindow\.([A-Za-z_$][\w$]*)\s*=[^=]", модуль))),
       ["AmbarCallsUI"])


# ── Г. правила модуля — по исходникам связки и стилей ──────────────────
def правила(eq, связка, стили, модуль=None):
    eq("Г1 каждое действие зовёт страницу из одного места",
       {k: len(re.findall(r"hooks\." + k + r"\(", связка)) for k in ДЕЙСТВИЯ}, ДЕЙСТВИЯ)
    m = re.search(r"\nreturn \{\n(.*?)\n\}\n", связка, re.S)
    eq("Г2 что вид отдаёт странице",
       sorted(set(re.findall(r"^ ([a-zA-Z]+)[:(]", m.group(1), re.M))) if m else None, НАРУЖНЕЕ)
    eq("Г3 слово о выключенной камере: вид помнит последнее сам",
       ("let camSaid=null" in связка, "function resetFacts(){camSaid=null;" in связка,
        "const had=camSaid===null?camFree():camSaid" in связка, "camSaid=!!d.on" in связка),
       (True, True, True, True))
    eq("Г4 две колонки — оператору, от 700×515", "let wide=role==='op'&&W>=700&&(H>=515||tablet!==0)" in связка, True)
    eq("Г5 окошко свёрнутого звонка — над нижней полосой страницы",
       (":host{" in стили and "--bar:0px}" in стили,
        "#ap27.closed .device .stage.hasmini .compact .tinyvideo.audioWindow.br{bottom:calc(var(--bar) + 14px)}" in стили),
       (True, True))
    eq("Г6 закрытый телефон не перехватывает касания страницы",
       ("#ap27{position:absolute;inset:0;margin:0;pointer-events:none" in стили,
        "#ap27:not(.closed) .device{pointer-events:auto}" in стили, "#ap27.closed .session{pointer-events:auto}" in стили),
       (True, True, True))
    if модуль is not None:
        eq("Г7 колонка журнала — 34 % в пределах 318–452", "--call-list:clamp(318px,34%,452px)" in модуль, True)
        eq("Г8 «Перезвонить» водителю — только при открытой смене", "(role!=='driver'||shift)" in модуль, True)
        eq("Г9 итог сам уходит через 3,2 с", "const returnAfter=3200" in модуль, True)
        eq("Г10 «Сначала выберите оператора» — слова вида", модуль.count("Сначала выберите оператора"), 1)


# ── Б. страницы ────────────────────────────────────────────────────────
def _слой(css, правило):
    m = re.search(r"^" + re.escape(правило) + r"\{[^}]*?z-index:(\d+)", css, re.M)
    return int(m.group(1)) if m else None


def _тело(src, имя):
    try:
        return _функция(src, имя)
    except ValueError:
        return ""


def страницы(eq, тексты):
    версии = {}
    for кто in СТРАНИЦЫ:
        t = тексты[кто]
        в = re.findall(r'<script src="/vendor/ambar-calls-ui\.js\?v=(\d+)"></script>', t)
        версии[кто] = в
        движок = t.find('<script src="/vendor/ambar-call.js?v=')
        eq(f"Б1 {кто}: модуль подключён один раз, после движка",
           (len(в), t.count("ambar-calls-ui.js?v="), 0 <= движок < t.find('<script src="/vendor/ambar-calls-ui.js?v=')),
           (1, 1, True))
        eq(f"Б2 {кто}: вид ставится в одном месте, своей ролью",
           (t.count("AmbarCallsUI.mount("), re.findall(r"^      role: '([a-z]+)',$", t, re.M)), (1, [РОЛЬ[кто]]))
        eq(f"Б3 {кто}: вход — прежняя кнопка", t.count(КНОПКА[кто]), 1)
        eq(f"Б4 {кто}: прежних экранов звонков нет", [w for w in БЫЛО[кто] if w in t], [])
        eq(f"Б5 {кто}: «тап по шапке — наверх» телефон пропускает", t.count(ТАП), 1)
        eq(f"Б6 {кто}: закрытый телефон и свёрнутый звонок — под листами страницы",
           t.count("#ambarCalls[data-mode=off],#ambarCalls[data-mode=bar]{z-index:150}"), 1)
    eq("Б7 версия модуля одна на трёх страницах", len({tuple(v) for v in версии.values()}), 1)

    st, оп, вд = тексты["star"], тексты["оператор"], тексты["водитель"]
    eq("Б8 STAR: слои телефона и вызова",
       (st.count("#ambarCalls[data-mode=page]{z-index:200}"), st.count("#ambarCalls[data-mode=call]{z-index:400}")), (1, 1))
    eq("Б9 STAR: окошко свёрнутого звонка — над панелью вкладок",
       st.count("#ambarCalls{--bar:calc(68px + var(--safe-bottom))}"), 1)
    eq("Б10 STAR: страница под телефоном закрепляется", st.count(ЗАМОК_CSS), 1)

    лист, игра = _слой(оп, ".ov"), _слой(оп, "html.hid-boot #ambarPlay")
    тел = re.search(r"^#ambarCalls\[data-mode=page\]\{z-index:(\d+)\}$", оп, re.M)
    выз = re.search(r"^#ambarCalls\[data-mode=call\]\{z-index:(\d+)\}$", оп, re.M)
    eq("Б11 оператор: телефон выше листов, вызов ниже скрытого режима",
       bool(тел and выз and лист and игра and лист < int(тел.group(1)) < int(выз.group(1)) < игра), True)
    eq("Б12 оператор: окошко свёрнутого звонка — над полосой чека",
       len(re.findall(r"^@media \(max-width:640px\)\{\n  #ambarCalls\{--bar:calc\(58px \+ var\(--safe-bottom\)\)\}\n\}$", оп, re.M)), 1)
    eq("Б13 оператор: открытый телефон — открытое окно для панели",
       ".ov.show,.sup-ov.show,.fd-ov.show,#ambarCalls[data-mode=page],#ambarCalls[data-mode=call]" in _тело(оп, "_busy"), True)
    eq("Б14 оператор: скрытый режим закрывает телефон", "callHush();" in _тело(оп, "paintPanic"), True)
    eq("Б15 оператор: связь поднимается при выборе оператора", "callInit()" in _тело(оп, "pickOp"), True)
    i = оп.find('<div class="hdr-grp hdr-ctx">'); j = оп.find("      </div>\n", i)
    k, m = оп.find('id="callBtn"'), оп.find('id="hdrMore" onclick="moreOpen()"')
    eq("Б22 оператор: «Связь» стоит за листаемой группой кнопок, перед меню",
       0 <= i < j < k < m and "<div" not in оп[j:k], True)
    eq("Б23 оператор: ряд кнопок шапки листается, «Связь» и меню не сжимаются",
       (len(re.findall(r"^@media \(min-width:641px\)\{\n  \.hdr > div:first-child,\.hdr-grp\.alerts,#callBtn\{flex:0 0 auto\}\n"
                       r"  \.hdr-right\{min-width:0\}\n  \.hdr-ctx\{flex:0 1 auto;min-width:0;overflow-x:auto;", оп, re.M)),
        оп.count("#hdrMore{display:flex;margin-left:auto;flex-shrink:0}")), (1, 1))

    заказ, вход, игра = _слой(вд, ".inc"), _слой(вд, "#ambarPlay"), _слой(вд, "html.hid-boot #ambarPlay")
    тел = re.search(r"^#ambarCalls\[data-mode=page\],#ambarCalls\[data-mode=call\]\{z-index:(\d+)\}$", вд, re.M)
    eq("Б16 водитель: телефон и вызов выше карточки заказа, ниже скрытого режима",
       bool(тел and заказ and вход and игра and заказ < int(тел.group(1)) < вход < игра), True)
    eq("Б17 водитель: окошко свёрнутого звонка — над панелью вкладок",
       вд.count("#ambarCalls{--bar:calc(67px + var(--safe-bottom))}"), 1)
    eq("Б18 водитель: страница под телефоном закрепляется", вд.count(ЗАМОК_CSS), 1)
    eq("Б19 водитель: смена сменилась — вид узнаёт", "  if(typeof callShift === 'function') callShift();\n" in _тело(вд, "shPaint"), True)
    eq("Б20 водитель: отъезд опускает штору, а она закрывает связь",
       ("  paintPanic();\n" in _тело(вд, "goneSet"), "    try{ callHush(); }catch(e){}\n" in _тело(вд, "paintPanic")), (True, True))
    eq("Б21 водитель: трубка в шапке — с точкой связи и числом",
       (вд.count('id="hdrCallDot"'), вд.count('id="hdrCallN"'), вд.count(".hdr-call.on .hdr-call-dot{display:block}")),
       (1, 1, 1))


# ── В. связка страниц в node ───────────────────────────────────────────
def _функция(src, имя):
    m = re.search(r"^(?:async )?function " + re.escape(имя) + r"\(", src, re.M)
    if not m:
        raise ValueError("нет функции " + имя)
    s = src[m.start():]
    первая = s.split("\n", 1)[0]
    if первая.rstrip().endswith("}"):
        return первая
    return s[:s.index("\n}\n") + 2]


def _строка(src, начало):
    ms = re.findall(r"^" + re.escape(начало) + r".*$", src, re.M)
    if len(ms) != 1:
        raise ValueError(f"строка «{начало}» встречается {len(ms)} раз")
    return ms[0]


def _вход(src):
    ms = re.findall(r"^try\{\n  const _p = new URLSearchParams\(location\.search\)\.get\('call'\)\n(?:.*\n){1,4}?\}catch\(e\)\{\}$",
                    src, re.M)
    if len(ms) != 1:
        raise ValueError(f"вход из бота встречается {len(ms)} раз")
    return ms[0]


# Раздел «Контакты · Звонки · Чаты» здесь не загружен: проверяется прежняя дорога звонков. С разделом —
# tools/test_team_ui.py.
РАЗДЕЛ = (("строка", "let TEAM = null;"), ("функция", "teamUi"), ("строка", "let CALL_MISS = 0, TEAM_NEW = 0;"),
          ("функция", "callMark"))
КУСКИ = {
    "оператор": (("строка", "let CALL = null;"), ("строка", "let CALLS = null;"), ("строка", "let _callAs = '';"),
                 ("строка", "const CALL_SAYS = "), ("строка", "let _callWanted = false;"), ("вход",), *РАЗДЕЛ,
                 ("строка", "let _teamWanted = false;"),
                 ("функция", "callInit"), ("функция", "callEvent"), ("функция", "callBadge"), ("функция", "_hap"),
                 ("строка", "const CALL_HAP = "), ("функция", "callsUi"), ("функция", "callOpen")),
    "водитель": (("строка", "const cel = id =>"), ("строка", "let CALL = null;"), ("строка", "let CALLS = null;"),
                 ("строка", "let _callWanted = false;"), ("строка", "const CALL_SAYS = "), ("вход",), *РАЗДЕЛ,
                 ("функция", "callInit"), ("функция", "callEvent"), ("строка", "let _buzzT = null;"),
                 ("функция", "callBuzz"), ("функция", "caSync"), ("строка", "let CA_SCROLL = 0;"), ("функция", "caLock"),
                 ("функция", "callBadge"), ("функция", "_hap"), ("строка", "const CALL_HAP = "),
                 ("функция", "callsUi"), ("функция", "callShift"), ("функция", "callOpen")),
    "star": (("строка", "let CALL = null;"), ("строка", "let CALLS = null;"), ("строка", "const CALL_SAYS = "),
             ("строка", "const _cq = id =>"), ("строка", "var HUB = {"), *РАЗДЕЛ, ("функция", "callInit"), ("функция", "callEvent"),
             ("функция", "callBadge"), ("функция", "caSync"), ("строка", "let CA_SCROLL = 0;"), ("функция", "caLock"),
             ("функция", "_hap"), ("строка", "const CALL_HAP = "), ("функция", "callsUi"), ("функция", "callOpen")),
}

JS = r"""
const vm = require('vm');
const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const out = {};
const ДВИЖОК = ['new', 'connect', 'close', 'dial', 'accept', 'reject', 'hangup', 'mute', 'camera', 'flip', 'torch',
                'allowCam', 'warmMic'];
const РЯД = () => [['ready', {}], ['ring', {peer: 'Артём'}], ['talking', {}], ['ended', {why: 'hangup'}], ['ring', {}],
                   ['failed', {why: 'busy', keep: true}], ['failed', {why: 'drop'}], ['offline', {}]];

// Страница без браузера: движок и вид подставные, всё, что они услышали, — в LOG.
function мир(нач){
  нач = нач || {};
  const LOG = [], MOUNTS = [], T = {id: 0, живые: new Map()}, слой = {is: 'off'};
  const cls = () => { const s = new Set(); return {
    add(x){ s.add(x); }, remove(x){ s.delete(x); },
    toggle(x, on){ if(on === undefined) on = !s.has(x); if(on) s.add(x); else s.delete(x); return on; },
    contains: x => s.has(x), list: () => [...s].sort()}; };
  const эл = {};
  for(const id of ['callBtn', 'callLbl', 'callBtnBadge', 'hdrCall', 'hdrCallN', 'hdrCallDot'])
    эл[id] = {id, textContent: '', style: {}, classList: cls()};
  const body = {classList: cls(), style: {}}, scroller = {scrollTop: 0};
  const document = {getElementById: id => эл[id] || null, body, scrollingElement: scroller};
  class AmbarCall {
    constructor(o){ this.o = o; LOG.push(['new', o.api, 'as' in o ? o.as : null, o.initData, typeof o.on]); }
    connect(){ LOG.push(['connect']); }
    close(){ LOG.push(['close']); }
    dial(k, o, v){ LOG.push(['dial', k, o, v]); return Promise.resolve(); }
    accept(){ LOG.push(['accept']); return Promise.resolve(); }
    reject(s){ LOG.push(['reject', s]); }
    hangup(){ LOG.push(['hangup']); }
    mute(on){ LOG.push(['mute', on]); return on ? 'движок: выключен' : 'движок: включён'; }
    camera(on){ LOG.push(['camera', on]); return Promise.resolve('движок: камера'); }
    flip(){ LOG.push(['flip']); return 'движок: поворот'; }
    torch(on){ LOG.push(['torch', on]); return 'движок: свет'; }
    allowCam(on, f){ LOG.push(['allowCam', on, f]); }
    warmMic(){ LOG.push(['warmMic']); return 'движок: микрофон'; }
  }
  const VIEW = {
    event(t, d){ LOG.push(['вид.event', t, d]); }, open(){ LOG.push(['вид.open']); },
    close(){ LOG.push(['вид.close']); }, state(s){ LOG.push(['вид.state', JSON.stringify(s)]); },
    reset(){ LOG.push(['вид.reset']); }, mode: () => слой.is};
  const ctx = {
    document, URLSearchParams,
    console: {warn(){ LOG.push(['warn', [...arguments].map(String).join(' ')]); }, log(){}},
    tg: {initData: 'ПОДПИСЬ', initDataUnsafe: нач.start ? {start_param: нач.start} : {},
         HapticFeedback: {selectionChanged(){ LOG.push(['отдача', 'sel']); },
                          notificationOccurred(x){ LOG.push(['отдача', 'note', x]); },
                          impactOccurred(x){ LOG.push(['отдача', 'impact', x]); }}},
    Telegram: {WebApp: {initData: 'ПОДПИСЬ'}},
    location: {search: нач.search || ''},
    navigator: {vibrate(){ LOG.push(['vibrate']); return true; }},
    setInterval(f, ms){ const id = ++T.id; T.живые.set(id, f); LOG.push(['setInterval', ms]); return id; },
    clearInterval(id){ if(T.живые.delete(id)) LOG.push(['clearInterval']); },
    toast(t){ LOG.push(['toast', t]); }, _toast(t){ LOG.push(['toast', t]); },
    AmbarCall: нач.нетДвижка ? null : AmbarCall,
    AmbarCallsUI: нач.нетВида ? null : {mount(o){ MOUNTS.push(o); LOG.push(['mount', o.role]); return VIEW; }},
    opApi: {AMBAR_API: 'API оператора'}, drvApi: {AMBAR_API: 'API водителя'}, ownerApi: {AMBAR_API: 'API STAR'},
    _meName: () => 'Старший',
    $: id => document.getElementById(id),
    curOp: 'curOp' in нач ? нач.curOp : 'Олеся',
    SH: 'SH' in нач ? нач.SH : {opened: true, closed: false},
    _ac: 'ac' in нач ? нач.ac : null,
    PANIC: false, HIDE: false, GONE: false,
  };
  ctx.window = ctx; ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(D.куски + '\n;globalThis.__в = () => ({CALL, CALLS});', ctx);
  return {ctx, LOG, MOUNTS, T, эл, body, scroller, слой, взять: () => ctx.__в(),
          с(){ const n = LOG.length; return виды => LOG.slice(n).filter(x => (виды || ДВИЖОК).includes(x[0])); }};
}

// Каждое действие вида — что услышал движок.
function действия(m){
  const h = m.MOUNTS[0].hooks; let ч;
  ч = m.с(); h.dial('чел:7', true);  out['набор с видео'] = ч();
  ч = m.с(); h.dial('чел:7', false); out['набор голосом'] = ч();
  ч = m.с(); h.dial();               out['набор без ключа'] = ч();
  ч = m.с(); h.accept();             out['ответ'] = ч();
  ч = m.с(); h.reject('Занят');      out['отклонение фразой'] = ч();
  ч = m.с(); h.reject();             out['отклонение без слов'] = ч();
  ч = m.с(); h.hangup();             out['отбой'] = ч();
  ч = m.с(); { const r = [h.mute(true), h.mute(false)]; out['микрофон'] = [ч(), r]; }
  ч = m.с(); { const p = h.camera(true); out['камера'] = [ч(), !!p && typeof p.then === 'function']; }
  ч = m.с(); { const r = h.flip(); out['поворот камеры'] = [ч(), r]; }
  ч = m.с(); { const r = h.torch(true); out['свет'] = [ч(), r]; }
  ч = m.с(); if(h.grantCam){ h.grantCam(true); h.grantCam(false); }
  out['камера водителя'] = h.grantCam ? ч() : 'нет такого действия';
  ч = m.с(); { const r = h.warm(); out['микрофон заранее'] = [ч(), r]; }
  ч = m.с(); h.retry();              out['повтор связи'] = ч();
  const отдача = k => { const n = m.LOG.length; h.haptic(k); return m.LOG.slice(n).filter(x => x[0] === 'отдача').map(x => x.slice(1).join(':')).join('+'); };
  out['отдача'] = ['selection', 'light', 'medium', 'heavy', 'soft', 'rigid', 'success', 'warning', 'error', 'неизвестная'].map(отдача);
  out['фразы'] = m.MOUNTS[0].replies;
  out['роль'] = m.MOUNTS[0].role;
  out['значок считает страница'] = h.badge === m.ctx.callBadge;
  out['вид берёт движок у страницы'] = m.MOUNTS[0].engine() === m.взять().CALL;
}

function безДвижка(m){
  const h = m.MOUNTS[0].hooks, ч = m.с();
  const r = [h.dial('чел:7', false), h.accept(), h.reject('x'), h.hangup(), h.mute(true), h.camera(true), h.flip(),
             h.torch(true), h.grantCam ? h.grantCam(true) : undefined, h.warm(), h.retry()];
  out['без движка: ничего не уходит и не падает'] =
    [ч().length, r.map(x => x === undefined ? 'нет' : x === null ? 'пусто' : x)];
  out['без движка: что сказано человеку'] = ч(['toast']);
}

function события(m, кнопка){
  m.ctx.callInit();
  const ряд = РЯД(), знак = [];
  for(const [t, d] of ряд){ m.ctx.callEvent(t, d); знак.push(m.эл[кнопка].classList.list().join(' ')); }
  out['события: знак на кнопке'] = знак;
  const ушло = m.LOG.filter(x => x[0] === 'вид.event');
  out['события: виду — по одному, по порядку, тем же предметом'] =
    [ушло.map(x => x[1]), ушло.length === ряд.length && ушло.every((x, i) => x[2] === ряд[i][1])];
  m.ctx.callEvent('ended');
  out['событие без данных доходит пустым предметом'] = JSON.stringify(m.LOG.filter(x => x[0] === 'вид.event').slice(-1)[0][2]);
}

function вход(нач){
  const r = {};
  for(const [имя, доп] of [['?call=1', {search: '?call=1'}], ['start_param', {start: 'call'}], ['обычный вход', {}]]){
    const m = мир(Object.assign({}, нач, доп)); m.ctx.callInit();
    m.ctx.callEvent('ready', {}); m.ctx.callEvent('ready', {});
    r[имя] = m.LOG.filter(x => x[0] === 'вид.open').length;
  }
  out['вход «Взять звонок» из бота открывает телефон один раз'] = r;
}

function замок(m){
  const хуки = m.MOUNTS[0].hooks, b = m.body, s = m.scroller, шаг = [];
  if(!хуки.cover){ out['страница под телефоном стоит и возвращается на место'] = 'нет такого действия'; return; }
  const h = {cover: вид => { m.слой.is = вид; хуки.cover(вид); }};   // слой меняет вид, страница его спрашивает
  s.scrollTop = 240;
  h.cover('page'); шаг.push([b.classList.list(), b.style.top, s.scrollTop]); s.scrollTop = 0;
  h.cover('call'); шаг.push([b.classList.list(), b.style.top]);
  h.cover('bar');  шаг.push([b.classList.list(), b.style.top, s.scrollTop]);
  s.scrollTop = 300;
  h.cover('off');  шаг.push([b.classList.list(), b.style.top, s.scrollTop]);
  h.cover('call'); шаг.push([b.classList.list(), b.style.top]); s.scrollTop = 0;
  h.cover('off');  шаг.push([b.classList.list(), b.style.top, s.scrollTop]);
  out['страница под телефоном стоит и возвращается на место'] = шаг;
}

let m, ч;
if(D.кто === 'оператор'){
  m = мир({curOp: ''}); m.ctx.callInit();
  out['не выбран: вид стоит, движка нет'] = [m.MOUNTS.length, m.LOG.filter(x => x[0] === 'new').length, m.взять().CALL === null];
  out['не выбран: вид об этом знает'] = m.LOG.filter(x => x[0] === 'вид.state').map(x => x[1]).slice(-1);
  ч = m.с(); m.ctx.callOpen();
  out['не выбран: телефон открывается'] = ч(['вид.open', 'toast', 'new']);
  безДвижка(m);
  m = мир({curOp: 'Олеся'}); m.ctx.callInit();
  out['движок создан прежними словами'] = m.LOG.filter(x => ДВИЖОК.includes(x[0]));
  out['события движка идут в callEvent'] = m.взять().CALL.o.on === m.ctx.callEvent;
  out['выбран: вид знает'] = m.LOG.filter(x => x[0] === 'вид.state').map(x => x[1]).slice(-1);
  ч = m.с(); m.ctx.callInit(); m.ctx.callInit();
  out['связь второй раз не поднимается'] = ч();
  out['вид один на страницу'] = m.MOUNTS.length;
  действия(m);
  const старый = m.взять().CALL;
  ч = m.с(); m.ctx.curOp = 'Жанна'; m.ctx.callInit();
  out['смена оператора: прежняя связь закрыта, журнал сброшен, новая — под новым именем'] = ч(ДВИЖОК.concat(['вид.reset']));
  out['смена оператора: вид берёт новый движок'] = [m.MOUNTS[0].engine() === m.взять().CALL, m.взять().CALL !== старый];
  ч = m.с(); m.ctx.callOpen();
  out['открыть телефон'] = ч(['вид.open', 'toast', 'new', 'connect']);
  m.ctx.callBadge(3); const а = [m.эл.callLbl.textContent, m.эл.callBtn.classList.list()];
  m.ctx.callBadge(0); out['значок пропущенных'] = [а, [m.эл.callLbl.textContent, m.эл.callBtn.classList.list()]];
  out['замка страницы нет: страница оператора не прокручивается'] = 'cover' in m.MOUNTS[0].hooks;
  события(мир({curOp: 'Олеся'}), 'callBtn');
  вход({curOp: 'Олеся'});
  m = мир({curOp: 'Олеся', нетВида: true}); m.ctx.callInit(); m.ctx.callEvent('ring', {}); ч = m.с(); m.ctx.callOpen();
  out['вид не загрузился: связь держится, человеку сказано'] =
    [m.LOG.filter(x => x[0] === 'new').length, ч(['toast']), m.эл.callBtn.classList.list()];
}
if(D.кто === 'водитель'){
  m = мир(); m.ctx.callInit();
  out['движок создан прежними словами'] = m.LOG.filter(x => ДВИЖОК.includes(x[0]));
  out['события движка идут в callEvent'] = m.взять().CALL.o.on === m.ctx.callEvent;
  ч = m.с(); m.ctx.callInit(); m.ctx.callInit();
  out['связь второй раз не поднимается'] = ч();
  out['вид один на страницу'] = m.MOUNTS.length;
  действия(m);
  ч = m.с(); m.ctx.callOpen();
  out['открыть телефон'] = ч(['вид.open', 'toast', 'new', 'connect']);
  { const n = m.эл.hdrCallN, вид = () => [n.textContent, n.style.display], шаг = [];
    m.ctx.callBadge(12); шаг.push(вид()); m.ctx.callBadge(4); шаг.push(вид()); m.ctx.callBadge(0); шаг.push(вид());
    out['значок пропущенных'] = шаг; }
  замок(m);
  m = мир({нетДвижка: true}); m.ctx.callInit(); m.ctx.callsUi(); безДвижка(m);
  // точка связи на трубке, дрожь и сирена нового заказа
  const ac = {state: 'running', suspend(){ this.state = 'suspended'; }, resume(){ this.state = 'running'; }};
  m = мир({ac}); m.ctx.callInit();
  { const ряд = РЯД(), знак = [];
    for(const [t, d] of ряд){ m.ctx.callEvent(t, d); знак.push([m.эл.hdrCall.classList.list().join(' '), m.T.живые.size, ac.state]); }
    out['события: точка связи, дрожь, сирена'] = знак;
    const ушло = m.LOG.filter(x => x[0] === 'вид.event');
    out['события: виду — по одному, по порядку, тем же предметом'] =
      [ушло.map(x => x[1]), ушло.length === ряд.length && ушло.every((x, i) => x[2] === ряд[i][1])];
    m.ctx.callEvent('ended');
    out['событие без данных доходит пустым предметом'] = JSON.stringify(m.LOG.filter(x => x[0] === 'вид.event').slice(-1)[0][2]); }
  m = мир(); m.ctx.callInit(); ч = m.с(); m.ctx.callEvent('ring', {}); m.ctx.callEvent('ring', {});
  out['дрожь: один отсчёт на входящий, телефон дрожит сразу'] =
    [ч(['setInterval']), ч(['vibrate']).length, ч(['отдача']).map(x => x.slice(1).join(':'))];
  ч = m.с(); m.ctx.callEvent('talking', {});
  out['ответили: дрожь снята, один толчок'] = [ч(['clearInterval']).length, m.T.живые.size, ч(['отдача']).map(x => x.slice(1).join(':'))];
  m = мир({ac: null}); m.ctx.callInit(); m.ctx.callEvent('talking', {}); m.ctx.callEvent('ended', {});
  out['сирены ещё нет: разговор не падает'] = m.LOG.filter(x => x[0] === 'вид.event').map(x => x[1]);
  // смена
  m = мир({SH: {opened: false, closed: false}}); m.ctx.callInit();
  { const сост = () => m.LOG.filter(x => x[0] === 'вид.state').map(x => x[1]);
    const с1 = сост().slice(-1);
    m.ctx.SH = {opened: true, closed: false}; m.ctx.callShift(); const с2 = сост().slice(-1);
    m.ctx.SH = {opened: true, closed: true};  m.ctx.callShift(); const с3 = сост().slice(-1);
    const n = сост().length; m.ctx.SH = null; m.ctx.callShift();
    out['смена: вид знает, открыта ли она'] = [с1, с2, с3, сост().length - n]; }
  m = мир({нетВида: true}); m.ctx.callShift(); m.ctx.callInit(); m.ctx.callEvent('ring', {}); ч = m.с(); m.ctx.callOpen();
  out['вид не загрузился: связь держится, человеку сказано'] = [m.LOG.filter(x => x[0] === 'new').length, ч(['toast']), m.T.живые.size];
  вход({});
}
if(D.кто === 'star'){
  m = мир(); m.ctx.callInit();
  out['движок создан прежними словами'] = m.LOG.filter(x => ДВИЖОК.includes(x[0]));
  out['события движка идут в callEvent'] = m.взять().CALL.o.on === m.ctx.callEvent;
  ч = m.с(); m.ctx.callInit(); m.ctx.callInit();
  out['связь второй раз не поднимается'] = ч();
  out['вид один на страницу'] = m.MOUNTS.length;
  действия(m);
  ч = m.с(); m.ctx.callOpen();
  out['открыть телефон'] = ч(['вид.open', 'toast', 'new', 'connect']);
  { const n = m.эл.callBtnBadge, вид = () => [n.textContent, n.style.display], шаг = [];
    m.ctx.callBadge(12); шаг.push(вид()); m.ctx.callBadge(4); шаг.push(вид()); m.ctx.callBadge(0); шаг.push(вид());
    out['значок пропущенных'] = шаг; }
  замок(m);
  m = мир({нетДвижка: true}); m.ctx.callInit(); m.ctx.callsUi(); безДвижка(m);
  события(мир(), 'callBtn');
  m = мир({нетВида: true}); m.ctx.callInit(); m.ctx.callEvent('ring', {}); ч = m.с(); m.ctx.callOpen();
  out['вид не загрузился: связь держится, человеку сказано'] =
    [m.LOG.filter(x => x[0] === 'new').length, ч(['toast']), m.эл.callBtn.classList.list()];
}
console.log(JSON.stringify(out));
"""


def исполнить(кто, src):
    try:
        части = []
        for вид, *имя in КУСКИ[кто]:
            части.append(_строка(src, имя[0]) if вид == "строка" else _вход(src) if вид == "вход" else _функция(src, имя[0]))
    except ValueError as e:
        return None, f"куски страницы не найдены: {e}"
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "t.js")
        with open(f, "w", encoding="utf-8") as h:
            h.write(JS)
        r = subprocess.run(["node", f], input=json.dumps({"кто": кто, "куски": "\n".join(части)}),
                           capture_output=True, text=True, timeout=60)
    if r.returncode:
        return None, r.stderr[-700:]
    return json.loads(r.stdout), ""


ОТДАЧА = ["sel", "impact:light", "impact:medium", "impact:heavy", "impact:soft", "impact:rigid", "note:success", "note:warning", "note:error",
          "impact:light"]
РЯД = ["ready", "ring", "talking", "ended", "ring", "failed", "failed", "offline"]


def связка(eq, кто, o):
    п = f"В {кто}: "
    имя = {"star": "Старший", "оператор": "Олеся", "водитель": None}[кто]
    видео = кто != "водитель"
    eq(п + "движок создан прежними словами", o["движок создан прежними словами"],
       [["new", API[кто], имя, "ПОДПИСЬ", "function"], ["connect"]])
    eq(п + "события движка идут в callEvent страницы", o["события движка идут в callEvent"], True)
    eq(п + "связь второй раз не поднимается", o["связь второй раз не поднимается"], [])
    eq(п + "вид один на страницу, своей ролью и своими фразами",
       (o["вид один на страницу"], o["роль"], o["фразы"]), (1, РОЛЬ[кто], ФРАЗЫ[кто]))
    eq(п + "вид берёт движок у страницы", o["вид берёт движок у страницы"], True)
    eq(п + ("набор с видео — один вызов, с видео" if видео else "набор — только голосом, что бы ни просили"),
       o["набор с видео"], [["dial", "чел:7", "", видео]])
    eq(п + "набор голосом — один вызов", o["набор голосом"], [["dial", "чел:7", "", False]])
    eq(п + "набор без ключа — пустой ключ, не пропуск", o["набор без ключа"], [["dial", "", "", False]])
    eq(п + "ответ — один вызов", o["ответ"], [["accept"]])
    eq(п + "отклонение фразой — фраза доходит", o["отклонение фразой"], [["reject", "Занят"]])
    eq(п + "отклонение красной трубкой — без слов", o["отклонение без слов"], [["reject", ""]])
    eq(п + "отбой — один вызов", o["отбой"], [["hangup"]])
    eq(п + "микрофон — слово движка, а не своё", o["микрофон"],
       [[["mute", True], ["mute", False]], ["движок: выключен", "движок: включён"]])
    eq(п + "камера — один вызов, обещание движка отдаётся виду", o["камера"], [[["camera", True]], True])
    eq(п + "поворот камеры — один вызов", o["поворот камеры"], [[["flip"]], "движок: поворот"])
    eq(п + "свет — один вызов", o["свет"], [[["torch", True]], "движок: свет"])
    eq(п + ("камеру водителя включает и выключает сам" if видео else "чужую камеру водитель не включает"),
       o["камера водителя"], [["allowCam", True, True], ["allowCam", False, True]] if видео else "нет такого действия")
    eq(п + "микрофон заранее — прежний вызов", o["микрофон заранее"], [[["warmMic"]], "движок: микрофон"])
    eq(п + "повтор связи — переподключение того же движка", o["повтор связи"], [["connect"]])
    eq(п + "отдача — девять видов, каждый своим", o["отдача"], ОТДАЧА)
    eq(п + "значок пропущенных считает вид, рисует страница", o["значок считает страница"], True)
    eq(п + "открыть телефон — связь не трогает", o["открыть телефон"], [["вид.open"]])
    eq(п + "события: виду — по одному, по порядку, тем же предметом",
       o["события: виду — по одному, по порядку, тем же предметом"], [РЯД, True])
    eq(п + "событие без данных доходит пустым предметом", o["событие без данных доходит пустым предметом"], "{}")
    eq(п + "без движка: ничего не уходит и не падает", o["без движка: ничего не уходит и не падает"],
       [0, ["нет", "нет", "нет", "нет", True, "пусто", "пусто", "пусто", "нет", "пусто", "нет"]])
    eq(п + "без движка: что сказано человеку", o["без движка: что сказано человеку"],
       [] if кто == "star" else [["toast", "Связь недоступна"]])
    if кто == "оператор":
        eq(п + "не выбран — вид стоит, движка нет", o["не выбран: вид стоит, движка нет"], [1, 0, True])
        eq(п + "не выбран — вид об этом знает", o["не выбран: вид об этом знает"], ['{"pick":true}'])
        eq(п + "не выбран — телефон всё равно открывается", o["не выбран: телефон открывается"], [["вид.open"]])
        eq(п + "выбран — вид знает", o["выбран: вид знает"], ['{"pick":false}'])
        eq(п + "смена оператора: прежняя связь закрыта, журнал сброшен, новая — под новым именем",
           o["смена оператора: прежняя связь закрыта, журнал сброшен, новая — под новым именем"],
           [["close"], ["вид.reset"], ["new", API[кто], "Жанна", "ПОДПИСЬ", "function"], ["connect"]])
        eq(п + "смена оператора: вид берёт новый движок", o["смена оператора: вид берёт новый движок"], [True, True])
        eq(п + "значок пропущенных — числом в подписи и цветом", o["значок пропущенных"],
           [["Связь · 3", ["has-missed"]], ["Связь", []]])
        eq(п + "замка страницы нет: она не прокручивается", o["замка страницы нет: страница оператора не прокручивается"], False)
    if кто in ("оператор", "star"):
        eq(п + "кнопка мигает, пока звонят, и только пока звонят", o["события: знак на кнопке"],
           ["", "ringing", "ringing", "", "ringing", "ringing", "", ""])
        eq(п + "вид не загрузился: связь держится, человеку сказано",
           o["вид не загрузился: связь держится, человеку сказано"], [1, [["toast", "Связь недоступна"]], ["ringing"]])
    if кто in ("оператор", "водитель"):
        eq(п + "вход «Взять звонок» из бота открывает телефон один раз",
           o["вход «Взять звонок» из бота открывает телефон один раз"], {"?call=1": 1, "start_param": 1, "обычный вход": 0})
    if кто in ("водитель", "star"):
        eq(п + "значок пропущенных — числом на трубке", o["значок пропущенных"],
           [["9+", "flex"], ["4", "flex"], ["0", "none"]])
        eq(п + "страница под телефоном стоит и возвращается на место",
           o["страница под телефоном стоит и возвращается на место"],
           [[["ca-lock"], "-240px", 240], [["ca-lock"], "-240px"], [[], "", 240], [[], "", 300],
            [["ca-lock"], "-300px"], [[], "", 300]])
    if кто == "водитель":
        eq(п + "точка связи, дрожь и сирена — по событиям движка", o["события: точка связи, дрожь, сирена"],
           [["on", 0, "running"], ["on", 1, "running"], ["on", 0, "suspended"], ["on", 0, "running"],
            ["on", 1, "running"], ["on", 1, "running"], ["on", 0, "running"], ["", 0, "running"]])
        eq(п + "дрожь: один отсчёт на входящий, телефон дрожит сразу",
           o["дрожь: один отсчёт на входящий, телефон дрожит сразу"], [[["setInterval", 2200]], 1, ["note:warning"]])
        eq(п + "ответили: дрожь снята, один толчок", o["ответили: дрожь снята, один толчок"], [1, 0, ["impact:medium"]])
        eq(п + "сирены ещё нет: разговор не падает", o["сирены ещё нет: разговор не падает"], ["talking", "ended"])
        eq(п + "смена: вид знает, открыта ли она", o["смена: вид знает, открыта ли она"],
           [['{"shift":false}'], ['{"shift":true}'], ['{"shift":false}'], 0])
        eq(п + "вид не загрузился: связь держится, человеку сказано",
           o["вид не загрузился: связь держится, человеку сказано"], [1, [["toast", "Связь недоступна"]], 1])


# ── Д. порчи ───────────────────────────────────────────────────────────
def порчи(тексты):
    вер = {кто: re.search(r"ambar-calls-ui\.js\?v=\d+", тексты[кто]).group(0) for кто in СТРАНИЦЫ}
    return [
        # оператор
        ("оператор: набор уходит дважды", "оператор", "          CALL.dial(key || '', '', !!video).catch(()=>{});\n",
         "          CALL.dial(key || '', '', !!video).catch(()=>{}); CALL.dial(key || '', '', !!video).catch(()=>{});\n"),
        ("оператор: набор без связи молчит", "оператор", "          if(!CALL){ toast('Связь недоступна', 'err'); return; }\n          CALL.dial(key || '', '', !!video)",
         "          if(!CALL){ return; }\n          CALL.dial(key || '', '', !!video)"),
        ("оператор: ответ уходит дважды", "оператор", "accept:   () => { if(CALL) CALL.accept().catch(()=>{}); },",
         "accept:   () => { if(CALL){ CALL.accept().catch(()=>{}); CALL.accept().catch(()=>{}); } },"),
        ("оператор: фраза отклонения теряется", "оператор", "reject:   say => { if(CALL) CALL.reject(say || ''); },",
         "reject:   say => { if(CALL) CALL.reject(''); },"),
        ("оператор: микрофон — своё слово вместо слова движка", "оператор", "mute:     on => CALL ? CALL.mute(on) : on,",
         "mute:     on => { if(CALL) CALL.mute(on); return on; },"),
        ("оператор: камеру водителя только разрешает", "оператор", "grantCam: on => { if(CALL) CALL.allowCam(on, true); },",
         "grantCam: on => { if(CALL) CALL.allowCam(on, false); },"),
        ("оператор: связь без выбранного оператора", "оператор", "  if(!window.AmbarCall || !curOp) return;\n",
         "  if(!window.AmbarCall) return;\n"),
        ("оператор: смена не закрывает прежнюю связь", "оператор", "  if(CALL){ CALL.close(); CALL = null; if(вид) вид.reset(); if(раздел)",
         "  if(CALL){ CALL = null; if(вид) вид.reset(); if(раздел)"),
        ("оператор: смена не сбрасывает журнал", "оператор", "  if(CALL){ CALL.close(); CALL = null; if(вид) вид.reset(); if(раздел)",
         "  if(CALL){ CALL.close(); CALL = null; if(раздел)"),
        ("оператор: связь без имени оператора", "оператор", "    as: curOp,\n", "    as: '',\n"),
        ("оператор: вид не знает, что оператор не выбран", "оператор", "  if(вид) вид.state({pick: !curOp});",
         "  if(вид) вид.state({pick: false});"),
        ("оператор: мигание остаётся после сорвавшегося звонка", "оператор",
         "  else if(t === 'ended' || (t === 'failed' && !d.keep)) $('callBtn')?.classList.remove('ringing');",
         "  else if(t === 'ended') $('callBtn')?.classList.remove('ringing');"),
        ("оператор: «занят» о своём наборе гасит мигание входящего", "оператор",
         "  else if(t === 'ended' || (t === 'failed' && !d.keep)) $('callBtn')?.classList.remove('ringing');",
         "  else if(t === 'ended' || t === 'failed') $('callBtn')?.classList.remove('ringing');"),
        ("оператор: событие уходит виду дважды", "оператор", "  if(вид) вид.event(t, d);\n", "  if(вид){ вид.event(t, d); вид.event(t, d); }\n"),
        ("оператор: событие не доходит до вида", "оператор", "  if(вид) вид.event(t, d);\n", "  if(вид && t !== 'talking') вид.event(t, d);\n"),
        ("оператор: вход из бота открывает телефон на каждое подключение", "оператор",
         "  if(t === 'ready' && _callWanted){ _callWanted = false; callOpen(); }", "  if(t === 'ready' && _callWanted){ callOpen(); }"),
        ("оператор: вход из бота телефон не открывает", "оператор",
         "  if(t === 'ready' && _callWanted){ _callWanted = false; callOpen(); }", "  if(t === 'ready' && _callWanted){ _callWanted = false; }"),
        ("оператор: чужая роль", "оператор", "      role: 'op',\n", "      role: 'star',\n"),
        ("оператор: чужие фразы", "оператор", "const CALL_SAYS = ['Перезвоню', 'Занят', 'Пишите в заказ'];",
         "const CALL_SAYS = ['Перезвоню', 'Занят'];"),
        ("оператор: значок пропущенных не гаснет", "оператор", "  $('callBtn')?.classList.toggle('has-missed', !!CALL_MISS);",
         "  $('callBtn')?.classList.add('has-missed');"),
        ("оператор: версия модуля разошлась", "оператор", вер["оператор"], вер["оператор"] + "9"),
        ("оператор: тап по шапке увозит список под телефоном", "оператор", ТАП, ТАП.replace(",#ambarCalls", "")),
        ("оператор: окошко свёрнутого звонка — на полосе чека", "оператор", "  #ambarCalls{--bar:calc(58px + var(--safe-bottom))}",
         "  #ambarCalls{--bar:0px}"),
        ("оператор: телефон под листами", "оператор", "#ambarCalls[data-mode=page]{z-index:160}", "#ambarCalls[data-mode=page]{z-index:130}"),
        ("оператор: вызов поверх скрытого режима", "оператор", "#ambarCalls[data-mode=call]{z-index:399}", "#ambarCalls[data-mode=call]{z-index:401}"),
        ("оператор: открытый телефон панель окном не считает", "оператор",
         ",#ambarCalls[data-mode=page],#ambarCalls[data-mode=call],#ambarTeam", ",#ambarTeam"),
        ("оператор: скрытый режим телефон не закрывает", "оператор", "    try{ callHush(); }catch(e){}", "    try{ }catch(e){}"),
        ("оператор: кнопка «Связь» телефон не открывает", "оператор", КНОПКА["оператор"], 'id="callBtn" onclick="moreOpen()"'),
        ("оператор: «Связь» снова в конце ряда, за краем стоящего планшета", "оператор", '<div class="hdr-grp hdr-ctx">', '<div class="hdr-grp">'),
        ("оператор: ряд кнопок шапки не листается", "оператор", "  .hdr-ctx{flex:0 1 auto;min-width:0;overflow-x:auto;",
         "  .hdr-ctx{flex:0 0 auto;min-width:0;overflow-x:auto;"),
        ("оператор: шапка не сжимается под узкий экран", "оператор", "  .hdr-right{min-width:0}\n", ""),
        # водитель
        ("водитель: набор с видео", "водитель",
         "        dial:     key => {\n          callInit();\n          if(!CALL){ toast('Связь недоступна', 'err'); return; }\n"
         "          CALL.dial(key || '', '', false).catch(() => {});",
         "        dial:     (key, video) => {\n          callInit();\n          if(!CALL){ toast('Связь недоступна', 'err'); return; }\n"
         "          CALL.dial(key || '', '', !!video).catch(() => {});"),
        ("водитель: включает чужую камеру", "водитель", "        badge:    callBadge,\n        cover:",
         "        badge:    callBadge,\n        grantCam: on => { if(CALL) CALL.allowCam(on, true); },\n        cover:"),
        ("водитель: сирена на разговор не глохнет", "водитель", "    try{ if(_ac && _ac.state === 'running') _ac.suspend(); }catch(e){}",
         "    try{ if(_ac && _ac.state === 'running') void 0; }catch(e){}"),
        ("водитель: сирена после разговора не возвращается", "водитель", "    try{ if(_ac && _ac.state !== 'running') _ac.resume(); }catch(e){}",
         "    try{ if(_ac && _ac.state !== 'running') void 0; }catch(e){}"),
        ("водитель: «занят» о своём наборе снимает дрожь входящего", "водитель",
         "  }else if(t === 'ended' || (t === 'failed' && !d.keep)){", "  }else if(t === 'ended' || t === 'failed'){"),
        ("водитель: дрожь на разговоре не снимается", "водитель",
         "    callBuzz(false);\n    _hap('medium');", "    _hap('medium');"),
        ("водитель: дрожь заводится дважды", "водитель", "  if(_buzzT) return;\n", ""),
        ("водитель: точка связи не гаснет", "водитель", "  else if(t === 'offline') cel('hdrCall')?.classList.remove('on');",
         "  else if(t === 'offline') void 0;"),
        ("водитель: закрытая смена считается открытой", "водитель", "CALLS.state({shift: !!(SH.opened && !SH.closed)})",
         "CALLS.state({shift: !!SH.opened})"),
        ("водитель: вид не узнаёт о смене при подключении", "водитель", "    });\n    callShift();\n  }catch(e){ console.warn('[call] вид звонков:', e); }",
         "    });\n  }catch(e){ console.warn('[call] вид звонков:', e); }"),
        ("водитель: смена сменилась — вид не узнаёт", "водитель", "  if(typeof callShift === 'function') callShift();\n", ""),
        ("водитель: страница не возвращается на место", "водитель",
         "    if(document.scrollingElement) document.scrollingElement.scrollTop = CA_SCROLL;", "    void 0;"),
        ("водитель: страница под телефоном не закреплена", "водитель", "        cover:    caSync,\n", ""),
        ("водитель: свёрнутый звонок держит страницу", "водитель", "caLock(слой === 'page' || слой === 'call' ||", "caLock(слой !== 'off' ||"),
        ("водитель: событие уходит виду дважды", "водитель", "  if(вид) вид.event(t, d);\n", "  if(вид){ вид.event(t, d); вид.event(t, d); }\n"),
        ("водитель: вход из бота открывает телефон на каждое подключение", "водитель",
         "  if(t === 'ready' && _callWanted){ _callWanted = false; callOpen(); }", "  if(t === 'ready' && _callWanted){ callOpen(); }"),
        ("водитель: чужая роль", "водитель", "      role: 'driver',\n", "      role: 'op',\n"),
        ("водитель: чужие фразы", "водитель", "const CALL_SAYS = ['Перезвоню', 'За рулём', 'Я на адресе'];",
         "const CALL_SAYS = ['Перезвоню', 'Занят', 'Пишите в заказ'];"),
        ("водитель: версия модуля разошлась", "водитель", вер["водитель"], вер["водитель"] + "9"),
        ("водитель: тап по шапке увозит страницу под телефоном", "водитель", ТАП, ТАП.replace(",#ambarCalls", "")),
        ("водитель: окошко свёрнутого звонка — на панели вкладок", "водитель", "#ambarCalls{--bar:calc(67px + var(--safe-bottom))}",
         "#ambarCalls{--bar:0px}"),
        ("водитель: вызов под карточкой заказа", "водитель", "#ambarCalls[data-mode=page],#ambarCalls[data-mode=call]{z-index:210}",
         "#ambarCalls[data-mode=page],#ambarCalls[data-mode=call]{z-index:190}"),
        ("водитель: отъезд связь не закрывает", "водитель", "    try{ callHush(); }catch(e){}\n", ""),
        ("водитель: отъезд штору не опускает", "водитель", "  paintPanic();\n  try{ indexedDB", "  try{ indexedDB"),
        ("водитель: трубка телефон не открывает", "водитель", КНОПКА["водитель"], 'id="hdrCall" onclick="void 0"'),
        ("водитель: страница не закрепляется стилем", "водитель", ЗАМОК_CSS, "body.ca-lock{overflow:hidden}"),
        # STAR
        ("STAR: набор уходит дважды", "star", "dial:     (key, video) => { if(CALL) CALL.dial(key || '', '', !!video).catch(()=>{}); },",
         "dial:     (key, video) => { if(CALL){ CALL.dial(key || '', '', !!video).catch(()=>{}); CALL.dial(key || '', '', !!video).catch(()=>{}); } },"),
        ("STAR: видео превращается в голос", "star", "dial:     (key, video) => { if(CALL) CALL.dial(key || '', '', !!video).catch(()=>{}); },",
         "dial:     (key, video) => { if(CALL) CALL.dial(key || '', '', false).catch(()=>{}); },"),
        ("STAR: камеру водителя только разрешает", "star", "grantCam: on => { if(CALL) CALL.allowCam(on, true); },",
         "grantCam: on => { if(CALL) CALL.allowCam(on, false); },"),
        ("STAR: связь без имени старшего", "star", "    as: _meName(),\n", "    as: '',\n"),
        ("STAR: событие уходит виду дважды", "star", "  if(вид) вид.event(t, d);\n", "  if(вид){ вид.event(t, d); вид.event(t, d); }\n"),
        ("STAR: мигание остаётся после сорвавшегося звонка", "star",
         "  else if(t === 'ended' || (t === 'failed' && !d.keep)) _cq('callBtn')?.classList.remove('ringing');",
         "  else if(t === 'ended') _cq('callBtn')?.classList.remove('ringing');"),
        ("STAR: чужая роль", "star", "      role: 'star',\n", "      role: 'op',\n"),
        ("STAR: чужие фразы", "star", "const CALL_SAYS = ['Перезвоню', 'Занят'];", "const CALL_SAYS = ['Перезвоню', 'Занят', 'Пишите в заказ'];"),
        ("STAR: версия модуля разошлась", "star", вер["star"], вер["star"] + "9"),
        ("STAR: тап по шапке увозит страницу под телефоном", "star", ТАП, ТАП.replace(",#ambarCalls", "")),
        ("STAR: страница под телефоном не закреплена", "star", "        cover:    caSync,\n", ""),
        ("STAR: окошко свёрнутого звонка — на панели вкладок", "star", "#ambarCalls{--bar:calc(68px + var(--safe-bottom))}", "#ambarCalls{--bar:0px}"),
        ("STAR: трубка телефон не открывает", "star", КНОПКА["star"], 'id="callBtn" aria-label="Связь" onclick="void 0"'),
        # модуль
        ("модуль: слово о выключенной камере потеряно", "связка", "   const had=camSaid===null?camFree():camSaid\n", "   const had=camFree()\n"),
        ("модуль: слово о камере не сбрасывается с новым звонком", "связка", "function resetFacts(){camSaid=null;", "function resetFacts(){"),
        ("модуль: две колонки не только оператору", "связка", "let wide=role==='op'&&W>=700&&(H>=515||tablet!==0)", "let wide=W>=700&&(H>=515||tablet!==0)"),
        ("модуль: набор зовёт страницу дважды", "связка", "try{hooks.dial&&hooks.dial(p.key,!!video)}catch(e)",
         "try{hooks.dial&&hooks.dial(p.key,!!video);hooks.dial(p.key,!!video)}catch(e)"),
        ("модуль: ответ зовёт страницу дважды", "связка", "try{hooks.accept&&hooks.accept()}catch(e){}", "try{hooks.accept&&hooks.accept();hooks.accept()}catch(e){}"),
        ("модуль: окошко свёрнутого звонка — на нижней полосе", "стили",
         ".tinyvideo.audioWindow.br{bottom:calc(var(--bar) + 14px)}", ".tinyvideo.audioWindow.br{bottom:14px}"),
        ("модуль: закрытый телефон перехватывает касания страницы", "стили", "#ap27{position:absolute;inset:0;margin:0;pointer-events:none",
         "#ap27{position:absolute;inset:0;margin:0;pointer-events:auto"),
    ]


def прогон(тексты, тихо=False, со_сборкой=True):
    провалы, eq = сверка(тихо)
    if со_сборкой:
        сборка(eq, тексты["модуль"])
    правила(eq, тексты["связка"], тексты["стили"], тексты["модуль"] if со_сборкой else None)
    страницы(eq, тексты)
    for кто in СТРАНИЦЫ:
        o, ошибка = исполнить(кто, тексты[кто])
        if ошибка:
            eq(f"В0 связка страницы «{кто}» исполнилась", ошибка, "")
            return провалы, False
        связка(eq, кто, o)
    return провалы, True


def main():
    тексты = {имя: читать(путь) for имя, путь in ФАЙЛЫ.items()}
    print("── А–Г. сборка, правила модуля, страницы и их связка ─────────────")
    провалы, _ = прогон(тексты)
    if провалы:
        print(f"\nПРОВАЛЫ ({len(провалы)}): {провалы}")
        return 1
    if "--без-порч" in sys.argv:
        print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов (порчи не прогонялись)")
        return 0
    print("── Д. чуткость: нарочно испорченные страницы и связка ────────────")
    ПОРЧИ = порчи(тексты)
    for имя, где, было, _ in ПОРЧИ:
        assert тексты[где].count(было) == 1, (имя, тексты[где].count(было))

    def порча(п):
        имя, где, было, стало = п
        return прогон({**тексты, где: тексты[где].replace(было, стало)}, True, со_сборкой=False)

    with ThreadPoolExecutor(6) as ex:
        вышло = list(ex.map(порча, ПОРЧИ))
    не_пойманы = []
    for (имя, *_), (пр, целая) in zip(ПОРЧИ, вышло):
        поймана = bool(пр) and целая
        print(("  ok  " if поймана else "  FAIL") + f" {имя}: " + (f"пунктов {len(пр)}" if целая else "связка не исполнилась"))
        if not поймана:
            не_пойманы.append(имя)
    if не_пойманы:
        print(f"\nНЕ ПОЙМАНЫ ({len(не_пойманы)}): {не_пойманы}")
        return 1
    print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов, порч {len(ПОРЧИ)}, все пойманы")
    return 0


if __name__ == "__main__":
    sys.exit(main())
