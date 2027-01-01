# -*- coding: utf-8 -*-
"""Скрытый режим: пока на экране игра, звонков нет ни слышно, ни видно, а выйти из него можно только своей дорогой
(31 дек 2026).

Что было. STAR в телеграме под шторой поднимал связь: входящий звенел, и экран звонка с именем вставал поверх игры. У
водителя — тоже, и телефон ещё дрожал. У оператора игра с 31 августа падала на первой же строке счёта (_setText в
странице не было): поле стояло, а до закрытия окон, звонков и сигнала нового заказа дело не доходило.

Движок и код страниц здесь настоящие, целыми кусками; подставные — телеграм, сокет, звук, микрофон, часы, вид звонков и
сама игра: от неё страница ждёт трёх слов — открыть экран входа, сдвинули, подержали — и говорит ей, что сейчас.

  А. Движок. quit() — уйти насовсем и молча: собеседнику трубку кладём, а у себя ни тона, ни второй ноты трели, ни
     события странице, ни нового соединения после паузы, ни микрофона и камеры, которые система отдала позже. Обычное
     close() — как было: на нём смена оператора за планшетом.
  Б. STAR, оператор и водитель. Открыли под шторой; опустили на ходу, сразу после входа, во время входящего, посреди
     разговора с камерой, пока звоним сами, пока связь переподключается: нет ни соединения, ни звука, ни отдачи, ни слоя
     звонка, ни раздела «Связь», и что бы ни пришло потом, ничего не возвращается. Вышли — страница открывается заново.
     Водителю штору опускают и снаружи: сервер, старший с планшета, отвязка телефона.
     О шторе знает сервер. Не дошло до него «спрятался» или «вышел» — говорим каждые десять секунд и при новом открытии,
     под одним номером, пока не ответит; до тех пор игра на экране, что бы он о шторе ни думал. Знает — и снял старший:
     приложение у водителя возвращается само, даже если его открыли уже под шторой.
     Сам водитель из режима не выходит: подержал название — ушла просьба, а игра стоит. Дошла — в названии горит клетка,
     пока ждёт ответа; сняли — приложение, оставили — клетка гаснет, и просить можно снова. Просит он о том включении, в
     котором сидит: режим сняли и включили заново — прежняя просьба кончилась вместе с ним.
  В. Приложение STAR на айфоне: ему уходит то же, что и раньше, — одно «закрыть связь».
  Г. Вход на трёх страницах — тремя быстрыми касаниями. Под шторой у оператора молчит сигнал заказа, закрыты окна,
     локатор и просьбы водителей, а ответ сервера, пришедший под ней, ничего не будит; в STAR закрыты локатор и просьбы.
  Д. Чуткость: порчи всего перечисленного. Поймана — только провалом пункта, а не тем, что прогон упал.

Чего здесь нет: настоящий браузер и телеграм (стенд); сама игра, ползунок и удержание названия — tools/test_tetris_ui.py;
что бот пишет спрятанному о звонке — tools/test_hidden_ring.py.

    python3 tools/test_hidden_mode.py [--без-порч]
"""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ФАЙЛЫ = {"движок": "vendor/ambar-call.js", "star": "owner/index.html", "оператор": "operator/index.html", "водитель": "driver/index.html"}
ВСЕГО = [0]


def читать(путь):
    with open(os.path.join(КОРЕНЬ, путь), encoding="utf-8") as f:
        return f.read()


def сверка(тихо=False):
    провалы = []

    def eq(имя, дали, ждём):
        ок = дали == ждём
        ВСЕГО[0] += not тихо
        if not тихо:
            print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}"[:420] + ("" if ок else f" ≠ {ждём!r}"))
        if not ок:
            провалы.append(имя)
    return провалы, eq


def _отрезок(src, начало, конец):
    i = src.index(начало)
    return src[i:src.index(конец, i)]


def _функция(src, имя):
    m = re.search(r"^(?:async )?function " + re.escape(имя) + r"\(", src, re.M)
    s = src[m.start():]
    первая = s.split("\n", 1)[0]
    return (первая if первая.rstrip().endswith("}") else s[:s.index("\n}\n") + 2]) + "\n"


def _строка(src, образец):
    """Строка страницы, если она там есть: пропажу должна заметить сама страница, а не этот тест."""
    m = re.search(образец, src, re.M)
    return (m.group(0) if m else "") + "\n"


def куски(т):
    """Код страниц в том порядке, в каком он в них стоит."""
    s, о, в = т["star"], т["оператор"], т["водитель"]
    игра = lambda x: _строка(x, r"(?<=^<script>)try\{ AmbarPlay\.mount\(.*(?=</script>$)")        # noqa: E731 — первой строкой тела страницы
    return {"движок": т["движок"],
            "star": [игра(s), _отрезок(s, "var HIDE = ", "// Size brand logo"), _отрезок(s, "let _hidTaps = [];", "// Число в счётчике сканера"), _отрезок(s, "const CKL_TTR = ", "// Просьбы в счёте чек-листа"),
                     _отрезок(s, "let CALL = null;", "// ── Геопозиция старшего из панели")],
            "оператор": [игра(о), _отрезок(о, "// Штора переживает перезапуск приложения", "try{\n  tg.ready();")
                         + "".join(_функция(о, n) for n in ("loadQueue", "supClose", "haptic"))
                         + _отрезок(о, "let _ac=null, _alarmT=null", "// ── заполнение смены задним числом")
                         + _отрезок(о, "const FD_TTR=", "// Вернуть отпущенного в смену"),
                         _отрезок(о, "let CALL = null;", "</script>"),
                         _отрезок(о, "let PANIC = ", "</script>")],
            # как в странице: boot() идёт раньше, чем объявлены звонки
            "водитель": [игра(в), "".join(_строка(в, "^" + re.escape(x) + ".*$") for x in (
                             "let LOCKED = ", "let GONE = ", "try{ GONE = ", "const errCode", "const isEarly", "const isLockOut", "const isGone",
                             "let _goneAsk", "let INC = ")) + _строка(в, r"^(?:const|function) _setText\b.*$")
                         + "".join(_функция(в, n) for n in ("boot", "lockOut", "goneSet", "goneBack", "goneAgain", "incHide"))
                         + _отрезок(в, "let PANIC = false, _pncTaps", "// ═════"),
                         _функция(в, "load").replace("function load(", "function опрос(", 1),                     # целиком, но под своим именем: остальной страницы здесь нет
                         "boot();", _отрезок(в, "const cel = id =>", "</script>")]}


СЦЕНЫ_JS = r"""
const vm = require('vm');
const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const out = {}, СБОИ = [];
process.on('unhandledRejection', e => СБОИ.push(String(e && e.message || e)));
const тихо = () => new Promise(р => setImmediate(р));                       // все промисы доехали
const сцена = async (имя, дело) => { try{ out[имя] = await дело(); }catch(e){ out[имя] = 'упало: ' + (e && e.message || e); } };
for(const код of [D.движок, ...D.star, ...D.оператор, ...D.водитель]) new vm.Script(код);      // не разбирается — это не поимка

function мир(о){
  const LOG = [], лог = (...x) => { LOG.push(x); };
  // как в браузере: упал один обработчик или скрипт — остальные работают
  const ошибки = [], зов = (f, ...а) => { try{ return f(...а); }catch(e){ ошибки.push(String(e && e.message || e)); } };
  // часы — свои: полминуты проходят сразу
  let t = 1.8e12, счёт = 0; const дела = new Map();
  const завести = (f, ms, круг) => { дела.set(++счёт, {at: t + Math.max(0, +ms || 0), f, круг}); return счёт; };
  const идут = async ms => {
    const конец = t + ms; await тихо();
    for(;;){
      const б = [...дела].filter(x => x[1].at <= конец).sort((a, b) => a[1].at - b[1].at || a[0] - b[0])[0];
      if(!б) break;
      const д = б[1]; t = Math.max(t, д.at); if(д.круг) д.at += д.круг; else дела.delete(б[0]);
      зов(д.f); await тихо();
    }
    t = конец; await тихо();
  };
  class Дата extends Date{ constructor(...a){ if(a.length) super(...a); else super(t); } static now(){ return t; } }

  // страница
  const элы = {}, окна = [], ушиДок = {}, ушиОкна = {};
  const новый = (id, ...классы) => { const к = new Set(классы), уши = {}; return {
    id, уши, dataset: {}, style: {setProperty(){}}, textContent: '', innerHTML: '', offsetWidth: 100, к,
    classList: {add: x => { к.add(x); }, remove: x => { к.delete(x); }, contains: x => к.has(x), toggle(x, да){ да = да === undefined ? !к.has(x) : !!да; да ? к.add(x) : к.delete(x); return да; }},
    addEventListener(в, f){ (уши[в] = уши[в] || []).push(f); }, removeEventListener(){}, setAttribute(){}, appendChild(){}, querySelector: () => null, querySelectorAll: () => [],
    getBoundingClientRect: () => ({left: 0, top: 0, width: 300, height: 600}), get parentElement(){ return эл('коробка'); },
    play(){ лог('играет'); return Promise.resolve(); }, pause(){}, remove(){ лог('убран', id); }}; };
  const эл = id => элы[id] || (элы[id] = новый(id));
  // игра: что страница ей сказала и что та скажет странице — ползунок сдвинут до конца, название додержали
  const ИГРА = {роль: '', стоит: false, входит: false, держит: false, просит: false, сдвинули(){}, держали(){}};
  const AmbarPlay = {mount(роль, стоит){ ИГРА.роль = роль; ИГРА.стоит = ИГРА.сразу = стоит; }, on(у){ ИГРА.сдвинули = у.enter; ИГРА.держали = у.hold; }, open(){ лог('экран входа'); },
    sync(с){ Object.assign(ИГРА, {стоит: !!с.active, входит: !!с.canEnter, держит: !!с.canHold, просит: !!с.requested}); }};
  const все = sel => sel.split(',').flatMap(x => /^(\.[\w-]+)+$/.test(x.trim()) ? окна.filter(e => x.trim().slice(1).split('.').every(к => e.к.has(к))) : []);

  // микрофон и камера
  const ДОРОЖКИ = [], ждут = [];
  const дорожка = kind => { const д = {kind, readyState: 'live', enabled: true, muted: false, stop(){ this.readyState = 'ended'; }, getSettings: () => ({}), getCapabilities: () => ({}), applyConstraints: async () => {}}; ДОРОЖКИ.push(д); return д; };
  class MediaStream{ constructor(д){ this.д = [...(д || [])]; } getTracks(){ return [...this.д]; } getAudioTracks(){ return this.д.filter(x => x.kind === 'audio'); } getVideoTracks(){ return this.д.filter(x => x.kind === 'video'); } }
  const дать = что => () => new MediaStream(['audio', 'video'].filter(к => что[к]).map(дорожка));
  // связь и звук
  const СОКЕТЫ = [], ПИРЫ = [], ЗВУКИ = [];
  class WebSocket{ constructor(){ this.readyState = 0; this.ушло = []; СОКЕТЫ.push(this); лог('сокет'); } send(m){ this.ушло.push(JSON.parse(m)); }
    close(){ if(this.readyState > 1) return; this.readyState = 2; завести(() => { this.readyState = 3; this.onclose(); }, 5); } }
  const число = () => ({value: 0, setValueAtTime(){}, linearRampToValueAtTime(){}, exponentialRampToValueAtTime(){}});
  class AudioContext{ constructor(){ ЗВУКИ.push(this); this.state = 'running'; this.currentTime = 0; this.destination = {}; } async resume(){} async close(){ this.state = 'closed'; }
    createOscillator(){ return {frequency: число(), connect: x => x, stop(){}, start: () => { if(this.state !== 'closed') лог('звук'); }}; }
    createGain(){ return {gain: число(), connect: x => x}; } createBiquadFilter(){ return {frequency: число(), connect: x => x}; } }
  class RTCPeerConnection{ constructor(){ this.кто = []; this.signalingState = 'stable'; ПИРЫ.push(this); } close(){ this.закрыт = true; }
    addTrack(track){ const s = {track, async replaceTrack(x){ this.track = x; }, getParameters: () => ({}), async setParameters(){}}; this.кто.push(s); return s; } addTransceiver(){}
    getSenders(){ return this.кто; } getTransceivers(){ return []; } async getStats(){ return new Map(); } async createOffer(){ return {type: 'offer', sdp: ''}; } async createAnswer(){ return {type: 'answer', sdp: ''}; }
    async setLocalDescription(d){ this.localDescription = d; } async setRemoteDescription(){} setConfiguration(){} restartIce(){} }

  // сервер: что сказали о шторе и под каким номером. нет — слова о шторе теряются ('всё' — сети нет вовсе), глух — сделал, а
  // ответ потерялся, отказ — не пустил, ждать — отвечает, когда отпустят, тянет — так же, но на вопрос водителя «спрятан ли я»
  const память = Object.assign({}, о.память), УШЛО = [], ушиМоста = [], СКАЗАЛИ = [], НОМЕРА = [], держит = [], сервер = Object.assign({новых: 0}, о.сервер);
  const бывший = () => { if(сервер.отвязан) throw Object.assign(Error('нет'), {status: 403, payload: {error: 'gone'}}); };
  const ответили = async ({on, press}) => {
    СКАЗАЛИ.push(on); НОМЕРА.push(press); бывший(); if(сервер.ждать) await new Promise(р => держит.push(р));
    if(сервер.нет) throw Error('сети нет'); if(сервер.отказ) throw Object.assign(Error('нет'), {status: сервер.отказ});
    if(!on || !press || press !== сервер.номер){ сервер.спрятан = on; сервер.новых++; if(press) сервер.номер = press; }      // тот же номер — не новость: db.panic_set
    if(сервер.глух) throw Error('ответ потерялся'); };
  // просьба водителя снять режим: одна на нажатие, одна, пока ждёт решения, и только о нынешнем включении, — tetris_req.ask
  const ПРОСИТ = [], КЛЮЧИ = [], ВОПРОСЫ = [], ключ = () => сервер.спрятан ? 'включение ' + сервер.новых : '', просит = async ({press, period}) => {
    ПРОСИТ.push(press); КЛЮЧИ.push(period); бывший(); if(сервер.ждать) await new Promise(р => держит.push(р)); if(сервер.нет) throw Error('сети нет');
    if(сервер.спрятан && !сервер.просит && press !== сервер.просьба && (!period || period === ключ())){ сервер.просит = true; сервер.просьба = press; сервер.просьб = (сервер.просьб || 0) + 1; }
    if(сервер.глух) throw Error('ответ потерялся'); return {ok: true, ask: !!(сервер.спрятан && сервер.просит)}; };
  const водитель = async (u, оп) => {
    if(u === '/api/driver/panic') return оп.body.on ? ответили(оп.body) : просит(оп.body);
    if(u === '/api/driver/ping') ВОПРОСЫ.push(t);
    бывший(); if(сервер.нет === 'всё') throw Error('сети нет'); const ответ = {driver: {name: 'Артём'}, panic: !!сервер.спрятан, period: ключ(), ask: !!(сервер.спрятан && сервер.просит)}; if(сервер.тянет) await new Promise(р => держит.push(р)); return ответ; };
  const отдача = {impactOccurred: () => лог('отдача'), notificationOccurred: () => лог('отдача'), selectionChanged: () => лог('отдача')};
  const ctx = {console, JSON, Math, Promise, Object, Array, String, Number, Error, Map, Set, URLSearchParams, Date: Дата, parseInt, parseFloat, performance: {now: () => t},
    setTimeout: (f, ms) => завести(f, ms), setInterval: (f, ms) => завести(f, ms, Math.max(1, ms)), clearTimeout: x => { дела.delete(x); }, clearInterval: x => { дела.delete(x); },
    ИГРА, AmbarPlay, AmbarDesk: {board: () => ({next: () => 0, show(){}, put(){}, drop(){}, theme(){}, focus(){}, rows: () => [], close(){ лог('просьбы закрыты'); }})},
    requestAnimationFrame: () => 0, cancelAnimationFrame(){}, innerWidth: 400, innerHeight: 800, devicePixelRatio: 1, crypto: {}, screen: {width: 400, height: 800},
    addEventListener(в, f){ (ушиОкна[в] = ушиОкна[в] || []).push(f); }, removeEventListener(){},
    localStorage: {getItem: к => к in память ? память[к] : null, setItem(к, v){ память[к] = String(v); }, removeItem(к){ delete память[к]; }},
    location: {origin: 'https://стенд', protocol: 'https:', host: 'стенд', search: '', reload(){ лог('страница заново'); }},
    indexedDB: {deleteDatabase(){}}, drvApi: {AMBAR_API: 'https://сервер', drvFetch: водитель}, geoReady: async () => false, shLoad: async () => {}, load: async () => {}, geoPush(){}, GEO_EVERY_MS: 60000, CAR_SHOT_KEY: 'снимок', XP_DRAFT_KEY: 'черновик', TAB: 'orders', SH: null, ME: null, _supAt: 0,
    document: {title: 'Приложение', documentElement: новый('html', ...(о.шторка ? ['hid-boot'] : [])), body: новый('body'), hidden: false, activeElement: null, scrollingElement: {scrollTop: 0}, getElementById: эл, querySelectorAll: все, querySelector: s => все(s)[0] || null,
      createElement: () => новый('новый'), addEventListener(в, f){ (ушиДок[в] = ушиДок[в] || []).push(f); }, removeEventListener(){}},
    navigator: {userAgent: 'x', vibrate(){ лог('вибрация'); return true; }, mediaDevices: {getUserMedia(что){ лог('просит'); return о.ждать ? new Promise(р => ждут.push(() => р(дать(что)()))) : Promise.resolve().then(дать(что)); }}},
    fetch: async (u, оп) => { try{ await ответили(JSON.parse(оп.body)); }catch(e){ if(!e.status) throw e; return {ok: false, status: e.status}; } return {ok: true, status: 200}; }, WebSocket, AudioContext, RTCPeerConnection, MediaStream, Telegram: {WebApp: {initData: 'ПОДПИСЬ', HapticFeedback: отдача, onEvent(){}}},
    AmbarCallsUI: {mount(о){ лог('вид встал'); const в = {el: новый('ambarCalls'), м: 'off', mode: () => в.м, state(){}, open(){}, close(){}, event(т){ лог('виду', т); if(['ring', 'calling', 'talking'].includes(т)) в.м = 'call'; о.hooks.cover && о.hooks.cover(); }}; return в; }},
    AmbarTeamUI: {mount(){ лог('раздел встал'); return {event(){}, state(){}, open(){ лог('раздел открыт'); }, isOpen: () => false, destroy(){ лог('раздел убран'); }}; }},
    // что странице дают другие её части
    ownerApi: {AMBAR_API: 'https://сервер', ownerFetch: async () => ({})}, _meName: () => 'Владелец', _toast(){ лог('строка'); }, askYes: async () => true, whereClose(){ лог('локатор закрыт'); }, chatsClose(){},
    curOp: 'Олеся', BACK_DAY: '', Q: null, ORDERS: [], CRQ: {}, _landed: true, showOrders: false, editingOid: null, TICKET: {}, qLane: 'new', supTimer: null, $: id => эл(id), _openReq: () => false, ответ: {new: []},
    opApi: {AMBAR_API: 'https://сервер', opFetch: async (u, оп) => { if(u === '/api/operator/panic') return ответили(оп.body); if(u !== '/api/operator/queue') return {}; const в = ctx.ответ; if(ctx.медленно) await new Promise(р => завести(р, 700)); return JSON.parse(JSON.stringify(в)); }}};
  for(const имя of ['toast', 'renderQueue', 'reconPills', 'applyView', 'crqClose', 'supUiClose', 'loadFeed', 'fdBadge', 'fdRender', 'fdClose', 'toggleOrders']) ctx[имя] = () => {};
  ctx.tg = ctx.Telegram.WebApp;
  if(о.мост) ctx.AmbarNative = {v: 1, caps: ['calls', 'video'], send(т, д){ УШЛО.push([т, JSON.parse(JSON.stringify(д))]); }, on(f){ ушиМоста.push(f); }};
  ctx.window = ctx; vm.createContext(ctx);
  const в = js => vm.runInContext(js, ctx);
  в(D.движок);
  const м = {ctx, ИГРА, LOG, УШЛО, СКАЗАЛИ, НОМЕРА, ПРОСИТ, КЛЮЧИ, ВОПРОСЫ, ключ, сервер, в, идут, эл, окна, СОКЕТЫ, ПИРЫ, память, ошибки, зов,
    отпустить: async (сколько = 1e9) => { держит.splice(0, сколько).forEach(f => f()); await тихо(); },
    гремит: () => ЗВУКИ.filter(x => x.state !== 'closed').length,
    отдать: async () => { ждут.splice(0).forEach(f => f()); await тихо(); },
    живы: () => ДОРОЖКИ.filter(x => x.readyState === 'live').map(x => x.kind),
    документ: событие => (ушиДок[событие] || []).forEach(f => зов(f)),
    мост: (т, д) => ушиМоста.forEach(f => зов(f, т, д)),
    async связь(){ const s = СОКЕТЫ.at(-1); s.readyState = 1; s.onopen(); м.пришло({t: 'ready', me: 'я', kind: 'star', roster: [], recent: []}); await тихо(); },
    пришло: m => { const s = СОКЕТЫ.at(-1); if(s && s.readyState === 1) зов(() => s.onmessage({data: JSON.stringify(m)})); },
    слышно: с => LOG.slice(с).map(x => x[0]).filter(x => ['звук', 'вибрация', 'отдача', 'играет'].includes(x))};
  return м;
}
const ЗВОНОК = {t: 'ring', call: 'зв1', frm: 'Жанна', kind: 'op', video: true};

// ── А. движок ──
const движок = о => { const м = мир(о || {}), с = []; м.события = с; м.ctx.слышу = (т, д) => { с.push([т, д && д.why || '']); }; м.в("var c = new AmbarCall({api: 'https://сервер', initData: 'П', on: (т, д) => слышу(т, д)}); c.connect()"); return м; };
async function моторы(){
  for(const чем of ['quit', 'close']) await сцена('движок: ' + чем, async () => {
    const м = движок(); await м.связь(); м.пришло(ЗВОНОК); await м.идут(100);
    const до = м.слышно(0), с = м.LOG.length, э = м.события.length; м.в(`c.${чем}()`); const сразу = м.гремит(); await м.идут(60000);
    const после = {до, 'сразу гремит': сразу, слышно: м.слышно(с), гремит: м.гремит(), события: м.события.slice(э), ушло: м.СОКЕТЫ[0].ушло.slice(1).map(x => [x.t, x.call]), сокетов: м.СОКЕТЫ.length};
    м.в('c.connect()'); await м.идут(60000); после.снова = м.СОКЕТЫ.length; return после; });
  await сцена('движок: пауза перед новым соединением', async () => { const м = движок(); await м.связь(); const s = м.СОКЕТЫ[0]; s.readyState = 3; s.onclose(); м.в('c.quit()'); await м.идут(60000); return м.СОКЕТЫ.length; });
  const двери = {заранее: 'c.warmMic()', 'оба сразу': 'c._micCam()', микрофон: 'c._mic()', 'микрофон заново': 'c._remic()', камера: 'c._camOn()'};
  for(const [имя, js] of Object.entries(двери)) await сцена('дверь: ' + имя, async () => {
    const м = движок({ждать: true}); await м.связь(); const зов = `(()=>{const п=${js};if(п)п.catch(()=>{})})()`;
    м.в(зов); await тихо(); const просил = м.LOG.filter(x => x[0] === 'просит').length; м.в('c.quit()'); await м.отдать(); await м.отдать(); await м.идут(5000);
    const живы = м.живы(), потом = м.LOG.length; м.в('c._remicAt = 0;' + зов); await м.отдать(); return {просил, живы, 'после ухода просит': м.LOG.slice(потом).filter(x => x[0] === 'просит').length}; });
}

// ── Б. страницы ──
const ФЛАГ = {star: 'ambar_hide', оператор: 'ambar_op_panic', водитель: 'ambar_panic'}, НОМЕР = {star: 'ambar_hide_press', оператор: 'ambar_op_panic_press', водитель: 'ambar_panic_press'};
const СПРЯТАТЬ = 'ИГРА.сдвинули()', ВЕРНУТЬ = 'ИГРА.держали()';
const зовИ = (м, код) => м.зов(() => м.в(код));
function страница(кто, о){
  о = о || {}; const д = о.дальше;      // дальше — то же приложение, открытое снова: память телефона и сервер — прежние
  const м = мир(Object.assign(о, о.отвязан ? {шторка: true, память: {ambar_gone: '1'}, сервер: {отвязан: true}} : о.шторка ? {память: {[ФЛАГ[кто]]: '1'}, сервер: {спрятан: true}} : д ? {шторка: д.память[ФЛАГ[кто]] === '1', память: д.память, сервер: д.сервер} : {})); D[кто].forEach(код => зовИ(м, код)); м.кто = кто;
  // оператор поднимает связь, когда сервер ответил панели (boot); STAR — сам, через полторы секунды
  м.вошли = async () => { м.документ('DOMContentLoaded'); if(кто === 'оператор') м.зов(() => м.в('callInit()')); await м.идут(1600); };
  м.спрятать = async js => { м.с = м.LOG.length; try{ const п = м.в(js || СПРЯТАТЬ); if(п) await п; }catch(e){ м.ошибки.push(String(e && e.message || e)); } await тихо(); };
  // нажал и пошёл: ответа не ждём
  м.нажал = async js => { м.с = м.LOG.length; м.зов(() => { м.в(js); }); await тихо(); };
  // держит название игры, пока не засчитают, если игре велено это засчитывать; точка — просьба дошла и ждёт
  м.держать = async () => { await м.идут(1800); if(м.ИГРА.держит) м.зов(м.ИГРА.держали); await м.идут(50); };
  м.точка = () => м.ИГРА.просит;
  // на экране ли игра и сколько раз страница открывалась заново; считает ли сервер человека спрятанным; что помнит телефон
  м.вид = () => ({игра: м.ИГРА.стоит, заново: м.LOG.filter(x => x[0] === 'страница заново').length, сервер: !!м.сервер.спрятан, телефон: [м.память[ФЛАГ[кто]], !!м.память[НОМЕР[кто]]], ошибки: м.ошибки.slice()});
  // всё, что может прийти под шторой, — и что в итоге слышно, видно и включено
  м.итог = async (мс = 60000) => {
    await м.идут(мс); if(м.СОКЕТЫ.length) м.пришло(ЗВОНОК);
    for(const js of ["callInit()", "callEvent('ring', {id: 'зв2', peer: 'Жанна'})", "typeof callBuzz === 'function' && callBuzz()", "callEvent('talking', {id: 'зв2'})", "callEvent('ended', {why: 'end'})", "callEvent('team', {unread: 2})", "callsUi()", "teamUi()", "_hap('light')"]) м.зов(() => м.в(js));
    await м.идут(5000);
    return {осталось: м.в("[CALL && 'движок', CALLS && 'вид', TEAM && 'раздел'].filter(Boolean)"), связь: м.СОКЕТЫ.filter(s => s.readyState < 2).length, включено: м.живы(), убран: !м.был || м.LOG.some(x => x[0] === 'убран' && x[1] === 'ambarCalls'),
      стоит: м.ctx.document.body.к.has('ca-lock'), игра: м.ИГРА.стоит, ошибки: м.ошибки, после: м.LOG.slice(м.с || 0).map(x => x.join(' ')).filter(x => !/^(убран|раздел убран|локатор закрыт|просьбы закрыты)/.test(x))}; };
  м.работает = async () => { await м.вошли(); await м.связь(); м.был = true; };
  return м;
}
async function панели(){
  for(const кто of ['star', 'оператор', 'водитель']){
    const имя = x => кто + ': ' + x;
    await сцена(имя('без шторы'), async () => { const м = страница(кто); await м.работает(); м.пришло(ЗВОНОК); await м.идут(1000); const слышно = [...new Set(м.слышно(0))], с = м.LOG.length; м.в("_hap('light')");
      return {слышно, виду: м.LOG.some(x => x.join(' ') === 'виду ring'), отдача: м.слышно(с), раздел: м.в('!!TEAM')}; });
    await сцена(имя('открыли под шторой'), async () => { const м = страница(кто, {шторка: true}); await м.вошли(); return м.итог(); });
    // игра решает сама, с первой строки тела страницы: ждать, пока разберётся остальная, она не станет
    await сцена(имя('первый кадр'), async () => [true, false].map(шторка => страница(кто, {шторка}).ИГРА.сразу));
    await сцена(имя('на ходу'), async () => { const м = страница(кто); await м.работает(); await м.спрятать(); return м.итог(); });
    await сцена(имя('сразу после входа'), async () => { const м = страница(кто); м.документ('DOMContentLoaded'); await м.спрятать(); await м.идут(5000); return м.итог(); });
    await сцена(имя('во время входящего'), async () => { const м = страница(кто); await м.работает(); м.пришло(ЗВОНОК); await м.идут(100); const звенело = м.слышно(0).length > 0; await м.спрятать(); const и = await м.итог();
      return [звенело, м.СОКЕТЫ[0].ушло.slice(1).map(x => [x.t, x.call]), и]; });
    await сцена(имя('разговор с камерой'), async () => { const м = страница(кто); await м.работает(); м.пришло(ЗВОНОК); м.в('CALL.accept()'); await тихо(); м.пришло({t: 'joined', call: 'зв1'}); await м.идут(3000);
      const было = [м.живы(), м.ПИРЫ.length]; await м.спрятать(); const сразу = [м.живы(), м.ПИРЫ.map(x => !!x.закрыт)]; const и = await м.итог(); return [было, сразу, м.СОКЕТЫ[0].ушло.filter(x => x.t === 'bye').length, и]; });
    await сцена(имя('система ещё отдаёт микрофон'), async () => { const м = страница(кто, {ждать: true}); await м.работает(); м.в("CALL.dial('кому', '', true).catch(() => {})"); await м.идут(300); await м.спрятать(); await м.отдать(); await м.отдать();
      const и = await м.итог(); return [м.СОКЕТЫ[0].ушло.filter(x => x.t === 'call').length, и]; });
    await сцена(имя('набрали, сервер ещё молчит'), async () => { const м = страница(кто); await м.работает(); м.в("CALL.dial('кому', '', true).catch(() => {})"); await м.идут(300); const было = м.живы(); await м.спрятать(); return [было, await м.итог()]; });
    await сцена(имя('связь переподключается'), async () => { const м = страница(кто); await м.работает(); const s = м.СОКЕТЫ[0]; s.readyState = 3; s.onclose(); await м.идут(100); await м.спрятать(); return м.итог(); });
    await сцена(имя('игра не нарисовалась'), async () => { const м = страница(кто); await м.работает(); м.пришло(ЗВОНОК); await м.идут(100); м.ctx.AmbarPlay.sync = () => { throw Error('игра упала'); };
      if(кто === 'оператор') { м.в('Q = {new: [1]}; alarmHit()'); м.в('_lastAct = 0; _lastRing = 0'); } await м.спрятать(); const сигнал = кто === 'оператор' ? м.в('!!_alarmT') : false; await м.идут(3000); return [м.в('[CALL, CALLS, TEAM].filter(Boolean).length'), м.слышно(м.с), сигнал, !!м.сервер.спрятан, м.ошибки]; });
    for(const что of кто === 'star' ? ['callHush'] : ['callHush', 'alarmStop', 'supClose'])
      await сцена(имя('споткнулось ' + что), async () => { const м = страница(кто); await м.работает(); м.ctx[что] = () => { throw Error('упало'); }; await м.спрятать(); return [м.ИГРА.стоит, м.ошибки]; });
    if(кто !== 'водитель') await сцена(имя('выход'), async () => { const м = страница(кто, {шторка: true}); await м.вошли(); const до = м.память[ФЛАГ[кто]]; await м.держать(); await м.идут(400);
      return [до, м.память[ФЛАГ[кто]], м.ctx.document.documentElement.к.has('hid-boot'), м.LOG.filter(x => x[0] === 'страница заново').length, м.СКАЗАЛИ]; });
    // вход: три быстрых касания открывают его экран, медленные — нет; выйти можно только из режима, а водителю — попросить
    await сцена(имя('три касания'), async () => { const м = страница(кто); await м.работает(); const тап = кто === 'star' ? 'hidTap()' : 'pncTap()', вход = () => м.LOG.filter(x => x[0] === 'экран входа').length, раз = async пауза => { for(let i = 0; i < 3; i++){ м.зов(() => м.в(тап)); await м.идут(пауза); } return вход(); };
      const медленно = await раз(700); await м.идут(5000); const быстро = await раз(500), до = [м.ИГРА.роль, м.ИГРА.стоит, м.ИГРА.входит, м.ИГРА.держит]; await м.спрятать(); return [медленно, быстро, до, [м.ИГРА.стоит, м.ИГРА.держит], м.ошибки]; });
  }
  // о выходе говорим, пока сервер не подтвердит: до тех пор бот человеку не звонит
  for(const кто of ['star', 'оператор']){
    const снова = async (о, дело) => { const м = страница(кто, Object.assign({память: {[ФЛАГ[кто]]: '0'}}, о)); await м.вошли(); if(дело) await дело(м); await м.идут(20000); return [м.СКАЗАЛИ, м.память[ФЛАГ[кто]], м.СОКЕТЫ.length, м.ошибки]; };
    await сцена(кто + ': прошлый выход не дошёл', () => снова({}));
    await сцена(кто + ': и снова не дошёл', () => снова({сервер: {нет: true}}));
    if(кто === 'star') await сцена(кто + ': сервер не пустил', () => снова({сервер: {отказ: 401}}));
    await сцена(кто + ': выход подтверждён', () => снова({память: {}}));
    await сцена(кто + ': открыли, не выходя', () => снова({шторка: true}));
    await сцена(кто + ': спрятался раньше ответа', () => снова({сервер: {ждать: true}}, async м => { м.сервер.ждать = false; await м.спрятать(); await м.отпустить(); }));
  }
  // спрятался, а сервер об этом не услышал: говорим, пока не ответит, а игра стоит
  for(const кто of ['star', 'оператор', 'водитель']){
    const имя = x => кто + ': ' + x, одним = м => new Set(м.НОМЕРА.map(x => x || Math.random())).size;
    const без = async (чего, js = СПРЯТАТЬ) => { const м = страница(кто); await м.работает(); Object.assign(м.сервер, чего); await м.нажал(js); return м; };
    await сцена(имя('запрос не дошёл'), async () => { const м = await без({нет: true}); await м.идут(65000); const пока = м.вид(), раз = м.СКАЗАЛИ.length; м.сервер.нет = false; await м.идут(10000);
      const дошло = м.СКАЗАЛИ.length; await м.идут(60000); return [пока, раз, одним(м), м.вид(), м.СКАЗАЛИ.length - дошло]; });
    await сцена(имя('ответа нет вовсе'), async () => { const м = await без({ждать: true}); await м.идут(25000); const раз = м.СКАЗАЛИ.length; м.сервер.ждать = false; await м.отпустить(); await м.идут(60000); return [раз, м.СКАЗАЛИ.length, м.сервер.новых, м.вид()]; });
    await сцена(имя('ответ потерялся'), async () => { const м = await без({глух: true}); await м.идут(25000); м.сервер.глух = false; await м.идут(60000); return [м.СКАЗАЛИ.length, м.сервер.новых, м.вид()]; });
    for(const [что, нет] of [['дошло', false], ['теряется и дальше', true], ['сети нет', 'всё']]) await сцена(имя('открыли снова, ' + что), async () => {
      const д = await без({нет: true}); await д.идут(1000); д.сервер.нет = нет; const м = страница(кто, {дальше: д}); await м.вошли(); await м.идут(12000); const пока = м.вид(); м.сервер.нет = false; await м.идут(30000);
      return [пока, м.вид(), м.НОМЕРА.every(x => x === д.НОМЕРА[0]), м.СКАЗАЛИ.every(x => x), м.СОКЕТЫ.length]; });
    if(кто === 'водитель') continue;                    // сам он не выходит
    await сцена(имя('вышел раньше, чем дошло'), async () => { const д = await без({нет: true}); await д.идут(1000); await д.нажал(ВЕРНУТЬ); await д.идут(1000); const вышел = д.вид(); д.сервер.нет = false;
      const м = страница(кто, {дальше: д}); await м.вошли(); await м.идут(30000); return [вышел, д.СКАЗАЛИ, одним(д), м.СКАЗАЛИ, м.НОМЕРА.every(x => x === д.НОМЕРА[0]), м.вид(), м.СОКЕТЫ.length]; });
    await сцена(имя('ответ догнал вышедшего'), async () => { const м = await без({ждать: true}); await м.идут(1000); await м.нажал(ВЕРНУТЬ); await м.идут(1000); await м.отпустить(1); const первый = м.вид().телефон; await м.отпустить(); await м.идут(500);
      return [м.СКАЗАЛИ, первый, м.вид()]; });
  }
  await сцена('оператор: тест-режим', async () => { const м = страница('оператор'); await м.работает(); м.сервер.отказ = 403; await м.нажал(СПРЯТАТЬ); await м.идут(60000); return [м.СКАЗАЛИ.length, м.вид()]; });
  // ── водитель: у него штору опускают и снаружи, и навсегда ──
  const снял = async (м, мс) => { await м.идут(5000); const до = м.вид().игра; м.сервер.спрятан = false; await м.идут(мс); return [до, м.вид()]; };
  await сцена('водитель: старший снял', async () => { const м = страница('водитель'); await м.работает(); await м.спрятать(); return снял(м, 10200); });
  await сцена('водитель: открыли под шторой, и старший снял', async () => { const м = страница('водитель', {шторка: true}); await м.вошли(); return снял(м, 10200); });
  // свернул приложение: пока его не видно, не спрашиваем, а вернулся — спрашиваем сразу
  await сцена('водитель: сняли, пока приложение было свёрнуто', async () => { const м = страница('водитель', {шторка: true}); await м.вошли(); await м.идут(15000); м.ctx.document.hidden = true; const с = м.ВОПРОСЫ.length; м.сервер.спрятан = false; await м.идут(60000);
    const молчит = м.ВОПРОСЫ.length - с; м.ctx.document.hidden = false; м.документ('visibilitychange'); await м.идут(500); return [молчит, м.вид()]; });
  await сцена('водитель: сняли, пока приложение было закрыто', async () => { const м = страница('водитель', {дальше: {память: {ambar_panic: '1'}}}); await м.вошли(); return [м.вид(), м.СКАЗАЛИ, м.СОКЕТЫ.length]; });
  await сцена('водитель: сняли, пока терялся ответ', async () => { const м = страница('водитель'); await м.работает(); м.сервер.глух = true; await м.спрятать(); const и = await снял(м, 1000); м.сервер.глух = false; await м.идут(20200); return [...и, м.вид(), м.сервер.новых]; });
  await сцена('водитель: сервер ответил о времени до шторы', async () => { const м = страница('водитель', {сервер: {тянет: true}}); await тихо(); м.сервер.тянет = false; await м.спрятать(); await м.отпустить(); await м.идут(30000); return м.вид(); });
  await сцена('водитель: опрос заказов ехал, пока прятался', async () => { const м = страница('водитель'); await м.работает(); м.сервер.тянет = true; const п = м.в('опрос()'); await м.спрятать(); await м.отпустить(); await п; await м.идут(1000); return м.вид(); });
  // сеть медленная: открыли под шторой, старший снял, два вопроса «спрятан ли я» едут разом, и второй отвечает, когда приложение уже открыто
  const догнал = async дело => { const м = страница('водитель', {шторка: true}); м.сервер.спрятан = false; м.сервер.тянет = true; await тихо(); const п = м.в('panicWatch()'); await тихо(); м.сервер.тянет = false; await м.отпустить(1); await м.идут(1000);
    const открыто = [м.вид(), м.СОКЕТЫ.length]; await дело(м); await м.отпустить(); await п; await м.идут(1000); return [открыто, м.вид(), м.СКАЗАЛИ.length]; };
  await сцена('водитель: ответ о прежней шторе догнал открытое', () => догнал(async () => {}));
  await сцена('водитель: ответ о прежней шторе догнал новую', () => догнал(async м => { await м.спрятать(); }));
  await сцена('водитель: старшего видно по опросу заказов', async () => { const м = страница('водитель'); await м.работает(); м.сервер.спрятан = true; await м.в('опрос()'); await м.идут(1000); return м.вид(); });
  // просит снять режим: сам он из него не выходит
  const под = async (о, дело) => { const м = страница('водитель', Object.assign({шторка: true}, о)); await м.вошли(); return дело(м); };
  await сцена('просьба: держит название', () => под({}, async м => { const до = [м.ИГРА.держит, м.точка()]; await м.держать();
    const дошла = м.точка(); await м.идут(60000); return [до, дошла, м.ПРОСИТ.length, м.точка(), м.сервер.просьб, м.ИГРА.держит, м.вид()]; }));
  await сцена('просьба: режим сняли', () => под({}, async м => { await м.держать(); await м.идут(3000); м.сервер.спрятан = false; await м.идут(10200); return м.вид(); }));
  await сцена('просьба: оставили в режиме, просит снова', () => под({}, async м => { await м.держать(); м.сервер.просит = false; await м.идут(10200); const погасла = [м.точка(), м.вид()]; await м.держать(); return [погасла, м.точка(), м.сервер.просьб, new Set(м.ПРОСИТ).size]; }));
  await сцена('просьба: о каком включении', () => под({}, async м => { await м.держать(); return [м.КЛЮЧИ.length, м.КЛЮЧИ[0] === м.ключ(), м.сервер.просьб]; }));
  // просьба не дошла, а режим тем временем сняли и включили заново: она кончилась вместе с ним
  await сцена('просьба: режим включили заново', () => под({}, async м => { м.сервер.нет = true; await м.держать(); await м.идут(100); м.сервер.новых++; await м.идут(10000); const с = м.ПРОСИТ.length; м.сервер.нет = false; await м.идут(40000); return [м.ПРОСИТ.length - с, м.точка(), м.сервер.просьб || 0, м.ИГРА.держит, м.вид()]; }));
  await сцена('просьба: держит ещё раз, пока ждёт', () => под({}, async м => { await м.держать(); await м.держать(); await м.идут(1000); return [м.точка(), м.сервер.просьб, м.ПРОСИТ.length]; }));
  await сцена('просьба: держит ещё раз, пока не дошла', () => под({}, async м => { м.сервер.нет = true; await м.держать(); await м.держать(); return [new Set(м.ПРОСИТ).size, м.ИГРА.держит]; }));
  await сцена('просьба: не дошла', () => под({}, async м => { м.сервер.нет = true; await м.держать(); await м.идут(25000); const пока = [м.точка(), м.ПРОСИТ.length]; м.сервер.нет = false; await м.идут(10000); const дошла = [м.точка(), м.ПРОСИТ.length]; await м.идут(60000);
    return [пока, дошла, м.ПРОСИТ.length, new Set(м.ПРОСИТ).size, м.сервер.просьб, м.вид()]; }));
  await сцена('просьба: ответа нет вовсе', () => под({}, async м => { м.сервер.ждать = true; await м.держать(); await м.идут(12000); const раз = м.ПРОСИТ.length; м.сервер.ждать = false; await м.отпустить(); await м.идут(60000); return [раз, м.ПРОСИТ.length, м.сервер.просьб, м.точка()]; }));
  await сцена('просьба: ответ потерялся, а решить успели', () => под({}, async м => { м.сервер.глух = true; await м.держать(); м.сервер.просит = false; await м.идут(1000); м.сервер.глух = false; for(let i = 0; i < 150 && м.ПРОСИТ.length < 2; i++) await м.идут(100); const сразу = м.точка(); await м.идут(30000); return [new Set(м.ПРОСИТ).size, м.сервер.просьб, сразу, м.точка()]; }));
  // первая просьба ещё едет, режим сняли и включили заново, он просит снова; ответ на первую приходит, а вторая потерялась
  await сцена('просьба: ответ на прошлую догнал новую', () => под({}, async м => { м.сервер.ждать = true; await м.держать(); м.сервер.новых++; м.сервер.ждать = false; await м.идут(10000); м.сервер.ждать = true; await м.держать(); м.сервер.ждать = false; await м.отпустить(1); м.сервер.нет = true; await м.отпустить(); м.сервер.нет = false;
    await м.идут(20000); return [new Set(м.ПРОСИТ).size, м.точка(), м.ПРОСИТ.at(-1) === м.сервер.просьба]; }));
  await сцена('просьба: сервер о режиме ещё не знает', async () => { const м = страница('водитель'); await м.работает(); м.сервер.нет = true; await м.спрятать(); await м.идут(2000); await м.держать(); await м.идут(12000); const пока = [м.ПРОСИТ.length, м.точка()];
    м.сервер.нет = false; for(let i = 0; i < 100 && !м.сервер.спрятан; i++) await м.идут(100); return [пока, м.сервер.спрятан, м.ПРОСИТ.length, м.точка(), м.сервер.просьб]; });
  await сцена('просьба: ответ, спрошенный до неё', () => под({}, async м => { м.сервер.тянет = true; const п = м.в('panicWatch()'); await тихо(); м.сервер.тянет = false; await м.держать(); const до = м.точка(); await м.отпустить(); await п; return [до, м.точка()]; }));
  await сцена('просьба: закрыли и открыли', async () => { const д = страница('водитель', {шторка: true}); await д.вошли(); await д.держать(); const м = страница('водитель', {дальше: д}); await м.вошли(); return [м.точка(), м.ПРОСИТ.length, м.вид()]; });
  await сцена('просьба: не дошла, закрыли и открыли', async () => { const д = страница('водитель', {шторка: true}); await д.вошли(); д.сервер.нет = true; await д.держать(); д.сервер.нет = false; const м = страница('водитель', {дальше: д}); await м.вошли(); await м.идут(60000); return [м.точка(), м.ПРОСИТ.length, м.вид()]; });
  await сцена('просьба: отвязанный держит название', async () => { const м = страница('водитель', {отвязан: true}); await м.вошли(); const можно = [м.ИГРА.входит, м.ИГРА.держит]; await м.держать(); await м.идут(30000); return [можно, м.ПРОСИТ.length, м.вид().игра]; });
  await сцена('просьба: отвязали, пока просил', () => под({}, async м => { м.сервер.нет = true; await м.держать(); м.сервер.отвязан = true; await м.идут(10000); const с = м.ПРОСИТ.length; await м.идут(30000); return [м.ПРОСИТ.length - с, м.память.ambar_gone, м.вид().игра]; }));
  await сцена('водитель: отвязали, пока терялся запрос', async () => { const м = страница('водитель'); await м.работает(); м.сервер.нет = true; await м.спрятать(); await м.идут(5000); м.сервер.отвязан = true; await м.идут(6000); const с = м.СКАЗАЛИ.length; await м.идут(30000);
    return [м.вид(), Object.keys(м.память), м.СКАЗАЛИ.length - с]; });
  await сцена('водитель: сервер говорит, что спрятан', async () => { const м = страница('водитель', {сервер: {спрятан: true}}); await м.вошли(); return [м.СОКЕТЫ.length, м.LOG.length, await м.итог()]; });
  await сцена('водитель: спрятал старший', async () => { const м = страница('водитель'); await м.работает(); м.пришло(ЗВОНОК); await м.идут(100); м.сервер.спрятан = true; await м.спрятать('panicRemote(true)'); return м.итог(); });
  await сцена('водитель: открыли отвязанному', async () => { const м = страница('водитель', {отвязан: true}); await м.вошли(); return м.итог(); });
  for(const [имя, дело] of [['на ходу', () => {}], ['во время входящего', м => { м.пришло(ЗВОНОК); }], ['посреди разговора', async м => { м.пришло(ЗВОНОК); м.в('CALL.accept()'); await тихо(); м.пришло({t: 'joined', call: 'зв1'}); }]])
    await сцена('водитель: отвязали ' + имя, async () => { const м = страница('водитель'); await м.работает(); await дело(м); await м.идут(1000); м.сервер.отвязан = true; await м.спрятать('goneSet()'); return [м.живы(), м.слышно(м.с), await м.итог()]; });
  // ── В. айфон ──
  const айфон = async (о, дело) => { const м = страница('star', Object.assign({мост: true}, о)); await м.идут(1600); м.звонок = (т, д) => м.мост('call', {t: т, d: д || {}}); if(!о.шторка) м.звонок('ready', {me: 'я'}); return дело(м); };
  await сцена('айфон: открыли под шторой', () => айфон({шторка: true}, async м => [м.УШЛО, м.в('[CALL, CALLS, TEAM].filter(Boolean).length')]));
  for(const [имя, дело] of [['на ходу', () => {}], ['посреди разговора', м => { м.звонок('ring', {id: 'з', peer: 'Ж', dir: 'in'}); м.звонок('talking', {id: 'з'}); }]])
    await сцена('айфон: ' + имя, () => айфон({}, async м => { дело(м); await м.идут(500); const у = м.УШЛО.length, с = м.LOG.length; await м.спрятать(); await м.идут(200); const видел = м.LOG.slice(с).map(x => x.join(' ')).filter(x => !/^(локатор|просьбы) закрыт/.test(x)), с2 = м.LOG.length;
      м.звонок('ended', {id: 'з'}); м.звонок('offline'); м.звонок('team', {unread: 1}); м.мост('open', {room: 'к'}); await м.идут(2000); return {ушло: м.УШЛО.slice(у), видел, потом: м.LOG.slice(с2), осталось: м.в('[CALL, CALLS, TEAM].filter(Boolean).length')}; }));
}

// ── Г. сигнал заказа, окна ──
async function окна(){
  const ЗАКАЗ = "ответ = {new: [{order_id: 'з1'}]}; _lastAct = 0; _lastRing = 0";
  await сцена('заказ: сигнал', async () => { const м = страница('оператор'); м.документ('DOMContentLoaded'); await м.в('loadQueue()'); м.в(ЗАКАЗ); await м.в('loadQueue()'); const до = [...new Set(м.слышно(0))], с = м.LOG.length; м.в('_lastAct = 0'); await м.идут(40000);
    const напомнил = м.слышно(с).includes('звук'); м.в('_lastAct = 0; _lastRing = 0'); await м.спрятать(); await м.идут(120000); return [до, напомнил, м.слышно(м.с), м.в('!!_alarmT')]; });
  await сцена('заказ: ответ пришёл под шторой', async () => { const м = страница('оператор'); м.документ('DOMContentLoaded'); await м.в('loadQueue()'); м.в(ЗАКАЗ + '; медленно = true'); const п = м.в('loadQueue()'); await м.идут(100); await м.спрятать(); м.в('_lastAct = 0; _lastRing = 0'); await м.идут(120000); await п;
    return [м.слышно(м.с), м.в('!!_alarmT')]; });
  await сцена('окна', async () => { const м = страница('оператор'); м.документ('DOMContentLoaded'); ['ov', 'ov', 'sheet', 'fd-ov'].forEach((к, i) => { const о = м.эл('окно' + i); о.к.add(к); о.к.add('show'); м.окна.push(о); });
    м.эл('supOv').к.add('show'); м.в('supTimer = setInterval(() => {}, 5000)'); await м.спрятать(); return [м.окна.filter(x => x.к.has('show')).length, м.эл('supOv').к.has('show'), м.в('supTimer')]; });
  for(const кто of ['star', 'оператор']) await сцена('локатор и просьбы: ' + кто, async () => { const м = страница(кто); await м.работает(); await м.спрятать(); return ['локатор закрыт', 'просьбы закрыты'].map(x => м.LOG.filter(y => y[0] === x).length); });
  await сцена('оператор: штора раньше DOMContentLoaded', async () => { const м = страница('оператор', {шторка: true}); м.зов(() => м.в('callInit()')); await м.идут(3000); return [м.СОКЕТЫ.length, м.LOG.length]; });
}
(async () => { await моторы(); await панели(); await окна(); await тихо(); out.сбои = СБОИ; console.log(JSON.stringify(out)); process.exit(0); })();
"""


def правила(eq, o, т):
    звук = {"до": ["звук"], "сразу гремит": 0, "слышно": [], "гремит": 0, "события": [], "ушло": [["bye", "зв1"]], "сокетов": 1, "снова": 1}
    eq("А quit: трубку положили, а у себя тихо — ни ноты, ни события, ни связи", o["движок: quit"], звук)
    eq("А close: как было — тон, итог странице, связь можно поднять снова", o["движок: close"],
       {**звук, "сразу гремит": 1, "слышно": ["звук", "звук"], "события": [["ended", "hangup"], ["offline", ""]], "снова": 2})
    eq("А пауза перед новым соединением ушедшего не возвращает", o["движок: пауза перед новым соединением"], 1)
    for дверь in ("заранее", "оба сразу", "микрофон", "микрофон заново", "камера"):
        eq(f"А {дверь}: отдали после ухода — погасили, а ушедший больше не просит", o["дверь: " + дверь], {"просил": 1, "живы": [], "после ухода просит": 0})
    чисто = {"осталось": [], "связь": 0, "включено": [], "убран": True, "стоит": False, "игра": True, "ошибки": [], "после": []}
    for кто in ("star", "оператор", "водитель"):
        eq(f"Б {кто}, без шторы: звенит, видно и отдаёт", o[кто + ": без шторы"],
           {"слышно": ["звук", "вибрация", "отдача"] if кто == "водитель" else ["звук"], "виду": True, "отдача": ["отдача"], "раздел": True})
        for что in ("открыли под шторой", "на ходу", "сразу после входа", "связь переподключается"):
            eq(f"Б {кто}, {что}: чисто", o[f"{кто}: {что}"], чисто)
        eq(f"Б {кто}, открыли под шторой: игра на экране с первой строки страницы, без шторы её нет", o[кто + ": первый кадр"], [True, False])
        eq(f"Б {кто}, во время входящего: чисто, звонящему — отбой", o[кто + ": во время входящего"], [True, [["bye", "зв1"]], чисто])
        eq(f"Б {кто}, разговор с камерой: всё погасло сразу, отбой один", o[кто + ": разговор с камерой"], [[["audio", "video"], 1], [[], [True]], 1, чисто])
        eq(f"Б {кто}, система ещё отдаёт микрофон: никому не позвонили", o[кто + ": система ещё отдаёт микрофон"], [0, чисто])
        eq(f"Б {кто}, набрали, сервер ещё молчит: камера погасла", o[кто + ": набрали, сервер ещё молчит"], [["audio", "video"], чисто])
        eq(f"Б {кто}, игра не нарисовалась: звонков всё равно нет", o[кто + ": игра не нарисовалась"], [0, [], False, True, []])
        for что in ("callHush", "alarmStop", "supClose") if кто == "оператор" else ("callHush",):
            eq(f"Б {кто}, споткнулось {что}: игра всё равно встала", o[f"{кто}: споткнулось {что}"], [True, []])
        if кто != "водитель":
            eq(f"Б {кто}, выход: держат название — страница заново", o[кто + ": выход"], ["1", None, False, 1, [False]])
        роль = {"star": "star", "оператор": "oper", "водитель": "drive"}[кто]
        eq(f"Г {кто}: вход — тремя быстрыми касаниями; снаружи игры держать нечего, внутри — есть что", o[кто + ": три касания"], [0, 1, [роль, False, True, False], [True, True], []])
        eq(f"Б {кто}: слои звонка и «Связи» под шторой не рисуются вовсе",
           т[кто].count("html.hid-boot #ambarCalls,html.hid-boot #ambarTeam{display:none!important}"), 1)
    for кто in ("star", "оператор"):
        eq(f"Б {кто}: прошлый выход до сервера не дошёл — сказали ещё раз, и больше не помним", o[кто + ": прошлый выход не дошёл"], [[False], None, 1, []])
        eq(f"Б {кто}: и снова не дошёл — говорим каждые десять секунд и помним", o[кто + ": и снова не дошёл"], [[False] * 3, "0", 1, []])
        eq(f"Б {кто}: выход подтверждён — говорить нечего", o[кто + ": выход подтверждён"], [[], None, 1, []])
        eq(f"Б {кто}: открыли под шторой — о выходе серверу ни слова", o[кто + ": открыли, не выходя"], [[], "1", 0, []])
        eq(f"Б {кто}: спрятался, не дождавшись ответа о выходе, — остался спрятан", o[кто + ": спрятался раньше ответа"], [[False, True], "1", 1, []])
    eq("Б star: сервер не пустил — выход не подтверждён", o["star: сервер не пустил"], [[False] * 3, "0", 1, []])
    вид = lambda игра, сервер, *телефон, заново=0: {"игра": игра, "заново": заново, "сервер": сервер, "телефон": list(телефон), "ошибки": []}       # noqa: E731
    ждём, знает = вид(True, False, "1", True), вид(True, True, "1", False)
    for кто in ("star", "оператор", "водитель"):
        eq(f"Б {кто}: «спрятался» не дошло — игра стоит, говорим раз в десять секунд под одним номером; дошло — молчим", o[кто + ": запрос не дошёл"], [ждём, 7, 1, знает, 0])
        eq(f"Б {кто}: сервер не отвечает вовсе — говорим снова, не дожидаясь отказа", o[кто + ": ответа нет вовсе"], [3, 3, 1, знает])
        eq(f"Б {кто}: потерялся ответ — для сервера нажатие одно", o[кто + ": ответ потерялся"], [4, 1, знает])
        eq(f"Б {кто}: закрыли, не досказав, и открыли — досказали сразу, игра стоит", o[кто + ": открыли снова, дошло"], [знает, знает, True, True, 0])
        for что in ("теряется и дальше", "сети нет"):
            eq(f"Б {кто}: закрыли, не досказав, и открыли, {что} — игра стоит, пока не доскажем", o[f"{кто}: открыли снова, {что}"], [ждём, знает, True, True, 0])
        if кто == "водитель":
            continue
        eq(f"Б {кто}: вышел раньше, чем дошло, — приложение, а сервер знает и номер", o[кто + ": вышел раньше, чем дошло"],
           [вид(False, False, "0", True, заново=1), [True, False], 1, [False], True, вид(False, False, None, False), 1])
        eq(f"Б {кто}: ответ о «спрятался» догнал вышедшего — о выходе не забыли", o[кто + ": ответ догнал вышедшего"],
           [[True, False], ["0", True], вид(False, False, None, False, заново=1)])
    eq("Б оператор в тест-режиме: отказ повторами не лечится", o["оператор: тест-режим"], [1, ждём])
    вернули = вид(False, False, "0", False, заново=1)
    eq("Б водитель: старший снял — через десять секунд приложение", o["водитель: старший снял"], [True, вернули])
    eq("Б водитель: открыли уже под шторой, старший снял — тоже", o["водитель: открыли под шторой, и старший снял"], [True, вернули])
    eq("Б водитель: сняли, пока приложение было свёрнуто, — вернулся, и оно открылось сразу; свёрнутое сервер не спрашивает", o["водитель: сняли, пока приложение было свёрнуто"], [0, вернули])
    eq("Б водитель: сняли, пока приложение было закрыто, — открылось приложение", o["водитель: сняли, пока приложение было закрыто"], [вид(False, False, "0", False), [], 1])
    eq("Б водитель: сняли, пока терялся ответ, — игра до ответа, тревога одна", o["водитель: сняли, пока терялся ответ"], [True, ждём, вернули, 1])
    eq("Б водитель: «не спрятан», сказанное до шторы, её не снимает", o["водитель: сервер ответил о времени до шторы"], знает)
    открыто = {"игра": False, "заново": 0, "сервер": False, "телефон": ["0", False], "ошибки": []}
    eq("Б водитель: ответ о прежней шторе новую не снимает", o["водитель: ответ о прежней шторе догнал новую"], [[открыто, 1], знает, 1])
    eq("Б водитель: и открытое приложение заново не открывает", o["водитель: ответ о прежней шторе догнал открытое"], [[открыто, 1], открыто, 0])
    eq("Б водитель: и опрос заказов, спрошенный до шторы, её не снимает", o["водитель: опрос заказов ехал, пока прятался"], знает)
    eq("Б водитель: спрятал старший — игра по ближайшему опросу заказов", o["водитель: старшего видно по опросу заказов"], знает)
    eq("Б просьба: подержал название — ушла одна, точка горит, а игра стоит", o["просьба: держит название"], [[True, False], True, 1, True, 1, False, знает])
    eq("Б просьба: называет включение, в котором он сидит", o["просьба: о каком включении"], [1, True, 1])
    eq("Б просьба: режим сняли и включили заново — та просьба кончилась с ним, просить можно снова", o["просьба: режим включили заново"], [0, False, 0, True, знает])
    eq("Б просьба: режим сняли — через десять секунд приложение", o["просьба: режим сняли"], вернули)
    eq("Б просьба: оставили — точка погасла, игра стоит, просит снова — это новая просьба", o["просьба: оставили в режиме, просит снова"], [[False, знает], True, 2, 2])
    eq("Б просьба: держит ещё раз, пока ждёт, — просьба одна, точка горит", o["просьба: держит ещё раз, пока ждёт"], [True, 1, 1])
    eq("Б просьба: держит ещё раз, пока не дошла, — номер один", o["просьба: держит ещё раз, пока не дошла"], [1, False])
    eq("Б просьба: не дошла — точки нет, повторяем под тем же номером; дошла — горит, и больше не говорим", o["просьба: не дошла"], [[False, 3], [True, 4], 4, 1, 1, знает])
    eq("Б просьба: сервер не отвечает вовсе — повторяем, не дожидаясь отказа", o["просьба: ответа нет вовсе"], [2, 2, 1, True])
    eq("Б просьба: ответ потерялся, а решить успели — повтор новой не стал", o["просьба: ответ потерялся, а решить успели"], [1, 1, False, False])
    eq("Б просьба: ответ на прошлую за ответ на новую не считаем", o["просьба: ответ на прошлую догнал новую"], [2, True, True])
    eq("Б просьба: сервер о режиме ещё не знает — сперва о нём, и просьба сразу следом", o["просьба: сервер о режиме ещё не знает"], [[0, False], True, 1, True, 1])
    eq("Б просьба: ответ, спрошенный до неё, точку не гасит", o["просьба: ответ, спрошенный до неё"], [True, True])
    eq("Б просьба: закрыли и открыли — точка горит, просьба та же", o["просьба: закрыли и открыли"], [True, 0, знает])
    eq("Б просьба: не дошла, а приложение закрыли — забыта", o["просьба: не дошла, закрыли и открыли"], [False, 0, знает])
    eq("Б просьба: отвязанному просить некого", o["просьба: отвязанный держит название"], [[False, False], 0, True])
    eq("Б просьба: отвязали, пока просил, — игра идёт, больше не просим", o["просьба: отвязали, пока просил"], [0, "1", True])
    eq("Б водитель: отвязали, пока терялся запрос, — игра идёт, от работы в телефоне ни слова, больше не говорим", o["водитель: отвязали, пока терялся запрос"],
       [вид(True, False, None, False), ["ambar_gone"], 0])
    заново = {**чисто, "после": ["страница заново"]}
    eq("Б водитель, память телефона пуста, а сервер говорит «спрятан»: связь не поднималась и на миг", o["водитель: сервер говорит, что спрятан"], [0, 0, чисто])
    eq("Б водитель, спрятал старший с планшета посреди входящего: чисто", o["водитель: спрятал старший"], чисто)
    eq("Б водитель, открыли отвязанному: чисто", o["водитель: открыли отвязанному"], чисто)
    for что in ("на ходу", "во время входящего", "посреди разговора"):
        eq(f"Б водитель, отвязали {что}: чисто, страница заново", o["водитель: отвязали " + что], [[], [], заново])
    закрыть = ["call", {"op": "close"}]
    eq("В айфон, открыли под шторой: «закрыть» и «готова»", o["айфон: открыли под шторой"], [[закрыть, ["ready", {}]], 0])
    eq("В айфон, на ходу: одно «закрыть»", o["айфон: на ходу"], {"ушло": [закрыть], "видел": ["раздел убран", "убран ambarCalls"], "потом": [], "осталось": 0})
    eq("В айфон, посреди разговора: вид узнал о конце и ушёл", o["айфон: посреди разговора"],
       {"ушло": [закрыть], "видел": ["виду ended", "раздел убран", "убран ambarCalls"], "потом": [], "осталось": 0})
    for кто in ("star", "оператор"):
        eq(f"Г {кто}: под шторой локатор и просьбы водителей закрыты", o["локатор и просьбы: " + кто], [1, 1])
    eq("Г игра на трёх страницах одна и та же", len({v for кто in ("star", "оператор", "водитель") for v in re.findall(r'src="/vendor/ambar-play\.js\?v=(\d+)"', т[кто])}), 1)
    eq("Г новый заказ: звенит и напоминает, под шторой молчит", o["заказ: сигнал"], [["отдача", "звук", "вибрация"], True, [], False])
    eq("Г новый заказ: ответ сервера, пришедший под шторой, не будит", o["заказ: ответ пришёл под шторой"], [[], False])
    eq("Г окна оператора закрыты, и поддержка тоже", o["окна"], [0, False, None])
    eq("Г оператор: под шторой связи нет и до DOMContentLoaded", o["оператор: штора раньше DOMContentLoaded"], [0, 0])
    eq("Г версия движка на трёх страницах одна", len({v for кто in ("star", "оператор", "водитель") for v in re.findall(r"/vendor/ambar-call\.js\?v=(\d+)", т[кто])}), 1)
    eq("брошенных ошибок нет", o["сбои"], [])


def прогон(т, тихо=False):
    """Проваленные пункты и те из них, где сцена не доиграла: такое — не поимка."""
    провалы, eq = сверка(тихо)
    r = subprocess.run(["node", "-e", СЦЕНЫ_JS], input=json.dumps(куски(т)), capture_output=True, text=True, timeout=60)
    if r.returncode or not r.stdout.strip():
        return ["код не исполнился: " + (r.stderr or "")[-300:]], False
    o = json.loads(r.stdout.strip().splitlines()[-1])
    упали = [k for k, v in o.items() if isinstance(v, str) and v.startswith("упало")]
    правила(eq, o, т)
    return провалы, not упали


ДВЕРИ = {  # просьбы микрофона и камеры: по строке, что идёт следом
    "заранее": "{\n      audio: {echoCancellation: true, noiseSuppression: true, autoGainControl: true},\n      video: {facingMode: 'user'}\n",
    "оба сразу": "{\n      audio: {echoCancellation: true, noiseSuppression: true, autoGainControl: true},\n      video: {facingMode: this.facing,",
    "микрофон": "{\n      audio: {echoCancellation: true, noiseSuppression: true, autoGainControl: true}\n    }).then(function (s) {\n      self.stream = s;",
    "микрофон заново": "{\n      audio: {echoCancellation: true, noiseSuppression: true, autoGainControl: true}\n    }).then(function (s) {\n      var nt = ",
    "камера": "{\n      video: {facingMode: this.facing,",
}


def порчи(т):
    уйти = "    this._gone = true;\n    this.on = function () {};\n    this.tones.kill();\n    this.close();\n    this._camOff();"
    п = [
        ("движок: замолчал, а новый звук заводит", "движок", "    if (this._dead) return null;\n", ""),
        ("движок: замолчал только до следующей ноты", "движок", "{ this.release(); this._dead = true; }", "{ this.release(); }"),
        ("движок: тишина не наступает сразу", "движок", "{ this.release(); this._dead = true; }", "{ this._dead = true; }"),
        ("движок: уходя, не говорит об этом себе", "движок", уйти, уйти.replace("    this._gone = true;\n", "")),
        ("движок: уходя, рассказывает странице", "движок", уйти, уйти.replace("    this.on = function () {};\n", "")),
        ("движок: сначала прощается, потом замолкает", "движок", уйти, уйти.replace("    this.tones.kill();\n    this.close();\n", "    this.close();\n    this.tones.kill();\n")),
        ("движок: событие об уходе успевает к странице", "движок", уйти,
         уйти.replace("    this.on = function () {};\n", "").replace("    this.close();\n", "    this.close();\n    this.on = function () {};\n")),
        ("движок: уходя, звука не гасит", "движок", уйти, уйти.replace("    this.tones.kill();\n", "")),
        ("движок: уходя, связи не закрывает", "движок", уйти, уйти.replace("    this.close();\n", "")),
        ("движок: камера набора горит дальше", "движок", уйти, уйти.replace("    this._camOff();", "")),
        ("движок: ушедшего поднимает пауза соединения", "движок", "if (this._gone || (this.ws && this.ws.readyState <= 1)) return;", "if (this.ws && this.ws.readyState <= 1) return;"),
        ("движок: ушедший просит микрофон", "движок", "    if (this._gone) return Promise.reject(new Error('gone'));\n", ""),
        ("движок: отдали после ухода — взял", "движок", "      if (!self._gone) return s;\n", "      return s;\n"),
        ("движок: отдали после ухода — не гасит", "движок", "      if (!self._gone) return s;\n      s.getTracks().forEach(function (t) { try { t.stop(); } catch (e) {} });\n", "      if (!self._gone) return s;\n"),
        ("движок: обычное close() стало тихим", "движок", "    this._closing = true;\n    this.hangup();\n", "    this._closing = true;\n    this.tones.kill();\n    this.hangup();\n"),
        ("движок: обычное close() — навсегда", "движок", "    this._closing = true;\n    this.hangup();\n", "    this._closing = this._gone = true;\n    this.hangup();\n"),
        ("водитель: движок прежней версии", "водитель", "/vendor/ambar-call.js?v=", "/vendor/ambar-call.js?v=1"),
    ]
    п += [(f"движок: {имя} — мимо общей двери", "движок", "this._media(" + что, "navigator.mediaDevices.getUserMedia(" + что) for имя, что in ДВЕРИ.items()]
    стиль = "html.hid-boot #ambarCalls,html.hid-boot #ambarTeam{display:none!important}"
    for кто, флаг, прил in (("star", "HIDE", " && !IOS_APP"), ("оператор", "PANIC", ""), ("водитель", "PANIC || GONE", "")):
        тих = f"    try{{ if(связь{прил}) связь.quit(); }}catch(e){{}}\n".replace("    try", "  try")
        отступ = "  " if кто == "star" else "    "
        звонки = отступ + "try{ callHush(); }catch(e){}\n"
        роль, касания = {"star": ("star", "_hidTaps"), "оператор": ("oper", "_pncTaps"), "водитель": ("drive", "_pncTaps")}[кто]
        игра = re.findall(r"^  try\{ AmbarPlay\.sync\(.*$", т[кто], re.M)[-1] + "\n"
        слышит = ("enter: panicSet,", "enter(){},") if кто == "водитель" else ("enter: () => hideSet(true),", "enter(){},") if кто == "star" else ("enter: () => panicSet(true),", "enter(){},")
        п += [
            (f"{кто}: под шторой поднимает связь", кто, *(("  if(PANIC) return;\n  const вид = callsUi(), раздел = teamUi();", "  const вид = callsUi(), раздел = teamUi();")
                                                        if кто == "оператор" else (f"  if({флаг} || CALL || !window.AmbarCall) return;", "  if(CALL || !window.AmbarCall) return;"))),
            (f"{кто}: под шторой ставит вид звонка", кто, f"if(CALLS || {флаг} || !window.AmbarCallsUI) return CALLS;", "if(CALLS || !window.AmbarCallsUI) return CALLS;"),
            (f"{кто}: под шторой ставит «Связь»", кто, f"  if({флаг}) return null;\n  if(TEAM ||", "  if(TEAM ||"),
            (f"{кто}: отдача под шторой", кто, f"function _hap(вид){{\n  if({флаг}) return;\n", "function _hap(вид){\n"),
            (f"{кто}: штора звонков не гасит", кто, звонки, ""),
            (f"{кто}: сбой звонков не даёт игре встать", кто, звонки, отступ + "callHush();\n"),
            (f"{кто}: сбой игры обрывает остальное", кто, игра, игра.replace("try{ ", "").replace(" }catch(e){}", "")),
            (f"{кто}: игре не сказали, что штора опущена", кто, игра, игра.replace(f"active: {флаг}", "active: false")),
            (f"{кто}: из приложения можно «выйти» из режима", кто, *((игра, игра.replace("canHold: " + ("PANIC && " if кто == "водитель" else флаг), "canHold: " + ("" if кто == "водитель" else "true")))
                                                                     if кто != "оператор" else ("canHold: PANIC});\n}catch(e){}", "canHold: true});\n}catch(e){}"))),
            (f"{кто}: сдвинули, а страница не слышит", кто, *слышит),
            (f"{кто}: при открытии под шторой игры нет", кто, f"AmbarPlay.mount('{роль}', document.documentElement.classList.contains('hid-boot'))", f"AmbarPlay.mount('{роль}', false)"),
            (f"{кто}: вход — с двух касаний", кто, f"if({касания}.length >= 3)", f"if({касания}.length >= 2)"),
            (f"{кто}: вход — и с медленных касаний", кто, f"{касания}.filter(t => now - t < 1200)", f"{касания}.filter(t => now - t < 12000)"),
            (f"{кто}: связь закрыта с прощанием", кто, тих, тих.replace("связь.quit()", "связь.close()")),
            (f"{кто}: движок остался у страницы", кто, "  const связь = CALL, вид = CALLS;\n  CALL = CALLS = null;\n", "  const связь = CALL, вид = CALLS;\n"),
            (f"{кто}: слой звонка остался в странице", кто, "  if(вид) вид.el.remove();\n", ""),
            (f"{кто}: слои под шторой рисуются", кто, стиль, ""),
            (f"{кто}: вышли, а страница та же", кто, *(("  if(!on) setTimeout(() => location.reload(), 120);", "") if кто != "водитель" else
             ("  // и оживлять его по частям — верный способ забыть одну из частей.\n  if(!on) setTimeout(() => location.reload(), 120);\n", ""))),
        ]
        if кто != "оператор":                                       # его страница под звонком не замирает
            п.append((f"{кто}: страница осталась стоять", кто, "  if(вид) вид.el.remove();\n  caSync();\n", "  if(вид) вид.el.remove();\n"))
    # слова о шторе: где говорим при открытии, чем повторяем, чему верим, что забываем
    for кто, флаг, имя, срок, при_открытии, о_входе, номер, чужой in (
            ("star", "ambar_hide", "hideTell", "_hidT",
             "try{ if(HIDE ? localStorage.getItem('ambar_hide_press') : localStorage.getItem('ambar_hide') === '0') hideTell(HIDE); }catch(e){}\n",
             "HIDE ? localStorage.getItem('ambar_hide_press') : ", "{on: !!on, press}", " || on !== HIDE"),
            ("оператор", "ambar_op_panic", "panicTell", "_pncT",
             "  if(сказать) document.addEventListener('DOMContentLoaded', () => { panicTell(штора === '1'); });\n",
             " || штора === '1' && localStorage.getItem('ambar_op_panic_press')", "{method:'POST', body:{on, press}}", "    if(on !== PANIC) return; "),
            ("водитель", "ambar_panic", "panicTell", "_pncT", "  if(PNC_SAY) panicTell();\n",
             "PNC_SAY = PANIC && localStorage.getItem('ambar_panic_press') || ''; ", "{method:'POST', body:{on:true, press:PNC_SAY}}", None)):
        говорит = _функция(т[кто], имя)
        снова = re.search(r"^  (?:if\(on\) )?" + срок + r" = setTimeout\(.*\n", говорит, re.M).group(0)
        по_отказу = говорит.replace(снова, "")
        хватит = re.search(r"^ +clearTimeout\(" + срок + r"\);(?=\n +localStorage| pncSay)", говорит, re.M).group(0)
        п += [
            (f"{кто}: при открытии о шторе ни слова", кто, при_открытии, ""),
            (f"{кто}: при открытии о входе ни слова", кто, о_входе, "HIDE ? false : " if кто == "star" else ""),
            (f"{кто}: не дошло — больше не говорим", кто, говорит, по_отказу),
            (f"{кто}: говорим снова, только если отказали", кто, говорит, по_отказу
             .replace(".catch(() => {})", f".catch(() => {{ {срок} = setTimeout(() => {имя}(on), 10000); }})")
             .replace("}catch(e){ if(", "}catch(e){ " + (f"{срок} = setTimeout({имя}, 10000); if(" if кто == "водитель" else f"if(on) {срок} = setTimeout(() => {имя}(on), 10000); if("))),
            (f"{кто}: ответили, а мы говорим дальше", кто, говорит, говорит.replace(хватит, "")),
            (f"{кто}: у каждого повтора свой номер", кто, номер, номер.replace("press:PNC_SAY}", "press:String(Math.random())}").replace("press}", "press: press && String(Math.random())}")),
        ]
        if чужой:
            п.append((f"{кто}: ответ на прошлые слова — за новые", кто, чужой, "" if кто == "star" else "    "))
    for кто, флаг in (("star", "ambar_hide"), ("оператор", "ambar_op_panic")):
        п += [
            (f"{кто}: о выходе говорим и спрятанными", кто, *(("=== '0') hideTell(HIDE);", "=== '0') hideTell(false);") if кто == "star" else ("panicTell(штора === '1');", "panicTell(false);"))),
            (f"{кто}: говорим при каждом открытии", кто, f"if(!on) localStorage.removeItem('{флаг}');", ""),
            (f"{кто}: сказали, а номер не забыли", кто, f"localStorage.removeItem('{флаг}_press');", ""),
            (f"{кто}: номера у нажатия нет", кто, f"    if(on) localStorage.setItem('{флаг}_press', Date.now().toString(36) + Math.random().toString(36).slice(2, 8));\n", ""),
        ]
    return п + [
        ("star: отказ сервера принят за подтверждение", "star", "        if(!r.ok || on !== HIDE) return;", "        if(on !== HIDE) return;"),
        ("оператор: в тест-режиме говорим без конца", "оператор", "if(e && e.status === 403) clearTimeout(_pncT);", ""),
        ("водитель: «не спрятан» от того, кто не знал, снимает штору", "водитель", "if(r.panic ? !PANIC : PANIC && знает){", "if(!!r.panic !== PANIC){"),
        ("водитель: знал ли он, решаем без номера", "водитель", "const знает = PANIC && !PNC_SAY;", "const знает = PANIC;"),
        ("водитель: знал ли он, решаем после ответа", "водитель", "if(r.panic ? !PANIC : PANIC && знает){", "if(r.panic ? !PANIC : PANIC && !PNC_SAY){"),
        ("водитель: спрашиваем того, кто ещё не знает", "водитель", "if(!PANIC || PNC_SAY || document.hidden) return;", "if(!PANIC || document.hidden) return;"),
        ("водитель: ответ о прежней шторе снимает новую", "водитель", "    if(k !== _pncN) return;                          // спрошено о прежней шторе\n", ""),
        ("водитель: штора сменилась, а счёт прежний", "водитель", "  _pncN++;\n", ""),
        ("водитель: опрос заказов снимает штору", "водитель", "    if(PANIC) return;\n    if(o.panic){ panicRemote(true); return; }\n", "    if(!!o.panic !== PANIC){ panicRemote(!!o.panic); return; }\n"),
        ("водитель: спрятал старший, а опрос заказов молчит", "водитель", "    if(o.panic){ panicRemote(true); return; }\n", ""),
        ("водитель: сняли — не узнаём", "водитель", "setInterval(panicWatch, 10000);\n", ""),
        ("водитель: сняли — не узнаём, если открыли под шторой", "водитель", "setInterval(panicWatch, 10000);\n", "if(localStorage.getItem('ambar_panic') !== '1') setInterval(panicWatch, 10000);\n"),
        ("водитель: номер живёт до закрытия страницы", "водитель", "if(id) localStorage.setItem('ambar_panic_press', id); else", "if(!id)"),
        ("водитель: номера у нажатия нет", "водитель", "  pncSay(pncId());\n", ""),
        ("водитель: вернулся — ждёт своей минуты", "водитель", "document.addEventListener('visibilitychange', panicWatch);", ""),
        ("водитель: свёрнутое приложение спрашивает сервер", "водитель", "if(!PANIC || PNC_SAY || document.hidden) return;", "if(!PANIC || PNC_SAY) return;"),
        ("просьба: вместо неё — выход", "водитель", "hold: pncHold", "hold: () => panicRemote(false)"),
        ("просьба: о каком включении, не сказано", "водитель", "period:PNC_PID}", "period:''}"),
        ("просьба: о прошлом включении жива", "водитель", "    if(PNC_PID && r.period !== PNC_PID) PNC_ASK = '';   // режим сняли и включили заново: та просьба кончилась с ним\n", ""),
        ("просьба: пока ждёт, игра засчитывает новую", "водитель", " && !PNC_ASK && !_asked, requested", " && !PNC_ASK, requested"),
        ("просьба: пока не дошла, игра засчитывает новую", "водитель", " && !PNC_ASK && !_asked, requested", " && !_asked, requested"),
        ("просьба: не повторяем", "водитель", "  _askT = setTimeout(panicAsk, 10000);\n", ""),
        ("просьба: повторяем, только если отказали", "водитель", "  _askT = setTimeout(panicAsk, 10000);\n  if(PNC_SAY) return;                                // сперва — о самой шторе\n", "  if(PNC_SAY) return;\n  setTimeout(() => {}, 0);\n"),
        ("просьба: у повтора новый номер", "водитель", "body:{on:false, press, period:PNC_PID}}", "body:{on:false, press:pncId(), period:PNC_PID}}"),
        ("просьба: раньше слов о шторе", "водитель", "  if(PNC_SAY) return;                                // сперва — о самой шторе\n", ""),
        ("просьба: о шторе сказали, а о ней забыли", "водитель", "    panicAsk();                                      // просили, пока о шторе не знали\n", ""),
        ("просьба: ответили, а мы просим дальше", "водитель", "    clearTimeout(_askT); PNC_ASK = '';\n", ""),
        ("просьба: ответ на прошлую — за новую", "водитель", "    if(PNC_ASK !== press) return;                    // пока ответ ехал, попросили ещё раз\n", ""),
        ("просьба: ждёт в памяти телефона", "водитель", "  PNC_ASK = pncId();\n  pncSync();\n  panicAsk();\n}\n",
         "  PNC_ASK = pncId();\n  localStorage.setItem('ambar_ask', PNC_ASK);\n  pncSync();\n  panicAsk();\n}\nsetTimeout(() => { PNC_ASK = localStorage.getItem('ambar_ask') || ''; panicAsk(); }, 50);\n"),
        ("просьба: отвязанный просит дальше", "водитель", "catch(e){ if(isGone(e)){ clearTimeout(_askT); goneSet(); } }", "catch(e){ if(isGone(e)) goneSet(); }"),
        ("просьба: отвязку в ответе на неё не видно", "водитель", "catch(e){ if(isGone(e)){ clearTimeout(_askT); goneSet(); } }", "catch(e){}"),
        ("просьба: отвязанный держит название — просит", "водитель", "canHold: PANIC && !GONE && ", "canHold: (PANIC || GONE) && "),
        ("водитель: бывшему предлагают вход", "водитель", "canEnter: !GONE", "canEnter: true"),
        ("точка: горит, не дождавшись сервера", "водитель", "requested: _asked}", "requested: _asked || !!PNC_ASK}"),
        ("точка: на ответ не загорается", "водитель", "    pncDot(r.ask);\n  }catch", "  }catch"),
        ("точка: горит, что бы сервер ни ответил", "водитель", "    pncDot(r.ask);\n  }catch", "    pncDot(true);\n  }catch"),
        ("точка: не гаснет, когда оставили", "водитель", "    if(n === _dotN) pncDot(r.ask);                   // спрошено до просьбы — о ней не знает\n", ""),
        ("точка: гаснет от ответа, спрошенного до просьбы", "водитель", "    if(n === _dotN) pncDot(r.ask); ", "    pncDot(r.ask); "),
        ("точка: при открытии её нет", "водитель", "  if(PANIC){ panicWatch(); return; }", "  if(PANIC) return;"),
        ("водитель: сказали, а номер не забыли", "водитель", "    clearTimeout(_pncT); pncSay('');\n", "    clearTimeout(_pncT);\n"),
        ("водитель: отвязанный говорит дальше", "водитель", "catch(e){ if(isGone(e)){ clearTimeout(_pncT); goneSet(); } }", "catch(e){ if(isGone(e)) goneSet(); }"),
        ("водитель: отвязку в ответе о шторе не видно", "водитель", "catch(e){ if(isGone(e)){ clearTimeout(_pncT); goneSet(); } }", "catch(e){}"),
        ("водитель: отвязанному поднимает связь", "водитель", "  if(PANIC || GONE || CALL || !window.AmbarCall) return;", "  if(PANIC || CALL || !window.AmbarCall) return;"),
        ("водитель: отвязанному ставит вид звонка", "водитель", "if(CALLS || PANIC || GONE || !window", "if(CALLS || PANIC || !window"),
        ("водитель: связь — раньше, чем сервер сказал о шторе", "водитель", "  // Последнее слово за сервером: телефон могли", "  try{ callInit(); }catch(e){}\n  // Последнее слово за сервером: телефон могли"),
        ("водитель: дрожь входящего не гаснет", "водитель", "  CALL = CALLS = null;\n  callBuzz(false);\n", "  CALL = CALLS = null;\n"),
        ("водитель: дрожь под шторой заводится", "водитель", "  if(on === false || PANIC || GONE){ clearInterval", "  if(on === false){ clearInterval"),
        ("водитель: ответили — отдача мимо общей точки", "водитель", "    callBuzz(false);\n    _hap('medium');\n", "    callBuzz(false);\n    try{ tg.HapticFeedback.impactOccurred('medium'); }catch(e){}\n"),
        ("водитель: отвязали — звонки живут", "водитель", "  const on = PANIC || GONE;\n", "  const on = PANIC;\n"),
        ("star: приложению на айфоне — второе «закрыть»", "star", "if(связь && !IOS_APP) связь.quit();", "if(связь) (связь.quit || связь.close).call(связь);"),
        ("оператор: флаг шторы ждёт DOMContentLoaded", "оператор", "let PANIC = document.documentElement.classList.contains('hid-boot'), _pncTaps", "let PANIC = false, _pncTaps"),
        ("star: локатор остался открытым", "star", "  try{ whereClose(); }catch(e){}\n  try{ chatsClose(); }", "  try{ chatsClose(); }"),
        ("star: просьбы остались на экране", "star", "  try{ TTR.close(); }catch(e){}\n", ""),
        ("оператор: локатор остался открытым", "оператор", "    try{ whereClose(); }catch(e){}\n", ""),
        ("оператор: просьбы остались на экране", "оператор", "    try{ TTR.close(); }catch(e){}\n", ""),
        ("оператор: сигнал заказа звенит дальше", "оператор", "    try{ alarmStop(); }catch(e){}\n", ""),
        ("оператор: сбой сигнала не даёт игре встать", "оператор", "    try{ alarmStop(); }catch(e){}\n", "    alarmStop();\n"),
        ("оператор: сбой поддержки не даёт игре встать", "оператор", "    try{ supClose(); }catch(e){}\n", "    supClose();\n"),
        ("оператор: ответ сервера будит под шторой", "оператор", "  if(PANIC) return;              // спрятались, пока сервер отвечал\n", ""),
        ("оператор: поддержка осталась открытой", "оператор", "    try{ supClose(); }catch(e){}\n", ""),
        ("оператор: нижнее окно осталось открытым", "оператор", "'.ov.show,.sheet.show,.fd-ov.show'", "'.ov.show,.sheet.show'"),
    ]


def main():
    т = {имя: читать(путь) for имя, путь in ФАЙЛЫ.items()}
    print("── Скрытый режим: движок, STAR, оператор, водитель, айфон ────────")
    провалы, целая = прогон(т)
    if провалы or not целая:
        print(f"\nПРОВАЛЫ ({len(провалы)}): {провалы}")
        return 1
    if "--без-порч" in sys.argv:
        print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов (порчи не прогонялись)")
        return 0
    print("── Д. чуткость: нарочно испорченный код ──────────────────────────")
    ПОРЧИ = порчи(т)
    for имя, где, было, стало in ПОРЧИ:
        assert т[где].count(было) == 1 and было != стало, (имя, т[где].count(было))

    def порча(п):
        имя, где, было, стало = п
        return прогон({**т, где: т[где].replace(было, стало)}, True)

    with ThreadPoolExecutor(6) as ex:
        вышло = list(ex.map(порча, ПОРЧИ))
    не_пойманы = []
    for (имя, *_), (пр, целая) in zip(ПОРЧИ, вышло):
        поймана = bool(пр) and целая
        print(("  ok  " if поймана else "  FAIL") + f" {имя}: " + (f"пунктов {len(пр)} — «{пр[0]}»" if поймана else f"не поймана: {пр}"))
        if not поймана:
            не_пойманы.append(имя)
    if не_пойманы:
        print(f"\nНЕ ПОЙМАНЫ ({len(не_пойманы)}): {не_пойманы}")
        return 1
    print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов, порч {len(ПОРЧИ)}, все пойманы")
    return 0


if __name__ == "__main__":
    sys.exit(main())
