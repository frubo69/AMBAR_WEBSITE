import UIKit

/// Стекло и цвета шторки со скрепки. До iOS 26 стекла у системы нет: вместо него — размытие.
enum Glass {
    static let sheet = UIColor(rgb: 0x191919)
    static let blue = UIColor(rgb: 0x1A89FA)
    static let yellow = UIColor(rgb: 0xF9C600)

    /// Пластина: содержимое кладут в `contentView`.
    static func pane(_ tint: UIColor? = nil, clear: Bool = false, touch: Bool = false) -> UIVisualEffectView {
        if #available(iOS 26, *) {
            let glass = UIGlassEffect(style: clear ? .clear : .regular)
            glass.tintColor = tint
            glass.isInteractive = touch
            let pane = UIVisualEffectView(effect: glass)
            pane.cornerConfiguration = .capsule()
            return pane
        }
        let pane = RoundPane(effect: UIBlurEffect(style: .systemThinMaterialDark))
        pane.contentView.backgroundColor = tint
        return pane
    }

    /// Круглая кнопка со значком.
    static func key(_ symbol: String, _ size: Double, _ weight: UIImage.SymbolWeight = .medium, label: String, _ act: @escaping () -> Void) -> UIButton {
        var look: UIButton.Configuration
        if #available(iOS 26, *) { look = .glass() } else {
            look = .filled()
            look.baseBackgroundColor = UIColor(white: 1, alpha: 0.14)
        }
        look.image = UIImage(systemName: symbol, withConfiguration: UIImage.SymbolConfiguration(pointSize: size, weight: weight))
        look.baseForegroundColor = .white
        look.cornerStyle = .capsule
        look.contentInsets = .zero
        let key = UIButton(configuration: look, primaryAction: UIAction { _ in act() })
        key.accessibilityLabel = label
        return key
    }

    /// Капсула для систем постарше: радиус — половина высоты.
    private final class RoundPane: UIVisualEffectView {
        override func layoutSubviews() {
            super.layoutSubviews()
            clipsToBounds = true
            layer.cornerRadius = min(bounds.width, bounds.height) / 2
            layer.cornerCurve = .continuous
        }
    }
}

extension UIScrollView {
    /// Система сама мутит и темнит верх листаемого под строкой времени. Снимку и чату это ни к чему: край у них свой.
    func hideEdges(_ isHidden: Bool = true) {
        guard #available(iOS 26, *) else { return }
        for edge in [topEdgeEffect, leftEdgeEffect, bottomEdgeEffect, rightEdgeEffect] { edge.isHidden = isHidden }
    }
}

extension UIView {
    /// Место в точках родителя, без автоматики: так быстрее и видно, откуда число.
    func put(_ x: Double, _ y: Double, _ width: Double, _ height: Double) { frame = CGRect(x: x, y: y, width: width, height: height) }
}
