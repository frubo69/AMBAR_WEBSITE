import AVFoundation
import UIKit

/// Камера шторки. Живая картинка одна: стоит в клетке, а потом с ней же уезжает на весь экран.
protocol Lens: AnyObject {
    var view: UIView { get }
    /// Что умеет камера, которая сейчас смотрит. Пусто — картинки ещё нет.
    var sight: Sight? { get }
    var onSight: (Sight?) -> Void { get set }
    /// Последняя картинка, мутная: стоит в клетке, пока камера просыпается.
    var onLast: (UIImage) -> Void { get set }
    func start()
    func stop()
    func flip()
    func zoom(_ times: Double, smooth: Bool)
    /// Навести на точку картинки.
    func focus(_ point: CGPoint)
    func shoot(flash: Bool) async -> URL?
    /// Готовиться к видео: другой кадр и микрофон.
    func film(_ isOn: Bool)
    func record(light: Bool, _ done: @escaping (URL?) -> Void)
    func stopRecording()
}

nonisolated struct Sight: Equatable, Sendable {
    var isFront = false
    /// Кратности, которые дают сами объективы: 0,5 · 1 · 2 · 8.
    var zooms: [Double] = [1]
    var most = 1.0
    var hasFlash = false

    /// Кадр объектива, а не растянутая картинка. Дальний объектив показываем его лучшим кадром: у новых это не 4, а 8.
    static func zooms(times: Double, switches: [Double], crops: [Double]) -> [Double] {
        // Широкий — там, где на экране «1».
        let wide = 1 / times
        let far = switches.last { $0 > wide + 0.01 }
        let near = crops.first { $0 > wide + 0.01 && ($0 < (far ?? .infinity) - 0.01) }
        let last = far.map { far in crops.last { $0 > far + 0.01 } ?? far }
        let all = (wide > 1.01 ? [1] : []) + [wide] + [near, last].compactMap(\.self)
        return all.map { ($0 * times * 10).rounded() / 10 }
    }
}

/// Камера телефона.
final class PhoneLens: Lens {
    private let stage = Stage()
    private let rig = Rig()
    private(set) var sight: Sight? { didSet { if sight != oldValue { onSight(sight) } } }
    var onSight: (Sight?) -> Void = { _ in }
    var onLast: (UIImage) -> Void = { _ in }
    private var isOn = false
    private var watch: [any NSObjectProtocol] = []

    var view: UIView { stage }

    init() {
        stage.picture.session = rig.session
        stage.picture.videoGravity = .resizeAspect          // весь кадр, как его снимет: рамку под него выбирает `hold`
        // Звонок или другое приложение забрали камеру и вернули: картинка пойдёт сама, а ошибку чиним перезапуском.
        watch.append(NotificationCenter.default.addObserver(forName: AVCaptureSession.runtimeErrorNotification, object: rig.session, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated { if let self, self.isOn { self.start() } }
        })
    }

    isolated deinit { watch.forEach(NotificationCenter.default.removeObserver) }

    func start() {
        isOn = true
        Task {
            guard await AVCaptureDevice.requestAccess(for: .video), isOn else { return }
            let sight = await rig.start()
            if isOn { self.sight = sight }
        }
    }

    func stop() {
        isOn = false
        sight = nil
        Task { [onLast] in
            if let last = await rig.stop() { onLast(UIImage(cgImage: last)) }
        }
    }

    func flip() { Task { if let sight = await rig.flip(), isOn { self.sight = sight } } }
    func zoom(_ times: Double, smooth: Bool) { Task { await rig.zoom(times, smooth) } }
    func focus(_ point: CGPoint) {
        let place = stage.picture.captureDevicePointConverted(fromLayerPoint: point)
        Task { await rig.focus(place) }
    }

    func shoot(flash: Bool) async -> URL? {
        guard let data = await rig.shoot(flash) else { return nil }
        let place = Documents.place("Фото.jpg")
        return (try? data.write(to: place)) == nil ? nil : place
    }

    func film(_ isOn: Bool) {
        Task {
            let hears = isOn ? await AVCaptureDevice.requestAccess(for: .audio) : false
            if let sight = await rig.film(isOn, hears: hears), self.isOn { self.sight = sight }
        }
    }

    func record(light: Bool, _ done: @escaping (URL?) -> Void) {
        let place = Documents.place("Видео.mov")
        Task { done(await rig.record(to: place, light) ? place : nil) }
    }

    func stopRecording() { Task { await rig.stopRecording() } }

    final class Stage: UIView {
        override class var layerClass: AnyClass { AVCaptureVideoPreviewLayer.self }
        var picture: AVCaptureVideoPreviewLayer { layer as! AVCaptureVideoPreviewLayer }
    }
}

/// Сама камера — на своей очереди: включается она с заметной задержкой, экран ждать не должен.
private actor Rig {
    nonisolated(unsafe) let session = AVCaptureSession()
    private let line = DispatchSerialQueue(label: "star.lens", qos: .userInitiated)
    nonisolated var unownedExecutor: UnownedSerialExecutor { line.asUnownedSerialExecutor() }

    private let photo = AVCapturePhotoOutput(), movie = AVCaptureMovieFileOutput(), glance = AVCaptureVideoDataOutput()
    private let glimpse = Glimpse()
    /// Каким был звук телефона до ролика.
    private var hush: (AVAudioSession.Category, AVAudioSession.Mode, AVAudioSession.CategoryOptions)?
    private var eye: AVCaptureDeviceInput?, ear: AVCaptureDeviceInput?
    private var level: AVCaptureDevice.RotationCoordinator?
    private var isFront = false, isFilming = false
    private var catcher: Catcher?, writer: Writer?

    func start() -> Sight? {
        if eye == nil {
            session.beginConfiguration()
            session.sessionPreset = .photo
            session.automaticallyConfiguresApplicationAudioSession = false
            if session.canAddOutput(photo) { session.addOutput(photo) }
            look(true)
            aim()
            session.commitConfiguration()
        }
        guard eye != nil else { return nil }
        if !session.isRunning { session.startRunning() }
        return sight()
    }

    func stop() -> CGImage? {
        if movie.isRecording { movie.stopRecording() }
        mute()
        if session.isRunning { session.stopRunning() }
        return glimpse.last(isMirrored: isFront)
    }

    /// Мелкая копия картинки: из неё остаётся последний кадр.
    private func look(_ isOn: Bool) {
        guard isOn else { return session.removeOutput(glance) }
        glance.automaticallyConfiguresOutputBufferDimensions = false
        glance.deliversPreviewSizedOutputBuffers = true
        glance.alwaysDiscardsLateVideoFrames = true
        glance.setSampleBufferDelegate(glimpse, queue: line)
        if session.canAddOutput(glance) { session.addOutput(glance) }
    }

    /// Микрофон нужен только ролику. Чужая музыка при этом играет дальше.
    private func hear() {
        guard ear == nil, let mic = AVCaptureDevice.default(for: .audio), let new = try? AVCaptureDeviceInput(device: mic) else { return }
        let sound = AVAudioSession.sharedInstance()
        hush = (sound.category, sound.mode, sound.categoryOptions)
        try? sound.setCategory(.playAndRecord, mode: .videoRecording, options: [.mixWithOthers, .defaultToSpeaker, .allowBluetoothA2DP])
        try? sound.setActive(true)
        guard session.canAddInput(new) else { return }
        session.addInput(new)
        ear = new
    }

    private func mute() {
        if let ear { session.removeInput(ear) }
        ear = nil
        // Режим уже не наш — звук забрал звонок: не трогаем.
        if let (category, mode, options) = hush, AVAudioSession.sharedInstance().mode == .videoRecording {
            try? AVAudioSession.sharedInstance().setCategory(category, mode: mode, options: options)
        }
        hush = nil
    }

    func flip() -> Sight? {
        isFront.toggle()
        session.beginConfiguration()
        aim()
        session.commitConfiguration()
        return sight()
    }

    private static func device(front: Bool) -> AVCaptureDevice? {
        let kinds: [AVCaptureDevice.DeviceType] = front ? [.builtInTrueDepthCamera, .builtInWideAngleCamera]
            : [.builtInTripleCamera, .builtInDualWideCamera, .builtInDualCamera, .builtInWideAngleCamera]
        return kinds.lazy.compactMap { AVCaptureDevice.default($0, for: .video, position: front ? .front : .back) }.first
    }

    private func aim() {
        guard let device = Self.device(front: isFront), let new = try? AVCaptureDeviceInput(device: device) else { return }
        if let eye { session.removeInput(eye) }
        guard session.canAddInput(new) else {
            if let eye, session.canAddInput(eye) { session.addInput(eye) }
            return
        }
        session.addInput(new)
        eye = new
        level = AVCaptureDevice.RotationCoordinator(device: device, previewLayer: nil)
        tune()
        change { $0.videoZoomFactor = 1 / self.times }          // начинаем с «1×», а не с самого широкого
    }

    /// После смены камеры связи новые: зеркало и качество ставим заново.
    private func tune() {
        for link in [photo.connection(with: .video), movie.connection(with: .video)].compactMap(\.self) where link.isVideoMirroringSupported {
            link.automaticallyAdjustsVideoMirroring = false
            link.isVideoMirrored = isFront                      // снимок — каким человек видел себя на экране
        }
        photo.maxPhotoQualityPrioritization = .balanced
    }

    /// Во сколько раз кратность на экране меньше той, что знает камера: у неё «1» — самый широкий объектив.
    private var times: Double {
        guard let device = eye?.device else { return 1 }
        if #available(iOS 18, *) { return max(0.1, device.displayVideoZoomFactorMultiplier) }
        let isWide = device.constituentDevices.contains { $0.deviceType == .builtInUltraWideCamera }
        return isWide ? 1 / (device.virtualDeviceSwitchOverVideoZoomFactors.first?.doubleValue ?? 1) : 1
    }

    private func sight() -> Sight? {
        guard let device = eye?.device else { return nil }
        let zooms = isFront ? [1] : Sight.zooms(times: times, switches: device.virtualDeviceSwitchOverVideoZoomFactors.map(\.doubleValue),
                                                crops: device.activeFormat.secondaryNativeResolutionZoomFactors.map(Double.init))
        return Sight(isFront: isFront, zooms: zooms, most: min(device.maxAvailableVideoZoomFactor * times, (zooms.last ?? 1) * 5), hasFlash: device.hasFlash)
    }

    private func change(_ work: (AVCaptureDevice) -> Void) {
        guard let device = eye?.device, (try? device.lockForConfiguration()) != nil else { return }
        work(device)
        device.unlockForConfiguration()
    }

    func zoom(_ shown: Double, _ smooth: Bool) {
        change { device in
            let to = min(max(shown / times, device.minAvailableVideoZoomFactor), device.maxAvailableVideoZoomFactor)
            smooth ? device.ramp(toVideoZoomFactor: to, withRate: 14) : (device.videoZoomFactor = to)
        }
    }

    func focus(_ point: CGPoint) {
        change { device in
            if device.isFocusPointOfInterestSupported { device.focusPointOfInterest = point; device.focusMode = .autoFocus }
            if device.isExposurePointOfInterestSupported { device.exposurePointOfInterest = point; device.exposureMode = .continuousAutoExposure }
        }
    }

    func shoot(_ flash: Bool) async -> Data? {
        guard session.isRunning, let link = photo.connection(with: .video), link.isActive else { return nil }
        if let level, link.isVideoRotationAngleSupported(level.videoRotationAngleForHorizonLevelCapture) {
            link.videoRotationAngle = level.videoRotationAngleForHorizonLevelCapture
        }
        let wish = AVCapturePhotoSettings(format: [AVVideoCodecKey: AVVideoCodecType.jpeg])
        wish.photoQualityPrioritization = .balanced
        if photo.supportedFlashModes.contains(.on) { wish.flashMode = flash ? .on : .off }
        let data = await withCheckedContinuation { go in
            let catcher = Catcher { go.resume(returning: $0) }
            self.catcher = catcher
            photo.capturePhoto(with: wish, delegate: catcher)
        }
        catcher = nil
        return data
    }

    func film(_ isOn: Bool, hears: Bool) -> Sight? {
        guard isOn != isFilming else { return sight() }
        isFilming = isOn
        session.beginConfiguration()
        if isOn {
            if hears { hear() }
            look(false)
            session.sessionPreset = session.canSetSessionPreset(.hd1920x1080) ? .hd1920x1080 : .high
            if session.canAddOutput(movie) { session.addOutput(movie) }
        } else {
            session.removeOutput(movie)
            mute()
            session.sessionPreset = .photo
            look(true)
        }
        tune()
        session.commitConfiguration()
        change { $0.videoZoomFactor = 1 / self.times }
        return sight()
    }

    func record(to place: URL, _ light: Bool) async -> Bool {
        guard session.isRunning, !movie.isRecording, let link = movie.connection(with: .video) else { return false }
        if let level, link.isVideoRotationAngleSupported(level.videoRotationAngleForHorizonLevelCapture) {
            link.videoRotationAngle = level.videoRotationAngleForHorizonLevelCapture
        }
        if light { change { if $0.hasTorch, $0.isTorchModeSupported(.on) { $0.torchMode = .on } } }
        let isDone = await withCheckedContinuation { go in
            let writer = Writer { go.resume(returning: $0) }
            self.writer = writer
            movie.startRecording(to: place, recordingDelegate: writer)
        }
        writer = nil
        change { if $0.hasTorch, $0.torchMode != .off { $0.torchMode = .off } }
        return isDone
    }

    func stopRecording() { if movie.isRecording { movie.stopRecording() } }

    /// Держит один последний кадр. Живёт на очереди камеры.
    private final class Glimpse: NSObject, AVCaptureVideoDataOutputSampleBufferDelegate, @unchecked Sendable {
        private nonisolated(unsafe) var frame: CVPixelBuffer?
        private nonisolated(unsafe) var turn: CGFloat = 90

        nonisolated func captureOutput(_ output: AVCaptureOutput, didOutput buffer: CMSampleBuffer, from link: AVCaptureConnection) {
            frame = buffer.imageBuffer
            turn = link.videoRotationAngle
        }

        /// Шестьдесят точек в ширину и мутно: узнать место можно, разглядеть — нет.
        nonisolated func last(isMirrored: Bool) -> CGImage? {
            guard let frame else { return nil }
            self.frame = nil
            var look = CIImage(cvPixelBuffer: frame)
            if look.extent.width > look.extent.height { look = look.oriented(isMirrored ? .leftMirrored : .right) }
            let scale = 60 / max(1, look.extent.width)
            look = look.transformed(by: CGAffineTransform(scaleX: scale, y: scale))
            let whole = look.extent
            look = look.clampedToExtent().applyingGaussianBlur(sigma: 3).cropped(to: whole)
            return CIContext(options: [.useSoftwareRenderer: false]).createCGImage(look, from: whole)
        }
    }

    private final class Catcher: NSObject, AVCapturePhotoCaptureDelegate {
        private let done: @Sendable (Data?) -> Void
        init(_ done: @escaping @Sendable (Data?) -> Void) { self.done = done }
        nonisolated func photoOutput(_ output: AVCapturePhotoOutput, didFinishProcessingPhoto photo: AVCapturePhoto, error: (any Error)?) {
            done(error == nil ? photo.fileDataRepresentation() : nil)
        }
    }

    private final class Writer: NSObject, AVCaptureFileOutputRecordingDelegate {
        private let done: @Sendable (Bool) -> Void
        init(_ done: @escaping @Sendable (Bool) -> Void) { self.done = done }
        nonisolated func fileOutput(_ output: AVCaptureFileOutput, didFinishRecordingTo file: URL, from connections: [AVCaptureConnection], error: (any Error)?) {
            // Прервали звонком: записанное до него цело, система говорит об этом прямо.
            let isWhole = (error as NSError?)?.userInfo[AVErrorRecordingSuccessfullyFinishedKey] as? Bool ?? (error == nil)
            done(isWhole)
        }
    }
}
