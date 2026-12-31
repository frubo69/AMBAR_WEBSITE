import UIKit

/// Занавес: знак на фоне — тот же кадр, что и экран запуска. Долго открывается — под знаком ходит кружок; не открылось —
/// картинка и кнопка.
final class Curtain: UIView {
    var onRetry: () -> Void = {}
    private(set) var isDown = true
    private(set) var hasFailed = false

    private let mark = UIImageView(image: Look.mark)
    private let wheel = UIActivityIndicatorView(style: .medium)
    private let fault = UIStackView()
    private var turn = 0

    override init(frame: CGRect) {
        super.init(frame: frame)
        backgroundColor = Look.backdrop
        wheel.color = Look.gold

        let picture = UIImageView(image: UIImage(systemName: "wifi.exclamationmark", withConfiguration: UIImage.SymbolConfiguration(pointSize: 54, weight: .regular)))
        picture.tintColor = Look.gold
        let words = UILabel()
        words.text = "Не удалось загрузить"
        words.font = Look.font(22, .semibold)
        words.adjustsFontForContentSizeCategory = true
        words.textColor = Look.text
        words.numberOfLines = 0
        words.textAlignment = .center
        let again = SolidButton("Попробовать ещё раз", icon: "arrow.clockwise", gold: true)
        again.addAction(UIAction { [weak self] _ in self?.onRetry() }, for: .touchUpInside)
        fault.axis = .vertical
        fault.alignment = .center
        fault.spacing = 18
        fault.setCustomSpacing(30, after: words)
        [picture, words, again].forEach(fault.addArrangedSubview)
        fault.isHidden = true

        for part in [mark, wheel, fault] {
            part.translatesAutoresizingMaskIntoConstraints = false
            addSubview(part)
        }
        NSLayoutConstraint.activate([
            mark.centerXAnchor.constraint(equalTo: centerXAnchor), mark.centerYAnchor.constraint(equalTo: centerYAnchor),
            wheel.centerXAnchor.constraint(equalTo: centerXAnchor), wheel.topAnchor.constraint(equalTo: mark.bottomAnchor, constant: 34),
            fault.centerXAnchor.constraint(equalTo: centerXAnchor), fault.centerYAnchor.constraint(equalTo: centerYAnchor),
            fault.widthAnchor.constraint(equalTo: widthAnchor, constant: -48),
            again.widthAnchor.constraint(equalTo: fault.widthAnchor),
        ])
    }

    required init?(coder: NSCoder) { nil }

    /// Опустить: страницы нет или она перезагружается.
    func cover() {
        turn += 1
        layer.removeAllAnimations()
        isDown = true
        hasFailed = false
        isHidden = false
        alpha = 1
        mark.isHidden = false
        fault.isHidden = true
        // Обычно открывается быстрее, чем кружок успел бы показаться.
        let turn = turn
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.2) {
            MainActor.assumeIsolated { if self.isDown, !self.hasFailed, turn == self.turn { self.wheel.startAnimating() } }
        }
    }

    func fail() {
        turn += 1
        isDown = true
        hasFailed = true
        isHidden = false
        alpha = 1
        wheel.stopAnimating()
        UIView.transition(with: self, duration: 0.2, options: .transitionCrossDissolve) {
            self.mark.isHidden = true
            self.fault.isHidden = false
        }
    }

    func lift() {
        guard isDown else { return }
        turn += 1
        isDown = false
        wheel.stopAnimating()
        let turn = turn
        UIView.animate(withDuration: 0.22, delay: 0, options: [.curveEaseOut, .allowUserInteraction]) { self.alpha = 0 } completion: { _ in
            if turn == self.turn { self.isHidden = true }
        }
    }
}
