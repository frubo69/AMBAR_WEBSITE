import UIKit

/// Шапка шторки: полоска, крестик, альбом.
final class AttachTop: UIView {
    static let height = 68.0
    let close: UIButton
    let title = UIButton(configuration: .plain())
    /// Открыта только часть фото — здесь её расширяют.
    let more: UIButton
    private let grabber = UIView(), shade = CAGradientLayer()
    /// Сетку прокрутили: снимки уходят под шапку.
    var isOver = false {
        didSet { if isOver != oldValue { UIView.animate(withDuration: 0.2) { self.shade.opacity = self.isOver ? 1 : 0 } } }
    }

    init(onClose: @escaping () -> Void, onMore: @escaping () -> Void) {
        close = Glass.key("xmark", 18, .medium, label: "Закрыть", onClose)
        more = Glass.key("plus", 18, .medium, label: "Добавить фото", onMore)
        super.init(frame: .zero)
        shade.colors = [Glass.sheet.cgColor, Glass.sheet.withAlphaComponent(0.88).cgColor, Glass.sheet.withAlphaComponent(0).cgColor]
        shade.locations = [0, 0.55, 1]
        shade.opacity = 0
        layer.addSublayer(shade)
        grabber.backgroundColor = UIColor(rgb: 0x3F3F3F)
        grabber.layer.cornerRadius = 2.5
        name("Недавние")
        title.showsMenuAsPrimaryAction = true
        more.isHidden = true
        for part in [grabber, close, title, more] { addSubview(part) }
    }

    required init?(coder: NSCoder) { nil }

    func name(_ text: String) {
        var look = UIButton.Configuration.plain()
        look.attributedTitle = AttributedString(text, attributes: AttributeContainer([.font: UIFont.systemFont(ofSize: 17, weight: .semibold)]))
        look.titleLineBreakMode = .byTruncatingTail
        look.image = UIImage(systemName: "chevron.down", withConfiguration: UIImage.SymbolConfiguration(pointSize: 13, weight: .semibold))?
            .withTintColor(UIColor(white: 0.42, alpha: 1), renderingMode: .alwaysOriginal)
        look.imagePlacement = .trailing
        look.imagePadding = 7
        look.baseForegroundColor = .white
        look.contentInsets = .init(top: 10, leading: 10, bottom: 10, trailing: 10)
        title.configuration = look
        title.accessibilityHint = "Выбрать альбом"
        setNeedsLayout()
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        let width = bounds.width
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        shade.frame = CGRect(x: 0, y: 0, width: width, height: Self.height + 22)
        CATransaction.commit()
        grabber.put(width / 2 - 18, 5, 36, 5)
        close.put(16, 16.5, 44, 44)
        more.put(width - 60, 16.5, 44, 44)
        let wide = min(title.intrinsicContentSize.width, width - 140)
        title.put((width - wide) / 2, 17, wide, 44)
    }
}

/// Нижняя панель: откуда берём.
final class AttachTabs: UIView {
    static let height = 63.0
    var onTap: (Int) -> Void = { _ in }
    private let pane = Glass.pane()
    private let mark = UIView()
    private var tabs: [TabKey] = []
    private(set) var chosen = 0

    init(_ names: [(String, String)]) {
        super.init(frame: .zero)
        addSubview(pane)
        mark.backgroundColor = UIColor(white: 0, alpha: 0.32)
        pane.contentView.addSubview(mark)
        tabs = names.enumerated().map { index, name in
            let key = TabKey(name.0, name.1)
            key.addAction(UIAction { [weak self] _ in self?.onTap(index) }, for: .touchUpInside)
            pane.contentView.addSubview(key)
            return key
        }
        choose(0)
    }

    required init?(coder: NSCoder) { nil }

    func choose(_ index: Int) {
        chosen = index
        for (at, tab) in tabs.enumerated() { tab.isSelected = at == index }
        setNeedsLayout()
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        pane.frame = bounds
        let wide = (bounds.width - 6) / Double(tabs.count)
        for (at, tab) in tabs.enumerated() { tab.put(3 + wide * Double(at), 3, wide, bounds.height - 6) }
        mark.frame = tabs[chosen].frame
        mark.layer.cornerRadius = mark.bounds.height / 2
    }

    private final class TabKey: UIControl {
        private let icon = UIImageView(), word = UILabel()

        init(_ name: String, _ symbol: String) {
            super.init(frame: .zero)
            icon.image = UIImage(systemName: symbol, withConfiguration: UIImage.SymbolConfiguration(pointSize: 22, weight: .regular))
            icon.contentMode = .center
            word.text = name
            word.font = .systemFont(ofSize: 10.5, weight: .medium)
            word.textAlignment = .center
            for part in [icon, word] { addSubview(part) }
            isAccessibilityElement = true
            accessibilityLabel = name
            accessibilityTraits = .button
        }

        required init?(coder: NSCoder) { nil }

        override var isSelected: Bool {
            didSet {
                let color = isSelected ? UIColor(rgb: 0x3D8BFD) : .white
                icon.tintColor = color
                word.textColor = color
                accessibilityTraits = isSelected ? [.button, .selected] : .button
            }
        }

        override var isHighlighted: Bool {
            didSet { UIView.animate(withDuration: 0.15, delay: 0, options: [.beginFromCurrentState, .allowUserInteraction]) { self.alpha = self.isHighlighted ? 0.5 : 1 } }
        }

        override func layoutSubviews() {
            super.layoutSubviews()
            icon.put(0, 5, bounds.width, 33)
            word.put(0, 39.5, bounds.width, 13)
        }
    }
}

/// Поле подписи. Растёт вместе с текстом, но не выше пяти строк.
final class NoteField: UIView, UITextViewDelegate {
    static let low = 39.0
    let text = UITextView()
    var onGrow: () -> Void = {}
    var onFocus: (Bool) -> Void = { _ in }
    private let pane = Glass.pane(), hint = UILabel()
    private(set) var height = NoteField.low

    init() {
        super.init(frame: .zero)
        addSubview(pane)
        let font = UIFont.systemFont(ofSize: 17)
        text.font = font
        text.textColor = .white
        text.tintColor = .white
        text.backgroundColor = .clear
        text.keyboardAppearance = .dark
        text.textContainerInset = UIEdgeInsets(top: 9, left: 12, bottom: 9, right: 12)
        text.showsVerticalScrollIndicator = false
        text.delegate = self
        text.accessibilityLabel = "Подпись"
        hint.text = "Добавить подпись…"
        hint.font = font
        hint.textColor = UIColor(white: 1, alpha: 0.5)
        pane.contentView.addSubview(hint)
        pane.contentView.addSubview(text)
        if #available(iOS 26, *) { pane.cornerConfiguration = .corners(radius: .fixed(Self.low / 2)) }
    }

    required init?(coder: NSCoder) { nil }

    var words: String {
        get { text.text.trimmingCharacters(in: .whitespacesAndNewlines) }
        set {
            text.text = newValue
            refresh()
        }
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        pane.frame = bounds
        text.frame = pane.bounds
        let size = hint.intrinsicContentSize
        // Пока поле не тронули, слова стоят посередине; начали писать — встают туда, где курсор.
        let left = text.isFirstResponder ? 17 : max(17, (bounds.width - size.width) / 2)
        hint.put(left, (min(bounds.height, Self.low) - size.height) / 2, min(size.width, bounds.width - 34), size.height)
        fit()
    }

    private func fit() {
        guard bounds.width > 40 else { return }
        let need = text.sizeThatFits(CGSize(width: bounds.width, height: .greatestFiniteMagnitude)).height
        let line = text.font?.lineHeight ?? 20
        let new = min(max(Self.low, need), (line * 5 + 18).rounded())
        text.isScrollEnabled = need > new + 1
        guard abs(new - height) > 0.5 else { return }
        height = new
        onGrow()
    }

    private func refresh() {
        hint.isHidden = !text.text.isEmpty
        fit()
    }

    func textViewDidChange(_ text: UITextView) { refresh() }

    func textViewDidBeginEditing(_ text: UITextView) { focus(true) }
    func textViewDidEndEditing(_ text: UITextView) { focus(false) }

    private func focus(_ on: Bool) {
        UIView.animate(withDuration: 0.25) {
            self.setNeedsLayout()
            self.layoutIfNeeded()
        }
        onFocus(on)
    }
}

/// Синяя кнопка «Отправить»: пока выбранное готовится — крутится.
final class SendKey: UIControl {
    private let back = UIView(), plane = UIImageView(), badge = UILabel(), wheel = UIActivityIndicatorView(style: .medium)
    var isBusy = false {
        didSet {
            guard isBusy != oldValue else { return }
            isBusy ? wheel.startAnimating() : wheel.stopAnimating()
            UIView.animate(withDuration: 0.15) { self.plane.alpha = self.isBusy ? 0 : 1 }
        }
    }

    init() {
        super.init(frame: .zero)
        back.backgroundColor = Glass.blue
        back.isUserInteractionEnabled = false
        plane.image = UIImage(systemName: "paperplane.fill", withConfiguration: UIImage.SymbolConfiguration(pointSize: 19, weight: .regular))
        plane.tintColor = .white
        plane.contentMode = .center
        wheel.color = .white
        badge.font = .monospacedDigitSystemFont(ofSize: 12, weight: .bold)
        badge.textColor = Glass.blue
        badge.backgroundColor = .white
        badge.textAlignment = .center
        badge.layer.masksToBounds = true
        badge.isHidden = true
        for part in [back, plane, wheel, badge] { addSubview(part) }
        isAccessibilityElement = true
        accessibilityLabel = "Отправить"
        accessibilityTraits = .button
    }

    required init?(coder: NSCoder) { nil }

    func count(_ number: Int) {
        badge.isHidden = number < 1
        badge.text = "\(number)"
        accessibilityValue = number > 0 ? "\(number)" : nil
        setNeedsLayout()
    }

    /// Больше не берём.
    func shake() {
        let move = CAKeyframeAnimation(keyPath: "transform.translation.x")
        move.values = [0, -7, 6, -4, 3, 0]
        move.duration = 0.35
        layer.add(move, forKey: "shake")
    }

    override var isHighlighted: Bool {
        didSet {
            UIView.animate(withDuration: 0.18, delay: 0, options: [.beginFromCurrentState, .allowUserInteraction]) {
                self.transform = self.isHighlighted ? CGAffineTransform(scaleX: 0.9, y: 0.9) : .identity
            }
        }
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        back.frame = bounds
        back.layer.cornerRadius = min(bounds.width, bounds.height) / 2
        plane.frame = bounds.offsetBy(dx: -1, dy: 0.5)
        wheel.center = CGPoint(x: bounds.midX, y: bounds.midY)
        let wide = max(20, badge.intrinsicContentSize.width + 10)
        badge.put(bounds.width - wide + 5, -5, wide, 20)
        badge.layer.cornerRadius = 10
    }
}
