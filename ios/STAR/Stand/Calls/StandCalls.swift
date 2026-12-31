#if STAND
import CallKit
import Foundation

/// Звонки на маке: тот же движок и та же WebRTC, но без микрофона, колонок, камеры и настоящего CallKit —
/// стенд ничего не слушает, не играет и не показывает на экране вопросов.
final class StandCalls {
    static let shared = StandCalls()

    let media = StandMedia()
    let system = StandSystem()
    let voice = StandVoice()
    let sounds = StandSounds()
    var pace = CallPace()
    /// Ответ на свой вопрос «Ответить / Отклонить», когда «система» отказалась показать звонок.
    var answer: Bool?

    private init() { voice.audio = media.audio }

    var parts: CallEngine.Parts {
        CallEngine.Parts(media: media, screen: SystemScreen(system), voice: voice, sounds: sounds, pace: pace) { _, isOver in
            while self.answer == nil, !isOver() { try? await Task.sleep(for: .milliseconds(50)) }
            defer { self.answer = nil }
            return self.answer
        }
    }

    var state: JSON {
        ["system": system.state, "sounds": .array(sounds.played.map(JSON.string)), "voice": .array(voice.log.map(JSON.string)),
         "eyes": media.eyes.state, "audio": .bool(media.audio.isOn), "torch": .array(media.torches.map(JSON.number)),
         "camera": .bool(media.camera.isOn)]
    }
}

/// Вместо CallKit: держит «экран» и шлёт движку настоящие действия — и те, что просит движок, и нажатия человека.
final class StandSystem: PhoneSystem {
    weak var screen: SystemScreen?
    var refuses = false
    /// Через сколько включает звук после принятого действия. nil — забыла совсем.
    var soundDelay: Duration? = .milliseconds(60)

    private(set) var shown: UUID?
    private(set) var name = ""
    private(set) var isVideo = false
    private(set) var log: [String] = []
    private var isSounding = false

    enum Trouble: Error { case refused }
    enum Press: String { case answer, end, mute, unmute, hold, unhold, alone }

    func report(incoming id: UUID, _ update: CXCallUpdate) async throws {
        log.append("incoming " + (update.localizedCallerName ?? ""))
        if refuses { throw Trouble.refused }
        show(id, update)
    }

    func request(_ action: CXCallAction) async throws {
        if refuses { throw Trouble.refused }
        // Просьбу система принимает сразу, а само действие присылает следом.
        Task { await perform(action) }
    }

    func report(_ id: UUID, updated update: CXCallUpdate) {
        if id == shown { show(id, update) }
    }

    func report(_ id: UUID, ended reason: CXCallEndedReason) {
        log.append("ended \(reason.rawValue)")
        over(id)
    }

    func report(outgoing id: UUID, connecting: Bool) { log.append(connecting ? "connecting" : "connected") }

    /// Человек нажал кнопку на системном экране.
    func press(_ press: Press) {
        guard let id = shown else { return }
        log.append("press " + press.rawValue)
        let action: CXCallAction
        switch press {
        case .answer: action = CXAnswerCallAction(call: id)
        case .end: action = CXEndCallAction(call: id)
        case .mute, .unmute: action = CXSetMutedCallAction(call: id, muted: press == .mute)
        case .hold, .unhold: action = CXSetHeldCallAction(call: id, onHold: press == .hold)
        case .alone:
            screen?.isAlone()
            return
        }
        Task { await perform(action) }
    }

    func reset() {
        shown = nil
        isSounding = false
        screen?.reset()
    }

    private func show(_ id: UUID, _ update: CXCallUpdate) {
        (shown, name, isVideo) = (id, update.localizedCallerName ?? "", update.hasVideo)
    }

    private func perform(_ action: CXCallAction) async {
        log.append("\(type(of: action))".replacing("CX", with: "").replacing("CallAction", with: ""))
        switch action {
        case let action as CXStartCallAction:
            shown = action.callUUID
            screen?.perform(action)
        case let action as CXAnswerCallAction: await screen?.perform(action)
        case let action as CXEndCallAction: await screen?.perform(action)
        case let action as CXSetMutedCallAction: screen?.perform(action)
        case let action as CXSetHeldCallAction: screen?.perform(action)
        default: break
        }
        // Звук система включает и выключает, только когда приложение подтвердило действие.
        if action is CXEndCallAction { return over(action.callUUID) }
        if let held = action as? CXSetHeldCallAction, held.isOnHold { return sound(false) }
        guard !(action is CXSetMutedCallAction), let soundDelay else { return }
        try? await Task.sleep(for: soundDelay)
        if action.callUUID == shown { sound(true) }
    }

    /// Следующий звонок мог показаться раньше, чем этот закрылся.
    private func over(_ id: UUID) {
        if id == shown { shown = nil }
        sound(false)
    }

    private func sound(_ on: Bool) {
        guard on != isSounding else { return }
        isSounding = on
        log.append(on ? "sound on" : "sound off")
        screen?.sound(on)
    }

    var state: JSON {
        ["shown": .bool(shown != nil), "name": .string(name), "video": .bool(isVideo), "sound": .bool(isSounding),
         "log": .array(log.map(JSON.string))]
    }
}

/// Маршруты понарошку: трубка, динамик и наушники, которые можно «надеть».
final class StandVoice: Voice {
    weak var audio: StandAudio?
    private(set) var route: Route?
    var onRoute: ((Route) -> Void)?
    var onTrouble: ((String) -> Void)?
    private(set) var log: [String] = []

    private var chosen: String?
    private var isVideo = false
    private var isOn = false
    var hasPods = false { didSet { chosen = nil; look() } }
    private static let pods = Route.Port(id: "pods", name: "Наушники", kind: .bluetooth)

    func begin(video: Bool) async {
        log.append("begin \(video ? "video" : "voice")")
        (chosen, isVideo) = (nil, video)
    }

    func activated() { turn(true, "activated") }
    func deactivated() { turn(false, "deactivated") }
    func activate() { turn(true, "activate") }

    private func turn(_ on: Bool, _ what: String) {
        log.append(what)
        isOn = on
        audio?.isOn = on
        look()
    }

    func video(_ on: Bool) {
        if on, !isVideo { (isVideo, _) = (true, log.append("video")) }
        look()
    }

    func talking(_ on: Bool) { log.append(on ? "talking" : "silent") }

    func choose(_ id: String?) {
        log.append("choose " + (id ?? "?"))
        chosen = id
        look()
    }

    func hold(_ on: Bool) {
        log.append(on ? "hold" : "unhold")
        audio?.isOn = isOn && !on
    }

    func end() async {
        log.append("end")
        (chosen, isVideo, isOn, route) = (nil, false, false, nil)
        audio?.isOn = false
    }

    private func look() {
        guard isOn else { return }
        let list = [Route.Port.receiver, .speaker] + (hasPods ? [Self.pods] : [])
        let current = list.first { $0.id == chosen } ?? (hasPods ? Self.pods : isVideo ? .speaker : .receiver)
        let found = Route(current: current, list: list)
        guard found != route else { return }
        route = found
        onRoute?(found)
    }
}

/// Гудки, которых не слышно: остаются их имена и длительность.
final class StandSounds: Sounds {
    var isOn = false { didSet { if isOn != oldValue { played.append(isOn ? "on" : "off") } } }
    private(set) var played: [String] = []
    private var looping: Tone?

    func loop(_ tone: Tone) {
        guard looping != tone else { return }
        looping = tone
        played.append("loop " + tone.rawValue)
    }

    func once(_ tone: Tone) -> Duration {
        looping = nil
        guard isOn else { return .zero }
        played.append("once " + tone.rawValue)
        return .seconds(tone.length)
    }

    func stop() {
        if looping != nil { played.append("stop") }
        looping = nil
    }
}
#endif
