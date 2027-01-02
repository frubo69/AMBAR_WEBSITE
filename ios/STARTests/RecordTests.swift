#if STAND
import AVFoundation
import Testing
import UIKit
@testable import STAR

/// Палец при записи: числа телеграма.
struct SlipTests {
    private func slip(_ left: Double, _ up: Double) -> Slip { Slip(from: CGPoint(x: 400, y: 900), to: CGPoint(x: 400 - left, y: 900 - up)) }

    @Test func `вправо и вниз не считается`() {
        let slip = slip(-80, -30)
        #expect(slip == Slip() && slip.now == nil && slip.scale == 1 && slip.lock == 0 && slip.hint == 0)
    }

    @Test func `увели далеко — ждать, пока отпустят, незачем`() {
        #expect(slip(150, 0).now == nil && slip(151, 0).now == .cancel)
        #expect(slip(0, 110).now == nil && slip(0, 111).now == .lock)
    }

    @Test func `отпустили: решает сторона, в которую увели дальше, или бросок`() {
        let still = CGVector.zero
        #expect(slip(100, 0).end(speed: still) == .send && slip(101, 0).end(speed: still) == .cancel)
        #expect(slip(0, 60).end(speed: still) == .send && slip(0, 61).end(speed: still) == .lock)
        #expect(slip(50, 20).end(speed: CGVector(dx: -401, dy: 0)) == .cancel && slip(20, 50).end(speed: CGVector(dx: 0, dy: -401)) == .lock)
        #expect(slip(101, 90).end(speed: still) == .cancel && slip(101, 102).end(speed: still) == .lock)
        #expect(slip(0, 0).end(speed: CGVector(dx: 0, dy: -900)) == .send)   // палец соскользнул, уже отрываясь
    }

    @Test func `круг сжимается, замок закрывается, слова отстают вдвое`() {
        #expect(slip(150, 0).scale == 0.5 && slip(500, 0).scale == 0.4)
        #expect(slip(0, 52.5).lock == 0.5 && slip(0, 300).lock == 1)
        #expect(slip(8, 0).hint == 0 && slip(48, 0).hint == 20)
    }
}

/// Записанный звук: громкость, столбики, обрезка, файл.
struct TapeTests {
    private func tape(_ parts: [(seconds: Double, loud: Int16)]) -> Tape {
        var tape = Tape()
        for part in parts { tape.add(Array(repeating: part.loud, count: Int(part.seconds * Double(Tape.rate)))) }
        return tape
    }

    @Test func `громкость — по последней сороковой доле секунды`() {
        #expect(Tape().level == 0 && tape([(0.01, 4000)]).level == 0)
        #expect(tape([(1, 20000), (0.025, -4000)]).level == 1)
    }

    @Test func `столбики: тихое видно тихим, а один хлопок не прижимает остальное к полу`() {
        #expect(tape([(1, 100)]).bars(10).allSatisfy { abs($0 - 0.04) < 0.001 })
        let clap = tape([(0.9, 3000), (0.1, 32000)]).bars(10)
        #expect(clap.last == 1 && clap.dropLast().allSatisfy { $0 > 0.25 })
        #expect(Tape().bars(5) == [0, 0, 0, 0, 0] && tape([(1, 100)]).bars(0).isEmpty)
    }

    @Test func `для сообщения мера та же, что у сервера: самое громкое — единица, а шум — не громкое`() {
        let half = tape([(0.5, 2000), (0.5, 8000)]).peaks(4, 0...1)
        #expect(half == [0.25, 0.25, 1, 1])
        #expect(tape([(1, 256)]).peaks(2, 0...1) == [0.25, 0.25])
        #expect(tape([(0.5, 2000), (0.5, 8000)]).peaks(2, 0...0.5) == [1, 1])
    }

    @Test func `отрезали — дальше пишется за тем, что осталось`() {
        var tape = tape([(1, 8000), (1, 0)])
        tape.cut(to: 1...2)
        #expect(tape.seconds == 1 && tape.bars(4).allSatisfy { $0 == 0 })
        tape.add(Array(repeating: 8000, count: Tape.rate))
        #expect(tape.seconds == 2 && tape.peaks(2, 0...2) == [0, 1])
        tape.cut(to: 0...9)
        #expect(tape.seconds == 2)
    }

    @Test func `ровно столько, сколько картинки`() {
        var tape = tape([(1, 8000)])
        tape.fit(0.51)
        #expect(tape.seconds == 0.51)
        tape.fit(0.5)
        tape.fit(1)
        #expect(tape.seconds == 1 && tape.peaks(2, 0...1) == [1, 0])
        tape.fit(-1)
        #expect(tape.seconds == 0 && tape.level == 0)
    }

    @Test func `послушать: обычный звуковой файл, края без щелчка`() {
        let wav = tape([(0.5, 8000)]).wav(), sound = wav.dropFirst(44).withUnsafeBytes { Array($0.bindMemory(to: Int16.self)) }
        #expect(wav.count == 44 + 48_000 && String(decoding: wav.prefix(4), as: UTF8.self) == "RIFF" && String(decoding: wav[8..<16], as: UTF8.self) == "WAVEfmt ")
        #expect(sound.count == 24_000 && sound.first == 0 && sound.last == 0 && sound[12_000] == 8000)
    }

    @Test func `файл для отправки: кусок и тишина следом`() async throws {
        let place = Documents.place("Голосовое.m4a")
        #expect(await tape([(2, 8000)]).save(0.5...1.5, to: place, tail: 0.1))
        let file = try AVAudioFile(forReading: place)
        #expect(file.fileFormat.sampleRate == 48_000 && file.fileFormat.channelCount == 1 && abs(Double(file.length) / 48_000 - 1.1) < 0.05)
        #expect(!(await Tape().save(0...1, to: place)))
    }
}

/// Обрезка: края, куски ролика.
struct TrimTests {
    @Test func `края не сходятся ближе наименьшего и не выходят за запись`() {
        var trim = Trim(length: 10, least: 2)
        #expect(trim.isWhole && trim.part == 0...10)
        trim.move(.from, to: 9.5)
        #expect(trim.part == 8...10 && !trim.isWhole)
        trim.move(.to, to: 0)
        #expect(trim.part == 8...10)
        trim.move(.from, to: -5)
        trim.move(.to, to: 1)
        #expect(trim.part == 0...2 && trim.clamp(5) == 2 && trim.clamp(-1) == 0)
        trim.move(.to, to: 99)
        #expect(trim.isWhole)
    }

    @Test func `запись короче наименьшего — вся`() {
        var trim = Trim(length: 0.7, least: 1)
        trim.move(.from, to: 0.5)
        #expect(trim.isWhole)
    }

    private func film(_ part: ClosedRange<Double>, of whole: ClosedRange<Double> = 0...2) -> Film { Film(place: base, whole: whole, part: part) }

    @Test func `от склейки остаются только нужные куски`() {
        let films = [film(0...2), film(0...2), film(0...2)]
        #expect(Film.cut(films, to: 1...5).map(\.part) == [1...2, 0...2, 0...1])
        #expect(Film.cut(films, to: 0...6) == films && Film.cut(films, to: 2...4).map(\.part) == [0...2])
        #expect(Film.cut(films, to: 1.99...2.5).map(\.part) == [0...0.5])     // половинка кадра не в счёт
        #expect(Film.cut([film(1...2)], to: 0.5...1).map(\.part) == [1.5...2]) // уже отрезанное остаётся отрезанным
    }

    @Test func `целый файл уходит, как снят`() {
        #expect(film(0...2).isWhole && film(0...1.95).isWhole && !film(0...1.8).isWhole && !film(0.01...2).isWhole)
    }
}

/// Где на экране полоса записи и круг.
struct SeatTests {
    private let seat = Seat(key: CGRect(x: 382, y: 862, width: 46, height: 46), field: CGRect(x: 66, y: 811, width: 308, height: 97),
                            clip: CGRect(x: 12, y: 862, width: 46, height: 46))

    @Test func `пишем — от скрепки до конца поля, слушаем — от поля до конца кнопки`() {
        #expect(seat.bar == CGRect(x: 12, y: 811, width: 362, height: 97) && seat.strip == CGRect(x: 66, y: 811, width: 362, height: 97))
        #expect(seat.row == CGRect(x: 66, y: 862, width: 308, height: 46))    // над ней — ответ на сообщение
    }

    @Test func `строка у поля своя: выше кнопки, и низ у них разный`() {
        var seat = Seat(key: CGRect(x: 354, y: 844, width: 40, height: 40), field: CGRect(x: 72, y: 790, width: 276, height: 94))
        #expect(seat.row == CGRect(x: 72, y: 844, width: 276, height: 40))   // прежняя страница высоту не называет
        seat.high = 42
        #expect(seat.row == CGRect(x: 72, y: 842, width: 276, height: 42))
    }

    @Test func `круг — чуть выше середины того, что видно, и не меньше, чем в телеграме`() {
        let size = CGSize(width: 440, height: 956)
        let whole = RoundView.circle(in: size, top: 62, keyboard: 0, floor: 862)
        #expect(whole.size == CGSize(width: 369, height: 369) && whole.minX == 35.5 && abs(whole.minY - 197.9) < 0.01)
        #expect(RoundView.circle(in: size, top: 62, keyboard: 347, floor: 549).minY == 62)
        let small = RoundView.circle(in: CGSize(width: 320, height: 568), top: 20, keyboard: 253, floor: 268)
        #expect(small == CGRect(x: 44, y: 20, width: 232, height: 232))
        #expect(RoundView.circle(in: CGSize(width: 320, height: 300), top: 20, keyboard: 200, floor: 60).width == 160)
    }

    @Test func `клавиатура стоит — круг ниже выреза с первого же мига`() {
        var seat = seat
        for path in [\Seat.key, \.field, \.clip] { seat[keyPath: path].origin.y -= 313 }
        (seat.top, seat.keyboard) = (68, 347)
        let stage = RecordStage(RoundTake(.stand), seat: seat)
        stage.frame = CGRect(x: 0, y: 0, width: 420, height: 912)
        stage.layoutIfNeeded()
        #expect(stage.round?.circle == CGRect(x: 25.5, y: 68, width: 369, height: 369))
    }
}

// MARK: - сама запись

/// Микрофон, которому подсказывают, что он слышит.
private final class TestEar: Ear {
    var isAllowed: Bool? = true, isFine = true, onBreak: () -> Void = {}
    private(set) var log: [String] = []
    private var hear: (([Int16], Double) -> Void)?

    func ask() async -> Bool {
        log.append("вопрос")
        isAllowed = true
        return true
    }

    func open(_ hear: @escaping @MainActor ([Int16], Double) -> Void) async -> Bool {
        log.append("микрофон")
        if isFine { self.hear = hear }
        return isFine
    }

    func close() async {
        if hear != nil { log.append("тишина") }
        hear = nil
    }

    func say(_ seconds: Double) { hear?(Array(repeating: 8000, count: Int(seconds * Double(Tape.rate))), CACurrentMediaTime()) }
}

private final class TestTone: Playback {
    var time = 0.0, isPlaying = false, onEnd: () -> Void = {}
    func play() { isPlaying = true }
    func pause() { isPlaying = false }
}

private final class TestHost: RecorderHost {
    private(set) var told: [JSON] = [], felt: [Feel] = [], banned: [Bool] = [], raised = 0
    var isCalling = false
    func tell(_ what: JSON) { told.append(what) }
    func feel(_ feel: Feel) { felt.append(feel) }
    func forbidden(isRound: Bool) { banned.append(isRound) }
    func raise(_ stage: RecordStage) { raised += 1 }
    func lower(_ stage: RecordStage) { raised -= 1 }
    var words: [String] { told.compactMap { $0["t"].string } }
}

/// Палец, сошедший с места рывком: сдвиг начинается с нуля там, где его узнали.
final class TestPan: UIPanGestureRecognizer {
    var place = CGPoint.zero, shift = CGPoint.zero, now = UIGestureRecognizer.State.possible, fingers = 0
    override var state: UIGestureRecognizer.State { get { now } set { now = newValue } }
    override var numberOfTouches: Int { fingers }
    override func location(in view: UIView?) -> CGPoint { place }
    override func translation(in view: UIView?) -> CGPoint { shift }
}

/// Полоса прослушивания под пальцем: 264 точки на десять секунд, по краям ещё по 16.
struct CutTests {
    private let cut = Cut(), pan = TestPan(), touch = TestTouch()

    init() {
        cut.frame = CGRect(x: 0, y: 0, width: 296, height: 40)
        cut.open(length: 10, bars: [], accent: .red, isDay: false)
    }

    private func down(_ x: Double) {
        touch.place.x = x
        #expect(cut.gestureRecognizer(pan, shouldReceive: touch))
        pan.fingers += 1
    }

    private func drag(_ places: Double...) {
        for (at, place) in places.enumerated() {
            (pan.place.x, pan.now) = (place, at == 0 ? .began : at == places.count - 1 ? .ended : .changed)
            cut.dragged(pan)
        }
        pan.fingers = 0
    }

    @Test func `рванули с края — едет край, как бы быстро ни вели`() {
        var seeks = 0
        cut.onSeek = { _, _ in seeks += 1 }
        down(290)
        drag(230, 158)                                                       // взялись на 10 правее края — он на 148-й
        #expect(cut.trim.part == 0...5)
        down(6)
        drag(60, 72)
        #expect(abs(cut.trim.part.lowerBound - 2.5) < 0.01 && cut.trim.part.upperBound == 5)
        #expect(seeks == 0)
    }

    @Test func `взялись за середину — едет место, края стоят`() {
        var places: [Double] = []
        cut.onSeek = { time, _ in places.append(time) }
        down(100)
        drag(280, 148)                                                       // узнали у самого края, но брались не за него
        #expect(places == [10, 5] && cut.trim.isWhole)
    }

    @Test func `второй палец край не перехватывает`() {
        down(290)
        down(150)
        drag(280, 158)
        #expect(cut.trim.part == 0...5)
    }

    @Test func `пауза есть, только пока запись заперта`() {
        let latch = Latch()
        #expect(latch.key.isHidden)
        latch.appear(isLocked: false, isDay: false)
        #expect(latch.key.isHidden)
        latch.shut()
        #expect(!latch.key.isHidden)
        latch.give()
        #expect(latch.key.isHidden)
        latch.appear(isLocked: true, isDay: false)
        #expect(!latch.key.isHidden)
        latch.vanish()
        #expect(latch.key.isHidden)
    }
}

final class TestTouch: UITouch {
    var place = CGPoint(x: 405, y: 885), time = 0.0
    /// Чьи жесты слушают это касание.
    var around: [UIGestureRecognizer] = []
    override var timestamp: TimeInterval { time }
    override var gestureRecognizers: [UIGestureRecognizer]? { around }
    override func location(in view: UIView?) -> CGPoint { place }
}

struct RecorderTests {
    private final class Box { var tone: TestTone?, log: [String] = [] }
    private let host = TestHost(), ear = TestEar(), touch = TestTouch(), box = Box(), recorder: Recorder
    private let seat = Seat(key: CGRect(x: 382, y: 862, width: 46, height: 46), field: CGRect(x: 66, y: 862, width: 308, height: 46),
                            clip: CGRect(x: 12, y: 862, width: 46, height: 46))

    init() {
        recorder = Recorder(host: host, studio: Studio(ear: { [ear] in ear }, eye: { StandEye() }, tone: { [box] _ in
            box.tone = TestTone()
            return box.tone
        }, listen: { [box] in box.log.append("слушаем") }, leave: { [box] in box.log.append($0 ? "вернул в кармане" : "вернул") }))
    }

    private func wait(_ isDone: () -> Bool) async throws {
        for _ in 0..<600 where !isDone() { try await Task.sleep(for: .milliseconds(5)) }
        #expect(isDone())
    }

    /// С клавиатуры: запись заперта сразу.
    private func begin(_ seconds: Double = 1) async {
        recorder.start(seat, isRound: false)
        await settle()
        ear.say(seconds)
    }

    private func down(ago: Double) {
        touch.time = ProcessInfo.processInfo.systemUptime - ago
        recorder.grip.touchesBegan([touch], with: UIEvent())
    }

    private func drag(_ left: Double, _ up: Double) {
        (touch.place, touch.time) = (CGPoint(x: 405 - left, y: 885 - up), touch.time + 0.2)
        recorder.grip.touchesMoved([touch], with: UIEvent())
    }

    private func release() {
        touch.time += 0.01
        recorder.grip.touchesEnded([touch], with: UIEvent())
    }

    /// Держат кнопку.
    private func hold() async throws {
        down(ago: 0.3)
        recorder.press(seat, isRound: false)
        #expect(recorder.step == .pressed)
        try await wait { recorder.step == .running }
        await settle()
        ear.say(1)
    }

    @Test func `с клавиатуры пишет сразу и без пальца`() async {
        await begin()
        #expect(recorder.step == .running && recorder.isLocked && recorder.isBusy && host.raised == 1)
        #expect(host.words == ["on"] && host.told[0]["video"] == false && host.felt == [.light] && ear.log == ["микрофон"])
    }

    /// Отправили. Ответ — номер записи.
    private func send() throws -> Int {
        recorder.stage?.onSend()
        #expect(host.words.last == "sent")
        return try #require(host.told.last?["id"].int)
    }

    /// Страница узнала, что файл с этим номером готов.
    private func offered(_ id: Int) async throws { try await wait { host.told.contains { $0["t"] == "file" && $0["id"].int == id } } }

    @Test func `отправил: сообщение — сразу, файл — следом, а писать можно уже следующее`() async throws {
        await begin()
        let id = try send(), sent = try #require(host.told.last)
        #expect(host.words == ["on", "sent"] && host.felt.last == .selection && recorder.step == .idle && recorder.isBusy)
        #expect(abs(try #require(sent["seconds"].double) - 1) < 0.06 && sent["bars"].array?.count == 100 && sent["shot"].isNull && sent["from"]["w"].double != nil)
        #expect(sent["bars"].array?.first?.double == 1)
        try await offered(id)
        #expect(ear.log == ["микрофон", "тишина"] && box.log == ["вернул"])
        // По имени страница и узнаёт, чей он. Расширения нет: рисовать такому значок веб-вью не станет.
        #expect(recorder.mail.file(id)?.lastPathComponent == "\(id)")
        recorder.mail.took(id)
        #expect(!recorder.isBusy && recorder.mail.file(id) == nil)
    }

    @Test func `следующую начали сразу: прежняя дописывается и уходит первой, а звук не отдаём`() async throws {
        await begin()
        let first = try send()
        await begin(0.6)
        #expect(recorder.step == .running && box.log.isEmpty && host.raised == 2)
        let second = try send()
        try await offered(first)
        #expect(second != first && !host.told.contains { $0["t"] == "file" && $0["id"].int == second })
        recorder.mail.took(first)
        try await offered(second)
        #expect(box.log == ["вернул"])
    }

    @Test func `вышел из чата сразу после отправки — запись всё равно дойдёт, а начавшейся заново странице её не предложим`() async throws {
        await begin()
        let id = try send()
        recorder.drop()
        try await offered(id)
        await begin()
        let lost = try send()
        recorder.clear()
        #expect(!recorder.isBusy)
        try await Task.sleep(for: .seconds(0.3))
        #expect(!host.told.contains { $0["id"].int == lost && $0["t"] != "sent" })
    }

    @Test func `телефон убрали посреди записи: она на паузе, звук не трогаем, пока не вернулись`() async throws {
        await begin()
        recorder.away()
        await settle()
        #expect(recorder.step == .still && box.log.isEmpty && box.tone != nil)
        recorder.stage?.cut.onPlay()
        await settle()
        #expect(box.tone?.isPlaying == false)
        recorder.back()
        await settle()
        #expect(box.tone?.isPlaying == false)                                 // голосовое само не заиграет
        recorder.stage?.cut.onPlay()
        await settle()
        #expect(box.tone?.isPlaying == true && box.log == ["слушаем"])
        recorder.away()
        _ = try send()
        await settle()
        #expect(box.log.last == "вернул в кармане")
    }

    @Test func `слишком коротко — не запись`() async {
        await begin(0.3)
        recorder.stage?.onSend()
        #expect(host.words == ["on", "off"] && host.told[1]["how"] == "drop" && host.felt == [.light, .error] && recorder.step == .idle)
    }

    @Test func `остановил, послушал, продолжил, отправил всё вместе`() async throws {
        await begin()
        recorder.stage?.onPause()
        #expect(recorder.step == .still && host.words == ["on", "still"] && host.felt == [.light, .light])
        await settle()
        let tone = try #require(box.tone), cut = try #require(recorder.stage?.cut)
        #expect(ear.log == ["микрофон", "тишина"] && box.log == ["слушаем"] && !tone.isPlaying)
        cut.onPlay()
        await settle()
        #expect(tone.isPlaying && box.log == ["слушаем", "слушаем"])         // звук мог побывать у звонка: вернули себе
        tone.time = 1
        recorder.stage?.onTick()                                             // доиграл — встал на начало
        #expect(!tone.isPlaying && tone.time == 0)
        cut.onSeek(0.4, true)
        await settle()
        #expect(tone.isPlaying && tone.time == 0.4)
        recorder.stage?.onMore()
        await settle()
        #expect(recorder.step == .running && !tone.isPlaying && ear.log.last == "микрофон" && host.words.last == "on")
        ear.say(0.5)
        recorder.stage?.onSend()
        #expect(abs(try #require(host.told.last?["seconds"].double) - 1.5) < 0.06)
    }

    @Test func `удалил прослушанное — корзина, отменил запись — другая`() async {
        await begin()
        recorder.stage?.onPause()
        recorder.stage?.onBin()
        #expect(host.told.last?["how"] == "delete" && host.told.last?["from"]["w"].double != nil && recorder.step == .idle && host.felt.count == 3)
        await settle()
        await begin()
        recorder.stage?.onStop()
        #expect(host.told.last?["how"] == "cancel" && recorder.step == .idle)
    }

    @Test func `время вышло — остановилась сама`() async {
        await begin(Tape.most)
        recorder.stage?.onTick()
        #expect(recorder.step == .still && host.words.last == "still")
    }

    @Test func `крестик у ответа — страница уберёт его сама`() async {
        await begin()
        recorder.stage?.onQuote()
        #expect(host.words == ["on", "quote"])
    }

    @Test func `чат закрыли, пока микрофон ещё просыпался`() async {
        recorder.start(seat, isRound: false)
        recorder.drop()
        await settle()
        #expect(host.words == ["on", "off"] && host.told[1]["how"] == "drop" && ear.log.isEmpty && box.log == ["вернул"])
    }

    @Test func `идёт звонок — не пишем; позвонили посреди записи — она на паузе`() async {
        host.isCalling = true
        recorder.start(seat, isRound: false)
        #expect(recorder.step == .idle && host.told.isEmpty)
        host.isCalling = false
        await begin()
        host.isCalling = true
        ear.onBreak()
        await settle()
        #expect(recorder.step == .still && box.log.isEmpty)                  // звук сейчас у звонка
        recorder.stage?.onMore()
        recorder.stage?.cut.onPlay()
        await settle()
        #expect(recorder.step == .still && box.tone?.isPlaying == false && box.log.isEmpty)
        host.isCalling = false
        recorder.stage?.cut.onPlay()
        await settle()
        #expect(box.tone?.isPlaying == true && box.log == ["слушаем"])
    }

    @Test func `телефон не пускает к микрофону`() async {
        ear.isAllowed = false
        recorder.start(seat, isRound: false)
        #expect(host.banned == [false] && recorder.step == .idle)
        ear.isAllowed = nil                                                  // ещё не спрашивал — спросит, а запись начнут заново
        recorder.start(seat, isRound: false)
        await settle()
        #expect(ear.log == ["вопрос"] && recorder.step == .idle && host.told.isEmpty)
    }

    @Test func `микрофон не открылся`() async {
        ear.isFine = false
        await begin()
        #expect(recorder.step == .idle && host.felt == [.light, .error] && host.told.last?["how"] == "drop")
    }

    // MARK: - палец

    @Test func `коснулись — микрофон сменился камерой, а два касания подряд — одно`() {
        for ago in [0.9, 0.7, 0.3] {
            down(ago: ago)
            release()
            recorder.press(seat, isRound: false)
        }
        #expect(host.words == ["tap", "tap"] && recorder.step == .idle)
    }

    @Test func `щелчок, который страница шлёт после касания, записи не начинает`() {
        down(ago: 0.1)
        release()
        recorder.start(seat, isRound: false)
        #expect(recorder.step == .idle && host.told.isEmpty)
    }

    @Test func `ушёл с кнопки, не дождавшись, — ни записи, ни касания`() {
        down(ago: 0)
        recorder.press(seat, isRound: false)
        drag(30, 0)
        release()
        #expect(recorder.step == .idle && host.told.isEmpty)
    }

    @Test func `держали и отпустили — ушло`() async throws {
        try await hold()
        #expect(!recorder.isLocked)
        drag(20, 0)
        release()
        #expect(host.words == ["on", "sent"])
    }

    @Test func `увели влево — отмена, не дожидаясь, пока отпустят`() async throws {
        try await hold()
        drag(151, 0)
        #expect(host.told.last?["how"] == "cancel" && recorder.step == .idle)
        release()
        #expect(host.words == ["on", "off"])
    }

    @Test func `увели вверх — заперта: палец больше не нужен`() async throws {
        try await hold()
        drag(0, 111)
        #expect(recorder.isLocked && host.felt == [.light, .rigid])
        drag(200, 111)
        release()
        #expect(recorder.step == .running && host.words == ["on"])
    }

    @Test func `палец забрала система — запись заперта, а не пропала`() async throws {
        try await hold()
        recorder.grip.touchesCancelled([touch], with: UIEvent())
        #expect(recorder.step == .running && recorder.isLocked)
    }
}

/// Почта: записанное уходит странице, что бы ни случилось с чатом и с самим приложением.
struct MailTests {
    private final class Log { var told: [String] = [], tries = 0 }
    private let log = Log(), mail: Mail

    init() {
        mail = Mail { [log] in log.told.append("\($0["t"].string ?? "") \($0["id"].int ?? 0)") }
    }

    private func file() -> URL {
        let place = Documents.place("Голосовое.m4a")
        try? Data([1]).write(to: place)
        return place
    }

    @Test func `по одному и по порядку, даже если вторая готова раньше`() async {
        var go: CheckedContinuation<Void, Never>?
        mail.send(mail.next()) {
            await withCheckedContinuation { go = $0 }
            return file()
        }
        mail.send(mail.next()) { file() }
        await settle()
        #expect(log.told.isEmpty && !mail.isEmpty)
        go?.resume()
        await settle()
        #expect(log.told == ["file 1"])
        mail.took(2)                                                          // её ещё не просили — но раз забрали, то забрали
        mail.took(1)
        mail.took(1)
        await settle()
        #expect(log.told == ["file 1", "file 1"] && mail.isEmpty)
    }

    @Test func `не собралось — ещё раз, и только потом «не вышло»`() async {
        mail.send(mail.next()) {
            log.tries += 1
            return nil
        }
        mail.send(mail.next()) { file() }
        await settle()
        #expect(log.tries == 2 && log.told == ["lost 1", "file 2"])
    }

    @Test func `в кармане не собралось — соберём, когда вернутся, а готовое предложим снова`() async {
        mail.away()
        mail.send(mail.next()) {
            log.tries += 1
            return log.tries > 1 ? file() : nil
        }
        await settle()
        #expect(log.tries == 1 && log.told.isEmpty && !mail.isEmpty)
        mail.back()
        await settle()
        #expect(log.tries == 2 && log.told == ["file 1"])
        mail.away()
        mail.back()
        #expect(log.told == ["file 1", "file 1"])
    }

    @Test func `страница занята — предлагаем ещё раз через две секунды, а в кармане не частим`() async throws {
        mail.send(mail.next()) { file() }
        await settle()
        #expect(log.told.count == 1)
        try await Task.sleep(for: .seconds(2.2))
        #expect(log.told.count == 2)
        mail.away()
        try await Task.sleep(for: .seconds(2.2))
        #expect(log.told.count == 2)
    }
}

/// Кружок целиком: придуманные камера и голос стенда, настоящее сжатие и настоящий файл.
struct RoundFileTests {
    private func lengths(_ place: URL) async throws -> (picture: Double, sound: Double, size: CGSize) {
        let film = AVURLAsset(url: place)
        let picture = try #require(try await film.loadTracks(withMediaType: .video).first), sound = try #require(try await film.loadTracks(withMediaType: .audio).first)
        return (try await picture.load(.timeRange).duration.seconds, try await sound.load(.timeRange).duration.seconds, try await picture.load(.naturalSize))
    }

    private func shoot(_ take: RoundTake, _ seconds: Double) async throws {
        #expect(await take.open())
        try await Task.sleep(for: .seconds(seconds))
        await take.close()
    }

    @Test func `одним куском: картинка со звуком одной длины`() async throws {
        let take = RoundTake(.stand)
        try await shoot(take, 1.2)
        let whole = take.seconds, place = try #require(await take.save(0...whole)), file = try await lengths(place)
        #expect(whole > 0.8 && take.shot() != nil && file.size == CGSize(width: 480, height: 480))
        #expect(abs(file.picture - whole) < 0.05 && abs(file.sound - file.picture) < 0.05)
    }

    @Test func `двумя кусками и с обрезкой: в файле только то, что оставили`() async throws {
        let take = RoundTake(.stand)
        try await shoot(take, 0.9)
        let first = take.seconds
        try await shoot(take, 0.9)
        let whole = take.seconds
        #expect(first > 0.5 && whole > first + 0.5)
        let place = try #require(await take.save(0.3...whole - 0.3)), file = try await lengths(place)
        #expect(abs(file.picture - (whole - 0.6)) < 0.08 && abs(file.sound - file.picture) < 0.05)
        #expect(await take.pictures(4, side: 60).count == 4)
        take.cut(to: 0.2...first)
        #expect(abs(take.seconds - (first - 0.2)) < 0.01)
    }
}

/// Что бывает с кружком, когда из приложения уходят.
struct RoundAwayTests {
    private let host = TestHost()

    @Test func `съёмку оборвали — написанное по секунде читается`() async throws {
        var made: CVPixelBuffer?
        CVPixelBufferCreate(nil, 480, 480, kCVPixelFormatType_32BGRA, [kCVPixelBufferIOSurfacePropertiesKey: [:]] as CFDictionary, &made)
        let frame = try #require(made), reel = try #require(await Reel.make())
        reel.start(0)
        for count in 0..<100 { await reel.pour(frame, Double(count) / 30) }
        let broken = Documents.place("Обрывок.mov")
        for _ in 0..<100 {
            try? FileManager.default.removeItem(at: broken)
            try FileManager.default.copyItem(at: reel.place, to: broken)
            if await Reel.length(broken) >= 2 { break }
            try await Task.sleep(for: .milliseconds(20))
        }
        let readable = await Reel.length(broken), nothing = await Reel.length(Documents.place("нет.mov"))
        #expect(readable >= 2 && nothing == 0)
        #expect(abs(try #require(await reel.close()).upperBound - 100 / 30) < 0.01)
    }

    @Test func `прослушивание: ушли — стоит, вернулись — снова крутится, и молча`() async throws {
        let recorder = Recorder(host: host, studio: .stand)
        func wait(_ isDone: () -> Bool) async throws {
            for _ in 0..<600 where !isDone() { try await Task.sleep(for: .milliseconds(10)) }
            #expect(isDone())
        }
        recorder.start(Seat(), isRound: true)
        try await wait { recorder.stage?.round?.isAwake == true }
        try await Task.sleep(for: .seconds(1.5))
        recorder.stage?.onPause()
        try await wait { recorder.tone?.isPlaying == true }
        let film = try #require(recorder.tone as? RoundPlayback)
        recorder.stage?.round?.hush(false)
        recorder.away()
        #expect(!film.isPlaying && film.isMuted)
        recorder.back()
        try await wait { film.isPlaying }
        recorder.drop()
    }

    @Test func `камера проснулась уже на паузе — следующий кусок не останется мутным`() {
        let round = RoundView(eye: StandEye(), isDay: false) { nil }
        round.rest()
        round.see()
        #expect(!round.isAwake)
        round.resume()
        round.see()
        #expect(round.isAwake)
        round.rest()
        round.resume()
        #expect(!round.isAwake)                                               // и прежний кусок тут ни при чём
    }
}

/// Клавиатура от поля, которое выбрала сама страница, и что приложение обещает странице.
struct RecordWordsTests {
    @Test func `поле выбрали из кода: клавиатура встаёт, если её просили, и только сейчас; при записи — никогда`() async throws {
        let rule = FocusRule()
        #expect(rule.way == .usual)
        rule.ask(for: nil)
        #expect(rule.way == .raise)
        try await Task.sleep(for: .seconds(0.55))
        #expect(rule.way == .usual)
        rule.isBarred = { true }
        rule.ask(for: nil)
        #expect(rule.way == .never)
    }

    @Test func `углы экрана и слова, которые приложение знает`() {
        let new = Bridge.script(telegram: false, attach: true), old = Bridge.script(telegram: false, attach: false)
        #expect(new.contains("'rise', 'keys', 'trip', 'grab', 'bundle', 'foot', 'attach', 'files', 'record']") && new.contains("corner: \(Bridge.corner)"))
        #expect(old.contains("'bundle', 'foot']") && !old.contains("'record'"))
    }

    @Test func `кадр камеры — середина квадратом, а мутный по нему уже не разглядеть`() throws {
        var frame: CVPixelBuffer?
        CVPixelBufferCreate(nil, 360, 640, kCVPixelFormatType_32BGRA, [kCVPixelBufferIOSurfacePropertiesKey: [:]] as CFDictionary, &frame)
        let whole = try #require(frame), sharp = try #require(Reel.square(whole)), haze = try #require(Reel.haze(sharp))
        #expect(sharp.width == 480 && sharp.height == 480 && haze.width == 60 && haze.height == 60)
    }
}
#endif
