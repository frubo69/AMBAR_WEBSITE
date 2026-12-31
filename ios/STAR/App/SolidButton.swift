import UIKit

/// Кнопка приложения: сплошная, крупная, со знаком. Откликается на касание, а не на отпускание.
final class SolidButton: UIButton {
    static let height = 58.0
    private let base: UIColor, pressed: UIColor

    var isBusy = false {
        didSet {
            guard isBusy != oldValue else { return }
            isUserInteractionEnabled = !isBusy
            setNeedsUpdateConfiguration()
        }
    }

    init(_ title: String, icon: String, gold: Bool) {
        base = gold ? Look.gold : Look.card
        pressed = gold ? Look.goldLight : Look.cardPressed
        super.init(frame: .zero)
        preferredBehavioralStyle = .pad                    // стенд на маке: иначе он рисует свою, маковскую кнопку
        let ink = gold ? Look.ink : Look.text
        var look = UIButton.Configuration.filled()
        look.attributedTitle = AttributedString(title, attributes: .init([.font: Look.font(18, .semibold)]))
        look.image = UIImage(systemName: icon, withConfiguration: UIImage.SymbolConfiguration(pointSize: 18, weight: .semibold))
        look.imagePadding = 10
        look.baseForegroundColor = ink
        look.background.cornerRadius = 18
        look.cornerStyle = .fixed
        look.contentInsets = .init(top: 14, leading: 16, bottom: 14, trailing: 16)
        configuration = look
        configurationUpdateHandler = { [base, pressed] button in
            guard let button = button as? SolidButton else { return }
            button.configuration?.background.backgroundColor = button.isHighlighted ? pressed : base
            button.configuration?.showsActivityIndicator = button.isBusy
        }
        heightAnchor.constraint(greaterThanOrEqualToConstant: Self.height).isActive = true
    }

    required init?(coder: NSCoder) { nil }

    override var isHighlighted: Bool {
        didSet {
            guard isHighlighted != oldValue else { return }
            UIView.animate(withDuration: isHighlighted ? 0.1 : 0.32, delay: 0, usingSpringWithDamping: 1, initialSpringVelocity: 0,
                           options: [.beginFromCurrentState, .allowUserInteraction]) {
                self.transform = self.isHighlighted ? CGAffineTransform(scaleX: 0.97, y: 0.97) : .identity
            }
        }
    }
}
