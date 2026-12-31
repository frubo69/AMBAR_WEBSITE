import UIKit

/// Камера на весь экран. Живая картинка приезжает из клетки шторки и туда же возвращается.
@available(iOS 18.4, *)
final class CameraView: UIView, UIGestureRecognizerDelegate {
    var safe = UIEdgeInsets.zero
    var onClose: () -> Void = {}
    var onShot: (URL, _ isFilm: Bool) -> Void = { _, _ in }
    /// Окно, в котором стоит живая картинка.
    let stage = UIView()

    private let lens: any Lens, feel: (Feel) -> Void
    /// Кнопки лежат на одном листе: он растёт из клетки вместе с картинкой.
    private let back = UIView(), blink = UIView(), sheet = Pane()
    private let shutter = Shutter(), zooms = ZoomBar(), modes = ModeBar(), time = PaddedLabel()
    private lazy var leaveKey = Glass.key("xmark", 20, .medium, label: "Закрыть") { [weak self] in self?.onClose() }
    private lazy var flipKey = Glass.key("arrow.triangle.2.circlepath", 20, .medium, label: "Другая камера") { [weak self] in self?.flip() }
    private let flashKey = UIButton(type: .custom), spot = FocusMark()
    private var isFlash = false, isFilm = false, isBusy = false
    private var started: Date?
    private var clock: Timer?
    private var zoom = 1.0, pinch = 1.0

    init(lens: any Lens, feel: @escaping (Feel) -> Void) {
        self.lens = lens
        self.feel = feel
        super.init(frame: .zero)
        back.backgroundColor = .black
        stage.clipsToBounds = true
        stage.backgroundColor = .black
        blink.backgroundColor = .black
        blink.alpha = 0
        blink.isUserInteractionEnabled = false
        time.font = .monospacedDigitSystemFont(ofSize: 15, weight: .semibold)
        time.textColor = .white
        time.backgroundColor = UIColor(rgb: 0xE5372F)
        time.layer.cornerRadius = 6
        time.layer.masksToBounds = true
        time.isHidden = true
        flashKey.tintColor = .white
        flashKey.addAction(UIAction { [weak self] _ in self?.toggleFlash() }, for: .touchUpInside)
        shutter.addAction(UIAction { [weak self] _ in self?.press() }, for: .touchUpInside)
        zooms.onPick = { [weak self] in self?.set(zoom: $0, smooth: true) }
        modes.onPick = { [weak self] in self?.set(film: $0) }
        for part in [back, stage, blink, spot, sheet] { addSubview(part) }
        for part in [zooms, shutter, leaveKey, modes, flipKey, flashKey, time] { sheet.addSubview(part) }
        stage.addGestureRecognizer(UITapGestureRecognizer(target: self, action: #selector(tapped)))
        let squeeze = UIPinchGestureRecognizer(target: self, action: #selector(pinched)), pull = UIPanGestureRecognizer(target: self, action: #selector(pulled))
        pull.delegate = self
        for gesture in [squeeze, pull] as [UIGestureRecognizer] { addGestureRecognizer(gesture) }
        drawFlash()
        accessibilityViewIsModal = true
    }

    required init?(coder: NSCoder) { nil }

    private var chrome: [UIView] { [zooms, shutter, leaveKey, modes, flipKey, flashKey] }

    /// Место картинки: снимок — 3 на 4, ролик — 9 на 16. Коротким экранам кнопки ложатся поверх неё.
    private var place: CGRect {
        let width = bounds.width, room = bounds.height - 213
        let low = max(width * 4 / 3, room)
        let photo = CGRect(x: 0, y: low - width * 4 / 3, width: width, height: width * 4 / 3)
        guard isFilm else { return photo }
        let height = min(bounds.height, width * 16 / 9)
        return CGRect(x: 0, y: max(0, min(bounds.height - height, photo.midY - height / 2)), width: width, height: height)
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        back.frame = bounds
        sheet.bounds = bounds
        sheet.center = CGPoint(x: bounds.midX, y: bounds.midY)
        let width = bounds.width, height = bounds.height, isShort = height < 700
        let line = height - (isShort ? 44 : 75)
        shutter.put(width / 2 - 36, height - (isShort ? 118 : 168) - 36, 72, 72)
        leaveKey.put(16, line - 24, 48, 48)
        flipKey.put(width - 64, line - 24, 48, 48)
        modes.put(width / 2 - 87, line - 24, 174, 48)
        flashKey.put(width - 29 - 24, safe.top + 28.5 - 24, 48, 48)
        let size = time.intrinsicContentSize
        time.put((width - size.width) / 2, safe.top + 14, size.width, 28)
        blink.frame = place
        lay()
    }

    private func lay() {
        let row = zooms.size, low = min(place.maxY, shutter.frame.minY - 9) - 16.3
        zooms.put((bounds.width - row.width) / 2, low - row.height, row.width, row.height)
    }

    // MARK: - вырасти и вернуться

    func open(from cell: CGRect) {
        layoutIfNeeded()
        stage.frame = cell
        sheet.transform = lean(on: cell)
        hold()
        back.alpha = 0
        chrome.forEach { $0.alpha = 0 }
        UIView.animate(withDuration: 0.36, delay: 0, options: .curveEaseOut) { self.back.alpha = 1 }
        move(to: place, for: 0.25, bounce: 0.07)
        UIView.animate(withDuration: 0.1, delay: 0.035, options: [.curveLinear, .allowUserInteraction]) { [self.shutter, self.zooms].forEach { $0.alpha = 1 } }
        UIView.animate(withDuration: 0.11, delay: 0.09, options: [.curveLinear, .allowUserInteraction]) { self.chrome.forEach { $0.alpha = 1 } }
        UIAccessibility.post(notification: .screenChanged, argument: shutter)
    }

    private func move(to place: CGRect, for time: Double, bounce: Double = 0, _ done: @escaping () -> Void = {}) {
        UIView.animate(springDuration: time, bounce: bounce, options: .allowUserInteraction) {
            self.stage.frame = place
            self.sheet.transform = self.lean(on: place)
            self.hold()
        } completion: { _ in done() }
    }

    /// Лист с кнопками держится за картинку: во столько же раз меньше и с той же серединой.
    private func lean(on frame: CGRect) -> CGAffineTransform {
        let place = place, scale = frame.width / max(1, place.width)
        let shift = CGPoint(x: frame.midX - bounds.midX - (place.midX - bounds.midX) * scale, y: frame.midY - bounds.midY - (place.midY - bounds.midY) * scale)
        return CGAffineTransform(a: scale, b: 0, c: 0, d: scale, tx: shift.x, ty: shift.y)
    }

    private func hold() { stage.hold(lens.view, ratio: isFilm ? 16.0 / 9 : 4.0 / 3) }

    func close(to cell: CGRect?, _ done: @escaping () -> Void) {
        isUserInteractionEnabled = false
        clock?.invalidate()
        if started != nil { lens.stopRecording() }
        if isFilm { lens.film(false) }
        UIView.animate(withDuration: 0.12) { self.sheet.alpha = 0 }
        UIView.animate(withDuration: 0.2) { self.back.alpha = 0 }
        move(to: cell ?? CGRect(x: 0, y: bounds.height, width: bounds.width, height: place.height), for: 0.25, done)
    }

    func show(_ sight: Sight?) {
        guard let sight else { return }
        zoom = 1
        zooms.set(sight.zooms)
        zooms.mark(1)
        zooms.isHidden = sight.zooms.count < 2
        flashKey.isHidden = !sight.hasFlash
        lay()
        UIView.animate(withDuration: 0.12) { self.blink.alpha = 0 }
    }

    // MARK: - кнопки

    private func press() {
        isFilm ? record() : shoot()
    }

    private func shoot() {
        guard !isBusy else { return }
        isBusy = true
        feel(.medium)
        blink.alpha = 0.9
        UIView.animate(withDuration: 0.25, delay: 0.04, options: [.curveEaseOut, .allowUserInteraction]) { self.blink.alpha = 0 }
        Task {
            let shot = await lens.shoot(flash: isFlash)
            isBusy = false
            shot.map { onShot($0, false) } ?? feel(.error)
        }
    }

    private func record() {
        if started != nil {
            guard -(started?.timeIntervalSinceNow ?? 0) > 0.5 else { return }
            feel(.medium)
            return lens.stopRecording()
        }
        guard !isBusy else { return }
        isBusy = true
        feel(.medium)
        shutter.set(film: true, isOn: true)
        started = .now
        tick()
        let quiet: [UIView] = [leaveKey, modes, flipKey, flashKey]
        UIView.animate(withDuration: 0.2) { quiet.forEach { $0.alpha = 0 } }
        clock = .scheduledTimer(withTimeInterval: 0.25, repeats: true) { [weak self] _ in MainActor.assumeIsolated { self?.tick() } }
        lens.record(light: isFlash) { [weak self] file in
            guard let self else { return }
            isBusy = false
            started = nil
            clock?.invalidate()
            time.isHidden = true
            shutter.set(film: true, isOn: false)
            UIView.animate(withDuration: 0.2) { quiet.forEach { $0.alpha = 1 } }
            file.map { self.onShot($0, true) } ?? feel(.error)
        }
    }

    private func tick() {
        guard let started else { return }
        time.isHidden = false
        time.text = PhotoCell.clock(-started.timeIntervalSinceNow)
        setNeedsLayout()
    }

    private func set(film: Bool) {
        guard film != isFilm, !isBusy else { return }
        isFilm = film
        feel(.selection)
        modes.set(film)
        shutter.set(film: film, isOn: false)
        lens.film(film)
        UIView.animate(springDuration: 0.35, bounce: 0) {
            self.stage.frame = self.place
            self.hold()
            self.setNeedsLayout()
            self.layoutIfNeeded()
        }
    }

    private func flip() {
        feel(.light)
        UIView.animate(withDuration: 0.12) { self.blink.alpha = 0.85 }
        UIView.animate(springDuration: 0.5, bounce: 0) { self.flipKey.transform = self.flipKey.transform.rotated(by: .pi) }
        lens.flip()
        // Камера не ответила — картинку всё равно вернуть.
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.2) { UIView.animate(withDuration: 0.2) { self.blink.alpha = 0 } }
    }

    private func toggleFlash() {
        isFlash.toggle()
        feel(.selection)
        drawFlash()
    }

    private func drawFlash() {
        flashKey.setImage(Glyph.symbol(isFlash ? "bolt.fill" : "bolt.slash", 19), for: .normal)
        flashKey.tintColor = isFlash ? Glass.yellow : .white
        flashKey.accessibilityLabel = isFlash ? "Вспышка включена" : "Вспышка выключена"
    }

    private func set(zoom: Double, smooth: Bool) {
        guard let sight = lens.sight else { return }
        let new = min(max(zoom, sight.zooms.first ?? 1), max(1, sight.most))
        if smooth { feel(.selection) }
        self.zoom = new
        zooms.mark(new)
        lens.zoom(new, smooth: smooth)
    }

    // MARK: - пальцы

    @objc private func tapped(_ tap: UITapGestureRecognizer) {
        let point = tap.location(in: self)
        spot.show(at: point)
        lens.focus(stage.convert(tap.location(in: stage), to: lens.view))
    }

    @objc private func pinched(_ squeeze: UIPinchGestureRecognizer) {
        if squeeze.state == .began { pinch = zoom }
        set(zoom: pinch * squeeze.scale, smooth: false)
    }

    /// Вниз — закрыть, как и просмотр.
    @objc private func pulled(_ pan: UIPanGestureRecognizer) {
        let shift = pan.translation(in: self)
        switch pan.state {
        case .began: UIView.animate(withDuration: 0.12) { self.chrome.forEach { $0.alpha = 0 } }
        case .changed:
            stage.frame = place.offsetBy(dx: shift.x * 0.4, dy: max(0, shift.y))
            back.alpha = max(0.3, 1 - max(0, shift.y) / 420)
        case .ended where shift.y + pan.velocity(in: self).y * 0.15 > 110: onClose()
        case .ended, .cancelled, .failed:
            move(to: place, for: 0.3)
            UIView.animate(withDuration: 0.2, delay: 0, options: .allowUserInteraction) {
                self.back.alpha = 1
                self.chrome.forEach { $0.alpha = 1 }
            }
        default: break
        }
    }

    override func gestureRecognizerShouldBegin(_ gesture: UIGestureRecognizer) -> Bool {
        guard let pan = gesture as? UIPanGestureRecognizer else { return true }
        let speed = pan.velocity(in: self)
        return started == nil && speed.y > abs(speed.x)
    }
}

/// Лист с кнопками: касание мимо них проходит дальше.
final class Pane: UIView {
    override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? {
        let hit = super.hitTest(point, with: event)
        return hit === self ? nil : hit
    }
}

extension UIView {
    /// Вписать живую картинку в рамку. Размер у неё всегда один, меняется только масштаб: слой камеры иначе на ходу дёргается.
    /// `ratio` — во сколько раз кадр выше, чем шире: снимок — 3 на 4, ролик — 9 на 16.
    func hold(_ live: UIView, ratio: Double = 4.0 / 3) {
        let width = window?.bounds.width ?? UIScreen.main.bounds.width
        let size = CGSize(width: width, height: width * 16 / 9)
        if live.superview !== self {
            insertSubview(live, at: subviews.count)
            live.bounds = CGRect(origin: .zero, size: size)
        }
        // Кадр стоит посередине картинки 9 на 16 и занимает её по ширине.
        let scale = max(bounds.width / width, bounds.height / (width * ratio))
        live.center = CGPoint(x: bounds.midX, y: bounds.midY)
        live.transform = CGAffineTransform(scaleX: scale, y: scale)
    }
}

/// Спуск: белый круг, для ролика — красный, во время записи — квадрат.
final class Shutter: UIControl {
    private let ring = CAShapeLayer(), core = UIView()
    private var isFilm = false, isOn = false

    init() {
        super.init(frame: .zero)
        ring.fillColor = UIColor(white: 0, alpha: 0.35).cgColor
        ring.strokeColor = UIColor(white: 1, alpha: 0.14).cgColor
        ring.lineWidth = 1
        layer.addSublayer(ring)
        core.backgroundColor = .white
        core.isUserInteractionEnabled = false
        addSubview(core)
        isAccessibilityElement = true
        accessibilityLabel = "Снять"
        accessibilityTraits = .button
    }

    required init?(coder: NSCoder) { nil }

    func set(film: Bool, isOn: Bool) {
        isFilm = film
        self.isOn = isOn
        accessibilityLabel = film ? (isOn ? "Закончить запись" : "Записать видео") : "Снять"
        UIView.animate(springDuration: 0.3, bounce: 0.1, options: [.beginFromCurrentState, .allowUserInteraction]) {
            self.core.backgroundColor = film ? UIColor(rgb: 0xFF3B30) : .white
            self.setNeedsLayout()
            self.layoutIfNeeded()
        }
    }

    override var isHighlighted: Bool {
        didSet {
            UIView.animate(springDuration: 0.22, bounce: 0, options: [.beginFromCurrentState, .allowUserInteraction]) {
                self.core.transform = self.isHighlighted ? CGAffineTransform(scaleX: 0.88, y: 0.88) : .identity
            }
        }
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        ring.frame = bounds
        ring.path = UIBezierPath(ovalIn: bounds.insetBy(dx: 0.5, dy: 0.5)).cgPath
        let side = isOn ? 28.0 : 60
        core.bounds = CGRect(x: 0, y: 0, width: side, height: side)
        core.center = CGPoint(x: bounds.midX, y: bounds.midY)
        core.layer.cornerRadius = isOn ? 7 : side / 2
    }
}

/// Кратности объективов.
final class ZoomBar: UIView {
    var onPick: (Double) -> Void = { _ in }
    private var steps: [Double] = [], keys: [UIButton] = []
    private var chosen = 0

    init() {
        super.init(frame: .zero)
        backgroundColor = UIColor(white: 0, alpha: 0.18)
    }

    required init?(coder: NSCoder) { nil }

    var size: CGSize { CGSize(width: Double(steps.count) * 40 + 2.8, height: 42.7) }

    func set(_ steps: [Double]) {
        guard steps != self.steps else { return }
        self.steps = steps
        keys.forEach { $0.removeFromSuperview() }
        keys = steps.map { step in
            let key = UIButton(type: .custom, primaryAction: UIAction { [weak self] _ in self?.onPick(step) })
            key.backgroundColor = UIColor(white: 0, alpha: 0.35)
            key.accessibilityLabel = "Приближение \(Self.word(step))"
            addSubview(key)
            return key
        }
    }

    static func word(_ step: Double) -> String {
        let tenths = Int((step * 10).rounded())
        return tenths % 10 == 0 ? "\(tenths / 10)" : "\(tenths / 10),\(tenths % 10)"
    }

    /// Подсветить объектив, который сейчас смотрит, и написать в нём настоящую кратность.
    func mark(_ zoom: Double) {
        let at = steps.lastIndex { $0 <= zoom + 0.05 } ?? 0
        let isMoved = at != chosen
        chosen = at
        for (index, key) in keys.enumerated() {
            let isOn = index == at
            let title = isOn ? Self.word(zoom) + "×" : Self.word(steps[index])
            UIView.performWithoutAnimation {
                key.setTitle(title, for: .normal)
                key.setTitleColor(isOn ? Glass.yellow : .white, for: .normal)
                key.titleLabel?.font = .systemFont(ofSize: isOn ? 13 : 10, weight: .semibold)
                key.layoutIfNeeded()
            }
        }
        guard isMoved else { return setNeedsLayout() }
        UIView.animate(springDuration: 0.28, bounce: 0.1, options: [.beginFromCurrentState, .allowUserInteraction]) {
            self.setNeedsLayout()
            self.layoutIfNeeded()
        }
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        layer.cornerRadius = bounds.height / 2
        for (index, key) in keys.enumerated() {
            let side = index == chosen ? 37.0 : 26
            key.bounds = CGRect(x: 0, y: 0, width: side, height: side)
            key.center = CGPoint(x: 21.4 + 40 * Double(index), y: bounds.midY)
            key.layer.cornerRadius = side / 2
        }
    }

    /// Кружки мелкие, а попадать должно в любое место рядом.
    override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? {
        guard !isHidden, alpha > 0.01, bounds.insetBy(dx: -6, dy: -6).contains(point) else { return nil }
        return keys.min { abs($0.center.x - point.x) < abs($1.center.x - point.x) }
    }
}

/// «ВИДЕО | ФОТО».
final class ModeBar: UIView {
    var onPick: (Bool) -> Void = { _ in }
    private let pane = Glass.pane(), mark = UIView()
    private let film = UIButton(type: .custom), photo = UIButton(type: .custom)
    private var isFilm = false

    init() {
        super.init(frame: .zero)
        addSubview(pane)
        mark.backgroundColor = UIColor(white: 0, alpha: 0.42)
        mark.isUserInteractionEnabled = false
        pane.contentView.addSubview(mark)
        for (key, name, isFilm) in [(film, "ВИДЕО", true), (photo, "ФОТО", false)] {
            key.setTitle(name, for: .normal)
            key.titleLabel?.font = .systemFont(ofSize: 14, weight: .medium)
            key.addAction(UIAction { [weak self] _ in self?.onPick(isFilm) }, for: .touchUpInside)
            pane.contentView.addSubview(key)
        }
        set(false)
    }

    required init?(coder: NSCoder) { nil }

    func set(_ isFilm: Bool) {
        self.isFilm = isFilm
        film.setTitleColor(isFilm ? Glass.yellow : .white, for: .normal)
        photo.setTitleColor(isFilm ? .white : Glass.yellow, for: .normal)
        film.accessibilityTraits = isFilm ? [.button, .selected] : .button
        photo.accessibilityTraits = isFilm ? .button : [.button, .selected]
        UIView.animate(springDuration: 0.3, bounce: 0.1, options: [.beginFromCurrentState, .allowUserInteraction]) {
            self.setNeedsLayout()
            self.layoutIfNeeded()
        }
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        pane.frame = bounds
        let half = bounds.width / 2
        film.put(0, 0, half, bounds.height)
        photo.put(half, 0, half, bounds.height)
        mark.put(isFilm ? 3 : half - 3, 3, half, bounds.height - 6)
        mark.layer.cornerRadius = mark.bounds.height / 2
    }
}

/// Куда навели.
final class FocusMark: UIView {
    init() {
        super.init(frame: CGRect(x: 0, y: 0, width: 76, height: 76))
        layer.borderColor = Glass.yellow.cgColor
        layer.borderWidth = 1.5
        layer.cornerRadius = 4
        alpha = 0
        isUserInteractionEnabled = false
    }

    required init?(coder: NSCoder) { nil }

    func show(at point: CGPoint) {
        layer.removeAllAnimations()
        center = point
        alpha = 1
        transform = CGAffineTransform(scaleX: 1.35, y: 1.35)
        UIView.animate(springDuration: 0.3, bounce: 0) { self.transform = .identity }
        UIView.animate(withDuration: 0.3, delay: 0.9) { self.alpha = 0 }
    }
}

final class PaddedLabel: UILabel {
    override var intrinsicContentSize: CGSize {
        let size = super.intrinsicContentSize
        return CGSize(width: size.width + 18, height: size.height + 8)
    }
    override init(frame: CGRect) {
        super.init(frame: frame)
        textAlignment = .center
    }
    required init?(coder: NSCoder) { nil }
}
