import Foundation
import Testing
@testable import STAR

/// Звук звонка включает и выключает система. Когда она молчит — мы; на отбое он выключен при любом раскладе.
@MainActor struct CallsSoundTests {
    @Test func `система включила вовремя — сами не трогаем`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        try await rig.quiet(.milliseconds(160))
        #expect(rig.voice.log == ["begin", "system on"])
        #expect(rig.sounds.isOn)
    }

    @Test func `промолчала — включаем сами`() async throws {
        let rig = CallsRig()
        rig.system.isDeaf = true
        try await rig.answered()
        #expect(rig.voice.log == ["begin"] && !rig.sounds.isOn)
        try await rig.until("звук включён") { rig.voice.isOn }
        #expect(rig.voice.log == ["begin", "own on"])
        #expect(rig.sounds.isOn)
        #expect(rig.wire.all("diag").contains { $0["text"] == "ios: звук включили сами" })
        try await rig.quiet(.milliseconds(160))
        #expect(rig.voice.log.count == 2)
    }

    @Test func `опоздала — второй раз ничего не ломает, выключается один раз`() async throws {
        let rig = CallsRig()
        rig.system.isDeaf = true
        try await rig.answered()
        try await rig.until("звук включён") { rig.voice.isOn }
        rig.system.sound(true)
        #expect(rig.voice.log == ["begin", "own on", "system on"])
        rig.system.isDeaf = false
        rig.system.press(.end)
        try await rig.until("звук вернули") { rig.host.gave == 1 }
        #expect(!rig.voice.isOn && !rig.sounds.isOn)
        #expect(rig.voice.log == ["begin", "own on", "system on", "system off", "end"])
    }

    @Test func `звук не включился — об этом знает и сервер`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.voice.onTrouble?("звук не включился: 561145187")
        #expect(rig.wire.all("diag").last?["text"] == "ios: звук не включился: 561145187")
    }

    @Test func `не включала и не выключит — выключаем сами`() async throws {
        let rig = CallsRig()
        rig.system.isDeaf = true
        try await rig.answered()
        try await rig.until("звук включён") { rig.voice.isOn }
        rig.engine.page("hangup", [:])
        try await rig.until("звук вернули") { rig.host.gave == 1 }
        #expect(!rig.voice.isOn && !rig.sounds.isOn && rig.host.gaveLoud == 0)
        #expect(rig.voice.log.last == "end")
    }

    @Test func `включила, а выключить забыла — выключаем сами`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        #expect(rig.voice.isOn)
        rig.system.isDeaf = true
        rig.server("end", ["call": "c1", "why": "hangup", "say": ""])
        try await rig.until("звук вернули") { rig.host.gave == 1 }
        #expect(!rig.voice.isOn)
        #expect(rig.voice.log == ["begin", "system on", "end"])
    }

    @Test func `исходящий: система промолчала — гудки всё равно слышно`() async throws {
        let rig = CallsRig()
        rig.system.isDeaf = true
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("звук включён") { rig.voice.isOn }
        #expect(rig.sounds.isOn && rig.sounds.log == ["loop ringback"])
    }

    @Test func `«занято» пришло раньше звука — гудок его дождётся`() async throws {
        let rig = CallsRig()
        rig.system.isDeaf = true
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        rig.server("failed", ["why": "busy_them", "peer": "Денис"])
        #expect(rig.host.last("failed")["why"] == "busy_them")          // страница знает сразу
        #expect(rig.system.shown != nil && !rig.sounds.log.contains("once busy"))
        rig.system.sound(true)
        #expect(rig.sounds.log.last == "once busy" && rig.system.shown != nil)
        try await rig.until("экран убран") { rig.system.shown == nil }
        #expect(rig.system.log.last == "ended 3")
        try await rig.until("звук вернули") { rig.host.gave == 1 }
        #expect(!rig.voice.isOn && rig.sounds.log.filter { $0 == "once busy" }.count == 1)
    }

    @Test func `«занято» пришло, а звука так и нет — закрываем без гудка`() async throws {
        let rig = CallsRig()
        rig.system.isDeaf = true
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        rig.server("failed", ["why": "busy_them", "peer": "Денис"])
        try await rig.until("экран убран") { rig.system.shown == nil }
        try await rig.until("звук вернули") { rig.host.gave == 1 }
        #expect(!rig.sounds.log.contains("once busy") && !rig.voice.isOn)
    }

    @Test func `включила для звонка, который уже кончился, — выключаем и возвращаем тишину`() async throws {
        let rig = CallsRig()
        rig.system.isDeaf = true
        try await rig.answered()
        rig.engine.page("hangup", [:])
        try await rig.until("звук вернули") { rig.host.gave == 1 }
        rig.system.sound(true)
        #expect(rig.host.took == 2)
        try await rig.until("звук вернули снова") { rig.host.gave == 2 }
        #expect(!rig.voice.isOn && !rig.sounds.isOn)
    }

    @Test func `новый звонок начался раньше, чем система выключила звук прежнего`() async throws {
        let rig = CallsRig()
        try await rig.answered("c1")
        rig.system.isDeaf = true
        rig.server("end", ["call": "c1", "why": "hangup", "say": ""])
        try await rig.until("прощальный гудок доиграл") { rig.system.shown == nil }
        try await rig.ring("c2")
        rig.system.press(.answer)
        try await rig.until("ответ ушёл") { rig.wire.said("accept") == 2 }
        rig.system.sound(false)
        #expect(!rig.voice.isOn)
        try await rig.until("звук нового включён") { rig.voice.isOn }
        #expect(rig.host.took == 1 && rig.host.gave == 0)
    }

    @Test func `сотовый звонок забрал звук и вернул`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.system.press(.hold(true))
        try await rig.until("отложен") { rig.voice.log.contains("hold true") }
        rig.system.sound(false)
        try await rig.quiet(.milliseconds(160))
        #expect(!rig.voice.isOn)                    // пока говорят по сотовому, не лезем
        #expect(rig.wire.all("micstate").last?["on"] == false)
        rig.system.screen?.isAlone()
        try await rig.until("снят с удержания") { rig.voice.log.contains("hold false") }
        #expect(rig.wire.all("micstate").last?["on"] == true)
        try await rig.until("звук вернулся") { rig.voice.isOn }
    }

    @Test(arguments: [true, false]) func `после звонка приложение не уснёт раньше, чем вернётся тишина`(isCaller: Bool) async throws {
        let rig = CallsRig()
        try await isCaller ? rig.called() : rig.answered()
        rig.engine.page("hangup", [:])
        try await rig.until("звук вернули") { rig.host.gave == 1 }
        #expect(rig.host.gaveAsleep == 0)
        try await rig.until("дальше держать незачем") { rig.engine.state["awake"] == false }
    }

    @Test func `пока звонит, приложение не уснёт; сняли звонок — отпускаем`() async throws {
        let rig = CallsRig()
        #expect(rig.engine.state["awake"] == false)
        try await rig.ring()
        #expect(rig.engine.state["awake"] == true)
        rig.server("cancel", ["call": "c1"])
        try await rig.until("отпустили") { rig.engine.state["awake"] == false }
    }

    @Test func `не ответили — звук и не брали, возвращать нечего`() async throws {
        let rig = CallsRig()
        try await rig.ring()
        rig.server("cancel", ["call": "c1"])
        try await rig.until("экран убран") { rig.system.shown == nil }
        try await rig.quiet(.milliseconds(120))
        #expect(rig.host.took == 0 && rig.host.gave == 0)
        #expect(rig.voice.log.isEmpty)
    }

    @Test func `система звонок не показала: спрашиваем сами, звук наш`() async throws {
        let rig = CallsRig()
        rig.system.refuses = true
        rig.server("ring", ["call": "c1", "frm": "Денис"])
        rig.media.reply = true
        try await rig.until("ответ ушёл") { rig.wire.said("accept") == 1 }
        #expect(rig.wire.said("ringing") == 0)
        try await rig.until("звук включён") { rig.voice.isOn }
        rig.engine.page("hangup", [:])
        try await rig.until("звук вернули") { rig.host.gave == 1 }
        #expect(rig.voice.log == ["begin", "own on", "end"])
    }
}
