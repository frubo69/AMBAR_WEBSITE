import Foundation
import Testing
@testable import STAR

/// Соединение с сервером умерло посреди разговора: вышли из дома, вайфай сменился сотовой.
@MainActor struct CallsReturnTests {
    @Test func `обрыв связи с сервером трубку не кладёт`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        try await rig.connected()
        rig.drop()
        try await rig.quiet()
        #expect(rig.phase == "talking")
        #expect(try !rig.link.isClosed)
        #expect(rig.host.all("offline").count == 1)
        #expect(rig.host.all("ended").isEmpty)
    }

    @Test func `вернулась — первым делом просим разговор назад`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        try await rig.connected()
        rig.drop()
        rig.wire.sent = []
        rig.ready(["ice": [["urls": "turn:новый"]]])
        #expect(rig.wire.order == ["back"])
        #expect(rig.wire.sent.first?["call"] == "c1")
        #expect(try rig.link.passes.last == [["urls": "turn:новый"]])
    }

    @Test func `вернулись — разговор идёт, срок снят, камера и микрофон сказаны заново`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        try await rig.connected()
        rig.engine.page("mute", ["on": true])
        rig.drop()
        rig.ready()
        rig.wire.sent = []
        rig.server("back", ["call": "c1"])
        #expect(rig.wire.all("camstate").map { $0["on"] } == [false])
        #expect(rig.wire.all("micstate").map { $0["on"] } == [false])
        try await rig.quiet(.milliseconds(600))
        #expect(rig.phase == "talking")
    }

    @Test func `связь с собеседником цела — ничего не пересобираем`() async throws {
        let rig = CallsRig()
        try await rig.called()
        try await rig.connected()
        rig.drop()
        rig.ready()
        rig.wire.sent = []
        rig.server("back", ["call": "c1"])
        try await rig.quiet()
        #expect(rig.wire.said("sdp") == 0)
    }

    @Test(arguments: [true, false]) func `не соединены — пересобирает вернувшийся, кто бы ни звонил`(isCaller: Bool) async throws {
        let rig = CallsRig()
        try await isCaller ? rig.called() : rig.answered()
        try await rig.connected()
        let link = try rig.link
        link.become(.disconnected)
        rig.drop()
        rig.ready()
        rig.wire.sent = []
        rig.server("back", ["call": "c1"])
        try await rig.until("предложение с пересборкой") { rig.wire.said("sdp") == 1 }
        #expect(rig.wire.first("sdp")["data"]["type"] == "offer")
        #expect(rig.wire.first("sdp")["data"]["sdp"].string?.hasSuffix("заново") == true)
    }

    @Test func `без связи с сервером не предлагаем: пересборка ждёт возвращения`() async throws {
        let rig = CallsRig { $0.iceRestart = .milliseconds(20) }
        try await rig.called()
        try await rig.connected()
        let link = try rig.link
        rig.drop()
        link.become(.disconnected)
        try await rig.quiet(.milliseconds(80))
        link.become(.failed)
        try await rig.quiet()
        #expect(link.isStable)
    }

    @Test func `на предложение не ответили до обрыва — делаем одно свежее`() async throws {
        let rig = CallsRig()
        try await rig.called()
        try rig.link.become(.connected)
        rig.drop()
        rig.ready()
        rig.wire.sent = []
        rig.server("back", ["call": "c1"])
        try await rig.until("предложение") { rig.wire.said("sdp") == 1 }
        #expect(rig.wire.first("sdp")["data"]["sdp"] == "наше 2")
    }

    @Test func `кандидаты повторяем: последние шестьдесят четыре, по порядку`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        try await rig.connected()
        let link = try rig.link
        for i in 0..<60 { link.onCandidate?(["candidate": .string("до \(i)")]) }
        rig.drop()
        for i in 0..<10 { link.onCandidate?(["candidate": .string("после \(i)")]) }
        rig.ready()
        rig.wire.sent = []
        rig.server("back", ["call": "c1"])
        let names = rig.wire.all("ice").compactMap { $0["data"]["candidate"].string }
        #expect(names.count == 64)
        #expect(names.first == "до 6" && names.last == "после 9")
    }

    @Test func `пересборка забывает прежних кандидатов`() async throws {
        let rig = CallsRig()
        try await rig.called()
        try await rig.connected()
        let link = try rig.link
        link.onCandidate?(["candidate": "старый"])
        link.become(.failed)
        try await rig.until("пересборка") { rig.wire.said("sdp") == 2 }
        link.onCandidate?(["candidate": "новый"])
        rig.drop()
        rig.ready()
        rig.wire.sent = []
        rig.server("back", ["call": "c1"])
        #expect(rig.wire.all("ice").map { $0["data"]["candidate"] } == ["новый"])
    }

    @Test func `не вернулась — кладём трубку`() async throws {
        let rig = CallsRig { $0.talkWithoutWire = .milliseconds(100) }
        try await rig.answered()
        rig.drop()
        try await rig.until("отбой") { rig.phase == nil }
        #expect(rig.host.last("ended")["why"] == "link")
    }

    @Test func `обрыв за обрывом срока не продлевает`() async throws {
        let rig = CallsRig { $0.talkWithoutWire = .milliseconds(200) }
        try await rig.answered()
        let start = ContinuousClock.now
        rig.drop()
        for _ in 0..<6 {
            try await rig.quiet(.milliseconds(50))
            guard rig.phase == "talking" else { break }
            rig.ready()
            rig.drop()
        }
        try await rig.until("отбой") { rig.phase == nil }
        #expect(ContinuousClock.now - start < .milliseconds(400))
    }

    @Test func `вернулись и пропали снова — срок считается заново`() async throws {
        let rig = CallsRig { $0.talkWithoutWire = .milliseconds(200) }
        try await rig.answered()
        for _ in 0..<3 {
            rig.drop()
            try await rig.quiet(.milliseconds(120))
            rig.ready()
            rig.server("back", ["call": "c1"])
        }
        #expect(rig.phase == "talking")
    }

    @Test func `разговора на сервере уже нет — обычный конец`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.drop()
        rig.ready()
        rig.server("end", ["call": "c1", "why": "link", "say": ""])
        #expect(rig.phase == nil)
        #expect(rig.host.last("ended")["why"] == "link")
    }

    @Test func `чужое «back» ничего не меняет`() async throws {
        let rig = CallsRig { $0.talkWithoutWire = .milliseconds(100) }
        try await rig.answered()
        rig.drop()
        rig.ready()
        rig.server("back", ["call": "другой"])
        try await rig.until("отбой по сроку") { rig.phase == nil }
    }

    @Test func `предложение пришло снова — отвечаем тем же ответом, не договариваясь заново`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        try await rig.connected()
        let answer = rig.wire.first("sdp")["data"]
        rig.drop()
        rig.ready()
        rig.server("back", ["call": "c1"])
        rig.wire.sent = []
        rig.server("sdp", ["call": "c1", "data": CallsRig.sdp("offer", "предложение")])
        try await rig.until("ответ повторён") { rig.wire.said("sdp") == 1 }
        #expect(rig.wire.first("sdp")["data"] == answer)
        #expect(try rig.link.log.filter { $0 == "remote предложение" }.count == 1)
    }

    @Test func `пока нас не было, предложил звонивший: своё откатываем, его принимаем`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        try await rig.connected()
        let link = try rig.link
        rig.drop()
        link.become(.failed)
        rig.ready()
        rig.server("back", ["call": "c1"])
        try await rig.until("своё предложение") { !link.isStable }
        rig.server("sdp", ["call": "c1", "data": CallsRig.sdp("offer", "его новое")])
        try await rig.until("ответ") { link.isStable && link.theirs?.text == "его новое" }
        #expect(link.log.contains("rollback"))
        #expect(rig.wire.all("sdp").last?["data"]["type"] == "answer")
    }

    @Test func `пока нас не было, предложил ответивший: звонивший стоит на своём`() async throws {
        let rig = CallsRig()
        try await rig.called()
        try await rig.connected()
        let link = try rig.link
        link.become(.failed)
        try await rig.until("пересборка") { rig.wire.said("sdp") == 2 }
        rig.drop()
        rig.ready()
        rig.server("back", ["call": "c1"])
        rig.server("sdp", ["call": "c1", "data": CallsRig.sdp("offer", "его камера")])
        try await rig.until("свежее предложение") { rig.wire.said("sdp") == 3 }
        try await rig.quiet()
        #expect(!link.log.contains("remote его камера") && !link.log.contains("rollback"))
        rig.server("sdp", ["call": "c1", "data": CallsRig.sdp("answer", "его ответ")])
        try await rig.until("договорились") { link.isStable && link.theirs?.text == "его ответ" }
    }

    @Test func `лишний ответ ничего не ломает`() async throws {
        let rig = CallsRig()
        try await rig.called()
        try await rig.connected()
        rig.server("sdp", ["call": "c1", "data": CallsRig.sdp("answer", "второй")])
        try await rig.quiet()
        #expect(try rig.link.theirs?.text == "ответ")
        #expect(rig.wire.all("diag").allSatisfy { $0["text"].string?.contains("переговоры") != true })
    }

    @Test func `камеру включили без связи — предложим, вернувшись`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        try await rig.connected()
        let link = try rig.link
        rig.drop()
        link.hasUnsettledCamera = true
        rig.engine.page("camera", ["on": true])
        try await rig.until("камера горит") { rig.media.lens.isLive && link.log.contains("camera") }
        try await rig.quiet()
        #expect(link.isStable)
        rig.ready()
        rig.wire.sent = []
        rig.server("back", ["call": "c1"])
        try await rig.until("предложение") { rig.wire.said("sdp") == 1 }
        #expect(rig.wire.all("camstate").map { $0["on"] } == [true])
        #expect(rig.wire.first("sdp")["data"]["sdp"].string?.hasSuffix("заново") == false)
    }

    @Test func `трубку положили без связи — отбой уходит первым, как только она вернулась`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.drop()
        rig.engine.page("hangup", [:])
        #expect(rig.phase == nil)
        rig.wire.sent = []
        rig.ready()
        #expect(rig.wire.order == ["bye"] && rig.wire.sent.first?["call"] == "c1")
        rig.drop()
        rig.wire.sent = []
        rig.ready()
        #expect(rig.wire.order.isEmpty)
    }

    @Test func `сервер отбой услышал — повторять незачем`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.engine.page("hangup", [:])
        #expect(rig.wire.said("bye") == 1)
        rig.server("recent", ["recent": []])
        rig.drop()
        rig.ready()
        #expect(rig.wire.said("bye") == 1)
    }

    @Test func `отбой ушёл в уже мёртвое соединение — повторяем`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.engine.page("hangup", [:])
        rig.drop()
        rig.ready()
        #expect(rig.wire.said("bye") == 2)
    }

    @Test func `отклонили без связи: сервер узнаёт, а звонок второй раз не звонит`() async throws {
        let rig = CallsRig()
        try await rig.ring()
        rig.drop()
        rig.engine.page("reject", ["say": "перезвоню"])
        rig.wire.sent = []
        rig.ready()
        rig.server("ring", ["call": "c1", "frm": "Денис"])
        #expect(rig.wire.sent == [["t": "reject", "call": "c1", "say": "перезвоню"]])
        #expect(rig.phase == nil)
    }

    @Test func `«снял трубку» дошло, а «соединяю» пропало — забираем разговор`() async throws {
        let rig = CallsRig()
        try await rig.ring()
        rig.system.press(.answer)
        try await rig.until("ответ ушёл") { rig.wire.said("accept") == 1 }
        rig.drop()
        rig.wire.sent = []
        rig.ready()
        #expect(rig.wire.order == ["accept"])
        rig.server("cancel", ["call": "c1"])
        #expect(rig.wire.order == ["accept", "back"])
        #expect(rig.phase == "answering")
        rig.server("back", ["call": "c1"])
        #expect(rig.phase == "talking")
        #expect(rig.media.links.count == 1)
    }

    @Test func `а если его и правда сняли — звонок кончается`() async throws {
        let rig = CallsRig()
        try await rig.ring()
        rig.system.press(.answer)
        try await rig.until("ответ ушёл") { rig.wire.said("accept") == 1 }
        rig.drop()
        rig.ready()
        rig.server("cancel", ["call": "c1"])
        rig.server("end", ["call": "c1", "why": "link", "say": ""])
        #expect(rig.phase == nil)
    }

    @Test func `набор и вызов обрыв кончает, как и прежде`() async throws {
        let rig = CallsRig()
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        rig.server("calling", ["call": "c1", "to": "Денис"])
        rig.drop()
        #expect(rig.phase == nil)
        #expect(rig.host.last("ended")["why"] == "link")
    }
}
