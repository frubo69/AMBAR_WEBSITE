import UIKit

/// Экран, поверх которого идёт запись.
protocol RecorderHost: AnyObject {
    /// Сказать странице.
    func tell(_ what: JSON)
    func feel(_ feel: Feel)
    /// Телефон не пускает к микрофону или камере.
    func forbidden(isRound: Bool)
    /// Идёт звонок: микрофон занят.
    var isCalling: Bool { get }
    /// Куда положить всё, что видно при записи.
    func raise(_ stage: RecordStage)
    func lower(_ stage: RecordStage)
}

/// Запись голосового и кружка. Страница говорит, что кнопку нажали, дальше палец, микрофон и всё, что видно, ведёт
/// приложение; странице возвращается готовый файл (Mail.swift).
final class Recorder {
    enum Step: Equatable { case idle, pressed, running, still }

    let grip = Grip(), mail: Mail
    private(set) var step = Step.idle {
        didSet {
            // Пишем или слушаем записанное — экран не гаснет. В звонке этим ведает звонок.
            if host?.isCalling == false { UIApplication.shared.isIdleTimerDisabled = step == .running || step == .still }
            weigh()
        }
    }
    private(set) var stage: RecordStage?
    /// Отправленное летит в ленту.
    private weak var flying: RecordStage?
    private(set) var isLocked = false
    private weak var host: (any RecorderHost)?
    private let studio: Studio
    private var seat = Seat(), isRound = false
    private var take: (any Take)?
    private(set) var tone: (any Playback)?
    private var hold: DispatchWorkItem?
    private var lastTap = 0.0
    /// Ход записи: открыть, закрыть — строго по очереди.
    private var work: Task<Void, Never>?
    private var jobs = 0 { didSet { weigh() } }
    /// Недописанный файл система обрывает, едва приложение уходит с экрана.
    private let grace = Grace()
    private var isAway = false
    /// Звук сейчас наш: не в кармане и не в звонке.
    private var canSound: Bool { !isAway && host?.isCalling == false }

    init(host: any RecorderHost, studio: Studio) {
        self.host = host
        self.studio = studio
        mail = Mail { [weak host] in host?.tell($0) }
        mail.onChange = { [weak self] in self?.weigh() }
        grip.onMove = { [weak self] in self?.moved() }
        grip.onEnd = { [weak self] in self?.released(isLost: $0) }
    }

    /// Идёт запись, её слушают или файл ещё не у страницы: перезагружать её нельзя.
    var isBusy: Bool { step == .running || step == .still || !mail.isEmpty }

    private func weigh() { step == .running || jobs > 0 || !mail.isEmpty ? grace.hold() : grace.letGo() }

    // MARK: - нажали

    /// Страница: на кнопку лёг палец. Он уже мог и уйти.
    func press(_ seat: Seat, isRound: Bool) {
        guard step == .idle else { return }
        let now = ProcessInfo.processInfo.systemUptime
        // Касания не было: нажали с клавиатуры или из VoiceOver.
        guard let finger = grip.finger, finger.isDown || now - finger.at < 1 else { return start(seat, isRound: isRound) }
        self.seat = seat
        self.isRound = isRound
        step = .pressed
        guard finger.isDown else { return tapped(finger.at) }
        let hold = DispatchWorkItem { [weak self] in MainActor.assumeIsolated { self?.held() } }
        self.hold = hold
        DispatchQueue.main.asyncAfter(deadline: .now() + max(0, finger.at + Slip.hold - now), execute: hold)
    }

    /// Без пальца — с клавиатуры, голосом: запись сразу запертая. Щелчок страница шлёт и после касания: палец своё уже сделал.
    func start(_ seat: Seat, isRound: Bool) {
        let now = ProcessInfo.processInfo.systemUptime
        guard step == .idle, grip.finger.map({ now - ($0.gone ?? now) > 1 }) ?? true else { return }
        self.seat = seat
        self.isRound = isRound
        begin(isLocked: true)
    }

    private func tapped(_ at: Double) {
        step = .idle
        // Нажали дважды подряд — переключаем один раз.
        guard at - lastTap > Slip.rest else { return }
        lastTap = at
        host?.tell(["t": "tap"])
    }

    private func held() {
        guard step == .pressed else { return }
        grip.take()
        begin(isLocked: false)
    }

    private func moved() {
        guard let finger = grip.finger, step == .running, !isLocked else { return }
        let slip = Slip(from: finger.start, to: finger.now)
        switch slip.now {
        case .cancel: cancel()
        case .lock: lock()
        default: stage?.follow(slip)
        }
    }

    private func released(isLost: Bool) {
        hold?.cancel()
        switch step {
        case .pressed:
            guard let finger = grip.finger, !isLost else { return step = .idle }
            // Палец ушёл в сторону — это было не нажатие.
            let way = hypot(finger.now.x - finger.start.x, finger.now.y - finger.start.y)
            way < 24 ? tapped(finger.at) : (step = .idle)
        case .running where !isLocked:
            guard let finger = grip.finger, !isLost else { return lock() }
            switch Slip(from: finger.start, to: finger.now).end(speed: finger.speed) {
            case .send: finish()
            case .cancel: cancel()
            case .lock: lock()
            }
        default: break
        }
    }

    // MARK: - запись

    private func begin(isLocked: Bool) {
        guard let host, !host.isCalling else { return step = .idle }
        let take: any Take = isRound ? RoundTake(studio) : VoiceTake(studio)
        guard take.isAllowed == true else {
            step = .idle
            guard take.isAllowed == nil else { return host.forbidden(isRound: isRound) }
            Task { await take.ask() }
            return
        }
        self.take = take
        self.isLocked = isLocked
        step = .running
        take.onBreak = { [weak self] in self?.interrupt() }
        host.feel(.light)
        let stage = RecordStage(take, seat: seat)
        self.stage = stage
        host.raise(stage)
        stage.onSend = { [weak self] in self?.finish() }
        stage.onPause = { [weak self] in self?.pause() }
        stage.onMore = { [weak self] in self?.resume() }
        stage.onBin = { [weak self] in self?.close(.deleted) }
        stage.onStop = { [weak self] in self?.cancel() }
        stage.onQuote = { [weak self] in self?.host?.tell(["t": "quote"]) }
        stage.onTick = { [weak self] in self?.tick() }
        stage.cut.onPlay = { [weak self] in self?.play() }
        stage.cut.onSeek = { [weak self] in self?.seek($0, isDone: $1) }
        stage.cut.onTrim = { [weak self] in self?.trimmed($0, isDone: $1) }
        stage.cut.onFeel = { [weak self] in self?.host?.feel($0) }
        stage.round?.onFeel = { [weak self] in self?.host?.feel($0) }
        stage.round?.onPlay = { [weak self] in self?.play() }
        stage.appear(isLocked: isLocked)
        host.tell(["t": "on", "video": .bool(isRound)])
        open()
    }

    private func open() {
        guard let take else { return }
        after { [weak self] in
            guard let self, self.take === take, step == .running else { return }
            guard await take.open() else {
                guard self.take === take else { return }
                host?.feel(.error)
                return take.seconds > take.least ? pause() : close(.dropped)
            }
        }
    }

    /// Следующее дело — после того, как кончится прежнее.
    @discardableResult private func after(_ job: @escaping () async -> Void) -> Task<Void, Never> {
        let before = work
        jobs += 1
        let next = Task { [weak self] in
            await before?.value
            await job()
            self?.jobs -= 1
        }
        work = next
        return next
    }

    private func tick() {
        guard let take, let stage else { return }
        if step == .running, take.seconds >= take.most { return pause() }
        guard step == .still, let tone else { return }
        (tone as? RoundPlayback)?.keep()
        let part = stage.cut.trim.part
        if tone.isPlaying, tone.time >= part.upperBound - 0.01 { ended() }
        stage.cut.show(time: tone.time, isPlaying: tone.isPlaying)
    }

    private func lock() {
        guard step == .running, !isLocked else { return }
        isLocked = true
        host?.feel(.rigid)
        stage?.lock()
    }

    /// Пауза: записанное можно послушать, обрезать, продолжить.
    func pause() {
        guard step == .running, let take, let stage else { return }
        guard take.seconds >= take.least else { return cancel() }
        step = .still
        isLocked = true
        host?.feel(.light)
        // Экран меняется сразу, запись дописывается следом.
        stage.still(take.seconds)
        after { [weak self] in
            await take.close()
            guard let self, self.take === take, step == .still else { return }
            stage.settle(take.seconds)
            guard let tone = await take.tone(), self.take === take, step == .still else { return }
            self.tone = tone
            tone.onEnd = { [weak self] in self?.ended() }
            if canSound { await studio.listen() }
            guard let round = tone as? RoundPlayback, let take = take as? RoundTake, self.tone === tone else { return }
            stage.round?.show(round)
            if canSound { round.play() }
            let pictures = await take.pictures(stage.cut.tiles, side: stage.cut.bounds.height * 3)
            if self.tone === tone { stage.cut.show(pictures) }
        }
        host?.tell(["t": "still"])
    }

    private func resume() {
        guard step == .still, let take, let stage, stage.isStill, canSound else { return }
        step = .running
        tone?.pause()
        tone = nil
        let trim = stage.cut.trim
        host?.feel(.light)
        stage.resume()
        host?.tell(["t": "on", "video": .bool(isRound)])
        if !trim.isWhole { after { take.cut(to: trim.part) } }
        open()
    }

    /// Звонок, Siri, ушли из приложения: записанное не пропадает.
    func interrupt() {
        hold?.cancel()
        switch step {
        case .pressed: step = .idle
        case .running: pause()
        case .still:
            tone?.pause()
            stage?.round?.hush(true)
        default: break
        }
    }

    /// Ушли из приложения.
    func away() {
        isAway = true
        mail.away()
        interrupt()
    }

    /// Вернулись или договорили: остановленный кружок снова крутится, молча.
    func back() {
        isAway = false
        mail.back()
        if step == .still, take?.isRound == true, let tone, !tone.isPlaying, canSound { sound(tone) }
    }

    // MARK: - прослушать

    private func play() {
        guard let tone, let stage, canSound else { return }
        host?.feel(.light)
        guard !tone.isPlaying else { return tone.pause() }
        let part = stage.cut.trim.part
        if tone.time < part.lowerBound || tone.time > part.upperBound - 0.05 { tone.time = part.lowerBound }
        sound(tone)
    }

    /// Пока запись стояла, звук мог побывать у звонка: сперва вернуть его себе.
    private func sound(_ tone: any Playback) {
        Task { [weak self, studio] in
            await studio.listen()
            guard let self, self.tone === tone, step == .still, canSound else { return }
            tone.play()
        }
    }

    /// Доиграло: голос останавливается на начале, кружок идёт по кругу — и снова молча.
    private func ended() {
        guard let tone, let stage else { return }
        tone.time = stage.cut.trim.part.lowerBound
        if take?.isRound == true { stage.round?.hush(true) } else { tone.pause() }
    }

    private func seek(_ time: Double, isDone: Bool) {
        guard let tone else { return }
        tone.time = time
        if isDone, !tone.isPlaying, canSound { sound(tone) }
    }

    /// Подвинули начало — играет с него, подвинули конец — его последняя секунда.
    private func trimmed(_ edge: Trim.Edge, isDone: Bool) {
        guard let tone, let stage else { return }
        let part = stage.cut.trim.part
        tone.pause()
        tone.time = edge == .from ? part.lowerBound : max(part.lowerBound, part.upperBound - 1)
        if isDone, canSound { sound(tone) }
    }

    // MARK: - конец

    /// Отправить.
    private func finish() {
        guard step == .running || step == .still && stage?.isStill == true, let take, let stage else { return }
        guard take.seconds >= take.least else {
            host?.feel(.error)
            return close(.dropped)
        }
        let part = step == .still && !stage.cut.trim.isWhole ? stage.cut.trim.part : nil, now = part ?? 0...take.seconds, id = mail.next()
        let shot = stage.round?.hold()?.jpegData(compressionQuality: 0.7)
        tone?.pause()
        host?.feel(.selection)
        // Сообщение встаёт в ленту сразу, файл догоняет его: последние слова ещё дописываются.
        host?.tell(["t": "sent", "id": .number(Double(id)), "video": .bool(take.isRound), "seconds": .number(now.upperBound - now.lowerBound),
                    "bars": .array(take.isRound ? [] : take.peaks(100, now).map { .number(($0 * 1000).rounded() / 1000) }),
                    "shot": shot.map { .string("data:image/jpeg;base64," + $0.base64EncodedString()) } ?? .null,
                    "from": stage.source.map(JSON.init) ?? .null])
        flying = stage
        leave(.sent)
        let closing = after { await take.close() }
        mail.send(id) {
            await closing.value
            let file = await take.save(part ?? 0...take.seconds)
            if file != nil { take.sweep() }
            return file
        }
        over()
    }

    /// Сообщение встаёт в ленту: `nest` — его место. `isRiding` — ленту повезёт приложение: запись тронется вместе с ней.
    func seen(_ nest: RecordStage.Nest?, isRiding: Bool) {
        flying?.land(in: nest)
        if !isRiding { flying?.fly() }
    }

    /// Лента тронулась за отправленным.
    func pushed() { flying?.fly() }

    func cancel() {
        switch step {
        case .running: close(.cancelled)
        case .still: close(.deleted)
        default: break
        }
    }

    /// Чат закрыли. Отправленное из него дойдёт и без него.
    func drop() {
        hold?.cancel()
        if step == .pressed { step = .idle }
        if step != .idle { close(.dropped) }
    }

    /// Страница началась заново или больше не нужна.
    func clear() {
        drop()
        mail.clear()
    }

    private func close(_ way: RecordStage.Way) {
        guard step != .idle, let take else { return }
        tone?.pause()
        if way == .deleted { host?.feel(.light) }
        let word: JSON = switch way { case .cancelled: "cancel"; case .deleted: "delete"; default: "drop" }
        host?.tell(["t": "off", "how": word, "from": stage.map { JSON($0.spot) } ?? .null])
        leave(way)
        after {
            await take.close()
            take.sweep()
        }
        over()
    }

    /// Всё, что видно, уходит само: своё поле страница уже показала. Окно убираем, даже если нас самих уже нет.
    private func leave(_ way: RecordStage.Way) {
        guard let stage else { return }
        stage.leave(way)
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) { [weak self, weak host = self.host] in
            MainActor.assumeIsolated {
                host?.lower(stage)
                if self?.stage === stage { self?.stage = nil }
            }
        }
    }

    /// Можно писать следующее. Звук возвращаем телефону, если его ещё не начали.
    private func over() {
        take = nil
        tone = nil
        step = .idle
        isLocked = false
        after { [weak self, studio] in
            guard let self else { return studio.leave(UIApplication.shared.applicationState == .background) }
            if take == nil { studio.leave(isAway) }
        }
    }

    // MARK: - место

    func place(_ seat: Seat) {
        self.seat = seat
        stage?.place(seat)
    }

    func ride(by way: Double, _ rides: [CABasicAnimation]) { stage?.ride(by: way, rides) }
}

extension JSON {
    init(_ rect: CGRect) {
        self = ["x": .number(rect.minX), "y": .number(rect.minY), "w": .number(rect.width), "h": .number(rect.height)]
    }
}
