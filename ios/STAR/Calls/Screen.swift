import AVFAudio
import CallKit
import UIKit
import os

/// Системный экран звонка глазами движка.
protocol CallScreen: AnyObject {
    var listener: (any CallScreenListener)? { get set }
    /// Показать входящий. false — система отказала.
    func ring(_ id: UUID, name: String, video: Bool) async -> Bool
    /// Начать исходящий. false — система отказала.
    func dial(_ id: UUID, name: String, video: Bool) async -> Bool
    func answer(_ id: UUID)
    func rename(_ id: UUID, _ name: String, video: Bool)
    /// Сервер принял набор; у собеседника звонит.
    func connecting(_ id: UUID)
    func connected(_ id: UUID)
    func mute(_ id: UUID, _ on: Bool)
    /// Трубку положили у нас.
    func hangUp(_ id: UUID)
    /// Кончилось не у нас.
    func ended(_ id: UUID, _ reason: CXCallEndedReason)
}

/// Что человек нажал на системном экране.
protocol CallScreenListener: AnyObject {
    /// Возвращается, когда звук готов и системе можно его включать.
    func screenAnswered(_ id: UUID) async
    /// Возвращается, когда звонок можно закрывать: прощальный гудок доиграл.
    func screenEnded(_ id: UUID) async
    func screenMuted(_ id: UUID, _ on: Bool)
    func screenHeld(_ id: UUID, _ on: Bool)
    func screenSound(_ on: Bool)
    func screenReset()
}

/// CallKit снаружи: показать, попросить, сообщить. Настоящий — `CallKitSystem`; на стенде — подставной, который
/// шлёт те же самые действия (`CXAnswerCallAction` и остальные).
protocol PhoneSystem: AnyObject {
    var screen: SystemScreen? { get set }
    func report(incoming id: UUID, _ update: CXCallUpdate) async throws
    func request(_ action: CXCallAction) async throws
    func report(_ id: UUID, updated update: CXCallUpdate)
    func report(_ id: UUID, ended reason: CXCallEndedReason)
    func report(outgoing id: UUID, connecting: Bool)
}

/// Звонок для системы. Действия, о которых мы просим сами, возвращаются сюда же — вместе с теми, что нажал человек;
/// различать их незачем: второй раз то же состояние ничего не меняет.
final class SystemScreen: CallScreen {
    weak var listener: (any CallScreenListener)?
    private let system: any PhoneSystem
    /// Звонки, о которых система знает.
    private var known: Set<UUID> = []
    /// Отложенный ради сотового.
    private var held: UUID?

    init(_ system: any PhoneSystem) {
        self.system = system
        system.screen = self
    }

    func ring(_ id: UUID, name: String, video: Bool) async -> Bool {
        known.insert(id)
        do {
            try await system.report(incoming: id, update(name, video))
            return true
        } catch {
            known.remove(id)
            Logger.calls.error("система не показала входящий: \((error as NSError).code)")
            return false
        }
    }

    func dial(_ id: UUID, name: String, video: Bool) async -> Bool {
        known.insert(id)
        func start() async throws {
            let action = CXStartCallAction(call: id, handle: CXHandle(type: .generic, value: name))
            action.isVideo = video
            try await system.request(action)
        }
        do {
            do { try await start() } catch CXErrorCodeRequestTransactionError.maximumCallGroupsReached {
                // Набрали сразу после отбоя: прежний звонок система ещё закрывает.
                try await Task.sleep(for: .milliseconds(300))
                try await start()
            }
            system.report(id, updated: update(name, video))
            return true
        } catch {
            known.remove(id)
            Logger.calls.error("система не начала звонок: \((error as NSError).code)")
            return false
        }
    }

    func answer(_ id: UUID) { ask(CXAnswerCallAction(call: id)) }

    func rename(_ id: UUID, _ name: String, video: Bool) {
        guard known.contains(id) else { return }
        system.report(id, updated: update(name, video))
    }

    func connecting(_ id: UUID) {
        if known.contains(id) { system.report(outgoing: id, connecting: true) }
    }

    func connected(_ id: UUID) {
        if known.contains(id) { system.report(outgoing: id, connecting: false) }
    }

    func mute(_ id: UUID, _ on: Bool) { ask(CXSetMutedCallAction(call: id, muted: on)) }

    func hangUp(_ id: UUID) {
        guard known.contains(id) else { return }
        ask(CXEndCallAction(call: id)) { [weak self] in
            // Попросить не вышло — экран всё равно надо убрать.
            self?.ended(id, .failed)
        }
    }

    func ended(_ id: UUID, _ reason: CXCallEndedReason) {
        guard known.remove(id) != nil else { return }
        system.report(id, ended: reason)
    }

    private func ask(_ action: CXCallAction, otherwise: (() -> Void)? = nil) {
        guard known.contains(action.callUUID) else { return }
        Task {
            do { try await system.request(action) } catch {
                Logger.calls.error("система не приняла \(type(of: action), privacy: .public): \((error as NSError).code)")
                otherwise?()
            }
        }
    }

    private func update(_ name: String, _ video: Bool) -> CXCallUpdate {
        let update = CXCallUpdate()
        update.remoteHandle = CXHandle(type: .generic, value: name)
        update.localizedCallerName = name
        update.hasVideo = video
        update.supportsHolding = true
        update.supportsDTMF = false
        update.supportsGrouping = false
        update.supportsUngrouping = false
        return update
    }

    // MARK: действия от системы

    func perform(_ action: CXStartCallAction) { action.fulfill() }

    func perform(_ action: CXAnswerCallAction) async {
        guard known.contains(action.callUUID), let listener else { return action.fail() }
        await listener.screenAnswered(action.callUUID)
        action.fulfill()
    }

    func perform(_ action: CXEndCallAction) async {
        if known.remove(action.callUUID) != nil { await listener?.screenEnded(action.callUUID) }
        action.fulfill()
    }

    func perform(_ action: CXSetMutedCallAction) {
        listener?.screenMuted(action.callUUID, action.isMuted)
        action.fulfill()
    }

    func perform(_ action: CXSetHeldCallAction) {
        held = action.isOnHold ? action.callUUID : nil
        listener?.screenHeld(action.callUUID, action.isOnHold)
        action.fulfill()
    }

    func sound(_ on: Bool) { listener?.screenSound(on) }

    /// Чужих звонков больше нет. Если сотовый положил собеседник, а не мы, наш система оставляет на удержании.
    func isAlone() {
        if let held { ask(CXSetHeldCallAction(call: held, onHold: false)) }
    }

    /// Система забыла все наши звонки — например, перезапустилась её служба.
    func reset() {
        known = []
        listener?.screenReset()
    }
}

/// Настоящий CallKit.
final class CallKitSystem: NSObject, PhoneSystem {
    weak var screen: SystemScreen?
    private let provider: CXProvider
    private let controller = CXCallController()
    private let others = CXCallObserver()

    override init() {
        let look = CXProviderConfiguration()
        look.supportsVideo = true
        look.maximumCallGroups = 1
        look.maximumCallsPerCallGroup = 1
        look.supportedHandleTypes = [.generic]
        look.includesCallsInRecents = false
        look.iconTemplateImageData = UIImage(named: "CallMark")?.pngData()
        provider = CXProvider(configuration: look)
        super.init()
        provider.setDelegate(self, queue: nil)
        others.setDelegate(self, queue: nil)
    }

    func report(incoming id: UUID, _ update: CXCallUpdate) async throws {
        try await withCheckedThrowingContinuation { (done: CheckedContinuation<Void, any Error>) in
            provider.reportNewIncomingCall(with: id, update: update) { @Sendable error in
                if let error { done.resume(throwing: error) } else { done.resume() }
            }
        }
    }

    func request(_ action: CXCallAction) async throws {
        try await withCheckedThrowingContinuation { (done: CheckedContinuation<Void, any Error>) in
            controller.request(CXTransaction(action: action)) { @Sendable error in
                if let error { done.resume(throwing: error) } else { done.resume() }
            }
        }
    }

    func report(_ id: UUID, updated update: CXCallUpdate) { provider.reportCall(with: id, updated: update) }

    func report(_ id: UUID, ended reason: CXCallEndedReason) { provider.reportCall(with: id, endedAt: nil, reason: reason) }

    func report(outgoing id: UUID, connecting: Bool) {
        if connecting {
            provider.reportOutgoingCall(with: id, startedConnectingAt: nil)
        } else {
            provider.reportOutgoingCall(with: id, connectedAt: nil)
        }
    }
}

extension CallKitSystem: CXCallObserverDelegate {
    func callObserver(_ observer: CXCallObserver, callChanged call: CXCall) {
        if call.hasEnded, observer.calls.allSatisfy({ $0.hasEnded || $0.isOnHold }) { screen?.isAlone() }
    }
}

/// Очередь провайдеру не указана — значит, он зовёт нас на главном потоке.
extension CallKitSystem: CXProviderDelegate {
    func providerDidReset(_ provider: CXProvider) { screen?.reset() }
    func provider(_ provider: CXProvider, perform action: CXStartCallAction) { screen?.perform(action) }
    func provider(_ provider: CXProvider, perform action: CXAnswerCallAction) { Task { await screen?.perform(action) } }
    func provider(_ provider: CXProvider, perform action: CXEndCallAction) { Task { await screen?.perform(action) } }
    func provider(_ provider: CXProvider, perform action: CXSetMutedCallAction) { screen?.perform(action) }
    func provider(_ provider: CXProvider, perform action: CXSetHeldCallAction) { screen?.perform(action) }
    func provider(_ provider: CXProvider, didActivate audioSession: AVAudioSession) { screen?.sound(true) }
    func provider(_ provider: CXProvider, didDeactivate audioSession: AVAudioSession) { screen?.sound(false) }
}
