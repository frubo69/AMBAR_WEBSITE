import UIKit

/// Замок над кругом: ведут палец вверх — закрывается, закрылся — стал паузой. Стоит на месте, круг подъезжает к нему.
final class Latch: UIView {
    static let side = 40.0, tall = 72.0
    /// Середина замка — на столько выше середины круга, середина паузы — на 98.
    static let above = 122.0

    let key = UIButton()
    private let pane = Glass.pane(clear: true, touch: true)
    private lazy var glass = pane.effect
    private let lock = CALayer(), body = CAShapeLayer(), bow = CAShapeLayer(), arrow = CAShapeLayer(), pause = CAShapeLayer()
    /// Закрыт — стал паузой: только тогда её и нажимают.
    private(set) var isShut = false { didSet { key.isHidden = !isShut } }

    init() {
        super.init(frame: CGRect(x: 0, y: 0, width: Self.side, height: Self.tall))
        addSubview(pane)
        body.path = UIBezierPath(roundedRect: CGRect(x: 3.75, y: 14, width: 16.5, height: 14), cornerRadius: 3.8).cgPath
        let tip = UIBezierPath()
        tip.move(to: CGPoint(x: -7.5, y: 3.4))
        tip.addLine(to: CGPoint(x: 0, y: -3.4))
        tip.addLine(to: CGPoint(x: 7.5, y: 3.4))
        arrow.path = tip.cgPath
        for line in [body, bow, arrow] {
            line.fillColor = nil
            line.lineWidth = 2
            line.lineCap = .round
            line.lineJoin = .round
        }
        lock.bounds = CGRect(x: 0, y: 0, width: 24, height: 32)
        lock.addSublayer(body)
        lock.addSublayer(bow)
        let bars = UIBezierPath(roundedRect: CGRect(x: -9, y: -8.5, width: 6, height: 17), cornerRadius: 2.6)
        bars.append(UIBezierPath(roundedRect: CGRect(x: 3, y: -8.5, width: 6, height: 17), cornerRadius: 2.6))
        pause.path = bars.cgPath
        pause.position = CGPoint(x: 20, y: 60)
        [lock, arrow, pause].forEach(layer.addSublayer)
        key.frame = CGRect(x: -8, y: 32, width: 56, height: 56)
        key.accessibilityLabel = "Пауза"
        key.isHidden = true
        addSubview(key)
        turn(0)
    }

    required init?(coder: NSCoder) { nil }

    override func point(inside point: CGPoint, with event: UIEvent?) -> Bool { isShut && key.frame.contains(point) }

    /// Насколько закрыт, от нуля до единицы.
    func turn(_ way: Double) {
        guard !isShut else { return }
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        pane.frame = CGRect(x: 0, y: 40 * way, width: Self.side, height: Self.tall - 32 * way)
        lock.position = CGPoint(x: 20, y: 26 + 31.75 * way)
        lock.opacity = 1
        pause.opacity = 0
        let top = 14 - 5.5 - 4.4 * (1 - way), path = UIBezierPath()
        path.move(to: CGPoint(x: 6.5, y: 14))
        path.addLine(to: CGPoint(x: 6.5, y: top + 5.5))
        path.addArc(withCenter: CGPoint(x: 12, y: top + 5.5), radius: 5.5, startAngle: .pi, endAngle: 0, clockwise: true)
        path.addLine(to: CGPoint(x: 17.5, y: 14))
        bow.path = path.cgPath
        arrow.position = CGPoint(x: 20, y: 56 + way)
        arrow.opacity = Float(max(0, 1 - 1.6 * way))
        arrow.setAffineTransform(CGAffineTransform(scaleX: max(0.05, 1 - 1.5 * way), y: 1))
        CATransaction.commit()
    }

    func appear(isLocked: Bool, isDay: Bool) {
        let ink = (isDay ? UIColor.black : .white).cgColor
        for line in [body, bow, arrow] { line.strokeColor = ink }
        pause.fillColor = ink
        pane.effect = glass
        layer.removeAllAnimations()
        isShut = false
        turn(isLocked ? 1 : 0)
        layer.go("transform.translation.y", 0, Orb.pop, from: isLocked ? 36 : 100)
        layer.fade(1, 0.15, from: 0)
        layer.setValue(1, forKeyPath: "transform.scale")
        guard !isLocked else {
            isShut = true
            lock.opacity = 0
            pause.opacity = 1
            return
        }
        arrow.sway("transform.translation.y", 0, -3.5, 0.55)
        bow.sway("transform.translation.y", 0, -1.2, 0.55)
    }

    func shut() {
        guard !isShut else { return }
        turn(max(0, min(1, (pane.frame.minY) / 40)))
        isShut = true
        [arrow, bow].forEach { $0.removeAllAnimations() }
        UIView.animate(withDuration: 0.2, delay: 0, options: .curveEaseInOut) { self.pane.frame = CGRect(x: 0, y: 40, width: Self.side, height: Self.side) }
        arrow.fade(0, 0.1)
        lock.fade("position.y", 57.75, 0.12)
        lock.fade("transform.rotation.z", .pi / 4, 0.18)
        lock.fade("transform.scale", 0.55, 0.18)
        lock.fade(0, 0.12, after: 0.06)
        pause.fade(1, 0.12, from: 0, after: 0.08)
        pause.go("transform.scale", 1, Spring(speed: 24, calm: 0.7), from: 0.4, after: 0.06)
    }

    func vanish() {
        isShut = false
        layer.fade("transform.translation.y", 100, 0.18)
        layer.fade("transform.scale", 0.2, 0.18)
        layer.fade(0, 0.16)
        pane.melt(0.16)
    }

    /// Пауза уступает место кнопке «дальше»: она встаёт чуть ниже.
    func give() {
        isShut = false
        layer.fade("transform.scale", 0.6, 0.18)
        pause.fade(0, 0.15)
        pane.melt(0.15)
    }
}

/// Круглая стеклянная кнопка со своим значком.
final class RoundKey: UIControl {
    private let pane: UIVisualEffectView, icon = UIImageView()
    private let glass: UIVisualEffect?
    private(set) var isOn = true

    init(_ image: UIImage?, side: Double, clear: Bool = true, label: String, _ act: @escaping () -> Void) {
        pane = Glass.pane(clear: clear, touch: true)
        glass = pane.effect
        super.init(frame: CGRect(x: 0, y: 0, width: side, height: side))
        pane.frame = bounds
        pane.isUserInteractionEnabled = false
        icon.image = image
        icon.tintColor = .label
        icon.contentMode = .center
        icon.frame = bounds
        addSubview(pane)
        addSubview(icon)
        addAction(UIAction { _ in act() }, for: .touchUpInside)
        accessibilityLabel = label
        isAccessibilityElement = true
        accessibilityTraits = .button
    }

    required init?(coder: NSCoder) { nil }

    func swap(_ image: UIImage?) {
        UIView.transition(with: icon, duration: 0.2, options: .transitionCrossDissolve) { self.icon.image = image }
    }

    /// Значок качнулся: кнопку услышали.
    func nod() { icon.layer.play("transform.scale", [1, 0.78, 1.08, 1], for: 0.32) }

    override var isHighlighted: Bool {
        didSet {
            guard isHighlighted != oldValue else { return }
            icon.layer.go("transform.scale", isHighlighted ? 0.88 : 1, Spring(speed: 26, calm: 0.7))
            pane.layer.go("transform.scale", isHighlighted ? 1.12 : 1, Spring(speed: 22, calm: 0.6))
        }
    }

    override func point(inside point: CGPoint, with event: UIEvent?) -> Bool { isOn && bounds.insetBy(dx: -4, dy: -4).contains(point) }

    /// Стекло прозрачности слоя не слушается: гаснет значок, а само оно растворяется.
    func pop(_ isOn: Bool, after delay: Double = 0) {
        guard isOn != self.isOn else { return }
        set(isOn)
        icon.layer.fade(isOn ? 1 : 0, 0.2, from: isOn ? 0 : 1, after: delay)
        layer.go("transform.scale", isOn ? 1 : 0.4, Spring(speed: 20, calm: isOn ? 0.75 : 1), from: isOn ? 0.4 : 1, after: delay)
        UIView.animate(withDuration: 0.2, delay: delay) { self.pane.effect = isOn ? self.glass : nil }
    }

    func hide() {
        set(false)
        icon.layer.opacity = 0
        pane.effect = nil
    }

    private func set(_ isOn: Bool) {
        self.isOn = isOn
        isUserInteractionEnabled = isOn
        isAccessibilityElement = isOn
    }
}
