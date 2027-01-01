#if STAND
import AVFoundation
import UIKit

/// Микрофон стенда: «речь» сочиняет сам — слоги с паузами, поверх тихого шума. Микрофон мака не трогаем.
final class StandEar: Ear {
    static var allowed: Bool? = true
    /// Настоящая речь файлом: сорок восемь тысяч, один канал, 16 бит — без заголовка.
    static var speech: [Int16] = []
    private(set) static var log: [String] = []
    private var timer: Timer?
    private var hear: ([Int16], Double) -> Void = { _, _ in }
    private var given = 0, began = 0.0
    var onBreak: () -> Void = {}

    var isAllowed: Bool? { Self.allowed }
    func ask() async -> Bool {
        Self.log.append("вопрос")
        Self.allowed = true
        return true
    }

    func open(_ hear: @escaping @MainActor ([Int16], Double) -> Void) async -> Bool {
        Self.log.append("микрофон")
        try? await Task.sleep(for: .seconds(0.12))           // настоящий открывается не сразу
        self.hear = hear
        began = ProcessInfo.processInfo.systemUptime
        given = 0
        let timer = Timer(timeInterval: 0.01, repeats: true) { [weak self] _ in MainActor.assumeIsolated { self?.give() } }
        RunLoop.main.add(timer, forMode: .common)
        self.timer = timer
        return true
    }

    private func give() {
        let due = Int((ProcessInfo.processInfo.systemUptime - began) * Double(Tape.rate)), count = due - given
        guard count > 0 else { return }
        let at = began + Double(given) / Double(Tape.rate)
        hear((given..<due).map { Self.isTicking ? Self.beep(began + Double($0) / Double(Tape.rate)) : Self.sample($0) }, at)
        given = due
    }

    /// Для сверки звука с картинкой: в начале каждой секунды часов телефона — писк, а камера в тот же миг белая.
    static var isTicking = false
    static func isBeat(_ time: Double) -> Bool { time - time.rounded(.down) < 0.1 }
    private static func beep(_ time: Double) -> Int16 { isBeat(time) ? Int16(16000 * sin(time * 2 * .pi * 1000)) : 0 }

    static func sample(_ at: Int) -> Int16 {
        if !speech.isEmpty { return speech[at % speech.count] }
        let time = Double(at) / Double(Tape.rate)
        let word = max(0, sin(time * 2 * .pi * 0.45)) , syllable = 0.35 + 0.65 * abs(sin(time * 2 * .pi * 2.6))
        let voice = sin(time * 2 * .pi * 160) * 0.6 + sin(time * 2 * .pi * 480) * 0.3 + sin(time * 2 * .pi * 1250) * 0.1
        return Int16(9000 * word * syllable * voice + Double.random(in: -60...60))
    }

    func close() async {
        guard timer != nil else { return }
        Self.log.append("тишина")
        give()
        timer?.invalidate()
        timer = nil
        try? await Task.sleep(for: .seconds(0.02))
    }
}

/// Прослушивание без звука: часы идут, динамик молчит.
final class StandPlayback: Playback {
    private let length: Double
    private var from = 0.0, began: Double?
    private var end: Timer?
    var onEnd: () -> Void = {}

    init(_ wav: Data) { length = Double(max(0, wav.count - 44)) / 2 / Double(Tape.rate) }

    private var now: Double { ProcessInfo.processInfo.systemUptime }
    var isPlaying: Bool { began != nil }
    var time: Double {
        get { min(length, from + (began.map { now - $0 } ?? 0)) }
        set {
            from = newValue
            if began != nil { play() }
        }
    }

    func play() {
        end?.invalidate()
        began = now
        let timer = Timer(timeInterval: max(0.01, length - from), repeats: false) { [weak self] _ in
            MainActor.assumeIsolated {
                self?.pause()
                self?.onEnd()
            }
        }
        RunLoop.main.add(timer, forMode: .common)
        end = timer
    }

    func pause() {
        from = time
        began = nil
        end?.invalidate()
    }
}

/// Камера стенда для кружка: рисует кадры сама. Видно, что картинка едет, где у неё верх и который кадр.
final class StandEye: Eye {
    static var allowed: Bool? = true
    let view = UIView()
    private(set) var isFront = true
    var onBreak: () -> Void = {}
    private var timer: Timer?, see: (@Sendable (CVPixelBuffer, Double) -> Void)?
    private var count = 0, times = 1.0, isLit = false
    private var waits: [CheckedContinuation<Bool, Never>] = []
    private static let size = CGSize(width: 360, height: 640)

    init() {
        view.layer.contentsGravity = .resizeAspectFill
        view.clipsToBounds = true
    }

    var isAllowed: Bool? { Self.allowed }
    func ask() async -> Bool {
        StandEar.note("вопрос о камере")
        Self.allowed = true
        return true
    }

    func open(_ see: @escaping @Sendable (CVPixelBuffer, Double) -> Void) async -> Bool {
        StandEar.note("камера")
        self.see = see
        try? await Task.sleep(for: .seconds(0.4))            // настоящая просыпается не сразу
        run()
        return await withCheckedContinuation { waits.append($0) }
    }

    private func run() {
        let timer = Timer(timeInterval: 1 / 30, repeats: true) { [weak self] _ in MainActor.assumeIsolated { self?.draw() } }
        RunLoop.main.add(timer, forMode: .common)
        self.timer = timer
    }

    func close() {
        guard timer != nil else { return }
        StandEar.note("камера спит")
        timer?.invalidate()
        (timer, see) = (nil, nil)
    }

    func flip() async {
        StandEar.note("другая камера")
        timer?.invalidate()
        isFront.toggle()
        times = 1
        try? await Task.sleep(for: .seconds(0.3))
        guard see != nil else { return }
        run()
        _ = await withCheckedContinuation { waits.append($0) }
    }

    func zoom(_ times: Double, isDone: Bool) { self.times = max(1, times) }
    func light(_ isOn: Bool) {
        isLit = isOn
        StandEar.note(isOn ? "фонарик" : "фонарик погас")
    }

    private func draw() {
        let time = ProcessInfo.processInfo.systemUptime, size = Self.size
        var frame: CVPixelBuffer?
        CVPixelBufferCreate(nil, Int(size.width), Int(size.height), kCVPixelFormatType_32BGRA,
                            [kCVPixelBufferIOSurfacePropertiesKey: [:], kCVPixelBufferCGBitmapContextCompatibilityKey: true] as CFDictionary, &frame)
        guard let frame else { return }
        CVPixelBufferLockBaseAddress(frame, [])
        guard let page = CGContext(data: CVPixelBufferGetBaseAddress(frame), width: Int(size.width), height: Int(size.height), bitsPerComponent: 8,
                                   bytesPerRow: CVPixelBufferGetBytesPerRow(frame), space: CGColorSpaceCreateDeviceRGB(),
                                   bitmapInfo: CGImageAlphaInfo.premultipliedFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue) else { return }
        page.translateBy(x: 0, y: size.height)
        page.scaleBy(x: 1, y: -1)
        UIGraphicsPushContext(page)
        let isBeat = StandEar.isTicking && StandEar.isBeat(time)
        (isBeat ? .white : UIColor(rgb: isFront ? 0x4C4A82 : 0x357778)).setFill()
        page.fill(CGRect(origin: .zero, size: size))
        if !StandEar.isTicking {
            UIColor(rgb: isFront ? 0x6B66B0 : 0x4C9C90).setFill()
            page.fill(CGRect(x: 0, y: 0, width: size.width, height: size.height / 2))
            let side = 70 * times, x = size.width / 2 + 90 * sin(time * 2.2)
            UIColor(rgb: 0xF2C230).setFill()
            page.fillEllipse(in: CGRect(x: x - side / 2, y: size.height / 2 - side / 2, width: side, height: side))
            NSAttributedString(string: String(format: "%d", count), attributes: [.font: UIFont.monospacedDigitSystemFont(ofSize: 34, weight: .bold), .foregroundColor: UIColor.white])
                .draw(at: CGPoint(x: 120, y: 190))
        }
        UIGraphicsPopContext()
        view.layer.contents = page.makeImage()
        CVPixelBufferUnlockBaseAddress(frame, [])
        count += 1
        see?(frame, time)
        waits.forEach { $0.resume(returning: true) }
        waits = []
    }
}

extension Studio {
    static let stand = Studio(ear: { StandEar() }, eye: { StandEye() }, tone: { StandPlayback($0) }, isSilent: true,
                              listen: { StandEar.note("слушаем") }, leave: { StandEar.note($0 ? "вернул звук в кармане" : "вернул звук") })
}

extension StandEar {
    static func note(_ word: String) { log.append(word) }
}
#endif
