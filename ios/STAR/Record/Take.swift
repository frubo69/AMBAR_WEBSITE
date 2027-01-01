import AVFoundation
import UIKit

/// Чем пишем: на телефоне — его микрофон и камера, на стенде — придуманные.
struct Studio {
    var ear: @MainActor () -> any Ear
    var eye: @MainActor () -> any Eye
    var tone: @MainActor (Data) -> (any Playback)?
    /// Стенд молчит: кружок там прослушивают без звука.
    var isSilent = false
    /// Запись кончилась, её слушают: динамик — в полную силу.
    var listen: @MainActor () async -> Void
    /// Больше ничего не нужно: вернуть телефону звук, каким он был. `true` — приложение уже в кармане.
    var leave: @MainActor (Bool) -> Void

    static let phone = Studio(ear: { PhoneEar() }, eye: { PhoneEye() }, tone: { PhonePlayback($0) },
                              listen: { await Desk.one.listen() }, leave: { isAway in Task { await Desk.one.leave(isAway: isAway) } })
}

/// То, что записывают, — голос или кружок: с начала до готового файла.
protocol Take: AnyObject {
    var isRound: Bool { get }
    /// Сколько записано — для часов: спрашивают перед каждым кадром.
    var seconds: Double { get }
    var level: Double { get }
    /// Дольше нельзя, короче — не запись.
    var most: Double { get }
    var least: Double { get }
    /// `nil` — телефон ещё не спрашивал.
    var isAllowed: Bool? { get }
    func ask() async
    func open() async -> Bool
    func close() async
    /// Оставить кусок. Дальше запись пойдёт за ним.
    func cut(to part: ClosedRange<Double>)
    func save(_ part: ClosedRange<Double>) async -> URL?
    /// Своё на диске больше не нужно.
    func sweep()
    /// Рисунок звука, от нуля до единицы: для полосы прослушивания и для сообщения.
    func bars(_ count: Int, _ part: ClosedRange<Double>?) -> [Double]
    func peaks(_ count: Int, _ part: ClosedRange<Double>) -> [Double]
    /// Проиграть то, что есть.
    func tone() async -> (any Playback)?
    var onBreak: () -> Void { get set }
}

final class VoiceTake: Take {
    let isRound = false, most = Tape.most, least = Tape.least
    private let ear: any Ear, player: (Data) -> (any Playback)?
    private var tape = Tape()
    private var clock = TapeClock()

    init(_ studio: Studio) {
        ear = studio.ear()
        player = studio.tone
    }

    var isAllowed: Bool? { ear.isAllowed }
    func ask() async { _ = await ear.ask() }

    var onBreak: () -> Void {
        get { ear.onBreak }
        set { ear.onBreak = newValue }
    }

    var seconds: Double { clock.show(tape.seconds) }
    var level: Double { clock.isOn ? tape.level : 0 }

    func open() async -> Bool {
        clock.start()
        let isFine = await ear.open { [weak self] piece, _ in
            guard let self, clock.isOn else { return }
            tape.add(piece)
            clock.hear()
        }
        if !isFine { clock.stop() }
        return isFine
    }

    func close() async {
        await ear.close()
        clock.stop()
    }

    func cut(to part: ClosedRange<Double>) { tape.cut(to: part) }
    func bars(_ count: Int, _ part: ClosedRange<Double>?) -> [Double] { tape.bars(count, part) }
    func peaks(_ count: Int, _ part: ClosedRange<Double>) -> [Double] { tape.peaks(count, part) }
    func tone() async -> (any Playback)? { player(tape.wav()) }

    func save(_ part: ClosedRange<Double>) async -> URL? {
        let place = Documents.place("Голосовое.m4a")
        return await tape.save(part, to: place) ? place : nil
    }

    func sweep() {}
}

/// Часы записи. Звук приходит кусками, а они идут ровно: между кусками добавляем прошедшее.
struct TapeClock {
    private(set) var isOn = false
    private var heardAt = 0.0, shown = 0.0

    mutating func start() { (isOn, heardAt, shown) = (true, 0, 0) }
    mutating func stop() { isOn = false }
    mutating func hear() { heardAt = CACurrentMediaTime() }

    mutating func show(_ seconds: Double) -> Double {
        guard isOn, heardAt > 0 else { return seconds }
        shown = max(shown, seconds + min(0.05, CACurrentMediaTime() - heardAt))
        return shown
    }
}

/// Кружок: голос берёт микрофон, картинку — камера, и сходятся они по часам телефона.
final class RoundTake: Take {
    let isRound = true, most = 59.5, least = 1.0
    let eye: any Eye
    private let ear: any Ear, isSilent: Bool
    private var tape = Tape(), films: [Film] = [], clock = TapeClock()
    private var reel: Reel?
    /// Сколько звука было до этого куска и миг его первого кадра: с него же идёт и звук.
    private var base = 0.0, origin: Double?
    /// Звук, который пришёл раньше, чем стал известен первый кадр.
    private var early: [(sound: [Int16], at: Double)] = []
    /// Кадр, на котором кусок кончился.
    private var end: CGImage?
    /// Всё, что легло на диск по дороге к готовому файлу.
    private var scraps: [URL] = []
    /// Камера проснулась.
    var onSight: () -> Void = {}

    init(_ studio: Studio) {
        ear = studio.ear()
        eye = studio.eye()
        isSilent = studio.isSilent
    }

    var isAllowed: Bool? {
        guard let hears = ear.isAllowed, let sees = eye.isAllowed else { return ear.isAllowed == false || eye.isAllowed == false ? false : nil }
        return hears && sees
    }

    func ask() async {
        if eye.isAllowed == nil { _ = await eye.ask() }
        if ear.isAllowed == nil { _ = await ear.ask() }
    }

    var onBreak: () -> Void = {} {
        didSet { (ear.onBreak, eye.onBreak) = (onBreak, onBreak) }
    }

    var seconds: Double { clock.show(tape.seconds) }
    var level: Double { clock.isOn ? tape.level : 0 }

    func open() async -> Bool {
        clock.start()
        (base, origin, early) = (tape.seconds, nil, [])
        guard let reel = await Reel.make() else { return shut() }
        self.reel = reel
        scraps.append(reel.place)
        // Микрофон и камера просыпаются разом: друг друга им ждать незачем.
        let hears = Task { [weak self, ear] in await ear.open { self?.hear($0, $1) } }
        let sees = await eye.open { reel.add($0, $1) }
        guard await hears.value, sees else { return shut() }
        onSight()
        // Первые кадры камера ещё ловит свет.
        try? await Task.sleep(for: .seconds(0.15))
        reel.start(CACurrentMediaTime())
        return true
    }

    private func shut() -> Bool {
        clock.stop()
        return false
    }

    private func hear(_ sound: [Int16], _ at: Double) {
        guard clock.isOn else { return }
        early.append((sound, at))
        flush()
        // Камера ещё спит: столько звука назад уже не понадобится.
        if early.count > 600 { early.removeFirst(300) }
    }

    /// Дописать звук, который пришёл, — с первого кадра и без дыр: сменили наушники — на их месте тишина.
    private func flush() {
        guard let origin = origin ?? reel?.origin else { return }
        self.origin = origin
        let rate = Double(Tape.rate)
        for (sound, at) in early {
            // Начинается кусок точно с первым кадром, дальше мелкую дрожь часов не трогаем.
            let due = base + at - origin, gap = due - tape.seconds, slack = tape.seconds > base ? 0.02 : 0
            if gap < -slack {
                let skip = Int((-gap * rate).rounded())
                if skip < sound.count { tape.add(Array(sound[skip...])) }
                continue
            }
            if gap > slack { tape.fit(due) }
            tape.add(sound)
        }
        if !early.isEmpty { clock.hear() }
        early = []
    }

    func close() async {
        await ear.close()
        let film = await reel?.close()
        flush()
        clock.stop()
        eye.close()
        // Закрывают и второй раз, когда отправляют уже остановленное: кусок давно подшит.
        guard let reel else { return }
        (self.reel, end) = (nil, reel.shot())
        let length = film.map { $0.upperBound - $0.lowerBound } ?? 0
        tape.fit(base + length)
        if length > 0 { films.append(Film(place: reel.place, whole: 0...length, part: 0...length)) }
    }

    /// Последний кадр.
    func shot() -> CGImage? { reel?.shot() ?? end }

    func cut(to part: ClosedRange<Double>) {
        films = Film.cut(films, to: part)
        tape.cut(to: part)
    }

    func bars(_ count: Int, _ part: ClosedRange<Double>?) -> [Double] { tape.bars(count, part) }
    func peaks(_ count: Int, _ part: ClosedRange<Double>) -> [Double] { tape.peaks(count, part) }

    private func scrap(_ name: String) -> URL {
        let place = Documents.place(name)
        scraps.append(place)
        return place
    }

    func sweep() {
        scraps.forEach(Documents.forget)
        scraps = []
    }

    func tone() async -> (any Playback)? {
        let sound = scrap("Звук.wav")
        guard !films.isEmpty, (try? tape.wav().write(to: sound)) != nil else { return nil }
        return try? await RoundPlayback(Film.join(films, sound: sound), isSilent: isSilent)
    }

    /// Кадры для полосы, через равные доли.
    func pictures(_ count: Int, side: Double) async -> [CGImage] { await Film.pictures(films, count, side) }

    func save(_ part: ClosedRange<Double>) async -> URL? {
        // Склейка съест с конца столько же, сколько снимет с начала, — на это и тишина.
        let sound = scrap("Звук.m4a")
        guard !films.isEmpty, await tape.save(part, to: sound, tail: 0.1) else { return nil }
        return await Film.press(Film.cut(films, to: part), sound: sound)
    }
}
