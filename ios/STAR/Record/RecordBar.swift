import UIKit

/// Ответ на сообщение: кому, что и снимок оттуда. У видеосообщения он круглый.
struct Quote {
    var name = "", text = "", tint = UIColor(rgb: 0x609CFF), ink = UIColor.label
    var shot: UIImage?, isRound = false
}

/// Где на экране кнопка записи, поле и скрепка, что написано в поле и какого всё цвета.
struct Seat {
    var key = CGRect.zero, field = CGRect.zero, clip = CGRect.zero
    /// Высота нижней строки поля. Страница постарше её не называет: там она с кнопку.
    var high: Double?
    /// Ответ на сообщение остаётся виден и при записи.
    var quote: Quote?
    var accent = UIColor(rgb: 0x774AEA), line = UIColor(rgb: 0x609CFF)
    var isDay = false
    /// Сколько сверху занято часами и вырезом, а снизу — клавиатурой.
    var top = 0.0, keyboard = 0.0

    /// Нижний ряд поля: над ним может стоять ответ.
    var row: CGRect {
        let high = high ?? key.height
        return CGRect(x: field.minX, y: field.maxY - high, width: field.width, height: high)
    }
    /// Полоса записи — от скрепки до конца поля.
    var bar: CGRect { CGRect(x: clip.minX, y: field.minY, width: field.maxX - clip.minX, height: field.height) }
    /// Полоса прослушивания — от начала поля до конца кнопки: на месте скрепки стоит корзина.
    var strip: CGRect { CGRect(x: field.minX, y: field.minY, width: key.maxX - field.minX, height: field.height) }
}

/// Полоса записи на месте поля: точка, время, «влево — отмена». Заперли — «Отмена».
final class RecordBar: UIView {
    let pane = Glass.pane(most: 24)
    let stop = UIButton(type: .system)
    private let bead = UIView(), time = UILabel()
    /// Слой у вида: внутри общей анимации едет вместе с полосой.
    private var dot: CALayer { bead.layer }
    private let hint = UIView(), sway = UIView(), arrow = CAShapeLayer(), words = UILabel()
    let quote = QuoteView()
    private var seat = Seat()
    private(set) var isLocked = false
    static let ease = Spring(speed: 18, calm: 0.9)

    init() {
        super.init(frame: .zero)
        addSubview(pane)
        dot.bounds = CGRect(x: 0, y: 0, width: 10, height: 10)
        dot.cornerRadius = 5
        dot.backgroundColor = UIColor(rgb: 0xFF2D55).cgColor
        pane.contentView.addSubview(quote)
        pane.contentView.addSubview(bead)
        time.font = .monospacedDigitSystemFont(ofSize: 15, weight: .regular)
        time.textColor = .label
        pane.contentView.addSubview(time)
        let tip = UIBezierPath()
        tip.move(to: CGPoint(x: 7.5, y: 0))
        tip.addLine(to: CGPoint(x: 0, y: 8))
        tip.addLine(to: CGPoint(x: 7.5, y: 16))
        arrow.path = tip.cgPath
        arrow.fillColor = nil
        arrow.lineWidth = 1.5
        arrow.lineCap = .round
        arrow.lineJoin = .round
        words.text = "Влево — отмена"
        words.font = .systemFont(ofSize: 14)
        words.textColor = .label
        words.sizeToFit()
        sway.layer.addSublayer(arrow)
        sway.addSubview(words)
        hint.addSubview(sway)
        addSubview(hint)
        stop.setTitle("Отмена", for: .normal)
        stop.titleLabel?.font = .systemFont(ofSize: 17)
        addSubview(stop)
    }

    required init?(coder: NSCoder) { nil }

    override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? {
        if isLocked, stop.frame.insetBy(dx: -8, dy: 0).contains(point) { return stop }
        guard pane.frame.contains(point) else { return nil }
        return quote.hitTest(convert(point, to: quote), with: event) ?? pane
    }

    func seat(_ seat: Seat) {
        self.seat = seat
        let row = seat.row
        quote.show(seat.quote)
        let middle = row.midY - seat.field.minY
        dot.position = CGPoint(x: 21, y: middle)
        time.frame = CGRect(x: 52, y: middle - 11, width: 90, height: 22)
        let wide = words.bounds.width + 14, high = 22.0
        hint.bounds = CGRect(x: 0, y: 0, width: wide, height: high)
        hint.center = CGPoint(x: bounds.midX, y: row.midY)
        sway.frame = hint.bounds
        arrow.position = CGPoint(x: 1, y: high / 2 - 8)
        words.frame.origin = CGPoint(x: 14, y: (high - words.bounds.height) / 2)
        stop.setTitleColor(seat.line, for: .normal)
        stop.bounds = CGRect(x: 0, y: 0, width: stop.sizeThatFits(.zero).width + 24, height: row.height)
        stop.center = CGPoint(x: bounds.midX, y: row.midY)
        traitCollection.performAsCurrent { arrow.strokeColor = UIColor.label.cgColor }
    }

    /// Пластина встаёт сюда. Ответ держится её левого края, крестик — правого.
    func span(_ place: CGRect) {
        pane.frame = place
        quote.frame = CGRect(x: 0, y: 0, width: place.width, height: max(0, place.height - seat.row.height))
        quote.layoutIfNeeded()
    }

    /// Поле растягивается на место скрепки, и в нём появляется запись.
    func appear(isLocked: Bool, from: CGRect? = nil) {
        self.isLocked = isLocked
        let bar = seat.bar
        if from == nil {
            span(seat.field)
            pane.layer.fade(1, 0.12, from: 0)
        }
        UIView.animate(withDuration: 0.4, delay: 0, usingSpringWithDamping: 0.9, initialSpringVelocity: 0) { self.span(bar) }
        for part in [dot, time.layer, hint.layer, sway.layer, words.layer, arrow, stop.layer] { part.removeAllAnimations() }
        dot.setValue(1, forKeyPath: "transform.scale")
        dot.opacity = 1
        dot.fade("transform.scale", 1, 0.15, from: 0.3)
        blink()
        time.alpha = 1
        // Через слой: масштаб слоя сжал и глубину, и для вида такое место «уже ровное» — он бы ничего не поменял.
        time.layer.transform = CATransform3DIdentity
        time.layer.fade(1, 0.35, from: 0)
        hint.transform = .identity
        hint.alpha = isLocked ? 0 : 1
        words.layer.transform = CATransform3DIdentity
        words.layer.opacity = 1
        arrow.opacity = 1
        stop.alpha = isLocked ? 1 : 0
        stop.layer.transform = CATransform3DIdentity
        if isLocked { return stop.layer.fade(1, 0.25, from: 0) }
        hint.layer.go("transform.translation.x", 0, Spring(speed: 15, calm: 0.9), from: seat.key.midX - bounds.midX)
        hint.layer.fade(1, 0.25, from: 0)
        sway.layer.sway("transform.translation.x", 0, -6, 1)
    }

    private func blink() {
        let blink = CAKeyframeAnimation(keyPath: "opacity")
        blink.values = [1, 1, 0]
        blink.keyTimes = [0, 0.4546, 0.9091]
        blink.duration = 0.5
        blink.autoreverses = true
        blink.repeatCount = .infinity
        blink.isRemovedOnCompletion = false
        dot.add(blink, forKey: "blink")
    }

    func tick(_ seconds: Double) {
        let parts = Int(seconds * 100)
        time.text = String(format: "%d:%02d,%02d", parts / 6000, parts / 100 % 60, parts % 100)
    }

    /// Палец ведут влево: слова уходят за ним и гаснут у самого времени.
    func drag(_ way: Double) {
        guard !isLocked else { return }
        hint.transform = CGAffineTransform(translationX: -way, y: 0)
        let left = hint.center.x - way - hint.bounds.width / 2, edge = pane.frame.minX + time.frame.maxX - 32
        hint.alpha = max(0, min(1, (left - edge) / 10))
    }

    func lock() {
        guard !isLocked else { return }
        isLocked = true
        sway.layer.removeAllAnimations()
        arrow.fade(0, 0.15)
        words.layer.fade("transform.translation.y", -22, 0.25)
        words.layer.fade("transform.scale", 0.25, 0.25)
        words.layer.fade(0, 0.2)
        UIView.animate(withDuration: 0.2) { self.hint.transform = .identity }
        stop.alpha = 1
        stop.layer.fade(1, 0.2, from: 0)
        stop.layer.go("transform.translation.y", 0, Spring(speed: 20, calm: 0.9), from: 22)
        stop.layer.go("transform.scale", 1, Spring(speed: 20, calm: 0.9), from: 0.25)
    }

    /// Место точки: оттуда страница начинает корзину.
    var spot: CGRect { pane.convert(CGRect(x: dot.position.x - 5, y: dot.position.y - 5, width: 10, height: 10), to: self) }

    /// Запись кончилась. Отменили — точку уже ведёт страница: она превращается в корзину.
    func empty(isCancelled: Bool) {
        dot.removeAllAnimations()
        // Отменили — точка прыгает в корзину, и ведёт её туда уже страница: своя ждёт, пока появится та.
        if isCancelled { dot.fade(0, 0.03, from: 1, after: 0.04) } else {
            dot.fade("transform.scale", 0.3, 0.15)
            dot.fade(0, 0.15)
        }
        time.layer.fade("transform.scale", 0.5, 0.2)
        time.layer.fade(0, 0.18)
        hint.layer.fade(0, 0.15)
        stop.layer.fade(0, 0.15)
        hint.alpha = 0
        stop.alpha = 0
        time.alpha = 0
    }

    /// Полоса уступает место полю страницы. Стекло прозрачности слоя не слушается: его растворяют, убирая сам эффект.
    func leave() {
        let field = seat.field
        UIView.animate(withDuration: 0.3, delay: 0, usingSpringWithDamping: 0.95, initialSpringVelocity: 0) { self.span(field) }
        pane.melt(0.22)
    }
}

/// Ответ на сообщение над записью: так же, как его рисует страница.
final class QuoteView: UIView {
    let close = UIButton()
    private let line = UIView(), shot = UIImageView(), name = UILabel(), text = UILabel()
    private static let cross = Mark.line(12, 2) { path in
        path.move(to: CGPoint(x: 1, y: 1)); path.addLine(to: CGPoint(x: 11, y: 11))
        path.move(to: CGPoint(x: 11, y: 1)); path.addLine(to: CGPoint(x: 1, y: 11))
    }

    init() {
        super.init(frame: .zero)
        line.layer.cornerRadius = 1
        shot.contentMode = .scaleAspectFill
        shot.clipsToBounds = true
        name.font = .systemFont(ofSize: 14, weight: .medium)
        text.font = .systemFont(ofSize: 14)
        alpha = 0
        close.setImage(Self.cross, for: .normal)
        close.tintColor = .label.withAlphaComponent(0.5)
        close.accessibilityLabel = "Отменить ответ"
        [line, shot, name, text, close].forEach(addSubview)
    }

    required init?(coder: NSCoder) { nil }

    /// Касания берёт только крестик, и он выше строки, над которой стоит.
    override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? { alpha > 0 && close.frame.contains(point) ? close : nil }

    /// Ответ убрали — цитата гаснет, пока полоса опускается.
    func show(_ quote: Quote?) {
        guard let quote else {
            guard alpha > 0 else { return }
            return UIView.animate(withDuration: 0.15, delay: 0, options: [.overrideInheritedDuration, .overrideInheritedCurve]) { self.alpha = 0 }
        }
        alpha = 1
        (name.text, name.textColor) = (quote.name, quote.tint)
        (text.text, text.textColor) = (quote.text, quote.ink)
        line.backgroundColor = quote.tint
        shot.image = quote.shot
        shot.layer.cornerRadius = quote.isRound ? 17.5 : 2
        setNeedsLayout()
    }

    /// Размеры плашки — те же, что у страницы над полем (team_ui/ref.css): полоса вырастает из него, и слова не должны сдвинуться.
    override func layoutSubviews() {
        super.layoutSubviews()
        let left = shot.image == nil ? 22.0 : 66, wide = max(0, bounds.width - 44 - left)
        line.frame = CGRect(x: 12, y: 8, width: 2, height: 38)
        shot.frame = CGRect(x: 21, y: 9, width: 35, height: 35)
        name.frame = CGRect(x: left, y: 10, width: wide, height: 17)
        text.frame = CGRect(x: left, y: 28, width: wide, height: 17)
        close.frame = CGRect(x: bounds.width - 44, y: 4, width: 44, height: 44)
    }
}
