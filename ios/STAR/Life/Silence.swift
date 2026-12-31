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

final class SilentTrack: Silence {
    private let later: any Later
    private var player: AVAudioPlayer?
    private var isKept = false, isYielded = false
    private var check: Delayed?
    /// Без звука система усыпит приложение через секунды. Отсрочка — чтобы успеть заиграть снова.
    private var grace = UIBackgroundTaskIdentifier.invalid

    init(later: any Later) {
        self.later = later
        let bell = NotificationCenter.default
        // Телефонный разговор, будильник, Siri: дорожка умолкает, после них — снова наша. Совет системы
        // «продолжать не стоит» не слушаем: он для музыки.
        bell.addObserver(forName: AVAudioSession.interruptionNotification, object: nil, queue: .main) { [weak self] note in
            let hasEnded = note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt == AVAudioSession.InterruptionType.ended.rawValue
            MainActor.assumeIsolated { hasEnded ? self?.play() : self?.wait() }
        }
        bell.addObserver(forName: AVAudioSession.mediaServicesWereResetNotification, object: nil, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated {
                self?.player = nil
                self?.play()
            }
        }
    }

    var isPlaying: Bool { player?.isPlaying ?? false }

    func keep() {
        isKept = true
        play()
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
        player?.stop()
        letGo()
    }

    private func play() {
        guard isKept, !isYielded else { return }
        guard isPlaying || start() else { return wait() }
        letGo()
        again(in: 15)
    }

    private func wait() {
        guard isKept, !isYielded else { return }
        hold()
        again(in: 2)
    }

    private func again(in seconds: Double) {
        check?.cancel()
        check = later.after(seconds) { [weak self] in self?.play() }
    }

    private func start() -> Bool {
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

    private func hold() {
        guard grace == .invalid else { return }
        grace = UIApplication.shared.beginBackgroundTask { [weak self] in self?.letGo() }
    }

    private func letGo() {
        guard grace != .invalid else { return }
        UIApplication.shared.endBackgroundTask(grace)
        grace = .invalid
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
