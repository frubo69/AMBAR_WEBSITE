import Foundation
import Testing
import UIKit
@testable import STAR

/// Мелочи, которые обязаны совпадать со страницей: в телеграме и в браузере звонит она сама.
@MainActor struct CallsPartsTests {
    private let page: String

    init() throws {
        let root = URL(filePath: #filePath).deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        page = try String(contentsOf: root.appending(path: "vendor/ambar-call.js"), encoding: .utf8)
    }

    /// Тело метода гудка у страницы.
    private func body(of tone: Tone) throws -> Substring {
        let start = try #require(page.range(of: "Tones.prototype.\(tone.rawValue) = function"))
        let rest = page[start.upperBound...]
        return rest[..<(rest.range(of: "Tones.prototype.")?.lowerBound ?? rest.endIndex)]
    }

    @Test(arguments: Tone.allCases) func `ноты те же`(tone: Tone) throws {
        let body = try body(of: tone)
        let notes = body.matches(of: /_beep\(([\d.]+), ([\d.]+), ([\d.]+)\)/).map { [Double($0.1), Double($0.2), Double($0.3)] }
        try #require(!notes.isEmpty)
        for note in tone.notes { #expect(notes.contains([note.pitch, note.length, note.gain])) }
        for note in notes { #expect(tone.notes.contains { [$0.pitch, $0.length, $0.gain] == note }) }
        let every = body.firstMatch(of: /_loop\('\w+', (\d+)/).flatMap { Double($0.1) }
        #expect(tone.cycle == every.map { $0 / 1000 })
    }

    @Test func `гудок начинается и кончается тишиной, громкость — какой просили`() {
        let pcm = Tone.ringback.samples(rate: 24_000)
        #expect(pcm.count == 24_000 * 5 && pcm[0] == 0)
        #expect(abs(Double(pcm.max() ?? 0) / 32_767 - 0.10) < 0.002)
        #expect(pcm[24_100...].allSatisfy { $0 == 0 })
        let wav = Tone.bye.wav()
        #expect(wav.prefix(4) == Data("RIFF".utf8) && wav.count == 44 + Tone.bye.samples().count * 2)
    }

    @Test func `смайлы: тот же набор и тот же счёт, порядок сторон не важен`() throws {
        let end = try #require(page.range(of: ").match(/./gu)"))
        let start = try #require(page[..<end.lowerBound].range(of: "СМАЙЛЫ", options: .backwards))
        let theirs = page[start.upperBound..<end.lowerBound].matches(of: /\\u\{([0-9A-F]+)\}/)
            .compactMap { UInt32($0.1, radix: 16).flatMap(Unicode.Scalar.init).map { String(Character($0)) } }
        #expect(Safety.alphabet == theirs)
        #expect(Safety.emoji("AB:CD:01", "0F:22:9A") == ["🦀", "😴", "🤔", "🦉"])
        #expect(Safety.emoji("0F:22:9A", "AB:CD:01") == Safety.emoji("AB:CD:01", "0F:22:9A"))
        #expect(Safety.fingerprint(in: "v=0\r\na=fingerprint:sha-256 ab:0c\r\n") == "AB:0C")
        #expect(Safety.fingerprint(in: "v=0") == nil)
    }

    @Test func `кадры встают туда, куда просит страница`() {
        let stage = VideoStage()
        #expect(stage.peer.isHidden && stage.local.isHidden)
        stage.layout(["peer": ["x": 0, "y": 10, "w": 440, "h": 900, "r": 0],
                      "local": ["x": 300, "y": 60, "w": 100, "h": 140, "r": 18, "mirror": true], "top": "local"])
        #expect(stage.peer.frame == CGRect(x: 0, y: 10, width: 440, height: 900) && !stage.peer.isHidden)
        #expect(stage.local.layer.cornerRadius == 18 && stage.local.isMirrored)
        #expect(stage.under.subviews.last === stage.local && stage.over.subviews.isEmpty)
        stage.layout(["peer": ["x": 300, "y": 60, "w": 100, "h": 140, "r": 500],
                      "local": ["x": 0, "y": 0, "w": 440, "h": 956], "top": "peer"])
        #expect(stage.under.subviews.last === stage.peer && stage.peer.layer.cornerRadius == 50 && !stage.local.isMirrored)
    }

    @Test func `свёрнутый звонок — над страницей, развернули — снова под ней`() {
        let stage = VideoStage()
        stage.layout(["peer": ["x": 20, "y": 80, "w": 90, "h": 120, "over": true]])
        #expect(stage.peer.superview === stage.over && stage.local.isHidden)
        stage.layout(["peer": ["x": 0, "y": 0, "w": 440, "h": 956]])
        #expect(stage.peer.superview === stage.under)
        stage.clear()
        #expect(stage.peer.isHidden)
    }

    @Test func `пустой кадр — тёмный, касаний слои не перехватывают`() {
        let stage = VideoStage()
        let color = stage.peer.backgroundColor?.cgColor.components?.map { Int(($0 * 255).rounded()) }
        #expect(color == [0x19, 0x17, 0x20, 0xFF])
        for layer in [stage.under, stage.over, stage.peer, stage.local] { #expect(!layer.isUserInteractionEnabled) }
        #expect(stage.under.backgroundColor == .clear && stage.over.backgroundColor == .clear)
    }

    @Test func `спросить о камере — ещё не поднять ни её, ни библиотеку`() throws {
        let camera = try #require(PhoneMedia().camera as? any RTCCamera)
        #expect(!camera.isOn && !camera.isLive && camera.facing == .user && camera.track == nil)
        camera.stop()
        #expect(camera.track == nil)
    }
}

/// Системный экран: что просим у системы и что она возвращает.
@MainActor struct CallsScreenTests {
    @Test func `просьбу, которую система не приняла, договариваем сами`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.system.refuses = true
        rig.engine.page("hangup", [:])
        try await rig.until("экран убран") { rig.system.shown == nil }
        #expect(rig.system.log.last == "ended 1" && rig.wire.said("bye") == 1)
    }

    @Test func `нажатия на экране, которого уже нет, ничего не трогают`() async throws {
        let rig = CallsRig()
        try await rig.ring()
        let old = rig.system.shown
        rig.server("cancel", ["call": "c1"])
        try await rig.until("экран убран") { rig.system.shown == nil }
        try await rig.ring("c2")
        rig.system.show(old)
        rig.system.press(.answer)
        rig.system.press(.end)
        try await rig.quiet()
        #expect(rig.phase == "ringing" && rig.wire.said("accept") == 0 && rig.wire.said("reject") == 0)
    }

    @Test func `собеседника переименовал сервер — экран тоже`() async throws {
        let rig = CallsRig()
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        rig.server("calling", ["call": "c1", "to": "Олеся"])
        #expect(rig.system.names.last == "Олеся")
    }

    @Test func `прощальный гудок доигрывает до того, как система закроет звонок`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.server("end", ["call": "c1", "why": "hangup", "say": ""])
        #expect(rig.sounds.log.last == "once bye" && rig.system.shown != nil && rig.sounds.isOn)
        try await rig.until("экран убран") { rig.system.shown == nil }
        #expect(!rig.sounds.isOn)
    }
}
