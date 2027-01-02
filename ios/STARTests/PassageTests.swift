import Foundation
import Testing
import UIKit
@testable import STAR

/// Число так, как оно доходит до нас из матрицы страницы: с одинарной точностью.
private func cell(_ number: Double) -> Double { Double(Float(number)) }

/// Переход между экранами «Связи»: страница подписала слои — приложение их везёт.
struct PassageTests {
    private let page = CALayer(), list = CALayer(), chat = CALayer(), log = Log(), passage: Passage
    private final class Log { var missed = 0 }

    init() {
        page.frame = CGRect(x: 0, y: 0, width: 440, height: 956)
        for layer in [list, chat] {
            layer.frame = page.bounds
            page.addSublayer(layer)
        }
        passage = Passage(page: page, corner: 62) { [log] in log.missed += 1 }
    }

    /// Та же матрица, что пишет страница (`sign` в team_ui/glide.js). `x` — куда страница слой поставила.
    private func sign(_ layer: CALayer, _ pull: Passage.Pull, _ turn: Int, from: Double = 0, to: Double = 0, speed: Double = 0, x: Double = 0,
                      isSheet: Bool? = nil) {
        let mark = (isSheet ?? (layer === chat) ? 0.008 : 0.009) + Double(pull.rawValue) / 1e4 + Double(turn) / 1e5
        layer.transform = CATransform3D(m11: 1, m12: 0, m13: 0, m14: 0, m21: 0, m22: 1, m23: 0, m24: 0,
                                        m31: cell(mark), m32: cell(to / 1e6), m33: cell(1 + speed / 1e3), m34: 0, m41: x, m42: 0, m43: cell(from / 1e6), m44: 1)
    }

    /// Чат приезжает, список уходит на треть влево. О переходе страница говорит раньше, чем приходит её кадр.
    private func come(_ turn: Int) {
        passage.begin(turn: turn)
        sign(list, .press, turn, to: -132)
        sign(chat, .press, turn, from: 440)
    }

    /// Первый переход прошёл: слои знакомы и стоят.
    private func meet() {
        come(1)
        #expect(passage.look())
        rest(1)
    }

    private func rest(_ turn: Int) {
        sign(list, .rest, turn)
        sign(chat, .rest, turn)
        passage.end()
    }

    private func move(_ layer: CALayer) -> CAKeyframeAnimation? { layer.animation(forKey: "passage") as? CAKeyframeAnimation }

    /// Дорога слоя: откуда и куда, до сотых.
    private func way(_ layer: CALayer) -> [Double]? {
        guard let places = move(layer)?.values as? [Double], let first = places.first, let last = places.last else { return nil }
        return [first, last].map { ($0 * 100).rounded() / 100 + 0 }
    }

    // MARK: - подпись и дорога

    @Test(arguments: [Passage.Pull.hand, .press, .loose, .rest], 0...9) func `подпись доходит целой`(pull: Passage.Pull, turn: Int) throws {
        sign(chat, pull, turn, from: 440, to: -132.5, speed: -51.25)
        sign(list, pull, turn)
        let sheet = try #require(Passage.Sign(chat.transform)), under = try #require(Passage.Sign(list.transform))
        #expect(sheet.isChat && !under.isChat && sheet.pull == pull && under.pull == pull && sheet.turn == turn && under.turn == turn)
        #expect(abs(sheet.from - 440) < 0.01 && abs(sheet.to + 132.5) < 0.01 && abs(sheet.speed + 51.25) < 0.01)
        #expect(sheet.isRiding == (pull == .press || pull == .loose))
    }

    @Test func `чужая матрица — не подпись`() {
        var feed = CATransform3DIdentity, noise = feed, far = feed
        (feed.m31, noise.m31, far.m31) = (cell(0.007), cell(0.008123), cell(0.0104))
        for matrix in [CATransform3DIdentity, CATransform3DMakeTranslation(0, 40, 0), feed, noise, far] { #expect(Passage.Sign(matrix) == nil) }
    }

    @Test func `дорога — пружина системы: ровно до места и не дальше`() throws {
        let way = Passage.Way.spring(.press, speed: 0), pace = 20.94
        #expect(way.first == 1 && way.last == 0 && zip(way, way.dropFirst()).allSatisfy { $0 >= $1 })
        for (at, left) in way.dropLast().enumerated() {
            let time = Double(at) * Passage.Way.step
            #expect(abs(left - (1 + pace * time) * exp(-pace * time)) < 0.02)
        }
        let back = Passage.Way.spring(.loose, speed: 30)                     // палец ещё шёл в другую сторону
        #expect(try #require(back.max()) > 1.05 && back.last == 0 && back.allSatisfy { $0 >= 0 })
        #expect(Passage.Way.spring(.loose, speed: -12).count < way.count / 2) // бросили
    }

    @Test func `где слой сейчас — между двумя отметками, а после конца — на месте`() {
        let way = Passage.Way(start: 10, from: 400, to: 100, marks: [1, 0.5, 0])
        #expect(way.length == 2 * Passage.Way.step && way.places == [400, 250, 100])
        #expect(way.place(at: 9) == 400 && abs(way.place(at: 10 + Passage.Way.step / 2) - 325) < 0.001 && way.place(at: 99) == 100)
    }

    // MARK: - поехали

    @Test func `первый раз слои ещё ищут, а трогаются они одним кадром`() throws {
        passage.begin(turn: 1)
        sign(list, .press, 1, to: -132)
        #expect(!passage.look() && move(list) == nil)                        // листа ещё нет: поедет один список — у края будет щель
        sign(chat, .press, 1, from: 440)
        #expect(passage.look() && log.missed == 0)
        #expect(way(list) == [0, -132] && way(chat) == [440, 0])
        let both = [try #require(move(list)), try #require(move(chat))]
        #expect(both.allSatisfy { $0.keyPath == "position.x" && $0.isAdditive } && both[0].duration == both[1].duration)
    }

    @Test func `дальше слои знакомы: едут тем же кадром, которым их подписали`() {
        meet()
        passage.begin(turn: 2)
        sign(list, .press, 2, to: -132)
        #expect(move(list) == nil)
        sign(chat, .press, 2, from: 440)
        #expect(way(list) == [0, -132] && way(chat) == [440, 0])
    }

    @Test func `новый лист виден с первого движения, хотя страница поставила его невидимым`() throws {
        chat.opacity = 0.001
        come(1)
        #expect(passage.look())
        let shown = try #require(chat.animation(forKey: "passage.shown") as? CABasicAnimation)
        #expect(shown.keyPath == "opacity" && shown.fromValue as? Double == 1 && shown.toValue as? Double == 1 && !shown.isRemovedOnCompletion)
        #expect(list.animation(forKey: "passage.shown") == nil)
        rest(1)
        #expect(chat.animationKeys() == nil && list.animationKeys() == nil)
    }

    @Test func `знакомый лист тоже показан, что бы ни было у него с прозрачностью`() {
        meet()
        chat.opacity = 1                                                     // страница сделает его невидимым, но позже подписи
        come(2)
        #expect(chat.animation(forKey: "passage.shown") != nil)
    }

    @Test func `кто едет вместе с листом — плеер, — виден тогда же`() {
        let player = CALayer()
        page.addSublayer(player)
        passage.begin(turn: 1)
        sign(player, .press, 1, from: 440)
        come(1)
        #expect(passage.look())
        #expect(way(player) == [440, 0] && player.animation(forKey: "passage.shown") != nil)
    }

    @Test func `уехавший ждёт за краем, приехавший свободен`() throws {
        meet()
        come(2)
        #expect(try #require(move(chat)).isRemovedOnCompletion)
        rest(2)
        passage.begin(turn: 3)
        sign(list, .press, 3, from: -132)
        sign(chat, .press, 3, to: 440)
        let gone = try #require(move(chat))
        #expect(way(chat) == [0, 440] && way(list) == [-132, 0] && !gone.isRemovedOnCompletion && gone.fillMode == .forwards)
        #expect(chat.animation(forKey: "passage.shown") == nil)
        #expect(try #require(move(list)).isRemovedOnCompletion)
    }

    // MARK: - палец

    @Test func `под пальцем слои стоят там, куда их ставит страница`() {
        meet()
        for x in [0.0, 40, 120] {
            sign(chat, .hand, 2, x: x)
            sign(list, .hand, 2, x: -132 + 0.3 * x)
            #expect(chat.animationKeys() == nil && list.animationKeys() == nil)
        }
    }

    @Test func `отпустили — едет на остаток и со скоростью пальца`() throws {
        meet()
        passage.begin(turn: 2)
        sign(chat, .hand, 2, x: 120)
        sign(chat, .loose, 2, to: 320, speed: -9, x: 120)
        #expect(way(chat) == [0, 320])
        let slow = Passage.Way.spring(.loose, speed: 0).count
        #expect(try #require(move(chat)?.values).count < slow)
    }

    @Test func `поймали на ходу: страница отстала на кадр, и остаток сводится незаметно`() throws {
        meet()
        come(2)
        sign(chat, .hand, 2, x: 300)
        let places = try #require(move(chat)?.values as? [Double])
        #expect(places.count == 15 && places.last == 0 && abs(places[0] - 140) < 8 && zip(places, places.dropFirst()).allSatisfy { $0 >= $1 })
        sign(chat, .hand, 3, x: 440)                                         // страница поставила туда, где он и виден
        #expect(abs(way(chat)?[0] ?? 0) < 8)
    }

    @Test func `отпустили, не дав свестись, — едет оттуда, где его видно`() throws {
        meet()
        come(2)
        sign(chat, .hand, 2, x: 300)
        sign(chat, .loose, 2, from: 0, to: 140, x: 300)
        let way = try #require(way(chat))
        #expect(abs(way[0] - 140) < 12 && way[1] == 140)
    }

    // MARK: - углы

    @Test func `на ходу у листа углы экрана, потом — свои`() {
        (chat.cornerRadius, chat.masksToBounds) = (24, true)
        meet()
        #expect(chat.cornerRadius == 24 && chat.masksToBounds)
        (chat.cornerRadius, chat.masksToBounds) = (0, false)
        sign(chat, .hand, 2)
        #expect(chat.cornerRadius == 62 && chat.masksToBounds && chat.cornerCurve == .continuous && list.cornerRadius == 0)
        sign(chat, .loose, 2, to: 440)
        #expect(chat.cornerRadius == 62)
        sign(chat, .rest, 2)
        #expect(chat.cornerRadius == 0 && !chat.masksToBounds)
    }

    @Test func `подпись сняли — слой снова сам по себе`() {
        meet()
        come(2)
        chat.transform = CATransform3DIdentity
        #expect(chat.animationKeys() == nil && chat.cornerRadius == 0 && !chat.masksToBounds)
        sign(chat, .press, 2, from: 440)                                     // о нём забыли: снова надо искать
        #expect(chat.animationKeys() == nil)
    }

    @Test func `страница началась сначала`() {
        meet()
        come(2)
        passage.drop()
        #expect(chat.animationKeys() == nil && list.animationKeys() == nil && chat.cornerRadius == 0)
        #expect(passage.look())                                              // искать больше нечего
    }

    // MARK: - поиск

    @Test func `чат под карточкой стоит с тем же номером — ищем дальше, пока не придёт сама карточка`() {
        let card = CALayer()
        passage.begin(turn: 3)
        sign(chat, .rest, 3)
        #expect(!passage.look())
        page.addSublayer(card)
        sign(chat, .press, 3, to: -132, isSheet: false)
        sign(card, .press, 3, from: 440, isSheet: true)
        #expect(passage.look() && way(card) == [440, 0] && way(chat) == [0, -132])
    }

    /// Ждём листа, а его всё нет.
    private func miss(_ turn: Int) async throws {
        passage.begin(turn: turn)
        sign(list, .press, turn, to: -132)
        #expect(!passage.look())
        for _ in 0..<400 where !passage.look() {
            try await Task.sleep(for: .milliseconds(5))
            CFRunLoopWakeUp(CFRunLoopGetMain())
        }
        #expect(passage.look())
    }

    @Test func `листа нет один раз — не повод, второй подряд — страница ведёт сама, а тот, кто его ждал, свободен`() async throws {
        try await miss(1)
        #expect(log.missed == 0)
        passage.begin(turn: 2)
        sign(chat, .press, 2, from: 440)
        #expect(passage.look() && way(chat) == [440, 0] && move(list) == nil)
        rest(2)
        try await miss(3)
        #expect(log.missed == 0)                                             // нашёлся между ними — счёт сначала
        try await miss(4)
        #expect(log.missed == 1 && passage.look() && log.missed == 1)
    }

    // MARK: - клавиатура

    @Test func `клавиатура едет вместе с чатом, исчезает за краем и возвращается на место`() throws {
        meet()
        let keys = CALayer(), view = UIView(frame: page.bounds)
        passage.begin(turn: 2, carrying: keys)
        sign(chat, .hand, 2, x: 120)
        #expect(keys.sublayerTransform.m41 == 120)
        sign(chat, .loose, 2, to: 320, x: 120)
        let ride = try #require(keys.animation(forKey: "passage") as? CAKeyframeAnimation), last = try #require(ride.values?.last as? NSValue)
        #expect(ride.keyPath == "sublayerTransform" && ride.isAdditive && abs(last.caTransform3DValue.m41 - 320) < 0.01 && ride.duration == move(chat)?.duration)
        passage.end(hiding: view)
        #expect(keys.animationKeys() == nil && keys.sublayerTransform.m41 == 440)
        NotificationCenter.default.post(name: UIResponder.keyboardDidHideNotification, object: nil)
        #expect(CATransform3DIsIdentity(keys.sublayerTransform))
    }

    @Test func `клавиатура ещё за краем, а уже открыли другой чат или закрыли страницу — на место она вернётся`() {
        meet()
        let keys = CALayer(), view = UIView(frame: page.bounds)
        passage.begin(turn: 2, carrying: keys)
        passage.end(hiding: view)
        #expect(keys.sublayerTransform.m41 == 440)
        passage.begin(turn: 3)
        NotificationCenter.default.post(name: UIResponder.keyboardDidHideNotification, object: nil)
        #expect(CATransform3DIsIdentity(keys.sublayerTransform))
        passage.end()
        passage.begin(turn: 4, carrying: keys)
        passage.end(hiding: view)
        passage.drop()
        #expect(CATransform3DIsIdentity(keys.sublayerTransform))
    }

    @Test func `чат вернулся — и клавиатура на месте`() {
        meet()
        let keys = CALayer()
        passage.begin(turn: 2, carrying: keys)
        sign(chat, .hand, 2, x: 60)
        sign(chat, .loose, 2, from: 60)
        passage.end()
        #expect(keys.animationKeys() == nil && CATransform3DIsIdentity(keys.sublayerTransform))
    }
}

/// Лента поднимается за новым сообщением, поле раскрывается, смахнутое возвращается: что ехать и сколько — в подписях страницы.
struct PushTests {
    private let page = CALayer(), feed = CALayer(), foot = CALayer(), list = UIScrollView(), lift: KeyboardLift

    init() {
        page.frame = CGRect(x: 0, y: 0, width: 440, height: 956)
        feed.frame = page.bounds
        list.frame = page.bounds
        foot.frame = CGRect(x: 0, y: 857, width: 440, height: 65)
        feed.addSublayer(list.layer)
        [feed, foot].forEach(page.addSublayer)
        lift = KeyboardLift(page: page)
    }

    private func flat(_ mark: Double, _ m32: Double, _ m33: Double, _ m43: Double = 0) -> CATransform3D {
        CATransform3D(m11: 1, m12: 0, m13: 0, m14: 0, m21: 0, m22: 1, m23: 0, m24: 0,
                      m31: cell(mark), m32: cell(m32), m33: cell(m33), m34: 0, m41: 0, m42: 0, m43: cell(m43), m44: 1)
    }

    /// Как пишет страница (`riseOf` в team_ui/adapter.js).
    private func code(_ way: Double, _ curve: KeyboardLift.Push.Curve, _ turn: Int) -> Double {
        let size = Double((Int((abs(way) * 16).rounded()) + 1) * 40 + curve.rawValue * 10 + turn) / 0x1p23
        return way < 0 ? 1 - size : 1 + size
    }

    private func raise(_ way: Double, _ curve: KeyboardLift.Push.Curve, _ turn: Int) {
        feed.transform = flat(0.007, 1, code(way, curve, turn))
        page.layoutIfNeeded()
    }

    private func ready() {
        for layer in [feed, foot] { layer.transform = flat(0.007, 1, 1) }
        lift.find()
    }

    private func letter(_ layer: CALayer, _ x: Double, _ y: Double, _ turn: Int) { layer.transform = flat(0.006, x / 1e5, 1 + Double(turn) / 1000, y / 1e5) }
    private func part(_ layer: CALayer, _ role: KeyboardLift.Part.Role, _ by: Double, _ turn: Int) {
        layer.transform = flat(0.005, Double(role.rawValue), 1 + Double(turn) / 1000, by / 1e5)
    }

    /// Пружина списков телеграма: без перелёта, видимая часть — четыре десятых секунды.
    private func isSoft(_ move: CASpringAnimation) -> Bool { move.mass == 1 && abs(move.stiffness - 555) < 1 && abs(move.damping - 47.12) < 0.01 }

    /// Все движения слоя: что едет, откуда и куда.
    private func moves(_ layer: CALayer) -> [String: [Double]] {
        Dictionary((layer.animationKeys() ?? []).compactMap { key in
            guard let move = layer.animation(forKey: key) as? CABasicAnimation, let path = move.keyPath,
                  let from = move.fromValue as? Double, let to = move.toValue as? Double else { return nil }
            return (path, [from, to].map { ($0 * 1000).rounded() / 1000 + 0 })
        }, uniquingKeysWith: { first, _ in first })
    }

    @Test(arguments: [0, 51, -73.3, 810.5, 0.06, -1600], [KeyboardLift.Push.Curve.sent, .came, .fold, .line])
    func `подъём доходит целым`(way: Double, curve: KeyboardLift.Push.Curve) throws {
        for turn in 1...9 {
            let push = try #require(KeyboardLift.Push(cell(code(way, curve, turn))))
            #expect(push == KeyboardLift.Push(cell(code(way, curve, turn))) && push.curve == curve && push.turn == turn)
            #expect(abs(push.way - way) <= 1 / 32)
        }
    }

    @Test func `единица — ещё не подъём`() {
        for number in [1, 1 + 39 / 0x1p23, 1 - 39 / 0x1p23] { #expect(KeyboardLift.Push(cell(number)) == nil) }
    }

    @Test func `переписка поднимается сама, а окно, через которое её видно, стоит`() throws {
        ready()
        var told: [KeyboardLift.Push] = []
        lift.pushed = { told.append($0) }
        raise(51, .sent, 1)
        #expect(moves(list.layer) == ["bounds.origin.y": [-51, 0]] && feed.animationKeys() == nil && told.map(\.turn) == [1])
        let move = try #require(list.layer.animation(forKey: "push-1") as? CABasicAnimation)
        #expect(move.isAdditive && move.duration == 0.3 && move.timingFunction == KeyboardLift.Push.rise)
        raise(51, .sent, 1)                                                  // та же подпись — тот же подъём
        #expect(told.count == 1)
        raise(-20, .came, 2)                                                 // прежний ещё едет: складываются
        let came = try #require(list.layer.animation(forKey: "push-2") as? CASpringAnimation)
        #expect(list.layer.animationKeys() == ["push-1", "push-2"] && isSoft(came) && came.isAdditive && told.count == 2)
    }

    @Test func `первое в пустом чате летит одно: ленте ехать некуда, а запись знает, что пора`() {
        ready()
        var told = 0
        lift.pushed = { _ in told += 1 }
        raise(0, .sent, 1)
        #expect(list.layer.animationKeys() == nil && told == 1)
    }

    @Test func `своё летит из поля, чужое проступает на месте`() throws {
        let own = CALayer(), other = CALayer(), late = CALayer()
        [own, other, late].forEach(list.layer.addSublayer)
        ready()
        letter(own, -153, 198, 1)
        letter(other, 0, 0, 2)
        raise(51, .sent, 1)
        #expect(moves(own) == ["position.x": [-153, 0], "position.y": [198, 0]] && other.animationKeys() == nil)
        raise(40, .came, 2)
        #expect(moves(other) == ["opacity": [0, 1]] && own.animationKeys()?.count == 2)
        let shows = try #require(other.animation(forKey: "opacity") as? CASpringAnimation)
        #expect(isSoft(shows))                                               // той же пружиной, что едет
    }

    /// Пока открыто фото, лента стоит чуть глубже: её матрица умножена на размер.
    @Test func `чат под открытым фото поднимается и едет так же`() throws {
        let deep = CATransform3DMakeScale(0.94, 0.94, 1)
        feed.transform = CATransform3DConcat(flat(0.007, 0.5, 1), deep)
        lift.find()
        feed.transform = CATransform3DConcat(flat(0.007, 0.5, code(51, .came, 1)), deep)
        page.layoutIfNeeded()
        #expect(moves(list.layer) == ["bounds.origin.y": [-51, 0]])
        let ride = CABasicAnimation(keyPath: "position.y")
        ride.duration = 0.25
        lift.move(to: 300, with: ride)
        let moved = try #require(feed.animation(forKey: "kb-1") as? CABasicAnimation), from = try #require(moved.fromValue as? Double)
        #expect(abs(from - 150) < 0.01)                                      // своя доля пути — половина
    }

    @Test func `слой сообщения пришёл позже подписи ленты, но тем же кадром — едет вместе с ней`() {
        ready()
        feed.transform = flat(0.007, 1, code(51, .sent, 1))
        let own = CALayer()
        list.layer.addSublayer(own)
        letter(own, -153, 198, 1)
        #expect(own.animationKeys() == nil)
        page.layoutIfNeeded()
        #expect(moves(own).count == 2)
    }

    @Test func `поле раскрывается: верх едет, низ стоит, текст и цитата — каждый по-своему`() {
        let glass = CALayer(), fresh = CALayer(), old = CALayer(), same = CALayer(), text = CALayer(), still = CALayer(), down = CALayer()
        [glass, fresh, old, same, text, still].forEach(foot.addSublayer)
        page.addSublayer(down)
        glass.cornerRadius = 24
        text.bounds.size.height = 44
        [glass, still].forEach { part($0, .glass, 0, 0) }
        still.cornerRadius = 24
        down.transform = flat(0.007, 1, 1)                                   // кнопка «вниз»: едет за верхом поля
        ready()
        for (layer, role) in [(glass, KeyboardLift.Part.Role.glass), (fresh, .came), (old, .gone), (same, .same), (text, .text)] { part(layer, role, 22, 1) }
        raise(22, .fold, 1)
        #expect(moves(glass) == ["bounds.size.height": [-22, 0], "position.y": [11, 0]] && glass.contentsCenter.height < 0.001)
        #expect(moves(fresh) == ["opacity": [0, 1], "position.y": [22, 0]])
        #expect(moves(old)["opacity"] == [1, 0] && old.animationKeys()?.contains("fold-away") == true && old.animationKeys()?.contains("fold-1") == true)
        #expect(moves(same) == ["position.y": [22, 0]])
        #expect(moves(text) == ["contentsRect.origin.y": [-0.5, 0]])
        #expect(moves(down) == ["position.y": [22, 0]] && still.animationKeys() == nil && foot.animationKeys() == nil)
    }

    @Test func `строку стёрли — текст опускается целиком`() {
        let text = CALayer()
        foot.addSublayer(text)
        ready()
        part(text, .text, -22, 1)
        raise(-22, .line, 1)
        #expect(moves(text) == ["position.y": [-22, 0]] && text.animation(forKey: "fold-1")?.duration == 0.1)
    }

    @Test func `смахнутое возвращается оттуда, где его видно, а стрелка гаснет и сжимается`() {
        let bubble = CALayer(), arrow = CALayer()
        [bubble, arrow].forEach(list.layer.addSublayer)
        ready()
        part(bubble, .back, -70, 3)
        part(arrow, .cue, -70, 3)
        raise(0, .fold, 3)
        #expect(moves(bubble) == ["position.x": [-70, 0]])
        #expect(moves(arrow) == ["position.x": [-70, 0], "opacity": [1, 0], "transform.scale": [1, 0.2]])
    }

    // MARK: - какая из прокруток — лента

    private func wait(_ times: Int = 200, _ isDone: () -> Bool = { false }) async throws {
        for _ in 0..<times where !isDone() {
            try await Task.sleep(for: .milliseconds(5))
            CFRunLoopWakeUp(CFRunLoopGetMain())
        }
    }

    @Test func `лента — высокая прокрутка, а не поле, в котором пишут`() async throws {
        let field = UIScrollView(frame: CGRect(x: 0, y: 0, width: 274, height: 44))
        foot.addSublayer(field.layer)
        foot.transform = flat(0.007, 1, 1)
        var found = 0
        lift.meet { found += 1 }
        try await wait(10)
        #expect(found == 0)
        feed.transform = flat(0.007, 1, 1)
        lift.meet { found += 1 }
        try await wait { found > 0 }
        #expect(found >= 1)
    }

    @Test func `чат сменился чатом: у ленты новый слой, и первое же сообщение в нём едет`() async throws {
        ready()
        var isFound = false
        lift.meet { isFound = true }
        try await wait { isFound }
        #expect(isFound)
        let new = CALayer(), scroll = UIScrollView(frame: page.bounds)
        new.frame = page.bounds
        new.addSublayer(scroll.layer)
        feed.removeFromSuperlayer()
        page.addSublayer(new)
        new.transform = flat(0.007, 1, 1)
        try await wait(10)
        new.transform = flat(0.007, 1, code(51, .sent, 4))
        #expect(moves(scroll.layer) == ["bounds.origin.y": [-51, 0]])
    }
}
