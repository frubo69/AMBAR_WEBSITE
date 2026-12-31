@preconcurrency import AVFoundation
import LiveKitWebRTC
import os

/// Камера, чьи кадры уходят дорожкой WebRTC.
protocol RTCCamera: Camera {
    var track: LKRTCVideoTrack? { get }
}

/// Сама библиотека. Поднимается один раз и до двух десятых секунды — на главном потоке страница бы замерла.
nonisolated final class RTCLibrary: Sendable {
    private let made = OSAllocatedUnfairLock<LKRTCPeerConnectionFactory?>(uncheckedState: nil)

    var factory: LKRTCPeerConnectionFactory {
        made.withLockUnchecked { made in
            if let made { return made }
            LKRTCInitializeSSL()
            let factory = LKRTCPeerConnectionFactory(encoderFactory: LKRTCDefaultVideoEncoderFactory(),
                                                     decoderFactory: LKRTCDefaultVideoDecoderFactory())
            made = factory
            return factory
        }
    }

    func raise() { DispatchQueue.global(qos: .userInitiated).async { _ = self.factory } }
}

/// WebRTC телефона: настоящий микрофон (через CallKit) и настоящая камера.
final class PhoneMedia: Media {
    private let library = RTCLibrary()
    private(set) lazy var camera: any Camera = PhoneCamera(library)

    var micAllowed: Bool? {
        switch AVAudioApplication.shared.recordPermission {
        case .granted: true
        case .denied: false
        default: nil
        }
    }

    var camAllowed: Bool? {
        switch AVCaptureDevice.authorizationStatus(for: .video) {
        case .authorized: true
        case .notDetermined: nil
        default: false
        }
    }

    func askMic() async -> Bool { await AVAudioApplication.requestRecordPermission() }
    func askCam() async -> Bool { await AVCaptureDevice.requestAccess(for: .video) }
    func link(ice: [JSON]) -> (any Link)? { RTCLink(library.factory, ice: ice) }
    func warmUp() { library.raise() }
}

/// Камера телефона.
final class PhoneCamera: NSObject, RTCCamera {
    var isOn: Bool { device != nil }
    private(set) var isLive = false
    private(set) var facing = Facing.user
    var onInterruption: ((Bool) -> Void)?

    /// Съёмка и её дорожка. Заводятся при первом включении: о камере спрашивают и там, где она не нужна.
    private struct Gear { let track: LKRTCVideoTrack, capturer: LKRTCCameraVideoCapturer }
    private var gear: Gear?
    var track: LKRTCVideoTrack? { gear?.track }

    private let library: RTCLibrary
    private var device: AVCaptureDevice?
    /// Сколько раз включали и выключали: камера поднимается не сразу, и за это время могли передумать.
    private var turn = 0
    private weak var pane: VideoPane?
    private let lamp = DispatchQueue(label: "team.ambar.star.torch", qos: .userInteractive)

    enum Trouble: Error { case noCamera }

    init(_ library: RTCLibrary) { self.library = library }

    private func prepared() -> Gear {
        if let gear { return gear }
        let source = library.factory.videoSource()
        let made = Gear(track: library.factory.videoTrack(with: source, trackId: "camera"),
                        capturer: LKRTCCameraVideoCapturer(delegate: source))
        gear = made
        for name in [AVCaptureSession.wasInterruptedNotification, AVCaptureSession.interruptionEndedNotification,
                     AVCaptureSession.runtimeErrorNotification] {
            NotificationCenter.default.addObserver(self, selector: #selector(disturbed), name: name, object: made.capturer.captureSession)
        }
        return made
    }

    /// На заблокированном телефоне и в кармане система снимать не даёт: останавливает сама и сама возвращает.
    @objc nonisolated private func disturbed(_ note: Notification) {
        let isBack = note.name == AVCaptureSession.interruptionEndedNotification
        DispatchQueue.main.async {
            guard self.device != nil else { return }
            self.isLive = isBack
            self.onInterruption?(isBack)
        }
    }

    func start(_ facing: Facing) async throws {
        let capturer = prepared().capturer
        let side: AVCaptureDevice.Position = facing == .user ? .front : .back
        guard let device = LKRTCCameraVideoCapturer.captureDevices().first(where: { $0.position == side }),
              let format = Self.format(device, like: capturer.preferredOutputPixelFormat()) else { throw Trouble.noCamera }
        let top = format.videoSupportedFrameRateRanges.map(\.maxFrameRate).max() ?? 24
        turn += 1
        let mine = turn
        try await withCheckedThrowingContinuation { (done: CheckedContinuation<Void, any Error>) in
            capturer.startCapture(with: device, format: format, fps: Int(min(Double(RTCLink.videoFrames), top))) { @Sendable error in
                if let error { done.resume(throwing: error) } else { done.resume() }
            }
        }
        guard mine == turn else { return }
        self.device = device
        self.facing = facing
        // Включили с погашенного экрана — система придержит съёмку до возвращения.
        isLive = !capturer.captureSession.isInterrupted
    }

    func stop() {
        turn += 1
        device = nil
        isLive = false
        gear?.capturer.stopCapture()
    }

    /// Как просит страница в браузере: 640 на 480. Больше не нужно — на картинку отведено 600 кбит/с.
    private static func format(_ device: AVCaptureDevice, like pixels: FourCharCode) -> AVCaptureDevice.Format? {
        let ranked = LKRTCCameraVideoCapturer.supportedFormats(for: device).map { format in
            let size = CMVideoFormatDescriptionGetDimensions(format.formatDescription)
            let same = CMFormatDescriptionGetMediaSubType(format.formatDescription) == pixels
            return (format: format, off: Int(abs(size.width - 640) + abs(size.height - 480)) * 2 + (same ? 0 : 1))
        }
        return ranked.min { $0.off < $1.off }?.format
    }

    func torch(_ level: Double) {
        guard let device, device.hasTorch else { return }
        lamp.async { Self.light(device, level) }
    }

    nonisolated private static func light(_ device: AVCaptureDevice, _ level: Double) {
        do {
            try device.lockForConfiguration()
            defer { device.unlockForConfiguration() }
            if level > 0 {
                // Горячему телефону полная яркость недоступна: просим наибольшую, какая сейчас есть.
                try device.setTorchModeOn(level: level < 0.99 ? Float(max(0.01, level)) : AVCaptureDevice.maxAvailableTorchLevel)
            } else {
                device.torchMode = .off
            }
        } catch {
            Logger.calls.error("вспышка не отозвалась: \((error as NSError).code)")
        }
    }

    func show(in pane: VideoPane?) {
        if let canvas = self.pane?.canvas { track?.remove(canvas) }
        self.pane?.close()
        self.pane = pane
        if let pane { track?.add(pane.open()) }
    }
}
