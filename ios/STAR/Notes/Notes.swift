import Foundation

/// Новые сообщения → уведомления. Что нового, говорит сервер; что из этого человек и так видит, знаем мы.
final class Notes {
    struct Setup {
        var centre: any NoticeCentre
        /// Лента: что нового после места `after`.
        var feed: (_ after: JSON) async throws -> JSON
        /// Действие в чатах — то же, что шлёт страница.
        var act: (JSON) async throws -> Void
        /// Сказать серверу: до этого места показали, бот пусть молчит.
        var noted: (JSON) -> Void
        var memory: UserDefaults
        var later: any Later
    }

    static let calls = "звонки"
    private static let place = "лента"

    /// Этот чат сейчас перед глазами.
    var isSeen: (_ room: String) -> Bool = { _ in false }
    /// Скрытый режим и выход: ничего не показывать.
    private(set) var isOn = false
    private let setup: Setup
    private var turn = 0
    private var asking: Task<Void, Never>?
    private var again = false
    private var unread = 0

    init(_ setup: Setup) {
        self.setup = setup
        setup.centre.onReply = { [weak self] in await self?.reply($0) }
    }

    private var cursor: Int? {
        get { setup.memory.object(forKey: Self.place) as? Int }
        set { setup.memory.set(newValue, forKey: Self.place) }
    }

    func start() { isOn = true }

    /// Замолчать и убрать всё, что уже показали.
    func hush() {
        isOn = false
        turn += 1
        setup.centre.removeAll()
        badge(0)
    }

    /// Вошёл другой человек: прежнее место в ленте — не его.
    func forget() {
        hush()
        cursor = nil
    }

    // MARK: - новое

    /// Сервер: в чатах что-то изменилось.
    func team(unread count: Int, rings: Bool) {
        guard isOn else { return }
        // Стало меньше — прочитали на другом телефоне или в телеграме: уведомления об этом пора снять.
        let wasRead = count < unread
        badge(count)
        if rings || wasRead { news() }
    }

    func news() { Task { await refresh() } }

    /// Вернётся, когда всё новое показано. Запрос всегда один: позвали ещё раз — спросит снова, когда закончит.
    func refresh() async {
        guard isOn else { return }
        again = true
        let asking = asking ?? Task {
            while again, isOn {
                again = false
                let turn = turn
                let place = cursor.map { JSON.number(Double($0)) } ?? .null
                if let answer = try? await setup.feed(place), turn == self.turn { await show(answer, turn) }
            }
            self.asking = nil
        }
        self.asking = asking
        await asking.value
    }

    private func show(_ answer: JSON, _ turn: Int) async {
        let fresh = (answer["items"].array ?? []).filter { !isSeen($0["room"].string ?? "") }
        let isAllowed = await setup.centre.isAllowed()
        if isAllowed {
            for (n, item) in fresh.enumerated() {
                guard turn == self.turn else { return }         // пока показывали, включили скрытый режим
                await setup.centre.show(notice(item, hasSound: n == fresh.count - 1))
            }
        }
        await setup.centre.remove(threads: Set((answer["clear"].array ?? []).compactMap(\.string)))
        guard turn == self.turn else { return setup.centre.removeAll() }
        badge(answer["unread"].int ?? 0)
        guard let place = answer["cursor"].int else { return }
        cursor = place
        // Уведомления запрещены — молчим: о новом напишет бот. Молчим и когда показывать нечего: место в ленте уже
        // за тем, чего человек не видел.
        if isAllowed { setup.noted(answer["cursor"]) }
    }

    private func notice(_ item: JSON, hasSound: Bool) -> Notice {
        let room = item["room"].string ?? ""
        return Notice(id: "m.\(room).\(item["id"].int ?? 0)", title: item["title"].string ?? "",
                      subtitle: item["group"].isTrue ? item["who"].string ?? "" : "", body: item["text"].string ?? "",
                      thread: room, canReply: true, hasSound: hasSound)
    }

    private func badge(_ count: Int) {
        unread = count
        setup.centre.badge(count)
    }

    // MARK: - что сделал человек

    /// Открыл чат — его уведомления больше не нужны.
    func opened(_ room: String) { Task { await setup.centre.remove(threads: [room]) } }

    /// Вернулся в приложение: пропущенные он увидит в журнале.
    func returned() { Task { await setup.centre.remove(threads: [Self.calls]) } }

    func missed(_ id: String, from name: String) {
        guard isOn else { return }
        Task { await setup.centre.show(Notice(id: "miss.\(id)", title: name, body: "Пропущенный звонок", thread: Self.calls)) }
    }

    /// Приложение смахнули: дозвониться и написать на этот телефон больше нельзя, и человек должен это знать.
    func farewell() {
        guard isOn else { return }
        setup.centre.showNow(Notice(id: "выключено", title: "Звонки и сообщения выключены"))
    }

    private func reply(_ reply: Reply) async {
        let text = reply.text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else { return }
        // Один номер на все попытки: дошло с первой, а ответ потерялся — второго сообщения не будет.
        let message: JSON = ["op": "send", "room": .string(reply.room), "nonce": .string(UUID().uuidString), "text": .string(text)]
        guard await sent(message) else {
            return await setup.centre.show(Notice(id: "не ушло.\(UUID().uuidString)", title: "Не отправлено", subtitle: reply.title,
                                                  body: text, thread: reply.room, canReply: true))
        }
        // Ответил — значит, прочитал.
        if reply.notice.hasPrefix("m."), let id = reply.notice.split(separator: ".").last.flatMap({ Int($0) }) {
            try? await setup.act(["op": "read", "room": .string(reply.room), "id": .number(Double(id))])
        }
        await refresh()
    }

    /// Телефон только проснулся: сети может не быть ещё секунду-другую.
    private func sent(_ message: JSON) async -> Bool {
        for pause in [1.0, 3, 0] {
            do {
                try await setup.act(message)
                return true
            } catch Trouble.offline where pause > 0 {
                await withCheckedContinuation { go in setup.later.after(pause) { go.resume() } }
            } catch {
                return false
            }
        }
        return false
    }
}
