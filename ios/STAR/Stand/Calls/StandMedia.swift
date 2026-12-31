#if STAND
import AudioToolbox
import CoreVideo
import LiveKitWebRTC
import os

/// Настоящая WebRTC с подставными голосом и камерой.
final class StandMedia: Media {
    let audio = StandAudio()
    let eyes = StandEyes()
    var micAllowed: Bool? = true
    var camAllowed: Bool? = true
    var torches: [Double] { (camera as? StandCamera)?.torches ?? [] }

    private lazy var factory: LKRTCPeerConnectionFactory = {
        LKRTCInitializeSSL()
        let factory = LKRTCPeerConnectionFactory(encoderFactory: LKRTCDefaultVideoEncoderFactory(),
                                                 decoderFactory: LKRTCDefaultVideoDecoderFactory(), audioDevice: audio)
        // Только сам мак: в домашнюю сеть стенд не ходит, и система о ней не спрашивает.
        let options = LKRTCPeerConnectionFactoryOptions()
        options.ignoreLoopbackNetworkAdapter = false
        options.ignoreWiFiNetworkAdapter = true
        options.ignoreEthernetNetworkAdapter = true
        options.ignoreCellularNetworkAdapter = true
        options.ignoreVPNNetworkAdapter = true
        options.disableNetworkMonitor = true
        factory.setOptions(options)
        return factory
    }()
    private(set) lazy var camera: any Camera = StandCamera(factory)

    /// Свой тон библиотека приняла бы за шум и вычистила.
    private static let raw = LKRTCMediaConstraints(
        mandatoryConstraints: ["googEchoCancellation": "false", "googAutoGainControl": "false",
                               "googNoiseSuppression": "false", "googHighpassFilter": "false"], optionalConstraints: nil)

    func askMic() async -> Bool { micAllowed ?? false }
    func askCam() async -> Bool { camAllowed ?? false }
    func warmUp() { _ = factory }

    private(set) var given: [JSON] = []

    func link(ice: [JSON]) -> (any Link)? {
        given = ice
        let near = ice.filter { ($0["urls"].array ?? [$0["urls"]]).allSatisfy { $0.string?.contains("127.0.0.1") == true } }
        return RTCLink(factory, ice: near, audio: Self.raw, eyes: eyes)
    }
}

/// Звуковое устройство без микрофона и колонок: «говорит» ровный тон и запоминает, что пришло.
nonisolated final class StandAudio: NSObject, LKRTCAudioDevice, @unchecked Sendable {
    private static let rate = 48_000.0, frames = 480

    private struct Inner {
        var delegate: (any LKRTCAudioDeviceDelegate)?
        var isPlaying = false, isRecording = false, isOn = false
        var pitch = 440.0
        var heard: [Int16] = []
    }
    private let inner = OSAllocatedUnfairLock(uncheckedState: Inner())
    private func peek<T>(_ path: KeyPath<Inner, T>) -> T { inner.withLockUnchecked { $0[keyPath: path] } }
    private func put<T>(_ path: WritableKeyPath<Inner, T>, _ value: T) -> Bool {
        inner.withLockUnchecked { $0[keyPath: path] = value }
        return true
    }

    /// Звук включила «система».
    var isOn: Bool {
        get { peek(\.isOn) }
        set { _ = put(\.isOn, newValue) }
    }
    /// Высота своего тона: у каждого экземпляра другая.
    var pitch: Double {
        get { peek(\.pitch) }
        set { _ = put(\.pitch, newValue) }
    }

    /// Последние секунды того, что прозвучало бы в трубке.
    func heard(seconds: Double) -> [Int16] { peek(\.heard).suffix(Int(seconds * Self.rate)) }
    func forget() { _ = put(\.heard, []) }

    var deviceInputSampleRate: Double { Self.rate }
    var inputIOBufferDuration: TimeInterval { 0.01 }
    var inputNumberOfChannels: Int { 1 }
    var inputLatency: TimeInterval { 0 }
    var deviceOutputSampleRate: Double { Self.rate }
    var outputIOBufferDuration: TimeInterval { 0.01 }
    var outputNumberOfChannels: Int { 1 }
    var outputLatency: TimeInterval { 0 }

    var isInitialized: Bool { peek(\.delegate) != nil }
    func initialize(with delegate: any LKRTCAudioDeviceDelegate) -> Bool {
        guard !isInitialized else { return true }
        _ = put(\.delegate, delegate)
        let thread = Thread { [weak self] in self?.run() }
        thread.name = "stand.audio"
        thread.qualityOfService = .userInteractive
        thread.start()
        return true
    }
    func terminateDevice() -> Bool { put(\.delegate, nil) }

    var isPlayoutInitialized: Bool { isInitialized }
    func initializePlayout() -> Bool { true }
    var isPlaying: Bool { peek(\.isPlaying) }
    func startPlayout() -> Bool { put(\.isPlaying, true) }
    func stopPlayout() -> Bool { put(\.isPlaying, false) }

    var isRecordingInitialized: Bool { isInitialized }
    func initializeRecording() -> Bool { true }
    var isRecording: Bool { peek(\.isRecording) }
    func startRecording() -> Bool { put(\.isRecording, true) }
    func stopRecording() -> Bool { put(\.isRecording, false) }

    /// Каждые десять миллисекунд — кусок звука туда и кусок обратно, как у настоящего устройства.
    private func run() {
        var next = DispatchTime.now().uptimeNanoseconds
        var phase = 0.0
        var stamp = AudioTimeStamp()
        stamp.mFlags = [.sampleTimeValid, .hostTimeValid]
        var chunk = [Int16](repeating: 0, count: Self.frames)
        while true {
            next += 10_000_000
            let now = DispatchTime.now().uptimeNanoseconds
            if next > now { usleep(UInt32((next - now) / 1000)) } else if now - next > 200_000_000 { next = now }

            let device = inner.withLockUnchecked { $0 }
            guard let delegate = device.delegate else { return }
            guard device.isOn else { continue }
            stamp.mSampleTime += Double(Self.frames)
            stamp.mHostTime = mach_absolute_time()
            var flags = AudioUnitRenderActionFlags()

            if device.isRecording {
                for i in chunk.indices {
                    chunk[i] = Int16(sin(phase) * 8000)
                    phase = (phase + 2 * .pi * device.pitch / Self.rate).truncatingRemainder(dividingBy: 2 * .pi)
                }
                Self.lend(&chunk) { list in
                    _ = delegate.deliverRecordedData(&flags, &stamp, 0, UInt32(Self.frames), list, nil, nil)
                }
            }
            if device.isPlaying {
                Self.lend(&chunk) { list in _ = delegate.getPlayoutData(&flags, &stamp, 0, UInt32(Self.frames), list) }
                inner.withLockUnchecked {
                    $0.heard += chunk
                    if $0.heard.count > Int(Self.rate) * 12 { $0.heard.removeFirst(Int(Self.rate) * 4) }
                }
            }
        }
    }

    private static func lend(_ chunk: inout [Int16], _ work: (UnsafeMutablePointer<AudioBufferList>) -> Void) {
        chunk.withUnsafeMutableBytes { bytes in
            var list = AudioBufferList(mNumberBuffers: 1, mBuffers: AudioBuffer(
                mNumberChannels: 1, mDataByteSize: UInt32(bytes.count), mData: bytes.baseAddress))
            work(&list)
        }
    }
}

/// Кадры, по которым видно, чьи они и с какой камеры: сплошной цвет и бегущая полоса.
final class StandCamera: RTCCamera {
    private(set) var isOn = false
    private(set) var isLive = false
    private(set) var facing = Facing.user
    var onInterruption: ((Bool) -> Void)?
    private(set) var torches: [Double] = []
    /// Цвет передней камеры; у задней красный и синий меняются местами.
    var paint: (red: UInt8, green: UInt8, blue: UInt8) = (200, 60, 40)
    var isBroken = false
    /// Рябь вместо ровного цвета: её не сжать, и видно, сколько отдано на картинку.
    var isNoisy: Bool {
        get { painter.isNoisy.withLock { $0 } }
        set { painter.isNoisy.withLock { $0 = newValue } }
    }

    let track: LKRTCVideoTrack?
    private let painter: Painter
    private var timer: (any DispatchSourceTimer)?
    private var turn = 0
    private weak var pane: VideoPane?

    enum Trouble: Error { case broken }

    init(_ factory: LKRTCPeerConnectionFactory) {
        let source = factory.videoSource()
        track = factory.videoTrack(with: source, trackId: "camera")
        painter = Painter(source: source)
    }

    func start(_ facing: Facing) async throws {
        turn += 1
        let mine = turn
        try? await Task.sleep(for: .milliseconds(120))
        if isBroken { throw Trouble.broken }
        guard mine == turn else { return }
        self.facing = facing
        (isOn, isLive) = (true, true)
        shoot()
    }

    func stop() {
        turn += 1
        (isOn, isLive) = (false, false)
        timer?.cancel()
        timer = nil
    }

    /// Система отобрала камеру — как в кармане — и вернула.
    func interrupt(_ isBack: Bool) {
        guard isOn else { return }
        isLive = isBack
        if isBack { shoot() } else { timer?.cancel() }
        onInterruption?(isBack)
    }

    func torch(_ level: Double) { torches.append(level) }

    func show(in pane: VideoPane?) {
        if let canvas = self.pane?.canvas { track?.remove(canvas) }
        self.pane?.close()
        self.pane = pane
        if let pane { track?.add(pane.open()) }
    }

    private func shoot() {
        timer?.cancel()
        let color = facing == .user ? paint : (paint.blue, paint.green, paint.red)
        let timer = DispatchSource.makeTimerSource(queue: DispatchQueue(label: "stand.camera"))
        timer.schedule(deadline: .now(), repeating: 1.0 / 30)
        timer.setEventHandler { @Sendable [painter] in painter.frame(red: color.0, green: color.1, blue: color.2) }
        timer.resume()
        self.timer = timer
    }

    nonisolated final class Painter: @unchecked Sendable {
        private let source: LKRTCVideoSource
        private let capturer: LKRTCVideoCapturer
        private var count = 0
        let isNoisy = OSAllocatedUnfairLock(initialState: false)

        init(source: LKRTCVideoSource) {
            self.source = source
            capturer = LKRTCVideoCapturer(delegate: source)
        }

        func frame(red: UInt8, green: UInt8, blue: UInt8) {
            let width = 480, height = 640
            var made: CVPixelBuffer?
            CVPixelBufferCreate(nil, width, height, kCVPixelFormatType_32BGRA,
                                [kCVPixelBufferIOSurfacePropertiesKey: [:]] as CFDictionary, &made)
            guard let picture = made else { return }
            CVPixelBufferLockBaseAddress(picture, [])
            if let base = CVPixelBufferGetBaseAddress(picture) {
                let stride = CVPixelBufferGetBytesPerRow(picture)
                let bar = (count * 6) % height
                let isNoisy = isNoisy.withLock { $0 }
                for y in 0..<height {
                    let row = base.advanced(by: y * stride).assumingMemoryBound(to: UInt32.self)
                    let isBar = y >= bar && y < bar + 40
                    let pixel = isBar ? 0xFFFF_FFFF : 0xFF00_0000 | UInt32(red) << 16 | UInt32(green) << 8 | UInt32(blue)
                    for x in 0..<width { row[x] = isNoisy ? pixel &+ .random(in: 0...0x1F) &* 0x01_0101 : pixel }
                }
            }
            CVPixelBufferUnlockBaseAddress(picture, [])
            count += 1
            source.capturer(capturer, didCapture: LKRTCVideoFrame(
                buffer: LKRTCCVPixelBuffer(pixelBuffer: picture), rotation: ._0,
                timeStampNs: Int64(DispatchTime.now().uptimeNanoseconds)))
        }
    }
}

/// Смотрит на кадры собеседника: сколько их и какого они цвета.
nonisolated final class StandEyes: NSObject, LKRTCVideoRenderer, @unchecked Sendable {
    private struct Seen { var frames = 0, width = 0, height = 0, red = 0.0, green = 0.0, blue = 0.0, at = 0.0 }
    private let seen = OSAllocatedUnfairLock(uncheckedState: Seen())

    func setSize(_ size: CGSize) {}

    func renderFrame(_ frame: LKRTCVideoFrame?) {
        guard let frame else { return }
        let picture = frame.buffer.toI420()
        var y = 0.0, u = 0.0, v = 0.0, count = 0.0
        for row in stride(from: 2, to: Int(picture.chromaHeight) - 2, by: 8) {
            for column in stride(from: 2, to: Int(picture.chromaWidth) - 2, by: 8) {
                let light = Double(picture.dataY[row * 2 * Int(picture.strideY) + column * 2])
                if light > 225 { continue }     // полоса
                y += light
                u += Double(picture.dataU[row * Int(picture.strideU) + column]) - 128
                v += Double(picture.dataV[row * Int(picture.strideV) + column]) - 128
                count += 1
            }
        }
        guard count > 0 else { return }
        (y, u, v) = (1.164 * (y / count - 16), u / count, v / count)
        let now = Seen(frames: 0, width: Int(frame.width), height: Int(frame.height), red: y + 1.596 * v,
                       green: y - 0.392 * u - 0.813 * v, blue: y + 2.017 * u, at: Date().timeIntervalSince1970)
        seen.withLockUnchecked { let frames = $0.frames + 1; $0 = now; $0.frames = frames }
    }

    var state: JSON {
        let seen = seen.withLockUnchecked { $0 }
        return ["frames": .number(Double(seen.frames)), "w": .number(Double(seen.width)), "h": .number(Double(seen.height)),
                "color": .array([seen.red, seen.green, seen.blue].map { .number($0.rounded()) }), "at": .number(seen.at)]
    }
}
#endif
