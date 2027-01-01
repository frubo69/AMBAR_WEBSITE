import UIKit

/// Значки записи: рисованные линией, чтобы закрывались, поворачивались и росли без картинок.
enum Mark {
    /// Тот же микрофон, что на кнопке страницы: круг вырастает прямо из неё.
    static let mic = line(24, 1.9) { path in
        path.append(UIBezierPath(roundedRect: CGRect(x: 9, y: 2, width: 6, height: 13), cornerRadius: 3))
        path.move(to: CGPoint(x: 19, y: 10))
        path.addLine(to: CGPoint(x: 19, y: 12))
        path.addArc(withCenter: CGPoint(x: 12, y: 12), radius: 7, startAngle: 0, endAngle: .pi, clockwise: true)
        path.addLine(to: CGPoint(x: 5, y: 10))
        path.move(to: CGPoint(x: 12, y: 19))
        path.addLine(to: CGPoint(x: 12, y: 22))
    }
    static let camera = line(24, 1.8) { path in
        path.append(UIBezierPath(roundedRect: CGRect(x: 1.25, y: 1.25, width: 21.5, height: 21.5), cornerRadius: 6.6))
        path.append(UIBezierPath(ovalIn: CGRect(x: 6.9, y: 6.9, width: 10.2, height: 10.2)))
    }
    static let arrow = line(36, 3.5) { path in
        path.move(to: CGPoint(x: 18, y: 33.4))
        path.addLine(to: CGPoint(x: 18, y: 2.8))
        path.move(to: CGPoint(x: 6.4, y: 14.4))
        path.addLine(to: CGPoint(x: 18, y: 2.8))
        path.addLine(to: CGPoint(x: 29.6, y: 14.4))
    }
    static let bin = line(24, 1.7) { path in
        path.move(to: CGPoint(x: 3.6, y: 6.2)); path.addLine(to: CGPoint(x: 20.4, y: 6.2))
        path.move(to: CGPoint(x: 8.8, y: 6.2)); path.addLine(to: CGPoint(x: 8.8, y: 4.6))
        path.addQuadCurve(to: CGPoint(x: 10.4, y: 3), controlPoint: CGPoint(x: 8.8, y: 3))
        path.addLine(to: CGPoint(x: 13.6, y: 3))
        path.addQuadCurve(to: CGPoint(x: 15.2, y: 4.6), controlPoint: CGPoint(x: 15.2, y: 3))
        path.addLine(to: CGPoint(x: 15.2, y: 6.2))
        path.move(to: CGPoint(x: 5.6, y: 6.4)); path.addLine(to: CGPoint(x: 6.5, y: 18.8))
        path.addQuadCurve(to: CGPoint(x: 8.9, y: 21), controlPoint: CGPoint(x: 6.7, y: 21))
        path.addLine(to: CGPoint(x: 15.1, y: 21))
        path.addQuadCurve(to: CGPoint(x: 17.5, y: 18.8), controlPoint: CGPoint(x: 17.3, y: 21))
        path.addLine(to: CGPoint(x: 18.4, y: 6.4))
        for x in [9.7, 12, 14.3] { path.move(to: CGPoint(x: x, y: 10)); path.addLine(to: CGPoint(x: x, y: 17.2)) }
    }

    /// Самолётик кнопки «отправить».
    static let plane = UIImage(systemName: "paperplane.fill", withConfiguration: UIImage.SymbolConfiguration(pointSize: 17, weight: .regular))

    static func line(_ side: Double, _ width: Double, _ draw: @escaping (UIBezierPath) -> Void) -> UIImage {
        UIGraphicsImageRenderer(size: CGSize(width: side, height: side)).image { _ in
            let path = UIBezierPath()
            path.lineWidth = width
            path.lineCapStyle = .round
            path.lineJoinStyle = .round
            draw(path)
            UIColor.white.setStroke()
            path.stroke()
        }.withRenderingMode(.alwaysTemplate)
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
