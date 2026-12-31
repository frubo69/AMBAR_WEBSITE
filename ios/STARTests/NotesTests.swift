import AVFoundation
import Foundation
import Testing
import UserNotifications
@testable import STAR

/// Лента сервера: что ответит и о чём спросили.
final class FakeFeed {
    var asked: [JSON] = [], did: [JSON] = [], noted: [JSON] = [], seen = ""
    var answer: JSON = ["cursor": 10, "unread": 0, "items": [], "clear": []], isDown = false, isHeld = false, isRefused = false

    func news(after place: JSON) async throws -> JSON {
        asked.append(place)
        while isHeld { await Task.yield() }
        if isDown { throw Trouble.offline }
        return answer
    }

    func act(_ action: JSON) async throws {
        did.append(action)
        if isDown { throw Trouble.offline }
        if isRefused { throw Trouble.refused(status: 404, code: "", text: "") }
    }
}

struct NotesTests {
    let centre = StandCentre(), memory = freshMemory(), server = FakeFeed(), clock = HandClock(), notes: Notes

    init() {
        notes = Notes(.init(centre: centre, feed: server.news(after:), act: server.act,
                            noted: { [server] in server.noted.append($0) }, memory: memory, later: clock))
        notes.isSeen = { [server] in $0 == server.seen }
        notes.start()
    }

    private func item(_ id: Int, _ room: String, group: Bool = false) -> JSON {
        ["id": .number(Double(id)), "room": .string(room), "title": .string("Чат \(room)"), "who": "Олеся", "text": .string("текст \(id)"), "at": 1, "group": .bool(group)]
    }

    @Test func `первый раз — только место, дальше — от него`() async {
        await notes.refresh()
        #expect(server.asked == [nil] && server.noted == [10] && centre.shown.isEmpty)
        server.answer = ["cursor": 12, "unread": 2, "items": [item(11, "а"), item(12, "б", group: true)], "clear": []]
        await notes.refresh()
        #expect(server.asked.last == 10 && server.noted.last == 12 && centre.count == 2)
        #expect(centre.shown == [
            Notice(id: "m.а.11", title: "Чат а", body: "текст 11", thread: "а", canReply: true, hasSound: false),
            Notice(id: "m.б.12", title: "Чат б", subtitle: "Олеся", body: "текст 12", thread: "б", canReply: true, hasSound: true),
        ])
    }

    @Test func `место переживает перезапуск, а с выходом забывается`() async {
        await notes.refresh()
        #expect(memory.integer(forKey: "лента") == 10)
        notes.forget()
        notes.start()
        await notes.refresh()
        #expect(server.asked.last == .null)
    }

    @Test func `чат перед глазами не тревожит`() async {
        server.seen = "а"
        server.answer = ["cursor": 12, "unread": 1, "items": [item(11, "а"), item(12, "б")], "clear": []]
        await notes.refresh()
        #expect(centre.shown.map(\.thread) == ["б"] && server.noted == [12])
    }

    @Test func `прочитанное снимаем`() async {
        server.answer = ["cursor": 12, "unread": 2, "items": [item(11, "а"), item(12, "б")], "clear": []]
        await notes.refresh()
        server.answer = ["cursor": 12, "unread": 1, "items": [], "clear": ["а"]]
        notes.team(unread: 1, rings: false)                                 // стало меньше — прочитали в другом месте
        await settle()
        #expect(centre.shown.map(\.thread) == ["б"] && centre.count == 1)
        let before = server.asked.count
        notes.team(unread: 1, rings: false)
        await settle()
        #expect(server.asked.count == before)
        notes.opened("б")
        await settle()
        #expect(centre.shown.isEmpty)
    }

    @Test func `запрещены — серверу не врём ни сразу, ни потом`() async {
        centre.isPermitted = false
        server.answer = ["cursor": 11, "unread": 1, "items": [item(11, "а")], "clear": []]
        await notes.refresh()
        server.answer = ["cursor": 11, "unread": 1, "items": [], "clear": []]
        await notes.refresh()
        #expect(centre.shown.isEmpty && server.noted.isEmpty)
    }

    @Test func `пришло ещё, пока спрашивали, — спросим снова, но по одному`() async {
        server.isHeld = true
        notes.team(unread: 1, rings: true)
        await settle()
        notes.team(unread: 2, rings: true)
        notes.team(unread: 3, rings: true)
        await settle()
        #expect(server.asked.count == 1)
        server.isHeld = false
        await settle()
        #expect(server.asked.count == 2)
    }

    @Test func `кто ждёт новое, дождётся и чужого запроса`() async {
        server.isHeld = true
        notes.news()
        await settle()
        var isDone = false
        Task {
            await notes.refresh()
            isDone = true
        }
        await settle()
        #expect(!isDone)
        server.isHeld = false
        await settle()
        #expect(isDone && server.asked.count == 2)
    }

    @Test func `скрытый режим посреди ответа`() async {
        server.answer = ["cursor": 11, "unread": 1, "items": [item(11, "а")], "clear": []]
        server.isHeld = true
        notes.news()
        await settle()
        notes.hush()
        server.isHeld = false
        await settle()
        #expect(centre.shown.isEmpty && server.noted.isEmpty && centre.count == 0)
        notes.team(unread: 5, rings: true)
        notes.missed("1", from: "Артём")
        notes.farewell()
        await settle()
        #expect(server.asked.count == 1 && centre.shown.isEmpty && centre.count == 0)
    }

    @Test func `нет связи — место не теряем`() async {
        await notes.refresh()
        server.isDown = true
        await notes.refresh()
        server.isDown = false
        await notes.refresh()
        #expect(server.asked == [nil, 10, 10] && server.noted.count == 2)
    }

    private func reply(_ text: String) async {
        let done = Task { await centre.onReply(Reply(notice: "m.а.11", room: "а", title: "Олеся", text: text)) }
        await settle()
        await clock.pass(10)
        await done.value
    }

    @Test func `ответ из уведомления: отправили и прочитали`() async {
        await reply("  да\n")
        #expect(server.did.map { $0["op"] } == ["send", "read"] && server.did.allSatisfy { $0["room"] == "а" })
        #expect(server.did[0]["text"] == "да" && server.did[1]["id"] == 11 && centre.shown.isEmpty)
        await reply(" \n")
        #expect(server.did.count == 2)
    }

    @Test func `ответ не ушёл: три попытки под одним номером, потом говорим`() async {
        server.isDown = true
        await reply("нет")
        #expect(server.did.count == 3 && Set(server.did.map { $0["nonce"].string }).count == 1)
        #expect(centre.shown.map(\.title) == ["Не отправлено"] && centre.shown[0].body == "нет" && centre.shown[0].subtitle == "Олеся" && centre.shown[0].thread == "а")
        server.isDown = false
        server.isRefused = true                                             // сервер отказал — повторять незачем
        await reply("нельзя")
        #expect(server.did.count == 4 && centre.shown.count == 2)
    }

    @Test func `ответ ушёл со второй попытки`() async {
        server.isDown = true
        let done = Task { await centre.onReply(Reply(notice: "m.а.11", room: "а", title: "Олеся", text: "да")) }
        await settle()
        server.isDown = false
        await clock.pass(1)
        await done.value
        #expect(server.did.map { $0["op"] } == ["send", "send", "read"] && server.did[0]["nonce"] == server.did[1]["nonce"] && centre.shown.isEmpty)
    }

    @Test func `скрытый режим и сразу обратно, пока сервер молчал`() async {
        server.isHeld = true
        notes.news()
        await settle()
        notes.hush()
        notes.start()
        notes.news()
        server.isHeld = false
        await settle()
        #expect(server.asked.count == 2 && server.noted == [10])
    }

    @Test func `пропущенный и последнее слово`() async {
        notes.missed("c1", from: "Артём")
        await settle()
        #expect(centre.shown == [Notice(id: "miss.c1", title: "Артём", body: "Пропущенный звонок", thread: "звонки")])
        notes.returned()
        await settle()
        #expect(centre.shown.isEmpty)
        notes.farewell()
        #expect(centre.shown.map(\.title) == ["Звонки и сообщения выключены"])
    }

    @Test func `как это увидит телефон`() {
        let request = SystemCentre.request(Notice(id: "m.а.1", title: "Чат", subtitle: "Олеся", body: "текст", thread: "а", canReply: true, hasSound: false))
        #expect(request.identifier == "m.а.1" && request.trigger == nil)
        #expect(request.content.title == "Чат" && request.content.subtitle == "Олеся" && request.content.body == "текст")
        #expect(request.content.threadIdentifier == "а" && request.content.categoryIdentifier == "чат" && request.content.sound == nil)
        let call = SystemCentre.request(Notice(id: "miss.1", title: "Артём")).content
        #expect(call.categoryIdentifier.isEmpty && call.sound == .default)
    }

    @Test func `тишина — настоящий звуковой файл`() throws {
        let player = try AVAudioPlayer(data: SilentTrack.track)
        #expect(player.duration == 20 && player.numberOfChannels == 1)
    }
}
