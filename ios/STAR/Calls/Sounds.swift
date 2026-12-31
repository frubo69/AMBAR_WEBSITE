import AVFAudio
import Foundation
import os

/// Гудки звонка — те же ноты, что `Tones` в vendor/ambar-call.js: синус, мягкое начало и конец.
nonisolated enum Tone: String, CaseIterable, Sendable {
    case ringback    // длинный — у собеседника звонит
    case ring        // входящий, когда системного экрана нет
    case rejoin      // тихая пара нот, пока связь собирается заново
    case back        // связь вернулась
    case busy        // занято
    case fail        // не соединилось
    case bye         // конец разговора

    struct Note: Equatable, Sendable {
        let at: Double, pitch: Double, length: Double, gain: Double
        init(_ at: Double, _ pitch: Double, _ length: Double, _ gain: Double) {
            (self.at, self.pitch, self.length, self.gain) = (at, pitch, length, gain)
        }
    }

    var notes: [Note] {
        switch self {
        case .ringback: [Note(0, 425, 1, 0.10)]
        case .ring: [Note(0, 620, 0.34, 0.2), Note(0.54, 620, 0.34, 0.2)]
        case .rejoin: [Note(0, 392, 0.16, 0.08), Note(0.23, 311, 0.16, 0.08)]
        case .back: [Note(0, 523, 0.12, 0.11), Note(0.14, 698, 0.16, 0.11)]
        case .busy: [Note(0, 425, 0.35, 0.13), Note(0.7, 425, 0.35, 0.13), Note(1.4, 425, 0.35, 0.13)]
        case .fail: [Note(0, 480, 0.2, 0.12), Note(0.24, 360, 0.34, 0.12)]
        case .bye: [Note(0, 330, 0.26, 0.11)]
        }
    }

    /// Через сколько секунд повторяется; nil — звучит один раз.
    var cycle: Double? {
        switch self {
        case .ringback: 5
        case .ring: 3
        case .rejoin: 2
        case .back, .busy, .fail, .bye: nil
        }
    }

    var length: Double { notes.map { $0.at + $0.length }.max() ?? 0 }

    /// Звук целиком, одним кругом: 16 бит, один канал.
    func samples(rate: Double = 24_000) -> [Int16] {
        var out = [Int16](repeating: 0, count: Int((cycle ?? length + 0.02) * rate))
        for note in notes {
            let start = Int(note.at * rate), count = Int(note.length * rate)
            let attack = 0.018 * rate, release = 0.035 * rate
            for i in 0..<count where start + i < out.count {
                let edge = min(1, min(Double(i) / attack, Double(count - i) / release))
                out[start + i] = Int16(sin(2 * .pi * note.pitch * Double(i) / rate) * note.gain * edge * 32_767)
            }
        }
        return out
    }

    func wav(rate: Double = 24_000) -> Data {
        let pcm = samples(rate: rate)
        var data = Data()
        func put(_ text: String) { data.append(contentsOf: text.utf8) }
        func put(_ value: some FixedWidthInteger) { withUnsafeBytes(of: value.littleEndian) { data.append(contentsOf: $0) } }
        put("RIFF"); put(UInt32(36 + pcm.count * 2)); put("WAVEfmt ")
        put(UInt32(16)); put(UInt16(1)); put(UInt16(1)); put(UInt32(rate)); put(UInt32(rate * 2)); put(UInt16(2)); put(UInt16(16))
        put("data"); put(UInt32(pcm.count * 2))
        for sample in pcm { put(sample) }
        return data
    }
}

/// Кто играет гудки. Включают и выключают звук не они: в звонке им ведает система.
protocol Sounds: AnyObject {
    /// Звук включён: можно играть. До этого повторяющийся гудок ждёт своей очереди.
    var isOn: Bool { get set }
    func loop(_ tone: Tone)
    /// Сыграть один раз. Возвращает, сколько он будет звучать; звук выключен — нисколько.
    func once(_ tone: Tone) -> Duration
    func stop()
}

final class PhoneSounds: Sounds {
    private var player: AVAudioPlayer?
    private var looping: Tone?
    private var ready: [Tone: Data] = [:]

    var isOn = false {
        didSet {
            guard isOn != oldValue else { return }
            if isOn, let looping { play(looping) } else if !isOn { player = nil }
        }
    }

    func loop(_ tone: Tone) {
        guard looping != tone else { return }
        looping = tone
        player = nil
        if isOn { play(tone) }
    }

    func once(_ tone: Tone) -> Duration {
        stop()
        guard isOn else { return .zero }
        play(tone)
        return .seconds(tone.length)
    }

    func stop() {
        looping = nil
        player?.stop()
        player = nil
    }

    private func play(_ tone: Tone) {
        let data = ready[tone] ?? tone.wav()
        ready[tone] = data
        do {
            let player = try AVAudioPlayer(data: data)
            player.numberOfLoops = tone.cycle == nil ? 0 : -1
            player.play()
            self.player = player
        } catch {
            Logger.calls.error("гудок не заиграл: \(error.localizedDescription, privacy: .public)")
        }
    }
}

nonisolated extension Logger {
    static let calls = Logger(subsystem: "team.ambar.star", category: "calls")
}
