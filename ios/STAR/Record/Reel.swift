import Accelerate
import AudioToolbox
import AVFoundation
import UIKit
import VideoToolbox

/// Кусок картинки кружка: сжимается на ходу. Кадры приходят с очереди камеры, время — по часам телефона.
nonisolated final class Reel: @unchecked Sendable {
    static let side = 480
    /// Минута вместе со звуком — восемь с половиной мегабайт: сервер берёт десять.
    private static var look: [String: Any] {
        [
            AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: side, AVVideoHeightKey: side,
            AVVideoScalingModeKey: AVVideoScalingModeResizeAspectFill,
            AVVideoCompressionPropertiesKey: [
                AVVideoAverageBitRateKey: 1_000_000, AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel,
                AVVideoMaxKeyFrameIntervalDurationKey: 1, AVVideoAllowFrameReorderingKey: false,
            ],
        ]
    }

    let place = Documents.place("Кружок.mov")
    private let gate = NSLock()
    private let writer: AVAssetWriter, input: AVAssetWriterInput, ramp: AVAssetWriterInputPixelBufferAdaptor
    private var from = Double.infinity, first: Double?, last = -Double.infinity, isShut = false
    private var frame: CVPixelBuffer?

    /// `isLive` — кадры идут с камеры и ждать не могут.
    private init?(isLive: Bool) {
        guard let writer = try? AVAssetWriter(outputURL: place, fileType: .mov) else { return nil }
        self.writer = writer
        input = AVAssetWriterInput(mediaType: .video, outputSettings: Self.look)
        input.expectsMediaDataInRealTime = isLive
        ramp = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input)
        guard writer.canAdd(input) else { return nil }
        writer.add(input)
        // Телефон заблокируют посреди съёмки — система оборвёт файл. Написанный по секунде, он читается и оборванным.
        if isLive { writer.movieFragmentInterval = Self.time(1) }
        guard writer.startWriting() else { return nil }
    }

    /// Готовить сжатие — десятки миллисекунд: не на главном потоке.
    @concurrent static func make(isLive: Bool = true) async -> Reel? { Reel(isLive: isLive) }

    /// Миг первого записанного кадра.
    var origin: Double? { gate.withLock { first } }

    /// Писать с этого мига. Всё, что раньше, — разбег камеры.
    func start(_ at: Double) { gate.withLock { from = at } }

    func add(_ frame: CVPixelBuffer, _ at: Double) {
        gate.withLock {
            guard !isShut else { return }
            self.frame = frame
            guard at >= from, at > last, input.isReadyForMoreMediaData else { return }
            if first == nil {
                first = at
                writer.startSession(atSourceTime: Self.time(at))
            }
            if ramp.append(frame, withPresentationTime: Self.time(at)) { last = at }
        }
    }

    /// Уже снятое — кадр за кадром, ни одного не роняя.
    func pour(_ frame: CVPixelBuffer, _ at: Double) async {
        while !input.isReadyForMoreMediaData, writer.status == .writing { try? await Task.sleep(for: .milliseconds(2)) }
        add(frame, at)
    }

    /// Дописать файл. Ответ — с какого и по какой миг в нём картинка.
    func close() async -> ClosedRange<Double>? {
        let range = gate.withLock { () -> ClosedRange<Double>? in
            isShut = true
            guard let first else { return nil }
            let end = max(first, last) + 1 / 30
            writer.endSession(atSourceTime: Self.time(end))
            input.markAsFinished()
            return first...end
        }
        guard let range else {
            writer.cancelWriting()
            return nil
        }
        await writer.finishWriting()
        guard writer.status != .completed else { return range }
        Log.life.error("кружок: кусок не дописан: \((self.writer.error as NSError?)?.code ?? 0)")
        let length = await Self.length(place)
        return length > 0 ? range.lowerBound...range.lowerBound + length : nil
    }

    /// Сколько секунд файла читается.
    static func length(_ place: URL) async -> Double {
        let file = AVURLAsset(url: place)
        guard let track = try? await file.loadTracks(withMediaType: .video).first, let range = try? await track.load(.timeRange) else { return 0 }
        return withExtendedLifetime(file) { max(0, range.end.seconds) }
    }

    /// Последний кадр: он замирает в круге и улетает в сообщение.
    func shot() -> CGImage? { gate.withLock({ frame }).flatMap(Self.square) }

    /// Середина кадра, как её видно в круге. Считает процессор: видеочип первую такую картинку делает треть секунды — собирает
    /// свою программу, и экран всё это время стоит. Цвета — как в кадре, без пересчёта: иначе замерший кадр светлее живого.
    static func square(_ frame: CVPixelBuffer) -> CGImage? {
        var whole: CGImage?
        VTCreateCGImageFromCVPixelBuffer(frame, options: nil, imageOut: &whole)
        guard let whole, let sheet = sheet(side) else { return nil }
        let wide = Double(whole.width), tall = Double(whole.height), scale = Double(side) / max(1, min(wide, tall))
        sheet.draw(whole.copy(colorSpace: paint) ?? whole, in: CGRect(x: (Double(side) - wide * scale) / 2, y: (Double(side) - tall * scale) / 2,
                                                                     width: wide * scale, height: tall * scale))
        return sheet.makeImage()
    }

    /// Та же картинка мутной: узнать место можно, разглядеть — нет.
    static func haze(_ picture: CGImage) -> CGImage? {
        let side = 60
        guard let sharp = sheet(side), let soft = sheet(side) else { return nil }
        sharp.draw(picture, in: CGRect(x: 0, y: 0, width: side, height: side))
        func dots(_ sheet: CGContext) -> vImage_Buffer {
            vImage_Buffer(data: sheet.data, height: vImagePixelCount(side), width: vImagePixelCount(side), rowBytes: sheet.bytesPerRow)
        }
        var from = dots(sharp), to = dots(soft)
        vImageTentConvolve_ARGB8888(&from, &to, nil, 0, 0, 15, 15, nil, vImage_Flags(kvImageEdgeExtend))
        return soft.makeImage()
    }

    private static let paint = CGColorSpace(name: CGColorSpace.sRGB) ?? CGColorSpaceCreateDeviceRGB()
    private static func sheet(_ side: Int) -> CGContext? {
        let sheet = CGContext(data: nil, width: side, height: side, bitsPerComponent: 8, bytesPerRow: 0, space: paint,
                              bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)
        sheet?.interpolationQuality = .medium
        return sheet
    }

    static func time(_ seconds: Double) -> CMTime { CMTime(seconds: seconds, preferredTimescale: 1_000_000) }
}

/// Снятый кусок и что от него осталось.
nonisolated struct Film: Sendable, Equatable {
    let place: URL
    /// Вся картинка в файле.
    let whole: ClosedRange<Double>
    var part: ClosedRange<Double>
    var length: Double { part.upperBound - part.lowerBound }
    /// Ничего не отрезано: такой файл уходит, как снят.
    var isWhole: Bool { part.lowerBound - whole.lowerBound < 0.001 && whole.upperBound - part.upperBound < 0.1 }

    /// Оставить от склейки кусок.
    static func cut(_ films: [Film], to part: ClosedRange<Double>) -> [Film] {
        var at = 0.0
        return films.compactMap { film in
            defer { at += film.length }
            let from = max(part.lowerBound, at) - at, to = min(part.upperBound, at + film.length) - at
            guard to - from > 0.02 else { return nil }
            var left = film
            left.part = film.part.lowerBound + from...film.part.lowerBound + to
            return left
        }
    }

    /// Куски картинки подряд и под ними звук.
    static func join(_ films: [Film], sound: URL?) async throws -> AVMutableComposition {
        let whole = AVMutableComposition()
        func add(_ place: URL, _ type: AVMediaType, to lane: AVMutableCompositionTrack?, at: CMTime, _ range: (CMTimeRange) -> CMTimeRange) async throws -> CMTime {
            // Дорожка держит свой файл слабо: отпустишь его раньше времени — и склейка пуста.
            let file = AVURLAsset(url: place)
            guard let lane, let track = try await file.loadTracks(withMediaType: type).first else { throw CocoaError(.fileReadCorruptFile) }
            let range = range(try await track.load(.timeRange))
            try withExtendedLifetime(file) { try lane.insertTimeRange(range, of: track, at: at) }
            return at + range.duration
        }
        let picture = whole.addMutableTrack(withMediaType: .video, preferredTrackID: kCMPersistentTrackID_Invalid)
        var at = CMTime.zero
        for film in films {
            let wish = CMTimeRange(start: Reel.time(film.part.lowerBound), end: Reel.time(film.isWhole ? film.whole.upperBound : film.part.upperBound))
            at = try await add(film.place, .video, to: picture, at: at) { $0.intersection(wish) }
        }
        if let sound {
            let voice = whole.addMutableTrack(withMediaType: .audio, preferredTrackID: kCMPersistentTrackID_Invalid)
            let lead = lead(sound)
            _ = try await add(sound, .audio, to: voice, at: .zero) { CMTimeRange(start: $0.start + lead, duration: min($0.duration - lead, at)) }
        }
        return whole
    }

    /// Разбег кодировщика — тишина перед звуком. Сам файл о ней помнит, а при склейке она стала бы слышна: голос отстал бы от губ.
    private static func lead(_ sound: URL) -> CMTime {
        var file: AudioFileID?
        guard AudioFileOpenURL(sound as CFURL, .readPermission, 0, &file) == noErr, let file else { return .zero }
        defer { AudioFileClose(file) }
        var info = AudioFilePacketTableInfo(), size = UInt32(MemoryLayout<AudioFilePacketTableInfo>.size)
        guard AudioFileGetProperty(file, kAudioFilePropertyPacketTableInfo, &size, &info) == noErr else { return .zero }
        return CMTime(value: CMTimeValue(info.mPrimingFrames), timescale: CMTimeScale(Tape.rate))
    }

    /// Кадры из середины равных долей.
    @concurrent static func pictures(_ films: [Film], _ count: Int, _ side: Double) async -> [CGImage] {
        guard count > 0, let film = try? await join(films, sound: nil) else { return [] }
        let eye = AVAssetImageGenerator(asset: film)
        eye.maximumSize = CGSize(width: side, height: side)
        eye.requestedTimeToleranceBefore = Reel.time(0.2)
        eye.requestedTimeToleranceAfter = Reel.time(0.2)
        guard let length = try? await film.load(.duration).seconds else { return [] }
        var pictures: [CGImage] = []
        for at in 0..<count {
            let picture = try? await eye.image(at: Reel.time((Double(at) + 0.5) / Double(count) * length)).image
            if let picture = picture ?? pictures.last { pictures.append(picture) }
        }
        return pictures
    }

    /// Готовый файл. Картинку сжимаем второй раз, только если её резали или склеивали: иначе отрезанное уехало бы вместе
    /// с кружком, спрятанным в файле.
    @concurrent static func press(_ films: [Film], sound: URL) async -> URL? {
        do {
            let isAsShot = films.count == 1 && films[0].isWhole, film = isAsShot ? films[0] : try await recast(films)
            defer { if !isAsShot { Documents.forget(film.place) } }
            let whole = try await join([film], sound: sound), place = Documents.place("Кружок.mp4")
            guard let work = AVAssetExportSession(asset: whole, presetName: AVAssetExportPresetPassthrough) else { return nil }
            try await work.export(to: place, as: .mp4)
            return place
        } catch {
            Log.life.error("кружок: файл не собрался: \((error as NSError).code)")
            return nil
        }
    }

    private static func recast(_ films: [Film]) async throws -> Film {
        let whole = try await join(films, sound: nil), reader = try AVAssetReader(asset: whole)
        guard let track = try await whole.loadTracks(withMediaType: .video).first, let reel = await Reel.make(isLive: false) else { throw CocoaError(.fileWriteUnknown) }
        let frames = AVAssetReaderTrackOutput(track: track, outputSettings: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange])
        frames.alwaysCopiesSampleData = false
        reader.add(frames)
        reader.startReading()
        reel.start(0)
        while let next = frames.copyNextSampleBuffer() {
            if let frame = next.imageBuffer { await reel.pour(frame, max(0, next.presentationTimeStamp.seconds)) }
        }
        guard reader.status == .completed, let range = await reel.close() else { throw reader.error ?? CocoaError(.fileWriteUnknown) }
        let length = range.upperBound - range.lowerBound
        return Film(place: reel.place, whole: 0...length, part: 0...length)
    }
}

/// Прослушивание кружка: крутится по кругу и сначала молчит.
final class RoundPlayback: Playback {
    let view = Screen()
    private let player: AVPlayer, isSilent: Bool
    private let look = AVPlayerItemVideoOutput(pixelBufferAttributes: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA])
    private var frame: CVPixelBuffer?
    private var watch: [any NSObjectProtocol] = [], ready: NSKeyValueObservation?
    /// Куда перематываем: следующий прыжок ждёт прежнего, иначе картинка под пальцем замрёт.
    private var aim: Double?, isSeeking = false
    var onEnd: () -> Void = {}
    /// Первый кадр на месте.
    var onReady: () -> Void = {}

    init(_ film: AVAsset, isSilent: Bool) {
        let item = AVPlayerItem(asset: film)
        item.add(look)
        player = AVPlayer(playerItem: item)
        self.isSilent = isSilent
        player.isMuted = true
        if isSilent { player.volume = 0 }
        player.actionAtItemEnd = .none
        player.automaticallyWaitsToMinimizeStalling = false
        view.picture.player = player
        view.picture.videoGravity = .resizeAspectFill
        view.isUserInteractionEnabled = false
        watch.append(NotificationCenter.default.addObserver(forName: AVPlayerItem.didPlayToEndTimeNotification, object: item, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated { self?.onEnd() }
        })
        ready = view.picture.observe(\.isReadyForDisplay, options: [.initial, .new]) { [weak self] picture, _ in
            guard picture.isReadyForDisplay else { return }
            DispatchQueue.main.async { MainActor.assumeIsolated { self?.onReady() } }
        }
    }

    isolated deinit { watch.forEach(NotificationCenter.default.removeObserver) }

    var isMuted: Bool {
        get { player.isMuted }
        set { player.isMuted = newValue || isSilent }
    }

    var isPlaying: Bool { player.rate > 0 }
    func play() { player.play() }
    func pause() { player.pause() }

    var time: Double {
        get { aim ?? player.currentTime().seconds }
        set {
            aim = newValue
            chase()
        }
    }

    private func chase() {
        guard !isSeeking, let aim else { return }
        isSeeking = true
        player.seek(to: Reel.time(aim), toleranceBefore: .zero, toleranceAfter: .zero) { [weak self] _ in
            DispatchQueue.main.async { MainActor.assumeIsolated { self?.landed(aim) } }
        }
    }

    private func landed(_ place: Double) {
        isSeeking = false
        if aim == place { aim = nil } else { chase() }
    }

    /// Перед каждым кадром экрана — запомнить тот, что виден: плеер отдаёт его один раз.
    func keep() {
        let now = player.currentTime()
        var shown = CMTime.zero
        if look.hasNewPixelBuffer(forItemTime: now), let new = look.copyPixelBuffer(forItemTime: now, itemTimeForDisplay: &shown) { frame = new }
    }

    /// Кадр, который сейчас виден.
    func shot() -> CGImage? {
        keep()
        return frame.flatMap(Reel.square)
    }

    final class Screen: UIView {
        override class var layerClass: AnyClass { AVPlayerLayer.self }
        var picture: AVPlayerLayer { layer as! AVPlayerLayer }
    }
}
