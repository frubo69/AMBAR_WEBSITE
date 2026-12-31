import CallKit
import Foundation
import Testing
import UIKit
@testable import STAR

/// Движок звонков на подставных частях. Сервер, страница, система, звук и соединение только запоминают, что им
/// сказали, и отвечают так, как велел тест; сроки сокращены.
final class CallsRig {
    let wire = Line(), host = Host(), system = System(), voice = Speaker(), sounds = Beeper(), media = Kit()
    let engine: CallEngine

    init(_ change: (inout CallPace) -> Void = { _ in }) {
        var pace = CallPace()
        pace.soundBySystem = .milliseconds(80)
        pace.talkWithoutWire = .milliseconds(400)
        change(&pace)
        let media = media
        host.isLoud = { [voice] in voice.isOn }
        engine = CallEngine(wire: wire, host: host, parts: .init(
            media: media, screen: SystemScreen(system), voice: voice, sounds: sounds, pace: pace) { _, isOver in
                while media.reply == nil, !isOver() { try? await Task.sleep(for: .milliseconds(2)) }
                return media.reply
            })
        host.isAwake = { [weak engine] in engine?.state["awake"].isTrue ?? false }
    }

    var phase: String? { engine.state["phase"].string }
    var link: Fake { get throws { try #require(media.links.last) } }

    /// Дождаться, пока движок дойдёт до дела; не дошёл — провал с названием.
    func until(_ what: Comment, within time: Duration = .seconds(2), _ isDone: () throws -> Bool) async throws {
        let end = ContinuousClock.now + time
        while try !isDone() {
            guard ContinuousClock.now < end else {
                Issue.record("не дождались: \(what)")
                return
            }
            try await Task.sleep(for: .milliseconds(2))
        }
    }

    /// Всё, что могло случиться само, случилось.
    func quiet(_ time: Duration = .milliseconds(30)) async throws { try await Task.sleep(for: time) }

    func server(_ t: String, _ fields: Fields = [:]) { engine.server(t, fields) }
    func ready(_ fields: Fields = [:]) {
        wire.isUp = true
        server("ready", fields.merging(["me": "Максим", "kind": "star", "roster": [["key": "star:1", "name": "Денис"]]]) { mine, _ in mine })
    }
    func drop() {
        wire.isUp = false
        engine.wireWentDown()
    }

    /// Нам позвонили, и система показала звонок.
    func ring(_ id: String = "c1", video: Bool = false) async throws {
        server("ring", ["call": .string(id), "frm": "Денис", "kind": "star", "video": .bool(video)])
        try await until("система показала звонок") { system.shown != nil }
    }

    /// Разговор, в котором трубку сняли мы.
    func answered(_ id: String = "c1", video: Bool = false) async throws {
        try await ring(id, video: video)
        system.press(.answer)
        try await until("ответ ушёл серверу") { wire.said("accept") == 1 }
        server("joined", ["call": .string(id), "peer": "Денис"])
        server("camallow", ["on": true])
        #expect(phase == "talking")
    }

    /// Разговор, в котором звонили мы.
    func called(_ id: String = "c1", video: Bool = false) async throws {
        engine.page("dial", ["to": "star:1", "video": .bool(video)])
        try await until("набор ушёл серверу") { wire.said("call") == 1 }
        server("calling", ["call": .string(id), "to": "Денис"])
        server("accepted", ["call": .string(id), "by": "Денис"])
        server("camallow", ["on": true])
        #expect(phase == "talking")
        try await until("предложение ушло") { wire.said("sdp") == 1 }
    }

    /// Договорились и соединились.
    func connected() async throws {
        let link = try link
        if !link.isStable { server("sdp", ["call": "c1", "data": Self.sdp("answer", "ответ")]) }
        else { server("sdp", ["call": "c1", "data": Self.sdp("offer", "предложение")]) }
        try await until("договорились") { link.isStable && link.hasRemote }
        link.become(.connected)
    }

    static func sdp(_ kind: String, _ text: String) -> JSON { ["type": .string(kind), "sdp": .string(text)] }
}

extension CallsRig {
    /// Соединение с сервером.
    final class Line: Wire {
        var isUp = true
        var sent: [JSON] = []
        var pass: JSON = [["urls": "turn:свежий"]]

        func send(_ t: String, _ fields: Fields) {
            guard isUp else { return }
            sent.append(.object(fields.merging(["t": .string(t)]) { $1 }))
        }
        private(set) var asked: [String] = []
        func get(_ path: String) async throws -> JSON {
            asked.append(path)
            return ["ice": pass]
        }

        func all(_ t: String) -> [JSON] { sent.filter { $0["t"].string == t } }
        func said(_ t: String) -> Int { all(t).count }
        func first(_ t: String) -> JSON { all(t).first ?? .null }
        /// Что ушло, кроме строк в журнал.
        var order: [String] { sent.compactMap(\.["t"].string).filter { $0 != "diag" } }
    }

    /// Приложение вокруг звонков: страница и тишина фона.
    final class Host: CallHost {
        var events: [(t: String, d: JSON)] = []
        var isOnScreen = true
        /// Сколько раз звук забрали и сколько вернули. Из них — не выключив и когда система могла уже усыпить.
        var took = 0, gave = 0, gaveLoud = 0, gaveAsleep = 0
        var isLoud: () -> Bool = { false }, isAwake: () -> Bool = { true }
        var missed: [String] = []
        var isEngaged = false

        private(set) var levels: [JSON] = []

        func emit(_ t: String, _ d: JSON) { if t == "levels" { levels.append(d) } else { events.append((t, d)) } }
        func engage(as name: String) { isEngaged = true }
        func disengage() { isEngaged = false }
        func callBegan() { took += 1 }
        func callEnded() {
            gave += 1
            if isLoud() { gaveLoud += 1 }
            if !isAwake() { gaveAsleep += 1 }
        }
        func missed(call id: String, name: String, at: Date) { missed.append(name) }

        func all(_ t: String) -> [JSON] { events.filter { $0.t == t }.map(\.d) }
        func last(_ t: String) -> JSON { all(t).last ?? .null }
    }

    /// CallKit: принимает просьбы и возвращает их действиями — и так же шлёт нажатия человека.
    final class System: PhoneSystem {
        weak var screen: SystemScreen?
        var refuses = false
        /// Сколько раз ещё ответит, что звонков слишком много.
        var crowded = 0
        /// Включает ли звук сама.
        var isDeaf = false
        private(set) var shown: UUID?
        private(set) var names: [String] = []
        private(set) var log: [String] = []

        enum Refusal: Error { case no }
        enum Press { case answer, end, mute(Bool), hold(Bool) }

        func report(incoming id: UUID, _ update: CXCallUpdate) async throws {
            if refuses { throw Refusal.no }
            shown = id
            names.append(update.localizedCallerName ?? "")
        }
        func request(_ action: CXCallAction) async throws {
            if refuses { throw Refusal.no }
            if action is CXStartCallAction, crowded > 0 {
                crowded -= 1
                throw CXErrorCodeRequestTransactionError(.maximumCallGroupsReached)
            }
            Task { await perform(action) }
        }
        func report(_ id: UUID, updated update: CXCallUpdate) { names.append(update.localizedCallerName ?? "") }
        func report(_ id: UUID, ended reason: CXCallEndedReason) {
            log.append("ended \(reason.rawValue)")
            over(id)
        }
        func report(outgoing id: UUID, connecting: Bool) { log.append(connecting ? "connecting" : "connected") }

        func press(_ press: Press) {
            guard let id = shown else { return }
            let action: CXCallAction = switch press {
            case .answer: CXAnswerCallAction(call: id)
            case .end: CXEndCallAction(call: id)
            case .mute(let on): CXSetMutedCallAction(call: id, muted: on)
            case .hold(let on): CXSetHeldCallAction(call: id, onHold: on)
            }
            Task { await perform(action) }
        }

        func sound(_ on: Bool) { screen?.sound(on) }
        /// Экран другого звонка: нажатие на нём опоздало.
        func show(_ id: UUID?) { shown = id }

        private func over(_ id: UUID) {
            if id == shown { shown = nil }
            if !isDeaf { sound(false) }
        }

        private func perform(_ action: CXCallAction) async {
            switch action {
            case let action as CXStartCallAction:
                log.append("start")
                shown = action.callUUID
                screen?.perform(action)
                if !isDeaf { sound(true) }
            case let action as CXAnswerCallAction:
                log.append("answer")
                await screen?.perform(action)
                if !isDeaf { sound(true) }
            case let action as CXEndCallAction:
                log.append("end")
                await screen?.perform(action)
                over(action.callUUID)
            case let action as CXSetMutedCallAction:
                log.append("mute \(action.isMuted)")
                screen?.perform(action)
            case let action as CXSetHeldCallAction:
                log.append("hold \(action.isOnHold)")
                screen?.perform(action)
            default: break
            }
        }
    }

    /// Звук телефона: кем включён и кем выключен.
    final class Speaker: Voice {
        private(set) var route: Route?
        var onRoute: ((Route) -> Void)?
        var onTrouble: ((String) -> Void)?
        private(set) var log: [String] = []
        private(set) var isOn = false

        func begin(video: Bool) async { log.append(video ? "begin video" : "begin") }
        func activated() { (isOn, _) = (true, log.append("system on")) }
        func deactivated() { (isOn, _) = (false, log.append("system off")) }
        func activate() { (isOn, _) = (true, log.append("own on")) }
        func video(_ on: Bool) {}
        func talking(_ on: Bool) {}
        func choose(_ id: String?) { log.append("choose \(id ?? "?")") }
        func hold(_ on: Bool) { log.append("hold \(on)") }
        func end() async {
            await Task.yield()
            (isOn, _) = (false, log.append("end"))
        }

        func go(to port: Route.Port) {
            let found = Route(current: port, list: [.receiver, .speaker])
            route = found
            onRoute?(found)
        }
    }

    final class Beeper: Sounds {
        var isOn = false
        private(set) var log: [String] = []
        func loop(_ tone: Tone) { log.append("loop \(tone.rawValue)") }
        func once(_ tone: Tone) -> Duration {
            log.append("once \(tone.rawValue)")
            return isOn ? .milliseconds(10) : .zero
        }
        func stop() {}
    }

    /// WebRTC, камера и разрешения.
    final class Kit: Media {
        let lens = Lens()
        var camera: any Camera { lens }
        var micAllowed: Bool? = true
        var camAllowed: Bool? = true
        private(set) var links: [Fake] = []
        private(set) var asked: [String] = []
        /// Что человек ответит системе на вопрос о микрофоне и о камере.
        var says = false
        private(set) var given: [[JSON]] = []
        /// Ответ на свой вопрос «Ответить / Отклонить».
        var reply: Bool?

        func askMic() async -> Bool { answer("mic") }
        func askCam() async -> Bool { answer("cam") }
        private func answer(_ what: String) -> Bool {
            asked.append(what)
            return says
        }
        func link(ice: [JSON]) -> (any Link)? {
            given.append(ice)
            links.append(Fake())
            return links.last
        }
        func warmUp() {}
    }

    final class Lens: Camera {
        var isOn = false, isLive = false
        var facing = Facing.user
        var onInterruption: ((Bool) -> Void)?
        var levels: [Double] = []
        /// Сколько поднимается; поднимется ли; снимает ли тогда.
        var delay = Duration.zero, isBroken = false, isCovered = false
        private(set) var stops = 0
        private var turn = 0

        enum Trouble: Error { case broken }

        func start(_ facing: Facing) async throws {
            turn += 1
            let mine = turn
            if delay > .zero { try await Task.sleep(for: delay) }
            if isBroken { throw Trouble.broken }
            guard mine == turn else { return }
            (self.facing, isOn, isLive) = (facing, true, !isCovered)
        }
        func stop() {
            turn += 1
            stops += 1
            (isOn, isLive) = (false, false)
        }
        /// Система отобрала камеру или вернула.
        func disturb(_ isBack: Bool) {
            isLive = isBack
            onInterruption?(isBack)
        }
        func torch(_ level: Double) { levels.append(level) }
        func show(in pane: VideoPane?) {}
    }

    /// Соединение: правила переговоров — как у WebRTC, а слова — из теста.
    final class Fake: Link {
        var onCandidate: ((JSON) -> Void)?
        var onState: ((LinkState) -> Void)?
        var onVideo: (() -> Void)?
        private(set) var state = LinkState.new
        private(set) var log: [String] = []
        private(set) var mine: SDP?, theirs: SDP?
        private var count = 0
        private var pending: SDP.Kind?
        private(set) var passes: [[JSON]] = []
        private(set) var isClosed = false
        var hasUnsettledCamera = false
        var numbers = LinkStats()
        /// Сколько пакетов приходит и сколько теряется, пока на них не смотрят.
        var flow: (came: Double, lost: Double)?
        var isMicOn = true

        enum Trouble: Error { case wrongState }

        var isStable: Bool { pending == nil }
        var hasRemote: Bool { theirs != nil }
        var fingerprints: (mine: String, theirs: String)? { state == .connected ? ("AA:BB", "CC:DD") : nil }

        func become(_ state: LinkState) {
            self.state = state
            onState?(state)
        }

        func open(mic: Bool) { log.append(mic ? "mic" : "no mic") }
        func send(_ camera: (any Camera)?) -> Bool {
            log.append(camera == nil ? "camera off" : "camera")
            return hasUnsettledCamera
        }
        func show(in pane: VideoPane?) {}

        func offer(restart: Bool) async throws -> SDP {
            count += 1
            return SDP(kind: .offer, text: "наше \(count)\(restart ? " заново" : "")")
        }
        func answer() async throws -> SDP {
            count += 1
            return SDP(kind: .answer, text: "ответ \(count)")
        }
        func setLocal(_ sdp: SDP) async throws {
            await Task.yield()
            guard sdp.kind == .offer ? pending != .answer : pending == .answer else { throw Trouble.wrongState }
            (mine, pending) = (sdp, sdp.kind == .offer ? .offer : nil)
        }
        func setRemote(_ sdp: SDP) async throws {
            await Task.yield()
            guard sdp.kind == .offer ? pending == nil : pending == .offer else { throw Trouble.wrongState }
            log.append("remote " + sdp.text)
            // Чужое предложение ждёт нашего ответа.
            (theirs, pending) = (sdp, sdp.kind == .offer ? .answer : nil)
        }
        func rollback() async throws { (pending, _) = (nil, log.append("rollback")) }
        func add(_ candidate: JSON) async { log.append("candidate " + (candidate["candidate"].string ?? "")) }
        func use(ice: [JSON]) { passes.append(ice) }
        func stats() async -> LinkStats {
            if let flow {
                numbers.received = (numbers.received ?? 0) + flow.came
                numbers.lost += flow.lost
            }
            return numbers
        }
        func close() { isClosed = true }
    }
}
