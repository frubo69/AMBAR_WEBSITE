import Foundation
import Testing
import UIKit
@testable import STAR

/// Проезд по переписке: трогается мягко, доезжает без перелёта.
struct TripTests {
    /// Сколько осталось через столько секунд, кадр за кадром.
    private func roll(_ left: Double, for time: Double, step: Double = 1.0 / 120) -> Double {
        var now = (left: left, speed: 0.0)
        for _ in 0..<Int((time / step).rounded()) { now = Trip.next(now.left, now.speed, after: step) }
        return now.left
    }

    @Test(arguments: [2000.0, -640, 40]) func `трогается мягко и ни разу не идёт назад`(way: Double) {
        var now = (left: way, speed: 0.0), steps: [Double] = []
        for _ in 0..<100 {
            let next = Trip.next(now.left, now.speed, after: 1.0 / 120)
            steps.append((now.left - next.left) / way)
            now = next
        }
        #expect(steps.allSatisfy { $0 > 0 } && now.left / way > 0 && now.left / way < 0.001)
        #expect(steps[0] < 0.01 && (steps.max() ?? 0) < 0.05)                // рывка нет ни в начале, ни посередине
    }

    @Test func `половина пути — за 0,12 секунды, почти весь — за 0,35`() {
        #expect(470...490 ~= Trip.next(1000, 0, after: 0.12).left && 30...45 ~= Trip.next(1000, 0, after: 0.35).left)
    }

    @Test func `от частоты кадров ход не зависит`() {
        #expect(abs(roll(1000, for: 0.2) - roll(1000, for: 0.2, step: 0.025)) < 0.001)
    }

    @Test func `цель сменилась на ходу — едем дальше с той же скоростью, но новое место не проскакиваем`() {
        #expect(Trip.safe(900, 1000) == 900 && Trip.safe(-900, -1000) == -900)
        #expect(Trip.safe(900, -500) == 900)                                 // ехали в другую сторону: развернётся сама
        for left in [10.0, -10] {
            var now = (left: left, speed: Trip.safe(left * 500, left))
            #expect(now.speed == Trip.pace * left)
            for _ in 0..<60 {
                now = Trip.next(now.left, now.speed, after: 1.0 / 120)
                #expect(now.left / left >= 0)
            }
        }
    }

    @Test func `лента доезжает ровно до места, а встала — скорости нет`() async throws {
        let list = UIScrollView(frame: CGRect(x: 0, y: 0, width: 300, height: 600))
        list.contentSize = CGSize(width: 300, height: 5000)
        let trip = Trip(list, to: 1800, speed: 300)
        #expect(trip.speed == 300)
        for _ in 0..<600 where list.contentOffset.y != 1800 { try await Task.sleep(for: .milliseconds(5)) }
        #expect(list.contentOffset.y == 1800 && trip.speed == 0)
    }

    @Test func `остановили — лента стоит, где была`() async throws {
        let list = UIScrollView(frame: CGRect(x: 0, y: 0, width: 300, height: 600))
        list.contentSize = CGSize(width: 300, height: 90_000)
        let trip = Trip(list, to: 80_000)
        for _ in 0..<600 where list.contentOffset.y == 0 { try await Task.sleep(for: .milliseconds(5)) }
        trip.stop()
        let here = list.contentOffset.y
        try await Task.sleep(for: .milliseconds(80))
        #expect(here > 0 && here < 80_000 && list.contentOffset.y == here && trip.speed == 0)
    }
}

/// Палец в переписке: вбок — лента стоит, вниз при клавиатуре — клавиатура идёт за ним.
struct ChatTouchTests {
    /// Лента, которая помнит, как у неё отбирали касание.
    private final class List: UIScrollView {
        final class Pan: UIPanGestureRecognizer {
            var log: [Bool] = []
            override var isEnabled: Bool { get { super.isEnabled } set { log.append(newValue); super.isEnabled = newValue } }
        }
        let own = Pan()
        override var panGestureRecognizer: UIPanGestureRecognizer { own }
    }

    private final class Log { var pulls: [Double] = [], drops: [Bool] = [] }

    private let page = UIView(frame: CGRect(x: 0, y: 0, width: 420, height: 912)), hall = UIView(), list = List(), touch = TestTouch()
    private let chat = ChatTouch(), log = Log()

    init() {
        page.addSubview(hall)
        hall.addSubview(list)
        list.addGestureRecognizer(list.own)
        list.frame = page.bounds
        list.contentSize = CGSize(width: 420, height: 3000)
        list.contentOffset.y = 1000
        page.addGestureRecognizer(chat.grip)
        touch.around = [list.own]
        chat.brink = { [list] in $0 === list ? 500 : nil }
        chat.pull = { [log] in log.pulls.append($0) }
        chat.drop = { [log] in log.drops.append($0) }
        list.own.log = []
    }

    private func down(_ x: Double, _ y: Double) {
        (touch.place, touch.time) = (CGPoint(x: x, y: y), 100)
        chat.grip.touchesBegan([touch], with: UIEvent())
    }

    private func move(_ x: Double, _ y: Double) {
        (touch.place, touch.time) = (CGPoint(x: x, y: y), touch.time + 0.016)
        chat.grip.touchesMoved([touch], with: UIEvent())
    }

    private func up(after time: Double = 0.016) {
        touch.time += time
        chat.grip.touchesEnded([touch], with: UIEvent())
    }

    @Test func `повели вбок — лента касание теряет, и вниз по дуге чат не поедет`() {
        down(200, 400)
        move(206, 401)
        #expect(list.own.log.isEmpty)                                        // ещё не ясно куда
        move(214, 403)
        #expect(list.own.log == [false, true])
        move(260, 560)
        up()
        #expect(log.pulls.isEmpty && log.drops.isEmpty && list.own.log == [false, true] && list.contentOffset.y == 1000)
    }

    @Test func `дошли до поля — клавиатура идёт за пальцем, лента стоит; вернулись выше — снова одна лента`() {
        down(200, 300)
        move(201, 320)
        move(201, 480)
        #expect(list.own.log.isEmpty && log.pulls.isEmpty)
        move(201, 530)
        // Последние двадцать точек до края поля лента проехать не успела: их проходит здесь.
        #expect(list.own.log == [false, true] && log.pulls == [30] && list.contentOffset.y == 980)
        move(201, 560)
        move(201, 490)
        #expect(log.pulls == [30, 60, 0] && list.contentOffset.y == 990)
    }

    @Test func `отпустили на ходу вниз — клавиатура уходит, постояли — возвращается`() {
        for (wait, isGone) in [(0.016, true), (0.3, false)] {
            down(200, 300)
            for y in [320.0, 480, 530, 560] { move(200, y) }
            up(after: wait)
            #expect(log.drops.last == isGone)
        }
        #expect(log.drops.count == 2)
    }

    @Test func `касание забрала система — клавиатура возвращается`() {
        down(200, 300)
        for y in [320.0, 480, 530, 560] { move(200, y) }
        touch.time += 0.016
        chat.grip.touchesCancelled([touch], with: UIEvent())
        #expect(log.drops == [false])
    }

    @Test func `палец лёг уже ниже поля — клавиатуру не ведёт`() {
        down(200, 600)
        for y in [620.0, 700, 800] { move(200, y) }
        up()
        #expect(log.pulls.isEmpty && log.drops.isEmpty && list.own.log.isEmpty)
    }

    @Test func `клавиатура сменилась сама — до следующего касания палец её не ведёт`() {
        down(200, 300)
        for y in [320.0, 530] { move(200, y) }
        chat.stop()
        move(200, 600)
        up()
        #expect(log.pulls == [30] && log.drops.isEmpty)
        down(200, 300)
        for y in [320.0, 540] { move(200, y) }
        #expect(log.pulls == [30, 40])
    }

    @Test func `над сообщением открылось меню — ленту этот палец больше не листает`() {
        chat.seize()
        #expect(list.own.log.isEmpty)
        down(200, 300)
        chat.seize()
        for y in [320.0, 530] { move(200, y) }
        up()
        #expect(list.own.log == [false, true] && log.pulls.isEmpty && log.drops.isEmpty)
    }

    @Test func `выше начала переписки ленту не утащить`() {
        list.contentOffset.y = 5
        down(200, 300)
        for y in [320.0, 480, 530] { move(200, y) }
        #expect(list.contentOffset.y == 0)
    }

    @Test func `ленты под пальцем — без полос вбок и без самой страницы`() {
        let strip = List(), own = List()
        for (view, host) in [(strip, hall), (own, page)] {
            host.addSubview(view)
            view.addGestureRecognizer(view.own)
            view.frame = CGRect(x: 0, y: 0, width: 420, height: 60)
        }
        strip.contentSize = CGSize(width: 900, height: 60)
        touch.around = [strip.own, own.own, list.own]
        down(200, 30)
        #expect(chat.grip.lists == [list])
    }
}

/// Клавиатура, которую ведёт палец.
struct KeyboardPullTests {
    private let layer = CALayer(), pull: KeyboardPull

    init() { pull = KeyboardPull(layer) }

    private func ways(_ key: String) throws -> [Double] {
        let move = try #require(layer.animation(forKey: key) as? CABasicAnimation)
        #expect(move.isAdditive && move.keyPath == "sublayerTransform")
        return [move.fromValue, move.toValue].compactMap { ($0 as? NSValue).map { Double($0.caTransform3DValue.m42) } }
    }

    @Test func `за пальцем — ровно на столько, и само не снимется`() throws {
        pull.follow(40)
        #expect(try ways("pull") == [40, 40] && layer.animation(forKey: "pull")?.isRemovedOnCompletion == false)
        #expect(pull.way == 40 && pull.isHeld)
    }

    @Test func `отпустили — доезжает оттуда, где была; поймали на обратном пути — остаток доезжает сам`() throws {
        let ride = CABasicAnimation(keyPath: "position")
        ride.duration = 60
        pull.follow(120)
        pull.move(to: 0, with: ride)
        #expect(try ways("pull") == [0, 0] && ways("pull-1") == [120, 0] && !pull.isHeld && pull.way == 0)
        pull.follow(30)
        #expect(try ways("pull") == [30, 30] && ways("pull-1") == [120, 0] && pull.isHeld)
        pull.move(to: 300, with: ride)
        #expect(try ways("pull-2") == [-270, 0])
        pull.free()
        #expect(layer.animationKeys() == nil)
    }
}

/// Файлы со страницы — одним листом.
struct DocumentsTests {
    private final class Box { var all: [(files: [URL], words: String)] = [] }
    private let box = Box(), documents: Documents, screen = UIViewController()

    init() { documents = Documents { [box] files, words, _ in box.all.append((files, words)) } }

    private func give(_ name: String, _ text: String = "раз") {
        documents.collect(["name": .string(name), "data": .string(Data(text.utf8).base64EncodedString())], from: screen)
    }

    @Test func `по одному — и только потом все вместе, по порядку и со словами`() throws {
        give("один.txt", "1"); give("два.txt", "2")
        #expect(box.all.isEmpty)
        documents.collect(["go": true, "n": 2, "text": "к ним слова"], from: screen)
        let sent = try #require(box.all.first)
        #expect(box.all.count == 1 && sent.files.map(\.lastPathComponent) == ["один.txt", "два.txt"] && sent.words == "к ним слова")
        #expect(try sent.files.map { try String(contentsOf: $0, encoding: .utf8) } == ["1", "2"])
        sent.files.forEach(Documents.forget)
    }

    @Test func `прошлую раздачу бросили на полпути — её файлы не отдаём и на диске не держим`() throws {
        let name = "старый \(UUID().uuidString).txt", shelf = FileManager.default.temporaryDirectory.appending(path: "файлы")
        func old() -> Int { (FileManager.default.enumerator(at: shelf, includingPropertiesForKeys: nil)?.allObjects as? [URL] ?? []).count { $0.lastPathComponent == name } }
        give(name)
        #expect(old() == 1)
        give("новый.txt")
        documents.collect(["go": true, "n": 1], from: screen)
        #expect(box.all.map { $0.files.map(\.lastPathComponent) } == [["новый.txt"]] && old() == 0)
        box.all.first?.files.forEach(Documents.forget)
    }

    @Test func `одни слова — тоже дело, а если нет ничего — лист не открываем`() {
        documents.collect(["go": true, "n": 0, "text": "только текст"], from: screen)
        documents.collect(["go": true], from: screen)
        #expect(box.all.map(\.words) == ["только текст"] && box.all.allSatisfy { $0.files.isEmpty })
    }
}

/// Ответ над полем во время записи — того же вида, что у страницы.
struct QuoteViewTests {
    private func view(_ quote: Quote?) -> QuoteView {
        let view = QuoteView()
        view.frame = CGRect(x: 0, y: 0, width: 388, height: 52)
        view.show(quote)
        view.layoutIfNeeded()
        return view
    }

    private func words(_ view: QuoteView) -> [CGRect] { view.subviews.compactMap { $0 as? UILabel }.map(\.frame) }

    @Test func `без снимка слова у полоски, со снимком — за ним; у кружка он круглый`() throws {
        let plain = view(Quote(name: "Ответ", text: "слова"))
        #expect(words(plain) == [CGRect(x: 22, y: 10, width: 322, height: 17), CGRect(x: 22, y: 28, width: 322, height: 17)])
        for (isRound, corner) in [(false, 2.0), (true, 17.5)] {
            var quote = Quote(name: "Ответ", text: "слова")
            quote.shot = UIGraphicsImageRenderer(size: CGSize(width: 4, height: 4)).image { _ in }
            quote.isRound = isRound
            let view = view(quote), shot = try #require(view.subviews.compactMap { $0 as? UIImageView }.first)
            #expect(words(view).map(\.minX) == [66, 66] && shot.frame == CGRect(x: 21, y: 9, width: 35, height: 35) && shot.layer.cornerRadius == corner)
        }
    }

    @Test func `касания берёт только крестик, и только пока ответ виден`() {
        let view = view(Quote(name: "Ответ", text: "слова"))
        #expect(view.close.frame == CGRect(x: 344, y: 4, width: 44, height: 44))
        #expect(view.hitTest(CGPoint(x: 366, y: 26), with: nil) === view.close && view.hitTest(CGPoint(x: 100, y: 26), with: nil) == nil)
        view.show(nil)
        #expect(view.hitTest(CGPoint(x: 366, y: 26), with: nil) == nil)
    }
}

/// Подпись к выбранному: одна строка, внутри неё — кнопка, рядом с крестиком — сколько выбрано.
struct NoteFieldTests {
    private func field(_ kind: NoteField.Kind, _ words: String) -> NoteField {
        let field = NoteField(kind)
        field.frame = CGRect(x: 0, y: 0, width: 364, height: kind.low)
        field.layoutIfNeeded()
        field.words = words
        field.frame.size.height = field.height
        field.layoutIfNeeded()
        return field
    }

    @Test func `одна строка — ровно строка`() {
        for (kind, height) in [(NoteField.Kind.card, 40.0), (.photo, 39)] {
            #expect(field(kind, "").height == height && field(kind, "слово").height == height)
        }
    }

    @Test(arguments: 2...5) func `несколько строк — видны все, и последняя тоже`(count: Int) {
        for kind in [NoteField.Kind.card, .photo] {
            let field = field(kind, Array(repeating: "строка", count: count).joined(separator: "\n"))
            // Полю не хватило доли точки — последнюю строку оно не рисует вовсе.
            let need = field.text.sizeThatFits(CGSize(width: field.text.bounds.width, height: .greatestFiniteMagnitude)).height
            #expect(!field.text.isScrollEnabled && field.text.bounds.height >= need && field.height - need < 1.5)
        }
    }

    @Test func `больше пяти строк — поле не растёт, а листается`() {
        let five = field(.card, "1\n2\n3\n4\n5").height, many = field(.card, Array(repeating: "строка", count: 12).joined(separator: "\n"))
        #expect(abs(many.height - five) <= 1.5 && many.text.isScrollEnabled)
    }

    @Test func `курсор в конце длинной подписи — под строкой остаётся отступ, а посередине поле лишнего не листает`() {
        for kind in [NoteField.Kind.card, .photo] {
            let text = field(kind, Array(repeating: "строка", count: 12).joined(separator: "\n")).text
            let low = text.contentSize.height - text.bounds.height
            text.contentOffset.y = 0
            text.scrollRectToVisible(text.caretRect(for: text.endOfDocument), animated: false)
            #expect(low > 100 && abs(text.contentOffset.y - low) < 0.5)
            text.contentOffset.y = 0
            text.scrollRectToVisible(CGRect(x: 0, y: 150, width: 2, height: 20), animated: false)
            #expect(text.contentOffset.y > 0 && text.contentOffset.y < low - 20)
        }
    }

    @Test func `справа место кнопке, а под снимком — словам во всю ширину`() {
        #expect(field(.card, "слово").text.bounds.width == 364 - 46 && field(.photo, "слово").text.bounds.width == 364)
    }

    @Test func `число выбранного: плашка по числу, сняли последнее — тает с прежним`() throws {
        let tally = TallyKey(), word = try #require(tally.subviews.first?.subviews.flatMap(\.subviews).compactMap { $0 as? UILabel }.first)
        tally.count(3)
        let one = tally.wide
        #expect(tally.alpha == 1 && tally.accessibilityLabel == "Выбрано: 3" && word.text == "3")
        tally.count(12)
        #expect(tally.wide > one + 5)
        tally.count(0)
        #expect(tally.alpha == 0 && word.text == "12")
    }
}
