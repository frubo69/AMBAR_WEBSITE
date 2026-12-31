import Foundation

/// Соединение с сервером: одно на человека, на экране и в кармане. Рвётся — поднимается само, с теми же паузами,
/// что у страницы: 1, 2, 4 … 30 секунд.
final class Socket: Wire {
    struct Setup {
        var url: () -> URL?
        /// Подпись не старше стольких секунд; 0 — только новая.
        var pass: (_ newerThan: TimeInterval) async throws -> String
        var get: (_ path: String) async throws -> JSON
        var line: (URL) -> any Line
        var later: any Later
        var version = "1.0"
        var width = 440
    }

    enum Phase: String { case off, waiting, opening, greeting, up }

    static let passLife: TimeInterval = 12 * 3600
    private static let greetingLimit = 10.0, pingEvery = 20.0, pongLimit = 10.0

    /// Всё, что прислал сервер, кроме отказа во входе.
    var onMessage: (String, Fields) -> Void = { _, _ in }
    /// Связи нет: и живая оборвалась, и новая не поднялась.
    var onDown: () -> Void = {}
    /// Доступ закрыт: новой подписи не дают.
    var onGone: () -> Void = {}

    private(set) var phase = Phase.off
    private(set) var name = ""
    /// Приложение на экране. Сервер по этому решает, кто «в сети» и когда писать ботом.
    var here = false { didSet { if here != oldValue { send("here", ["on": .bool(here)]) } } }

    private let setup: Setup
    private var line: (any Line)?
    private var turn = 0               // номер попытки: ответы прошлых попыток опоздали и не нужны
    private var tries = 0
    private var renew = false          // следующую подпись — только новую
    private var passAt = Date.distantPast
    private var timer: Delayed?
    private var pinging: Delayed?

    init(_ setup: Setup) { self.setup = setup }

    var isUp: Bool { phase == .up }

    func start(as name: String) {
        guard phase == .off || name != self.name else { return hurry() }
        let known = phase != .off
        self.name = name
        if known { drop() }
        tries = 0
        connect()
    }

    func stop() {
        drop()
        phase = .off
    }

    /// Ждать больше нечего: вернулись на экран, появилась сеть.
    func hurry() {
        guard phase == .waiting else { return }
        tries = 0
        connect()
    }

    /// Жива ли связь. Спящий телефон и смена сети обрывают её молча.
    func check() {
        guard isUp else { return hurry() }
        ping()
    }

    func send(_ t: String, _ fields: Fields) {
        guard isUp else { return }
        line?.send(JSON.object(fields.merging(["t": .string(t)]) { $1 }).text)
    }

    func get(_ path: String) async throws -> JSON { try await setup.get(path) }

    // MARK: -

    private func connect() {
        drop()
        phase = .opening
        let turn = turn, fresh = renew
        Task {
            do {
                let pass = try await setup.pass(fresh ? 0 : Self.passLife)
                guard turn == self.turn else { return }
                if fresh { renew = false; passAt = setup.later.now }
                open(pass)
            } catch let trouble as Trouble where trouble.isGone {
                guard turn == self.turn else { return }
                stop()
                onGone()
            } catch {
                guard turn == self.turn else { return }
                lost()
            }
        }
    }

    private func open(_ pass: String) {
        guard let url = setup.url() else { return lost() }
        let line = setup.line(url), turn = turn
        self.line = line
        phase = .greeting
        line.open { [weak self] text in
            guard let self, turn == self.turn else { return }
            received(text)
        } onClose: { [weak self] code in
            guard let self, turn == self.turn else { return }
            if code == 4403 { denied() } else { lost() }
        }
        line.send(JSON.object(["t": "auth", "tma": .string(pass), "as": .string(name), "env": [
            "app": "ios", "ver": .string(setup.version), "tg": "ios", "w": .number(Double(setup.width)),
            "touch": true, "native": 1, "here": .bool(here),
        ]]).text)
        let said = here
        greeted = { [weak self] in
            guard let self, here != said else { return }
            send("here", ["on": .bool(here)])            // ушли с экрана, пока здоровались
        }
        timer = setup.later.after(Self.greetingLimit) { [weak self] in self?.lost() }
    }

    private var greeted: () -> Void = {}

    private func received(_ text: String) {
        guard let fields = (try? JSON(parsing: text))?.fields, let t = fields["t"]?.string else { return }
        if t == "denied" { return denied() }
        if t == "ready" {
            timer?.cancel()
            phase = .up
            tries = 0
            greeted()
            waitPing()
        }
        onMessage(t, fields)
    }

    /// Подпись не приняли: либо она просто старая, либо доступ сняли. Что именно, скажет сам запрос новой.
    private func denied() {
        let justRenewed = setup.later.now.timeIntervalSince(passAt) < 30
        renew = true
        lost(after: justRenewed ? nil : 0)
    }

    private func lost(after seconds: Double? = nil) {
        drop()
        phase = .waiting
        onDown()
        guard phase == .waiting else { return }          // узнав об обрыве, могли и вовсе закрыть
        let pause = seconds ?? min(30, pow(2, Double(tries)))
        tries = min(tries + 1, 10)
        timer = setup.later.after(pause) { [weak self] in self?.connect() }
    }

    private func drop() {
        turn += 1
        timer?.cancel()
        pinging?.cancel()
        line?.close()
        line = nil
    }

    private func waitPing() {
        pinging?.cancel()
        pinging = setup.later.after(Self.pingEvery) { [weak self] in self?.ping() }
    }

    private func ping() {
        guard let line, isUp else { return }
        let turn = turn
        pinging?.cancel()
        pinging = setup.later.after(Self.pongLimit) { [weak self] in self?.lost() }
        line.ping { [weak self] alive in
            guard let self, turn == self.turn else { return }
            if alive { waitPing() } else { lost() }
        }
    }
}
