import UIKit

/// Вход: крупный знак и две одинаковые кнопки. Попросили код — он встаёт на место знака.
final class LoginScreen: UIViewController {
    var onTelegram: () -> Void = {}
    var onLink: () -> Void = {}
    var onOpen: (URL) -> Void = { _ in }
    var onCancel: () -> Void = {}

    private let mark = UIImageView(image: Look.mark)
    private let status = UILabel()
    private let code = UILabel()
    private let codeTitle = UILabel()
    private let wheel = UIActivityIndicatorView(style: .medium)
    private let telegram = SolidButton("Войти через телеграм", icon: "paperplane.fill", gold: true)
    private let link = SolidButton("Вставить ссылку", icon: "doc.on.clipboard", gold: false)
    private let open = SolidButton("Открыть телеграм", icon: "paperplane.fill", gold: true)
    private let cancel = SolidButton("Отмена", icon: "xmark", gold: false)
    private lazy var start = Self.pair(telegram, link)
    private lazy var wait = Self.pair(open, cancel)
    private var target: URL?
    private var hasEntered = false
    private(set) var stage = Entry.Stage.start(nil)

    override var preferredStatusBarStyle: UIStatusBarStyle { .lightContent }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = Look.backdrop
        mark.contentMode = .scaleAspectFit
        status.font = Look.font(17, .semibold)
        status.textColor = Look.red
        status.textAlignment = .center
        status.numberOfLines = 0
        codeTitle.text = "Код входа"
        codeTitle.font = Look.font(17, .semibold)
        codeTitle.textColor = Look.sub
        // Две цифры: их ищут глазами среди шести кнопок бота.
        code.font = .monospacedDigitSystemFont(ofSize: 168, weight: .bold)
        code.adjustsFontSizeToFitWidth = true
        code.minimumScaleFactor = 0.4
        code.baselineAdjustment = .alignCenters
        code.textColor = Look.goldLight
        code.textAlignment = .center
        wheel.color = Look.gold

        telegram.addAction(UIAction { [weak self] _ in self?.onTelegram() }, for: .touchUpInside)
        link.addAction(UIAction { [weak self] _ in self?.onLink() }, for: .touchUpInside)
        cancel.addAction(UIAction { [weak self] _ in self?.onCancel() }, for: .touchUpInside)
        open.addAction(UIAction { [weak self] _ in
            guard let self, let target else { return }
            onOpen(target)
        }, for: .touchUpInside)

        for part in [mark, status, code, codeTitle, wheel, start, wait] {
            part.translatesAutoresizingMaskIntoConstraints = false
            view.addSubview(part)
        }
        let safe = view.safeAreaLayoutGuide, space = UILayoutGuide()
        view.addLayoutGuide(space)
        NSLayoutConstraint.activate([
            space.topAnchor.constraint(equalTo: safe.topAnchor), space.bottomAnchor.constraint(equalTo: start.topAnchor),
            mark.centerXAnchor.constraint(equalTo: view.centerXAnchor), mark.centerYAnchor.constraint(equalTo: space.centerYAnchor),
            mark.heightAnchor.constraint(lessThanOrEqualTo: space.heightAnchor, multiplier: 0.62),
            code.centerXAnchor.constraint(equalTo: view.centerXAnchor), code.centerYAnchor.constraint(equalTo: space.centerYAnchor),
            code.widthAnchor.constraint(lessThanOrEqualTo: view.widthAnchor, constant: -48),
            codeTitle.centerXAnchor.constraint(equalTo: view.centerXAnchor), codeTitle.bottomAnchor.constraint(equalTo: code.topAnchor, constant: 8),
            wheel.centerXAnchor.constraint(equalTo: view.centerXAnchor), wheel.topAnchor.constraint(equalTo: code.bottomAnchor, constant: 4),
            status.leadingAnchor.constraint(equalTo: view.leadingAnchor, constant: 24), status.trailingAnchor.constraint(equalTo: view.trailingAnchor, constant: -24),
            status.bottomAnchor.constraint(equalTo: start.topAnchor, constant: -20),
        ] + [start, wait].flatMap { [
            $0.leadingAnchor.constraint(equalTo: view.leadingAnchor, constant: 24), $0.trailingAnchor.constraint(equalTo: view.trailingAnchor, constant: -24),
            $0.bottomAnchor.constraint(equalTo: safe.bottomAnchor, constant: -20),
        ] })
        apply(stage)
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        guard !hasEntered, case .start(nil) = stage else { return }
        hasEntered = true
        // Знак стоит там же, где на экране запуска, и уступает место кнопкам.
        let home = mark.center
        mark.center = view.center
        start.transform = CGAffineTransform(translationX: 0, y: 60)
        start.alpha = 0
        UIView.animate(withDuration: 0.55, delay: 0, usingSpringWithDamping: 1, initialSpringVelocity: 0, options: .allowUserInteraction) {
            self.mark.center = home
            self.start.transform = .identity
            self.start.alpha = 1
        }
    }

    func show(_ next: Entry.Stage) {
        let old = stage
        stage = next
        guard isViewLoaded else { return }
        if case .code = next, case .code = old { return apply(next) }
        UIView.transition(with: view, duration: 0.25, options: [.transitionCrossDissolve, .allowUserInteraction]) { self.apply(next) }
    }

    private func apply(_ stage: Entry.Stage) {
        var words: String?, digits: String?
        switch stage {
        case .start(let text): words = text
        case .asking: break
        case .code(let text, let link):
            digits = text
            target = link
        }
        telegram.isBusy = stage == .asking
        link.isEnabled = stage != .asking
        status.text = words
        code.text = digits
        let isWaiting = digits != nil
        mark.isHidden = isWaiting
        start.isHidden = isWaiting
        status.isHidden = isWaiting
        wait.isHidden = !isWaiting
        code.isHidden = !isWaiting
        codeTitle.isHidden = !isWaiting
        isWaiting ? wheel.startAnimating() : wheel.stopAnimating()
    }

    private static func pair(_ first: UIView, _ second: UIView) -> UIStackView {
        let stack = UIStackView(arrangedSubviews: [first, second])
        stack.axis = .vertical
        stack.spacing = 12
        stack.distribution = .fillEqually
        return stack
    }
}
