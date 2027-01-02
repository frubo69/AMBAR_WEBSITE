import UIKit
import WebKit

/// Экран страницы. Слои снизу вверх: тёмный фон, кадры звонка, прозрачная страница, свёрнутое окошко звонка,
/// занавес со знаком — пока страница не готова.
final class PageScreen: UIViewController {
    let role: TelegramRole
    /// Страница сказала приложению: `ready`, `call`, `view`, `session`, `share`, `logout`, `haptic`.
    var onSend: (_ type: String, _ data: JSON) -> Void = { _, _ in }
    /// Просьба попробовать ещё раз: страница не открылась.
    var onRetry: () -> Void = {}
    /// Процесс страницы упал: её надо открыть заново.
    var onCrash: () -> Void = {}

    private(set) var web: WKWebView?
    private(set) var bridge: Bridge?
    let curtain = Curtain()

    private let haptics: any Haptics
    private let store: WKWebsiteDataStore
    private let outside: (URL) -> Void
    private let paste: () -> String?
    private let under: UIView, over: UIView
    private var bottom: NSLayoutConstraint?
    private var keyboard = 0.0
    /// Ушли из приложения с открытой клавиатурой: система её прячет, а когда человек вернётся, поднимет снова.
    /// Экран ждёт её на том же месте.
    private var isKeyboardDue = false
    private var meeting: Task<Void, Never>?
    /// Насколько страница сейчас короче экрана.
    private var cut: Double { -(bottom?.constant ?? 0) }
    /// На сколько точек нижний ряд чата стоит ниже домашней черты с её отступом.
    private var dip = 0.0
    /// Открыта «Связь»: она встаёт над клавиатурой сама, и веб-вью не сжимается.
    private(set) var isPageLifting = false {
        didSet {
            web?.scrollView.hideEdges(isPageLifting)
            touch.grip.isEnabled = isPageLifting
        }
    }
    /// Страница знает слова `kb`: её можно сжимать, когда клавиатура уже стоит, а не по дороге.
    private var knowsKeyboard = false
    /// Форма держит свой подвал над клавиатурой слоями — и страница остаётся во весь рост.
    private var isFormHolding = false
    private var isKeyboardStill = true
    /// Клавиатуру собирают впрок: на экран она не выйдет.
    private var isWarming = false
    private var isWhole: Bool { isPageLifting || isFormHolding }
    private lazy var pace = KeyboardPace(in: view)
    private var lastRide: KeyboardPace.Ride?
    private(set) var low: KeyboardLift?
    private var passage: Passage?
    private let touch = ChatTouch()
    /// Клавиатура, пока её тянет палец и пока она после этого едет.
    private var pulled: KeyboardPull?
    /// Что о ней ещё не сказали странице. Новое слово отменяет прежнее.
    private var late: (height: Double, ride: KeyboardPace.Ride?)?
    private var words = 0
    private var trip: Trip?
    private var told: TelegramRole.Measure?
    private var opened = 0, wishes = 0
    private weak var scanner: ScannerScreen?
    private let documents: Documents
    private let gallery: (any Gallery)?
    /// Страница сказала, что сейчас попросит фото, — медиатеку покажем сами. Всё остальное выбирает система: у неё и камера, и файлы.
    private var asksPhotos = false {
        didSet { if asksPhotos != oldValue { web?.uiDelegate = self } }       // что мы умеем, веб-вью спрашивает только здесь
    }
    /// Скрепка чата: где стоит и насколько поднят при этом низ чата, что было в поле, когда её нажали, цвета кнопки.
    private var clip = (spot: CGRect.zero, level: 0.0, text: "", fill: UIColor?.none, ink: UIColor?.none, isNaming: false)
    private var papers = Papers()
    /// Снимок скрепки: страница свою уже убрала, а шторка ещё не поднялась.
    private var mark: UIView?
    /// Её шторка открыта или вот-вот откроется.
    private var isClipped = false
    /// Идёт звонок — камеру шторке не даём.
    var isInCall: () -> Bool = { false }
    private let studio: Studio?
    /// Голосовые и кружки записывает приложение: кнопка у страницы, остальное — здесь.
    private(set) var recorder: Recorder?
    /// Их бывает и две: прежняя запись ещё летит в ленту, а следующая уже идёт.
    private var recordings: [RecordWindow] = []
    let focus = FocusRule()
    /// Страница вот-вот попросит записанное под этим номером.
    private var handing: Int?
    nonisolated private static let panel = NSSelectorFromString("webView:runOpenPanelWithParameters:initiatedByFrame:completionHandler:")

    init(role: TelegramRole, haptics: any Haptics, store: WKWebsiteDataStore, calls: any Calls,
         outside: @escaping (URL) -> Void, paste: @escaping () -> String?, offer: @escaping Documents.Offer, gallery: (any Gallery)?, studio: Studio?) {
        self.role = role
        self.haptics = haptics
        self.store = store
        self.outside = outside
        self.paste = paste
        documents = Documents(offer: offer)
        self.gallery = gallery
        self.studio = studio
        under = calls.under
        over = calls.over
        super.init(nibName: nil, bundle: nil)
        role.hands = self
    }

    required init?(coder: NSCoder) { nil }

    override var preferredStatusBarStyle: UIStatusBarStyle { .lightContent }

    override nonisolated func responds(to selector: Selector!) -> Bool {
        // О своём окне выбора веб-вью спрашивает с главного потока.
        selector == Self.panel ? MainActor.assumeIsolated { asksPhotos } : super.responds(to: selector)
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = Look.backdrop
        for layer in [under, over, curtain] {
            layer.frame = view.bounds
            layer.autoresizingMask = [.flexibleWidth, .flexibleHeight]
            view.addSubview(layer)
        }
        over.isUserInteractionEnabled = false
        curtain.onRetry = { [weak self] in self?.onRetry() }
        NotificationCenter.default.addObserver(self, selector: #selector(keyboardMoves), name: UIResponder.keyboardWillChangeFrameNotification, object: nil)
        touch.grip.isEnabled = false
        touch.brink = { [weak self] in self?.brink(under: $0) }
        touch.pull = { [weak self] in self?.pull(by: $0) }
        touch.drop = { [weak self] in self?.letGo(isFalling: $0) }
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        tellMeasure()
    }

    override func viewSafeAreaInsetsDidChange() {
        super.viewSafeAreaInsetsDidChange()
        tellMeasure()
    }

    // MARK: - открыть

    /// Поднять процесс страницы заранее: пока сервер отвечает про подпись, он уже готов.
    func warm(origin: URL, telegram: Bool) {
        loadViewIfNeeded()
        close()
        isPageLifting = false
        knowsKeyboard = false
        isFormHolding = false
        stopWaiting()
        let bridge = Bridge(origin: origin)
        let web = WebFactory.make(bridge: bridge, telegram: telegram, store: store)
        bridge.onSend = { [weak self] in self?.received($0, $1) }
        bridge.onTelegram = { [weak self] in self?.role.received($0, $1) }
        web.navigationDelegate = self
        web.uiDelegate = self
        web.translatesAutoresizingMaskIntoConstraints = false
        view.insertSubview(web, aboveSubview: under)
        let bottom = web.bottomAnchor.constraint(equalTo: view.bottomAnchor, constant: 0)
        NSLayoutConstraint.activate([
            web.topAnchor.constraint(equalTo: view.topAnchor), bottom,
            web.leadingAnchor.constraint(equalTo: view.leadingAnchor), web.trailingAnchor.constraint(equalTo: view.trailingAnchor),
        ])
        self.bottom = bottom
        self.web = web
        self.bridge = bridge
        low = KeyboardLift(page: web.layer)
        low?.pushed = { [weak self] push in if push.curve == .sent { self?.recorder?.pushed() } }
        passage = Passage(page: web.layer, corner: Double(Bridge.corner)) { [weak self] in self?.bridge?.push("slide", ["no": true]) }
        if let studio {
            let recorder = Recorder(host: self, studio: studio)
            web.addGestureRecognizer(recorder.grip)
            self.recorder = recorder
        }
        web.addGestureRecognizer(touch.grip)
        focus.isBarred = { [weak self] in self?.recorder.map { $0.step != .idle } ?? false }
        focus.rule(web)
        web.loadHTMLString("", baseURL: nil)
    }

    func load(_ url: URL) {
        opened += 1
        web?.load(URLRequest(url: url, cachePolicy: .useProtocolCachePolicy, timeoutInterval: 30))
    }

    /// Страница больше не нужна: вместе с ней уходят и её слушатели.
    func close() {
        opened += 1
        told = nil
        scanner?.dismiss(animated: false)
        gallery?.close()
        recorder?.clear()
        recorder = nil
        unpull()
        passage?.drop()
        passage = nil
        web?.stopLoading()
        web?.removeFromSuperview()
        web = nil
        bridge = nil
        low = nil
        view.backgroundColor = Look.backdrop
        curtain.cover()
    }

    /// Человек сейчас наговаривает голосовое или снимает кружок: перезагрузка всё бы стёрла.
    var isRecording: Bool {
        guard let web else { return false }
        return recorder?.isBusy == true || web.microphoneCaptureState == .active || web.cameraCaptureState == .active
    }

    // MARK: - события

    private func received(_ type: String, _ data: JSON) {
        switch type {
        case "ready": reveal()
        case "haptic": haptics.play(data)
        case "share": documents.share(data, from: self)
        case "bundle": documents.collect(data, from: self)
        case "pick": photosWanted(data["kind"].string == "photos")
        case "attach": attach(data)
        case "record": record(data)
        case "view": if data["room"].string != nil { gallery?.warm() }
        case "kb":
            if data["forms"].isTrue { return knowsKeyboard = true }
            if let under = data["under"].array { return paint(under.compactMap(\.double)) }
            if data["hold"] != .null { return hold(data["hold"].isTrue) }
            dip = data["dip"].double ?? 0
            lift(data["own"].isTrue)
        case "typing": return typing(data["on"].isTrue)
        case "slide": return slide(data)
        case "keys": return focus.ask(for: web)
        case "rise": return low?.meet { [weak self] in self?.bridge?.push("rise", ["on": true]) } ?? ()
        case "trip":
            let speed = trip?.speed ?? 0
            trip?.stop()
            trip = data["y"].double.flatMap { end in low?.list.map { Trip($0, to: end, speed: speed) } }
        case "grab": touch.seize()
        case "boot":
            recorder?.clear()
            passage?.drop()
            lift(false)
            knowsKeyboard = false
            isFormHolding = false
            stopWaiting()
        default: break
        }
        onSend(type, data)
    }

    /// Занавес поднимаем, когда первый кадр страницы уже нарисован, — не раньше и не по часам.
    private func reveal() {
        guard curtain.isDown, let web else { return }
        let opened = opened
        drawn(web) { [weak self] in
            guard let self, opened == self.opened else { return }
            curtain.lift()
            DispatchQueue.main.async { [weak self] in self?.warmKeys() }
        }
    }

    /// Первую клавиатуру после запуска iOS собирает до секунды, и приложение на это время замирает. Пусть соберёт её сейчас,
    /// пока занавес ещё поднимается: нажимать не на что, а первый ответ в чате не ждёт.
    private func warmKeys() {
        guard !Self.hasKeys, view.window?.windowScene?.activationState == .foregroundActive else { return }
        Self.hasKeys = true
        let field = UITextField()
        view.insertSubview(field, at: 0)
        isWarming = true
        UIView.performWithoutAnimation {
            field.becomeFirstResponder()
            field.resignFirstResponder()
        }
        isWarming = false
        field.removeFromSuperview()
    }
    private static var hasKeys = false

    /// Страница нарисовала всё, о чём её просили. Занята дольше полсекунды — не ждём.
    private func drawn(_ web: WKWebView, _ then: @escaping () -> Void) {
        var isDone = false
        let done = {
            guard !isDone else { return }
            isDone = true
            then()
        }
        web.callAsyncJavaScript("await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))",
                                in: nil, in: .page) { _ in done() }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { MainActor.assumeIsolated(done) }
    }

    /// Просьба придёт следом. Не пришла — значит, страница передумала, и следующий выбор уже не о фото.
    private func photosWanted(_ yes: Bool) {
        guard gallery != nil else { return }
        asksPhotos = yes
        handing = nil
        isClipped = false
        expect(1)
    }

    /// Страница вот-вот попросит файл. Не попросила — забываем.
    private func expect(_ time: Double) {
        wishes += 1
        let wish = wishes
        DispatchQueue.main.asyncAfter(deadline: .now() + time) { [weak self] in
            MainActor.assumeIsolated { self?.forget(wish) }
        }
    }

    /// Просьбы так и не было. Скрепку страница уже спрятала — вернуть.
    private func forget(_ wish: Int) {
        guard wish == wishes else { return }
        asksPhotos = false
        handing = nil
        guard isClipped else { return }
        isClipped = false
        showClip(true) {}
    }

    // MARK: - скрепка

    /// `open` — нажали, сейчас веб-вью попросит файлы; `place` — скрепка встала сюда; `files` — что уже посылали;
    /// `close` — чат сменился.
    private func attach(_ data: JSON) {
        let rect = data["rect"]
        let spot = CGRect(x: rect["x"].double ?? 0, y: rect["y"].double ?? 0, width: rect["w"].double ?? 0, height: rect["h"].double ?? 0)
        switch data["op"].string {
        case "open":
            photosWanted(true)
            clip = (spot, low?.level ?? 0, data["text"].string ?? "", data["fill"].string.flatMap(UIColor.init(css:)), data["ink"].string.flatMap(UIColor.init(css:)),
                    data["names"].isTrue)
            papers = Papers()
            isClipped = true
            stamp(spot)
        case "place": (clip.spot, clip.level) = (spot, low?.level ?? 0)
        case "files": papers.take(data)
        case "close": gallery?.close()
        default: break
        }
    }

    /// Страница прячет скрепку сама, в том же нажатии: снимок держит её место, пока поднимается шторка. Из-под клавиатуры
    /// скрепка уезжает вместе с полем — там её держит сама страница, пока ей не скажут, что шторка поднялась.
    private func stamp(_ spot: CGRect) {
        mark?.removeFromSuperview()
        mark = nil
        guard clip.level == 0, let web, let copy = web.resizableSnapshotView(from: spot, afterScreenUpdates: false, withCapInsets: .zero) else { return }
        copy.frame = web.convert(spot, to: view)
        copy.layer.cornerRadius = spot.width / 2
        copy.clipsToBounds = true
        copy.isUserInteractionEnabled = false
        view.addSubview(copy)
        mark = copy
    }

    private func showClip(_ isOn: Bool, _ then: @escaping () -> Void) {
        mark?.removeFromSuperview()
        mark = nil
        // Странице говорим о шторке, а не о скрепке. Поднимается — после кадра, в котором она уже видна.
        guard isOn else {
            Task { bridge?.push("attach", ["on": true]) }
            return then()
        }
        bridge?.push("attach", ["on": false])
        web.map { drawn($0, then) } ?? then()
    }

    /// Начался звонок: шторка держит камеру, запись — микрофон.
    func putAway() {
        if isClipped { gallery?.close() }
        recorder?.interrupt()
    }

    /// Ушли из приложения: запись встаёт на паузу.
    func rest() { recorder?.away() }
    /// Вернулись или договорили.
    func back() { recorder?.back() }

    private func openClip(_ gallery: any Gallery, _ done: @escaping ([URL]?) -> Void) {
        var clip = Clip(text: self.clip.text, isCameraBusy: isInCall())
        clip.spot = { [weak self] in
            guard let self, let web = self.web, self.clip.spot.width > 8 else { return nil }
            let spot = self.clip.spot.offsetBy(dx: 0, dy: self.clip.level - (self.low?.level ?? 0))
            return web.bounds.intersects(spot) ? web.convert(spot, to: nil) : nil
        }
        // Клавиатура ещё в дороге — в дороге и скрепка.
        clip.rides = { [weak self] in
            guard let self, let low else { return [] }
            pace.start.map(low.started)
            return low.rides
        }
        clip.show = { [weak self] isOn, then in
            guard let self else { return then() }
            showClip(isOn, then)
        }
        clip.fill = self.clip.fill ?? clip.fill
        clip.ink = self.clip.ink ?? clip.ink
        clip.feel = { [haptics] in haptics.play($0, 1) }
        clip.papers = papers
        let isNaming = self.clip.isNaming
        gallery.attach(clip, over: top) { [weak self] parcel in
            self?.isClipped = false
            var files = parcel.files
            var words: Fields = ["text": .string(parcel.text), "sent": .bool(!parcel.isEmpty)]
            if !parcel.again.isEmpty { words["again"] = .array(parcel.again.map(JSON.string)) }
            if parcel.isPaper { words["docs"] = true }
            if parcel.isBare { words["bare"] = true }
            // Страница назовёт их сама. Прежняя этого не умеет — ей файлы как есть.
            if isNaming, !files.isEmpty {
                words["names"] = .array(files.map(Documents.about))
                files = files.enumerated().map { Documents.bare($1, "\($0)") }
            }
            self?.bridge?.push("attach", .object(words))
            done(files.isEmpty ? nil : files)
        }
        // Клавиатура уходит — низ чата опускается: где скрепка окажется, спросим, когда он встанет.
        for wait in [0.35, 0.8] {
            DispatchQueue.main.asyncAfter(deadline: .now() + wait) { [weak self] in
                if self?.isClipped == true { self?.bridge?.push("attach", ["ask": true]) }
            }
        }
    }

    // MARK: - размеры

    @objc private func keyboardMoves(_ note: Notification) {
        guard !isWarming, let info = note.userInfo, let end = (info[UIResponder.keyboardFrameEndUserInfoKey] as? NSValue)?.cgRectValue,
              let window = view.window else { return }
        let top = view.convert(window.convert(end, from: window.screen.coordinateSpace), from: window).minY
        // Полоска над домашней чертой — ещё не клавиатура.
        let cover = end.isEmpty ? 0 : max(0, view.bounds.maxY - top)
        let keyboard = cover > view.safeAreaInsets.bottom + 8 ? cover : 0
        // Подпись пишут в шторке: чат под ней стоит на месте.
        if isClipped, keyboard > 0 { return }
        if window.windowScene?.activationState == .background {
            if keyboard == 0 { isKeyboardDue = self.keyboard > 0 }
        } else if isKeyboardDue, keyboard > 0 {
            meet(keyboard, info)
        } else {
            met()
            follow(keyboard, info)
        }
    }

    /// Вернулась. Подсказки над буквами встают не сразу, и первые высоты — ещё не те: чат сверяется с ней, когда она
    /// перестанет меняться.
    private func meet(_ keyboard: Double, _ info: [AnyHashable: Any]) {
        meeting?.cancel()
        meeting = Task { [weak self] in
            try? await Task.sleep(for: .seconds(1))
            guard !Task.isCancelled, let self else { return }
            met()
            follow(keyboard, info)
        }
    }

    private func met() {
        meeting?.cancel()
        isKeyboardDue = false
    }

    /// Печатать больше негде — клавиатура не вернётся.
    private func stopWaiting() {
        guard isKeyboardDue else { return }
        met()
        follow(0, [:])
    }

    private func follow(_ keyboard: Double, _ info: [AnyHashable: Any]) {
        guard keyboard != self.keyboard else { return }
        self.keyboard = keyboard
        unpull()
        guard !isPageLifting, !knowsKeyboard else { return ride(info) }
        // Страница постарше: становится короче ровно по край клавиатуры и едет вместе с ней.
        let time = info[UIResponder.keyboardAnimationDurationUserInfoKey] as? Double ?? 0
        let curve = info[UIResponder.keyboardAnimationCurveUserInfoKey] as? UInt ?? 7
        UIView.animate(withDuration: time, delay: 0, options: [.init(rawValue: curve << 16), .beginFromCurrentState, .allowUserInteraction]) {
            self.shorten(by: keyboard)
        }
    }

    /// Низ чата и подвал формы за клавиатурой ведёт приложение, остальное — сама страница. Ей три слова: куда едет
    /// клавиатура, сколько и по какой кривой; секунда, с которой она тронулась, — известна, только когда кадр ушёл на
    /// экран; доехала.
    private func ride(_ info: [AnyHashable: Any]) {
        guard bridge != nil else { return }
        let ride = go(info)
        // Уходит — из-под неё должно показаться готовое. Приходит — страница станет короче, когда та её накроет.
        if !isWhole { shorten(by: min(cut, keyboard)) }
        tell(keyboard, ride)
        if ride == nil { arrived() }
    }

    private func tell(_ height: Double, _ ride: KeyboardPace.Ride?) {
        bridge?.push("kb", ["h": .number(height), "ms": .number((ride?.move.duration ?? 0) * 1000),
                            "curve": .array(ride?.curve.map { .number(($0 * 100_000).rounded() / 100_000) } ?? [])])
    }

    /// Низ чата едет к высоте клавиатуры. Страница узнает о ней отдельно.
    private func go(_ info: [AnyHashable: Any]) -> KeyboardPace.Ride? {
        let ride = pace.ride(info) { [weak self] start in
            let clock = Date().timeIntervalSince1970 - CACurrentMediaTime()
            self?.low?.started(at: start)
            self?.bridge?.push("kb", ["at": .number(((clock + start) * 1000).rounded())])
        } onStill: { [weak self] in
            self?.arrived()
        }
        isKeyboardStill = false
        // Чат поднимаем от его места в покое, форму — от края экрана.
        let level = low?.level ?? 0
        low?.move(to: isPageLifting ? max(0, keyboard - floor) : keyboard, with: ride?.move)
        if let low, low.level != level { recorder?.ride(by: low.level - level, ride == nil ? [] : Array(low.rides.suffix(1))) }
        if ride != nil { lastRide = ride }
        return ride
    }

    /// Где у чата низ без клавиатуры: над домашней чертой или ниже неё, если страница так сказала.
    private var floor: Double { max(0, view.safeAreaInsets.bottom - dip) }

    private func arrived() {
        isKeyboardStill = true
        if !isWhole { shorten(by: keyboard) }
        tellLate()
        bridge?.push("kb", ["still": true])
        sink()
    }

    // MARK: - клавиатуру тянут

    private func brink(under list: UIScrollView) -> Double? {
        guard isPageLifting, keyboard > 0, isKeyboardStill || pulled != nil, !isClipped, !focus.isBarred() else { return nil }
        return low?.brink(under: list.layer)
    }

    private func pull(by way: Double) {
        guard keyboard > 0 else { return }
        if pulled == nil {
            // Не нашли, что тянуть, — уйдёт сама.
            guard let keys = Passage.keyboard(in: view.window?.windowScene)?.layer else {
                touch.stop()
                return hideKeyboard()
            }
            pulled = KeyboardPull(keys)
        }
        if pulled?.isHeld == false {
            pace.stop()
            isKeyboardStill = true
            // Страница встаёт во весь рост сразу: переписке под уходящим полем нужно место сверху.
            tellLater(0, lastRide)
        }
        pulled?.follow(min(way, keyboard))
        low?.follow(max(0, keyboard - way - floor))
    }

    private func letGo(isFalling: Bool) {
        guard let pulled else { return }
        let height = keyboard, isGone = isFalling && pulled.way > 0 || height - pulled.way < 60
        if isGone { keyboard = 0 }
        let ride = go([UIResponder.keyboardAnimationDurationUserInfoKey: 0.3832, UIResponder.keyboardAnimationCurveUserInfoKey: UInt(7)])
        pulled.move(to: isGone ? height : 0, with: ride?.move)
        if !isGone { tellLater(height, ride) }
        if ride == nil { arrived() }
    }

    /// Доехала.
    private func sink() {
        guard let pulled else { return }
        self.pulled = nil
        guard keyboard == 0 else { return pulled.free() }
        pulled.hide(view) { [weak self] in self?.letField() }
    }

    /// Клавиатуру спрятали мы, а не страница: для неё поле всё ещё в фокусе, и следующего касания она бы не заметила.
    private func letField() {
        guard keyboard == 0, let web else { return }
        web.callAsyncJavaScript(Self.letting, in: nil, in: .page) { _ in }
    }

    private static let letting = """
        if (document.hasFocus()) return
        let field = document.activeElement
        while (field?.shadowRoot?.activeElement) field = field.shadowRoot.activeElement
        field?.blur()
        """

    /// Клавиатура поехала сама или больше не нужна: палец её отпускает.
    private func unpull() {
        pulled?.free()
        (pulled, late) = (nil, nil)
        touch.stop()
    }

    /// О прокрутке веб-вью рассказывает странице с опозданием: новую раскладку она считает, когда уже знает, где лента встала.
    private func tellLater(_ height: Double, _ ride: KeyboardPace.Ride?) {
        late = (height, ride)
        words += 1
        web?.callAsyncJavaScript("", in: nil, in: .page) { [weak self, words] _ in if words == self?.words { self?.tellLate() } }
    }

    private func tellLate() {
        guard let late else { return }
        self.late = nil
        tell(late.height, late.height > 0 && isKeyboardStill ? nil : late.ride)
    }

    /// Поле отпустили — клавиатура сейчас уйдёт. Пока она закрывает низ, страница успеет встать во весь рост.
    private func typing(_ isTyping: Bool) {
        if !isTyping { stopWaiting() }
        guard knowsKeyboard, !isWhole, isKeyboardStill else { return }
        shorten(by: isTyping ? keyboard : 0)
    }

    /// Чат открывают, закрывают или смахивают — иногда вместе с клавиатурой.
    private func slide(_ data: JSON) {
        if data["end"].isTrue { return passage?.end(hiding: data["gone"].isTrue ? view : nil) ?? () }
        let hasKeys = data["keys"].isTrue && keyboard > 0
        let keys = hasKeys ? Passage.keyboard(in: view.window?.windowScene)?.layer : nil
        passage?.begin(turn: data["turn"].int ?? 0, carrying: keys)
        if hasKeys, keys == nil { view.endEditing(true) }
    }

    private func hold(_ isHolding: Bool) {
        isFormHolding = isHolding
        guard isKeyboardStill, !isPageLifting else { return }
        shorten(by: isHolding ? 0 : keyboard)
    }

    /// Углы у клавиатуры скруглённые: под ними — цвет низа страницы.
    private func paint(_ color: [Double]) {
        guard color.count == 3 else { return }
        view.backgroundColor = UIColor(red: color[0] / 255, green: color[1] / 255, blue: color[2] / 255, alpha: 1)
    }

    private func shorten(by height: Double) {
        guard height != cut else { return }
        bottom?.constant = -height
        view.layoutIfNeeded()
        tellMeasure()
    }

    private func lift(_ isLifting: Bool) {
        guard isLifting != isPageLifting else { return }
        isPageLifting = isLifting
        // «Связь» закрывают — поле она уже отпустила, клавиатура уходит сама: сжимать страницу на это время незачем.
        guard isLifting else {
            unpull()
            low?.drop()
            return
        }
        guard keyboard > 0 else { return }
        shorten(by: 0)
        ride([:])
    }

    private func tellMeasure() {
        let now = measure()
        guard now != told, bridge != nil else { return }
        let before = told
        told = now
        if before?.safeArea != now.safeArea { reply("safe_area_changed", now.safeArea) }
        if before?.viewport != now.viewport { reply("viewport_changed", now.viewport) }
    }
}

// MARK: - запись

extension PageScreen: RecorderHost {
    /// `press` — на кнопку лёг палец, `start` — нажали без него, `place` — кнопка переехала, `seen` — сообщение стоит в ленте, `drop` — чат закрыт;
    /// `pick` — страница сейчас попросит файл с этим номером, `took` — забрала.
    private func record(_ data: JSON) {
        guard let recorder else { return }
        switch data["op"].string {
        case "press":
            haptics.warm()
            recorder.press(seat(data), isRound: data["video"].isTrue)
        case "start": recorder.start(seat(data), isRound: data["video"].isTrue)
        case "place": recorder.place(seat(data))
        case "seen": recorder.seen(nest(data), isRiding: data["rides"].isTrue)
        // Файл уходит той же дорогой, что фото из медиатеки: страница нажимает свой выбор файла, веб-вью спрашивает нас.
        case "pick":
            recorder.mail.heard()
            // Открыта шторка скрепки: пока она держит выбор файла, второй веб-вью не начнёт. Предложим ещё раз.
            guard !isClipped else { return }
            handing = data["id"].int
            asksPhotos = true
            expect(2)
        case "took": recorder.mail.took(data["id"].int ?? 0)
        case "drop": recorder.drop()
        case "cancel": recorder.cancel()
        default: break
        }
    }

    /// Место на странице — местом на экране.
    private func place(_ rect: JSON) -> CGRect {
        let own = CGRect(x: rect["x"].double ?? 0, y: rect["y"].double ?? 0, width: rect["w"].double ?? 0, height: rect["h"].double ?? 0)
        return web?.convert(own, to: nil) ?? own
    }

    private func nest(_ data: JSON) -> RecordStage.Nest? {
        guard data["to"].fields != nil else { return nil }
        let paint = data["paint"].string.flatMap(UIColor.init(css:)), ink = data["ink"].string.flatMap(UIColor.init(css:))
        return .init(place: place(data["to"]), paint: paint ?? .white, ink: ink ?? .black)
    }

    private func seat(_ data: JSON) -> Seat {
        var seat = Seat(key: place(data["key"]), field: place(data["field"]), clip: place(data["clip"]))
        seat.high = data["high"].double
        if let name = data["quote"]["name"].string {
            var quote = Quote(name: name, text: data["quote"]["text"].string ?? "")
            quote.tint = data["quote"]["tint"].string.flatMap(UIColor.init(css:)) ?? quote.tint
            quote.ink = data["quote"]["ink"].string.flatMap(UIColor.init(css:)) ?? quote.ink
            quote.shot = data["quote"]["shot"].string.flatMap { Data(base64Encoded: String($0.drop { $0 != "," }.dropFirst())) }.flatMap(UIImage.init)
            quote.isRound = data["quote"]["round"].isTrue
            seat.quote = quote
        }
        seat.accent = data["accent"].string.flatMap(UIColor.init(css:)) ?? seat.accent
        seat.line = data["line"].string.flatMap(UIColor.init(css:)) ?? seat.line
        seat.isDay = data["day"].isTrue
        // Отступ — у страницы: окно записи своего в первый миг ещё не знает.
        (seat.top, seat.keyboard) = (view.safeAreaInsets.top, keyboard)
        return seat
    }

    func tell(_ what: JSON) { bridge?.push("record", what) }
    func feel(_ feel: Feel) { haptics.play(feel, 1) }
    var isCalling: Bool { isInCall() }

    func raise(_ stage: RecordStage) {
        guard let scene = view.window?.windowScene else { return }
        recordings.append(RecordWindow(stage, scene: scene))
    }

    func lower(_ stage: RecordStage) {
        recordings.removeAll { window in
            guard stage.window === window else { return false }
            window.isHidden = true
            return true
        }
    }

    func forbidden(isRound: Bool) {
        let box = UIAlertController(title: isRound ? "Нет доступа к камере и микрофону" : "Нет доступа к микрофону", message: nil, preferredStyle: .alert)
        box.addAction(UIAlertAction(title: "Отмена", style: .cancel))
        box.addAction(UIAlertAction(title: "Настройки", style: .default) { _ in UIApplication.shared.open(URL(string: UIApplication.openSettingsURLString)!) })
        top.present(box, animated: true)
    }
}

// MARK: - руки телеграма

extension PageScreen: TelegramRole.Hands {
    func reply(_ type: String, _ data: JSON) { bridge?.telegram(type, data) }

    func measure() -> TelegramRole.Measure {
        let safe = view.safeAreaInsets
        return .init(width: view.bounds.width.rounded(), height: (view.bounds.height - cut).rounded(),
                     top: safe.top, bottom: cut > 0 ? 0 : safe.bottom, left: safe.left, right: safe.right)
    }

    func feel(_ feel: Feel, _ strength: Double) { haptics.play(feel, strength) }

    func ask(_ popup: TelegramRole.Popup, _ answer: @escaping (String?) -> Void) {
        let box = UIAlertController(title: popup.title.isEmpty ? nil : popup.title, message: popup.message, preferredStyle: .alert)
        for button in popup.buttons {
            let style: UIAlertAction.Style = switch button.style {
            case .plain: .default
            case .cancel: .cancel
            case .destructive: .destructive
            }
            box.addAction(UIAlertAction(title: button.text, style: style) { _ in answer(button.id) })
        }
        top.present(box, animated: true)
    }

    func open(_ url: URL) { outside(url) }

    func scan(_ title: String, _ found: @escaping (String?) -> Void) {
        let scanner = ScannerScreen(title: title, found: found)
        self.scanner = scanner
        top.present(scanner, animated: true)
    }

    func stopScan() { scanner?.finish() }
    func hideKeyboard() { view.endEditing(true) }
    func save(_ url: URL, name: String) { documents.save(url, name: name, from: self) }
    var clipboard: String? { paste() }
}

// MARK: - переходы

extension PageScreen: WKNavigationDelegate {
    func webView(_ web: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping @MainActor (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { return decisionHandler(.cancel) }
        if action.shouldPerformDownload { return decisionHandler(.download) }
        // В приложении живёт только своя страница; остальное — в браузере, телеграме, звонилке телефона.
        let own = url.origin == bridge?.ownOrigin || ["about", "blob", "data"].contains(url.scheme ?? "")
        guard action.targetFrame?.isMainFrame ?? true, !own else { return decisionHandler(.allow) }
        outside(url)
        decisionHandler(.cancel)
    }

    func webView(_ web: WKWebView, decidePolicyFor response: WKNavigationResponse, decisionHandler: @escaping @MainActor (WKNavigationResponsePolicy) -> Void) {
        // Сервер назвал ответ вложением — это файл, даже если его можно показать: на месте страницы он бы запер приложение.
        let way = (response.response as? HTTPURLResponse)?.value(forHTTPHeaderField: "Content-Disposition") ?? ""
        decisionHandler(response.canShowMIMEType && !way.lowercased().hasPrefix("attachment") ? .allow : .download)
    }

    func webView(_ web: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) { documents.take(download, from: self) }
    func webView(_ web: WKWebView, navigationResponse: WKNavigationResponse, didBecome download: WKDownload) { documents.take(download, from: self) }

    func webView(_ web: WKWebView, didCommit navigation: WKNavigation!) {
        WebFactory.plain(web)
        told = nil
    }

    func webView(_ web: WKWebView, didFinish navigation: WKNavigation!) {
        guard web.url?.scheme != "about" else { return }
        tellMeasure()
        reveal()                                            // страница без нашего моста тоже должна показаться
    }

    func webView(_ web: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: any Error) { failed(error) }
    func webView(_ web: WKWebView, didFail navigation: WKNavigation!, withError error: any Error) { failed(error) }

    private func failed(_ error: any Error) {
        let error = error as NSError
        // Прервали сами: новый адрес, скачивание.
        if error.domain == NSURLErrorDomain && error.code == NSURLErrorCancelled || error.domain == "WebKitErrorDomain" && error.code == 102 { return }
        Log.page.error("страница не открылась: \(error.domain, privacy: .public) \(error.code)")
        guard curtain.isDown else { return }
        curtain.fail()
    }

    func webViewWebContentProcessDidTerminate(_ web: WKWebView) {
        Log.page.error("процесс страницы упал")
        onCrash()
    }
}

// MARK: - окна и доступы

extension PageScreen: WKUIDelegate {
    func webView(_ web: WKWebView, createWebViewWith configuration: WKWebViewConfiguration, for action: WKNavigationAction,
                 windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let url = action.request.url { outside(url) }
        return nil
    }

    /// Микрофон и камеру телефон уже спросил от имени приложения; второй вопрос — от имени сайта — лишний.
    func webView(_ web: WKWebView, requestMediaCapturePermissionFor origin: WKSecurityOrigin, initiatedByFrame frame: WKFrameInfo,
                 type: WKMediaCaptureType, decisionHandler: @escaping @MainActor (WKPermissionDecision) -> Void) {
        decisionHandler(frame.isMainFrame && origin.host == bridge?.ownOrigin.host ? .grant : .deny)
    }

    /// «Фото и видео» из чата. Веб-вью зовёт сюда, только пока `asksPhotos`.
    @available(iOS 18.4, *)
    func webView(_ web: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping @MainActor ([URL]?) -> Void) {
        pick(many: parameters.allowsMultipleSelection, completionHandler)
    }

    func pick(many: Bool, _ then: @escaping ([URL]?) -> Void) {
        if let id = handing {
            handing = nil
            then(recorder?.mail.file(id).map { [$0] })
            Task { asksPhotos = false }
            return
        }
        guard let gallery else { return then(nil) }
        wishes += 1
        let done: ([URL]?) -> Void = { [weak self] files in
            then(files)
            // Не сейчас: ответ мог прийти, пока веб-вью ещё внутри этого вызова.
            Task { self?.asksPhotos = false }
        }
        if isClipped { return openClip(gallery, done) }
        gallery.open(many: many, over: top, done)
    }

    func webView(_ web: WKWebView, runJavaScriptAlertPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping @MainActor () -> Void) {
        ask(.init(["message": .string(message), "buttons": [["type": "ok"]]])) { _ in completionHandler() }
    }

    func webView(_ web: WKWebView, runJavaScriptConfirmPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping @MainActor (Bool) -> Void) {
        ask(.init(["message": .string(message), "buttons": [["type": "cancel", "id": "нет"], ["type": "ok", "id": "да"]]])) {
            completionHandler($0 == "да")
        }
    }

    func webView(_ web: WKWebView, runJavaScriptTextInputPanelWithPrompt prompt: String, defaultText: String?, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping @MainActor (String?) -> Void) {
        let box = UIAlertController(title: nil, message: prompt, preferredStyle: .alert)
        box.addTextField { $0.text = defaultText }
        box.addAction(UIAlertAction(title: "Отмена", style: .cancel) { _ in completionHandler(nil) })
        box.addAction(UIAlertAction(title: "ОК", style: .default) { [weak box] _ in completionHandler(box?.textFields?.first?.text ?? "") })
        top.present(box, animated: true)
    }
}

extension UIViewController {
    /// Тот, поверх кого можно показать окно прямо сейчас.
    var top: UIViewController {
        var screen = self
        while let next = screen.presentedViewController, !next.isBeingDismissed { screen = next }
        return screen
    }
}
