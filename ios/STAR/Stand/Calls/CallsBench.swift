#if STAND
import Network
import UIKit

/// Звонки без оболочки: своё простое соединение с сервером пробы и ручки управления для сценариев.
///
///     open -g -n STAR.app --args -bench 9901 -server http://127.0.0.1:8901 -key … -who maxim -tone 523
///
/// GET  /state, /events, /heard (последние секунды звука), /shot
/// POST /page {op, …}, /system {press}, /wire {on}, /set {…}
final class CallsBench {
    private static var running: CallsBench?

    static func startIfAsked() {
        let args = UserDefaults.standard
        guard let port = NWEndpoint.Port(args.string(forKey: "bench") ?? ""), let server = args.url(forKey: "server"),
              let key = args.string(forKey: "key"), let who = args.string(forKey: "who") else { return }
        let stand = StandCalls.shared
        if args.double(forKey: "tone") > 0 { stand.media.audio.pitch = args.double(forKey: "tone") }
        if args.double(forKey: "stale") > 0 { stand.pace.iceStale = .seconds(args.double(forKey: "stale")) }
        running = CallsBench(port: port, wire: BenchWire(server: server, key: key, who: who))
    }

    private let wire: BenchWire
    private let host = BenchHost()
    private let calls: any Calls
    private let listener: NWListener?
    private let activity: any NSObjectProtocol

    private init(port: NWEndpoint.Port, wire: BenchWire) {
        self.wire = wire
        calls = Assembly.calls(wire: wire, host: host)
        // Окно стенда стоит за другими; без этого система его усыпила бы.
        activity = ProcessInfo.processInfo.beginActivity(options: [.userInitiated, .latencyCritical], reason: "stand")
        let local = NWParameters.tcp
        local.requiredLocalEndpoint = .hostPort(host: "127.0.0.1", port: port)
        listener = try? NWListener(using: local)
        host.calls = calls
        wire.calls = calls
        listener?.newConnectionHandler = { @Sendable connection in
            connection.start(queue: .main)
            Self.read(connection, Data())
        }
        listener?.start(queue: .main)
        Task {
            while UIApplication.shared.connectedScenes.isEmpty { try? await Task.sleep(for: .milliseconds(50)) }
            showStage()
            wire.open()
        }
    }

    private func showStage() {
        let window = UIApplication.shared.connectedScenes.compactMap { ($0 as? UIWindowScene)?.windows.first }.first
        let screen = UIViewController()
        screen.view.backgroundColor = .darkGray
        for layer in [calls.under, calls.over] {
            layer.frame = screen.view.bounds
            layer.autoresizingMask = [.flexibleWidth, .flexibleHeight]
            screen.view.addSubview(layer)
        }
        window?.rootViewController = screen
    }

    // MARK: ручки

    nonisolated private static func read(_ connection: NWConnection, _ had: Data) {
        connection.receive(minimumIncompleteLength: 1, maximumLength: 1 << 20) { data, _, isOver, _ in
            let all = had + (data ?? Data())
            guard let head = all.firstRange(of: Data("\r\n\r\n".utf8)) else {
                return isOver ? connection.cancel() : read(connection, all)
            }
            let lines = String(decoding: all[..<head.lowerBound], as: UTF8.self).components(separatedBy: "\r\n")
            let length = lines.lazy.compactMap { $0.lowercased().hasPrefix("content-length:") ? Int($0.dropFirst(15).trimmingCharacters(in: .whitespaces)) : nil }.first ?? 0
            let body = all[head.upperBound...]
            guard body.count >= length else { return isOver ? connection.cancel() : read(connection, all) }
            let path = lines[0].split(separator: " ").dropFirst().first.map(String.init) ?? "/"
            MainActor.assumeIsolated {
                let reply = running?.answer(path, (try? JSON(parsing: Data(body))) ?? .null) ?? Data()
                let head = "HTTP/1.1 200 OK\r\nContent-Length: \(reply.count)\r\nConnection: close\r\n\r\n"
                connection.send(content: Data(head.utf8) + reply, completion: .contentProcessed { _ in connection.cancel() })
            }
        }
    }

    private func answer(_ path: String, _ body: JSON) -> Data {
        let stand = StandCalls.shared
        switch path {
        case "/state":
            return (["calls": calls.state, "stand": stand.state, "busy": .bool(calls.isBusy), "wire": .bool(wire.isUp),
                     "events": .number(Double(host.events.count))] as JSON).data
        case "/events": return JSON.array(host.events).data
        case "/page": calls.page(body["op"].string ?? "", body.fields ?? [:])
        case "/system": StandSystem.Press(rawValue: body["press"].string ?? "").map(stand.system.press)
        case "/wire": body["on"].isTrue ? wire.open() : wire.drop()
        case "/heard": return stand.media.audio.heard(seconds: 3).withUnsafeBytes { Data($0) }
        case "/shot":
            guard let view = calls.under.window else { return Data() }
            return UIGraphicsImageRenderer(bounds: view.bounds).pngData { _ in view.drawHierarchy(in: view.bounds, afterScreenUpdates: true) }
        case "/set":
            if let on = body["screen"].double { host.isOnScreen = on != 0 }
            if let on = body["refuses"].double { stand.system.refuses = on != 0 }
            if let wait = body["sound"].double { stand.system.soundDelay = wait < 0 ? nil : .milliseconds(wait) }
            if let on = body["pods"].double { stand.voice.hasPods = on != 0 }
            if let on = body["camera"].double { (stand.media.camera as? StandCamera)?.interrupt(on != 0) }
            if let on = body["noise"].double { (stand.media.camera as? StandCamera)?.isNoisy = on != 0 }
            if let on = body["broken"].double { (stand.media.camera as? StandCamera)?.isBroken = on != 0 }
            if let on = body["answer"].double { stand.answer = on != 0 }
            if body["reset"].isTrue { stand.system.reset() }
            if body["deaf"].isTrue { stand.media.audio.forget() }
        default: return Data("?".utf8)
        }
        return Data("ok".utf8)
    }
}

private final class BenchHost: CallHost {
    weak var calls: (any Calls)?
    var events: [JSON] = []
    var isOnScreen = true

    private func note(_ t: String, _ d: JSON) {
        events.append(["at": .number((Date().timeIntervalSince1970 * 1000).rounded()), "t": .string(t), "d": d])
        if events.count > 4000 { events.removeFirst(1000) }
    }

    func emit(_ t: String, _ d: JSON) { note(t, d) }
    func engage(as name: String) { note("host", ["engage": .string(name)]) }
    func disengage() { note("host", "disengage") }
    func callBegan() { note("host", "began") }
    func callEnded() { note("host", "ended") }
    func missed(call id: String, name: String, at: Date) { note("host", ["missed": .string(name), "call": .string(id)]) }
}

/// Самое простое соединение: вошёл, поздоровался, слушает.
private final class BenchWire: Wire {
    weak var calls: (any Calls)?
    private(set) var isUp = false
    private let server: URL, key: String, who: String
    private var socket: URLSessionWebSocketTask?
    private var isWanted = false
    private var pass = "", name = ""

    init(server: URL, key: String, who: String) { (self.server, self.key, self.who) = (server, key, who) }

    func open() {
        isWanted = true
        guard socket == nil else { return }
        Task {
            do {
                var enter = URLRequest(url: server.appending(path: "enter"))
                enter.httpMethod = "POST"
                enter.httpBody = (["key": .string(key), "who": .string(who)] as JSON).data
                let me = try JSON(parsing: try await URLSession.shared.data(for: enter).0)
                (pass, name) = (me["init"].string ?? "", me["kind"] == "op" ? me["name"].string ?? "" : "")
                var address = URLComponents(url: server.appending(path: "api/call/ws"), resolvingAgainstBaseURL: false)
                address?.scheme = "ws"
                guard let url = address?.url else { return }
                let socket = URLSession.shared.webSocketTask(with: url)
                socket.maximumMessageSize = 1 << 22
                self.socket = socket
                socket.resume()
                try await say(["t": "auth", "tma": .string(pass), "as": .string(name),
                               "env": ["app": "ios", "ver": "1.0", "tg": "ios", "w": 440, "touch": true, "native": 1, "here": true]])
                while true {
                    guard case .string(let text) = try await socket.receive(), let m = try? JSON(parsing: Self.near(text)) else { continue }
                    if m["t"] == "ready" { isUp = true }
                    calls?.server(m["t"].string ?? "", m.fields ?? [:])
                }
            } catch { down() }
        }
    }

    /// Чужие пути, кроме пути через сам мак, стенду не нужны: в домашнюю сеть он не ходит.
    private static func near(_ text: String) -> String {
        text.replacing(/a=candidate:[^\\]*\\r\\n/) { $0.output.contains(" 127.0.0.1 ") ? $0.output : "" }
            .replacing(/"candidate": ?"([^"]*)"/) { $0.1.isEmpty || $0.1.contains(" 127.0.0.1 ") ? $0.0 : #""candidate": """# }
    }

    func drop() {
        isWanted = false
        socket?.cancel(with: .goingAway, reason: nil)
    }

    private func down() {
        socket = nil
        if isUp {
            isUp = false
            calls?.wireWentDown()
        }
        Task {
            try? await Task.sleep(for: .milliseconds(500))
            if isWanted { open() }
        }
    }

    private func say(_ message: JSON) async throws { try await socket?.send(.string(message.text)) }

    func send(_ t: String, _ fields: Fields) {
        guard isUp, let socket else { return }
        var message = fields
        message["t"] = .string(t)
        // Без ожидания: порядок сообщений — порядок вызовов.
        socket.send(.string(JSON.object(message).text)) { @Sendable _ in }
    }

    func get(_ path: String) async throws -> JSON {
        var request = URLRequest(url: server.appending(path: path))
        request.setValue("tma " + pass, forHTTPHeaderField: "Authorization")
        return try JSON(parsing: try await URLSession.shared.data(for: request).0)
    }
}
#endif
