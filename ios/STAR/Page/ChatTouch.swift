import UIKit

/// Палец в «Связи». Жесты страница ведёт сама, но два дела может только приложение.
///
/// Повели вбок — прокрутке это касание больше не нужно. Иначе она отберёт его, едва палец уйдёт вниз по дуге: сообщение,
/// которое тянули для ответа, сорвётся на полпути, и поедет чат.
///
/// Повели вниз при открытой клавиатуре и дошли до поля ввода — дальше поле, клавиатура и переписка идут за пальцем, как
/// в телеграме. Отпустили на ходу вниз — клавиатура уходит, остановились — возвращается.
final class ChatTouch {
    private enum Way { case unknown, side, along, pull, spent }

    let grip = Grip()
    /// Верх поля ввода, если переписку под пальцем видно и клавиатуру сейчас можно тянуть.
    var brink: (UIScrollView) -> Double? = { _ in nil }
    /// Поле и клавиатура — на столько точек ниже своего места.
    var pull: (Double) -> Void = { _ in }
    /// Палец убрали. Вели ли вниз до последнего.
    var drop: (_ isFalling: Bool) -> Void = { _ in }

    private var way = Way.unknown
    private var edge: Double?
    private var list: UIScrollView?
    private var last = 0.0

    init() {
        grip.onMove = { [weak self] in self?.moved() }
        grip.onEnd = { [weak self] in self?.ended(isLost: $0) }
    }

    /// Клавиатура сменилась сама: до следующего касания палец её не ведёт.
    func stop() { if way == .pull { way = .spent } }

    /// Над сообщением под пальцем открылось меню: дальше он выбирает в нём, а не листает.
    func seize() {
        guard grip.finger?.isDown == true else { return }
        grip.halt()
        way = .spent
    }

    private func moved() {
        guard let finger = grip.finger else { return }
        if way == .unknown { way = choose(finger) }
        switch way {
        case .along:
            // Клавиатура могла ещё ехать, когда палец лёг.
            if edge == nil, let found = list.flatMap(brink), finger.start.y < found { edge = max(found, last) }
            if let edge, finger.now.y > edge { begin(edge) } else { last = finger.now.y }
        case .pull: break
        default: return
        }
        if way == .pull { lead(finger.now.y) }
    }

    /// Направление выбираем тем же правилом, что страница, но чуть позже неё: у самой границы ей виднее.
    private func choose(_ finger: Grip.Finger) -> Way {
        let x = abs(finger.now.x - finger.start.x), y = abs(finger.now.y - finger.start.y)
        guard max(x, y) >= 12 else { return .unknown }
        guard x <= 1.24 * y else {
            grip.halt()
            return .side
        }
        list = grip.lists.first
        last = finger.start.y
        return .along
    }

    /// Дошли до поля. Прокрутка встаёт: переписка едет вместе с ним.
    private func begin(_ edge: Double) {
        grip.halt()
        way = .pull
        // Палец перескочил край поля между двумя кадрами: остаток пути до него переписка не проехала.
        scroll(last - edge)
        last = edge
    }

    private func lead(_ y: Double) {
        guard let edge else { return }
        // Вернулись выше поля — дальше за пальцем снова идёт одна переписка.
        scroll(min(last, edge) - min(y, edge))
        last = y
        pull(max(0, y - edge))
    }

    /// Прокрутить ленту на столько точек: за край она не уходит.
    private func scroll(_ by: Double) {
        guard let list, by != 0, list.contentOffset.y > 0 || by > 0 else { return }
        let end = max(0, list.contentSize.height - list.bounds.height)
        list.contentOffset.y = min(max(0, list.contentOffset.y + by), max(end, list.contentOffset.y))
    }

    private func ended(isLost: Bool) {
        let isPulling = way == .pull
        (way, edge, list) = (.unknown, nil, nil)
        if isPulling { drop(!isLost && (grip.finger?.speed.dy ?? 0) > 100) }
    }
}

/// Клавиатура, которую тянет палец. Окно у неё чужое, поэтому двигаем слои внутри него — так же она уезжает вбок вместе с чатом.
final class KeyboardPull {
    private let layer: CALayer
    /// На сколько точек она ниже своего места.
    private(set) var way = 0.0
    /// Её сейчас держит палец, а не она возвращается.
    private(set) var isHeld = false
    private var rides = 0

    init(_ layer: CALayer) { self.layer = layer }

    /// За пальцем. Взяли на обратном пути — его остаток доезжает сам, и рывка нет.
    func follow(_ way: Double) {
        isHeld = true
        self.way = way
        let still = CABasicAnimation(keyPath: "sublayerTransform")
        still.isAdditive = true
        still.fromValue = Self.shift(way)
        still.toValue = Self.shift(way)
        still.fillMode = .both
        still.isRemovedOnCompletion = false
        layer.add(still, forKey: "pull")
    }

    /// Доехать сюда.
    func move(to way: Double, with ride: CABasicAnimation?) {
        let from = self.way
        follow(way)
        isHeld = false
        guard let ride = ride?.copy() as? CABasicAnimation else { return }
        ride.keyPath = "sublayerTransform"
        ride.isAdditive = true
        ride.fromValue = Self.shift(from - way)
        ride.toValue = Self.shift(0)
        ride.fillMode = .backwards
        rides += 1
        layer.add(ride, forKey: "pull-\(rides)")
    }

    @objc func free() {
        for key in layer.animationKeys() ?? [] where key.hasPrefix("pull") { layer.removeAnimation(forKey: key) }
    }

    /// Ушла за край — спрятать по-настоящему: этого уже не видно. Слои вернутся на место, когда она спрячется или её позовут снова.
    func hide(_ view: UIView, then done: @escaping () -> Void) {
        for name in [UIResponder.keyboardDidHideNotification, UIResponder.keyboardWillShowNotification] {
            NotificationCenter.default.addObserver(self, selector: #selector(free), name: name, object: nil)
        }
        UIView.performWithoutAnimation { _ = view.endEditing(true) }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
            self.free()
            done()
        }
    }

    private static func shift(_ way: Double) -> NSValue { NSValue(caTransform3D: CATransform3DMakeTranslation(0, way, 0)) }
}
