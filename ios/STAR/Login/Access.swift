import Foundation

/// Кто вошёл и какой подписью: сервер принимает её и от страницы, и от соединения, и от уведомлений.
final class Access {
    private let vault: any Vault
    private let carry: Server.Carrier
    private let later: any Later

    private(set) var account: Account?
    private var pass: (text: String, at: Date)?
    private var asking: Task<String, any Error>?
    private var owed: [String] { didSet { vault.owed = owed } }
    private var retry: Delayed?

    init(vault: any Vault, carry: @escaping Server.Carrier, later: any Later) {
        self.vault = vault
        self.carry = carry
        self.later = later
        account = vault.read()
        owed = vault.owed
    }

    /// Подписи скоро выйдет срок: странице и соединению пора брать новую.
    var isStale: Bool { account?.isTrial == false && later.now.timeIntervalSince(pass?.at ?? .distantPast) > Socket.passLife }

    var server: Server? { account.map { Server(base: $0.base, carry: carry) } }

    func server(at base: URL) -> Server { Server(base: base, carry: carry) }

    func enter(_ account: Account) {
        asking?.cancel()
        asking = nil
        pass = nil
        self.account = account
        vault.write(account)
    }

    /// На странице пробы выбрали человека, или она сама взяла ему новую подпись. Пустой — никого.
    func choose(who: String, name: String, pass text: String) {
        guard case .trial(let base, let key, _, _) = account else { return }
        enter(.trial(base: base, key: key, who: who, name: name))
        if !text.isEmpty { pass = (text, later.now) }
    }

    func leave() {
        asking?.cancel()
        asking = nil
        pass = nil
        account = nil
        vault.erase()
    }

    /// «Выйти». С телефона вход стирается сразу, а серверу о нём скажет `settle` — сейчас или когда появится связь.
    func quit() {
        if case .star(let token, _) = account { owed.append(token) }
        leave()
    }

    /// Закрыть на сервере входы, из которых здесь уже вышли. Не ответил — ещё раз через полминуты и при запуске.
    func settle() async {
        retry?.cancel()
        for token in owed {
            do { _ = try await server(at: Site.star).post("api/app/logout", [:], .bearer(token)) }
            catch let trouble as Trouble where trouble.isGone {}               // его уже закрыли
            catch { continue }
            owed.removeAll { $0 == token }
        }
        guard !owed.isEmpty else { return }
        retry = later.after(30) { [weak self] in Task { await self?.settle() } }
    }

    /// Подпись не старше `age` секунд: есть такая — она, нет — новая с сервера.
    func pass(newerThan age: TimeInterval) async throws -> String {
        if let pass, later.now.timeIntervalSince(pass.at) < age { return pass.text }
        // Страница, соединение и уведомления спрашивают разом — запрос один на всех.
        if let asking { return try await asking.value }
        guard let account else { throw Trouble.offline }
        let task = Task { try await fresh(for: account) }
        asking = task
        defer { if asking == task { asking = nil } }
        return try await task.value
    }

    private func fresh(for account: Account) async throws -> String {
        let server = Server(base: account.base, carry: carry)
        let answer: JSON
        switch account {
        case .star(let token, _):
            answer = try await server.post("api/app/session", [:], .bearer(token))
        case .trial(_, let key, let who, _):
            guard !who.isEmpty else { throw Trouble.offline }
            do { answer = try await server.post("enter", ["key": .string(key), "who": .string(who)]) }
            catch Trouble.refused(status: 403, _, let text) { throw Trouble.refused(status: 403, code: "key", text: text) }
        }
        guard let text = answer["init"].string, !text.isEmpty else { throw Trouble.offline }
        // Пока ждали ответа, могли выйти или войти другим.
        guard account == self.account else { throw CancellationError() }
        pass = (text, later.now)
        if case .star(let token, let name) = account, let now = answer["name"].string, now != name {
            self.account = .star(token: token, name: now)
            vault.write(.star(token: token, name: now))
        }
        return text
    }
}
