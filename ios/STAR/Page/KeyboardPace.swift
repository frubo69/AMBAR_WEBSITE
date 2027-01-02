import UIKit

/// Невидимая точка, которую система двигает «как клавиатуру». По ней видно кривую — на каждой iOS она своя, в справке её
/// нет — и ту самую секунду, с которой клавиатура тронулась.
final class KeyboardPace {
    struct Ride {
        /// Само движение: его можно положить на любой слой.
        let move: CABasicAnimation
        /// Доля пути через равные отрезки времени, от 0 до 1.
        let curve: [Double]
    }

    private let point = UIView()
    private var waiting: [CFRunLoopObserver] = []
    private var count = 0

    init(in view: UIView) {
        point.isUserInteractionEnabled = false
        view.addSubview(point)
    }

    isolated deinit { forget() }

    /// Как поедет клавиатура; `nil` — встанет сразу. `onStart` — секунда, когда она тронулась, по `CACurrentMediaTime`;
    /// приходит ещё раз, если первая оказалась неточной. `onStill` — доехала и больше никуда не собирается.
    func ride(_ info: [AnyHashable: Any], onStart: @escaping (Double) -> Void, onStill: @escaping () -> Void) -> Ride? {
        forget()
        count += 1
        let time = info[UIResponder.keyboardAnimationDurationUserInfoKey] as? Double ?? 0
        let curve = info[UIResponder.keyboardAnimationCurveUserInfoKey] as? UInt ?? 7
        point.layer.removeAllAnimations()
        guard time > 0, UIView.areAnimationsEnabled else { return nil }
        UIView.animate(withDuration: time, delay: 0, options: .init(rawValue: curve << 16)) {
            self.point.center.y = self.point.center.y == 0 ? 1 : 0
        } completion: { [count] _ in
            if count == self.count { onStill() }
        }
        guard let animation, animation.duration > 0, let move = animation.copy() as? CABasicAnimation else { return nil }
        move.delegate = nil
        waitForStart(move.duration, onStart)
        let steps = 60
        return Ride(move: move, curve: (0...steps).map { animation.progress(Double($0) / Double(steps)) })
    }

    /// Дальше её ведёт палец: о конце этой дороги не сообщать.
    func stop() {
        forget()
        count += 1
    }

    private var animation: CAAnimation? { point.layer.animation(forKey: "position") }
    /// Секунда, с которой клавиатура тронулась, если кадр уже ушёл на экран.
    var start: Double? { animation.flatMap { $0.beginTime > 0 ? $0.beginTime : nil } }

    /// Начало движению назначает отправка кадра в конце витка цикла — общее на всех, кто поехал вместе. Сама отправка долгая,
    /// поэтому секунду берём прямо перед ней, а после сверяем с настоящей. Первый раз после запуска система поднимает клавиатуру
    /// без передышки почти секунду: кадр уходит мимо нас, и к концу витка движение уже снято — значит, кончилось.
    private func waitForStart(_ time: Double, _ onStart: @escaping (Double) -> Void) {
        var told = 0.0
        func tell(_ start: Double) {
            guard abs(start - told) > 0.004 else { return }
            told = start
            onStart(start)
        }
        waiting = [FrameEnd.listen(at: FrameEnd.commit - 1) { [weak self] in
            guard let self else { return true }
            tell(animation.map { $0.beginTime > 0 ? $0.beginTime : CACurrentMediaTime() } ?? CACurrentMediaTime() - time)
            return true
        }, FrameEnd.listen(at: FrameEnd.commit + 1) { [weak self] in
            guard let self, let animation else { return true }
            guard animation.beginTime > 0 else { return false }
            tell(animation.beginTime)
            return true
        }]
    }

    private func forget() {
        waiting.forEach(CFRunLoopObserverInvalidate)
        waiting = []
    }
}

/// Конец витка главного цикла: в нём кадр уходит на экран.
enum FrameEnd {
    /// Место отправки среди слушателей цикла.
    static let commit = 2_000_000

    /// Звать в конце каждого витка, пока не ответит «хватит».
    @discardableResult static func listen(at order: Int, _ heard: @escaping () -> Bool) -> CFRunLoopObserver {
        let observer = CFRunLoopObserverCreateWithHandler(nil, CFRunLoopActivity.beforeWaiting.rawValue, true, order) { observer, _ in
            if MainActor.assumeIsolated(heard) { CFRunLoopObserverInvalidate(observer) }
        }!
        CFRunLoopAddObserver(CFRunLoopGetMain(), observer, .commonModes)
        return observer
    }
}

/// Зовёт перед самой отправкой кадра, когда страница уже поставила все свои слои — и новые тоже.
final class Probe: UIView {
    var told: () -> Void = {}
    override func layoutSubviews() {
        super.layoutSubviews()
        told()
    }
}

extension CAAnimation {
    /// Какую долю пути анимация прошла к доле `share` своего времени.
    func progress(_ share: Double) -> Double {
        guard share > 0 else { return 0 }
        guard share < 1 else { return 1 }
        guard let spring = self as? CASpringAnimation else { return timingFunction?.value(share) ?? share }
        return spring.travelled(share * duration)
    }
}

private extension CASpringAnimation {
    /// Пружина от 0 к 1 через `time` секунд.
    func travelled(_ time: Double) -> Double {
        let mass = Double(mass), stiffness = Double(stiffness), velocity = Double(initialVelocity)
        let pace = (stiffness / mass).squareRoot(), damping = Double(damping) / (2 * (stiffness * mass).squareRoot())
        if abs(damping - 1) < 0.0005 { return 1 - exp(-pace * time) * (1 + (pace - velocity) * time) }
        if damping < 1 {
            let wave = pace * (1 - damping * damping).squareRoot()
            return 1 - exp(-damping * pace * time) * (cos(wave * time) + (damping * pace - velocity) / wave * sin(wave * time))
        }
        let spread = pace * (damping * damping - 1).squareRoot(), slow = -damping * pace + spread, fast = -damping * pace - spread
        let share = (-velocity - fast) / (slow - fast)
        return 1 - share * exp(slow * time) - (1 - share) * exp(fast * time)
    }
}

extension CAMediaTimingFunction {
    func value(_ time: Double) -> Double {
        var first = [Float](repeating: 0, count: 2), second = first
        getControlPoint(at: 1, values: &first)
        getControlPoint(at: 2, values: &second)
        func bezier(_ t: Double, _ a: Float, _ b: Float) -> Double {
            3 * t * (1 - t) * (1 - t) * Double(a) + 3 * t * t * (1 - t) * Double(b) + t * t * t
        }
        var low = 0.0, high = 1.0
        for _ in 0..<30 {
            let middle = (low + high) / 2
            if bezier(middle, first[0], second[0]) < time { low = middle } else { high = middle }
        }
        return bezier((low + high) / 2, first[1], second[1])
    }
}
