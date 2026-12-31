# -*- coding: utf-8 -*-
"""Раздел «Контакты · Звонки · Чаты»: сборка, страницы, связь с сервером и сам модуль в работе (пакеты
ChatGPT «AMBAR Team Messenger», 30 дек 2026; «AMBAR Team Update» и «AMBAR · Мессенджер · Правки
с 00:10», 31 дек 2026).

Экраны рисует общий модуль vendor/ambar-team.js; страницы STAR, оператора и водителя дают ему
подпись, прежний телефон и его движок; версия для браузера (team_online/page.html) ставит те же
модули по ссылке. Сервер проверяет tools/test_team_api.py, сведение звука — tools/test_team_sound.py.
Здесь держится:

  А. Сборка. Файлы пакета — те самые (контрольные суммы); модуль совпадает со сборкой и разбирается;
     ходит только на свои ручки, в память телефона не пишет; эмодзи — только реакции и значок в
     имени папки; поясняющих строк пакета нет; правки, без которых раздел врёт или слушает лишнее,
     на месте.
  Б. Страницы по тексту. Одна версия модуля после телефона; слой — над листами и под вызовом, а
     свёрнутый звонок при открытом разделе — над ним; скрытый режим убирает раздел раньше игры; у
     отвязанного водителя стирается всё, что модуль и телефон кладут в память; приложение клиента
     раздела не знает. Версия для браузера: экран вызова поверх раздела, строка свёрнутого звонка
     не ложится на его шапку.
  В. Страницы в работе — их настоящие функции в node, раздел, телефон и движок подставные: «Связь»
     открывает раздел, а без него — прежний телефон; события уходят обоим; цифра на кнопке —
     пропущенные плюс непрочитанное, и скрытый режим её не теряет; вход по кнопке бота — сразу в чаты
     и один раз; смена оператора; водитель: смена закрыта — не звонит, больше не работает — игра,
     ещё не вышел — закрытый вход; страница под разделом стоит.
  Г. Связь с сервером — настоящая makeWire в node, сеть подставная: что просит, что помнит, когда
     повторяет сама, какими словами отказывает, что делает закрытый раздел; фото контакта и группы
     едет один раз, дальше — меткой; кружок уходит кружком.
  Д. Модуль в работе — настоящий код пакета и связки в node; страница, часы, микрофон, камера и звук
     подставные: ссылки в сообщениях, копирование, одна кнопка записи (касание, удержание, отмена,
     замок), уровень при записи, запись после обрезки, верхний плеер, открытие и закрытие раздела.
  Е. Порчи. Поймана — только провалом пункта, а не тем, что прогон упал: порча оставляет код
     разбираемым, сорванный сценарий — не поимка.

Вид, движение, размеры и клавиатуру смотрели настоящими страницами на стенде; звук на слух здесь
не проверить.

    python3 tools/test_team_ui.py [--без-порч] [--порча=слово]
"""
import json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(КОРЕНЬ, "tools"))
import build_team_ui as B                                            # noqa: E402
import test_calls_ui as Т                                            # noqa: E402

ФАЙЛЫ = {"star": os.path.join("owner", "index.html"), "оператор": os.path.join("operator", "index.html"),
         "водитель": os.path.join("driver", "index.html"), "связка": os.path.join("team_ui", "adapter.js"),
         "модуль": os.path.join("vendor", "ambar-team.js"), "клиент": "index-6.html",
         "браузер": os.path.join("team_online", "page.html")}
СТРАНИЦЫ = ("star", "оператор", "водитель")
РУЧКИ = ["/api/team/action", "/api/team/file/", "/api/team/history", "/api/team/search", "/api/team/state", "/api/team/upload"]
НЕЛЬЗЯ = ("XMLHttpRequest", "WebSocket", "sendBeacon", "EventSource", "importScripts", "eval(", "new Function", "document.write",
          "document.cookie", "console.log", "localStorage", "sessionStorage", "tel:", "tg://")
ЭМОДЗИ = re.compile("[\U0001f000-\U0001faff\u2600-\u27bf\u2b50]")
# Правка пакета, которой нет, — и вот что тогда выходит. Здесь то, что в node не исполнить (живёт внутри
# экрана чатов); остальные правки часть Д проверяет делом.
НУЖНО = {
    "цифра на «Чатах» — та же, что на кнопке: с приглашениями": "hub.update(unread+db.invites.length)",
    "файл — до десяти мегабайт, как пропускает сервер": "f.size>10*1024*1024){announce('Выберите непустой файл до 10 МБ')",
    "избранные и быстрый набор — только STAR": "favorite.hidden=!(isBoss(self.role)&&!user.aside&&",
    "планшету операторов не пишут: из контактов — сразу страница звонка":
        "if(!fromThread&&(hub.page()==='calls'||get(uid).device))return openCallProfile(uid,origin)",
    "знакомый только по журналу в контактах не стоит": "const people=users.filter(u=>!u.aside&&byName(u)&&(",
    "знакомый только по журналу в счёт «Все / В сети» не идёт": "const count=users.filter(u=>!u.aside&&(!i||u.online)).length",
    "под экраном вызова и в закрытом разделе — не прочитано": "document.hidden||host.isCovered?.()||leaving",
    "под экраном вызова и в закрытом разделе кружок в ленте не играет":
        "&&!document.hidden&&!host.isCovered?.()&&!rec?.active()&&!host.isCallActive?.())await v.play()",
    "закрыли раздел — запись и звук выключены, кружки в ленте стоят":
        "   pause(){if(destroyed)return;if(rec?.active())rec.cancel();presence.idle();profile.pause();stopTrack()\n"
        "     for(const v of $$('.roundNote video'))v.pause()},\n",
    "открыли раздел снова — кружки на экране идут дальше":
        "   resume(){if(!destroyed)for(const key of $$('.roundNote[data-visible]'))previewRound(key,true)},\n",
    "отказ в доступе решает страница": "host.onDenied?.(error)",
    "ссылку в сообщении открывает телеграм, меню сообщения при этом не всплывает":
        "   if(link){e.preventDefault();openOut(link.href);return}\n",
    "ссылку в «Ссылках» профиля открывает телеграм":
        "if(ctrl.tagName==='A'&&allowExternal){e.preventDefault();pause();openOut(ctrl.href);return}",
    "несколько сообщений копируются тем же путём, что и одно": "try{await copyOut(text)}catch",
    "запись после обрезки — до десяти мегабайт": "file.size>10*1024*1024)throw Error('size')",
    "обрезанный кружок — тем же потоком, что и записанный": "{audioBitsPerSecond:64000,videoBitsPerSecond:900000}",
    "«Разрешить микрофон» — своя строка с кнопкой": " micRow.innerHTML=btn('micAccess','Разрешить микрофон',",
    "«Разрешить микрофон» стоит на «Звонках» над журналом": "if(isCalls)$('.hubScroll').append(micRow,callTop,callRows)",
    "«Разрешить микрофон» видно, пока доступа нет, и не в поиске": "     micRow.hidden=!!search||!host.micNotice?.()\n",
    "в строке контакта — роль и район": "esc([role(u),u.district].filter(Boolean).join(' · '))",
    "страница звонка планшета открывается и из контактов": "||profile.active()||hub.page()!=='calls'&&!get(uid).device)return",
}
# Строки пакета, которых в приложениях нет: пояснения под формами и слова стенда.
ПОЯСНЕНИЯ = ("От 3 до 32 символов", "видны только вам", "видны всем участникам группы", "Личные переписки останутся у вас",
             "Код действует 7 дней", "Жалобу видят только модераторы", "локальном стенде", "по HTTPS", "20 МБ")
# Правила слоёв, общие для страниц приложений и версии для браузера.
ОТКРЫТ = "html.team-open #ambarCalls[data-mode=off],html.team-open #ambarCalls[data-mode=bar]"
ОКОШКО = "html.team-open #ambarCalls{--bar:calc(82px + max(10px,var(--safe-bottom)))}"
СТРОКА = "#ambarCalls[data-mode=bar]~#ambarTeam{--safe-top:max(44px,env(safe-area-inset-top,0px))}"
ВСЕГО = [0]


def читать(путь):
    with open(os.path.join(КОРЕНЬ, путь), encoding="utf-8") as f:
        return f.read()


def сверка(тихо=False):
    провалы = []

    def eq(имя, дали, ждём):
        ок = дали == ждём
        if not тихо:
            ВСЕГО[0] += 1
            print(("  ok  " if ок else "  FAIL") + f" {имя}" + ("" if ок else f": {дали!r} ≠ {ждём!r}"))
        if not ок:
            провалы.append(имя)
    return провалы, eq


# ── А. сборка ──────────────────────────────────────────────────────────
def сборка(eq, модуль):
    суммы = dict(reversed(s.split(None, 1)) for s in (B.SRC / "pkg.sha256").read_text(encoding="utf-8").splitlines() if s.strip())
    eq("А1 файлы пакета — как присланы", B.manifest(), {k.strip().lstrip("*"): v for k, v in суммы.items()})
    eq("А2 модуль совпадает со сборкой", модуль == B.build(), True)
    try:
        B.node_check(модуль)
        беда = ""
    except Exception as e:                                           # noqa: BLE001
        беда = str(e)[:300]
    eq("А3 модуль разбирается", беда, "")


def правила(eq, модуль):
    eq("А4 ходит только на свои ручки", sorted(set(re.findall(r"/api/[a-z]+/[a-z]+/?", модуль))), РУЧКИ)
    eq("А5 чужих адресов нет", sorted(set(re.findall(r"https?://[\w.-]*", модуль))), ["http://www.w3.org"])       # имя разметки SVG
    eq("А6 ничего лишнего: ни другой сети, ни памяти телефона, ни номеров", [w for w in НЕЛЬЗЯ if w in модуль], [])
    код = модуль[модуль.index("\nconst icons="):]
    eq("А7 эмодзи — только реакции и значок в имени папки",
       [s.strip()[:60] for s in код.split("\n") if ЭМОДЗИ.search(s)
        and not re.match(r"\s*(const emoji=\[|if\(!m\.reactions|await act\('react'|const target=\$\('\[data-mid|const m=msg\(mid\),box=\$\('\.emoji'\))", s)], [])
    for имя, строка in НУЖНО.items():
        eq(f"А8 {имя}", модуль.count(строка), 1)
    eq("А9 поясняющих строк пакета и слов стенда нет", [w for w in ПОЯСНЕНИЯ if w in модуль], [])
    небо = re.search(r"^const SKY=\{\n(.*?)^\}\n", модуль, re.M | re.S)
    eq("А10 значки тем чата — все нарисованы: на месте эмодзи пакета не пусто",
       sorted(set(re.findall(r"\bSKY\.(\w+)", модуль)) - set(re.findall(r"^ (\w+):skyIcon\(", небо[1] if небо else "", re.M))), [])


# ── Б. страницы ────────────────────────────────────────────────────────
def страницы(eq, тексты):
    версии = set()
    for кто in СТРАНИЦЫ:
        t = тексты[кто]
        в = re.findall(r'<script src="/vendor/ambar-team\.js\?v=(\d+)"></script>', t)
        версии.add(tuple(в))
        eq(f"Б1 {кто}: модуль подключён один раз, после телефона",
           (len(в), 0 <= t.find('<script src="/vendor/ambar-calls-ui.js?v=') < t.find('<script src="/vendor/ambar-team.js?v=')), (1, True))
        eq(f"Б2 {кто}: раздел ставится в одном месте", t.count("AmbarTeamUI.mount("), 1)
        тело = Т._тело(t, "paintHide" if кто == "star" else "paintPanic")
        закрыл, игра = тело.find("try{ if(TEAM){ TEAM.destroy(); TEAM = null; } }catch(e){}"), тело.find("gmInit();")
        eq(f"Б3 {кто}: скрытый режим убирает раздел раньше, чем заводит игру", 0 <= закрыл < игра, True)
        eq(f"Б4 {кто}: «тап по шапке — наверх» раздел пропускает", t.count(",#ambarCalls,#ambarTeam';"), 1)
    eq("Б5 версия модуля одна на трёх страницах", len(версии), 1)

    слой = lambda t, что: int((re.search(r"^" + re.escape(что) + r"\{[^}]*?z-index:(\d+)", t, re.M) or [0, "0"])[1])
    st, оп, вд = тексты["star"], тексты["оператор"], тексты["водитель"]
    eq("Б6 STAR: раздел над панелью вкладок и свёрнутым звонком, под вызовом и игрой",
       0 < слой(st, ".tabbar") < 150 < слой(st, "#ambarTeam") < слой(st, "#ambarCalls[data-mode=call]") <= слой(st, ".gm"), True)
    eq("Б7 оператор: раздел над листами и свёрнутым звонком, под вызовом и скрытым режимом",
       0 < max(слой(оп, x) for x in (".ov", ".fd-ov", ".sup-ov")) < 150 < слой(оп, "#ambarTeam") < слой(оп, ".pnc")
       < слой(оп, "#ambarCalls[data-mode=call]") < слой(оп, ".gm"), True)
    eq("Б8 водитель: раздел над листами, под новым заказом, вызовом и скрытым режимом",
       0 < слой(вд, ".sheet") < 150 < слой(вд, "#ambarTeam") < слой(вд, ".inc")
       < слой(вд, "#ambarCalls[data-mode=page],#ambarCalls[data-mode=call]") < слой(вд, ".pnc"), True)
    eq("Б9 оператор: открытый раздел — открытое окно для панели", '#ambarTeam[data-open="1"]' in Т._тело(оп, "_busy"), True)

    бывший = Т._тело(вд, "goneSet")
    стёрто = set(re.findall(r"'(ambar_[a-z_]+)'", "".join(re.findall(r"\[[^\]]*\]\.forEach\(k => localStorage\.removeItem\(k\)\)", бывший))))
    eq("Б10 отвязан — стёрто всё, что телефон держал в памяти", sorted(set(Т.КЛЮЧИ) - стёрто), [])
    eq("Б11 и фон чатов", sorted(set(re.findall(r"indexedDB\.open\('([^']+)'", тексты["модуль"]))
                                  - set(re.findall(r"indexedDB\.deleteDatabase\('([^']+)'\)", бывший))), [])
    eq("Б12 чужого в памяти телеграма не трогаем", "localStorage.clear" in вд, False)
    eq("Б13 приложение клиента раздела не знает", [w for w in ("ambar-team", "AmbarTeamUI", "/api/team/") if w in тексты["клиент"]], [])
    for кто, вызов in (("star", "#ambarCalls[data-mode=call]"), ("оператор", "#ambarCalls[data-mode=call]"),
                       ("водитель", "#ambarCalls[data-mode=page],#ambarCalls[data-mode=call]")):
        t = тексты[кто]
        eq(f"Б14 {кто}: при открытом разделе свёрнутый звонок и его сообщения — над разделом, под экраном вызова",
           0 < слой(t, "#ambarTeam") < слой(t, ОТКРЫТ) < слой(t, вызов), True)

    # Версия для браузера: те же модули по ссылке. Порядка слоёв у неё не было — экран вызова вставал под раздел.
    бр = тексты["браузер"]
    места = [бр.find('<script src="/vendor/%s.js?v={{v}}"></script>' % имя) for имя in ("ambar-fail", "ambar-call", "ambar-calls-ui", "ambar-team")]
    eq("Б15 браузер: модуль подключён один раз — после картинки сбоя, движка и телефона",
       (бр.count("/vendor/ambar-team.js"), 0 <= места[0] and места == sorted(места)), (1, True))
    eq("Б16 браузер: экран вызова — поверх раздела: на звонок есть чем ответить",
       0 < слой(бр, "#ambarTeam") < слой(бр, "#ambarCalls[data-mode=call]"), True)
    eq("Б17 браузер: при открытом разделе свёрнутый звонок и его сообщения — над разделом, под экраном вызова",
       0 < слой(бр, "#ambarTeam") < слой(бр, ОТКРЫТ) < слой(бр, "#ambarCalls[data-mode=call]"), True)
    eq("Б18 браузер: окошко свёрнутого звонка — над панелью вкладок раздела, как в приложениях", (бр.count(ОКОШКО), st.count(ОКОШКО)), (1, 1))
    eq("Б19 браузер: строка свёрнутого звонка не ложится на шапку раздела — телефон стоит на странице раньше раздела",
       (бр.count(СТРОКА), бр.count("  mountCalls(); mountTeam();\n")), (1, 1))


# ── В. страницы в работе ───────────────────────────────────────────────
ОБЩЕЕ = (("строка", "let TEAM = null;"), ("функция", "teamUi"), ("строка", "let CALL_MISS = 0, TEAM_NEW = 0;"), ("функция", "callBadge"),
         ("функция", "callMark"), ("функция", "_hap"), ("строка", "const CALL_HAP = "), ("функция", "callsUi"), ("функция", "callInit"),
         ("функция", "callEvent"), ("функция", "callOpen"), ("строка", "let CALL = null;"), ("строка", "let CALLS = null;"),
         ("строка", "const CALL_SAYS = "))
ЗАМОК = (("функция", "caSync"), ("строка", "let CA_SCROLL = 0;"), ("функция", "caLock"))
КУСКИ = {
    "star": (*ОБЩЕЕ, *ЗАМОК, ("строка", "const _cq = id =>")),
    "оператор": (*ОБЩЕЕ, ("строка", "let _callAs = '';"), ("строка", "let _callWanted = false;"), ("строка", "let _teamWanted = false;"),
                 ("строка", "try{ _teamWanted = ")),
    "водитель": (*ОБЩЕЕ, *ЗАМОК, ("строка", "const cel = id =>"), ("строка", "let _callWanted = false;"), ("строка", "let _buzzT = null;"),
                 ("функция", "callBuzz"), ("функция", "callShift"), ("строка", "let _teamWanted = false;"), ("строка", "try{ _teamWanted = "),
                 ("строка", "const errCode = "), ("строка", "const isEarly = "), ("строка", "const isLockOut = "), ("строка", "const isGone = ")),
}
# Откуда страница открывает чаты, когда её подняла кнопка бота.
ВХОД = {"star": r"^try\{\n  if\(new URLSearchParams\(location\.search\)\.get\('team'\) === '1'\)\n.*\n\}catch\(e\)\{\}$",
        "оператор": None, "водитель": r"^  try\{ if\(_teamWanted\)\{.*\}catch\(e\)\{\}$"}

JS = r"""
const vm = require('vm');
const D = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {};
const РЯД = [['ready', {}], ['team', {unread: 2, ring: true}], ['roster', {}], ['recent', {}], ['ring', {}], ['ended', {}]];

function мир(нач){
  нач = нач || {};
  const LOG = [], ОКНО = {};
  const cls = () => { const s = new Set(); return {
    add(x){ s.add(x); }, remove(x){ s.delete(x); },
    toggle(x, on){ if(on === undefined) on = !s.has(x); if(on) s.add(x); else s.delete(x); return on; },
    contains: x => s.has(x), list: () => [...s].sort()}; };
  const эл = {};
  for(const id of ['callBtn', 'callLbl', 'callBtnBadge', 'hdrCall', 'hdrCallN', 'hdrCallDot'])
    эл[id] = {id, textContent: '', style: {}, classList: cls()};
  const body = {classList: cls(), style: {}}, scroller = {scrollTop: 0}, слой = {is: 'off'};
  const document = {getElementById: id => эл[id] || null, body, scrollingElement: scroller};
  let опции = null, открыт = false, поставлен = 0;
  const раздел = {
    open(где){ LOG.push(['раздел.open', где === undefined ? null : где]); открыт = true; опции.hooks.cover?.(true); },
    close(){ открыт = false; опции.hooks.cover?.(false); },
    event(t, d){ LOG.push(['раздел', t, d]); if(t === 'team') опции.hooks.badge(d.unread); },
    state(s){ LOG.push(['раздел.state', s.pick]); }, reset(){ LOG.push(['раздел.reset']); опции.hooks.badge(0); },
    destroy(){ LOG.push(['раздел.destroy']); открыт = false; }, isOpen: () => открыт};
  const телефон = {event(t, d){ LOG.push(['телефон', t, d]); }, open(){ LOG.push(['телефон.open']); }, close(){}, state(){},
                   reset(){ LOG.push(['телефон.reset']); }, mode: () => слой.is};
  let хукиТелефона = null;
  class AmbarCall { constructor(o){ this.o = o; } connect(){ LOG.push(['связь', this.o.as || '']); } close(){ LOG.push(['связь.close', this.o.as || '']); } }
  const ctx = {
    document, URLSearchParams, encodeURIComponent, console: {warn(...a){ LOG.push(['warn', a.map(String).join(' ')]); }, log(){}},
    tg: {initData: 'ПОДПИСЬ', initDataUnsafe: {}, HapticFeedback: {selectionChanged(){ LOG.push(['отдача', 'sel']); },
      notificationOccurred(x){ LOG.push(['отдача', x]); }, impactOccurred(x){ LOG.push(['отдача', x]); }}},
    Telegram: {WebApp: {initData: 'ПОДПИСЬ'}}, location: {search: нач.search || ''}, navigator: {vibrate(){ return true; }},
    setInterval: () => 1, clearInterval(){}, setTimeout(f){ f(); return 1; },
    addEventListener(t, f){ (ОКНО[t] = ОКНО[t] || []).push(f); },
    toast(t){ LOG.push(['toast', t]); }, _toast(t){ LOG.push(['toast', t]); },
    AmbarCall, AmbarCallsUI: {mount(o){ хукиТелефона = o.hooks; return телефон; }},
    AmbarTeamUI: нач.безРаздела ? undefined : {mount(o){ поставлен++; опции = o; LOG.push(['раздел.mount']); return раздел; }},
    opApi: {AMBAR_API: 'API оператора'}, drvApi: {AMBAR_API: 'API водителя'}, ownerApi: {AMBAR_API: 'API STAR'},
    _meName: () => 'Старший', $: id => document.getElementById(id), curOp: 'curOp' in нач ? нач.curOp : 'Олеся',
    SH: 'SH' in нач ? нач.SH : {opened: true, closed: false}, _ac: null, PANIC: false, HIDE: false, GONE: false,
    goneSet(){ LOG.push(['goneSet']); }, lockOut(e){ LOG.push(['lockOut', e.payload.error]); },
  };
  ctx.window = ctx; ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(D.куски + '\n;globalThis.__в = () => ({CALL, CALLS, TEAM, CALL_MISS, TEAM_NEW}); globalThis.__нет = () => { TEAM.destroy(); TEAM = null; };', ctx);
  return {ctx, LOG, ОКНО, эл, body, scroller, слой, раздел, взять: () => ctx.__в(), опции: () => опции, поставлен: () => поставлен,
          телефон: () => хукиТелефона, спрятать(on){ ctx[D.кто === 'star' ? 'HIDE' : 'PANIC'] = on; if(on) ctx.__нет(); },
          войти(){ vm.runInContext(D.вход, ctx); }, что: виды => LOG.filter(x => виды.includes(x[0]))};
}
const число = m => D.кто === 'оператор' ? [m.эл.callLbl.textContent, m.эл.callBtn.classList.contains('has-missed')]
  : [m.эл[D.кто === 'star' ? 'callBtnBadge' : 'hdrCallN'].textContent, m.эл[D.кто === 'star' ? 'callBtnBadge' : 'hdrCallN'].style.display];

let m = мир(); m.ctx.callOpen(); m.ctx.callOpen({tab: 'chats'}); m.ctx.callOpen({chat: 'c1'});
out['«Связь» открывает раздел, там, где просили'] = m.что(['раздел.open', 'телефон.open', 'toast']);
out['раздел на странице один'] = m.поставлен();
out['адрес и подпись'] = [m.опции().api(), m.опции().headers()];
out['телефон и движок — страницы'] = [m.опции().engine() === m.взять().CALL && !!m.взять().CALL, m.опции().calls() === m.взять().CALLS && !!m.взять().CALLS];
m = мир({безРаздела: true}); m.ctx.callOpen(); m.ctx.callEvent('ready', {}); m.ctx.callBadge(2);
out['раздел не загрузился — открывается прежний телефон'] = [m.что(['раздел.open', 'телефон.open', 'toast']), число(m)];

m = мир(); m.ctx.callInit(); for(const [t, d] of РЯД) m.ctx.callEvent(t, d);
{ const т = m.что(['телефон']), р = m.что(['раздел']);
  out['события — и телефону, и разделу, по одному и по порядку'] = [т.map(x => x[1]), р.map(x => x[1]), р.every((x, i) => x[2] === РЯД[i][1])]; }

m = мир(); m.ctx.callInit(); m.ctx.callOpen(); { const шаг = [];
  m.ctx.callBadge(3); шаг.push(число(m)); m.опции().hooks.badge(4); шаг.push(число(m)); m.ctx.callBadge(0); шаг.push(число(m));
  m.опции().hooks.badge(12); шаг.push(число(m)); m.опции().hooks.badge(0); шаг.push(число(m));
  out['цифра — пропущенные плюс непрочитанное'] = шаг; }

m = мир(); m.ctx.callInit(); m.ctx.callEvent('team', {unread: 5}); { const до = число(m);
  m.спрятать(true); const ставили = m.поставлен();
  m.ctx.callEvent('ring', {}); m.ctx.callEvent('team', {unread: 6}); m.ctx.callEvent('ended', {});
  const под = [m.взять().TEAM === null, m.поставлен() - ставили];
  m.спрятать(false); const после = число(m); m.ctx.callOpen({tab: 'chats'});
  out['скрытый режим: раздела нет, а число не теряется'] = [до, под, после, m.что(['раздел.open']).length, m.что(['warn'])]; }

{ m = мир(); m.ctx.callOpen(); const h = m.опции().hooks, отд = k => { const n = m.LOG.length; h.haptic(k); return m.LOG.slice(n).map(x => x[1]).join('+'); };
  out['отдача'] = ['selection', 'light', 'неизвестная'].map(отд); }

if(D.кто !== 'оператор'){
  m = мир(); m.ctx.callInit(); m.scroller.scrollTop = 240; const шаг = [], вид = () => [m.body.classList.contains('ca-lock'), m.scroller.scrollTop];
  m.ctx.callOpen(); m.scroller.scrollTop = 0; шаг.push([...вид(), m.body.style.top]);
  m.слой.is = 'call'; m.телефон().cover('call'); шаг.push(вид());
  m.раздел.close(); шаг.push(вид());                       // раздел закрыли, а разговор ещё на экране
  m.слой.is = 'off'; m.телефон().cover('off'); шаг.push(вид());
  out['страница под разделом стоит и возвращается на место'] = шаг;
}else{
  out['страница под разделом стоит и возвращается на место'] = 'cover' in (m = мир(), m.ctx.callOpen(), m.опции().hooks);
}

{ const r = {};
  for(const [имя, search] of [['с кнопки бота', '?team=1'], ['обычный вход', '']]){
    m = мир({search, curOp: ''}); m.ctx.callInit();
    const рано = m.что(['раздел.open']).length;
    if(D.кто === 'оператор'){ m.ctx.curOp = 'Олеся'; m.ctx.callInit(); m.ctx.curOp = 'Жанна'; m.ctx.callInit(); }
    else if(D.кто === 'водитель'){ m.войти(); m.войти(); }
    else { m.войти(); (m.ОКНО.load || []).forEach(f => f()); }
    r[имя] = [рано, m.что(['раздел.open'])];
  }
  if(D.кто === 'star'){ m = мир({search: '?team=1'}); m.войти(); m.ctx.HIDE = true; m.ОКНО.load.forEach(f => f()); r['под скрытым режимом'] = m.что(['раздел.open', 'телефон.open']).length; }
  out['вход с кнопки бота'] = r; }

if(D.кто === 'оператор'){
  m = мир({curOp: ''}); m.ctx.callInit();
  const ключ = () => m.опции().headers()['X-Team-As'];
  const рано = [m.опции().pick, ключ(), m.что(['связь'])];
  m.ctx.curOp = 'Олеся'; m.ctx.callInit(); const одна = [(m.что(['раздел.state']).slice(-1)[0] || [])[1], ключ(), m.что(['раздел.reset']).length];
  m.ctx.callEvent('team', {unread: 4});
  m.ctx.curOp = 'Жанна'; m.ctx.callInit();
  out['смена оператора'] = [рано, одна, [ключ(), m.что(['раздел.reset']).length, число(m)[0], m.что(['связь', 'связь.close'])]];
}
if(D.кто === 'водитель'){
  const можно = SH => { const m = мир({SH}); m.ctx.callOpen(); return m.опции().hooks.mayCall(); };
  out['звонить — только при открытой смене'] = [можно({opened: true, closed: false}), можно({opened: false, closed: false}), можно({opened: true, closed: true}), можно(null)];
  const отказ = (код, payload) => { const m = мир(); m.ctx.callOpen(); const r = m.опции().hooks.denied(код, payload && Object.assign(Error('x'), {payload}));
    return [r, m.что(['goneSet', 'lockOut'])]; };
  out['сервер не пустил'] = {
    'отвязан': отказ('gone', {error: 'gone'}), 'уехал': отказ('away', {error: 'away', since: '2026-12-01'}), 'ещё не вышел': отказ('away', {error: 'away', since: ''}),
    'закрыт геозамком': отказ('geo_locked', {error: 'geo_locked'}), 'прочее': отказ('forbidden', {error: 'Доступ закрыт', code: 'forbidden'}), 'ответа не разобрать': отказ('', null)};
}
console.log(JSON.stringify(out));
"""


class Пусто(dict):
    """Чего прогон не дал — пусто: порча проваливает пункт, а не обрывает проверку."""
    def __missing__(self, k):
        return None


def _node(js, вход):
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "t.js")
        with open(f, "w", encoding="utf-8") as h:
            h.write(js)
        try:
            r = subprocess.run(["node", f], input=json.dumps(вход), capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired:
            return None, "не кончился за минуту"
    if r.returncode or not r.stdout.strip():
        return None, r.stderr[-700:] or "кончился молча"
    try:
        return Пусто(json.loads(r.stdout.strip().splitlines()[-1])), ""
    except ValueError:
        return None, "ответ не разобрать: " + r.stdout[-300:]


def исполнить(кто, src):
    try:
        части = [Т._строка(src, имя) if вид == "строка" else Т._функция(src, имя) for вид, имя in КУСКИ[кто]]
        вход = ""
        if ВХОД[кто]:
            ms = re.findall(ВХОД[кто], src, re.M)
            if len(ms) != 1:
                raise ValueError(f"вход с кнопки бота встречается {len(ms)} раз")
            вход = ms[0]
    except ValueError as e:
        return None, f"куски страницы не найдены: {e}"
    return _node(JS, {"кто": кто, "куски": "\n".join(части), "вход": вход})


def связка(eq, кто, o):
    п = f"В {кто}: "
    СВЯЗЬ = lambda n, пропущен=False: [f"Связь · {n}" if n else "Связь", пропущен] if кто == "оператор" else ["9+" if n > 9 else str(n), "flex" if n else "none"]
    eq(п + "«Связь» открывает раздел, там, где просили", o["«Связь» открывает раздел, там, где просили"],
       [["раздел.open", None], ["раздел.open", {"tab": "chats"}], ["раздел.open", {"chat": "c1"}]])
    eq(п + "раздел на странице один", o["раздел на странице один"], 1)
    подпись = {"Authorization": "tma ПОДПИСЬ"}
    if кто == "оператор":
        подпись["X-Team-As"] = "%D0%9E%D0%BB%D0%B5%D1%81%D1%8F"
    eq(п + "адрес и подпись — свои", o["адрес и подпись"], [Т.API[кто], подпись])
    eq(п + "телефон и движок — те, что на странице", o["телефон и движок — страницы"], [True, True])
    eq(п + "раздел не загрузился — открывается прежний телефон, пропущенные считаются",
       o["раздел не загрузился — открывается прежний телефон"], [[["телефон.open"]], СВЯЗЬ(2, True)])
    ряд = ["ready", "team", "roster", "recent", "ring", "ended"]
    eq(п + "события — и телефону, и разделу, по одному и по порядку", o["события — и телефону, и разделу, по одному и по порядку"], [ряд, ряд, True])
    eq(п + "цифра — пропущенные плюс непрочитанное", o["цифра — пропущенные плюс непрочитанное"],
       [СВЯЗЬ(3, True), СВЯЗЬ(7, True), СВЯЗЬ(4), СВЯЗЬ(12), СВЯЗЬ(0)])
    eq(п + "скрытый режим: раздела нет и сам не встаёт, а число дождалось", o["скрытый режим: раздела нет, а число не теряется"],
       [СВЯЗЬ(5), [True, 0], СВЯЗЬ(6), 1, []])
    eq(п + "отдача — прежними словами", o["отдача"], ["sel", "light", "light"])
    eq(п + ("страница под разделом стоит и возвращается на место" if кто != "оператор" else "страница не прокручивается, держать её незачем"),
       o["страница под разделом стоит и возвращается на место"],
       [[True, 0, "-240px"], [True, 0], [True, 0], [False, 240]] if кто != "оператор" else False)
    ждём = {"с кнопки бота": [0, [["раздел.open", {"tab": "chats"}]]], "обычный вход": [0, []]}
    if кто == "star":
        ждём["под скрытым режимом"] = 0
    eq(п + "кнопка бота открывает чаты, один раз" + (" и только когда оператор выбран" if кто == "оператор" else ""), o["вход с кнопки бота"], ждём)
    if кто == "оператор":
        eq(п + "не выбран — раздел знает; сменился — прежний уходит вместе с числом", o["смена оператора"],
           [[True, "", []], [False, "%D0%9E%D0%BB%D0%B5%D1%81%D1%8F", 0],
            ["%D0%96%D0%B0%D0%BD%D0%BD%D0%B0", 1, "Связь", [["связь", "Олеся"], ["связь.close", "Олеся"], ["связь", "Жанна"]]]])
    if кто == "водитель":
        eq(п + "звонить — только при открытой смене; о смене ещё не знаем — можно", o["звонить — только при открытой смене"], [True, False, False, True])
        eq(п + "отвязан и уехал — игра; ещё не вышел и геозамок — закрытый вход; прочее решает раздел", o["сервер не пустил"],
           {"отвязан": [True, [["goneSet"]]], "уехал": [True, [["goneSet"]]], "ещё не вышел": [True, [["lockOut", "away"]]],
            "закрыт геозамком": [True, [["lockOut", "geo_locked"]]], "прочее": [False, []], "ответа не разобрать": [False, []]})


# ── Г. связь с сервером ────────────────────────────────────────────────
JS_СЕТЬ = r"""
const vm = require('vm');
const D = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {};
const ответ = (тело, status = 200) => ({ok: status < 400, status, json: async () => { if(тело === undefined) throw Error('не json'); return JSON.parse(JSON.stringify(тело)); },
  blob: async () => тело});
const обрыв = () => Object.assign(Error('нет сети'), {name: 'TypeError'});
function провод(очередь, нач = {}){
  const LOG = [], ПАУЗЫ = [], ЖДУТ = [];
  const ctx = {AbortController, DOMException, console,
    setTimeout: (f, ms) => { if(ms >= 16000){ ЖДУТ.push(ms); return 0; } ПАУЗЫ.push(ms); setImmediate(f); return 1; }, clearTimeout(){},
    fetch: async (url, o) => { LOG.push({url, ...o, body: typeof o.body === 'string' ? JSON.parse(o.body) : o.body});
      let r = очередь.length ? очередь.shift() : ответ({error: 'лишний запрос'}, 500); if(typeof r === 'function') r = await r(o); if(r instanceof Error) throw r; return r; }};
  vm.createContext(ctx); vm.runInContext(D.провод + '\n;globalThis.__m = makeWire;', ctx);
  const w = ctx.__m({api: () => 'https://сервер', headers: () => ({Authorization: 'tma ПОДПИСЬ'}), awake: нач.awake || (() => true), dress: u => u});
  return {w, s: w.service, LOG, ПАУЗЫ, ЖДУТ};
}
const снимок = (tag, rooms) => ({me: 'я', users: [{id: 'я'}], invites: [], tag, rooms});
const полный = (id, v, ...ids) => ({id, v, messages: ids.map(id => ({id})), pins: []});
const беда = async p => { try{ await p; return null; }catch(e){ return [e.status || 0, e.name === 'AbortError' ? e.name : e.code ?? e.name, e.message, e.payload === undefined ? 'нет' : e.payload]; } };
const ids = r => r && r.rooms.map(x => [x.id, x.messages.map(m => m.id)]);

// Сорвалась одна часть — её пункты пусты и провалены, остальные идут своим чередом.
const ЧАСТИ = [];
const часть = f => ЧАСТИ.push(f);
{
  часть(async () => { const {w, s, LOG} = провод([ответ(снимок('т1', [полный('a', '1', 7)])), ответ({same: true}), ответ(снимок('т2', [{id: 'a', v: '1'}, полный('b', '4', 8)])),
      ответ(снимок('т3', [{id: 'a', v: '1'}, {id: 'b', v: '4'}])), ответ(снимок('т4', [{id: 'b', v: '4'}])), ответ(снимок('т5', [{id: 'b', v: '4'}, {id: 'c', v: '1'}])),
      ответ(снимок('т6', [полный('b', '4', 8), полный('c', '1', 9)])), ответ({same: true})]);
    const первый = await s.state(), второй = await s.state(), третий = await s.state(), было = ids(третий);
    третий.rooms[0].messages.push({id: 99});                      // страница дописывает к своей копии
    const четвёртый = await s.state(); await s.state(); const шестой = await s.state(); await s.state();
    out['первый запрос'] = [LOG[0].url, LOG[0].method, LOG[0].headers.Authorization, LOG[0].headers['Content-Type'], LOG[0].cache, LOG[0].body, 'tag' in первый];
    out['дальше — только изменившееся'] = [LOG[1].body, второй, было, LOG[2].body.tag];
    out['память не портится'] = ids(четвёртый);
    out['ушедший чат забыт'] = LOG[5].body.have;
    out['незнакомый чат без сообщений — просим всё'] = [LOG[6].body, ids(шестой), LOG[7].body.have]; });

  часть(async () => { const {s, LOG, ПАУЗЫ} = провод([обрыв, ответ(undefined, 503), ответ(снимок('т', [])), обрыв]);
    await s.state(); const n = LOG.length, паузы = ПАУЗЫ.slice();
    out['первый сорвался — повторяет сама, дальше — нет'] = [n, паузы, await беда(s.state()), LOG.length, ПАУЗЫ.length]; });
  часть(async () => { const {s, LOG} = провод([ответ({error: 'gone'}, 403)]);
    out['отказ в доступе не повторяет'] = [await беда(s.state()), LOG.length]; });
  часть(async () => { out['слова отказа'] = {};
  for(const [имя, тело, код] of [['словами сервера', {error: 'Слишком часто. Повторите через минуту', code: ''}, 429], ['кодом', {error: 'away', since: '2026-12-01'}, 403],
      ['код отдельно', {error: 'Выберите оператора', code: 'no_person'}, 403], ['подпись устарела', undefined, 401], ['сервер упал', undefined, 502]])
    out['слова отказа'][имя] = await беда(провод([ответ(тело, код)]).s.act({op: 'x'})); });

  часть(async () => { let дай; const долгий = new Promise(r => дай = r);
    const {w, s} = провод([() => долгий, ответ(снимок('новый', [полный('b', '1', 2)]))]);
    const первый = s.state(), второй = s.state(); await второй; дай(ответ(снимок('старый', [полный('a', '1', 1)]))); await первый;
    out['опоздавший ответ не затирает новый'] = ids(w.last()); });

  часть(async () => { let открыт = true; const {s, LOG} = провод([ответ(снимок('т', [])), ответ({}), ответ({})], {awake: () => открыт});
    await s.state(); открыт = false;
    const r = [await s.state(), await s.act({op: 'presence', online: true, session: 's'}), LOG.length];
    await s.act({op: 'presence', online: false, session: 's'});
    out['закрытый раздел молчит, но говорит, что ушёл'] = [r, LOG.length, LOG[1].body, LOG[1].keepalive];
    await s.act({op: 'send', room: 'a', text: 'т', attachment: {name: 'x'}}); out['лишнего на сервер не шлёт'] = LOG[2].body; });

  часть(async () => { const {s, LOG} = провод([ответ({messages: [{id: 1}]}), ответ({hits: [], next: null})]);
    const h = await s.history('a', 50); await s.searchMessages('ёлка', 9, true);
    out['история и поиск'] = [h, LOG[0].url, LOG[0].body, LOG[1].url, LOG[1].body]; });

  часть(async () => { const МБ = 1024 * 1024, {s, LOG} = провод([обрыв, ...'12345'.split('').map(() => ответ({size: 20 * МБ}))]);
    const сбой = await беда(s.blob({id: 'ф1'}));
    await s.blob({id: 'ф1'}); await s.blob({id: 'ф1'}); const раз = LOG.length;
    await s.blob({id: 'ф2'}); await s.blob({id: 'ф3'}); await new Promise(r => setImmediate(r)); await s.blob({id: 'ф3'}); const три = LOG.length; await s.blob({id: 'ф1'});
    out['файл — один раз, пока помещается в память'] = [сбой[2], раз, три, LOG.length, LOG[1].url, LOG[1].method, (await беда(s.blob(null)))[2]]; });

  часть(async () => { const {s, LOG, ЖДУТ} = провод([ответ({id: 'f'}), ответ({id: 'f'}), ответ({id: 'f'})]), файл = {name: 'сх/ема\u202e.png', type: 'image/png'};
    await s.upload('a', файл, false); await s.upload('a', {name: 'я'.repeat(300) + '.webm', type: ''}, true, 3.5);
    await s.upload('a', {name: 'round.webm', type: 'video/webm'}, false, 7.4, true);
    const h = i => JSON.parse(decodeURIComponent(LOG[i].headers['X-Team-File']));
    out['загрузка'] = [LOG[0].url, LOG[0].method, LOG[0].body === файл, LOG[0].headers['Content-Type'], LOG[0].headers.Authorization, h(0), h(1).name.length, h(1).name.slice(-5), h(1).voice, h(1).duration];
    out['кружок'] = [h(2), 'round' in h(1), ЖДУТ.slice()]; });

  // Фото контакта и группы: первый раз — картинкой, дальше сервер называет его меткой «#…».
  часть(async () => { const Ф = 'data:image/jpeg;base64,', люди = (...ещё) => [{id: 'я'}, {id: 'u', contact: {first: 'Тёма', picture: '#м2'}}, ...ещё];
    const {s, LOG} = провод([
      ответ({...снимок('т1', [{...полный('g', '1', 1), picture: '#м1'}, полный('d', '1', 2)]), users: люди({id: 'k', contact: {first: 'Без фото', picture: ''}}), pictures: {'м1': Ф + '1', 'м2': Ф + '2'}}),
      ответ({...снимок('т2', [{id: 'g', v: '1', picture: '#м1'}, {id: 'd', v: '1'}]), users: люди()}),
      ответ({...снимок('т3', [{id: 'g', v: '1', picture: ''}, {id: 'd', v: '1'}]), users: люди()}),
      ответ({same: true})]);
    const вид = r => r && [r.rooms.map(x => 'picture' in x ? x.picture : null), r.users.map(u => u.contact ? u.contact.picture : null), 'pictures' in r];
    const метки = i => LOG[i] ? (LOG[i].body.pics || ['не названы']).slice().sort() : null;
    const первый = вид(await s.state()), второй = вид(await s.state()), третий = вид(await s.state()); await s.state();
    out['фото'] = [первый, метки(1), второй, метки(2), третий, метки(3)]; });

  часть(async () => { let сигнал; const {w, s, LOG} = провод([o => { сигнал = o.signal; return new Promise((_, no) => o.signal.addEventListener('abort', () => no(new DOMException('x', 'AbortError')))); }]);
    const висит = беда(s.state()); await new Promise(r => setImmediate(r)); s.dispose();
    const r = [(await Promise.race([висит, new Promise(f => setTimeout(() => f([0, 'всё ещё ждёт']), 60))]))[1], сигнал.aborted, w.last(), (await беда(s.act({op: 'x'})))[1], LOG.length];
    out['раздел убран — запросы оборваны, новых нет'] = r; });
}
(async () => {
  for(const f of ЧАСТИ) try{ await f(); }catch(e){ console.error(e.stack); }
  console.log(JSON.stringify(out));
})();
"""


def сеть(eq, src):
    try:
        куски = [Т._строка(src, "const REOPEN="), Т._функция(src, "makeWire")]
    except ValueError as e:
        eq("Г0 связь нашлась в связке", str(e), "")
        return False
    o, ошибка = _node(JS_СЕТЬ, {"провод": "\n".join(куски)})
    if ошибка:
        eq("Г0 связь исполнилась", ошибка, "")
        return False
    СБОЙ, ЗАНОВО = "Сервер не ответил. Повторите попытку", "Закройте приложение и откройте заново"
    eq("Г1 первый запрос: своя подпись, без кэша, чатов ещё нет", o["первый запрос"],
       ["https://сервер/api/team/state", "POST", "tma ПОДПИСЬ", "application/json", "no-store", {"have": {}, "open": True, "pics": []}, False])
    eq("Г2 дальше говорит, что у неё уже есть, и получает только изменившееся", o["дальше — только изменившееся"],
       [{"have": {"a": "1"}, "open": True, "pics": [], "tag": "т1"}, None, [["a", [7]], ["b", [8]]], "т1"])
    eq("Г3 своя копия сообщений от правок на экране не портится", o["память не портится"], [["a", [7]], ["b", [8]]])
    eq("Г4 чат, которого больше нет, забыт", o["ушедший чат забыт"], {"b": "4"})
    eq("Г5 незнакомый чат без сообщений — просит всё заново", o["незнакомый чат без сообщений — просим всё"],
       [{"have": {}, "open": True, "pics": []}, [["b", [8]], ["c", [9]]], {"b": "4", "c": "1"}])
    eq("Г6 первый раз сорвалось — повторяет сама дважды; потом решает экран", o["первый сорвался — повторяет сама, дальше — нет"],
       [3, [1600, 3200], [0, "TypeError", "нет сети", "нет"], 4, 2])
    eq("Г7 отказ в доступе не повторяет и отдаёт странице целиком", o["отказ в доступе не повторяет"], [[403, "gone", "Доступ закрыт", {"error": "gone"}], 1])
    eq("Г8 слова отказа — понятные, код — отдельно", o["слова отказа"], {
        "словами сервера": [429, "", "Слишком часто. Повторите через минуту", {"error": "Слишком часто. Повторите через минуту", "code": ""}],
        "кодом": [403, "away", "Доступ закрыт", {"error": "away", "since": "2026-12-01"}],
        "код отдельно": [403, "no_person", "Выберите оператора", {"error": "Выберите оператора", "code": "no_person"}],
        "подпись устарела": [401, "", ЗАНОВО, None], "сервер упал": [502, "", СБОЙ, None]})
    eq("Г9 опоздавший ответ не затирает новый", o["опоздавший ответ не затирает новый"], [["b", [2]]])
    eq("Г10 закрытый раздел молчит, но говорит, что ушёл", o["закрытый раздел молчит, но говорит, что ушёл"],
       [[None, {}, 1], 2, {"op": "presence", "online": False, "session": "s"}, True])
    eq("Г11 лишнего на сервер не шлёт", o["лишнего на сервер не шлёт"], {"op": "send", "room": "a", "text": "т"})
    eq("Г12 история и поиск — своими ручками", o["история и поиск"],
       [[{"id": 1}], "https://сервер/api/team/history", {"room": "a", "before": 50}, "https://сервер/api/team/search",
        {"query": "ёлка", "before": 9, "archivedOnly": True}])
    eq("Г13 файл едет один раз, пока помещается в память; сбой не запоминается", o["файл — один раз, пока помещается в память"],
       ["нет сети", 2, 4, 5, "https://сервер/api/team/file/%D1%841", "GET", "Файл недоступен"])
    eq("Г14 загрузка: байты — телом, имя без путей и обмана, конец имени цел", o["загрузка"],
       ["https://сервер/api/team/upload", "POST", True, "application/octet-stream", "tma ПОДПИСЬ",
        {"room": "a", "name": "сх_ема_.png", "mime": "image/png", "duration": 0, "voice": False}, 120, ".webm", True, 3.5])
    eq("Г15 раздел убран — запросы оборваны, новых нет", o["раздел убран — запросы оборваны, новых нет"], ["AbortError", True, None, "AbortError", 1])
    eq("Г16 кружок уходит кружком, голосовое — без этого признака; на большой файл ждём две с половиной минуты", o["кружок"],
       [{"room": "a", "name": "round.webm", "mime": "video/webm", "duration": 7.4, "voice": False, "round": True}, False, [150000] * 3])
    Ф, ф = "data:image/jpeg;base64,", o["фото"] or [None] * 6
    eq("Г17 фото контакта и группы приезжает один раз: дальше страница достаёт его из памяти по метке и говорит серверу, что у неё есть",
       ф[:3], [[[Ф + "1", None], [None, Ф + "2", ""], False], ["м1", "м2"], [[Ф + "1", None], [None, Ф + "2"], False]])
    eq("Г18 фото сняли — оно ушло с экрана, метка забыта и серверу больше не называется", ф[3:], [["м1", "м2"], [["", None], [None, Ф + "2"], False], ["м2"]])
    return True


# ── Д. модуль в работе ─────────────────────────────────────────────────
JS_МОДУЛЬ = r"""
const vm = require('vm');
const D = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {}, БЕДЫ = [];
process.on('unhandledRejection', e => { БЕДЫ.push('обещание: ' + (e && e.message || e)); });
process.on('uncaughtException', e => { БЕДЫ.push('сбой: ' + (e && e.message || e)); });
// Порча обязана оставить код разбираемым: что не разбирается — не поимка, а сорванный прогон.
for(const [имя, код] of Object.entries(D)){
  try{ new vm.Script(код); }
  catch(e){ console.log(JSON.stringify({__разбор: имя + ': ' + e.message})); process.exit(0); }
}
const миг = () => new Promise(r => setImmediate(r));
const набор = () => { const s = new Set(); return {add(...a){ a.forEach(x => s.add(x)); }, remove(...a){ a.forEach(x => s.delete(x)); },
  toggle(x, on){ if(on === undefined) on = !s.has(x); if(on) s.add(x); else s.delete(x); return on; }, contains: x => s.has(x)}; };

// Узел страницы: что у него спросили — то и есть; потомок по одному и тому же запросу — один и тот же.
function узел(имя){
  const дети = new Map(), слуш = {}, attrs = {};
  const e = {имя, hidden: false, disabled: false, inert: false, isConnected: true, textContent: '', value: '', title: '', className: '', html: '',
    dataset: {}, classList: набор(), clientWidth: 200, childElementCount: 0, children: [], videoWidth: 480, videoHeight: 480,
    paused: true, readyState: 4, захватов: 0, убран: false, список: {},
    style: {props: {}, setProperty(k, v){ this.props[k] = String(v); }, removeProperty(k){ delete this.props[k]; }},
    setAttribute(k, v){ attrs[k] = String(v); }, getAttribute: k => k in attrs ? attrs[k] : null, hasAttribute: k => k in attrs,
    removeAttribute(k){ delete attrs[k]; },
    querySelector(s){ if(!дети.has(s)) дети.set(s, узел(s)); return дети.get(s); },
    querySelectorAll: s => e.список[s] || [],
    addEventListener(t, f, o){ (слуш[t] = слуш[t] || []).push(f);
      if(o && o.signal) o.signal.addEventListener('abort', () => { слуш[t] = (слуш[t] || []).filter(x => x !== f); }); },
    removeEventListener(t, f){ слуш[t] = (слуш[t] || []).filter(x => x !== f); },
    шлю(t, ev){ const x = {type: t, target: e, preventDefault(){}, stopPropagation(){}, ...ev}; for(const f of [...(слуш[t] || [])]) f(x); },
    append(){}, prepend(){}, remove(){ e.убран = true; }, replaceChildren(){}, replaceWith(){}, insertAdjacentHTML(){}, contains: () => false,
    closest: () => null, matches: () => false, focus(){}, blur(){}, select(){}, setSelectionRange(){},
    setPointerCapture(){ e.захватов++; }, play(){ e.paused = false; return Promise.resolve(); }, pause(){ e.paused = true; }, load(){},
    get innerHTML(){ return e.html; }, set innerHTML(v){ e.html = String(v); },
    get firstElementChild(){ return e.querySelector(':первый'); }, get firstChild(){ return e.querySelector(':первый'); }};
  return e;
}

// Часы подставные: время идёт, только когда его двигают.
function мир(){
  let сейчас = 1000, номер = 0;
  const ждут = new Map(), LOG = [];
  const завести = (f, ms, повтор) => { ждут.set(++номер, {f, когда: сейчас + (ms || 0), ms: ms || 0, повтор}); LOG.push(['таймер', ms || 0]); return номер; };
  const снять = id => { ждут.delete(id); };
  async function идти(ms){
    const до = сейчас + ms;
    for(;;){
      let ближний = null;
      for(const [id, t] of ждут) if(t.когда <= до && (!ближний || t.когда < ближний[1].когда)) ближний = [id, t];
      if(!ближний) break;
      const [id, t] = ближний;
      сейчас = t.когда;
      if(t.повтор) t.когда += Math.max(1, t.ms); else ждут.delete(id);
      t.f();
      if(!t.повтор) await миг();
    }
    сейчас = до; await миг();
  }
  const документ = {hidden: false, createElement: tag => узел(tag), addEventListener(){}, removeEventListener(){}, execCommand: () => false,
    activeElement: null, body: узел('body'), documentElement: узел('html')};
  const ctx = {document: документ, navigator: {}, console, URL, Blob, File, AbortController, DOMException, btoa,
    performance: {now: () => сейчас}, setTimeout: (f, ms) => завести(f, ms, false), clearTimeout: снять,
    setInterval: (f, ms) => завести(f, ms, true), clearInterval: снять, matchMedia: () => ({matches: true}),
    addEventListener(){}, removeEventListener(){}, open(...a){ LOG.push(['окно', ...a]); }, innerHeight: 800, innerWidth: 400};
  ctx.window = ctx; ctx.globalThis = ctx;
  vm.createContext(ctx);
  return {ctx, LOG, идти, документ};
}
const взять = (m, код, имена) => { vm.runInContext(код + '\n;globalThis.__взять = {' + имена.map(n => n + ':' + n).join(',') + '};', m.ctx); return m.ctx.__взять; };
const ЧАСТИ = [];
const часть = (имя, f) => ЧАСТИ.push([имя, f]);

// ── ссылки ───────────────────────────────────────────────────────────────
const esc = s => String(s).replace(/[<>"'&]/g, k => ({'<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;', '&': '&amp;'}[k]));
часть('ссылки в тексте', async () => {
  const {messageText, messageLinks} = взять(мир(), D.ссылки, ['messageText', 'messageLinks']);
  const якоря = t => [...messageText(t, esc).matchAll(/<a class="messageLink cursor-interaction" href="([^"]*)" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer">([^<]*)<\/a>/g)].map(x => [x[1], x[2]]);
  out['ссылка'] = якоря('Смотри https://example.org/a?b=1&c=2, и ещё HTTP://example.org/x.');
  out['текст вокруг'] = messageText('<b>жирно</b> http://example.org "x"', esc);
  out['не ссылки'] = ['javascript:alert(1)', 'ftp://example.org/a', 'tg://resolve?domain=x', 'https://user:pass@example.org/', 'словоhttps://example.org', 'http://']
    .filter(t => messageText(t, esc).includes('<a '));
  out['без выхода наружу'] = messageText('https://example.org', esc, false);
  out['ссылки сообщения'] = messageLinks({text: 'a https://example.org/1 b', caption: 'https://example.org/1', file: {caption: 'http://example.org/2'}}).map(u => u.href);
});
часть('переход по ссылке', async () => {
  const открыть = тг => { const m = мир(), звали = [];
    if(тг) m.ctx.Telegram = {WebApp: {openLink: тг === 'сбой' ? () => { throw Error('x'); } : u => звали.push(u)}};
    взять(m, D.связка, ['openOut']).openOut('https://example.org/a');
    return [звали, m.LOG.filter(x => x[0] === 'окно').map(x => x.slice(1))]; };
  out['переход'] = {'в телеграме': открыть('есть'), 'в браузере': открыть(''), 'телеграм отказал': открыть('сбой')};
});

// ── копирование ──────────────────────────────────────────────────────────
часть('копирование', async () => {
  const проба = async (буфер, поле, значение = 'текст') => {
    const m = мир(), в_буфере = [], сказано = [], готово = [], поля = [], статусы = [];
    if(буфер !== 'нет') m.ctx.navigator.clipboard = {writeText: async t => { if(буфер === 'закрыт') throw Error('x'); в_буфере.push(t); }};
    m.документ.createElement = tag => { const e = узел(tag); if(tag === 'textarea') поля.push(e); if(tag === 'span') статусы.push(e); return e; };
    m.документ.execCommand = k => { if(k === 'copy' && поле){ в_буфере.push(поля.at(-1).value); return true; } return false; };
    const {wireClipboard} = взять(m, D.связка + '\n' + D.буфер, ['wireClipboard']);
    const root = узел('root'); root.contains = () => true;
    const copyText = wireClipboard({root, signal: new AbortController().signal, allowExternal: true, announce: t => сказано.push(t)});
    const кнопка = узел('кнопка'), знак = кнопка.querySelector('.copyGlyph'), статус = () => (статусы.at(-1) || {});
    await copyText(кнопка, значение, t => сказано.push(t), () => готово.push(1));
    const сразу = [знак.classList.contains('copied'), статус().textContent || ''];
    await m.идти(1100); const секунду = знак.classList.contains('copied');
    await m.идти(200);
    return {в_буфере, сказано, сразу, секунду, потом: [знак.classList.contains('copied'), статус().убран === true, готово.length], поля: поля.map(p => p.убран)};
  };
  out['копирование'] = {'буфер открыт': await проба('есть', false), 'буфер закрыт': await проба('закрыт', true), 'буфера нет': await проба('нет', true),
    'не вышло': await проба('закрыт', false), 'нечего': await проба('есть', false, '')};
});

// ── запись: одна кнопка ──────────────────────────────────────────────────
function запись(нач = {}){
  const m = мир(), LOG = m.LOG, button = узел('кнопка'), host = узел('строка');
  button.html = '<svg/>'; button.setAttribute('aria-label', 'Записать голосовое');
  const дорожка = вид => ({kind: вид, label: '', стоп: 0, stop(){ this.стоп++; }, getSettings: () => ({facingMode: 'user'})});
  const потоки = [], писари = [];
  let пустить = null;
  if(!нач.безУстройств){
    m.ctx.navigator.mediaDevices = {
      getUserMedia(c){ LOG.push(['доступ', c]);
        const д = [дорожка('audio'), ...(c.video ? [дорожка('video')] : [])];
        const поток = {д, getTracks: () => д, getAudioTracks: () => д.filter(t => t.kind === 'audio'), getVideoTracks: () => д.filter(t => t.kind === 'video')};
        потоки.push(поток);
        if(нач.отказ) return Promise.reject(Object.assign(Error('x'), {name: 'NotAllowedError'}));
        return нач.долго ? new Promise(r => { пустить = () => r(поток); }) : Promise.resolve(поток); },
      enumerateDevices: async () => []};
    m.ctx.MediaRecorder = class { constructor(input, settings){ this.settings = settings; this.mimeType = settings.mimeType || ''; this.state = 'inactive'; писари.push(this); }
      static isTypeSupported(x){ return x === 'audio/webm;codecs=opus' || x === 'video/webm;codecs=vp8,opus'; }
      start(){ this.state = 'recording'; }
      stop(){ this.state = 'inactive'; queueMicrotask(() => { if(this.ondataavailable) this.ondataavailable({data: new Blob(['x'.repeat(нач.вес || 4000)])}); if(this.onstop) this.onstop(); }); } };
  }
  // Микрофон даёт ровный звук заданной силы: что из него выйдет на кнопке, решает код записи.
  if(нач.сила) m.ctx.AudioContext = class { constructor(){ this.state = 'running'; }
    createAnalyser(){ return {fftSize: 0, getFloatTimeDomainData(w){ w.fill(нач.сила.v); }, getByteTimeDomainData(b){ b.fill(128 + Math.round(нач.сила.v * 128)); }}; }
    createMediaStreamSource(){ return {connect(){}}; } resume(){ return Promise.resolve(); } close(){ this.state = 'closed'; return Promise.resolve(); } };
  const {wireRecorder} = взять(m, D.запись, ['wireRecorder']);
  const ушло = [], ошибки = [];
  const rec = wireRecorder({button, host, onReady: (file, сек, круг) => ушло.push([file.name, file.type, сек, круг === true]),
    onError: t => ошибки.push(t), haptic(){}, icon: n => '<svg ' + n + '/>', onMode(){}});
  const палец = (t, влево = 0, вверх = 0) => button.шлю(t, {isPrimary: true, button: 0, pointerId: 7, clientX: 100 - влево, clientY: 100 - вверх, detail: 1});
  return {m, button, host, rec, ушло, ошибки, писари, палец, пустить: () => пустить && пустить(),
    вид: () => [button.dataset.mode, button.dataset.rec || '', button.getAttribute('aria-label')],
    выключено: () => потоки.map(p => p.д.map(t => t.стоп > 0)),
    доступы: () => LOG.filter(x => x[0] === 'доступ').map(x => x[1]), пределы: () => LOG.filter(x => x[0] === 'таймер' && x[1] >= 30000).map(x => x[1]),
    // касание: нажали, отпустили, следом пришёл click; удержание: нажали и держим
    async касание(){ палец('pointerdown'); await m.идти(90); палец('pointerup'); button.шлю('click', {detail: 1}); await миг(); },
    async удержать(ms = 300){ палец('pointerdown'); await m.идти(ms); },
    async отпустить(влево = 0, вверх = 0){ палец('pointerup', влево, вверх); button.шлю('click', {detail: 1}); await миг(); await миг(); }};
}
часть('касание', async () => { const s = запись(), шаг = [s.вид()];
  await s.касание(); шаг.push(s.вид()); await s.касание(); шаг.push(s.вид());
  out['касание'] = [шаг, s.доступы().length, s.ушло.length]; });
часть('голосовое', async () => { const s = запись(); await s.удержать(); await s.m.идти(2000);
  const идёт = [s.вид()[1], s.писари.map(p => p.state)];
  await s.отпустить();
  out['голосовое'] = {доступ: s.доступы(), поток: s.писари.map(p => p.settings), идёт, ушло: s.ушло, ошибки: s.ошибки, выключено: s.выключено(),
    после: s.вид(), предел: s.пределы()}; });
часть('кружок', async () => { const s = запись(); await s.касание(); await s.удержать(); await s.m.идти(2000); await s.отпустить();
  out['кружок'] = {доступ: s.доступы(), поток: s.писари.map(p => p.settings), ушло: s.ушло, ошибки: s.ошибки, выключено: s.выключено(), предел: s.пределы()}; });
часть('кружок велик', async () => { const s = запись({вес: 11 * 1024 * 1024}); await s.касание(); await s.удержать(); await s.m.идти(2000); await s.отпустить();
  out['кружок велик'] = [s.ушло, s.ошибки, s.выключено()]; });
часть('уровень', async () => { const сила = {v: 0.003}, s = запись({сила}); await s.удержать(); await s.m.идти(400);
  const шаг = [s.button.style.props['--level']];
  for(const v of [0.3, 0.15, 0.003]){ сила.v = v; await s.m.идти(65); шаг.push(s.button.style.props['--level']); }
  await s.отпустить();
  out['уровень'] = [шаг, s.ушло.length, s.ошибки]; });
часть('коротко', async () => { const s = запись(); await s.удержать(); await s.m.идти(200); await s.отпустить();
  out['коротко'] = [s.ушло, s.ошибки, s.вид()[1], s.выключено()]; });
часть('влево', async () => { const s = запись(); await s.удержать(); await s.m.идти(1000); s.палец('pointermove', 80, 0); await миг();
  const сразу = [s.вид()[1], s.выключено()];
  await s.отпустить(80, 0);
  out['влево'] = [сразу, s.ушло, s.ошибки]; });
часть('замок', async () => { const s = запись(); await s.удержать(); await s.m.идти(1000); s.палец('pointermove', 0, 60); await миг();
  const замок = [s.host.classList.contains('recLocked'), s.button.getAttribute('aria-label')];
  await s.отпустить(0, 60); await s.m.идти(3000);
  const держит = [s.писари.map(p => p.state), s.ушло.length];
  s.палец('pointerdown'); await s.отпустить();
  out['замок'] = [замок, держит, s.ушло, s.выключено()]; });
часть('до разрешения', async () => { const s = запись({долго: true}); await s.удержать(); const спросили = s.доступы().length;
  await s.отпустить(); s.пустить(); await миг(); await миг();
  out['до разрешения'] = [спросили, s.выключено(), s.писари.length, s.ушло, s.ошибки, s.вид()[1]]; });
часть('отказ', async () => { const s = запись({отказ: true}); await s.удержать(); await миг(); await миг();
  out['отказ'] = [s.ошибки, s.вид()[1]]; });
часть('нет устройств', async () => { const s = запись({безУстройств: true}); await s.удержать(); await миг(); const голос = s.ошибки.slice();
  await s.отпустить(); await s.касание(); await s.удержать(); await миг();
  out['нет устройств'] = [голос, s.ошибки.slice(голос.length)]; });
часть('выключена', async () => { const s = запись(); s.button.disabled = true;
  s.палец('pointerdown'); await s.m.идти(400); await s.отпустить();
  out['выключена'] = [s.вид()[0], s.доступы().length, s.button.захватов, s.rec.active()]; });
часть('брошена', async () => { const s = запись(); await s.удержать(); await s.m.идти(1000); const шла = s.rec.active(); s.rec.cancel(); await миг();
  out['брошена'] = [шла, s.rec.active(), s.ушло, s.выключено(), s.вид()[1]]; });

// ── запись после обрезки: настоящая сборка WAV, декодер подставной ───────
часть('обрезка', async () => {
  const m = мир(), декодеры = [], ЗВУК = new Map();
  m.ctx.OfflineAudioContext = class { constructor(каналов, длина, частота){ this.sampleRate = частота; декодеры.push([каналов, частота]); }
    async decodeAudioData(bytes){ const pcm = ЗВУК.get(new Uint8Array(bytes)[0]); return {getChannelData: () => pcm}; } };
  const {exportRecording} = взять(m, D.вывоз, ['exportRecording']);
  const тон = (метка, сек, сила) => { ЗВУК.set(метка, new Float32Array(Math.round(сек * 48000)).fill(сила)); return new File([new Uint8Array([метка])], 'voice.webm', {type: 'audio/webm'}); };
  // из первой записи — секунда из середины, из второй — вся; вторая вдвое тише и с обратным знаком
  const file = await exportRecording([{file: тон(1, 2, 0.01), start: 0.5, end: 1.5, duration: 2}, {file: тон(2, 1, -0.005), start: 0, end: 1, duration: 1}], {});
  const b = Buffer.from(await file.arrayBuffer()), n = (b.length - 44) / 2, s = i => i < n ? b.readInt16LE(44 + 2 * i) : null, r = b.readUInt32LE(24), к = Math.round(r * .005);
  out['обрезка'] = {файл: [file.name, file.type], вид: [b.toString('latin1', 0, 4), b.toString('latin1', 8, 16), b.readUInt16LE(20), b.readUInt16LE(22), r, b.readUInt16LE(34)],
    длина: n, декодер: декодеры.slice(), начало: [s(0), s(к / 2), s(к)], середина: s(r / 2), стык: [s(r - 1 - к / 2), s(r - 1), s(r), s(r + к / 2)], вторая: s(r + r / 2), конец: s(n - 1)};
  ЗВУК.set(0, new Float32Array(48000).fill(0.01));
  let отказ = null;
  try{ await exportRecording([{file: {size: 11 * 1024 * 1024, arrayBuffer: async () => new ArrayBuffer(1)}, start: 0, end: 1, duration: 1}], {}); }catch(e){ отказ = e.message; }
  out['обрезка: больше десяти мегабайт'] = отказ;
});

// ── плеер ────────────────────────────────────────────────────────────────
function плеер(нач = {}){
  const m = мир(), звуки = [], сказано = [], переходы = [], кончено = [], бары = [];
  class Audio { constructor(src){ this.src = src || ''; this.paused = true; this.ended = false; this.playbackRate = 1; this.defaultPlaybackRate = 1;
      this.readyState = 4; this.currentTime = 0; this.duration = NaN; this.seeking = false; this.L = {}; this.игр = 0; this.пауз = 0; звуки.push(this); }
    play(){ this.игр++; this.paused = false; this.шлю('play'); return Promise.resolve(); }
    pause(){ this.пауз++; const был = this.paused; this.paused = true; if(!был) this.шлю('pause'); }
    addEventListener(t, f, o){ (this.L[t] = this.L[t] || []).push(f);
      if(o && o.signal) o.signal.addEventListener('abort', () => { this.L[t] = (this.L[t] || []).filter(x => x !== f); }); }
    шлю(t){ for(const f of [...(this.L[t] || [])]) f({type: t, target: this}); }
    removeAttribute(k){ if(k === 'src') this.src = ''; } load(){} }
  m.ctx.Audio = Audio;
  let адрес = 0, дай = null;
  m.ctx.URL = {createObjectURL: () => 'blob:запись' + (++адрес), revokeObjectURL(){}};
  m.документ.createElement = tag => { const e = узел(tag); бары.push(e); return e; };
  const {wirePlayback} = взять(m, D.связка + '\n' + D.плеер, ['wirePlayback']);
  const p = wirePlayback({root: узел('root'), signal: new AbortController().signal,
    service: {blob: () => нач.долго ? new Promise(r => { дай = r; }) : нач.сбой ? Promise.reject(Error('x')) : Promise.resolve('данные' in нач ? нач.данные : new Blob(['x']))},
    get: id => ({name: {u1: 'Артём', u2: 'Олеся'}[id] || '?'}), groupName: room => room === 'g' ? 'Смена B3' : '',
    duration: s => Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0'),
    canPlay: () => true, haptic(){}, announce: t => сказано.push(t), jump: (room, id) => переходы.push([room, id]), finished: x => кончено.push(x.id),
    queue: () => [], gap: () => 100, bottom(){}});
  const bar = бары[0], $ = s => bar.querySelector(s);
  // Меню скорости — из разметки плеера: закрыто, в нём ползунок и список.
  const список = [...bar.html.matchAll(/<button type="button" value="([^"]+)">([^<]*)<\/button>/g)].map(x => [x[1], x[2]]);
  const кнопки = список.map(([v]) => { const b = узел('button'); b.value = v; b.matches = s => s === 'button'; return b; });
  $('.pbOptions').список.button = кнопки;
  $('.pbOptions').hidden = / class="pbOptions"[^>]* hidden>/.test(bar.html);
  const ползунок = (bar.html.match(/<input type="range" min="(\d+)" max="(\d+)" value="(\d+)" aria-label="Скорость воспроизведения">/) || []).slice(1).map(Number);
  const сообщение = (id, author = 'u1', file = {}) => ({id, author, file: {id: 'f' + id, voice: true, mime: 'audio/mp4', duration: 7, name: 'voice.m4a', ...file}});
  const КРУЖОК = {voice: false, round: true, mime: 'video/mp4', name: 'round.mp4'}, ПЕСНЯ = {voice: false, mime: 'audio/mpeg', name: 'Песня.mp3'};
  return {m, p, bar, $, звуки, сказано, переходы, кончено, список, ползунок, кнопки, сообщение, КРУЖОК, ПЕСНЯ, Audio, дай: v => дай(v),
    подпись: () => [$('.pbCaption strong').textContent, $('.pbKind').textContent], линии: () => [$('.pbSeek').hidden, $('.pbTrack').hidden],
    скорость: () => $('.pbRate span').textContent};
}
часть('разбужен', async () => { const s = плеер({долго: true}), идёт = s.p.audio('d', s.сообщение(5)), з = s.звуки[0] || {src: ''};
  const сразу = [s.звуки.length, з.src.startsWith('data:audio/wav;base64,'), з.игр, s.bar.hidden];
  s.дай(new Blob(['x'])); await идёт; await миг();
  out['разбужен'] = [сразу, s.звуки.length, з.src, з.paused, s.bar.hidden, s.сказано]; });
часть('не доехала', async () => { const s = плеер({сбой: true}); await s.p.audio('d', s.сообщение(5)); await миг();
  out['не доехала'] = [s.звуки.map(a => [a.paused, a.пауз > 0]), s.сказано, s.bar.hidden]; });
часть('уже не нужна', async () => { const s = плеер({долго: true}), идёт = s.p.audio('d', s.сообщение(5)), з = s.звуки[0] || {};
  s.p.stop();                                                              // плеер закрыли, пока запись ехала
  s.дай(new Blob(['x'])); await идёт; await миг();
  const т = плеер({данные: 'data:text/html,x'}); await т.p.audio('d', т.сообщение(5)); await миг();
  out['уже не нужна'] = [[s.звуки.length, з.paused, s.bar.hidden, s.сказано], [т.звуки.map(a => a.paused), т.bar.hidden, т.сказано]]; });
часть('подписи', async () => { const s = плеер(), вид = {};
  await s.p.audio('d', s.сообщение(1)); вид['голосовое'] = [s.подпись(), s.линии()];
  await s.p.audio('g', s.сообщение(2, 'u2')); вид['голосовое в группе'] = [s.подпись(), s.линии()];
  await s.p.audio('d', s.сообщение(3, 'u2', s.ПЕСНЯ)); вид['музыка'] = [s.подпись(), s.линии()];
  s.p.video('d', s.сообщение(4, 'u1', s.КРУЖОК), new s.Audio('blob:к')); вид['кружок'] = [s.подпись(), s.линии()];
  s.p.video('g', s.сообщение(6, 'u1', s.КРУЖОК), new s.Audio('blob:к')); вид['кружок в группе'] = [s.подпись(), s.линии()];
  s.p.video('d', s.сообщение(7, 'u1', {voice: false, mime: 'video/mp4', name: 'video.mp4'}), new s.Audio('blob:в')); вид['видео'] = [s.подпись(), s.линии()];
  out['подписи'] = вид; });
часть('скорость', async () => { const s = плеер(); await s.p.audio('d', s.сообщение(1)); const шаги = [s.скорость()];
  for(let i = 0; i < 4; i++){ s.$('.pbRate').onclick({detail: 1}); шаги.push(s.скорость()); }
  await s.p.audio('d', s.сообщение(2)); const второе = [s.звуки.at(-1).playbackRate, s.звуки.at(-1).defaultPlaybackRate, s.скорость()];
  await s.p.audio('d', s.сообщение(3, 'u2', s.ПЕСНЯ)); const музыка = s.звуки.at(-1).playbackRate;
  await s.p.audio('d', s.сообщение(4));
  out['скорость'] = [шаги, второе, музыка, s.звуки.at(-1).playbackRate]; });
часть('меню скорости', async () => { const s = плеер(); await s.p.audio('d', s.сообщение(1)); const меню = s.$('.pbOptions'), rate = s.$('.pbRate'), ход = s.$('.pbOptions input');
  const шаг = [меню.hidden];
  rate.onpointerdown({button: 0}); await s.m.идти(300); шаг.push(меню.hidden); await s.m.идти(200); шаг.push(меню.hidden);
  rate.onclick({detail: 1}); шаг.push(меню.hidden);                        // палец убрали после удержания: меню остаётся
  ход.value = '25'; ход.oninput(); const верх = s.скорость(); ход.value = '2'; ход.oninput(); const низ = s.скорость();
  меню.onclick({target: s.кнопки[2] || {matches: () => false}});
  out['меню скорости'] = {шаг, края: [верх, низ], выбор: [s.скорость(), меню.hidden, s.кнопки.map(b => b.getAttribute('aria-pressed'))], список: s.список, ползунок: s.ползунок}; });
часть('управление', async () => { const s = плеер(); await s.p.audio('d', s.сообщение(1)); const з = s.звуки.at(-1);
  s.$('.pbInfo').onclick(); s.$('.pbToggle').onclick(); const пауза = з.paused; s.$('.pbToggle').onclick(); const снова = з.paused;
  s.$('.pbClose').onclick();
  out['управление'] = [s.переходы, пауза, снова, s.bar.hidden, з.paused, s.кончено, s.p.current()]; });
часть('доиграло', async () => { const s = плеер(), к = new s.Audio('blob:к'); к.paused = false; к.duration = 5;
  s.p.video('d', s.сообщение(4, 'u1', s.КРУЖОК), к);
  const шёл = s.bar.hidden; к.currentTime = 5; к.pause();                   // вебвью: в конце — пауза, а не ended
  const г = плеер(); await г.p.audio('d', г.сообщение(1)); const з = г.звуки.at(-1); з.ended = true; з.шлю('ended');
  out['доиграло'] = [шёл, s.bar.hidden, s.кончено, г.bar.hidden, г.кончено]; });

// ── раздел: настоящая связка, пакет подставной ───────────────────────────
часть('раздел', async () => {
  const m = мир(), LOG = m.LOG, хуки = [], узлы = [];
  let хост = null, слой = 'off';
  const ui = {ready: Promise.resolve(), pause(){ LOG.push(['ui', 'pause']); }, resume(){ LOG.push(['ui', 'resume']); }, seen(){ LOG.push(['ui', 'seen']); },
    refreshCalls(){}, back: () => false, destroy(){ LOG.push(['ui', 'destroy']); }, openTab: async () => {}, openChat(){}, openUser: async () => {}, refresh: async () => {}};
  const было = () => { const r = LOG.filter(x => x[0] === 'ui').map(x => x[1]); LOG.length = 0; return r; };
  m.ctx.mountTeam = (root, service, host) => { хост = host; return {...ui, ready: service.state().then(() => {}, () => {})}; };
  m.ctx.CSS = ''; m.ctx.icons = {};
  m.ctx.fetch = async () => ({ok: true, status: 200, json: async () => ({me: 'я', users: [], invites: [], rooms: [], tag: 'т'})});
  let тень = null;
  m.документ.createElement = tag => { const e = узел(tag); e.attachShadow = () => (тень = узел('тень')); узлы.push(e); return e; };
  const {mount} = взять(m, D.раздел, ['mount']);
  const раздел = mount({api: () => 'https://сервер', headers: () => ({}), engine: () => null, calls: () => ({mode: () => слой, log: () => [], unread: () => 0}),
    hooks: {cover: on => хуки.push(on), badge(){}, haptic(){}}});
  const el = узлы[0], корень = m.документ.documentElement, вид = () => [el.dataset.open, el.inert, корень.classList.contains('team-open'), раздел.isOpen()];
  const закрыт = вид();
  раздел.open();
  const шапка = тень.querySelector('.tmBox').querySelector(':первый').querySelector('.hubPane').html;
  out['стрелка выхода'] = (шапка.match(/<button class="([^"]*)" type="button" aria-label="([^"]*)" data-action="([^"]*)"><svg width="(\d+)"/) || []).slice(1);
  await миг(); await миг();
  out['раздел открыт'] = [el.id, закрыт, вид(), хуки.slice(), хост.isCovered(), typeof хост.leaveSection];
  слой = 'call'; const подВызовом = хост.isCovered(); слой = 'off'; было();
  хост.leaveSection();
  out['раздел закрыт стрелкой'] = [подВызовом, вид(), хост.isCovered(), было(), хуки.slice()];
  раздел.open(); await миг();
  out['раздел открыт снова'] = [вид(), было()];
  раздел.event('ended', {}); const сразу = было(); await m.идти(700);
  out['звонок кончился'] = [сразу, было()];
  раздел.destroy();
  out['раздел убран'] = [вид(), el.убран, было()];
});

(async () => {
  for(const [имя, f] of ЧАСТИ){ try{ await f(); }catch(e){ БЕДЫ.push(имя + ': ' + String(e && e.stack || e).split('\n').slice(0, 2).join(' | ')); } }
  await миг();
  out.__беды = БЕДЫ;
  console.log(JSON.stringify(out));
})();
"""


def кусок(src, начало, конец="\n}\n"):
    """От строки, что начинается с «начало», до первого «конец»; такая строка в тексте одна."""
    ms = [m.start() for m in re.finditer(r"^" + re.escape(начало), src, re.M)]
    if len(ms) != 1:
        raise ValueError(f"«{начало}» встречается {len(ms)} раз")
    return src[ms[0]:src.index(конец, ms[0]) + len(конец)]


def работа(eq, тексты):
    код, связь = тексты["код"], тексты["связка"]
    try:
        вход = {
            "связка": "\n".join([кусок(связь, "const HUSH=(()=>{", "\n})()\n"), кусок(связь, "function wakePlayer("),
                                 кусок(связь, "async function copyOut("), кусок(связь, "function openOut(")]),
            "ссылки": "\n".join(кусок(код, имя) for имя in ("function* messageURLs(", "function messageLinks(", "function messageText(")),
            "буфер": кусок(код, "function wireClipboard("),
            "запись": кусок(код, "function wireRecorder("),
            "вывоз": кусок(код, "async function exportRecording("),
            "плеер": кусок(код, "function wirePlayback("),
            "раздел": кусок(связь, "let SHADOW=null", "\n") + связь[связь.index("//==[after]"):],
        }
    except ValueError as e:
        eq("Д0 куски модуля и связки нашлись", str(e), "")
        return False
    o, ошибка = _node(JS_МОДУЛЬ, вход)
    if not ошибка and o["__разбор"]:
        ошибка = "код не разбирается — " + o["__разбор"]
    if not ошибка and o["__беды"]:
        ошибка = "сценарий сорвался — " + "; ".join(o["__беды"])[:600]
    if ошибка:
        eq("Д0 модуль исполнился", ошибка, "")
        return False

    # ссылки
    адрес = "https://example.org/a?b=1&amp;c=2"
    eq("Д1 ссылка в сообщении: адрес целиком, написание — как у человека, запятая и точка после неё — уже текст", o["ссылка"],
       [[адрес, адрес], ["http://example.org/x", "HTTP://example.org/x"]])
    eq("Д2 вокруг ссылки — текст, а не разметка; открытая страница нашу не видит", o["текст вокруг"],
       '&lt;b&gt;жирно&lt;/b&gt; <a class="messageLink cursor-interaction" href="http://example.org/" target="_blank" rel="noopener noreferrer" '
       'referrerpolicy="no-referrer">http://example.org</a> &quot;x&quot;')
    eq("Д3 не ссылки: другие схемы, адрес с именем и паролем, середина слова", o["не ссылки"], [])
    eq("Д4 где наружу нельзя — подчёркнуто, но не открывается", o["без выхода наружу"], '<span class="messageLink">https://example.org</span>')
    eq("Д5 ссылки сообщения — из текста и подписей, без повторов", o["ссылки сообщения"], ["https://example.org/1", "http://example.org/2"])
    вкладка = [[], [["https://example.org/a", "_blank", "noopener"]]]
    eq("Д6 ссылку открывает телеграм; в браузере и при его отказе — новая вкладка без доступа к нашей странице", o["переход"],
       {"в телеграме": [["https://example.org/a"], []], "в браузере": вкладка, "телеграм отказал": вкладка})

    # копирование
    коп = Пусто(o["копирование"] or {})
    вышло = {"в_буфере": ["текст"], "сказано": [], "сразу": [True, "Скопировано"], "секунду": True, "потом": [False, True, 1]}
    eq("Д7 скопировано: текст в буфере, значок на секунду сменился галочкой и вернулся", коп["буфер открыт"], {**вышло, "поля": []})
    eq("Д8 буфер телеграма закрыт или его нет — копируем через поле и убираем его", [коп["буфер закрыт"], коп["буфера нет"]], [{**вышло, "поля": [True]}] * 2)
    eq("Д9 не скопировалось — сказано словами, галочки нет", коп["не вышло"],
       {"в_буфере": [], "сказано": ["Не удалось скопировать"], "сразу": [False, ""], "секунду": False, "потом": [False, True, 0], "поля": [True]})
    eq("Д10 копировать нечего — ничего и не происходит", коп["нечего"],
       {"в_буфере": [], "сказано": [], "сразу": [False, ""], "секунду": False, "потом": [False, False, 0], "поля": []})

    # запись: одна кнопка
    ГОЛОС, КРУГ = "Записать голосовое", "Записать видеосообщение"
    звук = {"channelCount": {"ideal": 1}, "echoCancellation": False, "noiseSuppression": False, "autoGainControl": False}
    eq("Д11 короткое касание меняет микрофон и кружок: ничего не пишет и доступ не спрашивает", o["касание"],
       [[["voice", "", ГОЛОС], ["round", "", КРУГ], ["voice", "", ГОЛОС]], 0, 0])
    г = Пусто(o["голосовое"] or {})
    eq("Д12 голосовое по удержанию: микрофон как есть — без самоусиления, шумоподавления и эхоподавления", г["доступ"], [{"audio": звук, "video": False}])
    eq("Д13 голосовое пишется на 128 кбит/с", г["поток"], [{"mimeType": "audio/webm;codecs=opus", "audioBitsPerSecond": 128000}])
    eq("Д14 палец убран — голосовое ушло, микрофон выключен, кнопка прежняя", [г["идёт"], г["ушло"], г["ошибки"], г["выключено"], г["после"]],
       [["recording", ["recording"]], [["voice.webm", "audio/webm", 2.02, False]], [], [[True]], ["voice", "", ГОЛОС]])
    eq("Д15 голосовое — не дольше двух минут", г["предел"], [120000])
    к = Пусто(o["кружок"] or {})
    eq("Д16 кружок по удержанию: камера на себя, квадрат 480, звук — как у голосового", к["доступ"],
       [{"audio": звук, "video": {"facingMode": {"ideal": "user"}, "width": {"ideal": 480}, "height": {"ideal": 480}, "aspectRatio": {"ideal": 1},
                                  "frameRate": {"ideal": 24, "max": 30}}}])
    eq("Д17 кружок: 64 кбит/с звука и 0,9 Мбит/с картинки — минута проходит в десять мегабайт", к["поток"],
       [{"mimeType": "video/webm;codecs=vp8,opus", "audioBitsPerSecond": 64000, "videoBitsPerSecond": 900000}])
    eq("Д18 палец убран — ушёл кружок, камера и микрофон выключены", [к["ушло"], к["ошибки"], к["выключено"]],
       [[["round.webm", "video/webm", 2.02, True]], [], [[True, True]]])
    eq("Д19 кружок — не дольше минуты", к["предел"], [60000])
    eq("Д20 кружок больше десяти мегабайт не уходит: сказано словами, камера выключена", o["кружок велик"],
       [[], ["Видео больше 10 МБ. Запишите более короткий ролик."], [[True, True]]])
    eq("Д21 уровень на кнопке: тихая речь видна, громкое — в полный рост, дальше — от самого громкого за запись", o["уровень"],
       [["0.69", "1.00", "0.82", "0.10"], 1, []])
    eq("Д22 короче трети секунды — ничего не уходит, ошибки нет, микрофон выключен", o["коротко"], [[], [], "", [[True]]])
    eq("Д23 влево — отмена: запись брошена сразу, микрофон выключен", o["влево"], [["", [[True]]], [], []])
    eq("Д24 вверх — замок: палец убран, запись идёт; нажатие отправляет", o["замок"],
       [[True, "Отправить голосовое"], [["recording"], 0], [["voice.webm", "audio/webm", 4.02, False]], [[True]]])
    eq("Д25 палец убрали раньше разрешения — микрофон включённым не остаётся", o["до разрешения"], [1, [[True]], 0, [], [], ""])
    eq("Д26 в доступе отказано — сказано, где разрешить", o["отказ"], [["Разрешите доступ к микрофону в настройках устройства."], ""])
    eq("Д27 нет микрофона и камеры — слова без совета открыть по HTTPS", o["нет устройств"],
       [["Микрофон недоступен. Прикрепите аудиофайл."], ["Камера недоступна."]])
    eq("Д28 кнопка выключена на время разговора: не пишет, режим не меняет, палец не держит", o["выключена"], ["voice", 0, 0, False])
    eq("Д29 раздел закрыли — запись брошена, микрофон выключен", o["брошена"], [True, False, [], [[True]], ""])

    # запись после обрезки
    об = Пусто(o["обрезка"] or {})
    eq("Д30 запись после обрезки — WAV: один канал, 32 кГц, 16 бит, ровно выбранные куски", [об["файл"], об["вид"], об["длина"], об["декодер"]],
       [["voice.wav", "audio/wav"], ["RIFF", "WAVEfmt ", 1, 1, 32000, 16], 64000, [[1, 32000]]])
    eq("Д31 края кусков — плавно: на склейке ноль, щелчка нет", [об["начало"], об["стык"], об["конец"]], [[0, 14746, 29491], [14746, 0, 0, -7373], 0])
    eq("Д32 тихая запись перед 16 битами поднята до полной шкалы, куски — в прежнем отношении", [об["середина"], об["вторая"]], [29491, -14746])
    eq("Д33 запись больше десяти мегабайт в обработку не идёт", o["обрезка: больше десяти мегабайт"], "Не удалось обработать запись в этом браузере.")

    # верхний плеер
    eq("Д34 проигрыватель разбужен в самом нажатии и играет запись сам: второго не заводим", o["разбужен"],
       [[1, True, 1, True], 1, "blob:запись1", False, False, []])
    eq("Д35 запись не доехала — проигрыватель остановлен, сказано словами", o["не доехала"], [[[True, True]], ["Не удалось загрузить аудио"], True])
    eq("Д36 запись приехала, когда плеер уже закрыли, или это не звук — разбуженный проигрыватель остановлен", o["уже не нужна"],
       [[1, True, True, []], [[True], True, ["Файл недоступен"]]])
    под = o["подписи"] or {}
    eq("Д37 плеер: имя и вид записи, в группе — её название, у музыки — название и отправитель", {k: v[0] for k, v in под.items()},
       {"голосовое": ["Артём", "Голосовое сообщение"], "голосовое в группе": ["Олеся", "Смена B3"], "музыка": ["Песня", "Олеся"],
        "кружок": ["Артём", "Видеосообщение"], "кружок в группе": ["Артём", "Смена B3"], "видео": ["Артём", "Видео"]})
    eq("Д38 линия перемотки — у голосовых, музыки и видео; у кружка её нет", {k: v[1] for k, v in под.items()},
       {"голосовое": [False, False], "голосовое в группе": [False, False], "музыка": [False, False], "кружок": [True, True],
        "кружок в группе": [True, True], "видео": [False, False]})
    eq("Д39 скорость касанием: 1× → 1.5× → 2× → 1×; следующее голосовое — с выбранной, музыка — с обычной", o["скорость"],
       [["1×", "1.5×", "2×", "1×", "1.5×"], [1.5, 1.5, "1.5×"], 1, 1.5])
    мс = Пусто(o["меню скорости"] or {})
    eq("Д40 удержание скорости открывает меню, и оно остаётся, когда палец убран", мс["шаг"], [True, True, False, False])
    eq("Д41 в меню — ползунок от 0.2× до 2.5× и список «0.5× · Обычная · 1.5× · 2×»", [мс["ползунок"], мс["края"], мс["список"]],
       [[2, 25, 10], ["2.5×", "0.2×"], [["0.5", "0.5×"], ["1", "Обычная"], ["1.5", "1.5×"], ["2", "2×"]]])
    eq("Д42 выбрали скорость в списке — она стоит, отмечена, меню закрыто", мс["выбор"], ["1.5×", True, ["false", "false", "true", "false"]])
    eq("Д43 плеер: переход к сообщению, пауза и снова звук; закрыли — звук остановлен, плеера нет", o["управление"],
       [[["d", 1]], True, False, True, True, [1], None])
    eq("Д44 доиграло — плеер закрылся сам: и кружок, вставший в конце, и голосовое", o["доиграло"], [False, True, [4], True, [1]])

    # раздел на странице
    eq("Д45 пока едут данные, стрелка выхода — та же, что рисует пакет", [o["стрелка выхода"], код.count(
        "btn('leaveSection','Вернуться в AMBAR',icon('ChevronLeft',23),'ic glass exitTeam'")],
       [["cursor-interaction ic glass exitTeam hubClose", "Вернуться в AMBAR", "hubClose", "23"], 1])
    eq("Д46 раздел закрыт — невидим и нажатий не берёт; открыт — виден, страница об этом знает, выход отдан пакету", o["раздел открыт"],
       ["ambarTeam", ["0", True, False, False], ["1", False, True, True], [True], False, "function"])
    eq("Д47 стрелка пакета закрывает раздел: запись, звук и кружки выключены, страница отпущена; под экраном вызова раздел не на виду",
       o["раздел закрыт стрелкой"], [True, ["0", True, False, False], True, ["pause"], [True, False]])
    eq("Д48 открыли снова — прочитано, кружки идут дальше", o["раздел открыт снова"], [["1", False, True, True], ["seen", "resume"]])
    eq("Д49 разговор кончился — через полсекунды прочитано, кружки идут дальше", o["звонок кончился"], [[], ["seen", "resume"]])
    eq("Д50 раздел убран — пакет остановлен и снят со страницы", o["раздел убран"], [["0", True, False, False], True, ["pause", "destroy"]])
    return True


# ── Е. порчи ───────────────────────────────────────────────────────────
def порчи(тексты):
    замены = {имя: (new, old) for ряд in B.SWAPS.values() for имя, old, new, _ in ряд}

    def без(*имена):
        """Сборка без наших замен: на их месте снова код пакета."""
        return [замены[имя][0] for имя in имена], [замены[имя][1] for имя in имена]

    НА_ТРЁХ = (
        ("«Связь» открывает прежний телефон", "  if(раздел) return раздел.open(где);\n", ""),
        ("раздел не знает, где открыться", "  if(раздел) return раздел.open(где);\n", "  if(раздел) return раздел.open();\n"),
        ("события до раздела не доходят", "  if(раздел) раздел.event(t, d);\n", "  if(раздел && t !== 'recent') раздел.event(t, d);\n"),
        ("скрытый режим теряет число", "  else if(t === 'team'){ TEAM_NEW = Number(d.unread) || 0; callMark(); }", "  else if(t === 'team'){ }"),
        ("цифра — только пропущенные", "  const n = CALL_MISS + TEAM_NEW;\n", "  const n = CALL_MISS;\n"),
        ("цифра — только непрочитанное", "  const n = CALL_MISS + TEAM_NEW;\n", "  const n = TEAM_NEW;\n"),
        ("скрытый режим оставляет раздел на экране", "    try{ if(TEAM){ TEAM.destroy(); TEAM = null; } }catch(e){}\n", ""),
        ("тап по шапке раздела увозит страницу под ним", ",#ambarCalls,#ambarTeam';", ",#ambarCalls';"),
        ("версия модуля разошлась", re.search(r"ambar-team\.js\?v=\d+", тексты["star"]).group(0), "ambar-team.js?v=99"),
        ("при открытом разделе свёрнутый звонок — под ним", re.search(re.escape(ОТКРЫТ) + r"\{z-index:\d+\}", тексты["star"]).group(0), ОТКРЫТ + "{z-index:149}"),
    )
    вышло = []
    for кто in СТРАНИЦЫ:
        for имя, было, стало in НА_ТРЁХ:
            if кто == "star" and было.startswith("    try{ if(TEAM)"):
                было = было[2:]
            if было.startswith(ОТКРЫТ):
                было = re.search(re.escape(ОТКРЫТ) + r"\{z-index:\d+\}", тексты[кто]).group(0)
            вышло.append((f"{кто}: {имя}", кто, было, стало))
        с_подписью = re.search(r"TEAM = AmbarTeamUI\.mount\(\{\n(?:.*\n){1,3}? +headers: \(\) => \(\{'Authorization'", тексты[кто]).group(0)
        вышло.append((f"{кто}: раздел без подписи", кто, с_подписью, с_подписью.replace("'Authorization'", "'X-Auth'")))
    return вышло + [
        ("STAR: в скрытом режиме раздел встаёт сам", "star", "  if(HIDE) return null;\n  if(TEAM ||", "  if(TEAM ||"),
        ("оператор: в скрытом режиме раздел встаёт сам", "оператор", "  if(PANIC) return null;\n  if(TEAM ||", "  if(TEAM ||"),
        ("водитель: в скрытом режиме раздел встаёт сам", "водитель", "  if(PANIC || GONE) return null;\n  if(TEAM ||", "  if(TEAM ||"),
        ("STAR: раздел поверх экрана вызова", "star", "#ambarTeam{z-index:200}", "#ambarTeam{z-index:401}"),
        ("STAR: раздел под панелью вкладок", "star", "#ambarTeam{z-index:200}", "#ambarTeam{z-index:40}"),
        ("STAR: кнопка бота открывает не чаты", "star", "if(!HIDE) callOpen({tab: 'chats'});", "if(!HIDE) callOpen();"),
        ("STAR: кнопка бота открывает чаты и под скрытым режимом", "star", "if(!HIDE) callOpen({tab: 'chats'});", "callOpen({tab: 'chats'});"),
        ("STAR: страница под разделом едет", "star", " || !!(TEAM && TEAM.isOpen()));", ");"),
        ("STAR: раздел закрыли — страница отпущена посреди разговора", "star", "  caLock(слой === 'page' || слой === 'call' || ", "  caLock("),
        ("оператор: раздел поверх скрытого режима", "оператор", "#ambarTeam{z-index:160}", "#ambarTeam{z-index:410}"),
        ("оператор: раздел под листами", "оператор", "#ambarTeam{z-index:160}", "#ambarTeam{z-index:130}"),
        ("оператор: открытый раздел панель окном не считает", "оператор", ",#ambarTeam[data-open=\"1\"]')) return true;", "')) return true;"),
        ("оператор: раздел не знает, кто выбран", "оператор", "'X-Team-As': encodeURIComponent(curOp || '')", "'X-Team-As': ''"),
        ("оператор: раздел не знает, что никто не выбран", "оператор", "  if(раздел) раздел.state({pick: !curOp});\n", ""),
        ("оператор: сменился человек, а чаты прежнего на экране", "оператор", " if(раздел) раздел.reset(); }", " }"),
        ("оператор: кнопка бота открывает чаты на каждой смене", "оператор", "  if(_teamWanted){ _teamWanted = false; callOpen", "  if(_teamWanted){ callOpen"),
        ("оператор: мигает о звонке, когда непрочитано сообщение", "оператор", "classList.toggle('has-missed', !!CALL_MISS);", "classList.toggle('has-missed', !!n);"),
        ("водитель: раздел поверх нового заказа", "водитель", "#ambarTeam{z-index:190}", "#ambarTeam{z-index:205}"),
        ("водитель: звонит и при закрытой смене", "водитель", "return !SH || !!(SH.opened && !SH.closed);", "return true;"),
        ("водитель: уехавшему — «Вы не на работе» вместо игры", "водитель", "{payload: (ошибка && ошибка.payload) || {error: код}}", "{payload: {error: код}}"),
        ("водитель: отвязан, а раздел просто закрыт", "водитель", "          if(isGone(e)) goneSet(); else if(isLockOut(e))", "          if(isLockOut(e))"),
        ("водитель: любой отказ — «закрыт вход»", "водитель", " else if(isLockOut(e)) lockOut(e); else return false;", " else lockOut(e);"),
        ("водитель: у отвязанного остаются избранные", "водитель", "    ['ambar_call_fav', 'ambar_call_quick', 'ambar_call_seen'].forEach", "    ['ambar_call_quick', 'ambar_call_seen'].forEach"),
        ("водитель: у отвязанного остаётся фон чатов", "водитель", "  try{ indexedDB.deleteDatabase('ambar-chat-backgrounds'); }catch(e){}", "  "),
        ("водитель: кнопка бота открывает чаты дважды", "водитель", "if(_teamWanted){ _teamWanted = false; callOpen({tab: 'chats'}); } }", "if(_teamWanted){ callOpen({tab: 'chats'}); } }"),
        ("водитель: страница под разделом едет", "водитель", "        cover:  caSync,\n        // Смена", "        // Смена"),
        # связь с сервером
        ("связь: каждый раз просит всё", "связка", "  for(const [id,c] of rooms)have[id]=c.v\n", ""),
        ("связь: страница портит свою же память", "связка", "messages:c.messages.slice(),pins:c.pins.slice()}", "messages:c.messages,pins:c.pins.slice()}"),
        ("связь: незнакомый чат остаётся пустым", "связка", "  if(a.rooms.some(r=>!r.messages&&!rooms.has(r.id)))a=await ask({have:{},open:true,pics:[...pics.keys()]})\n",
         "  a.rooms=a.rooms.filter(r=>r.messages||rooms.has(r.id))\n"),
        ("связь: ушедшие чаты копятся", "связка", "   for(const id of rooms.keys())if(!live.has(id))rooms.delete(id)\n", ""),
        ("связь: первый сбой — сразу картинка", "связка", "  for(const ms of last?[]:[1600,3200]){", "  for(const ms of []){"),
        ("связь: стучится и после отказа в доступе", "связка", "catch(e){if(dead||e.status&&e.status<500)throw e}", "catch(e){if(dead)throw e}"),
        ("связь: страница не знает, почему отказали", "связка", ",{status:res.status,code,payload:a})", ",{status:res.status,code})"),
        ("связь: код отказа теряется", "связка", "code=String(a?.code||'')||(/^[a-z_]+$/.test(word)?word:'')", "code=String(a?.code||'')"),
        ("связь: человеку показываем код вместо слов", "связка", "const say=/[а-яё]/i.test(word)?word:", "const say=word?word:"),
        ("связь: опоздавший ответ затирает новый", "связка", "  if(my===turn){\n", "  if(true){\n"),
        ("связь: закрытый раздел опрашивает сервер", "связка", "  if(last&&!awake())return null\n", ""),
        ("связь: закрытый раздел говорит «в сети»", "связка", "   if(body.op==='presence'&&!gone&&!awake())return Promise.resolve({})\n", ""),
        ("связь: «ушёл» теряется вместе со страницей", "связка", "{body,keepalive:gone}", "{body}"),
        ("связь: имя вложения уходит лишним", "связка", "  act({attachment,...body}){", "  act(body){"),
        ("связь: один файл едет дважды", "связка", "  if(old){files.delete(f.id);files.set(f.id,old);return old}\n", ""),
        ("связь: сбой файла запоминается навсегда", "связка", "  },()=>{if(files.get(f.id)===get)files.delete(f.id)})", "  },()=>{})"),
        ("связь: файлы забивают память", "связка", "    files.delete(id);filesSize-=p.size\n", ""),
        ("связь: имя файла — как есть", "связка", "{room,name:goodName(file.name),", "{room,name:String(file.name),"),
        ("связь: у длинного имени отрезан тип", "связка", "return s.slice(0,120-tail.length)+tail", "return s.slice(0,120)"),
        ("связь: убранный раздел дожидается ответов", "связка", "for(const c of flying)c.abort();", ""),
        ("связь: убранный раздел шлёт новое", "связка", "  if(dead)throw new DOMException('closed','AbortError')\n", ""),
        # связь с сервером: фото и кружок
        ("связь: серверу не говорим, какие фото уже есть", "связка", "  let a=await ask({have,open:true,pics:[...pics.keys()],...(!force&&tag?{tag}:{})})\n",
         "  let a=await ask({have,open:true,...(!force&&tag?{tag}:{})})\n"),
        ("связь: фото по метке из памяти не достаём", "связка", "   return pics.get(v.slice(1))||''\n", "   return ''\n"),
        ("связь: приехавшее фото не запоминаем", "связка", "  for(const [mark,data] of Object.entries(a.pictures||{}))pics.set(mark,data)\n", ""),
        ("связь: метка уходит на экран вместо фото", "связка", "   if(typeof v!=='string'||v[0]!=='#')return v||''\n", "   if(true)return v||''\n"),
        ("связь: снятые фото копятся в памяти", "связка", "   for(const mark of pics.keys())if(!used.has(mark))pics.delete(mark)\n", ""),
        ("связь: все фото разом уходят странице при каждом ответе", "связка", "  delete now.tag;delete now.pictures\n", "  delete now.tag\n"),
        ("связь: кружок уходит обычным видео", "связка", "...(round?{round:true}:{})", ""),
        ("связь: кружком уходит всё подряд", "связка", "...(round?{round:true}:{})", "round:true"),
        ("связь: большой файл обрывается через шестнадцать секунд", "связка", "{raw:file,wait:150000,", "{raw:file,wait:16000,"),
        # связка в работе: ссылки, копирование, проигрыватель, раздел
        ("связка: ссылка открывается с доступом к нашей странице", "связка", "window.open(url,'_blank','noopener')", "window.open(url,'_blank')"),
        ("связка: ссылку открывает страница, а не телеграм", "связка",
         " try{if(window.Telegram?.WebApp?.openLink){window.Telegram.WebApp.openLink(url);return}}catch{}\n",
         " try{if(false){window.Telegram.WebApp.openLink(url);return}}catch{}\n"),
        ("связка: ссылка открывается дважды", "связка", "{window.Telegram.WebApp.openLink(url);return}}catch{}\n", "{window.Telegram.WebApp.openLink(url)}}catch{}\n"),
        ("связка: буфер закрыт — копирование молча не выходит", "связка", "try{t.setSelectionRange(0,text.length);ok=document.execCommand('copy')}catch{}",
         "try{t.setSelectionRange(0,text.length);document.execCommand('copy')}catch{}"),
        ("связка: поле для копирования остаётся на странице", "связка", " t.remove()\n if(!ok)throw Error('Не удалось скопировать')",
         " if(!ok)throw Error('Не удалось скопировать')"),
        ("связка: скопировали, а следом — «не удалось»", "связка", " try{await navigator.clipboard.writeText(text);return}catch{}\n",
         " try{await navigator.clipboard.writeText(text)}catch{}\n"),
        ("связка: не скопировалось, а на экране галочка", "связка", " if(!ok)throw Error('Не удалось скопировать')\n", ""),
        ("связка: проигрыватель в нажатии не разбужен", "связка", " a.play().catch(()=>{})\n", ""),
        ("связка: будим проигрыватель без звука тишины", "связка", " a.src=HUSH\n", ""),
        ("связка: страница не знает, что раздел открыт", "связка", "   document.documentElement.classList.add('team-open')\n", ""),
        ("связка: раздел закрыт, а страница считает его открытым", "связка", "  document.documentElement.classList.remove('team-open')\n", ""),
        ("связка: закрытый раздел пишет и играет дальше", "связка", "  ui?.pause()\n", ""),
        ("связка: стрелка выхода пакета ничего не закрывает", "связка", "  leaveSection:()=>close(),\n", "  leaveSection:()=>{},\n"),
        ("связка: под экраном вызова раздел считается на виду", "связка", " const covered=()=>!shown||phone()?.mode?.()==='call'\n", " const covered=()=>!shown\n"),
        ("связка: закрытый раздел считается на виду", "связка", " const covered=()=>!shown||phone()?.mode?.()==='call'\n",
         " const covered=()=>phone()?.mode?.()==='call'\n"),
        ("связка: открыли снова — кружки стоят", "связка", "go();sync();ui.seen();ui.resume()}\n", "go();sync();ui.seen()}\n"),
        ("связка: открыли снова — не прочитано", "связка", "go();sync();ui.seen();ui.resume()}\n", "go();sync();ui.resume()}\n"),
        ("связка: разговор кончился — кружки стоят", "связка", "setTimeout(()=>{ui?.seen();ui?.resume();journal()},600)", "setTimeout(()=>{ui?.seen();journal()},600)"),
        ("связка: закрытый раздел берёт нажатия", "связка", "  shadow.activeElement?.blur()\n  hostEl.dataset.open='0';hostEl.inert=true\n",
         "  shadow.activeElement?.blur()\n  hostEl.dataset.open='0'\n"),
        ("связка: на экране загрузки стрелка выхода — не та, что рисует пакет", "связка", "ic glass exitTeam hubClose\" type=\"button\"", "ic glass hubClose\" type=\"button\""),
        # версия для браузера
        ("браузер: экран вызова под разделом", "браузер", "#ambarCalls[data-mode=call]{z-index:400}", "#ambarCalls[data-mode=call]{z-index:199}"),
        ("браузер: раздел поверх экрана вызова", "браузер", "#ambarTeam{z-index:200}", "#ambarTeam{z-index:401}"),
        ("браузер: при открытом разделе свёрнутый звонок — под ним", "браузер", ОТКРЫТ + "{z-index:201}", ОТКРЫТ + "{z-index:199}"),
        ("браузер: окошко свёрнутого звонка ложится на панель вкладок раздела", "браузер", ОКОШКО + "\n", ""),
        ("браузер: строка свёрнутого звонка — поверх кнопок шапки", "браузер", СТРОКА + "\n", ""),
        ("браузер: раздел стоит на странице раньше телефона", "браузер", "  mountCalls(); mountTeam();\n", "  mountTeam(); mountCalls();\n"),
        ("браузер: картинки сбоя на странице нет", "браузер", "<script src=\"/vendor/ambar-fail.js?v={{v}}\"></script>\n", ""),
        ("браузер: модуль подключён раньше телефона", "браузер",
         "<script src=\"/vendor/ambar-calls-ui.js?v={{v}}\"></script>\n<script src=\"/vendor/ambar-team.js?v={{v}}\"></script>\n",
         "<script src=\"/vendor/ambar-team.js?v={{v}}\"></script>\n<script src=\"/vendor/ambar-calls-ui.js?v={{v}}\"></script>\n"),
    ] + [(f"сборка без правки: {имя}", "модуль", строка, "/*-*/") for имя, строка in НУЖНО.items()] + [
        ("модуль ходит на чужой адрес", "модуль", "/api/team/search'", "/api/driver/search'"),
        ("модуль пишет в память телефона", "модуль", "\nconst icons=", "\nlocalStorage.x=1;\nconst icons="),
        ("эмодзи в интерфейсе", "модуль", "default:['Сияние',SKY.glow]", "default:['Сияние','✨']"),
        ("поясняющая строка пакета вернулась", "модуль", "\nconst icons=", "\nconst NOTE='Жалобу видят только модераторы.';\nconst icons="),
        ("значок темы «Любовь» не нарисован", "модуль", " heart:skyIcon(", " heart2:skyIcon("),
        ("обрезанное видео — «больше 20 МБ», как в пакете", "модуль", *без("record.size-export-say")),
    ] + [(имя, "код", было, стало) for имя, было, стало in (
        # ссылки
        ("ссылки: ссылкой становится середина слова", "   if(hit.index&&/[\\p{L}\\p{N}_]/u.test(text[hit.index-1]))continue\n", ""),
        ("ссылки: точка и запятая после адреса попадают в ссылку", "     else if(!/[.,!?:;…]/.test(c))break\n", "     else break\n"),
        ("ссылки: текст перед ссылкой — разметкой", "   html+=esc(text.slice(cursor,start))\n", "   html+=text.slice(cursor,start)\n"),
        ("ссылки: текст после ссылки — разметкой", " return html+esc(text.slice(cursor))\n", " return html+text.slice(cursor)\n"),
        ("ссылки: адрес в разметке — как пришёл", "'<a class=\"messageLink cursor-interaction\" href=\"'+esc(url.href)+'\"",
         "'<a class=\"messageLink cursor-interaction\" href=\"'+url.href+'\""),
        ("ссылки: открытая страница видит нашу", " rel=\"noopener noreferrer\" referrerpolicy=\"no-referrer\">'+esc(label)+'</a>'",
         " referrerpolicy=\"no-referrer\">'+esc(label)+'</a>'"),
        ("ссылки: где наружу нельзя, ссылка всё равно открывается", "   html+=allowExternal?\n", "   html+=true?\n"),
        ("ссылки: из подписей ссылки не берём", " for(const text of [m.text,m.caption,m.file?.caption]){\n", " for(const text of [m.text]){\n"),
        # копирование
        ("копирование: без нашей замены — буфера нет, и копировать «можно только в приложении»", *без("account.copy")),
        ("копирование: галочки нет", "   mark.classList.add('copied')\n", ""),
        ("копирование: галочка висит две минуты", "     if(visible)done?.()\n   },1200)", "     if(visible)done?.()\n   },120000)"),
        ("копирование: галочка остаётся навсегда", "     mark.classList.remove('copied')\n", ""),
        ("копирование: «Скопировано» не объявлено", "   status.textContent='Скопировано'\n", ""),
        ("копирование: о сбое молчим", "   if(error){reset();notify(error);return}\n", "   if(error){reset();return}\n"),
        # запись: одна кнопка
        ("запись: микрофон с самоусилением браузера, как в пакете", *без("record.mic")),
        ("запись: самоусиление микрофона включено", "autoGainControl:false", "autoGainControl:true"),
        ("запись: шумоподавление браузера включено", "noiseSuppression:false", "noiseSuppression:true"),
        ("запись: эхоподавление браузера включено", "echoCancellation:false", "echoCancellation:true"),
        ("запись: голос на 56 кбит/с, как в пакете", *без("record.rate")),
        ("запись: кружок на 1,2 Мбит/с — минута не проходит в десять мегабайт", *без("record.rate-video")),
        ("запись: «откройте по HTTPS» про микрофон", *без("record.none")),
        ("запись: «откройте по HTTPS» про камеру", *без("record.none-camera")),
        ("запись: выключенная кнопка держит палец", *без("record.disabled")),
        ("запись: кружок до двадцати мегабайт, как в пакете", *без("record.size-take")),
        ("запись: столбики уровня прежним замером — тихая речь на нуле", *без("record.meter", "record.meter-hold")),
        ("запись: уровень меряется не от самого громкого за запись", "      t.top=Math.max(rms,(t.top||0)*.995,.01)\n", "      t.top=Math.max(rms,.01)\n"),
        ("запись: касание режим не меняет", "    clearPointer()\n    if(!t){toggleMode();return}\n", "    clearPointer()\n    if(!t)return\n"),
        ("запись: касание меняет режим дважды", "    if(e.detail&&ignoreClick){ignoreClick=false;return}\n", ""),
        ("запись: кружок пишется голосовым", "      begin(round)\n", "      begin(false)\n"),
        ("запись: кружок уходит голосовым", "    if(t.video)onReady(file,duration,true)\n", "    if(false)onReady(file,duration,true)\n"),
        ("запись: предел вдесятеро больше", "max:(video?60:120)-prefix}", "max:(video?600:1200)-prefix}"),
        ("запись: обрывок короче трети секунды — ошибкой на экран", "      if(performance.now()-t.start<minClip){reset();return}\n", ""),
        ("запись: влево не отменяет", "    if(dx>=78&&dx>=dy){\n", "    if(false){\n"),
        ("запись: вверх не запирает", "    if(dy>=56&&dy>dx){\n", "    if(false){\n"),
        ("запись: палец убрали до разрешения — запись начинается сама", "    // A release during permission capture must never leave the microphone on.\n"
         "    if(t.mode==='requesting'){reset();return}\n", "    // A release during permission capture must never leave the microphone on.\n"),
        ("запись: разрешение пришло после отмены — микрофон остался включён", "      if(current!==t){stream.getTracks().forEach(track=>track.stop());return}\n",
         "      if(current!==t)return\n"),
        ("запись: после записи микрофон остаётся включён", "    t.stream?.getTracks().forEach(track=>{track.onended=null;track.stop()})\n", ""),
        # запись после обрезки
        ("обрезка: WAV на 24 кГц, как в пакете", *без("record.wav-rate")),
        ("обрезка: куски встык, со щелчком", *без("record.wav-edges")),
        ("обрезка: тихая запись уходит в 16 бит как есть", *без("record.wav-level")),
        ("обрезка: в обработку идёт и двадцать мегабайт", *без("record.size-export")),
        # верхний плеер
        ("плеер: проигрыватель заводим, когда запись уже приехала, — телефон молчит", *без("play.wake", "play.wake-use", "play.wake-drop")),
        ("плеер: запись не доехала, а разбуженный проигрыватель играет", "   try{data=await service.blob(m.file)}catch{\n     woken.pause()\n",
         "   try{data=await service.blob(m.file)}catch{\n"),
        ("плеер: запись уже не нужна, а разбуженный проигрыватель играет тишину дальше", *без("play.wake-drop")),
        ("плеер: о недоехавшей записи молчим", "     if(key===generation)announce('Не удалось загрузить аудио')\n", ""),
        ("плеер: выбранная скорость слетает с началом записи", "   media.defaultPlaybackRate=media.playbackRate\n", ""),
        ("плеер: у кружка линия перемотки", "   seek.hidden=$('.pbTrack').hidden=!!file.round\n", "   seek.hidden=$('.pbTrack').hidden=false\n"),
        ("плеер: в группе нет её названия", "   const secondary=music?author:((file.voice||file.round)&&groupName(room))||kind\n", "   const secondary=music?author:kind\n"),
        ("плеер: музыка — с расширением файла", "   const name=music?file.name.replace(/\\.[^.]+$/,''):author\n", "   const name=music?file.name:author\n"),
        ("плеер: скорость касанием — только 1× и 2×", "   setSpeed(n<1?1:n<1.5?1.5:n<2?2:1)\n", "   setSpeed(n<2?2:1)\n"),
        ("плеер: скорость следующему голосовому не достаётся", "   if(!item.music)speed=n\n", ""),
        ("плеер: музыка играет со скоростью голосовых", "   media.playbackRate=music?1:speed\n", "   media.playbackRate=speed\n"),
        ("плеер: удержание скорости меню не открывает", "   hold=setTimeout(()=>{held=true;haptic();options(true)},420)\n",
         "   hold=setTimeout(()=>{held=true;haptic();options(true)},42000)\n"),
        ("плеер: меню скорости закрывается, едва убран палец", "   if(held&&e.detail){held=false;return}\n", ""),
        ("плеер: в списке скоростей нет 0.5×", " const presets=[.5,1,1.5,2]\n", " const presets=[1,1.5,2]\n"),
        ("плеер: ползунок скорости — до 2×", "<input type=\"range\" min=\"2\" max=\"25\" value=\"10\"", "<input type=\"range\" min=\"2\" max=\"20\" value=\"10\""),
        ("плеер: ползунок ставит скорость вдесятеро больше", " slider.oninput=()=>setSpeed(+slider.value/10)\n", " slider.oninput=()=>setSpeed(+slider.value)\n"),
        ("плеер: выбрали скорость, а меню висит", " menu.onclick=e=>{if(e.target.matches('button')){setSpeed(+e.target.value);options(false)}}\n",
         " menu.onclick=e=>{if(e.target.matches('button')){setSpeed(+e.target.value)}}\n"),
        ("плеер: закрыли, а чат не знает", "   finished(prev)\n", ""),
        ("плеер: закрыли, а звук идёт", "   media.pause()\n   if(media.readyState)media.currentTime=0\n", "   if(media.readyState)media.currentTime=0\n"),
        ("плеер: закрыли, а капсула осталась", "   options(false)\n   bar.hidden=true\n", "   options(false)\n"),
        ("плеер: кружок, вставший в конце, плеер не закрывает", "     on('pause',atEnd)\n", ""),
        ("плеер: доигравшее голосовое плеер не закрывает", "   on('ended',complete)\n", ""),
    )]


def прогон(тексты, порчен=""):
    """порчен — какой из текстов испорчен: проверяем то, что от него зависит, остальное уже сошлось."""
    провалы, eq = сверка(bool(порчен))
    if not порчен:
        сборка(eq, тексты["модуль"])
    if порчен in ("", "модуль"):
        правила(eq, тексты["модуль"])
    if порчен not in ("связка", "код"):
        страницы(eq, тексты)
    целая = True
    for кто in СТРАНИЦЫ:
        if порчен not in ("", кто):
            continue
        o, ошибка = исполнить(кто, тексты[кто])
        if ошибка:
            eq(f"В0 связка страницы «{кто}» исполнилась", ошибка, "")
            целая = False
        else:
            связка(eq, кто, o)
    if порчен in ("", "связка"):
        целая = сеть(eq, тексты["связка"]) and целая
    if порчен in ("", "связка", "код"):
        целая = работа(eq, тексты) and целая
    return провалы, целая


def ряд(x):
    return list(x) if isinstance(x, (list, tuple)) else [x]


def main():
    тексты = {имя: читать(путь) for имя, путь in ФАЙЛЫ.items()}
    тексты["код"] = тексты["модуль"]              # тот же модуль, когда его не читают, а исполняют (часть Д)
    print("── А–Д. сборка, страницы, связь с сервером, модуль в работе ──────")
    провалы, _ = прогон(тексты)
    if провалы:
        print(f"\nПРОВАЛЫ ({len(провалы)}): {провалы}")
        return 1
    if "--без-порч" in sys.argv:
        print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов (порчи не прогонялись)")
        return 0
    print("── Е. порчи ──────────────────────────────────────────────────────")
    слово = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--порча=")), "")
    ПОРЧИ = [п for п in порчи(тексты) if слово in п[0]]
    assert len({п[0] for п in ПОРЧИ}) == len(ПОРЧИ), "имена порч повторяются"
    for имя, где, было, стало in ПОРЧИ:
        assert len(ряд(было)) == len(ряд(стало)), имя
        for б in ряд(было):
            assert тексты[где].count(б) == 1, (имя, тексты[где].count(б), б[:60])

    def порча(п):
        имя, где, было, стало = п
        текст = тексты[где]
        for б, с in zip(ряд(было), ряд(стало)):
            текст = текст.replace(б, с)
        return прогон({**тексты, где: текст}, где)

    with ThreadPoolExecutor(6) as ex:
        вышло = list(ex.map(порча, ПОРЧИ))
    мимо = []
    for (имя, *_), (пр, целая) in zip(ПОРЧИ, вышло):
        поймана = bool(пр) and целая
        print(("  ok  " if поймана else "  FAIL") + f" {имя}: " + ((f"«{пр[0]}»" + (f" и ещё {len(пр) - 1}" if len(пр) > 1 else "") if пр else "не поймана")
                                                                        if целая else "прогон упал: " + str(пр)))
        if not поймана:
            мимо.append(имя)
    print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов, порч {len(ПОРЧИ)}, все пойманы" if not мимо else f"\nНЕ ПОЙМАНЫ ({len(мимо)} из {len(ПОРЧИ)}): {мимо}")
    return 1 if мимо else 0


if __name__ == "__main__":
    sys.exit(main())
