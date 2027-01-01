import AudioToolbox
import AVFoundation
import QuartzCore

/// Микрофон записи. Куски звука — 48 кГц, один канал — приходят на главный поток, по порядку. С каждым — когда он
/// начался по часам телефона: по ним же идут кадры камеры.
protocol Ear: AnyObject {
    /// `nil` — ещё не спрашивали.
    var isAllowed: Bool? { get }
    func ask() async -> Bool
    func open(_ hear: @escaping @MainActor ([Int16], Double) -> Void) async -> Bool
    /// После ответа кусков уже не будет: всё, что записано, отдано.
    func close() async
    /// Микрофон забрали: звонок, Siri.
    var onBreak: () -> Void { get set }
}

/// Звук телефона на время записи. Страница пишет в режиме «разговор»: голос там тише и глуше. Здесь режим обычный —
/// тот же, что у диктофона. Потом всё возвращается, как было.
actor Desk {
    static let one = Desk()
    private let line = DispatchSerialQueue(label: "star.desk", qos: .userInitiated)
    nonisolated var unownedExecutor: UnownedSerialExecutor { line.asUnownedSerialExecutor() }
    private var before: (AVAudioSession.Category, AVAudioSession.Mode, AVAudioSession.CategoryOptions)?

    func take() -> Bool {
        let sound = AVAudioSession.sharedInstance()
        if before == nil { before = (sound.category, sound.mode, sound.categoryOptions) }
        var options: AVAudioSession.CategoryOptions = [.defaultToSpeaker, .allowBluetoothHFP]
        // Наушники поновее пишут и по воздуху чисто; остальные — как в звонке.
        #if !targetEnvironment(macCatalyst)
        if #available(iOS 26, *) { options.insert(.bluetoothHighQualityRecording) }
        #endif
        do {
            do { try sound.setCategory(.playAndRecord, mode: .default, options: options) } catch {
                try sound.setCategory(.playAndRecord, mode: .default, options: [.defaultToSpeaker, .allowBluetoothHFP])
            }
            try? sound.setPreferredSampleRate(Double(Tape.rate))
            try? sound.setAllowHapticsAndSystemSoundsDuringRecording(true)
            try sound.setActive(true)
            return true
        } catch {
            Log.life.error("запись: звук не дали: \((error as NSError).code)")
            return false
        }
    }

    /// Прослушать записанное: через динамик и в наушниках — в полную силу. Спрашивают каждый раз: пока запись стоит,
    /// звук успевают занять звонок и дорожка, что держит приложение живым в кармане.
    func listen() {
        let sound = AVAudioSession.sharedInstance()
        guard before != nil, sound.category != .playback || sound.categoryOptions.contains(.mixWithOthers) else { return }
        try? sound.setCategory(.playback, mode: .default)
        try? sound.setActive(true)
    }

    /// Музыка, которую запись остановила, пойдёт дальше. В кармане звук не выключаем: на нём держится само приложение.
    func leave(isAway: Bool) {
        guard let (category, mode, options) = before else { return }
        before = nil
        let sound = AVAudioSession.sharedInstance()
        // Режим уже не наш — звук забрал звонок: не трогаем.
        guard sound.mode == .default, !isAway else { return }
        try? sound.setActive(false, options: .notifyOthersOnDeactivation)
        try? sound.setCategory(category, mode: mode, options: options)
    }
}

/// Микрофон напрямую: ни подавления эха, ни автогромкости.
final class PhoneEar: Ear {
    private var input: Input?
    var onBreak: () -> Void = {}

    init() {
        let centre = NotificationCenter.default
        centre.addObserver(self, selector: #selector(broken), name: AVAudioSession.interruptionNotification, object: nil)
        centre.addObserver(self, selector: #selector(rerouted), name: AVAudioSession.routeChangeNotification, object: nil)
    }

    isolated deinit { if let input { Task { await input.stop() } } }

    @objc nonisolated private func broken(_ note: Notification) {
        let kind = note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt
        guard kind == AVAudioSession.InterruptionType.began.rawValue else { return }
        Task { @MainActor in if self.input != nil { self.onBreak() } }
    }

    /// Надели или сняли наушники: у них своя частота, вход открываем заново. Запись продолжается.
    @objc nonisolated private func rerouted(_ note: Notification) {
        Task { @MainActor in await self.input?.again() }
    }

    var isAllowed: Bool? {
        switch AVAudioApplication.shared.recordPermission {
        case .granted: true
        case .denied: false
        default: nil
        }
    }

    func ask() async -> Bool { await AVAudioApplication.requestRecordPermission() }

    func open(_ hear: @escaping @MainActor ([Int16], Double) -> Void) async -> Bool {
        let input = Input { piece, at in DispatchQueue.main.async { MainActor.assumeIsolated { hear(piece, at) } } }
        self.input = input
        guard await Desk.one.take(), self.input === input else { return false }
        let isOpen = await input.start()
        if !isOpen { Log.life.error("запись: микрофон не открылся") }
        return isOpen && self.input === input
    }

    func close() async {
        let old = input
        input = nil
        await old?.stop()
        // Последние куски уже в очереди главного потока — пропускаем их вперёд.
        await withCheckedContinuation { go in DispatchQueue.main.async { go.resume() } }
    }
}

/// Вход железа: включается на своей очереди, звук забирает на его же потоке.
nonisolated private final class Input: @unchecked Sendable {
    private let line = DispatchQueue(label: "star.ear", qos: .userInitiated)
    private let hear: @Sendable ([Int16], Double) -> Void
    private var unit: AudioUnit?
    private var way = ""
    /// На сколько звук старше своей отметки: у наушников по воздуху — заметно.
    private var lag = 0.0
    /// Пока железо включено, вход держит себя сам: звук приходит на чужом потоке и застать должен живого.
    private var alive: Input?

    init(_ hear: @escaping @Sendable ([Int16], Double) -> Void) { self.hear = hear }

    func start() async -> Bool { await withCheckedContinuation { go in line.async { go.resume(returning: self.open()) } } }

    /// Сказанное перед самым концом ещё в пути — дождаться его.
    func stop() async {
        await withCheckedContinuation { go in line.async { self.line.asyncAfter(deadline: .now() + min(self.lag, 0.3)) { self.shut(); go.resume() } } }
    }

    func again() async {
        await withCheckedContinuation { go in
            line.async {
                if self.unit != nil, Self.now != self.way {
                    self.shut()
                    if !self.open() { Log.life.error("запись: микрофон не открылся после смены наушников") }
                }
                go.resume()
            }
        }
    }

    /// Откуда идёт звук и на какой частоте.
    private static var now: String {
        let sound = AVAudioSession.sharedInstance()
        return "\(sound.currentRoute.inputs.first?.uid ?? "") \(sound.sampleRate)"
    }

    private func open() -> Bool {
        var kind = AudioComponentDescription(componentType: kAudioUnitType_Output, componentSubType: kAudioUnitSubType_RemoteIO,
                                             componentManufacturer: kAudioUnitManufacturer_Apple, componentFlags: 0, componentFlagsMask: 0)
        var new: AudioUnit?
        guard let part = AudioComponentFindNext(nil, &kind), AudioComponentInstanceNew(part, &new) == noErr, let unit = new else { return false }
        self.unit = unit
        way = Self.now
        lag = AVAudioSession.sharedInstance().inputLatency
        func set<Value>(_ key: AudioUnitPropertyID, _ scope: AudioUnitScope, _ bus: AudioUnitElement, _ value: Value) -> Bool {
            withUnsafePointer(to: value) { AudioUnitSetProperty(unit, key, scope, bus, $0, UInt32(MemoryLayout<Value>.size)) == noErr }
        }
        let form = AudioStreamBasicDescription(mSampleRate: Double(Tape.rate), mFormatID: kAudioFormatLinearPCM,
                                               mFormatFlags: kAudioFormatFlagIsSignedInteger | kAudioFormatFlagIsPacked,
                                               mBytesPerPacket: 2, mFramesPerPacket: 1, mBytesPerFrame: 2, mChannelsPerFrame: 1, mBitsPerChannel: 16, mReserved: 0)
        let call = AURenderCallbackStruct(inputProc: { me, flags, time, bus, count, _ in
            Unmanaged<Input>.fromOpaque(me).takeUnretainedValue().take(flags, time, bus, count)
        }, inputProcRefCon: Unmanaged.passUnretained(self).toOpaque())
        // Вход — первая шина, выход — нулевая: он нам не нужен.
        guard set(kAudioOutputUnitProperty_EnableIO, kAudioUnitScope_Input, 1, UInt32(1)),
              set(kAudioOutputUnitProperty_EnableIO, kAudioUnitScope_Output, 0, UInt32(0)),
              set(kAudioUnitProperty_StreamFormat, kAudioUnitScope_Output, 1, form),
              set(kAudioOutputUnitProperty_SetInputCallback, kAudioUnitScope_Global, 0, call),
              AudioUnitInitialize(unit) == noErr, AudioOutputUnitStart(unit) == noErr else { shut(); return false }
        alive = self
        return true
    }

    private func shut() {
        guard let unit else { return }
        AudioOutputUnitStop(unit)
        AudioUnitUninitialize(unit)
        AudioComponentInstanceDispose(unit)
        self.unit = nil
        alive = nil
    }

    private func take(_ flags: UnsafeMutablePointer<AudioUnitRenderActionFlags>, _ time: UnsafePointer<AudioTimeStamp>, _ bus: UInt32, _ count: UInt32) -> OSStatus {
        guard let unit else { return noErr }
        var piece = [Int16](repeating: 0, count: Int(count))
        let status = piece.withUnsafeMutableBytes { bytes in
            var list = AudioBufferList(mNumberBuffers: 1, mBuffers: AudioBuffer(mNumberChannels: 1, mDataByteSize: UInt32(bytes.count), mData: bytes.baseAddress))
            return AudioUnitRender(unit, flags, time, bus, count, &list)
        }
        guard status == noErr else { return status }
        let isTimed = time.pointee.mFlags.contains(.hostTimeValid)
        hear(piece, (isTimed ? AVAudioTime.seconds(forHostTime: time.pointee.mHostTime) : CACurrentMediaTime()) - lag)
        return status
    }
}

/// Послушать записанное до отправки.
protocol Playback: AnyObject {
    var time: Double { get set }
    var isPlaying: Bool { get }
    var onEnd: () -> Void { get set }
    func play()
    func pause()
}

final class PhonePlayback: NSObject, Playback, AVAudioPlayerDelegate {
    private let player: AVAudioPlayer
    var onEnd: () -> Void = {}

    init?(_ wav: Data) {
        guard let player = try? AVAudioPlayer(data: wav) else { return nil }
        self.player = player
        super.init()
        player.delegate = self
        player.prepareToPlay()
    }

    var time: Double {
        get { player.currentTime }
        set { player.currentTime = newValue }
    }
    var isPlaying: Bool { player.isPlaying }
    func play() { player.play() }
    func pause() { player.pause() }

    nonisolated func audioPlayerDidFinishPlaying(_ player: AVAudioPlayer, successfully: Bool) {
        Task { @MainActor in self.onEnd() }
    }
}
