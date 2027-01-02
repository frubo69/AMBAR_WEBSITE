import UIKit

/// Сколько выбрано: синяя плашка с галочкой рядом с крестиком.
final class TallyKey: UIControl {
    private let back = Glass.pane(Glass.blue), sign = UIImageView(), word = UILabel()
    var wide: Double { word.intrinsicContentSize.width.rounded(.up) + 38 }

    init() {
        super.init(frame: .zero)
        sign.image = UIImage(systemName: "checkmark", withConfiguration: UIImage.SymbolConfiguration(pointSize: 13, weight: .semibold))
        sign.tintColor = .white
        sign.contentMode = .center
        word.font = .monospacedDigitSystemFont(ofSize: 17, weight: .medium)
        word.textColor = .white
        back.isUserInteractionEnabled = false
        addSubview(back)
        for part in [sign, word] { back.contentView.addSubview(part) }
        isAccessibilityElement = true
        accessibilityTraits = .button
        accessibilityHint = "Посмотреть выбранное"
        alpha = 0
    }

    required init?(coder: NSCoder) { nil }

    func count(_ number: Int) {
        // Сняли последнее — плашка тает с прежним числом.
        if number > 0, word.text != "\(number)" {
            UIView.transition(with: word, duration: alpha > 0 ? 0.2 : 0, options: [.transitionCrossDissolve, .allowUserInteraction]) { self.word.text = "\(number)" }
            accessibilityLabel = "Выбрано: \(number)"
        }
        UIView.animate(withDuration: 0.25, delay: 0, options: [.curveEaseInOut, .beginFromCurrentState, .allowUserInteraction]) {
            self.alpha = number > 0 ? 1 : 0
            self.superview?.setNeedsLayout()
            self.superview?.layoutIfNeeded()
        }
    }

    override var isHighlighted: Bool {
        didSet { UIView.animate(withDuration: 0.15, delay: 0, options: [.beginFromCurrentState, .allowUserInteraction]) { self.word.alpha = self.isHighlighted ? 0.5 : 1 } }
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        back.frame = bounds
        sign.put(6.3, bounds.height / 2 - 12.3, 24, 24)
        word.put(26.7, 0, bounds.width - 26.7, bounds.height)
    }
}

/// Шапка шторки: полоска, крестик, альбом. У файлов вместо альбома — слово, а справа лупа.
final class AttachTop: UIView {
    static let height = 68.0
    let close: UIButton
    let title = UIButton(configuration: .plain())
    /// Открыта только часть фото — здесь её расширяют.
    let more: UIButton
    let find: UIButton
    let tally = TallyKey()
    private let word = UILabel()
    private let grabber = UIView(), shade = CAGradientLayer()
    /// Сетку прокрутили: снимки уходят под шапку.
    var isOver = false {
        didSet { if isOver != oldValue { UIView.animate(withDuration: 0.2) { self.shade.opacity = self.isOver ? 1 : 0 } } }
    }

    init(onClose: @escaping () -> Void, onMore: @escaping () -> Void, onFind: @escaping () -> Void) {
        close = Glass.key("xmark", 18, .medium, label: "Закрыть", onClose)
        more = Glass.key("plus", 18, .medium, label: "Добавить фото", onMore)
        find = Glass.key("magnifyingglass", 18, .medium, label: "Поиск", onFind)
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
        find.alpha = 0
        word.font = .systemFont(ofSize: 17, weight: .semibold)
        word.textColor = .white
        word.textAlignment = .center
        word.alpha = 0
        word.accessibilityTraits = .header
        for part in [grabber, close, title, word, more, find, tally] { addSubview(part) }
    }

    required init?(coder: NSCoder) { nil }

    /// Что открыто: снимки — без слова. `isBack` — снимки, открытые с вкладки «Файл»: крестик ведёт обратно к ней.
    func turn(_ text: String?, isBack: Bool, canFind: Bool) {
        if let text { word.text = text }
        word.alpha = text == nil ? 0 : 1
        for part in [title, more] { part.alpha = text == nil ? 1 : 0 }
        find.alpha = canFind ? 1 : 0
        close.accessibilityLabel = isBack ? "Назад" : "Закрыть"
        let look = UIImage(systemName: isBack ? "chevron.left" : "xmark", withConfiguration: UIImage.SymbolConfiguration(pointSize: 18, weight: .medium))
        guard close.configuration?.image != look else { return }
        UIView.transition(with: close, duration: 0.2, options: [.transitionCrossDissolve, .allowUserInteraction]) { self.close.configuration?.image = look }
    }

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
        for part in [more, find] { part.put(width - 60, 16.5, 44, 44) }
        tally.put(72, 16.5, tally.wide, 44)
        let wide = min(title.intrinsicContentSize.width, width - (tally.alpha > 0 ? tally.frame.maxX + 4 : 70) * 2)
        title.put((width - wide) / 2, 17, wide, 44)
        word.put(70, 17, width - 140, 44)
    }
}

/// Нижняя панель: откуда берём. Метка переезжает к нажатой вкладке, а значки под ней синие. Стекло под ней — у карточки.
final class AttachTabs: UIView {
    static let height = 63.0
    var onTap: (Int) -> Void = { _ in }
    private let mark = UIView()
    /// Те же значки синим. Видно их только там, где метка.
    private let lit = UIView(), hole = UIView()
    private var tabs: [TabKey] = [], blue: [TabFace] = []
    private(set) var chosen = 0

    init(_ names: [(String, String)]) {
        super.init(frame: .zero)
        mark.backgroundColor = UIColor(white: 0, alpha: 0.32)
        addSubview(mark)
        tabs = names.enumerated().map { index, name in
            let key = TabKey(name.0, name.1)
            key.addAction(UIAction { [weak self] _ in self?.onTap(index) }, for: .touchUpInside)
            addSubview(key)
            return key
        }
        blue = names.map { TabFace($0.0, $0.1, Glass.tint) }
        blue.forEach(lit.addSubview)
        hole.backgroundColor = .black
        lit.mask = hole
        lit.isUserInteractionEnabled = false
        addSubview(lit)
        choose(0)
    }

    required init?(coder: NSCoder) { nil }

    func choose(_ index: Int, animated: Bool = false) {
        chosen = index
        for (at, tab) in tabs.enumerated() { tab.isSelected = at == index }
        setNeedsLayout()
        guard animated else { return }
        UIView.animate(springDuration: 0.4, bounce: 0, options: [.beginFromCurrentState, .allowUserInteraction]) { self.layoutIfNeeded() }
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        lit.frame = bounds
        let wide = (bounds.width - 6) / Double(tabs.count)
        for (at, tab) in tabs.enumerated() {
            tab.put(3 + wide * Double(at), 3, wide, bounds.height - 6)
            blue[at].frame = tab.frame
        }
        for shape in [mark, hole] {
            shape.frame = tabs[chosen].frame
            shape.layer.cornerRadius = shape.bounds.height / 2
        }
    }

    /// Значок и слово.
    private final class TabFace: UIView {
        private let icon = UIImageView(), word = UILabel()

        init(_ name: String, _ symbol: String, _ color: UIColor) {
            super.init(frame: .zero)
            icon.image = UIImage(systemName: symbol, withConfiguration: UIImage.SymbolConfiguration(pointSize: 22, weight: .regular))
            icon.contentMode = .center
            icon.tintColor = color
            word.text = name
            word.font = .systemFont(ofSize: 10.5, weight: .medium)
            word.textAlignment = .center
            word.textColor = color
            for part in [icon, word] { addSubview(part) }
            isUserInteractionEnabled = false
            isAccessibilityElement = false
        }

        required init?(coder: NSCoder) { nil }

        override func layoutSubviews() {
            super.layoutSubviews()
            icon.put(0, 5, bounds.width, 33)
            word.put(0, 39.5, bounds.width, 13)
        }
    }

    private final class TabKey: UIControl {
        private let face: TabFace

        init(_ name: String, _ symbol: String) {
            face = TabFace(name, symbol, .white)
            super.init(frame: .zero)
            addSubview(face)
            isAccessibilityElement = true
            accessibilityLabel = name
            accessibilityTraits = .button
        }

        required init?(coder: NSCoder) { nil }

        /// Под синим белого нет: иначе у значка светлая кайма. Гаснет он, когда метка уже доехала, иначе значок на миг сереет.
        override var isSelected: Bool {
            didSet {
                accessibilityTraits = isSelected ? [.button, .selected] : .button
                guard isSelected != oldValue else { return }
                guard window != nil else { return face.alpha = isSelected ? 0 : 1 }
                UIView.animate(withDuration: 0.12, delay: isSelected ? 0.12 : 0.03, options: .beginFromCurrentState) { self.face.alpha = self.isSelected ? 0 : 1 }
            }
        }

        override var isHighlighted: Bool {
            didSet { UIView.animate(withDuration: 0.15, delay: 0, options: [.beginFromCurrentState, .allowUserInteraction]) { self.alpha = self.isHighlighted ? 0.5 : 1 } }
        }

        override func layoutSubviews() {
            super.layoutSubviews()
            face.frame = bounds
        }
    }
}

/// Поиск по файлам: поле над клавиатурой и крестик рядом.
final class SeekField: UIView {
    static let height = 44.0
    let text = UITextField()
    var onChange: (String) -> Void = { _ in }
    private let pane = Glass.pane(), icon = UIImageView(), close: UIButton

    init(onClose: @escaping () -> Void) {
        close = Glass.key("xmark", 17, .medium, label: "Закрыть поиск", onClose)
        super.init(frame: .zero)
        icon.image = UIImage(systemName: "magnifyingglass", withConfiguration: UIImage.SymbolConfiguration(pointSize: 17, weight: .medium))
        icon.tintColor = UIColor(white: 1, alpha: 0.55)
        icon.contentMode = .center
        text.font = .systemFont(ofSize: 17)
        text.textColor = .white
        text.tintColor = .white
        text.keyboardAppearance = .dark
        text.returnKeyType = .search
        text.autocorrectionType = .no
        text.clearButtonMode = .whileEditing
        text.addAction(UIAction { [weak self] _ in self.map { $0.onChange($0.text.text ?? "") } }, for: .editingChanged)
        text.addAction(UIAction { [weak self] _ in self?.text.resignFirstResponder() }, for: .editingDidEndOnExit)
        addSubview(pane)
        for part in [icon, text] { pane.contentView.addSubview(part) }
        addSubview(close)
    }

    required init?(coder: NSCoder) { nil }

    func hint(_ words: String) {
        text.attributedPlaceholder = NSAttributedString(string: words, attributes: [.foregroundColor: UIColor(white: 1, alpha: 0.5)])
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        let side = bounds.height
        pane.put(0, 0, bounds.width - side - 8, side)
        icon.put(10, 0, 28, side)
        text.put(42, 0, pane.bounds.width - 42 - 10, side)
        close.put(bounds.width - side, 0, side, side)
    }
}

/// Поле подписи. Растёт вместе с текстом, но не выше пяти строк.
final class NoteField: UIView, UITextViewDelegate {
    /// Курсор в последней строке — поле показывает и отступ под ней, а не прижимает строку к краю стекла.
    private final class Words: UITextView {
        override func scrollRectToVisible(_ rect: CGRect, animated: Bool) {
            let end = contentSize.height
            super.scrollRectToVisible(rect.maxY > end - textContainerInset.bottom - 2 ? CGRect(x: rect.minX, y: end - 1, width: 1, height: 1) : rect, animated: animated)
        }
    }

    /// Поле под снимком — само по себе, слова в нём посередине, пока не тронули. В карточке стекло общее с вкладками,
    /// слова сразу слева, а справа внутри стоит «Отправить».
    struct Kind {
        let low: Double, left: Double, room: Double, isBare: Bool
        static let photo = Kind(low: 39, left: 17, room: 0, isBare: false)
        static let card = Kind(low: 40, left: 13, room: 46, isBare: true)
    }

    let text: UITextView = Words()
    var onGrow: () -> Void = {}
    var onFocus: (Bool) -> Void = { _ in }
    private let kind: Kind, hint = UILabel()
    private(set) var height: Double

    init(_ kind: Kind) {
        self.kind = kind
        height = kind.low
        super.init(frame: .zero)
        let pane = kind.isBare ? nil : Glass.pane()
        if let pane {
            pane.frame = bounds
            pane.autoresizingMask = [.flexibleWidth, .flexibleHeight]
            addSubview(pane)
            if #available(iOS 26, *) { pane.cornerConfiguration = .corners(radius: .fixed(kind.low / 2)) }
        }
        let font = UIFont.systemFont(ofSize: 17)
        text.font = font
        text.textColor = .white
        text.tintColor = .white
        text.backgroundColor = .clear
        text.keyboardAppearance = .dark
        let edge = (kind.low - font.lineHeight) / 2
        text.textContainerInset = UIEdgeInsets(top: edge, left: kind.left - 5, bottom: edge - 0.5, right: 12)
        text.showsVerticalScrollIndicator = false
        text.delegate = self
        text.accessibilityLabel = "Подпись"
        hint.text = "Добавить подпись…"
        hint.font = font
        hint.textColor = UIColor(white: 1, alpha: 0.5)
        for part in [hint, text] { (pane?.contentView ?? self).addSubview(part) }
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
        let width = bounds.width - kind.room, size = hint.intrinsicContentSize
        text.put(0, 0, width, bounds.height)
        // Пока поле под снимком не тронули, слова стоят посередине; начали писать — встают туда, где курсор.
        let left = kind.isBare || text.isFirstResponder ? kind.left : max(kind.left, (width - size.width) / 2)
        hint.put(left, (min(bounds.height, kind.low) - size.height) / 2, min(size.width, width - kind.left * 2), size.height)
        fit()
    }

    private func fit() {
        let width = bounds.width - kind.room
        guard width > 40 else { return }
        // Вверх: строку, которой не хватило доли точки, поле не показывает вовсе.
        let need = text.sizeThatFits(CGSize(width: width, height: .greatestFiniteMagnitude)).height.rounded(.up)
        let line = text.font?.lineHeight ?? 20
        let new = min(max(kind.low, need), (line * 4 + kind.low).rounded())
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
    private let back = Gloss(Glass.blue), plane = UIImageView(), badge = UILabel(), wheel = UIActivityIndicatorView(style: .medium)
    var isBusy = false {
        didSet {
            guard isBusy != oldValue else { return }
            isBusy ? wheel.startAnimating() : wheel.stopAnimating()
            UIView.animate(withDuration: 0.15) { self.plane.alpha = self.isBusy ? 0 : 1 }
        }
    }

    init() {
        super.init(frame: .zero)
        plane.image = Mark.plane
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

    /// Самолётик влетает в кнопку, пока она вырастает.
    func fly(_ isIn: Bool) { plane.transform = isIn ? .identity : CGAffineTransform(translationX: -22, y: 18) }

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
        plane.seat(bounds)
        wheel.center = CGPoint(x: bounds.midX, y: bounds.midY)
        let wide = max(20, badge.intrinsicContentSize.width + 10)
        badge.put(bounds.width - wide + 5, -5, wide, 20)
        badge.layer.cornerRadius = 10
    }
}
