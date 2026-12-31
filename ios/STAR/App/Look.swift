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
}
