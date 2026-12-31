import Foundation
import Testing
@testable import STAR

/// Часы, которые двигают руками.
final class HandClock: Later {
    private(set) var now = Date(timeIntervalSince1970: 1_800_000_000)
    private var waiting: [(at: Date, work: Delayed)] = []

    @discardableResult func after(_ seconds: Double, _ work: @escaping () -> Void) -> Delayed {
        let delayed = Delayed(work)
        waiting.append((now.addingTimeInterval(seconds), delayed))
        return delayed
    }

    /// Прошло столько секунд. Дела выполняются по очереди, каждое — в свой миг.
    func pass(_ seconds: Double) async {
        let end = now.addingTimeInterval(seconds)
        while let next = waiting.filter({ $0.at <= end }).min(by: { $0.at < $1.at }) {
            waiting.removeAll { $0.work === next.work }
            now = max(now, next.at)
            next.work.run()
            await settle()
        }
        now = end
        await settle()
    }
}

/// Дать доработать всему, что уже запущено.
func settle() async { for _ in 0..<40 { await Task.yield() } }

/// Сервер, который отвечает, чему научили, и помнит, о чём спрашивали.
final class FakeServer {
    struct Asked { var path: String, body: JSON, pass: String }

    private(set) var asked: [Asked] = []
    var answers: [String: (JSON) -> (Int, JSON)] = [:]
    var isDown = false
    /// Ответы ждут, пока не разрешат.
    var isHeld = false

    func answer(_ path: String, _ body: JSON) { answer(path, 200, body) }
    func answer(_ path: String, _ status: Int, _ body: JSON) { answers[path] = { _ in (status, body) } }

    var carry: Server.Carrier {
        { request in try await self.take(request) }
    }

    private func take(_ request: URLRequest) async throws -> (Data, Int) {
        let path = request.url?.path() ?? "", body = request.httpBody.flatMap { try? JSON(parsing: $0) } ?? .null
        asked.append(Asked(path: path, body: body, pass: request.value(forHTTPHeaderField: "Authorization") ?? ""))
        while isHeld { await Task.yield() }
        guard !isDown else { throw URLError(.notConnectedToInternet) }
        guard let (status, answer) = answers[path]?(body) else { return (Data("нет".utf8), 404) }
        return (answer.data, status)
    }

    func count(_ path: String) -> Int { asked.filter { $0.path == path }.count }
}

final class MemoryVault: Vault {
    var account: Account?
    var owed: [String] = []
    init(_ account: Account? = nil) { self.account = account }
    func read() -> Account? { account }
    func write(_ account: Account) { self.account = account }
    func erase() { account = nil }
}

/// Чистая память на один тест.
func freshMemory() -> UserDefaults {
    let name = "star.tests.\(UUID().uuidString)"
    let memory = UserDefaults(suiteName: name) ?? .standard
    memory.removePersistentDomain(forName: name)
    return memory
}

let base = URL(string: "http://127.0.0.1:1")!
