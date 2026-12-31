import Foundation

/// Вход в STAR: приложение показывает код, человек подтверждает его в боте, приложение получает жетон.
final class Entry {
    enum Stage: Equatable {
        case start(String?)                    // строка — почему прошлый раз не вышло
        case asking
        case code(String, link: URL)
    }

    private static let checkEvery = 2.0

    private let server: Server
    private let later: any Later
    private let device: () -> String
    private let secret: () -> String

    private(set) var stage = Stage.start(nil) { didSet { if stage != oldValue { onChange(stage) } } }
    var onChange: (Stage) -> Void = { _ in }
    var onEnter: (Account) -> Void = { _ in }

    private var turn = 0
    private var asked = (id: "", secret: "", until: Date.distantPast)
    private var timer: Delayed?
    private var isChecking = false

    init(server: Server, later: any Later, device: @escaping @autoclosure () -> String, secret: @escaping () -> String = { Entry.random() }) {
        self.server = server
        self.later = later
        self.device = device
        self.secret = secret
    }

    func begin() {
        guard stage != .asking else { return }
        cancel()
        stage = .asking
        let turn = turn, secret = secret()
        Task {
            do {
                let answer = try await server.post("api/app/login", ["secret": .string(secret), "device": .string(device())])
                guard turn == self.turn else { return }
                guard let id = answer["id"].string, let code = answer["code"].string,
                      let link = answer["link"].string.flatMap(URL.init(string:)) else { return fail("Не получилось. Ещё раз") }
                // Наш срок чуть раньше, чем у сервера: о вышедшем он отвечает так же, как об отказе.
                asked = (id, secret, later.now.addingTimeInterval((answer["ttl"].double ?? 600) - 3))
                stage = .code(code, link: link)
                wait()
            } catch let trouble {
                guard turn == self.turn else { return }
                fail(Self.words(trouble))
            }
        }
    }

    /// Вернулись из телеграма — спросить сразу, не дожидаясь своей очереди.
    func check() {
        guard case .code = stage, !isChecking else { return }
        timer?.cancel()
        isChecking = true
        let turn = turn, asked = asked
        Task {
            let answer = try? await server.post("api/app/login/check", ["id": .string(asked.id), "secret": .string(asked.secret)])
            guard turn == self.turn else { return }
            isChecking = false
            switch answer?["state"].string {
            case "ok":
                guard let token = answer?["token"].string else { return fail("Не получилось. Ещё раз") }
                // Дальше спрашивать нельзя: каждый следующий ответ гасит прежний жетон.
                self.turn += 1
                stage = .start(nil)
                onEnter(.star(token: token, name: answer?["name"].string ?? ""))
            case _ where later.now >= asked.until: fail("Время вышло. Ещё раз")
            case "no": fail("Вход не подтверждён")
            default: wait()
            }
        }
    }

    func cancel() {
        turn += 1
        timer?.cancel()
        isChecking = false
        stage = .start(nil)
    }

    private func wait() {
        timer = later.after(Self.checkEvery) { [weak self] in self?.check() }
    }

    private func fail(_ text: String) {
        cancel()
        stage = .start(text)
    }

    static func words(_ trouble: any Error) -> String {
        switch trouble as? Trouble {
        case .refused(_, _, let text) where !text.isEmpty: text
        case .refused: "Не получилось. Ещё раз"
        default: "Нет связи"
        }
    }

    /// 32 случайных байта. По ним сервер узнаёт, что спрашивает тот же телефон, что просил код.
    static func random() -> String {
        var source = SystemRandomNumberGenerator()
        return (0..<32).map { _ in String(format: "%02x", UInt8.random(in: .min ... .max, using: &source)) }.joined()
    }
}
