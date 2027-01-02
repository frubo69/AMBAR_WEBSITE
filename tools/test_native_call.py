# -*- coding: utf-8 -*-
"""Приложение STAR на айфоне, сторона страницы: звонит приложение, страница рисует и нажимает (31 дек 2026).

В приложении соединение с сервером, микрофон, камеру и системный экран звонка держит оно само. Странице даётся та же
поверхность, что и раньше, — класс NativeCall в конце vendor/ambar-call.js, — а за ней мост window.AmbarNative.
Здесь держится:

  А. Движок. Без моста — прежний браузерный, с мостом — родной. Каждое действие уходит приложению одним сообщением с
     теми словами, которые записаны в договоре; каждое событие меняет поля движка и доходит до экрана один раз. Свой
     отбой экран видит сразу, а тот же конец от приложения второй раз не показывается. Страница спала — снимок (sync)
     досылает ей только то, чего она не знает, и второй такой же снимок ничего не меняет. Браузерный движок берёт
     свежий пропуск к ретранслятору из любого сообщения, а не только при входе.
  Б. Экран. Куда идёт голос: список, подписи, значки, выбор; в браузере кнопки нет. Кадры камеры: место, скругление,
     какой сверху, свёрнутое окошко — над страницей; приложению — только когда место сменилось; тень на малом окошке
     вырезана и после перерисовки. Входящий своим окном не показывается, а ответ на системном экране открывает разговор.
  В. Страницы. STAR: связь сразу, «готова» — после подписки, уведомление открывает чат или звонки, под шторой связь
     закрыта и ничего не открывается, «Выйти» — только в приложении и только после вопроса. Страница пробы: приложение
     узнаёт человека при входе, при новой подписи и при выходе.
  Г. Чуткость: порчи всего перечисленного. Поймана — только провалом пункта, а не тем, что прогон упал.

Чего здесь нет: само приложение (его тесты — в ios/STARTests), вид и движение (стенд), настоящий разговор.

    python3 tools/test_native_call.py [--без-порч]
"""
import json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ФАЙЛЫ = {"движок": os.path.join("vendor", "ambar-call.js"), "связка": os.path.join("calls_ui", "adapter.js"),
         "стили": os.path.join("calls_ui", "host.css"), "сборщик": os.path.join("tools", "build_calls_ui.py"),
         "star": os.path.join("owner", "index.html"), "проба": os.path.join("team_online", "page.html"),
         "чаты": os.path.join("team_ui", "adapter.js")}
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


def _функция(src, имя):
    m = re.search(r"^(?:async )?function " + re.escape(имя) + r"\(", src, re.M)
    if not m:
        raise ValueError("нет функции " + имя)
    s = src[m.start():]
    первая = s.split("\n", 1)[0]
    return первая if первая.rstrip().endswith("}") else s[:s.index("\n}\n") + 2]


def _отрезок(src, начало, конец):
    i = src.index(начало)
    return src[i:src.index(конец, i)]


# ── А. движок ──────────────────────────────────────────────────────────
ДВИЖОК_JS = r"""
const vm = require('vm');
const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const out = {};
const сон = мс => new Promise(р => setTimeout(р, мс));

function мир(мост){
  const СОБЫТИЯ = [], УШЛО = [], уши = [];
  const ctx = {
    console, setTimeout, clearTimeout, setInterval: () => 0, clearInterval(){}, Promise, JSON, Date, Math, Object, Error,
    location: {origin: 'https://стенд', protocol: 'https:', host: 'стенд'}, URLSearchParams,
    navigator: {userAgent: 'x'}, crypto: {}, performance: {now: () => Date.now()},
    document: {hidden: false, addEventListener(){}, removeEventListener(){}, querySelector: () => null, createElement: () => ({}), body: {appendChild(){}}},
    addEventListener(){}, removeEventListener(){}, fetch: () => Promise.reject(Error('нет сети')),
  };
  if(мост) ctx.AmbarNative = Object.assign({v: 1, app: '1.0', caps: ['calls', 'video', 'haptic', 'notes', 'share', 'route'],
    send(тип, д){ УШЛО.push([тип, JSON.parse(JSON.stringify(д))]); }, on(f){ уши.push(f); }}, мост === true ? {} : мост);
  ctx.window = ctx; ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(D.src, ctx);
  const м = {ctx, СОБЫТИЯ, УШЛО, уши, C: ctx.AmbarCall};
  м.звать = o => (м.call = new ctx.AmbarCall(Object.assign({api: 'https://сервер/', initData: 'ПОДПИСЬ', as: 'Старший',
    on: (t, d) => СОБЫТИЯ.push([t, JSON.parse(JSON.stringify(d === undefined ? null : d))])}, o)));
  м.из = (t, d) => уши.forEach(f => f('call', {t, d}));
  м.с = () => { const a = СОБЫТИЯ.length, b = УШЛО.length; return () => ({экран: СОБЫТИЯ.slice(a), ушло: УШЛО.slice(b).map(x => x[1])}); };
  return м;
}
const имена = x => x.экран.map(y => y[0]);
const ЗВОНОК = {id: 'зв1', peer: 'Артём', dir: 'in', order: '', kind: 'drv', note: '', video: false};
const СНИМОК = д => Object.assign({me: 'star:1', kind: 'star', peer: '', roster: [{key: 'a'}], recent: [{id: 1}], ready: true, micOk: true, camPerm: true,
  call: null, cam: false, facing: 'user', muted: false, remoteCam: false, remoteMic: true, camOk: false, camGrant: false, quality: '',
  rejoin: false, safety: null, torch: 0, route: null}, д);

(async () => {
  // какой движок
  out['без моста'] = [!!мир(null).C.native, мир(null).C.name];
  out['мост без звонков'] = !!мир({caps: ['haptic']}).C.native;
  out['мост без версии'] = !!мир({v: 0}).C.native;
  out['с мостом'] = мир(true).C.native === true;
  if(!out['с мостом']){ console.log(JSON.stringify(out)); process.exit(0); }
  out['смайлы у обоих'] = [мир(null).C.EMOJI.length, мир(true).C.EMOJI.length];

  // браузерный: свежий пропуск из любого сообщения
  { const м = мир(null), c = м.звать(), б = [];
    const так = m => { try{ c._onMessage(m); }catch(e){} б.push(c.ice && c.ice[0] && c.ice[0].username); };
    так({t: 'ready', ice: [{username: 'первый'}], roster: [], recent: []});
    так({t: 'roster', roster: []});
    так({t: 'ring', call: 'x', from: 'a', ice: [{username: 'второй'}]});
    так({t: 'cancel', call: 'x', ice: []});
    out['пропуск'] = б; }

  // и новый — посреди долгого разговора, пока связь жива
  { const м = мир(null), c = м.звать(), ходы = [], часы = []; let ответ = () => Promise.resolve({json: async () => ({ice: [{username: 'третий'}]})});
    м.ctx.fetch = u => { ходы.push(u); return ответ(); }; м.ctx.setInterval = f => { часы.push(f); return 1; };
    const pc = {конф: [], setConfiguration(x){ this.конф.push(x.iceServers[0].username); }, getStats: () => Promise.reject(Error('нет'))};
    c._onMessage({t: 'roster', roster: [], ice: [{username: 'второй'}]}); c.pc = pc; c._watchQuality();
    часы[0](); await сон(5); const рано = ходы.length;
    c._iceAt -= 9 * 60000; ответ = () => Promise.reject(Error('нет связи')); часы[0](); await сон(5); const сбой = [ходы.length, c.ice[0].username, pc.конф.length];
    часы[0](); await сон(5); const подряд = ходы.length;
    c._iceTry -= 60000; ответ = () => Promise.resolve({json: async () => ({ice: []})}); часы[0](); await сон(5); const пусто = c.ice[0] ? c.ice[0].username : 'пусто';
    c._iceTry -= 60000; ответ = () => Promise.resolve({json: async () => ({ice: [{username: 'третий'}]})}); часы[0](); await сон(5);
    const взял = [ходы.slice(-1)[0], c.ice[0] ? c.ice[0].username : 'пусто', pc.конф]; c._iceTry -= 60000; часы[0](); await сон(5);
    out['пропуск посреди разговора'] = {рано, сбой, подряд, пусто, взял, потом: ходы.length}; c.pc = null; }

  // родной: что уходит приложению
  { const м = мир(true), c = м.звать(); let ч;
    out['при создании'] = [м.УШЛО.length, c.native, c.api, c.initData, c.as, c.ws, c.isPhone()];
    ч = м.с(); c.connect(); out['connect'] = ч().ушло;
    ч = м.с(); c.sync(); out['sync'] = ч().ушло;
    ч = м.с(); c.dial('чел:7', 'ORD', 1); out['dial'] = ч().ушло;
    ч = м.с(); c.accept(); out['ответ без звонка'] = ч().ушло;
    ч = м.с(); c.hangup(); c.reject('Занят'); out['отбой без звонка'] = [ч().ушло, ч().экран];
    м.из('ring', ЗВОНОК);
    ч = м.с(); c.accept(); out['accept'] = ч().ушло;
    ч = м.с(); out['mute'] = [c.mute(true), c.muted(), c.mute(0), c.muted(), ч().ушло];
    ч = м.с(); c.allowCam(1, 1); c.allowCam(false); out['allowCam'] = ч().ушло;
    ч = м.с(); c.setRoute('bt'); c.setRoute(); out['setRoute'] = ч().ушло;
    ч = м.с(); c.torchLevel(.4); c.torchLevel(7); c.torchLevel(-1); c.torchLevel('x'); out['torchLevel'] = ч().ушло;
    ч = м.с(); c.layout({peer: null, local: null, top: 'local'}); out['layout'] = ч().ушло;
    ч = м.с(); c.warmMic(); out['warm'] = ч().ушло; }

  // события: поля движка и экран
  { const м = мир(true), c = м.звать(); let ч;
    ч = м.с(); м.из('ready', {me: 'star:1', kind: 'star', roster: [{key: 'a'}], recent: [{id: 1}], peer: 'b'});
    out['ready'] = [c.ws.readyState, c.me, c.kind, c.roster.length, c.recent.length, c.defaultTarget, имена(ч())];
    ч = м.с(); c.dial(); out['набор без имени — собеседнику по умолчанию'] = ч().ушло;
    м.из('roster', {roster: [1, 2, 3]}); м.из('recent', {recent: []}); out['списки'] = [c.roster.length, c.recent.length];
    м.из('offline', {}); out['offline'] = c.ws.readyState;
    м.из('ready', {}); м.из('denied', {code: 'gone'}); out['denied'] = c.ws.readyState;
    м.из('ready', {roster: [{key: 'a'}]});
    ч = м.с(); м.из('calling', Object.assign({}, ЗВОНОК, {dir: 'out', video: true})); out['calling'] = [c.call.id, c.video, c.talking, имена(ч())];
    ч = м.с(); м.из('talking', {id: 'зв1', since: 111}); м.из('talking', {id: 'зв1', since: 222});
    out['talking один раз'] = [имена(ч()), c.call.since, c.call.peer, c.talking];
    м.из('mic', {}); out['mic'] = [c.micGranted(), c.micLive()];
    м.из('mic', {ok: false, why: 'interrupted'}); const помеха = c.micGranted(); м.из('nomic', {why: 'NotReadableError'}); out['помеха микрофону — не отказ'] = помеха && c.micGranted();
    м.из('nomic', {why: 'NotAllowedError'}); out['nomic'] = c.micGranted();
    м.из('camallow', {on: true}); out['camallow'] = [c.camAllowed(), c.canGrantCam()];
    м.из('camallow', {on: false, own: true}); м.из('camallow', {on: false, need: true}); м.из('camallow', {denied: true}); out['чужое слово о камере — не моё разрешение'] = c.camAllowed();
    м.из('camallow', {on: true, grant: true}); out['могу разрешать'] = c.canGrantCam();
    м.из('cam', {on: true, facing: 'environment'}); out['cam'] = [c.camLive(), c.camGranted(), c.facing, c.torchOk(), c.torchTrack(), c.video];
    м.из('cam', {on: true, facing: 'user'}); out['у передней вспышки нет'] = c.torchOk();
    м.из('safety', {emoji: ['а', 'б']}); м.из('quality', {quality: 'good'}); out['сверка и связь'] = [c.safety, c.quality];
    ч = м.с(); м.из('levels', {me: .25, peer: .5}); out['levels'] = [await c.levels(), ч().экран.length];
    c._lv.at -= 5000; out['levels устарели'] = await c.levels();
    ч = м.с(); м.из('muted', {on: true}); out['muted'] = [c.muted(), имена(ч())];
    м.из('route', {id: 'receiver', list: [{id: 'receiver'}]}); const один = c.canRoute();
    м.из('route', {id: 'speaker', list: [{id: 'receiver'}, {id: 'speaker'}]}); out['route'] = [один, c.canRoute(), c.route.id];
    ч = м.с(); м.из('failed', {why: 'busy', keep: true}); out['«занят» о своём наборе звонок не трогает'] = [!!c.call, имена(ч())];
    ч = м.с(); м.из('ended', {id: 'зв1', why: 'hangup', say: ''});
    out['ended'] = [c.call, c.talking, c.video, c.safety, c.quality, c.camLive(), c.muted(), имена(ч())];
    м.из('ring', ЗВОНОК); м.из('failed', {why: 'drop'}); out['failed'] = c.call;
    ч = м.с(); м.уши.forEach(f => { f('open', {room: 1}); f('call', null); f('call', {}); }); out['чужие сообщения'] = ч().экран.length; }

  // свой отбой: экран — сразу, тот же конец второй раз не нужен, чужой — нужен
  for(const [имя, как] of [['hangup', c => c.hangup()], ['reject', c => c.reject('Занят')]]){
    const м = мир(true), c = м.звать(); м.из('ring', ЗВОНОК);
    let ч = м.с(); как(c); const сразу = ч(); ч = м.с(); м.из('ended', {id: 'зв1', why: 'hangup'}); const потом = имена(ч());
    м.из('ring', Object.assign({}, ЗВОНОК, {id: 'зв2'})); ч = м.с(); м.из('ended', {id: 'зв2', why: 'cancel'});
    const безИмени = мир(true), к = безИмени.звать(); безИмени.из('ring', ЗВОНОК); как(к); безИмени.из('ring', Object.assign({}, ЗВОНОК, {id: 'зв3'}));
    const ч3 = безИмени.с(); безИмени.из('ended', {why: 'cancel'}); out['следующий звонок без номера в конце: ' + имя] = имена(ч3());
    out['свой отбой: ' + имя] = [сразу.ушло, сразу.экран, потом, имена(ч()), c.call];
  }
  { const м = мир(true), c = м.звать(); м.из('ring', ЗВОНОК); c.hangup(); let ч = м.с();
    м.из('ended', {id: 'другой', why: 'cancel'}); out['после своего отбоя чужой конец доходит'] = имена(ч()); }
  { const м = мир(true), c = м.звать(); м.из('ready', {}); м.из('ring', ЗВОНОК); let ч = м.с(); c.close();
    out['close'] = [ч().ушло, имена(ч()), c.ws, c.call]; ч = м.с(); c.close(); out['close без звонка'] = [ч().ушло, имена(ч())]; }

  // обещания
  { const м = мир(true), c = м.звать(), жди = async п => { let r = 'висит'; п.then(() => r = 'да', e => r = 'нет: ' + e.message); await сон(5); return () => r; };
    let r = await жди(c.warmMic()); const а = r(); м.из('mic', {}); await сон(5); const б = r();
    r = await жди(c.warmMic()); м.из('nomic', {why: 'NotAllowedError'}); await сон(5); out['микрофон заранее'] = [а, б, r()];
    м.из('ring', ЗВОНОК); м.из('talking', {id: 'зв1'});
    let ч = м.с(); r = await жди(c.camera(true)); out['камера без разрешения'] = [r(), ч().ушло, ч().экран];
    ч = м.с(); c.camera(false); out['выключить и без разрешения'] = ч().ушло; м.из('cam', {on: false});
    м.из('camallow', {on: true}); ч = м.с(); r = await жди(c.camera(true)); const в = r(); м.из('cam', {on: true, facing: 'user'}); await сон(5);
    out['камера'] = [ч().ушло, в, r()];
    ч = м.с(); r = await жди(c.camera(false)); out['камеру выключить можно всегда'] = ч().ушло;
    ч = м.с(); r = await жди(c.flip()); const г = r(); м.из('cam', {on: true, facing: 'environment'}); await сон(5); out['поворот'] = [ч().ушло, г, r()];
    out['вспышка'] = [await c.torch(true), await c.torch(false)]; м.из('cam', {on: true, facing: 'user'});
    out['вспышки нет'] = await c.torch(true).catch(() => 'отказ');
    out['ожиданий не осталось'] = c._waits.filter(w => w.names[0] !== 'cam').length; }

  // снимок
  { const м = мир(true), c = м.звать(); let ч = м.с();
    м.из('sync', СНИМОК({route: {id: 'receiver', list: [{id: 'receiver'}, {id: 'speaker'}]}}));
    out['снимок без звонка'] = [имена(ч()), c.ws.readyState, c.me, c.micGranted(), c.camGranted(), c.canRoute()];
    const ЖИВ = д => СНИМОК({call: Object.assign({state: 'talking', since: 777}, ЗВОНОК, д)});
    ч = м.с(); м.из('sync', Object.assign(ЖИВ({}), {muted: true, camOk: true, camGrant: true, quality: 'mid', safety: ['а'], cam: true, facing: 'environment', remoteCam: true, remoteMic: false}));
    const x = ч(); out['разбудили посреди разговора'] = [имена(x), ((x.экран.find(y => y[0] === 'talking') || [])[1] || {}).since,
      c.muted(), c.camAllowed(), c.canGrantCam(), c.quality, c.camLive(), c.facing, c.video, x.экран.filter(y => y[0] === 'remotemic').map(y => y[1])];
    ч = м.с(); м.из('sync', Object.assign(ЖИВ({}), {muted: true, camOk: true, camGrant: true, quality: 'mid', safety: ['а'], cam: true, facing: 'environment', remoteCam: true, remoteMic: false}));
    out['второй такой же снимок'] = имена(ч()).filter(n => ['ring', 'calling', 'talking', 'ended', 'remotecam', 'remotemic'].includes(n));
    ч = м.с(); м.из('sync', СНИМОК()); out['спала, звонок кончился'] = [имена(ч()), (ч().экран.find(y => y[0] === 'ended') || [])[1], c.call];
    м.из('ring', ЗВОНОК); ч = м.с(); м.из('sync', СНИМОК()); out['спала, входящий отменили'] = (ч().экран.find(y => y[0] === 'ended') || [])[1];
    ч = м.с(); м.из('sync', СНИМОК({call: Object.assign({}, ЗВОНОК, {id: 'н', state: 'ring', since: 0})})); out['спала, звонят'] = имена(ч());
    ч = м.с(); м.из('sync', СНИМОК({call: Object.assign({}, ЗВОНОК, {id: 'н2', dir: 'out', state: 'calling', since: 0})})); out['другой звонок'] = имена(ч());
    c.hangup(); ч = м.с(); м.из('sync', СНИМОК({call: Object.assign({}, ЗВОНОК, {id: 'н2', dir: 'out', state: 'calling', since: 0})}));
    out['снимок до своего отбоя звонок не воскрешает'] = [имена(ч()).filter(n => n === 'calling'), c.call];
    м.из('sync', СНИМОК()); ч = м.с(); м.из('ended', {why: 'cancel'}); out['после пустого снимка концы снова доходят'] = имена(ч());
    ч = м.с(); м.из('sync', СНИМОК({ready: false})); const оф = имена(ч()); ч = м.с(); м.из('sync', СНИМОК({ready: false})); out['снимок без связи'] = [оф, имена(ч()), c.ws.readyState]; }
  console.log(JSON.stringify(out, (k, v) => v === undefined ? null : v));
  process.exit(0);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""


def _node(js, данные):
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "t.js")
        with open(f, "w", encoding="utf-8") as h:
            h.write(js)
        r = subprocess.run(["node", f], input=json.dumps(данные), capture_output=True, text=True, timeout=60)
    if r.returncode:
        return None, r.stderr[-700:]
    return json.loads(r.stdout), ""


def движок(eq, o):
    п = "А "
    eq(п + "без моста — браузерный движок", o["без моста"], [False, "AmbarCall"])
    eq(п + "мост без звонков или без версии — браузерный", (o["мост без звонков"], o["мост без версии"]), (False, False))
    eq(п + "с мостом — родной", o["с мостом"], True)
    if not o["с мостом"]:
        return
    eq(п + "набор смайлов сверки один", o["смайлы у обоих"][0] == o["смайлы у обоих"][1] > 0, True)
    eq(п + "браузерный: пропуск к ретранслятору — из последнего сообщения, где он есть", o["пропуск"],
       ["первый", "первый", "второй", "второй"])
    eq(п + "браузерный: на девятой минуте разговора пропуск новый; сбой и пустой ответ прежнего не портят", o["пропуск посреди разговора"],
       {"рано": 0, "сбой": [1, "второй", 0], "подряд": 1, "пусто": "второй",
        "взял": ["https://сервер/api/call/ice", "третий", ["третий"]], "потом": 3})
    eq(п + "при создании ничего не уходит; адрес, подпись и имя — на месте", o["при создании"],
       [0, True, "https://сервер", "ПОДПИСЬ", "Старший", None, True])
    eq(п + "связь — с именем старшего", o["connect"], [{"as": "Старший", "op": "connect"}])
    eq(п + "снимок по просьбе", o["sync"], [{"op": "sync"}])
    eq(п + "набор: кому, заказ, с видео", o["dial"], [{"to": "чел:7", "order": "ORD", "video": True, "op": "dial"}])
    eq(п + "набор без имени — собеседнику по умолчанию", o["набор без имени — собеседнику по умолчанию"],
       [{"to": "b", "order": "", "video": False, "op": "dial"}])
    eq(п + "ответ и отбой без звонка никуда не уходят", (o["ответ без звонка"], o["отбой без звонка"]), ([], [[], []]))
    eq(п + "ответ", o["accept"], [{"op": "accept"}])
    eq(п + "микрофон: слово движка — то, что просили", o["mute"],
       [True, True, False, False, [{"on": True, "op": "mute"}, {"on": False, "op": "mute"}]])
    eq(п + "камера собеседника: разрешить и включить", o["allowCam"],
       [{"on": True, "force": True, "op": "allowCam"}, {"on": False, "force": False, "op": "allowCam"}])
    eq(п + "куда идёт голос: устройство или системный список", o["setRoute"], [{"id": "bt", "op": "route"}, {"op": "route"}])
    eq(п + "яркость вспышки — от нуля до единицы", o["torchLevel"],
       [{"level": .4, "op": "torch"}, {"level": 1, "op": "torch"}, {"level": 0, "op": "torch"}, {"level": 0, "op": "torch"}])
    eq(п + "места кадров", o["layout"], [{"peer": None, "local": None, "top": "local", "op": "layout"}])
    eq(п + "микрофон заранее", o["warm"], [{"op": "warm"}])

    eq(п + "ready: связь, кто я, люди, журнал — и экран один раз", o["ready"], [1, "star:1", "star", 1, 1, "b", ["ready"]])
    eq(п + "люди и журнал обновляются", o["списки"], [3, 0])
    eq(п + "связь пропала или закрыта", (o["offline"], o["denied"]), (3, 3))
    eq(п + "calling: звонок и видео", o["calling"], ["зв1", True, False, ["calling"]])
    eq(п + "talking доходит один раз, собеседник прежний, время — от ответа", o["talking один раз"], [["talking"], 222, "Артём", True])
    eq(п + "микрофон разрешён", o["mic"], [True, True])
    eq(п + "помеха микрофону — не отказ, а отказ — отказ", (o["помеха микрофону — не отказ"], o["nomic"]), (True, False))
    eq(п + "камеру разрешили", o["camallow"], [True, False])
    eq(п + "ответ на своё разрешение чужому моим не считается", o["чужое слово о камере — не моё разрешение"], True)
    eq(п + "могу разрешать камеру", o["могу разрешать"], True)
    eq(п + "своя камера: горит, разрешена, основная, со вспышкой", o["cam"], [True, True, "environment", True, None, True])
    eq(п + "у передней камеры вспышки нет", o["у передней вспышки нет"], False)
    eq(п + "смайлы сверки и качество связи", o["сверка и связь"], [["а", "б"], "good"])
    eq(п + "громкость спрашивает экран, событием она не идёт", o["levels"], [{"me": .25, "peer": .5}, 0])
    eq(п + "старая громкость — тишина", o["levels устарели"], {"me": 0, "peer": 0})
    eq(п + "микрофон выключили на системном экране — экран знает", o["muted"], [True, ["muted"]])
    eq(п + "одно устройство — выбирать не из чего", o["route"], [False, True, "speaker"])
    eq(п + "«занят» о своём наборе звонок не трогает", o["«занят» о своём наборе звонок не трогает"], [True, ["failed"]])
    eq(п + "конец звонка убирает всё, что было в нём", o["ended"], [None, False, False, None, "", False, False, ["ended"]])
    eq(п + "сорвался — звонка нет", o["failed"], None)
    eq(п + "сообщения не о звонке экран не трогают", o["чужие сообщения"], 0)

    eq(п + "свой отбой: экран — сразу, тот же конец — не второй раз, следующий — доходит", o["свой отбой: hangup"],
       [[{"op": "hangup"}], [["ended", {"why": "hangup", "say": ""}]], [], ["ended"], None])
    eq(п + "отклонил со словом: слово доходит, экран — сразу", o["свой отбой: reject"],
       [[{"say": "Занят", "op": "reject"}], [["ended", {"why": "declined", "say": ""}]], [], ["ended"], None])
    eq(п + "конец следующего звонка доходит и без его номера",
       (o["следующий звонок без номера в конце: hangup"], o["следующий звонок без номера в конце: reject"]), (["ended"], ["ended"]))
    eq(п + "после своего отбоя конец другого звонка доходит", o["после своего отбоя чужой конец доходит"], ["ended"])
    eq(п + "закрыть связь: приложению сказано, звонок на экране кончился", o["close"], [[{"op": "close"}], ["ended"], None, None])
    eq(п + "закрыть связь без звонка: экрану нечего показывать", o["close без звонка"], [[{"op": "close"}], []])

    eq(п + "микрофон заранее: ждём окно системы, разрешили — да, нет — нет", o["микрофон заранее"],
       ["висит", "да", "нет: NotAllowedError"])
    eq(п + "камера без разрешения: приложению ничего, экрану — что нужно разрешение", o["камера без разрешения"],
       ["да", [], [["camallow", {"on": False, "need": True}]]])
    eq(п + "камера: ждём, пока загорится", o["камера"], [[{"on": True, "op": "camera"}], "висит", "да"])
    eq(п + "камеру выключить можно всегда", (o["камеру выключить можно всегда"], o["выключить и без разрешения"]),
       ([{"on": False, "op": "camera"}], [{"on": False, "op": "camera"}]))
    eq(п + "поворот: ждём другую камеру", o["поворот"], [[{"op": "flip"}], "висит", "да"])
    eq(п + "вспышка у основной — слушается, у передней — отказ", (o["вспышка"], o["вспышки нет"]), ([True, False], "отказ"))
    eq(п + "дождались — ожиданий не осталось", o["ожиданий не осталось"], 0)

    eq(п + "снимок без звонка: связь, люди, журнал, разрешения, устройства", o["снимок без звонка"],
       [["ready"], 1, "star:1", True, True, True])
    eq(п + "разбудили посреди разговора: экран узнаёт всё, время — от ответа", o["разбудили посреди разговора"],
       [["ready", "ring", "talking", "camallow", "muted", "cam", "remotecam", "remotemic", "quality", "rejoining", "safety", "route"], 777,
        True, True, True, "mid", True, "environment", True, [{"on": False}]])
    eq(п + "второй такой же снимок ничего не начинает заново", o["второй такой же снимок"], [])
    eq(п + "пока спала, разговор кончился", o["спала, звонок кончился"], [["ready", "ended"], {"why": "end", "say": ""}, None])
    eq(п + "пока спала, входящий отменили", o["спала, входящий отменили"], {"why": "cancel", "say": ""})
    eq(п + "пока спала, позвонили", o["спала, звонят"], ["ready", "ring"])
    eq(п + "вместо одного звонка — другой", o["другой звонок"], ["ready", "ended", "calling"])
    eq(п + "снимок, снятый до своего отбоя, звонок не воскрешает", o["снимок до своего отбоя звонок не воскрешает"], [[], None])
    eq(п + "после пустого снимка концы снова доходят", o["после пустого снимка концы снова доходят"], ["ended"])
    eq(п + "снимок без связи: экран узнаёт один раз", o["снимок без связи"], [["offline"], [], 3])


# ── Б. экран ───────────────────────────────────────────────────────────
ЭКРАН_JS = r"""
const vm = require('vm');
const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const out = {};
const ГОЛОС = {receiver: {id: 'r', name: 'iPhone', kind: 'receiver'}, speaker: {id: 's', name: 'Speaker', kind: 'speaker'},
  pods: {id: 'b', name: 'AirPods', kind: 'bluetooth'}, car: {id: 'c', name: 'Машина', kind: 'car'}, wire: {id: 'w', name: '', kind: 'wired'}};

function мир(родной, call){
  const LOG = [], эл = {}, стиль = {}, кадры = [];
  const cls = н => { const s = new Set(н || []); return {toggle(x, on){ on ? s.add(x) : s.delete(x); }, contains: x => s.has(x), add(x){ s.add(x); }, has: () => [...s].sort()}; };
  const ctx = {
    console, JSON, Math, String, Array, Object, Date, Promise, performance: {now: () => 1e6},
    window: {AmbarCall: родной ? {native: true} : {}},
    root: {classList: cls(), querySelector: q => эл[q] || null},
    box: {querySelector: q => эл[q] || null},
    $: q => эл[q] || null,
    getComputedStyle: e => ({borderTopLeftRadius: e.css || '0px'}),
    cancelAnimationFrame(){}, requestAnimationFrame(f){ кадры.push(f); return кадры.length; },
    document: {documentElement: {classList: cls()}, head: {appendChild(e){ стиль.css = e.textContent; }}, getElementById: () => null, createElement: () => ({})},
    ДВИЖОК: {setRoute(id){ LOG.push(['setRoute', id]); }, layout(d){ LOG.push(['layout', JSON.parse(JSON.stringify(d))]); }, call: null},
    ВИДЕО: false,
  };
  for(const f of ['renderCall', 'updateOutputButton', 'collapseOutputs', 'glideControl', 'beginCall', 'openPanel', 'renderBase', 'syncCall', 'connectControls',
                  'factsFromEngine', 'tickOn', 'animate', 'rememberDialControls', 'expandOutputs', 'pickOutput', 'renderCall', 'autoOff', 'autoOn', 'reconcile', 'haptic', 'notify', 'remember'])
    ctx[f] = (...a) => { LOG.push([f, ...a.filter(x => typeof x !== 'object' || x === null)]); if(f === 'beginCall') vm.runInContext("call={id:'вид',peer:null,dir:" + JSON.stringify(a[1]) + ",phase:'start'}", ctx); };
  vm.createContext(ctx);
  vm.runInContext(`
    let call=${JSON.stringify(Object.assign({id: 'x', phase: 'live', cam: false, remote: false, mini: false, back: false}, call))};
    let headset=false,routeName='Телефон',E={},ringStart=0;
    const engine=()=>ДВИЖОК,engineCall=()=>ДВИЖОК.call,videoOn=()=>ВИДЕО,live=()=>call.phase==='live';
    const PERSON={};const personByName=(n,k)=>({name:n,allowed:n==='Свой',role:''});
    ` + D.куски, ctx);
  const в = js => vm.runInContext(js, ctx);
  return {ctx, LOG, эл, стиль, кадры, в, с(){ const n = LOG.length; return () => LOG.slice(n); }};
}

// куда идёт голос
{ const м = мир(true); let ч;
  const с = () => м.в('[outputs.map(o=>o.key),headset,routeName,routeButtonLabel(),routeI()]');
  out['пока устройств нет'] = с();
  м.в('syncRoute({id:"r",list:[' + JSON.stringify(ГОЛОС.receiver) + ']})'); out['одно устройство'] = с();
  ч = м.с(); м.в('syncRoute(' + JSON.stringify({id: 'r', list: [ГОЛОС.receiver, ГОЛОС.speaker]}) + ')'); out['телефон и динамик'] = [...с(), ч()];
  м.эл['.deck [data-a=route]'] = {};
  ч = м.с(); м.в('syncRoute(' + JSON.stringify({id: 's', list: [ГОЛОС.receiver, ГОЛОС.speaker]}) + ')'); out['громкая'] = [...с(), ч()];
  ч = м.с(); м.в('syncRoute(' + JSON.stringify({id: 's', list: [ГОЛОС.receiver, ГОЛОС.speaker]}) + ')'); out['то же самое — ничего не рисуем'] = ч();
  ч = м.с(); м.в('syncRoute(' + JSON.stringify({id: 'b', list: [ГОЛОС.receiver, ГОЛОС.speaker, ГОЛОС.pods, ГОЛОС.car, ГОЛОС.wire]}) + ')');
  out['наушники'] = [...с(), м.в('routeChoices()'), ч()];
  м.эл['.deck.routing'] = {};
  ч = м.с(); м.в('syncRoute(' + JSON.stringify({id: 'c', list: [ГОЛОС.receiver, ГОЛОС.speaker, ГОЛОС.pods, ГОЛОС.car]}) + ')'); out['сменили, пока открыт список'] = [м.в('routeI()'), ч()];
  ч = м.с(); м.в('engineRoute("Динамик");engineRoute("нет такого")'); out['выбор'] = [м.в('routeName'), ч()];
  м.в('syncRoute(' + JSON.stringify({id: 'w', list: [ГОЛОС.receiver, ГОЛОС.wire]}) + ')'); out['без имени'] = [м.в('routeChoices()'), м.в('routeButtonLabel()')];
  м.в('call.mini=true'); ч = м.с(); м.в('syncRoute(' + JSON.stringify({id: 'r', list: [ГОЛОС.receiver, ГОЛОС.speaker]}) + ')'); out['свёрнутый звонок не перерисовываем'] = ч();
  м.в('syncRoute(null)'); out['пустое слово об устройствах'] = с(); }

// кнопка: нажатие
{ const м = мир(true); м.в('var нажать=(a,x,el)=>{switch(a){' + D.кнопка + '}}'); let ч;
  м.в('syncRoute(' + JSON.stringify({id: 'r', list: [ГОЛОС.receiver, ГОЛОС.speaker]}) + ')');
  ч = м.с(); м.в('нажать("route")'); const а = ч(); ч = м.с(); м.в('нажать("route")'); out['кнопка без наушников'] = [а, ч()];
  м.в('syncRoute(' + JSON.stringify({id: 'b', list: [ГОЛОС.receiver, ГОЛОС.speaker, ГОЛОС.pods]}) + ')');
  ч = м.с(); м.в('нажать("route")'); const б = ч(); м.эл['.deck.routing'] = {}; ч = м.с(); м.в('нажать("route")'); const в = ч(); ч = м.с(); м.в('нажать("choose","d0")'); out['кнопка с наушниками'] = [б, в, ч()]; }

// кадры
const рама = (x, y, w, h, вид, css, ow) => { const el = {css: '0px', offsetWidth: ow || w, getBoundingClientRect: () => ({left: x, top: y, width: w, height: h})};
  const край = вид && {css, matches: q => q === '.' + вид}; el.closest = () => край || null; return el; };
{ const м = мир(true, {cam: true, remote: true}); м.ctx.ВИДЕО = true; let ч;
  const тень = {style: {}, getBoundingClientRect: () => ({left: 0, top: 0, width: 440, height: 956})};
  м.эл['.shade'] = тень;
  м.эл['.stream[data-camera="peer"]'] = рама(0, 0, 440, 956); м.эл['.stream[data-camera="local"]'] = рама(305.61, 147.04, 114, 152, 'floatpip', '21px');
  ч = м.с(); м.в('paneSync()'); out['кадры: собеседник во весь экран, своя камера — в окошке'] = ч();
  out['страница прозрачна'] = [м.ctx.root.classList.has(), м.ctx.document.documentElement.classList.has(), м.кадры.length]; out['тень вырезана'] = тень.style.clipPath;
  ч = м.с(); м.в('paneSync()'); out['место не менялось — приложению ничего'] = ч();
  const новая = {style: {}, getBoundingClientRect: тень.getBoundingClientRect}; м.эл['.shade'] = новая; ч = м.с(); м.в('paneSync()'); out['тень перерисовали — вырез на месте'] = [новая.style.clipPath === тень.style.clipPath, ч()];
  м.эл['.stream[data-camera="local"]'] = рама(20, 600, 114, 152, 'floatpip', '21px'); ч = м.с(); м.в('paneSync()'); out['окошко унесли'] = ч().map(x => [x[0], x[1].local.x, x[1].local.y]);
  м.эл['.stream[data-camera="peer"]'] = рама(305, 147, 114, 152, 'floatpip', '21px'); м.эл['.stream[data-camera="local"]'] = рама(0, 0, 440, 956); м.в('call.back=true');
  ч = м.с(); м.в('paneSync()'); out['поменяли местами, камера основная'] = ч().map(x => [x[1].top, x[1].local.mirror, x[1].peer.r]);
  м.эл['.stream[data-camera="local"]'] = null; м.эл['.stream[data-camera="peer"]'] = рама(290, 680, 128, 170, 'tinyvideo', '16.7%', 256); м.в('call.mini=true'); ч = м.с(); м.в('paneSync()');
  out['свернули: окошко над страницей'] = [ч().map(x => [x[1].peer, x[1].local]), м.ctx.root.classList.has(), м.ctx.document.documentElement.classList.has(), новая.style.clipPath];
  м.эл['.stream[data-camera="peer"]'] = рама(290, 680, 128, 170, 'tinyvideo', '40px', 256); ч = м.с(); м.в('paneSync()'); out['скругление — по размеру на экране'] = ч().map(x => x[1].peer.r);
  м.в('call.remote=false'); ч = м.с(); м.в('paneSync()'); out['он выключил камеру'] = ч().map(x => x[1].peer);
  м.эл['.stream[data-camera="peer"]'] = рама(0, 0, 1, 1); м.в('call.remote=true;call.mini=false'); ч = м.с(); м.в('paneSync()'); out['кадр ещё не встал'] = ч();
  м.ctx.ВИДЕО = false; const n = м.кадры.length; ч = м.с(); м.в('paneSync()'); out['видео кончилось'] = [ч(), м.ctx.root.classList.has(), м.ctx.document.documentElement.classList.has(), м.кадры.length - n]; }
{ const м = мир(false, {cam: true, remote: true}); м.ctx.ВИДЕО = true; м.эл['.stream[data-camera="peer"]'] = рама(0, 0, 440, 956); const ч = м.с(); м.в('paneSync()');
  out['в браузере кадры остаются на странице'] = [ч(), м.ctx.root.classList.has(), м.стиль.css === undefined]; }
out['под видео страницы не видно'] = мир(true).стиль.css;

// входящий и ответ
{ const г = (родной, call, ec, что) => { const м = мир(родной, call); м.ctx.ДВИЖОК.call = ec; const ч = м.с(); м.в(что); return [ч().map(x => x.slice(0, 3)), м.в('call.phase'), м.в('call.connectedAt')]; };
  const НЕТ = {id: '', phase: 'idle'}, EC = {id: 'з', peer: 'Свой', dir: 'in', video: true, since: 12345};
  out['входящий в приложении своим окном не показываем'] = г(true, НЕТ, EC, "onRing({peer:'Свой',kind:'op'})")[0];
  out['входящий в браузере'] = г(false, НЕТ, EC, "onRing({peer:'Свой',kind:'op'})")[0].slice(0, 1);
  out['ответили на системном экране'] = г(true, НЕТ, EC, 'onTalking()');
  out['в браузере разговор без звонка не начинается'] = г(false, НЕТ, EC, 'onTalking()')[0];
  const о = г(true, {id: 'x', dir: 'out', phase: 'dial'}, {id: 'з', since: 0}, 'onTalking()'); out['сами набрали — ответили'] = [о[0].map(x => x[0]), о[1], о[2] > 1e12];
  out['кто звонит, если его нет в списке'] = мир(true).в("[callerOf({peer:'Гость',kind:'drv'}).role,callerOf({peer:'Гость',kind:'dev'}).tablet,callerOf({peer:'Свой',kind:'drv'}).role]"); }

// вспышка
{ const м = мир(true); const сл = []; м.ctx.ДВИЖОК.torchOk = () => м.ctx.ВСП; м.ctx.ДВИЖОК.torchLevel = x => сл.push(x); м.ctx.ВСП = true; м.ctx.notify = t => сл.push(t); м.ctx.hooks = {torch: () => сл.push('страница')};
  м.в(D.вспышка); const r = м.в('[engineTorch(40.2),engineTorch(40.4),engineTorch(100),engineTorch(0)]'); м.ctx.ВСП = false; сл.push('—'); r.push(м.в('engineTorch(50)')); out['вспышка: сто ступеней, одно слово на ступень'] = [r, сл]; }
console.log(JSON.stringify(out));
"""


def экран(eq, o):
    п = "Б "
    eq(п + "устройств нет или одно — кнопки нет", (o["пока устройств нет"][:3], o["одно устройство"][:3]),
       ([[], False, "Телефон"], [[], False, "Телефон"]))
    eq(п + "телефон и динамик: кнопка появляется, перерисовка одна", o["телефон и динамик"],
       [["Телефон", "Динамик"], False, "Телефон", "Включить громкую связь", "Volume2", [["renderCall"]]])
    eq(п + "громкая: кнопка меняется на месте", o["громкая"],
       [["Телефон", "Динамик"], False, "Динамик", "Выключить громкую связь", "Loudspeaker", [["updateOutputButton"], ["glideControl", "route"]]])
    eq(п + "то же самое — ничего не рисуем", o["то же самое — ничего не рисуем"], [])
    eq(п + "наушники: не больше четырёх, у каждого имя и значок", o["наушники"],
       [["Телефон", "Динамик", "d0", "d1"], True, "d0", "Выбрать устройство · AirPods", "Pods",
        [["Телефон", "iPhone", "Earpiece"], ["Динамик", "Динамик", "Volume2"], ["d0", "AirPods", "Pods"], ["d1", "Машина", "CarFront"]],
        [["renderCall"]]])
    eq(п + "сменили, пока открыт список, — список закрывается", o["сменили, пока открыт список"],
       ["CarFront", [["updateOutputButton"], ["collapseOutputs"]]])
    eq(п + "выбор уходит приложению; чего нет в списке — нет", o["выбор"], ["Динамик", [["setRoute", "s"]]])
    eq(п + "устройство без имени — «Наушники»", o["без имени"],
       [[["Телефон", "iPhone", "Earpiece"], ["d0", "Наушники", "Headphones"]], "Выбрать устройство · Наушники"])
    eq(п + "свёрнутый звонок не перерисовываем", o["свёрнутый звонок не перерисовываем"], [])
    eq(п + "пустое слово об устройствах — кнопки нет", o["пустое слово об устройствах"][:3], [[], False, "Телефон"])
    eq(п + "без наушников кнопка включает и выключает громкую", o["кнопка без наушников"],
       [[["setRoute", "s"], ["updateOutputButton"], ["glideControl", "route"]], [["setRoute", "r"], ["updateOutputButton"], ["glideControl", "route"]]])
    eq(п + "с наушниками — открывает и закрывает список, выбор — пакета", o["кнопка с наушниками"],
       [[["expandOutputs", False]], [["collapseOutputs"]], [["pickOutput", "d0"]]])

    eq(п + "кадры: место, скругление, зеркало, кто сверху", o["кадры: собеседник во весь экран, своя камера — в окошке"],
       [["layout", {"peer": {"x": 0, "y": 0, "w": 440, "h": 956, "r": 0},
                    "local": {"x": 305.6, "y": 147, "w": 114, "h": 152, "r": 21, "mirror": True}, "top": "local"}]])
    eq(п + "пока видео на весь экран, страница прозрачна и сверяется каждый кадр", o["страница прозрачна"], [["clear"], ["ambar-video"], 1])
    eq(п + "тень на окошке вырезана", o["тень вырезана"],
       'path(evenodd,"M0 0H440V956H0ZM326.6 147h72a21 21 0 0 1 21 21v110a21 21 0 0 1 -21 21h-72a21 21 0 0 1 -21 -21v-110a21 21 0 0 1 21 -21Z")')
    eq(п + "место не менялось — приложению ничего", o["место не менялось — приложению ничего"], [])
    eq(п + "тень перерисовали — вырез на месте, приложению ничего", o["тень перерисовали — вырез на месте"], [True, []])
    eq(п + "окошко унесли — приложению новое место", o["окошко унесли"], [["layout", 20, 600]])
    eq(п + "поменяли местами: сверху собеседник, основная камера не зеркальна", o["поменяли местами, камера основная"], [["peer", False, 21]])
    eq(п + "свернули: окошко над страницей, страница снова видна, выреза нет", o["свернули: окошко над страницей"],
       [[[{"x": 290, "y": 680, "w": 128, "h": 170, "r": 21.4, "over": True}, None]], [], [], ""])
    eq(п + "скругление — по размеру на экране", o["скругление — по размеру на экране"], [20])
    eq(п + "он выключил камеру — кадра нет", o["он выключил камеру"], [None])
    eq(п + "кадр ещё не встал — места нет", o["кадр ещё не встал"], [])
    eq(п + "видео кончилось: страница прежняя, сверка остановлена", o["видео кончилось"], [[], [], [], 0])
    eq(п + "в браузере кадры остаются на странице", o["в браузере кадры остаются на странице"], [[], [], True])
    css = o["под видео страницы не видно"]
    eq(п + "под видео страницы не видно, экран звонка — виден",
       ("html.ambar-video,html.ambar-video body{background:none!important}" in css,
        "html.ambar-video body>:not(#ambarCalls){visibility:hidden!important;opacity:0!important" in css), (True, True))

    eq(п + "входящий в приложении своим окном не показываем", o["входящий в приложении своим окном не показываем"], [])
    eq(п + "входящий в браузере — прежнее окно", [x[0] for x in o["входящий в браузере"]], ["beginCall"])
    eq(п + "ответили на системном экране — сразу разговор, время от ответа",
       ([x[0] for x in o["ответили на системном экране"][0]], o["ответили на системном экране"][1:]),
       (["beginCall", "openPanel", "renderBase", "factsFromEngine", "syncCall", "connectControls", "animate", "tickOn"], ["live", 12345]))
    eq(п + "в браузере разговор без звонка не начинается", o["в браузере разговор без звонка не начинается"], [])
    eq(п + "сами набрали — прежняя дорога", o["сами набрали — ответили"],
       [["rememberDialControls", "factsFromEngine", "syncCall", "connectControls", "tickOn"], "live", True])
    eq(п + "кто звонит, если его нет в списке", o["кто звонит, если его нет в списке"], ["driver", True, ""])
    eq(п + "вспышка: сто ступеней, одно слово на ступень, у передней — нет", o["вспышка: сто ступеней, одно слово на ступень"],
       [[40, 40, 100, 0, 0], [.4, 1, 0, "—", "На этой камере вспышки нет"]])


def правила(eq, т):
    связка, стили, сборщик = т["связка"], т["стили"], т["сборщик"]
    eq("Б кнопка рисуется только при списке; на планшете — только с наушниками",
       "const route=!outputs.length||tablet&&!headset?''" in сборщик, True)
    eq("Б имя устройства в разметку — экранированным", "'<span>'+esc(t)+'</span>'" in сборщик, True)
    eq("Б своё видео страницы в приложении не показывается", "#ap27.native .stream video{display:none}" in стили, True)
    весь = "#ap27.native .device.hosted.incall:not(:has(.hasmini)) "
    eq("Б экран вызова в приложении — до самого верха, без полосы под часами; затемнение меню тоже",
       [весь + x in стили for x in (".system{background:none}", ":is(.stage,.session){overflow:visible}",
        ".full{top:calc(-1*var(--strip));padding-top:var(--strip)}", ".scrim{top:calc(-1*var(--strip))}")], [True] * 4)
    eq("Б события движка: устройство, микрофон с системного экрана, камера собеседника",
       (" case 'muted':E.muted=!!d.on;syncCall();return\n" in связка, " case 'route':syncRoute(d);return\n" in связка,
        "  if(NATIVE)E.rvideo=E.rcam\n" in связка), (True, True, True))
    eq("Б места кадров сверяются при каждой смене экрана",
       "try{hooks.cover&&hooks.cover(mode)}catch(e){}}\n paneSync()\n}" in связка, True)


# ── В. страницы ────────────────────────────────────────────────────────
СТРАНИЦЫ_JS = r"""
const vm = require('vm');
const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const out = {};
const сон = мс => new Promise(р => setTimeout(р, мс));
function мир(о){
  const LOG = [], уши = [], эл = {setOutTile: {style: {display: 'none'}}};
  const ctx = {console, JSON, Promise, String, Object, setTimeout: (f, ms) => { LOG.push(['позже', ms]); }, clearTimeout(){},
    IOS_APP: о.прил ? {send(t, d){ LOG.push(['прил', t, d]); }, on(f){ LOG.push(['слушаю']); уши.push(f); }} : null,
    HIDE: !!о.штора, CALL: null, ДА: о.да, _cq: id => эл[id] || null,
    callInit(){ LOG.push(['callInit']); }, callOpen(x){ LOG.push(['callOpen', x]); },
    askYes(t){ LOG.push(['вопрос', t]); return Promise.resolve(ctx.ДА); },
    localStorage: {setItem(){}}, document: {documentElement: {classList: {toggle(){}}}}, fetch(){ LOG.push(['fetch']); }, ownerApi: {}, Telegram: {WebApp: {}}, paintHide(){ LOG.push(['paintHide']); }, location: {reload(){}}};
  ctx.window = ctx; vm.createContext(ctx); vm.runInContext(D.star, ctx);
  return {ctx, LOG, уши, эл, в: js => vm.runInContext(js, ctx), с(){ const n = LOG.length; return () => LOG.slice(n); }};
}
// слова серверу о шторе и их повтор через десять секунд — не о связи: их сверяет tools/test_hidden_mode.py
const связь = x => x[0] !== 'fetch' && x[1] !== 10000;
(async () => {
  { const м = мир({прил: true}); м.в(D.пуск); out['STAR: пуск в приложении'] = [м.LOG.slice(), м.эл.setOutTile.style.display];
    let ч = м.с(); м.уши[0]('open', {room: 'к1'}); м.уши[0]('open', {calls: 1}); м.уши[0]('open', {tab: 'contacts'}); м.уши[0]('open', null); м.уши[0]('here', {on: true}); out['STAR: уведомление'] = ч();
    м.ctx.HIDE = true; ч = м.с(); м.уши[0]('open', {room: 'к1'}); out['STAR: уведомление под шторой'] = ч();
    м.ctx.HIDE = false; ч = м.с(); м.ctx.CALL = {close(){ м.LOG.push(['связь закрыта']); }}; м.в('hideSet(true)'); out['STAR: штора'] = ч().filter(связь);
    м.ctx.CALL = null; ч = м.с(); м.в('hideSet(true)'); out['STAR: штора до связи'] = ч().filter(связь);
    ч = м.с(); м.в('hideSet(false)'); out['STAR: штору сняли'] = ч().filter(связь); }
  { const м = мир({прил: true, штора: true}); м.в(D.пуск); out['STAR: пуск под шторой'] = м.LOG; }
  { const м = мир({прил: false}); м.в(D.пуск); out['STAR: пуск в телеграме'] = [м.LOG.slice(), м.эл.setOutTile.style.display];
    let ч = м.с(); await м.в('appOut()'); out['STAR: выход в телеграме'] = ч(); ч = м.с(); м.ctx.CALL = {close(){ м.LOG.push(['связь закрыта']); }}; м.в('hideSet(true)'); out['STAR: штора в телеграме'] = ч().filter(связь); }
  { const м = мир({прил: true, да: false}); await м.в('appOut()'); const а = м.LOG.slice(); м.ctx.ДА = true; const ч = м.с(); await м.в('appOut()'); out['STAR: выход'] = [а, ч()]; }

  // страница пробы
  const проба = async прил => { const LOG = [], ОТВЕТ = {init: 'П1', name: 'Ф', kind: 'star'};
    const ctx = {console, JSON, Promise, Number, clearTimeout(){}, setTimeout(){}, lookT: 0, KEY: 'к', ME: null, INIT: '', LOG, ОТВЕТ, CALL: null, renewed: 0, Date, Error,
      AmbarCall: function(o){ this.initData = o.initData; this.connect = () => LOG.push(['connect', this.initData]); }, onEvent(){},
      APP: прил ? {send(t, d){ LOG.push(['прил', t, d]); }} : null, store: {set(k, v){ LOG.push(['память', k, v]); }},
      ask: async () => ctx.ОТВЕТ, mountCalls(){ LOG.push(['звонки']); }, mountTeam(){ LOG.push(['чаты']); }, openHub(){ LOG.push(['раздел']); }, home(){}, people(){}, toast(){}, say(){}, document: {getElementById: () => ({})},
      location: {origin: '', reload(){ LOG.push(['заново']); }}};
    ctx.window = ctx; vm.createContext(ctx); vm.runInContext(D.проба, ctx);
    return {ctx, LOG, в: js => vm.runInContext(js, ctx), с(){ const n = LOG.length; return () => LOG.slice(n); }}; };
  { const м = await проба(true); await м.в('enter("7")'); out['проба: вход'] = м.LOG.filter(x => ['прил', 'connect'].includes(x[0]));
    м.ctx.ОТВЕТ = {init: 'П2', name: 'Ф', kind: 'star'}; let ч = м.с(); await м.в('renew()'); out['проба: новая подпись'] = ч().filter(x => ['прил', 'connect'].includes(x[0]));
    ч = м.с(); м.в('leave()'); out['проба: выход'] = ч(); }
  { const м = await проба(false); await м.в('enter("7")'); м.в('leave()'); out['проба: в браузере'] = м.LOG.filter(x => x[0] === 'прил'); }
  { const в = await проба(true), б = await проба(false); let ч = в.с(); в.в("feel('light'); feel('soft', .4)"); out['проба: отклик'] = ч(); ч = б.с(); б.в("feel('light')"); out['проба: отклик в браузере'] = ч(); }

  // файл из чата
  const файл = async мост => { const LOG = [];
    const ctx = {console, Promise, Error, performance: {now: () => 0}, URL, fetch: async u => ({blob: async () => ({type: 'image/jpeg', тело: u})}),
      File: function(части, имя, о){ this.name = имя; this.type = о.type; }, navigator: {canShare: () => true, share: async x => { LOG.push(['лист страницы', x.files[0].name, x.files[0].type]); }},
      FileReader: function(){ this.readAsDataURL = b => { this.result = 'data:' + b.type + ';base64,QUJD'; setTimeout(() => this.onload(), 0); }; },
      document: {createElement: () => ({click(){ LOG.push(['ссылка']); }, remove(){}}), body: {append(){}}}, AmbarNative: мост ? {caps: мост, send(t, d){ LOG.push(['прил', t, d]); }} : undefined};
    ctx.window = ctx; vm.createContext(ctx); vm.runInContext(D.файл, ctx);
    await vm.runInContext("saveOut('blob:1', {name: 'накладная.pdf', mime: 'application/pdf'})", ctx); await vm.runInContext("saveOut('blob:2', {name: 'фото.jpg', mime: ''})", ctx); return LOG; };
  // несколько файлов и слова — одним листом
  const разом = async (мост, нач = {}) => { const LOG = [];
    const ctx = {console, Promise, Error, performance: {now: () => 0}, setTimeout: f => 0, URL: {createObjectURL: f => 'blob:' + f.name, revokeObjectURL(){}}, fetch: async u => ({blob: async () => ({type: 'x'})}),
      File: function(части, имя, о){ this.name = имя; this.type = о.type; }, copyOut: async x => { LOG.push(['скопировано', x]); },
      FileReader: function(){ this.readAsDataURL = b => { this.result = 'data:' + b.type + ';base64,' + b.name; this.onload(); }; },
      navigator: нач.листа_нет ? {} : {canShare: () => true, share: async x => { LOG.push(['лист', (x.files || []).map(f => f.name), x.text || '']); if(нач.отказ) throw Object.assign(Error('нет'), {name: нач.отказ}); }},
      document: {createElement: () => { const a = {click(){ LOG.push(['ссылка', a.download]); }, remove(){}}; return a; }, body: {append(){}}}, AmbarNative: мост ? {caps: мост, send(t, d){ LOG.push(['прил', t, d]); }} : undefined};
    ctx.window = ctx; vm.createContext(ctx); vm.runInContext(D.файл, ctx);
    const ответ = await vm.runInContext("shareOut([{name: 'накладная.pdf', type: 'application/pdf'}, {name: 'фото.jpg', type: 'image/jpeg'}], 'слова')", ctx); return [LOG, ответ || null]; };
  out['разом'] = {'приложение': await разом(['share', 'bundle']), 'прежнее приложение': await разом(['share']), 'страница': await разом(null), 'закрыли': await разом(null, {отказ: 'AbortError'}), 'нажатие устарело': await разом(null, {отказ: 'NotAllowedError'}), 'листа нет': await разом(null, {листа_нет: true})};
  out['файл: приложение'] = await файл(['calls', 'share']); out['файл: приложение не умеет'] = await файл(['calls']); out['файл: в браузере'] = await файл(null);
  console.log(JSON.stringify(out)); process.exit(0);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""


def страницы(eq, o, т):
    связь = ["прил", "call", {"op": "close"}]
    eq("В STAR: сначала подписка, потом связь и «готова»; «Выйти» видно", o["STAR: пуск в приложении"],
       [[["слушаю"], ["callInit"], ["прил", "ready", {}]], ""])
    eq("В STAR: уведомление открывает свой чат, пропущенный — звонки, после падения страницы — та же вкладка", o["STAR: уведомление"],
       [["callOpen", {"chat": "к1"}], ["callOpen", {"tab": "calls"}], ["callOpen", {"tab": "contacts"}], ["callOpen", {"tab": "calls"}]])
    eq("В STAR: под шторой уведомление ничего не открывает", o["STAR: уведомление под шторой"], [])
    eq("В STAR: штора закрывает связь раньше, чем рисует игру", o["STAR: штора"], [["связь закрыта"], ["paintHide"]])
    eq("В STAR: штора до связи — приложению сказано", o["STAR: штора до связи"], [связь, ["paintHide"]])
    eq("В STAR: штору сняли — страница заново", o["STAR: штору сняли"], [["paintHide"], ["позже", 120]])
    eq("В STAR: пуск под шторой — связи нет", o["STAR: пуск под шторой"], [["слушаю"], связь, ["прил", "ready", {}]])
    eq("В STAR: в телеграме — по-прежнему, «Выйти» не видно", o["STAR: пуск в телеграме"], [[["позже", 1500]], "none"])
    eq("В STAR: в телеграме выхода нет, а связь под шторой закрывает paintHide", (o["STAR: выход в телеграме"], o["STAR: штора в телеграме"]), ([], [["paintHide"]]))
    eq("В STAR: выход — только после «да»", o["STAR: выход"],
       [[["вопрос", "Выйти из приложения на этом айфоне?"]], [["вопрос", "Выйти из приложения на этом айфоне?"], ["прил", "logout", {}]]])
    eq("В проба: приложение узнаёт человека до связи, «готова» — в конце", o["проба: вход"],
       [["прил", "session", {"init": "П1", "who": "7", "name": "Ф"}], ["connect", "П1"], ["прил", "ready", {}]])
    eq("В проба: новая подпись уходит приложению раньше связи", o["проба: новая подпись"],
       [["прил", "session", {"init": "П2", "who": "7", "name": "Ф"}], ["connect", "П2"]])
    eq("В проба: «Войти другим» — приложение никого не держит", o["проба: выход"],
       [["память", "online_who", ""], ["прил", "session", {"init": "", "who": "", "name": ""}], ["заново"]])
    eq("В проба: в браузере моста нет", o["проба: в браузере"], [])
    eq("В проба: отклик — приложению, в браузере молчит", (o["проба: отклик"], o["проба: отклик в браузере"]),
       ([["прил", "haptic", {"k": "light"}], ["прил", "haptic", {"k": "soft", "i": 0.4}]], []))
    лист = [["лист страницы", "накладная.pdf", "application/pdf"], ["лист страницы", "фото.jpg", "image/jpeg"]]
    раз = o["разом"]
    вместе = ["лист", ["накладная.pdf", "фото.jpg"], "слова"]
    eq("В несколько файлов и слова: приложению — по одному, потом слова; странице — одним листом; закрыли — всё, нажатие устарело — просим ещё одно", [раз[к] for к in ("приложение", "страница", "закрыли", "нажатие устарело")],
       [[[["прил", "bundle", {"name": "накладная.pdf", "mime": "application/pdf", "data": "накладная.pdf"}], ["прил", "bundle", {"name": "фото.jpg", "mime": "image/jpeg", "data": "фото.jpg"}], ["прил", "bundle", {"go": True, "n": 2, "text": "слова"}]], None],
        [[вместе], None], [[вместе], None], [[вместе], "again"]])
    eq("В несколько файлов: прежнее приложение этого не умеет — у него лист страницы; листа нет вовсе — скачиваются, слова копируются", [раз["прежнее приложение"], раз["листа нет"]],
       [[[вместе], None], [[["ссылка", "накладная.pdf"], ["ссылка", "фото.jpg"], ["скопировано", "слова"]], None]])
    eq("В файл из чата: лист открывает приложение, без него — страница", (o["файл: приложение"], o["файл: приложение не умеет"], o["файл: в браузере"]),
       ([["прил", "share", {"name": "накладная.pdf", "mime": "application/pdf", "data": "QUJD"}],
         ["прил", "share", {"name": "фото.jpg", "mime": "image/jpeg", "data": "QUJD"}]], лист, лист))
    st, пр = т["star"], т["проба"]
    eq("В отклик пробы: и у звонков, и у чатов", (пр.count("      haptic:   feel,\n"), пр.count("      haptic: feel,\n")), (1, 1))
    ВИД = "send('view', {team: !!(v && v.open), room: v && v.room || null, tab: v && v.page || null})"
    eq("В чат и вкладка на экране: приложению — какие", (st.count("IOS_APP." + ВИД), пр.count(" APP." + ВИД)), (1, 1))
    eq("В сейчас выберут фото — приложение узнаёт на обеих страницах",
       (st.count("if(IOS_APP) IOS_APP.send('pick', {kind: вид});"), пр.count("if(APP) APP.send('pick', {kind});")), (1, 1))
    eq("В страница поднялась заново — та же вкладка и в пробе", пр.count("TEAM.open(d && d.room ? {chat: d.room} : {tab: d && d.tab || 'calls'})"), 1)
    eq("В «Выйти» в настройках STAR есть и спрятана", st.count('<button class="set-tile" id="setOutTile" style="display:none" onclick="appOut()">'), 1)
    eq("В проба: «Выйти» — только в приложении", пр.count("(APP ? row('', {h: EXIT}, 'Выйти', '', NEXT, 'data-exit') : '')"), 1)


def прогон(т, тихо=False):
    провалы, eq = сверка(тихо)
    try:
        связка, проба = т["связка"], т["проба"]
        экран_куски = "\n".join([
            _отрезок(связка, "const NATIVE=", "\n"), _отрезок(связка, "// ── куда идёт голос", "//==[control]"),
            _функция(связка, "callerOf"), _функция(связка, "onRing"), _функция(связка, "onTalking")])
        наборы = (
            (движок, ДВИЖОК_JS, {"src": т["движок"]}),
            (экран, ЭКРАН_JS, {"куски": экран_куски, "кнопка": _отрезок(связка, " case 'route':\n", " case 'swap':"),
                               "вспышка": _отрезок(связка, "let torchOn=false,torchStep=0", "\nfunction torchOff(") + "\n"
                               + _функция(связка, "torchOff") + "\n" + _функция(связка, "engineTorch")}),
            (lambda e, o: страницы(e, o, т), СТРАНИЦЫ_JS,
             {"star": _отрезок(т["star"], "let _hidT = ", "\n") + "\n" + "\n".join(_функция(т["star"], n) for n in ("appStart", "appOut", "hideTell", "hideSet")),
              "пуск": re.search(r"^try\{ .*setTimeout\(callInit, 1500\);.*$", т["star"], re.M).group(0),
              "проба": "\n".join(_функция(проба, n) for n in ("enter", "session", "leave", "renew"))
              + "\n" + _отрезок(проба, "const feel = ", "\n") + "\nthis.feel = feel;",
              "файл": "\n".join(_функция(т["чаты"], имя) for имя in ("plainOf", "saveOut", "shareOut"))}))
    except ValueError as e:
        eq("0 куски кода нашлись", str(e), "")
        return провалы, False
    for проверка, js, данные in наборы:
        o, ошибка = _node(js, данные)
        if ошибка:
            eq("0 код исполнился", ошибка, "")
            return провалы, False
        проверка(eq, o)
    правила(eq, т)
    return провалы, True


# ── Г. порчи ───────────────────────────────────────────────────────────
def порчи():
    return [
        ("движок: мост есть, а звонит страница", "движок", "window.AmbarCall = мост() ? NativeCall : AmbarCall;", "window.AmbarCall = AmbarCall;"),
        ("движок: родной и там, где приложение звонить не умеет", "движок", "return n && n.v && n.caps && n.caps.indexOf('calls') >= 0 ? n : null;", "return n || null;"),
        ("движок: свежий пропуск к ретранслятору не берётся", "движок", "    if (m.ice && m.ice.length) { this.ice = m.ice;",
         "    if (m.t === 'ready' && m.ice && m.ice.length) { this.ice = m.ice;"),
        ("движок: пустой пропуск затирает прежний", "движок", "    if (m.ice && m.ice.length) { this.ice = m.ice;", "    if (m.ice) { this.ice = m.ice;"),
        ("движок: в долгом разговоре пропуск стареет", "движок", "      self._freshIce();\n", ""),
        ("движок: новый пропуск не отдан соединению", "движок", "      if (self.pc === pc) pc.setConfiguration({iceServers: d.ice});\n", ""),
        ("движок: без связи просит пропуск каждые три секунды", "движок", " || now - this._iceTry < 20000) return;", ") return;"),
        ("движок: пустой ответ затирает пропуск", "движок", "      if (!d || !d.ice || !d.ice.length) return;\n", ""),
        ("движок: связь без имени", "движок", "this._do('connect', {as: this.as});", "this._do('connect');"),
        ("движок: видео теряется", "движок", "order: order || '', video: !!video});", "order: order || '', video: false});"),
        ("движок: набор без имени — никому", "движок", "{to: toKey || this.defaultTarget || '',", "{to: toKey || '',"),
        ("движок: ответ уходит и без звонка", "движок", "    if (!this.call) return Promise.resolve();\n    this._do('accept');", "    this._do('accept');"),
        ("движок: свой отбой экран ждёт", "движок", "    this._skip = id;\n    this._emit('ended', {why: why, say: ''});", "    this._skip = '';"),
        ("движок: конец показан дважды", "движок", "        if (this._skip && (!d.id || d.id === this._skip)) { this._skip = ''; this._came(t, d); return; }\n", ""),
        ("движок: проглочен чужой конец", "движок", "if (this._skip && (!d.id || d.id === this._skip))", "if (this._skip)"),
        ("движок: после своего отбоя глотает и следующий звонок", "движок",
         "      case 'ring':\n      case 'calling':\n        this._skip = '';", "      case 'ring':\n      case 'calling':"),
        ("движок: слово отказа теряется", "движок", "this._drop('reject', 'declined', {say: say || ''});", "this._drop('reject', 'declined');"),
        ("движок: talking доходит каждый раз", "движок", "        if (this.talking) return;                    // об этом экран уже знает\n", ""),
        ("движок: помеха микрофону — отказ", "движок", "        if (d.why === 'NotAllowedError') this._micOk = false;\n        break;\n      case 'cam':",
         "        this._micOk = false;\n        break;\n      case 'cam':", ),
        ("движок: отказ в микрофоне не помнит", "движок", "        if (d.why === 'NotAllowedError') this._micOk = false;\n        break;\n      case 'cam':", "        break;\n      case 'cam':"),
        ("движок: ответ на своё разрешение — будто мне разрешили", "движок", "        if (!d.own && !d.need && !d.denied) this.camOk = !!d.on;\n        break;\n      case 'muted'",
         "        this.camOk = !!d.on;\n        break;\n      case 'muted'"),
        ("движок: камера включается без разрешения", "движок",
         "    if (on && !this.camOk) {\n      this._emit('camallow', {on: false, need: true});\n      return Promise.resolve();\n    }\n    this._do('camera'", "    this._do('camera'"),
        ("движок: выключить камеру без разрешения нельзя", "движок", "    if (on && !this.camOk) {\n      this._emit('camallow', {on: false, need: true});\n      return Promise.resolve();\n    }\n    this._do('camera'",
         "    if (!this.camOk) {\n      this._emit('camallow', {on: false, need: true});\n      return Promise.resolve();\n    }\n    this._do('camera'"),
        ("движок: вспышка и у передней камеры", "движок", "return this._cam && this.facing === 'environment'; };\n  NativeCall.prototype.torchTrack", "return this._cam; };\n  NativeCall.prototype.torchTrack"),
        ("движок: яркость за пределами", "движок", "{level: Math.max(0, Math.min(1, +level || 0))}", "{level: +level || 0}"),
        ("движок: громкость гоняет экран событиями", "движок", "        return;                                      // восемь раз в секунду: экран спрашивает сам\n", "        break;\n"),
        ("движок: застывшая громкость", "движок", "var свежо = Date.now() - this._lv.at < 600;", "var свежо = true;"),
        ("движок: конец звонка оставляет камеру", "движок", "    this._rejoin = false;\n    this._cam = false;\n    this._muted = false;\n", "    this._rejoin = false;\n    this._muted = false;\n"),
        ("движок: конец звонка оставляет выключенный микрофон", "движок", "    this._cam = false;\n    this._muted = false;\n", "    this._cam = false;\n"),
        ("движок: «занят» о своём наборе рвёт звонок", "движок", "        if (!d.keep) this._clear();\n", "        this._clear();\n"),
        ("движок: закрытие связи не сказано приложению", "движок", "  NativeCall.prototype.close = function () {\n    this._do('close');", "  NativeCall.prototype.close = function () {"),
        ("движок: закрытая связь оставляет звонок на экране", "движок", "    if (this.call) { this._clear(); this._emit('ended', {why: 'hangup', say: ''}); }\n", ""),
        ("движок: отказ в микрофоне — будто разрешили", "движок", "if (t === 'nomic') w.fail(new Error(d.why || 'nomic')); else w.done();", "w.done();"),
        ("движок: снимок не говорит, что разговор кончился", "движок", "      this._emit('ended', {why: говорили ? 'end' : 'cancel', say: ''});\n      было = null;", "      было = null;"),
        ("движок: снимок начинает разговор заново", "движок", "    if (!this.talking) { this.talking = true; this._emit('talking', this.call); }", "    this.talking = true; this._emit('talking', this.call);"),
        ("движок: снимок воскрешает звонок, который только что закрыли", "движок", "    if (з.id === this._skip) return;\n", ""),
        ("движок: снимок теряет время ответа", "движок", "    this.call.since = з.since || 0;\n", "    this.call.since = 0;\n"),
        ("движок: снимок молчит о камере собеседника", "движок", "    if (!!d.remoteCam !== this._rcam) this._got('remotecam', {on: !!d.remoteCam});\n", ""),
        ("движок: снимок без связи — будто связь есть", "движок", "    else if (this.ws && this.ws.readyState === 1) this._got('offline', {});\n", ""),
        ("движок: снимок без связи твердит об этом", "движок", "    else if (this.ws && this.ws.readyState === 1) this._got('offline', {});\n", "    else this._got('offline', {});\n"),

        ("экран: кнопка при одном устройстве", "связка", " if(outputs.length<2)outputs=[]\n", ""),
        ("экран: пятое устройство не влезает в ряд", "связка", ".filter(x=>x&&x.id).slice(0,4)", ".filter(x=>x&&x.id)"),
        ("экран: наушники не считаются наушниками", "связка", " headset=outputs.some(o=>o.kind!=='receiver'&&o.kind!=='speaker')\n", " headset=false\n"),
        ("экран: каждый ответ об устройстве перерисовывает звонок", "связка", " if(was!==outputs.map(o=>o.id).join('|')||!$('.deck [data-a=route]'))renderCall()", " if(true)renderCall()"),
        ("экран: открытый список остаётся после смены", "связка", "if($('.deck.routing'))collapseOutputs();else glideControl('route')}\n}", "glideControl('route')}\n}"),
        ("экран: свёрнутый звонок перерисовывается", "связка", " if(!call.id||call.mini||call.phase==='ring')return\n if(was", " if(!call.id||call.phase==='ring')return\n if(was"),
        ("экран: выбор не уходит приложению", "связка", " routeName=key\n c.setRoute(o.id)\n", " routeName=key\n"),
        ("экран: кнопка не выключает громкую", "связка", "engineRoute(routeName==='Телефон'?'Динамик':'Телефон')", "engineRoute('Динамик')"),
        ("экран: список не закрывается второй раз", "связка", "if($('.deck.routing'))collapseOutputs();else expandOutputs(!!el?.matches(':focus-visible'))", "expandOutputs(!!el?.matches(':focus-visible'))"),
        ("экран: имя устройства в разметку как есть", "сборщик", "'<span>'+esc(t)+'</span>'", "'<span>'+t+'</span>'"),
        ("экран: места кадров сыплются каждый кадр", "связка", " const shade=box.querySelector('.shade'),moved=key!==paneWas\n", " const shade=box.querySelector('.shade'),moved=true\n"),
        ("экран: тень перерисовали — окошко темнеет", "связка", " if(moved||shade!==shadeWas){\n", " if(moved){\n"),
        ("экран: окошко свёрнутого звонка — под страницей", "связка", " if(edge&&edge.matches('.tinyvideo'))out.over=true\n", ""),
        ("экран: основная камера зеркальна", "связка", "out.mirror=!call.back", "out.mirror=true"),
        ("экран: кто сверху — перепутано", "связка", "peer.w*peer.h<local.w*local.h?'peer':'local'", "peer.w*peer.h<local.w*local.h?'local':'peer'"),
        ("экран: кадр остаётся при выключенной камере", "связка", " if(!el||!(kind==='local'?call.cam:call.remote))return null\n", " if(!el)return null\n"),
        ("экран: скругление без учёта размера", "связка", "(parseFloat(css)||0)*k)}", "(parseFloat(css)||0))}"),
        ("экран: свёрнутый звонок прячет страницу", "связка", "wide=on&&!call.mini\n", "wide=on\n"),
        ("экран: после видео страница остаётся прозрачной", "связка", " document.documentElement.classList.toggle('ambar-video',wide)\n", " if(wide)document.documentElement.classList.toggle('ambar-video',true)\n"),
        ("экран: сверка мест не останавливается", "связка", " if(on)paneRaf=requestAnimationFrame(paneSync)\n", " paneRaf=requestAnimationFrame(paneSync)\n"),
        ("экран: и в браузере кадры уходят под страницу", "связка", " if(!NATIVE)return\n cancelAnimationFrame", " cancelAnimationFrame"),
        ("экран: два окна входящего", "связка", " if(call.id||NATIVE)return\n", " if(call.id)return\n"),
        ("экран: ответ на системном экране не открывает разговор", "связка", "const taken=NATIVE&&!call.id?engineCall():null", "const taken=null"),
        ("экран: время разговора — от пробуждения", "связка", "connectedAt:ec&&ec.since||Date.now()", "connectedAt:Date.now()"),
        ("экран: вспышка — каждое движение пальца", "связка", "  if(step!==torchStep&&CALL)CALL.torchLevel(step/100)\n", "  if(CALL)CALL.torchLevel(step/100)\n"),
        ("экран: у передней камеры вспышка молча не горит", "связка", "notify('На этой камере вспышки нет')", "void 0"),
        ("экран: чужое видео страницы закрывает кадры приложения", "стили", "#ap27.native .stream video{display:none}\n", ""),
        ("экран: под часами полоса другого цвета", "стили", ".system{background:none}", ".system{background:#101017}"),
        ("экран: фон вызова обрывается под часами", "стили", ".full{top:calc(-1*var(--strip));padding-top:var(--strip)}", ".full{top:0}"),
        ("экран: верх обрезан", "стили", ":is(.stage,.session){overflow:visible}", ":is(.stage,.session){overflow:hidden}"),
        ("экран: затемнение меню не до верха", "стили", ".scrim{top:calc(-1*var(--strip))}", ".scrim{top:0}"),
        ("экран: слово об устройстве не доходит", "связка", " case 'route':syncRoute(d);return\n", ""),
        ("экран: места не сверяются при смене экрана", "связка", " paneSync()\n}\n", "}\n"),

        ("STAR: связь в приложении — через полторы секунды", "star", "try{ if(IOS_APP) appStart(); else setTimeout(callInit, 1500); }catch(e){}", "try{ setTimeout(callInit, 1500); if(IOS_APP) appStart(); }catch(e){}"),
        ("STAR: «готова» раньше связи", "star", "  if(HIDE) IOS_APP.send('call', {op: 'close'}); else callInit();\n  IOS_APP.send('ready', {});\n", "  IOS_APP.send('ready', {});\n  if(HIDE) IOS_APP.send('call', {op: 'close'}); else callInit();\n"),
        ("STAR: под шторой телефон звонит", "star", "  if(HIDE) IOS_APP.send('call', {op: 'close'}); else callInit();\n", "  callInit();\n"),
        ("STAR: под шторой уведомление открывает чат", "star", "    if(t !== 'open' || HIDE) return;\n", "    if(t !== 'open') return;\n"),
        ("STAR: уведомление открывает список, а не чат", "star", "callOpen(d && d.room ? {chat: d.room} : {tab: d && d.tab || 'calls'});", "callOpen({tab: 'chats'});"),
        ("STAR: страница поднялась заново — не та вкладка", "star", "{tab: d && d.tab || 'calls'}", "{tab: 'calls'}"),
        ("STAR: штора связь не закрывает", "star", "  if(on && IOS_APP){ if(CALL) CALL.close(); else IOS_APP.send('call', {op: 'close'}); }\n", ""),
        ("STAR: штора и в телеграме рвёт связь", "star", "  if(on && IOS_APP){ if(CALL) CALL.close();", "  if(on){ if(CALL) CALL.close();"),
        ("STAR: выход без вопроса", "star", "  if(!IOS_APP || !await askYes('Выйти из приложения на этом айфоне?')) return;\n", "  if(!IOS_APP) return;\n"),
        ("STAR: «Выйти» видна и в телеграме", "star", '<button class="set-tile" id="setOutTile" style="display:none" onclick="appOut()">', '<button class="set-tile" id="setOutTile" onclick="appOut()">'),
        ("STAR: «Выйти» не показана", "star", "  if(выход) выход.style.display = '';\n", ""),
        ("STAR: приложение не знает, какой чат на экране", "star", "IOS_APP.send('view', {team: !!(v && v.open), room: v && v.room || null, tab: v && v.page || null})", "void 0"),
        ("STAR: приложение не знает, что сейчас выберут фото", "star", "IOS_APP.send('pick', {kind: вид})", "void 0"),
        ("проба: приложение не знает, что сейчас выберут фото", "проба", "APP.send('pick', {kind})", "void 0"),
        ("проба: приложение не знает, кто вошёл", "проба", "  mountCalls(); mountTeam();\n  session();\n", "  mountCalls(); mountTeam();\n"),
        ("проба: новая подпись приложению не досталась", "проба", "    INIT = CALL.initData = r.init;\n    session();\n", "    INIT = CALL.initData = r.init;\n"),
        ("проба: ушли, а приложение держит прежнего человека", "проба", "ME = null; INIT = ''; session(); location.reload();", "location.reload();"),
        ("проба: отклик теряет силу", "проба", "APP.send('haptic', i === undefined ? {k} : {k, i});", "APP.send('haptic', {k});"),
        ("проба: чаты без отклика", "проба", "      haptic: feel,\n", ""),
        ("разом: приложение их не получает", "чаты", " if(app&&app.caps&&app.caps.includes('bundle')){", " if(false){"),
        ("разом: уходят приложению, которое не умеет", "чаты", " if(app&&app.caps&&app.caps.includes('bundle')){", " if(app){"),
        ("разом: лист без слов", "чаты", "app.send('bundle',{go:true,n:files.length,text});return", "app.send('bundle',{go:true,n:files.length});return"),
        ("разом: сколько файлов — не сказано", "чаты", "app.send('bundle',{go:true,n:files.length,text});return", "app.send('bundle',{go:true,text});return"),
        ("разом: страница — без слов", "чаты", "...(text?{text}:{})}", "}"),
        ("разом: закрыли лист, а файлы скачались", "чаты", "  if(e.name==='AbortError')return\n  if(e.name==='NotAllowedError')return 'again'\n", "  if(e.name==='NotAllowedError')return 'again'\n"),
        ("разом: нажатие устарело, а сказать некому", "чаты", "  if(e.name==='NotAllowedError')return 'again'\n", "  if(e.name==='NotAllowedError')return\n"),
        ("разом: слова на компьютере пропали", "чаты", " if(text)await copyOut(text)\n", ""),
        ("файл: приложение его не получает", "чаты", " if(app&&app.caps&&app.caps.includes('share')){", " if(false){"),
        ("файл: уходит приложению, которое не умеет", "чаты", " if(app&&app.caps&&app.caps.includes('share')){", " if(app){"),
        ("файл: вместе с приставкой data:", "чаты", "r.result.slice(r.result.indexOf(',')+1)", "r.result"),
        ("файл: без вида теряет вид", "чаты", "app.send('share',{name:f.name,mime:f.mime||blob.type,data})", "app.send('share',{name:f.name,mime:f.mime,data})"),
        ("файл: и приложению, и листу страницы", "чаты", "mime:f.mime||blob.type,data});return\n", "mime:f.mime||blob.type,data})\n"),
        ("проба: «Выйти» и в браузере", "проба", "(APP ? row('', {h: EXIT}, 'Выйти', '', NEXT, 'data-exit') : '')", "row('', {h: EXIT}, 'Выйти', '', NEXT, 'data-exit')"),
    ]


def main():
    т = {имя: читать(путь) for имя, путь in ФАЙЛЫ.items()}
    print("── А–В. движок, экран, страницы ──────────────────────────────────")
    провалы, _ = прогон(т)
    if провалы:
        print(f"\nПРОВАЛЫ ({len(провалы)}): {провалы}")
        return 1
    if "--без-порч" in sys.argv:
        print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов (порчи не прогонялись)")
        return 0
    print("── Г. чуткость: нарочно испорченный код ──────────────────────────")
    ПОРЧИ = порчи()
    for имя, где, было, _ in ПОРЧИ:
        assert т[где].count(было) == 1, (имя, т[где].count(было))

    def порча(п):
        имя, где, было, стало = п
        return прогон({**т, где: т[где].replace(было, стало)}, True)

    with ThreadPoolExecutor(6) as ex:
        вышло = list(ex.map(порча, ПОРЧИ))
    не_пойманы = []
    for (имя, *_), (пр, целая) in zip(ПОРЧИ, вышло):
        поймана = bool(пр) and целая
        print(("  ok  " if поймана else "  FAIL") + f" {имя}: " + (f"пунктов {len(пр)}" if целая else f"код не исполнился {пр}"))
        if not поймана:
            не_пойманы.append(имя)
    if не_пойманы:
        print(f"\nНЕ ПОЙМАНЫ ({len(не_пойманы)}): {не_пойманы}")
        return 1
    print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов, порч {len(ПОРЧИ)}, все пойманы")
    return 0


if __name__ == "__main__":
    sys.exit(main())
