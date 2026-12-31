import Foundation
import Testing
@testable import STAR

struct LinkTests {
    @Test(arguments: [
        ("http://127.0.0.1:8902/#ключключ.maxim", nil),                    // ключ — латиница, цифры, «-» и «_»
        ("http://127.0.0.1:8902/#abc-DEF_123456.maxim", "maxim"),
        ("http://127.0.0.1:8902/#abc-DEF_123456", ""),
        ("держи: https://150-241-70-116.sslip.io:8443/#abc-DEF_123456 — заходи", ""),
        ("https://150-241-70-116.sslip.io:8443/#abc-DEF_123456.olesya, жду", "olesya"),
        ("https://example.com/#abc-DEF_123456", nil),
        ("http://150-241-70-116.sslip.io:8443/#abc-DEF_123456", nil),       // без шифрования ключ по сети не отправим
        ("https://150-241-70-116.sslip.io.example.com/#abc-DEF_123456", nil),
        ("https://150-241-70-116.sslip.io:8443/", nil),
        ("привет", nil),
    ]) func `ссылка пробы`(text: String, who: String?) {
        guard let account = Account(link: text) else {
            #expect(who == nil)
            return
        }
        guard case .trial(_, let key, let found, _) = account else {
            Issue.record("не проба")
            return
        }
        #expect(key == "abc-DEF_123456")
        #expect(found == who)
    }

    @Test func `адрес страницы пробы`() {
        let account = Account.trial(base: URL(string: "http://127.0.0.1:8902")!, key: "abc-DEF_123456", who: "maxim", name: "")
        #expect(account.page(pass: "")?.absoluteString == "http://127.0.0.1:8902/#abc-DEF_123456.maxim")
        #expect(Account.trial(base: account.base, key: "abc-DEF_123456", who: "", name: "").page(pass: "")?.absoluteString
                == "http://127.0.0.1:8902/#abc-DEF_123456")
    }

    @Test func `подпись доходит до страницы буква в букву`() throws {
        let pass = #"user=%7B%22id%22%3A1%2C%22first_name%22%3A%22%D0%90%22%7D&auth_date=1&hash=ab+/="#
        let url = try #require(Account.star(token: "t", name: "").page(pass: pass))
        #expect(url.path() == "/owner/")
        let parts = try #require(url.fragment(percentEncoded: true)).split(separator: "&").map { $0.split(separator: "=", maxSplits: 1).map(String.init) }
        #expect(parts.map { $0[0] } == ["tgWebAppData", "tgWebAppVersion", "tgWebAppPlatform", "tgWebAppThemeParams"])
        #expect(parts[0][1].removingPercentEncoding == pass)
        #expect(!parts[0][1].contains("&") && !parts[0][1].contains("+"))
        #expect(try JSON(parsing: #require(parts[3][1].removingPercentEncoding)) == TelegramRole.theme)
    }

    @Test func `адрес соединения`() {
        #expect(URL(string: "https://a.b:8443")!.socket("api/call/ws")?.absoluteString == "wss://a.b:8443/api/call/ws")
        #expect(URL(string: "http://127.0.0.1:1")!.socket("api/call/ws")?.absoluteString == "ws://127.0.0.1:1/api/call/ws")
    }

    @Test func `вход переживает запись и чтение`() throws {
        for account in [Account.star(token: "t", name: "Имя"), .trial(base: base, key: "k", who: "w", name: "Имя")] {
            #expect(try JSONDecoder().decode(Account.self, from: JSONEncoder().encode(account)) == account)
        }
    }
}

struct EntryTests {
    let server = FakeServer(), clock = HandClock()
    let entry: Entry

    init() {
        entry = Entry(server: Server(base: base, carry: server.carry), later: clock, device: "iPhone", secret: { "секрет" })
        server.answer("/api/app/login", ["id": "a1", "code": "48", "link": "https://t.me/bot?start=app_a1", "ttl": 600])
        server.answer("/api/app/login/check", ["state": "wait"])
    }

    private var isWaiting: Bool { if case .code = entry.stage { true } else { false } }

    @Test func `код, ожидание, вход`() async {
        var entered: [Account] = []
        entry.onEnter = { entered.append($0) }
        entry.begin()
        #expect(entry.stage == .asking)
        await settle()
        #expect(entry.stage == .code("48", link: URL(string: "https://t.me/bot?start=app_a1")!))
        #expect(server.asked[0].body == ["secret": "секрет", "device": "iPhone"])
        await clock.pass(5)
        #expect(server.count("/api/app/login/check") == 2 && isWaiting)
        #expect(server.asked.last?.body == ["id": "a1", "secret": "секрет"])
        server.answer("/api/app/login/check", ["state": "ok", "token": "жетон", "name": "Имя"])
        await clock.pass(2)
        #expect(entered == [.star(token: "жетон", name: "Имя")])
        // Спросить ещё раз — значит погасить жетон, который только что выдали.
        await clock.pass(60)
        entry.check()
        await settle()
        #expect(server.count("/api/app/login/check") == 3)
    }

    @Test func `вернулись из телеграма — спрашиваем сразу и один раз`() async {
        entry.begin()
        await settle()
        server.isHeld = true
        entry.check()
        entry.check()
        await settle()
        #expect(server.count("/api/app/login/check") == 1)
        server.isHeld = false
        await settle()
        await clock.pass(2)
        #expect(server.count("/api/app/login/check") == 2)
    }

    @Test func `отказ, срок, отмена`() async {
        entry.begin()
        await settle()
        server.answer("/api/app/login/check", ["state": "no"])
        await clock.pass(2)
        #expect(entry.stage == .start("Вход не подтверждён"))

        server.answer("/api/app/login/check", ["state": "wait"])
        entry.begin()
        await settle()
        await clock.pass(596)
        #expect(isWaiting)
        server.answer("/api/app/login/check", ["state": "no"])                  // срок вышел и у сервера
        await clock.pass(4)
        #expect(entry.stage == .start("Время вышло. Ещё раз"))
        server.answer("/api/app/login/check", ["state": "wait"])

        entry.begin()
        await settle()
        entry.cancel()
        let before = server.asked.count
        await clock.pass(30)
        #expect(entry.stage == .start(nil) && server.asked.count == before)
    }

    @Test func `ответ на брошенный запрос опоздал`() async {
        server.isHeld = true
        entry.begin()
        await settle()
        entry.cancel()
        server.isHeld = false
        await settle()
        #expect(entry.stage == .start(nil))
    }

    @Test func `связь пропала, пока ждали, — ждём дальше`() async {
        entry.begin()
        await settle()
        server.isDown = true
        await clock.pass(6)
        #expect(isWaiting)
        server.isDown = false
        server.answer("/api/app/login/check", ["state": "ok", "token": "t", "name": ""])
        var hasEntered = false
        entry.onEnter = { _ in hasEntered = true }
        await clock.pass(2)
        #expect(hasEntered)
    }

    @Test func `почему не вышло`() async {
        server.isDown = true
        entry.begin()
        await settle()
        #expect(entry.stage == .start("Нет связи"))
        server.isDown = false
        server.answer("/api/app/login", 429, ["error": "Слишком часто. Подождите десять минут", "code": "limit"])
        entry.begin()
        await settle()
        #expect(entry.stage == .start("Слишком часто. Подождите десять минут"))
        server.answer("/api/app/login", 503, [:])
        entry.begin()
        await settle()
        #expect(entry.stage == .start("Не получилось. Ещё раз"))
    }

    @Test func `секрет — 32 случайных байта`() {
        let one = Entry.random(), two = Entry.random()
        #expect(one.wholeMatch(of: /[0-9a-f]{64}/) != nil && one != two)
    }
}

struct AccessTests {
    let server = FakeServer(), clock = HandClock(), vault = MemoryVault(.star(token: "жетон", name: "Имя"))
    let access: Access

    init() {
        access = Access(vault: vault, carry: server.carry, later: clock)
        var n = 0
        server.answers["/api/app/session"] = { _ in
            n += 1
            return (200, ["init": .string("подпись \(n)"), "ttl": 86400, "name": "Имя"])
        }
    }

    @Test func `одна подпись на всех, кто спросил разом`() async throws {
        server.isHeld = true                                                // ответ не обгонит тех, кто ещё не спросил
        let calls = [0, 0, 100].map { age in Task { try await access.pass(newerThan: age) } }
        await settle()
        server.isHeld = false
        var all: [String] = []
        for call in calls { all.append(try await call.value) }
        #expect(all == ["подпись 1", "подпись 1", "подпись 1"] && server.asked.count == 1)
        #expect(server.asked[0].pass == "Bearer жетон")
    }

    @Test func `свежая — из памяти, старая — новая`() async throws {
        _ = try await access.pass(newerThan: 0)
        await clock.pass(3600)
        #expect(try await access.pass(newerThan: Socket.passLife) == "подпись 1" && !access.isStale)
        await clock.pass(12 * 3600)
        #expect(access.isStale)
        #expect(try await access.pass(newerThan: Socket.passLife) == "подпись 2")
    }

    @Test func `доступ сняли`() async {
        server.answer("/api/app/session", 401, ["error": "Вход закрыт", "code": "gone"])
        await #expect(throws: Trouble.refused(status: 401, code: "gone", text: "Вход закрыт")) { try await access.pass(newerThan: 0) }
        #expect(Trouble.refused(status: 401, code: "gone", text: "").isGone)
        #expect(!Trouble.refused(status: 401, code: "", text: "").isGone && !Trouble.refused(status: 503, code: "gone", text: "").isGone && !Trouble.offline.isGone)
    }

    @Test func `вышли, пока ждали подпись, — чужая не останется`() async {
        server.isHeld = true
        let late = Task { try await access.pass(newerThan: 0) }
        await settle()
        access.leave()
        server.isHeld = false
        await #expect(throws: (any Error).self) { try await late.value }
        #expect(vault.account == nil && access.account == nil)
        await #expect(throws: Trouble.offline) { try await access.pass(newerThan: 0) }
    }

    @Test func `вышли без связи — сервер узнает потом`() async {
        server.isDown = true
        access.quit()
        await access.settle()
        #expect(access.account == nil && vault.account == nil && vault.owed == ["жетон"])
        server.isDown = false
        server.answer("/api/app/logout", ["ok": true])
        await clock.pass(29)
        #expect(server.count("/api/app/logout") == 1 && vault.owed == ["жетон"])
        await clock.pass(1)
        #expect(server.count("/api/app/logout") == 2 && server.asked.last?.pass == "Bearer жетон" && vault.owed.isEmpty)
        await clock.pass(120)
        #expect(server.count("/api/app/logout") == 2)
    }

    @Test func `не успели сказать до перезапуска — скажем после`() async {
        server.answer("/api/app/logout", 502, [:])
        access.quit()
        await access.settle()
        let next = Access(vault: vault, carry: server.carry, later: HandClock())
        server.answer("/api/app/logout", 401, ["error": "Вход закрыт", "code": "gone"])      // закрыли и без нас
        await next.settle()
        #expect(next.account == nil && vault.owed.isEmpty && server.count("/api/app/logout") == 2)
        await next.settle()
        #expect(server.count("/api/app/logout") == 2)
    }

    @Test func `из пробы и при снятом доступе серверу сказать нечего`() async {
        access.leave()
        access.enter(.trial(base: base, key: "k", who: "maxim", name: ""))
        access.quit()
        await access.settle()
        #expect(server.asked.isEmpty && vault.owed.isEmpty)
    }

    @Test func `проба: ключ и человек, подпись со страницы`() async throws {
        access.enter(.trial(base: base, key: "k", who: "", name: ""))
        await #expect(throws: Trouble.offline) { try await access.pass(newerThan: 0) }      // никто не выбран
        access.choose(who: "maxim", name: "Максим", pass: "со страницы")
        #expect(vault.account == .trial(base: base, key: "k", who: "maxim", name: "Максим"))
        #expect(try await access.pass(newerThan: 60) == "со страницы" && server.asked.isEmpty && !access.isStale)
        server.answer("/enter", ["init": "новая", "name": "Максим"])
        #expect(try await access.pass(newerThan: 0) == "новая")
        #expect(server.asked.last?.body == ["key": "k", "who": "maxim"])
        server.answer("/enter", 403, ["error": "key"])
        do { _ = try await access.pass(newerThan: 0); Issue.record("пустили") } catch { #expect((error as? Trouble)?.isGone == true) }
    }
}
