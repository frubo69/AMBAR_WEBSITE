import AVFAudio
import LiveKitWebRTC
import os

/// Звуковая сессия телефона. Включения она считает, и счёт у неё общий с WebRTC: он включает звук и сам.
nonisolated protocol PhoneSound: AnyObject {
    var isActive: Bool { get }
    /// WebRTC можно играть и записывать.
    var isAudioEnabled: Bool { get set }
    /// Включить или выключить со счётом.
    func turn(_ on: Bool) throws
    /// Включила или выключила система.
    func turned(_ on: Bool)
    /// Выключить, не глядя на счёт.
    func shut(telling others: Bool) throws
}

nonisolated extension LKRTCAudioSession: PhoneSound {
    func turn(_ on: Bool) throws {
        lockForConfiguration()
        defer { unlockForConfiguration() }
        try setActive(on)
    }

    func turned(_ on: Bool) { on ? audioSessionDidActivate(session) : audioSessionDidDeactivate(session) }

    func shut(telling others: Bool) throws {
        try session.setActive(false, options: others ? .notifyOthersOnDeactivation : [])
    }
}

/// Кто включил звук звонка: система, мы или оба. Каждое включение надо вернуть ровно один раз, иначе после звонка звук
/// не выключится. Живёт в одной очереди.
nonisolated final class Power: @unchecked Sendable {
    private let sound: any PhoneSound
    private var isBySystem = false, isOurs = false

    init(_ sound: any PhoneSound) { self.sound = sound }

    /// Приложение жило на беззвучной дорожке, и звук телефона уже включён. Включённый система второй раз не включает и
    /// `didActivate` не присылает — выключаем, чтобы звонок начался с чистого.
    func clear() {
        if !isBySystem, !isOurs { shut(telling: false) }
    }

    func activated() -> Int? {
        if !isBySystem {
            // Включали раньше системы: начатое без неё могло и не зазвучать — начинаем заново.
            sound.isAudioEnabled = false
            sound.turned(true)
            isBySystem = true
        }
        sound.isAudioEnabled = true
        return nil
    }

    /// Возвращает код отказа.
    func activate() -> Int? { isBySystem || isOurs ? nil : take() }

    /// Разговор отложен ради другого звонка.
    func hush() { sound.isAudioEnabled = false }

    /// Звук пропал: после сотового звонка или Siri его возвращает библиотека, но не всегда ей это удаётся.
    func resume() -> Int? {
        if !sound.isActive {
            if isOurs, turn(false) == nil { isOurs = false }
            if !isOurs { return take() }
        }
        sound.isAudioEnabled = true
        return nil
    }

    func off() {
        sound.isAudioEnabled = false
        guard isBySystem || isOurs else { return }
        if isBySystem { sound.turned(false) }
        if isOurs { _ = turn(false) }
        (isBySystem, isOurs) = (false, false)
        // Сама библиотека выключает не всегда: последним она может считать не наше включение. Система уже выключила —
        // вызов ничего не меняет.
        shut(telling: true)
    }

    private func take() -> Int? {
        sound.isAudioEnabled = false                        // прошлая попытка могла не удаться и библиотеке
        let refusal = turn(true)
        isOurs = refusal == nil
        sound.isAudioEnabled = true
        return refusal
    }

    private func turn(_ on: Bool) -> Int? {
        do { try sound.turn(on) } catch {
            let code = (error as NSError).code
            Logger.calls.error("звук не \(on ? "включился" : "вернулся", privacy: .public): \(code)")
            return code
        }
        return nil
    }

    private func shut(telling others: Bool) {
        do { try sound.shut(telling: others) } catch {
            Logger.calls.error("звук не выключился: \((error as NSError).code)")
        }
    }
}
