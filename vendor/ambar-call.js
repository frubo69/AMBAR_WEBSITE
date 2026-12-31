/*
 * ambar-call.js — голосовой звонок между приложением водителя и панелью
 * оператора. Один файл на оба приложения: протокол у них общий, и разъехаться
 * двум копиям здесь нельзя — разъедутся, и звонок молча перестанет собираться.
 *
 * Что делает: держит сокет сигналинга, микрофон, соединение, тоны и качество
 * связи, а наружу отдаёт голые события. Никакой разметки — как выглядит
 * звонок, каждое приложение решает само.
 *
 * Микрофон — один раз за сеанс
 * ----------------------------
 * Раньше дорожка останавливалась после каждого разговора, и следующий звонок
 * снова упирался в системное окно. Теперь микрофон берётся однажды и живёт
 * до конца сеанса; между звонками дорожка ВЫКЛЮЧАЕТСЯ (enabled = false), а не
 * останавливается — окна больше нет, и записи тоже нет.
 *
 * Отпускаем его только когда приложение свернули дольше чем на полминуты:
 * иначе телефон всю смену показывал бы, что микрофон занят, и это правильно
 * пугало бы человека.
 *
 * Просить приходится из касания — «позвонить», «принять» или отдельная кнопка
 * на экране связи. В вебвью айфона запрос вне жеста отклоняется молча.
 * Программного способа спросить «от имени бота» не существует: в API мини-аппов
 * есть геопозиция, биометрия, хранилище — микрофона нет, окно рисует система и
 * называет в нём адрес приложения. Поэтому важно, чтобы окно всплывало один раз
 * и в понятный момент, а не посреди входящего звонка.
 *
 * Видео
 * -----
 * Та же дорожка в том же соединении — отдельного канала не нужно. Камера
 * решается в момент вызова: голосовой звонок остаётся голосовым, видео просят
 * явно. Внутри разговора камеру можно выключить и переключить на заднюю, и
 * то и другое без пересборки соединения — меняется только дорожка.
 *
 * Битрейт видео ограничен намеренно: водитель на 4G, и картинка, которая ест
 * весь канал, забирает его у голоса. Голос важнее картинки всегда.
 *
 * Порядок предложения важен: оффер всегда делает звонящий и только после того,
 * как трубку сняли. Если делать раньше, вторая сторона получит его до того, как
 * разрешит микрофон, и ответит соединением без звука.
 */
(function () {
  'use strict';


  // Микрофон держим всё время, пока открыто приложение, и отпускаем только
  // когда его закрывают.
  //
  // Постоянное разрешение выдаёт не страница, а приложение-хозяин: в вебките
  // это решение WKWebView, у мини-аппов телеграма такого API нет вовсе. Со
  // стороны страницы работает ровно один приём — не отпускать поток: пока он
  // живой, система не спрашивает заново. Отпустили на три минуты — и следующий
  // звонок снова упирается в системное окно, а сворачивают приложение за вечер
  // десятки раз.
  //
  // Плата за это — индикатор записи горит, пока приложение открыто. Дорожка
  // при этом ВЫКЛЮЧЕНА между звонками (enabled = false), и в неё ничего не
  // пишется: индикатор говорит «микрофон занят», а не «вас слушают».
  var STATS_EVERY = 3000;        // как часто смотрим на качество связи
  var ICE_RESTART_AFTER = 4000;  // столько ждём, прежде чем пересобирать связь
  var VIDEO_MAX_KBPS = 600;      // потолок картинки: голос важнее её всегда
  var ICE_STALE = 480000;        // пропуск к ретранслятору живёт десять минут: на девятой берём новый


  // ── тоны ─────────────────────────────────────────────────────────────────
  // Гудки звонящему и звонок принимающему. Человек должен слышать, что связь
  // идёт: молчащий экран «Звоним…» неотличим от сломанного.
  function Tones() {
    this.ac = null;
    this.timer = null;
    this.kind = '';
    this._until = 0;        // до какого времени звучит текущий гудок
    this._pending = false;  // ждём пробуждения контекста
    this._dead = false;     // замолчали насовсем (kill)
  }
  Tones.prototype._ctx = function () {
    if (this._dead) return null;
    try {
      if (!this.ac) this.ac = new (window.AudioContext || window.webkitAudioContext)();
      if (this.ac.state === 'suspended') this.ac.resume();
    } catch (e) { this.ac = null; }
    return this.ac;
  };
  // Контекст создаётся спящим, а будится не мгновенно. Раньше гудок, попавший
  // в этот промежуток, просто выбрасывался — и первый гудок вызова человек не
  // слышал никогда: тишина, а первый звук приходил только со второго круга,
  // через несколько секунд. Отсюда и ощущение, что гудки запаздывают.
  Tones.prototype._beep = function (freq, dur, gain) {
    var ac = this._ctx(), self = this;
    if (!ac) return;
    // Пока предыдущий гудок звучит, второй не начинаем. Без этого гудки
    // накладывались друг на друга: контекст просыпается не сразу, а отложенные
    // попытки копились и срабатывали все разом.
    var now = Date.now();
    if (now < this._until) return;
    this._until = now + dur * 1000;
    if (ac.state === 'running') { this._play(ac, freq, dur, gain); return; }
    if (this._pending) return;                  // одна отложенная попытка, не больше
    this._pending = true;
    try {
      ac.resume().then(function () {
        self._pending = false;
        self._play(ac, freq, dur, gain);
      }).catch(function () { self._pending = false; });
    } catch (e) { this._pending = false; }
  };
  Tones.prototype._play = function (ac, freq, dur, gain) {
    var o = ac.createOscillator(), g = ac.createGain(), t0 = ac.currentTime;
    var v = gain == null ? 0.16 : gain;
    o.type = 'sine';
    o.frequency.value = freq;
    // Ровный тон с короткими краями. Плавное затухание во всю длину звучало
    // умирающим гудком: в телефоне гудок ровный и обрывается сразу.
    g.gain.setValueAtTime(0, t0);
    g.gain.linearRampToValueAtTime(v, t0 + 0.018);
    g.gain.setValueAtTime(v, t0 + Math.max(0.05, dur - 0.035));
    g.gain.linearRampToValueAtTime(0, t0 + dur);
    o.connect(g); g.connect(ac.destination);
    o.start(t0); o.stop(t0 + dur + 0.02);
  };

  // Разбудить заранее, внутри касания. Контекст, созданный не в жесте, айфон
  // держит спящим — и первый же гудок оказывается в пустоту.
  Tones.prototype.prime = function () { this._ctx(); };

  // Вызов: секунда тона и четыре паузы, 425 Гц — то же, что слышно в трубке
  // обычного телефона. Рисунок узнаваемый, и по нему слышно, что вызов идёт.
  Tones.prototype.ringback = function () { this._loop('ringback', 5000, function (t) {
    t._beep(425, 1.0, 0.10); }); };
  // Входящий: двойная трель аппарата — её ни с гудком, ни с сиреной заказа не
  // спутать.
  Tones.prototype.ring = function () { this._loop('ring', 3000, function (t) {
    t._beep(620, 0.34, 0.2); setTimeout(function () { t._beep(620, 0.34, 0.2); }, 540); }); };
  // Связь пропала и собирается заново: тихая двойная нота вниз, раз в две
  // секунды. Беспокоить она должна ровно настолько, чтобы человек понял: молчит
  // не собеседник, а связь.
  Tones.prototype.rejoin = function () { this._loop('rejoin', 2000, function (t) {
    t._beep(392, 0.16, 0.08);
    setTimeout(function () { t._beep(311, 0.16, 0.08); }, 230); }); };
  // Связь вернулась: две ноты вверх, коротко и один раз.
  Tones.prototype.back = function () {
    this.stop();
    var t = this;
    t._beep(523, 0.12, 0.11);
    setTimeout(function () { t._beep(698, 0.16, 0.11); }, 140);
  };
  // Занято: короткий тон вдвое чаще вызова, три круга — дальше человек понял.
  Tones.prototype.busy = function () {
    this.stop();
    var t = this, n = 0;
    (function круг() {
      t._beep(425, 0.35, 0.13);
      if (++n < 3) setTimeout(круг, 700);
    })();
  };
  // Не прошло: не взяли, недоступен, нельзя. Два тона вниз — в телефоне это
  // звучит именно так и означает «соединения не будет».
  Tones.prototype.fail = function () {
    this.stop();
    var t = this;
    t._beep(480, 0.2, 0.12);
    setTimeout(function () { t._beep(360, 0.34, 0.12); }, 240);
  };
  // Конец разговора — один мягкий тон, и всё.
  Tones.prototype.bye = function () { this.stop(); this._beep(330, 0.26, 0.11); };
  Tones.prototype._loop = function (kind, every, fn) {
    if (this.kind === kind) return;
    this.stop();
    this.kind = kind;
    var t = this;
    fn(t);
    this.timer = setInterval(function () { fn(t); }, every);
  };
  Tones.prototype.stop = function () {
    if (this.timer) { clearInterval(this.timer); this.timer = null; }
    this.kind = '';
    this._until = 0;
    this._pending = false;
  };
  // Во время разговора аудиоконтекст надо не просто замолчать, а закрыть.
  // Пока он жив, телефон держит звуковую сессию под веб-аудио — со своей
  // частотой дискретизации и своим размером буфера, — а поверх неё играет
  // WebRTC. На айфоне это слышно хрипом и потрескиванием. Тоны нужны только
  // до ответа, поэтому контекст создаётся заново, когда снова понадобится.
  Tones.prototype.release = function () {
    this.stop();
    var ac = this.ac;
    this.ac = null;
    if (ac) { try { ac.close(); } catch (e) {} }
  };
  // Замолчать насовсем. У трели вторая нота заведена отдельным таймером, stop() её не
  // снимает: без этого она прозвучала бы через полсекунды после тишины.
  Tones.prototype.kill = function () { this.release(); this._dead = true; };

  // ── клиент ───────────────────────────────────────────────────────────────



  function AmbarCall(opts) {
    this.api = (opts.api || location.origin).replace(/\/$/, '');
    this.initData = opts.initData || '';
    this.as = opts.as || '';
    this.on = opts.on || function () {};

    this.ws = null;
    this.pc = null;
    this.stream = null;      // микрофон, живёт между звонками
    this.cam = null;         // камера — только на время видеозвонка
    this.remote = null;      // что пришло от собеседника
    this.facing = 'user';    // какая камера включена
    this.video = false;      // это видеозвонок
    // Разрешил ли оператор показать камеру. Спрашивают об этом только в
    // разговоре с оператором; в остальных сервер разрешает сразу и сам.
    this.camOk = false;
    this.camGrant = false;   // могу ли я выдавать разрешение (панель оператора)
    this.audio = null;       // куда играет собеседник
    this.call = null;        // {id, peer, dir, order, note, say}
    this.roster = [];
    this.recent = [];        // последние звонки — приходят с сервера
    this.ice = [{urls: 'stun:stun.l.google.com:19302'}];
    this._iceAt = Date.now();
    this._iceTry = 0;
    this.me = '';
    this.kind = '';
    this.defaultTarget = '';
    this.quality = '';       // '', 'good', 'weak', 'bad'
    this._rejoin = false;    // связь потерялась и собирается заново
    this.tones = new Tones();

    this._retry = 0;
    this._closing = false;
    this._gone = false;      // ушли насовсем (quit)
    this._pendingIce = [];
    this._statsT = null;
    this._lastStats = null;
    this._iceRestartT = null;
    this._hideT = null;
    this._wake = null;

    var self = this;
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden && self.call) {
        // Замок берём заново только если экран вообще нужен.
        if (self.video) self._keepAwake(true);
        // Замок экрана система снимает сама, как только страницу спрятали, и
        // обратно не ставит. Вернулись в приложение посреди разговора — берём
        // заново: иначе экран гаснет прямо во время звонка, а вместе с ним на
        // телефоне засыпает и сам разговор.
        // Съёмку после возвращения система иногда будит сама, а иногда
        // закрывает дорожку насовсем — тогда собеседник больше не увидит
        // ничего, сколько ни жди. Закрыли — берём камеру заново.
        var vt = self.cam && self.cam.getVideoTracks()[0];
        if (self.cam && (!vt || vt.readyState !== 'live')) {
          self._camOn().catch(function () {});
        }
      }
    });
  }

  // Несколько строк с устройства в лог сервера. Не логи ради логов: звук
  // ведёт себя по-разному на каждом телефоне, а увидеть его отсюда нельзя —
  // и трижды подряд это кончалось починкой вслепую.
  AmbarCall.prototype._diag = function (text) {
    if ((this._diagN = (this._diagN || 0) + 1) > 12) return;
    this._send({t: 'diag', text: String(text).slice(0, 200)});
  };

  AmbarCall.prototype._emit = function (t, d) {
    try { this.on(t, d || {}); } catch (e) { console.warn('[call]', e); }
  };

  // Разрешение уже давали — приложение может не показывать объяснение снова.
  AmbarCall.prototype.micGranted = function () {
    try { return localStorage.getItem('ambar_mic_ok') === '1'; } catch (e) { return false; }
  };
  // ── куда идёт голос: в трубку у уха или в громкую связь ─────────────────
  //
  // Из страницы этим управляет ровно одна вещь — тип звуковой сессии. Где его
  // нет, переключать нечего: браузер решает сам и решает в пользу громкой
  // связи. Поэтому кнопку «динамик» показываем только там, где она правда
  // работает: мёртвая кнопка хуже отсутствующей.
  //
  // «Трубка» — сессия разговора: система на айфоне ведёт такую в динамик у уха
  // и сама гасит экран, когда телефон подносят к лицу. «Громкая» — обычное
  // поведение по умолчанию, то самое, что было до этой правки.
  // Выбор канала выключен, и это осознанно.
  //
  // На айфоне трубка у уха недостижима: ни выбором устройства вывода, ни типом
  // звуковой сессии — оба отвечают «готово» и не переключают ничего. Причина
  // глубже кода звонка: любой прямой выход веб-аудио в приложении — писк
  // сканера, сирена заказа, разблокировка звука на первом касании — уводит весь
  // звук страницы в громкий динамик до конца сеанса. Убрать их все я пробовал:
  // звук начинает захлёбываться, и это хуже, чем громкая связь.
  //
  // Пока трубка не доказана на живом телефоне, кнопки нет: мёртвая кнопка хуже
  // отсутствующей, а половина работающей функции хуже честного её отсутствия.
  // Проверяется отдельной страницей, не трогая приложение: vendor/audio-test.html
  // Переключения канала нет, и это доказано, а не сдача.
  //
  // Вывести голос в трубку у уха из веб-страницы на этом айфоне нельзя. Тип
  // звуковой сессии (единственный документированный рычаг) объявляли и до
  // запроса микрофона, и с перезапуском записи — система принимает и не
  // переключает. Выбор устройства вывода отвечает «готово» с тем же итогом,
  // хотя устройство Receiver в списке есть. Проверено и в телеграме, и в
  // сафари — значит дело не в телеграме, а в самом вебките.
  //
  // Поэтому кнопки нет: мёртвая кнопка хуже отсутствующей.
  AmbarCall.prototype.canRoute = function () {
    return false;
  };





  // Что этот телефон вообще умеет. Уходит один раз при входе и попадает в лог
  // сервера: гадать о чужом устройстве по памяти — то, за что уже досталось.
  AmbarCall.prototype._env = function () {
    var e = {};
    try {
      e.aus = !!(navigator.audioSession && 'type' in navigator.audioSession);
      e.sink = typeof (document.createElement('audio').setSinkId) === 'function';
      e.wake = !!navigator.wakeLock;
      e.touch = matchMedia('(pointer: coarse)').matches;
      e.w = Math.min(screen.width, screen.height);
      var w = window.Telegram && Telegram.WebApp;
      e.tg = (w && w.platform) || '';
      // Какая версия приложения в руках. Без этого каждый раз приходится
      // гадать, дошла ли до телефона свежая сборка, а страница живёт открытой
      // сутками и обновляется не тогда, когда мы выкатили.
      var sc = document.querySelector('script[src*="ambar-call.js"]');
      e.app = sc ? ((sc.getAttribute('src') || '').split('v=')[1] || '?') : '?';
      e.ver = (w && w.version) || '';
      e.rot = !!(w && typeof w.lockOrientation === 'function');
      e.torch = this.torchOk ? this.torchOk() : false;
      e.facing = this.facing || '';
      e.lamp = !!this._flipping;
    } catch (err) {}
    return e;
  };

  // Телефон это или планшет с компьютером. У трубки есть динамик у уха, у них
  // нет — и по умолчанию там громкая связь.
  AmbarCall.prototype.isPhone = function () {
    try {
      var узкий = Math.min(screen.width, screen.height) <= 500;
      var пальцем = matchMedia('(pointer: coarse)').matches;
      var tg = (window.Telegram && Telegram.WebApp && Telegram.WebApp.platform) || '';
      if (tg === 'tdesktop' || tg === 'macos' || tg === 'web') return false;
      return пальцем && узкий;
    } catch (e) { return false; }
  };

  // Камеру на входящем включаем, только если разрешение уже давали. Иначе
  // системное окно выскочит поверх звенящего звонка — ровно тогда, когда
  // человеку надо нажать «ответить», а не читать вопросы.
  AmbarCall.prototype.camGranted = function () {
    try { return localStorage.getItem('ambar_cam_ok') === '1'; } catch (e) { return false; }
  };
  // Горит ли своя камера прямо сейчас. Единственный источник правды: набор
  // включает её раньше, чем сервер отвечает «звоним», и экран, который в этот
  // момент выставляет своё представление о камере, затирает уже случившееся.
  AmbarCall.prototype.camLive = function () {
    // Поворот камеры — не выключение: на айфоне старая гаснет раньше, чем
    // откроется новая, и в этот зазор честный ответ «нет» был бы враньём
    // по смыслу.
    if (this._flipping) return true;
    return !!(this.cam && this.cam.getVideoTracks().some(function (t) {
      return t.readyState === 'live' && !t.muted;
    }));
  };
  AmbarCall.prototype.micLive = function () {
    // Замолчавшая дорожка (muted) тоже не живая: айфон глушит захват, когда
    // приложение уходило в фон, и обратно сам не включает. Такую дорожку
    // отдавать в звонок нельзя — собеседник слышал бы тишину (13 окт 2026:
    // «я их слышу, а они меня нет»).
    return !!(this.stream && this.stream.getAudioTracks().some(
      function (t) { return t.readyState === 'live' && !t.muted; }));
  };

  // ── сокет ────────────────────────────────────────────────────────────────
  AmbarCall.prototype.connect = function () {
    if (this._gone || (this.ws && this.ws.readyState <= 1)) return;
    this._closing = false;
    var url = this.api.replace(/^http/, 'ws') + '/api/call/ws';
    var self = this;
    var ws;
    try { ws = new WebSocket(url); } catch (e) { this._retryLater(); return; }
    this.ws = ws;

    ws.onopen = function () {
      ws.send(JSON.stringify({t: 'auth', tma: self.initData, as: self.as,
                              env: self._env()}));
    };
    ws.onmessage = function (ev) {
      var m;
      try { m = JSON.parse(ev.data); } catch (e) { return; }
      self._onMessage(m);
    };
    ws.onclose = function () {
      self.ws = null;
      if (self.call) self._teardown('link');
      self._emit('offline');
      if (!self._closing) self._retryLater();
    };
    ws.onerror = function () { try { ws.close(); } catch (e) {} };
  };

  AmbarCall.prototype._retryLater = function () {
    // Растущая пауза: смена длинная, а связь у водителя пропадает в лифте и в
    // подземном паркинге по десять раз за вечер.
    var wait = Math.min(30000, 1000 * Math.pow(2, this._retry++));
    var self = this;
    setTimeout(function () { self.connect(); }, wait);
  };

  AmbarCall.prototype.close = function () {
    this._closing = true;
    this.hangup();
    this._freeMic();
    if (this.ws) { try { this.ws.close(); } catch (e) {} }
  };

  // Уйти насовсем и молча: поверх страницы встала игра скрытого режима. Одного close()
  // мало: он прощается тоном и показывает итог с именем, а пауза перед новым соединением
  // и микрофон, который система ещё не отдала, его переживают.
  AmbarCall.prototype.quit = function () {
    this._gone = true;
    this.on = function () {};
    this.tones.kill();
    this.close();
    this._camOff();        // набор включает камеру раньше, чем появляется звонок
  };

  AmbarCall.prototype._send = function (m) {
    if (this.ws && this.ws.readyState === 1) this.ws.send(JSON.stringify(m));
  };

  AmbarCall.prototype._onMessage = function (m) {
    // Пропуск к ретранслятору живёт десять минут, а соединение с сервером — сутками. Поэтому он
    // приезжает не только при входе, но и с каждым звонком: берём последний.
    if (m.ice && m.ice.length) { this.ice = m.ice; this._iceAt = Date.now(); }
    switch (m.t) {
      case 'ready':
        this._retry = 0;
        this.me = m.me;
        this.kind = m.kind || '';
        this.roster = m.roster || [];
        this.recent = m.recent || [];
        this.defaultTarget = m.peer || '';
        this._emit('ready', m);
        break;

      case 'roster':
        this.roster = m.roster || [];
        this._emit('roster', {roster: this.roster});
        break;

      case 'recent':
        this.recent = m.recent || [];
        this._emit('recent', {recent: this.recent});
        break;

      // Чаты: у человека что-то изменилось. Само содержимое страница спросит у сервера.
      case 'team':
        this._emit('team', m);
        break;

      case 'denied':
        this._emit('denied');
        break;

      case 'ring':                                  // нам звонят
        this.call = {id: m.call, peer: m.frm, dir: 'in', order: m.order || '',
                     kind: m.kind || '', video: !!m.video};
        this.camOk = false; this.camGrant = false;
        this.tones.ring();
        this._emit('ring', this.call);
        break;

      case 'calling':                               // звоним мы
        this.call = {id: m.call, peer: m.to, dir: 'out', order: '', note: m.note || '',
                     video: this.video};
        this.camOk = false; this.camGrant = false;
        this.tones.ringback();
        this._emit('calling', this.call);
        break;

      case 'accepted':                              // нашу трубку сняли
        if (!this.call || this.call.id !== m.call) break;
        this.tones.release();
        this.call.peer = m.by || this.call.peer;
        this._emit('talking', this.call);
        this._startMedia(true);
        break;

      case 'joined':                                // мы сняли трубку
        if (!this.call || this.call.id !== m.call) break;
        this.tones.release();
        this._emit('talking', this.call);
        this._startMedia(false);
        break;

      case 'cancel':                                // взяли на другом устройстве
        if (this.call && this.call.id === m.call) this._teardown('cancel');
        break;

      case 'failed':
        // «Занят» приходит в ответ на попытку набрать во время разговора, и
        // разговор при этом жив. Обнулить call здесь значит потерять трубку:
        // класть будет нечего, а голос продолжит идти.
        if (m.why === 'busy' && this.call) {
          this._emit('failed', {why: m.why, peer: m.peer || '', keep: true});
          break;
        }
        this.call = null;
        this.tones.stop();
        // Набор успел включить камеру и микрофон до того, как выяснилось, что
        // звонок не пройдёт. Гасим: иначе после «занято» глазок камеры горит
        // дальше, хотя никакого звонка нет.
        this._camOff();
        this.video = false;
        if (this.stream) {
          this.stream.getAudioTracks().forEach(function (t) { t.enabled = false; });
        }
        if (m.why === 'busy_them') this.tones.busy(); else this.tones.fail();
        this._emit('failed', {why: m.why, peer: m.peer || ''});
        break;

      case 'end':
        if (this.call && this.call.id === m.call) {
          if (m.say) this.call.say = m.say;
          this._teardown(m.why || 'end');
        }
        break;

      case 'camstate':                              // собеседник включил или выключил камеру
        this._emit('remotecam', {on: !!m.on});
        break;

      // Оператор разрешил показать камеру — или забрал разрешение обратно.
      // Забрал: гасим свою камеру сами, не дожидаясь, пока человек нажмёт.
      // Сервер всё равно перестанет передавать картинку, и висящий глазок при
      // погасшем экране собеседника — худшее из возможных состояний.
      case 'camallow':
        if (m.grant !== undefined) this.camGrant = !!m.grant;
        if (!m.own) {
          this.camOk = !!m.on;
          if (!m.on) this._camOff();
          // Оператор включил камеру за меня — поднимаем её сами. Не дали
          // камеру — останемся голосом, экран узнает от _camOn.
          else if (m.force && this.call && !this.camLive()) {
            this._camOn().catch(function () {});
          }
        }
        this._emit('camallow', {on: !!m.on, own: !!m.own, grant: this.camGrant,
                                force: !!m.force});
        break;

      // Предложение с камерой не пропустили. Такое доходит только до того, кто
      // включил камеру мимо разрешения; гасим и говорим экрану.
      case 'camdenied':
        this._camOff();
        this._emit('camallow', {on: false, denied: true});
        break;

      case 'micstate':                              // и микрофон тоже
        this._emit('remotemic', {on: !!m.on});
        break;

      case 'sdp':
        this._onSdp(m.data);
        break;

      case 'ice':
        this._onIce(m.data);
        break;
    }
  };

  // ── действия ─────────────────────────────────────────────────────────────
  // Разрешить собеседнику показать камеру. Отправляет только панель оператора;
  // у остальных сервер этот пакет не примет, и правильно сделает.
  // force — включить камеру собеседнику самому: его телефон поднимет её без
  // нажатия. Выключение и так выключает: запрет гасит камеру на той стороне.
  AmbarCall.prototype.allowCam = function (on, force) {
    this._send({t: 'camallow', on: !!on, force: !!force});
  };
  // Можно ли мне сейчас включить камеру. Роль собеседника клиент не угадывает:
  // как только трубку сняли, сервер каждой стороне присылает свой ответ, и
  // здесь остаётся только его помнить. Одна правда, и она на сервере.
  AmbarCall.prototype.camAllowed = function () { return !!this.camOk; };
  // Может ли эта сторона выдавать разрешение (панель оператора).
  AmbarCall.prototype.canGrantCam = function () { return !!this.camGrant; };

  AmbarCall.prototype.dial = function (toKey, order, video) {
    var self = this;
    this.video = !!video;
    // Звук будим внутри касания — иначе айфон не даст его вовсе, — но гудеть
    // начинаем только когда звонок и правда пошёл. Раньше гудок стартовал по
    // нажатию, и человек слышал его ещё стоя перед окном «разрешить
    // микрофон»: выходило, что телефон гудит, никуда не звоня.
    this.tones.prime();
    // Элемент, которым потом заиграет голос собеседника, — тоже внутри
    // касания. Раньше он рождался после окна микрофона, уже вне жеста, и на
    // айфоне такой элемент играть не начинал: собеседника не было слышно.
    this._prepAudio();
    return (this.video ? this._micCam() : this._mic()).then(function () {
      self.tones.ringback();
      self._send({t: 'call', to: toKey || self.defaultTarget || '',
                  order: order || '', video: self.video});
    }).catch(function (e) {
      // Не дали микрофон — звонка не будет, и гудеть в пустоту нельзя.
      self.tones.stop();
      throw e;
    });
  };

  AmbarCall.prototype.accept = function () {
    if (!this.call) return Promise.resolve();
    var self = this, id = this.call.id;
    this.tones.prime();
    this._prepAudio();           // см. dial: элемент воспроизведения — внутри касания
    this.video = !!this.call.video;
    return (this.video ? this._micCam() : this._mic())
      .then(function () { self._send({t: 'accept', call: id}); })
      .catch(function (e) {
        // Камеры может не быть или её могут не дать — звонок от этого умирать
        // не должен: продолжаем голосом.
        if (self.video) { self.video = false; self._emit('novideo', {}); }
        self._send({t: 'accept', call: id});
      });
  };

  // Отклонить можно молча или словом. Слово короткое и заранее заготовленное:
  // за рулём набирать нечего, а «занят» и «перезвоню» закрывают почти всё.
  AmbarCall.prototype.reject = function (say) {
    if (!this.call) return;
    this._send({t: 'reject', call: this.call.id, say: say || ''});
    // Своё «отклонить» — не «вам отказали»: ни отбойного тона, ни всплывающей
    // строки «Отклонён» человеку, который сам только что нажал отбой.
    this._teardown('declined');
  };

  AmbarCall.prototype.hangup = function () {
    if (!this.call) return;
    this._send({t: 'bye', call: this.call.id});
    this._teardown('hangup');
  };

  AmbarCall.prototype.mute = function (on) {
    if (!this.stream) return false;
    this.stream.getAudioTracks().forEach(function (t) { t.enabled = !on; });
    // Собеседник обязан знать, что его не слышат: иначе он говорит в пустоту и
    // винит связь. Говорим теми же словами, что и про камеру.
    this._send({t: 'micstate', on: !on});
    return !!on;
  };

  AmbarCall.prototype.muted = function () {
    return !!(this.stream && this.stream.getAudioTracks().some(
      function (t) { return !t.enabled; }));
  };

  // ── микрофон ─────────────────────────────────────────────────────────────
  // Микрофон и камеру просим только здесь. Система отдаёт их не сразу: успели за это
  // время уйти насовсем — гасим тут же, иначе они горели бы под игрой.
  AmbarCall.prototype._media = function (want) {
    var self = this;
    if (this._gone) return Promise.reject(new Error('gone'));
    return navigator.mediaDevices.getUserMedia(want).then(function (s) {
      if (!self._gone) return s;
      s.getTracks().forEach(function (t) { try { t.stop(); } catch (e) {} });
      throw new Error('gone');
    });
  };

  // Отдельная кнопка «разрешить» на экране связи зовёт сюда же: разрешение
  // спрашивается в спокойный момент, а не когда телефон уже звонит.
  // Спрашиваем СРАЗУ и микрофон, и камеру — одним окном. Раньше микрофон
  // просили здесь, а камеру потом, при первом видеозвонке: человек видел два
  // разных окна в разное время и справедливо считал, что его переспрашивают.
  // Видеодорожку тут же гасим — камера между звонками гореть не должна, но
  // разрешение на неё в этом сеансе уже получено и больше не спросится.
  AmbarCall.prototype.warmMic = function () {
    var self = this;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      this._emit('nomic', {why: 'unsupported'});
      return Promise.reject(new Error('no getUserMedia'));
    }
    return this._media({
      audio: {echoCancellation: true, noiseSuppression: true, autoGainControl: true},
      video: {facingMode: 'user'}
    }).then(function (s) {
      s.getVideoTracks().forEach(function (t) { try { t.stop(); } catch (e) {} });
      var only = new MediaStream(s.getAudioTracks());
      self.stream = only;
      self._wireMic();
      self._prepAudio();
      try { localStorage.setItem('ambar_mic_ok', '1'); } catch (e) {}
      try { localStorage.setItem('ambar_cam_ok', '1'); } catch (e) {}
      self._emit('mic', {ok: true});
      return only;
    }).catch(function () {
      // Камеру могли не дать, а микрофон дать — это рабочий случай, звонок
      // голосом должен состояться.
      return self._mic();
    });
  };

  // Микрофон и камера — ОДНИМ запросом.
  //
  // Раньше видеозвонок просил их по очереди: сначала микрофон, потом камеру.
  // Для системы это два разных запроса, и человек видел два окна подряд —
  // ровно то, что бесит. Просить сразу оба — единственный способ обойтись
  // одним окном, и по той же причине их надо просить как можно реже: чем
  // меньше запросов, тем меньше окон.
  AmbarCall.prototype._micCam = function () {
    var self = this;
    var камЖива = !!(this.cam && this.cam.getVideoTracks().some(function (t) {
      return t.readyState === 'live';
    }));
    // Просим ровно то, чего не хватает. Лишний запрос — это лишнее окно, даже
    // когда разрешение уже дано: система показывает его на каждый вызов.
    if (this.micLive() && камЖива) return Promise.resolve(this.stream);
    if (this.micLive()) {
      return this._camOn().then(function () { return self.stream; })
                          .catch(function () {
                            self._emit('novideo', {});
                            self.video = false;
                            return self.stream;
                          });
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      this._emit('nomic', {why: 'unsupported'});
      return Promise.reject(new Error('no getUserMedia'));
    }
    this.facing = this.facing || 'user';
    return this._media({
      audio: {echoCancellation: true, noiseSuppression: true, autoGainControl: true},
      video: {facingMode: this.facing, width: {ideal: 640}, height: {ideal: 480},
              frameRate: {ideal: 20, max: 24}}
    }).then(function (s) {
      var зв = s.getAudioTracks(), кар = s.getVideoTracks();
      if (self.stream && self.stream !== s) {
        self.stream.getAudioTracks().forEach(function (t) { try { t.stop(); } catch (e) {} });
      }
      self.stream = new MediaStream(зв);
      self._wireMic();
      self._prepAudio();
      try { localStorage.setItem('ambar_mic_ok', '1'); } catch (e) {}
      try { localStorage.setItem('ambar_cam_ok', '1'); } catch (e) {}
      self._emit('mic', {ok: true});
      if (кар.length) {
        self.cam = new MediaStream(кар);
        self.video = true;
        self._wireCam(кар[0]);
        var sn = self._vsender();
        if (sn) { sn.replaceTrack(кар[0]); self._capVideo(); }
        self._emit('cam', {on: true, facing: self.facing, stream: self.cam});
        self._send({t: 'camstate', on: true});
      }
      return self.stream;
    }).catch(function (err) {
      // Камеру могли не дать, а микрофон дать — звонок голосом должен состояться.
      self._emit('novideo', {});
      self.video = false;
      return self._mic();
    });
  };

  AmbarCall.prototype._mic = function () {
    var self = this;
    if (this.micLive()) {                      // уже есть — просто включаем
      this.stream.getAudioTracks().forEach(function (t) { t.enabled = true; });
      return Promise.resolve(this.stream);
    }
    if (this.stream) {
      // Дорожка умерла или замолчала между звонками — берём микрофон заново.
      var old = this.stream.getAudioTracks()[0];
      this._diag('mic reacquire: ' + (old ? old.readyState + (old.muted ? '/muted' : '') : 'none'));
      this.stream.getTracks().forEach(function (t) { try { t.stop(); } catch (e) {} });
      this.stream = null;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      this._emit('nomic', {why: 'unsupported'});
      return Promise.reject(new Error('no getUserMedia'));
    }
    return this._media({
      audio: {echoCancellation: true, noiseSuppression: true, autoGainControl: true}
    }).then(function (s) {
      self.stream = s;
      self._wireMic();
      try { localStorage.setItem('ambar_mic_ok', '1'); } catch (e) {}
      self._prepAudio();
      // Имена устройств вывода видны только после разрешения микрофона —
      // значит искать трубку надо здесь, задолго до первого звонка.
      self._emit('mic', {ok: true});
      return s;
    }).catch(function (err) {
      var why = (err && err.name) || 'error';
      if (why === 'NotAllowedError') { try { localStorage.removeItem('ambar_mic_ok'); } catch (e) {} }
      self._emit('nomic', {why: why});
      throw err;
    });
  };

  // Дорожка микрофона тоже рассказывает о себе. Айфон глушит её, когда
  // приложение ушло в фон или систему перебил другой звук, и обратно не
  // включает: собеседник слышит тишину, а человек говорит дальше. Замолчала
  // посреди разговора — берём микрофон заново и подменяем дорожку в
  // соединении, не кладя трубку.
  AmbarCall.prototype._wireMic = function () {
    var self = this, t = this.stream && this.stream.getAudioTracks()[0];
    if (!t) return;
    t.onmute = function () {
      if (!self.call) return;
      self._diag('mic muted in call');
      self._send({t: 'micstate', on: false});
      self._remic();
    };
    t.onunmute = function () {
      if (!self.call) return;
      self._send({t: 'micstate', on: !self.muted()});
    };
    t.onended = function () {
      if (!self.call) return;
      self._diag('mic ended in call');
      self._remic();
    };
  };

  AmbarCall.prototype._remic = function () {
    var self = this, now = Date.now();
    if (this._remicAt && now - this._remicAt < 3000) return;   // не чаще раза в три секунды
    this._remicAt = now;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return;
    this._media({
      audio: {echoCancellation: true, noiseSuppression: true, autoGainControl: true}
    }).then(function (s) {
      var nt = s.getAudioTracks()[0];
      if (!nt) return;
      var wasMuted = self.muted();
      var old = self.stream;
      self.stream = s;
      self._wireMic();
      nt.enabled = !wasMuted;
      var pc = self.pc;
      var sn = pc && pc.getSenders().find(function (x) { return x.track && x.track.kind === 'audio'; });
      if (!sn && pc) sn = pc.getSenders().find(function (x) { return !x.track; });
      var p = sn ? sn.replaceTrack(nt) : Promise.resolve();
      return p.then(function () {
        if (old) old.getTracks().forEach(function (t) { try { t.stop(); } catch (e) {} });
        self._diag('mic reacquired, ' + (sn ? 'track replaced' : 'no sender'));
        self._send({t: 'micstate', on: !self.muted()});
        self._emit('mic', {ok: true});
      });
    }).catch(function (e) {
      self._diag('mic reacquire failed: ' + ((e && e.name) || e));
    });
  };

  // Кто в соединении отправляет картинку.
  //
  // Искать его по своей дорожке нельзя, и это была не мелочь: выключение
  // камеры ставит отправителю пустую дорожку, поиск после этого не находит
  // ничего, и включение добавляло в соединение ВТОРУЮ картинку вместо
  // возврата первой. Соединение при этом надо пересобирать, а пересобирать
  // его некому — камера загоралась на своём экране и больше никогда не
  // доходила до собеседника. Насмерть, до конца разговора.
  //
  // Место для картинки в соединении одно и никуда не девается, даже когда
  // дорожки в нём нет. По нему и ищем.
  AmbarCall.prototype._vsender = function () {
    var pc = this.pc;
    if (!pc) return null;
    if (pc.getTransceivers) {
      var t = pc.getTransceivers().find(function (x) {
        // Свой отправитель с картинкой — он и нужен.
        if (x.sender && x.sender.track && x.sender.track.kind === 'video') return true;
        // Чужая картинка тоже создаёт трансивер, но если он заведён под
        // чужую камеру, он работает только на приём. Положить в него свою
        // дорожку можно — доедет она при этом до собеседника или нет, никого
        // уже не волнует: направление осталось «только слушаю». Такой не берём,
        // пусть дорожка заводит себе отправляющий.
        return x.receiver && x.receiver.track && x.receiver.track.kind === 'video'
            && x.direction !== 'recvonly' && x.direction !== 'inactive';
      });
      if (t && t.sender) return t.sender;
    }
    return pc.getSenders().find(function (x) {
      return x.track && x.track.kind === 'video';
    }) || null;
  };

  // Дорожка камеры сама рассказывает о себе: система останавливает съёмку
  // молча, и без этого у собеседника оставался бы замерший кадр.
  //
  // Говорит только ТЕКУЩАЯ дорожка. Поворот берёт новую и останавливает
  // старую — остановка это тоже «съёмка кончилась», и без проверки старая
  // успевала доложить «камеру выключили» уже после того, как новая заработала.
  AmbarCall.prototype._wireCam = function (track) {
    var self = this;
    var своя = function () {
      // Во время поворота камеры молчим. Айфон держит включённой одну камеру
      // за раз: когда просят вторую, первая гаснет — и гаснет ДО того, как
      // придёт новая, пока self.cam ещё указывает на старый поток. Проверки
      // «моя ли дорожка» тут мало, она отвечает «моя», и наружу уходило
      // «камера выключена» — при том, что человек её всего лишь повернул.
      if (self._flipping) return false;
      return !!(self.cam && self.cam.getVideoTracks().indexOf(track) >= 0);
    };
    track.onmute = track.onunmute = function () {
      if (!своя()) return;
      var live = track.readyState === 'live' && !track.muted;
      self._send({t: 'camstate', on: live});
      self._emit('cam', {on: live, facing: self.facing});
    };
    track.onended = function () {
      if (!своя()) return;
      self._send({t: 'camstate', on: false});
      self._emit('cam', {on: false, facing: self.facing});
    };
  };

  // Камера живёт только на время разговора — в отличие от микрофона её держать
  // между звонками нельзя: горящий глазок весь день пугает не зря.
  AmbarCall.prototype._camOn = function (facing) {
    var self = this;
    // Камера уже горит — второй раз её просить нельзя: у системы это новый
    // поток, старый при этом останется гореть навсегда. Так бывает, когда на
    // входящем показали себя, а потом сняли трубку: включение идёт дважды.
    var cur = !facing && this.cam && this.cam.getVideoTracks()[0];
    if (cur && cur.readyState === 'live') {
      var sn = this._vsender();
      if (sn && sn.track !== cur) { sn.replaceTrack(cur); this._capVideo(); }
      this.video = true;
      this._emit('cam', {on: true, facing: this.facing, stream: this.cam});
      this._send({t: 'camstate', on: true});
      return Promise.resolve(this.cam);
    }
    this.facing = facing || this.facing || 'user';
    return this._media({
      video: {facingMode: this.facing, width: {ideal: 640}, height: {ideal: 480},
              frameRate: {ideal: 20, max: 24}}
    }).then(function (s) {
      var track = s.getVideoTracks()[0];
      if (!track) throw new Error('no camera');
      self.cam = s;
      self.video = true;
      // Уход из телеграма в другое приложение разговор не рвёт — звук идёт
      // дальше, — но съёмку система останавливает, и делает это молча.
      // Собеседник в этот момент видит, как картинка просто пропала: ни
      // замершего кадра, ни перечёркнутой камеры, ничего.
      //
      // Своя дорожка про это честно сообщает (mute/unmute), в отличие от
      // чужой, на которую полагаться нельзя. Поэтому слушаем свою и говорим
      // собеседнику словами — теми же словами, что и при нажатии кнопки.
      self._wireCam(track);
      // Соединение уже собрано — просто подменяем дорожку, без пересборки.
      var sender = self._vsender();
      if (sender) { sender.replaceTrack(track); self._capVideo(); }
      else if (self.pc) {
        // Новой дорожке места в соединении ещё нет — значит, надо
        // договариваться заново, иначе собеседник её не увидит. Именно здесь,
        // а не по общему событию о переговорах: то срабатывает и посреди
        // первого соединения, и вебкит на этом кладёт весь звонок.
        self.pc.addTrack(track, self.stream || s); self._capVideo();
        self._negotiate();
      }
      self._emit('cam', {on: true, facing: self.facing, stream: s});
      self._send({t: 'camstate', on: true});
      return s;
    });
  };

  AmbarCall.prototype._camOff = function () {
    if (!this.cam) return;
    this.cam.getTracks().forEach(function (t) { try { t.stop(); } catch (e) {} });
    this.cam = null;
    var sender = this._vsender();
    if (sender) { try { sender.replaceTrack(null); } catch (e) {} }
    // Говорим собеседнику словами. На замолкание дорожки полагаться нельзя:
    // после replaceTrack(null) у него просто перестают идти кадры, событие
    // приходит не во всех браузерах, и на экране висит замерший кадр.
    this._send({t: 'camstate', on: false});
    this._emit('cam', {on: false});
  };

  // Выключить и включить свою камеру посреди разговора.
  AmbarCall.prototype.camera = function (on) {
    if (on && !this.camAllowed()) {
      this._emit('camallow', {on: false, need: true});
      return Promise.resolve();
    }
    if (on) return this._camOn().catch(function () {});
    this._camOff();
    return Promise.resolve();
  };

  // Переднюю на заднюю и обратно: показать полку или подъезд удобнее задней.
  // ── громкость ────────────────────────────────────────────────────────────
  // Насколько громко говорят — своя дорожка и чужая. Берём из статистики
  // соединения, а не из веб-аудио: на айфоне чужой поток веб-аудио отдаёт
  // тишиной, я это уже проверял на ушном динамике. Здесь же цифра приходит от
  // самого соединения и одинаково работает везде, где оно вообще есть.
  AmbarCall.prototype.levels = function () {
    var pc = this.pc;
    if (!pc || !pc.getStats) return Promise.resolve({me: 0, peer: 0});
    return pc.getStats().then(function (rep) {
      var me = 0, peer = 0;
      rep.forEach(function (o) {
        if (typeof o.audioLevel !== 'number') return;
        if (o.type === 'media-source' && o.kind === 'audio') me = o.audioLevel;
        else if (o.type === 'inbound-rtp' && o.kind === 'audio') peer = o.audioLevel;
        else if (o.type === 'track' && o.remoteSource === false) me = o.audioLevel;
        else if (o.type === 'track' && o.remoteSource === true) peer = o.audioLevel;
      });
      return {me: me, peer: peer};
    }).catch(function () { return {me: 0, peer: 0}; });
  };

  // ── фонарик ──────────────────────────────────────────────────────────────
  // Настоящая вспышка есть только у задней камеры: у фронтальной её нет ни на
  // одном телефоне, и там светят экраном — это делает уже сам экран звонка.
  // Айфон пускает к вспышке из веба начиная с iOS 17.4, но верить на слово
  // нельзя: в вебвью телеграма может быть иначе. Поэтому спрашиваем у самой
  // дорожки, а не у списка версий.
  AmbarCall.prototype.torchOk = function () {
    try {
      var t = this.cam && this.cam.getVideoTracks()[0];
      if (!t || !t.getCapabilities) return false;
      var c = t.getCapabilities();
      return !!(c && c.torch);
    } catch (e) { return false; }
  };

  AmbarCall.prototype.torchTrack = function () {
    try { return (this.cam && this.cam.getVideoTracks()[0]) || null; } catch (e) { return null; }
  };

  AmbarCall.prototype.torch = function (on) {
    var t = this.torchTrack();
    if (!t || !t.applyConstraints) return Promise.reject(new Error('нет дорожки'));
    // Гасить можно всегда: погасить то, чего нет, — не ошибка.
    if (on && !this.torchOk()) return Promise.reject(new Error('нет вспышки'));
    // Ступени у света общие со сканером (vendor/ambar-torch.js): у самой
    // вспышки яркости нет, убавляется свет в кадре.
    if (window.AmbarTorch) {
      return window.AmbarTorch.apply(t, on).then(function (ok) {
        if (!ok) throw new Error('вспышка не отозвалась');
        return !!on;
      });
    }
    return t.applyConstraints({advanced: [{torch: !!on}]}).then(function () { return !!on; });
  };

  AmbarCall.prototype.flip = function () {
    var next = this.facing === 'user' ? 'environment' : 'user';
    var old = this.cam;
    var self = this;
    this._flipping = true;
    return this._camOn(next).then(function (s) {
      self._flipping = false;
      if (old && old !== s) old.getTracks().forEach(function (t) { try { t.stop(); } catch (e) {} });
      return s;
    }).catch(function () {
      self._flipping = false;
      self.facing = self.facing === 'user' ? 'environment' : 'user';
      // Повернуть не вышло — а старую камеру система уже могла погасить.
      // Молчали мы только на время поворота; если камеры теперь и правда нет,
      // сказать об этом надо честно и сейчас.
      var t = self.cam && self.cam.getVideoTracks()[0];
      if (!(t && t.readyState === 'live' && !t.muted)) {
        self.video = false;
        self._send({t: 'camstate', on: false});
        self._emit('cam', {on: false, facing: self.facing});
      }
    });
  };

  // Потолок битрейта картинки. Без него видео на 4G съедает канал и первым
  // страдает голос — а голос в работе важнее.
  AmbarCall.prototype._capVideo = function () {
    var pc = this.pc;
    if (!pc) return;
    pc.getSenders().forEach(function (s) {
      if (!s.track || s.track.kind !== 'video' || !s.getParameters) return;
      try {
        var p = s.getParameters();
        p.encodings = p.encodings && p.encodings.length ? p.encodings : [{}];
        p.encodings[0].maxBitrate = VIDEO_MAX_KBPS * 1000;
        p.encodings[0].maxFramerate = 24;
        s.setParameters(p);
      } catch (e) {}
    });
  };

  // Элемент воспроизведения создаём внутри касания: айфон пускает звук только
  // у того элемента, чей play() случился по жесту человека.
  // Элемент, которым играет голос собеседника.
  //
  // Именно audio, а не video: айфон считает видео обычным воспроизведением и
  // ведёт его в громкий динамик, а ушной оставляет разговорному звуку. И
  // остаётся в разметке видимым в один пиксель — спрятанному display:none
  // система фонового звука не даёт.
  AmbarCall.prototype._makeAudio = function () {
    var self = this;
    var a = document.createElement('audio');
    a.autoplay = true; a.muted = false; a.volume = 1;
    a.setAttribute('playsinline', '');
    a.style.cssText = 'position:fixed;left:0;bottom:0;width:1px;height:1px;' +
                      'opacity:.01;pointer-events:none;z-index:-1';
    // Система прерывает воспроизведение сама: чужой сигнал, смена выхода,
    // перерыв. Элемент после этого сам не возвращается — возвращаем мы, иначе
    // разговор беззвучно умирает на ровном месте. Канал отсюда не трогаем.
    a.addEventListener('pause', function () {
      if (!self.call || self.audio !== a || !a.srcObject) return;
      setTimeout(function () {
        if (self.call && self.audio === a && a.srcObject && a.paused) self._resume();
      }, 120);
    });
    document.body.appendChild(a);
    return a;
  };

  AmbarCall.prototype._prepAudio = function () {
    if (!this.audio) this.audio = this._makeAudio();
    try { this.audio.play().catch(function () {}); } catch (e) {}
  };

  // Запустить голос собеседника. До 13 окт 2026 этой функции не существовало:
  // её звали из ontrack и из обработчика паузы, вызов падал исключением, и
  // элемент играл только если айфон соизволил сам — тот, кто взял трубку из
  // телеграма на свежей странице, собеседника не слышал.
  //
  // Айфон отказывает (NotAllowedError), если элемент не был «разбужен» жестом:
  // тогда ждём любого касания экрана и пробуем снова, а экрану говорим
  // «needtap» — пусть попросит нажать.
  AmbarCall.prototype._resume = function () {
    var self = this, a = this.audio;
    if (!a || !a.srcObject) return;
    var p;
    try { p = a.play(); } catch (e) { p = Promise.reject(e); }
    if (!p || !p.then) return;
    p.then(function () {
      if (self._needTap) { self._needTap = false; self._emit('needtap', {on: false}); }
    }).catch(function (e) {
      var why = (e && e.name) || String(e);
      self._diag('play blocked: ' + why);
      if (why === 'NotAllowedError' && !self._needTap) {
        self._needTap = true;
        self._emit('needtap', {on: true});
        var once = function () {
          document.removeEventListener('touchend', once, true);
          document.removeEventListener('click', once, true);
          if (self.call && self.audio && self.audio.srcObject) self._resume();
        };
        document.addEventListener('touchend', once, true);
        document.addEventListener('click', once, true);
      }
    });
  };


  AmbarCall.prototype._freeMic = function () {
    if (!this.stream) return;
    this.stream.getTracks().forEach(function (t) { try { t.stop(); } catch (e) {} });
    this.stream = null;
    this._emit('mic', {ok: false});
  };



  // ── четыре смайлика ──────────────────────────────────────────────────────
  //
  // Голос и картинка шифруются всегда — иначе вебртc соединение не соберёт.
  // Но ключами телефоны меняются ЧЕРЕЗ наш сервер, и тот, у кого есть доступ к
  // серверу, теоретически может подменить их и встать посередине. От этого
  // шифрование само по себе не спасает — спасает сверка.
  //
  // Считаем отпечатки обоих ключей, складываем в одном и том же порядке (иначе
  // у сторон вышло бы разное) и превращаем в четыре смайлика. Подменили ключи —
  // отпечатки другие, и смайлики у собеседников разойдутся. Совпали — между
  // вами никого нет, и это уже не зависит от сервера вовсе.
  var СМАЙЛЫ = ('\u{1F600}\u{1F605}\u{1F602}\u{1F923}\u{1F60A}\u{1F60D}\u{1F929}\u{1F60E}' +
                '\u{1F914}\u{1F92F}\u{1F634}\u{1F973}\u{1F607}\u{1F920}\u{1F978}\u{1F63A}' +
                '\u{1F436}\u{1F431}\u{1F98A}\u{1F43B}\u{1F43C}\u{1F428}\u{1F42F}\u{1F981}' +
                '\u{1F42E}\u{1F437}\u{1F438}\u{1F435}\u{1F414}\u{1F427}\u{1F989}\u{1F984}' +
                '\u{1F41D}\u{1F98B}\u{1F422}\u{1F419}\u{1F980}\u{1F42C}\u{1F433}\u{1F988}' +
                '\u{1F335}\u{1F332}\u{1F340}\u{1F338}\u{1F33B}\u{1F308}\u{2B50}\u{1F525}' +
                '\u{1F4A7}\u{1F34E}\u{1F34C}\u{1F347}\u{1F353}\u{1F352}\u{1F351}\u{1F355}' +
                '\u{1F354}\u{1F32E}\u{1F366}\u{1F369}\u{1F36A}\u{2615}\u{26BD}\u{1F3B8}'
                ).match(/./gu) || [];

  function _fp(sdp) {
    var m = /a=fingerprint:sha-256 ([0-9A-Fa-f:]+)/.exec(sdp || '');
    return m ? m[1].toUpperCase() : '';
  }

  AmbarCall.prototype._safety = function () {
    var self = this, pc = this.pc;
    if (!pc || !window.crypto || !crypto.subtle) return;
    var свой = _fp(pc.currentLocalDescription && pc.currentLocalDescription.sdp);
    var чужой = _fp(pc.currentRemoteDescription && pc.currentRemoteDescription.sdp);
    if (!свой || !чужой) return;
    // Порядок один и тот же у обеих сторон — иначе смайлики разошлись бы даже
    // без злоумышленника.
    var строка = [свой, чужой].sort().join('|');
    crypto.subtle.digest('SHA-256', new TextEncoder().encode(строка)).then(function (b) {
      var байты = new Uint8Array(b), из = [];
      for (var i = 0; i < 4; i++) из.push(СМАЙЛЫ[байты[i] % СМАЙЛЫ.length]);
      self.safety = из;
      self._emit('safety', {emoji: из});
    }).catch(function () {});
  };

  AmbarCall.prototype._startMedia = function (isCaller) {
    var self = this;
    var pc = new RTCPeerConnection({iceServers: this.ice});
    this.pc = pc;
    this._pendingIce = [];
    this._isCaller = isCaller;

    if (this.stream) {
      this.stream.getAudioTracks().forEach(function (t) {
        t.enabled = true;
        pc.addTrack(t, self.stream);
        self._diag('mic track ' + t.readyState + (t.muted ? '/muted' : '') + ', audio el ' + (self.audio ? 'ok' : 'NONE'));
      });
    } else {
      this._diag('no mic stream: recvonly');
      // Микрофон не дали, но слышать собеседника человек всё равно должен, и
      // соединение обязано собраться. Без этого разговор просто рвался бы на
      // ровном месте: своей дорожки нет, добавлять нечего, дальше исключение.
      try { pc.addTransceiver('audio', {direction: 'recvonly'}); } catch (e) {}
    }
    if (this.cam) this.cam.getVideoTracks().forEach(function (t) { pc.addTrack(t, self.cam); });

    pc.ontrack = function (e) {
      // Дорожку могут прислать и без потока — тогда собираем поток сами.
      // Раньше такой звонок молча оставался без звука: выходили отсюда сразу,
      // и голос собеседника было некуда положить.
      var st = (e.streams && e.streams[0]) || new MediaStream([e.track]);
      if (!st) return;
      self.remote = st;
      // Звук всегда в свой элемент: видео может быть выключено, а слышать надо.
      if (self.audio && e.track.kind === 'audio') {
        self.audio.srcObject = st;
        // Только запускаем. Канал переключит событие «пошёл звук» — приход
        // дорожки ещё не значит, что её слышно, а переключать системе нечего,
        // пока звук не идёт на самом деле.
        self._resume();
      }
      if (e.track.kind === 'video') {
        self.video = true;
        // Собеседник может выключить камеру посреди разговора — дорожка при
        // этом не исчезает, она «замолкает». Ловим это, чтобы вернуть
        // голосовой вид, а не показывать замерший кадр.
        var t = e.track;
        var say = function () { self._emit('remotecam', {on: !t.muted && t.readyState === 'live'}); };
        t.onmute = say; t.onunmute = say; t.onended = say;
        setTimeout(say, 300);
      }
      self._emit('stream', {stream: st, kind: e.track.kind});
    };
    pc.onicecandidate = function (e) {
      if (e.candidate) self._send({t: 'ice', data: e.candidate});
    };
    pc.onconnectionstatechange = function () {
      var st = pc.connectionState;
      self._emit('net', {state: st});
      if (st === 'connected') {
        clearTimeout(self._iceRestartT);
        self._safety();          // ключи сверены — можно показать смайлики
        self._quality('good');
        self._rejoining(false);  // если собирались заново — собрались
        self._pathDiag();        // каким путём пошёл звук — в журнал
      }
      // Разрыв в тоннеле или в лифте — не повод класть трубку. Даём связи
      // собраться заново и только потом сдаёмся.
      if (st === 'disconnected') {
        self._quality('bad');
        self._rejoining(true);
        clearTimeout(self._iceRestartT);
        self._iceRestartT = setTimeout(function () { self._restartIce(); }, ICE_RESTART_AFTER);
      }
      if (st === 'failed') {
        self._quality('bad');
        self._rejoining(true);
        self._restartIce();
      }
    };

    this._watchQuality();
    // Экран держим включённым только там, где на него смотрят: в видеозвонке.
    // В голосовом он гаснет сам, как и положено телефону.
    this._keepAwake(!!this.video);
    // Сразу сообщаем, есть ли у нас картинка: собеседник должен знать это с
    // первой секунды, а не после первого переключения.
    this._send({t: 'camstate', on: !!this.cam});
    this._send({t: 'micstate', on: !this.muted()});

    this._capVideo();

    if (isCaller) {
      pc.createOffer().then(function (o) { return pc.setLocalDescription(o); })
        .then(function () { self._send({t: 'sdp', data: pc.localDescription}); })
        .catch(function (e) { console.warn('[call] offer', e); });
    }
  };

  // Каким путём идёт звук: напрямую, через внешний адрес или через TURN. Одна
  // строка в журнале сервера после соединения — чтобы «они меня не слышат»
  // можно было разбирать по записи, а не по догадкам.
  AmbarCall.prototype._pathDiag = function () {
    var self = this, pc = this.pc;
    if (!pc || !pc.getStats) return;
    pc.getStats().then(function (rep) {
      var pair = null, byId = {};
      rep.forEach(function (r) { byId[r.id] = r; });
      rep.forEach(function (r) {
        if (r.type === 'transport' && r.selectedCandidatePairId) pair = byId[r.selectedCandidatePairId];
      });
      if (!pair) rep.forEach(function (r) { if (r.type === 'candidate-pair' && (r.selected || r.nominated) && r.state === 'succeeded') pair = pair || r; });
      if (!pair) return;
      var l = byId[pair.localCandidateId] || {}, r2 = byId[pair.remoteCandidateId] || {};
      self._diag('path ' + (l.candidateType || '?') + '/' + (r2.candidateType || '?') + ' ' + (l.protocol || '') +
                 (l.candidateType === 'relay' || r2.candidateType === 'relay' ? ' via TURN' : ''));
    }).catch(function () {});
  };

  // Пропуск к ретранслятору живёт десять минут, разговор — дольше. По просроченному связь на сотовой не
  // пересобрать, а просить новый, когда она уже пропала, поздно: обновляем заранее, пока разговор идёт.
  AmbarCall.prototype._freshIce = function () {
    var self = this, pc = this.pc, now = Date.now();
    if (!pc || now - this._iceAt < ICE_STALE || now - this._iceTry < 20000) return;
    this._iceTry = now;
    fetch(this.api + '/api/call/ice').then(function (r) { return r.json(); }).then(function (d) {
      if (!d || !d.ice || !d.ice.length) return;
      self.ice = d.ice;
      self._iceAt = Date.now();
      if (self.pc === pc) pc.setConfiguration({iceServers: d.ice});
    }).catch(function () {});
  };

  // Пересборка связи без потери разговора: та же сессия, новые кандидаты.
  AmbarCall.prototype._restartIce = function () {
    var pc = this.pc, self = this;
    if (!pc || !this._isCaller || pc.connectionState === 'connected') return;
    try {
      pc.createOffer({iceRestart: true})
        .then(function (o) { return pc.setLocalDescription(o); })
        .then(function () { self._send({t: 'sdp', data: pc.localDescription}); })
        .catch(function () {});
    } catch (e) {}
  };

  // Договориться заново. Кто звонил — тот и предлагает; если предложения
  // столкнулись, уступает отвечающий. Так делают все, кто дожил до второй
  // дорожки в звонке.
  AmbarCall.prototype._negotiate = function () {
    var pc = this.pc, self = this;
    // Пока первый обмен не закончен, лезть со вторым нельзя.
    if (!pc || pc.signalingState !== 'stable' || !pc.remoteDescription) return;
    this._making = true;
    pc.createOffer()
      .then(function (o) { return pc.setLocalDescription(o); })
      .then(function () { self._send({t: 'sdp', data: pc.localDescription}); })
      .catch(function (e) { console.warn('[call] переговоры', e); })
      .then(function () { self._making = false; });
  };

  AmbarCall.prototype._onSdp = function (sdp) {
    if (!this.pc || !sdp) return;
    var self = this, pc = this.pc;
    // Столкновение предложений: оба заговорили разом. Звонящий стоит на своём,
    // отвечающий откатывает своё и слушает — иначе связь встаёт колом.
    var вежливый = !this._isCaller;
    var столкновение = sdp.type === 'offer' &&
                       (this._making || pc.signalingState !== 'stable');
    if (столкновение && !вежливый) return;
    var готово = столкновение
      ? Promise.all([pc.setLocalDescription({type: 'rollback'}),
                     pc.setRemoteDescription(sdp)])
      : pc.setRemoteDescription(sdp);
    готово.then(function () {
      // Кандидаты умеют обгонять описание — те, что пришли раньше, ждали здесь.
      self._pendingIce.forEach(function (c) {
        self.pc.addIceCandidate(c).catch(function () {});
      });
      self._pendingIce = [];
      if (sdp.type === 'offer') {
        return self.pc.createAnswer().then(function (a) {
          return self.pc.setLocalDescription(a);
        }).then(function () {
          self._send({t: 'sdp', data: self.pc.localDescription});
        });
      }
    }).catch(function (e) { console.warn('[call] sdp', e); });
  };

  AmbarCall.prototype._onIce = function (c) {
    if (!this.pc || !c) return;
    if (!this.pc.remoteDescription || !this.pc.remoteDescription.type) {
      this._pendingIce.push(c);
      return;
    }
    this.pc.addIceCandidate(c).catch(function () {});
  };

  // ── качество связи ───────────────────────────────────────────────────────
  // Водитель на 4G в подземном паркинге должен видеть, что связь плохая, а не
  // думать, что собеседник замолчал.
  AmbarCall.prototype._watchQuality = function () {
    var self = this;
    clearInterval(this._statsT);
    this._lastStats = null;
    this._statsT = setInterval(function () {
      if (!self.pc) return;
      self._freshIce();
      self.pc.getStats().then(function (rep) {
        var inb = null;
        rep.forEach(function (r) { if (r.type === 'inbound-rtp' && r.kind === 'audio') inb = r; });
        if (!inb) return;
        var prev = self._lastStats;
        self._lastStats = {lost: inb.packetsLost || 0, got: inb.packetsReceived || 0,
                           jitter: inb.jitter || 0};
        if (!prev) return;
        var dLost = self._lastStats.lost - prev.lost;
        var dGot = self._lastStats.got - prev.got;
        if (dGot <= 0) { self._quality('bad'); return; }   // тишина в трубке
        var loss = dLost / (dLost + dGot);
        var jit = self._lastStats.jitter;
        self._quality(loss > 0.12 || jit > 0.12 ? 'bad'
                    : loss > 0.03 || jit > 0.05 ? 'weak' : 'good');
      }).catch(function () {});
    }, STATS_EVERY);
  };

  // Потерянная связь — ещё не конец разговора. Пока она собирается заново,
  // человек слышит тихую ноту и видит это на экране; вернулась — короткий
  // подъём вверх, и разговор продолжается. Класть трубку сразу нельзя: в
  // лифте и в тоннеле связь пропадает на секунды.
  AmbarCall.prototype._rejoining = function (on) {
    on = !!on;
    if (on === !!this._rejoin) return;
    this._rejoin = on;
    if (on) this.tones.rejoin();
    else this.tones.back();
    this._emit('rejoining', {on: on});
  };

  AmbarCall.prototype._quality = function (q) {
    if (this.quality === q) return;
    this.quality = q;
    this._emit('quality', {quality: q});
  };

  // Экран не должен гаснуть посреди разговора: телефон в руке у уха, а
  // погасший экран в вебвью означает остановленный звонок.
  AmbarCall.prototype._keepAwake = function (on) {
    var self = this;
    if (on) {
      try {
        if (navigator.wakeLock && !this._wake) {
          navigator.wakeLock.request('screen').then(function (w) {
            self._wake = w;
            // Систему просить дважды нельзя, а снимает она молча — поэтому
            // отпущенный замок сразу забываем, чтобы взять новый было можно.
            w.addEventListener('release', function () {
              if (self._wake === w) self._wake = null;
            });
          }).catch(function () {});
        }
      } catch (e) {}
    } else if (this._wake) {
      try { this._wake.release(); } catch (e) {}
      this._wake = null;
    }
  };

  AmbarCall.prototype._teardown = function (why) {
    this.tones.stop();
    // Конец разговора и несостоявшийся звонок звучат по-разному — как в
    // телефоне: короткий тон в конце разговора и отбойный, когда соединения
    // не вышло. Обрыв связи и отмена — молча, там и без тона всё сказано.
    if (why === 'hangup' || why === 'end') this.tones.bye();
    else if (why === 'no_answer' || why === 'rejected') this.tones.fail();
    // Прощальный тон короткий — контекст закрываем следом, чтобы он не висел
    // между звонками и не мешал звуку следующего.
    var tn = this.tones;
    setTimeout(function () { tn.release(); }, 900);
    clearInterval(this._statsT); this._statsT = null;
    clearTimeout(this._iceRestartT);
    this._keepAwake(false);
    if (this.pc) { try { this.pc.close(); } catch (e) {} this.pc = null; }
    // Микрофон НЕ останавливаем — только глушим. Следующий звонок не должен
    // снова упираться в системное окно.
    if (this.stream) {
      this.stream.getAudioTracks().forEach(function (t) { t.enabled = false; });
    }
    if (this.audio) { try { this.audio.srcObject = null; } catch (e) {} }
    // Камеру гасим всегда: в отличие от микрофона её нельзя оставлять включённой
    // между звонками — горящий глазок пугает и правильно делает.
    this._camOff();
    this.remote = null;
    this.video = false;
    this.safety = null;
    // Разговорную сессию за собой убираем: иначе в ушной динамик уйдёт и
    // сирена нового заказа, а её слышно должно быть через всю машину.
    // Тип звуковой сессии — один на всю страницу и переживает звонок. Оставить
    // его разговорным значит увести в трубку у уха ВЕСЬ звук приложения:
    // сирену нового заказа, вызов следующего звонка, любое уведомление.
    // Снаружи это выглядит как «звук пропал совсем» — телефон звучит, но
    // только если приложить его к уху. Возвращаем как было.
    var say = this.call && this.call.say;
    this.call = null;
    this._pendingIce = [];
    this.quality = '';
    this._rejoin = false;
    this._diagN = 0;             // строки в журнал считаем на звонок
    this._needTap = false;
    this._emit('ended', {why: why, say: say || ''});
  };

  // Тот же алфавит нужен экрану: барабан прокручивает мимо не что попало, а
  // только тех кандидатов, которые действительно могли выпасть.
  AmbarCall.EMOJI = СМАЙЛЫ;


  // ── приложение STAR на айфоне ────────────────────────────────────────────
  //
  // Внутри приложения звонит не страница, а само приложение: оно держит соединение с сервером,
  // микрофон, камеру и системный экран звонка — и на заблокированном телефоне тоже, куда страницу
  // система не пускает. Странице остаётся то же, что и раньше: рисовать и нажимать. Поэтому здесь —
  // та же поверхность, что у AmbarCall: те же поля, действия и события, только за ними мост
  // window.AmbarNative, а не сокет и WebRTC.
  //
  // Правда о звонке — у приложения. Страница спит, пока телефон в кармане, и просыпается посреди
  // чужой истории: тогда приложение присылает полный снимок (sync), а мы досылаем экрану те события,
  // которые он проспал.
  function мост() {
    var n = window.AmbarNative;
    return n && n.v && n.caps && n.caps.indexOf('calls') >= 0 ? n : null;
  }

  function NativeCall(opts) {
    this.api = (opts.api || location.origin).replace(/\/$/, '');
    this.initData = opts.initData || '';
    this.as = opts.as || '';
    this.on = opts.on || function () {};

    this.native = true;
    this.ws = null;          // связь с сервером держит приложение; здесь — только жива ли она
    this.stream = this.cam = this.remote = null;      // звук и кадры в страницу не попадают
    this.facing = 'user';
    this.video = false;
    this.camOk = false;
    this.camGrant = false;
    this.call = null;        // {id, peer, dir, order, kind, note, video, since}
    this.roster = [];
    this.recent = [];
    this.me = '';
    this.kind = '';
    this.defaultTarget = '';
    this.quality = '';
    this.safety = null;
    this.route = null;       // {id, name, kind, speaker, list} — куда идёт голос
    this.talking = false;

    this._rejoin = false;
    this._cam = false;       // горит ли своя камера
    this._micOk = false;     // разрешён ли микрофон
    this._camPerm = false;   // и камера
    this._muted = false;
    this._turning = false;   // камера поворачивается: это не «выключили»
    this._lv = {me: 0, peer: 0, at: 0};
    this._skip = '';         // звонок, конец которого экран уже показал сам: тот же конец от приложения не нужен
    this._rcam = false;      // что известно о собеседнике: камера и микрофон
    this._rmic = true;
    this._waits = [];

    var self = this;
    this.link = мост();
    this.link.on(function (type, d) {
      if (type === 'call' && d && d.t) self._got(d.t, d.d || {});
    });
  }
  NativeCall.EMOJI = СМАЙЛЫ;
  NativeCall.native = true;

  NativeCall.prototype._emit = AmbarCall.prototype._emit;
  NativeCall.prototype._do = function (op, d) {
    var m = d || {};
    m.op = op;
    this.link.send('call', m);
  };
  // Дождаться одного из событий. Приложение могло и промолчать — обещание всё равно кончается.
  NativeCall.prototype._until = function (names, ms) {
    var self = this;
    return new Promise(function (done, fail) {
      var w = {names: names, done: done, fail: fail};
      w.t = setTimeout(function () {
        self._waits = self._waits.filter(function (x) { return x !== w; });
        done();
      }, ms);
      self._waits.push(w);
    });
  };
  NativeCall.prototype._came = function (t, d) {
    this._waits = this._waits.filter(function (w) {
      if (w.names.indexOf(t) < 0) return true;
      clearTimeout(w.t);
      if (t === 'nomic') w.fail(new Error(d.why || 'nomic')); else w.done();
      return false;
    });
  };

  // Конец звонка: всё, что жило только в нём, — вон.
  NativeCall.prototype._clear = function () {
    this.call = null;
    this.talking = false;
    this.video = false;
    this.safety = null;
    this.quality = '';
    this._rejoin = false;
    this._cam = false;
    this._muted = false;
    this._turning = false;
    this._rcam = false;
    this._rmic = true;
    this._lv.at = 0;
  };
  NativeCall.prototype._facing = function (f) {
    if (f) this.facing = f === 'environment' ? 'environment' : 'user';
  };

  NativeCall.prototype._got = function (t, d) {
    switch (t) {
      case 'sync': this._sync(d); return;

      case 'ready':
        this.ws = {readyState: 1};
        this.me = d.me || '';
        this.kind = d.kind || '';
        this.roster = d.roster || [];
        this.recent = d.recent || [];
        this.defaultTarget = d.peer || '';
        break;
      case 'offline':
        this.ws = {readyState: 3};
        break;
      case 'denied':
        this.ws = {readyState: 3};
        break;
      case 'roster': this.roster = d.roster || []; break;
      case 'recent': this.recent = d.recent || []; break;

      case 'ring':
      case 'calling':
        this._skip = '';
        this.talking = false;
        this.camOk = false; this.camGrant = false;
        this.call = d;
        if (t === 'calling') this.video = !!d.video;
        break;
      case 'talking':
        this._skip = '';
        // Ответ нажали на системном экране: странице о звонке могли и не сказать.
        this.call = this.call && (!d.id || d.id === this.call.id) ? Object.assign(this.call, d) : d;
        if (this.talking) return;                    // об этом экран уже знает
        this.talking = true;
        this._emit(t, this.call);
        this._came(t, d);
        return;
      case 'ended':
        if (this._skip && (!d.id || d.id === this._skip)) { this._skip = ''; this._came(t, d); return; }
        this._clear();
        break;
      case 'failed':
        if (!d.keep) this._clear();
        break;

      case 'mic':
        if (d.ok !== false) this._micOk = true;
        break;
      case 'nomic':
        if (d.why === 'NotAllowedError') this._micOk = false;
        break;
      case 'cam':
        this._cam = !!d.on;
        this._facing(d.facing);
        if (d.on) { this._camPerm = true; this.video = true; }
        this._turning = false;
        break;
      case 'camallow':
        if (d.grant !== undefined) this.camGrant = !!d.grant;
        if (!d.own && !d.need && !d.denied) this.camOk = !!d.on;
        break;
      case 'muted': this._muted = !!d.on; break;     // выключили на системном экране
      case 'remotecam': this._rcam = !!d.on; break;
      case 'remotemic': this._rmic = !!d.on; break;
      case 'rejoining': this._rejoin = !!d.on; break;
      case 'quality': this.quality = d.quality || ''; break;
      case 'safety': this.safety = d.emoji || null; break;
      case 'route': this.route = d; break;
      case 'levels':
        this._lv = {me: +d.me || 0, peer: +d.peer || 0, at: Date.now()};
        return;                                      // восемь раз в секунду: экран спрашивает сам
    }
    this._emit(t, d);
    this._came(t, d);
  };

  // Полный снимок. Экрану уходят те же события, что и всегда, — только то, чего он не знает.
  NativeCall.prototype._sync = function (d) {
    var было = this.call, говорили = this.talking, з = d.call || null;
    this._micOk = !!d.micOk;
    this._camPerm = !!d.camPerm;
    if (d.route) this.route = d.route;
    if (d.ready) this._got('ready', d);
    else if (this.ws && this.ws.readyState === 1) this._got('offline', {});

    if (было && (!з || з.id !== было.id)) {
      this._clear();
      this._emit('ended', {why: говорили ? 'end' : 'cancel', say: ''});
      было = null;
    }
    if (!з) { this._skip = ''; return; }
    // Свой отбой ещё идёт к приложению: снимок снят до него, и звонок в нём — тот, что мы уже закрыли.
    if (з.id === this._skip) return;
    if (!было) {
      this.call = {id: з.id, peer: з.peer, dir: з.dir, order: з.order || '', kind: з.kind || '',
                   note: з.note || '', video: !!з.video, since: з.since || 0};
      this.camOk = false; this.camGrant = false;
      this._emit(з.dir === 'in' ? 'ring' : 'calling', this.call);
    }
    if (з.state !== 'talking') return;
    this.call.since = з.since || 0;
    this.facing = d.facing === 'environment' ? 'environment' : 'user';
    this._cam = !!d.cam;
    this.video = !!(d.cam || d.remoteCam);
    this._muted = !!d.muted;
    this.camOk = !!d.camOk;
    this.camGrant = !!d.camGrant;
    this.quality = d.quality || '';
    this.safety = d.safety || null;
    if (!this.talking) { this.talking = true; this._emit('talking', this.call); }
    this._emit('camallow', {on: !!d.camOk, grant: !!d.camGrant});
    this._emit('muted', {on: !!d.muted});
    this._emit('cam', {on: !!d.cam, facing: this.facing});
    if (!!d.remoteCam !== this._rcam) this._got('remotecam', {on: !!d.remoteCam});
    if (d.remoteMic !== undefined && !!d.remoteMic !== this._rmic) this._got('remotemic', {on: !!d.remoteMic});
    this._emit('quality', {quality: this.quality});
    this._rejoin = !!d.rejoin;
    this._emit('rejoining', {on: this._rejoin});
    this._emit('safety', {emoji: this.safety});
    if (this.route) this._emit('route', this.route);
  };

  // ── действия ──
  NativeCall.prototype.connect = function () { this._do('connect', {as: this.as}); };
  NativeCall.prototype.close = function () {
    this._do('close');
    this.ws = null;
    if (this.call) { this._clear(); this._emit('ended', {why: 'hangup', say: ''}); }
  };
  NativeCall.prototype.sync = function () { this._do('sync'); };
  NativeCall.prototype.dial = function (toKey, order, video) {
    this.video = !!video;
    this._do('dial', {to: toKey || this.defaultTarget || '', order: order || '', video: !!video});
    return this._until(['calling', 'failed', 'nomic'], 20000);
  };
  NativeCall.prototype.accept = function () {
    if (!this.call) return Promise.resolve();
    this._do('accept');
    return this._until(['talking', 'ended', 'failed', 'nomic'], 20000);
  };
  // Свой отбой экран показывает сразу, не дожидаясь приложения: палец уже оторвался от кнопки.
  NativeCall.prototype._drop = function (op, why, d) {
    if (!this.call) return;
    var id = this.call.id;
    this._do(op, d);
    this._clear();
    this._skip = id;
    this._emit('ended', {why: why, say: ''});
  };
  NativeCall.prototype.reject = function (say) { this._drop('reject', 'declined', {say: say || ''}); };
  NativeCall.prototype.hangup = function () { this._drop('hangup', 'hangup'); };
  NativeCall.prototype.mute = function (on) {
    this._muted = !!on;
    this._do('mute', {on: !!on});
    return !!on;
  };
  NativeCall.prototype.muted = function () { return this._muted; };
  NativeCall.prototype.warmMic = function () {
    this._do('warm');
    return this._until(['mic', 'nomic'], 120000);     // системное окно ждёт человека
  };
  NativeCall.prototype.micGranted = function () { return this._micOk; };
  NativeCall.prototype.micLive = function () { return this._micOk; };
  NativeCall.prototype.camGranted = function () { return this._camPerm; };
  NativeCall.prototype.camLive = function () { return this._cam; };
  NativeCall.prototype.allowCam = function (on, force) { this._do('allowCam', {on: !!on, force: !!force}); };
  NativeCall.prototype.camAllowed = function () { return !!this.camOk; };
  NativeCall.prototype.canGrantCam = function () { return !!this.camGrant; };
  NativeCall.prototype.camera = function (on) {
    if (on && !this.camOk) {
      this._emit('camallow', {on: false, need: true});
      return Promise.resolve();
    }
    this._do('camera', {on: !!on});
    return this._until(['cam', 'novideo'], 60000);
  };
  NativeCall.prototype.flip = function () {
    this._turning = true;
    this._do('flip');
    return this._until(['cam'], 4000);
  };
  // Вспышка — у основной камеры, и яркость у неё настоящая: сто ступеней, а не «горит / не горит».
  NativeCall.prototype.torchOk = function () { return this._cam && this.facing === 'environment'; };
  NativeCall.prototype.torchTrack = function () { return null; };
  NativeCall.prototype.torchLevel = function (level) {
    this._do('torch', {level: Math.max(0, Math.min(1, +level || 0))});
  };
  NativeCall.prototype.torch = function (on) {
    if (on && !this.torchOk()) return Promise.reject(new Error('нет вспышки'));
    this.torchLevel(on ? 1 : 0);
    return Promise.resolve(!!on);
  };
  NativeCall.prototype.levels = function () {
    var свежо = Date.now() - this._lv.at < 600;
    return Promise.resolve({me: свежо ? this._lv.me : 0, peer: свежо ? this._lv.peer : 0});
  };
  // Куда идёт голос: у уха, громкая связь, наушники, машина. В приложении выбор настоящий.
  NativeCall.prototype.canRoute = function () { return !!(this.route && (this.route.list || []).length > 1); };
  NativeCall.prototype.setRoute = function (id) { this._do('route', id ? {id: id} : {}); };
  NativeCall.prototype.isPhone = function () { return true; };
  // Где на странице кадры: видео приложение показывает само, под прозрачной страницей.
  NativeCall.prototype.layout = function (d) { this._do('layout', d); };

  window.AmbarCall = мост() ? NativeCall : AmbarCall;
})();
