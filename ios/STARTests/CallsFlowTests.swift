import Foundation
import Testing
@testable import STAR

/// Нам звонят.
@MainActor struct CallsIncomingTests {
    @Test func `звонок показывает система — под именем, а не под ключом`() async throws {
        let rig = CallsRig()
        rig.server("ring", ["call": "c1", "frm": "Денис", "kind": "star", "order": "17"])
        #expect(rig.wire.said("ringing") == 0)                 // ещё не показан — подтверждать нечего
        try await rig.until("подтвердили серверу") { rig.wire.said("ringing") == 1 }
        #expect(rig.system.names == ["Денис"])
        #expect(rig.host.last("ring")["peer"] == "Денис" && rig.host.last("ring")["order"] == "17")
        #expect(rig.phase == "ringing")
    }

    @Test func `тот же звонок ещё раз — второго экрана нет`() async throws {
        let rig = CallsRig()
        try await rig.ring()
        rig.drop()
        rig.ready()
        rig.server("ring", ["call": "c1", "frm": "Денис"])
        try await rig.quiet()
        #expect(rig.system.names.count == 1 && rig.host.all("ring").count == 1)
        #expect(rig.phase == "ringing")
    }

    @Test func `второй звонок во время первого экрана не трогает`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.server("ring", ["call": "c2", "frm": "Олеся"])
        try await rig.quiet()
        #expect(rig.system.names == ["Денис"] && rig.wire.said("ringing") == 1)
    }

    @Test func `ответили на системном экране`() async throws {
        let rig = CallsRig()
        try await rig.ring()
        rig.system.press(.answer)
        try await rig.until("ответ ушёл") { rig.wire.said("accept") == 1 }
        #expect(rig.phase == "answering")
        rig.server("joined", ["call": "c1", "peer": "Денис", "ice": [["urls": "turn:этот звонок"]]])
        #expect(rig.phase == "talking" && rig.host.all("talking").count == 1)
        #expect(rig.media.given == [[["urls": "turn:этот звонок"]]])
        #expect(try rig.link.log == ["mic"])
        #expect(rig.wire.said("sdp") == 0)                     // предлагает звонивший
    }

    @Test func `ответили на странице — через систему, один раз`() async throws {
        let rig = CallsRig()
        try await rig.ring()
        rig.engine.page("accept", [:])
        try await rig.until("ответ ушёл") { rig.wire.said("accept") == 1 }
        try await rig.quiet()
        #expect(rig.system.log == ["answer"] && rig.wire.said("accept") == 1)
    }

    @Test(arguments: [true, false]) func `отклонили`(onSystemScreen: Bool) async throws {
        let rig = CallsRig()
        try await rig.ring()
        onSystemScreen ? rig.system.press(.end) : rig.engine.page("reject", ["say": "Перезвоню"])
        try await rig.until("экран убран") { rig.system.shown == nil }
        #expect(rig.wire.all("reject") == [["t": "reject", "call": "c1", "say": onSystemScreen ? "" : "Перезвоню"]])
        #expect(rig.system.log == ["end"])
        #expect(rig.host.all("ended").map { $0["why"] } == ["declined"])
        #expect(rig.phase == nil)
    }

    @Test(arguments: [("no_answer", true), ("cancelled", true), ("rejected", false), ("answered", false), ("link", false)])
    func `звонок сняли: пропущенный — только тот, на который никто не ответил`(outcome: String, isMissed: Bool) async throws {
        let rig = CallsRig()
        rig.ready(["recent": [["who": "Олеся", "dir": "in", "outcome": "answered"]]])
        try await rig.ring()
        rig.server("cancel", ["call": "c1"])
        #expect(rig.host.last("ended")["why"] == "cancel")
        #expect(rig.system.log == ["ended 2"] && rig.host.missed.isEmpty)
        rig.server("recent", ["recent": [["who": "Денис", "dir": "in", "outcome": .string(outcome)],
                                         ["who": "Олеся", "dir": "in", "outcome": "answered"]]])
        #expect(rig.host.missed == (isMissed ? ["Денис"] : []))
        rig.server("recent", ["recent": [["who": "Денис", "dir": "in", "outcome": .string(outcome)]]])
        #expect(rig.host.missed.count == (isMissed ? 1 : 0))
    }

    @Test func `взяли на другом устройстве — не пропущенный`() async throws {
        let rig = CallsRig()
        rig.ready(["recent": [["who": "Денис", "dir": "in", "outcome": "no_answer", "at": 1]]])
        try await rig.ring()
        rig.server("cancel", ["call": "c1"])
        rig.server("recent", ["recent": [["who": "Денис", "dir": "in", "outcome": "no_answer", "at": 1]]])
        #expect(rig.host.missed.isEmpty)
    }

    @Test func `звонок сняли, пока связи не было: узнаём по возвращении`() async throws {
        let rig = CallsRig()
        rig.ready(["recent": []])
        try await rig.ring()
        rig.drop()
        #expect(rig.phase == "ringing")
        rig.ready(["recent": [["who": "Денис", "dir": "in", "outcome": "cancelled"]]])
        #expect(rig.phase == nil && rig.host.missed == ["Денис"])
    }

    @Test func `сняли трубку без связи — ответ уходит, когда она вернулась`() async throws {
        let rig = CallsRig()
        try await rig.ring()
        rig.drop()
        rig.system.press(.answer)
        try await rig.until("отвечаем") { rig.phase == "answering" }
        #expect(rig.wire.said("accept") == 0)
        rig.ready()
        #expect(rig.wire.said("accept") == 1)
    }

    @Test func `сервер на ответ молчит — ждём не вечно`() async throws {
        let rig = CallsRig { $0.replyWait = .milliseconds(60) }
        try await rig.ring()
        rig.system.press(.answer)
        try await rig.until("сдались") { rig.phase == nil }
        #expect(rig.host.last("ended")["why"] == "link" && rig.system.log.last == "ended 1")
    }

    @Test func `сервер забыл снять звонок — снимаем сами`() async throws {
        let rig = CallsRig { $0.ringLife = .milliseconds(60) }
        try await rig.ring()
        try await rig.until("снят") { rig.phase == nil }
        #expect(rig.system.shown == nil)
    }

    @Test func `система отказала, телефон в кармане: не подтверждаем — позовёт бот`() async throws {
        let rig = CallsRig()
        rig.system.refuses = true
        rig.host.isOnScreen = false
        rig.media.reply = true
        rig.server("ring", ["call": "c1", "frm": "Денис"])
        try await rig.quiet()
        #expect(rig.wire.order.isEmpty && rig.phase == "ringing")
        rig.server("cancel", ["call": "c1"])
        #expect(rig.phase == nil && rig.system.log.isEmpty)
    }

    @Test func `система отказала, приложение перед глазами: отклонить можно и так`() async throws {
        let rig = CallsRig()
        rig.system.refuses = true
        rig.media.reply = false
        rig.server("ring", ["call": "c1", "frm": "Денис"])
        try await rig.until("отклонён") { rig.wire.said("reject") == 1 }
        #expect(rig.phase == nil && rig.voice.log.isEmpty)
    }
}

/// Звоним мы.
@MainActor struct CallsOutgoingTests {
    @Test func `набрали, дозвонились, соединились`() async throws {
        let rig = CallsRig()
        rig.ready()
        rig.wire.sent = []
        rig.engine.page("dial", ["to": "star:1", "order": "17", "video": false])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        #expect(rig.wire.sent == [["t": "call", "to": "star:1", "order": "17", "video": false]])
        #expect(rig.system.names == ["Денис"])                  // имя, а не ключ
        #expect(rig.host.all("calling").isEmpty)
        rig.server("calling", ["call": "c1", "to": "Денис", "note": "планшет"])
        #expect(rig.host.last("calling")["note"] == "планшет" && rig.host.last("calling")["dir"] == "out")
        #expect(rig.sounds.log == ["loop ringback", "loop ringback"])
        rig.server("accepted", ["call": "c1", "by": "Денис · планшет"])
        #expect(rig.phase == "talking" && rig.host.last("talking")["peer"] == "Денис · планшет")
        #expect(rig.system.log == ["start", "connecting", "connected"])
        try await rig.until("предложение ушло") { rig.wire.said("sdp") == 1 }
        #expect(rig.wire.order == ["call", "camstate", "micstate", "sdp"])
    }

    @Test func `ключ человеку не показываем даже без имени`() async throws {
        let rig = CallsRig()
        rig.ready(["recent": [["key": "drv:7", "who": "Артём"]]])
        rig.engine.page("dial", ["to": "drv:7"])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        rig.server("failed", ["why": "offline", "peer": "Артём"])
        rig.engine.page("dial", ["to": "star:999"])
        try await rig.until("второй набор") { rig.wire.said("call") == 2 }
        #expect(Set(rig.system.names) == ["Артём", "AMBAR"])
    }

    @Test func `никого не назвали — звоним тому, кого назвал сервер`() async throws {
        let rig = CallsRig()
        rig.ready(["peer": "star:1"])
        rig.engine.page("dial", ["to": ""])
        try await rig.until("набор ушёл") { rig.wire.all("call").first?["to"] == "star:1" }
    }

    @Test(arguments: [("busy_them", "once busy", "ended 3"), ("offline", "once fail", "ended 1"), ("not_allowed", "once fail", "ended 1")])
    func `сервер отказал`(why: String, tone: String, end: String) async throws {
        let rig = CallsRig()
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        rig.server("failed", ["why": .string(why), "peer": "Денис"])
        #expect(rig.phase == nil)
        #expect(rig.host.last("failed")["why"] == .string(why) && rig.host.last("failed")["peer"] == "Денис")
        #expect(rig.host.last("failed")["keep"].isNull)
        try await rig.until("экран убран") { rig.system.shown == nil }
        #expect(rig.sounds.log.last == tone && rig.system.log.last == end)
    }

    @Test func `не взяли трубку`() async throws {
        let rig = CallsRig()
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        rig.server("calling", ["call": "c1", "to": "Денис"])
        rig.server("end", ["call": "c1", "why": "no_answer", "say": ""])
        #expect(rig.host.last("ended")["why"] == "no_answer" && rig.sounds.log.last == "once fail")
        try await rig.until("экран убран") { rig.system.shown == nil }
        #expect(rig.system.log.last == "ended 3")
        #expect(rig.host.missed.isEmpty)
    }

    @Test func `отклонили и сказали почему`() async throws {
        let rig = CallsRig()
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        rig.server("calling", ["call": "c1", "to": "Денис"])
        rig.server("end", ["call": "c1", "why": "rejected", "say": "Перезвоню"])
        #expect(rig.host.last("ended")["say"] == "Перезвоню")
    }

    @Test func `микрофон запрещён — не звоним, говорим почему`() async throws {
        let rig = CallsRig()
        rig.media.micAllowed = false
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("сказали странице") { rig.host.all("nomic").count == 1 }
        #expect(rig.phase == nil && rig.wire.sent.isEmpty && rig.system.log.isEmpty && rig.host.took == 0)
    }

    @Test func `камера запрещена — звонок становится голосовым`() async throws {
        let rig = CallsRig()
        rig.media.camAllowed = false
        rig.engine.page("dial", ["to": "star:1", "video": true])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        #expect(rig.wire.first("call")["video"] == false && rig.host.all("novideo").count == 1)
        #expect(rig.voice.log.first == "begin" && !rig.media.lens.isOn)
    }

    @Test func `видеозвонок: своя камера горит, пока у собеседника звонит`() async throws {
        let rig = CallsRig()
        rig.engine.page("dial", ["to": "star:1", "video": true])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 && rig.media.lens.isOn }
        #expect(rig.voice.log.first == "begin video")
        rig.server("calling", ["call": "c1", "to": "Денис"])
        rig.server("accepted", ["call": "c1", "by": "Денис"])
        #expect(try rig.link.log == ["mic", "camera"])
        #expect(rig.wire.all("camstate").last?["on"] == true)
        rig.server("end", ["call": "c1", "why": "hangup", "say": ""])
        #expect(!rig.media.lens.isOn)
    }

    @Test func `набор во время разговора разговору не мешает`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.quiet()
        #expect(rig.host.last("failed") == ["why": "busy", "peer": "", "keep": true])
        #expect(rig.phase == "talking" && rig.wire.said("call") == 0)
        // И отказ сервера, пока говорим, — новость, а не конец разговора.
        rig.server("failed", ["why": "forbidden", "peer": "Денис"])
        #expect(rig.phase == "talking" && rig.host.last("failed") == ["why": "forbidden", "peer": "Денис", "keep": true])
    }

    @Test func `передумали раньше, чем сервер ответил: тот звонок гасим, новый набор ждёт`() async throws {
        let rig = CallsRig()
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        rig.engine.page("hangup", [:])
        #expect(rig.phase == nil && rig.wire.said("bye") == 0)
        rig.engine.page("dial", ["to": "star:2"])
        try await rig.until("набираем снова") { rig.phase == "dialing" }
        try await rig.quiet()
        #expect(rig.wire.said("call") == 1)
        rig.server("calling", ["call": "c1", "to": "Денис"])
        #expect(rig.wire.order.suffix(2) == ["bye", "call"])
        #expect(rig.wire.first("bye")["call"] == "c1" && rig.wire.all("call")[1]["to"] == "star:2")
        #expect(rig.host.all("calling").isEmpty)
        rig.server("calling", ["call": "c2", "to": "Олеся"])
        #expect(rig.phase == "calling")
    }

    @Test func `связи нет — ждём её и набираем`() async throws {
        let rig = CallsRig()
        rig.wire.isUp = false
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.quiet()
        #expect(rig.phase == "dialing" && rig.wire.sent.isEmpty)
        rig.ready()
        #expect(rig.wire.said("call") == 1)
    }

    @Test func `связи нет и не будет — говорим`() async throws {
        let rig = CallsRig { $0.wireWait = .milliseconds(60) }
        rig.wire.isUp = false
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("сказали") { rig.host.last("failed")["why"] == "link" }
        #expect(rig.phase == nil)
    }

    @Test func `позвонили друг другу разом: наш не прошёл — показываем встречный`() async throws {
        let rig = CallsRig()
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        rig.server("ring", ["call": "c2", "frm": "Денис"])
        #expect(rig.phase == "dialing")
        rig.server("failed", ["why": "busy_them", "peer": "Денис"])
        try await rig.until("показан встречный") { rig.wire.said("ringing") == 1 }
        #expect(rig.phase == "ringing" && rig.host.last("ring")["id"] == "c2")
    }

    @Test func `наш прошёл — встречный забыт`() async throws {
        let rig = CallsRig()
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        rig.server("ring", ["call": "c2", "frm": "Денис"])
        rig.server("calling", ["call": "c1", "to": "Денис"])
        rig.server("end", ["call": "c1", "why": "no_answer"])
        // И следующему набору его не припомнят.
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("второй набор") { rig.wire.said("call") == 2 }
        rig.server("failed", ["why": "offline"])
        try await rig.quiet()
        #expect(rig.phase == nil && rig.host.all("ring").isEmpty)
    }

    @Test func `набор ушёл, и связь пропала: ответа уже не будет`() async throws {
        let rig = CallsRig()
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        rig.drop()
        #expect(rig.phase == nil && rig.host.last("failed")["why"] == "link")
    }

    @Test func `сервер на набор молчит — ждём не вечно`() async throws {
        let rig = CallsRig { $0.replyWait = .milliseconds(60) }
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("сказали") { rig.host.last("failed")["why"] == "link" }
        #expect(rig.phase == nil)
    }

    @Test func `система набрать не дала — звоним без неё`() async throws {
        let rig = CallsRig()
        rig.system.refuses = true
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        #expect(rig.voice.log == ["begin", "own on"])
        rig.engine.page("hangup", [:])
        try await rig.until("звук вернули") { rig.host.gave == 1 }
        #expect(!rig.voice.isOn)
    }

    @Test(arguments: [true, false]) func `положили трубку`(onSystemScreen: Bool) async throws {
        let rig = CallsRig()
        try await rig.called()
        onSystemScreen ? rig.system.press(.end) : rig.engine.page("hangup", [:])
        try await rig.until("экран убран") { rig.system.shown == nil && rig.phase == nil }
        #expect(rig.wire.said("bye") == 1 && rig.host.all("ended").map { $0["why"] } == ["hangup"])
        #expect(rig.system.log.filter { $0 == "end" }.count == 1)
        #expect(try rig.link.isClosed)
        #expect(rig.sounds.log.last == "once bye")
    }

    @Test func `положил трубку собеседник`() async throws {
        let rig = CallsRig()
        try await rig.called()
        rig.server("end", ["call": "c1", "why": "hangup", "say": ""])
        #expect(rig.phase == nil && rig.wire.said("bye") == 0)
        try await rig.until("экран убран") { rig.system.shown == nil }
        #expect(rig.system.log.last == "ended 2" && rig.sounds.log.last == "once bye")
    }

    @Test func `конец чужого звонка наш не трогает`() async throws {
        let rig = CallsRig()
        try await rig.called()
        for t in ["end", "cancel", "joined", "accepted"] { rig.server(t, ["call": "другой"]) }
        rig.server("sdp", ["call": "другой", "data": CallsRig.sdp("answer", "чужой")])
        try await rig.quiet()
        #expect(rig.phase == "talking")
        #expect(try rig.link.theirs == nil)
    }

    @Test func `скрытый режим: трубку кладём, со связи уходим`() async throws {
        let rig = CallsRig()
        rig.engine.page("connect", ["as": "Денис"])
        #expect(rig.host.isEngaged)
        try await rig.answered()
        rig.engine.page("close", [:])
        #expect(rig.phase == nil && !rig.host.isEngaged && rig.wire.said("bye") == 1)
    }

    @Test func `система перезапустилась и забыла звонок`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.system.screen?.reset()
        #expect(rig.phase == nil && rig.wire.said("bye") == 1)
        try await rig.until("звук вернули") { rig.host.gave == 1 }
        #expect(!rig.voice.isOn)
    }
}
