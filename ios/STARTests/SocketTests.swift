import Foundation
import Testing
@testable import STAR

final class FakeLine: Line {
    private(set) var sent: [JSON] = []
    private(set) var pings: [(Bool) -> Void] = []
    private(set) var isClosed = false
    private var onText: (String) -> Void = { _ in }, onClose: (Int) -> Void = { _ in }

    func open(onText: @escaping (String) -> Void, onClose: @escaping (Int) -> Void) { (self.onText, self.onClose) = (onText, onClose) }
    func send(_ text: String) { sent.append((try? JSON(parsing: text)) ?? .null) }
    func ping(_ pong: @escaping @MainActor (Bool) -> Void) { pings.append(pong) }
    func close() { isClosed = true }

    func says(_ message: JSON) { onText(message.text) }
    func breaks(_ code: Int = 0) { onClose(code) }
}

/// Что соединение сделало снаружи.
final class Wires {
    var lines: [FakeLine] = [], passes: [TimeInterval] = [], heard: [String] = [], downs = 0, gone = 0
    var refusal: (any Error)?

    func pass(newerThan age: TimeInterval) async throws -> String {
        passes.append(age)
        if let refusal { throw refusal }
        return "подпись \(passes.count)"
    }

    func line(_ url: URL) -> any Line {
        lines.append(FakeLine())
        return lines[lines.count - 1]
    }
}

struct SocketTests {
    let clock = HandClock(), net = Wires(), socket: Socket

    init() {
        socket = Socket(.init(url: { URL(string: "ws://127.0.0.1:1/api/call/ws") }, pass: net.pass(newerThan:), get: { _ in .null },
                              line: net.line, later: clock, version: "1.0", width: 440))
        socket.onMessage = { [net] t, _ in net.heard.append(t) }
        socket.onDown = { [net] in net.downs += 1 }
        socket.onGone = { [net] in net.gone += 1 }
    }

    private func up() async {
        socket.start(as: "Имя")
        await settle()
        net.lines[net.lines.count - 1].says(["t": "ready"])
    }

    @Test func `здороваемся, как ждёт сервер`() async {
        socket.here = true
        socket.start(as: "Имя")
        await settle()
        #expect(net.lines[0].sent == [["t": "auth", "tma": "подпись 1", "as": "Имя", "env":
            ["app": "ios", "ver": "1.0", "tg": "ios", "w": 440, "touch": true, "native": 1, "here": true]]])
        #expect(!socket.isUp)
        socket.send("call", ["to": "кто-то"])                              // пока не узнали — не отправляем
        #expect(net.lines[0].sent.count == 1)
        net.lines[0].says(["t": "ready"])
        net.lines[0].says(["t": "roster", "roster": []])
        #expect(socket.isUp && net.heard == ["ready", "roster"])
        socket.send("call", ["to": "кто-то"])
        #expect(net.lines[0].sent.last == ["t": "call", "to": "кто-то"])
    }

    @Test func `ушли с экрана, пока здоровались, — сервер узнает`() async {
        socket.here = true
        socket.start(as: "")
        await settle()
        socket.here = false
        net.lines[0].says(["t": "ready"])
        #expect(net.lines[0].sent.last == ["t": "here", "on": false])
        socket.here = true
        #expect(net.lines[0].sent.last == ["t": "here", "on": true])
        socket.here = true
        #expect(net.lines[0].sent.count == 3)
    }

    @Test func `паузы растут до тридцати секунд и начинаются заново`() async {
        socket.start(as: "")
        await settle()
        for (n, pause) in [1.0, 2, 4, 8, 16, 30, 30].enumerated() {
            net.lines[n].breaks()
            #expect(socket.phase == .waiting && net.downs == n + 1)
            await clock.pass(pause - 0.1)
            #expect(net.lines.count == n + 1)
            await clock.pass(0.2)
            #expect(net.lines.count == n + 2)
        }
        net.lines[7].says(["t": "ready"])
        net.lines[7].breaks()
        await clock.pass(1.1)
        #expect(net.lines.count == 9)
    }

    @Test func `появилась сеть — не ждём`() async {
        socket.start(as: "")
        await settle()
        for (n, pause) in [1.0, 2, 4, 8, 16].enumerated() {
            net.lines[n].breaks()
            await clock.pass(pause + 0.1)
        }
        net.lines[5].breaks()
        socket.hurry()
        await settle()
        #expect(net.lines.count == 7)
        socket.hurry()                                                      // уже идёт — второй раз не начинаем
        await settle()
        #expect(net.lines.count == 7)
    }

    @Test func `молчит вместо «готово» — пробуем заново`() async {
        socket.start(as: "")
        await settle()
        await clock.pass(10.1)
        #expect(net.lines[0].isClosed && net.downs == 1)
        net.lines[0].says(["t": "ready"])                                       // опоздал: эта попытка уже не наша
        #expect(!socket.isUp && net.heard.isEmpty)
    }

    @Test func `пинг: ответил — живём, молчит — обрыв`() async {
        await up()
        await clock.pass(20.1)
        #expect(net.lines[0].pings.count == 1)
        net.lines[0].pings[0](true)
        await clock.pass(19)
        #expect(socket.isUp && net.lines[0].pings.count == 1)
        await clock.pass(1.2)
        #expect(net.lines[0].pings.count == 2)
        await clock.pass(10.1)
        #expect(!socket.isUp && net.lines[0].isClosed && net.downs == 1)
    }

    @Test func `вернулись на экран — проверяем связь сразу`() async {
        await up()
        socket.check()
        #expect(net.lines[0].pings.count == 1)
        net.lines[0].pings[0](false)
        #expect(socket.phase == .waiting)
    }

    @Test func `подпись состарилась — берём новую и сразу обратно`() async {
        await up()
        net.lines[0].says(["t": "denied"])
        #expect(net.heard == ["ready"] && net.downs == 1)                           // отказ — дело соединения, звонкам о нём знать незачем
        await clock.pass(0)
        #expect(net.passes == [Socket.passLife, 0] && net.lines.count == 2)
        net.lines[1].breaks(4403)                                               // и новую не взяли: не долбим
        await clock.pass(0.5)
        #expect(net.lines.count == 2)
        await clock.pass(2)
        #expect(net.lines.count == 3 && net.passes.last == 0)
    }

    @Test func `доступ закрыт`() async {
        await up()
        net.refusal = Trouble.refused(status: 401, code: "gone", text: "")
        net.lines[0].breaks(4403)
        await clock.pass(0)
        #expect(net.gone == 1 && socket.phase == .off)
        await clock.pass(100)
        #expect(net.lines.count == 1)
    }

    @Test func `сервер не отвечает на подпись — просто ждём`() async {
        net.refusal = Trouble.offline
        socket.start(as: "")
        await settle()
        #expect(socket.phase == .waiting && net.downs == 1 && net.gone == 0)
        net.refusal = nil
        await clock.pass(1.1)
        #expect(net.lines.count == 1)
    }

    @Test func `закрыли — тишина; открыли — заново`() async {
        await up()
        socket.stop()
        #expect(net.lines[0].isClosed && socket.phase == .off)
        net.lines[0].says(["t": "ring"])
        net.lines[0].breaks()
        await clock.pass(100)
        #expect(net.heard == ["ready"] && net.lines.count == 1 && net.downs == 0)
        socket.start(as: "Имя")
        await settle()
        #expect(net.lines.count == 2)
        socket.start(as: "Имя")                                             // страница перезагрузилась и просит связь снова
        await settle()
        #expect(net.lines.count == 2)
    }

    @Test func `закрыли в ответ на обрыв — не поднимается`() async {
        await up()
        socket.onDown = { [socket] in socket.stop() }
        net.lines[0].breaks()
        await clock.pass(100)
        #expect(socket.phase == .off && net.lines.count == 1)
    }
}
