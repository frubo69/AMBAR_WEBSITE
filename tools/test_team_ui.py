# -*- coding: utf-8 -*-
"""Раздел «Контакты · Звонки · Чаты»: сборка, три страницы и связь с сервером (пакет ChatGPT
«AMBAR Team Messenger», 30 дек 2026).

Экраны рисует общий модуль vendor/ambar-team.js; страницы STAR, оператора и водителя дают ему
подпись, прежний телефон и его движок. Сервер проверяет tools/test_team_api.py. Здесь держится:

  А. Сборка. Файлы пакета — те самые (контрольные суммы); модуль совпадает со сборкой и разбирается;
     ходит только на свои ручки, в память телефона не пишет; эмодзи — только реакции и значок в
     имени папки; правки, без которых раздел врёт или слушает лишнее, на месте.
  Б. Страницы по тексту. Одна версия модуля после телефона; слой — над листами и под вызовом; скрытый
     режим убирает раздел раньше игры; у отвязанного водителя стирается всё, что модуль и телефон
     кладут в память; приложение клиента раздела не знает.
  В. Страницы в работе — их настоящие функции в node, раздел, телефон и движок подставные: «Связь»
     открывает раздел, а без него — прежний телефон; события уходят обоим; цифра на кнопке —
     пропущенные плюс непрочитанное, и скрытый режим её не теряет; вход по кнопке бота — сразу в чаты
     и один раз; смена оператора; водитель: смена закрыта — не звонит, больше не работает — игра,
     ещё не вышел — закрытый вход; страница под разделом стоит.
  Г. Связь с сервером — настоящая makeWire в node, сеть подставная: что просит, что помнит, когда
     повторяет сама, какими словами отказывает, что делает закрытый раздел.
  Д. Порчи. Поймана — только провалом пункта, а не тем, что прогон упал.

Вид, движение, размеры и клавиатуру смотрели настоящими страницами на стенде.

    python3 tools/test_team_ui.py [--без-порч]
"""
import json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(КОРЕНЬ, "tools"))
import build_team_ui as B                                            # noqa: E402
import test_calls_ui as Т                                            # noqa: E402

ФАЙЛЫ = {"star": os.path.join("owner", "index.html"), "оператор": os.path.join("operator", "index.html"),
         "водитель": os.path.join("driver", "index.html"), "связка": os.path.join("team_ui", "adapter.js"),
         "модуль": os.path.join("vendor", "ambar-team.js"), "клиент": "index-6.html"}
СТРАНИЦЫ = ("star", "оператор", "водитель")
РУЧКИ = ["/api/team/action", "/api/team/file/", "/api/team/history", "/api/team/search", "/api/team/state", "/api/team/upload"]
НЕЛЬЗЯ = ("XMLHttpRequest", "WebSocket", "sendBeacon", "EventSource", "importScripts", "eval(", "new Function", "document.write",
          "document.cookie", "console.log", "localStorage", "sessionStorage", "tel:", "tg://")
ЭМОДЗИ = re.compile("[\U0001f000-\U0001faff\u2600-\u27bf\u2b50]")
# Правка пакета, которой нет, — и вот что тогда выходит.
НУЖНО = {
    "запись не начать кнопкой, выключенной на время разговора": "||pointer||button.disabled)return\n    if(current)",
    "цифра на «Чатах» — та же, что на кнопке: с приглашениями": "hub.update(unread+db.invites.length)",
    "файл — до десяти мегабайт, как пропускает сервер": "f.size>10*1024*1024){announce('Выберите непустой файл до 10 МБ')",
    "избранные и быстрый набор — только STAR": "favorite.hidden=!(isBoss(self.role)&&!user.aside&&",
    "планшету операторов не пишут": "const defs=u.device?[]:[['dm:'+u.id,",
    "знакомый только по журналу в контактах не стоит": "users.filter(u=>!u.aside&&byName(u))",
    "под экраном вызова и в закрытом разделе — не прочитано": "document.hidden||host.isCovered?.()||leaving",
    "закрыли раздел — запись и звук выключены": "pause(){if(destroyed)return;if(rec?.active())rec.cancel();presence.idle();profile.pause();stopTrack()}",
    "отказ в доступе решает страница": "host.onDenied?.(error)",
}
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
        r = subprocess.run(["node", f], input=json.dumps(вход), capture_output=True, text=True, timeout=60)
    if r.returncode or not r.stdout.strip():
        return None, r.stderr[-700:] or "кончился молча"
    return Пусто(json.loads(r.stdout)), ""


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
  const LOG = [], ПАУЗЫ = [];
  const ctx = {AbortController, DOMException, console,
    setTimeout: (f, ms) => { if(ms >= 16000) return 0; ПАУЗЫ.push(ms); setImmediate(f); return 1; }, clearTimeout(){},
    fetch: async (url, o) => { LOG.push({url, ...o, body: typeof o.body === 'string' ? JSON.parse(o.body) : o.body});
      let r = очередь.length ? очередь.shift() : ответ({error: 'лишний запрос'}, 500); if(typeof r === 'function') r = await r(o); if(r instanceof Error) throw r; return r; }};
  vm.createContext(ctx); vm.runInContext(D.провод + '\n;globalThis.__m = makeWire;', ctx);
  const w = ctx.__m({api: () => 'https://сервер', headers: () => ({Authorization: 'tma ПОДПИСЬ'}), awake: нач.awake || (() => true), dress: u => u});
  return {w, s: w.service, LOG, ПАУЗЫ};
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

  часть(async () => { const {s, LOG} = провод([ответ({id: 'f'}), ответ({id: 'f'})]), файл = {name: 'сх/ема\u202e.png', type: 'image/png'};
    await s.upload('a', файл, false); await s.upload('a', {name: 'я'.repeat(300) + '.webm', type: ''}, true, 3.5);
    const h = i => JSON.parse(decodeURIComponent(LOG[i].headers['X-Team-File']));
    out['загрузка'] = [LOG[0].url, LOG[0].method, LOG[0].body === файл, LOG[0].headers['Content-Type'], LOG[0].headers.Authorization, h(0), h(1).name.length, h(1).name.slice(-5), h(1).voice, h(1).duration]; });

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
       ["https://сервер/api/team/state", "POST", "tma ПОДПИСЬ", "application/json", "no-store", {"have": {}, "open": True}, False])
    eq("Г2 дальше говорит, что у неё уже есть, и получает только изменившееся", o["дальше — только изменившееся"],
       [{"have": {"a": "1"}, "open": True, "tag": "т1"}, None, [["a", [7]], ["b", [8]]], "т1"])
    eq("Г3 своя копия сообщений от правок на экране не портится", o["память не портится"], [["a", [7]], ["b", [8]]])
    eq("Г4 чат, которого больше нет, забыт", o["ушедший чат забыт"], {"b": "4"})
    eq("Г5 незнакомый чат без сообщений — просит всё заново", o["незнакомый чат без сообщений — просим всё"],
       [{"have": {}, "open": True}, [["b", [8]], ["c", [9]]], {"b": "4", "c": "1"}])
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
    return True


# ── Д. порчи ───────────────────────────────────────────────────────────
def порчи(тексты):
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
    )
    вышло = []
    for кто in СТРАНИЦЫ:
        for имя, было, стало in НА_ТРЁХ:
            if кто == "star" and было.startswith("    try{ if(TEAM)"):
                было = было[2:]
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
        ("связь: незнакомый чат остаётся пустым", "связка", "  if(a.rooms.some(r=>!r.messages&&!rooms.has(r.id)))a=await ask({have:{},open:true})\n",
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
    ] + [(f"сборка без правки: {имя}", "модуль", строка, "/*-*/") for имя, строка in НУЖНО.items()] + [
        ("модуль ходит на чужой адрес", "модуль", "/api/team/search'", "/api/driver/search'"),
        ("модуль пишет в память телефона", "модуль", "\nconst icons=", "\nlocalStorage.x=1;\nconst icons="),
        ("эмодзи в интерфейсе", "модуль", "default:['Сияние',SKY.glow]", "default:['Сияние','✨']"),
    ]


def прогон(тексты, порчен=""):
    """порчен — какой из текстов испорчен: проверяем то, что от него зависит, остальное уже сошлось."""
    провалы, eq = сверка(bool(порчен))
    if not порчен:
        сборка(eq, тексты["модуль"])
    if порчен in ("", "модуль"):
        правила(eq, тексты["модуль"])
    if порчен != "связка":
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
    return провалы, целая


def main():
    тексты = {имя: читать(путь) for имя, путь in ФАЙЛЫ.items()}
    print("── А–Г. сборка, страницы, связь с сервером ───────────────────────")
    провалы, _ = прогон(тексты)
    if провалы:
        print(f"\nПРОВАЛЫ ({len(провалы)}): {провалы}")
        return 1
    if "--без-порч" in sys.argv:
        print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов (порчи не прогонялись)")
        return 0
    print("── Д. порчи ──────────────────────────────────────────────────────")
    ПОРЧИ = порчи(тексты)
    for имя, где, было, _ in ПОРЧИ:
        assert тексты[где].count(было) == 1, (имя, тексты[где].count(было))

    def порча(п):
        имя, где, было, стало = п
        return прогон({**тексты, где: тексты[где].replace(было, стало)}, где)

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
