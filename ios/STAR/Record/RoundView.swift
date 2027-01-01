import UIKit

/// Кружок на экране: чат мутнеет, снизу вылетает круг с камерой, по его краю бежит время. Сняли — круг слушают и
/// обрезают, отправили — он улетает в ленту.
final class RoundView: UIView {
    /// Кнопки над полосой записи: стоят вместе с ней, поэтому кладёт их туда хозяин.
    let flip: RoundKey, light: RoundKey
    var onFeel: (Feel) -> Void = { _ in }
    /// Нажали на круг, а он стоит.
    var onPlay: () -> Void = {}
    private let eye: any Eye, shot: () -> CGImage?
    private let fog: UIVisualEffectView, glow = CAGradientLayer()
    /// Сам круг. Внутри снизу вверх: камера или ролик, замерший кадр, муть, блик, ободок.
    private let disc = UIView(), last = UIImageView(), haze = UIImageView(), shine = Shine(), ring = CAShapeLayer()
    private let badge = UIImageView(image: UIImage(systemName: "speaker.slash.fill", withConfiguration: UIImage.SymbolConfiguration(pointSize: 10, weight: .semibold)))
    private let wait = Ring(side: 48)
    private var film: RoundPlayback?
    private var keyboard = 0.0, flippedAt = 0.0, pinchedAt = 0.0
    private(set) var isAwake = false
    private var isLit = false, isResting = false, isGone = false
    /// Яркость до вспышки.
    private var bright: CGFloat?
    /// Последнее, что видела камера, мутным: с него круг начинает в следующий раз.
    private static var past: UIImage?
    static let flight = 0.3
    /// Кривые полёта: вверх-вниз быстрее, чем вбок.
    private static let quick = CAMediaTimingFunction(controlPoints: 0.23, 1, 0.32, 1)
    private static let slow = CAMediaTimingFunction(controlPoints: 0.19919, 0.01064, 0.27921, 0.91025)

    init(eye: any Eye, isDay: Bool, shot: @escaping () -> CGImage?) {
        self.eye = eye
        self.shot = shot
        fog = UIVisualEffectView(effect: UIBlurEffect(style: isDay ? .light : .dark))
        var flip: () -> Void = {}, light: () -> Void = {}
        let look = UIImage.SymbolConfiguration(pointSize: 17, weight: .regular)
        self.flip = RoundKey(UIImage(systemName: "arrow.triangle.2.circlepath.camera", withConfiguration: look), side: 40, label: "Другая камера") { flip() }
        self.light = RoundKey(UIImage(systemName: "bolt.slash", withConfiguration: look), side: 40, label: "Вспышка") { light() }
        super.init(frame: .zero)
        flip = { [weak self] in self?.turn() }
        light = { [weak self] in self?.toggleLight() }
        fog.isUserInteractionEnabled = false
        glow.type = .radial
        glow.colors = [UIColor.white.cgColor, UIColor.white.cgColor, UIColor(white: 1, alpha: 0).cgColor]
        glow.locations = [0, 0.55, 1]
        glow.opacity = 0
        disc.clipsToBounds = true
        disc.backgroundColor = UIColor(rgb: 0x1C1C1E)
        for picture in [last, haze] { picture.contentMode = .scaleAspectFill }
        last.alpha = 0
        haze.image = Self.past
        haze.backgroundColor = UIColor(rgb: 0x2A2A2C)
        haze.layer.magnificationFilter = .trilinear
        ring.fillColor = nil
        ring.strokeColor = UIColor(white: 1, alpha: 0.6).cgColor
        ring.lineWidth = 4
        ring.lineCap = .round
        ring.strokeEnd = 0
        badge.tintColor = .white
        badge.contentMode = .center
        badge.backgroundColor = UIColor(white: 0, alpha: 0.3)
        badge.bounds = CGRect(x: 0, y: 0, width: 24, height: 24)
        badge.layer.cornerRadius = 12
        badge.alpha = 0
        wait.alpha = 0
        [fog, disc, wait].forEach(addSubview)
        fog.layer.addSublayer(glow)
        [eye.view, last, haze, shine].forEach(disc.addSubview)
        disc.layer.addSublayer(ring)
        disc.addSubview(badge)
        disc.isAccessibilityElement = true
        disc.accessibilityLabel = "Кружок"
        disc.addGestureRecognizer(UITapGestureRecognizer(target: self, action: #selector(tapped)))
        addGestureRecognizer(UIPinchGestureRecognizer(target: self, action: #selector(pinched)))
    }

    required init?(coder: NSCoder) { nil }

    /// Клавиатура остаётся живой, всё остальное под кружком касаний не получает.
    override func point(inside point: CGPoint, with event: UIEvent?) -> Bool { !isGone && point.y < bounds.height - keyboard }

    /// Круг — на двух пятых высоты того, что не занято клавиатурой, и не заходит на полосу записи.
    static func circle(in size: CGSize, top: Double, keyboard: Double, floor: Double) -> CGRect {
        let side = max(160, min(369, size.width - 24, floor - top - 16))
        return CGRect(x: (size.width - side) / 2, y: max(top, 0.4 * (size.height - keyboard) - side / 2), width: side, height: side)
    }

    /// `floor` — верх полосы записи.
    func place(top: Double, keyboard: Double, floor: Double) {
        self.keyboard = keyboard
        let circle = Self.circle(in: bounds.size, top: max(20, top), keyboard: keyboard, floor: floor)
        fog.frame = CGRect(x: 0, y: 0, width: bounds.width, height: bounds.height - keyboard)
        glow.frame = fog.bounds
        glow.startPoint = CGPoint(x: 0.5, y: circle.midY / max(1, fog.bounds.height))
        glow.endPoint = CGPoint(x: 0.5 + 0.95, y: glow.startPoint.y + 0.95 * bounds.width / max(1, fog.bounds.height))
        disc.bounds = CGRect(origin: .zero, size: circle.size)
        disc.center = CGPoint(x: circle.midX, y: circle.midY)
        disc.layer.cornerRadius = circle.width / 2
        for view in [eye.view, last, haze, shine] + (film.map { [$0.view] } ?? []) { view.frame = disc.bounds }
        ring.frame = disc.bounds
        let radius = circle.width / 2
        ring.path = UIBezierPath(arcCenter: CGPoint(x: radius, y: radius), radius: radius - 4, startAngle: -.pi / 2, endAngle: 1.5 * .pi, clockwise: true).cgPath
        badge.center = CGPoint(x: radius, y: circle.height - 24)
        wait.center = disc.center
    }

    var circle: CGRect { disc.frame }

    // MARK: - съёмка

    func appear() {
        fog.alpha = 0
        UIView.animate(withDuration: 0.4) { self.fog.alpha = 1 }
        disc.layer.go("transform.translation.y", 0, Spring(speed: 17.3, calm: 0.8), from: bounds.height - disc.frame.minY)
        shine.run()
        for key in [flip, light] {
            key.layer.fade(1, 0.25, from: 0.1)
        }
    }

    /// Камера проснулась. Могла и не успеть до паузы: тогда смотреть уже не на что.
    func see() {
        guard !isAwake, !isResting else { return }
        isAwake = true
        last.alpha = 0
        UIView.animate(withDuration: 0.25, delay: 0.1) { self.haze.alpha = 0 } completion: { _ in if self.isAwake { self.shine.stop() } }
    }

    /// Минута — полный круг.
    func tick(_ seconds: Double) {
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        ring.strokeEnd = min(1, seconds / 60)
        CATransaction.commit()
    }

    /// Пока другая камера просыпается, круг держит прежний кадр, мутный.
    private func turn() {
        let now = CACurrentMediaTime()
        guard isAwake, now - flippedAt > 1 else { return }
        flippedAt = now
        onFeel(.soft)
        flip.nod()
        if isLit { toggleLight() }
        freeze()
        veil()
        Task {
            await eye.flip()
            guard isAwake else { return }
            last.alpha = 0
            UIView.animate(withDuration: 0.2, delay: 0.05) { self.haze.alpha = 0 }
        }
    }

    /// Замереть на том, что видно.
    @discardableResult private func freeze() -> UIImage? {
        guard let picture = film?.shot() ?? shot() else { return last.image }
        let image = UIImage(cgImage: picture)
        last.image = image
        last.alpha = 1
        return image
    }

    private func veil(_ time: Double = 0.12) {
        if let picture = last.image?.cgImage.flatMap(Reel.haze) { haze.image = UIImage(cgImage: picture) }
        haze.layer.removeAllAnimations()
        haze.alpha = 0
        UIView.animate(withDuration: time) { self.haze.alpha = 1 }
    }

    /// Сзади — фонарик, спереди светит сам экран.
    private func toggleLight() {
        isLit.toggle()
        onFeel(.light)
        light.swap(UIImage(systemName: isLit ? "bolt.fill" : "bolt.slash", withConfiguration: UIImage.SymbolConfiguration(pointSize: 17, weight: .regular)))
        guard eye.isFront else { return eye.light(isLit) }
        glow.fade(isLit ? 1 : 0, 0.2)
        screen(isLit)
    }

    private func screen(_ isLit: Bool) {
        guard let screen = window?.windowScene?.screen else { return }
        if isLit {
            bright = screen.brightness
            screen.brightness = 1
        } else if let bright {
            screen.brightness = bright
            self.bright = nil
        }
    }

    private func dark() {
        guard isLit else { return }
        isLit = false
        eye.light(false)
        glow.fade(0, 0.2)
        screen(false)
        light.swap(UIImage(systemName: "bolt.slash", withConfiguration: UIImage.SymbolConfiguration(pointSize: 17, weight: .regular)))
    }

    /// Держали пальцы дольше полусекунды — отпустили, и картинка вернулась сама.
    @objc private func pinched(_ pinch: UIPinchGestureRecognizer) {
        switch pinch.state {
        case .began: pinchedAt = CACurrentMediaTime()
        case .changed: eye.zoom(pinch.scale, isDone: false)
        case .ended, .cancelled: if CACurrentMediaTime() - pinchedAt > 0.5 { eye.zoom(1, isDone: true) }
        default: break
        }
    }

    // MARK: - прослушать

    /// Пауза: камера гаснет, последний кадр стоит.
    @discardableResult func rest() -> UIImage? {
        (isAwake, isResting) = (false, true)
        dark()
        let image = freeze()
        keep(image)
        shine.stop()
        haze.alpha = 0
        ring.fade(0, 0.2)
        for key in [flip, light] { key.pop(false) }
        return image
    }

    private func keep(_ image: UIImage?) {
        if let picture = image?.cgImage.flatMap(Reel.haze) { Self.past = UIImage(cgImage: picture) }
    }

    /// Снятое крутится по кругу без звука; нажали на круг — со звуком.
    func show(_ film: RoundPlayback) {
        self.film = film
        film.view.frame = disc.bounds
        disc.insertSubview(film.view, belowSubview: last)
        film.onReady = { [weak self] in
            guard let self, self.film === film else { return }
            UIView.animate(withDuration: 0.2) { self.last.alpha = 0 }
        }
        hush(true)
    }

    /// Без звука — на круге перечёркнутый динамик.
    func hush(_ isOn: Bool) {
        film?.isMuted = isOn
        guard (badge.alpha == 1) != isOn else { return }
        badge.transform = isOn ? CGAffineTransform(scaleX: 0.4, y: 0.4) : .identity
        UIView.animate(withDuration: 0.2) {
            self.badge.alpha = isOn ? 1 : 0
            self.badge.transform = isOn ? .identity : CGAffineTransform(scaleX: 0.4, y: 0.4)
        }
        disc.accessibilityValue = isOn ? "Без звука" : "Со звуком"
    }

    @objc private func tapped() {
        guard let film else { return }
        guard film.isPlaying else {
            hush(false)
            return onPlay()
        }
        onFeel(.light)
        hush(!film.isMuted)
    }

    /// Снимать дальше: последний кадр мутнеет, пока камера просыпается.
    func resume() {
        (isAwake, isResting) = (false, false)
        freeze()
        film?.pause()
        film?.view.removeFromSuperview()
        film = nil
        badge.alpha = 0
        veil(0.25)
        shine.run()
        ring.fade(1, 0.2)
        for key in [flip, light] { key.pop(true) }
    }

    // MARK: - уход

    /// Отправили: круг замер и ждёт, пока в ленте встанет сообщение. Картинку показывает и оно.
    func hold() -> UIImage? {
        isGone = true
        let image = film == nil ? rest() : freeze()
        film?.pause()
        badge.alpha = 0
        leave()
        return image
    }

    private func leave() {
        isGone = true
        dark()
        UIView.animate(withDuration: 0.25) { self.fog.alpha = 0 }
        for key in [flip, light] { key.pop(false) }
    }

    /// Записи не будет.
    func vanish() {
        if film == nil, !isGone { keep(shot().map { UIImage(cgImage: $0) }) }
        film?.pause()
        leave()
        UIView.animate(withDuration: 0.25) {
            self.disc.alpha = 0
            self.disc.transform = CGAffineTransform(scaleX: 0.9, y: 0.9)
        }
    }

    /// Долетел — дальше на его месте такой же круг в ленте.
    func fly(to place: CGRect?) {
        guard let place else {
            UIView.animate(withDuration: 0.25) { self.disc.alpha = 0 }
            return
        }
        let from = disc.frame, time = Self.flight
        for layer in [disc.layer, wait.layer] {
            layer.fade("transform.translation.x", place.midX - from.midX, time, from: 0, Self.slow)
            layer.fade("transform.translation.y", place.midY - from.midY, time, from: 0, Self.quick)
        }
        disc.layer.fade("transform.scale", place.width / max(1, from.width), time, from: 1, Self.quick)
        wait.alpha = 1
        wait.run()
        wait.layer.fade(1, 0.1, from: 0)
        // Под ним уже стоит кружок страницы.
        for view in [disc, wait] {
            UIView.animate(withDuration: 0.1, delay: time + 0.05) { view.alpha = 0 }
        }
    }
}

/// Блик, который бежит по кругу, пока картинки нет.
private final class Shine: UIView {
    private let band = CAGradientLayer(), rim = CALayer(), light = CAGradientLayer(), edge = CAShapeLayer()
    private static let wide = 200.0

    init() {
        super.init(frame: .zero)
        isUserInteractionEnabled = false
        isHidden = true
        for (line, alpha) in [(band, 0.1), (light, 0.25)] {
            line.startPoint = CGPoint(x: 0, y: 0.5)
            line.endPoint = CGPoint(x: 1, y: 0.5)
            line.colors = [0, alpha, 0].map { UIColor(white: 1, alpha: $0).cgColor }
        }
        edge.fillColor = nil
        edge.strokeColor = UIColor.white.cgColor
        edge.lineWidth = 3
        rim.mask = edge
        rim.addSublayer(light)
        layer.addSublayer(band)
        layer.addSublayer(rim)
    }

    required init?(coder: NSCoder) { nil }

    override func layoutSubviews() {
        super.layoutSubviews()
        for line in [band, light] { line.frame = CGRect(x: -Self.wide, y: 0, width: Self.wide, height: bounds.height) }
        rim.frame = bounds
        edge.path = UIBezierPath(ovalIn: bounds).cgPath
    }

    func run() {
        isHidden = false
        layoutIfNeeded()
        for line in [band, light] {
            let move = CABasicAnimation(keyPath: "transform.translation.x")
            move.fromValue = 0
            move.toValue = bounds.width * 1.2 + Self.wide
            move.duration = 1
            move.timingFunction = CAMediaTimingFunction(name: .easeOut)
            move.repeatCount = .infinity
            move.isRemovedOnCompletion = false
            line.add(move, forKey: "run")
        }
    }

    func stop() {
        isHidden = true
        [band, light].forEach { $0.removeAllAnimations() }
    }
}
