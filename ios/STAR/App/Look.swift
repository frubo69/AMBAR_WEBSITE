import UIKit

/// Цвета STAR — те же, что у страницы (`owner/index.html`).
enum Look {
    static let backdrop = UIColor(rgb: 0x000006)
    static let card = UIColor(rgb: 0x14142A)
    static let cardPressed = UIColor(rgb: 0x1E1E3A)
    static let gold = UIColor(rgb: 0xC9A96E)
    static let goldLight = UIColor(rgb: 0xE8C98A)
    static let text = UIColor(rgb: 0xEDE9E0)
    static let sub = UIColor(rgb: 0x9896AA)
    static let ink = UIColor(rgb: 0x14100A)
    static let red = UIColor(rgb: 0xE05555)

    static let mark = UIImage(named: "Mark")
}

extension UIColor {
    convenience init(rgb: UInt32) {
        self.init(red: CGFloat(rgb >> 16 & 0xFF) / 255, green: CGFloat(rgb >> 8 & 0xFF) / 255,
                  blue: CGFloat(rgb & 0xFF) / 255, alpha: 1)
    }

    /// Цвет, как его отдаёт страница: `rgb(36, 35, 40)`, `rgba(36, 35, 40, 0.93)` или `#609cff`.
    convenience init?(css: String) {
        if css.count == 7, css.first == "#", let rgb = UInt32(css.dropFirst(), radix: 16) {
            self.init(rgb: rgb)
            return
        }
        guard css.hasPrefix("rgb") else { return nil }
        let parts = css.split { !"0123456789.".contains($0) }.compactMap { Double($0) }
        guard parts.count >= 3, parts.prefix(3).allSatisfy({ $0 <= 255 }) else { return nil }
        self.init(red: parts[0] / 255, green: parts[1] / 255, blue: parts[2] / 255, alpha: parts.count > 3 ? min(1, parts[3]) : 1)
    }
}

extension Look {
    /// Шрифт системы; растёт вместе с настройкой телефона, но не так, чтобы кнопки перестали помещаться.
    static func font(_ size: CGFloat, _ weight: UIFont.Weight) -> UIFont {
        UIFontMetrics.default.scaledFont(for: .systemFont(ofSize: size, weight: weight), maximumPointSize: size * 1.35)
    }
}
