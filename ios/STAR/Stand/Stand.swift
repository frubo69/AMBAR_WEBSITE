#if STAND
import UIKit
import WebKit

/// Стенд на маке: управление с 127.0.0.1 и подставной телефон — чтобы мак ни о чём не спрашивал. Аргументы запуска:
/// `-port 9911` — порт управления, `-base http://127.0.0.1:8903` — сервер STAR, `-link http://…/#ключ.кто` — войти по
/// ссылке, `-clip текст` — что в буфере, `-stub 1` — звонки-заглушка, `-size 440x956`, `-safe 62,34` — вырезы,
/// `-keep имя` — память между запусками (без него каждый запуск — как первый), `-away 1` — подняться в фоне,
/// `-silence 1` — беззвучная дорожка настоящая.
final class Stand {
    private(set) static var shared: Stand?

    let shell: Shell
    let vault: StandVault
    let haptics = StandHaptics()
    let reach = StandReach()
    let centre = StandCentre()
    let silence: StandSilence
    let refresh = StandRefresh()
    let gallery = StandGallery()
    let keys = StandKeys()
    private(set) var asked = 0
    let memory: UserDefaults
    private(set) var opened: [String] = []
    private(set) var files: [JSON] = []
    var clipboard: String?
    private(set) var window: UIWindow?
    private var frame: StandFrame?
    private var server: StandServer?

    static func shell() -> Shell {
        let stand = Stand()
        shared = stand
        return stand.shell
    }

    static func text(_ key: String) -> String? { UserDefaults.standard.string(forKey: key) }

    private init() {
        let keep = Self.text("keep")
        let memory = UserDefaults(suiteName: "star.stand.\(keep ?? "once")") ?? .standard
        if keep == nil { memory.removePersistentDomain(forName: "star.stand.once") }
        self.memory = memory
        let vault = StandVault(keep == nil ? nil : memory)
        self.vault = vault
        clipboard = Self.text("clip")
        if let link = Self.text("link"), let account = Account(link: link) { vault.write(account) }

        let later = MainLater()
        silence = StandSilence(Self.text("silence") == nil ? nil : SilentTrack(later: later))
        var phone = Phone(vault: vault, carry: Server.network, line: WebLine.init, reach: reach, later: later, haptics: haptics,
                          centre: centre, silence: silence, refresh: refresh, ask: {}, memory: memory, store: { .nonPersistent() },
                          outside: { _ in }, paste: { nil }, offer: { _, _, _ in }, gallery: gallery, studio: .stand, calls: Assembly.calls)
        var asked: () -> Void = {}
        phone.ask = { asked() }
        let store = keep.map { WKWebsiteDataStore(forIdentifier: Self.id($0)) } ?? .nonPersistent()
        phone.store = { store }
        if Self.text("stub") != nil { phone.calls = { StubCalls(wire: $0, host: $1) } }
        var open: (URL) -> Void = { _ in }, paste: () -> String? = { nil }
        phone.outside = { open($0) }
        phone.paste = { paste() }
        var take: (URL) -> Void = { _ in }
        phone.offer = { files, words, screen in
            files.forEach(take)
            Documents.sheet(files, words, screen)
        }
        shell = Shell(phone)
        open = { [weak self] in self?.opened.append($0.absoluteString) }
        paste = { [weak self] in self?.clipboard }
        take = { [weak self] file in
            let bytes = (try? Data(contentsOf: file)) ?? Data()
            self?.files.append(["имя": .string(file.lastPathComponent), "байт": .number(Double(bytes.count)), "начало": .string(String(decoding: bytes.prefix(24), as: UTF8.self))])
            try? FileManager.default.removeItem(at: file.deletingLastPathComponent())
        }
        asked = { [weak self] in self?.asked += 1 }
        if let port = Self.text("port").flatMap(UInt16.init) { server = StandServer(port: port, stand: self) }
    }

    /// Одно и то же имя — одно и то же хранилище страницы.
    private static func id(_ name: String) -> UUID {
        var bytes = Array(name.utf8.prefix(16))
        bytes += Array(repeating: 7, count: 16 - bytes.count)
        return bytes.withUnsafeBytes { NSUUID(uuidBytes: $0.bindMemory(to: UInt8.self).baseAddress) as UUID }
    }

    func connect(_ window: UIWindow) {
        self.window = window
        let size = (Self.text("size") ?? "440x956").split(separator: "x").compactMap { Double($0) }
        let safe = (Self.text("safe") ?? "62,34").split(separator: ",").compactMap { Double($0) }
        let frame = StandFrame(shell.root, size: CGSize(width: size[0], height: size[1]), top: safe[0], bottom: safe[1])
        self.frame = frame
        window.rootViewController = frame
        if let scene = window.windowScene {
            #if targetEnvironment(macCatalyst)
            scene.titlebar?.titleVisibility = .hidden
            #endif
            scene.sizeRestrictions?.minimumSize = CGSize(width: 220, height: 300)
        }
        if Self.text("away") == nil { shell.appear() }
    }

    // MARK: - команды

    func state() -> JSON {
        let page = shell.page
        return [
            "экран": .bool(shell.isOnScreen),
            "вид": .string(shell.root.current.map { String(describing: type(of: $0)) } ?? ""),
            "вход": .string(shell.login.map { "\($0.stage)" } ?? ""),
            "аккаунт": vault.summary,
            "связь": .string(shell.socket.phase.rawValue), "имя": .string(shell.socket.name), "держать": .bool(shell.isEngaged),
            "страница": ["адрес": .string(page?.web?.url.map { $0.absoluteString.components(separatedBy: "#")[0] } ?? ""),
                         "готова": .bool(page?.bridge?.isReady ?? false), "занавес": .bool(page?.curtain.isDown ?? false),
                         "сбой": .bool(page?.curtain.hasFailed ?? false), "ждёт": .number(Double(page?.bridge?.backlog.items.count ?? 0))],
            "место": ["связь": .bool(shell.place.isTeamOpen), "чат": shell.place.room.map(JSON.string) ?? .null],
            "размеры": page.map { ["окно": $0.measure().viewport, "вырез": $0.measure().safeArea] } ?? .null,
            "отклик": .array(haptics.played.map(JSON.string)), "касаний": .number(Double(haptics.warmed)), "при записи": .number(Double(haptics.allowed)),
            "открыто": .array(opened.map(JSON.string)), "файлы": .array(files),
            "окно": .string(page?.top as? UIAlertController != nil ? "вопрос" : page?.top is UIActivityViewController ? "лист" : ""),
            "уведомления": ["показаны": .array(centre.shown.map(StandCentre.words)), "значок": .number(Double(centre.count)),
                            "звучало": .number(Double(centre.sounds)), "включены": .bool(shell.notes.isOn), "спросили": .number(Double(asked))],
            "медиатека": .array(gallery.asked.map(JSON.string)), "камера": .array(StandLens.log.map(JSON.string)),
            "запись": .string(page?.recorder.map { "\($0.step)" } ?? ""), "микрофон": .array(StandEar.log.map(JSON.string)),
            "тишина": .string(silence.state), "обновление": .string(refresh.state),
            "звонки": shell.calls.state,
            "система": StandCalls.shared.state,
        ]
    }

    func command(_ op: String, _ data: JSON) async -> JSON {
        switch op {
        case "away": shell.disappear()
        case "back": shell.appear()
        case "net": reach.change(data["on"].isTrue)
        case "clip": clipboard = data["text"].string
        case "keyboard": keyboard(data["h"].double ?? 0)
        case "keys":
            guard data["on"].isTrue else { return keys.stop() }
            shell.page.map { keys.start(in: $0.view, web: $0.web) }
        case "permit": centre.isPermitted = data["on"].isTrue
        case "notice": centre.onTap(data["thread"].string ?? "")
        case "reply": await centre.onReply(Reply(notice: data["id"].string ?? "", room: data["room"].string ?? "", title: data["title"].string ?? "", text: data["text"].string ?? ""))
        case "refresh": await refresh.run()
        case "missed": shell.missed(call: data["id"].string ?? "1", name: data["name"].string ?? "", at: Date())
        case "call": data["on"].isTrue ? shell.callBegan() : shell.callEnded()
        case "end": shell.end()
        case "crash": shell.page.map { page in page.web.map { page.webViewWebContentProcessDidTerminate($0) } }
        case "forget": haptics.played = []; opened = []; files = []; gallery.asked = []
        case "gallery": gallery.files = (data["files"].array ?? []).compactMap(\.string).map { URL(fileURLWithPath: $0) }
        case "film": StandLens.film = data["file"].string.map { URL(fileURLWithPath: $0) }
        case "tap": return .bool(tap(data["text"].string ?? ""))
        case "answer": return .bool(answer(data["text"].string ?? ""))
        case "system":
            guard let press = StandSystem.Press(rawValue: data["press"].string ?? "") else { return false }
            StandCalls.shared.system.press(press)
        case "refuse": StandCalls.shared.system.refuses = data["on"].isTrue
        case "beat": StandEar.isTicking = data["on"].isTrue
        case "size":
            frame?.set(CGSize(width: data["w"].double ?? 440, height: data["h"].double ?? 956), top: data["top"].double ?? 62, bottom: data["bottom"].double ?? 34)
        default: return ["нет такой команды": .string(op)]
        }
        return true
    }

    /// Клавиатуры у мака нет: шлём то же сообщение, что шлёт телефон, — дальше всё настоящее.
    private func keyboard(_ height: Double) {
        guard let frame, let window else { return }
        let whole = frame.phone.convert(frame.phone.bounds, to: nil)
        let scale = whole.height / frame.phone.bounds.height
        let rect = CGRect(x: whole.minX, y: whole.maxY - height * scale, width: whole.width, height: max(height, 1) * scale)
        let screen = window.convert(rect, to: window.screen.coordinateSpace)
        NotificationCenter.default.post(name: UIResponder.keyboardWillChangeFrameNotification, object: window.screen, userInfo: [
            UIResponder.keyboardFrameEndUserInfoKey: NSValue(cgRect: screen), UIResponder.keyboardAnimationDurationUserInfoKey: 0.25,
            UIResponder.keyboardAnimationCurveUserInfoKey: UInt(7),
        ])
    }

    /// Нажать родную кнопку по её словам.
    private func tap(_ text: String) -> Bool {
        func find(_ view: UIView) -> UIView? {
            if view.isHidden || view.alpha < 0.05 { return nil }
            if let key = view as? UIControl, key.isUserInteractionEnabled, [(key as? UIButton)?.configuration?.title, key.accessibilityLabel].contains(text) { return key }
            if view is UITableViewCell, view.accessibilityLabel == text { return view }
            return view.subviews.lazy.compactMap(find).first
        }
        switch find(shell.root.top.view) ?? find(shell.root.view) {
        case let key as UIControl: key.sendActions(for: .touchUpInside)
        case let row as UITableViewCell:
            guard let list = sequence(first: row as UIView, next: \.superview).lazy.compactMap({ $0 as? UITableView }).first,
                  let path = list.indexPath(for: row) else { return false }
            list.delegate?.tableView?(list, didSelectRowAt: path)
        default: return false
        }
        return true
    }

    /// Ответить в системном окошке.
    private func answer(_ text: String) -> Bool {
        guard let box = shell.root.top as? UIAlertController, let action = box.actions.first(where: { $0.title == text }) else { return false }
        typealias Handler = @convention(block) (UIAlertAction) -> Void
        guard let block = action.value(forKey: "handler") else { return false }
        box.dismiss(animated: false)
        unsafeBitCast(block as AnyObject, to: Handler.self)(action)
        return true
    }

    func picture() async -> Data? {
        guard let phone = frame?.phone else { return nil }
        // Страницу рисует другой процесс: в снимок окна она может не попасть, поэтому её кадр берём у неё самой.
        let page = shell.page
        var shot: UIImage?
        if let web = page?.web { shot = try? await web.takeSnapshot(configuration: nil) }
        let format = UIGraphicsImageRendererFormat()
        format.scale = 2
        return UIGraphicsImageRenderer(bounds: phone.bounds, format: format).pngData { context in
            Look.backdrop.setFill()
            context.fill(phone.bounds)
            guard let page, let web = page.web, page.view.superview != nil else {
                phone.drawHierarchy(in: phone.bounds, afterScreenUpdates: true)
                return
            }
            page.view.subviews.forEach { layer in
                if layer === web { shot?.draw(in: web.frame) }
                else if !layer.isHidden { context.cgContext.saveGState(); context.cgContext.setAlpha(layer.alpha); layer.layer.render(in: context.cgContext); context.cgContext.restoreGState() }
            }
        }
    }
}

/// Телефон внутри окна мака: точный размер и вырезы, каким бы ни было само окно.
final class StandFrame: UIViewController {
    let phone = UIView()
    private let inner: UIViewController
    private var size: CGSize, topInset: Double, bottomInset: Double

    init(_ inner: UIViewController, size: CGSize, top: Double, bottom: Double) {
        self.inner = inner
        self.size = size
        topInset = top
        bottomInset = bottom
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) { nil }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .black
        phone.clipsToBounds = true
        view.addSubview(phone)
        addChild(inner)
        phone.addSubview(inner.view)
        inner.didMove(toParent: self)
    }

    func set(_ size: CGSize, top: Double, bottom: Double) {
        self.size = size
        topInset = top
        bottomInset = bottom
        view.setNeedsLayout()
        view.layoutIfNeeded()
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        phone.transform = .identity
        phone.bounds = CGRect(origin: .zero, size: size)
        phone.center = CGPoint(x: view.bounds.midX, y: view.bounds.midY)
        let scale = min(1, view.bounds.width / size.width, view.bounds.height / size.height)
        phone.transform = CGAffineTransform(scaleX: scale, y: scale)
        inner.view.frame = phone.bounds
        let own = inner.view.safeAreaInsets, extra = inner.additionalSafeAreaInsets
        inner.additionalSafeAreaInsets = UIEdgeInsets(top: topInset - (own.top - extra.top), left: 0, bottom: bottomInset - (own.bottom - extra.bottom), right: 0)
    }
}
#endif
