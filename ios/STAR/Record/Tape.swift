import AVFAudio

/// Записанный голос: сырой звук в памяти, 48 кГц, один канал. Две минуты — одиннадцать мегабайт.
nonisolated struct Tape: Sendable {
    static let rate = 48_000
    /// Дольше сервер не возьмёт.
    static let most = 120.0
    /// Меньше — не запись, а случайное нажатие.
    static let least = 0.5
    /// Громкость меряем сорок раз в секунду.
    private static let beat = 1200

    private(set) var sound: [Int16] = []
    private var peaks: [UInt16] = []

    var seconds: Double { Double(sound.count) / Double(Self.rate) }
    var whole: ClosedRange<Double> { 0...seconds }

    /// Громкость сейчас: обычная речь — около единицы, крик — до восьми.
    var level: Double { Double(peaks.last ?? 0) / 4000 }

    mutating func add(_ piece: [Int16]) {
        sound.append(contentsOf: piece)
        measure()
    }

    private mutating func measure() {
        while (peaks.count + 1) * Self.beat <= sound.count {
            let from = peaks.count * Self.beat
            peaks.append(sound[from..<from + Self.beat].reduce(0) { max($0, $1.magnitude) })
        }
    }

    /// Оставить кусок: дальше запись пойдёт за ним.
    mutating func cut(to part: ClosedRange<Double>) {
        let range = samples(part)
        guard range.count < sound.count else { return }
        sound = Array(sound[range])
        peaks = []
        measure()
    }

    /// Ровно столько: лишнее отрезать, недостающее — тишиной. Звук кружка кончается вместе с его картинкой.
    mutating func fit(_ seconds: Double) {
        let count = max(0, Int((seconds * Double(Self.rate)).rounded()))
        if count < sound.count { sound.removeLast(sound.count - count) } else { sound.append(contentsOf: repeatElement(0, count: count - sound.count)) }
        peaks.removeLast(max(0, peaks.count - count / Self.beat))
        measure()
    }

    private func samples(_ part: ClosedRange<Double>) -> Range<Int> {
        let from = min(sound.count, max(0, Int((part.lowerBound * Double(Self.rate)).rounded())))
        return from..<max(from, min(sound.count, Int((part.upperBound * Double(Self.rate)).rounded())))
    }

    /// Самое громкое место в каждой из долей куска.
    private func tops(_ count: Int, _ part: ClosedRange<Double>) -> [Double] {
        let range = samples(part), from = min(range.lowerBound / Self.beat, peaks.count)
        let peaks = self.peaks[from..<max(from, min(self.peaks.count, range.upperBound / Self.beat))]
        guard !peaks.isEmpty, count > 0 else { return Array(repeating: 0, count: max(0, count)) }
        return (0..<count).map { bar in
            let first = peaks.startIndex + bar * peaks.count / count
            return Double(peaks[first..<max(first + 1, peaks.startIndex + (bar + 1) * peaks.count / count)].max() ?? 0)
        }
    }

    /// Столбики от нуля до единицы. Тихая запись тоже видна, а один хлопок не прижимает остальное к полу.
    func bars(_ count: Int, _ part: ClosedRange<Double>? = nil) -> [Double] {
        let tops = tops(count, part ?? whole), full = max(2500, 1.8 * tops.reduce(0, +) / Double(max(1, count)))
        return tops.map { min(1, $0 / full) }
    }

    /// То же для сообщения — той же мерой, что у сервера: самое громкое место — единица.
    func peaks(_ count: Int, _ part: ClosedRange<Double>) -> [Double] {
        let tops = tops(count, part), full = max(1024, tops.max() ?? 0)
        return tops.map { $0 / full }
    }

    /// Кусок звука; края — пять миллисекунд плавно, без щелчка.
    private func piece(_ part: ClosedRange<Double>) -> [Int16] {
        var piece = Array(sound[samples(part)])
        let edge = min(Self.rate / 200, piece.count / 2)
        for at in 0..<edge {
            piece[at] = Int16(Int(piece[at]) * at / edge)
            piece[piece.count - 1 - at] = Int16(Int(piece[piece.count - 1 - at]) * at / edge)
        }
        return piece
    }

    /// Послушать до отправки.
    func wav() -> Data {
        let sound = piece(whole), bytes = UInt32(sound.count * 2)
        var data = Data(capacity: 44 + Int(bytes))
        func put(_ text: String) { data.append(contentsOf: text.utf8) }
        func put(_ number: UInt32) { withUnsafeBytes(of: number.littleEndian) { data.append(contentsOf: $0) } }
        func put(_ number: UInt16) { withUnsafeBytes(of: number.littleEndian) { data.append(contentsOf: $0) } }
        put("RIFF"); put(36 + bytes); put("WAVEfmt ")
        put(UInt32(16)); put(UInt16(1)); put(UInt16(1))
        put(UInt32(Self.rate)); put(UInt32(Self.rate * 2)); put(UInt16(2)); put(UInt16(16))
        put("data"); put(bytes)
        sound.withUnsafeBytes { data.append(contentsOf: $0) }
        return data
    }

    /// Файл для отправки: AAC, 128 кбит/с. `tail` — тишина следом, в секундах.
    @concurrent func save(_ part: ClosedRange<Double>, to place: URL, tail: Double = 0) async -> Bool {
        let sound = piece(part) + repeatElement(0, count: Int(tail * Double(Self.rate)))
        guard !sound.isEmpty, let form = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: Double(Self.rate), channels: 1, interleaved: true) else { return false }
        return autoreleasepool {
            do {
                let file = try AVAudioFile(forWriting: place, settings: [
                    AVFormatIDKey: kAudioFormatMPEG4AAC, AVSampleRateKey: Self.rate, AVNumberOfChannelsKey: 1, AVEncoderBitRateKey: 128_000,
                ], commonFormat: .pcmFormatInt16, interleaved: true)
                for from in stride(from: 0, to: sound.count, by: Self.rate) {
                    let count = min(Self.rate, sound.count - from)
                    guard let buffer = AVAudioPCMBuffer(pcmFormat: form, frameCapacity: AVAudioFrameCount(count)), let into = buffer.int16ChannelData else { return false }
                    sound.withUnsafeBufferPointer { into[0].update(from: $0.baseAddress! + from, count: count) }
                    buffer.frameLength = AVAudioFrameCount(count)
                    try file.write(from: buffer)
                }
                return true
            } catch { return false }
        }
    }
}
