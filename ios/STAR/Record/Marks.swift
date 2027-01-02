import UIKit

/// Значки записи: рисованные линией, чтобы закрывались, поворачивались и росли без картинок.
enum Mark {
    /// Те же микрофон и камера, что на кнопке страницы (team_ui/kind.js): круг вырастает прямо из неё.
    static let mic = line(26, 1.67) { path in
        path.append(UIBezierPath(roundedRect: CGRect(x: 8.5, y: 2.15, width: 9, height: 14.7), cornerRadius: 4.5))
        path.move(to: CGPoint(x: 21.5, y: 12.09))
        path.addLine(to: CGPoint(x: 21.5, y: 12.4))
        path.addArc(withCenter: CGPoint(x: 13, y: 12.4), radius: 8.5, startAngle: 0, endAngle: .pi, clockwise: true)
        path.addLine(to: CGPoint(x: 4.5, y: 12.09))
        path.move(to: CGPoint(x: 13, y: 20.9))
        path.addLine(to: CGPoint(x: 13, y: 25.05))
    }
    static let camera = line(26, 1.67) { path in
        path.append(UIBezierPath(roundedRect: CGRect(x: 2, y: 2, width: 22, height: 22), cornerRadius: 7.2))
        path.append(UIBezierPath(ovalIn: CGRect(x: 8, y: 8, width: 10, height: 10)))
    }
    static let arrow = line(36, 3.5) { path in
        path.move(to: CGPoint(x: 18, y: 33.4))
        path.addLine(to: CGPoint(x: 18, y: 2.8))
        path.move(to: CGPoint(x: 6.4, y: 14.4))
        path.addLine(to: CGPoint(x: 18, y: 2.8))
        path.addLine(to: CGPoint(x: 29.6, y: 14.4))
    }
    static let bin = line(24, 1.33) { path in
        path.move(to: CGPoint(x: 4.55, y: 6)); path.addLine(to: CGPoint(x: 19.45, y: 6))
        path.move(to: CGPoint(x: 8.95, y: 5.9)); path.addLine(to: CGPoint(x: 8.95, y: 4.6))
        path.addQuadCurve(to: CGPoint(x: 10.6, y: 2.95), controlPoint: CGPoint(x: 8.95, y: 2.95))
        path.addLine(to: CGPoint(x: 13.4, y: 2.95))
        path.addQuadCurve(to: CGPoint(x: 15.05, y: 4.6), controlPoint: CGPoint(x: 15.05, y: 2.95))
        path.addLine(to: CGPoint(x: 15.05, y: 5.9))
        path.move(to: CGPoint(x: 6.05, y: 6.1)); path.addLine(to: CGPoint(x: 6.85, y: 17.7))
        path.addQuadCurve(to: CGPoint(x: 9.2, y: 20), controlPoint: CGPoint(x: 7.05, y: 20))
        path.addLine(to: CGPoint(x: 14.8, y: 20))
        path.addQuadCurve(to: CGPoint(x: 17.15, y: 17.7), controlPoint: CGPoint(x: 16.95, y: 20))
        path.addLine(to: CGPoint(x: 17.95, y: 6.1))
        for (top, low) in [(9, 9.5), (12, 12), (15, 14.5)] { path.move(to: CGPoint(x: top, y: 9)); path.addLine(to: CGPoint(x: low, y: 17)) }
    }

    /// Самолётик кнопки «отправить» — тот же, что у страницы.
    static let plane = line(26, 1.5, isFull: true) { path in
        let corners = [(21.1, 5.65), (2.9, 13.1), (6.9, 14.4), (18.9, 7.5), (11.3, 16), (18.7, 20.7)].map { CGPoint(x: $0.0, y: $0.1) }
        path.move(to: corners[0])
        corners.dropFirst().forEach(path.addLine)
        path.close()
    }

    /// Другая камера: снимок и две стрелки по кругу.
    static let flip = image(26) {
        let arrows = UIBezierPath()
        for turn in [0, Double.pi] {
            let arc = UIBezierPath(arcCenter: .zero, radius: 5.05, startAngle: 3.9 + turn, endAngle: 6.07 + turn, clockwise: true)
            arrows.append(arc)
            let head = UIBezierPath(cgPath: corners([(3, -0.75, 0), (6.8, -0.75, 0), (4.9, 1.5, 0)]))
            head.apply(CGAffineTransform(rotationAngle: turn))
            stroke(head, 0.5)
            head.fill()
        }
        stroke(arrows, 1.33)
        stroke(UIBezierPath(cgPath: corners([
            (-11.35, -7.5, 3.2), (-6, -7.5, 1.3), (-3.5, -10.1, 1.3), (3.5, -10.1, 1.3), (6, -7.5, 1.3),
            (11.35, -7.5, 3.2), (11.35, 8.75, 3.2), (-11.35, 8.75, 3.2),
        ])), 1.33)
    }

    /// Вспышка: горит — молния залита, не горит — перечёркнута, и у черты с одной стороны просвет.
    static let lit = image(26) { bolt.fill(); stroke(bolt, 1.33) }
    static let dark = image(26) {
        stroke(bolt, 1.33)
        let slash = UIBezierPath()
        slash.move(to: CGPoint(x: -9.5, y: -9.45))
        slash.addLine(to: CGPoint(x: 10.6, y: 10.85))
        let gap = UIBezierPath(cgPath: slash.cgPath)
        gap.apply(CGAffineTransform(translationX: -0.95, y: 0.95))
        stroke(gap, 1.6, .clear)
        stroke(slash, 1.33)
    }
    private static let bolt = UIBezierPath(cgPath: corners([
        (5.1, -13.25, 1.05), (1.44, -1.67, 0.5), (7.6, -1.67, 1.05), (-6.1, 13.25, 1.05), (-2.44, 1.67, 0.5), (-8.6, 1.67, 1.05),
    ]))

    static func line(_ side: Double, _ width: Double, isFull: Bool = false, _ draw: (UIBezierPath) -> Void) -> UIImage {
        let path = UIBezierPath()
        draw(path)
        path.apply(CGAffineTransform(translationX: -side / 2, y: -side / 2))
        return image(side) {
            stroke(path, width)
            if isFull { path.fill() }
        }
    }

    /// Рисуют от середины.
    private static func image(_ side: Double, _ draw: () -> Void) -> UIImage {
        UIGraphicsImageRenderer(size: CGSize(width: side, height: side)).image { page in
            page.cgContext.translateBy(x: side / 2, y: side / 2)
            UIColor.white.set()
            draw()
        }.withRenderingMode(.alwaysTemplate)
    }

    private static func stroke(_ path: UIBezierPath, _ width: Double, _ blend: CGBlendMode = .normal) {
        path.lineWidth = width
        path.lineCapStyle = .round
        path.lineJoinStyle = .round
        path.stroke(with: blend, alpha: 1)
    }

    /// Многоугольник, у которого каждый угол скруглён по-своему.
    private static func corners(_ list: [(x: Double, y: Double, round: Double)]) -> CGPath {
        let path = CGMutablePath(), last = list[list.count - 1], first = list[0]
        path.move(to: CGPoint(x: (last.x + first.x) / 2, y: (last.y + first.y) / 2))
        for (index, corner) in list.enumerated() {
            let next = list[(index + 1) % list.count]
            path.addArc(tangent1End: CGPoint(x: corner.x, y: corner.y), tangent2End: CGPoint(x: next.x, y: next.y), radius: corner.round)
        }
        path.closeSubpath()
        return path
    }
}

/// Цвет кнопки «отправить»: сверху чуть светлее, по краю тонкий блик — как у страницы (team_ui/foot.css).
final class Gloss: UIView {
    override class var layerClass: AnyClass { CAGradientLayer.self }

    init(_ color: UIColor) {
        super.init(frame: .zero)
        backgroundColor = color
        isUserInteractionEnabled = false
        layer.zPosition = -1              // под знаком, когда бы тот ни появился
        layer.masksToBounds = true
        layer.borderWidth = 0.5
        layer.borderColor = UIColor(white: 1, alpha: 0.38).cgColor
        guard let shine = layer as? CAGradientLayer else { return }
        shine.colors = [0.15, 0, 0, 0.07].map { UIColor(white: 1, alpha: $0).cgColor }
        shine.locations = [0, 0.45, 0.8, 1]
    }

    required init?(coder: NSCoder) { nil }

    override func layoutSubviews() {
        super.layoutSubviews()
        layer.cornerRadius = min(bounds.width, bounds.height) / 2
    }
}

extension CALayer {
    /// Новое место, размер или видимость — и дорога туда от того, что видно сейчас.
    func go(_ key: String, _ to: Double, _ spring: Spring, from: Double? = nil, after delay: Double = 0) {
        let from = from ?? ((presentation() ?? self).value(forKeyPath: key) as? Double ?? to)
        let move = spring.move(key, from, to)
        begin(move, delay)
        land(key, to, move)
    }

    func fade(_ to: Double, _ time: Double, from: Double? = nil, after delay: Double = 0) {
        fade("opacity", to, time, from: from, after: delay)
    }

    func fade(_ key: String, _ to: Double, _ time: Double, from: Double? = nil, after delay: Double = 0,
              _ curve: CAMediaTimingFunction = CAMediaTimingFunction(name: .easeInEaseOut)) {
        let from = from ?? ((presentation() ?? self).value(forKeyPath: key) as? Double ?? to)
        let move = CABasicAnimation(keyPath: key)
        move.fromValue = from
        move.toValue = to
        move.duration = time
        move.timingFunction = curve
        move.preferredFrameRateRange = .fast
        begin(move, delay)
        land(key, to, move)
    }

    /// Место и дорога к нему уходят на экран вместе. Порознь место приходит раньше, и слой на кадр оказывается уже там.
    private func land(_ key: String, _ to: Double, _ move: CAAnimation) {
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        setValue(to, forKeyPath: key)
        add(move, forKey: key)
        CATransaction.commit()
    }

    private func begin(_ move: CAAnimation, _ delay: Double) {
        guard delay > 0 else { return }
        move.beginTime = convertTime(CACurrentMediaTime(), from: nil) + delay
        move.fillMode = .backwards
    }

    /// Туда и обратно, пока не уберут.
    func sway(_ key: String, _ from: Double, _ to: Double, _ time: Double) {
        let move = CABasicAnimation(keyPath: key)
        move.fromValue = from
        move.toValue = to
        move.duration = time
        move.autoreverses = true
        move.repeatCount = .infinity
        move.timingFunction = CAMediaTimingFunction(name: .easeInEaseOut)
        move.isRemovedOnCompletion = false
        add(move, forKey: "sway " + key)
    }
}

/// Тик перед каждым кадром экрана, до 120 раз в секунду.
final class Beat {
    private var link: CADisplayLink?
    private let tick: (Double) -> Void
    private var last = 0.0

    init(_ tick: @escaping (Double) -> Void) {
        self.tick = tick
        let link = CADisplayLink(target: Proxy(self), selector: #selector(Proxy.go))
        link.preferredFrameRateRange = .fast
        link.add(to: .main, forMode: .common)
        self.link = link
    }

    func stop() {
        link?.invalidate()
        link = nil
    }

    private func go(_ link: CADisplayLink) {
        let time = last == 0 ? link.duration : link.targetTimestamp - last
        last = link.targetTimestamp
        tick(min(0.05, max(0.001, time)))
    }

    /// Дисплей держит того, кого зовёт: пусть держит не нас.
    private final class Proxy: NSObject {
        weak var beat: Beat?
        init(_ beat: Beat) { self.beat = beat }
        @objc func go(_ link: CADisplayLink) { beat.map { $0.go(link) } ?? link.invalidate() }
    }
}
