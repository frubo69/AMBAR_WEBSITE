import UIKit

/// Круг записи: ядро и две волны, которые дышат от голоса. Поле 220 точек, ядро — 0,45 его.
final class Orb: UIView {
    static let side = 220.0, core = 99.0, flight = 0.3
    /// Появляется с перелётом: полсекунды, затухание 0,55.
    static let pop = Spring(speed: 25, calm: 0.55)

    private let body = CALayer(), outer = Wave(), middle = Wave(), disc = CALayer()
    private let sign = UIImageView(), send = UIImageView(image: Mark.arrow)
    /// Кнопка сообщения, которой круг становится в полёте.
    private var ring: Ring?
    private var level = 0.0, shown = 0.0
    private var lean = CGPoint.zero, at = CGPoint.zero, small = 1.0
    /// Насколько волны раскрыты: растут при появлении.
    private var swell = 0.0
    private(set) var isLocked = false

    init(color: UIColor, isRound: Bool) {
        super.init(frame: CGRect(x: 0, y: 0, width: Self.side, height: Self.side))
        isUserInteractionEnabled = false
        body.frame = bounds
        layer.addSublayer(body)
        for (wave, alpha) in [(outer, 0.22), (middle, 0.34)] {
            wave.shape.position = CGPoint(x: Self.side / 2, y: Self.side / 2)
            wave.shape.fillColor = color.withAlphaComponent(alpha).cgColor
            wave.shape.strokeColor = UIColor(white: 1, alpha: 0.16).cgColor
            wave.shape.lineWidth = 0.66
            body.addSublayer(wave.shape)
        }
        disc.frame = CGRect(x: (Self.side - Self.core) / 2, y: (Self.side - Self.core) / 2, width: Self.core, height: Self.core)
        disc.cornerRadius = Self.core / 2
        disc.backgroundColor = color.cgColor
        disc.borderWidth = 0.66
        disc.borderColor = UIColor(white: 1, alpha: 0.2).cgColor
        body.addSublayer(disc)
        sign.image = isRound ? Mark.camera : Mark.mic
        for view in [sign, send] {
            view.tintColor = .white
            view.contentMode = .center
            view.frame = CGRect(x: 0, y: 0, width: 36, height: 36)
            view.center = CGPoint(x: Self.core / 2, y: Self.core / 2)
            disc.addSublayer(view.layer)
        }
        send.layer.opacity = 0
        accessibilityLabel = "Отправить"
        accessibilityTraits = .button
    }

    required init?(coder: NSCoder) { nil }

    func hear(_ level: Double) { self.level = min(4, level) / 4 }

    /// Куда ведёт палец: круг догоняет его за несколько кадров.
    func follow(_ slip: Slip) {
        at = CGPoint(x: -slip.left, y: -slip.up)
        small = slip.scale
    }

    func tick(_ time: Double) {
        let near = 1 - pow(0.7, time * 60)
        lean.x += (at.x - lean.x) * near
        lean.y += (at.y - lean.y) * near
        shown += (level - shown) * (1 - pow(0.9, time * 60))
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        transform = CGAffineTransform(translationX: 0, y: lean.y).scaledBy(x: small, y: small).translatedBy(x: lean.x, y: 0)
        let wide = (0.627 + (1.178 - 0.627) * shown) * (0.72 + 0.28 * swell), core = Self.core / Self.side
        outer.tick(time, side: Self.side * max(core, wide), speed: 0.9 + 3.1 * shown)
        middle.tick(time, side: Self.side * (core * max(core, wide)).squareRoot(), speed: 0.9 + 3.1 * shown)
        CATransaction.commit()
        swell = min(1, swell + time / 0.35)
    }

    func appear(isLocked: Bool = false) {
        body.removeAllAnimations()
        swell = 0
        at = .zero
        small = 1
        body.go("transform.scale", 1, Self.pop, from: 0.2)
        body.fade(1, 0.1, from: 0)
        self.isLocked = isLocked
        send.layer.opacity = isLocked ? 1 : 0
        sign.layer.opacity = isLocked ? 0 : 1
        send.layer.transform = CATransform3DIdentity
        sign.layer.transform = CATransform3DIdentity
    }

    /// Заперли: круг возвращается на место, вместо микрофона — стрелка.
    func lock() {
        guard !isLocked else { return }
        isLocked = true
        at = .zero
        small = 1
        send.layer.fade(1, 0.2)
        send.layer.go("transform.scale", 1, Spring(speed: 22, calm: 0.8), from: 0.3)
        sign.layer.fade(0, 0.2)
        sign.layer.fade("transform.scale", 0.01, 0.2)
    }

    /// Запись кончилась ничем.
    func vanish() {
        body.fade("transform.scale", 0.2, 0.18)
        body.fade(0, 0.18)
    }

    /// Запись встала на паузу: круг съёживается в кнопку «отправить».
    func shrink() {
        body.fade("transform.scale", 0.33, 0.18)
        body.fade(0, 0.05, after: 0.13)
    }

    /// Улетает в сообщение и на первых же кадрах становится его кнопкой: другой цвет, а вместо микрофона — крестик в кольце.
    func fly(to nest: RecordStage.Nest?) {
        guard let nest else { return body.fade(0, 0.09) }
        let place = nest.place, from = disk, scale = transform.a
        body.fade("transform.translation.x", (place.midX - from.midX) / scale, Self.flight, from: 0, .init(controlPoints: 0.23, 1, 0.32, 1))
        body.fade("transform.translation.y", (place.midY - from.midY) / scale, Self.flight, from: 0, .init(controlPoints: 0.19919, 0.01064, 0.27921, 0.91025))
        body.fade("transform.scale", place.width / from.width, Self.flight, from: 1, .init(controlPoints: 0.19919, 0.01064, 0.27921, 0.91025))
        let ring = Ring(side: Self.core, ink: nest.ink, paint: nest.paint)
        self.ring = ring
        ring.frame = disc.bounds
        disc.addSublayer(ring.layer)
        ring.run()
        ring.layer.fade(1, 0.08, from: 0)
        for wave in [outer, middle] { wave.shape.fade(0, 0.1) }
        // Прилетел — под ним уже такая же кнопка страницы.
        body.fade(0, 0.1, after: Self.flight + 0.05)
    }

    /// Насколько круг поднялся за пальцем.
    var rise: Double { -lean.y }

    /// Само ядро, где его видно сейчас.
    var disk: CGRect {
        let side = Self.core * transform.a
        return CGRect(x: center.x + transform.tx - side / 2, y: center.y + transform.ty - side / 2, width: side, height: side)
    }
}

/// Волна: замкнутая линия через восемь точек, которые всё время уходят к новым местам.
final class Wave {
    let shape = CAShapeLayer()
    private static let count = 8
    private var from = Wave.shuffle(), to = Wave.shuffle(), way = Double.random(in: 0..<1)

    private static func shuffle() -> [CGPoint] {
        let turn = 2 * Double.pi / Double(count)
        return (0..<count).map { index in
            let round = Double.random(in: 1 / 1.1...1) / 2, angle = Double(index) * turn + Double.random(in: -0.05...0.05) * turn
            return CGPoint(x: cos(angle) * round, y: sin(angle) * round)
        }
    }

    func tick(_ time: Double, side: Double, speed: Double) {
        way += time * speed
        if way >= 1 {
            way -= floor(way)
            from = to
            to = Self.shuffle()
        }
        let ease = way * way * (3 - 2 * way)
        let points = zip(from, to).map { CGPoint(x: ($0.x + ($1.x - $0.x) * ease) * side, y: ($0.y + ($1.y - $0.y) * ease) * side) }
        shape.path = Self.smooth(points)
    }

    /// Плавная линия через все точки: в каждой она идёт вдоль отрезка между соседями.
    static func smooth(_ points: [CGPoint]) -> CGPath {
        let path = CGMutablePath(), count = points.count
        guard count > 2 else { return path }
        // Такая доля даёт почти ровный круг, когда точки стоят на круге.
        let pull = 4 / 3 * tan(.pi / 2 / Double(count)) / (2 * sin(2 * .pi / Double(count)))
        func hint(_ index: Int, _ side: Double) -> CGPoint {
            let before = points[(index + count - 1) % count], after = points[(index + 1) % count], here = points[index % count]
            return CGPoint(x: here.x + (after.x - before.x) * pull * side, y: here.y + (after.y - before.y) * pull * side)
        }
        path.move(to: points[0])
        for index in 0..<count {
            path.addCurve(to: points[(index + 1) % count], control1: hint(index, 1), control2: hint((index + 1) % count, -1))
        }
        path.closeSubpath()
        return path
    }
}
