import AVFoundation
import UIKit

/// Беззвучная дорожка держит приложение живым в кармане: пока что-то играет, система его не усыпляет.
protocol Silence: AnyObject {
    /// Ушли с экрана — играть.
    func keep()
    /// Вернулись — не нужно.
    func rest()
    /// Звук забирает звонок. И отдаёт.
    func yield()
    func resume()
}

/// Чем играет дорожка.
protocol Horn: AnyObject {
    var isPlaying: Bool { get }
    /// Включить звук телефона и заиграть. Уже играет — не помеха.
    func play() -> Bool
    func stop()
    /// Телефон перезапустил свой звук: прежнее больше не заиграет.
    func renew()
}

final class SilentTrack: Silence {
    private let later: any Later, horn: any Horn
    private var isKept = false, isYielded = false
    private var check: Delayed?
    /// Без звука система усыпит приложение через секунды. Отсрочка — чтобы успеть заиграть снова.
    private let grace = Grace()

    init(later: any Later, horn: any Horn = PhoneHorn()) {
        self.later = later
        self.horn = horn
        let bell = NotificationCenter.default
        // Телефонный разговор, будильник, Siri: дорожка умолкает, после них — снова наша. Совет системы
        // «продолжать не стоит» не слушаем: он для музыки.
        bell.addObserver(forName: AVAudioSession.interruptionNotification, object: nil, queue: .main) { [weak self] note in
            let hasEnded = note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt == AVAudioSession.InterruptionType.ended.rawValue
            MainActor.assumeIsolated { hasEnded ? self?.play() : self?.wait() }
        }
        bell.addObserver(forName: AVAudioSession.mediaServicesWereResetNotification, object: nil, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated {
                self?.horn.renew()
                self?.play()
            }
        }
    }

    var isPlaying: Bool { horn.isPlaying }

    /// Запись, которую только что отправили, звук отдаёт не сразу и может выключить его уже после нас. Поэтому через две
    /// секунды заводим дорожку ещё раз, что бы она о себе ни думала, а до тех пор держимся на отсрочке.
    func keep() {
        isKept = true
        play()
        guard !isYielded, horn.isPlaying else { return }
        grace.hold()
        again(in: 2, isSure: false)
    }

    func rest() {
        isKept = false
        hush()
    }

    func yield() {
        isYielded = true
        hush()
    }

    func resume() {
        isYielded = false
        play()
    }

    /// Умолкает только дорожка. Звук телефона не выключаем: им уже может распоряжаться звонок или страница.
    private func hush() {
        check?.cancel()
        horn.stop()
        grace.letGo()
    }

    /// `isSure` — верим, что играет, раз дорожка так говорит.
    private func play(isSure: Bool = true) {
        guard isKept, !isYielded else { return }
        guard isSure && horn.isPlaying || horn.play() else { return wait() }
        grace.letGo()
        again(in: 15)
    }

    private func wait() {
        guard isKept, !isYielded else { return }
        grace.hold()
        again(in: 2)
    }

    private func again(in seconds: Double, isSure: Bool = true) {
        check?.cancel()
        check = later.after(seconds) { [weak self] in self?.play(isSure: isSure) }
    }
}

final class PhoneHorn: Horn {
    private var player: AVAudioPlayer?
    var isPlaying: Bool { player?.isPlaying ?? false }
    func stop() { player?.stop() }
    func renew() { player = nil }

    func play() -> Bool {
        do {
            // Поверх чужого звука: музыку человека не прерываем.
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.playback, mode: .default, options: .mixWithOthers)
            try session.setActive(true)
            let player = try player ?? AVAudioPlayer(data: Self.track)
            player.numberOfLoops = -1
            self.player = player
            if player.play() { return true }
            Log.life.error("тишина не заиграла")
        } catch {
            Log.life.error("тишина не заиграла: \((error as NSError).code)")
        }
        return false
    }

    /// Двадцать секунд нулей: WAV, 8 кГц, 16 бит, моно.
    static let track: Data = {
        let rate: UInt32 = 8000, size: UInt32 = 8000 * 2 * 20
        var file = Data("RIFF".utf8)
        func add<N: FixedWidthInteger>(_ value: N) { withUnsafeBytes(of: value.littleEndian) { file.append(contentsOf: $0) } }
        add(size + 36)
        file.append(Data("WAVEfmt ".utf8))
        add(UInt32(16))
        add(UInt16(1))                                     // PCM
        add(UInt16(1))                                     // моно
        add(rate)
        add(rate * 2)
        add(UInt16(2))
        add(UInt16(16))
        file.append(Data("data".utf8))
        add(size)
        file.append(Data(count: Int(size)))
        return file
    }()
}
