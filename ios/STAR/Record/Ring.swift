import UIKit

/// Крестик в кольце загрузки — такой же, как у страницы на сообщении, которое ещё отправляется.
final class Ring: UIView {
    private let arc = CAShapeLayer(), cross = CAShapeLayer()

    init(side: Double, ink: UIColor = .white, paint: UIColor = UIColor(white: 0, alpha: 0.5)) {
        super.init(frame: CGRect(x: 0, y: 0, width: side, height: side))
        isUserInteractionEnabled = false
        backgroundColor = paint
        layer.cornerRadius = side / 2
        let tip = UIBezierPath(), reach = side * 0.14, width = side * 0.04
        for (a, b) in [(-1.0, -1.0), (-1, 1)] {
            tip.move(to: CGPoint(x: reach * a, y: reach * b))
            tip.addLine(to: CGPoint(x: -reach * a, y: -reach * b))
        }
        cross.path = tip.cgPath
        arc.path = UIBezierPath(arcCenter: .zero, radius: side * 0.42, startAngle: -.pi / 2, endAngle: 1.5 * .pi, clockwise: true).cgPath
        arc.strokeEnd = 0.027
        for line in [cross, arc] {
            line.position = CGPoint(x: side / 2, y: side / 2)
            line.fillColor = nil
            line.strokeColor = ink.cgColor
            line.lineWidth = width
            line.lineCap = .round
            layer.addSublayer(line)
        }
    }

    required init?(coder: NSCoder) { nil }

    func run() {
        let turn = CABasicAnimation(keyPath: "transform.rotation.z")
        turn.byValue = 2 * Double.pi
        turn.duration = .pi / 2
        turn.repeatCount = .infinity
        arc.add(turn, forKey: "turn")
    }
}
