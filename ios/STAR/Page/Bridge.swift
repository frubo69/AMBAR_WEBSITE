import WebKit

/// События странице, пока она не сказала `ready`.
struct Backlog {
    private(set) var items: [(type: String, data: JSON)] = []
    private static let limit = 300
    /// Важно только последнее: списки и состояния.
    private static let states: Set = ["roster", "recent", "team", "levels", "route", "quality", "net", "ready", "offline"]

    mutating func add(_ type: String, _ data: JSON) {
        switch (type, data["t"].string) {
        case ("call", "sync"): items.removeAll { $0.type == "call" }          // снимок полный: всё прежнее в нём уже есть
        case ("call", let t?) where Self.states.contains(t): items.removeAll { $0.type == type && $0.data["t"].string == t }
        case ("open", _), ("here", _): items.removeAll { $0.type == type }
        default: break
        }
        items.append((type, data))
        if items.count > Self.limit { items.removeFirst(items.count - Self.limit) }
    }

    mutating func drain() -> [(type: String, data: JSON)] {
        defer { items = [] }
        return items
    }
}

/// Мост со страницей: `window.AmbarNative`, а на странице STAR ещё и роль телеграма.
final class Bridge: NSObject, WKScriptMessageHandler {
    /// Страница сказала приложению.
    var onSend: (_ type: String, _ data: JSON) -> Void = { _, _ in }
    /// Страница сказала телеграму.
    var onTelegram: (_ type: String, _ data: JSON) -> Void = { _, _ in }

    private(set) var isReady = false
    private(set) var backlog = Backlog()
    weak var web: WKWebView?
    /// Чья это страница: чужой мост не отвечает.
    let ownOrigin: URL

    init(origin: URL) { ownOrigin = origin.origin ?? origin }

    /// Ставится до первой строки страницы, только в главный кадр. Данные идут текстом JSON: дойдут ровно такими, какими
    /// их увидел бы сервер.
    static func script(telegram: Bool, attach: Bool = hasAttach) -> String {
        """
        (() => {
          const app = window.webkit.messageHandlers.star, fns = [];
          const post = (from, type, data) => app.postMessage([from, String(type), JSON.stringify(data === undefined ? {} : data) || 'null']);
          window.AmbarNative = {v: 1, app: '\(Bundle.main.version)', caps: ['calls', 'video', 'haptic', 'notes', 'share', 'route', 'pick', 'kb', 'slide', 'rise', 'keys', 'trip', 'grab', 'bundle', 'foot'\(attach ? ", 'attach', 'files', 'record'" : "")], corner: \(corner),
            send: (type, data) => post('page', type, data), on: fn => { if (typeof fn === 'function') fns.push(fn); }};
          Object.defineProperty(window, '__star', {value: list => {
            for (const [type, data] of list) for (const fn of fns.slice()) { try { fn(type, data); } catch (e) { console.error(e); } }
          }});
          \(telegram ? "window.TelegramWebviewProxy = {postEvent: (type, data) => app.postMessage(['tg', String(type), data || 'null'])};" : "")
          post('page', 'boot');
          const isField = el => {
            while (el && el.shadowRoot && el.shadowRoot.activeElement) el = el.shadowRoot.activeElement;
            return !!el && (el.isContentEditable || el.matches('textarea,input:not([type=checkbox],[type=radio],[type=file],[type=range],[type=button],[type=submit],[type=color])'));
          };
          for (const name of ['focusin', 'focusout'])
            window.addEventListener(name, e => post('page', 'typing', {on: isField(name === 'focusin' ? document.activeElement : e.relatedTarget)}), true);
        })();
        """
    }

    /// Скругление экрана: с такими углами едет чат, когда его смахивают. Имя у системы закрытое — нет его, и углы прямые.
    static var corner: Int {
        let name = "_displayCornerRadius"
        guard UIScreen.main.responds(to: Selector(name)), let radius = UIScreen.main.value(forKey: name) as? CGFloat else { return 0 }
        return Int(radius)
    }

    /// Своя шторка со скрепки и своя запись: выбор файлов веб-вью отдаёт приложению только с iOS 18.4.
    static var hasAttach: Bool {
        if #available(iOS 18.4, *) { return true }
        return false
    }

    /// Событие странице. До её `ready` копится, после — уходит сразу.
    func push(_ type: String, _ data: JSON) {
        guard isReady else { return backlog.add(type, data) }
        deliver([(type, data)])
    }

    /// Ответ телеграма.
    func telegram(_ type: String, _ data: JSON) {
        run("window.Telegram && Telegram.WebView && Telegram.WebView.receiveEvent(\(JSON.string(type).text), \(data.text))")
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        let source = message.frameInfo.securityOrigin
        guard message.frameInfo.isMainFrame, source.protocol == ownOrigin.scheme, source.host == ownOrigin.host,
              source.port == ownOrigin.port ?? 0,                // обычный порт WebKit называет нулём
              let parts = message.body as? [String], parts.count == 3 else { return }
        receive(from: parts[0], parts[1], (try? JSON(parsing: parts[2])) ?? .null)
    }

    func receive(from: String, _ type: String, _ data: JSON) {
        if from == "tg" { return onTelegram(type, data) }
        switch type {
        case "boot":                                   // страница началась заново: прежние слушатели умерли вместе с ней
            isReady = false
            backlog = Backlog()
        case "ready":
            isReady = true
            let waiting = backlog.drain()
            if !waiting.isEmpty { deliver(waiting) }
        default: break
        }
        onSend(type, data)
    }

    private func deliver(_ events: [(type: String, data: JSON)]) {
        run("window.__star && __star(\(JSON.array(events.map { [.string($0.type), $0.data] }).text))")
    }

    private func run(_ script: String) { web?.evaluateJavaScript(script, completionHandler: nil) }
}

extension Bundle {
    var version: String { infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.0" }
}
