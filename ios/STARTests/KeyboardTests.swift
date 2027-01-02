import Foundation
import Testing
import UIKit
@testable import STAR

/// Слои, которые едут за клавиатурой: подпись страницы и место, где слой видно.
struct LiftTests {
    private let page = CALayer(), foot = CALayer(), lift: KeyboardLift

    init() {
        page.addSublayer(foot)
        lift = KeyboardLift(page: page)
    }

    /// Та самая матрица, которую пишет страница: `matrix3d(1,0,0,0, 0,1,0,0, .007,доля,1,было ÷ миллион, x,y,подъём ÷ миллион,1)`.
    private func sign(_ layer: CALayer, share: Double = 1, rest: Double = 0, lifted: Double = 0, y: Double = 0) {
        layer.transform = CATransform3D(m11: 1, m12: 0, m13: 0, m14: 0, m21: 0, m22: 1, m23: 0, m24: 0,
                                        m31: 0.007, m32: share, m33: 1, m34: rest / 1_000_000, m41: 0, m42: y, m43: lifted / 1_000_000, m44: 1)
    }

    /// На сколько слой держат в стороне от его места.
    private func held(_ layer: CALayer) -> Double {
        guard let hold = layer.animation(forKey: "kb") as? CABasicAnimation else { return 0 }
        #expect(hold.isAdditive && hold.keyPath == "position.y" && !hold.isRemovedOnCompletion && hold.fillMode == .both)
        #expect(hold.fromValue as? Double == hold.toValue as? Double)
        return ((hold.toValue as? Double ?? .nan) * 100).rounded() / 100
    }

    /// Откуда слой доезжает до места, по движениям по порядку.
    private func rides(_ layer: CALayer) -> [Double] {
        (layer.animationKeys() ?? []).filter { $0.hasPrefix("kb-") }.sorted().compactMap { layer.animation(forKey: $0) as? CABasicAnimation }.map {
            #expect($0.isAdditive && $0.keyPath == "position.y" && $0.toValue as? Double == 0 && $0.fillMode == .backwards)
            return (($0.fromValue as? Double ?? .nan) * 100).rounded() / 100
        }
    }

    private var ride: CABasicAnimation {
        let ride = CABasicAnimation(keyPath: "position")
        ride.duration = 60
        return ride
    }

    @Test func `клавиатуру тянут — низ чата идёт за пальцем, кадр в кадр`() {
        sign(foot, lifted: 300)
        lift.move(to: 300, with: nil)
        #expect(held(foot) == 0)
        lift.follow(250)
        #expect(held(foot) == 50 && lift.level == 250 && rides(foot).isEmpty)
        lift.follow(300)
        #expect(held(foot) == 0)
    }

    @Test func `где верх поля, знаем только под лентой чата`() {
        let feed = CALayer(), list = UIScrollView(), other = UIScrollView(), glass = CALayer()
        page.addSublayer(feed)
        feed.addSublayer(list.layer)
        page.addSublayer(other.layer)
        foot.frame = CGRect(x: 0, y: 800, width: 400, height: 60)
        foot.addSublayer(glass)
        glass.frame = CGRect(x: 50, y: 5, width: 300, height: 42)
        glass.transform = CATransform3D(m11: 1, m12: 0, m13: 0, m14: 0, m21: 0, m22: 1, m23: 0, m24: 0,
                                        m31: 0.005, m32: 0, m33: 1, m34: 0, m41: 0, m42: 0, m43: 0, m44: 1)
        #expect(lift.brink(under: list.layer) == nil)                        // чат ещё не подписан
        sign(foot)
        sign(feed)
        lift.find()
        #expect(lift.brink(under: list.layer) == 805 && lift.brink(under: other.layer) == nil)
    }

    @Test func `слой без подписи стоит`() {
        foot.transform = CATransform3DMakeTranslation(0, -10, 0)
        lift.move(to: 300, with: ride)
        #expect(foot.animationKeys() == nil)
    }

    @Test func `подписанный едет вверх на всю клавиатуру, а место его держат наверху`() {
        sign(foot)
        lift.move(to: 300, with: ride)
        #expect(held(foot) == -300 && rides(foot) == [300])
    }

    @Test func `страница встала в короткую раскладку — держать больше нечего`() {
        sign(foot)
        lift.move(to: 300, with: nil)
        #expect(held(foot) == -300 && rides(foot).isEmpty)
        sign(foot, lifted: 300, y: -300)
        #expect(held(foot) == 0)
        sign(foot)                                                          // снова высокая: клавиатура ещё стоит
        #expect(held(foot) == -300)
    }

    @Test func `доля пути и то, что было под слоем`() {
        let feed = CALayer(), bar = CALayer()
        [feed, bar].forEach(page.addSublayer)
        sign(feed, share: 0.25)
        sign(bar, rest: 80)
        lift.move(to: 300, with: ride)
        #expect(held(feed) == -75 && rides(feed) == [75])
        #expect(held(bar) == -220 && rides(bar) == [220])
        lift.move(to: 60, with: nil)                                        // клавиатура ниже полосы, на которой стоит слой
        #expect(held(bar) == 0 && held(feed) == -15)
    }

    @Test func `закрывается: слой уже внизу, а едет от верха`() {
        sign(foot, lifted: 300, y: -300)
        lift.move(to: 300, with: nil)
        sign(foot)
        lift.move(to: 0, with: ride)
        #expect(held(foot) == 0 && rides(foot) == [-300])
    }

    @Test func `передумали на полпути — движения складываются`() {
        sign(foot)
        lift.move(to: 300, with: ride)
        lift.move(to: 0, with: ride)
        #expect(held(foot) == 0 && rides(foot) == [300, -300])
    }

    @Test func `подпись сняли — слой свободен`() {
        sign(foot)
        lift.move(to: 300, with: ride)
        foot.transform = CATransform3DIdentity
        #expect(foot.animationKeys()?.contains { $0.hasPrefix("kb") } != true)
    }

    @Test func `чужие движения слоя не трогаем`() {
        foot.add(ride, forKey: "своё")
        sign(foot)
        lift.move(to: 300, with: ride)
        lift.drop()
        #expect(foot.animationKeys() == ["своё"])
    }

    @Test func `остаток дороги — тому, что растёт с места, которое ещё едет`() throws {
        #expect(lift.rides.isEmpty && lift.level == 0)
        lift.move(to: 300, with: nil)
        #expect(lift.rides.isEmpty && lift.level == 300)
        lift.move(to: 0, with: ride)                                        // клавиатура уезжает, а скрепка ещё наверху
        let way = try #require(lift.rides.first)
        #expect(lift.rides.count == 1 && lift.level == 0 && way.isAdditive && way.keyPath == "position.y" && way.fillMode == .backwards)
        #expect(way.fromValue as? Double == -300 && way.toValue as? Double == 0)
        lift.started(at: CACurrentMediaTime() - 61)
        #expect(lift.rides.isEmpty)                                          // доехала
    }

    @Test func `подписали уже по дороге — слой подхвачен с той же секунды`() {
        let start = CACurrentMediaTime() - 1
        lift.move(to: 300, with: ride)
        lift.started(at: start)
        sign(foot)
        // Смотрим перед самой отправкой кадра: у слоя, которого нет на экране, она движение сразу снимает.
        var seen = (held: 0.0, rides: [Double](), start: 0.0)
        FrameEnd.listen(at: FrameEnd.commit - 1) {
            seen = (held(foot), rides(foot), foot.animation(forKey: "kb-1")?.beginTime ?? 0)
            return true
        }
        finishTurn()
        #expect(seen.held == -300 && seen.rides == [300] && seen.start == start)
    }

    /// Так чат и запрыгал (владелец, 1 янв 2027, «почему чат прыгает»): после запуска клавиатура встаёт почти секунду, поездка
    /// кончилась раньше, чем её начало назвали, и приложение клало её на ленту и поле снова и снова.
    @Test func `доехала и снята системой — заново на слой не ложится`() {
        sign(foot)
        lift.move(to: 300, with: ride)
        #expect(rides(foot) == [300])
        foot.removeAnimation(forKey: "kb-1")
        finishTurn()
        finishTurn()
        #expect(rides(foot).isEmpty && held(foot) == -300)
        lift.move(to: 0, with: ride)                                         // а следующая — ложится
        #expect(rides(foot) == [-300] && held(foot) == 0)
    }

    @Test func `начало названо один раз, а поездок за кадр было две — кончаются обе`() {
        lift.move(to: 300, with: ride)
        lift.move(to: 340, with: ride)
        lift.started(at: CACurrentMediaTime() - 61)
        #expect(lift.rides.isEmpty)
    }

    @Test func `начало так и не назвали — поездка всё равно кончается`() async throws {
        let short = ride
        short.duration = 0.05
        lift.move(to: 300, with: short)
        #expect(lift.rides.count == 1)
        try await Task.sleep(for: .milliseconds(620))
        #expect(lift.rides.isEmpty)
    }
}

/// Довести виток главного цикла до конца — до места, где уходит кадр. Дожидаться его нельзя: пока рядом идут другие тесты,
/// цикл занят и до конца может не дойти десять секунд.
private func finishTurn() { CFRunLoopRunInMode(.defaultMode, 0.01, false) }

/// Кривая клавиатуры: страница двигает по ней своё, поэтому точки должны совпасть с настоящим движением.
struct PaceTests {
    /// Пружина честным счётом: сила, трение, шаг в сотую долю миллисекунды.
    private func swing(mass: Double, stiffness: Double, damping: Double, velocity: Double, for time: Double) -> Double {
        var place = 0.0, speed = velocity
        let step = 0.000_01
        for _ in 0..<Int((time / step).rounded()) {
            speed += (stiffness * (1 - place) - damping * speed) / mass * step
            place += speed * step
        }
        return place
    }

    @Test(arguments: [(3.0, 1000.0, 500.0, 0.0), (1, 555.027, 47.118, 0), (1, 200, 10, 0), (1, 200, 10, 4), (1, 100, 20, 2)])
    func `пружина`(mass: Double, stiffness: Double, damping: Double, velocity: Double) {
        let spring = CASpringAnimation(keyPath: "position")
        (spring.mass, spring.stiffness, spring.damping, spring.initialVelocity, spring.duration) = (mass, stiffness, damping, velocity, 0.5)
        for share in [0.1, 0.3, 0.5, 0.9] {
            let real = swing(mass: mass, stiffness: stiffness, damping: damping, velocity: velocity, for: share * 0.5)
            #expect(abs(spring.progress(share) - real) < 0.002, "\(share)")
        }
        #expect(spring.progress(0) == 0 && spring.progress(1) == 1 && spring.progress(-1) == 0)
    }

    @Test func `обычные кривые`() {
        let move = CABasicAnimation(keyPath: "position")
        move.duration = 0.25
        #expect(move.progress(0.3) == 0.3)
        move.timingFunction = CAMediaTimingFunction(name: .easeInEaseOut)
        #expect(abs(move.progress(0.5) - 0.5) < 0.001 && move.progress(0.2) < 0.15 && move.progress(0.8) > 0.85)
        move.timingFunction = CAMediaTimingFunction(name: .linear)
        #expect(abs(move.progress(0.7) - 0.7) < 0.001)
    }

    @Test func `без времени движения нет`() {
        let pace = KeyboardPace(in: UIView())
        #expect(pace.ride([:], onStart: { _ in }, onStill: {}) == nil)
        #expect(pace.ride([UIResponder.keyboardAnimationDurationUserInfoKey: 0.0], onStart: { _ in }, onStill: {}) == nil)
    }

    @Test func `движение снято раньше, чем кончился виток, — секунда всё равно названа, и она прошла`() throws {
        let window = UIWindow(frame: CGRect(x: 0, y: 0, width: 100, height: 100)), pace = KeyboardPace(in: window)
        var start: Double?
        let ride = try #require(pace.ride([UIResponder.keyboardAnimationDurationUserInfoKey: 0.25, UIResponder.keyboardAnimationCurveUserInfoKey: UInt(7)],
                                          onStart: { start = $0 }, onStill: {}))
        window.subviews.forEach { $0.layer.removeAllAnimations() }
        finishTurn()
        #expect(try #require(start) + ride.move.duration <= CACurrentMediaTime())
    }

    @Test func `кривая системы: от нуля до единицы, без возвратов`() throws {
        let window = UIWindow(frame: CGRect(x: 0, y: 0, width: 100, height: 100)), pace = KeyboardPace(in: window)
        let ride = try #require(pace.ride([UIResponder.keyboardAnimationDurationUserInfoKey: 0.25, UIResponder.keyboardAnimationCurveUserInfoKey: UInt(7)],
                                          onStart: { _ in }, onStill: {}))
        #expect(ride.curve.count == 61 && ride.curve.first == 0 && ride.curve.last == 1 && ride.move.duration > 0 && ride.move.delegate == nil)
        #expect(zip(ride.curve, ride.curve.dropFirst()).allSatisfy { $0 <= $1 + 0.001 })
    }
}

/// Что экран делает со страницей, когда клавиатура приходит и уходит.
struct KeyboardScreenTests {
    private let screen: PageScreen, window: UIWindow

    init() throws {
        // Место на экране система считает только для окна, у которого есть сцена.
        window = UIWindow(windowScene: try #require(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first))
        window.frame = CGRect(x: 0, y: 0, width: 440, height: 956)
        screen = PageScreen(role: TelegramRole(cloud: freshMemory()), haptics: Quiet(), store: .nonPersistent(), calls: NoCalls(),
                            outside: { _ in }, paste: { nil }, offer: { _, _, _ in }, gallery: NoGallery(), studio: nil)
        window.rootViewController = screen
        window.isHidden = false
        screen.warm(origin: URL(string: "http://127.0.0.1:8903/")!, telegram: false)
        window.layoutIfNeeded()
        screen.bridge?.receive(from: "page", "boot", [:])                    // готовой страницы нет: всё сказанное ей копится
    }

    private func say(_ words: JSON) { screen.bridge?.receive(from: "page", "kb", words) }
    private var told: [JSON] { screen.bridge?.backlog.items.filter { $0.type == "kb" }.map(\.data) ?? [] }
    /// Насколько страница короче экрана.
    private var cut: Double {
        window.layoutIfNeeded()
        return screen.view.bounds.height - (screen.web?.frame.maxY ?? 0)
    }

    private func keyboard(_ height: Double) {
        let whole = screen.view.convert(screen.view.bounds, to: nil)
        let end = CGRect(x: 0, y: whole.maxY - height, width: whole.width, height: max(height, 1))
        NotificationCenter.default.post(name: UIResponder.keyboardWillChangeFrameNotification, object: window.screen, userInfo: [
            UIResponder.keyboardFrameEndUserInfoKey: NSValue(cgRect: window.convert(end, to: window.screen.coordinateSpace)),
            UIResponder.keyboardAnimationDurationUserInfoKey: 0.0, UIResponder.keyboardAnimationCurveUserInfoKey: UInt(7),
        ])
    }

    @Test func `прежняя страница становится короче, как в телеграме`() {
        keyboard(300)
        #expect(cut == 300 && told.isEmpty)
        keyboard(0)
        #expect(cut == 0)
    }

    @Test func `страница знает слова: сначала говорим, а короче она станет, когда клавиатура стоит`() {
        say(["forms": true])
        keyboard(300)
        #expect(cut == 300 && told.first?["h"] == 300 && told.last?["still"] == true)
        keyboard(0)
        #expect(cut == 0 && told.contains { $0["h"] == 0 })
    }

    @Test func `форма держит подвал сама — страница во весь рост`() {
        say(["forms": true]); say(["hold": true])
        keyboard(300)
        #expect(cut == 0 && told.first?["h"] == 300)
        say(["hold": false])                                                // слоёв не хватило
        #expect(cut == 300)
        say(["hold": true])
        #expect(cut == 0)
    }

    @Test func `«Связь» открыта — во весь рост, закрыта — как раньше`() {
        say(["own": true])
        keyboard(300)
        #expect(cut == 0 && screen.isPageLifting && told.first?["h"] == 300)
        say(["own": false])
        #expect(!screen.isPageLifting && cut == 0)
        keyboard(0)
        #expect(cut == 0)
    }

    @Test(arguments: [(nil, 266), (14, 280), (90, 300)] as [(Double?, Double)])
    func `низ чата стоит ниже домашней черты — ему и ехать дальше`(dip: Double?, way: Double) throws {
        screen.additionalSafeAreaInsets.bottom = 34 - screen.view.safeAreaInsets.bottom
        window.layoutIfNeeded()
        try #require(screen.view.safeAreaInsets.bottom == 34)
        say(dip.map { ["own": true, "dip": .number($0)] } ?? ["own": true])
        keyboard(300)
        #expect(screen.low?.level == way && told.first?["h"] == 300)
    }

    @available(iOS 26, *) @Test func `у краёв страницы в «Связи» затемняет она сама, а не система`() throws {
        let page = try #require(screen.web?.scrollView)
        let edges = { [page.topEdgeEffect, page.leftEdgeEffect, page.bottomEdgeEffect, page.rightEdgeEffect].map(\.isHidden) }
        let before = edges()
        say(["own": true])
        #expect(edges() == [true, true, true, true])
        say(["own": false])
        #expect(edges() == before && before.contains(false))
    }

    @Test func `поле отпустили — страница растёт раньше, чем клавиатура тронется`() {
        say(["forms": true])
        keyboard(300)
        screen.bridge?.receive(from: "page", "typing", ["on": false])
        #expect(cut == 0)
        screen.bridge?.receive(from: "page", "typing", ["on": true])
        #expect(cut == 300)
    }

    @Test func `страница началась заново — прежние слова не в счёт`() {
        say(["forms": true]); say(["hold": true]); say(["own": true])
        screen.bridge?.receive(from: "page", "boot", [:])
        #expect(!screen.isPageLifting)
        keyboard(300)
        #expect(cut == 300 && told.isEmpty)
    }

    @Test func `цвет под углами клавиатуры — только из трёх чисел`() {
        let before = screen.view.backgroundColor
        say(["under": [10, 20]]); say(["under": ["а", "б", "в"]])
        #expect(screen.view.backgroundColor == before)
        say(["under": [255, 0, 0]])
        #expect(screen.view.backgroundColor == UIColor(red: 1, green: 0, blue: 0, alpha: 1))
    }

    private final class NoGallery: Gallery {
        func open(many: Bool, over screen: UIViewController, _ done: @escaping ([URL]?) -> Void) { done(nil) }
        func attach(_ clip: Clip, over screen: UIViewController, _ done: @escaping (Parcel) -> Void) { done(Parcel(text: clip.text)) }
        func warm() {}
        func close() {}
    }

    private final class Quiet: Haptics {
        func warm() {}
        func play(_ feel: Feel, _ strength: Double) {}
        func allowWhileRecording() {}
    }
}
