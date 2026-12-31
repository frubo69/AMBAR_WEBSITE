import AVFAudio
import AVKit
import LiveKitWebRTC
import UIKit
import os

/// Звук звонка на телефоне. Включает и выключает его CallKit; здесь — режим, устройство и датчик у уха.
/// Запросы к звуковой службе бывают долгими, поэтому они идут по одному в своей очереди, а не на главном потоке.
final class PhoneVoice: NSObject, Voice {
    private(set) var route: Route?
    var onRoute: ((Route) -> Void)?
    var onTrouble: ((String) -> Void)?

    /// Что выбрал человек. nil — как решит система: у голоса — у уха, у видео — динамик, есть наушники — в них.
    nonisolated private enum Choice: Equatable, Sendable { case receiver, speaker, device(String) }
    private var choice: Choice?
    /// В разговоре было видео. Назад к уху сам звук не возвращается: телефон уже в руке.
    private var isVideo = false
    private var hasPicture = false
    private var isTalking = false
    private var isOn = false
    private var isHeld = false
    /// Почему звук не включился в прошлый раз.
    private var refusal: Int?
    private let desk = DispatchQueue(label: "team.ambar.star.voice", qos: .userInteractive)
    private let power = Power(LKRTCAudioSession.sharedInstance())

    override init() {
        super.init()
        let session = LKRTCAudioSession.sharedInstance()
        session.useManualAudio = true
        session.isAudioEnabled = false
        session.add(self)
        NotificationCenter.default.addObserver(self, selector: #selector(earMoved),
                                               name: UIDevice.proximityStateDidChangeNotification, object: nil)
    }

    func begin(video: Bool) async {
        choice = nil
        isVideo = video
        hasPicture = video
        isHeld = false
        refusal = nil
        let plan = plan
        await withCheckedContinuation { done in
            desk.async { [power] in
                power.clear()
                plan.apply()
                done.resume()
            }
        }
    }

    func activated() { turnOn { $0.activated() } }
    func activate() { turnOn { $0.activate() } }

    func deactivated() {
        isOn = false
        desk.async { [power] in power.off() }
    }

    private func turnOn(_ how: @escaping @Sendable (Power) -> Int?) {
        isOn = true
        let plan = plan
        desk.async { [power] in
            let refusal = how(power)
            plan.apply()
            if let refusal { DispatchQueue.main.async { self.refused(refusal) } }
        }
        look()
    }

    /// На заблокированном телефоне система может и не дать звука: просим, пока идёт звонок.
    private func refused(_ code: Int) {
        if code != refusal { onTrouble?("звук не включился: \(code)") }
        refusal = code
        Task {
            try? await Task.sleep(for: .seconds(2))
            resume()
        }
    }

    func video(_ on: Bool) {
        hasPicture = on
        // Собеседник включил камеру, а телефон у уха: громко — только когда его отнимут.
        if on, !isVideo, !UIDevice.current.proximityState {
            isVideo = true
            apply()
        }
        ear()
    }

    func talking(_ on: Bool) {
        isTalking = on
        ear()
    }

    func choose(_ id: String?) {
        guard let id else { return SystemRoutePicker.show() }
        choice = switch id {
        case Route.Port.receiver.id: .receiver
        case Route.Port.speaker.id: .speaker
        default: .device(id)
        }
        apply()
    }

    func hold(_ on: Bool) {
        isHeld = on
        if on { desk.async { [power] in power.hush() } } else { resume() }
    }

    func end() async {
        choice = nil
        isVideo = false
        hasPicture = false
        isTalking = false
        isOn = false
        route = nil
        ear()
        await withCheckedContinuation { done in
            desk.async { [power] in
                power.off()
                done.resume()
            }
        }
    }

    // MARK: устройство

    nonisolated private struct Plan: Sendable {
        let choice: Choice?
        let isVideo: Bool

        static let options: AVAudioSession.CategoryOptions = [.allowBluetoothHFP]

        func apply() {
            // У «видео» режим сам уводит звук в динамик; выбрали ухо — режим голосовой и при видео.
            let mode: AVAudioSession.Mode = isVideo && choice != .receiver ? .videoChat : .voiceChat
            let wanted = LKRTCAudioSessionConfiguration.webRTC()
            wanted.category = AVAudioSession.Category.playAndRecord.rawValue
            wanted.categoryOptions = Self.options
            wanted.mode = mode.rawValue
            LKRTCAudioSessionConfiguration.setWebRTC(wanted)

            PhoneVoice.locked("режим звука не сменился") { session in
                if session.category != AVAudioSession.Category.playAndRecord.rawValue || session.mode != mode.rawValue
                    || session.categoryOptions != Self.options {
                    try session.setCategory(.playAndRecord, mode: mode, options: Self.options)
                }
            }
            guard LKRTCAudioSession.sharedInstance().isActive else { return }
            PhoneVoice.locked("устройство не сменилось") { session in
                let inputs = session.session.availableInputs ?? []
                switch choice {
                case nil:
                    try session.overrideOutputAudioPort(.none)
                    // Микрофон, выбранный в прошлом звонке, система помнит: сбрасываем и его.
                    try session.session.setPreferredInput(nil)
                case .speaker:
                    try session.overrideOutputAudioPort(.speaker)
                case .receiver:
                    try session.overrideOutputAudioPort(.none)
                    if let mic = inputs.first(where: { $0.portType == .builtInMic }) { try session.setPreferredInput(mic) }
                case .device(let id):
                    try session.overrideOutputAudioPort(.none)
                    if let device = inputs.first(where: { $0.uid == id }) { try session.setPreferredInput(device) }
                }
            }
        }
    }

    private var plan: Plan { Plan(choice: choice, isVideo: isVideo) }

    private func apply() {
        let plan = plan
        desk.async { plan.apply() }
    }

    nonisolated private static func locked(_ trouble: String, _ work: (LKRTCAudioSession) throws -> Void) {
        let session = LKRTCAudioSession.sharedInstance()
        session.lockForConfiguration()
        defer { session.unlockForConfiguration() }
        do { try work(session) } catch {
            Logger.calls.error("\(trouble, privacy: .public): \((error as NSError).code)")
        }
    }

    /// Спросить систему, куда теперь идёт звук.
    private func look() {
        desk.async {
            let found = Route(AVAudioSession.sharedInstance())
            DispatchQueue.main.async { self.found(found) }
        }
    }

    private func found(_ found: Route?) {
        guard isOn, let found, found != route else { return }
        route = found
        ear()
        onRoute?(found)
    }

    private func changed(_ reason: AVAudioSession.RouteChangeReason) {
        switch reason {
        case .newDeviceAvailable, .oldDeviceUnavailable:
            // Надели или сняли наушники — это новый выбор человека, прежний забыт.
            choice = nil
            if isOn { apply() }
        default: break
        }
        look()
    }

    // MARK: у уха

    private func ear() {
        let wanted = isTalking && !hasPicture && route?.current.kind == .receiver
        if UIDevice.current.isProximityMonitoringEnabled != wanted { UIDevice.current.isProximityMonitoringEnabled = wanted }
    }

    @objc private func earMoved() {
        guard hasPicture, !isVideo, !UIDevice.current.proximityState else { return }
        video(true)
    }
}

extension PhoneVoice: LKRTCAudioSessionDelegate {
    nonisolated func audioSessionDidChangeRoute(_ session: LKRTCAudioSession, reason: AVAudioSession.RouteChangeReason,
                                                previousRoute: AVAudioSessionRouteDescription) {
        DispatchQueue.main.async { self.changed(reason) }
    }

    /// Сотовый звонок или Siri кончились: звук возвращаем сами, если система этого не сделала.
    nonisolated func audioSessionDidEndInterruption(_ session: LKRTCAudioSession, shouldResumeSession: Bool) {
        DispatchQueue.main.async { self.resume() }
    }

    nonisolated func audioSessionMediaServerReset(_ session: LKRTCAudioSession) {
        DispatchQueue.main.async { self.resume() }
    }

    private func resume() {
        if isOn, !isHeld { turnOn { $0.resume() } }
    }
}

nonisolated extension Route {
    init?(_ session: AVAudioSession) {
        guard let output = session.currentRoute.outputs.first else { return nil }
        var devices = (session.availableInputs ?? []).compactMap(Port.init)
        switch output.portType {
        case .builtInReceiver: current = .receiver
        case .builtInSpeaker: current = .speaker
        default:
            let port = Port(id: output.uid, name: output.portName, kind: Port.kind(output.portType) ?? .wired)
            // У одного устройства вход и выход называются по-разному: выбирают по входу, а человеку знакомо имя
            // выхода. Проводное — всегда одно.
            if let known = devices.firstIndex(where: { $0.id == port.id || $0.name == port.name || ($0.kind == .wired && port.kind == .wired) }) {
                devices[known] = Port(id: devices[known].id, name: port.name, kind: port.kind)
                current = devices[known]
            } else {
                devices.append(port)
                current = port
            }
        }
        // Пока воткнуты наушники, к уху звук не пустить.
        list = (devices.contains { $0.kind == .wired } ? [.speaker] : [.receiver, .speaker]) + devices
    }
}

nonisolated extension Route.Port {
    init?(_ port: AVAudioSessionPortDescription) {
        guard let kind = Self.kind(port.portType) else { return nil }
        self.init(id: port.uid, name: port.portName, kind: kind)
    }

    static func kind(_ type: AVAudioSession.Port) -> Route.Kind? {
        switch type {
        case .bluetoothHFP, .bluetoothLE, .bluetoothA2DP: .bluetooth
        case .carAudio: .car
        case .headsetMic, .headphones, .usbAudio, .lineIn, .lineOut: .wired
        default: nil
        }
    }
}

/// Системный выбор устройства. Открыть его можно только кнопкой системы — нажимаем её за человека.
private enum SystemRoutePicker {
    static func show() {
        let windows = UIApplication.shared.connectedScenes.compactMap { ($0 as? UIWindowScene)?.keyWindow }
        guard let host = windows.first?.rootViewController?.view else { return }
        let picker = AVRoutePickerView(frame: CGRect(x: 0, y: 0, width: 1, height: 1))
        picker.alpha = 0.01
        host.addSubview(picker)
        picker.subviews.compactMap { $0 as? UIButton }.first?.sendActions(for: .touchUpInside)
        Task {
            try? await Task.sleep(for: .seconds(1))
            picker.removeFromSuperview()
        }
    }
}
