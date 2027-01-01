import AVFoundation
import UIKit

/// Камера кружка. Кадры приходят на её очередь, со временем по часам телефона: по ним же идёт и микрофон.
protocol Eye: AnyObject {
    /// Живая картинка: на весь свой прямоугольник, лишнее срезано.
    var view: UIView { get }
    /// `nil` — ещё не спрашивали.
    var isAllowed: Bool? { get }
    func ask() async -> Bool
    var isFront: Bool { get }
    /// Включить. Ответ — когда пришёл первый кадр.
    func open(_ see: @escaping @Sendable (CVPixelBuffer, Double) -> Void) async -> Bool
    func close()
    /// Другая камера. Ответ — когда пошла её картинка.
    func flip() async
    func zoom(_ times: Double, isDone: Bool)
    func light(_ isOn: Bool)
    /// Камеру забрали: звонок, другое приложение.
    var onBreak: () -> Void { get set }
}

final class PhoneEye: Eye {
    private let stage = Stage()
    private let rig = RoundRig()
    private(set) var isFront = true
    private var isOpen = false
    var onBreak: () -> Void = {}

    var view: UIView { stage }

    init() {
        stage.picture.session = rig.session
        stage.picture.videoGravity = .resizeAspectFill
        for name in [AVCaptureSession.wasInterruptedNotification, AVCaptureSession.runtimeErrorNotification] {
            NotificationCenter.default.addObserver(self, selector: #selector(broken), name: name, object: rig.session)
        }
    }

    @objc nonisolated private func broken() { Task { @MainActor in if self.isOpen { self.onBreak() } } }

    var isAllowed: Bool? {
        switch AVCaptureDevice.authorizationStatus(for: .video) {
        case .authorized: true
        case .notDetermined: nil
        default: false
        }
    }

    func ask() async -> Bool { await AVCaptureDevice.requestAccess(for: .video) }

    func open(_ see: @escaping @Sendable (CVPixelBuffer, Double) -> Void) async -> Bool {
        isOpen = true
        return await rig.open(see) && isOpen
    }

    func close() {
        isOpen = false
        Task { await rig.close() }
    }

    func flip() async {
        isFront.toggle()
        await rig.flip(front: isFront)
    }

    func zoom(_ times: Double, isDone: Bool) { Task { await rig.zoom(times, isDone) } }
    func light(_ isOn: Bool) { Task { await rig.light(isOn) } }

    private final class Stage: UIView {
        override class var layerClass: AnyClass { AVCaptureVideoPreviewLayer.self }
        var picture: AVCaptureVideoPreviewLayer { layer as! AVCaptureVideoPreviewLayer }
    }
}

/// Сама камера — на своей очереди: включается она с заметной задержкой. Микрофона в ней нет, он отдельно: камеру
/// меняют, а голос пишется без разрыва.
private actor RoundRig {
    nonisolated(unsafe) let session = AVCaptureSession()
    private let line = DispatchSerialQueue(label: "star.round", qos: .userInteractive)
    nonisolated var unownedExecutor: UnownedSerialExecutor { line.asUnownedSerialExecutor() }
    private let frames = AVCaptureVideoDataOutput(), sight = Sight()
    private var input: AVCaptureDeviceInput?

    func open(_ see: @escaping @Sendable (CVPixelBuffer, Double) -> Void) async -> Bool {
        if input == nil {
            session.beginConfiguration()
            session.automaticallyConfiguresApplicationAudioSession = false
            session.sessionPreset = .hd1280x720
            frames.videoSettings = [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange]
            frames.alwaysDiscardsLateVideoFrames = false
            frames.setSampleBufferDelegate(sight, queue: DispatchQueue(label: "star.round.frames", qos: .userInteractive))
            if session.canAddOutput(frames) { session.addOutput(frames) }
            aim(front: true)
            session.commitConfiguration()
        }
        guard input != nil else { return false }
        sight.look(see, clock: session.synchronizationClock, from: frames.connection(with: .video))
        if !session.isRunning { session.startRunning() }
        return await sight.next()
    }

    /// Останавливаем и ту, что уже стоит: прерванную система запомнила и включила бы сама, едва человек вернётся.
    func close() {
        sight.look(nil, clock: nil, from: nil)
        light(false)
        session.stopRunning()
    }

    func flip(front: Bool) async {
        session.beginConfiguration()
        aim(front: front)
        session.commitConfiguration()
        // У другой камеры могут быть и свои часы, а кадры прежней ещё в пути.
        sight.turn(to: frames.connection(with: .video), clock: session.synchronizationClock)
        _ = await sight.next()
    }

    private func aim(front: Bool) {
        guard let device = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: front ? .front : .back),
              let new = try? AVCaptureDeviceInput(device: device) else { return }
        if let input { session.removeInput(input) }
        guard session.canAddInput(new) else {
            if let input, session.canAddInput(input) { session.addInput(input) }
            return
        }
        session.addInput(new)
        input = new
        guard let link = frames.connection(with: .video) else { return }
        // Стоймя, а спереди — зеркалом: каким человек видит себя в круге.
        let angle = Self.upright(link, device)
        if link.isVideoRotationAngleSupported(angle) { link.videoRotationAngle = angle }
        if link.isVideoMirroringSupported {
            link.automaticallyAdjustsVideoMirroring = false
            link.isVideoMirrored = front
        }
        change { device in
            if device.isLowLightBoostSupported { device.automaticallyEnablesLowLightBoostWhenAvailable = true }
            if device.isFocusModeSupported(.continuousAutoFocus) { device.focusMode = .continuousAutoFocus }
        }
    }

    /// На сколько повернуть кадры, чтобы у телефона стоймя они стояли прямо. Числом не задать: передняя камера у новых
    /// айфонов посажена в корпус не так, как у прежних.
    private static func upright(_ link: AVCaptureConnection, _ device: AVCaptureDevice) -> Double {
        #if !targetEnvironment(macCatalyst)
        if #available(iOS 27, *) {
            return AVCaptureDevice.RotationCoordinator(device: device, previewLayer: nil).videoRotationAngleRelative(toDeviceOrientation: .portrait)
        }
        #endif
        // Связь новая, её ещё не трогали. Такие кадры у всех камер лежат на боку одинаково: новые система сама доворачивает
        // до прежних.
        return (link.videoRotationAngle + 90).truncatingRemainder(dividingBy: 360)
    }

    private func change(_ work: (AVCaptureDevice) -> Void) {
        guard let device = input?.device, (try? device.lockForConfiguration()) != nil else { return }
        work(device)
        device.unlockForConfiguration()
    }

    /// Пальцы отпустили — картинка сама возвращается.
    func zoom(_ times: Double, _ isDone: Bool) {
        change { device in
            let most = min(device.maxAvailableVideoZoomFactor, 6)
            isDone ? device.ramp(toVideoZoomFactor: 1, withRate: 8) : (device.videoZoomFactor = min(most, max(1, times)))
        }
    }

    func light(_ isOn: Bool) {
        change { if $0.hasTorch, $0.isTorchModeSupported(isOn ? .on : .off) { $0.torchMode = isOn ? .on : .off } }
    }

    /// Кадры камеры. Живёт на своей очереди; кому их отдавать, меняют под замком.
    private nonisolated final class Sight: NSObject, AVCaptureVideoDataOutputSampleBufferDelegate, @unchecked Sendable {
        private let gate = NSLock()
        private var see: (@Sendable (CVPixelBuffer, Double) -> Void)?, clock: CMClock?, link: ObjectIdentifier?
        private var waits: [Int: CheckedContinuation<Bool, Never>] = [:], count = 0

        func look(_ see: (@Sendable (CVPixelBuffer, Double) -> Void)?, clock: CMClock?, from link: AVCaptureConnection?) {
            gate.withLock { (self.see, self.clock, self.link) = (see, clock, link.map(ObjectIdentifier.init)) }
        }

        func turn(to link: AVCaptureConnection?, clock: CMClock?) {
            gate.withLock { (self.clock, self.link) = (clock, link.map(ObjectIdentifier.init)) }
        }

        /// Ближайший кадр этой камеры; не пришёл за две секунды — её нет.
        func next() async -> Bool {
            await withCheckedContinuation { go in
                let mine = gate.withLock { () -> Int in
                    count += 1
                    waits[count] = go
                    return count
                }
                DispatchQueue.global().asyncAfter(deadline: .now() + 2) { self.gate.withLock { self.waits.removeValue(forKey: mine) }?.resume(returning: false) }
            }
        }

        func captureOutput(_ output: AVCaptureOutput, didOutput buffer: CMSampleBuffer, from link: AVCaptureConnection) {
            // Последние кадры прежней камеры: картинка новой ещё не пришла.
            guard let frame = buffer.imageBuffer, gate.withLock({ self.link }) == ObjectIdentifier(link) else { return }
            let (see, clock, ready) = gate.withLock {
                defer { waits = [:] }
                return (self.see, self.clock, Array(waits.values))
            }
            let time = buffer.presentationTimeStamp, host = CMClockGetHostTimeClock()
            see?(frame, (clock.map { CMSyncConvertTime(time, from: $0, to: host) } ?? time).seconds)
            ready.forEach { $0.resume(returning: true) }
        }
    }
}
